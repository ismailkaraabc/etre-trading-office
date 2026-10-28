"""İzometrik piksel ofis — bütün karolar, mobilyalar ve insanlar kodla çizilir (lisanslı görsel yok).

Bakış: 2:1 izometrik. Karo 32×16 px. Izgara (gx, gy): gx sağ-aşağı, gy sol-aşağı akar.
Ekran: X = ox + (gx − gy)·16, Y = oy + (gx + gy)·8 − z. Arka duvarlar (gy=0 ve gx=0 kenarları) tam boy ve pencereli;
odalar arası bölmeler alçak + cam (her oda görünür), ön kenarlarda duvar yok (kesit görünümü).

Kat planı 54×34 karo:
  gy 0–8   Makam · Sekreterlik · Finans · Denetim · Haberleşme · Arşiv
  gy 9–11  Koridor (sağ uçtan giriş, solda asansör)
  gy 12–33 Spot Trader Odası (12 masa) · Spot Masası · Spot Lab · Kaldıraç Lab · Kaldıraç Masası · Kaldıraç Trader Odası

Çıktı (web/): izo.json (plan, nesneler, koltuklar, yürüme ızgarası, noktalar, personel), izo_atlas.png/json
(ad -> x, y, w, h, ox, oy; ox/oy = sprite içindeki çapa), izo_zemin_{gun,aksam,gece}.png (zemin + arka duvarlar).
Tarayıcı (web/ofis.js) ve Pillow (Telegram oda görseli) aynı dosyaları kullanır.
"""
from __future__ import annotations

import contextlib
import json
import os
import math
import random
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from . import doku
from . import hd as hdn

WEB = Path(__file__).resolve().parent.parent / "web"
TW, TH = 32, 16
DUVAR = 52                 # arka duvar yüksekliği (px)
W, H = 54, 34              # ızgara (W+H=88 → 1432 px: 1920 px ekranda 1:1)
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


K = {   # palet (21 Eki): gerçekçi ama renkli — arduvaz mavi-gri duvar, meşe parke, ceviz/meşe masa, deri koltuk
    "kontur": hx("232634"), "golge": (24, 28, 44, 58),
    "duvar_a": hx("7F98A8"), "duvar_b": hx("6C8595"), "duvar_kapak": hx("B7C7D1"), "supurge": hx("44576A"),
    "masa": hx("D9B385"), "masa_y": hx("C39966"), "masa_k": hx("9E784C"),
    "ceviz": hx("9A6038"), "ceviz_y": hx("7C4A28"), "beyaz": hx("F1F2F0"), "beyaz_y": hx("D3D7D6"),
    "mavi": hx("4D6E9E"), "mavi_k": hx("3A5680"), "mor": hx("7A68A8"), "yesil": hx("4C8F62"), "kirmizi": hx("B5523F"),
    "turuncu": hx("D98B48"), "sari": hx("E2BF5E"), "turkuaz": hx("3E9C98"), "pembe": hx("C97A94"),
    "gri": hx("BFC4C8"), "gri_k": hx("7E868F"), "koyu": hx("343A48"), "metal": hx("A3AAB3"),
    "ekran": hx("232A3E"), "cam": (170, 205, 225, 105), "bolme": hx("AEBCC8"), "bolme_k": hx("8597A6"),
    "toprak": hx("B86A44"), "yaprak": hx("4E9B4A"), "yaprak_k": hx("2F6E35"), "yaprak_a": hx("8CC46A"),
    "deri": hx("7A4428"), "altin": hx("E2AE45"),
}


# ======================================================================= tuval
HD_IC = 2                       # 24 Eki v6: panel iç mekân HD ölçeği (atlas + zemin)
HD_SS = 2                       # HD sprite süper örnekleme (HD_IC × HD_SS'de çizilip HD_IC'ye küçültülür)
_HDK = [1]                      # etkin çizim ölçeği: 1 = piksel (Telegram/1× atlas); >1 = HD geçişi


class _Ciz:
    """ImageDraw vekili: 1× piksel koordinatlarını k ile ölçekler. Dikdörtgen/elips/nokta piksel HÜCRESİ olarak (x..x+1),
    çokgen/çizgi köşeleri piksel merkezine; çizgi kalınlığı k ile."""

    def __init__(self, d, k: int):
        self.d, self.k = d, k

    def _nok(self, xy):
        k = self.k
        if xy and isinstance(xy[0], (tuple, list)):
            return [(x * k + k / 2 - 0.5, y * k + k / 2 - 0.5) for x, y in xy]
        return [c * k + k / 2 - 0.5 for c in xy]

    def _kutu(self, xy):
        k = self.k
        if xy and isinstance(xy[0], (tuple, list)):
            (x0, y0), (x1, y1) = xy
        else:
            x0, y0, x1, y1 = xy
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        return [x0 * k, y0 * k, x1 * k + k - 1, y1 * k + k - 1]

    def polygon(self, xy, fill=None, outline=None, width=1):
        self.d.polygon(self._nok(xy), fill=fill, outline=outline, width=max(1, round(width * self.k)))

    def line(self, xy, fill=None, width=1, joint=None):
        self.d.line(self._nok(xy), fill=fill, width=max(1, round(width * self.k)), joint=joint)

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self.d.rectangle(self._kutu(xy), fill=fill, outline=outline, width=max(1, round(width * self.k)))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self.d.ellipse(self._kutu(xy), fill=fill, outline=outline, width=max(1, round(width * self.k)))

    def arc(self, xy, start, end, fill=None, width=1):
        self.d.arc(self._kutu(xy), start, end, fill=fill, width=max(1, round(width * self.k)))

    def point(self, xy, fill=None):
        if xy and isinstance(xy[0], (tuple, list)):
            for x, y in xy:
                self.rectangle([x, y, x, y], fill=fill)
        else:
            for i in range(0, len(xy), 2):
                self.rectangle([xy[i], xy[i + 1], xy[i], xy[i + 1]], fill=fill)


def _ciz(im: Image.Image, k: int | None = None):
    k = _HDK[0] if k is None else k
    d = ImageDraw.Draw(im)
    return d if k == 1 else _Ciz(d, k)


class S:
    """Sprite: RGBA tuval + çapa (ox, oy). İzometrik noktalar P(u, v, z) çapaya göredir (1× piksel birimi).
    HD geçişinde (_HDK > 1) tuval k kat büyüktür; çizim vekili koordinatları ölçekler."""

    def __init__(self, w: int, h: int, ox: int, oy: int):
        self.k = _HDK[0]
        self.w1, self.h1 = w, h
        self.im = Image.new("RGBA", (w * self.k, h * self.k), (0, 0, 0, 0))
        self.d = _ciz(self.im, self.k)
        self.ox, self.oy = ox, oy

    def yapistir(self, im: Image.Image, x: int, y: int):
        """1× resmi (x, y) 1× konumuna bindir (HD'de en yakın komşu büyütme)."""
        if self.k > 1:
            im = im.resize((im.width * self.k, im.height * self.k), Image.NEAREST)
        self.im.alpha_composite(im, (int(x * self.k), int(y * self.k)))

    def gecis(self, nok, c0, c1, yon: str = "y"):
        """HD: 3B noktalı yüzü c0 -> c1 geçişle boya (yon 'y' yukarıdan aşağı, 'x' soldan sağa)."""
        k = self.k
        pts = [(x * k + k / 2 - 0.5, y * k + k / 2 - 0.5) for x, y in (self.P(*n) for n in nok)]
        m = Image.new("L", self.im.size, 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        bb = m.getbbox()
        if not bb:
            return
        x0, y0, x1, y1 = bb
        g = Image.linear_gradient("L")
        if yon == "x":
            g = g.rotate(90, expand=True).transpose(Image.FLIP_LEFT_RIGHT)
        g = g.resize((max(1, x1 - x0), max(1, y1 - y0)))
        c0 = c0 if len(c0) == 4 else tuple(c0) + (255,)
        c1 = c1 if len(c1) == 4 else tuple(c1) + (255,)
        kat = Image.composite(Image.new("RGBA", g.size, c1), Image.new("RGBA", g.size, c0), g)
        if c0[3] < 255 or c1[3] < 255:
            alt = Image.new("RGBA", g.size, (0, 0, 0, 0))
            alt.paste(kat, (0, 0), m.crop(bb))
            self.im.alpha_composite(alt, (x0, y0))
        else:
            self.im.paste(kat, (x0, y0), m.crop(bb))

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
        if 0 <= x < self.w1 and 0 <= y < self.h1:
            if self.k == 1:
                self.im.putpixel((x, y), renk)
            else:
                self.d.rectangle([x, y, x, y], fill=renk)


def nesne_tuvali(a: float, b: float, yuk: int) -> S:
    """a×b karo taban, yuk px yükseklik için tuval; çapa = taban (0,0) köşesi."""
    w = int((a + b) * 16) + 4
    h = int((a + b) * 8) + yuk + 4
    return S(w, h, int(b * 16) + 2, yuk + 2)


def kutu(s: S, u0, v0, u1, v1, z0, z1, renk, ust=None, cizgi=True):
    ust = ust or acik(renk, 0.28)
    sol, sag = renk, koyu(renk, 0.8)
    if s.k > 1:                                       # HD: yüz başına ışık geçişi (üstte açık, altta koyu), kenar parlaması
        a = renk[3] if len(renk) > 3 else 255
        s.gecis([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], saydam(acik(sol, 0.07), a), saydam(koyu(sol, 0.8), a))
        s.gecis([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], saydam(koyu(sol, 0.82), a), saydam(koyu(sol, 0.62), a))
        s.gecis([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], saydam(acik(ust, 0.1), a), saydam(koyu(ust, 0.96), a), "x")
        if cizgi and z1 - z0 >= 1.5:
            s.d.line([s.P(u0, v1, z1), s.P(u1, v1, z1)], fill=saydam(acik(ust, 0.45), min(a, 200)), width=0.5)
        return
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
    if s.k > 1:                                       # HD: soldan ışık alan silindir gövdesi + elips kapaklar
        k = s.k
        s.d.ellipse([cx - r, cy - z0 - ry, cx + r, cy - z0 + ry], fill=koyu(renk, 0.8))
        X0, X1 = (cx - r) * k, (cx + r + 1) * k
        dr = ImageDraw.Draw(s.im)
        for X in range(int(X0), int(X1)):
            f = (X - X0) / max(1, X1 - X0)
            c = tuple(int(renk[i] * (1.12 - 0.5 * f ** 0.9)) for i in range(3)) + ((renk[3] if len(renk) > 3 else 255),)
            dr.line([X, (cy - z1) * k + k // 2, X, (cy - z0) * k + k // 2], fill=tuple(min(255, max(0, x)) for x in c))
        s.d.ellipse([cx - r, cy - z1 - ry, cx + r, cy - z1 + ry], fill=ust or acik(renk, 0.3))
        return
    s.d.ellipse([cx - r, cy - z0 - ry, cx + r, cy - z0 + ry], fill=koyu(renk, 0.85))
    s.r(cx - r, cy - z1, cx + r, cy - z0, renk)
    s.r(cx + r // 3 + 1, cy - z1, cx + r, cy - z0, koyu(renk, 0.84))
    s.d.ellipse([cx - r, cy - z1 - ry, cx + r, cy - z1 + ry], fill=ust or acik(renk, 0.3))


def yaprak(s: S, cx, cy, r, renk=None):
    renk = renk or K["yaprak"]
    if s.k > 1:                                       # HD: koyu çekirdek + ışığa göre tonlanan yaprak benekleri
        k = s.k
        s.d.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], fill=koyu(renk, 0.62))
        rr = random.Random(int(cx * 131 + cy * 17 + r))
        dr = ImageDraw.Draw(s.im)
        for _ in range(int(r * r * 2.2)):
            a, d_ = rr.uniform(0, 6.283), r * math.sqrt(rr.random())
            x, y = cx + math.cos(a) * d_, cy + math.sin(a) * d_ * 0.8
            isik = 0.5 - 0.5 * ((x - cx) / r * 0.6 + (y - cy) / r * 0.8) + rr.uniform(-0.15, 0.15)
            c = acik(renk, 0.3 * max(0, isik)) if isik > 0.45 else koyu(renk, 0.6 + 0.5 * isik)
            X, Y = x * k + k / 2, y * k + k / 2
            w_ = rr.uniform(0.35, 0.7) * k
            dr.ellipse([X - w_, Y - w_ * 0.6, X + w_, Y + w_ * 0.6], fill=c)
        return
    s.d.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], fill=koyu(renk, 0.78))
    s.d.ellipse([cx - r + 1, cy - r * 0.8, cx + r - 2, cy + r * 0.6 - 1], fill=renk)
    s.d.ellipse([cx - r + 2, cy - r * 0.75, cx - 1, cy - 1], fill=acik(renk, 0.35))


def kontur(im: Image.Image, renk=None, esik: int = 40) -> Image.Image:
    """Dış hatta 1 px koyu çizgi (4 komşuluk) — referanstaki temiz piksel sanat kenarı. esik: bu saydamlığın altındaki
    pikseller (ör. yarı saydam yer gölgesi) konturlanmaz."""
    renk = renk or K["kontur"]
    a = im.getchannel("A").point(lambda x: 255 if x > esik else 0)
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
def _icerik(s: S, u0, u1, v, z0, z1, tur: str, k: int = 0):
    """Ekran yüzü (+gy yüzü, izleyiciye dönük) içeriği. tur: mum · cizgi · isi · kod · tablo · haber · sayi · dunya."""
    import random as _r
    r = _r.Random(hash((tur, k, round(u0, 2))) & 0xFFFF)
    yuz_sol(s, u0, u1, v, z0, z1, hx("0F1426"))
    w, h = u1 - u0, z1 - z0
    if tur == "mum":
        n = max(4, int(w / 0.09))
        z = z0 + h * 0.5
        for i in range(n):
            uu = u0 + w * (i + 0.5) / n
            dz = r.uniform(-0.18, 0.2) * h
            c = hx("2EE59D") if dz >= 0 else hx("FF5B6E")
            a, b = sorted((z, z + dz))
            yuz_sol(s, uu - w / n * 0.3, uu + w / n * 0.3, v, max(z0 + 1, a - 1), min(z1 - 1, b + 1), c)
            z = max(z0 + 2, min(z1 - 3, z + dz))
    elif tur == "cizgi":
        pts, z = [], z0 + h * 0.3
        for i in range(8):
            z = max(z0 + 1, min(z1 - 2, z + r.uniform(-0.12, 0.2) * h))
            pts.append((u0 + w * i / 7, z))
        for a, b in zip(pts, pts[1:]):
            s.cizgi((a[0], v, a[1]), (b[0], v, b[1]), hx("4FD1FF"))
        s.cizgi((u0, v, z0 + 1), (u1, v, z0 + 1), hx("2A3560"))
    elif tur == "isi":
        for i in range(4):
            for j in range(3):
                c = r.choice([hx("1F9D55"), hx("2EE59D"), hx("C0392B"), hx("FF5B6E"), hx("1F9D55")])
                yuz_sol(s, u0 + w * i / 4 + 0.01, u0 + w * (i + 1) / 4 - 0.01, v, z0 + h * j / 3 + 0.5,
                        z0 + h * (j + 1) / 3 - 0.5, c)
    elif tur == "kod":
        for j in range(5):
            zz = z1 - 2 - j * (h - 3) / 5
            ind = r.choice((0, 0.08, 0.16))
            uu = u0 + 0.03 + ind
            for c in r.sample([hx("C792EA"), hx("82AAFF"), hx("C3E88D"), hx("F78C6C"), hx("EEFFFF")], 2):
                du = r.uniform(0.06, 0.18) * w / 0.6
                s.cizgi((uu, v, zz), (min(u1 - 0.02, uu + du), v, zz), c)
                uu += du + 0.03
    elif tur == "tablo":
        yuz_sol(s, u0 + 0.02, u1 - 0.02, v, z0 + 1, z1 - 1, hx("EEF3F8"))
        for j in range(1, 4):
            s.cizgi((u0 + 0.02, v, z0 + h * j / 4), (u1 - 0.02, v, z0 + h * j / 4), hx("9DB3C8"))
        s.cizgi((u0 + w / 3, v, z0 + 1), (u0 + w / 3, v, z1 - 1), hx("9DB3C8"))
        yuz_sol(s, u0 + 0.02, u1 - 0.02, v, z1 - h / 4, z1 - 1, hx("2EB872"))
    elif tur == "haber":
        yuz_sol(s, u0, u1, v, z1 - h * 0.28, z1, hx("D63A2A"))
        for j in range(3):
            zz = z0 + 2 + j * h * 0.2
            s.cizgi((u0 + 0.04, v, zz), (u1 - 0.04 - r.uniform(0, w * 0.4), v, zz), hx("EEFFFF"))
    elif tur == "sayi":
        for j in range(3):
            zz = z0 + 2 + j * h * 0.3
            c = hx("2EE59D") if r.random() < 0.6 else hx("FF5B6E")
            s.cizgi((u0 + 0.05, v, zz), (u0 + w * 0.45, v, zz), hx("9DB3C8"))
            s.cizgi((u1 - w * 0.35, v, zz), (u1 - 0.05, v, zz), c)
    elif tur == "dunya":
        cx = (u0 + u1) / 2
        for j, ww in enumerate((0.3, 0.42, 0.3)):
            yuz_sol(s, cx - w * ww / 2, cx + w * ww / 2, v, z0 + h * (0.25 + j * 0.18), z0 + h * (0.4 + j * 0.18),
                    hx("2E7FD6"))
        for _ in range(4):
            uu, zz = r.uniform(cx - w * 0.15, cx + w * 0.15), r.uniform(z0 + h * 0.3, z0 + h * 0.75)
            s.cizgi((uu, v, zz), (uu + 0.04, v, zz + 1), hx("2EE59D"))


def _monitor(s: S, u, v, bize: bool = False, icerik: str = "mum", k: int = 0):
    """Masa üstü monitör. bize=False: kişi bize dönük -> monitörün ARKASI (koyu kasa) görünür;
    bize=True: kişi sırtı bize dönük -> ekranın önü ve içeriği görünür."""
    kasa_r = hx("3A3F55")
    kutu(s, u - 0.05, v - 0.04, u + 0.05, v + 0.04, 15, 19, hx("2A2E3E"), cizgi=False)
    kutu(s, u - 0.17, v - 0.12, u + 0.17, v + 0.06, 15, 16, hx("2A2E3E"), cizgi=False)
    kutu(s, u - 0.36, v - 0.03, u + 0.36, v + 0.05, 19, 32, kasa_r, ust=acik(kasa_r, 0.25))
    if bize:
        _icerik(s, u - 0.32, u + 0.32, v + 0.05, 20, 31, icerik, k)
    else:
        x, y = s.P(u, v + 0.05, 27)
        s.n(x, y, hx("8A93AE"))                                  # arkadaki logo


def _pc(s: S, u, v, tur: str = "tek", bize: bool = False, icerik: str = "mum"):
    """Masa üstü bilgisayar türleri (u, v = ana ekranın ayak merkezi)."""
    if tur == "tek":
        return _monitor(s, u, v, bize, icerik)
    if tur == "cift":
        _monitor(s, u - 0.05, v, bize, icerik)
        _monitor(s, u + 0.72, v, bize, {"mum": "cizgi", "cizgi": "isi"}.get(icerik, "mum"), 1)
        return
    if tur == "uc":                                          # trading: üç monitör
        for i, ic in enumerate((icerik, {"mum": "isi", "cizgi": "mum"}.get(icerik, "cizgi"), "sayi")):
            _monitor(s, u - 0.1 + i * 0.66, v, bize, ic, i)
        return
    if tur == "laptop":
        kutu(s, u - 0.25, v - 0.1, u + 0.25, v + 0.25, 15, 16, K["metal"], cizgi=False)
        kutu(s, u - 0.25, v - 0.12, u + 0.25, v - 0.06, 16, 24, acik(K["metal"], 0.2), ust=acik(K["metal"], 0.5))
        if bize:
            _icerik(s, u - 0.22, u + 0.22, v - 0.06, 17, 23, icerik)
        return
    if tur == "imac":
        kutu(s, u - 0.04, v - 0.03, u + 0.04, v + 0.03, 15, 18, hx("D9DDE6"), cizgi=False)
        kutu(s, u - 0.4, v - 0.02, u + 0.4, v + 0.03, 18, 34, hx("F4F5F8"), ust=hx("FFFFFF"))
        if bize:
            _icerik(s, u - 0.36, u + 0.36, v + 0.03, 22, 33, icerik)
        return
    if tur == "genis":
        kutu(s, u + 0.1, v - 0.04, u + 0.2, v + 0.04, 15, 19, hx("2A2E3E"), cizgi=False)
        kutu(s, u - 0.35, v - 0.03, u + 0.75, v + 0.05, 19, 29, hx("2B2F3E"), ust=acik(hx("2B2F3E"), 0.35))
        if bize:
            _icerik(s, u - 0.32, u + 0.72, v + 0.05, 20, 28, icerik)
        return
    _monitor(s, u, v, bize, icerik)


def masa(renk=None, ust=None, monitor=True, susler=0, pc="tek", karsi=False, icerik="mum") -> S:
    """karsi=False: kişi masanın −gy tarafında oturur, bize bakar (monitör arkası görünür).
    karsi=True: kişi +gy tarafında oturur, sırtı bize dönük (monitör önü + içerik görünür)."""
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
        _pc(s, 0.42, 0.28 if karsi else 0.5, pc, bize=karsi, icerik=icerik)
    if susler % 3 == 1:                                                     # kupa
        silindir(s, 1.45, 0.45, 2, 15, 19, K["kirmizi"] if r.random() < .5 else K["mavi"])
    if susler % 3 == 2:                                                     # kâğıtlar
        kutu(s, 1.2, 0.3, 1.65, 0.65, 15, 16, K["beyaz"], cizgi=False)
    if susler % 4 == 3:                                                     # küçük saksı
        silindir(s, 1.7, 0.3, 2, 15, 19, K["toprak"])
        cx, cy = s.P(1.7, 0.3, 22)
        yaprak(s, cx, cy, 3)
    if karsi:
        kutu(s, 0.3, 0.68, 0.85, 0.84, 15, 16, K["koyu"], cizgi=False)      # klavye (+gy kenarında, kişinin önünde)
    else:
        kutu(s, 0.75, 0.12, 1.3, 0.3, 15, 16, K["koyu"], cizgi=False)      # klavye (kişinin önünde)
    return s


