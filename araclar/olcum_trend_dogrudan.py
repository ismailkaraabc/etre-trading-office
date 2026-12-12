"""TRADER'SIZ TREND TAKİBİ ölçümü (6 Ara; kullanıcı: "bambaşka düşün, matematikçi / analist / trader gibi"). Salt okunur.

Soru: kopya kenarı yok (31 bin gölgede ayna_saf −%0,3..−%0,5; seçili trader'ın BTC'den arındırılmış getirisi eksi). Kripto vadelilerde
akademik olarak belgelenmiş zaman serisi momentumu (TSMOM: son L saatte yükselen coin'de long, düşende short) HL'de, bizim maliyetimizle
kendi başına para kazandırır mıydı?
Evren: bugün HL'de 24 sa hacmi en yüksek --n coin (hayatta kalma yanlılığı: bugünün likit coinleri; sonuç bu kadar iyimser okunmalı).
Mumlar 1 sa (veri/kal_mum önbelleği). Sinyal t saat kapanışında, pozisyon t -> t+R (R saatte bir yeniden dengeleme), eşit ağırlık
(her coin 1/n), maliyet: yön değişen her coin için 2 × 0,055 % (taker + kayma), fonlama YOK (not: long ağırlıklı dönemde aleyhe).
Kollar ÖNCEDEN sabit (ızgara küçük tutuldu): L ∈ {24, 72, 168, 336} sa × R ∈ {8, 24} sa × {TSMOM, kesitsel (en iyi / en kötü beşte bir)}
+ karşılaştırma: BTC al-tut, hepsi eşit long.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_trend_dogrudan.py [--gun 120] [--n 40]"""
from __future__ import annotations

import argparse
import math
import statistics as st
import sys
import time
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "araclar"))
from olcum_kal_mum import mumlar  # noqa: E402

YARIM_MALIYET = 0.00055


