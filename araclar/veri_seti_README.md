# ETRE v2 — kopya-trade bot veri seti

Bu klasör, iki taraflı bir kopya-trade botunun (ETRE v2) gerçek piyasa verisiyle çalışan **simülasyonundan** alınmıştır.
Gerçek para kullanılmadı; bütün alım-satımlar gerçekçi bir dolum modeliyle (gecikme, kayma, ücret, likidite) kâğıt
üzerinde yapıldı. Dönem ve satır sayıları `ozet.json` içinde.

- **Spot:** Solana meme token'ları. Seçilmiş trader'ların ilk alımı kopyalanır, kurallarla yönetilir. Kasa birimi SOL.
- **Kaldıraç:** Hyperliquid perpetual. Trader'ın pozisyon açma, büyütme, küçültme ve kapatma hareketleri kopyalanır,
  kaldıraç en çok 5x. Kasa birimi USD.

Zamanlar Türkiye saatiyle (UTC+3) `YYYY-AA-GG SS:DD:ss` biçimindedir. Ondalık ayraç noktadır.

## Gizlilik

- Trader'lar kararlı kodlarla gösterilir: spot `S0001…`, kaldıraç `K0001…`. Aynı kod, bütün dosyalarda aynı kişidir.
- Cüzdan adresi, Hyperliquid adresi ve takma ad verilmez; serbest metinlerde geçenler de koda çevrilmiştir.
- Token adresleri, fiyatlar, mumlar ve token bilgileri herkese açık zincir ve borsa verisidir, olduğu gibi duruyor.
- Botun anahtarları, kendi cüzdanları, Telegram bilgileri ve işlem imzaları veri setinde yoktur.

## Botun mantığı (kısa)

1. **Keşif.** Her tarafta yaklaşık 500 trader izlenir.
   - Spot kaynakları: FOMO uygulamasının canlı akışı ve liderlik tabloları.
   - Kaldıraç kaynağı: Hyperliquid liderlik tablosu.
2. **Lab (gölge kopya).** İzlenen her trader'ın her ilk alımı, ana defterle aynı kurallarla kâğıt üzerinde kopyalanır.
   - Sonuçlar: `lab_golge_pozisyonlar.csv` ve `lab_sonuclar.csv`.
   - Aynı gölge işlem farklı çıkış kurallarıyla da ölçülür; bunlar `kural_kolu` sütunundadır.
     - `ana`: yürürlükteki kural.
     - `stop40`, `zirve30`, `ana2x`, `tp_erken`, `sure_yok` ve diğerleri: alternatif kurallar.
     - `:gec` ekli kollar: geç gelmiş sinyal, analizden çıkarılması önerilir.
3. **Puan.** Her trader 10 parametreyle 0–100 arası puanlanır. Parametrelerin tanımı `traderlar.csv` →
   `puan_bilesenleri_json` sütunundadır.
   - Spot parametreleri: gölge sonucu, kendi kârı, cüzdan geçmişi, kazanma oranı, sıklık, tutma süresi, bantta
     yakalama, tutarlılık, en iyi işlem hariç sonuç, form.
   - Kaldıraç parametreleri: gölge sonucu, aylık ve haftalık getiri, hesap büyüklüğü, düşüş, kazanma oranı, sıklık,
     tutma süresi, kaldıraç kullanımı, tutarlılık.
4. **Ana oda.** Aday kadrodan, lab'a girdikten sonraki son 5 gölge işlemi kârlı olan en çok 10 trader seçilir.
   - Yalnız bunların ilk alımları ana defterde kopyalanır: `ana_islemler.csv` ve `islem_adimlari.csv`.
   - Üst üste iki zarar eden trader odadan çıkar.
5. **Giriş.** Trader'ın alımından en çok 20 sn sonra ve fiyat trader'ınkinin %1 üstü ile %2 altı arasındaysa girilir.
   Aksi hâlde sinyal atlanır; nedeni `sinyaller.csv` → `karar_nedeni` sütunundadır.
