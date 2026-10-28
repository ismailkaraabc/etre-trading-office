<p align="center">
  <img src="docs/img/ofis.jpg" alt="ETRE v2 · Trading Office — izometrik piksel ofis" width="100%">
</p>

<h1 align="center">ETRE v2 · Trading Office</h1>

<p align="center">
  <b>İzometrik bir piksel ofiste çalışan, kâğıt üzerinde öğrenen kopya-trade botu.</b><br>
  Solana meme token (spot) + Hyperliquid perps (kaldıraç) · Windows masaüstü uygulaması · Telegram bülteni
</p>

<p align="center">
  <a href="https://x.com/yavruetre_tr">𝕏 @yavruetre_tr</a> ·
  <a href="#kurulum">Kurulum</a> ·
  <a href="CONTRIBUTING.md">Katkı</a> ·
  <a href="SECURITY.md">Güvenlik</a> ·
  <a href="arsiv/README.md">Tarihçe</a> ·
  <a href="#english">English</a>
</p>

> [!WARNING]
> **Finansal tavsiye değildir.** Bu bir deney ve öğrenme projesidir. Varsayılan mod **simülasyondur**. Gerçek paraya
> geçersen her türlü kayıp senin sorumluluğundadır. Meme token ve kaldıraçlı işlemler paranın tamamını kaybettirebilir.
> Şu ana kadar hiçbir kuralın kalıcı kâr ettiği **kanıtlanmadı**. Aşağıdaki ekran görüntüleri gerçek, düzenlenmemiş simülasyon
> sonuçlarıdır: ikisi de eksidedir.

---

## Ne yapar?

ETRE, başarılı trader'ları izler, aldıklarında küçük tutarla kopyalar ve her kararı ölçer. Arayüzü bir ofistir: her
departman bir odadır, her çalışan bir ajandır, her trader bir masada oturur.

<p align="center"><img src="docs/img/panel.jpg" alt="Panel: solda canlı kasa, sağda ofis" width="100%"></p>

| | |
|---|---|
| **İki eşit taraf** | **Spot:** Solana meme token'ları, Jupiter üzerinden. **Kaldıraç:** Hyperliquid perps. İkisi de ayrı kasa, ayrı kural ve ayrı oda kullanır. |
| **Trader odası** | En iyi 20 trader "ana odada" oturur, adaylar sırada bekler. Odaya giriş ve çıkış, ölçülen gerçek sonuçlara bağlıdır. |
| **Lab (gölge test)** | Her kural birkaç farklı koldan kâğıt üzerinde aynı anda denenir. Kural değişikliği yalnız ileri testten geçince uygulanır; ölçütler test başlamadan dondurulur (`araclar/ileri_test_*.json`). |
| **Gerçekçi simülasyon** | Gerçek Jupiter teklifleri, ölçülmüş kayma ve ücretler, hesap kirası, funding ve likidasyon. "Sim'de kâr, gerçekte zarar" farkını küçültmek için. |
| **Çıkış kuralları** | Ana parayı çekme (1,5x), kâr merdiveni, zirveden düşüş, süreli stop/kâr, trader satınca aynı oranda satış (ayna). |
| **Ofis** | Kodla çizilmiş izometrik piksel ofis: gündüz, akşam ve gece vardiyası. 10+ oda, ajanlar, konsey kararları. Lisanslı görsel yok, her piksel `etre2/gorsel/` içinde üretilir. |
| **Telegram** | 5 dakikada bir durum kartı, her alım ve satışın teknik ayrıntısı, gün sonu özeti, `/durum` `/kasa` `/oda` `/dur` gibi komutlar. |
| **Canlı geliştirme** | `settings.json` 2 saniyede uygulanır. Kod değişince gözetmen önce içe aktarma testi yapar; geçerse motoru yeniden başlatır, geçmezse eskisi çalışmaya devam eder. |
| **Testler** | 24 dosya, 460+ test: `tests/hepsi.py`. |

<table>
<tr>
<td width="50%"><img src="docs/img/izo_gun.jpg" alt="Gündüz vardiyası"></td>
<td width="50%"><img src="docs/img/izo_aksam.jpg" alt="Akşam vardiyası"></td>
</tr>
<tr>
<td width="50%"><img src="docs/img/ofis_yakin.jpg" alt="Spot trader odası ve lab"></td>
<td width="50%"><img src="docs/img/telegram_kart_ust.jpg" alt="Telegram 5 dakikalık durum kartı"></td>
</tr>
</table>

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

