"""Gecikmeye dayanıklı trader puanı (15 Kas 2026, salt okunur; kullanıcı fikri + Gemini 1.2).

SORU (kullanıcı): bütün trader'ları sürekli, daha derin bir puanla puanlasak;
  Kural A: alım ≥3000 $ ve likidite ≥30k olan alımlarda puanı belli eşiğin üstündeki trader'a gir,
  Kural B: "en iyilerin en iyisi"nin 100 $ üstündeki BÜTÜN alımlarına gir;
  ve işlem açılmaya devam etsin (günlük işlem sayısı).
YÖNTEM:
  - Puan, trader'ın geçmiş gölgelerinin 'kopya' kolu sonucundan (gerçek Jupiter teklifiyle, bizim gerçek gecikmemizle giriş) kurulur.
    Bu, Gemini'nin "T+15 sn fiyatı" önerisinin yerine geçer: kendi gecikmemizdeki gerçek teklif.
  - İLERİ YÜRÜYÜŞ: t anındaki gölgenin puanı yalnız ÇIKIŞ zamanı < t olan geçmiş sonuçlardan hesaplanır (açık işlemin sonucu sızmaz).
  - Büzülmüş ortalama: (Σ sonuç + K·öncül) / (n + K), K = 10, öncül = o ana kadarki bütün kopya sonuçlarının ortalaması.
    Sonuçlar −%100 / +%200 kırpılır (tek koşucu puanı ele geçirmesin). En az MIN_N geçmiş sonuç yoksa puan "yok".
  - Kıyas: aynı yöntemle 'ana' kolundan (okunan fiyat) kurulan puan ve masanın bugünkü puanı (oz.puan ≥45).
ÖN YAZILI ÖLÇÜT (çalıştırmadan önce):
  - Birincil A: kural büyüklüğü + kopya-puanı > 0 (MIN_N 5). Birincil B: ≥100 $ + kopya-puanı > +%5 (MIN_N 10).
  - Bir kural ANA MASA ADAYI sayılır ancak: kopya kolu ortalaması > 0, token kümeli %95 GA altı > −2 puan, iki zaman yarısı artı,
    en iyi 3 hariç > 0 ve günde ≥ 3 işlem. Ortalama ≤ 0 ya da yarılardan biri eksiyse fikir bu veriyle ÇÜRÜR.
  - Öteki eşikler yalnız bilgi içindir (çoklu test: tek başına karar gerekçesi değildir).
Kullanım: python araclar/olcum_puan_ileri.py
"""
import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
K = 10.0
ALT, UST = -1.0, 2.0


