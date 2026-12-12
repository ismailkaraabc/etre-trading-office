"""2 Ara (kullanıcı: "spotta bir dönem çok güzel kâr ettik"): kârlı dönemler önceden fark edilebilir mi? PİYASA ISISI ölçümü.
Her spot gölgesinin ('kopyab' kolu = gerçek teklif) açılış anında, o ana kadar KAPANMIŞ gölgelerin son H saatlik ortalaması (ısı;
geleceği görmez). Isı dilimlerine göre o anda açılan gölgelerin sonucu: ortalama, iki yarı, en iyi 3 token hariç.
Kullanım: araclar/olcum_spot_isi.py [--gun 35] [--saat 24] [--kol kopyab] [--puan 0]"""
from __future__ import annotations

import argparse
import bisect
import sqlite3
import statistics as st
import time
from collections import defaultdict
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "veri" / "etre2.db"


def ozet(L, et):
    if len(L) < 20:
        return f"{et} n{len(L)}"
    L = sorted(L, key=lambda x: x[0])
    s = [x[1] for x in L]
    h = len(s) // 2
    tk = defaultdict(float)
    for x in L:
        tk[x[2]] += x[1]
    en = sorted(tk, key=lambda k: tk[k], reverse=True)[:3]
    har = [x[1] for x in L if x[2] not in en]
    gunler = len({time.strftime("%m-%d", time.localtime(x[0])) for x in L})
    return (f"{et} n{len(s):5} / {len(tk):5} tok / {gunler:2} gün · ort {st.mean(s):+.1%} · yarılar {st.mean(s[:h]):+.1%} / "
            f"{st.mean(s[h:]):+.1%} · 3 tok hariç {st.mean(har):+.1%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=35)
    ap.add_argument("--saat", type=float, default=24)
    ap.add_argument("--kol", default="kopyab")
    ap.add_argument("--puan", type=float, default=0)
    a = ap.parse_args()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    t0 = time.time() - a.gun * 86400
    rows = c.execute("SELECT l.acilis_ts, l.cikis_ts, l.sonuc, p.varlik, p.durum_json FROM lab_sonuc l JOIN pozisyon p ON p.id = l.pozisyon_id"
                     " WHERE l.taraf='spot' AND l.kol=? AND l.acilis_ts>=? AND l.cikis_ts IS NOT NULL ORDER BY l.acilis_ts",
                     (a.kol, t0)).fetchall()
    import json
    X = []
    for at, ct, s, v, dj in rows:
        if a.puan:
            p = (json.loads(dj or "{}").get("oz") or {}).get("puan")
            if p is None or float(p) < a.puan:
                continue
        X.append((at, ct, max(-1.0, min(5.0, float(s))), v))
    kap = sorted((ct, y) for _, ct, y, _ in X)
    kts = [k[0] for k in kap]
    on = [0.0]
    for _, y in kap:
        on.append(on[-1] + y)
    H = a.saat * 3600
    Z = []
    for at, ct, y, v in X:
        i, j = bisect.bisect_left(kts, at - H), bisect.bisect_left(kts, at)
        if j - i >= 30:
            Z.append((at, y, v, (on[j] - on[i]) / (j - i)))
    print(f"kol '{a.kol}' · {a.gun:g} gün · ısı penceresi {a.saat:g} sa · puan ≥ {a.puan:g} · n{len(Z)}")
    print(ozet([(z[0], z[1], z[2]) for z in Z], "HEPSİ        "))
    isi = sorted(z[3] for z in Z)
    for et, alt, ust in (("ısı < −%10", -9, -0.10), ("−%10..−%5", -0.10, -0.05), ("−%5..0", -0.05, 0.0),
                         ("0..+%5", 0.0, 0.05), ("ısı ≥ +%5", 0.05, 9)):
        print(ozet([(z[0], z[1], z[2]) for z in Z if alt <= z[3] < ust], f"{et:13}"))
    print(f"   (ısı dağılımı: %10 {isi[len(isi) // 10]:+.1%} · medyan {isi[len(isi) // 2]:+.1%} · %90 {isi[9 * len(isi) // 10]:+.1%})")


if __name__ == "__main__":
    main()
