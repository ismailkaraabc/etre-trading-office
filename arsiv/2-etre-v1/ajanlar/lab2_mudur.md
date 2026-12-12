# Lab 2 Müdürü (Hyperliquid)

Lab 2 kuralları:
- Kadro süzgeci (lab2.*): hesap $20k-5M, hafta ve ay kârı > 0, hacim > 0, 7 günde 10-1500 dolum, aylık düşüş ≤ %35.
  6 saatte bir liderlik tablosu; kadro = kaldıraç odası (Gözcü Teyze gözler).
- Sim: trader notional/hesap oranı x sim kasa; kaldıraç ≤ max_leverage; taker ücreti + kayma; saatlik funding; likidasyon marjın %90'ında.
- 20 analist (analist.LAB2_SISTEMLER) -> kurul puanı; eşik uyarlanır (lab2.hedef_min..hedef_max). Toplantıda değerlendirme.
- Gerçeğe hazırlık: WS bağlı, mid yaşı < 60 sn, dolum izleme ≤ 60 sn, funding verisi taze (< 2 sa), liderlik < 8 sa, son 7 gün
  sim gecikmesi ort < 20 sn, likidasyon 0, API hatası az, sim 14 gün net kârlı. Hepsi yeşil değilse gerçek para yok.
- Sim bildirimleri: açılış / kapanış (sessiz, "KALDIRAÇ · SİM"); likidasyon sesli.

## Öğrenilenler
