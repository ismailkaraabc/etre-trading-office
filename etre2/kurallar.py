"""Çıkış kuralları — saf fonksiyonlar. Ana defter (para) ve lab gölgesi AYNI fonksiyonu kullanır: lab = ikiz.

Spot (oranlar maliyete göre, SOL cinsinden):
  x       = şimdiki fiyat / giriş fiyatı
  toplam  = gerçekleşen (satılan kısımlardan dönen / maliyet) + kalan_oran × x
Kaldıraç (teminata göre):
  r       = (gerçekleşen kâr + açık kâr − ücret − funding) / teminat     (0 = başabaş, 1 = %100 kâr = 2x)

Kollar (lab varyantları): aynı fiyat yolunda farklı kural setleri paralel ölçülür; ajanlar ileriye dönük
farkı izler ve kanıt oluşursa ana kurala geçişi önerir (konsey oylar).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class SpotKural:
    stop: float = 0.30
    ana_x: float = 1.5
    ana_oran: float = 2 / 3
    erken_kar_x: float = 0.0
    erken_kar_oran: float = 0.30
    merdiven: tuple = ((3.0, 0.5), (6.0, 0.5), (12.0, 1.0))
    zirve_dusus: float = 0.0
    zirve_kur: float = 1.2
    zirve_ana_sonra: bool = True
    sureli_stop: tuple = ((6, 0.25), (12, 0.20), (18, 0.15), (24, 0.10))
    sureli_kar: tuple = ((12, 0.10), (24, 0.05), (36, 0.03), (48, 0.01))
    maks_saat: float = 48
    ayna: bool = True
    tam_satis: float = 0.9
    # 29 Kas: koşucu cebi 2x çıkış kuralını kullansın mı (cep.kosucu_cikis_2x). Kapalıyken koşucu cebi de çekirdek kuralla çıkar.
    kosucu_2x: bool = False
    # 28 Kas: KÂR KİLİDİ — ((zirve_x, taban_x), …): ana para alınmadan önce zirve zirve_x'i gördüyse fiyat taban_x'e inince tamamı
    # satılır. Boş = kapalı (çekirdek ve gölge kolları). Yalnız koşucu cebinde dolu (spot_kural_cep).
    kilit: tuple = ()


@dataclass(frozen=True)
class KaldiracKural:
    stop: float = 0.50
    ana_r: float = 1.0
    ana_oran: float = 0.5
    zirve_kur: float = 0.40
    zirve_dusus: float = 0.45
    sureli_stop: tuple = ((12, 0.25), (24, 0.15), (48, 0.05))
    sureli_kar: tuple = ((24, 0.10), (48, 0.05))
    maks_saat: float = 168
    ayna: bool = True
    maks_kaldirac: float = 5.0
    lik_pay: float = 0.70           # 28 Eki: stop en çok likidasyon mesafesinin bu payı (0 = kırpma yok)


def _kademe(liste) -> tuple:
    """Ayardaki [saat, yüzde] kademeleri -> (saat, oran). Ayar her zaman yüzde yazar (açıklamalar, konsey, bölüm
    önerileri). 24 Eki: önceden yalnız 1'den büyükler yüzde sayılıyordu -> spot sureli_kar [24, 1] (24 saatte +%1)
    oran 1,0 = +%100 okunuyordu (lab ölçümünde etkisi ~0: 7 günde 24 sa+ yaşayan 2 gölge)."""
    return tuple((float(a), float(b) / 100) for a, b in liste)


def spot_kural(ayar) -> SpotKural:
    s = ayar["spot"]
    return SpotKural(stop=s["stop_pct"] / 100, ana_x=s["ana_para_x"], ana_oran=s["ana_para_oran"],
                     erken_kar_x=float(s.get("erken_kar_x") or 0.0),
                     erken_kar_oran=float(s.get("erken_kar_oran") or 0.30),
                     merdiven=tuple((float(a), float(b)) for a, b in s["merdiven"]),
                     zirve_dusus=s["zirve_dusus_pct"] / 100, zirve_kur=s["zirve_kur_x"],
                     zirve_ana_sonra=s["zirve_ana_para_sonra"], sureli_stop=_kademe(s["sureli_stop"]),
                     sureli_kar=_kademe(s["sureli_kar"]), maks_saat=s["maks_saat"], ayna=s["ayna_satis"],
                     tam_satis=s["tam_satis_oran"], kosucu_2x=_kosucu_2x(ayar))


def _kosucu_2x(ayar) -> bool:
    try:
        return bool((ayar["cep"] or {}).get("kosucu_cikis_2x"))
    except (KeyError, TypeError, AttributeError):
        return False


def spot_kural_cep(K: SpotKural, cep: str | None) -> SpotKural:
    """28 Kas: cebe göre çıkış kuralı. 'kosucu' = kârı uzun tutan çıkış (lab 'ana2x' + süreli kâr yok): ana para 2x'te yarım,
    merdiven 4 / 8 / 16x, zirveden düşüş ve stoplar aynı. Mantık: koşucu cebi kuyruktan kazanır — 1,5x'te üçte ikiyi satmak 5–10x
    giden tokende kârın %32'sini bırakıyordu; cepte 'ana2x' − 'ana' eşli farkı +3,8 puan (n660; yarılar −0,8 / +8,5).
    Diğer cepler (None / 'cekirdek') ayardaki kuralı aynen kullanır.
    29 Kas (kullanıcı: "Evet, geçir"): yukarıdaki +3,8 puan yeni veride yok (n457, 181 token: ana2x − ana +0,6 ± 3,5 puan; medyan −%18
    vs −%16; gerçek 5 işlemde çekirdek kural daha iyi olurdu). Koşucu cebi de ÇEKİRDEK kuralla çıkar; 2x kuralı yalnız
    cep.kosucu_cikis_2x açıkken (K.kosucu_2x) uygulanır."""
    if cep == "kosucu" and K.kosucu_2x:
        # 28 Kas (kullanıcı onayı): 2x'in altında KÂR KİLİDİ. Koşucu kuralında ana para (2x) öncesi hiçbir koruma yoktu: DEXDATA
        # x1,64'ü görüp x1,36'ya, meowl x1,42'den x1,10'a geri verdi; stop x0,60'ta. Erken satış yok (4·8·16x hedefi durur), yalnız
        # taban yükselir: zirve ≥ 1,3x -> taban 1,10x (29 Kas: 1,03'ten yükseltildi); zirve ≥ 1,6x -> taban 1,25x. 2x'ten sonra zirveden düşüş kuralı sürer.
        return replace(K, ana_x=2.0, ana_oran=0.5, merdiven=((4.0, 0.5), (8.0, 0.5), (16.0, 1.0)), sureli_kar=(), kilit=KOSUCU_KILIT)
    return K


# 29 Kas 00:10 (kullanıcı onayı): ilk taban 1,03 -> 1,10. meowl x1,42'yi gördükten sonra 1,03 tabanında x0,98'den satıldı (−%3,5):
# fiyat iki yoklama arasında tabanı deldi + masraf. Taban maliyetin %10 üstünde olunca gecikmeli satış da kârda kalır.
KOSUCU_KILIT = ((1.3, 1.10), (1.6, 1.25))


def kaldirac_kural(ayar) -> KaldiracKural:
    k = ayar["kaldirac"]
    return KaldiracKural(stop=k["stop_marj_pct"] / 100, ana_r=k["ana_para_marj_pct"] / 100, ana_oran=k["ana_para_oran"],
                         zirve_kur=k["zirve_kur_marj_pct"] / 100, zirve_dusus=k["zirve_dusus_pct"] / 100,
                         sureli_stop=_kademe(k["sureli_stop"]), sureli_kar=_kademe(k["sureli_kar"]),
                         maks_saat=k["maks_saat"], ayna=k["ayna_satis"], maks_kaldirac=k["maks_kaldirac"],
                         lik_pay=k["stop_lik_pct"] / 100)


def kaldirac_trend(K: KaldiracKural, maks_saat: float = float("inf")) -> KaldiracKural:
    """5 Kas: trend pozisyonunda çıkış yalnız yön değişimi (kaldirac/trend.py) ve likidasyon.
    6 Kas: seçimli kopya aynı kural + maks_saat; kapanışı trader verir (masa.olay)."""
    sonsuz = float("inf")
    return replace(K, stop=sonsuz, ana_r=sonsuz, zirve_kur=sonsuz, sureli_stop=(), sureli_kar=(), maks_saat=maks_saat, ayna=False)


def kaldirac_aktif(K: KaldiracKural, kaldirac: float | None, sanal_kaldirac: float | None) -> KaldiracKural:
    """28 Kas: seçimli kopyada AKTİF ÇIKIŞ — gölgedeki 'ana' kolunun kuralı canlı pozisyona taşınır. Gölge trader'ın kaldıracıyla
    (en çok kaldirac.maks_kaldirac) tutulur, biz 2x'te; aynı FİYAT hareketinde tetiklensin diye teminat cinsinden eşikler
    kendi kaldıracımıza ölçeklenir (f = bizim kaldıraç / gölge kaldıracı). Kısmi 'ana para' satışı kapalı (pozisyon borsanın en
    küçük emrine yakın; gölgede de 14 günde hiç tetiklenmedi). Trader kapatınca / azaltınca çıkış masa.olay'da aynen sürer.
    Kanıt (olcum_red_firsat.py, 21 gün, aynı 329 seçili sinyal): 'ana' +%0,63 (H1 +0,27 / H2 +0,98; en iyi 3 coin hariç +0,27),
    canlı kural +%0,17 (H1 −0,47 / H2 +0,79; hariç −0,26); bütün 16 bin gölgede de 'ana' iki yarıda daha iyi."""
    f = max(1.0, float(kaldirac or 1)) / max(1.0, float(sanal_kaldirac or kaldirac or 1))
    olc = lambda L: tuple((s, p * f) for s, p in L)  # noqa: E731
    return replace(K, stop=K.stop * f, ana_r=float("inf"), zirve_kur=K.zirve_kur * f, sureli_stop=olc(K.sureli_stop),
                   sureli_kar=olc(K.sureli_kar), ayna=True)


def kaldirac_tavan(istek: float | None, ust: float, maks_kaldirac: float | None, maks_alti: float = 0.0) -> float:
    """Ana masa kaldıracı: trader'ın kaldıracı, ayar tavanı ve coin'in HL en yüksek kaldıracının maks_alti altı.
    13 Kas (SOPH 3x/maks 3x likidasyonu, −16,82 $): ana masadaki 4 likidasyonun 4'ü, lab'daki 53'ün 52'si kaldıraç = coin maks
    olan pozisyonlarda — bakım teminatı 1/(2·maks) olduğundan likidasyon mesafesi 1/kaldıraç − 1/(2·maks) (3x/maks 3: %16,7;
    2x/maks 3: %33). En az 1x."""
    maks = float(maks_kaldirac or 20)
    if maks_alti > 0:
        maks = maks - float(maks_alti)
    return max(1.0, min(float(istek or 1), float(ust), maks))


def secim_stop(K: KaldiracKural, kaldirac: float | None, maks_kaldirac: float | None, fiyat_pct: float) -> KaldiracKural:
    """13 Kas: seçimli kopyaya fiyat bazlı stop (önce stop yoktu; SOPH −%100). Trader çapraz teminatla zarardaki pozisyonu
    taşıyabilir, biz izole teminatla taşıyamayız. Stop fiyatın fiyat_pct aleyhe gitmesi = teminatın fiyat_pct × kaldıraç'ı;
    likidasyona yakınsa stop_kirp ile likidasyon mesafesinin lik_pay'ına çekilir. Kanıt: lab'da stop30'un tetiklendiği 498
    pozisyonda stopsuz (ayna_saf) kola göre +25,3 r (iki yarıda +8,0 / +17,3); 3x'te (fiyatta %10) 72 pozisyonda +13,5 r."""
    if fiyat_pct <= 0:
        return K
    K = replace(K, stop=fiyat_pct / 100.0 * max(1.0, float(kaldirac or 1)))
    return kaldirac_stop_kirp(K, kaldirac, maks_kaldirac)


