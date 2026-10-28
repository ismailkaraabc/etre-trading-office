# FomoKiller · Kasa ve Risk Politikası

Bu belge paranın nasıl yönetildiğini, kötü ve iyi senaryolarda ne olacağını ve sistemin sınırlarını anlatır.
Tüm sayılar varsayılandır; panelde **Ayarlar → Temel ayarlar** bölümünden ya da Claude'a söyleyerek değiştirilebilir.
Lisanslı yatırım danışmanlığı değildir; teknik risk yönetimi kurallarıdır.

---

## 1. Temel fikir: kasa bir fon gibi tutulur

- **Kasa değeri (NAV)** = cüzdandaki serbest SOL + açık pozisyonların şu anki satış değeri.
- Para yatırdığında o anki **birim değerinden pay** alırsın; para çektiğinde pay iade edilir.
- **Birim değeri** sadece işlemlerle değişir. Böylece:
  - Para yatırmak kâr, para çekmek zarar **sayılmaz**.
  - "Zirveden düşüş", "bugün", "bu hafta" gibi ölçümler yatırma/çekmeden etkilenmez.
  - **Gerçek kâr** = kasa değeri − net yatırılan (yatırılan − çekilen).
- Kasa **SOL** cinsinden tutulur. SOL'un dolar fiyatı düşerse hiç işlem yapmasan bile dolar değerin düşer;
  bunu panelde dolar karşılığı olarak görürsün. Bu, botun değil piyasanın etkisidir.

## 2. İşlem tutarı nasıl belirlenir

| Kural | Varsayılan | Neden |
|---|---|---|
| İşlem tutarı | Kasanın **%6'sı** | Kasa büyüdükçe tutar büyür, küçüldükçe küçülür (kayıpta otomatik fren) |
| En küçük işlem | 0.05 SOL (~6$) | Altında ağ ücreti + hesap kirası kârı yer |
| En büyük işlem | 0.5 SOL (~60$) | Memecoin havuzları sığdır; büyük tutar fiyatı kendi aleyhine iter |
| Fiyat etkisi tavanı | %3 | Havuz sığsa tutar otomatik küçülür; çok sığsa girilmez |
| Toplam açık risk | **Tavan yok** (%100, 13 Ekim) | Tutar zaten kasaya oranlı; para bitene kadar bulduğunu alır |
| Trader başına / giriş sıklığı | Kopya sisteminde **sınır yok** (13 Ekim) | Ayarlardaki saatte 6 / günde 30 / trader başına 2 yalnız beyin (kopya dışı) girişlerinde geçerli |
| Giriş+çıkış maliyeti | Tutarın **%8'i** (`trade.max_total_cost_pct`) | Al-sat makası/fiyat etkisi + vergi + 1 alım ve 2 satım işlem ücreti (zincirde son 3 günün ortalaması) + tip + geri gelmeyen kira bunu aşarsa girilmez |

**"Tek bir işlem bütün kârı alıp götürürse?"** Bir memecoin "rug" olduğunda (geliştirici kaçar) fiyat saniyeler içinde
sıfırlanır ve **stop-loss çalışamaz**. Bu yüzden asıl koruma stop-loss değil, **işlem tutarıdır**: bir işlemin en kötü
kaybı kasanın %6'sı kadardır (büyük kasada daha da azı; 0.5 SOL tavanı). Kâr, birçok işleme yayıldığı ve
kumbaraya aktarıldığı için tek işlem "her şeyi" götüremez.

## 3. Senaryolar

### 200$ ile başladık, 100$'a düştü
1. **-%10 bir günde** → o gün yeni giriş durur (açık pozisyonlar yönetilmeye devam eder), Telegram'a uyarı.
2. **-%15 zirveden** → işlem tutarı yarıya iner. Küçük kasada asgari tutarda (0.05 SOL) devam eder.
3. **-%20 bir haftada** → hafta sonuna kadar yeni giriş yok.
4. **-%30 zirveden** → **düşüş kilidi**: yeni giriş tamamen durur ve **sen elle açana kadar** kapalı kalır.
   Kilit "kendiliğinden geçsin" diye beklemez; durumu değerlendirmeni ister.
5. 100$'da (~0.83 SOL) işlem tutarı asgari tutarın altına iner → bot zaten giremez ve "kasa çok küçük" uyarısı verir.

