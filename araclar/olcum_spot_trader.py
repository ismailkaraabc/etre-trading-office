"""2 Ara (kullanıcı: "spotta trader kümelerine baktığımızda kârda olan trader var mı, trader takibini değerlendirelim").
Spot gerçek teklifli gölge ('kopya' kolu) üzerinde:
1) kârda olan trader'lar (n ≥ min_n): sayı, ortalama, en iyi 3 token hariç; şansla beklenen ile karşılaştırma (karıştırma testi)
2) KALICILIK: ilk dönemde kârda olan trader'lar ikinci dönemde de kârda mı? (dönem sınırı tarih; her iki dönemde n ≥ min_n)
3) kümeler: trader kaynağı, puan bandı, işlem sıklığı. Kullanım: araclar/olcum_spot_trader.py <spot_golge_kopya_tum.csv> [min_n]"""
from __future__ import annotations

import csv
import random
import statistics as st
import sys
from collections import defaultdict


def yukle(yol):
    R = []
    for r in csv.DictReader(open(yol, encoding="utf-8")):
        try:
            r["y"] = max(-1.0, min(5.0, float(r["kopya"])))
        except (TypeError, ValueError):
            continue
        R.append(r)
    R.sort(key=lambda r: r["acilis"])
    return R


def tok_haric(L):
    tk = defaultdict(float)
    for r in L:
        tk[r["token"]] += r["y"]
    en = sorted(tk, key=lambda k: tk[k], reverse=True)[:3]
    h = [r["y"] for r in L if r["token"] not in en]
    return st.mean(h) if h else 0.0


def ozet(L, et=""):
    if len(L) < 10:
        return f"{et} n{len(L)}"
    s = [r["y"] for r in L]
    h = len(s) // 2
    return (f"{et} n{len(s):5} / {len({r['trader'] for r in L}):4} trader / {len({r['token'] for r in L}):5} tok · ort {st.mean(s):+.1%} · "
            f"yarılar {st.mean(s[:h]):+.1%} / {st.mean(s[h:]):+.1%} · 3 tok hariç {tok_haric(L):+.1%}")


def main(yol, min_n=10):
    R = yukle(yol)
    print(ozet(R, "HEPSİ"))
    g = defaultdict(list)
    for r in R:
        g[r["trader"]].append(r)
    T = {k: L for k, L in g.items() if len(L) >= min_n}
    art = {k: L for k, L in T.items() if st.mean(r["y"] for r in L) > 0}
    art_h = {k: L for k, L in art.items() if tok_haric(L) > 0}
    print(f"\n1) n ≥ {min_n}: {len(T)} trader · ortalaması artı {len(art)} · en iyi 3 token hariç de artı {len(art_h)}")
    # şans: sonuçları trader'lar arasında karıştır (aynı n dağılımı)
    tum = [r["y"] for L in T.values() for r in L]
    rnd = random.Random(7)
    sim = []
    for _ in range(200):
        rnd.shuffle(tum)
        i, c = 0, 0
        for L in T.values():
            if st.mean(tum[i:i + len(L)]) > 0:
                c += 1
            i += len(L)
        sim.append(c)
    print(f"   şansla (sonuçlar trader'lar arasında karıştırılınca) ortalaması artı trader: ort {st.mean(sim):.1f}, %95 üst {sorted(sim)[189]}")
    for k, L in sorted(art_h.items(), key=lambda x: -st.mean(r["y"] for r in x[1]))[:12]:
        print(f"   {k:12} {L[0]['trader_kaynak']:14} {L[-1]['trader_durum']:10}", ozet(sorted(L, key=lambda r: r["acilis"])))

    # 2) kalıcılık
    orta = R[len(R) // 2]["acilis"]
    print(f"\n2) KALICILIK: dönem 1 < {orta} ≤ dönem 2")
    a = defaultdict(list)
    b = defaultdict(list)
    for r in R:
        (a if r["acilis"] < orta else b)[r["trader"]].append(r)
    ortak = [k for k in a if len(a[k]) >= min_n and len(b.get(k, [])) >= min_n]
    if ortak:
        d1 = {k: st.mean(r["y"] for r in a[k]) for k in ortak}
        sira = sorted(ortak, key=lambda k: -d1[k])
        n3 = max(1, len(sira) // 3)
        for et, K in (("dönem 1'de en iyi üçte bir", sira[:n3]), ("orta", sira[n3:-n3]), ("en kötü üçte bir", sira[-n3:]),
                      ("dönem 1'de ARTI olanlar", [k for k in ortak if d1[k] > 0]), ("dönem 1'de eksi olanlar", [k for k in ortak if d1[k] <= 0])):
            L2 = [r for k in K for r in b[k]]
            print(f"   {et:28} ({len(K):3} trader) -> dönem 2:", ozet(L2))
        x = [d1[k] for k in ortak]
        y = [st.mean(r["y"] for r in b[k]) for k in ortak]
        mx, my = st.mean(x), st.mean(y)
        kov = sum((p - mx) * (q - my) for p, q in zip(x, y))
        kor = kov / ((sum((p - mx) ** 2 for p in x) * sum((q - my) ** 2 for q in y)) ** 0.5 or 1)
        print(f"   dönem 1 ↔ dönem 2 trader ortalaması korelasyonu: {kor:+.2f} ({len(ortak)} trader)")

    # 3) kümeler
    print("\n3) KÜMELER")
    for et, fn in (("trader kaynağı", lambda r: r["trader_kaynak"]),
                   ("puan bandı", lambda r: "yok" if not r.get("puan") else f"{int(float(r['puan']) // 10 * 10)}-{int(float(r['puan']) // 10 * 10) + 9}"),
                   ("sinyal kaynağı", lambda r: r["sinyal_kaynak"])):
        k = defaultdict(list)
        for r in R:
            k[fn(r)].append(r)
        print(f"   -- {et}")
        for ad, L in sorted(k.items(), key=lambda x: -len(x[1]))[:10]:
            print(f"      {ad:16}", ozet(L))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10)
