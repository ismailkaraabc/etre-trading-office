"""Ölçüm katmanı (11 Ekim): HER sinyalin (alım ve satım, girilsin girilmesin) sonrasında fiyat ne yaptı.

Amaç: "şu tür işlemler kazandırır mıydı?" sorusu her zaman geriye dönük cevaplanabilsin. Kaynak yalnız yerel mumlar
(paths.py, GeckoTerminal 1 dk) - RPC / Jupiter harcamaz.

sig_marks (sinyal başına bir satır):
  tür: leg = first (bölümün ilk alımı) | add (24 sa içinde tekrar alım) | sell; leg_no, rel_first (bu alımın trader
       fiyatı / bölümün ilk alım fiyatı), since_first_min, sold_between (arada sattı mı = satıp geri alma).
  getiri: r1 r2 r5 r10 r30 r60 r240 r1440 = sinyal dakikasının mumunun KAPANIŞINDAN (trader'ın alımı fiyata yansımış;
       laboratuvarın ~3 sn sonraki gerçek dolumuyla en uyumlu: küçük token'larda korelasyon 0,90, sonraki dakikanın
       açılışı 0,81 ve uç değerli) +h dakikadaki son mumun kapanışına brüt orta fiyat getirisi (maliyet yok). Sinyal
       dakikasında mum yoksa sonraki dakikanın açılışı. mfe/mae = ilk 30 / 240 dk içindeki en yüksek / en düşük.
  durum: ok | pending (veri gelmedi) | no_pool (havuz bulunamadı) | no_trade (sinyal anında havuzda işlem yok = muhtemel
       yanlış havuz; paths.py yeniden sorar) | dead (giriş sonrası STALE_H boyunca işlem yok = ölü token, kalan
       ufuklar -%100, laboratuvarla aynı kural). Ölçülemeyenler de satır olarak kalır: analiz kapsamı gösterir.
Kalibrasyon: aynı sinyallerde laboratuvarın gerçek teklifli NET sonucu (t2/t10/t30) - mum brüt getirisi, LİKİDİTE
kovasına göre MEDYAN fark (= gerçek maliyet: spread + kayma + ücret; 11 Ekim: ≥$100k -2,0, $20-100k -2,4, <$20k -3,2
puan). Analiz her satıra kendi likidite kovasının farkını ekler -> "laboratuvar ölçeğinde" (maliyet dahil).
"""
from __future__ import annotations

import asyncio
import bisect
import logging
import sqlite3
import time

log = logging.getLogger("measure")

H = (1, 2, 5, 10, 30, 60, 240, 1440)
STALE_H = 3.0
ENTRY_MAX_SEC = 180            # sinyalden sonraki ilk mum bu kadar sn içinde değilse giriş fiyatı yok
PREV_MAX_SEC = 600             # çok havuzlu likit token: önceki mumun kapanışı bu kadar yakınsa giriş sayılır
PREV_MIN_LIQ = 100_000         # ... ve havuz likiditesi en az bu kadar $ (arbitrajla havuzlar aynı fiyatta)
FINAL_SEC = 30 * 3600          # sinyalden bu kadar sonra satır kesinleşir (eksik ufuklar NULL kalır)
PASS_SEC = 600

SCHEMA = """
CREATE TABLE IF NOT EXISTS sig_marks (
    signal_id INTEGER PRIMARY KEY, ts REAL, side TEXT, trader_id INTEGER, mint TEXT, usd REAL,
    leg TEXT, leg_no INTEGER, rel_first REAL, since_first_min REAL, sold_between INTEGER,
    status TEXT, entry_px REAL, entry_src TEXT,
    r1 REAL, r2 REAL, r5 REAL, r10 REAL, r30 REAL, r60 REAL, r240 REAL, r1440 REAL,
    mfe30 REAL, mae30 REAL, mfe240 REAL, mae240 REAL, final INTEGER DEFAULT 0, updated REAL);
CREATE INDEX IF NOT EXISTS idx_sig_marks_ts ON sig_marks(ts);
CREATE INDEX IF NOT EXISTS idx_sig_marks_final ON sig_marks(final, ts);
"""
COLS = ["signal_id", "ts", "side", "trader_id", "mint", "usd", "leg", "leg_no", "rel_first", "since_first_min",
        "sold_between", "status", "entry_px", "entry_src"] + [f"r{h}" for h in H] + \
       ["mfe30", "mae30", "mfe240", "mae240", "final", "updated"]