**Ne yapmalı?** -%30 kilidi geldiyse: karnelere bak (hangi trader kaybettirdi), stratejinin ölçümüne bak
(FOMO kalabalığı etkisi hâlâ pozitif mi). Sebep bulunmadan kilidi açma, para ekleyerek "kurtarmaya" çalışma.

**Kilidi açınca (/devam ya da panel) ne olur?** Kilit konmuş olan modda zirve, o anki birim değerine çekilir;
düşüş bundan sonra şimdiki seviyeden ölçülür (yoksa düşüş hâlâ %30'un üstünde olduğundan kilit 1 dakikada yeniden
konurdu). Kilit yokken yapılan basit /dur → /devam zirveye dokunmaz: düşüş geçmişi ve %15'te yarıya indirme korunur.
Kilit, para giriş/çıkışları işlendikten sonra kasa döngüsünde (dakikada bir) konur; bekleyen gerçek işlem varken konmaz.

### Para 1.000$ oldu
- İşlem tutarı ~0.5 SOL'a (60$) çıkar ve tavanda kalır.
- Kasa net yatırılanın **2 katına** çıktığında (200$ → 400$) **ana para otomatik olarak kumbaraya** aktarılır.
  Bundan sonra botta sadece kâr döner. İşlem seviyesindeki "2x'te ana parayı çek" kuralının hesap seviyesindeki karşılığı budur.
- Sonra birim değeri her **%25** arttığında artışın **yarısı** kumbaraya aktarılır.

### Para 5.000$ oldu
- İşlem tutarı **0.5 SOL tavanında** kalır, yani kasanın ~%1.2'si. Büyük kasada risk oranı kendiliğinden düşer.
- Bu bilinçli bir tercih: memecoin havuzları büyük tutarları kaldıramaz; tutarı büyütmek getiriyi değil, kaybı büyütür.
- Bu seviyede ev bilgisayarı yerine aylık ~5$'lık bir sunucuya (VPS) geçmek mantıklı bir sigortadır (bkz. 6).

### Para yatırdım
- Bot cüzdanına SOL gönder (Solana ağı). Bot 1 dakika içinde fark eder, "para yatırıldı" diye Telegram'a yazar ve pay verir.
- İşlem tutarı yeni kasa değerine göre büyür. Kâr/zarar ve düşüş hesapları etkilenmez.

### Para çekmek istiyorum
1. Panel → **Canlı defter → Kumbara ve para çekme** → kendi ana cüzdan adresini (telefondaki Phantom vb.) bir kez kaydet.
2. Tutarı yaz → **Kumbaraya para çek** → onay (`CEK`). Para birkaç saniyede kendi cüzdanına geçer.
3. Sadece **serbest SOL** çekilebilir; açık pozisyonlar bozulmaz, ücretler için 0.05 SOL hep kalır.
4. Telegram'dan para çekmek **bilerek yoktur** (gruptaki herkes komut yazabilir).
5. Alternatif: bot cüzdanının anahtarını (Ayarlar → Cüzdan → Yedek) Phantom'a aktarıp oradan da çekebilirsin; bot bunu da
   fark eder ve kayda "para çekildi" olarak işler.

### Acil durum
Panel → **Acil: hepsini sat + kumbaraya aktar** (`ACIL`): yeni giriş durur, tüm gerçek pozisyonlar satılır,
serbest SOL kumbaraya gider. Telegram'da `/dur` sadece yeni girişi durdurur (para hareket ettirmez).

## 4. İşlem sayısı

- **Çok fazla olursa:** saatlik/günlük giriş tavanı, en fazla 8 açık pozisyon, toplam risk tavanı devreye girer.
  Haftalık raporda ücretlerin kasaya oranı yazılır; ücretler kârı yemeye başlarsa bu oran gösterir.
- **Çok az olursa:** bu bir sorun değildir; para cüzdanda güvenle bekler. Bot terfi kriterlerini
  gevşetip "zorla" işlem açmaz. 3 gün hiç canlı işlem olmazsa bilgi mesajı gelir.

## 5. Cüzdan güvenliği — gerçekçi tablo

