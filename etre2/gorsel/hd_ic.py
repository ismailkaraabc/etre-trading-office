"""İç mekân HD nesneleri (24 Eki, ofis görseli v6 — ÖRNEK: Spot Masası). Dış mekân (hd.py) ile aynı dil: 3B görünümlü,
kontursuz, yüz başına ışık geçişi, yumuşak gölge; 6× çizilir, 3×'e LANCZOS.

Ekran içerikleri ayrı bir doku olarak çizilip ekran yüzüne afin dönüşümle oturtulur (keskin mum/çizgi/ısı haritası + parıltı).
Işık: tavan ışığı + sol-üst pencere -> üst yüzler en açık, +gy (sol-ön) orta, +gx (sağ-ön) koyu.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .doku import HD, ISIK, gurultu
from .hd import YUMUSAK, H, _a, _k, _karis


def _c(h: str, a: int = 255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def kutu(s: H, u0, v0, u1, v1, z0, z1, renk, ust=None, gecis=True):
    """Işıklı kutu: +gy yüzü (sol-ön) renk -> koyu, +gx yüzü (sağ-ön) daha koyu, üst yüz açık (u boyunca geçiş)."""
    ust = ust or _a(renk, 0.22)
    if gecis:
        s.yuz([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], _a(renk, 0.06), _k(renk, 0.78))
        s.yuz([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], _k(renk, 0.8), _k(renk, 0.6))
        s.yuz([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], _a(ust, 0.12), ust, "x")
    else:
        s.poli([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], renk)
        s.poli([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], _k(renk, 0.75))
        s.poli([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], ust)
    if z1 - z0 >= 1.5:                                               # ön üst kenar parlaması
        s.cizgi((u0, v1, z1), (u1, v1, z1), _a(ust, 0.35), 0.5)


# ======================================================================= ekran içerikleri (doku)
def ekran_doku(tur: str, w: int, h: int, tohum: int) -> Image.Image:
    r = random.Random(tohum)
    im = Image.new("RGBA", (w, h), (10, 15, 32, 255))
    d = ImageDraw.Draw(im)
    for i in range(1, 6):                                             # ızgara
        y = h * i / 6
        d.line([0, y, w, y], fill=(28, 38, 66, 255), width=1)
    for i in range(1, 9):
        x = w * i / 9
        d.line([x, 0, x, h], fill=(22, 30, 56, 255), width=1)
    parilti = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(parilti)
    if tur == "mum":
        n = 22
        y = h * 0.55
        for i in range(n):
            x = w * (i + 0.5) / n
            dy = r.uniform(-0.11, 0.1) * h
            c = (46, 229, 157, 255) if dy <= 0 else (255, 91, 110, 255)
            a, b = sorted((y, y + dy))
            fit = (min(a, b) - r.uniform(2, 7) * h / 100, max(a, b) + r.uniform(2, 7) * h / 100)
            d.line([x, fit[0], x, fit[1]], fill=c, width=max(1, w // 220))
            bw = w / n * 0.32
            d.rectangle([x - bw, a, x + bw, max(a + 2, b)], fill=c)
            pd.rectangle([x - bw * 2, a - 3, x + bw * 2, max(a + 2, b) + 3], fill=c[:3] + (70,))
            y = max(h * 0.12, min(h * 0.85, y + dy))
        d.rectangle([0, h * 0.86, w, h], fill=(16, 22, 44, 255))      # hacim çubukları
        for i in range(n):
            x = w * (i + 0.5) / n
            d.rectangle([x - w / n * 0.3, h - r.uniform(0.02, 0.12) * h, x + w / n * 0.3, h], fill=(60, 84, 140, 255))
    elif tur == "cizgi":
        pts, y = [], h * 0.7
        for i in range(30):
            y = max(h * 0.12, min(h * 0.9, y + r.uniform(-0.07, 0.055) * h))
            pts.append((w * i / 29, y))
        alan = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(alan).polygon(pts + [(w, h), (0, h)], fill=(79, 209, 255, 60))
        im.alpha_composite(alan)
        d.line(pts, fill=(120, 224, 255, 255), width=max(2, w // 120), joint="curve")
        pd.line(pts, fill=(79, 209, 255, 120), width=max(6, w // 40))
        d.ellipse([pts[-1][0] - 5, pts[-1][1] - 5, pts[-1][0] + 5, pts[-1][1] + 5], fill=(255, 255, 255, 255))
    elif tur == "isi":
        for i in range(6):
            for j in range(4):
                v = r.uniform(-1, 1)
                c = _karis((30, 150, 90), (60, 240, 160), max(0, v)) if v >= 0 else _karis((150, 40, 40), (255, 90, 100), -v)
                d.rectangle([w * i / 6 + 2, h * j / 4 + 2, w * (i + 1) / 6 - 2, h * (j + 1) / 4 - 2], fill=c)
                d.rectangle([w * i / 6 + 6, h * j / 4 + 6, w * i / 6 + 6 + w / 20, h * j / 4 + 9], fill=(255, 255, 255, 180))
    elif tur == "dunya":                                               # dünya haritası + işlem noktaları
        cx, cy, R = w / 2, h / 2, min(w, h) * 0.42
        d.ellipse([cx - R * 1.6, cy - R, cx + R * 1.6, cy + R], fill=(18, 40, 80, 255), outline=(60, 110, 180, 255), width=2)
        for x0, y0, ww, hh in ((-1.1, -0.5, 0.7, 0.6), (-0.9, 0.15, 0.35, 0.65), (-0.15, -0.6, 0.5, 0.45), (0.0, -0.1, 0.35, 0.7),
                               (0.45, -0.55, 0.8, 0.55), (0.9, 0.3, 0.35, 0.3)):
            d.ellipse([cx + x0 * R, cy + y0 * R, cx + (x0 + ww) * R, cy + (y0 + hh) * R], fill=(46, 120, 90, 255))
        for _ in range(9):
            x, y = cx + r.uniform(-1.2, 1.2) * R, cy + r.uniform(-0.7, 0.7) * R
            c = (46, 229, 157) if r.random() < 0.6 else (255, 91, 110)
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=c + (255,))
            pd.ellipse([x - 9, y - 9, x + 9, y + 9], fill=c + (90,))
    elif tur == "haber":                                               # haber kanalı: kırmızı bant + başlık satırları + alt yazı
        d.rectangle([0, 0, w, h * 0.22], fill=(196, 40, 36, 255))
        d.rectangle([w * 0.04, h * 0.07, w * 0.3, h * 0.15], fill=(255, 255, 255, 255))
        d.rectangle([w * 0.05, h * 0.3, w * 0.48, h * 0.78], fill=(40, 52, 84, 255))           # görüntü kutusu
        d.polygon([(w * 0.1, h * 0.74), (w * 0.22, h * 0.45), (w * 0.32, h * 0.62), (w * 0.4, h * 0.38), (w * 0.46, h * 0.74)],
                  fill=(70, 96, 150, 255))
        for j in range(5):
            y = h * (0.32 + j * 0.09)
            d.rectangle([w * 0.53, y, w * (0.94 - r.uniform(0, 0.2)), y + h * 0.04], fill=(220, 228, 240, 255))
        d.rectangle([0, h * 0.84, w, h], fill=(20, 26, 48, 255))
        x = w * 0.02
        while x < w:
            ww = r.uniform(0.06, 0.14) * w
            c = (46, 229, 157) if r.random() < 0.55 else (255, 91, 110)
            d.rectangle([x, h * 0.88, x + ww * 0.55, h * 0.96], fill=(200, 210, 230, 255))
            d.rectangle([x + ww * 0.6, h * 0.88, x + ww * 0.85, h * 0.96], fill=c + (255,))
            x += ww
    elif tur == "kod":                                                 # editör: renkli kod satırları
        renkler = [(199, 146, 234), (130, 170, 255), (195, 232, 141), (247, 140, 108), (238, 255, 255)]
        for j in range(12):
            y = h * (0.05 + j * 0.078)
            x = w * (0.05 + 0.04 * r.choice((0, 0, 1, 2)))
            d.rectangle([w * 0.01, y, w * 0.03, y + h * 0.035], fill=(70, 80, 110, 255))
            for _ in range(r.randint(2, 4)):
                ww = r.uniform(0.06, 0.2) * w
                d.rectangle([x, y, min(w * 0.97, x + ww), y + h * 0.035], fill=r.choice(renkler) + (255,))
                x += ww + w * 0.02
    elif tur == "tablo":                                               # tablo: başlık şeridi + ızgara + kazanç sütunu
        d.rectangle([0, 0, w, h], fill=(236, 241, 247, 255))
        d.rectangle([0, 0, w, h * 0.14], fill=(46, 184, 114, 255))
        for j in range(1, 8):
            d.line([0, h * (0.14 + j * 0.11), w, h * (0.14 + j * 0.11)], fill=(170, 186, 204, 255), width=1)
        for i in (0.3, 0.55, 0.78):
            d.line([w * i, h * 0.14, w * i, h], fill=(170, 186, 204, 255), width=1)
        for j in range(7):
            y = h * (0.17 + j * 0.11)
            d.rectangle([w * 0.03, y, w * 0.24, y + h * 0.05], fill=(90, 104, 126, 255))
            c = (30, 150, 90) if r.random() < 0.6 else (200, 60, 60)
            d.rectangle([w * 0.82, y, w * 0.82 + r.uniform(0.06, 0.14) * w, y + h * 0.05], fill=c + (255,))
    else:                                                              # sayi: rakam tablosu
        for j in range(7):
            y = h * (j + 0.6) / 7.5
            d.rectangle([w * 0.06, y, w * 0.4, y + h * 0.045], fill=(150, 170, 200, 255))
            c = (46, 229, 157, 255) if r.random() < 0.6 else (255, 91, 110, 255)
            d.rectangle([w * 0.6, y, w * 0.6 + r.uniform(0.15, 0.32) * w, y + h * 0.045], fill=c)
    im.alpha_composite(parilti.filter(ImageFilter.GaussianBlur(max(2, w // 80))))
    yans = Image.new("L", (w, h), 0)                                   # cam yansıması: üst sol köşeden çapraz
    ImageDraw.Draw(yans).polygon([(0, 0), (w * 0.55, 0), (w * 0.25, h), (0, h)], fill=26)
    im.paste(Image.new("RGBA", (w, h), (255, 255, 255, 255)), (0, 0), yans)
    return im


def ekran_oturt(s: H, doku_: Image.Image, u0, u1, v, z0, z1):
    """Doku -> +gy yüzü (v sabit, u0..u1, z0..z1) afin dönüşümle."""
    K = s.K
    # çıkış (X, Y) -> giriş (tx, ty): u = (X - ox)/(16K) + v ; z = (u + v)*8 - (Y - oy)/K
    w, h = doku_.size
    du = u1 - u0
    # tx = (u - u0)/du*w = ((X-ox)/(16K) + v - u0)/du*w
    a = w / (du * 16 * K)
    b = 0.0
    c = (-s.ox / (16 * K) + v - u0) / du * w
    # ty = (z1 - z)/(z1-z0)*h ; z = (X-ox)/(16K)*8 + 2v*8 - (Y-oy)/K = (X-ox)/(2K) + 16v - (Y-oy)/K
    dz = z1 - z0
    d_ = -h / (dz * 2 * K)
    e = h / (dz * K)
    f = (z1 - (-s.ox / (2 * K) + 16 * v + s.oy / K)) / dz * h
    kat = doku_.transform((s.w, s.h), Image.AFFINE, (a, b, c, d_, e, f), resample=Image.BICUBIC)
    m = Image.new("L", (s.w, s.h), 0)
    ImageDraw.Draw(m).polygon([s.P(u0, v, z0), s.P(u1, v, z0), s.P(u1, v, z1), s.P(u0, v, z1)], fill=255)
    s.im.paste(kat, (0, 0), m)


# ======================================================================= masa (işlem: 3 monitör)
def monitor(s: H, u, v, icerik: str, tohum: int):
    kasa = (24, 26, 34, 255)
    kutu(s, u - 0.05, v - 0.05, u + 0.05, v + 0.04, 15, 19.5, (60, 64, 76, 255))       # ayak
    kutu(s, u - 0.18, v - 0.14, u + 0.18, v + 0.06, 15, 15.6, (70, 74, 86, 255))       # taban
    kutu(s, u - 0.34, v - 0.03, u + 0.34, v + 0.03, 19, 31.5, kasa, ust=(54, 58, 70, 255))
    ekran_oturt(s, ekran_doku(icerik, 260, 170, tohum), u - 0.31, u + 0.31, v + 0.031, 19.7, 30.8)


def masa_islem(icerikler=("mum", "isi", "sayi"), tohum=1):
    """2×1 işlem masası (kişi +gy tarafında, sırtı bize): grafit tabla, panel ayak + çekmece, klavye/fare, 3 monitör."""
    s = H(2, 1, 40)
    s.golge(1.0, 0.5, 1.05, 0.5, alfa=70, bulan=2.4, kay=0.12)
    g, gu = (58, 63, 85, 255), (84, 92, 120, 255)
    kutu(s, 0.06, 0.12, 0.17, 0.86, 0, 13, _k(g, 0.9))
    kutu(s, 1.2, 0.12, 1.9, 0.86, 0, 13, g)
    for z in (4.3, 8.6):
        s.cizgi((1.24, 0.86, z), (1.86, 0.86, z), _k(g, 0.6), 0.6)
        s.cizgi((1.45, 0.86, z + 2.2), (1.65, 0.86, z + 2.2), (150, 156, 176, 255), 0.8)       # tutamak
    s.yuz([(0.17, 0.8, 3), (1.2, 0.8, 3), (1.2, 0.8, 13), (0.17, 0.8, 13)], _k(g, 0.82), _k(g, 0.6))
    kutu(s, 0.0, 0.05, 2.0, 0.92, 13, 15, g, ust=gu)
    r = random.Random(tohum)
    for i, ic in enumerate(icerikler):
        monitor(s, 0.32 + i * 0.66, 0.28, ic, tohum * 10 + i)
    kutu(s, 0.3, 0.64, 0.95, 0.82, 15, 15.7, (34, 36, 44, 255), ust=(52, 56, 66, 255))      # klavye
    kd = ImageDraw.Draw(s.im)
    for j in range(3):
        for i in range(12):
            x, y = s.P(0.34 + i * 0.05, 0.67 + j * 0.05, 15.75)
            kd.rectangle([x - s.K * 0.35, y - s.K * 0.2, x + s.K * 0.35, y + s.K * 0.2], fill=(80, 86, 100, 255))
    kutu(s, 1.05, 0.68, 1.15, 0.8, 15, 15.9, (40, 42, 52, 255), ust=(90, 96, 112, 255))    # fare
    if r.random() < 0.6:                                              # kupa
        cx, cy = s.P(1.6, 0.55, 15)
        _, ty = s.P(1.6, 0.55, 19.5)
        rr = 2.2 * s.K
        renk = r.choice([(196, 72, 60), (232, 232, 236), (60, 110, 196)])
        for i in range(int(2 * rr) + 1):
            s.d.line([cx - rr + i, ty, cx - rr + i, cy], fill=_karis(_a(renk + (255,), 0.25), _k(renk + (255,), 0.55), i / (2 * rr)))
        s.d.ellipse([cx - rr, ty - rr * 0.5, cx + rr, ty + rr * 0.5], fill=(70, 44, 30, 255))
    return s.bitir()


# ======================================================================= koltuk (ters: sırtı izleyiciye)
def koltuk_ters(renk=(77, 110, 158), file=False):
    s = H(1, 1, 30)
    s.golge(0.5, 0.5, 0.42, 0.36, alfa=80, bulan=1.8, kay=0.08)
    g = renk + (255,)
    cx, cy = s.P(0.5, 0.5, 0.6)
    for a in range(5):                                                # yıldız ayak + tekerler
        t = a * 2 * math.pi / 5 + 0.3
        ex, ey = s.P(0.5 + 0.34 * math.cos(t), 0.5 + 0.34 * math.sin(t), 0.6)
        s.d.line([cx, cy, ex, ey], fill=(40, 42, 50, 255), width=round(0.9 * s.K))
        s.d.ellipse([ex - 1.1 * s.K, ey - 0.6 * s.K, ex + 1.1 * s.K, ey + 1.0 * s.K], fill=(18, 18, 22, 255))
    kutu(s, 0.46, 0.46, 0.54, 0.54, 1, 8, (150, 156, 168, 255))                       # gaz pistonu
    kutu(s, 0.2, 0.24, 0.8, 0.78, 8, 10.6, g, ust=_a(g, 0.18))                        # oturak
    kutu(s, 0.17, 0.32, 0.24, 0.72, 10.6, 14.5, _k(g, 0.6))                            # kolçak
    kutu(s, 0.76, 0.32, 0.83, 0.72, 10.6, 14.5, _k(g, 0.6))
    kutu(s, 0.22, 0.72, 0.78, 0.84, 9, 21, (40, 44, 56, 255))                          # sırt çerçevesi
    if file:                                                          # file: ızgara dokulu yarı saydam ağ
        s.yuz([(0.26, 0.845, 11), (0.74, 0.845, 11), (0.74, 0.845, 20), (0.26, 0.845, 20)], _a(g, 0.3), _k(g, 0.7))
        for i in range(1, 9):
            s.cizgi((0.26 + i * 0.053, 0.846, 11.2), (0.26 + i * 0.053, 0.846, 19.8), _k(g, 0.55), 0.35)
        for z in range(12, 20):
            s.cizgi((0.26, 0.846, z), (0.74, 0.846, z), _k(g, 0.55), 0.35)
    else:                                                             # kumaş: dikiş çizgileri
        s.yuz([(0.25, 0.845, 10.5), (0.75, 0.845, 10.5), (0.75, 0.845, 20.4), (0.25, 0.845, 20.4)], _a(g, 0.18), _k(g, 0.62))
        for z in (13.5, 16.8):
            s.cizgi((0.27, 0.846, z), (0.73, 0.846, z), _k(g, 0.5), 0.4)
    return s.bitir()


# ======================================================================= ayaklı büyük ekran
def buyuk_ekran(icerik="mum", tohum=3):
    s = H(2, 1, 52)
    s.golge(1.0, 0.5, 0.8, 0.35, alfa=60, bulan=2.0)
    kutu(s, 0.5, 0.3, 1.5, 0.7, 0, 1.5, (44, 48, 60, 255))
    kutu(s, 0.92, 0.44, 1.08, 0.56, 1.5, 17, (60, 64, 78, 255))
    kutu(s, 0.04, 0.44, 1.96, 0.56, 16, 47, (22, 24, 32, 255), ust=(50, 54, 66, 255))
    ekran_oturt(s, ekran_doku(icerik, 520, 230, tohum), 0.1, 1.9, 0.561, 17.5, 45.6)
    pr = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))                   # ekran ışığı halesi
    ImageDraw.Draw(pr).polygon([s.P(0.0, 0.62, 15), s.P(2.0, 0.62, 15), s.P(2.0, 0.62, 48), s.P(0.0, 0.62, 48)],
                               fill=(80, 170, 255, 22))
    s.im.alpha_composite(pr.filter(ImageFilter.GaussianBlur(3 * s.K)))
    return s.bitir()


# ======================================================================= sunucu dolabı
def sunucu(tohum=7):
    s = H(1, 1, 52)
    s.golge(0.5, 0.5, 0.45, 0.4, alfa=80, bulan=1.6)
    kutu(s, 0.15, 0.2, 0.85, 0.8, 0, 47, (34, 40, 66, 255), ust=(70, 80, 116, 255))
    s.yuz([(0.19, 0.801, 2), (0.81, 0.801, 2), (0.81, 0.801, 45), (0.19, 0.801, 45)], (40, 50, 84, 255), (18, 22, 40, 255))
    r = random.Random(tohum)
    led = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(led)
    for z in np.arange(4, 44, 3.4):
        s.cizgi((0.21, 0.802, z), (0.79, 0.802, z), (64, 74, 112, 255), 0.4)
        for i, u in enumerate((0.25, 0.3, 0.35, 0.72)):
            if r.random() < 0.65:
                c = (92, 255, 138) if i < 3 else (255, 184, 74)
                x, y = s.P(u, 0.803, z + 1.5)
                s.d.ellipse([x - 0.45 * s.K, y - 0.45 * s.K, x + 0.45 * s.K, y + 0.45 * s.K], fill=c + (255,))
                ld.ellipse([x - 1.6 * s.K, y - 1.6 * s.K, x + 1.6 * s.K, y + 1.6 * s.K], fill=c + (90,))
    s.im.alpha_composite(led.filter(ImageFilter.GaussianBlur(0.9 * s.K)))
    cam = Image.new("L", (s.w, s.h), 0)                                # cam kapı yansıması
    ImageDraw.Draw(cam).polygon([s.P(0.19, 0.801, 45), s.P(0.45, 0.801, 45), s.P(0.3, 0.801, 2), s.P(0.19, 0.801, 2)], fill=30)
    s.im.paste(Image.new("RGBA", (s.w, s.h), (255, 255, 255, 255)), (0, 0), cam)
    return s.bitir()


# ======================================================================= su sebili
def su():
    s = H(1, 1, 46)
    s.golge(0.5, 0.5, 0.36, 0.3, alfa=70, bulan=1.6)
    kutu(s, 0.25, 0.25, 0.75, 0.75, 0, 25, (236, 238, 242, 255), ust=(250, 251, 253, 255))
    kutu(s, 0.4, 0.751, 0.62, 0.77, 13, 17, (60, 64, 76, 255), gecis=False)
    for u, c in ((0.46, (60, 120, 220)), (0.56, (220, 70, 60))):
        x, y = s.P(u, 0.775, 15.5)
        s.d.ellipse([x - 0.6 * s.K, y - 0.6 * s.K, x + 0.6 * s.K, y + 0.6 * s.K], fill=c + (255,))
    cx, by = s.P(0.5, 0.5, 25)
    _, ty = s.P(0.5, 0.5, 40)
    rr = 6.2 * s.K
    sise = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sise)
    for i in range(int(2 * rr) + 1):
        f = i / (2 * rr)
        c = _karis((200, 236, 255), (60, 140, 210), f ** 0.7)
        sd.line([cx - rr + i, ty, cx - rr + i, by], fill=c[:3] + (200,))
    sd.ellipse([cx - rr, ty - rr * 0.5, cx + rr, ty + rr * 0.5], fill=(190, 228, 250, 220))
    sd.line([cx - rr * 0.55, ty + 2 * s.K, cx - rr * 0.55, by - 2 * s.K], fill=(255, 255, 255, 170), width=round(0.8 * s.K))
    s.im.alpha_composite(sise)
    return s.bitir()


# ======================================================================= saksı bitkisi
def bitki(tohum=11):
    from .doku import agac_hd
    s = H(1, 1, 40)
    s.golge(0.5, 0.5, 0.36, 0.3, alfa=70, bulan=1.6)
    cx, by = s.P(0.5, 0.5, 0)
    _, ty = s.P(0.5, 0.5, 9)
    rr = 5.6 * s.K
    for i in range(int(2 * rr) + 1):                                  # konik saksı
        f = i / (2 * rr)
        c = _karis((222, 220, 214), (130, 128, 124), f ** 0.8)
        s.d.line([cx - rr + i, ty, cx - rr * 0.82 + i * 0.82, by], fill=c)
    s.d.ellipse([cx - rr, ty - rr * 0.48, cx + rr, ty + rr * 0.48], fill=(232, 230, 224, 255))
    s.d.ellipse([cx - rr * 0.82, ty - rr * 0.36, cx + rr * 0.82, ty + rr * 0.36], fill=(74, 52, 36, 255))
    im, ax, ay, _ = agac_hd(0, tohum, boy=0.55)
    im = im.resize((im.width * YUMUSAK, im.height * YUMUSAK), Image.LANCZOS)
    s.im.alpha_composite(im, (int(cx - ax * YUMUSAK), int(ty - ay * YUMUSAK + 2 * s.K)))
    return s.bitir()


# ======================================================================= oturan kişi (sırttan; masaya, −gy yönüne bakar)
def _kure(s: H, cx, cy, r, renk, guc=1.0):
    """Ekran uzayında Lambert gölgeli küre (baş, saç topuzu)."""
    x0, y0 = int(cx - r - 1), int(cy - r - 1)
    n = int(2 * r + 3)
    Y, X = np.mgrid[0:n, 0:n].astype(np.float32)
    dx, dy = (X + x0 - cx) / r, (Y + y0 - cy) / r
    m = dx * dx + dy * dy <= 1
    dz = np.sqrt(np.clip(1 - dx * dx - dy * dy, 0, 1))
    dif = np.clip(dx * ISIK[0] + dy * ISIK[1] + dz * ISIK[2], 0, 1)
    t = 0.32 + 0.78 * dif * guc
    rgba = np.zeros((n, n, 4), np.uint8)
    rgba[..., :3] = np.clip(np.array(renk[:3], np.float32)[None, None, :] * t[..., None], 0, 255).astype(np.uint8)
    rgba[..., 3] = (m * 255).astype(np.uint8)
    s.im.alpha_composite(Image.fromarray(rgba, "RGBA"), (x0, y0))


def kisi_oturan_arka(g: dict, tohum=5):
    """1×1 karo, karo merkezinde oturan kişi, sırtı izleyiciye (+gy). Gövde: omuzlu yuvarlak blok (gömlek geçişi + kumaş
    gürültüsü), kollar masaya uzanır, ense, Lambert gölgeli baş, saç stili (at kuyruğu / uzun / topuz / kısa), kulaklık."""
    s = H(1, 1, 50)
    ten, sac, ust = _c(g["ten"]), _c(g["sac"]), _c(g["ust"])
    K_ = s.K
    gen = {"ince": 0.88, "genis": 1.15}.get(g.get("beden"), 1.0)
    w = 0.23 * gen
    # kollar (masaya, −gy): üst kol yanlarda, ön kol ileri — gövdenin arkasında kalır
    for su_ in (-1, 1):
        u_ = 0.5 + su_ * (w + 0.02)
        kutu(s, u_ - 0.05, 0.32, u_ + 0.05, 0.6, 17.5, 21, _k(ust, 0.85))
        kutu(s, u_ - 0.045, 0.1, u_ + 0.045, 0.34, 16, 18, ten)
    # gövde: kutu + omuz yuvarlatması
    kutu(s, 0.5 - w, 0.5, 0.5 + w, 0.68, 12, 28.5, ust, ust=_a(ust, 0.2))
    for su_ in (-1, 1):
        x, y = s.P(0.5 + su_ * (w - 0.03), 0.66, 27.6)
        s.d.ellipse([x - 2.6 * K_, y - 1.6 * K_, x + 2.6 * K_, y + 1.8 * K_], fill=_a(ust, 0.08))
    # kumaş kırışıkları + gürültü (sırt yüzü)
    for i in range(3):
        u_ = 0.5 - w * 0.6 + i * w * 0.6
        s.cizgi((u_, 0.681, 14), (u_ + 0.03, 0.681, 24), _k(ust, 0.82), 0.5)
    # ense + baş
    kutu(s, 0.455, 0.55, 0.545, 0.64, 28, 31, _k(ten, 0.92))
    hx_, hy_ = s.P(0.5, 0.6, 35.5)
    r = 5.1 * K_
    _kure(s, hx_, hy_, r, ten)
    stil = g.get("sac_stil", "kisa")
    _kure(s, hx_, hy_ - 0.25 * K_, r * 1.04, sac, 0.95)                 # arkadan baş: saç örter
    sd = s.d
    if stil == "at_kuyrugu":
        sd.polygon([(hx_ - 1.1 * K_, hy_ + 1 * K_), (hx_ + 1.1 * K_, hy_ + 1 * K_), (hx_ + 0.6 * K_, hy_ + 9 * K_),
                    (hx_ - 0.4 * K_, hy_ + 9.5 * K_)], fill=_k(sac, 0.9))
        sd.ellipse([hx_ - 1.2 * K_, hy_ - 0.2 * K_, hx_ + 1.2 * K_, hy_ + 1.6 * K_], fill=(40, 40, 46, 255))   # toka
    elif stil == "uzun":
        sd.polygon([(hx_ - r * 0.95, hy_), (hx_ + r * 0.95, hy_), (hx_ + r * 0.85, hy_ + 11 * K_),
                    (hx_ - r * 0.85, hy_ + 11 * K_)], fill=_k(sac, 0.92))
        for i in range(6):
            x = hx_ - r * 0.8 + i * r * 0.32
            sd.line([x, hy_ + 1 * K_, x + 0.3 * K_, hy_ + 10.5 * K_], fill=_k(sac, 0.75), width=max(1, K_ // 3))
    elif stil == "topuz":
        _kure(s, hx_ + 0.3 * K_, hy_ - r * 0.95, r * 0.5, sac)
    for i in range(5):                                                # saç telleri (ışık)
        x = hx_ - r * 0.6 + i * r * 0.3
        sd.arc([x - r * 0.4, hy_ - r * 0.9, x + r * 0.4, hy_ + r * 0.6], 200, 300, fill=_a(sac, 0.25), width=max(1, K_ // 3))
    if g.get("kulaklik"):
        sd.arc([hx_ - r * 1.12, hy_ - r * 1.2, hx_ + r * 1.12, hy_ + r * 0.9], 190, 350, fill=(26, 28, 34, 255), width=round(0.9 * K_))
        for su_ in (-1, 1):
            x = hx_ + su_ * r * 1.02
            sd.ellipse([x - 1.4 * K_, hy_ - 1.6 * K_, x + 1.4 * K_, hy_ + 1.6 * K_], fill=(30, 32, 40, 255))
            sd.ellipse([x - 0.7 * K_, hy_ - 0.9 * K_, x + 0.3 * K_, hy_ + 0.2 * K_], fill=(80, 86, 100, 255))
    return s.bitir()


# ======================================================================= halı zemin dokusu (oda tabanı, HD)
def hali_doku(w: int, h: int, renk=(81, 104, 140), tohum=31) -> Image.Image:
    rng = np.random.default_rng(tohum)
    lif = rng.normal(0, 1, (h, w)).astype(np.float32)
    leke = gurultu(w, h, 40, tohum)
    f = 0.92 + 0.08 * leke + 0.045 * lif
    rgb = np.clip(np.array(renk, np.float32)[None, None, :] * f[..., None], 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb, np.full((h, w), 255, np.uint8)]), "RGBA")


# ======================================================================= duvar (gx=0) + pencere, HD — doğrudan büyük tuvale
def _yuz_im(im: Image.Image, pts, c0, c1):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    bb = m.getbbox()
    if not bb:
        return
    x0, y0, x1, y1 = bb
    g = Image.linear_gradient("L").resize((max(1, x1 - x0), max(1, y1 - y0)))
    im.paste(Image.composite(Image.new("RGBA", g.size, c1), Image.new("RGBA", g.size, c0), g), (x0, y0), m.crop(bb))


def duvar_x(im: Image.Image, E, k: int, v0: float, v1: float, pencereler, duvar: float = 52):
    """gx=0 iç duvarı (yüzü +gx'e bakar): sıva (yukarı açılan ışık + gürültü), süpürgelik, üst kapak, derinlikli pencere
    (çerçeve, iç pervaz gölgesi, gökyüzü geçişli cam + yansıma, jaluzi, denizlik), dipte ortam gölgesi."""
    _yuz_im(im, [E(0, v0, 0), E(0, v1, 0), E(0, v1, duvar), E(0, v0, duvar)], (136, 156, 170, 255), (98, 118, 134, 255))
    a = np.asarray(im).astype(np.float32)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).polygon([E(0, v0, 0), E(0, v1, 0), E(0, v1, duvar), E(0, v0, duvar)], fill=255)
    mm = np.asarray(m) > 0
    f = 0.97 + 0.06 * gurultu(im.width, im.height, 3.0 * k / 3, 51)
    a[..., :3][mm] *= f[mm][:, None]
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))
    _yuz_im(im, [E(0, v0, 0), E(0, v1, 0), E(0, v1, 4.5), E(0, v0, 4.5)], (78, 94, 112, 255), (52, 64, 80, 255))
    d = ImageDraw.Draw(im)
    d.line([E(0, v0, 4.5), E(0, v1, 4.5)], fill=(140, 158, 176, 255), width=max(1, k // 2))
    d.polygon([E(-0.3, v0, duvar), E(0, v0, duvar), E(0, v1, duvar), E(-0.3, v1, duvar)], fill=(196, 208, 218, 255))
    d.line([E(0, v0, duvar), E(0, v1, duvar)], fill=(226, 232, 238, 255), width=max(1, k // 2))
    for p0 in pencereler:
        p1 = p0 + 2.0
        d.polygon([E(0, p0, 15), E(0, p1, 15), E(0, p1, 45), E(0, p0, 45)], fill=(236, 240, 246, 255))
        _yuz_im(im, [E(0, p0 + .1, 17), E(0, p1 - .1, 17), E(0, p1 - .1, 43), E(0, p0 + .1, 43)], (176, 188, 202, 255), (206, 214, 224, 255))
        _yuz_im(im, [E(0, p0 + .16, 18), E(0, p1 - .16, 18), E(0, p1 - .16, 42), E(0, p0 + .16, 42)], (118, 178, 228, 255), (214, 238, 250, 255))
        yans = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(yans).polygon([E(0, p0 + .3, 18), E(0, p0 + .75, 18), E(0, p0 + 1.15, 42), E(0, p0 + .7, 42)], fill=(255, 255, 255, 60))
        im.alpha_composite(yans)
        for z in np.arange(31, 42, 1.4):                               # jaluzi
            d.line([E(0, p0 + .16, z), E(0, p1 - .16, z)], fill=(226, 232, 240, 255), width=max(1, k))
            d.line([E(0, p0 + .16, z - 0.5), E(0, p1 - .16, z - 0.5)], fill=(150, 162, 180, 255), width=max(1, k // 3))
        d.line([E(0, p0 + 1.0, 42), E(0, p0 + 1.0, 18)], fill=(236, 240, 246, 255), width=max(1, k))       # kayıt
        d.polygon([E(0, p0 - .05, 15), E(0, p1 + .05, 15), E(0.16, p1 + .05, 15), E(0.16, p0 - .05, 15)], fill=(244, 246, 250, 255))
        d.polygon([E(0, p0 - .05, 15), E(0.16, p0 - .05, 15), E(0.16, p0 - .05, 13.8), E(0, p0 - .05, 13.8)], fill=(200, 206, 216, 255))
    ao = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ad_ = ImageDraw.Draw(ao)
    for i, al in enumerate((46, 28, 14)):
        o = 0.22 * (i + 1)
        ad_.polygon([E(0, v0, 0), E(o, v0, 0), E(o, v1, 0), E(0, v1, 0)], fill=(14, 20, 40, al))
    im.alpha_composite(ao.filter(ImageFilter.GaussianBlur(1.6 * k)))
