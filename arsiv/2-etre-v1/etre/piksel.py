"""Piksel sanat çekirdeği: sprite atlası (karakterler, mobilya, zemin/duvar), 5x7 piksel yazı tipi ve çizim tuvali.

Tek kaynak: sprite'lar burada ÜRETİLİR (ASCII şablon + prosedürel çizim), web/sprites.png + web/atlas.json olarak
yazılır; panel (JS) ve Telegram görselleri (Python, Pillow) aynı atlası kullanır -> ofis her yerde aynı görünür.
Stil: 16 px taban karo, karakter 16x24, 1 px koyu kontur, 2-3 tonlu gölge, sıcak Stardew paleti; yüksek çözünürlük
için NEAREST ölçekleme (2x-4x). Yazı: büyük harf 5x7 (Türkçe harfler dahil), 6 px ilerleme.
"""
from __future__ import annotations

import json
from pathlib import Path

TILE = 16
CH_W, CH_H = 16, 24

# ---------------------------------------------------------------- palet (hex)
PAL = {
    "o": "#1b1a1f", "out": "#1b1a1f",
    # zeminler
    "wood1": "#c69a5c", "wood2": "#b88a4d", "wood3": "#9c7038", "wood4": "#d7ac6b",
    "tile1": "#d9d4c7", "tile2": "#cfc9bb", "tile3": "#b9b2a3",
    "lab1": "#b7c4c9", "lab2": "#a9b7bd", "lab3": "#8e9ca3",
    "dark1": "#3a3f4a", "dark2": "#333842", "dark3": "#2a2e36", "grid": "#4a5160",
    "carpet_r1": "#8d3b3b", "carpet_r2": "#7e3434", "carpet_b1": "#3b4f7a", "carpet_b2": "#34466c",
    "carpet_g1": "#4e7a4a", "carpet_g2": "#436b40",
    # duvar
    "wall1": "#e8dcc4", "wall2": "#d9ccb2", "wall3": "#c9bb9f", "wallb": "#6b4a2e", "wallt": "#8a6a46",
    "wallnavy": "#3d4d66", "wallnavy2": "#34425a",
    # mobilya
    "desk1": "#b07a3e", "desk2": "#c99253", "desk3": "#8a5a2a", "desk4": "#6b4420",
    "steel1": "#8d949c", "steel2": "#6d747c", "steel3": "#4e545b", "steel4": "#b7bcc2",
    "scr_off": "#20262e", "scr_on": "#1e3a5f", "scr_on2": "#2f5a8a", "scr_txt": "#8fd3ff", "scr_grn": "#5ad08a",
    "scr_red": "#ff7b6e", "scr_bar": "#f2c14e",
    "led_r": "#ff5a4a", "led_g": "#5aff8a", "led_y": "#ffd34e", "led_off": "#2b2f36",
    "plant1": "#3e8a3a", "plant2": "#2f6b2c", "plant3": "#57a64f", "pot1": "#9a5a2a", "pot2": "#7a4520",
    "paper": "#f3efe4", "paper2": "#e3dccb", "ink": "#2b2b35",
    "gold1": "#e3b341", "gold2": "#b8862b", "gold3": "#8a6420",
    "safe1": "#4a5563", "safe2": "#3a434f", "safe3": "#6b7785",
    "red1": "#b13a2e", "red2": "#8a2a22", "blue1": "#3b6ea8", "blue2": "#2c5280", "green1": "#3f8f4f",
    "white": "#f6f3ea",
}


def hexrgb(h: str) -> tuple:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


# ---------------------------------------------------------------- karakterler (16x24, ASCII)
CHAR_IDLE = [
    "....oooooooo....",
    "..ooHHHHHHHHoo..",
    ".oHHHHHHHHHHHHo.",
    ".oHHhHHHHHHHhHo.",
    ".oHHHHHHHHHHHHo.",
    ".oHSSSSSSSSSSHo.",
    ".oHSSSSSSSSSSHo.",
    "..oSSESSSSESSo..",
    "..oSSSSSSSSSSo..",
    "..oSSSSooSSSSo..",
    "...oSSSSSSSSo...",
    "....oooSSooo....",
    "...oCCCCCCCCo...",
    "..oCCCCCCCCCCo..",
    ".oSoCCCCCCCCoSo.",
    ".oSoCCCCCCCCoSo.",
    ".oSoCCDDDDCCoSo.",
    "..o.oCCCCCCo.o..",
    "....oPPPPPPo....",
    "....oPPPPPPo....",
    "....oPPPPPPo....",
    "....oPPooPPo....",
    "....oBBooBBo....",
    "....oooooooo....",
]
CHAR_BLINK = list(CHAR_IDLE)
CHAR_BLINK[7] = "..oSSoSSSSoSSo.."
CHAR_WALK1 = CHAR_IDLE[:18] + [
    "....oPPPPPPo....",
    "...oPPPoPPPo....",
    "...oPPo.oPPo....",
    "...oBBo..oPPo...",
    "...oooo..oBBo...",
    ".........oooo...",
]
CHAR_WALK2 = CHAR_IDLE[:18] + [
    "....oPPPPPPo....",
    "....oPPPoPPPo...",
    "....oPPo.oPPo...",
    "...oPPo..oBBo...",
    "...oBBo..oooo...",
    "...oooo.........",
]
CHAR_WORK = list(CHAR_IDLE)     # masada: kollar öne (omuz satırları)
CHAR_WORK[14] = "..oCCCCCCCCCCo.."
CHAR_WORK[15] = ".oSSoCCCCCCoSSo."
CHAR_WORK[16] = ".oSSoCDDDDCoSSo."
CHAR_WORK[17] = "..oo.oCCCCo.oo.."

