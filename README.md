<p align="center">
  <img src="docs/img/panel_v3.jpg" alt="ETRE paneli: toplam varlık, işlem sonucu, spot kasası (USDC)" width="100%">
</p>

<h1 align="center">ETRE · kopya işlem botu (v3)</h1>

<p align="center">
  <b>Trader'ları izleyen, küçük tutarla kopyalayan ve her kararı ölçen açık kaynak bot.</b><br>
  Solana meme token (spot, USDC kasalı) + Hyperliquid perps (kaldıraç) · Windows masaüstü uygulaması · Telegram bülteni
</p>

<p align="center">
  <a href="https://x.com/yavruetre_tr">𝕏 @yavruetre_tr</a> ·
  <a href="#v3te-ne-değişti">v3'te ne değişti</a> ·
  <a href="#kurulum">Kurulum</a> ·
  <a href="CONTRIBUTING.md">Katkı</a> ·
  <a href="SECURITY.md">Güvenlik</a> ·
  <a href="arsiv/README.md">Tarihçe</a> ·
  <a href="#english">English</a>
</p>

> [!WARNING]
> **Finansal tavsiye değildir.** Bu bir deney ve öğrenme projesidir. Varsayılan mod **simülasyondur**. Gerçek paraya
> geçersen her türlü kayıp senin sorumluluğundadır. Meme token ve kaldıraçlı işlemler paranın tamamını kaybettirebilir.
> **Şu ana kadar hiçbir kopya kuralının kâr ettiği kanıtlanmadı** (aşağıdaki "Ölçümler ne diyor?" bölümü). Ekran
> görüntüleri gerçek, düzenlenmemiş simülasyon sonuçlarıdır.

---

## Ne yapar?

ETRE, zincirdeki trader'ları izler, belirli koşullarda küçük tutarla kopyalar ve sonucu ölçer. İki ayrı masa vardır;
her birinin kendi kasası, kuralı ve ölçümü bulunur.

| | |
|---|---|
| **Spot** | Solana meme token'ları, Jupiter üzerinden. İzlenen trader'ın ≥3000 $'lık ilk alımı, likidite ≥30 bin $, trader puanı ≥45, token 12 saat öncesinden yukarıda, fiyat bandı içinde. Kasa **USDC** tutulur. |
| **Kaldıraç** | Hyperliquid perps. Son 14 günde kopya getirisi artıda olan trader'ların altcoin açılışları, 2x, en çok 10 pozisyon, fiyat %10 aleyhe stop, trader kapatınca çıkış. Hızlı görme: herkese açık işlem akışı (~1 sn). |
| **Kanıta bağlı boy** | İşlem boyu masanın kendi kapanmış işlemlerine bağlıdır: kanıt yokken yarım boy ("pilot"), anlamlı zararda çeyrek, kanıt oluştukça tam boy. Bot kendini durdurmaz, yalnız boyu ayarlar (`etre2/risk.py`). |
| **Lab (gölge test)** | Her sinyal, ana masadan bağımsız olarak kâğıt üzerinde birkaç çıkış kuralıyla aynı anda izlenir. 150 binden fazla spot, 16 binden fazla kaldıraç gölgesi. |
| **Gerçekçi simülasyon** | Gerçek Jupiter teklifleri, ölçülmüş kayma ve ücretler, hesap kirası, fonlama ve likidasyon. Sim ve gerçek aynı kuralla çalışır. |
| **Çıkış kuralları** | Stop, ana parayı çekme (1,5x), kâr merdiveni, zirveden düşüş, süreli stop/kâr, trader satınca aynı oranda satış (ayna). |
| **Panel** | `http://127.0.0.1:8800`: her işlem üç sayıyla okunur (yatırılan · geri alınan · içeride), kasa eğrisi, işlem ayrıntısı, bekçi karnesi. |
| **Telegram** | 5 dakikada bir durum kartı, her alım ve satışın teknik ayrıntısı, gün sonu özeti, `/durum` `/kasa` `/bekci` `/dur` gibi komutlar. |
| **Canlı geliştirme** | `settings.json` 2 saniyede uygulanır. Kod değişince gözetmen önce içe aktarma testi yapar; geçerse motoru yeniden başlatır, geçmezse eskisi çalışmaya devam eder. |
| **Testler** | 55 dosya, 1190 test, ağ gerektirmez: `tests/hepsi.py`. |

<p align="center"><img src="docs/img/telegram_kart_v3.png" alt="Telegram durum kartı: spot ve kaldıraç kasaları, açık ve kapanan işlemler" width="46%"></p>

## v3'te ne değişti

14 Kasım 2026'da sistem sıfırlandı ve elden geçirildi (ayrıntı: [geliştirme günlüğü](docs/GELISIM_GUNLUGU.md), son bölümler).

