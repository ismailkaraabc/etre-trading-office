"""Stop seviyesi ölçümü (15 Kas 2026, salt okunur): spot stop −%30 yerine −%20 / −%25 / −%40 olsa ne olurdu?

A) Lab kolları stop20 / stop25 / ana (stop30) / stop40: AYNI gölgede aynı girişle yalnız stop farklı -> eşli fark (kol − ana).
   Kural büyüklüğü (alım ≥3000 $, likidite ≥30k) ve masanın girdiği küme (puan ≥45 ya da puansız, 12 sa trend artı ya da bilinmiyor).
   Kollar okunan fiyatla girer (mutlak düzey iyimser olabilir); eşli fark girişten bağımsızdır.
B) Ana masa (ana + ana_arsiv): işlemin gördüğü en düşük katsayıya (dip) göre sonuç — "şu kadar düşen sonradan toparladı mı?"
Kullanım: python araclar/olcum_stop.py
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
KOLLAR = ("stop20", "stop25", "ana", "stop40")


def ga(deg, tok):
    k = defaultdict(list)
    for x, t in zip(deg, tok):
        k[t].append(x)
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(9)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def satir(ad, deg, tok, ts, orta):
    if not deg:
        print(f"  {ad:34s} n   0")
        return
    n = len(deg)
    g = ga(deg, tok)
    x1 = [x for x, t in zip(deg, ts) if t < orta]
    x2 = [x for x, t in zip(deg, ts) if t >= orta]
    h3 = sorted(deg)[:-3] if n > 6 else None
    print(f"  {ad:34s} n{n:4d} ort {sum(deg) / n * 100:+6.2f}" + (f" GA [{g[0] * 100:+5.1f},{g[1] * 100:+5.1f}]" if g else " GA [    yok    ]")
          + f" med {st.median(deg) * 100:+6.1f} artı%{sum(x > 0 for x in deg) / n * 100:3.0f}"
          + f" | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+5.1f}/{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+5.1f}"
          + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else ""))


def bolum(baslik, G):
    if not G:
        print(f"\n== {baslik}: veri yok")
        return
    T = sorted(g["t"] for g in G)
    orta = T[len(T) // 2]
    tok, ts = [g["tok"] for g in G], [g["t"] for g in G]
    print(f"\n== {baslik} · n{len(G)} gölge, {len(set(tok))} token · {time.strftime('%m-%d', time.localtime(T[0]))} – "
          f"{time.strftime('%m-%d', time.localtime(T[-1]))}")
    print(" - kol sonucu (%; okunan fiyatla giriş)")
    for k in KOLLAR:
        satir(k + (" (bugünkü kural)" if k == "ana" else ""), [g[k] for g in G], tok, ts, orta)
    print(" - EŞLİ FARK: kol − ana (puan; artı = o stop daha iyi)")
    for k in ("stop20", "stop25", "stop40"):
        satir(f"{k} − ana", [g[k] - g["ana"] for g in G], tok, ts, orta)
    print(" - farkın nereden geldiği (stop20 ile ana ayrıştığı gölgeler)")
    ayri = [g for g in G if abs(g["stop20"] - g["ana"]) > 0.005]
    iyi = [g for g in ayri if g["stop20"] > g["ana"]]
    kotu = [g for g in ayri if g["stop20"] < g["ana"]]
    print(f"     ayrışan {len(ayri)} / {len(G)} · stop20 daha iyi {len(iyi)} (ort kazanç {sum(g['stop20'] - g['ana'] for g in iyi) / max(1, len(iyi)) * 100:+.1f} puan)"
          f" · stop20 daha kötü {len(kotu)} (ort kayıp {sum(g['stop20'] - g['ana'] for g in kotu) / max(1, len(kotu)) * 100:+.1f} puan)")
    if kotu:
        en = sorted(kotu, key=lambda g: g["stop20"] - g["ana"])[:3]
        print("     stop20'nin en çok kaçırdığı:", [(f"{(g['stop20'] - g['ana']) * 100:+.0f} puan", f"ana {g['ana'] * 100:+.0f}%") for g in en])


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    P = defaultdict(dict)
    yer = ",".join("?" * len(KOLLAR))
    for r in c.execute(f"SELECT l.pozisyon_id pid, l.kol, l.sonuc, l.acilis_ts t, p.varlik, p.durum_json, s.usd FROM lab_sonuc l"
                       f" JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot'"
                       f" AND l.kol IN ({yer}) AND l.kaynak='v2' AND l.acilis_ts>=strftime('%s','2026-10-29')", KOLLAR):
        if (r["usd"] or 0) < 3000:
            continue
        v = P[r["pid"]]
        if "t" not in v:
            try:
                d = json.loads(r["durum_json"] or "{}")
            except ValueError:
                d = {}
            v.update(t=r["t"], tok=r["varlik"], lik=float(d.get("lik") or 0), puan=(d.get("oz") or {}).get("puan"), m=(d.get("oz") or {}).get("m"))
        v[r["kol"]] = max(-1.0, min(10.0, r["sonuc"]))
    G = [v for v in P.values() if all(k in v for k in KOLLAR) and v["lik"] >= 30000]
    bolum("A) LAB, kural büyüklüğü (bütün trader'lar)", G)
    bolum("A2) LAB, masanın girdiği küme", [v for v in G if (v["puan"] is None or v["puan"] >= 45) and (v["m"] is None or v["m"] > 0)])

    print("\n== B) ANA MASA (ana + ana_arsiv, 30 Eki+, ≥3000 $ alımlar): görülen en düşük katsayıya göre sonuç")
    rows = c.execute("SELECT p.dip, p.sonuc_pct, p.cikis_neden, p.zirve FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                     " WHERE p.taraf='spot' AND p.defter IN ('ana','ana_arsiv') AND p.durum='kapali' AND p.gercek=0"
                     " AND COALESCE(p.trader_id,0)!=0 AND COALESCE(p.cikis_neden,'') NOT IN ('elle','sifirlama') AND p.sonuc_pct IS NOT NULL"
                     " AND p.dip IS NOT NULL AND p.acilis_ts>=strftime('%s','2026-10-30') AND COALESCE(s.usd,0)>=3000").fetchall()
    print(f"  işlem {len(rows)}")
    for lo, hi in ((0.0, 0.70), (0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)):
        xs = [r["sonuc_pct"] for r in rows if lo <= r["dip"] < hi]
        if not xs:
            print(f"  dip x{lo:.2f}–{hi:.2f}   n  0")
            continue
        print(f"  dip x{lo:.2f}–{hi:.2f}   n{len(xs):3d} ort {sum(xs) / len(xs) * 100:+6.1f}% med {st.median(xs) * 100:+6.1f}% kârla kapanan {sum(x > 0 for x in xs)}"
              f" en iyi {max(xs) * 100:+.0f}%")
    for esik in (0.80, 0.85):
        alt = [r for r in rows if r["dip"] < esik]
        topar = [r for r in alt if r["sonuc_pct"] > -(1 - esik)]
        print(f"  x{esik:.2f} altını gören {len(alt)} işlem: o seviyeden DAHA İYİ kapanan {len(topar)}, daha kötü kapanan {len(alt) - len(topar)};"
              f" x{esik:.2f}'te çıkılsaydı toplam fark {sum(-(1 - esik) - r['sonuc_pct'] for r in alt) * 100:+.0f} puan"
              f" ({sum(-(1 - esik) - r['sonuc_pct'] for r in alt) / max(1, len(rows)) * 100:+.2f} puan / işlem)")
    print("\nnot: B'de 'x0,80'de çıkılsaydı' hesabı kaymasız ve çıkış anındaki satış maliyeti olmadan yapılır (iyimser); A'daki lab kolları"
          " stop anındaki okunan fiyattan çıkar. Karar için A'daki eşli farka bakın.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
