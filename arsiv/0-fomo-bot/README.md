> Kurulum için önce **KURULUM.txt** dosyasını oku.

# fomo kopya-trade SİMÜLASYON botu

Takip ettiğiniz fomo trader'larının alım/satımlarını (Solana, BNB Chain, Robinhood Chain, Base, Ethereum, Monad) izler ve **kağıt üzerinde** kopyalar. Hiçbir cüzdana, private key'e veya gerçek işleme dokunmaz. Amaç: "bu trader'ı gerçekten kopyalasaydım, gecikme ve kayma sonrası kâr eder miydim?" sorusunu para riske etmeden cevaplamak.

## Kullanım (Windows) - program

1. Python gerekir. Kurulu değilse `baslat.bat` sizden onay alıp Windows'un paket yöneticisiyle (winget) kurar; olmazsa https://www.python.org/downloads/ adresinden kurun ve kurulumda **"Add python.exe to PATH"** kutusunu işaretleyin.
2. https://fomoapi.io adresinden ücretsiz API anahtarı alın (resmi fomo ürünü değildir).
3. **`baslat.bat`** dosyasına çift tıklayın. İlk seferde gerekli paketleri kendi kurar (1-2 dk), sonra program penceresi açılır.
4. Pencerede API anahtarını ve takip edeceğiniz trader'ların fomo handle'larını yazıp **Başlat**'a basın. Bilgiler kaydedilir; bir dahaki sefere sadece Başlat'a basarsınız.
5. **Sonuçlar** sekmesi 2 saniyede bir güncellenir. Program açık ve bilgisayar internete bağlı olduğu sürece simülasyon çalışır (bilgisayar uyursa durur).

**Sıfırla** tüm simülasyon geçmişini siler.

Pencerenin üstünde her an güncel **bakiye, kâr/zarar, nakit ve açık pozisyon değeri** görünür. **Sonuçlar** sekmesi trader ve zincir bazında kazanma oranı/kâr faktörü tablolarına, çıkış ve atlanma nedenlerine ayrılmıştır (yeşil = kâr, kırmızı = zarar; sütun başlığına tıklayarak sıralayabilirsiniz). **Pozisyonlar** sekmesinde her açık işlemin güncel getirisi ve ne kadar süredir açık olduğu görünür. Sağ üstteki "Koyu tema" kutusuyla açık/koyu görünüm arasında geçiş yapabilirsiniz.

İsterseniz tek dosyalık `.exe` de üretebilirsiniz: önce `baslat.bat`'ı bir kez çalıştırın, sonra `exe_olustur.bat` (sonuç: `dist\FomoSim.exe`). İmzasız exe'yi Windows/antivirüs uyarabilir; `baslat.bat` her zaman çalışır.

Komut satırı alternatifi: `python main.py demo | run | report` (ayarlar `config.yaml` + `.env` üzerinden, bkz. `config.example.yaml`).

