"""Kaldıraç seçimi: pencere uzunluğu / en az işlem / açık zarar dahil / güç katmanı — ileriye dönük. Salt okunur. 24 Kas (kullanıcı).
Her gün G: seçim = G'den önceki `pen` günün KAPANMIŞ turları (canlı kural: n ≥ n_min, medyan tutma ≥ hold, ±%10 kırpık ort > eşik).
'acik' varyantı: G anında açık olan turların o andaki gerçekleşmemiş getirisi de ortalamaya girer (zarardakini taşıyan trader görünür olur).
Sonuç = seçilenlerin [G, G+1g) içinde açtığı altcoin turları, CANLI KURALLA simüle (trader kapatınca / %stop mum içi / 48 sa); trader'ın
hâlâ açık, 48 sa'i dolmuş turları dahil (hayatta kalma düzeltmesi). Kaldıraçsız fiyat getirisi.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_secim_pencere.py [--gun 14]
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

import istatistik as IS  # noqa: E402  (28 Kas: geçmiş uzunluğu / kanıt gücü varyantları)
from olcum_secim_btc import turlar_yonlu  # noqa: E402
from olcum_zaman_stopu import MUM_MS, STOP_KAYMA, acik_turlar, mumlar  # noqa: E402  (24 Kas: 15 dk mum + stop kayması)
from etre2.ayar import Ayar  # noqa: E402
from etre2.kaldirac.secim import MALIYET, YONLER  # noqa: E402

GUN, SA = 86_400_000, 3_600_000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=14)
    ap.add_argument("--maks-pen", type=int, default=30)
    a = ap.parse_args()
    k = Ayar(KOK / "settings.json")["kaldirac"]
    hold, esik, haric = float(k["secim_min_hold_sa"]), float(k["secim_min_ort"]), set(k["secim_haric"])
    stop, maks = float(k["secim_stop_fiyat_pct"]) / 100, float(k["secim_maks_saat"])
    simdi = int(time.time() * 1000)
    bas = simdi - (a.gun + a.maks_pen + 1) * GUN
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    # 24 Kas (Neon S18): çıkarılanlar dahil bütün trader'lar; sonuç turları yalnız trader eklendikten sonra (geriye dolgu yok)
    eklenme = {r[0].lower(): (r[1] or 0) * 1000 for r in c.execute(
        "SELECT kimlik, eklenme_ts FROM trader WHERE taraf='kaldirac' AND kimlik IS NOT NULL")}
    adres = list(eklenme)
    c.close()
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    T, A, ilk_ts = {}, {}, simdi
    for ad in adres:
        rows = [tuple(x) for x in ar.execute(
            f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
            " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'", (ad, bas, *YONLER))]
        ilk = {(r[2], r[0]): r[3] for r in rows if abs(r[6] or 0) < 1e-9}
        if rows:
            ilk_ts = min(ilk_ts, min(r[0] for r in rows))
        T[ad] = [dict(x, p0=ilk.get((x["c"], x["t0"]))) for x in turlar_yonlu(rows)]
        A[ad] = [dict(x, p0=ilk.get((x["c"], x["t0"]))) for x in acik_turlar(rows, simdi)]
    ar.close()
    print(f"arşivde en eski dolum: {(simdi - ilk_ts) / GUN:.1f} gün önce · trader {len(adres)}", flush=True)
    coinler = sorted({x["c"] for L in list(T.values()) + list(A.values()) for x in L})
    M = {}
    for co in coinler:
        M[co] = mumlar(co, bas, simdi)
        time.sleep(0.12)
    print(f"mum: {sum(1 for v in M.values() if v[0])}/{len(coinler)} coin", flush=True)

    def px_an(co: str, t: int) -> float | None:
        ts, px = M[co][0], M[co][1]
        i = bisect.bisect_right(ts, t - MUM_MS) - 1
        return px[i] if i >= 0 else None

    def sim(x) -> float | None:
        """Canlı kural: mum içi stop, 48 sa, trader kapatınca. Açık ve 48 sa'i dolmamış tur: None."""
        if not x.get("p0") or not M[x["c"]][0]:
            return None
        ts, px, hi, lo = M[x["c"]]
        i = bisect.bisect_right(ts, x["t0"])
        son = min(x["t1"], x["t0"] + int(maks * SA))
        kap = None
        while i < len(ts) and ts[i] + MUM_MS <= son:
            kotu = x["d"] * ((lo[i] if x["d"] > 0 else hi[i]) / x["p0"] - 1)
            if kotu <= -stop:
                return -stop - STOP_KAYMA - MALIYET
            kap = x["d"] * (px[i] / x["p0"] - 1)
            i += 1
        if x["h"] >= maks or x.get("acik"):          # 48 sa doldu ya da hâlâ açık (güncel fiyattan)
            return (kap if kap is not None else 0.0) - MALIYET
        return x["r"]

    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731
    for L in T.values():
        for x in L:
            x["s"] = sim(x)
    for L in A.values():
        for x in L:
            x["s"] = sim(x)

    TST: dict = {}       # (G0, adres) -> geçmişin t istatistiği (ortalama / sapma × √n): 't' katmanları için

    def secim(G0: int, pen: int, n_min: int, acik: bool, psr_min: float | None = None) -> dict:
        """Döner {adres: geçmiş ortalama}. psr_min: geçmişin 'gerçek ortalama > 0' olasılığı (araclar/istatistik.py) şartı."""
        out = {}
        for ad, tt in T.items():
            onc = [x for x in tt if G0 - pen * GUN <= x["t1"] < G0]
            if len(onc) < n_min or st.median(x["h"] for x in onc) < hold:
                continue
            v = [kir(x["r"]) for x in onc]
            if acik:
                for x in tt + A[ad]:                      # G0 anında açık olan turlar (sonradan kapanmış ya da hâlâ açık)
                    if x["t0"] < G0 <= x["t1"] and x.get("p0") and M[x["c"]][0]:
                        p = px_an(x["c"], G0)
                        if p:
                            v.append(kir(x["d"] * (p / x["p0"] - 1)))
            o = st.fmean(v)
            if o > esik:
                if psr_min is not None and IS.psr(v) < psr_min:
                    continue
                out[ad] = o
                TST[(G0, ad)] = IS.sharpe(v) * len(v) ** 0.5
        return out

    ilk_gun = simdi - a.gun * GUN

    def kos(pen, n_min, acik=False, katman=None, psr_min=None):
        R = []
        for g in range(a.gun):
            G0 = ilk_gun + g * GUN
            S = secim(G0, pen, n_min, acik, psr_min)
            if katman and katman.startswith("t-") and S:
                sirali = sorted(S, key=lambda ad: TST[(G0, ad)])
                u = len(sirali) // 3
                S = {ad: S[ad] for ad in (sirali[-u:] if katman == "t-üst" else sirali[u:-u] if katman == "t-orta" else sirali[:u])}
            elif katman and S:
                sirali = sorted(S, key=S.get)
                u = len(sirali) // 3
                S = {ad: S[ad] for ad in (sirali[-u:] if katman == "üst" else sirali[u:-u] if katman == "orta" else sirali[:u])}
            for ad in S:
                for x in T[ad] + A[ad]:
                    if (G0 <= x["t0"] < G0 + GUN and x["c"] not in haric and x.get("s") is not None
                            and x["t0"] >= eklenme.get(ad, 0)):
                        R.append((x["s"], g, x["c"], len(S)))
        return R

    def yaz(ad, R):
        if len(R) < 30:
            print(f"  {ad:34s} n={len(R)}")
            return
        v = [r[0] for r in R]
        h1 = [r[0] for r in R if r[1] < a.gun // 2]
        h2 = [r[0] for r in R if r[1] >= a.gun // 2]
        g: dict = {}
        for r in R:
            g.setdefault(r[2], []).append(r[0])
        ks = list(g)
        bs = sorted(st.fmean([y for kk in random.choices(ks, k=len(ks)) for y in g[kk]]) for _ in range(600))
        gun_sec = st.fmean({r[1]: r[3] for r in R}.values())
        print(f"  {ad:34s} seçili/gün {gun_sec:5.1f} · tur {len(v):5d} · ort {st.fmean(v) * 100:+.3f}% (H1 {st.fmean(h1) * 100:+.3f} / H2 "
              f"{st.fmean(h2) * 100:+.3f}) GA[{bs[15] * 100:+.3f}, {bs[585] * 100:+.3f}] · TOPLAM {sum(v) * 100:+7.1f} puan (H1 {sum(h1) * 100:+.0f} / H2 {sum(h2) * 100:+.0f}) · en iyi hariç {st.fmean(sorted(v)[:-1]) * 100:+.3f}%")

    print(f"\nİLERİ TEST {a.gun} gün · sonuç canlı kuralla (%{stop * 100:g} stop, {maks:g} sa) · kaldıraçsız")
    pencereler = [p for p in (7, 14, 21, 30) if p <= a.maks_pen and (simdi - ilk_ts) / GUN >= p + a.gun - 1]
    for pen in pencereler:
        for n_min in (5, 10, 20):
            yaz(f"pencere {pen} g · en az {n_min} tur" + (" [CANLI]" if (pen, n_min) == (14, 5) else ""), kos(pen, n_min))
    print("  -- açık pozisyonların gerçekleşmemiş getirisi seçime dahil")
    for pen, n_min in ((14, 5), (14, 10), (21, 10)):
        if pen in pencereler:
            yaz(f"pencere {pen} g · en az {n_min} · açık dahil", kos(pen, n_min, True))
    print("  -- canlı kuralla seçilenler, geçmiş ortalamasına göre üçte birlik katman (boy ağırlığı adayı)")
    for kat in ("alt", "orta", "üst"):
        yaz(f"14 g / 5 · {kat} üçte bir", kos(14, 5, False, kat))
    # 28 Kas (olcum_sans.py bulgusu: 10-30 turla hangi trader'ın becerikli olduğu ayırt edilemiyor) — daha uzun geçmiş ya da
    # daha güçlü kanıt şartı İLERİDE daha iyi sonuç veriyor mu? ÖLÇÜT (koşmadan önce yazıldı): bir varyant canlı kuraldan
    # (14 g / 10 tur / açık dahil) ancak şu DÖRDÜ birden sağlanırsa 'daha iyi' sayılır: (1) TOPLAM puan canlıdan yüksek,
    # (2) ortalama iki yarıda da canlıdan yüksek, (3) en iyiler hariç ortalama canlıdan yüksek, (4) günde en az 5 seçili trader.
    # 12 varyant deneniyor: tek ölçütü geçen varyant kanıt değildir.
    print("  -- 28 Kas: geçmiş uzunluğu (açık dahil) — canlı kural 14 g / 10 tur")
    for pen, n_min in ((14, 10), (14, 15), (14, 20), (14, 30), (21, 10), (21, 20), (30, 5), (30, 10), (30, 20), (30, 30)):
        if pen in pencereler:
            yaz(f"pencere {pen} g · en az {n_min} · açık dahil" + (" [CANLI]" if (pen, n_min) == (14, 10) else ""), kos(pen, n_min, True))
    print("  -- 28 Kas: kanıt gücü şartı (14 g / 10 / açık dahil + geçmişin PSR'si)")
    for pm in (0.90, 0.95, 0.99):
        yaz(f"14 g / 10 · PSR ≥ {pm:g}", kos(14, 10, True, None, pm))
    print("  -- 28 Kas: canlı kuralla seçilenler, t istatistiğine göre üçte birlik katman")
    for kat in ("t-alt", "t-orta", "t-üst"):
        yaz(f"14 g / 10 · açık dahil · {kat}", kos(14, 10, True, kat))
    return 0


if __name__ == "__main__":
    sys.exit(main())
