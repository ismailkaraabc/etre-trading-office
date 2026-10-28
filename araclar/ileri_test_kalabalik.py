"""kalabalik_v1 ileri test değerlendiricisi (ölçüt: araclar/ileri_test_kalabalik_v1.json, DONMUŞ).
Kullanım: python araclar/ileri_test_kalabalik.py"""
import json
import math
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
OLC = json.loads((KOK / "araclar" / "ileri_test_kalabalik_v1.json").read_text(encoding="utf-8"))
T0, T1 = (time.mktime(time.strptime(x, "%Y-%m-%d %H:%M")) for x in OLC["pencere"])


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    rows = c.execute("""SELECT ls.sonuc, ls.acilis_ts, p.varlik, p.trader_id, s.ts FROM lab_sonuc ls
        JOIN pozisyon p ON p.id=ls.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id
        WHERE ls.taraf='spot' AND ls.kol='ana' AND ls.sonuc IS NOT NULL AND ls.acilis_ts>=? AND ls.acilis_ts<?""",
                     (T0, T1)).fetchall()
    g = {"A": [], "B": []}
    for y, a, tok, tid, sts in rows:
        sts = sts or a
        n = c.execute("SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=?"
                      " AND ts>=? AND ts<? AND trader_id!=?", (tok, sts - 600, sts, tid)).fetchone()[0]
        g["A" if n <= 3 else "B"].append((max(-1.0, min(y, 1.0)), tok, time.strftime("%m-%d", time.localtime(a))))
    print(f"{OLC['ad']} · pencere {OLC['pencere'][0]} – {OLC['pencere'][1]} · şimdi {time.strftime('%m-%d %H:%M')}")

    def ort(v):
        return sum(x[0] for x in v) / len(v) if v else float("nan")
    for k in "AB":
        print(f"  {k}: n {len(g[k]):6}  ort {100 * ort(g[k]):+.2f}%")
    # token kümelenmiş fark SE
    se2 = 0.0
    for k in "AB":
        tok = defaultdict(list)
        for y, t, _ in g[k]:
            tok[t].append(y)
        tm = [sum(v) / len(v) for v in tok.values()]
        se2 += (st.pstdev(tm) ** 2 / len(tm)) if len(tm) > 1 else 0
    fark = ort(g["A"]) - ort(g["B"])
    alt = fark - 1.96 * math.sqrt(se2)
    gunler = sorted({d for k in "AB" for *_, d in g[k]})
    iyi = sum(1 for d in gunler if ort([x for x in g["A"] if x[2] == d]) > ort([x for x in g["B"] if x[2] == d]))
    print(f"  fark A−B {100 * fark:+.2f} pt  GA95 alt {100 * alt:+.2f} · A>B gün {iyi}/{len(gunler)}")
    o = [len(g["B"]) >= 300, alt > 0, bool(gunler) and iyi / len(gunler) >= 0.6]
    for ad, v in zip(OLC["olcutler"], o):
        print(f"    [{'✓' if v else ' '}] {ad}")
    if time.time() < T1:
        print("  KARAR YOK: pencere sürüyor")
    else:
        print("  SONUÇ:", "GEÇTİ" if all(o) else "GEÇMEDİ")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
