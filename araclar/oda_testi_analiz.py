"""Oda testi (temiz lab; gerçek kapı gibi lab'a girişten sonraki gölgeler, t0 öncesi son 6) geçen vs geçmeyen:
bir sonraki param_gecmis anına kadar (çakışmasız) gölge sonucu.
Kullanım: python araclar/oda_testi_analiz.py [--kirp3]   (kazanç üst sınırı +%50; --kirp3: sistemin kendi +%300'ü)"""
import random
import sqlite3
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from etre2 import puan as P  # noqa: E402

c = sqlite3.connect(str(KOK / "veri" / "etre2.db"))
c.row_factory = sqlite3.Row
rnd = random.Random(3)
KIRP = 3.0 if "--kirp3" in sys.argv else 0.5
for taraf in ("spot", "kaldirac"):
    L = defaultdict(list)
    for r in c.execute("SELECT trader_id, sonuc, acilis_ts, cikis_ts FROM lab_sonuc WHERE taraf=? AND kol='ana' AND kaynak<>'gecmis'"
                       " ORDER BY cikis_ts", (taraf,)):
        L[r["trader_id"]].append(dict(r))
    anlar = [r[0] for r in c.execute("SELECT DISTINCT ts FROM param_gecmis WHERE taraf=? ORDER BY ts", (taraf,))]
    grup = {"geçen": [], "geçmeyen (≥6 gölge)": [], "gölge <6": []}
    an_fark = []
    for i, t0 in enumerate(anlar):
        bit = anlar[i + 1] if i + 1 < len(anlar) else t0 + 6 * 3600
        g_an, k_an = [], []
        for tid, lg in c.execute("SELECT g.trader_id, t.lab_giris_ts FROM param_gecmis g JOIN trader t ON t.id=g.trader_id"
                                 " WHERE g.taraf=? AND g.ts=?", (taraf, t0)).fetchall():
            once = [max(-1, min(3, x["sonuc"])) for x in L.get(tid, []) if (lg or 0) <= x["acilis_ts"] and x["cikis_ts"] < t0]
            sonra = [min(KIRP, max(-1, x["sonuc"])) for x in L.get(tid, []) if t0 <= x["acilis_ts"] < bit]
            if not sonra:
                continue
            t = P.oda_testi(once, 6, 0.4, 1.0)
            k = "geçen" if t["gecti"] else ("gölge <6" if t["n"] < 6 else "geçmeyen (≥6 gölge)")
            grup[k] += sonra
            (g_an if t["gecti"] else k_an).extend(sonra)
        if len(g_an) >= 3 and len(k_an) >= 3:
            an_fark.append(st.mean(g_an) - st.mean(k_an))
    print(f"\n{taraf.upper()} oda testi (temiz veri, kazanç ≤ +%{KIRP*100:.0f}) -> sonraki gölgeler:")
    for k, xs in grup.items():
        if xs:
            print(f"  {k:22} n {len(xs):5}  ort {st.mean(xs)*100:+6.2f}%  medyan {st.median(xs)*100:+6.2f}%"
                  f"  kazanma {sum(x > 0 for x in xs)/len(xs):.0%}")
    if an_fark:
        b = sorted(st.mean(rnd.choice(an_fark) for _ in an_fark) for _ in range(2000))
        print(f"  an başına (geçen − geçmeyen): ort {st.mean(an_fark)*100:+.2f} pt, GA [{b[50]*100:+.2f}, {b[1949]*100:+.2f}],"
              f" {sum(f > 0 for f in an_fark)}/{len(an_fark)} anda pozitif")
