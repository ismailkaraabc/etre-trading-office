# ETRE v2 · Trading — kullanım

Tek program, tek motor. İki eşit taraf: **Spot** (Solana meme token) ve **Kaldıraç** (Hyperliquid perps). İkisi de
simülasyonda 200 $ ile başlar (14 Kas v3; spot kasası USDC, kaldıraç USDC). İşlem boyu kanıta bağlıdır: kapanmış kopya işlemleri
kâr kanıtı oluşturana dek yarım boy ("pilot"), kanıt oluştukça kendiliğinden büyür (`etre2/risk.py`); simülasyon gerçek gibidir (gerçek Jupiter teklifleri, v1'in 353 gerçek işleminden ölçülen
kayma ve ücretler, kira, funding, likidasyon).

## Açma / kapama
- Masaüstü / Başlat menüsü: **ETRE v2 - Trading Office** kısayolu (adı kurulumdan kalır; oturum açılınca kendiliğinden de açılır).
- Pencereyi kapatmak tepsiye indirir; motor ve Telegram çalışmaya devam eder.
- Tepsi menüsü: Paneli göster · Tarayıcıda aç (http://127.0.0.1:8800) · Kayıt klasörü · Motoru yeniden başlat ·
  Uygulamayı kapat (motor çalışır) · Her şeyi durdur (bakım).
- Elle: `EtreV2\.venv\Scripts\pythonw.exe EtreV2\EtreV2.pyw`. Gözetmen: `calistir.py` (motoru ayakta tutar).

## Ekran (terminal paneli)
Üst menü (rakam tuşlarıyla da açılır): **1 Genel** · **2 Spot** · **3 Kaldıraç** · **4 İşlemler** · **5 Bekçi** · **6 Lab** ·
**7 Trader** · **8 Finans** · **9 Kurallar** · **0 Diğer**. Sağda olay akışı (üstteki "Akış" düğmesiyle gizlenir).

- Spot / Kaldıraç sekmesinin başlığında **Yeni girişleri durdur / Girişleri aç** düğmesi (açık işlemler kurallarla kapanır).
- **0 Diğer**: Kaldıraç Lab · Spot traderlar · Keşif · Spot / Kaldıraç masası · Sistem sağlığı · Telegram (aç/kapa, deneme
  gönderimi, kart önizleme) · Arşiv.
- İşleme tıklayınca ayrıntı çekmecesi, trader adına tıklayınca karnesi açılır.

10 Kas: ofis (piksel / 3B ofis, karakterler, sözler, ajanlar) kaldırıldı. İşlevleri `etre2/arkaplan.py`'de isimsiz sürer:
bağlantı / hata / maruziyet uyarıları, saatlik mum arşivi, gece ML eğitimi ve gece rafı, ayar komutlarının karar defteri.
3B ofis dosyaları: `FomBot\EtreV2_ofis_arsiv\` (projeden çıkarıldı; silinebilir).

## Telegram (hepsi sessiz)
5 dk'da bir durum görseli (boşta saatte bir) · 23:55 gün sonu özeti · işlem bülteni (alım/satış teknik ayrıntılı) ·
para çekme · uyarılar · ayar kararları.

Komutlar (menüde ve `/yardim`'da): `/durum` `/gunluk` `/spot` `/kaldirac` `/kasa` `/trader ad` `/cuzdan`
`/cek spot 0,5` `/cek spot fazla` `/kurallar` `/bekci` `/ayar yol değer` `/dur [taraf]` `/devam [taraf]` `/yardim`

## Para
- Ana cüzdan: panelde Finans sayfasından girilir. Çekim: serbest nakit hemen, kalanı işlemler kapandıkça en yakın güvenli anda.
  Açık işlemler asla zorla kapatılmaz. Kasa 10.000 $'ı geçerse fazlası "fazla para" olarak görünür (`/cek spot fazla`).
- İşlem tutarı: spot kasanın %8'i, kaldıraç teminatı kasanın %5'i (10 pozisyon, kasanın yarısı); ikisi de kanıt çarpanıyla
  (pilot ×0,5 · zayıf ×0,25 · aday ×0,75 · kanıtlı ×1) ve kasa zirveden %10 gerideyse ayrıca ×0,5 ile ölçeklenir.
- Sıfırlama: motor kapalıyken `araclar\sifirla_v3.py --uygula` (açık işlemleri kapatır, eski işlemleri arşivler, 200 $ + 200 $).

## Gerçeğe geçiş (her taraf ayrı, tek tuş: üst çubukta "Gerçeğe geç")
> 14 Kas (v3): SPOT artık USDC ile çalışır. Spot cüzdanına en az 100 USDC ve gaz için ~0,1 SOL yatırın (SOL yalnız ağ ücreti ve
> token hesabı kirası içindir; 0,05'in altına inince bot uyarır, 0,02'nin altında alım göndermez). Deneme alım-satımı 1 USDC ile
> yapılır. USDC çekimini bot yapmaz: cüzdandan elle gönderin, bot çekimi görüp kasaya yazar. Aşağıdaki "2 SOL" / "0,01 SOL"
> ifadeleri eski SOL kasası içindir. Bu yol henüz zincirde hiç çalışmadı; ilk doğrulama 1 USDC denemesidir.
1. Spot: cüzdana (Finans'taki spot adresi) en az 2 SOL yatırın. Kaldıraç: Hyperliquid adresine (Finans'taki EVM adresi)
   2 SOL karşılığı USDC'yi Relay / Garden ile doğrudan perps hesabına gönderin.
2. "Deneme alım-satımı": spot 0,01 SOL JUP al-sat; kaldıraç ~11 $ BTC aç-kapat (gerçek para; onay metni: ONAYLIYORUM).
3. Kontroller yeşilse "Gerçeğe geç". Geri dönüş: "Simülasyona dön" (açık gerçek işlemler kurallarla kapanmaya devam eder).

## Geliştirme (motor durmaz)
- Ayarlar: `settings.json` — kaydedince 2 sn içinde uygulanır, motor yeniden başlamaz. Değişiklik karar defterine
  "geliştirme" olarak kaydedilir (Kurallar sayfası).
- Kod: `etre2\` altında bir dosya değişince gözetmen önce ayrı süreçte içe aktarma testi yapar; geçerse motoru yeniden
  başlatır (durum veritabanında, kayıp yok), geçmezse eski motor çalışmaya devam eder (`veri\kayit\gozetmen.log`).
- Testler: `.venv\Scripts\python.exe -X utf8 tests\hepsi.py`
- Bakım: `veri\motor_durdur.txt` varsa motor başlamaz.

## Klasörler
`etre2\` kod · `etre2\web\` panel arayüzü · `veri\etre2.db` canlı veritabanı · `veri\arsiv.db` arşiv (v1'in
tüm tabloları `v1_*`, `v1e_*`) · `veri\cuzdan\` şifreli anahtarlar (DPAPI) · `veri\kayit\` kayıtlar · `veri\raf\` gece rafı ·
`araclar\` kontrol ve bakım araçları (`araclar\arsiv\` yalnız geçmiş).

## Donanım notu (25 Eki)
Bot, video render ve yükleme yapan iş istasyonunda çalışıyor; 25 Eki'de boş RAM 2 GB'a düştü ve 6 MB/sn yükleme akış gecikmesini artırdı. Motor süreci artık 'normal üstü' öncelikle çalışır, ama en sağlam çözüm botu kendi makinesine almak: eski bir dizüstü ya da ikinci el mini PC (tek seferlik maliyet, aylık ücret yok). Kurulum: klasörü kopyala, `kur.py`, settings.json ve `veri/` taşı, bu makinede `veri/motor_durdur.txt` ile motoru durdur. Aynı makinede kalınacaksa render işlerini bot saatlerinden ayır; `/api/saglik` -> kalite.ram_bos_mb ve pump.ham_akis değerleri yükü gösterir.
