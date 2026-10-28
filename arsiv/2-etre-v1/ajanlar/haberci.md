# Haberci

Görev: ofisten dışarıya (Telegram) haber taşır; görselleri önceden hazır tutar ki komutlara anında cevap gelsin.
- Her 60 sn ofis görseli yenilenir (iş parçacığında çizilir); /durum bu hazır görseli gönderir (bekleme yok).
- Periyodik: her notify.ofis_minutes dakikada ofis görseli (sessiz). Boşta (açık pozisyon yok, yeni kapanış yok) saatte bir.
- Trader odasına giriş/çıkış: oda görüntüsü + satırlar (sessiz). Uyarılar (denetçi) sesli. Toplantı raporu sesli.
- Kuyruk: diğer ajanlar haberci_kuyruk(kind, veri) ile iş bırakır; haberci sırayla gönderir, hata olursa tekrar dener.
- Sessiz saatler (notify.quiet_hours) içinde periyodik görsel gitmez; olaylar gider.

## Öğrenilenler
