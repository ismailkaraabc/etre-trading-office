"""ARŞİV ODASI: her şeyin kayıt altına alındığı veri merkezi (etre/data/arsiv.db, SQLite WAL).

İlke: ham ve yorumsuz kayıt. Yıllar sonra "o gün ne oldu" sorusuna cevap verebilmek için canlı sistemden
anlık görüntüler (kasa, kadro, pozisyonlar, sağlık), laboratuvar sonuçları, Hyperliquid piyasa/trader verisi,
ajan notları ve mesajları, öneriler ve kararlar burada toplanır. Geceleri bir önceki günün kayıtları
data/arsiv/YYYY-MM/ altına sıkıştırılmış JSONL olarak "rafa" kaldırılır (veritabanı budansa da raf kalır).

Genel tablolar:
  kayit  (ts, kaynak, tur, anahtar, veri)   : olay / anlık görüntü (JSON)
  olcum  (ts, seri, deger, etiket)           : zaman serisi (sayılar) - uzun vadeli grafikler
  ajan_not, ajan_mesaj, oneri, karar, oda_olay, rapor
Laboratuvarların kendi tabloları (lab1_*, hl_*) ilgili modüllerde tanımlanır ve aynı dosyada tutulur.
Erişim: Arsiv.kaydet / olc / sorgu / ara / seri ... ve "araştırma" API'si (bir çalışan oraya gidip veri inceler):
  Arsiv.arastir(soru) -> özet tablo (kaynak, tür, adet, ilk/son kayıt) + örnek satırlar.
"""
from __future__ import annotations

import gzip
import json
import logging
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("arsiv")

SCHEMA = """
CREATE TABLE IF NOT EXISTS kayit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kaynak TEXT, tur TEXT, anahtar TEXT,
    veri TEXT);
CREATE INDEX IF NOT EXISTS idx_kayit_ts ON kayit(ts);
CREATE INDEX IF NOT EXISTS idx_kayit_tur ON kayit(kaynak, tur, ts);
CREATE INDEX IF NOT EXISTS idx_kayit_key ON kayit(anahtar, ts);
CREATE TABLE IF NOT EXISTS olcum (ts REAL, seri TEXT, deger REAL, etiket TEXT);
CREATE INDEX IF NOT EXISTS idx_olcum ON olcum(seri, ts);
CREATE TABLE IF NOT EXISTS ajan_not (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ajan TEXT, tur TEXT, metin TEXT,
    veri TEXT, onem INTEGER DEFAULT 1, okundu INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_not ON ajan_not(ajan, ts);
CREATE TABLE IF NOT EXISTS ajan_mesaj (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kimden TEXT, kime TEXT, konu TEXT,
    metin TEXT, veri TEXT, okundu INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_mesaj ON ajan_mesaj(kime, okundu, ts);
CREATE TABLE IF NOT EXISTS oneri (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, ajan TEXT, baslik TEXT, metin TEXT,
    uygula TEXT, durum TEXT DEFAULT 'bekliyor', karar_ts REAL, karar_not TEXT, toplanti_id INTEGER);
CREATE TABLE IF NOT EXISTS karar (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, oneri_id INTEGER, karar TEXT,
    sonuc TEXT, veri TEXT);
CREATE TABLE IF NOT EXISTS oda_olay (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, oda TEXT, kim TEXT, olay TEXT,
    neden TEXT, veri TEXT);
CREATE INDEX IF NOT EXISTS idx_oda ON oda_olay(oda, ts);
CREATE TABLE IF NOT EXISTS rapor (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, tur TEXT, baslik TEXT, metin TEXT,
    veri TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS raf (gun TEXT, tablo TEXT, dosya TEXT, satir INTEGER, ts REAL, PRIMARY KEY (gun, tablo));
"""


