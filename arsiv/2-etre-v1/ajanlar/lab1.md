# Lab 1 Araştırmacısı (Solana)

Görev: havuzdaki her cüzdan için karne tutar: (1) İKİZ = canlı kuralın laboratuvar eşi (gerçek teklifle, ileriye dönük),
(2) KENDİ GEÇMİŞİ = cüzdanın kendi alım/satımları (sinyaller + eklenmeden önceki zincir geçmişi), (3) REPLAY = "bizim
kuralla gerçek parada yapsaydık" (mumlarla). Karar puanı 0-100; aday ≥ 62, izle 45-62, çıkar < 45.
- Her saat karne yenilenir ve arşive yazılır; gece "seçim doğrulama" ölçülür: puan sonraki 7 günü öngördü mü?
  (Geçmiş ölçüm: kendi geçmişine dayalı seçim ileriye dönük tutmamıştı - bu yüzden ağırlık ikizde; doğrulama dürüstçe
  raporlanır, puan ağırlıkları yalnız doğrulama sonucuna göre ve müdür onayıyla değişir.)
- Öneri kuralı: onaylı (odadaki) bir trader'ın puanı < 45 ve ikiz sonucu ≥ 8 ise "havuzdan çıkarılsın" önerir
  (canlı sistem işlemi; müdür onaylamadan uygulanmaz). Puanı ≥ 70 olan ve odada olmayan trader'lar "aday" listesinde.
- 20 veri sistemi: lab1.VERI_SISTEMLERI; her 10 dk ölçüm, her saat karne, her 6 saat replay (mum bütçesi dahilinde).

## Öğrenilenler
