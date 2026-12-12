# ETRE — geliştirme günlüğü

> Canlı sistemin çalışma günlüğü (`DURUM.md`), kişisel ayrıntılardan arındırılmış hali. Kronolojik: 19 Ekim 2026'dan bugüne; en yeni bölüm en sonda. 15 Kasım 2026 20:53'e kadarki rakamlar simülasyon, sonrası gerçek para.

# ETRE v2 — durum (19 Ekim 2026, 22:50)

## Devrede
- v1 tamamen kapatıldı (süreçler durduruldu, kısayollar `EtreV1_Arsiv\kisayollar\`, bakım dosyaları
  `fomokiller\data\motor_durdur.txt`, `etre\data\motor_durdur.txt`). Son tam yedek: `FomBot\EtreV1_Arsiv\` (22:39).
- v2 son yedekten temiz göçle kuruldu, simülasyonda 2+2 SOL ile çalışıyor, Telegram açık (tüm mesajlar sessiz).
- Kısayollar: Masaüstü / Başlat / Başlangıç "ETRE v2 - Trading Office". Uygulama WMI ile başlatıldı.
- Testler: `tests\test_cekirdek.py` 56/56, `tests\test_akis.py` 37/37, `tests\test_gecmis.py` 25/25. Kuru gerçek test (`araclar\gercek_kuru_test.py`): HL imza doğru,
  Sender ile kurulan 0,01 SOL JUP alımı zincirde simülasyonu geçti (gönderilmedi).

## 19-20 Ekim gece — arayüz ve Telegram yenilemesi
- Sol panel: tek sütun piksel satırlar, açık zemin; yazı tipi VT323 (Pixelify'da 5/S, 2/8, C/O karışıyordu).
  Üstte CANLI AKIŞ (/api/akis: son 1 saat oda alımı, tüm alımlar, gölge, ana defter + son olaylar).
  Kasa grafiği spotta SOL cinsinden, değişim yoksa düz çizgi. Oda sayfaları tablosuz satır bileşenleriyle yeniden yazıldı.
- Telegram: işlem olayları 45 sn toplanıp tek görselli "İşlem bülteni" olarak gider; komutlar günlüğe
  "Telegram komutu: …" diye yazılır, tanınmayan komuta yanıt verilir; allowed_updates kanal/düzenlenmiş mesajları da alır.
- Kaldıraç deneme koltuğu gir-çık döngüsü 23:30'da düzeldi (oda düşürme döngüsü yalnız 'oda').
- Ofis izometrik piksel sanata baştan çizildi (kullanıcının referansı: lavanta zemin, krem duvar, mavi koltuk, bej masa):
  `gorsel/izo.py` (sprite üretici + 40×30 kat planı + zemin/duvar + Pillow sahne), `web/ofis.js` (izometrik çizim, u+v derinlik sırası,
  bölme geçişli yol bulma, ters izdüşümle tıklama). Çıktı: web/izo.json, izo_atlas.*, izo_zemin_{gun,aksam,gece}.png.
  Yeniden üret: `.venv\Scripts\python -m etre2.gorsel.ofis`. Telegram oda görseli de izometrik. Eski üstten ofis: araclar/eski_ofis/.
- 20 Ekim 00:15 ilk ana defter sim alımı: PikaJew (spot, 0,0517 SOL, gecikme 1,9 sn).
- Program hep güncel (20 Ekim 00:25): panel dosyaları önbelleksiz sunulur; panel 3 sn'de bir /api/surum'a bakar,
  web/ dosyaları ya da motor değişince kendini yeniler (form yazılırken/pencere açıkken bekler, açık odaya geri döner).
  gorsel/*.py değişince motor açılışında ofis görselleri kendiliğinden yeniden üretilir. Yalnız EtreV2.pyw değişirse uygulama yeniden açılmalı.
- Telegram (20 Ekim 00:35): komut menüsü tek listeden (bot.py KOMUTLAR, 18 komut) — açılışta setMyCommands, v1'den kalan
  menü (rapor, lab1, finans…) silindi; /yardim aynı listeden; eksik bilgide kullanım örneği; yeni /ofis (canlı izometrik ofis).
  Görseller piksel sanat: gorsel/pui.py takımı (1× çizim, 2× büyütme, krem zemin, mürekkep çerçeve, piksel başlık);
  durum/gün sonu kartı (üstte canlı ofis şeridi: spot odası · masalar · kaldıraç odası sırayla), işlem bülteni, oda görseli.
- Ana oda 0–10 (20 Ekim 00:45, kullanıcı kararı): yalnız lab testini geçen en çok 10 trader, deneme dolgusu kapalı
  (lab_*.oda_min 0, oda_max 10; spot ve kaldıraç, sim ve gerçek aynı). Tavan aşılırsa en düşük puanlılar adaya döner,
  açık işlemleri kurallarla kapanır. Uygulandı: spot 20→10, kaldıraç 2 kanıtlı + 8 deneme → 2.
- Görünüm inceltildi (20 Ekim 00:55): panel gövde yazısı JetBrains Mono 12,5 px (başlıklar VT323), boşluklar ~%35 az,
  sol sütun 330–410 px. Ofis planı 54×34 karo (1432×792 px): 1920 ekranda 1:1, tam katsayı ölçek (bulanık/eşitsiz piksel yok);
  trader odaları 12 masa + toplantı/dinlenme/ekran köşeleri. Telegram başlığında programın kendi logosu (pfont.logo).
  Eski 40×30 plan: araclar/eski_ofis/izo_40x30.py.
- Denetim (20 Ekim 01:15): '100 hata' = 00:31'deki 20 geçici bülten hatasının her motor açılışında yeniden sayılması
  (denetçi günlüğü baştan okuyordu) — düzeltildi, açılışta dosya sonundan başlar. HL liderlik indirmesi sunucu kesmesinde
  (WinError 10054) 3 kez dener. Spot lab'a 60 sn geç-sinyal sınırı (lab_spot.maks_gecikme_sn): motor açılınca akışın biriken
  eski alımları gölgeye giriyordu; 15 sonuç ':gec' kolu ile puan/testten çıkarıldı (silinmedi), 15 açık gölge iptal.
  Sağlam: oda sinyal gecikmesi medyan 1,5 sn, 500+500 izleme, fiyatlar taze, kasa tutarlı, çıkış kuralları doğru.
  Açık konu: kaldıraç lab'ı 500 HL trader'dan günde ~15'inin hareketini görüyor (uzun tutuyorlar) → gölge sonuç az;
  aday değerlendirmesi liderlik istatistiğine dayanıyor. Öneri: HL dolum geçmişinden geriye dönük gölge (ayrı iş).
- Kaldıraç geçmiş doldurma (20 Ekim 01:25, `etre2/kaldirac/gecmis.py`, motor döngüsü `kal_gecmis`): 5 dk'da bir 10 trader
  (oda/deneme → aday → izleniyor, yeni girenler önce) için HL `userFillsByTime` ile son 14 günün dolumları (2000'lik sayfa,
  en çok 5) → startPosition ± sz ile gidiş-dönüşler → 15 dk mumlarda (arşiv `hl_mum`, coin başına bir kez çekilir) canlı
  gölgeyle aynı `kurallar.kaldirac_adim` + 5x tavan + taker/makas maliyeti + funding (şimdiki oran × saat) ile oynatılır →
  `lab_sonuc` (kol 'ana', kaynak **'gecmis'**, sabit negatif pozisyon_id, INSERT OR IGNORE). 72 saatte bir tazelenir;
  kayıt `meta.kal_gecmis` (trader.param değil: kadro turu ezerdi). HL ağırlığı: dakikalık bütçenin (900) %75'i doluysa bekler/durur (canlı yoklama tek başına ~450–550/dk);
  gerçek yanıt boyu kadar ağırlık düşülür. Ayarlar `lab_kaldirac.gecmis_*`.
  **Karar: geçmiş sonuçlar yalnız PUANA girer** (gölge, kazanma, tutarlı, ivme); ana oda testi (son 5 gölge) yalnız canlı
  gölgeyle geçilir — `kadro.test()` → `lab.sonuclar(..., canli=True)` 'gecmis'i dışlar (v1-golge satırları eskisi gibi sayılır).
  Gerekçe: geçmiş oynatma kendi varsayımlarımızı taşır; para yalnız ileriye dönük kanıtla açılır.
  Varsayımlar: giriş/aynalama trader dolumundan 150 sn sonra mum içi fiyat; her mumda önce ters uç (stop önce); trader olayı
  olan mumun uçları atlanır; kaldıraç dolumda yok → açık pozisyonun kaldıracı / trader ortalaması / tavan; yalnız ana borsa
  coinleri (HIP-3 `xyz:` canlı lab'da da yok); canlı lab ya da v1 gölgesinin ölçtüğü işlem atlanır; hâlâ açık turlar yazılmaz.
  Fiyat yolu ~0,02 r adımlarla yürünür (çıkış eşikte, mum ucunda değil); ilk sürüm uca atlıyordu (süreli kâr ort. +0,22),
  o 68 satır 01:36'da silindi. **Oynatma mantığı değişirse** `DELETE FROM lab_sonuc WHERE kaynak='gecmis'` +
  `DELETE FROM meta WHERE k='kal_gecmis'` (INSERT OR IGNORE eski satırı ezmez). Lab odası "son gölgeler / 24 sa" yalnız canlı.
  Test: `tests\test_gecmis.py` (ağsız, 25 kontrol).

## Bilinen sınırlar / sonraki adımlar
- Kaldıraç odası ilk saatlerde az kişi: Hyperliquid trader'larının taze verisi (liderlik 6 sa, doğrulama 10 dk'da 15 kişi)
  birikince dolar.
- Kaldıraç tarafından ana cüzdana çekim otomatik değil (HL -> Arbitrum USDC -> köprü; Finans odasında not).
- Gerçek mod yürütücüsü yalnız kuru test edildi; gerçek para ilk kez "Gerçeğe geç" denemesiyle doğrulanır.
- Zirveden düşüş kuralı spotta kapalı (v1 verisinde her oranda zararlı); lab kolları ölçmeye devam ediyor.
- Ağırlık öğrenimi veri biriktikçe (≥200 örnek) devreye girer; gece 03:00 eğitim.

## Kararlar (kullanıcının 20 cevabı) — hafıza dosyası etre-v2.md

## 21 Ekim 2026 — 2 günlük inceleme sonrası
- Kaldıraç boyut hatası düzeltildi: emir parça parça dolunca her parça "ekleme" sayılıp teminat 25 katına çıkıyordu
  (PUMP 5→142$, NEAR 5→136$). Şimdi ekleme tavanı giriş teminatı × `kaldirac.ekleme_kat` (2) ve tek pozisyon kasanın
  %`kaldirac.poz_maks_kasa_pct` (10)'u; ekleme toplam açık sınırına da uyar.
- Hyperliquid 10$ en küçük emir: 10$ altı azaltmalar birikir (`durum_json.bek_az`), 10$'ı geçince tek emir; sim de aynı.
- Kullanıcı komutu: meta `kal_karda_kapat`=1 → kapanış ücreti sonrası kârdaki kaldıraç pozisyonları kapanır (`elle_kar`).
  21 Eki 19:04: ENA +11,54$, NEAR +13,78$ kapandı; ZEC zararda bırakıldı.
- Sim sadakati: v1 gerçek ↔ lab ikizi 170 eş: ort. fark −0,24 puan, stoplarda −5,7. `alim_sapma` yalnız 14 Eki sonrası
  piyasa-bazlı girişlerle (eskiler ATA kirasını fiyata katıyordu → sim ~1,2 puan kötümserdi). Stop satışları ayrı
  dağılımdan (`satis_sapma_stop`, v1 54 gerçek stop).
- Spot oda: `lab_*.oda_bosta_saat` (spot 24, kaldıraç 72) — o kadar saat alım yapmayan oda üyesi adaya döner, boşta olan
  aday odaya alınmaz. Kapasite yüzünden çıkarılan trader 3 gün yeniden eklenmez (gidip gelme düzeltmesi).
- Lab spot kolları + stop20, stop25, tp_zirve (yeni gölgelerde). Karar ölçütü önceden: ≥5 gün, ≥1000 eş, CI 0'ı içermesin.
- Telegram görselleri: `gorsel/pui.py` artık son çözünürlükte yumuşak yazı (Consolas AA), piksel başlıklar tam katsayı,
  kasa grafiği yüzde eksenli + başlangıçtan bugüne (`durum.seri_tum`, ≤900 nokta). Panel grafiği aynı.
- Patron sahneleri: `izo.an_resmi(m, an)` (para_say / puro / sekreter), Telegram /patron ve gündüz ~5/gün
  (`telegram.sahne_gunluk`); /ofis altına 100 replikten biri (`sozler/sahne.py`). Panel ofisinde patron para sayar,
  pencerede puro içer, sekretere uğrar; puro dumanı sürekli.

## 21 Ekim 2026 20:25 — Uzun dönem keşif (`etre2/uzun.py`)
- Amaç: kalıcı kazanan trader. Ölçütler kodda donmuş (SURUM "uzun-v1 · 2026-10-21"), ilk çalışmada meta `uzun_kayit`'a yazılır.
- Spot: Helius RPC getSignaturesForAddress ile hafta sınırları + her hafta için 1 sayfa Helius işlem geçmişi (hafta örneği),
  accountData net bakiye ile swap çözümleme (events.swap çoğu yönlendiricide boş), turlar (fazla satış sayılmaz).
  TUTARLI = son 6 haftada ≥4 ölçülebilir hafta (≥4 tur), kârlı hafta ≥%75, en iyi işlem hariç kâr > 0, medyan tutma ≥3 dk,
  günde ≤60 token. Kaynak: GeckoTerminal öne çıkan havuz alıcıları (4 sa'de bir, kuyruk `meta.uzun_kuyruk`) + izlenen cüzdanlar.
  Bütçe `uzun.gunluk_cuzdan` 40/gün (~6 Helius enhanced + birkaç RPC çağrısı/cüzdan). rpc2 (Chainstack ücretsiz) arşiv vermiyor.
- Kaldıraç: hl_dogrula'nın portföyünden (ek istek yok) allTime pnlHistory haftalık getiri; TUTARLI = son 12 haftada ≥6 hafta,
  kârlı ≥%70, en kötü hafta ≥ −%20.
- Kohort: param.kohort='uzun' (geçen) / 'uzun_kontrol' (GT'den gelen, geçemeyen rastgele cüzdan), kohort_ts. Zincir izleme
  slotlarında önce, kapasite temizliğinde 14 gün korunur. Para açmaz; oda kuralları aynı.
- Değerlendirme (önceden sabit): kohort etiketinden SONRA açılan gölgeler; ≥5 gün, ≥150 gölge, ≥8 trader; kohort ort > 0,
  kohort−havuz farkı 2SE alt sınırı > 0, günlerin ≥%60'ında kohort önde. Rapor: `python -m etre2.uzun rapor`, Telegram /uzun.
- Geriye dönük (bilgi amaçlı): spot — lab'ın en aktif 40 trader'ının hiçbiri 14 Eki öncesi zincir geçmişinde tutarlı değil
  (çoğu: en iyi işlem hariç zarar ya da bot hızı); kârlı-hafta oranı ↔ sonraki lab korelasyonu +0,19 (n15).
  Kaldıraç — 20 Eki öncesi portföyle geçen 4 trader sonraki lab +%2,8 (n36) vs kalan 27 trader −%0,06 (n379): küçük örnek.

## 21 Ekim 2026 20:50 — görsel yenileme ve panel düzeni
- Karakterler (`izo.insan`): beden (ince/normal/geniş), boy (kısa/normal/uzun), desen (kapüşonlu, logo, çizgili, kareli,
  ceket, yelek), aksesuar (fötr şapka, küpe, kolye). Yürüyüş zıplamasız: gövde sabit, ayaklar sırayla öne (öndeki 2 px
  aşağı), kollar ters salınır. Trader görünümleri taraf başına 24 farklı birleşim; personele de farklı beden/kıyafet.
  Panel ofisi 24 fps (eskiden 12: yürüyüş kesik görünüyordu).
- Mobilya: `_pc` bilgisayar türleri (tek/çift monitör, laptop, iMac, geniş ekran), koltuk türleri (ofis, file sırt, oyuncu,
  tabure), yeni masa renkleri; trader odalarında her koltuk/masa farklı (SPOT_/KAL_MASALAR, _KOLTUK).
- Dış mekân (`izo.dis_ciz` → web/izo_dis.png, DX/DY payı): çim, kaldırım, binanın arkasında/solunda ağaçlar, önde alçak
  çiçek tarhı/çalı/bank/lamba/çeşme (işlem alanını kapatmaz), girişte otopark: patronun sarı Lamborghini'si + PATRON tabelası
  + personel arabaları. Panel binanın arkasına çizer, Telegram sahneleri kenarlara.
- Panel: canlı akış kaldırıldı; Genel ekranı (1) spot+kaldıraç tek ekrana sığar (açık işlem listesi blok içinde kayar).
  Üst menü: 1 Genel · 2 Spot · 3 Kaldıraç · 4 Spot trader · 5 Kaldıraç trader · 6 Lab · 7 Keşif · 8 Finans · 9 Kurallar ·
  0 Ofis tam ekran (Esc geri). Yeni Keşif sayfası (`odalar.kesif_verisi`): kohort ↔ kontrol ↔ havuz, karar, haftalık çubuklar.
- Yama betikleri: araclar/yama_insan.py, yama_mobilya.py, yama_dis.py, yama_panel.py (bir kez çalıştırıldı).

## 21 Ekim 2026 21:15 — mimari yeniden tasarım (araclar/yama_mimari.py, yama_site.py, yama_mimari_js.py)
- Kat planı gerçek ofis mantığıyla: arka pencere duvarında farklı derinlikte odalar (makam köşe ofis + iç kapıyla
  sekreterlik, finans, haberleşme, masif duvarlı sunucu/denetim ve arşiv), köşede kaldıraç trading masası; sol kanatta
  spot trading masası + spot açık ofisi (karşılıklı 4'lü masa grupları, dinlenme köşesi); orta çekirdekte cam lablar,
  açık mutfak/kafe, ortak çalışma alanı, cam toplantı odaları, WC; sağ kanatta kaldıraç açık ofisi; ön cephede lobi +
  resepsiyon (ETRE logo panosu) + depo. Giriş GIRIS=(43,33). Koridorlar odalardan arta kalan alan (ZEMIN 'koridor').
  Duvarlar artık geometriden üretilir (DUVAR_TUR cam|duvar, KAPILAR); kenar = [yon, k, i, tur], masif duvar d_x/d_y.
- Monitör yönü: kişi bize dönükse monitörün koyu ARKASI, kişi sırtı bize dönükse ekranın ÖNÜ + içerik (mum, çizgi, ısı
  haritası, kod, tablo, haber). Masalar masa_k_*/masa_kb_*/masa_trade1-3 (karşılıklı), koltuk_t_* (sırtı +gy, kişinin
  önünde çizilir). Kişi pozu 'arka_otur' (KARELER); personel 'yon', trader koltukları [x, y, yon].
- Duvar/ayaklı ekranlar her biri farklı içerik: ekran_mum/cizgi/isi/sayi/dunya/haber (+ _2 animasyon karesi).
- Site (gerçek ofis/otopark hava fotoğraflarına göre): ön cephede taş döşeli giriş meydanı (saksı, bank, bisiklet parkı),
  yaya yolu + zebra; aşağıda iki adalı otopark (karşılıklı sıralar, ağaçlı yeşil ayırıcı, sıra sonu adaları, engelli
  yerler, patronun Lambo'su girişe en yakın + PATRON tabelası), sağda çevre yolu, en altta ağaçlı cadde + ETRE tabelası;
  bina dibinde çalı şeridi, arka/yanlarda doğal ağaç kümeleri, arka sınırda çit, arka-sağda servis avlusu.
- Panel görüş kutusu: normal = bina + giriş meydanı (plan.gorus), 0 tuşu = + otopark ve cadde (plan.gorus_tam).

## 21 Ekim 2026 22:05 — zincirden cüzdan eşleştirme + yeni sanat tarzı
- `etre2/zincir/eslesme.py` (CuzdanEslesme, motor._akis'ten çağrılır): cüzdanı bilinmeyen spot aday/izlenen trader'ın
  FOMO alım/satım alarmı gelince o token için Helius imza listesi (yoğun tokenda 4 sayfaya kadar) + ±4 sn penceredeki
  işlemler /v0/transactions ile çözülür; aynı yönde işlem yapan cüzdanlar trader.param.cuzdan_aday'a yazılır; ≥2 farklı
  tokenda görünen ve tek önde olan cüzdan bağlanır (param.cuzdan_kaynak = zincir-eslesme). FOMO kredisi harcamaz.
  Ayar `eslesme.{acik, saatlik 120, min_puan 50}`. Canlı doğrulama (cüzdanı bilinen trader'lar): pencere bulunan 3/3
  alarmda doğru cüzdan aday listesinde (medyan 4 aday), yanlış karar 0. tests/test_eslesme.py (7).
- Sanat: karakterler izometrik hacimli kutulardan (kafa/gövde/kol/bacak, aydınlık-gölge yüzler, yüz detayları ön
  yüzde; tıknaz, büyük kafalı oran — kullanıcının gönderdiği izometrik karakter seti tarzı). Palet gerçekçi-renkli:
  arduvaz mavi-gri duvarlar, meşe parke, deri koltuklar, doğal halı ve çim tonları. Zemin gölgeleri ayrı katmanda
  (RGBA'ya doğrudan çizim pikseli saydam yapıp alttaki çimi gösteriyordu). Yedek: oturum scratchpad izo_yedek_*.py.
- 21 Eki 22:20: lobi logo panosu (izo.logo_pano, 4×1 karo) programın logosunu (pfont.logo) izometrik eğimle taşır;
  karakter ayak gölgesi konturdan ayrıldı (yumuşak, saydam, küçük) — eskiden çerçeveli halka gibi görünüyordu.
- 21 Eki 22:25 (kullanıcı isteği): patron dışında herkes kadın — personel ve trader'lar (trader_gorunum hepsi kadın),
  şık yazlık ofis kıyafetleri (askılı, elbise, etek, topuklu; insan(): kadin/askili/elbise/ruj). Erkek isimler kadın
  isimlerine çevrildi (sozler, bolumler, izo, ofis.js; ek uyumu korunarak): Meltem Hanım, Vildan, Hande Hanım, Tuğba,
  Asya, Kevser Abla, Hatice Abla, Rana, Nurcan, Bahar, Canan, Nazan, Dr. Emine. Betik: araclar/yama_kadin_ofis.py.

## 21 Ekim 2026 22:40 — 3D karakter motoru + patron flört sistemi
- `etre2/gorsel/karakter3d.py`: SDF modelli gerçek oranlı insan (bacak/etek/gövde/kol/el/baş/saç + kravat, ceket,
  kulaklık, şapka, kep, puro, tepsi, paspas), ofisin izometrik kamerasıyla ışın yürütme, 4 tonlu gölge, iç çizgi + dış
  kontur. izo.insan artık bunu kullanır (eski kutu karakter: insan_kutu). Kareler önbellekli: veri/karakter3d/S1|S2
  (SURUM değişirse yeniden çizilir). Toplu ön çizim: araclar/karakter3d_on.py (6 işçi, 1394 kare ~107 sn).
- Yakın çekim: sahne(olcek=2, kirp=...) kırpılan bölgeyi 2× çizer (mobilya büyütülür, insanlar 2× 3D, derinlik korunur);
  flort_resmi / kapi_resmi bunu kullanır.
- Flört: sozler/flort.py (FLORT 100 çift, KADIN_SOZ 40, CIKIS 15, GIRIS 15). Telegram: _flort_zamani (09–18, günde
  ~telegram.flort_gunluk, en az 20 dk ara; meta flort_sira/flort_i ile karışık tekrarsız döngü), /flort, /ofis balonlu,
  _cift_zamani (08:50 dünün çifti girer, 18:30 bugünün çifti çıkar; meta tg_cift_giris/tg_cift_cikis). Çift sırası
  izo.cift_sira (gündüz, masalı kadınlar), gün = izo.gun_no (JS gunNo aynı formül). Panel: patron rastgele kadınların
  masasına gider, akşam çiftiyle çıkar, sabah onunla gelir; kadınlar patrona laf atar.
- Görsel dosyaları atomik yazılır (iki üretici çakışıp dosya bozuyordu). Gözcü artık ayakta rolü.

## 21 Eki 22:48 — Odalar güvenli şekilde 10–20 (iki taraf)
- Tam üyelik aynı (5/5 canlı gölge toplamı > 0); `oda_max` 20, `oda_min` 10.
- Oda 10'un altındaysa boşluk **deneme koltuğu** ile dolar (yarım tutar). `kadro.deneme_test`: en az `deneme_n` canlı gölge (spot 3, kaldıraç 2), her sonuç +%30'la sınırlanınca toplam > 0, en az 2/3'ü kârlı. Son `oda_bosta_saat` içinde alım yapmış olmalı, spot'ta cüzdanı bilinmeli.
- Eski testsiz aday / izlenen ile dolgu **kaldırıldı**: şartı geçen yetmezse koltuk boş kalır.
- Deneme üye her lab sonucunda (`hafif`) ve her turda yeniden sınanır, şart bozulunca hemen adaya döner. 5/5 testi geçerse odaya yükselir. Üst üste 2 zarar kuralı deneme üyeler için de geçerli.
- `boyut.deneme_maks_oran` 0.25: açık deneme işlemlerinin toplam maliyeti kasanın %25'ini geçemez (`kasa.tutar(deneme=True)` → `deneme_tavani`).
- Canlı sonuç: spot 4 oda + 6 deneme, kaldıraç 7 oda + 3 deneme.
- 20'ye çıkmanın yolu yalnız kanıt: kaldıraçta lab gölge hızı (53 aktif adayın gölgesi yok), spot'ta cüzdan eşleşmesi (ör. espressodubbel 5/5 +%124, cüzdan yok).

## 21 Eki 23:15 — Genel denetim ve düzeltmeler
- **Yetim pozisyon (hata):** izlemeden çıkarılan (`cikarildi`) trader'ın sinyalleri `_zincir/_akis/_kal_olay`'da atılıyordu. Trader satsa da biz satmıyorduk; ör. DOPE: trader bakiyesi 0, bizde açık. Düzeltmeler:
  - `motor._izlenir`: açık pozisyonu olanın çıkış sinyali geçer.
  - `kadro._kapasite`: açık pozisyonlu trader çıkarılmaz.
- **Güvenlik ağı (spot):** `spot_masa.bakiye_mutabakat` her 10 dk çalışır. Ana pozisyonlar her turda, lab gölgeleri 30 dk'da bir trader'ın token bakiyesiyle karşılaştırılır; art arda 2 okumada 0 ise ayna tam satış yapılır. Okuma rpc2 üzerinden. DOPE 23:11'de bu yolla kapandı (+%4,1).
- **Güvenlik ağı (kaldıraç):** `motor.kal_mutabakat` her 5 dk çalışır. Ana ve lab pozisyonu trader'da yoksa ya da yön tersse (art arda 2 okuma, ≥4 dk) sentetik close üretilir. Neden: HL izleyici yeniden başlatmada ilk okumayı taban alıyor, olay üretmiyor.
- **Ölçüm (denetim anı):**
  - Spot lab'da cüzdanlı 77 açık gölgenin 27'sinde trader çoktan çıkmıştı.
  - Kaldıraç lab'da 180 gölgenin 14'ünde trader pozisyonu kapatmıştı. Bu gölgeler stop/süreyle kapanıp oda testine giriyordu.
- **Trader tavanı:** `boyut.trader_maks_oran` 0.25. Tek trader'ın açık işlemleri kasanın %25'ini geçemez; girişte ve kaldıraç eklemesinde uygulanır. 21 Eki'de 0x… tek başına 177 $ teminatla (kasanın %80'i) diğerlerini `maruziyet` ile tıkamıştı.
- **Sağlık:** `/api/saglik` → `eslesme` sayaçları eklendi. Eşleştirici 22:05'ten beri canlı, henüz kanıt birikmedi.
- **Sorun olmayanlar:**
  - #879 −%97: gerçek rug pull; 1 dk mumda 0,91 → 0,03.
  - FOMO zaman farkı −1…+3 sn; pencere ±4 sn doğru.
  - Açık kaldıraç ana pozisyonları HL ile 4/4 uyumlu.
  - WS kopmaları kendini topluyor.
- Canlı sonuç 23:24–23:38: kaldıraç lab 13 yetim gölge kapandı (trader_kapatti), spot lab 26 yetim gölgenin ana kolu kapandı. Eski lab test verisi bu kirlilikle oluştu; yeni sonuçlar temiz.

## 22 Eki — "ilk alım değil" atlaması düzeltildi
- Eski kural: son 24 saatte o tokendan önceki alım varsa atla. Trader tokendan TAM çıkıp yeniden girdiğinde (yeni işlem) atlanıyordu. 48 saatte 193 atlamanın dağılımı:
  - 82: tam çıkış sonrası yeni ilk alım;
  - 73: o yeni işlemin sonraki alımları;
  - 38: gerçek ek alım ya da önceki deneme.
- Yeni `motor._ilk_mi` (lab + ana ortak): pencere = max(24 saat, trader'ın son tam çıkışı [zincir satışı oran ≥ 0.98]); toz alım (< `min_trader_usd`) önceki alım sayılmaz.
- Geriye dönük: 193'ün 83'ü artık ilk alım. 5'i bizim 30 dk tekrar-giriş kuralına takılır, 78'i kopyalanmaya aday (diğer filtrelerden geçerse).
- Akış-only (cüzdansız) trader'da satış oranı bilinmediği için davranış değişmedi.

## 22 Eki 01:45 — Havuz genişletme
- **HL sıralaması (`hl/lider.py`):**
  - Şart: ay ve tüm zaman kârda, hafta zararda değil.
  - Skor: tavanlı ay/tüm/hafta ROI + kârlı pencere sayısı.
  - Genç hesap (tüm zaman hacmi ≤ 1,2 × aylık) skoru ×0,5.
  - İlk 300'ün 140'ı yeni hesap. İlk tur: 20 yeni izleme.
- **Kolscan (`kesif.kolscan`, 12 saatte bir):** KOL dizini + 1/7/30 gün liderlik, 389 cüzdan (bizde 0). Ad `isim·ks` (FOMO handle çakışmasın). İlk tur: 19 yeni (izleme kapasitesi sınırı).
- **Zincir izleme genişledi:** aday izleyici (Chainstack WS) 25 → ~165 cüzdan.
  - Yoklama (polling) denendi ve elendi: herkese açık RPC %92 429; Chainstack getSignaturesForAddress 403; Helius ücretsiz krediyi aşar.
  - Yavaş abonelik (`abone_paket` 1, 0,45 sn) ile 250/250 başarılı.
  - Düzeltmeler:
    - `max_queue=None`: abonelik sırasında okunmayan onaylar kuyruğu doldurup ping'leri bloke ediyordu.
    - Gürültü koruması: dakikada 30+ bildirim üreten cüzdan 6 saat dışarıda, bağlantı yenilenir. Bildirim 600/sn → ~1–20/sn.
    - Aday izleyicinin denetimi Helius'a yönlendi: Chainstack 403 veriyordu, denetim sessizce boştu. 3 saatte bir, en çok 60 cüzdan.
- **FOMO API:**
  - Çoklu anahtar (`anahtar.fomo_api_ek`). Toplam ~548 bin kredi; istek en çok kredisi olan anahtarla gider.
  - Akış gerçek zamanlı anahtarı seçer. Ücretsiz anahtar 7 gün gerçek zamanlı, sonra 15 sn gecikmeli; şu an gecikme 0.
  - Alarmda Solana `txHash` varsa cüzdan doğrudan imzacıdan bağlanır.
- `tests/test_havuz.py` (14).

## 22 Eki 08:20 — FOMO geçmişiyle hızlı puan + spot oda istikrarı
- **`kesif.fomo_gecmis`:**
  - Çalışma: 20 dk'da bir, turda 6 kişi, 7 günde bir tazelenir.
  - Kaynak: FOMO `/v2/users/{handle}/positions` (250 kredi) → kapanmış Solana token işlemleri. SOL, stabil, transfer ve 20 $ altı hariç.
  - Hesaplanan: `fg_n`, `fg_roi`, `fg_roi_kirpik` (en iyi işlem hariç), `fg_kazanma`, `fg_tutma_dk`.
  - Puana girişi:
    - `gecmis` = Helius `gecmis_roi`, yoksa `fg_roi_kirpik`;
    - `kazanma` = lab n<3 iken FOMO;
    - `tutma` = sinyalden yoksa FOMO.
  - Oda testi canlı kalır. İlk örnekler: gtsb (lab 3/3 kârlı) FOMO'da 12 işlemde −%31, kazanma %8; espressodubbel −%3,5, tutma 2 dk.
- **Spot açılış yokluğu (hata değil, istikrarsızlık):**
  - Son spot açılış 21 Eki 23:32.
  - 6 saatte oda/deneme'den gelen 18 kararsız alım sinyalinin hepsi trader henüz aday/izleniyorken gelmişti (doğru).
  - Asıl neden: 14 saatte 32 oda/deneme değişimi. 4 kanıtlanmış üye kayan aday eşiğiyle (50–80 arası otomatik) düşüyordu → deneme koltukları zincirleme değişiyordu.
  - Düzeltme: oda üyesi yalnız sabit taban `esik_min` (50) altında puanla düşer. Zarar / boş koltuk / daha iyisi kuralları aynı.
- **Kaldıraç:** hata yok.
  - 24 saatteki 41 açılışın 22'si 0x8d7d'den (dün 22:44'te art arda zararla çıktı).
  - Şu an 13 açık, 95 $ teminat (kasanın %43'ü), çift pozisyon yok, kopya gecikmesi 0 sn.

## 22 Eki 20:00 — Fiyat sıçrama koruması
- Neden: CHOO'ya tek okumada 1635,65$ yazıldı (gerçek ~0,0007$); lab `sure_yok` kolu +%2,6 milyon gösterdi. Aynı yol ana defter çıkışlarını da besliyor.
- `fiyat.Fiyat._makul`: son 10 dk içindeki kabul edilmiş fiyata göre 20 kattan büyük değişim (yukarı/aşağı) bekletilir; en az 3 sn sonraki bir okuma (bekleyenin 2 katı içinde) doğrularsa kabul. `dex()` ve `fiyatlar()` ikisi de süzülür; bekletilen fiyat `son`, `bilgi`, mum'a yazılmaz. Gerçek rug/pump bir okuma (~birkaç sn) gecikir.
- Sayaçlar `/api/saglik` → `fiyat.sicrama`, `fiyat.sicrama_dogru`. Test: `tests\test_fiyat.py` (14).

## 22 Eki 20:30 — Genel inceleme sonrası: 3 hata + seçim/puanlama yeniden ağırlıklama + havuz genişletme
- **Hatalar:**
  - CHOO sıçramasının bıraktığı 4 `lab_sonuc` satırı (sure_yok, +2,6M%) silindi. `ogrenme.kol_karsilastir`, `spot_lab.kol_ozet`,
    `odalar` lab özeti artık puanla aynı kırpmayı kullanır ([−1, 3]); tek uç okuma kol modelini yönetemez.
  - Art arda zarar kuralı `lab_*.art_arda_zarar_pct` (3): −%0…−%3 (ücret düzeyi) zarar sayılmaz. Neden: 0x8d7d 2 günde 10 kez oda↔aday
    (−%0, −%0 ile düşüyordu); 24 saatte 70 oda/deneme değişimi.
  - Gürültülü (bot) cüzdan listesi `meta.gurultu_{oda|aday}`'da kalıcı; tekrar edende süre 6 sa × 4^(k−1) (en çok 7 gün). Eskiden her
    yeniden başlatmada aynı 13 bota yeniden abone olunuyordu (4 dk'da 160 bin bildirim).
- **Seçim analizi (araç: scratchpad secim_analiz.py; param_gecmis anı → sonraki 48 sa canlı 'ana' gölge, Spearman):**
  - Spot (n=341 trader-an): `golge` **−0,26** (kısa pencere gölge ortalaması ters öngörüyor: üst çeyrek −2,4%, alt çeyrek +18,8%),
    `kazanma` **+0,34**, `tutarli` +0,19, `ivme` +0,13, `bagimsiz` +0,10, `siklik` −0,27, `tutma` −0,17, toplam `puan` −0,05.
    Sıklık bandı: 1–3 token/gün +3,5% (n=203), <1 −3,2%, 3–8 −0,8%, 8–20 −10,8%, 20+ −6,3%. Tutma: 5–30 dk −0,2%, 30–120 −6,3%, 120+ −9,8%.
  - Kaldıraç (n=380): hiçbir parametre güçlü değil; `dusus` +0,10, `tutarli` +0,07; `golge` −0,10, `ay_roi` 0. Geçmiş oynatma ↔ canlı gölge
    aynı trader'da **rho −0,44** (n=42): replay + olanların canlısı −2,1%, replay − olanların +1,8%.
  - Giriş testi alternatifleri (olay bazlı, örneklem dışı): spot'ta her ölçüt 2–16 olay (karar için az); kaldıraçta 'son5>0' −2,6%
    (n=18), hiçbir gölge-tabanlı filtre havuzu (n≥1: +1,9%) yenmedi → kısa iyi seri geri dönüyor.
- **Değişiklikler (hipotez olarak, ölçülecek):**
  - `puan.ONSEL`: spot golge 3→1, kazanma 0,8→2, tutarli 1,2→1,8, siklik 1→1,5, ivme 0,6→0,8, yakala 1,2→0,8, tutma 1→0,8;
    kaldıraç golge 3→1, dusus 1,2→2, tutarli 1,2→1,8, kazanma 0,8→1, ay_roi 1,2→0,8.
  - `siklik_puan`: 1–3/gün 1, 8/gün ~0,7, 20+/gün 0. `tutma_puan`: <2 dk 0, 5–30 dk 1, 240 dk 0,4.
  - Oda testi `puan.oda_testi`: son `test_n` (spot 8, kaldıraç 6) canlı gölgede kırpık (+%30) toplam > 0 **ve** kazanma ≥ %50 **ve**
    en iyi hariç > 0. Eski 'son 5 toplam > 0' kalktı. Deneme koltuğu şartı aynı.
  - Kaldıraç geçmiş oynatma (kaynak gecmis) puana da girmez (yalnız karne). `tests/test_gecmis.py` buna göre güncellendi.
  - Havuz: `lab_spot.izle_max` 500→800, `aday_max` 100→150, `ekle_tur` 40→60; `lab_kaldirac.izle_max` 500→700, `aday_max` 100→120;
    `eslesme.saatlik` 120→240. Spot'ta en büyük sızıntı: izlenen 519'un 276'sı cüzdansız (fomo-akis 300'ün 32'si cüzdanlı);
    espressodubbel 6/6 +23% ama odaya giremiyor → cüzdan eşleştirme bir sonraki iş.
  - Testler 213/213. İlk tur (20:26): kaldıraç 3 trader yeni 6'lık testi geçip odaya girdi.
- **Ölçüm planı:** 25 Eki'den sonra aynı araçla yeniden: yeni puanın rho'su > 0 mu, odaya giriş anından sonraki 48 sa havuzdan iyi mi.

## 22 Eki 20:35 — Spot cüzdan eşleştirmesi güçlendirildi (cüzdansız iyi trader odaya girebilsin)
- Sorun: 519 izlenen spot trader'ın 276'sı cüzdansız; 285 cüzdansızın 278'i hiç incelenmemişti (eski uygunluk: yalnız puan ≥ 50
  izlenen). 4 günde 4 eşleşme, hepsi 2-token kanıtıyla. espressodubbel (6/6, +%23) gibi lab'ın bulduğu trader odaya giremiyordu.
- `eslesme.uygun`: aday/oda/deneme her zaman; izlenen ise puan ≥ `min_puan` (45) **ya da** lab gölgesi iyi (≥2, ort > 0).
- **Tutar eşleşmesi:** alarm tutarı (positionValueUsd) ile penceredeki cüzdanın kotasyon tutarı %12 içinde tutuyorsa ve bu
  pencerede tek cüzdansa tek alarm yeter (güven 'tutar'). 2 farklı token kanıtı (güven 'cift') önceliklidir; iki ayrı cüzdan
  tutar tuttuysa çelişki → beklenir. Motor açılır açılmaz 3 yeni trader bu yolla bağlandı (1.489 / 1.507 / 2.812 $).
- **Geriye dönük tarama** (`eslesme.geriye`, 2 saatte bir, `geriye_tur` trader × son `geriye_gun` gün `geriye_alarm` alarm):
  günde 1–2 alarm üreten trader canlı yolda haftalarca beklerdi. İlk birikim için settings.json'da `geriye_tur` 20 (varsayılan 6);
  **1 gün sonra kaldırılmalı.**
- **Doğrulama:** zincirden eşleşmiş cüzdan için `motor._akis_yedek` akışın bildirdiği işlemi zincirde gördü mü diye
  `eslesme.dogrula` çağırır; art arda 3 (tutar) / 4 (cift) kaçırma ve hiç doğrulama yoksa cüzdan çözülür (trader cüzdansız kalır,
  oda/deneme'deyse adaya iner, uyarı olayı). `kadro._cuzdan_hazir`: tutar/cift ile bağlanan cüzdan en az 1 kez doğrulanmadan
  odaya/deneme koltuğuna alınmaz (22 Eki öncesi 4 bağlama çift kanıtlıydı, muaf).
- Sağlık: `/api/saglik` → eslesme {alarm, incelenen, bulunan, pencere_yok, butce, tutar, geriye, cozuldu}.
- Testler: tests/test_eslesme.py 15 (tutar_eslesen, karar güven, çelişki, öncelik).

## 22 Eki 21:00 — Spot işlem azlığı incelemesi; oda testi kırpması düzeltildi
- 48 saatte kopyalanabilir üyeden 170 alım sinyali → 14 açılış. 129'u `ilk_alim_degil` (çoğu 36Ci'nin ekleme alımları, tasarım
  gereği), 11 `bant_ust`, 6 `gec_sinyal`. Oda 5+3 üye; üyelerin çoğu günde 1,5–3 token (yeni puanlamanın tercihi) → az sinyal.
- Lab gölgesi: 243 trader/gün, 557 gölge/gün; ama **471 trader'dan yalnız 12'sinin ≥8 gölgesi var** (trader başına ~2 gölge/gün,
  kapasite temizliği 2 günde atıyordu). 20:26'daki test (kırpma +%30, kazanma ≥ %50, n 8) 1 trader geçiriyordu: memecoin profili
  (kazanma medyan %36, ort kayıp −%22, ort kazanç +%45) kırpma %30 ile matematiksel olarak geçemez. **Düzeltme:** `test_kirp_pct`
  100, `test_kazanma_oran` 0,4, `lab_spot.test_n` 6 (kaldıraç 6). Geçen: 3 trader (12 ≥6 gölgeliden).
- Bant: lab'da bant dışı açılan gölgeler (+%0,77, n 306) bant içindekilerden (−%2,44, n 119) kötü değil → `bant_ust_pct` 1'in
  koruma değeri görünmüyor (öneri: 3; `bant_alt_pct` 2 → 5). Gecikme: 3–20 sn gölgeler 0–3 sn'den iyi (+%8,4 / +%2,8 vs −%0,8),
  20–30 sn −%4,7 → `maks_gecikme_sn` 20 kalsın.
- FOMO'dan gelen cüzdanlar kısmen yanlış: copypros cüzdanı 7 günde 1 swap, alarm tokenlarının 0'ı; rasmr 0 swap; DanyloLive 7
  tokenın 3'ü (çoklu cüzdan). shillcapital doğru (5/5). Öneri: her kaynaktan cüzdan için zincir doğrulaması (akışın bildirdiği alım
  izlenen cüzdanda görünmeli) odaya giriş şartı; görünmeyen çözülsün → eşleştirme gerçek cüzdanı arasın.

## 22 Eki 21:15 — Bant 3/5 + her kaynaktan cüzdan için zincir doğrulaması (kullanıcı onayı)
- `spot.bant_ust_pct` 1→3, `bant_alt_pct` 2→5 (lab: bant dışı gölgeler bant içinden kötü değil; 72 sa'te 15 giriş engelleniyordu).
- `eslesme.dogrulanmis(t)`: cüzdan doğrulanmış = `cuzdan_dogrula.gordu ≥ 1` ya da cüzdandan yakalanmış zincir sinyali var
  (v1/Kolscan böyle geçer; bulununca gordu yazılır). `kadro._cuzdan_hazir` artık her kaynak için bunu ister: doğrulanmamış
  cüzdan odaya/deneme koltuğuna giremez.
- `eslesme.dogrula` her kaynak için çalışır (akış bildirdi, izlenen cüzdanda görünmedi → kaçırma; 3 tutar / 4 diğer, hiç
  doğrulama yoksa çözülür). Çözülen cüzdan aynı trader'a yeniden bağlanmaz (`cuzdan_coz_gecmis`); çözülünce eşleştirme ve
  geriye tarama hemen yeniden başlar.
- `eslesme.toplu_dogrula` (6 saatte bir, ilk 90 sn, `eslesme.toplu_n` 40): doğrulanmamış cüzdanlı trader'lar (7 günde ≥3 akış
  alarmı) için Helius adres işlemleri (son 100): alarm tokenlarından biri cüzdanda varsa doğrulanır, yoksa çözülür.
- `kesif._cuzdan_bagla` artık `param.cuzdan_ts` yazar (doğrulama sayacı bağlama öncesini saymaz).
- İlk tur (21:07): 39 cüzdana bakıldı, 36 doğrulandı (zincir sinyali ya da Helius'ta alarm tokenı), 4 çözüldü: copypros (oda → aday),
  kyroze, zeld, Spoily. Tutar eşleşmesiyle 21:05'te 3 trader daha bağlandı (toplam 9 bugün). Oda: 4 üye + 3 deneme, hepsi doğrulanmış.

## 22 Eki 23:26 — Sürüm 1 işlem hatası (zincir izleyici FOMO kullanıcılarını görmüyordu)
- Kök neden: `zincir/rpc.py` `tx()` getTransaction'ı `maxSupportedTransactionVersion: 0` ile istiyordu. FOMO uygulaması
  işlemleri **sürüm 1** (imzacılar: trader + FOMO aktarıcısı `AgmLJB…` ücreti öder; takas USDC ile) → RPC hata → 5×2 deneme
  boşa → işlem düşüyordu. Düzeltme: `maxSupportedTransactionVersion: 1` (ayrıştırıcı v1'i Helius ve Chainstack'te doğru okuyor).
- Etki (düzeltme öncesi 24 sa): cüzdanı kayıtlı **85 spot trader** yalnız akıştan duyuluyordu (oda: DanyloLive, shillcapital;
  deneme: ehvin, kch3n, casino847, JJVEGAS23, JBBaby31, CHATGPTPICKS, ToritOLuxor, 03692 …). Sonuçlar: alımlar 8 sn akış
  yedeğiyle ve fiyatsız; satışlar oransız → `_ilk_mi` tam çıkışı hiç görmedi → 24 sa içinde aynı tokena yeniden giriş hep
  `ilk_alim_degil` (örn. ehvin Kimchi 23:20, zincirde temiz yeni giriş); eşleştirici FOMO alarmlarını zincirde ayrıştıramıyordu
  (düşük eşleşme oranının büyük kısmı). Yanlış cüzdan çözme olmadı (çözmelerin hepsi Helius gelişmiş API yolundan).
- **Değerlendirme notu:** bu trader'ların 22 Eki 23:26 öncesi lab gölgeleri / oda testleri akış verisiyle (oransız satış) üretildi;
  10-25 karşılaştırmalarında 23:26 öncesi ve sonrası ayrı tutulmalı.
- Açık kalanlar: (1) akış-yalnız (cüzdansız deneme) trader'larda akış satışı tam çıkış sayılmıyor → `_ilk_mi` yeniden girişi
  engeller; (2) kaldıraç izleyici yalnız ana HL perp borsasını okuyor (`clearinghouseState` dex'siz) → HIP-3 (xyz:, para:) ve
  spot (@…) işlemleri görünmüyor; 22:30–23:30 arası 3 oda/deneme trader'ı yalnız bunlarda işlem yaptı.

## 23 Eki — akış tradeId ile yeniden giriş + puan göstergesi + kendi kârı
- `motor._ilk_mi(..., trade)`: akış alımı FOMO `tradeId` taşır (pozisyon ömrü numarası; 25 dk ölçümde ek alım 32/33 aynı
  numara, tam çıkış sonrası giriş yeni numara). Önceki sinyallerden farklı numaralı alım = önceki işlem kapanmış → yeni ilk alım.
  Akış satışında oran olmadığı için akış-yalnız trader'da tam çıkış hiç görülmüyordu (yeniden giriş hep `ilk_alim_degil`).
  Not: akış alımında `positionValueUsd` alım tutarı değil o anki toplam pozisyon değeri; satışta `realizedPnlUsd` birikimli.
- Panel "10 PARAMETRE" ham değeri 0–100 diye yuvarlıyordu (hep 0/1). `kadro` artık `param.s` (yüzdelik sıra) yazar; panel sırayı,
  altında ham değeri gösterir; değeri olmayan parametre "veri yok — puanda 35".
- P2 `kendi`: pnl yalnız akış satışında var; zincir trader'ında 0 yazılıyordu (198 trader) → artık bilinmiyor (None). Satışı zincir
  yakaladıysa akıştaki `realizedPnlUsd` zincir satış sinyaline yazılır (`motor._akis_yedek`).

## 23 Eki 19:00 — Spot lab eski fiyat (sahte kâr) + panel donması
- **Spot lab ölçüm hatası:** lab girişi 30 sn önbellek / DexScreener fiyatı kullanıyordu; pump'ta eski (düşük) fiyat → 3 günde
  gölgelerin ~%33'ü trader'ın fiyatından medyan %15 (p10 %54) UCUZA "girdi" → sahte kâr (+%20,6 medyan, %72 kazanma).
  Bant üstü gerçekten kötü (+3–10%: −8 medyan; +10–30%: −21; >30%: −37) → `bant_ust` 3 doğru. Ana masa taze Jupiter teklifi
  kullanır (etkilenmedi); kaldıraç lab temiz (kayma medyan %0,004).
- Düzeltme (`spot/lab.py`): giriş fiyatı taze okunur ve trader fiyatının altına inmez (`taban`); bant bu fiyatla. Geçmiş:
  `araclar/bayat_golge_isaretle.py` → 405 pozisyon (18 açık) / 3899 kol sonucu `kol||':bayat:gec'` (her yerde hariç; geri alma
  listesi `veri/bayat_golge_23eki.json`); açıklar `durum_json.bayat` ile kapanınca öyle yazılır. −5..0% aralığında artık bir
  yanlılık kalmış olabilir.
- **Etkisi:** oda testini temizlik öncesi geçen 6 spot oda üyesinden temiz veriyle yalnız 1'i geçiyor (dov 7); gr3g +610→+34%,
  crayohla +102→−20%, LYON1 +388→+122% (n3). Oda üyeleri test bozulunca otomatik düşmez (yalnız puan/art arda zarar) → karar kullanıcıda.
- **10-25 notu:** 22 Eki seçim analizi (golge rho −0,26 → ONSEL yeniden ağırlıklama, "iyi seri geri döner") bu kirli veriyle
  yapıldı; temiz veriyle yeniden ölçülmeli.
- **Panel donması:** küçültülen/tepsiye gizlenen WebView2'de `document.hidden` değişmiyordu → 24 fps ofis + 4 sn yenilemeler
  günlerce arka planda (çizim süreci 2 günde 402 MB, ~16 bin sn CPU). Ayrıca her 4 sn sol panel grafik tuvalleri yeniden
  yaratılıyordu ve istek zaman aşımı/tekil döngü yoktu. Düzeltme: EtreV2.pyw küçültme/gizleme/geri açmayı `Gorunurluk.ayarla`
  ile bildirir (ölçüm: 30 sn'de WebView CPU 5,5 sn → 0,12 sn), tuval korunur, `API.al` 20 sn zaman aşımı, `_dongu` tekil,
  `/api/durum` 181→83 KB (kullanılmayan 7 günlük `seri` kaldırıldı, `seri_tum` 60 sn önbellek), ofis açık sayısı ucuz sorgu.
- Açık: motor olay döngüsünde ara sıra 2–3 sn takılma (10 dk'da 2 kez, yeniden başlatmalar dışında); kaynağı bulunmadı.
- 19:40 ek: `run_js` closing işleyicisinin içinden çağrılınca pencere KİLİTLENDİ (tepsiye gizle -> arayüz asılı) → bildirim ayrı
  iş parçacığından. Tepside tarayıcı document.hidden=false görüyor → ofis gizliyken requestAnimationFrame istemez (1 sn bekler).
  Sayfa yeniden yüklenince son durum yeniden bildirilir (`events.loaded`). Ölçüm (WebView CPU / 20 sn): görünür 8–10 sn,
  küçük 0,3, tepside 0,33, tepside+yenileme 0,7; arayüz her adımda yanıt verdi. Not: görünürken 24 fps ofis tek çekirdeğin
  ~%40–50'si (sabit yük, birikmiyor); gerekirse fps düşürülebilir. Uygulama yeniden başlatılırken eski WebView kapanmadan
  yenisi açılırsa `veri/pencere` kilitli kalıp pencere boş açılabiliyor (kur/kısayol bunu yapmıyor; elle yeniden başlatmada beklenmeli).
- Spot oda (19:30, temiz veri): 8 üyeden 7'si oda testini geçmiyor (yalnız dov 7), hepsi puan ≥ 50 olduğu için kurallarla odada kalır.

## 24 Eki 04:23 — Spot oda temiz veriyle yeniden seçildi (kullanıcı) + panel çekme yolu
- Yeni tek seferlik komut: meta `{taraf}_oda_yeniden_sec` = 1 → kadro turunda oda testini geçmeyen oda üyesi adaya (`Kadro._yeniden_sec`).
  Uygulandı: spot odanın 5 üyesinin hepsi düştü (… −18%, LYON1 n4, gr3g en iyi hariç ≤0, blkwe −75%, Robot_guy −86%);
  açık işlemleri yoktu. Temiz veriyle tam testi geçen aday yok → oda 0; gevşek deneme kuralıyla deneme 16 → 19 (unipica dahil).
- Panel bellek deneyi (WebView2 DevTools, 10'ar dk): normal +2,5 MB/dk; veri yenileme kapalı → sabit (ve 32 MB geri verildi);
  animasyon kapalı → yine artış; yalnız çizim (veri çekmeden) → sabit. Büyüme veri çekme yolunda; sayfa hiç boşta kalmadığı için
  çöp birikip toplu temizlenmesi uzun açık pencerede takılmaya uygun. Düzeltme: kasa serisi yalnız değişince (`?seri=` damgası)
  → `/api/durum` 4 sn'de 83 KB → 9 KB.

## 24 Eki 05:00 — Puan ↔ sonuç analizi (walk-forward) + öğrenme düzeltmesi
- Araçlar: `araclar/puan_analiz.py [spot|kaldirac] --cakismasiz [--kirp3]`, `araclar/oda_testi_analiz.py [--kirp3]`.
  17 param_gecmis anı/taraf; her anın puanı -> bir sonraki ana kadar (~6 sa, çakışmasız) temiz lab gölgeleri; spot gölge
  parametreleri temiz veriden yeniden hesaplanır. Kazanç +%50 ve +%300 kırpmayla aynı sonuç.
- Bulgu: kayıtlı puan sonraki sonucu öngörmüyor (spot rho −0,03, kaldıraç +0,03; en iyi 20 ≈ havuz, GA sıfırı içeriyor).
  Ana defter: rho(puan, sonuç) spot −0,05 (n 99), kaldıraç −0,02 (n 167). Tek parametrelerde güvenilir sinyal yok; ipuçları:
  kaldıraç tutarli (+1,6 pt, GA −0,2..+3,5), tutma (+1,5), siklik negatif; spot gecmis negatif (−8,5 pt, n küçük).
  İlk yarıda seçilen ağırlıklar ikinci yarıda tutmuyor (aşırı uyum işareti; yarılar v1 ve lab düzeltmesini de kesiyor).
  Ölçülebilen: |rho| > ~0,1 etkiler yok; daha küçükleri dışlanamaz. Spot oda testini temiz veriyle geçen hiç örnek yok.
- Hata: `ogrenme.agirlik_ogren` spot'ta kirli param anlarıyla öğreniyordu (10-23 03:00 öğrenilen ağırlık %50 harmanlanıyordu).
  Düzeltme: spot anları SPOT_LAB_TEMIZ_TS (23 Eki 19:04) öncesi atlanır; yeniden çalıştırıldı -> "veri az", ağırlık yok (saf ONSEL).
  Not: öğrenmenin kendi ileri testi de 48 sa çakışan pencereler kullanıyor (iyimser; 10-23'te 0,20 dedi, temiz ölçümde tutmadı).
- Bilgisayar donması (23 Eki 21:27 → 24 Eki 04:16 ve 04:44 iki Kernel-Power 41): bot değil — MuzikGorsel ffmpeg 12–17 GB sanal
  bellek + harici E: diskinde denetleyici/sayfalama hataları ve NTFS bozulması, GPU sürücüsü sıfırlaması (nvlddmkm 153).

## 24 Eki 05:40 — İşlem düzeyi sinyaller (trader yerine "hangi alım")
- `araclar/islem_sinyal_analiz.py`: 1.815 temiz spot gölge (sinyalli), iki zaman yarısı (sınır 10-22 12:08).
- Kırpma önemli: aynı havuz +%50 kırpmayla −5,7%, sistemin +%300 kırpmasıyla −1,3%; bant içi (kayma ≤ %3) +1,6% [−0,6, +3,8].
  Bant üstü kesin kötü (kayma ≥ %3: −19%, iki yarıda da). Tek başına anlamlı tutarlı farklar: düşük likidite (<30k) bant dışında kötü;
  küçük trader alımları (<300$) −7..−12% (+%50 kırpık).
- En güçlü aday: bant + likidite ≥ 30k + trader alımı ≥ 3.000$ -> +%300 kırpık +6,8% [GA +2,6, +11,5], iki yarı +8,2 / +3,2, n 404,
  kazanma %40 (+%50 kırpık ≈ 0 -> kenar kuyruktaki büyük kazançlardan). v1'de de "ikna = mutlak $" bulunmuştu (10-14).
  Uyarı: ~10 kombinasyon denendi (çoklu test) -> ileriye dönük, önceden yazılmış ölçütle sınanmalı. Token yaşı, konsensüs (başka
  izlenen trader aynı tokende) yardımcı değil. Kaynak (zincir/akış) trader popülasyonuyla karışık; tek başına yorumlanmaz.

## 24 Eki 05:30 — İLERİ TEST başladı: buyuk_alim_v1 (kullanıcı kararı; canlı kurallara dokunulmadı)
- Ölçütler önceden yazıldı ve donduruldu: `araclar/ileri_test_buyuk_alim.json` (bu commit = kayıt kanıtı). Pencere 24 Eki 05:30 – 31 Eki 05:30.
- A = bant (kayma ≤ %3) + likidite ≥ 30k + trader alımı ≥ 3000$; B = bant içindeki diğerleri. Sonuç [−1, +3] kırpık.
  Geçme: n(A) ≥ 100, ort(A) > 0, A−B farkı bootstrap GA95 alt > 0, A>B gün oranı ≥ 4/7. Erken karar yok; yetersiz veride bir kez +7 gün.
- Değerlendirme: `python araclar/ileri_test_buyuk_alim.py` (doğrulama: `--dogrula BAS BIT` geçmiş pencerede; 10-19..10-24'te
  analizi birebir üretti: A n404 +6,76%, fark +7,0 [+1,8, +12,3], gün 5/5 — bu karar değil, yalnız yöntem kontrolü).
- Risk: PC donmaları (MuzikGorsel ffmpeg + E: disk) lab'ı durdurursa pencerede veri boşluğu olur; n(A) ölçütü bunu yakalar.
- 24 Eki 05:30 panel bellek (seri yalnız değişince düzeltmesinden sonra, 40 dk, 2 dk'da bir): çizim süreci 52–85 MB arasında
  inip çıkıyor, sürekli artış yok (önce +2,5 MB/dk). Pencere sürenin ~yarısı küçüktü; görünür kalan dilimlerde de artış birikmedi.

## 24 Eki 05:45 — Aday kartı: "neden koltukta değil" (kullanıcı: 75 puanlı aday dışarıda, 35 puanlı deneme içeride)
- Neden: puan yalnız sıralama. Koltuk şartları: lab'a girişten (odadan/denemeden düşünce sıfırlanır) sonraki gölgeler (deneme ≥2,
  sınırlı toplam artı; oda son 6 tam test), son `oda_bosta_saat` (spot 24 / kal 72) içinde alım, spot'ta doğrulanmış cüzdan.
  Deneme koltuğu yapışkan (şart bozulmadıkça puanca daha iyisi gelse de kalır). 75 puanlı Roveryaps: 26 sa alım yok + girişten beri 0 gölge.
  Panel "gölge 4 işlem" 14 günlüğü (test penceresi öncesi dahil) gösteriyordu; açıklama "5 gölge" diyordu (test_n 6).
- `Kadro.koltuk_engeli(t)` (koltuk kuralıyla aynı sıra) + `/api/oda/*_oda` aday[].engel/test + kural; panel kalın satırda gösterir.
- Puana göre deneme değişimi EKLENMEDİ: puan sonraki sonucu öngörmüyor (24 Eki analizi).

## 24 Eki 06:00 — Genel ekran (sol) + Telegram durum kartı yeniden tasarım (kullanıcı)
- Panel `canli.js` Canli.blok + `stil.css` (.gb): kasa şeridi (kasa, SOL, başlangıçtan % ve $, grafik) · 8 ölçü (nakit, açık değer/
  teminat, açık K/Z, bugün, yatırılan, işlem başı, son 24 sa işlem+kazanma, oda) · açık işlemler tablosu (ana para/teminat · değer/
  büyüklük · K/Z $ · %; alt satır trader · süre · x / satılan, kaldıraçta liq uzaklığı) + yapışkan TOPLAM · son 6 kapanan (ana para ·
  K/Z $ · %, kendi içinde kayar). Rozetler: D deneme, AP ana para alındı, L/S kaldıraç.
- Veri (`durum.py`): açık spot pnl_usd/gelen_usd, kaldıraç pnl_usd/liq_uzak, kapanan maliyet_usd, `acik_ozet` toplamları; son_n 8.
- Telegram `gorsel/kart.py`: iki dar sütun yerine SPOT ve KALDIRAÇ alt alta tam genişlik, panelle aynı tablolar (10 açık + "N daha",
  toplam, 6 kapanan); gün sonu aynı iskelet. `pui`: grafik y etiketleri çakışınca seyrelir; yazı tipinde olmayan astral semboller atlanır.
- Grafik (panel `ortak.js`): küçük grafikte y/x etiketleri çakışmaz. Doğrulama: Edge headless 1936×1048 ekran görüntüsü.

## 24 Eki 06:20 — Panel: kaydırma yukarı atıyordu + ofis animasyonu maliyeti
- Sol panel 4 sn'de, oda sayfaları 8 sn'de innerHTML ile yeniden çiziliyor; iç listeler (açık işlemler, son kapanan, aday kadro)
  her seferinde başa dönüyordu → kaydırma konumu yeniden çizimde korunur (`canli.js` blok/liste, `uygulama.js` odaYenile).
- Görünmez Edge ölçümü (yeni kodla): sayfa CPU'sunun ~%85'i ofis animasyonu (20 sn'de 8,05 sn → animasyon durunca 1,19; panel
  yenilemesi de durunca 0,30). JS çizim süresi küçük (kare 0,1–0,5 ms); maliyet büyük tuvalin her karede basılması.
  Değişiklikler (`ofis.js`): sabit sahne ekran dışı tuvalde önbellek (kişiler + önlerine düşen parçalar karede), görüntü değişmediyse
  kare basılmaz (cizImzasi), üst sınır 24 → 12 kare/sn, puro dumanı 8 kare/sn, oturma kıpırtısı iki ortak fazda.
  Boşta çizilen kare: 24/sn → ~3,3/sn (10 sn'de 33). Gerçek (GPU'lu) pencerede görünürken ölçüm henüz yapılmadı.

## 24 Eki 06:40 — Veri panelleri sade tema (kullanıcı: piksel görünüm kaba, okunmuyor, az detay sığıyor; ofis piksel kalır)
- `stil.css` sonunda "SADE TEMA" bölümü: Segoe UI + sabit genişlikli rakam, 1 px nötr çizgi, kaydırılmış piksel gölge yok, başlıklar
  beyaz + sol renk şeridi; --px/--vt değişkenleri sans'a bağlandı (tüm piksel başlıklar kalktı). Logo ve ofis piksel.
- Sol sütun 410 → en çok 560 px; açık tablo +2 sütun (spot zirve/süre, kaldıraç giriş-son/liq; liq < %10 kırmızı), alt satır
  şimdi/dip kat; kapanan +2 sütun (süre, kapanış saati). Veri: _acik_spot zirve/dip. `ortak.js fiyatK` (kompakt fiyat).
- 24 Eki 06:55 çizgi grafikleri (kullanıcı): panel `ortak.js grafik` ve Telegram `pui.grafik` aynı dil — taban (%0) üstü yeşil,
  altı kırmızı çizgi + dolgu (sıfırda kırpılır), en yüksek/en düşük işaret ve etiket, son değer renkli kutuda, silik ızgara.
  Panelde fareyle inceleme: dikey çizgi + tarih/saat · % · kasa değeri. Yamalar: araclar/yama_grafik2.py, yama_grafik_pui.py.
- 24 Eki 07:00 Telegram görselleri sade (kullanıcı): `pui` araç seti — Segoe UI (kalın = semibold), piksel başlık yerine büyük
  harf kalın harf aralıklı yazı (`piksel()` imzası aynı), ince nötr çerçeve, kaydırılmış gölge yok, beyaz başlık bandı + sol renk
  şeridi, sağ etiket hap; palet panelle aynı. Durum kartı, bülten, gün sonu ve ofis görsel çerçeveleri birlikte geçti; ofis piksel
  sahneleri değişmedi. Yamalar: araclar/yama_pui_sade.py, yama_pui_sade2.py.

## 24 Eki 06:36 — FOMO haftalık/aylık liderlik takibi + havuz büyütme (kullanıcı)
- Zaten vardı: FOMO 7g/30g liderliği (ilk 150) ve HL liderliği izlemeye alınıyordu. HATA: liderlik turu çıkarılmış trader'ı adla()
  ile bulup atlıyordu -> kapasiteyle atılan liderlik trader'ı listede kalsa da hiç geri gelmiyordu (FOMO'dan 315'i kaybolmuştu);
  kapasite tahliyesi de gölgesi henüz birikmemiş liderlik trader'larını "zayıf" sayıp atıyordu (24 sa'te 267 çıkarma).
- Düzeltme (`araclar/yama_lider_takip.py`): param `lider.{7d,30d}` (sıra, pnlUsd, hacim, işlem, ts); listede olan çıkarılmış trader
  yeniden izlemeye (FOMO tur başı yeni+geri ≤ 60, eskiden 25; HL ilk 150'den tur başı ≤ 30); `Kadro._liderde`: son 3 günde FOMO
  liderliğinde ya da HL ilk 150'de görünen tahliye edilmez. Kapasite: lab_spot.izle_max 800 -> 1200, lab_kaldirac 700 -> 850 (settings).
- Not: liderlik (7–30 gün kâr) bir KAYNAK; öngörü gücü ölçülmedi (kısa vadeli performans taşınmıyordu). lider param'ı saklandığı
  için ~10-31'de "liderlik kaynaklı vs diğer" karşılaştırması yapılabilir.

## 24 Eki 06:55 — Sistem taraması (kullanıcı: hataları tara/düzelt, 10 optimizasyon/kod/görsel, 10 fikir)
- Hatalar (yama_tarama_hatalar.py): (1) param YARIŞI — kadro turu (iş parçacığı) eski kopyayla tüm param'ı eziyordu ->
  Kayit.param_guncelle (kilitli birleştirme); (2) FOMO akışı ve Kolscan çıkarılmışı bulup atlıyordu -> Kayit.geri_al (3 gün kapasite
  beklemesi korunur); (3) FOMO positionValueUsd ve realizedPnlUsd tradeId içinde BİRİKİMLİ -> artış yazılır (kendi kârı kat kat
  sayılıyordu: 2072+4883+7441 yerine 7441); (4) gerçek modda bakiye okunamazsa uyarı; (5) oda giriş nedeni gerçek önceki durum.
- Optimizasyon (yama_optimizasyon.py): ix_sinyal_alinan, ix_poz_sinyal; olay döngüsü bekçisi (>1 sn kilit -> yığın günlüğe; sağlıkta
  takilma/en_uzun); kalıcı zamanlama (meta dongu_son:* — FOMO/HL liderlik, Kolscan, Helius doğrulama, uzun GT yeniden başlatmada
  baştan çalışmaz; 184 yeniden başlatma görülmüştü); günlük bakım (mum > 14 g, param_gecmis > 45 g, PRAGMA optimize); oda önbelleği
  (4 sn, keşif 60 sn); lab fiyatı 3 sn birleştirme; spot masa sözlük budaması.
- Kod (yama_kod_iyilestirme.py + etre2/ileri_test.py): ileri test değerlendirmesi pakette; /trader koltuk engeli + liderlik; DB.sil();
  /api/saglik bekçi + son çalışma; dongu > 5 sn işi günlüğe; pui ölü içe aktarımlar; bant metni ayardan; testler (264).
- Görsel (yama_gorsel.py): Lab ileri test kartı, Türkçe çıkış nedenleri, liderlik rozeti, motor noktası ipucu, sekme başlığı kasa,
  ölçü ipuçları, açık işlem ton, neden renkleri, keşif LİDERLİK TAKİBİ, masa karar çubukları.
- Açık: kaldıraç HIP-3 (xyz:/para:) izlenmiyor (karar kullanıcıda); bekçi gerçek takılma yakalarsa kaynağa bakılacak.

## 24 Eki 07:05 — Tarama takibi
- HL liderlik geri alma hâlâ çalışmıyordu (günlük "0 yeniden"): eşleme yalnız aktif durumlar üzerinden yapılıyordu, çıkarılmış hiç
  bulunmuyor; ekle() bekleme no-op'u "yeni" sayılıp tur başı 60 kota boşa gidiyordu. Düzeltme: kimlik haritası TÜM kaldıraç
  trader'ları, param_guncelle + Kayit.geri_al (kapasite beklemesi korunur); test eklendi (test_akis 115). Bir sonraki HL turunda gözlenecek.
- Akış usd anlamı ~06:45'te değişti (birikimli -> artış). Ön kayıtlı ileri test ETKİLENMEZ: lab gölgesini yalnız "ilk" alımda açar,
  ilk alımda birikimli = artış.
- Bekçi yalnız açılış takılmaları yakaladı (içe aktarma, aiohttp SSL deposu ~1,6–2,1 sn, tek sefer). ssl.create_default_context ~25 ms:
  çalışma anı donma kaynağı değil. uzun.py:481/528 istemcileri elle çalıştırılan analiz komutlarında (motorda değil), dokunulmadı.
- Sekme başlığı "ETRE v2 · S … · K …" (pywebview başlığı aktarmıyor; önek yine de korunuyor).
- FOMO kredi: 3 anahtar 39 000 / 126 500 / 126 750 kalan (keşif eşiği 60 000, en yüksek anahtara bakar).
- Açık (küçük): eşleşme tutar karşılaştırması eklemelerde birikimli positionValueUsd kullanıyor; kadro dışı param_yaz yazanlar
  (eski önbellekten) p/s alanını nadiren ezebilir.
- Kalıcı zamanlama ikinci hata: hiç çalışmamış işin planı yazılmıyordu ve vadesi geçen iş yine max(ilk, …) bekliyordu -> 15 dk'dan sık
  yeniden başlatmada bakım (ilk=900) hiç çalışmadı. Düzeltme: ilk planda meta yazılır; vadesi geçmişse ilk/4 beklenir (kademeli).
  tests/test_zamanlama.py. İlk bakım ~07:20'de bekleniyor (günlükte "bakım:").
- Akış usd değişiminin CANLI etkisi: masa yalnız ilk alımla girer (boyut/ikna ilk alım tutarından) -> giriş ve boyut DEĞİŞMEDİ.
  Kadro puanındaki kendi kâr / alım hacmi artık doğru (eskiden ek alım ve kısmi satışlarda şişiyordu); 06:45 öncesi sinyaller
  birikimli kaldığı için pencere dolana dek (~7 g) karışık.
- Ölçüm (24 Eki öncesi lab, spot ana n10287, ort −%4,85): 4 saatlik dilimlerin HEPSİ negatif (en iyi 00–04 TSİ −%2,6, en kötü
  20–24 −%6,2) -> saat filtresi kenar yaratmaz. Eşli çıkış kolları (ana'ya fark): zirve30 −0,08, zirve50 +0,05, tp_zirve −0,03,
  tp_erken +0,32 [+0,10, +0,55], stop40 +0,42 [−0,16, +1,12], sure_yok −1,19, ana2x −0,79 -> çıkış ayarı kenar değil; sorun seçim/giriş.
- Kasa 07:05: spot −%4,2 (gerçekleşen −0,128 SOL / 106 işlem; 24 sa −0,059 SOL / 36), kaldıraç −%4,1 (gerçekleşen −6,88$ / 174;
  açık 12 poz. ~−3$; 24 sa −0,90$ / 70).

## 24 Eki 07:25 — 10 fikir geriye dönük ölçüldü + fikirler_v1 ön kaydı (kullanıcı: 3 hariç hepsi denensin)
- Veri: YALNIZ ileri test öncesi. Spot = arsiv v1 lab 9 788 gölge (10-13..10-19, 'cl' kolu, sinyal özellikleriyle), keşif/doğrulama
  medyan zamanla bölündü (10-17 12:52), token kümeli bootstrap; üçüncü kontrol v2 lab 10-19..10-24 (n1842). Kaldıraç = lab 'ana'
  9 855 (geçmiş oynatma 8 303 + v2 1 455); coin/yön hl_dolum'dan poz_id hash'i yeniden hesaplanarak eşlendi (9 482).
  Araçlar: araclar/fikir_analiz.py, araclar/fikir_kaldirac.py.
- SPOT (taban −%5,56): hiçbir kova POZİTİF değil. İki yarıda da tabanı geçenler (hepsi yine zararda): yaş >7 g −3,3, holder >3 420 −4,1,
  launchpad'siz −3,7, 5 dk alım/satım ≤0,345 −3,2. Kombinasyonlar keşif->doğrulamada bozuldu (aşırı uyum). v2'de tablo tersine:
  ≤30 dk token +%9 [−6, +26], konsensüs 4+ +%8 [−10, +26] (v1'de en kötüler) -> tutarsız. 1/2/6/8/9/10: kenar yok.
  Fikir 6: yalnız 27 cüzdan çifti / 6 küme; araç olarak değerli, sinyal değil. Fikir 10 (ısınma): tekdüze ilişki yok.
  Uyarı: v1'de "liq ≥30k & usd ≥3000" n74 −%7,0 (v2'de buyuk_alim A +%6,8) — ileri test kararında bu çelişki hatırlanmalı.
- KALDIRAÇ (taban +%0,33): fikir 4 (kaybedenin tersi) ÖLDÜ: ters ≈ −%0,6 [−3,7, +1,8], 18 trader. Fikir 5 iki aday:
  volatil rejim |BTC 4 sa| >%1: 1. yarı +1,54 / 2. yarı +0,61 / geçmiş +1,15 / v2 +0,47 (v2 yatay −0,90), trader kümeli [+0,4, +1,7];
  funding'e karşı: +3,28 / +1,51 (yalnız 10-15..10-19, hl_ctx), [+1,5, +3,5]; kalabalık tarafı −1,07.
- ÖN KAYIT araclar/ileri_test_fikirler.json (DONDURULDU) + araclar/ileri_test_fikirler.py; pencere 10-24 08:00 – 10-31 08:00.
  H1 volatil rejim (n≥80, ort>0, fark ≥1 puan, %90 alt >0), H2 funding karşı (n≥60, ort>0, %90 alt >0); spot E1–E4 yalnız izleme.
  Kaldıraç lab gölgesi artık durum_json.rejim {fnd, oi, btc} etiketi yazar (yalnız etiket; karar/sonuç değişmez). Canlı kurallar ve
  buyuk_alim_v1 değişmedi. Kuru çalıştırma (10-20..10-24): H1 fark +1,16 [−0,5, +2,9] — sınırda, karar pencereye kaldı.

## 24 Eki 07:50 — Ofis görseli v3 (10 geniş geliştirme) + görev çubuğu simgesi (kullanıcı)
1. Kamera: tekerlekle imlece doğru yakınlaşma (1–6x), sürükleyerek kaydırma, R sıfırla, +/− tuşları.
2. Odaya uçuş: odaya çift tık -> kamera yumuşakça o odaya yakınlaşır (çift tıkın 2. tıkı paneli/karneyi ikinci kez açmaz).
3. Canlı oda çipleri: masa "N açık · bugün ±K/Z", trader odası "n/max · deneme", finans "kasa $".
4. İşlem efektleri: açılış/kapanışta masadan yükselen etiket (yeşil/kırmızı/mavi) + tabanda yayılan halka.
5. Kademesiz gün ışığı: şafak turuncu → öğle nötr → akşam mor → gece lacivert (3 basamak yerine saat kesirli).
6. Gece ışıkları: 25 sokak lambası ışık havuzu + araba farları (izo.json dis.lambalar).
7. Cadde trafiği: iki şeritte rastgele aralıkla hareketli arabalar (8 renk × 2 yön sprite; sabit cadde arabaları kaldırıldı).
8. Patronun Lambo'su: patron gelince caddeden otoparka girip yerine park eder, giderken çıkar (rota doğrulandı: yol -> çıkış -> şerit -> park).
9. Bulut gölgeleri: gündüz yavaş kayan yumuşak gölgeler (bulut başına tek yol, koyu leke yok).
10. Kişi kartı + HUD: kişinin üstüne gelince ad/oda/puan (personelde unvan), trader'a tıklayınca karnesi; sol altta durum
    şeridi (saat, vardiya, spot/kaldıraç K/Z, açık, oda, İLERİ TEST GÜN x/7).
- Verim: statik önbellek anahtarından kamera çıkarıldı (kaydırırken eski önbellek dönüştürülür, 180 ms durunca yeniden üretilir);
  ortam animasyonları duman ile aynı ~8 kare/sn saatine bağlı, hiçbiri yoksa kare basılmaz.
- Not: caddedeki arabalar ve Lambo artık sabit dış resimde yok -> Telegram oda görsellerinde görünmez.
- Görev çubuğu: pencereye simge hiç verilmiyordu (WinForms pythonw.exe'ninkini alıyordu). EtreV2.pyw simge_ayarla(): bu sürecin
  "ETRE v2" penceresine simge.ico WM_SETICON (48 + 16). Uygulama yeniden başlatıldı, WM_GETICON ikisi de dolu.

## 24 Eki 08:15 — Ofis görseli v4: gerçekçi sabit sanat (kullanıcı: "görsel" = görünen tasarım; ağaçlar hareketsiz -> fotogerçekçi)
Hepsi üretim anında (izo.py + yeni etre2/gorsel/doku.py, numpy); panelde çalışma maliyeti yok. Işık her yerde sol-üstten.
1. 3B görünümlü ağaçlar (kullanıcı referansı: gerçekçi render izometrik ağaç): doku.agac_hd — dallanan konik gövde/dallar,
   küre kümelerine dizilmiş binlerce yaprak (Lambert ışık + iç derinlik + taç altı gölgesi), kümelerin koyu çekirdeği, çamda
   sarkık iğne katmanları, huşta beyaz kabuk. 4 tür × 8 varyant, 3× çözünürlük atlası izo_agac.png; panel yumuşatarak
   küçültür (yakınlaşınca piksellenmez), arka duvarların ardındakiler binadan önce, diğerleri sonra çizilir.
2. Uzun yumuşak ağaç gölgeleri (alçak güneş, sağa) + tüm dış nesnelerde bulanık yer gölgesi + bina dış cephe temas gölgesi.
3. Hacimli çit ve çalılar (aynı ışık modeli).
4. Çim: iri lekeler, biçme şeritleri, ince gren, seyrek kuru yama, tek tük çiçek.
5. Asfalt: gren + yama, çatlaklar, park yerlerinde yağ lekeleri, aşınmış yol boyası.
6. Kaldırım/meydan: yarım karo taşlar, taş başına ton, derz.
7. Arabalar: camda gökyüzü yansıması + çapraz parlama, gövdede ışık geçişi, gövde tonunda kontur (gölge elipsi konturlanmaz).
8. İç zemin: parke (kayık tahta, tahta tonu, uç derzi, damar), halı lifi, mermer/taş karo tonu + silik damar, vinil karo.
9. Pencereden düşen ışık havuzu (gündüz beyaz, akşam turuncu-uzun), duvar sıvası + alta doğru koyulaşan ışık, cam geçişi,
   duvar ve bölme dibi ortam gölgesi, yumuşak mobilya gölgeleri.
10. Atmosfer: uzak (üst) kısımda hava perspektifi pusu + kenar vinyeti.
- Dış resim artık WebP (PNG ~10 MB -> 1,5 MB): izo_dis.webp (web, ağaçsız) + izo_dis_tg.webp (Telegram, ağaçlar işlenmiş).
  aiohttp webp MIME bilmiyordu -> _onbelleksiz ara katmanı image/webp yazar. Üretim ~30 sn.
- Eski piksel ağaç/çalı: izo._agac_piksel / _cali_piksel (geri dönüş için).

## 24 Eki 08:25 — Ofis görseli v5: dış mekân nesneleri HD 3B (kullanıcı)
- etre2/gorsel/hd.py: araba (2 yön × 8 renk + Lambo; eğimli ön cam, gökyüzü yansıyan camlar, jantlı teker, far/stop, cila
  parlaması, yumuşak gölge), sokak lambası (metal silindir geçişi, LED başlık, ince uzun gölge), bank (dökme demir + aralıklı ahşap
  çıta), çeşme (taş havuz, dalgalı su, sütun + çanak, fıskiye yayları) — 6× çizilip 3×'e LANCZOS (pürüzsüz kenar), kontursuz.
- Tek HD atlas izo_hd.png (ağaçlar + bunlar, 53 parça); izo.json dis.hd_nesne = [çapa u, v, ad, ayna] derinlik sıralı (275:
  169 ağaç, 78 park arabası, 25 lamba, 2 bank, 1 çeşme). Caddedeki hareketli arabalar ve Lambo da HD atlastan çizilir (yoksa piksel).
- Giriş meydanına çeşme eklendi (iki bankın arası). Telegram sahnesi küçültülmüş kopyaları kullanır (izo_dis_tg.webp).

## 24 Eki 08:30 — Uygulama penceresi siyah ekran (kullanıcı)
- Belirti: pencere koyu/siyah; WebView çizim süreci ~19 MB (sayfa yüklü değil), panel 127.0.0.1:8800 ayakta. Sabah sunucu dosyaları
  değiştikçe motor birkaç kez yeniden başladı; panel kendini yenilerken sunucu kapalıysa sayfa bağlantı hatasında kalıyor ve kendini
  toparlayacak JS kalmıyordu (açılış ekranı da 'farklı kaynak' engeli yüzünden panele kendi geçemiyordu).
- Düzeltme: EtreV2.pyw sayfa_bekcisi — 45 sn sonra başlar, 15 sn'de bir evaluate_js ile sayfanın canlı olduğunu sorar (8 sn zaman
  aşımı: çöken çizim süreci); iki kez üst üste canlı değilse ve panel ayaktaysa load_url. Günlük: veri/kayit/pencere.log
  (sağlıklıyken boş). Sahte pencereyle sınandı: boş sayfa ve asılı çizim süreci ikisi de yeniden yüklendi. Uygulama yeniden
  başlatıldı: çizim süreci 163 MB + GPU süreci (sayfa yüklü), bekçi günlüğü boş.

## 24 Eki 08:45 — İç mekân HD: Spot Masası ÖRNEĞİ (kullanıcı: önce tek oda göster)
- etre2/gorsel/hd_ic.py (henüz panele BAĞLI DEĞİL, yalnız örnek): işlem masası (grafit tabla, çekmece, klavye/fare, kupa,
  3 monitör), ekran içerikleri ayrı doku -> ekran yüzüne afin oturtma (mum/çizgi/ısı/rakam + parıltı + cam yansıması), ters
  koltuk (file/kumaş, yıldız ayak), ayaklı büyük ekran (ışık halesi), sunucu dolabı (LED parıltısı, cam yansıması), su sebili
  (yarı saydam şişe), saksı bitkisi (ağaç yaprak motoru), oturan kişi sırttan (Lambert baş, saç stilleri, kulaklık), halı dokusu,
  gx=0 duvarı (sıva, süpürgelik, derinlikli pencere, jaluzi, denizlik, dip gölgesi).
- Önce/sonra görseli scratchpad/oda_ornek.png ile gösterildi. Kullanıcı onaylarsa: tüm mobilya + insan kareleri (yürüme/oturma/
  ön-arka) HD atlas, zemin/duvarlar HD, ofis.js iç nesneleri HD atlastan çizer.

## 24 Eki 09:45 — Ofis görseli v6: TÜM BİNA HD (kullanıcı: Spot Masası örneği onaylandı)
- izo.S HD modu (_HDK): _Ciz vekili 1×-piksel koordinatlarını ölçekler (mobilya kodu değişmedi); kutu/silindir/yaprak HD'de ışık
  geçişli 3B gölgeleme (yüz başına geçiş, sol ışıklı silindir, ışığa göre tonlu yaprak benekleri); logo yapistir(). HD geçişi 4×
  çizip 2×'e LANCZOS (HD_IC=2). Örnekteki özel çizimler (hd_ic: işlem masası, 6 renk ters koltuk, büyük ekranlar, sunucu, sebil,
  bitki) _hd_ozel ile doğrudan.
- İnsanlar: karakter3d HD modu (yumuşak Lambert, kontursuz, kapsama saydamlığı, S=2, ss=2); 85 görünüm × 17 poz = 1 433 kare,
  disk önbelleği veri/karakter3d/S2hd. 1× ve 2× (Telegram) kareler birebir aynı (sınandı).
- Zemin + duvar + pencere HD (zemin_ciz _HDK=2, dokular ölçekli): izo_zemin_{gun,aksam,gece}_hd.webp (~450 KB).
  HD atlas izo_atlas_hd.webp 4096×3028, 1 548 parça (1,4 MB). Telegram 1× yolları DEĞİŞMEDİ.
- Panel (ofis.js): parca() HD atlas varsa ondan yumuşatılarak; zemin o anki vaktin HD'si (tembel yükleme, diğerleri bırakılır);
  HD gelene dek 1× (boş ekran yok); hdSurum statik önbelleği yeniler.
- Sunucu görsel üretimi AYRI SÜREÇ (python -m etre2.gorsel.ofis): HD üretim motor iş parçacığında olay döngüsünü kilitlerdi.
  Paralel insan kareleri en fazla 3 işçi: 16 işçi 16 GB makinede belleği bitirdi (09:00 üretim hatası; canlı motor etkilenmedi,
  bir kez 1,4 sn döngü kilidi). İlk tam üretim 746 sn; kareler önbellekte olduğundan sonrakiler ~1–2 dk.

## 24 Eki 11:00 — Çizim düzeltmeleri (kullanıcı: üst üste binme, kaybolup gelme, bulanıklık, daha az yoran sistem) + pano + ölçüm
- KİRLİ BÖLGE yeniden birleştirme (ofis.js ciz): kişilerin kutularına kırpılır, orada yalnız-zemin önbelleği + o bölgeye değen
  sabit parçalar + kişiler derinlik sırasıyla BİR kez çizilir. Eski yol: tam önbelleğin üstüne "öndeki" parçalar ikinci kez
  çiziliyordu -> yarı saydam cam/gölge kişi geçerken koyulaşıp geri dönüyordu (kaybolup gelme); 1× kutularla HD parçalar
  kaçıyordu (üst üste binme). Kutular HD ölçüsünden; HD atlas gelince yeniden hesaplanır. Boyutsuz tuval koruması (drawImage hatası).
- Bulanıklık: en fazla yakınlaşma = HD atlasın keskin kaldığı ölçek (kMax = ic_hd / (tabanO·dpr)).
- Çift gölge: bina içi özel HD çizimlerde gömülü gölge kapalı (zemin zaten çiziyor) — hd.GOLGE_ACIK.
- Ölçüm (panel, döngü zamanlayıcıyla): ~10,5 kare/sn, kare başına 7,2 ms, tek çekirdeğin ~%7,6'sı, ~300 drawImage/kare.
- Büyük ekran içerikleri: dünya haritası, haber kanalı, kod editörü, tablo (önceden hepsi rakam tablosu).
- Reklam panosu (kullanıcı): otopark çıkışı kaldırım şeridinde 6×1 karo HD bilboard (ETRE v2 logo, TRADING OFFICE, parlayan
  yükseliş grafiği, altın çerçeve, spot lambalar + ışık konisi, çelik direk, bakım iskelesi); anıt tabela kaldırıldı, yerindeki 2 ağaç alındı.
- Eşleşme: akış alım tutarı ek alımda birikimli toplamdı -> motor._akis_alim_usd (artış) eşleşmeye de veriliyor.
- fikirler_v1 H1 KAYNAK SAPMASI (ölçülen büyüklük aynı): arsiv hl_mum canlıda güncellenmiyordu (son 07:15) -> H1 boş kalacaktı.
  Motor BTC serisini meta'da tutar (btc_seri, 5 dk, 8 sa), kaldıraç gölgesi rejim.btc4 etiketler; değerlendirici önce etiketi,
  sonra hl_mum, sonra gölgelerin btc serisini kullanır. Hacim düşük: 08:00–11:00 10 kaldıraç gölgesi -> n≥80 sınırda.
- İleri test ara (11:00): buyuk_alim_v1 A n7 ort +%39, B n81 −%10 (karar 10-31). Bakım 07:23 çalıştı. HL liderlik geri alma
  ilk kez ~12:56'da (6 sa aralık) gözlenecek.

## 24 Eki 11:10 — Makine kapanmaları (başka oturum teşhisi) + bu oturumun payı
- Kanal 4 oturumu: 23.10 21:21, 24.10 04:16/04:44/09:44/~10:40 ani kapanmalar (Kernel-Power 41), Resource-Exhaustion (ffmpeg
  12–17 GB), 08:54 python ~8,5 GB. O python yükü BU oturumun ilk HD üretimiydi (16 işçi, 09:00 MemoryError). Zaman çizelgesi o
  oturuma gönderildi; _cekirdek (kaynak.py) onların, dokunulmaz.
- Önlem: görsel üretim süreci BELOW_NORMAL öncelik (havuz devralır), en fazla 2 işçi. Kaynak yuvası API'si gelince uret_hd bağlanacak.

## 24 Eki 11:15 — 15 alanlık tarama, ALAN 1: spot masası ve para yolu (ALANLAR.md)
Plan: ALANLAR.md (15 alan, sırayla; her alan sonrası kullanıcı izni). Alan 1 dosyaları: spot/masa.py, kasa.py, sim.py,
zincir/yurutucu.py, zincir/jupiter.py, gercek.py. Düzeltmelerin çoğu gerçek mod yolunda (bugün sim, canlıda çalışmıyordu).
- KİRA İADESİ hiç çalışmıyordu: bos_hesaplari_kapat yalnız denemeden çağrılıyordu. Sim kirayı kapanışta geri sayar, gerçekte
  ATA açık kalırdı (~0,04 SOL işlemde ~%5). motor.kira_iade 30 dk'da bir (yalnız gerçek mod; açık/yarım/bekleyen mintler hariç).
- ÇİFT SATIŞ: gerçek satış belirsiz kalınca 3 sn sonra stop yeniden satıyordu -> token_yok -> 0 gelirle 'cuzdanda_yok', trader'a
  sahte −%100. _sat bekleyen_satis varken satmaz; satış göndermeden ÖNCE iz yazılır (çökme kurtarma).
- NAKİT AYIRMA: farklı token sinyalleri (teklif beklerken) ve uçuştaki/belirsiz gerçek alımlar nakit/maruziyet/deneme/trader
  tavanını birlikte aşabiliyordu; 'belirsiz' alım acik_var'da sayılmıyordu (aynı token iki kez). masa._ayri + kasa.tutar(bekleyen)
  + 'aciliyor' satırı planlanan maliyetle yazılır, iptalde NULL. Sim davranışı: tavanlar artık uçuştaki girişleri de sayar.
- YARIM KALAN İŞLEM: çökmede 'aciliyor' sonsuza kalıyordu (gerçek alımda token sahipsiz kalırdı). belirsiz_coz: 180 sn+ eski
  'aciliyor' -> tx_alim varsa belirsiz, yoksa iptal; numarasız bekleyen satış -> pozisyonun son tx_satim'i.
- Yürütücü mutabakatı onaylı ama okunamayan takası 'tamam' {not} yazıyordu -> satış 0 gelirle kapanırdı. Artık belirsiz kalır.
- Gerçek satışta ücret iki kez düşülüyordu (d.sol zaten net) -> brüt gelen + ücret (sim ile aynı). Sender bahşişi ücrete eklenir
  (önceden alımda kiraya karışıyordu). Gerçek dolumdan hemen sonra zincir bakiyesi tazelenir (60 sn boyunca kasa şişiyordu).
- Sim: fiyatsız satışta (fiyat_yok) geçici Jupiter hatası −%100 yazıyordu -> yalnız "rota yok" sıfır, geçicide sonraki tur.
- gercek._durum bakiye toleransı 0,02 SOL (tam 2 SOL yatırıp deneme yapan geçişi geçemiyordu).
- Takip: gönderimden sonra iptal (yeniden başlatma) / hata -> satış izi tx ile korunur, alım iptal değil belirsiz; kira_iade
  _kalici ile; okunamayan dolumda bir kez önem-3 uyarı. tests/test_spot_gercek.py 22 yeni test; toplam 293/293.
Değişmeyen / öneri (strateji ileri testleri 10-31'e kadar donuk): 48 sa'te 110 bant_ust atlaması vs 77 açılış; deneme
koltukları +%0,87 (n35) vs oda −%2,66 (n71); stop dolum medyanı x0,68 (eşik 0,70, gerçek v1 −%37,7 ile uyumlu);
ELON x0,01 stop = gerçek rug (fiyat iki tur arasında x0,11'e düştü).

## 24 Eki 11:30 — Tarama ALAN 2: kaldıraç masası ve Hyperliquid yürütme
Dosyalar: kaldirac/masa.py (yeniden yazıldı, davranış korunarak), hl/api.py, hl/borsa.py, hl/izle.py, kasa.py, motor.py.
- FUNDING FAZLA: son funding zamanı bellekteydi -> her motor yeniden başlatmada 1 saatlik funding fazladan (21–24 Eki 83 saatin
  23'ünde başlatma, ~%28 fazla). Artık pozisyon başına son işlenen saat başı (durum_json f_h), geçen saat başı kadar; eski açık
  pozisyonlar bu saatten başlatıldı (ücretsiz).
- HL TEK NET POZİSYON: aynı coinde ters yönlü ikinci pozisyon gerçekte açılamaz (hesapta neteşir, kapatma emirleri boşa düşer).
  Sim 48 sa'te 187 açılışın 16'sını böyle açmıştı -> 'ters_yon_acik' atlaması; aynı yönde mevcut kaldıraç kullanılır (sim+gerçek).
- Gerçek mod: kısmi IOC dolumunda teminat dolan boydan (giriş + ekleme); kısmi/dolmayan KAPATMA defteri kapatıyordu ya da hiç
  yeniden denenmiyordu -> 'kapat_bekle' ile 30 sn'de bir yeniden denenir, borsada pozisyon kalmadıysa emirsiz defter eşitlenir.
- Gerçek mod: likidasyon bizim yaklaşık fiyatımızla defterde kapanıyor, HL'de pozisyon açık kalıyordu -> hesap okunur, pozisyon
  duruyorsa piyasa emriyle kapatılır.
- Gerçek mod: ağ hatası (emir borsaya ulaşmış olabilir) 'iptal' yazıyordu -> 'belirsiz'; belirsiz_coz 60 sn'de bir kendi HL
  hesabı ile defteri karşılaştırır, fazla boyu benimser ya da iptal eder (yarım kalan 'aciliyor' da).
- Uçuştaki/belirsiz kaldıraç açılışları nakit ve maruziyet tavanında sayılır (kasa askida iki taraf).
- hl.mid: orta fiyatlar 120 sn'den eskiyse None (WS+REST düşükken eski fiyatla stop/giriş verilmesin).
- kal_mutabakat _kalici (ilk=420 iken sık başlatmada çalışmıyordu; 3 günde 125 sentetik kapanış = olay kaçırma yaygın).
- Ayrıca _azalt/_ekle bekleme sonrası pozisyonu yeniden okur (izle'nin durum_json yazımını ezmesin).
- Takip: gerçek EKLEME emrinin cevabı kaybolursa (ağ/yeniden başlatma) borsadaki fazla boy sahipsiz kalıyordu -> göndermeden önce
  ekle_bekle izi, belirsiz_coz hesap−defter farkını ekleme olarak işler; _kapat güncel durum_json'u okur (f_h geri alınmaz);
  panel çevirileri ters_yon_acik / belirsiz. Donmuş ileri testler (buyuk_alim_v1, fikirler_v1) yalnız LAB verisini okur -> etkilenmez.
- Sim'e etki: kaldıraç açılışlarının ~%9'u artık atlanır, funding ~%28 daha az yazılır -> 24 Eki 11:30 öncesi/sonrası kaldıraç ana
  defter sonuçları doğrudan karşılaştırılmaz.
- tests/test_kaldirac.py 20 test; toplam 313/313.
Gözlem / öneri: 48 sa'te 1 188 'ayna azaltma' kararı vs 80 açılış (trader emirleri parça parça doluyor; bek_az biriktirme
çalışıyor). Kendi HL hesabımızın defterle düzenli mutabakatı yok (yalnız trader tarafı) -> alan 11'de ele alınacak.
Ders: çok dosyalı düzenlemede yeni sabiti ÖNCE tanımla (api.py'de 9 sn'lik NameError, sonraki yeniden yüklemede düzeldi).

## 24 Eki 11:40 — Tarama ALAN 3: çıkış kuralları ve fiyat motoru
Dosyalar: kurallar.py, fiyat.py (+ spot/lab.py tek satır, motor.py budama kaydı).
- SAHTE LAB KÂRI (ana bulgu): GeckoTerminal boşluk mumları `token` parametresiz isteniyordu -> GT havuzun BASE tokenının fiyatını
  verir. Ters sıralı havuzlarda (ör. ORE/MINECAT) ORE'nin ~150$ fiyatı MINECAT mumu olarak yazıldı; lab boşluk oynatması bu mumlarla
  merdiven satışı yaptı (sonuçlar +%32 000 … +%25 800 000). Canlı doğrulandı: aynı havuz parametresiz 150,34$, token=mint ile
  0,00153$. Düzeltme: fiyat.gt_doldur token=mint + meta.base kontrolü + kendi örneğimizden (tam sayı v) 20x uzak dış mum yazılmaz.
  Kendi ölçtüğümüz 20x+ hareketler (POP, DESSA, rug'lar) gerçek; sıçrama koruması onları zaten iki okumayla doğruluyor.
- VERİ ONARIMI (araclar/gt_bozuk_isaretle.py, sonuca bakmayan kural: ömür içinde kendi örneğimizden >20x uzak GT mumu):
  530 bozuk GT mumu silindi (6 token), 18 spot lab gölgesi (1 açık) tüm kollarda ':gtbozuk:gec' (169 lab_sonuc satırı);
  geri alma listesi veri/gt_bozuk_24eki.json. Ana defter mum kullanmaz, etkilenmedi.
- DONMUŞ İLERİ TESTLERE ETKİSİ (girdi onarımı, ölçüt değişmedi — kullanıcıya soruldu: onarılmış veriyle sürdür ya da v2):
  buyuk_alim_v1 A n9 +%28,57 -> n8 −%5,36 · B n88 −%8,52 -> n86 −%15,70 · fark +37,1 [−7,3, +110,4] -> +10,3 [+0,3, +21,9].
  (Önceki notlardaki "A n7 +%39" bu kirden geliyordu.) fikirler_v1 spot keşif taban −%0,83 -> −%9,18, E4_likidite_30k +%45,6 -> −%17,9.
- kurallar._kademe: yalnız 1'den büyükler yüzde sayılıyordu -> spot sureli_kar [24, 1] (+%1) +%100 okunuyordu; artık hep yüzde.
  Etkisi ~0 (7 günde 24 sa+ yaşayan 2 lab gölgesi). bolumler tp_erken [12, 1] de aynı hatadaydı.
- fiyat.ondalik: hesap okunamazsa 6 ondalık varsayılıp KALICI yazılıyordu -> hata (masa 'token_okunamadi' atlar).
- dex fiyatı mumda iki kez sayılıyordu (v 2x); token sözlükleri sınırsızdı -> fiyat.buda saatte bir (24 sa görülmeyen).
- tests/test_fiyat_gt.py 9 test; toplam 322/322.

## 24 Eki 11:45 — İLERİ TEST v2 (kullanıcı kararı: "İleri testler için v2 aç, yeni pencere bugünden başlasın")
- buyuk_alim_v2 (araclar/ileri_test_buyuk_alim_v2.json) ve fikirler_v2 (araclar/ileri_test_fikirler_v2.json): ölçütler v1 ile
  AYNI, pencere 2026-10-24 12:00 – 10-31 12:00 TSİ; pencere başlamadan git'e işlendi. Neden: v1 verisi GT yanlış-token mumlarıyla
  kirlenmişti (alan 3). v1 dosyaları arşiv, değişmedi; değerlendiriciler varsayılan v2, `--v1` ile arşiv. Panel (etre2/ileri_test.py) v2.

## 24 Eki 11:50 — Tarama ALAN 4: spot zincir sinyali (izleyici, ayrıştırma, RPC, cüzdan dosyaları)
- SIRA KARIŞMASI: her WS bildirimi ayrı görevdi; alımın getTransaction'ı geç dönünce satış önce işleniyordu (3 günde 23 kez,
  satış alımdan <2 dk sonra). Sonra gelen alım trader çıkmışken pozisyon açtırabilirdi. izleyici._isle cüzdan başı sıralı kilit.
- AÇILIŞTA DENETİM YOK: yeniden bağlanmada öncelikli denetim vardı, motor açılışında (kopma=0) yoktu; ilk periyodik denetim
  10 dk–3 sa sonra ve 3 dk'dan eski işlemleri 'görüldü' sayıyor -> yeniden başlatma anındaki satışlar kalıcı kaçabiliyordu
  (bakiye mutabakatı 10 dk'da yakalıyordu). Artık açılışta açık pozisyonlu trader'lar hemen denetlenir (tam denetim yok: bütçe).
- Ölçüldü, değişiklik gerekmedi: trader fiyatına karışan ağ ücreti + ATA kirası payı 17 örnekte medyan %0,02 (p90 %0,1);
  WS gecikmesi medyan 1,0 sn / p90 1,9 / p99 53 sn (n 6 023); 3 günde zincir-denetim yalnız 53 sinyal (WS iyi çalışıyor).
- tests/test_izleyici.py 4 test; toplam 326/326.
Cüzdan dosyaları (DPAPI) alan 11'de güvenlik açısından incelenecek.

## 24 Eki 12:20 — Tarama ALAN 5: FOMO akışı ve cüzdan eşleştirme
- PARAM YARIŞI: eşleştirme (ana iş parçacığı) trader param'ının TAMAMINI ve önbellekteki eski puanı param_yaz ile yazıyordu;
  kadro turu ayrı iş parçacığında aynı anda puan/param yazarsa biri ezilirdi. eslesme.py'deki 9 yazımın hepsi param_guncelle
  (yalnız değişen alanlar; Kayit.param_guncelle'ye `sil` eklendi). kesif._cuzdan_bagla da elindeki eski param kopyasını
  yazıyordu -> yalnız cuzdan_ts birleştirir. (kesif.py'deki diğer 6 param_yaz alan 7'de.)
- BOT KORUMASI: 'cift' (2 tokenda görünen) ya da 'tutar' kararı, her yeni tokenı aynı saniyede alan keskin nişancı botunu
  bağlayabilirdi (doğrulama da geçebilirdi: bot alarm tokenlarını gerçekten alıyor). 3+ başka trader'ın eşleştirme kanıtında
  görünen cüzdan bağlanmaz (bugün 8uwFMF… 6, YQ4NNe… 5 trader'da; şu an bağlı cüzdanlar arasında böylesi yok).
- FOMO akışı: bağlantı açık ama sunucu sessiz kalırsa sonsuza bekliyordu -> 10 dk hiç mesaj yoksa yeniden bağlanır (sayac 'sessiz').
- Ölçüm: zincirden eşleşen 41 cüzdan (34 'tutar', 3 'cift'), 24'ü doğrulanmış, 17'si henüz doğrulama bekliyor; çözülen 11.
  23 Eki 21:23 – 24 Eki 04:20 akış boşluğu = bilgisayar kapalıydı (gözetmen 04:20'de başladı), hata değil.
- tests/test_fomo_eslesme.py 6 test; toplam 332/332.

## 24 Eki 12:40 — Tarama ALAN 6: kadro, oda seçimi ve puan
- ODA GİR-ÇIK DÖNGÜSÜ: odaya giriş yalnız oda testine bakıyor, çıkış ise "puan < taban (esik_min 50)" -> testi geçen ama puanı
  50'nin altındaki trader her turda girip çıkıyordu (Putrick 23 Eki 06:58 / 07:43 / 08:28; 48 sa'te spot 25 oda girişi,
  şu an 1 üye). Giriş de aynı tabanı ister; panel 'neden koltukta değil' bunu söyler.
- EŞZAMANLI TUR: zamanlı kadro turu ve hizli_kadro ayrı iş parçacıklarında aynı anda tur çalıştırabiliyordu (aynı boş koltuğu
  ikisi doldurur). Kadro.tur yeniden girilmez (kilit, ikinci çağrı atlanır).
- İŞ PARÇACIĞI GÜVENLİĞİ: Kayit.yenile önbelleği temizleyip yeniden dolduruyordu; arada kadro turu get() ile None alıp
  çökebilirdi -> yeni sözlükler kurulup tek atamayla değişir. Kayit.durum (oku-yaz) kilit altında.
- puan.golge_ozet pozitif gün oranı kırpılmamış sonuçla hesaplanıyordu (tek sahte/uç sonuç günü artı gösterirdi) -> [-1, +3].
- _kapasite 'belirsiz' pozisyonu olan trader'ı da çıkarmaz.
- Ölçüm: koltuk süresi medyan 2,5 sa (n 95, 48 sa); spot 86 deneme girişi; deneme koltuğu çıkışlarının en sık nedeni "gerçek
  üyeye verildi" (26). ÖNERİ (strateji, değiştirmedim): puan sonraki sonucu öngörmüyor (rho ~0), yine de odadan atma ve
  "+3 puanla yer değiştirme" puana dayanıyor; deneme koltukları (+%0,87) odadan (−%2,66) iyi. İleri test (31 Eki) sonrası
  puan yerine yalnız gölge testine dayalı oda kuralı değerlendirilmeli.
- KAYAN EŞİK SIFIRLANIYORDU: aday eşiği (doluluğa göre 50–80 arasında kayar) yalnız bellekteydi; her motor yeniden başlatmada
  60'a dönüyor, 51–52 eşikle aday olanlar ilk turda düşüyordu (Robot_guy 24 Eki'de 3 kez aday↔izleniyor). Artık meta
  kadro_esik_{taraf}; ilk birkaç turda eski düzeyine iner (tur başı en çok 2 puan).
- tests/test_kadro.py 8 test; toplam 340/340.

## 24 Eki 13:20 — Tarama ALAN 7: keşif ve trader havuzu
- ESKİ KOPYA YAZIMI: keşif (Helius geçmişi, FOMO /positions, FOMO kullanıcı, HL doğrulama) ve uzun keşif trader param'ını
  ağ isteğini BEKLEDİKTEN sonra, istekten önce okudukları kopyayla ve eski puanla param_yaz ile tamamen yazıyordu -> arada
  kadro turunun (ayrı iş parçacığı) yazdığı puan ve parametreler siliniyordu (HL doğrulama trader başı 3–4 istek bekler).
  Hepsi param_guncelle / yeni Kayit.param_fark_yaz (yalnız değişen + silinen alanlar). Liderlikten eklenen trader ekle()
  kimlikle var olanı döndürürse param'ı artık ezilmiyor (birleşiyor). Projede param_yaz çağıran kalmadı.
- Ölçüm (24 sa): eklenen spot kolscan 204, fomo-akis 95, fomo-lider 36, uzun-gt 7; kaldıraç hl-lider 104. Kapasite 273 spot
  çıkardı, liderlikler 194'ünü geri aldı (tasarım: liderlikteki 3 gün korunur; her trader bir kez, döngü yok).
- Kaynak -> spot lab ana (3 gün, kırpık ort): fomo-lider-7d +%5,6 (n40), v1:oto-gt +%5,4 (n94), fomo-akis −%0,9 (n629),
  kolscan −%3,5 (n729), uzun-gt −%11,4 (n93). Kaldıraç hl-lider −%1,1 (n810), v1:hl −%0,3 (n330). ÖNERİ: uzun keşif kohortu
  ("haftadan haftaya tutarlı") şimdilik en kötü kaynak; 10-26 ön kayıtlı değerlendirmesinde bu not edilmeli.
- HL API: dakikada 378/900 ağırlık (797 trader); kaldıraç geçmiş doldurma bütçeyi zorlamıyor ama ürettiği veri artık yalnız
  karnede bilgi (puan/test dışı) — kapatılması (lab_kaldirac.gecmis_aktif) kullanıcı kararı.
- Not: _helius_gecmis ve fomo_gecmis_ozet yalnız KAPANMIŞ turları sayar (hiç satılmayan ölü tokenlar dışarıda -> kazanan
  yanlılığı); puan ağırlığı düşük (0,5) ve puan öngörmüyor, değiştirilmedi.
- tests/test_kesif_param.py 2 test; toplam 342/342.

## 24 Eki 13:35 — Tarama ALAN 8: lab, öğrenme ve ileri testler
- KALDIRAÇ LAB FUNDING: ana masadaki hatanın aynısı — 'son funding' bellekte, her yeniden başlatmada gölgelere bir saatlik
  funding fazladan. Artık gölge başı f_h (saat başı sayısı kadar); eski gölgeler bu saatten başlatıldı.
  DİKKAT: fikirler_v2 (pencere 12:00'de başladı) kaldıraç H1/H2 kaldıraç lab 'ana' sonucunu okur; 13:35'ten sonra funding
  maliyeti küçük ölçüde (~%28 daha az funding; funding r'nin küçük bir parçası) düzeldi. Ölçüt değişmedi; not olarak kayıtlı.
- GECE EĞİTİMİ: ogrenme.agirlik_ogren hedef değişkenine kaldıraç geçmiş oynatması (kaynak='gecmis', geçmiş tarihli
  açılışlar) karışıyordu (puandan/testten 22 Eki'de çıkarılmıştı). Filtre eklendi.
- SPOT LAB: 3 sa fiyatı gelmeyen gölge −%100 "fiyat_yok" kapanıyordu; DexScreener+Jupiter birlikte uzun kesilirse TÜM açık
  gölgeler sahte −%100 olurdu. Artık o turda hiçbir tokenın fiyatı gelmediyse kapatılmaz.
- ÖLÇÜM (lab ikizi ↔ ana defter, son 4 gün, aynı sinyal): spot n62 lab−ana medyan −2,2 puan (ort −5,9), çıkış nedeni 56/62
  aynı; kaldıraç n173 medyan +0,1 puan, 124/173 aynı. Spot lab ana masadan ~2 puan kötümser: maliyet modeli (50k likiditede
  2×%0,75+%0,4 ≈ %1,9) + girişin trader fiyatına tabanlanması (9/62). Lab kararları (oda testi, ileri testler) bu yüzden
  ihtiyatlı tarafta; değiştirilmedi (ileri test penceresi sürüyor).
- İleri test değerlendiricisi gözden geçirildi: v2 ölçütleri, bootstrap tohum, erken karar yasağı, açık A gölgesi beklemesi doğru.
- tests/test_lab.py 6 test; toplam 348/348.

## 24 Eki 13:35 — Tarama ALAN 9: motor, zamanlama ve süreç yönetimi
- MOTOR HİÇ DÜZGÜN KAPANMIYORDU: gözetmen Popen.terminate() kullanıyordu; Windows'ta bu TerminateProcess (SIGTERM işleyicisi
  çalışmaz) -> her kod değişikliğinde (günde 40–80) motor sert öldürülüyordu: kapat() çalışmıyor, bitmemiş dakikanın mumları
  kayboluyor, uçuştaki işlemler ortadan kesiliyordu. Artık gözetmen veri/motor_kapat.istek yazar, motor 1 sn içinde
  görevleri iptal edip kapat()'ı çalıştırır (mumların hepsi yazılır, iptal edilen görevler bitirilir); 20 sn'de kapanmazsa
  sert sonlandırma. Canlı doğrulandı: düzgün kapanış <1 sn, "Task was destroyed" uyarısı yok.
- GÖZETMEN YENİDEN BAŞLATILDI (13:29, pid 39140, WMI ile ayrık): yeni durdur/bekleme kodu ancak gözetmen yeniden başlayınca
  geçerliydi. Sıra: eski gözetmen durduruldu -> kapanış isteği (motor düzgün kapandı) -> yeni gözetmen motoru açtı.
- SAKİNLEŞME: kod değişikliğinden sonra 2 sn bekleyip başlatıyordu; çok dosyalı düzenlemede her dosya ayrı başlatma ve arada
  uyumsuz yarım hal (alan 2'deki 9 sn'lik NameError). Artık 8 sn yeni değişiklik olmayana dek (en çok 60 sn) bekler.
- gözetmen.log 13:31:38 "motor 20 sn içinde düzgün kapanmadı" satırı TEST çıktısıdır (tests/test_surec.py ilk çalıştırma;
  sonra test kaydı kapatıldı), gerçek motor değil.
- tests/test_surec.py 4 test; toplam 352/352.
Gözden geçirildi, sorun yok: dongu() hata yutma/sayma, _kalici zamanlama (alan 1–2'de kullanıma yayıldı), olay döngüsü bekçisi.

## 24 Eki 13:40 — Tarama ALAN 10: veri katmanı ve ayarlar
- YEDEK YOKTU: canlı veritabanı (etre2.db 144 MB: sinyal 143k, lab_sonuc 46k, pozisyon 4,5k) hiç yedeklenmiyordu; makinede ani
  kapanmalar (Kernel-Power 41) ve disk hataları yaşandı. DB.yedekle: SQLite yedekleme API'si (WAL'da yazımı durdurmaz) +
  PRAGMA quick_check, veri/yedek/etre2_YYYYMMDD.db, son 3 gün; motor 'yedek' görevi günde bir (_kalici). Sorun bulursa
  önem-3 uyarı. İlk yedek elle alındı: 1,9 sn, quick_check ok. arsiv.db (1,2 GB, v1 arşivi + eski mumlar) dahil edilmedi
  (v1'in tam yedeği EtreV1_Arsiv'de).
- GEÇİCİ AYAR KALMIŞTI: settings.json eslesme.geriye_tur = 20 (22 Eki ilk birikim için, "10-23 kaldır" notu) -> varsayılan 6.
- Gözden geçirildi, sorun yok: WAL + synchronous=NORMAL (ani kapanmada tutarlı, son işlemler kaybolabilir), iş parçacığı başı
  bağlantı, atomik settings yazımı, bilinmeyen ayar uyarısı, sıcak yükleme. Sıcak sorgular indeksli.
- Olay döngüsü takılmaları (en çok 2 sn, 44 kayıt) çoğu açılış anında; DB kaynaklı olanlar 1,1–1,4 sn (kadro iş parçacığıyla
  yazma kilidi beklemesi olabilir) — izlenecek, şimdilik kabul edilebilir.
- tests/test_veri.py 4 test; toplam 356/356.

## 24 Eki 14:05 — Tarama ALAN 11: güvenlik ve gerçek paraya hazırlık
- PANEL BAŞKA SİTEDEN TETİKLENEBİLİYORDU (CSRF): POST /api/* hiçbir köken/başlık denetimi yapmıyordu ve req.json() içerik
  türüne bakmıyor -> tarayıcıda açık herhangi bir sayfa düz metin POST ile /api/ana_cuzdan (çekim adresini değiştir),
  /api/cek (çekim iste), /api/gercek/* (gerçeğe geçiş adımları) çağırabilirdi. Ayrıca DNS yeniden bağlama ile panel verisi
  okunabilirdi. sunucu._guvenlik: Host yalnız 127.0.0.1/localhost; POST /api/* özel başlık X-Etre-Panel (tarayıcı başka
  kökenden ön-denetimsiz gönderemez) + Origin yerel. ortak.js başlığı gönderir. Canlı doğrulandı (curl: 403/400/403/403).
- TELEGRAM GRUBU: sohbet bir grup; gruptaki herkes /ayar ile anahtar.ana_cuzdan'ı (çekim adresi) ve genel.mod_* (gerçek
  para modu, sihirbazı ve ONAY'ı atlayarak) değiştirebiliyor, /cek isteyebiliyordu (konsey kullanıcı komutunu sınırsız
  uygular). Artık anahtar.* / genel.mod_* Telegram'dan hiç değişmez; /ayar /cek /devam telegram.yonetici listesine bağlı
  (liste boşsa yalnız iki taraf da sim iken serbest; gerçek modda liste ŞART). /dur herkese açık. Kayıt artık komutu
  gönderenin Telegram numarasını yazar ("gönderen ...") -> kullanıcı kendi numarasını telegram.yonetici'ye yazmalı.
- HESAP ↔ DEFTER (alan 2'den kalan): motor.hesap_mutabakat (10 dk, yalnız gerçek mod, yalnız uyarı): HL hesabında coin
  boyu defterden %2+ farklı; spot cüzdanda bizim aldığımız ama açık pozisyonu olmayan token (sahipsiz) ya da açık pozisyonun
  tokenı cüzdanda yok. Uçuştaki/belirsiz işlemler atlanır, spam tokenlar sayılmaz, aynı sorun 6 sa'te bir.
- SIRLAR: kayıt dosyalarında anahtar/token sızıntısı yok (tarandı). settings.json ve veri/ git dışı. ANCAK
  ../fomo-bot-paylasim/settings.json (paylaşım klasörü, 4 Eki) GÜNCEL Helius RPC, FOMO API, Telegram bot anahtarı ve sohbet
  numarasını düz metin içeriyor (22 Eki'de de not edilmişti) -> kullanıcıya soruldu: anahtarları sil + paylaşıldıysa yenile.
- Cüzdan anahtarları: DPAPI (yalnız bu Windows kullanıcısı çözer), panelde/kayıtta özel anahtar yok (disa_aktar yalnız
  açık çağrıyla). Gerçeğe geçiş sihirbazı ONAY metni ister.
- tests/test_guvenlik.py 15 test; toplam 371/371.

## 24 Eki 14:10 — Paylaşım klasörü anahtarları (kullanıcı kararı) + Tarama ALAN 12: Telegram
- ../fomo-bot-paylasim/settings.json: api_key, solana_rpc, telegram_token, telegram_chat_id boşaltıldı (geri kalanı aynı).
  Desen eşleştirmesi yanlışlıkla one_per_token'ı da boşalttı; özdeş arşiv kopyasından ("1") hemen geri yazıldı; arşivle
  fark yalnız 4 gizli alan. NOT: EtreV1_Arsiv/fomo-bot-paylasim/settings.json (yerel yedek) aynı anahtarları hâlâ içeriyor.
- BÜLTEN OLAYLARI KAYBOLUYORDU: foto ve yedek metin ikisi de gönderilemese de olaylar tg=1 işaretleniyordu (kayıtta 49 foto ağ
  hatası). Artık bekletilir, 30 sn–5 dk artan aralıkla 10 kez denenir.
- Foto altyazısında bozuk HTML görseli düşürüyordu (mesaj() gibi düz metne düşme yoktu) -> eklendi.
- Flört/sahne en az aralıkları bellekteydi (yeniden başlatma sıfırlıyordu) -> meta tg_son_flort / tg_son_sahne.
- AYAR HATASI (alan 10'da kaçmış, testteki ara sıra hatadan bulundu): Ayar.ayarla yazdıktan sonra dosya zaman damgası
  değişmediyse (aynı saat tiki) yeniden yüklemiyordu -> art arda iki ayar komutunda ikincisi bellekte uygulanmıyordu.
  Artık ayarla her zaman yeniden yükler. 200 art arda çift yazımda kayıp 0.
- Telegram kod düzeyinde: sohbet denetimi var, 409 (başka program aynı botu dinliyor) yönetiliyor, grup hız sınırı ~1/sn.
- tests/test_telegram.py 5 + test_veri 1 test; toplam 377/377 (test_spot_gercek 12/12 kararlı).

## 24 Eki 14:20 — Tarama ALAN 13: panel ve web sunucusu
- Canlı ölçüm (önbellekli istek 1–3 ms; ilk istek: cüzdan 5,4 sn (ağ, olay döngüsünü bloklamaz), lab_spot 0,44 sn ve keşif
  0,31 sn (iş parçacığında), durum 0,02 sn, akış 0,27 sn (panel artık istemiyor)). 9 sayfanın hepsi uygulama içi tarayıcıda
  açıldı, konsol hatası yok; panelin kendi POST'u geçiyor (400 "boş"), başlıksız POST 403 (alan 11 koruması).
- Önbellek sözlüğü (oda:kod:sorgu) sınırsız büyüyebilirdi -> 200 kaydı aşınca 5 dk'dan eskiler atılır.
- /api/trader/<sayı değil> 500 veriyordu -> 400.
- tests/test_guvenlik +2; toplam 379/379.

## 24 Eki 14:30 — Tarama ALAN 14: görsel motor
- İŞ PARÇACIĞI GÜVENLİĞİ: Telegram görselleri (5 dk durum kartı + ofis bandı, bülten, /ofis, patron/flört/kafe sahneleri,
  panel kart.png) ayrı iş parçacıklarında AYNI ANDA çizilebiliyor. izo._yukle ortak önbelleği anahtar anahtar dolduruyordu
  (öteki çizim yarım görüp KeyError) ve sunucu yeniden üretimden sonra önbelleği çizim sürerken temizliyordu; sahnedeki
  kişiler (_SON_KISI, /ofis balonlarının kime gideceği) ortak listeydi, eşzamanlı çizimde karışıyordu. Artık önbellek kilit
  altında bütün kurulur, her çizim kendi kopyasını kullanır (izo.onbellek_sifirla), kişiler her resmin im.info["kisiler"]'ında.
- Ölçüm: durum kartı 1,2 sn (iş parçacığında; o sırada motorun yanıt süresi en çok 30 ms), ofis üretimi ayrı süreçte 37–76 sn
  (09:38'deki 746 sn ilk HD üretimiydi), motor bellek 148 MB, panel WebView 121 MB, karakter önbelleği 13 MB. 08:45/09:00'daki
  2 üretim hatası bilinen MemoryError (16 işçi) — o gün düzeltildi (en çok 2 işçi, düşük öncelik), sonra hata yok.
- tests/test_gorsel.py 3 test (4 iş parçacığı + sürekli önbellek temizleme); toplam 382/382.

## 24 Eki 15:00 — Tarama ALAN 15: ajanlar, sözler, masaüstü uygulaması, kurulum, testler
- GÖZETMEN BEKÇİSİ YOKTU: EtreV2.pyw gözetmeni yalnız açılışta başlatıyordu; gözetmen çökerse/kapanırsa motor kod
  değişikliğinden sonra hiç kalkmaz, fark edilmezdi. Uygulama açıkken 60 sn'de bir 8801'e bakar, bakım dosyası yoksa
  yeniden başlatır (pencere.log). Çalışan uygulamada değil, uygulama bir sonraki açılışında devreye girer.
  (Bekçi denemesi pencere.log'a 3 sahte satır yazmıştı, silindi.)
- TEST KOŞUCUSU: tests/hepsi.py — 21 test dosyası ayrı süreçte + gözetmenin içe aktarma testi, tek tablo, çıkış kodu.
  Bugün: 21 dosya, 382 test, hepsi geçti.
- Konsey: ajan önerisi ancak ≥2 evet + %60 + SINIR içinde uygulanır; şimdiye dek 1 öneri (zirve50, reddedildi).
  NOT: SPOT_KOL_AYAR'da stop20/stop25/tp_zirve kollarının ayar karşılığı yok -> bu kollar kanıt üretse de ajan önermez
  (strateji kararı: kullanıcıya bırakıldı; ileri test penceresi sürerken otomatik kural değişikliği istenmez).
- Arşivci 3 günden eski mumları arsiv.db'ye taşır: 21–23 Eki'deki yanlış GT mumlarının bir kısmı arsiv.db'de kalmış olabilir
  (yalnız çevrimdışı analizleri etkiler; canlı lab ana veritabanındaki mumları kullanır).
- Kurulum (kur.py) ve sözler gözden geçirildi, sorun yok.

## 24 Eki 15:00 — 15 ALANLIK TARAMA BİTTİ (özet)
Alan 1–15 tamam (ALANLAR.md). En önemli düzeltmeler: gerçek mod para yolu (kira iadesi, çift satış, yarım işlem kurtarma,
ücret muhasebesi, HL kısmi dolum/likidasyon/belirsiz emir, hesap↔defter uyarısı), sahte lab kârı (GT yanlış token mumu ->
ileri test v2), funding yeniden başlatma fazlası (masa + lab), HL tek net pozisyon, oda gir-çık döngüleri ve eşik sıfırlanması,
param ezme yarışları (eşleştirme/keşif/uzun), motorun düzgün kapanmaması, veritabanı yedeği, panel CSRF ve Telegram grup
yetkisi, art arda ayar yazımı, Telegram bülten kaybı, eşzamanlı çizim. Testler 271 -> 382 (21 dosya, tests/hepsi.py).
Gerçek paraya geçmeden önce: telegram.yonetici'ye kullanıcının Telegram numarası; ileri test v2 sonucu (31 Eki 12:00);
oda kuralının puan yerine gölge testine dayanması kararı.
- 15:05 SAHİPSİZ MOTOR (son kontrol): gözetmen öldürülünce motoru yaşar; yeni gözetmenin motoru 8803 kilidinden çıkıyor,
  gözetmen bunu çöküş sayıp sonsuza dek deniyordu (sahipsiz motor eski kodla sürüyordu). calistir.baslat önce kilidi BAĞLAMAYI
  dener (bağlantı denemesi güvenilmez: motorun kilit soketi kabul etmez, kuyruk dolunca 'boş' görünüyordu — ilk canlı denemede
  böyle kaçtı, 5 boş yeniden başlatma oldu); doluysa düzgün kapanış ister, 25 sn'de kapanmazsa ikinci motor açmaz. Canlı:
  "sahipsiz motor bulundu" -> 1 sn'de düzgün kapanış -> tek motor (15:03). tests/test_surec +2. Gözetmen pid 36816.

### İleri test v2 penceresi (12:00'den sonra) içinde yapılan, lab verisini etkileyebilen değişiklikler (hepsi küçük)
- 12:20 eşleştirme bot koruması + FOMO sessizlik yeniden bağlanması (bazı trader'ların sinyal kaynağı/gecikmesi).
- 12:40 oda girişi puan tabanı, kayan eşik kalıcı (oda/deneme koltukları; lab gölgesi değil).
- 13:29–13:35 motorun düzgün kapanması + kapanışta mumların hepsi; spot lab fiyat kesintisi koruması.
- 13:35 kaldıraç lab funding saat başı (fikirler_v2 H1/H2 kaldıraç sonuçlarında funding ~%28 daha az).
- 13:40 eslesme.geriye_tur 20 -> 6 (daha az yeni cüzdan bağlanması).
Öneri: v2 sürsün — tarama bitti, başka değişiklik beklenmiyor; karar raporunda bu liste anılacak.
- 15:47 telegram.yonetici = ["<telegram-kimliği>"] (kullanıcı y_etreabc, /durum ile doğrulandı; settings.json). Artık /ayar /cek
  /devam yalnız bu numaradan (sim modda da); /dur herkese açık. Motor ayarı 2 sn içinde aldı.

## 24 Eki 16:05 — Kullanıcı kararları (açık kararlar turu)
- EtreV1_Arsiv/fomo-bot-paylasim/settings.json: 4 gizli alan boşaltıldı (artık paylaşım kopyasıyla birebir aynı).
  Paylaşım klasörü kimseye verilmemiş -> anahtar yenileme gerekmiyor.
- lab_kaldirac.gecmis_aktif = false (kaldıraç geçmiş doldurma kapalı; verisi puan/testte kullanılmıyordu).
- ODA KURALI GÖLGE TESTİNE GEÇTİ ("Şimdi"; araclar/yama_oda_golge.py, kadro._oda): giriş = aday/deneme/İZLENEN + oda testi
  (kırpık toplam > 0, kazanma ≥ eşik, en iyi hariç > 0) + aktif (+ spot doğrulanmış cüzdan); çıkış = güncel pencerede kırpık
  toplam ≤ 0 (puan tabanı kuralı kaldırıldı; boşta ve art arda zarar kuralları sürer); sıralama/yer değiştirme/tavan kırpık
  toplama göre, yer değiştirme için en zayıftan en az 10 puan iyi olmalı (ODA_DEGIS_FARK); deneme dolgusu ve kırpması
  sınırlı toplama göre. Puan artık yalnız aday havuzu ve izleme kapasitesi için. 12:40'taki "girişte puan tabanı" kalktı.
  Kuru çalıştırma (DB kopyası) = canlı ilk tur (16:05): spot oda 1 -> 0 (üye −%76,5 kırpıkla çıktı; temiz veride tam testi
  geçen spot trader şu an yok), deneme 20; kaldıraç oda 11 -> 17 (8 izlenen + 1 aday girdi, 2 çıktı), deneme 9 -> 3.
  Aynı veriyle ikinci turda 0 geçiş; canlıda 15 dk'da gir-çık 0. tests/test_kadro yeniden yazıldı (13 test); toplam 389/389.
- İLERİ TEST v2 ETKİSİ (16:05, küçük): oda üyeliği zincir izleme katmanını belirler (oda Helius WS, aday ikinci WS, diğerleri
  çoğunlukla FOMO akışı) -> odaya giren/çıkan trader'ların lab gölgelerinin sinyal gecikmesi/fiyatı biraz değişir;
  buyuk_alim_v2 / fikirler_v2 girdileri hafifçe kayar. Ölçüt değişmedi; değişiklik listesine eklendi.

## 24 Eki 16:40 — Trader seçimi denetimi + temizlik kuralları (kullanıcı)
- DENETİM: oda testi ileriye dönük ÖNGÖRMÜYOR (kaldıraç, 13 an × 48 sa ufuk, trader kümeli bootstrap): havuz −%1,29 (214
  trader), testi geçen −%1,61 (20), geçmeyen −%0,98 (33), +%10 üstüyle geçen −%2,24 (19) — aralıklar çakışık. Spot temiz
  veride (23 Eki 19:04 sonrası) 390 gölge, ort −%5,9; testi yalnız 2 trader geçmiş (yetersiz). Puan ve son-5 bulgusuyla aynı:
  seçim havuzu yenmiyor; havuzun kendisi maliyet sonrası eksi. Gerçek paraya geçiş için kenar işlem düzeyinde aranmalı
  (buyuk_alim_v2, 31 Eki).
- TEMİZLİK (kullanıcı onayı): lab_spot.scalper_dk ve lab_kaldirac.scalper_dk 2 -> 10 dk (bizim gecikmemizle kopyalanamaz),
  lab_kaldirac.oda_bosta_saat 72 -> 24, lab_spot.deneme_n 2 -> 3. Kod: koltuktaki üyenin boşta sayacı son ALIMDAN
  (koltuğa girişten değildi; 16:05'te 72 sa kuralıyla 26–65 sa işlemsiz girenler korunuyordu); hiç alımı görülmemişse girişten.
  İlk tur (16:50): 35 scalper elendi (14 kaldıraç, 21 spot; oda/deneme'den 0x…, 0x…, …), 10 spot
  deneme 2 gölgeyle oturduğu için düştü, 2 kaldıraç boşta üyesi çıktı. tests/test_kadro +1; toplam 390/390.
- 16:54 boşta sayacı düzeltmesinin ilk turu: kaldıraç odasından 4 işlemsiz üye çıktı (0x…, 0x…, 0x…,
  0x…), spot denemeden 2 (Mr. Frog, MonkeyDLuffyy22); 1 kaldıraç deneme şartı bozuldu. Son durum: kaldıraç oda 10 +
  deneme 3, spot deneme 7, spot oda 0. Gir-çık (3+ geçiş) 0.

## 24 Eki 17:30 — CARDS süreli stop (kullanıcı: "−%1'de nasıl süreli stop olabilir")
- Kural doğru çalıştı ama YANLIŞ FİYATLA: 4 sa süreli stop (−%5) tek bir düşük okumayla tetiklendi. CARDS o dakika ~0,313 $
  iken tek okuma 0,3004 $ geldi (x 0,936 ≤ 0,95); satış teklifi 0,3178 $'dan doldu -> gerçek x ~0,99, kural tetiklenmemeliydi.
  Bu tokenda mum içi okumalar ±%5–15 oynuyor (17:15'te 0,311–0,359). Ölçüm (ana defter): süreli stop dolumlarının 4/11'i karar
  fiyatından %3+ yukarıda (sahte tetik), stop dolumlarında p90 +%7,7.
- DÜZELTME: spot masa çıkış kuralı (izle) ya da stop (hizli) okumayla tetiklenince, kalanın Jupiter SATIŞ TEKLİFİNDEN x
  hesaplanıp kural yeniden değerlendirilir; teklif tetiklemiyorsa satılmaz (kayda yazılır); teklif alınamazsa okuma geçerli.
  Teklif fiyat etkisini de içerir (gerçekte alınacak para). Yalnız ana defter; lab değişmedi (ileri testler etkilenmez).
- tests/test_spot_gercek +3 (sahte düşük okuma stop'u tetiklemez; teklif de düşükse stop çalışır); toplam 393/393.

## 24 Eki 17:40 — Ofis görselini kapatma (kullanıcı: kaynak tasarrufu, sürekli açık görsel yorucu)
- Üst çubukta "Ofisi kapat / Ofisi aç" düğmesi + O tuşu (0 tuşu kapalıyken ofisi açar). Tercih pencerenin kendi
  localStorage'ında (etre_ofis) kalır; uygulama yeniden açılınca da geçerli. Aç/kapat sayfayı yeniler (açık oda ve kaydırma
  korunur) -> kapalıyken ofis kodu HİÇ başlamaz: izo atlas/zemin/HD görselleri (~7 MB dosya, çözülünce yüzlerce MB GPU/RAM)
  yüklenmez, kare döngüsü (görünürken tek çekirdeğin ~%7,6'sı), /api/ofis (5 sn) ve laf istekleri yok; sol panel tam genişlik
  (en çok 1180 px, ortalı). Odalara menüden (1–9) girilir. Telegram görselleri sunucuda üretilir: etkilenmez.
- Tarayıcıda denendi: kapalıyken ofis/izo isteği 0, konsol hatası yok; açınca eski hali. araclar/yama_ofis_kapat.py.
- 10-24 17:40 Ofis görseli kapatılabilir (kullanıcı): üst çubuk "Ofisi kapat/aç" + O tuşu, localStorage etre_ofis; kapalıyken ofis kodu hiç başlamaz (görsel/istek/kare döngüsü yok), Telegram etkilenmez.
- 10-24 17:50 Ofis kapalı = İNCE UZUN pencere: kapatırken sol panel genişliği localStorage etre_sol_gen'e yazılır; EtreV2.pyw pencere_duzeni durum değişince pencereyi o genişliğe × ekran yüksekliğine daraltıp sola yaslar, ofis açılınca ekranı kaplar. Dar modda üst çubuk iki satır. min_size 380×480.
- 10-24 19:00 EtreV2.pyw calisiyor(): connect_ex yerine bağlama denemesi (gözetmen kilidi bağlantı kabul etmiyor; bekçi her dakika boşuna yeni gözetmen başlatıyordu).
- 10-24 20:28 SPOT SÜRELİ KURAL GENİŞLETİLDİ (kullanıcı, ileri test v2 penceresi İÇİNDE): stop 6 sa −%25 / 12 sa −%20 / 18 sa −%15 / 24 sa −%10 (eski 1 sa −%20, 2 sa −%10, 4 sa −%5); kâr 12 sa +%10 / 24 sa +%5 / 36 sa +%3 / 48 sa +%1 (eski 6/12/18/24). Eski kural lab'da 'sure_eski' kolu. Uyarı: lab 7 g süre kuralı yok −%3,8 vs kısa kural −%1,7 (n2034) — sure_eski vs ana birkaç gün izlenmeli. araclar/yama_sureli_genis.py
- 10-25 00:50 SPOT KEŞİF ANALİZİ (kod değişikliği yok): (1) kalıcılık: trader'ın ilk yarı gölge ort -> ikinci yarı Spearman −0,05 (n273, çeyrekler hep ~−%10) — geçmiş gölge geleceği tahmin etmiyor; (2) kaynak 7g: hepsi eksi (kolscan −3,6, fomo-akis −1,9, oto-gt −5,1); fomo-lider-7d +5,8 n85 ama 3 işlem hariç −0,9, medyan −6,5, son 2 gün eksi; (3) '24 sa içinde ilk alan' +0,8 vs −4,3 ama medyan −8,7, en iyi %1 hariç −2,0, 6 günün 3'ünde ters; (4) gecmis_n (Helius) trader düzeyinde kümelenince sinyal yok; fg_* n21 sinyal yok. Bekleyen tek test: lider.7d/30d pnl/sıra (24 Eki'den beri saklanıyor) -> 26 Eki keşif incelemesinde.
- 10-25 00:40 HELIUS KOTASI DOLDU (24 Eki 22:33, 'max usage reached'): ana oda zincir izleyicisi 2 saat her 30 sn HTTP 429 ile reddedildi -> oda alımları zincirden kaçtı. Düzeltme (araclar/yama_helius_kota.py, tests/test_rpc_kota.py): Rpc.kota_dolu 1 sa; HTTP yedeğe, Bolusum ikinciye (Chainstack), oda WS Chainstack'e geçer; olay uyarısı günde bir. 00:38:48'den beri oda izleyici Chainstack'te bağlı. Kalıcı çözüm: yeni Helius anahtarı / ay başı sıfırlanması / ücretli plan.
- 10-25 trader kapasitesi: zincirden izlenen spot cüzdan ~255 (oda + aday 100 + lab 150), havuz ~1180 -> çoğunun hiç gölgesi yok. Kaynak araştırması: PumpPortal subscribeAccountTrade (tek WS, sınırsız cüzdan listesi, pump.fun+PumpSwap, 0,01 SOL/10k olay, API anahtarı + 0,02 SOL bağlı cüzdan), GMGN OpenAPI (gmgn.ai/ai, Ed25519 anahtarla başvuru; smartmoney/kol akışı + portfolio stats), MadeOnSol (ücretsiz 200 çağrı/gün, KOL 2000+), Birdeye top_traders (ücretsiz katman dar), Helius Developer transactionSubscribe (ücretli).
- 10-25 01:00 PumpPortal anahtarı settings.json anahtar.pumpportal_api_key'e yazıldı (bağlı cüzdan …). Canlı deneme: bağlantı + subscribeNewToken çalışıyor; subscribeAccountTrade 'Minimum balance not met' (cüzdan 0 SOL, ≥0,02 gerekir). Maliyet tahmini: zincirden izlenen cüzdan günde ort ~15 işlem -> 1000 cüzdan ≈ 15k mesaj/gün ≈ 0,015 SOL/gün (~1,5 $). Özel anahtar sohbete yapıştırıldı: cüzdanda az SOL tutulmalı.
- 10-25 01:15 PUMP.FUN AKIŞI (kullanıcı; etre2/zincir/pumpakis.py, tests/test_pumpakis.py): herkese açık RPC (api.mainnet-beta, ücretsiz) logsSubscribe mentions pump.fun + PumpSwap -> TradeEvent/Buy/SellEvent çöz (alan düzeni canlı doğrulandı; PumpSwap satış oranı işlem öncesi bakiyeden, pump.fun oranı akışta görülen alımdan, yoksa None). Cüzdan başı izleyicide olan cüzdan atlanır; bot filtresi (dakikada >6 işlem -> 6 sa, izleyici gürültü listesi de). Keşif: ≥0,5 SOL alım, ≥3 token, ≥1 satış, ≥30 dk gözlem, saatte ≤30 işlem, saatte en çok 40 ekleme, kaynak 'pump-akis'. Herkese açık RPC ~40 sn'de keser: 1 sn'de yeniden bağlanır. Gözcü 5 dk veri yoksa uyarır. lab_spot.izle_max 1200 -> 2500. İlk 10 dk 680/695 sinyal tek bottan (Mayhem Bot·ks) geldi -> bot filtresi eklendi. Helius kota uyarısı meta'da (günde bir, yeniden başlatmada tekrar yok).
- 10-25 13:05 YETİM GÖLGE + PUMP AKIŞI DÜZELTMESİ (kullanıcı onayı). Teşhis: pump akışı sinyalleri yoğun saatte 5-40 sn gecikiyor ve bağlantı ~40 sn'de kopuyordu; scalper satışları (medyan tutma 31 sn) kaybolunca lab gölgesi yetim kalıyor, SpotMasa.bakiye_mutabakat 15-30 dk sonra o anki fiyatla kapatıyordu: 01:12-11:06 arası 616 gölge (pump-akis'in %21'i) ort +%10,8 (canlı satışla kapananlar −%2,2); bu sahte sonuçlar puan/oda testine girmişti (3 deneme koltuğu 6/6 mutabakat). Düzeltmeler: (1) lab._ayna/_kaydet: mutabakat kapanışında o turda yazılan kollar ':kayip:gec' (puan, oda testi, öğrenme, ileri test dışı; kadro tetiklenmez); geçmiş 882 gölgenin 6436 satırı işaretlendi (627 ana, ort +%16; geri alma veri/kayip_golge_25oct.json; önceden kendi kuralıyla bitmiş 233 ana kol korundu). (2) pumpakis: alıcı yalnız kuyruğa atar, işçi ayrıştırır, izlenen cüzdanın olayı cüzdan başı kilitli görevde işlenir (fiyat/DB beklemeleri soketi tutmaz). (3) Yalın sondalarla ölçüldü: herkese açık RPC bağlantı başına ~0,6 MB/sn veriyor ve hız düğüme göre değişiyor; tek bağlantıda iki abonelik 30+ sn birikip kopuyordu -> program başına ayrı ve YEDEKLİ bağlantı (pump 2 + amm 2, imzayla tekilleştirme) + geride kalan bacak (ham gecikme medyanı > pump_akis.yenile_sn 15) yenilenir; akış başına ham gecikme, kuyruk, çift, yenileme sayaçları /api/saglik'te. Sonuç (12:17 sonrası açılan 663 gölge): yetim payı %21 -> %5,4; sinyal gecikmesi medyan 13-17 sn -> 4,8 sn (p90 13 sn). Bedel: ~1,7 MB/sn sürekli indirme (4 bağlantı). Yamalar: araclar/yama_kayip_golge.py, yama_pump_olcum.py, yama_pump_baglanti.py, yama_pump_yedekli.py, yama_pump_yenile.py; araclar/kayip_golge_isaretle.py. Not: ileri test v2 (fikirler_v2) kümesi de kayıp satırlardan arındı (veri düzeltmesi, kural değişikliği değil). Testler 420/420.
- 10-25 17:45 BEŞ ÖNERİ UYGULANDI (kullanıcı: 'Hepsini gerçekleştir'). (1) Veri kalitesi bekçisi etre2/kalite.py (motor döngüsü 'kalite', 5 dk): yetim gölge payı, lab giriş kayması/gecikmesi, pump akışı ham gecikme/kopma/düşen/sessizlik, zincir izleyicileri, FOMO, HL WS, saatlik hata, döngü takılması, yedek yaşı, disk, Helius kotası, boş RAM; eşik aşımı -> olay 'uyari' onem 2 (Telegram bülteninde UYARI), aynı uyarı kalite.tekrar_dk (60) içinde yinelenmez (helius/yedek/disk günde bir), meta kalite_uyari; /api/saglik 'kalite'; gün sonu kartına 'Lab kalitesi' satırı; eşikler ayar kalite.*; tests/test_kalite.py (23). İlk canlı uyarı 17:32 Helius kotası (doğru). (2) lab_spot.akis_maks_gecikme_sn 15: pump/FOMO akışından gelen alım 15 sn'den eskiyse gölge açılmaz (zincir-ws 60 kalır); kayma_pct/gecikme_sn zaten kaydediliyordu, gün sonu satırında raporlanır. (3) ÖN KAYIT: araclar/ileri_test_karar_v1.json (DONMUŞ; pencere 10-24 12:00 – 10-31 12:00): K1 spot ana masa n>=100, ort>=+%3, kazanma>=%40, havuzdan >=3 puan; K2 kaldıraç n>=60 ort>=+%1; K3 kalite yetim<%10, kayma<%3, gecikme<10 sn; K4 pozitif gün >=%50; karar metni dosyada (geçerse küçük boyutla gerçek öneri, kalırsa trader seçimi hipotezi reddedilir). Değerlendirici araclar/ileri_test_karar.py. Ara durum 17:28: K1 n59 +%2,1 kazanma %34 (kaldı), K2 n52 −%1,2 (yetersiz), K3 geçti, K4 2/2. SİNYAL DÜZEYİ ÖN KAYDI araclar/ileri_test_sinyal_v1.json (pencere 10-25 14:00 – 10-31 12:00): S1 uzlaşı (5 dk içinde >=2 başka trader), S2 genç token (<=60 dk), S3 likidite 10k–100k; trader kümeli bootstrap; araclar/ileri_test_sinyal.py. İlk ara durum (n2284, pencere öncesi veri dahil değil): S1 −5,9 puan [−8,6, −3,0] (uzlaşı daha KÖTÜ), S2 −1,3, S3 +4,4 [−0,5, +8,8]. (4) Pump akışı belleği meta pump_akis_bellek (eldeki alım miktarları + gürültü işaretleri; 60 sn'de bir ve kapanışta yazılır, açılışta <24 sa ise yüklenir). Gözetmen: kod değişikliği yeniden başlatmaları en az 10 dk arayla (MIN_ARALIK_SN), veri/yeniden_baslat_ertele.txt varken hiç (bakım penceresi); gözetmen 17:30 yeniden başlatıldı (pid 19668). (5) Motor süreç önceliği NORMAL ÜSTÜ (motor.oncelik_ver; ilk sürüm c_int tutamaç kırpması yüzünden sessizce başarısızdı, düzeltildi). Donanım notu KULLANIM.md'de. Testler 443/443.
- 10-29 META-ETİKETLEME TESTİ (kullanıcı: 'Evet, test et'; kod değişikliği yok, canlıya dokunulmadı). Fikir: trader yerine tek tek alım sinyalini puanla, havuzun tamamından en iyi %20'yi seç. Ön kayıt araclar/meta_etiket_v1_onkayit.json (sonuçtan önce yazıldı), araç araclar/meta_etiket_test.py (13 sinyal anı özelliği, beşte bir dilim + ridge, günlük walk-forward, eğitim = test gününden önce KAPANMIŞ gölgeler; spot lab zirve30, 10-23 19:00+, [-1,1] kırpık). (1) İlk koşu 90,9k gölge: seçilen +%8,0 vs havuz −%8,2, G1-G5 hepsi geçti — AMA SAHTE: lab.py _ac fiyat yoksa (lik NULL, gölgelerin %41'i) trader'ın fiyatından ~5 sn gecikmeye rağmen sıfır kaymayla açıyor; <21 sn yaşlı tokenlerde %99 kayma 0, ort +%8,7 (snipe kârı kopyalanmış sayılıyor). Fiyatsız gölgeler ort −%2,4, taze fiyatlılar −%11,7. (2) SONRADAN EKLENEN kısıt --taze (ön kayıtta yoktu): 53,7k gölge, seçilen −%2,5 vs havuz −%12,1, fark +9,6 puan (mint kümeli GA [+8,9,+10,5], trader kümeli [+8,9,+10,4]), 4/4 gün, trader geçmişi seçici −%7,7. G3 (ort>0) KALDI: en üst ondalık bile −%1,1 -> filtre değerli, tek başına kâr yok; daha çok işlem = daha hızlı zarar. Kazancı taşıyanlar: yaşlı token, yüksek likidite, büyük usd, trader geçmişi — buyuk_alim_v2 ve sinyal_v1 S2/S3 ile örtüşür (10-31 sonuçları dışarıdan doğrulama). Trader kalıcılığı zirve30'da rho +0,32 (10-25 ana kolda −0,05) — UZLAŞTIRILMADI, tersine dönüş sayılmaz. Bilinen sınır: giris_sirasi/patlama sinyal ts sırasıyla (pump akışı 5–40 sn geç gelebilir). Takip önerisi: lab fiyatsız açılış (lab.py ~85-87) düzeltilmeli; bu gölgeler puan/oda testi/ileri testleri iyimser etkiliyor.
- 10-29 16:10 LAB FİYATSIZ AÇILIŞ DÜZELTMESİ (kullanıcı: 'onu düzeltelim'). etre2/spot/lab.py: DEX fiyatı yoksa gölge artık Jupiter teklifiyle (kendi 0,05 SOL tutarımız, düşük öncelik) fiyatlanır; teklif ayrı görevde beklenir (motor lab'ı ana masadan önce bekliyor, gerçek alım gecikmesin); teklif beklerken trader satarsa gölge açılmaz (say teklif_once_satis); teklif de yoksa açılır ama bütün kollar ':fiyatsiz:gec'. Aynı teklif 'kopya' koluna da yazılır (ikinci istek yok). durum_json.fk = dex|jup|yok; eski gölgelerde fk yok ve lik NULL = fiyatsız (lab._fiyatsiz). tests/test_lab_fiyatsiz.py (12), hepsi 490/490. Motor 16:11'de yeni kodla başladı; ilk 6 dk: dex 38, jup 16, yok 0. Geçmiş: araclar/fiyatsiz_golge_isaretle.py -> 408 979 satır / 38 536 gölge ':fiyatsiz:gec' (ana ort −%1,5; geri alma veri/fiyatsiz_golge_29oct.json). Donmuş ileri testlerin önce/sonra çıktısı oturum scratchpad'inde (once/, sonra/); veri düzeltmesi, ölçüt değişikliği değil. Trader puanları/oda testi bir sonraki kadro turunda temiz veriyle yeniden hesaplanır (oda değişebilir).
- 10-29 BİRLEŞİK TEST (oda + işlem puanı; ön kayıt araclar/meta_etiket_v2_onkayit.json, araç araclar/meta_etiket_birlesik.py; taze gölgeler, zirve30, 4 test günü): havuz −%12,1 (n44k), A oda/deneme −%2,8 (n636, 159 trader), B model en iyi %20 −%2,5, C oda ∩ model −%0,1 (n274). C−A +2,6 puan, trader kümeli GA [−1,9, +7,3], gün 2/4 -> B2/B3/B4 KALDI (yetersiz kanıt, kârlı değil). Bilgi (ön kayıtsız): oda ∩ model eşik %50 +%1,3 n488; oda ∩ model dışı −%4,7. Not: taze veride oda (−2,8) havuzdan (−12,1) ve aday (−8,2) çok iyi — trader seçimi bu kümede işe yarıyor gibi; fiyatsız gölgeler önceki 'seçim çalışmıyor' bulgularını bulandırmış olabilir. Öneri: 10-31 sonrası donmuş ileri test (oda alımlarına model süzgeci, yalnız ölçüm).
- 10-29 17:30 ÖN KAYIT birlesik_v1 (kullanıcı: 'Evet, yaz'): araclar/ileri_test_birlesik_v1.json (DONMUŞ), değerlendirici araclar/ileri_test_birlesik.py. Pencere 10-31 12:00 – 11-07 12:00. Oda (oda/deneme) gölgeleri vs oda ∩ işlem puanı modeli; model pencere başından sonraki ilk çalışmada veri/ileri_birlesik_v1_model.json'a dondurulur (eğitim: taze zirve30, kesim = pencere başı; eşik eğitim %80'lik). Ölçü 'ana' kol [-1,1]; bilgi zirve30 + kopya kolu. Ölçütler K1 n(C)>=150, K2 C−A trader kümeli GA alt>0, K3 ort(C)>0, K4 gün >=%60, K5 en iyi 3 trader hariç fark>0. Kuru deneme (ÖRNEK İÇİ, ölçüt değil): A −%1,8 n572, C +%3,9 n256, fark +5,7 [+1,7,+9,7]. meta_etiket_test.satirlar 'taze' artık durum_json.fk'yi okur (jup gölgeleri lik NULL ama fiyatlı).
- 10-29 21:20 DETAY MODU + FİYAT DEĞİŞİMİ (kullanıcı: 'yarım pencere / ofis açık modlarına ek, ofissiz tam ekran detaylı mod, her ekran için'; HYPE 57$ büyüklük %63 ama 6$ sorusu -> % kaldıraçta teminata göre). durum.py: açık işlemlere fiyat_deg (son/giriş −1), giris/son, tid; kapananlara tid/neden_kod/acilis/deneme; DR.detay(taraf): kasa dönemi (kasa serisi başı) kapananlardan n, kazanma, ort/medyan, ort kazanç/kayıp, kâr faktörü, en iyi/kötü, ort süre, en büyük düşüş, 14 günlük günlük K/Z, sonuç dağılımı kovaları, çıkış nedenleri, trader katkısı, son 60 kapanan. sunucu: GET /api/detay (10 sn önbellek). Web: detay.js (Detay.blok/genel/yaz/cizimler, tuval yeniden kullanımı), ortak.js cubukGrafik (fareyle etiket), D tuşu + 'Detay ekranı' düğmesi (localStorage etre_detay). Detay: ofis gizli ve kare döngüsü durur, Genel = spot|kaldıraç yan yana (büyük kasa grafiği, 20 ölçü, günlük K/Z + dağılım çubukları, geniş açık/kapanan tablolar, neden/trader tabloları), 2/3 = o tarafın tam detayı + oda kartları, diğer odalar çok sütunlu. Ofis kapalıyken Detay 'ofis-kapali' sınıfını geçici kaldırır -> EtreV2.pyw pencere_duzeni pencereyi büyütür (pyw değişmedi); 0 tuşu Detaydan çıkıp ofis tam ekrana geçer. Normal modda '%/fiyat' sütunu: altta fiyat değişimi (short'ta düşüş yeşil). Testler 490/490; tarayıcıda 1600 px Detay (Genel, Spot, Finans) ve 560 px normal görünüm doğrulandı.
- 10-30 18:57 SPOT HAVUZ KOPYA + KASA SIFIRLAMA (kullanıcı: 'Tüm sistemi buna çevir', 'kasaları sıfırla'). Gerekçe: buyuk_alim_v2 ara bakış (10-30, pencere 10-31 12:00'de biter) A (≥3000$ alım, ≥30k$ likidite, bant) n600 +%2,8 medyan +%2,4 kazanma %54 vs B −%6,8; fark GA [+7,6,+11,7], 7/7 gün; A'nın kazancı trader koltuğundan bağımsız (oda +5,2 n26, aday +4,8 n118, çıkarılmış +2,5 n382). Temiz lab (kol 'ana', fiyatsız hariç) alım boyu: 20–50$ −%14, 300–1000$ −%6,8, 3000$+ +%4,1 -> 300$ eşiği REDDEDİLDİ (ilk analiz fiyatsız gölgelerle +%7 göstermişti, yanlıştı). Kod: ayar spot.kopya_kaynak ('oda' varsayılan = eski; settings.json'da 'havuz'), spot.kopya_min_usd 3000, spot.kopya_min_lik 30000; SpotMasa.havuz()/kopyalar()/_likidite() (DEX 30 sn taze, yoksa token tablosu; bilinmeyen = 0 -> atla); havuzda IZLENIR her trader'ın alımı masaya gelir, deneme tutarı/deneme tavanı yok (herkes oda_kat × ikna); atlama nedenleri kucuk_alim / dusuk_likidite olay günlüğüne yazılmaz. spot.min_trader_usd (20) ve lab DEĞİŞMEDİ (ileri testler etkilenmez). tests/test_havuz_kopya.py (11), hepsi 501/501. Kasa: araclar/kasa_sifirla.py --uygula (yedek veri/yedek/etre2_20261030_1857_kasa_sifirlama_oncesi.db; settings yedeği settings_20261030_havuz_oncesi.json): spot 2 SOL, kaldıraç 200$; eski dönem spot −0,118 SOL (146 kapanmış), kaldıraç −16,9$ (144) ana_arsiv'e; açık 13 spot + 14 kaldıraç yerinde kaldı. KALDIRAÇ: benzer kural ARANDI, BULUNAMADI (lab 'ana' 6084 gölge, 10,8 gün, genel −%0,5): notional, trader kaldıracı, pozisyon/hesap, hesap boyu, coin sınıfı, open/flip kovalarının hiçbiri iki yarıda tutarlı ve anlamlı büyüklükte değil; short +%0,4 / long −%1,5 dönemin piyasa yönü (kural değil). Kaldıraç masası eski oda sistemiyle sürüyor.
- 10-30 20:10 SPOT TEMİZ BAŞLANGIÇ + BÜYÜK ALICI KADROSU (kullanıcı: eski spot işlemlerini kapat, 2 SOL'la yeni sistem; trader seçme/ekleme sistemi; işlem koşulları; kaldıraç için yön). (1) masa.ELLE_KAPAT: veri/spot_kapat.istek varken izle() bütün açık ana spot işlemlerini normal satış yoluyla 'elle' kapatır, bitince dosyayı siler; 12 eski işlem kapandı (−%11,7..+%5,6), spot kasa yeniden 2 SOL (yedek veri/yedek/etre2_20261030_2012_*). (2) İŞLEM KOŞULU ARAŞTIRMASI (scratchpad islem_ozellik/islem_tek/islem_kural; lab_sonuc kol='ana' v2, zaman bölmesi %60/%40, bant içi): 3000$+ dışında artıda kalan tek-özellik yok; pump.fun eğrisi −%16, yaşlı token/likit havuz/kalabalık yok/iyi geçmiş kaybı azaltır ama artıya geçirmez. "pump.fun değil & trader geçmişi>0" keşif +4,0 / doğrulama +5,6 n~1000 ÇIKTI AMA SIZINTI: dex token tablosundan (bugünkü) -> alım anında eğride olup sonra mezun olan tokenlar (açılış lik=0, +%25). Alım anı likiditesiyle ≈0 -> UYGULANMADI. A kuralı temiz (600'ün hepsi açılış anı lik ≥30k). DERS: token.dex/likidite/mcap güncel değerdir, analizde özellik olarak kullanma; durum_json.lik açılış anıdır. (3) Son 7 günde ≥3000$ alım yapan trader'ların 518'i kapasiteden çıkarılmış (izlenen 308). kadro._buyuk_alicilar/_buyuk_alici_geri_al: havuz modunda bu trader'lar _kapasite'den korunur, 'izleme kapasitesi' nedeniyle çıkarılmış olanlar turda en çok 100 geri alınır. pumpakis._kesif: tek ≥kopya_min_usd alım yapan cüzdan 3 token şartı olmadan eklenir (bot/30 dk/satış şartı aynı; param pump_kesif.buyuk). tests/test_buyuk_alici.py (6), hepsi 507/507. (4) KALDIRAÇ: trader geçmişi (>0: −1,0/−2,0), tutma süresi hiçbir kovada artı değil; yalnız uzlaşı (6 sa içinde ≥6 başka trader aynı coin aynı yön) +0,8/+0,3 -> öneri: bireysel kopya yerine toplu pozisyonlanma sinyali (lab kolu + ön kayıt), uygulanmadı.
- 10-30 21:30 KALDIRAÇ UZLAŞI LAB'I + ÖN KAYIT uzlasi_v1 (kullanıcı: 'Yes, build lab arm'). Geriye dönük (scratchpad uzlasi_bt.py; HL 15 dk mum, 10,8 gün, giriş tetikten sonraki mum açılışı, ücret 0,11%, funding yok): son 6 sa'te ≥6 farklı trader aynı coin aynı yön açınca gir, 12 sa tut -> keşif +%0,97 n33 / doğrulama +%1,07 n45, ~7 tetik/gün; long +1,09 / short +0,97; 26 coin; medyan +0,47; en iyi 3 hariç +0,68. N3 negatif, N4 H12 +0,32/+1,44, N8/N10 dağınık. Kod: etre2/kaldirac/uzlasi.py (Uzlasi: motor._kal_olay open/flip -> pencere, varyant n4/n6/n8, 24 sa varyant+coin bekleme, giriş HL mid kaldıraçsız; izle 60 sn: 4/12/24 sa sabit çıkış, sonuç = getiri − 0,0011 − funding; pozisyon taraf='kaldirac' defter='uzlasi' trader_id=0; lab_sonuc taraf='kaldirac_uzlasi' kol '<v>_h<s>'; yeniden başlatmada pencere sinyal tablosundan, bekleme pozisyonlardan kurulur). Kaldıraç ana masası/lab/kadro DEĞİŞMEDİ. Ön kayıt araclar/ileri_test_uzlasi_v1.json (pencere 10-31 00:00 – 11-07 00:00, birincil n6_h12: n≥30, ort>+0,003, coin kümeli %90 GA alt>0, artı gün ≥%57; karar ≥ 11-07 12:00), değerlendirici araclar/ileri_test_uzlasi.py (--hepsi ısınma dahil). tests/test_uzlasi.py (13), hepsi 520/520.
- 10-30 22:30 "SPOTTA İŞLEM AÇILMIYOR" TEŞHİSİ + ZİNCİR SLOT ÖNCELİĞİ. 20:12–22:04 (1,9 sa): 3000$+ alım 17, kararlar ilk_alim_degil 11 / gec_sinyal 5 / bant_ust 1; lab A eşdeğeri 1. KÖK NEDEN: FOMO akışı 27 Eki ~09:00'dan beri bütün anahtarlarda 'gecikme 15 sn' (ücretsiz plan; öncesi 0 sn) -> alarm ölçülen gecikme medyan ~4 sn -> ~45–50 sn; masa/lab akış sınırı 15 sn -> akış büyük alımlarının hepsi atlanıyor (veri/fomo_gecikmeli.json 3 anahtarın 3'ü işaretli). A kuralı kaynak/gecikme: akış <5 sn +%5,7 n435, 5–15 +%2,5 n209, 30–60 −%7,7 n19, zincir-ws <5 sn +%0,5 n154. Dönem: hızlı akış (10-24..10-27 09:00) A n473 +%2,8; yavaş akış A n128 +%2,6 (zincir +1,6 n88) -> kural duruyor, HACİM ~180/gün -> ~35/gün (lab). Gecikme sınırı GEVŞETİLMEDİ (30–60 sn eksi). Düzeltme: 7 günde büyük alım yapan izlenen 825 trader'ın 262'sinin cüzdanı biliniyor; zincir slotları (aday 100 + lab 150) puana göre dağıtılıyordu, elenmiş büyük alıcı hiç izlenmiyordu -> motor.izleme_esitle büyük alıcıları aday/lab zincir slotlarında öne alır, elenmiş büyük alıcı lab slotuna girer. kadro._buyuk_alicilar artık artımlı önbellek (ilk dolum ~11 sn kadro iş parçacığında kendi bağlantısıyla, ana döngü doldur=False ile beklemez; önceki DISTINCT sorgusu 20 sn sürüyordu). 520/520. AÇIK: FOMO gerçek zamanlı akış (anahtar/plan) kullanıcı işi; cüzdansız 563 büyük alıcı için eşleştirme önceliği sonraki adım.
- 10-31 00:1x İŞLEM BAŞI TUTAR 4 KAT (kullanıcı: "işlem sayısı azaldı, miktarı yükselt, 4 katı açsın"; "geçmiş 2 işlemi de bu miktara çek"). settings spot.oda_kat 0,5 -> 2,0 (yedek veri/yedek/settings_20261031_oda_kat_oncesi.json): 3000$+ alımda ~0,039 -> ~0,1575 SOL (kasanın ~%7,9; ikna 1,5 dahil). Açık 2 sim işlem (#124377 CARDS, #124964 Dacity) miktar/kalan/maliyet/ücret ×4 (kira aynı; durum_json.olcek_31eki eski maliyetle) — kendi giriş fiyatlarından 4 kat alınmış sayılır; kasa tutarlı (toplam 2,0066 SOL, k/z +0,0066). Not: %7,9/işlem ile maks_acik_oran 0,9 -> aynı anda en çok ~11 işlem; tek token −%100 = kasanın −%8'i.
- 11-02 00:05 EŞİK TAKİBİ (kullanıcı: "2000 üstü, 500 üstü de kazandırıyor mu, hepsini takip edecek sistem"). etre2/esik_takip.py: spot lab gölgeleri (kol ana + kopya, bant içi, lik bilinen) alım bandı 500–1000/1000–2000/2000–3000/3000+ × likidite ≥30k/<30k = 8 hücre, token başına ilk gölge, %99 token bootstrap GA, kopya teyidi, gün tutarlılığı, günde token sayısı, akış/zincir ayrımı; birikimli ≥X$ yalnız bilgi (3000$+ kârı alt bantları taşıyor). Ön kayıt araclar/ileri_test_esik_v1.json (pencere 11-02 00:00 – 11-09 00:00; KÂRLI ADAY: n≥100, ort>0, %99 GA alt>0, kopya n≥30 ort>0, artı gün ≥%60). Panel Lab odası (spot) 'EŞİK TAKİBİ' iki kart (odalar.esik_ozet arka planda 10 dk), gün sonu Telegram satırı, KÂRLI ADAY'a geçişte bir kez olay (sistem önem 2). CLI araclar/esik_takip.py. tests/test_esik.py (15), hepsi 535/535. Canlı eşik DEĞİŞMEDİ. İlk durum (10-29 16:11+ temiz, 3,3 gün): likit 500–1000 −%7,3 n78, 1000–2000 +%2,2 n72 (kopya −%0,5), 2000–3000 −%13,3 n50 (ZARARDA), 3000+ +%17,7 n35; sığ 500–1000 +%7,1 n188 (kopya +%2,5 n28). Commit yok.
- 11-02 00:10 EŞİK TAKİBİ v2 (kullanıcı: "sadece 30 likidite değil onu da ayıralım parçalara"): likidite 5 bant (0 = havuz yok, <10k, 10–30k, 30–100k, 100k+) × 4 alım bandı = 20 hücre; çoklu test için %99,5 GA; birikimli satır token tekil. Ön kayıt araclar/ileri_test_esik_v2.json (pencere aynı 11-02 00:00 – 11-09 00:00, penceredeki gölgeler kapanmadan yazıldı; v1 arşiv). Panel satır başlığı 'alım · likidite', boş hücreler gizli; TG satırı n≥20 hücreler. 540/540 test. İlk (3,3 gün): 2000–3000$ hem 30–100k (−%12) hem 100k+ (−%18, ZARARDA) kötü; 3000$+ 30–100k +%26 n19, 100k+ +%8 n17; sığ 10–30k 500–1000$ +%8 n111 (kopya +%3 n24), 1000–2000$ +%14 n49 (kopya −%25 n5).
- 11-02 19:50 SPOT ORANLI BOYUT (kullanıcı, sim; "günü gelince gerçekte" — aynı kod yolu gerçek modda da geçerli): yeni ayar spot.oranli_boyut (kod varsayılanı False, settings.json True) + oran_maks_usd 10000 + oran_maks_pct 10. Havuz kopyasında tutar = kasa (≤ boyut.tavan_kasa_usd) × %10 × min(alım, 10.000$)/10.000$ (3000$ = %3, 10k$+ = %10); oda_kat ve boyut.ikna bu yolda uygulanmaz; min_sol tabanı, nakit/maruziyet/trader tavanları aynı. Eşik 3000$ ve likidite 30k$ DEĞİŞMEDİ (kullanıcı açıkça). Kasa.tutar(oran=...), SpotMasa._oran. Geriye dönük: 30 Eki+ 34 kapanış eski boyutla +0,223 SOL, oranlı boyutla +0,126 SOL (ort boyut 0,166 -> 0,122; kâr 3–5k$ alımlarda). test_havuz_kopya +6, hepsi 546/546, motor 19:49:39.
- 11-02 20:00 DÜZELTME (kullanıcı: "kasam ne olursa olsun hep %8'iyle işlem aç, traderlarla alakası yok"; 200$–10.000$ kasanın aralığıydı, trader alımı değil): 19:50'deki trader-alımına-oranlı boyut (oranli_boyut/oran_maks_*) KALDIRILDI, yerine spot.kasa_pct (kod 0 = eski, settings 8): her spot işlem o anki kasanın %8'i (kasa ≤ boyut.tavan_kasa_usd 10.000$), oda_kat/deneme_kat/ikna yok, havuz/oda fark etmez. Ara kuralla hiç işlem açılmadı. Kaldıraç DEĞİŞMEDİ. 546/546.
- 11-05 08:30 SİSTEM YENİDEN KURULDU (kullanıcı: "tüm verileri incele, kâr edeceğini düşündüğün sistemi kur, kasaları sıfırla"). Bulgular: (1) kural_sinav token başına ilk gölgeyi sayıyordu; 1000–2000$ lik≥100k "+%10 GEÇER" tüm gölgelerde −%2,6/kopya −%2,2, ana masa −%5,7 n25 -> sınav düzeltildi. (2) Spot ayrımı: tokende son 24 sa ≥1000$ izlenen alım var mı. Tekrar: kopya −%3,2 n288; taze: kopya +%11,7 n29, lab +%11,1 n48, iki yarıda artı; ama kalabalık filtresiyle n25 +%8, en iyi 3 hariç −%3,2 ve ana masanın aldığı taze 10 işlem −%3,0. (3) Uzlaşı 30 gün dolumla n173 işlem başına +%0,1. (4) Trend 7/14/30 gün BTC/ETH/SOL/HYPE: 176 gün +%22 Sharpe 1,25 DD −%23 vs 4 coin al-tut +%17; beta 0,26, alfa t=0,7; kârın çoğu Ağustos, son üçte bir yatay, dengeleme saati −%6..+%31. YENİ SİSTEM: spot ≥3000$ lik≥30k + ≥1000$ lik≥100k, taze_saat 24, kalabalık/çıkışlar/%8 aynı; kaldıraç trend_ana (coin başı kasa/4 büyüklük, 2x teminat, stop yok, yön günlük UTC), uzlasi_ana kapalı (lab sürer), trader_kopya kapalı. Kasalar 2 SOL / 200$; önceki dönem spot −0,179 SOL, kaldıraç +1,76$. Yedek veri/yedek/etre2_20261105_0823_*, settings_20261105_trend_oncesi.json. Test 597/597. Araçlar: araclar/trend_indir.py, trend_geriye.py. Değerlendirme: 11-12'den sonra kural_sinav satırı 'AKTİF: taze' ve ana masa kapanışları; spot taze ana masada n≥30 ve toplam ≤ 0 ise kural geri çekilir.
- 11-05 trend bitiş ölçütü: ≥11-19 ana masa trend K/Z aynı pencerede 4 coin eşit ağırlık al-tutun önünde değilse kaldirac.trend_ana kapatılır. Canlı trend geriye testten farklı: geriye test günlük eşit ağırlığa dengeliyor, canlı yön değişene dek tutuyor.
- 11-05 17:58 KONTROL + DÜZELTME (kullanıcı onayı): DB yedeği parça parça kopyalandığı için canlı yazımda baştan başlıyordu (4–5 Kas bitmedi, 7,9 GB .tmp) -> tek adım backup, açılışta yarım dosya temizliği; canlıda 112 sn, quick_check ok. Budama önceden etre2_*.db hepsini sayıyordu, kasa sıfırlama yedekleri de siliniyordu (10-27, 10-30 yedekleri bu yüzden yok) -> yalnız etre2_YYYYMMDD.db. spot eşiği usd sent yuvarlamalı (2999,999999$). Açık karar: akis_maks_gecikme_sn 15, FOMO gecikmesi 18–20 sn -> 9,5 saatte taze alımların 5'i gec_sinyal; lab taze geç akış +%6,4 n16, 11-12'de bakılacak.
- 11-05 18:30 FOMO GECİKMESİ (kullanıcı: "iki api var, gecikme olmamalı"). 3 anahtarın 3'ü de sunucuda realtime:false, delaySeconds 15 ("free 7-day realtime trial has ended"): anahtar sayısı gecikmeyi düşürmez. Asıl hata: alarm txHash taşıyor ama eslesme._imzadan keys[0] alıyordu = FOMO aktarıcısı AgmLJB, trader ikinci imzacı (bilinen 8/8), yani txHash bağlama hiç çalışmamıştı (param fomo-txhash 0). Düzeltme: ilk aktarıcı olmayan imzacı, trader başına 10 dk'da bir RPC; eslesme.kural_adayi true (≥1000$ alım puandan bağımsız); büyük alıcı eşiği en küçük kural tutarı; zincir slotlarında son büyük alımı en yeni olan önce; lab_spot.zincir_lab_max 150->250 (aday izleyici 244->343 abone, kararlı). Sınır: yeni trader'ın İLK alımı yine 18–20 sn; 7 günde ≥1000$ alan 1326 trader, slot ~380. Ölçüm: ≥1000$ alımlarda zincir-ws/akis payı (önce 960/899), gec_sinyal sayısı. Yedek settings_20261105_txhash_oncesi.json.
- 11-06 20:52 KALDIRAÇ SEÇİMLİ KOPYA (kullanıcı: "trend tersine dönünce zarar ettiriyor; insanların işlemlerini kopyalayacak, kapatacak, kâr ettirecek yön bul"). Trend kapatıldı, 5 işlem net +5,36$. Araştırma: 2,1 M dolumdan start_pos ile 15.784 tur, 34 gün, 60 coin 1 sa mum, açık kalan turlar 7 gün sınırıyla işaretlendi. Dönemde piyasa −%26,5 (eşit ağırlık) -> ham kârın çoğu short. Piyasasız: tüm trader +%0,06, büyük coin −%0,17 t−3,5, kazanma oranı/geçmiş ortalama seçimi tek başına ≤0, ALT + son 14 gün ort>%0,5 + n≥5 + medyan tutuş ≥15 dk: +%0,26 n1456, y1 +0,37 y2 +0,16, L +0,29 S +0,24. Gerçek gecikmeli lab eşleşmesi 664: ham +%0,30, piyasasız +%0,10, gün+ %58, ama L −%1,04 S +%1,46. Tüm altcoin kopyası labda −%0,06 (geçmedi). Stoplar 3/5/8/12 hepsi sonucu düşürdü. Giriş gecikmesi medyan 106 sn, fiyat farkı +%0,01; trader_kapatti çiftleri lab +0,19 / tur +0,20 (kapanış yakalanıyor). Zarar kaynağı 5x likidasyon -> 2x sınır. Kural etre2/kaldirac/secim.py: 30 dk'da bir seçim (72/850), hacimde ilk 60 coin eksi BTC ETH SOL HYPE BNB XRP (54), coin başı tek işlem, en çok 10, büyüklük kasa/10, net long-short ≤4, ekleme kopyalanmaz, kısmi azaltma kopyalanır, stop yok, 168 sa sınır, likidasyon. Kasa SIFIRLANMADI (kullanıcı istemedi): 205,36$. BİTİŞ ÖLÇÜTÜ: 7 gün ya da 60 kapanışta seçimli kopya toplamı ≤ 0 ise kapatılır. Kanıt zayıf (t≈1). Spot genel kontrol: sorun yok, 2,10 SOL; son 6 sa ≥1000$ zincir-ws 157 / akış 38 (önce 960/899), txHash 113 cüzdan; düzeltmeler: imza kanıtlı cüzdan çözülmez (Elashka), çözülen cüzdan FOMO profilinden geri gelmez (CT003 6 sa'te bir); motor artık düzgün kapanıyor (yedek kaynaklıymış). RAM 482 MB boş: Blender 1,6 GB + Memory Compression, botun değil.

# ETRE v2 — durum günlüğü arşivi · 9–13 Kasım 2026 (v3 sıfırlamasından önce)

> 28 Kas 2026'da `DURUM.md` dosyasından taşındı. Yalnız tarih: güncel kuralları anlatmaz (14 Kas'ta sistem sıfırlandı).

## 9 Kas 20:30 — 8 Kas değişikliklerinin değerlendirmesi + spot kural sadeleştirme
- 8 Kas 10:00–12:15 belgesiz/commit edilmemiş değişiklikler veriyle sınandı. TUTULAN: yeni indeksler (olay döngüsü kilidi 3 Kas 422/gün
  -> 9 Kas ~0), arşivcinin mum döngüsü, akis_maks_gecikme 12 / maks_gecikme 30 / bant_ust 3 + "gecikmeli sıçrama" (lab geç akış kolu
  ≥3000$ ilk giriş −%0,4 n376: geç giriş kârsız), Sender bahşişi ayarı, kaldıraç secim_maks_saat 48 + funding filtresi, panel eklemeleri.
  KAPATILAN: hacim_bosalma (lab kolu yok, ikizle n4 net −15 puan), erken_kar (ana masada 0; lab 'erken35' kolu ölçer),
  engel_yogun_arz (payda düzeltildi: toplam arz; havuz kasası ayrılamıyor), kasa_pct_a (≥5000$ lik≥100k alt kümesi ort. altında),
  zirve_ana_para_sonra eski haline (true). Arşivcinin "DELETE FROM sinyal ... LIMIT" satırı kaldırıldı (saatlik sözdizimi hatası,
  onaysız veri silme). araclar/bakim_ve_budama.py silme adımları çıkarıldı, motor çalışırken çalışmaz.
- 8 Kas 09:57 budaması geri alındı: lab_sonuc 12.290 + sinyal 170.145 satır yedekten INSERT OR IGNORE (geri yükleme 35 sn yazma
  kilidi tuttu -> 20:13–20:14 arası birkaç sinyal "database is locked" ile kaçtı; tek seferlik).
- SPOT NEDEN AZ İŞLEM / KÂR YOK (kural_sinav, 11,2 gün, lab n40.702 / kopya n7.856): aktif kombinasyon "taze (≥3000$ lik≥30k |
  1000–3000$ lik≥100k)" lab −%0,4 n97 (2. yarı −%12), kopya −%1,0. 1000–3000$ bandı her kolda eksi (lab −%3,6, ana masa kural_bant
  57 işlem −%4,2). "taze" süzgeci ≥3000$ ilk girişlerin %87'sini atıyordu (taze n44 +%5,9 2. yarı −%5,9; taze olmayan n300 +%4,2
  iki yarıda artı). TEK GEÇEN: ≥3000$ lik≥30k, trader'ın 24 sa içinde ilk alımı: lab +%4,4 n344 (yarılar +4,7/+4,3), kopya +%1,8
  n199 (+0,7/+2,4). -> spot.ek_bantlar [], spot.taze_saat 0. Beklenen giriş ~15–30/gün (önce ~7). Çıkış kolları bu alt kümede
  birbirine yakın (tp_erken +4,9, stop40 +5,1, ana +4,4) -> çıkış değişmedi.
- KALDIRAÇ SINIRI (secim_maks_poz 10): 20 günlük hl_dolum ileri yürüyüşü (günlük seçim, 10 dk gecikme, net ≤4), toplam notional
  kasa kadar: N=5 +%21,2 (yarılar −4,5/+13,7), 8 +%11,0 (+4,7/+12,2), 10 +%4,0 (−2,7/+9,2), 15 −%3,1, 20 −%3,4. Sınırı
  büyütmek desteklenmiyor; 10 kalır. Net sınırı 2/4/6/sınırsız farksız. maks_marj_oran 0,5 -> 0,6 (10 pozisyon tam %50
  teminatta takılmasın). Değerlendirme ≥11-13 (60 kapanış) sürüyor.
- Testler: tests/test_8kas.py (13) ile 637/637.

## 9 Kas 21:30 — Bekçiler (etre2/bekci.py) + dip girişi lab kolu
- Kural bekçisi: her gece 04:00 aktif spot kuralı son 10 günün gölgelerinde (lab + gerçek teklif kolu, iki yarı). BOZUK = lab ort
  eksi ya da son yarı < −%3 ya da teklif kolu (n≥15) eksi -> Telegram uyarısı; düzelince bir kez haber. /bekci komutu anlık karne.
- Değişiklik bekçisi (10 dk): commit edilmemiş kod (etre2/araclar/tests) ve settings.json farkı (anahtarlar hariç) -> Telegram.
- Sinyal arşivi (saatlik, iş parçacığında): 14 g'den eski, pozisyona bağlı OLMAYAN ve ≥1000$ spot alımı OLMAYAN sinyaller
  arsiv.db.sinyal'e taşınır (saatte ≤60k). ix_poz_sinyal eklendi.
- Kaldıraç seçim karnesi BTC'den arındırılmış (HL 15 dk mum): 34 kapanış, ham +%1,0, arındırılmış +%0,7 ± 0,25 / işlem.
- Spot lab 'dip3' kolu: gölgeden sonra 5 dk içinde −%3 görülürse o fiyattan girer (dx), yoksa 'girmedi'.
- BULGU (10–11 g, kural alt kümesi): gerçek teklif kolu yalnız +%0,3–0,7 (lab +%3,1–3,6). Aynı gölgede teklif−lab fiyat farkı ~0;
  fark teklifle GİRİLEMEYEN gölgelerden: bant_ust (teklif trader fiyatından >%3 yukarı) n119 lab +%11,1. Ama teklif fiyatından
  yeniden hesaplanınca: %3–6 +%3,1 (yarılar +8,8/−2,5), %6–10 +%6,5 n30, %10–20 −%9,9 -> lab bu koşan tokenlarda bayat DEX
  fiyatıyla iyimser; bant genişletmek kanıtlı değil, değiştirilmedi. Gerçek beklenti: işlem başı ~+%0,5–2.
  Çoklu balina (30 dk içinde 2. trader ≥3000$): teklif +%2,0 n72 vs tek alıcı ±0 — ama 1. yarı −%3,2 -> canlıya alınmadı, bekçi ölçer.
- Testler 654/654 (test_bekci 17).

## 9 Kas 21:40 — TERMİNAL tasarımı (panel + Telegram)
- Kullanıcı 5 yoldan "Gece Terminali"ni seçti: kurumsal, ayrıntılı ama boğmayan. Yeni panel: web/index.html (eski: index_eski.html),
  web/terminal.css (grafit + kehribar, Bahnschrift/Cascadia; eski oda bileşenleri aynı tokenlarla), web/grafik.js (eksenli alan
  grafiği + imleç + düşüş gölgesi, sıfır eksenli çubuk, mum/çizgi + işaretler + seviyeler), web/terminal.js (Genel · Spot · Kaldıraç ·
  İşlemler · Bekçi + klasik oda sayfaları Lab/Trader/Finans/Kurallar; sağ ray: ofis + kadro sözü + olay akışı; işlem ayrıntısı çekmecesi).
- Yeni uçlar: /api/islem/{id} (etre2/islem_detay.py: sinyal, kural, gecikme/kayma, kısmi satışlar + trader'ın satışı, muhasebe,
  fiyat yolu: spot 1 dk mum ana+arşiv, kaldıraç HL mumları, Türkçe açıklama), /api/islemler (defter), /api/bekci (?yenile=1).
- Spot dakika mumlarında açılış bayat okunabiliyor -> işlem grafiğinde kapanış çizgisi + yüksek/düşük bandı.
- Telegram: gorsel/pui.py terminal paleti + Bahnschrift (−/→/≥ glifleri yok -> –/›/>=), üst şerit yazı markası; kart ve bülten
  aynı dil. Önizleme: araclar/kart_onizle.py.

## 10 Kas 00:40–01:40 — GENEL ELDEN GEÇİRME (kullanıcı: "tüm sistemi incele, elden geçir, yarım kalanları bitir, soru sorma")
Yöntem: 4 bağımsız inceleme (spot yolu, kaldıraç yolu, altyapı + panel, ön kayıtlı testler) + 3B ofisin bitirilmesi + 29 Eki–9 Kas
verisinde bağımsız analiz (85 bin gölge, 1,67 M dakika mumu, mum tabanlı yeniden oynatma). Motor 01:26:54'te yeni kodla başladı.
Testler 654 -> 734 (38 dosya). Ayar yedeği veri/yedek/settings_20261110_elden_gecirme_oncesi.json.

### A. Dürüst tablo: kâr var mı?
- **Spot kuralı (≥3000$, lik ≥30k, ilk alım) GİRİLEBİLEN işlemlerde kanıtlanmış kâr üretmiyor.** Bekçinin ölçüsüyle 12 gün: gerçek teklif
  kolu −%0,6 (n195); masanın görebileceği seri (token başına tek açık işlem) −%0,4 (n142). Lab "ana" kolundaki +%2,8…+%4,4 teklifle
  GİRİLEMEYEN koşuculardan geliyor (bant_ust gölgeleri lab +%11; girilebilenler −%1,0) ve bir BOZUK FİYAT okumasıyla şişmişti:
  ZEC 1212 $ -> 5,77 M$ (DexScreener yanlış çift), lab 12x'ten "sattı", karne +%300 kazanç saydı (o tek gölge teklif kolunu
  +%0,8'den −%0,8'e çeviriyor). 4 gölge ':fiyatbozuk:gec' işaretlendi (araclar/fiyat_bozuk_isaretle.py, geri alma veri/fiyat_bozuk_*.json).
- Ana masa gerçekleşen: 30 Eki'den beri 184 kapanışın lab ikizi olan 167'sinde işlem başı −%1,7. 5–9 Kas dönemi −0,086 SOL (31 işlem);
  bunun bir kısmı 8 Kas'ın kanıtsız eklemeleri (taze süzgeci, hacim boşalması).
- Çıkış kuralları sorun DEĞİL: gerçek teklif girişli yeniden oynatmada 23 çıkış varyantı (stop 10–50, ayna yok, süre yok, sabit TP/SL,
  erken ana para, zirve varyantları) birbirinden ayırt edilemiyor; şimdiki kural en iyilerin arasında. Ayna satış açık > kapalı.
- Geç giriş (FOMO akışı, 20–90 sn): −%0,8 (n391) -> kovalanmaz. Kural sinyallerinin ~%55'i cüzdansız trader'dan (yakalanamıyor).
- **Aday iyileştirme (iki süzgeç, sinyal anı bilgisi):** trader'ın o anki puanı ≥45 + tokenın 12 saatlik değişimi > 0. Geçen gerçek
  teklif kolu +%1,9 (n103), elenen −%3,6 (n86), fark +5,5 puan token kümeli GA90 [+0,5, +10,2]; üç dönemin üçünde geçen ≥ elenen
  (ama 2–5 Kas'ta ikisi de eksi: −4,4 / −5,1). ZAYIF YANLAR: geçenlerde en iyi 3 işlem hariç −%0,3; süzgeçler ~17 özellik
  tarandıktan sonra seçildi. Yani zararlı alt kümeyi atıyor, kâr üretip üretmediği belli değil -> ön kayıt.
- **Kaldıraç seçimli kopya:** 36 kapanış +5,87 $, 10 açık ≈0; işlem başı net +%0,8 (büyüklüğe göre), BTC'den arındırılmış
  +%0,6 ± 0,24. Kârın tamamı short'tan (short +6,45 $ n26, long −0,57 $ n10) düşen piyasada. Sim dolum ve muhasebe dürüst
  (giriş/çıkış bizim gördüğümüz andaki fiyat; 36 kapanışta kuruşu kuruşuna tutuyor). Değerlendirme ≥11-13 sürüyor.

### B. Yürürlüğe giren kural / ölçüm değişiklikleri
- spot.kopya_min_puan 45, spot.trend_suzgec true (trend_saat 12, trend_min_pct 0): masa._giris 'dusuk_puan' / 'dusen_trend'.
  Puanı ya da 12 sa önceki mumu olmayan sinyal geçer. Fiyat.trend / Fiyat.ozellik (kendi mumlarımız + DexScreener d5/d1/d6/d24, hacim).
- Sinyal anı özellikleri her lab gölgesine ve ana masa pozisyonuna yazılıyor (durum_json.oz). Geçmiş 4010 gölgeye (≥1000$) m + puan
  geri dolduruldu ('gd': 1; araclar/ozellik_geri_doldur.py). Önceden hiçbir özellik saklanmıyordu (30 Eki sızıntı dersi).
- ÖN KAYIT araclar/ileri_test_spot_suzgec_v1.json (DONMUŞ; pencere 10 Kas 03:00 – 24 Kas 03:00; değerlendirici
  araclar/ileri_test_spot_suzgec.py): K1 n≥80, K2 geçen ort>0, K3 fark GA90 alt>0, K4 en iyi 3 hariç >0, K5 ana masa K/Z>0.
  Kural: pencere içinde spot giriş/çıkış/tutar DEĞİŞTİRİLMEZ. (30 Eki'den beri kural 9 kez değişti; hiçbir sürüm ölçülecek kadar yaşamadı.)
- Lab ölçüm düzeltmeleri: (1) tek okuma teyidi — −%25 / 2x'ten büyük tek tur hareketi bir sonraki turda teyit ister (122 lab
  stop'unun 18'i tek bozuk okumaydı); (2) fiyat isteği sürerken gelen trader satışı artık ezilmiyor (985 gölgenin 70'inde satış
  eksikti); (3) 'kopya' kolu tek yön likidite maliyeti (giriş iki kez sayılıyordu, ~0,5–0,75 puan); (4) alımdan önceki geç satış
  yok sayılır; (5) sonuç > x11 ise ':fiyatbozuk:gec'; (6) 'ek' gölgesi: trader'ın ilk BÜYÜK alımı (önce küçük almışsa) ':ek:gec'
  ile ölçülür (7 günde 59 alım hiç ölçülmüyordu).
- Fiyat: DexScreener'da karşı tarafı SOL/USDC/USDT olan çiftler + medyandan 3 kat sapanı at; sıçramayı aynı kaynak ancak 90 sn
  sonra, başka kaynak hemen doğrular (ana defterde şüpheli Jupiter okuması anında DexScreener'a sorulur).
- Sim: satış sapması yalnız eksi (v1 ölçümü orta fiyata göreydi, satışlara bedava +%0,8 ekliyordu); teklifsiz "orta fiyattan satış"
  yolu kaldırıldı; rota 30 dk yoksa 'satilamaz' −%100; ölçümsüz altcoin makası en az 4 bps.
- Masa: gerçekleşmeyen ayna satış 30 dk boyunca her turda yeniden denenir; toz kısmi ayna (<0,002 SOL) atlanır; tekrar giriş
  beklemesi yeniden başlatmada korunur; 'erken' bayrağı saklanır; aynı alımın FOMO kopyası zincir sinyalini 'ilk alım değil' yapmaz.
- Bekçi: alarm gerçek teklif kolundan (süzgeç açıksa geçenlerden); "masa gibi" seri; süzgeç geçen/elenen satırları.
  Seçim karnesi defterden (ücret + fonlama, açık pozisyonlar, long/short ayrı; eski sürüm 15 dk mum kapanışıyla +%0,99
  gösteriyordu, defter +%0,79). 6 Kas BİTİŞ ÖLÇÜTÜ artık kodda: 7 gün / 60 kapanış dolunca toplam ≤ 0 ise bekçi
  kaldirac.secim_ana'yı kapatır ve haber verir.
- Kaldıraç: ana masada pozisyonu olan trader en hızlı katmanda + WS (5/10'u 300 sn'lik katmandaydı; kapanış gecikmesi medyan 71 sn,
  en kötü 620 sn); gerçek görme gecikmesi ölçülüyor (gec_ust) ve secim_gecikme_sn artık tetiklenebilir; dolum arşivi artımlı
  (kesif.hl_dolum_guncelle, dakikada 3 trader; önceden günde bir, son 200 dolum -> seçim delikli veriden); sınırlar geçerli modun
  pozisyonlarını sayar; borsa 5xx / bozuk yanıt 'belirsiz' (iptal değil).

### C. Altyapı
- Sinyal yazımı veritabanı kilitliyse döngüyü bloklamadan yeniden dener (9 Kas 20:13: 40 sinyal kaybolmuştu); ana bağlantı bekleme 10 sn.
- kal_izle tek adres hatasında ölmez; çöken görev ve duran HL yoklaması kalite uyarısı; Telegram komut döngüsü korumalı.
- Ayar.ayarla okunamayan settings.json'ın üstüne yazmaz (+ settings.json.bak). Gözetmen içe aktarma testi etre2 altındaki HER modülü
  kapsar; kapanış beklemesi 40 sn; çökme döngüsünde veri/motor_cokuyor.txt.
- MASAÜSTÜ PENCERESİ 9 Kas 21:34'ten beri 46 sn'de bir kendini yeniden yüklüyordu (yanıtsız WebView = "bozuk sayfa" sayılıyordu):
  yanıtsızlıkta 5 dk sabır + iki yükleme arası ≥10 dk.
- Arşivci saatlik iş parçacığında; /api/akis 'sayim' kaldırıldı; Kayit.yenile_tek; iş parçacığı bağlantı önbelleği 16 MB (motor
  1,6 GB'a çıkıyordu); arsiv.db haftalık yedek; pump_kopma eşiği 450; bot satırları INFO.
- Panel: Bekçi kartı (süzgeç, masa gibi, long/short, açık); kaldıraç sınırı ayardan; trader 0 tıklaması; ekleme işaretleri; koridor/arşiv odaları.
- 3B OFİS BİTTİ: 13 rol render + paket (42 dosya, 3,3 MB), manifest oynatıcıyla birebir; tam ekran (0) ve balon taşması düzeltildi.
  Açık sözlü not: tek geniş kamera yüzünden karakterler küçük (52–102 px); sağ rayda hareket zor seçiliyor, tam ekranda okunuyor.
- Ölü kod araclar/arsiv/ altına: 95 yama betiği, eski ofis (gorsel/piksel.py, ofis.json), eski panel (index_eski + uygulama.js +
  detay.js), gecis.py, uygulanmış tek seferlik işaretleme betikleri (OKU.md).

### D. Ön kayıtlı testlerin kapanışı (hiçbirinin nihai kararı yazılmamıştı)
- GEÇTİ: buyuk_alim_v2 (zaten canlıda; ama ertesi hafta aynı hücre ≈0), kalabalik_v1 (maks_uzlasi 4 kalır; zarar azaltıcı, kâr değil),
  birlesik_v1 (biçimsel geçti; kopyalanabilir girişlerde −%3,8 ve hedef sistem emekli -> uygulanmaz).
- REDDEDİLDİ: uzlasi_v1 (ort +%0,40 ama GA alt −0,33; kâr 3 işlemde), ilk10_v1 (iki tarafta), sinyal_v1 S1–S3 (üçü de ters yönde anlamlı),
  fikirler_v2 H1/H2, esik_v2'nin n≥100 beş hücresi (hiçbir alt bant kârlı değil; resmi tarih ≥11-11).
- KISMİ: kopya_secim_v1 (seçim havuzdan iyi, mutlak kâr yok). BELİRSİZ: sure_yok_kal_v1, karar_v1. AÇIK: kal_olcum_v1 (11-12 23:00).
- Not: bekçinin sinyal arşivi eski değerlendiricilerin okuduğu canlı tablodan satır taşıyor; kapanmış testler yeniden çalıştırılmamalı.

### E. Gerçek paraya geçmeden ÖNCE (yapılmadı; gerçek mod bu oturumda hiç denenmedi)
- Spot: gerçek alım, bandı geçen tekliften FARKLI ikinci bir teklifle ve %8 kayma payıyla gidiyor (yurutucu._takas) -> denetlenen
  teklif iletilmeli ya da ikinci teklife bant yeniden uygulanmalı; token_yok sıfırlaması 4–6 sn'lik üç okumaya dayanıyor; Sender
  yanıtı okunmuyor; gercek.py ≥2 SOL istiyor (200 $ ≈ 2,3 SOL @86 $).
- Kaldıraç: gerçek kasa borsa hesabıyla mutabık değil (zincir_bakiye['kaldirac'] hiç yazılmıyor); borsada stop/tetik emri yok (motor
  kapalıyken koruma yalnız izole teminat); borsa likidasyonu orta fiyattan yazılıyor; ZEC adım büyüklüğü 20 $'lık emri 23 $ yapar.
- Jupiter /swap/v1 bakım almıyor (2 Kas notu) -> /build geçişi.
- Önerilen boyut: spot %8/işlem, işlem başı sapma ~%37 ile kenar %1 ise tam Kelly'nin üstünde; gerçek parada %4.

### F. Sıradaki bakışlar
- 11-11: esik_v2 resmi kapanış (araclar/esik_takip.py). 11-12 23:00: kal_olcum_v1. ≥11-13: seçimli kopya (bekçi karnesi; long/short ayrı).
- 11-17 ara bakış / 11-24 karar: `python araclar/ileri_test_spot_suzgec.py`. O güne dek spot kuralına dokunma.

## 10 Kas 08:10–08:50 — Gerçek paraya geçiş öncesi açıklar (kullanıcı: "Evet, kapat")
Hepsi yalnız GERÇEK modda çalışan kod yolları; sim davranışı ve spot_suzgec_v1 ölçümü değişmedi. Gerçek mod AÇILMADI, hiçbir işlem
gönderilmedi; doğrulama sahte yürütücü/borsa ile testlerde (tests/test_10kas_gercek.py, 42) ve salt okunur uç sorgularıyla.
Gece kontrolü: motor 01:26–08:09 arası 0 hata, 6 döngü takılması (önce günde 50–400).

Kapatılanlar
- **Spot ikinci teklif:** yürütücü kendi aldığı (gönderilecek) teklifi de banda vurur — masa band tavanındaki fiyattan alınacak en az
  tokenı iletir (trader fiyatı yoksa denetlenen teklifin %3 altı); altındaysa işlem HİÇ gönderilmez, sinyal 'bant_ust' atlanır.
  Gerçek alımın zincirdeki kayma sınırı ayrı: `spot.gercek_alim_kayma_bps` 400 (önceden teklif parametresi olan 800 = %8 kabul).
- **Cüzdanda token görünmüyor:** 4–6 sn'lik üç boş okuma pozisyonu sıfırlamıyor; 10 dk sürmeli (dakikada bir deneme, ilk anda uyarı).
- **Süresi doldu kararı** yalnız 300 sn'ye değil işlemin geçerlilik bloğuna bakıyor (blok bilgisi yoksa 15 dk).
- **Helius Sender yanıtı** okunuyor; ret sayılıyor ve kayda geçiyor. Belgeye göre SWQOS-only en az bahşiş 5.000 lamport; ayar 15.000.
- **Kısmi diye gönderilen satış kalanın tamamını sattıysa** pozisyon kapanıyor (kalan=0 ile açık kalıyordu).
- **Gerçeğe geçiş eşiği** dolar cinsinden: `genel.gercek_min_usd` 100 (2 SOL şartı 200 $'lık başlangıcı SOL pahalanınca engellerdi).
- **Kaldıraç kasa mutabakatı:** gerçek kasa = Hyperliquid hesap değeri (dakikada bir okunur; 0 dönen okuma son değeri ezmez), işlem
  tutarı buna göre. Hesap ↔ defter kasası %2'den (en az 2 $) farklıysa uyarı. Hesaba giren/çıkan USDC kasa hareketi olarak yazılır
  (deposit, withdraw, accountClassTransfer, send/internalTransfer; biçim canlı yanıtla doğrulandı).
- **Borsada kendiliğinden kapanan pozisyon** (likidasyon / elle) orta fiyattan ücretsiz değil, kendi kapanış dolumlarımızın
  ortalamasından yazılıyor; dolum okunamazsa ve fiyat likidasyonun ötesindeyse teminat gitti sayılır.
- **Seçimli girişler sırayla** (kilit): eşzamanlı iki açılış sınırı birlikte aşamaz.
- **Gözetmen** motor çökme döngüsüne girerse Telegram'a doğrudan tek mesaj yollar (önceden haber verecek kimse yoktu).

Doğrulanan / ertelenen
- Jupiter `/swap/v1/quote`, `/swap-instructions`, `/swap` bugün çalışıyor (teklif + talimat kurdurma, imza/gönderim YOK). Belgede
  "artık aktif bakım almıyor" notu var, kapanış tarihi yok; yerine `/swap/v2/build` (ücretsiz, tek istekte teklif + talimat; aynı
  parametrelerle 200 döndü). Geçiş 24 Kasım'dan SONRA: sim de aynı teklif ucunu kullanıyor, pencere içinde kaynağı değiştirmek ölçümü bozar.
- Borsa tarafı stop/tetik emri EKLENMEDİ: izole teminatla pozisyon başı en kötü kayıp kasanın ~%5'i (teminat) ile sınırlı; sınanmamış
  tetik emri kodu (iptal edilmeyen eski tetik sonraki pozisyonu kapatabilir) bu riskten büyük. Motor kapalı kalırsa gözetmen uyarır.
- ZEC adım büyüklüğü (20 $ emir 23 $ olur): muhasebe dolan boydan yapılıyor, bırakıldı.
- İlk gerçek işlemler sihirbazın deneme adımlarıyla (0,01 SOL al-sat; ~11 $ BTC aç-kapat) kullanıcı tarafından doğrulanacak.

## 10 Kas 21:10–22:30 — Sistem incelemesi + Chainstack kotası onarımı (kullanıcı: "onaralım, inceleyelim, geliştirelim")
İnceleme (salt okuma): motor 01:26'dan beri hatasız; spot ana 35 kapanış −0,031 SOL (kasa 1,973 SOL; USD düşüşü SOL fiyatından),
süzgeçlerden sonra 20 saatte 1 giriş; seçimli kopya 60 kapanış +2,91 $ (açıklarla +3,33 $), short +8,24 / long −5,34 -> bitiş ölçütü
doldu, toplam > 0 olduğu için kapat YOK. Kaldıraç kasasının +5,37 $'ı eski trend döneminden.

Bulunan arıza: **Chainstack ücretsiz aylık kotası 10 Kas 11:33'te doldu** (HTTP 403, -32005 "monthly quota of Request Units").
- Aday izleyici 11:33'ten beri hiç bağlanamadı (347 cüzdan zincirde izlenmiyordu; yalnız 5 dk'da bir Helius denetimi).
- Kod yalnız 429 'max usage' kotasını tanıyordu: her getTransaction / getMultipleAccounts / simulateTransaction önce Chainstack'te
  2 sn soğuyup sonra herkese açık RPC'ye düşüyordu (oda izleyicinin işlem çözümü dahil -> zincir sinyallerine ~2 sn ek gecikme).
Düzeltmeler:
- `zincir/rpc.py`: 402/403 ya da hata gövdesinde 'monthly quota' / 'usage cap' / 'max usage' = kota (`Rpc.kota_mesaji`); sağlayıcı
  6 sa (`AYLIK_KOTA_SN`) atlanır, istek aynı denemede yedeğe gider; kota dolu iken yedekte hız ≤ 4 istek/sn (herkese açık sınır).
  Sıradan -32005 hız sınırı kota sayılmaz. rpc2 kota anı meta `rpc2_kota_ts`'de (yeniden başlatmaya dayanıklı), günde bir olay.
- `zincir/izleyici.py`: PARÇALI BAĞLANTI. Herkese açık Solana WS bağlantı başına 100 abonelik DENEMESİNDEN sonra 1013 ile kesiyor
  (ölçüldü: 100 kabul, 101.'de kopma). `parca_fn(url)` -> bağlantı başına ≤ 80 cüzdan (`GENEL_WS_PARCA`), kalıcı atama (yeni cüzdan en
  boş parçaya), deneme sayacı 96'yı aşacaksa o parça temiz bağlantı kurar. Ücretli sağlayıcıda parça = 1 (eski davranış).
  Gürültülü cüzdan yalnız kendi parçasını yeniler; açılış/yeniden bağlanma öncelikli denetimi parçanın cüzdanlarıyla sınırlı.
  `durum()` -> parca, parca_bagli.
- `motor.py`: aday WS = Chainstack; kotası doluysa herkese açık WS YALNIZ `rpc.aday_genel_ws` açıksa (varsayılan KAPALI, aşağıya bak).
  Oda WS = Helius -> Chainstack -> (ayar açıksa) herkese açık. WS 403/402 de kota_fn'i tetikler.
- **CANLI DENEME BAŞARISIZ (21:34–21:55):** aday 5 parçayla herkese açık WS'ye bağlandı (347/347 abone) ama IP'nin o uçtaki payı doldu:
  pump akışının 4 bağlantısı da HTTP 429 ile düştü ve toparlanmadı (spotun ana kaynağı ~20 dk kör). Bağlantı fırtınası sırasında
  Helius WS el sıkışması da zaman aşımına düştü (oda ~20 dk bağlantısız). -> `rpc.aday_genel_ws` = False; kota doluyken aday yalnız
  Helius denetimiyle izlenir (11:33'ten beri olduğu gibi, artık 30 sn'lik 403 döngüsü yok).
- **MOTOR DONDU (21:44–21:55):** adres boşken parça döngüsü kurulu olayı temizlemeden `wait_for(olay.wait())` çağırıyordu; kurulu
  olay askıya almadan döner -> olay döngüsü hiç bırakılmadı. Düzeltildi (temizle + 0,5 sn bekle) + `donma_testi`. 21:55'ten beri
  pump 4/4, oda 36 abone, uyarı yok.
- Ders: herkese açık Solana WS pump akışıyla aynı IP payını paylaşır; oraya yeni kalıcı bağlantı eklemek pump'ı tehlikeye atar.
  Aday için gerçek çözüm başka bir ücretsiz WS sağlayıcısı (yeni hesap/anahtar = kullanıcı işi) ya da Chainstack'in ay dönümü.
- `motor.py` (kaldıraç): seçimli kopyaya giren trader'lar (~95) 300 sn'lik lab katmanından 60 sn'lik aday katmanına alındı (giriş
  görme gecikmesi üst sınırı 128–384 sn idi). HL ağırlığı ~+150/dk (ölçülen 454, sınır 1200).
- Test: `tests/test_10kas_parca.py` (yerel sahte RPC + WS sunucusu: 403 kota -> yedek, 250 cüzdan 4 parça, liste değişimi, 1013 sonrası
  yeniden bağlanma).
Not: aday izleme Chainstack açılınca döner (spot sinyal hacmi artar; spot_suzgec_v1 penceresi içinde, kural değişmedi).
Chainstack kotası ay dönümünde (fatura dönemi) açılır; açılınca kod 6 saatte bir dener ve kendiliğinden geri döner.

## 10 Kas 22:10–23:30 — OFİS KALDIRILDI (kullanıcı: "ofis konusunu kapatıyoruz, ofis ve ofisle alakalı tüm detayları kaldır")
Kullanıcı kararları: ajanların işlevleri korunsun (isimsiz arka plan görevleri), 3B dosyalar silinmesin arşive taşınsın.

Kaldırılanlar
- Panel: sağ raydaki canlı ofis (piksel `ofis.js`, Blender `ofis3d.js`, atlas/izo görselleri), kadro sözü balonu, "Ofis" düğmesi
  ve 0 tuşu tam ekran ofis. Menüde "0 Diğer": eski oda sayfaları (Kaldıraç Lab, Spot traderlar, Keşif, Spot/Kaldıraç masası,
  Sistem sağlığı, Telegram, Arşiv) — önceden yalnız ofiste odaya tıklayarak açılıyordu. Makam (patron) ve koridor (gözcü)
  sayfaları çıktı; makamdaki "yeni girişleri durdur" düğmesi Spot / Kaldıraç sekmesi başlığına taşındı.
- Sunucu: `/api/ofis`, `/api/soz/{kod}`, `/api/sahne`, açılışta ofis görseli üretimi (`gorsel/ofis.py` alt süreci).
- Telegram: `/ofis` `/patron` `/flort` komutları, karakter sözleri (~35/gün), patron sahnesi, flört ve kapı (çift) görselleri,
  5 dk kartın üstündeki ofis şeridi. Kalan: işlem bülteni, 5 dk durum kartı, gün sonu, bütün iş komutları.
- Kod: `etre2/ajanlar/` (13 ajan, konsey), `etre2/sozler/`, `gorsel/izo.py` (2067 satır), `gorsel/ofis.py`,
  `araclar/ofis_onizleme.py`; ayarlar `telegram.soz_gunluk/sahne_gunluk/flort_gunluk/ask_saatlik/gece_az`, `ofis.*`.
- Masaüstü: pencere ofis açık/kapalı genişlik geçişi (tek seferlik büyütme kaldı), tepsi "Ofisi göster" -> "Paneli göster",
  başlıklar "Trading Office" -> "Trading". Kurulum kısayolunun adı (`kur.py` AD) bilerek değişmedi (eski kısayol yetim kalmasın).
- Dosyalar (git dışı, 2,7 GB): `FomBot/EtreV2_ofis_arsiv/` (ofis3d Blender sahnesi/render/CC0 varlıklar, web_ofis3d sprite'lar,
  veri/karakter3d, veri/onizleme_ofis, ofis önizleme PNG'leri). Silinebilir.

Korunanlar (`etre2/arkaplan.py`, davranış aynı)
- dakikalık: oda/aday izleyici ve pump akışı kopukluk uyarısı (eski Gözcü), motor.log hata sayımı + 20/sa uyarısı (Denetçi),
  kasa %80+ açıkta uyarısı (Risk; artık olay/Telegram uyarısı — önceden yalnız nottu). `m.saglik()` = eski Denetçi sağlık özeti.
- saatlik: 3 günden eski mumların genel arşive taşınması (Arşivci).
- gece (ml.egit_saat): kol karşılaştırması spot/kaldıraç, spot giriş modeli, puan ağırlığı spot/kaldıraç — aynı fonksiyonlar,
  aynı sıra, aynı `model` anahtarları (kadro.py puana harmanlıyor; spot_suzgec_v1 ön kaydının puan≥45 süzgeci buna bağlı),
  dünün günlüğü + gece rafı.
- ayar: `Motor.ayar_komutu` (panel /api/ayar, /api/durdur, Telegram /ayar /dur /devam) her zaman uygulanır, `oneri` karar
  defterine yazılır, stopu çok gevşeten / kasanın tamamını açığa bağlayan komutta karar notuna uyarı; settings.json dışarıdan
  değişince 'gelistirme' kaydı.
- BİLEREK ÇIKANLAR: ajan notları (`ajan_not` tablosu durur, yeni not yazılmaz), konsey oylaması, ajanların otomatik kural
  önerileri (6 önerinin hiçbiri geçmemişti; ön kayıt penceresinde kuralın kendiliğinden değişmesi istenmez), gece risk
  simülasyonu notu, gecikme anomalisi notu.

Hız
- Arşiv sayfası 60–70 sn -> 0,02 sn: satır kimliksiz `mum` (11,9 M, 48 sn) ve `hl_dolum` (3,4 M, 12 sn) her istekte sayılıyordu;
  artık arka planda 6 saatte bir sayılıp önbellekten, diğer tablolar `max(rowid)` ile (≈).
- Spot masası sayfası 20 sn -> <1 sn: "son 40 karar" sorgusu taraf indeksiyle bütün sinyalleri tarıyordu; `+s.taraf` ile en
  yeniden geriye yürüyüp 40'ta duruyor (aynı sonuç, 5,4 sn -> 0,01 sn).
- Testler: `test_gorsel.py` (ofis yerine kart katmanı + ofis modülleri gitti), `test_10kas_arkaplan.py` (12), telegram/çekirdek/
  8kas/güvenlik güncellendi. 41 dosya, 797 test geçti. Canlı: 23:07 ve 23:2x yeniden başlatmalarında hata yok, bütün sayfa uçları 200.
- Not: uygulama 22:47'de bütünüyle yeniden açıldı (yeni gözetmen ilk açılışta erteleme kilidine bakmaz); o sırada yarım kodla
  açılan motor hatasız çalıştı. Değişiklik bekçisi commit edilmemiş kod dosyaları için Telegram'a uyarı atıyor (commit ile susar).

## 11 Kas 00:00–01:00 — BİLANÇO tasarım sistemi bütün panele ve Telegram'a uygulandı (kullanıcı: "tüm sayfalara, telegramın tüm mesajlarına")
Tasarım tuvali: (özel bağlantı çıkarıldı) (C² · Bilanço satırı; A/B/C ilk yönler karşılaştırma için).
İlke: her işlem üç sayıyla okunur (yatırılan · geri alınan · içeride), K/Z bunlardan çıkar; işlem sonucu ile SOL fiyat etkisi ayrı;
beyaz kâğıt, mürekkep #0A0A0A, 1 px çizgi; renk yalnız anlam (kazanç #15803D, kayıp #B91C1C, spot #1D4ED8, kaldıraç #C2410C);
metin Geist, rakamlar Geist Mono (etre2/web/fonts, OFL, google/fonts deposundan kullanıcı onayıyla indirildi).
Logo "kayık daire": daire dikey boşlukla ikiye bölünür, sol yarı aşağı sağ yarı yukarı kayar; `araclar/logo_uret.py` -> simge.ico,
web/simge.png, web/logo.png. Yazı küçük harf "etre".
- Panel: `terminal.css` belirteçleri açık temaya geçti (bütün sayfalar + ek sayfalar + grafikler aynı dil). Genel sekmesi yeniden:
  özet (toplam varlık · işlem sonucu · SOL fiyat etkisi · bugün), solda Spot sağda Kaldıraç; her tarafta kural etiketleri (giriş /
  çıkış, `durum.kural_ozet` canlı ayarlardan), kasa + bilanço, satır içi SVG kasa eğrisi, 4 ölçü, açık işlemler (yatırılan · geri
  alınan · içeride · K/Z · seviye çubuğu · süre + toplam), kapananlar (kapanış · yatırılan · geri alınan · K/Z · çıkış · süre).
  Spot seviye çubuğu: stop katsayısı ↔ ana para katsayısı, nokta = şimdi, çizgi = zirve. Kaldıraç: likidasyon uzaklığı.
  Taraf genişliği 760 px altına inince container query ile tek sütun / dar sütunlar. Ek sayfa başlıkları cümle düzeni.
- KALDIRAÇ TUTARSIZLIĞI ÇÖZÜLDÜ: kasa "pozisyonlarda" = kalan teminat + açık K/Z; eski tablo ilk teminatı topluyordu (95 vs 104,5).
  Yeni tablo yatırılan / geri alınan / içeride gösterir; içeride toplamı kasa açık değeriyle birebir (95,33 = 95,33 doğrulandı).
- Telegram: yeni çizim katmanı `gorsel/bilanco.py` (Geist, 2x). `kart.py` (5 dk durum + gün sonu) ve `bulten.py` (işlem bülteni)
  yeniden yazıldı; eski piksel katmanı (pui.py, pfont.py, web/glif.json) kaldırıldı. Metin mesajı başlıkları cümle düzeni
  ("Spot · alım", "Uyarı", "Karar"…). Biçim: metinde $13,11 ve +%3,2 (Türkçe), büyük göstergede 372,02 $.
- Testler: test_gorsel yeniden (kart, gün sonu, bülten, boş veri, font/logo dosyaları), test_cekirdek metin başlıkları.

## 11 Kas 00:20–00:40 — Telegram telefon düzeni, kasa eğrisi, işlem durumu, ayrıntılı bülten (kullanıcı)
- Durum kartı telefona göre yeniden: en küçük metin 13 px, işlem satırları iki satır (token + K/Z $ · yatırılan → içeride, geri,
  katsayı/kaldıraç, süre + Türkçe yüzde), her tarafta EN BAŞINDAN BU YANA kasa eğrisi (kesikli: yatırılan, uç nokta: şimdi,
  en düşük / en yüksek), kasa bilançosu satır satır. Açık en çok 8 satır, kalanı "+N işlem daha".
- `durum.durum_etiket`: açık işlemin hali — ana para alındı, N. kademe satıldı, kısmi satış · %X içeride, stopa %Y, zirve Zx'ten geri,
  trader azalttı · %X içeride, likidasyona %L, deneme, 48 sa sınırına N sa / doldu. Panel (Genel) ve Telegram kartı aynı listeyi gösterir.
- Bülten panel işlem ayrıntısı gibi: başlık + tutar, ne olduğunu anlatan bir cümle (ör. ana para: "pozisyonun %67'si satıldı ve
  yatırılan para geri alındı; içeride kalan kısım artık kârdan"), etiket/değer ızgarası (alımda stop ve ana para FİYATLARI,
  kademeler, süre sınırı; kaldıraçta likidasyon ve uzaklığı; kapanışta giriş/çıkış fiyatı, katsayı, zirve, ücret, kira, fonlama).
  Bot olaylara `_poz` (pozisyon satırı) ve `_kural` (canlı çıkış kuralları) ekler.
- Olay metinleri cümle düzeni (Değişiklik / Seçim / Kural bekçisi, Ayar değişti, Spot/Kaldıraç gerçek moda geçti); eski renkler
  (ODA_RENK, ortak.js grafikleri, canli.js, stil.css lider rozeti) yeni belirteçlere eşlendi; ortak grafik ipucu beyaz.
- Testler: 41 dosya, 811 test. Canlı 00:37: etiketler veride, kart 0,48 sn, 0 hata.
- Gerçeğe geçiş incelemesi (salt okunur, alt ajan + doğrulama): ENGEL — fon yok (spot 0,933 SOL ≈ 78 $ < 100 $ eşik, HL 0 $), otomatik
  zarar freni yok (ayar.py'de günlük/toplam zarar anahtarı yok — doğrulandı), seçim bekçisinin kapatma kuralı gerçek/sim ayırmıyor
  (bekci.secim_karnesi sorgusunda gercek süzgeci yok — doğrulandı), anahtarların çevrimdışı yedeği yok, spot_suzgec_v1 ön kaydıyla çakışma.
  RİSK — gerçek öncelik ücreti tavanı küçük işlemde yön başına ≈%0,5'e çıkabilir, satış kayması 1500 bps, borsada stop yok,
  Chainstack kotası dolu (RPC herkese açık uca düşüyor), updateLeverage ilk kez gerçek girişte çalışacak. Strateji: kanıtlı kâr yok.

## 11 Kas 00:50–01:20 — Gerçeğe geçiş engelleri kapatıldı (kullanıcı: zarar freni istemiyor, fon ekleyecek) + kart v2
- Seçim bekçisi gerçek/sim ayrımı: `bekci.secim_karnesi(..., gercek=)` yalnız o anki kaldıraç modunun işlemlerini sayar; gerçeğe
  geçince bitiş ölçütü (7 gün / 60 kapanış, toplam ≤ 0) gerçek işlemlerle baştan sayılır. Karnede `mod`.
- Anahtar yedeği (`etre2/yedek.py`, POST /api/yedek/durum|goster|dogrula, panel: Gerçeğe geç › Anahtarı yedekle): onay metniyle
  anahtar 4'lü numaralı parçalarla gösterilir, rastgele 3 parça sorulur; doğruysa meta yedek_<taraf> = {ok, ts, adres}. Cüzdan
  adresi değişirse yeniden istenir. Anahtar hiçbir yere yazılmaz (test: olay/meta içinde yok). Jeton tek kullanımlık, 10 dk.
- Gerçeğe geçiş sihirbazı yeni kontroller: "Anahtar yedeği doğrulandı" (iki taraf), "Spot ön kayıt penceresi bitti (24.11 03:00)"
  (spot; araclar/ileri_test_spot_suzgec_v1.json pencere.son_ts) -> spot ön kayıt bitmeden gerçeğe geçemez, çakışma yok.
  Kaldıraç ön kayıtları lab verisini ölçer, kaldıraç geçişi pencereyi bozmaz.
- Zarar freni EKLENMEDİ (kullanıcı kararı).
- Kasa eğrisi (panel + Telegram): yatırılanın üstü yeşil, altı kırmızı; uçta CANLI kasa yüzdesi (son seri kaydı geride kalabildiği
  için kasa.kar_zarar_pct), açıklamada en düşük / en yüksek yüzde.
- Telegram kartı v2: 640 px, oran ~1:2,6 (önce ~1:4,5); tek sıra özet; taraf başlığında kasa + yüzde; tek satır bilanço; açık en çok
  6 (en büyük |K/Z|), kapanan son 3; sütun başlıkları tablo başında (yatırılan → içeride / geri · K/Z $ · %).
- Testler: test_11kas_yedek.py (11). 42 dosya, 822 test. Canlı 01:12: 0 hata, yedek/sihirbaz uçları çalışıyor.

## 11 Kas 01:20–02:00 — Gerçek para senaryo denetimi (10.000 $, çekim, arızalar) + düzeltmeler
Üç salt-okuma denetimi (spot gerçek yol, Hyperliquid gerçek yol, işletme dayanıklılığı) + danışman incelemesi. Düzeltilenler:
- Spot çekim: belirsiz kalan aktarım varken aynı talep için yeni aktarım GÖNDERİLMEZ (önceden 60 sn onay görülmezse 30 sn sonra
  ikinci aktarım -> çift çekim riski); aktarım notunda cekim_id, sonradan 'tamam' olan aktarım imzasıyla bir kez kayda geçer
  (json_extract ile aranır); hedef her seferinde güncel anahtar.ana_cuzdan; hata tek olay; _basit içinde durum okuma korumalı.
- 'Fazla para' talebi her parçada yeniden hesaplanır (kasa tavanın altına inince kapanır), kasada 2 işlemlik nakit bırakılır,
  işaret hata notunda korunur. Kaldıraç GERÇEK çekimi bot yapmaz: talep reddedilir, yol tarifi (HL › Withdraw › Arbitrum USDC);
  elle çekimi kal_yatirma_tara 'cekim' olarak yazar. Telegram /cek hata metnini döner (önceden yakalanmamış ValueError).
- Büyük kasa: spot.maks_islem_usd 500 $, spot.maks_lik_pct %1 (tutar ≤ likiditenin %1'i), spot.maks_satis_etkisi_pct %5 (yalnız
  GERÇEK modda; sim ön kayıt kuralı 24.11'e dek değişmez). Tavanlar bugünkü sim kasada bağlamaz (100 $ kasa testi).
- Spot gerçek satış başarısızlığı: üstel bekleme (10->20->40… ≤120 sn), tam çıkışta kayma 15 -> 25 -> 40 %, uyarı 1./3./6./her
  10. denemede (6.: elle bak). Sayaç güncel durum_json'a yazılır (bekleyen_satis izi korunur -> çift satış yok; test var).
- HL: kapatma kayması yeniden denemede 1 -> 2 -> 4 -> 8 %, uyarı tekilleştirildi (10 $ altı notu); girişte boy yukarı yuvarlanır;
  artan nonce; bilinmeyen coinde liste yenilenir; deneme emri izole 2x; fiyat yokken seçim 48 sa sınırı çalışır; hesap durumu
  geçersizse 'borsada yok' sayılmaz; hesap_mutabakat: defterde açık / borsada yok (geçerli yanıt, ≥4 dk iki okuma) VE kapanış
  dolumu varsa kapatma sırasına alır, yoksa uyarır; hesap değeri 0 yalnız açık pozisyon yokken ve 5 dk sürerse kabul.
- RPC: yürütücü ayrı Bolusum(oncelikli) -> rpc2 kotası doluyken işlem yolu çağrıları Helius'a (diğer trafik yedekte).
- Dışarıdan yatırma taraması: until ile sayfalı (5×100), okunamayan imzada işaretçi durur (20 turda okunamazsa uyarıp geçer),
  gerçeğe geçişte işaretçi son imzaya yazılır.
- Gözetmen: motor 20 sn'de bir veri/kalp.json yazar; 10 dk'dan eskiyse motor taskkill /T ile öldürülür, Telegram, yeniden
  başlatma; sert sonlandırma süreç ağacıyla (önceden yalnız venv başlatıcısı ölüyor, motor sahipsiz kalıyordu); sahipsiz motor
  kapanmazsa kalp pid'i (python ise) öldürülür. NOT: calistir.py değişikliği gözetmen YENİDEN BAŞLAYINCA (uygulama yeniden
  açılınca) devreye girer. genel.nabiz_url (boş = kapalı): dış nabız (healthchecks.io gibi) 2 dk'da bir GET.
- Testler: test_11kas_gercek.py (35), test_spot_gercek +2, test_surec kalp/agac yalıtımı. 43 dosya, 859 test.
Kullanıcıya kalanlar (kod dışı): HL agent (API) cüzdanı (ana anahtar sıcak kalmasın), Görev Zamanlayıcı ile açılışta başlatma
(parola saklı; S4U DPAPI'yi çözemez), BIOS 'AC gelince aç', healthchecks URL, ana cüzdan adresi, HL'ye ≥300 $ ile başlama
(10 $ en küçük emir), Jupiter /swap/v2 göçü (24.11 sonrası). Saat: w32time artık çalışıyor, sapma ~0,03 sn (eski not geçersiz).

## 11 Kas 19:30–20:00 — Dış nabız, Jupiter v2 göçü, DB yedeği onarımı, kaldıraç sınır araştırması
- Dış nabız AÇIK: genel.nabiz_url = healthchecks.io ping adresi (2 dk'da bir). Servis tarafında süre/tolerans kullanıcıda (öneri 5/10 dk).
- **DB YEDEĞİ BOZUKTU (regresyon, 11 Kas 00:50 oturumu):** motor.__init__'te `self.yedek = Yedek(self)` (anahtar yedeği) günlük DB
  yedeği METODUNU eziyordu -> 18:06'dan beri "'Yedek' object is not callable"; 11 Kas'ın günlük yedeği alınmadı. Öznitelik
  `anahtar_yedek` oldu (motor, sunucu, gercek). Test: Motor'da hiçbir öznitelik bir metodu ezmez (test_11kas_v2).
- **Jupiter Swap V2** (kullanıcı: ileri tarihli göç beklemesin): gerçek takas önce GET /swap/v2/build (tek istekte teklif + talimat;
  taker, slippageBps, computeUnitPricePercentile=veryHigh, maxBytes = 1232 − 130/60). İşlemi biz kurarız: CU sınırı simülasyonla
  (1,4 M ile simüle, tüketim×1,15 + 3000), Jupiter'in birim fiyatı _oncelik bütçesiyle sınırlı (fiyat talimatı yoksa 100 bin
  lamport taban), Sender bahşişi, adres tabloları yanıttan (RPC'siz), kendi blok özetimiz. Bant aşımı -> gönderim yok; v2'nin
  her başka hatası (HTTP, eksik alan, boyut, simülasyon) -> eski /swap/v1 yolu. Kapatma: spot.jup_v2 = false. Sim teklifleri
  (/swap/v1/quote) DEĞİŞMEDİ -> spot_suzgec_v1 ölçümü bozulmadı. Canlı kuru deneme (imzasız, gönderimsiz): fonlu bir adresle
  SOL->JUP v2 işlemi simülasyonda hatasız (CU ~250 bin, 1055–1080 bayt); maxBytes'sız bir rotada işlem 1776 bayta çıkmıştı.
  tests/test_11kas_v2.py (19).
- Fiyat: iki kaynak sürekli çelişince (98sMhvDw 72 / 357 bin) 'şüpheli sıçrama' uyarısı token başına 10 dk'da bir (günde 255 satırdı).
- Spot kaçan işlem bakışı: son 24 sa 0 ana giriş. ≥3000 $ alımlar puan/trend/açık/geç sinyal süzgeçlerinde; akış sinyalleri 3 Kas'tan
  beri sabit ~20 sn gecikmeli (ücretsiz herkese açık WS), aday izleyici Chainstack kotası yüzünden kapalı (ay dönümü). Kural 24.11'e
  dek değişmez. Açık spot: Fartcoin (9 Kas 22:41, 48 sa sınırı 11 Kas 22:41), CYBERLEEK.
- KALDIRAÇ 10 POZİSYON ARAŞTIRMASI (değişiklik YAPILMADI):
  * Canlı lab (6 Kas 21:00–11 Kas, gerçek gecikme): açılan 73 kapanış kaldıraçsız ort +%0,31 (medyan +0,67); secim_siniri ile
    atlanan 96: ort −%1,02 (medyan +0,58, t −1,2), net_siniri 33: −%0,67. Ortalama birkaç −%30..−%50'lik kuyrukla belirleniyor.
  * Arşiv geri sınaması (36 gün, 2.214 uygun açılış, trader'ın kendi fiyatı, yalnız kapanmış turlar = iyimser): N=10/net4 alınan
    +%0,42 vs atlanan +%0,70; N=20/net8 alınan +%0,53 (t 3,3); %0,15 kopya kesintisinde sıra aynı. AYNI pencerede geri sınama
    atlananı iyi, canlı lab kötü gösteriyor -> fark fiyat/gecikme/kapanmamış tur yanlılığından; N'yi artırmak için kanıt yetersiz.
  * Trader skoru (14 g kırpık ort): geri sınamada üst dilim iki yarıda da iyi (+%1,51 / +%0,80), min skor %1 iki yarıda +%0,67;
    canlı labda desteklenmiyor (skor ≥%1: açılan −%0,22, atlanan −%0,06; %1–1,5 dilimi +%1,44 n34). Benzerlik filtresi bulunamadı.
  * Not: N büyürse işlem boyu kasa/(N·2) teminat -> N=20'de 300 $ HL kasada ~15 $ notional (10 $ en küçük emre yakın).
- 20:00 kullanıcı "Kilidi kaldır": gerçeğe geçiş sihirbazındaki "Spot ön kayıt penceresi bitti (24.11)" kontrolü KALDIRILDI
  (etre2/gercek.py). Spot artık diğer kontroller (bakiye, anahtarlar, 0,01 SOL deneme, anahtar yedeği) geçince gerçeğe geçebilir.
  Bedeli: pencere içinde geçilirse spot_suzgec_v1'in ana masa K/Z ölçütü gerçek tutar/dolumla karışır; lab ölçümleri etkilenmez.
- 20:10 kullanıcı: "limit kalsın, daha seçici olup ort. ~8 açıkla sınıra hiç takılmayalım". Araştırma (değişiklik YOK): gerçek
  gecikmeli kaldıraç lab gölgeleri 19 Eki–11 Kas (22,9 gün), seçim uygunluğu arşiv 14 g skoruyla yeniden kuruldu, 10 koltuk
  doluluk simülasyonu. Bugünkü kural: 334 alınan ort −%0,31 (ort açık 9,2, zamanın %60'ı sınırda); SINIRSIZ: 661, ort −%0,72 ->
  sınır yüzünden kaçanlar ortalamada DAHA KÖTÜ. Ort. açığı 8'e indiren süzgeçlerin hiçbiri sonucu iyileştirmedi: arşiv skoru
  >%1/1,2/1,5/2 (−0,45..−0,96), kopya (lab) skoru, trader kaldıracı, inanç (poz/hesap), poz ≥500/1500/3000 $, "7+ açıkken yalnız
  yüksek skor" (−0,42..−0,71). Tek artı: yalnız short +0,25 (piyasa yönü, kural değil). Not: lab yeniden kurulumu 6 Kas sonrası
  −%0,25 veriyor, gerçek ana masa +; mutlak düzey güvenilmez, karşılaştırma görece. Betik: oturum scratchpad secici.py.
- 20:30 kullanıcı "Evet, kur" — PİYASASIZ KARNE: bekci.piyasasiz(): yön dengeli = (long ort + short ort)/2 (piyasa etkisi β'dan
  bağımsız silinir), BTC'den arındırılmış − 1 standart hata. Geçme: ≥60 kapanış, her yönde ≥15, ikisi de > 0. Karne metni + panel
  (terminal.js) gösterir. Gerçeğe geçiş sihirbazına kaldıraç kontrolü: "Seçim karnesi piyasadan arındırılmış artıda" (bekçinin son
  sim karnesi). GERÇEK modda bitiş: ölçüt dolunca toplam ≤ 0 YA DA yön dengeli ≤ 0 YA DA BTC'den arındırılmış ≤ 0 ise kapat;
  sim'de eski ölçüt (veri toplamaya devam). Şimdiki değer: yön dengeli +%0,24, BTC'den arındırılmış +%0,23 ± 0,25 -> GEÇMEDİ.
  Test: test_11kas_v2 (+4). 883 test.
- 20:45 Chainstack / ücretsiz sağlayıcı araştırması (kullanıcı). Etki: aday WS sinyali günde ~6.800 -> ~930 (Helius denetimi
  +1.350, akış +1.570 kısmen telafi); pump akışı (~39 bin/gün) etkilenmedi; aday->oda geçişi ~85/gün -> 61. Chainstack 3 M RU
  WS bildirimiyle değil, Bolusum'un ikinciye yönlendirdiği RPC çağrılarıyla (getTransaction, getMultipleAccounts, …) bitiyor ->
  ay dönümünde açılsa da ~10 günde yine biter. Helius'a taşımak riskli (24 ve 27 Eki'de 'max usage' ile doldu; oda izlemesi de
  Helius'ta). Öneri: Alchemy ücretsiz (30 M CU/ay, WS 1.000 abonelik/bağlantı, Solana WS bayt başına 0,0002 CU) — kullanıcı
  kaydolursa aday WS + aday işlem çözümü oraya; ölçüm 1 gün dashboard'dan. PumpPortal subscribeAccountTrade ücretli (0,01 SOL /
  10 bin olay). Helius webhook ücretsiz ama herkese açık HTTPS uç (tünel) gerektirir.
- 21:00 YAN RPC (rpc3, kullanıcı "ekleyelim"): anahtar.rpc3_http / rpc3_ws (ayar DEFAULTS); motor.rpc3 (rps 6: ücretsiz 300 CU/sn,
  getTransaction 40 CU); aday WS önce rpc3 (kota dolu değilse) sonra Chainstack; _AdayRpc işlem çözümü önce rpc3, hata -> eski yol;
  rpc3 kota olayı günde bir. Panel Denetim › "Yan RPC (Alchemy) anahtarı gir" -> POST /api/anahtar/rpc3 (değer günlüğe/olaya
  yazılmaz). Alchemy: HTTP https://solana-mainnet.g.alchemy.com/v2/KEY, WS wss://solana-mainnet.streaming.alchemy.com/v2/KEY
  (belge), logsSubscribe mentions destekli. Kullanıcı anahtar verdi ama uygulamada SOLANA_MAINNET kapalı -> açılınca ayara yazılacak.
- 73 $'lık trader pozisyonu (LIT, trader hesabı 58 $) sorusu: lab (gerçek gecikme, 22,9 g) trader poz $ dilimleri: 0–100 −%0,54
  (n83), 100–250 −%1,43 (n56), 250–500 −%0,57, 500–1000 −%0,46, 1000–3000 +%0,28 (n344), ≥3000 −%0,79 (n1120); doğrusal ilişki
  yok. Sim: poz ≥100 $ süzgeci −%0,04 vs bugünkü −%0,32 ama yarılar +0,12/−0,25 -> kanıt yetersiz, eklenmedi.
- 21:20 Alchemy canlı deneme: HTTP (getSlot, getSignaturesForAddress, getTransaction v1) ÇALIŞIYOR; ücretsiz planda Solana WS YOK
  (g.alchemy: logsSubscribe/accountSubscribe/programSubscribe 'Method not found'; streaming.alchemy.com 403). -> rpc3 WS yalnız
  anahtar.rpc3_ws açıkça verilirse; rpc3 = aday işlem çözümü (Chainstack'i bitiren çağrılar). anahtar.rpc3_http settings.json'da.
  Aday WS hâlâ Chainstack ay dönümünü bekliyor; ay dönümünde Chainstack kotası artık yalnız WS'ye harcanır.
- 21:25 KULLANICI KARARI (kanıt nötr): kaldıraç seçim girişinde trader açılışı < kaldirac.secim_min_trader_usd (250 $) ya da trader
  hesabı < secim_min_hesap_usd (1.000 $) ise 'kucuk_islem' / 'kucuk_hesap' ile atlanır (lab gölgelemeye devam). Açık LIT (73 $ /
  hesap 58 $) kendi kuralıyla kapanır. test_secim +2, 885 test.
- İncelenen sayfalar (snyk, x.com alex_atoms, skillselion, moneyflock, learnwithmeai): beceri listeleri/tanıtım; kopya ticaret için
  test edilebilir yöntem yok. agiprolabs/claude-trading-skills copy-trading SKILL.md okunamadı (skillselion yalnız taslak).

## 12 Kas 00:00 — becerilerle genel inceleme (kullanıcı: "tüm programı ve tasarımı elden geçir")

Kurulan beceriler: claude-security, security-guidance, pyright-lsp, Trail of Bits (insecure-defaults, dimensional-analysis,
property-based-testing, supply-chain-risk-auditor, differential-review, static-analysis, modern-python yalnız klasör), Anthropic
Data, playground, pr-review-toolkit, modern-web-guidance, K-Dense statistical-analysis / scientific-visualization / matplotlib,
walk-forward-validation, superpowers (systematic-debugging, verification), wshobson python becerileri, webapp-testing,
Jupiter belge MCP. Dış araç: semgrep, ruff, playwright (pipx; .venv'e dokunulmadı), SEMGREP_SEND_METRICS=off.
Taramalar: ruff (48 uyarı; B023 kapanışları yanlış alarm), pyright (104; para yollarındakiler yanlış alarm), semgrep ÇALIŞMADI
(Windows'ta semgrep-core kural doğrulaması hata veriyor; WSL gerekir) + 4 salt-okur denetim (güvenlik varsayılanları, sessiz hata / gerçek para, asyncio, birim/ondalık). Kod yedeği
scratchpad'de (yedek_12kas_once). Sim kuralları / ön kayıtlar DEĞİŞMEDİ: yalnız gerçek mod yolları + altyapı + görünüm.

UYGULANDI (test_12kas_inceleme 32 test; eski testler güncellendi; 918 test):
- Güvenlik: /api GET'leri Sec-Fetch-Site cross-site/same-site ise 403 (başka site <img> ile ağır uçları tetikleyemez);
  çekim adresi DEĞİŞİRSE gerçek çekim 12 sa bekler + önem 3 uyarı (meta ana_cuzdan_degisti); anahtar her gösterildiğinde
  Telegram uyarısı (10 dk'da bir); Telegram'dan telegram.* ve genel.nabiz_url değişmez (liste boşken yönetici ele geçirme);
  düzenlenen eski Telegram mesajı komut olarak yeniden çalışmaz.
- Gerçek para: kesin başarısız gerçek satışta bekleyen_satis izi silinir (stop ~3 dk kilitleniyordu); mutabakat geçerlilik
  bloğu biliniyorsa yalnız okunan blok yüksekliğiyle + işlem bir kez daha aranarak 'süresi doldu' der (kota/yedek RPC null ->
  çift çekim riski); yeniden gönderimde 'insufficient' kesin hata sayılmaz; boş getBalance yanıtı hata (kasa 0'a inmez);
  belirsiz HL emri yanıt biçimi denetlenir + 2 dk dolmadan iptal edilmez; gerçek modda geri satış teklifi / arz kontrolü
  okunamazsa alım yok (sim aynı); gerçeğe geçişte son imza okunamazsa geçiş durur.
- Asyncio: HL izleyicide adres başı okuma kilidi (yoklama + WS tetiği aynı anda okuyunca eski yanıt sahte close/open
  üretebiliyordu); WS tetik kuyruğu adres başı birleşir; dolum arşivi hatası WS'yi düşürmez; işlenemeyen zincir imzası
  denetimde ≤3 kez yeniden denenir; arkaplan eğitim adımı hatası görevi öldürmez; HL WS geri çekilmesi 60 sn ayakta kalınca sıfırlanır.
- Tasarım: panelde dar ekran düzeni (≤1180 üst çubuk iki satır, ≤900 olay akışı çekmece + varsayılan kapalı, KPI 2 sütun,
  ≤560 sade üst çubuk) — önceden telefonda içerik ince şeride sıkışıyordu; kart 'Bugün' alt yazısı kesilmiyor; karar
  defterinde null ayar '(boş)'; yinelenen sözlük anahtarları (kurallar 'elle', odalar 'esik') temizlendi.

ONAY BEKLEYEN (davranış/boyut değiştirir, uygulanmadı):
- Panel POST'ları için açılışta rastgele jeton (yerel süreç / tarayıcı eklentisi anahtar gösterme ucunu çağırabiliyor).
- Kaldıraç marj tabanı maks_kaldirac ile hesaplanıyor, emir gerçek kaldıraçla: küçük kasada tavanlar ~2x az ölçüyor.
- Maruziyet tavanı spotta değer, kaldıraçta teminat üzerinden (farklı anlam).
- Spot boyutlamada SOL tamponu 0,0025, gerçek alımda 0,004 (aradaki girişler 'yetersiz bakiye' ile iptal).
- HL kısmi kapanış / ana_para belirsiz sonucu defterle kayabilir (azalt_bekle işareti gerekir).
- _sinyal_yaz_bekle SQLite meşgul beklemesi olay döngüsünü 10 sn'ye dek kilitleyebiliyor (kısa busy_timeout).
- motor.kapat görevleri beklemeden kapanıyor; bazı görevler Gorevler dışında.
- Çekim adresi değişince 12 sa bekleme (UYGULANDI, isterse kaldırılır): meta ana_cuzdan_degisti silinirse ya da
  eski adrese dönülürse... (eski adrese dönmek de 'değişiklik' sayılır; meta silinmeli). /cek yanıtı beklemeyi söylemiyor.
- mutabakat: işlem zincirde bulunup durum okunamazsa her 20 sn rpc.tx yeniden çağrılır (kota).
- Token-2022 ölçekli mintlerde ui->ham dönüşümü; SOL/USD 150 $ sabit yedeği yaşsız.
- 23:20 kullanıcı "Güvenli olanları uygula" (onay listesinden gerçek-mod / altyapı olanlar; sim kararı değiştirenler hariç):
  gerçek modda spot boyut tamponu 0,004 SOL (alımla aynı; sim 0,0025 kaldı); kaldıraç kısmi kapatma sonucu belirsizse
  azalt_bekle izi -> belirsiz_coz ≥60 sn sonra hesapla eşleştirir (doldu: defter azaltılır; dolmadı: iz silinir, ana para
  a=0 ile yeniden denenir), kesin dolmayan ana para da yeniden denenir; _sinyal_yaz_bekle denemede busy_timeout 250 ms,
  40 deneme (döngü 10 sn donmaz); motor.kapat iptal edilen görevleri 5 sn bekler; mutabakat zincirde bulunan işlemi 10 dk
  yeniden aramaz (kota). test_kaldirac +4 davranış testi, test_12kas_inceleme 37; 927 test. Motor 23:18 yeniden başladı, hata yok.
  UYGULANMADI: panel jetonu (yerel süreç sayfadan jetonu okuyabildiği için anlamlı koruma değil; asıl koruma ayrı Windows
  hesabı), kaldıraç marj tabanı / maruziyet anlamı / SOL 150 $ yedeği (sim boyutunu değiştirir).
- 23:30–00:00 GEÇ SİNYAL (kullanıcı: "sinyaller hep 20 sn geç olduğundan atlanıyor"; "15 sn geç gelse bile satmamış ve hâlâ aldığı
  yerdeyse girelim"). Ölçüm (6 sa): zincir-pump medyan 16,5 sn (p90 40), akis 20,5, zincir-ws 1,2, zincir-denetim 149;
  24 sa'te 84 gec_sinyal atlamasının 72'si fiyatsız akış. NEDEN 1: FOMO 1 Kas'tan beri ÜÇ anahtara da delaySeconds=15
  (ücretsiz çözüm yok). NEDEN 2: herkese açık mainnet-beta WS bağlantı başına ~126 mesaj/sn veriyor, pump.fun daha çok
  üretiyor -> gecikme bağlantı yaşıyla büyüyor (0-20 sn 5-10 sn, 40-60 sn 27-41 sn), sunucu ~55 sn'de koparıyor; işlemesiz
  okumada da aynı (131 KB/sn) -> istemci değil sunucu sınırı. Saat farkı 0-1 sn.
  UYGULANDI: akış alımı txHash'ten zincirde fiyatlanır (motor._akis_zincir: trader_takas -> fiyat_usd; getTokenAccountsByOwner
  ile trader bakiyesi, alımdaki bakiyenin yarısından azsa ekstra.trader_satti_gec -> masa 'trader_satti' atlar). Fiyatlı
  akış sinyali masa bandıyla karar verir (maks_gecikme_sn, gecikmede en çok +%2,5); lab'ın 15 sn akış kuralı değişmedi.
  İlk 15 dk: cüzdanı bilinen 9/9 akış alımı fiyatlandı, 1'inde trader çoktan satmıştı (bakiye 0). Cüzdansız 6'sı fiyatlanamadı
  (imzacı yolu tutmadı; eski davranış). Lab zincir listesinde kopyalanabilir (puan ≥ kopya_min_puan) trader'lar öne.
  DENENİP GERİ ALINDI: aday izleyici herkese açık WS'te (rpc.aday_genel_ws) + pump 1+1: aday sinyali medyan 7,2 sn'ye indi ama
  6 bağlantıda 70+ kopma ve 429 (pump1 düştü); 4 bağlantıda (aday 160 cüzdan) da 89 kopma -> ayarlar eski (aday_genel_ws
  false, pump 2+2, aday 100, lab 250), 23:59 yeniden başlatma, 4 bacak bağlı. Ücretsiz uçta aday WS sürdürülemiyor.
  test_12kas_inceleme +7 (44), 934 test.
- 00:10 FOMO ZİNCİR BACAĞI (kullanıcı: "FOMO haricinde takip edebileceğimiz başka bir şey var mı"). Her FOMO uygulaması
  işleminin ücretini FOMO aktarıcısı (FOMO_ROLE AgmLJB…) öder -> logsSubscribe mentions [FOMO_ROLE] herkese açık uçta ~10 işlem/sn
  (pump.fun tümü ~126+/sn sınırını aşıyor), %74'ü pump.fun/PumpSwap olayı taşıyor (trader cüzdanı + mint + tutar logda; RPC
  gerekmez), ölçüm medyan 2,4 sn p90 5 (FOMO API 15-20 sn). 90 sn'de 316 FOMO trader'ı, 21'i bizde kayıtlı. pumpakis'e 'fomo1'
  bacağı (pump_akis.fomo_baglanti 1); imza tekilleştirmesi yinelenenleri eler; FOMO bacağı pump/amm 'geride' kıyasına girmez,
  kalite uyarısında ayrı (fomo_zincir_gecikme). Canlı 6 dk: 5 bacak bağlı, 1 kez 429, fomo1 ham medyan 5,0 sn. 938 test.
  Araştırılan diğer kaynaklar: PumpPortal subscribeAccountTrade (ücretsiz mi ücretli mi belirsiz; önceki not: 0,01 SOL / 10 bin
  olay), PumpDev ücretsiz anahtar 50 bin işlem mesajı/ay (yalnız pump), Solana Tracker WS €397/ay, Bitquery akış 99 $/ay,
  MadeOnSol ücretsiz 5 dk gecikmeli. FOMO'nun resmi API'si yok (fomoapi.io / Provadata / FomoLens gayriresmî).

## 12 Kas 08:00–08:30 — VERİTABANI TAKILMASI (8 saat sinyal/işlem/Telegram yok)
- Belirti: 00:26'dan sonra Telegram sustu, işlem açılıp kapanmadı. Motor süreci canlı, kalp.json taze (gözetmen sağlam sandı).
- Kök neden: ana bağlantının yazımı 'database is locked' alınca Python sqlite3'ün örtük BEGIN'i AÇIK kaldı; sonraki SELECT anlık
  görüntüyü 00:26'da sabitledi. Başka bağlantılar (kadro iş parçacığı) yazdıkça ana bağlantının her yazımı SQLITE_BUSY_SNAPSHOT
  aldı (meşgul beklemesi işe yaramaz), okumalar eski veriyi gördü, haberci meta_yaz'da her turda çöktü, WAL 724 MB'ta kaldı.
  Muhtemel tetik: 12 Kas 00:11 değişikliği (_sinyal_yaz_bekle busy_timeout 250 ms) kilit hatasını sıklaştırdı; hata eskiden beri gizliydi.
- Düzeltme (db.py): x/xmany/sil hata anında geri alır; q/one/val/yazım öncesi tx() dışı açık işlem = sızıntı -> geri alınır;
  tx() iç içe sayaçlı, ROLLBACK asıl hatayı örtmez. Sayaçlar: DB.son_yazma_ok / yazma_hata / sizinti.
- Bekçi (motor.db_saglik, nabiz 20 sn'de bir): 3 dk yazamama -> zorla geri alma; 10 dk -> veritabanından bağımsız doğrudan
  Telegram + veri/motor_db_takildi.txt + çıkış kodu 3 (gözetmen yeniden başlatır). Dış nabız (healthchecks) artık DB yazamıyorsa
  veya 20 dk sinyal kaydı yoksa GİTMEZ -> dış izleme de alarm verir.
- tests/test_12kas_db_kilit.py (21), toplam 959 test.
- VERİ BOŞLUĞU: 12 Kas 00:26 – ~08:20 sinyal kaydı yok; sim pozisyonları bu sürede yönetilmedi, yeniden başlamada güncel fiyatla
  işlenir (stop/hedef seviyesinde değil). spot_suzgec_v1 ve kaldıraç ölçümlerinde bu pencere bozuk sayılmalı.
- 08:35 KAÇIRILAN KALDIRAÇ ÇIKIŞLARI: boşlukta AERO trader'ı 02:18'de tamamen kapatıp yeniden açmış, SPX 03:47'de %71 azaltmış;
  bizde ikisi %100 açıktı (kal_mutabakat yalnız anlık pozisyona bakıyordu). Yeni motor.kal_dolum_mutabakat (kal_mutabakat içinde, 5 dk):
  ana defter seçimli kopya pozisyonlarında trader'ın açılışımızdan beri (son 15 dk hariç) dolumlarından beklenen kalan oran; bizdeki
  etkin oran (kalan/miktar × (1−bek_az)) 5 puandan fazla yüksekse fark uygulanır. Sonuç: AERO kapandı (−0,88 $), SPX kalan 10 $ altı
  kırıntı olduğundan tamamen kapandı (−1,11 $). ENA/GRASS/INJ/MERL/WLFI/ZEC trader'da sürüyor, dokunulmadı. test_12kas_dolum_mutabakat (13), 972 test.

## 12 Kas 18:20–19:00 — Genel kontrol: işlemler, kaldıraç büyüklük/hesap örüntüsü, HL yoklama hızı, temizlik, bellek/token
Kullanıcı: "sistemi, son açılan/kapanan işlemleri incele; kaldıraçta belirli para / belirli hesap üstü işlemlerde kazandırma örüntüsü
var mı; iyileştirme araştır; klasörü temizle; RAM ve token kullanımını optimize et". Sim giriş/çıkış kuralları DEĞİŞMEDİ.

DURUM (18:20): spot 2,00 -> 2,28 SOL (42 kapalı, 17 kârlı; gerçekleşen +0,281 SOL, en iyi 3 hariç −0,199: kâr mihao +0,352'den),
kaldıraç 200 -> 208,7 $ (seçimli kopya 92 kapalı +3,98 $: long −5,4 / short +9,4; kalan +9,4 $ trend döneminin elle kapanışları).
Bekçi: seçimli kopya BTC'den arındırılmış +%0,07 ± 0,25 / işlem (sıfırdan ayrılmıyor). Günlük 08:30'dan beri temiz (saatte 2–14
uyarı; hepsi bilinen: pump gecikmesi, HL WS kopması, yetim payı %10). Chainstack WS 14:17'den beri 403 (aylık kota) -> aday zincir
izleyicisi kapalı, spot girişleri akıştan ~20 sn geç (bugünkü 4 giriş de 'akis'); ücretsiz çözümü yok.

BULUNAN + DÜZELTİLEN (altyapı):
- HL yoklama darboğazı: `KaldiracIzleyici.calis` okumaları tek tek bekliyordu (~0,33 sn/istek = 3,05 okuma/sn; 806 trader için gereken
  ~7,3/sn). Bütün katmanlar ~2,4 kat geç okunuyordu: aday 60 -> ~145 sn, lab 300 -> ~720 sn; seçimli kopya girişlerinin görme gecikmesi
  140–150 sn (pozisyon.gecikme_sn). Düzeltme: en çok `lab_kaldirac.poll_eszamanli` (3) eşzamanlı okuma (HL ağırlık bütçesi 900/dk aynen
  sınırlar, adres başı kilit sırayı korur) + `kaldirac.trader_kopya` kapalıyken 'oda' durumlu trader'lar aday hızında (kopyalanmıyorlar;
  15 sn'lik yoklamaları kapasitenin üçte birini yiyordu). Ölçüm: 6,4–8,0 okuma/sn, ağırlık 744–862/dk, hata 0. Bütçeye yakın: HL 429
  görülürse `poll_eszamanli` 2'ye ya da `lab_poll_sn` 400'e çekilir.
- Kırıntı azaltma: `_azalt` kalanın tamamı 10 $ altındayken trader azaltmasını sonsuza dek biriktiriyordu (AERO: trader %97 azaltmış,
  bizde 9,96 $ açık; GRASS %52). Yeni: kırıntı (<10 $) + biriken azaltma ≥ %50 -> tamamı kapanır; `kal_dolum_mutabakat` bekleyeni
  ≥ %50 olan pozisyonu yeniden değerlendirir. AERO ve GRASS 18:40 yeniden başlatmasında kapandı. tests/test_12kas_kirinti.py (7),
  test_12kas_dolum_mutabakat güncellendi; 48 dosya 980 test.
- `/api/bellek`: canlı süreç özel/çalışma belleği, türe göre nesne sayıları, ≥1 MB kaplar (elle çağrılır).

KALDIRAÇ ÖRÜNTÜ ARAŞTIRMASI (araclar/kontrol_kal_oruntu.py; lab 14.776 gölge, 819 trader, 19 Eki–12 Kas; sonuç kaldıraçsız fiyat
getirisi, BTC hareketi çıkarılmış, GA trader kümeli bootstrap, iki zaman yarısı ayrı):
- İşlem büyüklüğü tek başına ayırmıyor: 0–250 $ −0,11 · 1–5k +0,04 · 25–100k −0,11 (GA<0) · 100–500k −0,06 · 500k+ −0,04.
- Hesap büyüklüğü tek başına ayırmıyor: bütün bantlar −0,10..−0,02.
- "İşlem ≥ X ve hesap ≥ Y" taraması (30 eşik): en iyisi hesap ≥ 1 M $ ve işlem ≥ 25k $ +0,16 (n509, 33 trader, yarılar +0,04/+0,26,
  GA [−0,01, +0,41]) — 30 eşikten seçildi, GA sıfırı kesiyor: kural için yetersiz.
- Sağlam olan eleme yönü: trader kaldıracı 11–20x −0,14 ve 21x+ −0,09 (GA<0, iki yarı, iki yön); inanç (işlem $/hesap $) 1,5–5 −0,11
  ve 5+ −0,11 (GA<0); küçük hesap (<10k) + büyük işlem (10–100k) −0,20 (GA<0). Ön kayıtlı kal_olcum_v1 (pencere bu gece kapanıyor):
  KÂRLI ADAY hücre yok, tek ZARARDA hücre inanç ≥%300 / 10–100k (n629, 5x'te −%1,40, GA üst −0,07) — aynı sonuç, bağımsız ölçüt.
- Ana masa (seçimli kopya, 101 işlem): inanç ≥1,5 n28 −1,69 $ (w%43) / inanç 0,5–1,5 n13 +4,12 / diğerleri ≈0; trader hesabı
  10–100k n41 +6,94, 100k–1M n11 −3,30 (n küçük). Seçim sınırıyla atlananların lab ikizi −%0,33 (sınır kâr kaçırmıyor).
- ÖNERİ (kullanıcı kararı, uygulanmadı): seçimli kopyada inanç ≥ 1,5 açılışları ele (`secim_maks_inanc`); kâr kuralı değil, zarar eleme.

TEMİZLİK: silindi — settings.json.bak_nabiz (anahtar kopyası), pip.log, .ruff_cache, kök/tests/araclar __pycache__, bakım yedeğinin
artık -wal/-shm dosyaları, veri/onizleme'deki 6 eski deneme dosyası. Sorulacak (kullanıcı verisi, ~31 GB): veri/yedek eski sıfırlama
ve bakım yedekleri (7,8 GB), veri/eski_deneme (0,9 GB), FomBot/fomokiller (6,5 GB) ve EtreV1_Arsiv (5,9 GB; aynı verinin iki kopyası,
v1 tabloları arsiv.db'de), EtreV2_ofis_arsiv (2,7 GB).

TOKEN / BELGE: DURUM.md'nin Ekim bölümleri DURUM_arsiv_ekim.md'ye taşındı (186 -> 57 KB); FomBot/CLAUDE.md eklendi (yön bulma,
çalıştırma, DB şeması, kurallar); araclar/kontrol_islem.py · kontrol_kal_masa.py · kontrol_kal_oruntu.py kalıcı (her "kontrol et"te
yeniden yazılmasın); hafıza dizini kısaltıldı.

20:50 KULLANICI ONAYI (soruldu): (1) dört arşiv kalemi silindi — veri/yedek eski sıfırlama + bakım yedekleri, veri/eski_deneme,
FomBot/fomokiller, FomBot/EtreV1_Arsiv, FomBot/EtreV2_ofis_arsiv; 23,2 GB boşaldı (boş disk 112,9 GB). Silmeden önce doğrulandı:
fomokiller/data/wallet.dat = EtreV2/veri/cuzdan/spot.dat (aynı SHA-256), bu klasörleri kullanan süreç/zamanlanmış görev yok. Kalan:
FomBot/etre (214 MB), fomo-bot-paylasim, tanitim, veri_seti, etre-acik-kaynak (yayın kopyası). kur.py v1 adımı silinen klasörlere
göre düzeltildi. (2) İNANÇ SÜZGECİ EKLENDİ: `kaldirac.secim_maks_inanc` 1,5 — seçimli kopyada trader'ın açtığı pozisyon değeri
hesabının 1,5 katı ve üstüyse kopyalanmaz (karar_neden 'asiri_inanc'); hesabı bilinmeyen sinyal etkilenmez. test_secim +4; 984 test.
Motor 20:51'de bu kodla başladı. İzlenecek: 'asiri_inanc' ile atlananların lab ikizi (araclar/kontrol_kal_masa.py son tablosu) —
eleme tutuyorsa atlananlar eksi, açılanlar daha iyi olmalı; işlem sayısı ~%25 azalır.

18:50–20:51 (eşzamanlı yoklamayla iki saat): HL hata 0, uyarılar yalnız bilinenler. Ağırlık açılıştan sonraki ilk dakikalarda 900
(bütçe tavanı) görülüyor; kalıcı tavanda kalırsa lab_poll_sn 400 yapılır.

BELLEK SONUCU (/api/bellek + bölge taraması): motor özel bellek ~860–910 MB ama ÇALIŞMA KÜMESİ ~220–310 MB (gerçek RAM). Python
nesneleri küçük (izlenen 14 MB, en büyük kap 2 MB); özel belleğin gövdesi yerel yığın: SQLite sayfa önbellekleri (iki ana bağlantı
128'er MB + iş parçacığı bağlantıları 16'şar MB × 2 veritabanı) ve açılıştaki büyük okumaların bıraktığı boşluk. Sızıntı yok (açılıştan
45 sn sonra 877, iki saat sonra ~900). Olası tek kazanç arşiv ana önbelleğini 128 -> 32 MB yapmak (~96 MB taahhüt); hl_dolum
yazımını yavaşlatma riski olduğu için uygulanmadı. Makinede boş RAM'i tüketenler bot değil: Firefox ~2,5 GB, Claude uygulaması ~2 GB,

21:00 CHAINSTACK YEDEK UCU (kullanıcı ikinci bir Chainstack ucu verdi: "bunu da ekleyelim"). Yeni ayar `anahtar.rpc2_ek` (virgülle
ayrılmış ek HTTP adresleri; WS adresi aynı uçtan türetilir). `zincir/rpc.py UcSecici`: kotası dolmamış ilk uç etkin, etkin uç
dolmadıkça değişmez; etkin ucun aylık kotası dolunca (HTTP 403 kota yanıtı ya da aday WS 403) sıradakine geçilir, sağlayıcı
"kota dolu" sayılmaz; bütün uçlar doluysa eski davranış (6 sa yedek). Dolu bilgisi meta `rpc2_kota_url` içinde uç ÖZETİYLE tutulur
(adres yazılmaz). Eski uca ait geç gelen kota yanıtı yeni ucu doldurmaz (kota_isaretle artık hangi ucun dolduğunu taşır). Eski uç
`rpc2_http`te duruyor: kotası yenilenince 6 saatlik deneme süresi dolduğunda yeniden kullanılabilir. test_rpc_kota +8; 992 test.
Ayar yedeği veri/yedek/settings_20261112_chainstack_ek_oncesi.json. Motor 21:04'te bu kodla başladı. NOT: önceki ücretsiz kota
~10 günde bitti (aday izleyici WS + işlem çözümü); ikinci uç da benzer sürede dolabilir.

21:05 PAWS SORUSU (kullanıcı: "DexScreener'da 18.882 $ değerinde holder yok, sorun mu var"): sorun yok. iruletrenches 16:04:50'de
20.582.586 paws aldı (0,000918 $ × adet = 18.891 $, akıştaki 18.882 $ ile uyumlu); zincirde bakiyesi 21:05'te hâlâ 20.582.586 (hiç
satmamış), en büyük hesaplar arasında 7. sırada (arzın %2,15'i). Fiyat alımdan beri −%23 düştüğü için bugünkü değeri ~14.650 $;
DexScreener güncel değeri gösterir. Bizim pozisyon #216899 x0,77 (stop x0,70). GÖZLEM: bu trader'ın token hesabında aynı gün 00:40–
06:12 arasında işlemler var (bizde sinyali yok; trader o sırada izleme dışıydı, alımla "yeniden izlemeye alındı") — "trader'ın 24 sa
içindeki ilk alımı" denetimi yalnız bizim kaydettiğimiz sinyalleri bilir; yeniden izlemeye alınan trader'da ilk alım sayılabiliyor.

## 12 Kas 21:15–21:30 — Dondurma kuralı kaldırıldı, sim/gerçek farkları kapatıldı, kota bütçesi
Kullanıcı: "24 Kasım'a kadar dokunmama kararı diye bir şey yok, doğrusu neyse onu yapalım; bu tür değiştirme kuralından dolayı
bekleyen ne varsa kaldır; kotaları niye bu kadar hızlı tüketiyoruz, yetecek şekilde optimize edelim."

DONDURMA KURALI YOK: spot_suzgec_v1 (ve diğer ön kayıtlar) yalnız ÖLÇÜM; hiçbir düzeltmeyi bekletmez. DEVIR_NOTLARI.md, FomBot/CLAUDE.md
ve hafıza güncellendi. Bu gerekçeyle bekleyen ve şimdi uygulananlar (hepsi sim = gerçek aynı kural):
- Spot giriş: geri satış teklifi alınamazsa sim de girmez (önceden sim kontrolü atlayıp giriyordu); satış fiyat etkisi süzgeci
  (`spot.maks_satis_etkisi_pct` %5) sim de uygulanır; arz dağılımı okunamazsa sim de geçmiş saymaz.
- Spot boyut tamponu sim de 0,004 SOL (gerçek alımla aynı; önce 0,0025).
- Kaldıraç en küçük emir tabanı işlemin gerçek kaldıracıyla hesaplanır (`kasa.tutar(lev=)`; önce maks_kaldirac ile bölünüp masa
  teminatı sonradan büyütüyordu). Bugünkü kasa/boyutta sonuç değişmez.
- İlk alım: akış alımında trader'ın zincir bakiyesi bu alımın 1,5 katını aşıyorsa (önceden de tutuyordu) 'ilk_alim_degil'.
  DÜZELTME: paws için 21:05'te yazdığım "ilk alım sayılabiliyor" gözlemi bu örnekte geçerli değildi — bakiye = alınan adet, yani
  trader önceki işlemini tamamen kapatıp yeniden girmişti; kuralın tanımına göre (son tam çıkıştan beri ilk alım) doğru sayıldı.
BİLEREK DEĞİŞMEYEN: sim teklifleri Jupiter /swap/v1/quote'ta kalıyor — v2'de teklifin karşılığı /order (taker'sız); çok yönlendiricili
ve platform ücretli (10 bps, 24 saatten yeni tokende 50 bps), bizim gerçek işlem yolumuz ise ücretsiz /build (yalnız Metis). v1 /quote
Metis teklifini verdiği için gerçek yürütmeye daha yakın ölçü. Kaldıraç maruziyet tavanının teminat üzerinden ölçülmesi tasarım tercihi.

KOTA — NEDEN HIZLI BİTİYOR: Chainstack ücretsiz plan ayda 3 milyon istek hakkı; HTTP istekleri VE her WebSocket bildirimi sayılır.
Aday izleyici ~346 cüzdanı 'mentions' aboneliğiyle izliyor; bot benzeri cüzdanlar yalnız dakikada 30 bildirimi aşınca eleniyordu ->
dakikada 5–29 bildirim üreten cüzdanlar hiç elenmiyordu (20/dk'lık tek cüzdan = ayda ~860 bin). Ölçüm (21:09–21:13, gürültülüler
elendikten sonra): 36 bildirim/dk ≈ günde 52 bin ≈ ayda 1,55 M + HTTP ~12/dk ≈ ayda 0,5 M; gürültülü saatlerde katlanıyor (kota
~10 günde bitmişti = günde ~300 bin).
YAPILAN: (1) aday izleyicide anlık eşik 30 -> 12 bildirim/dk; (2) GÜNLÜK BİLDİRİM BÜTÇESİ `rpc.aday_bildirim_gun` 45.000 (ayda ~1,35 M):
15 dk'lık pencerenin hızı bütçeyi aşarsa en çok bildirim üreten cüzdanlar hız bütçeye inene dek izleme dışına alınır (6 sa, tekrarında
4 kat; açık pozisyonumuz olan trader muaf; bu cüzdanları akış ve periyodik denetim yine görür); (3) KOTA SAYACI: etkin uçta bu ay
harcanan hak (HTTP + bildirim) meta `rpc2_kullanim:<uç>:<ay>`, /api/saglik `rpc2_kota`, %80'de uyarı (`rpc.rpc2_ay_kota` 3.000.000);
/api/saglik'te `ikinci_yontem` (Chainstack'e giden yöntemler) ve izleyicide `bildirim_gunluk`. Beklenen: ayda ~1,9 M (hakkın ~%63'ü);
ikinci uç yedekte. tests/test_12kas_butce.py (8); 49 dosya, 1001 test. Helius tarafı: aday WS açıkken imza sorgusu saatte ~470 (kota sorunu yok).

21:35 'aday zincir izleyicisi bağlı değil' uyarısı (kullanıcı: neden sürekli): 10 Kas 11:33'ten 12 Kas 21:07'ye dek GERÇEKTİ (Chainstack kotası,
saatte bir yinelendi); yeni uçla bağlandı. 21:26'daki ise yanlış alarmdı: izleyici her açılışta ~345 cüzdana tek tek abone olurken (~3–5 dk)
bağlı görünmüyordu. Artık uyarı ancak 10 dk kesintisiz kopuklukta verilir (kalite.IZLEYICI_KOPUK_SN, izleyici durumunda kopuk_sn).

21:50 Yetim gölge uyarısı (kullanıcı: 'ona da gerek yok gibi'): eşik kalite.yetim_pct 10 -> 20 (settings.json). Pay herkese açık pump
ucunun kopmaları yüzünden kronik %10–14; 25 Eki'deki gerçek arıza %21'di. Ölçüm sağlık ucunda ve gün sonu satırında kalır.

## 12 Kas 21:55 — Kaldıraç seçimli kopya 5x (kullanıcı: "kaldıraç oranını arttıralım, 2x değil 5x olsun"; kasanın yarısı boşta)
- `kaldirac.secim_kaldirac` 2 -> 5 (settings.json). Trader'ın kendi kaldıracı daha düşükse o kullanılır (geçmişte açılanların yarısı 3–4x).
- BOYUTLAMA DEĞİŞTİ: teminat artık kaldıraçtan bağımsız = kasa / (secim_maks_poz × `secim_boy_kaldirac` 2) ≈ 10,4 $; pozisyon değeri =
  teminat × kaldıraç (5x'te ~52 $). Önceki formülde (kasa / (n × kaldıraç)) kaldıraç artınca pozisyon büyümüyor, yalnız teminat
  küçülüyordu. 10 pozisyon dolu ve hepsi 5x ise toplam pozisyon değeri kasanın 2,5 katı; kullanılan teminat yine kasanın yarısı.
- 15 pozisyon önerisi UYGULANMADI: sınırdan atlanan + bugünkü süzgeçlerden geçen 107 açılışın lab ikizi BTC'siz −%0,32 (iki yarıda
  eksi), açılanlar +%0,04.
- Geçmişe uygulansaydı (açılan 87 işlemin lab ikizi, 95 kapalı ana masa işlemi): en kötü fiyat hareketi −%8,5 (5x'te teminatın
  −%42'si), likidasyon düzeyine (~−%19) gelen yok; K/Z yaklaşık kaldıraç oranında büyür (kazanç da kayıp da). Stop yok: tek işlemde
  en çok kayıp teminatın tamamı (~10 $, kasanın ~%5'i). Kanıt durumu değişmedi: BTC'siz getiri sıfırdan ayrılmıyor; 5x bunu büyütür,
  düzeltmez. Açık 2x pozisyonlar olduğu gibi kapanır. test_secim +2; 1003 test.

22:10 TEMİNAT PAYI (kullanıcı: "sabit formüle bağlı kalmayalım, para olarak hesabın %25'i boşta olsa yeter"): yeni ayar
`kaldirac.secim_marj_oran` 0,75 (varsayılan 0,5 = eski davranış; 21:55'teki secim_boy_kaldirac kaldırıldı). Pozisyon başı teminat =
kasa × 0,75 / secim_maks_poz ≈ 15,6 $; 5x'te pozisyon ~78 $. 10 pozisyon dolu ve hepsi 5x ise toplam pozisyon değeri kasanın 3,75
katı, teminatta kasanın %75'i, boşta %25'i. RİSK: tek işlemde en çok kayıp teminatın tamamı = kasanın %7,5'i (stop yok, likidasyon
~−%19 fiyat hareketinde); net yön sınırı 4 pozisyon -> tek yönlü net pozisyon en çok kasanın ~1,5 katı (piyasa %10 ters giderse
kabaca −%15 kasa). Geçmiş 95 kapalı işlemde en kötü fiyat hareketi −%8,5 idi. boyut.maks_acik_oran 0,8 teminat üzerinden: 0,75'e
yakın, kârdaki açık pozisyonlarla 10. giriş 'maruziyet' ile atlanabilir. test_secim +1; 1004 test.

## 12 Kas 23:00 — Skill entegrasyonu (8 yeni skill), kanıt/risk aracı, olay döngüsü donması düzeltmesi
Kullanıcı: "hepsini kur, detaylı incele, sorun oluşturmayacak ve geliştirecek şekilde entegre et".
- KURULUM: `FomBot/.claude/skills/` altına jupiter-swap-migration (jup-ag), copy-trading, wallet-profiling, slippage-modeling,
  exit-strategies, token-holder-analysis (agiprolabs), backtest-expert, drawdown-circuit-breaker (tradermonty; yalnız belge,
  betikleri ABD borsa takvimine bağlı). Karantinada okundu: kod çalıştırma/imza/silme yok; anahtar isteyen ücretli API yolları
  KULLANILMAZ. Her skill'de `ETRE.md` (sistem bağlamı + ölçüm + kurallar), kaynak/commit `KAYNAK.md`. FomBot/CLAUDE.md'ye bölüm.
- YENİ ARAÇ `araclar/kontrol_risk.py` (salt okunur; "sistemi kontrol et" listesinde): kanıt kapısı (≥30 işlem, ortalama
  sonucun bootstrap %95 GA > 0, en iyi 3 hariç > 0, tek işlem payı ≤ %50; ≥100'de KANIT_VAR) + düşüş devre kesici (günlük −%2,
  3 kayıp serisi -> 24 sa soğuma, 7 gün −%5, 30 gün −%8; TAVSİYE, motoru durdurmaz). tests/test_12kas_risk.py (20).
- BULGU (kanıt kapısı): spot KANIT_YOK — n46, beklenti +%3,5 ama GA −%4,7..+%15,6, tek işlem toplamın %146'sı, en iyi 3 hariç
  −0,24 SOL. Kaldıraç KANIT_YOK — ana masanın +7,72 $'ının 5,36 $'ı ELLE açılan 5 işlemden (trader_id 0: BTC/ETH/SOL short);
  kopya işlemleri n96 +2,36 $, GA −%0,8..+%1,2, en iyi 3 hariç −1,81 $. kontrol_islem.py elle işlemleri ayırmıyor -> kaldıraç
  kâr rakamları bu ayrımla okunmalı.
- BULGU (exit-strategies, ÖNERİ, uygulanmadı): spot'ta dibi x0,80 altına inen 6 işlemin hiçbiri kârla kapanmadı (−0,284 SOL);
  −%20 stop bu örnekte ~0,07 SOL kurtarırdı, n=6 kanıt değil -> lab'da `stop_20` gölge kolu ile ölçülmesi önerilir.
- BULGU (slippage-modeling): giriş kayması boyutla (r −0,11) ve gecikmeyle (r −0,04) ilişkisiz; 0,16 SOL / ≥30 k$ likiditede
  AMM etkisi ~%0,05 -> kayma fiyat hareketinden; boyut optimizasyonu bugünkü kasada gereksiz.
- BULGU (token-holder-analysis, ÖNERİ): sahip yoğunlaşması (ilk 10 payı) hiç ölçülmüyor; giriş başına 1 `getTokenLargestAccounts`
  ile ETİKET olarak ölçülebilir (kota etkisi ihmal edilebilir).
- DENETİM (jupiter-swap-migration): /swap/v2/build uygulaması kontrol listesinden temiz geçti; DEVIR'deki "v2 geçişi kaldı" notu
  eskiydi, düzeltildi. Risk: sim teklifleri ve yedek yol v1'de — v1 kapanırsa sim teklif alamaz.
- DENETİM (dimensional-analysis, ajan, salt okunur): para yolunda kanıtlanmış birim/ondalık hatası YOK. Notlar: (1) HL'ye
  `int(lev)` gidiyor, defter ondalıklı lev kullanıyor — bugün tüm kaldıraçlar tamsayı, tetiklenmiyor; (2) gerçek alımda
  `min_cikis` teklife karşı denetleniyor, zincirdeki alt sınır outAmount×(1−400 bps) -> bant altına ~%4 dolum mümkün (gerçek
  mod açılmadan düzeltilmeli; uygulanmadı, karar bekliyor); (3) Token-2022 kira tavanı 0,0021 SOL küçük sapma.
- DÜZELTME (python-performance-optimization teşhisi): olay döngüsü donmalarının ana nedeni her saat :44'teki
  `bekci.sinyal_arsivle` — 4000 satırlık tek DELETE (7 indeks) yazma kilidini 1–2 sn tutuyor, döngüdeki yazımlar bekliyordu.
  Parça 400 + bağlantıya 64 MB önbellek. Dış nabız artık tek kalıcı httpx istemcisi (her 2 dk yeni SSL bağlamı 0,15–1,4 sn
  donma yapıyordu), kapanışta kapatılır. Panel uçları ölçüldü: arsiv 4–26 ms, spot_masa 50–100 ms (10 Kas düzeltmesi; DEVIR
  notu eskiydi). Kalan küçük: eth_account tembel içe aktarımı ~0,8 sn (süreç başına bir kez).

## 12 Kas 23:40 — Gerçek alımda bant tavanı zincirdeki alt sınıra da uygulandı (kullanıcı: "evet, düzelt")
- SORUN (dimensional-analysis denetimi): `min_cikis` (bant tavanındaki fiyattan alınacak en az token) yalnız teklifin outAmount'una
  karşı denetleniyordu; zincirde geçerli alt sınır outAmount×(1−gercek_alim_kayma_bps=400) -> alım bandın ~%4 üstüne dolabiliyordu.
- DÜZELTME `etre2/zincir/yurutucu.py` `_bant_kayma`: alt sınır (otherAmountThreshold, yoksa outAmount×(1−bps)) min_cikis'in altındaysa
  işlem alt sınırı min_cikis'e çeken daha dar kaymayla yeniden kurulur (v2 /build ve v1 /quote yolu, en çok 3 kurulum); bant
  tavanına pay < 30 bps ise gönderilmez ('bant', v1'e düşmez). Satış ve sim etkilenmez (min_cikis yalnız gerçek alımda). Bedeli:
  gerekirse 1 ek Jupiter isteği; dar kaymada zincirde kayma hatası olasılığı artar (yalnız işlem ücreti, token alınmaz).
  tests/test_12kas_bant.py (13).

## 13 Kas 17:20 — Sistem incelemesi: SOPH likidasyonu (−16,82 $), kanıt durumu (kullanıcı: "bir işlemde çok büyük para kaybettik neden")
Kod değişikliği YOK; yalnız inceleme ve 12 Kas 21:55/22:10 risk notunun DÜZELTMESİ.
- OLAY: #223090 SOPH short (seçimli kopya, trader 0x…), 11:44 giriş 0,001478, 3x (= SOPH'un HL en yüksek kaldıracı 3),
  teminat 16,80 $, 14:52 likidasyon 0,0017245 (+%16,7) -> −16,82 $ (teminatın %100'ü, kasanın ~%8'i). Trader kapatmadı (kapanış
  sinyali yok): pozisyonu ~1.500 $, hesabı ~9.060 $ = gerçek maruziyeti ~0,17x; çapraz teminatla %17'lik sıkışmayı taşıyabiliyor,
  biz izole 3x'te taşıyamadık. Fiyat izi (HL 5 dk mum): 3 saatlik düzenli tırmanış, fitil değil (13:50'de +%11, 14:45'te +%16,7).
  Lab ikizleri (stop kırpmalı) −%31 ile çıktı. 22:10 teminat payı (0,75) olmasa kayıp ~10,4 $, 2x'te likidasyon (+%33) hiç olmazdı.
- ÖRÜNTÜ: ana + ana_arsiv'deki 4 likidasyonun 4'ü de kaldıraç = coin'in en yüksek kaldıracı olan 3x short (INIT, USELESS, XTEN,
  SOPH). Lab: 53 likidasyonun 52'si kaldıraç = maks olan pozisyonlarda (maks3 short %1,6, maks3 long %1,1, maks5 long %0,9,
  maks5 short %0,6); kaldıraç < maks olan ~7.500 lab işleminde 3 likidasyon. 28 Eki `kaldirac_stop_kirp` tam bu durum için
  yazılmıştı ama seçimli kopya yolu (`masa.py` Kp = kaldirac_trend, stop yok) onu atlıyor.
- DÜZELTME (12 Kas 21:55/22:10 notu): "likidasyon ~−%19 fiyat hareketinde" YANLIŞ — bakım teminatı yok sayılmış. İzole likidasyon
  mesafesi = 1/kaldıraç − 1/(2·maks): 5x/maks10 %15, 5x/maks5 %10, 3x/maks3 %16,7, 2x/maks3 %33. "Geçmişte en kötü hareket −%8,5"
  gerekçesi SOPH'ta (+%17) bozuldu. Açık riskler (13 Kas 18:00): CASHCAT long 3x/maks3 (likidasyona ~%16), XMR long 5x/maks5 (~%14).
- KANIT (kontrol_risk, elle hariç): kaldıraç kopya n114 −4,20 $, beklenti −%0,11 (GA −2,50..+1,72), KANIT_YOK; 5x sonrası n12
  −6,91 $ (n küçük). Spot n53 +0,14 SOL ama mihao tek işlem toplamın %251'i, en iyi 3 hariç −0,34 SOL, stop çıkışları −0,30 SOL.
  Devre kesici (tavsiye) bugün iki masada DURDUR (spot −%4,7, kaldıraç −%3,2).
- GÖZLEM: trader 0x… giriş öncesi uzun-v1 testinden kalmıştı (kârlı hafta %38) ve oda puanı eşiğin altındaydı; 14 günlük
  seçim süzgeci yine aldı (masa: 6 işlem −16,98 $). n küçük, kural değil.
- SAĞLIK: 12 Kas 23:53 yeniden başlatmadan beri ERROR yok; uyarılar olay döngüsü 1–1,4 sn kilitlenmesi (60), pump bacak gecikmesi,
  izleyici kopmaları. Chainstack kota %1,2.

## 13 Kas 17:45 — Kaldıraç tavanı: coin maksimumunun 1 altı (kullanıcı: "Evet, tavanı uygula")
- YENİ AYAR `kaldirac.maks_alti` 1 (0 = kapalı). Ana masanın bütün girişleri (seçimli kopya, uzlaşı, trend; sim ve gerçek aynı)
  `KR.kaldirac_tavan` ile: kaldıraç = min(trader, kaldirac.maks_kaldirac / secim_kaldirac, coin HL maks − 1), en az 1x.
  Coin maks 3 -> 2x (likidasyon mesafesi %16,7 -> %33), maks 5 -> 4x (%10 -> %15), maks 10 ve üstü etkilenmez (5x tavanı zaten altında).
  Teminat kaldıraçtan bağımsız (kasa × secim_marj_oran / secim_maks_poz) olduğundan teminat aynı kalır, pozisyon değeri küçülür.
- KANIT: 13 Kas 18:00 bölümü (ana 4/4, lab 52/53 likidasyon kaldıraç = maks olan pozisyonlarda).
- KAPSAM DIŞI: lab (trader'ın kaldıracını ölçmeye devam eder), açık pozisyonlar (CASHCAT 3x/maks 3, XMR 5x/maks 5 açıldıkları
  kaldıraçla kapanır), aynı coinde açık pozisyon varken yeni giriş o pozisyonun kaldıracını alır (HL coin başına tek kaldıraç).
  Seçimli kopyaya stop eklenmedi (ayrı karar).
- tests/test_secim.py +5 (maks 3 -> 2x, maks 5 -> 4x, maks 1 -> 1x, maks_alti 0 = eski davranış); 51 dosya, 1042 test.

## 13 Kas 19:00–19:50 — Kaldıraç geri alındı, trades akışıyla hızlı görme, gecikme süzgeci, seçimli kopyaya stop (kullanıcı: "bu sürecin hepsini yap; 5 sn'yi geçenler zarar ettiriyorsa açmayalım ya da 5 sn'ye çekecek sistem yapalım")
1) KALDIRAÇ GERİ: settings.json `kaldirac.secim_kaldirac` 5 -> 2, `secim_marj_oran` 0,75 -> 0,5 (12 Kas 21:55/22:10 öncesi). Açık
   pozisyonlar açıldıkları kaldıraçla kapanır.
2) GECİKME ÖLÇÜMÜ: seçimli kopya trader'ları (~97) 60 sn'lik 'aday' yoklamasında; WS userFills HL sınırı yüzünden yalnız 10 kişi
   (açık pozisyonu olanlar). Girişlerin görme gecikmesi ~61 sn bu yüzden. Ana masa seçim işlemleri gecikmeye göre (fiyat getirisi):
   <5 sn n64 ort +%0,60 · 5–100 sn n14 ort −%1,21 ama SOPH hariç +%0,74 · ≥100 sn n36 kırpık −%0,71. Trader girişi ile bizim giriş
   arasındaki aleyhte kayma medyanı %0,02–0,09 (gecikme fiyatta pahalı değil). "<5 sn" grubundaki eski poll girişleri gec_ust
   eklenmeden önceki döneme ait (10 Kas öncesi), gruplar dönemle karışık -> 5 sn'lik kesin süzgeç KANITSIZ; 100 sn üstü zayıf eksi.
3) HIZLI GÖRME (`etre2/hl/api.py` HLIslemWs, `hl/izle.py`): herkese açık 'trades' akışı (179 perp; ölçüm ~17 mesaj/sn, ~200 işlem/sn,
   ~55 KB/sn) her işlemde iki tarafın adresini taşıyor. Seçimli kopya trader'ları + oda + açık pozisyonu olanlar ('hızlı' küme) bir
   işlemde görülünce hemen clearinghouseState okunur (kaynak 'hl-tws', gec_ust 1 sn). Adres başı en sık `lab_kaldirac.tetik_ara_sn`
   3 sn (TWAP/parçalı dolumlar ağırlığı yemesin); tetik okuyucu poll_eszamanli (3) kadar. 60 sn yoklama yedek olarak sürer.
   Ayar `lab_kaldirac.islem_ws` (True). /api/saglik hl.islem_ws: bagli, coin, izlenen, mesaj/islem/eslesen/kopma.
4) GEÇ SİNYAL SÜZGECİ: `kaldirac.secim_gecikme_sn` 600 -> 90 (≥100 sn grubu eksi). trades akışı çalışınca girişlerin çoğu ~1–2 sn
   olmalı; ölçülünce 5 sn'ye indirmek değerlendirilir (akış koparsa masa durmasın diye şimdilik 90).
5) SEÇİMLİ KOPYAYA STOP: `kaldirac.secim_stop_fiyat_pct` 10 (KR.secim_stop): fiyat %10 aleyhe -> 'stop' (2x'te teminatın %20'si;
   likidasyona yakınsa stop_kirp). KANIT (lab, 29 Eki+): stop30'un tetiklendiği 498 pozisyonda stopsuz kol (ayna_saf, seçimli kopya
   gibi) ort r −0,366, stoplu −0,315; toplam +25,3 r; iki yarıda +8,0 / +17,3; 3x (fiyatta %10) 72 pozisyonda +13,5 r. Stopsuzda
   tetiklenen 498'in 76'sı sonradan kâra döndü, 103'ü −%90 ve altı. AÇIK pozisyonlara da uygulanır (XMR 5x/maks 5: kırpılıp fiyatta ~%7).
6) TRADER SEÇİMİ: uzun-v1 testi kopya sonucunu ayırmıyor (lab ayna_saf, 3 Kas+: geçen n1305 ort −%0,21 / med +%0,35, geçemeyen
   n5835 ort −%0,17 / med +%0,15; ana masa geçen n23 −0,04 $, geçemeyen n91 −4,16 $ SOPH dahil) -> kural EKLENMEDİ.
- Testler: tests/test_13kas_hiz.py (18), test_secim +3 (stop); 52 dosya, 1063 test.
- 19:50 EK (inceleme sonrası): trades tetiği yalnız seçim coinleri + açık pozisyon coinlerinde (BTC/ETH scalper dolumları okuma
  yakmasın); HL dakikalık ağırlığı bütçenin %85'ini (`lab_kaldirac.tetik_butce_oran`) aşınca tetik atlanır (bütçe dolunca _sira bekler,
  yedek yoklama ve çıkış takibi de yavaşlardı; sayaç islem_ws/tetik_atlanan). hl-tws girişlerinin gecikmesi artık tetikleyen işlemin
  BORSA zamanından ölçülür (kuyruk + okuma beklemesi dahil) -> 5 sn kararı bu ölçümle verilecek. Yeni stop açık pozisyonları hemen
  kapatmadı (19:45'te hepsi stop mesafesinin içinde). Açılış 17:53'ten önce açılan INJ/XMR/AVAX/ZEC/PUMP/WLD 5x ile kapanır.
  test_13kas_hiz 21; 52 dosya, 1066 test.
- 20:05 EK (canlı ölçüm): akış bağlı (179 coin, 100 hızlı trader, ~17 mesaj/sn), ama yoklamalar HL bütçesini (900/dk) sık dolduruyor;
  %85 eşiği tetiklerin yarıdan fazlasını atlattı (10 dk'da 10 eşleşme, 6 atlanan). DÜZELTME: WS/trades tetikli okumalar bütçenin
  `lab_kaldirac.tetik_ek_agirlik` 150 üstüne çıkabilir (HL._sira ek; HL sınırı 1200, en çok 1050), tetik eşiği bütçe+ek'in %95'i.
  Test sahteleri durum(..., ek=0). 52 dosya, 1066 test.
- 20:20 EK: canlı (20:06 sonrası, 15 dk): akış bağlı, 100 hızlı trader, 19 eşleşme, 0 atlanan tetik, ERROR yok; son 10 dk 13 hl-tws
  sinyali. Seçimli kopya girişi henüz olmadı -> hl-tws giriş gecikmesi henüz ölçülmedi. Sinyal ekstra'ya gec_ust eklendi (5 sn kararı
  için bütün olaylarda ölçüm: araclar ile sinyal.ekstra.gec_ust, kaynak hl-tws / hl-poll).

# ETRE v2 — durum günlüğü (14 Kasım 2026, v3 sıfırlaması ve sonrası)

> Eski bölümler `belgeler/` altında: 19–24 Eki `DURUM_arsiv_ekim.md`, 9–13 Kas `DURUM_arsiv_kasim_9-13.md` (yalnız tarih, güncel kuralları anlatmaz).
> Hızlı yön bulma: `DEVIR_NOTLARI.md`. Yeni bölümler SONA eklenir; okurken dosyanın sonundan başla.

## 14 Kas 00:20 — v3: SIFIRLAMA + ELDEN GEÇİRME (kullanıcı: "sistemi sıfırlayalım, bakiyeyi, açık işlemleri; sıfırdan temiz paket olarak yeniden yaz; USDC daha uygunsa geç; soru sorma")
Dal `v3` (ilk commit = v2 son durum anlık görüntüsü). Ayar yedeği veri/yedek/settings_20261114_v3_oncesi.json, tam DB yedeği
veri/yedek/etre2_20261114_0016_v3_sifirlama_oncesi.db (2,51 GB). Motor 00:17:02'de yeni kodla başladı. 54 dosya, 1151 test.

### A. Veri incelemesi: kâr kanıtı YOK (yeni kural eklenmedi)
- Ana masa 5–13 Kas: spot 56 kapanış +0,166 SOL, en iyi 3 hariç −0,313, GA −%4,9..+%12,5; kaldıraç kopya 115 kapanış −4,13 $,
  beklenti −%0,10 (GA −2,5..+1,8). Lab: spot 'ana' 150 bin gölge ort −%10,9; kaldıraç 'ana' 16 bin gölge ort −%0,18 (kaldıraçlı).
- Spot gerçek teklif kolu ('kopya', 29 Eki+, n14.267): ort −%7,3. Alım bandına göre: 0–300 $ −8,3 · 300–1000 −5,3 · 1000–3000 −3,9 ·
  3000–5000 +0,6 ± 4,2 (en iyi 3 hariç −1,6) · 5000–10000 −2,9 · 10000–30000 −1,2 · 30000+ +0,6 (n10). Hiçbir bant artıda değil.
- Hyperliquid BAĞIMSIZ doğrulama (arsiv.hl_dolum 4,81 M dolum -> 23.810 tam pozisyon bölümü; giriş ilk dolum, çıkış azaltmaların
  ağırlıklı ortalaması; maliyet %0,15; BTC hareketi çıkarılmış; ±%50/+%100 kırpma):
  - izlemeye alınmadan ÖNCE açılanlar (geriye dolum) n11.757 +%0,34 ± 0,07; SONRA açılanlar (ileri) n12.053 −%0,02 ± 0,05,
    en iyi 3 trader hariç −%0,06 -> geriye dolum hayatta kalma yanlı; ileri dönük kenar yok. Long −%0,15, short +%0,14.
  - canlı seçim kuralı (14 g ort > %0,5, n≥5, medyan süre ≥15 dk, altcoin): n1.549 +%0,15 ± 0,21, yarılar +0,27/+0,02, trader-eşit
    −%0,62, en iyi 3 trader hariç −%0,15. t ≥ 3 olanlar: n686 +%0,49 ± 0,27 ama en iyi 3 trader hariç +%0,08.
  - "geç katılma" (pozisyon H saat yaşadıysa gir) ve geçmiş t-istatistiği dilimleri: tahmin piyasaları çıkarılınca ayrışmıyor.
  - TUZAK: hl_dolum'da `#` ile başlayan coinler 0–1 fiyatlı tahmin sözleşmeleri; çıkarılmadan aynı analiz +%1,3..+%18 "kazanç"
    gösteriyordu (ör. 0,17 -> 1,00 = +%485). Her hl_dolum analizinde `coin[0] in '@#'` ve ':' içerenler atılmalı.
- USDC kararı: kasa_seri, spot 19 Eki 2,00 SOL = 208,7 $ -> 13 Kas 2,19 SOL = 175,7 $ (SOL 104,4 -> 80,2). İşlemlerden +7,4 $,
  SOL tutmaktan yaklaşık −40 $. Nakdin ~%50–90'ı boşta duruyor -> hesap birimi dolar olmalı.

### B. Yapılanlar
1. SIFIRLAMA (`araclar/sifirla_v3.py --uygula`, motor kapalıyken): 8 spot + 10 kaldıraç açık işlem son fiyattan 'sifirlama' ile
   kapatıldı (spot −0,038 SOL, kaldıraç +3,58 $), ana defterin bütün sim işlemleri `ana_arsiv`, eski kasa hareket/serisi `sim_arsiv`,
   iki masaya 200 $ (spot 200 USDC). kasa_donem_ts yenilendi. Silinen veri yok; lab/uzlaşı gölgeleri sürüyor.
2. SPOT USDC (`spot.birim`, kod varsayılanı "SOL", canlı "USDC"; `genel.baslangic_usd` 200): `Kasa.birim/bu/solden`; spot masa
   alımda USDC -> token, satışta token -> USDC teklifi (`_kote`), pozisyon `birim='USDC'`, `sol_usd_acilis/kapanis` = 1,0; sim ücret ve
   kira SOL ölçümünden o anki kurla USDC'ye (`Dolum.spot_alim/spot_satim(kat=)`); `_x`, `_teklif_x`, toz ayna eşiği, çekim tamponu
   birime bağlı; `muhasebe.spot_islem` / `durum._kapali` USDC pozisyonunda $ = hesap birimi. `kasa.ozet("spot")["sol_usd"]` artık
   hesap biriminin $ fiyatı, gerçek SOL fiyatı `sol_fiyat`. Eski SOL pozisyonu kendi birimiyle yönetilir (`_bup`).
   Yan kazanç: lab (USD oranı) ile masa artık aynı birimde (SOL oynayınca stop seviyeleri ayrışmıyor).
3. GERÇEK MOD KİLİDİ: `gercek.py` spot denetimine "Gerçek yürütme USDC tabanında hazır" (False) eklendi. `zincir/yurutucu.py`
   (bakiye, alım/satım, dolum okuma), yatırma taraması ve çekim SOL tabanlı; USDC'ye taşınmadan spot gerçeğe GEÇİLEMEZ.
4. KANITA BAĞLI BOY (`etre2/risk.py`, `risk.*`; canlıda açık): pilot ×0,5 / zayıf ×0,25 / aday ×0,75 / kanıtlı ×1,0 + zirveden −%10'da
   ×0,5. Spot `_oran`, kaldıraç `_secim_giris` oranını çarpar. Bugün: spot işlem ≈ 8 USDC (kasanın %4'ü), kaldıraç teminatı ≈ 5 $
   (2x'te ≈ 10 $ pozisyon; HL en küçük emir 10 $ sınırında — gerçek modda tabana oturur). `/api/saglik.risk`, `durum.tum()["risk"]`,
   Telegram `/kasa` sonu. İşlemi durdurmaz.
5. BEKÇİ: risk.aktif iken seçim bekçisi `kaldirac.secim_ana`'yı kapatmaz, yalnız bir kez haber verir (boyu risk katmanı küçültür).
6. DENETİM DÜZELTMELERİ: kaldıraç `_kapat` pozisyon başı kilit (izle / trader olayı / iki mutabakat aynı pozisyonu eşzamanlı
   kapatabiliyordu); sinyal sırası önce ana masa sonra lab (iki masa); Telegram komut döngüsü görev referansı tutuluyor.
7. GÖSTERİM: kart, bülten, Telegram metinleri, işlem ayrıntısı, panel (canli/terminal/odalar.js) birime bağlı; USDC'de "SOL etkisi"
   hücreleri yerine "Nakit". Düzeltilen gizli hata: kart ve panel spot tutarını üst düzey gerçek SOL fiyatıyla çarpıyordu (USDC'de
   80 kat şişerdi). Duyuru metni ayardan üretiliyor; sabit "tavan 5x" ve "2 SOL ile başladı" kalktı.
8. TEMİZLİK: 35 kapanmış ön kayıt / tek seferlik analiz betiği + ALANLAR.md -> `araclar/arsiv/` (`kapanan_testler/`);
   `kontrol_risk.py` spot birimi veriden. DEVIR_NOTLARI.md, KULLANIM.md, FomBot/CLAUDE.md yeniden yazıldı / güncellendi.
- Testler: tests/test_v3_usdc_risk.py (44), tests/test_v3_birim_gosterim.py (41); test_12kas_inceleme kaynak metni güncellendi.

### C. YAPILMAYANLAR (açık söz)
- "Sıfırdan yeniden yazım" harfiyen yapılmadı: ~18 bin satırlık, 1066 testle korunan ve gerçek dünyadaki onlarca düzeltmeyi taşıyan
  kod atılmadı; para yolu yeniden düzenlendi, üstüne yeni katman kondu. Paketin alt paketlere bölünmesi, `Motor` üzerinden çapraz
  erişimlerin ayrılması, olay döngüsündeki eşzamanlı DB çağrıları ve ~50 sessiz `except` duruyor (DEVIR_NOTLARI §3).
- Spot gerçek yürütme USDC'ye taşınmadı (kilitli). Panel USDC görünümü tarayıcıda gözle denetlenmedi (JS sözdizimi + test).
- Kâr üreten kural bulunamadı; eklenmedi. v3'ün ölçülebilir kazancı: SOL fiyat riskinin kalkması ve kanıtsız dönemde yarım boy.

### D. İzlenecek
- İlk USDC spot alım/satımının defteri (birim USDC, kira ≈ 0,16 $, ücret), ilk kaldıraç girişinin teminatı (≈ 5 $).
- `kontrol_risk.py` + `/api/saglik.risk`: masa başına 30 kapanışta düzey değişimi.

## 14 Kas 01:00 — Spot gerçek yürütme USDC'ye taşındı (kullanıcı: "Evet, taşı")
Sim davranışı DEĞİŞMEDİ; yalnız gerçek mod yolları. **Zincirde hiç çalıştırılmadı** (gerçek mod kapalı, cüzdanda fon yok).
- `zincir/ayristir.kendi_dolum(tx, cuzdan, mint, kote=None)`: kote = USDC verilirse sonuçta `kote` = cüzdanın USDC net değişimi (alım −,
  satış +); `sol` bu durumda yalnız ücret + bahşiş + kira. kote verilmezse eski çıktı aynen.
- `zincir/yurutucu.py`: `birim`, `kote_bakiye()` (USDC hesapları toplamı; okunamayan yanıt 0 sayılmaz), `kasa_bakiye()`; `alim` USDC
  kasada USDC bakiyesi + gaz (`spot.gaz_min_sol` 0,02) denetler, giriş mint'i USDC, tutar 6 ondalık; `satim(..., birim=)` pozisyonun
  birimine göre USDC ya da SOL'e satar; öncelik ücreti tavanı tutarın SOL karşılığından; `_takas` karşı parayı `islem.ham.kote`'ye yazar,
  `_gonder_bekle` ve `mutabakat` dolumu onunla okur; `deneme` USDC'de 1 USDC al-sat (sonuç `birim: USDC`, `maliyet_usdc`, `gaz_sol`);
  boş USDC hesabı kira iadesinde kapatılmaz.
- `spot/masa.py`: `_gercek_alim/_gercek_satis(d, birim, sol_fiyat)`: USDC'de maliyet = harcanan USDC, gelen = giren USDC, ücret SOL'den
  kurla USDC'ye, **kira 0** (kira SOL gaz bakiyesinden çıkar ve oraya döner; kasa nakdi zincirdeki USDC olduğundan deftere yazılırsa
  toplam şişerdi). Karşı para okunamazsa SOL değişimi kurla çevrilir. `_bakiye_tazele` -> `kasa_bakiye()`.
- `motor.py`: `bakiye_guncelle` ve `kira_iade` hesap biriminde bakiye; USDC kasada SOL < `spot.gaz_uyari_sol` (0,05) ise 6 saatte bir
  uyarı; `hesap_mutabakat` USDC'yi sahipsiz token saymaz; `yatirma_tara` USDC kasada USDC token hesabının imzalarını tarar
  (işaretçi `yatirma_son_imza:usdc`), yalnız USDC'nin oynadığı dış işlemleri yatırma / çekim yazar (başka token da oynadıysa takas
  sayar, atlar; SOL gaz yatırmaları kasa hareketi DEĞİL).
- `kasa.cekim_iste`: spot gerçek + USDC'de reddeder (yol tarifi); SPL aktarımı yazılmadı.
- `gercek.py`: kilit denetimi kalktı; USDC'de denetimler "Bakiye ≥ 100 USDC", "Gaz için ≥ 0,05 SOL", "1 USDC deneme alım-satımı"
  (meta `spot_deneme.birim == "USDC"` şart); geçişte kasa = USDC bakiyesi, yatırma işaretçisi USDC hesabından.
- Testler: tests/test_v3_usdc_gercek.py (39: ayrıştırma, yürütücü yönü / bakiye / gaz, mutabakat, masa muhasebesi, yatırma taraması,
  çekim reddi, geçiş denetimleri); eski sahteler yeni imzaya uyduruldu. 55 dosya, 1190 test.
- BİLİNEN SINIRLAR: (1) Jupiter USDC -> token rotası, dolumun `kote` alanı ve USDC hesabı imza taraması gerçek zincirde doğrulanmadı;
  ilk kanıt sihirbazın 1 USDC denemesi. (2) Gerçekte ücretler SOL'den ödenir ama deftere USDC olarak işlem K/Z'sinden düşülür; kasa
  toplamı (zincir USDC + açık değer) bunları içermez -> işlem K/Z toplamı kasa değişiminden ücretler kadar kötümser. (3) Gaz SOL'ü
  kasa değerine dahil değil.

## 14 Kas 09:30 — Geç akış ölçümü (kullanıcı: "Geç akışı ölç"): kural EKLENMEDİ
Araç: araclar/olcum_gec_akis.py (salt okunur; ≥3000 $ alım, likidite ≥30k; token kümeli bootstrap GA, iki yarı, en iyi 3 hariç).
- Zamanında giriş (lab gerçek teklif kolu, gecikme <5 sn, 29 Eki–14 Kas): n446 ort −%1,0, GA [−3,6, +1,9].
- GEÇ akış (lab 'kopya:akisgec', 15–20 sn, yalnız 12–14 Kas): n75 ort +%4,2, GA [−6,5, +19,0], yarılar +10,3 / −1,7, en iyi 3 hariç
  −%3,1. Ana masa ≥10 sn girişler: n11 +%0,4 (GA −9,3..+12,0); <10 sn: n100 +%0,9.
- Puansız trader: zamanında n27 +%1,1 (GA −5,8..+8,9), geç n24 +%1,0. Puansız + geç ana masa: n6 +%2,3.
- SONUÇ: geç ya da puansız girişlerin zamanında girişlerden kötü olduğuna dair kanıt YOK (aralıklar örtüşüyor, n küçük, geç kolun
  verisi 2 günlük). 10 Kas'taki "geç giriş −%0,8 (n391)" ölçümü 20–90 sn ve bütün alım büyüklüklerini kapsıyordu; kural büyüklüğünde
  ve bugünkü 12/30 sn sınırıyla ayrışmıyor. Dacity (18 sn, puansız, −%9,8) tek örnek. Eleme kuralı eklenmedi.
- YAN BULGU 1 (mevcut kuralı doğrular): sinyal anı puanı < 45: n90 ort −%6,3, GA [−10,9, −1,9], iki yarı −7,3 / −5,8; ≥ 45: n337
  +%0,3. kopya_min_puan 45 süzgeci yerinde (kâr üretmiyor, zararı eliyor).
- YAN BULGU 2 (izlenecek, kural değil): kaynak 'zincir-pump' kural girişleri n8 (7 token) ort −%18,7, GA [−45,3, −2,5]; ana masada
  n1 −%7,5. n çok küçük; 30 gölgeye ulaşınca yeniden bakılır.

## 14 Kas 11:45 — Toplu yazımlar olay döngüsünden çıkarıldı (kullanıcı: "Evet, yap")
- SORUN: olay döngüsü saatte 1–4 kez 0,5–1,5 sn kilitleniyordu; görünen nedenler `INSERT OR IGNORE INTO hl_dolum` (dolum arşivi) ve
  30 sn'lik `INSERT INTO mum` (300+ satır), ikisi de ana bağlantıda eşzamanlı.
- DÜZELTME `etre2/db.py`: `DB.xmany_arka(sql, rows)` — `arka_yazim` açıkken ve çağıran ana iş parçacığıysa yazım tek bir arka plan iş
  parçacığına sıraya konur (kendi bağlantısı, sıra korunur, yazma kilidinde 2 sn arayla 3 deneme, başarısız iş atılır ve sayılır);
  kapalıyken (varsayılan, testler) ya da iş parçacığından çağrılınca eşzamanlı yazar. `arka_bosalt()` sırayı bekler, `kapat()` bitirir.
  Kullananlar: `motor.arsiv_hl_dolum`, `fiyat.mum_yaz` (kapanıştaki hepsi=True eşzamanlı kalır). Motor `calis()` başında açar.
  Para yolu ve okunup hemen kullanılan yazımlar DEĞİŞMEDİ. `/api/saglik` -> `db_arka` (yazılan, hata, kuyruk).
- CANLI (11:44 yeniden başlatma + 4 dk): ana 1.283 satır, arşiv 278 satır yazıldı, hata 0, en uzun kuyruk 1; bu iki sorgu için
  yavaş-çağrı uyarısı 0, döngü kilidi 0 (kalan tek yavaş çağrı açılıştaki `SELECT * FROM trader`, 0,53 sn, bir kez).
- tests/test_v3_arka_yazim.py (19); 56 dosya, 1209 test.

## 14 Kas 12:15 — Dip girişi: gerçek teklifli lab kolu 'dipq' + ölçüm aracı (kullanıcı: "Evet, ekle")
Yalnız ölçüm; ana masa kuralı DEĞİŞMEDİ.
- NEDEN: lab 'dip3' kolu (sinyalden sonra 5 dk içinde %3 geri çekilmede gir) kural büyüklüğündeki gölgelerde sinyal anı girişinden
  belirgin iyi, ama OKUNAN fiyatla giriyor (satın alınabilir mi belli değil) ve tek başına kanıt değil.
- ÖLÇÜM (araclar/olcum_dip.py; 9–14 Kas, kural gölgesi 121, 45 token):
  - %60'ı (72) 5 dk içinde %3 geri çekildi. Geri çekilenlerde: kopya (sinyal anı, gerçek teklif) n36 ort −%8,7; dip3 n72 +%8,3
    (medyan −%4,9; en iyi 3 hariç −%0,7). Aynı gölgede eşli fark dip3 − kopya: n36 +%8,7 ± 8,8, medyan +%2,7, %69'unda dip daha iyi,
    en iyi 3 hariç +%2,1.
  - Geri ÇEKİLMEYEN 46 gölge "kaçan koşucu" DEĞİL: kopya n39 ort −%4,6 (medyan −%3,4, kazanma %31). Beklemek iyi bir şey kaçırmıyor.
  - Sinyal başına (girilmeyen 0): hemen gir n78 −%7,6 · dip bekle (okunan fiyat) +%0,0. Yarılar: −2,6 / −12,7'ye karşı +4,3 / −4,2.
  - YORUM: dip beklemek zararı sıfıra yaklaştırıyor, kâr üretmiyor (en iyi 3 hariç −%6); fark gerçek ama n küçük ve fiyat okunmuş.
- EKLENEN `etre2/spot/lab.py` 'dipq' kolu (`kurallar.spot_kollar`, `lab_spot.dipq_acik` True): dip CANLI turda görülünce (boşluk
  oynatmada değil) ve gölge kural büyüklüğündeyse (durum_json.ausd ≥ kopya_min_usd, lik ≥ kopya_min_lik, geç akış değil) kendi
  tutarımızla Jupiter teklifi alınır; kol teklif fiyatından başlar (dqx = lab giriş / teklif). Yazılanlar: dqn (None = açıldı,
  teklif_yok / gec / fiyat_etkisi / satis_once), dqf (teklif / dip okuması − 1: okuma ne kadar iyimserdi). Maliyet kopya kolu gibi
  tek yön. `dip_karar` tetiklendiği çağrıda True döner. Gölgeye `ausd` (trader alım tutarı) yazılıyor.
- KARAR ÖLÇÜTÜ (önceden): dipq − kopya eşli farkı n ≥ 60 gölgede artı, iki zaman yarısında artı ve en iyi 3 hariç artıysa
  ana masada "dip bekle" girişi önerilir; dqf medyanı > +%2 ise (okuma satın alınamıyor) dip3 sonuçları geçersiz sayılır.
- tests/test_v3_dipq.py (23); 57 dosya, 1232 test.

## 14 Kas 17:10 — Kota kaçağı: sahipsiz abonelik bildirimleri (kullanıcı: "bu neden oluyor, boşuna kotamızı harcıyor")
- DÜZELTME (benim hatam): 12:15'te "her yeniden başlatma yüzlerce cüzdana yeniden abone olduğu için kota hızlı arttı" dedim; YANLIŞ.
  Yeniden abonelik 345 istek = aylık hakkın ~%0,01'i. Abonelikler WebSocket bağlantısında yaşar, süreç yeniden başlayınca yeniden
  kurulmaları zorunlu ve ucuzdur.
- ASIL KAÇAK: aday izleyicide 12:05–17:00 arasında 41.343 bildirimin 36.190'ı SAHİPSİZ (hiçbir cüzdanla eşleşmeyen abonelikten).
  Her bildirim Chainstack kotasından düşer; o ucun bu ayki 150 bin harcamasının ~%24'ü. Ölçüm anında (17:00) hız 19 bildirim/dk,
  sahipsiz 0/dk (günlük ~28 bin, bütçe 45 bin içinde) -> sel aralıklı.
- OLASI MEKANİZMA (kod okumasıyla; canlıda doğrudan gözlenmedi): izleme listesinden çıkan cüzdanın aboneliği `birak` ile bırakılır ve
  eşlemesi HEMEN silinir; sunucu logsUnsubscribe'ı uygulamazsa (yanıt hiç denetlenmiyordu) abonelik o bağlantı boyunca bildirim
  göndermeyi sürdürür. Cüzdana yazılamadığı için dakikalık gürültü süzgeci ve günlük bildirim bütçesi onu göremez; sel ancak
  bağlantı başka bir nedenle yenilenince biter (13:37 / 15:28 / 16:14 gürültü elemeleri bağlantıyı yenilemişti).
- DÜZELTME `etre2/zincir/izleyici.py` `_baglanti`: bırakılan abonelikler (birakilan) ve abonelik başına sahipsiz bildirim sayısı
  tutulur. SAHIPSIZ_TEKRAR (15) bildirimde bırakma isteği bir kez yinelenir; SAHIPSIZ_KOPAR (60) bildirimde bağlantı yenilenir
  (temiz bağlantıda yalnız istenen cüzdanlar vardır) ve uyarı yazılır. Olumsuz bırakma yanıtı INFO olarak kayda geçer.
  Yeni sayaç `sahipsiz_kopma` (/api/saglik izleyici). En kötü durumda kaçak 36 bin yerine bağlantı başına ≤60 bildirim.
- tests/test_v3_sahipsiz.py (10; yerel sahte WS: bırakmayı hiç uygulamayan / yinelemede uygulayan / hemen uygulayan sunucu).
  58 dosya, 1242 test.
- İZLENECEK: `sahipsiz_kopma` ve "hâlâ bildirim gönderiyor" uyarısı görülürse mekanizma doğrulanmış olur; sahipsiz yine binlerle
  artıyor ama kopma 0 ise neden başka (abonelik yanıtından önce gelen bildirim vb.) ve yeniden bakılmalı.

## 14 Kas 18:00 — Trader seçimi ölçümü (kullanıcı: "en kötülerinin işlemine girmesek kâr olur mu"): kural EKLENMEDİ
Araç: araclar/olcum_trader_secim.py (salt okunur, ileri yürüyüş: her kural gölgesi için trader'ın O ANDAN ÖNCE kapanmış son 14 günlük
'ana' gölgeleri; sonuç = gölgenin gerçek teklifli 'kopya' kolu; token kümeli GA). 29 Eki–14 Kas, 463 kural gölgesi, 193 trader.
- TÜMÜ: −%1,1 (GA −3,6..+1,5).
- KÖTÜ GEÇMİŞ GERÇEKTEN KÖTÜ: geçmiş ort < −%10 VE kazanma < %25 (önceki ≥5 gölge): n19 (13 trader) ort −%13,4, GA [−30,1, −0,8],
  iki yarı −23,7 / −11,5. Geçmiş kazanma < %15: n8 −%9,8 (GA −18,7..−2,8). Geçmiş ort < −%10: n29 −%8,7 (GA −20,2..−0,3).
- AMA AZ SAYIDALAR VE ÇOĞUNU PUAN SÜZGECİ ZATEN ELİYOR: masa kümesinde (puan ≥45 ya da puansız, n367, +%0,3, GA −2,5..+3,3)
  "geçmiş ort < −%10" yalnız 10 gölge (−%7,8); elenince kalan n357 +%0,5 (GA −2,1..+3,7). Kazanç ~0,2 puan, sıfırdan ayrılmıyor.
  puan < 45 kümesi (zaten eleniyor): n96 −%6,2, GA [−10,7, −2,2].
- İYİ GEÇMİŞ KÂR GETİRMİYOR: geçmiş ort > 0: n117 +%1,3 (GA −5,6..+9,3, en iyi 3 hariç −%2,2); geçmiş ort > 0 ve kazanma ≥ %35:
  n97 +%2,1 (GA −6,2..+10,7, en iyi 3 hariç −%2,1); puan ≥ 60: +%0,9; puan ≥ 75: −%0,2.
- SONUÇ: kötüleri elemek zararı azaltır (ve büyük ölçüde zaten yapılıyor), kârı üretmez: elemeden sonra kalan küme ≈ 0. Hyperliquid
  tarafındaki bulguyla aynı desen (kötü geçmiş kalıcı, iyi geçmiş kalıcı değil). Ek eleme kuralı 0,2 puan için eklenmedi.

## 14 Kas 18:30 — Kontrol grubu (izlenmeyen büyük alıcılar) + kadro fikrinin ölçümü
Yalnız ölçüm; ana masa kuralı DEĞİŞMEDİ.
- SORU (kullanıcı: "neden tüm işlemleri takip etmiyoruz"): son 7 günde izlenen trader'lardan günde ~320 adet ≥3000 $ alım görüldü
  (3000–10k: 246/gün, 10k+: 74/gün); işleme dönüşen ~6/gün. Eleme nedenleri (alım/gün): ilk alım değil 125 · düşük puan 47 · taze
  değil 45 · düşen trend 27 · geç sinyal 25 · açık var 18 · düşük likidite 12. Listemizin rastgele bir büyük alıcıdan iyi olup
  olmadığı hiç ölçülmemişti.
- EKLENEN (kontrol grubu): `zincir/pumpakis.py` `_kontrol_aday` / `_kontrol` — herkese açık pump.fun + PumpSwap akışında listemizde
  OLMAYAN cüzdanın ≥ spot.kopya_min_usd alımı (keşfin bot saydığı cüzdan hariç) için `spot/lab.py` `kontrol_ac` çağrılır: aynı tazelik
  (akis_maks_gecikme_sn) ve likidite (kopya_min_lik) süzgeci, taze DEX fiyatı, gerçek teklifli 'kopya' kolu. Gölge tek bir yapay
  trader satırına ('kontrol-grubu', durum 'cikarildi') bağlanır; sinyal satırı yazılmaz (masa kalabalık / taze sayımları etkilenmez);
  kolları ':kontrol:gec' (puan, oda testi, kadro, bekçi, kural sınavı dışı); dipq açılmaz. Sınırlar: `pump_akis.kontrol_saatlik` 8,
  `pump_akis.kontrol_token_dk` 120, `pump_akis.kontrol` True. Ek RPC: yalnız yeni PumpSwap havuzunda 2 getAccountInfo (önbellekli).
- EKLENEN (adil ölçüm için): kural büyüklüğündeki her gölgenin tokeni, gölge erken kapansa da 6 saat fiyatlanır
  (`SpotLab.UFUK_IZLE_SN`, bellekte). Önceden ileri fiyat yalnız gölge açıkken kaydediliyordu (360 kural gölgesinin 108'inde 30 dk
  mumu vardı); kontrol gölgeleri (trader satışı izlenmez, uzun açık kalır) haksız yere farklı örneklenirdi.
- ARAÇ `araclar/olcum_kontrol.py`: izlenen / kontrol / kontrol-temiz (tokende ±30 dk izlenen ≥1000 $ alım yok) gruplarında giriş
  fiyatından 30 dk / 2 sa / 6 sa sonraki getiri + 'kopya' kolu. Karar için her grupta ≥100 gölge, ≥30 token.
- tests/test_v3_kontrol.py (18); 59 dosya, 1260 test.

### Kadro fikri (aday -> ana oda) geriye dönük ölçüldü (kullanıcı: "o fikir hakkında ne düşünüyorsun")
Sinyal ANINDAKİ trader durumu trader_log geçişlerinden kuruldu (gelecekten bilgi yok); 29 Eki–14 Kas.
- OKUNAN FİYATLA ('ana' kolu, n105.265): sinyal anında 'oda' olan trader'ların alımları +%8,5 (n2.523, GA +6,2..+11,0, yarılar
  +6,0 / +10,8, en iyi 3 hariç +%7,9, 241 trader); kadro (oda + deneme) +%5,4; kadro dışı −%10,9. SEÇİM GERÇEK VE KALICI.
- GERÇEK TEKLİFLE ('kopya' kolu, n15.027): oda −%3,2 (n539, GA −7,1..+0,7), kadro −%4,2 (GA −7,1..−1,2), kadro dışı −%7,5.
  Seçim yine 3–4 puan iyi ama eksi. Kural büyüklüğünde: oda n40 +%0,0 (GA −15..+20, medyan −%11), kadro dışı −%1,3.
- YORUM: kadro iyi trader'ı doğru buluyor; ama o trader'ın kârı, bizim satın alabildiğimiz fiyatta yok. Aynı trader'larda okunan
  fiyat ile gerçek teklif arasında ~12 puan fark var: kazanç, alımdan sonraki ilk saniyelerde oluşuyor (ve teklif kolu, bandı aşan
  koşucuları hiç alamıyor). Yani trader becerisi var, kopyalanabilir değil. Kadro fikri "kimi izleyeceğiz" sorusunu çözmüş,
  "nasıl gireceğiz" sorusu açık. Dip girişi kolu (dipq) tam bu soruyu ölçüyor; sonuçları trader durumuna göre de kırılmalı.

## 15 Kas — Likidite eşiği ölçümü (kullanıcı: "izleyip küçük adımlarla geliştirelim"; ilk adım): kural DEĞİŞMEDİ
YÖN (15 Kas, kullanıcı): "Ben bu işlemlerin kazandıracağını düşünüyorum, izleyip görelim, ufak ufak değişikliklerle daha iyi hale
getirelim. Hem programı, hem sistemi." -> küçük, geri alınabilir adımlar; program iyileştirmeleri serbest, kural değişikliği veriyle.
Araç: araclar/olcum_likidite.py (salt okunur; alım ≥3000 $; token kümeli GA; 29 Eki–14 Kas).
- SORU: son iki büyük kayıp (FOOD −%32, GTA$ −%20) 30–100k bandındaydı; eşik 30k -> 100k olsa?
- LAB gerçek teklif, masanın girdiği küme (n264): ≥30k +%0,8 (GA −2,6..+4,7) · ≥100k +%0,4 (GA −2,1..+2,9). Bütün trader'lar (n475):
  ≥30k −%1,3 · ≥100k −%1,3. ANA MASA (n112): ≥30k +%0,5 · ≥100k −%1,0. Eşiği yükseltmek hiçbir ölçüde iyileştirmiyor.
- 30–100k BANDI PİYANGO GİBİ: masa kümesinde ort +%3,8 ama medyan −%18, kazanma %35, en iyi 3 hariç −%9,6 (ana masa: ort +%8,6,
  medyan −%7, en iyi 3 hariç −%12,6). Çoğu işlem büyük kaybeder, birkaçı çok kazanır; eşiği yükseltmek kayıpları da büyük kazananları
  da atar. Bandın ortalaması sıfırdan ayrılmıyor (GA −14..+26).
- BANT AYRINTISI (masa kümesi): 100–250k −%3,8 (GA −12,3..+2,2) · 250k–1M +%4,0 (GA −0,3..+8,3, medyan 0, kazanma %50, en iyi 3
  hariç +%2,2, 18 token) · 1M+ −%0,7 (GA −1,7..−0,2, n103, 15 token: büyük tokenlarda kopya = maliyet kadar kayıp).
  250k–1M tek "en iyi 3 hariç artı" bant, ama altı banttan seçildi ve ilk yarısı −%0,6: aday, kural değil. 1M+ girişleri kâr
  getirmiyor ama zarar da küçük (ana masa n48 +%0,0); elenmedi.
- KARAR: likidite eşiği 30k kalır. İzlenecek: 250k–1M bandı (ileriye dönük), 1M+ girişlerinin yer kaplaması.

## 15 Kas — Stop seviyesi ölçümü (küçük adımlar, 2.): kural DEĞİŞMEDİ (stop −%30 kalır)
Araç: araclar/olcum_stop.py (salt okunur). Lab kolları stop20 / stop25 / ana (stop30) / stop40 aynı gölgede aynı girişle; eşli fark
(kol − ana), token kümeli GA. 29 Eki–14 Kas.
- KURAL BÜYÜKLÜĞÜ, bütün trader'lar (n750, 162 token): stop20 − ana −1,03 puan (GA −2,3..+0,2; yarılar −0,7 / −1,3) · stop25 − ana
  −0,55 (GA −1,4..+0,2) · stop40 − ana +0,32 (GA −0,5..+1,2).
- MASANIN GİRDİĞİ KÜME (n452, 142 token): stop20 − ana −1,65 (GA −3,8..+0,2; yarılar −1,1 / −2,2) · stop25 − ana −0,93
  (GA −2,3..+0,2) · stop40 − ana +0,48 (GA −0,9..+1,9; yarılar −0,1 / +1,1).
- NEDEN: stop20 gölgelerin %15–18'inde ana kuraldan ayrışıyor; ayrıştığında çoğunlukla (82/114) ~9 puan kurtarıyor ama geri kalanında
  (32/114) ortalama 47 puan kaçırıyor (−%20'yi görüp sonra +%60..+%100 kapananlar). Dar stop sık küçük kazanç, seyrek büyük kayıp.
- SIRALAMA TEKDÜZE: stop ne kadar genişse sonuç o kadar iyi (stop20 < stop25 < stop30 < stop40), ama stop40'ın farkı sıfırdan ayrılmıyor.
- ANA MASA çelişiyor ama zayıf: 114 işlemde x0,80 altını gören 17'nin 15'i o seviyeden daha kötü kapandı (x0,80'de çıkış kaymasız
  hesapla +0,90 puan/işlem); x0,85'te çıkış −0,24 puan/işlem. n küçük, hesap iyimser (kayma ve satış maliyeti yok); ayrıca ana masa
  gerçek teklifle girdiği için lab'ın "düşüp koşan" gölgelerinin bir kısmına zaten giremiyor.
- KARAR: stop −%30 kalır; daraltmak lab'da iki yarıda da zararlı. stop40 aday değil (fark anlamsız). İzlenecek: ana masada x0,80
  altını görüp toparlayan işlem sayısı (bugün 2/17).

## 15 Kas — Spot stop −%30 -> −%40 (kullanıcı kararı) ve panel "Ölçüm" sayfası
STOP (kullanıcı: "Stopu da −40 yap"): spot.stop_pct 30 -> 40, panel ayar ucundan (karar defteri no 53, 15 Kas 09:46); sıcak yüklendi,
açık işlemlere de uygulanır. Süreli stop (6 sa −%25, 12 sa −%20, 18 sa −%15, 24 sa −%10) DEĞİŞMEDİ. Kod varsayılanı (ayar.py) 30 kaldı.
- KANIT DURUMU (dürüst kayıt): lab'da stop40 − stop30 eşli farkı +0,5 puan (masa kümesi n453, GA −0,8..+2,3), bütün trader'lar +0,3
  (n750, GA −0,4..+1,3): yön artı, sıfırdan AYRILMIYOR; en iyi 3 hariç −0,3 / −0,2. Yani değişiklik zarar beklentisi taşımıyor ama
  kazanç kanıtı da yok; tek işlemde en büyük kayıp %30'dan %40'a çıkar.
- LAB: spot kollarına stop30 eklendi (kurallar.py) -> eski kural aynı gölgede ölçülmeye devam eder; stop40 kolu artık ana ile aynıdır.
  araclar/olcum_stop.py 'ana' kolunu stop30 sayar: 15 Kas 09:46 sonrasındaki gölgeler için geçersiz (Ölçüm sayfası doğrusunu yapar).
- GERİ ALMA ÖLÇÜTÜ: değişiklikten sonraki gölgelerde stop40 − stop30 eşli farkı n≥60'ta aralığıyla sıfırın altındaysa −%30'a dönülür.

ÖLÇÜM SAYFASI (kullanıcı: "Evet, ekle"): panelde 5 Bekçi'den sonra "Ölçüm" (kısayol ö). Komut çalıştırmadan görülür; yalnız ölçer.
- etre2/olcum.py (yeni): kanıt kapısı · dip girişi (kopya / dip3 / dipq eşli farklar, teklif / dip okuması, dipq kararları) · kontrol
  grubu (izlenen / listede olmayan, 30 dk – 2 sa – 6 sa) · kadro (sinyal anındaki durum, gerçek teklif ve okunan fiyat) · stop
  (stop40 − stop30; 15 Kas öncesi 'ana' = stop30). Tanımlar araclar/olcum_*.py ile aynı; aralık token kümeli bootstrap.
  Her eşli farka okuma etiketi: veri az (n<60) / sıfırdan ayrılmıyor / artı ama kırılgan / artı / eksi.
- GET /api/olcum (sunucu.py): hesap ~30 sn sürer -> ayrı iş parçacığı, kendi salt okunur bağlantısı, 30 dk önbellek, aynı anda tek
  hesap; "Yeniden hesapla" en sık dakikada bir. Bir bölüm hata verirse diğerleri yine gösterilir.
- İLK OKUMA (15 Kas 10:00): dipte gerçek teklif (dipq) 11 gölgede ort −%20; dipq − kopya n7 −2,0 puan; teklif okunan dip fiyatından
  medyan +%9,3 pahalı (n13, hepsi pahalı) -> ön yazılı ölçüte göre (>%2) dip3'ün okunan fiyatlı +7,9 puanı SATIN ALINAMIYOR görünüyor;
  n küçük, karar n≥60'ta. Kontrol 17 gölge / 17 token (veri az). Kadro gerçek teklif +%0,6 (n53, GA −12,6..+15,3), kadro dışı −%1,4.
- Test: tests/test_v3_olcum.py (35). Toplam 60 dosya, 1295 test.

## 15 Kas — Puansız (ilk kez görülen) trader ölçümü: kural DEĞİŞMEDİ
SORU: spot kuralı puanı 45'in altındaki trader'ı eler ama puanı HENÜZ OLMAYAN trader geçer. v3'teki 20 spot işleminin 5'i, FOMO
akışından işlemden ~0,5 sn önce listeye eklenen cüzdanlardan açıldı (ETH, ZEC, NEET, USELESS, CARDS); hepsi sonradan 39–40 puan aldı.
Araç: araclar/olcum_puansiz.py (salt okunur; kural büyüklüğü; token kümeli GA; puansız kaydı 4 Kas'tan beri).
- LAB gerçek teklif (4–15 Kas): puan ≥45 −%0,7 (n233, GA −5,5..+3,6) · puan <45 −%4,6 (n100, GA −9,0..−0,9; iki yarı −4,3 / −4,8:
  puan süzgeci tutuyor) · puansız n3 (ölçülemez). İlk kez görülen cüzdanların gölgeleri 'kopya' kolunda değil 'kopya:akisgec:gec'
  etiketinde tutuluyor: n34, ort −%1,0, medyan −%3,1, kazanma %41 -> puanlı (≥45) gruptan ayırt edilemiyor.
- ANA MASA (10 Kas+): ilk kez görülen trader n7 ort +%7,9 (GA −1,4..+19,5; en iyi 3 hariç −2,1) · diğer n24 −%0,6 (en iyi 3 hariç −13,7).
- KARAR: boşluğun zarar verdiğine dair kanıt yok (lab'da puanlılarla aynı, masada daha iyi ama n7); kural kalır. "Sonradan <45 alanlar
  kötü" gözlemi gelecekten bilgidir, süzgeç olamaz. İzlenecek: ana masada ilk kez görülen trader işlemleri n≥30.

## 15 Kas — Gemini önerileri: MFE, gelişmiş trader puanı, kaldıraç azaltma ölçümleri: kural DEĞİŞMEDİ
Kullanıcı sistemi Gemini'ye anlattırdı (soru metni sohbette); üç öneri eldeki veriyle ölçüldü. Kullanıcı ayrıca sordu: "bütün trader'ları
daha derin bir puanla sürekli puanlasak; 3000 $ / 30k üstünde puanı eşiğin üstündekilere, en iyilerin 100 $ üstü bütün alımlarına
girsek, ama işlem açılmaya devam etsin". Ölçütler her betiğin başında, çalıştırmadan önce yazıldı. Hepsi salt okunur.
1. MFE (araclar/olcum_mfe.py; kural büyüklüğü, kopya kolu = gerçek teklifle giriş, 29 Eki–15 Kas, n504 gölge / 83 token):
   - kopya kolunun pozisyon içi zirvesi medyan x1,056 (p75 x1,17, p90 x1,41); %92 bir an artıya geçiyor, %53'ü +%5'i, %38'i +%10'u,
     yalnız %8'i 1,5x'i (ana para hedefi) görüyor. Ölçüt (medyan < x1,05 -> çıkış hiçbir şeyi kurtarmaz) SINIRINDA: z okunan fiyattır
     (üst sınır); satılabilir teklifle büyük olasılıkla x1,05'in altında.
   - Kâr alma / süre kollarının eşli farkı (kol − ana, aynı gölge): hiçbiri artı değil. erken35 +0,7 puan (GA −0,2..+1,6, yalnız ikinci
     yarı, en iyi 3 hariç 0), tp_erken −0,1, zirve50 −0,3, sure_yok −0,5. Merdiven yüksek ama daha erken kâr almak da kazandırmıyor.
   - BANT SORUSU (Gemini 1.1): 800 kural gölgesinin 296'sında kopya kolu yok; nedenleri bant_ust 170, None 88, fiyat_etkisi 25.
     Okunan fiyatla ('ana' kolu): kopyası olanlar −%2,1 (n505) · bant_ust +%11,8 (n170, GA +4,7..+19,0, yarılar +10,8 / +13,0, en iyi 3
     hariç +9,5) · diğer nedenler −%4,0. Yani tavanı aşan alımlar okunan fiyatta gerçekten iyi (ters seçim görüntüsü).
     AMA aynı 170 gölgede o anda alınan teklif (durum_json.kx) lab girişinden medyan +%9,2 pahalı (p25 +4,8, p75 +17,6, p90 +29,7);
     teklif fiyatından alınsaydı ort −%1,4, medyan −%4,3 (GA −7,6..+4,4, yarılar −0,2 / −2,6, en iyi 3 hariç −3,6). Kazanç, alabildiğimiz
     fiyatta yok -> bandı açmak / bantsız kol bu veriyle GEREKSİZ. (Çıkış yolu okunan 'ana' kolundan; satış sapması yok: iyimser.)
2. GELİŞMİŞ TRADER PUANI (araclar/olcum_puan_ileri.py; ileri yürüyüş: puan yalnız çıkışı t'den önce olan geçmiş kopya sonuçlarından,
   büzülmüş ortalama K=10, sonuç −%100/+%200 kırpık; 16.042 kopya gölgesi, 5.466 trader, 17,3 gün):
   - Kural A (≥3000 $, lik ≥30k): bütün n504 −%1,2 (29/gün) · bugünkü süzgeç (oz.puan ≥45 ya da puansız) −%0,2 (n386, 22/gün,
     GA −2,8..+2,1) · BİRİNCİL kopya-puanı > 0: n22 (1,3/gün) −%1,5, medyan −%13,8 -> ÇÜRÜDÜ. Eşik > −%5: n148 −%1,6. Okunan fiyattan
     kurulan puan > 0: n55 +%0,15, medyan −%10,4, en iyi 3 hariç −6,6.
   - Bugünkü puanın eşiği yükseltilirse (oz.puan gölge açılışında donmuş; bilgi, çoklu test): ≥45 n359 (21/gün) −%0,3 · ≥55 n257
     (15/gün) −%0,04 · ≥65 n131 (7,6/gün) +%1,3 (GA −4,2..+7,3, yarılar −0,1 / +3,2, en iyi 3 hariç −1,1) · ≥75 n54 (3,1/gün) −%1,1.
     Hiçbir eşik sıfırdan ayrılmıyor; ≥65 izlenecek dilim, kural değil.
   - Kural B (en iyilerin ≥100 $ bütün alımları): bütün n7.770 −%5,9 · BİRİNCİL kopya-puanı > +%5 (n≥10): n24 (1,4/gün) −%8,8 -> ÇÜRÜDÜ.
     kopya-puanı > 0: n262 −%7,8 (GA −12,7..−3,5). Bugünkü oz.puan ≥60, lik ≥30k: n781 (45/gün) −%1,6, yarılar +0,1 / −2,8.
   - Puanın kalıcılığı: kopya-puanı dilimleri −%10 altı −%9,7 · −10..−5 −%4,8 · −5..−2 −%3,6 · −2..0 −%5,0 · 0..+2 −%6,5 ·
     +2..+5 −%5,9 · +5 üstü −%5,1. Geçmiş gerçek-teklif sonucu YALNIZ en kötüleri ayırıyor; iyi görünen trader'ın sonraki
     sonucu ortalamadan iyi değil (ortalamaya dönüş). Bugünkü puan süzgecinin de yaptığı budur (zararı eler, kâr üretmez).
   - SONUÇ: daha derin puanla "en iyilerin işlemlerine girmek" bu veriyle kâr üretmiyor; eşik yükseldikçe işlem sayısı da günde
     1'in altına düşüyor. Yalnız bilgi (çoklu test): kural büyüklüğünde kopya-puanı ≤ 0 olanlar n201 −%2,4 (GA −6,3..−0,3).
3. KALDIRAÇ AZALTMA (araclar/olcum_kal_azaltma.py; arsiv.hl_dolum adres başına, 840 trader, ileri dönük kapanmış ve kısmi azaltmalı
   10.272 bölüm; fiyat getirisi, maliyet %0,15, BTC çıkarılmış, trader kümeli GA):
   - Bugünkü kural Gemini'nin varsaydığı gibi değil: ~11 $ pozisyonda 10 $ altı parçalar birikir, pratikte trader ~%91 azaltınca tam
     çıkılır. M (bugünkü) altcoin n5.938 +%0,016 (GA −0,13..+0,17).
   - Z (ilk anlamlı azaltmada zarardaysa hemen çık) − M: n2.402 −0,25 puan (GA −0,39..−0,13; iki yarı eksi) -> ÇÜRÜDÜ, bugünkü kural iyi.
   - H (kârdaysa azaltmayı yok say, tam kapanışı bekle) − M: n3.536 −0,05 (GA −0,12..+0,02) -> ayrışmıyor.
   - Yalnız bilgi (8 dilimden biri, çoklu test): kârda short'larda H − M +0,13 (GA +0,03..+0,24); ama tam kapanışı 48 sa'ten uzun
     sürenler (197 / 1.702) çıkınca +0,045 (GA −0,07..+0,15) -> masanın 48 sa sınırında geçerli değil. Long'larda −0,22.
   - Kollar canlı 48 sa sınırını ve %10 fiyat stopunu modellemiyor; başabaş stopu da modellenmedi (HL pozisyon içi fiyat yolu yok).
GENEL: üç ölçüm de bugünkü kuralı destekliyor; hiçbir kural değişmedi, ayar değişmedi, motor yeniden başlamadı (etre2/ dokunulmadı).
Bant sorusu da teklif kaydıyla (kx) yanıtlandı: tavanı aşan alımların kazancı alabildiğimiz fiyatta yok.

## 15 Kas — On fikir ölçümü (kullanıcı: "bütün kombinasyonları deneyince de mi kâr yok? ör. en kötüleri elesek"): kural DEĞİŞMEDİ
Araçlar: araclar/olcum_on_fikir.py (spot 1–8), araclar/olcum_on_fikir_kal.py (kaldıraç 9–10). Ölçüt ve parametreler çalıştırmadan
önce betik başına yazıldı. Çoklu test (10 fikirde şans eseri ~1 "kazanan" beklenir) yüzünden ölçüt tek fikir ölçümlerinden sıkı:
ort > +%1 (spot; ücret/kira dahil değil) / > +%0,1 (kaldıraç fiyat getirisi), kümeli GA altı > 0, iki yarı artı, en iyi 3 hariç > 0,
günde ≥3 işlem. Veriden eşik seçen fikirler eşiği ilk yarıda seçti, yalnız ikinci yarı raporlandı.
SPOT (kural büyüklüğü + kopya kolu, n505, 29 Eki–15 Kas; kıyas: süzgeçsiz −%1,2, bugünkü masa süzgeci −%0,2):
  1 masa süzgeci + geçmişi ≤ −%5 olan trader'ı ele: n353 (21/gün) +%0,5, GA −2,0..+3,4, en iyi 3 hariç −0,6 -> geçmiyor
  2 tokenin son 24 sa kopya ort < 0 ise girme: −%0,4 · 4a SOL 24 sa yükselişte: −%3,5 (n131; düşüşte +%0,2; SOL 101 -> 71 $)
  4b piyasa nabzı (son 6 sa kopya ort > 0): n12 −%8,4 · 7 kalabalık (≥2 başka trader 30 dk): −%2,7 (tek başına −%0,8)
  8 tekrar giriş: −%1,5 (ilk giriş −%0,8) · 3 saat dilimi (ilk yarıda seçilen UTC 12–16, 20–24): ikinci yarı +%0,3, yarılar +4,0 / −3,4
  6 alım/likidite orta üçte bir: ikinci yarı +%0,4, en iyi 3 hariç −1,2
  5 token özellikleri (oz.* 10 Kas+, n128): ilk yarıda seçilen yaş orta üçte bir ilk yarıda +%13,5 -> ikinci yarıda −%0,6 (n13):
    aşırı uyumun ders kitabı örneği.
KALDIRAÇ (arsiv.hl_dolum, ileri dönük kapanmış altcoin bölümleri n7.547, 550 trader, BTC'siz, çıkış bugünkü kural):
  9 en kötüleri ele (14 g ort < 0 hariç, geçmişsiz dahil): maliyet %0,15 ile +%0,19 (GA +0,03..+0,35, yarılar +0,32 / +0,05, 152/gün)
    -> ilk koşuda ÖLÇÜTÜ GEÇTİ; maliyet %0,30 ile +%0,04 (geçmiyor). Bugünkü seçim (K0) +%0,26 ama ikinci yarı −0,005, 3 hariç 0.
  10 en kötülerin tersi: −%0,52 (maliyet iki kez) -> ortalamaya dönüş; çürüdü.
  DOĞRULAMA (sonucu görmeden önce yazıldı): kaldıraç lab 'ana' kolu (bizim gecikme + sim maliyet, n11.850): tümü −%0,06 ·
    fikir 9 −%0,04 (GA −0,12..+0,06) · elenenler −%0,12 · K0 +%0,07 (GA −0,11..+0,25, 3 hariç −0,02). Fikir 9 bağımsız veride
    GEÇMEDİ -> aday değil. Eleme kötüleri ayırıyor ama kalan artıya geçmiyor; dolumdaki +%0,19 bizim gecikme/maliyetimizde yok.
SONUÇ: 10 fikirden aday 0. Ortak örüntü yine aynı: geçmiş en kötüleri ayırıyor (bugünkü puan süzgeci ve seçim bunu zaten yapıyor),
ama hiçbir süzgeç kalanı alabildiğimiz fiyatta ve maliyette artıya geçirmiyor.

## 15 Kas 18:40 — Spot SOL birimine döndü + yalnız spot sıfırlandı; kopyalama ve aday izleyici onarımı (kullanıcı: "usdc ile değil spotta sol ile hareket edelim, açık işlemleri kapat ve kasayı sıfırla, tüm sistemi kontrol et")
- AYAR: settings.json `spot.birim` "USDC" -> "SOL" (motor kapalıyken; yalnız bu anahtar değişti, satır sonu korundu). Kod iki birimi de
  destekliyordu (v3); SOL kasada alım SOL -> token, satış token -> SOL, defter tutarları SOL. Kasa dolar değeri SOL fiyatıyla oynar:
  19 Eki–13 Kas'ta SOL 104 -> 80 $ iken bu, işlemlerden bağımsız yaklaşık −40 $ etkiydi (panelde "SOL fiyat etkisi" satırı).
- SIFIRLAMA: `araclar/sifirla_v3.py --uygula --taraf spot` (yeni: `--taraf spot|kaldirac` tek masa; spot kasası settings'teki birimle
  yazılır). 9 açık spot işlemi son fiyattan 'sifirlama' ile kapandı (toplam −2,12 USDC), 23 işlem `ana_arsiv`'e, yeni kasa 2,8071 SOL
  (200 $, SOL 71,25 $). Yedek: veri/yedek/etre2_20261115_1841_v3_sifirlama_oncesi.db (2,67 GB). KALDIRAÇ SIFIRLANMADI (birim değişikliği
  onu etkilemiyor; 10 açık işlem, kasa 201,9 $, karne n34 sürüyor). Spot risk karnesi yeni dönemde pilot ×0,5 (0/30).
- KOPYALAMA (kullanıcı: "cüzdan adresini kopyalayamıyorum" / "programda da tek tıklamayla kopyalanabilir olsun"): masaüstü
  penceresinde navigator.clipboard izinsiz kalıyordu. Yeni `etre2/pano.py` (Windows panosu, ctypes; ≤200 karakter tek satır) +
  `POST /api/pano` (yalnız panelin kendi isteği; başlıksız istek 403). `web/ortak.js` `kopyala()`: sunucu -> clipboard API ->
  execCommand -> olmazsa seçili metin kutusu. Canlıda denendi: adres panoya yazıldı.
- ADAY İZLEYİCİ (sistem kontrolünde bulundu): kadro değişince onlarca logsUnsubscribe aynı anda gidiyor, Chainstack ücretsiz uç
  -32005 "RPS limit" ile reddediyor, abonelikler yaşamaya devam edip sahipsiz bildirim seliyle bağlantıyı koparıyordu (sağlıkta
  `aday bagli:false`, kalite uyarısı izleyici_aday). `zincir/izleyici.py`: bırakmalar aboneliklerle aynı aralıkla (abone_ara) gider;
  istek sınırıyla reddedilen bırakma artan beklemeyle en çok 4 kez yinelenir; bırakmadan sonra toplam abonelik sayısı güncellenir
  (eskiden sağlıkta eski kalıyordu). tests/test_v3_sahipsiz.py +3 (sınır reddi, bağlantı korunur, aralıklı gönderim).
- GÜNLÜK KONTROLÜ: 12–15 Kas ERROR'larının neredeyse tamamı (pumpakis 8.618, haberci 5.323, sinyal yazılamadı 12.570...) 12 Kas
  08:17'deki veritabanı takılmasından; sonra tekrarlamadı. Süregelen uyarılar: WAL checkpoint meşgul (533), pump akış kopmaları,
  Telegram foto zaman aşımı, olay döngüsü kısa kilitleri (bilinen mimari borç, DEVIR §3).
- Testler: tests/test_15kas_pano.py (10) eklendi; 61 dosya, 1308 test geçti.
- ADAY İZLEYİCİ, ASIL NEDEN (19:00–19:50, canlı ölçümle): uç sağlam (ayrı deneme bağlantısında 3 abonelik 0,1 sn'de yanıtlandı).
  Sorun bizim döngüde: (1) aday/lab listesi birkaç saniyede bir değiştiği için her değişiklikte abone ol / bırak yapılıp `continue`
  ediliyor, sunucu yanıtları ve bildirimler dakikalarca OKUNMUYORDU (sağlıkta abone 0, bildirim 0); (2) okunmayan kuyruktaki
  bildirimler, bırakmadan sonra gelince "sahipsiz" sayılıyor ve yoğun bir cüzdan (DYmkXj) 60 eşiğiyle bağlantıyı koparıyordu
  (14 Kas'taki "sahipsiz kaçak" tanısının da büyük olasılıkla asıl nedeni bu; o gün mekanizma doğrulanmadan yazılmıştı).
  DÜZELTME `zincir/izleyici.py`: liste eşitlemesi açık bağlantıda en sık `ESITLE_SN` 10 sn'de bir (ilki beklemeden); sahipsiz eşiği
  sunucu bırakmayı onayladıktan sonra hemen, onay yokken `SAHIPSIZ_TOLERANS_SN` 120 sn sonra sayar; reddedilen abonelik sayısı
  sağlıkta `abone_red`. CANLI SONUÇ (19:38 başlangıç, 12 dk): 4,5. dk'dan beri bağlı, 343/343 abonelik, kopma 0, sahipsiz sabit 37,
  kalite uyarısı yok. tests/test_v3_sahipsiz.py 16 (açlık, tolerans, onaylı sızıntı); 61 dosya, 1311 test.

## 15 Kas 20:30–21:10 — Gerçeğe hazırlık: seçim karnesi kapısı kaldırıldı, Telegram / FOMO onarımı, spot→vadeli aktarım (kullanıcı: "kaldıraçta gerçeğe geçmek için seçim karnesi gibi bir şey var onu kaldır, her şey gerçeğe geçmeye hazır olsun, hata, çalışmayan api, geç gelen veri olmasın")
- KAPI: `gercek.py` kaldıraç denetimlerinden "Seçim karnesi piyasadan arındırılmış artıda" (11 Kas) KALDIRILDI. Piyasasız karne Bekçi'de
  ölçüm olarak sürer; panel ve bekçi metni "yalnız ölçüm; gerçeğe geçişi engellemez" der. Kalan kapılar teknik: cüzdan, bakiye
  (genel.gercek_min_usd 100 $), deneme işlemi, anahtar yedeği. Durum (20:40): spot 0,93 SOL (1,40 SOL gerekli), 0,01 SOL denemesi ve
  yedek TAMAM; kaldıraç vadeli 0 $, spot 10 USDC, deneme ve yedek yapılmadı.
- SPOT→VADELİ: kullanıcının Hyperliquid içi gönderdiği 10 USDC spot bakiyesine düştü, bot vadeli hesap değerini okuduğu için "görünmüyor"du.
  `hl/borsa.py` `sinif_aktar` (usdClassTransfer, kullanıcı imzası; imza yerel anahtarla kurtarılarak sınandı, zincirde denenmedi),
  `gercek.py` `_kaldirac_aktar` (ONAYLIYORUM; spot USDC'nin tamamı, aşağı yuvarlanmış) + sihirbazda "Spot USDC'yi vadeliye aktar"
  düğmesi; durumda `spot_usdc`, yatırma notu güncellendi. Bot bunu kendisi çağırmaz.
- TELEGRAM: 20:09'dan beri HER sendPhoto 60 sn'de ReadTimeout (yeni motorda da). Aynı kart aynı gruba geçersiz yanıt parametresiyle
  0,2–0,4 sn'de yükleniyor (mesaj gitmeden) -> yol sağlam; motor içi neden BELİRSİZ. `telegram/api.py`: büyük PNG JPEG'e çevrilir,
  zaman aşımı 90 sn, ReadTimeout'ta en çok 2 deneme (görsel gitmiş olabilir: çoğaltma yok), gitmezse altyazı düz mesaj olarak gider;
  uyarı satırına boyut / süre yazılır. tests/test_15kas_telegram_foto.py (6).
- FOMO: sessizlik bekçisi "hiç mesaj yok"a bakıyordu; sunucu başka zincir mesajı gönderdikçe zamanlayıcı sıfırlanıyor, Solana alarmı
  20:02–20:20 kesik kaldı (kalite uyarısı fomo_sessiz). Artık 600 sn GEÇERLİ Solana alım/satım alarmı yoksa yeniden bağlanır.
  tests/test_15kas_fomo_sessiz.py (3).
- İNCELENİP SORUN SAYILMAYANLAR: Jupiter `hata` sayacı yeniden denenip başarılan ağ hatalarıdır (3 günde 5 kalıcı teklif hatası);
  pump akış bacak kopmaları herkese açık uçta olağan (yenileme çalışıyor); yavaş DB çağrıları (0,5–1,2 sn) bilinen borç.
- Bekçi "BOZUK" (kullanıcı sorusu): spot kural karnesi (günde bir, 04:00) süzgeçten geçen gerçek teklifli 75 gölgede ort +%1,4 ama son
  yarı −%3,3 (< −%3 eşiği) -> "kural son 5 günde kötüleşti" ölçüm hükmü; yazılım arızası değil, işlemi durdurmaz.
- Testler: 63 dosya, 1320 test.

## 15 Kas 20:53 — İKİ MASA GERÇEK MODDA (kullanıcı sihirbazdan geçti)
- Spot: 20:53:45 gerçek, kasa 3,1656 SOL (≈226 $; birim SOL); 0,01 SOL denemesi 18:44'te başarılı. Kaldıraç: 20:53:51 gerçek, kasa
  246,79 USDC; kullanıcının Hyperliquid içi gönderdiği 246,81 USDC spot bakiyesinden yeni `kaldirac_aktar` adımıyla vadeliye taşındı
  (20:52, accountClassTransfer — zincirde ilk kullanım, başarılı); BTC aç-kapat denemesi 2 kez başarılı (64518 -> 64523, 0,00018 BTC).
  İlk aktarma denemesi 'Borsa' object has no attribute 'sinif_aktar' ile düştü: kod diskteydi, gözetmen motoru henüz yeniden
  başlatmamıştı (10 dk kuralı); para hareket etmedi.
- Denetim (20:55): sınırlar yalnız geçerli modu sayıyor (kaldirac/masa.py `gercek=?`, spot masa `gercek=?`) -> geçişten önce açılmış
  9 kaldıraç + 1 spot SİM pozisyonu kendi kurallarıyla kapanacak, gerçek girişleri engellemez. Risk karnesi gerçek dönemde pilot ×0,5.
  Geçişten sonra günlükte ERROR yok, kalite uyarısı yok.
- TELEGRAM: 20:55'ten sonra yalnız görsel değil düz mesaj ve getChat / sendChatAction da 25 sn'de zaman aşımına düşüyor; getMe 0,25 sn.
  Botun bu gruba gönderim yolu Telegram tarafında yanıt vermiyor (aynı uçlar 20:3x'te 0,3 sn'de yanıtlıyordu; arada 502 Bad Gateway).
  Kod sorunu değil. Kullanıcının istediği geçiş bildirimi 3 denemede ReadTimeout (iletilmiş olabilir, doğrulanamadı); haberci
  bekleyen olayları Telegram düzelince gönderir.

## 15 Kas 21:10 — Akşam kontrolü aracı (kullanıcı: "her akşam sistemin sağlığını ve durumunu ölçeceğiz")
- `araclar/aksam_kontrol.py` (salt okunur, `etre2/` dışında: motor yeniden başlamaz). Ayrıntı DEVIR_NOTLARI §5.
- İlk çalıştırma 21:09 (gerçek dönem 16 dk): spot zincir 3,16565 SOL = defter (fark 0); HL 246,79 $ = defter, pozisyon/emir 0;
  gerçek işlem yok; ERROR 0; Telegram 21:02'de yeniden gönderebildi; bayrak yalnız SARI pump_gecikme. Cüzdanda kırıntı USDC + RACE.
- Tespit (karar kullanıcıda, uygulanmadı): spot −%40 ve kaldıraç −%10 stoplar yalnız motor içinde; düşüş devre kesici motora bağlı
  değil; gözetmen kod değişince açık gerçek pozisyon varken de motoru yeniden başlatır.

## 15 Kas 22:30 — Ters yön sinyali ölçümü (kullanıcı: "short varken long gelince atlıyoruz, inceleyip yorumla"): kural DEĞİŞMEDİ
- Kural: seçimli kopyada coinde açık pozisyon varsa yeni sinyal `acik_var` ile atlanır (HL hesap başına coin başına tek net pozisyon).
- Lab ikizi (kol ana, sonuc/kaldirac, maliyet dahil, 6 Kas+): açılan n150 ort +%0,24; atlanan aynı yön n33 −%0,10; atlanan TERS
  yön n26 −%1,18 (GA −2,58..+0,14). "Eskiyi kapat, yeniyi aç" n17: fark −%4,35 (GA −6,84..−1,86); eskiyi tutmanın kalan getirisi
  +%2,69. Ters sinyal alan pozisyon (n8) ile almayan (n27) arasında fark yok -> ters sinyal "eski pozisyon bozuldu" işareti de değil.
- Uyarılar: n küçük; flip farkında piyasa hareketi iki kez sayılır; örneklerin çoğu ZEC. Sonuç: atlamak doğru, değiştirilmedi.

## 15 Kas 23:50 — Panel kasa eğrisi ucu canlı kasaya bağlandı (kullanıcı: "grafik + diyor ama çizim eksi gösteriyor")
- Neden: eğri `kasa_seri`den (5 dk'da bir) çiziliyordu, uçtaki yüzde/renk canlı kasadan. 23:41:54 kaydı BUTTHOLE gerçek alımından hemen
  sonra 3,1630 SOL (yeni tokenin anlık değeri + ücret/kira), canlı kasa 3,1666 -> etiket "+%0,03", çizgi dibe iniyordu. Para hatası yok.
- `web/terminal.js` tarafBlok: seriye canlı değer son nokta olarak eklenir (spot k.toplam, kaldıraç k.toplam_usd). Panelde doğrulandı.

## 16 Kas 00:15 — ASTER gerçek stopu + %10 stopun örnek dışı ölçümü (kullanıcı: "aster stop oldu, doğru mu"): kural DEĞİŞMEDİ
- #243668 ASTER short 2x, 23:54 0,60842 (trader 0,60899) -> 00:06 stop 0,67339 (tetik 0,6693; ~%0,6 ek kayma), −1,38 $ (teminatın
  %21,5'i). Fiyat sonra 0,70'e çıktı (tutsaydık ~−1,96 $); trader hâlâ short, −291 $ (hesabının %13'ü). Stop doğru çalıştı.
- Örnek dışı (13 Kas 20:00+, lab eşli fark, birim r = teminat oranı): stop30 − stopsuz n1803 +24,7 r (GA +15,1..+35,0; yarılar
  +22,4 / +2,3); stop50 − stopsuz +27,9 r. Stop kârı koruyor; daha geniş stop (stop50) en az onun kadar iyi, fark küçük -> haftalık izle.
  Not: lab kolları teminat yüzdesi, bizimki fiyatta %10 (2x'te teminatın %20'si); birebir kol yok.

## 16 Kas 00:30 — Daha geniş kaldıraç stopu (kullanıcı: "daha iyi görünüyorsa geniş stop yapalım"): koşul tutmadı, DEĞİŞMEDİ
- Eşli stop50 − stop30 (lab): 13 Kas+ n1981 +2,1 r (GA −1,7..+5,8, anlamsız); 29 Eki+ n14657 +10,9 r ama neredeyse tamamı 5x
  (fiyatta %6 -> %10 genişleme). Fiyat cinsinden bizim %10'un ÖTESİ: 3x (%10 -> %16,7) n2139 +0,47 r ≈ 0; 2x (%15 -> %25) n279 −0,17 r.
- Yorum: fayda stopu fiyatta ~%6'dan %10'a genişletmekten geliyor; bizim stop zaten fiyatta %10. Önceki notta "stop50 en az onun kadar
  iyi" demek teminat yüzdesiyle okunmuş yanıltıcı bir karşılaştırmaydı. Geniş stop pozisyon başı en kötü zararı büyütür.

## 16 Kas 19:15 — Gerçek modda 1. gün akşam kontrolü (kullanıcı: "1 gündür çalışıyor sistem incele")
- Mutabakat temiz: HL 9 pozisyon boy boy defterle aynı, fark −0,01 $; spot zincir defterden +0,0019 SOL fazla (eşik altı; büyük
  olasılıkla kapanan token hesaplarından dönen kira). Motor 21,2 sa kesintisiz; en uzun olay döngüsü takılması 2,7 sn.
- Spot gerçek: 7 açılış, 3 kapanış −0,0315 SOL (rockstar stop −%41,8, BUTTHOLE süreli stop −%27, GTA6 +%45); kasa $ değişimi
  −6,35 = işlem −3,01 (açıklar dahil) + SOL fiyatı −3,34. Kaldıraç gerçek: 24 açılış, 14 kapanış −0,22 $ (2 stop −2,64 $, kalan 12
  +2,42 $); HL ücret toplamı 0,23 $. Giriş gecikmesi 0–2 sn (INJ 62 sn, GTA6 21 sn), kayma ~0. n küçük: kanıt değerlendirilemez.
- kPEPE 07:08 giriş hatası: boş ileti (`masa.py:325` `%s` ile ex; muhtemelen zaman aşımı); HL'de kPEPE dolumu YOK, pozisyon 'iptal'.
  BEKLEYEN küçük düzeltme: ileti `%r` olsun (motor yeniden başlatır; bir sonraki motor değişikliğiyle birlikte).
- Akşam aracı düzeltmesi: sonuc_pct / lab ikizi / devre kesici oranları kesirdi, % olarak yazılmıyordu (−%21,5 "−0,2%" görünüyordu);
  Telegram bekleyen sayısı 'kadro' olaylarını (bilerek gönderilmeyen) artık saymaz.

## 17 Kas — HYPE bozuk zirve + iki gözetmen döngüsü (kullanıcı: "Zirve 4905x'ten geri yazıyor"; "motoru durdu hatası")
- HYPE (98sMhvDw) gerçek spot: iki fiyat kaynağı 70 $ / 342.466 $; referanssız ilk okuma kabul edildi -> zirve x4905 (satış
  teklif teyidi satışı engelledi, para güvende). Düzeltme: `fiyat.referans()` alım dolumunu sıçrama referansı yapar;
  `spot/masa.izle` teklif okumayı yalanlarsa son_x/zirve/dip teklifle yazılır; merdiven satılmadan ilk basamağın üstündeki
  zirve teyitsiz sayılıp sıfırlanır (canlıda 08:38 HYPE x4905 -> x1,00). tests/test_17kas_zirve.py (11). kPEPE giriş hatası
  günlüğü `%r`. NOT: lab bu bozuk fiyatla HYPE ikizini −%101 kapattı (lab teklif teyidi kullanmaz) -> lab ölçümüne dikkat.
- İKİ GÖZETMEN: 17 Kas 00:34 eski gözetmen donan motoru öldürdü; uygulama bekçisi 8801'i boş görüp ikinci gözetmen başlattı.
  Eski gözetmen kilitsiz kaldı; 00:35–18:31 ikisi birbirinin motorunu "sahipsiz" sayıp her dakika kapattı (1052 başlatma;
  Telegram "motor durdu" uyarıları; kaldıraç 16 Kas 19:59'dan beri hiç gerçek işlem açamadı; spot açtı). Para: HL 6 pozisyon
  defterle aynı, yarım işlem yok. Kullanıcı onayıyla fazla gözetmenler durduruldu (18:31), tek gözetmen kaldı.
  Önlem: `calistir.py` `kilit_denetle` (30 sn'de bir: kilit kaybolduysa yeniden al; `veri/gozetmen_pid.txt` başka pid
  diyorsa motora dokunmadan çekil). Çalışan gözetmen eski kodla; yeni kod uygulama/gözetmen bir sonraki açılışında devreye girer.
  tests/test_17kas_gozetmen.py (6). Testler: 65 dosya, 1337.

## 17 Kas 18:45 — Üst band + Telegram kartı özeti yenilendi (kullanıcı: yatırılan / mevcut, açık spot $ ve kaldıraç K/Z, kapanan, SOL etkisi, bugün, 7 gün)
- `durum.genel_ozet` -> /api/durum `genel`: toplam / yatırılan / fark, açık (spot içeride + K/Z, kaldıraç teminat + K/Z), kapanan
  (spot $ kapanıştaki SOL fiyatıyla, kaldıraç $; n, kârlı), SOL etkisi, bugün ve son 7 gün kapanan K/Z (spot/kaldıraç).
  Panel (`terminal.js` b-ozet6: 6/3/2 sütun) ve kart (`kart._ozet` 3×2) aynı rakamları gösterir; eski özet `_ozet_eski` yedek.
  Kontrol: fark ≈ açık K/Z + kapanan K/Z + SOL etkisi (ücret/fonlama kuruşları hariç). `kart_onizle.py` genel'i de üretir.
- İşlem incelemesi (gerçek, 15 Kas 20:53+): spot 11 kapanış +1,65 $ (trader_satti n6 ort +%11,5; stop/süreli stop n3 −%31);
  kaldıraç 19 kapanış +0,36 $ (trader kapattı/azalttı n17 +2,99 $; stop n2 −2,64 $; ücret 0,22 $). n küçük: kural önerisi YOK.
  Spot FOMO akışı girişleri ~21 sn gecikmeli (zincir izleyici 1 sn); pazar ölçümü için not.

## 17 Kas 19:00 — Gözetmen çöküş uyarıları seyreltildi (kullanıcı: "Evet, seyrelt")
- Önce: 3./10./her 50. çöküşte Telegram (iki gözetmen ayrı ayrı -> 18 saatte 25 mesaj, nedensiz). `Motor başladı` olayı onem 1,
  zaten Telegram'a gitmiyordu. Şimdi `calistir.ArizaUyari`: dönemin ilk uyarısı 3. çöküşte, sonra en çok 2 saatte bir; her
  başlatmada sahipsiz motor kapatılıyorsa "iki gözetmen çakışıyor" yazar; motor 15 dk kesintisiz çalışınca tek "düzeldi".
  tests/test_17kas_gozetmen.py (14). Gözetmen kodu: uygulama/gözetmen bir sonraki açılışında devreye girer.
- 20:02 (kullanıcı: "Evet, başlat"): eski gözetmen durduruldu, uygulama bekçisi yeni kodla gözetmeni başlattı (pid 21320, 8801
  ve `veri/gozetmen_pid.txt` onda). Sahipsiz motor 25 sn'de düzgün kapanmadı -> sert sonlandırıldı, yeni motor 20:02:31.
  Mutabakat temiz (HL 6 pozisyon = defter, yarım işlem yok); döngü yok. Kaldıraç yeniden işlem açıyor (ZEC short).

## 17 Kas 20:20 — Yatay Telegram panosu, kapanan sayıları, Tailscale ile salt okunur uzak panel (kullanıcı)
- Kart (`gorsel/kart.ciz_kart`): YATAY PANO 1280 px (2x 2560): üstte 6 hücreli özet tek sırada (dar hücrede kısa yazım:
  "6/11 kârlı", "2 · 20 $"), altta Spot | Kaldıraç sütunları (dikey kartın `_taraf` çizimi yan yana). Eski dikey kart
  `ciz_kart_dikey` (genel yoksa). Kapanan: Telegram son 5 (KAPALI_N), panel son 10 (`taraf_durum` son_n 10, terminal.js).
- Uzak panel: `sunucu._uzak_host` — Host *.ts.net (Tailscale serve, yalnız kullanıcının cihazları) GET/HEAD açık; her değişiklik
  isteği (POST: çekim, ayar, gerçeğe geçiş, durdur) 403 "uzaktan salt okunur". Panel internete açılmaz. Tailscale kurulu DEĞİL:
  kullanıcı PC + telefona kurup giriş yapınca PC'de `tailscale serve --bg 8800` -> https://<pc-adı>.<tailnet>.ts.net.
- tests/test_17kas_pano.py (11). Testler: 66 dosya, 1356.

## 17 Kas 20:50 — Zincir farkı SOL etkisinden ayrıldı (kullanıcı: "Evet, düzelt" — kira iadesi)
- Teşhis düzeltmesi: defter kapanan işlemin kirasını zaten "geri geldi" sayıyor (muhasebe: kira hariç K/Z); kira iadesini deftere
  eklemek çift sayım olurdu. Asıl kusur: gerçek modda nakit = zincir bakiyesi; zincir ↔ defter farkı (kira zincirde kapatılana dek
  kilitli, gerçek pozisyona ait olmayan eski hesapların kira iadesi, deftere girmeyen gaz) SOL fiyat etkisine karışıyordu.
- `muhasebe.kasa_ayrimi`: `zincir_farki_sol/usd` = zincir nakdi − defter nakdi (sim'de 0); `sol_etkisi_usd` artık bunu içermez.
  Panel spot bilançosunda "Zincir farkı" satırı (|x| ≥ 0,005 $), özet SOL hücresinde ve kartta gösterilir. Canlı (20:47):
  değişim 6,59 = işlem 3,39 + SOL 2,84 + zincir 0,36 (0,005 SOL). tests/test_17kas_pano.py (14). Testler 66 dosya, 1359.

## 17 Kas 21:00 — "Spotta hep aynı tokenler mi, yeterince kişi/işlem izlemiyor muyuz" (kullanıcı): ölçüm, kural DEĞİŞMEDİ
- Gerçek spot 13 açılış: 9 token, 13 FARKLI trader (GTA6 4 kez, 4 ayrı trader). Son 48 sa izlenen ≥3000 $ alım 495, 266 trader,
  yalnız 64 token -> izlenenler aynı popüler tokenlere yığılıyor; darboğaz kişi sayısı değil (izleniyor 1877 + aday/oda/deneme 148).
  Eleme: ilk alım değil 205 · düşük puan 120 · açık var 61 · düşen trend 40 · geç 21 · açıldı 13.
- Kontrol grubu (izlenmeyen büyük alıcılar, olcum_kontrol.py, 14 Kas 18:52+): 6 sa izlenen n110 ort −%7,2 med −%2,1; kontrol-temiz
  n35 ort +%6,4 med +%4,0; teklif kolu izlenen n80 med −%0,9, kontrol n22 med +%9,9. Fark izlenenin ALEYHİNE ama güven aralıkları çok
  geniş ve kontrol n < 100 / token < 30 (karar eşiği). Örnek yavaş: kontrol saatte en çok 8 (`pump_akis.kontrol_saatlik`).
- 22:08 (kullanıcı: "Evet, hızlandır"): `pump_akis.kontrol_saatlik` 8 -> 24 (panel ayar komutu #56; yalnız ölçüm, para etkisi yok).
  Karar eşiği: her grupta ≥100 gölge ve ≥30 token -> `araclar/olcum_kontrol.py` ile ~2–3 gün sonra yeniden bak.

## 17 Kas 22:40 — Kaldıraç fazla parası Arbitrum adresine çekilebilir (kullanıcı: "10.000 üstünü spot / kaldıraç ayrı ayrı istediğim zaman çekmek")
- Doğrulama: işlem boyu iki masada AYRI AYRI min(kasa, boyut.tavan_kasa_usd 10.000) × oran (spot %8, işlem başı en çok 500 $ ve
  likiditenin %1'i; kaldıraç teminat kasa × 0,5 / 10) × kanıt çarpanı (pilot ×0,5). Spot fazla çekimi zaten vardı (SOL -> ana cüzdan).
- YENİ `etre2/kal_cekim.py`: gerçek kaldıraç talebi -> Hyperliquid withdraw3 -> `anahtar.ana_cuzdan_evm` (Arbitrum USDC). Tutar USD
  (cekim.istenen_sol). Kurallar: adres değişince 12 sa bekleme (meta ana_cuzdan_evm_degisti), uçuşta emir varken yok, kaynak HL
  withdrawable, fazla talebinde 2 pozisyonluk teminat tamponu, en az 5 $, kesin ret -> not, BELİRSİZ yanıt -> talep 'belirsiz' ve
  asla yeniden gönderilmez. Kasa hareketini HL defteri (kal_yatirma_tara) yazar; bot talebinin bildirimi tekrarlanmaz.
- Panel Finans: Arbitrum adresi alanı (/api/ana_cuzdan_evm; botun HL adresi reddedilir), çekim formu taraf seçimli. Telegram:
  /cek kaldirac 50 · /cek kaldirac fazla (yönetici). Zincirde HENÜZ DENENMEDİ (imza yolu usdClassTransfer ile aynı; o canlı çalıştı).
- tests/test_17kas_kal_cekim.py (15). Testler 67 dosya, 1374.

## 18 Kas 19:30 — Akşam incelemesi (kullanıcı: "işlemleri, sistemi incele, iyileştirme var mı"): kural DEĞİŞMEDİ
- Sağlık: 18 Kas 00:29 bilgisayar yeniden başladı, tek gözetmen (kilit + gozetmen_pid), motor 19 sa kesintisiz, ERROR 0; HL 7
  pozisyon = defter; spot zincir farkı +0,0078 SOL (kira/gaz). Gerçek: spot 14 kapanış −1,91 $, kaldıraç 25 kapanış −0,12 $.
- Spot 2 "alım başarısız" (AI 06:56, DacityCoin 18:53): Jupiter 6001/6038 kayma sınırı aşıldı -> swap olmadı (koruma). Lab ikizleri
  −%50 / −%34. Kaldıraç ZEC 17:57 iptal: ConnectError (emir gitmedi).
- FOMO "akis" sinyali 17 Kas 20:00–18 Kas 18:00 sıfır: HATA DEĞİL. Akış zincir izleyicisinin yedeği; çift gözetmen döngüsünde zincir
  izleyicisi ayakta kalamadığı için akış taşımıştı, döngü bitince zincir-ws 200–500/sa. 18 Kas 19:13/19:30 aday izleyicisi 3'er dk
  koptu -> akış yine boşluğu doldurdu. FOMO bekçisinin 600 sn yeniden bağlanması (~6/sa) zararsız, yedek akışta 1–2 sn boşluk.
- SÜRELİ STOP (spot 4 gerçek kapanış −%24,9 ort): lab eşli (masa kümesi, kural büyüklüğü, n361 / 129 token): sure_yok − ana −0,07 puan
  GA[−1,22, +1,15] (yarılar −0,56 / +0,41); süreli stop tetiklenen 27 gölgede süresiz 16'sı daha düştü, 11'i toparlandı (+2,1 puan,
  GA −2,9..+8,8); sure_eski −1,36, tp_erken −1,27, tp_genis −0,08. Kanıt yok -> kalır.
- KONTROL GRUBU (olcum_kontrol.py; yeni `--pump`: yalnız pump.fun kökenli mint, kontrolle aynı evren): okunan fiyatla kontrol hâlâ
  çok iyi (30 dk med +%10 / temiz +%14 vs izlenen +%0,7; 6 sa temiz med +%12,6 vs −%8,8) ama GERÇEK TEKLİF kolunda ortalamalar eşit
  (izlenen n41 −%7,5, kontrol n24 −%7,2; medyan −%4,3 / +%7,1). Kontrol n85 (pump) / 94 (tümü) < 100 -> karar yok; okunan fiyattaki
  üstünlüğün büyük kısmı satın alınabilir fiyatta yok (14 Kas kadro bulgusuyla aynı desen). Teklif kolu n≥50 olunca yeniden.

## 19 Kas 18:45 — Akşam incelemesi + yanlış "donmuş motor" kararı düzeltildi (kullanıcı: "işlemleri, sistemi incele, iyileştirme")
- Gerçek: spot 25 kapanış −3,48 $ (SOL etkisiyle kasa +7,34 $); kaldıraç 36 kapanış +1,35 $ (kanıt kapısı KANIT_YOK: beklenti +%0,39
  GA −2,0..+2,6, en iyi işlem payı %81 -> tek koşucuya bağlı). HL 9 pozisyon = defter. Spot iptaller: DacityCoin alım başarısız
  (kayma koruması), Apocrycoin bant tavanı; kaldıraç MEGA / ZEC iptal (bağlantı) — para çıkmadı.
- KÖK NEDEN (gözetmen): 19 Kas 16:04 "motor 142.448 sn'dir kalp atmıyor" ve 17 Kas 00:34 "95.607 sn" = motor başlangıcından beri
  geçen süre -> kalp dosyası o an OKUNAMAMIŞ (kalp_oku tek okuma hatasında None, kalp_yasi bunu "hiç kalp yok" sayıyordu); kasa
  serisi 16:00:32'de yazılmıştı, motor donmamıştı. Sağlam motor öldürüldü; 17 Kas'taki iki gözetmen döngüsünü bu başlatmıştı.
  19 Kas'ta ikinci gözetmen yine açıldı, kilit_denetle eskisini 30 sn içinde çekti (döngü yok). DÜZELTME `calistir.py`: kalp_oku
  4 deneme (0,25 sn ara); donma kararı art arda 3 eski-kalp gözlemi (≥10 sn ara) ister, her gözlem günlüğe yazılır.
  tests/test_17kas_gozetmen.py (18). Gözetmen kodu bir sonraki gözetmen açılışında devreye girer.
- RAM: sistemde 0,65 GB boş (Firefox ~2,5 GB, motor özel bellek 1,2 GB); 16:00 civarı kal_mutabakat 130 sn, hl_dolum 52 sn.
- ÖLÇÜM (kural DEĞİŞMEDİ): aynı tokene 24 sa içinde tekrar giriş (masa kümesi, n559/171 token): teklif kolu ilk +%1,5 (n134) vs
  2.+ +%0,2 (n192), GA'lar örtüşük, medyan eşit -> kanıt yok.
- KONTROL GRUBU (--pump, kontrol n99 / 66 token): okunan fiyatla kontrol üstün (30 dk temiz med +%15,5 vs +%0,9) AMA GERÇEK TEKLİF
  kolunda izlenen n123 ort +%0,3 / med −%1,3, kontrol n30 ort −%13,0 / med −%13,3. Rastgele büyük alıcının avantajı satın
  alınabilir fiyatta YOK (pump.fun eğrisinde ilk alıcıların yarattığı sıçrama); liste yöntemi değişmez.
- 18:50 (kullanıcı: "Evet, başlat"): gözetmen yeni kodla yeniden açıldı (pid 49496; 8801 + gozetmen_pid onda), eski motor 7 sn'de
  DÜZGÜN kapandı, yeni motor 18:50:40. Mutabakat temiz (HL 9 = defter, yarım işlem yok). Aday izleyicisi aboneliklerini RPC istek
  sınırı yüzünden kademeli kuruyor (18:55'te 112/340; arada denetim telafi eder).

## 19 Kas 21:00 — Dış inceleme raporu koddan doğrulandı (kullanıcı getirdi); henüz düzeltme YAPILMADI
- DOĞRU (kod): rpc.py:146 tries=1 -> her sendTransaction public api.mainnet-beta'ya (spot alım/satım Sender'dan da gittiği için
  gerçekleşti; SOL çekimi / kira iadesi (_basit) yalnız public); kal_cekim gönderim ÖNCESİ kayıt yok (süreç kesilirse elle tutar
  talebi yeniden gidebilir) + 'fazla' ilk parçada tamam; mutabakat: durum ucu None + işlem bulunursa sonsuz belirsiz; _basit
  öncelik ücreti yok / ucusta'ya girmiyor; spot stop ana para alınmış kalan için de x≤0,6'da satıyor (ayar açıklaması "toplam" der);
  /api/yedek/goster yerel süreç + sabit ONAY ile anahtar verir; /api/ayar telegram.* / nabiz_url / bahşiş sınırı yok; ilk EVM adresi
  12 sa beklemesiz; Telegram bülteni 60 olay işaretleyip 10 çiziyor (11.+ kaybolur) + foto hatasında çift mesaj; Finans sayfası
  10 sn'de bir yeniden çizilir (girdi silinir), /api/cuzdan önbelleksiz; terminal.js seri delta göndermiyor; grafik −%30 sabit;
  olay sorgusu 23 bin tg=0 satırı tarar; kasa_hareket imza UNIQUE yok; secim_maks_funding saatte %0,05 (gevşek).
- ABARTILI / YANLIŞ: HL fiyat yuvarlama (5 anlamlı basamak HL kuralı; %1 kaymada önemsiz, BTC hariç listede); azaltmada fazla
  boy (reduceOnly borsada sınırlar); min_notional risk çarpanını eziyor (şu boyda değil: teminat ~6 $ × 2x > 11 $); uzun.py "ölü"
  değil (keşif kaynağı).
- ÇIKIŞ İDDİASI ÖLÇÜLDÜ (lab eşli, masa kümesi n190 / 82 token): ana2x − ana −1,03 puan (GA −4,30..+2,89), zirve50 −0,63
  (GA −1,63..+0,19), erken35 +0,78 (GA −0,47..+2,42, yarılar +1,67 / −0,11), tp_zirve −1,78 -> "kazananı erken kesiyor" kanıtı YOK.

## 19 Kas 20:35 — Dış inceleme P0 düzeltmeleri (kullanıcı: "Evet, başla")
- `zincir/rpc.py`: tries=1 çağrısı artık birincil sağlayıcıya (önce her sendTransaction public api.mainnet-beta'ya gidiyordu).
- `zincir/yurutucu.py`: mutabakat, durum ucu None iken zincirde bulunan işlemi meta'dan sonuçlandırır (hata -> başarısız, basit ->
  tamam, takas -> kendi_dolum); meta yoksa eski temkinli yol. `_basit` (SOL çekimi, kira iadesi) öncelik ücreti 20.000 µlamport/CU
  + uçuşta kaydı (`_basit_gonder`).
- `kal_cekim.py`: gönderimden ÖNCE talep 'gonderiliyor' (bekleyenlere girmez; kesintide yeniden gönderilmez), kesin rette eski
  duruma döner; 'fazla' talebi yalnız o anki fazla karşılandıysa tamam, yoksa kısmi.
- `sunucu.py`: anahtar gösterimi Telegram açıkken 6 haneli, 5 dk, tek kullanımlık Telegram koduyla (3 yanlışta kod iptal; panelde
  sorulur); /api/ayar telegram.* ve genel.nabiz_url'yi reddeder, AYAR_SINIR (bahşiş ≤ 100.000 lamport, kasa_pct ≤ 20, stop 5–90,
  kaldıraç 1–5 …); ilk çekim adresi (spot / EVM) gerçek modda tanımlanınca da 12 sa bekleme; /api/cuzdan 30 sn önbellek.
- Telegram: bülten başına en çok 10 olay (önce 60 alınıp 10'u çiziliyor, kalanı kayboluyordu); bülten foto hatasında çift mesaj yok
  (`api.foto(yedek_metin=False)`).
- Panel: Finans sayfası girdi odaktayken yenilenmez; işlem grafiğinde stop / ana para seviyesi canlı kuraldan (`spotOlcek`, önce
  0,7 / 1,5 sabit); /api/durum seri deltası (canlıda 97 KB -> 30 KB, seri korunuyor). DB: `ix_olay_tg_tur` (tg, tur, id).
- Belge: CLAUDE.md ve DEVIR_NOTLARI başı "ikisi de simülasyon" yerine gerçek para.
- YAPILMADI (kural / karar): spot stopun ana para sonrası davranışı (ölçüm kolu gerekir), funding eşiği, bant / likidite ölçümleri,
  HL borsada stop ve işlem-yetkili HL cüzdanı (kullanıcı kararı), büyük yeniden yapılanmalar.
- tests/test_19kas_p0.py (22). Testler 68 dosya, 1400. Motor 20:31:53 yeni kodla; ERROR yok.

## 19 Kas 21:30 — Dış incelemenin strateji önerileri ölçüldü (kullanıcı: "Evet, ölç"): kural DEĞİŞMEDİ
- ANA PARA SONRASI STOP: masa kümesi n605 gölge; ana para alınan 149, bunların yalnız 3'ü stopla kapandı -> önemsiz. Ayar açıklaması
  koda uyduruldu ("fiyat girişin %X altına inerse, ana para alınmış olsa da").
- FİYAT BANDI (bant dışı yalnız ÜST taraf; alt n0): teklif kolu bant dışı üst n19 / 11 token ort +%13,6 med +%15,6 GA −7,4..+29,2;
  okunan fiyat n46 / 31 token ort +%11,2 med −%0,7 GA −5,9..+28,1; bant içi teklif −%0,0. Yön umut verici, örnek küçük -> lab bant
  dışı gölgeleri zaten tutuyor; TEKLİF KOLU n ≥ 50 olunca yeniden (bant_ust %3 -> %10 adayı).
- LİKİDİTE (teklif kolu): 30–100k +%3,4 (GA −12,5..+22), 100–250k −%4,5, 250k–1M +%3,7 (GA +0,4..+6,4, yarılar +6,7 / +0,8,
  20 token), 1M+ −%0,9 (GA −2,0..−0,3, 15 token); okunan fiyatta 250k–1M GA sıfırı kapsıyor. 8 hücreli taramada bir artı bir eksi
  rastlantıyla beklenir -> kanıt yok, izle.
- FUNDING: ilk bakışta "funding alan" +%0,26 / "ödeyen" −%0,54 (n17.384) ama aynı YÖN içinde fark yok (long: alan −%0,35 / öden
  −%0,58; short: öden +%0,27 / alan +%0,47) -> fark yönden (bu dönem short'lar kazandı), funding'den değil. secim_maks_funding
  0,0005 -> 0,0001 yalnız ~380 gölgeyi (ort ~0) eler: kazanç yok, değişmedi.

## 19 Kas 22:15 — Yeniden düşünme (kullanıcı: "emin misin, yapay zeka önceki düşüncelere bağlı kalır, tekrar düşün")
- YÜRÜTME KAYIP KAYNAĞI DEĞİL (gerçek dolumlar): spot giriş trader fiyatının med −%0,13'ü (n30); satış teklif ÷ dolum tutar
  ağırlıklı −%0,46 + ücret/bahşiş %0,11 (n75; en kötü −%35 tek parça mihao aynası, küçük tutar). Dış incelemenin "alfa biz almadan
  sönüyor / MEV" iddiası bizim gerçek dolumlarımızda görülmüyor.
- MOMENTUM İPUCU büyük örnekte zayıfladı (masa süzgeçsiz, teklif kolu n686): ±%1 n640 −%1,9 (GA −3,8..−0,4); +%3–10 n19 +%4,7
  (GA −10..+18); +%10+ n10. Okunan fiyatta bant dışı medyanları eksi. Bant genişletme kanıtı yok.
- Masa süzgeçleri (puan ≥45 / 12 sa trend) değer katıyor: teklif kolunda süzgeçsiz −%1,9 vs masa kümesi bant içi ≈ %0.
- SONUÇ (dürüst): spot kopyanın satın alınabilir fiyatta beklentisi ≈ 0 (masa kümesi teklif kolu n310 ort −%0,0, GA −3..+3,5),
  kaldıraç lab ≈ 0; denenen hiçbir süzgeç bunu güvenilir artıya çevirmedi. "Kural değiştirme" doğru, ama mevcut kuralların da
  kârlı olduğu kanıtlanmış değil -> asıl konu bir KARAR: pilot boyda araştırma olarak sürdürmek / spot gerçeği durdurup lab'da
  sürdürmek / ayrı bir hipotez (süzgeç değil) geliştirmek. Kullanıcıya soruldu.

## 19 Kas 22:45 — "Spotta hep aynı tokenler" (kullanıcı) + kalabalık ölçümü: kural DEĞİŞMEDİ, ön kayıt
- Gerçek spot 30 açılış / 16 token / 25 trader; DCTY ×5, GTA6 ×4, mihao ×3, DacityCoin ×3 (üçü de zarar). Sinyal evreni: son 4 günde
  ≥3000 $ alım 1.471, 100 token, en çok 8 token %73; DCTY tek başına 545 alım / 162 FARKLI izlenen trader (ilk 3 trader payı %13)
  -> tek cüzdan değil, topluluğun o günkü popüler tokene toplu koşusu. Yığılma sinyal evreninden geliyor, hata değil.
- KALABALIK (gölge açılışından önceki 24 sa'te o tokende ≥1000 $ alan farklı izlenen trader; masa kümesi): teklif kolu 0–2 −%0,7,
  3–9 +%2,0, 10–29 +%3,8, 30–79 −%9,9 (n34 / 12 token, GA −19,1..−2,5, yarılar −9,3 / −10,4), 80+ +%2,8 (4 token); okunan fiyat
  30–79 −%5,5 (GA −12,7..+1,1). Tekdüze değil (80+ eksi değil), 5 kova × 2 kolda sonradan seçilmiş kova -> kanıt sayılmaz.
- ÖN KAYIT (19 Kas 22:45): yalnız bundan SONRA açılan gölgelerle, masa kümesi teklif kolunda "kalabalık 30–79" ortalaması < −%5 ve
  GA üst sınırı < 0 ve ≥ 30 gölge / ≥ 8 token olursa "kalabalık 30+ ise girme" önerilir; aksi halde fikir kapanır.

## 19 Kas 23:10 — "Daha çok kişi izleyelim" + "kaldıraçta 10 işlem sınırı çok şey kaçırıyor" (kullanıcı): ölçüm
- KALDIRAÇ SINIRLARI (gerçek dönem): 47 açılış; 29 secim_siniri (10 dolu) + 34 net_siniri (|long−short| ≤ 4) atlandı; zamanın %16'sında
  10 pozisyon doluydu. Lab ikizi (6 Kas+, sonuc/kaldıraç): açılan n200 +%0,39 (GA −0,14..+0,85), secim_siniri n201 +%0,21 (GA −0,26..
  +0,65), net_siniri n69 +%1,01 (GA −0,16..+2,09), acik_var n306 −%0,14. -> Kaçanlar açılanlar kadar iyi; sınır artırma işlem sayısını
  artırır, işlem başı beklentiyi değiştirmez (beklenti hâlâ kanıtsız, ≈ +%0,2–0,4).
- Boy notu: pozisyon başı teminat = kasa × secim_marj_oran / secim_maks_poz × risk çarpanı -> yalnız secim_maks_poz artarsa pozisyonlar
  küçülür (en küçük emir 11 $'a takılır); boyu korumak için marj_oran da birlikte artmalı (15 yuva: 0,75).
- DAHA ÇOK KİŞİ (spot): 1.738 izleniyor + 144 aday/oda/deneme; günde ~350 keşif ekleniyor, haftada ~5.000 çıkarılıyor. Son 48 sa ≥3000 $
  alım: akış 483 (242 trader) + zincir 489 (171) — sinyal sayısı değil yığılma ve süzgeç sınırlıyor. İzlenmeyen rastgele büyük alıcılar
  teklif kolunda −%13,0 (n30) vs izlenen +%0,3 -> "rastgele genişletme" zarar; genişletme ancak keşfin seçtiği cüzdanlarla anlamlı.
- 21:14 (kullanıcı: "Evet, 15 yap"): kaldirac.secim_maks_poz 10 -> 15, secim_marj_oran 0,5 -> 0,75 (panel ayar komutu #57; sıcak
  yüklendi). Pozisyon başı teminat aynı (6,18 $ = 247 $ × 0,75 / 15 × pilot 0,5); 15 dolu en kötü toplam teminat 92,7 $ (kasanın
  %37,5'i); maks_marj_oran 0,6 tavanı (148 $) kanıt çarpanı büyüyünce sınırlar. net_siniri 4 değişmedi. İzle: yuva doluluğu,
  secim_siniri sayısı, toplam teminat.

## 19 Kas 23:40 — "Spot için neler yapabiliriz" (kullanıcı): kopyalanabilir trader puanı ileriye dönük test -> SÜREKLİLİK YOK
- Test: teklif kolu 19.529 gölge; 5 katlama (T = 8/10/12/14/16 Kas), puan = [T−14g, T) teklif kolu ortalaması (büzülmüş, n ≥ 5),
  sonuç = [T, T+4g). Tümü n3.638 ort −%3,77 (GA −6,45..−1,12); geçmişte EN İYİ %20 sonra −%2,62 (n790), EN KÖTÜ %20 −%3,65 (n319);
  katlamalarda sıra tutarsız. Kural büyüklüğünde n204, aynı sonuç. -> Kopyalanabilir sonuç trader'a bağlı kalıcı bir beceri değil;
  trader seçimiyle (puan / kadro / kopyalanabilir puan) spot kopya beklentisi artıya çevrilemiyor.
- Spot için denenip elenenler (15–19 Kas): stop seviyesi, süreli stop, ana para 2x, zirve %50, tekrar giriş, likidite bantları,
  bant genişletme (zayıf), rastgele büyük alıcı (kontrol), kopyalanabilir puan. Açık ön kayıtlar: kalabalık 30–79 (19 Kas 22:45),
  bant dışı üst (teklif n ≥ 50).

## 20 Kas 00:00 — Sürekli deney düzeni (kullanıcı: "hiçbir şeyi durdurmak istemiyorum, sistem devam etsin, sürekli geliştirmek,
denemek, optimize etmek istiyorum")
- Spotu duraklatma önerisi geri çekildi; iki masa gerçek parada sürüyor.
- YENİ `araclar/deney.py`: ön kayıtlı hipotez listesi (DENEYLER). Her biri: kayıt anı, kol (teklif / okunan), test ve karşı grup,
  en az örnek / token, önceden yazılmış ölçüt ve öneri. Yalnız kayıttan SONRAKİ gölgelerle değerlendirilir; BEKLE / GEÇTİ / KALDI.
  GEÇTİ = öneri kullanıcıya kanıtıyla sunulur (kural kendiliğinden değişmez). Akşam kontrolü bölüm 9 her akşam raporlar; GEÇTİ'de
  sarı bayrak. Kayıtlı: kalabalik_30_79, bant_ust_3_10, lik_1m_ustu, lik_250k_1m, kal_net_siniri.
- Yeni fikir eklemek = DENEYLER'e bir satır (ölçütü veriye bakmadan önce yaz).

## 19 Kas 22:12 — Spot kalabalık süzgeci YÜRÜRLÜKTE (kullanıcı: "çok kasmamak lazım", "puanı yukarı çeksek / iyi puanlıda sınırı düşürsek")
- Yöntem (kullanıcı geri bildirimiyle): mevcut veride zaman sırasına göre iki yarı (keşif / doğrulama), karar ORTALAMAYA göre; teklif kolu
  öncelikli, okunan kol destek. Masa kümesi (trend > 0, lik ≥ 30k), mevcut kural = ≥3000 $ + puan ≥45 / puansız.
- SONUÇLAR (mevcut kurala göre ortalama farkı, ilk / son yarı): kalabalık 30+ dışla: teklif +0,88 / +1,60 (GA −0,32..+3,34), okunan
  +0,63 / +1,75 (GA +0,35..+2,69) -> UYGULANDI. Kalabalık 30–79 dışla teklif GA +0,34..+2,79. Puan ≥50/55/60: teklifte etki yok (−0,4..+0,1)
  -> değişmedi. Puan ≥55/60'ta 1500/1000–3000 $ alımları ekle: −2..−3,7 puan, okunan GA tamamen eksi -> REDDEDİLDİ. Son 6 gölge ≤ −%50
  dışla: tutarsız (−0,15 / +1,12) -> değişmedi. Likidite 1 M $+ dışla: teklif +1,25 / +0,48 (GA −0,96..+2,08), okunan +2,23 / +0,64
  (GA +0,28..+2,52) -> ikinci aday, kullanıcıya soruldu.
- KOD: `spot.kalabalik_24sa` 30 (ayar.py varsayılan + açıklama): son 24 sa'te tokende ≥1000 $ alan farklı izlenen trader (pump akışı
  hariç) ≥ 30 ise `kalabalik_24sa` atlaması (spot/masa.py, eski 10 dk kalabalık süzgecinin ardından). Lab gölgeleri süzgeçsiz ölçülür;
  deney.py kalabalik_30_79 kaydı uygulama sonrası doğrulama olarak sürer. Panel kural etiketi "kalabalık <30/24 sa".
  tests/test_19kas_kalabalik.py (7). Testler 69 dosya, 1407. Motor 22:12 yeni kodla.
- Örnekler: cryptocoinking / ZAHO786 (lab testi −%87 / −%129, puan 55 / 46,3 girişte): havuz modu puan ≥45'i kopyalar; lab testi yalnız
  oda koltuğu içindir. "Son 6 gölge kötü" süzgeci iki yarıda tutarsız çıktı.
- 22:22 (kullanıcı: "Evet, dışla"): spot.kopya_maks_lik 1.000.000 (ayar.py varsayılan + açıklama): token likiditesi 1 M $ üstündeyse
  `yuksek_likidite` atlaması (spot/masa.py, kopya likidite kapısının ardından). Panel etiketi "likidite 30 bin–1 M $". tests/test_19kas_kalabalik.py
  (10). Testler 69 dosya, 1410. Motor 22:22:32 yeni kodla.
- Panel (kullanıcı): üst çubuk düğmesi canlı moda göre ("● Gerçek para" / tek masa gerçek / "Gerçeğe geç"), sihirbaz gerçek modda
  "Mod yönetimi" başlığı + taraf başına "✓ Gerçek parada" rozeti (Gerçeğe geç düğmesi yok); işlem çekmecesi grafiği kaldıraçta da çizgi.
- 23:10 (kullanıcı: "Evet, başla") İKİNCİ DIŞ İNCELEME raporu (Gemini, EtreV2_Kapsamli_Inceleme_Raporu.md) kodda/DB'de doğrulandı. Düzeltilenler:
  * sunucu._yedek_kodu: `h.aktif()` property'yi çağırıyordu -> TypeError/HTTP 500 (anahtar yedeği alınamıyordu; 19 Kas yamamın hatası).
    Artık Telegram token + sohbet tanımlıysa kod HER ZAMAN istenir (telegram.aktif /api/telegram ile kapatılıp 2FA atlanamaz).
  * _uzak_host fail-closed: X-Forwarded-*/Forwarded/Tailscale-User-* başlığı varsa istek uzak (salt okunur) sayılır.
  * yurutucu._basit: set_compute_unit_limit eklendi (aktarım 2000 CU, kira iadesi 2000 + 15000/ix). aktar(tamami) ücreti imza + öncelik
    ücreti düşer — önceden CU sınırı yokken öncelik ücreti 200k CU üstünden kesiliyor, tamamını çekme her seferinde yetersiz bakiye veriyordu.
  * Rpc.tx(hata=True): son deneme RPC hatasıysa fırlatır; mutabakat süresi dolmadan önceki son aramada bunu kullanır ('okunamadı' artık
    'zincirde yok' sayılıp çekim yeniden gönderilemez).
  * Telegram: taraf_coz (büyük/küçük harf, ı/ç duyarsız; bilinmeyen taraf reddedilir) — `/cek Kaldirac 50` spot 50 SOL çekimine, `/dur Kaldirac`
    spot durdurmaya dönüyordu. /ayar sınırları panelle tek merkezde (ayar.ayar_denetle + AYAR_SINIR, NaN/Inf reddi; maks_kaldirac,
    secim_maks_poz, gercek_alim_kayma_bps eklendi); yardım örneği "spot.stop_pct 35".
  * Panel: risk düzeyi 'kanit' yeşil görünür; açık spot tablosu stop uzaklığı spot.stop_pct'den (0,7 sabiti değil); kaldıraç kural metni,
    bülten ve işlem detayı "stop yok" yerine fiyat stopu. durum gün sonu: 4–5 kapanışta en iyi/en kötü tekrarı giderildi.
  * YENİ KURAL spot.kopya_min_yas_sa 168: havuzu 7 günden genç tokende `genc_havuz` atlaması (yaş bilinmiyorsa geçer). Masa kümesi + 1 M$
    altı, gerçek teklif kolu, yaş bilinen 93 gölge (10–19 Kas): <168 sa −%22,8 (n20, 15 token, token kümeli GA [−33,−9]; H1 −26,3 n15 /
    H2 −12,3 n5), geri kalan +%2,4. d5 ≥ +%15 dilimi (−%17,1 n17) yaş dilimiyle büyük ölçüde örtüşüyor (10 ortak) -> ayrı kural yok.
  Raporda reddedilen/ertelenenler: 'elendi' trader dışlama (kopya kolunda elendi +%5,06 n11; gerçek 5 işlem gürültü); maks_marj_oran
  secim muafiyeti (varsayılan 0, boy secim_marj_oran ile bilinçli); SON_MARJ 150 (çift çekim güvenliği için temkinli kalır); HL
  spotClearinghouseState (çoğu retli trader'ın spot cüzdanında büyük USDC var, ama birleşik hesapta perp≈spot görünen örnek çift sayım
  riski -> önce ikisi kaydedilip ölçülmeli); fonlama carry / kaskad / ALO büyük Ar-Ge.
  tests/test_19kas_rapor2.py (41); eski sahte tx imzaları hata= ile güncellendi. Testler 70 dosya, 1451.
- Kullanıcı sorusu (kaldıraç 0x…, puan 36, lab 6/6 −%31): seçimli kopya puana/lab'a bakmaz, trader'ın kendi 14 g kapanan turlarına
  bakar — bu trader n53, ort +%1,73 (±%10 kırpık), kazanma %62, medyan tutma 30 sa. Lab kolu farklı kural (3–5x, teminat stopu) ile ölçer.
  Ölçüm: seçimli kapanan 83 işlemde önceki 6 lab gölgesi < −%2 (fiyat) olan trader'lar +%1,48 (n13; H1 +1,65 / H2 +1,34), diğerleri −%0,30
  (n70) -> lab geçmişiyle eleme ZARAR verirdi; kural yok.

## 20 Kas — lab sadeleştirme (kullanıcı: "lab puanı ve kuralları yeni sisteme göre olsun", "Evet, başla")
- Neden: kaldıraç trader kartı "Lab testi 6/6 −%31" gösterirken seçimli kopya o trader'ı açıyordu. Kaldıraç kararı puana / oda testine
  hiç bakmaz (trader'ın kendi 14 g kapanan turları); lab ise eski kuralla (trader kaldıracı ≤5x, teminat stopu, süreli stop, 168 sa)
  ölçüyordu. Ölçüm: seçimli kapanan 83 işlemde önceki 6 lab gölgesi kötü olanlar +%1,48 (n13), diğerleri −%0,30 -> lab'la eleme zararlı.
- KOD kurallar.py: kaldıraç 'canli' kolu = canlı masanın ikizi (kaldirac_trend + ayna: trader kapatınca/azaltınca, secim_stop fiyat
  stopu her adımda gölgenin kaldıracından, en çok secim_maks_saat). kaldirac/lab.py _kollar/_kural. Kartta sonuç / gölge kaldıracı ×
  secim_kaldirac (masanın 2x'i, teminata göre).
- Aktif kollar (yalnız YENİ gölgede; eski sonuçlar silinmedi, açık eski gölgeler kendi kollarıyla biter): spot ana, kopya, stop30, dip3,
  dipq (dip3 dipq'nun tetiği); kaldıraç ana, ayna_saf, stop30, sure_yok (kontrol_kal_oruntu kullanır), canli. Durdurulan spot kolları:
  zirve30/50, tp_erken, tp_genis, stop20/25/40 (stop40 = ana), ana2x, sure_yok, tp_zirve, sure_eski, erken35 (kararlar verilmişti; her
  biri 3 günde ~12 bin satır). Kaldıraç: stop50, zirve_yok. Uzlaşı lab'ı (104 kol, ~27 satır/kol/3 gün) ayrı strateji testi olduğu için
  sürüyor (17/104 kol iki yarıda artı, BTC'den arındırılmamış).
- Trader kartı (odalar.karar_ozeti + kal_secim.ozet, odalar.js): kaldıraçta seçili mi, 14 g işlem sayısı / ortalama / kazanma / tutma
  (eşikleriyle), trader'ın kendi son kapanan işlemleri ve 'canli' gölgesi; puan / 10 parametre / Lab testi gösterilmez. Spot'ta puan +
  "kopya şartı" (puan ≥ kopya_min_puan) + gerçek teklifli 'kopya' gölgesi (eski okunan-fiyat Lab testi yerine).
- tests/test_19kas_lab_sade.py (16), test_akis kol beklentisi güncellendi. Testler 71 dosya, 1467.
- 00:20 (kullanıcı: "toplam kasa grafiği, gerçeğe geçtiğimizden beri"): durum._seri_toplam — iki masanın $ toplamı (kasa_seri deger_usd,
  her masa kendi geçerli modundan, iki masanın aynı damgalı kayıtları; spot $ = SOL fiyat etkisi dahil), genel.seri. Panel: özet bandının
  altında "Toplam kasa" eğrisi (yatırılanın üstü yeşil / altı kırmızı, uç canlı toplam, en düşük / en yüksek). /api/durum?seri= 3. değerle
  toplam seri de değişmediyse gönderilmez; damgalar artık sayı olarak karşılaştırılır (2. inceleme: "…123.0" ≠ "…123" her seferinde ~70 KB
  gönderiyordu). Telegram yatay panosu: özet hücrelerinin altında tam genişlik toplam kasa eğrisi (kart._toplam_egri, +178 px).
  Canlı seri: 15 Kas 20:56 472,58 $ -> 20 Kas 00:10 474,80 $ (en düşük 463,49 · en yüksek 485,69; yatırılan 472,90).
- kaldirac/secim.py: seçim listesi her turda meta 'kal_secim_son'a yazılır, 2 saatten tazeyse açılışta yüklenir — önceden her yeniden
  başlatmadan sonra ilk tur (~5 dk, ilk=310) gelene dek liste boştu ve seçimli açılışlar sessizce kaçıyordu.
- tests/test_20kas_toplam.py (8). Testler 72 dosya, 1475.
- 00:27 genel kontrol (aksam_kontrol): mutabakat temiz (spot +0,0142 SOL kira/gaz, HL +0,02 $, 9 pozisyon borsa = defter), kasa serisi boşluksuz,
  Telegram son gönderim 8 dk, ERROR 0, kota %8,5, RAM 2,9 GB boş. CATMARIO gerçek alımı zincirde 6001 (kayma sınırı) ile düştü — para kaybı yok.
  Bekçi "bozuk": kural kolu (10 g, gerçek teklif) −%0,9 n58 — 19 Kas 04:45 kararı, yeni üç süzgeçten (kalabalık 24 sa, 1 M$, genç havuz)
  önce; sistem arızası değil, kârlılık uyarısı. Panel toplam kasa lejantı tüm seriden en düşük / en yüksek (seyreltilmiş değil).
- 18:10 akşam kontrolü (pencere 17,5 sa): mutabakat temiz (spot +0,0142 SOL kira/gaz; HL 9 pozisyon borsa = defter, ayrıca elle doğrulandı —
  araç bölümü bağlantı kopmasıyla okunamamıştı). Motor 17,7 sa kesintisiz, kasa serisi boşluksuz, Telegram son gönderim 10 dk.
  11:22 kısa internet kesintisi (RPC ConnectError, HL/FOMO kopmaları, hesap_mutabakat 1 ERROR) kendiliğinden düzeldi. Telegram foto
  ReadTimeout 18× (çoğu 01:00).
  Gerçek dönem: spot 34 kapanan, 13 kazanan, −0,1013 SOL (−7,61 $); kaldıraç 48 kapanan, 29 kazanan, +0,65 $ (pencerede 9 kapanan −0,80 $:
  ZEC −12,1 %, ARB −18,2 % teminat; PUMP / XPL 48 sa dolumu +10,1 / +8,5 %). Spot 5 kayıp üst üste -> devre kesici SOGUMA (tavsiye; motora bağlı değil).
  Spot az işlem: son 24 sa ≥3000 $ alımların 6'sı açıldı; elenenlerin gerçek teklif gölgeleri daha kötü (düşük puan −18,7 % n19,
  düşen trend −9,8 % n13, genç havuz −42,2 % n3); girilenler −10,3 % n5 (memecoin piyasası genel düşüşte).
  Kaldıraç 'canli' kolu (canlı masa ikizi, 2x): şimdiki seçili trader'lar +2,29 % (n45; H1 +5,49 / H2 −0,05), seçili olmayanlar −0,68 % (n389).
- KOD bekci.py (kullanıcı: "Evet güncelle"): suzgec_fn yürürlükteki 19 Kas süzgeçlerini de uygular (kopya_maks_lik, kopya_min_yas_sa;
  24 sa kalabalık kural_karnesi'nde sinyal sayımıyla). Süzgeç açıkken karar YALNIZ geçenlerle (önceden geçen n<15 ise süzgeçsiz kümeye
  dönüyordu); karne metninde yeni süzgeçler. Canlı (10 g): geçen gerçek teklif +1,7 % n28 (H1 +9,1 / H2 −4,7, medyan −10,9, kazanma %18),
  elenen −4,8 % n213 -> durum hâlâ BOZUK (son yarı −%3 altı) — dürüst ölçüm. tests/test_20kas_bekci.py (7). Testler 73 dosya, 1482.

## 21 Kas — dış göz: Antigravity CLI (agy) + Gemini 4 Neon akşam incelemesi (kullanıcı)
- agy 0.x kurulu (%LOCALAPPDATA%/agy/bin/agy.exe), oturum açık, gemini-4-neon-* modelleri var. Başsız `--print` + `--sandbox`: çalışma alanı
  dışındaki dosyayı okuma isteği OTOMATİK REDDEDİLDİ (yem dosyayla denendi); --mode plan yanıt yerine plan yazıyor (kullanılmıyor).
- KOD araclar/dis_goz.py: paket (aksam.txt, bekci.txt = spot kural + kaldıraç seçim karnesi, DURUM_son.md, DEVIR_NOTLARI, CLAUDE.md,
  claude_yorum.md, GOREV.md) -> agy cwd=paket, --add-dir etre2/araclar/tests -> gemini_yorum.md. İlk çalışma 256 sn.
- Gemini'nin ilk incelemesi (00:11) — doğrulama:
  * DOĞRU, düzeltildi: risk._dusus spot'u $ ile ölçüyordu -> SOL düşüşü spot boyunu ×0,25'e indirmişti; artık hesap birimiyle (SOL).
    Spot SOL düşüşü −%3,5 < %10 -> boy pilot ×0,5'e döner. deney.py bant_ust_3_10 ölçülemez (kopya kolu %3 üstünde açılmıyor) -> PASİF;
    kal_net_siniri 'ana' yerine 'canli' kolu. kaldirac/masa.py kapatma hatası %r. dis_goz paketine kaldıraç seçim karnesi.
  * DOĞRU, benim hatam: 20 Kas "süzgeçler ~6,5 puan fark" tek işleme dayanıyordu (10 Kas +%253; pencereden çıkınca geçen −%7,3 n28,
    o işlem hariç 18:10'da da −%7,5). Yürürlükteki spot süzgeç kümesi gerçek teklifle şu an EKSİ.
  * DOĞRU: kaldıraç kârı short'tan (long n24 −2,35 $, short n29 +4,26 $); BTC'den arındırılmış −%0,1 ± 0,51 -> piyasasız kanıt yok.
  * ZARARSIZ / ABARTILI: `#` tahmin piyasası — 14 g seçim sorgusuna giren `#` dolumu 0, seçim değişmiyor (yine de NOT LIKE '#%' eklendi).
    RAM 654 MB anlıktı; şimdi 1,8 GB boş, çoğu Firefox/Claude; motor çalışma 482 MB, özel 1428 MB (izlenecek).
- Kendi bulduğum: bekçi karnesindeki "kalabalık < 30/24 sa" (20 Kas benim eklediğim) ham '<' Telegram HTML'ini bozuyordu; sorun
  metinleri (_h) kaçışlanıyor. Bekçi risk.aktif kapalıyken kaldirac.secim_ana'yı kapatabiliyordu -> artık hiçbir zaman kapatmaz, yalnız
  uyarır (kullanıcı: "hiçbir şeyi durdurmak istemiyorum"; canlıda risk.aktif açık olduğundan fiilen kapatmıyordu).
- tests/test_21kas_dis_goz.py (10). DEVIR_NOTLARI §5'e dış göz adımı.

## 21 Kas — Gemini 4 Neon derin inceleme (100 soru, kullanıcı)
- KOD araclar/derin_inceleme.py: ANAHTARSIZ dışa aktarım (gerçek işlemler, kural büyüklüğü spot gerçek teklif gölgeleri 21 g, kaldıraç canli
  gölgeleri, karar özeti, lab kolları, trader listesi, kasa saatlik, ayarlar anahtar/telegram/adres alanları çıkarılmış; anahtar biçimli dize
  taraması) + kesitler.md (≈30 önceden hesaplanmış kesit: ort, en iyi hariç, iki yarı, token). Soru listesi veri/dis_goz/SORULAR_100.md,
  4 tur × 25 (583 / 509 / 629 / 525 sn). Birleşik cevap: veri/dis_goz/derin_20261121_0045/GEMINI_100_CEVAP.md.
- Doğrulandı ve düzeltildi (ölçüm; kâr/zarar kuralı değişmedi):
  * canli kolu (20 Kas benim): gölge trader kaldıracıyla (≤5x) tutulduğu için likidasyon kırpması stopu fiyatta ~%7'ye çekiyor ve gölge
    likidasyonu sayılıyordu -> canli'de kırpma yok, likidasyon yok (2x masa ~%45 uzakta). canli 'stop' çıkışları −%8,65 n50 bundan etkilenmişti.
  * kaldıraç gölgesi gecikme_sn masa gibi gec_ust dahil (önceden hep ~0).
  * lab_spot.kopya_durum'a 'elendi' eklendi: masa havuz modunda elenmişleri kopyalıyor ama gerçek teklifle hiç ölçülmüyordu.
  * aksam_kontrol: gerçek işlem ikizi = spot 'kopya' / kaldıraç 'canli' (2x'e çevrilmiş) ORTALAMASI (önce eski 'ana' kolu medyanı).
  * deney.py: pump_kaynak ve d5_sicrama (süzgeçten geçen kümede; kayıt 21 Kas 01:25).
- Doğrulandı, kural sayılmadı: kesit tablosunda pump kaynağı −%15,7 (n22) ve d5 ≥ +%15 −%18 (n29) güçlü görünüyordu, ama yürürlükteki
  süzgeçlerden GEÇEN kümede pump n5 −%18,5, d5 n8 +%0,9 -> kural için yetmez, deneyde ölçülür. Süzgeçten geçen 21 g kesit kümesi
  (ilk_alim_degil / acik_var dahil, bekçiden geniş) +%2,49 n209 (en iyi hariç +1,29; H1 +3,28 / H2 +1,71; GA [−1,8; +6,2]).
- Doğrulandı, karar kullanıcıda: ML ağırlıkları (kol 'ana' ile eğitilmiş, sızıntı iddiası) canlı puana %50 harmanlanıyor (ml.harman_max 0,5);
  kaldıraç seçimi BTC'den arındırılmamış (long'lar seçili/seçilmemiş her iki grupta eksi, short'lar artı); HL 11 $ asgari emir küçük
  kasada boyu şişiriyor; seçimli kopyada flip yeni yönü açmıyor; teklif alınamazsa okunan fiyat stopu tek başına satıyor; bek_az kapatma
  başarısız olsa da sıfırlanıyor; risk düşüşü çekimi zarar sayar (henüz çekim yok).
- Abartılı / yanlış çıkanlar: 'taze_degil' kuralı 9 Kas'tan beri kapalı (Gemini de düzeltti); 'maruziyet' kaçanları 3–5 Kas tek dalga.
- tests/test_21kas_dis_goz.py 14 test.
- 02:10 (kullanıcı: "Kaldıraç seçimi BTC") araclar/olcum_secim_btc.py — ileriye dönük test, 21 gün: her gün seçim = önceki 14 g kapanan
  turlar (canlı tur mantığı, `#` hariç), sonuç = seçilenlerin ertesi gün açtığı altcoin turları (±%10, kaldıraçsız; BTC getirisi HL saatlik
  mum, β=1). ham (canlı) 66,8 seçili/gün, 1608 tur, arındırılmış +%0,610 (H1 +0,627 / H2 +0,599); btc 49,0/gün, 1208 tur, +%0,736
  (H1 +0,671 / H2 +0,781). AMA fark ölçümü: btc'nin ÇIKARDIĞI trader'lar 497 turda +%0,174 arın. (ham +%0,45; GA [−0,06; +0,44]),
  EKLEDİĞİ trader'lar 123 turda −%0,117 (H1 −0,82); ikisinde ortak 1079 tur +%0,827. Toplam beklenti (tur × ort) ham ≈ 981 > btc ≈ 889
  -> ortalamayı artı trader'ları atarak yükseltiyor, kârı değil. KARAR: seçim kuralı DEĞİŞMEDİ. (Yalnız altcoin varyantı aynı tablo.)
  Not: iki kuralı da geçen trader'lar (+%0,83, GA [+0,61; +1,05], iki yarı artı) boy ağırlığı için aday — ayrı ölçülmeli.
  Not 2: trader turlarının kendisi ileri dönemde +%0,6 (arın.) iken bizim kopya sonuçlarımız ~0: kayıp seçimde değil, kopyalamada
  (gecikme / bizim çıkış kuralları / stop) -> sıradaki soru bu.
- 02:40 (kullanıcı: "Kopyalama kaybını ölç") araclar/olcum_kopya_kaybi.py — kaldıraç, 14 gün, kaldıraçsız fiyat getirisi; lab gölgesi ↔ trader'ın
  hl_dolum turu (tur başlangıcı gölgeden önceki 15 dk), 6926 eşleşme (151 coin):
  * A) giriş gecikmesi (bizim giriş − trader girişi): −%0,018 (seçili −%0,045; görme gecikmesi medyan ~95 sn) — ihmal edilebilir.
  * B) çıkış / takip: toplam −%0,21, AMA trader kapatınca çıkan 6680 gölgede +%0,033 (kayıp yok). Kaybın tamamı ayna_saf gölgesinin
    LİKİDASYONU (n174: gölge −%20,5, trader aynı turda −%11,0; tutma medyanı 51 sa) — gölge trader kaldıracıyla (≤5x) izole tutuluyor,
    trader çapraz teminatla taşıyor. Canlı masa 2x + %10 stop olduğundan bu yapaylık canlıyı temsil etmez.
  * C) bizim kurallar (canli − ayna_saf, aynı gölgeler n408): +%0,074 (seçili n106: 0) — kurallar zarar ettirmiyor.
  * D) yürütme (gerçek − canli ikizi, n7): −%0,005.
  SONUÇ: kopyalama neredeyse kayıpsız; 02:10 notundaki "kayıp kopyalamada" varsayımı YANLIŞ. Sonuç belirleyen: trader'ın kendisi
  (tüm izlenenler kendi turlarında −%0,13; seçilenler daha iyi ama seçim dönemiyle örtüştüğü için +%1,6 yanlı). Zarar uzun tutulan
  turlarda yoğun: trader tutma 24 sa+ olan 1117 turda trader −%0,99 (4–24 sa −%0,05, <4 sa artı) -> "24 sa zarardaysa çık" ölçülmeli
  (o anda bilinmeyen tutma süresine değil, 24. saatteki açık K/Z'ye göre).
- 03:05 (kullanıcı: "Evet, ölç") araclar/olcum_zaman_stopu.py — "X saatte zarardaysa çık", 21 g ileriye dönük seçilen trader'ların altcoin
  turları (1576 tur, 121 coin), HL saatlik mum yolu, canlı kural (trader kapatınca / %10 fiyat stopu / 48 sa) üstüne. Canlı kural +%0,818
  (H1 +0,690 / H2 +0,946). TÜM varyantlar kötü: 6 sa/0 −0,266 puan · 12 sa/0 −0,173 · 24 sa/0 −0,069 (GA [−0,152; −0,004]) · 24 sa/−%5
  −0,042 · 36 sa/−%5 −0,018. Tetiklenenlerde kural −%2,44 ↔ canlı −%1,82 (24 sa/0): zarardaki pozisyon ortalamada toparlanıyor.
  KARAR: kural EKLENMEDİ (Gemini önerisi reddedildi, kanıtla). Not: ileriye dönük seçim + canlı kurallarla turlar +%0,82 fiyat (2x'te
  ~+%1,6 teminat) — gerçek masadaki 53 işlemin kaldıraçsız ortalaması bundan düşük; fark örneklem (n53) ve dönem — izlenecek.
- 03:30 (kullanıcı: "1,3x'te kısmi satış daha çok kâr ettirir mi") araclar/olcum_kismi_kar.py — gerçek teklif kolu, 21 g, kural büyüklüğü;
  gölgenin zirvesi (kollar.kopya.z) X'i geçtiyse f'si X'ten satılmış (maliyet %1), kalan asıl sonucu alır.
  * YÜRÜRLÜKTEKİ süzgeçlerden geçen küme (n208, 52 token, asıl +%2,20): zirvesi ≥1,3x olan 64 gölge (%31) sonunda ort +%31,6 ->
    1,3x'te %20 sat −0,18 puan · %30 −0,27 · %50 −0,45 · %100 −0,90 (iki yarıda da eksi); 1,2x ve 1,5x de eksi.
  * Süzgeçsiz tüm kural büyüklüğü (n722, asıl −%3,05): +0,13..+0,66 puan ama H1 eksi / H2 artı, GA sıfırı kesiyor.
  * Doğrulama: erken35 (1,35x'te %30, tam kural motoru, okunan fiyat) − ana, eşli n48500: −0,049 puan (H1 −0,087 / H2 −0,010).
  * Zirve okunan fiyattan; anlık sıçramalar satışın faydasını olduğundan BÜYÜK gösterir -> gerçek etki daha kötü.
  KARAR: eklenmedi. 1,3x'i gören pozisyonlar sağ kuyruğu (birkaç büyük kazanan) taşıyor; erken satış onu kesiyor.
- 03:55 (kullanıcı: "daha kârlı satış yöntemi var mı") araclar/olcum_cikis_kollari.py — spot çıkış kolları ↔ ana, aynı gölgede eşli.
  Ana kural (stop %40, zirve30, süreli kâr 12/24/36/48 sa) 15–16 Kas'tan beri sabit (kolların ana ile birebir aynı olduğu günlerden
  bulundu: zirve30 27 Eki, tp_genis 4 Kas, stop40 16 Kas). Temiz pencere 16–20 Kas: tp_erken (süreli kâr 3/6/12 sa) kural büyüklüğünde
  +1,52 puan (n283, 65 token, GA [+0,52; +2,28], H1 +0,94 / H2 +2,09); süzgeçten geçen küme +2,28 (n74, 18 token, H1 −0,20, GA sıfırı
  kesiyor). 30 g: +0,56 / süzgeçli +0,36 (H2 −0,53); 15 Kas ölçümü −1,27. Diğerleri (stop20/25/30, ana2x, erken35, sure_eski, sure_yok,
  zirve50) süzgeçli kümede eksi ya da sıfır. KARAR: çıkış kuralı DEĞİŞMEDİ; tp_erken rejime bağlı olabilir (düşen memecoin piyasasında
  erken kâr işe yarıyor) -> lab kolu yeniden açıldı (SPOT_AKTIF_KOLLAR), ölçüm sürüyor.
- 04:20 (kullanıcı: "rejime göre kural geçmişe dönük") araclar/olcum_rejim.py — göstergeler yalnız işlem öncesinden: BTC/SOL 24 sa,
  BTC 72 sa (HL saatlik mum), spot strateji ivmesi (son 24 sa kapanan gerçek teklif gölgeleri ort.). Eşik 1. yarıda seçilir, 2. yarıda sınanır.
  SINIR: 32 günün neredeyse tamamı düşen piyasa (BTC ~−%20; BTC 72 sa > +%5 hiç yok) -> yükseliş rejimi ölçülemiyor.
  * SPOT (süzgeçten geçen küme n215): SOL 24 sa / BTC 24 sa / ivme kovaları tutarsız; 1. yarıda seçilen eşikler 2. yarıda sol24 GERİDE,
    ivme GERİDE (+180 -> +15 puan), btc24 az önde (+232 -> +249). Tek aday: BTC 24 sa < −%3 iken girişler −%8,2 (n27; H1 −0,19 n8 / H2
    −11,6 n19 — tek dönem); kural büyüklüğü tümünde −%5,1 (n166, iki yarı eksi). Kural için yetmez.
  * Spot çıkış: tp_erken − ana farkı (16 Kas+) SOL 24 sa yükselirken daha büyük (+0,25 / ≥+%5'te +0,67) — "düşen piyasada işe yarar"
    varsayımını DESTEKLEMİYOR; yine tek pencere.
  * KALDIRAÇ (ileriye dönük seçilen trader turları n1854): SHORT her BTC kovasında artı (+1,0..+2,5%), LONG neredeyse her kovada eksi
    (−1,4..+0,3%) -> fark kısa vadeli trendden değil dönemin genel düşüşünden. Trendle aynı yön (72 sa ≥ +%4) +%1,87 vs trende karşı
    (< −%4) +%0,02; ama 1. yarıda seçilen "trende karşı işlemi atla" 1. yarıda bile toplamı düşürüyor (en az kötü eşik), 24 sa sürümü 2. yarıda
    GERİDE, 72 sa sürümü ÖNDE (+963 -> +1106) -> tutarsız.
  KARAR: rejim kuralı yok. Yükseliş dönemi verisi birikince (BTC 72 sa > +%5 günleri) aynı araçla yeniden ölçülecek.

## 21 Kas akşam kontrolü (+ dış göz Gemini)
- Pencere 23,7 sa: mutabakat temiz (spot +0,0165 SOL; HL 8 pozisyon borsa = defter, −0,06 $), ERROR 0, motor 13,9 sa, kasa serisi boşluksuz,
  Telegram 10 dk önce. Gerçek dönem: kaldıraç 63 kapanan, 39 kazanan, +2,87 $ (pencerede 15 kapanış +2,21 $; short n34 +6,56 $, long n29
  −3,69 $; BTC'den arındırılmış +%0,1 ± 0,49); spot 38 kapanan, 14 kazanan, −0,0568 SOL (pencerede 4 kapanış +0,0445, BUTTCOIN +%44,7).
  Uyarılar: XSOL lab gölgesinde x4824 sahte fiyat bekletildi; HL WS 12:31 kısa kopma; Telegram foto timeout 22×; pump gecikme medyan 20,4 sn.
- Gemini (veri/dis_goz/20261121_1736/gemini_yorum.md) doğrulama:
  * DOĞRU, düzeltildi: aksam_kontrol kayma_pct oranını % gibi basıyordu (×100 eksik; gerçek kaymalar ±%0,3–0,9). motor.py sahipsiz token
    denetiminin 3 sorgusunda defter='ana' yoktu -> indeks kullanılamıyor, lab taranıyordu (6× yavaş DB). deney._gecer19'a 24 sa kalabalık.
  * DOĞRU, benim hatam: kaldıraç "pilot" n azlığından değil — n63 ama en iyi 3 hariç ort ≤ 0 (risk.py aday şartı).
  * DOĞRULANMADI: spot zincir farkının kira kaydından (0,0015 vs ATA 0,00204) her kapanışta büyüdüğü — 20 Kas'ta 4 kapanışta fark
    değişmemişti (0,0142 -> 0,0142); iade zamanlamasıyla oynuyor. Kira 0,0015 kaydı izlenecek.
  * Bilgi: spot bekçi BOZUK (geçen −%7,0 n29, elenen −%6,0 n216); son 8 gerçek spot işleminin yarısı 20 sn gecikmeyle (pump akışı)
    açılmış, kopya ikizi oluşmamış (lab kopya_maks_sn 20).
- test_v3_sahipsiz takımda bir kez başarısız, tek başına 16/16 (zamanlama).

## 23 Kas akşam kontrolü + dış göz (Gemini) + kârlılık araştırması
- Pencere 29,6 sa: mutabakat temiz (spot +0,0173 SOL; HL 11/11, −0,03 $), ERROR 0, motor 48,4 sa. KALDIRAÇ −8,19 $ (27 kapanış): piyasa
  yukarı döndü (SOL 69,8 -> 75,8), 18 short −7,69 $; kaybın tamamı 6 stop (−8,20 $). Gerçek dönem: kaldıraç n93 −4,44 $ (stop n12 −16,08 $,
  diğer çıkışlar n81 +11,63 $; long n38 −4,19 $, short n55 −0,26 $); spot n52 +0,0023 SOL. Devre kesici kaldıraç DURDUR / spot SOGUMA (tavsiye).
- ÖLÇÜM 1 — stop genişliği (olcum_zaman_stopu, 24 g, ileriye dönük seçilen trader turları n1731; HAYATTA KALMA düzeltmesi: trader'ın hâlâ
  açık, 48 sa'i dolmuş 87 turu eklendi; stop saatlik mumun dip/tepesinden): %5 +0,606 · %7,5 +0,650 · %10 (canlı) +0,747 (H1 +1,00 / H2 +0,49)
  · %15 +0,838 (H1 +1,10 / H2 +0,57; fark GA [+0,025; +0,172]) · %20 +0,835 · stopsuz +0,860. Açık turlar eklenmeden %15 farkı aynıydı.
  Sınır: giriş saatinin mumu atlanır; gerçek 12 stop küçük örnek. KARAR kullanıcıda (2x'te stop başı kayıp teminatın ~%21'i -> ~%31'i);
  lab kolu 'canli15' eklendi (gerçek zamanlı ölçüm).
- ÖLÇÜM 2 — rejim (olcum_rejim, yükseliş günleri eklendi): "BTC trendine karşı işlemi atla" 24 sa ve 72 sa sürümleri 2. yarıda GERİDE
  (+1102 -> +678 / +968). Kural yok. NOT: bu araç yalnız trader'ın KAPATTIĞI turları sayar (açık zarardakiler yok) -> iyimser.
- Gemini (veri/dis_goz/20261123_1817/gemini_yorum.md) doğrulama:
  * DOĞRU, düzeltildi: spot lab masanın gerçek alımının bitmesini bekliyordu -> gerçek işlemlerin gölgesi / kopya ikizi 'gec' sınırına
    takılıyordu (son 14 gerçek spot işleminin 5'inde ikiz). motor.py: alımda lab masayla eşzamanlı görev. kaldirac/lab.izle değişmeyen
    gölgeyi her 30 sn yeniden yazıyordu (~1000 UPDATE; 32× döngü kilidi) -> yalnız değişince / 5 dk'da bir. Başarısız gerçek HL girişi olaya
    yazılıyor (ZEC ConnectError 17:27 görünmüyordu).
  * Gemini "stop genişliği ölçülmeden değişmesin" dedi -> ölçüldü (yukarıda). "Rejimi tek sıçramayla sınama" itirazı haklı; sonuç da kural yok.
  * Doğrulanmadı / sonraya: pump akışı bacak gecikme ölçümü (_imza tekilleştirmesi), HL asgari emir boy tavanı (XTEN 1x 11,2 $), coklu_balina
    ve dipq karnesi.
- Kullanıcının getirdiği genel "bot nasıl yapılır" yazısı değerlendirildi: çoğu zaten var (HL + Solana kopya, sim -> küçük gerçek para, kayma
  bandı, kara liste, Telegram). Farklar: borsada stop + agent wallet (kullanıcı reddetti / açık), günlük zarar durdurma (kullanıcı: durdurma
  yok), 6–12 ay trader geçmişi (bizde 14 g), VPS (kullanıcı: bilgisayar açık), ücretli hızlı altyapı (kural: ücretsiz).
- 23 Kas 19:00 (kullanıcı: "Evet, %15 yap"): kaldirac.secim_stop_fiyat_pct 10 -> 15 (panel ayar ucu, sıcak yükleme; açık pozisyonlar da yeni stopla izlenir).
  Kanıt: yukarıdaki ÖLÇÜM 1. Lab 'canli' ayarı izler (artık %15); eski %10 'canli10' kolunda ölçülmeye devam eder. Geri alma ölçütü: canli10 − canli
  farkı n≥100'de iki yarıda da artıysa %10'a dön.

## 23 Kas gece — toplu iyileştirme (kullanıcı: "7 ve 8 hariç hepsini yapalım")
- (1) Seçim penceresi — araclar/olcum_secim_pencere.py, 14 g ileri test, sonuç canlı kuralla (%15 stop, 48 sa, açık turlar dahil): CANLI
  14 g / 5 tur +%0,852, toplam +1056 puan (H1 +744 / H2 +312); 7 g/5 +1021; 21 g/5 +936; 30 g/5 +957; en az 10 / 20 tur her pencerede
  toplamı düşürüyor (+504..+808); açık zararları seçime katmak +1045 (H2 +388, ortalama düşük). KARAR: seçim kuralı DEĞİŞMEDİ.
- (2) Güçlü trader boyu — aynı testte seçilenlerin geçmiş ortalamaya göre katmanı: alt 1/3 +%0,49 (H1 +0,76 / H2 +0,19), orta +%0,93
  (+1,17 / +0,74), üst +%1,39 (+2,06 / +0,62). UYGULANDI: kaldirac.secim_guclu_kat 1,25 — üst 2/3 ('güçlü', Secim.guclu, her seçim turunda,
  meta'da saklanır) 1,25 kat teminat; alt 1/3 normal. Trader kartı özetinde 'guclu'.
- (4) Dip girişi — araclar/olcum_dipq_ml.py: süzgeçten geçen 80 gölgede dip %46 geliyor; 'dibi bekle' − 'hemen gir' +1,12 puan (H1 −0,62 /
  H2 +2,86, GA [−1,1; +5,9]); kural büyüklüğü tümünde +2,19 (GA [−0,13; +3,82]). Kazanç çoğunlukla işlem sayısını yarıya indirmekten. KARAR: kural yok.
- (9) ML harmanı — sinyal anı puanı (harmanlı) ↔ param_gecmis sıralarından önsel ağırlıklı puan, n287: önsel ≥45 +%1,87 (toplam +358) ↔
  harmanlı +%1,65 (+308); yalnız harmanlının geçirdiği 8 gölge −%10,4; önsel üçte birlikleri tekdüze (+0,47 / +1,62 / +2,63), harmanlı değil
  (+1,95 / −0,96 / +3,78). Fark küçük (21 karar) ama ML'in faydası yok + sızıntı şüphesi -> UYGULANDI: ml.harman_max 0,5 -> 0.
  Not: bu 21 g kümede puan eşiğinin ayırıcılığı da zayıf (≥45 +%1,65 ↔ <45 +%1,42) — izlenecek.
- (5) Pump akışı — DOĞRULANDI, düzeltildi: geride kalan bacağın mesajları imza tekilleştirmesinde ölçülmeden atılıyordu -> bacağın
  gecikmesi ölçülmüyor, hiç yenilenmiyordu. pumpakis._goreli: aynı imzayı ilk getirene göre gecikme; medyan > geride_fark_sn ise yenile.
  Sınır: bütün bacaklar birlikte gerideyse (ücretsiz RPC'nin kendisi ~17 sn) bu düzeltme yardım etmez.
- (6) HL en küçük emir — UYGULANDI: kaldirac.maks_boy_sisme 1,5: seçimli kopyada emir hedef büyüklüğün 1,5 katını aşıyorsa 'boy_sisme'
  atlaması (pilot ×0,5'te 1x coinler atlanır: 11 $ ↔ hedef 6,1 $; 2x geçer).
- (3) Cüzdan keşfi — uzun kohortu 30 g gerçek teklif +%0,87 (n110 ama 7 trader / 10 token) ↔ uzun_kontrol −%6,78 (n823), diğer −%6,92.
  Yön doğru, örnek çok dar. uzun.gunluk_cuzdan 8 -> 16 (Helius gelişmiş çağrı yükü 2 katı — saatlik bütçe uyarısı izlenecek).
- (10) deney.py: coklu_balina kaydı (süzgeçten geçen küme; 23 Kas 18:52).
- tests/test_23kas_toplu.py (12). Bugünkü önceki notlardaki "24 Kas" etiketleri 23 Kas'tır.
- 23 Kas 19:40 (kullanıcı: "keşfi artırmanın başka yolları") ölçüm: spot kaynakları — pump-akis 19.174 cüzdan eklenmiş (etkinlik ölçütü: ≥0,5 SOL
  alım, 3 token, 1 satış; kârlılık YOK), gerçek teklif −%8,15 (n16272); fomo-akis −%6,55; fomo-lider-7d −%0,11 (n1809); uzun-gt ≥3000 $
  +%0,85 (n106); kolscan +%3,49 (n74). Kısa vadeli kalıcılık testi (cüzdanın kendi turları, sinyal tablosundan): A=14–7 g önce ↔ B=son 7 g
  kopya gölgesi, 117 cüzdan: en iyi çeyrek −%5,35, en kötü −%4,22; "kazanma ≥%60, ≥8 tur" −%5,27 ↔ "kazanma <%40" −%2,23; 10–5 ↔ 5–0'da da
  ilişki yok. SONUÇ: 1 haftalık kendi kârı sonraki kopya sonucunu öngörmüyor (21 Eki bulgusuyla aynı) -> akıştan "kâra göre" kısa pencereli
  seçim işe yaramaz; fark gösteren tek ölçüt çok haftalı tutarlılık (uzun). Darboğaz aday sayısı değil, uzun testinin Helius maliyeti.
- 23 Kas gece (kullanıcı: "Evet, taşı") uzun.py geçmiş okuma ikinci sağlayıcıya: deneme — 1/5/10/21/37 günlük getTransaction helius, genel,
  rpc2 (Chainstack ücretsiz) ve rpc3'te DÖNÜYOR; yalnız eski imza sayfası (getSignaturesForAddress) rpc2'de yok -> imza listesi Helius
  RPC'den (ucuz, eskisi gibi), işlem içerikleri rpc2 getTransaction (jsonParsed) + tx_hareket_rpc (meta bakiye farkları). Hafta başına en çok
  120 işlem / 100 takas (cüzdan başı ≤720 çağrı, ~4 dk; çağrı arası 0,35 sn — canlı yolun rpc2 payı korunur). uzun.rpc_gecmis True,
  gunluk_cuzdan_rpc 40 (Helius yolunda 16 idi; ≈29 bin çağrı/gün ≈ 0,86 M/ay, rpc2 kotası 3 M, kullanım %13); rpc2 kotası dolarsa / kapalıysa
  eski Helius yolu. Kıyas (3 cüzdan, iki yol): kararlar ve ölçülebilir hafta sayıları aynı (3/3 ret, aynı gerekçe); az işlemli cüzdanda
  sayılar ~birebir (roi −0,726 ↔ −0,728); çok aktif cüzdanlarda haftalık getiri farklı (RPC yolu haftanın son 120 işlemini örnekler, Helius
  son 100 TAKASI) -> ölçüt aynı, örneklem farklı; mt.kaynak='rpc' yazılır. Geçen cüzdan örneği kıyasta yoktu: ilk 'rpc' kabulleri izlenecek.
  tests/test_23kas_toplu.py 16.
- 23 Kas 23:10 Neon TAM DENETİM (gemini-4-neon-xhigh, 40 görev, veri/dis_goz/derin_20261123_2153; ilk koşu --effort max ile modelin
  çakışması yüzünden boş döndü, bayraksız yeniden) — tur 1–2 bitti (1587 / 1295 sn), 3–4 sürüyor. Doğrulanıp DÜZELTİLEN:
  * ayar_denetle: noktasız bölüm anahtarı + sözlük değeri ({"anahtar": {...}}, {"telegram": {...}}) önek / sınır denetimini atlıyordu
    (Ayar.ayarla bölümü DEFAULTS'ta bulup yazıyordu) -> panel ve Telegram /ayar yalnız 'bölüm.ayar' tekil anahtar kabul eder.
  * maks_boy_sisme (bugün eklendi): kanıt çarpanı < 0,5 olunca bütün seçimli girişleri atlatıp masayı kilitlerdi -> tavan hedefi en az
    ×0,5 çarpanla hesaplanır (e['rk']).
  Doğrulandı, KURAL kararı bekliyor: spot_adim'de ana para (1,5x'te 2/3 satış) sonrası toplam = gelen + kalan·x ≥ 1,10 neredeyse her
  zaman doğru -> süreli kâr 12. saatte kalan 1/3'ü satıyor (3x/6x/12x merdiveni 12 sa sonra fiilen ölü). Lab kolları da aynı kuralla
  yürüdüğü için ölçümler tutarlı; değişiklik ölçülmeli.
  Henüz doğrulanmadı: mutabakatta rpc2 null -> suresi_doldu yolu, hızlı stopta teklif None iken tek okumayla satış, bek_az / kısmi kapanış
  çift sayımı, turlar() piramitleme p0, yuzdelik eşitlik sırası, eşzamanlı spot_lab yarışı, ölçüm araçlarındaki yanlılık iddiaları (S18/S20).
- 23 Kas 23:40 (kullanıcı: "kalan pay 12 saatten sonra tutulsaydı") araclar/olcum_kalan_pay.py — lab 'sure_yok' ↔ 'ana', ana paranın
  alındığı 26.062 gölge (35 g, okunan fiyat). Ana kolun süreli kârla çıktığı 661 gölgede (572'si 11–13. saat) kalan payı tutmak −3,06 puan
  (H1 −1,62 / H2 −4,49; en iyi 3 hariç −3,71; token kümeli GA [−4,57; −1,32]); %77'sinde tutmak daha kötü. Tutulsaydı kalan pay: 408
  zirveden düşüşle (−3,98), 100'ü 48 sa dolumuyla (+2,34, GA sıfırı kesiyor), 88'i trader satışıyla (−1,05), 58'i stopla; yalnız 6'sı 12x
  merdivenine ulaştı. Kural büyüklüğü n291 −0,33, süzgeçten geçen n230 −0,41 (GA sıfırı kesiyor). KARAR: süreli kâr kuralı DEĞİŞMEDİ (Neon S12'nin
  "yüksek kazancı kesiyor" iddiası veride tutmuyor). Sınır: veri 20 Kas'a kadar, çoğu düşen piyasa -> 'sure_yok' kolu yeniden açıldı.
- 23 Kas gece — Neon denetimi tur 1–3 doğrulama (tur 4 sürüyor). DÜZELTİLDİ (koruma; kâr/zarar kuralı değil):
  * spot izle + hızlı stop: satış teklifi alınamazsa kural TEK okumayla gerçek satış yapıyordu -> teklifsiz tetik iki ardışık turda görülmeli;
    ilk turda son_x / zirve / dip bu okumayla yazılmaz (_teyitsiz sayacı).
  * yurutucu._tx_her_yerde: mutabakat ve _gonder_bekle 'süresi doldu' demeden önce işlemi BÜTÜN sağlayıcılarda arar (Bolusum.tx tek
    sağlayıcıya soruyordu; null -> zincire girmiş işlem 'yok' sayılabilirdi); biri hata verirse karar verilmez.
  * HLWs.esitle: önce unsubscribe, sonra subscribe (10 kullanıcı sınırı). puan.yuzdelik: eşit değerler ortalama sırayı paylaşır (trader_id
    sırası yeni trader'ı kayırıyordu; puanlar bir sonraki kadro turunda değişir). pumpakis._goreli yalnız aynı aile (pump1↔pump2).
    uzun rpc_ara_sn 0,35 -> 0,6. kaldirac/lab gölgesine açılış anı 'secili' etiketi.
  REDDEDİLEN iddia: turlar() piramitlemede p0 güncellemiyor -> seçimli kopyada boy sabit, biz de ilk girişten giriyoruz; ölçü doğru.
  'elendi' trader'ların seçilmesi tutarlı (masa da kopyalıyor). AÇIK (doğrulandı, iş gerektirir): FOMO cüzdan eşlemesinde 'baska' kümesi
  cikarildi pump-akis cüzdanlarını da içeriyor (cüzdansız FOMO trader 101 / 714); kapanışta CancelledError; uzun'da eski stabil takasların
  bugünkü SOL fiyatıyla çevrilmesi. Stop %15 geri alma ölçütü DÜZELTİLDİ: toplam n değil, 23 Kas 19:00 sonrası açılan secili=1 altcoin
  gölgelerinde canli10 ↔ canli15'in AYRIŞTIĞI en az 30 işlem / 15 coin (ortalama, iki yarı, en iyi hariç).
- 24 Kas 00:10 Neon denetimi tur 4 bitti (806 sn; toplam 4 tur ≈ 79 dk; cevaplar veri/dis_goz/derin_20261123_2153/cevap_*.md).
  * Tur 4, az önceki _teyitsiz düzeltmemdeki kusuru buldu (sayaç hızlı döngüyle paylaşılıyor, 2–3 sn'de 'ikinci tur') -> ZAMAN şartı:
    teklifsiz tetik TEYITSIZ_SN (25 sn) sürerse satılır; tetik kalkınca / fiyat eşiğin üstüne dönünce sıfırlanır.
  * STOP %15 YENİDEN ÖLÇÜLDÜ (Neon S18 eleştirileri giderilerek; olcum_zaman_stopu.py): çıkarılanlar dahil bütün kaldıraç trader'ları,
    sonuç turları yalnız trader eklendikten sonra (geriye dolgu yok), 15 dk mum, stop kayması %0,4, 48 sa'i dolmamış açık turlar güncel
    fiyattan, n2185 (21 g): %5 −0,043 · %7,5 −0,039 · %10 +0,092 (H1 +0,121 / H2 +0,062) · %15 +0,235 (H1 +0,213 / H2 +0,258; %10'a fark
    GA [+0,069; +0,248]; 182 ayrışan tur, H1 +100 / H2 +214 puan) · %20 +0,287 · stopsuz +0,310. SONUÇ: %15 kararı DURUYOR (iki yarı, GA
    sıfırın üstünde). AMA düzey Neon'un dediği gibi iyimsermiş: canlı kuralın beklentisi +%0,85 değil ≈ +%0,24 / işlem (kaldıraçsız;
    2x'te teminata ≈ +%0,5) — son 3 gün −%0,35. Önceki bütün ileri test düzeyleri (21–23 Kas notları) aynı yanlılığı taşır; KIYASLAR
    geçerli, mutlak düzeyler değil. olcum_secim_pencere aynı düzeltmeyle yeniden koşulmalı (güçlü kat kararı).
  * Tur 4 doğrulanmayı bekleyenler: Telegram gece özetinde ham '<' (esik_takip / kal_olcum), başarısız gönderimde tg=1 yazılması,
    panelde sim+gerçek karışan alanlar (islem_detay, odalar), SHORT renkleri, _seri_toplam damga eşlemesi; settings.json açılışta
    bozuksa DEFAULTS (sim) ile başlama; agent wallet (kullanıcı hariç tuttu).
- 24 Kas 00:40 (kullanıcı: "Evet, ölç") olcum_secim_pencere.py DÜZELTİLMİŞ (çıkarılanlar dahil 3523 trader, sonuç yalnız eklenme sonrası,
  15 dk mum, stop kayması %0,4, açık turlar güncel fiyattan), 14 g ileri test, canlı kural %15 stop:
  * CANLI 14 g / 5 tur: 156,6 seçili/gün, n1490, +%0,137 (H1 +0,089 / H2 +0,189), toplam +204 puan, GA [−0,11; +0,40] (sıfırı kesiyor).
  * En az tur şartı artık YARDIM ediyor: 14/10 +292, 14/20 +265, 7/10 +414 (H1 +156 / H2 +258), 21/20 +352.
  * AÇIK POZİSYONLARIN gerçekleşmemiş getirisi seçime katılınca belirgin iyileşme, üç varyantta da ve iki yarıda da: 14/5 +204 -> +482
    (H1 +216 / H2 +266; GA [+0,04; +0,56]) · 14/10 +292 -> +600 (H1 +344 / H2 +256; GA [+0,21; +0,83]) · 21/10 +284 -> +698 (H1 +389 /
    H2 +309; GA [+0,28; +0,90]). (23 Kas'taki yanlı koşuda fark görünmüyordu: çıkarılan / zarardaki trader'lar örneklemde yoktu.)
  * Güç katmanı: alt 1/3 −%0,04 (H1 −0,09 / H2 +0,02), orta +%0,38, üst +%0,11 -> alt yine en zayıf (iki yarı) ama üst ortadan iyi
    değil; secim_guclu_kat 1,25 (üst 2/3) yönü tutuyor, gerekçesi zayıfladı — DEĞİŞMEDİ.
  KARAR BEKLİYOR (kâr/zarar kuralı): seçime açık pozisyon zararını katmak (kal_izle'deki upnl) + en az tur 10.
- 24 Kas 01:00 (kullanıcı: "Evet, ekle") KALDIRAÇ SEÇİM KURALI DEĞİŞTİ: (1) kaldirac.secim_acik_dahil True — seçim ortalamasına trader'ın
  AÇIK pozisyonlarının gerçekleşmemiş kaldıraçsız getirisi (kal_izle.durum: upnl ÷ |szi|·giriş, ±%10 kırpık) de girer (secim.acik_getiriler /
  secim_ort; en az tur ve medyan tutma şartı yalnız KAPANAN turlarla); (2) kaldirac.secim_min_islem 5 -> 10 (ayar ucu). Pencere 14 g aynı.
  Kanıt: yukarıdaki düzeltilmiş ileri test (14/10 + açık: +600 puan, H1 +344 / H2 +256, GA [+0,21; +0,83] ↔ eski kural +204, GA sıfırı
  kesiyor). Trader kartında "Açık pozisyonlar" kutusu. Sınır: motor açılışında henüz yoklanmamış trader'ın açık verisi yoktur (eski davranış),
  sonraki 30 dk'lık turda düzelir. Güçlü katman (üst 2/3 ×1,25) yeni ortalamayla hesaplanır. tests/test_23kas_toplu.py (+4).
- 24 Kas 01:30 (kullanıcı: "Tur 4 bulgularını da doğrula ve düzelt") — DOĞRULANDI ve DÜZELTİLDİ:
  * Telegram: metindeki ham '<' ("<10k", "<%10", "36 < 60") HTML'i bozuyor, yedek temizleyici '<' ile sonraki '>' arasını siliyordu ->
    api.html_guvenli (bilinen etiket başlatmayan '<' kaçışlanır; mesaj + foto altyazısı), api.etiketsiz (yalnız bilinen etiketleri siler).
    10 denemede gönderilemeyen bülten olayları tg=1 yerine tg=2 (akşam kontrolü sayar: kritik varsa KIRMIZI). Başarısız durum kartı 3 sn'de
    bir yeniden çizilip gönderiliyordu -> artan bekleme (30 sn … 10 dk).
  * Panel: kasa hareketlerinde Hyperliquid USDC tutarı SOL diye gösteriliyordu; açık pozisyon tablosunda SHORT'ta fiyat değişimi rengi ters;
    İşlemler listesi sim + gerçek karışık (her masa yalnız geçerli modu); spot trader kartı "≥3000 $" derken bütün boyutları ortalıyordu
    (kopya_min_usd süzgeci); toplam kasa serisi 0,1 sn yuvarlama sınırında nokta düşürüyordu (saniye + komşu saniye).
  * ayar.py: AÇILIŞTA settings.json bozuksa sessizce varsayılanlarla (mod sim, risk kapalı) başlanıyordu -> ilk yüklemede hata (motor
    açılmaz, gözetmen çökme uyarısı); çalışırken bozulursa eskisi gibi önceki ayarlar.
  * Doğrulandı, değiştirilmedi: maks_marj_oran seçimli kopyada muaf (varsayılan 0; boyu secim_marj_oran belirliyor — bilinçli).
  * AÇIK kalanlar: agent wallet (kullanıcı kapsam dışı bıraktı), FOMO eşlemesinde cikarildi cüzdan çakışması, kapanışta CancelledError,
    S34'teki eksik gerçek-para testleri, S35 ölü kod temizliği.
  tests/test_24kas_tur4.py (12).

## 24 Kas (öğlen) — Neon denetiminden açık kalanlar: FOMO cüzdan eşleşmesi, kapanış, eksik testler, ölü kod

Kullanıcı: "1 hariç diğer açık kalanları da yapalım" (1 = agent cüzdanı, yapılmadı). Kâr/zarar kuralı DEĞİŞMEDİ; hepsi doğruluk/sağlamlık.

- **FOMO cüzdan eşleşmesi** (`zincir/eslesme.py`): pump akışının kendiliğinden eklediği, kadroda olmayan (aday/oda/deneme dışı) kayıtlar
  artık 'başkasının cüzdanı' sayılmıyor. `devredilebilir()` + `_devret()`: cüzdan o kayıttan alınır (kayıt `cikarildi`, `cuzdan=NULL`;
  geçmiş gölgeleri eski kimlikte kalır), FOMO trader'ına bağlanır. Gerçek bir başka trader'ın cüzdanı yine bağlanmaz.
- **FOMO alarm sırası** (`motor._akis`): soket okuma döngüsü alarm işlenmesini BEKLİYORDU (tek gerçek alım / yavaş RPC bütün diğer
  trader'ların alarmını ve ayna satışını bekletiyordu). Artık trader başına kilitli sıralı görev: aynı trader sırayla, farklılar paralel.
- **Kapanış** (`motor.kapat_izle`, `hl/borsa._gonder`): gözetmen kapatma isteğinde uçuştaki gerçek emir (Solana işlemi / HL isteği)
  bitene kadar en çok 25 sn beklenir, sonra görevler iptal edilir (gözetmen 40 sn'de sert sonlandırır). Bitmezse WARNING.
- **Testler** (`tests/test_24kas_bosluklar.py`, 46 test): teklifsiz stop zaman şartı, `_tx_her_yerde`, `Borsa._gonder` sayaç,
  panel `_guvenlik` 403 durumları, Telegram `yetki`, FOMO `_devret`, sıralı akış. KAPSANMAYAN (Neon'un 10 senaryosundan): aynı-mint
  yarışı, bakiye mutabakatı, `secim_ana` uçtan uca gerçek akış, `kal_cekim` yarışı.
- **Ölü kod / eski bilgi (S35)**: gece eğitiminde puan ağırlığı + giriş modeli yalnız `ml.harman_max > 0` iken çalışır (kol
  karşılaştırması ve günlük raf sürer); `gunluk_raf` artık DÜNÜN aralığını özetliyor (eskiden bugünün 3 saatini dünün tarihine
  yazıyordu); stop gevşetme uyarısı `kaldirac.secim_stop_fiyat_pct`'yi de izliyor; gün sonu altyazısından süresi dolmuş eşik takibi /
  kaldıraç ölçümü satırları kaldırıldı; `hl/borsa.py` çekim yorumu, `DEVIR_NOTLARI.md` §2 (spot 19 Kas süzgeçleri; kaldıraç gerçek,
  %15 stop, 15 pozisyon, 0,75 marj, min 10 tur + açık pozisyon, güçlü ×1,25) ve `FomBot/CLAUDE.md` güncellendi.
- Bilerek yapılmadı: `ayar.py` varsayılanlarını canlı ayarlara eşitlemek (testler varsayılanlara bağlı; bozuk dosyayla açılış zaten engelli).
- Test: 77 dosya, 1576 test geçti.

## 24 Kas 00:50 — kalan dört test senaryosu + akşam kontrolü

- **Testler** (`tests/test_24kas_bosluklar2.py`, 38 test; Neon S34'ün kalan dört senaryosu, hepsi davranış testi):
  spot aynı mint yarışı (eşzamanlı iki alım -> tek zincir alımı; stop + ayna + süre aynı anda -> tek satış; belirsiz satış uçuştayken
  ikinci gönderim yok) · `bakiye_mutabakat` (bakiye>0 dokunmaz, tek 0 okuma sattırmaz, art arda iki 0 okuma satar, okunamayan çift ve
  bekleyen satış varken satış / yanlış kapatma yok) · kaldıraç `secim_ana` gerçek akış (pilot ×0,5 -> 6,25 $ teminat / 12,5 $ emir,
  güçlü ×1,25, zayıf ×0,25'te en küçük emirle giriş, 1x coinde `boy_sisme`, aynı coin yarışı tek emir, dolmayan / belirsiz emir, flip) ·
  `kal_cekim` yarışı. Mevcut kodda bu senaryolarda hata ÇIKMADI (biri hariç, aşağıda).
- **Düzeltme** (`kal_cekim.isle`): hesap okuması (ağ beklemesi) ile gönderim arasında durum yeniden denetleniyor — o arada gerçek emir
  uçuşa geçtiyse ya da talep başka yerden işlendiyse / iptal edildiyse çekim gönderilmez. Canlıda çağıran tek döngü sıralı olduğu için
  çift gönderim bugün oluşamıyordu; emir–çekim penceresi gerçekti (dar).
- `aksam_kontrol.py`: "−%10 stop" notu güncellendi (%15).
- Test: 78 dosya, 1614 test geçti.
- **Akşam kontrolü (24.11 00:40)**: para mutabakatı tamam (spot fark +0,018 SOL kira/gaz; kaldıraç −0,02 $; 10 HL pozisyonu borsa = defter),
  takılı (aciliyor/belirsiz) pozisyon ve bekleyen çekim yok, ERROR 0, Telegram çalışıyor. Gerçek dönem: spot n54 −0,0338 SOL (son 5 işlem
  art arda zarar: −20, −8, −24, −25, −28 %; devre kesici SOĞUMA tavsiyesi, bağlı değil), kaldıraç n97 −3,38 $ (pencerede +1,07 $; 10 açık
  pozisyonun 8'i artıda). İki masada da kâr kanıtı yok (KANIT_YOK, pilot ×0,5). Dış göz (Gemini) bu akşam ayrıca çalıştırılmadı: aynı
  akşam 4 turluk tam Neon denetimi yapıldı ve bulguları işlendi.

## 24 Kas 18:40 — akşam kontrolü + "neden para kaybediyoruz" incelemesi (kod / kural DEĞİŞMEDİ)

- **Durum**: zarar spotta. Gerçek dönem spot n58 −0,1206 SOL (ort −%1,60, GA [−7,4, +4,4], kazanan 21; pencerede 4 işlem −0,087 SOL,
  art arda 9 kayıp). Kaldıraç n101 −0,48 $ (pencerede +2,90 $; 7 açık pozisyonun 5'i artıda). Kasa zirveden −%7,0 (spot, SOL birimi).
- **Yürütme temiz**: ücret toplam 0,0062 SOL (işlem başı %0,09), kira iade ediliyor (57 iade), giriş fiyatı trader'ınkinden ort +%0,25,
  gerçek sonuç gölge ikizinden +0,55 puan İYİ (n33). Mutabakat tamam, takılı iş yok, 17,9 sa kesintisiz. Tek ERROR 05:12 HL meta
  ConnectError (ağ), 13:34–13:35 DNS kesintisi (2 dk); ikisi de kendiliğinden düzeldi.
- **Zarar nereden**: çıkış kovaları — süreli stop n12 −0,331 SOL (ort −%21,6), stop n3 −0,132, trader sattı n31 −0,056; kazançlar zirve
  n5 +0,275, süreli kâr n7 +0,123. Giriş tarafı: canlı kural kümesinin gerçek teklifli gölgesi (kopya kolu, 29 Eki+) n160 ort +%4,8
  (GA [−0,6, +10,3]) AMA dönemsel: 6–10 Kas +%14,8, 14 Kas+ −%5,5 / −%3,6; gerçek dönemde (15 Kas+) n38 −%3,0. Yani gerçeğe geçiş
  kötü döneme denk geldi; kenar kanıtlı değil.
- **Aranan düzeltme (bulunamadı)**: 14 kesit (trader geçmiş tutuş süresi, hızlı kapanış payı, son 20 gölge, gölge sayısı, token tekrarı,
  tokende önceki sonuç, kalabalık, likidite, giriş farkı, d5, kaynak, saat, havuz yaşı) — iki yarıda da tutan, GA'sı sıfırı dışlayan
  kesit yok (d5 0–5 n28 −%7,9 GA üst −0,3: 14 kesitte tek aday, çoklu test; uygulanmadı). Çıkış kolları (olcum_cikis_kollari, süzgeçli
  küme n622): stop20 −1,56 puan (GA<0), stop25 −0,96, sure_yok −0,20, stop40 +0,22, tp_erken +0,54 (ikinci yarı −0,64) — daha sıkı stop
  zararı ARTIRIR; yürürlükteki çıkışlar değişmedi.
- **Dün geceki değişiklikler canlıda çalışıyor**: FOMO cüzdan devri 2 kez (12:13, 17:17), seçim 75/850 trader · 54 coin, alarm hatası yok.
- **Öneri (kullanıcı kararı)**: kanıt katmanı spotu 'pilot ×0,5'te tutuyor (GA sıfırı kapsıyor); n≥60 ve ortalama < 0 ve en iyi 3 hariç
  toplam < 0 iken 'zayıf ×0,25' sayılması — işlem SAYISI (kanıt toplama hızı) aynı kalır, zarar yarılanır. Uygulanmadı.

## 24 Kas 19:06 — dış göz (Neon) incelemesi: hızlı stop hatası düzeltildi, ölçüm boşlukları, pump kaynağı bulgusu

Paket `veri/dis_goz/20261124_1846/` (benim yorumum `claude_20261124.md`, Neon'unki `gemini_yorum.md`). İddialar tek tek doğrulandı.

- **HATA (benim, 23 Kas düzeltmesinden; DÜZELTİLDİ)** `spot/masa.hizli()`: satış satırı yanlış dala girmişti — hızlı listedeki pozisyon
  (x ≤ hizli_esik 0,78) stop eşiğinin ÜSTÜNDEYKEN 'stop' diye satılıyor, eşiğin altındayken hızlı döngü hiç satmıyordu (yavaş izle
  döngüsü satıyordu). 23 Kas 23:10 – 24 Kas 19:06 canlıydı. Etkilenen tek gerçek işlem #297871 SI: −%21,0'da 'stop' diye satıldı;
  gölge ikizi 2,5 saat sonra süreli stopla −%24,5'te kapandı (zarar doğmadı, şans). Test yanlış nedenle geçiyordu; artık "eşiğin
  üstünde satış yok" ayrıca doğrulanıyor (`test_24kas_bosluklar.py`).
- **Kaldıraç boy şişme tavanı** (`kaldirac/masa.py`): tavan artık borsaya gidecek YUVARLANMIŞ emre bakıyor (borsa boyu adıma yukarı
  yuvarlar; ZEC 24 Kas: hedef 15,6 $ -> emir 22,0 $ = 1,41×, tavanın altında ama denetim dışıydı).
- **Lab** yeni kol `sure_stop_yok` (yalnız süreli stop kapalı): `sure_yok` süreli kârı da kapattığı için süreli stopun ayrı etkisi
  hiç ölçülmemişti (gerçek dönemin en büyük zarar kovası: n12 −0,33 SOL). Aktif kollara eklendi; karar için veri birikecek.
- **Akşam kontrolü**: gerçek işlemin ikizi geç FOMO gölgesinde (`kopya:akisgec:gec`) de aranıyor; spot gerçek sonuç kaynağa göre
  ayrı satırda. Neon haklı: bekçinin / deneylerin 'kopya' kolu 15 sn'den geç FOMO sinyallerini içermiyor, gerçek işlemlerin 19/58'i
  o kaynaktan — ve ARTIDA olan kısım o: akis n19 ort +%4,4 (+0,103 SOL, yarılar +4,9 / +3,9), zincir-ws n35 −%3,1 (−0,139 SOL),
  zincir-pump n4 −%16,7 (−0,084 SOL). Bekçinin "aktif kural bozuldu −%4,1 (n32)" hükmü bu yüzden kötümser yanlı. AÇIK: bekçi
  karnesine geç akış kolunu katmak.
- **BULGU (kural adayı, kullanıcı kararı bekliyor)** pump akışı kaynaklı (zincir-pump; ortak RPC, ~17–20 sn geriden) alımlar: ana kol
  25 Eki+, alım ≥3000 $ & lik ≥30k n42 / 23 token ort −%13,4 (yarılar −13,8 / −13,1, token kümeli GA [−22,7, −6,5], kazanan 11);
  canlı süzgeç kümesi n13 −%12,4 (GA [−23,6, −0,4]); gerçek 4 işlem −0,084 SOL (toplam spot zararının %70'i). Aynı dönem / küme
  zincir-ws n475 +%4,5 (GA [+1,3, +7,9]). Anahtar eklendi: `spot.kopya_pump_kaynak` (varsayılan True = davranış DEĞİŞMEDİ);
  False yapılınca ana masa bu kaynağı kopyalamaz ('pump_kaynak'), gölgeler açılmaya devam eder. Ön kayıtlı `pump_kaynak` deneyi
  (kopya kolu, 21 Kas+) n1/30'da; karar ana kol ölçümüne dayanır.
- Neon'un uygulanmayan önerisi: spotta kopya-gölgesine dayalı trader seçimi (veri yetmiyor; benim "son 20 gölge" kesitim de iki yarıda
  tutmadı). Neon'un "dipq raporlanmadı" notu: 23 Kas'ta ölçüldü, kural çıkmadı.
- Test: 78 dosya, 1622 test geçti.

## 24 Kas 21:09 — pump akışı kaynaklı alım ana masada kopyalanmıyor (kullanıcı: "Evet, kapat")

- Ayar: `spot.kopya_pump_kaynak` True -> **False** (panel API, komut #61; sıcak yüklendi, yeniden başlatma yok). Atlama nedeni 'pump_kaynak'.
- Kanıt (19:06 kaydı): zincir-pump ana kol 25 Eki+ lik ≥30k n42 / 23 token ort −%13,4 (yarılar −13,8 / −13,1, GA [−22,7, −6,5]);
  canlı küme n13 −%12,4; gerçek 4 işlem −0,084 SOL. zincir-ws aynı küme n475 +%4,5.
- Gölgeler (lab) bu kaynakta açılmaya DEVAM eder. Geri alma ölçütü: 24 Kas 21:09 sonrası açılan, canlı süzgeçten geçen zincir-pump
  gölgelerinde (ana kol) en az 30 işlem / 15 token birikince ortalama ≥ 0 ise anahtar yeniden açılır.
- Beklenen etki küçük ama tek yönlü: 9 günde 4 gerçek işlem (≈ günde 0,4) bu kaynaktandı.

## 24 Kas 21:15 — "hiç düşünmediğimiz bir yol" (kullanıcı): piyasa payı + kanıt hızı ölçümü (kod / kural DEĞİŞMEDİ)

- YENİ `araclar/olcum_piyasa_pay.py` (salt okunur; ölçüt betik başında, çalıştırmadan önce yazıldı): kaldıraç işlem sonucundan
  yön × β × piyasa getirisi (HL 15 dk mum; β 1. yarıda kestirilir, 2. yarıda uygulanır) çıkarılınca kalan gürültü.
- GERÇEK n101 (kaldıraçsız): R² BTC 0,38 / ETH+SOL 0,41, β ≈ 1,2–1,4. 2. yarı işlem sapması %6,48 -> %4,7–4,9; GÜNLÜK toplam
  sapması 21,8 -> 8,0–9,8 puan (düşüş %55–63; yalnız 5 gün — küçük örnek). Ortalama değişmiyor (−0,18 -> −0,02 / −0,22).
  LAB 'canli' n6852: R² 0,46–0,50, işlem sapması %2,89 -> %1,94–2,03; günlük toplam sapması bağımsızlık varsayımının 2,0 katı
  (işlemler birlikte kazanıp kaybediyor -> risk.py'deki işlem başı GA iyimser dar). Seçili gölge (23 Kas+ etiket) n40: yetersiz.
- Yön: gerçek masa long n66 −10,85 $ / short n87 +10,46 $ (kontrol_kal_masa) — sonuç seçimden çok net yönden geliyor.
- Kanıt süresi (hesap, ölçüm değil): beklenti gerçekten +%0,24 / işlem ise günde ~10 gerçek işlemle ham ≈ 170–280 gün, piyasadan
  arındırılmış ≈ 55–150 gün; seçili gölgelerin hepsi (günde ~40–100) arındırılmış sayılırsa ≈ 2–4 hafta.
- Net sınırı: 9 günde 109 gerçek açılışa karşı 98 `net_siniri` atlaması (+ 29 secim_siniri).
- ÖNERİ (kullanıcı kararı, UYGULANMADI): (1) kanıt kapısı kaldıraçta piyasadan arındırılmış sonuçla ve seçili 'canli' gölgeleriyle
  de beslensin (önce yalnız GÖSTERİM: /api/saglik risk yanında 'alfa' satırı); (2) net yön BTC/ETH karşı pozisyonuyla dengelenip
  net sınırı gevşetilsin — önce lab kolu olarak. Kâr iddiası yok: ikisi de ortalamayı değil gürültüyü ve kanıt hızını değiştirir.

## 24 Kas 21:30 — piyasadan arındırılmış kanıt satırı: /api/saglik -> risk.alfa (kullanıcı: "Evet, ekle"; YALNIZ GÖSTERİM)

- `bekci.alfa_karnesi` (+ `gun_kumeli_ga`, `_mum_fiyat_b`, `_hl_mumlar_tum`): risk karnesiyle aynı gerçek kaldıraç kopya işlemleri
  (dönem, mod, elle hariç; BTC ve '#', '@', ':' coinleri hariç) kaldıraçsız ham = pnl ÷ notional, alfa = ham − yön × BTC getirisi
  (15 dk mum, mum içi doğrusal, β = 1 sabit — veriden uydurulmaz). GA GÜN kümeli bootstrap (en az 5 gün; tohum sabit). Ayrıca
  seçili trader'ların 'canli' gölgeleri (sonuc ÷ kaldıraç, ±%50 kırpık; etiket 23 Kas'tan beri).
- `Bekci.alfa()` saatlik bekçi turunda (iş parçacığı, salt okunur bağlantı; HL'ye 1 mum isteği) -> `risk.alfa` + meta `risk_alfa`
  (yeniden başlatmada son değer okunur; ilk hesap açılıştan 15 dk sonra). `Risk.ozet()` 'alfa' alanını EKLER; karne / çarpan /
  düzey / Telegram satırları aynı (testte doğrulandı).
- İlk değer (kuru deneme 21:25): gerçek n99 / 10 gün ham −%0,11, alfa −%0,16, gün kümeli GA [−%0,87; +%0,50] (kaldıraçsız; risk
  karnesinin teminat GA'sı −2,2..+1,9 ≈ kaldıraçsız ±1,03 -> aralık ~üçte bir dar); seçili gölge n41 / 2 gün alfa −%0,02 (GA için
  5 gün gerekir). Kanıt yok; aralık sıfırı kapsıyor.
- DÜZELTME (önceki notuma): "piyasadan arındırılmış ölçü hiç yoktu" DEĞİL — bekçinin seçim karnesinde 11 Kas'tan beri 'piyasasız'
  (yön dengeli + BTC'den arındırılmış ± 1 std. hata) var ve panelde görünüyor. Yeni olan: gün kümeli GA, gölgelerin katılması,
  risk özetiyle yan yana gösterim ve kanıt süresi hesabı.
- tests/test_24kas_alfa.py (28). Testler 79 dosya, 1650.

## 24 Kas 21:57 — net yön dengeleme LAB kolu + "spotta çok az işlem, kârlı işlem yok mu" (kullanıcı)

- Alfa satırı canlıda doğrulandı (motor 21:34 yeni kodla): /api/saglik risk.alfa gerçek n100 / 10 gün alfa −%0,13, gün kümeli GA
  [−%0,84; +%0,57]; seçili gölge n43 / 2 gün (GA için 5 gün gerekir).
- YENİ `etre2/kaldirac/korunma_lab.py` (KÂĞIT; gerçek emir yok, kasa / boy / karar aynı): dakikada bir ana masanın açık
  pozisyonlarının net dolar yönü (Σ yön × kalan × fiyat) hesaplanır; hedef karşı BTC pozisyonu = −β × net; fark eşiği (11 $ ≈ borsa
  en küçük emri) aşınca fark kadar işlem; masa boşalınca kırıntı kapanır. Maliyet: taker + yarım makas, saat başı BTC funding.
  Ayar (ayar.py + kural kitabı): kaldirac.korunma_lab True, korunma_lab_beta 1,0, korunma_lab_esik_usd 11. Durum meta
  'kal_korunma_lab'; seri yeni tablo `korunma_lab` (5 dk'da bir + her işlemde; SEMA, açılışta kendiliğinden oluşur).
  Motor döngüsü 'kal_korunma' 60 sn. Mod değişirse (sim <-> gerçek) ölçüm baştan.
- Değerlendirme `araclar/olcum_piyasa_pay.py` bölüm C. ÖLÇÜT (veri birikmeden yazıldı): en az 14 gün; günlük kasa değişiminin
  sapması en az %30 düşer VE karşı pozisyon maliyeti (ücret + funding) masa işlem ücretlerinin yarısını aşmaz -> gerçek dengeleme
  ve net sınırının gevşetilmesi ÖNERİLİR. Karşı pozisyonun K/Z'si ölçüt değil (beklentisi ≈ −maliyet).
- SPOT (ölçüm, kural DEĞİŞMEDİ): gerçek dönemde günde 2–13, ortalama ~6 açılış; 58 kapanışın 21'i kârlı (+0,614 SOL; en iyiler
  dreams +%59, mihao +%58, PIPI +%48, CLAUDIA +%46, GTA6 +%45, BUTTCOIN +%45), 37'si zararda (−0,735 SOL). Son 24 sa ≥3000 $ alım
  243 sinyal -> 5 açılış: ilk_alim_degil 102, dusuk_puan 43, dusen_trend 34, genc_havuz 24, dusuk_likidite 18, yuksek_likidite 13.
  9 günde 2.611 sinyal -> 59 açılış (ilk_alim_degil 1.194, dusuk_puan 466, acik_var 225, dusen_trend 204). Süzgeçlerin her biri
  ölçümle kondu (elenen kümeler gerçek teklifte eksi); gevşetme için yeni kanıt yok.
- Testler: tests/test_24kas_korunma.py (36). Toplu koşu 80 dosya; test_v3_sahipsiz.py zamanlamaya bağlı (toplu koşuda ve tek
  başına 2 denemenin 1'inde "sel yinelemede durdu (3044, tolerans dahil)"; bu değişiklikle ilgisiz websocket testi) — AÇIK.

## 25 Kas 21:50 — akşam kontrolü, HL bağlantı hatasında yeniden deneme, YÖN DENGESİ ölçümü (kural DEĞİŞMEDİ)

- **Akşam kontrolü (21:31)**: mutabakat tamam (spot fark +0,017 SOL, kaldıraç −0,05 $; 7 HL pozisyonu borsa = defter), ERROR 0,
  takılı iş yok. Gerçek dönem spot n61 −0,1001 SOL (pencerede 3 işlem +0,0205), kaldıraç n115 −1,21 $ (pencerede 14 işlem −0,73 $;
  MON short stop −%30,9 teminat). Kaynağa göre spot: akis n21 +%4,2 · zincir-ws n36 −%2,7 · zincir-pump n4 −%16,7 (kapalı).
  Dünkü değişiklikler canlıda: 'pump_kaynak' 2 atlama; hızlı stop düzeltmesinden beri yanlış 'stop' yok; sure_stop_yok kolu doluyor.
- **DÜZELTME** `hl/borsa.py`: 25 Kas'ta 19 gerçek kaldıraç girişinin 5'i (BIGTIME, kLUNC, MOODENG, TRX, AAVE) ConnectError /
  ReadError ile 'iptal' oldu — hata girişin İLK borsa isteğinde (kaldıraç ayarı) çıkıyordu; ikisi saniyeler sonra başka sinyalle
  açıldı, diğerlerinin ikizleri +%16 / ... kapandı (kaçan kazanç). Artık (1) `kaldirac_ayarla` taşıma hatasında yeni nonce ile en çok
  2 kez yeniden denenir (yinelenebilir istek), (2) `piyasa` yalnız bağlantı HİÇ kurulamadıysa (ConnectError / ConnectTimeout) bir kez
  yeniden denenir; bağlantı kurulduktan sonraki hatalar (ReadError, zaman aşımı, 5xx) yeniden denenmez -> 'belirsiz' (çift emir yok).
  Test: test_24kas_bosluklar.py (+4). Motor 21:46 yeni kodla. Toplam 80 dosya, 1690 test.
- **YÖN DENGESİ** (kullanıcı: "hem short hem long olmak zorunda mı, sınırlar bozuyor mu, hepsi short / long olsa?") — yeni
  `araclar/olcum_yon_dengesi.py` (salt okunur; canlı seçimle ileri test 14 gün, canlı çıkış kuralı, sonra masa benzetimi: coin başına
  tek, en çok 15 pozisyon, yön kuralı değişken). Dönemde BTC −%19,9. Aday 1242 (long 399, short 843). Kaldıraçsız, puan = yüzde toplamı.
  - Yönün kendisi: long ham −%0,69 / short ham +%0,70 (tamamı piyasa). BTC'den arındırılmış: long +%0,39 (yarılar +0,76 / +0,05),
    short +%0,00 (−0,10 / +0,09).
  - Masa (ham): net ≤1 +64 · ≤2 −13 · ≤4 [CANLI] −23 · ≤6 +11 · ≤8 +117 · sınırsız +126 · yalnız LONG −161 · yalnız SHORT +247.
    Hepsinde gün kümeli GA sıfırı kapsıyor; net sınırlarında iki yarı ters işaretli (H1 −, H2 +).
  - Masa (arındırılmış): ≤4 −25 · ≤8 +58 · sınırsız +16 · yalnız LONG +83 (yarılar +0,42 / +0,42) · yalnız SHORT −26.
  - Atlamalar (canlı kural): net sınırı 129, yer yok 414, coin zaten açık 414 -> asıl kısıt pozisyon sayısı ve coin tekrarı.
  - Okuma: sınır teknik bir zorunluluk değil, risk kuralı. Bu 14 günde sınırı kaldırmak / yalnız short ham olarak daha iyiydi çünkü
    piyasa %20 düştü ve trader'lar short ağırlıklıydı; piyasa çıkarılınca fark gürültü içinde. Yalnız long −161 (düşen piyasada), yalnız
    short yükselen piyasada aynı şekilde eksi yazar. Ön kayıtlı `kal_net_siniri` deneyi de KALDI (test +%0,40 vs −%0,62, GA alt < 0).
  - Tek tutarlı işaret: seçilenlerin LONG'ları piyasaya göre iki yarıda da artı (+%0,42) -> kenar piyasadan arındırılmış kısımda;
    bunu paraya çevirmenin yolu yön bahsi değil, net yönü BTC ile dengelemek (korunma lab kolu, 24 Kas; ölçütü 14 gün).
  - KARAR: kural değişmedi (secim_net 4). Öneri: korunma lab ölçütü dolana kadar bekle; istenirse 4 -> 8 kullanıcı kararı.
- Açık: motor özel belleği 1,64 GB (python nesneleri 38 MB; yerel); olay döngüsü takılmaları 61× medyan 1,2 sn (zararsız düzey).

## 25 Kas 22:00 — kaldıraç net yön sınırı 4 -> 8 (kullanıcı: "8'e çıkar")

- Ayar: `kaldirac.secim_net` 4 -> **8** (panel API, komut #62; sıcak yüklendi). |long − short| artık 8'i aşacaksa girilmez.
- Dayanak (21:50 kaydı, olcum_yon_dengesi.py, 14 gün, BTC −%19,9): net ≤4 −23 puan, ≤8 +117 (ham); arındırılmış −25 / +58. GA'lar
  sıfırı kapsıyor, iki yarı ters işaretli -> KANIT DEĞİL, kullanıcı tercihi; benim önerim 4'te kalmaktı. Beklenen yan etki: günlük
  dalgalanma ~%25 artar (benzetimde günlük sapma 25,1 -> 31,4), masa trader'ların ortak yönüne daha çok yaslanır.
- İzleme / geri alma ölçütü: 22:00 sonrası açılan gerçek işlemlerde, açılış anında |net| > 4 olanlar (eski kuralda atlanacaklar) en az
  40 işlem / 15 coin birikince ortalaması < 0 ve GA üst < 0 ise 4'e dönülür. Devre kesici (%10 düşüşte boy yarılanır) aynen yürürlükte.

## 25 Kas 22:40 — "spot eskiden çok işlem ve çok x yakalıyordu, bozuldu" (kullanıcı): ölçüm + bant üstü gölge kolu (kural DEĞİŞMEDİ)

Yeni `araclar/olcum_spot_firsat.py` (salt okunur). Bulgular:
- **İşlem sayısı tasarım gereği düştü**: ana masa 21 Eki haftası 304 işlem (günde 43; ≥+%50: 24, ≥2x: 5) ama ort −%4,6 (sim, okunan
  fiyat); 28 Eki 197 (ort −%1,6); 4 Kas 50; 11 Kas 67; 18 Kas 42 (günde 6; ≥+%50: 2). Çok x'li yakalamalar vardı, ortalama eksiydi.
- **Piyasa büyük kazancı hâlâ üretiyor**: kural büyüklüğündeki gölgelerde (ana kol, okunan fiyat) 18 Kas haftası ≥+%50: 43, ≥2x: 18
  (6 haftanın en yükseği). Ama 43'ün 40'ı elenen kümede; son 14 günün 54 büyük kazancının 44'ü 'genç havuz' (<7 gün) süzgecinde.
- **Okunan fiyat yanıltıyor**: aynı genç havuz kümesi gerçek teklifle (kopya kolu, bant içi) n61 ort −%19,5, büyük kazanç 0.
  Neden: bu tokenlerde fiyat saniyeler içinde kaçıyor; %3 bandının içinde alınabilenler kaçMAYANLAR (zarar edenler).
- **Asıl soru (ölçülmemişti)**: fiyat kaçarken yine de o tekliften alsaydık? Dolaylı hesap (ana kol sonucu, giriş gerçek teklif
  fiyatına çevrilerek; 28 gün): yalnız genç havuz yüzünden elenenlerde teklif ≤+%3 n37 −%16,3 · +%3–10 n11 −%18,6 · +%10–25 n20
  −%6,0 · **+%25–60 n65 / 25 token +%21,5** (yarılar +17,4 / +25,4; ≥+%50: 30, ≥2x: 11; token kümeli GA [−15, +57]). 1 günden genç
  havuzda aynı kova n63 +%23,0; 1–7 günlük havuzlar her kovada eksi (n24 −%21,8). Yürürlükteki kümede (havuz ≥7 gün) bant üstü
  kovalar anlamlı değil (+%3–10 n67 +%3,8; +%10–25 n51 −%4,0).
  Uyarı: dolaylı hesap (çıkışlar ana kolun yolundan), tek 14 günlük pencere, 25 token, GA sıfırı kapsıyor -> KANIT DEĞİL.
- **Yapılan (ölçüm)**: lab'a `kopyab` kolu — gerçek teklif bandın ÜSTÜNDEYKEN de o tekliften giren ikiz (bant içinde 'kopya' ile
  aynı olduğundan yalnız bant üstünde açılır). Ön kayıt `genc_momentum` (deney.py): havuz <1 gün, likidite ≤1 M, kalabalık <30,
  teklif > +%25 -> en az 60 gölge / 20 token, ort > 0 ve GA alt > 0 ise pilot boyla ayrı giriş kuralı ÖNERİLİR.
  `deney.degerlendir` kol başına tek taramaya indirildi (4 dk -> 85 sn; sonuçlar aynı).
- Ana masa kuralı değişmedi (genç havuz süzgeci ve %3 bandı yürürlükte). Test: 80 dosya, 1696.

## 25 Kas 23:05 — genç havuz girişi ELDEKİ VERİYLE doğrudan oynatıldı (kullanıcı: "tüm veri elimizde, neden bekliyoruz"; kural DEĞİŞMEDİ)

- Yeni `araclar/olcum_genc_momentum.py`: giriş = kayıtlı gerçek Jupiter teklifi, çıkış = yürürlükteki kural dakika mumlarında
  (önce mumun düşüğü), trader satışı dahil, gidiş-dönüş maliyet %3, token başına tek pozisyon. Doğrulama: bant içi 40 gölgede
  oynatma −%10,3 ↔ lab kopya −%8,3 (oynatma ~2 puan kötümser).
- SINIR: 926 adayın yalnız 93'ü oynatılabiliyor (dakika mumu olan); havuz yaşı alanı fiilen 23 Kas'tan beri dolu -> genç havuz için
  eldeki veri 3 GÜN. "Tüm veri elimizde" bu soru için doğru değil.
- Havuz < 1 gün, masa gibi: n10 / 8 token ort +%9,9, en iyi 3 hariç −%42; 4 kazanç (+%90, +%92, +%117, +%185; hepsi zirve çıkışı,
  0,5–0,8 sa) ↔ 6 kayıp (−%34 ile −%100). %40 stop KORUMUYOR: fiyat bir dakika içinde stopun altına iniyor (−%78, −%91, −%100).
  Dünkü dolaylı tahmin (+%21,5, n65) aynı tokenlerdeki tekrarlı gölgelerden ve stopsuz varsayımdan şişmişti.
- Okuma: bu bir piyango dağılımı — beklenti belirsiz, sonuç 2–3 işleme bağlı. Gölge ölçümü (okunan fiyatla çıkış) tam da zayıf
  olduğu yerde (stopun delinmesi, rug) kör; en doğru ölçüm küçük boylu GERÇEK pilot. Kullanıcı kararı bekliyor.
- Aktif gölge kolları: spot 9 (ana, kopya, kopyab, stop30, dip3, dipq, tp_erken, sure_yok, sure_stop_yok), kaldıraç 7. Cevabı alınmış,
  kaldırılabilecekler: spot stop30 (%40 daha iyi çıktı), dip3 / dipq (kural çıkmadı), sure_yok (yerini sure_stop_yok aldı).

## 25 Kas 23:15 — GENÇ HAVUZ PİLOTU canlıda (kullanıcı: "Evet, dene")

- Ayar `spot.genc_pilot` **True** (panel API, komut #63). Kod: `spot/masa._genc_pilot` + `_fiyatla_ac` pilot bandı.
- Kural: diğer bütün süzgeçleri geçen alımda havuz < 24 sa ise (eskiden 'genc_havuz' ile atlanıyordu) VE gerçek teklif trader fiyatının
  +%10 ile +%100 arası üstündeyse girilir. Bant içinde (≤ +%10) alınabilen genç havuz tokeni yine atlanır (ölçümde belirgin
  zararda: gerçek teklif kolu n61 −%19,5). Trader fiyatı bilinmeyen (fiyatsız akış) sinyalde pilot yok. Güvenlik, satılabilirlik
  (gidiş-dönüş), fiyat etkisi, kalabalık, puan, trend, likidite denetimleri aynen geçerli. 1–7 günlük havuzlar pilot DEĞİL.
- Boy: normalin çeyreği (`genc_pilot_boy_kat` 0,25 ≈ 0,03 SOL); aynı anda en çok 2 pilot pozisyonu ('pilot_dolu'). Çıkış kuralları
  ana masayla aynı (stop %40 — bu tokenlerde stop delinebilir, kayıp boyla sınırlı).
- Kendiliğinden durur: 30 kapanış ya da net ≤ −0,25 SOL ('pilot_bitti' + önem 3 olay, Telegram'a gider). Sonra karar: ortalama ve
  en iyi 3 hariç ortalama artıdaysa normal boya çıkarma önerilir; değilse kapatılır.
- Ölçüm ayrımı: pilot pozisyonları durum_json oz.pilot='genc' ile işaretli, sinyal karar_neden 'genc_pilot'; risk kanıt karnesine
  GİRMEZ (uç sonuçlar spot karnesini bozmasın), akşam kontrolünde ayrı satır. Dayanak ve sınırları: 23:05 kaydı (n10, 3 gün).
- Diğer ayarlar (varsayılan, ayar.py): genc_pilot_maks_yas_sa 24, _maks_acik 2, _maks_islem 30, _maks_zarar 0,25,
  _min_fark_pct 10, _bant_ust_pct 100. Test: tests/test_24kas_bosluklar2.py genc_pilot (12). Toplam 80 dosya, 1708.

## 26 Kas 00:30 — genel kontrol: Telegram olay sorgusu tam tablo tarıyordu (DÜZELTME) + 1 M $ likidite sınırı yeniden ölçüldü (kural DEĞİŞMEDİ)
- Kontrol: iki masa ISLEM_SERBEST, kanıt pilot (×0,5), ERROR yok, hesap↔defter mutabakatı 2,5 gündür temiz. 25 Kas'taki 6 başarısız
  kaldıraç girişi (ConnectError/ReadError) 21:46 yeniden başlatmasından önceydi; kaldirac_ayarla yeniden denemesi o andan beri canlı, yeni hata yok.
- **DÜZELTME** `telegram/bot.py` _olaylar: `SELECT * FROM olay WHERE tg=0 AND id>? AND tur IN (...) ORDER BY id LIMIT 10` planlayıcıda
  birincil anahtar aralığını seçiyordu; tg_taban sıfırlamadan beri 1 -> her 3 sn'de BÜTÜN olay tablosu (56 bin satır) taranıyordu
  (bekleyen tg=0 olayların hepsi atla/kadro, eşleşme yok). Son başlangıçtan beri en uzun takılmalar bu sorguydu (8,3 / 7,3 / 5,0 sn).
  Artık `INDEXED BY ix_olay_tg_tur` (tg, tur, id): soğuk önbellekte 180 ms -> 1 ms, sonuç aynı (tg=1 geçmişiyle karşılaştırıldı).
- Kalan takılma: dakikada bir ~1,2–1,5 sn (lab izle turları: 1318 kaldıraç + 506 spot açık gölge satırı, olay döngüsünde). Döngü
  içine bekleme eklemek 10 Kas'ta kapatılan bayat satır yarışını geri getirir -> dokunulmadı; ayrı iş.
- 1 M $ likidite sınırı (19 Kas) `araclar/olcum_likidite.py` ile yeniden (lab 29 Eki–25 Kas, ≥3000 $): masa kümesinde 1 M $+ n114 ort
  −%1,19 GA [−2,5, −0,5], iki yarı −0,2 / −3,5 (15 token); 250 bin–1 M $ n143 +%1,57 (en iyi bant). Tüm trader'larda 1 M $+ n251 −%2,0
  GA [−3,8, −1,0]. Eski ana masa (30 Eki–15 Kas) 1 M $+ n50 +%0,31 GA [−0,5, +1,7] (nötr). Sonuç: sınır doğru, etkisi küçük (bu
  tokenlerde hareket ±%1 civarı, maliyet yiyor). Kayıt sonrası deney (lik_1m_ustu) n3 — bağımsız doğrulama henüz yok.
- Aday (UYGULANMADI): alt sınırı 30k -> 250k. Lab masa kümesi ≥250k +%0,35 vs ≥30k −%0,93 ama ilk yarıda fark yok (+2,9 / +2,8),
  eski ana masada tersi (−0,30 vs +0,28) -> iki yarı/iki kaynak tutarsız. 100–250k bandı tüm trader'larda GA [−9,0, −0,3] iki yarı eksi.
  Testler 80 dosya, 1708.

## 27 Kas 00:40 — akşam kontrolü: GENÇ HAVUZ PİLOTU gerçekte hiç açılamıyordu (DÜZELTME; kural DEĞİŞMEDİ)

- **Akşam kontrolü (00:39)**: mutabakat temiz (spot fark +0,0227 SOL, kaldıraç −0,02 $; 13 HL pozisyonu borsa = defter), ERROR 0,
  kasa serisinde boşluk yok, Telegram 5 dk önce gönderdi. Gerçek dönem spot n65 −0,1207 SOL (pencerede 4 kapanış −0,0206), kaldıraç
  n129 +0,50 $ (pencerede 14 kapanış +1,71 $). İki masa pilot ×0,5, ISLEM_SERBEST. Telegram olay sorgusu düzeltmesi canlı (eski
  biçimli yavaş sorgu uyarısı son 26 Kas 00:22, 00:27 yeniden başlatmasından önce).
- **HATA**: `spot/masa._ac` gerçek modda yürütücüye giden en az çıktıyı (min_cikis) HER ZAMAN `spot.bant_ust_pct` (+%3) tavanından
  hesaplıyordu. Pilot girişi yalnız teklif trader fiyatının +%10 üstündeyse açıldığı için yürütücünün ikinci teklifi bu sınırı asla
  karşılayamıyordu -> 25 Kas 23:15'ten beri 5/5 pilot alımı "gönderilecek teklif bandı aştı" ile iptal (MONEY ×3, KOMARI, TURKEY;
  çeyrek boy 0,0306 SOL, fark +%22..+%32). Sim bu satırdan geçmediği için test yakalamadı. İptaller sinyalde 'bant_ust' yazıldı,
  pozisyona oz.pilot işlenmedi -> pilotun 30 işlem / −0,25 SOL sayaçları hiç ilerlemedi (pilot sessizce sonsuza dek "açık" kalırdı).
- **DÜZELTME**: pilot sinyalinde tavan `spot.genc_pilot_bant_ust_pct` (+%100; `_fiyatla_ac` ile aynı), diğerlerinde +%3 aynen.
  Test: tests/test_24kas_bosluklar2.py genc_pilot_gercek (sahte yürütücü min_cikis'i yakalar; pilot +%100, normal +%3). Toplam 80 dosya, 1711 test; motor 00:44 yeni kodla.
- **Kaçan pilot işlemlerinin gölgesi** (lab kopyab = gerçek tekliften giren ikiz): MONEY −%54,6, MONEY −%36,1, KOMARI −%89,6,
  TURKEY +%58,2 (bir MONEY ikizi yok). Ort −%30,5; stop %40 iki kez delindi. Hata bu 4 işlemde parayı korudu (≈ −0,037 SOL).
  Gerçek pilot n hâlâ 0; karar kullanıcıda (pilot sınırları aynen: 2 açık, 30 kapanış ya da −0,25 SOL'de durur).
- Not (kural değil): spot zincir ↔ defter farkı +0,0227 SOL, 65 kapanışta işlem başı ~0,00035 SOL; 64 kira iadesi işlemi zincirde,
  kapanan kira toplamı 0,0991 SOL. Fark zincir lehine (defter tutucu tarafta); ücret tahmininin fazla yazılması olası, ayrıca bakılacak.
- Not: motor özel belleği 1,64 -> 1,70 GB. 15 Kas'tan beri kod commit edilmedi (bekçi uyarısı sürüyor).


## 27 Kas 01:19 — genç havuz pilotu KAPATILDI (kullanıcı: "Pilotu kapat")

- Ayar `spot.genc_pilot` **False** (panel API, komut #64; sıcak yüklendi). Genç havuz (< 7 gün) tokenleri yine 'genc_havuz' ile atlanır.
- Dayanak: gerçekte hiç pilot işlemi olmadı (00:40 kaydındaki bant hatası); kaçan 4 pilot alımının gerçek teklif ikizleri ort −%30,5
  (−54,6 / −36,1 / −89,6 / +58,2), stop %40 iki kez delindi. Bant düzeltmesi kodda kalıyor (yeniden açılırsa gerçek yol doğru çalışır).
- Ölçüm sürer: lab kopyab kolu ve ön kayıtlı `genc_momentum` deneyi gölgede dolmaya devam eder.


## 27 Kas 01:30 — "kârlı işlem sayısını artırmak, sistemi iyileştirmek" (kullanıcı) + Neon derin incelemesi (kod / kural DEĞİŞMEDİ)

- Claude ölçümü: veri/dis_goz/claude_20261127_oneri.md (Neon'dan önce yazıldı). Neon: veri/dis_goz/derin_20261127_0120/cevap_*.md
  (sorular veri/dis_goz/sorular_20261127.md, 10 soru, 2 tur).
- **Spot 12 sa trend üst sınırı ADAYI**: girişte 12 sa değişimi ≥ %10 olan tokenler — gerçek n34 (%10–50 n22 −%7,0, %50+ n12 −%4,9; iki
  yarı eksi) ↔ < %10 n15 +%4,2; lab gerçek teklif kolu (kırpık) 10+ kovaları n3139 hepsi GA < 0, iki yarı eksi; masa benzeri (≥3000 $,
  puan ≥45) 10+ n87 / 23 token −%5,4 (−5,7 / −5,1) GA [−10,0, −0,6]. 0–10 kovası artıda değil (−%0,9 / −%2,1) -> zarar keser, kâr
  üretmez; işlem sayısı ~2/3 düşer. Neon'un d5 ≥ +%15 sıçrama bulgusu aynı yönde (n34, küçük). UYGULANMADI, kullanıcı kararı.
- **Kaldıraç maliyeti**: n129 brüt +2,18 $, ücret 1,575 $ (brütün %72'si), net +0,50 $. Emirler yalnız IOC (taker %0,045; hl/borsa.py:160).
  Maker (ALO) giriş denemesi aday — dolmama / ters seçim riski ölçülmeli.
- Kaldıraç çıkış: stop n14 −20,5 $ ↔ trader_kapatti / azaltti / maks_sure +20,9 $. Stop genişliği 23–24 Kas'ta ölçüldü, yeni kanıt yok.
- Neon doğrulaması: DOĞRU — kaldirac/masa.py _azalt bek_az'ı _kapat'tan ÖNCE sıfırlıyor (azaltma başarısızsa bekleyen azaltma kaybolur);
  lab kaldıraç stop30 = ana, canli15 = canli (eşli fark 0,00; ölü kol). DOĞRU ama tasarım: spot lab x USD fiyat oranı, masa SOL birimi.
  KISMEN: akis sinyalleri çoğunlukla fiyatsız -> kopya kolu ölçemiyor (gerçek spotun %38'i lab'da kör). KATILMADIM: seçim penceresi
  14 -> 21 g (+698 vs +600, GA'lar örtüşüyor; 24 Kas'ta görülüp 14 g bırakıldı) — yeni kanıt değil.


## 27 Kas 02:00 — spot FIRLAMIŞ TOKEN sınırı + kaldıraç bek_az düzeltmesi + ölü kaldıraç gölge kolları (kullanıcı: "Trend sınırı + hatalar")

- **KURAL (spot giriş)**: yeni `spot.trend_maks_pct` (ayar.py, varsayılan 0 = kapalı; canlı **10**, panel komut #65). Girişte token 12 sa'te
  ≥ %10 yükseldiyse 'yukselen_trend' ile atlanır; trend bilinmiyorsa geçer. Bekçi kural karnesi (suzgec_fn) aynı sınırı uygular; panel
  etiketi canli.js. Dayanak: 01:30 kaydı (gerçek n34 iki yarı eksi; lab 10+ kovaları GA < 0; masa benzeri n87 −%5,4). Beklenen: spot işlem
  sayısı ~2/3 düşer; %10 altı kanıtlı artı DEĞİL (zarar keser).
  İzleme / geri alma ölçütü: 'yukselen_trend' ile atlanan sinyallerin lab gerçek teklif ikizleri en az 60 gölge / 20 token birikince
  ortalaması > 0 ve iki yarı artıysa sınır kaldırılır.
- **DÜZELTME** `kaldirac/masa._azalt`: bek_az (biriken azaltma) kapatmadan önce sıfırlanıyordu; emir dolmazsa / hata verirse azaltma
  kayboluyor, pozisyon trader'ınkinden büyük kalıyordu (Neon S7). Artık kapatmadan sonra bakılır (`_bek_az_sonra`, finally): kalan
  düşmediyse bek_az = hedef korunur + uyarı; düştüyse sıfırlanır.
- **Lab**: KAL_AKTIF_KOLLAR'dan 'stop30' (= ana) ve 'canli15' (= canli) çıkarıldı (21 g eşli fark 0,00); tanımlar eski satırlar için duruyor.
- Test: tests/test_27kas_trend_bekaz.py (12). Toplam 81 dosya, 1723. Motor 01:59 yeni kodla.


## 27 Kas 02:20 — kaldıraç maker (limit) giriş denemesi BIRAKILDI (kullanıcı: "Hayır, bırak"; kod DEĞİŞMEDİ)

- 01:30 kaydındaki "net ~3x" tahmini iki tarafın da maker olmasını varsayıyordu (fazla iyimser). Yeniden hesap (11,2 gün, n130, toplam
  notional 1770 $): yalnız giriş maker ~0,53 $ (günde ~0,05 $, işlem başı ~0,004 $); iki taraf ~1,06 $. Bekleme sırasında 10 baz puan
  aleyhe kayma işlem başı ~0,014 $ (tasarrufun ~3 katı) ve limit emir ters seçimle dolar -> beklenti belirsiz / eksi; ayırt etmek 100+ giriş ister.
- Yeni gerçek para riski (sahipsiz bekleyen emir, bekleme sırasındaki yarışlar) kazanca değmez. Yeniden açılırsa gerekenler: cloid'i
  göndermeden önce deftere yaz, her hatada cancelByCloid, açılışta açık emir taraması, dolmayan kısımda IOC'den önce bant denetimi,
  sahte borsayla gerçek dal testleri; HL emir biçimi (Alo, cloid, orderStatus) resmi belgeden doğrulanmalı.


## 27 Kas 03:30 — spot "az işlem, kâr yok, hep aynı tokenler" (kullanıcı) + Neon derin incelemesi (kod / kural DEĞİŞMEDİ)

- Claude: veri/dis_goz/claude_20261127_spot.md (Neon'dan önce). Neon: veri/dis_goz/derin_20261127_0228/cevap_*.md (sorular_20261127_spot.md).
- **Aynı tokenler**: 11,2 günde 69 gerçek pozisyon / 30 token / 58 trader. Tekrar trader'dan değil, AYNI TOKENİ FARKLI trader'lar alıyor
  ('ilk_alim_degil' trader başına; token başına yalnız acik_var + tekrar_giris_dk 30 dk). 48 sa pencere: 1. giriş n41 +%1,1 (+0,051 SOL)
  ↔ tekrar n24 / 10 token −%5,7 (yarılar −7,9 / −3,5; −0,172 SOL). Gölge (masa kümesi, gerçek teklif, 21 g): 1. n53 +%1,4 ↔ 2+ n127 −%1,5,
  GA örtüşük -> fark doğrulanmadı ama tekrarın ortalaması iki kaynakta da eksi.
- **Trend sınırıyla etkileşim (gerçek)**: yeni %10 sınırı tekrar girişlerin 18/24'ünü zaten keserdi (n18 −%4,1); sınırı geçen tekrar n6 −%10,6.
  Sınırı geçen İLK girişler n25 +%7,4 (kesilen ilk girişler n16 −%8,8).
- **Az işlem**: 7 g ≥3000 $ 1310 sinyal / 172 token / 480 trader -> 36 açılış (%2,7) / 20 token; ilk_alim_degil %40,6, dusuk_puan %16,1,
  genc_havuz %9,5 ... Neon da doğruladı: 21 g gerçek teklif gölgesinde hiçbir aktif süzgeç artıda işlem elemiyor.
- **Neon iddiaları (kodda kontrol)**:
  * DOĞRU: trader.py:15 IZLENIR 'elendi'yi içeriyor -> havuz modunda elenmiş trader'lar canlıda kopyalanıyor (masa.kopyalar). Gerçek: şu an
    'elendi' durumundaki trader'ların 6 işlemi −0,115 SOL (durum sonradan -> sızıntılı); gölge n26 −%6,1 (yarılar −0,2 / −12,1, zayıf).
  * DOĞRU: motor.py izleme_esitle lab sıralaması yorumla çelişiyor ("kohort önce") — anahtarda `not kopyalanir` kohorttan önce. Uzun kohort
    47 trader, 20'si puan ≥45. Ölçüm altyapısı hatası.
  * DOĞRU ama etkisi küçük: _ilk_mi muafiyeti tek yönlü -> pump_kaynak ile atlanan zincir-pump alımı, aynı alımın akış yedeğini
    'ilk_alim_degil' ile düşürüyor (7 g'de pump_kaynak yalnız 4 ≥3000 $ sinyal).
  * DOĞRU, tasarım: yeni trader ilk kadro turunda 35 puan (puan.yuzdelik bilinmeyene 35) -> dusuk_puan; masa.py yorumu ("puanı olmayan geçer")
    yanıltıcı. Trend m=None ise süzgeç geçer (tasarım; DexScreener d1/d6 yedeği ölçülebilir).
  * KATILMADIM: yurutucu._bant_kayma (MIN_BANT_KAYMA_BPS 30) hata değil, 12 Kas'ta bilerek kondu (zincir alt sınırı bandı korusun).
  * KABUL: Claude'un 'sure_stop_yok −3,6 puan' dayanağı bütün gölgelerden (masa kümesi değil) ve 2,3 günlük koldan -> zayıf; sonuç (süreli
    stop kalsın) değişmiyor.
- **Ortak hüküm**: bu evrende (FOMO / pump-akış memecoin topluluğu, ≥3000 $ alım) kopyalanabilir kenar ya yok ya çok küçük; yürütme temiz
  (giriş kayması +%0,16, ücret %0,08). Kârın yolu süzgeç gevşetmek değil: zarar kanallarını kesmek (tekrar giriş, fırlamış token, elenmiş
  trader) ve trader evrenini değiştirmek (uzun kohort keşfi). Adaylar kullanıcı kararına sunuldu.


## 27 Kas 03:16 — spot: aynı tokene 48 sa soğuma + elenmiş trader kopyalanmaz + kohort WS sırası (kullanıcı: "Üçünü uygula")

- (Not: bir önceki bölümün başlığındaki "03:30" yanlış; doğru saat ~02:50.)
- **KURAL** `spot.tekrar_giris_dk` 30 -> **2880** (48 sa; panel komut #66). Bizim kapanışımızdan sonra aynı tokene 48 sa girilmez. Kod:
  açılışta çıkış zamanları max(4 sa, bekleme) geriye yüklenir; bellekte yoksa defterden (MAX kapanis_ts, ix_poz_varlik_acik) okunur
  (ayar sıcak değişince eski çıkışlar da sayılsın). Atlama nedeni 'tekrar_giris' + "(son çıkış X sa önce)".
  Dayanak: 02:50 kaydı (gerçek tekrar n24 −%5,7 iki yarı eksi; gölge 2+ −%1,5, fark doğrulanmadı). Geri alma ölçütü: 'tekrar_giris' ile
  atlanan sinyallerin lab gerçek teklif ikizleri en az 40 gölge / 15 token birikince ort > 0 ve iki yarı artıysa 30 dk'ya dönülür.
- **KURAL** yeni `spot.kopya_elendi` (varsayılan False): havuz modunda 'elendi' trader'ın ALIMI ana masaya gelmez (satışları ayna olarak
  gelir; lab ölçümü sürer — motor kopyalamayan alımda lab'ı ayrıca çalıştırır). Geri alma ölçütü: elendi alımlarının gölgeleri n ≥ 30 /
  12 token ort > 0 ve iki yarı artı.
- **DÜZELTME** motor.izleme_esitle: lab WS sıralamasında uzun kohort artık kopyalanabilirlikten (puan ≥ 45) ÖNCE (yorumdaki niyet).
- Test: tests/test_27kas_trend_bekaz.py (19). Toplam 81 dosya, 1730. Motor 03:09 yeni kodla; ayar 03:16.


## 27 Kas 03:21 — trader havuzu: uzun keşif ×2, pump-akış keşfi KAPALI (kullanıcı: "Evet, uygula"; kod DEĞİŞMEDİ)

- Ölçüm (7 g, ≥3000 $ alım -> açılış): fomo-akis 461 trader 789 -> 28 · fomo-lider-7d 111 / 378 -> 4 · pump-akis 1047 (haftada 5720 eklendi)
  / 23 -> 0 · uzun-gt 31 / 1 -> 0 · kolscan 4 / 3 -> 0. Gerçek spot işlemlerinin 55/65'i fomo-akis (−0,098 SOL).
- Ayar (panel komut #67): `uzun.gunluk_cuzdan_rpc` 40 -> 80, `uzun.tur_cuzdan` 2 -> 4 (tur 30 dk'da bir; kuyrukta ~320 aday bekliyordu,
  haftada 19 trader eklenebiliyordu). RPC2 kotası %18; tahmini aylık kullanım ~%35–50. `pump_akis.kesif` True -> False (yeni cüzdan
  eklemez; pump akışı izlenen cüzdanlar ve kontrol grubu ölçümü için sürer). Neon: pump-akis ≥3000 $ gölge −%8,15 (n16272).
- Kolscan bulgusu: 581 kayıttan 577'si 'cikarildi' — neden "izleme kapasitesi doldu: en zayıf/hareketsiz" (motor.log 84 kayıt). Kapasiteyi
  pump-akış seli dolduruyordu; yeni Kolscan / uzun kohort trader'ı (puan 35, hareketsiz) ilk çıkarılanlar. Pump keşfi kapandığı için baskı
  azalmalı. İzlenecek: kolscan ve uzun-gt izlenen sayısı 1 hafta sonra. Yetmezse aday iş: bu kaynakları kapasite çıkarmasından korumak.
- Ölçüt (1–2 hafta): uzun-gt + kolscan kaynaklı ≥3000 $ alım sinyali ve açılış sayısı artmalı; gölgeleri (gerçek teklif) en az 60 / 15 token
  birikince ort ve iki yarı -> uzun-gt artıdaysa keşif daha da büyütülür.


## 27 Kas 03:27 — Kolscan / uzun keşif trader'ları kapasite çıkarmasından korunuyor (kullanıcı: "Evet, koru")

- `kadro._kapasite`: kaynağı `lab_spot.koru_kaynak` (varsayılan ["kolscan", "uzun-gt"]) içinde olan, durumu 'izleniyor' trader, izlemeye
  alındıktan ya da geri alındıktan (max(eklenme_ts, durum_ts)) sonra `lab_spot.koru_gun` (14) gün "izleme kapasitesi doldu" ile çıkarılmaz.
  Uzun kohortun mevcut 14 günlük deney koruması (kohort_ts) aynen duruyor. Kaldıraç kadrosunda ayar yok -> değişiklik yok.
- Dayanak: 03:21 kaydı (Kolscan 581 kaydın 577'si kapasiteden atılmıştı; puan 35 + hareketsiz yeni trader ilk çıkarılan).
- İzleme ölçütü (1 hafta): kolscan + uzun-gt izlenen sayısı ve ≥3000 $ alım sinyali artmalı; izle_max 800 dolu kalıp başka kaynakların
  (fomo-akis) gereksiz çıkarılması görülürse koru_gun kısaltılır.
- Test: tests/test_27kas_kaynak_koru.py (7). Toplam 82 dosya, 1737. Motor 03:26 yeni kodla.


## 27 Kas 09:10 — tam denetim (Claude + Neon) ve düzeltmeler (kullanıcı: "soru sorma, düzeltmeleri yap")

- Commit d6acd7e (15–27 Kas, 99 dosya; anahtar taraması temiz, settings.json / veri/ git dışında).
- Neon: veri/dis_goz/derin_20261127_0820/cevap_*.md (15 görev, sorular_20261127_denetim.md). Akşam kontrolü 08:21 (--kaydetme): spot fark
  +0,0227 SOL, kaldıraç −0,01 $, ERROR 0; HL pozisyon karşılaştırması ağ hatasıyla okunamadı.
- **DÜZELTME (benim 27 Kas bek_az değişikliğimin hatası, Neon S5 — doğrulandı)** `kaldirac/masa._bek_az_sonra`: belirsiz kapatmada
  (azalt_bekle) bek_az = hedef yazıyordu; belirsiz_coz emri dolmuş bulunca kalanı düşürüyor ama bek_az kalıyordu -> İKİNCİ AZALTMA.
  Kısmi dolumda kalan pay sıfırlanıyordu. Artık: azalt_bekle varsa ya da tam kapatmada (hedef ≥ 0,999) dokunulmaz; değilse bek_az hedef
  KALAN boydan (once × (1 − hedef)) yeniden hesaplanır. `_azalt_coz` dolmamış bulursa trader azaltmasını bek_az olarak geri yazar.
  `_azalt` pozisyon başı kilitli (eşzamanlı iki azaltma olayı).
- **DÜZELTME (Neon S9, doğrulandı)** `kaldirac/masa.belirsiz_coz`: kurtarılan pozisyon plan bayraklarını (secim / trend / uzlasi_n)
  kaybediyordu -> seçim pozisyonu eski kopya kurallarına (168 sa, teminat stopu, süreli stop) geçiyordu.
- **DÜZELTME (Neon S3/S11)** spot 48 sa soğuma: açılış yüklemesi, defter yedeği ve kapanışta cikis_ts yalnız geçerli moddan (gercek / sim);
  hiç kapanışı olmayan token için negatif önbellek (her sinyalde DB sorgusu yoktu artık).
- **DÜZELTME (Neon S4)** elendi: kopyalanmayan elenmiş trader'ın alımına karar 'atlandi / elendi' yazılır (huni); spot.kopya_elendi
  kapalıyken elenmiş trader WS lab slotu ve büyük alıcı önceliği almaz. Korunan keşif kaynakları (Kolscan, uzun-gt) WS sırasında kohortla
  aynı öncelikte.
- **DÜZELTME (Neon S14)** `spot/masa`: fiyat.ozellik okuma HATASINDA trend / fırlamış token / genç havuz süzgeçleri sessizce atlanıyordu
  (fail-open) -> 'ozellik_hata' ile girilmez + uyarı. (Özelliği olmayan yeni token eskisi gibi geçer.)
- **DÜZELTME (Neon S2)** ölçüm uyumu: deney.py ve olcum.py masa kümesi 27 Kas 01:59'dan sonraki gölgelerde %10+ yükselen tokeni dışlar;
  bekci suz_acik trend_maks_pct'yi sayar.
- **DÜZELTME (Neon S12)** kaldıraç seçimi: 'elendi' trader'lar (dolumları artık güncellenmiyor; kesif.hl_dolum_guncelle onları kapsamıyor)
  seçim hesabına girmez; seçim coin evreninde @ / # coinleri dışlanır (savunma).
- **ALTYAPI (Neon S13)** spot ve kaldıraç lab izle turu (await içermeyen yazım döngüsü) tek db.tx() içinde (yüzlerce tekil commit).
- **KATILMADIM / ETKİSİZ**:
  * spot belirsiz_coz "kilitsiz bekleyen_satis" (S10/S8): pop ile _satis_yaz arasında await yok -> asyncio'da yarış yok.
  * kira eksik yazılıyor (S8): alım tx'i zincirden okundu (pozisyon 325192): yeni hesap 0,00148844 SOL = kayıtlı kira, ücret 8,7e-6 +
    bahşiş 1,5e-5 = kayıtlı ücret. Alım tarafı doğru; +0,0227 SOL farkın kaynağı başka (defter tutucu tarafta). AÇIK.
  * kaldıraç seçim YONLER likidasyonu dışlıyor (S12): 3 günde hl_dolum yönleri Close/Open/Buy/Sell; 'Auto-Deleveraging' 2, likidasyon
    yönü yok -> etkisi ~0.
  * _patlama sayacı açılmayacak sinyalleri de sayıyor (S11): 7 günde 'patlama_freni' 0 -> etkisiz, tasarım (bot freni).
  * yurutucu._bant_kayma (12 Kas güvenlik payı) hata değil.
- AÇIK: risk._dusus çekimleri düşüş sayar (çekim olunca boy yanlış yarılanır); kalabalık (10 dk) toz alımları sayar (ölçülmedi); _azalt_coz
  kalan=0 kenar durumu; genç pilot belirsiz yolunda oz.pilot kaybı (pilot kapalı).
- Testler: test_27kas_trend_bekaz (21; belirsiz / kısmi dolum dahil), test_kaldirac (+secim bayrağı), test_havuz_kopya (sahte fiyata ozellik).
  Toplam 82 dosya, 1740. Motor 09:07 yeni kodla.


## 27 Kas 22:30 — genel değerlendirme (Claude + Neon; kullanıcı: "doğrularımız, yanlışlarımız, kârı artırmak için yapılabilecekler, farklı bakış açıları"; kod / kural DEĞİŞMEDİ)

- Akşam kontrolü 21:40: spot fark +0,0242 SOL, kaldıraç +0,04 $, ERROR 0, kasa serisinde boşluk yok. Gerçek dönem spot n68 −0,1316 SOL,
  kaldıraç n158 +3,58 $ (pencerede 29 kapanış +3,08 $). İki masa pilot ×0,5, KANIT_YOK.
- Claude: veri/dis_goz/claude_20261127_genel.md (Neon'dan önce). Neon: veri/dis_goz/derin_20261127_2143/cevap_*.md (sorular_20261127_genel.md, 12 soru).
- **Ortak hüküm**: spotta (FOMO / pump evreni, ≥3000 $) kopyalanabilir kenar yok (okunan fiyat +%4,2 ↔ gerçek teklif −%3,5); kaldıraçta
  bilinemez — kâr piyasa yönü (risk.alfa gerçek n156 −%0,10, GA −0,72..+0,46; en iyi 1 işlem hariç ort −%0,01).
- **Ölçülen (gerçek, doğrulandı)**: spot sureli_stop n14 −0,370 SOL en büyük zarar kanalı; 68 işlemde 2x gören yok, merdiven hiç çalışmadı;
  trader_satti < 1 sa n13 −%7,2 (11/13 zarar, yarılar −3,8 / −10,2) ↔ ≥ 1 sa n21 +%2,0. akis +%2,9 farkı kırılgan (en iyi hariç +%0,6,
  2. yarı −%2,7). Kaldıraç stop n14 −20,5 $ ↔ diğer çıkışlar +24,1 $; ≥ 24 sa zararı 7 stoptan (−10,88 $), maks_sure n18 +3,99 $ -> süre
  kısaltma desteklenmiyor. Trader sürekliliği zayıf (r +0,27 / ρ +0,17, n15) -> canlı sonuçla hızlı eleme yapılmaz.
- **Süreç eleştirisi (kabul)**: gerçek dönemde spot ~5, kaldıraç ~5 kural rejimi; n68 / n158 tek kural kümesinin karnesi değil. Ön kayıtlı
  deneyler BEKLE / KALDI iken kural alındı (kal_net_siniri KALDI -> net 8). Güç: spot bugünkü hızla (~2 işlem/gün) GA altı > 0 için ~+%6–8
  kenar ister; kaldıraç 30 günde ~+%1,1–1,6 teminat.
- **Neon'dan doğrulanan kod notları**: uzun.py:40 min_tutma_dk 3,0 (uzun kohort hâlâ 3 dk tutanları alıyor); kaldirac/masa.py:285 min_notional
  11 $ küçük boyu yukarı çekiyor (ZEC ort teminat 8,75 $ ↔ diğer 6,90 $; zayıf ×0,25 fiilen uygulanamaz); risk._dusus çekimleri düşüş
  sayıyor (AÇIK, 09:10); bekçi / deney akis-gec kolunu görmüyor (gerçek spotun %38'i).
- **Adaylar (kullanıcı kararı; uygulanmadı)**: (1) kural sürüm etiketi (pozisyona kural_v; karne sürüm başına n), (2) salt okunur ölçümler:
  yön-ayrık HL seçimi, seçim skorunda büzülme, |funding| ≥ 0,0001 süzgeci, spot hızlı çevirici (trader medyan tutuş < 60 dk) süzgeci,
  alım sonrası ileri getiri eğrisi, (3) secim_net 8 -> 4 (Neon önerir; korunma_lab 8 Ara kararına bağlanabilir), (4) uzun kohort min tutuş
  60 dk, (5) ölü lab kollarının kapatılması + kasa.ozet önbelleği. Neon'un "30 gün dondurma" ve "spot USDC" önerileri kullanıcının
  yürürlükteki kararlarıyla çelişir; yalnız görüş olarak kaydedildi.


## 27 Kas 22:40 — beş ölçüm + spot trader evreni (kullanıcı: "Evet, ölç"; "spot işlem sayısı azaldı, kaliteli trader bulmayı ve izlenen sayısını artırmayı çözmeliyiz"; kod / kural DEĞİŞMEDİ)

Yeni araç: araclar/olcum_secim_v2.py (salt okunur, ölçüt önce yazıldı). Diğer ölçümler geçici betiklerle (salt okunur).
- **Kaldıraç seçim v2 (14 g ileri, BTC'siz, 3843 trader)**: TABAN n1261 / 103 trader +%0,096 (H1 +0,32 / H2 −0,07; GA −0,22..+0,35; en iyi 3
  trader hariç −0,08) -> seçimde kanıtlı alfa yok. Yön-ayrık seçim −%0,10 / −%0,20; ÇIKARDIĞI turlar +%0,54 (iki yarı artı) -> RED.
  Karma + yön süzgeci: çıkardığı n243 +%0,68 -> RED (ters). Büzülme K 5/10/20: fark yok -> RED. Katman (ham ortalama): üst 2/3 n832 +%0,31
  (H1 +0,48 / H2 +0,20; en iyi 3 hariç +0,10) ↔ alt 1/3 n429 −%0,33 (H1 +0,04 / H2 −0,63; GA −0,82..+0,02) -> ADAY (alt üçte biri kopyalama
  / yarım boy); ölçüt tam tutmadı (alt 1/3 H1 ≈ 0), işlem sayısını ~%34 keser.
- **Açılış anı 'secili' etiketli canli gölgeler (23 Kas+, sızıntısız)**: secili=1 n330 / 56 coin BTC'siz −%0,32 (H1 −0,71 / H2 +0,08; gün kümeli
  GA −0,74..+0,08) ↔ secili=0 n8421 −%0,09. kesitler.md'deki +%0,62 secili_simdi sızıntısıydı. 4,5 gün; izlenecek.
- **Fonlama**: tüm gölgelerde |f| ≥ 0,0001/sa n218 / 24 coin −%1,11 (iki yarı, GA −1,27..−0,64); SEÇİLİ kümede n76 / 11 coin −%0,30 ↔ nötr
  n213 −%0,12 -> seçili kümede fark yok, kural önerilmedi.
- **Spot trader evreni**: izlenen 1439; pump-akis 792 yuvanın 772'si 7 günde hiç alım yapmadı ya da en büyük alımı < 500 $ (≥3000 $ yalnız
  1 trader). 7 g ≥3000 $ alım: 1212 sinyal / 167 token / 429 trader, 394'ü FOMO uygulaması (fomo-akis 318, lider 81). Huni: ilk_alim_degil 471,
  dusuk_puan 193, genc_havuz 120, dusuk_likidite 111, yuksek_likidite 71, dusen_trend 67 -> 33 açılış. Gerçek teklif gölgesinde hiçbir
  süzgeç artıda işlem elemiyor (dusuk_puan −4,8, dusen_trend −5,6, kalabalik −8,7, genc_havuz −20,6, acik_var −3,5).
- **Uzun keşif**: 1236 ret + 11 geçen (%0,9); retlerin ~1100'ü "ölçülebilir hafta < 4" (ölçüt haftada ≥4 tur ister: az işlem yapan uzun
  tutucu yapısal olarak geçemez; kaynak = öne çıkan havuz alıcıları). Geçen 11'in 6'sı kapasiteden çıkarılmış; uzun kohort 7 g'de 32 alım,
  hepsi < 500 $. Kuyruk 288.
- **Kolscan**: 581 kayıt 22–24 Eki'de eklendi, 543'ü kapasiteden çıkarıldı (27 Kas korumasından önce). 30 g gölge n100 / 27 trader +%4,1 ama
  medyan −%0,6, en iyi 3 hariç +%0,3; kazanç lik < 30 bin $ havuzlarda (n48 +%9,8), masa bandında (30 bin–1 M) n40 −%1,3. 7 g 597 alımın 350'si
  kucuk_alim, yalnız 2'si ≥3000 $.
- **Tutuş süresi süzgeci (Neon S9 / S8 önerisi) RED**: trader'ın önceki alımlarında ≥60 dk tutma oranı / medyan tutuş, gerçek teklif gölgesini
  ayırmıyor — olgun havuz n5449 / ~300 token: uzun %80+ −%2,9, %20–50 −%3,0, medyan < 5 dk −%0,8, 120 dk+ −%3,1; hepsi iki yarıda eksi.
  ≥3000 $ + puan ≥45: uzun %80+ n175 +%0,35 (H1 +5,4 / H2 −4,7). Olgun havuzda her kümede ~−%2..−%3: sinyal bilgisi ~0, ödenen sürtünme.
- **Alım sonrası fiyat eğrisi (3 g dakikalık mum, ≥500 $ alım, token × 30 dk tekil n728 / 164 token; ara fiyat, maliyetsiz)**: alımın kendisi
  fiyatı ort +%9 oynatıyor (−1 -> +1 dk). +1 dk'dan sonra: +5 dk +%1,6, +15 dk +%0,3, +60 dk −%0,0, +6 sa −%2,6. Alım etkisi < +%1 olanlar
  n301 / 75 token: +60 dk +%2,5 (iki yarı artı), +6 sa +%1,4; etki ≥ +%5 olanlar n226 / 116 token: +60 dk −%6,1, +6 sa −%10,6 (iki yarı eksi).
  Ön kayıtlı d5_sicrama deneyiyle aynı yön; 3 günlük veri, kural önerilmedi.
- **Hüküm**: spotta işlem sayısını artırmak mevcut kaynaklarla (FOMO / pump / Kolscan) mümkün ama her ek işlem gölgede −%2..−%5. İzlenen
  sayısı darboğaz değil, bileşim: yuvaların yarısı ölü, keşif kanalı fiilen kapalı. Adaylar (uygulanmadı): ölü pump yuvalarını boşaltmak,
  uzun keşfi v2 (az işlemli tutucuya uygun ölçüt + olgun havuzların büyük alıcıları kaynağı), alım etkisi süzgeci deneyi, kaldıraç alt 1/3.


## 27 Kas 22:50 — spot trader keşfi yeniden kuruldu (uzun-v2) + izleme kapasitesi 2500 -> 1500 (kullanıcı: "Evet, kur")

- **Düzeltme (bir önceki kayıt)**: "ölü yuva" zincir (WS) yuvası değil. Pump akışı tek abonelikle sınırsız cüzdan izler; gerçek hızlı
  izleme 36 oda + 346 aday / lab WS cüzdanıdır ve Kolscan / uzun kohort orada zaten önceliklidir. Pump cüzdanlarının zararı defter
  kapasitesindeydi: canlı `lab_spot.izle_max` 2500 doluydu (pump-akis 785 izleniyor + 859 elendi), her yeni kayıt başkasını çıkartıyordu
  (543 Kolscan böyle atıldı).
- **AYAR** `lab_spot.izle_max` 2500 -> **1500** (panel komut #68). Benzetim: şu an çıkarılabilir 704 trader — 649 pump-akis (342 elendi),
  40 fomo-akis, 15 diğer; ≥1000 $ alım yapan, açık pozisyonu olan, liderlikte görülen, Kolscan / uzun-gt (14 gün) korunur. Kalan pump
  kayıtları 2 günlük yaş korumasından çıktıkça boşalır. Geri alma: `cikarildi` silme değildir; kaynaklar yeniden izlemeye alabilir.
- **KOD `etre2/uzun.py` — uzun-v2** (ölçüt önceden sabit: `SPOT_KRITER_V2`, meta `uzun_kayit_v2`; v1 ölçütü ve kaydı duruyor):
  * v1 hatası: turlar hafta İÇİNDE kuruluyordu (bir hafta alıp sonraki hafta satan tur hiç sayılmıyordu) ve her haftada ≥4 kapanmış tur
    isteniyordu -> uzun tutan / az işlem yapan trader yapısal olarak geçemiyordu (1247 cüzdan, 11 geçen).
  * v2: turlar 6 haftalık pencerenin TAMAMINDAN kurulur, kapandığı haftaya yazılır. Geçme: kapanmış tur ≥ 10, etkin hafta ≥ 3, kârlı hafta
    oranı ≥ %60, en iyi işlem hariç kâr > 0, medyan tutma ≥ 30 dk, medyan alım ≥ 5 SOL, günde ≤ 60 token.
  * Aday kaynağı: OLGUN HAVUZ — son 3 günde izlenen trader'ların ≥1000 $ alım yaptığı, ≥7 günlük, likiditesi 30 bin–2 M $ tokenlerin
    havuzlarında (en çok 8; `uzun.gt_havuz_olgun`) ≥1000 $ (`uzun.gt_olgun_min_usd`) alım yapan cüzdanlar. Kuyruğun BAŞINA girerler; öne
    çıkan havuz alıcıları (eski kaynak) sona. Canlı deneme: 4 havuzdan 60 yeni cüzdan.
  * v1 ile reddedilen cüzdan 14 gün beklemeden yeniden aday olabilir (ret kaydına sürüm yazılır). İzlenen ama v2 ile ölçülmemiş cüzdanlar
    kuyruk boşaldıkça yeniden ölçülür (günde 80). Geçenin param'ına `kohort_surum` yazılır.
- Para yolu, giriş / çıkış kuralı DEĞİŞMEDİ: geçen trader önce lab'da gölgelenir; masaya ancak mevcut kurallarla (≥3000 $ alım, puan ≥45)
  girer. Bu evrenin kârlı çıkacağına dair kanıt YOK (22:40 kaydı: hiçbir kaynak olgun havuzda gerçek teklifte artıda değil).
- **Ölçüt (ön kayıt)**: v2 geçme oranı %3–15 bandında beklenir (< %1 ise ölçüt hâlâ fazla dar, > %25 ise gürültü geçiriyor -> yeniden bak).
  v2 kohortunun gerçek teklif (kopya) gölgeleri en az 60 gölge / 15 token / 8 trader birikince: ort > 0, iki yarı artı, en iyi 3 hariç > 0
  ise bu kohort için alım eşiğini düşürme önerilir; GA üstü < 0 ise kaynak bırakılır.
- Test: tests/test_uzun.py (+13: haftayı aşan tur, küçük alım, hızlı çevirici, az tur, tek işlem kârı, kuyruk sırası, sürüm reddi).
  Toplam 82 dosya, 1754. Motor 22:48 yeni kodla.


## 28 Kas 00:20 — keşif / seçim / ölçüm hattı denetimi + düzeltmeler (kullanıcı: "bu yoldan devam, hem spot hem kaldıraç"; "FOMO liderlik tablolarını takip ediyor muyuz"; "detaylı incele, başka hata da vardır")

Üç bağımsız salt okunur denetim (spot keşif, kaldıraç seçim, lab ölçüm) + veriyle canlılık denetimi. Bulgular kodda / veride doğrulandı.

### Düzeltilen hatalar (hepsi canlıda, motor 00:09)
- **Kaldıraç seçimi — pencere kenarı** (`kaldirac/secim.py`, yeni `pencere_turlari`): dolumlar SQL'de 14 günle kesiliyordu; pencereden ÖNCE
  açılıp içinde kapanan turun açılış dolumu okunmadığı için tur atılıyordu. Atılanlar uzun tutulan kazananlar (802 trader: sayılan 9182 tur
  ort +%0,24 / medyan tutma 3 sa ↔ atılan 528 tur +%1,95 / 131 sa). İleri test araçları turu tam arşivden kuruyordu: 23–24 Kas ölçümleri
  canlıda çalışmayan seçimi ölçmüş. Artık açılış 30 gün geriye aranır, tur kapanışa göre pencereye alınır (pencerede > 20.000 dolumu olan
  cüzdan geriye taranmaz). Canlı sonuç: seçilen 74 -> **86** trader. Tur süresi ~84 sn (önce ~106).
- **HL dolum arşivi — delik bırakan imleç** (`kesif.hl_dolum_guncelle`): başlangıç `MAX(ts_ms)` idi; canlı WS dolumları ve hl_dogrula'nın 7
  günlük dilimi MAX'ı ilerletince aradaki dolumlar hiç istenmiyordu (786 trader'ın 258'inde arşiv < 14 gün). Artık adres başına REST imleci
  (meta `hl_dolum_imlec`); imleci olmayan trader pencere başından yeniden çekilir (tam tur ~7 sa). Sıra yeniden başlatmada kaybolmaz; dolu
  sayfada aynı milisaniyedeki dolumlar atlanmaz; bütün tur hata verirse WARNING.
- **FOMO liderlik keşfi 17 Kas'tan beri ölü** (25 Kas'ta tek tur): `kesif.lider` kredi düşükken / boş yanıtta iz bırakmadan dönüyordu. Artık
  durum + 6 saatte bir uyarı ve olay; `/api/saglik -> fomo.lider / kredi / kredi_tukendi_ts`; eşik ayarı `lab_spot.lider_min_kredi`.
- **FOMO kredi sayacı 0'a kilitleniyordu** (`fomo.py`): kredi yalnız yanıttan öğreniliyor, bütün tüketiciler "kredi < eşik ise istek atma"
  diyordu -> kredi yenilense bile motor yeniden başlayana dek hiçbir istek gitmiyordu. Kredi bilgisi 6 saatte "bilinmiyor"a düşer; bütün
  anahtarlar 401/402 dönerse WARNING. **KÖK NEDEN (AÇIK, kullanıcı): tanımlı 3 FOMO API anahtarının üçü de 402 Payment Required dönüyor**
  (00:17 doğrulandı). Liderlik keşfi, FOMO geçmiş puanı (558 FOMO trader'ın 338'inde hiç yok) ve cüzdan çözme (82 cüzdansız) kredi gelene
  dek çalışmaz.
- `kesif.fomo_gecmis` 402 / 401'de turu keser. `cuzdan_coz`: reddedilen cüzdan bağlamasında `cuzdan_yok` yazılır (aynı trader her tur 2.500
  kredi yakıyordu). `gecmisler`: HTTP hatası "çekildi" diye damgalanmaz. `hl_dogrula` / `hl_lider`: sessiz hata -> WARNING.
- `kadro._kapasite`: geri alınan (durum_neden "yeniden …") trader'a 2 günlük koruma (önce yalnız ilk eklenmeye bakıyordu: 21 günde Kolscan
  geri almalarının 328/411'i < 1 saatte yine çıkarılmıştı).
- Testler: tests/test_27kas_lider_gorunur.py (24), tests/test_27kas_denetim.py (14). Toplam 84 dosya, 1792.

### Ölçümler (kural DEĞİŞMEDİ)
- **FOMO liderlik trader'ları** (30 g gerçek teklif gölgesi, keşif kaynağına göre): fomo-lider-7d n1994 / 709 token / 263 trader ort +%1,1 ama
  +%100 kırpık −%3,7, medyan −%11,5; en çok katkı yapan 5 trader hariç −%0,6; olgun havuzda (7 g+) −%2,5, ≥3000 $ alımda −%1,9. fomo-lider-30d
  n250 −%1,9. Karşılaştırma: fomo-akis −%6,7, pump-akis −%8,2. Trader sürekliliği yok (iki yarıda ≥5 gölgeli 22 trader, ρ −0,19).
  Gerçek masa: fomo-lider-7d kaynaklı 6 işlem +%4,4; fomo-akis 57 işlem −%1,6. Liderlik en az kötü büyük kaynak; olgun havuzda artıda değil.
  Öne çıkan 8 trader (ort +%17..+%33, alımları ~80 $, yeni havuz) sonradan bakışla seçildi ve lab'ın tek okumalı sıçrama kârı (aşağıda) bu
  kovayı şişiriyor: kanıt sayılmaz.
- **Kaldıraç seçim eşiği** (21 g ileri, BTC'siz; araç artık canlıyla aynı seçimi ölçüyor): taban %0,5 n1862 +%0,096 (GA −0,15..+0,29; en iyi 3
  trader hariç −0,02). Eşik %0,75 +%0,284 (GA +0,02..+0,56); **%1 n1067 / 93 trader +%0,349 (H1 +0,39 / H2 +0,32; GA +0,06..+0,65; en iyi 3
  hariç +0,21)**, çıkarılan %0,5–1 bandı n795 −%0,243 (H1 −0,06 / H2 −0,41); %1,5 +%0,508 (GA +0,20..+0,82). Önceden yazılan ölçüt %0,75 / %1
  / %1,5'te tutuyor. ADAY: `kaldirac.secim_min_ort` 0,005 -> 0,01 (işlem sayısı ~%40 düşer). Kullanıcı kararı.
- **Tekrar alım (kullanıcı fikri: trader'ın ilk alımının altındaysa al)** — 3 g dakikalık mum, ≥1000 $, ara fiyat, maliyetsiz: ilk alımın
  ≥%5 ÜSTÜNDEKİ tekrar alımlar +6 sa −%11,5..−%13,5, +24 sa −%12..−%34 (mevcut "tekrar alımı alma" kuralı doğru). ALTINDAKİ tekrar alımlar
  n91: %5–20 altı +1 sa −%4,4; ≥%20 altı n33 +6 sa +%3,7 (GA −7..+12). En iyi alt küme (altında + ilk alımdan 6–48 sa sonra) n59 / 21 token:
  +15 dk +%1,4, +6 sa +%1,6, +24 sa −%3,0 -> sürtünmeyi (~%2) karşılamıyor. Yön doğru (altı üstünden iyi) ama artıda değil; veri 3 gün.
- **Spot fiyat sıçraması süzgeci** (21 g gölge, d5 / kx): hiçbir kova kalıcı artıda değil -> RED (3 günlük mum bulgusu doğrulanmadı).

### Açık bulgular (düzeltilmedi; ölçüm katmanı — karşılaştırılabilirliği değiştirir, karar bekliyor)
- Lab tek okumayla 2 kata kadar fiyat sıçramasında kâr alıyor, masa satış teklifiyle teyit ediyor (`spot/lab.py:23` TEK_OKUMA_UST 2,0):
  kopya ortalaması ~+1–2 puan şişik (43 ikizde fark +1,5 puanın tamamı 2 işlemden).
- Teklif alınamayınca kopya kolu sessizce açılmıyor (%4; düşenlerin ana sonucu −%19,3 ↔ açılanlar −%5,9): ~−0,9 puan şişik.
- Karne penceresi açılışa göre, sonuç kapanınca yazılıyor (sağ sansür): son yarıyı ~−0,5 puan kötü gösterir.
- Lab turu tek DB işleminde: bir bozuk satır bütün lab'ı dondurur (şu an tetiklenmiyor).
- `gecmisler` (P3 geçmiş puanı): 4843 çekimin 4003'ünde tur 0 (ayrıştırma pump işlemlerini yakalamıyor) -> bileşen fiilen ölü.
- `cuzdan_coz` puan ≥ 50 şartı cüzdansızların hepsini dışlıyor (en yüksek 44); kapasite oda testini geçeni de atabiliyor.
- tests/test_kadro.py "kırpılmış gün toplamı" gece yarısı civarında kırılgan (23:58'de kaldı, 00:05'te geçti).


## 28 Kas 00:20 — KURAL: kaldıraç seçim eşiği %0,5 -> %1 (kullanıcı: "Evet, %1 yap")

- Ayar `kaldirac.secim_min_ort` 0,005 -> **0,01** (panel komut #69, sıcak yüklendi; seçim 30 dk'da bir yeniden hesaplanır). Seçimden düşen
  trader'ın açık pozisyonu kapanana dek izlenmeye devam eder (trader kapatınca / stop / 48 sa).
- Dayanak: 00:20 kaydındaki 21 günlük ileri test (BTC'siz, canlıyla aynı seçim mantığı): %1 n1067 / 93 trader / 129 coin +%0,349 (H1 +0,39 /
  H2 +0,32; coin kümeli GA +0,06..+0,65; en iyi 3 trader hariç +0,21) ↔ taban %0,5 +%0,096 (en iyi 3 hariç −0,02); çıkarılan %0,5–1 bandı n795
  −%0,243 (H1 −0,06 / H2 −0,41). 14 günlük testte de alt 1/3 −%0,33 ↔ üst 2/3 +%0,31 (aynı yön). Çekince: tek dönem, pencereler örtüşük, çok
  varyant denendi.
- Beklenen: seçilen trader ~86 -> ~50, açılış sayısı ~%40 düşer (yuva sınırı yüzünden gerçek düşüş daha az olabilir).
- **Geri alma ölçütü (önceden)**: eşiğin elediği %0,5–1 bandındaki trader'ların canli gölgeleri (açılış anı secili etiketi yok; geçmiş ortalaması
  bantta) en az 150 gölge / 20 coin birikince BTC'siz ort > 0 ve iki yarı artıysa 0,005'e dönülür. Seçilenlerin gerçek sonucu 100 kapanışta
  BTC'siz ort < 0 ve iki yarı eksi ise eşik yeniden ölçülür. Ölçüm: `araclar/olcum_secim_v2.py --gun 21 --kisa`.


## 28 Kas 01:35 — bağımsız denetimin ikinci turu (bu geceki kodun denetimi) + yeni FOMO anahtarı + RPC kota kaçağı (kullanıcı: "Neon'dan da yorum al"; "genel kontrol yap, sorunlu yer kalmasın")

- **Neon çalışmadı**: Antigravity bireysel kotası dolu (bütün Gemini modelleri; ~130 sa sonra, ≈ 3 Ara). Sorular hazır:
  veri/dis_goz/sorular_20261128_denetim.md (`derin_inceleme.py --sorular …`). Yerine temiz bağlamlı bağımsız denetçi 27/28 Kas kodunu inceledi.
- **Yeni FOMO API anahtarı** (kullanıcı verdi) `anahtar.fomo_api_ek`'e eklendi (4 anahtar; ayar yedeği veri/yedek/settings_20261128_0022_*).
  Kredi 249.750 -> çalışıyor; FOMO akışı gecikmesi 15 sn -> 0 sn görünüyor. `fomo_gecmis.min_kredi` 60.000 -> 150.000 (geçmiş puanı günde
  ~108 bin kredi yakabiliyordu; kredi liderlik keşfine kalsın).
- **Bağımsız denetçinin bu geceki kodda bulduğu ve düzeltilen kusurlar** (motor 01:02 / 01:23 / 01:33):
  * `secim.turlar`: süreklilik denetimi yoktu — arşivde eksik dolum olan tur eski giriş fiyatıyla hesaplanıyordu (14 g: 9651 turun 1013'ü
    kopuk, ort +%0,79 ↔ temiz +%0,27; %1 eşiğinde 25 trader'ın seçimini değiştiriyordu). Artık start_pos zinciri kopan tur atılır; aynı
    milisaniyedeki dolumlar tid'e değil pozisyon zincirine göre dizilir (`zincir_sirala`). Canlı: seçilen 46 -> 39 -> **37** (25 güçlü).
  * `hl_dolum_guncelle`: imleçsiz trader pencere + 30 gün geriden çekilir (seçim açılışı 30 gün geriye arıyor; 799 trader'ın 295'inde
    arşiv ≤ 15 gündü); imleç 10 dk geride tutulur (arka kuyruk yazımı düşerse / saat farkı); meta anahtarı `hl_dolum_imlec2`.
  * `fomo.py`: bilgisi bayat anahtar istekte ÖNCE denenir (yoksa hiç tazelenmiyor, `kredi` kalıcı None olup bütün eşikler devre dışı
    kalıyordu). `fomo_gecmis` / `cuzdan_coz` tur içinde eşiği yeniden denetler; 402 algısı URL metnine takılmaz; `gecmisler` hata veren
    cüzdanı 6 sa bekletir.
  * uzun-v2: okuma sınırını dolduran hafta (> 120 işlem) "örnekleme yetersiz" ile reddedilir (yalnız kuyruğu örneklenen cüzdanda bütün
    pencereden tur kurmak ilgisiz alım-satımı eşleştiriyordu); böyle cüzdan kontrol grubuna da alınmaz; turda bir iş izlenen cüzdanların
    v2 ile yeniden ölçümüne ayrılır (kuyruk hiç boşalmadığı için sıra gelmiyordu).
  * Ölçüm araçları canlıyla hizalandı: `olcum_secim_btc.turlar_yonlu`, `olcum_zaman_stopu.acik_turlar` (süreklilik), `olcum_secim_v2`
    (canlı coin kümesi, taban eşiği ayardan bağımsız `--taban`, 30 gün geri veri, arşivi durmuş trader'ın "açık" turu sayılmaz).
- **Eşik %1 kararı temiz veriyle yeniden ölçüldü** (21 g ileri, BTC'siz, canlı coin kümesi, kopuk turlar hariç): taban %0,5 n966 / 103
  trader +%0,049 (GA −0,27..+0,29; en iyi 3 hariç −0,07); **%1 n462 / 62 trader +%0,397 (H1 +0,47 / H2 +0,35; GA +0,03..+0,75; en iyi 3
  hariç +0,16)**; çıkarılan %0,5–1 bandı n504 −%0,271 (H1 −0,04 / H2 −0,55). Komşular zayıfladı: %0,75 +%0,19 (GA sıfırı kapsıyor), %1,25
  +%0,35 (en iyi 3 hariç −0,05), %1,5 +%0,08. Ölçüt %1'de hâlâ tutuyor ama dar (GA altı +0,03) ve doz-yanıt düzgün değil -> karar
  korunuyor, kanıt "zayıf-orta"; geri alma ölçütü aynen. Denetçi hükmü: "erken ama zarar yönü sınırlı; geri almayı gerektirmez".
- **RPC2 kota kaçağı**: aylık kullanım 21:40 %20,2 -> 01:11 %32,4 (+366 bin). 01:02 başlatmasında aday izleyici 11 dk'da 60.393
  bildirimin 60.302'sini SAHİPSİZ aldı (sonra durdu; sonraki iki başlatmada 0). Hiçbir eşik tetiklenmedi: abonelik başına sayaç bırakma
  sonrası 120 sn toleranstaki bildirimleri saymıyor. Olası kaynak: kapasite boşaltması / keşif sonrası liste değişiminde bırakılan aşırı
  etkin bir cüzdan (kontrol grubuna "örnekleme yetersiz" cüzdanlar alınıyordu). DÜZELTME `zincir/izleyici.py`: bağlantı başına TOPLAM
  sahipsiz tavanı 10.000 (aşılınca en çok gönderen abonelik günlüğe yazılır, cüzdanı biliniyorsa izleme dışına alınır, bağlantı yenilenir;
  saatte en çok 3). Kök neden tek olayla doğrulanamadı: tavan tetiklenirse günlük satırı kaynağı gösterecek. Kota ay başında sıfırlanır.
- Testler: test_27kas_denetim (19), test_27kas_lider_gorunur (26), test_uzun (31), test_v3_sahipsiz (19). Toplam 84 dosya, 1804.
- **Genel kontrol 01:31**: spot zincir ↔ defter +0,0242 SOL (eski, değişmedi), kaldıraç HL 251,24 $ = defter (fark 0,00); ERROR 0; kasa
  serisinde boşluk yok; Telegram çalışıyor; gerçek dönem spot n68 −0,1316 SOL, kaldıraç n162 +4,38 $ (gece +0,80 $). Bayrak: akşam aracının
  doğrudan HL sorgusu RemoteDisconnected (gecenin yoğun mum çekimleri; motorun kendi HL bağlantısı sağlam). Gece 7 motor başlatması
  (22:48, 23:20, 00:09, 01:02, 01:23, 01:33 + 21:40 öncesi). Boş RAM ölçüm betikleri sırasında 440 MB'a indi (izlenecek).
- AÇIK (düzeltilmedi): lab ölçüm katmanı bulguları (00:20 kaydı), `olcum_secim_v2` açık pozisyon getirisini ilk dolum fiyatından alıyor
  (canlı entryPx), BTC arındırması beta 1, `kuyruk_birlestir` 300 kesimi eski adayları iz bırakmadan düşürür, uzun-v2 `pozitif_oran` 3
  etkin haftanın 2'siyle sağlanıyor (gevşek), `min_medyan_sol` 5 ≈ 360 $.


## 28 Kas 09:00 — gölge ölçüm katmanı düzeltmeleri + gece işlemleri kontrolü (kullanıcı: "gölge ölçüm katmanındaki sapmaları da düzelt, gece boyu açılan işlemlere de bak")

00:20 kaydındaki "açık bulgular"ın ölçüm katmanı maddeleri düzeltildi (motor 08:58). KURAL DEĞİŞMEDİ; yalnız ölçüm. Bugünden sonraki lab
sonuçları öncekilerle birebir karşılaştırılamaz (yönler aşağıda).

### Düzeltmeler
- **Spot lab — yukarı fiyat sıçraması** (`spot/lab.py`): `TEK_OKUMA_UST` 2,0 -> **1,25** (tek okumada x1,25'ten büyük sıçrama bir sonraki
  turda teyit ister). Ek: kural büyüklüğündeki gölgede (alım ≥ kopya_min_usd, likidite ≥ kopya_min_lik) sıçrama masa gibi **satış teklifiyle**
  teyit edilir (`_satis_x`: kopya_sol tutarıyla, düşük öncelik, turda en çok 5). Teklif okumanın %85'inin altındaysa okuma yalanlanmıştır:
  tur teklif fiyatıyla işlenir, son_x teklifle yazılır. Teklif yoksa iki okuma şartı. Ayar `lab_spot.satis_teyit` (varsayılan açık).
  Sayaçlar `sicrama_teyit / sicrama_yalan / tek_okuma`. Yön: 'kopya' ve 'ana' ortalaması AŞAĞI (tahmin 1–2 puan; 43 ikizdeki +1,5 puanlık
  farkın tamamı 2 sıçrama işlemindendi).
- **'kopya' kolu — teklif alınamayınca sessiz düşme**: kural büyüklüğünde bir kez NORMAL öncelikle yeniden denenir; yine yoksa gölgeye
  `kn='teklif_yok'` + `kh` (neden) yazılır. Yön: AŞAĞI (~0,9 puan; düşenlerin 'ana' sonucu −%19,3 ↔ açılanlar −%5,9).
- **Bekçi kural karnesi — sağ sansür** (`bekci.kural_karnesi`): hâlâ açık 'ana / kopya / dip3' kolları anlık değerle (gerçekleşen + kalan ×
  son_x − maliyet) sayılır; çıktıda `acik_kol`. Ölçüm gölgeleri (kontrol, geç akış, ek, fiyatsız…) dışarıda. Yön: son yarı YUKARI. Canlı
  veride (10 g): kopya n202 −%5,5 (son yarı −%3,1) -> n207 −%4,8 (son yarı −%2,4); kopya_masa −%7,3 -> −%6,3. Durum yine "sağlam" değil
  "eksi": hüküm değişmedi, alarm eşiğine (son yarı < −%3) yanlış yaklaşma düzeldi.
- **Satır başı hata yalıtımı** (spot + kaldıraç lab): tek bozuk gölge bütün turu geri alıp lab'ı donduramaz; satır atlanır, WARNING (gölge
  başına saatte bir), sayaç `satir_hata`. Birleşen teklif kayıtları (`_kopya_bekleyen`, `_dipq_bekleyen`) satır YAZILINCA silinir; taşınca
  hepsi değil en eski yarı atılır.
- **Kaldıraç lab maliyeti**: makas artık masa / sim ile aynı işlevden (`Dolum.hl_makas_bps`: kendi ölçümü olmayan altcoinde 4 bps taban;
  önce 0,69 bps). Yön: AŞAĞI, fiyat getirisinde ~3,3 bps / işlem (r cinsinden × kaldıraç). Oda testi de bu sonuçla çalışır (biraz sıkılaşır).
- **Kaldıraç lab yarışı**: trader kapanışında (`olay`) ve `izle`'de satırlar fiyat beklemesinden SONRA okunur (bayat durum_json ile ezme).
- **`/api/saglik -> lab`**: spot / kaldıraç lab sayaçları (kopya_yok, kopya_yeniden, sicrama_*, satir_hata…) artık görünür.
- **Akşam kontrolünün HL sorgusu**: Hyperliquid bağlantıyı ara sıra kesiyor (12 denemenin 1'i; WinError 10054 / RemoteDisconnected;
  User-Agent'tan bağımsız — ilk tanım yanlıştı, o değişiklik geri alındı). `aksam_kontrol.hl()` artık 3 kez dener; tek kesinti borsa
  mutabakatı bölümünü "okunamadı" yapıyordu (01:31 bayrağı). Motorun kendi HL bağlantısında hata 0.
- Testler: yeni tests/test_28kas_lab_olcum.py (31), test_kopya güncellendi. Toplam 85 dosya, 1835.

### Düzeltilmeyen (bilerek)
- `olcum.py _lab_golgeler(kapali=True)` sabit başlangıçlı birikimli ölçüm: sansür etkisi pencere uzadıkça küçülür; dokunulmadı.
- Kaldıraçta azaltma aynası ayrışması (masada `trader_azaltti` ile kapanan 12 işlemin 11'inde lab başka nedenle kapanıyor; olası neden HL
  en küçük emir sınırı): masa davranışı, lab hatası değil; ayrıca incelenecek.
- Sabit ufuk ölçümünde mum yoksa gözlem atılıyor; kontrol grubu saatlik tavanı: yön belirsiz, dokunulmadı.

### Gece işlemleri (27 Kas 21:00 – 28 Kas 08:45)
- Motor 01:33'ten 08:58'e kesintisiz; ERROR 0. Uyarılar: olay döngüsü kilidi 68 kez (en uzun 5,7 sn; yavaş çağrıların çoğu açık lab
  satırlarının okunması), pump akışı gecikme / kopma uyarıları (saatte 231 kopma), HL WS 3 kopma (yeniden bağlandı).
- **Kaldıraç**: 6 açılış (VVV, ZEC×2, SKY×2, MELANIA), 5 kapanış: ZRO +0,52 (48 sa), ZEC −0,10, SKY +0,23, ZEC +0,14, SKY +0,08 $ ->
  gece +0,88 $. 9 açık. **WLFI short (#332785, 27 Kas 20:27, Munchkin.hl)**: giriş 0,03784 -> 0,0185 (borsadan doğrulandı), açık kâr ≈ +8 $
  (teminatın +%103'ü; masanın bütün gerçekleşmiş kârından büyük). Trader kapatmadı; yürürlükteki kuralda kâr kilidi YOK (yalnız trader
  kapatınca / %15 stop / 48 sa -> en geç 29 Kas 20:27). MELANIA long −%11,4 fiyat (stop %15).
- **Spot**: 1 açılış (ANSEM 03:12), kapanış yok; 3 açık (KLED −%4, PUMPCADE −%1,8, ANSEM −%3,8). Son 24 sa 2 açılış.
- **FOMO liderlik** 08:19'da çalıştı: 150 satır, 14 yeni + 46 yeniden izlemeye alındı. Kredi 249.750 -> 216.750 (geçmiş puanı işi 150.000
  tabanına inene dek harcar; tasarım).
- **RPC sahipsiz tavanı** 01:38'de tetiklendi: yeniden başlatmadan 5 dk sonra 10.000 sahipsiz bildirim, 9 abonelikten (en çok 4BdKax…
  3.891) -> bağlantı yenilendi, sonra 0. Yani sel her başlatmada OLABİLİYOR (01:35 kaydındaki "sonraki iki başlatmada 0" eksikti) ve tek
  cüzdan değil, başlangıçta bırakılan birkaç aşırı etkin abonelik. Tavan ~50 bin bildirimi kesti. Kota 08:45 %33,6.

### ADAY (kural DEĞİL; kullanıcı kararı) — kaldıraçta kâr kilidi
- Aynı gölgede 'ana' (ana para / zirve / süreli kâr kuralları) − 'canli' (yürürlükteki: ayna + stop + 48 sa), açılışta seçili gölgeler,
  23–28 Kas: n345 / 57 coin / 60 trader, fiyat getirisi farkı **+%0,43 / işlem** (H1 +0,57 / H2 +0,28; coin kümeli GA +0,15..+0,80) ama
  en iyi 3 trader hariç +0,09. Fark 87 gölgeden geliyor (258'inde iki kol aynı çıkıyor): süreli kâr (+%2–3) ve stop yerine süreli stop
  kazandırıyor, sıkı stop kaybettiriyor.
- Çekinceler: 4,5 gün, tek dönem; 'ana' kuralları gölgenin (trader'ın 3–5x) kaldıracıyla r cinsinden, masa 2x -> aynen taşınamaz; katkı
  birkaç gölgede toplu (MON, CASHCAT). Önerilen: masa kaldıracında, fiyat cinsinden "canli + süreli kâr" ölçüm kolu (yalnız ölçer).
- **Genel kontrol 09:00** (motor 08:58 yeni kodla; ERROR 0): spot zincir ↔ defter +0,0242 SOL (eski, değişmedi); kaldıraç HL 258,23 $ ↔ defter
  258,27 $ (9 pozisyonun adedi borsayla aynı; fark açık kâr anlık oynaması); kasa serisinde boşluk yok; Telegram çalışıyor.


## 28 Kas 09:20 — kaldıraç kâr kilidi ÖLÇÜM kolları (kullanıcı: "Evet, ekle")

KURAL DEĞİŞMEDİ; masa aynı kuralla çalışıyor. Yalnız yeni gölgelerde üç ölçüm kolu açılır (`kurallar.KAL_KILIT`, `KAL_AKTIF_KOLLAR`).
- Taban 'canli' (ayna + `secim_stop_fiyat_pct` + `secim_maks_saat`) + TEK ek kural; eşikler FİYAT getirisi cinsinden, `kaldirac/lab._kural`
  gölgenin kaldıracıyla r'ye çevirir (`kurallar.kaldirac_kilit`). Sonuç yine `sonuc / kaldirac` = fiyat getirisi (masa 2x'ten bağımsız).
  * `canli_sk` süreli kâr: 24 sa sonra fiyat getirisi ≥ +%3 ise kapat
  * `canli_ss` süreli stop: 12 sa sonra ≤ −%7, 24 sa sonra ≤ −%4 ise kapat
  * `canli_zv` zirve kilidi: fiyat kârı +%10'u gördükten sonra zirvenin %45'ini geri verirse (hâlâ kârdayken) kapat
  Eşikler 'ana' kuralının (süreli kâr 24 sa r %10, süreli stop 12 sa %25 / 24 sa %15, zirve %40 / %45) medyan seçili gölge kaldıracındaki
  (3x; ort 3,66) fiyat karşılığı; önceden sabitlendi, sonuca bakıp oynanmayacak.
- Ölçüm aracı `araclar/olcum_kal_kilit.py` (eşli fark kol − canli; yalnız bütün kolları kapanmış gölgeler, açılışta seçili).
  **Önceden yazılan ölçüt**: ≥ 150 eşli gölge / 25 coin / 10 gün · fark ort > 0 · iki zaman yarısı > 0 · coin kümeli %95 GA altı > 0 · en
  çok katkı yapan 3 trader hariç > 0. Üç kol birlikte sınanıyor: tek kolun geçmesi zayıf kanıt; karar kullanıcıda. İlk bakış ~10 Ara.
- Lab yazım yükü: gölge başına 5 -> 8 kol (durum_json büyür; açık ~1300 gölgenin yalnız yenilerinde).
- Testler: tests/test_28kas_lab_olcum.py 31 -> 43.


## 28 Kas 09:40 — ÖLÇÜM: spot keşif hunisi ve "yalnız liderlik kaynaklı trader" daraltması (kullanıcı: "trader bulma / geniş kitle işe yarıyor mu"; "evet, ölç")

KURAL DEĞİŞMEDİ. Salt okunur ölçüm.
- **Huni**: spot 28 bin cüzdan bulunmuş (haftada ~5.000 yeni), 26,7 bini çıkarılmış, 1.115 izleniyor. ≥ 3000 $ alım günde 100–600 (60–230
  trader; 18 Kas 611 -> 27 Kas 106), açılan işlem günde 2–14 (son üç gün 2–5). Kaldıraç: 3.883 bulunmuş, 817 izleniyor, 50 seçili.
- **Kaynağa göre** (kural büyüklüğü, gerçek teklifli 'kopya' kolu, 14–28 Kas; ausd alanı 14 Kas'tan beri var): TOPLAM n407 −%4,5; kontrol
  grubu (izlenmeyen cüzdanlar) n101 −%11,4 -> seçim rastgeleden ~7 puan iyi ama ekside.
- **Daraltma — yalnız fomo-lider-7d / 30d kaynaklı trader**: n38 / 19 trader / 15 token **−%2,1** (H1 +4,2 / H2 −8,4; token kümeli GA −5,8..+0,7;
  en iyi 3 işlem hariç −6,1; en iyi 3 trader hariç −5,3; kazanma %47). Masa gibi (token başı tek) n31 −%2,4. 19 trader'ın 7'si artıda.
  Diğer kaynaklar: n369 −%4,7 (H1 −1,9 / H2 −7,6; GA −8,1..−2,2). Sızıntı yok (gölgelerin hepsi trader eklendikten sonra).
  Gerçek işlemler: lider n6 +%4,4; diğer n62 −%2,1.
- **HÜKÜM: RED / veri yetersiz.** Liderlik kaynağı diğerlerinden ~2,6 puan az kaybediyor ama artıda değil; ilk yarıdaki artı birkaç işlemden,
  ikinci yarı −%8,4. Daraltma işlem sayısını ~10'da 1'e indirir (ayda ~55 gölge), zararı küçültür, kâra çevirmez.
- Yan gözlem: bütün gruplarda ikinci yarı (≈ 21–28 Kas) −%7,5..−%8,4 -> dönem genel olarak kötü (rejim); kaynak farkı bundan küçük.
  Yürürlükteki süzgeçten geçenler (diğer kaynak) n29 +%3,4 ama en iyi 3 hariç −1,8, H2 −7,5: kanıt değil.
- Not: ölçüm 28 Kas 08:58 lab düzeltmesinden ÖNCEKİ sonuçlarla yapıldı (yukarı yanlı); gerçek değerler biraz daha kötü olabilir.


## 28 Kas 10:15 — SPOT: "iyi piyasada ne olurdu" tasarım incelemesi + rejim / koşucu izleme (kullanıcı: "spot alımı kapatmayalım… piyasa iyi olsa ne yapardı, ideal sistemi mantıkla kuralım")

KULLANICI KARARI: spot gerçek alım KAPATILMAZ. Tasarım yalnız son haftalara uydurulmaz; iyi piyasa (meme hareketi) için mantıkla kurulur.
KURAL DEĞİŞMEDİ; bu kayıt ölçüm + iki ölçüm aracı / kolu.

### Bulgular (gerçek teklifli 'kopya' kolu, +%300 kırpık; 28 Kas 08:58 öncesi sonuçlar yukarı yanlı)
- **Elimizde hiç iyi hafta yok**: 29 Eki–28 Kas beş haftanın hepsi ort −%6,4..−%8,3 (kazanma %30–34). "İyi piyasada ne olur" veriden
  okunamaz; mantıkla ve yapıyla cevaplanmalı.
- **Yürürlükteki kural evreni koşucu içermiyor**: alım ≥ 3000 $ + likidite ≥ 30k gölgelerinde zirvesi ≥ 3x olan pay haftalara göre
  %1,7 / 0,4 / 0,5 / 0,0 / 0,0; en yüksek zirve x2–x3,8 (bir hafta x12). Çıkış merdiveni (3x / 6x / 12x) bu evrende fiilen hiç çalışmıyor.
  Neden: büyük alım büyük havuzda olur; piyasa değeri > 2 M $ tokenlerde ≥ 3x payı %0,1, > 10 M $'da %0.
- **Koşucular nerede** (10–28 Kas, n23.490; zirve ≥ 3x genel pay %3,1): piyasa değeri 150–500 bin $ %7,7 (ort −%2,0), likidite 30–100 bin $
  %5,7, havuz yaşı < 1 sa %4,9, trader alımı < 300 $ %3,3–3,8 ↔ ≥ 3000 $ %0,2. Zirvesi ≥ 3x olan 3.021 gölgenin 2.879'u masada
  'kucuk_alim' ile elendi; teklif bilgisi olanların 1.283'ünde teklif bant üstündeydi.
- **Trader puanı koşucuyu ayırıyor**: puan ≥ 75 gölgelerde ≥ 3x payı %7,5 (ort −%3,9) ↔ puan 30–45 %2,5 (ort −%7,6). Puan kazanç değil
  ama sağ kuyruk sıklığını ~3 kat ayırıyor.
- **Önceden seçilen birleşimler** (iki yarı, token kümeli GA): hiçbiri artıda değil. En iyisi piyasa değeri 150–500 bin $ + puan ≥ 60:
  n747 / 248 token ort %0,0 (H1 +5,4 / H2 −5,3; GA −11,9..+13,3; en iyi 3 token hariç −6,2; ≥ 3x %13,1; medyan −%14). Piyango dağılımı:
  kötü ayda başa baş, sonucu birkaç token belirliyor. Yaş ≥ 6 sa şartı koşucuyu siliyor (≥ 3x %0,7, ort −%5,5).
- **Çıkış kuralı kârın çoğunu bırakıyor** (ana kol, okunan fiyat): zirve 1,5–2x -> gerçekleşen +%40 (zirvenin %57'si); 3–5x -> +%111 (%40);
  5–10x -> +%176 (%32); ≥ 10x -> +%260 (%22). Neden: 1,5x'te 2/3 satış. 'ana2x' (2x'te yarım, merdiven 4/8/16x) eşli farkı 19 Eki–19 Kas
  ortalamada −1,2 -> −0,5 puan (eksi), ama ana ≥ +%100 gölgelerde +35..+63 puan; büyük kazanan payı %1,2 -> %3,3'e çıkarken fark daraldı.
  Başa baş ≈ %4 pay: çıkış biçimi REJİME bağlı.

### Yapılan (yalnız ölçüm)
- `kurallar.SPOT_AKTIF_KOLLAR`'a 'ana2x' geri eklendi (19 Kas'ta durdurulmuştu): rejim göstergesi olarak eşli farkı izlenir.
- Yeni araç `araclar/olcum_kosucu.py`: A) haftalık rejim (ort, koşucu payı), B) ana2x − ana eşli farkı, C) koşucu cebi (piyasa değeri
  150–500 bin $, puan ≥ 60; eşikler sabit). **Önceden yazılan ölçütler** araçta: cep adayı = 14 günde ≥ 300 gölge / 80 token, ort > 0, iki
  yarı > 0, GA altı > −%2, en iyi 3 token hariç > 0; çıkış adayı = 14 günde ≥ 2000 eşli gölge, fark > 0, iki yarı > 0. Bugün ikisi de GEÇMEDİ
  (cep: n605 ort +%0,1, yarılar +4,4 / −4,3, en iyi 3 token hariç −7,7).

### Tasarım önerisi (UYGULANMADI; kullanıcı kararı)
- İki cep: (1) ÇEKİRDEK = bugünkü kural (büyük alım, olgun / derin havuz): düşük oynaklık, koşucu yok. (2) KOŞUCU CEBİ = yüksek puanlı
  trader'ın küçük piyasa değerli tokene alımı, alım tutarı şartı yok, çok küçük sabit boy, kârı uzun tutan çıkış. Cep ancak ölçüt tutunca
  küçük gerçek pilotla açılır; 25–27 Kas genç havuz pilotundan farkı: fiyat kaçtıktan sonra kovalamaz (bant içi), trader puanı şartı var.
- Rejim anahtarı: koşucu payı ve ana2x farkı eşiği geçince cep boyu / çıkış biçimi değişir; kötü dönemde cep kapalı ya da en küçük boyda.


## 28 Kas 10:35 — KURAL: SPOT CEPLERİ canlıda (kullanıcı: "spot sistemini baştan dizayn et ve canlıya al… tek kural olmak zorunda değil… matematikçi, istatistikçi gibi düşün")

Spot masa tek kural yerine CEPLER taşır (`etre2/spot/cep.py`, ayar `cep.*`, motor 10:31). Her cebin kendi giriş süzgeci, boyu, çıkış
kuralı, zarar bütçesi ve gölge veriden beslenen DÖNEM ANAHTARI var. `cep.aktif` False -> masa 28 Kas öncesi gibi.

### Tasarım gerekçesi (istatistik)
- Hiçbir kovanın kanıtlı artısı yok (10:15 kaydı) -> kenar ≈ 0 iken doğru bahis en küçük bahistir; boyu KANIT büyütür. Kanıt gölgede
  (gerçek teklifli 'kopya' kolu) gerçek işlemden ~10 kat hızlı birikir: anahtar oradan okunur.
- İki farklı getiri biçimi iki ayrı cep ister: çekirdek (dar dağılım, ±%10, koşucu yok) ve koşucu (piyango: medyan −%14, %13'ü ≥ 3x).
  Aynı boy ve aynı çıkış ikisine birden uymaz.
- İşlem sayısı: az işlem kanıtı geciktirir, çok işlem eksi beklentide zararı büyütür -> sayı sınırı + bütçe, anahtar açılınca genişler.
- Anahtar GENİŞLİK ister (ortalama > 0 VE en çok kazandıran 3 token çıkınca da > 0): tek tokenin şansı ile gerçek dönem değişimini ayırır.

### Cepler
- **çekirdek** = bugünkü kural (alım ≥ 3000 $, likidite 30k–1M, puan ≥ 45, trend, yaş ≥ 7 g …), DEĞİŞMEDİ. Tek fark boy: dönem anahtarı
  kapalıyken × `cekirdek_kat_kapali` 0,5 (kasa_pct %8 × kanıt çarpanı 0,5 × 0,5 = kasanın %2'si ≈ 0,06 SOL; önce ≈ 0,12), açıkken tam.
  Anahtar kümesi: kural büyüklüğündeki gölgeler, son 7 gün, ≥ 40 gölge / 15 token.
- **koşucu** = çekirdeğin 'kucuk_alim / dusuk_likidite / genc_havuz / dusen_trend / yukselen_trend' ile elediği sinyallerden: piyasa değeri
  150–500 bin $, trader puanı ≥ 60, alım ≥ 100 $, likidite ≥ 20 bin $, kaynak pump akışı değil. Fiyat bandı (+%3), fiyat etkisi,
  satılabilirlik (gidiş-dönüş), güvenlik, kalabalık, tekrar giriş, ilk alım denetimleri AYNEN. Boy: kasanın %0,7'si (tohum; taban 0,02 SOL),
  anahtar açılınca %1,5. Sınır: aynı anda 3 / 24 saatte 3 (açıkken 5 / 6). Bütçe: cebin net zararı −0,15 SOL'e inince durur (olay önem 3;
  `cep.kosucu_bas_ts` bugüne çekilince yeniden başlar). Kanıt çarpanı uygulanmaz; çekirdek kanıt karnesine GİRMEZ (risk.py).
  Çıkış (`kurallar.spot_kural_cep`): ana para 2x'te yarım, merdiven 4 / 8 / 16x, süreli kâr yok; stop %40, süreli stop, zirveden −%30,
  trader satışı aynası aynen. Pozisyon durum_json.oz.cep='kosucu', sinyal karar_neden 'cep_kosucu' (engeller: cep_dolu / cep_gunluk / cep_butce).
- 25–27 Kas genç havuz pilotundan farkı: fiyat kaçtıktan sonra kovalamaz (bant içi), trader puanı şartı, piyasa değeri aralığı, kendi çıkışı.

### Dayanak ve dürüst beklenti
- Koşucu kümesi (10–28 Kas, gerçek teklif kolu, pump hariç, token başı ilk gölge): n257 / 220 token ort +%0,1 (yarılar −0,9 / +1,0; en iyi 3
  token hariç −2,5; medyan −%12,5), ~12 token/gün. Komşu eşikler sağlam değil (puan ≥ 70 −%2,4; piyasa değeri 100–700k −%2,6): bu bir
  kanıtlı kenar DEĞİL, başa baş civarı bir piyango kovası. Gölge rug'ı / stop delinmesini görmez -> gerçek sonuç bundan kötü olabilir.
  Tohum modunda beklenen maliyet günde ≈ 0,002–0,003 SOL; en kötü durumda bütçe 0,15 SOL (kasanın ~%5'i).
- Cepte çıkış: 'ana2x' − 'ana' eşli +3,8 puan (n660; yarılar −0,8 / +8,5). Mantık: kuyruğu kesmeyen çıkış koşucunun olduğu yerde kazandırır.
- Bugünkü gösterge (7 gün): çekirdek n102 / 32 token ort −%4,1 (en iyi 3 hariç −8,0) KAPALI; koşucu n132 / 66 token ort −%1,7 (en iyi 3 hariç
  −14,9) KAPALI. Yani bugün: çekirdek yarım boy, koşucu tohum.
- Geri alma: `cep.aktif` False (tek ayar; açık cep pozisyonları kendi çıkış kuralıyla kapanana dek yönetilir).

### Diğer
- `/api/saglik -> cep` (anahtarlar, gösterge, koşucu bütçe sayaçları). Anahtar değişimi olay (önem 2) yazar.
- **DÜZELTME (para çekme)** `risk._dusus`: düşüş para giriş / çıkışından arındırıldı. Önceden zirve ham kasa değeriydi: kasadan %10+ para
  çekmek "düşüş" sayılıp boyu yarıya indirirdi, para yatırmak gerçek düşüşü gizlerdi. Artık kâr/zarar eğrisinin (kasa − net yatırılan)
  zirvesinden gerileme, bugünkü kasaya oranlanır; akış yokken eski değerle aynı (canlı: spot %7,3, kaldıraç %0,2 değişmedi).
- Testler: yeni tests/test_28kas_cep.py (49). Toplam 86 dosya.

### PLAN (uygulanmadı; kullanıcı: "para büyüdükçe işlemler küçülüyor, 10.000 $'da duruyor; sürekli büyüyen sistem, çekişlerde sorun olmasın")
- Bugünkü durum: işlem tutarı = min(kasa, `boyut.tavan_kasa_usd` 10.000 $) × oran; ayrıca `spot.maks_islem_usd` 500 $ ve havuz likiditesinin
  %1'i (`spot.maks_lik_pct`). Gerçek fiziksel sınır LİKİDİTE: 30 bin $ havuzda 300 $, 100 bin $'da 1.000 $. Tavanı kaldırmak tek başına
  hiçbir şeyi değiştirmez; büyük emir kendi fiyatını bozar.
- Spotun kapasitesi sınırlı: günde birkaç işlem × birkaç yüz $ ≈ birkaç bin $ çalışan para. Kaldıraç (Hyperliquid) çok daha derin:
  on binlerce $ notional'i fiyat bozmadan taşır.
- Önerilen yol (kasa ~2–3 bin $'a gelince uygulanır): (1) kasa tavanı yerine KAPASİTE: işlem = min(kasa × oran, likidite × %, trader'ın
  kendi alımının katı); (2) büyüme önce İŞLEM SAYISIYLA (daha çok eş zamanlı pozisyon / cep), sonra boyla; (3) spot kapasitesini aşan para
  otomatik "fazla" sayılır ve kaldıraç masasına ya da çekime yönlenir; (4) kaldıraçta tavan 10 bin -> kademeli yükseltme, kopyalanan
  trader'ın pozisyon büyüklüğüne oranlı sınır (`maks_boy_sisme` mantığı tersinden).
- Para çekme: spot (SOL) ve Hyperliquid çekimi botta var, kasa hareketi olarak yazılır, zarar sayılmaz; işlem boyu oranla küçülür. Bugünkü
  tek kusur düşüş ölçüsüydü (yukarıda düzeltildi). Açık pozisyon teminatı çekilemez; çekim serbest nakitle sınırlı.


## 28 Kas 11:00 — KURAL: KALDIRAÇ CEPLERİ canlıda (kullanıcı: "aynısını kaldıraç için de yap")

Spot ceplerinin kaldıraç karşılığı (`etre2/kaldirac/cep.py`, ayar `kal_cep.*`, `/api/saglik -> kal_cep`, motor 10:57). `kal_cep.aktif`
False -> masa 28 Kas öncesi gibi.

### Kaldıraçta durum farklı, tasarım da
- **Boy küçültülemiyor**: pozisyon başı teminat kasa × 0,75 / 15 × kanıt çarpanı 0,5 ≈ 6,5 $, 2x ≈ 13 $ — borsanın en küçük emri 11 $.
  "Kanıt yokken yarım boy" burada mümkün değil -> maruziyet pozisyon SAYISI ve tek yöne yığılma ile kısılır.
- **Kâr / zarar çoğunlukla piyasa yönü**: gerçek 15–28 Kas 166 işlem +11,43 $ = short 102 işlem +17,66 $, long 64 işlem −6,22 $; stoplar tek
  başına 15 işlem −22,47 $ (toplam kârdan büyük). Kanıt düzeyi pilot. Dönem göstergesi ham ortalamaya bakarsa piyasayı ölçer -> YÖN
  DENGELİ ortalama (long ort ile short ort'un ortalaması) kullanılır.
- Yan defterler kenar göstermiyor: uzlaşı kâğıt defteri 2.605 kapanış ort −%0,05; BTC korunma kâğıt kolu şimdilik maliyet (−1,5 $).
  Bu yüzden ikinci cep yeni bir strateji değil, eşiğin hemen altındaki trader bandı.

### Cepler
- **çekirdek** = seçimli kopya, giriş kuralları DEĞİŞMEDİ. Dönem anahtarı kapalıyken eşzamanlı pozisyon sınırı `secim_maks_poz` 15 ×
  `cekirdek_poz_kat_kapali` 0,6 = **9**, net yön sınırı `secim_net` 8 -> **4** (`cekirdek_net_kapali`); açıkken 15 / 8. Teminat hesabındaki
  bölen değişmez (boy aynı). Açık pozisyonlara dokunulmaz; yalnız yeni girişler. Son 13 günde eşzamanlı açık sayısı zamanın ~%36'sında
  9'un üstündeydi, |net| zamanın ~%12'sinde 4'ün üstündeydi: sınırlar ara sıra bağlar.
- **bant** = 28 Kas 00:20'de %1 eşiğinin elediği trader'lar (14 g ortalaması `bant_alt` %0,5 .. `secim_min_ort` %1; şu an 35 trader).
  Gölgede `durum_json.sb` etiketiyle ölçülür; gerçek giriş YALNIZ bandın kendi anahtarı açıkken, aynı anda en çok 3 pozisyon, net zarar
  −6 $'da durur (olay önem 3; `kal_cep.bant_bas_ts` ile yeniden). Pozisyon durum_json.cep='bant', kanıt karnesine girmez. Bu, 00:20
  kaydındaki "geri alma ölçütü"nün kendiliğinden işleyen halidir (band artıya dönerse küçük sınırla yeniden kopyalanır).
- **Dönem anahtarı** (`gosterge_hesapla`): gölgenin 'canli' kolu (masanın ikizi), fiyat getirisi, son 7 gün, açık kollar anlık değerle.
  Açılma: yeterli gölge / coin (çekirdek 100 / 20, bant 80 / 20), her yönde en az %20 gölge, yön dengeli ortalama > 0 VE en çok
  kazandıran 3 coin çıkınca da > 0. Açıkken yön dengeli ortalama ≤ 0 olunca kapanır.
- Bugün: çekirdek n398 / 60 coin (119 long, 279 short), ham ort +%0,17, yön dengeli +%0,10, en iyi 3 coin hariç **−%0,19** -> KAPALI
  (sınır 9 / net 4). Bant gölgesi henüz yok (etiket yeni) -> KAPALI.

### Dürüst beklenti
- Bu değişiklik kâr üretmez; kanıt yokken riski kısar ve band için "kanıt gelince aç" mekanizmasını kurar. Kapalı anahtarda kaçırılacak
  işlemler ortalamada ≈ 0 beklentili (çekirdek ham ort +%0,17, kanıt zayıf); bedeli küçük, tek yöne yığılma riski yarıya iner.
- Kâr kilidi (stop / süreli çıkış) hâlâ ölçümde (09:20 kaydı: canli_sk / canli_ss / canli_zv); en büyük zarar kovası stop olduğu için
  asıl kazanım oradan beklenir, ölçüt tutunca ayrıca sunulacak.
- Testler: yeni tests/test_28kas_kal_cep.py (28). Toplam 87 dosya, 1924.


## 28 Kas 12:30 — BOŞLUK tasarımı: panel + Telegram görselleri + klasör düzeni (kullanıcı: "tüm programı güncelle, daha özet ve minimalist ama detaylı… yavru etre'deki uçuşan kodları kat… klasörü düzenle")

KURAL DEĞİŞMEDİ. Motor 12:27 (yalnız görünüm / metin / veri alanı).
- **Tema** `etre2/web/bosluk.css` (terminal.css'ten sonra yüklenir): Yavru Etre sitesinin dili — siyah zemin, kemik beyazı yazı, tek vurgu
  rengi lime (#c8f03c; kazanç), kayıp kırmızı (#ff5148), uyarı kıvılcım sarısı, spot mavi; sert kenar, gölge / degrade yok; menü ve
  rakamlar eşit aralıklı yazı. Panelin yerleşimi ve bütün işlevleri (çekim, gerçeğe geçiş sihirbazı, ayarlar, yedek) AYNI: panel renk
  belirteçleriyle boyandığı için yalnız belirteçler değişti. Kanvas grafiklerinde sabit yazılmış açık renkler `TEMA()` eşlemesinden geçer
  (index.html; ortak.js / canli.js / odalar.js). Eski dosyaların kopyası veri/yedek/web_20261128/. Geri alma: index.html'den bosluk.css
  satırını kaldırmak.
- **Uçuşan piksel alanı** `etre2/web/alan.js` (Yavru Etre "takımyıldızı" motorunun uyarlaması): 760 sert piksel dağılıp toplanarak dört
  şekil arasında geçer ve şekiller VERİDİR — toplam kasa eğrisi (yatırılanın üstü lime, altı kırmızı), günlük sonuç çubukları, ceplerin
  dönem anahtarları (açık = dolu kutu), "</>". 9 sn'de bir ya da tıklayınca değişir; sekme gizliyken ve "hareketi azalt" açıkken durur.
- **Genel sayfası**: üstte giriş (mod · açık işlem · açık anahtar sayısı, toplam, bugün / 7 gün / açık K/Z) + **Cepler tablosu** (spot
  çekirdek / koşucu, kaldıraç çekirdek / bant: anahtar, o anki davranış, 7 günlük gölge göstergesi, bütçe). Veri `/api/saglik` (60 sn).
  `/api/durum` da artık `cep` / `kal_cep` taşır (`durum.tum`).
- **Telegram**: görseller (durum kartı, işlem bülteni) aynı palete geçti (`gorsel/bilanco.py` belirteçleri); karta cepler şeridi eklendi
  (`gorsel/kart._cepler`). Açılış iletileri 3 satıra indi ve cebi başlıkta söyler ("Spot · alım · koşucu cebi · …", "Kaldıraç · açılış ·
  bant cebi · …"); ücret / kira kapanış iletisinde. Bültendeki "kasanın %X'i" artık gerçek pay (önceden kasa_pct × kanıt çarpanı
  yazılıyordu; cep çarpanını ve koşucu cebinin sabit yüzdesini bilmiyordu). Kaldıraç açılış olayına `cep` alanı eklendi.
- Kural kitabı: `cep.aktif` / `kal_cep.aktif` açıklamaları eklendi; seçim eşiği metni ayardan okunur (sabit "%0,5" yazıyordu).
- **Klasör düzeni** (hiçbir şey silinmedi): `belgeler/` (KULLANIM.md, DURUM_arsiv_ekim.md, yeni DURUM_arsiv_kasim_9-13.md — DURUM.md'nin v3
  sıfırlamasından önceki 734 satırı; DURUM.md 2578 -> 1844 satır, bölme öncesi kopya veri/yedek/DURUM_20261128_bolme_oncesi.md);
  `veri/tek_seferlik/` (kodun okumadığı 7 eski döküm); `araclar/README.md` (53 aracın amaca göre dizini; dosyalar TAŞINMADI — birbirini
  içe aktarıyor ve belgelerde yollarıyla geçiyorlar). Dokunulmayan: veri/yedek 19 GB (2 sıfırlama öncesi + son 3 günün yedeği + arşiv
  yedeği; kullanıcı kararı olmadan silinmez), disa_aktarim/ (veri_seti.py çıktısı), settings.json.bak (ayar.py yazar).
- Test: test_v3_sahipsiz'in hıza bağlı üst sınırı 3000 -> 6000 (kıl payı aşılıyordu; izleyici kodu değişmedi). Toplam 87 dosya, 1924.


## 28 Kas 13:00 — tasarım düzeltmesi: AÇIK tema, sade Genel, renkli pikseller, dar Telegram kartı (kullanıcı: "ben yine açık mod istiyorum… iyileştirmemişsin, özellik eklemişsin… kart telefonda görünmüyor")

12:30 kaydındaki koyu "boşluk" teması kullanıcı tarafından REDDEDİLDİ; geri alındı. KURAL DEĞİŞMEDİ. Motor ~13:00.
- **Açık tema geri**: `etre2/web/bosluk.css` silindi; yerine `sade.css` (terminal.css belirteçlerine dokunmaz, yalnız yeni bölümlerin stili).
  `ETRE_TEMA` eşlemesi boş (kanvas renkleri aynen). Telegram görsel paleti de açık temaya döndü (`gorsel/bilanco.py`).
- **Genel sayfası sadeleşti** (çıkarılanlar): altı kutuluk özet ızgarası -> tek **Masalar tablosu** (Spot / Kaldıraç / Toplam × kasa, açık,
  kapanan, bugün, 7 gün; SOL etkisi ve zincir farkı tek dipnot satırı); girişte yalnız toplam + yatırılana göre fark (bugün / 7 gün / açık
  tekrarları kalktı); "Toplam kasa" başlığındaki tekrar eden rakamlar kalktı; cepler dört kısa satır (ad · davranış · 7 g gösterge),
  açıklama paragrafı ipucuna (title) taşındı. Aynı rakam sayfada bir kez yazılır.
- **Uçuşan pikseller renkli** (`alan.js`): açık zeminde dolu kareler; kazanç yeşil, kayıp kırmızı, spot mavi, kaldıraç turuncu, mürekkep
  siyah; "</>" çok renkli, cep kutuları masa renginde.
- **Telegram kartı telefona göre** (`gorsel/mobil.py`, `ciz_kart_mobil`; bot ve /api/kart.png bunu kullanır): tek sütun, 420 px mantıksal
  (çıktı 840 px; yatay pano 2560 px idi ve telefonda rakamlar okunmuyordu), büyük yazı. İçerik: toplam + eğri, masalar tablosu, cepler
  (2×2), en çok oynayan 6 açık işlem ve son 4 kapanan TEK satır. 840 × ~2020 px. Yatay pano `gorsel/kart.ciz_kart` kodda duruyor.
- Hafıza: tasarım tercihi düzeltildi (açık tema; sadeleştir, özellik ekleme; Telegram dar). Testler 87 dosya.


## 28 Kas 13:50 — Telegram kartı S24 Ultra oranında + Genel tek ekran + piksel alanı bütün sekmelerde (kullanıcı: "spotta açık tüm işlemler görünsün, kaldıraç sığdığı kadar, bir tık daha geniş, S24 Ultra ekranına tam otursun, cepleri paylaşma, çift sıra sığdır"; "programda da her şey ana ekrana kaydırmadan sığsın, küçült, kod olayını programın geneline yay")

KURAL DEĞİŞMEDİ.
- **Telegram kartı** (`gorsel/mobil.py`): sabit oran 9 : 19,5 (Galaxy S24 Ultra, 1440 × 3120) — 460 × 997 mantıksal, çıktı 920 × 1994 px.
  İçerik: toplam + eğri, masalar tablosu, açık SPOT işlemlerinin TAMAMI, açık kaldıraç işlemleri sığdığı kadar (sığmazsa en çok
  oynayanlar + "+N işlem daha"; başlıktaki K/Z hepsini içerir), kalan yere son kapananlar. İşlemler iki sütun, tek satır
  (token · L/S · K/Z $ · %). Cepler karttan çıkarıldı (panelde).
- **Genel tek ekran** (`web/sade.css`, `terminal.js genelCiz`): giriş · (masalar | cepler) · (toplam kasa | açık işlemler). Masa blokları
  (grafik, açık / kapanan tabloları) Genel'den çıkarıldı — kendi sekmelerinde duruyor; Genel'de açık işlemlerin iki sütunlu sıkışık özeti
  var (satıra tıklayınca işlem çekmecesi; 16'dan fazlaysa en iyi ve en kötü uçlar). 1440×900 ve 1280×720'de dikey kaydırma 0 (ölçüldü);
  kalan yükseklik eğriye gider.
- **Piksel alanı bütün sekmelerde**: kanvas kalıcı (index.html, #t-govde); Genel'de girişin sağında tam görünür ve tıklanır, diğer
  sekmelerde soluk zemin dokusu (opaklık 0,3). Spot / Kaldıraç sekmesinde o masanın kasa eğrisini ve günlük sonucunu, diğerlerinde "</>"
  şeklini kurar (`Alan.kur`, `alanSekme`).


## 28 Kas 14:00 — panel yeniden tasarımı: SAHNE (kullanıcı: "efekt sadece üstte bir kutu gibi; bir UI uzmanı gibi düşünüp programı baştan tasarla"; "ana sayfada spot ve kaldıracın tüm açık işlemlerini görmek istiyorum, kart kısmı Telegram için"; "bu tasarım dilini programın geneline ve diğer tüm sayfalara uygula")

KURAL DEĞİŞMEDİ; yalnız panel (etre2/web: sade.css, alan.js, terminal.js, index.html). Motor yeniden başlatılmadı (web dosyaları).
- **Sahne**: uçuşan piksel alanı artık bir kutu değil, her sayfanın TAM GENİŞLİKTEKİ üst zemini (kalıcı kanvas, içeriğin arkasında). Sayfa
  başlığı solda sahnenin üstüne yazılır, pikseller sağda o sayfanın verisini çizer: Genel'de toplam kasa eğrisi / cepler / günlük sonuç
  (altındaki düğmelerle seçilir, 24 sn'de bir kendiliğinden döner), Spot ve Kaldıraç'ta o masanın eğrisi, diğer sayfalarda "</>".
  Genel'deki ayrı çizgi grafik KALDIRILDI: eğriyi pikseller çizer (kesin grafikler masa sekmelerinde). 1.500 parçacık.
  (Önceki sürümde kanvas küçük kalıyordu: `left`/`right` ile gerilmiyor, genişlik açıkça verilmeli — düzeltildi.)
- **Genel** tek ekran, kaydırmasız (1440×900 ölçüldü): sahne (toplam + fark) · masalar tablosu | cepler · iki masanın BÜTÜN açık
  işlemleri (çok sütunlu sıkışık ızgara; satıra tıklayınca işlem çekmecesi). Özet "kart" biçimi yalnız Telegram'da.
- **Bütün sayfalar**: aynı başlık düzeni (sol başlık + sağda sahne), ince üst çubuk (46 px), sıkı ölçek (KPI, tablo, kart başlıkları
  küçüldü), içerik tam genişlik. Olay akışı varsayılan KAPALI çekmece ("Akış" düğmesi; seçim hatırlanır).
- Açık kalan: sayfaların İÇ düzenleri (Bekçi, Ölçüm, Lab, Trader, Finans, Kurallar tabloları) yeniden yazılmadı; yalnız ortak ölçek ve
  başlık düzeni uygulandı.


## 28 Kas 14:05 — panel ESKİ HALİNE döndü (kullanıcı: "eski hali çok daha iyiydi, eskiye dön")

- `etre2/web/` bu sabahki (son commit'teki) dosyalara geri yüklendi: index.html, terminal.js, terminal.css, stil.css, ortak.js, canli.js,
  odalar.js, grafik.js (kaynak veri/yedek/web_20261128/, commit ile bayt bayt aynı). `alan.js` ve `sade.css` kaldırıldı; bugünkü yeniden
  tasarım denemelerinin son hali veri/yedek/web_sahne_20261128/ altında duruyor. 12:30, 13:00, 13:50 ve 14:00 kayıtlarındaki PANEL
  değişiklikleri (tema, sahne, cepler tablosu, tek ekran Genel) artık yürürlükte DEĞİL.
- Tek fark: Kaldıraç sayfasındaki kural cümlesinde eşik "%0,5" -> "%1" (yürürlükteki ayar).
- GERİ ALINMAYANLAR (panel dışı): Telegram durum kartı (S24 Ultra oranı, `gorsel/mobil.py`), kısaltılmış açılış iletileri, bültendeki
  gerçek kasa payı, `/api/durum` ve `/api/saglik` içindeki cep alanları, klasör düzeni. Cepler panelde artık görünmüyor (Telegram kartında
  da yok); durumları `/api/saglik -> cep / kal_cep` ve `araclar/olcum_kosucu.py` ile okunur.


## 28 Kas 14:10 — panel kural etiketleri güncel duruma göre (kullanıcı: "buradaki kuralları güncel duruma göre düzelt")

- `durum.kural_ozet` (Genel sayfasındaki masa başlıklarının "giriş / çıkış" etiketleri; panel + kart aynı kaynaktan) cepleri ve yürürlükteki
  sınırları gösterir. KURAL DEĞİŞMEDİ; yalnız gösterim. Motor 14:02.
  * Spot: `boy` çekirdeğin dönem anahtarı çarpanıyla gerçek boyu yazar (%4 yazıp %2 açıyordu); yeni etiketler: dönem anahtarı durumu,
    koşucu cebinin süzgeci (piyasa değeri 150–500 bin $ · puan ≥60 · alım ≥100 $), koşucu boyu / sınırları / bütçesi; çıkışta koşucu
    cebinin kuralı (ana para 2x'te yarım · kademe 4·8·16x · süreli kâr yok).
  * Kaldıraç: `en çok` ve `net yön` yürürlükteki sınırı yazar (anahtar kapalıyken 9 / 4; önce ayardaki 15 / 8 yazıyordu); dönem anahtarı
    durumu ve bant cebi (getiri %0,5–1 · kapalı / açık) etiketleri eklendi.
- Anahtar açılıp kapandıkça etiketler kendiliğinden değişir. Testler 87 dosya, 1924.

- 14:15 (kullanıcı: "kuralları o bölümün altına al, grafikler ve işlemler gözüksün önce"): Genel sayfasındaki masa bloklarında kural
  etiketleri bloğun EN ALTINA taşındı (`terminal.js tarafBlok`, `.b-kural.alt`); başlığın hemen altında kasa, eğri ve işlemler gelir.
- 14:20 (kullanıcı: "çok fazla boşluk var, daralt, her şey alt alta yapışık olsun"): `terminal.css` sonuna SIKI ARALIK bloğu eklendi —
  yalnız boşluklar (sayfa kenarı 32/40 -> 12/24 px, bölüm arası 28 -> 8, özet hücreleri, eğri, masa blokları, işlem satırları 9 -> 3 px,
  etiketler). Yazı boyu, renk ve yerleşim aynı; bütün sayfalar etkilenir. Geri almak için bloğu silmek yeter (önceki dosya
  veri/yedek/web_sahne_20261128/terminal_sikistirma_oncesi.css).
- 14:20 (kullanıcı: "olay akışında da yap aynı sıklığı"): sağ raydaki olay akışı da sıkıştırıldı (`terminal.css` aynı blok: satır 10 -> 4 px,
  kenar 20 -> 12 px).
- 14:25 KONTROL (kullanıcı: "hiç işlem açılmıyor neden"): arıza YOK. Kaldıraç son açılış 11:01; 10:30'dan beri seçili trader'lardan 6
  açılış sinyali: 2 açıldı, 2 'acik_var' (WLFI zaten açık), 2 'kucuk_islem' (trader 11–25 $); cep sınırı reddi yok. AMA şu an 9 açık =
  bugünkü dönem anahtarı sınırı (9): biri kapanana dek yeni kaldıraç girişi 'secim_siniri' ile reddedilecek. Spot son açılış 03:12;
  10:30'dan beri ≥ 3000 $ alımların hiçbiri süzgeçten geçmedi (dusuk_puan 4, kalabalik 4, bant_ust 3, dusen_trend 1, dusuk_likidite 1,
  tekrar_giris 1). Koşucu cebi çalışıyor ama aday az: 3,8 saatte 393 gölgenin 7'si cep süzgecinde — 6'sı aynı token (TIMOTHY; cepten geçti,
  'bant_ust' ×3 ve 'kalabalik' ×3 ile elendi), 1'i pump akışı kaynağı. Öneri (kullanıcı kararı): kaldıraç pozisyon sınırını 15'e geri almak.
- 14:30 KURAL (kullanıcı: "Evet, 15 yap"): `kal_cep.cekirdek_poz_kat_kapali` 0,6 -> **1,0** (panel API, sıcak yüklendi): kaldıraçta dönem
  anahtarı kapalıyken de eşzamanlı pozisyon sınırı 15 (ayardaki `secim_maks_poz`). Tek yön sınırı (anahtar kapalıyken 4) ve bant cebi
  aynen. Neden: 9 açık pozisyon sınırı doldurmuştu, yeni girişler reddedilecekti; sınır kanıta değil ihtiyata dayanıyordu.

## 28 Kas 14:55 — İşlem ayrıntısı çekmecesi ve bülten: işlemin KENDİ kuralı (koşucu cebi), grafik, sıkı aralık

Kullanıcı (meowl #336197, ilk koşucu cebi işlemi): "3000 üstü alımdan aldı diyor ama 354 $'lık almış; grafik daha iyi olsun,
sıkıştır; gruba giden Telegram görselini de düzelt."

**Yanlışlar (hepsi gösterim; işlem kuralı doğru çalışıyordu):**
- `islem_detay.py` açıklaması HER spot işlemde büyük alım kuralının koşullarını (alım ≥ 3000 $, likidite ≥ …) yazıyordu.
  Artık `karar_neden` / `oz.cep`'e göre: koşucu cebi (piyasa değeri bandı, puan, alım ≥ 100 $ + girişteki değerler + cebin çıkış
  kuralı), genç havuz pilotu, büyük alım. `KURAL_TR`'ye `cep_kosucu` eklendi; Hikâye'de ham `cep_kosucu` yerine "koşucu cebi".
- Çekmece grafiği ve lejantı genel kuralın seviyelerini (ana para 1,5x) gösteriyordu; uç artık işlemin `olcek`'ini verir
  (koşucuda 2x). Kaldıraç açıklamasındaki "teminat kasanın 1/15'i" yanlıştı -> gerçek teminat ve formül; bant cebi satırı.
- Telegram bülteni (`gorsel/bulten.py kural_seviye`, `telegram/bot.py`): koşucu işleminde stop/ana para/kademe genel kuraldan
  yazılıyordu (1,5x · 3·6·12x) -> cebin kuralı (2x · 4·8·16x). "Kasa payı %1" yuvarlaması -> %0,7; "%0,7'i ile" ek hatası
  giderildi; kaldıraç bant cebi başlığı/açıklaması eklendi.

**Grafik (`web/grafik.js mum`, yalnız `yuzde` ayarıyla = çekmece):** çizgi girişin kârlı tarafında yeşil, zararlı tarafında kırmızı
(short'ta ters) + girişe kadar hafif dolgu; sağ eksen girişe göre %; güncel % eksen boşluğunda renkli kutu; trader etiketi
alta alındı (giriş etiketiyle çakışıyordu); yükseklik 300 -> 210 px. **Çekmece** `terminal.css` SIKI ARALIK bloğunda sıkıştırıldı.

Testler 87 dosya / 1924 geçti. Motor 14:50'de yeniden başladı; sonraki küçük düzeltmeler (bülten metni) bir sonraki
gözetmen turunda yüklenir.

## 28 Kas 15:25 — Açık kaynak yayını güncellendi (cepler) + gizli veri temizliği

- Yerel commit `423a4d3` (EtreV2, uzak depo yok). Yayın kopyası `etre-acik-kaynak` eşitlendi, GitHub'a gönderildi (`9fd5ef9`, main):
  README ve tanıtım sayfası (docs/index.html) baştan yazıldı; gerçek para sonuçları (15-28 Kas), cepler tablosu, yeni panel ve kart görseli;
  `settings.example.json` DEFAULTS + gizli olmayan canlı kural değerlerinden yeniden üretildi (sim modunda başlar).
- **Tarama gerçek sızıntı yakaladı (yayına ÇIKMADAN):** `tests/test_15kas_pano.py` içinde kendi Solana ve Hyperliquid adreslerimiz,
  `tests/test_17kas_kal_cekim.py` içinde ana cüzdanın ilk 6 karakteri, günlükte Telegram yönetici kimliği, iki dosyada kişisel klasör yolu.
  Hepsi örnek değerlerle değiştirildi (kaynakta da). Tarama: settings değerleri (yedekler dahil), `/api/cuzdan` adresleri, DB'deki
  bütün işlem imzaları ve çekim hedefleri (320 değer), adreslerin kısaltılmış biçimleri, genel anahtar desenleri -> yayında bulgu yok
  (yalnız herkese açık USDC ve token mint adresleri).
- Yayın kopyasında testler: 87 dosya / 1924 geçti.

## 28 Kas 16:10 — Dış depolardan alınanlar: gizli veri kancası, şans/beceri ölçümü, resmî SDK ile imza karşılaştırması, DuckDB

Kullanıcı: "işe yarayacak GitHub repoları… hepsinden bizim sisteme katabildiklerini ekle." Motor koduna (etre2/) DOKUNULMADI;
hepsi araç, test ve yayın düzeni. Dış paketler motorun ortamına değil ayrı `.venv-arac` ortamına kuruldu (cüzdan anahtarlarının
olduğu süreçte yeni bağımlılık yok).

**1. Gizli veri (gitleaks + kendi taramamız).** `araclar/yayin_tara.py` kalıcı araç oldu; yayın deposuna pre-push kancası kuruldu
(tarama + gitleaks 8.30.1, resmî sürüm, sağlama toplamı doğrulandı; `FomBot/araclar-dis/gitleaks/`). İlk çalıştırmada BUGÜNKÜ
gönderimde gözden kaçan bir şey yakaladı: `araclar/arsiv/yamalar/yama_kaynak_kapisi.py` ham haliyle (kişisel klasör yolu) yayına
çıkmıştı (eşitleme temiz sürümün üstüne yazmış; önceki elle taramam `arsiv/` süzgeciyle `araclar/arsiv/`'i de dışlamıştı). Temiz
sürüm geri kondu (kaynakta da), gönderildi (`8a34059`). Anahtar/cüzdan değil, klasör yolu; git geçmişinde `9fd5ef9`–`817cd48`
arasında duruyor. gitleaks bütün geçmişte anahtar bulmadı.

**2. Şans mı, beceri mi? (`araclar/istatistik.py`, `araclar/olcum_sans.py`).** Seçim yanlılığı düzeltmeli istatistikler
(Bailey & López de Prado). İlk ölçüm (14 gün penceresi, 206 aday, 50 seçili):
- Tek başına bakınca seçililerin 29/50'si "kanıtlı" (PSR ≥ 0,95); 206 adayın en iyisinden şans eseri beklenen SR = 1,07 ve
  bunu aşan seçili trader 0/50 (DSR ≥ 0,95 yok; en yükseği 0,91, 11 turla).
- Öte yandan Benjamini–Hochberg (yanlış keşif %10) 206 adayın 28'ini "şansla açıklanamaz" buluyor: havuzda sıfırdan farklı bir
  şey var, ama HANGİ trader olduğu 10–30 turla ayırt edilemiyor.
- Kendi masalarımız: spot SR −0,07 (PSR 0,30); kaldıraç gerçek para SR +0,055 (PSR 0,78), SR > 0 demek için ~780 işlem gerek (elde 166).
- UYARI (yöntem): DSR tutucudur — adaylar arası SR dağılımının tamamını şans sayar (gerçek beceri farkı varsa çıtayı fazla
  yükseltir); turlar ±%10 kırpık ve aynı trader'ın turları bağımsız değil. Karar ölçütü değil, "ne kadar emin olamayız" göstergesi.
  KURAL DEĞİŞMEDİ. Olası kural fikri (kullanıcı kararı, kanıtla): seçimde en az tur sayısını artırmak ya da SR'ye göre sıralamak
  — önce gölgede iki yarılı ileri test ister.

**3. Resmî Hyperliquid SDK ile karşılaştırma (`tests/test_28kas_istatistik.py`, araç ortamında 46 test).** `tel()` ==
`float_to_wire`, `eylem_hash` == `action_hash`, emir ve kaldıraç imzaları (`l1_imza`) resmî imzayla BİREBİR aynı; emir eylemi alan
sırası dahil aynı; çekim ve sınıf aktarımı imzaları SDK imzalayıcısıyla aynı (SDK `signatureChainId` olarak 0x66eee yazar, biz
0xa4b1; alan serbesttir, hata değil). Motor ortamında SDK olmadığı için bu bölüm atlanır (20 test).

**4. DuckDB (`araclar/duck.py`).** Canlı SQLite'ı salt okunur bağlar. Dürüst not: bağlı SQLite üzerinde hız kazancı YOK (aynı
sorgu 0,67 sn / SQLite 0,60 sn); kazanç sorgu rahatlığı (GROUP BY ALL, median, pencere işlevleri).

**Bakıp eklemediklerim:** litestream (Windows desteği doğrulanmadı, yedeklere dokunma talimatı var); lightweight-charts (panel
grafiğini değiştirir, onay ister); pump.fun referansı (dinleyicimiz zaten aynı yöntemi kullanıyor: logsSubscribe + olay çözme;
"bacak geride" uyarıları çözümleme değil ücretsiz RPC gecikmesi); freqtrade ileri bakış denetimi (bizde karşılığı gölge kolları
ve ön kayıtlı testler; ayrı bir denetim aracı yazılmadı); küçük depolar (evidence-deflator, skill-backtest-overfit, purgedcv)
KURULMADI — formüller kamuya açık makalelerden kendi kodumuzla yazıldı.

## 28 Kas 16:25 — Ters yön sinyali: kapatıp dönmek daha mı iyi? (ölçüm; kural değişmedi)

Kullanıcı: "shortumuz varken long sinyali geliyor, kapatıp açmıyoruz; longu açan trader daha iyiyse dönmek gerekmez mi, ilk gelene
göre açmak işi tesadüfe bırakmak olmuyor mu?" Kod: coin başına tek pozisyon (Hyperliquid tek net pozisyon tutar); açıkken gelen
seçili sinyal yönüne bakılmadan `acik_var` ile atlanır (14 günde 362). `araclar/olcum_ters_yon.py`: gerçek dönemde atlanan 110
seçili sinyalin 44'ü TERS yöndeydi (21 farklı pozisyon, 12 coin). dön = yeni yönün 'canli' gölge getirisi − kalan pozisyonun o
andan sonraki getirisi − ek maliyet (kaldıraçsız):
- hepsi: ort −%0,63 (H1 +0,84 / H2 −2,11), GA[−5,75, +1,63], en iyi 3 coin hariç −%2,47, artı 23/44
- pozisyon başına yalnız ilk ters sinyal: n 21, ort −%2,04, GA[−6,04, +0,76]
- ters sinyali veren trader (BUGÜNKÜ puanla) daha yüksek puanlıysa: n 19, 7 coin, ort +%1,42 (iki yarı artı) ama GA[−2,59, +3,11]
  ve en iyi 3 coin hariç −%2,91; daha düşük puanlıysa −%2,20. Bugünkü puan ileri bakış taşır.
Sonuç: dönmenin daha iyi olduğuna dair kanıt YOK; ortalama hafif eksi, güven aralığı sıfırı kapsıyor. "Daha iyi trader dönerse"
alt kümesi yönce umut verici ama 19 gözlem / 7 coin ve genişlik şartını geçmiyor. Kural değişmedi; araç duruyor, ~40+ yeni ters
sinyal birikince (≈ 2–3 hafta) yinelenecek. Kural olursa doğru biçimi: yalnız sinyal ANINDAKİ seçim ortalaması açıkça daha yüksek
trader için dönmek (o değer şu an kaydedilmiyor; ölçmek için sinyalin `ekstra`sına yazılması gerekir — motor değişikliği, yapılmadı).

## 28 Kas 16:35 — Seçimde daha uzun geçmiş / daha güçlü kanıt şartı: ileri test (kural değişmedi)

`olcum_secim_pencere.py --gun 14` (yeni varyantlar; ölçüt koşmadan önce araca yazıldı: toplam, iki yarı, en iyiler hariç, ≥5 seçili/gün).
Canlı kural 14 g / 10 tur / açık dahil: 696 tur, ort +%0,421 (H1 +0,659 / H2 +0,275), TOPLAM +293 puan.
- **Daha çok tur şartı işe YARAMIYOR, kötüleştiriyor:** 14 g / 15 → +140 puan, / 20 → +149, / 30 → +76 (H2 eksi).
- **Kanıt gücü şartı da yaramıyor:** PSR ≥ 0,90 → +279; ≥ 0,95 → +192; ≥ 0,99 → +53. t istatistiğine göre ÜST üçte bir en kötü
  (+%0,065), alt ve orta daha iyi (+%0,81 / +%0,78). Yani "istatistiksel olarak en kanıtlı" trader'lar ileride en az kazandıranlar
  (çok işlem yapan, işlem başı kenarı küçük olanlar). olcum_sans.py'nin düşündürdüğü hipotez REDDEDİLDİ.
- **Beklenmeyen bulgu, pencere uzunluğu:** her tur şartında pencere uzadıkça sonuç iyileşiyor (7 g < 14 g < 21 g < 30 g).
  30 g / 5: +%0,668 GA[+0,30, +1,04]; 30 g / 10: +%0,732 GA[+0,37, +1,16] (H1 +0,58 / H2 +0,84), +524 puan; 30 g / 20: +%0,616.
  Ön kayıtlı 12 varyanttan dört ölçütü birden geçen tek varyant 30 g / 20 / açık dahil (+%0,550, H1 +0,73 / H2 +0,44, +329 puan);
  30 g / 10 / açık dahil koşulmadı.
- Sınırlar: tek 14 günlük dönem; arşiv 45 günlük olduğu için 30 günlük pencere ilk kez ölçülebildi; 12+ varyant denendi.
  Tek varyantın geçmesi kanıt değil, ama pencere uzunluğundaki TEK YÖNLÜ sıra (dört pencere × üç tur şartı) tesadüfe benzemiyor.
KURAL ADAYI (kullanıcı kararı): `kaldirac.secim_gun` 14 → 30 (sıcak ayar; tur şartı 10 kalır). Uygulanmadı.

## 28 Kas 16:45 — Üç kural değişikliği CANLIDA (kullanıcı: "her şeyi test edip hiçbir şeyi değiştirmiyoruz; mantıklıysa yapılmalı")

Kullanıcının eleştirisi haklı: yeni fikirlerden kanıt isterken mevcut kuralların da kanıtı olmadığını hesaba katmıyordum
(olcum_sans.py: iki masada da kâr kanıtı yok). Bundan sonra ölçüt "yenisi kanıtlı mı" değil, "eldeki bilgiyle hangisi daha
mantıklı"; mantıklı olan uygulanır, sonuç canlıda izlenir, kötü çıkarsa geri alınır.

**1. Kaldıraç — ters sinyalde dönüş** (`kaldirac/masa.py _ters_don`, ayar `kaldirac.ters_don` açık, `ters_don_fark` 0,005).
Aynı coinde ters yönde açık seçim pozisyonu varken, sinyali veren trader'ın seçim ortalaması pozisyonun trader'ınınkinden en az
0,5 puan yüksekse pozisyon `ters_sinyal` ile kapatılır ve yeni yönde açılır. Aynı yön / daha iyi olmayan trader: eskisi gibi
`acik_var`. Dönüş, yeni sinyal bütün giriş süzgeçlerini geçtikten sonra yapılır (süzgece takılırsa pozisyon kapatılmaz); eski
trader seçimden düşmüşse seçili trader döndürür; her dönüş bir öncekinden daha iyi trader istediği için gidip gelme olmaz; bant
cebi ve elle açılan pozisyonlar kapsam dışı. Gerekçe: "ilk gelen kalır" ölçülmüş bir kural değildi; ölçümde daha yüksek puanlı
trader'ın ters sinyali yönce artıydı (n 19, +%1,42). 11 test (`tests/test_28kas_ters_don.py`).

**2. Kaldıraç — seçim penceresi 14 → 30 gün** (`kaldirac.secim_gun`, sıcak ayar, komut #73). İleri test (14 gün, açık dahil):
30 g / 10 tur +%0,725 (H1 +0,741 / H2 +0,715), GA[+0,35, +1,13], +534 puan, seçili/gün 74; canlı 14 g / 10 tur +%0,512
(H1 +0,774 / H2 +0,352), +352 puan, seçili/gün 51. Pencere uzadıkça her tur şartında iyileşme (14 < 21 < 30). Mantık: trader
başına daha çok veri. Yan etki: seçili trader sayısı ~%45 artar -> daha çok işlem.

**3. Spot — koşucu cebinin sınırları** (sıcak ayar, komut #72). Kullanıcı: "günde 1 işleme düştük." Sayım (7 gün gölge): cebin
MEVCUT süzgecinden günde ~14 farklı token geçiyor, kopya kolu ort +%6,6 (n 46); işlemi kısan süzgeç değil sınırlardı (günde 3,
en çok 3 açık). Süzgeci genişletmek ortalamayı düşürüyor (puan ≥45: +%1,1; mcap 2M'e kadar: −%0,8) -> süzgeç AYNI kaldı, sınırlar
açıldı: günde 3 → 10, en çok açık 3 → 8, boy %0,7 → %1,0 (anahtar açıkken günde 15 / 12 açık). En kötü gün: 10 × %1 × %40 stop
≈ kasanın %4'ü; cebin toplam zarar bütçesi (0,15 SOL) aynı.

Testler 89 dosya / 1955 geçti; motor 16:21'de yeniden başladı.

## 28 Kas 17:25 — Toplu bakış (ret nedenleri + çıkış kolları) ve KALDIRAÇTA AKTİF ÇIKIŞ canlıda

Kullanıcı: "30/10 sonucu oradaymış ama görmemişsin; kim bilir daha neler var. Tek bir alana kısılıyorsun, kurallara kendin yazıp
kendin güveniyorsun, çık şu kalıplardan." Tek tek ayar ölçmek yerine `araclar/olcum_red_firsat.py`: her ret nedeninin reddettiği
sinyallerin gölge sonucu ve bütün çıkış kolları, iki masa, 14 gün.

**Kaldıraç — asıl bulgu çıkış kuralında (haftalardır gölgede duruyordu, bakılmamıştı).** Aynı 329 seçili sinyal (21 gün, eşli):
| kol | ort | H1 / H2 | en iyi 3 coin hariç | toplam |
| 'ana' (aktif yönetim: stop, süreli kâr/stop, zirve) | +%0,628 | +0,27 / +0,98 | +%0,267 | +206 puan |
| 'sure_yok' (aynı, süreli stop yok) | +%0,546 | +0,14 / +0,95 | +%0,166 | +180 |
| 'canli' (CANLI kural: yalnız ayna + %15 stop + 48 sa) | +%0,166 | −0,47 / +0,79 | −%0,263 | +55 |
| 'ayna_saf' (yalnız ayna, stop %90) | −%0,430 | −1,12 / +0,26 | −%1,031 | −141 |
Bütün 16.011 gölgede de sıra aynı ('ana' −0,113, 'canli' −0,162, 'ayna_saf' −0,378; iki yarıda). 'ana' kolunun çıkışları (14 gün,
seçili): trader kapattı 267 (+%1,07), süreli kâr 42 (+%5,54), stop 28 (−%8,78), süreli stop 26 (−%5,67), zirve 8 (+%6,95).
Yani kazandıran şey saf kopya değil, kârı kilitleyen ve bayat zararı kesen yönetim.

**Uygulandı:** `kurallar.kaldirac_aktif` + `masa.izle` (ayar `kaldirac.secim_aktif_cikis`, açık). Gölge trader'ın kaldıracıyla
(en çok 5x) tutulur, biz 2x'teyiz; aynı FİYAT hareketinde tetiklensin diye eşikler f = bizim kaldıraç / gölge kaldıracı ile
ölçeklenir (5x trader: stop fiyat −%6, 24 sa'te +%2 / 48 sa'te +%1 süreli kâr, 12/24/48 sa'te −%5/−%3/−%1 süreli stop, zirve
+%8 sonrası %45 geri verince). Kısmi 'ana para' satışı kapalı (pozisyon borsanın en küçük emrine yakın; gölgede hiç tetiklenmedi).
%15 fiyat stopu dış sınır olarak duruyor; 48 sa sınırı kalktı (168 sa); trader kapatınca / azaltınca çıkış aynen. Önizleme: açık
10 pozisyonun hiçbiri hemen kapanmıyor (WLFI −%10,4 teminat, stopu −%12). Panel etiketleri, işlem ayrıntısı ve bülten güncellendi.
12 yeni test; toplam 89 dosya / 1967.
Not: gölgedeki 'canli' kolu artık canlı kuralın ikizi DEĞİL (eski kuralı ölçmeye devam ediyor); canlının ikizi 'ana'.

**Kaldıraç ret nedenleri (seçili sinyaller, 'canli' kolu):** açılanlar +%1,22 (n59); net_siniri +%1,00 (n22; H1 +3,4 / H2 −1,4);
acik_var +%0,29 (n110); kucuk_islem −%0,28 (n64); asiri_inanc −%0,51 (n17); asiri_fonlama −%0,09. Süzgeçler kötüyü eliyor;
net yön sınırı iyi işlemleri de eliyor ama 22 işlem ve yarılar ters -> dokunulmadı.

**Spot:** gizli kazanan çıkmadı. Bütün ret nedenlerinin reddettikleri ekside (kucuk_alim −%6,9 n5881; genc_havuz −%17; dusen_trend
−%6,1; dusuk_puan −%3,5); açılanlar da −%5,1 (n42). 'dip3' kolunun +%6,4'ü (n13.292) bilinen yanılsama: okunan dip fiyatından
alınamıyor (gerçek teklifli 'dipq' en iyi 3 hariç −%7,4). Artıda görünen `:akisgec` / `:fiyatsiz` ekli kollar bozuk ölçüm etiketli
kayıtlar. Spotta bugünkü tek artı küme koşucu cebinin süzgeci (+%6,6, n46) -> sınırları açıldı (16:45 notu).

## 28 Kas 17:50 — "Sistemi kontrol et" artık derin rapor (`araclar/tam_kontrol.py`)

Kullanıcı: "çok basit kontroller yapıyorsun; cepler, durumlar, işlemler, yaptıklarımız ne durumda, işlemler ne yapmış, ne
yapabilirdi…" Yeni araç beş bölüm üretir (A cepler · B değişikliklerin izi · C kapananlar: zirve, yakalanan pay, gölge kolları ·
D açıklar ve kurallara uzaklık · E kaçanlar); CLAUDE.md'deki kontrol tanımı buna göre değişti. İlk koşunun bulguları:
- Kaldıraç, son 24 sa: 18 kapanış +9,88 $; görülen zirvenin %50'si yakalandı. Sonucun yarısından fazlası tek işlem (WLFI short +%55).
  ZRO 48 sa sınırıyla +%3,4'te kapanmış, 'ana' kolu +%9,3 almış -> bugün kaldırılan 48 sa sınırının somut örneği.
- Kaldıraçta 7 günde 10 stop −15,88 $ (toplam kârın tamamına yakın); aktif çıkış yüksek kaldıraçlı trader'larda stopu fiyatta −%6'ya çekiyor.
- Spot, son 24 sa: 2 kapanış −0,024 SOL; GTA6 +%13,6 zirve gördükten sonra −%17 ile kapandı (çekirdekte 1,5x'in altında kâr koruması yok).
- Spot kaçanlar: reddedilip 2x yapan 8+ token var ama neredeyse hepsi piyasa değeri < 50 bin $, likiditesi 0 (bağlanma eğrisinde),
  yaşı < 1 saat. Bu dilimin 7 günlük ortalaması −%13, tokenların %22'si −%50'nin altında, 2x oranı %1,8. Boyutlara göre tabloda
  (piyasa değeri, puan, alım tutarı, kaynak, yaş) 7 günde ARTI ortalamalı tek dilim yok; sıfıra en yakın: puan 60–75 (−%1,2),
  piyasa değeri 500k+ (−%0,9 / +%0,4), yaş 7 gün+ (−%3,2).
- Cepler: dört anahtar kapalı; kaldıraç çekirdeği açılmaya en yakın (ort +%0,2, en iyi 3 coin hariç −%0,08).

## 28 Kas 18:10 — Kaldıraç işlem boyu iki katına (kullanıcı onayı: "Evet, büyüt")

`risk.pilot_carpan_kaldirac` (yeni ayar; 0 = genel pilot çarpanı) = 1,0 (komut #75). Kaldıraç masasında pilot boyu ×0,5 -> ×1,0:
pozisyon başı teminat kasanın %2,5'i -> %5'i (~8 $ -> ~13 $; kasa 258 $, bölen 15 × marj oranı 0,5 aynı). Spot DEĞİŞMEDİ (×0,5).
Gerekçe: kaldıraç kasasının %68'i boştaydı; "kanıt oluşana kadar yarım boy" ölçülmüş bir kural değil, benim koyduğum varsayılandı
ve kanıt düzeyi ~780 işlem istiyor (olcum_sans.py). En kötü durum: 15 pozisyon aynı anda stop olursa ~59–72 $ (kasanın %23–28'i);
önce bunun yarısıydı. Yalnız YENİ açılan pozisyonlar büyük boyla açılır; açık 10 pozisyon eski boyda kalır. Zayıf (×0,25) ve
düşüş (zirveden %10 geride ×0,5) çarpanları aynen çalışıyor. Geri almak: ayarı 0 yap. Testler 89 dosya / 1967; motor 16:58'de
yeniden başladı.

## 28 Kas 18:25 — Spot: 10 dakikalık "kalabalık" süzgeci KAPATILDI (`spot.maks_uzlasi` 4 -> 0)

Kullanıcı (olay akışında art arda `kalabalik (8–10 trader / 10 dk)` retleri): "Kalabalıklara niye girmiyoruz, mantıklı mı? Bir şeye
çok giren varsa iyi bir tokendir belki." Kural 26 Eki'den: son 10 dk'da 4+ başka izlenen trader aldıysa "geç kaldık" diye girme
(o günkü kanıt: 4+ kişi ana defterde −%14, diğerleri −%5).
Bugünkü ölçüm (21 gün, alım ≥ 3000 $, gerçek teklifli 'kopya' kolu, token başına ilk sinyal; son 10 dk'daki BAŞKA trader sayısı):
| başka trader | token | ort | H1 / H2 | 2x+ |
| 0 | 68 | −%0,6 | −0,1 / −1,2 | %1,5 |
| 1 | 36 | −%7,1 | −9,3 / −4,9 | 0 |
| 2–3 | 26 | −%18,7 | −15,2 / −22,2 | 0 |
| 4–7 | 20 | +%2,9 | +10,8 / −5,1 | 0 |
| 8+ | 19 | +%1,5 | +17,6 / −13,0 | %5,3 |
Reddettiğimiz 4+ dilimi, girdiğimiz dilimlerden KÖTÜ DEĞİL (ortalaması daha iyi; en kötüsü 1–3). Eski kanıt bugün tutmuyor; kural
iyi tokenları eliyordu. Geç kalma riskini zaten fiyat bandı (`bant_ust`) kesiyor. Alım ≥ 500 $ kümesinde kalabalık sayısı fark
yaratmıyor (hepsi −%4…−%12). Okunan fiyatlı 'ana' kolu 8+ için +%27,8 gösteriyor ama hızlı hareket eden tokende okunan fiyat
alınamayabilir; karar gerçek teklifli kola göre verildi. Uyarı: 4+ dilimi 39 token, yarılar ters işaretli; "kazandırır" kanıtı
değil, "elememiz için neden yok" kanıtı. 24 saatlik kalabalık kuralı (30+ trader) duruyor. Sıcak ayar, komut #76.

## 28 Kas 19:10 — BÜTÜN GİRİŞ KURALLARININ DENETİMİ (`araclar/olcum_kural_denetim.py`) + bir önceki kararımın düzeltilmesi

Kullanıcı: "kuralların hepsine baştan baksana, tek tek söylemek zorunda mıyım; yine hatalı bir işin çıktı, sürekli ben fark
etmek zorunda kalıyorum." İki masanın bütün ret nedenleri koddan çıkarıldı (spot 30+, kaldıraç 15) ve 21 günlük gölgeyle sınandı.

**YÖNTEM DERSİ (kendi hatam).** 18:25'te 10 dk kalabalık süzgecini "elenen dilim kötü değil" diye kapattım; ölçümü YANLIŞ kümede
yapmışım (3000 $ üstü BÜTÜN gölgeler). Doğru küme, kuralın gerçekten reddettiği sinyaller (önceki bütün süzgeçleri geçmiş olanlar):
`kalabalik` ile reddedilen 17 token, kopya kolu −%13,4 (H1 −13,6 / H2 −13,2; en iyi 3 hariç −%24,6) — açılanlar −%1,0. Kural
koruyormuş; GERİ AÇILDI (`spot.maks_uzlasi` 0 -> 4, komut #77). Aynı tuzak likiditede de çıktı: genel gölgede 30–100 bin $ kötü
görünüyor (−%7…−%9), oysa AÇILAN işlemlerde en iyi dilim o (gölge +%10,8 iki yarı artı; gerçek 7 işlem +0,08 SOL), 100 bin–1 M
ise zararda (gölge −%11,2; gerçek 55 işlem −0,19 SOL). Bundan sonra bir kuralı kaldırma / koyma kararı, o kuralın gerçekten
elediği (ya da ekleyeceği) sinyallerin sonucuna bakılarak verilir; genel dilim tablosu yalnız yön gösterir.

**SPOT kuralları (ölçüt: kuralın reddettiği sinyallerin beklenen getirisi artıda mı?)**
| kural | reddedilenlerin sonucu | karar |
| alım ≥ 3000 $ | 500–1000 $ −%7,5 · 1000–3000 $ −%8,4 (3000+ −%2,4 / −%0,4) | kalır |
| likidite ≥ 30 bin $ | −%11,6 (n54) | kalır |
| likidite ≤ 1 M $ | −%5,2 (n11) | kalır |
| trader puanı ≥ 45 | −%12,3 (n45) | kalır |
| havuz ≥ 7 gün | 1–24 sa −%16,8 · 1–7 gün −%17,8 · genc_havuz −%17,2 | kalır |
| düşen trend | −%3,3 (n22) | kalır (zayıf) |
| yükselen trend (≥ %10) | %10–50 dilimi −%9,1 | kalır |
| zincir-pump kaynağı | −%16,5 (n15) | kalır |
| kalabalık 10 dk (4+) | −%13,4 (n17) | GERİ AÇILDI |
| açık var / tekrar giriş / bant / güvenlik | n < 8 ya da nötr | kalır |
| taze_degil, genç pilot | zaten kapalı | — |
Spotta reddettiklerimizin hepsi ekside: kaldırılacak kural yok. Açılanlar da −%1,0 (en iyi 3 hariç −%10,7).
Aday (uygulanmadı): alım / likidite oranı %3–6 dilimi çekirdek benzeri kümede +%14,4 (n66; H1 +16,6 / H2 +12,1; en iyi 3 hariç
+%7,7; iki alım tutarı diliminde de artı) AMA gerçek 13 işlem −0,06 SOL ve komşu dilimler ekside (tek tatlı nokta = şüpheli).

**KALDIRAÇ kuralları ('ana' kolu = canlı çıkışın ikizi; seçili 336 sinyal, ort +%0,6)**
| kural | reddedilenlerin sonucu | karar |
| işlem tutarı ≥ 250 $ | +%0,8 (n67; H1 +1,3 / H2 +0,3); < 250 $ dilimi +%0,8 (n87) | 250 -> 50 $ (komut #77) |
| trader hesabı ≥ 1000 $ | −%4,5 (n8); dilim −%2,3 (n15) | kalır |
| inanç < 1,5 kat | dilim −%1,1 (n49, iki yarı eksi) | kalır |
| aleyhe fonlama > %0,05/sa | +%0,6 ama 3 coin, GA[−10, +1,2] | kalır |
| net yön sınırı | +%0,7 (n22; yarılar +2,3 / −0,9) | kalır (risk kuralı) |
| pozisyon sınırı | −%1,9 (n12) | kalır |
| açık var | +%0,6 (n114) | kalır (tek coin tek pozisyon; ters yönde dönüş kuralı var) |
Gözlem (kural değil): 100 bin $+ hesaplar −%0,1 (n71), 1–10 bin $ hesaplar +%1,0 (%74 kârlı); 10.000 $+ işlemler +%0,1.

## 28 Kas 19:50 — Çapraz tarama: kurallara dilim dilim bakış (`araclar/olcum_capraz.py`) + büyük hesaba yarım boy

Kullanıcı: "3000 $ üstünde kalabalıkta sorun yoksa yalnız orada gir; tüm sisteme tek kural uygulamak zorunda değilsin,
parçalayabilirsin. Bu gözle tüm kurallara geri bak." Bütün ölçüler ikişer ikişer çaprazlandı (spot 10 ölçü, 500 hücre; kaldıraç
8 ölçü, 178 hücre). Sağlam hücre ölçütü: n ≥ 25, ortalama > 0, iki yarı > 0, en iyi 3 hariç > 0, güven aralığı alt ucu ≈ ≥ 0.
Bulunan her hücre ayrıca GERÇEK işlemlerle çapraz kontrol edildi.

**Kalabalık × 3000 $ sorusunun cevabı:** kalabalık kuralı zaten yalnız 3000 $ üstü (çekirdek) sinyallere uygulanıyor. 3000 $
üstü kalabalık tokenlerde iyi görünen sayılar (4–7: +%2,9; 8+: +%1,5; yarıları ters işaretli) DİĞER süzgeçlere takılan sinyallerden
geliyor (genç havuz, düşük puan…); bütün süzgeçleri geçip yalnız kalabalık yüzünden elenenler −%13,4 (n17, iki yarı). Çapraz
taramada kalabalık içeren hiçbir hücre sağlam çıkmadı; "kalabalık 8+ × satış > alış" en kötü hücrelerden (−%20). Girilecek bir
kalabalık dilimi bulunamadı.

**SPOT: 500 hücrede sağlam artı hücre SIFIR.** Yakın iki hücre: likidite 100 bin–1 M × son 5 dk alış 1–2 kat (+%5,1; H2 −1,0),
puan 75+ × havuz < 1 sa (+%8,2 iki yarı artı ama en iyi 3 hariç +%0,06, GA alt ucu −%9,5). En kötü hücreler alım/likidite oranı
≥ %6 çevresinde (−%20…−%26, n96) — ama açılan işlemlerde aynı dilim n6–10 ve gerçek 2 işlem +0,11 SOL: kural konmadı.
Çapraz kontrol tablosu (açılanların gölgesi ↔ gerçek): oran %3–6 gölge +%15,8 ↔ gerçek 13 işlem −0,06 SOL; piyasa değeri 2 M+
gölge −%8,8 ↔ gerçek 47 işlem +0,06 SOL; 500 bin–2 M gölge +%7,9 ↔ gerçek 18 işlem −0,16 SOL. Gölge ile gerçek bu örnek
büyüklüğünde BİRBİRİNİ TUTMUYOR -> spotta dilime özel kural için dayanak yok.

**KALDIRAÇ: gölgede 28 sağlam hücre, gerçek işlemle tutan 1.** Gölgede öne çıkanlar: inanç 0,5–1,5 (+%1,26), hesap < 10 bin $
(+%0,66, %70 kârlı), trader 3–5x (+%1,04), short × gece saatleri. Gerçek 166 işlemde: inanç 0,5–1,5 −%0,56 (n40, −2,81 $) ->
TUTMUYOR; hesap < 10 bin −%0,07 -> tutmuyor; trader 3–5x +%0,32 (H1 −1,7) -> zayıf. İki kaynakta da aynı yönde olan tek dilim:
**hesap ≥ 100 bin $** (gölge −%0,1 n71; gerçek −%1,04 n26, −2,59 $; diğer 140 gerçek işlem +14 $).
UYGULANDI (dilime özel boy): `kaldirac.buyuk_hesap_usd` 100000, `buyuk_hesap_kat` 0,5 -> büyük hesaplı trader'ın işlemi yarım
boyla kopyalanır (elenmez). 4 yeni test; toplam 89 dosya / 1971.
Short > long farkı iki kaynakta da var (gerçek short +%1,16 / long −%0,83) ama bu dönemin piyasa yönü; kural yapılmadı.

Yöntem notu: çapraz tarama çok hücre dener; bir hücre ancak gölgede sağlamsa VE gerçek işlemlerde aynı yöndeyse kural olur.

## 28 Kas 20:25 — Koşucu cebi boyu çekirdekle aynı (%1 -> %2)

Kullanıcı: "keşke DEXDATA ve meowl işlemlerini normal tutarda açmış olsaydık." Bugünkü üç koşucu işlemi: meowl 0,0213 SOL (1,51 $)
şu an x1,10 (zirve x1,42); DEXDATA 0,0305 SOL (2,16 $) şu an x1,36 (zirve x1,64); hello 0,0306 SOL, trader sattı −%17 (−0,0052 SOL).
Çekirdek işlem 0,061 SOL (4,33 $) ile açılıyor; koşucu bunun üçte biri–yarısıydı.
`cep.kosucu_boy_pct_tohum` 1,0 -> 2,0 (çekirdeğin bugünkü boyu: %4 × pilot 0,5); anahtar açılınca `kosucu_boy_pct` 1,5 -> 3,0. Komut #78.
Risk: en çok 8 açık × %2 × %40 stop = spot kasasının %6,4'ü; günde 10 işlemin hepsi stop olursa %8. Cebin toplam zarar bütçesi
(0,15 SOL ≈ kasanın %5'i) aynı: dolunca cep yeni giriş almaz. Açık iki pozisyon eski boyda kalır. Cebin 7 günlük gölge göstergesi
ort +%2,7, en iyi 3 token hariç −%11,6 (kazanç birkaç koşucudan geliyor; bu yüzden bütçe sınırı önemli).
Not: koşucu kuralında 2x'in altında kâr koruması yok (DEXDATA x1,64'ten x1,36'ya geri verdi); dokunulmadı.

## 28 Kas 20:50 — Koşucu cebine 2x altı KÂR KİLİDİ (kullanıcı onayı)

`kurallar.KOSUCU_KILIT = ((1.3, 1.03), (1.6, 1.25))`, `SpotKural.kilit`, `spot_adim`. Koşucu kuralında ana para (2x) öncesi koruma
yoktu (DEXDATA x1,64 -> x1,26; meowl x1,42 -> x1,08; stop x0,60'ta). Erken satış YOK (4·8·16x hedefi durur); yalnız taban yükselir:
zirve ≥ 1,3x gördüyse fiyat 1,03x'e inince, zirve ≥ 1,6x gördüyse 1,25x'e inince kalan tamamı satılır (çıkış nedeni `kar_kilidi`).
2x'te ana para alındıktan sonra kilit devre dışı, zirveden düşüş kuralı sürer. Çekirdek ve gölge kollarında kilit boş (değişmedi).
Bedeli: 1,3x görüp maliyete dönen, sonra koşan token kaçar. Canlıya girerken DEXDATA x1,26 (taban 1,25), meowl x1,08 (taban 1,03).
Panel etiketi, bülten metni, 10 yeni test; toplam 89 dosya / 1981.

## 28 Kas 22:45 — Derin kontrol (22:28): iki işlem açma sorunu bulundu ve düzeltildi

`aksam_kontrol.py` + `tam_kontrol.py --saat 8` + işlem açma akışı (kararlar, açılanlar, koşucu adaylarının düştüğü yer).
Para: kaldıraç borsa 261,17 $ ↔ defter 261,19 $; spot zincir farkı +0,0227 SOL (bilinen). Hata yok; iki ERROR satırı eski
(16:21 hl_meta ağ hatası, 19:15 benim taramalarım yüzünden bir kez "database is locked").

**Sorun 1 — kaldıraç boyu sessizce küçülmüş.** Masa 170 işlemle 'pilot'tan 'aday' düzeyine yükseldi; boy büyütme ayarını
(`risk.pilot_carpan_kaldirac` = 1,0) yalnız pilot düzeyine bağlamıştım, 'aday' çarpanı 0,75 kaldı -> yükselince boy 1,0'dan
0,75'e DÜŞTÜ (22:06 XMR 6,30 $ teminatla açıldı). Düzeltme (`risk.py`): kaldıraçta aday çarpanı pilot ayarının altına inemez.
**Sorun 2 — koşucu adayının neden açılmadığı bilinmiyordu.** Son 7 saatte koşucu süzgecine uyan görünen Snowball (18:27, 178 $,
piyasa değeri 227 bin, likidite 39 bin, puan 70) açılmadı; cep yalnız sınır retlerini sayıyordu. `spot/cep.py`: adayın süzgeçte
düştüğü yer sayılıyor (k_mcap_yok / k_mcap_dis / k_lik_dusuk / k_uygun; `/api/saglik` cep.say). Kök neden henüz bilinmiyor
(muhtemelen sinyal anında piyasa değeri okunamadı); sayaçlar bir sonraki kontrolde gösterecek.
Diğer: 16:45'teki `boy_sisme` reddi (XTEN, emir 11,1 $ > hedef 6,5 $ × 1,5) eski küçük boydan; boy büyüdükten sonra tekrarlamadı.

**Bugünkü değişikliklerin ilk izleri:** aktif çıkış 4 kapanış üretti: BIGTIME süreli kâr +%9,1, WLD süreli kâr +%3,5, WLFI
zirveden düşüş +%8,8 (zirve +%16,7), LINK süreli stop −%3,1 -> net +2,91 $. Koşucu: DEXDATA kâr kilidiyle +%23,8 (zirve +%63,7;
aynı işlemde gölge 'tp_erken' kolu +%50,5), hello trader sattı −%17,1; cep net +0,002 SOL. Ters sinyalde dönüş henüz tetiklenmedi.
Son 7 saatte açılan: spot 3 (2 koşucu, 1 çekirdek), kaldıraç 2. Kaldıraçta seçili 14 sinyalin 5'i açık var, 3'ü net yön sınırı.

## 28 Kas 23:10 — Ayrıntılı doğrulama (kullanıcı: "emin misin, detaylı kontrol et")

Bugün değişen her şey canlıda tek tek doğrulandı (betikler oturum scratchpad'inde; kalıcı karşılığı `tam_kontrol.py`):
1. **Ayarlar:** bugün değişen 19 anahtarın hepsi beklenen değerde, hepsi varsayılanlarda tanımlı.
2. **Kapanışlar kurala uygun mu:** aktif çıkışın 4 kapanışı (BIGTIME / WLD süreli kâr, WLFI zirve, LINK süreli stop) eşikleriyle yeniden
   hesaplandı, 4'ü de kurala uygun; DEXDATA kâr kilidi x1,24'te (taban 1,25) doğru çalıştı. Kalan miktar hepsinde 0.
3. **Takılı durum yok:** 'aciliyor' 0, 'belirsiz' 0, kapatma bekleyen 0, son 8 saatte başarısız emir / iptal 0.
4. **Gölge ve döngüler:** son 60 dk spot 62 / kaldıraç 51 yeni gölge, 32 ve 9 kol sonuç yazıyor; cep göstergeleri 5 dk, seçim 18 dk,
   kasa serisi 0,1 dk önce güncellendi.
5. **Uçlar:** panelin 10 ucu ve kart 200 dönüyor (`/api/olcum` ilk çağrıda ~45 sn: tasarım gereği ağır, 30 dk önbellekli). İşlem
   ayrıntısı 8 örnek işlemde (yeni çıkış nedenleri, koşucu, çekirdek) hatasız. Bülten son 13 olayın 13'ünü yeni nedenlerle çiziyor.
6. **Telegram:** son 9 saatte 7 açılış / 6 kapanış / 8 karar olayının hepsi gönderilmiş.
7. **Günlük:** son yeniden başlatmadan beri hata yok; 16:21'den beri Traceback 0 (16:21 ve 19:15'teki iki eski hata hariç).

**Bulunup düzeltilenler:**
- İşlem ayrıntısı kaldıraçta hâlâ "fiyat %15 aleyhe gelince stop" yazıyordu; aktif çıkışta gerçek stop trader kaldıracına göre
  (5x'te %6). Metin artık işlemin GERÇEK eşiklerini yazıyor (`islem_detay.py`, masa.izle ile aynı hesap).
- Toplam teminat tavanı (`kaldirac.maks_marj_oran` 0,6) yeni boyla (pozisyon başı 13,05 $) 15 değil en çok 11 pozisyona izin
  veriyordu -> 0,8 (komut #79); 15 pozisyon × 13,05 $ = kasanın %75'i.
- (22:45 notundakiler: aday düzeyinde boy çarpanı, koşucu aday sayaçları.)
**Açık kalan:** Snowball adayının (18:27) neden koşucu cebine girmediği bilinmiyor; yeni sayaçlar izleyecek (ilk kayıt: k_mcap_dis 1).
Yayın deposu bugünkü akşam değişiklikleriyle eşitlenmedi (son gönderim 86c606b).

## 28 Kas 23:40 — Telegram durum kartı yeniden tasarlandı: iki tam ekran sayfa (`etre2/gorsel/sayfa.py`)

Kullanıcı: "telegrama giden paneli Fable 5.2 tasarlasın, inanılmaz bir tasarım; telefonum yüksek çözünürlüklü; spot ve kaldıracın
grafiği kesinlikle görünsün; uzun yıllar kullanabileceğim, iki bölümle ilgili işlem detaylarını içeren bir tasarım. Hazırlat ve uygula."
- Tek sıkışık kart yerine İKİ sayfalık albüm (kaydırılır): 1 Spot · 2 Kaldıraç. Her sayfa 9 : 19,5 (telefon tam ekran), 3 kat ölçek
  (1380 × 2991; önce 920 × 1994). İskelet iki sayfada aynı: başlık · masa adı · kasa (büyük) + yatırılana göre değişim · MASANIN KENDİ
  kasa eğrisi (yatırılan kesikli çizgi, üstü yeşil / altı kırmızı dolgulu, en yüksek / en düşük etiketi; spot SOL, kaldıraç $) · dört
  gösterge (bugün · 7 gün · kapanan + kârlı % · açık) · AÇIK İŞLEMLER iki satırlık ayrıntılı satır (token, yön + kaldıraç, trader,
  tutar, süre, K/Z $, %, konum çubuğu: stop ← giriş → hedef) · SON KAPANANLAR (kısa neden + süre + K/Z) · alt bant: toplam varlık +
  diğer masa. Açık işlem çoksa satırlar tek satıra iner (15 açıkla sınandı); kapananlara en az 3 satır.
- Açık tema, tek yazı ailesi; renk yalnız anlam taşır. Cepler kartta yok (önceki tercih).
- Gönderim: `telegram/api.py album()` (sendMediaGroup; JPEG kalite 92, renk alt örneklemesi kapalı); albüm gitmezse sayfalar tek tek.
  Gün sonu özeti de aynı iki sayfa (kapananlar = bugünün en iyi / en kötü işlemleri) + altyazı.
- `gorsel/bilanco.py Kagit`: ölçek artık kâğıt başına (`olcek=`); diğer görseller 2 kat ölçekte aynen.
- Panel önizlemesi `/api/kart.png` iki sayfayı yan yana verir (`?sayfa=1|2` tek sayfa). Eski tek kart `gorsel/mobil.py`'de duruyor
  (geri dönmek için bot.py ve sunucu.py'deki içe aktarma).
- 8 yeni görsel testi; toplam 89 dosya / 1989.

## 28 Kas 23:59 — Telegram sayfaları sıkılaştırıldı (kullanıcı geri bildirimi, üç tur)

1. "Tek görselde toplam grafiğiyle görmek istiyorum, bu kadar büyük olmak zorunda değil" -> hemen ardından "güzelmiş, ayrı ayrı
   olsun; ama biraz daha küçültelim, toplam grafiğini de göstermenin bir yolunu bul" -> "boşluklar çok fazla, yazılar biraz büyük,
   daha keskin bir görsel tasarlayabilirsin".
2. Son hal (`gorsel/sayfa.py` baştan yazıldı): yine iki sayfa (Spot · Kaldıraç), AMA
   - yazı ölçeği küçüldü (kasa 46 -> 34, token 15,5 -> 13, alt satırlar 11 -> 9,5), satırlar daraldı (ayrıntılı 45 -> 35, tek 27 -> 22);
   - mantıksal genişlik 460 -> 540 (3 kat ölçek = 1620 piksel): aynı ekranda her şey daha küçük ve daha keskin;
   - sayfa yüksekliği İÇERİĞE GÖRE kesilir (altta boşluk yok; üst sınır 9 : 19,5). Bugünkü veride spot 9 : 13,1, kaldıraç 9 : 16,0;
   - TOPLAM bandı iki sayfanın sonunda: toplam varlık + değişim, diğer masanın kasası, sağda TOPLAM KASA EĞRİSİ (yatırılan çizgili);
   - masa adı + kasa tek blokta, başlıkta tarih · mod · sayfa no.
3. Yan gözlem: meowl 'kâr kilidi' ile −%3,5 kapandı (zirve x1,42, taban 1,03; fiyat yoklamalar arasında tabanın altına indi, x0,98'de
   satıldı + masraf). Kilit "en az maliyet" garantisi vermiyor; taban 1,03 hızlı düşen tokende ince kalıyor.
Testler 89 dosya / 1989.

## 29 Kas 00:15 — Koşucu kâr kilidi: ilk taban 1,03 -> 1,10 (kullanıcı onayı)

`kurallar.KOSUCU_KILIT = ((1.3, 1.10), (1.6, 1.25))`. Neden: meowl x1,42'yi gördükten sonra 1,03 tabanında x0,98'den satıldı (−%3,5);
fiyat iki yoklama arasında tabanı deldi, üstüne masraf bindi. Taban maliyetin %10 üstünde olunca gecikmeli satış da kârda kalır.
Bedeli: 1,3x görüp 1,10'a dönen token artık elde kalmıyor (zirveden ~%15 geri verme payı). İkinci kademe (1,6x -> 1,25x) aynı.
Testler 89 dosya / 1989.

## 29 Kas 13:40 — Kontrol (aksam_kontrol + tam_kontrol + gece işlemleri): bir hata düzeltildi

**Para / sağlık:** kaldıraç borsa 264,96 $ ↔ defter 265,03 $ (6 pozisyon birebir); spot zincir farkı +0,0257 SOL (bilinen). Motor
14 saattir kesintisiz, kasa serisinde boşluk yok, çöken görev yok.

**Hata (benim, düzeltildi):** 28 Kas'ta kartı iki sayfaya çevirirken `/durum` ve `/gunluk` KOMUT yolunu güncellememişim; komut
sayfa listesini `foto()`'ya verip hata veriyordu (23:08'de bir kez; otomatik 5 dk'lık gönderim ve gün sonu etkilenmedi).
`bot.komut`: liste dönerse albüm gönderilir. Bu yolun testi yoktu; `test_telegram.py`'ye 3 test eklendi (toplam 1992).

**Gece (28 Kas 22:28 → 29 Kas 13:15):**
- Kaldıraç +0,76 $ (8 kapanış). Aktif çıkış çalışıyor: süreli kâr 5 kez (+3,29 $), zirveden düşüş 1 (+1,43 $), süreli stop 1 (−0,49 $).
  Yeni boyla açılanlar: ZEC 14,34 $, NEAR 13,18 $, WLFI 16,32 $, XMR 16,44 $ teminat; büyük hesap yarım boy: ONDO 6,63 $.
  Ters sinyalde dönüş henüz tetiklenmedi (16 saatte 6 'acik_var').
- Spot −0,040 SOL (6 kapanış). En büyük kayıp koşucu KarenBench: 13 dakikada stop, fiyat x0,65 ama satış dönüşü −%48,5
  (−0,0296 SOL; sığ havuzda satış kayması). Yeni %2 boyla açılan ilk koşucuydu: boy büyütme bu kaybı ikiye katladı.
  Diğerleri: ANSEM süreli stop −%12,4, PUMPCADE süre doldu −%3,7, mihao süreli kâr +%10,0, CEO (koşucu) trader sattı +%6,4.
- Koşucu cebi toplam: 5 kapanış, 2 kârlı, net −0,0245 SOL (bütçe −0,15). Aday sayaçları (14 saat): piyasa değeri aralık dışı 80,
  piyasa değeri okunamadı 14 (DexScreener tokeni henüz tanımıyor: likidite de bilinmediği için girilmemesi doğru), uygun 8, açılan 2
  (kalan 6'sı sonraki süzgeçlerde: bant / güvenlik / gecikme).
- Spot devre kesici (tavsiye, motora bağlı değil) DURDUR diyor: 7 gün −%7,6. Kullanıcı kararı gereği spot açık kalıyor.
- Cepler: dört anahtar kapalı; kaldıraç çekirdeği eşikte (ort +%0,4, en iyi 3 coin hariç −%0,00).

## 29 Kas 14:10 — "Biz kazanamıyorsak kimse kazanmıyor mu?" — hayır; kazanan trader var, çekirdek kural onları yapısal olarak dışlıyor

Ölçüm (21 gün, alım ≥ 100 $, 'kopya' gölgesi, trader başına token başına ilk sinyal; 9.345 sinyal, 2.879 trader):
- 10+ farklı tokende sinyali olan 127 trader'ın 38'inin (%30) KOPYASI ortalamada artıda; dağılım: %10'luk −%20,5 · medyan −%4,7 ·
  %75'lik +%1,0 · %90'lık +%9,9. En iyiler: #14781 +%61 (14 token), #14697 +%42 (17), #164 +%40 (11), #14691 +%34 (12), #14738 +%27 (14).
- Bu en iyilerin dördü AYNI kümeden: 6 Kas'ta `fomo-lider-7d` ile eklenmiş, alımları 200–300 $, piyasa değeri medyanı 260–320 bin $,
  havuz yaşı ~0 saat (yeni açılmış havuz), çoğu kez aynı tokenleri birlikte alıyorlar. Kararlarımız: `kucuk_alim` (çoğu),
  `genc_havuz`, `kalabalik`. Yani çekirdek kuralın üç şartı (alım ≥ 3000 $, havuz ≥ 7 gün, kalabalık < 4) tam bu davranışı eliyor.
  Koşucu cebi (28 Kas) bu alana bakıyor ama puan ≥ 60 şartı #14781'i (59,3) dışarıda bırakıyor.
- Kalıcılık (iki yarıda da 6+ tokeni olan 24 trader): ilk yarının en iyi çeyreği +%26,4 -> ikinci yarı +%5,8 (6'dan 3'ü artıda);
  en kötü çeyrek −%25,4 -> −%8,3; hepsi −%5,1. Korelasyon +0,38. Zayıf ama doğru yönde: geçmişte kopyası kazandıran trader
  sonrasında ortalamadan iyi.
- Token düzeyi: 2.796 tokenin %3,9'u kopya kolunda 2x üstü, %13'ü −%50 altı. Kazanç az sayıda trader ve tokende toplanıyor.
- Uyarı: küçük alımlarda gölge fiyatı iyimser olabilir (sığ havuz, gerçek satış kayması: KarenBench −%35 fiyat, −%48,5 gerçekleşen).
Sonuç: "kimse kazanmıyor" değil; kazananlar bizim büyük-alım kuralımızın dışında işlem yapıyor. Aday (uygulanmadı, kullanıcı kararı):
spotta da kaldıraçtaki gibi SEÇİMLİ KOPYA — trader'ı alım büyüklüğüne göre değil, kendi ölçülmüş kopya getirisine göre seçmek.

## 29 Kas — Spot SEÇİM CEBİ (kullanıcı onayı: "Evet, kur")

**Neden.** Soru: "meme piyasasında kazanan kimse yok mu?" Ölçüm: var. Etkin trader'ların ~%30'unun kopyası artıda; ama çekirdek
kural (büyük alım, puan, piyasa değeri, kalabalık) bunları eliyor, çünkü kazananların çoğu yeni havuzlarda 200–300 $'lık küçük
alımlar yapıyor. Çekirdek trader'ı ALIM BÜYÜKLÜĞÜNE göre seçiyor; seçim cebi trader'ı KENDİ ÖLÇÜLMÜŞ KOPYA GETİRİSİNE göre seçer
(kaldıraç masasındaki seçimli kopyanın spot karşılığı).

**Seçim** (`spot/cep.py: secim_hesapla`, 6 saatte bir yenilenir, liste 6 saatten eskiyse kimse seçili sayılmaz):
- son `cep.secim_gun` 21 günde trader'ın token başına İLK sinyalinin gölge 'kopya' sonucu (açık kollar piyasa fiyatıyla),
- en az `secim_min_tok` 8 token, ortalama > `secim_min_ort` %5 VE en iyi token çıkarılınca ortalama > 0 (tek tokenin şansı seçtirmez),
- pump kaynağı ve `secim_min_usd` 100 $ altı alımlar sayılmaz; en çok `secim_maks_n` 40 trader.
- Canlı veride ilk hesap: 143 aday, 20 seçili.

**Giriş** (`spot/masa.py`): seçili trader'ın çekirdeğin elediği alımı cebe girer; puan, alım büyüklüğü, havuz yaşı, piyasa değeri ve
kalabalık şartı ARANMAZ. Aranan: alım ≥ 100 $, likidite ≥ `secim_min_lik` 10 bin $, pump kaynağı değil, güvenlik denetimleri aynı.
Sıra: önce seçim cebi, olmazsa koşucu cebi. Karar nedeni `cep_secim`, pozisyon `"cep": "secim"` işaretli.

**Boy ve sınırlar.** Kasanın `secim_boy_pct` %2'si; en çok `secim_maks_acik` 6 açık, günde `secim_gunluk` 10 giriş, bütçe
`secim_butce` 0,15 SOL (cebin kendi zararı buna ulaşınca kapanır). En kötü durum: 6 açık × %2 × %40 stop ≈ spot kasanın %4,8'i.

**Çıkış.** Koşucu kuralı: stop −%40, ana para 2x'te yarısı, kademeler, kâr kilidi 1,3x→1,10x / 1,6x→1,25x, trader satınca aynı oranda.

**Kanıt karnesi** seçim cebi işlemlerini saymaz (`risk.py`); ayrı izlenir (`tam_kontrol.py` seçim satırı, `/api/saglik` `cep.secim`).

**Açık uyarılar.**
- Seçim GEÇMİŞE bakar; 20 trader 143 adaydan seçildi, bir kısmı şanstır. Geriye dönük +%'ler ileriye aynen taşınmaz.
- Gölge kopya sonucu küçük havuzlarda iyimser olabilir (gölge fiyatı ≠ gerçek dolum; kayma küçük likiditede büyük).
- Bu yüzden küçük boy + ayrı bütçe. İlk 15–20 kapanışta gerçek sonuç gölgeyle karşılaştırılacak; bütçe dolarsa cep kendiliğinden durur.

**Dokunulanlar.** `ayar.py` (cep.secim_*), `spot/cep.py`, `spot/masa.py`, `risk.py`, `gorsel/bulten.py`, `telegram/metin.py`,
`telegram/bot.py`, `islem_detay.py`, `durum.py`, `araclar/tam_kontrol.py`; test `tests/test_29kas_secim_cep.py` (23 test).
Tüm testler: 90 dosya, 2015 test geçti.

**29 Kas 13:50 — canlı doğrulamada iki düzeltme.**
- İlk listede 20 trader'ın 9'u izlemeden çıkarılmış / elenmişti (sinyali masaya gelmez; sayı şişik görünüyordu). Seçim artık yalnız
  alımı masaya gelen trader'lardan yapılır (izleniyor / aday / oda / deneme): canlı veride 66 aday, 11 seçili.
- Seçililerden biri günde 30+ alım yapıyor; tek başına 6 yeri doldurabilirdi. `cep.secim_trader_maks` 2: trader başına en çok 2 açık
  cep işlemi (aşınca `cep_dolu`).
- Son 24 saatte seçililerin alımları: 34 `kucuk_alim` (artık cebe aday), 33 `ilk_alim_degil` (aynı kalır). Testler: 90 dosya, 2017.

## 29 Kas 15:45 — İşlem incelemesi; seçim cebinin çıkışı çekirdek kurala çevrildi

**İnceleme** (`tam_kontrol.py`, `olcum_red_firsat.py`, kaldıraç kırılımı, cep segmentlerinde çıkış kolları):
- Kaldıraç 14 gün: 180 işlem +12,29 $. Kazanç trader'la çıkıştan (trader_kapatti +22,57 $, n112), kayıp stoplardan (16 stop −25,82 $).
  Stopların çoğu eski sabit −%10 fiyat stopu dönemindendir; 28 Kas aktif çıkıştan sonra 2 stop. Long −8,01 $ (n69) / short +20,30 $ (n111):
  piyasa yönü, kural değil. Büyük hesap (≥100 bin $) −3,36 $ (n30): 28 Kas yarım boy kuralıyla uyumlu. Yeni kural çıkmadı.
- Spot çıkış kolları (açılan işlemler): 'ana'dan belirgin iyi kol yok. 'dip3' ve ':akisgec' kollarının artısı bilinen ölçüm yanılsaması.
- Son 24 saatte spot gerçekleşen −%5,6, aynı işlemlerde 'kopya' kolu −%2,7: ~3 puan kayma/gecikme farkı (izlenecek).

**Bulgu (benim hatam).** Seçim cebine koşucu çıkış kuralını (ana para 2x'te yarım, kademe 4/8/16x) bağlamıştım; oysa trader seçimi 'kopya'
kolunun getirisiyle, yani ÇEKİRDEK çıkış kuralıyla ölçülüyor. Seçili trader'ların gölgelerinde üç kol eşli (n246, 178 token, 21 gün):
- ana (çekirdek): ort +%22,9 · medyan +%31,1 · artı %62
- ana2x (koşucu): ort +%21,9 · medyan −%3,3 · artı %47
- fark ana2x − ana: token kümeli −3,6 ± 5,7 puan.
Ortalama aynı, ama 2x bekleyen kural işlemlerin yarısını eksiye çeviriyor (1,5–2x arası zirve yapıp dönenler). Aynı beklenen getiri,
çok daha yüksek dalgalanma ve kuyruğa bağımlılık; kuyruk tam da gölge fiyatının en iyimser olduğu yer. -> Seçim cebi çekirdek kuralla çıkar.
(Rakamlar örneklem içi: trader'lar bu veriye göre seçildi; düzey şişik, kollar arası fark geçerli.)

**Koşucu cebi DEĞİŞMEDİ.** Koşucu segmentinde (n457, 181 token) ana2x − ana +0,6 ± 3,5 puan: 28 Kas'ta yazdığım +3,8 puanlık üstünlük
yeni veride yok; fark sıfırdan ayırt edilemiyor. Kullanıcı onaylı tasarım ("iyi piyasada kuyruğu tut") kanıtsız geri alınmadı; cep anahtarı
kapalı, gerçek 5 işlem −0,0245 SOL. Karar kullanıcıya sunuldu.

**Dokunulanlar.** `spot/masa.py` (izle), `telegram/bot.py`, `islem_detay.py`, `durum.py`, `araclar/tam_kontrol.py`, test güncellendi.

## 29 Kas 16:10 — Koşucu cebi de çekirdek çıkış kuralına geçti (kullanıcı: "Evet, geçir")

- Gerekçe (yukarıdaki inceleme): koşucu segmentinde ana2x − ana eşli farkı +0,6 ± 3,5 puan (n457, 181 token); 28 Kas'taki +3,8 puan
  yeni veride yok. Gerçek 5 işlemde çekirdek kural daha iyi olurdu (DEXDATA +%39 / gerçekleşen +%24; meowl +%4 / −%3,5).
- Yeni ayar `cep.kosucu_cikis_2x` (varsayılan kapalı): kapalıyken koşucu cebi çekirdek kuralla çıkar (ana para 1,5x, süreli kâr/stop,
  çekirdek kademeler). KÂR KİLİDİ de 2x kuralının parçasıydı (2x öncesi korumasızlığı kapatıyordu); çekirdek kuralda 1,5x'te ana para
  alındığı için kilit devre dışı. Ayar açılırsa eski davranış (2x + kilit 1,3x→1,10x / 1,6x→1,25x) aynen döner.
- Giriş süzgeci, boy (%2), sınırlar ve bütçe DEĞİŞMEDİ. Açık koşucu pozisyonu yoktu.
- Dokunulanlar: `kurallar.py` (SpotKural.kosucu_2x, spot_kural_cep), `ayar.py`, `islem_detay.py`, `durum.py`, `spot/cep.py` (belge);
  testler `test_28kas_cep.py`, `test_28kas_ters_don.py`. Tüm testler: 90 dosya, 2019.
- İzlenecek: lab 'ana2x' kolu ölçülmeye devam ediyor; fark anlamlı biçimde ana2x lehine açılırsa ayar geri açılır.

## 30 Kas 00:30 — İşlem incelemesi ("doğru yolda mıyız"); seçim cebine genç havuz koruması

**Durum (gerçek dönem, 15 Kas'tan beri).** Para mutabakatı tutuyor (spot fark +0,0257 SOL, kaldıraç −0,24 $).
- Kaldıraç: 188 kapanış, net +7,97 $ (dün +15,10 $ idi; son 24 saatte −7,13 $: üç stop CASHCAT / INIT / PONS, hepsi küçük alt short,
  −%10 fiyat). 7 günde trader'la çıkışlar +23 $, stoplar −23,3 $ (n11). Kanıt karnesi: en iyi 3 işlem çıkınca eksi, tek işlem payı > 1.
  Yani kaldıraç kârı hâlâ birkaç işleme bağlı; "kanıtlı" değil.
- Spot: 79 kapanış, net −0,2249 SOL. Çekirdek anahtarı kapalı (7 gün gölge −%5,7).
- Seçim cebi ilk gece: 2 işlem, net −0,0520 SOL. Opengoat +%13,4; GROKTIMUS −%99,3.

**GROKTIMUS (seçim cebi, #341323).** Havuz 6 dakikalık, piyasa değeri 149 bin $, son 5 dk +%80; aynı dakikada 30+ izlenen cüzdan
alıyordu (#146xx–147xx kümesi; dördü tam 3.614 $). Alımdan 3 dk sonra fiyat x0,009'a çöktü; trader da battı (2 $'a sattı). Stop işlemez.
29 Kas kaydındaki "en kötü durum %4,8 (6 × %2 × %40 stop)" hesabım YANLIŞTI: yeni havuzda en kötü durum −%100'dür.

**Ölçüm** (seçili trader'ların gölge 'kopya' sonuçları, 21 gün; örneklem içi — düzey şişik, dilimler arası fark geçerli):
- havuz < 15 dk: n56 · ort +%36 (H1 +46 / H2 +26) · tam batan (≤ −%80) %17,9 · ≤ −%40 %26,8
- 15 dk – 1 sa: n8, batan 0 · ≥ 24 sa: n36 · ort +%10,2 · batan 0 · ≤ −%40 0
- Tam batanların hepsi < 15 dk diliminde ve hepsi aynı kümeden (#14691, 14697, 14700, 14738, 14781; medyan havuz yaşı 0 sa: açılışta
  alıyorlar). Seçili 10 trader'ın 5'i bu küme -> birlikte hareket ediyorlar, 6 açık yer tek bahse dönebilir.
- ≥ 500 bin $ piyasa değerinde seçililer ekside (n26, −%17,7, iki yarı da eksi); n küçük, kural yapılmadı, izlenecek.

**Değişiklik** (`spot/cep.py: secim`, ayarlar `cep.secim_genc_*`): havuz `secim_genc_sa` 0,25 saatten (15 dk) gençse boy
`secim_genc_boy_pct` %1 (yarım) ve aynı anda en çok `secim_genc_maks_acik` 2 açık genç havuz işlemi. Dilim kapatılmadı (gölgede en yüksek
ortalama orada); yalnız bir batışın ve kümenin toplam etkisi sınırlandı. Yeni en kötü durum: 2 × %1 (genç, sıfıra) + 4 × %2 × %40 ≈ %5,2.
Yaşı bilinmeyen havuz genç sayılmaz (gölgede n13, batan 0).

**Yön değerlendirmesi (açık).** Kârlılık kanıtı iki masada da YOK. Kaldıraç hafif artıda ama stoplar kazancı siliyor ve sonuç birkaç
işleme bağlı; spot ekside. Doğru giden: ölçüm altyapısı, küçük boy, bütçeli cepler, hataların aynı gün düzeltilmesi. Riskli giden:
seçim cebi örneklem içi seçilmiş bir sniper kümesine dayanıyor; ilk 15–20 gerçek kapanış gölgeyle uyuşmazsa cep kapatılmalı.

Testler: 90 dosya geçti.

## 30 Kas 08:05 — Risk geri alındı (kullanıcı: "aralıksız kaybediyoruz, sistemi bozdun")

**Tespit (kullanıcı haklı).** 28 Kas akşamından beri: kaldıraç +14,46 $ -> +0,58 $ (−13,9 $); spot kasa 3,045 -> 2,913 SOL (−0,13 SOL).
- Kaldıraç: 28 Kas'ta boyu iki katına çıkarmıştım (öneri benimdi). O günden beri 6 stop / süreli stop: CASHCAT −3,35, INIT −3,41,
  PONS −3,26, CASHCAT −3,23, WLFI −2,56, ZEC −1,79 = −17,6 $. Eski boyda aynı işlemler yaklaşık −8,8 $ olurdu. Boy büyürken stop
  sayısı azalmadı; bir stop ~7 ortalama kazancı siliyor. Stopların 5'i iki trader'dan (#2776, #5173), küçük alt short.
- Seçim cebi (29 Kas, benim kurduğum): 4 kapanış −0,0834 SOL (GROKTIMUS −%99, 'fuck' stop −%41,5, Peepleware −%11,8, Opengoat +%13,4).
  Gölgedeki +%20'lerle ilgisi yok; örneklem içi seçim uyarısını yazmıştım ama yine de kurdum.
- Koşucu cebi: 7 kapanış −0,0486 SOL (boy %2 kullanıcı kararı; dokunulmadı).

**Geri alınanlar (ayar, sıcak; 08:05):**
- `risk.pilot_carpan_kaldirac` 1,0 -> 0,5 (28 Kas öncesi boy).
- `cep.secim_aktif` kapalı (yeni giriş yok; açık GOAT ve ber kendi çıkış kurallarıyla kapanır). Kod duruyor, gölge ölçümü sürüyor.
**Dokunulmayanlar:** aktif çıkış, 30 günlük seçim, ters sinyalde dönüş, koşucu cebi, çekirdek spot.

**Ders.** Aynı günde uygulama kuralı yeni RİSK açan değişikliklerde (boy büyütme, yeni cep) en küçük boyla başlamalıydı; ikisinde de
doğrudan tam boy açtım.

**30 Kas 08:15 — koşucu cebi boyu** (kullanıcı: "Evet, indir"): `cep.kosucu_boy_pct_tohum` 2,0 -> 0,7 (28 Kas'taki ilk değer). Sınırlar
(günde 10 / 8 açık) ve giriş süzgeci aynı. Açık koşucu işlemleri (duh, WASTED) eski boylarıyla kapanır.

## 30 Kas 09:30 — BÜTÜN VERİNİN İLERİYE DÖNÜK İNCELEMESİ (kullanıcı: "her şeyi incele, ne gerekiyorsa yap, kazanmalıyız")

Yöntem: gölge sonuçlarının tamamı (19 Eki–30 Kas; spot 2,39 milyon, kaldıraç 251 bin kol sonucu) bir kez çekildi; her gün için trader
YALNIZ o güne kadar bilinen sonuçla seçildi, o günün sinyallerinde ölçüldü (walk-forward; örneklem içi değil).
Araçlar: `araclar/olcum_ileri_veri.py <çıktı.pkl>` -> `olcum_ileri_spot.py`, `olcum_ileri_spot_alinabilir.py`, `olcum_ileri_kaldirac.py <pkl>`.

### SPOT: kenar var ama BİZİM FİYATIMIZDA YOK
- Trader becerisi kalıcı: 'ana' koluyla (trader'ın fiyatından giriş) seçilen trader'ların ertesi gün sinyalleri n2849 · ort +%13,2 ·
  22 günün 22'si artı · 128 trader, 1989 token (token kümeli +%11,4 ± 2,5).
- AMA o sinyallerin %72'sinde (n2040) gerçek Jupiter teklifimiz trader'ın fiyatının medyan +%21 üstünde (bant_ust). O fiyattan yine de
  alınca ('kopyab', n295): −%1,0; aynı gölgelerde 'ana' +%23,2. Fiyatın kaçmadığı %13'te (n381): 'ana' −%4,5, 'kopya' −%1,9 (ters seçim:
  kaçmayanlar kaybedenler).
- Gerçek teklifli 'kopya' koluyla ileri seçim: n83 · ort +%1,5 · medyan −%3,5 · en iyi 3 hariç −%6,7 -> kenar yok.
- Gölge gerçeği doğru yansıtıyor: 56 gerçek işlemde gerçek − 'ana' +1,4 puan, gerçek − 'kopya' −0,4 puan.
- SONUÇ: Solana meme kopyasında kazanç ilk saniyelerde; bizim gecikmemizle (teklif + gönderim 2–20 sn) yakalanamıyor. 6,5 haftadır spotun
  kazanamamasının nedeni kural ayarı değil, bu yapısal fark. 'ana' koluna dayanan her spot ölçümü (koşucu cebinin gerekçesi dahil)
  küçük likiditede alınamayan fiyatı ölçüyor.
- Yapılan: seçim cebi kapalı kalır; KOŞUCU CEBİ de durduruldu (`cep.kosucu_aktif` kapalı; gerçek 7 işlem −0,0486 SOL). Çekirdek spot için
  karar kullanıcıya soruldu (28 Kas kararı: "spot kapatılmaz").

### KALDIRAÇ: küçük ama gerçek ve tutarlı kenar
- Seçim yok: bütün sinyaller −%0,08 (ücret kadar). Seçim (30 gün ayna getirisi ≥ %1; canlı kurala yakın, n≥5): ileri 'ana' çıkışıyla
  n1408 · işlem başı +%0,32 fiyat getirisi (küme +0,44 ± 0,30) · beş haftanın beşi artı (+0,30 / +0,15 / +0,13 / +0,74 / +0,02).
- Eşik %1 > %0,5 (her örnek sayısında): 28 Kas'taki eşik doğru. Asgari örnek sayısı 5–25 arasında fark yok (n≥20'deki +0,53 tepe
  n≥30'da kayboluyor: gürültü) -> değiştirilmedi. 'ana' koluyla seçmek işe yaramıyor; ayna (trader'ın kendi sonucu) ile seçmek doğru.
- Dilimler (iki ayrı seçimde de aynı yön): trader kaldıracı >10x −%0,01 (n331) / −%0,21 (n85); ≤10x +%0,42 / +%0,70. Küçük alt +%0,62,
  büyük coin +%0,14. Long −%0,28 / short +%0,72 (dönem düşüş piyasası: kural yapılmadı).
- **Yeni kural:** `kaldirac.secim_maks_trader_kaldirac` 10 — trader 10x üstü kaldıraçla açtıysa kopyalanmaz (ret nedeni `yuksek_kaldirac`).
- Beklenti (dürüst hesap): işlem başı std %4; günde ~12 işlem, yarım boyda (~16 $ pozisyon) beklenen ≈ +0,6–0,8 $/gün, günlük
  dalgalanma ≈ ±2 $. Yani kârlı günle zararlı gün arka arkaya gelir; kenar ancak haftalar içinde görünür. Gerçek 195 işlemin +0,58 $'ı
  bu beklentinin (+8 ± 10 $) içinde. "Hızlı kâr" bu veride yok; olan şey küçük, tekrarlanan bir artı.

Testler: 90 dosya, 2025.

## 30 Kas 20:30 — "Daha basit ama işe yarar sistem" araştırması (yalnız ölçüm; canlıda değişiklik yok)

Kullanıcı: uzun tutan trader fikri bu tutarlarla anlamsız olabilir; daha basit sistemler düşün. Dört fikir mantığıyla kuruldu, sonra
ileriye dönük veriyle sınandı (`araclar/olcum_ileri_kaldirac.py` türevleri; pkl 30 Kas sabahı):
- **Tersine kopya** (geçmişi kötü trader'ın tersini al): n2038 · +%2,2 görünüyor AMA yalnız short tarafta (+%3,5, n1302); long tarafta
  −%0,04 (n736). Kötü trader = düşen piyasada inatçı long. Piyasa yönü etkisi, mekanizma değil -> reddedildi.
- **Uzlaşı** (2+ seçili trader aynı yönde): +%0,35 vs tek trader +%0,28 -> fark yok.
- **Fonlama geliri** (spot al + perp sat, yönsüz): HL'de anlık fonlama yıllık ~%11 taban, son 3 hafta ortalaması SOL +%2, BTC +%9, FARTCOIN
  +%8, JUP −%12. ~450 $ kasada ayda 2–4 $ -> şimdilik kurmaya değmez; fonlama yükseldiğinde (boğa dönemi) anlamlı olur.
- **Sade kaldıraç** (seçili + küçük alt + trader ≤10x): n531 · +%0,62 (H1 +0,58 / H2 +0,66 · küme +0,81 ± 0,45); büyük coinlerde
  +%0,23 (küme +0,04 ± 0,42). İki ayrı seçimde aynı yön.
- **DÜRÜST DÜZELTME (sabahki kaydıma):** kaldıraç kopyasının kenarı da ağırlıkla short taraftan geliyor (short +%0,72 / long −%0,28).
  Seçim "son 30 günde kazanan"ı aldığı için fiilen trader'lar üzerinden TREND TAKİBİ yapıyor: trend sürerken kazanır, dönüşte seçim
  yenilenene kadar (30 gün pencere) kaybedebilir. Kanıt karnesindeki BTC'den arındırılmış alfa işlem başı ~+%0,1.
- Tutma süresi: seçili sinyallerde 24 saatten uzun süren işlemler +%1,59, kısa sürenler eksi; ama süre sonuca bağlı (önceden bilinmez).

## 30 Kas 20:10 — Kontrol (aksam_kontrol + tam_kontrol + olcum_red_firsat + kontrol_risk); canlıda değişiklik yok

**Para.** Mutabakat tutuyor: kaldıraç HL 247,38 $ ↔ defter 247,36 $; spot zincir 2,6054 SOL ↔ defter nakit 2,5748 (fark +0,0306 SOL,
dün gece +0,0257; bizim lehimize, nedeni açık: kapanan token hesaplarının kira iadesi deftere yazılmıyor olabilir — doğrulanmadı).
Gerçek dönem: kaldıraç 200 kapanış +0,73 $ (kasa 247,4 $); spot 86 kapanış −0,2991 SOL (kasa 2,892 SOL, başlangıç 3,1656).
Motor 11,9 sa ayakta, kasa serisinde boşluk yok, Telegram çalışıyor, çöken görev yok.

**Bugünkü zararın zamanı (08:13 geri almadan önce / sonra).**
- Kaldıraç: 00:00–08:13 7 kapanış −7,40 $ (PONS, ZEC, CASHCAT stopları, WLFI süreli stop); 08:13 sonrası 5 kapanış +0,15 $, bunların
  08:13'ten sonra açılan 4'ü +2,10 $ (yarım boyda). Devre kesicinin "bugün −%2,93 DURDUR"u ağırlıkla geri alma öncesini ölçüyor.
- Spot: 00:00–08:13 5 kapanış −0,0559 SOL (GROKTIMUS ×2, fuck, Peepleware — seçim cebi); sonrası 2 kapanış (duh, CLAUDIA; eski
  açıklar) −0,0183. 08:13'ten sonra açılan tek spot işlem MORPHO (0,029 SOL, çekirdek, açık). Seçim / koşucu cepleri kapalı.
  Spotun şimdiki işlem başı riski ~0,03 SOL × beklenti −%4 ≈ 0,001 SOL: ölçüm maliyeti düzeyinde.

**Değişikliklerin izi.**
- Aktif çıkış (28 Kas) işe yarıyor: 14 gün seçili sinyallerde 'ana' (canlının ikizi) +%0,41 / 'canli' (eski kural) +%0,06, n≈425,
  iki yarıda da fark ~+0,35 puan.
- `secim_maks_trader_kaldirac` 10 (30 Kas): 24 saatte 0 ret. Seçili trader sinyallerinde kayıtlı kaldıraç 2/3/5/10x (10x dahil, ret
  > 10). Altcoin evreninde pratikte etkisiz; doğru bağlandığı kodda görülüyor ama canlıda henüz tetiklenmedi.
- Kaldıraç stopları gerçek dönemde trader'lara dağılmış (en kötü #5173 4 işlem −5,8 $; #2776 23 işlem −2,5 $): tek trader kuralı yok.

**Ret / fırsat (14 gün).** Spotta hiçbir ret nedeni gerçek teklifli 'kopya' kolunda kazandırmıyor (küçük alım −%6,9 n5312, elenen
−%12,9). Artı görünen kollar alınamayan fiyat: `fiyatbozuk` satırları (+%2000+) bozuk fiyat verisi; 'dip3' (+%7,2) trader
fiyatından geri çekilme, gerçek teklifli ikizi 'dipq' n134 +%6,6 ama en iyi 3 hariç −%5,3 (GA −12,6..+28,4). Kaldıraçta ret
nedenlerinin hiçbiri AÇILDI'dan belirgin iyi değil.

**Bayraklar.** KIRMIZI: spot ve kaldıraç devre kesici DURDUR (tavsiye; bağlı değil) — yukarıdaki zaman ayrımına bakın. SARI:
pump_kopma kalite uyarısı. `kal_cep.cekirdek_poz_kat_kapali` 1,0 (anahtar kapalıyken 15 pozisyon) kullanıcı kararıdır (28 Kas 14:30).

Yapılan: yok (kanıtlı yeni kural yok). Açık: spot zincir↔defter +0,03 SOL farkının nedeni.

## 30 Kas 21:00 — Spot zincir ↔ defter farkının (+0,0306 SOL) nedeni bulundu ve düzeltildi

**Neden (zincirden doğrulandı).** Jupiter bazı satışlarda rotadaki ARA token için (ör. mint `TTWofw…`, hesap `Gc2gz…`, en az 10 kez)
cüzdanımızda yeni token hesabı açıyor ve boş bırakıyor; kirası (0,00156 SOL) bizden çıkıyor. `kendi_dolum` 'sol'u cüzdanın net
değişimi olarak okuduğu için bu kira SATIŞ GELİRİNDEN düşüyordu (0,022 SOL'lük PIPI satışında %7). Sonra `kira_iade` hesabı kapatıp
parayı geri alıyor ama deftere yazmıyordu. Ölçüm: 15 Kas'tan beri 85 iade işlemi 108 hesap kapattı, cüzdana net 0,1627 SOL döndü;
kapanan 86 pozisyonun defterdeki kirası 0,1319 -> fark +0,0308 SOL (mutabakat farkı +0,0306). Alım tarafı kuruşu kuruşuna tutuyor
(MORPHO: kira 0,00148844 zincir = defter). Not: `kira_iade` olayındaki tutar TAHMİNDİR (hesap başı 0,00203928; gerçek kira artık
~0,0015), olay metnine güvenme.

**Etki.** Gerçek spot sonucu defterin gösterdiğinden ~0,031 SOL (~2,2 $) iyi: −0,2991 değil ≈ −0,268 SOL. İşlem başı ~0,00036 SOL
(hacmin ~%0,3'ü). Spotun "kenar yok" sonucunu değiştirmez.

**Düzeltme.** `zincir/ayristir.py: kendi_dolum` -> `ara_kira` (bu işlemde açılıp boş kalan, bize ait, işlem/WSOL/USDC/kote dışı token
hesaplarının kirası). `spot/masa.py`: `_gercek_satis` geliri ara kirayı geri ekler, `_gercek_alim` harcanandan düşer. USDC hariç
(boş USDC hesabını kira_iade kapatmaz). Gerçek GTA6 satışında doğrulandı: ara_kira 0,00155956, gelen 0,0876 (önce 0,0860).
`araclar/aksam_kontrol.py`: `ARA_KIRA_ESKI` 0,0306 eski fark ayrı gösterilir; arındırılmış fark +0,00002 SOL. Geçmiş kayıtlara
dokunulmadı. Test: `test_v3_usdc_gercek.py` +3; 90 dosya, 2028 test geçti.

## 30 Kas 21:40 — Spot: kâr neden geldi, neden zarara döndü (yalnız ölçüm; canlıda değişiklik yok)

Kullanıcı: "kâr ederken neye göre kâr etmişiz, neden zarara dönüş, detaylı düşün". Araçlar: scratchpad betikleri (gerçek 86 işlem;
gölge 'kopya' kolu = gerçek Jupiter teklifiyle giriş). NOT: `oz.d1/d24` DexScreener YÜZDE değişimidir (16,51 = +%16,5), kesir değil.

**Gerçek 86 işlem.** Kazanma %36, ort kazanç +%19, ort kayıp −%17,4 -> başa baş için ~%48 kazanma gerekirdi. Para çıkışa göre:
zirve n5 +0,275 SOL, süreli kâr n12 +0,167 · süreli stop n17 −0,404, stop n6 −0,212, trader sattı n41 −0,121. Kârın tamamı birkaç
sağ kuyruk işleminden (zirve x1,5–2,0: dreams, mihao, PIPI, CLAUDIA, GTA6, BUTTCOIN, BAWSAQ, DCTY; olgun token, mcap 0,6–7 M $).
Tek gün 21 Kas +0,177 SOL; onun dışında kümülatif hep ekside. 28 Kas sonrası seçim + koşucu cepleri −0,145 SOL.

**Çekirdek evreni gölgede** (alım ≥3000 $, likidite 30 bin–1 M $, 29 Eki–30 Kas): n660 / 111 token, token ort −%8,8, en iyi 3 hariç
−%11,2; 30 günün 8'i artı (29 Eki–1 Kas +%12..+%24, 7–10 Kas, 15 Kas, 27 ve 29 Kas). Günler arası bağ var (lag1 0,39) ama iyi günün
ertesi bile eksi (−%2,8 / kötü günün ertesi −%5,7): dönem anahtarı doğru kapalı, rejim takibi tek başına artıya çevirmiyor.
Bütün kopya evreni (n36 bin, çoğu <1 sa havuz) 33 günün 33'ünde −%8..−%16.
Dilimler (çekirdek evreni, iki yarı): hiçbiri artıda değil. En az kötü: d24 < 0 (−%3,7), likidite ≥300 bin (−%4,4), olgun havuz
(≥30 gün −%5,4). En kötü: genç havuz <24 sa −%25,6, mcap <500 bin −%18,4, d24 +%10..+%100 (−%14..−%21; momentum kovalamak kötü ->
27 Kas trend_maks 10 süzgeci doğru yönde).

**Yorum.** Mekanizma: görünen büyük alımın arkasından girdiğimizde trader'ın kendi fiyat etkisini ve ilk saniyeleri ödüyoruz; ardından
ortalama geri çekilme geliyor. Kâr ettiğimiz işlemler bu ortalamanın sağ kuyruğu (meme dalgası sürerken olgun token'da x1,5–2),
öngörülebilir bir özellikle ayrışmıyor. Hiçbir giriş süzgeci (havuz yaşı, mcap, likidite, puan, momentum) gerçek fiyatta artı değil;
çıkış kuralı değişikliği de değil (`sure_yok` −%13,9 < `kopya` −%7,7, 14 g). Kural ayarıyla spot kârı üretilemez.
**Durum:** çekirdek ×0,25 + anahtar kapalı yarım boy: işlem ~0,03 SOL, beklenen kayıp ~0,001 SOL/işlem (ölçüm maliyeti).

**Karar (30 Kas 21:50, kullanıcı: "Olduğu gibi kalsın"):** spot mevcut ayarlarla sürer (çekirdek ×0,25, seçim / koşucu kapalı); ters yön ölçümü ve SOL korunması kurulmadı.

## 30 Kas 21:15 — B2 (spot sinyalini HL'de yürütmek) ve B5 (trader'ı kendi kopya sonucumuzla ağırlıklandırmak): ikisi de GEÇMEDİ

Yalnız ölçüm; canlıda değişiklik yok. Betikler scratchpad'de (`b2_cek.py`, `b2_olc.py`, `b2_sec.py`, `b5.py`; veri `olcum_ileri_veri.py`).

**B2.** İzlenen Solana cüzdanlarının, HL'de perp'i olan token'lardaki alımları (gerçek mint eşleşmesi; taklit "BTC/SOL" token'ları
ve WSOL hariç; ≥300 $; 13 Eki–30 Kas). Giriş: sinyal + 60 sn sonraki ilk 15 dk mumun açılışı, maliyet %0,1. Tekil olay 890 (meme 530,
20 coin; %73'ü PENGU + USELESS).
- Ham: 1 sa −%0,22 · 4 sa −%0,47 · 24 sa −%1,22 · 72 sa −%4,81 (meme'ler dönemde düştü).
- Coin'in kendi ±3 gün sürüklenmesinden arındırılmış: 1 sa −%0,15 · 4 sa −%0,22 · 24 sa +%0,26 ± 0,81 · 72 sa −%0,08 ± 0,91.
  ≥3000 $: 24 sa +%0,79 ± 1,21 (72 sa H1 +0,24 / H2 −0,75). Uzlaşı (6 sa içinde ≥3 trader): 3 coin, n160, GA sıfırı kapsıyor.
- Seçili spot trader'ları (21 g 'ana' ort ≥ %5): HL'li meme'lerde 7 haftada yalnız 12 alım / 5 trader; beceri yeni token'larda.
- Sonuç: spot alımı HL fiyatını öngörmüyor; olay sayısı da az. Kurulmaz.

**B5.** Kaldıraç ileri test (19 Eki–30 Kas pkl; seçim 30 g ayna_saf ≥ %1, n≥5; büyük coinler ve >10x hariç; ölçüm 'ana' = canlının ikizi).
- Taban: n673 · işlem başı +%0,70 (H1 +0,71 / H2 +0,69) · 4 haftanın 4'ü artı (+110 / +119 / +223 / +17 birim).
- Kendi sonucumuzla küçültmeli eleme (k10 / k20): +%0,68 / +%0,70; atılanlar +%1,02 / +%0,39 -> fark yok.
- Boy ∝ küçültmeli puan: işlem başı +%0,68 (aynı); toplamın ~2 katı yalnız ortalama boyun 1,9x olmasından (seçim bilgisi yok).
- Son 3 günde ≥2 stop -> soğuma: ZARARLI, atılan 81 işlem +%1,04 (H1 +1,46 / H2 +0,63). Kurulmamalı.
- Sonuç: seçim (ayna ≥ %1) zaten işi yapıyor; bizim kopya sonucumuz ek bilgi taşımıyor. Kurulmaz.
- Yan bulgu: seçili + büyük coin ve >10x hariç kümede işlem başı +%0,70 (30 Kas'taki +%0,32 tüm seçili kümeydi). Canlı kural bu kümeye
  denk (secim_haric + yuksek_kaldirac). Kenarın asıl kaynağı short / düşüş piyasası (30 Kas 20:30 notu) — yön dönerse zayıflar.
- Ek denetim (B2, erken giriş): 5 dk mum, sinyal + 30 sn sonraki ilk mum (~2,5 dk), BTC'ye göre, maliyet %0,1; son 17 gün n168 / 10 coin:
  15 dk −%0,13 · 60 dk −%0,14 · 240 dk −%0,57 (iki yarı aynı). İlk dakikalarda da kaçırılan hareket yok. Not: '±3 gün sürüklenme'
  arındırması sinyal sonrasını da içerdiği için 24–72 sa'te etkiyi sıfıra çeker; başlık ölçüsü BTC'ye göre olandır (her ufukta eksi).
- Ek denetim (canlı ↔ gölge ikizi, aynı sinyal_id): gerçek 201 kapanış işlem başı +%0,24 fiyat getirisi; ikizli 151'de gerçek − ikiz
  +0,02 ± 0,31 puan -> yürütme kaybı YOK. 28 Kas öncesi (ikiz 'canli') n176 +%0,51; 28 Kas 16:47 sonrası (ikiz 'ana') n25 −%1,62 /
  −14,30 $, ikizi de −%1,10 (kötü dönem + iki kat boy). İleri testteki +%0,70 (30 Kas 'sade kaldıraç' +%0,62'nin tekrarı) canlıda
  söz verilmiş değil: farkı dönem ve masanın sınırlarla (acik_var, poz/net sınırı) farklı alt küme alması yapıyor.
- B5'te "bizim kopya sonucumuz" = gölge 'ana' kolu (trader başına gerçek işlem sayısı çok az).

## 30 Kas 21:35 — "İyi trader + büyük işleme büyük boy" fikri ölçüldü (yalnız ölçüm)

Göreli büyüklük = trader'ın bu alımı / kendi önceki 30 gündeki alımlarının medyanı (≥5 alım; yalnız geçmiş). Veri 19 Eki–30 Kas pkl.
- SPOT, gerçek teklifle giriş ('kopya'): hiçbir dilim artı değil (<0,5x −%7,2 · 1–2x −%5,9 · 2–4x −%5,5 · 4–8x −%8,9 · ≥8x −%4,7).
  Yalnız seçili trader'lar (21 g 'ana' ≥ %5): <0,5x −%2,9 · 1–2x −%1,4 · 2–4x −%1,1 · 4–8x −%6,2 · ≥8x −%12,1 -> büyük işleme büyük
  boy spotta zararı BÜYÜTÜR. 'ana' (trader'ın fiyatı) ≥8x +%1,0 ama H1 −5 / H2 +7, küme −3,8 ± 4,1: o da güvenilir değil.
- KALDIRAÇ 'ana', seçili (30 g ayna ≥ %1), büyük coin ve >10x hariç: <0,5x +%0,16 (n401) · 0,5–1x +%0,40 · 1–2x +%0,40 · 2–4x +%0,57
  (n111) · 4–8x +%0,85 (n40) · ≥8x +%0,49 (n30). Yön tutarlı ama yarılar tutarsız, GA'lar örtüşüyor. Kademeli boy (<0,5x ×0,5,
  ≥2x ×1,5) risk birimi başına ~+%0,35 -> ~+%0,41: gürültü içinde. Bütün trader'larda etki yok (hepsi −%0,1 civarı).
- Not: 12 Kas'tan beri yürürlükteki `asiri_inanc` (işlem ≥ hesabın 1,5 katı -> kopyalanmaz) farklı ölçü (hesaba göre) ve o uçta eksi.

## 30 Kas 21:45 — "Spotta kim kazanıyor" (tartışma; ölçüm yok)
Para akışı: geç alıcı (biz dahil) -> erken alıcı (keskin nişancılar, trader fiyatı +%13 / bizim fiyat ~+%21 üstü) + ücret toplayanlar
(havuz likidite sağlayıcıları, protokol, doğrulayıcı / MEV). Meteora DLMM anlık görüntü (30 Kas, ilk 100 havuz, TVL >= 50 bin $): günlük ücret / TVL
medyan %0,22; bizim işlem yaptığımız token havuzlarında mihao-SOL %1,28, SI-SOL %0,96, Rings-SOL %2,68 / gün. Değer kaybı (IL) hesaba katılmadı.
Kullanıcıya önerilen: likidite sağlayıcılığı + bekleyen limit alımı gölgede ölçülsün (karar bekliyor).

## 30 Kas 21:55 — Likidite sağlayıcılığı (Meteora DLMM) simülasyonu, 30 gün (yalnız ölçüm)

Veri: Meteora açık API (havuz, TVL, taban ücret) + GeckoTerminal saatlik OHLCV (31 Eki–30 Kas). DİKKAT: GeckoTerminal `currency=token`
modunda hacim KARŞI PARA (SOL) cinsinden; SOL fiyatıyla çarpılmalı (ilk turda 72 kat düşük çıktı). Model: 1 SOL, yarısı token'a
çevrilir, fiyatın ±w aralığına düz likidite (v3 formülü); ücret = saatlik hacim × taban ücret / bugünkü TVL, yalnız aralık içindeyken;
fiyat 6 sa aralık dışında kalınca yeniden kurulur (yarısı takas, ücret + %0,2 kayma). Betik scratchpad `lp_sim.py`.
- 22 havuz ortalaması (30 güne ölçekli, SOL cinsinden, SOL tutmaya göre): w%5 −%35 · w%15 −%20 · w%30 −%10 · w%60 +%1 · geniş
  (±%100, yeniden kurma yok) +%8 (16/22 artı). Dar aralık + yeniden kurma = yükselişte sat, düşüşte al: meme'de yıkıcı.
- Büyük / ilişkili çiftler (geniş aralık): SOL-USDC +%20..22 (ücret %7–9; kalanı SOL'ün −%26 düşüşünden: yarısı USDC), SOL-HYPE +%13
  (ücret %13,5), DOGE-SOL +%29 (ücret %28), SPCX-SOL +%25, HYPE-SOL +%5, cbBTC-SOL +%2.
- Meme havuzları: ücret %13–34 ama fiyat yolu sonucu belirliyor (mihao −%20, ANSEM −%20, ZCAT −%17 / baton +%34, BP +%22).
- Abartı kaynakları: (1) ücret payı havuz ortalaması sayıldı; geniş aralık havuzun yoğun likiditesinden AZ pay alır (gerçek ücret
  büyük olasılıkla 2–5 kat düşük); (2) bugünkü TVL sabit; (3) havuzlar bugünkü ücret oranına göre seçildi (yaşayan havuz yanlılığı);
  (4) tek 30 gün. Dinamik ücret dahil edilmedi (tek iyimser olmayan taraf).
- Düzeltilmiş ölçü (`lp_sim2.py`): LP − aynı 50/50 karışımı tutmak (= ücret − değer kaybı; fiyat yönünden bağımsız), 14 günlük
  pozisyon, 3 günde bir başlangıç (6 başlangıç), ücret payı k = 0,3 / 0,5 / 1 (gerçekçi 0,3–0,5). 14 gün için:
  DOGE-SOL +%3,7 / +%6,3 / +%12,6 (6/6 artı) · SOL-HYPE (bin 4) +%2,0 / +%3,3 / +%6,6 (6/6) · HYPE-SOL (bin 20) +%0,8 / +%1,3 / +%2,6 (6/6)
  · CARDS-SOL +%1,7 / +%3,2 · ZEC-SOL +%0,2 / +%1,2 · SPCX-SOL 0 / +%1,1 · SOL-USDC −%0,6 / +%0,1 · cbBTC-SOL ~0 · JLP-SOL eksi ·
  meme: SI-SOL −%18 / −%16 (0/6), USELESS −%2,4, MET −%1,9; baton/BP artı ama aralığı geniş.
  SOL-USDC'nin önceki +%20'si ücret değil, yarı paranın USDC'de durmasıydı (SOL −%26).
- Maliyet (Meteora belgeleri): pozisyon kirası ~0,057–0,059 SOL (iade edilir), hiç açılmamış bin dizisi başına ~0,075 SOL (İADE
  EDİLMEZ); 69 bin üstü aralık ek kira (iade). Küçük bin adımlı havuzda geniş aralık çok sayıda bin dizisi ister -> 200 $'da ±%10–15
  aralık, zaten aktif bölgede.
- Kullanıcıya önerilen: bot cüzdanı DEĞİL (mutabakat bozulur), ayrı cüzdandan elle küçük pozisyon (0,3–0,5 SOL, DOGE-SOL ya da SOL-HYPE)
  + salt okunur izleyici (gerçek k ölçülür). Karar bekliyor.

## 30 Kas 22:10 — Kaldıraç optimizasyonu: B3 (yön filtresi) ve B4 (stop) ölçüldü; masraf bulgusu (yalnız ölçüm)

Kullanıcı: likidite istemedi, "spotu ve kaldıracı daha da optimize etmeliyiz". Seçili küme (30 g ayna ≥ %1, büyük coin ve >10x hariç).
- **B3** (`b3.py`, BTC 1 sa mum): 60 günde BTC −%31 (84.623 -> 58.290). Long kopyalar BTC'nin HER durumunda eksi (24 sa yükselişte −%1,8
  n36, 7 g ortalama üstünde −%1,55 n65), short'lar her durumda artı (3 g yükselişte +%4,3 n49). Veride tek rejim var: filtre "short'a
  geç" demek olur, yükselişte ters teper. Sınanamaz -> kurulmadı. (Düşüş piyasasında tepki yükselişinde açılan long'lar en kötüsü.)
- **B4** (`b4_cek.py`, `b4_sim.py`, 15 dk HL mum, 1074 sinyal): basit simülasyonda (yalnız stop + trader çıkışı) dar stop kenarı
  eritiyor gibi görünüyordu (stopsuz +%0,52, %15 +%0,44, canlı benzeri %30/kaldıraç +%0,21). AMA gölgenin tam fiyatlı kollarıyla
  eşleşik denetimde: stop50 − ana +0,02 ± 0,03 (n589), stop30 − ana +0,05 ± 0,11; ayna_saf (stopsuz, süreli kuralsız) − ana −0,48 ± 0,50.
  Canlı kuralın süreli kâr / süreli stop çıkışları değer katıyor; stop genişliği fark etmiyor. Değişiklik yok.
- **Masraf (gerçek 203 kapanış):** ücret 2,84 $ = notional'in %0,090'ı (taker %0,045 × 2); net pnl −0,94 $, ücretsiz +1,90 $.
  Ücret kârdan büyük. Maker (%0,015) ilk giriş + taker yedek ile ücret ~1/3'e iner (~+1,9 $ / 15 g bu boyda). Sıradaki aday: B1.
- Spot: kopya içinde ölçülecek kural kalmadı (giriş süzgeçleri, çıkış kolları, göreli boy, trader seçimi, rejim anahtarı hepsi
  ölçüldü); masraf tabanında küçük boyla sürüyor.

## 30 Kas 22:25 — KALDIRAÇ GİRİŞİ: önce maker (ALO), dolmayan kısım IOC (kullanıcı: "Evet, kur")

Neden: gerçek 203 kapanışta ücret 2,84 $ (notional'in %0,090'ı, taker %0,045 × 2), net −0,94 $; ücretsiz +1,90 $ (DURUM 30 Kas 22:10).
- `hl/borsa.py: maker_giris` — boy yukarı yuvarlanır; kendi taraftaki en iyi fiyata (alış: en iyi alış, satış: en iyi satış) ALO
  (post-only) emir; `aralik` 1 sn'de bir orderStatus; `maker_bekle_sn` (8) dolmazsa iptal + son durum okunur, dolan = ilk − kalan;
  kalan ≥ en küçük emir + 0,5 $ ise IOC ile tamamlanır (küçük kalan bırakılır: pozisyon biraz küçük açılır).
  Doğrudan IOC'ye düşülen (emrin borsaya gitmediği kesin) durumlar: kitap okunamadı, bağlantı kurulamadı, post-only reddi.
  GÜVENLİK: ALO yanıtı okunamadı / iptal isteği ağ hatası / iptal sonrası hâlâ 'open' ya da durum okunamıyor -> HTTPError /
  BelirsizYanit -> masa 'belirsiz' yazar, `belirsiz_coz` hesapla eşleştirir (çift giriş açılamaz). Yalnız GİRİŞ; ekleme, azaltma,
  kapanış ve stoplar IOC kalır.
- `kaldirac/masa.py`: `kaldirac.maker_giris` açıksa giriş bu yoldan; ücret = maker boy × %maker_ucret_pct (0,015) + taker boy ×
  hl_taker_pct; `durum_json.giris_maker` = dolumun maker payı, `giris_maker_not` = IOC'ye düşme nedeni (kitap_yok / baglanti / red).
- `ayar.py`: `kaldirac.maker_giris` True, `maker_bekle_sn` 8 (0–30), `maker_ucret_pct` 0,015 (0–0,1). Kapatma: `maker_giris` False (sıcak).
- İzlenecek: maker payı, IOC'ye düşme oranı, giriş fiyatı ↔ sinyal anı orta fiyat (seçim yanlılığı: maker ancak fiyat bize doğru
  gelince dolar), ücret / notional. Ölçüt: ücret/notional %0,09 -> ≤ %0,06 ve giriş kayması kötüleşmemeli.
- Test: `tests/test_30kas_maker.py` (16: tam / hiç / kısmi / küçük kalan, post-only reddi, iptal hatası, açık kalan, okunamayan durum,
  bağlantı, kitap yok, ALO okuma hatası, masa ücret + iz, ayar kapalı -> IOC). 91 dosya, 2044 test geçti.

## 30 Kas 22:45 — Akşam kontrolüne MAKER GİRİŞ satırı; ilk canlı maker giriş doğrulandı
`araclar/aksam_kontrol.py: maker_ozet` (bölüm 4, kaldıraç): 30 Kas 22:26:37'den beri giriş sayısı, maker payı (tam / kısmi / hiç),
IOC'ye düşme nedenleri, giriş ücreti / notional ve giriş kayması (trader fiyatına göre, aleyhimize +), maker öncesi 14 günle yan yana.
En az 15 girişte kayma 0,1 puandan fazla kötüleşirse SARI bayrak.
İlk canlı giriş #345308 XTEN long 22:30:51: HL userFills iki parça (89 + 22 = 111), ikisi de crossed=False (maker), ücret 0,002328 $
= defter 0,0023288 $ (%0,015); giriş 0,13987 / trader 0,13986 (+%0,007). İkinci parça 11. saniyede doldu (iptal ulaşmadan); son durum
okuması tam dolumu doğru yakaladı.

## 30 Kas 23:00 — Spot kaybının bileşenleri: maliyet değil SİNYAL (yalnız ölçüm)
Gerçek 86 spot kapanış (ort maliyet 0,111 SOL): sonuç −%4,29. Ağ ücreti + bahşiş / maliyet %0,09; giriş fiyatı trader'ın
üstünde ort %0,21 (medyan %0,05); teklife göre kayma %0,21. İkizli 52 işlemde aynı sinyal: 'ana' (TRADER'IN FİYATINDAN gir) −%8,50 ·
'kopya' (bizim teklif) −%6,84 · gerçek −%7,23 -> kayıp yürütmeden değil: trader'lar bu olgun havuz alımlarında KENDİ fiyatlarında da kaybediyor.
(Seçili trader'ların 'ana' +%13'ü yeni token keskin nişancılığıydı: orada sorun fiyat farkı; çekirdek evreninde sorun sinyal.)
Olgun evrende (alım ≥3000 $, likidite 30 bin–1 M $, havuz ≥7 g) kendi fiyatında kazanan trader seçimi (ileri; 14–30 g pencere):
n20–30 / 10–16 token, ort +%2..+%5 ama token ortalaması −%3..−%7, en iyi 3 token hariç −%11..−%16 -> kenar yok.
Sonuç: spotta maliyet ya da hız optimizasyonu kazanç üretmez (maliyet zaten ~%0,3). Kalan kaldıraçlar: daha az gerçek işlem
(nöbet / anahtar) ve kopya DIŞI sinyal (ör. olgun token'da büyük alım sonrası düşüşü alım — ortalamaya dönüş; ölçülmedi).

## 30 Kas 23:20 — "60+ puan ve 3000 $+ kazandırmıyor mu, puanlama yanlış mı?" (yalnız ölçüm)
Çekirdek giriş (canlı): alım ≥3000 $, likidite 30 bin–1 M $, havuz ≥7 g, puan ≥45 (kopya_min_puan), 12 sa trend <%10, fiyat bandı, güvenlik.
Puan × alım ızgarası (19 Eki–30 Kas pkl, puan sinyal anındaki değer):
- TRADER FİYATINDA ('ana') puan doğru sıralıyor, iki yarıda da: 1–3k $ <45 −%7,7 · 45–60 −%6,4 · 60–75 −%2,5 · 75+ +%12,4 (tok ort +%12,4);
  3–10k $ −%1,9 / +%1,7 / +%6,1 / +%13,1. Puanlama YANLIŞ DEĞİL.
- BİZİM TEKLİFİMİZDE ('kopya') fark kayboluyor: 1–3k 75+ +%0,5 · 3–10k 75+ −%6,0. 'ana' − 'kopya' farkı puan arttıkça büyüyor
  (<45 ~1 puan, 75+ 12–19 puan): iyi trader'ın kazancı ilk dakikalarda; bize kalan, fiyatı kaçmayan (kötü) alımlar.
- Çekirdek (≥3000 $, olgun) eşik: <45 −%1,6 (tok −2,2) · ≥60 +%0,6 (H +6,4 / −5,1; tok −4,4; ilk 3 hariç −9,1) · ≥65 +%1,8 (tok −3,4) ·
  ≥75 +%0,8 (tok −3,4) -> eşik yükseltmek tutarlı iyileşme getirmiyor; değişiklik yok.

## 1 Ara 00:20 — "Fiyat trader seviyesine geri dönerse al" kuralı ölçüldü (yalnız ölçüm)
Veri: yüksek puanlı trader (≥75, alım ≥1000 $) sinyalleri 6–30 Kas, 111 sinyal; GeckoTerminal 1 dk mum (USD), maliyet %1,5 gidiş-dönüş;
çıkış = gölge 'ana' kolunun çıkış anı (normal kurallar + trader satışı). Betikler scratchpad `dip_cek.py`, `dip_sim.py`, `geri_don.py`.
- Doğrulama: trader fiyatından hemen gir -> +%8,4 (gölge 'ana' +%12,7; dakika çözünürlüğü + maliyet farkı).
- 1 dk sonra piyasadan gir: −%10,5 (ilk dakikada fiyat trader'ın medyan %8,8 üstü).
- KURAL (fiyat trader seviyesine dönerse, trader satmadan al, aynı çıkış): dolan 77/111 -> bizim −%4,9; AYNI sinyallerde trader'ın kendi
  sonucu yalnız +%0,2. Dolmayan 34 sinyalde trader +%41,2. Seviye +%2 / +%5: −%4,6 / −%5,0 (dolmayanlarda trader +%41 / +%47).
- Neden: trader'ın ortalama kârı, fiyatı hiç geri dönmeyen ~%30 sinyalden geliyor. Geri dönmeyi beklemek bunları kendiliğinden eler;
  geri dönenler trader için de başa baş, bize (dönüşün devamı + maliyet) eksi. Bekleme süresi ve seviye değiştirmek bunu düzeltmiyor
  (5 dk–10 sa, +%2..−%30 limit ızgarası hepsi eksi; dip_sim.py).
- Çekirdek grubu (büyük alım sonrası düşüş) verisi iniyor; sonucu ayrıca yazılacak.

## 1 Ara 00:50 — "Fiyat trader'ın %1 üstündeyse girme" sorusu -> ADAY KURAL: yüksek puan + hafif yukarı onay (yalnız ölçüm)
Ölçü: gölge pozisyonun açılışında akış fiyatı / trader fiyatı − 1 (`pozisyon.kayma_pct`, trader fiyatının altı 0'a kırpılır), sonuç
'kopya' kolu (bizim Jupiter teklifi + çekirdek çıkış kuralı).
- Çekirdek evreninde sinyallerin 893/1017'si zaten fark ≤ 0: "+%1 üstüyse girme" orada etkisiz (fark %1–10 olanlar daha iyi, n az).
- Yüksek puan (≥75), 'kopya': fark ≤0 −%6,8 (n877) · %0–1 +%18,5 (n70; H +14,6/+22,3) · %1–3 +%13,4 (n79) · %3–10 −%1,5 · %10+ −%2,4.
  Mekanizma: trader'dan sonra fiyat BİRAZ yükselmişse alıcılar takip ediyor ama kaçmamış; yerinde / aşağıdaysa takip yok (kötü).
- Puan ≥75 + fark %0,1–3: n149 / 111 token / 91 trader, +%15,8 (H +18,8/+12,9), token ort +%12,8, en iyi 3 token hariç +%7,8, haftalar
  45–47 hepsi artı; batan (≤−%80) %9, ≤−%40 %21. Çoğu alım <1000 $, likidite <30 bin $, havuz yaşı bilinmiyor / <1 sa.
- Duyarlılık: puan ≥65/70/75 ve fark üst sınırı %1/2/3/5'in hepsinde artı; en dengeli puan ≥70 + %0,1–3: n265, +%13,7 (H +11,8/+15,6),
  token ort +%8,9, ilk 3 hariç +%5,7. Puan ≥80 n az, zayıf. Bugün çok kesit bakıldı (çoklu test): canlıya en küçük boyla, bütçeli.

## 1 Ara 01:30 — SPOT YENİDEN DÜZEN: çekirdek kapandı, ONAY CEBİ canlıda (kullanıcı: "tam boyla kuralım", "batmaya karşı mekanizma",
## "işlem sınırı koymayalım", "geçmişten gelen spot işlemlerini kapat, sadece gerçekten kâr ettirenleri ekleyelim")

**Batma koruması ölçümü** (aday küme puan ≥70 + fark %0,1–3, 'kopya', n256, batan %7): batanlar havuzu <15 dk (%19) ve 5 dk alım/satım
3–6 (%26) dilimlerinde. Seçenekler: havuz <1 sa hariç n181 +%13,8 batan %3 · + alım çılgınlığı (al/sat ≥3) hariç n177 +%14,2 (H +9,8 /
+18,6) token ort +%13,5 ilk 3 hariç +%9,2 batan %3 ≤−%40 %15 (SEÇİLDİ) · kalabalık k10≥10 hariç benzer. Yaş / oran bilinmiyorsa geçer
(bilinmeyen yaş n122 +%19,8 batan %5). Betikler scratchpad `batma.py`, `koruma.py`.

**Kod:**
- `spot/cep.py`: `on_eleme_onay`, `onay` (puan, yaş, alım çılgınlığı, zarar bütçesi; açık / günlük sınır YOK), `onay_fark_uygun`.
- `spot/masa.py`: `cep.cekirdek_aktif` False ise çekirdeğin alacağı sinyal `cekirdek_kapali` ile cep yoluna gider; cep sırası onay ->
  seçim -> koşucu; onay cebine kalabalık (maks_uzlasi, kalabalik_24sa) uygulanmaz (gölgede yoktu); küçük alım ön elemesi onay adayını
  geçirir; `_fiyatla_ac`'ta fark gölgeyle (lab._ac_yaz) aynı yoldan: ≤3 sn taze DEX fiyatı yoksa kendi teklifimiz, trader'ın altı 0;
  `oz.onay_fark` pozisyona yazılır. Güvenlik denetimleri ve tek trader patlama freni (10 dk'da 8 token / açıkların %40'ı) aynen.
- `ayar.py`: `cep.cekirdek_aktif` (varsayılan True), `cep.onay_aktif` (False), `onay_min_puan` 70, `onay_fark_alt_pct` 0,1,
  `onay_fark_ust_pct` 3, `onay_min_yas_sa` 1, `onay_maks_alsat` 3, `onay_boy_pct` 2, `onay_butce` 0,15, `onay_bas_ts`. Panel
  açıklamaları (`cep.aktif`, `cep.onay_aktif`) ve karar nedeni çevirileri (kurallar.NEDEN_TR) güncellendi; DEVIR_NOTLARI spot bölümü başı.
- Canlı ayar (settings.json): cekirdek_aktif False, onay_aktif True (motor yeni kodla başladıktan sonra yazıldı).
- Test: `tests/test_1ara_onay_cep.py` (16). 92 dosya, 2060 test geçti.

**Açık pozisyonlar:** kullanıcı "hemen sat" dedi; gerçek para alım-satımını Claude tetiklemez -> kullanıcıya `spot.maks_saat` 48 -> 0,01
(hepsi kapanınca 48'e geri) yolu verildi.
**İzlenecek:** ilk 20–30 onay işlemi gölge ikiziyle ('kopya'); batan oranı; patlama freni / bant / onay_fark retlerinin sayısı.
- Ek (1 Ara 00:55): büyük alım sonrası DÜŞÜŞTEN alım (çekirdek evreni, 117 sinyal / 49 token, `dip_sim.py`): trader fiyatından ya da
  biraz altından −%6 civarı; −%10 / −%20 / −%30 limitler (5 dk–10 sa) dolum %7–68, sonuç −%9..+%7 ama iki yarı tutarsız, sinyal başı
  beklenti ≤ 0. Kurulmadı. `cep.py` sağlık özetine `cekirdek.aktif` ve `onay` (bütçe sayaçları) eklendi (/api/saglik -> cep).

## 1 Ara 01:05 — "Herkes alıyorsa onların ortalamasından gir" ölçüldü: GEÇMEDİ (yalnız ölçüm)
36.081 gölge ('kopya' = bizim teklif + çekirdek çıkış). Son 30 dk'da aynı token'ı alan farklı izlenen trader sayısı (1 / 2 / 3–4 / 5–9 /
10+) × bizim giriş fiyatımızın onların USD ağırlıklı ortalama alış fiyatına göre konumu (%5+ altı … %20+ üstü): bütün hücreler −%5..−%10
(token ortalaması −%6..−%19); ortalamanın %5+ altından girmek de eksi (2 trader −%5,3, 5–9 trader −%7,6, 10+ −%9,5). Kalabalık tek başına
kenar değil; kurulmadı. (Onay kümesinde 2–3 trader dilimi iyi görünüyordu: puan / fiyat onayı olmadan bu bilgi taşımıyor.)
Canlı doğrulama (00:53 yeniden başlatma, temiz kapanış): /api/saglik -> cep.cekirdek.aktif False, cep.onay aktif, bütçe 0.

## 1 Ara 01:40 — Yeni kâr kuralı araması (zaman bölmeli doğrulama): onay dışında GEÇEN YOK; onay cebi doğrulandı (yalnız ölçüm)
Veri: 36.085 gölge 'kopya' (bizim teklif + çekirdek çıkış), 29 Eki–1 Ara; sinyal anı özellik tablosu (scratchpad `oz_tablo.py`):
puan, fiyat farkı, alım $, likidite, havuz yaşı, mcap, d5/d1/d24, 5 dk al/sat, 10 dk kalabalık, trader'ın geçmiş 21 g 'kopya' ortalaması
(yalnız önceden kapanmış), kaynak, günün saati. Onay cebinin aldığı sinyaller çıkarıldı (tamamlayıcı cep aranıyor).
Yöntem (`kural_ara.py`): ilk %60 (21 Kas 11:09'a kadar) keşif — tek ve iki koşullu bütün kombinasyonlar; son %40 doğrulama.
- Sıkı ölçüt (n≥60, tok≥40, ort > %3, token ort > 0, ilk 3 token hariç > 0): keşifte 1 aday, doğrulamada 0.
- Gevşek ölçüt (n≥40, ort > 0): keşifte 4 aday (ör. likidite <100 bin & havuz <15 dk +%12,4), DÖRDÜ DE doğrulamada eksi
  (token ort −%5..−%7). Kopya sinyal evreninde onay dışında kalıcı artı yok.
- ONAY CEBİ aynı sınavda (eşikler tüm veriden seçilmişti; yine de): korumalı ilk %60 n108 +%12,0 (tok +%13,6, h3 +%7,1) · son %40 n69
  +%17,7 (tok +%12,4, h3 +%3,6, batan %1). Korumasız son %40 h3 −%1,9 -> batma koruması gerekli. Haftalar: +21 / +11 / +8 / +29 (%).

## 1 Ara 01:20 — Genel kontrol (aksam_kontrol + tam_kontrol) ve maker giriş hatası düzeltmesi
- Mutabakat: spot fark +0,00002 SOL (eski 0,0306 arındırılmış), kaldıraç HL 248,25 $ ↔ defter 248,24 $, 9 pozisyon borsa = defter.
  Telegram 2 dk önce gönderdi; çöken görev yok; kasa serisinde boşluk yok. Açık: kaldıraç 9, spot 5 (eski kuralla açılmış; kendi çıkışları).
- Olay döngüsü kilit uyarıları (1,1–1,4 sn, SSL okuma): bugün 35, 28 Kas 172 — olağan aralık; bir kısmı aynı saatlerde çalışan ağır
  ölçüm betiklerinin CPU yükü. Yeni kodla ilişkisi yok.
- LIT kapanışı 21:48'de ilk denemede dolmadı (kayma), ikinci denemede kapandı (süreli stop). Sorun yok.
- HATA (düzeltildi): kPEPE girişi 01:07 'emir dolmadı' ile iptal. Maker emir dolmadı, iptal edildi; yedek IOC'ye en küçük emir şartı
  (kalan × fiyat ≥ min_notional + 0,5) uygulandığı için boy en küçük emir civarındayken (~10 $) IOC hiç gönderilmedi. Borsada pozisyon
  oluşmadı (hesap = defter). `hl/borsa.maker_giris`: hiç dolmadıysa yedek IOC her zaman tam boy; şart yalnız kısmi kalan için. Test +1
  (test_30kas_maker 17), 92 dosya / 2061 test geçti.
- Onay cebi canlı: 00:54'ten beri 1 uygun aday, 1 genç havuz reddi (onay_genc_havuz); henüz giriş yok. Maker giriş: XTEN, TRUMP %100 maker.
- Değişiklik bekçisi: bugünkü kod değişiklikleri git'e commit edilmedi (kullanıcı isterse yapılır).

## 1 Ara 02:00 — Onay cebi çıkış kuralı ölçümü (karar: değişiklik yok)

Veri: onay koşuluna uyan 256 geçmiş sinyal (puan ≥70, fiyat trader'ın %0,1–3 üstü); GeckoTerminal 5 dk mumları + trader satışları,
`kurallar.spot_adim/spot_ayna` ile 20 çıkış varyantı. Zaman bölmeli (ilk %60 keşif / son %40 doğrulama), token kümeli %95 aralık.
Simüle edilebilen 155 (korumalı 112); mumu eksik/kısa 101 sinyal dışarıda kaldı (gölge ort +%21, ama %22'si −%50'den kötü: batanlar
dışarıda kalanlarda yoğun).

| varyant (korumalı, mevcuta fark) | keşif | doğrulama | tümü ± |
|---|---|---|---|
| stop yok | +3,7 | +3,7 | +4,8 ± 5,5 |
| stop %50 | +1,9 | −0,4 | +1,7 ± 3,5 |
| stop %25 / %30 | −2,2 / +0,2 | −4,0 / −3,0 | kötü |
| kâr kilidi 1,2x→1,0 | +2,5 | +1,5 | +1,4 ± 2,8 |
| süreli stop+kâr yok | +5,4 | +0,9 | +4,6 ± 7,5 |
| ayna yok / merdiven yok / ana para yok | — | — | kötü ya da gürültü |

Yorum:
- Hiçbir varyant aralığı sıfırı geçmiyor (korumalı); en tutarlı görünen "stop yok" bile ±5,5 içinde.
- Simülasyon karamsar: mevcut kural simde +%3,3, gerçek gölge 'kopya' (aynı kural, tik tik) +%7,0. 5 dk mumda iğneler stopu
  gerçekte olduğundan sık tetikliyor; "stop yok"un kazancı büyük ölçüde bu ölçüm yanlılığı. Batanlar da simden düşenlerde yoğun,
  yani stopu kaldırmanın riski eksik ölçülüyor.
- Sıkı stop (%25–30) açıkça kötü; mevcut %40 doğru tarafta. Merdiven, ayna, ana para çıkışı korunmalı.
- Karar: çıkış kuralı değişmiyor. İzlenecek: onay cebinin ilk 20–30 gerçek kapanışında stopla kapananların sonradan ne yaptığı
  (gölge ikizi) — stop gerçekten kazananları kesiyorsa o zaman %50'ye çekmek tartışılır.

## 1 Ara 09:50 — "Spot işlem açılmıyor" incelemesi (hata yok)

Son spot giriş 30 Kas 16:51 (MORPHO); çekirdek 00:44'te kapatıldı, açık giriş kapısı yalnız onay cebi. 00:44–09:47 arası:
- Onay ön elemesini geçen (puan ≥70) 46 sinyal: 22 genç havuz (<1 sa, batma koruması), 1 alım çılgınlığı, 9 onay_fark
  (8'i fiyat trader'ın altında/yerinde = %0,00 — gölgede de 'taban'; takip yok, doğru), 1 tanesi +%10,8, kalanı bant_ust
  (Jupiter teklifi trader'ın %3+ üstü).
- Gölgede onay koşuluna uyan (lab kayma %0,1–3, puan ≥70) yalnız 3 sinyal: pork, WEIRDCORE (genç havuz) ve Marvin
  (DexScreener +%0,44 ama gerçek Jupiter teklifi +%10,8 -> bant_ust; DEX fiyatı bayatmış, bant doğru korudu).
- Aday sıklığı haftalardır düşüyor (korumalı: 21–23 Kas günde 19–30, 26–30 Kas günde 0–9); gece saatleri de sakin.
- Sonuç: kod doğru çalışıyor; sessizlik kuralın seçiciliği + sinyal azlığı. Beklenen: günde ~0–7 giriş.
- Ölçüm notu: onay geriye dönük testinde 'kopya' girişi DexScreener fiyatıydı; canlı giriş gerçek teklifle bant içindeyse olur.
  Marvin gibi DEX'in bayat olduğu durumlar testte kârlı sayılmış olabilir — ilk gerçek işlemlerde gölge ikiziyle karşılaştır.

## 1 Ara 10:20 — Değerlendirme: spot doğru yolda mı, kaldıraçta optimize edilecek ne var

Spot:
- Onay kuralının geçmiş kümesi (korumalı, n178) fiyat kaynağına göre ayrıldı: Jupiter teklifiyle fiyatlanan gölgeler n103
  ort +%20,8 (medyan +%9,3, en iyi 3 token hariç +%13,0); DexScreener fiyatlı n75 ort +%5,2 (en iyi 3 hariç −%1,3).
  Canlı giriş gerçek teklifle yapıldığı için kenar gerçekçi alt kümede duruyor (DEX bayatlığı kaygısı tersine çıktı).
- Kanıt kapısı (eski kurallar): n89, beklenti −%4,5, kâr faktörü 0,69 -> çekirdeği kapatmak doğruydu. Değişiklik yok.

Kaldıraç (7 g: 111 kapanış, +4,78 $, ücret 1,76 $; kanıt kapısı n211, kâr faktörü 1,04, GA sıfırı kapsıyor, en iyi 3 hariç −10,6):
- Çıkış kolları (lab, 7/14 g, eşli ana'ya fark): hiçbiri ana'yı geçmiyor (sure_yok +0,03/−0,09; stop30 0; canli* −0,1..−0,2;
  ayna_saf −1). Çıkış ayarlı, değiştirilecek bir şey yok.
- 7 g zararın kaynağı stop: 8 işlem −21,4 $ (4'ü küçük coin short'u, 2 saat içinde). Sinyal düzeyinde (21 g, lab ana, fiyat
  getirisi) short-alt diğer gruplardan kötü DEĞİL (+%0,12; doğrulama yarısında hepsi piyasayla birlikte dönüyor) -> kural yok.
- Seçimli kopya cebinin gölgesi: n517, ort ~0, yön dengeli +%0,21, en iyi 3 hariç −%0,27. Kenar küçük ve kanıtsız; kaldıraçta
  kaldıraç kolu olarak geriye kalan tek büyük kol trader seçimi (çıkış ve maliyet tarafı zaten yapıldı).

## 1 Ara 10:50 — Kaldıraç trader seçimi araştırması (kural değişmedi)

Veri: lab 'ana' kolu (canlının ikizi), 19 Eki–1 Ara, büyük coinler (secim_haric) ve tahmin piyasaları hariç 29.740 gölge; ilk 21 gün
yalnız geçmiş birikimi, değerlendirme 20.871 sinyal / 660 trader. Ölçü "artık" = fiyat getirisi − aynı 4 saatlik dilim ve aynı
yöndeki bütün sinyallerin ortalaması (piyasa/yön etkisi çıkar). Trader kümeli bootstrap %95 GA. Betikler scratchpad ksec_*.py.
- Seçimsiz hepsi: artık 0,000. Canlı 'secili' etiketli (etiket son günlerde, n530 / 84 trader): artık +0,267 (H1 +0,11 / H2 +0,42;
  GA −0,05..+0,58); aynı dönemde etiketsizler −0,013. Mevcut seçim (trader'ın kendi turları, 30 g, %1) ayırıyor ama kanıt dar.
- **Kendi kopya sonucumuza göre seçim işe yaramıyor** (36 varyant: 14/30 g × n≥10/20/40 × ham/artık × eşik 0/0,25/0,5):
  hiçbiri iki yarıda + ve en iyi 3 trader hariç + değil; daha çok geçmiş şartı (n≥40) sonucu KÖTÜLEŞTİRİYOR (14 g n≥40 >%0,5:
  −0,345, GA tamamen eksi). 28 Kas bulgusuyla aynı: "en kanıtlı" trader ileride en az kazandıran.
- Coin kalıcılığı (geçmiş 7/14 g artığı >0 ↔ ≤0): fark ≤0,05 puan, yok. Trader×yön kalıcılığı: yok (iki yarıda yön değiştiriyor).
  Coin×yön: genel kümede yok (+0,05 ↔ +0,01).
- Yalnız SEÇİLİ içinde coin×yön 14 g >0: +0,49 (n249, H1 +0,42 / H2 +0,56, en iyi 3 hariç +0,19) ↔ ≤0: +0,04 (en iyi 3 hariç −0,50).
  n küçük, GA geniş (−0,18..+1,13), çok varyant denendi -> kural değil, İZLEME ADAYI: secili etiketli gölge 1000'e ulaşınca yeniden ölç.
- Sonuç: kaldıraçta seçim tarafında da eldeki veriyle mevcut kuraldan iyisi bulunmadı (çıkış, maliyet, seçim üçü de ölçüldü).

## 1 Ara 17:20 — Dış göz (Neon) genel incelemesi: 6 düzeltme, onay cebi kanıtında önemli bulgu (kullanıcı: "Neon kotası açılmış olabilir, sistemi incelet, dış göz baksın")

- Neon: veri/dis_goz/derin_20261201_1626/cevap_*.md (10 görev, sorular_20261201_genel.md; gemini-4-neon-high, 5 tur ≈ 39 dk). Kota açıktı.
- **İlk kontrol (canlı para):** Neon'un "askıda ALO emri" örneği STRK #347849 (oid 621072307287): HL orderStatus 'canceled', açık emir 0,
  STRK pozisyonu yok; defter ↔ HL 7/7 aynı (ASTER INJ LIT TRUMP VVV XMR ZEC). Para kaybı yok.
- **DÜZELTİLDİ (doğrulandı):**
  * `hl/borsa.maker_giris`: maker kısmı dolmuşken yedek IOC kesin hatayla (fiyat yok / borsa reddi, RuntimeError) düşerse masa girişi
    'iptal' yazıyordu -> dolan maker kısmı borsada sahipsiz kalırdı. Artık dolan kısım pozisyon olarak döner (ağ hataları 'belirsiz'e gider).
  * `hl/borsa.acik_emir_iptal` (yeni) + `kaldirac/masa.belirsiz_coz`: hesap okunmadan önce belirsiz / yarım satırların coinindeki bekleyen
    emirler iptal edilir; okunamazsa o turda karar verilmez. Önceden borsada bekleyen ALO hiç iptal edilmeden satır 2 dk sonra 'iptal'
    yazılıyordu (yeniden başlatmada kesilen 8 sn'lik bekleme ya da iptal sonrası 'open' kalan emir). Emir sonradan dolarsa sahipsiz pozisyon.
  * Kaldıraç ikizi 'canli' -> 'ana': 28 Kas 17:25'ten beri canlı masa aktif çıkışta, ikizi 'ana'. `kaldirac/cep.py` dönem anahtarı
    (net yön sınırı 8 <-> 4, bant cebi), `bekci.alfa_karnesi`, aksam_kontrol ikiz satırı, tam_kontrol E, olcum_red_firsat hâlâ eski kuralı
    ölçen 'canli'yı okuyordu. Etki bugün: anahtar yine KAPALI ('ana': dengeli +%0,43, ilk 3 coin hariç −%0,15; 'canli': −%0,32).
  * `spot/masa`: alım planı (durum_json) artık oz / kural taşır; `_acilis_yaz` bellek boşsa plandan alır. Önceden belirsiz_coz'un kurtardığı
    alım 'cep': 'onay' etiketini kaybediyor, onay bütçesine hiç sayılmıyordu (uçuştaki satırlar da sayılmıyordu).
  * `spot/masa`: çekirdek kapalıyken `yuksek_likidite` (> 1 M $) ve `taze_degil` süzgeçleri erken dönmüyor, eleme nedeni olur, cep yolu
    denenir. Önceden ≥ 3000 $ büyük alımlar onay cebine hiç ulaşmıyordu (aynı tokende 2.999 $ ulaşırken); onay ölçümü bu süzgeçleri içermiyor.
  * `risk.py`: onay cebi kanıt karnesine girmez (kendi bütçesi; kanıt çarpanı uygulanmıyor).
  * Testler: tests/test_1ara_dis_goz.py (5), test_24kas_alfa / test_28kas_kal_cep ikizi 'ana'. 93 dosya / 2066 geçti.
- **ÖNEMLİ BULGU (Neon S5, veride doğrulandı) — onay cebinin kenarı nereden geliyor:** onay koşullu gölgeler ('kopya' kolu):
  | yaş bilinen (DexScreener tanıyor; ≥ 1 sa koruması gerçekten işliyor) | n57 | +%2,2 | ilk 3 token hariç −%4,6 | yarılar +7,4 / −2,9 |
  | yaş bilinmeyen, DEX fiyatlı | n19 | +%14,1 | +%1,9 |
  | yaş bilinmeyen, Jupiter fiyatlı ('jup' +%20,8'in TAMAMI) | n103 / 81 token | +%20,8 | +%13,0 | +14,7 / +26,8 |
  Kenarın tamamı DexScreener'ın henüz tanımadığı ÇOK TAZE tokenlerde; "batma koruması" (havuz ≥ 1 sa, al5/sat5) bu tokenlerde hiç
  çalışmıyor ("bilinmiyorsa geçer"). Gerçek ↔ gölge ikiz farkı geçmiş gerçek işlemlerde küçük (çekirdek n40 +0,2 puan, koşucu −3,5,
  seçim ≈ 0) — gölge ölçümü gerçek işlemlerde tutarlı; ama YAŞI BİLİNMEYEN tokende hiç gerçek işlemimiz yok (0). Yani onay cebi gerçek
  parada denenmemiş bir alt kümeye dayanıyor. Karar kullanıcıda (bkz. öneriler).
- **KATILMADIM / ETKİSİZ:** `pilot_carpan_kaldirac` 0,5 (varsayılan pilot çarpanı da 0,5; etkisiz). Spot lab "sistematik yukarı yanlı":
  gerçek ↔ ikiz farkı küçük (yukarıda). Büyük hesap (≥ 100 bin $) normal trader'lar fiilen `boy_sisme` ile eleniyor (30 Kas'tan beri 9
  sinyal): DOĞRU ama tasarlanan "yarım boy" yerine dışlama; dilim gölgede −%0,1 / gerçekte −%1,04 -> zarar ettirmiyor, dokunulmadı.
- **AÇIK (önerildi, yapılmadı):** onay bütçesi yalnız kapanan K/Z'yi sayıyor (aynı anda çok sayıda taze token birlikte batarsa 0,15 SOL
  aşılabilir; açık zararı da sayma önerisi); `risk._dusus` çekim / yatırma zamanlama kayması ve `kayip / (simdi + kayip)` paydası (çekimde
  düşüşü büyütür); başarısız tx ücretleri, kira_iade ücreti, kırıntı ATA kirası defterde yok (küçük, kalıcı negatif sızıntı); maker
  bekleme süresince `_secim_kilit` tutuluyor (başka trader kapanışları 8 sn gecikebilir); `kayma_pct` dolum yerine mid farkı.
- Neon genel yorumu (özet): 4 günde ~20 kural değişikliği kanıt birikimini engelliyor; onay cebi 29 Kas seçim cebi gibi örneklem içi
  seçimle tam boy canlıda; 7 gün sabit deney penceresi + maker'ın net etkisini (ücret ↔ ters seçim) ölç; ~460 $ ile kopya mimarisinde
  anlamlı gelir gerçekçi değil (canlı Ar-Ge olarak konumlandır).

## 1 Ara 17:45 — Onay cebi bütçesi açık zararı da sayar (kullanıcı: "Evet, saysın") + spot araştırma paketi (Neon)

- `spot/cep.py`: `butce()` artık `acik_zarar` döndürür (açık pozisyonların anlık ZARARLARI; kazanç mahsup edilmez; `acik_kz` = gelen +
  maliyet × kalan/miktar × son/giriş fiyatı − maliyet). Onay cebi `net + acik_zarar ≤ −onay_butce` ise yeni giriş yapmaz; açık zarar
  toparlanınca giriş kendiliğinden sürer. Gerekçe: taze tokenler aynı anda birlikte düşerse hiçbiri kapanmadan 0,15 SOL aşılabiliyordu.
  `spot_cep_onay_durdu` bayrağı bütçe yeniden açılınca sıfırlanır (Neon: ikinci duruş bildirilmiyordu). Test: test_1ara_onay_cep (+4).
  93 dosya / 2070 geçti.
- Spot araştırması (kullanıcı: "Neon'a spot için araştırma yaptır, tüm işlemleri ver"): `araclar/spot_arastirma_paket.py` (yeni) paket
  klasörüne spot'a özel ayrıntılı veri ekler: spot_islemler_tum.csv (733: sim arşiv + gerçek, ikizleriyle), spot_golge_kopya_tum.csv
  (36.351 gerçek teklifli gölge), spot_golge_ana_1000usd.csv (9.206), spot_trader_ozet.csv, spot_huni_gunluk.csv, spot_kesitler_tum.md
  (226 bin gölgenin 23 kırılımı; kopya / ana; iki yarı, en iyi 3 token hariç). Sorular: veri/dis_goz/sorular_20261201_spot_arastirma.md
  (8 görev). Paket: veri/dis_goz/derin_20261201_1755/.

## 1 Ara 18:20 — Neon spot araştırması: 1–4. cevaplar (5–8 kota yüzünden ~21:20'de sürecek)

- Cevaplar: veri/dis_goz/derin_20261201_1755/cevap_001_002.md, cevap_003_004.md. Kota 4. sorudan sonra doldu; 5–8 `araclar/_tur_devam.py`
  ile kota açılınca çalışır.
- Neon özeti: (1) gerçek 91 kapanış −0,3175 SOL, ort −%4,4; zararın %52'si 28–30 Kas seçim + koşucu ceplerinden (15 işlem); çekirdek
  iki yarıda eksi (−1,2 / −2,1). Yürütme / ücret kayıp nedeni değil. (2) 36 bin gerçek teklifli gölgede sızıntısız tek boyutlu artı küme
  YOK; tek aday onay cebinin taze token kümesi. `ana` artı / `kopya` eksi makası ilk saniyelerdeki ters seçim (iyi trader alımlarının
  %72'sinde fiyat ilk 2–20 sn'de medyan +%21 kaçıyor); bu mimaride kapatılamaz. (3) taze token kümesine pilot boy (%0,7), bütçe 0,10,
  en çok 3 açık öneriyor. (4) puan `ana` koluyla hesaplanıyor -> kopyalanamayan hızlı trader'ları seçiyor; yeni hipotez "yüksek ana ×
  düşük erime (kopya − ana)"; ücretsiz keşif: kazanan tokenların yükseliş ÖNCESİ (sniper olmayan) alıcılarını geriye dönük bulmak.
- Doğrulandı: `spot_islemler_tum.csv` zirve_x / dip_x dışa aktarım hatası (benim; düzeltildi, `lik` eklendi). `lab._ayna` trader satış
  fiyatını kullanıyor (DOĞRU) ama taze token kümesinin kârı oradan gelmiyor: kopya çıkışları trader_satti n45 −%8,5, zirve n30 +%80,3,
  stop n20 −%42,8, süreli kâr + kar_12x n7. 86/103 pump.fun. Asıl risk stopların gerçekte daha derin dolması.

- 1 Ara 18:30 KARAR (kullanıcı: "Tam boy kalsın"): onay cebi %2 boy, açık işlem sınırı yok olarak sürer; Neon'un pilot önerisi (%0,7, en çok 3 açık) UYGULANMADI. Koruma: 0,15 SOL bütçe (kapanan net + açık zarar).

## 1 Ara 19:00 — "Hiç spot işlem açmadık" + çıkarılan pump-akis trader ölçümü (kod / kural DEĞİŞMEDİ)

- Hata yok: onay cebinin taze token adayları (puan 70+, yaş bilinmiyor) günde 71–93 (18–23 Kas) -> 10–33 (29 Kas–1 Ara); onay koşullarını geçen gölge 29 Kas'tan beri 0. Geçmiş taze adayların ~yarısı 24–27 Kas'ta çıkarılan pump-akis trader'larındandı. Bugün canlı retler: onay_genc_havuz 29, bant_ust 23, onay_fark 9.
- Ölçüm (onay koşulları, kopya kolu): çıkarılan pump-akis taze n25 / 23 token ort +%10,2 AMA medyan −%3,5, ilk 3 token hariç −%3,8, yarılar +19,9 / +1,2 -> kenar yok, GERİ ALINMADI. İzlenen pump-akis taze n11 ilk 3 hariç −%15,8. Diğer kaynaklar taze n61 / 42 token ort +%26,0, medyan +%15,3, ilk 3 hariç +%4,1 ama yarılar −5,9 / +56,9 (kenar ikinci yarıdaki birkaç tokende; zayıf).

## 1 Ara 19:40 — "Trader ve işlem sayısını kârlı şekilde artır" ölçümü: GEÇEN YOL YOK (kod / kural DEĞİŞMEDİ)

Kopya kolu (gerçek teklif), 33 gün, iki yarı + en iyi 3 token hariç. Betikler scratchpad genis*.py / lider_sira.py.
- Onay eşiklerini gevşetmek: eklenen dilimler eksi — puan 65–70 n58 −%5,8 (ilk 3 hariç −%14,3), 60–65 n42 −%7,5; genç havuz (<1 sa)
  koruması kalkarsa eklenen n69 ilk 3 hariç −%0,1, 2. yarı +3,9; al/sat ≥ 3 eklenen ilk 3 hariç −%19,7. Fiyat farkı üst sınırı %3 -> %5:
  eklenen n34 (günde ~1) +%9,7, ilk 3 hariç +%2,7, yarılar +12,4 / +7,0 — zayıf, uygulanmadı. Puan arttıkça kenar düzenli artıyor
  (≥75: ilk 3 hariç +%9,0); sayı ile kenar ters yönde.
- Neon S4 hipotezi (trader'ın geçmiş 'ana' sonucu iyi × kopyada az erime, 14 g ileri test): 24 varyantın HEPSİ eksi (ilk 3 hariç
  −%5,4 … −%17,9). Geçmiş kopya sonucuna göre seçim de eksi. Trader seçimi kenar üretmiyor; kenar sinyal anındaki fiyat onayında.
- Fiyat onayını puanı 70 altı trader'lara uygulamak: n320 −%7,2 (ilk 3 hariç −%11,8). Geçmişi iyi puansızlar: n28 −%14,3.
- 332 puan 70+ trader "kapasite: en zayıf/hareketsiz" ile çıkarılmış; 316'sı pump-akis (onay kümesinde zayıf, 19:00 notu) -> geri alınmadı.
- FOMO liderlik sırası (onay + puan ≥ 70): 1–50 n10, 51–100 n31 ilk 3 hariç +%7,9, 101–150 n38 ilk 3 hariç −%12,7 -> listeyi 150'den
  derine çekmek desteklenmiyor.
- Hüküm: mevcut sinyal / trader evreninde işlem sayısını kârı koruyarak artıran ölçülmüş bir yol yok. Sayı ancak yeni, nitelikli trader
  kaynağıyla artar (Neon: kazanan tokenların yükseliş öncesi alıcılarını geriye dönük bulmak — ölçülmedi, inşa gerekir).

## 1 Ara 19:40 — ERKEN ALICI KEŞFİ canlıda (kullanıcı: "Evet, kur")

- `etre2/zincir/erken.py` (yeni) + pump akışı bağlantısı (`pumpakis._dagit`): pump.fun TradeEvent'lerinden fiyat (lamport / token,
  15 sn kova) ve ≥ 0,3 SOL alımlar 6 sa bellekte. Kazanan alım: token ilk görüldükten ≥ 5 dk sonra alınmış (sniper değil), alımdan ≥ 5 dk
  SONRA fiyat ≥ 3x, cüzdan 2x'ten önce satmamış. ≥ 2 farklı tokende kazanan alım + isabet / alınan token ≥ %25 + saatte ≤ 30 işlem
  -> 'erken-alici' kaynağıyla zincir takipli izlemeye (saatte ≤ 5, günde ≤ 40; kapasite +20 sınırı). `lab_spot.koru_kaynak`'a eklendi
  (14 g budanmaz). RPC harcamaz. Bellek yeniden başlatmada sıfırlanır. Ayar `erken_kesif.*` (ayar.py). Sağlık: pump durumunda `erken`.
- Değerlendirme: lab / puan / onay cebiyle (kanıtsız gerçek giriş yok). Ölçüt: 7–14 gün sonra 'erken-alici' kaynağının kopya kolu ve
  onay koşullu sonucu (iki yarı, en iyi 3 token hariç) diğer kaynaklarla karşılaştırılır. İzleme listesi 1500/1500 dolu: eklenenler
  kapasite budamasıyla en hareketsiz / düşük puanlıların yerini alır.
- Testler: tests/test_1ara_erken.py (11), test_27kas_kaynak_koru varsayılanı güncellendi. 94 dosya, hepsi geçti.

## 1 Ara 19:50 — "3 kez üst üste TRUMP stop normal mi" (ölçüm; kural DEĞİŞMEDİ)

- 3 farklı trader (0x… 15:25, 0x… 18:45, 0x… 19:01), TRUMP ~0,79 -> 1,03 (+%30) yükselişine karşı short; toplam −3,64 $.
- Stop sonrası soğuma (seçili gölge, ana kol, fiyat getirisi; taban n558 +%0,29): aynı coin + yönde 6 sa içinde stop olmuşken yeni giriş n49 / 12 coin ort +%0,90, stop oranı %14 (taban %18); 12 sa n78 −%0,38; ilk 3 coin hariç hepsi eksi ama taban da −%0,05. Soğuma kuralını destekleyen kanıt yok (küçük örnek, karışık).

## 1 Ara 21:50 — Neon spot araştırması S5–S8 (veri/dis_goz/derin_20261201_1755/cevap_005_006.md, cevap_007_008.md) doğrulaması

**Eskimiş / canlı durumla çürüyen iddialar**
- "Onay bütçesi yalnız kapanan K/Z'yi sayıyor": eski. 1 Ara'da açık zarar (`acik_zarar`) bütçeye katıldı.
- "WS slotları kapalı çekirdeğe göre dağıtılıyor, puan ≥70 öncelikli değil": sıralama doğru ama pratikte etkisi yok. 65 puan ≥70 spot trader'ın çoğu `aday`/`oda`'da; `aday` 89 < `zincir_aday_max` 100, hepsi abone (aday WS 323 abone, 9 ret, oda 34). Dışarıda kalabilen yalnız 10 `elendi` puan ≥70.
- "Taze tokende −%40 stop gerçekte −%70..−%99 dolar": veride yok. 6 gerçek stop: fuck −41,4, GROKTIMUS −43,1 (3 dk'da −%99 yapan havuz), KarenBench −48,4, rockstar −41,4, WASTED −40,9, SI −20,9. Hızlı döngüyü onay pozisyonlarına baştan açmak yapılmadı: `fiyatlar(oncelik="ana")` Jupiter'in 10 istek/10 sn kapısını giriş teklifleriyle paylaşıyor; kazanç kanıtsız.

**Doğrulanan, uygulanan**
- `gecikme_sn` yürütmeden önce yazılıyor (masa.py:620; alım 638). Anlamı DEĞİŞTİRİLMEDİ (masa.py:983 eşleştirmede sinyal zamanı için kullanıyor). Gerçek alımda karar→dolum süresi ayrı alanda: `durum_json.oz.dolum_sn`.
- `zirve_kur_x=1,2` `zirve_ana_para_sonra=True` iken etkisiz (D.ana, x ≥ 1,5 gerektirir). Kural değişmedi: `zirve50` (ana_sonra=False) gölgede daha kötü. kurallar.py'ye not düşüldü.

**Doğrulanan, uygulanmayan**
- Onay dalında çifte DexScreener isteği (masa.py ~512): gerçek ama ~0,3–0,5 sn. Gölge (`spot/lab._ac_yaz`) aynı yolu izliyor; yalnız masaya eklenecek negatif önbellek gerçek/gölge `onay_fark`ını ayırır. Dokunulmadı.

**Kullanıcı kararıyla çelişen, uygulanmayan**: 14 gün kural dondurma (dondurma kuralı yok, 12 Kas), onay boyu %2 → %0,7 ("Tam boy kalsın"), Meteora LP (30 Kas red), eşzamanlı açık sınırı 3 (cep.py:332 "açık / günlük sınır yok (kullanıcı)"). En kötü durum: bütçe yalnız YENİ girişi durdurur; açıkken birlikte batan pozisyonlar 0,15 SOL'ü aşabilir (her biri ~0,058 SOL, −%40 stopta ~0,023 SOL).

**Karar bekleyen**: onayı yaşı bilinmeyen (fk=jup) alt kümeye daraltmak. Yaşı bilinen n57, en iyi 3 hariç −%4,6, yarılar +7,4 / −2,9. Son 2 gün onay retleri: genc_havuz 33, onay_fark 13, alim_cilginligi 5; gerçek onay işlemi henüz 0. Daraltma şu an işlem sayısını pek değiştirmez.

**İleri ölçüm adayları (Neon S7, yapılmadı)**: olgun tokende büyük satış sonrası dönüş (yalnız `ana` kolunda ipucu: al5/sat5 <0,5 +%2,6; gerçek teklifli `kopya` −%5,1, zayıf), pump.fun mezuniyeti sonrası 10–30 dk ikinci dalga, spot↔HL anlık baz farkı.

**Neon hükmü (S8)**: 3 SOL ve ücretsiz altyapıyla spotta düzenli gelir bugün gerçekçi değil; spot bir Ar-Ge hattı, ölçeklenebilir motor kaldıraç. Tek pozitif küme taze-token onay; canlıda 30 işlemle gerçek − gölge farkı ölçülmeli.

## 1 Ara 22:05 — KARAR: onay cebi yalnız yaşı bilinmeyen taze tokende (kullanıcı "Evet, daralt")
- Yeni ayar `cep.onay_yalniz_yassiz` (varsayılan True). Havuz yaşı biliniyorsa onay girişi yok; karar nedeni `onay_yasi_bilinen`, sayaç `o_yasli`. Kod: spot/cep.py onay().
- Kanıt: yaşı bilinmeyen + fk=jup n103 / 81 token, +%20,8, en iyi 3 hariç +%13,0, yarılar +14,7 / +26,8. Yaşı bilinen n57, en iyi 3 hariç −%4,6, yarılar +7,4 / −2,9.
- Varsayım: süzgeç `yas is None`. Masa fk'yı bilmiyor; yaşı bilinmeyen sinyal pratikte DexScreener verisi olmayan (fk=jup) token. İlk gerçek işlemlerde `oz` ile kontrol edilecek.
- Etki: son 2 günde onay retlerinin 33/51'i zaten genç havuz; gerçek onay işlemi 0. Sayı pek değişmez. Gölge kolları değişmedi.
- Testler: test_1ara_onay_cep +2 (yaşlı -> red, yaşsız -> giriş); 94 dosya, 2083 test geçti.

## 2 Ara 09:45 — Sistem kontrolü (aksam_kontrol + tam_kontrol) ve kaldıraç ikiz ölçüm hatası

**Para / sağlık**
- Spot zincir ↔ defter farkı 0. Kaldıraç HL 248,39 $ ↔ defter 248,42 $; 4 pozisyon ↔ 4, açık emir 0.
- Motor 11,2 sa ayakta, kasa boşluğu yok, Telegram çalışıyor, ERROR 0.
- WARNING'ler bilinen türden: FOMO yeniden bağlanma 139×, pump bacağı gecikmesi, olay döngüsü kilidi 19×.

**Gerçek sonuç**
- Kaldıraç: gerçek dönem net +0,95 $; son 32 saatte 21 kapanış, +0,84 $.
- Spot: −0,3175 SOL. 1–2 Ara'da hiç spot işlemi açılmadı. Spot devre kesici DURDUR diyor (7 g −%7,3; 30 g −%11). Tavsiye niteliğinde, motora bağlı değil.

**Onay daraltması (1 Ara 22:05) ilk gece**
- `onay_yasi_bilinen` ile 59 ret. Gölge ikizi olan 58'inden eski kuralın (yaş ≥1 sa, fark %0,1–3, al/sat <3) açacağı yalnız 1: LAURA, şu an x2,27, açık.
- Gölgede +%157 yapan Warren eski kuralla da açılmazdı. Daraltmanın maliyeti 1 işlem; karar sürüyor.

**HATA (düzeltildi): kopyalanan kaldıraç işlemlerinin gölge ikizi 2x açılıyordu**
- Neden: `kal_masa.olay` olay sözlüğünü yerinde değiştiriyor (masa.py:236 `e.update(kaldirac=secim_kaldirac)`). Lab aynı sözlüğü sonra alıyor ve gölgeyi trader kaldıracı yerine 2x açıyordu.
- Etkisi: 28 Kas'tan beri seçili gerçek işlemlerin 49/53'ünün ikizi yanlış kaldıraçta. İkiz 'ana' kolunun stopu fiyatta %15'e çıkıyordu; gerçek masa doğru kuralla (`kaldirac_aktif`, f = 2 / trader kaldıracı) 3x'te %10, 5x'te %6'da stop oluyor.
- TRUMP stopları raporlarda "ikiz +%19 / +%38" diye göründü. Gerçek doğru çalıştı; ikiz ölçümü bozuktu. Bu işlemlerin lab_sonuc 'ana' satırları ve aynı sinyallerin kal_cep göstergesi de bu yüzden kirli.
- Düzeltme: motor.py masaya `dict(e)` kopyası veriyor. Test test_2ara_kal_ikiz_kaldirac.py; test_v3_usdc_risk kaynak denetimi güncellendi. 95 dosya, 2085 test geçti.

**Kazara eşli deney: aynı 42 gerçek işlem (17 coin)**
- Gerçek (dar stop) fiyat getirisi −%1,07, 2x ikiz (fiyatta %15 stop) +%0,63, fark −1,70.
- Yarılar +0,05 / −3,45. İki uçtan 3'er hariç −0,51. Fark TRUMP pompasında (3 işlem) toplanıyor.

**Temiz gölgede aynı karşılaştırma (28 Kas+, seçili, lab kaldıracı >2x)**
- n84 / 25 coin: 'ana' (dar) −%0,67, 'canli' (fiyatta %15) −%1,47, fark +0,80.
- Yarılar +0,91 / +0,69; en etkili 3 coin (TRUMP, BERA, WLFI) hariç +0,43.
- Sonuç: aktif çıkış (dar stop) doğru; kural değişmedi.

**Yürütme**
- PUMP #350192: maker emri 03:03 belirsiz, hesapla eşleştirildi, dolmamış. HL'de PUMP pozisyonu ve açık emir yok; para kaybı yok.
- Aynı anda gelen TRUMP 13 sn bekledi: maker beklemesinde seçim kilidi (açık iş).

## 2 Ara 10:30 — Kaldıraç 5x sorusu (uygulanmadı) + KARAR: spot DÜŞÜK LİKİDİTE cebi (kullanıcı "Küçük boyla aç")

**Kaldıraç 5x (kullanıcı sordu; önerilmedi, değişiklik yok)**
- Gerçek 225 işlem, trader kaldıracı en çok 5x'e ölçeklenince ortalama ×1,98 boy.
- Net +0,95 $ → ~+4,0 $; en büyük düşüş −17,2 → −31,5 $; en kötü gün −7,9 → −19,8 $; en iyi 3 hariç −12,6 → −29,9 $; yarılar 5x'te −4,3 / +8,3.
- Kanıt yok (risk pilot ×0,5). 5x kârı değil dalgalanmayı büyütür.

**Spot neden açmıyor (hata yok)**
- Puan ≥70 + yaşı bilinmeyen sinyal günde 9–40; onay farkına uyan nadir.
- Onay kuralına uyup `kucuk_alim` ile reddedilen 11 sinyal 25–30 Kas'tan, yani onay cebinden önce.
- Erken alıcı: 2 trader, 14 sinyal, 0 işlem.

**DÜŞÜK LİKİDİTE cebi (spot/cep.py `likidite`, masa.py, ayar `cep.likidite_*`)**
- Kural: çekirdeğin `dusuk_likidite` ile elediği sinyal, trader puanı ≥60 ise kasanın %1'i ile girer. Kanıt çarpanı yok.
- Bütçe: zarar bütçesi 0,10 SOL (kapanan net + açık zarar); dolunca durur, olay yazar.
- Onay almayan (ret nedeni verse bile) dusuk_likidite sinyali bu cebe düşer. Kalabalık süzgeçleri (uzlaşı, 24 sa) uygulanmaz; ölçümde de yoktu.
- Bant, fiyat etkisi, satılabilirlik, trader_satti, ilk alım, patlama freni sürer. Risk karnesine girmez (onay gibi).
- Kanıt (gölge, gerçek Jupiter teklifi kopyab/kopya, karar = dusuk_likidite, 2 Kas–2 Ara):
  - puan ≥60: n151 / 96 token, ort +%7,1, en iyi 3 hariç +%3,5, yarılar +2,4 / +11,7, token ort +%1,4.
  - puan ≥70: n99, yarılar −4,4 / +21,4 (tutarsız). Tüm puanlar: n479, −%2,3.
  - Zayıf işaret; küçük boy bu yüzden.
- İzlenecek: ilk 20–30 gerçek işlemde gerçek − gölge farkı. Düşük likiditede satış kayması gölgeden kötü olabilir.
- Testler: test_2ara_likidite_cep (8); 96 dosya, 2093 test geçti.

## 2 Ara 11:00 — GitHub'ın en çok yıldızlı 10 kripto botu incelendi (rapor: belgeler/github_botlar_2ara.md)
- İncelenenler: freqtrade, hummingbot, jesse, OctoBot, Superalgos, Crypto-Signal, chrisleekr/binance, hftbacktest, mortdeus Solana, tribeca. Ek: Chainstack pump.fun, warp-id.
- Uyarı: mortdeus (4,5 bin yıldız) büyük olasılıkla dolandırıcılık. Yıldızlar 2013'teki ilgisiz projeden; asıl takas fonksiyonu boş ("Telegram'dan yazın"); şüpheli npm bağımlılıkları.
- Bizde olmayan, öncelikli fikirler:
  1. pump.fun alımında processed + Program data çözümü (getTransaction yok).
  2. pump.fun eğrisinde max_sol_cost tavanlı doğrudan alım.
  3. HL emirlerinde cloid + "bulunamadı ≠ başarı" + ret kodu eşleme + düzenli mutabakatta takip dışı emir iptali.
  4. Gecikme–kenar eğrisi (4 zaman damgası).
  5. Piyasa hareketi çıkarılmış blok bootstrap + Benjamini-Hochberg; Monte Carlo ile bütçe.
  6. Trader kilidi / masa başına stop sayacı (önce gölgede ölçülecek).
- Kod değişikliği yok.

## 2 Ara 11:00 — GitHub incelemesinden uygulananlar (kullanıcı "Hepsini deneyelim") + 20 bot daha + Telegram SOL etkisi

**Ölçüm: fiyat kaçışı – gecikme** (spot lab, 21 g, `kayma_pct` = bizim okunan fiyat / trader fiyatı, alt sınır 0)
- pump.fun, puan ≥70: <1 sn n1105 ort +%3,7, %18'i >%3; 1–2 sn +%5,6 / %21; 2–4 sn +%6,2 / %24; 4–8 sn +%7,4 / %22.
- Kaçışın bir kısmı ilk slotta; saniyelerle büyümeye devam ediyor. Hızlanmanın faydası orta, asıl koruma fiyat tavanı.

**HL emir disiplini (hl/borsa.py, kaldirac/masa.py)**
- Her emre cloid (`0xe7e20000` öneki + 12 rastgele bayt; SDK sırasıyla son alan "c"), sonuçta `cloid` döner.
- Borsa cloid'i reddederse (hata metninde "cloid") emir bir kez kimliksiz gönderilir ve cloid oturumda kapanır.
- 5 dk'da bir `frontendOpenOrders` taraması: YALNIZ önekli, 60 sn'den eski, uçuşta olmayan coin emirleri iptal edilir. Kullanıcının elle verdiği emre dokunulmaz.
- Zaten olanlar (hummingbot önerileri): "doldu / iptal" yanıtını başarı saymama, post-only reddinde IOC, belirsiz emri hesapla eşleştirme.
- İzlenecek: ilk gerçek emirlerde "HL cloid reddetti" uyarısı.

**pump.fun hızlı yol (zincir/izleyici.py `pump_hizli`, motor.izleme_esitle)**
- Cüzdan bildiriminin kendi `Program data` loglarından alım çözülüyor: bağlanma eğrisi TradeEvent ya da PumpSwap BuyEvent (havuz → mint, `pump_akis._havuz_bilgi` önbelleği). `getTransaction` beklenmiyor.
- Satış, kesik log, çok token ya da başka kullanıcı varsa eski yol.
- Bildirim seviyesi `rpc.izleyici_commitment` = processed (önceden confirmed); `rpc.izleyici_pump_hizli` ile kapatılabilir.
- Sinyal ekstra'sında `hizli: 1`.
- Gerçek veri doğrulaması: son 1 günün 13 zincir-ws alımında 13/13 mint ve miktar eski ayrıştırıcıyla aynı (hepsi PumpSwap).
- Canlı: ilk dakikalarda aday izleyicide 7 alımın 2'si hızlı yoldan.

**Gecikme damgaları:** trader zamanı (`sinyal.ts`), görme (`alinan_ts`), karar (`acilis_ts` / `gecikme_sn`), dolum (`oz.dolum_sn`, 1 Ara) zaten var.

**İstatistik aracı `araclar/olcum_istatistik.py`** (blok bootstrap + Benjamini-Hochberg, trader kilidi, Monte Carlo)
- Trader anlamlılığı:
  - Kaldıraç 21 g, 'ana', 15 trader: ham p<0,05 → 0 (şansla ~0,8); BH → 0.
  - Spot 14 g, 'kopyab', 92 trader: ham 2 (şansla ~4,6); BH → 0.
  - Trader düzeyinde şanstan ayrılan kenar YOK.
- Trader kilidi (son 3 gölge toplamı <0):
  - Kaldıraç: kilitlenecekler n129 +%0,00 (yarılar +0,13 / −0,12) vs diğerleri n458 +%0,43 (+0,01 / +0,85). Yarılar tutarsız → uygulanmadı.
  - Spot: −%8,11 vs −%7,97, etkisiz.
- Monte Carlo kaldıraç (fiyat getirisi, 1 işlem boyu birim): 30 işlemde %95 en kötü düşüş −0,56; 60 işlemde −0,79.

**Telegram:** spot kartında SOL satırının sağına "işlem X $ · SOL etkisi Y $ (71→73)" (gri) eklendi (gorsel/sayfa.py). Canlı veriyle çizildi: işlem −23,86 $, SOL etkisi +4,45 $.

**20 bot daha:** `belgeler/github_botlar_2ara_ek20.md`.
- 2 dolandırıcılık daha: scottyanderson489 (Hyperliquid, zararlı yazılım tuzağı), coffellas-cto (Solana).
- 1 wash trading botu (Adamant).
- En öğretici: passivbot (coin seçimi geçmiş kâra değil işlem yapılabilirliğe göre, HSL düşüş kesicisi) ve hypergrok (stop maliyetine göre boy).

**Yapılmayan:** pump.fun eğrisinde doğrudan alım (`max_sol_cost` tavanı). Gerçek parayla yeni işlem kurma yolu; önce yalnız simulateTransaction ile doğrulanmalı.

**Testler:** test_2ara_cloid (7), test_2ara_pump_hizli (7); 98 dosya, 2107 test geçti.

- 2 Ara 11:15 güvenlik incelemesi: pump_hizli sahte "Program data" satırına (başka programın yazdığı olay) açıktı -> çağrı yığını izleniyor, satır yalnız çalışan program pump.fun / PumpSwap iken kabul. Gerçek veride yeniden 11/11 eşit; testler +3.

## 2 Ara 11:30 — Spot için Neon 'bambaşka yol' araştırması başlatıldı + piyasa akışı kaydı
- Kullanıcı: "Spotu çözemiyoruz, çok işlem oldu ve zarardayız; az işlemle sayıyı büyütemeyiz; bambaşka yollar dahil her şeyi düşünelim."
- Neon: veri/dis_goz/sorular_20261202_spot_yeni_yol.md (8 görev), paket derin_20261202_1108 (spot verisi + GitHub raporları), 4 tur arka planda.
- PİYASA AKIŞI KAYDI (zincir/kayitci.py, ayar pump_akis.kayit): pump akışının gördüğü her pump.fun eğrisi / PumpSwap olayı
  veri/akis_kayit/YYYYMMDD.csv.gz dosyasına (ts, alinan, tur, mint, pool, user, alim, lamport, token, imza).
  - Hacim: ~1.600 olay/dk (erken keşif sayacı); yazma 30 sn'de bir iş parçacığında.
  - Neden: kopya dışı stratejiler (mikro yapı, mezuniyet, büyük satış sonrası) ancak tüm piyasa kaydıyla geriye dönük sınanabilir.
  - Test test_2ara_akis_kayit (4); 99 dosya, 2114 test geçti.

## 2 Ara 11:55 — Neon spot "bambaşka yol" cevapları (derin_20261202_1108, 4 tur) ve doğrulama
- **Hüküm (bizim ölçümlerle uyumlu):** spotta kopya modelinin kenarı yok.
  - 36.697 gerçek teklifli gölge, ort −%7,2, iki yarı −7,2 / −7,1, en iyi 3 hariç −%7,5.
  - Trader BH 0/92.
  - Az işlemin nedeni süzgeç değil: gevşetilebilecek bütün ret kovaları eksi.
- **Kopya dışı adaylar** (ölçülmedi, akış kaydı gerekiyor):
  - Yol 1: mezuniyet (pump.fun → PumpSwap) sonrası ikinci dalga / satış emilimi, 15–120 dk ufuk, günde 5–20.
  - Yol 3: olgun havuzda (lik ≥100k, yaş ≥7 g) tekil büyük panik satıştan sonra emilim / ortalamaya dönüş, günde 5–15.
  - Yol 2: mevcut onay cebi; 30 gerçek işlemle doğrulama.
- **Maliyet:** en küçük anlamlı gerçek boy ~0,03 SOL. 0,005–0,01 SOL'de sabit ücret + DEX sürtünmesi %6–14, başa baş imkânsız.
- **Akış kaydı v2** (Neon S2, alanlar canlı işlemlerde doğrulandı): imza çıkarıldı; eklenenler:
  - eğri işlem sonrası rezervleri vsol / vtok / rsol (TradeEvent 97+);
  - PumpSwap havuz rezervleri hb / hq (f[5] / f[6]);
  - amm satırında önbellekte varsa mint.
  - Mezuniyet, rsol ~85 SOL'e ulaşıp eğri dolunca rezervden çıkarılabilir; CompleteEvent çözülmedi.
  - Hacim: ilk 24 dk'da 249 bin olay (~10 bin/dk, %82 PumpSwap). v1 günde ~1,7 GB; v2 imzasız, daha az. Dosya YYYYMMDD_v2.csv.gz.
- **Neon'un sermaye önerisi** (spotun ~2,0–2,3 SOL'ünü Hyperliquid'e taşı): kullanıcı kararı. Bizim notumuz: kaldıraçta da kanıt yok
  (BH 0/15, risk KANIT_YOK, gerçek +0,95 $ / 225 işlem); 28 Kas+ temiz 'ana' gölgesi −%0,67 (n84).
- **Yapılmadı (aday):**
  - satılamayan kırıntı için Burn + CloseAccount ile kira kurtarma;
  - öncelik ücreti tabanının boyla ölçeklenmesi;
  - kapalı ceplerin hâlâ çalışan ölçüm yükünün temizliği.

- 2 Ara 12:00 KARAR (kullanıcı "Şimdilik taşıma"): spot SOL Hyperliquid'e taşınmıyor. Spot olduğu gibi (onay + likidite cepleri); kopya dışı yollar akış kaydı (v2) birikince sınanacak.

## 2 Ara 12:30 — "Kazanan gölgeler neye göre kâr ediyor?" (kullanıcı; araclar/olcum_kazanan_ortak.py)
- 36.697 gerçek teklifli gölge: %33 kazanan (ort +%37,2, medyan +%30,6), %67 kaybeden (ort −%28,5). Toplam ort −%7,2.
- **Profil:** kazanan ile kaybedenin giriş anındaki 18 özelliğin medyanları neredeyse aynı (tutar 85 / 79 $, gecikme 2,0 / 2,1 sn,
  fark 0 / 0, likidite 14k / 12k, puan 43 / 42, yaş 0,6 / 0,7 sa, al5 138 / 129, mcap 34k / 30k).
  Girişte kazananı ayıran gözlenebilir özellik yok.
- **Önceden seçme testi** (öğrenme 29.10–21.11 n22018, test 21.11–02.12 n14679):
  - Toplamsal model: testte en iyi %2 → +%6,7, ama en iyi 3 token hariç −%4,0; en iyi %5 → +%1,8 / hariç −%6,2.
  - İki özellikli en iyi 20 hücre (12.236 hücreden): öğrenmede +%25..+%38 → testte birleşik −%5,1, hariç −%17,2.
- **Kâr yoğunlaşması:** en iyi %5 işlem kazancın %44'ü, en iyi %10 işlem %66'sı. Yapı piyango gibi: kazanç seyrek büyük
  tokenlerde ve girişte önceden seçilemiyor.

## 2 Ara 12:40 — KARAR: spot yeni girişe kapatıldı, odak kaldıraç (kullanıcı)
- Kullanıcı: "spotu bırakıp tamamen kaldıraca odaklanalım, orayı sağlam, iyi hale getirelim, gerekirse mum grafik okuma dahil edelim".
- genel.durdur_spot = True. Açık MORPHO kurala göre kapanır; spot lab gölgeleri ve piyasa akışı kaydı sürer. SOL taşınmadı.
- Kaldıraçta mum özellikleri ölçümü başladı: araclar/olcum_kal_mum.py (HL candleSnapshot, veri/kal_mum önbelleği).

## 2 Ara 12:50 — Kaldıraç mum özellikleri ölçümü (araclar/olcum_kal_mum.py, 35 g, ilk %60 öğrenme / son %40 test)
- **Tüm trader gölgeleri, ayna_saf** (stopsuz sinyal kalitesi), n31.269 / 142 coin:
  - taban öğrenme −%0,49, test −%0,34;
  - hiçbir mum diliminde test artı değil;
  - tutarlı tek işaret: yüksek ATR (oynak coin) kötü — test üst üçte bir −%0,75 vs alt −%0,15 (öğrenmede de −%0,61 vs −%0,30);
  - son 15 dk–4 sa güçlü hareketten sonra giriş (her iki yön) ortadakinden kötü.
- **Seçili trader, ana kol** (canlı kural), n593 / 67 coin; taban öğrenme +%0,24, test +%0,44 (3 coin hariç −%0,51):
  - işlem yönünde momentum hizası (r1s / r4s / rsi15 / ema1s üst üçte bir) öğrenmede +%1,1..+%1,9, testte +%1,8..+%2,9;
  - ama 3 coin hariç −%0,2..−%0,9;
  - test dilimleri n51–61 (~20 coin). İşaret aynı yönde ama birkaç coine bağlı → canlıya kural olarak alınmadı.
- Sonraki adım: Neon kaldıraç araştırması (derin_20261202_1222) ile birleştirip seçili sinyallere mum özelliklerinin canlı
  kaydı (ileriye dönük ölçüm).

## 2 Ara 13:30 — Neon kaldıraç "derin bot" araştırması (derin_20261202_1222) + uygulananlar + spot yeniden açık
**Neon hükmü:** kopya masasında kanıtlı alfa yok. En umut verici 3 kaynak:
- K1: 4 sa–günlük mum trend / kırılım + kopya hizası; 180 g walk-forward gerekli.
- K2: aşırı fonlama + OI / mark–oracle ayrışmasında teyitli dönüş.
- K3: ön filtreli seçimli kopya.

Pilot boy 11–12 $ notional, strateji başına en çok 3 açık ve −8 $ bütçe. Boy risk-bazlı (R = 1–1,5 $); BTC-beta net yön tavanı.

**Uygulanan:**
1. **HL piyasa anlık görüntüsü** (Neon: OI ve oracle geçmişi API'de yok, motor 5 dk'da çekip üzerine yazıyordu).
   - `hl_meta_yenile` her 5 dk tüm perp'leri `veri/hl_piyasa/YYYYMMDD.csv.gz`'ye yazar: mark, oracle, mid, funding, premium, OI, hacim, impact al/sat.
   - Ayar `genel.hl_piyasa_kayit`; kod `zincir/kayitci.hl_piyasa_yaz`.
2. **Aşırı fonlama filtresi** `kaldirac.secim_maks_funding` 0,0005 → 0,0001 / sa (kalabalık yönünde kopya girilmez). Doğrulama (kal_golge_canli, yön işaretli):
   - Kalabalıkla (fonlamayı öder):
     - ana n352 / 35 coin, ort −%0,63, yarılar −1,13 / −0,14, 3 coin hariç −%0,84;
     - ayna_saf −%2,73.
   - Normal: ana −%0,09.
   - Kalabalığa karşı: ana +%0,07, 3 coin hariç −%0,23 (filtre dışı).
3. **Spot yeniden açık** (kullanıcı: "kârlı cepleri geri açalım, piyasa iyileşebilir; iyi piyasa mantığıyla o cepler de açık olsun"):
   - `genel.durdur_spot` False; onay + likidite cepleri açık.
   - YENİ `cep.cekirdek_iyi_piyasa` / `cep.kosucu_iyi_piyasa` (True): elle kapalı çekirdek / koşucu cebi, dönem göstergesi açıkken
     (son 7 g gölge ort > 0 VE en iyi 3 hariç > 0) tam boyla işlem yapar; gösterge kapanınca durur.
   - Seçim cebi kapalı kalır (göstergesi yok, ölçüm eksi).
   - Kod: `spot/cep.cekirdek_acik` / `kosucu_acik`, masa iki kontrol. Test test_28kas_cep +1.
4. Testler: 99 dosya, 2116 test geçti.

**Yapılmadı (sıradaki):**
- maker beklemesinde global `_secim_kilit` (eşzamanlı girişleri 8–13 sn geciktiriyor);
- büyük hesap ×0,5 × `boy_sisme` = sessiz ret;
- acil olmayan çıkışlar taker;
- 180 g mum / fonlama walk-forward (K1, K2);
- risk-bazlı boy ve beta tavanı.

## 2 Ara 13:50 — Kaldıraç maker kilidi düzeltildi (kullanıcı "Maker kilidini düzelt"; Neon kal S1/S5/S7)
- Sorun: seçim girişleri `_secim_kilit` içinde sıralıydı ve kilit maker beklemesi (8 sn ALO + IOC) bitene dek tutuluyordu.
  Eşzamanlı başka coin girişi 8–13 sn gecikiyordu (2 Ara 03:03 PUMP maker beklerken TRUMP 13 sn).
- Düzeltme (`kaldirac/masa._kilitli`): kilit denetim + 'aciliyor' satırının yazılmasına (yer ayırma) kadar tutulur; satır yazılınca
  bırakılır, borsa emri kilitsiz sürer.
  - Güvenlik: bütün sınır sorguları (secim_maks_poz, net yön, aynı coin, trader başı) ve kasa nakdi (`kasa.py:181`) 'aciliyor' /
    'belirsiz' satırlarını sayar, yani yer ayrıldıktan sonra çift giriş ya da teminat aşımı olmaz.
  - Atlanan ya da hata veren girişte kilit `finally` ile bırakılır. Bant cebi kontrolü ve girişi aynı kilitli akışta.
- Test test_2ara_kal_kilit (5); 100 dosya, 2121 test geçti.

## 2 Ara 14:00 — Spot trader takibi değerlendirmesi (kullanıcı; araclar/olcum_spot_trader.py, 36.697 gerçek teklifli gölge)
- **Kârdaki trader:** n ≥ 10 olan 741 trader'ın 217'sinin ortalaması artı. Sonuçlar trader'lar arasında rastgele karıştırılınca beklenen
  228,8 (%95 üst 242), yani artı trader sayısı şansla aynı. En iyi 3 token hariç de artı: 16.
- **Kalıcılık** (dönem 1 < 18 Kas 16:18 ≤ dönem 2; iki dönemde de n ≥ 10 olan yalnız 38 trader):
  - Dönem 1'in en iyi üçte biri dönem 2'de +%2,1, ama 3 token hariç −%11,4.
  - Dönem 1'de artı olanlar dönem 2'de +%2,6, 3 token hariç −%10,2.
  - Korelasyon +0,24.
- **Kümeler, hepsi eksi:**
  - Kaynak: en iyisi fomo-lider-7d −%0,3 (yarılar −4,4 / +3,8, 3 tok hariç −%6,3) ve kolscan −%0,7; pump-akis −%8,3, fomo-akis −%6,6.
  - Puan bandı: en iyisi 70–79 −%2,6; 80–89 −%7,2.
  - Sinyal kaynağı: zincir-ws −%4,9, zincir-pump −%8,5.
- **Hüküm:** spotta trader takibinde kalıcı kârlı trader ya da küme bulunamadı. Kâr görünen trader'ların artısı birkaç tokenden.

## 2 Ara 14:20 — "Spotta bir dönem çok güzel kâr ettik" (kullanıcı) — kârlı dönemler ve öngörülebilirlik
- **Gerçek para (15 Kas+) günlük:** kümülatif en iyi nokta 22 Kas +0,061 SOL (21–22 Kas iki günde +0,168 SOL; dreams +%59, CLAUDIA,
  BUTTCOIN, DCTY zirve çıkışları). 23–24 Kas'ta geri verildi, sonra sürekli eksi.
- **Sim / arşiv dönemi** (20 Eki–14 Kas): kârlı günler tek tük (31 Eki–1 Kas, 6 Kas, 10–11 Kas +%49); kümülatif hep eksi.
- **Piyasa ısısı** (araclar/olcum_spot_isi.py; her gölgede açılış anına kadar KAPANMIŞ gölgelerin son H saat ortalaması):
  - kopya, 35 g, n36.716, 24 sa ısı: 35 günün hiçbir anında 24 saatlik ısı 0'ın üstüne çıkmadı (%90'lık dilim −%4,6).
  - 6 sa ısı ≥ +%5: n331 / 5 gün → sonraki gölgeler −%4,3, 3 tok hariç −%7,9.
  - Isı yüksekken açmak kâr getirmiyor.
- **Hüküm:** kârlı günler, ortalaması eksi ve oynaklığı çok yüksek bir dağılımda şans kümelenmesi (gerçek işlem sapması yüksek). Önceden
  seçilebilir bir "sıcak dönem" bu 35 günde yok.


## 2 Ara 18:20 — Kaldıraç maker giriş ölçümü + karşı-olgusal kayıt
- **Soru (kullanıcı: "Evet, ölç"):** maker giriş (30 Kas'tan beri) ücretten kazandığını kaymada geri veriyor mu?
- **Toplam giriş maliyeti (kayma trader fiyatına göre + ücret, notional %):**
  - önce (IOC, n186): ort +0,064 (GA90 +0,047…+0,081);
  - sonra hepsi (n24): ort +0,125 (GA90 +0,062…+0,198), kırpık +0,096;
  - tam maker dolan (n12): +0,048; hiç dolmayan (n11): +0,175 (SOPH post-only reddi +0,73 dahil; bekleyip dolmayan 7'nin kayması ort +0,085).
- **Yorum:** dolan maker ucuz, dolmayan pahalı (fiyat bizden kaçınca dolmuyor: ters seçilim). Fark işlem başı ~%0,06 notional
  (~16 $ notional'de ~0,01 $), güven aralıkları örtüşüyor; n24 karar için az. Stopların −48 $'ının yanında önemsiz.
- **Değişiklik (ölçüm, kural değil):** `hl/borsa.maker_giris` emir anında karşı tarafın en iyi fiyatını (`ioc_px0` = o an IOC'nin
  ödeyeceği) ve süreyi (`maker_sn`) döner; masa `durum_json`'a `giris_ioc_px0`, `giris_maker_sn` yazar. `aksam_kontrol` "maker kazancı
  (emir anı IOC'ye göre, fiyat + ücret)" satırını basar: piyasa gürültüsünden arınmış asıl ölçüt. ~30 girişte `maker_bekle_sn`
  (8 sn) kısaltılması ya da maker'ın kapatılması buna göre karar verilir. Test: test_30kas_maker +3 (2124 geçti).

## 2 Ara 22:50 — "Hiç spot işlem açılmıyor" (kullanıcı) incelemesi: hata yok, kural eşleşmiyor (kod / kural DEĞİŞMEDİ)
- Son gerçek spot girişi 30 Kas 16:51 (MORPHO). 1–2 Ara: günde ~4.500–4.700 alım sinyali, 0 giriş.
- Durdurma yok: `genel.durdur_spot` False (yalnız 2 Ara 12:15–12:53 arası 42 `durduruldu`). Motor, sinyal akışı, teklif yolu çalışıyor.
- Açık cepler onay + likidite; çekirdek / koşucu göstergeleri kapalı (çekirdek 7 g ort +%1,1 ama en iyi 3 hariç −%1,2; koşucu −%5,6).
- 1 Ara 22:05'ten beri puan ≥70, pump kaynağı olmayan, fiyatı bilinen sinyaller: 758 ilk alım değil, 112 `onay_yasi_bilinen`,
  42 küçük, 39 toz; onay ön süzgecini geçen yaşsız 18 sinyalin 14'ü `bant_ust` (+%6..+%230), 4'ü `teklif_yok` (rota yok). Fark denetimine ulaşan 0.
- 1 Ara 22:05 daraltması neden DEĞİL: `onay_yasi_bilinen` 120 sinyalin gölgesine bakıldı — 53 havuz <1 sa, 57 fark %0,1–3 dışı
  (54'ü fiyat yerinde), 1 alım çılgınlığı, 8 gölgesiz; eski kurala uyan 1 (LAURA), o da bizim teklifte bant üstü.
- Akış küçüldü ve kural hiçbir şeyle eşleşmiyor (gölge, puan ≥70, pump değil; aday / yaşsız / canlı onay kuralına uyan + kopya açık):
  22 Kas 468 / 91 / 9 · 23 Kas 409 / 81 / 12 · 24–28 Kas günde 1–3 · 29 Kas 115 / 10 / 0 · 30 Kas 179 / 33 / 0 · 1 Ara 107 / 17 / 0 · 2 Ara 130 / 19 / 0.
  Onay kanıtındaki işlemler 22–23 Kas'ın yoğun günlerinde kümeli; yaşsız tokenlerde teklif artık hep bandın üstünde (2 Ara 15 / 15).
- Likidite cebi: 46 saatte 10 `dusuk_likidite` sinyali, puan ≥60 olan 1 (`l_uygun` 1), giriş 0.
- ADAY (uygulanmadı, kullanıcıya soruldu): onay cebinde yaşsız tokende bant üstü giriş. Gölge `kopyab` (bant üstünde gerçek tekliften
  giren ikiz, 25 Kas+), puan ≥70 + yaşsız: n116 / 92 token, ort +%12,3, medyan −%9,0, kazanma %47, en iyi 3 token hariç +%4,5,
  yarılar +3,7 / +20,8. Zayıf yanları: dilim sonradan seçildi (5 dilime bakıldı); teklif farkı ≤%30 alt kümesinde en iyi 3 hariç −%5,4
  (kazanç en çok kaçanlardan, piyango profili); yaşlı tokende aynı kol −%3,7; gerçek kayma gölgeden kötü olabilir; 25–27 Kas genç
  havuz pilotu benzer fikirdi ve kapatıldı.

## 2 Ara 23:10 — KURAL: spot KAÇAN cebi canlıda (kullanıcı: "Evet, %1 ile aç")
- Kural: onay cebi adayı (puan ≥ `onay_min_puan` 70, pump kaynağı değil, alım çılgınlığı yok), havuz yaşı BİLİNMİYOR ve bizim teklifimiz
  bandın üstünde (`bant_ust_pct` %3) -> `bant_ust` reddi yerine kasanın %1'i ile girilir. Etiket `cep: kacan`, karar nedeni `cep_kacan`.
- Sınırlar: sinyal en çok 20 sn eski (`kacan_maks_sn`, gölge kopya_maks_sn ile aynı); fark en çok %300 (`kacan_maks_fark_pct`);
  zarar bütçesi 0,10 SOL (`kacan_butce`, kapanan net + açık zarar), dolunca durur ve olay yazar. Kanıt çarpanı yok, risk karnesine girmez.
- Fiyat etkisi, satılabilirlik (gidiş-dönüş), güvenlik, yoğun arz, ilk alım, patlama freni sürer. Çıkış çekirdek satış kuralları.
- Kod: `spot/cep.kacan`; `spot/masa._fiyatla_ac` (bant üstünde onay adayı -> teklif %1 boyla yenilenir, ayrılan tutar küçültülür);
  `_ac` gerçek alımda alt sınır = denetlenen teklifin %3 altı (trader fiyatı tavanı kaçan cebinde uygulanmaz); `risk.py` karne dışı;
  `/api/saglik` -> `cep.kacan` (bütçe sayaçları), sayaç `k_uygun`. Ayarlar `cep.kacan_*` (ayar.py varsayılanları; kapatmak için
  `cep.kacan_aktif` False).
- Kanıt (zayıf; bir önceki bölüm): gölge `kopyab`, puan ≥70 + yaşsız, 25 Kas–2 Ara: n116 / 92 token, ort +%12,3, medyan −%9,0, kazanma %47,
  en iyi 3 token hariç +%4,5, yarılar +3,7 / +20,8. Dilim sonradan seçildi; fark ≤%30 alt kümesinde en iyi 3 hariç −%5,4.
- Beklenti: günde ~10–15 aday (1–2 Ara: 14 bant_ust / 21 saat); fiyat etkisi ve satılabilirlik bir kısmını eler. Gölge fiyat etkisini
  denetlemiyordu, canlı denetliyor -> canlı küme gölgeden dar.
- İzlenecek: ilk 20–30 işlemde gerçek − `kopyab` farkı (kayma, dolum süresi `oz.dolum_sn`), `kacan_fark` dilimlerine göre sonuç.
- Testler: test_2ara_kacan_cep (13); 101 dosya, 2137 test geçti.

## 2 Ara 23:40 — "Kaldıraç için de geliştirme / optimizasyon var mı" (kullanıcı): uygulanacak kural çıkmadı (kod / kural DEĞİŞMEDİ)
- Gerçek 231 kapanış (15 Kas–2 Ara): net +1,50 $, ücret 3,17 $ (notional'in %0,089'u), brüt +4,67 $. Kanıt kapısı pilot ×0,5, GA sıfırı kapsıyor.
- Zarar tek yerde: stop 24 işlem −42,75 $ + süreli stop 6 işlem −9,44 $ = −52,2 $; geri kalan 201 işlem +53,7 $ (trader kapattı n135 +29,7 $).
  Stop genişliği 30 Kas'ta eşli gölgeyle ölçüldü (fark yok), stop sonrası soğuma 1 Ara'da (kanıt yok); yeniden ölçülmedi.
- Çıkış kolları (seçili gölge, 14 g, n~530): ana +%0,36, sure_yok +%0,40, canli* −%0,07..−%0,94, ayna_saf −%0,81 -> canlı çıkış (ana) en iyiler arasında.
- Ret nedenleri (seçili gölge, ana kol): acik_var n170 +%0,35, kucuk_islem n85 +%0,67, net_siniri n34 +%0,23 — hepsinde en iyi 3 coin hariç ≤ 0;
  asiri_inanc n35 −%0,31 ve asiri_fonlama n34 −%1,20 doğru eliyor. Gevşetilecek süzgeç yok.
- Gerçek paradaki dilim örüntüleri gölgede tutmuyor: inanç <0,02 gerçekte −7,9 $ (n61) ama gölgede en iyi dilim (+%0,95, n151);
  hesap 10–100 bin $ seçili gölgede +%1,21 (n216, yarılar +0,56 / +1,87) ama geniş kümede (kontrol_kal_oruntu, n48.143) hiçbir hesap
  diliminde fark yok (hepsi −%0,02..−%0,15). Gürültü; kural yok.
- Mum özellikleri (olcum_kal_mum --secili --kol ana, n617): işlem yönünde momentum (r1s / r4s / rsi15 üst üçte bir) öğrenme ve testte artı
  (test +%2,5..+%3,2) ama 3 coin hariç −%0,7..−%1,3; ATR öğrenme / testte ters yönde. 2 Ara 12:50 ile aynı hüküm. Canlı kayıt gereksiz:
  mumlar geçmişe dönük çekilebildiği için araç ileride aynı ölçümü yeniden yapar (seçili gölge ~1000 olunca).
- Bulgu (davranış, değiştirilmedi): 28 Kas "büyük hesaba (≥100 bin $) yarım boy" kuralı fiilen ATLAMA gibi çalışıyor — yarım hedef (~6 $)
  borsanın en küçük emrinin (11 $) 1,5 katı tavanına takılıyor: 28 Kas 19:50'den beri büyük hesaplı 22 girişin 15'i `boy_sisme` ile döndü,
  7'si açıldı. Atlananların gölgesi n14 +%1,06 (küçük örnek); gerçekte büyük hesap işlemleri n54 −5,2 $. Karar kullanıcıya bırakıldı.
- Maker giriş: karşı-olgusal kayıt bugün 18:20'de başladı; ~30 girişte karar (şimdiki ham veri n24: toplam giriş maliyeti IOC'den kötü).

## 3 Ara 00:50 — Dış inceleme (EtreV2_Claude_Inceleme.md, paylaşım zip'i üzerinden): iki para yolu düzeltmesi, ana hipotez gölgede tutmadı
- Paylaşım paketi: `disa_aktarim/etre_v2_sistem_20261203.zip` (kod + belgeler + şema + 365 gerçek pozisyon + sayısal ayarlar; settings.json,
  veritabanları, günlükler YOK; ayar değerleri ve cüzdan dosyaları zipte arandı, eşleşme yok). Dosya silinmedi (kullanıcı: yedekler kalsın).
- DÜZELTME (spot, kaçan cebi; inceleme madde 6, doğrulandı): cep küçük boyla teklifi YENİLEDİKTEN sonra fark tavanı (`kacan_maks_fark_pct`) ve
  tazelik (`kacan_maks_sn`) yeniden sınanmıyordu (ilk +%30, ikinci +%350 iken giriliyordu). `SpotCep.kacan_sinir` eklendi; `spot/masa.py`
  yenilenen teklifte de çağırır, aşarsa `bant_ust`. Gerçek alımın alt sınırı artık teklifin %3 altı ile cep tavanından SIKI olanı.
  İkinci teklif banda dönerse giriş küçük boyla kaçan cebinde sürer (inceleme etiketi kaldırmayı önerdi; boy küçüldüğü için bütçe doğru cepte).
  Canlıda bu cepten henüz gerçek giriş yoktu. Geri alma: masa.py'deki `kacan_sinir` çağrısı ve `min_token` satırları.
- DÜZELTME (kaldıraç, maker giriş; madde 7, doğrulandı): ALO yanıtında `statuses` boş / tanınmayan biçimdeyse post-only reddi sayılıp tam boy
  IOC gönderiliyordu (emir defterde bekliyorsa çift giriş). Artık yalnız `error` içeren durum rettir; diğerleri `BelirsizYanit` (masa
  'belirsiz' yazar, hesapla eşleştirir). Geri alma: `hl/borsa.py` maker_giris içindeki `elif "error" not in st` dalı.
- Küçükler: Telegram hız sınırı kilitlendi (`telegram/api.py::_hiz`; eşzamanlı görevler aralığı paylaşıyordu). Cep bütçesi uyarı metni
  davranışla eşitlendi (açık zarar toparlanırsa kendiliğinden döner). DEVIR_NOTLARI: yoğun arz denetiminin KAPALI olduğu yazıldı.
- Testler: `test_2ara_kacan_cep.py` 13 -> 18, `test_30kas_maker.py` +4; hepsi.py 101 dosya, 2146 test geçti (incelemedeki 5 başarısız dosya
  Linux'ta `solders` eksikliği ve zamanlama; burada geçiyor).
- YAPILMADI (bilerek): Telegram komutu için kalıcı gelen kutusu (madde 9) — şimdiki sıra "en çok bir kez" çalıştırır; tersine çevirmek
  çekim gibi para komutunu yinelenebilir yapar. Kaybolma penceresi milisaniyelik, komut yeniden yazılabilir.
- ÖLÇÜM (madde 1, "lider fiyatını kovalamadan giriş"): gerçek tablo birebir yeniden üretildi (233 / 92; avantajlı n102 +16,65 $, aleyhte n131
  −15,46 $). Farkın doğrudan parasal etkisi yalnız ~±1,5 $; gerisi "sonrasında ne oldu". Gölgede (karar anı fiyatı, kol ana) TUTMUYOR:
  seçili n623 -> avantajlı/eşit +%0,16 (3 coin hariç −0,50), aleyhte +%0,56 (3 coin hariç +0,14): yön TERS; tüm gölge n30.975 -> −0,080 / −0,077:
  fark yok. Gerçekteki örüntü 233 işlemlik gürültü + dolum sonrası bilgi. Kural / gölge kolu açılmadı.

## 3 Ara 01:00 — "Gölge yanlış olabilir mi?" (kullanıcı): EVET, dünkü seçili gölge rakamı şişkindi + maker ölçümü düzeltildi
- YANLIŞIM: 2 Ara 23:40 ve 3 Ara 01:30 bölümlerinde "seçili gölge, ana kol" (n~620, +%0,32..+%0,36) kümesini kullandım. Bu kümenin 140
  satırı masanın AÇTIĞI sinyallerin ikizi ve 2 Ara 09:45'te bulunan hatayla (masa olayı yerinde değiştiriyordu) trader kaldıracı yerine
  2x açılmış: stop fiyatta %6–10 yerine %15, süreli kurallar da yanlış ölçekli. Hata 2 Ara'da ileriye dönük düzeltildi ama eski satırlar
  duruyor ve ben ayıklamadım. Ayrıştırınca: hatalı ikizler n140 +%1,48 · TEMİZ n483 **−%0,01** (3 coin hariç −%0,28) · hepsi +%0,32.
  Yani "seçili gölge artıda" hükmü hatalı ikizlerden geliyordu.
- Aynı sinyalde gerçek ↔ ikiz (n230): ikiz +%0,89, gerçek ücret öncesi +%0,33, net +%0,24; korelasyon 0,82, işaret uyumu %90, aynı çıkış
  nedeni yalnız %63. Farkın (+128 yüzde-puan) neredeyse tamamı 9 işlem: gerçek doğru kuralla stop oldu (−%6..−%11), ikiz 2x sandığı için
  tutup artıda kapattı (+117). Çıkış nedeni aynı olan 145 çiftte gerçek +%1,10 / ikiz +%0,94: gölgenin fiyat ve giriş ölçümü sağlam
  (giriş kayması ort +3,8 baz puan). Bozuk olan yalnız kopyalanan sinyallerin 2 Ara 13:00 öncesi ikizleri.
- Kopyalanan işlemler için doğru veri GERÇEK sonuçtur (233 kapanış, net +1,19 $, +%0,24; aralık sıfırı kapsıyor). Reddedilen seçili
  sinyallerin temiz gölgesi n392 −%0,10 (3 coin hariç −%0,38): süzgeçleri gevşetmenin kanıtı yine yok, hüküm değişmedi.
- "Lider fiyatını kovalamama" yeniden, temiz veriyle: karar anı fiyatına göre gerçek 230 işlem -> avantajlı n137 −3,93 $, aleyhte n93
  +3,99 $; temiz gölge n483 -> avantajlı −%0,33, aleyhte +%0,42. İnceleme GERÇEKLEŞEN doluma göre ayırmıştı (n99 +15,5 $ / n131 −15,5 $);
  bu ayrım karar anında bilinmiyor: fiyat karar ile dolum arasındaki ~2 sn'de lehimize kaydıysa (n71) +16,5 $, 3 coin hariç −1,1 $.
  Hüküm aynı (kural yok) ama dayanağı artık doğru veri. Eksik: 230 işlem küçük örnek; tik düzeyinde geçmiş defter yok, daha büyük
  veriyle sınanamıyor.
- Geçersiz sayılacak eski rakamlar: 2 Ara 23:40'taki "ana +%0,36, sure_yok +%0,40" çıkış kolu satırı ve "inanç / hesap dilimi" gölge
  tabloları (hepsi n~530–620 karışık küme). Yeniden ölçülecekse `acildi` kararlı ve 2 Ara 13:00 öncesi ikizler dışarıda bırakılır.
- DÜZELTME (maker ölçümü, inceleme madde 15): karşı-olgusal IOC fiyatı yalnız ilk seviyeydi; artık boyumuzu karşılayan seviyelerin miktar
  ağırlıklı ortalaması (`hl/borsa.py::derinlik_fiyat`; derinlik yetmezse kalan son görülen fiyattan). Yalnız ölçüm, emir davranışı aynı.
  `test_30kas_maker.py` 28 test; hepsi.py 101 dosya, 2150 test geçti.

## 3 Ara 01:10 — Kaldıraç çıkış kolları ve dilimler TEMİZ kümeyle yeniden (kullanıcı: "Evet, yeniden koş"); kural çıkmadı (kod DEĞİŞMEDİ)
- Küme: seçili gölge, hatalı 2x ikizler dışarıda -> n483 (393 reddedilen, 80 kararsız, 11 açılan). Kopyalananlar için ayrı sütun: gerçek 233.
- Çıkış kolları (aynı pozisyonda 'ana'ya eşli fark): ana −%0,01 · sure_yok −0,06 (yalnız %9'unda farklı sonuç) · canli10 −0,25 · canli −0,36 ·
  canli15 −0,37 · canli_sk −0,41 · canli_ss −0,55 · canli_zv −0,67 · ayna_saf −1,40. Hiçbir kol 'ana'yı geçmiyor (artı gün en çok 4/10).
  2 Ara 23:40 hükmü (canlı çıkış en iyi kol) temiz veriyle de AYNI; yalnız düzey +%0,36 değil ~0.
- Ret nedenleri (temiz, ana kol): acik_var n174 +%0,31 (3 coin hariç −0,05) · kucuk_islem n85 +0,67 (hariç −0,40) · net_siniri n34 +0,23
  (hariç −0,71) · asiri_inanc n35 −0,31 · asiri_fonlama n34 −1,20. Gevşetilecek süzgeç yok (hüküm aynı).
- Dilimler, iki bağımsız kümede (gerçek = açılanlar, temiz gölge = reddedilenler) aynı yönü gösteren var mı:
  hesap <10 bin $: gerçek n68 −10,7 $ (ort −%0,51, medyan +1,33) / gölge n178 −%0,38 (medyan +1,34) — ikisi de eksi ama en kötü 3 coin
  çıkınca ikisi de ≥0 (+0,25 / +0,03); gün-blok %90 aralıkları sıfırı kapsıyor.
  hesap ≥100 bin $: gerçek n35 −%1,00 / gölge n118 −%0,32; en kötü 3 coin hariç +0,20 / −0,02. (Büyük hesap kuralı olduğu gibi duruyor.)
  trader işlemi 5–25 bin $: gerçek n54 −11,0 $ (gün-blok [−2,17, −0,39], 11/17 gün eksi) / gölge n87 −%0,32 ([−1,45, +0,59], en kötü 3 hariç
  +0,16). En tutarlı eksi dilim bu ama gölge tarafı sıfırı kapsıyor -> kural değil, izlenecek.
  "orta" (hesap 10–100 bin $ ve işlem 1–5 bin $): gerçek n43 +25,4 $ (aralık [+0,96, +6,35]) ama gölge n27 −%0,40 -> gerçekteki parlak dilim
  gölgede yok; gürültü.
  inanç <0,02: gerçek n43 −3,8 $ / gölge n193 +%0,31 (ters). saat 00–06: gerçek −15,7 $ / gölge +%0,46 (ters).
- Sonuç: ~9 boyut × ~4 dilim bakıldı; iki kümede aynı yönde VE en kötü 3 coin hariç ayakta kalan dilim yok. Uygulanacak kural yok.
  Zarar hâlâ tek yerde: gerçek stop 24 işlem −42,75 $ (temiz gölgede de stop n54 ort −%8,9).

## 3 Ara 01:17 — Dış incelemenin ikinci turu: canlı doğrulama, deney kaydı, ret nedeni fırsat tablosu -> ADAY YOK (kod DEĞİŞMEDİ)
- Not: yukarıdaki üç bölümün saat etiketi tahminle ileri yazılmıştı (01:30 / 02:30 / 03:10); gözetmen günlüğüne göre düzeltildi.
- CANLI DOĞRULAMA (gerçek emir açılmadı): gözetmen son başlatma 3 Ara 01:06:04 (içe aktarma testi geçti); motor PID 74972 (üst 24132, gözetmen
  26620), başlangıç 01:06:04, kalp dosyası aynı PID. `etre2/` altında son .py değişikliği 00:59:37 (< başlangıç) -> çalışan süreç şu dosyaları
  yükledi: spot/masa.py sha256 c6558ab7636a, spot/cep.py a2bc00789c5d, hl/borsa.py 8d2b8e30234e, telegram/api.py e0d1662faac8.
  Kaçan ikinci teklif denetimi: test geçti (18) · çalışan motorda dosya eşleşmesiyle doğrulandı; canlıda bu dalın tetiklendiği bir giriş henüz
  görülmedi. Maker belirsiz yanıt: test geçti (28) · çalışan motorda dosya eşleşmesiyle doğrulandı; canlıda tanınmayan yanıt gelmedi (gelmesi
  beklenmez). Bellek içi kod incelemesi yapılmadı; kanıt = süreç başlangıcı dosya değişikliğinden sonra.
- Mutabakat: gerçek defterde 'aciliyor' / 'belirsiz' / 'kapaniyor' satır 0; açık 6 kaldıraç pozisyonu. Son 48 saatte 3 belirsiz maker emri
  (STRK 1 Ara 13:26, PUMP 2 Ara 03:03, ENA 2 Ara 21:13): üçü de hesapla eşleştirilip 'iptal — emir dolmamış' kapandı. Kaçan cebinden ilk gerçek
  işlem kapanmış: 1 işlem, net −0,0121 SOL.
- DENEY KAYDI ("lider fiyatını kovalamama"; süzgeç KAPALI, yeni eşik aranmayacak): karar fiyatı = gölgenin sinyali işlediği andaki Hyperliquid
  orta fiyatı (`hl.mid`), trader fiyatı = sinyaldeki dolum fiyatı. Getiri = FİYAT getirisi (gölgede `lab_sonuc.sonuc / kaldıraç`, gerçekte
  `pnl / notional`). Maliyet: gölgede giriş + çıkış taker ücreti, makas tahmini ve saatlik gerçek fonlama düşülmüş; gerçekte borsa ücreti ve
  fonlama dahil net. Gruplar: temiz seçili gölge n483 = avantajlı/eşit 279 (−%0,33) + aleyhte 204 (+%0,42); tüm gölge n30.975 = 15.209 (−%0,080)
  + 15.766 (−%0,077; giriş gecikmesi medyan 302 sn, yani çoğu geç yoklama); gerçek n230 (karar fiyatına göre) = 137 (−3,93 $) + 93 (+3,99 $).
- RET NEDENİ FIRSAT TABLOSU (tekil sinyal; varlık başına tek pozisyon; eşzamanlı tavan spot 30 / kaldıraç 9; boy spot kasanın %1'i = 0,0317 SOL,
  kaldıraç 15 $; fark = mevcut gerçek sonuca EKLENEN günlük net):
  SPOT (31 gün, mevcut −0,329 SOL, maks düşüş 0,39): kucuk_alim 8.784 sinyal/gün, gerçek teklifli %12, 346 dolum/gün, −0,818 SOL/gün ·
  ilk_alim_degil 2.110/gün, teklif kaydı yok -> ölçülemiyor · elendi 893/gün, %15, 104 dolum/gün, −0,238 · dusuk_likidite 77/gün, %19, 11,4
  dolum/gün, −0,024 · taze_degil 43/gün, %42, 7,5 dolum/gün, −0,003. Hepsi eksi; düşüşü büyütüyor.
  KALDIRAÇ (27 gün, mevcut +1,19 $, maks düşüş 14,56 $; yürütülebilir fiyat ÖLÇÜLEMİYOR: gölge yalnız orta fiyat kaydeder, defter derinliği
  geçmişte yok): acik_var 22,4/gün, 9,4 dolum/gün, +0,13 $/gün, 3 varlık hariç −0,33, düşüş +4,91 · secim_siniri 8,3/gün, 4,4, +0,01, −0,21 ·
  kucuk_islem 6,3/gün, 4,8, **+1,04**, **+0,51**, düşüş +2,79 · net_siniri 6,1/gün, 4,4, +0,26, −0,06 · asiri_inanc 3,4/gün, 2,9, +0,09, −0,09.
- Tek geçen görünen satır kucuk_islem; açınca: kazancın kaynağı trader işlemi 50–250 $ dilimi (n83, +%1,59, gün-blok [+0,64, +2,75]) ve o
  dilim 28 Kas 18:29'da eşik 250 -> 50 $ yapılarak ZATEN AÇILDI (son 50–250 $ reddi 28 Kas 09:12). Bugünkü kuralın hâlâ reddettiği kısım:
  <20 $ n46 −%0,03 · 20–50 $ n35 +%1,00 (gün-blok [−0,28, +2,08], 3 trader hariç +0,11), günde ~1,3 sinyal. Geçmiyor.
- KARAR (tek cümle): hiçbir ret nedeni hem işlem sıklığına hem günlük nete sağlam katkı göstermediği için yeni bir fırsat izlemeye alınmadı;
  tabloda görünen tek kazanç (küçük işlem, 50–250 $) 28 Kas'tan beri canlıda.
- Maker–IOC kıyası bu turda kullanılmadı; kıyas fiyatı 3 Ara 00:59'dan beri emir boyunu karşılayan derinlikten hesaplanıyor.

## 3 Ara 01:20 — Dış inceleme 3. tur: 28 Kas eşik değişikliğinin (250 -> 50 $) ileri dönem karnesi + üç açıklama (ayar / kod DEĞİŞMEDİ)
- Değişiklik 28 Kas 18:29'da devrede (`kaldirac.secim_min_trader_usd` null -> 50; öncesinde kodda 250); 250 $ altı ilk açılış 28 Kas 21:34.
  Pencere 4,3 gün.
- YENİ DİLİM (50 ≤ lider işlemi < 250 $): 19 tekil sinyal (4,4/gün) -> 8 acik_var, 3 asiri_fonlama, 3 net_siniri, 5 gerçek emir = 5 dolum
  (1,2/gün). Kapanan 4: net −2,86 $ (`pnl`; ücret 0,09 $ ve fonlama −0,25 $ bu rakamın içinde, ayrıca düşülmedi), 1 kazanan; en iyi 3 coin
  hariç −2,56 $. Açık 1: son fiyata göre −0,37 $. Toplam −3,24 $. Gün gün: 29 Kas +0,73 · 30 Kas −3,32 · 1 Ara −0,26.
- Aynı pencerede eski kuralın da açtığı ≥250 $: 174 sinyal, 58 dolum (13,5/gün), kapanan 53 net −11,26 $ (29–30 Kas −12,2 $), açık 5 +0,60 $.
  Yani kötü hafta iki dilimde de var; yeni dilime özgü değil.
- KARŞI SENARYO (eski 250 $ eşiği): küçük işlem yüzünden kaçmış olabilecek büyük sinyaller — acik_var'da aynı coinde küçük işlem açıkken 4
  (ikiz sonucu olan 3, ort −%4,97), net_siniri'nda o an en az bir küçük işlem açıkken 4 (üst sınır; ikizli 2, ort −%10,2). Gölgeye göre kaçanlar
  15 $ boyla −5,30 $ ederdi (kaçırmak zarar değil). Teminat / koltuk: küçük işlemler aynı anda en çok 2 koltuk tuttu (sınır 15), bağlayıcı değil.
  ÖLÇÜLEMEYEN: net_siniri'nda hangi pozisyonun çıkarılmasının sınırı açacağı (yön bazlı yeniden oynatma yapılmadı) ve 4 kaçan sinyalin 3'ünün
  ikizi henüz kapanmadı / yok.
- TEK CÜMLE: Eşiği indirmek günde yaklaşık 1,2 ek gerçek işlem getirdi; portföye tahmini net katkısı −3,2 $ (kaçan büyüklerin gölge değeri
  sayılırsa −3,2 ile +2,1 $ arası), belirsizliği: 4,3 gün ve 5 işlem — işareti bile belli değil (gün-blok %90 [−2,3, +0,4] $/gün).
  Geçmiş gölge (n83, +%1,59) ile ileri gerçek (n5) çelişmiyor da doğrulamıyor da; karar için en az ~30 dolum (şimdiki hızla ~3,5 hafta).
- AÇIKLAMA 1 (233 -> 230, 102/131 -> 137/93): ilk tablo 233 gerçek kapanışta `pozisyon.giris_fiyat` (GERÇEKLEŞEN dolum) / `trader_fiyat`
  kullandı. İkinci tablo aynı işlemlerin gölge ikizinin `giris_fiyat`'ını (KARAR ANI orta fiyatı) kullandı; ikizinde 'ana' kol sonucu olmayan 3
  işlem düştü (üçü de dolumda avantajlı gruptaydı: 102 -> 99). 99/131 ile 137/93 farkı alan farkıdır: 69 işlemde karar anında avantajlı
  görünen fiyat dolumda aleyhe, 31 işlemde tersine döndü. Orta fiyat o boyda alınabilir fiyat değildir (ölçülen fark ort +3,8 baz puan).
- AÇIKLAMA 2 (spot ret simülasyonu): nakit izlenmedi. Her dolum sabit 0,0317 SOL (bugünkü kasanın %1'i), boy kasa küçüldükçe güncellenmedi,
  zarar kasadan düşülmedi; tek kısıt eşzamanlı 30 pozisyon (en çok 0,95 SOL bağlı) ve varlık başına tek pozisyon. Bu yüzden kucuk_alim'deki
  −0,818 SOL/gün (31 günde −25,4 SOL) ve +25,3 SOL düşüş gerçek hesabın yaşayabileceği sonuç DEĞİL; 3,17 SOL'lük kasa ~4 günde biterdi.
  Okunabilecek tek şey işlem başına sonuçtur: dolum başına ort −0,0024 SOL (−%7,5). Satırlar arası sıralama geçerli, tutarlar değil.
- AÇIKLAMA 3 (kaçan cebi ilk gerçek işlem, #353783): sinyal ve alım 3 Ara 01:02:03 (gecikme 1,4 sn, dolum 1,3 sn), ilk teklif farkı +%4,78
  (gölge kaydı), küçük boyla yenilenen teklif +%4,73, boy 0,0288 SOL; 01:06:31'de stop, geri gelen 0,0168 SOL, net −0,0121 SOL (−%42).
  İşlem düzeltme ÖNCESİ kodla açıldı (düzeltme 01:06:04'te yüklendi). "Tetiklenmedi" yalnız yeni eklenen dala aittir: yenilenen teklifin
  tavanı / tazeliği aşması yüzünden ret; bu işlemde iki teklif de tavanın çok altındaydı, eski ve yeni kod aynı kararı verirdi.
  Not: stop, motorun kod değişikliği için yeniden başlamasından 27 sn sonra çalıştı; motor ~25 sn kapalıyken fiyat izlenmedi. Stopun ne kadar
  geç kaldığı fiyat yolu olmadan ölçülemiyor. Tek işlem cebin kârlılığı hakkında hüküm vermez.

## 3 Ara 01:45 — Dış inceleme 4.–7. tur: üç yeni fikir ön testi, maker–IOC kapanışı, defter kaydı başladı, genel kontrol + iki düzeltme
- YÖNTEM KURALI (kullanıcının ilettiği çerçeve, bundan sonra): her deney mevcut sürümle TEK değişikliği aynı dönem / aynı sinyal / aynı sermaye
  ile yan yana izler; tek karar tablosuyla (dolum/gün, masraf sonrası net/gün, maks düşüş, en iyi 3 varlık hariç, veri kapsamı) ve "uygula /
  veri topla / kapat" kararıyla biter. Sonuç vermeyen fikir koşullarıyla buraya yazılır (başka eşikle yeniden keşfedilmesin).
- MAKER BEKLEMESİ ↔ DOĞRUDAN IOC -> KAPAT (olduğu gibi kalır). Emir anı karşı fiyat kaydı yalnız 4 girişte var (2 Ara 21:48+): ölçülemedi.
  Eldeki en iyi kıyas, aynı sinyalin gölgesinin karar anı orta fiyatına göre giriş maliyeti (dolum farkı + giriş ücreti): IOC dönemi n186
  +9,06 bp [6,9 · 11,2] · maker dönemi n28 +7,73 bp [1,2 · 15,4] (tam maker n15 −0,4 bp · hiç dolmayıp IOC'ye düşen n13 +17,1 bp).
  Fark −1,3 bp/giriş ≈ +0,03 $/gün (13 giriş/gün × ~15 $); aralıklar örtüşüyor, dönemler farklı. En iyi durumda bile kazanç günde birkaç
  sent. Maker yoluna özgü kayıp: 2,3 günde 3 giriş 'belirsiz -> iptal' (STRK, PUMP, ENA). Ekonomik olarak küçük; başlık kapandı.
- FİKİR 1 ÖN TESTİ (tek coinde olağandışı 1 dk düşüş -> toparlanma), KABA: 20 likit sözleşme, Hyperliquid 1 dk mumları, 29 Kas–3 Ara (API yalnız
  son 5000 mumu veriyor: 3,47 gün; eşik için ilk 24 saat ayrıldı, test 2,47 gün; 7 günlük eşik KURULAMADI). Olay = coin getirisi − 19 coinlik
  sepet, coinin o ana kadarki en kötü %1'i; aynı dalga 10 dk'da bir. 771 olay (312/gün).
  işaret beklemeden al, 5 dk tut: brüt +2,8 bp [−5,2 · +12,1], ücret (9 bp) sonrası −6,2 bp = −2,92 $/gün (15 $ boy), en iyi 3 coin hariç −4,32.
  1 dk'lık VEKİL teyit (sonraki dakika yukarı + hacim azaldı, ondan sonra al): n256, brüt +4,7 bp, ücret sonrası −4,3 bp = −0,68 $/gün.
  olağan koşul (aynı coin, olay dışı): +0,6 bp. En sert üçte bir (ort −%1,18 düşüş) bile +5,5 bp. Emir defteri yok: makas ayrıca düşülmedi.
  Karar: taker ücretiyle KAPALI. 5 saniyelik gerçek teyit ancak ileri kayıtla sınanır (aşağıdaki kayıt bunu da kapsar).
- FİKİR B ÖN TESTİ (aynı coinde ≥3 farklı trader 60 sn içinde long azaltır -> short; simetriği): izlenen trader olayları (sinyal tablosu), aynı
  20 coin, son 3,4 gün. Long kapatan küme n866 (250/gün): işlemi ANINDA bilsek brüt +2,0 bp [−1,0 · +5,0] (kontrol −1,2), ücret sonrası −7,0 bp
  = −2,62 $/gün; bugünkü görme hızıyla (kapanış sinyallerinin medyan gecikmesi 302 sn) brüt −2,2 bp. Short kapatan küme n2575: −0,7 bp / gecikmeli
  +1,4 bp. Karar: KAPALI (ideal hızda bile ücretin altında).
- FİKİR A (olağandışı satışa rağmen fiyat korunur + alış tarafı yeniden dolar): geçmiş defter verisi YOK -> ileri kayıt başladı.
  `araclar/kayit_hl_defter.py`: motordan bağımsız ayrı süreç (emir yok, anahtar yok), 20 coin, saniyede bir satır: en iyi alış/satış fiyat +
  miktar, o saniyenin satıcı / alıcı hacmi. `veri/hl_defter/YYYYMMDD.csv.gz` (~25 MB/gün). Başlangıç 3 Ara 01:27, PID `veri/hl_defter/pid.txt`;
  durdurma: `veri/hl_defter/dur.txt`. Bilgisayar yeniden başlarsa kendiliğinden başlamaz.
  KURAL (sonuç görülmeden sabitlendi): pencere 60 sn. Olay = satıcı hacmi ≥ coinin önceki 24 saatteki 60 sn'lik medyanının 5 katı VE pencere
  boyunca orta fiyat değişimi ≥ −5 bp VE pencere sonundaki en iyi alış miktarı ≥ pencere başındaki VE 19 coinlik sepetin 60 sn hareketi ≤ ±10 bp.
  Aynı coinde 10 dk'da bir. Giriş: olaydan 2 sn sonraki en iyi SATIŞ fiyatı (15 $; ilk seviye miktarı 15 $'ı karşılamıyorsa olay "uygulanamaz").
  Çıkış: girişten 120 sn sonraki en iyi ALIŞ. Maliyet: 9 bp taker. Karşılaştırma 1: aynı satış hacmi koşulu ama alış miktarı azalmış olaylar.
  Karşılaştırma 2: aynı coin, aynı saat dilimi, olay dışı rastgele anlar. Değerlendirme TEK SEFER: 17 Ara 2026 ya da 300 olay, hangisi geçse.
  Geçme ölçütü: ücret sonrası net/gün > 0, gün-blok %90 alt sınırı > 0, en iyi 3 coin hariç > 0, Karşılaştırma 1'den belirgin iyi.
- GENEL KONTROL (aksam_kontrol + tam_kontrol, 01:33): para mutabakatı temiz (spot fark −0,00001 SOL, kaldıraç +0,04 $; 6 pozisyon borsa =
  defter, açık emir 0). Motor ayakta, Telegram çalışıyor, ERROR 0. Kaldıraç son 24 sa 10 kapanış +0,69 $; açık 6 pozisyon (TRUMP +%4,3,
  diğerleri ±%1). Spot: kaçan cebinin ilk işlemi −%42 (zirve +%20 gördü; gölge kolları da −%40..−%46 -> yeniden başlatma boşluğundan çok hızlı
  çöküş). KIRMIZI: spot devre kesici DURDUR diyor (7 g −%7,3, 30 g −%11,5) ama motora bağlı değil; bağlamak kullanıcı kararı, DOKUNULMADI.
  Olay döngüsü 1,0–1,5 sn kilitlenmeleri (7,6 saatte 13) ve 0,6–1,6 sn'lik yavaş sorgular sürüyor; hata değil, bu turda düzeltilmedi.
  Değişiklik bekçisi: commit edilmemiş çok sayıda dosya var (son commit günler önce); commit kullanıcı isteğiyle yapılır, YAPILMADI.
- DÜZELTME 1 (gerçek kuralı etkileyebilirdi): kaldıraç cep göstergesi (`kaldirac/cep.py::gosterge_hesapla`; çekirdek / bant anahtarını açar)
  hatalı 2x ikizleri de sayıyordu -> gösterge şişkindi (çekirdek ort +%0,5, 3 hariç −%0,18: açılmaya yakın). Artık 2 Ara 13:12 öncesi hatalı
  ikiz yerine o sinyalin GERÇEK sonucu (net) kullanılır, gerçeği yoksa satır atlanır (`_ikiz_bozuk`). Canlı veride yeni değer: çekirdek n450
  ort +%0,23, yön dengeli +%0,18, en iyi 3 hariç −%0,37 (kapalı); bant değişmedi. Hatalı satırlar 9 Ara'da pencereden kendiliğinden çıkar.
  Test: `test_28kas_kal_cep.py` +1 (29). Geri alma: sorgudaki `_ikiz_bozuk` dalı.
- DÜZELTME 2 (kontrol araçları): tam_kontrol A bölümü dönem anahtarı olmayan AÇIK cepleri (onay / likidite / kaçan) göstermiyordu -> eklendi.
  aksam_kontrol stop notu "%15" diyordu; fiili stop 28 Kas'tan beri trader kaldıracına göre %6–10 -> metin düzeltildi.
- hepsi.py: 101 dosya, 2151 test geçti.
- AÇIK KALANLAR (yapılmadı): planlı yeniden başlatmada açık spot pozisyonun ilk fiyat denetimini öne almak; Telegram'da kritik komut sonucu;
  spot ret simülasyonunu nakit izleyen portföy simülasyonuna çevirmek; olay döngüsü kilitlenmeleri.

## 3 Ara 11:25–12:22 — Kaldıraç liste cebi (özet)

Dış bir perp kopya botunun basit kopya kuralı, ayrı bir cepte (liste cebi) en küçük boyla gerçek parayla denendi: sabit bir
cüzdan listesi, coin başına tek pozisyon, cepte en çok 8 açık, trader başına 2. Liste daha sonra `etre2/kaldirac/liste_secim.py`
ile puanlanıp kendiliğinden güncellenir hale getirildi. Dış botun kendi sonuçları ve cüzdan listesi burada yayımlanmaz.

## 3 Ara 13:28 — Genel kontrol (aksam_kontrol + tam_kontrol + olcum_red_firsat): 2 düzeltme, 1 yanlış not geri alındı
- PARA: mutabakat temiz (spot fark −0,0001 SOL; kaldıraç +0,04 $; 10 pozisyon borsa = defter, açık emir 0). Motor / Telegram çalışıyor,
  ERROR 0, çöken görev yok. Spot son 24 sa 6 kapanış +0,0218 SOL; kaldıraç 10 kapanış −0,49 $ (NEAR ve AAVE long −%6 stop).
- LİSTE CEBİ ilk işlem: #356997 BTC long (12:54, 0x…, 'eklemede giriş' yolu, maker dolum, 11,08 $) — tasarlandığı gibi; +%1,9.
  Sessiz retler: fiyat uzak 2, coin açık 1. Liste seçimi: 11 aday, çıkarma 0.
- DÜZELTME 1 (bugünkü kendi kodum): liste cebinin 'yakın zamanda taşıdık mı' sorgusu coin dizinine düşüp olay döngüsünü 1,19 sn
  kilitledi (12:51). Sorgu trader dizininden (trader_id, acilis_ts) gidecek şekilde yeniden yazıldı, ucuz fiyat denetimi öne alındı.
  Canlı 13:18:44. Kilit uyarıları saat başına: 07–11 arası 18–33, 12'de 8, 13'te 2 (çoğu eski, bilinen lab / trader sorguları).
- DÜZELTME 2 (ölçüm aracı): `olcum_red_firsat.py` kaldıraç bölümü 2 Ara 13:12 öncesi hatalı 2x ikizleri sayıyordu ("AÇILDI n131 +%1,11",
  'ana' n580 +%0,28). Ayıklandı: AÇILDI n16, 'ana' n434 −%0,14 (en iyi 3 hariç −%0,39). Sonuç: seçimli kopyanın gölgede kanıtı yok;
  ret süzgeçlerinin hiçbiri (acik_var +0,29, kucuk_islem +0,68, net_siniri +0,23; hepsi en iyi 3 hariç ekside) gevşetme adayı değil.
- GERİ ALINAN NOT: bir önceki bölümdeki "erteleme dosyası varken yeniden başlatma oldu" notu YANLIŞ — dosyayı 12:33:4x'te ben
  kaldırmıştım; gözetmen (calistir.py) ertelemeyi her turda denetliyor, hata yok.
- DOKUNULMAYANLAR (kullanıcı kararı / kanıt yok):
  · KIRMIZI: spot devre kesici DURDUR (7 g −%6,1, 30 g −%10,2) motora bağlı değil.
  · Kaçan cebi #355994: bizim teklif trader fiyatının +%280 üstündeydi (sınır %300), trader aynı dakika sattı, −%67 (−0,0196 SOL).
    Cep 5 kapanışta +0,0215 SOL. Tek işlemle sınır değiştirilmedi; fark dilimine göre ölçüm aracı yok (lab_sonuc.bosluk bu değil).
  · SARI: maker giriş kayması %0,02 -> %0,14 (dün kapatılan başlık; n37).
  · Commit edilmemiş kod dosyaları (commit kullanıcı isteğiyle).
- hepsi.py 104 dosya, 2236 test geçti.

## 3 Ara 19:46 — Trader engelleme (kullanıcı: "Mitch bu traderı engelle")

- Yeni ayar `genel.trader_yasak` (kimlik / cüzdan listesi). Kadro turu listedeki trader'ı kalıcı `yasakli` yapar (`kadro._yasak_uygula`); keşif ve `geri_al` yasaklıyı geri almaz; listeden silmek yasağı kendiliğinden kaldırmaz. Spot masa `kopyalar()` turu beklemeden alımı reddeder (`trader.yasak_kume` / `yasakli_mi`). HL adresi harf duyarsız, Solana adresi duyarlı.
- İlk kayıt: Mitch·ks (#2068, spot). Kaçan cebinde bugün 2 işlem, ikisi zarar (−%67 farkı +%278; −%42 farkı +%142), toplam −0,0319 SOL. 19:46:19 canlıda `yasakli` oldu.
- Test: `tests/test_3ara_trader_yasak.py` (14); `hepsi.py` 105 dosya, 2250 test geçti.
- Ölçüm (gerçek dönem, trader başına): SPOT 81 trader / 102 işlem, 65 trader yalnız 1 işlem, 4+ işlemli yok -> tekrar eden zararlı trader örüntüsü yok, zarar dağınık. KALDIRAÇ 82 trader / 254 işlem, net +7,31 $; 0x… n8 −8,90 $ (son 6 işlemin 5'i stop), 0x… n30 (24 kazanan) −4,29 $ (küçük kâr, büyük stop). İkisi de seçimli kopyada bugün hâlâ kopyalandı. Engelleme kararı kullanıcıya soruldu (geriye bakarak seçim uyarısıyla).

## 3 Ara 20:02 — Kopya yasağı: büyük zarar eden engellenir, gölgede izlenir (kullanıcı)

Kullanıcı: "büyük zarar etmiş kişileri engelleyelim, yeni işlemlerini açıp risk almaya gerek yok" + "yine de takip edelim, 3 işlem üst üste güzel kâr ederse tekrar gruba almayı düşünebiliriz". 19:46 sürümü (kalıcı `yasakli` durumu, izleme kesilir) bununla DEĞİŞTİ.

- Yeni `etre2/yasak.py` (`KopyaYasak`, motor döngüsü 5 dk, sağlıkta `yasak`, meta `kopya_yasak`). Engelli trader'ın YENİ girişi iki masada da alınmaz (karar `trader_engelli`); açık pozisyonun kapanış / azaltma aynası sürer; kadro durumu değişmez, izleme ve gölge (lab) sürer. `kadro._yasak_uygula` kaldırıldı; spot `kopyalar()` eski haline döndü (gölge açılmaya devam etsin diye denetim `sinyal()` içinde).
- Engel iki yoldan: elle `genel.trader_yasak`; kendiliğinden `yasak.*`: gerçek dönemde trader neti ≤ −`kaldirac_zarar` (2 $) / −`spot_zarar` (0,03 SOL), en az `min_islem` (2). Eşik hesap birimiyle; boy büyürse eşik de büyütülmeli.
- Geri alma kendiliğinden DEĞİL: engelden sonraki son `geri_n` (3) gölge üst üste kârlıysa önemli olay (Telegram) "geri almayı düşün". Kullanıcı onaylarsa kimlik `genel.trader_yasak_af` listesine eklenir (iki engeli de kaldırır).
- Kanıt (kaldıraç, 15 Kas–3 Ara, ileriye dönük): neti −2 $'ı geçen 5 trader'ın SONRAKİ 17 işlemi −6,53 $ (−3 $: 3 trader, 7 işlem, −4,17 $). Örnek küçük; spotta ileriye dönük kanıt YOK (kimse 4+ kez kopyalanmadı), spot eşiği kullanıcı isteğiyle aynı mantıkla kondu.
- Canlı 20:02:33, 10 engelli: spot Mitch·ks (elle; `yasakli` -> izlemeye geri alındı), gtacoins, ZAHO786, rb1313, LightShortSkink, CookedSayers; kaldıraç 0x… (−8,90 $), 0x… (−4,29 $), 0x… (−3,22 $), 0x… (−2,46 $). Hiçbirinin açık pozisyonu yoktu.
- Yan bulgu: zarar sorgusu canlıda 4–23 sn sürüyordu (planlayıcı `ix_poz_acik_trader` ile bütün gölge satırlarını tarıyor) -> `INDEXED BY ix_poz_acik_acilis`, ~1 ms.
- Test: `tests/test_3ara_trader_yasak.py` (31); `hepsi.py` 105 dosya, 2267 test geçti.
- İzlenecek: engellilerin gölge sonucu (engel doğru mu, erken mi); `trader_engelli` karar sayısı.

## 3 Ara 22:30 — Dış depolardan alınanlar (10 depo incelendi; stop / limit emir sistemleri kapsam dışı)

Kullanıcı: "hepsini incele, iyi yönlerini bize dahil et". Depolar kod düzeyinde okundu (hiçbiri çalıştırılmadı, kurulmadı).
Çoğu fikir bizde zaten vardı ya da gerçek işlemlerimizde ölçülünce para kaybettiriyordu; alınanlar aşağıda.

**Alınan (canlı):**
- `etre2/trader.py`: `Kayit.liste()` taraf+durum kovalarından okur, yeni `kimlikle()` dizinden bulur. Önceden her çağrı 33 bin
  satırlık önbelleği tarıyordu (27 bini `cikarildi`); `_kal_olay` her kaldıraç olayında aynı taramayı yapıyordu (4,5 ms/olay,
  bekçi yığınlarında 25 takılma `trader.py:80`). Canlı veride 50 arama 222 ms -> 0 ms. Sonuç ve sıra eskisiyle aynı (test).
- `etre2/hl/api.py` `durum_gecerli()` + `hl/izle.py` + `motor.kal_mutabakat`: HTTP 200 ile boş / bozuk `clearinghouseState`
  artık "trader her şeyi kapattı" sayılmıyor (eski durum korunur). Kendi hesabımızda bu denetim 11–12 Kas'tan beri vardı,
  trader okumalarında yoktu (kaynak: djienne kopya stratejisi ve Senpi "Squid": aynı hata onlarda duran pozisyonların
  topluca kopyalanmasına yol açmış).
- `motor.py` bekçi: takılmada öteki iş parçacıklarının yığını da yazılır; ayrıca `faulthandler` 1 sn kalp atmayınca bütün
  yığınları `veri/kayit/takilma.log`'a döker (GIL'i C içinde tutan işi de yakalar; aiomonitor bunu yapmıyor, kurulmadı).
- `araclar/kontrol_risk.py`: şans denetimi satırı (PSR, %95 güven için gereken işlem sayısı, 10'luk blok bootstrap 5. yüzdelik).
  Yalnız gösterim. 3 Ara: kaldıraç PSR %80, gereken 994 işlem (eldeki 259), blok p5 −%0,65 -> gösterilmiş kenar yok;
  spot PSR %6.
- `araclar/olcum_koruma.py` (yeni): giriş koruması fikirlerini gerçek işlemlerde yola bağlı benzetir.

**Ölçüldü, ALINMADI (kaldıraç, 259 gerçek kopya işlem, net +5,77 $):**
- Aynı coine kapanıştan sonra bekleme (freqtrade CooldownPeriod): 30 dk +7,63 $, 2 sa +2,95 $, 12 sa +12,35 $ KAYBETTİRİRDİ.
- Zarar eden coini kilitleme (LowProfitPairs): −0,20 $ / −0,56 $ (sıfıra yakın). İlk işlemi zarar olan coinlerin sonraki 74
  işlemi +2,23 $, ilk işlemi kâr olanların 124 işlemi −2,62 $: coin kalıcılığı yok (1 Ara bulgusuyla aynı).
- Zarar serisinde durma (StoplossGuard): 3 parametreden ikisi −1,36 $ / −2,56 $ kazandırır, biri +7,28 $ kaybettirir:
  parametreye bağlı, kural değil gürültü.
- Zıt / aynı yönde çakışma kuralı (Lindagrey): hiç tetiklenmedi (coin başına zaten tek pozisyon).
- Kovalama süzgeci (Senpi %1,5): yalnız 1 işlemi etkilerdi. Not: trader'dan %0,1–0,5 pahalı girdiğimiz 36 işlem −5,95 $,
  daha ucuza girdiğimiz 24 işlem +8,61 $ (örnek küçük, kural değil; izlenecek).
- Ücret brüt kârın %38'i (3,51 $ / 9,28 $); funding +0,13 $.
- Lindagrey trader puanı: kodda kazanma oranı diye yazan şey PnL işareti; alınmadı. kol-quest: GMGN tarafı sahte tarayıcı
  kimliği + oturum belirteci istiyor; alınmadı. Senpi: seçim ve yürütme kendi kapalı platformunda.
- Resmi HL kütüphanesiyle imza / yuvarlama karşılaştırıldı: bizimki aynı (fark yok).

**Uyarı:** `jeffreyquinn95/Hyperliquid-Leaderboard-Analytics` ZARARLI YAZILIM (lider tablosu kodu yok; arka planda uzak
sunucudan şifreli yük indirip bellekte çalıştıran yükleyici). Yalnız okundu, çalıştırılmadı; geçici kopyası silindi.
Testler: `tests/test_3ara_kayit_dizin.py` (17), `hepsi.py` 106 dosya.

## 3 Ara 22:35 — Giriş fiyatı ölçümü (değişiklik yok; 22:30 notunun düzeltmesi)

22:30'da "trader'dan %0,1–0,5 pahalı girdiğimiz 36 işlem −5,95 $" diye not düşmüştüm. Büyük örnekle (`araclar/olcum_giris_fiyat.py`,
gölge defter 32.918 kapanış) ilişki YOK: kovalama ile fiyat getirisi korelasyonu −0,005; bütün kovalama dilimleri −%0,08..−%0,13
(hata payı içinde aynı). Gecikme dilimlerinde de anlamlı fark yok. 36 işlemlik örüntü gürültüydü; kural çıkarılmaz.
Maker giriş (30 Kas'tan beri 46 işlem): 21'i maker doldu (net −3,59 $), 25'i IOC'ye düştü (net +5,63 $; 10'u post-only reddi).
Bu fark maker'ın maliyeti değil sıralama etkisi (fiyat bize doğru gelince doluyor). Gerçek maliyet, o anki IOC fiyatına göre
(2 Ara'dan beri 23 ölçüm): maker dolan 9 işlem +0,066 $, 8 sn bekleyip IOC'ye düşen 14 işlem −0,261 $; ücret tasarrufu 21
dolumda ≈ +0,10 $. Net yaklaşık sıfır / hafif eksi (işlem başı ~1 sent; işlem sonucu oynaklığı 1,10 $). Karar kullanıcıda.

## 3 Ara 22:37 — Maker giriş kapatıldı (kullanıcı: "Evet, kapat")

`settings.json` `kaldirac.maker_giris` = false (sıcak ayar; kod ve varsayılan değişmedi, geri açmak tek anahtar). Girişler yeniden
doğrudan IOC. Gerekçe 22:35 ölçümü: maker giriş başa baş / hafif ekside (işlem başı ~1 sent), "doldu mu" belirsizliği
(1 Ara STRK) ek risk. Çıkışlar etkilenmez. İzlenecek: yeni girişlerde `giris_maker` izi olmamalı, `belirsiz` giriş sayısı.

## 4 Ara 11:20 — Motor çöküşü (benim 3 Ara değişikliğim) giderildi; genel kontrol; "spot açmıyor" yanıtı

**Çöküş.** 3 Ara 23:32:31'de motor erişim ihlaliyle kapandı (gözetmen kodu 3221225477 = 0xC0000005), gözetmen 5 sn sonra yeniden
başlattı; para / pozisyon etkisi yok (mutabakat farkı spot −0,0001 SOL, kaldıraç −0,18 $). Windows olay günlüğü: hatalı modül
`python312.dll`, uzaklık 0x… = `_Py_DumpTracebackThreads`'in hemen ardı (yığın dökme kodu). Neden: 3 Ara 22:30'da bekçiye
eklediğim `faulthandler.dump_traceback_later` (GIL'siz, bütün iş parçacıklarının karelerini onlar çalışırken okur). Kayıtlı
geçmişteki ilk erişim ihlali, değişiklikten 62 dk sonra. **Kaldırıldı** (`motor.py _bekci_baslat`; GIL'li izleyici ve öteki iş
parçacığı satırları duruyor). 2284 test geçti, motor 11:16'da yeni kodla başladı. Ders: canlı süreçte GIL'siz yığın dökümü yok.
`veri/kayit/takilma.log` artık yazılmıyor (13 döküm içinde kaldı; işe yarar tek bulgu: `kaldirac/secim.py zincir_sirala` arka
iş parçacığında GIL tutuyor).

**Maker kapatma doğrulandı.** 22:37 sonrası 10 gerçek kaldıraç girişinin hiçbirinde `giris_maker` izi yok, `belirsiz` giriş yok.

**Spot neden az açıyor (bozukluk değil, kendi kurallarımız).** 3 Ara 10, 4 Ara 3 gerçek giriş var; hepsi kaçan cebi (kasanın %1'i,
≈0,029 SOL). Çekirdek ve koşucu cepleri dönem anahtarıyla KAPALI: son 7 gün gölgesi çekirdek −%2,2 (en iyi 3 hariç −%3,6),
koşucu −%8,0 (−%13,1). Onay cebi 1 Ara'dan beri 0 giriş: adayların çoğu `onay_yasi_bilinen` (son 24 sa 80), yaşı bilinmeyenler
bant üstünde kalıp kaçan cebine düşüyor. Gerçek dönem, kurala göre: kural_buyuk n77 −0,152 SOL · seçim n6 −0,090 · koşucu n9 −0,075
· kaçan n12 −0,017. Reddedilenlerin gölgesi de eksi (14 gün: kucuk_alim n4519 −%6,8; cekirdek_kapali n15 −%8,6; dusuk_likidite
cebi 0 giriş). Kural bekçisi 04:48: aktif spot kuralının gerçek teklif kolu −%4,5 (n28). Sonuç: spotu açmak için kanıt yok;
kapalı cepler para koruyor. Değişiklik yapılmadı.

**Kaldıraç.** Gerçek dönem n270 net +5,76 $; son 24 sa 34 kapanış +5,78 $. Son 7 gün çıkış nedenleri: trader_kapatti +20,05 $ ·
stop n19 −32,36 $ · süreli stop −11,03 $ · trader_azaltti +9,91 · süreli kâr +7,74 · zirve +5,87. 14 gün çıkış kolları: canlı
kural ('ana') +%0,05 ile en iyisi (ayna_saf −%1,20, stop30 −%0,11) -> çıkış kuralı değişmez. Liste cebi n6 +0,05 $.
Engelli 0x… gölgede 3 kârlı (+6,7 / +5,3 / +3,4): 3 işlem az, yasak sürüyor (geri alma kullanıcı onayıyla).

**Açık / bilinen.** Spot devre kesici DURDUR diyor (7 gün −%7,8, 30 gün −%11,7), motora bağlı değil (kullanıcı kararı).
FOMO akışı 11 kez "Solana alarmı göndermiyor, yeniden bağlanılıyor"; pump akışı kopma uyarısı 6 kez; RAM boş 579 MB.

## 4 Ara 13:19 — Kaldıraç boy çarpanı 0,5 -> 0,65 (kullanıcı: "Evet")

Kullanıcı kaldıraçta çarpan + işlem miktarını, spotta riski artırmak istedi. Uygulanan tek değişiklik: `risk.pilot_carpan_kaldirac`
0,5 -> 0,65 (ayar, sıcak; 13:19:16'da motor aldı, karne önbelleği 5 dk). Pozisyon başı teminat ≈ 6,4 $ -> 8,3 $ (güçlü trader 8 $ ->
10,4 $); kaldıraç 2x ve pozisyon sınırı (15) aynı.
- Neden küçük adım: 28 Kas'ta ×1,0 denendi, iki günde +14,46 $ -> +0,58 $, 30 Kas'ta geri alındı (stop sayısı azalmadı, stop pahalandı).
  O günden beri ×0,5 ile +0,58 $ -> +5,76 $; kanıt hâlâ zayıf (en iyi 3 hariç −8,83 $, PSR %80).
- İşlem SAYISI artırılmadı: sınır bağlamıyor (15'te 8 açık); daha çok işlem süzgeç gevşetmek demek, reddedilenlerin gölgesi desteklemiyor.
- Spot: değişiklik YOK (kullanıcı onayladı). Dört gerçek kuralın dördü zararda, devre kesici DURDUR, kural bekçisi kaçan kolunu bozuk sayıyor.
- Geri alma ölçütü: yeni boyda stop / süreli stop zararı trader kapanış kârını yine aşarsa 0,5'e dönülür (tek ayar).

## 4 Ara 18:23 — Spot kaçan cebi boyu %1 -> %1,5 (kullanıcı isteği)

- `cep.kacan_boy_pct` 1,0 -> 1,5 (`settings.json`; motor 18:23:45'te aldı, sağlık ucunda `kacan.boy_pct` 1.5). Kod değişmedi.
  Giriş başı ≈ 0,029 SOL -> ≈ 0,043 SOL. Zarar bütçesi `kacan_butce` 0,10 SOL AYNI kaldı: büyüyen boyla ≈ 5 ardışık stop cebi durdurur (önce ≈ 7).
- Ölçüm (gerçek, 3–4 Ara): n14 kapalı, 7 kârlı, net +0,0100 SOL (getiri %+2,5). Dağılım % : −67 −58 −53 −47 −42 −42 −34 +13 +51 +53 +53 +64 +68 +80.
  Kazananlar 2x zirveye çıkıp merdivenle satılanlar; kaybedenler dakikalar içinde stop. En iyi 3 hariç ort −%15,9 -> piyango profili, n14 kanıt DEĞİL.
  Spotta artıda olan tek gerçek kural bu; sabah (n12) −0,017 idi, akşam iki kazananla artıya geçti (tek işlem yön değiştiriyor).
- Geri alma ölçütü: cep bütçeye takılıp durursa boy %1'e döner, `kacan_bas_ts` kullanıcıya sorulmadan çekilmez.
- Kaldıraç ×0,65 canlıda görüldü: 13:19 sonrası girişler 10,4 $ (güçlü trader; TAO, ALGO), 5,5 $ (BCH: büyük hesap yarım boy -> en küçük emir tabanı).
  ZEC #364067 13,5 $ teminatla açıldı; beklenen 10,4 $ idi. NEDEN (18:30): boy adımı. ZEC ≈ 903 $, en küçük adım 0,01 ZEC ≈ 9 $;
  giriş boyu adıma YUKARI yuvarlanır (`hl/borsa.boy_yuvarla`, 11 Kas: 10 $ en küçük emir altına düşmemek için). Hedef 20,8 $ = 2,30 adım -> 3 adım
  = 27,1 $ (+%30). Eski çarpanda hedef 16 $ = 1,77 adım -> 2 adım ≈ 18 $ (+%13). Hata değil, bilinen davranış; `maks_boy_sisme` tavanının altında.
  Yalnız iri adımlı coinde olur (son 4 gün ort teminat ZEC 9,36 $, ötekiler 6,5–7,9 $). Kod DEĞİŞMEDİ; en yakına yuvarlama önerisi kullanıcıda.

## 4 Ara 18:35 — Kaldıraç optimizasyon araştırması (kullanıcı: "neler yapabiliriz, düşün, araştır"); KURAL DEĞİŞMEDİ

Kullanıcı notu: sonuçlar "en iyi 3 hariç" ile değil toplam / genel ortalama ile verilecek.
Veri: gerçek kopya işlemler n275, net +7,01 $. Stop n34 −54,10 $ + süreli stop n8 −11,03 $ = −65,13 $; kalan çıkışlar +72,14 $.
- GECE (00–06 giriş): gerçek n61 −18,23 $, gündüz n214 +25,24 $; 3 haftanın 2'sinde, 35 trader'a yayılı, iki yönde de.
  AMA bağımsız örnekte YOK: açılışta seçili olup kopyalanmayan gölgeler (30 gün, 'canli' kolu) gece n146 −%0,23, gündüz n435 −%0,21.
  -> kural yapılmadı. İzlenecek: gece girişleri aynı kalırsa (bir hafta daha) yarım boy önerilir.
- Trader hesabı < 5000 $: n39 −12,42 $; 23'ü engelli `0x…` (−6,44 $). Yasak zaten kapsıyor, yeni kural gerekmez.
- Çıkış (28 Kas 23:00 aktif çıkıştan beri, seçimli n91, net −8,66 $): aynı sinyalin 8 gölge kolu gerçeğe göre +%0,3…+%1,0 / işlem,
  hiçbiri anlamlı değil (t ≤ 1,6); fark tek bir +%32,9'luk işleme dayanıyor. Stop olan 19 işlemde düz %15 stop 6'sında daha iyi,
  8'inde daha kötü; stopsuz kolda 4 likidasyon (−%13…−%50). -> stop / çıkış kuralı değişmedi.
- Trader kaldıracı ≥ 5x (fiyat stopu ≈ −%6): n47, bütün kollar gerçekten iyi (+%0,8…+%2,0, ≈ +3…+11 $) ama t ≤ 1,8 -> aday, kanıt değil.
- Yön: short n172 +6,51 $, long n103 +0,49 $. Kaynak: hl-tws n238 +11,42 $, hl-ws n28 −3,90 $, hl-poll n9 −0,51 $ (küçük n).
- Seçili gölgede kopyalanan +%0,7 / işlem, kopyalanmayan −%0,2 (n581): süzgeçler (açık var, boy şişme, aşırı inanç) işini yapıyor.

## 4 Ara 18:37 — Kaldıraç 2x -> 4x; spot kaçan boyu ≈ 10 $ (kullanıcı: "4x yapalım", "spot işlem boyutunu 10$ yapalım")

- `kaldirac.secim_kaldirac` 2 -> 4 ve `cep.kacan_boy_pct` 1,5 -> 4,9 (`settings.json`; motor 18:37:28'de aldı). Kod değişmedi.
- Kaldıraç: teminat AYNI, pozisyon değeri büyür. Tavan: trader'ın kaldıracı ve coin en yükseği − 1 -> geçmiş 275 işlemin 153'ü 4x,
  38'i 3x, 84'ü ≤ 2x olurdu. Fiyat stopu aynı yerde (aktif çıkış eşikleri kaldıraca ölçekli) -> stop başı $ zararı ~2 kat.
  Geçmişe uygulanınca (aynı fiyat çıkışları): net +7,01 -> ≈ +13,26 $; en kötü gün −7,86 -> −15,97 $.
  "Boşta para" değişmez (açık teminat 94 $ / kasa 247 $); boştaki parayı kullanan ayar çarpan / `secim_marj_oran`, kaldıraç değil.
  Bugünkü ×0,65 ile birlikte pozisyon değeri sabaha göre ≈ 2,6 kat. Açık 12 pozisyon eski kaldıraçta kalır.
- Spot: 10 $ ≈ 0,14 SOL (kaçan cebi; şu an açan tek cep). `kacan_butce` 0,10 SOL AYNI: cep +0,010 SOL'de, bir stop ≈ −0,07 SOL
  -> art arda 2 stop cebi durdurur. Yeniden başlatma (`kacan_bas_ts`) kullanıcıya sorulur. Onay (%2) / likidite (%1) cepleri değişmedi.
- Uyarı kullanıcıya söylendi: bugün üç risk artışı üst üste, hiçbirinin sonucu görülmeden; spot gerçek dönem toplamı −0,31 SOL.
- Geri alma: `secim_kaldirac` 2, `kacan_boy_pct` 1,5 (iki ayar). Ölçüt: kaldıraçta 2 günde −20 $ ya da kaçan cebinin bütçeden durması.

## 4 Ara 18:39 — Kaldıraç boy çarpanı 0,65 -> 1,0 (kullanıcı: "çarpanı da arttır, para boşta kalmasın")

- `risk.pilot_carpan_kaldirac` 0,65 -> 1,0 (kodun tavanı; motor 18:39:12'de aldı). Kod değişmedi.
- Pozisyon başı teminat ≈ 8 $ -> ≈ 12,4 $ (güçlü trader ≈ 16 $). 12 açık pozisyonda teminat ≈ 150–190 $ = kasanın %60–75'i (şimdi %38).
  4x ile pozisyon değeri ≈ 50–64 $; fiyat stopu (−%6 / −%10) başına zarar ≈ −3…−6 $ (sabah ≈ −1…−1,6 $).
  Tam dolulukta toplam pozisyon değeri kasanın ≈ 2,5–3 katı. Sabaha göre pozisyon değeri ≈ 4 kat.
- Emsal: 28–30 Kas'ta ×1,0 ve 2x ile iki günde −14,3 $; bugünkü ayarlarla aynı iki gün ≈ −28…−32 $ (kasanın ≈ %13'ü).
- Geri alma ölçütü aynı: iki günde −20 $ -> önce çarpan 0,65'e, sonra kaldıraç 2x'e. Düşüş çarpanı (`risk.dusus_pct` %10) ayrıca devrede.

## 4 Ara 18:45 — Genel kontrol (boy artışlarından sonra); kaçan boyu %4,9 -> %5,4

- İki araç koştu (`aksam_kontrol.py`, `tam_kontrol.py`). Para mutabakatı tutuyor: spot fark −0,0001 SOL, kaldıraç +0,03 $; 12 HL pozisyonu
  defterle aynı. Motor 11:16'dan beri ayakta, ERROR 0, Telegram çalışıyor. Yeni ayarlar canlıda: kaldıraç çarpanı 1.0, kaçan boyu görünür.
- DÜZELTME: SOL 71,4 -> 64,0 $ düşmüş; %4,9 ≈ 9 $ ediyordu -> `cep.kacan_boy_pct` 5,4 (≈ 0,156 SOL ≈ 10 $; motor 18:43:02).
- Yeni ayarlarla açılan işlem HENÜZ YOK (son girişler 18:21 BCH, 18:27 VVV; ikisi de 2x). İlk 4x giriş ve ilk 10 $ kaçan girişi izlenecek.
- Boy artışının YAN ETKİLERİ (kod / ayar değişmedi, kullanıcıya bildirildi):
  · Kopya yasağı eşiği boya göre ölçeklenmedi (`yasak.kaldirac_zarar` 2 $, `spot_zarar` 0,03 SOL). Yeni boyda tek stop (−3…−6 $ / −0,07 SOL)
    eşiği aşar -> yasaklar hızlanır. Eşiği büyütmek şimdiki 3 kaldıraç yasaklısını (−2,5 / −3,2 / −4,3 $) kendiliğinden serbest bırakırdı
    (geri alma kullanıcı onayı ister) -> dokunulmadı; yasak sayısı izlenecek.
  · Stoplar borsada emir değil, motorda. Motor durursa yalnız izole teminat korur: 4x'te pozisyon başı en çok teminat (≈ 12–16 $) gider.
  · Liste cebi kendi ayarında (2x, %2 boy): 4x ve çarpan onu etkilemez.
- Uyarılar (küçük): pump akışı 7,4 saatte 951 kopma (sunucu 1002 / HTTP 413; ücretsiz uç, veri gecikmesi medyan 2,3 sn -> akıyor);
  olay döngüsü 3 kez 1,0–1,5 sn kilit; ZEC kapatma emrinde ReadError (13:24) -> 75 sn sonra borsa dolumundan eşitlendi.
- Spot devre kesici DURDUR (7g −%6,1, 30g −%10,6), motora bağlı değil (kullanıcı kararı).

## 4 Ara 21:06 — Kaldıraçta toplam pozisyon tavanı: bütün cepler birlikte 15

Kullanıcı 16 açık pozisyon görünce: "maksimum 15 işlemdi" → "Toplam 15 olsun". Önceden `kaldirac.secim_maks_poz` (15) yalnız
seçimli kopyaları (çekirdek) sayıyordu; liste cebi kendi `liste_maks_poz` (8) sınırıyla ayrıydı (en çok 15 + 8 = 23).

- `etre2/kaldirac/masa.py`: `_secim_giris` ve `_liste_giris` artık ana defterdeki bütün açık / uçuştaki kopya pozisyonlarını
  (trader_id > 0; elle açılanlar hariç) sayar; toplam ≥ `secim_maks_poz` ise yeni giriş `toplam_siniri` ile atlanır.
  Çekirdek (`secim_siniri`, anahtar kapalıyken daralan) ve liste (`liste_dolu`) sınırları ayrıca geçerli.
- Açık pozisyon kapatılmadı: değişiklik anında 16 açık (14 seçim + 2 liste); sayı 15'in altına inene kadar yeni giriş yok.
- Yan etki: liste cebi doluyken seçimli kopyalara daha az yer kalır (kullanıcı bilerek seçti). Teminat böleni (15) değişmedi.
- Test: `tests/test_3ara_liste_cep.py` (toplam tavanı liste cebini de kapsar); `tests/hepsi.py` 106 dosya 2285 test geçti.

## 4 Ara 23:51 — Spot likidite ve onay cebi boyu ≈ 10 $

Kullanıcı HYPE işleminin 1,87 $ ile açıldığını görünce: "Evet, 10 $ yap". 18:37'de yalnız kaçan cebi 10 $'a çıkarılmıştı.

- `cep.likidite_boy_pct` 1,0 -> 5,4 · `cep.onay_boy_pct` 2,0 -> 5,4 (kasa ≈ 3,06 SOL -> ≈ 0,165 SOL ≈ 10 $; kaçan ile aynı).
- Bütçeler değişmedi: likidite −0,10 SOL, onay −0,15 SOL, kaçan −0,10 SOL. Yeni boyla likidite cebi bir tam stopta (−%60) durur.
- Kanıt: likidite cebinin gerçek kapanmış işlemi 0, onay cebinin 0. Kullanıcıya söylendi; karar kullanıcının.
- Açık HYPE (#365505, 0,0306 SOL) eski boyda kalır.
- Geri alma: cep bütçeden durursa boy eski değerine (%1 / %2) döner; `*_bas_ts` kullanıcıya sorulmadan çekilmez.

## 5 Ara 17:55 — Kaldıraç zarar incelemesi (kullanıcı: "batıyoruz hayırdır"); kapatma emri sıkılaştırıldı; geri alma REDDEDİLDİ

- Durum: HL hesap 257,27 $ (4 Ara 18:39) -> 230,74 $ (−26,5 $, ≈ %10). Gerçek dönem n311 net −15,01 $ (4 Ara öncesi n269 +7,25 $).
  5 Ara tek gün n33 −21,02 $. Mutabakat tutuyor (+0,05 $), 11 pozisyon borsayla aynı, motor 20,5 sa ayakta, ERROR 0.
- Neden: BTC 51.100 -> 41.700 $ (−%18, 4 Ara 19:00 – 5 Ara 03:00). 4 Ara'dan beri açılan: long n24 −33,89 $ · short n18 +11,64 $.
  Stop n13 −32,98 $ · süreli stop n3 −10,47 $ · zirve n4 +12,86 $. Kaldıraca göre 4x n12 −12,78 · 3x n4 −7,69 · 2x n22 +1,92 · 1x n4 −3,71.
  Çekirdek n32 −22,92 $ · liste n10 +0,66 $.
- Aynı işlemler başka ayarla (18:39 sonrası açılıp kapanan n27, gerçek −25,38 $; ölçek hesabı, LIT 2x'te −%20 sayıldı):
  2x/1,0 −15,72 · 4x/0,65 −16,22 · 2x/0,65 −9,94 · 2x/0,5 −7,46.
- Geri alma ölçütü (2 günde −20 $) DOLDU (−20,78 $). Kullanıcıya soruldu: "Hayır hiçbir şeyi geri almayalım" -> 4x ve çarpan 1,0 KALIYOR.
  Yeniden sorulmaz; devre kesici DURDUR (bugün −%9,1 · 7g −%11,5), motora bağlı değil.
- LIT tasfiyesinin günlüğü: 01:47–01:50 arasında HL uçları yavaştı (`kal_masa` turu 35,6 sn, `hl_dolum` 174,5 sn, iki kapatmada
  ConnectError). İlk kapatma %1 sınırla dolmadı; ikinci deneme turun uzaması yüzünden 2 dk sonra geldi, borsa o arada tasfiye etti.
- DEĞİŞİKLİK (`etre2/kaldirac/masa.py`): `_kapat_kayma` ilk deneme %1 -> %2 (sonra %4, %8); `KAPAT_TEKRAR_SN` 30 -> 10.
  IOC sınırı üst sınırdır, derin defterde dolum fiyatı değişmez; ince defterde ilk dolum en çok %1 daha kötü olabilir.
  Gerçek dönemde dolmayan kapatma 5 (LIT ×2, XPL, ASTER, DOGE), hepsi hızlı harekette. Test güncellendi; 106 dosya 2285 test geçti.
- AÇIK ÖNERİ (yapılmadı): borsada duran yedek stop emri (reduce-only tetik, yazılım stopunun ötesinde, tasfiyenin önünde) — motor
  turu yavaşlasa da çalışır; gerçek emir kodu, kullanıcı onayı bekliyor. Kopya yasağı eşiği (2 $) hâlâ eski boya göre.

## 5 Ara 19:46 — Borsada duran yedek stop (kullanıcı: "Düzelt"); CANLI, 6/6 pozisyonda

- Neden: stoplar yalnız motordaydı; 5 Ara 01:48'de HL yavaşlayınca masa turu 35 sn'ye çıktı, LIT 4x kapatması dolmadan tasfiye oldu.
- Ne: her gerçek açık pozisyon için borsada reduce-only **Stop Market** tetik emri (`hl/borsa.stop_emri`, tpsl 'sl').
  Tetik = yazılım stopunun fiyat mesafesi (teminat stopu / kaldıraç) + `kaldirac.borsa_stop_pay_pct` (3 puan), en çok likidasyon
  mesafesinin %80'i. Yazılım stopu önce çalışır; yedek yalnız motor geç kalırsa / kapalıysa devreye girer.
- Yönetim `masa._borsa_stop_bak` (dakikada bir, `izle` içinde; hatası çıkış döngüsünü durdurmaz):
  eksik emri koyar · boy büyürse (trader ekledi) yeniler · emri düşmüş pozisyon duruyorsa yeniden koyar · emir de pozisyon da yoksa
  stop çalışmıştır: `kapat_bekle='borsa_stop'` -> defter borsa dolumundan eşitlenir (çıkış nedeni `borsa_stop`) · hiçbir açık
  pozisyona bağlı olmayan bot tetik emrini (yetim) iptal eder. Kapanışta emir hemen iptal edilir (`_kapat_ic` sonu).
  Aynı coinde birden çok defter pozisyonu varsa emir konmaz. Borsa reddederse (`bs_red_ts`) bir saat yeniden denenmez.
  `basibos_emir_temizle` tetik emirlerine dokunmaz. İzler `durum_json`: `bs_oid`, `bs_px`, `bs_boy`.
- Ayar (`ayar.py` varsayılan KAPALI): `kaldirac.borsa_stop`, `borsa_stop_pay_pct` 3.0, `borsa_stop_maks_n` (0 = hepsi).
  `settings.json`: açık, maks_n 0. Geri alma: `kaldirac.borsa_stop` false -> bir dakikada bütün yedek stoplar iptal edilir.
- Yan düzenleme: `izle` içindeki kural seçimi `_kural_p`'ye taşındı (davranış aynı; yedek stop aynı kuralı okur).
- Canlı doğrulama: 19:44 önce maks_n 1 ile HYPE short'a kondu; borsadan okundu (alış, boy 0,2 = pozisyon, "Price above 73.217",
  giriş 57,20 / likidasyon 81,71). Sonra maks_n 0: 6/6 pozisyonda emir, yön ve boy pozisyonla aynı, hepsi giriş ile likidasyon arasında
  (4x SUI / WLD %9, 3x ZEC %13, liste 2x %28). SOL emrinde bir ConnectError oldu, sonraki turda kondu, yetim kalmadı.
- HENÜZ CANLIDA GÖRÜLMEDİ: kapanışta iptal ve borsada çalışan stopun deftere işlenmesi (ikisi de testte; ilk kapanışta bakılacak).
- Bilinen sınır: tetik borsanın işaret fiyatına, yazılım stopu orta fiyata bakar; borsa tasfiyesi de `borsa_stop` diye etiketlenebilir
  (kâr/zarar yine borsa dolumundan). Çok hızlı düşüşte yedek stop da kaymayla dolar.
- `araclar/aksam_kontrol.py`: "yedek stop N/N pozisyonda" satırı; yedek stoplar açık emir uyarısı vermez, pozisyonsuz stop SARI.
- Test: `tests/test_5ara_borsa_stop.py` (23); toplam 107 dosya 2308 test geçti.

## 5 Ara 21:27 — Kaldıraç kopya yasağı eşiği 2 $ -> 6 $ (kullanıcı: "Önce ölç kârlıysa çıkar"); 6 trader geri geldi

- Soru: "Kaldıraç işlem açılmaz oldu". Açılış durmadı (son 24 sa 32 açılış; önceki günler 24–30), 17:00'den beri saatte 0–1.
  Son 12 saatte atlama nedenleri: `trader_engelli` 20 · `acik_var` 16 · açılan 13. Çekirdek cep anahtarı 17:07'de kapandı (7 g gölge yön
  dengeli ort −%0,00 -> pozisyon sınırı 15 × 0,6 = 9; şu an bağlamıyor). Düşüş çarpanı devrede (zirveden −%13,1 > %10): yeni boy ×0,5.
- Ölçüm (scratchpad `yasak_olc.py`): 8 kaldıraç yasaklısından engel anındaki neti −6 $'ın içinde olan 6'sının ENGELDEN SONRAKİ gölgeleri
  ('ana' kol, canlı; sonuc / gölge kaldıracı × min(kaldıraç, 4)): **n37 · fiyat ort +%0,92 · kazanan %81 · toplam +1,12 r ≈ +13 $**
  (12 $ teminatla; ücret ≈ −0,13 r düşülünce ≈ +12 $). `trader_engelli` ile atlanan 60 sinyalin biten 40 gölgesi aynı kümedir.
  Kalan iki yasaklı (−8,9 / −9,4 $): n3, ≈ +0,7 $.
  Zayıf yanları: 37 gölgenin 28'i tek trader (0x…: 25/28 kârlı, ort +%0,72); 26'sı short ve dönem BTC −%18 (piyasa yönü ayrılmadı);
  en iyi 3 hariç ort +0,008 r (≈ sıfırın biraz üstü). Gerçek işlemlerde ileriye dönük: neti −2…−6 $ arasındayken açılan n10 / 4 trader −0,88 $
  (kazanan %70); ≤ −6 $ iken n3 −1,47 $. -> Küçük zararla engellenenler kâr bırakıyor / en kötü ihtimalle nötr; −6 $ altı engelli kalır.
- Ayar: `yasak.kaldirac_zarar` 2,0 -> 6,0 (`settings.json`). Spot eşiği (0,03 SOL) değişmedi.
- Kod (`etre2/yasak.py`): eşik yükselince ENGEL ANINDAKİ neti yeni eşiğin içinde kalan 'zarar' engelleri kalkar (olay "kopya engeli kalktı").
  Önceden engel yalnız af listesiyle kalkıyordu; eşiği değiştirmek mevcut engelleri etkilemiyordu (4 Ara notundaki "kendiliğinden
  serbest bırakır" YANLIŞTI). Eşik aynıyken sonradan kapanan kârlı pozisyon engeli kaldırmaz. Test: `test_3ara_trader_yasak.py` (+4);
  107 dosya 2312 test geçti. Motor 21:21'de yeniden başladı.
- Canlı: 21:27'de 6 engel kalktı (0x… −4,29 · 0x… −3,22 · 0x… −2,46 · 0x… −2,67 · 0x… −2,69 ·
  0x… −2,06). Engelli kalan: 0x…, 0x…. Geri alma: `yasak.kaldirac_zarar` 2 (şimdiki neti ≤ −2 olanlar yeniden engellenir).
- İzleme: geri gelen 6 trader'ın gerçek işlemleri; toplamı −6 $'ı geçen yeniden engellenir (kendiliğinden).
- Yedek stop: WLD stopla kapandı, borsadaki yedek emri iptal edilmiş (kapanışta iptal canlıda doğrulandı); kPEPE'ye 21:01'de kondu.

## 5 Ara 21:55 — "Trader'lar neden birden zarar etti, yanlış mı ölçüyoruz?" (ölçüm; KURAL DEĞİŞMEDİ)

Scratchpad `neden.py`, `neden2.py`; çekirdek + bant gerçek kopya n305 (liste hariç), 15 Kas–5 Ara.
- TOPLAM: işlem başı fiyat getirisi ort +%0,22 (toplam +67,5 puan), ücret / fon dahil net ort +%0,14 — ama dolar −14,21 $.
  Her işlem aynı pozisyon değeriyle (ort 17,5 $) açılsaydı **+7,50 $**. Fark (≈ −21,7 $) boyun zamanlaması:
  15–27 Kas n167 · poz. değeri 14,0 $ · net +%0,54 · +14,83 $ | 28 Kas–3 Ara n99 · 17,9 $ · +%0,10 · −6,97 $ | 4–5 Ara n39 · 31,4 $ (ort 2,8x) · −%1,47 · −22,07 $.
  Getiri düşerken boy büyüdü.
- Piyasa: BTC 15 Kas 65.330 -> 5 Ara 44.014 (−%33). long n117 fiyat ort −%0,96 (−32,71 $) · short n188 +%0,96 (+18,49 $).
  `/api/saglik` risk.alfa (BTC hareketi çıkarılmış, n311): −%0,25 / işlem, GA [−0,92, +0,49] -> gösterilmiş beceri yok; rakam yalnız gösterim.
- Kopyaladığımız sinyallerde trader'ın KENDİ çıkışıyla sonucu ('ayna_saf' gölge), açılış haftasına göre:
  15–21 Kas +%0,32 (biz +0,14) · 22–27 Kas +%1,48 (biz +1,04) · 28 Kas–3 Ara −%0,52 (biz +0,13) · 4–5 Ara −%5,63 (biten 25/39; biz −1,40).
  -> Trader'lar hiçbir zaman büyük ve kalıcı kazanmadı (tek iyi hafta 22–27 Kas); son iki dönemde bizim çıkış kuralı onlardan iyi.
- Gölge ↔ gerçek, aynı sinyal (üç kol da olan n244): 'ana' +%0,66 · 'canli' −%0,04 · biz +%0,10. 'canli' kolu gerçeği tutuyor; 'ana' tutmuyor
  (bizim stop olduğumuz 40 işlemin 19'unda 'ana' başka nedenle çıkmış; 2 Ara 13:00 öncesi ikiz 2x açılmış — bilinen tuzak; 5 Ara gecesi
  stoplar eşiğin ötesinde doldu). Karar ve boy için 'ana' / ileri test rakamı (+%0,77) değil 'canli' ve gerçek sonuç esas alınmalı.
- Sonuç: seçim ölçüsü (30 g ham ortalama > %1) beceriyi piyasa yönünden ayırmıyor ve geriye bakıyor; 1 Ara araştırmasında da hiçbir seçim
  varyantı ileriye kalıcı çıkmamıştı. Yanlış olan hesap değil, YORUM: sıfırdan ayırt edilemeyen küçük artı "kâr kanıtı" sayılıp boy büyütüldü.

## 5 Ara 22:20 — Long / short gölge sonucu, sinyal anındaki piyasa yönüne göre (kullanıcı: "Ölç"); KURAL DEĞİŞMEDİ

Scratchpad `yon_olc.py`, `yon_olc2.py`. Bütün kaldıraç gölgeleri (v2, '#' hariç), 19 Eki–5 Ara, n≈60 bin / kol; getiri = sonuc / gölge kaldıracı
(fiyat %, ±%25 kırpık); GA gün kümeli. Önceden sabitlenen özellik: BTC son 24 sa getirisi (yan: 4 sa; ek: 7 g ortalamasına göre).
BTC dönem boyunca 81.758 -> 43.405 (−%47): VERİDE YÜKSELEN DÖNEM YOK.
- Yön tek başına: long 'ana' n31.253 ort −%0,47 GA[−0,73, −0,20] · 'ayna_saf' −%1,19 GA[−1,56, −0,86] · 'canli' (20 Kas+) −%0,57 GA[−1,04, −0,11].
  short 'ana' n29.709 +%0,30 GA[+0,03, +0,59] · 'ayna_saf' +%0,35 · 'canli' +%0,24 GA[−0,18, +0,64].
  long + short ortalaması (yön etkisi birbirini götürür): 'ana' −%0,09 · 'canli' −%0,16 · 'ayna_saf' −%0,43 -> ücret öncesi beceri ≈ sıfır / eksi.
- Hafta hafta ('ana'): long 22 Eki'den beri 7 haftanın 7'sinde eksi (BTC 24 sa düşüş / yükseliş iki dilimde de; tek artı hücre 29 Eki düşüş +0,24).
- Piyasa yönü SÜZGECİ İŞE YARAMIYOR: long BTC 24 sa düşüşten sonra −%0,47, yükselişten sonra −%0,47 ('ana'); 'ayna_saf' −1,16 / −1,26.
  Tersine hafif iz: yükselişin içine açılan long daha kötü (BTC 7 g ort üstünde long −%0,85, altında −%0,41; short +%0,81 / +%0,21) —
  düşen piyasada tepki yükselişleri satılıyor; yalnız 13 gün, rejime bağlı.
- Yorum: "düşerken long alma" kuralı ölçümde ayırt etmiyor; long her dilimde kaybetti, fark piyasanın kendisi. "Yalnız short" kuralı
  veride doğrulanamaz (yükselen dönem yok) = piyasa yönüne bahis. Gerçek işlemler aynı tablo: long n117 −32,71 $, short n188 +18,49 $.
- Öneri (uygulanmadı, kullanıcı kararı): YÖN ANAHTARI — cep dönem anahtarının (7 g gölge) yön başına hali: seçili trader'ların son 7 gün
  'canli' gölge long ortalaması ≤ 0 iken long en küçük boyla / kapalı, artıya dönünce kendiliğinden açılır (short için de aynısı).
- 22:35 ek (kullanıcı: "1 hafta çok değil mi"): yön anahtarı pencere uzunluğu geriye dönük (`yon_pencere.py`; günlük gölge ortalamaları, 41 gün,
  anahtar = önceki N günün ortalaması > 0). 'ana' long (anahtarsız −21,3 puan): N=1 −0,9 · 2 −6,2 · 3 −5,2 · 5 −0,1 · 7 −1,3 (açık gün 12/13/10/4/2).
  short (anahtarsız +16,6): N=1 +13,4 · 2 +10,6 · 3 +7,6 · 5 +11,6 · 7 +12,2. 'ayna_saf' aynı yönde. -> Pencereler arası fark gürültü
  içinde (2–3 gün git-gel yüzünden biraz kötü); gerçek bir dönüş veride olmadığı için gecikmenin maliyeti ÖLÇÜLEMİYOR. Karar bekliyor.

## 5 Ara 23:05 — Yön anahtarı YAZILDI ama AÇILMADI: kopyalanan kümede geriye dönük test başarısız (kullanıcı: "Evet" -> ölçüm reddetti)

- Kod (varsayılan KAPALI, `kal_cep.yon_aktif` False; `settings.json`'a yazılmadı): `cep.gosterge_hesapla` artık 'yon' alanını üretir (kopyalanan
  küme = secili + sb etiketli gölge, 'ana' kol, son `yon_gun` 5 gün, yön başına n / ort / acik); `KalCep.yon_kat`; `masa._secim_giris` kapalı
  yönde boy çarpanını rk'ye katar (`yon_kapali_kat` 0,25 -> en küçük emir; iz `yon_k`). Sağlık `kal_cep.yon` yalnız GÖSTERİM.
  Test `tests/test_5ara_yon_anahtari.py` (19); 108 dosya 2331 test geçti.
- Canlı veride açmadan önce bakıldı: seçili kümede 5 günlük anahtar 2–3 Ara'da "long AÇIK, short KAPALI" diyordu (çöküşün hemen öncesi).
- Geriye dönük test, uygulamaya yakın (`yon_gt.py`): yalnız etiketli gölge n1301 (23 Kas–5 Ara), ileriye bakış yok (anahtar t anında KAPANMIŞ
  gölgelerden, 6 saatte bir), kapalı yön ×0,25. Toplam puan (long + short), anahtarsız **+357**:
  pencere 1 g +16 · 2 g +241 · 3 g +40 · **5 g −355** · 7 g +5. Her pencerede anahtarsızdan KÖTÜ.
  5 g ayrıntı: 30 Kas long +201 (anahtar yarı kapalı) · 2–4 Ara short +139 / +147 / +295 (short anahtarı kapalı) · 4 Ara long −309 (long açık).
  -> Anahtar geçmiş 5 günü kovalıyor; kopyalanan kümede yön getirisi günden güne işaret değiştiriyor (kalıcılık yok), anahtar her dönüşte ters kalıyor.
- 22:20 / 22:35'teki olumlu tablo YANILTICIYDI: bütün gölge trader'ları (60 bin), günlük ortalama, long hep eksi. Kopyalanan küme farklı
  davranıyor (12 günde long −315, short +672 puan; günlük işaret değişken) ve yalnız 12 günlük etiketli veri var.
- Karar: `yon_aktif` KAPALI kalır. Yön anahtarı, "yalnız short" ve BTC yön süzgeci yeniden önerilmez (yeni ve uzun veri çıkmadıkça).
  Yöntem dersi: kural önerisi, kuralın uygulanacağı kümede ve ileriye bakışsız sınanmadan kullanıcıya "yazayım mı" diye sunulmaz.

## 5 Ara 22:50 — Genel kontrol (gün sonu; iki araç koştu)

- Para: spot zincir 3,0891 SOL ↔ defter fark −0,0008 SOL; kaldıraç HL 231,31 $ ↔ defter fark +0,05 $; 8 pozisyon borsayla birebir;
  **yedek stop 8/8**. Motor 21:58'den beri ayakta, ERROR 0, Telegram son gönderim 22:10. Spot açık 1 (HYPE x0,93), gece spot kapanış yok.
- Gün: kaldıraç son 24 sa 40 kapanış −20,17 $ (gerçek dönem n318 −14,16 $). Son 7 gün çıkışlar: stop n31 −64,30 · süreli stop n12 −23,56 ·
  trader kapattı n55 +13,11 · süreli kâr n16 +16,32 · zirve n9 +18,55 · trader azalttı n17 +9,75.
- Bugünkü değişikliklerin izi: yedek stop çalışıyor (WLD stopla kapandı, emri iptal edildi; yetim emir 0); yasak eşiği 6 $ -> 6 trader
  geri geldi, henüz onlardan açılan işlem yok; kapatma kayması %2'nin ilk canlı denemesi WLD (ConnectError sonrası bir sonraki turda doldu).
- DÜZELTME (21:27 notu): "çekirdek anahtarı kapalıyken pozisyon sınırı 9" YANLIŞTI — canlı ayarda `cekirdek_poz_kat_kapali` 1,0, sınır 15
  (sağlık `poz_siniri` 15); kapalı anahtarın tek etkisi net yön sınırı 4.
- Uyarılar (sorun değil / bilinen): 21:58 yeniden başlatmada motor 40 sn'de kapanmadı, gözetmen sonlandırdı — bekleyen iş parçacığı salt okunur
  `kal_secim` hesabıydı (1649 başlatmada 15. kez); mutabakat sonrasında tam. Aday izleyici (rpc2 WS) gidip geliyor; denetim turu kaçanları
  işliyor. Düşüş çarpanı devrede (zirveden −%13) -> yeni kaldıraç boyu ×0,5. Devre kesici DURDUR (bağlı değil, kullanıcı kararı).
- Gözlem (kural değişmedi): STRK #371595 — trader %69 daha azalttı, bizim parça 8,7 $ (< borsanın 10 $ en küçük emri) olduğu için
  birikiyor (`bek_az` 0,69); pozisyon trader'ınkinden büyük duruyor, stop + yedek stop koruyor. Yarım boyda (≈ 29 $ pozisyon) bu durum
  daha sık olur: ilk azaltmadan sonra kalan 10–20 $, sonraki azaltmalar aynalanamıyor.

## 5 Ara 23:20 — Spot onay cebi denetimi (kullanıcı: "onay yaşı bilinen ne demek, bu sistemi bir daha kontrol et"); KURAL DEĞİŞMEDİ

- `onay_yasi_bilinen`: onay cebi adayı (trader puanı ≥ 70) ama tokenin havuz yaşı BİLİNİYOR -> girilmez (1 Ara 22:00 kuralı; kenar yalnız
  yaşı bilinmeyen taze tokende ölçülmüştü). 1 Ara 22:00'den beri 403 ret.
- Kural hâlâ doğru: reddedilenlerin gölgesi 'kopya' n103 / 66 token ort −%2,4, medyan −%9,1, en iyi 3 token hariç −%10,2 (yarılar +2,9 / −7,6);
  'kopyab' n223 / 181 token ort −%6,1, medyan −%21,7, kazanan %33.
- Onay cebi 1 Ara'dan beri HİÇ işlem açmadı (kapanan 0, açık 0; `onay_fark` reddi de 0). Arıza değil: yaşı bilinmeyen taze tokende bizim
  teklifimiz hep fiyat bandının üstünde kalıyor -> adaylar kaçan cebine gidiyor (17 işlem, net +0,2430 SOL) ya da `bant_ust` ile reddediliyor (20).
  4 Ara'da onay boyunu 5,4'e çıkarmak bu yüzden fiilen etkisiz.
- Gözlem (küçük n, kural değişmedi): `bant_ust` ile reddedilen 18 gölge ('kopyab') ort +%36,1, medyan +%46,8, kazanan %67, yarılar +39,2 / +33,0;
  en iyi 3 token hariç +%4,6 (16 token). Bunlar kaçan cebinin süre (20 sn) / fark tavanını aşanlar; n ≥ 40 olunca yeniden bakılır.

## 5 Ara 23:45 — Genel değerlendirme (kullanıcı: "doğru yolda mıyız, kâr etmesi gerekiyor mu, ne değişmeli"); KURAL DEĞİŞMEDİ

`genel.py` (scratchpad), `kontrol_risk.py`, `olcum_red_firsat.py` (14 g).
- Gerçek dönem (15 Kas 20:53+, 21 gün, 427 kopya işlem):
  SPOT n109 net −0,0742 SOL · gün kümeli GA[−0,63, +0,50] · kazanan %40 · işlem başı −%2,0 · en iyi 3 hariç −0,39 SOL · PSR %26.
  KALDIRAÇ n318 net −14,16 $ · GA[−61, +32] · kazanan %57 · işlem başı %0,0 · en iyi 3 hariç −31,1 $ · ücret 4,82 $ · PSR %50.
  İki masada da kanıt KANIT_YOK. Dolar: ≈ 472,6 $ -> ≈ 413,7 $ (−59 $: SOL fiyatı ≈ −45, kaldıraç −14, spot işlemleri ≈ −4).
- Spot kırılım: kaynak akis n32 +0,0854 SOL (GA sıfırı kapsıyor) · zincir-ws n73 −0,0753 (en iyi 3 hariç −0,38) · zincir-pump n4 −0,0844.
  Çıkış: zirve n12 +0,597 · süreli kâr n17 +0,192 · trader sattı n43 −0,139 · süreli stop n20 −0,438 · stop n11 −0,282.
  Cepler (tam_kontrol): kaçan n17 +0,2430 (Cooked +0,1695 hariç +0,07) · koşucu n9 −0,0754 · seçim n6 −0,0895 · çekirdek / koşucu anahtarı kapalı.
- Spot gölge, 14 g, gerçek teklifle "trader'la gir, trader'la çık": bütün büyük alımlar n4151 / 1444 token ort −%6,4 GA[−8,5, −3,8];
  her ret nedeni kümesi eksi (süzgeçler doğru eliyor), açılanlar n29 −%10,1. Tek artı kol: 'dip3' (geri çekilmede gir, OKUNAN fiyat)
  n7932 +%8,75 GA[+6,4, +11,1], iki yarı artı — ama gerçek teklifli ikizi 'dipq' n112 +%10,9, GA[−10,5, +30,7], en iyi 3 hariç −%3,1 (kararsız).
- Kaldıraç gölge, 14 g, seçili sinyaller: 'ana' n637 +%0,12 GA[−0,30, +0,62] · 'canli' −%0,25 · 'ayna_saf' (trader'ın kendi çıkışı) −%1,70
  GA[−2,91, −0,89]. Kârda trader 44 / 95.
- Hüküm: iki masada da gösterilmiş kenar yok; beklenti ≈ sıfır, masraf sonrası hafif eksi. Sistem batırmıyor (süzgeç + çıkışlar ham kopyanın
  −%6'sını sıfıra yaklaştırıyor) ama "kâr etmesi gerekir" denecek kanıt da yok. Kazandıran parçalar küçük ve az sayıda işleme bağlı.
- Öneriler (uygulanmadı): (1) kanıt çıkana kadar boyu sabit ve küçük tut — bugünkü dolar zararının çoğu boy zamanlaması; (2) spotta 'dipq'
  (geri çekilmede gerçek teklifle giriş) gölge örneğini büyüt, n ≥ 400 olunca karar; (3) kaldıraçta yeni seçim / yön kuralı arama (36 + 5
  varyant geçmedi), mevcut haliyle en küçük riskle veri topla; (4) karar ölçüsü gerçek sonuç + gerçek teklifli gölge, okunan fiyat kolları değil.

## 5 Ara 23:25 — Geri çekilmede giriş ('dipq') ölçümü genişletildi (yalnız gölge); kullanıcının boy tercihi

- Kullanıcı (genel değerlendirmeye yanıt): "Parayı küçültme, riski azaltma harici geliştirmeleri yapabiliriz. Küçük boy yarım boy bu tür
  şeyleri sevmiyorum, sabit ve orantılı işlem açmaya devam etsin." -> boy küçültme / "en küçük boyla" tasarımları önerilmez; belleğe yazıldı.
- 'dipq' (dip3'ün GERÇEK Jupiter teklifli ikizi) yalnız kural büyüklüğündeki gölgede açılıyordu (alım ≥ 3000 $, likidite ≥ 30.000 $): 14 günde n112.
  Gerçek işlemlerimiz ise küçük alımlı / düşük likiditeli taze tokenlerde. Yeni ayar `lab_spot.dipq_min_usd` / `dipq_min_lik` (varsayılan −1 =
  kural eşiği); `settings.json`: 100 $ / 0 -> okunan fiyatlı 'dip3' ile aynı küme (14 günde ≈ 7.900 tetik ≈ saatte 24 teklif).
  Kod `spot/lab._dipq_uygun`; test `test_v3_dipq.py` (+2); 108 dosya 2333 test geçti. Motor 23:15'te yeniden başladı.
- Canlı: ilk dakikalarda `dipq_acildi` 3 (önce günde ≈ 8); Jupiter 429 yok.
- Karar ölçütü (önceden yazıldı): 'büyük al·dipq' n ≥ 400 / ≥ 150 token olunca `olcum_red_firsat.py` ile bakılır; ort > 0, en iyi 3 token hariç > 0
  ve iki yarı da > 0 ise geri çekilmede giriş gerçek masaya NORMAL boyla önerilir; değilse fikir kapanır. Teklif 0,05 SOL ile alınıyor
  (`lab_spot.kopya_sol`), gerçek boy ≈ 0,16 SOL: ince havuzda fiyat etkisi biraz düşük ölçülür — yorumda dikkate alınacak.
- AÇIK SORU (kullanıcıya soruldu): sistemdeki otomatik küçültücüler "sabit ve orantılı" tercihiyle çelişiyor — düşüş çarpanı (zirveden −%10
  sonrası yeni kaldıraç boyu ×0,5; şu an DEVREDE), büyük hesaplı trader ×0,5. Kaldırmak riski artırır; kendiliğinden değiştirilmedi.

## 5 Ara 23:35 — Otomatik boy küçültücüler kapatıldı (kullanıcı: "Evet, kapat")

- `risk.dusus_carpan` 0,5 -> 1,0 (düşüş çarpanı etkisiz; `dusus_pct` %10 ve sağlıktaki "dusus_etkin" gösterimi durur, boyu değiştirmez).
- `kaldirac.buyuk_hesap_kat` 0,5 -> 1,0 (hesabı ≥ 100.000 $ trader'ın işlemi de tam boy).
- Yalnız ayar (`settings.json`), kod değişmedi. Etki: kaldıraç hesabı zirvesinden −%12,5'te; yeni kaldıraç boyu ×0,5 -> ×1,0
  (teminat ≈ 7 $ -> ≈ 14–15 $, 4x'te pozisyon ≈ 58 $). Karne önbelleği 300 sn: en geç 5 dk içinde geçerli.
- Gerekçe: kullanıcının tercihi sabit ve kasaya orantılı boy (bellek `boy-kucultme-onerme`). Risk artışı kullanıcıya söylendi.
- Dokunulmayan diğer boy çarpanları (soruldu): `risk.zayif_carpan` 0,25 (kanıt düzeyi 'zayıf'a düşerse; şu an 'pilot' ×1,0),
  `boyut.deneme_kat` 0,5 (deneme koltuğundaki trader), `risk.pilot_carpan` 0,5 (spot çekirdek; anahtarı kapalı), `secim_guclu_kat` 1,25
  (güçlü trader büyütme), spot cep `kat` 0,5.
- Geri alma: iki anahtarı 0,5'e yazmak.
- 23:45 ek: "zayıf düzey ×0,25 ve deneme ×0,5 de tam boya çekilsin mi?" sorusuna kullanıcı önce "Evet" dedi, hemen kesip düzeltti:
  "Hayır trader kalitesine göre işlem boyutu dursun." -> `risk.zayif_carpan` 0,25, `boyut.deneme_kat` 0,5, `secim_guclu_kat` 1,25 DEĞİŞMEDİ.
  Kural: trader kalitesine bağlı boy farkı kalır; kaldırılan yalnız hesap düşüşüne ve trader hesap büyüklüğüne bağlı küçültmeydi.

## 6 Ara 00:10 — Gece kontrolü + KÖR NOKTA denetimi (kullanıcı: "kontrol aracı hep aynı şeyleri kontrol ediyor, başka detayları kaçırıyor mudur")

- İki araç temiz: spot zincir 3,1660 SOL fark −0,0008; kaldıraç HL 231,58 $ fark +0,07 $; 9 pozisyon borsayla aynı, yedek stop 9/9; motor 23:15'ten
  beri ayakta, ERROR 0, Telegram 23:49. Spot 23:06'da GMkA… +%45,6 (+0,0768 SOL, kaçan cebi) -> spot gerçek dönem neti −0,0742 -> **+0,0026 SOL**.
  Kaldıraç boy çarpanı ×1,0 (düşüş çarpanı kapalı). Devre kesici: günlük kural gece yarısı sıfırlandı, haftalık DURDUR sürüyor (bağlı değil).
- Kullanıcının sorusu doğru: 5 Ara'da bulunan şeylerin hiçbiri iki araçta bayrak değildi (onay cebi 0 işlem, STRK takılı azaltma, boy zamanlaması,
  'ana' gölgenin iyimserliği, LIT tasfiyesinin 'stop' diye görünmesi, yasak payının sıçraması). Araçlar tesisatı (mutabakat, süreklilik) ve sabit
  kırılımları denetliyor; "hiç olmayan şeyi" ve "ölçünün kendisini" denetlemiyordu.
- YENİ ARAÇ `araclar/kor_nokta.py` (salt okunur, ~1 dk): 8 bölüm. İlk koşu bayrakları: onay cebi açık ama 0 işlem · STRK #371595 trader %69 azalttı,
  parça 8,7 $ < 10 $ · kaldıraç sonucunun −21,37 $'ı boy zamanlaması (eşit boyla +7,21 $) · spotta TERSİ: gerçek +0,003 SOL, eşit boyla −0,169 SOL
  (büyük boy kazananlara denk geldi) · 'ana' kolu gerçeği 0,57 puan iyimser gösteriyor (n142; 'canli' farkı −0,07) · LIT 'stop' = borsa tasfiyesi ·
  spot neti tek işleme bağlı (cooked +0,170 çıkınca −0,167 SOL) · kaldıraç hunisinde `trader_engelli` payı %4,2 -> %26,2 (eşik 6 $ ile giderildi).
- `CLAUDE.md` "Sistemi kontrol et" listesine ve `araclar/README.md`'ye eklendi. Kural: her kontrolde "araçların görmediği ne olabilir" sorulur,
  bulunan kör nokta bu araca eklenir. Motor kodu değişmedi (yeniden başlatma yok).

## 6 Ara 00:27 — Dört geliştirme (kullanıcı: "dördüne başla") + panel açıklaması düzeltmesi; bağımsız denetim başlatıldı

1. **Panel açıklaması** (kullanıcı ekran görüntüsü: "3000 dolardan büyük diyor ama 120 $'lık almış"): `islem_detay.py` kaçan / onay / likidite
   ceplerini tanımıyordu, büyük alım kuralının koşullarını yazıyordu (28 Kas'taki hatanın 1–2 Ara'da eklenen ceplerde tekrarı). Üç cebin kendi
   giriş nedeni yazılıyor; bu ceplerde alım büyüklüğü / likidite şartı yok. (O işlem: tontheneko 120 $ alım, kaçan cebi, 3 dk'da −%49,5 /
   −0,0856 SOL; stop −%40 ama satış x0,505'te doldu — taze tokende hızlı düşüş.)
2. **Tasfiye etiketi** (`kaldirac/masa.py` `_borsa_kapanis` + `_kapat_ic`): borsa dolumlarının çoğu "Liquidated…" ise çıkış nedeni `likidasyon`
   (kâr / zarar yine gerçek dolum fiyatından). Önceden 'stop' (ya da 'borsa_stop') yazılıyordu. Geçmiş LIT kaydı değiştirilmedi.
3. **Gölge teklif boyu**: `lab_spot.kopya_sol` 0,05 -> 0,17 SOL (gerçek spot boyu ≈ kasa × %5,4). 'kopya' / 'kopyab' / 'dipq' kollarının fiyat
   etkisi artık gerçek boyla ölçülür; 6 Ara 00:30 öncesi ve sonrası bu kollarda küçük bir süreksizlik olur (ince havuzda sonuç biraz kötüleşir).
4. **Stop gecikmesi** (`kaldirac/masa.py` `izle` -> `_tara` + `_tara_poz`): (a) pozisyon taraması bakım işlerinden (belirsiz çözümü, başıboş emir,
   yedek stop turu — hepsi borsaya HTTP) ÖNCE koşar; (b) pozisyonlar EŞZAMANLI işlenir (asyncio.gather): birinin kapatma emri beklerken
   ötekilerin stopu gecikmez. Ölçüm: `kal_masa` turu 5 sn hedefli; 5 Ara'da 262 tur uzun sürdü (ort 22,6 sn, en uzun 110,9 sn), 4 Ara 174 (maks 132,5).
   Pozisyon başı kapanış kilidi ve artan nonce korunuyor. Davranış kuralı değişmedi.
5. **'ana' gölge ↔ gerçek farkı — DÜZELTME**: 5 Ara'da "'ana' kolu gerçeği tutmuyor (+0,57 puan), 'canli' tutuyor" demiştim; YANLIŞ. O kıyas
   2 Ara 13:12 öncesi hatalı ikizlerle (gölge 2x açılmış, stopu gevşek) kirliydi — bellekte yazılı tuzak. Temiz kümede (2 Ara 13:12 sonrası
   açılan, n81; `ana_fark.py`): 'ana' +%0,22 ↔ gerçek −%0,09, fark +0,31 puan = toplam 25,1 puanın 22,2'si TEK işlem (FARTCOIN #364341: biz
   zirveden +%5,4'te çıktık, gölge eşiğin kıyısında kalıp +%27,5'e taşıdı). O işlem hariç fark **+0,04 puan**: 'ana' gerçeğin doğru ikizi.
   Çıkış nedeni eşleşmeleri: stop -> stop n19 −7,79 ↔ −7,82 · trader_kapatti n28 +1,19 ↔ +1,23 · giriş fiyatı farkı −%0,003.
   'canli' ise tutmuyor (n70, fark −0,46; eski kural). -> Cep anahtarları doğru kola ('ana') bağlı; kol değiştirilmedi.
   `kor_nokta.py` bölüm 4 temiz kümeye çekildi ve "en büyük tek fark hariç" eklendi (yanlış bayrak kalktı).
- Test: `test_5ara_borsa_stop.py` (+1 tasfiye), `test_10kas_gercek.py` (+1); 108 dosya 2335 test geçti.
- BAĞIMSIZ DENETİM (kullanıcı: "sürekli üst üste ekledik, bir şeyler karışmış olabilir mi; sen ve Gemini sıfırdan baksa?"): bu konuşmanın
  çıkarımları verilmeden, salt okunur bir alt denetçi başlatıldı (katmanların etkileşimi, tek yönlü ölçüm, emir güvenliği, araçların
  göremediği yerler). Raporu gelince değerlendirilecek. Gemini için kullanıcı aynı soruları kendisi sorabilir (kod dışarı gönderilmedi).

## 6 Ara 00:40 — Bağımsız denetim (sıfırdan, bu konuşmanın çıkarımları verilmeden) — 13 bulgu, doğrulama ve yapılanlar

Denetçi salt okunur çalıştı (rapor sohbette). Genel hükmü: emir tesisatı sağlam; karışıklık KURAL KATMANLARINDA (bir sınır başka kümeyi sayıyor,
belgedeki rakam başka kuralın altında eziliyor, "kanıta bağlı boy" fiilen çalışmıyor, bütçeler kazandıkça genişliyor); değerlendirme KISMEN tek
yönlü (karar verilen gölge kümesi işlem yapılandan geniş; benim kör nokta aracımdaki kırpma tek yönlüydü; aktif çıkış seçildiği veride yargılandı).
Doğrulama (`denetim_olc.py`) ve karar:
- **DOĞRU, DÜZELTİLDİ (ölçüm / belge; kural değişmedi):**
  · `kor_nokta.py` bölüm 4: "en büyük tek fark hariç" yalnız gölgenin en iyimser ucunu atıyordu (benim hatam). Artık ham fark ± standart hata
    başta, uçlar iki yandan. 'ana' ↔ gerçek: **+0,31 ± 0,29 puan** (n81) -> 00:27'de yazdığım "'ana' gerçeğin doğru ikizi" hükmü de FAZLAYDI;
    doğrusu: fark sıfırdan ayırt edilemiyor, ne "doğru ikiz" ne "iyimser" denebilir. Çıkışların 14 / 71'i gölgede farklı nedenle kapanıyor
    (gölge 30 sn'de, canlı 5 sn'de bir fiyata bakıyor).
  · `DEVIR_NOTLARI.md`: kanıta bağlı boy tablosunun fiilen etkisiz olduğu; onay cebinin ölü, kaçan cebinin çalışan cep olduğu ve boyların %5,4;
    kaldıraçta 4x, etkin stopun %15 değil trader kaldıracına göre %6–15 olduğu; net yön sınırının listeyi saymadığı; flip'in kopyalanmadığı yazıldı.
- **DOĞRU, KURAL DEĞİŞMEDİ (ölçüm destek vermedi ya da kullanıcı kararı):**
  · Net yön sınırı liste cebini saymıyor (`masa.py` S = yalnız `secim`): şu an seçim net +4, liste dahil +6. Liste dahil saysaydık son 10 günde
    10 işlem atlanırdı; kapanan 7'sinin neti **+2,91 $** -> kısıtlamanın kazandırdığına kanıt yok. Dokunulmadı.
  · Seçili trader yön değiştirince yeni yön açılmıyor: flip gölgeleri n84 **+%0,10 ± 0,86** -> açmanın kazandırdığına kanıt yok. Dokunulmadı.
  · Spot yasak eşiği 0,03 SOL boyla ölçeklenmemiş: yasaklı 5 trader'ın engelden sonraki gölgesi n6 **−%6,1** (medyan −%14,4) -> gevşetmeye
    kanıt yok. Dokunulmadı (kaldıraçtakinin tersine).
  · Aktif çıkış kuralı seçildiği veride yargılandı; sonraki veride (eşli n275) 'ana' − 'canli' −0,19 ± 0,42 puan: üstünlük doğrulanmıyor ama
    aleyhine de kanıt yok. Kural "kanıtlı" diye anılmayacak.
  · "Kanıta bağlı boy" iki masada etkisiz: kullanıcının bilinçli kararı (5 Ara); belgeler düzeltildi.
- **ADAY (kullanıcıya soruldu):**
  · Kaçan cebi fark tavanı %300; gölge 3 katın üstünü fiyatlayamıyor. Gerçek 19 işlem giriş farkına göre: ≤ %30 n12 +0,066 SOL · %30–100 n5
    +0,200 (Cooked dahil) · **> %100 n2 −0,032 SOL (ikisi de zarar, −%42 / −%67)**. n2 kanıt değil; gerekçe "ölçemediğimiz aralıkta işlem açmamak".
  · Cep bütçeleri "başlangıçtan beri net" ölçüyor: kaçan +0,23'te iken durmadan 0,33 SOL geri verebilir; tek stop ≈ 0,083 SOL.
  · Etkin stopa fiyat cinsinden alt taban (ör. en az %8) — yalnız gölgede ölçülecek fikir; 4x'te %6 stop gürültü mesafesi olabilir.
- **Küçük, bilinen açık:** liste cebi kısmi dolum mutabakatının dışında (`motor.py` `if not dj.get("secim")`); boy ≈ 11 $, etkisi küçük.
- Neon (Gemini) sıfırdan denetimi ayrıca koşuyor (`veri/dis_goz/sorular_20261206_sifirdan_denetim.md`, 2 tur); raporu gelince doğrulanacak.

## 6 Ara 00:42 — Kaçan cebi fark tavanı %300 -> %100 (kullanıcı: "Evet, %100 yap")

- `cep.kacan_maks_fark_pct` 300 -> 100 (`settings.json`; kod değişmedi, motor sıcak yükledi). Bizim teklifimiz trader'ın fiyatının %100'ünden
  fazla üstündeyse kaçan cebi girmez (karar `bant_ust` olarak kalır).
- Gerekçe: gölge 3 katın üstünü fiyatlayamıyor -> o aralık ölçülmeden işlem açılıyordu (bağımsız denetim bulgusu 8). Gerçek 19 işlem: ≤ %30
  n12 +0,066 SOL · %30–100 n5 +0,200 · > %100 n2 −0,032 (−%42, −%67). n2 kanıt DEĞİL; karar "ölçülmeyen yerde açma" ilkesine dayanıyor.
- Boy değişmedi (%5,4). Geri alma: anahtarı 300'e yazmak. İzleme: `bant_ust` ile reddedilenlerin 'kopyab' gölgesi (şu an n18 +%36, küçük).

## 6 Ara 00:57 — Neon (Gemini) sıfırdan dış denetimi: doğrulama ve düzeltmeler (ilk tur)

Paket `veri/dis_goz/derin_20261206_0032` (cevap_001_004.md, cevap_005_008.md; 2 tur, ~94 bin karakter). Genel hükmü: iki soruya da EVET.
Bağımsız Claude denetçisi emir tesisatını sağlam bulmuştu; Neon orada iki KRİTİK hata buldu, ikisi de doğru çıktı.
- **DOĞRU, DÜZELTİLDİ (gerçek para güvenliği; `kaldirac/masa.py`):**
  1. **Yedek stop en gerektiği anda iptal ediliyordu (benim 5 Ara hatam).** `_borsa_stop_bak`: yazılım kapatması dolmayınca satıra `kapat_bekle`
     yazılır; tur bunu "uygun değil" sayıp mevcut yedek stopu İPTAL ediyordu. Testle yeniden üretildi (KeyError: emir silinmiş). Artık
     `kapat_bekle` yalnız YENİ emir koymayı erteler; mevcut emir kalır.
  2. **Tasfiye sanılıp −%100 yazma.** Tur fiyatı tasfiye düzeyinde görüp `likide_px` ile kapatırken pozisyon borsada yoksa gerçek dolumlar
     okunmadan teminatın tamamı zarar yazılıyordu; yedek stop pozisyonu daha iyi fiyattan kapatmış olabilir. Artık önce borsa dolumu okunur
     (dolum tasfiye değilse neden `borsa_stop`); dolum okunamazsa eski davranış.
  3. **Aktif çıkış `secim_maks_saat` 48'i 168'e çeviriyordu** (`_kural_p`: `Ka` genel kuraldan türüyor). Veride 28 Kas'tan beri 143 seçim
     işleminde 48 sa'i aşan 0 (süreli stop / kâr 48. saatte kapatıyor) -> gizli hata; `maks_saat=Kp.maks_saat` eklendi.
  4. **Ters sinyalde eski pozisyon kapanıp yenisi açılmayabiliyordu.** Veride 6 dönüşün 2'sinde (ZEC #351387, LIT #357999) kapanıştan sonra
     60 sn içinde yeni pozisyon yok. `_giris_on_kontrol` (durdurma, trader arası, geç sinyal, fiyat, bant, trader başı sınır) artık pozisyon
     kapatılmadan ÖNCE koşar; biri reddederse dönüş yapılmaz.
  Test: `test_5ara_borsa_stop.py` (+2: 9c, 9d); 108 dosya 2337 test geçti.
- **DOĞRU, kullanıcıya DÜZELTME borcum:** `boyut.deneme_kat` 0,5 kaldıraçta ÖLÜ (`kasa.tutar`: `oran` verilince `carpan` kullanılmıyor; seçim ve
  liste girişleri trader'ı "oda" diye gönderiyor). 5 Ara 23:45'te "deneme koltuğundaki trader yarım boyla kopyalanıyor" demiştim; kaldıraçta
  YANLIŞ. Kaldıraçta trader kalitesine bağlı tek boy farkı `secim_guclu_kat` ×1,25.
- **KISMEN / YORUM FARKI:** `secim.py turlar()` eklemede giriş fiyatını güncellemiyor (ilk dolum fiyatı `p0`). Neon bunu seçim ölçüsünün
  hatası sayıyor; biz eklemeleri kopyalamadığımız için (seçimde boy sabit) "ilk girişten çıkışa" ölçmek kopyanın alacağı sonuca daha yakın.
  Çıkış ortalamasının eklenen boyla ağırlıklanması ise gerçek bir sapma; ölçülmedi.
- **HENÜZ DOĞRULANMADI (sıradaki tur; hiçbiri uygulanmadı):** spot — DexScreener boş yanıtı olgun tokeni "yaşsız" sayıp kaçan cebine sokabilir;
  `satis_teyit` yalnız kural büyüklüğünde çalışıyor (yeni genişlettiğim dipq ölçümü çıkışta iyimser olabilir; Neon'un rakamı 7 g dip3 +%7,9 ↔
  dipq −%6,9); onay'ın ret kodu seçim / koşucu ceplerine düşüşü kesiyor; `gercek` süzgeci eksik iki sorgu; puanı None trader çekirdek süzgecinden
  geçiyor. Kaldıraç — liste cebi kanıt karnesine karışıyor; `acik_emir_iptal` yedek stopu da iptal eder (tur yeniden koyar); `_borsa_kapanis`
  yön süzmüyor; kısmi azaltmada üç açık; `kasa.tutar` askıda çift sayım; bant bütçesi açık zararı saymıyor; `_patlama` erken sayıyor.
  Ölçüm — 2 Ara öncesi bozuk ikizler `bekci.alfa_karnesi` ve üç `olcum_*` aracında duruyor; `kesitler.md` bugünkü seçimle geçmişi ölçüyor;
  ölçüm araçları yalnız kapanmış gölgeye bakıyor. Kontrol araçları — yedek stopun fiyat / miktar / yön doğruluğu, açık zarar ve toplam
  maruziyet, spot stop aşımı, `log.info` ile yazılan kritik hatalar görünmüyor.

## 6 Ara 01:31 — Neon denetimi, ikinci tur (kullanıcı: "Evet ne gerekiyorsa yap"): doğrulanıp düzeltilenler

**Spot**
- **"Yaşı bilinmeyen = taze token" varsayımı (KANITLI, düzeltildi).** `fiyat.ozellik` yaşı yalnız son 2 dk'da başarılı DexScreener kaydı varsa
  veriyordu; sorgu BAŞARISIZ olunca (zaman aşımı / 429) olgun token de yaşsız görünüp onay -> kaçan yolundan tam boy alınabilirdi. Artık
  `fiyat._dex_iz` her sorgunun başarı izini tutar, `ozellik` `dex_ok` verir; `dex_ok` False iken onay `onay_veri_yok` ile reddeder, kaçan girmez.
  İz hiç yoksa (son 2 dk'da sorgu yapılmamış) eski davranış sürer — `oz.dex_ok` gölge ve işlem kaydına yazıldığı için bu payın büyüklüğü
  birkaç günde ölçülecek.
- **Gölge satış teyidi (KANITLI, düzeltildi; ölçüm).** Sahte fiyat sıçramasını kesen satış teklifi teyidi yalnız kural büyüklüğündeki gölgede
  (alım ≥ 3000 $, likidite ≥ 30 bin $) çalışıyordu; cep işlemlerinin ve 5 Ara'da genişlettiğim 'dipq' ölçümünün gölgeleri çıkışta yukarı yanlıydı.
  Yeni ayar `lab_spot.satis_teyit_genis` (varsayılan kapalı; canlıda AÇIK): gerçek teklifli kolu (kopya / kopyab / dipq) açık her gölgede teyit.
  **'dipq' karar ölçütü güncellendi:** yalnız 6 Ara 01:31 SONRASI açılan gölgeler sayılır (öncesi 0,05 SOL teklifli ve teyitsiz). Neon'un paketten
  rakamı: 7 g 'dip3' (okunan fiyat) n5892 +%7,9 ↔ 'dipq' (gerçek teklif) n244 −%6,9 -> geri çekilmede giriş fikri büyük olasılıkla serap.
- `spot/cep.py`: `secim_trader_maks` ve `_genc_acik` sorgularına mod (`gercek`) süzgeci (seçim cebi kapalı; uykuda hata).
- GERİ ALINDI: "puanı None trader `kopya_min_puan` süzgecinden geçmesin" — `test_10kas.py` bunu bilinçli tasarım olarak sınıyor (yeni trader
  geçer); çekirdek kapalı, kural değişikliği sayılır -> dokunulmadı, kullanıcı kararı.

**Kaldıraç**
- `risk.karne`: liste cebi öteki cepler gibi kanıt karnesinin DIŞINDA (unutulmuştu; n318 -> seçim işlemleri).
- `motor.kal_dolum_mutabakat`: liste cebi de kapsanır (trader'ın kaçırılan azaltması).
- `_borsa_kapanis`: kapanış dolumu pozisyonun kendi yönünü taşımalı; pencere açılıştan 5 sn değil 1 sn önce (ters dönüşte önceki kapanış okunmaz).
- `_azalt_coz`: belirsiz azaltma hesapta bulunup kalan sıfıra inerse pozisyon KAPANIR (önceden kalan 0'lı 'acik' hayalet satır); bekleyen
  azaltma üstüne yazılmaz, birleşir. `_azalt_kilit` budaması kilitli olanı silmez.
- `belirsiz_coz` + `borsa.acik_emir_iptal(haric_oid)`: aynı coindeki açık pozisyonun yedek stopu iptal edilmez; bir coindeki iptal hatası
  yalnız o coini sonraki tura bırakır.
- `kal_cep` bant bütçesi açık zararı da sayar (liste cebi gibi).
- 00:57 turundakiler: yedek stopun `kapat_bekle`'de iptali, tasfiye sanılıp −%100 yazma, `maks_saat` 168, ters dönüş ön denetimi.

**Araç**
- `kor_nokta.py` bölüm 9 (AÇIK RİSK): pozisyon değeri / kasa, teminat, açık kâr-zarar, net yön (seçim ↔ liste dahil), net dolar yönü, yedek
  stopun doğru yönde / tasfiyeden önce / yeterli boyda olup olmadığı, bütün stoplar çalışırsa kayıp. İlk koşu: 10 pozisyon, 208 $ (kasanın
  0,89 katı), net yön seçim +2 / liste dahil +4, bütün stoplar çalışırsa ≈ −28,5 $ (kasanın %12,1'i).
- Test: `tests/test_6ara_neon.py` (20), `test_5ara_borsa_stop.py` (26), `test_28kas_lab_olcum.py` (+4); **109 dosya 2361 test geçti.**

**Neon listesinden KALAN (uygulanmadı; sıradaki iş ya da kullanıcı kararı)**
- Kural / davranış: `_patlama` freninin reddedilen sinyalleri de sayması (iki masa); `boy_sisme` tavanının 1x coinleri eleyip 4x'i geçirmesi;
  `boyut.deneme_kat` kaldıraçta ölü; onay'ın ret kodunun seçim / koşucuya düşüşü kesmesi (ikisi de kapalı); `kasa.tutar` askıda çift sayım
  (yalnız liste cebinde, doğrulanmadı); yeniden başlatmada 'aciliyor' satırının 3–4 dk korumasız kalması.
- Ölçüm: 2 Ara öncesi bozuk ikizler `bekci.alfa_karnesi`, `olcum_kural_denetim.py`, `olcum_capraz.py`, `olcum_istatistik.py` içinde; dış göz
  paketindeki `kesitler.md` bugünkü seçimle geçmişi ölçüyor (sızıntı); ölçüm araçları yalnız kapanmış gölgeye bakıyor;
  `olcum_kural_denetim.py` fonlama eşiğini koddan alıyor (canlı 0,0001, araç 0,0005).
- Belge: `DEVIR_NOTLARI` seçim penceresi 14 g diyor (canlı 30); Neon'un S7 listesi ayrıca işlenecek.

## 6 Ara 16:20 — Gündüz kontrolü (üç araç) + stop taraması gecikmesi düzeltmesi

- Para: spot zincir 3,0804 SOL fark −0,0008; kaldıraç HL **238,26 $** fark −0,02 $ (gece 231,6 $); 12 pozisyon borsayla aynı, **yedek stop 12/12
  borsadan doğrulandı**. Motor 01:31'den beri ayakta (14,7 sa), ERROR 0, Telegram 16:00.
- Gün: kaldıraç 10 kapanış **+6,74 $** (gerçek dönem n328 −7,41 $; dün −14,16 $). Spot 1 kapanış −0,0856 SOL (tontheneko, kaçan); dönem −0,083 SOL.
  Spotta 16 saattir açılış yok (olağan en uzun ara 12,2 sa; onay adayı 2, `onay_veri_yok` reddi 0 — yeni dex süzgeci engellemedi).
- Kör nokta: takılı durum yok · 'ana' ↔ gerçek +0,05 ± 0,31 puan (n90) · açık risk: 363 $ pozisyon (kasanın 1,53 katı), net yön seçim 0 /
  liste dahil +2, bütün stoplar çalışırsa ≈ −45 $ (kasanın %19'u) · bant cebi 3/3 dolu (`bant_dolu` 15 ret).
- **BULGU (benim 5 Ara hatam), DÜZELTİLDİ:** `kal_masa` turu 14,7 saatte 560 kez uzun sürdü (medyan 13,4 sn, en uzun 138,7 sn; 3 Ara'da 77).
  Neden: yedek stop turu (`_borsa_stop_bak`, dakikada bir) `izle`'nin içinde bekleniyordu; borsanın bilgi istekleri sıraya girdiği için ~13 sn
  sürüyor ve bir sonraki pozisyon taramasını o kadar geciktiriyordu. 6 Ara 00:27'de bakımı taramanın SONUNA almak yetmedi (bir sonraki tarama
  yine bekliyordu). Artık tur ayrı görevde (`_bs_guvenli`, aynı anda tek tur); tarama 5 sn düzenini korur. 109 dosya 2361 test geçti.
- Uyarılar: olay döngüsü kilidi 77 (çoğu 03:00–04:00; en uzun 1,5 sn), yavaş DB çağrıları (gölge taramaları), RAM boş 335 MB, son yedek 19,3 sa önce.
- 16:29 doğrulama: 16:15 yeniden başlatmasından sonraki 13 dakikada uzun `kal_masa` turu **0** (önce dakikada ≈ 1). Yedek stop turu ayrı görevde
  25–42 sn sürüyor (borsa bilgi kuyruğu), taramayı bekletmiyor. Açık 12, yedek stop kaydı 12.

## 6 Ara 19:25 — "Batıyoruz yine" (kullanıcı): inceleme; KURAL DEĞİŞMEDİ

- Hesap: bugün 12:56'da 244,62 $ -> 19:15'te **227,71 $** (−16,9 $; dün gecenin dibi 230,97 $'ın da altı). Gerçek dönem n333 net **−19,17 $**.
- 16:10'dan beri 5 kapanış −11,76 $: stop ×3 (STRK long −%6,3 · ADA short −%6,1 · ALGO short −%6,5; her biri ≈ −3,1…−3,8 $, 4x) + TRUMP süreli stop
  −2,40 $ + ZEC süreli kâr +1,29 $. Açık 11 pozisyon toplam −0,24 $; hepsinde yedek stop var. Stoplar eşiğin hemen yanında doldu (aşım yok):
  yürütme sorunu değil. Motor / mutabakat sağlam.
- 4x ÖNCESİ (15 Kas–4 Ara 18:39) n279 **+11,05 $**: kazanan %57, ort kazanç +0,68 $, ort kayıp −0,82 $, başabaş için gereken %55; işlem başı fiyat
  +%0,54; medyan tutuş 8,0 sa.
  4x SONRASI n40 **−30,43 $**: kazanan %48, ort kazanç +1,51 $, ort kayıp −2,81 $, başabaş için gereken **%65**; işlem başı fiyat −%1,64;
  medyan tutuş 2,7 sa (stoplar medyan 1,0 saatte). Çıkışlar: stop n12 −40,60 · süreli stop n6 −16,46 · zirve n4 +14,14 · trader kapattı n9 +5,47 ·
  trader azalttı n6 +3,62. long n22 −28,58 · short n18 −1,84. Aynı 40 işlem en çok 2x ile ≈ −17,4 $ (ölçek hesabı).
- Stoplar suçlu değil: stop olan işlemlerde trader'ın kendi çıkışı ('ayna_saf' n8) −%18,3 ↔ biz −%10,4; geniş stoplu 'canli' −%13,2 ↔ biz −%11,5;
  gölgelerin kârda biteni 1 / 8. Stop olan 18 işlemin 10'unda trader pozisyonu hâlâ açık (zararda taşıyor).
- Trader kaldıracına göre (28 Kas 17:00+ seçim n143): ≥5x (stop %6) n82 fiyat ort +%0,36 ama net −16,08 $ (stop 22, −50,05 $) · 3x (stop %10) n46
  fiyat −%1,45, net −20,45 $ · ≤2x n14 +1,52 $. Küçük n; kural çıkarılmadı.
- Hüküm: arıza yok. İşlem başı getiri sıfır / eksi, kazanma oranı %48–57 arasında oynuyor; 4x ve tam boyda her stop hesabın ≈ %1,5'i, başabaş
  için %65 kazanma gerekiyor. Boy / kaldıraç kararı kullanıcının (5 Ara: geri alma reddedildi, küçültme önerilmez) — yalnız rakam bildirildi.

## 6 Ara 20:10 — Akşam kontrolü (üç araç + ret/çıkış ölçümü; kullanıcı: "sistemi incele"); KURAL DEĞİŞMEDİ

- Para: spot zincir 2,9107 SOL fark −0,0008 · kaldıraç HL 228,99 $ fark +0,04 $; 10 pozisyon borsayla aynı, yedek stop 10/10. Motor 16:15'ten beri ayakta.
- 16:10'dan beri kaldıraç 6 kapanış −12,53 $ (gerçek dönem n334 −19,94 $). 19:25 incelemesinden sonra yeni: ALGO short stop −%6,6 (eşikte, aşım yok),
  VVV trader kapattı −%3,2. Açık 10 pozisyon toplam +1,97 $; bütün yedek stoplar çalışırsa ≈ −37,7 $ (kasanın %16,5'i).
- 3 ERROR + gaierror uyarıları = 19:40–19:47 internet / DNS kesintisi (hl_meta, hesap_mutabakat ConnectError); kod hatası değil, motor ayakta kaldı.
- `gec_sinyal` payı %0,4 -> %9,1 (n10, gece dağınık; ALGO 4 kez): HL yoklama boşluğu (`gec_ust`), alınış gecikmesi 0; küçük.
- Kopya yasağı: 3 kaldıraç trader'ı yasakta (en yenisi 0x…, 6 Ara 13:47), af koşulu dolan yok.
- Ret ölçümü (14 gün): spot `kucuk_alim` / `elendi` / `dusuk_puan` retleri gölgede eksi (doğru ret); kaldıraçta hiçbir ret nedeninin güven aralığı
  sıfırın üstünde değil; çıkış kolları arasında `ana` / `sure_yok` / `canli` farkı aralık içinde -> değiştirilecek kural yok.
- Araç düzeltmesi: `kor_nokta.py` 5 Ara 19:46 (yedek stop) öncesindeki tasfiyeyi (LIT #366115) bayrak değil "bilinen" bilgi satırı olarak yazar;
  yedek stop varken olan tasfiye "YEDEK STOP VARKEN" bayrağıyla çıkar.

## 6 Ara 20:45 — DÜZELTME: "4x'te başabaş %65" kaldıraçtan DEĞİL, dönemden (kullanıcı: "4x ile 2x arasında yüzde neden değişsin"); KURAL DEĞİŞMEDİ

- Kullanıcı haklı. Koddan doğrulandı: aktif çıkışın bütün eşikleri FİYAT cinsinden (`kaldirac_aktif` teminat eşiklerini bizim kaldıraç / gölge
  kaldıracı ile ölçekler; `secim_stop` fiyat %'si; `kaldirac_stop_kirp` 4x'te bağlamıyor). Ücret ve fonlama pozisyon değerine orantılı.
  Kaldıraç her işlemin kâr ve zararını AYNI katla büyütür; başabaş kazanma oranı değişmez.
- 19:25 notundaki "4x ÖNCESİ / SONRASI" kıyası iki şeyi karıştırmıştı: 15–28 Kas eski çıkış kuralı + 4 Ara'dan sonraki kötü dönem.
  Fiyat cinsinden (net pnl / pozisyon değeri) gerçek işlemler:
  · 15–28 Kas eski çıkış 2x n176: ort +%0,51, başabaş %51 · 28 Kas–4 Ara aktif çıkış 2x n111: +%0,27, %53
  · 4 Ara+ n47: −%1,62, %68 — bunun içinde gerçekten 4x açılan n26: −%1,72, %62; AYNI dönemde 2x açılan n21: −%1,51, **%75**.
  · Bizim kaldıracımızı hiç kullanmayan gölge 'ana' (seçili sinyaller): 1–4 Ara n270 +%0,49 başabaş %51 -> 4 Ara+ n117 −%1,04 başabaş %61.
  Kötüleşme dönemin (trader / piyasa); 4x yalnız dolar tutarını büyüttü.
- Kendime sorduğum soru: "Stop, coin'in oynaklığına göre çok mu dar — oynak coinlerde gürültüye mi takılıyoruz?" (stop trader kaldıracından
  türüyor, oynaklıktan değil). 1 Ara+ seçili gölgeler n387 / 50 coin, 1 sa ATR14 giriş öncesi; stop / ATR üçte birlik dilimler:
  stop'un katkısı ('ana' − 'ayna_saf', fiyat puanı) dar +1,72 ± 0,73 · orta +1,33 ± 0,81 · geniş +2,03 ± 0,87 (üçünde de iki yarı artı).
  Hüküm: stop her oynaklık diliminde para kazandırıyor, dar dilimde zarar ettirmiyor -> oynaklığa göre stop kuralı için kanıt YOK.
  Yan bulgu (yeni değil, 2 Ara ile aynı): oynak coinlerde 'ana' −%0,12, sakin coinlerde +%0,45.

## 6 Ara 22:30 — Çıkış araştırması + trader'sız trend (kullanıcı: "en kârlı çıkışları araştır", "bambaşka düşün, matematikçi / trader gibi")

- ESKİ ↔ YENİ ÇIKIŞ (aynı 908 seçili gölge, 19 Kas+, fiyat getirisi): yeni aktif çıkış ('ana') +%0,33, eski kural ('canli') −%0,01;
  fark +0,35 puan (H1 +0,27 / H2 +0,42, coin kümeli GA [+0,04, +0,68]). Eski kurallar daha kârlı DEĞİLDİ; 15–28 Kas'ın iyi görünmesi dönemden.
- SPOT ÇIKIŞ (21 gün, aynı sinyaller, alım ≥100 $ n24 bin): tp_erken − ana +0,41 puan (H1 +0,28 / H2 +0,54, GA [+0,29, +0,55]); stop30 ≈ 0;
  sure_yok −0,29; ana2x −0,81. Ama mutlak: ana −%4,7, kopya (gerçek teklif) −%6,6 -> çıkış ayarı spotu kurtarmaz.
- KALDIRAÇ ÇIKIŞ IZGARASI (yeni `araclar/olcum_cikis_izgara.py`; 28 g, ileriye dönük seçilen trader turları n1461 / 127 coin, 15 dk mum,
  384 kural; 4x'te 'stop yok' = borsa yedek stopu, likidasyonun %80'i; kapasite 15): "trader'ı izleme, 48 sa tut" kuralları en üstte
  (+%1,4..+1,5) ama long −%2,4 / short +%3,3 -> düşen piyasa yönü, beceri değil; 15 pozisyon sınırıyla toplamda canlıya yakın kuraldan
  AZ (266 ↔ 404 puan). Çıkış değişmedi. Trader çıkışı + %10 stop, %6'dan iyi (+%0,41 ↔ +%0,20, iki yarı) — küçük, not edildi.
- Kopya sinyaline coin'in kendi trend süzgeci (72 / 168 / 336 sa): yönler tutarsız -> kural yok. Kopyada long'lar −%0,5..−1,6,
  short'lar +%0,4..+1,2: kopya sonucu büyük ölçüde piyasa yönü (2 Ara: bütün gölgelerde ayna_saf −%0,3..−0,5; BTC'den arındırılmış eksi).
- MAKER ↔ IOC giriş sonucu (n55): ortalama farkı +2,4 puan ama GA [−0,8, +5,7], medyanlar aynı -> kanıt yok.
- **TRADER'SIZ TREND (yeni `araclar/olcum_trend_dogrudan.py`; HL 1 sa mum, 180–200 gün, eşit ağırlık, 1x, ücret %0,055/yön, fonlama yok,
  bugünün en likit coinleri = hayatta kalma yanlılığı):**
  · canlı `kaldirac/trend.py` kuralı (7/14/30 gün çoğunluk oyu, günlük): 10 coin +%44,9 (H1 +12,0 / H2 +29,3, en büyük düşüş −%18) ·
    20 coin **+%49,4 (H1 +13,9 / H2 +31,1, düşüş −%13,7, Sharpe 1,9)** · 40 coin +%40,7 (H1 +2,6 / H2 +37,1, −%17). Aynı dönemde BTC −%29..−44.
  · tek bakış 7 gün (L168, günlük): 20 / 40 / 60 coin +%43 / +%31 / +%46, iki yarıda da artı; 1–3 gün bakış eksi (kısa vade gürültü).
  · kesitsel (güçlü long / zayıf short) tutarsız. 5 Kas trend modu 1 gün çalıştı (+5,36 $), kopyaya geçilirken kapatılmıştı.
  · test_trend.py 15/15 geçti. Canlı motor yönü değişene dek tutar (geriye test günlük dengeler) — fark beklenir.
- KARAR kullanıcıda: kaldıraç masasını trend moduna çevirmek (öneri: 20 likit coin). Kopya ile aynı coinde ters yön açılamaz (HL tek net
  pozisyon), o yüzden iki mod aynı kasada karışık çalıştırılmamalı.

## 6 Ara 23:30 — KALDIRAÇ TREND MODUNA GEÇTİ (kullanıcı: "Evet çevirelim, maksimum riskle maksimum miktar"; "eski işlemleri kapatabilirsin")

- Karşı-olgu (yeni `araclar/olcum_trend_karsi_olgu.py`, canlı kural, fonlama + ücret dahil): 15 Kas 20:53'ten beri trend açık olsaydı
  4 coin (5 Kas listesi, seçim yanlılığı yok) 246,79 -> 291,20 $ (+44,41), 20 coin 304,22 $ (+57,43); gerçek kopya −19,94 $.
- KALDIRAÇ SEÇİMİ (180 gün, 20 coin, borsa yedek stopu likidasyonun %80'i): brüt kasa ×1 +%53 (düşüş −%15) · ×2 +%110 (−%29) ·
  ×3 / 5x +%163 (−%39, yedek stop 48) · ×4 +%216 (−%48) · ×5 +%260 (−%57) · ×6 +%262 (−%68). Büyüme ×5–6'da tepe yapıyor (Kelly ≈ 5);
  geriye test iyimser (hayatta kalma, örneklem içi) olduğundan gerçek Kelly daha düşük -> ×3 seçildi (tepe büyümenin ~%60'ı, düşüş yarıya yakın).
- Ayarlar: trend_ana açık · 20 coin (BTC ETH HYPE ZEC SOL STRK XRP NEAR XMR kPEPE LIT ALGO DOGE PUMP XPL SUI FARTCOIN BNB AAVE ADA) ·
  7/14/30 gün · YENİ trend_kat 3 · trend_kaldirac 5 (coin tavanı maks−1) · secim_ana / bant_aktif / liste_aktif KAPALI · YENİ
  trend_kopya_kapat açık (trend.esitle eski trader pozisyonlarını 'trend_gecis' ile kapatır; kullanıcı onayı 23:2x).
- Kod: masa._giris trend teminatı artık GERÇEK kaldıraçla (önce istenen kaldıraçla bölünüyordu) ve trend_kat ile. 22:51 ilk tur: 10 bacak
  açıldı, 7'si maruziyet sınırına (kopya teminatı), 3'ü ters yön kopyaya takıldı -> kopya kapatma eklendi.
- Telegram / panel trend'e uyarlandı: durum sayfası alt başlığı ve "trend" etiketi (sayfa.py), bülten trend açılış kartı (yön kuralı, çıkış
  planı), kapanış başlığı, trend_don / trend_gecis açıklamaları (bulten.py, metin.py, canli.js, kurallar.py), panel kural metni ve alt başlık
  (terminal.js), kural özeti / sınır / 48 sa etiketi (durum.py), açılış duyurusu (bot.py). 2361 test geçti.
- Spot ölçümü: Solana token sepetinde "yükselişte tut / düşüşte USDC" (200 g, %0,3 maliyet) +%10, düşen yarıda −%14 (short yok) ->
  spotta trend kazancı yok. HL fonlama 181 g ortalaması yıllık: BTC +8, ETH +7, SOL +5, HYPE +10, XMR +31 (long öder).

## 6 Ara 23:20 — Gün sonu kontrolü (kullanıcı: "genel kontrol et, optimize et, bugünlük tamamlayalım")

- Kaldıraç (trend): HL 229,24 $ · defter farkı −0,59 $ (anlık) · 20 / 20 pozisyon borsayla aynı · yedek stop 20 / 20 · ERROR 0.
  Pozisyon değeri 698 $ (kasanın 3,05 katı, hedef 3) · teminat 162 $ · 17 short / 3 long (net −478 $) · bütün yedek stoplar birden
  çalışırsa ≈ −99 $ (kasanın %43'ü). Kopya pozisyonu kalmadı (9'u 'trend_gecis' ile +1,05 $). Yön hedefi her UTC gün başı (03:00) yenilenir.
- Spot: −0,160 SOL (n112; bugün −%5,4 — kaçan cebinin bir kaybı). Kaçan cebi net +0,158 SOL (n21) > 0 -> kullanıcı kararıyla spot aynen
  sürer; kaçan cebi toplamı 0'ın altına inerse spot parasını HL trend'e taşıma önerilir. Onay cebi hâlâ 0 işlem.
- Devre kesici bayrakları kopya dönemini ölçüyor (kaldıraç 7 g −%12,5 kopyadan) — trend için anlamlı değil. tam_kontrol / kor_nokta
  kaldıraç bölümleri kopya odaklı; trend kendi ölçümüyle izlenir: `araclar/olcum_trend_karsi_olgu.py` (canlı kural, fonlama dahil).
- Takip: (1) ilk yön dönüşünde (trend_don) kapat-aç doğru mu; (2) yedek stop tetiklenirse motor aynı yönde hemen yeniden açar
  (geriye testte de böyle modellendi); (3) haftalık: gerçek trend sonucu ↔ karşı-olgu aracının aynı dönemi.

## 6 Ara 23:45 — Kaçan cebi fark tavanı %100 -> %60 (kullanıcı: "trader'ın %80 üstüne girdik, bu normal mi, kazandırıyor mu")

- Gölge 'kopyab' (gerçek Jupiter teklifinden, 21 gün, 12 bin gölge) giriş farkına göre (trader fiyatına göre bizim teklif):
  ≤ %10 −%4,7 · %10–30 −%3,7 · %30–60 −%1,8 (n556 / 475 token) · **%60–100 −%21,1 (n98 / 91 token, medyan −%41,7, kazanan %23)** ·
  > %100 −%30,2 (n46). Gerçek kaçan cebi (28 Kas+ n20 kapalı): < %30 n12 +0,066 SOL · %30–60 n5 +0,120 (Cooked +0,17 dahil) ·
  ≥ %60 n3 −0,028 SOL (ort −%32). İki kaynak aynı yönde: %60 üstü giriş trader'ın kazancının tamamını ödemek demek.
- `cep.kacan_maks_fark_pct` 100 -> 60 (settings.json, sıcak yüklendi). Açık … (+%84) kendi kuralıyla sürer.

## 6 Ara 23:55 — Dış görüş: ChatGPT (GPT-6.2 High) + Neon; ölçülenler ve yapılan
- Sorular: `veri/dis_goz/sorular_20261206_trend_sistem.md`; Neon cevabı `veri/dis_goz/derin_20261206_2336/cevap_001_005.md`.
- İkisi de: kopyadan trend'e geçiş doğru; ×3 / 5x fazla (ChatGPT ×1 / 2x, Neon ×1,5–2 / 3x); yedek stop sonrası hemen yeniden açma yanlış;
  oynaklığa göre ağırlık; spot memecoin kopyası kapanmalı (Neon: kaçan cebi t ≈ 0,54, cooked hariç −0,012 SOL).
- ÖLÇÜLDÜ (`olcum_trend_karsi_olgu.py`, 180 g, ×3 / 5x, yeni seçenekler --stop_bekle --oynak --sabit): canlı kural +%158 (DD −%38,7) ·
  stoptan sonra ertesi güne bekle +%146 (−%39,2) -> DAHA KÖTÜ, uygulanmadı · 1/oynaklık ağırlık +%158 (−%39,3) -> fark yok ·
  ikisi +%155 · hep short −%100 (tasfiye), hep long −%14 (DD −%92) -> kazanç yön seçiminden, short eğiliminden değil · yalnız BTC+ETH
  +%64 (DD −%50) -> 20 coin çeşitlemesi işe yarıyor. Kaldıraç düşürme önerisi kullanıcının "maksimum" kararına karşı; rakamlar bildirildi.
- DÜZELTİLDİ (Neon bulgusu, doğrulandı): trend bacakları genel %80 maruziyet tavanına (kasa.tutar) takılabiliyordu (teminat %70,7);
  yön dönüşünde / stop sonrası bacak sessizce reddedilirdi. `kasa.tutar(maruziyet=False)` trend için; nakit_yok denetimi sürüyor.
  test_kadro'daki tek başarısızlık gece yarısı zaman sınırı (örnek kayıtlar 23:5x'te iki güne bölünüyor), değişiklikle ilgisiz.

## 7 Ara 08:10 — Sabah kontrolü (kullanıcı: "sistemi kontrol et")
- Kaldıraç (trend): HL 219,31 $ (dün 23:17 229,24 -> −9,9 $ / −%4,3): açık −5,1 $ + kapanan −4,66 $. Gece piyasa sekti (BTC +%2, 17 short
  aleyhe). Kapanan: STRK long borsa yedek stopu 03:09 (−4,31 $; giriş 23:10, %12 düşüş), 03:14 aynı yönde yeniden açıldı (şimdi +%0,3) ·
  kPEPE 03:05 trend_don short -> long (−0,36 $). Yön hedefi 03:05'te yenilendi (yalnız kPEPE döndü). Mutabakat +0,25 $, yedek stop 20/20, ERROR 0.
- Spot: −0,298 SOL dönem (gece 5 kapanış −0,138). Kaçan cebi +0,184 SOL (n23; AvBW +0,064 zirve, Dxbv +0,063, rK5F −0,100 stop 17 sn).
  **Onay cebinin İLK işlemi rug:** … 07:40 alım (DullWiseCamel, trader alımı 39 $), 07:45 fiyat 0,000383 -> 0,0000016 (−%99,6),
  trader sattı, ayna satış 0,0008 SOL döndü: −0,165 SOL. Ayrıca 04:54 bir gerçek alım başarısız (…).
- ARAÇ DÜZELTMESİ: aksam_kontrol trend kapanışlarını "elle" sayıyordu (trader_id 0) -> ayrı "TREND kapanan" satırı.

- 7 Ara 08:20 — Onay cebi KAPATILDI (cep.onay_aktif false; kullanıcı: "Onay cebini kapat"). Gerekçe: kanıtsız, ilk ve tek işlemi rug (−0,165 SOL).

- 7 Ara 08:40 — Trend bacak dağılımı (kullanıcı: "long kârdayken düşünce zararda short'a döner, sürekli zararda kapatır mı"; olcum_trend_karsi_olgu.py BACAKLAR, 180 g, ×3/5x): n423 bacak, kârda kapanan %33 (ort +%12,5), zararda %67 (ort −%5,1), medyan −%1,6, ort +%0,8. +%30 üstü 18 bacak +1093 puan (bütün net kârdan fazla); −%10..0 arası 231 bacak −798 puan. Sistem kazancı az sayıda büyük trendden; kuralın doğası, arıza değil.

## 7 Ara 09:10 — Kârı artırma / zararı azaltma araştırması (kullanıcı: "karı arttırmak ve zararı azaltmak için bir yol var mı")
`olcum_trend_karsi_olgu.py` yeni seçenekler: --gunler, --esik cogun|oybirligi|kademeli, --teyit N; ÖZET satırı (H1/H2, DD, getiri/DD).
180 g, 20 coin, ×3 / 5x (canlı: 7,14,30 çoğunluk = +%150, H1 +15 / H2 +118, DD −%39):
- Tek bakış seti çok gürültülü: 8,16,32 +%439 · 10,20,40 +%251 · 12,24,48 +%73 · 14,30,60 +%110 (DD −57) · 21,42,90 +%124 (DD −52).
  Komşu ayarlar arasında 6 kat fark -> "en iyi tek set" seçmek şansa oynamak.
- Oybirliği (3/3 yoksa nakit) +%93 (DD −32) · kademeli boy +%72 (DD −26) -> zarar azalıyor ama kâr daha çok azalıyor (getiri/DD düşük).
- Dönüşü 2 gün teyit: 7,14,30'da +%175 ama 8,16,32 / 10,20,40 / 4 coin'de daha kötü -> tutarsız.
- **ÇOKLU BAKIŞ OYU** (bakış seçimindeki şansı ortalar): 6,8,10,12,16,20,24,32,40 -> +%241 (H1 +44 / H2 +137, DD −%37);
  7,10,14,20,30,40 -> +%247 (DD −%38). 4 coin'de karışık (+%32 / +%49 ↔ canlı +%58). Tek sayı (9) olduğu için canlıdaki beraberlik
  davranışıyla aynı. ÖNERİ: trend_gunler [6,8,10,12,16,20,24,32,40] — kullanıcı kararına sunuldu.

- 7 Ara 09:20 — kaldirac.trend_gunler [7,14,30] -> [6,8,10,12,16,20,24,32,40] (kullanıcı: "Evet getir"). Yeni yönler ilk UTC gün başı hesabında (03:00 TR) uygulanır.

## 7 Ara 09:50 — Yön kontrol sıklığı (kullanıcı: "günlük mü kontrol ediyor, başka zaman dilimleri daha mı iyi")
180 g, 20 coin, ×3 / 5x, 9'lu bakış oyu (`--aralik`, `--ofset`):
- Sıklık: 1 sa +%294 (çevirme 1606) · 4 sa +%298 · 6 sa +%289 · 8 sa +%302 · **12 sa +%306 (H1 +49 / H2 +173, DD −%39, çevirme 455)** ·
  24 sa +%239 (DD −%37, çevirme 319). Seyrek kontrolde yön geç dönüyor, yedek stop daha çok çalışıyor (24 sa: 28 stop, 12 sa: 17).
- Günlük kontrolün saati (UTC 0/4/8/12/16/20): +%218..+%270 -> çoklu bakış oyu saat seçimine duyarsız.
- Sağlamlık: 12 sa / ofset 6 +%257 · eski 7,14,30'da 12 sa +%168 ↔ 24 sa +%151 · 4 coin'de 12 sa +%92 (H1 +32 / H2 +45) ↔ 24 sa +%31 (H2 −4).
- Kod: YENİ `kaldirac.trend_aralik_saat` (varsayılan 24 = davranış aynı); trend.tur dönem anahtarı tarih + saat//aralık. 2361 test geçti.
  12'ye almak kullanıcı kararına sunuldu.

## 7 Ara 10:20 — Kâr kilidi / kâr al ölçümü (kullanıcı: "kârdayken kontrol zamanına kadar geri gelip zararda kapanabilir")
`olcum_trend_karsi_olgu.py` --iz A,G (kâr A'yı görünce zirve kârın G'si geri verilirse çık; bir sonraki kontrole kadar girme) ve --tp.
180 g, 20 coin, ×3 / 5x, 9'lu oy. Kilitsiz: günlük +%242 (DD −37,4) · 12 sa +%301 (DD −39,2).
- Günlük: kilit 10/50 +%126 · 15/40 +%153 · 20/50 +%144 · 30/30 +%153 · tp 15 +%108 · tp 30 +%126 (DD hiçbirinde iyileşmiyor, −37..−45).
- 12 sa: kilit 10/50 +%208 · 15/40 +%246 · 20/50 +%195 (DD −41..−43).
Hepsi daha KÖTÜ: kârın çoğu +%30 üstü az sayıda bacaktan; bunlar yolda %30–50 geri çekilip devam ediyor, kilit onları kesiyor. Uygulanmadı.
Kullanıcının endişesine en iyi cevap kontrol sıklığı (12 sa: dönüşe daha erken tepki) — ayrı kararı bekliyor.

- 7 Ara 13:40 — "Kayıp devam ediyor sorun var mı": HL 216,55 $ (6 Ara 23:17 229,24 -> −12,7 $ / −%5,5). Aynı dönem karşı-olgu (canlı kural, 229,24 $'dan): 217,91 $ (−11,3 $ / −%4,9) -> canlı simülasyonla 1,4 $ içinde, arıza yok. Neden: BTC +%2,5, ETH +%2,8 (20 bacağın 17'si short). Mutabakat +0,37 $, yedek stop 20/20, ERROR 0. aksam_kontrol 'Telegram 3,5 sa sessiz' yanlış alarm: durum kartı 13:28'de gitti (tg_son_durum), işlem olmadığı için olay mesajı yok.

- 7 Ara 13:50 — kaldirac.trend_aralik_saat 24 -> 12 (kullanıcı: "Daha iyiyse açalım"). Yön UTC 00:00 ve 12:00'de (TR 03:00 / 15:00) hesaplanır; 9'lu bakış oyu ile birlikte.

## 7 Ara 16:20 — Kaçan cebi onay kapanınca sessizce durmuştu (kullanıcı: "hiç spot açılmıyor")
- Bulgu: son spot açılışı 07:50 (8,5 sa). Kaçan cebi yalnız onay cebinin adayından besleniyordu (`spot/masa.py`: `_cep_ad == "onay"`,
  `cep.on_eleme_onay` -> `onay_aktif`); 08:20'de onay kapatılınca kaçan da kapandı, uyarı yoktu (sağlık ucunda da onay şartına bağlıydı).
- Düzeltme: `on_eleme_onay` onay VEYA kaçan açıkken aday seçer; onay kapalıyken onay retleri ad vermez (öteki cepleri kesmesin),
  onay bütçesi bakılmaz; masa bant içindeki adayı `onay_kapali` ile atlar, yalnız bant üstüne kaçan kaçan cebine girer.
  Sağlık ucunda kaçan, onaydan bağımsız görünür. NEDEN_TR `onay_kapali`. Test: test_2ara_kacan_cep 'yalniz' modu (21 test); hepsi geçti.

## 7 Ara 16:30 — Gizli anahtar bağımlılığı taraması + kör nokta aracı (kullanıcı: "bu tür hatalar için kontrol et")
- Tarama (etre2 içinde okunan bütün *_aktif / *_ana / *_kapat anahtarları): canlı girişi sessizce kesen ikinci bağımlılık yok.
  Bilerek ortak olanlar: kaçan cebi onayın eşiklerini kullanır (onay_min_puan 70, onay_maks_alsat, yaşsız şartı); onay AÇIKKEN onay
  ret nedeni seçim / koşucu cebini keser (sıra kuralı; ikisi de kapalı). Puan eşikleri tutarlı (kopya_min_puan 45 < likidite 60 < onay 70).
  Kaldıraçta secim_ana'ya bağlı işler (dolum güncelleme, seçim karnesi, hızlı izleme katmanı) trend modunda gereksiz, sorun değil.
- `araclar/kor_nokta.py` 1. bölüm yeniden: (a) ayarda açık cep motorun sağlık ucunda yoksa bayrak (bu sabahki hatayı anında yakalar;
  sağlık ucundan kaçan çıkarılarak sınandı), (b) cep başına son gerçek açılış ve kendi olağan aralığına göre kuraklık, (c) trend modunda
  hedef dönemi güncel mi, 20 bacak hedefle aynı yönde mi, trend dışı açık kopya var mı. 6. bölüm trend modunda kaldıraç kuraklığını
  bayraklamaz (yanlış alarm: "19 saattir açılış yok"). Kaldıraç bant cebini artık gösterge anahtarına göre değil bant_aktif'e göre okur.
- Şimdiki durum: kaçan açık (23 işlem, net +0,184 SOL); trend hedefi 2026-12-07-1 güncel, 20 bacak hedefle uyumlu.

## 7 Ara 16:50 — Kota mesajları ve gecikme (kullanıcı: "kotalarla alakalı hatalar geliyor, gecikmeler var")
- Uçlar tek tek denendi (anahtar göstermeden): Helius 200, Alchemy (rpc3) 200, Chainstack 1. anahtar 403 "monthly quota of Request
  Units", Chainstack 2. anahtar (rpc2_ek) 200. Bizim sayaç ayda 467 bin / 3 M istek diyor; Chainstack istek değil RU sayıyor -> sayaç düşük.
- Hata (4, 6, 7 Ara): dolu 1. uç 6 sa'te bir yeniden deneniyor; 403 gelince 2. uca geçiliyor, ama aynı saniyede 1. ucun aday WS reddi
  (uç bilgisi yok) geldiğinde 'etkin uç' = az önce geçilen sağlam 2. uç dolu işaretleniyordu -> iki uç dolu, aday izleyici 6 saat kapalı
  (342 cüzdan yalnız 5 dk'lık Helius denetimiyle), Telegram'a onem 3 "kotası doldu" + her 6 sa'te "sıradaki uca geçildi".
- Düzeltme (motor.py): uç değişiminden sonraki 180 sn içinde gelen uçsuz kota yanıtı eski uca sayılır; açılışta 60 sn içinde dolu
  işaretlenmiş ikinci uç (yarış izi) geri açılır; "sıradaki uca geçildi" Telegram'a günde en çok bir kez. 16:43 yeniden başlatma:
  "yarışla dolu işaretlenen uç geri açıldı", aday izleyici 16:46'da bağlandı (abonelikler dolmakta).
- Pump akışı (herkese açık Solana WS) kopmaları ayrı: saatte 2–120 arası dalgalanıyor, bugün 16'da yeniden başlatmalarla 85; medyan
  sinyal gecikmesi 1,4 sn -> yeniden başlatma sonrası 5,1 sn, 16:50'de 3,0 sn. Ücretsiz uç, elde değil.

## 7 Ara 17:40 — "Trend belirsiz" ölçümü (kullanıcı: "piyasa her zaman long / short değil, belirsizse?")
`olcum_trend_karsi_olgu.py`'ye --min_oy (|oy| eşiği altı pozisyonsuz), --guc (14 g verim oranı), --dagit (boşalan payı açık coinlere,
çarpan tavanı) eklendi. 180 g (10 Haz–7 Ara), 20 coin, 9 dönem oyu, ×3, 5x:
- 12 sa (00/12 UTC): canlı +302% (DD −39) · min_oy 3 +298% (−35) · min_oy 5 +215% · min_oy 7 +174% · güç 0,1/0,2/0,3 +108/+88/+30% (kötü)
  · min_oy 3 + dağıt 1,5 **+385%** (H1 +44,7 H2 +235, DD −43, getiri/DD 8,95 ↔ 7,71) · min_oy 5 + dağıt +332% (DD −47).
- Sağlamlık (canlı ↔ min_oy 3 + dağıt 1,5): 12 sa ofset 6 +255 ↔ +364; 24 sa +234 ↔ +363; 12 sa ofset 3 +289 ↔ +351. Dört zamanlamanın
  dördünde üstün, getiri/DD dördünde yüksek; DD 3–5 puan derin. Brüt maruziyet aynı (kasa ×3): belirsiz coinin payı nakitte durmaz,
  yönü net coinlere (en çok ×1,5) gider. "Belirsiz" = 9 oyun 5–4 bölündüğü an. Henüz canlıya alınmadı (kullanıcı kararı).

## 7 Ara 18:10 — "Trend belirsiz" görülmemiş coinlerde ÇÖKTÜ -> canlıya alınmadı (kullanıcı: "ileride de işe yarayacağından emin misin")
- Aynı kıyas, kuralın seçilmediği 20 coinde (AVAX LINK DOT LTC BCH UNI ARB OP APT TIA INJ SEI WLD ENA TAO ONDO WIF POPCAT JUP TRX), 180 g:
  12 sa canlı +59,9% (DD −52) ↔ min_oy 3 +22,3% ↔ min_oy 3 + dağıt 1,5 +13,0% (DD −63); 24 sa +33,8 ↔ +19,7 ↔ +11,9.
  Kendi 20 coinimizdeki +%27'lik üstünlük burada TERS: kural kendi coinlerimize uymuş (aşırı uyum), genel bir kenar değil.
- Kod duruyor, ayar KAPALI (`kaldirac.trend_min_oy` 0, `trend_dagit` 0 = eski davranış): yon_hesapla min_oy, Trend.boy_n, kapanış nedeni
  trend_belirsiz (Telegram / panel / kör nokta). Test: test_7ara_trend_belirsiz (11). Kullanıcı metinleri 7/14/30 -> "6–40 gün, 9 dönem".
- Yan bulgu: temel trend kuralı da başka 20 coinde zayıf (+60% / +34%, DD −51..−52; ilk yarı ≈ 0 / −12). Artı ama kendi listemizdeki
  +%234..302 ölçüsü iyimser okunmalı (liste canlı kopya işlemlerinin coinlerinden seçilmişti).
- Aynı gün: yeni Chainstack ucu `anahtar.rpc2_ek` listesine eklendi (sınandı: getSlot 200; şifre gerekmedi, kaydedilmedi).

## 7 Ara 19:00 — Coin listesi nasıl seçilmeli: hacim sırası trend getirisini önceden söylüyor (kullanıcı: "geleceğe yönelik seçebilir miyiz")
- Araç: `araclar/olcum_trend_karsi_olgu.py --evren N [--evren_atla K --evren_gun 30 --evren_yenile 30]`: her 30 günde o güne kadarki
  30 g HL hacmine göre ilk N coin (havuz: HL meta evreni, delist dahil, `#` hariç; 42 g geçmişi olmayan girmez). Geleceği görmez.
- 10 Haz -> bugün, kasa ×3, 9 dönem (6–40 g), 12 sa: hacim 1–20. sıra +312% (DD −31) · 21–40 +132% (DD −42) · 41–60 +31% (DD −57).
  Bizim liste +306% (DD −39) · dünkü dış 20 +69% (DD −52). Dış 20'nin zayıflığı büyük ölçüde düşük hacimden (çoğu 21–60. sırada).
- Sağlamlık (hacim 20): 24 sa +209 (bizim +235) · ofset 6 +227 (bizim +256) · haftalık yenileme +219 · 7 g hacim +227 · 30 coin +185 ·
  40 coin +218. Hepsi artı, hepsi 21–40. sıranın üstünde; bizim listeyle aşağı yukarı aynı (bizim liste zaten 15/20 hacim listesi).
- Sonuç: bizim liste şans değil, yüksek hacimli coinler olduğu için iyi. Canlı liste değiştirilmedi; öneri: listeyi ayda bir hacimle
  kendiliğinden yenilemek (bugünkü fark: ALGO XPL SUI FARTCOIN ADA çıkar, VVV ENA UNI TRUMP AVAX girer). Tek 6 aylık dönem.

## 7 Ara 21:50 — Sistem kontrolü (kullanıcı: "daha iyi nasıl yapabiliriz, işlemleri sistemi kontrol et")
- Para: spot zincir ↔ defter −0,0008 SOL, HL ↔ defter +0,29 $ (temiz). Motor 3,8 sa ayakta, Telegram çalışıyor, 20/20 bacakta yedek stop.
- Trend canlı ilk ~22 sa: kapanan 5 (−9,42 $; STRK long iki kez borsa stopu −4,31 / −4,12, üçüncü açılış şu an +8%), açık +0,96 $
  -> ≈ −8,5 $ (−%3,7). Aynı dönem sim (×3, 5x): 7/14/30·24 sa −8,83 $ · 9 dönem·12 sa −5,35 $. Canlı = sim; sapma yok.
- 5x izole (stop ≈ %12) ↔ 3x (≈ %19–23): 180 g bizim liste +298,7 ↔ +299,8 (stop 17 ↔ 2), hacim-20 +284,7 ↔ +302,3. Fark küçük;
  3x'te teminat kasanın tamamı (×3 maruziyet) olacağından 5x kalır. Değişiklik yok.
- Spot: kaçan cebi tek artı cep (23 işlem, +0,184 SOL); ret nedenlerinin hiçbiri 14 günde artı değil (olcum_red_firsat) -> süzgeç
  gevşetme yok. Son 24 sa iki pump kaybı (−%99,6 trader sattı / rug, −%58,7 stop aşımı).
- Devre kesici bayrakları (günlük −%2 / haftalık −%5) kopya dönemi eşikleri; trend için olağan dalgalanmanın içinde, motora bağlanmadı.
- Motor günlüğü: 1–3 sn olay döngüsü takılmaları yedek / kontrol araçlarıyla aynı anda; trend için önemsiz.
- Açık öneri: aylık hacim-20 listesi (7 Ara 19:00) — aynı getiri, daha sığ düşüş (−31 ↔ −39), ilk yarı daha iyi (+74 ↔ +45).

## 7 Ara 22:05 — Trend coin listesi ayda bir hacimle kendiliğinden (kullanıcı: "evet, canlıya al")
- `kaldirac.trend_evren` 20 (yeni; `trend_evren_gun` 30, `trend_evren_yenile_gun` 30). `kaldirac/trend.py`: `hacim_sirala` +
  `Trend.evren_tur` (her trend turunda bakar; 30 g dolmuşsa ayrı görev): HL meta'da 24 sa hacmin ilk 60'ı + şimdiki liste için 1d mum
  (coin başı 8 sn arayla, ağırlık bütçesini yoklamalarla paylaşır), son 30 g USD hacmine göre ilk 20; 42 g geçmişi olmayan, `#`
  tahmin piyasası, delist girmez. Değişince `trend_coinler` ayara yazılır, `trend_hedef` dönemi sıfırlanır (yön hemen), olay düşer;
  çıkan coin `trend_liste` nedeniyle kapanır. Uygun coin 20'den azsa liste değişmez. Ölçüm aracıyla aynı kural (DURUM 7 Ara 19:00).
- Kuru deneme (gerçek HL, 22:00): BTC ETH HYPE ZEC SOL NEAR XRP XMR LIT PUMP kPEPE VVV ENA STRK UNI TRUMP DOGE AAVE BNB SUI ->
  çıkan ALGO XPL FARTCOIN ADA, giren VVV ENA UNI TRUMP. Test: test_7ara_trend_evren (16); hepsi 111 dosya / 2391 geçti.

## 7 Ara 22:40 — Spot için geleceğe dönük yol: kasanın SOL'ünü trend kuralıyla tutmak (kullanıcı: "spotu nasıl daha kârlı yaparız")
- Spot dolar kaybı −50,9 $ = işlemler −22,4 $ + SOL fiyatı −30,3 $ (71,4 -> 60,5). Kasanın çoğu (2,87 / 2,90 SOL) boşta SOL olarak duruyor.
- Ölçüm (scratch sol_trend.py, HL 1 sa, 9 dönem 6–40 g, 12 sa, geçiş başı %0,2 ücret, dolar cinsinden): trend yukarı -> SOL tut,
  değilse USDC. SOL 10 Haz -> bugün +35,4% ↔ hep tut −8,0% (DD −16); saat kayması +28..+38, günlük +19,9. 15 Kas'tan beri −2,4 ↔ −15,9.
  Aynı kural 8 büyük coinde: 6'sında hep tutmaktan iyi (BTC +6 ↔ −23, ETH +33 ↔ −12, DOGE +10 ↔ −42, BNB +18 ↔ −24, XRP −1 ↔ −30);
  kötü olanlar HYPE −15 ↔ 0, ZEC +48 ↔ +67 (güçlü tek yönlü yükseliş).
- Bellek-kopya tarafında geleceği önceden söyleyen özellik yok (likidite / puan / kaynak ölçüldü, 30 Kas ileriye dönük test); kaçan
  cebi tek artı cep, sürer.
- Uygulama seçenekleri (kullanıcı kararı bekliyor): A) Jupiter'de serbest SOL'ün çoğunu trend aşağıyken USDC'ye çevirmek (spot defteri SOL
  biriminde; zincirde USDC yolu denenmedi, kasa hesabı değişir) · B) HL'de spot SOL değeri kadar SOL short (yalnız trend aşağıyken;
  trend SOL bacağına eklenir, teminat ≈ 35 $ / 5x, kâr / zarar kaldıraç defterinde).

## 7 Ara 23:45 — SOL koruması CANLIDA (A yolu: Jupiter'de USDC'ye çevirme; kullanıcı: "A yolunu yap")
- `etre2/spot/koruma.py` (SolKoruma, motor döngüsü 'spot_koruma' 5 dk): dönem başına (kaldirac.trend_aralik_saat, 12 sa) SOL yönü
  `trend.yon_hesapla` (kaldirac.trend_gunler) ile; short -> cüzdandaki SOL'ün `spot.koruma_birak_sol` (0,8) üstü USDC'ye, değilse
  USDC SOL'e. `yurutucu.koruma_takas` (tur 'koruma', kayma `spot.koruma_kayma_bps` 50). Durum meta 'spot_koruma'.
- Muhasebe: `yurutucu.kasa_bakiye` SOL + park USDC / SOL fiyatı (kasa düşmez; SOL düşerse SOL cinsinden büyür). Dönüşte sonuç
  (s_in − s_out SOL) `kasa_hareket` tur='koruma' (yatırma / çekim değil: risk akışına girmez). Belirsiz takas islem tablosundan
  sonuçlandırılır; kapatılınca park SOL'e döner. aksam_kontrol mutabakatı park SOL'ünü defterden düşer, koruma durumunu yazar.
- 0,8 SOL gerekçesi: 14 g'de gerçek spot işlemlerine aynı anda bağlı en çok 0,735 SOL (15 eşzamanlı işlem).
- Canlı deneme: 0,0673 SOL -> 3,99 USDC (fiyat 59,26, piyasa ≈ 59,3) -> geri 0,0672 SOL, gidiş-dönüş −0,00017 SOL; mutabakat farkı
  değişmedi (−0,00083). 23:42 tam: 2,0972 SOL -> 125,04 USDC (SOL 59,63 $, yön short). Panel spot kasa 2,897 SOL (172,7 $), fark yine −0,00083.
- Test: test_7ara_sol_koruma (20); hepsi 112 dosya / 2411 geçti.

## 8 Ara 01:10 — Trend okumaları ve spot kasa yeri panelde ve Telegram'da

Kullanıcı: "coinlerin dönemlere göre okumalarının short mu long mu olduğunu gösteren detay; spot kasası SOL'de mi USDC'de mi;
trend okumasına ve coin seçme okumasına ne kadar kaldığı".
- `kaldirac/trend.py`: `yon_oku` (gün sayısı başına +1 / −1 / 0; `yon_hesapla` artık bunu kullanıyor, sonuç aynı),
  `sonraki_okuma_ts` (sıradaki 00:00 / 12:00 UTC). `trend_hedef` meta'sına `oku`, `gunler`, `ts` yazılır. Okumasız eski hedef
  aynı dönemde yalnız okumalarla doldurulur (yön değişmez).
- `spot/koruma.py`: SOL'ün okumaları `spot_koruma` meta'sında (`oku`, `gunler`); eski durum bir kez, yön değiştirmeden doldurulur.
- `durum.py`: `trend_ozet` (coin · okumalar · hedef yön · açık yön · sıradaki okuma · aylık coin seçimi zamanı) ve `koruma_ozet`
  (kasa yeri SOL/USDC, park USDC ve SOL karşılığı, cüzdandaki SOL, SOL okumaları) -> `/api/durum` kaldıraç `trend`, spot `koruma`.
- Panel: asıl görünüm `web/terminal.js` + `terminal.css` (`okumaBlok`: Genel sayfasında iki masa bloğunda, Spot / Kaldıraç sayfalarında üst göstergelerin altında); klasik görünüm `web/canli.js`, `stil.css`: kaldıraç bloğunda "TREND OKUMALARI" ızgarası (9 kare / coin, L/S, oy sayısı; açık
  pozisyonu hedefle uyuşmayan coin kırmızı), sağda sıradaki okuma ve coin seçimine kalan süre. Spot bloğunda "KASA YERİ" + SOL trendi.
- Telegram durum sayfaları (`gorsel/sayfa.py`): kaldıraç sayfasında iki sütunlu okuma tablosu ve kalan süreler; spot sayfasında
  kasa yeri satırı ve SOL trendi kareleri.
- Test: `tests/test_8ara_trend_okuma.py` (16).

## 8 Ara 01:40 — Gece kontrolü + Neon (kullanıcı: "sistemi kontrol et, Neon'a da kontrol ettir")
Araçlar: aksam_kontrol, tam_kontrol, kor_nokta, olcum_red_firsat; Neon `veri/dis_goz/20261208_0111/gemini_yorum.md` (bağımsız, Claude yorumu verilmedi).
- Para: spot zincir ↔ defter −0,00083 SOL (değişmedi), HL ↔ defter +0,10 $; 20/20 borsa eşleşmesi, 20/20 yedek stop. ERROR 0.
- Kaldıraç trend (6 Ara 23:30+): kapanan 10 bacak −17,58 $ (trend_don 4, trend_liste 4, borsa_stop 2), açık 20 bacak +12,5 $.
  20 bacağın 17'si short; hepsi hedefle uyuşuyor. En yakın yedek stop XMR (%6 uzakta). Bütün yedek stoplar birden çalışırsa ≈ −101 $
  (kasanın %45'i) — simülasyon yedek stopu modelliyor, ölçülen DD −31..−39 bunun içinde.
- Spot: son 24 sa 3 kapanış −0,202 SOL (… onay cebi −0,165 rug; onay 08:20'de kapatılmıştı). Kaçan cebi çalışıyor (son 22 sa
  kuralına uyan sinyal yok). 'dip3' +%9,75 yine okunan fiyat yanılsaması (gerçek teklifli 'dipq' −%8,3).
- Devre kesici iki masada DURDUR diyor (spot 30 g −%10,3; kaldıraç 7 g −%15,6) — tavsiye, motora bağlı değil (bilinen karar).
- Olay döngüsü ~1 sn kilitleri (saatte ~5) ve 01:12'de 5,2 sn takılma (kontrol araçları 2,4 GB DB'yi aynı anda okurken). Boş RAM 695 MB.
Neon bulguları — doğrulandı ve DÜZELTİLDİ:
- `kasa.ozet` spot serbest nakdi park USDC'yi içeriyordu (cüzdan 0,80 SOL, serbest 2,88 SOL görünüyordu): nakit_yok denetimi, çekim
  ve aksam_kontrol gaz alarmı yanlış rakama bakıyordu. Artık serbest = cüzdan SOL − rezerv; `park_sol` ayrı alan; toplam aynı.
- `muhasebe.kasa_ayrimi`: açık koruma sonucu "zincir farkı (kira / gaz)" satırına karışıyordu -> çıkarıldı (SOL fiyat etkisine düşer).
- `aksam_kontrol`: park USDC "sahipsiz token" SARI bayrağı veriyordu -> korumada kayıtlı tutarla eşleşirse sayılmaz.
- EK (Claude): `koruma._tamamla` — park sürerken cüzdan SOL'ü koruma_birak_sol'ün yarısının altına inerse USDC'nin bir kısmı cüzdanı
  yeniden 0,8 SOL'e getirecek kadar SOL'e döner; kısmi sonuç kasa_hareket 'koruma'ya oranla yazılır.
- EK (Claude): `tam_kontrol` D bölümü trend bacaklarını kopya kurallarına uzaklıkla yazıyordu (yanıltıcı) -> hedef yön, okuma oyu,
  yedek stopa uzaklık.
Neon bulguları — REDDEDİLDİ (kanıtla):
- "borsa_stop sonrası aynı dönemde yeniden girme": 6 Ara 23:55 ölçüldü (--stop_bekle +%146 ↔ canlı +%158) -> daha kötü.
- "TREND'i devre kesicide ayrı say": devre kesici kasa düzeyinde düşüşe bakar; ayırmak bir şey değiştirmez (zaten bağlı değil).
- Olay döngüsündeki yavaş DB okumaları (kasa_seri, lab) iş parçacığına taşınmadı: ayrı iş, ölçülecek.
- Ek düzeltme: park USDC'nin SOL karşılığı zincir okumasında ve kasa özetinde farklı fiyatla hesaplanıyordu (serbest ~0,04 SOL kayıyordu)
  -> `koruma.SON['park_sol']` okuma anındaki değeri tutar; kasa ve muhasebe aynı değeri kullanır. aksam_kontrol gaz rezervi park'ı dışlar.
Test: `tests/test_8ara_koruma_serbest.py` (15).

## 8 Ara 02:00 — Panel ve Telegram son sisteme göre (kullanıcı: "detaylar paranın sağına, işlemler çift sütun, kurallar, bekçi, sayfalar")
- Genel: bilanço (yatırılan / işlem sonucu / SOL etkisi / zincir farkı / kasa) yarım blokta da kasa rakamının SAĞINDA (dar ekranda alta).
  Açık ve kapanan işlemler İKİ SÜTUN, kısa satır (coin · yön · durum | yatırılan / teminat | K/Z $ %); toplam satırı altta. Tam
  tablolar Spot / Kaldıraç sayfalarında. Yön dengesinde trend modunda kopya "sınır"ı yazılmıyor.
- Giriş / çıkış çipleri (`durum.kural_ozet`): spotta çekirdek kapalıyken çekirdek süzgeçleri yazılıyordu -> "çekirdek kapalı (dönem
  göstergesi açılınca açılır)" + açık cepler (kaçan, likidite; açılırsa onay / koşucu / seçim) + SOL koruması. Kaldıraçta 12 sa okuma,
  hacim listesi, "listeden çıkan coin kapanır", "yedek stop (likidasyon yolunun %80'i)". Spot sayfasının kural satırı aynı çiplerden.
- Menü: Bekçi (kapalı spot çekirdeği ve kaldıraç seçimli kopyayı denetliyordu) menüden ve üst rozetten ("bekçi bozuk") çıktı, panel
  /api/bekci'yi 5 dk'da bir hesaplatmıyor (motor tarafı bekçi işleri sürüyor). Trader, Kaldıraç lab, Kaldıraç masası (trend modunda kopya
  yok) gezinmeden çıktı; Ölçüm Diğer'e taşındı. Menü: Genel · Spot · Kaldıraç · İşlemler · Lab · Finans · Kurallar · Diğer.
- Kaldıraç sayfası: "Trader katkısı" yerine trend işlemlerinin "Coin katkısı" (`durum` detay `coin`).
- Kurallar: `Ayar.yururlukte(yol)` — yalnız yürürlükteki kurallar bölümlerde; trend modunda kaldıraç kopya kuralları, kal_cep,
  lab_kaldirac, kapalı cepler ve sabit oranda kullanılmayan tutar eğrisi en altta soluk "Kapalı kurallar" kartında. Yeni açıklamalar:
  `kaldirac.trend_ana` (9 dönem, 12 sa, kasa × 3, 5x izole, yedek stop), `kaldirac.trend_evren`, `spot.koruma_aktif`; Telegram metni
  güncellendi; liste değerleri düz metin (BTC, ETH… · 6/8/10…).
- Telegram sayfaları: açık ve kapanan işlemler iki sütun, iki satırlık hücre; kaldıraçta 20 açık işlemin hepsi sığıyor.
Test: `tests/test_8ara_panel_kural.py` (9); `test_v3_olcum` menü denetimi yeni yere göre.

## 8 Ara 14:30 — Gündüz kontrolü (kullanıcı: "her şey yolunda mı, zarara doğru gidiyoruz"); KURAL DEĞİŞMEDİ
- Para: spot zincir↔defter −0,0008 SOL, park USDC eşleşiyor; HL 212,84 $ ↔ defter −0,07 $; 20/20 pozisyon, 20/20 yedek stop; ERROR 0.
- Gerçek dönem (15 Kas+): spot 3,1656 -> 2,873 SOL (işlem −0,298 SOL = −22,4 $; SOL fiyatı −32,4 $); kaldıraç 246,79 -> 212,8 $
  (kopya dönemi −17,4 $, trend −23,1 $ kapanan + ≈ +6 $ açık). Trend başından (6 Ara 22:40, 230,0 $) −17,2 $ (−%7,5); geriye testte ×3
  için en büyük düşüş −%38,7 -> beklenen aralıkta. Kayıp kaynağı: 7 Ara 22:20 aylık liste değişimi 4 bacağı kapattı (ALGO −5,86 vb.,
  toplam −8,0 $; zarar zaten açıktaydı, kapanış yalnız gerçekleştirdi), iki yedek stop (STRK −4,1, XMR −4,2), yön dönüşleri. 17/20
  short, BTC trend girişinden beri +%2,9. AAVE short −%8,4, tasfiyeye %6,1 -> yedek stopa en yakın.
- Spot kuraklığı (kör nokta bayrağı, 31 sa açılış yok): arıza değil. 7 Ara 16:20 düzeltmesinden beri kaçan adayı 3 (hepsi yenilenen
  teklifte %60 tavan / 20 sn dışında kaldı; gölgeleri −43 / +73 / −49). Kaçan cebi toplam n23 +0,184 SOL. Ret nedeni kümelerinin hepsi
  7 günde gölgede eksi (olcum_red_firsat).
- Performans: 13 saatte 10 olay döngüsü kilidi (en uzun 2,6 sn: `defter='lab'` kaldıraç sorgusu). lab_kaldirac kapalı olduğu halde
  1.660 açık kaldıraç lab pozisyonu tabloda duruyor ve her turda okunuyor. Yedek stop borsada olduğu için para riski yok; düzeltme önerildi.

## 8 Ara 14:55 — Kaldıraç lab okuması olay döngüsünden çıktı (kullanıcı: "düzeltmeleri yap")
- DÜZELTME (14:30 notuna): kaldıraç lab'ı KAPALI DEĞİL; 'Kurallar' sayfasındaki "kapalı" yalnız canlı kuralı gösterir. Gölge ölçüm
  katmanı çalışıyor (günde ~2.500 gölge açıp kapatıyor); 1.650 açık gölge bayat değil, canlı ölçüm -> kapatılmadı, silinmedi.
- Kilit dökümü kaynağı gösterdi: `kaldirac/lab.py izle()` her 30 sn'de açık gölgelerin tamamını (2 MB durum_json) olay döngüsünde
  okuyordu (0,9–2,6 sn; bugünkü 'olay döngüsü kilitli' uyarılarının çoğu). Okuma artık `asyncio.to_thread` ile iş parçacığında.
  Yarış koruması (28 Kas'taki bayat satır hatası tekrarlanmasın): okuma sürerken `olay()` trader kapanışı / azaltmasıyla dokunduğu
  satırları `_kirli` kümesine yazar; izle() o satırları bu tur atlar (30 sn sonra taze okunur).
- Test: `tests/test_8ara_kal_lab_okuma.py` (8; koruma kaldırılınca 'kollar kapalı kaldı' testi kırılıyor). Toplam 116 dosya / 2459 test.
- İzleme: motor.log'da `defter='lab'` kaldıraç sorgusu yavaş DB uyarısı kaybolmalı; kalan kilitler (kasa_seri, COUNT) ayrı bakılacak.

## 8 Ara 16:10 — Spot baştan: işlem sayısını kârlı artırmanın yolu var mı (kullanıcı: "hala işlem açılmıyor, kârlı olacak şekilde artırmanın yolu var mı"); KURAL DEĞİŞMEDİ
- Huni (7 g alım sinyali): küçük alım 10.622 · ilk alım değil 10.170 · ön eleme 8.561 · onay yaşı bilinen 502 · düşük puan 276 · diğerleri < 100;
  açılan 25 (kaçan 23, onay 1, likidite 1). Son gerçek açılış 7 Ara 07:40. Arıza yok.
- Gerçek Jupiter teklifli gölge ('kopyab', trader'la çık), 30 g, 12.102 kapalı gölge: ret nedenlerinin hiçbiri en iyi 3 token çıkınca artıda değil
  (küçük alım −%7,7 n7431 · ön eleme −%7,9 n3610 · onay yaşı −%8,5 · bant üstü −%12,7 · genç havuz / düşük likidite ort + ama top3 hariç −%23 / −%12).
  Açılan kaçan cebi de gölgede +%5,4 ama top3 hariç −%7,4. 'dipq' (dipte gerçek teklif) bütün nedenlerde eksi.
- Kesit taraması (scratch d.py/e.py): 12 özellik (fark, Jupiter oranı, likidite, 5 dk/1 sa/24 sa değişim, hacim, mcap, havuz yaşı, puan, alım $,
  alım/satım oranı), tek tek beşte bir dilim + ikili üçte bir dilim = 618 kesit; ilk yarıda (zaman) en iyi 3 token hariç VE token ortalaması
  artı olan kesit SAYISI 0. Yani kopya sinyalinde, bizim alabildiğimiz fiyatta, gevşetilince kâr getirecek bir köşe yok.
- Kopya dışı yol: Solana coinlerinde "yükselişteyse tut, değilse USDC" (canlı trend oyu 6..40 g, geçiş başı %0,3 maliyet, HL günlük, 26 coin):
  dolar cinsinden 180 g +%1 · 365 g −%18 · 500 g −%52 (tutmaktan iyi ama para kaybettiriyor); 7 büyük coin 180 g +%19 / 365 g −%4 / 500 g −%40;
  yalnız SOL 180 g +%28 / 365 g +%4,5 / 500 g −%21 (bu zaten SOL korumasıyla canlıda). Şu an kuralın long dediği coin 0-2 -> bugün işlem de getirmez.
- Sonuç: spotta işlem sayısını kârlı artıracak ölçülmüş yol YOK; kuraklık piyasanın ve kuralın doğal sonucu (spot short açamaz, piyasa düşüşte).
  Kaçan cebi (gerçek n23 +0,184 SOL) ve SOL koruması sürer. Kenar iki yönlü trendde (kaldıraç); boştaki spot kasasını oraya taşımak kullanıcı kararı.

## 8 Ara 21:30 — Kaldıraç neden zararda + spot ikinci tur (kullanıcı: "kaldıraç neden zarar ediyor, işlemleri kontrol et; spot için gerçekten mi yol yok"); KURAL DEĞİŞMEDİ
- Trend (6 Ara 22:40'tan beri) kapanan 13 işlem −27,2 $: yedek stop 4 işlem −16,8 $ (XMR −4,24 · STRK −4,31 ve −4,12 · ENA −4,10; her biri
  fiyatta ≈ −%12 = 5x'te teminatın ≈ %60'ı) · liste değişimi 4 işlem −8,0 $ (ALGO −5,86) · yön dönüşü 5 işlem −2,5 $. Açık 20 bacak
  çoğu short ve hafif artıda. Kaybın ~2/3'ü yedek stop: yükselen 4 coin (XMR, STRK, ENA) short'u / long'u stopa götürdü.
- Aynı dönemin geriye testi (olcum_trend_karsi_olgu, ×3 / 5x, 9 bakış, eski 20 coin): −%6,3 (230 -> 215,6 $, 3 yedek stop, DD −%10).
  Canlı ≈ −%7,5 -> canlı model gibi davranıyor; arıza / yürütme kaybı yok. Fark ≈ liste değişimi ve STRK'nin ikinci stopu.
- Stoptan hemen sonra aynı yöne yeniden açma (STRK 5 dk, ENA 8 dk sonra): 180 g testte "ertesi güne bekle" daha kötüydü (+%146 ↔ +%158, 6 Ara).
- Spot ikinci tur: (1) giriş farkı en düşük dilimde (< %4, n1577) bile 'kopyab' −%8,1 (top3 hariç) -> hız / daha iyi fiyat kurtarmaz; sorun
  fiyat değil, trader'ın aldığı token'ın sonrasında düşmesi. (2) Gerçek giriş maliyetiyle düzeltilmiş çıkış kolları (ana, stop30, tp_erken,
  süresiz, ana2x) kopyab'dan da kötü (−%10..−%17). 'dipq' (dipte gerçek teklif) −%12. Spotta kârlı işlem artırma yolu yine yok.
- Bağlam: aynı kural son 30 g (8 Kas'tan, hacim evreni 20) +%88,8, DD −%21,2, 5 yedek stop; 180 g önceki ölçüm +%241 / DD −%37.
  Şu anki −%7,5 bu dağılımın içinde; kâr ayları da 2–3 günlük stoplu geri çekilmelerle geliyor.

## 8 Ara 22:50 — Kasa eğrileri yalnız kapanan işlemlerden, spotta SOL dahil (kullanıcı: "spotta SOL da grafiğe dahil olsun, geçmişten bu yana; ikisinde de sadece kapalı işlemlere göre; ana grafiği de uyarla")
- Yeni `etre2/kapanan_seri.py`: eğri = yatırma / çekim (kasa_hareket) + kapanan işlemlerin neti (gelen − maliyet − ücret − fonlama), kapanış
  anında. Spot SOL defteri o anın SOL fiyatıyla (kasa_seri.sol_usd) $'a çevrilir; SOL koruması parktayken çıkan SOL yerine park USDC sayılır
  (islem 'tx_koruma' takaslarından geçmişe dönük). Toplam = iki masanın spot damgalarındaki toplamı. Son nokta 'şimdi'. Açık işlemler
  maliyetinden sayılır; zincir farkı (kira iadesi / gaz, şu an +1,62 $) eğride yok.
- `durum._seri_tum` / `_seri_toplam` bunu kullanır; iki masada `seri_birim` USD, yeni `seri_taban` = net yatırılan $. Panel (terminal.js, canli.js)
  ve Telegram (sayfa.py, kart.py, mobil.py) artık eğrinin sonuna canlı kasayı eklemez; uçtaki yüzde eğrinin kendi sonu / yatırılan.
  Başlıktaki "Toplam varlık" ve masa kasa rakamları canlı kalır (açık K/Z dahil) — eğri ile aradaki fark = açık K/Z + zincir farkı.
- 15 Kas -> şimdi: spot 225,8 -> 174,7 $ (kapanan −0,246 SOL + SOL 71,3 -> 60,4) · kaldıraç 246,8 -> 202,2 $ · toplam 472,6 -> 376,8 $.
- Test: test_8ara_kapanan_seri (10); test_20kas_toplam ve test_24kas_tur4 yeni tanıma göre güncellendi; hepsi 117 dosya geçti.

## 9 Ara 00:05 — Gece kontrolü (kullanıcı: "sistemi incele her şey yolunda mı"); KURAL DEĞİŞMEDİ
- Para: spot zincir↔defter −0,0008 SOL, park USDC 125,05 eşleşiyor; HL 210,88 $ ↔ defter −0,16 $; 20/20 pozisyon, 20/20 yedek stop; ERROR 0.
  Telegram 3 dk önce gönderdi, takılı emir / durum yok, trend hedefi 20 coin ile birebir (uyuşmayan 0).
- Kaldıraç: son 24 sa kapanış 0; 20 açık bacak (18 short) açık K/Z +9,8 $; pozisyon değeri kasanın 3,22 katı (hedef ×3).
  Yedek stopa en yakın: ENA short (21:12 açıldı, −%7,6, stopa %4,1) ve AAVE short (−%6,0, stopa %5,6). Hepsi birden stoplanırsa ≈ −101 $.
- Spot: 1 kapanış (kaçan cebi, GA2c… +%33,4 = +0,052 SOL; zirvenin %60'ı). Kaçan cebi n24 +0,236 SOL. Kaçanlar listesinde küçük alım
  reddi gölgede n123 ort −%13,3 -> ret doğru.
- Performans: 14:55 düzeltmesinden sonra 15–21 arası yavaşlama neredeyse yok; 22:00–23:00 ve 23:30–00:00 kümeleri dış okuyucularla
  (oturum testleri / analiz ve kontrol araçları 2,4 GB DB'yi okurken) çakışıyor; kilitler ~1 sn, para riski yok.
- Devre kesici iki masada DURDUR diyor (kaldıraç 7 g −%21, spot 30 g −%8,4 çoğu SOL fiyatı); tavsiye, motora bağlı değil.

## 9 Ara 00:20 — Kaldıraç bakiye sayımı olay döngüsünden çıktı (kullanıcı: "sorguyu olay döngüsünün dışına taşı")
- `motor.bakiye_guncelle` her turda `SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND gercek=1 AND durum IN (...)` çalıştırıyordu
  (akşam en sık yavaş sorgu, 0,7–3 sn). Sonuç yalnız Hyperliquid hesap değeri 0 okunduğunda kullanılıyordu. Artık sayım yalnız v <= 0
  iken ve `asyncio.to_thread` ile (`Motor._kal_acik_gercek_say`) yapılır; davranış aynı (v > 0 iken iki koşul da bos_hesap'a bakmaz).
- Test: `tests/test_9ara_bakiye_sayim.py` (7: v > 0'da sayım yok · 0 okumasında sayım iş parçacığında · açık pozisyon varken kasa korunur ·
  5 dk boş hesap kasayı 0 yapar). test_10kas_gercek sahte motoruna yöntem eklendi. Toplam 118 dosya / 2476 test geçti.
- İzleme: motor.log'da bu COUNT sorgusu yavaş DB uyarısı kaybolmalı; kalan sık olanlar spot lab açık okuması ve kasa_seri / SUM net.

## 9 Ara 00:50 — Yedek stop ↔ yalnız tasfiye ölçümü (kullanıcı: "evet, yedek stoplu ve tasfiyeli karşılaştır"); KURAL DEĞİŞMEDİ
- `olcum_trend_karsi_olgu.py` yeni `--stop_oran` (yedek stop likidasyon mesafesinin payı; canlı 0,8; 1,0 = yedek stop yok, tasfiyede izole
  teminatın tamamı gider). Canlı ayarla: 10 Haz -> bugün, kasa 230 $, ×3, 5x, hacim evreni 20, 9 dönem oyu (6–40 g), 12 sa.
- 0,8 (canlı): +%284,9 · DD −%31,9 · getiri/DD 8,93 · 23 stop. 1,0 (yalnız tasfiye): +%272,5 · DD −%31,8 · 8,58 · 10 tasfiye.
  0,6 (daha sıkı): +%248,4 · DD −%31,9 · 7,78 · 60 stop. Büyük kazançlar (+%30 üstü 21 bacak ≈ +1390 puan) üç kolda aynı.
- Sonuç: canlı ayar en iyisi; yedek stopu kaldırmak 12 puan, sıkılaştırmak 36 puan kaybettiriyor. Fark tek 6 aylık dönemde ve küçük;
  stop kâr kaynağı değil, tasfiyenin tam teminat kaybını ≈ %60'a indiren sigorta. Ayrıca motor çökse de borsada durur.

## 9 Ara 08:30 — Trend ↔ kopya, aynı dönem (kullanıcı: "trende geçtik geçeli eksiye gidiyoruz, trader takibi daha mı iyiydi"); KURAL DEĞİŞMEDİ
- Trend dönemi (6 Ara 22:40 -> 9 Ara 08:19, 2,4 gün): kaldıraç kasası 228,85 -> 214,96 $ (−13,9 $, −%6,1; açık K/Z dahil). Kapanan trend
  işlemleri −29,7 $ (yedek stop 4: −16,8 · liste 4: −8,0 · yön dönüşü 6: −5,0); geçişte kapatılan 9 kopya +1,05 $; açık 20 bacak ≈ +10 $.
- Aynı dönemde son seçimdeki 57 trader'ın kopya gölgesi ('ana' kolu, kapanan n187, 33 coin): teminata göre ort −%0,52, fiyat −%0,07
  GA[−0,56, +0,56] -> ≈ sıfır. Kopya ≈ 80 işlem × 18,7 $ boyla açılsaydı tahmini −2..−8 $. Bu 2,4 günde kopya muhtemelen daha az kaybederdi.
- Ama kopya kendi canlı döneminde (15 Kas–6 Ara, 336 işlem) gerçek −18,4 $ (−%7,5); aynı dönemde gölgesi artıdaydı (29 Kas–6 Ara n1282 +%1,4
  teminat) -> gerçek kopya gölgesinin altında kaldı (boy zamanlaması −30 $, gölge ↔ gerçek farkı). Trend canlı −%6,1, aynı dönemin geriye
  testi −%6,3 (8 Ara 21:30): model gibi davranıyor; geriye testte en büyük düşüş −%32, 2–3 günlük stoplu geri çekilmeler olağan.
- Sonuç: 2,4 günlük pencere iki yöntemi ayırmaya yetmez. Kopyaya dönüş önerilmedi; ölçüm scratch kopya_trend2.py.

## 9 Ara 08:57 — Kasa tavanı kaldırıldı (kullanıcı: "10.000 $ sınırını kaldır, orada da büyümeye devam etsin")
- `boyut.tavan_kasa_usd` 0 = sınırsız: yeni `Kasa.tavan_usd()` (0 -> sonsuz) tutar / islem_usd / spot_islem_sol / fazla_usd'de kullanılır;
  `kal_cekim.tampon_usd` artık 0'ı 10.000'e çevirmez. Ayar kapısı 0 ya da 100..100.000.000 kabul eder (0 < v < 100 ret).
- Sıra: kod (erteleme dosyasıyla) -> 2487 test -> motor 08:56 yeni kodla başladı -> settings.json boyut.tavan_kasa_usd 0 (08:57 sıcak yüklendi).
  Eski kod 0'ı "tavan 0 $" sayıp boyu sıfırlardı; bu yüzden ayar yeniden başlatmadan SONRA değişti. Yedek: scratchpad settings_yedek_9ara.json.
- Kaldıraç trend boyu artık sınırsız bileşik (coin başı kasa × 3 / 20, açılış anında). Spotta ayrıca spot.maks_islem_usd (500 $) ve
  havuz likiditesi payı sürer. Büyük kasada kaldıraçta likidite tavanı yok: kasa ≈ 100.000 $ (coin başı 15.000 $) olmadan konu değil.
- Test: tests/test_9ara_tavan_sinirsiz.py (11).

## 9 Ara 09:10 — Ani BTC hareketine erken tepki ölçümü (kullanıcı: "bitcoin birden yükselirse trend dönüşü okunana kadar işlemler patlamasın"); KURAL DEĞİŞMEDİ
- `olcum_trend_karsi_olgu.py` yeni `--sok X,S` (BTC son S saatte en az X oynarsa, 12 sa beklemeden tepki; dönem başına bir kez) ve
  `--sok_mod oku` (yönü hemen yeniden oku, dönenleri çevir) | `kapat` (BTC'ye ters bacakları kapat, sonraki okumaya kadar açma). Saatlik kapanışla.
- 10 Haz -> bugün, canlı ayar (×3, 5x, 9 dönem, 12 sa, hacim 20). Bizim liste: yok +%286 · oku 3%/1sa +306 · 4%/2sa +309 · 5%/4sa +316 ·
  7%/12sa +296 (DD hepsinde −%31,9; yedek stop 23 -> 20–21). Kapat: +238..+322, DD −%33,3..−33,8 (dağınık).
- Seçilmemiş 20 coin (hacim 21–40): yok +%125 · oku +140,5 / +140,6 / +137,6 / +139,8 (DD −42,4 aynı) · kapat +115..+161 (dağınık).
- Sonuç: "oku" 8 kolun 8'inde kuralsızdan iyi (+10..+30 puan), düşüşü artırmıyor; "kapat" tutarsız. Aday 4%/2 sa (iki evrende de üst sırada).
  Sınır: yalnız trend oyu gerçekten dönen coinler çevrilir; dakikalar içindeki ani sıçramayı yedek stop karşılar. Tek 6 aylık dönem.
  Canlıya alma kullanıcı kararına sunuldu.

## 9 Ara 09:45 — BTC şokunda erken trend okuması CANLIDA (kullanıcı: "ekleyelim")
- `kaldirac/trend.py` `Trend._sok`: dönem içinde (5 dk turu) BTC anlık fiyatı, kapanışı en az trend_sok_saat önce olan son saatlik mumdan
  en az trend_sok_pct uzaksa yön hemen yeniden hesaplanır, dönenler esitle ile çevrilir; hedefe 'sok' kaydı (dönem başına bir kez),
  olay "Trend erken okuma — BTC 2 saatte ±%x: ..." (Telegram). Yeni ayarlar `kaldirac.trend_sok_pct` (varsayılan 0 = kapalı; sınır 0..0,5)
  ve `trend_sok_saat` (2; 1..48). Canlı: 0,04 / 2 (09:45 sıcak yüklendi; motor 09:45 yeni kodla başladı). Kanıt: 9 Ara 09:10.
- Test: tests/test_9ara_trend_sok.py (10). Toplam 120 dosya / 2497 test.

## 9 Ara 10:00 — Kasa büyüyünce açık trend bacaklarını büyütme ölçümü (kullanıcı: "kasa büyümüş olacak ama işlem boyutları küçük kalacak, büyütmek işe yarar mı"); KURAL DEĞİŞMEDİ
- `olcum_trend_karsi_olgu.py` yeni `--buyut E` (zamanlı okumada bacak değeri hedefin — kasa × 3 / n — 1/(1+E) altındaysa hedefe büyüt; ortalama
  giriş, yedek stop yeni ortalamadan) ve `--buyut_mod iki` (hedefin 1+E üstündeyse küçült de). Canlı ayar + şok 4%/2 sa, 10 Haz -> bugün.
- Bizim liste (taban +%310, DD −31,9, getiri/DD 9,73): büyüt %10 +367 (DD −39,9, 9,19, 392 büyütme) · %25 +358 (−38,9, 9,18, 172) ·
  %50 +310 (−35,0) · %100 +318 (−33,3, 9,56). İki yönlü: %10 +214 · %25 +264 · %50 +314 (küçültme zarar ediyor).
- Dış 20 coin (taban +%141, DD −42,4, 3,33): büyüt %10 +251 (−45,1, 5,58) · %25 +227 (−44,4, 5,12) · %50 +190 (−42,4) · %100 +157.
  İki yönlü +168 / +179 / +195.
- Sonuç: yalnız büyütme iki evrende de getiriyi artırıyor (bizimde +48 puan, dışta +86..+110 puan, %25'te); bedeli daha derin düşüş
  (bizimde −32 -> −39). Kazanan trendde maruziyeti hedefte tutmanın etkisi; kâr kaldıraçla birlikte artıyor. Küçültme yararsız.
  Uygulama notu: 215 $ kasada coin başı ≈ 32 $; %25 büyütme ≈ 8 $ < HL en küçük emir 10 $ -> küçük kasada fiilen ≈ %35+ eşik.
  Canlıya alma kullanıcı kararına sunuldu.

## 9 Ara 12:15 — Senaryo simülatörü + oynaklığa göre risk eşitleme CANLI (kullanıcı: "geçmişin tersi olsa da kazandıracak sistemler"; "ENA, STRK sürekli stop oluyor"; "riski oynaklığa göre eşitleyelim, dinamik, sına önce")
- Teşhis: 5x'te bütün coinlerde yedek stop fiyatta ~%12 uzakta; günlük oynaklık STRK %13 / ZEC %6,8 / ENA %5,1 ↔ BTC %3,2. STRK stopu
  1,2 günlük oynaklık uzakta (BTC 3,8). Trend döneminde STRK long iki kez stop, aynı yönde yeniden açıldı (yön doğru, stop öldürdü).
  Coin eleme reddedildi (geçmişe bakar; liste aylık değişir).
- `olcum_trend_karsi_olgu.py` yeni: `--senaryo` gercek | ayna (fiyat ters) | ters (zaman ters) | ayna_ters | sentetik:<tur>:<tohum>
  (rastgele yukari asagi testere sicrama cokus rejim; ortak piyasa etkeni + coin gürültüsü, coin oynaklığı gerçekten) · `--risk_esit K`
  · `--risk_yenile` · `--notr N` (piyasa-nötr) · `--testere X,G` · `--min_notional` (HL 10 $ tabanı) · `--bit` (sabit son) · kaldıraç
  tamsayı, teminat yetmezse açılmaz (canlı nakit_yok). Çıktı `SONUC|` satırı. Izgara: 11 kural × 76 senaryo (4 gerçek türev + dış 20
  coin gerçek/ayna + 7 sentetik × 10 tohum), canlı ayar (×3, 5x, 12 sa, şok 4%/2 sa).
- Sonuç (canlıya karşı, 76 senaryo, kazanılan / ort. log getiri farkı / medyan DD): risk K 2,5 (5x tavan) 46/76 +0,10 −70 ·
  K 3 (5x) 40/76 +0,13 −71 · K 4 / 5 teminat yetmiyor (yüzlerce–binlerce ret; fiilen küçük boy) · testere freni 42/76, bizim listede
  getiriyi yarıya indiriyor (+402 -> +208) · piyasa-nötr 6+6 gerçek veride çöküyor (−59..+27), yalnız testere / sıçramada iyi ·
  risk+yenile ek kazanç yok. Gerçek türevlerde K 2,5: +375 / ayna +330 / ters +71 / ayna_ters +18 / dış +140 / dış ayna +196
  (canlı +402 / +301 / +76 / −1 / +140 / +190); yedek stop sayısı 15 -> 5, 20 -> 7, 37 -> 18. Sentetik aşağı / rejim / sıçramada
  10 tohumun 7–9'unda üstün.
- Uyarı (açık bulgu): sentetik testere ve sıçrama-dönüş senaryolarında ×3 maruziyetle her kural −%90..−%100; risk eşitleme bunu
  çözmez. Trendin zayıf olduğu uzun testere dönemi sistemin asıl riski.
- CANLI 12:15: `kaldirac.trend_risk_k` = 2,5 (ayar.py varsayılan 0, sınır 0..10). Her yön okumasında coin başı 30 g günlük oynaklık
  ölçülür (trend_hedef.sig; dinamik), kaldıraç = yedek stop ≈ 2,5 σ (tamsayı, aşağı, en çok maks_kaldirac 5 / coin tavanı − 1),
  boy ∝ 1/σ, toplam brüt yine kasa × 3. Yalnız YENİ açılışlar (yön dönüşü, stop sonrası, liste değişimi); açık 20 bacak dokunulmadı.
  Kod: trend.oynaklik / risk_kaldirac / risk_paylari / Trend.risk_plan; masa.trend_ac(oran, lev). Test tests/test_9ara_trend_risk.py (9+1).
  121 dosya / 2506 test geçti.
## 9 Ara 12:55 — Açık bacaklar risk eşitlemeye taşındı + "sistemi kontrol et" (kullanıcı: "aç evet, sonra genel olarak sistemi kontrol et")
- TAŞIMA 12:24: tek seferlik `kaldirac.trend_risk_tasi` (True -> trend turu kaldıracı plandan farklı bacakları kapatıp aynı yönde yeni kuralla
  açar, sonra kendini False yapar). Taşınan 7: HYPE 2->5x · NEAR 4->5x · PUMP 5->4x · STRK 1->2x · VVV 2->4x(!) · ZEC 5->3x · kPEPE 5->4x;
  kapanış neti +7,2 $ (çoğu kârdaki short). STRK long 12:21'de taşımadan önce eski 4x yedek stopunda kapandı (−4,13 $).
- HATA BULUNDU VE DÜZELTİLDİ (gerçek para riski): motor 12:23'te HL meta okuyamadan başladı (hl_meta boş, döngü 5 dk sonra) -> açılışlar
  coin tavanı 20x varsayımıyla: VVV (HL tavanı 3x) borsada 3x açıldı, defter 4x; defter likidasyonu 28,32, HL 26,42 -> yedek stop
  (%18) GERÇEK LİKİDASYONUN (%14,3) ÖTESİNDE. HYPE / NEAR stopu likidasyona 0,2 puan. Ayrıca defter likidasyonu hiç HL'den
  güncellenmiyordu (15 bacakta HL likidasyonu %0,5+ daha yakın) ve konmuş stop hiç yenilenmiyordu.
  Düzeltme: (1) `Motor.hl_meta_dbden` — başlangıçta meta okunamazsa son kayıt (hl_varlik) · (2) `masa._giris` gerçek modda coin tavanı
  bilinmiyorsa açılış yok ('meta_yok') · (3) `Motor.kal_liq_esitle` (hesap_mutabakat, 10 dk) HL likidasyon / kaldıracını deftere yazar,
  %0,5+ değiştiyse stopu iptal eder · (4) `masa._bs_kaymis` stop turu (dakikada bir) borsadaki tetik güncel likidasyondan %0,5+
  saptıysa yeniden koyar (mutabakat ↔ stop turu yarışı VVV'yi eski tetikle yeniden koymuştu). 12:47: 20/20 stop HL likidasyonunun
  %80'inde (doğrudan HL'den doğrulandı). Test tests/test_9ara_liq_esitle.py (10), 122 dosya / 2517 test.
- KONTROL (aksam_kontrol + tam_kontrol + kor_nokta + olcum_red_firsat, 12:24): para mutabakatı temiz (spot −0,05 $, kaldıraç −0,34 $).
  HL 206,72 $, 20 bacak, brüt 609 $ (kasa 2,95×), net dolar yönü −478 $ (18 short). Trend döneminde kapanan 22 işlem −26,54 $;
  bunun −20,89 $'ı 5 borsa yedek stopu (kayma ort +0,21 puan: stoplar doğru çalışıyor, zarar stopların sıklığından -> risk eşitleme).
  Geriye test aynı dönem (6 Ara 22:00 ->) −%5,8 (−13,3 $) ↔ canlı −%9,8 (−22,5 $); fark büyük ölçüde 7 Ara liste değişimi (ALGO,
  XPL, FARTCOIN çıkışı ≈ −8 $). Devre kesici DURDUR (7 g −%22, 30 g −%21; tavsiye, kopya dönemi sonu dahil).
- HL hataları (8 ERROR: hl_meta, kal_trend, hesap_mutabakat; "HL ...: None") yalnız 08:29–08:49 ve 11:55–12:10 = BENİM paralel
  geriye testlerim. Neden: olcum_trend_karsi_olgu fonlama önbelleği sonradan listelenen coinde hiç tutmuyordu, her koşu HL'den
  yeniden çekiyordu (aynı IP, motorla ortak hız sınırı). Düzeltildi (bir günden yeni önbellek yeter). Ders: HL'ye giden aracı
  paralel koşmadan önce önbelleği tek koşuyla ısıt.
- Diğer: pump akışında 04:44'ten beri HTTP 413 yeniden bağlanma reddi (108 kez) — sinyal akışı etkilenmemiş (zincir-pump / akis saatlik
  sayıları önceki günlerle aynı). FOMO API kredisi bitik (bilinen, 28 Kas). aksam_kontrol "disk 0 GB" motor yeni başlamışken ölçüm
  yok demekti (gerçek 31,7 GB boş) -> artık "ölçülmedi" yazar. kor_nokta 5. bölüm trend bacaklarını görmüyordu (trader_id>0) ->
  düzeltildi, borsa yedek stopu dolum kayması satırı eklendi.
## 9 Ara 13:40 — "Kaldıraç ilk günlerde kazandırıyordu, ne oldu, o sistem artık çalışmaz mı?" (kullanıcı) + kopya gölgesi yeniden açıldı
- Kasa (HL): 15 Kas 246,8 -> 28 Kas 261,0 (zirve) -> 4 Ara 259,7 -> 5 Ara 231,4 -> 6 Ara 225,8 (trend geçişi) -> 9 Ara 205,3.
  Gerçek kopya kapanan: 15–28 Kas short n106 +21,59 $ / long n66 −7,13 $ (BTC düşüyordu) · 29 Kas–6 Ara long n75 −25,65 $ / short n98
  −6,19 $; 5 Ara tek gün −20,17 $ (long −34,3: düşüş + LIT tasfiyesi). Kopyanın BTC'den arındırılmış getirisi işlem başı −%0,19
  (n337, kontrol_risk alfa) · boy zamanlaması −29,95 $ (eşit boyla +12,57 $; boy 7,2 -> 9,5 $ getiri düşerken büyüdü).
  Okuma: ilk kâr düşen piyasada short ağırlığından; trader seçimi kendi başına artı üretmedi.
- Kopyanın gölgesi (seçili trader sinyalleri, 'ana' kolu): 2–6 Ara n403 fiyat getirisi +%0,12 (long −%1,54 / short +%1,38);
  6 Ara 23:30 sonrası yalnız n20 ≈ 0 — çünkü secim_ana kapanınca seçim hiç hesaplanmadı, 8 Ara'dan beri 'secili' etiketi 0 (sessiz ölü iş).
- DÜZELTİLDİ 13:28: `kaldirac.secim_golge` (varsayılan True) — seçim trend modunda da 30 dk'da bir hesaplanır, gölge 'secili' etiketi sürer;
  gerçek seçim girişi yine yalnız secim_ana ile (masa.sinyal). 13:36 ilk hesap: 79/810 trader (+41 bant), 54 coin. Seçili trader'lar hızlı
  izleme katmanına alınmıyor (o da secim_ana'ya bağlı) -> gölge girişleri 300 sn katmanından, gecikme biraz büyük.
  Test tests/test_9ara_secim_golge.py (5); 123 dosya / 2522 test.
## 9 Ara 16:10 — TREND GÖLGE DEFTERİ (ileriye dönük kâğıt ölçüm; kullanıcı onayı "Evet")
- Eksik bulundu: trend kuralının hiç gölgesi yoktu (kopya gölgesi günde ~2.400, spot ~1.350 işlemle sürüyor; lab'da trend bacağı 0).
- `araclar/trend_golge.py`: 6 kol aynı fiyatlarla, yalnız 9 Ara 15:00 SONRASI sayılır (sim 20 gün ısıtılır, testere geçmişi dolsun):
  canli (risk eşitleme K=2,5) · esit_boy (8 Ara kuralı) · testere (14 g'de 3 dönüş -> boş) · notr6 (6 long / 6 short) · sok_yok ·
  dis20 (seçmediğimiz 20 coin: hacim sırasında canlı listede olmayan ilk 20). Kurallar ve listeler `veri/trend_golge_ayar.json`'da
  DONDURULDU (değiştirilmez). Ayrıca gerçek HL kasası aynı saatlerde (sim'de t saatinin fiyatı = mum kapanışı t+1 sa; gerçek de
  hizalı, başlangıç kasası 16:00'daki 194,01 $) ve kopya gölgesi (seçili trader, 'ana' kolu × 9,16 $ teminat, 13:36'dan beri).
  Her koşu `veri/trend_golge.jsonl`'e satır ekler. Kollar sırayla koşar (HL önbelleği ilk kolda tazelenir).
- `aksam_kontrol.py` 5b bölümü bunu çalıştırır; ≥1 gün sonra gerçek, sim 'canli'dan 3 puandan fazla gerideyse SARI bayrak.
- 15:00–16:00 arası kasa 205,19 -> 194,01: ENA / kPEPE 15:00'te short'a döndü, piyasa yükseldi (açık bacakların değer kaybı, hata değil).

## 9 Ara 16:50 — "Batıyoruz" (kullanıcı) · durum + stop sonrası bekleme sınaması
- Kaldıraç 189,7 $: trend başından (6 Ara 225,8) −36 $ (−%16), 15 Kas'tan −57 $. BTC 40 g'de −%36 düştükten sonra 3 g'de +%6,4 tepki;
  bizde 19 short / 1 long, net short ≈ 600 $ (kasa ×3,2) = tek bahis. Yön okumaları hâlâ aşağı (BTC 6 g önceden bile −%3,8).
  Stoplara uzaklık: AAVE/HYPE/XMR %4–5, hepsi %12 içinde; hepsi çalışırsa ek ≈ −58 $.
- Sınandı ve REDDEDİLDİ: borsa stopundan sonra bir sonraki okumaya kadar bekleme (--stop_bekle): 35 senaryoda 16 kazanç, fark gürültü.
  Stop sonrası yeniden giriş kaybın kaynağı değil.
- Simülatörün kendi geçmişi: aynı kural ×3'te gerçek veride en büyük düşüş −%34, ters çevrilmiş verilerde −%48/−%49, sentetik
  testere / sıçrama / rejim senaryolarının çoğunda −%70..−%100. Şu anki −%16 kuralın beklenen düşüşü içinde; risk boy (×3) kaynaklı.

## 9 Ara 17:15 — "Bu iyi bir sistem değil, batacağız" (kullanıcı) · kasa çarpanı ×1 / ×2 / ×3 ızgarası (35 senaryo, canlı kural)
- Gerçek veri ailesi (gerçek, ayna, ters, ayna_ters, dış 20): üç çarpan da hepsinde kârda. En büyük düşüş ×1 %15–19 · ×2 %25–35 · ×3 %34–49.
  Getiri: gerçek ×1 +%104 / ×3 +%383; ayna_ters ×1 +%22 / ×3 +%37.
- Sentetik 30 senaryo (yükseliş, testere, sıçrama, rejim, düşüş, rastgele): kârda ×1 13 · ×2 8 · ×3 8; %90+ kayıp ×1 0 · ×2 4 · ×3 9;
  kasanın yarısından fazlası gitti ×1 9/35 · ×2 24/35 · ×3 26/35 (35 senaryonun tamamında).
- Okuma: yön kuralı gerçek fiyat yapısında (ters çevrilse de) kazanıyor; trendsiz / testere piyasada kaybediyor. Batma riskinin kaynağı ×3:
  aynı kuralda ×1 hiçbir senaryoda sıfırlanmıyor (en kötü sıçrama:2 −%85), ×3 dokuzunda sıfırlanıyor. Karar kullanıcıda (çarpan).
- 17:20 KARAR (kullanıcı): ×3 ile devam (	rend_kat değişmedi). Çarpan yeniden önerilmeyecek.

## 10 Ara 04:00 — EtreV3 denetimi + V3'ün iki boy mekaniği V2 simülatöründe sınandı (kullanıcı: "Evet, başlat"); KURAL DEĞİŞMEDİ
- EtreV3 (yan proje, `../EtreV3`) salt okunur denetlendi: backtestte V3 brüt ~1–1,5× iken V2 tabanı ×3 (haksız kıyas); net yön tavanı
  hiç bağlamıyor, "4σ" stop fiilen yedek stopun 0,88'i (~2,6–3,1σ), dd_tiers etkisiz; fonlama 8× eksik (saatlik oran 8'e bölünüyor);
  sentetik sonuçlar tek tohum. Canlı yürütmede P0 eksikler (mutabakat yok, emir-sonra-stop atomik değil, belirsiz yanıt yakalanmıyor,
  kapanışta önce stop iptali, canlıda boy ayarı yok, risk durumu kaydedilmiyor, httpx INFO günlüğünde Telegram tokeni). Taşınmadı.
- `olcum_trend_karsi_olgu.py` yeni çıktı satırı `MARUZ|ort brüt/kasa|en çok|büyütme|küçültme` (aynı riskle kıyas için; kural yok).
- Izgara (canlı kural: 9 dönem, 12 sa, şok 4%/2 sa, risk K 2,5, 5x; 6 Haz–10 Ara; 76 senaryo), kollar gerçek listede AYNI ORTALAMA
  BRÜTE kalibre (canlı ×3 = 2,44×): oy oranıyla boy (`--esik kademeli`, ×8,6) · 12 sa'te iki yönlü boy ayarı (`--buyut 0.25
  --buyut_mod iki`, ×2,61) · ikisi (×3,64).
  - Gerçek liste: canlı +390/−34 · oy +222/−34 (42 teminat reddi) · ayar +269/−35 · ikisi +219/−49.
  - Dış 20 (hacim 21–40, dinamik): canlı +145/−37 · oy +142/−55 · ayar +153/−38 · ikisi +142/−41 — V3'teki "dış 20 üstünlüğü" burada YOK.
  - ters / ayna_ters: oy önde ama binlerce teminat reddi ve daha yüksek brütle (gerçekte açılamaz); ayar ters'te geride, ayna_ters'te önde.
  - Sentetik 70: ayar kötü rejimlerde (aşağı, testere, sıçrama, rejim) 8–9/10 önde, iyi rejimlerde (rastgele, yukarı, çöküş) geride;
    %90+ kayıp canlı 14 ↔ ayar 2. Not: sentetikte ayarın ortalama brütü 2,62 ↔ canlı 2,91 (kalibrasyon gerçek listede yapıldı).
  - Toplam 76: oy 34/76 (log fark −0,25) · ayar 40/76 (+0,34) · ikisi 30/76 (+0,20).
- Okuma: oy oranıyla boy aynı riskte üstün değil (yalnız maruziyeti düşürüyordu). İki yönlü boy ayarı kazanan bacağı küçültüp kaybedeni
  büyüttüğü için testerede korur, gerçek trendde bedel öder (gerçek listede −121 puan) — bir ödünleşim, bedava iyileşme değil. Canlıya alınmadı.
- Test: 123 dosya / 2522 test geçti (ızgara 8 işlemle koşarken bir zamanlama testi bir kez düştü, yeniden koşuda geçti).

## 10 Ara 04:25 — Araştırma (repo / strateji / kodlama / tasarım / yürütme / ölçüm) + Neon danışması + doğrulanan hata düzeltmeleri + dosya düzeni
Kullanıcı: "20'şer repo, fikir, kodlama, tasarım + kendi seçtiğin 2 konu; Neon'a da danış; iyiyse uygula; dosya temizliği; sonunda genel kontrol".
- Araştırma (4 ajan, kaynaklı; depolar YALNIZ OKUNDU, hiçbiri kurulmadı / çalıştırılmadı): 14 depo kodu okunarak (hyperliquid-python-sdk,
  nautilus_trader HL execution, hummingbot, ccxt, freqtrade HL, pysystemtrade, vectorbt, arch, skfolio, pypbo, quantstats, aiolimiter,
  stamina, aiosqlite); 20 strateji + 10 düşünce tarzı (Man AHL, AQR, Carver, Baltas-Kosowski, Goulding-Harvey-Mazzoleni, Daniel-Moskowitz…);
  20 kodlama + 20 tasarım; 20 HL yürütme + 20 ölçüm yöntemi (DSR, PBO/CSCV, SPA/StepM, SPRT, stationary bootstrap…). Çoğu kodlama /
  yürütme önerisi bizde zaten var (httpx WARNING, belirsiz yanıtta yeniden göndermeme + hesapla eşleştirme, cloid, ağırlık sayacı,
  tanınmayan ayar uyarısı, sessiz Telegram, donmuş motor uyarısı). Reddedilen: yedek stopu limit tetik yapmak (hızlı düşüşte dolmazsa
  tasfiye; ölçülen kayma ort. +0,21 puan buna değmez), scheduleCancel (yedek stopları da siler).
- Neon (`veri/dis_goz/derin_20261210_0353/cevap_001_005.md`) iddiaları ayrı ajanla KODDA doğrulandı. Gerçek çıkanlar düzeltildi:
  - `kaldirac/masa.py _giris`: trend girişinde aynı coinde açık / uçuşta (aciliyor, belirsiz) satır varsa `acik_var`. Önceden yeniden
    başlatmada iptal edilen giriş 'aciliyor' kalınca trend aynı coine ikinci bacak açabiliyor, coin_n=2 iki yedek stopu birden iptal
    ediyordu (DB'de trend+trend çifti hiç olmadı; 6 Ara kopya+trend geçişinde 3 çift vardı).
  - `masa.py _borsa_stop_bak`: borsa reddinden sonra bekleme 3600 -> 300 sn; fiyat tetiği zaten geçmişse önceden SESSİZDİ -> saatte bir
    uyarı + olay (otomatik kapatma çıkış kuralı değişikliği olduğu için YAPILMADI, ayrı karar).
  - `kaldirac/trend.py`: tek coinin mum okuma hatası bütün turu düşürüyordu (9 Ara 11:55 / 12:00 canlıda) -> coin başına try, eski yön
    korunur; şok denetimi okuyamazsa şok yok sayılır.
  - `db.py`: `ix_kseri_mod (taraf, mod, ts)` indeksi (kasa_seri sorgusu motor.log'da 155 kez "yavaş DB çağrısı").
  - `spot/koruma.py _sole`: RPC park USDC'yi boş döndürünce kayıt hemen silinmez; 10 dk arayla 3. boş okumada eski davranış.
  - `telegram/bot.py`: komut hatası gruba tür + maskeli kısa metin (HTTP hata metni anahtarlı URL taşıyabilir).
  - `yardim.py`: günlük biçimleyici her satırda bot tokeni / 64 haneli özel anahtar / api-key=, token= değerlerini maskeler.
  - Yanlış ya da önemsiz çıkanlar: spot kaçan boy ölçeklemesi (varsayılanlarla boyu küçültüyor), db.py iç içe tx (yok), kayıtsız görevler.
  - Açık kalanlar (küçük / ayrı iş): userFillsByTime sayfalaması (≥2000 dolum), fomo_gecikmeli.json anahtarları düz metin (yerel,
    gitignore'da; hash'lenebilir), DR.tum/detay'ı to_thread'e alma, kal_liq_esitle'nin eski dj ile bs_oid silmesi (kendini 1 dk'da düzeltir).
- Strateji ölçümü (simülatöre `--oy_tur sigma`, `--hiz_gec N`, `--cevir_min N`, `--sigma_kisa N` eklendi; varsayılanlar canlı davranış).
  76 senaryo, canlı kural (9 dönem, 12 sa, şok, risk K 2,5, ×3), 6 Haz–10 Ara. Gerçek / dış 20 (getiri / DD):
  canlı +390/−34 · +145/−37 | σ-oy +307/−40 · +78/−43 | hızlı döneme geçiş (≤8 g) ayna +216 (canlı +310) · +107/−42 |
  çevirme tamponu 5/9 +276/−37 · +136/−36 | hızlı dönem karışımı (2..40) +224/−32 · +62/−52 | yalnız yukarı büyütme (×2,3, aynı brüt)
  +291/−39 · +177/−36 | **kısa σ max(σ7,σ30) +410/−35 · +142/−38** (ayna +325, ters +76, ayna_ters +24 — dördünde canlıdan biraz iyi;
  sentetikte nötr, 33/76, log fark ≈ 0). Hızlı kolların sentetikteki dev sonuçları (testere +1905%) sentetik üreticinin kısa vadede
  tahmin edilebilir yol üretmesinden — simülatör zaafı, karar için kullanılmadı. KURAL DEĞİŞMEDİ; kısa σ kullanıcıya sunuldu.
- Dosya düzeni: FomBot kökündeki `fomo-bot-paylasim`, `tanitim`, `telegram_kanal`, `veri_seti` -> `arsiv_eski/` (OKU.md); `disa_aktarim/`
  içindeki açılmış veri seti klasörü (zip'i duruyor) Geri Dönüşüm Kutusu'na. DB yedeklerine dokunulmadı (kullanıcıya soruldu).
- Test: 124 dosya / 2531 test geçti (yeni `tests/test_10ara_neon.py`).

## 10 Ara 07:30 — Eski yedek temizliği + sistem kontrolü

- Kullanıcı onayıyla `veri/yedek/etre2_20261114_0016_v3_sifirlama_oncesi.db` ve `etre2_20261115_1841_v3_sifirlama_oncesi.db` (toplam 4,8 GB) Geri Dönüşüm Kutusu'na atıldı (kalıcı silinmedi). `arsiv_20261208.db` ve günlük etre2 yedekleri duruyor.
- Kontrol 07:28: motor 3,1 sa ayakta, para mutabakatı tutuyor (HL 189,85 / defter 189,54 $; spot fark −0,0009 SOL; SOL koruması 125,05 USDC tutuyor), yedek stop 20/20, Telegram 07:23 son gönderim, yeni koddan hata yok.
- DÜZELTME: 04:25 notunda HL bağlantısına bağlanan 02:59 / 04:04–04:06 hataları ve 07:25 spot_lab hatası aslında SQLite `disk I/O error` (hl_meta 04:08 ise gerçek HL ConnectError). Bugün 6, 14–23 Kas arasında 3 kez; diskler sağlıklı (Windows disk hatası olayı yok). Hepsi benim ağır disk işlerimle (ölçüm ızgarası, dosya taşıma) aynı dakikalarda; döngüler kendini toparlıyor, kritik yol (kaldıraç masası / stop) etkilenmedi. İzlenecek: ağır yerel işlem yokken tekrar ederse kök neden araştırılır.

## 10 Ara 22:55 — Sistem kontrolü: kaynak tükenmesinin kök nedeni

- Para tutuyor (HL 202,27 / defter 202,16 $; spot −0,0009 SOL; SOL koruması 125,05 USDC), yedek stop 20/20, motor 18,4 sa ayakta, Telegram çalışıyor. Trend 9 Ara 15:00'ten beri gerçek +%5,37 ↔ sim 'canli' +%5,62 (yürütme farkı −0,25 puan); kopya gölgesi aynı sürede −31,61 $.
- Araç düzeltmesi: `tam_kontrol.py` C bölümü trend kapanışlarını hiç göstermiyordu (trend bacağı trader_id=0, 'elle' sanılıyordu); artık durum_json trend=1 olanlar dahil (bugünkü AAVE borsa_stop −4,07 $ görünüyor).
- 23:00 kullanıcı onayıyla takılı iki video koşusu (02:58 / 07:24, alt süreçleriyle 22 süreç) kapatıldı: commit %98 -> %58, boş RAM 0,5 -> 1,9 GB. 22:46 koşusuna dokunulmadı; motor ve gözetmen ayakta, sağlık ucu 200.
- 23:21 kullanıcı tepsiden 'Her şeyi durdur' dedi: motor düzgün kapandı ama eski pencere süreci (27 Kas'tan beri) pencere.destroy()'da askıda kalıp 8802 tek-örnek kilidini tuttu -> yeniden açılış hemen çıkıyor, panel açılmıyordu. Eski pencere ağacı kapatıldı, kısayoldan yeniden açıldı (23:23:38 motor ayakta; motor ~2 dk kapalı kaldı). `EtreV2.pyw` kapat(): 10 sn içinde çıkmazsa os._exit (gözetmen ayrı süreç, etkilenmez).
- sigma7 (max(σ7, σ30)) canlıya ALINMADI: 76 senaryonun yalnız 33'ünde önde, gerçek +410 ↔ +390 ve dış 20 +142 ↔ +145 gürültü içinde; ek parametre getiriyor, kazanç yok.

## 11 Ara 01:35 — Trend: "şimdi okunsa" oyları panelde ve Telegram kartında

- Kullanıcı: "şimdi okunsaydı kaç long kaç short oy çıkardı görmek için görsel detay". Yalnız gösterim, kural değişmedi.
- `kaldirac/trend.py`: son okumanın saatlik kapanışları bellekte (`Trend.kapanis`); `anlik()` bunları önbellekteki orta fiyatla yeniden oylar (ağ çağrısı yok, kural yon_hesapla ile aynı). Yeniden başlatmadan sonra eksikler `kapanis_tur` ile ayrı görevde 3 sn arayla bir kez çekilir. `yon_oku` artık `oku_kapanis`'i (bisect) kullanıyor; 300 rastgele durumda eskiyle birebir aynı.
- `durum.trend_ozet`: coin başına `simdi` (9 kare) ve `simdi_yon`.
- Panel ve Telegram kartı: kareler + oy şimdiki fiyatla; etiket tutulan yön; şimdi okunsa dönecekse panelde ↻, kartta "SHORT → LONG"; üstte özet (N long · M short · K coin döner) ve toplam oy çubuğu (long–short).

## 11 Ara 20:45 — Sistem kontrolü

- Para mutabakatı temiz (HL 219,98 ↔ defter 219,91; spot −0,0018 SOL), yedek stop 20/20, ERROR 0, Telegram 2 dk önce, motor 19 sa ayakta.
- Kaldıraç trend: gölge defteri başından (9 Ara 15:00) gerçek +%14,5 (+27,9 $) ↔ sim canlı +%10,1; son 24 sa HL +17,7 $. 18 short / 2 long, net −512 $ yön; bütün yedek stoplar aynı anda çalışırsa ≈ 87 $ (kasanın %40'ı) — tek yönlü piyasa riski, şok okuması (BTC %4 / 2 sa) koruyor. Şimdi okunsa (yeni gösterge) 2 long / 18 short, dönen coin yok, oy 26–154.
- Devre kesici DURDUR (7 g −%27) tavsiye; düşüş 6–9 Ara'dan, son 2 günde toparlanıyor. Değişiklik yok.
- Spot: gün +0,093 SOL (7 kapanış, q3Zh +%117); SOL koruması USDC'de +5,71 $ korudu; kaçan cebi +0,40 SOL (n34), çekirdek/koşucu gölgesi eksi -> kapalı kalmaları doğru. Ret nedenlerinin hepsi eksi; 'dip3' +%9,7 bilinen okunan-fiyat yanılsaması (dipq −%8,5).
- 01:31 yeniden başlatmada motor 40 sn'de kapanmadı, gözetmen sonlandırdı (kal_secim iş parçacığı 235 sn'lik turdaydı); sonrası sorunsuz.

## 12 Ara 10:50 — Geliştirme taraması: iki bildirim gürültüsü kapatıldı, döngü kilitleri ölçüldü

**Durum.** Para tutuyor (HL 208,95 ↔ defter 208,73; spot fark −0,002 SOL), yedek stop 20/20, ERROR 0, motor 32,5 sa ayakta.
Trend gerçek hesap 9 Ara 15:00'ten beri +%8,95 (sim canli +%6,13; esit_boy +5,80, testere +4,25, sok_yok +6,25, notr6 −5,60, dis20 +2,78).
Kaldıraç sinyal girişi düzgün (6 saatte 10–16 bin); kor_nokta'daki 'karar 3' trend modunda kopya girişi olmamasından.

**Yapılan 1 — kural bekçisi (etre2/bekci.py).** 9–12 Ara her gece 04:47 'aktif spot kuralı bozuldu' Telegram'a gidiyordu; çekirdek cep
kapalı (cep.cekirdek_aktif false, anahtar kapalı), kural gerçek işlem açmıyor. Artık `spot_cep.cekirdek_acik()` false iken olay yalnız
panelde (tg=1, onem 1, metin 'spot çekirdek kuralı (cep kapalı, gerçek işlem yok)'); cep açılınca uyarı eskisi gibi Telegram'a gider.
bekci_karne / bekci_durum yazımı aynı.

**Yapılan 2 — pump_kopma (etre2/kalite.py, PANELDE).** 5–12 Ara 7 günde ~65 Telegram uyarısı (her gece 450–910 kopma/sa); aynı saatlerde
pump gecikme / sessizlik / düşen mesaj uyarısı hiç yok, pump gecikme medyanı 2,2 sn. pump_kopma artık yalnız panel ve /api/saglik
'kalite' altında; öteki kalite uyarıları Telegram'a gitmeye devam eder. Sahte nesneyle iki yol denendi; tests/hepsi.py 2531/2531.

**Ölçülen, değiştirilmeyen — olay döngüsü kilitleri.** Son 32 sa 21 kilit (1,0–1,4 sn), 15'i kal_secim çalışırken (zamanın %8'i).
kal_secim 30 dk'da bir 808 cüzdanın 4,4 M dolumunu okuyor (SQL 88 sn, Python 10 sn); trend modunda yalnız kopya gölgesi için.
7 günde 396 kilit ↔ 27 gerçek spot açılış: 10 sn içinde çakışan YOK. Bilinen küçük maliyet; seçim sonucunu değiştirmeden
hızlandırma ileride (dolum sınırı ya da sıklık düşürmek kopya gölgesini değiştirir, yapılmadı).

**Spot iptaller (14 g).** 68 gerçek denemenin 10'u iptal (bant koruması 6, alım başarısız 4); gölge 'ana' ortalaması ≈ −%1 → koruma
para kaçırmıyor. Kaçan cep +0,331 SOL (n35), likidite cebi 7 günde 0 işlem (l_uygun 2, koşul seyrek), çekirdek/koşucu gölgede eksi.

**Açık.** Git: son commit 30 Kas, 139 dosya commit edilmemiş → değişiklik bekçisi her düzenlemede uyarı atıyor ve fark izi kör.
Kural değişikliği yok.

## 12 Ara 11:10 — Büyük inceleme: dış botlar, makaleler, kod denetimi, Telegram/panel

Dört paralel kol (yalnız okuma; dış depolar indirilmedi). Ayrıntılı raporlar sohbette; burada sonuç ve yapılanlar.

**Kod denetimiyle bulunan ve düzeltilen (para / sessiz arıza):**
1. kaldirac/masa.py yedek stop turu: borsada stop yokken fiyat tetiği geçmişse önceden yalnız saatte bir uyarı vardı (trendin
   yazılım stopu yok -> bacak likidasyona kadar gidebilirdi). Artık yazılımla `_kapat(..., 'borsa_stop')` (reduce-only). Art arda
   2 stop reddinde onem 3 olay (önceden yalnız günlük); başarılı konuşta sayaç sıfırlanır.
2. kaldirac/trend.py: dönem okumasında coinlerin %80'inden azı taze okunursa dönem YAZILMAZ (5 dk sonra yeniden; dönem başına
   bir olay). Önceden HL düşükken eski yön yeni dönem diye kaydedilip 12 sa kilitleniyor, σ boş kalınca risk eşitlemesi kayboluyordu.
   σ ve okumalar eski hedeften birleştirilir. Sahte nesneyle üç durum denendi.
3. yardim.dongu + kalite: döngü başına son başarı / ardışık hata tutulur; ≥3 hata ve son başarı aralığın 3 katından (en az 10 dk)
   eskiyse 'dongu_<ad>' kalite uyarısı (Telegram). Önceden hep hata veren ama ölmeyen döngü görünmüyordu.

**Telegram düzeltmeleri (yanlış bilgi):** bülten trend açılış metni 7/14/30 -> 6–40 gün; trend kapanışı (trader '?' geliyordu)
durum_json.trend'den tanınır -> 'Trend kapanış · Trader trend'; mint kısaltması artık büyük harfe çevrilmiyor; NEDEN_TR'ye
trend_risk / liste_cikti; sayfa 'teminatta X' -> 'açıkta X (K/Z dahil)' (değer teminat + açık K/Z idi). Görseller yeniden çizilip bakıldı.

**Sınanan, uygulanmayan (HL günlük kapanış, 2021–2026, ×3 brüt eşit ağırlık, stopsuz yaklaşık):** canlı 9 pencere +%145 Sh 0,92;
hızlı çıkış (6/8/10 ters dönünce düz) +%67 Sh 0,81; barbell (6,8,10,60,90,150) +%104 Sh 0,84. Dış 20'de üçü de çöküyor.
Literatürün iki fikri bizim kuralı geçmedi -> değişiklik yok. Not: stopsuz günlük yaklaşımda DD −%94 (koruma yedek stoplardan).
Ayrıca esitle yalnız eksik bacak açar, boy yeniden dengelemesi yok -> dış kaynakların 'işlem tamponu' fikri bizde zaten karşılıklı.

**Açık (öneri, kullanıcı kararı):** HL çağrılarında gerçek para okumalarına öncelik (gölge yoklamaları aynı kuyrukta, 48× 429);
satılamayan spot token izleme listesi; kopya dönemi gölge döngülerinin (kal_uzlasi, kal_korunma, kal_secim…) hangilerinin
süreceği; etre2.db 3,5 GB + arsiv 8,6 GB saklama politikası; veri/yedek içinde 10 settings kopyası (anahtar içerir).

## 12 Ara 21:40 — Açık önerilerin uygulanması (kullanıcı: 'kararımı bekleyenleri de gerçekleştir')

1. **HL önceliği** (hl/api.py): `HL.oncelik` = kendi kaldıraç hesabımız; bu adresle yapılan her info çağrısı (açık emirler, emir durumu,
   hesap durumu) ve trend mum okumaları (dönem, anlık, şok) `ONCELIK_EK`=250 ile 900/dk bütçenin üstüne çıkabilir (HL sınırı 1200).
   Önceden gölge trader yoklamalarıyla aynı kuyruktaydı (yedek stop turu 25–37 sn, 48× 429). Sağlıkta `say.oncelik` sayılır.
2. **Gölge döngüleri**: uzlaşı lab'ı kapatıldı (`kaldirac.uzlasi_lab` varsayılan False; günde ~90 gölge pozisyon, canlı karar kullanmıyordu;
   açıklar kendi kollarıyla biter). Kopya gölgesi (lab 'ana' kolu, günde ~2000; 9 Ara'da trend_golge kıyası için açılmıştı),
   kal_secim (gölgede 'secili' etiketi) ve korunma_lab (net short'a BTC karşı ölçümü) SÜRÜYOR: üçünü de trend ölçümü kullanıyor.
3. **Sahipsiz spot token**: hesap mutabakatı uyarısına o anki Jupiter satış teklifi eklendi ('şu an satılabilir ~X SOL' / 'satış rotası yok').
   Gerçek defterde şimdiye dek 'satilamaz' kapanış hiç olmadı; otomatik satış eklenmedi (kasa mutabakatını bozmasın diye).
4. **Panel / Telegram**: kaldıraç satırlarında likidasyon yerine borsadaki yedek stopa uzaklık (`stop_uzak` = |son − bs_px| / son; stop yoksa
   likidasyon); en yakın stop notu; başlıkta '5x izole' yerine gerçek aralık ('4–5x izole', coin tavanı 4x olanlar var); toplamda
   'büyüklük X · net short Y'; Telegram sayfa başlığında da büyüklük ve net yön. Gün sonu altyazısına 'Kasa 24 sa (açıklar dahil)'
   satırı (kasa_seri farkı, yatırma/çekim düşülür; spot SOL, kaldıraç $).
5. **Yedekler**: veri/yedek içindeki 10 settings_*.json kopyası (API anahtarı içeriyordu) geri dönüşüm kutusuna. DB yedek rotasyonu zaten var
   (etre2 son 3 gün, arsiv 1); canlı DB satırları silinmedi (ölçüm verisi). Disk 289 GB boş.
Testler 2531/2531. Test sahteleri: mumlar(..., ek=0), test_uzlasi ayar ile açık.