class Arsiv:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._tl = threading.local()
        self._main = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        self._main.row_factory = sqlite3.Row
        if self.path != ":memory:":
            self._main.execute("PRAGMA journal_mode=WAL")
            self._main.execute("PRAGMA synchronous=NORMAL")
        self._main.executescript(SCHEMA)
        self._main.commit()
        self._lock = threading.RLock()
        self.counts = {"kayit": 0, "olcum": 0, "not": 0, "mesaj": 0}

    # ---------------------------------------------------------------- bağlantı
    @property
    def db(self) -> sqlite3.Connection:
        c = getattr(self._tl, "conn", None)
        return c if c is not None else self._main

    def thread_conn(self):
        """İş parçacığında: kendi bağlantısı (olay döngüsünün bağlantısı kilitlenmesin)."""
        arsiv = self

        class _Ctx:
            def __enter__(self_inner):
                if arsiv.path == ":memory:" or getattr(arsiv._tl, "conn", None) is not None:
                    self_inner.own = None
                    return arsiv
                c = sqlite3.connect(arsiv.path, timeout=30, check_same_thread=False)
                c.row_factory = sqlite3.Row
                arsiv._tl.conn = c
                self_inner.own = c
                return arsiv

            def __exit__(self_inner, *a):
                if self_inner.own is not None:
                    try:
                        self_inner.own.commit()
                    finally:
                        arsiv._tl.conn = None
                        self_inner.own.close()
        return _Ctx()

    def executescript(self, sql: str):
        with self._lock:
            self.db.executescript(sql)
            self.db.commit()

    def q(self, sql: str, args=()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, args=()) -> dict | None:
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def x(self, sql: str, args=()) -> int:
        with self._lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur.lastrowid

    def xmany(self, sql: str, rows: list) -> int:
        if not rows:
            return 0
        with self._lock:
            self.db.executemany(sql, rows)
            self.db.commit()
        return len(rows)

    def get_meta(self, k: str, default=None):
        r = self.one("SELECT value FROM meta WHERE key=?", (k,))
        return r["value"] if r else default

    def set_meta(self, k: str, v):
        self.x("INSERT INTO meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))

    # ---------------------------------------------------------------- kayıt
    def kaydet(self, kaynak: str, tur: str, veri, anahtar: str | None = None, ts: float | None = None) -> int:
        self.counts["kayit"] += 1
        return self.x("INSERT INTO kayit(ts, kaynak, tur, anahtar, veri) VALUES (?,?,?,?,?)",
                      (ts or time.time(), kaynak, tur, anahtar, json.dumps(veri, ensure_ascii=False, default=str)))

    def kaydet_coklu(self, kaynak: str, tur: str, items: list[tuple], ts: float | None = None) -> int:
        """items: [(anahtar, veri), ...]"""
        now = ts or time.time()
        self.counts["kayit"] += len(items)
        return self.xmany("INSERT INTO kayit(ts, kaynak, tur, anahtar, veri) VALUES (?,?,?,?,?)",
                          [(now, kaynak, tur, k, json.dumps(v, ensure_ascii=False, default=str)) for k, v in items])

    def son(self, kaynak: str, tur: str, anahtar: str | None = None) -> dict | None:
        sql, args = "SELECT * FROM kayit WHERE kaynak=? AND tur=?", [kaynak, tur]
        if anahtar is not None:
            sql += " AND anahtar=?"
            args.append(anahtar)
        r = self.one(sql + " ORDER BY id DESC LIMIT 1", tuple(args))
        if r:
            r["veri"] = json.loads(r["veri"] or "null")
        return r

    def sorgu(self, kaynak: str | None = None, tur: str | None = None, anahtar: str | None = None,
              since: float = 0.0, until: float | None = None, limit: int = 500) -> list[dict]:
        sql, args = "SELECT * FROM kayit WHERE ts>=?", [since]
        if until:
            sql += " AND ts<=?"
            args.append(until)
        if kaynak:
            sql += " AND kaynak=?"
            args.append(kaynak)
        if tur:
            sql += " AND tur=?"
            args.append(tur)
        if anahtar:
            sql += " AND anahtar=?"
            args.append(anahtar)
        rows = self.q(sql + " ORDER BY ts DESC LIMIT ?", (*args, limit))
        for r in rows:
            try:
                r["veri"] = json.loads(r["veri"] or "null")
            except ValueError:
                pass
        return rows

    # ---------------------------------------------------------------- ölçüm (zaman serisi)
    def olc(self, seri: str, deger: float, etiket: str | None = None, ts: float | None = None):
        self.counts["olcum"] += 1
        self.x("INSERT INTO olcum(ts, seri, deger, etiket) VALUES (?,?,?,?)", (ts or time.time(), seri, float(deger), etiket))

    def olc_coklu(self, rows: list[tuple], ts: float | None = None):
        """rows: [(seri, deger, etiket), ...]"""
        now = ts or time.time()
        self.counts["olcum"] += len(rows)
        self.xmany("INSERT INTO olcum(ts, seri, deger, etiket) VALUES (?,?,?,?)",
                   [(now, s, float(d), e) for s, d, e in rows if d is not None])

    def seri(self, seri: str, since: float, until: float | None = None, etiket: str | None = None,
             limit: int = 5000) -> list[tuple]:
        sql, args = "SELECT ts, deger, etiket FROM olcum WHERE seri=? AND ts>=?", [seri, since]
        if until:
            sql += " AND ts<=?"
            args.append(until)
        if etiket is not None:
            sql += " AND etiket=?"
            args.append(etiket)
        rows = self.q(sql + " ORDER BY ts LIMIT ?", (*args, limit))
        return [(r["ts"], r["deger"], r["etiket"]) for r in rows]

    def seri_son(self, seri: str, etiket: str | None = None) -> tuple | None:
        sql, args = "SELECT ts, deger, etiket FROM olcum WHERE seri=?", [seri]
        if etiket is not None:
            sql += " AND etiket=?"
            args.append(etiket)
        r = self.one(sql + " ORDER BY ts DESC LIMIT 1", tuple(args))
        return (r["ts"], r["deger"], r["etiket"]) if r else None

    def seriler(self) -> list[dict]:
        return self.q("SELECT seri, COUNT(*) n, MIN(ts) ilk, MAX(ts) son FROM olcum GROUP BY seri ORDER BY seri")

    # ---------------------------------------------------------------- ajan notları / mesajları
    def not_yaz(self, ajan: str, tur: str, metin: str, veri=None, onem: int = 1) -> int:
        self.counts["not"] += 1
        return self.x("INSERT INTO ajan_not(ts, ajan, tur, metin, veri, onem) VALUES (?,?,?,?,?,?)",
                      (time.time(), ajan, tur, metin, json.dumps(veri, ensure_ascii=False, default=str) if veri is not None else None,
                       int(onem)))

    def notlar(self, ajan: str | None = None, since: float = 0.0, limit: int = 200, okunmamis: bool = False) -> list[dict]:
        sql, args = "SELECT * FROM ajan_not WHERE ts>=?", [since]
        if ajan:
            sql += " AND ajan=?"
            args.append(ajan)
        if okunmamis:
            sql += " AND okundu=0"
        rows = self.q(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))
        for r in rows:
            try:
                r["veri"] = json.loads(r["veri"]) if r["veri"] else None
            except ValueError:
                pass
        return rows

    def notlari_okundu(self, ajan: str, until: float):
        self.x("UPDATE ajan_not SET okundu=1 WHERE ajan=? AND ts<=?", (ajan, until))

    def mesaj_gonder(self, kimden: str, kime: str, konu: str, metin: str, veri=None) -> int:
        self.counts["mesaj"] += 1
        return self.x("INSERT INTO ajan_mesaj(ts, kimden, kime, konu, metin, veri) VALUES (?,?,?,?,?,?)",
                      (time.time(), kimden, kime, konu, metin,
                       json.dumps(veri, ensure_ascii=False, default=str) if veri is not None else None))

    def gelen_kutusu(self, kime: str, okunmamis: bool = True, limit: int = 100) -> list[dict]:
        rows = self.q("SELECT * FROM ajan_mesaj WHERE (kime=? OR kime='*')" + (" AND okundu=0" if okunmamis else "")
                      + " ORDER BY id LIMIT ?", (kime, limit))
        for r in rows:
            try:
                r["veri"] = json.loads(r["veri"]) if r["veri"] else None
            except ValueError:
                pass
        return rows

    def mesaj_okundu(self, ids: list[int]):
        if ids:
            self.xmany("UPDATE ajan_mesaj SET okundu=1 WHERE id=?", [(i,) for i in ids])

    def mesajlar(self, since: float = 0.0, limit: int = 200) -> list[dict]:
        return self.q("SELECT * FROM ajan_mesaj WHERE ts>=? ORDER BY id DESC LIMIT ?", (since, limit))

    # ---------------------------------------------------------------- öneri / karar
    def oneri_ekle(self, ajan: str, baslik: str, metin: str, uygula: dict | None = None,
                   toplanti_id: int | None = None) -> int:
        return self.x("INSERT INTO oneri(ts, ajan, baslik, metin, uygula, toplanti_id) VALUES (?,?,?,?,?,?)",
                      (time.time(), ajan, baslik, metin, json.dumps(uygula or {}, ensure_ascii=False), toplanti_id))

    def oneriler(self, durum: str | None = "bekliyor", limit: int = 100) -> list[dict]:
        sql, args = "SELECT * FROM oneri", []
        if durum:
            sql += " WHERE durum=?"
            args.append(durum)
        rows = self.q(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))
        for r in rows:
            try:
                r["uygula"] = json.loads(r["uygula"] or "{}")
            except ValueError:
                r["uygula"] = {}
        return rows

    def oneri(self, oid: int) -> dict | None:
        r = self.one("SELECT * FROM oneri WHERE id=?", (oid,))
        if r:
            try:
                r["uygula"] = json.loads(r["uygula"] or "{}")
            except ValueError:
                r["uygula"] = {}
        return r

    def oneri_karar(self, oid: int, durum: str, notu: str = "", sonuc: str = "", veri=None):
        self.x("UPDATE oneri SET durum=?, karar_ts=?, karar_not=? WHERE id=?", (durum, time.time(), notu, oid))
        self.x("INSERT INTO karar(ts, oneri_id, karar, sonuc, veri) VALUES (?,?,?,?,?)",
               (time.time(), oid, durum, sonuc, json.dumps(veri, ensure_ascii=False, default=str) if veri is not None else None))

    def karar_ekle(self, karar: str, sonuc: str = "", veri=None, oneri_id: int | None = None) -> int:
        """Öneriye bağlı olmayan müdür kararı (canlı ayar, trader ekle / çıkar): 'Son kararlar'da görünür. veri.baslik başlıktır."""
        return self.x("INSERT INTO karar(ts, oneri_id, karar, sonuc, veri) VALUES (?,?,?,?,?)",
                      (time.time(), oneri_id, karar, sonuc, json.dumps(veri, ensure_ascii=False, default=str) if veri is not None else None))

    def kararlar(self, limit: int = 100) -> list[dict]:
        rows = self.q("SELECT k.*, o.baslik, o.ajan FROM karar k LEFT JOIN oneri o ON o.id=k.oneri_id ORDER BY k.id DESC LIMIT ?",
                      (limit,))
        for r in rows:
            if not r.get("baslik") and r.get("veri"):
                try:
                    r["baslik"] = (json.loads(r["veri"]) or {}).get("baslik") or ""
                except (ValueError, AttributeError):
                    pass
        return rows

    # ---------------------------------------------------------------- oda olayları / raporlar
    def oda_olay_ekle(self, oda: str, kim: str, olay: str, neden: str = "", veri=None) -> int:
        return self.x("INSERT INTO oda_olay(ts, oda, kim, olay, neden, veri) VALUES (?,?,?,?,?,?)",
                      (time.time(), oda, kim, olay, neden, json.dumps(veri, ensure_ascii=False, default=str) if veri is not None else None))

    def oda_olaylari(self, oda: str | None = None, since: float = 0.0, limit: int = 100) -> list[dict]:
        sql, args = "SELECT * FROM oda_olay WHERE ts>=?", [since]
        if oda:
            sql += " AND oda=?"
            args.append(oda)
        return self.q(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))

    def rapor_yaz(self, tur: str, baslik: str, metin: str, veri=None) -> int:
        return self.x("INSERT INTO rapor(ts, tur, baslik, metin, veri) VALUES (?,?,?,?,?)",
                      (time.time(), tur, baslik, metin, json.dumps(veri, ensure_ascii=False, default=str) if veri is not None else None))

    def raporlar(self, tur: str | None = None, limit: int = 30) -> list[dict]:
        sql, args = "SELECT id, ts, tur, baslik, metin FROM rapor", []
        if tur:
            sql += " WHERE tur=?"
            args.append(tur)
        return self.q(sql + " ORDER BY id DESC LIMIT ?", (*args, limit))

    # ---------------------------------------------------------------- araştırma (arşiv odasına gidip bakmak)
    def envanter(self) -> dict:
        out = {"tablolar": {}, "kaynaklar": [], "seriler": self.seriler()[:200]}
        for t in self.q("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            n = self.one(f"SELECT COUNT(*) n FROM \"{t['name']}\"")
            out["tablolar"][t["name"]] = n["n"] if n else None
        out["kaynaklar"] = self.q("SELECT kaynak, tur, COUNT(*) n, MIN(ts) ilk, MAX(ts) son FROM kayit GROUP BY kaynak, tur "
                                  "ORDER BY kaynak, tur")
        try:
            out["boyut_mb"] = round(Path(self.path).stat().st_size / 1e6, 1)
        except OSError:
            out["boyut_mb"] = None
        out["raf"] = self.q("SELECT gun, COUNT(*) dosya, SUM(satir) satir FROM raf GROUP BY gun ORDER BY gun DESC LIMIT 60")
        return out

    def ara(self, metin: str, limit: int = 100) -> dict:
        """Serbest arama: notlar, mesajlar, kayıt anahtarları, raporlar."""
        like = f"%{metin}%"
        return {"notlar": self.q("SELECT ts, ajan, tur, metin FROM ajan_not WHERE metin LIKE ? ORDER BY id DESC LIMIT ?", (like, limit)),
                "mesajlar": self.q("SELECT ts, kimden, kime, konu, metin FROM ajan_mesaj WHERE metin LIKE ? OR konu LIKE ? "
                                   "ORDER BY id DESC LIMIT ?", (like, like, limit)),
                "kayitlar": self.q("SELECT ts, kaynak, tur, anahtar FROM kayit WHERE anahtar LIKE ? OR veri LIKE ? "
                                   "ORDER BY id DESC LIMIT ?", (like, like, limit)),
                "raporlar": self.q("SELECT ts, tur, baslik FROM rapor WHERE baslik LIKE ? OR metin LIKE ? ORDER BY id DESC LIMIT ?",
                                   (like, like, limit)),
                "oneriler": self.q("SELECT ts, ajan, baslik, durum FROM oneri WHERE baslik LIKE ? OR metin LIKE ? "
                                   "ORDER BY id DESC LIMIT ?", (like, like, limit))}

    # ---------------------------------------------------------------- raf (gece dışa aktarma) ve budama
    def rafa_kaldir(self, gun: str | None = None, folder: Path | None = None) -> dict:
        """Bir günün (varsayılan dün) kayıtlarını data/arsiv/YYYY-MM/<gün>-<tablo>.jsonl.gz olarak yaz (idempotent)."""
        if self.path == ":memory:":
            return {}
        folder = Path(folder) if folder else Path(self.path).parent / "arsiv"
        day = datetime.strptime(gun, "%Y-%m-%d") if gun else (datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                                                             - timedelta(days=1))
        g = day.strftime("%Y-%m-%d")
        t0, t1 = day.timestamp(), (day + timedelta(days=1)).timestamp()
        out = {}
        for tablo in ("kayit", "olcum", "ajan_not", "ajan_mesaj", "oda_olay", "rapor", "oneri", "karar"):
            if self.one("SELECT 1 FROM raf WHERE gun=? AND tablo=?", (g, tablo)):
                continue
            rows = self.q(f"SELECT * FROM {tablo} WHERE ts>=? AND ts<? ORDER BY ts", (t0, t1))
            if not rows:
                continue
            d = folder / day.strftime("%Y-%m")
            d.mkdir(parents=True, exist_ok=True)
            fp = d / f"{g}-{tablo}.jsonl.gz"
            with gzip.open(fp, "wt", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            self.x("INSERT OR REPLACE INTO raf(gun, tablo, dosya, satir, ts) VALUES (?,?,?,?,?)",
                   (g, tablo, str(fp), len(rows), time.time()))
            out[tablo] = len(rows)
        return out

    def buda(self, keep_days: int) -> int:
        """keep_days'ten eski ve rafa kaldırılmış günlerin satırlarını sil (yalnız kayıt ve ölçüm; notlar/kararlar kalır)."""
        cut = time.time() - keep_days * 86400
        n = 0
        for tablo in ("kayit", "olcum"):
            days = {r["gun"] for r in self.q("SELECT gun FROM raf WHERE tablo=?", (tablo,))}
            cutd = datetime.fromtimestamp(cut).strftime("%Y-%m-%d")
            old = [g for g in days if g < cutd]
            for g in old:
                t0 = datetime.strptime(g, "%Y-%m-%d").timestamp()
                with self._lock:
                    cur = self.db.execute(f"DELETE FROM {tablo} WHERE ts>=? AND ts<?", (t0, t0 + 86400))
                    self.db.commit()
                n += cur.rowcount or 0
        return n

    def close(self):
        try:
            self._main.close()
        except Exception:  # noqa: BLE001
            pass
