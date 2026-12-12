"""Oda (bizim sistem) + işlem puanı birleşimi — 29 Eki. Ön kayıt: araclar/meta_etiket_v2_onkayit.json.
Model, veri ve walk-forward meta_etiket_test.py ile birebir aynı; yalnız fiyatsız açılmış gölgeler hariç.
Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/meta_etiket_birlesik.py
"""
from __future__ import annotations

import bisect
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import meta_etiket_test as M  # noqa: E402

ODA = ("oda", "deneme")


def durum_zaman_cizelgesi():
    c = sqlite3.connect(f"file:{M.DB}?mode=ro", uri=True)
    z = defaultdict(list)
    for tid, ts, yeni in c.execute("SELECT trader_id, ts, yeni FROM trader_log ORDER BY ts"):
        z[tid].append((ts, yeni))
    return z


def durum_an(z, tid, ts):
    h = z.get(tid) or []
    k = bisect.bisect_right(h, (ts, "￿"))
    return h[k - 1][1] if k else None


def walk_forward(R, X):
    gun0 = datetime.fromtimestamp(R[0]["ats"]).replace(hour=0, minute=0, second=0, microsecond=0)
    tahmin = np.full(len(R), np.nan)
    esikler = np.full(len(R), np.nan)
    esik50 = np.full(len(R), np.nan)
    D = gun0 + timedelta(days=2)
    while D.timestamp() <= R[-1]["ats"]:
        a, b = D.timestamp(), (D + timedelta(days=1)).timestamp()
        egit = [i for i, r in enumerate(R) if r["cts"] < a]
        tst = [i for i, r in enumerate(R) if a <= r["ats"] < b]
        if len(egit) >= 2000 and tst:
            sinir = M.kova_kur(X, egit)
            A = M.kodla(X, egit, sinir)
            f = M.ridge(A, np.array([R[i]["y"] for i in egit]))
            fe = f(A)
            p = f(M.kodla(X, tst, sinir))
            for k, i in enumerate(tst):
                tahmin[i], esikler[i], esik50[i] = p[k], np.quantile(fe, 0.8), np.quantile(fe, 0.5)
        D += timedelta(days=1)
    return tahmin, esikler, esik50


def ozet(ad, rows, mask):
    y = np.array([r["y"] for r in rows])[mask]
    ana = np.array([r["ana"] for r in rows])[mask]
    if not len(y):
        print(f"  {ad:34s} n 0")
        return
    print(f"  {ad:34s} n {len(y):6d}  ort {y.mean():+.4f}  medyan {np.median(y):+.4f}  kazanma {np.mean(y > 0):.2f}  "
          f"ana kol {np.nanmean(ana):+.4f}  trader {len({r['tid'] for r, m in zip(rows, mask) if m})}")


def main():
    golge, alim, olusma = M.yukle()
    oz = M.sinyal_ozellikleri(alim)
    R = [r for r in M.satirlar(golge, oz, olusma) if r["taze"]]
    R.sort(key=lambda r: r["ats"])
    z = durum_zaman_cizelgesi()
    for r in R:
        r["durum"] = durum_an(z, r["tid"], r["ats"])
    X = [r["x"] for r in R]
    tahmin, esik, esik50 = walk_forward(R, X)
    test = ~np.isnan(tahmin)
    T = [r for r, t in zip(R, test) if t]
    p, e, e50 = tahmin[test], esik[test], esik50[test]
    oda = np.array([r["durum"] in ODA for r in T])
    sec = p > e
    C = oda & sec
    print(f"Taze gölge {len(R)}, test {len(T)}; oda/deneme durumunda {int(oda.sum())}")
    print("\nGruplar (zirve30, [-1,1] kırpık):")
    ozet("H havuz", T, np.ones(len(T), bool))
    ozet("A oda (bizim sistem)", T, oda)
    ozet("B model (tüm havuz, en iyi %20)", T, sec)
    ozet("C oda ∩ model  [ÖN KAYITLI]", T, C)
    ozet("bilgi: oda ∩ model eşik %50", T, oda & (p > e50))
    ozet("bilgi: oda ∩ model DIŞI", T, oda & ~sec)
    for d in ("oda", "deneme", "aday", "izleniyor"):
        ozet(f"bilgi: durum={d}", T, np.array([r["durum"] == d for r in T]))

    # B2: ort(C) − ort(A), trader kümeli bootstrap (A'nın içinden C seçilir)
    A_rows = [r for r, m in zip(T, oda) if m]
    c_in_a = C[oda]
    lo, hi = M.kumeli_fark(A_rows, c_in_a, np.random.default_rng(M.TOHUM), anahtar="tid")
    ya = np.array([r["y"] for r in A_rows])
    fark = ya[c_in_a].mean() - ya.mean() if c_in_a.any() else float("nan")
    # not: kumeli_fark ort(seçilen) − ort(hepsi) verir; burada hepsi = A
    gunler = defaultdict(lambda: [[], []])
    for r, a, cc in zip(T, oda, C):
        if a:
            g = datetime.fromtimestamp(r["ats"]).strftime("%m-%d")
            gunler[g][0].append(r["y"])
            if cc:
                gunler[g][1].append(r["y"])
    gecerli = {g: v for g, v in gunler.items() if len(v[0]) >= 10 and len(v[1]) >= 10}
    iyi = sum(np.mean(v[1]) > np.mean(v[0]) for v in gecerli.values())
    print("\nGün   A_n  A_ort    C_n  C_ort")
    for g, v in sorted(gunler.items()):
        print(f"{g}  {len(v[0]):4d}  {np.mean(v[0]):+.4f}  {len(v[1]):4d}  {np.mean(v[1]) if v[1] else float('nan'):+.4f}")
    nC = int(C.sum())
    mC = float(np.array([r["y"] for r in T])[C].mean()) if nC else float("nan")
    G = {"B1_n(C)>=100": nC >= 100, "B2_GA_alt>0": lo > 0, "B3_ort(C)>0": mC > 0,
         "B4_gun>=%60": bool(gecerli) and iyi >= 0.6 * len(gecerli)}
    print(f"\nC − A = {fark:+.4f}  trader kümeli GA95 [{lo:+.4f}, {hi:+.4f}]  gün {iyi}/{len(gecerli)}")
    for k, v in G.items():
        print(f"  {k}: {'GEÇTİ' if v else 'KALDI'}")

    # bilgi: oda üyeliği 14. özellik
    M.ADLAR.append("oda")
    M.KATEGORIK.add("oda")
    for r in R:
        r["x"] = r["x"] + [r["durum"] if r["durum"] in ODA else "dis"]
    X2 = [r["x"] for r in R]
    t2, e2, _ = walk_forward(R, X2)
    s2 = (t2 > e2)[test]
    ozet("bilgi: model+oda özelliği, en iyi %20", T, s2)
    ozet("bilgi: model+oda özelliği ∩ oda", T, s2 & oda)


if __name__ == "__main__":
    main()