def kaldirac_stop_kirp(K: KaldiracKural, kaldirac: float | None, maks_kaldirac: float | None) -> KaldiracKural:
    """28 Eki: coin'in en yüksek kaldıracıyla açılan pozisyonda likidasyon teminatın ~%50 zararında (HL bakım
    teminatı = 1/(2·maks)) -> stop %50 hiç tetiklenmiyordu (INIT 3x/maks 3x: −%100, stop30 kolu −%33). Stop,
    likidasyon mesafesinin (r cinsinden 1 − bakım·kaldıraç) lik_pay katını geçemez."""
    if K.lik_pay <= 0:
        return K
    mm = 1.0 / (2.0 * max(1.0, float(maks_kaldirac or 20)))
    tavan = K.lik_pay * (1.0 - mm * max(1.0, float(kaldirac or 1)))
    return replace(K, stop=tavan) if K.stop > tavan else K


# 19 Kas (kullanıcı: "lab'ı yeni kurallara göre yap"): karara girmeyen, sonucu çoktan verilmiş okunan-fiyat kolları artık yeni
# gölgede açılmaz (eski sonuçlar lab_sonuc'ta kalır; tanımlar eski gölgeler bitene kadar ve araçlar için durur). Kalan kollar:
# ana (yürürlükteki kural, okunan fiyat — her sinyal), kopya (aynı kural, gerçek Jupiter teklifi — kural kararlarının kaynağı),
# stop30 (daha dar stop karşılaştırması), dip3/dipq (geri çekilmede gir; dipq gerçek teklif — dip3 tetiğiyle başlar, birlikte kalır).
# Durdurulanlar: zirve30/50, tp_erken, tp_genis, stop20/25/40 (stop40 = ana), ana2x, sure_yok, tp_zirve, sure_eski, erken35.
# Kaldıraç: stop50 ve zirve_yok durdu; 'canli' (canlı masa ikizi) eklendi.
# 28 Kas (kullanıcı: "piyasa iyi olsa ne yapardı, ideal sistemi kur"): 'ana2x' (ana para 2x'te yarım, merdiven 4/8/16x — kârı uzun
# tutan çıkış) yeniden ölçülür. 19 Eki–19 Kas eşli farkı ortalamada −0,5..−1,2 puan (kötü dönem) ama ana kolu ≥ +%100 olan gölgelerde
# +35..+63 puan; büyük kazanan payı %1,2 -> %3,3'e çıkarken fark −1,20 -> −0,48'e daraldı. Başa baş ≈ %4 pay: REJİM GÖSTERGESİ olarak
# izlenir (araclar/olcum_kosucu.py). Yalnız ölçer.
SPOT_AKTIF_KOLLAR = ("ana", "kopya", "stop30", "dip3", "dipq", "tp_erken", "sure_yok", "sure_stop_yok", "kopyab", "ana2x")   # 21 Kas: tp_erken yeniden (16–20 Kas temiz pencerede +1,5 puan,
#   30 g ve 15 Kas ölçümünde tutarsız -> rejime bağlı olabilir; kural değil, ölçüm sürer)
# 27 Kas (Neon derin inceleme, doğrulandı): 'stop30' = 'ana' (ana stop zaten %30) ve 'canli15' = 'canli' (canlı stop %15) — 21 günde eşli
# fark 0,00; yeni gölgelerde açılmaz (tanımlar eski satırlar için durur). Lab yazım yükü ~2/7 azalır.
KAL_AKTIF_KOLLAR = ("ana", "ayna_saf", "sure_yok", "canli", "canli10", "canli_sk", "canli_ss", "canli_zv")
# 28 Kas (kullanıcı: "evet, ekle"): KÂR KİLİDİ ÖLÇÜM KOLLARI — yalnız ölçer, masaya dokunmaz. Dayanak: aynı gölgede 'ana' − 'canli'
# +%0,43 / işlem (n345, 23–28 Kas; en iyi 3 trader hariç +0,09) ama 'ana' kuralları gölgenin kaldıracıyla r cinsinden, masa 2x ->
# aynen taşınamıyordu. Bu kollar 'canli' (ayna + fiyat stopu + maks saat) + TEK bir ek kural, eşikler FİYAT getirisi cinsinden
# (lab `_kural` gölgenin kaldıracıyla r'ye çevirir; fiyat getirisi = sonuc / kaldirac, masa kaldıracından bağımsız). Eşikler 'ana'
# kuralının medyan gölge kaldıracındaki (3x) karşılığı; önceden sabitlendi, sonuca bakıp oynanmaz.
#   canli_sk  süreli kâr : 24 sa sonra fiyat getirisi ≥ +%3 ise kapat
#   canli_ss  süreli stop: 12 sa sonra ≤ −%7, 24 sa sonra ≤ −%4 ise kapat
#   canli_zv  zirve kilidi: fiyat kârı +%10'u gördükten sonra zirvenin %45'ini geri verirse (hâlâ kârdayken) kapat
KAL_KILIT = {"canli_sk": {"sureli_kar": ((24.0, 0.03),)},
             "canli_ss": {"sureli_stop": ((12.0, 0.07), (24.0, 0.04))},
             "canli_zv": {"zirve_kur": 0.10, "zirve_dusus": 0.45}}


