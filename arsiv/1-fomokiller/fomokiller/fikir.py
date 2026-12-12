"""FİKİR LABORATUVARI (13 Ekim 2026 gece, kullanıcı: "tüm fikirleri lab'e ekle; stop/kâr kuralına dokunma").

İleriye dönük ölçüm - gerçek paraya hiçbir yoldan girmez:
  * çıkış / giriş fikirleri = laboratuvar kolları (brain.CL_ARMS, gerçek fiyat teklifiyle); 'cl' kolu canlı kuralın eşi.
  * filtre / seçim / tutar / piyasa fikirleri = her lab girişinde, yalnız GİRİŞTEN ÖNCEKİ bilgiyle verilecek karar;
    sonuç 'cl' kolunun gerçek getirisi. Karar sonradan hesaplanır ama yalnız giriş anından önceki veriyi kullanır.
  * veri toplama: FlowWatch (Dexscreener: açık lab token'larının likidite + 5 dk alım/satım sayısı + fiyat, dakikada
    bir; 3-3 / 3-4 kolları bunu okur) ve trader bakiyesi (her lab girişinde trader'ın SOL + USDC'si; fikir 1-4).

Eşikler 13 Ekim fikir testinde (veriye bakmadan) yazılanlarla aynıdır; geçme şartları da şimdiden yazılı (PASS_*).
Rapor: python -m fomokiller.fikir   (proje kökünden; fikir_since'ten bu yana)
"""
from __future__ import annotations

import asyncio
import bisect
import datetime as dt
import logging
import random
import sqlite3
import statistics as stt
import time

import httpx

log = logging.getLogger("fikir")

SCHEMA = """
CREATE TABLE IF NOT EXISTS lab_flow (mint TEXT, ts REAL, liq REAL, b5 INTEGER, s5 INTEGER, px REAL);
CREATE INDEX IF NOT EXISTS idx_lab_flow ON lab_flow(mint, ts);
CREATE TABLE IF NOT EXISTS trader_bal (pid INTEGER PRIMARY KEY, ts REAL, wallet TEXT, sol REAL, usdc REAL);
"""
DEX_URL = "https://api.dexscreener.com/tokens/v1/solana/"
DEX_BATCH = 30
FLOW_SEC = 60.0
FLOW_LIVE_SEC = 15.0          # 14 Ekim gece: açık GERÇEK pozisyonların akışı (satış baskısında çık) bu sıklıkla
FLOW_FRESH = 180.0            # kolun okuduğu kayıt en çok bu kadar eski olabilir
FLOW_KEEP_D = 10              # eski akış kayıtları silinir
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"

# ---- eşikler (sabit; 13 Ekim fikir testi defs.py ile aynı) ----
SP_RATIO, SP_MIN = 2.0, 10    # 3-3: 5 dk satış sayısı >= 2 x alım ve >= 10
LQ_DROP = 0.20                # 3-4: likidite girişteki ilk kaydın %80'ine indi
SEL_WINDOW_D, SEL_MIN_EP, CATCH_MIN_SEC = 7, 5, 600
STREAK_N, STREAK_LOSS, STREAK_REST_H = 3, -0.20, 24
SESSIONS = ((0, 8, "Asya 00-08 UTC"), (8, 14, "Avrupa 08-14"), (14, 21, "ABD 14-21"), (21, 24, "gece 21-24"))
NEAR_HIGH_MIN, NEAR_HIGH_PCT = 60, 0.95
SOL_DROP_H, SOL_DROP = 4, -0.03
TOKEN_HIST_H = 24
IMPACT_MAX = 0.05
LOWIMP_MAX = 0.02
BAL_LOW = 0.02                # 1-4: alım / trader bakiyesi < %2 = düşük inanç (atla)
DAILY_LOSS_UNITS = 1.5
LOSS_STREAK_N, LOSS_STREAK_HALF_H = 4, 6
LIQ_SMALL, LIQ_SMALL_MULT = 30000, 0.5
TRUST_NEW_MULT = 0.5
GATE_N = 50
PULSE_MIN, PULSE_COLD = 60, -0.05
# ---- geçme şartları (sabit) ----
PASS_MIN_DAYS = 5
PASS_MIN_DROP = 30            # filtre: en az bu kadar atlanan işlem
PASS_MIN_PAIRS = 200          # kol: 'cl' ile en az bu kadar eşleşen sonuç
PASS_DAY_SHARE = 0.6          # günlerin en az %60'ında doğru yönde