def legs(sigs: list[dict]) -> dict:
    """sigs: zaman sıralı sinyaller (id, ts, trader_id, mint, side, trader_price_usd). Döner: id -> tür bilgisi.
    İlk alım tanımı engine._first_leg ile aynı: trader bu token'ı son 24 sa içinde almamış."""
    buys: dict = {}
    sells: dict = {}
    out = {}
    for s in sigs:
        k = (s["trader_id"], s["mint"])
        if s["side"] != "buy":
            sells.setdefault(k, []).append(s["ts"])
            out[s["id"]] = {"leg": "sell"}
            continue
        prev = [x for x in buys.get(k, []) if x[0] >= s["ts"] - 86400]
        if not prev:
            out[s["id"]] = {"leg": "first", "leg_no": 1}
        else:
            p0 = prev[0][1]
            px = s.get("trader_price_usd")
            out[s["id"]] = {"leg": "add", "leg_no": len(prev) + 1,
                            "rel_first": (px / p0) if (p0 and px) else None,
                            "since_first_min": (s["ts"] - prev[0][0]) / 60,
                            "sold_between": int(any(prev[-1][0] < t < s["ts"] for t in sells.get(k, [])))}
        buys.setdefault(k, []).append((s["ts"], s.get("trader_price_usd")))
    return out


def marks(ts: float, tss: list, rows: list, done_until: float | None, liq: float | None, now: float) -> dict:
    """Tek sinyalin ölçümü. tss/rows: token'ın mumları (zaman sıralı; rows = (ts, o, h, l, c))."""
    out: dict = {"status": "pending", "entry_px": None, "entry_src": None}
    if not tss:
        return out
    i = bisect.bisect_right(tss, ts)
    entry = None
    if i > 0 and ts - tss[i - 1] < 60 and rows[i - 1][4]:
        entry, src, i0 = rows[i - 1][4], "sig", i         # sinyal dakikasının kapanışı (trader'ın alımı içinde)
    elif i < len(tss) and tss[i] - ts <= ENTRY_MAX_SEC:
        entry, src, i0 = rows[i][1], "open", i
    elif i > 0 and ts - tss[i - 1] <= PREV_MAX_SEC and (liq or 0) >= PREV_MIN_LIQ:
        entry, src, i0 = rows[i - 1][4], "prev", i - 1
    if not entry:
        if done_until and done_until >= ts + ENTRY_MAX_SEC + 60:
            out["status"] = "no_trade"
        return out
    out.update(entry_px=entry, entry_src=src, status="ok")
    dead = False
    for h in H:
        t = ts + h * 60
        if not done_until or done_until < t:
            break
        j = bisect.bisect_right(tss, t) - 1
        if t - tss[j] >= STALE_H * 3600 or dead:
            out[f"r{h}"] = -1.0                       # ölü token (laboratuvarla aynı kural)
            dead = True
            out["status"] = "dead"
            continue
        out[f"r{h}"] = rows[j][4] / entry - 1
    for win, k in ((30, "30"), (240, "240")):
        end = ts + win * 60
        if done_until and done_until >= end:
            j = bisect.bisect_right(tss, end)
            seg = rows[i0:j] or [rows[min(i0, len(rows) - 1)]]
            out["mfe" + k] = max(r[2] for r in seg) / entry - 1
            out["mae" + k] = min(r[3] for r in seg) / entry - 1
    return out


def _connect(path):
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def compute(path, since: float, now: float | None = None, only_open: bool = True) -> list[tuple]:
    """Salt-okunur bağlantıyla (iş parçacığında): kesinleşmemiş sinyallerin satırları (COLS sırasıyla)."""
    now = now or time.time()
    c = _connect(path)
    try:
        have_marks = bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='sig_marks'").fetchone())
        final = {r[0] for r in c.execute("SELECT signal_id FROM sig_marks WHERE final=1 AND ts>=?", (since,))} \
            if (have_marks and only_open) else set()
        # tür bilgisi için 24 sa önceden başla
        sigs = [dict(r) for r in c.execute(
            "SELECT id, ts, trader_id, mint, side, usd, trader_price_usd FROM signals WHERE ts>=? ORDER BY ts, id",
            (since - 86400,))]
        lg = legs(sigs)
        status = {r["mint"]: r for r in c.execute("SELECT mint, done_until, fails FROM path_status")}
        liq = {r["mint"]: r["liq"] for r in c.execute("SELECT mint, liq FROM token_pools")}
        todo = [s for s in sigs if s["ts"] >= since and s["id"] not in final]
        by_mint: dict = {}
        for s in todo:
            by_mint.setdefault(s["mint"], []).append(s)
        out = []
        for mint, ss in by_mint.items():
            lo, hi = min(s["ts"] for s in ss) - 900, max(s["ts"] for s in ss) + 1441 * 60
            rows = c.execute("SELECT ts, o, h, l, c FROM candles WHERE mint=? AND ts BETWEEN ? AND ? ORDER BY ts",
                             (mint, lo, hi)).fetchall()
            tss = [r[0] for r in rows]
            rows = [tuple(r) for r in rows]
            ps = status.get(mint)
            done = ps["done_until"] if ps else None
            for s in ss:
                m = marks(s["ts"], tss, rows, done, liq.get(mint), now)
                if m["status"] == "pending" and ps and done is None and (ps["fails"] or 0) >= 3:
                    m["status"] = "no_pool"
                L = lg.get(s["id"]) or {}
                age = now - s["ts"]
                # no_trade / pending: havuz yenilenince mum gelebilir -> 10 gün açık kalır
                fin = int(m.get("r1440") is not None or (age >= FINAL_SEC and m["status"] in ("ok", "dead", "no_pool"))
                          or age >= 10 * 86400)
                row = {"signal_id": s["id"], "ts": s["ts"], "side": s["side"], "trader_id": s["trader_id"],
                       "mint": mint, "usd": s["usd"], **L, **m, "final": fin, "updated": now}
                out.append(tuple(row.get(k) for k in COLS))
        return out
    finally:
        c.close()


