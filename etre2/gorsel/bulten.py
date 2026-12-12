"""Telegram işlem bülteni görseli — BİLANÇO tasarımı (11 Kas), panel işlem ayrıntısı gibi.

Kısa pencerede biriken olaylar (alım, açılış, kapanış, ana para / kâr / kısmi satış, uyarı, para çekme, karar) TEK görselde.
Her olay: başlık + tutar · ne olduğunu söyleyen tek cümle · etiket/değer ızgarası (yatırılan, geri alınan, giriş/çıkış fiyatı,
katsayı, zirve, stop ve ana para seviyesi, likidasyon, ücret, kira, fonlama, gecikme, kayma, süre). Telefonda okunur boy.
Olaylara bot `_poz` (pozisyon satırı) ve `_kural` (canlı çıkış kuralları) ekler; yoksa olay verisiyle yetinilir.
"""
from __future__ import annotations

import json
import time

from ..kurallar import neden_tr
from ..yardim import sayi, sure, usd, yuzde
from .bilanco import ARTI, EKSI, GRAFIT, KAL, KURSUN, MUREKKEP, SATIR, SILIK, SPOT, Kagit
from .kart import tarih

W, PAD = 600, 24
SAG = W - PAD
UYARI = (161, 98, 7)

ACIKLAMA = {
    "stop": "Stop seviyesine indi; kalan pozisyon satıldı.",
    "sureli_kar": "Süreli kâr kuralı: süre dolduğunda kârdaydı, satıldı.",
    "kar_kilidi": "Kâr kilidi: fiyat zirveyi gördükten sonra yükseltilen tabana indi, kalan satıldı.",
    "sureli_stop": "Süreli stop: süre doldu ve zarardaydı, satıldı.",
    "borsa_stop": "Borsadaki yedek stop emri çalıştı; pozisyonu borsa kapattı.",
    "trader_satti": "Trader sattı; aynı oranda satıldı (ayna satış).",
    "maks_sure": "Azami süre sınırı doldu; pozisyon kapatıldı.",
    "hacim_bosaldi": "Tokenın işlem hacmi boşaldı; erken çıkıldı.",
    "zirve": "Zirveden geri çekilme sınırı aşıldı; kalan satıldı.",
    "trader_kapatti": "Trader pozisyonunu kapattı; aynı anda kapatıldı.",
    "trader_azaltti": "Trader pozisyonunu azalttı; aynı oranda azaltıldı.",
    "yon_degisti": "Trader yön değiştirdi; pozisyon kapatıldı.",
    "ters_sinyal": "Seçim ortalaması daha yüksek bir trader aynı coinde ters yönde açtı; pozisyon kapatıldı ve yön değiştirildi.",
    "elle": "Elle kapatıldı.",
    "likidasyon": "Likidasyon fiyatına ulaştı; teminat kaybedildi.",
    "trend_don": "Trend yönü döndü (6–40 gün, 9 dönemin çoğunluğu); pozisyon kapatıldı, yeni yönde açılır.",
    "trend_liste": "Coin aylık hacim listesinden çıktı (son 30 günde Hyperliquid'de en çok işlem gören 20 coin); pozisyon kapatıldı.",
    "trend_belirsiz": "Trend belirsiz: 9 dönemin oyu 5–4 bölündü; pozisyon kapatıldı, payı yönü net coinlere gider.",
    "trend_gecis": "Kopya sisteminden trend sistemine geçiş: eski kopya pozisyonu kapatıldı.",
}


