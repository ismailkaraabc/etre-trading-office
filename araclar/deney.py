"""Deney kaydı (19 Kas, kullanıcı: "sistem devam etsin, sürekli geliştirmek, denemek, optimize etmek istiyorum"). Salt okunur.

Her hipotez ÖNCEDEN yazılır: kayıt anı, ölçülen grup, karşılaştırma grubu, en az örnek ve karar ölçütü. Değerlendirme yalnız kayıt
anından SONRA açılan gölgelerle yapılır (sonradan kova seçme / çoklu test yanlılığı olmasın). Durum:
  BEKLE   örnek yetmedi            GEÇTİ   ölçüt tuttu -> öneri kullanıcıya kanıtıyla sunulur (kural kendiliğinden DEĞİŞMEZ)
  KALDI   örnek yetti, ölçüt tutmadı -> fikir kapanır
Yeni fikir: DENEYLER listesine ekle (kayıt = eklendiği an). Akşam kontrolü (aksam_kontrol.py) bölüm 9'da özetler.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\deney.py"""
from __future__ import annotations

import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

TREND_UST_TS = time.mktime((2026, 11, 27, 1, 59, 0, 0, 0, -1))   # 27 Kas: spot.trend_maks_pct 10 canlıda (masa %10+ yükselen tokene girmez)
TREND_UST = 0.10

KOK = Path(__file__).resolve().parent.parent


def _ts(gun, saat=0, dk=0):
    return time.mktime((2026, 11, gun, saat, dk, 0, 0, 0, -1))


def _gecer19(v) -> bool:
    """19 Kas süzgeçleri (likidite ≤ 1 M $, havuz ≥ 7 gün; yaş bilinmiyorsa geçer). Puan / trend / tutar zaten _spot kümesinde."""
    return v["lik"] <= 1e6 and (v.get("yas") is None or float(v["yas"]) >= 168) and v["kal"] < 30   # 21 Kas: + 24 sa kalabalık (Gemini)


