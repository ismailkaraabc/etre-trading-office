"""On fikir — KALDIRAÇ bölümü (fikir 9–10) (15 Kas 2026, salt okunur). Spot: araclar/olcum_on_fikir.py (ölçüt orada).

VERİ: arsiv.hl_dolum, adres başına kısa sorgu; pozisyon bölümleri olcum_kal_azaltma.bolumler ile; `@`/`#`/`:` coinler atılır;
yalnız ileri dönük (trader izlemeye alındıktan sonra açılan) ve kapanmış altcoin bölümleri (BTC ETH SOL HYPE BNB XRP hariç).
Giriş ilk dolum, çıkış bugünkü kural (trader birikmiş ≥%91 azaltınca). Sonuç fiyat getirisi (kaldıraçsız), BTC çıkarılmış,
maliyet %0,15 (duyarlılık %0,30: altcoin makası), −%50/+%100 kırpık. 48 sa sınırı ve %10 stop modellenmedi.
Trader geçmişi: yalnız ÇIKIŞI t'den önce olan, son 14 gündeki bölümleri (sızıntı yok).
FİKİRLER (sabit parametre):
  K0 bugünkü seçim: 14 g ort > +%0,5, n≥5, medyan tutuş ≥15 dk (kıyas)
  9  En kötüleri ele, kalanların hepsini kopyala: 14 g ort < 0 (n≥5) olan trader'lar hariç, geçmişi olmayanlar dahil.
  10 En kötülerin TERSİ: 14 g ort < −%0,5 (n≥5) olan trader'ın işleminin ters yönü (maliyet iki kez: −(r+m) − m).
ADAY ölçütü: ort > +%0,1 (fiyat getirisi; 2x'te +%0,2) · trader kümeli GA altı > 0 · iki yarı artı · en iyi 3 trader hariç > 0 · günde ≥3.
Kullanım: python araclar/olcum_on_fikir_kal.py  (≈1,5 dk; arka planda)
"""
import bisect
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from olcum_kal_azaltma import BUYUK, ESIK_M, bolumler  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
GUN14 = 14 * 86400 * 1000


