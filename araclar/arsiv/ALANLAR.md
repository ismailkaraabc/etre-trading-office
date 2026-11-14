# ETRE v2 — 15 alanlık tarama planı (24 Eki 2026)

Her alan sırayla taranır: hata, yanlış çalışan ayrıntı, optimizasyon/verimlilik, kod kalitesi, düşünce tarzı.
Bir alan bitince rapor + kullanıcıdan sonraki alan için izin.

| # | Alan | Dosyalar | Durum |
|---|------|----------|-------|
| 1 | Spot işlem masası ve para yolu (giriş/çıkış, sim dolum, kasa, gerçek yürütücü, Jupiter, gerçeğe geçiş) | spot/masa.py, kasa.py, sim.py, zincir/yurutucu.py, zincir/jupiter.py, gercek.py | tamam (24 Eki) |
| 2 | Kaldıraç masası ve Hyperliquid yürütme | kaldirac/masa.py, hl/borsa.py, hl/api.py, hl/izle.py | tamam (24 Eki) |
| 3 | Çıkış kuralları ve fiyat motoru | kurallar.py, fiyat.py | tamam (24 Eki) |
| 4 | Spot zincir sinyali (izleyici, ayrıştırma, RPC, cüzdan) | zincir/izleyici.py, zincir/ayristir.py, zincir/rpc.py, zincir/cuzdan.py | tamam (24 Eki) |
| 5 | FOMO akışı ve cüzdan eşleştirme | fomo.py, zincir/eslesme.py | tamam (24 Eki) |
| 6 | Kadro / oda seçimi ve puan | kadro.py, puan.py, trader.py | tamam (24 Eki) |
| 7 | Keşif ve havuz (FOMO/Kolscan/HL liderlik, uzun dönem) | kesif.py, uzun.py, hl/lider.py, kaldirac/gecmis.py | tamam (24 Eki) |
| 8 | Lab, öğrenme ve ileri testler | spot/lab.py, kaldirac/lab.py, ogrenme.py, ileri_test.py, araclar/ileri_test_* | tamam (24 Eki) |
| 9 | Motor, zamanlama ve süreç yönetimi | motor.py, durum.py, yardim.py, calistir.py | tamam (24 Eki) |
| 10 | Veri katmanı ve ayarlar (şema, göç, settings.json) | db.py, ayar.py, gecis.py, settings.json | tamam (24 Eki) |
| 11 | Güvenlik ve gerçek para hazırlığı (anahtarlar, DPAPI, sırlar, mutabakatlar) | zincir/cuzdan.py, motor mutabakatları, fomo-bot-paylasim, veri/cuzdan | tamam (24 Eki) |
| 12 | Telegram botu ve bültenler | telegram/*, gorsel/bulten.py, gorsel/kart.py | tamam (24 Eki) |
| 13 | Panel ve web sunucusu | sunucu.py, odalar.py, web/*.js, web/index.html, web/stil.css | tamam (24 Eki) |
| 14 | Görsel motor (izometrik ofis, HD, 3B karakter) | gorsel/izo.py, hd.py, hd_ic.py, doku.py, karakter3d.py, piksel.py, pui.py | tamam (24 Eki) |
| 15 | Ajanlar, sözler, masaüstü uygulaması, kurulum ve testler | ajanlar/*, sozler/*, EtreV2.pyw, kur.py, tests/* | tamam (24 Eki) |
