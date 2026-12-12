"""Kaldıraç ÇIKIŞ KURALI IZGARASI (6 Ara; kullanıcı: "en kârlı ve optimize çıkış kurallarını araştır"). Salt okunur.

Örneklem: olcum_zaman_stopu ile AYNI — son --gun günde, o günün bilgisiyle (ileriye dönük) SEÇİLEN trader'ların açtığı altcoin
turları (hâlâ açık olanlar dahil: hayatta kalma yanlılığı yok). Fiyat yolu HL 15 dk mumları (mum içi dip / tepe).
Her tur için ızgaradaki her çıkış kuralı çalıştırılır; kaldıraçsız fiyat getirisi, maliyet 0,11 % (+ piyasa emriyle çıkışta 0,4 %).

Kural boyutları:
  T  trader kapatınca çık (evet / hayır)       S  fiyat stopu (%)            P  sabit kâr al (%, limit emir: kayma yok)
  Z  iz süren stop: kâr A %'yi görünce zirvedeki kârın G payı geri verilirse çık   H  X saatte hâlâ zarardaysa çık
  Hepsinde 48 sa üst sınır. Aynı mumda stop ve kâr al ikisi de değerse STOP sayılır (kötümser).
Seçim yanlılığına karşı: ızgara ZAMANCA ikiye bölünür; 1. yarıda en iyi seçilen kuralın 2. yarıdaki sonucu ve sırası yazılır;
ayrıca iki yarıda da ilk 10 %'te kalan kurallar (kararlı) ve canlıya yakın tabana göre coin kümeli GA.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_cikis_izgara.py [--gun 28]"""
from __future__ import annotations

import argparse
import bisect
import itertools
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
from olcum_zaman_stopu import acik_turlar, mumlar, MUM_MS, STOP_KAYMA  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.kaldirac.secim import MALIYET, YONLER  # noqa: E402

GUN_MS, SA_MS = 86_400_000, 3_600_000
MAKS_SA = 48.0
YOK = None


def ornek_kur(gun: int) -> tuple[list[dict], dict]:
    A = Ayar(KOK / "settings.json")
    k = A["kaldirac"]
    pen, n_min, hold, esik = float(k["secim_gun"]), int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]), float(k["secim_min_ort"])
    haric = set(k["secim_haric"])
    simdi = int(time.time() * 1000)
    bas = simdi - int((gun + pen + 1) * GUN_MS)
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    eklenme = {r[0].lower(): (r[1] or 0) * 1000 for r in c.execute(
        "SELECT kimlik, eklenme_ts FROM trader WHERE taraf='kaldirac' AND kimlik IS NOT NULL")}
    c.close()
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    T, ACIK, ilk_px = {}, {}, {}
    for ad in eklenme:
        rows = ar.execute(f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
                          " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'", (ad, bas, *YONLER)).fetchall()
        rows = [tuple(x) for x in rows]
        T[ad] = turlar_yonlu(rows)
        ACIK[ad] = acik_turlar(rows, simdi)
        for ts, _, coin, px, sz, yon, sp in rows:
            if abs(sp or 0) < 1e-9:
                ilk_px[(ad, coin, ts)] = px
    ar.close()
    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731

    def secilir(tt):
        return len(tt) >= n_min and st.median(x["h"] for x in tt) >= hold and st.fmean(kir(x["r"]) for x in tt) > esik

    ilk_gun = simdi - gun * GUN_MS
    ornek = []
    for g in range(gun):
        G0 = ilk_gun + g * GUN_MS
        for ad, tt in T.items():
            if not secilir([x for x in tt if G0 - pen * GUN_MS <= x["t1"] < G0]):
                continue
            for x in tt + ACIK.get(ad, []):
                if (G0 <= x["t0"] < G0 + GUN_MS and x["c"] not in haric and ilk_px.get((ad, x["c"], x["t0"]))
                        and x["t0"] >= eklenme.get(ad, 0)):
                    ornek.append({**x, "ad": ad, "p0": ilk_px[(ad, x["c"], x["t0"])], "g": g})
    M = {}
    for coin in sorted({x["c"] for x in ornek}):
        M[coin] = mumlar(coin, bas, simdi)
        time.sleep(0.15)
    # yol: [(saat, kapanış getirisi, en kötü, en iyi)] — 48 sa'e kadar (trader çıkışından sonrası da: T=hayır kuralları için)
    out = []
    for x in ornek:
        ts, px, hi, lo = M.get(x["c"], ([], [], [], []))
        i = bisect.bisect_right(ts, x["t0"])
        son = min(x["t0"] + int(MAKS_SA * SA_MS), simdi)
        Y = []
        while i < len(ts) and ts[i] + MUM_MS <= son:
            d = x["d"]
            kotu = d * ((lo[i] if d > 0 else hi[i]) / x["p0"] - 1)
            iyi = d * ((hi[i] if d > 0 else lo[i]) / x["p0"] - 1)
            Y.append(((ts[i] + MUM_MS - x["t0"]) / SA_MS, d * (px[i] / x["p0"] - 1), kotu, iyi))
            i += 1
        if not Y:
            continue
        x["Y"] = Y
        x["th"] = None if x.get("acik") else x["h"]           # trader çıkış saati
        x["tr"] = None if x.get("acik") else (x["r"] or 0.0) + MALIYET   # ücret öncesi trader çıkış getirisi
        out.append(x)
    out.sort(key=lambda x: x["t0"])
    return out, {"stop_canli": float(k["secim_stop_fiyat_pct"])}