def ga(E):
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(7)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def satir(ad, E, orta, gun):
    if not E:
        print(f"  {ad:46s} n    0")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    g = ga(E)
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:46s} n{n:5d} ({n / gun:5.1f}/gün) ort {sum(xs) / n * 100:+6.2f}"
          + (f" GA [{g[0] * 100:+5.1f},{g[1] * 100:+5.1f}]" if g else " GA [  yok  ]")
          + f" med {st.median(xs) * 100:+6.1f} w%{sum(x > 0 for x in xs) / n * 100:3.0f}"
          + f" | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+5.1f}/{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+5.1f}"
          + (f" | 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else "") + f" | tr {len({e['tr'] for e in E})}")


def oku(c, kol):
    """kol sonuçları: [(pid, trader, açılış, çıkış, sonuç)]"""
    return [tuple(r) for r in c.execute(
        "SELECT pozisyon_id, trader_id, acilis_ts, cikis_ts, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol=? AND kaynak='v2'"
        " AND acilis_ts>=strftime('%s','2026-10-29') AND sonuc IS NOT NULL AND trader_id IS NOT NULL", (kol,))]


def puanlayici(rows):
    """İleri yürüyüş puanı: puan(tr, t, min_n) -> (büzülmüş ort, n) ya da (None, n). Yalnız çıkışı t'den önce olanlar."""
    gecmis = defaultdict(list)          # tr -> [(çıkış, sonuç)] çıkışa göre sıralı
    tum = []
    for _pid, tr, _a, cik, s in rows:
        if cik is None:
            continue
        x = max(ALT, min(UST, s))
        gecmis[tr].append((cik, x))
        tum.append((cik, x))
    for v in gecmis.values():
        v.sort()
    tum.sort()
    tz = [x[0] for x in tum]
    tk = [0.0]
    for _, x in tum:
        tk.append(tk[-1] + x)
    on = {tr: ([x[0] for x in v], [0.0] + [sum(y[1] for y in v[:i + 1]) for i in range(len(v))]) for tr, v in gecmis.items()}

    def puan(tr, t, min_n):
        j = bisect.bisect_left(tz, t)
        oncul = tk[j] / j if j else 0.0
        z = on.get(tr)
        if not z:
            return None, 0
        i = bisect.bisect_left(z[0], t)
        if i < min_n:
            return None, i
        return (z[1][i] + K * oncul) / (i + K), i
    return puan


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    kopya = oku(c, "kopya")
    ana = oku(c, "ana")
    p_kopya = puanlayici(kopya)
    p_ana = puanlayici(ana)
    pids = [x[0] for x in kopya]
    meta = {}
    for i in range(0, len(pids), 900):
        parca = pids[i:i + 900]
        for r in c.execute(f"SELECT p.id, p.varlik, p.durum_json, s.usd FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                           f" WHERE p.id IN ({','.join('?' * len(parca))})", parca):
            try:
                d = json.loads(r["durum_json"] or "{}")
            except ValueError:
                d = {}
            meta[r["id"]] = (r["varlik"], float(r["usd"] or 0), float(d.get("lik") or 0), (d.get("oz") or {}).get("puan"))
    E = []
    for pid, tr, a, _cik, s in kopya:
        m = meta.get(pid)
        if not m:
            continue
        pk5, n5 = p_kopya(tr, a, 5)
        pk10, n10 = p_kopya(tr, a, 10)
        pa5, _ = p_ana(tr, a, 5)
        E.append(dict(r=max(ALT, min(UST, s)), t=a, tr=tr, tok=m[0], usd=m[1], lik=m[2], puan=m[3],
                      pk5=pk5, pk10=pk10, pa5=pa5, n=n5))
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    gun = max(1.0, (T[-1] - T[0]) / 86400)
    print(f"kopya kolu gölge {len(E)} · {time.strftime('%m-%d', time.localtime(T[0]))} – {time.strftime('%m-%d', time.localtime(T[-1]))}"
          f" ({gun:.1f} gün) · trader {len({e['tr'] for e in E})}")
    print("Not: sonuçlar kopya kolu (gerçek teklifle giriş), −%100/+%200 kırpılmış, ücret ve kira yok (−%0,5..1 düşün).")

    kural = [e for e in E if e["usd"] >= 3000 and e["lik"] >= 30000]
    print(f"\n== KURAL A: alım ≥3000 $, likidite ≥30k (n{len(kural)})")
    satir("tümü (puan süzgeci yok)", kural, orta, gun)
    satir("bugünkü süzgeç: oz.puan ≥45 ya da puansız", [e for e in kural if e["puan"] is None or e["puan"] >= 45], orta, gun)
    satir("geçmişi yok (kopya n<5)", [e for e in kural if e["pk5"] is None], orta, gun)
    for esik in (-0.05, -0.02, 0.0, 0.02, 0.05):
        ad = f"kopya-puanı > {esik * 100:+.0f}% (n≥5)" + ("  << BİRİNCİL" if esik == 0.0 else "")
        satir(ad, [e for e in kural if e["pk5"] is not None and e["pk5"] > esik], orta, gun)
    satir("kopya-puanı > 0 VEYA geçmişi yok", [e for e in kural if e["pk5"] is None or e["pk5"] > 0], orta, gun)
    satir("kopya-puanı ≤ 0", [e for e in kural if e["pk5"] is not None and e["pk5"] <= 0], orta, gun)
    print("  bugünkü puanın (oz.puan, gölge açılışında donmuş) eşiği yükseltilirse (bilgi, çoklu test):")
    for esik in (45, 55, 65, 75):
        satir(f"oz.puan ≥{esik}", [e for e in kural if e["puan"] is not None and e["puan"] >= esik], orta, gun)
    print("  kıyas — 'ana' kolundan (okunan fiyat) kurulan puan:")
    satir("ana-puanı > 0 (n≥5)", [e for e in kural if e["pa5"] is not None and e["pa5"] > 0], orta, gun)
    satir("ana-puanı ≤ 0", [e for e in kural if e["pa5"] is not None and e["pa5"] <= 0], orta, gun)

    print(f"\n== KURAL B: en iyilerin ≥100 $ BÜTÜN alımları")
    for lik in (0, 30000):
        B = [e for e in E if e["usd"] >= 100 and e["lik"] >= lik]
        print(f" - likidite ≥{lik:,.0f} (havuz n{len(B)})")
        satir("tümü", B, orta, gun)
        for esik in (0.0, 0.05, 0.10, 0.20):
            ad = f"kopya-puanı > {esik * 100:+.0f}% (n≥10)" + ("  << BİRİNCİL" if esik == 0.05 and lik == 0 else "")
            satir(ad, [e for e in B if e["pk10"] is not None and e["pk10"] > esik], orta, gun)
        satir("bugünkü süzgeç: oz.puan ≥60", [e for e in B if e["puan"] is not None and e["puan"] >= 60], orta, gun)

    print("\n== Puan ne kadar kalıcı: aynı trader'ın sonraki sonucunu tahmin ediyor mu (bütün kopya gölgeleri, n≥5)")
    P = [e for e in E if e["pk5"] is not None]
    for lo, hi in ((-9, -0.10), (-0.10, -0.05), (-0.05, -0.02), (-0.02, 0.0), (0.0, 0.02), (0.02, 0.05), (0.05, 9)):
        satir(f"kopya-puanı {lo * 100:+.0f}..{hi * 100:+.0f}%", [e for e in P if lo < e["pk5"] <= hi], orta, gun)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.exit(main())
