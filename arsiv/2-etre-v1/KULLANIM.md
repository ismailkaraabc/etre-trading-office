# Etre Trading-Bot Office (Automated) · v3.1 · 16 Ekim 2026

Ana program. Alım-satım motoru (`fomokiller/`), cüzdan ve para olduğu gibi çalışır; Etre ayrı bir süreçtir: canlı
veritabanını salt-okunur izler, canlı panelin yerel API'sinden özet çeker, kendi arşivine yazar, Telegram botunu yönetir.
Canlı sisteme giden istekler: patronun doğrudan komutları (`/dur`, `/devam`, `/arastir`, `/ayar`, `/ekle`, Finans'tan çekim)
ve Claude toplantısında onaylanan öneriler. Cüzdan anahtarları Etre'de yoktur.

## Açma (bilgisayar uygulaması)
- Kısayol **Etre Trading-Bot Office** (masaüstü, Başlat menüsü, Başlangıç → oturum açılınca kendiliğinden): `EtreOfis.pyw`.
  Kendi penceresi (WebView2), görev çubuğu simgesi, sistem tepsisi menüsü (Ofisi göster · Eski panel (cüzdan) · Kayıt klasörü ·
  Uygulamayı kapat). Pencereyi kapatmak tepsiye indirir; ofis ve motor arka planda sürer.
- Açılışta sağlar: motor (`fomokiller/supervisor.py`, 8766 kilidi) → ofis gözetmeni (`calistir.py`, 8791) → panel hazır olunca
  gösterir. Gözetmen her 60 sn motoru denetler, düşmüşse başlatır (bakım: `data/motor_durdur.txt`).
- Yeniden kurulum / kısayol / simge / Telegram profil görseli: `..\fomokiller\.venv\Scripts\python.exe -X utf8 kur.py`
  (`--simge` yalnız görseller). Telegram profil resmi: `simge/telegram_profil.png` → BotFather `/setuserpic`.
- Ayarlar: `etre/settings.json` (2 sn içinde uygulanır; `keys`/`web`/`canli` değişirse çekirdek yeniden başlar). Varsayılanlar `etre/etre/ayar.py`.

## Ofis (tam ekran, 64x34 karo, 32 px piksel sanat; çalışanlar masada oturur, gezerken kalkar)
Üst sıra: **Makam** (patron, lüks), **Sekreterlik** (karar defteri), **Finans Departmanı** (muhasebe müdürü + 2 memur, kasa,
banknotlar), **Denetim** (denetçi, sunucular), **Haberleşme** (haber şefi + 10 muhabir). Koridor: resepsiyon, çay ocağı (çaycı
odaları dolaşır), temizlikçi (paspas), ana giriş (sol). Alt sıra: **Trader Odası · Spot** (30 masa, gerçek para kadrosu, gariban
tayfa), **Kaldıraç Odası** (16 masa, Lab 2 kadrosu, beyaz yaka), **Lab 1** (müdür + 20 analist), **Lab 2** (müdür + 20 analist),
**Arşiv** (dolaplar, sunucular; toplantıya kadar evrak dağılır, toplantı sonrası temizlenir).
Panel: üst ve alt çubuk İsviçre tipografi okulu (Müller-Brockmann / Vignelli: açık zemin, sıkı ızgara, İsviçre kırmızısı, numaralı
disk sekmeler), logo Paul Rand ruhunda geometrik "E" (ortadaki kırmızı nokta = mum). Odalar 1-0 ve K; `H` çubukları gizler
(tam ekran ofis); "Çalışanlar" sekmesi personel şeridini açar. Odaya tıklayınca sağdan **kâğıt dosya** (Papers, Please dili: bej kağıt, daktilo yazısı, kaşe) açılır; aynı
odaya ikinci tıklama kapatır (`Esc` de). Dosyalar salt-okunurdur; tek işlem Finans'taki ana cüzdana çekim / kumbara adresi.

## Çalışanlar ve görevleri
| Ajan | Oda | İş |
|---|---|---|
| Patron (Etre) | Makam | 08:00 gelir / 17:00 çıkar (makam görseli), saatte bir söz (100), günde ~3 para sayımı; onay yalnız ondan |
| Sekreter | Sekreterlik | Karar defteri (kaşeli), toplantı tutanakları (`data/toplanti/*.md`) |
| Muhasebe Müdürü | Finans | Kasa (nakit/açık/kapalı), **defter** (`finans_defter`: işlem, ücret, yatırma, çekme), trader K/Z, cüzdanlar, ruh hali (6 sa'da bir görsel) |
| Haber Şefi + 10 muhabir | Haberleşme | Haber günlüğü (`haber` tablosu), Telegram yönetimi: 5 dk durum kartı, saat raporu, olaylar, persona görselleri |
| Denetçi | Denetim | Uyarılar, **gecikmeler** (sinyal / alım / satış, 24 sa), veri kaynakları, canlı kayıt satırları; arızada huysuz söz (100) + teknik satır |
| Gözcü Teyze | Spot + Kaldıraç | Trader giriş / çıkışları (20+20 söz, kapıdan), gerçek alım / satış bildirimleri, saatte bir teyze sözü (100) |
| Lab 1 Müdürü + 20 analist | Lab 1 | Cüzdan karnesi + 20 veri sistemi (`analist.LAB1_SISTEMLER`) → kurul puanı, uyarlanır eşik (6-16 aday), aday panosu, çıkarma / ayar önerileri |
| Lab 2 Müdürü + 20 analist | Lab 2 | Hyperliquid kadro + sim kopya (Telegram "KALDIRAÇ · SİM"), 20 sistem, **gerçeğe hazırlık** kontrol listesi |
| Arşivci | Arşiv | Anlık görüntüler, gece raf, arama, dağınıklık; toplantı sonrası **beyin** dosyası (`data/beyin/*.md`) |

## Toplantı (Claude ile)
Patron "toplantı yap" der → Claude `etre\toplanti.py` çalıştırır (ya da Telegram `/toplanti`). Sıra: her ajan rapor → karşılıklı
yorum → 20+20 sistem değerlendirmesi (7 gün önceki değer vs sonraki sonuç: işe yarıyor / zayıf / ters / belirsiz) → öneriler
(bilgi · Etre ayarı · ağırlık · canlı ayar · canlı işlem) → tutanak dosyası + Telegram kartı + beyin dosyası. Kararlar:
`toplanti.py onayla N` / `reddet N` (ya da Telegram düğmeleri); kural eklemek: `toplanti.py kural lab1_mudur "..."`.
Program içinde toplantı düğmesi yoktur; kararların geçmişi Sekreterlik dosyasındadır.

## Telegram (mevcut bot, devralındı)
- 5 dk'da bir **piksel durum panosu** (`etre/pano.py`: 1040 px, büyük piksel yazı; spot kasa + 7 günlük grafik + açık işlemler +
  son kapananlar + kaldıraç sim kasası, sim grafiği ve açık sim işlemler; sessiz; boşta saatte bir). `/durum` aynı panoyu verir. · saat başı **rapor kartı** (kasa, grafik, 24 sa
  işlemler, Lab 1 adayları, Lab 2 sim, sistem, haber özeti; sessiz) · gerçek alım / satış / kısmi satış, kasa eşikleri, para
  yatırma-çekme, gerçek arızalar: sesli · persona sözleri (patron, teyze, finans): yalnız o odanın görseli, sessiz, saatte en çok bir.
- Komutlar: `/durum` `/rapor` `/ofis` `/kadro` `/oda` (`/oda lev`) `/patron` `/finans` `/lab1` `/lab2` `/denetim` `/haber`
  `/ajanlar` `/oneriler` `/toplanti` `/arastir` `/dur` `/devam` `/ayar` `/ekle` `/arsiv` `/ara kelime` `/onayla N` `/reddet N` `/yardim`.
- Kapatma anahtarları: `notify.patron_sozleri`, `notify.teyze_sozleri`, `notify.ofis_minutes`, `notify.quiet_hours`.

## Finans ve cüzdanlar (kaldıraca hazırlık)
Alım-satım cüzdanı (canlı bot), ana para cüzdanı (kumbara adresi: Finans dosyasından girilir, 24 sa kilit), kaldıraç cüzdanı
(`keys.hl_wallet`, `keys.hl_private_key`; `lab2.gercek=false` iken kullanılmaz). İşlem tutarı kasaya oranlıdır (`risk.size_pct`
%6); üst sınır kaldırıldı (`risk.max_size_sol` 1000) - patron kârı ana cüzdana çekerek yönetir.

## Lab 1 nasıl seçer (ODAYI LAB SEÇER)
Canlı motor `copy.select = "etre"` modunda: Lab 1 kurulu her yarım saatte `fomokiller/data/etre_kadro.json` yazar (aday
olanlar + odada olup eşiğin `lab1.histerezis` (8) puan altına kadar kalanlar; bu tolerans yalnız gerçek parada kendini ödeyene);
motor onay listesini buradan okur, kendi yaşam döngüsü (kill switch, askı, GRACE) aynen sürer.
**Gerçek zarar freni (16 Ekim toplantısı):** son `fren_gun` (14) günde bizim gerçek paramızla ≥ `fren_n` (3) işlem, toplam zarar ve
işlem başı ort ≤ `fren_ort` (−%10) - ya da ≥ 2 işlem, hiç kazanan yok, ≤ −%15 - olan trader puanı ne olursa olsun listeye girmez;
motor GRACE ile (~30 dk) odadan çıkarır. Liste Lab 1 dosyasında ("Gerçek zarar freni") ve `/lab1`'de görünür. Dosya 3 saatten eskiyse motor otomatik olarak kendi lab kuralına döner. Geri dönmek: canlı panelde
`copy.select = lab`.
Kurul puanı = 20 sistemin yüzdelik sıraları x ağırlık (`lab1.sistem_agirlik`, varsayılanlar analist.py; 16 Ekim ayarı:
trader'ın kendi geçmişi S07-S10 düşürüldü - gerçek kopya sonucumuzla ters korelasyonlu çıktı -, gerçek kopya sonucu S05 3,0,
ivme S20 1,0, sinyal gecikmesi S19 0,6). Çekirdek sistemlerden
(ikiz / gerçek / replay) en az biri olmadan "veri yok". Eşik uyarlanır (`hedef_min`..`hedef_max`), 55'in altına inmez. Canlı
sistem odaya kendi kopya kuralıyla alır; Lab 1 zayıfları çıkarmayı (canlı işlem) ve `copy.*` ayarlarını önerir. Her gece
seçim doğrulama; toplantıda sistem değerlendirmesi ve Finans defteriyle (gerçek sonuç) karşılaştırma.

## Dosyalar
`etre/etre/` kod (ofis3, piksel3, analist, sozler, ajanlar/) · `etre/data/arsiv.db` arşiv · `data/toplanti/`, `data/beyin/` ·
`etre/data/etre.log`, `gozetmen.log`, `uygulama.log` · `etre/ajanlar/*.md` kural defterleri · `etre/tests/` (standalone).
