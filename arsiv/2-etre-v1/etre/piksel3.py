"""Piksel sanat v3: 32 px karo, 32x48 karakter; prosedürel sprite kiti (primitifler + parçalı karakter üretici).

Stil kuralları: 1 px koyu kontur, 3 ton gölge (taban / açık / koyu), sıcak iç mekân paleti, ışık sol üstten.
Her sprite burada ÜRETİLİR -> web/sprites3.png + web/atlas3.json; panel (JS) ve Telegram (Pillow) aynı atlası kullanır.
Karakterler parça parça çizilir (saç stili, ten, üst, pantolon, ayakkabı, aksesuar) ve kareler üretilir:
idle, blink, walk1, walk2, work (klavye), talk, count (para sayar), smoke (puro), wave (selam), tray (çay tepsisi), mop (paspas).
Yazı tipi: 5x7 piksel (piksel.py'den), karo ölçeğinde 2x kullanılır.
"""
from __future__ import annotations

import json
from pathlib import Path

from .piksel import FONT, FONT_ADV, FONT_H, FONT_W, font_text, text_width, hexrgb  # noqa: F401

TILE = 32
CH_W, CH_H = 32, 48
OUT = "#1b1a1f"


# ---------------------------------------------------------------- renk yardımcıları
def _c(h: str) -> tuple:
    return hexrgb(h)


def sh(h: str, f: float) -> str:
    """Tonu f ile çarp (0.8 koyu, 1.2 açık)."""
    r, g, b, _ = hexrgb(h)
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v * f))) for v in (r, g, b))


def mix(a: str, b: str, t: float) -> str:
    ra, ga, ba, _ = hexrgb(a)
    rb, gb, bb, _ = hexrgb(b)
    return "#%02x%02x%02x" % (int(ra + (rb - ra) * t), int(ga + (gb - ga) * t), int(ba + (bb - ba) * t))


