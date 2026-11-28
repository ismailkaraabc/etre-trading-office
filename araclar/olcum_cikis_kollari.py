"""Spot çıkış kuralları: lab kolları ↔ ana kol, AYNI gölgelerde eşli. Salt okunur. 21 Kas (kullanıcı: "daha kârlı satış yöntemi var mı").
Kollar okunan fiyatla yürür ama giriş farkı (gerçek teklif) iki kolda aynıdır -> eşli fark çıkış kuralının etkisidir.
Kümeler: (a) kural büyüklüğü (≥3000 $, lik ≥30 bin), (b) bunun yürürlükteki süzgeçlerden geçen kısmı.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_cikis_kollari.py [--gun 30]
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=30)
    a = ap.parse_args()
    bas = time.time() - a.gun * 86400
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    poz = {}
    for r in c.execute("SELECT p.id, p.varlik, p.acilis_ts, p.durum_json, s.usd FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                       " WHERE p.taraf='spot' AND p.defter='lab' AND p.acilis_ts>=?", (bas,)):
        dj = json.loads(r["durum_json"] or "{}")
        lik = float(dj.get("lik") or 0)
        if (r["usd"] or 0) < 3000 or lik < 30000 or dj.get("kontrol"):
            continue
        oz = dj.get("oz") or {}
        p_, m, y = oz.get("puan"), oz.get("m"), oz.get("yas")
        poz[r["id"]] = {"tok": r["varlik"], "t": r["acilis_ts"],
                        "suz": (p_ is None or p_ >= 45) and (m is None or m > 0) and lik <= 1e6 and (y is None or y >= 168)}
    K: dict = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc FROM lab_sonuc WHERE taraf='spot' AND sonuc IS NOT NULL AND kaynak='v2'"
                       " AND acilis_ts>=? AND kol NOT LIKE '%:%'", (bas,)):
        if r[0] in poz:
            K.setdefault(r[0], {})[r[1]] = KIR(r[2])
    c.close()
    kollar = sorted({k for v in K.values() for k in v} - {"ana", "kopya", "dip3", "dipq"})
    for baslik, f in (("kural büyüklüğü, tümü", lambda p: True), ("YÜRÜRLÜKTEKİ süzgeçlerden geçen", lambda p: p["suz"])):
        print(f"\n== {baslik} · kol − ana (eşli, aynı gölge) · okunan fiyat yolu")
        print(f"  {'kol':10s} {'n':>5s} {'tok':>4s} {'ana ort':>8s} {'kol ort':>8s} {'fark':>7s} {'H1':>7s} {'H2':>7s} {'en iyi hariç':>12s}   GA(fark)")
        for kol in kollar:
            E = sorted([(v[kol], v["ana"], poz[pid]["t"], poz[pid]["tok"]) for pid, v in K.items()
                        if kol in v and "ana" in v and f(poz[pid])], key=lambda x: x[2])
            if len(E) < 30:
                continue
            y = len(E) // 2
            fark = [x[0] - x[1] for x in E]
            g: dict = {}
            for x, d in zip(E, fark):
                g.setdefault(x[3], []).append(d)
            ks = list(g)
            bs = sorted(st.fmean([q for k in random.choices(ks, k=len(ks)) for q in g[k]]) for _ in range(1000))
            kol_s, ana_s = [x[0] for x in E], [x[1] for x in E]
            ehk = st.fmean(sorted(kol_s)[:-1]) - st.fmean(sorted(ana_s)[:-1])
            print(f"  {kol:10s} {len(E):5d} {len(ks):4d} {st.fmean(ana_s) * 100:+7.2f}% {st.fmean(kol_s) * 100:+7.2f}% "
                  f"{st.fmean(fark) * 100:+6.2f} {st.fmean(fark[:y]) * 100:+6.2f} {st.fmean(fark[y:]) * 100:+6.2f} {ehk * 100:+11.2f}"
                  f"   [{bs[25] * 100:+.2f}, {bs[975] * 100:+.2f}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
