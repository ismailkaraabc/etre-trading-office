"""İzometrik piksel ofis — bütün karolar, mobilyalar ve insanlar kodla çizilir (lisanslı görsel yok).

Bakış: 2:1 izometrik. Karo 32×16 px. Izgara (gx, gy): gx sağ-aşağı, gy sol-aşağı akar.
Ekran: X = ox + (gx − gy)·16, Y = oy + (gx + gy)·8 − z. Arka duvarlar (gy=0 ve gx=0 kenarları) tam boy ve pencereli;
odalar arası bölmeler alçak + cam (her oda görünür), ön kenarlarda duvar yok (kesit görünümü).

Kat planı 40×30 karo:
  gy 0–7   Makam · Sekreterlik · Finans · Denetim · Haberleşme · Arşiv
  gy 8–10  Koridor (sağ uçtan giriş, solda asansör)
  gy 11–29 Spot Trader Odası (20 masa) · Spot Masası · Spot Lab · Kaldıraç Lab · Kaldıraç Masası · Kaldıraç Trader Odası

Çıktı (web/): izo.json (plan, nesneler, koltuklar, yürüme ızgarası, noktalar, personel), izo_atlas.png/json
(ad -> x, y, w, h, ox, oy; ox/oy = sprite içindeki çapa), izo_zemin_{gun,aksam,gece}.png (zemin + arka duvarlar).
Tarayıcı (web/ofis.js) ve Pillow (Telegram oda görseli) aynı dosyaları kullanır.
"""
from __future__ import annotations

import json
import random
import zlib
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

WEB = Path(__file__).resolve().parent.parent / "web"
TW, TH = 32, 16
DUVAR = 52                 # arka duvar yüksekliği (px)
W, H = 40, 30              # ızgara
KENAR = 10                 # zemin dilimi kalınlığı (ön kenarlar)
OX = H * 16 + 12           # ızgara (0,0) noktasının ekrandaki yeri
OY = DUVAR + 14
GEN = (W + H) * 16 + 24
YUK = (W + H) * 8 + DUVAR + 14 + KENAR + 12


def hx(s: str, a: int = 255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def koyu(c, f=0.8):
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f), c[3] if len(c) > 3 else 255)


def acik(c, f=0.25):
    return (int(c[0] + (255 - c[0]) * f), int(c[1] + (255 - c[1]) * f), int(c[2] + (255 - c[2]) * f),
            c[3] if len(c) > 3 else 255)


def saydam(c, a):
    return (c[0], c[1], c[2], a)


K = {   # palet: açık, doygun, temiz (referans: lavanta zemin, krem duvar, kraliyet mavisi döşeme, bej masa)
    "kontur": hx("2A2745"), "golge": (40, 36, 90, 46),
    "duvar_a": hx("F6F2E3"), "duvar_b": hx("E4E0CF"), "duvar_kapak": hx("FFFFFF"), "supurge": hx("7F8FD6"),
    "masa": hx("F3E2BC"), "masa_y": hx("E2CB98"), "masa_k": hx("C9AE78"),
    "ceviz": hx("B5703C"), "ceviz_y": hx("97592C"), "beyaz": hx("FAFBFF"), "beyaz_y": hx("DDE2F0"),
    "mavi": hx("3B6CE6"), "mavi_k": hx("2A50B8"), "mor": hx("7B5CE0"), "yesil": hx("2EB872"), "kirmizi": hx("E2493B"),
    "turuncu": hx("F59A3B"), "sari": hx("F6CB45"), "turkuaz": hx("1FB8B2"), "pembe": hx("F07AA8"),
    "gri": hx("C9CED9"), "gri_k": hx("8F97A8"), "koyu": hx("3A3F55"), "metal": hx("AEB6C8"),
    "ekran": hx("2B3350"), "cam": (178, 222, 248, 120), "bolme": hx("CDD5EE"), "bolme_k": hx("A9B4DA"),
    "toprak": hx("D9774A"), "yaprak": hx("39B54A"), "yaprak_k": hx("1F8A3A"), "yaprak_a": hx("8BE06A"),
    "deri": hx("8A4B2A"), "altin": hx("F2B544"),
}


# ======================================================================= tuval
class S:
    """Sprite: RGBA tuval + çapa (ox, oy). İzometrik noktalar P(u, v, z) çapaya göredir."""

    def __init__(self, w: int, h: int, ox: int, oy: int):
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.ox, self.oy = ox, oy

    def P(self, u, v, z=0):
        return (round(self.ox + (u - v) * 16), round(self.oy + (u + v) * 8 - z))

    def poli(self, nok, renk):
        self.d.polygon([self.P(*n) for n in nok], fill=renk)

    def cizgi(self, a, b, renk):
        self.d.line([self.P(*a), self.P(*b)], fill=renk)

    def r(self, x0, y0, x1, y1, renk):          # ekran dikdörtgeni (dahil)
        if x1 >= x0 and y1 >= y0:
            self.d.rectangle([x0, y0, x1, y1], fill=renk)

    def n(self, x, y, renk):
        if 0 <= x < self.im.width and 0 <= y < self.im.height:
            self.im.putpixel((x, y), renk)


def nesne_tuvali(a: float, b: float, yuk: int) -> S:
    """a×b karo taban, yuk px yükseklik için tuval; çapa = taban (0,0) köşesi."""
    w = int((a + b) * 16) + 4
    h = int((a + b) * 8) + yuk + 4
    return S(w, h, int(b * 16) + 2, yuk + 2)


def kutu(s: S, u0, v0, u1, v1, z0, z1, renk, ust=None, cizgi=True):
    ust = ust or acik(renk, 0.28)
    sol, sag = renk, koyu(renk, 0.8)
    s.poli([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], sol)
    s.poli([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], sag)
    s.poli([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], ust)
    if cizgi:
        p = acik(ust, 0.45)
        s.cizgi((u0, v1, z1), (u1, v1, z1), p)
        s.cizgi((u1, v1, z1), (u1, v0, z1), p)
        if z1 - z0 > 3:
            s.cizgi((u1, v1, z0), (u1, v1, z1 - 1), acik(sag, 0.18))


def yuz_sol(s: S, u0, u1, v, z0, z1, renk):     # +gy yüzüne (ekranda sol-ön) düz dörtgen
    s.poli([(u0, v, z0), (u1, v, z0), (u1, v, z1), (u0, v, z1)], renk)


def yuz_sag(s: S, u, v0, v1, z0, z1, renk):     # +gx yüzüne (ekranda sağ-ön) düz dörtgen
    s.poli([(u, v0, z0), (u, v1, z0), (u, v1, z1), (u, v0, z1)], renk)


def silindir(s: S, u, v, r, z0, z1, renk, ust=None):
    cx, cy = s.P(u, v, 0)
    ry = max(1, r // 2)
    s.d.ellipse([cx - r, cy - z0 - ry, cx + r, cy - z0 + ry], fill=koyu(renk, 0.85))
    s.r(cx - r, cy - z1, cx + r, cy - z0, renk)
    s.r(cx + r // 3 + 1, cy - z1, cx + r, cy - z0, koyu(renk, 0.84))
    s.d.ellipse([cx - r, cy - z1 - ry, cx + r, cy - z1 + ry], fill=ust or acik(renk, 0.3))


def yaprak(s: S, cx, cy, r, renk=None):
    renk = renk or K["yaprak"]
    s.d.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], fill=koyu(renk, 0.78))
    s.d.ellipse([cx - r + 1, cy - r * 0.8, cx + r - 2, cy + r * 0.6 - 1], fill=renk)
    s.d.ellipse([cx - r + 2, cy - r * 0.75, cx - 1, cy - 1], fill=acik(renk, 0.35))


def kontur(im: Image.Image, renk=None) -> Image.Image:
    """Dış hatta 1 px koyu çizgi (4 komşuluk) — referanstaki temiz piksel sanat kenarı."""
    renk = renk or K["kontur"]
    a = im.getchannel("A").point(lambda x: 255 if x > 40 else 0)
    w, h = im.size
    pad = Image.new("L", (w + 2, h + 2), 0)
    pad.paste(a, (1, 1))
    m = Image.new("L", (w + 2, h + 2), 0)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        m = ImageChops.lighter(m, ImageChops.offset(pad, dx, dy))
    m = ImageChops.subtract(m, pad).crop((1, 1, w + 1, h + 1))
    out = im.copy()
    out.paste(Image.new("RGBA", im.size, renk), mask=m)
    return out


# ======================================================================= mobilya
def _monitor(s: S, u, v, sabah=True):
    """Masa üstünde, arkası izleyiciye dönük açık gri monitör (u, v = ayak merkezi)."""
    kutu(s, u - 0.05, v - 0.04, u + 0.05, v + 0.04, 15, 19, K["gri_k"], cizgi=False)
    kutu(s, u - 0.17, v - 0.12, u + 0.17, v + 0.06, 15, 16, K["gri_k"], cizgi=False)
    kutu(s, u - 0.36, v - 0.03, u + 0.36, v + 0.05, 19, 32, K["gri"], ust=acik(K["gri"], 0.4))


def masa(renk=None, ust=None, monitor=True, susler=0) -> S:
    renk = renk or K["masa_y"]
    ust = ust or K["masa"]
    s = nesne_tuvali(2, 1, 36)
    kutu(s, 0.06, 0.12, 0.16, 0.86, 0, 13, koyu(renk, 0.9))               # sol ayak paneli
    kutu(s, 1.2, 0.12, 1.9, 0.86, 0, 13, renk)                              # çekmece bloğu
    for z in (4, 8):
        s.cizgi((1.25, 0.86, z), (1.85, 0.86, z), koyu(renk, 0.75))
    s.n(*s.P(1.55, 0.86, 10), koyu(renk, 0.6))
    s.n(*s.P(1.55, 0.86, 6), koyu(renk, 0.6))
    yuz_sol(s, 0.16, 1.2, 0.8, 3, 13, koyu(renk, 0.93))                     # ön panel
    kutu(s, 0.0, 0.05, 2.0, 0.92, 13, 15, renk, ust=ust)                     # tabla
    r = random.Random(susler)
    # kişi koltukta (sol karonun arkasında) oturur: monitör sola, süsler sağ yarıya — yüz ve gövde açık kalır
    if monitor:
        _monitor(s, 0.42, 0.5)
    if susler % 3 == 1:                                                     # kupa
        silindir(s, 1.45, 0.45, 2, 15, 19, K["kirmizi"] if r.random() < .5 else K["mavi"])
    if susler % 3 == 2:                                                     # kâğıtlar
        kutu(s, 1.2, 0.3, 1.65, 0.65, 15, 16, K["beyaz"], cizgi=False)
    if susler % 4 == 3:                                                     # küçük saksı
        silindir(s, 1.7, 0.3, 2, 15, 19, K["toprak"])
        cx, cy = s.P(1.7, 0.3, 22)
        yaprak(s, cx, cy, 3)
    kutu(s, 0.75, 0.12, 1.3, 0.3, 15, 16, K["koyu"], cizgi=False)          # klavye (kişinin önünde)
    return s


