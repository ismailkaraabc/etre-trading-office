"""15 Kas: tek tıkla kopyalama — etre2/pano.py (Windows panosu) ve panelin kopyalama sırası (ortak.js)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import pano  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


ok(pano.gecerli("So11111111111111111111111111111111111111112"), "solana adresi geçerli")
ok(pano.gecerli("0x000000000000000000000000000000000000dEaD"), "evm adresi geçerli")
ok(not pano.gecerli(""), "boş metin reddedilir")
ok(not pano.gecerli("a\nb"), "çok satırlı metin reddedilir")
ok(not pano.gecerli("x" * 201), "uzun metin reddedilir")
ok(not pano.gecerli(None) and not pano.gecerli(123), "metin olmayan reddedilir")
ok(pano.yaz("") is False, "geçersiz metin panoya yazılmaz")

js = (Path(__file__).resolve().parents[1] / "etre2" / "web" / "ortak.js").read_text(encoding="utf-8")
ok("/api/pano" in js and "execCommand" in js and "_kopyaKutusu" in js, "kopyalama: sunucu -> clipboard -> execCommand -> kutu")
ok("navigator.clipboard.writeText(k.dataset.kopya)" not in js, "eski tek yollu kopyalama kalktı")
src = (Path(__file__).resolve().parents[1] / "etre2" / "sunucu.py").read_text(encoding="utf-8")
ok('add_post("/api/pano"' in src, "POST /api/pano tanımlı (yalnız panel başlığıyla, _guvenlik)")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
