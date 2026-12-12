# etre · kullanım

Tek program, tek motor. İki masa: **Kaldıraç** (Hyperliquid perps, 6 Aralık'tan beri trend modu) ve **Spot** (Solana meme token,
seçimli kopya cepleri). İkisi de simülasyonda başlar; simülasyon gerçek gibidir (gerçek Jupiter teklifleri, ölçülmüş kayma ve
ücretler, hesap kirası, fonlama, likidasyon). İşlem boyu kanıta bağlıdır (`etre2/risk.py`).

## Açma / kapama
- `kur.py kisayol` masaüstü ve Başlat kısayolunu kurar; oturum açılınca uygulama kendiliğinden de açılır.
- Pencereyi kapatmak tepsiye indirir; motor ve Telegram çalışmaya devam eder.
- Tepsi menüsü: Paneli göster · Tarayıcıda aç (http://127.0.0.1:8800) · Kayıt klasörü · Motoru yeniden başlat ·
  Uygulamayı kapat (motor çalışır) · Her şeyi durdur (bakım).
- Elle: `.venv\Scripts\pythonw.exe EtreV2.pyw`. Gözetmen `calistir.py` motoru ayakta tutar.

## Panel
Üst menü (rakam tuşlarıyla da açılır): **1 Genel** · **2 Spot** · **3 Kaldıraç** · **4 İşlemler** · **5 Lab** · **6 Finans** ·
**7 Kurallar** · **0 Diğer**. Sağda olay akışı ("Akış" düğmesiyle gizlenir).

- Masa başlığında **Yeni girişleri durdur / Girişleri aç** düğmesi (açık işlemler kurallarla kapanır).
- Kaldıraç bölümünde trend okumaları: her coin için 9 dönemin oyu, tutulan yön, "şimdi okunsa" sonucu ve sıradaki okumaya kalan süre.
- Açık işlemlerde "stop %X" borsadaki yedek stopa fiyat uzaklığıdır; toplam satırında büyüklük ve net yön görünür.
- İşleme tıklayınca ayrıntı çekmecesi (fiyat yolu, giriş nedeni, çıkış kuralı), trader adına tıklayınca karnesi açılır.

## Telegram (hepsi sessiz)
Durum sayfaları (spot · kaldıraç) · her alım ve satışın teknik bülteni · 23:55 gün sonu (kapanışlar ve kasanın 24 saatlik
değişimi, açıklar dahil) · uyarılar · ayar kararları.

Komutlar (menüde ve `/yardim`'da): `/durum` `/gunluk` `/spot` `/kaldirac` `/kasa` `/trader ad` `/cuzdan`
`/cek spot 0,5` `/cek spot fazla` `/kurallar` `/bekci` `/ayar yol değer` `/dur [taraf]` `/devam [taraf]` `/yardim`

## Kaldıraç trend modu
- Evren: Hyperliquid'de son 30 günün hacmine göre ilk 20 coin (`kaldirac.trend_evren`), 30 günde bir yenilenir.
- Yön: fiyat 6·8·10·12·16·20·24·32·40 gün öncesine göre çoğunlukta yukarıdaysa long, aşağıdaysa short (`kaldirac.trend_gunler`).
- Okuma: UTC 00:00 / 12:00; BTC 2 saatte %4 oynarsa erken okuma (`trend_sok_pct`, `trend_sok_saat`).
- Boy: toplam büyüklük kasa × `trend_kat` (3), oynaklığa göre dağılım, `trend_kaldirac` (5) izole.
- Koruma: her bacağa borsada yedek stop (likidasyon yolunun %80'i). Stop konamaz ve fiyat tetiği geçerse bot pozisyonu kendisi kapatır.

## Para
- Ana cüzdan Finans sayfasından girilir. Çekim: serbest nakit hemen, kalanı işlemler kapandıkça; açık işlemler zorla kapatılmaz.
- Spot kasası SOL birimindedir. SOL koruması açıksa (`spot.koruma_aktif`), SOL'ün trendi aşağıyken boşta duran SOL USDC'ye
  çevrilir (işlemler için `koruma_birak_sol` kalır); kasa = SOL + USDC'nin SOL karşılığı.
- Sıfırlama: motor kapalıyken `araclar\sifirla_v3.py --uygula` (silmez, arşivler; `--taraf spot|kaldirac` tek masa).

## Gerçeğe geçiş (her masa ayrı; üst çubukta "Gerçeğe geç")
1. Spot: Finans'taki spot adresine SOL yatırın (işlem ve gaz için). Kaldıraç: Finans'taki EVM adresinin Hyperliquid perps hesabına USDC gönderin.
2. "Deneme alım-satımı": spot 0,01 SOL al-sat; kaldıraç ~11 $ BTC aç-kapat (gerçek para; onay metni: ONAYLIYORUM).
3. Kontroller yeşilse "Gerçeğe geç". Geri dönüş: "Simülasyona dön" (açık gerçek işlemler kurallarla kapanmaya devam eder).

## Geliştirme (motor durmaz)
- Ayarlar: `settings.json` kaydedince 2 sn içinde uygulanır. Yeni ayar anahtarı önce `etre2/ayar.py` DEFAULTS'a eklenmeli.
- Kod: `etre2\` altında bir dosya değişince gözetmen ayrı süreçte içe aktarma testi yapar; geçerse motoru yeniden başlatır
  (en az 10 dk arayla), geçmezse eski motor çalışmaya devam eder (`veri\kayit\gozetmen.log`). Toplu düzenlemede önce
  `veri\yeniden_baslat_ertele.txt` oluşturun, bitince silin.
- Testler: `.venv\Scripts\python.exe -X utf8 tests\hepsi.py` (ağ yok, ~1 dk).
- Günlük denetim: `araclar\aksam_kontrol.py`, `araclar\tam_kontrol.py`, `araclar\kor_nokta.py`.
- Bakım: `veri\motor_durdur.txt` varsa motor başlamaz.

## Klasörler
`etre2\` kod · `etre2\web\` panel · `veri\etre2.db` canlı veritabanı · `veri\arsiv.db` arşiv · `veri\cuzdan\` şifreli
anahtarlar (DPAPI) · `veri\kayit\` kayıtlar · `veri\yedek\` günlük veritabanı yedekleri (son 3) · `araclar\` kontrol, ölçüm
ve bakım araçları (`araclar\arsiv\` yalnız geçmiş).

## Donanım notu
Bot sürekli açık bir Windows makinesinde çalışmalıdır. Aynı makinede ağır işler (video render vb.) belleği doldurursa olay
döngüsü ve ağ bağlantıları gecikir; `/api/saglik` içindeki `kalite.ram_bos_mb` bunu gösterir. En sağlam çözüm botu ayrı bir
makineye almaktır: klasörü kopyala, `kur.py`, `settings.json` ve `veri/` taşı, eski makinede `veri/motor_durdur.txt` ile durdur.
