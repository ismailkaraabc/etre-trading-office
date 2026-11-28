# Arşiv: önceki sürümler

ETRE bugünkü haline altı kuşakta geldi; ilk üçü burada. Bu klasör, her kuşağın **son halini** yalnız kod ve belge olarak saklar.
Veritabanları, cüzdanlar, ayar dosyaları ve günlükler kişisel olduğu için dahil değildir. Geliştirme sırasında
alınmış ~45 ara yedek (`fomokiller_prev/*`) de dahil değildir: hepsi aşağıdaki son sürümlerin neredeyse aynı kopyalarıydı.

Bu sürümler **bakımı yapılmayan, tarihî** kodlardır. Çalıştırılabilirler ama güncel değillerdir. Yeni geliştirme ana
dizindeki güncel sürüm üzerinde yapılır.

| Klasör | Dönem (2026) | Ne |
|---|---|---|
| [`0-fomo-bot/`](0-fomo-bot/) | Ekim başı | **fomo kopya-trade simülatörü.** Takip edilen FOMO trader'larının işlemlerini 6 zincirde kâğıt üzerinde kopyalar; cüzdana ve gerçek işleme hiç dokunmaz. Tek pencereli program, Telegram bildirimi, "ne olurdu" analizi. Başkalarının da kurabilmesi için hazırlanmış ilk paylaşım sürümü. |
| [`1-fomokiller/`](1-fomokiller/) | 9–17 Ekim | **FomoKiller.** Gerçek Solana cüzdanı, trader kadrosu, laboratuvar kolları, kopya sistemi (v7–v8: 1,5x ana para, kâr merdiveni, ayna satış), web paneli ve Telegram. Ana ders: gecikme ve kayma, kâğıttaki kârı gerçekte eritiyor. |
| [`2-etre-v1/`](2-etre-v1/) | 15–19 Ekim | **Etre Trading-Bot Office v1-v3.** FomoKiller motorunun yanında ayrı süreç olarak çalışan piksel ofis: 8-9 ajan, analist kurulu, finans defteri, Hyperliquid laboratuvarı, masaüstü uygulaması. |
| `../` (ana dizin) | 19 Ekim → | **ETRE v2 → v3 → cepler.** Sıfırdan yeniden yazım: spot + kaldıraç tek motorda, ileri testler. 10 Kasım'da izometrik ofis kaldırıldı (kodu `araclar/arsiv/` altında, görselleri [`docs/img/arsiv/`](../docs/img/arsiv/)); 14 Kasım'da v3 (kanıta bağlı işlem boyu, sade panel); 15 Kasım'da gerçek para; 28 Kasım'da cepler. |

Her klasörün kendi `README.md` / `KULLANIM.md` dosyası o dönemin kullanım notlarıdır. İçlerindeki yol ve klasör adları
(ör. `FomBot\...`) geliştiricinin kendi bilgisayarındaki düzeni anlatır.
