"""Kaldıraç seçimi: ham getiri mi, BTC'den arındırılmış getiri mi? İleriye dönük (walk-forward) ölçüm. Salt okunur.
21 Kas (kullanıcı: "Kaldıraç seçimi BTC"; dış göz / Gemini önerisi).

Her gün G için: seçim = G'den önceki secim_gun günün kapanmış turları (canlı secim.turlar / uygun_trader ile aynı kurallar), varyanta göre.
Sonuç = seçilen trader'ların [G, G+1 gün) içinde AÇILAN ve kapanan altcoin turları (secim_haric hariç) — kopyaladığımız işlemlerin vekili.
Tur getirisi r (ücret + funding düşülmüş, kaldıraçsız) ve r_adj = r − yön × BTC'nin tur boyunca getirisi (β = 1).

Varyantlar:  ham (canlı kural) · btc (seçim r_adj ile) · ham_alt / btc_alt (seçimde yalnız altcoin turları)
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_secim_btc.py [--gun 21]
"""
from __future__ import annotations

import argparse
import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.kaldirac.secim import YONLER, turlar  # noqa: E402

GUN_MS = 86_400_000


def turlar_yonlu(satirlar: list[tuple]) -> list[dict]:
    """etre2.kaldirac.secim.turlar ile AYNI tur mantığı; ek olarak yön (d) ve başlangıç (t0) döner."""
    from etre2.kaldirac.secim import FUNDING_SA, MALIYET, _yakin, zincir_sirala
    coin: dict = {}
    for r in satirlar:
        coin.setdefault(r[2], []).append(r)
    out = []
    for c, L in coin.items():
        tur = None
        bek = None                      # 28 Kas: süreklilik denetimi (canlı secim.turlar ile aynı; arşiv deliği olan tur atılır)
        for ts, _, _, px, sz, yon, sp in zincir_sirala(L):
            sz = sz if yon == "B" else -sz
            sp = sp or 0.0
            kopuk = bek is not None and not _yakin(sp, bek)
            bek = sp + sz
            if abs(sp) < 1e-9 or abs(sp) <= 1e-4 * abs(sz):
                tur = {"c": c, "t0": ts, "d": 1 if sz > 0 else -1, "p0": px, "xn": 0.0, "xs": 0.0}
                continue
            if kopuk:
                tur = None
            if tur is None:
                continue
            if sp * tur["d"] < 0:
                tur = None
                continue
            if sz * tur["d"] < 0:
                k = min(abs(sz), abs(sp))
                tur["xn"] += k * px
                tur["xs"] += k
                son = sp + sz
                if abs(son) <= 1e-5 * abs(sp) or son * tur["d"] < 0:
                    h = (ts - tur["t0"]) / 3_600_000
                    r = tur["d"] * (tur["xn"] / tur["xs"] / tur["p0"] - 1) - MALIYET - tur["d"] * FUNDING_SA * h
                    out.append({"c": c, "t0": tur["t0"], "t1": ts, "h": h, "r": r, "d": tur["d"]})
                    tur = None
    return out


def btc_mum(bas_ms: int, son_ms: int) -> tuple[list[int], list[float]]:
    ts, px = [], []
    t = bas_ms
    while t < son_ms:
        govde = json.dumps({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1h", "startTime": t,
                                                               "endTime": min(son_ms, t + 4000 * 3_600_000)}}).encode()
        r = urllib.request.Request("https://api.hyperliquid.xyz/info", data=govde, headers={"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(r, timeout=30))
        if not d:
            break
        for m in d:
            ts.append(int(m["t"]))
            px.append(float(m["c"]))
        t = int(d[-1]["t"]) + 3_600_000
    return ts, px


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=21, help="kaç gün ileri test")
    a = ap.parse_args()
    A = Ayar(KOK / "settings.json")
    k = A["kaldirac"]
    pen = float(k["secim_gun"])
    n_min, hold, esik = int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]), float(k["secim_min_ort"])
    haric = set(k["secim_haric"])
    simdi = int(time.time() * 1000)
    bas = simdi - int((a.gun + pen + 1) * GUN_MS)
    print(f"kurallar: pencere {pen:g} g · en az {n_min} tur · medyan tutma ≥ {hold:g} sa · ort > %{esik * 100:g} · hariç {sorted(haric)}")

    bts, bpx = btc_mum(bas - GUN_MS, simdi)
    print(f"BTC mumları: {len(bts)} saat")

    def btc(t_ms: int) -> float | None:
        i = bisect.bisect_right(bts, t_ms) - 1
        return bpx[i] if 0 <= i < len(bpx) else None

    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    adres = [r[0].lower() for r in c.execute("SELECT kimlik FROM trader WHERE taraf='kaldirac' AND durum IN"
                                              " ('izleniyor','aday','oda','deneme','elendi') AND kimlik IS NOT NULL")]
    c.close()
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    T: dict[str, list[dict]] = {}
    t0 = time.time()
    for i, ad in enumerate(adres):
        rows = ar.execute(f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
                          " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'", (ad, bas, *YONLER)).fetchall()
        tt = turlar_yonlu([tuple(x) for x in rows])
        assert len(tt) == len(turlar([tuple(x) for x in rows]))          # canlı tur mantığıyla aynı sayı
        for x in tt:
            b0, b1 = btc(x["t0"]), btc(x["t1"])
            x["b"] = (b1 / b0 - 1) if b0 and b1 else None
        T[ad] = tt
        if i % 200 == 0:
            print(f"  {i}/{len(adres)} trader okundu ({time.time() - t0:.0f} sn)", flush=True)
    ar.close()
    return devam(T, simdi, pen, n_min, hold, esik, haric, a.gun)


