# DEVİR NOTLARI — 14 Kas 2026 (v3 sıfırlama ve elden geçirme sonrası)

> Yeni sohbette önce bunu, sonra `DURUM.md`'nin son bölümünü ("14 Kas — v3") oku.
> **15 Kas 20:53'ten beri İKİ MASA GERÇEK PARA** (spot 3,1656 SOL, kaldıraç 246,79 USDC). Aşağıdaki §1–2 anlatımı v3 sim
> dönemine ait; güncel durum DURUM.md son bölümleri ve §5 (akşam kontrolü).
> **15 Kas 18:40: spot SOL birimine döndü ve yalnız spot sıfırlandı (2,8071 SOL = 200 $); kaldıraç 14 Kas döneminde sürüyor.**
> Aşağıdaki USDC anlatımı kod yolu olarak geçerli (spot.birim "USDC" yapılırsa); canlı ayar "SOL".

## 0. Hızlı yön bulma
- Çalışma düzeni:
  - `EtreV2.pyw` masaüstü uygulaması gözetmeni (`calistir.py`) ayakta tutar; gözetmen `etre2/**/*.py` değişince içe aktarma testi
    yapıp motoru yeniden başlatır (en az 10 dk arayla).
  - Toplu düzenlemede önce `veri/yeniden_baslat_ertele.txt` oluştur, bitince sil. Motoru tümden durdurmak: `veri/motor_durdur.txt`.
  - `settings.json` sıcak yüklenir. Yeni ayar anahtarı önce `etre2/ayar.py` DEFAULTS'a eklenmeli.