# ---------------------------------------------------------------- çizim kiti
class K:
    """Küçük RGBA tuval + primitifler. Koordinatlar piksel, dahil-dahil dikdörtgenler."""

    def __init__(self, w: int, h: int):
        from PIL import Image, ImageDraw
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.w, self.h = w, h

    def r(self, x, y, w, h, c, o=None):
        if w <= 0 or h <= 0:
            return self
        self.d.rectangle((x, y, x + w - 1, y + h - 1), fill=_c(c), outline=_c(o) if o else None)
        return self

    def o(self, x, y, w, h, c=OUT):
        self.d.rectangle((x, y, x + w - 1, y + h - 1), outline=_c(c))
        return self

    def p(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.im.putpixel((x, y), _c(c))
        return self

    def l(self, x0, y0, x1, y1, c):
        self.d.line((x0, y0, x1, y1), fill=_c(c))
        return self

    def hl(self, x0, x1, y, c):
        return self.l(x0, y, x1, y, c)

    def vl(self, x, y0, y1, c):
        return self.l(x, y0, x, y1, c)

    def e(self, x, y, w, h, c, o=None):
        self.d.ellipse((x, y, x + w - 1, y + h - 1), fill=_c(c), outline=_c(o) if o else None)
        return self

    def box(self, x, y, w, h, c, light=None, dark=None, o=OUT):
        """Kontur + taban + sol/üst açık, sağ/alt koyu kenar (3 ton)."""
        self.r(x, y, w, h, c, o)
        if light:
            self.hl(x + 1, x + w - 2, y + 1, light).vl(x + 1, y + 1, y + h - 2, light)
        if dark:
            self.hl(x + 1, x + w - 2, y + h - 2, dark).vl(x + w - 2, y + 1, y + h - 2, dark)
        return self

    def blit(self, other: "K", x, y):
        self.im.alpha_composite(other.im, (x, y))
        return self

    def flip(self):
        from PIL import ImageOps
        k = K(self.w, self.h)
        k.im = ImageOps.mirror(self.im)
        k.d = __import__("PIL.ImageDraw", fromlist=["Draw"]).Draw(k.im)
        return k


# ---------------------------------------------------------------- palet
P = {
    "wood": "#d2a06a", "wood_l": "#e8bd86", "wood_d": "#b0804c", "wood_dd": "#8a6236",
    "parq": "#c8945c", "parq_l": "#e0ae72", "parq_d": "#a67848",
    "marble": "#f1ede4", "marble_l": "#faf8f2", "marble_d": "#d9d2c4", "vein": "#e3dccc",
    "lux": "#6a3346", "lux_l": "#7d4256", "lux_d": "#52283a", "gold": "#e4bd52", "gold_l": "#f6d884", "gold_d": "#a8832e",
    "carpet_r": "#b23c3c", "carpet_r_l": "#c54a4a", "carpet_r_d": "#8e2d2d",
    "carpet_b": "#3f6aa8", "carpet_b_l": "#4f7cbe", "carpet_b_d": "#2f5288",
    "carpet_g": "#4f8a55", "carpet_g_l": "#5e9c64", "carpet_g_d": "#3d6e43",
    "tile": "#e6e1d4", "tile_l": "#f3efe6", "tile_d": "#cfc8b8", "grout": "#bcb5a4",
    "lab": "#d9ebe6", "lab_l": "#eaf5f1", "lab_d": "#bcd6ce", "lab_g": "#a4bfb6",
    "dark": "#4e5a6c", "dark_l": "#5d6a7e", "dark_d": "#3f4a5a", "grid": "#687589",
    "stone": "#d6cfbf", "stone_l": "#e4ded0", "stone_d": "#bdb5a3",
    "wall": "#f0e7d4", "wall_l": "#f8f2e6", "wall_d": "#dccfb6", "wall_top": "#a98a66", "wall_top_l": "#c3a47c",
    "wall_lux": "#7d3c55", "wall_lux_l": "#92496a", "wains": "#7a4c2e", "wains_l": "#96603a",
    "wall_lab": "#e7f0f3", "wall_lab_d": "#cfdde2", "wall_dark": "#5a6679", "wall_dark_d": "#4a5567",
    "glass": "#9fd3ff", "glass_l": "#d4ecff", "glass_d": "#5f9ad0", "sky": "#7fb7e8", "sky_d": "#4b84bf", "city": "#3f4d66",
    "steel": "#8d949c", "steel_l": "#b9bec4", "steel_d": "#5f666e", "steel_dd": "#40464d",
    "black": "#23252b", "black_l": "#3a3d45",
    "screen": "#152235", "screen_l": "#1e3a5f", "scr_txt": "#8fd3ff", "scr_g": "#5ad08a", "scr_r": "#ff7b6e", "scr_y": "#f2c14e",
    "leather": "#5b2d1e", "leather_l": "#7a3e2a", "leather_d": "#3f1f14",
    "mahog": "#5a2b1a", "mahog_l": "#7a3b24", "mahog_d": "#3d1c10",
    "paper": "#f4efe2", "paper_d": "#dcd4c0", "ink": "#2b2b35",
    "plant": "#3f8f3f", "plant_l": "#5fb15a", "plant_d": "#2d6b2d", "pot": "#9a5a2a", "pot_d": "#6e3f1c",
    "money": "#5fa05a", "money_l": "#86c47f", "money_d": "#3f7a3b", "money_band": "#e8d07a",
    "red": "#b7362b", "red_d": "#8a271f", "blue": "#2f66a8", "navy": "#243b5c", "white": "#f6f3ea", "cream": "#f0e4c8",
    "tea": "#b5541e", "tea_cup": "#f3efe4", "silver": "#c8ccd2", "silver_d": "#8d939c",
    "led_g": "#5aff8a", "led_r": "#ff5a4a", "led_y": "#ffd34e", "led_off": "#2b2f36",
    "smoke": "#c9c4bb", "smoke2": "#e4e0d8",
}

SKINS = {"a": ("#f3cfae", "#d9ae8a"), "b": ("#e0b088", "#c08f67"), "c": ("#b47a52", "#8f5c3b"), "d": ("#7d5236", "#5f3d27")}
HAIRS = {"black": "#2a2326", "brown": "#5a3a22", "dark_brown": "#3f2a18", "blonde": "#e2c25a", "platinum": "#f0e2a8",
         "red": "#9a3f22", "grey": "#9a9aa0", "white": "#e8e6e0", "auburn": "#7a3c28", "chestnut": "#6b4529"}


# ---------------------------------------------------------------- zeminler ve duvarlar (32x32)
def floor(kind: str) -> K:
    k = K(TILE, TILE)
    if kind == "wood":
        k.r(0, 0, 32, 32, P["wood"])
        for i, y in enumerate((0, 8, 16, 24)):
            k.hl(0, 31, y, P["wood_d"])
            off = 10 if i % 2 else 22
            k.vl(off, y, y + 7, P["wood_d"])
            k.hl(0, 31, y + 1, P["wood_l"]) if i % 2 == 0 else k.hl(2, 20, y + 4, sh(P["wood"], 0.93))
    elif kind == "parquet":
        k.r(0, 0, 32, 32, P["parq"])
        for y in range(0, 32, 8):
            for x in range(0, 32, 8):
                if (x // 8 + y // 8) % 2:
                    k.r(x, y, 8, 8, P["parq_l"])
                    k.hl(x, x + 7, y, P["parq_d"])
                else:
                    k.vl(x, y, y + 7, P["parq_d"])
    elif kind == "marble":
        k.r(0, 0, 32, 32, P["marble"])
        k.hl(0, 31, 0, P["marble_d"]).vl(0, 0, 31, P["marble_d"])
        k.l(4, 28, 20, 6, P["vein"]).l(18, 30, 30, 14, P["vein"]).l(8, 3, 12, 9, P["marble_l"])
    elif kind == "lux":
        k.r(0, 0, 32, 32, P["lux"])
        k.hl(0, 31, 0, P["lux_l"]).vl(0, 0, 31, P["lux_l"])
        k.l(3, 27, 25, 4, sh(P["gold"], 0.45)).l(20, 29, 30, 21, sh(P["gold"], 0.35))
    elif kind.startswith("carpet_"):
        c = P[kind]
        k.r(0, 0, 32, 32, c)
        for y in range(0, 32, 2):
            for x in range(0, 32, 2):
                if (x + y) % 4 == 0:
                    k.p(x, y, P[kind + "_l"])
        k.o(0, 0, 32, 32, P[kind + "_d"])
    elif kind == "tile":
        k.r(0, 0, 32, 32, P["tile"])
        k.r(1, 1, 14, 14, P["tile_l"]).r(17, 17, 14, 14, P["tile_l"])
        k.hl(0, 31, 16, P["grout"]).vl(16, 0, 31, P["grout"]).hl(0, 31, 0, P["grout"]).vl(0, 0, 31, P["grout"])
    elif kind == "lab":
        k.r(0, 0, 32, 32, P["lab"])
        k.hl(0, 31, 0, P["lab_g"]).vl(0, 0, 31, P["lab_g"]).hl(0, 31, 16, P["lab_d"]).vl(16, 0, 31, P["lab_d"])
        k.r(2, 2, 13, 13, P["lab_l"])
    elif kind == "dark":
        k.r(0, 0, 32, 32, P["dark"])
        for v in (0, 16):
            k.hl(0, 31, v, P["grid"]).vl(v, 0, 31, P["grid"])
        k.r(2, 2, 12, 12, P["dark_l"]).r(18, 18, 12, 12, P["dark_d"])
    elif kind == "stone":
        k.r(0, 0, 32, 32, P["stone"])
        k.hl(0, 31, 0, P["stone_d"]).vl(0, 0, 31, P["stone_d"]).hl(0, 31, 16, P["stone_d"]).vl(16, 16, 31, P["stone_d"])
        k.r(2, 2, 28, 12, P["stone_l"])
    elif kind == "runner":
        k.r(0, 0, 32, 32, P["carpet_r"])
        k.hl(0, 31, 2, P["gold_d"]).hl(0, 31, 29, P["gold_d"])
        for x in range(2, 32, 6):
            k.p(x, 15, P["carpet_r_l"]).p(x + 1, 16, P["carpet_r_l"])
    else:
        k.r(0, 0, 32, 32, "#ff00ff")
    return k


def wall(kind: str) -> K:
    k = K(TILE, TILE)
    if kind == "top":
        k.r(0, 0, 32, 32, P["wall_top"]).hl(0, 31, 0, P["wall_top_l"]).hl(0, 31, 31, OUT)
        for x in range(0, 32, 8):
            k.vl(x, 8, 15, sh(P["wall_top"], 0.85)).vl(x + 4, 20, 27, sh(P["wall_top"], 0.85))
    elif kind == "face":
        k.r(0, 0, 32, 32, P["wall"]).hl(0, 31, 0, P["wall_l"]).hl(0, 31, 31, P["wall_d"]).hl(0, 31, 30, P["wall_d"])
        k.r(0, 24, 32, 6, P["wall_d"]).hl(0, 31, 24, P["wall_l"])
    elif kind == "face_lux":
        k.r(0, 0, 32, 32, P["wall_lux"]).hl(0, 31, 0, P["wall_lux_l"])
        for x in range(4, 32, 12):
            k.r(x, 4, 4, 4, P["wall_lux_l"]).p(x + 1, 5, sh(P["gold"], 0.6))
        k.r(0, 16, 32, 16, P["wains"]).hl(0, 31, 16, P["wains_l"]).hl(0, 31, 17, P["wains_l"])
        k.o(3, 20, 11, 9, P["wains_l"]).o(18, 20, 11, 9, P["wains_l"]).hl(0, 31, 31, OUT)
    elif kind == "face_lab":
        k.r(0, 0, 32, 32, P["wall_lab"]).hl(0, 31, 0, "#f2f6f8").r(0, 26, 32, 6, P["wall_lab_d"]).hl(0, 31, 31, OUT)
    elif kind == "face_dark":
        k.r(0, 0, 32, 32, P["wall_dark"]).hl(0, 31, 0, "#4a525c").r(0, 26, 32, 6, P["wall_dark_d"]).hl(0, 31, 31, OUT)
    elif kind == "side":
        k.r(0, 0, 32, 32, P["wall_top"]).vl(0, 0, 31, P["wall_top_l"]).vl(31, 0, 31, OUT)
    elif kind in ("door", "door_open", "door_lux"):
        wood = P["mahog"] if kind == "door_lux" else P["wood_d"]
        k.r(0, 0, 32, 32, P["wall"]).r(0, 24, 32, 6, P["wall_d"]).hl(0, 31, 0, P["wall_l"]).hl(0, 31, 31, OUT)
        k.box(4, 2, 24, 30, wood, sh(wood, 1.3), sh(wood, 0.7))
        if kind == "door_open":
            k.r(6, 4, 20, 27, P["dark_d"])
            k.box(2, 4, 6, 27, wood, sh(wood, 1.3), sh(wood, 0.7))
        else:
            k.o(8, 6, 16, 10, sh(wood, 0.75)).o(8, 18, 16, 10, sh(wood, 0.75))
            k.r(22, 16, 3, 2, P["gold"])
    elif kind == "door_double":
        k = K(64, 32)
        k.r(0, 0, 64, 32, P["wall_lux"]).r(0, 16, 64, 16, P["wains"]).hl(0, 63, 16, P["wains_l"]).hl(0, 63, 31, OUT)
        for x in (4, 33):
            k.box(x, 1, 27, 31, P["mahog"], P["mahog_l"], P["mahog_d"])
            k.o(x + 4, 5, 19, 10, P["mahog_d"]).o(x + 4, 18, 19, 10, P["mahog_d"])
        k.r(28, 15, 3, 3, P["gold"]).r(33, 15, 3, 3, P["gold"])
    elif kind == "window":
        k.r(0, 0, 32, 32, P["wall"]).r(0, 24, 32, 6, P["wall_d"]).hl(0, 31, 0, P["wall_l"]).hl(0, 31, 31, OUT)
        k.box(3, 2, 26, 22, P["sky"], P["glass_l"], P["sky_d"])
        k.r(4, 14, 24, 9, P["city"])
        for x in range(5, 27, 4):
            k.r(x, 10 + (x * 7) % 5, 2, 10, sh(P["city"], 0.7))
            k.p(x, 16 + (x % 3), P["scr_y"])
        k.vl(16, 3, 23, P["steel_d"]).hl(4, 27, 12, P["steel_d"])
    elif kind == "window_blind":
        k.r(0, 0, 32, 32, P["wall"]).r(0, 24, 32, 6, P["wall_d"]).hl(0, 31, 0, P["wall_l"]).hl(0, 31, 31, OUT)
        k.box(3, 2, 26, 22, P["cream"], None, sh(P["cream"], 0.8))
        for y in range(4, 23, 3):
            k.hl(4, 27, y, sh(P["cream"], 0.82))
    return k


# ---------------------------------------------------------------- mobilya
def monitor(k: K, x: int, y: int, mode: str = "on", w: int = 14, h: int = 10):
    k.box(x, y, w, h, P["black"], P["black_l"], None)
    col = {"on": P["screen_l"], "off": P["screen"], "chart": P["screen_l"], "red": "#4a1d1d", "green": "#1d4a2a", "train": P["screen_l"]}[mode]
    k.r(x + 1, y + 1, w - 2, h - 2, col)
    if mode == "on":
        k.hl(x + 2, x + w - 4, y + 2, P["scr_txt"]).hl(x + 2, x + w - 6, y + 4, P["scr_txt"]).hl(x + 2, x + w - 5, y + 6, P["scr_g"])
    elif mode == "chart":
        pts = [(x + 2, y + h - 3), (x + 4, y + h - 5), (x + 6, y + h - 4), (x + 8, y + h - 7), (x + w - 3, y + 3)]
        for a, b in zip(pts, pts[1:]):
            k.l(*a, *b, P["scr_g"])
    elif mode == "red":
        k.hl(x + 2, x + w - 4, y + 2, P["scr_r"]).hl(x + 2, x + w - 3, y + 4, P["scr_r"]).hl(x + 2, x + w - 6, y + 6, P["scr_r"])
    elif mode == "green":
        k.hl(x + 2, x + w - 4, y + 2, P["scr_g"]).hl(x + 2, x + w - 3, y + 4, P["scr_g"]).hl(x + 2, x + w - 6, y + 6, P["scr_g"])
    elif mode == "train":
        k.r(x + 2, y + h - 4, w - 4, 2, P["black_l"]).r(x + 2, y + h - 4, (w - 4) // 2, 2, P["scr_y"])
        k.hl(x + 2, x + w - 4, y + 2, P["scr_txt"])
    k.r(x + w // 2 - 1, y + h, 2, 2, P["steel_d"]).hl(x + w // 2 - 3, x + w // 2 + 2, y + h + 2, P["steel_d"])
    return k


def desk(kind: str = "pc", mode: str = "on") -> K:
    """32x32 masa (üstten/önden): çalışma yüzeyi + klavye (+ monitör arkada)."""
    k = K(TILE, TILE)
    top, top_l, top_d = (P["wood"], P["wood_l"], P["wood_d"]) if kind != "lab" else (P["lab_l"], "#eef3f5", P["lab_d"])
    k.box(1, 12, 30, 14, top, top_l, top_d)
    k.r(2, 26, 3, 5, top_d).r(27, 26, 3, 5, top_d)
    if kind in ("pc", "lab"):
        monitor(k, 9, 1, mode)
        k.box(9, 19, 14, 4, P["steel_l"], None, P["steel_d"])
        for x in range(10, 22, 2):
            k.p(x, 20, P["steel_d"])
        k.r(25, 20, 3, 3, P["steel_d"])
    elif kind == "plain":
        k.r(6, 15, 9, 6, P["paper"]).hl(7, 13, 17, P["paper_d"]).hl(7, 12, 19, P["paper_d"])
        k.r(20, 16, 6, 4, P["tea_cup"]).p(21, 17, P["tea"])
    if kind in ("pc", "lab"):
        k.r(4, 14, 4, 3, P["tea_cup"]).p(5, 15, P["tea"])          # çay bardağı
        k.r(26, 15, 1, 5, "#b7362b").r(28, 15, 1, 5, "#2f66a8")    # kalemler
    return k


def desk_exec() -> K:
    """64x32 maun yönetici masası: deri sümen, altın lamba, puro küllüğü, telefon."""
    k = K(64, 32)
    k.box(1, 8, 62, 18, P["mahog"], P["mahog_l"], P["mahog_d"])
    k.r(2, 26, 4, 5, P["mahog_d"]).r(58, 26, 4, 5, P["mahog_d"])
    k.box(14, 11, 22, 12, P["leather"], P["leather_l"], P["leather_d"])
    k.r(16, 13, 10, 7, P["paper"]).hl(17, 24, 15, P["paper_d"]).hl(17, 23, 17, P["paper_d"])
    k.r(44, 2, 2, 10, P["gold_d"]).r(40, 0, 10, 4, P["gold"]).hl(40, 49, 0, P["gold_l"]).r(42, 11, 6, 2, P["gold_d"])
    k.box(4, 13, 8, 6, P["black"], P["black_l"], None).r(5, 12, 6, 2, P["black_l"])
    k.e(52, 14, 8, 5, P["silver"], P["silver_d"]).r(54, 12, 5, 2, P["mahog_d"]).p(58, 11, P["led_r"])
    return k


def desk_reception() -> K:
    k = K(64, 32)
    k.box(0, 6, 64, 20, P["wood_d"], P["wood"], P["wood_dd"])
    k.r(0, 6, 64, 3, P["marble"]).hl(0, 63, 6, P["marble_l"])
    k.r(2, 12, 60, 10, P["wood_dd"])
    for x in range(6, 60, 12):
        k.r(x, 14, 6, 6, sh(P["gold"], 0.5))
    k.r(28, 2, 8, 4, P["paper"]).r(44, 1, 6, 5, P["plant"])
    return k


def desk_secretary() -> K:
    k = K(TILE, TILE)
    k.box(1, 12, 30, 14, P["wood_l"], "#e5bd82", P["wood"])
    k.r(2, 26, 3, 5, P["wood_d"]).r(27, 26, 3, 5, P["wood_d"])
    k.box(8, 4, 14, 9, P["steel_d"], P["steel"], P["steel_dd"])
    k.r(10, 1, 10, 4, P["paper"])
    for x in range(10, 20, 2):
        k.p(x, 10, P["silver"]).p(x + 1, 8, P["silver"])
    k.r(24, 14, 5, 4, P["red"]).p(25, 15, P["gold"])
    return k


def chair(kind: str = "office") -> K:
    k = K(TILE, TILE)
    if kind == "office":
        k.box(8, 6, 16, 10, P["black"], P["black_l"], None)
        k.box(6, 16, 20, 8, P["black"], P["black_l"], None)
        k.vl(16, 24, 28, P["steel_d"]).hl(10, 22, 29, P["steel_d"]).p(10, 30, P["steel_d"]).p(22, 30, P["steel_d"])
    elif kind == "leather":
        k.box(6, 3, 20, 13, P["leather"], P["leather_l"], P["leather_d"])
        k.o(9, 6, 14, 7, P["leather_d"]).p(12, 9, P["gold_d"]).p(19, 9, P["gold_d"])
        k.box(4, 16, 24, 9, P["leather"], P["leather_l"], P["leather_d"])
        k.r(4, 25, 4, 5, P["mahog_d"]).r(24, 25, 4, 5, P["mahog_d"])
    elif kind == "stool":
        k.box(9, 14, 14, 6, P["wood_d"], P["wood"], P["wood_dd"]).vl(12, 20, 29, P["steel_d"]).vl(19, 20, 29, P["steel_d"])
    return k


def sofa() -> K:
    k = K(64, 32)
    k.box(2, 6, 60, 22, P["leather"], P["leather_l"], P["leather_d"])
    k.box(6, 12, 24, 10, sh(P["leather"], 1.15), None, P["leather_d"]).box(34, 12, 24, 10, sh(P["leather"], 1.15), None, P["leather_d"])
    k.r(2, 10, 6, 14, P["leather_l"]).r(56, 10, 6, 14, P["leather_l"])
    for x in (12, 22, 40, 50):
        k.p(x, 16, P["gold_d"])
    return k


def coffee_table() -> K:
    k = K(TILE, TILE)
    k.box(3, 10, 26, 10, "#3a2a24", "#5a4038", "#241a16")
    k.r(5, 11, 22, 7, "#2a2c38").hl(6, 26, 12, "#4a4e60")
    k.r(10, 13, 6, 3, P["gold"]).r(19, 12, 4, 4, P["red"])
    k.r(4, 20, 3, 6, "#241a16").r(25, 20, 3, 6, "#241a16")
    return k


def bar_cart() -> K:
    k = K(TILE, 48)
    k.box(4, 10, 24, 4, P["gold_d"], P["gold"], None).box(4, 30, 24, 4, P["gold_d"], P["gold"], None)
    k.vl(5, 14, 42, P["gold_d"]).vl(26, 14, 42, P["gold_d"])
    k.e(4, 41, 6, 6, P["black"], P["black_l"]).e(22, 41, 6, 6, P["black"], P["black_l"])
    for x, c in ((7, "#c99a3a"), (12, "#8a2a22"), (17, "#3b6ea8")):
        k.r(x, 2, 4, 9, c).r(x + 1, 0, 2, 3, sh(c, 0.7))
    k.r(22, 5, 5, 6, P["glass"]).r(22, 4, 5, 1, P["glass_l"])
    k.r(8, 24, 6, 6, P["glass"]).r(16, 23, 8, 7, "#7a1f3a")
    return k


def chandelier() -> K:
    k = K(TILE, TILE)
    k.vl(16, 0, 6, P["gold_d"])
    k.hl(4, 28, 8, P["gold"]).hl(8, 24, 14, P["gold"])
    for x in (4, 10, 16, 22, 28):
        k.r(x - 1, 9, 3, 4, P["gold_l"]).p(x, 13, P["scr_y"])
    for x in (8, 16, 24):
        k.r(x - 1, 15, 3, 4, P["gold_l"]).p(x, 19, P["scr_y"])
    k.e(12, 2, 9, 6, P["gold"], P["gold_d"])
    return k


def painting(kind: str = "gold") -> K:
    k = K(TILE, TILE)
    if kind == "gold":
        k.box(2, 2, 28, 22, P["gold_d"], P["gold_l"], None)
        k.r(5, 5, 22, 16, "#1e2a3a").e(9, 8, 10, 10, "#c9a24a").r(5, 16, 22, 5, "#2b4a2a").r(18, 7, 6, 4, "#f2e6c8")
    elif kind == "portrait":
        k.box(2, 1, 28, 26, P["gold_d"], P["gold_l"], None)
        k.r(5, 4, 22, 20, "#2a2e3c").e(11, 7, 10, 10, SKINS["a"][0]).r(10, 5, 12, 4, HAIRS["black"]).r(8, 17, 16, 7, P["black"]).r(15, 17, 2, 7, P["red"])
    elif kind == "abstract":
        k.box(2, 2, 28, 22, P["black"], P["black_l"], None)
        k.r(5, 5, 22, 16, P["cream"]).r(8, 8, 8, 10, P["red"]).r(14, 12, 10, 6, P["blue"]).r(20, 7, 4, 4, P["gold"])
    return k


def plant(big: bool = True) -> K:
    k = K(TILE, 48 if big else TILE)
    if big:
        k.box(10, 36, 12, 11, P["pot"], sh(P["pot"], 1.2), P["pot_d"])
        for cx, cy, r in ((16, 20, 9), (9, 26, 7), (23, 25, 7), (16, 10, 7), (10, 14, 5), (22, 14, 5)):
            k.e(cx - r, cy - r, 2 * r, 2 * r, P["plant"], P["plant_d"])
        for cx, cy in ((14, 16), (8, 24), (20, 22), (15, 8)):
            k.p(cx, cy, P["plant_l"]).p(cx + 1, cy, P["plant_l"])
    else:
        k.box(11, 22, 10, 9, P["pot"], sh(P["pot"], 1.2), P["pot_d"])
        for cx, cy, r in ((16, 14, 7), (11, 18, 4), (21, 18, 4)):
            k.e(cx - r, cy - r, 2 * r, 2 * r, P["plant"], P["plant_d"])
        k.p(14, 11, P["plant_l"]).p(19, 15, P["plant_l"])
    return k


def bookshelf() -> K:
    k = K(TILE, 64)
    k.box(1, 0, 30, 64, P["wood_d"], P["wood"], P["wood_dd"])
    cols = ("#8a2a22", "#2e3a55", "#3f7a4f", "#c99a3a", "#6b4a8a", "#2f5a8a", "#a04f2a", "#dcd4c0")
    for row in range(4):
        y = 3 + row * 15
        k.r(3, y + 12, 26, 2, P["wood_dd"])
        x = 4
        i = row * 3
        while x < 27:
            w = 3 + (i * 7) % 3
            h = 9 + (i * 5) % 3
            k.r(x, y + 12 - h, w, h, cols[i % len(cols)]).hl(x, x + w - 1, y + 12 - h, sh(cols[i % len(cols)], 1.3))
            x += w + 1
            i += 1
    return k


def filing(tall: bool = True) -> K:
    k = K(TILE, 64 if tall else 32)
    h = 64 if tall else 32
    k.box(4, 2, 24, h - 4, P["steel"], P["steel_l"], P["steel_d"])
    n = 4 if tall else 2
    for i in range(n):
        y = 5 + i * ((h - 8) // n)
        k.box(6, y, 20, (h - 8) // n - 2, P["steel"], P["steel_l"], P["steel_d"]).r(13, y + 4, 6, 2, P["steel_dd"]).r(8, y + 2, 5, 3, P["paper"])
    return k


def archive_boxes() -> K:
    k = K(TILE, TILE)
    for x, y, c in ((2, 16, "#c9a56a"), (16, 16, "#b8935a"), (9, 4, "#d3b47a")):
        k.box(x, y, 14, 12, c, sh(c, 1.15), sh(c, 0.75)).r(x + 3, y + 3, 8, 3, P["paper"]).hl(x + 4, x + 9, y + 4, P["ink"])
    return k


def papers(level: int) -> K:
    """Dağınık evrak yığını 0-3 (zemine)."""
    k = K(TILE, TILE)
    if level <= 0:
        return k
    import random
    rnd = random.Random(level * 7)
    for i in range(level * 4):
        x, y = rnd.randint(0, 22), rnd.randint(2, 24)
        k.r(x, y, 8 + rnd.randint(0, 3), 5 + rnd.randint(0, 3), P["paper"] if i % 3 else P["paper_d"])
        k.hl(x + 1, x + 5, y + 2, P["ink"])
    return k


def server(frame: int) -> K:
    k = K(TILE, 64)
    k.box(4, 1, 24, 62, P["steel_dd"], P["steel_d"], P["black"])
    for i in range(6):
        y = 4 + i * 10
        k.r(6, y, 20, 8, P["black"]).hl(7, 24, y + 1, P["black_l"])
        on = (i + frame) % 3
        k.p(8, y + 3, P["led_g"] if on != 2 else P["led_off"]).p(10, y + 3, P["led_y"] if on == 1 else P["led_off"]).p(12, y + 3, P["led_r"] if on == 2 else P["led_off"])
        for x in range(16, 25, 2):
            k.p(x, y + 5, P["steel_d"])
    return k


def safe_big() -> K:
    k = K(TILE, 48)
    k.box(2, 4, 28, 42, "#3e4857", "#55617a", "#2a313c")
    k.o(6, 8, 20, 34, "#55617a")
    k.e(11, 18, 10, 10, P["steel"], P["steel_d"]).e(14, 21, 4, 4, P["steel_dd"])
    k.r(24, 20, 2, 8, P["gold"]).r(8, 10, 16, 3, P["gold_d"]).hl(9, 22, 10, P["gold"])
    return k


def cash(level: int) -> K:
    """Masadaki nakit yığını 0-6 (deste adedi artar)."""
    k = K(TILE, TILE)
    if level <= 0:
        return k
    spots = [(2, 22), (12, 22), (22, 22), (7, 14), (17, 14), (12, 6), (3, 6)]
    for i in range(min(level, len(spots))):
        x, y = spots[i]
        k.box(x, y, 9, 6, P["money"], P["money_l"], P["money_d"]).r(x + 3, y + 1, 3, 4, P["money_band"])
        if i >= 3:
            k.hl(x + 1, x + 7, y + 3, P["money_d"])
    return k


def banknotes() -> K:
    """Finans masasında banknot desteleri."""
    k = K(TILE, TILE)
    for x, y in ((1, 18), (11, 18), (21, 18), (6, 10), (16, 10)):
        k.box(x, y, 10, 7, P["money"], P["money_l"], P["money_d"]).r(x + 4, y + 1, 2, 5, P["money_band"]).p(x + 2, y + 3, P["money_l"])
    return k


def coin_tray() -> K:
    k = K(TILE, TILE)
    k.box(6, 16, 20, 10, P["steel_d"], P["steel"], P["steel_dd"])
    for x, y in ((9, 18), (14, 19), (19, 18), (12, 22), (17, 22)):
        k.e(x, y, 5, 3, P["gold"], P["gold_d"])
    return k


def samovar() -> K:
    """Çay ocağı 32x48: semaver + bardaklar."""
    k = K(TILE, 48)
    k.box(2, 30, 28, 16, P["wood_d"], P["wood"], P["wood_dd"])
    k.box(10, 10, 12, 20, P["silver"], "#e8ecf0", P["silver_d"]).e(9, 6, 14, 8, P["silver"], P["silver_d"]).r(14, 2, 4, 5, P["silver_d"])
    k.r(13, 16, 6, 4, P["black"]).p(20, 22, P["gold"]).r(21, 20, 3, 2, P["gold_d"])
    for x in (3, 8, 24):
        k.r(x, 24, 4, 5, P["tea_cup"]).r(x + 1, 26, 2, 2, P["tea"])
    k.r(12, 32, 8, 5, "#c9663a").r(13, 33, 6, 1, "#e8a06a")
    return k


def tea_tray() -> K:
    k = K(16, 10)
    k.box(0, 5, 16, 5, P["silver_d"], P["silver"], None)
    for x in (2, 7, 12):
        k.r(x, 1, 3, 5, P["tea_cup"]).p(x + 1, 2, P["tea"])
    return k


def mop_bucket() -> K:
    k = K(TILE, TILE)
    k.box(14, 16, 14, 12, "#3b5a8a", "#5a7fb5", "#2b3f66").r(16, 18, 10, 2, P["glass"])
    k.vl(6, 2, 24, P["wood_d"]).r(2, 22, 9, 4, P["cream"]).r(1, 26, 11, 3, sh(P["cream"], 0.8))
    return k


def whiteboard() -> K:
    k = K(64, 32)
    k.box(2, 2, 60, 26, P["white"], None, P["steel_d"])
    k.hl(6, 30, 8, P["blue"]).hl(6, 40, 12, P["blue"]).hl(6, 24, 16, P["red"])
    pts = [(36, 22), (42, 16), (48, 19), (54, 9)]
    for a, b in zip(pts, pts[1:]):
        k.l(*a, *b, P["money_d"])
    k.r(2, 28, 60, 3, P["steel"])
    return k


def ticker() -> K:
    k = K(64, 32)
    k.box(0, 6, 64, 18, P["black"], P["black_l"], None).r(2, 8, 60, 14, P["screen"])
    for i, x in enumerate(range(4, 60, 11)):
        c = P["scr_g"] if i % 3 else P["scr_r"]
        k.hl(x, x + 7, 12, P["scr_txt"]).hl(x, x + 5, 16, c)
    return k


def tv_wall() -> K:
    k = K(64, 32)
    for x in (1, 33):
        k.box(x, 2, 30, 22, P["black"], P["black_l"], None).r(x + 2, 4, 26, 18, P["screen_l"])
        k.r(x + 4, 6, 10, 6, "#2f5a8a").hl(x + 16, x + 26, 8, P["scr_txt"]).hl(x + 16, x + 24, 11, P["scr_txt"]).hl(x + 4, x + 26, 18, P["scr_y"])
    return k


def world_map() -> K:
    k = K(64, 32)
    k.box(2, 2, 60, 26, "#cfe3f2", None, P["wood_d"])
    for x, y, w, h in ((8, 7, 14, 10), (24, 5, 18, 8), (44, 9, 12, 12), (14, 18, 8, 6), (30, 16, 10, 8)):
        k.e(x, y, w, h, "#8fb98a", "#5f8a5c")
    k.p(32, 9, P["red"]).p(50, 13, P["red"]).p(12, 10, P["red"])
    return k


def printer() -> K:
    k = K(TILE, TILE)
    k.box(4, 12, 24, 14, P["steel_l"], "#e2e5e8", P["steel_d"]).r(8, 8, 16, 5, P["paper"]).r(10, 20, 12, 2, P["black"]).p(24, 16, P["led_g"])
    return k


def copier() -> K:
    k = K(TILE, 48)
    k.box(3, 10, 26, 36, P["steel_l"], "#e2e5e8", P["steel_d"]).r(5, 12, 22, 6, P["steel"]).r(8, 6, 16, 5, P["paper"])
    k.r(6, 22, 20, 8, P["steel"]).r(6, 34, 20, 8, P["steel"]).p(24, 14, P["led_g"])
    return k


def water_cooler() -> K:
    k = K(TILE, 48)
    k.box(10, 20, 12, 26, P["steel_l"], "#e2e5e8", P["steel_d"]).box(9, 4, 14, 16, P["glass"], P["glass_l"], P["glass_d"])
    k.r(11, 8, 10, 10, P["glass_d"]).p(12, 9, P["glass_l"]).r(12, 26, 3, 3, P["blue"]).r(17, 26, 3, 3, P["red"])
    return k


def clock() -> K:
    k = K(16, 16)
    k.e(1, 1, 14, 14, P["white"], OUT).vl(8, 4, 8, OUT).hl(8, 11, 8, OUT)
    return k


def lamp_floor() -> K:
    k = K(TILE, 48)
    k.r(8, 2, 16, 10, P["cream"]).hl(8, 23, 2, sh(P["cream"], 1.05)).hl(8, 23, 11, sh(P["cream"], 0.8))
    k.vl(16, 12, 42, P["gold_d"]).e(10, 42, 12, 5, P["gold_d"], P["gold_d"])
    k.r(10, 4, 12, 7, sh(P["cream"], 1.1))
    return k


def rug_lux() -> K:
    k = K(96, 64)
    k.r(0, 0, 96, 64, "#6e1f2a").o(0, 0, 96, 64, P["gold_d"]).o(3, 3, 90, 58, P["gold"]).o(8, 8, 80, 48, P["gold_d"])
    k.e(30, 16, 36, 32, "#8a2a38", P["gold_d"]).e(40, 24, 16, 16, P["gold_d"], P["gold"])
    for x in range(12, 84, 12):
        k.p(x, 12, P["gold"]).p(x, 51, P["gold"])
    return k


def trophy_case() -> K:
    k = K(TILE, 48)
    k.box(2, 2, 28, 44, P["mahog"], P["mahog_l"], P["mahog_d"]).r(5, 5, 22, 38, P["glass"])
    for x, y in ((8, 10), (18, 10), (13, 26)):
        k.r(x + 1, y, 4, 6, P["gold"]).r(x, y + 6, 6, 2, P["gold_d"]).hl(x, x + 5, y - 1, P["gold_l"])
    k.hl(5, 26, 22, P["mahog_d"])
    return k


def meeting_table() -> K:
    """96x64 toplantı masası (maun, deri sümenler, sürahi)."""
    k = K(96, 64)
    k.box(6, 14, 84, 36, P["mahog"], P["mahog_l"], P["mahog_d"])
    k.r(8, 50, 6, 8, P["mahog_d"]).r(82, 50, 6, 8, P["mahog_d"])
    for x in (14, 40, 66):
        k.r(x, 20, 16, 9, P["leather"]).r(x + 2, 22, 12, 5, P["paper"])
        k.r(x, 36, 16, 9, P["leather"]).r(x + 2, 38, 12, 5, P["paper"])
    k.r(44, 30, 8, 6, P["glass"]).r(45, 28, 6, 2, P["glass_l"]).r(55, 31, 4, 5, P["glass"]).r(37, 31, 4, 5, P["glass"])
    return k


def bench() -> K:
    k = K(64, 32)
    k.box(2, 10, 60, 10, P["wood"], P["wood_l"], P["wood_d"]).box(2, 4, 60, 6, P["wood_d"], P["wood"], P["wood_dd"])
    k.r(4, 20, 3, 8, P["steel_d"]).r(57, 20, 3, 8, P["steel_d"])
    return k


def typewriter() -> K:
    k = K(16, 12)
    k.box(0, 4, 16, 8, P["steel_d"], P["steel"], P["steel_dd"]).r(3, 0, 10, 5, P["paper"])
    for x in range(2, 14, 2):
        k.p(x, 9, P["silver"])
    return k


def coffee_machine() -> K:
    k = K(TILE, TILE)
    k.box(6, 6, 20, 22, P["black"], P["black_l"], None).r(10, 20, 6, 4, P["tea_cup"]).p(12, 21, P["tea"]).r(18, 10, 6, 4, P["screen_l"]).p(20, 11, P["scr_g"])
    return k


def fridge() -> K:
    k = K(TILE, 48)
    k.box(4, 2, 24, 44, P["steel_l"], "#e8ebee", P["steel_d"]).hl(5, 26, 20, P["steel_d"]).r(22, 8, 2, 8, P["steel_d"]).r(22, 26, 2, 12, P["steel_d"])
    return k


def cigar_ash() -> K:
    k = K(12, 8)
    k.e(0, 3, 12, 5, P["glass"], P["glass_d"]).r(5, 2, 6, 2, "#6b3a22").p(11, 2, P["led_r"])
    return k


def icon(kind: str) -> K:
    k = K(8, 8)
    if kind.startswith("dot_"):
        c = {"g": P["led_g"], "r": P["led_r"], "y": P["led_y"]}[kind[-1]]
        k.e(1, 1, 6, 6, c, OUT)
    elif kind == "coin":
        k.e(1, 1, 6, 6, P["gold"], P["gold_d"]).p(4, 3, P["gold_l"])
    elif kind == "zz":
        k.hl(1, 5, 1, P["white"]).p(4, 2, P["white"]).p(3, 3, P["white"]).p(2, 4, P["white"]).hl(1, 5, 5, P["white"])
    elif kind == "tea":
        k.r(1, 2, 5, 5, P["tea_cup"]).p(2, 3, P["tea"]).p(6, 3, P["tea_cup"]).p(2, 0, P["smoke"]).p(4, 1, P["smoke"])
    elif kind == "heart":
        k.p(2, 1, P["red"]).p(5, 1, P["red"]).hl(1, 6, 2, P["red"]).hl(1, 6, 3, P["red"]).hl(2, 5, 4, P["red"]).hl(3, 4, 5, P["red"]).p(3, 6, P["red"])
    elif kind == "money":
        k.r(0, 2, 8, 5, P["money"]).o(0, 2, 8, 5, P["money_d"]).p(3, 4, P["money_l"]).p(4, 4, P["money_l"])
    elif kind == "alert":
        k.r(3, 0, 2, 5, P["led_r"]).r(3, 6, 2, 2, P["led_r"])
    return k


def smoke(frame: int) -> K:
    k = K(12, 14)
    pts = [(2, 12), (3, 9), (5, 6), (4, 3), (6, 0)] if frame == 0 else [(3, 12), (2, 9), (4, 6), (6, 3), (5, 0)]
    for i, (x, y) in enumerate(pts):
        k.r(x, y, 2 + (i % 2), 2, P["smoke"] if i % 2 else P["smoke2"])
    return k


# ---------------------------------------------------------------- karakter üretici (32x48)
HAIR_STYLES = ("short", "slick", "long", "bun", "curly", "bald", "cap", "scarf", "ponytail", "buzz", "side")
TOPS = ("suit", "shirt", "coat", "vest", "sweater", "apron", "uniform", "dress", "tshirt", "hoodie", "cardigan", "blazer")


def karakter(spec: dict, frame: str = "idle") -> K:
    """spec: skin a-d, hair (renk adı/hex), hair_style, top, top_c, pants_c, shoes_c, tie_c, glasses, acc (cigar|headset|
    clipboard|tray|mop|watch|cane|badge), mustache, lipstick, body (slim|round). Kareler: bkz. modül açıklaması.
    sit / sit_work: masada oturur (figür 6 px aşağı, bacaklar kısa) - idle / work karesinden türetilir."""
    if frame in ("sit", "sit_work"):
        base = karakter(spec, "work" if frame == "sit_work" else "idle")
        k = K(CH_W, CH_H)
        k.im.alpha_composite(base.im.crop((0, 0, CH_W, 40)), (0, 6))
        pc = spec.get("pants_c", "#2e3a55")
        sc = spec.get("shoes_c", "#241a16")
        k.r(9, 44, 6, 2, sh(pc, 0.85)).r(17, 44, 6, 2, sh(pc, 0.85))
        k.r(8, 46, 7, 2, sc).r(17, 46, 7, 2, sc)
        return k
    k = K(CH_W, CH_H)
    skin, skin_d = SKINS[spec.get("skin", "a")]
    hair = HAIRS.get(spec.get("hair", "brown"), spec.get("hair", "#5a3a22"))
    hair_d = sh(hair, 0.75)
    top = spec.get("top", "shirt")
    tc = spec.get("top_c", "#3b6ea8")
    tc_l, tc_d = sh(tc, 1.2), sh(tc, 0.72)
    pc = spec.get("pants_c", "#2e3a55")
    sc = spec.get("shoes_c", "#241a16")
    rnd = spec.get("body", "slim") == "round"
    walk = frame in ("walk1", "walk2")
    w2 = frame == "walk2"
    cx = 16
    # ayaklar / bacaklar
    ly = 38
    if walk:
        k.r(9, ly, 6, 8 if not w2 else 6, pc).r(17, ly, 6, 6 if not w2 else 8, pc)
        k.r(9, ly + (8 if not w2 else 6), 6, 2, sc).r(17, ly + (6 if not w2 else 8), 6, 2, sc)
    else:
        k.r(9, ly, 6, 8, pc).r(17, ly, 6, 8, pc)
        k.r(8, 46, 7, 2, sc).r(17, 46, 7, 2, sc)
    k.vl(15, ly, 45, sh(pc, 0.7)).vl(16, ly, 45, sh(pc, 0.85))
    # gövde
    bw = 18 if rnd else 16
    bx = cx - bw // 2
    k.box(bx, 20, bw, 19, tc, tc_l, tc_d)
    if top == "suit" or top == "blazer":
        k.r(cx - 3, 20, 6, 12, P["white"] if top == "suit" else sh(tc, 1.4))
        k.l(bx + 1, 21, cx - 3, 27, tc_d).l(bx + bw - 2, 21, cx + 2, 27, tc_d)
        tie = spec.get("tie_c")
        if tie:
            k.r(cx - 1, 21, 2, 9, tie).p(cx, 30, sh(tie, 0.7))
        k.p(bx + 2, 30, sh(tc, 0.6)).p(bx + bw - 3, 30, sh(tc, 0.6))
    elif top == "vest":
        k.r(cx - 4, 20, 8, 12, P["white"]).r(bx + 1, 20, 3, 18, tc_d).r(bx + bw - 4, 20, 3, 18, tc_d)
        tie = spec.get("tie_c")
        if tie:
            k.r(cx - 1, 21, 2, 8, tie)
    elif top == "coat":
        k.r(bx + 1, 20, bw - 2, 18, P["white"]).hl(bx + 1, bx + bw - 2, 20, "#ffffff")
        k.r(cx - 1, 22, 2, 15, "#d9d4c8").r(cx - 5, 20, 3, 5, tc).r(cx + 2, 20, 3, 5, tc)
        k.r(bx + 2, 28, 4, 1, "#d9d4c8").r(bx + bw - 6, 28, 4, 1, "#d9d4c8")
    elif top == "apron":
        k.r(cx - 5, 24, 10, 14, P["cream"]).hl(cx - 5, cx + 4, 24, sh(P["cream"], 0.85)).r(cx - 3, 30, 6, 4, sh(P["cream"], 0.9))
    elif top == "uniform":
        k.r(bx + 2, 22, bw - 4, 2, tc_l).r(cx - 5, 28, 10, 4, tc_d).p(bx + 2, 22, P["white"])
    elif top == "dress":
        k.r(bx - 1, 30, bw + 2, 9, tc).hl(bx - 1, bx + bw, 30, tc_l).r(cx - 1, 20, 2, 5, skin)
        k.r(bx + 2, 20, bw - 4, 2, tc_d)
    elif top == "hoodie":
        k.r(bx + 2, 20, bw - 4, 3, tc_d).r(cx - 4, 30, 8, 5, tc_d).vl(cx - 1, 24, 30, tc_l).vl(cx + 1, 24, 30, tc_l)
    elif top == "tshirt":
        k.r(cx - 3, 24, 6, 3, sh(tc, 1.5))
    elif top == "cardigan":
        k.r(cx - 2, 20, 4, 18, sh(tc, 1.35)).p(cx, 24, tc_d).p(cx, 28, tc_d).p(cx, 32, tc_d)
    elif top == "sweater":
        k.hl(bx + 1, bx + bw - 2, 22, tc_d).hl(bx + 1, bx + bw - 2, 26, tc_d).hl(bx + 1, bx + bw - 2, 30, tc_d)
    # kollar
    arm_c = tc if top not in ("tshirt", "dress", "apron") else (skin if top == "tshirt" else tc)
    if top == "apron":
        arm_c = spec.get("sleeve_c", "#5a6b7a")
    if top == "coat":
        arm_c = P["white"]
    if frame == "work":
        k.r(bx - 3, 24, 4, 6, arm_c).r(bx + bw - 1, 24, 4, 6, arm_c)
        k.r(bx - 3, 30, 4, 3, skin).r(bx + bw - 1, 30, 4, 3, skin)
    elif frame == "wave":
        k.r(bx - 3, 22, 4, 10, arm_c).r(bx - 3, 32, 4, 3, skin)
        k.r(bx + bw - 1, 12, 4, 10, arm_c).r(bx + bw - 1, 8, 4, 4, skin)
    elif frame == "count":
        k.r(bx - 3, 24, 4, 7, arm_c).r(bx + bw - 1, 24, 4, 7, arm_c)
        k.r(bx - 2, 31, 3, 3, skin).r(bx + bw - 1, 31, 3, 3, skin)
        k.box(cx - 6, 29, 12, 6, P["money"], P["money_l"], P["money_d"]).r(cx - 1, 30, 2, 4, P["money_band"])
    elif frame == "smoke":
        k.r(bx - 3, 22, 4, 10, arm_c).r(bx - 3, 32, 4, 3, skin)
        k.r(bx + bw - 1, 16, 4, 8, arm_c).r(bx + bw - 1, 13, 4, 4, skin)
    elif frame == "tray":
        k.r(bx - 3, 24, 4, 5, arm_c).r(bx + bw - 1, 24, 4, 5, arm_c)
        k.r(bx - 3, 29, 4, 3, skin).r(bx + bw - 1, 29, 4, 3, skin)
        k.blit(tea_tray(), cx - 8, 22)
    elif frame == "mop":
        k.r(bx - 3, 22, 4, 9, arm_c).r(bx - 3, 31, 4, 3, skin)
        k.r(bx + bw - 1, 22, 4, 9, arm_c).r(bx + bw - 1, 31, 4, 3, skin)
        k.vl(bx + bw + 3, 14, 44, P["wood_d"]).r(bx + bw, 44, 9, 3, P["cream"])
    else:
        sw = 2 if (walk and w2) else (-2 if walk else 0)
        k.r(bx - 3, 22 + sw, 4, 11, arm_c).r(bx + bw - 1, 22 - sw, 4, 11, arm_c)
        k.r(bx - 3, 33 + sw, 4, 3, skin).r(bx + bw - 1, 33 - sw, 4, 3, skin)
    # boyun + kafa
    k.r(cx - 2, 18, 4, 3, skin_d)
    hw, hh = (16 if rnd else 14), 14
    hx, hy = cx - hw // 2, 5
    k.r(hx, hy, hw, hh, skin, OUT)
    k.vl(hx + hw - 2, hy + 2, hy + hh - 3, skin_d).hl(hx + 2, hx + hw - 3, hy + hh - 2, skin_d)
    # gözler / ağız
    ey = hy + 7
    if frame == "blink":
        k.hl(hx + 3, hx + 4, ey, OUT).hl(hx + hw - 5, hx + hw - 4, ey, OUT)
    else:
        k.r(hx + 3, ey - 1, 2, 2, P["white"]).r(hx + hw - 5, ey - 1, 2, 2, P["white"])
        k.p(hx + 4, ey, OUT).p(hx + hw - 4, ey, OUT)
    if spec.get("glasses"):
        gc = spec.get("glasses_c", "#2a2a2a")
        k.o(hx + 2, ey - 2, 4, 4, gc).o(hx + hw - 6, ey - 2, 4, 4, gc).hl(hx + 6, hx + hw - 7, ey - 1, gc)
    if frame in ("talk",):
        k.r(cx - 2, hy + 11, 4, 2, sh(skin_d, 0.6))
    elif spec.get("lipstick"):
        k.hl(cx - 2, cx + 1, hy + 11, P["red"])
    else:
        k.hl(cx - 1, cx + 1, hy + 11, skin_d)
    if spec.get("mustache"):
        k.r(cx - 3, hy + 9, 6, 2, hair_d)
    if spec.get("beard"):
        k.r(hx + 2, hy + 11, hw - 4, 3, hair_d).r(cx - 1, hy + 11, 2, 1, skin)
    if spec.get("blush"):
        k.p(hx + 2, ey + 2, "#e9a3a3").p(hx + hw - 3, ey + 2, "#e9a3a3")
    # saç
    hs = spec.get("hair_style", "short")
    if hs == "bald":
        k.hl(hx + 2, hx + hw - 3, hy, sh(skin, 1.08))
        k.r(hx, hy + 2, 2, 5, hair).r(hx + hw - 2, hy + 2, 2, 5, hair)
    elif hs == "short":
        k.r(hx - 1, hy - 2, hw + 2, 5, hair).r(hx - 1, hy + 3, 2, 3, hair).r(hx + hw - 1, hy + 3, 2, 3, hair)
        k.hl(hx, hx + hw - 1, hy - 2, sh(hair, 1.25))
    elif hs == "buzz":
        k.r(hx, hy - 1, hw, 3, hair)
    elif hs == "slick":
        k.r(hx - 1, hy - 2, hw + 2, 4, hair).r(hx + hw - 2, hy + 2, 3, 4, hair)
        k.hl(hx + 2, hx + hw - 2, hy - 1, sh(hair, 1.5)).hl(hx + 1, hx + hw - 1, hy - 2, sh(hair, 1.3))
    elif hs == "side":
        k.r(hx - 1, hy - 2, hw + 2, 4, hair).r(hx - 1, hy + 2, 5, 3, hair).hl(hx, hx + hw - 1, hy - 2, sh(hair, 1.25))
    elif hs == "long":
        k.r(hx - 2, hy - 2, hw + 4, 5, hair).r(hx - 2, hy + 3, 3, 14, hair).r(hx + hw - 1, hy + 3, 3, 14, hair)
        k.hl(hx - 1, hx + hw, hy - 2, sh(hair, 1.25)).vl(hx - 1, hy + 4, hy + 14, sh(hair, 1.15))
    elif hs == "ponytail":
        k.r(hx - 1, hy - 2, hw + 2, 5, hair).r(hx + hw - 1, hy + 2, 3, 12, hair).hl(hx, hx + hw - 1, hy - 2, sh(hair, 1.25))
    elif hs == "bun":
        k.r(hx - 1, hy - 1, hw + 2, 4, hair).e(cx - 4, hy - 6, 8, 6, hair, hair_d).hl(hx, hx + hw - 1, hy - 1, sh(hair, 1.2))
    elif hs == "curly":
        k.r(hx - 2, hy - 3, hw + 4, 6, hair).r(hx - 2, hy + 3, 3, 5, hair).r(hx + hw - 1, hy + 3, 3, 5, hair)
        for x in range(hx - 1, hx + hw + 1, 3):
            k.p(x, hy - 3, hair_d).p(x + 1, hy - 4, hair)
    elif hs == "cap":
        cc = spec.get("cap_c", "#2f66a8")
        k.r(hx - 1, hy - 3, hw + 2, 5, cc).hl(hx - 1, hx + hw, hy - 3, sh(cc, 1.25)).r(hx + hw - 2, hy + 1, 6, 2, sh(cc, 0.8))
        k.r(hx, hy + 2, 1, 3, hair).r(hx + hw - 1, hy + 2, 1, 3, hair)
    elif hs == "scarf":
        cc = spec.get("scarf_c", "#8a6aa8")
        k.r(hx - 2, hy - 3, hw + 4, 6, cc).r(hx - 2, hy + 3, 3, 12, cc).r(hx + hw - 1, hy + 3, 3, 12, cc)
        k.hl(hx - 1, hx + hw, hy - 3, sh(cc, 1.3)).r(cx - 5, hy + 15, 10, 4, cc)
    # aksesuar
    acc = spec.get("acc")
    if acc == "cigar" or frame == "smoke":
        k.r(cx + 3, hy + 11, 6, 2, "#6b3a22").p(cx + 9, hy + 11, P["led_r"])
        if frame == "smoke":
            k.blit(smoke(0), cx + 8, hy - 8)
    if acc == "headset":
        k.hl(hx - 1, hx + hw, hy + 1, P["black"]).r(hx - 2, hy + 5, 2, 4, P["black"]).r(hx - 3, hy + 9, 4, 2, P["black"])
    if acc == "clipboard" and frame in ("idle", "blink", "talk"):
        k.box(bx + bw - 1, 26, 7, 10, "#8a5a2a", "#a87a44", "#5a3a1a").r(bx + bw, 28, 5, 6, P["paper"])
    if acc == "watch":
        k.r(bx - 3, 32, 4, 1, P["gold"])
    if acc == "badge":
        k.r(bx + 2, 23, 3, 3, P["gold"]).p(bx + 3, 24, P["gold_l"])
    if acc == "bowtie":
        k.r(cx - 3, 20, 2, 2, P["red"]).r(cx + 1, 20, 2, 2, P["red"]).p(cx, 21, P["red_d"])
    if acc == "pearls":
        for x in range(cx - 4, cx + 5, 2):
            k.p(x, 20, P["white"])
    return k


# ---------------------------------------------------------------- karakter kadrosu
def _tr(i: int, lev: bool) -> dict:
    """Trader görünümleri: spot (gariban: tişört/kapüşonlu/şapka), kaldıraç (zengin beyaz yaka: takım + kravat)."""
    skins = "abcdabcd"
    if lev:
        suits = ("#1f2a44", "#2b2b33", "#3a3f4f", "#1a1f2e", "#4a3b2e", "#2e3a55", "#23252b", "#3b3450")
        ties = ("#b7362b", "#c9a24a", "#2f66a8", "#8a2a62", "#3f7a4f", "#d9b24a", "#b7362b", "#5a7fb5")
        hs = ("slick", "short", "side", "short", "slick", "bald", "short", "buzz")
        return dict(skin=skins[i % 8], hair=("black", "dark_brown", "chestnut", "grey", "black", "brown", "blonde", "black")[i % 8],
                    hair_style=hs[i % 8], top="suit", top_c=suits[i % 8], tie_c=ties[i % 8], pants_c=sh(suits[i % 8], 0.9),
                    shoes_c="#1a120e", acc=("watch", None, "badge", None)[i % 4], glasses=i % 3 == 0)
    tops = (("tshirt", "#c9663a"), ("hoodie", "#4a5a6a"), ("tshirt", "#3f7a4f"), ("hoodie", "#6b4a8a"), ("tshirt", "#8a2a22"),
            ("sweater", "#a87a44"), ("tshirt", "#2f66a8"), ("hoodie", "#2b2b33"))
    hs = ("cap", "curly", "short", "buzz", "cap", "long", "short", "ponytail")
    return dict(skin=skins[(i + 2) % 8], hair=("brown", "black", "red", "dark_brown", "blonde", "black", "chestnut", "auburn")[i % 8],
                hair_style=hs[i % 8], top=tops[i % 8][0], top_c=tops[i % 8][1], pants_c=("#3a4a6a", "#2b2b33", "#5a4a3a", "#3b5a8a")[i % 4],
                shoes_c=("#e8e6e0", "#241a16", "#8a2a22", "#2f3a4f")[i % 4], cap_c=("#b7362b", "#2f66a8", "#3f7a4f", "#23252b")[i % 4],
                beard=i % 5 == 1)


def _haberci(i: int) -> dict:
    cols = ("#3b6ea8", "#b7362b", "#3f7a4f", "#c9a24a", "#6b4a8a", "#2b2b33", "#a87a44", "#2f8a8a", "#8a2a62", "#5a7fb5")
    hs = ("short", "long", "curly", "ponytail", "buzz", "bun", "side", "short", "long", "slick")
    return dict(skin="abcdcbad"[i % 8], hair=list(HAIRS)[i % len(HAIRS)], hair_style=hs[i % 10], top="shirt", top_c=cols[i % 10],
                pants_c="#2e3a55", shoes_c="#241a16", acc="headset", glasses=i % 4 == 1, lipstick=hs[i % 10] in ("long", "bun", "ponytail"))


def _lab(i: int, lab2: bool) -> dict:
    hs = ("short", "bun", "curly", "ponytail", "side", "long", "buzz", "slick", "short", "bald")
    return dict(skin="abcdbacd"[(i + (3 if lab2 else 0)) % 8], hair=list(HAIRS)[(i * 3 + (1 if lab2 else 0)) % len(HAIRS)],
                hair_style=hs[i % 10], top="coat", top_c="#2f66a8" if not lab2 else "#6b4a8a", pants_c="#2e3a55" if not lab2 else "#3a3f4f",
                shoes_c="#241a16", glasses=i % 3 == 0, lipstick=hs[i % 10] in ("bun", "ponytail", "long"))


KADRO: dict[str, dict] = {
    "patron": dict(skin="a", hair="black", hair_style="slick", top="suit", top_c="#1a1a22", tie_c="#b7362b", pants_c="#15151c",
                   shoes_c="#0e0a08", acc="cigar", mustache=False, body="round"),
    "sekreter": dict(skin="a", hair="blonde", hair_style="long", top="dress", top_c="#b7362b", pants_c="#b7362b", shoes_c="#1a120e",
                     lipstick=True, acc="pearls", blush=True),
    "finans": dict(skin="b", hair="grey", hair_style="side", top="vest", top_c="#3a3f4f", tie_c="#8a2a22", pants_c="#2b2b33",
                   shoes_c="#241a16", glasses=True, mustache=True),
    "finans_1": dict(skin="a", hair="dark_brown", hair_style="bun", top="shirt", top_c="#dcd4c0", pants_c="#2e3a55", shoes_c="#241a16",
                     glasses=True, lipstick=True),
    "finans_2": dict(skin="c", hair="black", hair_style="short", top="shirt", top_c="#5a7fb5", pants_c="#2b2b33", shoes_c="#241a16"),
    "denetci": dict(skin="b", hair="brown", hair_style="short", top="suit", top_c="#5a4a3a", tie_c="#3f7a4f", pants_c="#4a3b2e",
                    shoes_c="#241a16", mustache=True, acc="clipboard"),
    "gozcu": dict(skin="a", hair="grey", hair_style="bun", top="cardigan", top_c="#8a6aa8", pants_c="#5a4a6a", shoes_c="#3a2a3a",
                  glasses=True, body="round", blush=True),
    "lab1_mudur": dict(skin="a", hair="white", hair_style="bald", top="coat", top_c="#2f66a8", pants_c="#2e3a55", shoes_c="#241a16",
                       glasses=True, acc="clipboard", beard=True),
    "lab2_mudur": dict(skin="b", hair="black", hair_style="long", top="coat", top_c="#6b4a8a", pants_c="#3a3f4f", shoes_c="#241a16",
                       glasses=True, acc="clipboard", lipstick=True),
    "arsivci": dict(skin="b", hair="chestnut", hair_style="curly", top="cardigan", top_c="#a87a44", pants_c="#5a4a3a", shoes_c="#241a16",
                    glasses=True),
    "cayci": dict(skin="c", hair="black", hair_style="short", top="vest", top_c="#3a2a24", tie_c=None, pants_c="#2b2b33", shoes_c="#241a16",
                  mustache=True, acc="bowtie"),
    "temizlikci": dict(skin="b", hair="dark_brown", hair_style="scarf", scarf_c="#3b5a8a", top="uniform", top_c="#3b5a8a", pants_c="#2b3f66",
                       shoes_c="#241a16", body="round"),
    "haber_sef": dict(skin="a", hair="grey", hair_style="slick", top="shirt", top_c="#dcd4c0", tie_c="#b7362b", pants_c="#2b2b33",
                      shoes_c="#241a16", acc="headset", glasses=True),
}
for _i in range(10):
    KADRO[f"haberci_{_i}"] = _haberci(_i)
for _i in range(20):
    KADRO[f"lab1_{_i}"] = _lab(_i, False)
    KADRO[f"lab2_{_i}"] = _lab(_i, True)
for _i in range(8):
    KADRO[f"spot_{_i}"] = _tr(_i, False)
    KADRO[f"lev_{_i}"] = _tr(_i, True)

FRAMES = ("idle", "blink", "walk1", "walk2", "work", "talk", "wave", "count", "smoke", "tray", "mop", "sit", "sit_work")
ROLE_FRAMES = {"patron": FRAMES, "finans": ("idle", "blink", "walk1", "walk2", "work", "talk", "wave", "count", "sit", "sit_work"),
               "cayci": ("idle", "blink", "walk1", "walk2", "talk", "wave", "tray"),
               "temizlikci": ("idle", "blink", "walk1", "walk2", "talk", "wave", "mop")}
BASE_FRAMES = ("idle", "blink", "walk1", "walk2", "work", "talk", "wave", "sit", "sit_work")


# ---------------------------------------------------------------- atlas
def build_sprites() -> dict:
    S: dict = {}
    for f in ("wood", "parquet", "marble", "lux", "carpet_r", "carpet_b", "carpet_g", "tile", "lab", "dark", "stone", "runner"):
        S[f"floor_{f}"] = floor(f).im
    for w in ("top", "face", "face_lux", "face_lab", "face_dark", "side", "door", "door_open", "door_lux", "door_double", "window", "window_blind"):
        S[f"wall_{w}"] = wall(w).im
    for m in ("on", "off", "chart", "red", "green", "train"):
        S[f"desk_pc_{m}"] = desk("pc", m).im
        S[f"desk_lab_{m}"] = desk("lab", m).im
    S["desk_plain"] = desk("plain").im
    S["desk_exec"], S["desk_reception"], S["desk_secretary"] = desk_exec().im, desk_reception().im, desk_secretary().im
    S["chair_office"], S["chair_leather"], S["chair_stool"] = chair("office").im, chair("leather").im, chair("stool").im
    S["sofa"], S["coffee_table"], S["bar_cart"], S["chandelier"] = sofa().im, coffee_table().im, bar_cart().im, chandelier().im
    for p in ("gold", "portrait", "abstract"):
        S[f"painting_{p}"] = painting(p).im
    S["plant_big"], S["plant_small"], S["bookshelf"] = plant(True).im, plant(False).im, bookshelf().im
    S["filing_tall"], S["filing_low"], S["archive_boxes"] = filing(True).im, filing(False).im, archive_boxes().im
    for i in range(4):
        S[f"papers_{i}"] = papers(i).im
    for i in range(3):
        S[f"server_{i}"] = server(i).im
    S["safe_big"], S["banknotes"], S["coin_tray"], S["samovar"] = safe_big().im, banknotes().im, coin_tray().im, samovar().im
    for i in range(7):
        S[f"cash_{i}"] = cash(i).im
    S["mop_bucket"], S["whiteboard"], S["ticker"], S["tv_wall"], S["world_map"] = mop_bucket().im, whiteboard().im, ticker().im, tv_wall().im, world_map().im
    S["printer"], S["copier"], S["water_cooler"], S["clock"], S["lamp_floor"] = printer().im, copier().im, water_cooler().im, clock().im, lamp_floor().im
    S["rug_lux"], S["trophy_case"], S["bench"], S["typewriter"] = rug_lux().im, trophy_case().im, bench().im, typewriter().im
    S["meeting_table"] = meeting_table().im
    S["coffee_machine"], S["fridge"], S["cigar_ash"] = coffee_machine().im, fridge().im, cigar_ash().im
    for ic in ("dot_g", "dot_r", "dot_y", "coin", "zz", "tea", "heart", "money", "alert"):
        S[f"icon_{ic}"] = icon(ic).im
    S["smoke_0"], S["smoke_1"] = smoke(0).im, smoke(1).im
    for name, spec in KADRO.items():
        frames = ROLE_FRAMES.get(name, BASE_FRAMES)
        for fr in frames:
            S[f"ch_{name}_{fr}"] = karakter(spec, fr).im
    return S


def pack_atlas(sprites: dict, width: int = 1024) -> tuple:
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
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    sprites = build_sprites()
    sheet, frames = pack_atlas(sprites)
    sheet.save(folder / "sprites3.png", optimize=True)
    atlas = {"tile": TILE, "char": [CH_W, CH_H], "frames": frames,
             "font": {ch: ["".join("1" if c == "#" else "0" for c in row) for row in rows] for ch, rows in FONT.items()},
             "font_size": [FONT_W, FONT_H, FONT_ADV], "kadro": list(KADRO), "role_frames": {k: list(v) for k, v in ROLE_FRAMES.items()},
             "base_frames": list(BASE_FRAMES), "sheet": [sheet.width, sheet.height]}
    (folder / "atlas3.json").write_text(json.dumps(atlas, ensure_ascii=False), encoding="utf-8")
    return atlas


_SPRITES: dict | None = None


def sprites() -> dict:
    global _SPRITES
    if _SPRITES is None:
        _SPRITES = build_sprites()
    return _SPRITES


# ---------------------------------------------------------------- tuval (Python çizim, Telegram)
class Tuval:
    def __init__(self, w: int, h: int, bg: str = "#0f1115", sp: dict | None = None):
        from PIL import Image
        self.im = Image.new("RGBA", (w, h), hexrgb(bg))
        self.S = sp if sp is not None else sprites()
        self.w, self.h = w, h

    def blit(self, name: str, x: int, y: int):
        im = self.S.get(name)
        if im is None or x >= self.w or y >= self.h or x + im.width <= 0 or y + im.height <= 0:
            return
        if x < 0 or y < 0:
            im = im.crop((max(0, -x), max(0, -y), im.width, im.height))
            x, y = max(0, x), max(0, y)
        self.im.alpha_composite(im, (x, y))

    def rect(self, x, y, w, h, color, outline=None):
        from PIL import ImageDraw
        d = ImageDraw.Draw(self.im)
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=hexrgb(color), outline=hexrgb(outline) if outline else None)

    def text(self, x: int, y: int, s: str, color: str = "#f6f3ea", shadow: str | None = None, scale: int = 2) -> int:
        t = font_text(s)
        px = self.im.load()
        c, shc = hexrgb(color), (hexrgb(shadow) if shadow else None)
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
                            if shc and 0 <= X + 1 < self.w and 0 <= Y + 1 < self.h:
                                px[X + 1, Y + 1] = shc
                            if 0 <= X < self.w and 0 <= Y < self.h:
                                px[X, Y] = c
            cx += FONT_ADV * scale
        return cx - x - scale

    def label(self, x: int, y: int, s: str, fg: str = "#f6f3ea", bg: str = "#1b1a1f", pad: int = 3, center: bool = True, scale: int = 2):
        w = text_width(s) * scale + 2 * pad
        h = FONT_H * scale + 2 * pad
        x0 = x - w // 2 if center else x
        self.rect(x0, y, w, h, bg)
        self.text(x0 + pad, y + pad, s, fg, None, scale)
        return x0, y, w, h

    def image(self, scale: int = 1):
        from PIL import Image
        return self.im if scale == 1 else self.im.resize((self.w * scale, self.h * scale), Image.NEAREST)

    def png(self, scale: int = 1) -> bytes:
        import io
        buf = io.BytesIO()
        self.image(scale).convert("RGB").save(buf, format="PNG", optimize=False)
        return buf.getvalue()


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("web")
    a = write_atlas(out)
    print(f"atlas3: {len(a['frames'])} sprite, {a['sheet']} px -> {out}")