def koltuk(renk=None, deri=False) -> S:
    renk = renk or K["mavi"]
    s = nesne_tuvali(1, 1, 30)
    cx, cy = s.P(0.5, 0.5, 0)
    for dx, dy in ((-6, 0), (6, 0), (0, -3), (0, 3), (-4, 2), (4, -2)):
        s.r(cx + dx - 1, cy + dy - 1, cx + dx, cy + dy, K["koyu"])
    s.d.line([cx - 6, cy, cx + 6, cy], fill=K["koyu"])
    s.d.line([cx, cy - 3, cx, cy + 3], fill=K["koyu"])
    kutu(s, 0.46, 0.46, 0.54, 0.54, 1, 8, K["gri_k"], cizgi=False)
    kutu(s, 0.22, 0.25, 0.78, 0.78, 8, 11, renk)                             # oturak
    yuk = 26 if deri else 22
    kutu(s, 0.2, 0.16, 0.8, 0.3, 10, yuk, koyu(renk, 0.95))                  # sırt (−gy tarafı)
    kutu(s, 0.18, 0.3, 0.26, 0.72, 11, 15, koyu(renk, 0.8), cizgi=False)     # kolçaklar
    kutu(s, 0.74, 0.3, 0.82, 0.72, 11, 15, koyu(renk, 0.8), cizgi=False)
    return s


def kanepe(renk=None, yast=None, uz=2) -> S:
    renk = renk or K["mavi"]
    yast = yast or K["turuncu"]
    s = nesne_tuvali(uz, 1, 26)
    kutu(s, 0.02, 0.15, uz - 0.02, 0.92, 1, 9, renk)
    kutu(s, 0.02, 0.08, uz - 0.02, 0.34, 9, 21, koyu(renk, 0.93))
    kutu(s, 0.02, 0.3, 0.26, 0.92, 9, 14, renk)
    kutu(s, uz - 0.26, 0.3, uz - 0.02, 0.92, 9, 14, renk)
    for i in range(uz):
        kutu(s, i + 0.3, 0.34, i + 0.95, 0.9, 9, 11, acik(renk, 0.15))
    kutu(s, 0.35, 0.36, 0.75, 0.46, 11, 18, yast)
    if uz > 1:
        kutu(s, uz - 0.8, 0.36, uz - 0.4, 0.46, 11, 17, acik(yast, 0.2))
    return s


def sehpa(uz=2) -> S:
    s = nesne_tuvali(uz, 1, 18)
    kutu(s, 0.15, 0.2, 0.25, 0.8, 0, 7, K["koyu"], cizgi=False)
    kutu(s, uz - 0.25, 0.2, uz - 0.15, 0.8, 0, 7, K["koyu"], cizgi=False)
    kutu(s, 0.05, 0.1, uz - 0.05, 0.9, 7, 9, hx("1F8F6B"), ust=hx("2FBF8F"))
    cx, cy = s.P(uz / 2, 0.5, 12)
    s.d.ellipse([cx - 6, cy - 2, cx + 6, cy + 3], fill=hx("E7A64A"))
    for dx, c in ((-3, K["kirmizi"]), (0, K["yaprak"]), (3, K["sari"])):
        s.r(cx + dx - 1, cy - 2, cx + dx + 1, cy, c)
    return s


def bitki(buyuk=False, tur=0) -> S:
    s = nesne_tuvali(1, 1, 56 if buyuk else 34)
    if buyuk:
        kutu(s, 0.28, 0.28, 0.72, 0.72, 0, 12, K["toprak"], ust=koyu(K["toprak"], 0.7))
        cx, cy = s.P(0.5, 0.5, 12)
        s.d.line([cx, cy, cx, cy - 18], fill=hx("7A4A2A"))
        s.d.line([cx, cy - 10, cx + 5, cy - 16], fill=hx("7A4A2A"))
        if tur % 2:                                                   # bonsai
            yaprak(s, cx - 4, cy - 22, 8)
            yaprak(s, cx + 7, cy - 18, 6)
            yaprak(s, cx + 1, cy - 30, 7)
        else:                                                         # yuvarlak ağaç
            yaprak(s, cx, cy - 26, 11)
            yaprak(s, cx - 3, cy - 32, 7, acik(K["yaprak"], 0.1))
    else:
        silindir(s, 0.5, 0.5, 5, 0, 9, K["toprak"] if tur % 2 == 0 else K["beyaz_y"])
        cx, cy = s.P(0.5, 0.5, 9)
        for dx, dy, r in ((-4, -6, 5), (4, -7, 5), (0, -12, 6)):
            yaprak(s, cx + dx, cy + dy, r)
    return s


def kitaplik(yon="y", r_=0) -> S:
    """yon='y': raflar +gy yüzünde (gy=0 duvarına dayanır); yon='x': +gx yüzünde (gx=0 duvarına dayanır)."""
    s = nesne_tuvali(1, 1, 50)
    r = random.Random(r_)
    cer = hx("8FC2EE")
    renkler = [K["kirmizi"], K["mavi"], K["sari"], K["yesil"], K["turuncu"], K["mor"], K["turkuaz"], K["pembe"]]
    if yon == "y":
        kutu(s, 0.05, 0.25, 0.95, 0.75, 0, 46, cer, ust=acik(cer, 0.4))
        yuz_sol(s, 0.1, 0.9, 0.75, 2, 44, hx("EAF4FF"))
        for z in (2, 13, 24, 35):
            yuz_sol(s, 0.1, 0.9, 0.75, z, z + 1, cer)
            u = 0.14
            while u < 0.82:
                g = r.choice((0.06, 0.08, 0.1))
                yuz_sol(s, u, u + g - 0.02, 0.75, z + 1, z + r.choice((7, 8, 9)), r.choice(renkler))
                u += g
    else:
        kutu(s, 0.25, 0.05, 0.75, 0.95, 0, 46, cer, ust=acik(cer, 0.4))
        yuz_sag(s, 0.75, 0.1, 0.9, 2, 44, hx("D6E8FA"))
        for z in (2, 13, 24, 35):
            yuz_sag(s, 0.75, 0.1, 0.9, z, z + 1, koyu(cer, 0.85))
            v = 0.14
            while v < 0.82:
                g = r.choice((0.06, 0.08, 0.1))
                yuz_sag(s, 0.75, v, v + g - 0.02, z + 1, z + r.choice((7, 8, 9)), koyu(r.choice(renkler), 0.85))
                v += g
    return s


def dolap() -> S:
    s = nesne_tuvali(1, 1, 36)
    kutu(s, 0.12, 0.2, 0.88, 0.8, 0, 32, K["beyaz"], ust=hx("F59A3B"))
    for z in (11, 21):
        s.cizgi((0.14, 0.8, z), (0.86, 0.8, z), K["beyaz_y"])
    for z in (6, 16, 26):
        s.cizgi((0.4, 0.8, z), (0.6, 0.8, z), K["koyu"])
    return s


def sunucu(kare=0) -> S:
    s = nesne_tuvali(1, 1, 50)
    kutu(s, 0.15, 0.2, 0.85, 0.8, 0, 46, hx("2F3658"), ust=hx("4A5280"))
    r = random.Random(7 + kare)
    for z in range(5, 44, 5):
        s.cizgi((0.2, 0.8, z), (0.8, 0.8, z), hx("454D78"))
        for i, u in enumerate((0.26, 0.34, 0.42)):
            on = r.random() < 0.6
            s.n(*s.P(u, 0.8, z + 2), (hx("5CFF8A") if i != 2 else hx("FFB84A")) if on else hx("1D2240"))
    return s


def yazici() -> S:
    s = nesne_tuvali(1, 1, 28)
    kutu(s, 0.08, 0.15, 0.92, 0.85, 0, 18, hx("E9ECF3"))
    kutu(s, 0.15, 0.2, 0.85, 0.75, 18, 21, hx("C9CED9"))
    kutu(s, 0.55, 0.3, 0.8, 0.6, 21, 22, K["koyu"], cizgi=False)
    kutu(s, 0.2, 0.62, 0.75, 1.0, 10, 11, K["beyaz"], cizgi=False)
    s.n(*s.P(0.7, 0.85, 14), hx("5CFF8A"))
    return s


def su() -> S:
    s = nesne_tuvali(1, 1, 44)
    kutu(s, 0.25, 0.25, 0.75, 0.75, 0, 24, K["beyaz"])
    s.n(*s.P(0.5, 0.75, 16), K["mavi"])
    s.n(*s.P(0.6, 0.75, 16), K["kirmizi"])
    silindir(s, 0.5, 0.5, 6, 24, 38, (120, 200, 250, 230), ust=(180, 230, 255, 255))
    return s


def tezgah(ust_tur="kahve") -> S:
    s = nesne_tuvali(1, 1, 40)
    kutu(s, 0.05, 0.1, 0.95, 0.9, 0, 14, K["beyaz_y"], ust=K["beyaz"])
    if ust_tur == "kahve":
        kutu(s, 0.25, 0.25, 0.75, 0.65, 14, 30, K["koyu"])
        kutu(s, 0.35, 0.62, 0.65, 0.7, 18, 24, K["metal"], cizgi=False)
        silindir(s, 0.5, 0.75, 2, 14, 17, K["beyaz"])
    else:                                                     # semaver
        silindir(s, 0.5, 0.5, 5, 14, 30, K["altin"], ust=acik(K["altin"], 0.4))
        silindir(s, 0.5, 0.5, 3, 30, 35, koyu(K["altin"], 0.9))
        silindir(s, 0.2, 0.8, 2, 14, 17, hx("F8E2E2"))
    return s


def otomat() -> S:
    s = nesne_tuvali(1, 1, 50)
    kutu(s, 0.1, 0.2, 0.9, 0.85, 0, 46, K["kirmizi"])
    yuz_sol(s, 0.18, 0.62, 0.85, 12, 42, hx("CFEFFF"))
    r = random.Random(3)
    for z in (15, 22, 29, 36):
        u = 0.2
        while u < 0.58:
            yuz_sol(s, u, u + 0.06, 0.85, z, z + 4, r.choice([K["sari"], K["yesil"], K["mavi"], K["turuncu"]]))
            u += 0.09
    yuz_sol(s, 0.68, 0.82, 0.85, 30, 38, K["koyu"])
    yuz_sol(s, 0.2, 0.6, 0.85, 3, 8, K["koyu"])
    return s


def cop() -> S:
    s = nesne_tuvali(1, 1, 16)
    silindir(s, 0.5, 0.5, 4, 0, 10, K["koyu"], ust=hx("1E2236"))
    cx, cy = s.P(0.5, 0.5, 11)
    s.r(cx - 2, cy - 2, cx + 1, cy, K["beyaz"])
    return s


def kasa() -> S:
    s = nesne_tuvali(1, 1, 30)
    kutu(s, 0.15, 0.2, 0.85, 0.85, 0, 22, hx("5A6178"), ust=hx("7C849E"))
    cx, cy = s.P(0.5, 0.85, 12)
    s.d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=K["metal"])
    s.n(cx, cy, K["koyu"])
    s.r(cx + 4, cy - 1, cx + 6, cy, K["altin"])
    return s


def toplanti() -> S:
    s = nesne_tuvali(2, 2, 22)
    kutu(s, 0.9, 0.9, 1.1, 1.1, 0, 12, K["koyu"], cizgi=False)
    kutu(s, 0.1, 0.1, 1.9, 1.9, 12, 14, K["ceviz_y"], ust=K["ceviz"])
    for u, v in ((0.6, 0.6), (1.3, 0.8), (0.8, 1.4)):
        kutu(s, u, v, u + 0.3, v + 0.22, 14, 15, K["beyaz"], cizgi=False)
    return s


