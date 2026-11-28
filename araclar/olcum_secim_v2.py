"""Kaldıraç seçimi v2 adayları — ileriye dönük, salt okunur. 27 Kas (kullanıcı: "Evet, ölç"; Neon S6 / S11 / S12-3).
Taban = CANLI kural (14 g, en az 10 tur, açık pozisyonların gerçekleşmemiş getirisi dahil, ±%10 kırpık ort > eşik).
Adaylar:
  yön-ayrık   : trader long ve short için AYRI seçilir (yalnız o yöndeki geçmiş turlar); sonuç yalnız o yöndeki açılışlar.
  yön süzgeci : karma seçim aynen; ama trader'ın o yöndeki geçmişi (en az 3 tur) ort ≤ 0 ise o yön kopyalanmaz.
  büzülme     : puan = toplam / (n + K) (az turlu şanslı ortalama merkeze çekilir); eşik aynı.
  güçlü katman: üst 2/3 (canlıda ×1,25) ham ortalamaya göre ↔ büzülmüş puana göre.
Sonuç turları olcum_secim_pencere.py ile aynı (canlı kural: mum içi stop, 48 sa, trader kapatınca; çıkarılanlar dahil; trader
eklendikten sonraki turlar). Ek: BTC'den arındırılmış getiri (beta 1; tur süresince BTC değişimi × yön çıkarılır).
ÖLÇÜT (önce yazıldı): aday − taban farkında ÇIKARILAN turların ortalaması < 0 ve iki yarıda eksi, kalanların BTC'siz ortalaması
tabandan ≥ +%0,15 iyi, coin kümeli GA altı > 0, en iyi 3 trader hariç artı. Tutmazsa kural önerilmez.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_secim_v2.py [--gun 14]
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
    ap.add_argument("--kisa", action="store_true", help="yalnız taban + eşik / tur ızgarası")
    ap.add_argument("--taban", type=float, default=0.005, help="karşılaştırma tabanı eşiği (ayardan BAĞIMSIZ; 28 Kas öncesi canlı %%0,5)")
    a = ap.parse_args()
    random.seed(27)
    k = Ayar(KOK / "settings.json")["kaldirac"]
    # 28 Kas (bağımsız denetim): taban eşiği ayardan okunuyordu -> ayar %1 olunca aynı komut "TABAN"ı %1 basardı; artık sabit (--taban)
    hold, esik, haric = float(k["secim_min_hold_sa"]), float(a.taban), set(k["secim_haric"])
    stop, maks = float(k["secim_stop_fiyat_pct"]) / 100, float(k["secim_maks_saat"])
    pen, n_min = int(k["secim_gun"]), int(k["secim_min_islem"])
    simdi = int(time.time() * 1000)
    # canlı seçim açılışı GERI_GUN gün geriye arar: test penceresinin ilk gününde de aynı derinlik olsun
    from etre2.kaldirac.secim import GERI_GUN
    bas = simdi - (a.gun + pen + 1 + GERI_GUN) * GUN
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    # canlıda yalnız hacimde ilk N coin kopyalanır (secim.coinler): bugünkü küme kullanılır (geçmiş kümeler saklanmıyor)
    import json as _json
    _son = c.execute("SELECT v FROM meta WHERE k='kal_secim_son'").fetchone()
    canli_coin = set((_json.loads(_son[0]) if _son else {}).get("coinler") or [])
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
        # arşivi durmuş trader'ın son turu "açık" sanılıp her gün seçim ortalamasına girmesin: son dolumu 2 günden eskiyse açık sayılmaz
        taze = bool(rows) and simdi - max(r[0] for r in rows) < 2 * GUN
        A[ad] = [dict(x, p0=ilk.get((x["c"], x["t0"]))) for x in acik_turlar(rows, simdi)] if taze else []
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

    def sim(x):
        """(getiri, çıkış anı). Canlı kural: mum içi stop, 48 sa, trader kapatınca. Açık ve 48 sa'i dolmamış tur: None."""
        if not x.get("p0") or not M[x["c"]][0]:
            return None
        ts, px, hi, lo = M[x["c"]]
        i = bisect.bisect_right(ts, x["t0"])
        son = min(x["t1"], x["t0"] + int(maks * SA))
        kap = None
        while i < len(ts) and ts[i] + MUM_MS <= son:
            kotu = x["d"] * ((lo[i] if x["d"] > 0 else hi[i]) / x["p0"] - 1)
            if kotu <= -stop:
                return -stop - STOP_KAYMA - MALIYET, ts[i] + MUM_MS
            kap = x["d"] * (px[i] / x["p0"] - 1)
            i += 1
        if x["h"] >= maks or x.get("acik"):
            return (kap if kap is not None else 0.0) - MALIYET, son
        return x["r"], x["t1"]

    for L in list(T.values()) + list(A.values()):
        for x in L:
            s = sim(x)
            x["s"] = x["alfa"] = None
            if s is not None:
                x["s"] = s[0]
                b0, b1 = px_an("BTC", x["t0"] + MUM_MS), px_an("BTC", s[1] + MUM_MS)
                x["alfa"] = s[0] - x["d"] * (b1 / b0 - 1) if b0 and b1 else None

    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731

    _gm: dict = {}

    def gecmis(ad: str, G0: int, yon: int | None):
        """(kırpık getiriler [kapanmış + G0'da açık], kapanmış tur sayısı, medyan tutma). Önbellekli."""
        kk = (ad, G0, yon)
        if kk not in _gm:
            _gm[kk] = _gecmis(ad, G0, yon)
        return _gm[kk]

    def _gecmis(ad: str, G0: int, yon: int | None):
        tt = T[ad]
        onc = [x for x in tt if G0 - pen * GUN <= x["t1"] < G0 and (yon is None or x["d"] == yon)]
        v = [kir(x["r"]) for x in onc]
        for x in tt + A[ad]:
            if x["t0"] < G0 <= x["t1"] and x.get("p0") and M[x["c"]][0] and (yon is None or x["d"] == yon):
                p = px_an(x["c"], G0)
                if p:
                    v.append(kir(x["d"] * (p / x["p0"] - 1)))
        return v, len(onc), (st.median(x["h"] for x in onc) if onc else 0.0)

    ilk_gun = simdi - a.gun * GUN

    def kos(mod: str, K: float = 0.0, yon_min: int = 5, katman: str | None = None, katman_K: float = 0.0,
            esik_x: float | None = None, n_x: int | None = None, ust: float | None = None) -> dict:
        """Döner {(adres, coin, t0): (getiri, alfa, gün, coin, adres, yön)}."""
        R = {}
        for g in range(a.gun):
            G0 = ilk_gun + g * GUN
            S: dict = {}                                   # (adres, yön ya da None) -> puan
            for ad in T:
                if mod == "yon_ayrik":
                    for d in (1, -1):
                        v, n, med = gecmis(ad, G0, d)
                        if n >= yon_min and med >= hold and st.fmean(v) > esik:
                            S[(ad, d)] = st.fmean(v)
                    continue
                v, n, med = gecmis(ad, G0, None)
                if n < (n_x or n_min) or med < hold:
                    continue
                puan = sum(v) / (len(v) + K)
                if puan <= (esik if esik_x is None else esik_x) or (ust is not None and puan > ust):
                    continue
                if mod == "yon_suzgec":
                    for d in (1, -1):
                        vd, nd, _ = gecmis(ad, G0, d)
                        if not (nd >= 3 and st.fmean(vd) <= 0):
                            S[(ad, d)] = puan
                else:
                    S[(ad, None)] = sum(v) / (len(v) + katman_K) if katman else puan
            if katman and S:
                sirali = sorted(S, key=lambda kk: S[kk])
                u = len(sirali) // 3
                S = {kk: S[kk] for kk in (sirali[u:] if katman == "guclu" else sirali[:u])}
            for ad, d in S:
                for x in T[ad] + A[ad]:
                    if (G0 <= x["t0"] < G0 + GUN and x["c"] not in haric and (not canli_coin or x["c"] in canli_coin)
                            and x.get("s") is not None
                            and x["t0"] >= eklenme.get(ad, 0) and (d is None or x["d"] == d)):
                        R[(ad, x["c"], x["t0"])] = (x["s"], x["alfa"], g, x["c"], ad, x["d"])
        return R

    def ozet(R: list) -> str:
        if len(R) < 30:
            return f"n={len(R)} (az)"
        v = [r[0] for r in R]
        al = [r[1] for r in R if r[1] is not None]
        yari = a.gun // 2
        h = lambda L, i, y: [r[i] for r in L if r[i] is not None and (r[2] < yari) == y]  # noqa: E731
        g: dict = {}
        for r in R:
            if r[1] is not None:
                g.setdefault(r[3], []).append(r[1])
        ks = list(g)
        bs = sorted(st.fmean([y for kk in random.choices(ks, k=len(ks)) for y in g[kk]]) for _ in range(600))
        tr: dict = {}
        for r in R:
            if r[1] is not None:
                tr.setdefault(r[4], []).append(r[1])
        en3 = {t for t, _ in sorted(tr.items(), key=lambda kv: -sum(kv[1]))[:3]}
        h3 = [r[1] for r in R if r[1] is not None and r[4] not in en3]
        L = [r[1] for r in R if r[1] is not None and r[5] > 0]
        S = [r[1] for r in R if r[1] is not None and r[5] < 0]
        f = lambda x: f"{st.fmean(x) * 100:+.3f}" if x else "—"  # noqa: E731
        return (f"tur {len(v):5d} / {len(tr):3d} trader / {len(g):3d} coin · ham {f(v)}% · BTC'siz {f(al)}% (H1 {f(h(R, 1, True))} / H2 "
                f"{f(h(R, 1, False))}) GA[{bs[15] * 100:+.3f}, {bs[585] * 100:+.3f}] · en iyi 3 trader hariç {f(h3)} · "
                f"L n{len(L)} {f(L)} / S n{len(S)} {f(S)} · toplam {sum(al) * 100:+.0f} puan")

    print(f"\nİLERİ TEST {a.gun} gün · seçim {pen} g / en az {n_min} tur / açık dahil · sonuç %{stop * 100:g} stop, {maks:g} sa · kaldıraçsız")
    taban = kos("karma")
    print(f"  {'TABAN (canlı kural)':30s} {ozet(list(taban.values()))}")

    def kiyas(ad: str, R: dict) -> None:
        print(f"  {ad:30s} {ozet(list(R.values()))}")
        cik = [taban[kk] for kk in taban if kk not in R]
        ekl = [R[kk] for kk in R if kk not in taban]
        print(f"      çıkarılan: {ozet(cik)}")
        if ekl:
            print(f"      eklenen  : {ozet(ekl)}")

    if not a.kisa:
        kiyas("yön-ayrık (yönde ≥5 tur)", kos("yon_ayrik", yon_min=5))
        kiyas("yön-ayrık (yönde ≥10 tur)", kos("yon_ayrik", yon_min=10))
        kiyas("karma + yön süzgeci", kos("yon_suzgec"))
        for K in (5, 10, 20):
            kiyas(f"büzülme K={K}", kos("karma", K=K))
    print("  -- seçim eşiği ızgarası (geçmiş kırpık ortalama > eşik; canlı %0,5)")
    for e in (0.0, 0.0025, 0.005, 0.0075, 0.01, 0.0125, 0.015, 0.02):
        kiyas(f"eşik %{e * 100:g}", kos("karma", esik_x=e))
    print("  -- eşik bantları (ayrık): geçmiş ortalama hangi aralıkta")
    for alt_, ust_ in ((0.0, 0.005), (0.005, 0.01), (0.01, 0.02), (0.02, 1.0)):
        print(f"  geçmiş ort %{alt_ * 100:g}–%{ust_ * 100:g}".ljust(32) + " " + ozet(list(kos("karma", esik_x=alt_, ust=ust_).values())))
    print("  -- en az tur (canlı 10)")
    for nn in (5, 20, 30):
        kiyas(f"en az {nn} tur", kos("karma", n_x=nn))
    if a.kisa:
        return 0
    print("  -- güçlü katman (üst 2/3; canlıda ×1,25) ↔ alt 1/3")
    for KK in (0, 10, 20):
        print(f"  güçlü, sıralama K={KK:<2d}           {ozet(list(kos('karma', katman='guclu', katman_K=KK).values()))}")
        print(f"  alt 1/3, sıralama K={KK:<2d}         {ozet(list(kos('karma', katman='alt', katman_K=KK).values()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
