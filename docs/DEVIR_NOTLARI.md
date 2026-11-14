# DEVİR NOTLARI — 14 Kas 2026 (v3 sıfırlama ve elden geçirme sonrası)

> Yeni sohbette önce bunu, sonra `DURUM.md`'nin son bölümünü ("14 Kas — v3") oku.
> İki masa da simülasyon, 14 Kas'ta 200 $ + 200 $ ile yeniden başladı. Gerçek para YOK.

## 0. Hızlı yön bulma
- Proje kökü bu depodur (canlı kopya ayrı bir klasörde çalışır).
- Çalışma düzeni:
  - `EtreV2.pyw` masaüstü uygulaması gözetmeni (`calistir.py`) ayakta tutar; gözetmen `etre2/**/*.py` değişince içe aktarma testi
    yapıp motoru yeniden başlatır (en az 10 dk arayla).
  - Toplu düzenlemede önce `veri/yeniden_baslat_ertele.txt` oluştur, bitince sil. Motoru tümden durdurmak: `veri/motor_durdur.txt`.
  - `settings.json` sıcak yüklenir. Yeni ayar anahtarı önce `etre2/ayar.py` DEFAULTS'a eklenmeli.
- Portlar: panel `127.0.0.1:8800`, gözetmen kilidi `8801`, uygulama kilidi `8802`, motor kilidi `8803`.
- Veri: `veri/etre2.db`, `veri/arsiv.db` (SQLite, WAL). Yedekler `veri/yedek/` (v3 öncesi tam yedek: `etre2_20261114_*_v3_sifirlama_oncesi.db`).
- Testler: `.venv\Scripts\python.exe -X utf8 tests\hepsi.py` (ağ yok, ~1 dk).
- Kullanıcı kuralları: Türkçe; açık eleştiri; ücretli servis yok; amaç gerçek para (~200 $); kullanıcı verisi (sinyal, lab_sonuc, olay,
  trader_log) sorulmadan SİLİNMEZ; dondurma kuralı yok (doğrusu hemen yapılır, DURUM.md'ye yazılır).
- Windows notu: dosyaların çoğu CRLF; Git Bash heredoc'unda Türkçe kesme işaretli uzun betikler kırılıyor -> betiği dosyaya yaz.

## 1. Dürüst tablo (14 Kas): kanıtlanmış kâr YOK
- Ana masa (5–13 Kas): spot 56 kapanış +0,17 SOL ama en iyi 3 işlem hariç −0,31 (GA −%4,9..+%12,5); kaldıraç kopya 115 kapanış −4,13 $.
- Bağımsız doğrulama (14 Kas, DURUM.md):
  - Spot gerçek teklif kolu 14.267 gölge: ort −%7,3; ≥3000 $ alımlar (n444) yaklaşık −%1; hiçbir büyüklük bandı artıda değil.
  - Hyperliquid: 4,8 M dolumdan 12.053 İLERİ dönük pozisyon: BTC'siz, maliyet dahil −%0,02 ± 0,05. Seçim kuralı (14 g ort > %0,5):
    +%0,15 ± 0,21 (en iyi 3 trader hariç −%0,15). İzlemeye alınmadan ÖNCEKİ dolumlar +%0,34 görünür: hayatta kalma yanlılığı.
  - Tuzak: `hl_dolum` içinde `#` ile başlayan coinler 0–1 fiyatlı tahmin piyasalarıdır; analizde çıkarılmazsa sahte +%1–18 kazanç üretir.
- Sonuç: kural değişikliğiyle kâr üretilemedi. v3 bu yüzden kural eklemedi; sermayeyi korur ve boyu kanıta bağlar.

## 2. Yürürlükteki sistem (v3)
### Ortak
- **Kanıta bağlı boy** (`etre2/risk.py`, `risk.aktif`): her masa kendi kapanmış kopya işlemlerine göre pilot ×0,5 (n<30) · zayıf ×0,25
  (GA üstü < 0) · aday ×0,75 (ort > 0, en iyi 3 hariç > 0) · kanıtlı ×1,0 (n ≥ 60, GA altı > 0, tek işlem payı ≤ %50). Kasa dönem
  zirvesinden ≥ %10 gerideyse ayrıca ×0,5. İşlemi durdurmaz. Görünür: `/api/saglik` -> `risk`, Telegram durum metni.
- Sinyal sırası: önce ana masa, sonra lab (para yolu ölçümü beklemez).

### Spot (Solana büyük alım kopyası, sim, **USDC tabanlı**)
- `spot.birim = "USDC"`: alım USDC -> token, satış token -> USDC; nakit dolar kalır. (19 Eki–13 Kas: kasa SOL cinsinden +%9,5, SOL
  104 -> 80 $ olduğu için dolar cinsinden −%16 idi.) Ücret ve kira SOL ölçümünden o anki kurla USDC'ye çevrilir.
  Defterde `_sol` adlı alanlar hesap birimi tutarıdır; `kasa.ozet("spot")["sol_usd"]` = hesap biriminin $ fiyatı (USDC'de 1,0).
- Giriş: izlenen trader'ın ≥3000 $ alımı, likidite ≥30k $, 24 sa içindeki ilk alım, token başına tek açık işlem, kalabalık yok,
  fiyat bandı +%3/−%5, gecikmeli sıçrama yok, rug/satılabilirlik denetimi, trader puanı ≥45, token 12 sa öncesinden yukarıda.
- Boyut: kasanın %8'i × risk çarpanı (pilotta %4 ≈ 8 $). Çıkış: stop −%30, 1,5x'te ana para, merdiven 3/6/12x, zirveden −%30,
  süreli stop/kâr, ayna satış, 48 sa.
- **Gerçek yürütme USDC'ye taşındı (14 Kas 01:00) ama zincirde HİÇ denenmedi.** Alım USDC -> token, satış token -> USDC; dolum
  karşı paradan okunur (`kendi_dolum(..., kote)`, işlem `ham.kote`); kasa nakdi zincirdeki USDC bakiyesi; SOL yalnız gaz
  (`spot.gaz_min_sol` 0,02 altında alım gönderilmez, `gaz_uyari_sol` 0,05 altında uyarı). Dışarıdan USDC yatırma/çekme USDC token
  hesabının imzalarından taranır (`yatirma_son_imza:usdc`). USDC çekimini bot YAPMAZ (elle; tarama 'cekim' yazar). Gerçekte kira
  deftere 0 yazılır (SOL gaz bakiyesinin işi). Geçiş için sihirbaz: ≥100 USDC, gaz ≥0,05 SOL, **1 USDC deneme alım-satımı**
  (eski SOL denemesi sayılmaz). İlk gerçek doğrulama o denemedir.

### Kaldıraç (Hyperliquid seçimli kopya, sim)
- Son 14 günde kopya getirisi ort > %0,5 (n≥5, medyan tutuş ≥15 dk) trader'ların altcoin açılışları; 2x (coin maksimumunun en az 1 altı),
  teminat = kasa × 0,5 / 10 × risk çarpanı (pilotta ≈ 5 $), en çok 10 pozisyon, |long−short| ≤ 4, fiyat %10 aleyhe stop,
  geç sinyal sınırı 90 sn, inanç ≥1,5 elenir, trader kapatınca çıkış, 48 sa, fonlama süzgeci.
- v3: kapanış pozisyon başı kilitli (`_kapat` -> `_kapat_ic`): izle / trader olayı / mutabakat aynı pozisyonu iki kez kapatamaz.

## 3. Bilinen açıklar / sıradaki işler
- Spot gerçek USDC yolu yalnız sahte RPC / Jupiter ile test edildi (tests/test_v3_usdc_gercek.py). Gerçeğe geçmeden önce sihirbazın
  1 USDC denemesi yapılmalı ve sonucu (maliyet_usdc, gaz_sol, dolumda `kote`) gözle okunmalı; USDC SPL çekimi yazılmadı.
- Mimari borç (14 Kas haritası, DURUM.md): bileşenler `Motor` nesnesi üzerinden birbirinin özel yöntemlerine uzanıyor; para mutabakatı
  motor / masa / yürütücü arasında dağınık; olay döngüsünde eşzamanlı DB çağrıları (`kasa.ozet` her tutar hesabında 5+ SUM);
  ~50 sessiz `except Exception`. Paket yeniden yapılandırması (alt paketlere bölme) YAPILMADI.
- Kural sinyallerinin ~%55'i cüzdanı bilinmeyen FOMO trader'larından geliyor ve 18–60 sn geç.
- `veri/yedek/settings_*.json` ve `settings.json.bak` anahtar içerir: `veri/` klasörünü hiçbir yere kopyalama.

## 4. Araçlar
- "Sistemi kontrol et": `araclar/kontrol_islem.py`, `kontrol_kal_masa.py`, `kontrol_kal_oruntu.py`, `kontrol_risk.py`; sonra
  `/api/saglik` (içinde `risk`) ve `motor.log` uyarı özeti.
- Sıfırlama: `araclar/sifirla_v3.py [--uygula]` (motor kapalıyken; açıkları kapatır, ana defteri arşivler, 200 $ + 200 $).
- Ölçüm: `araclar/kural_sinav.py`, `ileri_test_spot_suzgec.py`, `esik_takip.py`, panel Bekçi sekmesi, Telegram `/bekci`.
- Arşiv (çalışan sistemin parçası değil): `araclar/arsiv/OKU.md` (kapanan testler `kapanan_testler/`).