# ------------------------------------------------------------------ hipotezler (ÖNCEDEN yazılı ölçütler)
DENEYLER = [
    dict(ad="kalabalik_30_79", taraf="spot", kayit=_ts(19, 22, 45), kol="kopya",
         aciklama="Tokene önceki 24 sa'te 30–79 farklı izlenen trader girmişse girmek zarar mı",
         test=lambda v: 30 <= v["kal"] < 80, karsi=lambda v: v["kal"] < 30, min_n=30, min_tok=8,
         olcut="test ort < −%5 ve GA üst < 0", gecti=lambda t, k: t["ort"] < -0.05 and t["hi"] < 0,
         oneri="kalabalık 30+ tokende yeni giriş yok"),
    # 21 Kas (dış göz / Gemini): ÖLÇÜLEMEZ — 'kopya' kolu gerçek teklif bant_ust_pct (%3) üstündeyse hiç açılmıyor (spot/lab.py
    # _kopya_karar 'bant_ust'), test kümesi yapısal olarak boş kalır. Pasif; bant genişletme sorusu başka yolla ölçülmeli.
    dict(ad="bant_ust_3_10", taraf="spot", kayit=_ts(19, 21, 30), kol="kopya", pasif="kopya kolu %3 üstünde açılmıyor",
         aciklama="Fiyat trader'ın %3–10 üstündeyken (bant dışı) girmek, bant içinden iyi mi",
         test=lambda v: 0.03 < v["fark"] <= 0.10, karsi=lambda v: v["fark"] <= 0.03, min_n=50, min_tok=15,
         olcut="test ort ≥ karşı + 3 puan ve GA alt > 0", gecti=lambda t, k: t["ort"] >= k["ort"] + 0.03 and t["lo"] > 0,
         oneri="spot.bant_ust_pct 3 -> 10"),
    dict(ad="lik_1m_ustu", taraf="spot", kayit=_ts(19, 21, 30), kol="kopya",
         aciklama="Likiditesi 1 M $ üstü tokenlerde kopya eksi mi",
         test=lambda v: v["lik"] >= 1e6, karsi=lambda v: v["lik"] < 1e6, min_n=100, min_tok=15,
         olcut="test GA üst < 0", gecti=lambda t, k: t["hi"] < 0, oneri="likidite 1 M $ üstü tokende yeni giriş yok"),
    dict(ad="lik_250k_1m", taraf="spot", kayit=_ts(19, 21, 30), kol="kopya",
         aciklama="Likiditesi 250 bin–1 M $ tokenler artıda mı",
         test=lambda v: 2.5e5 <= v["lik"] < 1e6, karsi=lambda v: v["lik"] < 2.5e5 or v["lik"] >= 1e6, min_n=100, min_tok=20,
         olcut="test GA alt > 0", gecti=lambda t, k: t["lo"] > 0, oneri="bu bantta boyu büyüt (ör. ×1,5)"),
    dict(ad="son6_kotu", taraf="spot", kayit=_ts(19, 22, 5), kol="kopya",
         aciklama="Trader'ın giriş anından önceki son 6 gölgesinin kırpık toplamı ≤ −%50 ise kopya daha mı kötü (ZAHO786 / cryptocoinking)",
         test=lambda v: v["s6n"] == 6 and v["s6"] <= -0.5, karsi=lambda v: v["s6n"] == 6 and v["s6"] > -0.5, min_n=50, min_tok=15,
         olcut="test ort ≤ karşı − 3 puan ve GA üst < 0", gecti=lambda t, k: t["ort"] <= k["ort"] - 0.03 and t["hi"] < 0,
         oneri="son 6 gölge toplamı −%50 ve altıysa havuzdan kopyalama"),
    # 21 Kas (dış göz / Gemini): eski kurallı 'ana' kolu yerine canlı masanın ikizi 'canli' kolu (20 Kas 00:11'den beri; kayıt
    # öncesi gölgeler zaten sayılmıyor). BTC'den arındırma YOK: iki grup aynı dönemde, ama net sınırı yönle ilişkili -> yorumda dikkat.
    # 21 Kas (dış göz / Gemini derin inceleme): yürürlükteki süzgeçlerden (1 M $ ve genç havuz dahil) GEÇEN kümede.
    # Kesit tablosunda pump kaynağı −%15,7 (n22, 12 token, iki yarı eksi) ve d5 ≥ +%15 −%18 (n29) idi; ama süzgeçten geçenlerde
    # pump n5 −%18,5, d5 n8 +%0,9 -> kural için yetmez, ölçülür.
    dict(ad="pump_kaynak", taraf="spot", kayit=_ts(21, 1, 25), kol="kopya",
         aciklama="Süzgeçten geçen kümede pump.fun akışından (zincir-pump) gelen sinyaller zarar mı",
         test=lambda v: v["kaynak"] == "zincir-pump" and _gecer19(v), karsi=lambda v: v["kaynak"] != "zincir-pump" and _gecer19(v),
         min_n=30, min_tok=10, olcut="test ort ≤ karşı − 5 puan ve GA üst < 0", gecti=lambda t, k: t["ort"] <= k["ort"] - 0.05 and t["hi"] < 0,
         oneri="zincir-pump kaynaklı sinyalde yeni giriş yok"),
    dict(ad="d5_sicrama", taraf="spot", kayit=_ts(21, 1, 25), kol="kopya",
         aciklama="Süzgeçten geçen kümede son 5 dk'da ≥ +%15 yükselmiş tokene girmek zarar mı",
         test=lambda v: (v["d5"] or 0) >= 0.15 and _gecer19(v), karsi=lambda v: not ((v["d5"] or 0) >= 0.15) and _gecer19(v),
         min_n=30, min_tok=10, olcut="test ort ≤ karşı − 5 puan ve GA üst < 0", gecti=lambda t, k: t["ort"] <= k["ort"] - 0.05 and t["hi"] < 0,
         oneri="son 5 dk'da +%15 ve üstü yükselmiş tokende yeni giriş yok"),
    # 24 Kas (kullanıcı; dış göz): bekçide çoklu balina teklif −%2,0 n99 ↔ tek alıcı −%5,9 n141 (süzgeçsiz). Süzgeçten geçen kümede ölçülür.
    dict(ad="coklu_balina", taraf="spot", kayit=_ts(23, 18, 52), kol="kopya",
         aciklama="Süzgeçten geçen kümede, önceki 30 dk'da başka bir izlenen trader da ≥3000 $ aldıysa sonuç daha mı iyi",
         test=lambda v: v["cb"] and _gecer19(v), karsi=lambda v: not v["cb"] and _gecer19(v), min_n=40, min_tok=12,
         olcut="test ort ≥ karşı + 4 puan ve fark iki grupta GA ayrık (test GA alt > karşı ort)",
         gecti=lambda t, k: t["ort"] >= k["ort"] + 0.04 and t["lo"] > k["ort"],
         oneri="çoklu balina alımlarında boyu büyüt (ör. ×1,5) / tek alıcıda küçült"),
    # 25 Kas (kullanıcı: "çok x'li işlemler yakalanmıyor"; olcum_spot_firsat.py): büyük kazançların 44/54'ü 7 günden genç havuzda;
    # gerçek teklif bant içindeyken o küme −%16 (n37), teklif trader fiyatının %25–60 üstündeyken dolaylı hesapla +%23 (n63 / 23
    # token, yarılar +16 / +29, GA [−14, +61] — kanıt değil). Yeni 'kopyab' kolu bunu doğrudan ölçer (25 Kas 22:40'tan beri).
    dict(ad="genc_momentum", taraf="spot", kayit=_ts(25, 22, 40), kol="kopyab", suzgecsiz=True,
         aciklama="1 günden genç havuzda, gerçek teklif trader fiyatının %25+ üstündeyken (fiyat kaçarken) o tekliften girmek artıda mı",
         test=lambda v: v.get("yas") is not None and float(v["yas"]) < 24 and v["lik"] <= 1e6 and v["kal"] < 30 and (v.get("kx") or 0) > 0.25,
         karsi=lambda v: v.get("yas") is not None and float(v["yas"]) < 24 and v["lik"] <= 1e6 and v["kal"] < 30 and (v.get("kx") or 0) <= 0.25,
         min_n=60, min_tok=20, olcut="test ort > 0, en iyi 3 hariç ort > 0 ve GA alt > 0", gecti=lambda t, k: t["ort"] > 0 and t["lo"] > 0,
         oneri="genç havuz + kaçan fiyat girişi: pilot boyla ayrı kural (spot genç havuz süzgecine istisna)"),
    dict(ad="kal_net_siniri", taraf="kaldirac", kayit=_ts(19, 23, 10), kol="canli",
         aciklama="Long/short dengesi (net ≤ 4) yüzünden atlanan sinyaller açılanlardan iyi mi",
         test="net_siniri", karsi="acildi", min_n=60, min_tok=15,
         olcut="test ort ≥ karşı + 0,5 puan ve GA alt > 0", gecti=lambda t, k: t["ort"] >= k["ort"] + 0.005 and t["lo"] > 0,
         oneri="kaldirac.secim_net 4 -> 6"),
]