def kural_seviye(m, cep: str | None = None) -> dict:
    """Bülten için canlı çıkış kuralları (bot ekler). 28 Kas: cep='kosucu' ise koşucu cebinin seviyeleri (ana para 2x, kademe
    4·8·16x) — önceden cep işlemlerinin bülteninde de büyük alım kuralının 1,5x / 3·6·12x seviyeleri yazıyordu."""
    A = m.ayar
    if cep == "kosucu":
        from .. import kurallar as KR
        K = KR.spot_kural_cep(KR.spot_kural(A), "kosucu")
        return {"stop": K.stop, "ana_x": K.ana_x, "merdiven": [x[0] for x in K.merdiven], "spot_saat": K.maks_saat,
                "kal_saat": A.get("kaldirac.secim_maks_saat"), "kal_stop": float(A.get("kaldirac.secim_stop_fiyat_pct") or 0),
                "zirve_pct": K.zirve_dusus * 100, "cep": "kosucu"}
    return {"stop": float(A.get("spot.stop_pct")) / 100, "ana_x": float(A.get("spot.ana_para_x")),
            "merdiven": [x[0] for x in (A.get("spot.merdiven") or [])], "spot_saat": A.get("spot.maks_saat"),
            "kal_saat": A.get("kaldirac.secim_maks_saat"), "kal_stop": float(A.get("kaldirac.secim_stop_fiyat_pct") or 0), "zirve_pct": float(A.get("spot.zirve_dusus_pct") or 0),
            "kal_aktif": bool(A.get("kaldirac.secim_aktif_cikis"))}


def _renk(v):
    if v is None or abs(v) < 1e-9:
        return MUREKKEP
    return ARTI if v > 0 else EKSI


def _fiyat(x):
    if not x:
        return "—"
    if x >= 1000:
        return "$" + sayi(x, 0)
    if x >= 1:
        return "$" + sayi(x, 3)
    from math import floor, log10
    return "$" + sayi(x, min(12, max(2, -int(floor(log10(abs(x)))) + 3)))


def _x(v) -> str:
    return "—" if v is None else sayi(v, 2) + "x"


def _kisa(s, n: int = 4) -> str:
    s = str(s or "")
    return s if len(s) <= 2 * n + 1 else f"{s[:n]}…{s[-n:]}"


def _tutar(x, birim: str, ondalik: int = 4, isaret: bool = False) -> str:
    """Hesap birimi tutarı: SOL kasada '0,1600 SOL', USDC kasada '$13,00' (ücret / kira gibi küçük tutarlar da $)."""
    if birim == "SOL":
        return f"{sayi(x or 0, ondalik, isaret)} SOL"
    return usd(x or 0, isaret, 2 if abs(x or 0) >= 1 else 3)


def _dj_trend(dj) -> bool:
    try:
        return bool(json.loads(dj or "{}").get("trend"))
    except (TypeError, ValueError):
        return False