def kaldirac_kilit(K: KaldiracKural, kol: str, kaldirac: float | None) -> KaldiracKural:
    """Kâr kilidi ölçüm kolunun ek kuralı: fiyat cinsinden eşikler gölgenin kaldıracıyla r'ye çevrilir. Diğer kollarda K aynen."""
    ek = KAL_KILIT.get(kol)
    if not ek:
        return K
    lev = max(1.0, float(kaldirac or 1))
    d = {}
    for ad, v in ek.items():
        if ad in ("sureli_kar", "sureli_stop"):
            d[ad] = tuple((sa, p * lev) for sa, p in v)
        elif ad == "zirve_kur":
            d[ad] = v * lev
        else:
            d[ad] = v
    return replace(K, **d)


def spot_kollar(K: SpotKural) -> dict[str, SpotKural]:
    """Lab'da paralel ölçülen spot varyantları ('ana' = yürürlükteki kural)."""
    return {
        "ana": K,
        # 29 Eki: ana kuralın aynısı, giriş fiyatı ana masanın Jupiter teklifi (lab.py _kopya); gölge açılırken eklenmez
        "kopya": K,
        # 25 Kas: 'kopya'nın bant üstü ikizi — gerçek teklif bant_ust_pct'yi aşsa da o tekliften girer (lab.py _kopya_birlestir)
        "kopyab": K,
        "zirve30": replace(K, zirve_dusus=0.30, zirve_ana_sonra=True),
        "zirve50": replace(K, zirve_dusus=0.50, zirve_ana_sonra=False),
        "tp_erken": replace(K, sureli_kar=((3, 0.10), (6, 0.05), (12, 0.01))),
        # 4 Kas: ana süreli kâr tp_erken takvimine geçti (aktif kural alt kümesi n87: tp_erken +%13,9 vs eski +%12,4, iki yarıda
        # da önde). Eski geniş takvim karşılaştırma için ölçülmeye devam eder.
        "tp_genis": replace(K, sureli_kar=((12, 0.10), (24, 0.05), (36, 0.03), (48, 0.01))),
        "stop40": replace(K, stop=0.40),
        # 15 Kas: ana stop %40'a geçti (kullanıcı kararı) -> eski %30 kuralı karşılaştırma için ölçülmeye devam eder
        "stop30": replace(K, stop=0.30),
        "ana2x": replace(K, ana_x=2.0, ana_oran=0.5, merdiven=((4, 0.5), (8, 0.5), (16, 1.0))),
        "sure_yok": replace(K, sureli_stop=(), sureli_kar=()),
        # 24 Kas (dış göz / Neon): süreli stopun YALNIZ kendisi kapalı (süreli kâr açık). Gerçek dönemde en büyük zarar kovası
        # süreli stop (n12, −0,33 SOL); sure_yok ikisini birden kapattığı için ayrı etkisi hiç ölçülmemişti.
        "sure_stop_yok": replace(K, sureli_stop=()),
        # 21 Eki eklenenler (karar ölçütü önceden: ≥5 gün, ≥1000 eşli işlem, fark güven aralığı 0'ı içermesin, günlerin ≥%60'ı aynı yönde)
        "stop20": replace(K, stop=0.20),
        "stop25": replace(K, stop=0.25),
        "tp_zirve": replace(K, sureli_kar=((3, 0.10), (6, 0.05), (12, 0.01)), zirve_dusus=0.30, zirve_ana_sonra=True),
        # 24 Eki: ana kural geniş zamana geçti; eski kısa süreli kural karşılaştırma için ölçülmeye devam eder
        "sure_eski": replace(K, sureli_stop=((1, 0.20), (2, 0.10), (4, 0.05)),
                             sureli_kar=((6, 0.10), (12, 0.05), (18, 0.03), (24, 0.01))),
        # 9 Kas: 8 Kas'ta ana masaya kanıtsız giren erken kâr (1,35x'te %30 sat) ana masadan alındı, burada ölçülür
        "erken35": replace(K, erken_kar_x=1.35, erken_kar_oran=0.30),
        # 9 Kas: ana kuralın aynısı, giriş trader alımından sonraki 5 dk içinde %3 geri çekilmede (spot/lab.py dip_karar);
        # geri çekilme gelmezse kol açılmaz. Gölge açılınca değil, tetiklenince eklenir (lab.SONRADAN).
        "dip3": K,
        # 14 Kas (v3): dip3'ün GERÇEK TEKLİFLİ ikizi. Geri çekilme görüldüğü anda kendi tutarımızla Jupiter teklifi alınır ve kol
        # o fiyattan başlar (lab.py _dipq); yalnız kural büyüklüğündeki gölgelerde (alım ≥ kopya_min_usd, likidite ≥ kopya_min_lik).
        # Soru: dip3'ün ana kola göre ~9 puanlık üstünlüğü satın alınabilir fiyatla da duruyor mu?
        "dipq": K,
    }