def koltuk(renk=None, deri=False, tip: str = "ofis", ters: bool = False) -> S:
    """tip: ofis (klasik) · file (file sırtlı, ızgara) · oyun (yüksek sırt, şeritli, baş yastığı) · tabure."""
    renk = renk or K["mavi"]
    s = nesne_tuvali(1, 1, 34)
    cx, cy = s.P(0.5, 0.5, 0)
    for dx, dy in ((-6, 0), (6, 0), (0, -3), (0, 3), (-4, 2), (4, -2)):
        s.r(cx + dx - 1, cy + dy - 1, cx + dx, cy + dy, K["koyu"])
    s.d.line([cx - 6, cy, cx + 6, cy], fill=K["koyu"])
    s.d.line([cx, cy - 3, cx, cy + 3], fill=K["koyu"])
    kutu(s, 0.46, 0.46, 0.54, 0.54, 1, 8, K["gri_k"], cizgi=False)
    kutu(s, 0.22, 0.25, 0.78, 0.78, 8, 11, renk)                             # oturak
    if tip == "tabure":
        return s
    if tip == "file":
        kutu(s, 0.22, 0.17, 0.78, 0.27, 10, 24, koyu(renk, 0.8))             # çerçeve
        kutu(s, 0.26, 0.18, 0.74, 0.26, 12, 22, acik(renk, 0.35), cizgi=False)
        for z in (14, 17, 20):
            s.cizgi((0.26, 0.26, z), (0.74, 0.26, z), koyu(renk, 0.75))
    elif tip == "oyun":
        vurgu = hx("E2493B") if renk != hx("E2493B") else K["koyu"]
        kutu(s, 0.2, 0.14, 0.8, 0.3, 10, 30, koyu(renk, 0.95))              # yüksek sırt
        kutu(s, 0.44, 0.27, 0.56, 0.31, 12, 29, vurgu, cizgi=False)          # orta şerit
        kutu(s, 0.3, 0.29, 0.7, 0.33, 25, 28, vurgu, cizgi=False)            # baş yastığı
        kutu(s, 0.16, 0.2, 0.24, 0.34, 18, 28, koyu(renk, 0.8), cizgi=False) # kanatlar
        kutu(s, 0.76, 0.2, 0.84, 0.34, 18, 28, koyu(renk, 0.8), cizgi=False)
    elif ters:                                                               # sırt +gy tarafında, alçak
        kutu(s, 0.2, 0.7, 0.8, 0.84, 10, 20 if deri else 18, koyu(renk, 0.95))
    else:
        yuk = 26 if deri else 22
        kutu(s, 0.2, 0.16, 0.8, 0.3, 10, yuk, koyu(renk, 0.95))              # sırt (−gy tarafı)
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


def ekran(renk=None, kare=0, icerik: str | None = None) -> S:
    """Ayaklı büyük ekran (2 karo). icerik verilirse o içerik (her ekran farklı), yoksa renkli mum grafiği."""
    renk = renk or K["yesil"]
    if icerik:
        s = nesne_tuvali(2, 1, 50)
        kutu(s, 0.9, 0.42, 1.1, 0.58, 0, 16, K["koyu"], cizgi=False)
        kutu(s, 0.5, 0.3, 1.5, 0.7, 0, 2, K["koyu"], cizgi=False)
        kutu(s, 0.05, 0.44, 1.95, 0.56, 16, 46, hx("1E2340"))
        _icerik(s, 0.12, 1.88, 0.56, 18, 44, icerik, kare)
        return s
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
    "koltuk": lambda: koltuk(K["deri"]), "koltuk_mor": lambda: koltuk(K["mor"]), "koltuk_yesil": lambda: koltuk(K["yesil"]),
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

# 21 Eki: çeşitlilik — bilgisayar ve koltuk türleri, masa renkleri
MOBILYA.update({
    "masa_cift": lambda: masa(susler=1, pc="cift"), "masa_laptop": lambda: masa(susler=2, pc="laptop"),
    "masa_imac": lambda: masa(K["beyaz_y"], K["beyaz"], susler=3, pc="imac"), "masa_genis": lambda: masa(pc="genis"),
    "masa_ceviz_cift": lambda: masa(K["ceviz_y"], K["ceviz"], susler=2, pc="cift"),
    "masa_siyah_laptop": lambda: masa(hx("3A3F55"), hx("4A5068"), susler=1, pc="laptop"),
    "masa_ceviz_genis": lambda: masa(K["ceviz_y"], K["ceviz"], susler=3, pc="genis"),
    "masa_beyaz_cift": lambda: masa(K["beyaz_y"], K["beyaz"], susler=1, pc="cift"),
    "koltuk_file": lambda: koltuk(K["koyu"], tip="file"), "koltuk_file_gri": lambda: koltuk(K["gri_k"], tip="file"),
    "koltuk_oyun": lambda: koltuk(hx("2B2F36"), tip="oyun"), "koltuk_oyun_mavi": lambda: koltuk(K["mavi"], tip="oyun"),
    "koltuk_oyun_yesil": lambda: koltuk(hx("1F8F6B"), tip="oyun"), "koltuk_beyaz": lambda: koltuk(hx("F2F2F6")),
    "koltuk_oyun_mor": lambda: koltuk(K["mor"], tip="oyun"), "tabure": lambda: koltuk(K["turuncu"], tip="tabure"),
})
for _k in ("masa_cift", "masa_laptop", "masa_imac", "masa_genis", "masa_ceviz_cift", "masa_siyah_laptop",
           "masa_ceviz_genis", "masa_beyaz_cift"):
    TABAN[_k] = (2, 1)
ENGELSIZ |= {"koltuk_file", "koltuk_file_gri", "koltuk_oyun", "koltuk_oyun_mavi", "koltuk_oyun_yesil", "koltuk_beyaz",
             "koltuk_oyun_mor", "tabure"}
def logo_pano() -> S:
    """Resepsiyon arkasındaki logo duvarı (4×1 karo): logo panonun +gy yüzüne izometrik eğimle işlenir."""
    from .pfont import logo
    s = nesne_tuvali(4, 1, 52)
    lac = hx("1F2236")
    kutu(s, 0.04, 0.42, 3.96, 0.6, 0, 46, lac, ust=hx("2E3352"))                 # pano gövdesi
    yuz_sol(s, 0.1, 3.9, 0.6, 3, 43, hx("262A42"))                              # yüz (çerçeve içi)
    s.cizgi((0.1, 0.6, 43), (3.9, 0.6, 43), hx("3A4068"))                       # üst çerçeve ışığı
    yuz_sol(s, 0.4, 3.6, 0.6, 9, 10, K["altin"])                                # altın şerit
    for z in range(4, 9):                                                       # alttan arka ışık
        yuz_sol(s, 0.3, 3.7, 0.6, z, z + 1, (233, 162, 27, max(0, 70 - (z - 4) * 14)))
    lg = logo(1, alt=False)                                                     # 46×11 px
    lg = lg.transform((lg.width, lg.height + lg.width // 2 + 1), Image.AFFINE, (1, 0, 0, -0.5, 1, 0),
                      resample=Image.NEAREST)
    u0 = 2.0 - lg.width / 32                                                    # yatayda ortala (1 karo = 16 px)
    x, y = s.P(u0, 0.6, 31)
    s.yapistir(lg, int(x), int(y))
    return s


def iki_duvar(yon: str) -> S:
    """Masif iç duvar (sunucu, arşiv, WC, depo): alçak kesit (içi görünsün), krem sıva + süpürgelik."""
    s = nesne_tuvali(1, 1, 36)
    t = 0.09
    if yon == "y":
        kutu(s, 0, -t, 1, t, 0, 26, K["duvar_a"], ust=K["duvar_kapak"])
        yuz_sol(s, 0, 1, t, 0, 3, K["supurge"])
    else:
        kutu(s, -t, 0, t, 1, 0, 26, K["duvar_b"], ust=K["duvar_kapak"])
        yuz_sag(s, t, 0, 1, 0, 3, koyu(K["supurge"], 0.88))
    return s


def bisiklet_park() -> S:
    s = nesne_tuvali(2, 1, 16)
    for i in range(5):
        x, y = s.P(0.2 + i * 0.4, 0.5, 0)
        s.d.arc([x - 4, y - 12, x + 4, y - 2], 180, 360, fill=K["metal"])
    return s


def konteyner(renk=None) -> S:
    s = nesne_tuvali(2, 1, 22)
    renk = renk or hx("2E7D4F")
    kutu(s, 0.1, 0.15, 1.9, 0.85, 1, 13, renk, ust=koyu(renk, 0.8))
    for u in (0.3, 1.7):
        x, y = s.P(u, 0.85, 1)
        s.d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hx("1E1E24"))
    return s


def klima() -> S:
    s = nesne_tuvali(1, 1, 18)
    kutu(s, 0.1, 0.1, 0.9, 0.9, 0, 12, hx("C9CED9"), ust=hx("E4E8EF"))
    cx, cy = s.P(0.5, 0.5, 12)
    s.d.ellipse([cx - 5, cy - 3, cx + 5, cy + 3], fill=hx("8F97A8"))
    s.d.line([cx - 4, cy, cx + 4, cy], fill=hx("5A6070"))
    return s


def tabela_anit() -> S:
    """Giriş yolundaki alçak şirket tabelası (ETRE)."""
    s = nesne_tuvali(2, 1, 26)
    kutu(s, 0.1, 0.35, 1.9, 0.65, 0, 4, hx("8F97A8"), ust=hx("B5BCCB"))
    kutu(s, 0.2, 0.4, 1.8, 0.6, 4, 18, hx("2B2440"), ust=hx("3A3157"))
    from .pfont import ciz
    x, y = s.P(0.5, 0.6, 14)
    ciz(s.d, x, y - 3, "ETRE", K["altin"], olcek=1)
    return s


SPOT_MASALAR = ["masa_cift", "masa_laptop", "masa", "masa_genis", "masa_siyah_laptop", "masa_a", "masa_imac", "masa_b"]
SPOT_KOLTUK = ["koltuk_oyun", "koltuk_oyun_yesil", "koltuk_file", "koltuk", "koltuk_oyun_mavi", "koltuk_beyaz"]
KAL_MASALAR = ["masa_ceviz_cift", "masa_genis", "masa_ceviz", "masa_beyaz_cift", "masa_ceviz_genis", "masa_imac", "masa_c",
               "masa_cift"]
KAL_KOLTUK = ["koltuk_deri", "koltuk_file", "koltuk_mor", "koltuk_file_gri", "koltuk_oyun_mor", "koltuk_deri"]
# 21 Eki mimari: karşılıklı (sırtı bize dönük) masalar ekran içeriğiyle, ters koltuklar, içerikli ekranlar
for _ic in ("mum", "cizgi", "isi", "kod", "tablo", "haber"):
    MOBILYA[f"masa_k_{_ic}"] = (lambda ic: lambda: masa(susler=2, karsi=True, icerik=ic, pc="cift" if ic in ("mum", "isi") else "tek"))(_ic)
    MOBILYA[f"masa_kb_{_ic}"] = (lambda ic: lambda: masa(K["beyaz_y"], K["beyaz"], susler=1, karsi=True, icerik=ic,
                                                         pc="genis" if ic == "cizgi" else "tek"))(_ic)
    TABAN[f"masa_k_{_ic}"] = TABAN[f"masa_kb_{_ic}"] = (2, 1)
for _i, _ic in enumerate(("mum", "cizgi", "isi")):
    MOBILYA[f"masa_trade{_i + 1}"] = (lambda ic: lambda: masa(hx("3A3F55"), hx("4A5068"), susler=0, karsi=True, icerik=ic, pc="uc"))(_ic)
    TABAN[f"masa_trade{_i + 1}"] = (2, 1)
for _ad, _r, _tip, _deri in (("koltuk_t_mavi", "mavi", "ofis", False), ("koltuk_t_mor", "mor", "ofis", False),
                             ("koltuk_t_file", "koyu", "file", False), ("koltuk_t_yesil", "yesil", "ofis", False),
                             ("koltuk_t_deri", "deri", "ofis", True), ("koltuk_t_gri", "gri_k", "ofis", False)):
    MOBILYA[_ad] = (lambda r, t, d: lambda: koltuk(K[r], deri=d, tip="ofis" if t == "file" else t, ters=True))(_r, _tip, _deri)
    ENGELSIZ.add(_ad)
for _ic in ("mum", "cizgi", "isi", "sayi", "dunya", "haber"):
    MOBILYA[f"ekran_{_ic}"] = (lambda ic: lambda: ekran(kare=0, icerik=ic))(_ic)
    MOBILYA[f"ekran_{_ic}_2"] = (lambda ic: lambda: ekran(kare=1, icerik=ic))(_ic)
    TABAN[f"ekran_{_ic}"] = (2, 1)
    ANIM[f"ekran_{_ic}"] = f"ekran_{_ic}_2"
MOBILYA.update({"logo_pano": logo_pano, "tabure": MOBILYA["tabure"]})
TABAN["logo_pano"] = (4, 1)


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
    """Karakter sprite'ı: 3D motor (karakter3d, önbellekli). Hata olursa kutu karakter."""
    try:
        from .karakter3d import sprite
        if _HDK[0] > 1:                               # HD: yumuşak ışıklı, kontursuz, HD_IC ölçeğinde (son hâli)
            im, (ax, ay) = sprite(k, gorus, poz, kare, HD_IC, hd=True)
            out = S.__new__(S)
            out.im, out.k, out._son, out.ax, out.ay = im, HD_IC, True, ax, ay
            out.ox, out.oy = ax / HD_IC, ay / HD_IC
            return out
        im, (ax, ay) = sprite(k, gorus, poz, kare, 1)
        out = S(im.width, im.height, int(round(ax)), int(round(ay)))
        out.im = im
        return out
    except Exception:  # noqa: BLE001
        return insan_kutu(k, gorus, poz, kare)