def ga(E):
    k = defaultdict(list)
    for e in E:
        k[e["tr"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(17)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def degerlendir(ad, E, gun):
    if len(E) < 5:
        print(f"  {ad:58s} n{len(E):5d} (veri az)")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    g = ga(E)
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    y1, y2 = sum(x1) / len(x1), sum(x2) / len(x2)
    top = defaultdict(float)
    for e in E:
        top[e["tr"]] += e["r"]
    en3 = set(sorted(top, key=lambda k: top[k], reverse=True)[:3])
    h3 = [e["r"] for e in E if e["tr"] not in en3]
    h3o = sum(h3) / len(h3) if h3 else float("nan")
    o = sum(xs) / n
    aday = o > 0.001 and g and g[0] > 0 and y1 > 0 and y2 > 0 and h3o > 0 and n / gun >= 3
    print(f"  {ad:58s} n{n:5d} ({n / gun:5.1f}/gün) ort {o * 100:+6.3f}" + (f" GA [{g[0] * 100:+6.3f},{g[1] * 100:+6.3f}]" if g else " GA [ yok ]")
          + f" med {st.median(xs) * 100:+6.2f} | yarı {y1 * 100:+6.3f}/{y2 * 100:+6.3f} | 3 tr hariç {h3o * 100:+6.3f} | tr {len(top)}"
          + f" | {'ADAY' if aday else ('artı, ölçüt yok' if o > 0 else 'eksi')}")


def main():
    e2 = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    trader = e2.execute("SELECT kimlik, eklenme_ts FROM trader WHERE taraf='kaldirac' AND kimlik LIKE '0x%'").fetchall()
    e2.close()
    a = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True, timeout=30)
    btc_t, btc_p, B = [], [], []
    for adres, ekl in trader:
        per = defaultdict(list)
        for ts, coin, px, sz, yon, sp in a.execute("SELECT ts_ms, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? ORDER BY ts_ms, tid", (adres,)):
            if coin == "BTC":
                btc_t.append(ts)
                btc_p.append(px)
            if not coin or coin[0] in "@#" or ":" in coin or px is None or sz is None or sp is None:
                continue
            per[coin].append((ts, px, sz, yon, sp))
        for coin, d in per.items():
            for b in bolumler(d):
                B.append((adres, (ekl or 0) * 1000, coin, b))
    a.close()
    sira = sorted(range(len(btc_t)), key=btc_t.__getitem__)
    btc_t = [btc_t[i] for i in sira]
    btc_p = [btc_p[i] for i in sira]

    def btc(ts):
        j = bisect.bisect_right(btc_t, ts) - 1
        return btc_p[j] if j >= 0 else None

    # her bölümün ham (maliyetsiz, BTC'siz) getirisi; ALL bölümler trader geçmişi için (büyük coinler dahil, ileri+geriye)
    H = []
    for adres, ekl_ms, coin, b in B:
        f = b["f"]
        t_g, giris = f[0][0], f[0][1]
        if giris <= 0:
            continue
        tepe, cik = 0.0, None
        for j, (ts, px, poz) in enumerate(f):
            tepe = max(tepe, abs(poz))
            if j and cik is None and tepe and 1 - abs(poz) / tepe >= ESIK_M:
                cik = (ts, px)
        cik = cik or (f[-1][0], f[-1][1])
        b0, b1 = btc(t_g), btc(cik[0])
        ham = b["d"] * (cik[1] / giris - 1) - (b["d"] * (b1 / b0 - 1) if b0 and b1 else 0.0)
        H.append(dict(tr=adres, t=t_g, c=cik[0], ileri=t_g >= ekl_ms, alt=coin not in BUYUK, ham=ham, tut=(cik[0] - t_g) / 60000))
    gecmis = defaultdict(list)
    for h in H:
        gecmis[h["tr"]].append((h["c"], max(-0.5, min(1.0, h["ham"] - 0.0015)), h["tut"]))
    for v in gecmis.values():
        v.sort()
    zam = {k: [x[0] for x in v] for k, v in gecmis.items()}

    def ozet(tr, t):
        z = zam.get(tr)
        if not z:
            return None
        i, j = bisect.bisect_left(z, t - GUN14), bisect.bisect_left(z, t)
        v = gecmis[tr][i:j]
        if len(v) < 5:
            return None
        return sum(x[1] for x in v) / len(v), st.median(x[2] for x in v)

    E = [dict(h, oz=ozet(h["tr"], h["t"])) for h in H if h["ileri"] and h["alt"]]
    T = sorted(e["t"] for e in E)
    gun = (T[-1] - T[0]) / 86400000
    print(f"ileri dönük kapanmış altcoin bölümü {len(E)} · trader {len({e['tr'] for e in E})} · "
          f"{time.strftime('%m-%d', time.localtime(T[0] / 1000))} – {time.strftime('%m-%d', time.localtime(T[-1] / 1000))} ({gun:.1f} gün)")
    for m in (0.0015, 0.0030):
        print(f"\n== maliyet %{m * 100:.2f}")
        R = lambda e, ters=False: max(-0.5, min(1.0, (-(e["ham"]) - m - m if ters else e["ham"] - m)))  # noqa: E731
        degerlendir("tümü (seçimsiz kopya)", [dict(e, r=R(e)) for e in E], gun)
        degerlendir("K0 bugünkü seçim (ort > +%0,5, n≥5, medyan tutuş ≥15 dk)",
                    [dict(e, r=R(e)) for e in E if e["oz"] and e["oz"][0] > 0.005 and e["oz"][1] >= 15], gun)
        degerlendir("9  en kötüleri ele (ort < 0 olanlar hariç, geçmişsiz dahil)",
                    [dict(e, r=R(e)) for e in E if not (e["oz"] and e["oz"][0] < 0)], gun)
        degerlendir("9' (kıyas) ort < 0 olanlar", [dict(e, r=R(e)) for e in E if e["oz"] and e["oz"][0] < 0], gun)
        degerlendir("10 en kötülerin TERSİ (ort < −%0,5, n≥5)", [dict(e, r=R(e, True)) for e in E if e["oz"] and e["oz"][0] < -0.005], gun)

    # DOĞRULAMA (ilk koşudan SONRA, sonucu görmeden önce yazıldı): fikir 9 %0,15 maliyetle ölçütü geçti, %0,30'la geçmedi.
    # Bağımsız ikinci veri: kaldıraç lab 'ana' kolu = izlenen trader'ların açılışları BİZİM gecikmemiz ve sim maliyetimizle (taker +
    # makas modeli; sonuç kaldıraçlı -> / kaldirac = fiyat getirisi). Trader geçmişi yine dolumlardan, çıkışı t'den önce olanlar.
    # Altcoin, BTC çıkarılmış. Ölçüt aynı (ort > +%0,1). Fikir 9 burada da geçmezse aday DEĞİL.
    e2 = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    L = []
    for son, ac, ck, kal, yon, coin, adres in e2.execute(
            "SELECT l.sonuc, l.acilis_ts, l.cikis_ts, p.kaldirac, p.yon, p.varlik, t.kimlik FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
            " JOIN trader t ON t.id=p.trader_id WHERE l.taraf='kaldirac' AND l.kol='ana' AND l.sonuc IS NOT NULL AND l.cikis_ts IS NOT NULL"):
        if not coin or coin in BUYUK or coin[0] in "@#" or ":" in coin or not kal:
            continue
        d = 1 if yon == "long" else -1
        b0, b1 = btc(ac * 1000), btc(ck * 1000)
        r = son / kal - (d * (b1 / b0 - 1) if b0 and b1 else 0.0)
        L.append(dict(tr=adres, t=ac * 1000, r=max(-0.5, min(1.0, r)), oz=ozet(adres, ac * 1000)))
    e2.close()
    if L:
        T = sorted(e["t"] for e in L)
        gun = (T[-1] - T[0]) / 86400000
        print(f"\n== DOĞRULAMA: kaldıraç lab 'ana' kolu (bizim gecikme + sim maliyet), altcoin, BTC'siz · n{len(L)} · "
              f"{time.strftime('%m-%d', time.localtime(T[0] / 1000))} – {time.strftime('%m-%d', time.localtime(T[-1] / 1000))}")
        degerlendir("tümü", L, gun)
        degerlendir("K0 bugünkü seçim", [e for e in L if e["oz"] and e["oz"][0] > 0.005 and e["oz"][1] >= 15], gun)
        degerlendir("9  en kötüleri ele (ort < 0 hariç, geçmişsiz dahil)", [e for e in L if not (e["oz"] and e["oz"][0] < 0)], gun)
        degerlendir("9' (kıyas) ort < 0 olanlar", [e for e in L if e["oz"] and e["oz"][0] < 0], gun)
        degerlendir("9  yalnız geçmişi OLANLAR (ort ≥ 0)", [e for e in L if e["oz"] and e["oz"][0] >= 0], gun)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.exit(main())