def kaldirac_kollar(K: KaldiracKural, maks_saat_canli: float = 48.0) -> dict[str, KaldiracKural]:
    return {
        "ana": K,
        # 19 Kas (kullanıcı): CANLI MASANIN İKİZİ — seçimli kopya kuralı: yalnız trader kapatınca / azaltınca (ayna), fiyat stopu
        # (stop gölge açılırken değil her adımda secim_stop ile pozisyonun kaldıracından), en çok maks_saat_canli saat; ana para /
        # zirve / süreli kurallar yok. Gölge trader'ın kaldıracıyla tutulur: fiyat getirisi = sonuc / kaldirac (masa 2x).
        "canli": replace(kaldirac_trend(K, maks_saat_canli), ayna=True),
        # 23 Kas: canlı kuralın %15 fiyat stoplu ikizi (olcum_zaman_stopu: %15, %10'a göre +0,09 puan/işlem, iki yarı, GA [+0,03; +0,17])
        "canli15": replace(kaldirac_trend(K, maks_saat_canli), ayna=True),
        "canli10": replace(kaldirac_trend(K, maks_saat_canli), ayna=True),   # 23 Kas: canlı stop %15'e geçti; eski %10 karşılaştırma için
        # 28 Kas: kâr kilidi ölçüm kolları (KAL_KILIT): taban 'canli'; ek kural ve stop lab `_kural`'da gölge kaldıracıyla eklenir
        **{k: replace(kaldirac_trend(K, maks_saat_canli), ayna=True) for k in KAL_KILIT},
        "ayna_saf": replace(K, stop=0.9, ana_r=99, zirve_kur=99, sureli_stop=(), sureli_kar=(), lik_pay=0.0),
        "stop30": replace(K, stop=0.30),
        # 29 Eki: ana stop %30'a geçti -> eski %50 kuralı karşılaştırma için ölçülür
        "stop50": replace(K, stop=0.50),
        "zirve_yok": replace(K, zirve_kur=99),
        # 26 Eki: yalnız süreli stop kapalı (süreli kâr, stop, maks_saat aynı) — ön kayıt araclar/ileri_test_sure_yok_kal_v1.json
        "sure_yok": replace(K, sureli_stop=()),
    }


