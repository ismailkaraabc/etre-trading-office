"""Veritabanı: `veri/etre2.db` (canlı durum + v2 geçmişi) ve `veri/arsiv.db` (v1 arşivi, eski mumlar, ham akışlar).

Kurallar (v1 dersleri):
  * WAL + tek yazıcı bağlantı (olay döngüsü). Ağır sorgu çalıştıran her iş parçacığı KENDİ bağlantısını kullanır
    (`DB.thread()`); ana bağlantıyı başka iş parçacığıyla paylaşmak olay döngüsünü saniyelerce durdurur.
  * Şema ekleme-uyumlu: yeni sütun `_kolon_ekle` ile eklenir, eski dosya bozulmaz (motor durmadan geliştirme).
"""
from __future__ import annotations

import json
import logging
import queue
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

from . import VERI

log = logging.getLogger("db")

ANA = VERI / "etre2.db"
ARSIV = VERI / "arsiv.db"
YAVAS_SN = 0.5          # 3 Kas: ana iş parçacığında bundan uzun süren DB çağrısı günlüğe yazılır (olay döngüsü kilidi teşhisi)
WAL_UYARI_MB = 256      # 3 Kas: WAL dosyası bu boyu aşarsa (uzun okuyucu checkpoint'i engelliyor) uyarı

SEMA = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);

CREATE TABLE IF NOT EXISTS trader (
  id INTEGER PRIMARY KEY AUTOINCREMENT, taraf TEXT NOT NULL, kimlik TEXT NOT NULL, ad TEXT, cuzdan TEXT,
  kaynak TEXT, eklenme_ts REAL, durum TEXT DEFAULT 'izleniyor', durum_ts REAL, durum_neden TEXT,
  puan REAL, puan_ts REAL, param TEXT, lab_giris_ts REAL, son_islem_ts REAL, ara_bitis REAL,
  takip TEXT DEFAULT 'akis', notlar TEXT,
  UNIQUE (taraf, kimlik));
CREATE INDEX IF NOT EXISTS ix_trader_durum ON trader(taraf, durum);
CREATE INDEX IF NOT EXISTS ix_trader_ad ON trader(taraf, ad);

CREATE TABLE IF NOT EXISTS trader_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, trader_id INTEGER,
  eski TEXT, yeni TEXT, neden TEXT, veri TEXT);
CREATE INDEX IF NOT EXISTS ix_tlog ON trader_log(trader_id, ts);

CREATE TABLE IF NOT EXISTS sinyal (
  id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT UNIQUE, taraf TEXT, trader_id INTEGER, ts REAL, alinan_ts REAL,
  yon TEXT, varlik TEXT, sembol TEXT, usd REAL, fiyat_usd REAL, oran REAL, kaynak TEXT, ekstra TEXT,
  karar TEXT, karar_neden TEXT);
CREATE INDEX IF NOT EXISTS ix_sinyal_tv ON sinyal(trader_id, varlik, ts);
CREATE INDEX IF NOT EXISTS ix_sinyal_ts ON sinyal(ts);
CREATE INDEX IF NOT EXISTS ix_sinyal_varlik ON sinyal(varlik, ts);   -- 3 Kas: kalabalık sorgusu ix_sinyal_tv üstünden atlamalı tarama yapıyordu (1,5 sn, günde 36 kilit)
CREATE INDEX IF NOT EXISTS ix_sinyal_havuz_taze ON sinyal(taraf, yon, varlik, ts, usd);
CREATE INDEX IF NOT EXISTS ix_sinyal_trader_varlik ON sinyal(trader_id, varlik, yon, ts);

