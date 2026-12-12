"""Analiz aracı (11 Ekim): ölçüm katmanı (measure.sig_marks) üzerinde segment karşılaştırması.

Komut satırı ("kontrol et" = bu), canlı veritabanında salt-okunur:
  python -m fomokiller.analysis                         # tarama: tüm segmentler, 10 dk
  python -m fomokiller.analysis --by leg --h 2,10,30    # tek boyut, birkaç ufuk
  python -m fomokiller.analysis --by trader --where "leg=='add' and (rel_first or 9)<0.8"
  python -m fomokiller.analysis --health                # veri sağlığı + kalibrasyon
  python -m fomokiller.analysis --watch                 # izlenen adaylar (ileriye dönük doğrulama)
  python -m fomokiller.analysis --crowd                 # kalabalık testi: giriş farkı FOMO takipçi grubuna göre
Satır alanları (--where içinde kullanılabilir): leg, leg_no, rel_first, since_first_min, sold_between, usd, side, pool_liq,
  status, handle, source, proven, hour, age_min, liq, mcap, bs5m, consensus, chase_pct, launchpad, brain_action,
  brain_reason, r1..r1440, mfe30, mae30, mfe240, mae240.

Getiri "laboratuvar ölçeğinde": mum brüt getirisi + kalibrasyon farkı (aynı sinyallerde laboratuvarın gerçek teklifli,
maliyet dahil sonucu ile ortalama fark). Mutlak seviye yaklaşık; asıl bilgi segmentler arası farktır.

ÇOKLU TEST KORUMASI: katalog SABİT (SEG_VERSION). Geçmiş veride şartları geçen segment "aday" olarak o anla kaydedilir
(seg_watch); "doğrulandı" ancak kayıttan SONRAKİ sinyallerde de geçerse. Geçmişten doğrudan yeşil yoktur.
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
import time

from . import measure

SEG_VERSION = "1"
SCAN_H = (2, 10, 30, 60)
COST_NOTE = "laboratuvar ölçeğinde (maliyet dahil, kalibre)"
HIST = {"n": 60, "mints": 20}          # aday şartı: n, token; + alt sınır > 0, iki yarı > 0, en iyi 5 hariç > 0
FWD = {"n": 60, "mints": 20}           # doğrulama: kayıttan sonra aynı şartlar
BOOT = 600


# ------------------------------------------------------------------ veri
def connect(path):
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def source_group(src) -> str:
    from .scout import source_group as g
    return g(src)


def load(path, days: float = 14.0, side: str | None = "buy") -> list[dict]:
    c = connect(path)
    try:
        since = time.time() - days * 86400
        q = ("SELECT m.*, s.age_min, s.liq, s.mcap, s.bs5m, s.consensus, s.chase_pct, s.launchpad, s.brain_action, "
             "s.brain_reason, s.symbol, t.handle, t.source, tp.liq pool_liq, l.state life FROM sig_marks m JOIN signals s ON "
             "s.id=m.signal_id LEFT JOIN token_pools tp ON tp.mint=m.mint LEFT JOIN traders t ON t.id=m.trader_id LEFT JOIN trader_life l ON l.trader_id=m.trader_id WHERE m.ts>=?")
        args: tuple = (since,)
        if side:
            q += " AND m.side=?"
            args += (side,)
        try:
            rows = [dict(r) for r in c.execute(q, args)]
        except sqlite3.OperationalError:          # trader_life yok (eski kurulum)
            rows = [dict(r) for r in c.execute(q.replace(", l.state life", ", NULL life").replace(
                " LEFT JOIN trader_life l ON l.trader_id=m.trader_id", ""), args)]
        for r in rows:
            r["source"] = source_group(r.get("source"))
            r["proven"] = r.get("life") == "proven"
            r["hour"] = time.localtime(r["ts"]).tm_hour
        return rows
    finally:
        c.close()


def calib(path) -> dict:
    return measure.calibration(path, time.time() - 14 * 86400)


def value(r: dict, h: int, cal: dict):
    x = r.get(f"r{h}")
    if x is None or r["status"] not in ("ok", "dead"):
        return None
    return x + measure.cost_of(cal, r.get("pool_liq"))


# ------------------------------------------------------------------ segmentler (SABİT katalog)
def _b(v, edges, labels):
    if v is None:
        return None
    for e, l in zip(edges, labels):
        if v < e:
            return l
    return labels[-1]


def leg_kind(r):
    if r["leg"] == "first":
        return "ilk alım"
    if r["leg"] != "add":
        return None
    if r.get("sold_between"):
        return "ek: satıp geri alma"
    rel = r.get("rel_first")
    return _b(rel, (0.8, 0.95, 1.05, 1.5), ("ek: düşüşte (<0,8x)", "ek: hafif düşüşte (0,8-0,95)",
                                             "ek: aynı fiyat (±%5)", "ek: yükselişte (1,05-1,5x)", "ek: çok yükselmiş (>1,5x)")) \
        or "ek: fiyat bilinmiyor"


def leg_time(r):
    if r["leg"] != "add":
        return None
    return _b(r.get("since_first_min"), (2, 30, 240), ("ek: <2 dk (parçalı emir)", "ek: 2-30 dk", "ek: 30 dk-4 sa",
                                                       "ek: 4 sa+"))


FIRST = lambda r: r["leg"] == "first"          # noqa: E731  (özellikler çoğunlukla yalnız ilk alımda ölçülüyor)
DIMS = {
    "leg": ("Alım türü", leg_kind, None),
    "legtime": ("Ek alım zamanı", leg_time, None),
    "size": ("Trader alım büyüklüğü", lambda r: _b(r.get("usd"), (300, 1000, 5000), ("<$300", "$300-1k", "$1-5k", "≥$5k")), None),
    "age": ("Token yaşı (ilk alım)", lambda r: _b(r.get("age_min"), (60, 1440), ("<1 sa", "1-24 sa", "≥1 gün")), FIRST),
    "liq": ("Likidite (ilk alım)", lambda r: _b(r.get("liq"), (20e3, 100e3), ("<$20k", "$20-100k", "≥$100k")), FIRST),
    "mcap": ("Piyasa değeri (ilk alım)", lambda r: _b(r.get("mcap"), (100e3, 1e6), ("<$100k", "$100k-1M", "≥$1M")), FIRST),
    "bs5m": ("5 dk alım/satım (ilk alım)", lambda r: _b(r.get("bs5m"), (1, 2), ("<1", "1-2", "≥2")), FIRST),
    "crowd": ("Kalabalık (ilk alım)", lambda r: None if r.get("consensus") is None else ("yalnız" if not r["consensus"] else "başkası da aldı"), FIRST),
    "chase": ("Fiyat farkı (ilk alım)", lambda r: _b(r.get("chase_pct"), (0, 10, 30), ("<0", "0-10%", "10-30%", "≥30%")), FIRST),
    "hour": ("Saat (TR)", lambda r: f"{r['hour'] // 4 * 4:02d}-{r['hour'] // 4 * 4 + 4:02d}", None),
    "source": ("Trader kaynağı", lambda r: r.get("source"), None),
    "proven": ("Kanıtlı trader", lambda r: "kanıtlı" if r.get("proven") else "kanıtsız", None),
}
EXTRA = {"trader": ("Trader", lambda r: r.get("handle"), None),
         "launchpad": ("Launchpad (ilk alım)", lambda r: r.get("launchpad"), FIRST),
         "status": ("Ölçüm durumu", lambda r: r.get("status"), None)}


def catalog() -> list[tuple[str, str]]:
    """(boyut, kova) - sabit liste; değişirse SEG_VERSION artar."""
    return [("leg", k) for k in ("ilk alım", "ek: düşüşte (<0,8x)", "ek: hafif düşüşte (0,8-0,95)", "ek: aynı fiyat (±%5)",
                                  "ek: yükselişte (1,05-1,5x)", "ek: çok yükselmiş (>1,5x)", "ek: satıp geri alma")] + \
        [("legtime", k) for k in ("ek: <2 dk (parçalı emir)", "ek: 2-30 dk", "ek: 30 dk-4 sa", "ek: 4 sa+")] + \
        [("size", k) for k in ("<$300", "$300-1k", "$1-5k", "≥$5k")] + \
        [("age", k) for k in ("<1 sa", "1-24 sa", "≥1 gün")] + [("liq", k) for k in ("<$20k", "$20-100k", "≥$100k")] + \
        [("mcap", k) for k in ("<$100k", "$100k-1M", "≥$1M")] + [("bs5m", k) for k in ("<1", "1-2", "≥2")] + \
        [("crowd", k) for k in ("yalnız", "başkası da aldı")] + [("chase", k) for k in ("<0", "0-10%", "10-30%", "≥30%")] + \
        [("hour", f"{h:02d}-{h + 4:02d}") for h in range(0, 24, 4)] + \
        [("source", k) for k in ("FOMO liderlik", "FOMO ortak", "öncü (zincir)", "Birdeye", "elle / liste")] + \
        [("proven", k) for k in ("kanıtlı", "kanıtsız")]


def seg_id(dim, bucket) -> str:
    return f"{dim}={bucket}"


def members(rows, dim, bucket):
    _, fn, flt = {**DIMS, **EXTRA}[dim]
    return [r for r in rows if (flt is None or flt(r)) and fn(r) == bucket]


# ------------------------------------------------------------------ istatistik
def stats(rows: list[dict], h: int, cal: dict, seed: int = 7) -> dict:
    pts = [(r["mint"], r["ts"], v) for r in rows if (v := value(r, h, cal)) is not None]
    out = {"total": len(rows), "n": len(pts), "cover": (len(pts) / len(rows)) if rows else None, "mints": 0,
           "mean": None, "med": None, "win": None, "lo": None, "hi": None, "a": None, "b": None, "ex5": None,
           "traders": len({r["trader_id"] for r in rows})}
    n = len(pts)
    if n < 5:
        return out
    v = sorted(p[2] for p in pts)
    out.update(mean=sum(v) / n, med=v[n // 2], win=sum(1 for x in v if x > 0) / n,
               ex5=(sum(v[:-5]) / (n - 5)) if n > 10 else None)
    tp = sorted(pts, key=lambda p: p[1])
    h2 = n // 2
    out["a"], out["b"] = sum(p[2] for p in tp[:h2]) / h2, sum(p[2] for p in tp[h2:]) / (n - h2)
    g: dict = {}
    for m, _, x in pts:
        s = g.setdefault(m, [0.0, 0])
        s[0] += x
        s[1] += 1
    sums = list(g.values())
    k = len(sums)
    out["mints"] = k
    if k >= 3:
        rnd = random.Random(seed)
        ms = []
        for _ in range(BOOT):
            tot = cnt = 0
            for _ in range(k):
                s = sums[rnd.randrange(k)]
                tot += s[0]
                cnt += s[1]
            ms.append(tot / cnt)
        ms.sort()
        out["lo"], out["hi"] = ms[int(0.025 * BOOT)], ms[int(0.975 * BOOT) - 1]
    return out


def passes(s: dict, need: dict) -> bool:
    return (s["n"] >= need["n"] and s["mints"] >= need["mints"] and (s["lo"] or -1) > 0 and (s["a"] or -1) > 0
            and (s["b"] or -1) > 0 and (s["ex5"] or -1) > 0)


def harmful(s: dict) -> bool:
    return s["n"] >= HIST["n"] and s["hi"] is not None and s["hi"] < 0 and (s["a"] or 0) < 0 and (s["b"] or 0) < 0


def scan(rows, cal, hs=SCAN_H) -> list[dict]:
    out = []
    for dim, b in catalog():
        mem = members(rows, dim, b)
        for h in hs:
            s = stats(mem, h, cal)
            out.append({"seg": seg_id(dim, b), "dim": dim, "label": f"{DIMS[dim][0]}: {b}", "h": h, **s,
                        "cand": passes(s, HIST), "harm": harmful(s)})
    return out


# ------------------------------------------------------------------ ileriye dönük doğrulama (seg_watch)
WATCH_SCHEMA = """
CREATE TABLE IF NOT EXISTS seg_watch (seg TEXT, h INTEGER, ver TEXT, label TEXT, flagged_ts REAL, hist TEXT,
    state TEXT, fwd TEXT, updated REAL, PRIMARY KEY (seg, h, ver));