# karakter paletleri: (saç, saç gölgesi, ten, gömlek, gömlek koyu, pantolon, bot)
SKINS = {"a": ("#f1c9a5", "#d9a97f"), "b": ("#d8a376", "#b9865c"), "c": ("#9c6b45", "#7d5436")}
CHAR_PALETTES = {
    "mudur":   ("#2a2a2e", "#111114", "a", "#2f3a4f", "#232b3b", "#1f2430", "#2a1a10"),   # koyu takım
    "kasadar": ("#5a3a1e", "#3f2812", "a", "#3f7a52", "#2f5d3e", "#2e3a55", "#3a2a1a"),
    "gozcu":   ("#d9b24a", "#b08d2f", "a", "#3b6ea8", "#2c5280", "#3d3d3d", "#2a1a10"),
    "lab1":    ("#a3452a", "#7d331f", "b", "#e8e4d8", "#c8c3b4", "#2e3a55", "#3a2a1a"),   # beyaz önlük
    "lab2":    ("#2a2a2e", "#111114", "b", "#e8e4d8", "#c8c3b4", "#3d3d3d", "#3a2a1a"),
    "arsivci": ("#8a8a8a", "#6a6a6a", "a", "#7a5a3a", "#5e452c", "#4a3a2a", "#2a1a10"),
    "haberci": ("#3b2412", "#241509", "c", "#b13a2e", "#8a2a22", "#2e3a55", "#2a1a10"),
    "denetci": ("#6b4a2e", "#4d3520", "b", "#5c4a8a", "#463869", "#2e3a55", "#3a2a1a"),
    # trader odası (döner): 8 renk
    "t0": ("#5a3a1e", "#3f2812", "a", "#c9663a", "#a04f2a", "#2e3a55", "#2a1a10"),
    "t1": ("#2a2a2e", "#111114", "b", "#3f8f4f", "#2f6b3b", "#3d3d3d", "#2a1a10"),
    "t2": ("#d9b24a", "#b08d2f", "a", "#8a3b8a", "#6a2d6a", "#2e3a55", "#3a2a1a"),
    "t3": ("#a3452a", "#7d331f", "c", "#2f8a8a", "#236b6b", "#3d3d3d", "#2a1a10"),
    "t4": ("#8a8a8a", "#6a6a6a", "b", "#b8862b", "#8a6420", "#2e3a55", "#3a2a1a"),
    "t5": ("#3b2412", "#241509", "a", "#3b6ea8", "#2c5280", "#3d3d3d", "#2a1a10"),
    "t6": ("#6b4a2e", "#4d3520", "c", "#b13a2e", "#8a2a22", "#2e3a55", "#2a1a10"),
    "t7": ("#f0e6c8", "#cfc2a0", "b", "#4a4a52", "#36363d", "#2e3a55", "#3a2a1a"),
}
TRADER_PALS = [k for k in CHAR_PALETTES if k.startswith("t")]
CHAR_FRAMES = {"idle": CHAR_IDLE, "blink": CHAR_BLINK, "walk1": CHAR_WALK1, "walk2": CHAR_WALK2, "work": CHAR_WORK}


def char_legend(pal: str) -> dict:
    h, hs, skin, c, d, p, b = CHAR_PALETTES[pal]
    s, ss = SKINS[skin]
    return {"o": PAL["o"], "H": h, "h": hs, "S": s, "E": "#1b1a1f", "C": c, "D": d, "P": p, "B": b, ".": None}


