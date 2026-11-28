"""Kaldıraç kopya sonucunun ne kadarı PİYASA yönü, ne kadarı trader seçimi? Kanıt ne kadar sürede birikir? Salt okunur.
24 Kas (kullanıcı: "hiç düşünmediğimiz bir yol düşün").

Soru: masa net long/short taşıyor; işlem sonuçları aynı saatlerde birlikte kazanıp kaybediyor (bağımsız değil). Her işlemin sonucundan
yön × β × piyasa getirisi (BTC ya da ETH+SOL ortalaması, HL 15 dk mum) çıkarılırsa geriye kalan (alfa) ne kadar gürültülü?

ÖLÇÜT (çalıştırmadan önce yazıldı):
  - β yalnız zaman sırasına göre 1. yarıda kestirilir, 2. yarıya uygulanır; rapor 2. yarıdan.
  - "Korunma (hedge) işe yarar" = 2. yarıda GÜNLÜK toplam getirinin standart sapması en az %30 düşer VE ortalama alfa ham ortalamadan
    0,05 puandan fazla düşük değildir. İşlem düzeyi sapma yalnız bilgi.
  - Kâr iddiası YOK: bu ölçüm ortalamayı değil gürültüyü sınar. Kanıt süresi = (1,96 × günlük sapma / günlük ortalama)² gün.
Veri: (A) gerçek kapanan kaldıraç işlemleri (pnl / notional), (B) lab 'canli' kolu gölgeleri (sonuc / kaldıraç = fiyat getirisi),
      BTC ve '#', '@', ':' içeren coinler hariç.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_piyasa_pay.py
"""
from __future__ import annotations

import bisect
import json
import sqlite3
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
MUM_MS = 900_000