# ------------------------------------------------------------------ veri
def _ga(x, tok, tekrar=1000):
    by = defaultdict(list)
    for a, b in zip(x, tok):
        by[b].append(a)
    k = list(by)
    if len(k) < 3:
        return float("nan"), float("nan")
    r = random.Random(7)
    m = sorted(st.mean([v for kk in r.choices(k, k=len(k)) for v in by[kk]]) for _ in range(tekrar))
    return m[int(tekrar * 0.025)], m[int(tekrar * 0.975)]


def _ozet(X):
    if not X:
        return dict(n=0, tok=0, ort=float("nan"), med=float("nan"), lo=float("nan"), hi=float("nan"))
    s = [v["s"] for v in X]
    lo, hi = _ga(s, [v["tok"] for v in X])
    return dict(n=len(s), tok=len({v["tok"] for v in X}), ort=st.mean(s), med=st.median(s), lo=lo, hi=hi)


def _spot(c, kol, bas):
    alim = defaultdict(list)
    for r in c.execute("SELECT varlik, ts, trader_id, usd FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>=1000 AND kaynak!='zincir-pump'"
                       " AND ts>=?", (bas - 86400,)):
        alim[r[0]].append((r[1], r[2], r[3]))
    for v in alim.values():
        v.sort()
    zaman = {k: [x[0] for x in v] for k, v in alim.items()}

    def kal(tok, t):
        z = zaman.get(tok) or []
        i, j = bisect.bisect_left(z, t - 86400), bisect.bisect_left(z, t - 1)
        return len({alim[tok][q][1] for q in range(i, j)})

    def cb(tok, t, tr):
        """24 Kas: çoklu balina — önceki 30 dk'da BAŞKA bir izlenen trader aynı tokene ≥3000 $ aldı mı (bekçi tanımı)."""
        z = zaman.get(tok) or []
        i, j = bisect.bisect_left(z, t - 1800), bisect.bisect_left(z, t - 1)
        return any(alim[tok][q][1] != tr and (alim[tok][q][2] or 0) >= 3000 for q in range(i, j))

    gec = defaultdict(list)      # trader -> [(cikis_ts, kırpık sonuç)] — oda testi gibi kazanç +%30'la sınırlı
    for tr, sn, ct in c.execute("SELECT trader_id, sonuc, cikis_ts FROM lab_sonuc WHERE taraf='spot' AND kol='ana' AND sonuc IS NOT NULL"
                                " AND cikis_ts IS NOT NULL AND kaynak='v2' AND cikis_ts>=?", (bas - 30 * 86400,)):
        gec[tr].append((ct, min(0.30, max(-1.0, sn))))
    for v in gec.values():
        v.sort()
    gz = {k: [x[0] for x in v] for k, v in gec.items()}

    def son6(tr, t):
        i = bisect.bisect_left(gz.get(tr) or [], t)
        L = gec[tr][max(0, i - 6):i]
        return sum(x[1] for x in L), len(L)

    out = []
    for r in c.execute("SELECT l.sonuc, l.acilis_ts t, l.trader_id tr, p.varlik, p.giris_fiyat g, p.durum_json, s.usd, s.fiyat_usd tf, s.kaynak FROM lab_sonuc l"
                       " JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol=?"
                       " AND l.kaynak='v2' AND l.acilis_ts>=? AND l.sonuc IS NOT NULL", (kol, bas)):
        if (r["usd"] or 0) < 3000 or not r["g"] or not r["tf"]:
            continue
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            continue
        oz = d.get("oz") or {}
        puan, m = oz.get("puan"), oz.get("m")
        if float(d.get("lik") or 0) < 30000 or d.get("kontrol"):
            continue
        if not ((puan is None or puan >= 45) and (m is None or m > 0)):      # masanın girdiği küme
            continue
        if m is not None and m >= TREND_UST and r["t"] >= TREND_UST_TS:      # 27 Kas'tan beri masa bunlara girmez
            continue
        s6, s6n = son6(r["tr"], r["t"])
        out.append(dict(s=max(-1.0, min(10.0, r["sonuc"])), tok=r["varlik"], t=r["t"], lik=float(d.get("lik") or 0),
                        fark=r["g"] / r["tf"] - 1, kal=kal(r["varlik"], r["t"]), s6=s6, s6n=s6n,
                        kaynak=r["kaynak"], d5=oz.get("d5"), yas=oz.get("yas"), cb=cb(r["varlik"], r["t"], r["tr"]),
                        kx=d.get("kx")))
    return out