# ---------------------------------------------------------------- 5x7 piksel yazı tipi
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "Ç": [".####", "#....", "#....", "#....", ".####", "..#..", ".##.."],
    "Ğ": [".#.#.", ".####", "#....", "#.###", "#...#", "#...#", ".####"],
    "İ": ["..#..", ".....", "#####", "..#..", "..#..", "..#..", "#####"],
    "Ö": ["#...#", ".....", ".###.", "#...#", "#...#", "#...#", ".###."],
    "Ş": [".####", "#....", ".###.", "....#", "####.", "..#..", ".##.."],
    "Ü": ["#...#", ".....", "#...#", "#...#", "#...#", "#...#", ".###."],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": ["..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    ",": [".....", ".....", ".....", ".....", ".##..", "..#..", ".#..."],
    ":": [".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "/": ["....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."],
    "%": ["##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"],
    "(": ["..#..", ".#...", "#....", "#....", "#....", ".#...", "..#.."],
    ")": ["..#..", "...#.", "....#", "....#", "....#", "...#.", "..#.."],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."],
    "#": [".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."],
    "·": [".....", ".....", ".....", ".##..", ".##..", ".....", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    "<": ["...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."],
    ">": [".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
    "&": [".##..", "#..#.", "#..#.", ".##..", "#.#.#", "#..#.", ".##.#"],
    "*": [".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."],
    "'": ["..#..", "..#..", ".....", ".....", ".....", ".....", "....."],
    "\"": [".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."],
    "→": [".....", "..#..", "...#.", "#####", "...#.", "..#..", "....."],
    "←": [".....", "..#..", ".#...", "#####", ".#...", "..#..", "....."],
    "↑": ["..#..", ".###.", "#.#.#", "..#..", "..#..", "..#..", "..#.."],
    "↓": ["..#..", "..#..", "..#..", "..#..", "#.#.#", ".###.", "..#.."],
    "▪": [".....", ".....", ".###.", ".###.", ".###.", ".....", "....."],
    "│": ["..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "…": [".....", ".....", ".....", ".....", ".....", "#.#.#", "#.#.#"],
    "−": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
}
FONT_W, FONT_H, FONT_ADV = 5, 7, 6


def font_text(s: str) -> str:
    """Piksel yazıya uygun büyük harf (i→İ, ı→I); bilinmeyen karakterler '?'."""
    s = str(s).replace("i", "İ").replace("ı", "I").upper()
    return "".join(ch if ch in FONT else ("?" if not ch.isspace() else " ") for ch in s)


def text_width(s: str) -> int:
    n = len(font_text(s))
    return n * FONT_ADV - 1 if n else 0


# ---------------------------------------------------------------- sprite üretimi (Pillow)
def _img(w: int, h: int):
    from PIL import Image
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def from_ascii(rows: list[str], legend: dict):
    """ASCII şablon -> RGBA. Legend: karakter -> hex ya da None (saydam)."""
    w = len(rows[0])
    for r in rows:
        if len(r) != w:
            raise ValueError(f"satır genişliği {len(r)} != {w}: {r!r}")
    im = _img(w, len(rows))
    px = im.load()
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            c = legend.get(ch)
            if c:
                px[x, y] = hexrgb(c)
    return im


def _rect(im, x0, y0, x1, y1, color):
    """Dolgu (x1,y1 dahil)."""
    px = im.load()
    c = hexrgb(color) if isinstance(color, str) else color
    for y in range(max(0, y0), min(im.height, y1 + 1)):
        for x in range(max(0, x0), min(im.width, x1 + 1)):
            px[x, y] = c


def _px(im, x, y, color):
    if 0 <= x < im.width and 0 <= y < im.height:
        im.load()[x, y] = hexrgb(color) if isinstance(color, str) else color


def _outline(im, x0, y0, x1, y1, color=PAL["o"]):
    _rect(im, x0, y0, x1, y0, color)
    _rect(im, x0, y1, x1, y1, color)
    _rect(im, x0, y0, x0, y1, color)
    _rect(im, x1, y0, x1, y1, color)


def _floor(kind: str):
    im = _img(TILE, TILE)
    if kind == "wood":
        for y in range(TILE):
            base = PAL["wood1"] if (y // 4) % 2 == 0 else PAL["wood2"]
            _rect(im, 0, y, TILE - 1, y, base)
            if y % 4 == 3:
                _rect(im, 0, y, TILE - 1, y, PAL["wood3"])
        for y, x in ((1, 5), (5, 12), (9, 3), (13, 9)):
            _px(im, x, y, PAL["wood3"])
            _px(im, x + 1, y, PAL["wood4"])
    elif kind == "tile":
        for y in range(TILE):
            for x in range(TILE):
                c = PAL["tile1"] if ((x // 8) + (y // 8)) % 2 == 0 else PAL["tile2"]
                _px(im, x, y, c)
        _rect(im, 0, 0, TILE - 1, 0, PAL["tile3"])
        _rect(im, 0, 0, 0, TILE - 1, PAL["tile3"])
        _rect(im, 8, 0, 8, TILE - 1, PAL["tile3"])
        _rect(im, 0, 8, TILE - 1, 8, PAL["tile3"])
    elif kind == "lab":
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["lab1"])
        _rect(im, 0, 0, TILE - 1, 0, PAL["lab3"])
        _rect(im, 0, 0, 0, TILE - 1, PAL["lab3"])
        _rect(im, 1, 1, TILE - 1, 1, PAL["lab2"])
        _px(im, 13, 12, PAL["lab2"])
    elif kind == "dark":
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["dark1"])
        _rect(im, 0, 0, TILE - 1, 0, PAL["grid"])
        _rect(im, 0, 0, 0, TILE - 1, PAL["grid"])
        _rect(im, 1, 1, TILE - 1, TILE - 1, PAL["dark2"])
        _rect(im, 8, 1, 8, TILE - 1, PAL["dark3"])
        _rect(im, 1, 8, TILE - 1, 8, PAL["dark3"])
    elif kind.startswith("carpet"):
        a, b = PAL[kind + "1"], PAL[kind + "2"]
        for y in range(TILE):
            for x in range(TILE):
                _px(im, x, y, a if (x + y) % 2 == 0 or (x % 4 and y % 4) else b)
    return im


def _wall(kind: str):
    im = _img(TILE, TILE)
    if kind == "wall_top":            # duvarın üst kenarı (tavan çizgisi)
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["wall2"])
        _rect(im, 0, 0, TILE - 1, 1, PAL["o"])
        _rect(im, 0, 2, TILE - 1, 2, PAL["wall3"])
        for x in range(0, TILE, 8):
            _rect(im, x, 6, x + 6, 6, PAL["wall3"])
            _rect(im, x + 4, 11, x + 10, 11, PAL["wall3"])
    elif kind == "wall_face":         # alt kısım: süpürgelik
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["wall1"])
        _rect(im, 0, 11, TILE - 1, 12, PAL["wallt"])
        _rect(im, 0, 13, TILE - 1, 15, PAL["wallb"])
        _rect(im, 0, 15, TILE - 1, 15, PAL["o"])
    elif kind == "wall_side":
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["wall2"])
        _rect(im, 0, 0, 1, TILE - 1, PAL["o"])
        _rect(im, 14, 0, 15, TILE - 1, PAL["o"])
        _rect(im, 2, 0, 3, TILE - 1, PAL["wall3"])
    elif kind == "wall_navy":         # makam odası: koyu lambri
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["wallnavy"])
        _rect(im, 0, 11, TILE - 1, 12, PAL["wallt"])
        _rect(im, 0, 13, TILE - 1, 15, PAL["wallb"])
        _rect(im, 0, 15, TILE - 1, 15, PAL["o"])
        _rect(im, 7, 0, 7, 10, PAL["wallnavy2"])
    elif kind == "door":
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["wall1"])
        _rect(im, 2, 0, 13, 15, PAL["o"])
        _rect(im, 3, 0, 12, 14, PAL["desk3"])
        _rect(im, 4, 1, 11, 6, PAL["desk1"])
        _rect(im, 4, 8, 11, 13, PAL["desk1"])
        _px(im, 10, 8, PAL["gold1"])
    elif kind == "window":
        _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["wall2"])
        _rect(im, 2, 1, 13, 11, PAL["o"])
        _rect(im, 3, 2, 12, 10, "#9fd3f0")
        _rect(im, 3, 2, 12, 4, "#c7e8fa")
        _rect(im, 7, 2, 8, 10, PAL["o"])
        _rect(im, 3, 6, 12, 6, PAL["o"])
        _rect(im, 1, 12, 14, 12, PAL["wall3"])
    return im