def resepsiyon() -> S:
    s = nesne_tuvali(2, 1, 30)
    kutu(s, 0.0, 0.1, 2.0, 0.9, 0, 20, K["mavi"], ust=K["beyaz"])
    yuz_sol(s, 0.1, 1.9, 0.9, 6, 9, acik(K["mavi"], 0.35))
    kutu(s, 0.0, 0.05, 2.0, 0.4, 20, 22, K["beyaz_y"], ust=K["beyaz"])
    _monitor(s, 0.42, 0.55)
    return s


def lab_tezgah(r_=0) -> S:
    s = nesne_tuvali(2, 1, 34)
    kutu(s, 0.0, 0.1, 2.0, 0.9, 0, 14, K["beyaz_y"], ust=K["beyaz"])
    yuz_sol(s, 0.1, 1.9, 0.9, 4, 12, hx("E8EEF8"))
    r = random.Random(r_)
    _monitor(s, 0.42, 0.5)
    for u, v in ((1.0, 0.35), (1.22, 0.6), (1.45, 0.35)):
        c = r.choice([K["turkuaz"], K["pembe"], K["sari"], K["yesil"], K["mor"]])
        silindir(s, u, v, 2, 14, 20, saydam(c, 230), ust=acik(c, 0.5))
        silindir(s, u, v, 1, 20, 24, hx("E8F4FF"))
    kutu(s, 1.62, 0.3, 1.9, 0.55, 14, 16, K["koyu"], cizgi=False)          # mikroskop
    kutu(s, 1.72, 0.35, 1.8, 0.45, 16, 27, K["koyu"], cizgi=False)
    return s


def ekran(renk=None, kare=0) -> S:
    renk = renk or K["yesil"]
    s = nesne_tuvali(2, 1, 50)
    kutu(s, 0.9, 0.42, 1.1, 0.58, 0, 16, K["koyu"], cizgi=False)
    kutu(s, 0.5, 0.3, 1.5, 0.7, 0, 2, K["koyu"], cizgi=False)
    kutu(s, 0.05, 0.44, 1.95, 0.56, 16, 46, hx("1E2340"))
    yuz_sol(s, 0.12, 1.88, 0.56, 18, 44, hx("15192E"))
    r = random.Random(11 + kare)
    z = 30
    for i in range(14):
        u = 0.18 + i * 0.12
        dz = r.randint(-3, 4)
        hi, lo = z + max(dz, 0) + r.randint(1, 3), z + min(dz, 0) - r.randint(1, 2)
        c = renk if dz >= 0 else K["kirmizi"]
        yuz_sol(s, u + 0.02, u + 0.04, 0.56, max(19, lo), min(43, hi), acik(c, 0.3))
        yuz_sol(s, u, u + 0.07, 0.56, max(19, min(z, z + dz)), min(43, max(z, z + dz) + 1), c)
        z = max(22, min(40, z + dz))
    return s


def tahta() -> S:
    s = nesne_tuvali(2, 1, 44)
    for u in (0.2, 1.8):
        kutu(s, u - 0.04, 0.46, u + 0.04, 0.54, 0, 40, K["metal"], cizgi=False)
    kutu(s, 0.08, 0.47, 1.92, 0.53, 18, 40, K["beyaz"], ust=K["metal"])
    for u, z, c in ((0.25, 34, K["mavi"]), (0.25, 30, K["kirmizi"]), (0.25, 26, K["yesil"])):
        s.cizgi((u, 0.53, z), (u + 0.5 + (z % 3) * 0.2, 0.53, z), c)
    pts = [(1.0, 22), (1.15, 26), (1.3, 24), (1.45, 31), (1.6, 29), (1.75, 36)]
    for a, b in zip(pts, pts[1:]):
        s.cizgi((a[0], 0.53, a[1]), (b[0], 0.53, b[1]), K["yesil"])
    return s


def kure() -> S:
    s = nesne_tuvali(1, 1, 34)
    kutu(s, 0.35, 0.35, 0.65, 0.65, 0, 14, K["ceviz"])
    cx, cy = s.P(0.5, 0.5, 22)
    s.d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=hx("4FA3F0"))
    s.d.ellipse([cx - 5, cy - 4, cx, cy + 1], fill=K["yaprak"])
    s.d.ellipse([cx + 1, cy + 1, cx + 5, cy + 5], fill=K["yaprak"])
    s.d.arc([cx - 8, cy - 8, cx + 8, cy + 8], 200, 340, fill=K["altin"])
    return s


def kupa() -> S:
    s = nesne_tuvali(1, 1, 36)
    kutu(s, 0.3, 0.3, 0.7, 0.7, 0, 16, K["ceviz"])
    cx, cy = s.P(0.5, 0.5, 16)
    s.r(cx - 2, cy - 4, cx + 2, cy, K["altin"])
    s.r(cx - 5, cy - 14, cx + 5, cy - 6, K["altin"])
    s.r(cx - 1, cy - 6, cx + 1, cy - 4, koyu(K["altin"], 0.85))
    s.r(cx - 7, cy - 13, cx - 6, cy - 9, K["altin"])
    s.r(cx + 6, cy - 13, cx + 7, cy - 9, K["altin"])
    s.r(cx - 3, cy - 13, cx - 2, cy - 8, acik(K["altin"], 0.5))
    return s


def lamba() -> S:
    s = nesne_tuvali(1, 1, 50)
    silindir(s, 0.5, 0.5, 4, 0, 2, K["koyu"])
    kutu(s, 0.47, 0.47, 0.53, 0.53, 2, 36, K["koyu"], cizgi=False)
    cx, cy = s.P(0.5, 0.5, 36)
    s.d.polygon([(cx - 4, cy - 10), (cx + 4, cy - 10), (cx + 7, cy), (cx - 7, cy)], fill=hx("FFE3A3"))
    s.r(cx + 3, cy - 9, cx + 6, cy - 1, hx("F2C26B"))
    return s


def anten() -> S:
    s = nesne_tuvali(1, 1, 46)
    kutu(s, 0.2, 0.25, 0.8, 0.8, 0, 16, K["gri"])
    yuz_sol(s, 0.3, 0.7, 0.8, 6, 12, K["koyu"])
    s.n(*s.P(0.6, 0.8, 9), hx("5CFF8A"))
    kutu(s, 0.46, 0.46, 0.54, 0.54, 16, 34, K["metal"], cizgi=False)
    cx, cy = s.P(0.5, 0.5, 36)
    s.d.ellipse([cx - 9, cy - 6, cx + 5, cy + 4], fill=K["beyaz"])
    s.d.ellipse([cx - 6, cy - 4, cx + 3, cy + 2], fill=K["beyaz_y"])
    s.r(cx - 2, cy - 2, cx - 1, cy - 1, K["kirmizi"])
    return s


def kutular(r_=0) -> S:
    s = nesne_tuvali(1, 1, 30)
    kahve = hx("D9A066")
    kutu(s, 0.1, 0.15, 0.7, 0.75, 0, 11, kahve)
    kutu(s, 0.3, 0.3, 0.9, 0.9, 0, 9, koyu(kahve, 0.95))
    kutu(s, 0.2, 0.25, 0.65, 0.65, 11, 20, acik(kahve, 0.1))
    s.cizgi((0.42, 0.25, 20), (0.42, 0.65, 20), koyu(kahve, 0.7))
    if r_ % 2:
        kutu(s, 0.3, 0.3, 0.55, 0.55, 20, 22, K["beyaz"], cizgi=False)
    return s


def patron_masasi() -> S:
    s = masa(K["ceviz_y"], K["ceviz"], monitor=True, susler=0)
    cx, cy = s.P(0.45, 0.55, 15)
    s.r(cx - 3, cy - 2, cx + 3, cy, K["altin"])                        # isimlik
    s.r(cx - 2, cy - 4, cx + 2, cy - 3, koyu(K["altin"], 0.8))
    return s


MOBILYA = {
    "masa": lambda: masa(), "masa_a": lambda: masa(susler=1), "masa_b": lambda: masa(susler=2),
    "masa_c": lambda: masa(susler=3), "masa_beyaz": lambda: masa(K["beyaz_y"], K["beyaz"], susler=2),
    "masa_ceviz": lambda: masa(K["ceviz_y"], K["ceviz"], susler=1), "patron_masasi": patron_masasi,
    "koltuk": lambda: koltuk(), "koltuk_mor": lambda: koltuk(K["mor"]), "koltuk_yesil": lambda: koltuk(K["yesil"]),
    "koltuk_deri": lambda: koltuk(K["deri"], deri=True), "koltuk_kirmizi": lambda: koltuk(K["kirmizi"]),
    "kanepe": lambda: kanepe(), "kanepe_mor": lambda: kanepe(K["mor"], K["sari"]),
    "kanepe_yesil": lambda: kanepe(hx("23A06A"), K["sari"]), "kanepe_tek": lambda: kanepe(uz=1),
    "sehpa": lambda: sehpa(), "bitki": lambda: bitki(), "bitki_2": lambda: bitki(tur=1),
    "agac": lambda: bitki(True), "bonsai": lambda: bitki(True, 1),
    "kitaplik": lambda: kitaplik("y", 1), "kitaplik_2": lambda: kitaplik("y", 2), "kitaplik_x": lambda: kitaplik("x", 3),
    "dolap": dolap, "sunucu": lambda: sunucu(0), "sunucu_2": lambda: sunucu(1), "yazici": yazici, "su": su,
    "kahve": lambda: tezgah("kahve"), "semaver": lambda: tezgah("semaver"), "otomat": otomat, "cop": cop,
    "kasa": kasa, "toplanti": toplanti, "resepsiyon": resepsiyon, "lab_tezgah": lambda: lab_tezgah(1),
    "lab_tezgah_2": lambda: lab_tezgah(2), "ekran_spot": lambda: ekran(K["yesil"]),
    "ekran_spot_2": lambda: ekran(K["yesil"], 1), "ekran_kal": lambda: ekran(hx("A68BFF")),
    "ekran_kal_2": lambda: ekran(hx("A68BFF"), 1), "ekran_haber": lambda: ekran(K["sari"]),
    "ekran_haber_2": lambda: ekran(K["sari"], 1), "tahta": tahta, "kure": kure, "kupa": kupa, "lamba": lamba,
    "anten": anten, "kutular": lambda: kutular(0), "kutular_2": lambda: kutular(1),
}
# taban boyutu (karo) — çizim ve sıralama bunu kullanır
TABAN = {k: (2, 1) for k in ("masa", "masa_a", "masa_b", "masa_c", "masa_beyaz", "masa_ceviz", "patron_masasi",
                              "kanepe", "kanepe_mor", "kanepe_yesil", "sehpa", "resepsiyon", "lab_tezgah",
                              "lab_tezgah_2", "ekran_spot", "ekran_spot_2", "ekran_kal", "ekran_kal_2",
                              "ekran_haber", "ekran_haber_2", "tahta")}
TABAN["toplanti"] = (2, 2)
ENGELSIZ = {"koltuk", "koltuk_mor", "koltuk_yesil", "koltuk_deri", "koltuk_kirmizi"}
ANIM = {"sunucu": "sunucu_2", "ekran_spot": "ekran_spot_2", "ekran_kal": "ekran_kal_2", "ekran_haber": "ekran_haber_2"}