| Tehdit | Koruma | Sınır |
|---|---|---|
| Biri `wallet.dat` dosyasını kopyalar | Windows DPAPI şifrelemesi: başka bilgisayarda/kullanıcıda açılmaz | — |
| Bilgisayarda kötü amaçlı yazılım | **Yok.** Senin kullanıcınla çalışan bir virüs anahtarı çözebilir | En fazla bot cüzdanındaki para kaybedilir |
| Başka bir web sitesi panele emir gönderir | Panel sadece bu bilgisayardan; para işlemleri sadece panelin kendi sayfasından | — |
| Telegram grubundaki biri | Sadece /dur, /devam, terfi onayı yapabilir; para hareket ettiremez | Grubu özel tut |
| Bilgisayar bozulur/çalınır | Anahtarın yedeği (kâğıtta) ile Phantom'a aktarıp paraya ulaşırsın | **Yedek yoksa para kurtarılamaz** |
| Kumbara adresinin değiştirilmesi | Sadece panelden + onay + Telegram bildirimi; yeni adres 24 saat otomatik aktarımda kullanılmaz | — |

**Kurallar:** bot cüzdanında sadece işlem sermayesi dursun; kâr kumbaraya (anahtarı bu bilgisayarda olmayan cüzdana) gitsin.
Anahtar yedeğini kâğıda yaz, fotoğrafını çekme, kimseyle paylaşma. Bilgisayarında bilmediğin program çalıştırma.

## 6. İşletme riskleri

| Durum | Ne olur |
|---|---|
| Ekran kapanma / bekleme | Bot ekranı açık tutar (Modern Bekleme engellenir). **Dizüstü kapağını kapatma.** |
| Bilgisayar kapanır / internet gider | O sırada gelen alımlar kaçar; açılınca kaçan satışlar kontrol edilir, uzun kesinti Telegram'a bildirilir. Açık pozisyonlar o sürede korumasızdır → toplam risk tavanı bu yüzden %45. |
| Elektrik kesintisi / Windows güncellemesi | "Windows açılınca otomatik başlat" açıksa bot kendiliğinden döner. |
| Gönderilen işlem zaman aşımına uğrar | İşlem defteri sonucu zincirden takip eder; asla iki kez işlenmez (22 testle doğrulandı). |
| Satış takılır (ağ yoğun) | Her denemede öncelik ücreti kademeli artar (en fazla 3 kat). |
| Satılamayan token | 5 başarısız denemeden sonra kasada 0 değerinde sayılır (iyimser görünmesin). |
| Helius/Jupiter çöker | Helius'ta yedek sunucuya geçilir ve uyarı gelir; Jupiter yoksa yeni giriş olmaz, çıkışlar tekrar denenir. |
| Cüzdana spam token gelir | Toz miktarlar yok sayılır; değeri olanlar "sahipsiz token" olarak panelde listelenir, sen karar verirsin. |
| Kod güncellemesi | Yeni kod önce denenir; işlem ortasında kapanmaz, yarım kalan işlem bitmeden yeniden başlamaz. |

## 7. Kayıt ve vergi

- Panelden **İşlemler (CSV)** ve **Kasa hareketleri (CSV)** indirilebilir: tarih, token, SOL tutarları, o anki SOL/USD kuru,
  kâr (SOL ve USD), zincir işlem imzaları.
- Veritabanı her gün `data/backups/` altına yedeklenir (son 7 gün).
- Vergi yükümlülüğün için bu dosyalarla bir mali müşavire danış.

## 8. Ne zaman büyütülür, ne zaman durulur

1. **Simülasyon:** 2-3 hafta. "FOMO kalabalığı etkisi" ≤ 0 ise ve hiçbir trader terfi şartlarını sağlamıyorsa → **gerçek paraya geçme**.
2. **İlk terfi önerisi geldiğinde:** cüzdan oluştur, 200$ yatır, deneme işlemini yap, CANLI moda geç.
3. **İlk 30-50 gerçek işlem:** gerçek sonuçları simülasyonla karşılaştır. Gerçek, simülasyondan belirgin kötüyse sebebini bul.
4. **Para ekleme kuralı:** sadece en az 4 hafta pozitif ve gerçek ≈ simülasyon ise, küçük adımlarla.
5. **Bırakma kuralı:** düşüş kilidi iki kez gelirse ya da net yatırılanın yarısı kaybedilirse dur ve baştan değerlendir.

## 9. Sistemin söz veremeyeceği şeyler

- Para kazandıracağına. Sistem kaybı **sınırlar** ve ne zaman durulması gerektiğini **ölçer**; kazancı garanti etmez.
- Bilgisayar kapalıyken pozisyonları korumayı.
- Kötü amaçlı yazılımın bulunduğu bir bilgisayarda bot cüzdanını korumayı.
- Bir rug'da stop-loss'un çalışmasını.
