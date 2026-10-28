"""Veritabanı: `veri/etre2.db` (canlı durum + v2 geçmişi) ve `veri/arsiv.db` (v1 arşivi, eski mumlar, ham akışlar).

Kurallar (v1 dersleri):
  * WAL + tek yazıcı bağlantı (olay döngüsü). Ağır sorgu çalıştıran her iş parçacığı KENDİ bağlantısını kullanır
    (`DB.thread()`); ana bağlantıyı başka iş parçacığıyla paylaşmak olay döngüsünü saniyelerce durdurur.
  * Şema ekleme-uyumlu: yeni sütun `_kolon_ekle` ile eklenir, eski dosya bozulmaz (motor durmadan geliştirme).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

from . import VERI

ANA = VERI / "etre2.db"
ARSIV = VERI / "arsiv.db"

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

CREATE TABLE IF NOT EXISTS lab_sonuc (pozisyon_id INTEGER, taraf TEXT, trader_id INTEGER, kol TEXT, sonuc REAL,
  acilis_ts REAL, cikis_ts REAL, neden TEXT, bant INTEGER, bosluk INTEGER DEFAULT 0, kaynak TEXT DEFAULT 'v2',
  PRIMARY KEY (pozisyon_id, kol));
CREATE INDEX IF NOT EXISTS ix_lsonuc ON lab_sonuc(taraf, trader_id, kol, cikis_ts);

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


def _baglan(yol: Path, ro: bool = False) -> sqlite3.Connection:
    if ro:
        c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30, check_same_thread=False)
    else:
        c = sqlite3.connect(yol, timeout=30, check_same_thread=False)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=30000")
    return c


class DB:
    def __init__(self, yol: Path = ANA, sema: str = SEMA):
        self.yol = yol
        self._ana_tid = threading.get_ident()
        self._ana = _baglan(yol)
        self._ana.executescript(sema)
        self._yerel = threading.local()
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

    def q(self, sql: str, args: Iterable = ()) -> list[dict]:
        return [dict(r) for r in self.c.execute(sql, tuple(args)).fetchall()]

    def one(self, sql: str, args: Iterable = ()) -> dict | None:
        r = self.c.execute(sql, tuple(args)).fetchone()
        return dict(r) if r else None

    def val(self, sql: str, args: Iterable = (), vars=None):
        r = self.c.execute(sql, tuple(args)).fetchone()
        return r[0] if r and r[0] is not None else vars

    def sil(self, sql: str, args: Iterable = ()) -> int:
        """Değiştirilen/silinen satır sayısı (x() son eklenen rowid döndürür; DELETE için yanıltıcı)."""
        cur = self.c.execute(sql, tuple(args))
        self.c.commit()
        return max(0, cur.rowcount)

    def x(self, sql: str, args: Iterable = ()) -> int:
        cur = self.c.execute(sql, tuple(args))
        self.c.commit()
        return cur.lastrowid

    def xmany(self, sql: str, rows: list):
        if rows:
            self.c.executemany(sql, rows)
            self.c.commit()

    @contextmanager
    def tx(self):
        c = self.c
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise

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
        tmp = hedef.with_suffix(".db.tmp")
        kaynak = _baglan(self.yol, ro=True)
        try:
            dst = sqlite3.connect(tmp)
            try:
                kaynak.backup(dst, pages=4096, sleep=0.01)
                kontrol = dst.execute("PRAGMA quick_check").fetchone()[0]
            finally:
                dst.close()
        finally:
            kaynak.close()
        tmp.replace(hedef)
        for eski in sorted(klasor.glob(f"{self.yol.stem}_*.db"))[:-tut]:
            try:
                eski.unlink()
            except OSError:
                pass
        return hedef, kontrol

    def kapat(self):
        try:
            self._ana.close()
        except sqlite3.Error:
            pass


def _js(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


EK_KOLONLAR: list[tuple[str, str, str]] = [
    # ("pozisyon", "yeni_kolon", "REAL"),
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
