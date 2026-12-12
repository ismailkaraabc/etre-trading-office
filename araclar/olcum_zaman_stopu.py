"""Kaldıraç: "X saatte zarardaysa çık" kuralı canlı kurala bir şey katar mı? Salt okunur. 21 Kas (kullanıcı: "Evet, ölç").

Örneklem: son --gun günde, o günün bilgisiyle SEÇİLEN trader'ların (canlı secim kuralı, ileriye dönük) açtığı altcoin turları.
Her tur için saatlik fiyat yolu (HL 1 sa mum kapanışı) üstünde:
  canlı kural  : trader kapatınca çık · fiyat %secim_stop_fiyat_pct aleyhe -> stop · secim_maks_saat dolunca çık
  varyant X/e  : + X. saatte açık getiri < e ise çık
Giriş = tur başlangıcından 90 sn sonraki ilk mumun AÇILIŞI yerine tur giriş fiyatı (giriş gecikmesi ölçüldü: ~−%0,02, ihmal);
çıkış maliyeti iki kuralda aynı (0,11 %) -> fark yalnız çıkış zamanından. Kaldıraçsız fiyat getirisi.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_zaman_stopu.py [--gun 21]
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
sys.path.insert(0, str(KOK / "araclar"))

from olcum_secim_btc import turlar_yonlu  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.kaldirac.secim import MALIYET, YONLER  # noqa: E402

GUN_MS, SA_MS = 86_400_000, 3_600_000
MUM, MUM_MS = "15m", 900_000        # 23 Kas (Neon S18): 1 sa mum giriş saatini atlıyor, <2 sa'lik hızlı stopları görmüyordu
STOP_KAYMA = 0.004                  # stop emrinin piyasa kayması (önceden 0)


def mumlar(coin: str, bas: int, son: int) -> tuple[list[int], list[float]]:
    govde = json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": MUM, "startTime": bas, "endTime": son}}).encode()
    r = urllib.request.Request("https://api.hyperliquid.xyz/info", data=govde, headers={"Content-Type": "application/json"})
    for deneme in range(3):
        try:
            d = json.load(urllib.request.urlopen(r, timeout=30))
            return [int(m["t"]) for m in d], [float(m["c"]) for m in d], [float(m["h"]) for m in d], [float(m["l"]) for m in d]
        except Exception:  # noqa: BLE001
            time.sleep(1.5 * (deneme + 1))
    return [], [], [], []


def acik_turlar(satirlar: list[tuple], simdi: int) -> list[dict]:
    """23 Kas: trader'ın HÂLÂ AÇIK turları (turlar_yonlu yalnız kapananları verir -> hayatta kalma yanlılığı: zararda taşınan
    pozisyonlar örneklemde yoktu, geniş stop olduğundan iyi görünürdü). Aynı tur mantığı; sonunda kapanmamış kalan tur."""
    coin: dict = {}
    for r in satirlar:
        coin.setdefault(r[2], []).append(r)
    out = []
    from etre2.kaldirac.secim import _yakin, zincir_sirala
    for c, L in coin.items():
        tur = None
        bek = None                      # 28 Kas: süreklilik denetimi (arşiv deliğinden sonra "açık" sanılan tur sayılmaz)
        for ts, _, _, px, sz, yon, sp in zincir_sirala(L):
            sz = sz if yon == "B" else -sz
            sp = sp or 0.0
            kopuk = bek is not None and not _yakin(sp, bek)
            bek = sp + sz
            if abs(sp) < 1e-9 or abs(sp) <= 1e-4 * abs(sz):
                tur = {"c": c, "t0": ts, "d": 1 if sz > 0 else -1}
                continue
            if kopuk:
                tur = None
            if tur is None:
                continue
            if sp * tur["d"] < 0:
                tur = None
                continue
            if sz * tur["d"] < 0:
                son = sp + sz
                if abs(son) <= 1e-5 * abs(sp) or son * tur["d"] < 0:
                    tur = None
        if tur:
            out.append({**tur, "t1": simdi, "h": (simdi - tur["t0"]) / 3_600_000, "r": None, "acik": True})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=21)
    a = ap.parse_args()
    A = Ayar(KOK / "settings.json")
    k = A["kaldirac"]
    pen, n_min, hold, esik = float(k["secim_gun"]), int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]), float(k["secim_min_ort"])
    haric = set(k["secim_haric"])
    stop = float(k["secim_stop_fiyat_pct"]) / 100
    maks = float(k["secim_maks_saat"])
    simdi = int(time.time() * 1000)
    bas = simdi - int((a.gun + pen + 1) * GUN_MS)
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    # 23 Kas (Neon S18): yalnız BUGÜN izlenenler alınıyordu (hayatta kalma) -> çıkarılanlar dahil bütün kaldıraç trader'ları;
    # geriye dolgu: bir trader'ın SONUÇ turları yalnız eklendiği andan sonra sayılır (seçim geçmişi dolgu kullanabilir, canlı gibi).
    eklenme = {r[0].lower(): (r[1] or 0) * 1000 for r in c.execute(
        "SELECT kimlik, eklenme_ts FROM trader WHERE taraf='kaldirac' AND kimlik IS NOT NULL")}
    adres = list(eklenme)
    c.close()
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    T: dict = {}
    ACIK: dict = {}
    ilk_px: dict = {}
    for ad in adres:
        rows = ar.execute(f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
                          " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'", (ad, bas, *YONLER)).fetchall()
        T[ad] = turlar_yonlu([tuple(x) for x in rows])
        ACIK[ad] = acik_turlar([tuple(x) for x in rows], simdi)
        for ts, _, coin, px, sz, yon, sp in rows:
            if abs(sp or 0) < 1e-9:
                ilk_px[(ad, coin, ts)] = px
    ar.close()
    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731

    def secilir(tt):
        if len(tt) < n_min:
            return False
        return st.median(x["h"] for x in tt) >= hold and st.fmean(kir(x["r"]) for x in tt) > esik

    ilk_gun = simdi - a.gun * GUN_MS
    ornek = []
    for g in range(a.gun):
        G0 = ilk_gun + g * GUN_MS
        for ad, tt in T.items():
            if not secilir([x for x in tt if G0 - pen * GUN_MS <= x["t1"] < G0]):
                continue
            for x in tt + ACIK.get(ad, []):          # açık turlar dahil (48 sa'i dolmamış olan güncel fiyattan değerlenir)
                if (G0 <= x["t0"] < G0 + GUN_MS and x["c"] not in haric and ilk_px.get((ad, x["c"], x["t0"]))
                        and x["t0"] >= eklenme.get(ad, 0)):
                    ornek.append({**x, "ad": ad, "p0": ilk_px[(ad, x["c"], x["t0"])], "g": g})
    print(f"(hâlâ açık, 48 sa'i dolmuş tur: {sum(1 for x in ornek if x.get('acik'))})")
    print(f"seçili trader turu: {len(ornek)} · {len({x['c'] for x in ornek})} coin · {a.gun} gün")
    M: dict = {}
    for i, coin in enumerate(sorted({x["c"] for x in ornek})):
        M[coin] = mumlar(coin, bas, simdi)
        time.sleep(0.15)
    print(f"mum alındı: {sum(1 for v in M.values() if v[0])} coin")

    def yol(x):
        ts, px, hi, lo = M.get(x["c"], ([], [], [], []))
        i = bisect.bisect_right(ts, x["t0"])          # tur başladıktan sonraki ilk saat kapanışları
        son = min(x["t1"], x["t0"] + int(maks * SA_MS))
        out = []
        while i < len(ts) and ts[i] + MUM_MS <= son:   # mum kapanışı
            # 23 Kas: en kötü an (long: mum dibi, short: mum tepesi) — stop mum içinde de tetiklenir
            kotu = x["d"] * ((lo[i] if x["d"] > 0 else hi[i]) / x["p0"] - 1)
            out.append(((ts[i] + MUM_MS - x["t0"]) / SA_MS, x["d"] * (px[i] / x["p0"] - 1), kotu))
            i += 1
        return out

    def calistir(x, X=None, e=0.0, stop=stop):
        """Döner (getiri, neden). Canlı kural + isteğe bağlı X. saatte zarardaysa çık."""
        trader_r = (x["r"] or 0.0) + MALIYET           # ücret öncesi trader çıkış getirisi (açık turda kullanılmaz: h ≥ maks)
        for h, r, kotu in yol(x):
            if kotu <= -stop:
                return -stop - STOP_KAYMA - MALIYET, "stop"
            if X is not None and h >= X and r < e:
                return r - MALIYET, "zaman"
        if x["h"] >= maks or x.get("acik"):          # 48 sa doldu ya da hâlâ açık (güncel fiyattan)
            Y = yol(x)
            return (Y[-1][1] if Y else (trader_r if not x.get("acik") else 0.0)) - MALIYET, "maks" if x["h"] >= maks else "acik"
        return trader_r - MALIYET, "trader"

    ornek.sort(key=lambda x: x["t0"])
    yari = len(ornek) // 2
    taban = [calistir(x)[0] for x in ornek]
    print(f"\ncanlı kural (trader / %{stop * 100:g} stop / {maks:g} sa): ort {st.fmean(taban) * 100:+.3f}% · "
          f"H1 {st.fmean(taban[:yari]) * 100:+.3f} · H2 {st.fmean(taban[yari:]) * 100:+.3f} · n {len(taban)}")
    print("varyant (X sa, eşik)   ort       fark    H1 fark  H2 fark  tetiklenen  tetiklenenlerde: kural ↔ canlı   GA(fark, coin kümeli)")
    for X in (6, 12, 24, 36):
        for e in (0.0, -0.02, -0.05):
            v = [calistir(x, X, e) for x in ornek]
            fark = [vv[0] - t for vv, t in zip(v, taban)]
            tet = [i for i, vv in enumerate(v) if vv[1] == "zaman"]
            grp: dict = {}
            for i, f in enumerate(fark):
                grp.setdefault(ornek[i]["c"], []).append(f)
            ks = list(grp)
            bs = sorted(st.fmean([y for kk in random.choices(ks, k=len(ks)) for y in grp[kk]]) for _ in range(1000))
            print(f"  {X:2d} sa, e {e * 100:+4.0f}%  {st.fmean(vv[0] for vv in v) * 100:+.3f}%  {st.fmean(fark) * 100:+.3f}  "
                  f"{st.fmean(fark[:yari]) * 100:+.3f}   {st.fmean(fark[yari:]) * 100:+.3f}   {len(tet):5d}     "
                  f"{(st.fmean(v[i][0] for i in tet) * 100 if tet else 0):+.2f}% ↔ {(st.fmean(taban[i] for i in tet) * 100 if tet else 0):+.2f}%"
                  f"   [{bs[25] * 100:+.3f}, {bs[975] * 100:+.3f}]")
    # 23 Kas (kullanıcı: sistemi incele; stop çıkışları n12 −16 $): stop genişliği — mum içi dip/tepe ile
    son3 = [i for i, x in enumerate(ornek) if x["t0"] >= simdi - 3 * GUN_MS]
    print()
    print("STOP GENİŞLİĞİ (trader kapatınca / stop / 48 sa; stop mum içi en kötü fiyattan)")
    print("  stop      ort      H1      H2   stop olan   son 3 gün ort (n%d)   GA(canlıya fark)" % len(son3))
    t10 = [calistir(x, stop=0.10)[0] for x in ornek]      # karşılaştırma tabanı: %10
    for sp in (0.05, 0.075, 0.10, 0.15, 0.20, 0.30, 9.0):
        v = [calistir(x, stop=sp) for x in ornek]
        fark = [vv[0] - t for vv, t in zip(v, t10)]
        grp = {}
        for i, f in enumerate(fark):
            grp.setdefault(ornek[i]["c"], []).append(f)
        ks = list(grp)
        bs = sorted(st.fmean([y for kk in random.choices(ks, k=len(ks)) for y in grp[kk]]) for _ in range(1000))
        print(f"  {('yok' if sp > 1 else f'%{sp * 100:g}'):6s} {st.fmean(vv[0] for vv in v) * 100:+.3f}% {st.fmean(vv[0] for vv in v[:yari]) * 100:+.3f} "
              f"{st.fmean(vv[0] for vv in v[yari:]) * 100:+.3f}   {sum(1 for vv in v if vv[1] == 'stop'):5d}      "
              f"{(st.fmean(v[i][0] for i in son3) * 100 if son3 else 0):+.3f}%            [{bs[25] * 100:+.3f}, {bs[975] * 100:+.3f}]"
              f"  en iyi hariç {st.fmean(sorted(vv[0] for vv in v)[:-1]) * 100:+.3f}% · %10'dan farklı sonuç {sum(1 for f in fark if abs(f) > 1e-9)}"
              f" (H1 {sum(fark[:yari]) * 100:+.0f} / H2 {sum(fark[yari:]) * 100:+.0f} puan)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