def insan_kutu(k: dict, gorus: str, poz: str, kare: int) -> S:
    """İzometrik hacimli karakter. gorus: 'on' (yüzü görünür) | 'arka' (sırtı görünür); poz: dur | yuru | otur | el |
    tasi; kare: yürüyüş/oturuş karesi. Çapa: ayak ortası. Görünüm anahtarları: ten, sac, sac_stil, ust, ust2, alt,
    ayakkabi, beden, boy, desen, etek, kravat, gozluk, sakal, biyik, kulaklik, sapka, kupe, kolye, puro, tepsi, paspas, fener."""
    s = S(34, 50, 17, 45)
    ten, sac = hx(k["ten"]), hx(k["sac"])
    ust, alt = hx(k["ust"]), hx(k["alt"])
    ust2 = hx(k.get("ust2") or k["ust"])
    ayk = hx(k.get("ayakkabi", "2A2420"))
    stil = k.get("sac_stil", "kisa")
    desen = k.get("desen")
    gen = {"ince": 0.85, "genis": 1.2}.get(k.get("beden"), 1.0)
    dboy = {"kisa": -2, "uzun": 2}.get(k.get("boy"), 0)
    on = gorus == "on"
    otur, yuru = poz == "otur", poz == "yuru"
    adim = [1, 0, -1, 0][kare] if yuru else 0
    kutular = []                                      # (derinlik, u0, v0, u1, v1, z0, z1, renk, ust)

    def B(s0, s1, f0, f1, z0, z1, renk, ust_=None):
        """Yerel (yan s, ileri f) kutu -> dünya (u, v)."""
        if on:
            u0, u1, v0, v1 = s0, s1, f0, f1
        else:
            u0, u1, v0, v1 = -f1, -f0, s0, s1
        kutular.append(((u0 + u1) / 2 + (v0 + v1) / 2, z0, u0, v0, u1, v1, z0, z1, renk, ust_))

    def Pf(sv, fv, z):
        """Yerel noktayı ekrana çevir (yüz detayları için)."""
        return s.P(sv, fv, z) if on else s.P(-fv, sv, z)

    w = 0.17 * gen                                    # gövde yarı genişliği (tıknaz, referans setteki gibi)
    d_ = 0.11                                         # gövde yarı derinliği
    z_bel = (9 if otur else 10) + dboy
    z_omuz = z_bel + 10
    z_bas = z_omuz + 1
    # ---- bacaklar
    if otur:
        B(-w + 0.01, -0.005, -0.04, 0.2, z_bel - 3, z_bel, alt)            # uyluklar ileri
        B(0.005, w - 0.01, -0.04, 0.2, z_bel - 3, z_bel, alt)
        B(-w + 0.01, -0.005, 0.15, 0.22, 0, z_bel - 3, koyu(alt, 0.9))     # baldırlar aşağı
        B(0.005, w - 0.01, 0.15, 0.22, 0, z_bel - 3, koyu(alt, 0.9))
        B(-w + 0.01, -0.005, 0.18, 0.27, 0, 2, ayk)
        B(0.005, w - 0.01, 0.18, 0.27, 0, 2, ayk)
    else:
        for yan, ilerle in ((-1, adim), (1, -adim)):
            f0 = -0.05 + 0.07 * ilerle
            s0, s1 = (-w + 0.015, -0.01) if yan < 0 else (0.01, w - 0.015)
            bacak = ten if k.get("etek") else (alt if ilerle >= 0 else koyu(alt, 0.88))
            B(s0, s1, f0, f0 + 0.09, 2, z_bel, bacak)
            B(s0 - 0.005, s1 + 0.005, f0 - 0.01, f0 + 0.13, 0, 2, ayk)     # ayakkabı ucu ileri
        if k.get("etek"):
            etek_r = ust if k.get("elbise") else alt
            B(-w - 0.01, w + 0.01, -d_ - 0.01, d_ + 0.01, z_bel - 4, z_bel + 1, etek_r)
    # ---- gövde
    B(-w, w, -d_, d_, z_bel, z_omuz, ust, acik(ust, 0.25))
    if desen == "kapsonlu":
        B(-w * 0.8, w * 0.8, -d_ - 0.04, -d_ + 0.02, z_omuz - 3, z_omuz + 2, koyu(ust, 0.85))   # kapüşon ensede
    # ---- kollar (yürürken bacağa ters salınır)
    kol = ten if k.get("askili") else koyu(ust, 0.92)      # askılı bluz/elbise: kollar açık
    for yan in (-1, 1):
        s0, s1 = (-w - 0.075, -w) if yan < 0 else (w, w + 0.075)
        if poz == "el" and yan > 0:
            B(s0, s1, -0.03, 0.03, z_omuz - 1, z_omuz + 8, kol)
            B(s0, s1, -0.03, 0.03, z_omuz + 8, z_omuz + 10, ten)
            continue
        if otur or poz == "tasi":                      # kollar öne (klavye / tepsi)
            ileri = 0.16 if poz == "tasi" else 0.13
            B(s0, s1, -0.03, 0.04, z_omuz - 6, z_omuz, kol)
            B(s0, s1, 0.0, ileri, z_omuz - 7, z_omuz - 5, kol)
            dz = (kare % 2) if otur and on else 0
            B(s0, s1, ileri, ileri + 0.04, z_omuz - 7 + dz, z_omuz - 5 + dz, ten)
            continue
        sal = 0.06 * (-adim if yan < 0 else adim)
        B(s0, s1, -0.03 + sal, 0.03 + sal, z_omuz - 9, z_omuz, kol)
        B(s0, s1, -0.03 + sal, 0.03 + sal, z_omuz - 11, z_omuz - 9, ten)
    # ---- boyun + baş
    B(-0.035, 0.035, -0.03, 0.03, z_omuz, z_bas, koyu(ten, 0.9))
    hb = 0.19                                          # baş yarı boyu (büyük kafa)
    B(-hb, hb, -hb, hb, z_bas, z_bas + 11, ten, acik(ten, 0.15))
    # ---- saç / şapka hacmi
    st_ = stil
    if st_ == "basortu":
        B(-hb - 0.02, hb + 0.02, -hb - 0.03, hb - 0.03, z_bas - 2, z_bas + 12, sac)
    elif st_ != "kel":
        B(-hb - 0.015, hb + 0.015, -hb - 0.015, hb + 0.01, z_bas + 9, z_bas + 13, sac, acik(sac, 0.2))  # tepe (başın tamamı)
        B(-hb - 0.005, hb + 0.005, hb - 0.03, hb + 0.012, z_bas + 7, z_bas + 11, sac)                   # ön perçem
        B(hb - 0.005, hb + 0.02, -hb - 0.01, hb * 0.2, z_bas + 5, z_bas + 11, sac)                   # yan (sağ)
        B(-hb - 0.02, -hb + 0.005, -hb - 0.01, hb * 0.2, z_bas + 5, z_bas + 11, sac)                 # yan (sol)
        B(-hb - 0.01, hb + 0.01, -hb - 0.02, -hb + 0.05, z_bas + 2, z_bas + 11, sac)                 # ense
        if st_ in ("uzun", "dalgali"):
            B(-hb - 0.03, hb + 0.03, -hb - 0.04, -hb + 0.08, z_bas - 6, z_bas + 10, sac)
            B(-hb - 0.03, -hb + 0.01, -hb, hb * 0.5, z_bas - 2, z_bas + 10, sac)
            B(hb - 0.01, hb + 0.03, -hb, hb * 0.5, z_bas - 2, z_bas + 10, sac)
        if st_ == "at_kuyrugu":
            B(-0.03, 0.03, -hb - 0.08, -hb - 0.01, z_bas + 1, z_bas + 9, sac)
        if st_ == "topuz":
            B(-0.05, 0.05, -hb - 0.02, -hb + 0.07, z_bas + 11, z_bas + 15, sac)
        if st_ == "kivircik":
            for sv in (-0.07, 0.0, 0.07):
                B(sv - 0.04, sv + 0.04, -0.06, 0.05, z_bas + 11, z_bas + 13, sac)
        if st_ == "yan":
            B(-hb - 0.01, 0.02, hb * 0.3, hb + 0.01, z_bas + 7, z_bas + 11, sac)
        if st_ == "kep":
            kp = hx(k.get("kep_renk") or "D63A2A")
            B(-hb - 0.015, hb + 0.015, -hb - 0.015, hb + 0.01, z_bas + 9, z_bas + 13, kp)
            B(-hb + 0.02, hb - 0.02, hb, hb + 0.1, z_bas + 9, z_bas + 10, koyu(kp, 0.8))           # siper
    if k.get("sapka"):
        sp = hx(k.get("sapka_renk") or "3A2E28")
        B(-hb - 0.06, hb + 0.06, -hb - 0.06, hb + 0.06, z_bas + 10, z_bas + 11, koyu(sp, 0.85))
        B(-hb + 0.01, hb - 0.01, -hb + 0.01, hb - 0.01, z_bas + 11, z_bas + 16, sp)
    if k.get("kulaklik"):
        B(-hb - 0.03, hb + 0.03, -0.02, 0.02, z_bas + 12, z_bas + 13, K["koyu"])
        for sv in (-hb - 0.045, hb + 0.005):
            B(sv, sv + 0.04, -0.05, 0.05, z_bas + 3, z_bas + 8, K["koyu"])
    if poz == "tasi" or k.get("tepsi") and poz == "tasi":
        B(-0.16, 0.16, 0.12, 0.3, z_omuz - 6, z_omuz - 5, K["metal"])
        for sv in (-0.07, 0.06):
            B(sv - 0.025, sv + 0.025, 0.18, 0.23, z_omuz - 5, z_omuz - 1, hx("F8E2E2"))
    kutular.sort(key=lambda x: (x[0], x[1]))
    for _, _, u0, v0, u1, v1, z0, z1, renk, ust_ in kutular:
        kutu(s, u0, v0, u1, v1, z0, z1, renk, ust=ust_, cizgi=False)
    # ---- ön yüz (gövde) detayları: yalnız yüzü görünen pozda
    fz = d_                                            # gövde ön düzlemi (f)
    if on:
        orta = 0.0
        if desen == "cizgili":
            for z in range(z_bel + 2, z_omuz - 1, 2):
                s.d.line([Pf(-w, fz, z), Pf(w, fz, z)], fill=ust2)
        elif desen == "kareli":
            for z in range(z_bel + 1, z_omuz, 3):
                s.d.line([Pf(-w, fz, z), Pf(w, fz, z)], fill=ust2)
            for sv in (-w / 2, 0, w / 2):
                s.d.line([Pf(sv, fz, z_bel), Pf(sv, fz, z_omuz)], fill=ust2)
        elif desen == "ceket":
            s.d.polygon([Pf(-0.035, fz, z_omuz), Pf(0.035, fz, z_omuz), Pf(0.0, fz, z_bel + 3)], fill=ust2)
        elif desen == "yelek":
            s.d.polygon([Pf(-0.05, fz, z_omuz), Pf(0.05, fz, z_omuz), Pf(0.0, fz, z_bel + 5)], fill=ust2)
        elif desen == "logo":
            s.d.rectangle([*Pf(-0.03, fz, z_omuz - 3), *[c + 2 for c in Pf(0.01, fz, z_omuz - 5)]], fill=ust2)
        elif desen == "kapsonlu":
            for sv in (-0.025, 0.025):
                s.d.line([Pf(sv, fz, z_omuz), Pf(sv, fz, z_omuz - 4)], fill=hx("F4F4F4"))
            s.d.line([Pf(-w * 0.7, fz, z_bel + 3), Pf(w * 0.7, fz, z_bel + 3)], fill=koyu(ust, 0.8))
        elif not k.get("etek"):
            s.d.line([Pf(-0.03, fz, z_omuz), Pf(0.03, fz, z_omuz)], fill=ust2)              # yaka
        if k.get("askili"):                                                                  # askı izi
            for sv in (-w * 0.6, w * 0.6):
                s.d.line([Pf(sv, fz, z_omuz), Pf(sv, fz, z_omuz - 2)], fill=ust)
        if k.get("kravat"):
            kr = hx(k["kravat"])
            s.d.line([Pf(orta, fz, z_omuz - 1), Pf(orta, fz, z_bel + 2)], fill=kr, width=2)
        if k.get("kolye"):
            s.d.line([Pf(-0.03, fz, z_omuz - 1), Pf(0.03, fz, z_omuz - 1)], fill=K["altin"])
        # ---- yüz
        fy = hb                                        # yüz düzlemi
        goz = hx("231C30")
        for sv in (-0.05, 0.05):
            x, y = Pf(sv, fy, z_bas + 5)
            s.r(x, y - 1, x, y, goz)
            x2, y2 = Pf(sv - 0.015, fy, z_bas + 7)
            s.r(x2, y2, x2 + 1, y2, koyu(sac, 0.9) if st_ != "kel" else koyu(ten, 0.7))     # kaş
        x, y = Pf(0.0, fy, z_bas + 2)
        s.r(x - 1, y, x + 1, y, hx(k.get("ruj") or "B8475A") if k.get("kadin") else koyu(ten, 0.72))   # ağız
        if k.get("kadin"):                                                                   # kirpik
            for sv in (-0.05, 0.05):
                x2, y2 = Pf(sv + 0.02, fy, z_bas + 6)
                s.n(x2, y2, goz)
        x, y = Pf(0.075, fy, z_bas + 3)
        s.n(x, y, acik(hx("F07AA8"), 0.5))                                                   # yanak
        if k.get("gozluk"):
            for sv in (-0.05, 0.05):
                x, y = Pf(sv, fy, z_bas + 5)
                s.d.rectangle([x - 2, y - 2, x + 1, y + 1], outline=goz)
            x1, y1 = Pf(-0.03, fy, z_bas + 5)
            x2, y2 = Pf(0.03, fy, z_bas + 5)
            s.d.line([x1, y1 - 1, x2, y2 - 1], fill=goz)
        if k.get("sakal"):
            s.d.polygon([Pf(-hb, fy, z_bas + 3), Pf(hb, fy, z_bas + 3), Pf(hb * 0.6, fy, z_bas), Pf(-hb * 0.6, fy, z_bas)],
                        fill=sac)
            x, y = Pf(0.0, fy, z_bas + 2)
            s.r(x - 1, y, x + 1, y, koyu(ten, 0.6))
        if k.get("biyik"):
            s.d.line([Pf(-0.04, fy, z_bas + 3), Pf(0.04, fy, z_bas + 3)], fill=sac)
        if k.get("puro"):
            a_, b_ = Pf(0.02, fy, z_bas + 2), Pf(0.02, fy + 0.12, z_bas + 1)
            s.d.line([a_, b_], fill=hx("7A4A2A"), width=2)
            s.n(b_[0], b_[1], hx("FF6B2A"))
        if k.get("kupe"):
            x, y = Pf(-hb, 0.02, z_bas + 3)
            s.n(x, y, K["altin"])
        if st_ in ("uzun", "dalgali", "yan", "kisa", "kivircik") :                         # perçem
            s.d.line([Pf(-hb, fy, z_bas + 9), Pf(hb * (0.2 if st_ == "yan" else 0.6), fy, z_bas + 9)], fill=sac)
        if st_ == "basortu":
            s.d.polygon([Pf(-hb + 0.02, fy - 0.03, z_bas + 9), Pf(hb - 0.02, fy - 0.03, z_bas + 9),
                         Pf(hb - 0.02, fy - 0.03, z_bas), Pf(-hb + 0.02, fy - 0.03, z_bas)], fill=sac)
            s.d.polygon([Pf(-hb + 0.05, fy, z_bas + 8), Pf(hb - 0.05, fy, z_bas + 8),
                         Pf(hb - 0.05, fy, z_bas + 1), Pf(-hb + 0.05, fy, z_bas + 1)], fill=ten)
            for sv in (-0.04, 0.04):
                x, y = Pf(sv, fy, z_bas + 5)
                s.r(x, y - 1, x, y, goz)
    if yuru and k.get("paspas"):
        a_, b_ = Pf(w + 0.08, 0.1, z_omuz), Pf(w + 0.08, 0.25, 0)
        s.d.line([a_, b_], fill=hx("B58A5A"))
        s.r(b_[0] - 2, b_[1] - 1, b_[0] + 2, b_[1] + 1, hx("D8D8E8"))
    if poz in ("yuru", "dur") and k.get("fener") and on:
        x, y = Pf(w + 0.06, 0.12, z_bel + 2)
        s.r(x, y, x + 2, y + 2, K["koyu"])
        s.n(x + 3, y + 1, hx("FFF2A8"))
    out = S(34, 50, 17, 45)
    govde = kontur(s.im)
    golge = Image.new("RGBA", govde.size, (0, 0, 0, 0))     # ayak gölgesi: konturdan geçmez, yumuşak ve saydam
    gd = ImageDraw.Draw(golge)
    gd.ellipse([s.ox - 7, s.oy - 2, s.ox + 7, s.oy + 3], fill=(20, 24, 40, 46))
    gd.ellipse([s.ox - 5, s.oy - 1, s.ox + 5, s.oy + 2], fill=(20, 24, 40, 80))
    golge.alpha_composite(govde)
    out.im = golge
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
           ("on", "otur", 0), ("on", "otur", 1), ("on", "el", 0), ("on", "tasi", 0), ("arka", "otur", 0), ("arka", "otur", 1),
           ("arka", "dur", 0), ("arka", "yuru", 0), ("arka", "yuru", 1), ("arka", "yuru", 2), ("arka", "yuru", 3),
           ("arka", "tasi", 0)]


def kare_adi(g, p, k):
    return f"{g}_{p}{k if p in ('yuru', 'otur') else ''}"


# ======================================================================= kat planı
# kod, ad, x0, y0, x1, y1 (dahil), zemin — kodlu odalar (tıklanır, sayfası var). Koridor = odalardan arta kalan alan.
ODALAR = [
    ("makam", "Makam", 0, 0, 9, 8, "parke_koyu"),
    ("sekreterlik", "Sekreterlik", 10, 0, 15, 5, "lav"),
    ("finans", "Finans · Cüzdanlar", 16, 0, 23, 6, "nane"),
    ("haberlesme", "Haberleşme", 24, 0, 30, 5, "turkuaz"),
    ("denetim", "Denetim · Sunucu", 31, 0, 36, 7, "gri"),
    ("arsiv", "Arşiv", 37, 0, 41, 4, "parke"),
    ("kaldirac_masa", "Kaldıraç Masası", 42, 0, 53, 9, "mor_hali"),
    ("spot_masa", "Spot Masası", 0, 10, 11, 17, "mavi_hali"),
    ("lab_spot", "Spot Lab", 14, 10, 20, 18, "beyaz"),
    ("lab_kaldirac", "Kaldıraç Lab", 31, 10, 37, 17, "beyaz"),
    ("spot_oda", "Spot Trader Odası", 0, 20, 17, 33, "halifleks"),
    ("kaldirac_oda", "Kaldıraç Trader Odası", 41, 12, 53, 24, "lila"),
    ("koridor", "Lobi · Resepsiyon", 36, 26, 49, 33, "tas"),
]
# kodsuz mekânlar (yalnız zemin ve duvar)
EK_MEKAN = [
    ("mutfak", "Mutfak · Kafe", 22, 10, 29, 17, "parke"),
    ("toplanti1", "Toplantı", 20, 27, 27, 33, "lav"),
    ("toplanti2", "Odak odası", 28, 28, 31, 31, "lav"),
    ("wc", "WC", 32, 29, 35, 33, "gri"),
    ("depo", "Depo · Posta", 50, 26, 53, 33, "gri"),
]
DUVAR_TUR = {"makam": "cam", "sekreterlik": "cam", "finans": "cam", "haberlesme": "cam", "denetim": "duvar", "arsiv": "duvar",
             "lab_spot": "cam", "lab_kaldirac": "cam", "toplanti1": "cam", "toplanti2": "cam", "wc": "duvar", "depo": "duvar"}
# kapılar: (karo x, karo y, yön) — odanın içindeki karo ve dışarı açılan yön (u+, u-, v+, v-)
KAPILAR = {"makam": [(8, 8, "v+"), (9, 2, "u+")], "sekreterlik": [(13, 5, "v+")], "finans": [(20, 6, "v+")],
           "haberlesme": [(27, 5, "v+")], "denetim": [(33, 7, "v+")], "arsiv": [(39, 4, "v+")],
           "lab_spot": [(14, 15, "u-"), (17, 18, "v+")], "lab_kaldirac": [(34, 17, "v+"), (37, 13, "u+")],
           "toplanti1": [(20, 29, "u-"), (24, 27, "v-")], "toplanti2": [(29, 28, "v-")], "wc": [(33, 29, "v-")],
           "depo": [(50, 29, "u-")]}
GIRIS = (43, 33)                     # ön cephe giriş kapısı (lobi)
# trader odalarında karşılıklı 4'lü masa grupları (sol üst karo); her grup: 2 kişi bize dönük, 2 kişi sırtı bize dönük
SPOT_GRUP = [(1, 21), (6, 21), (11, 22), (2, 27), (8, 28)]
KAL_GRUP = [(42, 13), (47, 14), (42, 19), (48, 20)]
ZEMIN = {   # dolgu, ızgara çizgisi (21 Eki: gerçekçi tonlar)
    "koridor": (hx("DCD6C8"), hx("CBC4B4")), "tas": (hx("E3DDD0"), hx("CFC7B6")), "halifleks": (hx("A9B9B3"), hx("9AABA4")),
    "lav": (hx("D2D0CB"), hx("C1BEB7")), "lav_buyuk": (hx("D8D3C8"), hx("C6C0B3")), "beyaz": (hx("E9ECEC"), hx("D2D7D8")),
    "nane": (hx("C3D2C2"), hx("B0C2AF")), "lila": (hx("BDB6C8"), hx("ACA4B9")), "gri": (hx("C6CBD0"), hx("B2B8BF")),
    "turkuaz": (hx("A9C6C3"), hx("94B5B1")), "mavi_hali": (hx("51688C"), hx("475D80")), "mor_hali": (hx("6A5C84"), hx("5E5078")),
    "parke": (hx("D7B68A"), hx("C29F72")), "parke_koyu": (hx("A97A4E"), hx("8F6540")),
}


def _grup_koltuk(x, y) -> list[list]:
    """4'lü grup koltukları: [x, y, yön] — iki kişi bize dönük ('on'), iki kişi sırtı bize dönük ('arka')."""
    return [[x, y, "on"], [x + 2, y, "on"], [x, y + 3, "arka"], [x + 2, y + 3, "arka"]]


def koltuklar() -> dict[str, list]:
    """Trader odaları: karşılıklı masa gruplarındaki koltuklar (oda tavanı 10 + yedek)."""
    out = {}
    for oda, gruplar in (("spot_oda", SPOT_GRUP), ("kaldirac_oda", KAL_GRUP)):
        out[oda] = [k for g in gruplar for k in _grup_koltuk(*g)][:12]
    return out


def _personel() -> list[dict]:
    """kod, ad, unvan, oda, koltuk (gx, gy), yon ('on' bize dönük · 'arka' sırtı bize dönük), vardiya, görünüm."""
    P = []

    def ek(kod, ad, unvan, oda, kx, ky, vardiya, yon="on", **g):
        P.append({"kod": kod, "ad": ad, "unvan": unvan, "oda": oda, "koltuk": [kx, ky], "yon": yon, "vardiya": vardiya,
                  "gorunum": g})
    ek("patron", "Etre", "Patron", "makam", 4, 2, "gunduz", ten="D9A27A", sac="1E1A18", sac_stil="yan",
       ust="20232B", ust2="E9EEF5", kravat="9B2335", alt="20232B", puro=True, beden="genis", desen="ceket", kolye=True)
    ek("sekreter", "Selin", "Sekreter", "sekreterlik", 12, 2, "gunduz", ten="F0C7A4", sac="E8C46A", sac_stil="uzun",
       ust="E2493B", alt="2A2F3A", etek=True, beden="ince", kupe=True, kolye=True)
    ek("finans", "Meltem Hanım", "Finans Müdürü", "finans", 17, 2, "gunduz", ten="D8A47F", sac="6B6B6B", sac_stil="kel",
       ust="5D6470", ust2="E9EEF5", kravat="2D3F66", alt="3A3F4A", gozluk=True, biyik=True, beden="genis", desen="yelek",
       boy="kisa")
    ek("risk", "Vildan", "Risk Müdürü", "finans", 21, 2, "gunduz", ten="C68E66", sac="2A1F1A", sac_stil="kisa",
       ust="22324F", ust2="E9EEF5", alt="22324F", sakal=True, boy="uzun", desen="ceket")
    ek("finans_memur", "Ayşe", "Muhasebe", "finans", 18, 5, "gunduz", "arka", ten="E7B892", sac="4A2C1E", sac_stil="topuz",
       ust="2EB872", alt="2A2F3A", gozluk=True, etek=True)
    ek("denetci", "Hande Hanım", "Denetçi", "denetim", 34, 3, "gunduz", ten="CF9A72", sac="3A2A22", sac_stil="kisa",
       ust="8A5A35", ust2="E9EEF5", alt="4A3A2E", biyik=True, gozluk=True, desen="ceket", sapka=True)
    ek("bilgi_islem", "Tuğba", "Bilgi İşlem", "denetim", 31, 5, "aksam", "arka", ten="E2B08A", sac="1E1A18",
       sac_stil="kivircik", ust="2B2F36", alt="2A3550", kulaklik=True, desen="kapsonlu", ust2="F59A3B", beden="ince")
    ek("haberci", "Ece", "Haber Şefi", "haberlesme", 25, 3, "gunduz", "arka", ten="EBBE98", sac="7A3B22",
       sac_stil="dalgali", ust="1FB8B2", alt="2A2F3A", etek=True)
    ek("muhabir1", "Asya", "Muhabir", "haberlesme", 28, 3, "gunduz", "arka", ten="D49F78", sac="2A1F1A", sac_stil="kep",
       ust="F59A3B", alt="34405A", desen="logo", ust2="FFFFFF")
    ek("muhabir2", "Derya", "Muhabir", "haberlesme", 24, 4, "aksam", ten="F0C7A4", sac="1E1A18", sac_stil="at_kuyrugu",
       ust="7B5CE0", alt="2A2F3A")
    ek("arsivci", "Kevser Abla", "Arşivci", "arsiv", 39, 2, "gunduz", ten="D9A27A", sac="C9C9C9", sac_stil="kisa",
       ust="9A6A40", ust2="E9EEF5", alt="4A3F35", gozluk=True, desen="yelek", boy="kisa", beden="genis")
    ek("gozcu", "Nuriye Teyze", "Gözcü", "koridor", 40, 28, "gunduz", ten="E2AE88", sac="B4507A", sac_stil="basortu",
       ust="C04A6A", alt="4A3A4F", etek=True)
    ek("resepsiyon", "Melis", "Resepsiyon", "koridor", 43, 27, "gunduz", ten="F0C7A4", sac="2A1F1A", sac_stil="uzun",
       ust="3B6CE6", alt="2A2F3A", etek=True)
    ek("cayci", "Hatice Abla", "Çaycı", "koridor", 24, 12, "gunduz", ten="C68E66", sac="4A4A4A", sac_stil="kisa",
       ust="FAFBFF", ust2="B33A3A", alt="2A2F3A", biyik=True, tepsi=True, beden="genis", desen="yelek")
    ek("temizlik", "Fadime Abla", "Temizlik", "koridor", 20, 9, "aksam", ten="E2AE88", sac="3A7BD5", sac_stil="basortu",
       ust="3F8FD5", alt="34405A", paspas=True, etek=True)
    ek("guvenlik", "Rana", "Güvenlik", "koridor", 45, 31, "gece", ten="B98060", sac="1E1A18", sac_stil="kisa",
       ust="1E2430", alt="1E2430", fener=True)
    ek("spot_masa", "Nurcan", "Spot İşlem Şefi", "spot_masa", 1, 13, "gunduz", "arka", ten="E2B08A", sac="2A1F1A",
       sac_stil="kisa", ust="0E9F7E", alt="2A2F3A", kulaklik=True, desen="kapsonlu", boy="uzun")
    ek("spot_analist1", "Zeynep", "Spot Analist", "spot_masa", 4, 13, "gunduz", "arka", ten="F0C7A4", sac="5A2F1E",
       sac_stil="at_kuyrugu", ust="2CC6A8", alt="34405A", gozluk=True)
    ek("spot_aksam", "Bahar", "Akşam İşlemcisi", "spot_masa", 2, 16, "aksam", "arka", ten="D49F78", sac="1E1A18",
       sac_stil="kep", ust="2B5F78", alt="2A2F3A", kulaklik=True)
    ek("spot_gece", "Canan", "Gece Nöbetçisi", "spot_masa", 1, 13, "gece", "arka", ten="C68E66", sac="2A1F1A",
       sac_stil="kivircik", ust="27303D", alt="2A2F3A", kulaklik=True)
    ek("kaldirac_masa", "Deniz", "Kaldıraç İşlem Şefi", "kaldirac_masa", 43, 3, "gunduz", "arka", ten="EBBE98",
       sac="1E1A18", sac_stil="yan", ust="6C47DA", ust2="E9EEF5", alt="2A2F3A", desen="ceket", beden="genis")
    ek("kal_analist1", "Elif", "Kaldıraç Analist", "kaldirac_masa", 46, 3, "gunduz", "arka", ten="F0C7A4", sac="C98D2C",
       sac_stil="dalgali", ust="9B83E6", alt="34405A", etek=True)
    ek("kal_aksam", "Nazan", "Akşam İşlemcisi", "kaldirac_masa", 44, 6, "aksam", "arka", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="4A3F72", alt="2A2F3A", sakal=True)
    ek("kal_gece", "Ilgaz", "Gece Nöbetçisi", "kaldirac_masa", 43, 3, "gece", "arka", ten="E2B08A", sac="1E1A18",
       sac_stil="uzun", ust="2E2850", alt="2A2F3A", kulaklik=True)
    ek("lab_spot", "Dr. Aylin", "Spot Lab Müdürü", "lab_spot", 18, 11, "gunduz", ten="F0C7A4", sac="2A1F1A",
       sac_stil="at_kuyrugu", ust="FAFBFF", ust2="2CC6A8", alt="2A2F3A", gozluk=True)
    ek("lab_kaldirac", "Dr. Emine", "Kaldıraç Lab Müdürü", "lab_kaldirac", 35, 11, "gunduz", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="FAFBFF", ust2="8E7CF2", alt="2A2F3A", sakal=True)
    KADIN_SAC = ["uzun", "dalgali", "at_kuyrugu", "topuz", "uzun", "dalgali"]
    asist = [("lab_spot", 15, 13), ("lab_spot", 18, 14), ("lab_spot", 15, 16), ("lab_spot", 18, 17),
             ("lab_kaldirac", 32, 12), ("lab_kaldirac", 32, 15), ("lab_kaldirac", 35, 14), ("lab_kaldirac", 35, 16)]
    r = random.Random(42)
    for i, (oda, x, y) in enumerate(asist):
        ek(f"asistan{i+1}", ["Merve", "Ceren", "Burcu", "Nil", "Oya", "Pelin", "Gizem", "İpek"][i],
           "Lab Asistanı", oda, x, y, "aksam" if i % 4 == 3 else "gunduz",
           ten=r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66"]), sac=r.choice(["1E1A18", "4A2C1E", "7A3B22", "C98D2C"]),
           sac_stil=r.choice(KADIN_SAC), ust="FAFBFF",
           ust2="2CC6A8" if oda == "lab_spot" else "8E7CF2", alt="34405A", gozluk=r.random() < 0.4,
           beden=r.choice(["ince", "normal", "genis"]), boy=r.choice(["kisa", "normal", "uzun"]))
    # 21 Eki (kullanıcı isteği): patron hariç herkes kadın — şık yazlık ofis kıyafetleri
    rk = random.Random(7)
    for i, p in enumerate(P):
        if p["kod"] == "patron":
            continue
        g = p["gorunum"]
        for x in ("sakal", "biyik", "kravat"):
            g.pop(x, None)
        if g.get("sac_stil") in (None, "kisa", "kel", "kivircik", "yan", "kep"):
            g["sac_stil"] = rk.choice(["uzun", "dalgali", "at_kuyrugu", "topuz"])
        g.update(kadin=True, etek=True, ruj=rk.choice(["B8475A", "C2566B", "9E3D52"]),
                 ayakkabi=rk.choice(["2A2420", "B5523F", "1E1A18", "7A4428"]))
        if g.get("desen") in ("ceket", "yelek", "kapsonlu"):
            g["desen"] = rk.choice(["ceket", None])
        if p["kod"] not in ("temizlik", "guvenlik", "cayci") and not str(p["kod"]).startswith(("asistan", "lab_")):
            if rk.random() < 0.6:
                g.update(askili=True, elbise=rk.random() < 0.5, desen=None)
        g["beden"] = rk.choice(["ince", "normal"])
    # 22 Eki (kullanıcı isteği): ofisin tatlı çifti Mete & Cüneyt + Mete'ye flört eden Cem — kadın döngüsünden SONRA
    # eklenir (erkek kalırlar; mevcut personelin rastgele görünümleri değişmez). Yalnız 10:00–16:00 kafe köşesinde.
    ek("mete", "Mete", "Veri Analisti", "koridor", 27, 12, "gunduz", ten="E2B08A", sac="4A2C1E", sac_stil="kisa",
       ust="3B6CE6", ust2="E9EEF5", alt="2A2F3A", beden="normal", ayakkabi="7A4428")
    ek("cuneyt", "Cüneyt", "Yazılım Mühendisi", "koridor", 28, 12, "gunduz", ten="D49F78", sac="1E1A18", sac_stil="yan",
       ust="E9EEF5", ust2="2D3F66", alt="34405A", desen="ceket", gozluk=True, sakal=True, boy="uzun", ayakkabi="2A2420")
    ek("cem", "Cem", "Pazarlama", "koridor", 30, 13, "gunduz", ten="C68E66", sac="7A3B22", sac_stil="kivircik",
       ust="F59A3B", ust2="2B2F36", alt="2A2F3A", desen="kapsonlu", beden="genis", ayakkabi="1E1A18")
    for p in P[-3:]:
        p["saat"] = list(ASK_SAAT)
    return P


