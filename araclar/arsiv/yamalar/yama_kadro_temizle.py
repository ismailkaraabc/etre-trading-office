"""2 Kas: bülten/metin içindeki ölü oda (kadro) dallarını sil."""
from pathlib import Path

p = Path("etre2/gorsel/bulten.py")
s = p.read_text(encoding="utf-8")
a = s.index('    if tur == "kadro":')
b = s.index('    if tur in ("uyari", "cekim", "karar", "ara")')
s = s[:a] + s[b:]
s = s.replace("(alım, satış, kâr satışı, oda giriş/çıkış,\nuyarı", "(alım, satış, kâr satışı,\nuyarı")
p.write_text(s, encoding="utf-8")

p = Path("etre2/telegram/metin.py")
s = p.read_text(encoding="utf-8")
a = s.index("def kadro(o: dict, t: dict | None)")
b = s.index("def olay_metni(")
s = s[:a] + s[b:]
a = s.index('    if tur == "kadro":')
b = s.index('    if tur == "cekim":')
s = s[:a] + s[b:]
p.write_text(s, encoding="utf-8")
print("ok")
