"""Geç akış ölçümü (14 Kas 2026): spot kural girişlerinde (≥3000 $ alım, likidite ≥30k $) sonuç; sinyal kaynağına, giriş
gecikmesine ve trader'ın sinyal anındaki puanına göre. Salt okunur.

İki bağımsız ölçü:
  A) lab 'kopya' kolu (gerçek Jupiter teklifiyle giriş; bozuk fiyat / kayıp işaretli kollar hariç; 'akisgec' ayrı gösterilir)
  B) ana masa (defter ana + ana_arsiv, 30 Eki'den beri), işlemin kendi sonuc_pct'si
Her satır: n, ortalama ± %95 (token kümeli bootstrap), medyan, kazanma, iki zaman yarısı, en iyi 3 hariç ortalama.
Kullanım: python araclar/olcum_gec_akis.py
"""
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
MIN_USD, MIN_LIK = 3000.0, 30000.0


def ga_kumeli(E, alan="r", tekrar=1000):
    """Token kümeli bootstrap ile ortalamanın %95 aralığı (aynı tokendeki işlemler bağımsız değil)."""
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e[alan])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(7)
    ort = []
    for _ in range(tekrar):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        ort.append(sum(xs) / len(xs))
    ort.sort()
    return ort[int(0.025 * tekrar)], ort[int(0.975 * tekrar)]


def satir(ad, E, orta):
    if not E:
        print(f"  {ad:42s} n   0")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    m = sum(xs) / n
    ga = ga_kumeli(E)
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:42s} n{n:4d} ort {m * 100:+6.2f}%"
          + (f" GA [{ga[0] * 100:+6.1f},{ga[1] * 100:+6.1f}]" if ga else " GA [   yok     ]")
          + f" med {st.median(xs) * 100:+6.1f}% w%{sum(x > 0 for x in xs) / n * 100:3.0f}"
          + f" | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+6.1f}/{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+6.1f}"
          + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else "")
          + f" | token {len({e['tok'] for e in E})}")


def kirilim(baslik, E):
    if not E:
        print(f"\n== {baslik}: veri yok")
        return
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    print(f"\n== {baslik}  ({time.strftime('%m-%d', time.localtime(T[0]))} – {time.strftime('%m-%d', time.localtime(T[-1]))}, "
          f"yarı sınırı {time.strftime('%m-%d', time.localtime(orta))})")
    satir("tümü", E, orta)
    print(" - kaynak")
    for k in sorted({e["kay"] for e in E}, key=str):
        satir(f"kaynak {k}", [e for e in E if e["kay"] == k], orta)
    print(" - giriş gecikmesi (sn)")
    for lo, hi in ((0, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, 1e9)):
        satir(f"gecikme {lo:g}–{hi:g}" if hi < 1e8 else f"gecikme {lo:g}+", [e for e in E if e["gec"] is not None and lo <= e["gec"] < hi], orta)
    satir("gecikme bilinmiyor", [e for e in E if e["gec"] is None], orta)
    print(" - trader puanı (sinyal anı)")
    satir("puan yok", [e for e in E if e["puan"] is None], orta)
    satir("puan < 45", [e for e in E if e["puan"] is not None and e["puan"] < 45], orta)
    satir("puan ≥ 45", [e for e in E if e["puan"] is not None and e["puan"] >= 45], orta)
    print(" - çapraz: gecikme × puan")
    for gad, gs in (("< 10 sn", lambda g: g is not None and g < 10), ("≥ 10 sn", lambda g: g is not None and g >= 10)):
        for pad, ps in (("puan yok", lambda p: p is None), ("puan < 45", lambda p: p is not None and p < 45),
                        ("puan ≥ 45", lambda p: p is not None and p >= 45)):
            satir(f"{gad} · {pad}", [e for e in E if gs(e["gec"]) and ps(e["puan"])], orta)
    print(" - aday kural: 'gecikme ≥ 10 sn VE (puan yok ya da < 45)' elenirse")
    el = [e for e in E if e["gec"] is not None and e["gec"] >= 10 and (e["puan"] is None or e["puan"] < 45)]
    satir("elenen", el, orta)
    satir("kalan", [e for e in E if e not in el], orta)
    print(" - aday kural: 'gecikme ≥ 10 sn' tümü elenirse")
    el = [e for e in E if e["gec"] is not None and e["gec"] >= 10]
    satir("elenen", el, orta)
    satir("kalan", [e for e in E if e not in el], orta)


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    # ---- A) lab kopya kolu
    A, G = [], []
    for r in c.execute(
            "SELECT l.sonuc, l.kol, l.acilis_ts, p.varlik, p.gecikme_sn, p.durum_json, s.usd, s.kaynak, s.ts sts, s.alinan_ts"
            " FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id"
            " WHERE l.taraf='spot' AND l.kol IN ('kopya','kopya:akisgec:gec') AND l.acilis_ts>=strftime('%s','2026-10-29')"):
        if (r["usd"] or 0) < MIN_USD:
            continue
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            d = {}
        if float(d.get("lik") or 0) < MIN_LIK:
            continue
        gec = r["gecikme_sn"]
        if gec is None and r["sts"] and r["alinan_ts"]:
            gec = r["alinan_ts"] - r["sts"]
        e = dict(r=max(-1.0, min(10.0, r["sonuc"])), t=r["acilis_ts"], tok=r["varlik"], kay=r["kaynak"], gec=gec,
                 puan=(d.get("oz") or {}).get("puan"), gd=(d.get("oz") or {}).get("gd"))
        (G if r["kol"] != "kopya" else A).append(e)
    kirilim("A) LAB gerçek teklif kolu ('kopya'), kural büyüklüğü ve likiditesi", A)
    kirilim("A2) LAB geç akış kolu ('kopya:akisgec:gec')", G)
    # ---- B) ana masa
    B = []
    for r in c.execute(
            "SELECT p.sonuc_pct, p.acilis_ts, p.varlik, p.gecikme_sn, p.durum_json, p.defter, s.usd, s.kaynak FROM pozisyon p"
            " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter IN ('ana','ana_arsiv') AND p.durum='kapali'"
            " AND p.gercek=0 AND COALESCE(p.trader_id,0)!=0 AND COALESCE(p.cikis_neden,'') NOT IN ('elle','sifirlama')"
            " AND p.sonuc_pct IS NOT NULL AND p.acilis_ts>=strftime('%s','2026-10-30')"):
        if (r["usd"] or 0) < MIN_USD:
            continue
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            d = {}
        B.append(dict(r=max(-1.0, min(10.0, r["sonuc_pct"])), t=r["acilis_ts"], tok=r["varlik"], kay=r["kaynak"],
                      gec=r["gecikme_sn"], puan=(d.get("oz") or {}).get("puan")))
    kirilim("B) ANA MASA (ana + ana_arsiv), ≥3000 $ alımlar", B)
    n_p = sum(1 for e in A if e["puan"] is not None)
    print(f"\nnot: lab A'da puanı kayıtlı gölge {n_p}/{len(A)} (puan 10 Kas'tan beri kaydediliyor; öncesi geri doldurma: "
          f"{sum(1 for e in A if e.get('gd'))}). 'puan yok' = o an trader'ın puanı yoktu YA DA kayıt öncesi dönem.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
