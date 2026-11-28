<h1 align="center">
  <img src="docs/img/simge.png" alt="" width="56"><br>
  etre
</h1>

<p align="center">
  <b>Trader'ları izleyen, küçük tutarla kopyalayan ve her kararı ölçen açık kaynak bot.</b><br>
  Solana meme token (spot) · Hyperliquid perps (kaldıraç) · Windows uygulaması · Telegram bülteni
</p>

<p align="center">
  <a href="https://ismailkaraabc.github.io/etre-trading-office/">Tanıtım sayfası</a> ·
  <a href="#ölçümler-ne-diyor">Ölçümler</a> ·
  <a href="#nasıl-çalışır">Nasıl çalışır</a> ·
  <a href="#kurulum">Kurulum</a> ·
  <a href="docs/GELISIM_GUNLUGU.md">Günlük</a> ·
  <a href="#english">English</a> ·
  <a href="https://x.com/yavruetre_tr">𝕏 @yavruetre_tr</a>
</p>

<p align="center">
  <img src="docs/img/panel_v4.jpg" alt="ETRE paneli, 28 Kasım 2026: toplam varlık, spot ve kaldıraç kasaları, açık işlemler, olay akışı" width="100%">
</p>

> [!WARNING]
> **Finansal tavsiye değildir.** Bu bir deney ve öğrenme projesidir. Varsayılan mod **simülasyondur**. Gerçek paraya
> geçersen her kayıp senin sorumluluğundadır; meme token ve kaldıraçlı işlemler paranın tamamını kaybettirebilir.
> **Hiçbir kopya kuralının kâr ettiği henüz kanıtlanmadı.** Aşağıdaki rakamlar ve ekran görüntüleri gerçek ve düzenlenmemiştir.

## Şu an

| | |
|---|---|
| **Durum** | 15 Kasım 2026'dan beri iki masa da **gerçek parayla** çalışıyor (küçük tutar, kanıta bağlı boy). |
| **Son güncelleme** | 28 Kasım 2026 · **cepler**: her stratejinin kendi süzgeci, boyu, çıkış kuralı, zarar bütçesi ve dönem anahtarı. |
| **Testler** | 87 dosya · 1924 test · ağ gerektirmez (`tests/hepsi.py`). |
| **Lisans** | GPL-3.0 |

## Ölçümler ne diyor?

Bu proje sonuçlarını olduğu gibi yayımlar. Gerçek para, 15–28 Kasım 2026:

| | Yatırılan | Bugün | Kapanan işlem | İşlem sonucu |
|---|---:|---:|---:|---:|
| **Spot** (Solana, birim SOL) | 3,1656 SOL | 3,0435 SOL | 69 (26 kârlı) | −10,82 $ |
| **Kaldıraç** (Hyperliquid, USDC) | 246,79 $ | 258,47 $ | 166 (94 kârlı) | +11,43 $ |
| **Toplam** | 472,90 $ | 474,40 $ | 235 | **+1,51 $ (+%0,3)** |

Yani iki haftada başa baş. Bu bir kâr kanıtı değildir; kaldıraç masasının artısı birkaç işleme dayanıyor, spot ekside.

Ölçümlerden çıkan dersler:

- **Toplu kopyanın ham getirisi sıfır ya da eksi.** 12.053 ileri dönük Hyperliquid pozisyonu, BTC hareketi çıkarılıp
  maliyet eklenince −%0,02 ± 0,05. Gerçek teklifli 14.267 spot gölgesi ortalama −%7,3.
- **Geriye dönük veri yanıltır.** Trader'lar izlemeye alınmadan *önceki* pozisyonlarında +%0,34 görünürken, alındıktan
  *sonraki* pozisyonlarında −%0,02 (hayatta kalma yanlılığı).
- **Spotta koşucu yok.** Büyük alım kuralının evreninde 3x'i gören işlem neredeyse hiç çıkmadı; kazanç birkaç büyük
  koşucudan gelmek zorundayken kural onları elemiş. Koşucu cebi bu yüzden açıldı (küçük, bütçeli, ölçülerek).
- **Gölge ölçümün kendisi de yanılır.** 28 Kasım'da gölge katmanında dört sapma düzeltildi (tek okumalık fiyat sıçraması,
  satılamayan token'ın kâr yazılması, eski makasla maliyet, açık kolların sayılmaması).