def _gecerli(kademeler, yas_saat: float):
    sec = None
    for saat, pct in sorted(kademeler):
        if yas_saat >= saat:
            sec = pct
    return sec


@dataclass
class Durum:
    """Kural motorunun pozisyon durumu (ana defter: pozisyon sütunlarından; lab: kol başına JSON)."""
    kalan: float = 1.0              # başlangıç miktarına oran
    gelen: float = 0.0              # spot: satılan kısımlardan dönen / maliyet ; kaldıraç: gerçekleşen r
    ana: bool = False
    erken: bool = False             # kademeli erken kâr alındı mı
    mer: int = 0
    zirve: float = 1.0              # spot: en yüksek x ; kaldıraç: en yüksek r
    bitti: bool = False
    neden: str | None = None
    sonuc: float | None = None      # kapanınca: spot toplam−1, kaldıraç r
    olaylar: list = field(default_factory=list)

    def js(self) -> dict:
        return {"k": round(self.kalan, 6), "g": round(self.gelen, 6), "a": int(self.ana), "e": int(self.erken), "m": self.mer,
                "z": round(self.zirve, 6), "b": int(self.bitti), "n": self.neden, "s": self.sonuc}

    @classmethod
    def yukle(cls, d: dict) -> "Durum":
        return cls(kalan=d.get("k", 1.0), gelen=d.get("g", 0.0), ana=bool(d.get("a")), erken=bool(d.get("e")), mer=int(d.get("m", 0)),
                   zirve=d.get("z", 1.0), bitti=bool(d.get("b")), neden=d.get("n"), sonuc=d.get("s"))


