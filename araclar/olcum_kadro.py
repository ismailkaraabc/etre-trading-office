"""Kadro fikri ölçümü: sinyal ANINDA trader hangi durumdaydı (oda / deneme / aday / izleniyor) -> gölgenin sonucu.
Durum trader_log geçişlerinden yeniden kurulur (gelecekten bilgi yok)."""
import bisect
import json
import math
import random
import sqlite3
import statistics as st
import time
from collections import defaultdict

c = sqlite3.connect("file:veri/etre2.db?mode=ro", uri=True, timeout=30)
c.row_factory = sqlite3.Row
gecis = defaultdict(list)
for r in c.execute("SELECT trader_id, ts, yeni FROM trader_log WHERE yeni IS NOT NULL ORDER BY ts"):
    gecis[r["trader_id"]].append((r["ts"], r["yeni"]))
zaman = {k: [x[0] for x in v] for k, v in gecis.items()}


def durum(tid, t):
    z = zaman.get(tid)
    if not z:
        return "?"
    i = bisect.bisect_right(z, t) - 1
    return gecis[tid][i][1] if i >= 0 else "?"


def ga(E):
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(5)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def satir(ad, E, orta):
    if not E:
        print(f"  {ad:40s} n   0")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    g = ga(E)
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:40s} n{n:5d} ort {sum(xs)/n*100:+6.2f}%" + (f" GA [{g[0]*100:+6.1f},{g[1]*100:+6.1f}]" if g else " GA [     yok     ]")
          + f" med {st.median(xs)*100:+6.1f}% w%{sum(x>0 for x in xs)/n*100:3.0f} | yarı {(sum(x1)/len(x1)*100 if x1 else float('nan')):+6.1f}/"
          f"{(sum(x2)/len(x2)*100 if x2 else float('nan')):+6.1f}" + (f" | en iyi 3 hariç {sum(h3)/len(h3)*100:+6.2f}" if h3 else "")
          + f" | tr {len({e['tr'] for e in E})}")


for baslik, kol, min_usd in (("KURAL BÜYÜKLÜĞÜ (≥3000 $, lik ≥30k), gerçek teklif kolu", "kopya", 3000.0),
                             ("BÜTÜN ALIMLAR (≥20 $), gerçek teklif kolu", "kopya", 20.0),
                             ("BÜTÜN ALIMLAR, okunan fiyat ('ana' kolu, 29 Eki+)", "ana", 20.0)):
    E = []
    for r in c.execute("SELECT l.sonuc, l.acilis_ts t, p.trader_id tr, p.varlik, p.durum_json, s.usd FROM lab_sonuc l JOIN pozisyon p"
                       " ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol=? AND l.kaynak='v2'"
                       " AND l.acilis_ts>=strftime('%s','2026-10-29')", (kol,)):
        if (r["usd"] or 0) < min_usd:
            continue
        if min_usd >= 3000:
            try:
                d = json.loads(r["durum_json"] or "{}")
            except ValueError:
                d = {}
            if float(d.get("lik") or 0) < 30000:
                continue
        E.append(dict(r=max(-1.0, min(10.0, r["sonuc"])), t=r["t"], tr=r["tr"], tok=r["varlik"], d=durum(r["tr"], r["t"])))
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    print(f"\n== {baslik} · n{len(E)}")
    satir("tümü", E, orta)
    for d in ("oda", "deneme", "aday", "izleniyor", "elendi", "?"):
        satir(f"sinyal anında '{d}'", [e for e in E if e["d"] == d], orta)
    satir("oda + deneme (kadro)", [e for e in E if e["d"] in ("oda", "deneme")], orta)
    satir("kadro dışı", [e for e in E if e["d"] not in ("oda", "deneme")], orta)
print("\nkadro büyüklüğü şimdi:", [tuple(r) for r in c.execute("SELECT durum, count(*) FROM trader WHERE taraf='spot' AND durum IN ('oda','deneme','aday') GROUP BY 1")])
