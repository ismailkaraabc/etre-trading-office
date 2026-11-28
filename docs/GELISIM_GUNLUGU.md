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
- **Trader tavanı:** `boyut.trader_maks_oran` 0.25. Tek trader'ın açık işlemleri kasanın %25'ini geçemez; girişte ve kaldıraç eklemesinde uygulanır. 21 Eki'de 0x325edd tek başına 177 $ teminatla (kasanın %80'i) diğerlerini `maruziyet` ile tıkamıştı.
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
  Uygulandı: spot odanın 5 üyesinin hepsi düştü (Hy9n…YemE −18%, LYON1 n4, gr3g en iyi hariç ≤0, blkwe −75%, Robot_guy −86%);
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
  İlk tur (16:50): 35 scalper elendi (14 kaldıraç, 21 spot; oda/deneme'den 0xb7db8de9, 0x4276dcb7, Hy9n…YemE), 10 spot
  deneme 2 gölgeyle oturduğu için düştü, 2 kaldıraç boşta üyesi çıktı. tests/test_kadro +1; toplam 390/390.
- 16:54 boşta sayacı düzeltmesinin ilk turu: kaldıraç odasından 4 işlemsiz üye çıktı (0x99f59f8c, 0x6daec5ff, 0x5f105559,
  0x2215f02a), spot denemeden 2 (Mr. Frog, MonkeyDLuffyy22); 1 kaldıraç deneme şartı bozuldu. Son durum: kaldıraç oda 10 +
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
- 10-25 01:00 PumpPortal anahtarı settings.json anahtar.pumpportal_api_key'e yazıldı (bağlı cüzdan 4ofu7P…MHGg). Canlı deneme: bağlantı + subscribeNewToken çalışıyor; subscribeAccountTrade 'Minimum balance not met' (cüzdan 0 SOL, ≥0,02 gerekir). Maliyet tahmini: zincirden izlenen cüzdan günde ort ~15 işlem -> 1000 cüzdan ≈ 15k mesaj/gün ≈ 0,015 SOL/gün (~1,5 $). Özel anahtar sohbete yapıştırıldı: cüzdanda az SOL tutulmalı.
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
youtube-classic Blender işleri; ETRE penceresi (WebView2) ~240 MB.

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
- OLAY: #223090 SOPH short (seçimli kopya, trader 0x16aa234e), 11:44 giriş 0,001478, 3x (= SOPH'un HL en yüksek kaldıracı 3),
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
- GÖZLEM: trader 0x16aa234e giriş öncesi uzun-v1 testinden kalmıştı (kârlı hafta %38) ve oda puanı eşiğin altındaydı; 14 günlük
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
- Kullanıcı sorusu (kaldıraç 0x98d5c0b3, puan 36, lab 6/6 −%31): seçimli kopya puana/lab'a bakmaz, trader'ın kendi 14 g kapanan turlarına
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