- Hyperliquid dolum arşivinde `#` ile başlayan sözleşmeler tahmin piyasasıdır; çıkarılmazsa sahte +%1–18 "kazanç" üretir.

## Nasıl çalışır?

```
trader akışı ──► süzgeç (cep) ──► boy (kanıt × dönem anahtarı) ──► yürütme ──► çıkış kuralı ──► ölçüm
      │                                                                              │
      └────────────► gölge (lab): her sinyal, kâğıt üzerinde birkaç kuralla ◄────────┘
```

İki masa vardır; her birinin kendi kasası, kuralı ve ölçümü bulunur.

### Spot · Solana meme token (Jupiter)

| Cep | Giriş | Boy | Çıkış |
|---|---|---|---|
| **Çekirdek** (büyük alım) | İzlenen trader'ın ≥ 3.000 $'lık ilk alımı · likidite 30 bin–1 M $ · puan ≥ 45 · 12 saatlik trend yukarı · havuz ≥ 7 gün | kasanın %4'ü × kanıt çarpanı × dönem anahtarı | stop −%40 · ana para 1,5x · kademe 3·6·12x · zirveden −%30 · süreli stop/kâr · ayna satış · 48 sa |
| **Koşucu** | Çekirdeğin elediği alımlardan: piyasa değeri 150–500 bin $ · puan ≥ 60 · alım ≥ 100 $ | %0,7 (anahtar açılınca %1,5) · en çok 3 açık · günde 3 · zarar bütçesi | stop −%40 · ana para 2x'te yarım · kademe 4·8·16x · süreli kâr yok |

### Kaldıraç · Hyperliquid perps

| Cep | Giriş | Sınır | Çıkış |
|---|---|---|---|
| **Çekirdek** (seçimli kopya) | Son 14 günde kopya getirisi > %1 olan trader'ların altcoin açılışları · 2x · izole | en çok 15 pozisyon · net yön ≤ 8 (anahtar kapalıyken ≤ 4) | trader kapatınca · azaltınca orantılı · fiyat −%15 stop · 48 sa |
| **Bant** | Getirisi eşiğin hemen altında (%0,5–1) kalan trader'lar | en çok 3 pozisyon · zarar bütçesi | aynı |

### Ortak parçalar

- **Dönem anahtarı.** Her cebin anahtarı gölge verisinden hesaplanır: son 7 günün ortalaması artıda **ve** en iyi 3
  token/coin çıkarılınca hâlâ artıdaysa açılır. Kapalıyken cep küçülür ya da yalnız gölgede ölçülür. Bugün dört anahtar da kapalı.
- **Kanıta bağlı boy** (`etre2/risk.py`). Masanın kendi kapanmış işlemlerine bakar: pilot ×0,5 · zayıf ×0,25 ·
  aday ×0,75 · kanıtlı ×1,0. Bot kendini durdurmaz, yalnız boyu ayarlar. Düşüş ölçümü para yatırma ve çekmeden etkilenmez.
- **Lab (gölge test).** Her sinyal, ana masadan bağımsız olarak kâğıt üzerinde birkaç çıkış kuralıyla izlenir. Yeni kural
  fikri önce burada, önceden yazılmış ölçütle sınanır.
- **Sim = gerçek.** İkisi aynı kuralla çalışır: gerçek Jupiter teklifleri, ölçülmüş kayma, ücret, hesap kirası, fonlama, likidasyon.
- **Panel** `http://127.0.0.1:8800`: kasa eğrileri, açık ve kapanan işlemler, her işlemin fiyat yolu ve gerekçesi, bekçi, ölçüm.
- **Telegram.** Telefon ekranına göre çizilen durum kartı, her alım ve satışın teknik bülteni, gün sonu özeti, komutlar.
- **Canlı geliştirme.** `settings.json` saniyeler içinde uygulanır. Kod değişince gözetmen içe aktarma testi yapar; geçerse
  motoru yeniden başlatır, geçmezse eskisi çalışmaya devam eder.

<p align="center">
  <img src="docs/img/telegram_kart_v4.png" alt="Telegram durum kartı: toplam, masalar, açık işlemler, son kapananlar" width="38%">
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

`settings.json`, `veri/` ve `*.dat` dosyaları `.gitignore` içindedir. **Asla commit etme.**
</details>

## Klasörler