CREATE TABLE IF NOT EXISTS measure_daily (day TEXT, seg TEXT, h INTEGER, n INTEGER, mean REAL, lo REAL, hi REAL,
    PRIMARY KEY (day, seg, h));
"""
STATE_TR = {"aday": "🟡 Aday (ileriye dönük veri birikiyor)", "dogrulandi": "✅ Doğrulandı (kayıttan sonra da tuttu)",
            "dustu": "❌ Düştü (kayıttan sonra tutmadı)"}


def _short(s: dict) -> dict:
    return {k: (round(v, 5) if isinstance(v, float) else v) for k, v in s.items()
            if k in ("n", "mints", "mean", "med", "win", "lo", "hi", "a", "b", "ex5", "cover")}


def prepare(path) -> dict:
    """Okuma + tarama (ayrı süreçte çalışır, salt-okunur bağlantı)."""
    rows = load(path, 14)
    cal = calib(path)
    return {"rows": rows, "cal": cal, "scan": scan(rows, cal)}


def update_watch(db, path, now: float | None = None, prep: dict | None = None) -> dict:
    """Tarama + aday kaydı + ileriye dönük durum + günlük anlık görüntü. Döner: {events, scan, cal}. (db: yazma,
    ana iş parçacığında; prep verilmezse okuma da burada yapılır)"""
    now = now or time.time()
    db.db.executescript(WATCH_SCHEMA)
    prep = prep or prepare(path)
    rows, cal, sc = prep["rows"], prep["cal"], prep["scan"]
    ev = []
    have = {(r["seg"], r["h"]): dict(r) for r in db.q("SELECT * FROM seg_watch WHERE ver=?", (SEG_VERSION,))}
    for s in sc:
        if s["cand"] and (s["seg"], s["h"]) not in have:
            db.x("INSERT INTO seg_watch(seg, h, ver, label, flagged_ts, hist, state, fwd, updated) VALUES (?,?,?,?,?,?,?,?,?)",
                 (s["seg"], s["h"], SEG_VERSION, s["label"], now, json.dumps(_short(s)), "aday", "{}", now))
            ev.append({"kind": "new", "label": s["label"], "h": s["h"], "s": s})
    dim_of = {seg_id(d, b): (d, b) for d, b in catalog()}
    for (seg, h), w in have.items():
        if seg not in dim_of:
            continue
        d, b = dim_of[seg]
        fr = [r for r in members(rows, d, b) if r["ts"] > w["flagged_ts"]]
        f = stats(fr, h, cal)
        st = w["state"]
        if f["n"] >= FWD["n"] and f["mints"] >= FWD["mints"]:
            new = "dogrulandi" if passes(f, FWD) else ("dustu" if (f["mean"] or 0) <= 0 or (f["ex5"] or 0) <= 0 else st)
        else:
            new = st
        if new != st:
            ev.append({"kind": new, "label": w["label"], "h": h, "s": f})
        db.x("UPDATE seg_watch SET state=?, fwd=?, updated=? WHERE seg=? AND h=? AND ver=?",
             (new, json.dumps(_short(f)), now, seg, h, SEG_VERSION))
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    db.db.executemany("INSERT OR REPLACE INTO measure_daily(day, seg, h, n, mean, lo, hi) VALUES (?,?,?,?,?,?,?)",
                      [(day, s["seg"], s["h"], s["n"], s["mean"], s["lo"], s["hi"]) for s in sc])
    db.db.commit()
    return {"events": ev, "scan": sc, "cal": cal}


def health(path, now: float | None = None) -> dict:
    now = now or time.time()
    c = connect(path)
    try:
        r = c.execute("SELECT COUNT(*) n, SUM(status IN ('ok','dead')) ok, SUM(status='pending') pend, "
                      "SUM(status='no_trade') nt, SUM(status='no_pool') np FROM sig_marks WHERE ts>=? AND ts<?",
                      (now - 86400 - 3600, now - 3600)).fetchone()
        tot = c.execute("SELECT COUNT(*) n, SUM(r10 IS NOT NULL) m10 FROM sig_marks WHERE ts>=?",
                        (now - 7 * 86400,)).fetchone()
        comp = {x["arm"]: (x["v"] or 0) / x["d"] for x in c.execute(
            "SELECT a.arm, COUNT(*) d, SUM(a.ret IS NOT NULL) v FROM lab_arms a JOIN positions p ON p.id=a.pid WHERE "
            "a.done=1 AND p.opened_ts>=? GROUP BY a.arm", (now - 2 * 86400,)) if x["d"]}
        return {"sig24": r["n"] or 0, "ok24": r["ok"] or 0, "pending24": r["pend"] or 0, "no_trade24": r["nt"] or 0,
                "no_pool24": r["np"] or 0, "cover24": ((r["ok"] or 0) / r["n"]) if r["n"] else None,
                "n7": tot["n"] or 0, "m10_7": tot["m10"] or 0, "lab_completion": comp}
    finally:
        c.close()


def panel(db, path, last: dict | None = None) -> dict:
    """Panel için sade özet: sağlık, kalibrasyon, izlenen adaylar, zararlılar (son taramadan)."""
    db.db.executescript(WATCH_SCHEMA)
    w = [dict(r) for r in db.q("SELECT * FROM seg_watch WHERE ver=? ORDER BY state, flagged_ts", (SEG_VERSION,))]
    for x in w:
        x["hist"] = json.loads(x["hist"] or "{}")
        x["fwd"] = json.loads(x["fwd"] or "{}")
    sc = (last or {}).get("scan") or []
    harm = sorted([s for s in sc if s["harm"] and s["h"] == 10], key=lambda s: s["mean"])[:8]
    base = {s["h"]: s for s in sc if s["seg"] == seg_id("leg", "ilk alım")}
    cal = (last or {}).get("cal") or {}
    return {"health": health(path), "cal": cal.get("buckets") or {}, "watch": w,
            "harm": [{k: s[k] for k in ("label", "h", "n", "mean", "lo", "hi", "mints")} for s in harm],
            "base": {h: {k: base[h][k] for k in ("n", "mean", "lo", "hi")} for h in base},
            "cells": len(catalog()) * len(SCAN_H), "ver": SEG_VERSION, "fwd_need": FWD["n"],
            "scanned": (last or {}).get("ts")}


# ------------------------------------------------------------------ komut satırı
def _fmt(s, h=None) -> str:
    if s["mean"] is None:
        return f"n={s['n']:4d} (ölçülen {s['n']}/{s['total']})"
    pct = lambda x: "  -  " if x is None else f"{x * 100:+5.1f}"   # noqa: E731
    return (f"n={s['n']:4d} tok={s['mints']:3d} ort {pct(s['mean'])}% [{pct(s['lo'])},{pct(s['hi'])}] med {pct(s['med'])}% "
            f"kârlı %{s['win'] * 100:3.0f} en iyi5 hariç {pct(s['ex5'])}% yarılar {pct(s['a'])}/{pct(s['b'])} "
            f"kapsam %{(s['cover'] or 0) * 100:.0f}")


# ------------------------------------------------------------------ kalabalık testi (12 Ekim akşam, önceden yazıldı)
CROWD_BUCKETS = ((0, 10_000, "<10 bin"), (10_000, 40_000, "10–40 bin"), (40_000, 10**12, "≥40 bin"))
CROWD_SINCE = 1791826000.0     # 12 Ekim ~21:00: bundan sonraki girişler = İLERİYE dönük test (öncesi: hipotezi doğuran veri)


def crowd_bucket(f) -> str:
    if f is None:
        return "takipçi bilinmiyor"
    for lo, hi, lab in CROWD_BUCKETS:
        if lo <= f < hi:
            return lab
    return "takipçi bilinmiyor"


def crowd(path, since: float | None = None) -> list[dict]:
    """Hipotez: FOMO'da çok takip edilen trader alınca takipçiler aynı token'a girer, biz tepeden alırız. Birincil ölçü
    sonuç değil MEKANİZMA: giriş farkı = bizim giriş fiyatımız / trader'ın fiyatı - 1 (laboratuvar + gerçek kopya).
    İkincil (gürültülü): laboratuvarın copy15 kolu ortalaması."""
    c = connect(path)
    try:
        c.execute("SELECT 1 FROM trader_followers LIMIT 1")
    except sqlite3.OperationalError:
        return []
    rows = c.execute(
        "SELECT p.id, p.book, p.trader_id, p.entry_price_sol * p.sol_usd_open / p.trader_price_usd - 1 AS gap, "
        "f.followers, t.source, (SELECT ret FROM lab_arms a WHERE a.pid=p.id AND a.arm='copy15' AND a.done=1) AS ret "
        "FROM positions p JOIN traders t ON t.id=p.trader_id LEFT JOIN trader_followers f ON f.wallet=t.wallet "
        "WHERE p.book IN ('lab','live') AND p.trader_price_usd>0 AND p.entry_price_sol>0 AND p.sol_usd_open>0 "
        "AND p.opened_ts>=? AND (p.book='lab' OR (p.real=1 AND p.policy='copy'))", (since or 0,)).fetchall()
    groups: dict = {}
    for r in rows:
        if r["gap"] is None or not -0.9 < r["gap"] < 5:
            continue
        groups.setdefault(crowd_bucket(r["followers"]), []).append(r)
    out = []
    for lab in [b[2] for b in CROWD_BUCKETS] + ["takipçi bilinmiyor"]:
        v = groups.get(lab) or []
        if not v:
            continue
        g = sorted(r["gap"] for r in v)
        rets = [r["ret"] for r in v if r["ret"] is not None]
        out.append({"bucket": lab, "n": len(v), "traders": len({r["trader_id"] for r in v}),
                    "gap_med": g[len(g) // 2], "gap_mean": sum(g) / len(g),
                    "gap_p75": g[3 * len(g) // 4], "ret_n": len(rets),
                    "ret_mean": sum(rets) / len(rets) if rets else None})
    return out


def main(argv=None):
    from .config import DATA
    ap = argparse.ArgumentParser(prog="python -m fomokiller.analysis")
    ap.add_argument("--db", default=str(DATA / "fomokiller.db"))
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--h", default="10")
    ap.add_argument("--by", default=None, help="boyut: " + ", ".join(list(DIMS) + list(EXTRA)))
    ap.add_argument("--where", default=None, help="python ifadesi, satır alanlarıyla (bkz. modül açıklaması)")
    ap.add_argument("--side", default="buy", help="buy | sell | all")
    ap.add_argument("--min", type=int, default=10, help="--by için en az ölçülen sonuç")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--crowd", action="store_true", help="kalabalık testi (giriş farkı takipçi grubuna göre)")
    a = ap.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    if a.crowd:
        for title, since in (("İLERİYE DÖNÜK (12 Ekim 21:00 sonrası = asıl test)", CROWD_SINCE),
                             ("TÜMÜ (hipotezi doğuran veri dahil)", time.time() - a.days * 86400)):
            print(f"\n=== {title} ===  giriş farkı = bizim giriş / trader'ın fiyatı - 1 (mekanizma); copy15 = ikincil")
            for b in crowd(a.db, since):
                rm = "–" if b["ret_mean"] is None else f"{b['ret_mean'] * 100:+.1f}% (n{b['ret_n']})"
                print(f"  {b['bucket']:20s} n{b['n']:5d} · {b['traders']:3d} trader · fark medyan {b['gap_med'] * 100:+.1f}% "
                      f"ort {b['gap_mean'] * 100:+.1f}% p75 {b['gap_p75'] * 100:+.1f}% · copy15 {rm}")
        return
    if a.health:
        print(json.dumps({"health": health(a.db), "calibration": calib(a.db)}, ensure_ascii=False, indent=1, default=str))
        return
    if a.watch:
        c = connect(a.db)
        for r in c.execute("SELECT * FROM seg_watch ORDER BY state, flagged_ts"):
            print(f"{STATE_TR.get(r['state'], r['state'])} · {r['label']} · {r['h']} dk · kayıt "
                  f"{time.strftime('%m-%d %H:%M', time.localtime(r['flagged_ts']))}\n   geçmiş {r['hist']}\n   ileri  {r['fwd']}")
        return
    hs = [int(x) for x in a.h.split(",")]
    rows = load(a.db, a.days, None if a.side == "all" else a.side)
    if a.where:
        rows = [r for r in rows if eval(a.where, {}, dict(r))]  # noqa: S307  (yerel araç, kullanıcının kendi ifadesi)
    cal = calib(a.db)
    print(f"{len(rows)} sinyal · son {a.days:g} gün · {COST_NOTE} · maliyet (likiditeye göre) "
          + ", ".join(f"{b} {v['offset'] * 100:+.1f} (n{v['n']}, r {v['corr'] or 0:.2f})" for b, v in (cal.get("buckets") or {}).items()))
    if a.by:
        title, fn, flt = {**DIMS, **EXTRA}[a.by]
        groups: dict = {}
        for r in rows:
            if flt is None or flt(r):
                groups.setdefault(fn(r), []).append(r)
        for h in hs:
            print(f"\n=== {title} · {h} dk ===")
            res = [(k, stats(v, h, cal)) for k, v in groups.items() if k is not None]
            res = [x for x in res if x[1]["n"] >= a.min]
            for k, s in sorted(res, key=lambda x: -(x[1]["mean"] or -9)):
                print(f"  {str(k)[:34]:34s} {_fmt(s)}")
        return
    for h in hs:
        print(f"\n=== TÜMÜ · {h} dk ===\n  {_fmt(stats(rows, h, cal))}")
        sc = scan(rows, cal, (h,))
        print(f"  ({len(sc)} segment; geçmiş şartı: n≥{HIST['n']}, ≥{HIST['mints']} token, alt sınır>0, iki yarı>0, "
              f"en iyi 5 hariç>0 · şansla geçme beklenen ≈ {len(sc) * 0.02:.0f}; aday ≠ doğrulandı)")
        for s in sorted(sc, key=lambda s: -(s["mean"] if s["mean"] is not None else -9)):
            if s["n"] >= 20:
                tag = "🟡" if s["cand"] else ("❌" if s["harm"] else "  ")
                print(f"  {tag} {s['label'][:44]:44s} {_fmt(s)}")


if __name__ == "__main__":
    main()
