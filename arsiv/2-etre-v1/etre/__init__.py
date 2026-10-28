"""Etre Ofis - FomoKiller'ın üstünde çalışan, canlı sisteme dokunmayan ofis katmanı (15 Ekim 2026).

Canlı para sistemi (fomokiller/) olduğu gibi çalışır; Etre ayrı bir süreçtir: canlı veritabanını salt-okunur izler,
canlı panelin yerel API'sinden (http://127.0.0.1:8765/api/state) özet çeker, kendi arşivine (etre/data/arsiv.db)
yazar, kendi paneli (http://127.0.0.1:8790) ve kendi Telegram botu vardır. Canlı sisteme yazan tek yol, müdürün
(kullanıcı) onayladığı bir öneri uygulandığında canlı panelin ayar API'sine atılan açık ve kayıtlı bir istektir.

Ofis: her iş bir ajanın (çalışan) masasında yapılır; ajanlar not tutar, birbirine mesaj atar; akşam toplantısında
bulgular ve öneriler müdürün makam odasına gelir, onaylananlar uygulanır.
"""
AD = "Etre Trading-Bot Office"
KISA = "etre"
SURUM = "3.0"
