"""Spot: X katta pozisyonun bir kısmını satmak (kısmi erken kâr) kârı artırır mı? Salt okunur. 21 Kas (kullanıcı: "1,3x'te kısmi satış").

1) Gerçek teklif kolu ('kopya'), kural büyüklüğü (≥3000 $, lik ≥30 bin): gölgenin zirvesi (durum_json.kollar.kopya.z) X'i geçtiyse
   pozisyonun f'si X'ten satılmış sayılır (satış maliyeti düşülerek), kalan (1−f) gölgenin gerçekleşen sonucunu alır. Yaklaşım: kalan
   kısım asıl kuralla aynı yolu izler (oransal satışlar için doğru; merdiven / ana para eşikleri kalan miktardan bağımsız).
2) Doğrulama: 'erken35' kolu (1,35x'te %30 sat; kural motoru tam yürüttü, okunan fiyat) ↔ aynı gölgelerdeki 'ana' kolu, eşli.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_kismi_kar.py [--gun 21] [--maliyet 0.01]
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KIR = lambda v: max(-1.0, min(10.0, v))  # noqa: E731


def ga(fark: list[float], tok: list[str]) -> tuple[float, float]:
    g: dict = {}
    for f, t in zip(fark, tok):
        g.setdefault(t, []).append(f)
    ks = list(g)
    bs = sorted(st.fmean([y for k in random.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(2000))
    return bs[50], bs[1950]


def rapor(baslik: str, R: list[dict], maliyet: float) -> None:
    R = sorted(R, key=lambda r: r["t"])
    if len(R) < 20:
        print(f"\n{baslik}: n={len(R)} (az)")
        return
    yari = len(R) // 2
    s0 = [r["s"] for r in R]
    print(f"\n== {baslik} · n={len(R)} · token={len({r['tok'] for r in R})} · asıl ort {st.fmean(s0) * 100:+.2f}% "
          f"(en iyi hariç {st.fmean(sorted(s0)[:-1]) * 100:+.2f}%; H1 {st.fmean(s0[:yari]) * 100:+.2f} / H2 {st.fmean(s0[yari:]) * 100:+.2f})")
    for X in (1.2, 1.3, 1.5):
        ulasan = sum(1 for r in R if r["z"] >= X)
        print(f"  zirvesi ≥ {X:g}x olan: {ulasan} (%{ulasan / len(R) * 100:.0f}) · bunların asıl ort "
              f"{st.fmean(r['s'] for r in R if r['z'] >= X) * 100 if ulasan else 0:+.2f}%")
        for f in (0.2, 0.3, 0.5, 1.0):
            yeni = [(f * (X * (1 - maliyet) - 1) + (1 - f) * r["s"]) if r["z"] >= X else r["s"] for r in R]
            fark = [a - b for a, b in zip(yeni, s0)]
            lo, hi = ga(fark, [r["tok"] for r in R])
            print(f"    {X:g}x'te %{f * 100:3.0f} sat: ort {st.fmean(yeni) * 100:+.2f}% · fark {st.fmean(fark) * 100:+.2f} puan "
                  f"(H1 {st.fmean(fark[:yari]) * 100:+.2f} / H2 {st.fmean(fark[yari:]) * 100:+.2f}; en iyi hariç "
                  f"{(st.fmean(sorted(yeni)[:-1]) - st.fmean(sorted(s0)[:-1])) * 100:+.2f}) GA[{lo * 100:+.2f}, {hi * 100:+.2f}]")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=21)
    ap.add_argument("--maliyet", type=float, default=0.01, help="kısmi satışın maliyeti (kayma + ücret), oran")
    a = ap.parse_args()
    bas = time.time() - a.gun * 86400
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    R, F = [], []
    for r in c.execute("SELECT l.sonuc, l.acilis_ts, p.varlik, p.durum_json, s.usd FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                       " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol='kopya' AND l.sonuc IS NOT NULL"
                       " AND l.kaynak='v2' AND l.acilis_ts>=?", (bas,)):
        dj = json.loads(r["durum_json"] or "{}")
        lik = float(dj.get("lik") or 0)
        if (r["usd"] or 0) < 3000 or lik < 30000 or dj.get("kontrol"):
            continue
        z = float(((dj.get("kollar") or {}).get("kopya") or {}).get("z") or 1.0)
        oz = dj.get("oz") or {}
        x = {"s": KIR(r["sonuc"]), "z": min(z, 50.0), "t": r["acilis_ts"], "tok": r["varlik"]}
        R.append(x)
        p, m, y = oz.get("puan"), oz.get("m"), oz.get("yas")
        if (p is None or p >= 45) and (m is None or m > 0) and lik <= 1e6 and (y is None or y >= 168):
            F.append(x)
    rapor("Gerçek teklif kolu · kural büyüklüğü, tümü", R, a.maliyet)
    rapor("Gerçek teklif kolu · YÜRÜRLÜKTEKİ süzgeçlerden geçen", F, a.maliyet)

    # doğrulama: erken35 ↔ ana (aynı gölge), okunan fiyat, tam kural motoru
    E = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc, acilis_ts FROM lab_sonuc WHERE taraf='spot' AND kol IN ('ana','erken35')"
                       " AND sonuc IS NOT NULL AND kaynak='v2' AND acilis_ts>=?", (time.time() - 30 * 86400,)):
        E.setdefault(r[0], {})[r[1]] = (KIR(r[2]), r[3])
    es = sorted([(v["erken35"][0] - v["ana"][0], v["ana"][1]) for v in E.values() if "ana" in v and "erken35" in v], key=lambda x: x[1])
    if es:
        y = len(es) // 2
        print(f"\n== Doğrulama: erken35 (1,35x'te %30, tam kural motoru) − ana · eşli n={len(es)} · fark ort {st.fmean(x[0] for x in es) * 100:+.3f} puan"
              f" (H1 {st.fmean(x[0] for x in es[:y]) * 100:+.3f} / H2 {st.fmean(x[0] for x in es[y:]) * 100:+.3f}) · "
              f"tetiklenen {sum(1 for x in es if abs(x[0]) > 1e-9)}")
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
