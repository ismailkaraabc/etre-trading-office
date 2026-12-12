"""2 Ara (kullanıcı: "36.697 gölge kopyanın kâr eden işlemleri neye göre kâr ediyor? hepsine tek bakarsan eksi çıkar"):
KAZANANLARIN ORTAK ÖZELLİĞİ var mı, ve önceden seçilebiliyor mu?

1) Profil: her özellik için kazanan (kopya > 0) ile kaybedenin medyanı; özellik ondalıklarında kazanma oranı ve ortalama.
2) Önceden seçilebilir mi (gerçek test): ilk %60 zaman ÖĞRENME, son %40 TEST.
   a) Toplamsal ondalık modeli: her özelliğin ondalık ortalaması öğrenmeden; sinyalin puanı = katkıların toplamı.
      Testte puana göre en iyi %20 / %10 / %5 / %2 dilimin ortalaması, en iyi 3 token hariç, iki yarı, token sayısı.
   b) İki özellikli hücreler: öğrenmede en iyi 20 hücre (n ≥ 40) -> testte aynı hücrelerin sonucu.
Hedef: 'kopya' (gerçek Jupiter teklifli giriş + çekirdek çıkış). Kullanım: araclar/olcum_kazanan_ortak.py <spot_golge_kopya_tum.csv>"""
from __future__ import annotations

import csv
import math
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime

SAYISAL = ("sinyal_usd", "gecikme_sn", "fark_trader", "lik", "puan", "m", "yas", "d1", "d5", "d6", "d24", "v1", "v24", "al5",
           "sat5", "mcap", "gd", "saat")
KATEGORI = ("fk", "sinyal_kaynak", "trader_kaynak", "pump")