def spot_adim(D: Durum, x: float, yas_saat: float, K: SpotKural) -> list[tuple[str, float, float]]:
    """Fiyat gözlemi -> satış eylemleri [(tur, kalanın_oranı, fiyat_x)]. D yerinde güncellenir (sim için)."""
    if D.bitti or D.kalan <= 1e-9:
        return []
    out = []
    D.zirve = max(D.zirve, x)

    def sat(tur: str, oran: float, px: float):
        miktar = D.kalan * oran
        D.gelen += miktar * px
        D.kalan -= miktar
        out.append((tur, oran, px))
        if D.kalan <= 1e-9 or oran >= 0.999:
            D.kalan = 0.0
            D.bitti, D.neden, D.sonuc = True, tur, D.gelen - 1.0

    if x <= 1 - K.stop:
        sat("stop", 1.0, x)
        return out
    if K.kilit and not D.ana:
        taban = max((t for z, t in K.kilit if D.zirve >= z), default=None)
        if taban is not None and x <= taban:
            sat("kar_kilidi", 1.0, x)
            return out
    if K.erken_kar_x > 1.0 and not D.erken and not D.ana and x >= K.erken_kar_x:
        D.erken = True
        sat("erken_kar", K.erken_kar_oran, x)
    if not D.ana and x >= K.ana_x:
        D.ana = True
        if D.erken:
            kalan_ihtiyac = max(0.0, 1.0 - D.gelen)
            sat_oran = min(1.0, kalan_ihtiyac / (D.kalan * x)) if D.kalan * x > 0 else 0.0
            if sat_oran > 0.01:
                sat("ana_para", sat_oran, x)
        else:
            sat("ana_para", K.ana_oran, x)
    while not D.bitti and D.mer < len(K.merdiven) and x >= K.merdiven[D.mer][0]:
        seviye, oran = K.merdiven[D.mer]
        D.mer += 1
        sat(f"kar_{seviye:g}x", oran, x)
    if D.bitti:
        return out
    toplam = D.gelen + D.kalan * x
    # Not (1 Ara, Neon S5): zirve_ana_sonra=True iken D.ana (x ≥ ana_x=1,5) şartı zirve_kur'u (1,2) etkisiz kılar; 1,2–1,5x arası
    # zirve koruması yok. Bilerek: zirve_ana_sonra=False kolu ('zirve50') gölgede daha kötüydü.
    if K.zirve_dusus > 0 and D.zirve >= K.zirve_kur and (D.ana or not K.zirve_ana_sonra):
        if x <= D.zirve * (1 - K.zirve_dusus) and toplam > 1.0:
            sat("zirve", 1.0, x)
            return out
    p = _gecerli(K.sureli_stop, yas_saat)
    if p is not None and toplam <= 1 - p:
        sat("sureli_stop", 1.0, x)
        return out
    p = _gecerli(K.sureli_kar, yas_saat)
    if p is not None and toplam >= 1 + p:
        sat("sureli_kar", 1.0, x)
        return out
    if yas_saat >= K.maks_saat:
        sat("maks_sure", 1.0, x)
    return out