def _kaldirac(c, bas, kol="ana"):
    ikiz = {}
    for sid, s, lev, tok in c.execute("SELECT p.sinyal_id, l.sonuc, p.kaldirac, p.varlik FROM pozisyon p JOIN lab_sonuc l ON l.pozisyon_id=p.id"
                                      " AND l.kol=? WHERE p.taraf='kaldirac' AND p.defter='lab'"
                                      " AND p.sinyal_id IS NOT NULL AND l.sonuc IS NOT NULL AND p.acilis_ts>=?", (kol, bas)):
        if lev:
            ikiz[sid] = (s / lev, tok)
    G = defaultdict(list)
    for sid, karar, neden, ts in c.execute("SELECT id, karar, karar_neden, ts FROM sinyal WHERE taraf='kaldirac' AND ts>=?"
                                           " AND (karar='acildi' OR karar_neden IN ('secim_siniri','net_siniri'))", (bas,)):
        if sid in ikiz:
            G["acildi" if karar == "acildi" else neden].append(dict(s=ikiz[sid][0], tok=ikiz[sid][1], t=ts))
    return G


def degerlendir(db: Path | None = None) -> list[dict]:
    c = sqlite3.connect(f"file:{db or KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    sonuc = []
    onbellek = {}
    for d in DENEYLER:
        if d["taraf"] == "spot":
            # 25 Kas: her (kol, kayıt anı) için ayrı tam tarama yapılıyordu (değerlendirme ~4 dk); kol başına EN ERKEN kayıttan
            # tek tarama, sonra deneyin kendi kayıt anına göre süzme — sonuç aynı (kalabalık / son6 geçmişi daha erkenden okunur).
            anahtar = ("spot", d["kol"])
            if anahtar not in onbellek:
                onbellek[anahtar] = _spot(c, d["kol"], min(x["kayit"] for x in DENEYLER if x["taraf"] == "spot" and x["kol"] == d["kol"]))
            X = [v for v in onbellek[anahtar] if v["t"] >= d["kayit"]]
            t, k = _ozet([v for v in X if d["test"](v)]), _ozet([v for v in X if d["karsi"](v)])
        else:
            G = _kaldirac(c, d["kayit"], d.get("kol", "ana"))
            t, k = _ozet(G[d["test"]]), _ozet(G[d["karsi"]])
        yeter = t["n"] >= d["min_n"] and t["tok"] >= d["min_tok"]
        durum = "PASİF" if d.get("pasif") else "BEKLE" if not yeter else ("GEÇTİ" if d["gecti"](t, k) else "KALDI")
        sonuc.append(dict(ad=d["ad"], durum=durum, test=t, karsi=k, d=d))
    c.close()
    return sonuc


def yaz(sonuc: list[dict]):
    for r in sonuc:
        d, t, k = r["d"], r["test"], r["karsi"]
        pc = (lambda x: "—" if x != x else f"{100 * x:+.2f}%")
        print(f"  [{r['durum']:5s}] {d['ad']:16s} test n{t['n']}/{d['min_n']} tok {t['tok']}/{d['min_tok']} ort {pc(t['ort'])} "
              f"GA[{pc(t['lo'])},{pc(t['hi'])}] · karşı n{k['n']} ort {pc(k['ort'])} · kayıt {time.strftime('%d.%m %H:%M', time.localtime(d['kayit']))}")
        if r["durum"] == "GEÇTİ":
            print(f"          ÖNERİ (kanıtla kullanıcıya): {d['oneri']}  — ölçüt: {d['olcut']}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print("DENEYLER (ön kayıtlı; yalnız kayıttan sonraki gölgeler; kural kendiliğinden değişmez)")
    for d in DENEYLER:
        print(f"  · {d['ad']}: {d['aciklama']} — ölçüt: {d['olcut']}; en az {d['min_n']} örnek / {d['min_tok']} token")
    print()
    yaz(degerlendir())


if __name__ == "__main__":
    main()
