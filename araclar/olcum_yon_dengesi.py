"""Kaldıraç YÖN DENGESİ ölçümü (25 Kas, kullanıcı: "hem short hem long olmak zorunda mı, sınırlar bozuyor mu, hepsi short / long
olsa ne olur"). Salt okunur.

Yöntem (olcum_secim_pencere.py ile aynı veri ve düzeltmeler): her gün G için CANLI seçim (14 gün, en az 10 tur, açık pozisyonlar
dahil, ort > eşik) -> seçilenlerin [G, G+1g) içinde açtığı altcoin turları, canlı çıkış kuralıyla (mum içi %stop, 48 sa, trader
kapatınca) simüle; kaldıraçsız fiyat getirisi, maliyet dahil. Sonra bu ADAY akışı zaman sırasıyla bir MASA benzetiminden geçer:
coin başına tek pozisyon, en çok `secim_maks_poz` açık, ve yön kuralı:
  net N    : |long − short| N'yi aşacaksa (ve büyütüyorsa) girilmez  [canlı kural, N = kaldirac.secim_net]
  sınırsız : yön kuralı yok
  yalnız long / yalnız short
Sınırlamalar: çıkış anı = min(trader kapanışı, 48 sa) alınır (stopla erken boşalan yer biraz geç serbest kalır); küçük işlem /
inanç / fonlama süzgeçleri yok; eşit boy. Piyasadan arındırma: s − yön × BTC getirisi (β = 1 sabit; veriden uydurulmaz).
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_yon_dengesi.py [--gun 14]
"""
from __future__ import annotations

import argparse
import bisect
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

from olcum_secim_btc import turlar_yonlu  # noqa: E402
from olcum_zaman_stopu import MUM_MS, STOP_KAYMA, acik_turlar, mumlar  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.kaldirac.secim import MALIYET, YONLER  # noqa: E402