def spot_ayna(D: Durum, oran: float, x: float, K: SpotKural) -> list[tuple[str, float, float]]:
    """Trader sattı: oran = trader'ın elindekinin satılan kısmı. ≥ tam_satis -> kalan hepsi."""
    if D.bitti or not K.ayna or oran is None or oran <= 0:
        return []
    o = 1.0 if oran >= K.tam_satis else oran
    miktar = D.kalan * o
    D.gelen += miktar * x
    D.kalan -= miktar
    if D.kalan <= 1e-9 or o >= 0.999:
        D.kalan = 0.0
        D.bitti, D.neden, D.sonuc = True, "trader_satti", D.gelen - 1.0
        return [("trader_satti", 1.0, x)]
    return [("ayna", o, x)]


def kaldirac_adim(D: Durum, r_acik: float, yas_saat: float, K: KaldiracKural, likide: bool = False
                  ) -> list[tuple[str, float, float]]:
    """r_acik = kalan kısmın açık kârı / BAŞLANGIÇ teminatı. D.gelen = gerçekleşen r. Eylem: (tur, oran, r_acik)."""
    if D.bitti or D.kalan <= 1e-9:
        return []
    out = []
    r = D.gelen + r_acik
    D.zirve = max(D.zirve, r)          # kaldıraçta zirve = en yüksek r (Durum(zirve=0.0) ile başlar)

    def kapat(tur: str, oran: float):
        pay = oran
        D.gelen += r_acik * pay
        D.kalan *= (1 - pay)
        out.append((tur, oran, r_acik))
        if D.kalan <= 1e-9 or oran >= 0.999:
            D.kalan = 0.0
            D.bitti, D.neden, D.sonuc = True, tur, D.gelen

    if likide:
        D.gelen += -(D.kalan)          # kalan teminat kaybedilir
        D.kalan = 0.0
        D.bitti, D.neden, D.sonuc = True, "likidasyon", D.gelen
        return [("likidasyon", 1.0, -1.0)]
    if r <= -K.stop:
        kapat("stop", 1.0)
        return out
    if not D.ana and r >= K.ana_r:
        D.ana = True
        kapat("ana_para", K.ana_oran)
        r_acik = r_acik * (1 - K.ana_oran) if not D.bitti else r_acik
    if D.bitti:
        return out
    r = D.gelen + r_acik
    if D.zirve >= K.zirve_kur and r <= D.zirve * (1 - K.zirve_dusus) and r > 0:
        kapat("zirve", 1.0)
        return out
    p = _gecerli(K.sureli_stop, yas_saat)
    if p is not None and r <= -p:
        kapat("sureli_stop", 1.0)
        return out
    p = _gecerli(K.sureli_kar, yas_saat)
    if p is not None and r >= p:
        kapat("sureli_kar", 1.0)
        return out
    if yas_saat >= K.maks_saat:
        kapat("maks_sure", 1.0)
    return out