def _desk():
    im = _img(32, 16)
    _rect(im, 1, 3, 30, 10, PAL["desk1"])
    _rect(im, 1, 3, 30, 4, PAL["desk2"])
    _rect(im, 1, 10, 30, 10, PAL["desk3"])
    _outline(im, 0, 2, 31, 11)
    for x in (2, 27):
        _rect(im, x, 12, x + 2, 15, PAL["desk4"])
        _rect(im, x, 12, x, 15, PAL["o"])
    return im


def _desk_big():
    im = _img(48, 20)
    _rect(im, 1, 3, 46, 13, "#6b4a2e")
    _rect(im, 1, 3, 46, 4, "#8a6a46")
    _rect(im, 1, 13, 46, 13, "#4d3520")
    _rect(im, 4, 6, 20, 11, "#2f5d3e")   # yeşil sumen
    _rect(im, 4, 6, 20, 6, "#3f7a52")
    _outline(im, 0, 2, 47, 14)
    for x in (2, 43):
        _rect(im, x, 15, x + 2, 19, "#3a2a1a")
        _rect(im, x, 15, x, 19, PAL["o"])
    _rect(im, 36, 1, 44, 2, PAL["gold1"])   # isimlik
    _rect(im, 36, 1, 44, 1, PAL["gold2"])
    return im


def _chair():
    im = _img(TILE, TILE)
    _rect(im, 4, 1, 11, 7, PAL["steel3"])
    _rect(im, 5, 2, 10, 6, PAL["dark1"])
    _outline(im, 3, 0, 12, 8)
    _rect(im, 3, 9, 12, 12, PAL["steel2"])
    _rect(im, 4, 9, 11, 10, PAL["dark1"])
    _outline(im, 2, 8, 13, 13)
    _rect(im, 7, 14, 8, 14, PAL["o"])
    _rect(im, 4, 15, 11, 15, PAL["o"])
    return im


def _monitor(mode: str):
    im = _img(TILE, TILE)
    _rect(im, 1, 1, 14, 10, PAL["o"])
    scr = {"off": PAL["scr_off"], "on": PAL["scr_on"], "chart": PAL["scr_on"], "train": PAL["scr_on"],
           "red": PAL["scr_on"], "green": PAL["scr_on"]}[mode]
    _rect(im, 2, 2, 13, 9, scr)
    if mode == "on":
        for y in (3, 5, 7):
            _rect(im, 3, y, 9 if y != 5 else 12, y, PAL["scr_txt"])
    elif mode == "chart":
        pts = [(3, 8), (4, 7), (5, 7), (6, 5), (7, 6), (8, 4), (9, 5), (10, 3), (11, 4), (12, 3)]
        for x, y in pts:
            _px(im, x, y, PAL["scr_grn"])
    elif mode == "red":
        pts = [(3, 3), (4, 4), (5, 4), (6, 5), (7, 6), (8, 6), (9, 7), (10, 7), (11, 8), (12, 8)]
        for x, y in pts:
            _px(im, x, y, PAL["scr_red"])
    elif mode == "green":
        pts = [(3, 8), (4, 7), (5, 7), (6, 6), (7, 5), (8, 5), (9, 4), (10, 4), (11, 3), (12, 3)]
        for x, y in pts:
            _px(im, x, y, PAL["scr_grn"])
    elif mode == "train":
        _rect(im, 3, 4, 12, 4, PAL["scr_txt"])
        _rect(im, 3, 6, 12, 7, PAL["dark3"])
        _rect(im, 3, 6, 8, 7, PAL["scr_bar"])
    _rect(im, 6, 11, 9, 12, PAL["steel2"])
    _rect(im, 4, 13, 11, 13, PAL["o"])
    return im


def _server(frame: int):
    im = _img(TILE, 32)
    _rect(im, 1, 0, 14, 31, PAL["steel3"])
    _outline(im, 0, 0, 15, 31)
    for i in range(6):
        y = 2 + i * 5
        _rect(im, 2, y, 13, y + 3, PAL["steel2"])
        _rect(im, 2, y, 13, y, PAL["steel1"])
        on = (i + frame) % 3 != 0
        _px(im, 11, y + 2, PAL["led_g"] if on else PAL["led_off"])
        _px(im, 12, y + 2, PAL["led_y"] if (i + frame) % 2 == 0 else PAL["led_off"])
        if i == 2 and frame == 1:
            _px(im, 10, y + 2, PAL["led_r"])
    return im


