"""Ayarlar: tek kaynak `settings.json`. Varsayılanlar burada; dosyadaki değerler üstüne yazılır.

Sözleşme (geliştirmeye açık, motor durmaz):
  * Dosya her 2 sn'de bir kontrol edilir; değişen anahtarlar abonelere bildirilir, motor yeniden başlamaz.
  * Bilinmeyen anahtar dosyada kalır ama kullanılmaz (uyarı yazılır); tip uyuşmazlığında varsayılan kullanılır.
  * Yazma atomiktir (geçici dosya + yer değiştirme), panelden/Telegram'dan gelen değişiklik aynı yoldan geçer.
  * Kural kitabı (panel Kurallar sayfası, Telegram /kurallar) buradan (ACIKLAMA) ve canlı değerlerden üretilir; kural kitabı kodla asla ayrışmaz.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

from . import KOK

log = logging.getLogger("ayar")
DOSYA = KOK / "settings.json"

DEFAULTS: dict[str, Any] = {
    "anahtar": {
        "helius_rpc": "", "rpc2_http": "", "rpc2_ws": "", "rpc2_ek": "", "rpc3_http": "", "rpc3_ws": "", "fomo_api_key": "", "fomo_api_ek": "", "jupiter_api_key": "",
        "telegram_token": "", "telegram_chat_id": "", "ana_cuzdan": "",
        "ana_cuzdan_evm": "",       # 17 Kas: kaldıraç (Hyperliquid) çekimlerinin gideceği Arbitrum USDC adresi (0x…)
        "pumpportal_api_key": "",   # 25 Eki: PumpPortal veri akışı (subscribeAccountTrade); bağlı cüzdanda ≥0,02 SOL gerekir
    },
    "genel": {
        "mod_spot": "sim", "mod_kaldirac": "sim",          # sim | gercek (geçiş yalnız 'Gerçeğe geç' akışıyla)
        "durdur_spot": False, "durdur_kaldirac": False, "hl_piyasa_kayit": True,    # yeni giriş yok; açık işlemler kurala göre yönetilir
        "baslangic_sol": 2.0,
        # 14 Kas (v3): >0 ise sim kasaları bu $ tutarıyla başlar (spot hesap birimi spot.birim; USDC'de 200 = 200 USDC)
        "baslangic_usd": 0.0,
        "gercek_min_usd": 100.0,   # 10 Kas: gerçeğe geçiş için en az bakiye ($; spot cüzdanı ve Hyperliquid hesabı ayrı ayrı)
        # 11 Kas: dış nabız (ör. healthchecks.io ping adresi). Boşsa kapalı. Motor olay döngüsünden 2 dk'da bir GET atar; ping
        # gelmezse servis kullanıcıya haber verir (bilgisayar tümden kapanınca / internet gidince / motor donunca).
        "nabiz_url": "",
        # 3 Ara (kullanıcı: "Mitch bu traderı engelle"): kimliği / cüzdanı burada olan trader'ın yeni girişi gerçek / ana masaya
        # alınmaz; izlemede ve gölgede kalır (etre2/yasak.py). trader_yasak_af: engeli kaldırılanlar (elle ve kendiliğinden engeli geçersiz kılar).
        "trader_yasak": [], "trader_yasak_af": [],
    },
    # 3 Ara (kullanıcı: "büyük zarar etmiş kişileri engelleyelim" + "3 işlem üst üste güzel kâr ederse tekrar almayı düşünebiliriz"):
    # gerçek dönemde bir trader'dan kapanan işlemlerin neti −<taraf>_zarar ya da altına inerse (en az min_islem işlem) yeni girişi
    # kopyalanmaz. Birim hesap birimi (spot SOL, kaldıraç $); boy büyürse eşik de büyütülmeli. Geri alma elle: son geri_n gölge
    # üst üste kârlı olunca önemli olay yazılır. Kanıt: kaldıraçta −2 $'ı geçen 5 trader'ın sonraki 17 işlemi −6,53 $.
    "yasak": {"aktif": True, "kaldirac_zarar": 2.0, "spot_zarar": 0.03, "min_islem": 2, "geri_n": 3},
    "boyut": {
        "ref_kasa_usd": 200.0, "ref_islem_usd": 5.2, "us": 0.86, "tavan_kasa_usd": 10000.0,
        "min_sol": 0.02, "deneme_kat": 0.5, "deneme_maks_oran": 0.25, "trader_maks_oran": 0.25, "maks_acik_oran": 0.90, "rezerv_sol": 0.03,
        "ikna": [[0, 1.0], [300, 1.15], [1000, 1.3], [3000, 1.5]],
    },
    "spot": {
        # 14 Kas (v3): spot kasanın hesap birimi. "USDC": alım USDC -> token, satış token -> USDC; boşta duran para dolar
        # kalır (19 Eki–13 Kas: spot kasa SOL cinsinden +%9,5, SOL 104 -> 80 $ olduğu için dolar cinsinden −%16).
        # Kod varsayılanı "SOL" (eski testler); canlı settings.json'da "USDC". Ağ ücreti ve kira SOL olarak ödenir, deftere
        # o anki SOL fiyatıyla hesap biriminde yazılır.
        "birim": "SOL",
        # 7 Ara (kullanıcı: "A yolunu yap"): SOL kasada SOL'ün trendi aşağıyken boşta SOL USDC'de bekler (spot/koruma.py)
        "koruma_aktif": False, "koruma_birak_sol": 0.8, "koruma_kayma_bps": 50,
        "gaz_min_sol": 0.02,     # USDC kasada gerçek alım için cüzdanda bulunması gereken en az SOL (ağ ücreti + bahşiş + kira)
        "gaz_uyari_sol": 0.05,   # USDC kasada SOL bunun altına inince uyarı (gaz biterse satış da gönderilemez)
        "bant_ust_pct": 3.0, "bant_alt_pct": 5.0,   # 22 Eki: lab bant dışı gölgeler (+0,77%, n306) bant içinden (−2,44%) kötü değil
        "stop_pct": 30.0,
        "ana_para_x": 1.5, "ana_para_oran": 0.6667,
        "merdiven": [[3.0, 0.5], [6.0, 0.5], [12.0, 1.0]],
        "zirve_dusus_pct": 0.0, "zirve_kur_x": 1.2, "zirve_ana_para_sonra": True,
        "sureli_stop": [[6, 25], [12, 20], [18, 15], [24, 10]],   # 24 Eki kullanıcı: geniş zaman (eski 1/2/4 sa lab'da sure_eski)
        "sureli_kar": [[12, 10], [24, 5], [36, 3], [48, 1]],
        "maks_saat": 48,
        "ayna_satis": True, "tam_satis_oran": 0.9,
        "min_ayna_sol": 0.002,   # 10 Kas: bundan küçük KISMİ ayna satışı yapılmaz (gerçekte ücret tutarı yer); tam çıkış her zaman satılır
        "min_trader_usd": 20.0, "tekrar_giris_dk": 30, "kopya_elendi": False,   # 27 Kas: elenmiş trader havuzda kopyalanmaz
        "maks_uzlasi": 0, "uzlasi_dk": 10.0,   # 26 Eki: son uzlasi_dk'da maks_uzlasi+ başka trader aldıysa girme (0 = kapalı)
        # 19 Kas (kullanıcı; iki yarılı doğrulama): son 24 sa'te tokende ≥1000 $ alan farklı izlenen trader bu sayı ve üstüyse girme
        "kalabalik_24sa": 30,
        "oda_kat": 1.0,   # 26 Eki: oda üyesi işlem tutarı çarpanı (deneme boyut.deneme_kat); settings.json'da 0,5 = deneme ile eşit
        # 30 Eki (kullanıcı): havuz = izlenen HER trader'ın büyük alımı kopyalanır (buyuk_alim_v2 A grubu: ≥3000$ alım,
        # ≥30k$ likidite; ileri test 10-30 ara bakış n600 +%2,8 vs −%6,8, 7/7 gün). 'oda' = eski davranış; canlı settings.json'da havuz
        "kopya_kaynak": "oda", "kopya_min_usd": 3000.0, "kopya_min_lik": 30000.0,
        "kopya_pump_kaynak": True,        # 24 Kas: False = pump akışı (zincir-pump) kaynaklı alım ana masada kopyalanmaz
        # 25 Kas (kullanıcı: "Evet, dene"): genç havuz pilotu — havuzu maks_yas_sa'dan genç tokende, gerçek teklif trader fiyatının
        # min_fark_pct..bant_ust_pct üstündeyken boy × boy_kat ile giriş; en çok maks_acik açık; maks_islem kapanış ya da
        # −maks_zarar (hesap birimi) sonra kendiliğinden durur (spot/masa._genc_pilot). Varsayılan kapalı.
        "genc_pilot": False, "genc_pilot_maks_yas_sa": 24.0, "genc_pilot_boy_kat": 0.25, "genc_pilot_maks_acik": 2,
        "genc_pilot_maks_islem": 30, "genc_pilot_maks_zarar": 0.25, "genc_pilot_min_fark_pct": 10.0, "genc_pilot_bant_ust_pct": 100.0,
        "kopya_min_yas_sa": 168.0,        # 19 Kas (2. dış inceleme; iki yarılı doğrulama): havuzu bundan genç tokende giriş yok (0 = kapalı)
        "kopya_maks_lik": 1_000_000.0,   # 19 Kas (kullanıcı; iki yarılı doğrulama): likiditesi bunun üstündeki tokende yeni giriş yok (0 = kapalı)
        # 2 Kas: ikinci havuz kuralı ORAN — alım ≥oran_min_usd, likidite ≥oran_min_lik, alım/likidite ≥oran_min (araclar/yama_oran_kural.py)
        "oran_kural": False, "oran_min_usd": 1000.0, "oran_min_lik": 10000.0, "oran_min": 0.10,
        # 2 Kas: ek alım bantları [[alt_usd, ust_usd, min_lik], ...] -> 'kural_bant' (boş = kapalı)
        "ek_bantlar": [],
        # 5 Kas: taze büyük alım — aynı tokende son taze_saat içinde izlenenlerden ≥taze_usd alım varsa girilmez (0 = kapalı).
        # Gerçek teklif kolu 29 Eki–5 Kas: tekrar −%3,3 n274 GA[−5,6;−1,1], taze +%12,8 n26 (kâr birkaç büyük kazananda)
        "taze_saat": 0.0, "taze_usd": 1000.0,
        # 10 Kas: giriş süzgeçleri (sinyal anı bilgisi; kod varsayılanı kapalı, canlı settings.json'da açık). Geriye dönük ölçüm
        # (29 Eki–9 Kas kural gölgeleri, bozuk fiyatlı 4 gölge hariç, araclar/ileri_test_spot_suzgec.py --hepsi): süzgeçten geçen
        # gerçek teklif kolu +%1,9 (n103), elenen −%3,6 (n86), fark +5,5 puan token kümeli GA90 [+0,5, +10,2]; süzgeçsiz kural
        # −%0,6 (n195). DİKKAT: geçenlerin kârı da birkaç işlemde (en iyi 3 hariç −%0,3) ve süzgeçler ~17 özellik tarandıktan
        # sonra seçildi -> kanıt değil aday; ileri test araclar/ileri_test_spot_suzgec_v1.json (karar 24 Kas)
        "kopya_min_puan": 0.0,                                    # trader'ın o anki puanı bunun altındaysa havuz alımı kopyalanmaz (0 = kapalı)
        "trend_suzgec": False, "trend_saat": 12.0, "trend_min_pct": 0.0,   # tokenın son trend_saat saatlik değişimi ≤ min ise girilmez
        # 27 Kas (kullanıcı: "Trend sınırı + hatalar"; ölçüm DURUM 27 Kas 01:30): 12 sa değişimi ≥ trend_maks_pct ise girilmez (0 = kapalı).
        "trend_maks_pct": 0.0,
        # 2 Kas (kullanıcı: "kasam ne olursa olsun hep %8'iyle işlem aç, traderlarla alakası yok"): >0 ise her spot işlem
        # o anki kasanın bu yüzdesi (kasa en çok boyut.tavan_kasa_usd sayılır); oda_kat / deneme_kat / boyut.ikna uygulanmaz. 0 = eski boyut
        "kasa_pct": 0.0, "kasa_pct_a": 0.0,
        # 8 Kas (belgesiz eklendi, 9 Kas değerlendirmesi): kasa_pct_a = ≥5000$ & lik≥100k alımda büyük boy -> KAPALI (0): bu alt küme
        # ortalamanın ALTINDA (lab +%2,1 n143 vs kural +%4,4). hacim_bosalma (yaş ≥ saat, x ≤ eşik, 5 dk tx ≤ adet -> erken çık) ->
        # KAPALI: lab kolu yok, lab ikiziyle 4 işlemde net −15 puan. erken_kar_x (x'te erken_kar_oran sat) -> ana masada KAPALI (0),
        # lab 'erken35' kolu ölçüyor. engel_yogun_arz -> KAPALI: tek cüzdan payı havuz/bağlanma eğrisi kasasını ayıramıyor.
        "hacim_bosalma": False, "hacim_bosalma_saat": 1.5, "hacim_bosalma_tx5": 2, "hacim_bosalma_x": 0.98,
        "erken_kar_x": 0.0, "erken_kar_oran": 0.30,
        "sender_bahsis_lamport": 10000,
        "jup_v2": True,   # 11 Kas: gerçek takas Jupiter /swap/v2/build ile kurulur; hata olursa /swap/v1 yoluna düşer
        "engel_yogun_arz": False, "yogun_arz_pct": 60.0,
        "maks_gecikme_sn": 120, "akis_maks_gecikme_sn": 15, "akis_yedek_sn": 8,
        "alim_kayma_bps": 800, "satis_kayma_bps": 1500, "maks_fiyat_etkisi_pct": 3.0,
        # 10 Kas: GERÇEK alımda zincirdeki kayma sınırı (bps). alim_kayma_bps simde yalnız teklif parametresi; gerçekte %8 daha
        # pahalı dolumu kabul etmek demekti. Dar sınırda fiyat kaçarsa işlem zincirde düşer (yalnız ağ ücreti gider).
        "gercek_alim_kayma_bps": 400,
        # 2 Kas: rug koruması (fiyat.guvenlik: mint yetkisi + tehlikeli Token-2022 uzantıları) ve satılabilirlik:
        # alınacak tokenın geri satış teklifi bu kadardan fazla kaybettiriyorsa / rota yoksa girilmez (0 = kapalı)
        "guvenlik": True, "maks_gidis_donus_pct": 12.0, "maks_islem_usd": 500.0, "maks_lik_pct": 1.0, "maks_satis_etkisi_pct": 5.0,
        "patlama_n": 8, "patlama_dk": 10, "patlama_ara_dk": 30, "tek_trader_oran": 0.40,
        "fiyat_dk_sn": 10, "hizli_sn": 3, "hizli_esik": 0.78,
    },
    "kaldirac": {
        "bant_ust_pct": 1.0, "bant_alt_pct": 2.0,
        "maks_kaldirac": 5.0,
        "stop_marj_pct": 50.0, "stop_lik_pct": 70.0,   # 28 Eki: stop likidasyon mesafesinin en çok %70'i
        "ana_para_marj_pct": 100.0, "ana_para_oran": 0.5,
        "zirve_kur_marj_pct": 40.0, "zirve_dusus_pct": 45.0,
        "sureli_stop": [[12, 25], [24, 15], [48, 5]],
        "sureli_kar": [[24, 10], [48, 5]],
        "maks_saat": 168,
        "ayna_satis": True, "min_notional_usd": 11.0,
        "secim_guclu_kat": 1.25,          # 23 Kas: seçilenlerin geçmiş ortalamada üst 2/3'ü ('güçlü') bu katla boy alır (1 = kapalı)
        # 24 Kas: net yön dengeleme LAB kolu (kâğıt üstünde BTC karşı pozisyonu; gerçek emir yok) — kaldirac/korunma_lab.py
        "uzlasi_lab": False, "korunma_lab": True, "korunma_lab_beta": 1.0, "korunma_lab_esik_usd": 11.0,
        "maks_boy_sisme": 1.5,            # 24 Kas: seçimli kopyada en küçük emir hedef büyüklüğün bu katını aşıyorsa girilmez (0 = kapalı)
        "ekleme_kat": 2.0, "poz_maks_kasa_pct": 10.0,
        # 2 Kas: uzlaşı girişi (≥6 trader / 6 sa aynı coin+yön) ana masada: kaldıraç, teminat çarpanı, tutma süresi, eşzamanlı sınır
        "uzlasi_ana": False, "uzlasi_kaldirac": 2.0, "uzlasi_kat": 2.0, "uzlasi_saat": 12.0, "uzlasi_maks_poz": 6,
        # 5 Kas: trend modu (kaldirac/trend.py): trend_coinler'de 7/14/30 gün yön çoğunluğu, brüt maruziyet = kasa, kaldıraç yalnız teminat için
        "trend_ana": False, "trend_coinler": ["BTC", "ETH", "SOL", "HYPE"], "trend_gunler": [7, 14, 30], "trend_kaldirac": 2.0,
        # 6 Ara (kullanıcı: "trend moduna çevirelim, maksimum miktar"): brüt maruziyet = kasa × trend_kat (önce sabit 1). Coin başı
        # teminat = kasa × trend_kat / (n × gerçek kaldıraç); gerçek kaldıraç coin tavanına (maks − 1) inerse teminat ona göre büyür.
        "trend_kat": 1.0,
        "trend_kopya_kapat": False,
        "trend_min_oy": 0, "trend_dagit": 0.0,
        "trend_evren": 0, "trend_evren_gun": 30, "trend_evren_yenile_gun": 30,   # 7 Ara: >0 -> trend_coinler ayda bir HL 30 g hacmine göre ilk N   # 7 Ara: |oy| < min_oy -> belirsiz (pozisyon yok); dagit > 0: belirsizin payı net coinlere (tavan × dagit)
        # 9 Ara: BTC son trend_sok_saat saatte en az trend_sok_pct oynarsa yön dönem beklenmeden yeniden okunur (dönem başına bir kez;
        # 0 = kapalı). Ölçüm (DURUM 9 Ara 09:10): 180 g 4%/2 sa bizim liste +%309 ↔ +%286, dış 20 coin +%141 ↔ +%125, DD aynı.
        "trend_sok_pct": 0.0, "trend_sok_saat": 2,
        # 9 Ara (kullanıcı: "riski oynaklığa göre eşitleyelim, dinamik"): > 0 ise her okumada coin başı 30 g günlük oynaklık (σ) ölçülür;
        # kaldıraç borsa yedek stopu ≈ K × σ uzakta olacak şekilde (tamsayı, aşağı; maks_kaldirac / coin tavanı), boy ∝ 1/σ (toplam
        # brüt yine kasa × trend_kat). Her stop aşağı yukarı aynı $; oynak coin sıradan dalgalanmayla stop olmaz. 0 = kapalı (eşit boy).
        "trend_risk_k": 0.0,
        # 9 Ara (kullanıcı: "aç evet"): True ise bir sonraki trend turunda kaldıracı risk planından farklı açık bacaklar kapatılıp aynı
        # yönde yeni kuralla açılır; tur bitince kendiliğinden False olur (tek seferlik taşıma).
        "trend_risk_tasi": False,
        # 9 Ara: seçimli kopya kapalıyken (trend modu) seçim yine hesaplanır, gölgede 'secili' etiketi sürer (yalnız ölçüm)
        "secim_golge": True,
        "trend_aralik_saat": 24,        # 7 Ara: trend yönü kaç saatte bir hesaplanır (24 = günde bir, UTC 00:00; 12 = 00:00 ve 12:00)     # True: trend açıkken trader (kopya) pozisyonları kapatılır (trend.esitle)
        # 6 Kas: seçimli kopya (kaldirac/secim.py): son secim_gun gün iyi trader'ın altcoin açılışı; yalnız trader kapatınca çıkılır
        "secim_acik_dahil": True,          # 24 Kas: seçim ortalamasına trader'ın açık pozisyonlarının gerçekleşmemiş getirisi de girer
        "secim_ana": False, "buyuk_hesap_usd": 100000.0, "buyuk_hesap_kat": 0.5, "secim_maks_trader_kaldirac": 10.0, "maker_giris": True, "maker_bekle_sn": 8.0, "maker_ucret_pct": 0.015, "secim_aktif_cikis": True, "ters_don": True, "ters_don_fark": 0.005, "secim_gun": 14, "secim_min_islem": 5, "secim_min_hold_sa": 0.25, "secim_min_ort": 0.005,
        "secim_haric": ["BTC", "ETH", "SOL", "HYPE", "BNB", "XRP"], "secim_coin_n": 60, "secim_maks_poz": 10, "secim_net": 4,
        "secim_kaldirac": 2.0, "secim_marj_oran": 0.5, "secim_gecikme_sn": 90,   # 13 Kas: 600 -> 90 (≥100 sn girişler kırpık −%0,7, n36)
        "secim_maks_saat": 48.0, "secim_maks_funding": 0.0005,
        # 5 Ara: borsada duran reduce-only yedek stop (masa._borsa_stop_bak). pay: yazılım stopunun kaç puan (fiyat %) ötesinde;
        # maks_n: en çok kaç pozisyona konur (0 = hepsi; ilk deneme 1)
        "borsa_stop": False, "borsa_stop_pay_pct": 3.0, "borsa_stop_maks_n": 0,
        "secim_stop_fiyat_pct": 10.0,   # 13 Kas: fiyat %10 aleyhe -> çık (2x'te teminatın %20'si; 0 = stop yok)
        # 11 Kas kullanıcı: "bu kadar düşük para koyan insana güvenmek istemiyorum" -> trader'ın açılış büyüklüğü ve hesabı
        # bu tutarların altındaysa kopyalanmaz (lab yine gölgeler; 0 = kapalı). Kanıt nötr: lab'da küçük pozisyonlar belirgin kötü değil.
        "secim_min_trader_usd": 250.0, "secim_min_hesap_usd": 1000.0, "secim_maks_inanc": 1.5,
        # 13 Kas: ana masa kaldıracı coin'in HL en yüksek kaldıracının en az bu kadar altında (0 = kapalı; maks 3 -> 2x, maks 5 -> 4x)
        "maks_alti": 1.0,
        "trader_kopya": True,   # 2 Kas: false = ana masa bireysel trader kopyası açmaz (yalnız uzlaşı)
        "maks_marj_oran": 0.0, "trader_maks_poz": 0,   # 27 Eki: toplam teminat tavanı (kasa oranı) / trader başı açık pozisyon (0 = kapalı)
        "taker_ucret_pct": 0.045, "maks_gecikme_sn": 90,
        "patlama_n": 8, "patlama_dk": 10, "patlama_ara_dk": 30, "tek_trader_oran": 0.40,
    },
    "fomo_gecmis": {   # FOMO /positions geçmişiyle hızlı puan (etre2/kesif.py fomo_gecmis); oda testi canlı kalır
        "acik": True, "tur": 6, "tazele_gun": 7, "min_kredi": 60000,
    },
    # 14 Kas (v3): kanıta bağlı boyutlama (etre2/risk.py). Kod varsayılanı kapalı (eski testler); canlı settings.json'da açık.
    "risk": {
        "aktif": False,
        "min_n": 30, "kanit_n": 60,                 # düzey için gereken kapanmış kopya işlemi sayıları
        "pilot_carpan": 0.5, "zayif_carpan": 0.25, "aday_carpan": 0.75,
        "pilot_carpan_kaldirac": 0.0,               # 28 Kas: kaldıraç masasına özel pilot çarpanı (0 = genel pilot_carpan)
        "dusus_pct": 10.0, "dusus_carpan": 0.5,     # kasa dönem zirvesinden bu kadar gerideyse boy ayrıca küçülür
        "onbellek_sn": 300,
    },
    "kalite": {   # 25 Eki: veri kalitesi bekçisi eşikleri (etre2/kalite.py); uyarı Telegram bültenine UYARI olarak girer
        "yetim_pct": 10.0, "yetim_min_n": 30, "kayma_pct": 5.0, "gecikme_sn": 20.0, "gecikme_tek_sn": 60.0, "kopma_saat": 450,
        "sessiz_dk": 15, "hata_saat": 20, "takilma_sn": 5.0, "yedek_saat": 30.0, "disk_gb": 5.0, "tekrar_dk": 60,
    },
    "pump_akis": {   # 25 Eki: pump.fun + PumpSwap log akışı (etre2/zincir/pumpakis.py) — ücretsiz, sınırsız cüzdan
        "acik": True, "kayit": True, "ws": "wss://api.mainnet-beta.solana.com", "kesif": True, "pump_baglanti": 2, "amm_baglanti": 2, "fomo_baglanti": 1, "yenile_sn": 15,   # yedekli bağlantı + geride kalanı yenile (25 Eki)
        "kesif_min_sol": 0.5, "kesif_min_token": 3, "kesif_min_dk": 30, "kesif_saatlik": 40, "kesif_saat": 6,
        # 14 Kas (v3): KONTROL GRUBU — listemizde OLMAYAN cüzdanların kural büyüklüğündeki alımları (≥ spot.kopya_min_usd) lab'da
        # ölçülür (kolları ':kontrol:gec'; puan / oda / masa dışı). Soru: izlenen trader'ların alımı rastgele bir büyük alıcınınkinden
        # iyi mi? kontrol_saatlik: saatte en çok gölge · kontrol_token_dk: aynı tokende iki kontrol gölgesi arası en az süre
        "kontrol": True, "kontrol_saatlik": 8, "kontrol_token_dk": 120,
    },
    "erken_kesif": {   # 1 Ara (kullanıcı: "Evet, kur"): pump akışından ERKEN ALICI keşfi (etre2/zincir/erken.py) — kazanan tokeni yükselişten
        # önce (sniper değil) alan, birden çok kazananda tekrar eden cüzdanlar 'erken-alici' kaynağıyla izlemeye alınır
        "acik": True, "min_sol": 0.3, "min_dk": 5, "tepe_dk": 5, "kat": 3.0, "min_isabet": 2, "min_oran": 0.25, "bot_saat": 30,
        "saatlik": 5, "gunluk": 40, "pencere_saat": 6, "tur_sn": 300, "maks_token": 60000, "maks_cuzdan": 300000,
    },
    "kolscan": {   # kolscan.io KOL dizini + liderlik (etre2/kesif.py kolscan)
        "acik": True, "saat": 12, "tur_ekle": 60,
    },
    "eslesme": {   # zincirden cüzdan eşleştirme (etre2/zincir/eslesme.py)
        "acik": True, "saatlik": 4, "min_puan": 45, "geriye_tur": 6, "geriye_gun": 3, "geriye_alarm": 8, "toplu_n": 10,   # 28 Eki: 240/40 Helius kotasını günler içinde bitiriyordu
        "kural_adayi": True, "kural_usd": 1000,   # 4 Kas: kural adayı alım puandan bağımsız eşleştirilir (kapatılabilir)
    },
    "uzun": {   # uzun dönem keşif (etre2/uzun.py): haftadan haftaya tutarlı trader arama
        "acik": True, "rpc_gecmis": True, "gunluk_cuzdan_rpc": 40, "rpc_ara_sn": 0.6,   # 23 Kas: geçmiş rpc2'den (cüzdan başı ≤720 getTransaction)
        "tur_cuzdan": 2, "gunluk_cuzdan": 8, "gt_havuz": 12, "gt_kuyruk_ekle": 30, "gt_saat": 4, "gt_havuz_olgun": 8, "gt_olgun_min_usd": 1000,   # 28 Eki: günlük 40 -> 8 (cüzdan başı ~6 Helius gelişmiş çağrı, kotayı yiyordu)
    },
    "kal_cep": {   # 28 Kas: KALDIRAÇ CEPLERİ (etre2/kaldirac/cep.py) — çekirdek (seçimli kopya) + bant, dönem anahtarı gölgeden
        "aktif": True,
        "gun": 7.0, "yenile_sn": 1800, "min_yon_pay": 0.2,      # gösterge penceresi; her yönde en az bu pay gölge olmalı
        # çekirdek: boy zaten borsanın en küçük emrinde -> anahtar kapalıyken pozisyon SAYISI ve net yön sınırı daralır
        "cekirdek_poz_kat_kapali": 0.6, "cekirdek_net_kapali": 4, "cekirdek_min_n": 100, "cekirdek_min_coin": 20,
        # bant: %1 eşiğinin elediği trader'lar (ortalama bant_alt .. secim_min_ort); gerçek giriş yalnız anahtar açıkken
        "bant_aktif": True, "bant_alt": 0.005, "bant_maks_poz": 3, "bant_butce": 6.0, "bant_bas_ts": 0.0,
        "bant_min_n": 80, "bant_min_coin": 20,
        # 5 Ara: YÖN ANAHTARI — kopyalanan kümenin (seçili + bant) son yon_gun günlük gölge ortalaması bir yönde ≤ 0 ise o yöndeki yeni
        # seçimli kopya yon_kapali_kat boyla (borsanın en küçük emrine iner); > 0 olunca kendiliğinden tam boy. yon_min_n altında kısıt yok.
        "yon_aktif": False, "yon_gun": 5.0, "yon_min_n": 30, "yon_kapali_kat": 0.25,
        # 3 Ara: LİSTE CEBİ — lab_kaldirac.elle_izle listesindeki cüzdanlar puan / oda / seçim kurallarından bağımsız, kendi basit
        # kuralıyla kopyalanır (kullanıcı: arkadaşının botu; "bizim sistem devam etsin, onu da ekleyelim"). Bütün coinler (majörler
        # dahil), çıkışı trader verir (yakın stop / süre sınırı yok), yalnız uzak fiyat stopu. Boy en küçük emir; cebin ve her
        # trader'ın kendi zarar bütçesi var. liste_eklemede_gir: bizden önce açılmış pozisyona trader eklerse ve fiyat trader'ın
        # ortalama girişine yakınsa (bizim için en çok liste_ek_ust_pct kötü, trader en çok liste_ek_alt_pct zararda) girilir.
        "liste_aktif": False, "liste_boy_pct": 2.0, "liste_kaldirac": 2.0, "liste_maks_poz": 8, "liste_trader_maks": 2,
        "liste_butce": 10.0, "liste_trader_butce": 3.0, "liste_bas_ts": 0.0,
        "liste_stop_fiyat_pct": 25.0, "liste_maks_saat": 0.0,
        "liste_eklemede_gir": True, "liste_ek_ust_pct": 1.0, "liste_ek_alt_pct": 5.0, "liste_tekrar_saat": 24.0,
    },
    "liste_secim": {   # 3 Ara: kaldıraç liste cebinin cüzdan listesini kendiliğinden yönetir (etre2/kaldirac/liste_secim.py)
        "aktif": False, "tara_saat": 24.0, "gozlem_saat": 6.0, "tara_n": 60, "gun": 30.0,
        # tarama ön süzgeci (liderlik tablosu)
        "min_hesap": 2000.0, "maks_hesap": 300000.0, "min_ay_getiri": 0.20, "hafta_zarar_pay": 0.30, "min_devir": 1.0, "maks_devir": 80.0,
        # tarama: son `gun` günün kapanışları
        "min_kapanis": 8, "maks_kapanis": 400, "taze_gun": 7.0, "min_kazanma": 0.45, "min_pf": 1.8, "en_iyi_pay": 0.5, "dusus_pay": 0.6,
        # gözlem (keşiften sonraki sonuç) ve listeye giriş
        "gozlem_gun": 14.0, "gozlem_min_n": 5, "gozlem_pf": 1.5, "bosta_gun": 21.0, "aday_zarar": 0.10, "oto_maks": 20,
        # listeden çıkarma (açık zarar dahil sonuç / hesap)
        "cikar_gun": 14.0, "cikar_zarar": 0.05, "cikar_zarar_yuksek": 0.20, "yuksek_kazanma": 0.90, "bos_hesap": 100.0, "yasak_gun": 30.0,
        "koru": [],
    },
    "cep": {   # 28 Kas: SPOT CEPLERİ (etre2/spot/cep.py) — çekirdek + koşucu, dönem anahtarı gölge veriden
        "aktif": True,
        "gun": 7.0, "yenile_sn": 1800,          # dönem göstergesi penceresi (gün) ve yenileme aralığı
        # çekirdek (bugünkü kural): anahtar kapalıyken boy çarpanı; anahtar = kural büyüklüğündeki gölgeler (gerçek teklif kolu)
        "cekirdek_kat_kapali": 0.5, "cekirdek_min_n": 40, "cekirdek_min_tok": 15,
        # koşucu cebi: küçük piyasa değeri + yüksek puanlı trader; çok küçük sabit boy (kasanın yüzdesi), kendi sınırları
        "kosucu_aktif": True,
        "kosucu_mcap_alt": 150000.0, "kosucu_mcap_ust": 500000.0, "kosucu_min_puan": 60.0, "kosucu_min_usd": 100.0,
        "kosucu_min_lik": 20000.0,
        "kosucu_boy_pct_tohum": 0.7, "kosucu_boy_pct": 1.5,          # anahtar kapalı (tohum) / açık
        "kosucu_maks_acik_tohum": 3, "kosucu_maks_acik": 5, "kosucu_gunluk_tohum": 3, "kosucu_gunluk": 6,
        "kosucu_cikis_2x": False,               # 29 Kas: kapalı = koşucu cebi çekirdek kuralla çıkar; açık = ana para 2x + kâr kilidi
        "kosucu_butce": 0.15,                   # hesap birimi (SOL): cebin net zararı buna inince cep durur
        "kosucu_bas_ts": 0.0,                   # bütçe dönemi başı (0 = ilk çalıştığı an); bütçeyi sıfırlamak için bugüne çekilir
        "kosucu_min_n": 100, "kosucu_min_tok": 40,
        # 29 Kas: SEÇİM CEBİ — trader alım büyüklüğüne göre değil, KENDİ ölçülmüş kopya getirisine göre seçilir (spot/cep.py).
        # Seçim: son secim_gun günde en az secim_min_tok farklı tokende gölgesi olan, token başına 'kopya' getirisi ortalaması
        # > secim_min_ort VE en iyi tokeni çıkarılınca da > 0 olan trader'lar (en çok secim_maks_n, en iyiden). Giriş: seçili
        # trader'ın çekirdeğin elediği alımı (küçük alım / genç havuz / sığ havuz / trend), alım ≥ secim_min_usd, likidite ≥
        # secim_min_lik, pump kaynağı değil; kalabalık ve puan şartı aranmaz. Çıkış koşucu kuralı. Kendi sınırları ve bütçesi.
        "secim_aktif": True, "secim_gun": 21, "secim_min_tok": 8, "secim_min_ort": 0.05, "secim_maks_n": 40,
        "secim_min_usd": 100.0, "secim_min_lik": 10000.0, "secim_boy_pct": 2.0,
        "secim_maks_acik": 6, "secim_trader_maks": 2,
        # 30 Kas: genç havuz koruması — havuz secim_genc_sa saatten gençse boy secim_genc_boy_pct, aynı anda en çok secim_genc_maks_acik
        "secim_genc_sa": 0.25, "secim_genc_boy_pct": 1.0, "secim_genc_maks_acik": 2, "secim_gunluk": 10, "secim_butce": 0.15, "secim_bas_ts": 0,
        # 1 Ara (kullanıcı: "geçmişten gelen spot işlemlerini kapat, sadece gerçekten kâr ettirenleri ekleyelim; hepsi beraber
        # çalışır"): çekirdek kural yeni giriş yapmaz (cekirdek_aktif False; açıklar kendi kuralıyla kapanır). Kâr ettirdiği
        # ölçülen her kural ayrı cep olarak eklenir. ONAY CEBİ (spot/cep.py: onay): trader puanı ≥ onay_min_puan VE gölge yoluyla
        # ölçülen fiyat trader'ın %onay_fark_alt_pct–onay_fark_ust_pct üstünde; havuz onay_min_yas_sa'ten gençse ya da 5 dk
        # alım/satım oranı ≥ onay_maks_alsat ise girilmez. Boy kasanın %onay_boy_pct'si, açık / günlük sınır yok, zarar bütçesi
        # onay_butce (0 = yok). Çıkış çekirdek kuralı.
        "cekirdek_aktif": True,
        # 2 Ara (kullanıcı): elle kapalı çekirdek / koşucu cebi, dönem göstergesi açıkken (iyi piyasa) kendiliğinden işlem yapar
        "cekirdek_iyi_piyasa": True, "kosucu_iyi_piyasa": True,
        "onay_aktif": False, "onay_min_puan": 70.0, "onay_fark_alt_pct": 0.1, "onay_fark_ust_pct": 3.0,
        "onay_min_yas_sa": 1.0, "onay_yalniz_yassiz": True,
        # 2 Ara (kullanıcı "Küçük boyla aç"): DÜŞÜK LİKİDİTE cebi — çekirdeğin dusuk_likidite ile elediği, trader puanı
        # ≥ likidite_min_puan sinyal kasanın %likidite_boy_pct'i ile girer; zarar bütçesi likidite_butce (açık zarar dahil).
        "likidite_aktif": True, "likidite_min_puan": 60.0, "likidite_boy_pct": 1.0, "likidite_butce": 0.10, "likidite_bas_ts": 0, "onay_maks_alsat": 3.0, "onay_boy_pct": 2.0, "onay_butce": 0.15, "onay_bas_ts": 0,
        # 2 Ara 23:00 (kullanıcı "Evet, %1 ile aç"): KAÇAN cebi — onay adayı (puan ≥ onay_min_puan) yaşı bilinmeyen tokende teklif
        # bandın üstündeyse kasanın %kacan_boy_pct'i ile yine de girer (spot/cep.py: kacan); zarar bütçesi kacan_butce (açık zarar dahil).
        "kacan_aktif": True, "kacan_boy_pct": 1.0, "kacan_butce": 0.10, "kacan_bas_ts": 0, "kacan_maks_fark_pct": 300.0, "kacan_maks_sn": 20.0,
    },
    "lab_spot": {
        "izle_max": 800, "aday_max": 150, "oda_max": 20, "oda_min": 10, "deneme_n": 3, "deneme_koltuk": 0, "koltuk_pencere_koru": True, "cuzdansiz_deneme": True, "deneme_kazanma": 0.667, "deneme_izlenen": False,
        "lider_tur_ekle": 60, "lider_min_kredi": 30000,   # 27 Kas: liderlik keşfi için en az FOMO API kredisi (önceden kodda sabit 30000)   # 24 Eki: FOMO 7g/30g liderlik turu başına yeni + yeniden izlemeye alma sınırı
        "aday_esik": 60.0, "esik_min": 50.0, "esik_max": 80.0,
        "test_n": 6, "test_kazanma_oran": 0.4, "test_kirp_pct": 100.0,
        "art_arda_zarar": 2, "art_arda_zarar_pct": 3.0, "bot_gunluk": 60, "scalper_dk": 2.0, "maks_gecikme_sn": 60, "akis_maks_gecikme_sn": 15,
        "karne_gun": 14, "yenile_dk": 15, "kesif_saat": 3, "ekle_tur": 60,
        "zincir_aday_max": 100, "zincir_lab_max": 150, "oda_bosta_saat": 24,
        # 27 Kas (kullanıcı: "Evet, koru"): bu kaynaklardan gelen trader izlemeye alındıktan (ya da geri alındıktan) sonra koru_gun gün
        # kapasite çıkarmasına girmez (Kolscan 581 kaydın 577'si "izleme kapasitesi doldu" ile atılmıştı; puan 35 + hareketsiz -> ilk aday).
        "koru_kaynak": ["kolscan", "uzun-gt", "erken-alici"], "koru_gun": 14,
        # 29 Eki: 'kopya' kolu — ana masanın Jupiter teklifiyle giriş (bant + fiyat etkisi), yalnız bu durumdaki trader'lar
        "kopya_acik": True, "kopya_sol": 0.05, "kopya_maks_sn": 20, "kopya_durum": ["oda", "deneme", "aday", "izleniyor", "elendi"],   # 21 Kas: elendi de (masa kopyalıyor, ölçülmüyordu)
        # 14 Kas (v3): 'dipq' kolu — kural büyüklüğündeki gölgede 5 dk içinde %3 geri çekilme görülünce gerçek Jupiter teklifi
        # alınır ve kol o fiyattan başlar (dip3'ün satın alınabilir fiyatlı ikizi; yalnız ölçüm)
        "dipq_acik": True, "dipq_min_usd": -1.0, "dipq_min_lik": -1.0,   # 5 Ara: dipq'nun kendi alım / likidite eşiği (−1 = kural eşiği)
        "satis_teyit_genis": False,     # 6 Ara: satış teyidi gerçek teklifli kolu (kopya / kopyab / dipq) açık HER gölgede (canlıda açık)
        "satis_teyit": True,            # 28 Kas: kural büyüklüğündeki gölgede yukarı fiyat sıçraması satış teklifiyle teyit edilir
    },
    "lab_kaldirac": {
        "izle_max": 700, "aday_max": 120, "oda_max": 20, "oda_min": 10, "deneme_n": 2, "deneme_koltuk": 0, "koltuk_pencere_koru": True, "deneme_kazanma": 0.667, "deneme_izlenen": False,
        "aday_esik": 60.0, "esik_min": 50.0, "esik_max": 80.0,
        "test_n": 6, "test_kazanma_oran": 0.4, "test_kirp_pct": 100.0,
        "art_arda_zarar": 2, "art_arda_zarar_pct": 3.0, "hft_gunluk": 150, "scalper_dk": 2.0,
        "min_hesap_usd": 5000, "oda_bosta_saat": 72, "karne_gun": 14, "yenile_dk": 15, "kesif_saat": 6,
        # 3 Ara: elle izleme listesi (Hyperliquid adresleri). Listedeki cüzdan kayıtlı değilse eklenir (kaynak 'elle'), izlemeden
        # çıkarılmışsa geri alınır ve izleme kapasitesi dolduğunda çıkarılmaz. Yalnız İZLEME: puan / aday / oda kuralları aynen işler.
        "elle_izle": [],
        "oda_poll_sn": 15, "aday_poll_sn": 60, "lab_poll_sn": 300, "ws_kisi": 10, "poll_eszamanli": 3,
        # 13 Kas: herkese açık trades akışından hızlı trader'ların işlemini görüp hemen okuma; adres başı en sık tetik_ara_sn
        "islem_ws": True, "tetik_ara_sn": 3.0, "tetik_butce_oran": 0.95, "tetik_ek_agirlik": 150,
        "gecmis_aktif": True, "gecmis_gun": 14, "gecmis_tur_n": 10, "gecmis_dk": 5, "gecmis_yenile_saat": 72,
        "gecmis_gecikme_sn": 150, "gecmis_sayfa": 5, "gecmis_agirlik_oran": 0.75,
    },
    "telegram": {
        "aktif": False, "durum_dk": 5, "bos_durum_dk": 60, "gun_sonu": "23:55",
        "sessiz": True,
        "yonetici": [],   # 24 Eki: /ayar /cek /devam yetkisi (Telegram kullanıcı numaraları); gerçek modda şart
    },
    "ml": {"aktif": True, "egit_saat": 3, "min_ornek": 200, "harman_max": 0.5},
    # 12 Kas: aday_bildirim_gun = aday izleyicinin günlük WS bildirim bütçesi (aşılırsa en gürültülü cüzdanlar izleme dışı);
    # rpc2_ay_kota = ikinci sağlayıcının aylık istek hakkı (Chainstack ücretsiz 3 M), %80'inde uyarı
    "rpc": {"helius_saat": 600, "rpc2_saat": 3000, "aday_bildirim_gun": 45000, "rpc2_ay_kota": 3000000, "jup_limit": 10, "jup_pencere": 10, "jup_rezerv": 3,
            # 2 Ara (GitHub incelemesi): cüzdan aboneliği bildirim seviyesi (processed ~0,4–1,2 sn erken; yeniden bağlanınca geçerli) ve
            # pump.fun alımının bildirimin kendi loglarından çözülmesi (getTransaction yok)
            "izleyici_commitment": "processed", "izleyici_pump_hizli": True,
            # 10 Kas 21:40: aday izleyici Chainstack kotası dolunca herkese açık WS'ye geçsin mi. KAPALI: 5 parça bağlantısı
            # IP'nin herkese açık uç payını doldurdu, pump akışının 4 bağlantısı da HTTP 429 ile düştü (spotun ana kaynağı).
            "aday_genel_ws": False},
    "web": {"port": 8800},
}

# Kural kitabı: her kuralın düz Türkçe açıklaması ({} yerine canlı değer yazılır)
ACIKLAMA: dict[str, str] = {
    "boyut.ref_islem_usd": "Kasa {ref_kasa_usd}$ iken işlem başı {ref_islem_usd}$ açılır; kasa büyüdükçe tutar üs {us} ile azalarak büyür (kasa 5 katına çıkınca tutar ~4 katı).",
    "boyut.tavan_kasa_usd": "Kasa {tavan_kasa_usd}$'ı geçince işlem tutarı büyümez; fazlası 'fazla para' olarak görünür, istenince ana cüzdana çekilir (0 = sınırsız: kasa büyüdükçe işlem de büyür).",
    "boyut.deneme_kat": "Deneme koltuğundaki trader'lar {deneme_kat} kat tutarla kopyalanır; deneme işlemlerinin toplam maliyeti kasanın {deneme_maks_oran} katını geçemez. Tek bir trader'ın açık işlemleri kasanın {trader_maks_oran} katını geçemez (biri kasayı tıkamasın).",
    "boyut.maks_acik_oran": "Açık işlemlerin toplam maliyeti kasanın %{maks_acik_oran_pct}'ini geçemez (nakit biterse yeni giriş atlanır, sebep yazılır).",
    "boyut.ikna": "Trader büyük alım yaparsa (300$+ / 1000$+ / 3000$+) tutar 1,15 / 1,3 / 1,5 katı.",
    "spot.bant_ust_pct": "Giriş fiyat bandı: bizim fiyatımız alıcının fiyatından %{bant_ust_pct} fazla yukarıdaysa ya da %{bant_alt_pct} fazla aşağıdaysa girilmez (anlık sıçrama/çöküş koruması).",
    "spot.stop_pct": "Sabit stop: fiyat giriş fiyatının %{stop_pct} altına inerse kalan satılır (ana para alınmış olsa da; 19 Kas: lab'da ana para sonrası stop 149 vakanın 3'ünde) (memecoin sıçraması yüzünden gerçek dolum daha aşağıda olabilir; simülasyon bunu hesaba katar).",
    "spot.ana_para_x": "Ana para: fiyat {ana_para_x}x olunca pozisyonun %{ana_para_oran_pct}'i satılır (maliyet geri alınır).",
    "spot.merdiven": "Kademeli kâr: ana paradan sonra 3x'te kalanın yarısı, 6x'te kalanın yarısı, 12x'te tamamı satılır.",
    "spot.zirve_dusus_pct": "Zirveden düşüş: fiyat en az {zirve_kur_x}x görüp zirveden %{zirve_dusus_pct} düşerse ve işlem hâlâ kârdaysa kalan satılır (0 = kapalı).",
    "spot.sureli_stop": "Süreli stop: 6 saatte −%25, 12 saatte −%20, 18 saatte −%15, 24 saatte −%10 altındaysa kalan satılır.",
    "spot.sureli_kar": "Süreli kâr: 12 saatte +%10, 24 saatte +%5, 36 saatte +%3, 48 saatte +%1 üstündeyse kalan satılır.",
    "spot.maks_saat": "En uzun tutma {maks_saat} saat; sonra kalan satılır.",
    "spot.ayna_satis": "Ayna satış: trader satarsa biz de aynı oranda satarız; trader tamamını (≥%90) satarsa biz de kalanı satarız.",
    "spot.min_trader_usd": "Trader'ın alımı {min_trader_usd}$'dan küçükse kopyalanmaz (toz alımları).",
    "spot.kopya_kaynak": "Kopya kaynağı '{kopya_kaynak}': havuz = izlenen her trader'ın {kopya_min_usd}$+ alımı, token likiditesi {kopya_min_lik}$+ ise kopyalanır (oda/deneme koltuğu şart değil); oda = yalnız oda ve deneme trader'ları.",
    "spot.maks_islem_usd": "Büyük kasada tek spot işlem en çok {maks_islem_usd}$ (meme token havuzları sığ; 0 = sınırsız).",
    "spot.maks_lik_pct": "Tek spot işlem token likiditesinin en çok %{maks_lik_pct}'i (kendi alım/satımımız fiyatı bozmasın; 0 = kapalı).",
    "spot.maks_satis_etkisi_pct": "Girişte, alacağımız miktarın hemen satış teklifindeki fiyat etkisi %{maks_satis_etkisi_pct}'ten büyükse girilmez.",
    "spot.kasa_pct": "Sabit oran: her spot işlem o anki kasanın %{kasa_pct}'i (kasa büyüdükçe/küçüldükçe tutar da değişir; kasa en çok boyut.tavan_kasa_usd sayılır; en az boyut.min_sol). Trader'ın alım büyüklüğü tutarı etkilemez. 0 = eski tutar (kasa üssü × oda_kat × ikna).",
    "cep.aktif": "Spot cepleri (1 Ara): spot yalnız kâr ettirdiği ölçülen kuralları ayrı cepler olarak çalıştırır; hepsi birlikte çalışır. Eski ÇEKİRDEK büyük alım kuralı yeni giriş yapmıyor (cekirdek_aktif kapalı; ölçümde trader fiyatında bile eksi). Koşucu ve seçim cepleri kapalı. Açık cep: ONAY.",
    "cep.kacan_aktif": "KAÇAN cebi (2 Ara): onay cebi adayı (trader puanı ≥ {onay_min_puan}), havuz yaşı bilinmeyen taze tokende bizim teklifimiz fiyat bandının üstündeyse reddedilmez, en küçük boyla girilir (kasanın %{kacan_boy_pct}'i; fark en çok %{kacan_maks_fark_pct}). Cebin net zararı (açık zararlar dahil) −{kacan_butce} SOL'e inerse durur. Çıkış çekirdek satış kurallarıyla.",
    "cep.likidite_aktif": "DÜŞÜK LİKİDİTE cebi: likiditesi çekirdek eşiklerinin altında kaldığı için elenen alım, trader puanı ≥ {likidite_min_puan} ise küçük boyla kopyalanır (kasanın %{likidite_boy_pct}'i). Kalabalık süzgeçleri aranmaz. Cebin net zararı (açık zararlar dahil) −{likidite_butce} SOL'e inerse durur. Çıkış çekirdek satış kurallarıyla.",
    "cep.onay_aktif": "ONAY cebi: trader puanı ≥ {onay_min_puan} VE sinyal anında fiyat trader'ın aldığı fiyatın %{onay_fark_alt_pct}–%{onay_fark_ust_pct} ÜSTÜNDE (alıcılar takip ediyor, fiyat kaçmamış) ise kopyalanır. Yalnız yaşı bilinmeyen taze token (onay_yalniz_yassiz). Batma koruması: havuz {onay_min_yas_sa} saatten gençse ya da son 5 dk alım/satım sayısı oranı {onay_maks_alsat} ve üstüyse girilmez. Boy kasanın %{onay_boy_pct}'i; aynı anda açık / günlük sınır yok; cebin net zararı −{onay_butce} SOL'e inerse durur. Çıkış çekirdek satış kurallarıyla (stop, ana para, merdiven, zirve, süreli, ayna, en uzun süre).",
    "kal_cep.aktif": "Kaldıraç cepleri: ÇEKİRDEK = seçimli kopya; dönem anahtarı kapalıyken eşzamanlı pozisyon sınırı {cekirdek_poz_kat_kapali} katına, tek yön sınırı {cekirdek_net_kapali}'e iner (boy değişmez). BANT = ortalaması {bant_alt} ile seçim eşiği arasındaki trader'lar; yalnız kendi anahtarı açıkken, en çok {bant_maks_poz} pozisyon, net −{bant_butce} $'da durur. Anahtar: son {gun} gün yön dengeli ortalama > 0 ve en çok kazandıran 3 coin hariç > 0.",
    "kaldirac.secim_ana": "Seçimli kopya: son {secim_gun} günde kopyalanan işlemleri ortalama {secim_min_ort} (oran; 0,01 = %1) üstünde getiren trader'ların hacimli altcoin açılışları kopyalanır, trader kapatınca kapanır; en çok {secim_maks_poz} işlem, long-short farkı en çok {secim_net}, en çok {secim_kaldirac}x.",
    "kaldirac.trend_ana": "Trend modu (6 Ara): {trend_coinler} için fiyat {trend_gunler} gün öncesine göre çoğunluk yönünde pozisyon; yön {trend_aralik_saat} saatte bir (UTC 00:00 / 12:00) okunur, değişince pozisyon çevrilir, listeden çıkan coin kapanır. Toplam büyüklük kasa × {trend_kat}, {trend_kaldirac}x izole; borsada yedek stop (likidasyon yolunun %80'i). Kopya girişleri kapalı.",
    "kaldirac.trend_evren": "Trend coin listesi (7 Ara): Hyperliquid'in son {trend_evren_gun} günlük hacmine göre ilk {trend_evren} coin (0 = elle liste); {trend_evren_yenile_gun} günde bir kendiliğinden yenilenir (hacim sırası trend getirisini öngörüyor).",
    "spot.koruma_aktif": "SOL koruması (7 Ara): kaldıraç trend okumasıyla aynı dönemlerde SOL'ün yönü okunur; short ise spotta boşta duran SOL USDC'ye çevrilir, işlemler için cüzdanda {koruma_birak_sol} SOL kalır; long olunca USDC yeniden SOL'e döner. Cüzdan SOL'ü bunun yarısının altına inerse USDC'nin bir kısmı SOL'e döner. Kasa = SOL + USDC'nin SOL karşılığı.",
    "spot.taze_saat": "Taze büyük alım: aynı tokende son {taze_saat} saatte izlenen biri {taze_usd}$+ aldıysa girilmez (tekrar eden alımlar zarar ediyor).",
    "spot.kopya_min_puan": "Trader puanı: alım anında trader'ın puanı {kopya_min_puan}'in altındaysa kopyalanmaz (puanı henüz hesaplanmamış yeni trader geçer; 0 = kapalı).",
    "spot.trend_suzgec": "Düşen token: token {trend_saat} saat öncesine göre %{trend_min_pct} ya da daha aşağıdaysa girilmez (düşen bıçak tutulmaz); o kadar eski fiyatımız yoksa süzgeç uygulanmaz. Açık: {trend_suzgec}.",
    "spot.trend_maks_pct": "Fırlamış token: token {trend_saat} saatte %{trend_maks_pct} ya da daha çok yükseldiyse girilmez (tepeden alınmaz; o kadar eski fiyatımız yoksa uygulanmaz; 0 = kapalı).",
    "spot.kopya_min_yas_sa": "Havuz yaşı alt sınırı: token havuzu {kopya_min_yas_sa} saatten gençse girilmez (yeni havuzlarda kopya ağır zararda; yaş bilinmiyorsa geçer; 0 = kapalı).",
    "spot.kopya_maks_lik": "Likidite üst sınırı: token likiditesi {kopya_maks_lik}$'ı geçiyorsa girilmez (büyük, olgun tokenlerde kopya artı getirmiyor; 0 = kapalı).",
    "spot.kalabalik_24sa": "Kalabalık token (24 sa): son 24 saatte bu tokende 1.000 $+ alan {kalabalik_24sa}+ farklı izlenen trader varsa girilmez (topluluğun geç koştuğu token; 0 = kapalı).",
    "spot.maks_uzlasi":"Kalabalık token: trader'dan önceki {uzlasi_dk} dk içinde {maks_uzlasi}+ başka izlenen trader aynı tokeni aldıysa girilmez (geç kalınmış alım; 0 = kapalı).",
    "spot.tekrar_giris_dk": "Çıktığımız token'a {tekrar_giris_dk} dk içinde tekrar girilmez.",
    "spot.kopya_elendi": "Elenmiş trader: kadrodan elenen trader'ın alımı havuzda kopyalanır mı ({kopya_elendi}); satışları açık pozisyonun aynası olarak her zaman gelir.",
    "spot.maks_gecikme_sn": "Trader'ın fiyatı bilinen (zincir) alımı {maks_gecikme_sn} sn içinde gelirse fiyat bandı karar verir (fiyat kaçmadıysa geç de olsa girilir). Fiyatı bilinmeyen akış alımı yalnız {akis_maks_gecikme_sn} sn içinde kopyalanır (bant yok). Cüzdanı zincirde izlenen trader'ın akış alımı yalnız yedektir: alımdan {akis_yedek_sn} sn sonra zincir görmediyse işlenir.",
    "lab_spot.maks_gecikme_sn": "Spot lab, alımdan {maks_gecikme_sn} sn sonra gelen sinyali gölgeye almaz (akışın eski alımları lab sonucunu bozmasın).",
    "lab_spot.akis_maks_gecikme_sn": "Akış kaynaklı (pump akışı, FOMO akışı) alım yalnız {akis_maks_gecikme_sn} sn içinde gölgeye alınır: scalper medyan 31 sn tutuyor, geç açılan gölge kopyalanabilir sonucu ölçmez (25 Eki).",
    "spot.patlama_n": "Aşırı uç fren: bir trader {patlama_dk} dk içinde {patlama_n}+ yeni token alırsa ya da açık işlemlerin %{tek_trader_oran_pct}'inden fazlası tek trader'daysa o trader'a {patlama_ara_dk} dk ara verilir.",
    "kaldirac.maks_kaldirac": "Kaldıraç: trader'ın kaldıracı kopyalanır ama {maks_kaldirac}x'i geçmez; likidasyon fiyatı simülasyonda gerçek kurallarla hesaplanır.",
    "kaldirac.stop_marj_pct": "Kaldıraç stop: pozisyon zararı teminatın %{stop_marj_pct}'ine ulaşırsa kapatılır; likidasyona yakın pozisyonda (coin'in en yüksek kaldıracı) stop likidasyon mesafesinin %{stop_lik_pct}'inde tetiklenir.",
    "kaldirac.ana_para_marj_pct": "Kaldıraç ana para: kâr teminatın %{ana_para_marj_pct}'ine ulaşınca (2x) pozisyonun %{ana_para_oran_pct}'i kapatılır.",
    "kaldirac.zirve_dusus_pct": "Kaldıraç zirveden düşüş: kâr teminatın %{zirve_kur_marj_pct}'ini görüp zirve kârın %{zirve_dusus_pct}'i geri verilirse kalan kapatılır.",
    "kaldirac.sureli_stop": "Kaldıraç süreli stop: 12 saatte −%25, 24 saatte −%15, 48 saatte −%5 (teminata göre).",
    "kaldirac.sureli_kar": "Kaldıraç süreli kâr: 24 saatte +%10, 48 saatte +%5 (teminata göre).",
    "kaldirac.ayna_satis": "Trader pozisyonu azaltırsa/kapatırsa biz de aynı oranda azaltır/kapatırız; ekleme yaparsa biz de ekleriz ama tavana kadar.",
    "kaldirac.ekleme_kat": "Kaldıraç ekleme tavanı: trader pozisyonunu büyütse de bizim teminatımız giriş tutarının en çok {ekleme_kat} katına çıkar (emir parça parça dolunca boyut şişmesin).",
    "kaldirac.secim_guclu_kat": "Seçilen trader'lardan geçmiş ortalaması üst üçte ikide olanlar ('güçlü') {secim_guclu_kat} kat teminatla kopyalanır; alt üçte bir normal boyla (1 = kapalı).",
    "kaldirac.korunma_lab": "Net yön dengeleme lab kolu (yalnız ölçüm, gerçek emir yok): ana masanın açık pozisyonlarının net long − short dolar yönüne karşı kâğıt üstünde BTC pozisyonu tutulur (hedef = −{korunma_lab_beta} × net; fark {korunma_lab_esik_usd} $ aşınca işlem; ücret, makas, funding dahil).",
    "kaldirac.maks_boy_sisme": "Borsanın en küçük emri (≈11 $) hedef pozisyon büyüklüğünün {maks_boy_sisme} katından büyükse seçimli kopya o işleme girmez (küçük kasada boyun şişmesini önler; 0 = kapalı).",
    "kaldirac.maks_marj_oran": "Kaldıraçta açık pozisyonların toplam teminatı kasanın {maks_marj_oran} katını geçemez; dolunca yeni pozisyon açılmaz, eklemeler kırpılır (0 = kapalı).",
    "kaldirac.trader_maks_poz": "Bir trader'ın aynı anda en çok {trader_maks_poz} açık kaldıraç pozisyonu kopyalanır (0 = sınırsız).",
    "kaldirac.poz_maks_kasa_pct": "Tek kaldıraç pozisyonunun teminatı kasanın %{poz_maks_kasa_pct}'ini geçemez; eklemeler de toplam açık sınırına uyar.",
    "lab_spot.koru_kaynak": "Korunan keşif kaynakları ({koru_kaynak}): bu kaynaklardan gelen trader izlemeye alındıktan sonra {koru_gun} gün izleme kapasitesi dolduğunda çıkarılmaz.",
    "lab_spot.izle_max": "Spot lab sürekli {izle_max} trader izler, en iyi {aday_max} aday kadroda; ana odada lab testini geçen en çok {oda_max} trader. Oda {oda_min} kişinin altındaysa boşluk deneme koltuğuyla dolar: en az {deneme_n} canlı gölgesi olan, kazançlar +%30'la sınırlanınca toplamı artı, 2/3'ü kârlı, aktif aday. Yetmezse koltuk boş kalır. Cüzdanı bulunamayan aday tam oda testini de geçerse deneme koltuğuna FOMO akışıyla (~18 sn gecikme, satış oranı bilinmez) girebilir (cuzdansiz_deneme: {cuzdansiz_deneme}); cüzdan doğrulanınca normal üye olur.",
    "lab_spot.aday_esik": "Aday kadro: 10 parametreden oluşan puan {aday_esik}+ olmalı (eşik doluluğa göre {esik_min}–{esik_max} arasında kendini ayarlar).",
    "lab_spot.test_n": "Ana oda: aday kadroda olup lab'a girdikten sonraki son {test_n} canlı gölge işlemi üç şartı birden geçmeli: her kazanç +%{test_kirp_pct} ile sınırlanınca toplam artı, kazanma oranı en az %{test_kazanma_oran_pct}, en iyi işlem hariç toplam artı (tek vuruşa, tek iyi seriye güven yok). Oda doluysa en kötü çıkar, yeni giren yerini alır.",
    "lab_spot.art_arda_zarar": "Odadaki trader'ın kapanan {art_arda_zarar} işlemi üst üste %{art_arda_zarar_pct}'ten fazla zarar ederse aday kadroya döner, izlenmeye devam eder (ücret düzeyindeki küçük eksiler zarar sayılmaz).",
    "lab_spot.bot_gunluk": "Bot: günde {bot_gunluk}+ yeni token alan ya da makine izi taşıyan (düzenli aralık, hep aynı tutar, 30 sn altı tutma) cüzdan kadroya alınmaz.",
    "lab_spot.scalper_dk": "Scalper: medyan tutma süresi {scalper_dk} dk altında olan kadroya alınmaz.",
    "lab_kaldirac.izle_max": "Kaldıraç lab Hyperliquid'de sürekli {izle_max} trader izler, en iyi {aday_max} aday; ana odada kanıtlanmış en çok {oda_max} trader. {oda_min} kişinin altında boşluk deneme koltuğuyla dolar (en az {deneme_n} canlı gölge, sınırlı toplam artı, 2/3 kârlı).",
    "lab_spot.deneme_koltuk": "Spotta {deneme_koltuk} deneme koltuğu odadan bağımsızdır: son {deneme_n}+ gölgesi kârlı aday yarım tutarla hemen kopyalanır, kötü sonuç verene (deneme şartı bozulana ya da art arda zarara) kadar koltukta kalır (0 = eski kural: oda_min − oda).",
    "lab_kaldirac.deneme_koltuk": "Kaldıraçta {deneme_koltuk} deneme koltuğu odadan bağımsızdır (0 = eski kural: oda_min − oda).",
    "lab_spot.oda_bosta_saat": "Ana odadaki trader {oda_bosta_saat} saat hiç alım yapmazsa koltuğu aktif bir adaya bırakır (aday kadroya döner).",
    "lab_kaldirac.oda_bosta_saat": "Kaldıraç odasındaki trader {oda_bosta_saat} saat hiç işlem yapmazsa koltuğu aktif bir adaya bırakır.",
    "lab_kaldirac.hft_gunluk": "Kaldıraçta günde {hft_gunluk}+ işlem yapan (piyasa yapıcı / yüksek frekans) kadroya alınmaz.",
    "lab_kaldirac.gecmis_gun": "Kaldıraç lab, yeni izlenen trader'ların son {gecmis_gun} günlük kapanmış işlemlerini Hyperliquid dolumlarından aynı kurallarla yeniden oynatır ({gecmis_dk} dk'da bir {gecmis_tur_n} trader, {gecmis_yenile_saat} saatte bir tazelenir). Bu geçmiş sonuçlar yalnız karnede bilgi olarak görünür; puana ve oda testine girmez (22 Eki: canlı gölgeyle ters ilişkili çıktı).",
    "lab_kaldirac.min_hesap_usd": "Hesabı {min_hesap_usd}$'ın altındaki kaldıraç trader'ı aday olamaz.",
    "eslesme.saatlik": "Cüzdan eşleştirme: FOMO akışında cüzdanı bilinmeyen trader (aday/oda ya da puanı {min_puan}+ ya da lab gölgesi artıda) alım yapınca o tokenda o saniyelerde zincirde aynı yönde işlem yapan cüzdanlar toplanır; iki farklı tokenda görünen ya da alarm tutarını tutan tek cüzdan bağlanır. Saatte en çok {saatlik} inceleme; 2 saatte bir {geriye_tur} trader'ın son {geriye_gun} günlük alarmları geriye dönük taranır. Her kaynaktan (FOMO, v1, Kolscan, eşleşme) cüzdan zincirde doğrulanmadan odaya alınmaz (cüzdansız deneme istisnası: lab_spot.cuzdansiz_deneme): akışın bildirdiği bir işlem o cüzdanda görülmeli ya da cüzdandan zincir sinyali yakalanmalı. Akışın bildirdiği işlem izlenen cüzdanda art arda görünmezse cüzdan çözülür; 6 saatte bir Helius ile {toplu_n} doğrulanmamış cüzdana bakılır (7 günlük alarm tokenlarından biri cüzdanda yoksa çözülür).",
    "telegram.durum_dk": "Telegram: {durum_dk} dk'da bir durum görseli (spot ve kaldıraç ayrı sayfa: kasa ve bilanço, ölçüler, kasa yeri / trend okumaları, açık ve kapanan işlemler iki sütun); boşta {bos_durum_dk} dk'da bir. Gün sonu {gun_sonu}. Tüm mesajlar sessiz.",
}


def _merge(base: dict, over: dict, path: str = "", warn: list | None = None) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        p = f"{path}.{k}" if path else k
        if k not in base:
            out[k] = v
            if warn is not None and not path.startswith("anahtar"):
                warn.append(p)
            continue
        d = base[k]
        if isinstance(d, dict) and isinstance(v, dict):
            out[k] = _merge(d, v, p, warn)
        elif not _uyumlu(d, v):
            if warn is not None:
                warn.append(f"{p} (tip uyumsuz, varsayılan)")
        else:
            out[k] = float(v) if isinstance(d, float) else v
    return out


def _uyumlu(d, v) -> bool:
    if isinstance(d, bool) or isinstance(v, bool):
        return isinstance(d, bool) and isinstance(v, bool)
    if isinstance(d, (int, float)):
        return isinstance(v, (int, float))
    return type(d) is type(v)


# 19 Kas (2. dış inceleme): panel /api/ayar ve Telegram /ayar AYNI kapıdan geçer (önceden sınırlar yalnız paneldeydi;
# Telegram'dan stop %0,3 ya da NaN yazılabiliyordu). Değiştirilemeyen önekler + para etkili sayıların aralıkları.
KORUMALI_ONEK = ("anahtar.", "genel.mod_", "telegram.", "genel.nabiz_url")
AYAR_SINIR = {
    "spot.sender_bahsis_lamport": (0, 100_000),        # 0,0001 SOL; Sender en az 5.000 ister
    "spot.kasa_pct": (0, 20), "spot.stop_pct": (5, 90), "spot.maks_islem_usd": (0, 5_000),
    "spot.gercek_alim_kayma_bps": (50, 2_000),
    "kaldirac.secim_kaldirac": (1, 5), "kaldirac.secim_marj_oran": (0, 0.9), "kaldirac.secim_guclu_kat": (0.5, 2), "kaldirac.maks_boy_sisme": (0, 5), "kaldirac.secim_stop_fiyat_pct": (0, 50), "kaldirac.borsa_stop_pay_pct": (0.5, 20), "kaldirac.borsa_stop_maks_n": (0, 50), "kaldirac.maker_bekle_sn": (0, 30), "kaldirac.maker_ucret_pct": (0, 0.1),
    "kaldirac.maks_kaldirac": (1, 10), "kaldirac.secim_maks_poz": (0, 30),
    "kaldirac.trend_sok_pct": (0, 0.5), "kaldirac.trend_sok_saat": (1, 48), "kaldirac.trend_risk_k": (0, 10),      # 9 Ara: oran (0,04 = %4); 0 = kapalı
    "boyut.tavan_kasa_usd": (0, 100_000_000), "boyut.maks_acik_oran": (0, 1),     # 9 Ara: 0 = sınırsız; 0 < v < 100 ayrıca reddedilir
}


def ayar_denetle(g: dict) -> str | None:
    """Döner: None = geçerli; metin = ret nedeni."""
    import math
    # 23 Kas (Neon denetimi, doğrulandı): noktasız üst bölüm ("anahtar", "telegram", "genel", "spot" …) sözlük olarak
    # gönderilince önek denetimi ve sayı sınırları atlanıyordu (jeton silinip 2FA düşürülebilir, çekim adresi değişebilirdi).
    # Bölüm / sözlük değeri hiçbir yoldan kabul edilmez; yalnız "bolum.anahtar" biçimli tekil ayarlar.
    for k, v in g.items():
        if "." not in str(k) or isinstance(v, dict):
            return f"{k}: yalnız 'bölüm.ayar' biçiminde tekil ayar değiştirilebilir"
    korumali = [k for k in g if (str(k) + ".").startswith(KORUMALI_ONEK) or str(k).startswith(KORUMALI_ONEK)]
    if korumali:
        return f"bu ayar buradan değişmez: {', '.join(korumali)}"
    for k, v in g.items():
        if isinstance(v, float) and not math.isfinite(v):
            return f"{k}: geçersiz sayı"
    for k, (alt, ust) in AYAR_SINIR.items():
        if k in g:
            try:
                v = float(g[k])
            except (TypeError, ValueError):
                return f"{k}: sayı olmalı"
            if not math.isfinite(v) or not alt <= v <= ust:
                return f"{k}: {alt:g} ile {ust:g} arasında olmalı"
    if "boyut.tavan_kasa_usd" in g and 0 < float(g["boyut.tavan_kasa_usd"]) < 100:
        return "boyut.tavan_kasa_usd: 0 (sınırsız) ya da en az 100 olmalı"
    return None


class Ayar:
    """Canlı ayar nesnesi. `a.get("spot.stop_pct")` ya da `a["spot"]["stop_pct"]`."""

    def __init__(self, dosya: Path = DOSYA):
        self.dosya = dosya
        self.data: dict = copy.deepcopy(DEFAULTS)
        self.mtime = 0.0
        self.abone: list[Callable[[set[str]], None]] = []
        self._kilit = threading.Lock()
        self.yukle()

    def __getitem__(self, k):
        return self.data[k]

    def get(self, yol: str, vars=None):
        cur: Any = self.data
        for p in yol.split("."):
            if not isinstance(cur, dict) or p not in cur:
                return vars
            cur = cur[p]
        return cur

    def yukle(self) -> set[str]:
        try:
            ham = json.loads(self.dosya.read_text(encoding="utf-8")) if self.dosya.exists() else {}
            self.mtime = self.dosya.stat().st_mtime if self.dosya.exists() else 0.0
        except (OSError, json.JSONDecodeError) as e:
            # 24 Kas (Neon denetimi): AÇILIŞTA dosya bozuksa sessizce varsayılanlarla (mod sim, risk kapalı, süzgeçsiz) başlanıyordu;
            # gerçek pozisyonlar yönetimsiz kalırdı. İlk yüklemede hata fırlatılır (gözetmen çökme uyarısı gönderir).
            if not getattr(self, "_yuklendi", False):
                raise RuntimeError(f"settings.json okunamadı, motor başlatılmıyor: {e!r}") from e
            log.warning("settings.json okunamadı (%s); önceki ayarlar kullanılıyor", e)
            return set()
        uyari: list = []
        yeni = _merge(DEFAULTS, ham, warn=uyari)
        for u in uyari:
            log.warning("ayar: tanınmayan/uyumsuz anahtar %s", u)
        degisen = _diff(self.data, yeni)
        self.data = yeni
        self._yuklendi = True
        return degisen

    def kontrol(self) -> set[str]:
        """Dosya değiştiyse yükler, değişen yolları abonelere bildirir."""
        try:
            m = self.dosya.stat().st_mtime
        except OSError:
            return set()
        if m == self.mtime:
            return set()
        return self._bildir(self.yukle())

    def _bildir(self, deg: set[str]) -> set[str]:
        if deg:
            log.info("ayar değişti: %s", ", ".join(sorted(d for d in deg if not d.startswith("anahtar")))[:400] or "anahtar")
            for f in list(self.abone):
                try:
                    f(deg)
                except Exception:  # noqa: BLE001
                    log.exception("ayar abonesi hata verdi")
        return deg

    def ayarla(self, degisiklik: dict[str, Any], kim: str = "?") -> dict:
        """Yol->değer sözlüğünü doğrulayıp dosyaya yazar. Döner: {yol: (eski, yeni)}."""
        with self._kilit:
            # 10 Kas: dosya o an okunamazsa (düzenleyici / antivirüs kilidi, yarım JSON) önceden ham = {} ile devam edilip dosya
            # YALNIZ değişen anahtarla yeniden yazılıyordu: bütün API anahtarları, Telegram jetonu ve ayarlar silinirdi
            # (yazanlar: panel, Telegram /dur, konsey, bekçi). Artık 3 kez denenir, olmazsa yazım iptal edilir.
            ham, hata = None, None
            for _ in range(3):
                try:
                    ham = json.loads(self.dosya.read_text(encoding="utf-8")) if self.dosya.exists() else {}
                    break
                except (OSError, json.JSONDecodeError) as e:
                    hata = e
                    time.sleep(0.15)
            if ham is None or not isinstance(ham, dict):
                raise RuntimeError(f"settings.json okunamadı, ayar yazılmadı: {hata!r}")
            sonuc = {}
            for yol, deger in degisiklik.items():
                d = DEFAULTS
                for p in yol.split("."):
                    d = d.get(p) if isinstance(d, dict) else None
                if d is None and not yol.startswith("anahtar."):
                    raise KeyError(f"bilinmeyen ayar: {yol}")
                if isinstance(d, bool):
                    deger = deger if isinstance(deger, bool) else str(deger).lower() in ("1", "true", "evet", "açık", "acik")
                elif isinstance(d, (int, float)) and not isinstance(d, bool):
                    deger = float(deger) if isinstance(d, float) else int(float(deger))
                cur = ham
                parts = yol.split(".")
                for p in parts[:-1]:
                    cur = cur.setdefault(p, {})
                sonuc[yol] = (self.get(yol), deger)
                cur[parts[-1]] = deger
            try:                                        # son sağlam hali yanında dursun (settings.json.bak; git dışı)
                if self.dosya.exists():
                    import shutil
                    shutil.copyfile(self.dosya, self.dosya.with_suffix(self.dosya.suffix + ".bak"))
            except OSError:
                pass
            yaz_json(self.dosya, ham)
        log.info("ayar yazıldı (%s): %s", kim, {k: v[1] for k, v in sonuc.items() if not k.startswith("anahtar")})
        # 24 Eki: değişiklik zamanına bakmadan yeniden yüklenir — aynı saat tikinde iki yazımda (dosya zaman damgası
        # aynı) ikinci değişiklik bellekte HİÇ uygulanmıyordu (ör. art arda panel/Telegram/konsey komutları)
        self._bildir(self.yukle())
        return sonuc

    def kurallar(self) -> list[dict]:
        """Kural kitabı: canlı değerlerle doldurulmuş açıklamalar."""
        out = []
        for yol, metin in ACIKLAMA.items():
            bolum = yol.split(".")[0]
            vals = dict(self.data.get(bolum) or {})
            for k, v in list(vals.items()):
                if isinstance(v, list) and v and all(isinstance(x, (str, int, float)) and not isinstance(x, bool) for x in v):
                    vals[k] = (", " if isinstance(v[0], str) else "/").join(str(int(x)) if isinstance(x, float) and x.is_integer() else str(x) for x in v)   # 8 Ara
                if isinstance(v, float) and v <= 1.0 and k.endswith(("oran", "kat")):
                    vals[k + "_pct"] = round(v * 100)
                if isinstance(v, float):
                    vals[k] = (f"{int(v):,}".replace(",", ".") if v.is_integer()
                               else f"{v:.4g}".replace(".", ","))
            try:
                out.append({"bolum": bolum, "yol": yol, "metin": metin.format(**vals), "deger": self.get(yol)})
            except (KeyError, IndexError, ValueError):
                out.append({"bolum": bolum, "yol": yol, "metin": metin, "deger": self.get(yol)})
            out[-1]["yururlukte"] = self.yururlukte(yol)
        return out

    def yururlukte(self, yol: str) -> bool:
        """8 Ara (kullanıcı: Kurallar sayfası son sisteme göre): kural şu an işlemi etkiliyor mu. Kaldıraç trend modundayken kopya
        kuralları (kaldirac.* trend_ dışı, kal_cep, lab_kaldirac) kapalı; kapalı cepler ve anahtarlar kapalı; spot sabit oranla
        boylanırken eski tutar eğrisi (boyut ref / deneme / ikna) kapalı."""
        b, k = yol.split(".", 1)
        trend = bool(self.get("kaldirac.trend_ana"))
        if b in ("kal_cep", "lab_kaldirac"):
            return not trend and bool(self.get("kal_cep.aktif") if b == "kal_cep" else True)
        if b == "kaldirac":
            if k.startswith("trend_"):
                return trend
            if trend:
                return False
        if b == "cep":
            if not self.get("cep.aktif"):
                return False
            if k.endswith("_aktif") and k != "aktif":
                return bool(self.get(yol))
        if b == "boyut" and k in ("ref_islem_usd", "deneme_kat", "ikna") and float(self.get("spot.kasa_pct") or 0) > 0:
            return False
        v = self.get(yol)
        if isinstance(v, bool) and k.endswith(("aktif", "_ana", "suzgec")):
            return v
        return True


def _diff(a: dict, b: dict, path: str = "") -> set[str]:
    out = set()
    for k in set(a) | set(b):
        p = f"{path}.{k}" if path else k
        x, y = a.get(k), b.get(k)
        if isinstance(x, dict) and isinstance(y, dict):
            out |= _diff(x, y, p)
        elif x != y:
            out.add(p)
    return out


def yaz_json(yol: Path, veri: Any):
    """Atomik JSON yazımı (yarım dosya kalmaz)."""
    tmp = yol.with_suffix(yol.suffix + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in range(5):
        try:
            os.replace(tmp, yol)
            return
        except PermissionError:
            time.sleep(0.1 * (i + 1))
    os.replace(tmp, yol)