def evren(n: int) -> list[str]:
    for dene in range(8):
        j = httpx.post("https://api.hyperliquid.xyz/info", json={"type": "metaAndAssetCtxs"}, timeout=30).json()
        if isinstance(j, list) and j and j[0]:
            break
        time.sleep(3 + 3 * dene)           # HL hız sınırı
    U, C = j[0]["universe"], j[1]
    L = [(float(c.get("dayNtlVlm") or 0), u["name"]) for u, c in zip(U, C) if not u.get("isDelisted")]
    return [ad for _, ad in sorted(L, reverse=True)[:n]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=120)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--coinler", default="", help="virgüllü liste (evren yerine)")
    ap.add_argument("--maliyet", type=float, default=0.055, help="yön başı maliyet %% (Jupiter takası için ~0,3)")
    ap.add_argument("--spot", action="store_true", help="yalnız long / nakit (açığa satış yok) kolları")
    a = ap.parse_args()
    simdi = time.time()
    bas = simdi - (a.gun + 35) * 86400
    global YARIM_MALIYET
    YARIM_MALIYET = a.maliyet / 100
    coins = a.coinler.split(",") if a.coinler else evren(a.n)
    K = {}
    for c in coins:
        M = mumlar(c, "1h", bas, simdi)
        K[c] = {int(m[0]): m[4] for m in M}
        time.sleep(0.1)
    coins = [c for c in coins if len(K[c]) > 24 * 30]
    # ortak saat ekseni (her coin'in o saatte kapanışı); eksik saat -> o coin o adımda yok
    tum = sorted({t for v in K.values() for t in v})
    tum = [t for t in tum if t >= simdi - a.gun * 86400 - 35 * 86400]
    P = {c: [K[c].get(t) for t in tum] for c in coins}
    bas_i = next(i for i, t in enumerate(tum) if t >= simdi - a.gun * 86400)
    print(f"evren {len(coins)} coin · {a.gun} gün · {len(tum) - bas_i} saat · ilk {time.strftime('%d.%m', time.localtime(tum[bas_i]))}")

    def getiri(c, i, j):
        p0, p1 = P[c][i], P[c][j]
        return None if not p0 or not p1 else p1 / p0 - 1

    def calistir(L: int, R: int, tur: str):
        """Döner: adım getirileri listesi [(t, r)] (portföy, maliyet sonrası)."""
        out = []
        onceki: dict = {}
        i = bas_i
        while i + R < len(tum):
            sk = {}
            for c in coins:
                g = getiri(c, i - L, i) if i - L >= 0 else None
                if g is not None and getiri(c, i, i + R) is not None:
                    sk[c] = g
            if not sk:
                i += R
                continue
            if tur in ("oy", "longduz"):                 # canlı kaldirac/trend.py: 7/14/30 gün çoğunluk oyu
                oy = {}
                for c in sk:
                    s = 0
                    for Lg in (168, 336, 720):
                        g = getiri(c, i - Lg, i) if i - Lg >= 0 else None
                        s += 0 if g is None else (1 if g > 0 else -1)
                    if s:
                        oy[c] = s
                w = {c: ((1 if s > 0 else -1) if tur == "oy" else (1 if s > 0 else 0)) / len(sk) for c, s in oy.items()}
                w = {c: x for c, x in w.items() if x}
            elif tur == "tsmom":
                w = {c: (1 if g > 0 else -1) / len(sk) for c, g in sk.items()}
            elif tur == "kesit":
                s = sorted(sk, key=sk.get)
                q = max(1, len(s) // 5)
                w = {c: -1 / (2 * q) for c in s[:q]} | {c: 1 / (2 * q) for c in s[-q:]}
            elif tur == "long":
                w = {c: 1 / len(sk) for c in sk}
            else:  # btc
                w = {"BTC": 1.0} if "BTC" in sk else {}
            r = sum(wc * getiri(c, i, i + R) for c, wc in w.items())
            devir = sum(abs(w.get(c, 0) - onceki.get(c, 0)) for c in set(w) | set(onceki))
            r -= devir * YARIM_MALIYET
            onceki = w
            out.append((tum[i], r))
            i += R
        return out

    def ozet(ad, A, R):
        r = [x for _, x in A]
        if not r:
            return
        h = len(r) // 2
        top = math.prod(1 + x for x in r) - 1
        gunluk = st.fmean(r) * 24 / R
        sh = (st.fmean(r) / st.pstdev(r) * math.sqrt(24 * 365 / R)) if st.pstdev(r) > 0 else 0
        eq, zirve, dd = 1.0, 1.0, 0.0
        for x in r:
            eq *= 1 + x
            zirve = max(zirve, eq)
            dd = min(dd, eq / zirve - 1)
        h1 = math.prod(1 + x for x in r[:h]) - 1
        h2 = math.prod(1 + x for x in r[h:]) - 1
        print(f"  {ad:26s} toplam {top * 100:+7.1f}% · günlük ort {gunluk * 100:+.3f}% · Sharpe(yıllık) {sh:+.2f} · en büyük düşüş {dd * 100:6.1f}%"
              f" · H1 {h1 * 100:+6.1f}% / H2 {h2 * 100:+6.1f}%")

    print("\nKARŞILAŞTIRMA (kaldıraçsız, 1x)")
    ozet("BTC al-tut", calistir(24, 24, "btc"), 24)
    ozet("hepsi eşit long", calistir(24, 24, "long"), 24)
    for tur in (("longduz",) if a.spot else ("oy", "tsmom", "kesit")):
        print(f"\n{'LONG / NAKİT (7/14/30 gün çoğunluk yükselişte tut, değilse USDC)' if tur == 'longduz' else 'OY (7/14/30 gün çoğunluk; canlı trend.py; L/yok)' if tur == 'oy' else 'TSMOM (yön = son L saatin işareti)' if tur == 'tsmom' else 'KESİTSEL (en güçlü 1/5 long, en zayıf 1/5 short; piyasadan nötr)'}")
        for L in (24, 72, 168, 336):
            for R in (8, 24):
                ozet(f"L {L:3d} sa · R {R:2d} sa", calistir(L, R, tur), R)
    return 0


if __name__ == "__main__":
    sys.exit(main())