def devam(T, simdi, pen, n_min, hold, esik, haric, gun) -> int:
    for tt in T.values():
        for x in tt:
            d = x.get("d")
            x["adj"] = None if x["b"] is None or d is None else x["r"] - d * x["b"]
    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731

    def secilir(tt: list[dict], deger: str, alt: bool) -> bool:
        L = [x for x in tt if (not alt or x["c"] not in haric) and x.get(deger) is not None]
        if len(L) < n_min:
            return False
        return st.median(x["h"] for x in L) >= hold and st.fmean(kir(x[deger]) for x in L) > esik

    V = {"ham": ("r", False), "btc": ("adj", False), "ham_alt": ("r", True), "btc_alt": ("adj", True)}
    sonuc = {v: [] for v in V}
    say = {v: [] for v in V}
    secimler: dict = {}
    ilk_gun = simdi - gun * GUN_MS
    for g in range(gun):
        G0 = ilk_gun + g * GUN_MS
        G1 = G0 + GUN_MS
        for v, (deger, alt) in V.items():
            sec = [ad for ad, tt in T.items() if secilir([x for x in tt if G0 - pen * GUN_MS <= x["t1"] < G0], deger, alt)]
            say[v].append(len(sec))
            secimler.setdefault(g, {})[v] = set(sec)
            for ad in sec:
                for x in T[ad]:
                    if G0 <= x["t0"] < G1 and x["c"] not in haric and x.get("adj") is not None:
                        sonuc[v].append({"r": kir(x["r"]), "adj": kir(x["adj"]), "c": x["c"], "t": x["t0"], "d": x["d"], "g": g})
    # 21 Kas: fark doğrudan — yalnız birinde seçili trader'ların ertesi gün turları (ortak trader'lar farkı sulandırır)
    print("\nFARK (çıkan / giren trader'lar):")
    for v1, v2 in (("ham", "btc"), ("ham_alt", "btc_alt")):
        for ad_, kume in ((f"yalnız {v1} (çıkanlar)", lambda g: secimler[g][v1] - secimler[g][v2]),
                          (f"yalnız {v2} (girenler)", lambda g: secimler[g][v2] - secimler[g][v1]),
                          ("ikisinde de", lambda g: secimler[g][v1] & secimler[g][v2])):
            L = []
            for g in range(gun):
                G0 = ilk_gun + g * GUN_MS
                for ad in kume(g):
                    L += [{"r": kir(x["r"]), "adj": kir(x["adj"]), "c": x["c"], "g": g} for x in T[ad]
                          if G0 <= x["t0"] < G0 + GUN_MS and x["c"] not in haric and x.get("adj") is not None]
            if not L:
                print(f"  {ad_:26s} veri yok")
                continue
            h = [x["adj"] for x in L if x["g"] < gun // 2]
            h2 = [x["adj"] for x in L if x["g"] >= gun // 2]
            grp: dict = {}
            for x in L:
                grp.setdefault(x["c"], []).append(x["adj"])
            ks = list(grp)
            bs = []
            for _ in range(1000):
                q = [y for kk in random.choices(ks, k=len(ks)) for y in grp[kk]]
                bs.append(st.fmean(q) * 100)
            bs.sort()
            print(f"  {ad_:26s} tur {len(L):5d} coin {len(ks):3d} · ham {st.fmean(x['r'] for x in L) * 100:+.3f} · arın "
                  f"{st.fmean(x['adj'] for x in L) * 100:+.3f} (H1 {st.fmean(h) * 100 if h else float('nan'):+.3f} / H2 "
                  f"{st.fmean(h2) * 100 if h2 else float('nan'):+.3f}) GA[{bs[25]:+.3f}, {bs[975]:+.3f}]")
    print(f"\nİLERİ TEST · {gun} gün · sonuç = seçilen trader'ların ertesi gün açtığı altcoin turları (±%10 kırpık, kaldıraçsız)")
    print(f"{'varyant':9s} {'seçili/gün':>10s} {'tur':>6s} {'coin':>5s} | {'ham ort':>8s} {'H1':>7s} {'H2':>7s} | {'BTC-arın':>8s} {'H1':>7s} {'H2':>7s}"
          f" {'GA(arın)':>17s} | long n/ort · short n/ort (arın)")
    for v in V:
        L = sonuc[v]
        if not L:
            print(v, "veri yok")
            continue
        h = [x for x in L if x["g"] < gun // 2]
        h2 = [x for x in L if x["g"] >= gun // 2]
        m = lambda xs, k: st.fmean(x[k] for x in xs) * 100 if xs else float("nan")  # noqa: E731
        grp: dict = {}
        for x in L:
            grp.setdefault(x["c"], []).append(x["adj"])
        ks = list(grp)
        bs = []
        for _ in range(1000):
            s = [y for kk in random.choices(ks, k=len(ks)) for y in grp[kk]]
            bs.append(st.fmean(s) * 100)
        bs.sort()
        lo = [x for x in L if x["d"] > 0]
        sh = [x for x in L if x["d"] < 0]
        print(f"{v:9s} {st.fmean(say[v]):10.1f} {len(L):6d} {len(ks):5d} | {m(L, 'r'):+8.3f} {m(h, 'r'):+7.3f} {m(h2, 'r'):+7.3f} |"
              f" {m(L, 'adj'):+8.3f} {m(h, 'adj'):+7.3f} {m(h2, 'adj'):+7.3f} [{bs[25]:+.3f}, {bs[975]:+.3f}] |"
              f" L {len(lo)}/{m(lo, 'adj'):+.2f} · S {len(sh)}/{m(sh, 'adj'):+.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