AYAKTA = {"cayci", "temizlik", "guvenlik", "gozcu", "mete", "cuneyt", "cem"}   # masasız roller (koltuk = durduğu yer)
ASK_SAAT = (10, 16)                                        # Mete & Cüneyt & Cem ofiste: 10:00–16:00


def trader_gorunum(taraf: str, i: int) -> dict:
    """Trader'lar (21 Eki: hepsi kadın): ten, saç, kıyafet ve aksesuar çeşitli; taraf başına 24 görünüm."""
    r = random.Random(f"{taraf}{i}")
    ten = r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66", "A8714E", "EBBE98", "8D5A3B", "F3D2B5"])
    sac = r.choice(["1E1A18", "2A1F1A", "4A2C1E", "7A3B22", "C98D2C", "E8C46A", "B4507A", "D9A066", "5A2F1E"])
    g = {"ten": ten, "sac": sac, "kadin": True, "etek": True, "beden": r.choice(["ince", "normal"]),
         "boy": r.choice(["kisa", "normal", "normal", "uzun"]), "sac_stil": r.choice(["uzun", "dalgali", "at_kuyrugu", "topuz", "uzun"]),
         "alt": r.choice(["2A2F3A", "34405A", "6B4A3A", "1E1A18", "7A2E3E"]),
         "ayakkabi": r.choice(["2A2420", "B5523F", "1E1A18", "E2AE45"]), "gozluk": r.random() < 0.2,
         "kupe": r.random() < 0.5, "kolye": r.random() < 0.35, "ruj": r.choice(["B8475A", "C2566B", "9E3D52"])}
    if taraf == "spot":
        g.update(ust=r.choice(["2CC6A8", "F59A3B", "3B6CE6", "E2493B", "F07AA8", "1FB8B2", "B04A9A", "F6CB45"]),
                 ust2=r.choice(["FFFFFF", "2B2F36", "F6CB45"]), kulaklik=r.random() < 0.3,
                 desen=r.choice([None, None, "cizgili", "logo"]), askili=r.random() < 0.55)
    else:
        g.update(ust=r.choice(["E9EEF5", "2D3F66", "6B2F3A", "3A3F4A", "C9B79C", "F2E6E6", "7A2E3E"]),
                 ust2=r.choice(["E9EEF5", "2D3F66", "F2E6E6"]), desen=r.choice([None, "ceket", "ceket"]),
                 askili=r.random() < 0.4)
    if g.get("askili"):
        g["elbise"] = r.random() < 0.5
        g["desen"] = None
    return g


def plan() -> dict:
    nes: list[list] = []                         # [sprite, u0, v0, u1, v1, engel]

    def m(ad, x, y, engel=None):
        a, b = TABAN.get(ad, (1, 1))
        nes.append([ad, x, y, x + a, y + b, (ad not in ENGELSIZ) if engel is None else engel])

    def oturak(ad_masa, ad_koltuk, kx, ky):     # kişi (kx, ky) bize dönük, masa önünde (+gy)
        m(ad_koltuk, kx, ky)
        m(ad_masa, kx, ky + 1)

    def karsi(ad_masa, ad_koltuk, kx, ky):      # kişi (kx, ky) sırtı bize dönük, masa arkasında (−gy): ekranı görünür
        m(ad_koltuk, kx, ky)
        m(ad_masa, kx, ky - 1)

    def grup(x, y, masalar, karsilar, kol, kol_t, i):
        for j, dx in enumerate((0, 2)):
            oturak(masalar[(i * 2 + j) % len(masalar)], kol[(i + j) % len(kol)], x + dx, y)
            karsi(karsilar[(i * 2 + j) % len(karsilar)], kol_t[(i + j) % len(kol_t)], x + dx, y + 3)
    # ---- Makam (köşe ofis): kitaplıklar, kasa, patron masası + misafir koltukları, oturma köşesi
    m("kitaplik", 0, 0); m("kitaplik_2", 1, 0); m("kure", 6, 0); m("kasa", 7, 0); m("dolap", 8, 0); m("kupa", 9, 0)
    m("kitaplik_x", 0, 3); m("kitaplik_x", 0, 4)
    oturak("patron_masasi", "koltuk_deri", 4, 2)
    m("koltuk_t_deri", 4, 4); m("koltuk_t_deri", 5, 4)
    m("kanepe", 1, 6); m("sehpa", 1, 7); m("kanepe_tek", 3, 7); m("lamba", 0, 8)
    m("agac", 9, 7); m("bonsai", 7, 5); m("lamba", 9, 4)
    # ---- Sekreterlik
    m("dolap", 10, 0); m("dolap", 11, 0); m("kitaplik", 14, 0); m("yazici", 15, 2); m("bitki_2", 10, 5)
    oturak("masa_b", "koltuk", 12, 2)
    m("koltuk_kirmizi", 14, 5); m("koltuk_kirmizi", 15, 5)
    # ---- Finans
    m("dolap", 16, 0); m("tahta", 18, 0); m("kasa", 22, 0); m("kasa", 23, 0)
    oturak("masa_a", "koltuk_yesil", 17, 2)
    oturak("masa_c", "koltuk_yesil", 21, 2)
    karsi("masa_k_tablo", "koltuk_t_yesil", 18, 5)
    m("su", 16, 5); m("agac", 23, 5); m("bitki", 16, 6)
    # ---- Haberleşme: haber ekranları duvarda, ekip ekranlara dönük
    m("bitki_2", 24, 0); m("ekran_haber", 25, 0); m("ekran_dunya", 27, 0); m("anten", 30, 0)
    karsi("masa_k_haber", "koltuk_t_mavi", 25, 3)
    karsi("masa_k_kod", "koltuk_t_mavi", 28, 3)
    oturak("masa_laptop", "koltuk", 24, 4)
    m("kanepe_tek", 30, 4)
    # ---- Denetim · sunucu odası (masif duvar)
    for x in (31, 32, 33, 35, 36):
        m("sunucu", x, 0)
    oturak("masa_a", "koltuk", 34, 3)
    karsi("masa_k_kod", "koltuk_t_gri", 31, 5)
    m("dolap", 36, 6); m("yazici", 35, 7)
    # ---- Arşiv (masif duvar)
    for i, x in enumerate(range(37, 42)):
        m("kitaplik" if i % 2 else "kitaplik_2", x, 0)
    oturak("masa_ceviz", "koltuk", 39, 2)
    m("kutular", 37, 3); m("kutular_2", 41, 3)
    # ---- Kaldıraç trading masası: ekran duvarı + ekrana dönük iki sıra işlem masası
    for x, ic in ((43, "mum"), (45, "isi"), (47, "cizgi"), (49, "sayi"), (51, "dunya")):
        m(f"ekran_{ic}", x, 0)
    for (x, y), md in zip(((43, 3), (46, 3), (49, 3), (44, 6), (47, 6), (50, 6)),
                          ("masa_trade1", "masa_trade2", "masa_trade3", "masa_trade2", "masa_trade3", "masa_trade1")):
        karsi(md, "koltuk_t_mor" if x % 2 else "koltuk_t_file", x, y)
    m("su", 53, 5); m("bitki", 53, 8); m("kahve", 42, 9); m("bitki_2", 42, 7)
    # ---- Spot trading masası
    for x, ic in ((1, "mum"), (4, "cizgi"), (7, "isi")):
        m(f"ekran_{ic}", x, 10)
    for (x, y), md in zip(((1, 13), (4, 13), (7, 13), (2, 16), (5, 16), (8, 16)),
                          ("masa_trade1", "masa_trade3", "masa_trade2", "masa_trade2", "masa_trade1", "masa_trade3")):
        karsi(md, "koltuk_t_mavi" if x % 2 else "koltuk_t_file", x, y)
    m("sunucu", 11, 10); m("su", 10, 10); m("bitki", 11, 17)
    # ---- Laboratuvarlar (cam): müdür masası + 4 tezgâh, sunucular
    oturak("masa_beyaz", "koltuk_yesil", 18, 11)
    oturak("lab_tezgah", "koltuk", 15, 13); oturak("lab_tezgah_2", "koltuk", 18, 14)
    oturak("lab_tezgah_2", "koltuk", 15, 16); oturak("lab_tezgah", "koltuk", 18, 17)
    m("sunucu", 20, 10); m("yazici", 14, 10); m("dolap", 20, 13); m("su", 14, 18)
    oturak("masa_beyaz", "koltuk_mor", 35, 11)
    oturak("lab_tezgah", "koltuk", 32, 12); oturak("lab_tezgah_2", "koltuk", 32, 15)
    oturak("lab_tezgah_2", "koltuk", 35, 14); oturak("lab_tezgah", "koltuk", 35, 16)
    m("sunucu", 37, 10); m("sunucu", 37, 11); m("bitki", 37, 17); m("su", 31, 17)
    # ---- Mutfak · kafe (açık): tezgâh, otomat, iki masa
    m("kahve", 22, 10); m("semaver", 23, 10); m("su", 24, 10); m("otomat", 26, 10); m("cop", 27, 10); m("dolap", 29, 10)
    m("toplanti", 23, 13); m("tabure", 22, 13); m("tabure", 22, 14); m("tabure", 25, 13)
    m("toplanti", 26, 14); m("tabure", 28, 14); m("tabure", 28, 15); m("tabure", 26, 16)
    m("bitki", 29, 17); m("bitki_2", 22, 17)
    # ---- Ortak çalışma alanı (koridor ortası)
    m("kanepe_yesil", 22, 21); m("sehpa", 22, 22); m("kanepe_mor", 31, 21); m("sehpa", 31, 22)
    m("tahta", 26, 20); m("bitki", 19, 20); m("bonsai", 28, 25); m("agac", 36, 23); m("bitki_2", 18, 25)
    # ---- Spot trader açık ofisi: 5 grup + dinlenme köşesi
    for i, g in enumerate(SPOT_GRUP):
        grup(*g, SPOT_MASALAR, ["masa_k_mum", "masa_k_cizgi", "masa_kb_kod", "masa_k_isi", "masa_kb_tablo"],
             SPOT_KOLTUK, ["koltuk_t_mavi", "koltuk_t_file", "koltuk_t_yesil"], i)
    m("ekran_cizgi", 14, 27); m("kanepe", 13, 31); m("sehpa", 13, 32); m("kanepe_tek", 15, 31)
    m("agac", 16, 33); m("bitki", 17, 20); m("kahve", 0, 26); m("yazici", 17, 26); m("bitki_2", 0, 33)
    # ---- Kaldıraç trader açık ofisi: 4 grup + ayakta toplantı + dinlenme
    for i, g in enumerate(KAL_GRUP):
        grup(*g, KAL_MASALAR, ["masa_kb_cizgi", "masa_k_mum", "masa_kb_tablo", "masa_k_isi"],
             KAL_KOLTUK, ["koltuk_t_mor", "koltuk_t_deri", "koltuk_t_file"], i)
    m("toplanti", 51, 12); m("ekran_sayi", 46, 23); m("kanepe_mor", 52, 22); m("bitki", 41, 24); m("agac", 53, 17)
    # ---- Lobi · resepsiyon (giriş ön cephede)
    m("logo_pano", 42, 26); oturak("resepsiyon", "koltuk", 43, 27)
    m("kanepe", 37, 30); m("sehpa", 37, 31); m("kanepe_tek", 39, 31); m("koltuk_kirmizi", 37, 32)
    m("agac", 36, 26); m("agac", 49, 26); m("bonsai", 48, 32); m("bitki", 36, 33); m("ekran_haber", 47, 26)
    # ---- Toplantı odaları, WC, depo
    m("toplanti", 22, 29); m("toplanti", 24, 29)
    for x in (22, 23, 24, 25):
        m("koltuk", x, 28); m("koltuk_t_mavi", x, 31)
    m("ekran_cizgi", 26, 27); m("bitki", 27, 33)
    m("toplanti", 29, 29); m("koltuk", 30, 28); m("koltuk_t_mavi", 29, 31)
    m("dolap", 32, 33); m("cop", 35, 30); m("su", 35, 33)
    m("kutular", 52, 27); m("kutular_2", 53, 28); m("dolap", 53, 31); m("yazici", 51, 33); m("kutular", 52, 32)
    # ---- koridor
    m("bitki", 15, 8); m("cop", 30, 8); m("su", 41, 7); m("bitki", 38, 25); m("bitki_2", 12, 19)
    # ---- ızgara
    yurur = [[1] * W for _ in range(H)]
    for ad, u0, v0, u1, v1, engel in nes:
        if engel:
            for y in range(max(0, v0), min(H, v1)):
                for x in range(max(0, u0), min(W, u1)):
                    yurur[y][x] = 0
    # duvarlar: kapalı mekânın sınır kenarları (kapılar hariç); [yon, k, i, tur] — 'y' kenarı gy=k karo gx=i,
    # 'x' kenarı gx=k karo gy=i; tur 'cam' (alçak bölme + cam) | 'duvar' (masif iç duvar)
    hucre = {}
    for kod, ad, x0, y0, x1, y1, z in ODALAR + EK_MEKAN:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                hucre[(x, y)] = kod
    kapi = {(kod, x, y, d) for kod, lst in KAPILAR.items() for x, y, d in lst}
    kenar_d = {}
    for kod, ad, x0, y0, x1, y1, z in ODALAR + EK_MEKAN:
        tur = DUVAR_TUR.get(kod)
        if not tur:
            continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for dx, dy, d in ((1, 0, "u+"), (-1, 0, "u-"), (0, 1, "v+"), (0, -1, "v-")):
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < W and 0 <= ny < H) or hucre.get((nx, ny)) == kod or (kod, x, y, d) in kapi:
                        continue
                    komsu = hucre.get((nx, ny))
                    if komsu and any((komsu, nx, ny, ters) in kapi for ters in ({"u+": "u-", "u-": "u+", "v+": "v-", "v-": "v+"}[d],)):
                        continue
                    anahtar = ("x", max(x, nx), y) if dx else ("y", max(y, ny), x)
                    onceki = kenar_d.get(anahtar)
                    kenar_d[anahtar] = "duvar" if "duvar" in (tur, onceki) else tur
    kenar = [[k[0], k[1], k[2], t] for k, t in sorted(kenar_d.items())]
    personel = _personel()
    gecis = _gecis(yurur, kenar)
    erisim = _bfs(yurur, gecis, GIRIS)
    hedefler = [tuple(p["koltuk"]) for p in personel] + [tuple(k[:2]) for v in koltuklar().values() for k in v]
    kopuk = [h for h in hedefler if h not in erisim]
    assert not kopuk, f"ulaşılamayan koltuk: {kopuk}"
    noktalar = {"cikis": list(GIRIS), "cay": [23, 11], "kahve": [22, 11], "su": [24, 11], "otomat": [26, 11],
                "wc": [33, 31], "bekleme": [39, 29], "pencere_makam": [1, 2], "sekreter_ziyaret": [14, 2],
                "toplanti": [[22, 28], [23, 28], [24, 31]]}
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        en = min(((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) in erisim),
                 key=lambda p: abs(p[0] - cx) + abs(p[1] - cy))
        noktalar[f"oda_{kod}"] = list(en)
    return {"w": W, "h": H, "tw": TW, "th": TH, "duvar": DUVAR, "ox": OX, "oy": OY, "gen": GEN, "yuk": YUK,
            "odalar": [{"kod": k, "ad": a, "x0": x0, "y0": y0, "x1": x1, "y1": y1} for k, a, x0, y0, x1, y1, _ in ODALAR],
            "nesne": nes, "kenar": kenar, "yurur": yurur, "gecis": gecis, "personel": personel, "koltuk": koltuklar(),
            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM, "gorus": _gorus(False), "gorus_tam": _gorus(True),
            "cift_sira": cift_sira(personel)}


def cift_sira(personel=None) -> list[str]:
    """Patronun akşam birlikte çıktığı kadınların sırası (gündüz vardiyası, masası olan; kod sırasıyla)."""
    personel = personel or _personel()
    return sorted(p["kod"] for p in personel if p["gorunum"].get("kadin") and p["vardiya"] == "gunduz"
                  and p["kod"] not in AYAKTA)


def gun_no(ts: float | None = None) -> int:
    """Yerel takvim günü sayısı (JS: Math.floor((Date.now() − tzOffset·60000) / 86400000) ile aynı)."""
    import datetime as _dt
    d = _dt.datetime.fromtimestamp(ts) if ts else _dt.datetime.now()
    return (d.date() - _dt.date(1970, 1, 1)).days


def cift(gun: int | None = None) -> str | None:
    """O günün akşamı patronla çıkan kadın (sabah = bir önceki günün çifti)."""
    sira = cift_sira()
    return sira[(gun if gun is not None else gun_no()) % len(sira)] if sira else None


def _gorus(tam: bool) -> list[int]:
    """Panelin sığdıracağı dünya kutusu (px): bina + giriş meydanı; tam=True ayrıca otopark."""
    pts = [_Pz(0, 0, DUVAR + 14), _Pz(W, 0), _Pz(0, H), _Pz(W, H), _Pz(38, H + 7), _Pz(49, H + 7)]
    if tam:
        pts += [_Pz(28, H + 27), _Pz(68, H + 27), _Pz(68, H + 10)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs) - 12, min(ys) - 4, max(xs) + 12, max(ys) + 10]


def _gecis(yurur, kenar) -> list[list[int]]:
    """Karo başına geçiş maskesi: bit0 sağ(+gx) · bit1 sol(−gx) · bit2 alt(+gy) · bit3 üst(−gy) kapalı."""
    g = [[0] * W for _ in range(H)]
    for yon, k, i, *_ in kenar:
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