CREATE TABLE IF NOT EXISTS pozisyon (
  id INTEGER PRIMARY KEY AUTOINCREMENT, taraf TEXT, defter TEXT, trader_id INTEGER, varlik TEXT, sembol TEXT,
  yon TEXT DEFAULT 'long', durum TEXT DEFAULT 'acik', acilis_ts REAL, kapanis_ts REAL, sinyal_id INTEGER,
  giris_fiyat REAL, trader_fiyat REAL, miktar REAL, kalan REAL, maliyet REAL, gelen REAL DEFAULT 0,
  kaldirac REAL DEFAULT 1, notional REAL, son_fiyat REAL, son_fiyat_ts REAL, zirve REAL DEFAULT 1, dip REAL DEFAULT 1,
  son_x REAL DEFAULT 1, ana_para INTEGER DEFAULT 0, merdiven INTEGER DEFAULT 0, ucret REAL DEFAULT 0,
  kira REAL DEFAULT 0, funding REAL DEFAULT 0, pnl REAL, sonuc_pct REAL, cikis_neden TEXT, deneme INTEGER DEFAULT 0,
  gercek INTEGER DEFAULT 0, sol_usd_acilis REAL, sol_usd_kapanis REAL, gecikme_sn REAL, kayma_pct REAL,
  likidasyon REAL, durum_json TEXT DEFAULT '{}', birim TEXT DEFAULT 'SOL');
CREATE INDEX IF NOT EXISTS ix_poz_durum ON pozisyon(taraf, defter, durum);
CREATE INDEX IF NOT EXISTS ix_poz_trader ON pozisyon(trader_id, acilis_ts);
CREATE INDEX IF NOT EXISTS ix_poz_varlik ON pozisyon(varlik, durum);
CREATE INDEX IF NOT EXISTS ix_poz_varlik_acik ON pozisyon(taraf, defter, durum, varlik, gercek);
CREATE INDEX IF NOT EXISTS ix_poz_sinyal ON pozisyon(sinyal_id);   -- 9 Kas: bekci.sinyal_arsivle "bağlı pozisyon var mı"
CREATE INDEX IF NOT EXISTS ix_poz_acilis ON pozisyon(taraf, defter, acilis_ts);   -- 2 Kas: kalite/lab_giris 9,7 sn tam tarama yapıyordu
CREATE INDEX IF NOT EXISTS ix_poz_acik_trader ON pozisyon(taraf, durum, trader_id);   -- 3 Kas: izleme_esitle DISTINCT 0,3 sn
-- 3 Kas: bakiye/kaldıraç mutabakatı "taraf, defter, durum='acik', acilis_ts<?" planlayıcıda ix_poz_acilis'e düşüyordu ->
-- 155 bin satırın hepsi okunup durum süzülüyordu (soğuk 2,4–11,9 sn, olay döngüsü kilidi). Dört sütunlu indeks doğrudan açıkları verir.
CREATE INDEX IF NOT EXISTS ix_poz_acik_acilis ON pozisyon(taraf, defter, durum, acilis_ts);

CREATE TABLE IF NOT EXISTS lab_sonuc (pozisyon_id INTEGER, taraf TEXT, trader_id INTEGER, kol TEXT, sonuc REAL,
  acilis_ts REAL, cikis_ts REAL, neden TEXT, bant INTEGER, bosluk INTEGER DEFAULT 0, kaynak TEXT DEFAULT 'v2',
  PRIMARY KEY (pozisyon_id, kol));
CREATE INDEX IF NOT EXISTS ix_lsonuc ON lab_sonuc(taraf, trader_id, kol, cikis_ts);
-- 29 Eki: tarih aralığı sorguları (kol özeti, son gölgeler, ileri test; 1,1 M satır) tüm spot satırlarını tarıyordu
CREATE INDEX IF NOT EXISTS ix_lsonuc_cikis ON lab_sonuc(taraf, cikis_ts);
CREATE INDEX IF NOT EXISTS ix_lsonuc_acilis ON lab_sonuc(taraf, acilis_ts);

CREATE TABLE IF NOT EXISTS islem (
  id INTEGER PRIMARY KEY AUTOINCREMENT, pozisyon_id INTEGER, ts REAL, tur TEXT, miktar REAL, fiyat REAL,
  tutar REAL, ucret REAL DEFAULT 0, neden TEXT, gercek INTEGER DEFAULT 0, imza TEXT, durum TEXT DEFAULT 'tamam',
  ham TEXT);
CREATE INDEX IF NOT EXISTS ix_islem_poz ON islem(pozisyon_id);
CREATE INDEX IF NOT EXISTS ix_islem_durum ON islem(durum);

