# araclar — dizin

Elle çalıştırılan betikler; motor bunları çağırmaz. Hepsi canlı veritabanını **salt okunur** açar (sıfırlama ve bakım araçları hariç).
Çalıştırma: `.venv\Scripts\python.exe -X utf8 araclar\<ad>.py` (çıktı Türkçe; `PYTHONIOENCODING=utf-8`).
`ileri_test_*.json` dosyaları ön kayıt belgeleridir (motor okur): taşımayın. Kapanan / tek seferlik betikler `arsiv/` altında (`arsiv/OKU.md`).

## Günlük kontrol

- `aksam_kontrol.py` — Akşam kontrolü (GERÇEK PARA, salt okunur; 15 Kas)
- `kontrol_islem.py` — 'Sistemi kontrol et' dökümü (salt okunur)
- `kontrol_kal_masa.py` — Ana masa seçimli kopya işlemlerinde aday süzgeçler + lab'da 'seçilmiş trader' evreni (ana masada işlem açmış trader'lar)
- `kontrol_kal_oruntu.py` — Kaldıraç: işlem büyüklüğü / hesap büyüklüğü -> kopya sonucu örüntüsü (lab gölgeleri, 19 Eki+)
- `kontrol_risk.py` — Kanıt kapısı + düşüş devre kesici (salt okunur; 12 Kas, backtest-expert ve drawdown-circuit-breaker skill'lerinden uyarlandı)

## Cepler, rejim ve canlı kural ölçümleri (28 Kas tasarımı)

- `olcum_kal_kilit.py` — Kaldıraç KÂR KİLİDİ ölçümü (28 Kas) — salt okunur
- `olcum_kontrol.py` — Kontrol grubu ölçümü (14 Kas 2026, salt okunur)
- `olcum_kosucu.py` — SPOT REJİM ve KOŞUCU CEBİ ölçümü (28 Kas) — salt okunur
- `olcum_secim_btc.py` — Kaldıraç seçimi
- `olcum_secim_v2.py` — Kaldıraç seçimi v2 adayları
- `olcum_zaman_stopu.py` — Kaldıraç: "X saatte zarardaysa çık" kuralı canlı kurala bir şey katar mı? Salt okunur. 21 Kas (kullanıcı: "Evet, ölç")

## Spot ölçümleri

- `olcum_cikis_kollari.py` — Spot çıkış kuralları
- `olcum_dip.py` — Dip girişi ölçümü (14 Kas 2026, salt okunur)
- `olcum_dipq_ml.py` — İki spot ölçümü (24 Kas, kullanıcı)
- `olcum_gec_akis.py` — Geç akış ölçümü (14 Kas 2026)
- `olcum_genc_momentum.py` — Genç havuz + kaçan fiyat girişi: ELDEKİ VERİYLE doğrudan oynatma (25 Kas, kullanıcı: "tüm veri elimizde, neden bekliyoruz"). Salt okunur
- `olcum_kadro.py` — Kadro fikri ölçümü
- `olcum_kalabalik.py` — 19 Kas ön kayıt aracı (DURUM 19 Kas 22:45)
- `olcum_kalan_pay.py` — Spot
- `olcum_kismi_kar.py` — Spot: X katta pozisyonun bir kısmını satmak (kısmi erken kâr) kârı artırır mı? Salt okunur. 21 Kas (kullanıcı: "1,3x'te kısmi satış")
- `olcum_kopya_kaybi.py` — Kaldıraç kopyalama kaybı
- `olcum_likidite.py` — Likidite eşiği ölçümü (15 Kas 2026, salt okunur): spot kuralında likidite alt sınırı 30 bin $ yerine daha yüksek olsa ne olurdu?
- `olcum_mfe.py` — MFE teşhisi (15 Kas 2026, salt okunur; Gemini önerisi 3.1): girdiğimiz işlemler hiç anlamlı kâr bölgesine uğruyor mu?
- `olcum_on_fikir.py` — On fikir — SPOT bölümü (fikir 1–8) (15 Kas 2026, salt okunur). Kaldıraç fikirleri (9–10): araclar/olcum_on_fikir_kal.py
- `olcum_puan_ileri.py` — Gecikmeye dayanıklı trader puanı (15 Kas 2026, salt okunur; kullanıcı fikri + Gemini 1.2)
- `olcum_puansiz.py` — Puansız trader ölçümü (15 Kas 2026, salt okunur)
- `olcum_spot_firsat.py` — Spot "eskiden çok işlem ve çok katlı kazanç vardı, şimdi yok" ölçümü (25 Kas, kullanıcı). Salt okunur
- `olcum_stop.py` — Stop seviyesi ölçümü (15 Kas 2026, salt okunur): spot stop −%30 yerine −%20 / −%25 / −%40 olsa ne olurdu?

## Kaldıraç ölçümleri

- `olcum_kal_azaltma.py` — Kaldıraç: trader pozisyonunu AZALTINCA ne yapmalı? (15 Kas 2026, salt okunur; Gemini 4.2)
- `olcum_on_fikir_kal.py` — On fikir — KALDIRAÇ bölümü (fikir 9–10) (15 Kas 2026, salt okunur). Spot: araclar/olcum_on_fikir.py (ölçüt orada)
- `olcum_piyasa_pay.py` — —
- `olcum_rejim.py` — Rejime göre kural
- `olcum_secim_pencere.py` — Kaldıraç seçimi
- `olcum_trader_secim.py` — Trader seçimi ölçümü (14 Kas 2026, salt okunur): "kötü trader'ların alımını kopyalamasak kâr eder miyiz?"
- `olcum_yon_dengesi.py` — Kaldıraç YÖN DENGESİ ölçümü (25 Kas, kullanıcı

## Ön kayıtlı testler

- `deney.py` — Deney kaydı (19 Kas, kullanıcı: "sistem devam etsin, sürekli geliştirmek, denemek, optimize etmek istiyorum"). Salt okunur
- `esik_takip.py` — Spot alım eşiği takibi (ön kayıt araclar/ileri_test_esik_v2.json)
- `ileri_test_buyuk_alim.py` — İleri test
- `ileri_test_spot_suzgec.py` — 10 Kas
- `kural_sinav.py` — 2 Kas (kullanıcı
- `trend_geriye.py` — 5 Kas: HL trend geriye testi. Kullanım: python araclar/trend_indir.py KLASOR, sonra python araclar/trend_geriye.py KLASOR (1 sa mum + funding)

## Dış inceleme (Gemini / Antigravity)

- `spot_arastirma_paket.py` — 1 Ara: derin_inceleme paketine spot ayrıntılı veri ekler (bütün spot işlemleri, gerçek teklifli gölgeler, 23 kırılım, trader özeti). `--yalniz-paket` sonrası çalıştırılır.
- `derin_inceleme.py` — Derin dış inceleme (21 Kas, kullanıcı
- `dis_goz.py` — Dışarıdan bakan göz (21 Kas, kullanıcı): akşam kontrolünü Antigravity CLI (agy) üstünden Gemini'ye de inceletir

## Bakım, sıfırlama, veri

- `bakim_ve_budama.py` — Veritabanı bakımı (8 Kas eklendi, 9 Kas güvenli hale getirildi)
- `fiyat_bozuk_isaretle.py` — 10 Kas
- `gercek_kuru_test.py` — Gerçek yolun KURU testi
- `komut_testi.py` — Telegram komutlarını canlı veritabanıyla çalıştırır, GÖNDERMEZ (yan etkili /ayar /dur /devam /cek hariç)
- `ozellik_geri_doldur.py` — 10 Kas
- `sifirla_v3.py` — v3 tam sıfırlama (14 Kas 2026, kullanıcı: "bakiyeyi, açık işlemleri hepsini sıfırla")
- `veri_seti.py` — Paylaşılabilir veri seti üretir (ETRE v2): CSV + JSON + README, tek zip

## Görsel önizleme

- `bulten_onizle.py` — —
- `kart_onizle.py` — Telegram kartlarını canlı veritabanının KOPYASIYLA çizer (motoru etkilemez)
- `logo_uret.py` — etre logosu (kayık daire, 11 Kas Bilanço tasarım sistemi) -> simge.ico, etre2/web/simge.png, etre2/web/logo.png

## Dış depolardan alınanlar (28 Kas)

- `yayin_tara.py` — Yayın öncesi gizli veri taraması: ayar değerleri, kendi cüzdan adresleri (kısaltılmışları dahil), DB'deki işlem
  imzaları, kişisel yollar, genel anahtar desenleri. `--kanca-kur` yayın deposuna pre-push kancası kurar (yanında gitleaks varsa onu da çalıştırır).
- `istatistik.py` — Şans/beceri istatistikleri (PSR, söndürülmüş Sharpe, en kısa geçmiş, Šidák, Benjamini–Hochberg); bağımlılık yok.
- `olcum_sans.py` — Seçili kaldıraç trader'ları ve kendi masalarımız seçim yanlılığı düzeltilince şansla açıklanabiliyor mu? Yalnız ölçer.
- `duck.py` — DuckDB ile canlı SQLite dosyalarında salt okunur analiz (`GROUP BY ALL`, `median`…). ARAÇ ORTAMIYLA çalışır.

Araç ortamı (`.venv-arac`, motorun ortamından ayrı; motorun bağımlılıklarına dış paket eklenmez):
`python -m venv .venv-arac` · `.venv-arac\Scripts\pip install duckdb hyperliquid-python-sdk httpx numpy`
`tests\test_28kas_istatistik.py` bu ortamla çalıştırılınca `etre2/hl/borsa.py` imzalarını resmî Hyperliquid SDK ile karşılaştırır.
- `olcum_ters_yon.py` — Pozisyon açıkken gelen ters yön sinyalinde kapatıp dönsek ne olurdu? (gölge 'canli' kolu ile kalan pozisyon karşılaştırması; yalnız ölçer)
- `olcum_kazanan_ortak.py` — 2 Ara: spot gölgelerinde kazananların ortak özelliği (profil) + ilk %60 öğren / son %40 test (toplamsal ondalık modeli, iki-özellik hücreleri)
- `olcum_spot_trader.py` — 2 Ara: spot trader takibi: kârdaki trader sayısı vs şans (karıştırma), dönem 1 → dönem 2 kalıcılığı, kaynak / puan / sinyal kümeleri
- `olcum_spot_isi.py` — 2 Ara: spot 'piyasa ısısı': o ana kadar kapanmış gölgelerin son H saat ortalaması ile sonraki gölgelerin sonucu (kârlı dönem önceden fark edilir mi)
- `olcum_istatistik.py` — 2 Ara: trader başına gölge ortalaması için blok bootstrap p + Benjamini-Hochberg düzeltmesi (şansla ayrılmış 'kaç trader gerçekten artı'), trader kilidi koruma ölçümü, Monte Carlo düşüş (cep bütçesi için)
- `olcum_red_firsat.py` — Kendi kurallarımız ne kaybettiriyor: her ret nedeninin reddettiği sinyallerin gölge sonucu + bütün çıkış kolları yan yana (iki masa)
- `tam_kontrol.py` — "Sistemi kontrol et" için derin rapor: cepler, son kural değişikliklerinin izi, kapanan işlemler ne yaptı / ne yapabilirdi, açıkların kurallara uzaklığı, kaçanlar. `aksam_kontrol.py` ile birlikte koşulur.
- `kor_nokta.py` — öteki kontrol araçlarının bakmadığı yerler (6 Ara): sessiz ölü cep, takılı durum, boy zamanlaması, gölge ↔ gerçek farkı, stop aşımı, açılış kuraklığı, huni değişimi, tek işleme bağımlılık. Yeni kör nokta bulundukça buraya eklenir.
- `olcum_kural_denetim.py` — Bütün giriş kurallarının denetimi: her kuralın ölçüsü gölge verisinde dilim dilim (girilen ✓ / elenen ✗) + ret nedenine göre reddedilenlerin sonucu; iki masa
- `olcum_capraz.py` — Çapraz tarama: bütün ölçüler ikişer ikişer çaprazlanır, sağlam artı hücreler (iki yarı + en iyi 3 hariç + güven aralığı) ve en kötü hücreler listelenir; dilime özel kural / cep adayı bulmak için
- `trend_golge.py` (9 Ara) — trend gölge defteri: gerçek kural + 5 alternatif + kopya gölgesi, 9 Ara 15:00'ten ileriye dönük; aksam_kontrol 5b.
