"""fikirler_v1 ileri testi değerlendirmesi (ölçütler araclar/ileri_test_fikirler.json, DONDURULMUŞ).

Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/ileri_test_fikirler.py
Pencere bitmeden çalıştırmak serbest (ara durum), karar yalnız pencere sonunda geçerli.
"""
from __future__ import annotations

import bisect
import json
import random
import sqlite3
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
# 24 Eki: varsayılan fikirler_v2 (v1 verisi GT mumlarıyla kirlenmişti); arşiv için --v1
OLCUT = json.loads((KOK / "araclar" / ("ileri_test_fikirler.json" if "--v1" in sys.argv else "ileri_test_fikirler_v2.json"))
                   .read_text(encoding="utf-8"))


def cl(x):
    return max(-1.0, min(3.0, x))


def ort(v):
    return st.mean(v) if v else float("nan")


def kume_bs(gruplar: dict, n=2000, tohum=24, fark_ile: dict | None = None):
    """Trader kümeli bootstrap; fark_ile verilirse ort(gruplar) - ort(fark_ile) dağılımı. %90 aralık."""
    rnd = random.Random(tohum)
    a, b = list(gruplar.values()), list((fark_ile or {}).values())
    if len(a) < 3 or (fark_ile is not None and len(b) < 3):
        return float("nan"), float("nan")

    def cek(kl):
        s = c = 0
        for _ in range(len(kl)):
            k = kl[rnd.randrange(len(kl))]
            s += sum(k)
            c += len(k)
        return s / c
    out = sorted(cek(a) - (cek(b) if fark_ile is not None else 0) for _ in range(n))
    return out[int(n * .05)], out[int(n * .95)]


def kume(rows):
    g = defaultdict(list)
    for r in rows:
        g[r["trader_id"]].append(r["y"])
    return g