GUN, SA = 86_400_000, 3_600_000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=14)
    a = ap.parse_args()
    k = Ayar(KOK / "settings.json")["kaldirac"]
    hold, esik, haric = float(k["secim_min_hold_sa"]), float(k["secim_min_ort"]), set(k["secim_haric"])
    stop, maks = float(k["secim_stop_fiyat_pct"]) / 100, float(k["secim_maks_saat"])
    pen, n_min, maks_poz, net_canli = int(k["secim_gun"]), int(k["secim_min_islem"]), int(k["secim_maks_poz"]), int(k["secim_net"])
    simdi = int(time.time() * 1000)
    bas = simdi - (a.gun + pen + 1) * GUN
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    eklenme = {r[0].lower(): (r[1] or 0) * 1000 for r in c.execute(
        "SELECT kimlik, eklenme_ts FROM trader WHERE taraf='kaldirac' AND kimlik IS NOT NULL")}
    c.close()
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    T, A = {}, {}
    for ad in eklenme:
        rows = [tuple(x) for x in ar.execute(
            f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
            " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'", (ad, bas, *YONLER))]
        ilk = {(r[2], r[0]): r[3] for r in rows if abs(r[6] or 0) < 1e-9}
        T[ad] = [dict(x, p0=ilk.get((x["c"], x["t0"]))) for x in turlar_yonlu(rows)]
        A[ad] = [dict(x, p0=ilk.get((x["c"], x["t0"]))) for x in acik_turlar(rows, simdi)]
    ar.close()
    coinler = sorted({x["c"] for L in list(T.values()) + list(A.values()) for x in L} | {"BTC"})
    M = {}
    for co in coinler:
        M[co] = mumlar(co, bas, simdi)
        time.sleep(0.12)
    print(f"trader {len(eklenme)} · mum {sum(1 for v in M.values() if v[0])}/{len(coinler)} coin", flush=True)

    def px_an(co: str, t: int) -> float | None:
        ts, px = M[co][0], M[co][1]
        i = bisect.bisect_right(ts, t - MUM_MS) - 1
        return px[i] if i >= 0 else None

    def sim(x) -> float | None:
        if not x.get("p0") or not M[x["c"]][0]:
            return None
        ts, px, hi, lo = M[x["c"]]
        i = bisect.bisect_right(ts, x["t0"])
        son = min(x["t1"], x["t0"] + int(maks * SA))
        kap = None
        while i < len(ts) and ts[i] + MUM_MS <= son:
            kotu = x["d"] * ((lo[i] if x["d"] > 0 else hi[i]) / x["p0"] - 1)
            if kotu <= -stop:
                x["cik"] = ts[i] + MUM_MS
                return -stop - STOP_KAYMA - MALIYET
            kap = x["d"] * (px[i] / x["p0"] - 1)
            i += 1
        if x["h"] >= maks or x.get("acik"):
            return (kap if kap is not None else 0.0) - MALIYET
        return x["r"]

    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731
    for L in list(T.values()) + list(A.values()):
        for x in L:
            x["s"] = sim(x)
            x.setdefault("cik", min(x["t1"], x["t0"] + int(maks * SA)))

    def secim(G0: int) -> set:
        out = set()
        for ad, tt in T.items():
            onc = [x for x in tt if G0 - pen * GUN <= x["t1"] < G0]
            if len(onc) < n_min or st.median(x["h"] for x in onc) < hold:
                continue
            v = [kir(x["r"]) for x in onc]
            for x in tt + A[ad]:
                if x["t0"] < G0 <= x["t1"] and x.get("p0") and M[x["c"]][0]:
                    p = px_an(x["c"], G0)
                    if p:
                        v.append(kir(x["d"] * (p / x["p0"] - 1)))
            if st.fmean(v) > esik:
                out.add(ad)
        return out

    ilk_gun = simdi - a.gun * GUN
    aday = []
    for g in range(a.gun):
        G0 = ilk_gun + g * GUN
        for ad in secim(G0):
            for x in T[ad] + A[ad]:
                if G0 <= x["t0"] < G0 + GUN and x["c"] not in haric and x.get("s") is not None and x["t0"] >= eklenme.get(ad, 0):
                    b0, b1 = px_an("BTC", x["t0"] + MUM_MS), px_an("BTC", x["cik"] + MUM_MS)
                    btc = (b1 / b0 - 1) if b0 and b1 else 0.0
                    aday.append(dict(t0=x["t0"], cik=x["cik"], c=x["c"], d=1 if x["d"] > 0 else -1, s=x["s"], g=g,
                                     alfa=x["s"] - (1 if x["d"] > 0 else -1) * btc))
    aday.sort(key=lambda x: x["t0"])
    b0, b1 = px_an("BTC", ilk_gun + MUM_MS), px_an("BTC", simdi)
    print(f"\nİLERİ TEST {a.gun} gün · aday (seçilenlerin altcoin açılışları) {len(aday)} · BTC bu dönemde {(b1 / b0 - 1) * 100:+.1f}%"
          f" · canlı kural: net ≤ {net_canli}, en çok {maks_poz} pozisyon, stop %{stop * 100:g}")

    def ozet(ad, R, anahtar="s"):
        if len(R) < 20:
            print(f"  {ad:30s} n={len(R)}")
            return
        v = [r[anahtar] for r in R]
        h1 = [r[anahtar] for r in R if r["g"] < a.gun // 2]
        h2 = [r[anahtar] for r in R if r["g"] >= a.gun // 2]
        gun = [sum(r[anahtar] for r in R if r["g"] == g) * 100 for g in range(a.gun)]
        kum, tepe, dd = 0.0, 0.0, 0.0
        for x in gun:
            kum += x
            tepe = max(tepe, kum)
            dd = min(dd, kum - tepe)
        by: dict = {}
        for r in R:
            by.setdefault(r["g"], []).append(r[anahtar])
        ks = list(by)
        rr = random.Random(7)
        bs = sorted(st.fmean([y for kk in rr.choices(ks, k=len(ks)) for y in by[kk]]) for _ in range(800))
        print(f"  {ad:30s} n {len(v):5d} · ort {st.fmean(v) * 100:+.3f}% (H1 {st.fmean(h1) * 100 if h1 else 0:+.3f} / H2 "
              f"{st.fmean(h2) * 100 if h2 else 0:+.3f}) gün-GA[{bs[20] * 100:+.3f}, {bs[779] * 100:+.3f}] · TOPLAM {sum(v) * 100:+7.1f} puan"
              f" (H1 {sum(h1) * 100:+.0f} / H2 {sum(h2) * 100:+.0f}) · artı gün {sum(1 for x in gun if x > 0)}/{a.gun}"
              f" · günlük sapma {st.pstdev(gun):.1f} · en kötü gün {min(gun):+.1f} · en derin düşüş {dd:+.1f}")

    print("\nA) ADAYLAR, masa sınırı yok (yönün kendi beklentisi)")
    L, S = [x for x in aday if x["d"] > 0], [x for x in aday if x["d"] < 0]
    ozet("long (ham)", L)
    ozet("short (ham)", S)
    ozet("long (BTC'den arındırılmış)", L, "alfa")
    ozet("short (BTC'den arındırılmış)", S, "alfa")
    ozet("hepsi (ham)", aday)
    ozet("hepsi (arındırılmış)", aday, "alfa")

    def masa(kural):
        """kural: ('net', N) | ('yon', +1/-1) | ('yok',)"""
        acik, R, atla = [], [], {"net": 0, "poz": 0, "coin": 0, "yon": 0}
        net_gun = []
        for x in aday:
            acik = [p for p in acik if p["cik"] > x["t0"]]
            if any(p["c"] == x["c"] for p in acik):
                atla["coin"] += 1
                continue
            if kural[0] == "yon" and x["d"] != kural[1]:
                atla["yon"] += 1
                continue
            if len(acik) >= maks_poz:
                atla["poz"] += 1
                continue
            net = sum(p["d"] for p in acik)
            if kural[0] == "net" and abs(net + x["d"]) > kural[1] and abs(net + x["d"]) > abs(net):
                atla["net"] += 1
                continue
            acik.append(x)
            R.append(x)
            net_gun.append(abs(net + x["d"]))
        return R, atla, (st.fmean(net_gun) if net_gun else 0.0)

    print("\nB) MASA BENZETİMİ (coin başına tek, en çok %d pozisyon; eşit boy; ham sonuç)" % maks_poz)
    for ad, kural in ([(f"net ≤ {n}" + (" [CANLI]" if n == net_canli else ""), ("net", n)) for n in (1, 2, 4, 6, 8)]
                      + [("yön sınırı yok", ("yok",)), ("yalnız LONG", ("yon", 1)), ("yalnız SHORT", ("yon", -1))]):
        R, atla, ortnet = masa(kural)
        ozet(ad, R)
        nl = sum(1 for r in R if r["d"] > 0)
        print(f"  {'':30s} long {nl} / short {len(R) - nl} · ort |net| {ortnet:.1f} · atlanan: net {atla['net']}, yer yok {atla['poz']},"
              f" coin açık {atla['coin']}, yön {atla['yon']}")
    print("\nC) AYNI MASALAR, BTC'den arındırılmış (yön şansı çıkarılmış)")
    for ad, kural in ((f"net ≤ {net_canli} [CANLI]", ("net", net_canli)), ("net ≤ 8", ("net", 8)), ("yön sınırı yok", ("yok",)),
                      ("yalnız LONG", ("yon", 1)), ("yalnız SHORT", ("yon", -1))):
        ozet(ad, masa(kural)[0], "alfa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
