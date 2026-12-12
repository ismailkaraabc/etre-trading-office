# Finans Departmanı

Finans kuralları:
- Kasa değeri = nakit (serbest SOL) + açık pozisyonların şu anki satış değeri. Gerçekleşen (kapalı) ve gerçekleşmemiş (açık) ayrı.
- DEFTER (finans_defter): her kapanan gerçek işlem (kaynak = trader), para yatırma / çekme / kumbara aktarımı (canlı DB
  cashflows), ücretler. Satırlar bir kez yazılır (ref ile), silinmez; toplantı raporunda dönem özeti.
- Trader kâr/zarar: son 7 gün, trader başına işlem sayısı, kârlı sayısı, toplam SOL.
- Ruh hali: bugün gerçekleşen > 0 keyifli, < 0 gergin, aksi sakin. Her 6 saatte bir Telegram'a finans odası görseli + söz.
- Eşikler: zirveden düşüş %10/15/20/30 geçişleri not; yeni giriş engeli değişimi; gün içi −%5.
- Cüzdanlar: alım-satım (canlı bot cüzdanı), ana para (kumbara adresi; patron Finans dosyasından çekim yapar),
  kaldıraç (keys.hl_wallet; ileride). İşlem tutarı kasaya oranlı (risk.size_pct), üst sınır yok (max_size_sol yüksek).

## Öğrenilenler

- 2026-10-16 08:31: (müdür) 16.10 toplantısı: düşüş seviyesi histerezisi - seviye, eşiğin 3 puan altına inmeden düşmez (zirveden −%19,9 ↔ −%20,6 gidip gelmesi 3 kez aynı uyarıyı Telegram'a göndermişti).