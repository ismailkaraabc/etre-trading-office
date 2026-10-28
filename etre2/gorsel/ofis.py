"""Piksel ofis — giriş noktası. Çizim ve plan gorsel/izo.py'de (izometrik); burası üretimi ve Telegram oda görselini dışa verir.
Eski üstten görünüm araclar/eski_ofis/ altında saklıdır."""
from __future__ import annotations

from pathlib import Path

from . import RENK
from .izo import WEB, oda_resmi, sahne, trader_gorunum, vardiya  # noqa: F401  (dışa açılan arayüz)
from .izo import uret as _izo_uret

__all__ = ["WEB", "oda_resmi", "sahne", "trader_gorunum", "vardiya", "uret", "simge"]


def uret(hedef: Path = WEB, paralel: bool = False) -> dict:
    sonuc = _izo_uret(hedef, paralel)
    from .pfont import glif_json, logo
    (hedef / "glif.json").write_text(glif_json(), encoding="utf-8")
    logo(6).save(hedef / "logo.png")
    simge(hedef / "simge.png", hedef.parent.parent / "simge.ico")
    return sonuc


def simge(png: Path, ico: Path | None = None):
    """Uygulama simgesi: koyu yuvarlak kare üzerinde altın piksel 'E' + camgöbeği 'v2' noktası."""
    from PIL import Image as _I, ImageDraw as _D
    n = 256
    im = _I.new("RGBA", (n, n), (0, 0, 0, 0))
    d = _D.Draw(im)
    d.rounded_rectangle([8, 8, n - 8, n - 8], 44, fill=RENK["zemin"] + (255,), outline=RENK["cizgi"] + (255,), width=6)
    E_ = ["######", "######", "##    ", "##### ", "##### ", "##    ", "##    ", "######", "######"]
    o = 18
    x0, y0 = (n - 6 * o) // 2 - 10, (n - 9 * o) // 2
    for sy, sat in enumerate(E_):
        for sx, c in enumerate(sat):
            if c == "#":
                d.rectangle([x0 + sx * o + 6, y0 + sy * o + 6, x0 + (sx + 1) * o + 5, y0 + (sy + 1) * o + 5], fill=(120, 80, 20, 255))
                d.rectangle([x0 + sx * o, y0 + sy * o, x0 + (sx + 1) * o - 1, y0 + (sy + 1) * o - 1], fill=RENK["altin"] + (255,))
    d.rectangle([n - 70, n - 74, n - 44, n - 48], fill=RENK["spot"] + (255,))
    im.save(png)
    if ico:
        im.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


if __name__ == "__main__":
    print(uret(paralel=True))