def _plant():
    im = _img(TILE, TILE)
    _rect(im, 5, 11, 10, 14, PAL["pot1"])
    _rect(im, 5, 11, 10, 11, PAL["pot2"])
    _outline(im, 4, 10, 11, 15)
    for x, y, c in ((7, 3, "plant3"), (6, 4, "plant1"), (8, 4, "plant1"), (5, 6, "plant1"), (9, 6, "plant3"),
                    (7, 5, "plant2"), (4, 8, "plant1"), (10, 8, "plant1"), (6, 8, "plant2"), (8, 8, "plant2"),
                    (7, 9, "plant1"), (5, 9, "plant3"), (9, 9, "plant1"), (3, 7, "plant3"), (11, 7, "plant2")):
        _px(im, x, y, PAL[c])
    _px(im, 7, 2, PAL["o"])
    return im


def _bookshelf():
    im = _img(TILE, 32)
    _rect(im, 1, 1, 14, 30, PAL["desk3"])
    _outline(im, 0, 0, 15, 31)
    cols = ["#b13a2e", "#3b6ea8", "#3f8f4f", "#e3b341", "#8a3b8a", "#2f8a8a", "#d7ac6b", "#4a4a52"]
    for row in range(3):
        y0 = 3 + row * 9
        _rect(im, 2, y0 + 7, 13, y0 + 7, PAL["desk4"])
        x = 2
        i = row * 3
        while x < 13:
            w = 2 if (i % 3) else 3
            _rect(im, x, y0 + (i % 2), x + w - 1, y0 + 6, cols[i % len(cols)])
            x += w + 1
            i += 1
    return im


def _whiteboard():
    im = _img(32, 16)
    _rect(im, 1, 1, 30, 12, PAL["paper"])
    _outline(im, 0, 0, 31, 13)
    _rect(im, 1, 13, 30, 14, PAL["steel2"])
    _rect(im, 3, 3, 14, 3, PAL["blue1"])
    _rect(im, 3, 6, 20, 6, PAL["red1"])
    _rect(im, 3, 9, 10, 9, PAL["ink"])
    pts = [(18, 10), (20, 9), (22, 9), (24, 7), (26, 8), (28, 5)]
    for x, y in pts:
        _px(im, x, y, PAL["green1"])
    return im


def _cabinet():
    im = _img(TILE, TILE)
    _rect(im, 2, 1, 13, 14, PAL["steel2"])
    _outline(im, 1, 0, 14, 15)
    for y in (3, 8):
        _rect(im, 3, y, 12, y + 3, PAL["steel1"])
        _rect(im, 6, y + 1, 9, y + 1, PAL["o"])
    return im


def _safe():
    im = _img(TILE, TILE)
    _rect(im, 2, 1, 13, 14, PAL["safe1"])
    _rect(im, 3, 2, 12, 2, PAL["safe3"])
    _outline(im, 1, 0, 14, 15)
    _rect(im, 5, 5, 9, 9, PAL["safe2"])
    _outline(im, 5, 5, 9, 9, PAL["safe3"])
    _px(im, 7, 7, PAL["gold1"])
    _rect(im, 11, 6, 12, 8, PAL["gold2"])
    return im


def _coins():
    im = _img(TILE, TILE)
    for x, y in ((3, 10), (7, 11), (11, 10), (5, 7), (9, 8), (7, 4)):
        _rect(im, x - 1, y - 1, x + 1, y + 1, PAL["gold2"])
        _px(im, x, y, PAL["gold1"])
        _px(im, x - 1, y - 1, PAL["gold3"])
    return im


def _coffee():
    im = _img(TILE, TILE)
    _rect(im, 3, 2, 12, 13, PAL["steel2"])
    _rect(im, 3, 2, 12, 3, PAL["steel1"])
    _outline(im, 2, 1, 13, 14)
    _rect(im, 5, 5, 10, 7, PAL["dark3"])
    _px(im, 9, 6, PAL["led_r"])
    _rect(im, 6, 10, 9, 12, PAL["paper"])
    _px(im, 7, 9, PAL["desk3"])
    return im


def _radio():
    im = _img(TILE, TILE)
    _rect(im, 7, 1, 8, 6, PAL["steel1"])
    _px(im, 7, 0, PAL["led_r"])
    _rect(im, 2, 7, 13, 14, PAL["dark1"])
    _outline(im, 1, 6, 14, 15)
    _rect(im, 4, 9, 7, 12, PAL["scr_on2"])
    _rect(im, 9, 9, 11, 9, PAL["led_g"])
    _rect(im, 9, 11, 11, 11, PAL["led_y"])
    return im


def _painting():
    im = _img(TILE, TILE)
    _rect(im, 1, 1, 14, 12, PAL["gold2"])
    _rect(im, 3, 3, 12, 10, "#3b4f7a")
    _rect(im, 3, 7, 12, 10, "#2f6b2c")
    _px(im, 10, 4, PAL["gold1"])
    _rect(im, 3, 7, 12, 7, "#57a64f")
    _outline(im, 0, 0, 15, 13)
    return im


def _clock():
    im = _img(TILE, TILE)
    _rect(im, 4, 2, 11, 9, PAL["paper"])
    _outline(im, 3, 1, 12, 10)
    _rect(im, 7, 4, 7, 5, PAL["o"])
    _rect(im, 8, 5, 9, 5, PAL["o"])
    return im