def _satirlar(o: dict, kayit) -> dict | None:
    """Olay -> {renk, baslik, sag, sag_renk, aciklama, alanlar[(etiket, değer, renk)]}."""
    v = json.loads(o.get("veri") or "{}")
    if v.get("sembol"):
        s_ = str(v["sembol"])
        # 12 Ara: mint kısaltmasını (7Avg…pump) büyük harfe çevirmek base58 adresi bozuyordu; yalnız kısa semboller
        v["sembol"] = s_ if ("…" in s_ or len(s_) > 12) else s_.upper()
    tur, taraf = o["tur"], o.get("taraf")
    P, K = o.get("_poz") or {}, o.get("_kural") or {}
    rk = SPOT if taraf == "spot" else (KAL if taraf == "kaldirac" else MUREKKEP)
    mod = "GERÇEK" if v.get("gercek") else "SİM"
    M = MUREKKEP
    # spot hesap birimi (olay verisinden; eski kayıtlarda yok -> SOL). USDC'de tutarlar zaten $: ikinci birim yazılmaz.
    birim = str(v.get("birim") or (v.get("h") or {}).get("birim") or "SOL").upper()
    sol_b = birim == "SOL"
    if tur == "acilis" and taraf == "spot":
        g = v.get("fiyat")
        alan = [("Yatırılan", f"{usd(v.get('usd'))} · {sayi(v.get('sol'), 4)} SOL" if sol_b else usd(v.get("usd")), M),
                ("Kasa payı", f"%{sayi(v.get('kasa_pct') or 0, 0 if float(v.get('kasa_pct') or 0) >= 3 else 1)}", M),
                ("Giriş fiyatı", _fiyat(g), M), ("Trader fiyatı", _fiyat(v.get("trader_fiyat")), M),
                ("Bant", yuzde(v.get("bant_fark"), 2), M), ("Kayma", yuzde(v.get("kayma"), 2), M),
                ("Gecikme", f"{sayi(v.get('gecikme') or 0, 1)} sn", M), ("Kaynak", str(v.get("kaynak") or "—"), M)]
        if K and g:
            alan += [("Stop seviyesi", f"{_fiyat(g * (1 - K['stop']))} · −%{sayi(K['stop'] * 100, 0)}", EKSI),
                     ("Ana para seviyesi", f"{_fiyat(g * K['ana_x'])} · {_x(K['ana_x'])}", ARTI),
                     ("Kademeler", "·".join(sayi(x, 0) for x in K.get("merdiven") or []) + "x", M),
                     ("Süre sınırı", f"{sayi(K.get('spot_saat') or 48, 0)} sa", M)]
        alan += [("Ücret", _tutar(v.get("ucret"), birim, 5), KURSUN), ("Kira", f"{_tutar(v.get('kira'), birim, 4)} · iade", KURSUN),
                 ("Mod", mod, M), ("Mint", _kisa(v.get("mint")), KURSUN)]
        kp = float(v.get("kasa_pct") or 0)
        kosucu = v.get("kural") == "cep_kosucu"            # 28 Kas: spot cepleri (spot/cep.py)
        secim = v.get("kural") == "cep_secim"              # 29 Kas: seçim cebi (trader kendi kopya getirisine göre seçili)
        return {"renk": rk, "baslik": f"Spot alım · {'koşucu cebi · ' if kosucu else 'seçim cebi · ' if secim else ''}{v.get('sembol')}",
                "sag": usd(v.get("usd")), "sag_renk": M,
                "aciklama": f"{v.get('trader')} {usd(v.get('trader_usd'), ondalik=0)} aldı; "
                            + ("koşucu cebinin süzgecinden geçti (küçük piyasa değeri, yüksek puanlı trader); kasa payı "
                               if kosucu else "seçim cebi: bu trader'ın son haftalardaki kopyası artıda (ölçülmüş kopya getirisine göre seçili); kasa payı "
                               if secim else "giriş kuralları sağlandı; kasa payı ")
                            + f"%{sayi(kp, 0 if kp >= 3 else 1)} ile kopyalandı." + (" Deneme koltuğu: yarım tutar." if v.get("deneme") else ""),
                "alanlar": alan}
    if tur == "acilis":
        g, liq = v.get("fiyat"), v.get("likidasyon")
        uz = abs(g - liq) / g if g and liq else None
        yon = "long" if v.get("yon") == "long" else "short"
        if str(v.get("trader") or "").upper() == "TREND":
            # 6 Ara: trend modu — trader yok; yön 7/14/30 gün çoğunluğu, çıkış yalnız yön dönünce (borsada yedek stop durur)
            alan = [("Teminat", usd(v.get("teminat")), M), ("Büyüklük", usd(v.get("notional")), M),
                    ("Kaldıraç", f"{sayi(v.get('kaldirac') or 1, 0)}x · izole", M), ("Giriş fiyatı", _fiyat(g), M),
                    ("Likidasyon", f"{_fiyat(liq)}" + (f" · %{sayi(uz * 100, 0)} uzakta" if uz is not None else ""), EKSI),
                    ("Yön kuralı", "6–40 gün, 9 dönemin çoğunluğu (5–4 ise belirsiz)", M),
                    ("Çıkış planı", "yön dönünce çevrilir · borsada yedek stop", M),
                    ("Ücret", usd(v.get("ucret")), KURSUN), ("Mod", mod, M)]
            return {"renk": rk, "baslik": f"Trend açılış · {v.get('sembol')} {yon}", "sag": usd(v.get("teminat")), "sag_renk": M,
                    "aciklama": f"{v.get('sembol')} fiyatı 6–40 gün arasındaki dönemlerin çoğunda "   # 12 Ara: eski metin 7/14/30 gündü
                                f"{'yukarıda' if yon == 'long' else 'aşağıda'}; trend yönünde {yon} açıldı.",
                    "alanlar": alan}
        alan = [("Teminat", usd(v.get("teminat")), M), ("Büyüklük", usd(v.get("notional")), M),
                ("Kaldıraç", f"{sayi(v.get('kaldirac') or 1, 0)}x · izole", M), ("Trader kaldıracı", f"{sayi(v.get('trader_kaldirac') or 0, 0)}x", M),
                ("Giriş fiyatı", _fiyat(g), M), ("Trader fiyatı", _fiyat(v.get("trader_fiyat")), M),
                ("Bant", yuzde(v.get("bant_fark"), 2), M), ("Gecikme", f"{sayi(v.get('gecikme') or 0, 1)} sn", M),
                ("Likidasyon", f"{_fiyat(liq)}" + (f" · %{sayi(uz * 100, 0)} uzakta" if uz is not None else ""), EKSI),
                ("Çıkış planı", ("trader kapatınca · aktif çıkış (süreli kâr / stop, zirve)" if (K or {}).get("kal_aktif") else
                                 f"trader kapatınca · fiyat %{sayi(float((K or {}).get('kal_stop') or 0), 0)} aleyhe stop"
                                 if float((K or {}).get('kal_stop') or 0) > 0 else "trader kapatınca · stop yok"), M),
                ("Süre sınırı", f"{sayi(168 if (K or {}).get('kal_aktif') else (K or {}).get('kal_saat') or 48, 0)} sa", M), ("Ücret", usd(v.get("ucret")), KURSUN), ("Mod", mod, M)]
        bant = v.get("cep") == "bant"                       # 28 Kas: kaldıraç bant cebi (kaldirac/cep.py)
        return {"renk": rk, "baslik": f"Kaldıraç açılış · {'bant cebi · ' if bant else ''}{v.get('sembol')} {yon}", "sag": usd(v.get("teminat")), "sag_renk": M,
                "aciklama": f"{v.get('trader')} {v.get('sembol')} {yon} açtı; {'bant cebi (seçim eşiğinin hemen altı)' if bant else 'seçimli kopya kuralıyla'} aynı yönde, "
                            f"{sayi(v.get('kaldirac') or 1, 0)}x ile açıldı." + (" Deneme: yarım tutar." if v.get("deneme") else ""),
                "alanlar": alan}
    if tur == "kapanis":
        p, kod = v.get("pnl_usd"), v.get("neden") or ""
        acik = ACIKLAMA.get(kod) or (neden_tr(kod) + ".")
        if taraf == "spot":
            h = v.get("h") or {}
            alan = [("Yatırılan", usd(h.get("yatirilan_usd")), M), ("Geri alınan", usd(h.get("geri_usd")), M),
                    ("Sonuç", f"{usd(p, True)} · {sayi(h.get('kz_sol') or v.get('pnl_sol') or 0, 4, True)} SOL" if sol_b else usd(p, True),
                     _renk(p)),
                    ("Sonuç %", yuzde(v.get("sonuc"), 1), _renk(p)),
                    ("Giriş fiyatı", _fiyat(P.get("giris_fiyat")), M), ("Son satış fiyatı", _fiyat(v.get("fiyat")), M),
                    ("Çıkış katsayısı", _x(v.get("x")), M), ("Zirve", _x(P.get("zirve")), M),
                    ("Süre", sure(v.get("sure")), M), ("Çıkış", neden_tr(kod), M),
                    ("Ücret", _tutar(h.get("ucret_sol"), birim, 5), KURSUN),
                    ("Kira iadesi", _tutar(h.get("kira_sol") or v.get("kira"), birim, 4), KURSUN),
                    ("Trader", str(v.get("trader") or "—"), M), ("Mod", mod, M)]
            return {"renk": rk, "baslik": f"Spot kapandı · {v.get('sembol')}", "sag": usd(p, True), "sag_renk": _renk(p),
                    "aciklama": acik + f" Yatırılan {usd(h.get('yatirilan_usd'))}, geri alınan {usd(h.get('geri_usd'))}.", "alanlar": alan}
        tem = v.get("teminat") or 0
        g, c = v.get("giris"), v.get("fiyat")
        # 12 Ara: trend kapanış olayında trader alanı "?" geliyordu -> başlık "Kaldıraç kapanış", Trader "?" basılıyordu
        trend_mi = str(v.get("trader") or "").upper() == "TREND" or kod.startswith("trend_") or _dj_trend(P.get("durum_json"))
        fd = (c / g - 1) if g and c else None
        alan = [("Teminat", usd(tem), M), ("Geri dönen", usd(tem + (p or 0)), M),
                ("Sonuç", usd(p, True), _renk(p)), ("Sonuç % (teminata)", yuzde(v.get("sonuc"), 1), _renk(p)),
                ("Giriş → çıkış", f"{_fiyat(g)} → {_fiyat(c)}", M), ("Fiyat değişimi", yuzde(fd, 2), M),
                ("Kaldıraç", f"{sayi(v.get('kaldirac') or 1, 0)}x", M), ("Süre", sure(v.get("sure")), M),
                ("Ücret", usd(v.get("ucret_top")), KURSUN), ("Fonlama", usd(-(v.get("funding") or 0), True), KURSUN),
                ("Trader", "trend" if trend_mi else str(v.get("trader") or "—"), M), ("Mod", mod, M)]
        yon = "long" if v.get("yon") == "long" else "short"
        return {"renk": rk, "baslik": f"{'Trend' if trend_mi else 'Kaldıraç'} kapanış · {v.get('sembol')} {yon}", "sag": usd(p, True), "sag_renk": _renk(p),
                "aciklama": acik, "alanlar": alan}
    if tur == "kismi":
        n = v.get("neden") or ""
        oran = f"%{sayi((v.get('oran') or 0) * 100, 0)}"
        if taraf == "spot":
            h = v.get("h") or {}
            if n == "ana_para":
                b, acik = "ana para alındı", (f"Fiyat {_x(v.get('x'))} oldu; pozisyonun {oran}'i satıldı ve yatırılan para geri alındı. "
                                              "İçeride kalan kısım artık kârdan; zarar riski kalmadı.")
            elif n.startswith("kar_"):
                b, acik = "kâr satışı", f"Kâr kademesi: fiyat {_x(v.get('x'))} oldu, kalanın {oran}'i satıldı."
            else:
                b, acik = "kısmi satış", f"{neden_tr(n)}: pozisyonun {oran}'i satıldı (ayna satış)."
            alan = [("Bu satışta geri alınan", usd(v.get("gelen_usd")), ARTI), ("Satılan oran", oran, M),
                    ("Fiyat", _fiyat(v.get("fiyat")), M), ("Katsayı", _x(v.get("x")), M),
                    ("Toplam yatırılan", usd(h.get("yatirilan_usd")), M), ("Toplam geri alınan", usd(h.get("geri_usd")), M),
                    ("İçeride", f"{usd(h.get('ic_usd'))} · %{sayi((h.get('ic_pay') or 0) * 100, 0)}", M),
                    ("İçerideki K/Z", yuzde(h.get("ic_kz_pct"), 1), _renk(h.get("ic_kz_pct"))),
                    ("İşlem toplamı", f"{usd(h.get('kz_usd'), True)} · {yuzde(h.get('kz_pct'), 1)}", _renk(h.get("kz_usd"))),
                    ("Süre", sure(v.get("sure")), M), ("Trader", str(v.get("trader") or "—"), M), ("Mod", mod, M)]
            return {"renk": rk, "baslik": f"Spot {b} · {v.get('sembol')}", "sag": usd(v.get("gelen_usd")), "sag_renk": ARTI,
                    "aciklama": acik, "alanlar": alan}
        alan = [("Kapatılan oran", oran, M), ("Bu parçanın K/Z", usd(v.get("parca_pnl"), True), _renk(v.get("parca_pnl"))),
                ("Fiyat", _fiyat(v.get("fiyat")), M), ("Kaldıraç", f"{sayi(v.get('kaldirac') or 1, 0)}x", M),
                ("Süre", sure(v.get("sure")), M), ("Trader", str(v.get("trader") or "—"), M), ("Mod", mod, M)]
        b = "ana para alındı" if n == "ana_para" else "azaltma"
        return {"renk": rk, "baslik": f"Kaldıraç {b} · {v.get('sembol')}", "sag": usd(v.get("parca_pnl"), True),
                "sag_renk": _renk(v.get("parca_pnl")),
                "aciklama": f"{ACIKLAMA.get(n) or neden_tr(n)} Pozisyonun {oran}'i kapatıldı, kalan açık.", "alanlar": alan}
    if tur in ("uyari", "cekim", "karar", "ara") or (tur == "sistem" and (o.get("onem") or 0) >= 2):
        et = {"uyari": "Uyarı", "cekim": "Para çekme", "karar": "Karar", "ara": "Fren", "sistem": "Sistem"}[tur]
        return {"renk": UYARI if tur == "uyari" else MUREKKEP, "baslik": et, "sag": "", "sag_renk": GRAFIT,
                "aciklama": o.get("metin") or "", "alanlar": []}
    return None