- Portlar: panel `127.0.0.1:8800`, gözetmen kilidi `8801`, uygulama kilidi `8802`, motor kilidi `8803`.
- Veri: `veri/etre2.db`, `veri/arsiv.db` (SQLite, WAL). Yedekler `veri/yedek/` (v3 öncesi tam yedek: `etre2_20261114_*_v3_sifirlama_oncesi.db`).
- Testler: `.venv\Scripts\python.exe -X utf8 tests\hepsi.py` (ağ yok, ~1 dk).
- Kullanıcı kuralları: Türkçe; açık eleştiri; ücretli servis yok; amaç gerçek para (~200 $); kullanıcı verisi (sinyal, lab_sonuc, olay,
  trader_log) sorulmadan SİLİNMEZ; dondurma kuralı yok (doğrusu hemen yapılır, DURUM.md'ye yazılır).
- Windows notu: dosyaların çoğu CRLF; Git Bash heredoc'unda Türkçe kesme işaretli uzun betikler kırılıyor -> betiği dosyaya yaz.

## 1. Dürüst tablo (14 Kas): kanıtlanmış kâr YOK
- Ana masa (5–13 Kas): spot 56 kapanış +0,17 SOL ama en iyi 3 işlem hariç −0,31 (GA −%4,9..+%12,5); kaldıraç kopya 115 kapanış −4,13 $.
- Bağımsız doğrulama (14 Kas, DURUM.md):
  - Spot gerçek teklif kolu 14.267 gölge: ort −%7,3; ≥3000 $ alımlar (n444) yaklaşık −%1; hiçbir büyüklük bandı artıda değil.
  - Hyperliquid: 4,8 M dolumdan 12.053 İLERİ dönük pozisyon: BTC'siz, maliyet dahil −%0,02 ± 0,05. Seçim kuralı (14 g ort > %0,5):
    +%0,15 ± 0,21 (en iyi 3 trader hariç −%0,15). İzlemeye alınmadan ÖNCEKİ dolumlar +%0,34 görünür: hayatta kalma yanlılığı.
  - Tuzak: `hl_dolum` içinde `#` ile başlayan coinler 0–1 fiyatlı tahmin piyasalarıdır; analizde çıkarılmazsa sahte +%1–18 kazanç üretir.
- Sonuç: kural değişikliğiyle kâr üretilemedi. v3 bu yüzden kural eklemedi; sermayeyi korur ve boyu kanıta bağlar.

## 2. Yürürlükteki sistem (v3)
### Ortak
- **Kanıta bağlı boy** (`etre2/risk.py`, `risk.aktif`): her masa kendi kapanmış kopya işlemlerine göre pilot ×0,5 (n<30) · zayıf ×0,25
  (GA üstü < 0) · aday ×0,75 (ort > 0, en iyi 3 hariç > 0) · kanıtlı ×1,0 (n ≥ 60, GA altı > 0, tek işlem payı ≤ %50). Kasa dönem
  zirvesinden ≥ %10 gerideyse ayrıca ×0,5. İşlemi durdurmaz. Görünür: `/api/saglik` -> `risk`, Telegram durum metni.
  **6 Ara GÜNCEL — bu tablo FİİLEN ETKİSİZ (kullanıcı kararları):** kaldıraçta pilot çarpanı 1,0 (`pilot_carpan_kaldirac`), düşüş çarpanı
  kapalı (`dusus_carpan` 1,0; sağlıktaki `dusus_etkin` yalnız gösterim), büyük hesap ×1,0. Spotta para ceplerden akıyor (kaçan), cepler
  kanıt çarpanı kullanmaz ve karneye girmez (spot karnesi n77'de duruyor). Kalan tek otomatik küçültücü: düzey 'zayıf' olursa ×0,25.
  "Boy kanıta bağlı / sermayeyi korur" diye ANLATMA. Kullanıcı tercihi: sabit ve kasaya orantılı boy; trader kalitesine bağlı fark kalır.
- Sinyal sırası: önce ana masa, sonra lab (para yolu ölçümü beklemez).

### SPOT — GÜNCEL DURUM (1 Ara 2026, kullanıcı kararı) — aşağıdaki eski anlatımdan ÖNCE okunur
- Spot yalnız KÂR ETTİRDİĞİ ÖLÇÜLEN kuralları ayrı CEPLER olarak çalıştırır; yeni kanıtlı kural bulunursa yeni cep olarak eklenir,
  hepsi birlikte çalışır. Eski ÇEKİRDEK büyük alım kuralı YENİ GİRİŞ YAPMAZ (`cep.cekirdek_aktif` False): ölçümde trader'ın kendi
  fiyatında bile −%8,5 (sorun yürütme değil sinyal; DURUM 30 Kas 23:00). Koşucu ve seçim cepleri kapalı.
- ONAY CEBİ (`spot/cep.py: onay`, ayar `cep.onay_*`): trader puanı ≥70 VE sinyal anında fiyat trader'ın %0,1–3 üstünde (gölgeyle aynı
  ölçü: ≤3 sn taze DEX fiyatı, yoksa teklif). Batma koruması: havuz <1 sa ya da 5 dk alım/satım ≥3 -> girilmez. Kasanın %2'si, açık /
  günlük sınır yok (kullanıcı), net −0,15 SOL'de durur (`onay_butce`). Kalabalık süzgeçleri uygulanmaz; tek trader patlama freni ve
  güvenlik denetimleri (riskli token, vergi, dondurma) uygulanır; yoğun arz denetimi KAPALI (`spot.engel_yogun_arz` false). Çıkış çekirdek satış kuralları.
  Kanıt (gölge 'kopya', 6–30 Kas): korumalı küme n177, +%14,2 (iki yarı +9,8 / +18,6), token ort +%13,5, ilk 3 token hariç +%9,2, batan
  %3. Çoklu kesit bakıldı: ilk gerçek işlemler gölgeyle karşılaştırılarak izlenir (DURUM 1 Ara).
  **6 Ara GÜNCEL:** onay cebi 1 Ara'dan beri 0 işlem (yaşı bilinmeyen tokende teklif hep bant üstünde). Fiilen çalışan cep KAÇAN
  (`cep.kacan_*`, 2 Ara): onay adayı + yaşsız token + teklif bant üstünde -> yine girilir; boy kasanın %5,4'ü (4 Ara; onay ve likidite de
  %5,4), bütçe −0,10 SOL ama ölçü "başlangıçtan beri net + açık zarar" olduğu için cep kârdayken durma payı genişler (6 Ara: +0,23
  SOL'de -> 0,33 SOL geri verebilir). 19 gerçek işlem +0,2343 SOL (Cooked +0,1695); trader fiyatının %100+ üstünden girilen 2 işlem −%55.
  LİKİDİTE cebi (`cep.likidite_*`): çekirdeğin sığ havuz diye elediği, puanı ≥60 alım. Spot yasak eşiği 0,03 SOL (boyla ölçeklenmedi).

### Spot (Solana büyük alım kopyası, sim, **15 Kas'tan beri SOL tabanlı**; aşağısı USDC yolunun anlatımı)
- 15 Kas (kullanıcı): `spot.birim = "SOL"` -> alım SOL -> token, satış token -> SOL; kasa doları SOL fiyatıyla oynar. Gerçeğe geçiş
  sihirbazı SOL'de "Bakiye ≥ genel.gercek_min_usd $ karşılığı SOL" ve "0,01 SOL deneme alım-satımı" ister: spot cüzdanına SOL yatırılır.
- `spot.birim = "USDC"` (14–15 Kas): alım USDC -> token, satış token -> USDC; nakit dolar kalır. (19 Eki–13 Kas: kasa SOL cinsinden +%9,5, SOL
  104 -> 80 $ olduğu için dolar cinsinden −%16 idi.) Ücret ve kira SOL ölçümünden o anki kurla USDC'ye çevrilir.
  Defterde `_sol` adlı alanlar hesap birimi tutarıdır; `kasa.ozet("spot")["sol_usd"]` = hesap biriminin $ fiyatı (USDC'de 1,0).
- Giriş: izlenen trader'ın ≥3000 $ alımı, likidite 30 bin–1 M $ (19 Kas üst sınır), havuz ≥7 gün (19 Kas; yaş bilinmiyorsa geçer),
  24 sa içindeki ilk alım, token başına tek açık işlem, kendi çıkışımızdan sonra aynı tokene 48 sa yok (27 Kas), elenmiş trader kopyalanmaz (27 Kas), kalabalık yok (10 dk + 24 sa'te <30 trader, 19 Kas), fiyat bandı +%3/−%5,
  gecikmeli sıçrama yok, token 12 sa içinde %10+ yükselmemiş (27 Kas; `spot.trend_maks_pct` 10), rug/satılabilirlik denetimi, trader puanı ≥45 (ML harmanı 23 Kas'ta kapatıldı), token 12 sa öncesinden yukarıda. Pump akışı kaynaklı (zincir-pump) alım kopyalanmaz (24 Kas; `spot.kopya_pump_kaynak` False). GENÇ HAVUZ PİLOTU (25 Kas; `spot.genc_pilot`; 27 Kas 01:19 KAPATILDI, kullanıcı — gerçekte bant hatası yüzünden hiç açılmamıştı, düzeltildi): havuz <24 sa ve teklif trader fiyatının +%10..+%100 üstündeyse çeyrek boyla girilir, en çok 2 açık; 30 kapanış ya da −0,25 SOL'de kendiliğinden durur, kanıt karnesine girmez.
- Boyut: kasanın %8'i × risk çarpanı (pilotta %4 ≈ 8 $). Çıkış: stop −%40 (15 Kas, kullanıcı; öncesi −%30), 1,5x'te ana para, merdiven 3/6/12x, zirveden −%30,
  süreli stop/kâr, ayna satış, 48 sa.
- **SPOT CEPLERİ (28 Kas, kullanıcı: "spotu baştan dizayn et"; `etre2/spot/cep.py`, ayar `cep.*`, `/api/saglik -> cep`)**: yukarıdaki
  kural artık ÇEKİRDEK cep; dönem anahtarı kapalıyken boyu yarım (kasanın ~%2'si). İkinci cep KOŞUCU: çekirdeğin küçük alım / sığ havuz /
  genç havuz / trend diye elediği sinyallerden piyasa değeri 150–500 bin $ + trader puanı ≥ 60 + alım ≥ 100 $ olanlar; kasanın %0,7'si
  (anahtar açıkken %1,5), aynı anda 3 / günde 3 (açıkken 5 / 6), net −0,15 SOL'de durur; çıkışı ayrı (2x'te yarım, merdiven 4/8/16x,
  süreli kâr yok). Dönem anahtarı = cebin kendi süzgecindeki gölgelerin gerçek teklif kolu, son 7 gün, ortalama > 0 VE en iyi 3 token
  hariç > 0 (genişlik). Anahtar yalnız boyu / sınırı değiştirir. Koşucu kanıt karnesine girmez. İzleme: `araclar/olcum_kosucu.py`.
  Kanıtlı kenar YOK: koşucu kümesi kötü ayda başa baş civarı piyango; amaç meme hareketi geldiğinde hazır olmak. Kapatma: `cep.aktif` False.
  Spot gerçek alımı kapatma önerilmez (kullanıcı kararı 28 Kas).
- **KALDIRAÇ CEPLERİ (28 Kas; `etre2/kaldirac/cep.py`, ayar `kal_cep.*`, `/api/saglik -> kal_cep`)**: boy zaten borsanın en küçük
  emrinde olduğu için dönem anahtarı kapalıyken seçimli kopyanın eşzamanlı pozisyon sınırı 15 -> 9, net yön sınırı 8 -> 4 (açıkken
  ayardaki değerler). İkinci cep BANT: 14 g ortalaması %0,5–%1 olan (eşiğin elediği) trader'lar; gölgede `sb` etiketi, gerçek giriş
  yalnız bandın anahtarı açıkken, en çok 3 pozisyon, −6 $'da durur. Anahtar = gölgenin 'canli' kolu, son 7 gün, YÖN DENGELİ ortalama
  > 0 ve en iyi 3 coin hariç > 0. Kapatma: `kal_cep.aktif` False.
- **Gerçek yürütme USDC'ye taşındı (14 Kas 01:00) ama zincirde HİÇ denenmedi.** Alım USDC -> token, satış token -> USDC; dolum
  karşı paradan okunur (`kendi_dolum(..., kote)`, işlem `ham.kote`); kasa nakdi zincirdeki USDC bakiyesi; SOL yalnız gaz
  (`spot.gaz_min_sol` 0,02 altında alım gönderilmez, `gaz_uyari_sol` 0,05 altında uyarı). Dışarıdan USDC yatırma/çekme USDC token
  hesabının imzalarından taranır (`yatirma_son_imza:usdc`). USDC çekimini bot YAPMAZ (elle; tarama 'cekim' yazar). Gerçekte kira
  deftere 0 yazılır (SOL gaz bakiyesinin işi). Geçiş için sihirbaz: ≥100 USDC, gaz ≥0,05 SOL, **1 USDC deneme alım-satımı**
  (eski SOL denemesi sayılmaz). İlk gerçek doğrulama o denemedir.

### Kaldıraç (Hyperliquid seçimli kopya, GERÇEK — 15 Kas'tan beri)
- **6 Ara GÜNCEL (aşağıdaki eski rakamların üstünde):** kaldıraç **4x** (trader'ın kaldıracı ve coin tavanı − 1 ile sınırlı), boy çarpanı 1,0.
  ETKİN STOP %15 DEĞİL: aktif çıkışta stop = teminatın %30'u / trader'ın kaldıracı (en çok 5x) -> trader 5x ise fiyatta **%6**, 3x %10,
  2x %15 (dış sınır `secim_stop_fiyat_pct`). 46 gerçek stop çıkışının medyanı −%10,1. Net yön sınırı yalnız seçim + bant pozisyonlarını
  sayar, LİSTE cebini saymaz (6 Ara: seçim net +4, liste dahil +6). Seçili trader YÖN DEĞİŞTİRİNCE (flip) pozisyonumuz kapanır, yeni yön
  AÇILMAZ (yalnız liste cebinde açılır); gölge açar ve göstergeye sayar. Dönem anahtarı göstergesi `secili` etiketli BÜTÜN gölgelere
  bakar; bunların ~%23'ü gerçekte açılıyor.
- Seçim (24 Kas): son 14 günde EN AZ 10 kapanmış tur, medyan tutuş ≥15 dk, kapanan turlar + AÇIK pozisyonların gerçekleşmemiş getirisi
  ortalaması > **%1** (28 Kas; öncesi %0,5; ±%10 kırpık; turlar kapanışa göre pencereye alınır, açılış 30 gün geriye aranır — 28 Kas düzeltmesi). Seçilenlerin üst 2/3'ü 'güçlü': ×1,25 teminat (23 Kas). Altcoin açılışları; 2x (coin maksimumunun
  en az 1 altı), teminat = kasa × 0,75 / 15 × risk çarpanı × güçlü katı, en çok 15 pozisyon (19 Kas), |long−short| ≤ 8 (25 Kas; öncesi 4),
  fiyat %15 aleyhe stop (23 Kas; öncesi %10), en küçük emir hedefin 1,5 katını aşarsa girilmez (23 Kas), geç sinyal sınırı 90 sn,
  inanç ≥1,5 elenir, trader kapatınca çıkış, 48 sa, fonlama süzgeci.
- v3: kapanış pozisyon başı kilitli (`_kapat` -> `_kapat_ic`): izle / trader olayı / mutabakat aynı pozisyonu iki kez kapatamaz.
- **5 Ara güncel (DURUM.md "5 Ara" bölümleri):** kaldıraç 4x ve boy çarpanı 1,0 (4 Ara; kullanıcı geri almayı REDDETTİ — yeniden sorma).
  Borsada duran reduce-only YEDEK STOP her gerçek pozisyonda (`kaldirac.borsa_stop`, `masa._borsa_stop_bak`; yazılım stopunun 3 puan
  ötesinde; çıkış nedeni `borsa_stop`). Kapatma emri ilk deneme %2 kayma, yeniden deneme 10 sn. Kopya yasağı eşiği kaldıraçta 6 $
  (eşik yükselince engel anındaki neti içeride kalan engeller kalkar). Toplam pozisyon tavanı bütün cepler birlikte 15.
  Yön anahtarı kodu VAR ama KAPALI (`kal_cep.yon_aktif`; geriye dönük testte kaybettirdi — açma). Ölçüm: zarar boyun zamanlamasından,
  kâr piyasa yönünden. 'ana' gölge kolu gerçeğin doğru ikizi (2 Ara 13:12 sonrası açılanlarda fark +0,04 puan; öncesi ikizler
  hatalı, kıyasa alma — 5 Ara'daki "tutmuyor" hükmü 6 Ara'da düzeltildi). 6 Ara: tarama eşzamanlı, tasfiye 'likidasyon' yazılır,
  `araclar/kor_nokta.py` üçüncü kontrol aracı.

## 3. Bilinen açıklar / sıradaki işler
- Spot gerçek USDC yolu yalnız sahte RPC / Jupiter ile test edildi (tests/test_v3_usdc_gercek.py). Gerçeğe geçmeden önce sihirbazın
  1 USDC denemesi yapılmalı ve sonucu (maliyet_usdc, gaz_sol, dolumda `kote`) gözle okunmalı; USDC SPL çekimi yazılmadı.
- Mimari borç (14 Kas haritası, DURUM.md): bileşenler `Motor` nesnesi üzerinden birbirinin özel yöntemlerine uzanıyor; para mutabakatı
  motor / masa / yürütücü arasında dağınık; olay döngüsünde eşzamanlı DB çağrıları (`kasa.ozet` her tutar hesabında 5+ SUM);
  ~50 sessiz `except Exception`. Paket yeniden yapılandırması (alt paketlere bölme) YAPILMADI.
- Kural sinyallerinin ~%55'i cüzdanı bilinmeyen FOMO trader'larından geliyor ve 18–60 sn geç.
- Spot trader evreni (27 Kas ölçümü): ≥3000 $ alımların %92'si FOMO uygulaması trader'larından; olgun havuzda hiçbir kaynak / trader
  özelliği (puan, tutuş süresi, büyüklük) gerçek teklifte artıda değil (~−%2..−%3). Keşif 27 Kas'ta yeniden kuruldu: `etre2/uzun.py`
  uzun-v2 (turlar bütün pencereden, aday = olgun havuzların ≥1000 $ alıcıları), `lab_spot.izle_max` 1500. İzlenecek ölçütler DURUM.md
  "27 Kas 22:50": v2 geçme oranı %3–15; v2 kohortu 60 gölge / 15 token / 8 trader birikince karar.
- `veri/yedek/settings_*.json` ve `settings.json.bak` anahtar içerir: `veri/` klasörünü hiçbir yere kopyalama.

## 4. Araçlar
- "Sistemi kontrol et": `araclar/kontrol_islem.py`, `kontrol_kal_masa.py`, `kontrol_kal_oruntu.py`, `kontrol_risk.py`; sonra
  `/api/saglik` (içinde `risk`) ve `motor.log` uyarı özeti.
- Sıfırlama: `araclar/sifirla_v3.py [--uygula]` (motor kapalıyken; açıkları kapatır, ana defteri arşivler, 200 $ + 200 $).
- Ölçüm: `araclar/kural_sinav.py`, `ileri_test_spot_suzgec.py`, `esik_takip.py`, panel Bekçi sekmesi, Telegram `/bekci`.
- Arşiv (çalışan sistemin parçası değil): `araclar/arsiv/OKU.md` (kapanan testler `kapanan_testler/`).

## 5. Akşam kontrolü (15 Kas'tan beri GERÇEK PARA; kullanıcı her akşam bu konuşmaya gelir)
- Tek komut: `.venv\Scripts\python.exe -X utf8 araclar\aksam_kontrol.py` (salt okunur; `--hepsi` tüm gerçek işlemler,
  `--kaydetme` deneme, `--saat N` elle pencere). Pencere = son kontrolden bu yana (`veri/aksam/son.json`); her çalıştırma
  `veri/aksam/AAAAAAGG_SSDD.json` anlık görüntüsü yazar, ertesi akşam FARK bölümü ondan hesaplanır.
- Sıra: (1) zincir SOL ↔ defter nakit, sahipsiz token, HL hesap değeri + pozisyonlar (public info API) ↔ defter; (2) motor
  sürekliliği — stoplar motorun içinde + 5 Ara'dan beri borsada yedek stop ("yedek stop N/N" satırı; stopsuz pozisyon varsa bak), kasa_seri
  boşlukları, gözetmen yeniden başlatmaları; (3) Telegram son başarılı gönderim; (4) yalnız gercek=1 işlemler, her biri lab ikiziyle
  (aynı sinyal_id); (5) kontrol_risk kanıt + devre kesici (TAVSİYE, motora bağlı değil); (6) motor.log WARNING/ERROR gruplu;
  (7) sağlık; (8) geçişten kalan sim pozisyonlar. Sonda bayraklar (KIRMIZI/SARI).
- Sürekli deney düzeni (20 Kas): `araclar/deney.py` ön kayıtlı hipotezler; akşam kontrolü bölüm 9. Kullanıcı sistemi durdurmak
  istemiyor: karar sorusu "durdur mu" değil "sıradaki deney ne". Yeni fikir -> DENEYLER'e ekle (ölçüt önce yazılır), GEÇTİ ise
  öneriyi kanıtıyla sun.
- Kural: her akşam kesit/ölçüm aranmaz (çoklu test). Pilot n<30; "daha kârlı yol" haftalık (pazar) ölçüm araçlarıyla, yeni kural
  yalnız kanıtla önerilir. `kontrol_islem.py` gercek filtresi YAPMAZ: gerçek sonuç için akşam aracını kullan.
- Dış göz (21 Kas, kullanıcı): akşam kontrolünden sonra Claude yorumunu `veri/dis_goz/claude_<tarih>.md` olarak yazar, sonra
  `.venv\Scripts\python.exe -X utf8 araclar\dis_goz.py --aksam <akşam çıktısı> --claude <yorum>` (arka planda, ~5 dk). Antigravity
  CLI (`agy`, Gemini 4 Neon) paketi + kodu SALT OKUNUR inceler (başsız mod: alan dışı okuma / yazma / komut reddedilir; settings.json
  ve veri/ alana girmez). Çıktı `veri/dis_goz/<tarih>/gemini_yorum.md`. Claude Gemini'nin iddialarını KODDA / VERİDE doğrular
  (körü körüne kabul etmez), kullanıcıya iki görüşü + doğrulama sonucunu birlikte sunar.
