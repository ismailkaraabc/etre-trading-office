"""Piksel yazı tipi (5×7, Türkçe büyük harfler dahil) + logo üretici. Pillow ve tarayıcı aynı glifleri kullanır
(web/glif.json olarak dışa aktarılır)."""
from __future__ import annotations

import json

# Her glif 7 satır, 5 sütun ('#' = dolu). Küçük harfler büyüğe çevrilir (Türkçe kurallarıyla: i->İ, ı->I).
G = {
    "A": [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "B": ["#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "],
    "C": [" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### "],
    "Ç": [" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### ", "  ## "],
    "D": ["#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "],
    "E": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    "F": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "],
    "G": [" ### ", "#   #", "#    ", "# ###", "#   #", "#   #", " ####"],
    "Ğ": [" ### ", "     ", " ####", "#    ", "# ###", "#   #", " ####"],
    "H": ["#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "I": [" ### ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "],
    "İ": ["  #  ", " ### ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "],
    "J": ["  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "],
    "K": ["#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"],
    "L": ["#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"],
    "M": ["#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"],
    "N": ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
    "O": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "Ö": ["#   #", " ### ", "#   #", "#   #", "#   #", "#   #", " ### "],
    "P": ["#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "],
    "Q": [" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"],
    "R": ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
    "S": [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "],
    "Ş": [" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### ", "  ## "],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    "U": ["#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "Ü": ["#   #", "     ", "#   #", "#   #", "#   #", "#   #", " ### "],
    "V": ["#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "X": ["#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"],
    "Y": ["#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "],
    "Z": ["#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"],
    "0": [" ### ", "#   #", "#  ##", "# # #", "##  #", "#   #", " ### "],
    "1": ["  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "],
    "2": [" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"],
    "3": ["#####", "   # ", "  #  ", "   # ", "    #", "#   #", " ### "],
    "4": ["   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "],
    "5": ["#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "],
    "6": ["  ## ", " #   ", "#    ", "#### ", "#   #", "#   #", " ### "],
    "7": ["#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "],
    "8": [" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "],
    "9": [" ### ", "#   #", "#   #", " ####", "    #", "   # ", " ##  "],
    " ": ["     "] * 7,
    ".": ["     "] * 5 + [" ##  ", " ##  "],
    ",": ["     "] * 4 + [" ##  ", " ##  ", " #   "],
    ":": ["     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", "     "],
    "-": ["     ", "     ", "     ", " ### ", "     ", "     ", "     "],
    "−": ["     ", "     ", "     ", " ### ", "     ", "     ", "     "],
    "+": ["     ", "  #  ", "  #  ", "#####", "  #  ", "  #  ", "     "],
    "%": ["##   ", "##  #", "   # ", "  #  ", " #   ", "#  ##", "   ##"],
    "$": ["  #  ", " ####", "# #  ", " ### ", "  # #", "#### ", "  #  "],
    "/": ["     ", "    #", "   # ", "  #  ", " #   ", "#    ", "     "],
    "!": ["  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "],
    "?": [" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "],
    "(": ["   # ", "  #  ", " #   ", " #   ", " #   ", "  #  ", "   # "],
    ")": [" #   ", "  #  ", "   # ", "   # ", "   # ", "  #  ", " #   "],
    "'": ["  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "],
    "·": ["     ", "     ", "     ", "  #  ", "     ", "     ", "     "],
    "×": ["     ", "#   #", " # # ", "  #  ", " # # ", "#   #", "     "],
    "#": [" # # ", " # # ", "#####", " # # ", "#####", " # # ", " # # "],
    "=": ["     ", "     ", "#####", "     ", "#####", "     ", "     "],
    ">": [" #   ", "  #  ", "   # ", "    #", "   # ", "  #  ", " #   "],
    "<": ["   # ", "  #  ", " #   ", "#    ", " #   ", "  #  ", "   # "],
    "_": ["     "] * 6 + ["#####"],
    "→": ["     ", "  #  ", "   # ", "#####", "   # ", "  #  ", "     "],
}
TR_BUYUK = str.maketrans({"i": "İ", "ı": "I", "ç": "Ç", "ğ": "Ğ", "ö": "Ö", "ş": "Ş", "ü": "Ü", "â": "A",
                          "Â": "A", "î": "İ", "û": "U", "–": "-", "—": "-", "…": "."})


def buyut(metin: str, ingilizce: bool = False) -> str:
    """Türkçe büyük harf (i->İ). İngilizce kelimeler (TRADING) için ingilizce=True: i->I."""
    if ingilizce:
        return metin.upper()
    return metin.translate(TR_BUYUK).upper()


def genislik(metin: str, olcek: int = 1, aralik: int = 1) -> int:
    return max(0, len(metin) * (5 + aralik) - aralik) * olcek


def ciz(draw, x: int, y: int, metin: str, renk, olcek: int = 2, aralik: int = 1, ingilizce: bool = False,
        golge=None):
    """Pillow ImageDraw üzerine piksel yazı. Döner: genişlik (px)."""
    m = buyut(metin, ingilizce).replace("Â", "A")
    cx = x
    for ch in m:
        g = G.get(ch) or G["?"]
        for sy, satir in enumerate(g):
            for sx, p in enumerate(satir):
                if p == "#":
                    if golge:
                        draw.rectangle([cx + sx * olcek + olcek, y + sy * olcek + olcek,
                                        cx + sx * olcek + 2 * olcek - 1, y + sy * olcek + 2 * olcek - 1], fill=golge)
                    draw.rectangle([cx + sx * olcek, y + sy * olcek, cx + sx * olcek + olcek - 1,
                                    y + sy * olcek + olcek - 1], fill=renk)
        cx += (5 + aralik) * olcek
    return cx - x - aralik * olcek


def glif_json() -> str:
    return json.dumps({k: [r for r in v] for k, v in G.items()}, ensure_ascii=False)


def logo(olcek: int = 6, alt: bool = True):
    """ETRE v2 · TRADING OFFICE logosu (düz piksel). Döner: RGBA Image."""
    from PIL import Image, ImageDraw

    from . import RENK
    # büyük "ETRE" kendi 7x9 kalın glifleriyle (logoya özel), "v2" küçük
    KALIN = {
        "E": ["######", "######", "##    ", "##### ", "##### ", "##    ", "##    ", "######", "######"],
        "T": ["######", "######", "  ##  ", "  ##  ", "  ##  ", "  ##  ", "  ##  ", "  ##  ", "  ##  "],
        "R": ["##### ", "######", "##  ##", "##  ##", "##### ", "####  ", "## ## ", "##  ##", "##  ##"],
    }
    harf_w, harf_h, ara = 6, 9, 2
    ust_w = 4 * (harf_w + ara) - ara
    v2_w = genislik("V2", 1)
    gen = (ust_w + 3 + v2_w + 2) * olcek
    yuk = (harf_h + (10 if alt else 2)) * olcek
    im = Image.new("RGBA", (gen, yuk), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 0
    for ch in "ETRE":
        for sy, satir in enumerate(KALIN[ch]):
            for sx, p in enumerate(satir):
                if p == "#":
                    # alt sağa koyu gölge (derinlik), üstte altın
                    d.rectangle([(x + sx) * olcek + olcek // 2, sy * olcek + olcek // 2,
                                 (x + sx + 1) * olcek - 1 + olcek // 2, (sy + 1) * olcek - 1 + olcek // 2],
                                fill=(120, 80, 20, 255))
        for sy, satir in enumerate(KALIN[ch]):
            for sx, p in enumerate(satir):
                if p == "#":
                    renk = RENK["altin"] if sy < 7 else (214, 150, 46)
                    d.rectangle([(x + sx) * olcek, sy * olcek, (x + sx + 1) * olcek - 1, (sy + 1) * olcek - 1],
                                fill=renk + (255,))
        x += harf_w + ara
    ciz(d, (ust_w + 3) * olcek, 2 * olcek, "v2", RENK["spot"] + (255,), olcek=olcek, ingilizce=True)
    if alt:
        yazi = "TRADING OFFICE"
        w = genislik(yazi, max(2, olcek // 3))
        ciz(d, (gen - w) // 2, (harf_h + 3) * olcek, yazi, RENK["soluk"] + (255,), olcek=max(2, olcek // 3),
            ingilizce=True)
    return im