def f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def yukle(yol):
    R = []
    with open(yol, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            y = f(r.get("kopya"))
            if y is None:
                continue
            r["y"] = max(-1.0, min(5.0, y))
            r["ts"] = datetime.strptime(r["acilis"], "%Y-%m-%d %H:%M")
            r["saat"] = r["ts"].hour
            r["pump"] = "pump" if (r.get("token") or "").endswith("pump") else "diger"
            R.append(r)
    R.sort(key=lambda r: r["ts"])
    return R


def ozet(L, et=""):
    if len(L) < 10:
        return f"{et} n{len(L)}"
    s = [r["y"] for r in L]
    h = len(s) // 2
    tok = defaultdict(list)
    for r in L:
        tok[r["token"]].append(r["y"])
    en = sorted(tok, key=lambda k: sum(tok[k]), reverse=True)[:3]
    harici = [r["y"] for r in L if r["token"] not in en]
    return (f"{et} n{len(s):5} / {len(tok):5} tok · ort {st.mean(s):+.1%} · kazanma {sum(1 for v in s if v > 0) / len(s):.0%} · "
            f"yarılar {st.mean(s[:h]):+.1%} / {st.mean(s[h:]):+.1%} · en iyi 3 token hariç {st.mean(harici) if harici else 0:+.1%}")


def kovalar(ogr, oz, n=10):
    v = sorted(f(r[oz]) for r in ogr if f(r.get(oz)) is not None)
    if len(v) < 100:
        return None
    return sorted({v[int(len(v) * k / n)] for k in range(1, n)})


def kova(x, sinir):
    if x is None:
        return "yok"
    i = 0
    while i < len(sinir) and x >= sinir[i]:
        i += 1
    return i


def main(yol):
    R = yukle(yol)
    print(ozet(R, "HEPSİ"))
    kaz = [r for r in R if r["y"] > 0]
    kay = [r for r in R if r["y"] <= 0]
    print(f"\n1) PROFİL: kazanan {len(kaz)} (%{100 * len(kaz) / len(R):.0f}), ort kazanç {st.mean(r['y'] for r in kaz):+.1%}; "
          f"kaybeden ort {st.mean(r['y'] for r in kay):+.1%}")
    print(f"   {'özellik':14} {'kazanan medyan':>15} {'kaybeden medyan':>16}")
    for oz in SAYISAL:
        a = [f(r.get(oz)) for r in kaz if f(r.get(oz)) is not None]
        b = [f(r.get(oz)) for r in kay if f(r.get(oz)) is not None]
        if len(a) > 50 and len(b) > 50:
            print(f"   {oz:14} {st.median(a):15.4g} {st.median(b):16.4g}")

    # 2) zaman bölmeli test
    k = int(len(R) * 0.6)
    ogr, test = R[:k], R[k:]
    print(f"\n2) ÖĞRENME {ogr[0]['ts']:%d.%m}–{ogr[-1]['ts']:%d.%m} (n{len(ogr)}) · TEST {test[0]['ts']:%d.%m}–{test[-1]['ts']:%d.%m} (n{len(test)})")
    g0 = st.mean(r["y"] for r in ogr)
    sin = {oz: kovalar(ogr, oz) for oz in SAYISAL}
    katki: dict[tuple, float] = {}
    for oz in SAYISAL + KATEGORI:
        d = defaultdict(list)
        for r in ogr:
            d[kova(f(r.get(oz)), sin[oz]) if oz in SAYISAL and sin[oz] else (r.get(oz) or "yok")].append(r["y"])
        for b, L in d.items():
            if len(L) >= 30:
                katki[(oz, b)] = (st.mean(L) - g0) * len(L) / (len(L) + 200)     # küçük kovaları sıfıra çek

    def puanla(r):
        top = 0.0
        for oz in SAYISAL + KATEGORI:
            b = kova(f(r.get(oz)), sin[oz]) if oz in SAYISAL and sin[oz] else (r.get(oz) or "yok")
            top += katki.get((oz, b), 0.0)
        return top
    for r in R:
        r["skor"] = puanla(r)
    print("   a) toplamsal model — puana göre dilimler:")
    for et, L in (("öğrenme", ogr), ("TEST", test)):
        s = sorted(L, key=lambda r: -r["skor"])
        for p in (0.2, 0.1, 0.05, 0.02):
            dil = sorted(s[: max(10, int(len(s) * p))], key=lambda r: r["ts"])
            print("     ", ozet(dil, f"{et:8} en iyi %{int(p * 100):2}"))
    # b) iki özellikli hücreler
    hucre = defaultdict(list)
    tum = SAYISAL + KATEGORI

    def bk(r, oz):
        return kova(f(r.get(oz)), sin[oz]) if oz in SAYISAL and sin[oz] else (r.get(oz) or "yok")
    for r in ogr:
        for i, a in enumerate(tum):
            for b in tum[i + 1:]:
                hucre[(a, bk(r, a), b, bk(r, b))].append(r["y"])
    iyi = sorted(((st.mean(L), h) for h, L in hucre.items() if len(L) >= 40), reverse=True)[:20]
    print(f"   b) öğrenmede en iyi 20 iki-özellik hücresi ({sum(1 for L in hucre.values() if len(L) >= 40)} hücre arasından) -> TEST:")
    secilen = set(h for _, h in iyi)
    ts_ = [r for r in test if any((a, bk(r, a), b, bk(r, b)) in secilen for (a, _, b, _) in secilen)]
    tl = defaultdict(list)
    for r in test:
        for h in secilen:
            a, ba, b, bb = h
            if bk(r, a) == ba and bk(r, b) == bb:
                tl[h].append(r)
    for m, h in iyi:
        L = sorted(tl[h], key=lambda r: r["ts"])
        print(f"      {h[0]}={h[1]} & {h[2]}={h[3]}: öğrenme {m:+.1%} -> test", ozet(L) if L else "n0")
    print("     ", ozet(sorted(ts_, key=lambda r: r["ts"]), "TEST birleşik"))


if __name__ == "__main__":
    main(sys.argv[1])
