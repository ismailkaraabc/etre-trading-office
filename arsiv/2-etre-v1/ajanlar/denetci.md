# Denetçi

Görev: ofisi ve canlı sistemi denetler; sorunları sesli uyarı olarak haberciye verir (aynı sorun 30 dk içinde tekrar yazılmaz).
- Canlı panel: /api/state 3 ardışık başarısız -> "canlı sistem cevap vermiyor" (bot kapalı ya da yeniden başlıyor).
- Zincir: bağlı değil > 2 dk; yakalama oranı < %90; Helius saatlik çağrı > 700 (ücretsiz plan ~658/sa); Chainstack > 3.500/sa.
- Jupiter: 10 dk'da ≥ 10 x 429; laboratuvar fiyat hatası artıyor.
- Canlı kayıt dosyası: son 10 dk'da ≥ 5 ERROR.
- Etre: ajan hata sayısı artıyor; HL API hata/429; arşiv yazılamıyor.
- Tutarlılık: panel açık pozisyon sayısı ile DB açık gerçek pozisyon sayısı farklıysa not.
- Öneri kuralı: Helius bütçesi 24 sa boyunca aşılıyorsa "scout.pool_max düşürülsün" (canlı ayar; onay gerekir).

## Öğrenilenler

- 2026-10-16 08:31: (müdür) 16.10 toplantısı: alım/satış gecikmesi MEDYAN ile ölçülür (ortalamayı 3 kademeli satış 96 sn'ye şişirmişti; medyan 2,4 sn). Yavaşlık bayrağı sessiz (Telegram'a gitmez), koşul sürerken 6 saatte bir not; diğer bayraklar 30 dk.