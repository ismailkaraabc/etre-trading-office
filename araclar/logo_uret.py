"""etre logosu (kayık daire, 11 Kas Bilanço tasarım sistemi) -> simge.ico, etre2/web/simge.png, etre2/web/logo.png.

İşaret: 32 birimlik ızgarada yarıçapı 12 olan daire, dikey boşlukla ikiye bölünür; sol yarı 2 birim aşağı, sağ yarı 2 birim
yukarı kayar. Küçük boyutlarda boşluk açılır (20 px: 3, 16 px: 4) ki iki yarı birbirine karışmasın.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\logo_uret.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
MUREKKEP = (10, 10, 10, 255)
BEYAZ = (255, 255, 255, 255)
SS = 8                                                   # süper örnekleme (kenar yumuşatma)


def bosluk(px: int) -> float:
    return 4.0 if px <= 16 else 3.0 if px <= 24 else 2.0


def isaret(px: int, renk=MUREKKEP, zemin=None, koseli: bool = False) -> Image.Image:
    """px×px işaret. zemin verilirse yuvarlak köşeli kare uygulama simgesi (işaret %70 boyda)."""
    n = px * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if zemin:
        d.rounded_rectangle([0, 0, n - 1, n - 1], radius=int(n * 0.23), fill=zemin)
        olc, kay = n * 0.70 / 32, n * 0.15
    else:
        olc, kay = n / 32, 0
    g = bosluk(px if not zemin else int(px * 0.7)) / 2
    r = 12 * olc
    cx, cy = 16 * olc + kay, 16 * olc + kay
    for yon, dy in ((-1, 2), (1, -2)):                  # sol yarı aşağı, sağ yarı yukarı
        x0 = cx + yon * g * olc
        kutu = [x0 - r, cy + dy * olc - r, x0 + r, cy + dy * olc + r]
        d.pieslice(kutu, 90 if yon < 0 else 270, 270 if yon < 0 else 450, fill=renk)
    return im.resize((px, px), Image.LANCZOS)


def logo_yazili(yukseklik: int = 160) -> Image.Image:
    """İşaret + 'etre' (Geist 500, aralık −%5), şeffaf zemin."""
    font = ImageFont.truetype(str(KOK / "etre2" / "web" / "fonts" / "Geist.ttf"), int(yukseklik * 0.62))
    font.set_variation_by_axes([500])
    yazi = "etre"
    harf = [font.getlength(c) for c in yazi]
    aralik = -0.05 * font.size
    gen = int(sum(harf) + aralik * (len(yazi) - 1))
    m = isaret(yukseklik)
    im = Image.new("RGBA", (yukseklik + int(yukseklik * 0.28) + gen + 8, yukseklik), (0, 0, 0, 0))
    im.alpha_composite(m, (0, 0))
    d = ImageDraw.Draw(im)
    x = yukseklik + int(yukseklik * 0.28)
    ust = (yukseklik - (font.getbbox("e")[3] - font.getbbox("e")[1])) / 2 - font.getbbox("e")[1]
    for c, w in zip(yazi, harf):
        d.text((x, ust), c, font=font, fill=MUREKKEP)
        x += w + aralik
    return im


def main():
    web = KOK / "etre2" / "web"
    simgeler = [isaret(s, BEYAZ, zemin=MUREKKEP) for s in (16, 24, 32, 48, 64, 128, 256)]
    simgeler[-1].save(KOK / "simge.ico", sizes=[(s.width, s.height) for s in simgeler], append_images=simgeler[:-1])
    isaret(64, BEYAZ, zemin=MUREKKEP).save(web / "simge.png")        # favicon + tepsi simgesi
    logo_yazili(160).save(web / "logo.png")
    print("simge.ico, web/simge.png, web/logo.png yazıldı")


if __name__ == "__main__":
    main()
