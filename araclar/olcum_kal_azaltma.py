"""Kaldıraç: trader pozisyonunu AZALTINCA ne yapmalı? (15 Kas 2026, salt okunur; Gemini 4.2)

BUGÜNKÜ KURAL (kaldirac/masa.py _azalt): azaltma aynı oranda aynalanır ama 10 $ altı parçalar birikir. Bizim pozisyonumuz ~11 $
olduğundan pratikte trader toplamda ~%91 azaltana kadar hiç satmayız, sonra hepsini kapatırız ('trader_azaltti'); trader tamamen
kapatırsa 'trader_kapatti'. (Gemini "ilk azaltmada %100 çıkıyorsun" varsaydı; doğru değil.)
KOLLAR (aynı pozisyonda eşli):
  M  bugünkü kural: trader'ın birikmiş azaltması ≥ %91 olduğu ilk dolumda tam çıkış.
  Z  zararda ilk anlamlı azaltmada (birikmiş ≥ %10) trader'ın o anki sonucu < 0 ise orada tam çık; değilse M.
  H  kârda ilk anlamlı azaltmada sonuç > 0 ise azaltmaları yok say, trader tamamen kapatınca çık; değilse M.
  I  (bilgi) ilk anlamlı azaltmada her durumda tam çık (Gemini'nin varsaydığı davranış).
Başabaş stopu (Gemini'nin önerisinin ikinci yarısı) MODELLENMEDİ: pozisyon içi fiyat yolu yok (HL mumu tutulmuyor).
YÖNTEM: arsiv.hl_dolum, adres başına kısa sorgu; `@`/`#` ile başlayan ve `:` içeren coinler atılır; pozisyon bölümleri start_pos ile;
yalnız İLERİ dönük (trader izlemeye alındıktan sonra açılan), kapanmış bölümler; giriş = ilk dolum fiyatı; maliyet %0,15;
BTC hareketi (aynı aralıkta, yön ile) çıkarılır; sonuç −%50 / +%100 kırpılır; GA trader kümeli bootstrap.
ÖN YAZILI ÖLÇÜT: Z ya da H, M'ye göre eşli farkın trader kümeli GA altı > 0 ve iki zaman yarısında artıysa ölçülmeye değer aday
(kural değil: önce lab kolu). Altcoin kümesi (masanın işlem yaptığı) birincildir. Fark ≤ 0 ise fikir çürür.
Kullanım: python araclar/olcum_kal_azaltma.py  (uzun sürer; arka planda çalıştırın)
"""
import bisect
import random
import sqlite3
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
MALIYET = 0.0015
BUYUK = {"BTC", "ETH", "SOL", "HYPE", "BNB", "XRP"}
ESIK_ILK, ESIK_M = 0.10, 0.91


def kirp(x):
    return max(-0.5, min(1.0, x))


def ga(E, alan):
    k = defaultdict(list)
    for e in E:
        k[e["tr"]].append(e[alan])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(11)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def satir(ad, E, alan, orta):
    if not E:
        print(f"  {ad:44s} n    0")
        return
    xs = [e[alan] for e in E]
    n = len(xs)
    g = ga(E, alan)
    x1 = [e[alan] for e in E if e["t"] < orta]
    x2 = [e[alan] for e in E if e["t"] >= orta]
    h3 = None
    if n > 6:
        tr_top = defaultdict(float)
        for e in E:
            tr_top[e["tr"]] += e[alan]
        en3 = set(sorted(tr_top, key=tr_top.get, reverse=True)[:3])
        h3 = [e[alan] for e in E if e["tr"] not in en3]
    print(f"  {ad:44s} n{n:6d} ort {sum(xs) / n * 100:+6.3f}" + (f" GA [{g[0] * 100:+6.3f},{g[1] * 100:+6.3f}]" if g else " GA [ yok ]")
          + f" med {st.median(xs) * 100:+6.2f} | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+6.3f}/"
          f"{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+6.3f}"
          + (f" | en iyi 3 trader hariç {sum(h3) / len(h3) * 100:+6.3f}" if h3 else "") + f" | tr {len({e['tr'] for e in E})}")


def bolumler(dolum):
    """Bir coinin dolumlarından pozisyon bölümleri: (yön, [(ts, px, poz_sonra)])."""
    out, cur = [], None
    for ts, px, sz, yon, sp in dolum:
        isaret = 1 if yon == "B" else -1
        sonra = sp + isaret * sz
        if abs(sp) < 1e-12:
            cur = {"d": 1 if sonra > 0 else -1, "f": [(ts, px, sonra)]}
            if abs(sonra) < 1e-12:
                cur = None
            continue
        if cur is None:
            continue                    # bölümün başını görmedik
        if sp * sonra < 0:              # yön değişti: eski bölüm kapandı, yenisi başladı
            cur["f"].append((ts, px, 0.0))
            out.append(cur)
            cur = {"d": 1 if sonra > 0 else -1, "f": [(ts, px, sonra)]}
            continue
        cur["f"].append((ts, px, sonra))
        if abs(sonra) < 1e-12:
            out.append(cur)
            cur = None
    return out