# ---------------------------------------------------------------- veri toplama
class FlowWatch:
    """Açık laboratuvar token'larının likidite / 5 dk alım-satım / fiyatı (Dexscreener, anahtarsız, dakikada bir)."""

    def __init__(self, db):
        self.db = db
        self.db.db.executescript(SCHEMA)
        self.db.db.commit()
        self.client = httpx.AsyncClient(timeout=15, headers={"Accept": "application/json"})
        self.notes = {"rows": 0, "calls": 0, "errors": 0, "last": None}
        self._pruned = 0.0

    async def _batch(self, mints: list[str]) -> list[tuple]:
        r = await self.client.get(DEX_URL + ",".join(mints))
        self.notes["calls"] += 1
        r.raise_for_status()
        best: dict = {}
        for p in r.json() or []:
            m = ((p.get("baseToken") or {}).get("address"))
            if m not in mints:
                continue
            liq = float((p.get("liquidity") or {}).get("usd") or 0)
            if m not in best or liq > best[m][0]:
                m5 = (p.get("txns") or {}).get("m5") or {}
                best[m] = (liq, int(m5.get("buys") or 0), int(m5.get("sells") or 0), float(p.get("priceUsd") or 0))
        now = time.time()
        return [(m, now, *v) for m, v in best.items()]

    async def once(self):
        mints = [r["mint"] for r in self.db.q("SELECT DISTINCT mint FROM positions WHERE book='lab' AND status='open'")]
        rows = []
        for i in range(0, len(mints), DEX_BATCH):
            try:
                rows += await self._batch(mints[i:i + DEX_BATCH])
            except Exception as e:  # noqa: BLE001  (ölçüm: kesinti sessizce atlanır)
                self.notes["errors"] += 1
                self.notes["err"] = type(e).__name__
            await asyncio.sleep(0.3)
        if rows:
            self.db.db.executemany("INSERT INTO lab_flow(mint, ts, liq, b5, s5, px) VALUES (?,?,?,?,?,?)", rows)
            self.db.db.commit()
        self.notes["rows"] += len(rows)
        self.notes["last"] = time.time()
        if time.time() - self._pruned > 6 * 3600:
            self._pruned = time.time()
            self.db.db.execute("DELETE FROM lab_flow WHERE ts<?", (time.time() - FLOW_KEEP_D * 86400,))
            self.db.db.commit()

    async def run(self):
        while True:
            try:
                await self.once()
            except Exception as e:  # noqa: BLE001
                log.debug("akış ölçümü: %s", e)
            await asyncio.sleep(FLOW_SEC)

    async def live_once(self, on_sp) -> int:
        """Açık gerçek pozisyonların token'ları: kayıt (lab_flow) + satış baskısı varsa on_sp(mint, b5, s5)."""
        mints = [r["mint"] for r in self.db.q("SELECT DISTINCT mint FROM positions WHERE book='live' AND real=1 AND "
                                              "status='open'")]
        rows = []
        for i in range(0, len(mints), DEX_BATCH):
            try:
                rows += await self._batch(mints[i:i + DEX_BATCH])
            except Exception as e:  # noqa: BLE001
                self.notes["errors"] += 1
                self.notes["err"] = type(e).__name__
        if rows:
            self.db.db.executemany("INSERT INTO lab_flow(mint, ts, liq, b5, s5, px) VALUES (?,?,?,?,?,?)", rows)
            self.db.db.commit()
        n = 0
        for m, _ts, _liq, b5, s5, _px in rows:
            if s5 >= SP_MIN and s5 >= SP_RATIO * b5:
                n += 1
                await on_sp(m, b5, s5)
        return n

    async def live_run(self, on_sp):
        while True:
            try:
                await self.live_once(on_sp)
            except Exception as e:  # noqa: BLE001
                log.debug("canlı akış ölçümü: %s", e)
            await asyncio.sleep(FLOW_LIVE_SEC)