def write(db, rows: list[tuple], batch: int = 500):
    q = (f"INSERT OR REPLACE INTO sig_marks({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})")
    for i in range(0, len(rows), batch):
        db.db.executemany(q, rows[i:i + batch])
        db.db.commit()


def liq_bucket(liq) -> str:
    if liq is None:
        return "?"
    return "<$20k" if liq < 2e4 else "$20-100k" if liq < 1e5 else "≥$100k"


DEFAULT_COST = -0.025          # kalibrasyon verisi yokken (11 Ekim ölçümü ortası)


def _corr(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else None


def calibration(path, since: float) -> dict:
    """Laboratuvar net - mum brüt, likidite kovasına göre medyan (t2/t10/t30 birlikte):
    {"buckets": {kova: {n, offset, corr}}, "all": {...}, "by_h": {2|10|30: {n, offset, corr}}}."""
    c = _connect(path)
    try:
        pts = []
        by_h = {}
        for h, arm in ((2, "t2"), (10, "t10"), (30, "t30")):
            rs = c.execute(f"SELECT m.r{h} x, a.ret y, tp.liq FROM sig_marks m JOIN positions p ON p.signal_id=m.signal_id "
                           f"AND p.book='lab' JOIN lab_arms a ON a.pid=p.id AND a.arm=? LEFT JOIN token_pools tp ON "
                           f"tp.mint=m.mint WHERE a.ret IS NOT NULL AND m.r{h} IS NOT NULL AND m.ts>=?",
                           (arm, since)).fetchall()
            pts += [(liq_bucket(r["liq"]), r["x"], r["y"]) for r in rs]
            if len(rs) >= 30:
                d = sorted(r["y"] - r["x"] for r in rs)
                by_h[h] = {"n": len(rs), "offset": d[len(d) // 2], "corr": _corr([r["x"] for r in rs], [r["y"] for r in rs])}

        def summ(v):
            d = sorted(y - x for _, x, y in v)
            return {"n": len(v), "offset": d[len(d) // 2], "corr": _corr([x for _, x, _ in v], [y for _, _, y in v])}
        out = {"buckets": {}, "all": summ(pts) if len(pts) >= 30 else {"n": len(pts), "offset": DEFAULT_COST, "corr": None},
               "by_h": by_h}
        for b in ("<$20k", "$20-100k", "≥$100k", "?"):
            v = [p for p in pts if p[0] == b]
            if len(v) >= 30:
                out["buckets"][b] = summ(v)
        return out
    finally:
        c.close()


def cost_of(cal: dict, liq) -> float:
    b = (cal.get("buckets") or {}).get(liq_bucket(liq))
    return (b or cal.get("all") or {}).get("offset", DEFAULT_COST)


class Measure:
    """Bot içinde: 10 dk'da bir kesinleşmemiş sinyalleri ölç; açılışta geçmişi (BACKFILL) bir kez doldur."""

    BACKFILL_D = 14

    def __init__(self, db, path):
        self.db, self.path = db, path
        self.db.db.executescript(SCHEMA)
        self.db.db.commit()
        self.stats = {"passes": 0, "rows": 0, "last": 0.0, "secs": 0.0}

    async def run_once(self, since: float | None = None):
        t0 = time.time()
        since = since or (time.time() - 32 * 3600)
        rows = await asyncio.to_thread(compute, self.path, since)
        write(self.db, rows)
        self.stats.update(passes=self.stats["passes"] + 1, rows=len(rows), last=time.time(), secs=time.time() - t0)
        return len(rows)

    async def loop(self):
        await asyncio.sleep(90)
        try:
            if not self.db.one("SELECT 1 FROM sig_marks WHERE final=1 LIMIT 1"):
                n = await self.run_once(time.time() - self.BACKFILL_D * 86400)
                log.info("Ölçüm katmanı: geçmiş %d sinyal ölçüldü", n)
        except Exception:  # noqa: BLE001
            log.exception("ölçüm geçmiş doldurma hatası")
        while True:
            try:
                # yeni mumlar eski sinyallere de gelebilir (geçmiş doldurma / havuz yenileme): son 10 gün kesinleşmemişler
                await self.run_once(time.time() - 10 * 86400)
            except Exception:  # noqa: BLE001
                log.exception("ölçüm katmanı hatası")
            await asyncio.sleep(PASS_SEC)
