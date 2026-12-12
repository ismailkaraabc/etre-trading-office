"""Likidite eşiği ölçümü (15 Kas 2026, salt okunur): spot kuralında likidite alt sınırı 30 bin $ yerine daha yüksek olsa ne olurdu?

A) Lab gerçek teklif kolu ('kopya'), alım ≥3000 $: likidite bandına ve "eşik ≥ X" kümelerine göre sonuç; ayrıca yalnız masanın
   bugün girdiği küme (sinyal anı puanı ≥45 ya da puansız).
B) Ana masa (ana + ana_arsiv, 30 Eki'den beri, ≥3000 $): işlemin kendi sonucu, likidite lab ikizinden (yoksa token tablosundan).
Her satır: n, ortalama, %95 aralık (token kümeli bootstrap), medyan, kazanma, iki zaman yarısı, en iyi 3 hariç, token sayısı.
Kullanım: python araclar/olcum_likidite.py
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
MIN_USD = 3000.0
BANT = ((0, 30e3), (30e3, 50e3), (50e3, 100e3), (100e3, 250e3), (250e3, 1e6), (1e6, 1e18))
ESIK = (30e3, 50e3, 75e3, 100e3, 150e3, 250e3, 500e3)


def ga(E):
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(3)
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
        print(f"  {ad:30s} n   0")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    g = ga(E)
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:30s} n{n:4d} ort {sum(xs) / n * 100:+6.2f}%" + (f" GA [{g[0] * 100:+6.1f},{g[1] * 100:+6.1f}]" if g else " GA [     yok     ]")
          + f" med {st.median(xs) * 100:+6.1f}% w%{sum(x > 0 for x in xs) / n * 100:3.0f}"
          + f" | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+6.1f}/{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+6.1f}"
          + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else "") + f" | token {len({e['tok'] for e in E})}")


def kb(x):
    return f"{x / 1e3:.0f}k" if x < 1e6 else (f"{x / 1e6:.0f}M" if x < 1e17 else "+")


def tablo(baslik, E):
    if not E:
        print(f"\n== {baslik}: veri yok")
        return
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    print(f"\n== {baslik} · {time.strftime('%m-%d', time.localtime(T[0]))} – {time.strftime('%m-%d', time.localtime(T[-1]))}")
    print(" - likidite bandı")
    for lo, hi in BANT:
        satir(f"{kb(lo)} – {kb(hi)}", [e for e in E if lo <= e["lik"] < hi], orta)
    print(" - eşik: likidite ≥ X (bugünkü kural 30k)")
    for x in ESIK:
        satir(f"≥ {kb(x)}", [e for e in E if e["lik"] >= x], orta)
    print(" - eşik 30k -> 100k olursa ELENEN (30k–100k)")
    satir("elenen", [e for e in E if 30e3 <= e["lik"] < 100e3], orta)
    gun = max(1.0, (T[-1] - T[0]) / 86400)
    for x in (30e3, 100e3):
        n = sum(1 for e in E if e["lik"] >= x)
        print(f"     ≥ {kb(x)}: günde {n / gun:.1f} gölge/işlem, {len({e['tok'] for e in E if e['lik'] >= x}) / gun:.1f} token")


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    A = []
    for r in c.execute("SELECT l.sonuc, l.acilis_ts t, p.varlik, p.durum_json, s.usd FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                       " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol='kopya' AND l.acilis_ts>=strftime('%s','2026-10-29')"):
        if (r["usd"] or 0) < MIN_USD:
            continue
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            continue
        if not d.get("lik"):
            continue
        A.append(dict(r=max(-1.0, min(10.0, r["sonuc"])), t=r["t"], tok=r["varlik"], lik=float(d["lik"]), puan=(d.get("oz") or {}).get("puan"),
                      m=(d.get("oz") or {}).get("m")))
    tablo("A) LAB gerçek teklif kolu, alım ≥3000 $ (bütün trader'lar)", A)
    M = [e for e in A if (e["puan"] is None or e["puan"] >= 45) and (e["m"] is None or e["m"] > 0)]
    tablo("A2) aynısı, yalnız masanın girdiği küme (puan ≥45 ya da puansız; 12 sa trend artı ya da bilinmiyor)", M)
    # ---- ana masa
    B = []
    for r in c.execute("SELECT p.id, p.sonuc_pct, p.acilis_ts t, p.varlik, p.trader_id FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                       " WHERE p.taraf='spot' AND p.defter IN ('ana','ana_arsiv') AND p.durum='kapali' AND p.gercek=0"
                       " AND COALESCE(p.trader_id,0)!=0 AND COALESCE(p.cikis_neden,'') NOT IN ('elle','sifirlama') AND p.sonuc_pct IS NOT NULL"
                       " AND p.acilis_ts>=strftime('%s','2026-10-30') AND COALESCE(s.usd,0)>=?", (MIN_USD,)):
        g = c.execute("SELECT durum_json FROM pozisyon WHERE defter='lab' AND taraf='spot' AND varlik=? AND ABS(acilis_ts-?)<180"
                      " ORDER BY ABS(acilis_ts-?) LIMIT 1", (r["varlik"], r["t"], r["t"])).fetchone()
        lik = None
        if g:
            try:
                lik = json.loads(g[0] or "{}").get("lik")
            except ValueError:
                lik = None
        if not lik:
            continue
        B.append(dict(r=max(-1.0, min(10.0, r["sonuc_pct"])), t=r["t"], tok=r["varlik"], lik=float(lik)))
    tablo("B) ANA MASA (ana + ana_arsiv), ≥3000 $ alımlar, likidite lab ikizinden", B)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
