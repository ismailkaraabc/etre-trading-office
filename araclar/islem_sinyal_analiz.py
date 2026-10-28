"""İşlem düzeyi sinyaller: trader yerine "hangi alım" — temiz spot lab gölgelerinde (kol 'ana', canlı) alım anı özellikleri
-> gölge sonucu. Her özellik dilimlere ayrılır; iki zaman yarısında ayrı ölçülür (yalnız ikisinde aynı yönde olan ciddiye alınır).
Kullanım: python araclar/islem_sinyal_analiz.py [--kirp3]"""
import json
import random
import sqlite3
import statistics as st
import sys
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
c = sqlite3.connect(str(KOK / "veri" / "etre2.db"))
c.row_factory = sqlite3.Row
KIRP = 3.0 if "--kirp3" in sys.argv else 0.5
rnd = random.Random(5)

rows = [dict(r) for r in c.execute(
    "SELECT l.sonuc, l.acilis_ts, p.trader_id, p.varlik, p.gecikme_sn, p.kayma_pct, p.durum_json, s.usd, s.ts sts, s.kaynak,"
    " t.olusma, t.likidite tlik, t.mcap FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id"
    " LEFT JOIN token t ON t.mint=p.varlik WHERE l.taraf='spot' AND l.kol='ana' AND l.kaynak<>'gecmis' ORDER BY l.acilis_ts")]

# trader'ın alım büyüklüğü normali (tüm alım sinyallerinden medyan) ve token başına alım zamanları (konsensüs)
med_usd = {r[0]: r[1] for r in c.execute(
    "SELECT trader_id, AVG(usd) FROM (SELECT trader_id, usd, ROW_NUMBER() OVER (PARTITION BY trader_id ORDER BY usd) rn,"
    " COUNT(*) OVER (PARTITION BY trader_id) n FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>0)"
    " WHERE rn BETWEEN n/2.0 AND n/2.0+1 GROUP BY trader_id")}
alimlar = defaultdict(list)
for r in c.execute("SELECT varlik, trader_id, ts FROM sinyal WHERE taraf='spot' AND yon='buy' ORDER BY ts"):
    alimlar[r[0]].append((r[2], r[1]))

for r in rows:
    dj = json.loads(r["durum_json"] or "{}")
    r["lik"] = dj.get("lik") or r["tlik"]
    r["ikna"] = (r["usd"] / med_usd[r["trader_id"]]) if r["usd"] and med_usd.get(r["trader_id"]) else None
    lst = alimlar.get(r["varlik"], [])
    ts_l = [x[0] for x in lst]
    i0, i1 = bisect_left(ts_l, r["sts"] - 1800), bisect_left(ts_l, r["sts"])
    r["konsensus"] = len({x[1] for x in lst[i0:i1] if x[1] != r["trader_id"]})       # önceki 30 dk'da başka izlenen alıcı
    r["yas_dk"] = ((r["sts"] - r["olusma"]) / 60) if r["olusma"] else None
    r["y"] = max(-1.0, min(KIRP, r["sonuc"]))

orta = rows[len(rows) // 2]["acilis_ts"] if rows else 0
print(f"temiz spot gölge (sinyalli): {len(rows)}  · havuz ort {st.mean(r['y'] for r in rows)*100:+.1f}%"
      f"  (kazanç ≤ +%{KIRP*100:.0f}) · yarı sınırı {__import__('time').strftime('%m-%d %H:%M', __import__('time').localtime(orta))}")


def dilim(ad, f, sinirlar, etiket):
    print(f"\n{ad}")
    for j in range(len(sinirlar) + 1):
        lo = sinirlar[j - 1] if j else None
        hi = sinirlar[j] if j < len(sinirlar) else None
        sec = [r for r in rows if f(r) is not None and (lo is None or f(r) >= lo) and (hi is None or f(r) < hi)]
        if len(sec) < 20:
            continue
        a = [r["y"] for r in sec if r["acilis_ts"] < orta]
        b = [r["y"] for r in sec if r["acilis_ts"] >= orta]
        boot = sorted(st.mean(rnd.choice([r["y"] for r in sec]) for _ in sec) for _ in range(1000))
        print(f"  {etiket(lo, hi):22} n {len(sec):4}  ort {st.mean(r['y'] for r in sec)*100:+6.1f}% [GA {boot[25]*100:+.1f},{boot[974]*100:+.1f}]"
              f"  kazanma {sum(r['y'] > 0 for r in sec)/len(sec):.0%}  | 1. yarı {st.mean(a)*100 if a else float('nan'):+6.1f}% (n{len(a)})"
              f"  2. yarı {st.mean(b)*100 if b else float('nan'):+6.1f}% (n{len(b)})")


ar = lambda u: (lambda lo, hi: f"{'' if lo is None else lo}{u}–{'' if hi is None else hi}{u}")
dilim("İKNA: trader alımı / kendi medyan alımı", lambda r: r["ikna"], [0.5, 1, 2, 4], ar("x"))
dilim("KONSENSÜS: önceki 30 dk'da aynı tokeni alan başka izlenen trader", lambda r: r["konsensus"], [1, 2, 4], ar(""))
dilim("LİKİDİTE ($)", lambda r: r["lik"], [10_000, 30_000, 100_000, 1_000_000], ar(""))
dilim("TOKEN YAŞI (dk, alım anında)", lambda r: r["yas_dk"], [10, 60, 360, 1440, 10080], ar("dk"))
dilim("TRADER ALIM TUTARI ($)", lambda r: r["usd"], [100, 300, 1000, 3000], ar("$"))
dilim("GECİKME (sn, sinyal -> gölge)", lambda r: r["gecikme_sn"], [2, 5, 15], ar("sn"))
dilim("GİRİŞ KAYMASI (bizim / trader fiyatı − 1)", lambda r: r["kayma_pct"], [0, 0.01, 0.03], ar(""))
dilim("KAYNAK", lambda r: {"zincir-ws": 0, "zincir-denetim": 1, "akis": 2}.get(r["kaynak"], 3), [1, 2, 3],
      lambda lo, hi: {None: "zincir-ws", 1: "zincir-denetim", 2: "akış", 3: "diğer"}[lo])