def mum(coin: str, bas_ms: int, son_ms: int) -> tuple[list[int], list[float]]:
    ts, px = [], []
    t = bas_ms
    while t < son_ms:
        govde = json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": "15m", "startTime": t,
                                                               "endTime": min(son_ms, t + 4000 * MUM_MS)}}).encode()
        r = urllib.request.Request("https://api.hyperliquid.xyz/info", data=govde, headers={"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(r, timeout=30))
        if not d:
            break
        for m in d:
            ts.append(int(m["t"]) + MUM_MS)   # kapanış anı
            px.append(float(m["c"]))
        t = int(d[-1]["t"]) + MUM_MS
        time.sleep(0.3)
    return ts, px


def fiyat(seri, ts_s: float) -> float | None:
    ts, px = seri
    i = bisect.bisect_right(ts, int(ts_s * 1000)) - 1
    return px[i] if i >= 0 else None


def getiri(seri, t0: float, t1: float) -> float | None:
    a, b = fiyat(seri, t0), fiyat(seri, t1)
    return (b / a - 1) if a and b else None


def beta(r: list[float], m: list[float]) -> float:
    mm, rm = st.fmean(m), st.fmean(r)
    v = sum((x - mm) ** 2 for x in m)
    return sum((x - mm) * (y - rm) for x, y in zip(m, r)) / v if v > 0 else 0.0


def r2(r: list[float], m: list[float]) -> float:
    try:
        return st.correlation(r, m) ** 2
    except st.StatisticsError:
        return 0.0


def gunluk(ts: list[float], x: list[float]) -> list[float]:
    g: dict = {}
    for t, v in zip(ts, x):
        g[int(t // 86400)] = g.get(int(t // 86400), 0.0) + v
    return [g[k] for k in sorted(g)]


def ozet(ad: str, satir: list[tuple], seriler: dict) -> None:
    """satir: (t0, t1, yon(+1/−1), r)"""
    satir = sorted(satir, key=lambda s: s[1])
    print(f"\n=== {ad}: n={len(satir)} ===")
    if len(satir) < 30:
        print("  yetersiz örnek")
        return
    yari = len(satir) // 2
    for pad, pseri in seriler.items():
        v = [(t0, t1, d, r, d * g) for t0, t1, d, r in satir if (g := getiri(pseri, t0, t1)) is not None]
        h1, h2 = v[:yari], v[yari:]
        b = beta([x[3] for x in h1], [x[4] for x in h1])
        ham = [x[3] for x in h2]
        alfa = [x[3] - b * x[4] for x in h2]
        t = [x[1] for x in h2]
        gh, ga = gunluk(t, ham), gunluk(t, alfa)
        print(f"  [{pad}] β(1. yarı)={b:+.2f} | R² tümü={r2([x[3] for x in v], [x[4] for x in v]):.2f}"
              f" | β tümü={beta([x[3] for x in v], [x[4] for x in v]):+.2f}")
        print(f"    2. yarı işlem: ham ort {st.fmean(ham) * 100:+.3f}% sapma {st.pstdev(ham) * 100:.2f}%"
              f" -> alfa ort {st.fmean(alfa) * 100:+.3f}% sapma {st.pstdev(alfa) * 100:.2f}%")
        if len(gh) >= 3:
            sh, sa = st.pstdev(gh), st.pstdev(ga)
            print(f"    2. yarı GÜNLÜK toplam ({len(gh)} gün): ham sapma {sh * 100:.1f} puan -> alfa {sa * 100:.1f} puan"
                  f" (düşüş %{(1 - sa / sh) * 100:.0f})" if sh > 0 else "")
    # tüm dönem: işlemler bağımsız mı? günlük toplamın sapması ↔ bağımsızlık varsayımı
    tum_r = [s[3] for s in satir]
    g = gunluk([s[1] for s in satir], tum_r)
    n_gun = len(g)
    if n_gun >= 3:
        bagimsiz = st.pstdev(tum_r) * (len(tum_r) / n_gun) ** 0.5
        print(f"  bağımsızlık denetimi ({n_gun} gün, günde {len(tum_r) / n_gun:.1f} işlem): günlük toplam sapması gerçek"
              f" {st.pstdev(g) * 100:.1f} puan ↔ işlemler bağımsız olsaydı {bagimsiz * 100:.1f} puan"
              f" (oran {st.pstdev(g) / bagimsiz:.2f}×)")


def korunma_bolumu(c) -> None:
    """C) Net yön dengeleme lab kolu (etre2/kaldirac/korunma_lab.py, 24 Kas): masa kasası ↔ masa + kâğıt BTC karşı pozisyonu.
    ÖLÇÜT (24 Kas, veri birikmeden yazıldı): en az 14 gün; günlük kasa değişiminin sapması en az %30 düşer VE karşı pozisyonun
    toplam maliyeti (ücret + funding) aynı dönemdeki masa işlem ücretlerinin yarısını aşmaz -> gerçek dengeleme ÖNERİLİR.
    Karşı pozisyonun K/Z'si başlı başına ölçüt DEĞİL (piyasa yönüne bağlı; beklentisi ≈ −maliyet)."""
    print("
=== C) NET YÖN DENGELEME lab kolu ===")
    try:
        K = c.execute("select ts, mod, net_usd, poz_usd, kz_usd, ucret_usd, fnd_usd, islem from korunma_lab order by ts").fetchall()
    except sqlite3.OperationalError:
        print("  tablo henüz yok (motor yeni kodla başlamadı)")
        return
    if not K:
        print("  kayıt yok")
        return
    mod = K[-1][1]
    K = [k for k in K if k[1] == mod]
    gun = (K[-1][0] - K[0][0]) / 86400
    print(f"  mod {mod} · {gun:.1f} gün · {K[-1][7]} işlem · karşı pozisyon {K[-1][3]:+.1f} $ (masa neti {K[-1][2]:+.1f} $)"
          f" · K/Z {K[-1][4]:+.2f} $ · ücret {K[-1][5]:.3f} $ · funding {K[-1][6]:+.3f} $")
    S = c.execute("select ts, deger_usd from kasa_seri where taraf='kaldirac' and mod=? and ts>=? order by ts", (mod, K[0][0])).fetchall()
    if not S:
        return
    kts = [k[0] for k in K]

    def kz_an(t: float) -> float:
        i = bisect.bisect_right(kts, t) - 1
        return K[i][4] if i >= 0 else 0.0
    gk: dict = {}
    for t, v in S:                                   # gün sonu değerleri (yerel gün yerine UTC günü: yalnız kıyas)
        gk[int(t // 86400)] = (v, v + kz_an(t))
    g = [gk[k] for k in sorted(gk)]
    dm = [b[0] - a[0] for a, b in zip(g, g[1:])]
    dh = [b[1] - a[1] for a, b in zip(g, g[1:])]
    if len(dm) >= 3:
        sm, sh = st.pstdev(dm), st.pstdev(dh)
        print(f"  günlük kasa değişimi ({len(dm)} gün): masa sapma {sm:.2f} $ -> dengeli {sh:.2f} $"
              + (f" (düşüş %{(1 - sh / sm) * 100:.0f})" if sm > 0 else "")
              + f" | toplam masa {sum(dm):+.2f} $ · dengeli {sum(dh):+.2f} $ (yatırma / çekim günleri ayrıca bakılmalı)")
    print(f"  ölçüt: ≥14 gün (şu an {gun:.1f}), sapma düşüşü ≥ %30, maliyet ≤ masa ücretlerinin yarısı")


def main() -> None:
    c = sqlite3.connect(f"file:{(KOK / 'veri' / 'etre2.db').as_posix()}?mode=ro", uri=True)
    simdi = time.time()
    bas = simdi - 26 * 86400
    seriler = {"BTC": mum("BTC", int(bas * 1000), int(simdi * 1000))}
    eth, sol = mum("ETH", int(bas * 1000), int(simdi * 1000)), mum("SOL", int(bas * 1000), int(simdi * 1000))
    es = dict(zip(sol[0], sol[1]))
    ort_ts = [t for t in eth[0] if t in es]
    e0, s0 = eth[1][0], sol[1][0]
    ed = dict(zip(eth[0], eth[1]))
    seriler["ETH+SOL"] = (ort_ts, [0.5 * ed[t] / e0 + 0.5 * es[t] / s0 for t in ort_ts])

    def gecerli(s: str) -> bool:
        return s != "BTC" and not s.startswith(("#", "@")) and ":" not in s

    q = c.execute("select acilis_ts, kapanis_ts, yon, pnl, notional, sembol from pozisyon where taraf='kaldirac' and defter='ana'"
                  " and gercek=1 and durum='kapali' and trader_id != 0 and notional > 0").fetchall()
    A = [(t0, t1, 1 if y == "long" else -1, p / n) for t0, t1, y, p, n, s in q if gecerli(s)]
    ozet("A) GERÇEK kaldıraç işlemleri (pnl / notional, kaldıraçsız)", A, seriler)

    q = c.execute("select l.acilis_ts, l.cikis_ts, p.yon, l.sonuc, p.kaldirac, p.sembol, p.durum_json from lab_sonuc l"
                  " join pozisyon p on p.id = l.pozisyon_id where l.taraf='kaldirac' and l.kol='canli' and p.kaldirac > 0"
                  " and l.cikis_ts > l.acilis_ts").fetchall()
    B = [(t0, t1, 1 if y == "long" else -1, max(-0.5, min(0.5, s / k))) for t0, t1, y, s, k, sm, _ in q if gecerli(sm)]
    ozet("B) LAB 'canli' kolu, bütün izlenenler (fiyat getirisi)", B, seriler)
    Bs = [(t0, t1, 1 if y == "long" else -1, max(-0.5, min(0.5, s / k))) for t0, t1, y, s, k, sm, dj in q
          if gecerli(sm) and '"secili": 1' in (dj or "")]
    ozet("B2) LAB 'canli' kolu, yalnız SEÇİLİ trader", Bs, seriler)

    korunma_bolumu(c)

    # yön dengesi: gerçek masa
    L = sum(1 for a in A if a[2] > 0)
    print(f"\nGerçek masa yön dağılımı: long {L} / short {len(A) - L}")


if __name__ == "__main__":
    sys.exit(main())