def ciz_bulten(olaylar: list[dict], kayit, ozet: str) -> bytes | None:
    """Biriken olaylar tek görselde (en çok 10 olay; bot zaten 10'da gönderir)."""
    kartlar = [k for k in (_satirlar(o, kayit) for o in olaylar) if k][:10]
    if not kartlar:
        return None
    olc = Kagit(W, 10)
    for k in kartlar:
        k["_ac"] = olc.sar(k["aciklama"], W - 2 * PAD - 20, 14.5)[:6]
    H = int((140 + sum(70 + 22 * len(k["_ac"]) + 46 * ((len(k["alanlar"]) + 1) // 2) for k in kartlar) + 60) * 1.1) + 200
    t = Kagit(W, H)
    y = 24
    t.logo(PAD, y, 26)
    t.yazi(PAD + 108, y + 4, "işlem bülteni", 15, GRAFIT)
    t.yazi(SAG, y + 6, tarih(time.time()), 13, GRAFIT, mono=True, sag=True)
    y += 46
    t.cizgi(PAD, SAG, y, MUREKKEP)
    y += 14
    t.yazi(PAD, y, ozet, 14, GRAFIT, genislik=W - 2 * PAD)
    y += 30
    sutun = (W - 2 * PAD - 20) / 2
    for k in kartlar:
        t.cizgi(PAD, SAG, y, SATIR)
        y += 16
        t.kare(PAD, y + 6, 10, 10, k["renk"], 2)
        sag_w = t.yazi(SAG, y, k["sag"], 17, k["sag_renk"], mono=True, sag=True, kalin=500) if k["sag"] else 0
        t.yazi(PAD + 20, y, k["baslik"], 17, kalin=600, genislik=W - 2 * PAD - 20 - sag_w - 12)
        y += 32
        for s_ in k["_ac"]:
            t.yazi(PAD + 20, y, s_, 14.5, MUREKKEP)
            y += 22
        if k["alanlar"]:
            y += 8
            for i, (et, d, rk) in enumerate(k["alanlar"]):
                x = PAD + 20 + (i % 2) * sutun
                yy = y + (i // 2) * 46
                t.yazi(x, yy, et, 12.5, GRAFIT, genislik=sutun - 10)
                t.yazi(x, yy + 18, d, 14, rk, mono=True, genislik=sutun - 10)
            y += ((len(k["alanlar"]) + 1) // 2) * 46
        y += 10
    t.cizgi(PAD, SAG, y, MUREKKEP)
    t.yazi(PAD, y + 14, f"{len(kartlar)} olay · 45 sn'de toplanır · tümü panelde İşlemler'de", 12.5, SILIK, mono=True)
    return t.bitir(y + 44)
