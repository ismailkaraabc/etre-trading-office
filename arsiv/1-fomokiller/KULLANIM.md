# FomoKiller (v7 · kopya sistemi)

FOMO trader'larını Solana'da cüzdandan izleyip kopyalayan bot. **Trader'a güven, garantiyi kural al:**
- Kadro: son 7 günde KENDİ işlemlerinde kârlı trader'lar (≥8 işlem, işlem başı ort > 0, en iyi işlemi hariç de kârlı,
  toplam $ kârı pozitif, ilk satışı medyan ≥ 2 dk). 10 dk'da bir yenilenir; değişiklikler Telegram'a gelir.
- Giriş: onaylı trader yeni token alınca beklemeden, en yakın fiyatla (fiyat farkı > %15 ise girmez). İlk 30 işlem yarım tutar.
- Çıkış (süre sınırı yok): 2x'te yarısı, 4x ve 8x'te kalanın yarısı, 16x'te hepsi. Trader kısmen satarsa aynı oranda,
  tamamını satarsa (ya da cüzdanında token kalmazsa) hepsi. Değer %50 düşerse hepsi.
- Onaylı trader'ı kopyalamaktan sonucumuz kötüyse (≥5 işlem, toplam −2 pozisyon) 72 sa askı.
Ayarlar: Ayarlar → Kopya sistemi (settings.json `copy`). Laboratuvar eski yöntemleri kâğıt üzerinde ölçmeye devam eder.

## Açma
- Masaüstündeki **FomoKiller** simgesine çift tıkla. Bot arka planda çalışmıyorsa başlatılır, panel açılır.
- Paneli kapatmak botu durdurmaz. Durdurmak için panelde **⏸ Durdur** ya da Telegram'da `/dur`.
- Kod güncellenince çekirdek ~1 dk yeniden başlar; panelde o sırada "Bot bağlantısı yok" yazar, kendiliğinden geçer.

## Panel
| Sekme | İçerik |
|---|---|
| Akış | Kasa / bugün / sonuç kutuları, trader'ların alım-satımları ve beynin kararı (girdi / girmedi · neden), açık pozisyonlar |
| Kopya | Kopya defteri sonucu, kadro tablosu (trader'ın kendi işlemleri, onaylı / askıda / izleniyor), çıkış kuralları, strateji; altta laboratuvar (bilgi) |
| İşlemler | Açık pozisyonlar (kapat düğmesi), kapanan işlemler, son sinyaller |
| Havuz | Kadro yöneticisi (şimdi araştır / deneme), trader ekle, havuz tablosu (profil, laboratuvar karnesi, durum), ekleme/çıkarma kaydı |
| Kasa | Kasa değeri, kâr, zirveden düşüş, kasa görseli (Telegram'a giden), risk durumu, kumbara / para çekme / acil, CSV, kasayı sıfırla |
| Ölçüm | Her sinyalin sonrası ölçülür: ne kazandırıyor (aday → doğrulandı), ne kaybettiriyor, fiyat verisi sağlığı |
| Ayarlar | Mod (SİM / CANLI), risk ve kasa ayarları, beyin ayarları (keşif, kalabalık filtresi, fiyat farkı, stop), cüzdan, bağlantılar |
| Kayıt | Botun canlı kaydı · Hepsi / Uyarı / Hata filtresi ve arama |

Klavye: `1`–`8` sekmeler (sekme adlarının yanındaki numaralar). Bot bağlantısı koparsa üstte sarı şerit çıkar, kendiliğinden kaybolur.

## Telegram
`/durum` (kısa durum + kasa görseli) · `/kasa` · `/islemler` · `/kadro` · `/rapor` · `/arastir` · `/dur` · `/devam` · `/yardim`
Otomatik: her 30 dk durum + kasa görseli (sessiz), 21:00 günlük rapor, gerçek alım/satışlar anında, uyarılar anında.

## Kasa, risk ve para çekme
Kurallar ve senaryolar: **KASA_VE_RISK.md**. Kısaca: işlem tutarı = kasa × %6 (keşif yarısı), toplam açık ≤ %45,
günlük −%10 / haftalık −%20 kayıpta yeni giriş yok, zirveden −%30'da kilit (/devam ile açılır).

## Gerçek işleme geçiş
1. Ayarlar → Cüzdan → **Yeni cüzdan oluştur** → "Yedek: private key'i göster" → "Yedeği doğrula".
2. Bu adrese Solana ağı üzerinden SOL gönder.
3. **Deneme işlemi** (0.01 SOL al-sat). Başarılı olmadan CANLI açılmaz.
4. **CANLI moda geç** (onay: `CANLI`). Kopya sistemi açıksa (varsayılan) gerçek para onaylı kadronun yeni alımlarına girer.
5. Kasa → Kumbara: kendi ana cüzdan adresini kaydet (kâr ve para çekme oraya gider).

## Dosyalar
`settings.json` ayarlar (değişiklik 2 sn içinde uygulanır; keys/endpoints/web değişirse çekirdek yeniden başlar) ·
`data/fomokiller.db` veritabanı · `data/app.log` kayıt · `data/reports/` günlük incelemeler · `fomokiller_prev/` önceki sürüm.
Testler: `python tests/test_*.py` (proje kökünden, PYTHONIOENCODING=utf-8).