```
etre2/            motor: spot/ · kaldirac/ · hl/ (Hyperliquid) · zincir/ (Solana) · kasa · risk · kurallar · lab · puan · bekçi
  spot/cep.py     spot cepleri ve dönem anahtarı      kaldirac/cep.py   kaldıraç cepleri
  gorsel/         Telegram kartı ve bülten görselleri (kodla çizilir)
  web/            panel arayüzü (HTML/JS/CSS, çerçevesiz)
  telegram/       Telegram botu ve metinler
tests/            testler (tests/hepsi.py hepsini çalıştırır)
araclar/          kontrol, ölçüm ve bakım araçları; araclar/arsiv/ = kapanmış testler ve yamalar
arsiv/            önceki kuşaklar: 0-fomo-bot → 1-fomokiller → 2-etre-v1
docs/             tanıtım sayfası, geliştirme günlüğü, devir notları, görseller
```

Sık kullanılanlar: `araclar/aksam_kontrol.py` (günlük denetim) · `kontrol_islem.py` (iki masanın özeti) ·
`kontrol_risk.py` (kanıt kapısı) · `olcum_kosucu.py` ve `olcum_kal_kilit.py` (cep ölçümleri) · `sifirla_v3.py` (arşivleyerek sıfırlar).

## Tarihçe

Her kuşak bir öncekinin hatasından doğdu; eski sürümler [`arsiv/`](arsiv/README.md) içinde duruyor.

| | Ne | Ders |
|---|---|---|
| **0 · fomo-bot** | Tek pencereli kâğıt-kopya simülatörü | "Kopyalasaydım ne olurdu?" sorusunu ölçmeyi öğrendik |
| **1 · FomoKiller** | Gerçek cüzdan, kadro, lab, Telegram | Gecikme ve kayma, sim kârını gerçekte eritiyor |
| **2 · Etre v1** | Ayrı süreç olarak piksel ofis ve ajanlar | Ofis ve motor aynı tasarımda olmalı |
| **3 · ETRE v2** | Sıfırdan yazım: spot + kaldıraç, tek motor | Kanıt kapısı: önce ölç, sonra gerçek para |
| **4 · ETRE v3** (14 Kas) | Ofissiz sade panel, kanıta bağlı boy; 15 Kas'ta gerçek para | Kâr kanıtı yokken en iyisi küçük kalmak ve ölçmek |
| **5 · Cepler** (28 Kas) | Strateji başına süzgeç, boy, çıkış, bütçe ve dönem anahtarı | Tek kural yerine küçük, ayrı ölçülen bahisler; piyasa dönünce büyüyen, kötüyken küçülen sistem |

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

**ETRE** is an open-source copy-trading bot. It follows on-chain traders and copies them with small sizes on two desks:
Solana meme tokens (spot, via Jupiter) and Hyperliquid perps (leverage). Every decision is measured, and every signal is
also shadow-tested on paper against several exit rules.

- **Not financial advice. No copy rule has been proven profitable so far.** Simulation is the default mode.
- **Live with real money since 15 Nov 2026**, small size. 15–28 Nov: $472.90 deposited → $474.40 (+0.3%), 235 closed
  trades; spot −$10.82, leverage +$11.43. That is break-even, not evidence of an edge.
- **Latest update (28 Nov 2026): pockets.** Each strategy is its own pocket with its own entry filter, size, exit rule,
  loss budget and a *regime gate* computed from shadow data (last 7 days positive **and** still positive without the
  top 3 tokens/coins). Closed gate → the pocket shrinks or runs on paper only. Spot gained a small "runner" pocket
  (market cap $150–500k, 2x principal take, 4·8·16x ladder); leverage gained a "band" pocket. Four biases in the shadow
  measurement layer were fixed, and drawdown is now deposit/withdrawal-adjusted.
- **Evidence-gated sizing:** position size follows the desk's own closed trades (×0.5 pilot → ×1.0 proven).
- **Windows only** for now (wallet keys are encrypted with Windows DPAPI). Porting is welcome.
- **Setup:** see [Kurulum](#kurulum). Copy `settings.example.json` to `settings.json`; all API keys are optional.
- **Code language:** identifiers, comments and the UI are Turkish. Issues and PRs in English are welcome.
- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · GPL-3.0 · [𝕏 @yavruetre_tr](https://x.com/yavruetre_tr)