İsterseniz **Ayarlar** sayfasındaki "Bildirimler (Telegram)" bölümünden her giriş/çıkış işlemini (kâr/zarar dahil) kendi Telegram sohbetinize bildirim olarak gönderebilirsiniz: @BotFather'dan bir bot/token alın, chat id'nizi öğrenin (bölümdeki açıklamada anlatılıyor) ve "Test et" ile doğrulayın. Bu, sadece bilgilendirme amaçlıdır ve hiçbir gerçek işlem yapmaz; Telegram'a ulaşılamasa bile simülasyon etkilenmez. Ayrıca varsayılan olarak 2 saatte bir Telegram'a **durum raporu** gider (aralık Ayarlar'daki açılır listeden seçilir: 30 dk–24 saat ya da Kapalı; elle "90 dk" gibi değer de yazılabilir; bot çalışırken değiştirilirse yeniden başlatmadan hemen uygulanır): toplam bakiye, nakit, açık pozisyonların kâr/zararı ve son raporlardan beri açılan/kapanan işlemler ve **trader karnesi** (her trader için kapanan işlem sayısı, kazanma oranı, gerçekleşen ve açık kâr/zarar; 10 işlemden azsa "az veri" notu). "Şimdi rapor gönder" düğmesiyle istediğin an da gönderebilirsin. **Telegram komutları:** bot çalışırken ayarlı sohbete/gruba `/durum` (anlık rapor), `/pozisyonlar` (açık pozisyonların tam listesi), `/analiz` ("ne olurdu": farklı stop-loss seviyelerinde sonuç tahmini) ve `/yardim` yazılabilir; sadece ayarlı chat id'den gelen komutlara cevap verilir. Not: bot çalışırken Telegram mesajlarını o okuduğu için "Chat id bul" düğmesi bot durdurulmuşken kullanılmalı. **Günlük yedek:** veritabanı ve cüzdan listesi her gün `data/backups/` altına kopyalanır (son 7 gün). **Stop olan tokene 24 saat girilmez** (Ayarlar'dan değiştirilebilir). **Eğlence mesajları:** aynı bölümde iki kutu var; kârlı ve zararlı çıkışlar için her satıra bir mesaj yazılır, her çıkışta duruma göre rastgele biri bildirime eklenir. Metinlerde {trader} {token} {kar} {yuzde} {zincir} {sure} yer tutucuları kullanılabilir; "Deneme gönder" örnek değerlerle Telegram'a birer örnek yollar.

**Zincirden izleme (varsayılan açık):** fomoapi.io akışı FOMO uygulamasının yayınladığı akıştır; FOMO bir işlemi zincirde gerçekleştikten ~15 sn sonra yayınlar, ücretsiz planda 7 günden sonra akışa 15 sn daha gecikme eklenir. Bu yüzden bot, takip ettiğin trader'ların cüzdan adreslerini fomoapi.io'dan bir kez öğrenip (trader başına 2.500 kredi, `data/wallets.json`'a kaydedilir, Sıfırla silmez) işlemlerini doğrudan zincirden izler: Solana'da WebSocket aboneliğiyle, Robinhood/BNB/Base/Ethereum'da birkaç saniyede bir yeni blokları sorgulayarak. Böylece işlemler birkaç saniyede yakalanır ve FOMO akışına hiç düşmeyen işlemler de görülür. fomoapi.io akışı yedek olarak çalışmaya devam eder; aynı işlem iki kaynaktan gelirse sadece önce gelen işlenir (Kayıt sayfasında "zincir bu işlemi akıştan X sn ÖNCE yakalamıştı" yazar). Ücretsiz genel Solana sunucusu yoğunlukta yavaşlayabilir; Ayarlar'daki "Solana RPC" kutusuna helius.dev'den alınan ücretsiz bir adres yazılabilir. Robinhood için Ayarlar'daki "Robinhood RPC" kutusuna Alchemy'nin ücretsiz adresi (`https://robinhood-mainnet.g.alchemy.com/v2/...`) yazılırsa Robinhood işlemleri sorgulama yerine anlık abonelikle (WebSocket) izlenir: bekleme ve "fazla istek" hatası olmaz; bağlantı koparsa aradaki bloklar otomatik taranır, sunucu aboneliği desteklemezse bot kendiliğinden sorgulama moduna döner.

Not: API anahtarı ve (etkinleştirilirse) Telegram bot token'ı `settings.json` dosyasında düz metin olarak saklanır; bu klasörü başkalarıyla paylaşmayın.

## Simülasyonu gerçekçi yapan şeyler

- **Solana'da fiyatlar tahmin değil, gerçek Jupiter quote'ları**: pozisyon tutarınız için o an alsanız/satsanız ne alacağınız (likidite ve fiyat etkisi dahil).
- **Diğer zincirlerde (BNB, Robinhood, Base, Ethereum, Monad) fiyatlar TAHMİNİDİR**: DexScreener'daki en likit havuzun fiyatı ve likiditesinden x*y=k modeliyle kayma hesaplanır. Bu, Solana'daki kadar kesin değildir; ayrıca EVM'de honeypot'u (satılamayan token) tespit edemez, bunun yerine minimum havuz likiditesi (`min_liquidity_usd`, varsayılan 15.000$) şartı koyar. Sonuçlar ekranında zincir bazlı ayrı gösterilir.
- **Gecikme**: alert'ten sonra `extra_latency_sec` kadar beklenir, fill ondan sonraki fiyattan hesaplanır. Alert anındaki referans fiyata göre **kayma** raporlanır.
- **Ücretler**: her alım/satımda `network_fee_usd` düşülür.
- **Honeypot/ince likidite koruması**: alımdan önce satış rotası ve al-sat maliyeti kontrol edilir; satılamayan token 24 saat sonra 0'a yazılır.
- **Risk kuralları**: günlük zarar limiti, azami pozisyon sayısı, stop-loss, take-profit, azami tutma süresi, tekrar giriş bekleme süresi.
- **Ana parayı çıkarma (x2 kuralı)**: pozisyonun değeri maliyetin `take_initial_multiple` katına (varsayılan 2) ulaşınca ana para kadarı satılır, kalan "bedava" kısım tutulur. Kalan kısma stop-loss, take-profit ve azami süre uygulanmaz; trader satınca (ayardan kapatılabilir) ya da **Pozisyonlar** sekmesinden elle kapatınca satılır. Özelliği kapatmak için 0 yazın; o zaman klasik take-profit geçerli olur.
- **Kademeli kâr alma ve zirveden düşüş koruması (ana para çıkarıldıktan sonra)**: fiyat girişin 5, 10 ve 20 katına ulaştığında kalanın %25'i satılıp kasaya alınır (Ayarlar'da "Kademeli satış", ör. `5:25, 10:25, 20:25`; boş = kapalı). Ayrıca kalan kısmın fiyatı görülen zirveden %50 düşerse kalanın tamamı satılır ("Zirveden düşünce sat", 0 = kapalı). Her kademe ve düşüş satışı Telegram'a bildirilir. Trader satarsa yine onunla birlikte çıkılır.
- **Bir tokende tek pozisyon (varsayılan açık)**: bir tokende pozisyonumuz açıkken başka bir trader (ya da aynı trader ekleme alımıyla) aynı tokeni alsa bile yeni pozisyon açılmaz; pozisyon, onu açtıran trader satınca kapanır. Kapandıktan sonra yeniden giriş bekleme süresi geçince tekrar girilebilir. Ayarlar'daki kutu kapatılırsa eski davranış geçerli olur: her alım (ekleme dahil) ayrı pozisyon açar ve trader satınca o tokendeki tüm pozisyonları kapanır.
- **Trader çıkarsa** sizin pozisyonunuz da kapanır; giriş tamamlanmadan trader çıktıysa girilmez.
- Aynı event tekrar gelirse (yeniden bağlanma) ikinci kez işlenmez.

## Sonuçları yorumlarken

- En az **30 kapanmış işlem** ve birkaç hafta bekleyin; birkaç işlemlik sonuç şans olabilir.
- `extra_latency_sec` değerini gerçek hayattakinden iyimser ayarlamayın. Gerçek botta tespit + imza + gönderim genelde 2-10 saniye sürer.
- Simülasyon karlı çıksa bile gerçek işlemde ek kayma, başarısız tx ve MEV etkisi olur; gerçek paraya geçilecekse çok küçük tutarla ve ayrı bir cüzdanla başlanmalıdır. Bu bot gerçek işlem göndermez ve yatırım tavsiyesi değildir.

## Bilinen sınırlar

- Robinhood Chain'de memecoin havuzları çok ince olabilir ve launchpad'ler aniden kapanabilir; likidite filtresini düşürmeyin.
- DexScreener ücretsiz API'si dakikada 60 istek verir; çok sayıda açık pozisyon fiyat güncellemesini yavaşlatabilir.
- fomoapi.io'nun `/ws/alerts` akışı varsayılan olarak **herkesin** işlemlerini içeren genel bir akıştır; bot bu akışı alıp takip listesini ve zincir seçimini kendisi filtreler (servisin `subscribe` mesajı önceki filtreyi değiştirdiği için birden çok trader için kullanılamaz). Bağlanınca gelen eski alarm tekrarları (`max_alert_age_sec`, varsayılan 120 sn'den eski) işlenmez. **Kayıt (log)** sekmesi dakikada bir akışta kaç alarm/trader görüldüğünü yazar; takip ettiğiniz handle akışta hiç görünmüyorsa benzer isimleri de gösterir.
- WebSocket koparsa o sırada gelen alert'ler kaybolur (geri doldurma yok). Yeniden bağlanınca devam eder.
- Trader kısmi satış yaparsa: satış zincirden yakalandıysa bot trader'ın işlemden sonra elinde kalan bakiyeyi okur ve **aynı oranda** satar (ör. trader %40 sattıysa biz de %40 satarız, kalan tutulur; %90 ve üzeri tam çıkış sayılır). Satış sadece FOMO akışından geldiyse oran bilinmez ve eskisi gibi tamamı satılır. Ayarlar'daki kutudan kapatılabilir. Kısmi satıştan gelen para stop-loss/2x hesabında toplam değere dahil edilir.
- fomoapi.io ve Jupiter `lite-api` uç noktaları/alan adları dokümantasyona göre yazıldı ve **canlı test edilmedi**. İlk çalıştırmada log'ları izleyin; alan adı farkı olursa `bot/sources.py` (abonelik mesajı) ve `bot/pricing.py` (quote URL'si, `config.yaml > pricing`) küçük ayar ister.
- fomoapi.io ücretsiz planda gerçek zamanlı akış kısıtlı olabilir; alert gelmiyorsa plan sınırını kontrol edin.
- **`/ws/alerts` akışı her gerçek işlemi garanti etmez.** Testlerde bir trader'ın gerçek bir alım-satımı akışa hiç düşmedi. Bunu yakalamak için bot, takip ettiğiniz her trader'ın işlem geçmişini fomoapi.io'nun REST uç noktasından (`/v2/users/{handle}/swaps`) **6 saatte bir** kontrol eder ve akışta hiç görünmemiş bir işlem bulursa **Kayıt** sekmesine `KAÇIRILDI: ...` satırı yazar. Bu sadece bilgilendirmedir; kaçırılan işlem için pozisyon açılmaz (fiyat çoktan değişmiştir). Bu kontrol kredi harcar (çağrı başına 250 kredi); 4 trader ile ayda yaklaşık 120.000 kredi (aylık 250.000 kotanın yarısı) kullanır. Bot kapatılıp açılsa bile son kontrol zamanı veritabanında saklanır, sık yeniden başlatma krediyi fazladan tüketmez.