def bolme(yon: str, kapi=False) -> S:
    """Alçak bölme + cam üst; yon 'x' = sabit gx kenarı (gy boyunca uzanır), 'y' = sabit gy kenarı."""
    s = nesne_tuvali(1, 1, 40)
    t = 0.07
    if yon == "y":
        kutu(s, 0, -t, 1, t, 0, 14, K["bolme"], ust=K["beyaz"])
        yuz_sol(s, 0, 1, t, 2, 3, K["bolme_k"])
        s.poli([(0, t, 14), (1, t, 14), (1, t, 34), (0, t, 34)], K["cam"])
        s.cizgi((0, t, 34), (1, t, 34), K["beyaz"])
        s.cizgi((0.02, t, 15), (0.02, t, 34), acik(K["bolme_k"], 0.3))
        s.cizgi((0.3, t, 31), (0.45, t, 18), (255, 255, 255, 150))
    else:
        kutu(s, -t, 0, t, 1, 0, 14, K["bolme"], ust=K["beyaz"])
        yuz_sag(s, t, 0, 1, 2, 3, K["bolme_k"])
        s.poli([(t, 0, 14), (t, 1, 14), (t, 1, 34), (t, 0, 34)], (160, 205, 240, 110))
        s.cizgi((t, 0, 34), (t, 1, 34), K["beyaz"])
        s.cizgi((t, 0.02, 15), (t, 0.02, 34), acik(K["bolme_k"], 0.3))
        s.cizgi((t, 0.5, 31), (t, 0.65, 18), (255, 255, 255, 150))
    return s


def dikme() -> S:
    s = nesne_tuvali(0.2, 0.2, 40)
    kutu(s, -0.08, -0.08, 0.08, 0.08, 0, 35, K["bolme_k"], ust=K["beyaz"])
    return s


# ======================================================================= insanlar
SAC_STILI = ("kisa", "yan", "uzun", "topuz", "kel", "kivircik", "at_kuyrugu", "kep", "basortu", "dalgali")


def insan(k: dict, gorus: str, poz: str, kare: int) -> S:
    """gorus: 'on' (güneybatıya bakar) | 'arka' (kuzeybatıya bakar); öbür iki yön aynalanır.
    poz: dur | yuru | otur | el | tasi. Çapa: ayak ortası (9, 36)."""
    s = S(20, 40, 10, 37)
    ten, sac = hx(k["ten"]), hx(k["sac"])
    ust, alt = hx(k["ust"]), hx(k["alt"])
    ust2 = hx(k.get("ust2") or k["ust"])
    ayk = hx(k.get("ayakkabi", "2A2420"))
    stil = k.get("sac_stil", "kisa")
    on = gorus == "on"
    otur = poz == "otur"
    bob = 1 if poz == "yuru" and kare in (1, 3) else 0
    adim = [0, 1, 0, -1][kare] if poz == "yuru" else 0
    dy = 5 if otur else 0
    X = 2                                                    # yatay kaydırma (tuval 20 px)
    s.d.ellipse([X + 2, 34, X + 14, 39], fill=K["golge"])
    # bacaklar
    by = 26 - bob
    if not otur:
        if k.get("etek"):
            s.r(X + 4, by - 1, X + 12, by + 3, alt)
            s.r(X + 5, by + 4, X + 6, 33 - max(0, adim) * 2 - bob, ten)
            s.r(X + 10, by + 4, X + 11, 33 - max(0, -adim) * 2 - bob, ten)
        else:
            s.r(X + 4, by, X + 7, 33 - max(0, adim) * 2 - bob, alt)
            s.r(X + 9, by, X + 12, 33 - max(0, -adim) * 2 - bob, koyu(alt, 0.88))
            s.r(X + 8, by, X + 8, by + 2, alt)
        e1, e2 = 34 - max(0, adim) * 2 - bob, 34 - max(0, -adim) * 2 - bob
        s.r(X + 3 if on else X + 4, e1, X + 7, e1 + 1, ayk)
        s.r(X + 9, e2, X + 12 if on else X + 13, e2 + 1, ayk)
    else:
        s.r(X + 4, 30, X + 12, 33, alt)
    # gövde
    tt = 15 + dy - bob
    s.r(X + 3, tt + 1, X + 13, tt + 10, ust)
    s.r(X + 4, tt, X + 12, tt, ust)
    s.r(X + 12, tt + 1, X + 13, tt + 10, koyu(ust, 0.86))
    s.r(X + 3, tt + 1, X + 3, tt + 9, acik(ust, 0.18))
    if not k.get("etek") and not otur:
        s.r(X + 4, tt + 10, X + 12, tt + 10, koyu(alt, 0.75))
    if on:
        s.r(X + 6, tt, X + 10, tt + 1, ust2)
        s.r(X + 7, tt + 2, X + 9, tt + 2, ust2)
        if k.get("kravat"):
            kr = hx(k["kravat"])
            s.r(X + 8, tt + 1, X + 8, tt + 8, kr)
            s.r(X + 7, tt + 1, X + 9, tt + 1, kr)
    # kollar
    kol, kol_k = koyu(ust, 0.93), koyu(ust, 0.8)
    if poz == "el":
        s.r(X + 1, tt + 1, X + 2, tt + 8, kol)
        s.r(X + 1, tt + 9, X + 2, tt + 9, ten)
        s.r(X + 14, tt - 6, X + 15, tt + 2, kol_k)
        s.r(X + 14, tt - 8, X + 15, tt - 7, ten)
    elif poz == "tasi":
        s.r(X + 2, tt + 2, X + 4, tt + 6, kol)
        s.r(X + 12, tt + 2, X + 14, tt + 6, kol_k)
        s.d.ellipse([X + 1, tt + 4, X + 15, tt + 8], fill=K["metal"])
        for dx in (4, 9):
            s.r(X + dx, tt + 2, X + dx + 2, tt + 5, hx("F8E2E2"))
            s.r(X + dx, tt + 3, X + dx + 2, tt + 4, hx("C0392B"))
    elif otur and on:
        a = kare % 2
        s.r(X + 2, tt + 2, X + 3, tt + 7, kol)
        s.r(X + 13, tt + 2, X + 14, tt + 7, kol_k)
        s.r(X + 4, tt + 8 - a, X + 5, tt + 8 - a, ten)
        s.r(X + 11, tt + 7 + a, X + 12, tt + 7 + a, ten)
    else:
        sal = adim
        s.r(X + 1, tt + 1, X + 2, tt + 8 + sal, kol)
        s.r(X + 1, tt + 9 + sal, X + 2, tt + 9 + sal, ten)
        s.r(X + 14, tt + 1, X + 15, tt + 8 - sal, kol_k)
        s.r(X + 14, tt + 9 - sal, X + 15, tt + 9 - sal, ten)
    # baş
    hy = tt - 10
    s.r(X + 8, tt - 1, X + 9, tt - 1, koyu(ten, 0.85))
    s.r(X + 4, hy, X + 12, hy + 8, ten)
    for x, y in ((4, hy), (12, hy), (4, hy + 8), (12, hy + 8)):
        s.im.putpixel((X + x, y), (0, 0, 0, 0))
    s.r(X + 12, hy + 1, X + 12, hy + 7, koyu(ten, 0.9))
    s.r(X + 3, hy + 4, X + 3, hy + 5, ten)
    s.r(X + 13, hy + 4, X + 13, hy + 5, koyu(ten, 0.9))
    goz = hx("2A2240")
    if on:
        s.n(X + 6, hy + 5, goz)
        s.n(X + 9, hy + 5, goz)
        s.r(X + 7, hy + 7, X + 8, hy + 7, koyu(ten, 0.78))
        s.n(X + 10, hy + 6, acik(hx("F07AA8"), 0.45))
        if k.get("gozluk"):
            for gx in (5, 8):
                s.r(X + gx, hy + 4, X + gx + 2, hy + 4, goz)
                s.r(X + gx, hy + 6, X + gx + 2, hy + 6, goz)
                s.n(X + gx, hy + 5, goz)
                s.n(X + gx + 2, hy + 5, goz)
        if k.get("sakal"):
            s.r(X + 4, hy + 6, X + 12, hy + 8, sac)
            s.r(X + 7, hy + 7, X + 8, hy + 7, koyu(ten, 0.7))
        if k.get("biyik"):
            s.r(X + 6, hy + 6, X + 10, hy + 6, sac)
        if k.get("puro"):
            s.r(X + 9, hy + 7, X + 12, hy + 7, hx("7A4A2A"))
            s.n(X + 13, hy + 7, hx("FF6B2A"))
    _sac(s, X, hy, stil, sac, on, ten)
    if k.get("kulaklik"):
        s.r(X + 3, hy - 2, X + 13, hy - 2, K["koyu"])
        s.r(X + 2, hy + 3, X + 3, hy + 6, K["koyu"])
        s.r(X + 13, hy + 3, X + 14, hy + 6, K["koyu"])
    if poz == "yuru" and k.get("paspas"):
        s.r(X + 15, tt - 2, X + 15, tt + 16, hx("B58A5A"))
        s.r(X + 13, tt + 16, X + 17, tt + 18, hx("D8D8E8"))
    if poz in ("yuru", "dur") and k.get("fener") and on:
        s.r(X + 14, tt + 8, X + 16, tt + 10, K["koyu"])
        s.n(X + 17, tt + 9, hx("FFF2A8"))
    out = S(20, 40, 10, 37)
    out.im = kontur(s.im)
    return out


def _sac(s: S, X: int, hy: int, stil: str, c, on: bool, ten):
    r = s.r
    if stil == "basortu":
        r(X + 3, hy - 1, X + 13, hy + 10, c)
        r(X + 4, hy - 2, X + 12, hy - 2, c)
        if on:
            r(X + 5, hy + 3, X + 11, hy + 8, ten)
            s.n(X + 6, hy + 5, hx("2A2240"))
            s.n(X + 9, hy + 5, hx("2A2240"))
            r(X + 7, hy + 7, X + 8, hy + 7, koyu(ten, 0.78))
        r(X + 12, hy, X + 13, hy + 10, koyu(c, 0.85))
        return
    if not on:                                           # arkadan: başın tamamı saç
        if stil == "kel":
            r(X + 4, hy + 4, X + 12, hy + 7, c)
            r(X + 6, hy + 1, X + 8, hy + 2, acik(ten, 0.25))
            return
        r(X + 4, hy - 1, X + 12, hy + 7, c)
        r(X + 3, hy + 1, X + 13, hy + 6, c)
        if stil in ("uzun", "dalgali", "at_kuyrugu"):
            r(X + 3, hy + 6, X + 13, hy + (12 if stil != "at_kuyrugu" else 8), c)
            if stil == "at_kuyrugu":
                r(X + 7, hy + 8, X + 9, hy + 14, c)
        if stil == "topuz":
            r(X + 6, hy - 4, X + 10, hy - 1, c)
        if stil == "kep":
            r(X + 3, hy - 2, X + 13, hy + 1, hx("D63A2A"))
        r(X + 12, hy, X + 13, hy + 6, koyu(c, 0.82))
        return
    if stil == "kel":
        r(X + 3, hy + 2, X + 4, hy + 4, c)
        r(X + 12, hy + 2, X + 13, hy + 4, c)
        r(X + 6, hy + 1, X + 8, hy + 1, acik(ten, 0.3))
        return
    if stil == "kep":
        kp = hx("D63A2A")
        r(X + 4, hy - 2, X + 12, hy + 1, kp)
        r(X + 2, hy + 2, X + 9, hy + 2, koyu(kp, 0.8))
        r(X + 11, hy + 2, X + 13, hy + 4, c)
        return
    r(X + 4, hy - 1, X + 12, hy + 2, c)
    r(X + 5, hy - 2, X + 11, hy - 2, c)
    r(X + 3, hy + 1, X + 4, hy + 4, c)
    r(X + 12, hy + 1, X + 13, hy + 4, koyu(c, 0.85))
    if stil == "yan":
        r(X + 4, hy + 3, X + 7, hy + 3, c)
    if stil == "kivircik":
        for x in range(3, 14, 2):
            s.n(X + x, hy - 2, c)
        r(X + 3, hy - 1, X + 13, hy + 1, c)
    if stil in ("uzun", "dalgali"):
        r(X + 3, hy + 2, X + 4, hy + 11, c)
        r(X + 12, hy + 2, X + 13, hy + 11, koyu(c, 0.85))
        if stil == "dalgali":
            for y in range(hy + 4, hy + 12, 3):
                s.n(X + 2, y, c)
                s.n(X + 14, y + 1, koyu(c, 0.85))
    if stil == "topuz":
        r(X + 6, hy - 5, X + 10, hy - 2, c)
    if stil == "at_kuyrugu":
        r(X + 13, hy + 2, X + 15, hy + 9, koyu(c, 0.9))
    r(X + 5, hy - 1, X + 7, hy - 1, acik(c, 0.25))        # parlama