SUS_Y = [(1.4, 2.4, "resim"), (5.2, 6.0, "altin"), (12.6, 13.8, "pano"), (20.6, 21.4, "saat"), (29.0, 29.8, "poster"),
         (34.0, 34.8, "saat"), (39.4, 40.4, "haber")]
PENCERE_X = (0.6, 5.6, 13.0, 16.6, 20.2, 27.6, 31.0)       # gx=0 duvarı (kitaplıkların arkası boş)


def _pencere_yerleri() -> list[float]:
    """gy=0 duvarındaki pencerelerin u başlangıçları (duvar süsleri önce yer ayırır, pencereler boşluklara)."""
    dolu = [(a - 0.3, b + 0.3) for a, b, _ in SUS_Y]
    out = []
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        if y0 != 0:
            continue
        u = x0 + 0.6
        while u + 1.9 <= x1 + 0.8:
            if not any(a < u + 1.9 and u < b for a, b in dolu):
                out.append(u)
                u += 2.9
            else:
                u += 0.5
    return out


def _zemin_doku(im: Image.Image, tur: dict):
    """24 Eki v4: zemin malzemesi (ızgaradan): parke = kayık tahta + tahta tonu + uç derzi + damar; halı = lif;
    taş/mermer = karo tonu + damar; vinil/karo = hafif ton."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    kz = _HDK[0]
    u, v = doku.iso_uv(w, h, OX * kz, OY * kz)
    u, v = u / kz, v / kz
    iu, iv = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    ic = (iu >= 0) & (iu < W) & (iv >= 0) & (iv < H) & (a[..., 3] > 0)
    adlar = sorted(set(tur.values()))
    idx = {n: i for i, n in enumerate(adlar)}
    M = np.full((H, W), -1, np.int32)
    for (x, y), z in tur.items():
        M[y, x] = idx[z]
    mat = np.full((h, w), -1, np.int32)
    mat[ic] = M[iv[ic], iu[ic]]

    def m_(*ad):
        return np.isin(mat, [idx[x] for x in ad if x in idx])
    rng = np.random.default_rng(31)
    ince = rng.normal(0, 1, (h, w)).astype(np.float32)
    f = np.ones((h, w), np.float32)
    sira = np.floor(v * 4)
    kay = doku.hash2(sira, sira * 0 + 3, 9) * 1.6
    seg = np.floor((u + kay) / 1.6)
    ton = doku.hash2(sira, seg, 4)
    uc = np.mod(u + kay, 1.6) < 0.035
    damar = doku.gurultu(w, h, 1.2 * kz, 33)
    f = np.where(m_("parke", "parke_koyu"), (0.86 + 0.24 * ton) * np.where(uc, 0.8, 1.0) * (0.95 + 0.1 * damar), f)
    f = np.where(m_("mavi_hali", "mor_hali", "halifleks"), 0.93 + 0.1 * doku.gurultu(w, h, 2.5 * kz, 35) + 0.04 * ince, f)
    kton = doku.hash2(iu, iv, 6)
    dm = np.abs(doku.fbm(w, h, 70 * kz, 37, 3) - 0.5) < 0.009
    f = np.where(m_("tas", "lav_buyuk", "lav"), (0.95 + 0.07 * kton) * np.where(dm, 0.96, 1.0) * (1 + 0.012 * ince), f)
    f = np.where(m_("beyaz", "nane", "lila", "gri", "turkuaz", "koridor"), (0.97 + 0.05 * kton) * (1 + 0.015 * ince), f)
    a[..., :3] = np.clip(a[..., :3] * f[..., None], 0, 255)
    im.paste(Image.fromarray(a.astype(np.uint8), "RGBA"))


def _duvar_doku(im: Image.Image, camlar: list):
    """Duvar sıvası (ince gürültü + altta koyulaşan ışık) ve pencere camı (yukarı doğru aydınlanan gökyüzü)."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    kz = _HDK[0]
    X, Y = np.meshgrid((np.arange(w, dtype=np.float32) + 0.5) / kz, (np.arange(h, dtype=np.float32) + 0.5) / kz)
    z_y = OY + (X - OX) / 16 * 8 - Y                         # gy=0 duvarı (u = (X−OX)/16)
    z_x = OY - (X - OX) / 16 * 8 - Y                         # gx=0 duvarı (v = −(X−OX)/16)
    sv = doku.gurultu(w, h, 2.2 * kz, 41)
    rgb = a[..., :3]

    def es(c):
        return (rgb[..., 0] == c[0]) & (rgb[..., 1] == c[1]) & (rgb[..., 2] == c[2]) & (a[..., 3] > 0)
    for c, z in ((K["duvar_a"], z_y), (K["duvar_b"], z_x)):
        m = es(c)
        f = 0.88 + 0.14 * np.clip(z / DUVAR, 0, 1) + 0.03 * (sv - 0.5)
        rgb[m] = rgb[m] * f[m][:, None]
    for c, z in [(c, z_y) for c in camlar] + [(koyu(c, 0.93), z_x) for c in camlar]:
        m = es(c)
        f = 0.88 + 0.22 * np.clip((z - 18) / 24, 0, 1)
        rgb[m] = rgb[m] * f[m][:, None]
    a[..., :3] = np.clip(rgb, 0, 255)
    im.paste(Image.fromarray(a.astype(np.uint8), "RGBA"))


def zemin_ciz(p: dict, vakit: str) -> Image.Image:
    """Zemin + arka duvarlar + pencereler. _HDK > 1 iken o ölçekte (1× koordinatlar vekille ölçeklenir)."""
    kz = _HDK[0]
    im = Image.new("RGBA", (GEN * kz, YUK * kz), (0, 0, 0, 0))
    d = _ciz(im)

    def poli(nok, renk):
        d.polygon([_Pz(*n) for n in nok], fill=renk)

    def cizgi(a, b, renk):
        d.line([_Pz(*a), _Pz(*b)], fill=renk)
    # ön kenar dilimleri (kesit tabanı)
    poli([(0, H, 0), (W, H, 0), (W, H, -KENAR), (0, H, -KENAR)], hx("A7ABD6"))
    poli([(W, 0, 0), (W, H, 0), (W, H, -KENAR), (W, 0, -KENAR)], hx("8C90C2"))
    poli([(0, H, -KENAR + 3), (W, H, -KENAR + 3), (W, H, -KENAR), (0, H, -KENAR)], hx("8C90C2"))
    # zemin karoları
    tur = {(x, y): "koridor" for x in range(W) for y in range(H)}
    for kod, ad, x0, y0, x1, y1, z in ODALAR + EK_MEKAN:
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
        elif z in ("lav_buyuk", "tas"):
            if x % 2 == 0:
                cizgi((x, y), (x, y + 1), cz)
            cizgi((x, y), (x + 1, y), cz)
        else:
            cizgi((x, y), (x + 1, y), cz)
            cizgi((x, y), (x, y + 1), cz)
    _zemin_doku(im, tur)
    # pencerelerden içeri düşen ışık (gündüz sıcak beyaz, akşam turuncu ve uzun; gece yok)
    if vakit != "gece":
        isik = Image.new("RGBA", im.size, (0, 0, 0, 0))
        idr = _ciz(isik)
        renk = (255, 244, 212, 44) if vakit == "gun" else (255, 168, 104, 50)
        uz = 2.0 if vakit == "gun" else 3.2
        for u in _pencere_yerleri():
            idr.polygon([_Pz(u + .2, .15), _Pz(u + 1.7, .15), _Pz(u + 1.7 + uz * .55, uz), _Pz(u + .2 + uz * .55, uz)], fill=renk)
        for v0 in PENCERE_X:
            idr.polygon([_Pz(.15, v0 + .2), _Pz(.15, v0 + 1.8), _Pz(uz, v0 + 1.8 + uz * .55), _Pz(uz, v0 + .2 + uz * .55)], fill=renk)
        im.alpha_composite(isik.filter(ImageFilter.GaussianBlur(2.2 * kz)))
    # halılar (zemin süsü)
    for u0, v0, u1, v1, c in ((3.4, 1.5, 7.2, 5.6, hx("9E5446")), (0.6, 5.6, 4.6, 8.6, hx("5E8A6A")),
                              (11.5, 1.5, 14.6, 4.6, hx("55709A")), (24.4, 1.6, 30.4, 4.6, hx("4D918D")),
                              (21.6, 20.6, 25.4, 23.6, hx("B9935A")), (30.6, 20.6, 34.4, 23.6, hx("76648F")),
                              (12.5, 30.4, 16.6, 33.0, hx("5E8A6A")), (36.6, 29.6, 41.4, 33.0, hx("55709A")),
                              (21.5, 28.5, 26.5, 31.5, hx("6B7488")), (50.6, 11.6, 53.6, 14.4, hx("B9935A")),
                              (42.2, 32.0, 44.8, 33.0, hx("4A4E5C"))):
        poli([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], c)
        poli([(u0 + .25, v0 + .25), (u1 - .25, v0 + .25), (u1 - .25, v1 - .25), (u0 + .25, v1 - .25)], acik(c, 0.18))
        cizgi((u0 + .25, v0 + .25), (u1 - .25, v0 + .25), koyu(c, 0.9))
    # nesne gölgeleri: ayrı katmanda, üstüne bindirilir (RGBA resme doğrudan çizim pikseli saydam yapıyordu)
    gk = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = _ciz(gk)
    for ad, u0, v0, u1, v1, engel in p["nesne"]:
        if ad.startswith("koltuk"):
            continue
        gd.polygon([_Pz(*n) for n in [(u0 + .15, v0 + .2), (u1 + .12, v0 + .2), (u1 + .12, v1 + .14), (u0 + .15, v1 + .14)]],
                   fill=K["golge"])
    # 24 Eki v4: duvar dibi ve bölme dibi ortam gölgesi (köşeler kararır), sonra hepsi yumuşatılır
    for i, al_ in enumerate((30, 20, 12)):
        o = 0.2 * (i + 1)
        gd.polygon([_Pz(0, 0), _Pz(W, 0), _Pz(W, o), _Pz(0, o)], fill=(20, 24, 40, al_))
        gd.polygon([_Pz(0, 0), _Pz(o, 0), _Pz(o, H), _Pz(0, H)], fill=(20, 24, 40, al_))
    for yon, k, i_, tur_ in p["kenar"]:
        if yon == "y":
            gd.polygon([_Pz(i_, k - .14), _Pz(i_ + 1, k - .14), _Pz(i_ + 1, k + .24), _Pz(i_, k + .24)], fill=(20, 24, 40, 24))
        else:
            gd.polygon([_Pz(k - .14, i_), _Pz(k + .24, i_), _Pz(k + .24, i_ + 1), _Pz(k - .14, i_ + 1)], fill=(20, 24, 40, 24))
    im.alpha_composite(gk.filter(ImageFilter.GaussianBlur(1.1 * kz)))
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
    # duvar süsleri önce yer ayırır, pencereler aradaki boşluklara dizilir
    sus_y = SUS_Y
    for u in _pencere_yerleri():
        pencere_y(u, u + 1.9)
    for v0 in PENCERE_X:
        pencere_x(v0, v0 + 2.0)
    def cerceve_y(u0, u1, z0, z1, ic, c=None):
        poli([(u0, 0, z0), (u1, 0, z0), (u1, 0, z1), (u0, 0, z1)], c or hx("E58A3A"))
        poli([(u0 + .07, 0, z0 + 2), (u1 - .07, 0, z0 + 2), (u1 - .07, 0, z1 - 2), (u0 + .07, 0, z1 - 2)], ic)

    def saat(cx, cy):
        d.ellipse([cx - 6, cy - 7, cx + 6, cy + 7], fill=hx("F26B3A"))
        d.ellipse([cx - 4, cy - 5, cx + 4, cy + 5], fill=K["beyaz"])
        d.line([cx, cy, cx, cy - 4], fill=K["koyu"])
        d.line([cx, cy, cx + 3, cy + 1], fill=K["koyu"])
    for a, b, tur in sus_y:
        if tur == "resim":
            cerceve_y(a, b, 22, 38, hx("F6E7C1"))
            cizgi((a + .15, 0, 26), (b - .15, 0, 34), K["kirmizi"])
        elif tur == "altin":
            cerceve_y(a, b, 24, 38, hx("9FD8F5"), K["altin"])
        elif tur == "pano":
            cerceve_y(a, b, 20, 34, hx("E9D3A8"), hx("B5703C"))
            for du, z, c in ((0.2, 30, K["sari"]), (0.6, 26, K["pembe"]), (0.9, 29, K["turkuaz"])):
                poli([(a + du, 0, z), (a + du + .2, 0, z), (a + du + .2, 0, z - 4), (a + du, 0, z - 4)], c)
        elif tur == "poster":
            cerceve_y(a, b, 22, 36, hx("FFFFFF"), hx("C9CED9"))
            for i, c in enumerate((K["yesil"], K["kirmizi"], K["yesil"])):
                u_ = a + 0.15 + i * .2
                poli([(u_, 0, 25), (u_ + .12, 0, 25), (u_ + .12, 0, 28 + i * 3), (u_, 0, 28 + i * 3)], c)
        elif tur == "haber":
            cerceve_y(a, b, 22, 36, hx("1E2340"), hx("3A3F55"))
            cizgi((a + .15, 0, 26), (b - .15, 0, 32), K["sari"])
        elif tur == "saat":
            saat(*_Pz((a + b) / 2, 0, 38))
    saat(*_Pz(0, 4.3, 38))
    saat(*_Pz(0, 26.2, 38))
    _duvar_doku(im, cam[:2])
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


def _hd_son(s) -> tuple:
    """HD geçişindeki S -> (HD_IC ölçekli resim, çapa x, çapa y)."""
    if getattr(s, "_son", False):
        return s.im, s.ax, s.ay
    im = s.im.resize((s.w1 * HD_IC, s.h1 * HD_IC), Image.LANCZOS) if s.k != HD_IC else s.im
    return im, s.ox * HD_IC, s.oy * HD_IC


def _hd_ozel(ad: str):
    """Örnekte (Spot Masası) onaylanan özel HD çizimler (hd_ic, 3×) -> HD_IC ölçeğine. Karşılığı yoksa None."""
    from . import hd as _hdn
    from . import hd_ic as HI
    from .doku import HD as _HD3
    _hdn.GOLGE_ACIK[0] = False                   # bina içi: nesne gölgesini zemin çizer (çift gölge olmasın)
    try:
        return _hd_ozel_ic(ad, HI, _HD3)
    finally:
        _hdn.GOLGE_ACIK[0] = True


def _hd_ozel_ic(ad, HI, _HD3):
    KR = {"koltuk_t_mavi": (77, 110, 158), "koltuk_t_mor": (122, 104, 168), "koltuk_t_file": (52, 58, 72),
          "koltuk_t_yesil": (76, 143, 98), "koltuk_t_deri": (122, 68, 40), "koltuk_t_gri": (126, 134, 143)}
    taban = ad[:-2] if ad.endswith("_2") else ad
    if ad.startswith("masa_trade"):
        r = HI.masa_islem({"masa_trade1": ("mum", "isi", "sayi"), "masa_trade2": ("cizgi", "mum", "sayi"),
                           "masa_trade3": ("isi", "cizgi", "sayi")}[ad], tohum=int(ad[-1]))
    elif ad in KR:
        r = HI.koltuk_ters(KR[ad], file=ad == "koltuk_t_file")
    elif taban.startswith("ekran_") and taban.split("_")[1] in ("mum", "cizgi", "isi", "sayi", "dunya", "haber"):
        r = HI.buyuk_ekran(taban.split("_")[1], tohum=3 + (7 if ad.endswith("_2") else 0))
    elif ad in ("sunucu", "sunucu_2"):
        r = HI.sunucu(7 if ad == "sunucu" else 8)
    elif ad == "su":
        r = HI.su()
    elif ad == "bitki":
        r = HI.bitki()
    else:
        return None
    im, ax, ay = r
    f = HD_IC / _HD3
    return im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS), ax * f, ay * f


class _HdParca:
    def __init__(self, im, ax, ay):
        self.im, self.ox, self.oy = im, ax, ay


_KAYNAK_YOL = os.environ.get("ETRE_KAYNAK_YOL", "")   # isteğe bağlı dış kaynak kapısı modülü; boşsa kapalı


def _kaynak_kapisi():
    """Makine çapında kaynak kapısı (youtube-classic/_cekirdek/cekirdek/kaynak.py, kanal oturumunun modülü; yalnız stdlib +
    ctypes). Yoksa ya da yüklenemezse None (EtreV2 tek başına çalışmaya devam eder)."""
    if not _KAYNAK_YOL:
        return None
    try:
        import sys as _sys
        if _KAYNAK_YOL not in _sys.path:
            _sys.path.append(_KAYNAK_YOL)          # append: kendi paketlerimizi gölgelemesin
        from cekirdek import kaynak
        return kaynak
    except Exception:  # noqa: BLE001
        return None


def uret_hd(p: dict, hedef: Path, kaydet, yaz, paralel: bool = False) -> dict:
    """HD geçişi: mobilya + bölme/duvar + insan kareleri (izo_atlas_hd.webp/.json) ve zemin (izo_zemin_*_hd.webp)."""
    kars = {x["kod"]: x["gorunum"] for x in p["personel"]}
    for taraf in ("spot", "kaldirac"):
        for i in range(24):
            kars[f"t{taraf[0]}{i}"] = trader_gorunum(taraf, i)
    if paralel:                                      # insan karelerini çekirdeklere dağıt (disk önbelleğine)
        from .karakter3d import isci_hd, ONBELLEK, anahtar
        from concurrent.futures import ProcessPoolExecutor
        isler = [(g, gor, poz, k) for g in kars.values() for gor, poz, k in KARELER]
        eksik = [a for a in isler if not (ONBELLEK / "S2hd" / f"{anahtar(*a, 2, True)}.png").exists()]
        kay = _kaynak_kapisi()
        # kapı yoksa: 50'den çok eksik karede havuz kurulmaz (kareler aşağıda tek süreçte, yavaş ama hafif çizilir)
        isler = [] if (kay is None and len(eksik) > 50 and not os.environ.get("ETRE_AGIR_URETIM")) else eksik
        # 24 Eki: 16 işçi 16 GB'lık makinede belleği bitirdi (08:54 ~8,5 GB; makine çapında ani kapanmalarla aynı gün)
        # -> en fazla 2 işçi; havuz kapının İÇİNDE kurulur (işçiler aynı iş nesnesinde: ortak bellek tavanı, BELOW_NORMAL,
        # makine çapında tek ağır-CPU yuvası). Ölçüm: işçi ~0,65 GB özel bellek -> 2 işçi + ana süreç ~2,5 GB, bildirilen 3.
        if isler:
            kapi = kay.is_("agir_cpu", bellek_gb=3, ad="etre hd gorsel") if kay else contextlib.nullcontext()
            with kapi:
                with ProcessPoolExecutor(max_workers=2) as ex:
                    list(ex.map(isci_hd, isler, chunksize=8))
    parca = []
    _HDK[0] = HD_IC * HD_SS
    try:
        for ad, f in MOBILYA.items():
            r = _hd_ozel(ad) or _hd_son(f())
            parca.append((f"m_{ad}", _HdParca(*r)))
        for yon in ("x", "y"):
            parca.append((f"b_{yon}", _HdParca(*_hd_son(bolme(yon)))))
            parca.append((f"d_{yon}", _HdParca(*_hd_son(iki_duvar(yon)))))
        for kod, g in kars.items():
            for gor, poz, k in KARELER:
                parca.append((f"k_{kod}_{kare_adi(gor, poz, k)}", _HdParca(*_hd_son(insan(g, gor, poz, k)))))
    finally:
        _HDK[0] = 1
    im, yer = _atlas(parca, gen=4096)
    kaydet(im, "izo_atlas_hd.webp")
    yaz(json.dumps(yer, separators=(",", ":")), "izo_atlas_hd.json")
    _HDK[0] = HD_IC
    try:
        for v in ("gun", "aksam", "gece"):
            kaydet(zemin_ciz(p, v), f"izo_zemin_{v}_hd.webp")
    finally:
        _HDK[0] = 1
    return {"atlas_hd": f"{im.width}x{im.height}", "hd_parca": len(yer)}


def uret(hedef: Path = WEB, paralel: bool = False) -> dict:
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
        s = iki_duvar(yon)
        s.im = kontur(s.im, hx("A69F88"))
        parca.append((f"d_{yon}", s))
    kars = {x["kod"]: x["gorunum"] for x in p["personel"]}
    for taraf in ("spot", "kaldirac"):
        for i in range(24):
            kars[f"t{taraf[0]}{i}"] = trader_gorunum(taraf, i)
    for kod, g in kars.items():
        for gor, poz, k in KARELER:
            parca.append((f"k_{kod}_{kare_adi(gor, poz, k)}", insan(g, gor, poz, k)))
    for i, c in enumerate(ARABA_RENK):                       # 24 Eki: hareketli trafik (iki yön; ayna ile ±gy)
        for yon, ters in (("ileri", False), ("geri", True)):
            s = araba(hx(c), ters=ters)
            s.im = kontur(s.im, s._kontur, 70)
            parca.append((f"a_{i}_{yon}", s))
    for yon, ters in (("ileri", False), ("geri", True)):
        s = araba(hx("F6C21A"), lambo=True, ters=ters)
        s.im = kontur(s.im, s._kontur, 70)
        parca.append((f"a_lambo_{yon}", s))
    im, yer = _atlas(parca)
    hedef.mkdir(parents=True, exist_ok=True)
    # atomik yazım: önce geçici dosya, sonra yerine (motor ve panel yarım dosya okumasın; iki üretici çakışmasın)
    def kaydet(resim, ad):
        gec = hedef / f".{ad}.{os.getpid()}.tmp"
        if ad.endswith("_hd.webp"):                  # HD atlas/zemin: saydamlıklı WebP (kayıplı q90)
            resim.save(gec, "WEBP", quality=90, method=5)
        elif ad.endswith(".webp"):                   # 24 Eki v4: dokulu dış resim PNG'de ~10 MB; WebP q90 ~1,5 MB (opak)
            resim.convert("RGB").save(gec, "WEBP", quality=90, method=6)
        else:
            resim.save(gec, "PNG", optimize=True)
        os.replace(gec, hedef / ad)

    def yaz(metin, ad):
        gec = hedef / f".{ad}.{os.getpid()}.tmp"
        gec.write_text(metin, encoding="utf-8")
        os.replace(gec, hedef / ad)
    kaydet(im, "izo_atlas.png")
    yaz(json.dumps(yer, separators=(",", ":")), "izo_atlas.json")
    for v in ("gun", "aksam", "gece"):
        kaydet(zemin_ciz(p, v), f"izo_zemin_{v}.png")
    kaydet(dis_ciz(), "izo_dis.webp")
    if DIS_TG:
        kaydet(DIS_TG[0], "izo_dis_tg.webp")
    for eski in ("izo_dis.png", "izo_dis_tg.png"):
        (hedef / eski).unlink(missing_ok=True)
    # HD ağaç atlası (çapa = gövde dibi, HD px)
    class _Hd:
        def __init__(self, im, ax, ay):
            self.im, self.ox, self.oy = im, ax, ay
    ag_im, ag_yer = _atlas([(ad_, _Hd(im_, ax_, ay_)) for ad_, (im_, ax_, ay_) in _hd_tum().items()], gen=2048)
    kaydet(ag_im, "izo_hd.png")
    (hedef / "izo_agac.png").unlink(missing_ok=True)
    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI, "hd": doku.HD, "hd_atlas": ag_yer}
    sonuc_hd = uret_hd(p, hedef, kaydet, yaz, paralel)
    p["ic_hd"] = HD_IC
    yaz(json.dumps(p, ensure_ascii=False, separators=(",", ":")), "izo.json")
    _ON.clear()
    return {"atlas": f"{im.width}x{im.height}", "parca": len(yer), "nesne": len(p["nesne"]), "kenar": len(p["kenar"]),
            **sonuc_hd}



