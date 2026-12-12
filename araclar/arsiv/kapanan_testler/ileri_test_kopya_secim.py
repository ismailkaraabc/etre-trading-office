"""kopya_secim_v1 ileri test değerlendiricisi (ölçüt: araclar/ileri_test_kopya_secim_v1.json, DONMUŞ).
Kullanım: python araclar/ileri_test_kopya_secim.py"""
import collections
import json
import math
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
OLC = json.loads((KOK / "araclar" / "ileri_test_kopya_secim_v1.json").read_text(encoding="utf-8"))
T0, T1 = (time.mktime(time.strptime(x, "%Y-%m-%d %H:%M")) for x in OLC["pencere"])
ADIM = OLC["adim_saat"] * 3600


def kirp(y):
    return max(-1.0, min(1.0, y))


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    ana = c.execute("SELECT trader_id, acilis_ts, cikis_ts, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='ana'"
                    " AND sonuc IS NOT NULL AND cikis_ts IS NOT NULL AND acilis_ts>=?", (T0 - 7 * 86400,)).fetchall()
    kop = c.execute("SELECT pozisyon_id, trader_id, acilis_ts, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='kopya'"
                    " AND sonuc IS NOT NULL AND cikis_ts IS NOT NULL AND acilis_ts>=? AND acilis_ts<?", (T0, T1)).fetchall()
    esli = dict(c.execute("SELECT pozisyon_id, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='ana' AND pozisyon_id IN"
                          " (SELECT pozisyon_id FROM lab_sonuc WHERE kol='kopya' AND acilis_ts>=?)", (T0,)).fetchall())
    by_t = collections.defaultdict(list)
    for t, a, cx, y in ana:
        by_t[t].append((cx, a, kirp(y)))
    print(f"{OLC['ad']} · pencere {OLC['pencere'][0]} – {OLC['pencere'][1]} · şimdi {time.strftime('%m-%d %H:%M')}")
    print(f"  kopya gölgesi (kapanmış) {len(kop)}")
    if esli:
        d = [kirp(y) - kirp(esli[p]) for p, _, _, y in kop if p in esli]
        if d:
            print(f"  bilgi: kopya − ana eşli fark {100 * st.mean(d):+.2f} puan (n{len(d)}) — lab giriş iyimserliği")
    if not kop:
        print("  KARAR YOK: veri yok")
        return

    def gecmis(t, now):
        """Adım başında kapanmış son 7 gün 'ana' gölgeleri, kapanış sırasıyla."""
        return [y for cx, a, y in sorted(by_t[t]) if cx < now and a >= now - 7 * 86400]

    sec = {
        "havuz": lambda h, p: True,
        "oda_testi": lambda h, p: len(h) >= 6 and sum(h[-6:]) > 0 and sum(x > 0 for x in h[-6:]) / 6 >= 0.4
        and sum(h[-6:]) - max(h[-6:]) > 0,
        "deneme": lambda h, p: len(h) >= 2 and sum(min(x, 0.3) for x in h[-2:]) > 0,
        "buzulme_k20": lambda h, p: (sum(h) + 20 * p) / (len(h) + 20) > 0,
        "buzulme_k10": lambda h, p: (sum(h) + 10 * p) / (len(h) + 10) > 0,
    }
    tum = sorted((cx, y) for v in by_t.values() for cx, _, y in v)
    sonuc = {k: [] for k in sec}
    onsel = {}                                    # adım -> havuz ortalaması (son 7 gün kapanmış)
    for pid, t, a, y in kop:
        adim = int((a - T0) // ADIM)
        bas = T0 + adim * ADIM                    # seçim adım başındaki bilgiyle
        if adim not in onsel:
            pr = [yy for cx, yy in tum if bas - 7 * 86400 <= cx < bas]
            onsel[adim] = sum(pr) / len(pr) if pr else -0.08
        p = onsel[adim]
        h = gecmis(t, bas)
        for k, f in sec.items():
            if k == "havuz" or (h and f(h, p)):
                sonuc[k].append((adim, kirp(y), t))
    hv = collections.defaultdict(list)
    for a, y, _ in sonuc["havuz"]:
        hv[a].append(y)
    hm = {a: sum(v) / len(v) for a, v in hv.items()}
    print(f"  {'kural':12} {'n':>5} {'trader':>6} {'ort%':>7} {'fark':>7} {'trader-GA95':>18} {'top3-hariç':>10} {'adım+':>6}")
    res = {}
    for k, v in sonuc.items():
        if not v:
            print(f"  {k:12} {0:5}")
            continue
        r = collections.defaultdict(list)
        for a, y, t in v:
            r[t].append(y - hm[a])
        N = sum(len(x) for x in r.values())
        m = sum(sum(x) for x in r.values()) / N
        se = math.sqrt(sum((sum(x) - len(x) * m) ** 2 for x in r.values())) / N
        top3 = sorted(r, key=lambda t: -sum(r[t]))[:3]
        kal = [z for t, x in r.items() if t not in top3 for z in x]
        d3 = sum(kal) / len(kal) if kal else float("nan")
        ad = collections.defaultdict(list)
        for a, y, _ in v:
            ad[a].append(y)
        fark = [sum(x) / len(x) - hm[a] for a, x in ad.items() if len(x) >= 3]
        ort = sum(y for _, y, _ in v) / len(v)
        res[k] = dict(n=len(v), m=m, alt=m - 1.96 * se, d3=d3, iyi=sum(f > 0 for f in fark), adim=len(fark), ort=ort)
        print(f"  {k:12} {len(v):5} {len(r):6} {100 * ort:+7.2f} {100 * m:+7.2f} [{100 * (m - 1.96 * se):+7.2f},{100 * (m + 1.96 * se):+7.2f}]"
              f" {100 * d3:+10.2f} {sum(f > 0 for f in fark):3}/{len(fark)}")
    h1 = res.get("buzulme_k20")
    o = [bool(h1) and h1["n"] >= 150, bool(h1) and h1["m"] > 0 and h1["alt"] > 0, bool(h1) and h1["d3"] > 0,
         bool(h1) and h1["adim"] > 0 and h1["iyi"] / h1["adim"] >= 0.6, bool(h1) and h1["ort"] > 0]
    for ad_, v in zip(OLC["olcutler"], o):
        print(f"    [{'✓' if v else ' '}] {ad_}")
    print("  KARAR YOK: pencere sürüyor" if time.time() < T1 else f"  SONUÇ: {'GEÇTİ' if all(o) else 'GEÇMEDİ'} — {OLC['karar']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
