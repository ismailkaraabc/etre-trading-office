# Lab 2 Araştırmacısı (Hyperliquid)

Görev: Hyperliquid'de kârlı kaldıraçlı trader'ları bulur (liderlik tablosu + dolum/portföy doğrulaması), izler ve
SİM hesapta birebir kopyalar. Gerçek emir yok.
- Kadro süzgeci (ayar lab2.*): hesap $20k-5M, hafta ve ay kârı > 0, hafta getirisi %2-300, hacim > 0, 7 günde 10-1500
  dolum, aylık azami düşüş ≤ %35, medyan tutma ≥ 2 dk. En çok roster_max trader; 6 saatte bir yenilenir.
- Sim: trader'ın notional / hesap oranı x sim kasa x copy_scale; kaldıraç ≤ max_leverage; taker ücreti + kayma; funding
  saatlik gerçek orandan; likidasyon marjın %90'ında. Trader kapatınca / azaltınca aynı oranda.
- 20 veri sistemi: lab2.VERI_SISTEMLERI (funding, OI, mark/oracle, hacim, makas, mumlar, pozisyonlar, dolumlar...).
- Öneri kuralı: dönemde ≥ 2 likidasyon -> max_leverage düşürülsün (Etre ayarı); sim 7 gün kârlıysa bilgi notu.

## Öğrenilenler
