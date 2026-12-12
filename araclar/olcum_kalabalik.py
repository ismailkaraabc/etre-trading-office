"""19 Kas ön kayıt aracı (DURUM 19 Kas 22:45). Kalabalık = geç mi? Gölgenin açılışından ÖNCEKİ 24 sa'te o tokende ≥1000 $ alım yapan FARKLI izlenen trader sayısı (bilgi sızıntısı
yok: yalnız geçmiş). Teklif ('kopya') ve okunan fiyat ('ana') kolları; masa kümesi + kural büyüklüğü. Salt okunur."""
import bisect
import json
import random
import sqlite3
import statistics as st
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
random.seed(12)
c = sqlite3.connect("file:veri/etre2.db?mode=ro", uri=True, timeout=60)
c.row_factory = sqlite3.Row
BAS = "2026-10-29"

alim = defaultdict(list)       # varlik -> [(ts, trader)]
for r in c.execute("SELECT varlik, ts, trader_id FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>=1000 AND kaynak!='zincir-pump'"
                   " AND ts>=strftime('%s',?) - 86400", (BAS,)):
    alim[r[0]].append((r[1], r[2]))
for v in alim.values():
    v.sort()
zaman = {k: [x[0] for x in v] for k, v in alim.items()}


def kalabalik(tok, t):
    z = zaman.get(tok) or []
    i, j = bisect.bisect_left(z, t - 86400), bisect.bisect_left(z, t - 1)
    return len({alim[tok][k][1] for k in range(i, j)})


def ga(x, tok):
    by = defaultdict(list)
    for a, b in zip(x, tok):
        by[b].append(a)
    k = list(by)
    if len(k) < 3:
        return float("nan"), float("nan")
    m = sorted(st.mean([v for kk in random.choices(k, k=len(k)) for v in by[kk]]) for _ in range(1200))
    return m[30], m[1170]


def satir(ad, X):
    if len(X) < 5:
        print(f"  {ad:26s} n{len(X)}")
        return
    s = [v["s"] for v in X]
    lo, hi = ga(s, [v["tok"] for v in X])
    h = len(X) // 2
    print(f"  {ad:26s} n{len(X):4d} tok {len({v['tok'] for v in X}):3d} ort {100 * st.mean(s):+6.2f}% med {100 * st.median(s):+6.2f}%"
          f" GA[{100 * lo:+.1f},{100 * hi:+.1f}] yarılar {100 * st.mean(s[:h]):+.1f}/{100 * st.mean(s[h:]):+.1f}")


for kol in ("kopya", "ana"):
    X = []
    for r in c.execute("SELECT l.sonuc, l.acilis_ts t, p.varlik, p.durum_json, s.usd FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                       " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol=? AND l.kaynak='v2'"
                       " AND l.acilis_ts>=strftime('%s',?) AND l.sonuc IS NOT NULL", (kol, BAS)):
        if (r["usd"] or 0) < 3000:
            continue
        d = json.loads(r["durum_json"] or "{}")
        oz = d.get("oz") or {}
        if float(d.get("lik") or 0) < 30000:
            continue
        if not ((oz.get("puan") is None or oz.get("puan") >= 45) and (oz.get("m") is None or oz.get("m") > 0)):
            continue
        X.append(dict(s=max(-1.0, min(10.0, r["sonuc"])), tok=r["varlik"], t=r["t"], k=kalabalik(r["varlik"], r["t"])))
    X.sort(key=lambda v: v["t"])
    print(f"== kol {kol}: {len(X)} gölge · kalabalık medyanı {st.median(v['k'] for v in X):.0f}")
    for ad, lo_, hi_ in (("0–2 trader (erken)", 0, 3), ("3–9", 3, 10), ("10–29", 10, 30), ("30–79", 30, 80), ("80+ (çok kalabalık)", 80, 10 ** 6)):
        satir(ad, [v for v in X if lo_ <= v["k"] < hi_])
