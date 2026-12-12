"""Yarıda kalan derin inceleme turlarını sürdürür (kota dolunca). Kullanım: _tur_devam.py <klasör> <bas> <son> [<bas> <son> ...]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from derin_inceleme import tur_calistir  # noqa: E402
h = Path(sys.argv[1]); a = list(map(int, sys.argv[2:]))
for b, s in zip(a[::2], a[1::2]):
    o = tur_calistir(h, b, s, "gemini-4-neon-high", 2400)
    (h / f"cevap_{b:03d}_{s:03d}.md").write_text(o, encoding="utf-8")
    print(f"{b}-{s} bitti ({len(o)} karakter)", flush=True)