KARELER = [("on", "dur", 0), ("on", "yuru", 0), ("on", "yuru", 1), ("on", "yuru", 2), ("on", "yuru", 3),
           ("on", "otur", 0), ("on", "otur", 1), ("on", "el", 0), ("on", "tasi", 0),
           ("arka", "dur", 0), ("arka", "yuru", 0), ("arka", "yuru", 1), ("arka", "yuru", 2), ("arka", "yuru", 3),
           ("arka", "tasi", 0)]


def kare_adi(g, p, k):
    return f"{g}_{p}{k if p in ('yuru', 'otur') else ''}"


# ======================================================================= kat planı
# kod, ad, x0, y0, x1, y1 (dahil), zemin, kapı (bölme kenarında boş bırakılan karo: (gx, gy kenarı))
ODALAR = [
    ("makam", "Makam", 0, 0, 7, 7, "parke_koyu"),
    ("sekreterlik", "Sekreterlik", 8, 0, 12, 7, "lav"),
    ("finans", "Finans · Cüzdanlar", 13, 0, 19, 7, "nane"),
    ("denetim", "Denetim", 20, 0, 25, 7, "gri"),
    ("haberlesme", "Haberleşme", 26, 0, 32, 7, "turkuaz"),
    ("arsiv", "Arşiv", 33, 0, 39, 7, "parke"),
    ("koridor", "Koridor", 0, 8, 39, 10, "lav_buyuk"),
    ("spot_oda", "Spot Trader Odası", 0, 11, 10, 29, "nane"),
    ("spot_masa", "Spot Masası", 11, 11, 15, 29, "mavi_hali"),
    ("lab_spot", "Spot Lab", 16, 11, 19, 29, "beyaz"),
    ("lab_kaldirac", "Kaldıraç Lab", 20, 11, 23, 29, "beyaz"),
    ("kaldirac_masa", "Kaldıraç Masası", 24, 11, 28, 29, "mor_hali"),
    ("kaldirac_oda", "Kaldıraç Trader Odası", 29, 11, 39, 29, "lila"),
]
UST_KAPI = {"makam": 5, "sekreterlik": 10, "finans": 16, "denetim": 23, "haberlesme": 29, "arsiv": 36}
ALT_KAPI = {"spot_oda": 5, "spot_masa": 13, "lab_spot": 18, "lab_kaldirac": 21, "kaldirac_masa": 26, "kaldirac_oda": 34}
ZEMIN = {   # dolgu, ızgara çizgisi
    "lav": (hx("DCDDF5"), hx("C8CAEC")), "lav_buyuk": (hx("D6D7F2"), hx("C1C3E8")), "beyaz": (hx("F5F6FB"), hx("DCE0EE")),
    "nane": (hx("D9F2E8"), hx("BFE5D6")), "lila": (hx("E7DEF8"), hx("D2C6EF")), "gri": (hx("E0E3EA"), hx("C9CDD8")),
    "turkuaz": (hx("C9EEEC"), hx("A9DFDB")), "mavi_hali": (hx("6E93EC"), hx("5F84E0")), "mor_hali": (hx("9B83E6"), hx("8B72DB")),
    "parke": (hx("EDBE7E"), hx("D9A562")), "parke_koyu": (hx("CF925A"), hx("B57A45")),
}


def koltuklar() -> dict[str, list]:
    """Trader odaları: 20'şer masa — 4 sütun (2 karo masa) × 5 sıra; koltuk masanın arkasında (gy−1), yüz güneybatı."""
    out = {}
    for oda, x0 in (("spot_oda", 0), ("kaldirac_oda", 29)):
        k = []
        for sira in range(5):
            for sx in (1, 3, 6, 8):
                k.append([x0 + sx, 12 + sira * 3])
        out[oda] = k
    return out


def _personel() -> list[dict]:
    """kod, ad, unvan, oda, koltuk (gx, gy karo), vardiya, görünüm. Masa koltuğun bir karo önünde (gy+1)."""
    P = []

    def ek(kod, ad, unvan, oda, kx, ky, vardiya, **g):
        P.append({"kod": kod, "ad": ad, "unvan": unvan, "oda": oda, "koltuk": [kx, ky], "vardiya": vardiya, "gorunum": g})
    ek("patron", "Etre", "Patron", "makam", 3, 2, "gunduz", ten="D9A27A", sac="1E1A18", sac_stil="yan",
       ust="20232B", ust2="E9EEF5", kravat="9B2335", alt="20232B", puro=True)
    ek("sekreter", "Selin", "Sekreter", "sekreterlik", 9, 3, "gunduz", ten="F0C7A4", sac="E8C46A", sac_stil="uzun",
       ust="E2493B", alt="2A2F3A", etek=True)
    ek("finans", "Murat Bey", "Finans Müdürü", "finans", 15, 1, "gunduz", ten="D8A47F", sac="6B6B6B", sac_stil="kel",
       ust="5D6470", ust2="E9EEF5", kravat="2D3F66", alt="3A3F4A", gozluk=True, biyik=True)
    ek("risk", "Volkan", "Risk Müdürü", "finans", 17, 4, "gunduz", ten="C68E66", sac="2A1F1A", sac_stil="kisa",
       ust="22324F", ust2="E9EEF5", alt="22324F", sakal=True)
    ek("finans_memur", "Ayşe", "Muhasebe", "finans", 13, 4, "gunduz", ten="E7B892", sac="4A2C1E", sac_stil="topuz",
       ust="2EB872", alt="2A2F3A", gozluk=True, etek=True)
    ek("denetci", "Hakan Bey", "Denetçi", "denetim", 22, 3, "gunduz", ten="CF9A72", sac="3A2A22", sac_stil="kisa",
       ust="8A5A35", ust2="E9EEF5", alt="4A3A2E", biyik=True, gozluk=True)
    ek("bilgi_islem", "Tolga", "Bilgi İşlem", "denetim", 20, 5, "aksam", ten="E2B08A", sac="1E1A18", sac_stil="kivircik",
       ust="2B2F36", alt="2A3550", kulaklik=True)
    ek("haberci", "Ece", "Haber Şefi", "haberlesme", 28, 2, "gunduz", ten="EBBE98", sac="7A3B22", sac_stil="dalgali",
       ust="1FB8B2", alt="2A2F3A", etek=True)
    ek("muhabir1", "Arda", "Muhabir", "haberlesme", 26, 5, "gunduz", ten="D49F78", sac="2A1F1A", sac_stil="kep",
       ust="F59A3B", alt="34405A")
    ek("muhabir2", "Derya", "Muhabir", "haberlesme", 30, 5, "aksam", ten="F0C7A4", sac="1E1A18", sac_stil="at_kuyrugu",
       ust="7B5CE0", alt="2A2F3A")
    ek("arsivci", "Kemal Usta", "Arşivci", "arsiv", 36, 3, "gunduz", ten="D9A27A", sac="C9C9C9", sac_stil="kisa",
       ust="9A6A40", ust2="E9EEF5", alt="4A3F35", gozluk=True)
    ek("gozcu", "Nuriye Teyze", "Gözcü", "koridor", 18, 8, "gunduz", ten="E2AE88", sac="B4507A", sac_stil="basortu",
       ust="C04A6A", alt="4A3A4F", etek=True)
    ek("resepsiyon", "Melis", "Resepsiyon", "koridor", 37, 8, "gunduz", ten="F0C7A4", sac="2A1F1A", sac_stil="uzun",
       ust="3B6CE6", alt="2A2F3A", etek=True)
    ek("cayci", "Hasan Usta", "Çaycı", "koridor", 12, 9, "gunduz", ten="C68E66", sac="4A4A4A", sac_stil="kisa",
       ust="FAFBFF", ust2="B33A3A", alt="2A2F3A", biyik=True, tepsi=True)
    ek("temizlik", "Fadime Abla", "Temizlik", "koridor", 3, 9, "aksam", ten="E2AE88", sac="3A7BD5", sac_stil="basortu",
       ust="3F8FD5", alt="34405A", paspas=True, etek=True)
    ek("guvenlik", "Rıza", "Güvenlik", "koridor", 37, 8, "gece", ten="B98060", sac="1E1A18", sac_stil="kisa",
       ust="1E2430", alt="1E2430", fener=True)
    ek("spot_masa", "Kaan", "Spot İşlem Şefi", "spot_masa", 12, 13, "gunduz", ten="E2B08A", sac="2A1F1A", sac_stil="kisa",
       ust="0E9F7E", alt="2A2F3A", kulaklik=True)
    ek("spot_analist1", "Zeynep", "Spot Analist", "spot_masa", 11, 17, "gunduz", ten="F0C7A4", sac="5A2F1E",
       sac_stil="at_kuyrugu", ust="2CC6A8", alt="34405A", gozluk=True)
    ek("spot_aksam", "Burak", "Akşam İşlemcisi", "spot_masa", 13, 21, "aksam", ten="D49F78", sac="1E1A18",
       sac_stil="kep", ust="2B5F78", alt="2A2F3A", kulaklik=True)
    ek("spot_gece", "Sinan", "Gece Nöbetçisi", "spot_masa", 12, 13, "gece", ten="C68E66", sac="2A1F1A",
       sac_stil="kivircik", ust="27303D", alt="2A2F3A", kulaklik=True)
    ek("kaldirac_masa", "Deniz", "Kaldıraç İşlem Şefi", "kaldirac_masa", 25, 13, "gunduz", ten="EBBE98", sac="1E1A18",
       sac_stil="yan", ust="6C47DA", ust2="E9EEF5", alt="2A2F3A")
    ek("kal_analist1", "Elif", "Kaldıraç Analist", "kaldirac_masa", 24, 17, "gunduz", ten="F0C7A4", sac="C98D2C",
       sac_stil="dalgali", ust="9B83E6", alt="34405A", etek=True)
    ek("kal_aksam", "Ozan", "Akşam İşlemcisi", "kaldirac_masa", 26, 21, "aksam", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="4A3F72", alt="2A2F3A", sakal=True)
    ek("kal_gece", "Ilgaz", "Gece Nöbetçisi", "kaldirac_masa", 25, 13, "gece", ten="E2B08A", sac="1E1A18",
       sac_stil="uzun", ust="2E2850", alt="2A2F3A", kulaklik=True)
    ek("lab_spot", "Dr. Aylin", "Spot Lab Müdürü", "lab_spot", 16, 13, "gunduz", ten="F0C7A4", sac="2A1F1A",
       sac_stil="at_kuyrugu", ust="FAFBFF", ust2="2CC6A8", alt="2A2F3A", gozluk=True)
    ek("lab_kaldirac", "Dr. Emre", "Kaldıraç Lab Müdürü", "lab_kaldirac", 20, 13, "gunduz", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="FAFBFF", ust2="8E7CF2", alt="2A2F3A", sakal=True)
    asist = [("lab_spot", 16, 17), ("lab_spot", 18, 19), ("lab_spot", 16, 22), ("lab_spot", 18, 24),
             ("lab_kaldirac", 20, 17), ("lab_kaldirac", 22, 19), ("lab_kaldirac", 20, 22), ("lab_kaldirac", 22, 24)]
    r = random.Random(42)
    for i, (oda, x, y) in enumerate(asist):
        ek(f"asistan{i+1}", r.choice(["Mert", "Ceren", "Bora", "Nil", "Onur", "Pelin", "Kerem", "İpek"]),
           "Lab Asistanı", oda, x, y, "aksam" if i % 4 == 3 else "gunduz",
           ten=r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66"]), sac=r.choice(["1E1A18", "4A2C1E", "7A3B22", "C98D2C"]),
           sac_stil=r.choice(["kisa", "uzun", "topuz", "yan", "kivircik"]), ust="FAFBFF",
           ust2="2CC6A8" if oda == "lab_spot" else "8E7CF2", alt="34405A", gozluk=r.random() < 0.4)
    return P