def coin_maks() -> dict:
    """HL coin başına en yüksek kaldıraç (meta)."""
    import httpx
    j = httpx.post("https://api.hyperliquid.xyz/info", json={"type": "meta"}, timeout=30).json()
    return {u["name"]: float(u.get("maxLeverage") or 20) for u in j.get("universe", [])}


BIZIM_LEV = 4.0
BORSA_STOP_PAY = 0.8       # borsa yedek stopu likidasyon mesafesinin en çok %80'i (masa._bs_tetik)


def smax_ata(ornek: list[dict], maks: dict) -> None:
    """6 Ara (danışman): 4x izole teminatta 'stop yok' YOK — likidasyon mesafesi 1/lev − 1/(2·maks); borsa yedek stopu onun %80'inde
    durur. Her tura gerçekçi en geniş stop atanır; 'stop yok' kuralı bu yedek stopla çalışır (tasfiye olmaz, yedek stop çalışır)."""
    for x in ornek:
        m = maks.get(x["c"], 20.0)
        lev = max(1.0, min(BIZIM_LEV, m - 1))
        x["smax"] = BORSA_STOP_PAY * (1 / lev - 1 / (2 * m))


def calistir_h(x: dict, T: bool, S, P, Z, H) -> tuple[float, float]:
    S = x.get("smax", 9.0) if S is None else min(S, x.get("smax", 9.0))
    zirve = 0.0
    for h, r, kotu, iyi in x["Y"]:
        if T and x["th"] is not None and h >= x["th"]:
            return x["tr"] - MALIYET, x["th"]
        if S is not None and kotu <= -S:
            return -S - STOP_KAYMA - MALIYET, h
        if Z is not None and zirve >= Z[0] and kotu <= zirve * (1 - Z[1]):
            return zirve * (1 - Z[1]) - STOP_KAYMA - MALIYET, h
        if P is not None and iyi >= P:
            return P - MALIYET, h
        zirve = max(zirve, iyi)
        if H is not None and h >= H and r < 0:
            return r - STOP_KAYMA - MALIYET, h
    return x["Y"][-1][1] - MALIYET, x["Y"][-1][0]   # 48 sa doldu ya da hâlâ açık (güncel fiyat)


def calistir(x: dict, T: bool, S, P, Z, H) -> float:
    return calistir_h(x, T, S, P, Z, H)[0]