### Anahtarlar (`settings.json` → `anahtar`)

Hepsi isteğe bağlıdır; boş olan özellik kapalı kalır. Ayrıntılı kullanım için [KULLANIM.md](KULLANIM.md).

| Alan | Nereden | Ne için |
|---|---|---|
| `fomo_api_key` | [fomoapi.io](https://fomoapi.io) (ücretsiz plan var) | FOMO trader akışı ve liderlik tablosu |
| `helius_rpc` | [helius.dev](https://helius.dev) (ücretsiz plan var) | Solana zincir izleme ve işlem gönderme |
| `jupiter_api_key` | [jup.ag](https://jup.ag) | Spot fiyat teklifi ve takas |
| `pumpportal_api_key` | [pumpportal.fun](https://pumpportal.fun) | pump.fun işlem akışı |
| `telegram_token`, `telegram_chat_id` | Telegram [@BotFather](https://t.me/BotFather) | Bülten ve komutlar |

`settings.json`, `veri/` ve `*.dat` dosyaları `.gitignore` içindedir. **Asla commit etme.**

## Klasörler

```
etre2/            motor: spot/, kaldirac/, hl/ (Hyperliquid), zincir/ (Solana), lab, kurallar, puan, kadro
etre2/ajanlar/    ofis ajanları ve konsey
etre2/gorsel/     izometrik ofis, HD karakterler, Telegram kartları (hepsi kodla çizilir)
etre2/web/        panel arayüzü (HTML/JS/CSS) ve üretilmiş ofis görselleri
etre2/telegram/   Telegram botu ve bültenler
tests/            testler (tests/hepsi.py hepsini çalıştırır)
araclar/          analiz ve ileri test betikleri; araclar/yamalar/ = geliştirme sırasında kullanılmış tek seferlik yamalar
arsiv/            önceki sürümler: 0-fomo-bot → 1-fomokiller → 2-etre-v1 (bkz. arsiv/README.md)
docs/             tanıtım sayfası, görseller, geliştirme günlüğü
```

## Tarihçe

Bot dört kuşakta, sıfırdan büyüdü. Her kuşak bir öncekinin hatalarından doğdu; hepsi [`arsiv/`](arsiv/README.md) içinde duruyor.

| Kuşak | Ne | Ders |
|---|---|---|
| **0 · fomo-bot** | Tek pencereli kâğıt-kopya simülatörü | "Kopyalasaydım ne olurdu?" sorusunu ölçmeyi öğrendik |
| **1 · FomoKiller** | Gerçek cüzdan, kadro, lab, Telegram | Gecikme ve kayma, sim kârını gerçekte eritiyor |
| **2 · Etre v1** | Ayrı süreç olarak piksel ofis ve ajanlar | Ofis ve motor aynı tasarımda olmalı |
| **3 · ETRE v2** | Sıfırdan yeniden yazım: spot + kaldıraç, tek motor | Kanıt kapısı: önce ileri test, sonra gerçek para |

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

**ETRE v2 · Trading Office** is an open-source copy-trading bot that runs inside an isometric pixel-art office.
It follows on-chain traders and copies them with small sizes: Solana meme tokens (spot, via Jupiter) and
Hyperliquid perps (leverage). Every decision is measured. Rules are shadow-tested in a lab, and a change is adopted only
after a pre-registered forward test.

- **Not financial advice.** Simulation mode is the default. No rule has been proven profitable yet; the screenshots show
  real, unedited simulation results, and both sides are currently negative.
- **Windows only** for now: wallet keys are encrypted with Windows DPAPI. Porting is welcome.
- **Setup:** see the commands in [Kurulum](#kurulum). Copy `settings.example.json` to `settings.json`; all API keys are optional.
- **Code language:** identifiers, comments and the UI are in Turkish. Issues and PRs in English are welcome.
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) · **Security:** [SECURITY.md](SECURITY.md) · **License:** GPL-3.0
- **Contact:** [𝕏 @yavruetre_tr](https://x.com/yavruetre_tr)
