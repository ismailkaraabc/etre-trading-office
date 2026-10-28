# ETRE v2 · Trading Office — kullanım

Tek program, tek motor. İki eşit taraf: **Spot** (Solana meme token) ve **Kaldıraç** (Hyperliquid perps). İkisi de
simülasyonda 2 SOL ile başlar; simülasyon gerçek gibidir (gerçek Jupiter teklifleri, v1'in 353 gerçek işleminden ölçülen
kayma ve ücretler, kira, funding, likidasyon).

## Açma / kapama
- Masaüstü / Başlat menüsü: **ETRE v2 - Trading Office** (oturum açılınca kendiliğinden de açılır).
- Pencereyi kapatmak tepsiye indirir; motor ve Telegram çalışmaya devam eder.
- Tepsi menüsü: Ofisi göster · Tarayıcıda aç (http://127.0.0.1:8800) · Kayıt klasörü · Motoru yeniden başlat ·
  Uygulamayı kapat (motor çalışır) · Her şeyi durdur (bakım).
- Elle: `EtreV2\.venv\Scripts\pythonw.exe EtreV2\EtreV2.pyw`. Gözetmen: `calistir.py` (motoru ayakta tutar).

## Ekran
- **Solda canlı durum**: spot ve kaldıraç yan yana — kasa ($ ve SOL), grafik, açık işlemler, son 5 kapanan, oda/aday.
- **Sağda ofis**: odaya tıklayınca sol ekranda o odanın sayfası açılır, aynı odaya tekrar tıklayınca (ya da Esc) kapanır.

| Oda | Sayfada |
|---|---|
| Makam | İki kasa, bugün, giriş durdur/aç, konsey kararları |
| Sekreterlik | Bütün kurallar (canlı ayarlardan), karar defteri (oylarıyla) |
| Finans · Cüzdanlar | 3 cüzdan (adrese tıkla = kopyala), token içerikleri (contract adresleriyle), bakiyeler $, para çekme, tutar eğrisi |
| Denetim | API bütçeleri, bağlantılar, hata/uyarı kayıtları |
| Haberleşme | Telegram aç/kapa, deneme gönderimi, kart önizleme, son mesajlar |
| Arşiv | Arşiv tabloları (v1 dahil), günlükler, gece rafı |
| Spot / Kaldıraç Trader Odası | Ana oda üyeleri (puan, lab testi, sonuçlar), aday kadro, giriş-çıkış geçmişi |
| Spot / Kaldıraç Masası | Açık işlemler, son kararlar ve atlama nedenleri, yürütme ölçüleri, kural kolları |
| Spot / Kaldıraç Lab | Kadro hunisi, puan ağırlıkları (önsel / öğrenilen), en yüksek puanlılar, son gölge sonuçlar |

Trader adına tıklayınca karnesi açılır (10 parametre, lab testi, gölge ve ana defter işlemleri, kadro geçmişi).

## Telegram (hepsi sessiz)
5 dk'da bir durum görseli (spot + kaldıraç açık işlemler, son 5 kapanan; boşta saatte bir) · 23:55 gün sonu özeti ·
her alım/satış teknik ayrıntılı metin · ana oda giriş/çıkış nedenleriyle · para çekme · uyarılar · konsey kararları ·
günde ~35 karakter sözü (bazen oda görseliyle).

Komutlar: `/durum` `/spot` `/kaldirac` `/oda [spot|kaldirac]` `/aday` `/trader ad` `/kasa` `/cuzdan`
`/cek spot 0,5` `/cek spot fazla` `/kurallar` `/ajanlar` `/konsey` `/ayar yol değer` `/dur [taraf]` `/devam` `/gunluk` `/yardim`

## Para
- Ana cüzdan: Finans odasından girilir. Çekim: serbest nakit hemen, kalanı işlemler kapandıkça en yakın güvenli anda.
  Açık işlemler asla zorla kapatılmaz. Kasa 10.000 $'ı geçerse fazlası "fazla para" olarak görünür (`/cek spot fazla`).
- İşlem tutarı: 200 $ kasada 5,2 $; kasa büyüdükçe azalarak büyür (1.000 $ → ~20,7 $, 10.000 $ → ~150 $, sonrası sabit).

## Gerçeğe geçiş (her taraf ayrı, tek tuş: üst çubukta "Gerçeğe geç")
1. Spot: cüzdana (Finans'taki spot adresi) en az 2 SOL yatırın. Kaldıraç: Hyperliquid adresine (Finans'taki EVM adresi)
   2 SOL karşılığı USDC'yi Relay / Garden ile doğrudan perps hesabına gönderin.
2. "Deneme alım-satımı": spot 0,01 SOL JUP al-sat; kaldıraç ~11 $ BTC aç-kapat (gerçek para; onay metni: ONAYLIYORUM).
3. Kontroller yeşilse "Gerçeğe geç". Geri dönüş: "Simülasyona dön" (açık gerçek işlemler kurallarla kapanmaya devam eder).

## Geliştirme (motor durmaz)
- Ayarlar: `settings.json` — kaydedince 2 sn içinde uygulanır, motor yeniden başlamaz. Değişiklik konseye "geliştirme"
  olarak kaydedilir; ajanların görüşü Sekreterlik'te.
- Kod: `etre2\` altında bir dosya değişince gözetmen önce ayrı süreçte içe aktarma testi yapar; geçerse motoru yeniden
  başlatır (durum veritabanında, kayıp yok), geçmezse eski motor çalışmaya devam eder (`veri\kayit\gozetmen.log`).
- Testler: `.venv\Scripts\python.exe -X utf8 tests\test_cekirdek.py`
- Bakım: `veri\motor_durdur.txt` varsa motor başlamaz.

## Klasörler
`etre2\` kod · `etre2\web\` arayüz ve ofis görselleri · `veri\etre2.db` canlı veritabanı · `veri\arsiv.db` arşiv (v1'in
tüm tabloları `v1_*`, `v1e_*`) · `veri\cuzdan\` şifreli anahtarlar (DPAPI) · `veri\kayit\` kayıtlar · `veri\raf\` gece rafı ·
Önceki sürümlerin kodu: `arsiv/`.
