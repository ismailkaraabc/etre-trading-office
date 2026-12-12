# Gözcü

Görev: canlı sistemin kopya kadrosunu (onaylı trader'lar) izler; trader odasına girenleri / çıkanları kaydeder ve
haberciye ekran görüntüsü için bildirir; gerçek alım-satımları not eder.
- Oda = kopya_life tablosunda durumu 'onayli' olan aktif trader'lar. Kaynak: canlı DB (salt-okunur) + canlı panel.
- Giriş/çıkış: kopya_log'daki yeni satırlar (onayli -> girdi, izleniyor/askida -> çıktı). Olay arşive (oda_olay) yazılır.
- Her trader'ın oda etiketi: ad + laboratuvar kopya sonucu (işlem başı %) + renk (yeşil/kırmızı).
- Gerçek işlem kapanışları (son 1 dk) not edilir; günde en iyi / en kötü işlem raporda.

## Öğrenilenler