# ======================================================================= dış mekân (bahçe + otopark)
DX, DY = 760, 640                       # dış resmin bina dünyasına göre payı (px)
ARABA_RENK = ["2E6BD6", "E2493B", "F4F4F4", "2B2F36", "1FA5A0", "9AA0AE", "2E5E3A", "7A2E2E"]
DIS_BILGI: dict = {}                    # 24 Eki: panel için lamba konumları + yol geometrisi (dis_ciz doldurur)


_DOGAL = [0]                           # dış doğa sprite sayacı (çeşitlilik tohumu; dis_ciz başında sıfırlanır)


def _dogal_s(im: Image.Image, ax: int, ay: int, R: float) -> S:
    """doku.* çıktısını S'ye sar: gövde dibi = P(0.5, 0.5). Kontursuz (gerçekçi), yumuşak yer gölgesi dis_ciz'de."""
    s = S(im.width, im.height, ax, ay - 8)
    s.im = im
    s._dogal = True
    s._golge = R
    return s


_HD_HAVUZ: list = []                   # (tür, HD resim, gövde dibi x, y, taç yarıçapı) — 4 tür × 8 varyant
DIS_TG: list = []                      # [Telegram için ağaçları işlenmiş dış resim] (dis_ciz doldurur)


def _hd_havuz() -> list:
    if not _HD_HAVUZ:
        for tur in (0, 1, 2, 3):
            for i in range(8):
                im, ax, ay, R = doku.agac_hd(tur, 1000 * tur + 97 * i + 5, boy=1.06 + 0.035 * i)
                _HD_HAVUZ.append((tur, im, ax, ay, R))
    return _HD_HAVUZ


_HD_TUM: dict = {}                     # ad -> (HD resim, çapa x, çapa y): ağaçlar + araba/lamba/bank/çeşme


def _hd_tum() -> dict:
    if not _HD_TUM:
        for i, (_, im, ax, ay, _) in enumerate(_hd_havuz()):
            _HD_TUM[f"agac_{i}"] = (im, ax, ay)
        for i, c in enumerate(ARABA_RENK):
            for yon, ters in (("ileri", False), ("geri", True)):
                _HD_TUM[f"a_{i}_{yon}"] = hdn.araba(hx(c), ters=ters)
        for yon, ters in (("ileri", False), ("geri", True)):
            _HD_TUM[f"a_lambo_{yon}"] = hdn.araba(hx("F6C21A"), lambo=True, ters=ters)
        _HD_TUM["lamba"] = hdn.lamba()
        _HD_TUM["bank"] = hdn.bank()
        _HD_TUM["cesme"] = hdn.cesme()
        _HD_TUM["bilboard"] = hdn.bilboard()
    return _HD_TUM


def _hd_s(ad: str) -> S:
    """HD nesnenin Telegram için küçültülmüş S kopyası (çapa P(0,0)); panel HD atlastan çizer."""
    im, ax, ay = _hd_tum()[ad]
    k = doku.HD
    s_ = S(1, 1, 0, 0)
    s_.im = im.resize((max(1, round(im.width / k)), max(1, round(im.height / k))), Image.LANCZOS)
    s_.ox, s_.oy = round(ax / k), round(ay / k)
    s_._hd = ad
    s_._dogal = True
    s_._ayna = False
    s_._capa = (0.0, 0.0)
    return s_


def agac_dis(tur=0) -> S:
    """24 Eki v4b: 3B görünümlü ağaç (doku.agac_hd: dallanan gövde, küre kümelerinde tek tek yaprak, iç gölge). 0 geniş
    yapraklı (her 4. huş) · 1 çam · 2 sonbahar akçaağaç. Panel HD atlastan çizer; bu S yalnız Telegram için küçültülmüş kopya."""
    _DOGAL[0] += 1
    n = _DOGAL[0]
    t = 3 if (tur == 0 and n % 4 == 0) else tur
    havuz = _hd_havuz()
    adaylar = [i for i, h in enumerate(havuz) if h[0] == t]
    idx = adaylar[(n * 5) % len(adaylar)]
    _, im, ax, ay, R = havuz[idx]
    k = doku.HD
    kucuk = im.resize((max(1, round(im.width / k)), max(1, round(im.height / k))), Image.LANCZOS)
    s_ = _dogal_s(kucuk, round(ax / k), round(ay / k), R)
    s_._hd = f"agac_{idx}"
    s_._ayna = n % 3 == 1
    s_._capa = (0.5, 0.5)                    # gövde dibi = P(0.5, 0.5)
    return s_


def _agac_piksel(tur=0) -> S:
    """Bahçe ağacı (v3 piksel): 0 yuvarlak yapraklı · 1 çam · 2 sonbahar."""
    s = nesne_tuvali(1, 1, 78)
    cx, cy = s.P(0.5, 0.5, 0)
    s.d.ellipse([cx - 13, cy - 4, cx + 13, cy + 5], fill=K["golge"])
    s.r(cx - 2, cy - 22, cx + 1, cy, hx("7A4A2A"))
    s.r(cx + 1, cy - 22, cx + 2, cy, hx("5A3418"))
    if tur == 1:                                             # çam: üst üste üçgenler
        for i, (w, y) in enumerate(((14, -22), (11, -34), (8, -45), (5, -54))):
            c = hx("1F7A44") if i % 2 == 0 else hx("2A9150")
            s.d.polygon([(cx - w, cy + y), (cx + w, cy + y), (cx, cy + y - 16)], fill=c)
            s.d.line([(cx - w, cy + y), (cx + w, cy + y)], fill=hx("16603A"))
        return s
    renk = (hx("E0892E"), hx("F2B544")) if tur == 2 else (K["yaprak"], K["yaprak_a"])
    for dx, dy, r in ((-8, -30, 11), (8, -31, 11), (0, -40, 13), (-3, -50, 9), (6, -47, 8)):
        yaprak(s, cx + dx, cy + dy, r, renk[0])
    for dx, dy, r in ((-5, -44, 4), (4, -36, 4), (-9, -33, 3)):
        yaprak(s, cx + dx, cy + dy, r, renk[1])
    return s


def cali(renk=None) -> S:
    """24 Eki v4: hacimli gerçekçi çalı (koyu yeşil renk -> budanmış çit tonu)."""
    _DOGAL[0] += 1
    im, ax, ay, R = doku.cali_resmi(104729 * _DOGAL[0], 1 if renk == hx("2E7D4F") else 0, boy=1.55)
    s_ = _dogal_s(im, ax, ay, R * 0.75)
    return s_


def _cali_piksel(renk=None) -> S:
    s = nesne_tuvali(1, 1, 18)
    cx, cy = s.P(0.5, 0.5, 0)
    s.d.ellipse([cx - 10, cy - 3, cx + 10, cy + 4], fill=K["golge"])
    for dx, dy, r in ((-6, -6, 6), (5, -6, 6), (0, -10, 7)):
        yaprak(s, cx + dx, cy + dy, r, renk or hx("2E9E52"))
    return s


def cicek_tarhi(uz=2) -> S:
    s = nesne_tuvali(uz, 1, 14)
    kutu(s, 0.05, 0.1, uz - 0.05, 0.9, 0, 4, hx("B9A58A"), ust=hx("6B4A2E"))
    import random as _r
    r = _r.Random(uz * 7)
    for i in range(14 * uz):
        x, y = s.P(r.uniform(0.15, uz - 0.15), r.uniform(0.2, 0.8), 6)
        s.r(x, y, x, y + 2, hx("2E9E52"))
        s.r(x - 1, y - 1, x + 1, y, r.choice([hx("F07AA8"), hx("F6CB45"), hx("FFFFFF"), hx("E2493B"), hx("B04A9A")]))
    return s


def bank() -> S:
    s = nesne_tuvali(2, 1, 18)
    for u in (0.2, 1.8):
        kutu(s, u - 0.05, 0.3, u + 0.05, 0.7, 0, 6, K["koyu"], cizgi=False)
    kutu(s, 0.1, 0.25, 1.9, 0.75, 6, 8, hx("B5784A"), ust=hx("D1955E"))
    kutu(s, 0.1, 0.2, 1.9, 0.3, 8, 15, hx("A86B3E"))
    return s


def sokak_lambasi() -> S:
    s = nesne_tuvali(1, 1, 64)
    s._lamba = True
    cx, cy = s.P(0.5, 0.5, 0)
    s.r(cx - 2, cy - 2, cx + 1, cy, K["koyu"])
    s.r(cx - 1, cy - 56, cx, cy - 2, hx("3A3F55"))
    s.r(cx - 1, cy - 58, cx + 7, cy - 57, hx("3A3F55"))
    s.r(cx + 4, cy - 57, cx + 9, cy - 54, hx("FFF2A8"))
    s.r(cx + 4, cy - 58, cx + 9, cy - 58, K["koyu"])
    return s