def _printer():
    im = _img(TILE, TILE)
    _rect(im, 2, 6, 13, 13, PAL["steel1"])
    _rect(im, 2, 6, 13, 7, PAL["steel4"])
    _outline(im, 1, 5, 14, 14)
    _rect(im, 4, 2, 11, 5, PAL["paper"])
    _rect(im, 5, 9, 10, 9, PAL["dark3"])
    _px(im, 12, 9, PAL["led_g"])
    return im


def _rug():
    im = _img(32, 32)
    for y in range(32):
        for x in range(32):
            dx, dy = (x - 15.5) / 16, (y - 15.5) / 16
            d = dx * dx + dy * dy
            if d <= 1.0:
                _px(im, x, y, "#7e3434" if d > 0.78 else ("#8d3b3b" if d > 0.4 else "#a04545"))
                if 0.74 < d <= 0.78:
                    _px(im, x, y, PAL["gold2"])
    return im


def _lamp():
    im = _img(TILE, TILE)
    _rect(im, 5, 1, 10, 5, "#e8d49a")
    _rect(im, 5, 1, 10, 1, "#f6e9b8")
    _outline(im, 4, 0, 11, 6)
    _rect(im, 7, 7, 8, 12, PAL["steel2"])
    _rect(im, 5, 13, 10, 14, PAL["steel3"])
    return im


def _icon(kind: str):
    im = _img(8, 8)
    if kind == "dot_g":
        _rect(im, 2, 2, 5, 5, PAL["led_g"])
        _outline(im, 1, 1, 6, 6)
    elif kind == "dot_r":
        _rect(im, 2, 2, 5, 5, PAL["led_r"])
        _outline(im, 1, 1, 6, 6)
    elif kind == "dot_y":
        _rect(im, 2, 2, 5, 5, PAL["led_y"])
        _outline(im, 1, 1, 6, 6)
    elif kind == "coin":
        _rect(im, 2, 1, 5, 6, PAL["gold1"])
        _rect(im, 1, 2, 6, 5, PAL["gold1"])
        _px(im, 3, 3, PAL["gold2"])
        _outline(im, 1, 1, 6, 6, PAL["gold3"])
    elif kind == "zz":
        for x, y in ((2, 1), (3, 1), (4, 1), (3, 2), (2, 3), (3, 3), (4, 3), (5, 5), (6, 5), (5, 6), (5, 7), (6, 7)):
            _px(im, x, y, PAL["scr_txt"])
    elif kind == "bubble":
        _rect(im, 1, 1, 6, 5, PAL["paper"])
        _outline(im, 0, 0, 7, 6)
        _px(im, 2, 7, PAL["o"])
    return im




# ---------------------------------------------------------------- ofis v2 mobilyası (15 Ekim akşam: büyük ofis)
def _table_big():
    """Toplantı masası 48x32 (yuvarlatılmış kenar, koyu kontur)."""
    im = _img(48, 32)
    _rect(im, 2, 4, 45, 24, "#7a5a3a")
    _rect(im, 2, 4, 45, 5, "#9a7a52")
    _rect(im, 2, 24, 45, 25, "#4d3520")
    for x, y in ((2, 4), (45, 4), (2, 25), (45, 25)):
        _px(im, x, y, (0, 0, 0, 0))
    _outline(im, 1, 3, 46, 26)
    _px(im, 1, 3, (0, 0, 0, 0)); _px(im, 46, 3, (0, 0, 0, 0)); _px(im, 1, 26, (0, 0, 0, 0)); _px(im, 46, 26, (0, 0, 0, 0))
    _rect(im, 20, 10, 27, 17, "#2f5d3e")      # sumen / not defteri
    _rect(im, 20, 10, 27, 10, "#3f7a52")
    _rect(im, 8, 9, 11, 11, PAL["paper"])     # kağıtlar
    _rect(im, 36, 15, 39, 17, PAL["paper"])
    for x in (6, 40):
        _rect(im, x, 27, x + 2, 31, "#3a2a1a")
        _rect(im, x, 27, x, 31, PAL["o"])
    return im


def _water_cooler():
    im = _img(TILE, 24)
    _rect(im, 4, 1, 11, 9, "#7fc8f0")
    _rect(im, 4, 1, 11, 2, "#b5e2fa")
    _rect(im, 5, 5, 10, 8, "#5fb3e6")
    _outline(im, 3, 0, 12, 10)
    _rect(im, 3, 11, 12, 21, PAL["paper"])
    _rect(im, 3, 11, 12, 12, "#e3dccb")
    _outline(im, 2, 10, 13, 22)
    _px(im, 9, 14, PAL["blue1"])
    _px(im, 6, 14, PAL["red1"])
    _rect(im, 4, 22, 11, 23, PAL["o"])
    return im


def _bench():
    im = _img(32, 16)
    _rect(im, 1, 5, 30, 9, PAL["desk1"])
    _rect(im, 1, 5, 30, 5, PAL["desk2"])
    _rect(im, 1, 9, 30, 9, PAL["desk3"])
    _outline(im, 0, 4, 31, 10)
    _rect(im, 1, 1, 30, 3, PAL["desk1"])
    _outline(im, 0, 0, 31, 4)
    for x in (2, 28):
        _rect(im, x, 11, x + 1, 15, PAL["desk4"])
    return im