AYAKTA = {"cayci", "temizlik", "guvenlik"}       # masasız roller (koltuk = durduğu yer)


def trader_gorunum(taraf: str, i: int) -> dict:
    r = random.Random(f"{taraf}{i}")
    ten = r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66", "A8714E", "EBBE98"])
    sac = r.choice(["1E1A18", "2A1F1A", "4A2C1E", "7A3B22", "C98D2C", "E8C46A", "6B6B6B"])
    if taraf == "spot":
        return {"ten": ten, "sac": sac, "sac_stil": r.choice(["kisa", "kep", "kivircik", "uzun", "yan", "dalgali", "at_kuyrugu"]),
                "ust": r.choice(["2CC6A8", "F59A3B", "3B6CE6", "E2493B", "2B2F36", "6BB82E", "F6CB45", "B04A9A"]),
                "alt": r.choice(["34405A", "2A2F3A", "4A3F35"]), "kulaklik": r.random() < 0.4, "gozluk": r.random() < 0.2}
    return {"ten": ten, "sac": sac, "sac_stil": r.choice(["kisa", "yan", "uzun", "topuz", "kel", "dalgali"]),
            "ust": r.choice(["E9EEF5", "D6E4F0", "F2E6E6", "DDE8DA"]), "ust2": r.choice(["2D3F66", "6B2F3A", "3A3F4A"]),
            "kravat": r.choice(["2D3F66", "9B2335", "4A3F72", None]) or None, "alt": r.choice(["2A2F3A", "3A3F4A", "22324F"]),
            "gozluk": r.random() < 0.3, "sakal": r.random() < 0.2}


def plan() -> dict:
    nes: list[list] = []                         # [sprite, u0, v0, u1, v1, engel]

    def m(ad, x, y, engel=None):
        a, b = TABAN.get(ad, (1, 1))
        nes.append([ad, x, y, x + a, y + b, (ad not in ENGELSIZ) if engel is None else engel])

    def oturak(ad_masa, ad_koltuk, kx, ky):     # koltuk (kx, ky) + önünde masa
        m(ad_koltuk, kx, ky)
        m(ad_masa, kx, ky + 1)
    # ---- Makam
    m("kitaplik", 0, 0); m("kitaplik_2", 1, 0); m("kure", 2, 0); m("kasa", 7, 0); m("kupa", 6, 0)
    oturak("patron_masasi", "koltuk_deri", 3, 2)
    m("toplanti", 1, 5); m("koltuk_kirmizi", 1, 4); m("koltuk_kirmizi", 2, 4)
    m("kanepe", 5, 6); m("agac", 7, 6); m("bitki", 0, 7); m("lamba", 7, 3)
    # ---- Sekreterlik
    m("dolap", 8, 0); m("dolap", 12, 0); m("yazici", 12, 3); m("bitki_2", 8, 6); m("kutular", 11, 6)
    oturak("masa_b", "koltuk", 9, 3)
    # ---- Finans
    m("kasa", 19, 0); m("tahta", 13, 0); m("agac", 19, 7); m("su", 13, 7)
    oturak("masa_a", "koltuk_yesil", 15, 1)
    oturak("masa_c", "koltuk_yesil", 13, 4)
    oturak("masa_b", "koltuk_yesil", 17, 4)
    # ---- Denetim
    m("sunucu", 20, 0); m("sunucu", 21, 0); m("sunucu", 25, 0); m("dolap", 25, 3); m("bitki", 25, 7)
    oturak("masa_a", "koltuk", 22, 3)
    oturak("masa_c", "koltuk", 20, 5)
    # ---- Haberleşme
    m("ekran_haber", 30, 0); m("anten", 32, 0); m("bitki_2", 26, 0)
    oturak("masa", "koltuk", 28, 2)
    oturak("masa_b", "koltuk", 26, 5)
    oturak("masa_a", "koltuk", 30, 5)
    m("bitki", 32, 7)
    # ---- Arşiv
    for i in range(5):
        m("kitaplik" if i % 2 else "kitaplik_2", 33 + i, 0)
    oturak("masa_ceviz", "koltuk", 36, 3)
    m("kutular", 33, 5); m("kutular_2", 33, 6); m("kutular", 34, 6); m("dolap", 39, 2); m("lamba", 39, 6)
    # ---- Koridor (gy 8–10)
    m("resepsiyon", 37, 9); m("koltuk", 37, 8)
    m("masa_b", 18, 9); m("koltuk_kirmizi", 18, 8)
    m("kahve", 8, 8); m("semaver", 9, 8); m("su", 13, 8)
    m("otomat", 24, 8); m("kanepe", 30, 10); m("bitki", 29, 10); m("bitki_2", 32, 10)
    m("agac", 0, 10); m("bitki", 7, 8); m("cop", 21, 8); m("yazici", 33, 8); m("kanepe_tek", 3, 10)
    # ---- trader odaları
    for oda, liste in koltuklar().items():
        kal = oda == "kaldirac_oda"
        for i, (kx, ky) in enumerate(liste):
            oturak(["masa", "masa_a", "masa_b", "masa_c"][(i * 7) % 4], "koltuk_mor" if kal else "koltuk", kx, ky)
        x0 = 0 if not kal else 29
        m("ekran_kal" if kal else "ekran_spot", x0 + 3, 27)
        m("kanepe_mor" if kal else "kanepe", x0 + 6, 27)
        m("sehpa", x0 + 6, 28)
        m("agac", x0, 28); m("bonsai", x0 + 10, 28); m("su", x0 + 10, 25); m("bitki_2", x0 + 9, 27)
        m("yazici", x0 + 10, 12)
    # ---- Spot Masası (11–15)
    m("ekran_spot", 14, 11)
    oturak("masa", "koltuk", 12, 13)
    oturak("masa_a", "koltuk", 11, 17)
    oturak("masa_c", "koltuk", 13, 21)
    m("tahta", 11, 25); m("bitki", 15, 28); m("kahve", 11, 28); m("dolap", 15, 16)
    # ---- Kaldıraç Masası (24–28)
    m("ekran_kal", 27, 11)
    oturak("masa", "koltuk_mor", 25, 13)
    oturak("masa_b", "koltuk_mor", 24, 17)
    oturak("masa_a", "koltuk_mor", 26, 21)
    m("tahta", 25, 25); m("bitki_2", 28, 28); m("kahve", 24, 28); m("dolap", 28, 16)
    # ---- Laboratuvarlar
    for x0, oda in ((16, "lab_spot"), (20, "lab_kaldirac")):
        oturak("masa_beyaz", "koltuk_yesil" if oda == "lab_spot" else "koltuk_mor", x0, 13)
        oturak("lab_tezgah", "koltuk", x0, 17)
        oturak("lab_tezgah_2", "koltuk", x0 + 2, 19)
        oturak("lab_tezgah_2", "koltuk", x0, 22)
        oturak("lab_tezgah", "koltuk", x0 + 2, 24)
        m("sunucu", x0 + 3, 11); m("sunucu", x0 + 3, 13); m("bitki", x0, 28); m("dolap", x0 + 3, 28)
    # ---- ızgara
    yurur = [[1] * W for _ in range(H)]
    for ad, u0, v0, u1, v1, engel in nes:
        if engel:
            for y in range(v0, v1):
                for x in range(u0, u1):
                    yurur[y][x] = 0
    # bölmeler: kenar listesi [yon, k, i] -> 'y' kenarı gy=k, karo gx=i ; 'x' kenarı gx=k, karo gy=i
    kenar = []
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        if kod == "koridor":
            continue
        if y1 == 7:                                       # üst oda: alt kenar gy=8
            for x in range(x0, x1 + 1):
                if x != UST_KAPI[kod]:
                    kenar.append(["y", 8, x])
        else:                                             # alt oda: üst kenar gy=11
            for x in range(x0, x1 + 1):
                if x != ALT_KAPI[kod]:
                    kenar.append(["y", 11, x])
        if x0 > 0:                                        # sol komşuyla arası
            for y in range(y0, y1 + 1):
                kenar.append(["x", x0, y])
    personel = _personel()
    # bağlantı denetimi: her koltuk girişe ulaşmalı
    gecis = _gecis(yurur, kenar)
    giris = (39, 9)
    erisim = _bfs(yurur, gecis, giris)
    hedefler = [tuple(p["koltuk"]) for p in personel] + [tuple(k) for v in koltuklar().values() for k in v]
    kopuk = [h for h in hedefler if h not in erisim]
    assert not kopuk, f"ulaşılamayan koltuk: {kopuk}"
    noktalar = {"cikis": [39, 9], "cay": [9, 9], "kahve": [8, 9], "su": [13, 9], "asansor": [0, 9],
                "bekleme": [31, 9], "wc": [1, 8], "otomat": [24, 9], "pencere_makam": [1, 2],
                "toplanti": [[1, 4], [2, 4], [3, 5]]}
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        en = min(((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) in erisim),
                 key=lambda p: abs(p[0] - cx) + abs(p[1] - cy))
        noktalar[f"oda_{kod}"] = list(en)
    return {"w": W, "h": H, "tw": TW, "th": TH, "duvar": DUVAR, "ox": OX, "oy": OY, "gen": GEN, "yuk": YUK,
            "odalar": [{"kod": k, "ad": a, "x0": x0, "y0": y0, "x1": x1, "y1": y1} for k, a, x0, y0, x1, y1, _ in ODALAR],
            "nesne": nes, "kenar": kenar, "yurur": yurur, "gecis": gecis, "personel": personel, "koltuk": koltuklar(),
            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM}