NEDEN_TR = {"uzlasi_sure": "uzlaşı süresi doldu", "trend_risk": "risk boyuna taşındı (tek sefer)", "liste_cikti": "listeden çıktı", "trend_don": "trend yönü değişti", "trend_liste": "coin aylık hacim listesinden çıktı", "trend_belirsiz": "trend belirsizleşti (oylar 5–4)", "trend_gecis": "trend sistemine geçiş",
    "stop": "stop", "ana_para": "ana para alındı", "zirve": "zirveden düşüş", "sureli_stop": "süreli stop", "borsa_stop": "borsa yedek stopu",
    "sureli_kar": "süreli kâr", "kar_kilidi": "kâr kilidi (zirveden sonra taban)", "maks_sure": "en uzun süre doldu", "trader_satti": "trader sattı",
    "ayna": "trader kısmen sattı", "likidasyon": "likidasyon", "trader_kapatti": "trader kapattı",
    "yuksek_kaldirac": "trader 10x üstü kaldıraçla açtı (kopyalanmaz)",
    "cekirdek_kapali": "çekirdek spot kuralı kapalı (1 Ara: yalnız kâr ettirdiği ölçülen cepler girer)",
    "cep_onay": "onay cebi (yüksek puan + fiyat hafif yukarı onayı)",
    "cep_kacan": "kaçan cebi (yüksek puan + yaşı bilinmeyen taze token, fiyat bandın üstünde; en küçük boy)",
    "onay_fark": "onay cebi: fiyat trader'ın %0,1–3 üstünde değil (yerinde / aşağıda ya da kaçmış)",
    "onay_kapali": "onay cebi kapalı: aday fiyat bandında kaldı (yalnız bant üstüne kaçan girer)",
    "onay_genc_havuz": "onay cebi: havuz 1 saatten genç (batma riski)",
    "onay_alim_cilginligi": "onay cebi: son 5 dk alım çılgınlığı (alım/satım ≥ 3; batma riski)",
    "trader_azaltti": "trader azalttı", "kar_3x": "3x kâr satışı", "kar_6x": "6x kâr satışı",
    "kar_12x": "12x kâr satışı", "kar_4x": "4x kâr satışı", "kar_8x": "8x kâr satışı", "kar_16x": "16x kâr satışı",
    "fiyat_yok": "fiyat alınamadı (değersiz)", "yon_degisti": "trader yön değiştirdi", "ters_sinyal": "daha iyi trader ters yönde açtı",
    "ters_kapanamadi": "ters sinyal: eski pozisyon kapatılamadı", "elle_kar": "kullanıcı: kârdayken kapat", "elle": "kullanıcı: elle kapatıldı",
    "hacim_bosaldi": "hacim boşalması (erken çıkış)",
    "erken_kar": "kademeli erken kâr satışı",
    "yogun_arz": "aşırı yoğun arz (tek cüzdanda yüksek pay)",
    "satilamaz": "satış rotası yok (sıfırlandı)", "cuzdanda_yok": "token cüzdanda yok",
}


def neden_tr(n: str | None) -> str:
    return NEDEN_TR.get(n or "", n or "—")