def degerlendir(db_yol=KOK / "veri" / "etre2.db", arsiv_yol=KOK / "veri" / "arsiv.db"):
    bas = datetime.fromisoformat(OLCUT["pencere"]["bas"]).timestamp()
    bit = datetime.fromisoformat(OLCUT["pencere"]["bit"]).timestamp()
    c = sqlite3.connect(db_yol)
    c.row_factory = sqlite3.Row
    a = sqlite3.connect(arsiv_yol)
    btc = [(t / 1000 if t > 1e11 else t, x) for t, x in a.execute("SELECT ts, c FROM hl_mum WHERE coin='BTC' ORDER BY ts")]
    bt = [t for t, _ in btc]
    kal = []
    for r in c.execute("""SELECT l.sonuc, l.acilis_ts ts, l.trader_id, p.yon, p.durum_json FROM lab_sonuc l
                          JOIN pozisyon p ON p.id=l.pozisyon_id WHERE l.taraf='kaldirac' AND l.kol='ana'
                          AND (l.kaynak IS NULL OR l.kaynak='v2') AND l.acilis_ts>=? AND l.acilis_ts<?""", (bas, bit)):
        d = dict(r)
        d["y"] = cl(d["sonuc"])
        rj = (json.loads(d["durum_json"] or "{}").get("rejim") or {})
        d["fnd"] = rj.get("fnd")
        # 24 Eki 10:55 kaynak sapması (ölçülen büyüklük aynı: girişte BTC 4 sa % değişimi): arsiv hl_mum canlıda güncellenmiyordu
        # (son 07:15) -> önce gölge açılışındaki etiket (rejim.btc4, motor BTC serisi), yoksa hl_mum, yoksa gölgelerin btc serisi
        d["btc4"] = rj.get("btc4")
        if d["btc4"] is None:
            i = bisect.bisect_right(bt, d["ts"]) - 1
            j = bisect.bisect_right(bt, d["ts"] - 4 * 3600) - 1
            d["btc4"] = btc[i][1] / btc[j][1] - 1 if i >= 0 and j >= 0 and d["ts"] - bt[i] < 1800 and d["ts"] - bt[j] < 4 * 3600 + 1800 else None
        d["btc"] = rj.get("btc")
        kal.append(d)
    seri = sorted((r["ts"], r["btc"]) for r in kal if r.get("btc"))            # gölgelerin btc etiketinden yedek seri
    st_ = [t for t, _ in seri]
    for r in kal:
        if r["btc4"] is None and r.get("btc") and seri:
            j = bisect.bisect_left(st_, r["ts"] - 4 * 3600)
            if j < len(seri) and abs(seri[j][0] - (r["ts"] - 4 * 3600)) < 1800:
                r["btc4"] = r["btc"] / seri[j][1] - 1
    sonuc = {"pencere_bitti": datetime.now().timestamp() >= bit, "kaldirac_n": len(kal)}
    # H1
    G = OLCUT["hipotezler"]["H1_volatil_rejim"]["gecme"]
    vol = [r for r in kal if r["btc4"] is not None and abs(r["btc4"]) > 0.01]
    yat = [r for r in kal if r["btc4"] is not None and abs(r["btc4"]) <= 0.01]
    lo, hi = kume_bs(kume(vol), fark_ile=kume(yat))
    fark = ort([r["y"] for r in vol]) - ort([r["y"] for r in yat])
    sonuc["H1"] = h1 = dict(n_volatil=len(vol), n_yatay=len(yat), ort_volatil=ort([r["y"] for r in vol]),
                            ort_yatay=ort([r["y"] for r in yat]), fark_puan=fark * 100, fark_90=(lo * 100, hi * 100))
    h1["gecti"] = (len(vol) >= G["min_n_volatil"] and h1["ort_volatil"] > G["ort_volatil_gt"]
                   and h1["fark_puan"] >= G["fark_puan_gte"] and lo * 100 > G["fark_90_alt_gt"])
    # H2
    G = OLCUT["hipotezler"]["H2_funding_karsi"]["gecme"]
    E = 1.25e-05
    karsi = [r for r in kal if r["fnd"] is not None and ((r["yon"] == "short" and r["fnd"] >= E) or (r["yon"] == "long" and r["fnd"] <= 0))]
    kalab = [r for r in kal if r["fnd"] is not None and ((r["yon"] == "long" and r["fnd"] >= E) or (r["yon"] == "short" and r["fnd"] <= 0))]
    lo, hi = kume_bs(kume(karsi))
    sonuc["H2"] = h2 = dict(n=len(karsi), ort=ort([r["y"] for r in karsi]), ort_90=(lo, hi),
                            kalabalik_n=len(kalab), kalabalik_ort=ort([r["y"] for r in kalab]))
    h2["gecti"] = len(karsi) >= G["min_n"] and h2["ort"] > G["ort_gt"] and lo > G["ort_90_alt_gt"]
    # keşif izleme (spot)
    spot = []
    for r in c.execute("""SELECT l.sonuc, l.acilis_ts ts, l.trader_id, p.varlik mint, p.durum_json, t.olusma FROM lab_sonuc l
                          JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN token t ON t.mint=p.varlik
                          WHERE l.taraf='spot' AND l.kol='ana' AND l.acilis_ts>=? AND l.acilis_ts<?""", (bas, bit)):
        d = dict(r)
        d["y"] = cl(d["sonuc"])
        d["lik"] = json.loads(d["durum_json"] or "{}").get("lik")
        d["yas_dk"] = (d["ts"] - d["olusma"]) / 60 if d["olusma"] else None
        d["kons"] = len({x for (x,) in c.execute(
            "SELECT DISTINCT trader_id FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND ts BETWEEN ? AND ?"
            " AND trader_id!=?", (d["mint"], d["ts"] - 1800, d["ts"], d["trader_id"]))})
        spot.append(d)
    taban = ort([r["y"] for r in spot])
    kes = {"E1_konsensus_4arti": lambda r: r["kons"] >= 4,
           "E2_cok_genc": lambda r: r["yas_dk"] is not None and r["yas_dk"] <= 30,
           "E3_yasli": lambda r: r["yas_dk"] is not None and r["yas_dk"] > 7 * 1440,
           "E4_likidite_30k": lambda r: (r["lik"] or 0) >= 30000}
    sonuc["spot"] = {"n": len(spot), "taban": taban}
    for k, f in kes.items():
        v = [r for r in spot if f(r)]
        sonuc["spot"][k] = dict(n=len(v), ort=ort([r["y"] for r in v]), fark=ort([r["y"] for r in v]) - taban)
    return sonuc


def main():
    s = degerlendir()
    print(f"{OLCUT['ad']} — {OLCUT['pencere']['bas']} → {OLCUT['pencere']['bit']} ({'BİTTİ' if s['pencere_bitti'] else 'sürüyor, ara durum'})")
    h = s["H1"]
    print(f"H1 volatil rejim: volatil n{h['n_volatil']} %{h['ort_volatil']*100:+.2f} | yatay n{h['n_yatay']} %{h['ort_yatay']*100:+.2f}"
          f" | fark {h['fark_puan']:+.2f} puan [{h['fark_90'][0]:+.1f}, {h['fark_90'][1]:+.1f}] -> {'GEÇTİ' if h['gecti'] else 'geçmedi'}")
    h = s["H2"]
    print(f"H2 funding karşı: n{h['n']} %{h['ort']*100:+.2f} [{h['ort_90'][0]*100:+.1f}, {h['ort_90'][1]*100:+.1f}]"
          f" (kalabalık n{h['kalabalik_n']} %{h['kalabalik_ort']*100:+.2f}) -> {'GEÇTİ' if h['gecti'] else 'geçmedi'}")
    sp = s["spot"]
    print(f"spot keşif (karar yok): n{sp['n']} taban %{sp['taban']*100:+.2f}")
    for k, v in sp.items():
        if isinstance(v, dict):
            print(f"  {k:20s} n{v['n']:4d} %{v['ort']*100:+.2f} (fark {v['fark']*100:+.2f})")


if __name__ == "__main__":
    main()