def cesme() -> S:
    s = nesne_tuvali(2, 2, 34)
    silindir(s, 1.0, 1.0, 26, 0, 6, hx("C9CED9"), ust=hx("7FC4F0"))
    silindir(s, 1.0, 1.0, 5, 6, 18, hx("B0B6C4"))
    silindir(s, 1.0, 1.0, 11, 18, 21, hx("C9CED9"), ust=hx("8FD0F6"))
    cx, cy = s.P(1.0, 1.0, 21)
    for dx in (-6, 0, 6):
        s.d.line([cx + dx // 2, cy - 1, cx + dx, cy - 9], fill=hx("D8F0FF"))
    s.r(cx - 1, cy - 12, cx + 1, cy - 2, hx("D8F0FF"))
    return s


def _parlat(im: Image.Image, renk, ust, alt, yansima=False) -> Image.Image:
    """Tam olarak 'renk' olan pikselleri dikey geçişle boyar (üst -> alt); yansima: çapraz parlak şeritler (cam)."""
    a = np.asarray(im).copy()
    m = (a[..., 0] == renk[0]) & (a[..., 1] == renk[1]) & (a[..., 2] == renk[2]) & (a[..., 3] > 0)
    if not m.any():
        return im
    ys = np.nonzero(m)[0]
    y0, y1 = ys.min(), ys.max()
    t = np.clip((np.arange(a.shape[0]) - y0) / max(1, y1 - y0), 0, 1)[:, None]
    col = np.array(ust[:3], np.float32)[None, :] * (1 - t) + np.array(alt[:3], np.float32)[None, :] * t
    full = np.broadcast_to(col[:, None, :], a.shape[:2] + (3,))
    a[..., :3][m] = full[m].astype(np.uint8)
    if yansima:
        X, Y = np.meshgrid(np.arange(a.shape[1]), np.arange(a.shape[0]))
        s_ = m & (((X + Y) % 9) < 2)
        a[..., :3][s_] = np.clip(a[..., :3][s_].astype(np.int16) + 46, 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def araba(govde=None, lambo=False, ters=False) -> S:
    s = _araba_ham(govde, lambo, ters)
    g = govde or K["mavi"]
    cam = hx("26324A") if lambo else hx("9FC8E8")
    s.im = _parlat(s.im, cam, (214, 234, 246) if not lambo else (120, 150, 190), (58, 84, 116) if not lambo else (18, 22, 36), True)
    s.im = _parlat(s.im, g, acik(g, 0.16), koyu(g, 0.78))                   # sol yan: üstte ışık, altta gölge
    s.im = _parlat(s.im, koyu(g, 0.8), koyu(g, 0.9), koyu(g, 0.6))          # sağ yan
    s._kontur = koyu(g, 0.42)
    return s


def _araba_ham(govde=None, lambo=False, ters=False) -> S:
    """+gx yönünde duran araba (2×1 karo). lambo: alçak kama gövde, büyük arka kanat, sarı.
    ters: −gx yönüne giden (far/stop yer değiştirir; gövde simetrik) — panelde hareketli trafik için."""
    govde = govde or K["mavi"]
    on_u, arka_u = (0.05, 1.95) if ters else (1.95, 0.05)
    s = nesne_tuvali(2, 1, 22)
    cx, cy = s.P(1.0, 0.5, 0)
    s.d.ellipse([cx - 26, cy - 6, cx + 26, cy + 9], fill=K["golge"])
    for u, v in ((0.35, 0.12), (1.6, 0.12), (0.35, 0.88), (1.6, 0.88)):    # tekerler
        x, y = s.P(u, v, 2)
        s.d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=hx("1E1E24"))
        s.n(x, y, hx("9AA0AE"))
    if lambo:
        kutu(s, 0.05, 0.12, 1.95, 0.88, 2, 6, govde, ust=acik(govde, 0.2))       # alçak gövde
        kutu(s, 1.35, 0.15, 1.95, 0.85, 6, 7, acik(govde, 0.15), cizgi=False)    # kama burun
        kutu(s, 0.55, 0.22, 1.35, 0.78, 6, 10, hx("26324A"), ust=koyu(govde, 0.9))  # kabin (koyu cam)
        kutu(s, 0.62, 0.3, 1.25, 0.7, 10, 11, govde, cizgi=False)                # tavan
        kutu(s, 0.05, 0.14, 0.18, 0.86, 9, 10, hx("1E1E24"))                     # arka kanat
        for v in (0.25, 0.75):
            kutu(s, 0.1, v - 0.04, 0.14, v + 0.04, 6, 9, hx("1E1E24"), cizgi=False)
        x, y = s.P(on_u, 0.25, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))      # farlar
        x, y = s.P(on_u, 0.75, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))
        x, y = s.P(arka_u, 0.3, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))           # stoplar
        x, y = s.P(arka_u, 0.7, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))
        return s
    kutu(s, 0.05, 0.12, 1.95, 0.88, 2, 8, govde, ust=acik(govde, 0.2))
    kutu(s, 0.45, 0.16, 1.45, 0.84, 8, 14, hx("9FC8E8"), ust=koyu(govde, 0.92))
    kutu(s, 0.5, 0.2, 1.4, 0.8, 14, 15, govde, cizgi=False)
    x, y = s.P(on_u, 0.3, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    x, y = s.P(on_u, 0.7, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    x, y = s.P(arka_u, 0.3, 5); s.r(x - 1, y - 1, x, y, hx("C8322A"))
    x, y = s.P(arka_u, 0.7, 5); s.r(x - 1, y - 1, x, y, hx("C8322A"))
    return s


def tabela(metin="PATRON") -> S:
    s = nesne_tuvali(1, 1, 30)
    cx, cy = s.P(0.5, 0.5, 0)
    s.r(cx - 1, cy - 16, cx, cy, K["koyu"])
    from .pfont import ciz, genislik
    w = genislik(metin, 1) + 6
    s.r(cx - w // 2, cy - 26, cx + w // 2, cy - 16, hx("F2B544"))
    s.d.rectangle([cx - w // 2, cy - 26, cx + w // 2, cy - 16], outline=K["kontur"])
    ciz(s.d, cx - w // 2 + 3, cy - 24, metin, K["kontur"], olcek=1)
    return s


def _dis_doku(im: Image.Image):
    """24 Eki v4: düz renkli dış zemine malzeme dokusu (renk sınıfına göre): çim (lekeli, kuru yama, çiçek), asfalt (gren,
    yama, çatlak, yağ lekesi), aşınmış yol boyası, taş/kaldırım (taş başına ton + derz), malç."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    rgb = a[..., :3]

    def sinif(*renkler):
        m = np.zeros((h, w), bool)
        for c in renkler:
            c = hx(c)[:3] if isinstance(c, str) else c
            m |= (rgb[..., 0] == c[0]) & (rgb[..., 1] == c[1]) & (rgb[..., 2] == c[2])
        return m
    rng = np.random.default_rng(2410)
    ince = rng.normal(0, 1, (h, w)).astype(np.float32)
    cim = sinif("79A35A", "80AA5F", (104, 146, 78), (134, 176, 100), (116, 160, 88), "6E9C52")
    asf = sinif("4C505E", "474B58", "50545F")
    boya = sinif("EDEDED", "F2F2F2", "D6D6D6", "F2C230")
    tas = sinif("D9D6CC", "C8C4B8", "CFC8B6", "E3D9C3", "D6CAB0", "BFC3CC", "B8BCC6")
    malc = sinif("8A6A4A")
    # çim: iri lekeler + orta doku + ince gren; seyrek kuru (sarımsı) yamalar; tek tük çiçek
    n1 = doku.fbm(w, h, 170, 11, 4, iso=True)
    n2 = doku.fbm(w, h, 24, 12, 3, iso=True)
    f = 0.9 + 0.17 * n1 + 0.1 * n2 + 0.035 * ince
    kuru = (np.clip(0.3 - n1, 0, 1) ** 1.4 * 0.6)[..., None]
    yeni = rgb * f[..., None] * (1 - kuru) + np.array([156, 168, 92], np.float32) * f[..., None] * kuru
    rgb[cim] = yeni[cim]
    cicek = cim & (rng.random((h, w)) < 0.0006)
    rgb[cicek] = np.array([[250, 250, 240], [248, 214, 90], [226, 150, 196]], np.float32)[rng.integers(0, 3, cicek.sum())]
    # asfalt: yama + gren
    n3 = doku.fbm(w, h, 46, 13, 3, iso=True)
    f = 0.9 + 0.13 * n3 + 0.05 * ince
    rgb[asf] = (rgb * f[..., None])[asf]
    # yol boyası aşınması
    asin = boya & (doku.gurultu(w, h, 2.5, 14) > 0.7)
    rgb[asin] = rgb[asin] * 0.5 + np.array([82, 86, 98], np.float32) * 0.5
    # taş / kaldırım: yarım karo taşlar, taş başına ton, derz
    u, v = doku.iso_uv(w, h, OX + DX, OY + DY)
    jit = doku.hash2(np.floor(u * 2), np.floor(v * 2), 5)
    derz = (np.mod(u * 2, 1) < 0.07) | (np.mod(v * 2, 1) < 0.07)
    f = (0.94 + 0.09 * jit) * np.where(derz, 0.9, 1.0) * (1 + 0.02 * ince)
    rgb[tas] = (rgb * f[..., None])[tas]
    f = 0.78 + 0.42 * doku.gurultu(w, h, 1.5, 15)
    rgb[malc] = (rgb * f[..., None])[malc]
    a[..., :3] = np.clip(rgb, 0, 255)
    out = Image.fromarray(a.astype(np.uint8), "RGBA")
    # yağ lekeleri + çatlaklar yalnız asfaltta
    r = random.Random(77)
    ys, xs = np.nonzero(asf)
    leke = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(leke)
    cat = Image.new("RGBA", out.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cat)
    if len(xs):
        for _ in range(170):
            i = r.randrange(len(xs)); x, y = float(xs[i]), float(ys[i])
            rx, ry = r.uniform(3, 9), r.uniform(1.5, 3.8)
            ld.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(18, 20, 26, r.randint(22, 52)))
        for _ in range(110):
            i = r.randrange(len(xs)); x, y = float(xs[i]), float(ys[i]); a_ = r.uniform(0, 6.28)
            for _ in range(r.randint(4, 12)):
                a_ += r.uniform(-0.9, 0.9)
                nx, ny = x + math.cos(a_) * r.uniform(2, 4), y + math.sin(a_) * r.uniform(1, 2)
                cd.line([x, y, nx, ny], fill=(26, 28, 34, 115))
                x, y = nx, ny
    maske = Image.fromarray((asf * 255).astype(np.uint8), "L")
    for k in (leke.filter(ImageFilter.GaussianBlur(1.3)), cat):
        k.putalpha(ImageChops.multiply(k.getchannel("A"), maske))
        out.alpha_composite(k)
    im.paste(out)


def _atmosfer(im: Image.Image):
    """Hava perspektifi (uzak = üst kısım hafif puslu) + kenar vinyeti."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    pus = (0.12 * (1 - t) ** 1.8)[..., None]
    a[..., :3] = a[..., :3] * (1 - pus) + np.array([198, 212, 224], np.float32) * pus
    X = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    Y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    vin = (np.clip(X * X + Y * Y - 0.45, 0, None) * 0.13)[..., None]
    a[..., :3] *= (1 - vin)
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))


def dis_ciz() -> Image.Image:
    """Bina çevresi (gündüz; akşam/gece ışığı sahnede eklenir). Çapa: bina dünyası (0,0) = (DX, DY).
    Binanın ÖNÜNDE (v > H) uzun şey yok: ağaçlar yalnız otopark adalarında ve caddede (binayı örtmez)."""
    import random as _r
    _DOGAL[0] = 0
    im = Image.new("RGBA", (GEN + 2 * DX, YUK + 2 * DY), hx("79A35A"))
    d = ImageDraw.Draw(im)
    r = _r.Random(2110)

    def Pd(u, v, z=0):
        x, y = _Pz(u, v, z)
        return x + DX, y + DY

    def alan(u0, v0, u1, v1, renk):
        d.polygon([Pd(u0, v0), Pd(u1, v0), Pd(u1, v1), Pd(u0, v1)], fill=renk)

    def cizgi(a, b_, renk, w=1):
        d.line([Pd(*a), Pd(*b_)], fill=renk, width=w)

    # çim: biçilmiş şeritler + benekler
    for v in range(-60, H + 70, 2):
        alan(-80, v, W + 80, v + 1, hx("80AA5F"))
    for _ in range(9000):
        x, y = r.randrange(im.width), r.randrange(im.height)
        im.putpixel((x, y), r.choice([(104, 146, 78, 255), (134, 176, 100, 255), (116, 160, 88, 255)]))
    # bina dibi: malç şerit + kaldırım (ön ve sağ cephe), arka/sol cephe dibinde çakıl
    alan(-1.2, -1.2, W + 1.2, 0, hx("CFC8B6")); alan(-1.2, 0, 0, H, hx("CFC8B6"))
    alan(0, H, W, H + 1, hx("8A6A4A")); alan(W, -1.2, W + 1, H, hx("8A6A4A"))
    alan(-3, H + 1, W + 6, H + 2.6, hx("D9D6CC")); alan(W + 1, -2, W + 2.6, H + 2.6, hx("D9D6CC"))
    for u in range(-3, W + 6):
        cizgi((u, H + 1), (u, H + 2.6), hx("C8C4B8"))
    # giriş meydanı (taş döşeme, desenli) + yaya yolu
    alan(38, H + 1, 49, H + 7, hx("E3D9C3"))
    for u in range(38, 49):
        for v in range(H + 1, H + 7):
            if (u + v) % 2:
                alan(u, v, u + 1, v + 1, hx("D6CAB0"))
    alan(41.5, H + 7, 45.5, H + 10, hx("E3D9C3"))
    # otopark: iki ada (karşılıklı sıralar), çevre yolu, cadde
    pu0, pu1 = 28, 64
    asf, asf2, beyaz = hx("4C505E"), hx("474B58"), hx("EDEDED")
    v1 = H + 10                                              # 1. ada üst kenarı
    alan(pu0 - 1, v1 - 0.4, pu1 + 5, H + 27.4, hx("BFC3CC"))     # bordür
    alan(pu0, v1, pu1 + 4, H + 27, asf)
    for v in range(v1, H + 27, 2):
        alan(pu0, v, pu1 + 4, v + 1, asf2)
    sira = {"A": (v1, v1 + 2.6), "B": (v1 + 5.6, v1 + 8.2), "C": (v1 + 9.2, v1 + 11.8), "D": (v1 + 14.8, v1 + 17.4)}
    for _, (a0, a1) in sira.items():                          # park çizgileri
        for u in range(pu0, pu1 + 1):
            cizgi((u, a0), (u, a1), beyaz)
    alan(pu0, v1 + 8.2, pu1, v1 + 9.2, hx("6E9C52"))           # iki ada arası yeşil ayırıcı
    alan(pu0, v1 + 8.2, pu1, v1 + 8.35, hx("BFC3CC")); alan(pu0, v1 + 9.05, pu1, v1 + 9.2, hx("BFC3CC"))
    for u0_, u1_ in ((pu0 - 3, pu0), (40.6, 41.9), (45.1, 46.4)):  # sıra sonu ve ortadaki yeşil adalar
        for a0, a1 in ((v1, v1 + 2.6), (v1 + 5.6, v1 + 8.2), (v1 + 9.2, v1 + 11.8), (v1 + 14.8, v1 + 17.4)):
            alan(u0_, a0, u1_, a1, hx("6E9C52"))
    for a0, a1 in ((v1 + 2.6, v1 + 5.6), (v1 + 11.8, v1 + 14.8)):  # şerit ok işaretleri
        for u in range(pu0 + 3, pu1, 9):
            cizgi((u, (a0 + a1) / 2), (u + 1.2, (a0 + a1) / 2), hx("D6D6D6"))
    for u in (41, 42, 43, 44, 45):                               # yaya geçidi (zebra) iki şeritte
        for a0, a1 in ((v1 + 2.6, v1 + 5.6), (v1 + 11.8, v1 + 14.8)):
            pass
    for i in range(6):
        for a0 in (v1 + 2.6, v1 + 11.8):
            alan(42, a0 + 0.2 + i * 0.5, 45, a0 + 0.4 + i * 0.5, hx("F2F2F2"))
    for u in (pu0 + 1, pu0 + 2):                               # engelli park yerleri (girişe yakın değil: yürüme yolu kenarı)
        pass
    for u in (39, 40):
        alan(u + 0.1, v1 + 0.1, u + 0.9, v1 + 2.5, hx("2F6FD6"))
        cx, cy = Pd(u + 0.5, v1 + 1.3)
        d.ellipse([cx - 3, cy - 2, cx + 3, cy + 2], outline=beyaz)
    alan(pu1, v1, pu1 + 4, H + 27, asf)                          # sağ çevre yolu
    # cadde + kaldırımlar
    cv0 = H + 30
    alan(-80, cv0 - 2, W + 80, cv0, hx("D9D6CC")); alan(-80, cv0 + 5, W + 80, cv0 + 7, hx("D9D6CC"))
    alan(-80, cv0, W + 80, cv0 + 5, hx("50545F"))
    for u in range(-78, W + 78, 3):
        alan(u, cv0 + 2.4, u + 1.5, cv0 + 2.6, hx("F2C230"))
    alan(pu1, H + 27, pu1 + 4, cv0, asf)                          # otopark çıkışı caddeye
    for i in range(8):
        alan(pu1 + 0.2 + i * 0.5, cv0 + 0.3, pu1 + 0.4 + i * 0.5, cv0 + 4.7, hx("F2F2F2"))
    # servis avlusu (arka-sağ)
    alan(44, -7, 54, -1.4, hx("B8BCC6"))
    _dis_doku(im)
    # ---- nesneler: (u, v, sprite, aynalı)
    yer = []

    def kume(u, v, n, yay=2.2, turler=(0, 0, 1, 2)):
        for _ in range(n):
            yer.append((u + r.uniform(-yay, yay), v + r.uniform(-yay, yay), agac_dis(r.choice(turler)), False))
    for u, v, n in ((-8, -9, 6), (6, -12, 5), (18, -8, 4), (30, -14, 6), (40, -10, 3), (58, -12, 5), (-14, 4, 5),
                    (-10, 16, 4), (-16, 26, 6), (-26, -6, 7), (66, -4, 4), (72, 10, 5), (68, 22, 3), (-30, 18, 6),
                    (-5, -5, 4), (12, -5, 3), (24, -6, 4), (36, -5, 3), (-6, 8, 4), (-6, 22, 3), (-7, 32, 4),
                    (60, 4, 3), (61, 16, 4), (60, 28, 3), (-12, 40, 5), (12, 40, 4), (70, 34, 4)):
        kume(u, v, n, 1.8 if abs(u) < 14 or u > 56 else 2.2)
    for u in range(-12, W + 10, 2):                             # arka sınırda çit (budanmış şimşir)
        yer.append((u, -18, cali(hx('2E7D4F')), False))
    for v in range(-18, H + 8, 2):
        yer.append((-20, v, cali(hx('2E7D4F')), False))
    for v in range(1, H, 3):                                    # sağ cephe dibi çalılar
        yer.append((W + 0.2, v + 0.5, cali(hx("3DAE5E")), False))
    for u in list(range(1, 38, 2)) + list(range(50, W, 2)):      # ön cephe dibi çalılar
        yer.append((u + 0.2, H + 0.1, cali(), False))
    for u, v in ((38.3, H + 1.3), (47.6, H + 1.3), (38.3, H + 5.6), (47.6, H + 5.6)):  # meydan saksıları
        yer.append((u, v, cicek_tarhi(1), False))
    yer.append((39.5, H + 3.5, _hd_s("bank"), False)); yer.append((45.5, H + 3.5, _hd_s("bank"), False))
    yer.append((42.3, H + 2.2, _hd_s("cesme"), False))                # 24 Eki v5: giriş meydanında çeşme
    yer.append((34.5, H + 1.5, bisiklet_park(), False))
    yer.append((37.2, H + 8.6, _hd_s("lamba"), False)); yer.append((47.8, H + 8.6, _hd_s("lamba"), False))
    # park adası ağaçları ve lambalar
    for u in (pu0 - 2, 41, 45.6):
        for a0 in (v1, v1 + 5.6, v1 + 9.2, v1 + 14.8):
            yer.append((u + 0.2, a0 + 0.9, agac_dis(r.choice((0, 2))) if u != 41 else cali(), False))
    for u in range(pu0 + 2, pu1, 5):
        yer.append((u, v1 + 8.4, agac_dis(r.choice((0, 0, 2))), False))
    for u in range(pu0, pu1, 11):
        yer.append((u + 0.5, v1 + 8.6, _hd_s("lamba"), False))
    # cadde ağaçları ve lambalar
    for u in range(-60, W + 70, 5):
        if pu1 - 9 < u < pu1:                      # reklam panosunun yeri
            continue
        yer.append((u, cv0 - 1.2, agac_dis(0), False))
    for u in range(-58, W + 70, 10):
        yer.append((u, cv0 + 6, _hd_s("lamba"), False))
    yer.append((pu1 - 7.6, cv0 - 2.0, _hd_s("bilboard"), False))   # 24 Eki: anıt tabela yerine reklam panosu (kullanıcı), kaldırım şeridinde
    # servis avlusu
    yer.append((45, -6, konteyner(), False)); yer.append((48, -6, konteyner(hx("3A5A8A")), False))
    for u in (51, 52, 53):
        yer.append((u, -5, klima(), False)); yer.append((u, -3, klima(), False))
    # arabalar: sıra A en üst (girişe en yakın); patronun Lambo'su yaya yolunun yanında, tabelasıyla
    renkler = [K["mavi"], hx("E2493B"), hx("F4F4F4"), hx("2B2F36"), K["turkuaz"], hx("9AA0AE"), hx("2E5E3A"), hx("7A2E2E")]
    for ad_, (a0, a1) in sira.items():
        for u in range(pu0, pu1):
            if u in (41, 45) or (40.6 <= u < 41.9) or (45.1 <= u < 46.4):
                continue
            if ad_ == "A" and u == 46:
                lb = araba(hx("F6C21A"), lambo=True)
                lb._lambo = True
                yer.append((u, a0 + 0.2, lb, True))
                yer.append((u + 0.5, a0 - 0.7, tabela("PATRON"), False))
                continue
            if ad_ == "A" and u in (39, 40):
                continue
            if r.random() < (0.75 if ad_ in "AB" else 0.45):
                yer.append((u, a0 + 0.2, _hd_s(f"a_{r.randrange(len(ARABA_RENK))}_ileri"), True))
    # 24 Eki: caddedeki arabalar ve patronun Lambo'su artık panelde HAREKETLİ (sabit resimde yok; Telegram oda görselinde de görünmez)
    yer = [y_ for y_ in yer if not getattr(y_[2], "_lambo", False)]
    DIS_BILGI.clear()
    DIS_BILGI.update({"lambalar": [[round(u, 2), round(v, 2)] for u, v, sp, _ in yer if getattr(sp, "_lamba", False)],
                      "cadde": [cv0, cv0 + 5], "serit": [round(cv0 + 0.55, 2), round(cv0 + 2.85, 2)],
                      "otopark": {"pu0": pu0, "pu1": pu1, "v1": v1, "lambo": [46, round(v1 + 0.2, 2)]}})
    yer.sort(key=lambda x: x[0] + x[1])
    # yumuşak yer gölgeleri (sol-üst ışık -> sağ-aşağı) + binanın dış cephe dibi temas gölgesi
    golge = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for u, v, sp, ayna in yer:
        R = getattr(sp, "_golge", 0)
        if R:
            x, y = Pd(u + 0.5, v + 0.5)
            if hasattr(sp, "_hd"):                       # ağaç: alçak güneş, uzun gölge (referanstaki gibi)
                doku.yumusak_golge(golge, x, y, R * 1.35, R * 0.5, kayma=0.95, alfa=74)
            else:
                doku.yumusak_golge(golge, x, y, R, R * 0.42, alfa=66)
    gd_ = ImageDraw.Draw(golge)
    gd_.polygon([Pd(W, -1.2), Pd(W + 1.5, -0.6), Pd(W + 1.5, H + 1.0), Pd(W, H)], fill=(14, 22, 18, 72))
    gd_.polygon([Pd(0, H), Pd(W, H), Pd(W + 0.5, H + 0.8), Pd(0.5, H + 0.8)], fill=(14, 22, 18, 56))
    im.alpha_composite(doku.bulanik(golge, 2.6))
    tg = im.copy()                                   # Telegram: ağaçlar bu kopyaya işlenir; web resmi ağaçsız (panel HD çizer)
    agaclar = []
    for u, v, sp, ayna in yer:
        x, y = Pd(u, v)
        if hasattr(sp, "_hd"):
            ay_ = bool(sp._ayna or ayna)
            cu, cv_ = sp._capa
            agaclar.append([round(u + cu, 3), round(v + cv_, 3), sp._hd, 1 if ay_ else 0])
            g = ImageOps.mirror(sp.im) if ay_ else sp.im
            ox_ = g.width - sp.ox if ay_ else sp.ox
            tg.alpha_composite(g, (int(x - ox_), int(y - sp.oy)))
            continue
        g = sp.im if getattr(sp, "_dogal", False) else kontur(sp.im, getattr(sp, "_kontur", None),
                                                             70 if getattr(sp, "_kontur", None) else 40)
        ox = sp.ox
        if ayna:                                             # +gx yönündeki sprite'ı +gy yönüne çevir (dikey park)
            g = ImageOps.mirror(g)
            ox = g.width - sp.ox
        im.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
        tg.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
    _atmosfer(im)
    _atmosfer(tg)
    DIS_BILGI["hd_nesne"] = agaclar
    DIS_TG[:] = [tg]
    return im


# ======================================================================= sahne (Pillow) — önizleme ve Telegram oda görseli
_ON: dict = {}
_ON_KILIT = __import__("threading").Lock()


def _yukle() -> dict:
    """Telegram çizimlerinin ortak kaynakları. 24 Eki: çizimler ayrı iş parçacıklarında AYNI ANDA çalışabiliyor (durum kartı
    bandı, bülten, /ofis, sahneler); önceden sözlük anahtar anahtar dolduruluyordu (öteki iş parçacığı yarım görüp KeyError)
    ve yeniden üretimden sonra çizim sürerken temizleniyordu. Artık kilit altında bütün kurulur, çağırana kendi kopyası döner."""
    with _ON_KILIT:
        if not _ON:
            if not (WEB / "izo_atlas.png").exists():
                uret()
            d = {"atlas": Image.open(WEB / "izo_atlas.png").convert("RGBA"),
                 "yer": json.loads((WEB / "izo_atlas.json").read_text(encoding="utf-8")),
                 "plan": json.loads((WEB / "izo.json").read_text(encoding="utf-8")),
                 "zemin": {v: Image.open(WEB / f"izo_zemin_{v}.png").convert("RGBA") for v in ("gun", "aksam", "gece")}}
            dis = WEB / "izo_dis_tg.webp"                   # ağaçlar işlenmiş (web resmi ağaçsız; panel HD çizer)
            if not dis.exists():
                dis = WEB / "izo_dis.webp"
            d["dis"] = Image.open(dis).convert("RGBA").crop((DX, DY, DX + GEN, DY + YUK)) if dis.exists() else None
            _ON.update(d)
        return dict(_ON)


def onbellek_sifirla():
    """Ofis görselleri yeniden üretilince (sunucu): sıradaki çizim yeni dosyaları okur; süren çizimler kendi kopyasıyla biter."""
    with _ON_KILIT:
        _ON.clear()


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
        k = (u0 + u1) / 2 + (v0 + v1) / 2 + (0.3 if ad.startswith("koltuk_t_") else
                                             (-0.05 if ad.startswith("koltuk") else 0))
        L.append((k, f"m_{ad}", u0, v0, False))
    for yon, kk, i, *tur in p["kenar"]:
        on = "d" if tur and tur[0] == "duvar" else "b"
        if yon == "y":
            L.append((i + 0.5 + kk + 0.01, f"{on}_y", i, kk, False))
        else:
            L.append((kk + i + 0.5 + 0.01, f"{on}_x", kk, i, False))
    for sp, u, v, ayna in kisiler:
        L.append((u + v, sp, u, v, ayna))
    L.sort(key=lambda t: t[0])
    return L


# ======================================================================= patron sahneleri (Telegram anları)
AN = {   # an kodu -> (kırpılacak odalar, patron konumu (u, v), poz, ayna)
    "para_say": (("makam",), (4.5, 2.5), "on_otur0", False),
    "puro": (("makam",), (1.5, 2.4), "on_dur", True),
    "sekreter": (("makam", "sekreterlik"), (14.5, 2.6), "on_dur", False),
}


def _duman(d: ImageDraw.ImageDraw, x: int, y: int, r_: random.Random):
    """Puro dumanı: yukarı kıvrılan saydam halkalar."""
    for i in range(6):
        cx = x + int(3 * math.sin(i * 1.3)) + i
        cy = y - i * 5
        rr = 2 + i // 2
        a = max(40, 170 - i * 24)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(236, 236, 242, a))


def _para_destesi(d: ImageDraw.ImageDraw, x: int, y: int, kat: int):
    for i in range(kat):
        yy = y - i * 2
        d.rectangle([x, yy, x + 8, yy + 2], fill=hx("4FA35A"), outline=hx("2C6B35"))
        d.rectangle([x + 3, yy, x + 4, yy + 2], fill=hx("E9E2B0"))


def _kalp(d: ImageDraw.ImageDraw, x: int, y: int, renk=None):
    renk = renk or hx("F0427A")
    for yy, satir in enumerate((" ## ## ", "#######", "#######", " ##### ", "  ###  ", "   #   ")):
        for xx, c in enumerate(satir):
            if c == "#":
                d.point((x + xx, y + yy), fill=renk)


def _balon(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int):
    d.rounded_rectangle([x, y, x + w, y + h], radius=3, fill=hx("FFFFFF"), outline=K["kontur"])
    d.polygon([(x + 4, y + h), (x + 9, y + h), (x + 3, y + h + 5)], fill=hx("FFFFFF"), outline=K["kontur"])
    d.line([(x + 5, y + h), (x + 8, y + h)], fill=hx("FFFFFF"))


def _an_ciz(im: Image.Image, an: str, kare: int):
    """Sahne üstü aksesuarlar (piksel, 1×): para desteleri, uçuşan banknotlar, puro dumanı, kalp balonu."""
    d = ImageDraw.Draw(im, "RGBA")
    r_ = random.Random(kare)
    pu, pv = AN[an][1]
    fx, fy = _Pz(pu, pv)
    ayna = AN[an][3]
    otur = AN[an][2].startswith("on_otur")
    agiz = (fx + (-5 if ayna else 5), fy - (20 if otur else 25))
    _duman(d, agiz[0] + (-3 if ayna else 3), agiz[1] - 2, r_)
    if an == "para_say":
        mx, my = _Pz(5.0, 3.55, 17)
        for i, (dx, dy, k) in enumerate(((-14, 2, 5), (-3, 4, 7), (8, 1, 4), (16, 5, 3))):
            _para_destesi(d, mx + dx, my + dy, k)
        for _ in range(5):                                   # sayılan banknotlar havada
            bx, by = fx + r_.randint(-16, 14), fy - r_.randint(36, 52)
            d.rectangle([bx, by, bx + 7, by + 3], fill=hx("5DBB68"), outline=hx("2C6B35"))
            d.point((bx + 3, by + 1), fill=hx("E9E2B0"))
        for _ in range(4):                                   # altın paralar
            cx, cy = mx + r_.randint(-16, 22), my + r_.randint(4, 9)
            d.ellipse([cx, cy, cx + 3, cy + 2], fill=K["altin"], outline=hx("9A6A10"))
        _balon(d, fx - 30, fy - 64, 26, 11)
        d.text((fx - 27, fy - 64), "$$$", fill=hx("2C6B35"))
    elif an == "puro":
        bx, by = fx + (6 if not ayna else -12), fy - 14              # elde viski bardağı
        d.rectangle([bx, by, bx + 4, by + 5], fill=(200, 230, 255, 170), outline=K["kontur"])
        d.rectangle([bx + 1, by + 3, bx + 3, by + 4], fill=hx("C77C2A"))
    elif an == "sekreter":
        _balon(d, fx - 4, fy - 58, 15, 12)
        _kalp(d, fx - 1, fy - 55)
        sx, sy = _Pz(12.5, 2.5)
        _balon(d, sx - 16, sy - 52, 16, 11)
        d.text((sx - 13, sy - 53), "!?" if kare % 2 else "...", fill=K["kontur"])


def an_resmi(m, an: str) -> bytes | None:
    """Patron anı (Telegram): odalar kırpılmış canlı sahne + aksesuarlar, kartla aynı başlık şeridi."""
    from .kart import tarih
    from .pui import Tuval, baslik_seridi
    if an not in AN:
        return None
    o = _yukle()
    odalar = [r for r in o["plan"]["odalar"] if r["kod"] in AN[an][0]]
    im = sahne(an=an, etiket=False)
    x0 = min(r["x0"] for r in odalar); x1 = max(r["x1"] for r in odalar) + 1
    y0 = min(r["y0"] for r in odalar); y1_ = max(r["y1"] for r in odalar) + 1
    sol, sag = _Pz(x0, y1_)[0] - 20, _Pz(x1, y0)[0] + 20
    ust, alt = _Pz(x0, y0, DUVAR + 10)[1], _Pz(x1, y1_)[1] + 16
    im = im.crop((max(0, sol), max(0, ust), min(GEN, sag), min(YUK, alt)))
    gen = max(im.width + 20, 420)
    t = Tuval(gen, im.height + 60)
    baslik = {"para_say": "Makam · patron hesapta", "puro": "Makam · puro molası", "sekreter": "Sekreterlik · patron ziyarette"}[an]
    y = baslik_seridi(t, baslik, tarih())
    t.kutu((gen - im.width) // 2 - 2, y + 8, im.width + 4, im.height + 4)
    t.yapistir(im, ((gen - im.width) // 2, y + 10))
    return t.bitir(y + im.height + 20)


_SON_KISI: list[tuple] = []          # son sahnede çizilen personel: (kod, u, v)


def _gorunum_bul(kod: str) -> dict | None:
    """Sprite kodu -> görünüm (personel kodu ya da 'ts7' / 'tk3' trader)."""
    if kod[:2] in ("ts", "tk") and kod[2:].isdigit():
        return trader_gorunum("spot" if kod[1] == "s" else "kaldirac", int(kod[2:]))
    return next((p["gorunum"] for p in _personel() if p["kod"] == kod), None)


def _kare_coz(sp: str):
    """'k_patron_on_otur0' -> ('patron', 'on', 'otur', 0)."""
    govde = sp[2:]
    for gor in ("_on_", "_arka_"):
        if gor in govde:
            kod, kalan = govde.split(gor, 1)
            poz = kalan.rstrip("0123456789")
            kare = int(kalan[len(poz):] or 0)
            return kod, gor.strip("_"), poz, kare
    return None


def sahne(saat: int | None = None, traderlar: dict | None = None, etiket: bool = True, an: str | None = None,
          patron: tuple | None = None, ekstra: list | None = None, gizle: set | None = None,
          olcek: int = 1, kirp: tuple | None = None) -> Image.Image:
    """patron = (u, v, poz, ayna) patronu oraya koyar; ekstra = [(sprite, u, v, ayna)]; gizle = koltuğunda çizilmeyecek kodlar."""
    import time as _t
    o = _yukle()
    p, yer, at = o["plan"], o["yer"], o["atlas"]
    saat = _t.localtime().tm_hour if saat is None else saat
    v = vardiya(saat)
    im = Image.new("RGBA", (GEN, YUK), hx("79A35A"))
    if o.get("dis") is not None:
        im.alpha_composite(o["dis"])
    im.alpha_composite(o["zemin"][{"gunduz": "gun", "aksam": "aksam", "gece": "gece"}[v]])
    kisiler = []
    son_kisi: list[tuple] = []                       # 24 Eki: yerel (eşzamanlı çizimler ortak listeyi karıştırmasın)
    gun = gun_no()
    aksam_cift, sabah_cift = cift(gun), cift(gun - 1)
    patron_burada = 8 <= saat < 19
    for kisi in p["personel"]:
        if gizle and kisi["kod"] in gizle:
            continue
        burada = kisi["vardiya"] == v or (kisi["kod"] == "patron" and patron_burada)
        if kisi.get("saat") and not (kisi["saat"][0] <= saat < kisi["saat"][1]):
            burada = False
        if kisi["kod"] == aksam_cift and 18 <= saat < 19:          # akşam çifti patronla birlikte çıkar
            burada = True
        if kisi["kod"] == sabah_cift and saat < 9 and kisi["vardiya"] == "gunduz":   # sabah çifti patronla gelir
            burada = patron_burada
        if burada:
            kx, ky = kisi["koltuk"]
            poz = "on_dur" if kisi["kod"] in AYAKTA else f"{kisi.get('yon', 'on')}_otur0"
            kisiler.append((f"k_{kisi['kod']}_{poz}", kx + 0.5, ky + 0.5, False))
            son_kisi.append((kisi["kod"], kx + 0.5, ky + 0.5))
    if patron:
        kisiler = [k for k in kisiler if not k[0].startswith("k_patron_")]
        kisiler.append((f"k_patron_{patron[2]}", patron[0], patron[1], patron[3]))
        son_kisi = [k for k in son_kisi if k[0] != "patron"] + [("patron", patron[0], patron[1])]
    _SON_KISI[:] = son_kisi
    for e in ekstra or []:
        kisiler.append(e)
    if an in AN:                                         # patron anı: patron masasından kalkar / yerine oturur
        kisiler = [k for k in kisiler if not k[0].startswith("k_patron_")]
        (pu, pv), poz, ayna = AN[an][1], AN[an][2], AN[an][3]
        kisiler.append((f"k_patron_{poz}", pu, pv, ayna))
        if an == "sekreter" and not any(k[0].startswith("k_sekreter_") for k in kisiler):
            kisiler.append(("k_sekreter_on_otur0", 12.5, 2.5, False))
    for oda, kim in (traderlar or {}).items():
        for i, (tid, _isim) in enumerate(kim[:len(p["koltuk"][oda])]):
            kx, ky, yon = (p["koltuk"][oda][i] + ["on"])[:3]
            harf = "s" if oda == "spot_oda" else "k"
            kisiler.append((f"k_t{harf}{zlib.crc32(str(tid).encode()) % 24}_{yon}_otur0", kx + 0.5, ky + 0.5, False))
    if olcek > 1:
        im = _sahne_buyuk(im, p, yer, at, kisiler, v, olcek, kirp or (0, 0, GEN, YUK))
        im.info["kisiler"] = son_kisi
        return im
    im.info["kisiler"] = son_kisi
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
    if an in AN:
        _an_ciz(im, an, int(_t.time() // 60))
    if etiket:
        _etiketler(im, p)
    return im


def bant(m=None, w: int = 580, h: int = 150, merkez=(27, 18)) -> Image.Image:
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


def _sahne_buyuk(taban: Image.Image, p: dict, yer: dict, at: Image.Image, kisiler: list, vakit: str, S: int,
                 kirp: tuple) -> Image.Image:
    """Yakın çekim: kirp (x0, y0, x1, y1; 1× px) bölgesi S kat. Zemin/mobilya en-yakın-komşu büyütülür,
    insanlar 3D motorla S ölçeğinde çizilir (derinlik sırası 1× sahneyle aynı)."""
    from .karakter3d import sprite
    x0, y0, x1, y1 = [int(round(c)) for c in kirp]
    im = taban.crop((x0, y0, x1, y1)).resize(((x1 - x0) * S, (y1 - y0) * S), Image.NEAREST)
    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):
        sx, sy = _Pz(u, vv)
        x, y, w, h, ax, ay = yer[sp]
        if sx - ax > x1 + 40 or sx - ax + w < x0 - 40 or sy - ay > y1 + 60 or sy < y0 - 10:
            continue
        kc = _kare_coz(sp) if sp.startswith("k_") else None
        g = _gorunum_bul(kc[0]) if kc else None
        if kc and g:
            par, (bx, by) = sprite(g, kc[1], kc[2], kc[3], S)
            if ayna:
                par = ImageOps.mirror(par)
                bx = par.width - bx
            im.alpha_composite(par, (int(round((sx - x0) * S - bx)), int(round((sy - y0) * S - by))))
            continue
        par = at.crop((x, y, x + w, y + h))
        if ayna:
            par = ImageOps.mirror(par)
            ax = w - ax
        par = par.resize((w * S, h * S), Image.NEAREST)
        im.alpha_composite(par, ((sx - ax - x0) * S, (sy - ay - y0) * S))
    if vakit != "gunduz":
        im.alpha_composite(Image.new("RGBA", im.size, (40, 30, 110, 30) if vakit == "aksam" else (10, 16, 60, 80)))
    return im


def balon(t, x: float, y: float, metin: str, kenar=None, ad: str | None = None, yon: int = 0, kacin: list | None = None):
    """Konuşma balonu (Tuval 1× koordinatı; yazı son çözünürlükte yumuşak). (x, y) = konuşanın başının üstü;
    yon −1 sola, +1 sağa kaydırır (iki balon üst üste binmesin)."""
    from .pui import C, F
    kenar = kenar or C["cizgi"]
    satirlar = t.sar(metin, 150, 10.5)[:4]
    gen = max([t._olc(x_, F(10.5)) for x_ in satirlar] + [40]) + 14
    yuk = 14 * len(satirlar) + 8 + (13 if ad else 0)
    bx = x - gen / 2 + yon * (gen / 2 - 14)
    bx = max(4, min(t.w - gen - 4, bx))
    by = y - yuk - 9
    if kacin is not None:                                   # önceki balonlarla çakışıyorsa üstüne çık
        for _ in range(8):
            cak = [r for r in kacin if bx < r[2] + 3 and r[0] < bx + gen + 3 and by < r[3] + 3 and r[1] < by + yuk + 3]
            if not cak:
                break
            by = min(r[1] for r in cak) - yuk - 6
        kacin.append((bx, by, bx + gen, by + yuk))
    t.d.rounded_rectangle([bx + 2, by + 2, bx + gen + 2, by + yuk + 2], radius=4, fill=C["cizgi"])      # sert gölge
    t.d.rounded_rectangle([bx, by, bx + gen, by + yuk], radius=4, fill=C["yuzey"], outline=kenar, width=1)
    kx = max(bx + 6, min(bx + gen - 6, x))                 # kuyruk balonun içinden konuşana iner
    t.d.polygon([(kx - 4, by + yuk - 1), (kx + 4, by + yuk - 1), (x, y - 2)], fill=C["yuzey"])
    t.d.line([(kx - 4, by + yuk), (x, y - 2), (kx + 4, by + yuk)], fill=kenar, width=1)
    yy = by + 4
    if ad:
        t.yazi(bx + 7, yy, ad, 9.5, kenar, kalin=True)
        yy += 13
    for sat in satirlar:
        t.yazi(bx + 7, yy, sat, 10.5, C["metin"])
        yy += 14


def _bitisik(p: dict, x: int, y: int) -> tuple[float, float, str, bool] | None:
    """(x, y) koltuğunun yanında yürünebilir bir karo + oraya bakış (poz yönü, ayna)."""
    dolu = {tuple(k["koltuk"][:2]) for k in p["personel"]} | {tuple(k[:2]) for v in p["koltuk"].values() for k in v}
    for dx, dy in ((1, 0), (-1, 0), (0, -1), (1, -1), (-1, -1), (0, 1), (1, 1), (-1, 1), (2, 0), (-2, 0)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < W and 0 <= ny < H and p["yurur"][ny][nx] and (nx, ny) not in dolu:
            ddx, ddy = x - nx, y - ny
            if abs(ddx) >= abs(ddy):
                yon, ayna = ("arka", False) if ddx < 0 else ("on", True)
            else:
                yon, ayna = ("on", False) if ddy > 0 else ("arka", True)
            return nx + 0.5, ny + 0.5, yon, ayna
    return None


def _kirp_kutu(merkez, w=420, h=250):
    cx, cy = merkez
    x0, y0 = int(max(0, min(GEN - w, cx - w / 2))), int(max(0, min(YUK - h, cy - h / 2 - 30)))
    return x0, y0, x0 + w, y0 + h


def _kirpik_resim(m, im, merkez, w=420, h=250, baslik="", alt=""):
    """im: _kirp_kutu bölgesinin 2× yakın çekimi (sahne(olcek=2, kirp=...))."""
    from .kart import tarih
    from .pui import OLCEK, Tuval, baslik_seridi
    x0, y0, x1, y1 = _kirp_kutu(merkez, w, h)
    gen = w + 20
    t = Tuval(gen, h + 60)
    y = baslik_seridi(t, baslik, alt or tarih())
    t.kutu(8, y + 8, w + 4, h + 4)
    ox, oy = 10, y + 10
    buyuk = im if im.width == w * OLCEK else im.resize((w * OLCEK, h * OLCEK), Image.NEAREST)
    t.im.paste(buyuk.convert("RGB"), (ox * OLCEK, oy * OLCEK))
    return t, (lambda u, v, z=0: (_Pz(u, v, z)[0] - x0 + ox, _Pz(u, v, z)[1] - y0 + oy)), y + h + 20


def flort_resmi(m, kod: str, satir_p: str, satir_k: str) -> bytes | None:
    """Patron bir kadının masasının yanında; ikisinin de balonu (Telegram flört anı)."""
    o = _yukle()
    p = o["plan"]
    hedef = next((k for k in p["personel"] if k["kod"] == kod), None)
    if not hedef:
        return None
    kx, ky = hedef["koltuk"][:2]
    yan = _bitisik(p, kx, ky)
    if not yan:
        return None
    merkez = _Pz(kx + 0.5, ky + 0.5)
    im = sahne(patron=(yan[0], yan[1], f"{yan[2]}_dur", yan[3]), etiket=False, olcek=2, kirp=_kirp_kutu(merkez))
    t, ek, son = _kirpik_resim(m, im, merkez, baslik=f"Patron · {hedef['ad']}")
    bx, by = ek(yan[0], yan[1], 44)
    hx_, hy_ = ek(kx + 0.5, ky + 0.5, 50 if hedef.get("yon") else 50)
    sol_ilk, kac = bx <= hx_, []
    balon(t, hx_, hy_, satir_k, ad=hedef["ad"], kenar=hx("B0306A"), yon=1 if sol_ilk else -1, kacin=kac)
    balon(t, bx, by, satir_p, ad="Etre", yon=-1 if sol_ilk else 1, kacin=kac)
    return t.bitir(son)


def kapi_resmi(m, kod: str, satir_p: str, satir_k: str, giris: bool) -> bytes | None:
    """Patron ve çifti lobi kapısında: sabah içeri girerken (yüzleri içeri), akşam çıkarken (yüzleri dışarı)."""
    o = _yukle()
    p = o["plan"]
    hedef = next((k for k in p["personel"] if k["kod"] == kod), None)
    if not hedef:
        return None
    poz, ayna = ("arka", True) if giris else ("on", False)
    gx, gy = p["noktalar"]["cikis"]
    pu, pv, ku, kv = gx + 0.1, gy + 0.3, gx + 1.1, gy + 0.5
    merkez = _Pz(gx + 0.6, gy)
    im = sahne(saat=9 if giris else 18, patron=(pu, pv, f"{poz}_dur", ayna),
               ekstra=[(f"k_{kod}_{poz}_dur", ku, kv, ayna)], gizle={kod}, etiket=False, olcek=2,
               kirp=_kirp_kutu(merkez))
    t, ek, son = _kirpik_resim(m, im, merkez, baslik="Günaydın ofis" if giris else "İyi akşamlar ofis")
    bx, by = ek(pu, pv, 44)
    hx_, hy_ = ek(ku, kv, 44)
    kac = []
    balon(t, bx, by, satir_p, ad="Etre", yon=-1, kacin=kac)
    balon(t, hx_, hy_, satir_k, ad=hedef["ad"], kenar=hx("B0306A"), yon=1, kacin=kac)
    return t.bitir(son)


ASK_YER = {   # kafe köşesi sahnesi: kod -> (u, v, poz, ayna); Mete ile Cüneyt yüz yüze, Cem Mete'nin önünde ona dönük
    "mete": (27.5, 12.5, "on", True), "cuneyt": (28.5, 12.5, "arka", False), "cem": (27.5, 13.6, "arka", True)}
ASK_RENK = {"mete": "2E6BD6", "cuneyt": "8A3FB8", "cem": "C46A12"}


def ask_resmi(m, senaryo) -> bytes | None:
    """Mete & Cüneyt (ve Cem) kafe köşesinde 3× yakın çekim; senaryo = ((kod, metin), ...) balonları konuşanların
    başının üstünde sırayla dizilir (ilk replik en üstte), kuyruklar konuşana iner. Kırpma, balonlara yer kalacak
    kadar yukarıdan başlar; balonlar birbirine binmez."""
    from .kart import tarih
    from .pui import OLCEK, C, F, Tuval, baslik_seridi
    from ..sozler.ask import ADLAR
    kim = {k for k, _ in senaryo} | {"mete", "cuneyt"}
    ekstra = [(f"k_{k}_{ASK_YER[k][2]}_dur", ASK_YER[k][0], ASK_YER[k][1], ASK_YER[k][3]) for k in sorted(kim)]
    Z, w0, bw = 3, 270, 230                               # Z: yakın çekim ölçeği (Tuval OLCEK=2'ye göre 1,5 kat)
    k_ = Z / OLCEK
    olcu = Tuval(10, 10)
    satirlar = [olcu.sar(metin, bw - 16, 11) for _, metin in senaryo]
    yuks = [14 * len(s_) + 8 + 13 for s_ in satirlar]
    Hb = sum(yuks) + 6 * (len(yuks) - 1)
    bas = {k: _Pz(ASK_YER[k][0], ASK_YER[k][1], 31) for k in kim}            # 3D karakter başının üstü
    ayak = max(_Pz(ASK_YER[k][0], ASK_YER[k][1])[1] for k in kim)
    x0 = int(_Pz(28, 13.0)[0] - w0 / 2)
    y0 = int(min(b[1] for b in bas.values()) - (Hb + 22) / k_)
    y1 = int(ayak + 40)
    im = sahne(saat=12, ekstra=ekstra, gizle=set(ASK_YER), etiket=False, olcek=Z, kirp=(x0, y0, x0 + w0, y1))
    w, h = int(w0 * k_), int((y1 - y0) * k_)
    gen = w + 20
    t = Tuval(gen, 36 + 2 + 8 + h + 4 + 14)
    y = baslik_seridi(t, "Kafe köşesi · Mete & Cüneyt" + (" · Cem" if "cem" in kim else ""), tarih())
    t.kutu(8, y + 8, w + 4, h + 4)
    ox, oy = 10, y + 10
    t.im.paste(im.convert("RGB"), (ox * OLCEK, oy * OLCEK))
    ek = lambda xy: ((xy[0] - x0) * k_ + ox, (xy[1] - y0) * k_ + oy)   # noqa: E731
    # yerleşim: ilk replik en üstte; her balon konuşanının başı tarafına kayar (Mete sola, Cüneyt sağa, Cem ortada)
    kutular, yy = [], oy + 8
    for (k, _), sat, bh in zip(senaryo, satirlar, yuks):
        gw = min(bw, max([t._olc(s_, F(11)) for s_ in sat] + [44]) + 16)
        hxx, hyy = ek(bas[k])
        bx = hxx - gw / 2 + {"mete": -1, "cuneyt": 1, "cem": 0}[k] * (gw / 2 - 18)
        bx = max(ox + 4, min(ox + w - gw - 4, bx))
        kutular.append((k, sat, bx, yy, gw, bh, hxx, hyy))
        yy += bh + 6
    for k, _, bx, by, gw, bh, hxx, hyy in kutular:          # önce kuyruklar: gövdeler üstlerine biner
        renk = hx(ASK_RENK[k])
        kx_ = max(bx + 8, min(bx + gw - 8, hxx))
        t.d.polygon([(kx_ - 4, by + bh - 1), (kx_ + 4, by + bh - 1), (hxx, hyy - 2)], fill=C["yuzey"])
        t.d.line([(kx_ - 4, by + bh), (hxx, hyy - 2), (kx_ + 4, by + bh)], fill=renk, width=1)
    for k, sat, bx, by, gw, bh, _, _ in kutular:
        renk = hx(ASK_RENK[k])
        t.d.rounded_rectangle([bx + 2, by + 2, bx + gw + 2, by + bh + 2], radius=4, fill=C["cizgi"])
        t.d.rounded_rectangle([bx, by, bx + gw, by + bh], radius=4, fill=C["yuzey"], outline=renk, width=1)
        t.yazi(bx + 7, by + 4, ADLAR[k], 9.5, renk, kalin=True)
        for j, s_ in enumerate(sat):
            t.yazi(bx + 7, by + 17 + 14 * j, s_, 11, C["metin"])
    (mx, my), (cx_, cy_) = ek(bas["mete"]), ek(bas["cuneyt"])
    kx, ky = (mx + cx_) / 2, min(my, cy_) - 16                # çiftin başları arasında kalp (balonların altında)
    for j, satir in enumerate((" ## ## ", "#######", "#######", " ##### ", "  ###  ", "   #   ")):   # 2× piksel kalp
        for i, c in enumerate(satir):
            if c == "#":
                t.d.rectangle([kx - 7 + 2 * i, ky + 2 * j, kx - 6 + 2 * i, ky + 1 + 2 * j], fill=hx("D8335B"))
    return t.bitir(oy + h + 12)


def oda_resmi(m, oda: str | None, kod: str | None = None, olcek: int = 2, balonlar: int = 0) -> bytes | None:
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
    son_kisi = im.info.get("kisiler") or []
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
    t.yapistir(im, ((gen - im.width) // 2, y + 10))
    if balonlar and not rr:                                     # bütün ofis: kadınlar patrona laf atar
        import random as _r
        from ..sozler.flort import KADIN_SOZ
        kadin = {k["kod"]: k for k in o["plan"]["personel"] if k["gorunum"].get("kadin")}
        aday = [k for k in son_kisi if k[0] in kadin]
        ox, oy, kac = (gen - im.width) // 2, y + 10, []
        for i, (kd, u, v) in enumerate(_r.sample(aday, min(balonlar, len(aday)))):
            x, yy = _Pz(u, v, 50)
            balon(t, x + ox, yy + oy, _r.choice(KADIN_SOZ), ad=f"{kadin[kd]['ad']} → Patron", kenar=hx("B0306A"),
                  yon=(-1, 1, 0)[i % 3], kacin=kac)
    return t.bitir(y + im.height + 20)


if __name__ == "__main__":
    print(uret(paralel=True))
    onz = Path(__file__).resolve().parents[2] / "veri" / "onizleme"
    onz.mkdir(parents=True, exist_ok=True)
    tr = {"spot_oda": [(i, f"t{i}") for i in range(20)], "kaldirac_oda": [(100 + i, f"k{i}") for i in range(12)]}
    sahne(11, tr).save(onz / "izo_gun.png")
    sahne(23, tr).save(onz / "izo_aksam.png")
