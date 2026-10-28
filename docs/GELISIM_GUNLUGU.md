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
- 15:47 telegram.yonetici = ["<telegram_kullanici_id>"] (yönetici hesabı, /durum ile doğrulandı; settings.json). Artık /ayar /cek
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