def ga_fark(ornek, a, b, n=1000):
    grp: dict = {}
    for x, u, v in zip(ornek, a, b):
        grp.setdefault(x["c"], []).append(u - v)
    ks = list(grp)
    bs = sorted(st.fmean([y for kk in random.choices(ks, k=len(ks)) for y in grp[kk]]) for _ in range(n))
    return bs[int(n * 0.025)], bs[int(n * 0.975)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=28)
    ap.add_argument("--onbellek", default="", help="örneklemi bu pickle dosyasına yaz / oradan oku (mum indirmeyi atlar)")
    a = ap.parse_args()
    t0 = time.time()
    import json
    if a.onbellek and Path(a.onbellek).exists():           # kendi yazdığımız JSON önbelleği (yalnız veri)
        ornek, bilgi = json.loads(Path(a.onbellek).read_text())
    else:
        ornek, bilgi = ornek_kur(a.gun)
        if a.onbellek:
            Path(a.onbellek).write_text(json.dumps([ornek, bilgi]))
    smax_ata(ornek, coin_maks())
    yari = len(ornek) // 2
    print(f"örneklem: {len(ornek)} tur · {len({x['c'] for x in ornek})} coin · {len({x['ad'] for x in ornek})} trader · {a.gun} gün "
          f"(hâlâ açık {sum(1 for x in ornek if x.get('acik'))}) · yarı sınırı {time.strftime('%d.%m %H:%M', time.localtime(ornek[yari]['t0'] / 1000))}")
    IZ = list(itertools.product(
        (True, False),
        (0.04, 0.06, 0.08, 0.10, 0.15, YOK),
        (YOK, 0.04, 0.08, 0.15),
        (YOK, (0.03, 0.5), (0.05, 0.4), (0.08, 0.5)),
        (YOK, 12.0),
    ))
    R = {}
    for kural in IZ:
        v = [calistir(x, *kural) for x in ornek]
        R[kural] = v

    def ad(k):
        T, S, P, Z, H = k
        return (f"{'trader' if T else 'kendi '} stop {'yok' if S is None else f'%{S * 100:g}':5s} kâr {'yok' if P is None else f'%{P * 100:g}':4s} "
                f"iz {'yok    ' if Z is None else f'%{Z[0] * 100:g}/{Z[1] * 100:g}%'} {'zaman yok' if H is None else f'{H:g}sa zarar'}")

    # 6 Ara (danışman): taban canlı kurala yakın olmalı — canlıda trader çıkışı + %6 (≥5x trader) / %10 (3x) fiyat stopu.
    # Trader kaldıracı hl_dolum'da yok: iki taban da hesaplanır, kıyasta İYİ olanı (aday için zor olanı) taban alınır.
    t6, t10 = (True, 0.06, YOK, YOK, YOK), (True, 0.10, YOK, YOK, YOK)
    for tk in (t6, t10):
        print(f"  taban adayı {ad(tk)}: ort {st.fmean(R[tk]) * 100:+.3f}% · H1 {st.fmean(R[tk][:yari]) * 100:+.3f} · H2 {st.fmean(R[tk][yari:]) * 100:+.3f}")
    taban_k = max((t6, t10), key=lambda tk: st.fmean(R[tk]))
    tb = R[taban_k]
    ozet = []
    for k, v in R.items():
        s = sorted(v)
        ozet.append((k, st.fmean(v), st.fmean(v[:yari]), st.fmean(v[yari:]), st.fmean(s[:-3])))
    h1 = sorted(ozet, key=lambda z: -z[2])
    h2s = {z[0]: i for i, z in enumerate(sorted(ozet, key=lambda z: -z[3]))}
    print(f"\nTABAN ({ad(taban_k)}; 'stop yok' = borsa yedek stopu, likidasyonun %80'i, 4x): ort {st.fmean(tb) * 100:+.3f}% · "
          f"H1 {st.fmean(tb[:yari]) * 100:+.3f} · H2 {st.fmean(tb[yari:]) * 100:+.3f}")
    print(f"\nİLERİYE DÖNÜK: 1. yarıda en iyi 5 kural -> 2. yarıdaki sonucu (2. yarı sırası / {len(ozet)})")
    for z in h1[:5]:
        print(f"  {ad(z[0])}  H1 {z[2] * 100:+.3f}% -> H2 {z[3] * 100:+.3f}% (sıra {h2s[z[0]] + 1})")
    ust = max(1, len(ozet) // 10)
    h1s = {z[0]: i for i, z in enumerate(h1)}
    kararli = [z for z in ozet if h1s[z[0]] < ust and h2s[z[0]] < ust]
    print(f"\nKARARLI (iki yarıda da ilk %10): {len(kararli)} kural — tabana fark, coin kümeli %95 GA")
    for z in sorted(kararli, key=lambda z: -z[1])[:12]:
        lo, hi = ga_fark(ornek, R[z[0]], tb)
        print(f"  {ad(z[0])}  ort {z[1] * 100:+.3f}% (H1 {z[2] * 100:+.3f} / H2 {z[3] * 100:+.3f}; en iyi 3 hariç {z[4] * 100:+.3f})"
              f"  tabana fark {(z[1] - st.fmean(tb)) * 100:+.3f} GA[{lo * 100:+.3f}, {hi * 100:+.3f}]")
    print("\nBOYUT ETKİSİ (öteki boyutlar üstünden ortalama; H1 / H2)")
    for i, isim in enumerate(("trader çıkışı", "stop", "kâr al", "iz süren", "zaman")):
        grp: dict = {}
        for z in ozet:
            grp.setdefault(z[0][i], []).append(z)
        satir = []
        for deg, L in grp.items():
            e = ("evet" if deg else "hayır") if i == 0 else "yok" if deg is None else (f"%{deg[0] * 100:g}/{deg[1] * 100:g}%" if i == 3 else f"{deg:g}sa" if i == 4 else f"%{deg * 100:g}")
            satir.append(f"{e} {st.fmean(z[2] for z in L) * 100:+.2f}/{st.fmean(z[3] for z in L) * 100:+.2f}")
        print(f"  {isim:14s} " + " · ".join(satir))
    # 6 Ara: piyasa yönü denetimi — "tut" kurallarının üstünlüğü düşen piyasada short'ların kendiliğinden kazanmasından mı?
    print("\nPİYASA YÖNÜ DENETİMİ (long / short ayrı; hafta hafta)")
    secilen = [taban_k] + [z[0] for z in sorted(kararli, key=lambda z: -z[1])[:3]]
    haftalar = sorted({int((x["t0"] - ornek[0]["t0"]) // (7 * GUN_MS)) for x in ornek})
    for k in secilen:
        v = R[k]
        L = [u for x, u in zip(ornek, v) if x["d"] > 0]
        S = [u for x, u in zip(ornek, v) if x["d"] < 0]
        hf = []
        for w in haftalar:
            vw = [u for x, u in zip(ornek, v) if int((x["t0"] - ornek[0]["t0"]) // (7 * GUN_MS)) == w]
            hf.append(f"{st.fmean(vw) * 100:+.2f}")
        print(f"  {ad(k)}  long n{len(L)} {st.fmean(L) * 100:+.2f}% · short n{len(S)} {st.fmean(S) * 100:+.2f}% · haftalar {' / '.join(hf)}")
    # 6 Ara (danışman): KAPASİTE — uzun tutan kural pozisyon sınırını (15) doldurur, yeni sinyaller reddedilir. Zaman sırasıyla
    # canlı gibi: aynı anda en çok 15 açık; dolu iken gelen tur ALINMAZ. Kabul edilen turların ortalaması (iki yarı) yazılır.
    import heapq
    print("\nKAPASİTE (aynı anda en çok 15 açık; dolu iken gelen tur atlanır)")
    for k in secilen:
        acik: list = []
        alinan = []
        for i, x in enumerate(ornek):
            t = x["t0"]
            while acik and acik[0] <= t:
                heapq.heappop(acik)
            if len(acik) >= 15:
                continue
            r, h = calistir_h(x, *k)
            heapq.heappush(acik, t + h * SA_MS)
            alinan.append((i, r))
        v = [r for _, r in alinan]
        a1 = [r for i, r in alinan if i < yari]
        a2 = [r for i, r in alinan if i >= yari]
        print(f"  {ad(k)}  alınan {len(v)}/{len(ornek)} · ort {st.fmean(v) * 100:+.3f}% (H1 {st.fmean(a1) * 100:+.3f} / H2 {st.fmean(a2) * 100:+.3f})"
              f" · toplam {sum(v) * 100:+.1f} puan")
    print(f"\n({len(R)} kural, {time.time() - t0:.0f} sn)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
