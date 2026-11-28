"""On fikir — SPOT bölümü (fikir 1–8) (15 Kas 2026, salt okunur). Kaldıraç fikirleri (9–10): araclar/olcum_on_fikir_kal.py.

SORU (kullanıcı): "bu kadar işlemle bütün kombinasyonlar denenince de mi kârlı sonuç yok? Ör. en iyileri seçmesek, en kötüleri
elesek?" -> 10 fikir. Bu dosya ÇALIŞTIRILMADAN ÖNCE yazıldı; parametreler sabittir.

EVREN: 'kopya' kolu (gerçek Jupiter teklifiyle, bizim gecikmemizle giriş) olan kural büyüklüğündeki gölgeler (alım ≥3000 $,
likidite ≥30k), 29 Eki+. Lab trader+token başına aynı anda tek gölge açar ve kopya kolunu yalnız belirli trader durumlarında açar:
evren masanın bütün alımları değildir. Sonuç −%100/+%200 kırpık; ücret ve kira YOK (~%0,5–1 düşülmeli).
ÇOKLU TEST: 10 fikirde şans eseri ~1 "kazanan" beklenir. Bu yüzden ölçüt tek fikir ölçümlerinden SIKI:
  ADAY = ortalama > +%1 · token kümeli %95 GA altı > 0 · iki zaman yarısı artı · en iyi 3 hariç > 0 · günde ≥ 3 işlem.
  Aday çıkan fikir KURAL OLMAZ: ön kayıtlı ileri teste / lab koluna gider.
VERİDEN EŞİK SEÇEN fikirler (3 saat, 5 token özellikleri, 6 alım/likidite) eşiği İLK YARIDA seçer, YALNIZ İKİNCİ YARI raporlanır
(Ekim dersi: keşifte kazanan kombinasyonlar doğrulamada bozuldu, belgeler/DURUM_arsiv_ekim.md).
SIZINTI: trader / token / piyasa geçmişi yalnız çıkışı t'den önce olan sonuçlardan; kalabalık yalnız t'den önce açılan gölgelerden;
oz.* alanları gölge açılışında donmuş.
FİKİRLER (sabit parametre):
  1 En kötüleri ele: masa süzgeci (puan ≥45 ya da puansız) + geçmiş kopya ortalaması ≤ −%5 (n≥5) olan trader'ı ele.
  2 Kötü tokeni ele: tokenin son 24 sa'te kapanmış kopya sonuçlarının ortalaması < 0 ise girme.
  3 Saat: 4 saatlik UTC dilimlerinden ilk yarıda en iyi 2'si, ikinci yarıda sınanır.
  4a SOL yükselişte: SOL'un 24 sa değişimi > 0 iken gir (kullanıcının "piyasa düzelince" beklentisi).
  4b Piyasa nabzı: son 6 sa'te kapanmış bütün kopya sonuçlarının ortalaması > 0 iken gir.
  5 Token özellikleri: d1, d24, mcap, yaş, hacim/likidite, alım payı (al5/(al5+sat5)); ilk yarıda en iyi (özellik, üçte bir) seçilir.
  6 Alım / likidite oranı: ilk yarıda en iyi üçte bir seçilir.
  7 Kalabalık (Gemini 2.1): son 30 dk'da aynı tokende ≥2 BAŞKA izlenen trader gölgesi açılmışsa gir.
  8 Tekrar giriş (Gemini 2.3 vekili): aynı trader bu tokende son 24 sa'te önceki gölgesini kapatmış ve yeniden alıyorsa gir.
Kullanım: python araclar/olcum_on_fikir.py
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
ALT, UST = -1.0, 2.0
T0 = "2026-10-29"


def ga(E):
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(13)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


SONUC = []


def degerlendir(ad, E, gun, orta, yalniz_ikinci=False):
    """Satır yazar ve ölçüte göre etiketler. yalniz_ikinci: E zaten ikinci yarıdır; yarılar bu yarının içinde bölünür."""
    if len(E) < 5:
        print(f"  {ad:52s} n{len(E):4d}  (veri az)")
        SONUC.append((ad, len(E), None, "veri az"))
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    g = ga(E)
    if yalniz_ikinci:
        T = sorted(e["t"] for e in E)
        orta = T[len(T) // 2]
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    y1 = sum(x1) / len(x1) if x1 else float("nan")
    y2 = sum(x2) / len(x2) if x2 else float("nan")
    h3 = sorted(xs)[:-3]
    h3o = sum(h3) / len(h3)
    o = sum(xs) / n
    gunluk = n / gun
    aday = o > 0.01 and g and g[0] > 0 and y1 > 0 and y2 > 0 and h3o > 0 and gunluk >= 3
    etiket = "ADAY" if aday else ("artı ama ölçütü geçmiyor" if o > 0 else "eksi")
    print(f"  {ad:52s} n{n:4d} ({gunluk:4.1f}/gün) ort {o * 100:+6.2f}" + (f" GA [{g[0] * 100:+5.1f},{g[1] * 100:+5.1f}]" if g else " GA [ yok ]")
          + f" med {st.median(xs) * 100:+6.1f} | yarı {y1 * 100:+5.1f}/{y2 * 100:+5.1f} | 3 hariç {h3o * 100:+6.2f} | {etiket}")
    SONUC.append((ad, n, o, etiket))


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    kop = [tuple(r) for r in c.execute(
        "SELECT pozisyon_id, trader_id, acilis_ts, cikis_ts, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='kopya' AND kaynak='v2'"
        f" AND acilis_ts>=strftime('%s','{T0}') AND sonuc IS NOT NULL")]
    # bütün lab gölge açılışları (kalabalık, tekrar giriş, SOL serisi)
    acilis = [tuple(r) for r in c.execute(
        "SELECT id, trader_id, varlik, acilis_ts, kapanis_ts, sol_usd_acilis FROM pozisyon WHERE taraf='spot' AND defter='lab'"
        f" AND acilis_ts>=strftime('%s','{T0}') - 86400*2 ORDER BY acilis_ts")]
    tok_acilis = defaultdict(list)          # token -> [(t, trader)]
    trtok = defaultdict(list)               # (trader, token) -> [(açılış, kapanış)]
    sol_t, sol_p = [], []
    for _id, tr, v, a, k, su in acilis:
        tok_acilis[v].append((a, tr))
        trtok[(tr, v)].append((a, k))
        if su:
            sol_t.append(a)
            sol_p.append(su)
    pid_tok = {}
    meta = {}
    ids = [x[0] for x in kop]
    for i in range(0, len(ids), 900):
        parca = ids[i:i + 900]
        for r in c.execute(f"SELECT p.id, p.varlik, p.durum_json, p.sol_usd_acilis su, s.usd FROM pozisyon p"
                           f" LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE p.id IN ({','.join('?' * len(parca))})", parca):
            try:
                d = json.loads(r["durum_json"] or "{}")
            except ValueError:
                d = {}
            meta[r["id"]] = (r["varlik"], float(r["usd"] or 0), float(d.get("lik") or 0), d.get("oz") or {}, r["su"])
            pid_tok[r["id"]] = r["varlik"]

    # sızıntısız geçmişler: çıkış zamanına göre sıralı
    tr_g = defaultdict(list)
    tok_g = defaultdict(list)
    tum = []
    for pid, tr, _a, cik, s in kop:
        if cik is None:
            continue
        x = max(ALT, min(UST, s))
        tr_g[tr].append((cik, x))
        if pid in pid_tok:
            tok_g[pid_tok[pid]].append((cik, x))
        tum.append((cik, x))
    for dct in (tr_g, tok_g):
        for v in dct.values():
            v.sort()
    tum.sort()
    tum_t = [x[0] for x in tum]

    def tr_ort(tr, t):
        v = tr_g.get(tr) or []
        i = bisect.bisect_left([x[0] for x in v], t)
        return (sum(x[1] for x in v[:i]) / i, i) if i else (None, 0)

    def tok_24(tok, t):
        v = [x[1] for x in tok_g.get(tok) or [] if t - 86400 <= x[0] < t]
        return sum(v) / len(v) if v else None

    def nabiz(t):
        i, j = bisect.bisect_left(tum_t, t - 6 * 3600), bisect.bisect_left(tum_t, t)
        v = [x[1] for x in tum[i:j]]
        return sum(v) / len(v) if len(v) >= 10 else None

    def sol24(t, su):
        j = bisect.bisect_left(sol_t, t - 86400)
        if j >= len(sol_t) or abs(sol_t[j] - (t - 86400)) > 3600 or not su:
            return None
        return su / sol_p[j] - 1

    E = []
    for pid, tr, a, _cik, s in kop:
        m = meta.get(pid)
        if not m or m[1] < 3000 or m[2] < 30000:
            continue
        tok, usd, lik, oz, su = m
        diger = {x[1] for x in tok_acilis[tok] if a - 1800 <= x[0] < a - 0.5 and x[1] != tr}
        tekrar = any(k and k < a and a - k <= 86400 for (aa, k) in trtok[(tr, tok)] if aa < a - 1)
        al, sat = oz.get("al5"), oz.get("sat5")
        E.append(dict(r=max(ALT, min(UST, s)), t=a, tr=tr, tok=tok, usd=usd, lik=lik, puan=oz.get("puan"),
                      trp=tr_ort(tr, a), tok24=tok_24(tok, a), nab=nabiz(a), sol=sol24(a, su), kal=len(diger), tekrar=tekrar,
                      saat=int(time.gmtime(a).tm_hour // 4), oran=usd / lik if lik else None,
                      f=dict(d1=oz.get("d1"), d24=oz.get("d24"), mcap=oz.get("mcap"), yas=oz.get("yas"),
                             hac=(oz.get("v24") / lik) if oz.get("v24") and lik else None,
                             alpay=(al / (al + sat)) if al is not None and sat is not None and (al + sat) > 0 else None)))
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    gun = (T[-1] - T[0]) / 86400
    gun2 = (T[-1] - orta) / 86400
    ilk = [e for e in E if e["t"] < orta]
    iki = [e for e in E if e["t"] >= orta]
    print(f"evren: kural büyüklüğü + kopya kolu n{len(E)} · {time.strftime('%m-%d', time.localtime(T[0]))} – "
          f"{time.strftime('%m-%d', time.localtime(T[-1]))} ({gun:.1f} gün; ikinci yarı {time.strftime('%m-%d %H:%M', time.localtime(orta))}+)")
    print(f"SOL: {sol_p[0]:.1f} -> {sol_p[-1]:.1f} $ (bu dönemde SOL yükseliş verisi azdır)")
    masa = lambda e: e["puan"] is None or e["puan"] >= 45  # noqa: E731

    print("\n== KIYAS")
    degerlendir("0a bütün evren", E, gun, orta)
    degerlendir("0b bugünkü masa süzgeci (puan ≥45 ya da puansız)", [e for e in E if masa(e)], gun, orta)

    print("\n== SABİT PARAMETRELİ FİKİRLER (bütün dönem)")
    degerlendir("1  masa süzgeci + geçmişi ≤ −%5 olan trader'ı ele",
                [e for e in E if masa(e) and not (e["trp"][1] >= 5 and e["trp"][0] <= -0.05)], gun, orta)
    degerlendir("2  tokenin son 24 sa kopya ort < 0 ise girme", [e for e in E if e["tok24"] is None or e["tok24"] >= 0], gun, orta)
    degerlendir("2' (kıyas) tokenin son 24 sa kopya ort < 0 OLANLAR", [e for e in E if e["tok24"] is not None and e["tok24"] < 0], gun, orta)
    degerlendir("4a SOL 24 sa değişimi > 0", [e for e in E if e["sol"] is not None and e["sol"] > 0], gun, orta)
    degerlendir("4a' (kıyas) SOL 24 sa değişimi ≤ 0", [e for e in E if e["sol"] is not None and e["sol"] <= 0], gun, orta)
    degerlendir("4b piyasa nabzı: son 6 sa kopya ort > 0", [e for e in E if e["nab"] is not None and e["nab"] > 0], gun, orta)
    degerlendir("4b' (kıyas) nabız ≤ 0", [e for e in E if e["nab"] is not None and e["nab"] <= 0], gun, orta)
    degerlendir("7  kalabalık: son 30 dk ≥2 başka trader", [e for e in E if e["kal"] >= 2], gun, orta)
    degerlendir("7' (kıyas) tek başına (0 başka trader)", [e for e in E if e["kal"] == 0], gun, orta)
    degerlendir("8  tekrar giriş (önceki gölge 24 sa içinde kapanmış)", [e for e in E if e["tekrar"]], gun, orta)
    degerlendir("8' (kıyas) ilk giriş", [e for e in E if not e["tekrar"]], gun, orta)

    print("\n== VERİDEN EŞİK SEÇEN FİKİRLER (eşik ilk yarıda seçildi; YALNIZ ikinci yarı)")
    # 3 saat
    sk = defaultdict(list)
    for e in ilk:
        sk[e["saat"]].append(e["r"])
    en2 = sorted(sk, key=lambda h: sum(sk[h]) / len(sk[h]) if len(sk[h]) >= 10 else -9, reverse=True)[:2]
    degerlendir(f"3  saat dilimi UTC {[f'{h * 4:02d}-{h * 4 + 4:02d}' for h in sorted(en2)]}", [e for e in iki if e["saat"] in en2],
                gun2, orta, True)

    # 5 token özellikleri ve 6 oran: üçte birlik dilimler
    def ucte(veri, deger):
        xs = sorted(v for v in (deger(e) for e in veri) if v is not None)
        return (xs[len(xs) // 3], xs[2 * len(xs) // 3]) if len(xs) >= 30 else None

    def dilim(v, s):
        return None if v is None else (0 if v < s[0] else (1 if v < s[1] else 2))

    # oz.* özellikleri 10 Kas'tan beri kaydediliyor: fikir 5 kendi döneminde ikiye bölünür
    FE = [e for e in E if any(v is not None for v in e["f"].values())]
    FT = sorted(e["t"] for e in FE)
    f_orta = FT[len(FT) // 2] if FT else orta
    f_ilk = [e for e in FE if e["t"] < f_orta]
    f_iki = [e for e in FE if e["t"] >= f_orta]
    f_gun2 = max(0.5, (FT[-1] - f_orta) / 86400) if FT else 1
    print(f"  (fikir 5 dönemi: özellikli n{len(FE)}, {time.strftime('%m-%d %H:%M', time.localtime(FT[0])) if FT else '-'}+; ikinci yarı "
          f"{time.strftime('%m-%d %H:%M', time.localtime(f_orta))}+)")
    aday = []
    for fad in ("d1", "d24", "mcap", "yas", "hac", "alpay"):
        s = ucte(f_ilk, lambda e, fad=fad: e["f"][fad])
        if not s:
            continue
        for d in range(3):
            xs = [e["r"] for e in f_ilk if dilim(e["f"][fad], s) == d]
            if len(xs) >= 15:
                aday.append((sum(xs) / len(xs), fad, d, s))
    aday.sort(reverse=True)
    if aday:
        o, fad, d, s = aday[0]
        ad = ["alt", "orta", "üst"][d]
        print(f"  (ilk yarıda seçilen: {fad} {ad} üçte bir, sınırlar {s[0]:.3g} / {s[1]:.3g}, ilk yarı ort {o * 100:+.1f}%)")
        degerlendir(f"5  token özelliği: {fad} {ad} üçte bir", [e for e in f_iki if dilim(e["f"][fad], s) == d], f_gun2, orta, True)
        degerlendir("5' (kıyas) aynı dönem, süzgeçsiz", f_iki, f_gun2, orta, True)
    s = ucte(ilk, lambda e: e["oran"])
    if s:
        sec = max(range(3), key=lambda d: (lambda xs: sum(xs) / len(xs) if xs else -9)([e["r"] for e in ilk if dilim(e["oran"], s) == d]))
        print(f"  (ilk yarıda seçilen: alım/likidite {['alt', 'orta', 'üst'][sec]} üçte bir, sınırlar {s[0]:.3g} / {s[1]:.3g})")
        degerlendir(f"6  alım/likidite oranı {['alt', 'orta', 'üst'][sec]} üçte bir", [e for e in iki if dilim(e["oran"], s) == sec],
                    gun2, orta, True)
    degerlendir("0c (kıyas) ikinci yarı, süzgeçsiz", iki, gun2, orta, True)

    print("\n== ÖZET")
    for ad, n, o, et in SONUC:
        print(f"  {ad[:52]:52s} n{n:4d} {'' if o is None else f'{o * 100:+6.2f}%':>8s}  {et}")
    print(f"  ADAY sayısı: {sum(1 for x in SONUC if x[3] == 'ADAY')}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.exit(main())