def _gecis(yurur, kenar) -> list[list[int]]:
    """Karo başına geçiş maskesi: bit0 sağ(+gx) · bit1 sol(−gx) · bit2 alt(+gy) · bit3 üst(−gy) kapalı."""
    g = [[0] * W for _ in range(H)]
    for yon, k, i in kenar:
        if yon == "y":                 # gy=k kenarı, karo gx=i: (i,k-1) ile (i,k) arası
            if k - 1 >= 0:
                g[k - 1][i] |= 4
            if k < H:
                g[k][i] |= 8
        else:                          # gx=k kenarı, karo gy=i: (k-1,i) ile (k,i) arası
            if k - 1 >= 0:
                g[i][k - 1] |= 1
            if k < W:
                g[i][k] |= 2
    return g


def _bfs(yurur, gecis, bas):
    gor = {bas}
    q = [bas]
    for x, y in q:
        for dx, dy, bit in ((1, 0, 1), (-1, 0, 2), (0, 1, 4), (0, -1, 8)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and yurur[ny][nx] and not gecis[y][x] & bit and (nx, ny) not in gor:
                gor.add((nx, ny))
                q.append((nx, ny))
    return gor


# ======================================================================= statik zemin (zemin + arka duvarlar)
def _Pz(u, v, z=0):
    return (round(OX + (u - v) * 16), round(OY + (u + v) * 8 - z))


def zemin_ciz(p: dict, vakit: str) -> Image.Image:
    im = Image.new("RGBA", (GEN, YUK), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def poli(nok, renk):
        d.polygon([_Pz(*n) for n in nok], fill=renk)

    def cizgi(a, b, renk):
        d.line([_Pz(*a), _Pz(*b)], fill=renk)
    # ön kenar dilimleri (kesit tabanı)
    poli([(0, H, 0), (W, H, 0), (W, H, -KENAR), (0, H, -KENAR)], hx("A7ABD6"))
    poli([(W, 0, 0), (W, H, 0), (W, H, -KENAR), (W, 0, -KENAR)], hx("8C90C2"))
    poli([(0, H, -KENAR + 3), (W, H, -KENAR + 3), (W, H, -KENAR), (0, H, -KENAR)], hx("8C90C2"))
    # zemin karoları
    tur = {}
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                tur[(x, y)] = z
    r = random.Random(5)
    for (x, y), z in tur.items():
        dolgu, cz = ZEMIN[z]
        poli([(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)], dolgu)
    for (x, y), z in tur.items():
        dolgu, cz = ZEMIN[z]
        if z.startswith("parke"):
            for f in (0.25, 0.5, 0.75):
                cizgi((x, y + f), (x + 1, y + f), cz)
            cizgi((x + r.choice((0.3, 0.6)), y), (x + r.choice((0.3, 0.6)), y + 0.25), cz)
            cizgi((x, y), (x + 1, y), koyu(cz, 0.95))
        elif z.endswith("hali"):
            if (x + y) % 2 == 0:
                d.point(_Pz(x + 0.5, y + 0.5), fill=acik(dolgu, 0.2))
        elif z == "lav_buyuk":
            if x % 2 == 0:
                cizgi((x, y), (x, y + 1), cz)
            cizgi((x, y), (x + 1, y), cz)
        else:
            cizgi((x, y), (x + 1, y), cz)
            cizgi((x, y), (x, y + 1), cz)
    # halılar (zemin süsü)
    for u0, v0, u1, v1, c in ((1, 4, 4, 8, hx("2FB36B")), (5, 5, 7.8, 8, hx("3B6CE6")), (2.5, 2, 5.5, 3.6, hx("D24B3E")),
                              (28.5, 9, 33.5, 11, hx("8B4FD1")), (5, 24.5, 10, 28.5, hx("2FB36B")),
                              (34, 24.5, 39, 28.5, hx("8B4FD1")), (14, 2, 19, 7.8, hx("17B3B0"))):
        poli([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], c)
        poli([(u0 + .25, v0 + .25), (u1 - .25, v0 + .25), (u1 - .25, v1 - .25), (u0 + .25, v1 - .25)], acik(c, 0.18))
        cizgi((u0 + .25, v0 + .25), (u1 - .25, v0 + .25), koyu(c, 0.9))
    # nesne gölgeleri
    for ad, u0, v0, u1, v1, engel in p["nesne"]:
        if ad.startswith("koltuk"):
            continue
        poli([(u0 + .15, v0 + .2), (u1 + .12, v0 + .2), (u1 + .12, v1 + .14), (u0 + .15, v1 + .14)], K["golge"])
    # arka duvarlar: gy=0 (ekranda sağa iner, yüz güneybatıya) ve gx=0 (sola iner, yüz güneydoğuya)
    poli([(0, 0, 0), (W, 0, 0), (W, 0, DUVAR), (0, 0, DUVAR)], K["duvar_a"])
    poli([(0, 0, 0), (0, H, 0), (0, H, DUVAR), (0, 0, DUVAR)], K["duvar_b"])
    poli([(0, 0, 0), (W, 0, 0), (W, 0, 5), (0, 0, 5)], K["supurge"])
    poli([(0, 0, 0), (0, H, 0), (0, H, 5), (0, 0, 5)], koyu(K["supurge"], 0.88))
    t = 0.3                                                   # duvar kalınlığı (üst kapak)
    poli([(-t, -t, DUVAR), (W, -t, DUVAR), (W, 0, DUVAR), (0, 0, DUVAR), (0, H, DUVAR), (-t, H, DUVAR)], K["duvar_kapak"])
    poli([(W, -t, DUVAR), (W, 0, DUVAR), (W, 0, -KENAR), (W, -t, -KENAR)], hx("8C90C2"))
    poli([(-t, H, DUVAR), (0, H, DUVAR), (0, H, -KENAR), (-t, H, -KENAR)], hx("A7ABD6"))
    cizgi((0, 0, DUVAR), (W, 0, DUVAR), hx("D9D3BE"))
    cizgi((0, 0, DUVAR), (0, H, DUVAR), hx("C9C2AA"))
    cizgi((0, 0, 0), (0, 0, DUVAR), hx("CFC8B2"))
    # pencereler
    cam = {"gun": [hx("8FE3FF"), hx("C8F3FF"), hx("FFFFFF")], "aksam": [hx("F49A6C"), hx("B67BD6"), hx("FFD1A8")],
           "gece": [hx("1C2556"), hx("2A3570"), hx("FFE38A")]}[vakit]

    def pencere_y(u0, u1):                                    # gy=0 duvarına
        poli([(u0, 0, 16), (u1, 0, 16), (u1, 0, 44), (u0, 0, 44)], K["beyaz"])
        poli([(u0 + .1, 0, 18), (u1 - .1, 0, 18), (u1 - .1, 0, 42), (u0 + .1, 0, 42)], cam[0])
        poli([(u0 + .1, 0, 30), (u1 - .1, 0, 30), (u1 - .1, 0, 42), (u0 + .1, 0, 42)], cam[1])
        for z in range(42, 31, -2):                           # jaluzi
            cizgi((u0 + .1, 0, z), (u1 - .1, 0, z), hx("6FA9D6") if vakit == "gun" else koyu(cam[1], 0.8))
        if vakit == "gece":
            rr = random.Random(int(u0 * 10))
            for _ in range(5):
                d.point(_Pz(u0 + .15 + rr.random() * (u1 - u0 - .3), 0, 19 + rr.random() * 8), fill=cam[2])
        else:
            cizgi((u0 + .3, 0, 20), (u0 + .55, 0, 29), cam[2])
            cizgi((u0 + .45, 0, 20), (u0 + .7, 0, 29), cam[2])
        cizgi((u0, 0, 16), (u1, 0, 16), hx("B9C2DA"))

    def pencere_x(v0, v1):                                    # gx=0 duvarına
        poli([(0, v0, 16), (0, v1, 16), (0, v1, 44), (0, v0, 44)], hx("EEF1F8"))
        poli([(0, v0 + .1, 18), (0, v1 - .1, 18), (0, v1 - .1, 42), (0, v0 + .1, 42)], koyu(cam[0], 0.93))
        poli([(0, v0 + .1, 30), (0, v1 - .1, 30), (0, v1 - .1, 42), (0, v0 + .1, 42)], koyu(cam[1], 0.93))
        for z in range(42, 31, -2):
            cizgi((0, v0 + .1, z), (0, v1 - .1, z), hx("5F97C4") if vakit == "gun" else koyu(cam[1], 0.75))
        if vakit == "gece":
            rr = random.Random(int(v0 * 10) + 99)
            for _ in range(5):
                d.point(_Pz(0, v0 + .15 + rr.random() * (v1 - v0 - .3), 19 + rr.random() * 8), fill=cam[2])
        else:
            cizgi((0, v0 + .3, 20), (0, v0 + .55, 29), cam[2])
        cizgi((0, v0, 16), (0, v1, 16), hx("A9B2CA"))
    for u0, u1 in ((3.4, 5.6), (8.6, 10.4), (13.4, 15.0), (16.6, 18.2), (22.4, 24.6), (27.0, 29.4), (33.5, 35.6), (37.3, 39.4)):
        pencere_y(u0, u1)
    for v0, v1 in ((2.6, 4.4), (5.2, 7.0), (12.5, 14.6), (16.0, 18.1), (19.5, 21.6), (23.0, 25.1), (26.5, 28.6)):
        pencere_x(v0, v1)
    # asansör (koridor, gx=0 duvarı)
    poli([(0, 8.2, 0), (0, 10.8, 0), (0, 10.8, 40), (0, 8.2, 40)], hx("9AA4BE"))
    poli([(0, 8.45, 0), (0, 10.55, 0), (0, 10.55, 36), (0, 8.45, 36)], hx("C9D0E0"))
    cizgi((0, 9.5, 0), (0, 9.5, 36), hx("8A94AE"))
    poli([(0, 9.2, 38), (0, 9.8, 38), (0, 9.8, 40), (0, 9.2, 40)], hx("FF6B4A"))
    # duvar süsleri (gy=0 duvarı)

    def cerceve_y(u0, u1, z0, z1, ic, c=None):
        poli([(u0, 0, z0), (u1, 0, z0), (u1, 0, z1), (u0, 0, z1)], c or hx("E58A3A"))
        poli([(u0 + .07, 0, z0 + 2), (u1 - .07, 0, z0 + 2), (u1 - .07, 0, z1 - 2), (u0 + .07, 0, z1 - 2)], ic)
    cerceve_y(0.4, 1.4, 22, 38, hx("F6E7C1"))
    cizgi((0.55, 0, 26), (1.25, 0, 34), K["kirmizi"])
    cerceve_y(6.0, 7.0, 24, 38, hx("9FD8F5"), K["altin"])
    cerceve_y(11.0, 12.3, 20, 34, hx("E9D3A8"), hx("B5703C"))         # mantar pano
    for u, z, c in ((11.2, 30, K["sari"]), (11.6, 26, K["pembe"]), (11.9, 29, K["turkuaz"])):
        poli([(u, 0, z), (u + .2, 0, z), (u + .2, 0, z - 4), (u, 0, z - 4)], c)
    cerceve_y(19.0, 19.8, 22, 36, hx("FFFFFF"), hx("C9CED9"))         # grafik poster
    for i, c in enumerate((K["yesil"], K["kirmizi"], K["yesil"])):
        poli([(19.15 + i * .2, 0, 25), (19.27 + i * .2, 0, 25), (19.27 + i * .2, 0, 28 + i * 3), (19.15 + i * .2, 0, 28 + i * 3)], c)
    cerceve_y(31.6, 32.6, 22, 36, hx("1E2340"), hx("3A3F55"))         # haber monitörü
    cizgi((31.75, 0, 26), (32.45, 0, 32), K["sari"])
    # saatler (yuvarlak, turuncu)
    for (u, v) in ((25.3, 0), (0, 9.5 - 3)):
        cx, cy = _Pz(u, v, 38) if v == 0 else _Pz(0, 6.0, 38)
        d.ellipse([cx - 6, cy - 7, cx + 6, cy + 7], fill=hx("F26B3A"))
        d.ellipse([cx - 4, cy - 5, cx + 4, cy + 5], fill=K["beyaz"])
        d.line([cx, cy, cx, cy - 4], fill=K["koyu"])
        d.line([cx, cy, cx + 3, cy + 1], fill=K["koyu"])
    return im


# ======================================================================= atlas + üretim
def _atlas(parcalar: list[tuple[str, S]], gen=1024):
    sira = sorted(parcalar, key=lambda p: -p[1].im.height)
    x = y = raf = 0
    yer = {}
    for ad, s in sira:
        w, h = s.im.size
        if x + w > gen:
            x, y, raf = 0, y + raf, 0
        yer[ad] = [x, y, w, h, s.ox, s.oy]
        x += w
        raf = max(raf, h)
    im = Image.new("RGBA", (gen, y + raf), (0, 0, 0, 0))
    for ad, s in parcalar:
        im.paste(s.im, tuple(yer[ad][:2]))
    return im, yer


def uret(hedef: Path = WEB) -> dict:
    p = plan()
    parca: list[tuple[str, S]] = []
    for ad, f in MOBILYA.items():
        s = f()
        s.im = kontur(s.im)
        parca.append((f"m_{ad}", s))
    for yon in ("x", "y"):
        s = bolme(yon)
        s.im = kontur(s.im, hx("8E9AC6"))
        parca.append((f"b_{yon}", s))
    kars = {x["kod"]: x["gorunum"] for x in p["personel"]}
    for taraf in ("spot", "kaldirac"):
        for i in range(24):
            kars[f"t{taraf[0]}{i}"] = trader_gorunum(taraf, i)
    for kod, g in kars.items():
        for gor, poz, k in KARELER:
            parca.append((f"k_{kod}_{kare_adi(gor, poz, k)}", insan(g, gor, poz, k)))
    im, yer = _atlas(parca)
    hedef.mkdir(parents=True, exist_ok=True)
    im.save(hedef / "izo_atlas.png", optimize=True)
    (hedef / "izo_atlas.json").write_text(json.dumps(yer, separators=(",", ":")), encoding="utf-8")
    for v in ("gun", "aksam", "gece"):
        zemin_ciz(p, v).save(hedef / f"izo_zemin_{v}.png", optimize=True)
    (hedef / "izo.json").write_text(json.dumps(p, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _ON.clear()
    return {"atlas": f"{im.width}x{im.height}", "parca": len(yer), "nesne": len(p["nesne"]), "kenar": len(p["kenar"])}


# ======================================================================= sahne (Pillow) — önizleme ve Telegram oda görseli
_ON: dict = {}


def _yukle():
    if not _ON:
        if not (WEB / "izo_atlas.png").exists():
            uret()
        _ON["atlas"] = Image.open(WEB / "izo_atlas.png").convert("RGBA")
        _ON["yer"] = json.loads((WEB / "izo_atlas.json").read_text(encoding="utf-8"))
        _ON["plan"] = json.loads((WEB / "izo.json").read_text(encoding="utf-8"))
        _ON["zemin"] = {v: Image.open(WEB / f"izo_zemin_{v}.png").convert("RGBA") for v in ("gun", "aksam", "gece")}
    return _ON


def vardiya(saat: int) -> str:
    if 8 <= saat < 18:
        return "gunduz"
    if saat >= 18 or saat < 2:
        return "aksam"
    return "gece"


def cizim_listesi(p: dict, kisiler: list[tuple]) -> list[tuple]:
    """Derinlik sıralı çizim listesi: (anahtar, sprite, u, v, ayna). kisiler: (sprite, u, v, ayna) ayak noktası."""
    L = []
    for ad, u0, v0, u1, v1, engel in p["nesne"]:
        k = (u0 + u1) / 2 + (v0 + v1) / 2 - (0.05 if ad.startswith("koltuk") else 0)
        L.append((k, f"m_{ad}", u0, v0, False))
    for yon, kk, i in p["kenar"]:
        if yon == "y":
            L.append((i + 0.5 + kk + 0.01, "b_y", i, kk, False))
        else:
            L.append((kk + i + 0.5 + 0.01, "b_x", kk, i, False))
    for sp, u, v, ayna in kisiler:
        L.append((u + v, sp, u, v, ayna))
    L.sort(key=lambda t: t[0])
    return L


def sahne(saat: int | None = None, traderlar: dict | None = None, etiket: bool = True) -> Image.Image:
    import time as _t
    o = _yukle()
    p, yer, at = o["plan"], o["yer"], o["atlas"]
    saat = _t.localtime().tm_hour if saat is None else saat
    v = vardiya(saat)
    im = Image.new("RGBA", (GEN, YUK), hx("E4E3F6"))
    im.alpha_composite(o["zemin"][{"gunduz": "gun", "aksam": "aksam", "gece": "gece"}[v]])
    kisiler = []
    for kisi in p["personel"]:
        if kisi["vardiya"] == v or (kisi["kod"] == "patron" and 8 <= saat < 19):
            kx, ky = kisi["koltuk"]
            poz = "on_dur" if kisi["kod"] in AYAKTA else "on_otur0"
            kisiler.append((f"k_{kisi['kod']}_{poz}", kx + 0.5, ky + 0.5, False))
    for oda, kim in (traderlar or {}).items():
        for i, (tid, _isim) in enumerate(kim[:20]):
            kx, ky = p["koltuk"][oda][i]
            harf = "s" if oda == "spot_oda" else "k"
            kisiler.append((f"k_t{harf}{zlib.crc32(str(tid).encode()) % 24}_on_otur0", kx + 0.5, ky + 0.5, False))
    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):
        x, y, w, h, ax, ay = yer[sp]
        par = at.crop((x, y, x + w, y + h))
        if ayna:
            par = ImageOps.mirror(par)
            ax = w - ax
        sx, sy = _Pz(u, vv)
        im.alpha_composite(par, (sx - ax, sy - ay))
    if v != "gunduz":
        im.alpha_composite(Image.new("RGBA", im.size, (40, 30, 110, 30) if v == "aksam" else (10, 16, 60, 80)))
    if etiket:
        _etiketler(im, p)
    return im


def bant(m=None, w: int = 580, h: int = 150, merkez=(20, 16)) -> Image.Image:
    """Telegram kartının üstündeki canlı ofis şeridi (1×): oturan personel + odadaki trader'lar, merkez = ızgara noktası."""
    traderlar = {}
    if m is not None:
        for taraf, od in (("spot", "spot_oda"), ("kaldirac", "kaldirac_oda")):
            traderlar[od] = [(t["id"], t.get("ad")) for t in m.kayit.liste(taraf, ("oda", "deneme"))]
    im = sahne(traderlar=traderlar, etiket=False)
    cx, cy = _Pz(*merkez)
    x0, y0 = max(0, min(GEN - w, cx - w // 2)), max(0, min(YUK - h, cy - h // 2))
    return im.crop((x0, y0, x0 + w, y0 + h))


def _etiketler(im: Image.Image, p: dict, olcek: int = 1):
    from .pfont import ciz, genislik
    d = ImageDraw.Draw(im)
    for o in p["odalar"]:
        if o["kod"] == "koridor":
            continue
        ad = o["ad"].split(" · ")[0]
        u = (o["x0"] + o["x1"] + 1) / 2
        cx, cy = _Pz(u, o["y0"], DUVAR - 8 if o["y0"] == 0 else 40)
        w = genislik(ad, 1) + 8
        d.rectangle([cx - w // 2 - 1, cy - 1, cx + w // 2 + 1, cy + 11], fill=K["kontur"])
        d.rectangle([cx - w // 2, cy, cx + w // 2, cy + 10], fill=hx("FFE08A"))
        ciz(d, cx - w // 2 + 4, cy + 2, ad, K["kontur"][:3], olcek=1)


def oda_resmi(m, oda: str | None, kod: str | None = None, olcek: int = 2) -> bytes | None:
    """Bir odanın (oda=None: bütün ofisin) canlı izometrik görüntüsü, piksel başlıkla (Telegram /ofis ve sözler)."""
    from .kart import tarih
    from .pui import Tuval, baslik_seridi
    o = _yukle()
    rr = next((r for r in o["plan"]["odalar"] if r["kod"] == oda), None) if oda else None
    if oda and not rr:
        return None
    traderlar = {}
    if m is not None:
        for taraf, od in (("spot", "spot_oda"), ("kaldirac", "kaldirac_oda")):
            traderlar[od] = [(t["id"], t.get("ad")) for t in m.kayit.liste(taraf, ("oda", "deneme"))]
    im = sahne(traderlar=traderlar, etiket=not rr)
    if rr:
        x0, y1_, x1, y0 = rr["x0"], rr["y1"] + 1, rr["x1"] + 1, rr["y0"]
        sol, sag = _Pz(x0, y1_)[0] - 20, _Pz(x1, y0)[0] + 20
        ust = _Pz(x0, y0, DUVAR + 10)[1] if y0 == 0 else _Pz(x0, y0, 60)[1]
        alt = _Pz(x1, y1_)[1] + 16
        im = im.crop((max(0, sol), max(0, ust), min(GEN, sag), min(YUK, alt)))
    gen = max(im.width + 20, 420)
    t = Tuval(gen, im.height + 60)
    y = baslik_seridi(t, rr["ad"] if rr else "Bütün ofis", tarih())
    t.kutu((gen - im.width) // 2 - 2, y + 8, im.width + 4, im.height + 4)
    t.im.paste(im.convert("RGB"), ((gen - im.width) // 2, y + 10))
    return t.bitir(y + im.height + 20)


if __name__ == "__main__":
    print(uret())
    onz = Path(__file__).resolve().parents[2] / "veri" / "onizleme"
    onz.mkdir(parents=True, exist_ok=True)
    tr = {"spot_oda": [(i, f"t{i}") for i in range(20)], "kaldirac_oda": [(100 + i, f"k{i}") for i in range(12)]}
    sahne(11, tr).save(onz / "izo_gun.png")
    sahne(23, tr).save(onz / "izo_aksam.png")
