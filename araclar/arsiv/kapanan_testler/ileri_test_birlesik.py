"""birlesik_v1 ileri test değerlendiricisi (ön kayıt: araclar/ileri_test_birlesik_v1.json; ölçütler oradan, değişmez).
Pencere başladıktan sonraki ilk çalışmada model eğitilir ve veri/ileri_birlesik_v1_model.json'a DONDURULUR; sonra yalnız okunur.
Pencere başlamadan çalıştırılırsa kuru deneme yapar (şimdiye kadarki veriyle eğitir, dosya yazmaz).
Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/ileri_test_birlesik.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import meta_etiket_birlesik as B  # noqa: E402
import meta_etiket_test as M  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
ONKAYIT = json.loads((KOK / "araclar" / "ileri_test_birlesik_v1.json").read_text(encoding="utf-8"))
BAS = datetime.fromisoformat(ONKAYIT["pencere"]["bas"]).timestamp()
BIT = datetime.fromisoformat(ONKAYIT["pencere"]["bit"]).timestamp()
MODEL = KOK / "veri" / "ileri_birlesik_v1_model.json"
TOHUM = 31


def egit(R, X, kesim):
    egit_i = [i for i, r in enumerate(R) if r["cts"] < kesim]
    sinir = M.kova_kur(X, egit_i)
    A = M.kodla(X, egit_i, sinir)
    y = np.array([R[i]["y"] for i in egit_i])
    m, mu = y.mean(), A.mean(0)
    Ac = A - mu
    b = np.linalg.solve(Ac.T @ Ac + M.ALFA * np.eye(A.shape[1]), Ac.T @ (y - m))
    esik = float(np.quantile((A - mu) @ b + m, 0.8))
    return {"kesim": kesim, "n_egitim": len(egit_i), "esik": esik, "m": float(m), "mu": mu.tolist(), "b": b.tolist(),
            "sinir": [s if ad in M.KATEGORIK else [float(x) for x in s] for ad, s in zip(M.ADLAR, sinir)],
            "ozellikler": list(M.ADLAR), "yazildi": time.strftime("%Y-%m-%d %H:%M:%S")}


def puanla(model, X, idx):
    sinir = [s if ad in M.KATEGORIK else np.array(s) for ad, s in zip(M.ADLAR, model["sinir"])]
    A = M.kodla(X, idx, sinir)
    return (A - np.array(model["mu"])) @ np.array(model["b"]) + model["m"]


def main():
    now = time.time()
    golge, alim, olusma = M.yukle()
    oz = M.sinyal_ozellikleri(alim)
    R = [r for r in M.satirlar(golge, oz, olusma) if r["taze"]]
    R.sort(key=lambda r: r["ats"])
    X = [r["x"] for r in R]
    kuru = now < BAS
    if MODEL.exists():
        model = json.loads(MODEL.read_text(encoding="utf-8"))
        assert model["ozellikler"] == M.ADLAR and abs(model["kesim"] - BAS) < 1, "model dosyası bu ön kayda ait değil"
    else:
        model = egit(R, X, min(now, BAS))
        if not kuru:
            MODEL.write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
    bas, bit = (model["kesim"] - 3 * 86400, model["kesim"]) if kuru else (BAS, BIT)
    print(f"birlesik_v1 · pencere {ONKAYIT['pencere']['bas']} – {ONKAYIT['pencere']['bit']} · "
          f"{'KURU DENEME (pencere başlamadı; son 3 gün, model ' + ('aynı veriyle' if kuru else '') + ' — ölçüt değil)' if kuru else 'model donmuş ' + model['yazildi']}"
          f" · eğitim n {model['n_egitim']} · eşik {model['esik']:+.4f}")

    idx = [i for i, r in enumerate(R) if bas <= r["ats"] < bit]
    if not idx:
        print("  pencerede kapanmış gölge yok")
        return
    p = puanla(model, X, idx)
    c = sqlite3.connect(f"file:{M.DB}?mode=ro", uri=True)
    pids = [R[i]["pid"] for i in idx]
    kopya = {}
    for k in range(0, len(pids), 900):
        parca = pids[k:k + 900]
        kopya.update(c.execute(f"SELECT pozisyon_id, sonuc FROM lab_sonuc WHERE kol='kopya' AND pozisyon_id IN "
                               f"({','.join('?' * len(parca))})", parca).fetchall())
    z = B.durum_zaman_cizelgesi()
    T = []
    for k, i in enumerate(idx):
        r = R[i]
        if np.isnan(r["ana"]):
            continue
        T.append(dict(tid=r["tid"], mint=r["mint"], ats=r["ats"], y=r["ana"], z30=r["y"], puan=p[k],
                      kopya=M.kirp(kopya[r["pid"]]) if r["pid"] in kopya else float("nan"),
                      oda=B.durum_an(z, r["tid"], r["ats"]) in B.ODA))
    y = np.array([t["y"] for t in T])
    oda = np.array([t["oda"] for t in T])
    sec = np.array([t["puan"] > model["esik"] for t in T])
    C = oda & sec

    def satir(ad, m):
        if not m.any():
            print(f"  {ad:30s} n     0")
            return
        z30 = np.array([t["z30"] for t in T])[m]
        kp = np.array([t["kopya"] for t in T])[m]
        print(f"  {ad:30s} n {m.sum():6d}  ort {y[m].mean() * 100:+6.2f}%  medyan {np.median(y[m]) * 100:+6.2f}%  "
              f"kazanma {np.mean(y[m] > 0) * 100:3.0f}%  trader {len({t['tid'] for t, x in zip(T, m) if x}):4d}  "
              f"| zirve30 {z30.mean() * 100:+6.2f}%  kopya kolu {np.nanmean(kp) * 100 if (~np.isnan(kp)).any() else float('nan'):+6.2f}% "
              f"(n{int((~np.isnan(kp)).sum())})")
    print("  sonuç: 'ana' kolu [-1,1] kırpık")
    satir("havuz", np.ones(len(T), bool))
    satir("model (tüm havuz)", sec)
    satir("A oda (bizim sistem)", oda)
    satir("C oda ∩ model", C)
    satir("oda ∩ model dışı", oda & ~sec)

    if not oda.any() or not C.any():
        print("  A ya da C boş: ölçütler hesaplanamıyor")
        return
    A_rows = [t for t, m in zip(T, oda) if m]
    lo, hi = M.kumeli_fark(A_rows, C[oda], np.random.default_rng(TOHUM), anahtar="tid")
    fark = y[C].mean() - y[oda].mean()
    gun = defaultdict(lambda: [[], []])
    for t, a, cc in zip(T, oda, C):
        if a:
            g = datetime.fromtimestamp(t["ats"]).strftime("%m-%d")
            gun[g][0].append(t["y"])
            if cc:
                gun[g][1].append(t["y"])
    gecerli = {g: v for g, v in gun.items() if len(v[0]) >= 10 and len(v[1]) >= 10}
    iyi = sum(np.mean(v[1]) > np.mean(v[0]) for v in gecerli.values())
    katki = defaultdict(float)
    for t, cc in zip(T, C):
        if cc:
            katki[t["tid"]] += t["y"]
    ilk3 = set(sorted(katki, key=katki.get, reverse=True)[:3])
    kalan = np.array([t["tid"] not in ilk3 for t in T])
    fark5 = (y[C & kalan].mean() - y[oda & kalan].mean()) if (C & kalan).any() else float("nan")
    print(f"\n  C − A {fark * 100:+.2f} puan · trader kümeli GA95 [{lo * 100:+.2f}, {hi * 100:+.2f}] · "
          f"gün {iyi}/{len(gecerli)} · en iyi 3 trader hariç {fark5 * 100:+.2f} puan")
    for g, v in sorted(gun.items()):
        print(f"    {g}  A n{len(v[0]):4d} {np.mean(v[0]) * 100:+6.2f}%   C n{len(v[1]):4d} "
              f"{np.mean(v[1]) * 100 if v[1] else float('nan'):+6.2f}%")
    olc = [("K1 n(C) >= 150", C.sum() >= 150), ("K2 C−A GA alt > 0", lo > 0), ("K3 ort(C) > 0", y[C].mean() > 0),
           ("K4 gün oranı >= %60", bool(gecerli) and iyi >= 0.6 * len(gecerli)), ("K5 en iyi 3 hariç fark > 0", fark5 > 0)]
    for ad, v in olc:
        print(f"    [{'✓' if v else ' '}] {ad}")
    if kuru or now < BIT:
        print("  KARAR YOK: " + ("kuru deneme" if kuru else "pencere sürüyor (erken karar yok — ölçüt kuralı)"))
    else:
        hepsi, k2k4 = all(v for _, v in olc), olc[1][1] and olc[3][1]
        print("  KARAR: " + ("GEÇTİ — kullanıcıya küçük boyutla canlı öneri" if hepsi else
                             "süzgeç odayı iyileştiriyor ama kâr yok — canlıya alınmaz" if k2k4 else "REDDEDİLDİ"))


if __name__ == "__main__":
    main()