def main():
    e2 = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    trader = e2.execute("SELECT kimlik, eklenme_ts FROM trader WHERE taraf='kaldirac' AND kimlik LIKE '0x%'").fetchall()
    e2.close()
    a = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True, timeout=30)
    btc_t, btc_p = [], []
    ham = []                            # (adres, eklenme_ms, coin, bölüm)
    yonler = Counter()
    t0 = time.time()
    for i, (adres, ekl) in enumerate(trader):
        rows = a.execute("SELECT ts_ms, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? ORDER BY ts_ms, tid", (adres,)).fetchall()
        per = defaultdict(list)
        for ts, coin, px, sz, yon, sp in rows:
            yonler[yon] += 1
            if coin == "BTC":
                btc_t.append(ts)
                btc_p.append(px)
            if not coin or coin[0] in "@#" or ":" in coin or px is None or sz is None or sp is None:
                continue
            per[coin].append((ts, px, sz, yon, sp))
        for coin, d in per.items():
            for b in bolumler(d):
                ham.append((adres, (ekl or 0) * 1000, coin, b))
        if i % 300 == 0:
            print(f"  ... {i}/{len(trader)} trader, {len(ham)} bölüm, {time.time() - t0:.0f} sn", flush=True)
    a.close()
    print("yon değerleri:", dict(yonler))
    sira = sorted(range(len(btc_t)), key=btc_t.__getitem__)
    btc_t = [btc_t[i] for i in sira]
    btc_p = [btc_p[i] for i in sira]

    def btc(ts):
        j = bisect.bisect_right(btc_t, ts) - 1
        return btc_p[j] if j >= 0 else None

    def sonuc(d, giris, t_g, px, t_c):
        r = d * (px / giris - 1) - MALIYET
        b0, b1 = btc(t_g), btc(t_c)
        if b0 and b1:
            r -= d * (b1 / b0 - 1)
        return kirp(r)

    E = []
    for adres, ekl_ms, coin, b in ham:
        f = b["f"]
        t_g, giris = f[0][0], f[0][1]
        if t_g < ekl_ms or giris <= 0:
            continue
        d = b["d"]
        tepe = 0.0
        ilk = m_ = None
        for j, (ts, px, poz) in enumerate(f):
            tepe = max(tepe, abs(poz))
            birik = 1 - abs(poz) / tepe if tepe else 0.0
            if j and ilk is None and birik >= ESIK_ILK and abs(poz) > 1e-12:
                ilk = (ts, px)
            if j and m_ is None and birik >= ESIK_M:
                m_ = (ts, px)
        son = (f[-1][0], f[-1][1])
        m_ = m_ or son
        M = sonuc(d, giris, t_g, m_[1], m_[0])
        if ilk is None:
            continue                     # kısmi azaltma yok: kollar aynı
        tr_sonuc = d * (ilk[1] / giris - 1)
        I = sonuc(d, giris, t_g, ilk[1], ilk[0])
        Z = I if tr_sonuc < 0 else M
        H = sonuc(d, giris, t_g, son[1], son[0]) if tr_sonuc > 0 else M
        E.append(dict(tr=adres, t=t_g, coin=coin, d=d, alt=coin not in BUYUK, karda=tr_sonuc > 0, M=M, Z=Z, H=H, I=I,
                      uzun=(son[0] - t_g) > 48 * 3600 * 1000, m_uzun=(m_[0] - t_g) > 48 * 3600 * 1000,
                      ZM=Z - M, HM=H - M, IM=I - M))
    print(f"\nileri dönük, kapanmış, kısmi azaltmalı bölüm {len(E)} · trader {len({e['tr'] for e in E})}")
    for baslik, S in (("ALTCOIN (masanın kümesi) — BİRİNCİL", [e for e in E if e["alt"]]), ("BÜYÜK coinler (bilgi)", [e for e in E if not e["alt"]])):
        if not S:
            continue
        T = sorted(e["t"] for e in S)
        orta = T[len(T) // 2]
        print(f"\n== {baslik} · n{len(S)} · {time.strftime('%m-%d', time.localtime(T[0] / 1000))} – {time.strftime('%m-%d', time.localtime(T[-1] / 1000))}")
        satir("M bugünkü kural (sonuç)", S, "M", orta)
        zr = [e for e in S if not e["karda"]]
        kr = [e for e in S if e["karda"]]
        print(f" - ilk anlamlı azaltmada ZARARDA olanlar (n{len(zr)}):")
        satir("Z − M (zararda hemen çık)", zr, "ZM", orta)
        satir("  long", [e for e in zr if e["d"] > 0], "ZM", orta)
        satir("  short", [e for e in zr if e["d"] < 0], "ZM", orta)
        print(f" - ilk anlamlı azaltmada KÂRDA olanlar (n{len(kr)}):")
        satir("H − M (kârda azaltmayı yok say, tam kapanışı bekle)", kr, "HM", orta)
        satir("  long", [e for e in kr if e["d"] > 0], "HM", orta)
        satir("  short", [e for e in kr if e["d"] < 0], "HM", orta)
        ks = [e for e in kr if e["d"] < 0]
        if ks:
            print(f"    kârda short: tam kapanış 48 sa'ten sonra {sum(e['uzun'] for e in ks)} / {len(ks)} · M çıkışı 48 sa'ten sonra"
                  f" {sum(e['m_uzun'] for e in ks)}")
            satir("    kârda short, H çıkışı ≤48 sa olanlar", [e for e in ks if not e["uzun"]], "HM", orta)
        satir("I − M kârda (ilk azaltmada çık; bilgi)", kr, "IM", orta)
        satir("Z+H birleşik − M (bütün kısmi azaltmalı)", [dict(e, ZH=(e["ZM"] if not e["karda"] else e["HM"])) for e in S], "ZH", orta)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.exit(main())