def _antenna(frame: int):
    im = _img(TILE, 32)
    _rect(im, 7, 4, 8, 28, PAL["steel1"])
    _rect(im, 7, 4, 7, 28, PAL["steel2"])
    _rect(im, 3, 27, 12, 30, PAL["steel3"])
    _outline(im, 2, 26, 13, 31)
    for y, w in ((6, 1), (10, 2), (14, 3)):
        _rect(im, 7 - w, y, 8 + w, y, PAL["steel1"])
    _rect(im, 4, 2, 11, 3, PAL["steel4"])
    _px(im, 7, 1, PAL["led_r"] if frame == 0 else PAL["led_off"])
    _px(im, 8, 1, PAL["led_r"] if frame == 0 else PAL["led_off"])
    return im


def _screens():
    """Duvar ekranları 48x16: üç monitör (grafik, liste, kırmızı grafik)."""
    im = _img(48, 16)
    for i, mode in enumerate(("green", "on", "red")):
        x0 = i * 16
        _rect(im, x0 + 1, 2, x0 + 14, 12, PAL["o"])
        _rect(im, x0 + 2, 3, x0 + 13, 11, PAL["scr_on"])
        if mode == "on":
            for y in (4, 6, 8, 10):
                _rect(im, x0 + 3, y, x0 + 9 if y % 4 else x0 + 12, y, PAL["scr_txt"])
        else:
            pts = [(3, 9), (4, 8), (5, 8), (6, 6), (7, 7), (8, 5), (9, 6), (10, 4), (11, 5), (12, 4)]
            if mode == "red":
                pts = [(x, 13 - y) for x, y in pts]
            for x, y in pts:
                _px(im, x0 + x, y, PAL["scr_grn"] if mode == "green" else PAL["scr_red"])
    _rect(im, 0, 13, 47, 13, PAL["wall3"])
    return im


def _poster():
    im = _img(TILE, TILE)
    _rect(im, 2, 1, 13, 12, PAL["paper"])
    _outline(im, 1, 0, 14, 13, PAL["gold2"])
    _rect(im, 4, 3, 11, 5, PAL["navy1"] if "navy1" in PAL else "#3b4f7a")
    _rect(im, 4, 7, 7, 10, PAL["red1"])
    _rect(im, 8, 7, 11, 10, PAL["gold1"])
    return im


def _trophy():
    im = _img(TILE, TILE)
    _rect(im, 5, 2, 10, 7, PAL["gold1"])
    _rect(im, 5, 2, 10, 2, "#f3d27a")
    _rect(im, 3, 3, 4, 5, PAL["gold2"])
    _rect(im, 11, 3, 12, 5, PAL["gold2"])
    _rect(im, 7, 8, 8, 10, PAL["gold2"])
    _rect(im, 5, 11, 10, 13, PAL["gold3"])
    _outline(im, 4, 1, 11, 14, PAL["gold3"])
    return im


def _counter():
    """Resepsiyon bankosu 32x16 (açık ahşap, ön panel)."""
    im = _img(32, 16)
    _rect(im, 1, 2, 30, 12, "#d7ac6b")
    _rect(im, 1, 2, 30, 3, "#e8c48a")
    _rect(im, 1, 8, 30, 12, "#c69a5c")
    _rect(im, 1, 12, 30, 12, PAL["desk3"])
    _outline(im, 0, 1, 31, 13)
    _rect(im, 12, 4, 19, 6, PAL["paper"])
    _px(im, 24, 5, PAL["led_g"])
    _rect(im, 1, 14, 30, 15, PAL["desk4"])
    return im


def _floor_runner():
    im = _img(TILE, TILE)
    _rect(im, 0, 0, TILE - 1, TILE - 1, PAL["tile1"])
    _rect(im, 0, 3, TILE - 1, 12, "#8d3b3b")
    _rect(im, 0, 3, TILE - 1, 3, PAL["gold2"])
    _rect(im, 0, 12, TILE - 1, 12, PAL["gold2"])
    for x in range(1, TILE, 4):
        _px(im, x, 7, "#a04545")
    return im


def build_sprites() -> dict:
    """Tüm sprite'lar: ad -> PIL.Image (RGBA, taban ölçek)."""
    S = {}
    for k in ("wood", "tile", "lab", "dark", "carpet_r", "carpet_b", "carpet_g"):
        S[f"floor_{k}"] = _floor(k)
    for k in ("wall_top", "wall_face", "wall_side", "wall_navy", "door", "window"):
        S[k] = _wall(k)
    S["desk"] = _desk()
    S["desk_big"] = _desk_big()
    S["chair"] = _chair()
    for m in ("off", "on", "chart", "train", "red", "green"):
        S[f"monitor_{m}"] = _monitor(m)
    S["server_0"], S["server_1"], S["server_2"] = _server(0), _server(1), _server(2)
    S["plant"], S["bookshelf"], S["whiteboard"], S["cabinet"] = _plant(), _bookshelf(), _whiteboard(), _cabinet()
    S["safe"], S["coins"], S["coffee"], S["radio"] = _safe(), _coins(), _coffee(), _radio()
    S["painting"], S["clock"], S["printer"], S["rug"], S["lamp"] = _painting(), _clock(), _printer(), _rug(), _lamp()
    for k in ("dot_g", "dot_r", "dot_y", "coin", "zz", "bubble"):
        S[f"icon_{k}"] = _icon(k)
    S["table_big"], S["water_cooler"], S["bench"], S["screens"] = _table_big(), _water_cooler(), _bench(), _screens()
    S["antenna_0"], S["antenna_1"], S["poster"], S["trophy"], S["counter"] = _antenna(0), _antenna(1), _poster(), _trophy(), _counter()
    S["floor_runner"] = _floor_runner()
    for pal in CHAR_PALETTES:
        leg = char_legend(pal)
        for fr, rows in CHAR_FRAMES.items():
            S[f"ch_{pal}_{fr}"] = from_ascii(rows, leg)
    return S