- **Spot kasası SOL'den USDC'ye geçti.** 19 Ekim–13 Kasım arasında spot kasa SOL cinsinden %9,5 arttı; aynı dönemde SOL
  104 $'dan 80 $'a düştüğü için dolar karşılığı %16 eridi. Nakdin çoğu boşta durduğundan hesap birimi artık dolar.
  Ağ ücreti ve hesap kirası SOL olarak ödenir, deftere o anki kurla yazılır. Gerçek yürütme yolu da USDC'ye taşındı
  (zincirde henüz denenmedi; gerçeğe geçiş 1 USDC'lik deneme alım-satımı ister).
- **Kanıta bağlı boyutlama** eklendi: pilot ×0,5 · zayıf ×0,25 · aday ×0,75 · kanıtlı ×1,0; kasa dönem zirvesinden %10
  gerideyse ayrıca ×0,5.
- **Hata düzeltmeleri:** kaldıraç kapanışı pozisyon başına kilitlendi (aynı pozisyon eşzamanlı iki kez kapatılabiliyordu);
  ana masa artık ölçüm katmanını beklemeden karar verir; panel ve kart tutarları hesap birimine göre gösterir.
- **Ofis kaldırıldı.** İzometrik piksel ofis, ajanlar ve konsey 10 Kasım'da projeden çıkarıldı; yerini sade bir bilanço
  paneli aldı. Eski ofis kodu ve görselleri `araclar/arsiv/` ile `docs/img/` altında tarih olarak duruyor.
- **Temizlik:** kapanmış ön kayıtlı testler ve tek seferlik betikler `araclar/arsiv/` altına taşındı.

## Ölçümler ne diyor?

Bu proje sonuçlarını olduğu gibi yayımlar. 14 Kasım itibarıyla:

| Ölçüm | Sonuç |
|---|---|
| Spot ana masa, 5–13 Kasım (56 kapanış) | +0,17 SOL; en iyi 3 işlem hariç −0,31 SOL |
| Kaldıraç ana masa, 5–13 Kasım (115 kopya kapanışı) | −4,13 $ |
| Spot gerçek teklifli gölgeler (14.267) | ortalama −%7,3; ≥3000 $ alımlarda yaklaşık −%1 |
| Hyperliquid ileri dönük pozisyonlar (12.053; BTC hareketi çıkarılmış, maliyet dahil) | −%0,02 ± 0,05 |
| Trader puanı < 45 olan spot girişleri (90) | ortalama −%6,3 (bu yüzden eleniyor) |

Çıkarılan dersler:

- Toplu kopyanın ham getirisi sıfır ya da eksi; kazanç ancak seçimden gelebilir ve seçimin kârı henüz kanıtlanmadı.
- Geriye dönük veri yanıltır: trader'lar izlemeye alınmadan **önceki** pozisyonlarında +%0,34 görünürken, alındıktan
  **sonraki** pozisyonlarında −%0,02 (hayatta kalma yanlılığı).
- Hyperliquid dolum arşivinde `#` ile başlayan sözleşmeler 0–1 fiyatlı tahmin piyasalarıdır; analizden çıkarılmazsa sahte
  +%1–18 "kazanç" üretir.

Bu yüzden v3 yeni bir kâr kuralı eklemedi; sermayeyi korumaya ve kanıt biriktirmeye göre düzenlendi.

## Kurulum

**Gereksinimler:** Windows 10/11, Python 3.12+, Microsoft Edge WebView2 (Windows 11'de hazır gelir).

> Cüzdan anahtarları Windows DPAPI ile şifrelenir: yalnız onları oluşturan Windows kullanıcısı çözebilir. Bu yüzden
> bot şimdilik **yalnız Windows'ta** çalışır. Linux/macOS desteği katkıya açık bir iştir.

```powershell
git clone https://github.com/ismailkaraabc/etre-trading-office.git
cd etre-trading-office
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy settings.example.json settings.json
.venv\Scripts\python.exe -X utf8 tests\hepsi.py
.venv\Scripts\pythonw.exe EtreV2.pyw
```

Panel `http://127.0.0.1:8800` adresinde açılır. Masaüstü, Başlat menüsü ve oturum açılışı kısayolları için:
`.venv\Scripts\python.exe kur.py kisayol`.

`settings.example.json`, canlı sistemin gizli olmayan kural ayarlarını taşır (spot USDC, kanıta bağlı boy açık, iki masa
200 $ simülasyon kasası). Kullanım ayrıntıları: [KULLANIM.md](KULLANIM.md) · yön bulma: [docs/DEVIR_NOTLARI.md](docs/DEVIR_NOTLARI.md).

### Anahtarlar (`settings.json` → `anahtar`)

Hepsi isteğe bağlıdır; boş olan özellik kapalı kalır.

| Alan | Nereden | Ne için |
|---|---|---|
| `fomo_api_key` | [fomoapi.io](https://fomoapi.io) (ücretsiz plan var) | FOMO trader akışı ve liderlik tablosu |
| `helius_rpc` | [helius.dev](https://helius.dev) (ücretsiz plan var) | Solana zincir izleme ve işlem gönderme |
| `rpc2_http`, `rpc2_ws`, `rpc2_ek` | İkinci bir RPC sağlayıcı (ücretsiz plan yeter) | Aday cüzdan izleme, kota dolunca yedek |
| `jupiter_api_key` | [jup.ag](https://jup.ag) | Spot fiyat teklifi ve takas |
| `telegram_token`, `telegram_chat_id` | Telegram [@BotFather](https://t.me/BotFather) | Bülten ve komutlar |

`settings.json`, `veri/` ve `*.dat` dosyaları `.gitignore` içindedir. **Asla commit etme.**

## Klasörler

```
etre2/            motor: spot/, kaldirac/, hl/ (Hyperliquid), zincir/ (Solana), kasa, risk, kurallar, lab, puan, kadro, bekçi
etre2/gorsel/     Telegram kartı ve bülten görselleri (kodla çizilir)
etre2/web/        panel arayüzü (HTML/JS/CSS)
etre2/telegram/   Telegram botu ve metinler
tests/            testler (tests/hepsi.py hepsini çalıştırır)
araclar/          kontrol, ölçüm ve bakım araçları; araclar/arsiv/ = kapanmış testler, yamalar, eski ofis ve panel
arsiv/            önceki sürümler: 0-fomo-bot → 1-fomokiller → 2-etre-v1 (bkz. arsiv/README.md)
docs/             geliştirme günlüğü, devir notları, görseller
```

Sık kullanılan araçlar: `araclar/kontrol_islem.py` (iki masanın özeti), `araclar/kontrol_risk.py` (kanıt kapısı),
`araclar/olcum_gec_akis.py` (giriş gecikmesi ve puana göre sonuç), `araclar/sifirla_v3.py` (sim kasayı arşivleyerek sıfırlar).

## Tarihçe

Her kuşak bir öncekinin hatalarından doğdu; eski sürümler [`arsiv/`](arsiv/README.md) içinde duruyor.

| Kuşak | Ne | Ders |
|---|---|---|
| **0 · fomo-bot** | Tek pencereli kâğıt-kopya simülatörü | "Kopyalasaydım ne olurdu?" sorusunu ölçmeyi öğrendik |
| **1 · FomoKiller** | Gerçek cüzdan, kadro, lab, Telegram | Gecikme ve kayma, sim kârını gerçekte eritiyor |
| **2 · Etre v1** | Ayrı süreç olarak piksel ofis ve ajanlar | Ofis ve motor aynı tasarımda olmalı |
| **3 · ETRE v2** | Sıfırdan yeniden yazım: spot + kaldıraç, tek motor, izometrik ofis | Kanıt kapısı: önce ölç, sonra gerçek para |
| **4 · ETRE v3** | Ofissiz sade panel, USDC kasa, kanıta bağlı boy | Kâr kanıtı yokken yapılacak en iyi şey küçük kalmak ve ölçmek |

Günlük gelişim notları: [docs/GELISIM_GUNLUGU.md](docs/GELISIM_GUNLUGU.md).

## Katkı

Hata bildirimi, fikir, kod: hepsi açık. Başlamadan önce [CONTRIBUTING.md](CONTRIBUTING.md) dosyasını oku. Para yöneten bir
yazılım olduğu için cüzdana, ağa veya Telegram'a dokunan her değişiklik satır satır incelenir.

İletişim: [𝕏 @yavruetre_tr](https://x.com/yavruetre_tr)

## Lisans

[GPL-3.0](LICENSE). Kodu kullanabilir, değiştirebilir ve dağıtabilirsin. Değiştirip dağıttığın sürümün kaynak kodunu da
aynı lisansla açman gerekir.

---

<a id="english"></a>

## English

**ETRE** is an open-source copy-trading bot. It follows on-chain traders and copies them with small sizes: Solana meme
tokens (spot, via Jupiter, USDC treasury) and Hyperliquid perps (leverage). Every decision is measured, and every signal
is also shadow-tested on paper.

- **Not financial advice.** Simulation mode is the default. **No copy rule has been proven profitable so far**: mass
  copying measured at zero or negative (12,053 forward Hyperliquid positions: −0.02% ± 0.05 after costs and BTC
  adjustment; 14,267 real-quote spot shadows: −7.3% on average). Screenshots show real, unedited simulation results.
- **What changed in v3 (14 Nov 2026):** spot treasury moved from SOL to USDC (the treasury was +9.5% in SOL but −16% in
  dollars while SOL fell from $104 to $80); evidence-gated position sizing (half size until the desk's own closed trades
  show an edge); per-position close lock on the leverage desk; the pixel office was removed in favour of a plain
  balance-sheet panel. The real-money USDC execution path is written and unit-tested but has never run on-chain.
- **Windows only** for now: wallet keys are encrypted with Windows DPAPI. Porting is welcome.
- **Setup:** see the commands in [Kurulum](#kurulum). Copy `settings.example.json` to `settings.json`; all API keys are optional.
- **Code language:** identifiers, comments and the UI are in Turkish. Issues and PRs in English are welcome.
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) · **Security:** [SECURITY.md](SECURITY.md) · **License:** GPL-3.0
- **Contact:** [𝕏 @yavruetre_tr](https://x.com/yavruetre_tr)