6. **Çıkış.** Geçerli kurallar `kurallar.json` dosyasındadır, okunur metin hâli `kural_metinleri` alanındadır.
   - Ana para 1,5x'te alınır.
   - Kâr merdiveni 3x / 6x / 12x.
   - Stop %30.
   - Süreli stoplar: 1 saatte −%20, 2 saatte −%10, 4 saatte −%5.
   - Süreli kâr alma: 6, 12, 18 ve 24 saatte (ayrıntısı `kural_metinleri` içinde).
   - Trader satarsa aynı oranda satılır.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `ana_islemler.csv` | Ana defter işlemleri (sim). `giris_farki_pct` = bizim giriş fiyatımızın trader'ınkinden farkı; `gecikme_sn` = trader işleminden bizim girişimize; `pnl` spotta SOL, kaldıraçta USD; `sonuc_pct` = yatırılana göre sonuç; `zirve_x` / `dip_x` = giriş fiyatına göre görülen en yüksek / en düşük kat. |
| `islem_adimlari.csv` | Her işlemin adımları: spotta `alim`, `satim` (kısmi dahil); kaldıraçta `acilis`, `ekleme`, `azaltma`, `kapanis`. |
| `lab_golge_pozisyonlar.csv` | Gölge kopyalar (birim maliyet 1,0). `bant_icinde` = trader fiyatına göre girebilir miydik (1/0); `likidite_usd` = giriş anındaki havuz likiditesi. |
| `lab_sonuclar.csv` | Her gölge işlemin her kural kolundaki sonucu (`sonuc_pct`). `veri_kaynagi`: `v2` = bu sürümün canlı gölgesi; `v1-cl`, `v1-golge` = önceki sürümden taşınan gölgeler; `gecmis` = kaldıraçta trader'ın Hyperliquid dolum geçmişinden geriye dönük oynatma. |
| `sinyaller.csv` | İzlenen trader'ların alım/satımları. `gecikme_sn` = işlemden bize ulaşana kadar geçen süre; `kaynak` = zincir WebSocket (`zincir-ws`), FOMO akışı (`akis`), Hyperliquid yoklaması (`hl-poll`) ya da önceki sürüm (`v1-*`); `masa_karari` / `karar_nedeni` yalnız ana odadaki trader'lar için. Kaldıraçta `yon` = open / increase / reduce / close. |
| `traderlar.csv` | Trader başına durum (izleniyor, aday, oda, elendi, çıkarıldı…), puan, 10 parametrenin değeri (`puan_bilesenleri_json`) ve özet istatistikler (`_n` gölge işlem sayısı, `_ort` ortalama sonuç, `_gunluk` günlük alım, `_tutma_dk` medyan tutma, `ay_roi` / `hafta_roi` kaldıraç getirisi…). |
| `trader_gecisleri.csv` | Kadro geçişleri ve nedenleri (aday → oda, oda → aday…). |
| `puan_gecmisi.csv` | Puanların zaman içindeki anlık görüntüleri. |
| `kasa_egrisi.csv` | İki kasanın zaman serisi (spot SOL, kaldıraç USD; ikisi de başlangıçta 2 SOL karşılığı). |
| `tokenler.csv` | Token bilgileri: likidite, havuz, piyasa değeri, dondurulabilirlik, vergi. |
| `mumlar_1dk.csv` | İşlem görülen token'ların 1 dakikalık mumları (botun kendi kaydı ve GeckoTerminal). |
| `hl_varliklar.csv` | Hyperliquid coin bilgileri: azami kaldıraç, funding, açık pozisyon. |
| `kurallar.json` | Botun canlı ayarları (anahtarlar hariç) ve okunur kural metinleri. |
| `dolum_kalibrasyonu.json` | Önceki sürümün gerçek işlemlerinden ölçülen dolum sapmaları (simülasyonun gerçekçilik temeli). |
| `ozet.json` | Dönem ve satır sayıları. |

## Dikkat edilecekler

- Bu bir simülasyondur. Dolum modeli gerçek işlemlerden kalibre edildi, ama gerçek sonuç farklı olabilir. Örneğin
  spotta gerçek alımlar trader fiyatının medyan %0,3 üstünden doldu; on alımın birinde fark %5'i aştı.
- Lab sonuçlarında `v1-*` ve `gecmis` kaynakları farklı ölçüm koşullarındadır. Karşılaştırma yaparken
  `veri_kaynagi = v2` ile sınırlamak en temizidir.
- Ana defter verisi kısa bir döneme aittir ve örneklem küçüktür. Sağlam sonuçlar için lab verisi daha uygundur.
- `sonuc_pct` ana defterde yüzde (örneğin −23,1), lab'da da yüzdedir.