CREATE TABLE IF NOT EXISTS kasa_hareket (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, taraf TEXT, tur TEXT,
  sol REAL, usd REAL, mod TEXT, notlar TEXT, imza TEXT);
CREATE TABLE IF NOT EXISTS kasa_seri (ts REAL, taraf TEXT, mod TEXT, deger REAL, deger_usd REAL, nakit REAL,
  acik REAL, sol_usd REAL);
CREATE INDEX IF NOT EXISTS ix_kseri ON kasa_seri(taraf, ts);
CREATE INDEX IF NOT EXISTS ix_kseri_mod ON kasa_seri(taraf, mod, ts);
CREATE TABLE IF NOT EXISTS korunma_lab (ts REAL, mod TEXT, net_usd REAL, poz_usd REAL, btc REAL, kz_usd REAL,
  ucret_usd REAL, fnd_usd REAL, islem INTEGER);
CREATE INDEX IF NOT EXISTS ix_korunma_lab ON korunma_lab(ts);
CREATE TABLE IF NOT EXISTS cekim (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, taraf TEXT, istenen_sol REAL,
  gonderilen_sol REAL DEFAULT 0, hedef TEXT, durum TEXT DEFAULT 'bekliyor', son_ts REAL, imzalar TEXT DEFAULT '[]',
  notlar TEXT, mod TEXT);

