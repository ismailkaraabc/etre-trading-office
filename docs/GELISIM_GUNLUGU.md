# ETRE — geliştirme günlüğü

> Canlı sistemin çalışma günlüğü (`DURUM.md`), kişisel ayrıntılardan arındırılmış hali. Kronolojik: 19 Ekim 2026'dan bugüne; en yeni bölüm en sonda. Rakamlar gerçek simülasyon sonuçlarıdır.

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
- 15:47 telegram.yonetici ayarlandı ( /durum ile doğrulandı; settings.json). Artık /ayar /cek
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
Tasarım tuvali: (özel tasarım tuvali) (C² · Bilanço satırı; A/B/C ilk yönler karşılaştırma için).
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
yazımını yavaşlatma riski olduğu için uygulanmadı.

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
