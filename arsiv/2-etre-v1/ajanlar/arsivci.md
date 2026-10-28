# Arşivci

Görev: her şeyi kayıt altına alır, yıllar sonra bile bulunabilir tutar.
- Her 10 dk canlı sistemden tam anlık görüntü (kasa, kadro, açık pozisyonlar, sağlık, ayar özeti) -> kayit canli/state.
- Her gece 03:00 dünün kayıtları data/arsiv/YYYY-MM/<gün>-<tablo>.jsonl.gz olarak rafa kaldırılır (silinmez);
  keep_days_db günden eski ve rafa kaldırılmış kayıt/ölçüm satırları veritabanından budanır (notlar, kararlar, raporlar kalır).
- Araştırma: bir soru geldiğinde (panel/Telegram "ara"), arşivde arar ve sonucu kayda yazar; o sırada masada "ARAŞTIRMA".
- Envanter raporu: tablo sayıları, seri sayısı, dosya boyutu, raftaki gün sayısı.

## Öğrenilenler
