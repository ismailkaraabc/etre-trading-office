<h1 align="center">
  <img src="docs/img/simge.png" alt="" width="56"><br>
  etre
</h1>

<p align="center">
  <b>Gerçek parayla çalışan, her kararını ölçen ve sonucunu olduğu gibi yayımlayan açık kaynak işlem botu.</b><br>
  Hyperliquid perps (trend) · Solana meme token (seçimli kopya) · Windows uygulaması · Telegram bülteni
</p>

<p align="center">
  <a href="https://ismailkaraabc.github.io/etre-trading-office/">Tanıtım sayfası</a> ·
  <a href="#sonuçlar">Sonuçlar</a> ·
  <a href="#nasıl-çalışır">Nasıl çalışır</a> ·
  <a href="#kurulum">Kurulum</a> ·
  <a href="docs/GELISIM_GUNLUGU.md">Günlük</a> ·
  <a href="#english">English</a> ·
  <a href="https://x.com/yavruetre_tr">𝕏 @yavruetre_tr</a>
</p>

<p align="center">
  <img src="docs/img/panel_v5.jpg" alt="ETRE paneli, 12 Aralık 2026: toplam varlık, spot ve kaldıraç kasaları, trend okumaları, açık işlemler" width="100%">
</p>

> [!WARNING]
> **Finansal tavsiye değildir.** Bu bir deney ve öğrenme projesidir. Varsayılan mod **simülasyondur**. Gerçek paraya
> geçersen her kayıp senin sorumluluğundadır; meme token ve kaldıraçlı işlemler paranın tamamını kaybettirebilir.
> **Bugüne dek kârlı olduğu kanıtlanmış bir kural yok; gerçek hesap şu an zararda.** Rakamlar ve görseller düzenlenmemiştir.

## Şu an

| | |
|---|---|
| **Durum** | 15 Kasım 2026'dan beri iki masa da **gerçek parayla** çalışıyor (küçük tutar). |
| **Son güncelleme** | 12 Aralık 2026 · kaldıraç masası 6 Aralık'tan beri **trend modunda** (kopya girişleri kapalı). |
| **Testler** | 124 dosya · 2531 test · ağ gerektirmez (`tests/hepsi.py`). |
| **Lisans** | GPL-3.0 |

## Sonuçlar

Gerçek para, 15 Kasım – 12 Aralık 2026 (12 Aralık 21:45 itibarıyla):

| | Yatırılan | Bugün | Kapanan işlem | İşlem sonucu |
|---|---:|---:|---:|---:|
| **Spot** (Solana, birim SOL) | 3,1656 SOL (226 $) | 3,1237 SOL (179 $) | 129 (52 kârlı) | −0,151 SOL (−13,7 $) |
| **Kaldıraç** (Hyperliquid, USDC) | 246,79 $ | 211,04 $ | 373 (204 kârlı) | −52,57 $ (açık 20 pozisyon +16,81 $) |
| **Toplam** | 472,89 $ | 390,39 $ | 502 | **−82,50 $ (−%17,5)** |

Zararın ne kadarının nereden geldiği:

- **SOL'ün fiyatı:** 71,43 $ → 57,41 $. Spot kasası SOL tuttuğu için bu tek başına −34,7 $. SOL cinsinden spot yalnız −%1,3.
- **Kaldıraç, kopya dönemi** (15 Kas – 6 Ara, 345 kapanış): −17,4 $.
- **Kaldıraç, trend dönemi** (6 Ara'dan beri): 229,24 $ → 211,04 $, yani −18,2 $ (−%7,9). 28 kapanış −35,2 $, açık 20 pozisyon +16,8 $.
- **Spotta artıda kalan tek strateji** "kaçan" cebi: 35 kapanış, +0,33 SOL. Geri kalan spot cepleri kapatıldı.

Ölçümlerden çıkan dersler:

- **Kopyanın kenarı bizim fiyatımızda yok.** Trader'ın spot kazancı, biz saniyeler sonra aynı tokeni aldığımızda kayboluyor.
  12.053 ileri dönük Hyperliquid pozisyonu, BTC hareketi çıkarılıp maliyet eklenince −%0,02 ± 0,05. Kaldıraç bu yüzden kopyadan trende geçti.
- **Trend kuralı, geçmişte seçilmemiş coinlerde de sınanır.** 2021–2026 Hyperliquid günlük kapanışlarında canlı kural
  (9 pencerenin çoğunluk oyu, ×3 brüt) +%145, Sharpe 0,92; seçilmemiş 20 coinde aynı kural çöküyor. Coin listesi
  bu yüzden elle değil, son 30 günün hacmine göre kendiliğinden seçiliyor.
- **Stopsuz trend çok sert düşebilir.** Aynı sınamada en büyük düşüş −%94. Canlıda her pozisyonun borsada bir yedek stopu var;
  borsa stopu reddederse ve fiyat tetiği geçerse bot pozisyonu kendisi kapatır.
- **Literatürdeki iki fikir bizim kuralı geçemedi:** hızlı pencereler dönünce çıkmak (+%67) ve kısa + uzun pencere karışımı (+%104).
  Kural değişmedi.
- **Geriye dönük veri yanıltır.** Trader'lar izlemeye alınmadan *önceki* pozisyonlarında +%0,34, alındıktan *sonra* −%0,02.
- **Sonucu birkaç işlem taşır.** Her ölçüme en iyi 3 token ya da coin çıkarılarak yeniden bakılır; onlarsız eksiye dönen sonuç kanıt sayılmaz.

## Nasıl çalışır?

İki masa vardır; her birinin kendi kasası, kuralı ve ölçümü bulunur.

### Kaldıraç · Hyperliquid trend (6 Aralık'tan beri)

| | |
|---|---|
| **Evren** | Hyperliquid'de son 30 günün hacmine göre ilk 20 coin; 30 günde bir kendiliğinden yenilenir. |
| **Yön** | Fiyat 6, 8, 10, 12, 16, 20, 24, 32 ve 40 gün öncesine göre yukarıdaysa long oyu, aşağıdaysa short oyu. Çoğunluk kazanır. |
| **Okuma** | 12 saatte bir (UTC 00:00 / 12:00). BTC 2 saatte %4 oynarsa erken okuma. Coinlerin %80'inden azı okunabildiyse dönem yazılmaz, birkaç dakika sonra yeniden denenir. |
| **Boy** | Toplam büyüklük kasa × 3, coinler arasında oynaklığa göre dağıtılır; 5x izole (coinin tavanı düşükse 4x). |
| **Çıkış** | Yön dönünce pozisyon çevrilir, listeden çıkan coin kapanır. Borsada yedek stop: likidasyon yolunun %80'i. |

Kopya sinyalleri gerçek emir vermeden gölgede izlenmeye devam eder; trendin sonucu her gün bu gölgeyle ve altı farklı
trend varyantıyla yan yana ölçülür.

### Spot · Solana meme token (Jupiter)

| Cep | Durum | Giriş | Boy |
|---|---|---|---|
| **Kaçan** | açık | Puanı ≥ 70 olan trader'ın, taze havuzda fiyat bandı yüzünden çekirdeğin reddettiği alımı (fark ≤ %60) | kasanın %5,4'ü · zarar bütçesi |
| **Düşük likidite** | açık | Likidite eşiğinin altında kaldığı için elenen alım, trader puanı ≥ 60 | %5,4 · zarar bütçesi |
| **Çekirdek** (büyük alım) | kapalı | Trader'ın ≥ 3.000 $'lık ilk alımı · likidite 30 bin–1 M $ · puan ≥ 45 | dönem göstergesi açılınca |

Çıkış: stop −%40 · ana para 1,5x · kademe 3·6·12x · zirveden −%30 · ayna satış · 48 sa.
**SOL koruması:** SOL'ün trendi aşağıyken boşta duran SOL USDC'ye çevrilir (işlemler için 0,8 SOL kalır), yukarı dönünce geri alınır.

### Ortak parçalar

- **Sim = gerçek.** İkisi aynı kuralla çalışır: gerçek Jupiter teklifleri, ölçülmüş kayma, ücret, hesap kirası, fonlama, likidasyon.
- **Gölge (lab).** Her sinyal, ana masadan bağımsız olarak kâğıt üzerinde birkaç çıkış kuralıyla izlenir. Yeni kural fikri
  önce burada ve seçilmemiş coinlerde sınanır.
- **Kanıta bağlı boy** (`etre2/risk.py`). Masanın kendi kapanmış işlemlerine bakar: pilot ×0,5 · zayıf ×0,25 · aday ×0,75 · kanıtlı ×1,0.
- **Bekçiler.** Defter ↔ borsa / cüzdan mutabakatı, takılı emir, stopsuz pozisyon, sessizce hata veren döngü, veri kalitesi:
  hepsi panelde ve önemlisi Telegram'da uyarı olur.
- **Panel** `http://127.0.0.1:8800`: kasa eğrileri, trend okumaları, açık ve kapanan işlemler, her işlemin fiyat yolu ve gerekçesi.
- **Telegram.** Telefon ekranına göre çizilen durum sayfaları, her alım ve satışın teknik bülteni, gün sonu özeti (kasanın
  24 saatlik değişimi, açıklar dahil), komutlar.
- **Canlı geliştirme.** `settings.json` saniyeler içinde uygulanır. Kod değişince gözetmen içe aktarma testi yapar; geçerse
  motoru yeniden başlatır, geçmezse eskisi çalışmaya devam eder.

<p align="center">
  <img src="docs/img/telegram_kaldirac_v5.png" alt="Telegram kaldıraç sayfası: kasa eğrisi, 20 coinin trend okuması, açık işlemler ve stop uzaklıkları" width="40%">
</p>

## Kurulum

**Gereksinimler:** Windows 10/11, Python 3.12+, Microsoft Edge WebView2 (Windows 11'de hazır gelir).

```powershell
git clone https://github.com/ismailkaraabc/etre-trading-office.git
cd etre-trading-office
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy settings.example.json settings.json
.venv\Scripts\python.exe -X utf8 tests\hepsi.py
.venv\Scripts\pythonw.exe EtreV2.pyw
```

Panel `http://127.0.0.1:8800` adresinde açılır. Kısayollar için: `.venv\Scripts\python.exe kur.py kisayol`.

`settings.example.json`, canlı sistemin gizli olmayan kural ayarlarını taşır ve **simülasyon** modunda başlar.
Kullanım: [KULLANIM.md](KULLANIM.md) · yön bulma: [docs/DEVIR_NOTLARI.md](docs/DEVIR_NOTLARI.md) · araç dizini: [araclar/README.md](araclar/README.md).

> Cüzdan anahtarları Windows DPAPI ile şifrelenir; yalnız onları oluşturan Windows kullanıcısı çözebilir. Bot bu yüzden
> şimdilik **yalnız Windows'ta** çalışır. Linux/macOS desteği katkıya açık.

<details>
<summary><b>Anahtarlar</b> (<code>settings.json</code> → <code>anahtar</code>; hepsi isteğe bağlı, boş olan özellik kapalı kalır)</summary>

| Alan | Nereden | Ne için |
|---|---|---|
| `helius_rpc` | [helius.dev](https://helius.dev) (ücretsiz plan) | Solana zincir izleme ve işlem gönderme |
| `rpc2_http`, `rpc2_ws`, `rpc3_http`, `rpc3_ws` | İkinci/üçüncü RPC sağlayıcı (ücretsiz plan yeter) | Aday cüzdan izleme, kota dolunca yedek |
| `jupiter_api_key` | [jup.ag](https://jup.ag) | Spot fiyat teklifi ve takas |
| `fomo_api_key` | [fomoapi.io](https://fomoapi.io) | FOMO trader akışı (isteğe bağlı; zincir izleme onsuz da çalışır) |
| `telegram_token`, `telegram_chat_id` | Telegram [@BotFather](https://t.me/BotFather) | Bülten ve komutlar |

Hyperliquid fiyat ve hesap verisi anahtarsızdır; kaldıraç masası gerçek modda kendi EVM cüzdanını kullanır.
`settings.json`, `veri/` ve `*.dat` dosyaları `.gitignore` içindedir. **Asla commit etme.**
</details>

## Klasörler

```
etre2/              motor: spot/ · kaldirac/ · hl/ (Hyperliquid) · zincir/ (Solana) · kasa · risk · kurallar · lab · bekçi
  kaldirac/trend.py trend modu: evren, okuma, boy, çevirme
  spot/cep.py       spot cepleri ve dönem göstergesi        spot/koruma.py   SOL koruması
  gorsel/           Telegram sayfaları ve bülten görselleri (kodla çizilir)
  web/              panel arayüzü (HTML/JS/CSS, çerçevesiz)
  telegram/         Telegram botu ve metinler
tests/              testler (tests/hepsi.py hepsini çalıştırır)
araclar/            kontrol, ölçüm ve bakım araçları; araclar/arsiv/ = kapanmış testler ve yamalar
arsiv/              önceki kuşaklar: 0-fomo-bot → 1-fomokiller → 2-etre-v1
docs/               tanıtım sayfası, geliştirme günlüğü, devir notları, görseller
```

Sık kullanılanlar: `araclar/aksam_kontrol.py` (günlük para ve sağlık denetimi) · `tam_kontrol.py` (kurallar canlıda ne yaptı) ·
`kor_nokta.py` (öteki araçların bakmadığı yerler) · `trend_golge.py` (trend varyantları ve kopya gölgesi) ·
`yayin_tara.py` (yayın öncesi gizli veri taraması) · `sifirla_v3.py` (arşivleyerek sıfırlar).

## Tarihçe

Her kuşak bir öncekinin hatasından doğdu; eski sürümler [`arsiv/`](arsiv/README.md) içinde duruyor.

| | Ne | Ders |
|---|---|---|
| **0 · fomo-bot** | Tek pencereli kâğıt-kopya simülatörü | "Kopyalasaydım ne olurdu?" sorusunu ölçmeyi öğrendik |
| **1 · FomoKiller** | Gerçek cüzdan, kadro, lab, Telegram | Gecikme ve kayma, sim kârını gerçekte eritiyor |
| **2 · Etre v1** | Ayrı süreç olarak piksel ofis ve ajanlar | Ofis ve motor aynı tasarımda olmalı |
| **3 · ETRE v2** | Sıfırdan yazım: spot + kaldıraç, tek motor | Kanıt kapısı: önce ölç, sonra gerçek para |
| **4 · ETRE v3** (14 Kas) | Sade panel, kanıta bağlı boy; 15 Kas'ta gerçek para | Kâr kanıtı yokken küçük kal ve ölç |
| **5 · Cepler** (28 Kas) | Strateji başına süzgeç, boy, çıkış, bütçe | Spotta trader'ın kenarı bizim fiyatımıza ulaşmıyor |
| **6 · Trend** (6 Ara) | Kaldıraç kopyadan 20 coinlik trend modeline geçti | Kuralı seçilmemiş coinlerde de sına; stopsuz trend sert düşer |

Gün gün notlar: [docs/GELISIM_GUNLUGU.md](docs/GELISIM_GUNLUGU.md) (19 Ekim'den bugüne, yanlışlar dahil).

## Katkı

Hata bildirimi, fikir, kod: hepsi açık. Önce [CONTRIBUTING.md](CONTRIBUTING.md). Para yöneten bir yazılım olduğu için
cüzdana, ağa veya Telegram'a dokunan her değişiklik satır satır incelenir. Güvenlik açığı için: [SECURITY.md](SECURITY.md).

İletişim: [𝕏 @yavruetre_tr](https://x.com/yavruetre_tr)

## Lisans

[GPL-3.0](LICENSE). Kullanabilir, değiştirebilir, dağıtabilirsin; değiştirip dağıttığın sürümün kaynağını aynı lisansla açman gerekir.

---

<a id="english"></a>

## English

**ETRE** is an open-source trading bot that runs with real money, measures every decision and publishes the results as they are.
Two desks: Hyperliquid perps and Solana meme tokens (via Jupiter).

- **Not financial advice. No rule has been proven profitable, and the live account is currently down.** Simulation is the default mode.
- **Live since 15 Nov 2026**, small size. 15 Nov – 12 Dec: $472.89 deposited → $390.39 (−17.5%). About $35 of that is the SOL
  price (spot holds SOL; in SOL terms spot is −1.3%); leverage is −$35.75.
- **Leverage desk switched from copy trading to trend following on 6 Dec.** Copying had no edge at our fill prices
  (12,053 forward HL positions: −0.02% ± 0.05 after removing BTC beta and costs). The trend model trades the top 20 HL coins
  by 30-day volume; direction is a majority vote over 6–40 day lookbacks, read every 12 h (early re-read on a 4% BTC move),
  gross exposure = equity × 3, 5x isolated, volatility-weighted, with an exchange-side backup stop on every leg.
  Backtest 2021–2026: +145%, Sharpe 0.92, but −94% max drawdown without stops, and the rule fails on 20 non-selected coins.
- **Spot desk** copies only two small pockets now ("missed" entries rejected by the price band, and low-liquidity entries
  from high-score traders); the main rule is off. Idle SOL is parked in USDC while SOL's trend is down.
- **Windows only** for now (wallet keys are encrypted with Windows DPAPI). Porting is welcome.
- **Setup:** see [Kurulum](#kurulum). Copy `settings.example.json` to `settings.json`; all API keys are optional.
- **Code language:** identifiers, comments and the UI are Turkish. Issues and PRs in English are welcome.
- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · GPL-3.0 · [𝕏 @yavruetre_tr](https://x.com/yavruetre_tr)