def flow_state(db, mint: str, opened_ts: float, now: float | None = None) -> dict:
    """Kol için: son kayıt (taze ise) satış baskısı ve girişten beri likidite oranı."""
    now = now or time.time()
    last = db.one("SELECT * FROM lab_flow WHERE mint=? ORDER BY ts DESC LIMIT 1", (mint,))
    if not last or now - last["ts"] > FLOW_FRESH:
        return {}
    first = db.one("SELECT liq FROM lab_flow WHERE mint=? AND ts>=? ORDER BY ts LIMIT 1", (mint, opened_ts - 30))
    out = {"sp": int((last["s5"] or 0) >= SP_MIN and (last["s5"] or 0) >= SP_RATIO * (last["b5"] or 0))}
    if first and first["liq"] and last["liq"] is not None:
        out["lqr"] = round(float(last["liq"]) / float(first["liq"]), 4)
    return out


async def log_balance(rpc, db, pid: int, wallet: str, with_usdc: bool = True):
    """Fikir 1-4: lab girişinde trader'ın SOL + USDC bakiyesi (2 RPC çağrısı, düşük öncelik; hata = kayıt yok)."""
    try:
        r = await rpc.call("getBalance", [wallet, {"commitment": "confirmed"}], tries=2, bg=True)
        sol = float((r or {}).get("value") or 0) / 1e9
        t = await rpc.call("getTokenAccountsByOwner", [wallet, {"mint": USDC}, {"encoding": "jsonParsed"}], tries=2,
                           bg=True) if with_usdc else {}
        usdc = 0.0
        for a in (t or {}).get("value") or []:
            usdc += float(((((a.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {})
                           .get("tokenAmount", {}).get("uiAmount") or 0)
        if not with_usdc:
            usdc = None                 # 15 Ekim: ikinci sağlayıcı varken USDC okunmaz (Helius kredisi)
        db.db.execute("INSERT OR REPLACE INTO trader_bal(pid, ts, wallet, sol, usdc) VALUES (?,?,?,?,?)",
                      (pid, time.time(), wallet, sol, usdc))
        db.db.commit()
    except Exception as e:  # noqa: BLE001
        log.debug("trader bakiyesi: %s", e)


# ---------------------------------------------------------------- ileriye dönük rapor
def _cboot(items, k=2000):
    by: dict = {}
    for m, x in items:
        by.setdefault(m, []).append(x)
    keys = list(by)
    if not keys:
        return None, None
    rnd = random.Random(7)
    ms = []
    for _ in range(k):
        s = n = 0
        for kk in rnd.choices(keys, k=len(keys)):
            s += sum(by[kk])
            n += len(by[kk])
        ms.append(s / n)
    ms.sort()
    return ms[int(.025 * k)], ms[int(.975 * k)]


def _day(ts):
    return dt.datetime.fromtimestamp(ts).strftime("%m-%d")


def _days(pairs):
    by: dict = {}
    for d, x in pairs:
        by[d] = by.get(d, 0) + x
    return sum(1 for x in by.values() if x > 1e-12), len(by)


def load(con, since: float) -> list[dict]:
    q = """SELECT p.id, p.mint, p.trader_id, p.opened_ts, p.entry_price_sol, p.sol_usd_open, p.trader_price_usd tpx,
             s.ts sts, s.usd, s.liq, a.ret, a.exit_ts
           FROM positions p JOIN lab_arms a ON a.pid=p.id AND a.arm='cl'
           LEFT JOIN signals s ON s.id=p.signal_id
           WHERE p.book='lab' AND p.opened_ts>=? AND a.done=1 AND a.ret IS NOT NULL ORDER BY p.opened_ts"""
    return [dict(r) for r in con.execute(q, (since,))]


def arm_table(con, since: float) -> list[dict]:
    """Kol - 'cl' eşleşmiş farkı (aynı giriş). cl_conf girmediği girişler: kol sonucu yok (eşleşmez)."""
    out = []
    base = {r[0]: (r[1], r[2], r[3]) for r in con.execute(
        "SELECT a.pid, a.ret, p.mint, p.opened_ts FROM lab_arms a JOIN positions p ON p.id=a.pid "
        "WHERE a.arm='cl' AND a.done=1 AND a.ret IS NOT NULL AND p.opened_ts>=?", (since,))}
    names = {"copy15s30": "(canlı süreli kâr+stop'un etkisi: cl - copy15s30, işaret ters)",
             "cl_be": "3-1 kârda başa baş", "cl_nl": "3-2 kalkamayan", "cl_ot": "3-5 başka trader satınca",
             "cl_sp": "3-3 satış baskısı", "cl_lq": "3-4 likidite düşüşü", "cl_conf": "2-4 onaylı giriş",
             "cl_split": "4-3 bölünmüş giriş", "cl2": "CANLI v2 eşi (4-3 + 3-5 + 3-3 birlikte)"}
    for arm, nm in names.items():
        rows = con.execute("SELECT pid, ret FROM lab_arms WHERE arm=? AND done=1 AND ret IS NOT NULL", (arm,)).fetchall()
        pairs = [(base[p][1], base[p][2], (r - base[p][0]) * (-1 if arm == "copy15s30" else 1)) for p, r in rows if p in base]
        skipped = con.execute("SELECT COUNT(*) FROM lab_arms a JOIN positions p ON p.id=a.pid WHERE a.arm=? AND a.done=1 "
                              "AND a.ret IS NULL AND p.opened_ts>=?", (arm, since)).fetchone()[0]
        row = {"code": nm, "n": len(pairs), "void": skipped}
        if pairs:
            row["mean"] = stt.mean(x for _, _, x in pairs)
            row["ci"] = _cboot([(m, x) for m, _, x in pairs])
            dp, dn = _days([(_day(t), x) for _, t, x in pairs])
            row["days"] = (dp, dn)
            row["verdict"] = ("GEÇTİ" if row["ci"][0] > 0 and dp >= PASS_DAY_SHARE * dn else "henüz değil") \
                if len(pairs) >= PASS_MIN_PAIRS and dn >= PASS_MIN_DAYS else "veri birikiyor"
        out.append(row)
    return out


def filters(con, P: list[dict]) -> dict:
    """Fikir -> (kod, ad, karar fonksiyonu p -> True atla / False tut / None veri yok)."""
    if not P:
        return {}
    t_min = P[0]["opened_ts"]
    # candles & helpers
    cache: dict = {}

    def cs(p):
        if p["id"] not in cache:
            cache[p["id"]] = con.execute("SELECT ts,o,h,l,c FROM candles WHERE mint=? AND ts>=? AND ts<=? ORDER BY ts",
                                         (p["mint"], p["opened_ts"] - 3600, p["opened_ts"] + 120)).fetchall()
        return cache[p["id"]]

    def eu(p):
        return (p["entry_price_sol"] or 0) * (p["sol_usd_open"] or 0)

    sol = con.execute("SELECT ts, sol_usd FROM nav_history WHERE sol_usd>0 ORDER BY ts").fetchall()
    solt = [x[0] for x in sol]

    def sol_chg(ts, h):
        i = bisect.bisect_right(solt, ts) - 1
        j = bisect.bisect_right(solt, ts - h * 3600) - 1
        if i < 0 or j < 0 or ts - solt[i] > 1800 or abs(solt[j] - (ts - h * 3600)) > 1800:
            return None
        return sol[i][1] / sol[j][1] - 1

    # trader episodes (signals) for selection ideas
    from . import kopya
    rows = con.execute("SELECT trader_id, mint, side, usd, trader_price_usd px, fraction, ts FROM signals WHERE ts>=? "
                       "ORDER BY ts, id", (t_min - 8 * 86400,)).fetchall()
    cols = ("trader_id", "mint", "side", "usd", "px", "fraction", "ts")
    EP: dict = {}
    for e in kopya.episodes([dict(zip(cols, r)) for r in rows]):
        if e["end"] is not None and not e["unknown"] and e["buy"] >= kopya.MIN_EP_USD:
            EP.setdefault(e["t"], []).append(e)

    def eps(p):
        return [e for e in EP.get(p["trader_id"], []) if e["end"] < p["opened_ts"]
                and e["start"] >= p["opened_ts"] - SEL_WINDOW_D * 86400]

    def roi(e):
        return min(kopya.ROI_CAP, e["sell"] / e["buy"] - 1)

    # our prior results (cl actual, known only after exit)
    allres = [dict(r) for r in con.execute(
        "SELECT p.trader_id, p.mint, a.ret, a.exit_ts FROM lab_arms a JOIN positions p ON p.id=a.pid "
        "WHERE a.arm='cl' AND a.done=1 AND a.ret IS NOT NULL ORDER BY a.exit_ts")]
    ex_t = [r["exit_ts"] for r in allres]

    def prior(p):
        return allres[:bisect.bisect_left(ex_t, p["opened_ts"])]

    sig = {}
    for tid, ts, u, lq in con.execute("SELECT trader_id, ts, usd, liq FROM signals WHERE side='buy' AND usd>0 AND liq>0 ORDER BY ts"):
        sig.setdefault(tid, []).append((ts, u / lq))
    bal = {r[0]: (r[1], r[2]) for r in con.execute("SELECT pid, sol, usdc FROM trader_bal")}
    opens = [(q["opened_ts"], q) for q in P]
    opt = [x[0] for x in opens]
    news = [r[0] for r in con.execute("SELECT MIN(ts) FROM signals WHERE age_min IS NOT NULL AND age_min<60 GROUP BY mint ORDER BY 1")]

    def f_med(p):
        e = eps(p)
        return None if len(e) < SEL_MIN_EP else stt.median(roi(x) for x in e) <= 0

    def f_catch(p):
        e = [x for x in eps(p) if x["fs"] is None or x["fs"] - x["start"] >= CATCH_MIN_SEC]
        return None if len(e) < SEL_MIN_EP else stt.mean(roi(x) for x in e) <= 0

    def f_streak(p):
        last = [r for r in prior(p) if r["trader_id"] == p["trader_id"]][-STREAK_N:]
        return len(last) == STREAK_N and all(r["ret"] <= STREAK_LOSS for r in last) and \
            p["opened_ts"] - last[-1]["exit_ts"] < STREAK_REST_H * 3600

    def f_bal(p):
        b = bal.get(p["id"])
        if not b or not p.get("usd") or not p.get("sol_usd_open"):
            return None
        tot = b[0] * p["sol_usd_open"] + (b[1] or 0) + float(p["usd"])   # alımdan sonra okunur: harcanan geri eklenir
        return None if tot <= 0 else float(p["usd"]) / tot < BAL_LOW

    def f_high(p):
        pre = [x for x in cs(p) if p["opened_ts"] - NEAR_HIGH_MIN * 60 <= x[0] < p["opened_ts"] - 60]
        return None if len(pre) < 10 or not eu(p) else eu(p) >= NEAR_HIGH_PCT * max(x[2] for x in pre)

    def f_sol(p):
        x = sol_chg(p["opened_ts"], SOL_DROP_H)
        return None if x is None else x <= SOL_DROP

    def f_tok(p):
        return any(r["mint"] == p["mint"] and r["ret"] <= -0.2 and r["exit_ts"] > p["opened_ts"] - TOKEN_HIST_H * 3600
                   for r in prior(p))

    def f_imp(p):
        if not p.get("tpx") or not p.get("sts"):
            return None
        m0 = int(p["sts"] // 60 * 60)
        o = next((x[1] for x in cs(p) if x[0] == m0), None)
        return None if not o else p["tpx"] / o - 1 >= IMPACT_MAX

    def f_lowimp(p):
        xs = [v for t, v in sig.get(p["trader_id"], []) if t < p["opened_ts"] - 60]
        return None if len(xs) < 5 else stt.median(xs[-30:]) > LOWIMP_MAX

    def f_gate(p):
        pr = prior(p)
        return None if len(pr) < GATE_N else stt.mean(r["ret"] for r in pr[-GATE_N:]) <= 0

    def f_pulse(p):
        i, j = bisect.bisect_left(opt, p["opened_ts"]), bisect.bisect_left(opt, p["opened_ts"] - PULSE_MIN * 60)
        rs = []
        for _, q in opens[j:i]:
            c = con.execute("SELECT c FROM candles WHERE mint=? AND ts<=? ORDER BY ts DESC LIMIT 1",
                            (q["mint"], p["opened_ts"] - 60)).fetchone()
            if c and eu(q):
                rs.append(c[0] / eu(q) - 1)
        return None if len(rs) < 5 else stt.median(rs) <= PULSE_COLD

    def f_new(p):   # 6-5 vekil: son 1 sa yeni (<60 dk) token sayısı, önceki 7 günün saatlik medyanının altında = soğuk
        t = p["opened_ts"]
        cnt = bisect.bisect_left(news, t) - bisect.bisect_left(news, t - 3600)
        hist = [bisect.bisect_left(news, t - h * 3600) - bisect.bisect_left(news, t - (h + 1) * 3600) for h in range(1, 169)]
        if sum(1 for x in hist if x) < 48:
            return None
        return cnt < stt.median(hist)

    out = {
        "1-1": ("medyan işlemi zararda olan trader'ı atla", f_med),
        "1-3": ("üst üste 3 stop olan trader'ı 24 sa dinlendir", f_streak),
        "1-4": ("alım trader bakiyesinin %2'sinden azsa atla", f_bal),
        "1-5": ("yakalanabilir (10 dk+) kârı ≤0 olanı atla", f_catch),
        "2-2": ("son 1 saatin zirvesine yakınsa girme", f_high),
        "2-3": ("SOL son 4 sa %3+ düştüyse girme", f_sol),
        "2-5": ("aynı token'da son 24 sa -%20 kapanan varsa girme", f_tok),
        "4-2": ("trader'ın alımı fiyatı %5+ itmişse girme", f_imp),
        "4-5": ("fiyatı çok oynatan trader'ı atla", f_lowimp),
        "6-1": ("son 50 sonuç ortalaması ≤0 iken girme", f_gate),
        "6-3": ("son 1 sa girişlerin medyanı -%5 altındaysa girme", f_pulse),
        "6-5": ("yeni token akışı soğukken girme (vekil)", f_new),
    }
    for a, b, nm in SESSIONS:
        out[f"2-1 {nm}"] = (f"saat: {nm} girişlerini atla",
                            lambda p, a=a, b=b: a <= dt.datetime.fromtimestamp(p["opened_ts"], dt.timezone.utc).hour < b)
    return out


def filter_row(P, fn):
    dec = [(p, fn(p)) for p in P]
    drop = [p for p, d in dec if d]
    keep = [p for p, d in dec if not d]
    row = {"n_drop": len(drop), "n_nodata": sum(1 for _, d in dec if d is None)}
    if drop:
        row["drop_mean"] = stt.mean(p["ret"] for p in drop)
        row["keep_mean"] = stt.mean(p["ret"] for p in keep) if keep else None
        row["ci"] = _cboot([(p["mint"], p["ret"]) for p in drop])
        dp, dn = _days([(_day(p["opened_ts"]), -p["ret"]) for p in drop])
        row["days"] = (dp, dn)
        row["gain"] = -sum(p["ret"] for p in drop)
        ok = len(drop) >= PASS_MIN_DROP and dn >= PASS_MIN_DAYS
        row["verdict"] = ("GEÇTİ" if row["ci"][1] < 0 and dp >= PASS_DAY_SHARE * dn else "henüz değil") if ok else "veri birikiyor"
    else:
        row["verdict"] = "veri birikiyor"
    return row


def sizing_rows(P) -> list[dict]:
    out = []
    P = sorted(P, key=lambda p: p["opened_ts"])

    def run(code, name, mult):
        tot0 = sum(p["ret"] for p in P)
        ds = [(p, (mult(p) - 1) * p["ret"]) for p in P]
        dp, dn = _days([(_day(p["opened_ts"]), x) for p, x in ds])
        lo, hi = _cboot([(p["mint"], x) for p, x in ds])
        ok = dn >= PASS_MIN_DAYS
        out.append({"code": code, "name": name, "total0": tot0, "total": tot0 + sum(x for _, x in ds), "days": (dp, dn),
                    "ci": (lo * len(P) if lo is not None else None, hi * len(P) if hi is not None else None),
                    "verdict": ("GEÇTİ" if lo is not None and lo > 0 and dp >= PASS_DAY_SHARE * dn else "henüz değil")
                    if ok else "veri birikiyor"})

    ex = sorted(P, key=lambda p: p["exit_ts"])
    ext = [p["exit_ts"] for p in ex]
    m51: dict = {}
    for p in P:
        d0 = p["opened_ts"] - (p["opened_ts"] % 86400)
        loss = sum(q["ret"] * m51.get(q["id"], 1) for q in ex[:bisect.bisect_left(ext, p["opened_ts"])] if q["exit_ts"] >= d0)
        m51[p["id"]] = 0.0 if loss <= -DAILY_LOSS_UNITS else 1.0
    run("5-1", "günlük zarar 1,5 birimi geçince günü kapat", lambda p: m51[p["id"]])

    def half(p):
        last = ex[:bisect.bisect_left(ext, p["opened_ts"])][-LOSS_STREAK_N:]
        return 0.5 if len(last) == LOSS_STREAK_N and all(q["ret"] <= -0.2 for q in last) and \
            p["opened_ts"] - last[-1]["exit_ts"] < LOSS_STREAK_HALF_H * 3600 else 1.0
    run("5-2", "üst üste 4 stop sonrası 6 sa yarım tutar", half)
    run("5-3", "likidite <$30k ise yarım tutar", lambda p: LIQ_SMALL_MULT if (p.get("liq") or 1e12) < LIQ_SMALL else 1.0)

    def trust(p):
        prev = [q["ret"] for q in ex[:bisect.bisect_left(ext, p["opened_ts"])] if q["trader_id"] == p["trader_id"]]
        return 1.0 if prev and sum(prev) > 0 else TRUST_NEW_MULT
    run("5-4", "bizimle kârlı geçmişi yoksa yarım tutar", trust)
    return out


def sol_sma_days() -> set:
    """6-2: Binance SOLUSDT günlük kapanış < 50 günlük ortalama olan günler (rapor anında çekilir; olmazsa boş)."""
    try:
        k = httpx.get("https://api.binance.com/api/v3/klines", params={"symbol": "SOLUSDT", "interval": "1d", "limit": 200},
                      timeout=15).json()
        c = [float(x[4]) for x in k]
        out = set()
        for i in range(50, len(k)):
            if c[i - 1] < sum(c[i - 51:i - 1]) / 50:   # önceki günün kapanışı (gün içinde bilinen)
                out.add(dt.datetime.fromtimestamp(k[i][0] / 1000).strftime("%m-%d"))
        return out
    except Exception:  # noqa: BLE001
        return set()


def report(db_path: str) -> str:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)   # bot henüz kayıt açmadıysa tablolar boş olarak oluşur
    r = con.execute("SELECT value FROM meta WHERE key='fikir_since'").fetchone()
    since = float(r[0]) if r else time.time()
    P = load(con, since)
    L = [f"FİKİR LABORATUVARI — {dt.datetime.fromtimestamp(since):%d.%m %H:%M}'den beri, 'cl' (canlı kural eşi) "
         f"sonucu biten {len(P)} lab girişi" + (f", ortalama %{100 * stt.mean(p['ret'] for p in P):+.1f}" if P else ""),
         f"Geçme şartı: en az {PASS_MIN_DAYS} gün; kol için {PASS_MIN_PAIRS}+ eşleşme ve fark güven aralığı > 0; filtre için "
         f"{PASS_MIN_DROP}+ atlanan ve atlananların ortalaması güven aralığıyla < 0; günlerin %{int(PASS_DAY_SHARE * 100)}'inde doğru yön.",
         "", "KOLLAR (aynı girişte fark: kol - cl, işlem başı puan)"]

    def pc(x):
        return "-" if x is None else f"{100 * x:+.2f}"
    for a in arm_table(con, since):
        ci = a.get("ci") or (None, None)
        L.append(f"  {a['code']:52} n={a['n']:4} (girmedi/geçersiz {a['void']})  fark {pc(a.get('mean'))} "
                 f"[{pc(ci[0])},{pc(ci[1])}]  gün {a.get('days', ('-', '-'))[0]}/{a.get('days', ('-', '-'))[1]}  "
                 f"=> {a.get('verdict', 'veri birikiyor')}")
    L += ["", "FİLTRELER (atlanacak işlemlerin 'cl' sonucu; kazanç = atlanınca kurtulunan, birim)"]
    fs = filters(con, P)
    below = sol_sma_days()
    if below:
        fs["6-2"] = ("SOL 50 günlük ortalamanın altındayken girme", lambda p: _day(p["opened_ts"]) in below)
    for code, (name, fn) in fs.items():
        f = filter_row(P, fn)
        ci = f.get("ci") or (None, None)
        L.append(f"  {code:8} {name:46} atla n={f['n_drop']:4} (veri yok {f['n_nodata']})  atlanan {pc(f.get('drop_mean'))} "
                 f"[{pc(ci[0])},{pc(ci[1])}] tutulan {pc(f.get('keep_mean'))}  gün {f.get('days', ('-', '-'))[0]}/"
                 f"{f.get('days', ('-', '-'))[1]}  => {f['verdict']}")
    if P:
        L += ["", "TUTAR / KASA (toplam sonuç, birim = normal pozisyon)"]
        for s in sizing_rows(P):
            L.append(f"  {s['code']:8} {s['name']:46} {s['total0']:+.2f} -> {s['total']:+.2f}  gün {s['days'][0]}/{s['days'][1]}"
                     f"  => {s['verdict']}")
    fl = con.execute("SELECT COUNT(*), COUNT(DISTINCT mint), MAX(ts) FROM lab_flow").fetchone()
    tb = con.execute("SELECT COUNT(*) FROM trader_bal").fetchone()[0]
    son = f", son {dt.datetime.fromtimestamp(fl[2]):%d.%m %H:%M}" if fl[2] else ""
    L += ["", f"VERİ TOPLAMA: akış kaydı {fl[0]} ({fl[1]} token{son})", f"  trader bakiyesi kaydı {tb}",
          "  4-4 (doğrudan pump.fun yönlendirmesi): geliştirme işi, lab ölçümü değil. 4-1 gecikme dökümü 13 Ekim raporunda."]
    return "\n".join(L)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    print(report(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1] / "data" / "fomokiller.db")))