CREATE TABLE IF NOT EXISTS mum (varlik TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL,
  PRIMARY KEY (varlik, ts)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS mum_durum (varlik TEXT PRIMARY KEY, havuz TEXT, ilk_ts REAL, son_ts REAL, hata INTEGER DEFAULT 0, ts REAL);
CREATE TABLE IF NOT EXISTS token (mint TEXT PRIMARY KEY, sembol TEXT, ondalik INTEGER, program TEXT, olusma REAL,
  likidite REAL, havuz TEXT, dex TEXT, mcap REAL, dondurulabilir INTEGER, vergi_bps INTEGER, ts REAL);

CREATE TABLE IF NOT EXISTS olay (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, tur TEXT, taraf TEXT, kim TEXT,
  metin TEXT, veri TEXT, onem INTEGER DEFAULT 1, tg INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_olay ON olay(ts);
CREATE INDEX IF NOT EXISTS ix_olay_tg ON olay(tg, ts);
-- 19 Kas (dış inceleme): Telegram sorgusu (tg=0 AND tur IN (...) AND id>?) 23 bin gönderilmeyen kadro olayını tarıyordu (0,5–1,2 sn)
CREATE INDEX IF NOT EXISTS ix_olay_tg_tur ON olay(tg, tur, id);

CREATE TABLE IF NOT EXISTS ajan_not (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ajan TEXT, tur TEXT, metin TEXT,
  veri TEXT, onem INTEGER DEFAULT 1);
CREATE INDEX IF NOT EXISTS ix_anot ON ajan_not(ajan, ts);
CREATE TABLE IF NOT EXISTS ajan_hafiza (ajan TEXT, k TEXT, v TEXT, ts REAL, PRIMARY KEY (ajan, k));
CREATE TABLE IF NOT EXISTS oneri (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ajan TEXT, baslik TEXT, metin TEXT,
  degisiklik TEXT, oylar TEXT, durum TEXT DEFAULT 'oylamada', karar_ts REAL, karar_notu TEXT, kaynak TEXT);
CREATE TABLE IF NOT EXISTS model (ajan TEXT, ad TEXT, ts REAL, surum INTEGER, metrik TEXT, agirlik TEXT,
  PRIMARY KEY (ajan, ad));
CREATE TABLE IF NOT EXISTS param_gecmis (ts REAL, taraf TEXT, trader_id INTEGER, puan REAL, param TEXT);
CREATE INDEX IF NOT EXISTS ix_pgecmis ON param_gecmis(taraf, ts);
CREATE INDEX IF NOT EXISTS ix_sinyal_alinan ON sinyal(alinan_ts);
CREATE INDEX IF NOT EXISTS ix_poz_sinyal ON pozisyon(sinyal_id);
CREATE TABLE IF NOT EXISTS hl_varlik (coin TEXT PRIMARY KEY, maks_kaldirac INTEGER, sz_ondalik INTEGER,
  mark REAL, mid REAL, funding REAL, oi REAL, hacim REAL, ts REAL);
"""

ARSIV_SEMA = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS mum (varlik TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL,
  PRIMARY KEY (varlik, ts)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS akis (ts REAL, kaynak TEXT, veri TEXT);
CREATE INDEX IF NOT EXISTS ix_akis ON akis(ts);
CREATE TABLE IF NOT EXISTS hl_dolum (tid TEXT, adres TEXT, ts_ms INTEGER, coin TEXT, px REAL, sz REAL, yon TEXT,
  dir TEXT, kapanan_pnl REAL, ucret REAL, start_pos REAL, PRIMARY KEY (adres, tid)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS ix_hl_dolum ON hl_dolum(adres, ts_ms);
CREATE TABLE IF NOT EXISTS hl_mum (coin TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL,
  PRIMARY KEY (coin, ts)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS gunluk (gun TEXT, tur TEXT, metin TEXT, veri TEXT, PRIMARY KEY (gun, tur));
CREATE TABLE IF NOT EXISTS raf (gun TEXT, tablo TEXT, dosya TEXT, satir INTEGER, ts REAL, PRIMARY KEY (gun, tablo));
"""


ANA_BEKLE_MS = 10000      # 10 Kas: olay döngüsündeki bağlantı yazma kilidini en çok bu kadar bekler (önceden 30 sn: 9 Kas 20:13'te
#                           tek INSERT 32,7 sn döngüyü dondurdu, sonra 40 sinyal "database is locked" ile kayboldu). Sinyal yazımı
#                           kilitliyse motor yeniden dener (motor._sinyal_yaz_bekle); iş parçacıkları 30 sn beklemeye devam eder.


def _baglan(yol: Path, ro: bool = False, ana: bool = False) -> sqlite3.Connection:
    if ro:
        c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30, check_same_thread=False)
    else:
        c = sqlite3.connect(yol, timeout=30, check_same_thread=False)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        # 3 Kas: 1,85 GB dosyada varsayılan 2 MB sayfa önbelleği indeks sayfalarını her yazımda diskten okutuyordu
        # (olay döngüsü günde 400+ kez ~1,2 sn kilitli). Ana bağlantı 128 MB, geçici tablolar bellekte.
        # 10 Kas: 128 MB yalnız ANA bağlantıya; iş parçacığı bağlantıları (havuz iş parçacığı × 2 veritabanı, hiç kapanmaz)
        # 16 MB — motor 3,4 saatte 1,6 GB özel belleğe çıkıyordu (46 iş parçacığı).
        c.execute(f"PRAGMA cache_size=-{131072 if ana else 16384}")
        c.execute("PRAGMA temp_store=MEMORY")
    c.row_factory = sqlite3.Row
    c.execute(f"PRAGMA busy_timeout={ANA_BEKLE_MS if ana else 30000}")
    return c


class DB:
    def __init__(self, yol: Path = ANA, sema: str = SEMA):
        self.yol = yol
        self._ana_tid = threading.get_ident()
        self._ana = _baglan(yol, ana=True)
        self._ana.executescript(sema)
        # 3 Kas: WAL checkpoint'i (WAL -> ana dosya kopyası + fsync) varsayılan olarak 1000 sayfada bir, o anda commit
        # eden bağlantıda çalışır; ana bağlantı olay döngüsünde olduğu için her checkpoint döngüyü kilitliyordu
        # (yedek gibi uzun okuyucu WAL'ı büyüttüğünde saniyeler). Ana bağlantıda kapalı; `checkpoint()` iş parçacığında
        # periyodik çalışır (motor 'wal' döngüsü). İş parçacığı bağlantıları varsayılanla kalır (zaten döngü dışı).
        self._ana.execute("PRAGMA wal_autocheckpoint=0")
        self._yerel = threading.local()
        # 12 Kas: ana bağlantının yazma sağlığı (motor bekçisi okur). son_yazma_ok = son başarılı ana-bağlantı yazımı,
        # yazma_hata = o andan beri art arda başarısız yazım sayısı, sizinti = geri alınan sızmış işlem sayısı.
        self.son_yazma_ok = time.time()
        self.yazma_hata = 0
        self.sizinti = 0
        self._sizinti_log = 0.0
        # 14 Kas (v3): arka plan yazıcısı. Toplu, sonucu beklenmeyen yazımlar (HL dolum arşivi, dakika mumları) olay döngüsünü
        # 0,5–1 sn kilitliyordu (yazma kilidi beklemesi + yüzlerce satır). arka_yazim açıkken xmany_arka bunları tek bir iş
        # parçacığına sıraya koyar (kendi bağlantısı, sıra korunur). Kapalıyken (varsayılan; testler) eşzamanlı yazar.
        self.arka_yazim = False
        self._arka_q: queue.Queue = queue.Queue()
        self._arka_t: threading.Thread | None = None
        self.arka_say = {"yazilan": 0, "hata": 0, "en_uzun_kuyruk": 0}
        self._kolonlar_guncelle()

    # --- bağlantı seçimi: ana iş parçacığı ana bağlantıyı, diğerleri kendi bağlantısını kullanır
    @property
    def c(self) -> sqlite3.Connection:
        if threading.get_ident() == self._ana_tid:
            return self._ana
        k = getattr(self._yerel, "c", None)
        if k is None:
            k = self._yerel.c = _baglan(self.yol)
        return k

    def thread(self, ro: bool = True) -> sqlite3.Connection:
        return _baglan(self.yol, ro=ro)

    def _kolonlar_guncelle(self):
        """Geliştirme sırasında eklenen sütunlar (ileriye dönük): (tablo, kolon, tip)."""
        for tablo, kolon, tip in EK_KOLONLAR:
            have = {r[1] for r in self._ana.execute(f"PRAGMA table_info({tablo})")}
            if have and kolon not in have:
                self._ana.execute(f"ALTER TABLE {tablo} ADD COLUMN {kolon} {tip}")
        self._ana.commit()
        # 29 Eki: veritabanında eski istatistik (sqlite_stat1) var; yeni indekslerin istatistiği yoksa planlayıcı onları
        # seçmeyebilir. 3 Kas: lab_sonuc'a özel kontrol genelleştirildi — istatistiği olmayan indeksi bulunan her tablo
        # bir kez ANALYZE edilir (ix_poz_acik_trader, ix_sinyal_varlik; sinyal 1,2 M satırda birkaç saniye, açılışta).
        try:
            if self._ana.execute("SELECT 1 FROM sqlite_master WHERE name='sqlite_stat1'").fetchone():
                eksik = {r[0] for r in self._ana.execute(
                    "SELECT m.tbl_name FROM sqlite_master m WHERE m.type='index' AND m.sql IS NOT NULL"
                    " AND NOT EXISTS (SELECT 1 FROM sqlite_stat1 s WHERE s.idx=m.name)")}
                for tablo in sorted(eksik):
                    self._ana.execute(f"ANALYZE {tablo}")
                if eksik:
                    self._ana.commit()
        except sqlite3.Error:
            pass

    @contextmanager
    def _sure(self, sql: str):
        """3 Kas: ana iş parçacığında (olay döngüsü) YAVAS_SN'den uzun süren çağrı günlüğe: hangi SQL, kaç sn.
        Kilit dökümü yalnız 'db.execute'ta' diyordu; okuma mı, yazma kilidi beklemesi mi, checkpoint mi ayrılamıyordu."""
        if threading.get_ident() != self._ana_tid:
            yield
            return
        t0 = time.monotonic()
        try:
            yield
        finally:
            gec = time.monotonic() - t0
            if gec > YAVAS_SN:
                log.warning("yavaş DB çağrısı (olay döngüsü) %.2f sn: %s", gec, " ".join(sql.split())[:110])

    # --- 12 Kas: SIZMIŞ İŞLEM KORUMASI
    # Python sqlite3 (eski işlem kipi) INSERT/UPDATE/DELETE öncesi örtük BEGIN atar. Yazma kilidi alınamazsa ("database is
    # locked") işlem AÇIK KALIR; ardından gelen ilk SELECT o anın anlık görüntüsünü sabitler. Başka bağlantı yazdıkça bu
    # bağlantının her yazımı anında SQLITE_BUSY_SNAPSHOT ("database is locked", meşgul beklemesi işe yaramaz) alır ve
    # okumaları eski veriyi görür. 12 Kas 00:26–08:15: ana bağlantı böyle takıldı -> 8 saat sinyal yazılamadı, işlem
    # açılıp kapanmadı, haberci (Telegram) her turda çöktü, WAL 724 MB'ta kaldı; motor "canlı" göründüğü için kimse fark etmedi.
    def _tx_icinde(self) -> bool:
        return bool(getattr(self._yerel, "tx", 0)) if threading.get_ident() != self._ana_tid else bool(getattr(self, "_ana_tx", 0))

    def _sizinti_temizle(self, c: sqlite3.Connection):
        """tx() dışında açık işlem = sızıntı (otomatik kipte SELECT işlem açmaz): geri al, kayda geç."""
        if c.in_transaction and not self._tx_icinde():
            try:
                c.rollback()
            except sqlite3.Error:
                pass
            self.sizinti += 1
            if time.time() - self._sizinti_log > 60:
                self._sizinti_log = time.time()
                log.warning("sızmış veritabanı işlemi geri alındı (%s, toplam %d): eski anlık görüntü temizlendi",
                            self.yol.name, self.sizinti)

    def _yaz(self, c: sqlite3.Connection, fn):
        """Yazım + commit; hata olursa işlem geri alınır (açık kalıp bağlantıyı kilitlemesin)."""
        ana = threading.get_ident() == self._ana_tid
        self._sizinti_temizle(c)
        try:
            r = fn()
            if not self._tx_icinde():
                c.commit()
        except BaseException:
            if c.in_transaction and not self._tx_icinde():
                try:
                    c.rollback()
                except sqlite3.Error:
                    pass
            if ana:
                self.yazma_hata += 1
            raise
        if ana:
            self.son_yazma_ok = time.time()
            self.yazma_hata = 0
        return r

    def kurtar(self):
        """Bekçi için: ana bağlantıdaki açık işlemi zorla geri al (tx() içinde değilken)."""
        c = self._ana
        if c.in_transaction and not getattr(self, "_ana_tx", 0):
            try:
                c.rollback()
                log.warning("bekçi: ana bağlantıdaki açık işlem zorla geri alındı")
            except sqlite3.Error:
                log.exception("bekçi: geri alma başarısız")

    def q(self, sql: str, args: Iterable = ()) -> list[dict]:
        with self._sure(sql):
            c = self.c
            self._sizinti_temizle(c)
            return [dict(r) for r in c.execute(sql, tuple(args)).fetchall()]

    def one(self, sql: str, args: Iterable = ()) -> dict | None:
        with self._sure(sql):
            c = self.c
            self._sizinti_temizle(c)
            r = c.execute(sql, tuple(args)).fetchone()
        return dict(r) if r else None

    def val(self, sql: str, args: Iterable = (), vars=None):
        with self._sure(sql):
            c = self.c
            self._sizinti_temizle(c)
            r = c.execute(sql, tuple(args)).fetchone()
        return r[0] if r and r[0] is not None else vars

    def sil(self, sql: str, args: Iterable = ()) -> int:
        """Değiştirilen/silinen satır sayısı (x() son eklenen rowid döndürür; DELETE için yanıltıcı)."""
        with self._sure(sql):
            c = self.c
            cur = self._yaz(c, lambda: c.execute(sql, tuple(args)))
        return max(0, cur.rowcount)

    def x(self, sql: str, args: Iterable = ()) -> int:
        with self._sure(sql):
            c = self.c
            cur = self._yaz(c, lambda: c.execute(sql, tuple(args)))
        return cur.lastrowid

    def xmany(self, sql: str, rows: list):
        if rows:
            with self._sure(f"[{len(rows)} satır] {sql}"):
                c = self.c
                self._yaz(c, lambda: c.executemany(sql, rows))

    def xmany_arka(self, sql: str, rows: list):
        """Sonucu beklenmeyen toplu yazım. arka_yazim açıksa ve çağıran ana iş parçacığıysa (olay döngüsü) yazım arka plan
        iş parçacığına bırakılır; değilse xmany gibi hemen yazar. Para yolu ve okunup hemen kullanılan yazımlar için DEĞİL."""
        if not rows:
            return
        if not self.arka_yazim or threading.get_ident() != self._ana_tid:
            return self.xmany(sql, rows)
        if self._arka_t is None or not self._arka_t.is_alive():
            self._arka_t = threading.Thread(target=self._arka_dongu, name=f"db-arka-{self.yol.stem}", daemon=True)
            self._arka_t.start()
        self._arka_q.put((sql, list(rows)))
        self.arka_say["en_uzun_kuyruk"] = max(self.arka_say["en_uzun_kuyruk"], self._arka_q.qsize())

    def _arka_dongu(self):
        while True:
            sql, rows = self._arka_q.get()
            try:
                for deneme in range(3):
                    try:
                        self.xmany(sql, rows)
                        self.arka_say["yazilan"] += len(rows)
                        break
                    except sqlite3.OperationalError as e:      # yazma kilidi: kısa bekleyip yeniden (iş parçacığında, döngü dışı)
                        if deneme == 2 or not any(k in str(e).lower() for k in ("locked", "busy")):
                            raise
                        log.info("arka plan yazımı bekliyor (%s): %s", self.yol.name, e)
                        time.sleep(2.0)
            except Exception:  # noqa: BLE001
                self.arka_say["hata"] += 1
                log.exception("arka plan yazımı başarısız (%d satır atıldı): %s", len(rows), " ".join(sql.split())[:90])
            finally:
                self._arka_q.task_done()

    def arka_bosalt(self, sure: float = 15.0) -> bool:
        """Sıradaki arka plan yazımlarının bitmesini bekler (kapanış, testler). Döner: sıra boşaldı mı."""
        son = time.monotonic() + sure
        while self._arka_q.unfinished_tasks and time.monotonic() < son:
            time.sleep(0.02)
        return not self._arka_q.unfinished_tasks

    def checkpoint(self) -> tuple | None:
        """3 Kas: WAL checkpoint, ana döngü dışında (iş parçacığı, kendi bağlantısı). PASSIVE: okuyucuları/yazıcıyı
        beklemez, kopyalayabildiği kadar kopyalar. WAL çok büyüdüyse uyarı (uzun okuyucu: yedek, büyük sorgu)."""
        c = _baglan(self.yol)
        wal = self.yol.parent / (self.yol.name + "-wal")
        try:
            r = c.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
            # 9 Kas: PASSIVE dosyayı küçültmez; büyük toplu yazımdan sonra her şey kopyalandığı halde WAL 383 MB kalıyor ve
            # 30 sn'de bir uyarı veriyordu. Tamamı kopyalandıysa kısa bekleme ile TRUNCATE (meşgulse sonraki tura kalır).
            if r and r[0] == 0 and r[1] == r[2] and wal.exists() and wal.stat().st_size / 1e6 > WAL_UYARI_MB:
                c.execute("PRAGMA busy_timeout=1000")
                r = c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() or r
        finally:
            c.close()
        try:
            mb = wal.stat().st_size / 1e6
            if mb > WAL_UYARI_MB:
                log.warning("WAL %.0f MB (checkpoint tamamlanamıyor: meşgul=%s, günlük=%s, kopyalanan=%s)", mb, *r)
        except OSError:
            pass
        return tuple(r) if r else None

    @contextmanager
    def tx(self):
        c = self.c
        ana = threading.get_ident() == self._ana_tid
        self._sizinti_temizle(c)
        c.execute("BEGIN IMMEDIATE")
        if ana:
            self._ana_tx = getattr(self, "_ana_tx", 0) + 1
        else:
            self._yerel.tx = getattr(self._yerel, "tx", 0) + 1
        try:
            yield c
            c.execute("COMMIT")
        except BaseException:
            if c.in_transaction:            # 12 Kas: ROLLBACK hatası asıl hatayı örtmesin
                try:
                    c.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
            raise
        finally:
            if ana:
                self._ana_tx -= 1
            else:
                self._yerel.tx -= 1

    def ekle(self, tablo: str, veri: dict) -> int:
        k = list(veri)
        return self.x(f"INSERT INTO {tablo} ({','.join(k)}) VALUES ({','.join('?' * len(k))})",
                      [_js(veri[x]) for x in k])

    def guncelle(self, tablo: str, id_: int, veri: dict):
        if veri:
            self.x(f"UPDATE {tablo} SET {','.join(f'{k}=?' for k in veri)} WHERE id=?",
                   [_js(v) for v in veri.values()] + [id_])

    # --- meta
    def meta(self, k: str, vars=None):
        v = self.val("SELECT v FROM meta WHERE k=?", (k,))
        if v is None:
            return vars
        try:
            return json.loads(v)
        except (TypeError, json.JSONDecodeError):
            return v

    def meta_yaz(self, k: str, v: Any):
        self.x("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, json.dumps(v)))

    def olay(self, tur: str, metin: str, taraf: str | None = None, kim: str | None = None, veri: Any = None,
             onem: int = 1) -> int:
        return self.ekle("olay", dict(ts=time.time(), tur=tur, taraf=taraf, kim=kim, metin=metin, veri=veri, onem=onem))

    def yedekle(self, klasor: Path, tut: int = 3) -> tuple[Path | None, str]:
        """Günlük tutarlı yedek (SQLite yedekleme API'si: WAL'da yazımı durdurmaz) + quick_check; son `tut` yedek kalır.
        24 Eki: canlı veritabanının hiç yedeği yoktu (ani kapanmalar / disk hataları yaşanan makinede). Döner: (dosya, kontrol)."""
        klasor.mkdir(parents=True, exist_ok=True)
        hedef = klasor / f"{self.yol.stem}_{time.strftime('%Y%m%d')}.db"
        if hedef.exists():
            return hedef, "zaten var"
        # 5 Kas: yarım kalan önceki denemeler (motor yedek sürerken yeniden başlarsa .tmp ve WAL'i kalıyordu, 7,9 GB birikti)
        for eski in klasor.glob(f"{self.yol.stem}_*.db.tmp*"):
            try:
                eski.unlink()
            except OSError:
                pass
        tmp = hedef.with_suffix(".db.tmp")
        kaynak = _baglan(self.yol, ro=True)
        try:
            dst = sqlite3.connect(tmp)
            try:
                # 5 Kas: parça parça kopya kaynak başka bağlantıdan her yazıldığında baştan başlıyordu (2 Kas 8149 sn, 4–5 Kas hiç
                # bitmedi). Tek adımda tutarlı anlık görüntü; WAL'da yazımı durdurmaz.
                kaynak.backup(dst)
                kontrol = dst.execute("PRAGMA quick_check").fetchone()[0]
            finally:
                dst.close()
        finally:
            kaynak.close()
        tmp.replace(hedef)
        # 5 Kas: budama yalnız günlük yedekler (etre2_YYYYMMDD.db); kasa sıfırlama öncesi yedekleri elle silinir
        gunluk = [p for p in klasor.glob(f"{self.yol.stem}_*.db") if re.fullmatch(r".*_\d{8}\.db", p.name)]
        for eski in sorted(gunluk)[:-tut]:
            try:
                eski.unlink()
            except OSError:
                pass
        return hedef, kontrol

    def kapat(self):
        if not self.arka_bosalt():
            log.warning("kapanışta arka plan yazımları bitmedi (%s): %d iş kaldı", self.yol.name, self._arka_q.unfinished_tasks)
        try:
            self._ana.close()
        except sqlite3.Error:
            pass


def _js(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


EK_KOLONLAR: list[tuple[str, str, str]] = [
    # ("pozisyon", "yeni_kolon", "REAL"),
    ("token", "risk", "TEXT"),        # 2 Kas: güvenlik bayrakları (fiyat.guvenlik; '' = temiz, NULL = bakılmadı)
]


def jl(s, vars=None):
    """JSON metni -> nesne (bozuksa varsayılan)."""
    if s is None or s == "":
        return {} if vars is None else vars
    if isinstance(s, (dict, list)):
        return s
    try:
        return json.loads(s)
    except (TypeError, json.JSONDecodeError):
        return {} if vars is None else vars