def pack_atlas(sprites: dict, width: int = 512) -> tuple:
    """Raf paketleme: (sheet image, frames {name: [x,y,w,h]})."""
    from PIL import Image
    items = sorted(sprites.items(), key=lambda kv: (-kv[1].height, kv[0]))
    frames, x, y, row_h = {}, 0, 0, 0
    for name, im in items:
        if x + im.width > width:
            x, y, row_h = 0, y + row_h, 0
        frames[name] = [x, y, im.width, im.height]
        x += im.width
        row_h = max(row_h, im.height)
    sheet = Image.new("RGBA", (width, y + row_h), (0, 0, 0, 0))
    for name, im in items:
        fx, fy, _, _ = frames[name]
        sheet.alpha_composite(im, (fx, fy))
    return sheet, frames


def write_atlas(folder: Path) -> dict:
    """web/sprites.png + web/atlas.json yaz (panel bunları kullanır). Döner: atlas sözlüğü."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    sprites = build_sprites()
    sheet, frames = pack_atlas(sprites)
    sheet.save(folder / "sprites.png", optimize=True)
    atlas = {"tile": TILE, "char": [CH_W, CH_H], "frames": frames,
             "font": {ch: ["".join("1" if c == "#" else "0" for c in row) for row in rows] for ch, rows in FONT.items()},
             "font_size": [FONT_W, FONT_H, FONT_ADV], "palette": PAL, "trader_pals": TRADER_PALS,
             "sheet": [sheet.width, sheet.height]}
    (folder / "atlas.json").write_text(json.dumps(atlas, ensure_ascii=False), encoding="utf-8")
    return atlas


# ---------------------------------------------------------------- tuval (Python çizim)
class Tuval:
    """Taban ölçekte RGBA tuval; blit (sprite), rect, piksel yazı; sonunda NEAREST büyütme."""

    def __init__(self, w: int, h: int, bg: str = "#0f1115", sprites: dict | None = None):
        from PIL import Image
        self.im = Image.new("RGBA", (w, h), hexrgb(bg))
        self.S = sprites if sprites is not None else build_sprites()
        self.w, self.h = w, h

    def blit(self, name: str, x: int, y: int):
        im = self.S.get(name)
        if im is None:
            return
        if x >= self.w or y >= self.h or x + im.width <= 0 or y + im.height <= 0:
            return
        self.im.alpha_composite(im, (max(0, x), max(0, y)) if (x >= 0 and y >= 0) else (0, 0),
                                (max(0, -x), max(0, -y)) if (x < 0 or y < 0) else (0, 0))

    def rect(self, x: int, y: int, w: int, h: int, color: str, outline: str | None = None):
        _rect(self.im, x, y, x + w - 1, y + h - 1, color)
        if outline:
            _outline(self.im, x, y, x + w - 1, y + h - 1, outline)

    def hline(self, x0: int, x1: int, y: int, color: str):
        _rect(self.im, x0, y, x1, y, color)

    def text(self, x: int, y: int, s: str, color: str = "#f6f3ea", shadow: str | None = None, scale: int = 1) -> int:
        """Piksel yazı (büyük harf). Döner: genişlik."""
        t = font_text(s)
        px = self.im.load()
        c = hexrgb(color)
        sh = hexrgb(shadow) if shadow else None
        cx = x
        for ch in t:
            rows = FONT.get(ch) or FONT["?"]
            for ry, row in enumerate(rows):
                for rx, bit in enumerate(row):
                    if bit != "#":
                        continue
                    for sy in range(scale):
                        for sx in range(scale):
                            X, Y = cx + rx * scale + sx, y + ry * scale + sy
                            if sh and 0 <= X + 1 < self.w and 0 <= Y + 1 < self.h:
                                px[X + 1, Y + 1] = sh
                            if 0 <= X < self.w and 0 <= Y < self.h:
                                px[X, Y] = c
            cx += FONT_ADV * scale
        return cx - x - scale

    def text_center(self, cx: int, y: int, s: str, color: str = "#f6f3ea", shadow: str | None = None, scale: int = 1):
        w = text_width(s) * scale
        self.text(cx - w // 2, y, s, color, shadow, scale)

    def label(self, x: int, y: int, s: str, fg: str = "#f6f3ea", bg: str = "#1b1a1f", pad: int = 2,
              center: bool = True) -> tuple:
        """Arka planlı etiket (isim plakası). Döner (x0, y0, w, h)."""
        w = text_width(s) + 2 * pad
        h = FONT_H + 2 * pad
        x0 = x - w // 2 if center else x
        self.rect(x0, y, w, h, bg)
        self.text(x0 + pad, y + pad, s, fg)
        return x0, y, w, h

    def png(self, scale: int = 2) -> bytes:
        import io
        from PIL import Image
        im = self.im if scale == 1 else self.im.resize((self.w * scale, self.h * scale), Image.NEAREST)
        buf = io.BytesIO()
        im.convert("RGB").save(buf, format="PNG", optimize=False)
        return buf.getvalue()

    def image(self, scale: int = 2):
        from PIL import Image
        return self.im if scale == 1 else self.im.resize((self.w * scale, self.h * scale), Image.NEAREST)


_SPRITES: dict | None = None


def sprites() -> dict:
    """Süreç içi önbellek."""
    global _SPRITES
    if _SPRITES is None:
        _SPRITES = build_sprites()
    return _SPRITES


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("web")
    a = write_atlas(out)
    print(f"atlas: {len(a['frames'])} sprite, {a['sheet']} px -> {out}")
