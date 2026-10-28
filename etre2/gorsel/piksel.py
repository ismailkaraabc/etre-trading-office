"""Piksel sanat üretici — bütün karolar, mobilyalar ve karakterler kodla çizilir (tek tasarım dili, lisans yok).

Ölçek: karo 16 px, karakter 16×24 (ince piksel = daha gerçekçi insan). Bakış: üstten 3/4 (modern ofis oyunları gibi).
Çıktı: web/atlas.png + web/atlas.json (ad -> x, y, w, h). Tarayıcı ve Pillow aynı atlası kullanır.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from PIL import Image

T = 16


def hx(s: str, a: int = 255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def koyu(c, f=0.75):
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f), c[3] if len(c) > 3 else 255)


def acik(c, f=0.25):
    return (int(c[0] + (255 - c[0]) * f), int(c[1] + (255 - c[1]) * f), int(c[2] + (255 - c[2]) * f),
            c[3] if len(c) > 3 else 255)


class Tuval:
    def __init__(self, w: int, h: int):
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.px = self.im.load()
        self.w, self.h = w, h

    def n(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h and c is not None:
            if len(c) == 4 and c[3] < 255:
                o = self.px[x, y]
                a = c[3] / 255
                self.px[x, y] = (int(o[0] * (1 - a) + c[0] * a), int(o[1] * (1 - a) + c[1] * a),
                                 int(o[2] * (1 - a) + c[2] * a), max(o[3], c[3]))
            else:
                self.px[x, y] = c if len(c) == 4 else c + (255,)

    def d(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.n(xx, yy, c)

    def cerceve(self, x, y, w, h, c):
        for xx in range(x, x + w):
            self.n(xx, y, c)
            self.n(xx, y + h - 1, c)
        for yy in range(y, y + h):
            self.n(x, yy, c)
            self.n(x + w - 1, yy, c)

    def cizgi(self, x0, y0, x1, y1, c):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            self.n(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), c)

    def elips(self, cx, cy, rx, ry, c):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            for xx in range(int(cx - rx), int(cx + rx) + 1):
                if ((xx - cx) / max(rx, 0.5)) ** 2 + ((yy - cy) / max(ry, 0.5)) ** 2 <= 1.0:
                    self.n(xx, yy, c)


# ======================================================================= palet
P = {
    "ah_acik": hx("EDB36E"), "ah_koyu": hx("D18E4A"), "ah_cizgi": hx("B4713A"),
    "ceviz": hx("A8612E"), "ceviz_k": hx("7E4520"), "ceviz_a": hx("C97C3E"),
    "mermer": hx("F7F8FB"), "mermer_k": hx("E4E9F2"), "beton": hx("B8C4D4"),
    "duvar": hx("FFF5E1"), "duvar_k": hx("F0DDBA"), "duvar_ust": hx("3B6E8F"), "supurge": hx("9C5F2C"),
    "hali_lacivert": hx("2F62D8"), "hali_bordo": hx("D24B3E"), "hali_yesil": hx("2FB36B"), "hali_gri": hx("8C9BB2"),
    "hali_mor": hx("8B4FD1"), "hali_turkuaz": hx("17B3B0"),
    "lab": hx("FFFFFF"), "lab_k": hx("DCE8F3"),
    "metal": hx("A7B0BC"), "metal_k": hx("6F7987"), "metal_a": hx("CED5DE"),
    "ekran": hx("12202E"), "ekran_y": hx("2CC6A8"), "ekran_k": hx("FF5E5E"), "ekran_m": hx("8E7CF2"), "ekran_a": hx("F2B544"),
    "siyah": hx("1A1D24"), "beyaz": hx("F5F7FA"), "deri": hx("3B2418"), "deri_a": hx("5A3826"),
    "yaprak": hx("3E8E52"), "yaprak_k": hx("2A6338"), "yaprak_a": hx("5DB16E"), "saksi": hx("B5643C"),
    "altin": hx("F2B544"), "altin_k": hx("C98D2C"), "para": hx("6DBE6A"), "para_k": hx("3F8A45"),
    "cam": hx("9FD3F0"), "cam_k": hx("5FA5CF"), "gok_gun": hx("8EC9F0"), "gok_aksam": hx("F09A5E"), "gok_gece": hx("1B2440"),
    "kirmizi": hx("C94B4B"), "mavi": hx("3F6FB5"), "turuncu": hx("E58A3A"), "mor": hx("7E62C9"), "camgobegi": hx("2CC6A8"),
    "golge": (0, 0, 0, 70),
}


# ======================================================================= karolar
def karo_zemin(ad: str) -> Tuval:
    t = Tuval(T, T)
    r = random.Random(ad)
    if ad.startswith("parke"):
        a, k, ac = (P["ah_acik"], P["ah_koyu"], P["ah_cizgi"]) if ad == "parke" else (P["ceviz_a"], P["ceviz"], P["ceviz_k"])
        t.d(0, 0, T, T, a)
        for y in range(0, T, 4):
            t.d(0, y + 3, T, 1, ac)
            ofs = (y // 4 % 2) * 8
            t.d((ofs + 5) % T, y, 1, 3, k)
            for _ in range(3):
                t.n(r.randrange(T), y + r.randrange(3), koyu(a, 0.93))
    elif ad == "mermer":
        for y in range(T):
            for x in range(T):
                t.n(x, y, P["mermer"] if (x // 8 + y // 8) % 2 == 0 else P["mermer_k"])
        for _ in range(5):
            t.n(r.randrange(T), r.randrange(T), acik(P["mermer"], 0.4))
        t.d(0, 0, T, 1, koyu(P["mermer"], 0.92))
        t.d(0, 0, 1, T, koyu(P["mermer"], 0.92))
    elif ad == "lab":
        t.d(0, 0, T, T, P["lab"])
        t.d(0, 0, T, 1, P["lab_k"])
        t.d(0, 0, 1, T, P["lab_k"])
        t.n(8, 8, P["lab_k"])
    elif ad.startswith("hali_"):
        c = P[ad]
        t.d(0, 0, T, T, c)
        for y in range(T):
            for x in range(T):
                if (x + y) % 4 == 0:
                    t.n(x, y, koyu(c, 0.9))
                elif (x * 3 + y) % 7 == 0:
                    t.n(x, y, acik(c, 0.07))
    elif ad == "beton":
        t.d(0, 0, T, T, P["beton"])
        for _ in range(12):
            t.n(r.randrange(T), r.randrange(T), koyu(P["beton"], 0.9))
    elif ad == "seramik":
        for y in range(T):
            for x in range(T):
                t.n(x, y, hx("BFD6E0") if (x // 4 + y // 4) % 2 == 0 else hx("A9C6D3"))
    return t


def karo_duvar(tip: str) -> Tuval:
    """'ust' = duvarın üst kapağı (koyu), 'yuz' = duvar yüzü (açık, süpürgelik), 'yuz_pencere_*' = pencereli yüz."""
    t = Tuval(T, T)
    if tip == "ust":
        t.d(0, 0, T, T, P["duvar_ust"])
        t.d(0, T - 2, T, 2, koyu(P["duvar_ust"], 0.8))
        t.d(0, 0, T, 1, acik(P["duvar_ust"], 0.15))
        return t
    t.d(0, 0, T, T, P["duvar"])
    t.d(0, 0, T, 2, koyu(P["duvar"], 0.85))
    for x in range(0, T, 8):
        t.d(x, 2, 1, T - 5, P["duvar_k"])
    t.d(0, T - 3, T, 3, P["supurge"])
    t.d(0, T - 3, T, 1, acik(P["supurge"], 0.2))
    if tip.startswith("yuz_pencere"):
        gok = {"gun": P["gok_gun"], "aksam": P["gok_aksam"], "gece": P["gok_gece"]}[tip.split("_")[-1]]
        t.d(2, 2, 12, 9, P["metal_k"])
        t.d(3, 3, 10, 7, gok)
        if tip.endswith("gece"):
            for x, y in ((5, 5), (10, 4), (8, 8)):
                t.n(x, y, hx("FFF5C0"))
            for x in range(3, 13):
                if x % 3 == 0:
                    t.d(x, 8, 2, 2, hx("2A3558"))
                    t.n(x, 8, hx("F6D77A"))
        else:
            sehir = koyu(gok, 0.7)
            for x in range(3, 13):
                h = 2 + (x * 7 % 4)
                t.d(x, 10 - h, 1, h, sehir)
        t.d(8, 3, 1, 7, P["metal"])
        t.d(3, 6, 10, 1, P["metal"])
    return t


# ======================================================================= mobilyalar
def mob(ad: str) -> Tuval:
    f = MOBILYA[ad]
    return f()


def _masa(w=32, h=18, ust=None, kenar=None, monitor=True, ekran="ekran_y"):
    ust = ust or P["ceviz_a"]
    kenar = kenar or P["ceviz"]
    t = Tuval(w, h + 14)
    t.d(1, 14 + h - 2, w - 2, 2, P["golge"])
    t.d(0, 14, w, h - 4, ust)
    t.d(0, 14, w, 1, acik(ust, 0.2))
    t.d(0, 14 + h - 4, w, 4, kenar)
    t.d(2, 14 + h - 4, 2, 4, koyu(kenar, 0.8))
    t.d(w - 4, 14 + h - 4, 2, 4, koyu(kenar, 0.8))
    if monitor:
        mx = w // 2 - 7
        t.d(mx, 2, 14, 10, P["siyah"])
        t.d(mx + 1, 3, 12, 8, P["ekran"])
        c = P[ekran]
        y = 9
        for i in range(10):
            y = max(4, min(10, y + (1 if (i * 5) % 3 == 0 else -1)))
            t.n(mx + 1 + i, y, c)
            t.n(mx + 1 + i, y + 1, koyu(c, 0.6))
        t.d(mx + 6, 12, 2, 2, P["metal_k"])
        t.d(mx + 4, 14, 6, 1, P["metal_k"])
        t.d(mx - 2, 16, 18, 3, P["siyah"])
        for k in range(0, 16, 2):
            t.n(mx - 1 + k, 17, P["metal_k"])
        t.d(mx + 18, 16, 3, 4, P["metal_a"])
    return t


def _patron_masasi():
    t = _masa(48, 22, P["ceviz_k"], P["deri"], monitor=False)
    t.d(6, 4, 12, 9, P["siyah"])
    t.d(7, 5, 10, 7, P["ekran"])
    for i in range(10):
        t.n(7 + i, 10 - (i % 4) - i // 3, P["ekran_a"])
    t.d(10, 13, 4, 2, P["metal_k"])
    t.d(28, 16, 8, 2, P["altin"])
    t.d(29, 14, 6, 2, P["altin_k"])
    t.d(38, 15, 6, 5, P["beyaz"])
    t.d(39, 16, 4, 1, P["metal_k"])
    t.d(22, 18, 4, 3, P["siyah"])
    t.n(23, 17, hx("D9D2C5"))
    return t


def _koltuk(renk=None, yuksek=False):
    renk = renk or P["siyah"]
    t = Tuval(16, 16)
    t.d(3, 13, 10, 2, P["golge"])
    if yuksek:
        t.d(3, 0, 10, 8, renk)
        t.d(4, 1, 8, 6, acik(renk, 0.15))
    else:
        t.d(3, 2, 10, 6, renk)
    t.d(2, 7, 12, 5, renk)
    t.d(3, 7, 10, 1, acik(renk, 0.2))
    t.d(7, 12, 2, 2, P["metal_k"])
    t.d(4, 14, 8, 1, P["metal_k"])
    return t


def _bitki(buyuk=False):
    h = 32 if buyuk else 24
    t = Tuval(16, h)
    r = random.Random(h)
    t.d(4, h - 8, 8, 7, P["saksi"])
    t.d(4, h - 8, 8, 1, acik(P["saksi"], 0.25))
    t.d(5, h - 2, 6, 1, koyu(P["saksi"], 0.7))
    for i in range(70 if buyuk else 40):
        a = r.random() * math.pi
        rr = r.random() * (7 if buyuk else 6)
        x = 8 + math.cos(a) * rr * 1.1
        y = (h - 9) - math.sin(a) * rr * (2.2 if buyuk else 1.6)
        t.n(int(x), int(y), r.choice([P["yaprak"], P["yaprak_k"], P["yaprak_a"]]))
    return t


def _kitaplik():
    t = Tuval(32, 32)
    t.d(0, 0, 32, 32, P["ceviz"])
    t.d(1, 1, 30, 30, P["ceviz_k"])
    r = random.Random(5)
    for raf in range(4):
        y = 2 + raf * 7
        x = 2
        while x < 29:
            w = r.choice([2, 2, 3])
            hh = r.choice([5, 6, 6])
            c = r.choice([P["kirmizi"], P["mavi"], P["yaprak"], P["altin_k"], P["beyaz"], P["mor"], P["turuncu"]])
            t.d(x, y + 6 - hh, w, hh, c)
            t.d(x, y + 6 - hh, w, 1, acik(c, 0.3))
            x += w + (1 if r.random() < 0.2 else 0)
        t.d(1, y + 6, 30, 1, P["ceviz_a"])
    return t


def _dolap():
    t = Tuval(16, 24)
    t.d(1, 22, 14, 2, P["golge"])
    t.d(1, 0, 14, 22, P["metal"])
    t.d(1, 0, 14, 1, P["metal_a"])
    for i in range(3):
        y = 2 + i * 7
        t.d(2, y, 12, 6, P["metal_a"])
        t.d(6, y + 2, 4, 1, P["metal_k"])
    return t


def _sunucu(kare=0):
    t = Tuval(16, 32)
    t.d(1, 30, 14, 2, P["golge"])
    t.d(1, 0, 14, 30, P["siyah"])
    r = random.Random(kare + 3)
    for i in range(7):
        y = 2 + i * 4
        t.d(2, y, 12, 3, hx("262B36"))
        for k in range(4):
            on = r.random() < 0.6
            t.n(3 + k * 2, y + 1, hx("3DD68C") if on else hx("1F4A33"))
        t.n(12, y + 1, hx("F2B544") if r.random() < 0.4 else hx("4A3C1E"))
    return t


def _su():
    t = Tuval(16, 24)
    t.d(4, 22, 8, 2, P["golge"])
    t.d(4, 10, 8, 12, P["metal_a"])
    t.d(5, 12, 2, 2, P["mavi"])
    t.d(9, 12, 2, 2, P["kirmizi"])
    t.d(5, 0, 6, 10, hx("9FD3F0", 200))
    t.d(6, 1, 1, 8, hx("DDF1FC"))
    return t


def _kahve():
    t = Tuval(16, 24)
    t.d(2, 22, 12, 2, P["golge"])
    t.d(2, 4, 12, 18, P["siyah"])
    t.d(3, 5, 10, 4, hx("39414F"))
    t.n(4, 6, P["ekran_y"])
    t.d(6, 12, 4, 5, hx("262B36"))
    t.d(7, 15, 2, 2, P["beyaz"])
    return t


def _semaver():
    t = Tuval(32, 24)
    t.d(0, 10, 32, 14, P["ceviz"])
    t.d(0, 10, 32, 1, P["ceviz_a"])
    t.d(4, 0, 8, 11, P["metal_a"])
    t.d(5, 1, 6, 9, P["metal"])
    t.d(6, 0, 4, 1, P["metal_k"])
    for i in range(4):
        x = 15 + i * 4
        t.d(x, 6, 3, 4, hx("F5E9D3", 220))
        t.d(x, 7, 3, 2, hx("B5432A"))
    return t


def _tahta():
    t = Tuval(32, 24)
    t.d(0, 0, 32, 20, P["metal_k"])
    t.d(1, 1, 30, 18, P["beyaz"])
    y = 14
    for x in range(3, 29):
        y = max(4, min(16, y + (1 if x % 5 == 0 else (-1 if x % 3 == 0 else 0))))
        t.n(x, y, P["mavi"])
    t.d(4, 3, 8, 1, P["kirmizi"])
    t.d(4, 5, 6, 1, P["metal_k"])
    t.d(2, 20, 28, 2, P["metal"])
    return t


def _tv(kare=0):
    t = Tuval(48, 32)
    t.d(0, 0, 48, 28, P["siyah"])
    r = random.Random(kare)
    for i, (x, y) in enumerate(((2, 2), (25, 2), (2, 15), (25, 15))):
        t.d(x, y, 21, 11, P["ekran"])
        c = [P["ekran_y"], P["ekran_k"], P["ekran_a"], P["ekran_m"]][(i + kare) % 4]
        yy = 8
        for k in range(19):
            yy = max(1, min(9, yy + r.choice([-1, 0, 1])))
            t.n(x + 1 + k, y + yy, c)
    t.d(20, 28, 8, 4, P["metal_k"])
    return t


def _toplanti():
    t = Tuval(64, 32)
    t.d(2, 28, 60, 3, P["golge"])
    t.elips(32, 15, 30, 12, P["ceviz_k"])
    t.elips(32, 14, 29, 11, P["ceviz_a"])
    t.elips(32, 13, 26, 8, acik(P["ceviz_a"], 0.1))
    for x in (16, 32, 48):
        t.d(x - 3, 12, 6, 4, P["beyaz"])
    return t


def _kasa():
    t = Tuval(24, 24)
    t.d(1, 22, 22, 2, P["golge"])
    t.d(1, 2, 22, 20, hx("4C5563"))
    t.d(2, 3, 20, 18, hx("5E6878"))
    t.elips(12, 12, 5, 5, P["metal_a"])
    t.elips(12, 12, 3, 3, P["metal_k"])
    t.d(11, 6, 2, 3, P["altin"])
    return t


def _para():
    t = Tuval(16, 10)
    for i in range(3):
        t.d(1 + i * 4, 6 - i * 2, 10, 3, P["para"])
        t.d(1 + i * 4, 6 - i * 2, 10, 1, acik(P["para"], 0.3))
        t.d(5 + i * 4, 6 - i * 2, 2, 3, P["para_k"])
    return t


def _yazici():
    t = Tuval(16, 16)
    t.d(1, 14, 14, 2, P["golge"])
    t.d(1, 6, 14, 8, P["metal_a"])
    t.d(3, 2, 10, 5, P["beyaz"])
    t.d(3, 10, 10, 2, P["siyah"])
    t.n(12, 8, P["ekran_y"])
    return t


def _lamba():
    t = Tuval(16, 24)
    t.d(5, 22, 6, 2, P["golge"])
    t.d(7, 6, 2, 16, P["metal_k"])
    t.d(4, 0, 8, 6, hx("F6E2A8"))
    t.d(4, 0, 8, 1, hx("FFF4D0"))
    t.d(5, 21, 6, 2, P["metal_k"])
    return t


def _saat():
    t = Tuval(16, 16)
    t.elips(8, 8, 7, 7, P["siyah"])
    t.elips(8, 8, 6, 6, P["beyaz"])
    t.cizgi(8, 8, 8, 4, P["siyah"])
    t.cizgi(8, 8, 11, 8, P["kirmizi"])
    return t


def _tablo():
    t = Tuval(32, 16)
    t.d(0, 0, 32, 16, P["altin_k"])
    t.d(2, 2, 28, 12, hx("2F4F6B"))
    t.d(2, 9, 28, 5, hx("3E6B4F"))
    t.elips(22, 6, 3, 3, hx("F6D77A"))
    return t


def _hali(renk):
    def f():
        t = Tuval(48, 32)
        t.d(0, 0, 48, 32, P[renk])
        t.cerceve(2, 2, 44, 28, P["altin_k"])
        t.cerceve(4, 4, 40, 24, acik(P[renk], 0.2))
        for x in range(8, 40, 8):
            t.elips(x + 2, 16, 2, 2, P["altin_k"])
        return t
    return f


def _resepsiyon():
    t = Tuval(48, 24)
    t.d(1, 22, 46, 2, P["golge"])
    t.d(0, 6, 48, 16, P["beyaz"])
    t.d(0, 6, 48, 3, P["ceviz_a"])
    t.d(0, 20, 48, 2, P["metal_k"])
    t.d(18, 12, 12, 6, P["altin"])
    t.d(19, 13, 10, 4, P["altin_k"])
    return t


def _lab_tezgah():
    t = Tuval(48, 30)
    t.d(1, 28, 46, 2, P["golge"])
    t.d(0, 14, 48, 12, P["metal_a"])
    t.d(0, 14, 48, 1, P["beyaz"])
    t.d(0, 24, 48, 4, P["metal_k"])
    for i, x in enumerate((3, 18, 33)):
        t.d(x, 2, 12, 9, P["siyah"])
        t.d(x + 1, 3, 10, 7, P["ekran"])
        c = [P["ekran_y"], P["ekran_m"], P["ekran_a"]][i]
        for k in range(8):
            t.n(x + 2 + k, 8 - (k * (i + 1)) % 5, c)
        t.d(x + 5, 11, 2, 3, P["metal_k"])
    t.d(16, 16, 3, 6, hx("9FD3F0", 200))
    t.d(16, 19, 3, 3, P["camgobegi"])
    return t


def _kanepe(renk="hali_lacivert"):
    def f():
        t = Tuval(32, 16)
        c = P[renk]
        t.d(1, 14, 30, 2, P["golge"])
        t.d(0, 2, 32, 6, koyu(c, 0.85))
        t.d(0, 7, 32, 6, c)
        t.d(0, 2, 3, 11, koyu(c, 0.7))
        t.d(29, 2, 3, 11, koyu(c, 0.7))
        t.d(15, 7, 1, 6, koyu(c, 0.8))
        return t
    return f


def _otomat():
    t = Tuval(16, 32)
    t.d(1, 30, 14, 2, P["golge"])
    t.d(1, 0, 14, 30, P["kirmizi"])
    t.d(2, 2, 9, 20, hx("9FD3F0", 220))
    for y in range(3, 21, 4):
        for x in range(3, 10, 3):
            t.d(x, y, 2, 3, random.Random(x * y).choice([P["altin"], P["mavi"], P["yaprak"], P["beyaz"]]))
    t.d(12, 6, 2, 6, P["siyah"])
    t.d(3, 24, 8, 3, P["siyah"])
    return t


def _asansor():
    t = Tuval(32, 32)
    t.d(0, 0, 32, 32, P["metal_k"])
    t.d(2, 4, 13, 28, P["metal_a"])
    t.d(17, 4, 13, 28, P["metal_a"])
    t.d(15, 4, 2, 28, P["metal_k"])
    t.d(13, 0, 6, 3, P["siyah"])
    t.n(15, 1, P["ekran_k"])
    return t


def _cop():
    t = Tuval(8, 10)
    t.d(1, 2, 6, 8, P["metal_k"])
    t.d(0, 1, 8, 2, P["metal"])
    return t


def _kupa():
    t = Tuval(8, 12)
    t.d(2, 9, 4, 3, P["ceviz"])
    t.d(3, 7, 2, 2, P["altin_k"])
    t.d(1, 1, 6, 6, P["altin"])
    t.n(0, 2, P["altin_k"])
    t.n(7, 2, P["altin_k"])
    return t


def _kure():
    t = Tuval(16, 16)
    t.d(6, 13, 4, 3, P["ceviz"])
    t.elips(8, 7, 6, 6, P["mavi"])
    t.d(4, 5, 4, 3, P["yaprak"])
    t.d(9, 8, 3, 3, P["yaprak"])
    return t


def _anten():
    t = Tuval(16, 24)
    t.d(7, 6, 2, 18, P["metal_k"])
    t.elips(8, 4, 6, 3, P["metal_a"])
    t.n(8, 1, P["ekran_k"])
    return t


def _dosya_yigini():
    t = Tuval(16, 12)
    for i in range(4):
        t.d(2 + (i % 2), 9 - i * 2, 12, 2, hx("F2E6C8") if i % 2 else hx("E5D5AE"))
        t.n(3, 10 - i * 2, koyu(hx("E5D5AE"), 0.7))
    return t


def _paspas_kova():
    t = Tuval(16, 16)
    t.d(3, 8, 9, 7, P["mavi"])
    t.d(3, 8, 9, 1, acik(P["mavi"], 0.3))
    t.cizgi(12, 0, 8, 14, P["ceviz"])
    return t


MOBILYA = {
    "masa": lambda: _masa(), "masa_kirmizi": lambda: _masa(ekran="ekran_k"), "masa_mor": lambda: _masa(ekran="ekran_m"),
    "masa_altin": lambda: _masa(ekran="ekran_a"), "masa_beyaz": lambda: _masa(32, 18, P["beyaz"], P["metal_k"]),
    "masa_genis": lambda: _masa(48, 18), "patron_masasi": _patron_masasi,
    "koltuk": lambda: _koltuk(), "koltuk_deri": lambda: _koltuk(P["deri"], True), "koltuk_mavi": lambda: _koltuk(P["mavi"]),
    "bitki": lambda: _bitki(), "bitki_buyuk": lambda: _bitki(True), "kitaplik": _kitaplik, "dolap": _dolap,
    "sunucu": lambda: _sunucu(0), "sunucu_2": lambda: _sunucu(1), "su": _su, "kahve": _kahve, "semaver": _semaver,
    "tahta": _tahta, "tv": lambda: _tv(0), "tv_2": lambda: _tv(1), "toplanti": _toplanti, "kasa": _kasa, "para": _para,
    "yazici": _yazici, "lamba": _lamba, "saat": _saat, "tablo": _tablo, "hali_bordo": _hali("hali_bordo"),
    "hali_lacivert": _hali("hali_lacivert"), "resepsiyon": _resepsiyon, "lab_tezgah": _lab_tezgah,
    "kanepe": _kanepe(), "kanepe_bordo": _kanepe("hali_bordo"), "otomat": _otomat, "asansor": _asansor, "cop": _cop,
    "kupa": _kupa, "kure": _kure, "anten": _anten, "dosya": _dosya_yigini, "kova": _paspas_kova,
}


# ======================================================================= karakterler
SAC_STILI = ("kisa", "yan", "uzun", "topuz", "kel", "kivircik", "at_kuyrugu", "kep", "basortu", "dalgali")


def karakter_kareleri(k: dict) -> dict[str, Tuval]:
    """k: {ten, sac, sac_stil, ust, ust2, alt, ayakkabi, aksesuar}. Döner: kare adı -> 16x24 tuval.
    Kareler: {yon}_{dur|y0..y3|otur|otur1|tel|tasi} ; yon: a (aşağı), u (yukarı), s (sol), g (sağ)."""
    out = {}
    for yon in "ausg":
        out[f"{yon}_dur"] = _insan(k, yon, 0, "dur")
        for f in range(4):
            out[f"{yon}_y{f}"] = _insan(k, yon, f, "yuru")
    for f in range(2):
        out[f"a_otur{f}"] = _insan(k, "a", f, "otur")
        out[f"u_otur{f}"] = _insan(k, "u", f, "otur")
    out["a_tel"] = _insan(k, "a", 0, "tel")
    out["a_tasi"] = _insan(k, "a", 0, "tasi")
    out["a_el"] = _insan(k, "a", 0, "el")
    return out


def _insan(k: dict, yon: str, kare: int, poz: str) -> Tuval:
    t = Tuval(16, 24)
    ten = hx(k["ten"])
    sac = hx(k["sac"])
    ust = hx(k["ust"])
    ust2 = hx(k.get("ust2") or k["ust"])
    alt = hx(k["alt"])
    ayk = hx(k.get("ayakkabi", "2A2420"))
    stil = k.get("sac_stil", "kisa")
    otur = poz == "otur"
    zipla = 1 if poz == "yuru" and kare in (1, 3) else 0
    oy = zipla
    # gölge
    t.d(4, 22, 8, 2, P["golge"])
    # bacaklar
    if not otur:
        if poz == "yuru":
            adim = [0, 1, 0, -1][kare]
        else:
            adim = 0
        if yon in "au":
            t.d(5, 18 + oy, 3, 4 - max(0, adim), alt)
            t.d(8, 18 + oy, 3, 4 - max(0, -adim), alt)
            t.d(5, 22 + oy - max(0, adim), 3, 1, ayk)
            t.d(8, 22 + oy - max(0, -adim), 3, 1, ayk)
        else:
            on = 1 if yon == "g" else -1
            t.d(6 + adim * on, 18 + oy, 3, 4, alt)
            t.d(7 - adim * on, 18 + oy, 3, 4, koyu(alt, 0.85))
            t.d(6 + adim * on + (1 if yon == "g" else -1), 22 + oy, 3, 1, ayk)
            t.d(7 - adim * on, 22 + oy, 3, 1, koyu(ayk, 0.8))
    else:
        t.d(5, 18, 6, 2, alt)
        t.d(5, 20, 2, 2, alt)
        t.d(9, 20, 2, 2, alt)
    # gövde
    gy = 10 + oy
    t.d(4, gy + 1, 8, 8, ust)
    t.d(5, gy, 6, 1, ust)
    t.d(4, gy + 1, 8, 1, acik(ust, 0.15))
    if k.get("aksesuar") == "onluk" or "beyaz_onluk" in (k.get("ek") or ()):
        pass
    if k.get("ust2") and yon == "a":
        t.d(7, gy + 1, 2, 6, ust2)          # gömlek / kravat şeridi
        if k.get("kravat"):
            t.d(7, gy + 2, 2, 5, hx(k["kravat"]))
    if yon == "u":
        t.d(4, gy + 1, 8, 8, koyu(ust, 0.92))
    # kollar
    salla = [0, 1, 0, -1][kare] if poz == "yuru" else 0
    if yon in "au":
        if poz in ("otur",) and yon == "a":
            t.d(3, gy + 2, 2, 5, koyu(ust, 0.85))
            t.d(11, gy + 2, 2, 5, koyu(ust, 0.85))
            el = 1 if kare else 0
            t.d(4 + el, gy + 7, 2, 1, ten)
            t.d(10 - el, gy + 7, 2, 1, ten)
        elif poz == "tel":
            t.d(3, gy + 2, 2, 6, koyu(ust, 0.85))
            t.d(3, gy + 8, 2, 1, ten)
            t.d(11, gy - 1, 2, 5, koyu(ust, 0.85))
            t.d(11, gy - 3, 2, 2, ten)
            t.d(12, gy - 5, 2, 4, P["siyah"])
        elif poz == "tasi":
            t.d(3, gy + 3, 10, 2, koyu(ust, 0.85))
            t.d(3, gy + 5, 10, 1, ten)
        elif poz == "el":
            t.d(3, gy + 2, 2, 6, koyu(ust, 0.85))
            t.d(11, gy - 2, 2, 6, koyu(ust, 0.85))
            t.d(11, gy - 4, 2, 2, ten)
        else:
            t.d(3, gy + 2 + max(0, salla), 2, 6, koyu(ust, 0.85))
            t.d(11, gy + 2 + max(0, -salla), 2, 6, koyu(ust, 0.85))
            t.d(3, gy + 8 + max(0, salla), 2, 1, ten)
            t.d(11, gy + 8 + max(0, -salla), 2, 1, ten)
    else:
        x = 7 + (salla if yon == "g" else -salla)
        t.d(x, gy + 2, 2, 6, koyu(ust, 0.8))
        t.d(x, gy + 8, 2, 1, ten)
    # baş
    by = 2 + oy
    t.d(5, by + 1, 6, 7, ten)
    t.d(4, by + 2, 8, 5, ten)
    t.d(5, by + 7, 6, 1, koyu(ten, 0.85))
    if yon == "a":
        t.n(6, by + 5, hx("2A2020"))
        t.n(9, by + 5, hx("2A2020"))
        t.n(6, by + 4, koyu(sac, 0.9) if stil != "kel" else koyu(ten, 0.8))
        t.n(9, by + 4, koyu(sac, 0.9) if stil != "kel" else koyu(ten, 0.8))
        t.d(7, by + 7, 2, 1, koyu(ten, 0.7))
        if k.get("gozluk"):
            t.d(5, by + 5, 3, 1, P["siyah"])
            t.d(8, by + 5, 3, 1, P["siyah"])
            t.n(6, by + 5, hx("9FD3F0"))
            t.n(9, by + 5, hx("9FD3F0"))
        if k.get("biyik"):
            t.d(6, by + 6, 4, 1, koyu(sac, 0.8))
        if k.get("sakal"):
            t.d(5, by + 6, 6, 2, koyu(sac, 0.85))
            t.d(7, by + 6, 2, 1, koyu(ten, 0.7))
        if k.get("puro"):
            t.d(9, by + 7, 4, 1, hx("6B4428"))
            t.n(13, by + 7, hx("FF7A3A"))
    elif yon in "sg":
        ex = 5 if yon == "s" else 10
        t.n(ex, by + 5, hx("2A2020"))
        t.n(ex - 1 if yon == "s" else ex + 1, by + 6, koyu(ten, 0.8))
        if k.get("gozluk"):
            t.d(ex - 1, by + 5, 3, 1, P["siyah"])
    # saç
    _sac(t, stil, sac, yon, by)
    if k.get("kulaklik"):
        t.d(4, by + 1, 8, 1, P["siyah"])
        t.d(3, by + 3, 2, 3, P["siyah"])
        t.d(11, by + 3, 2, 3, P["siyah"])
    if k.get("tepsi") and poz in ("dur", "yuru", "tasi") and yon in "as":
        t.d(1, gy + 4, 6, 1, P["metal_a"])
        t.d(2, gy + 2, 2, 2, hx("B5432A"))
        t.d(4, gy + 2, 2, 2, hx("B5432A"))
    if k.get("paspas") and poz in ("dur", "yuru"):
        t.cizgi(13, gy - 2, 12, 21, P["ceviz"])
        t.d(10, 21, 5, 2, hx("8FA0B8"))
    if k.get("fener") and poz in ("dur", "yuru"):
        t.d(12, gy + 5, 2, 3, P["siyah"])
        t.n(13, gy + 5, hx("FFF4B0"))
    return t


def _sac(t: Tuval, stil: str, c, yon: str, by: int):
    k = koyu(c, 0.8)
    if stil == "kel":
        if yon != "a":
            t.d(4, by + 3, 8, 3, c)
        t.d(5, by + 1, 6, 1, acik(koyu(c, 1.0), 0.0) if False else None)
        return
    if stil == "basortu":
        t.d(4, by, 8, 4, c)
        t.d(3, by + 2, 2, 7, c)
        t.d(11, by + 2, 2, 7, c)
        t.d(4, by + 8, 8, 2, c)
        t.d(5, by + 1, 6, 1, acik(c, 0.2))
        if yon == "u":
            t.d(4, by + 2, 8, 7, c)
        return
    if stil == "kep":
        t.d(4, by, 8, 3, c)
        t.d(4 if yon != "s" else 2, by + 2, 10, 1, k)
        t.d(4, by + 3, 1, 2, hx("3A2A20"))
        t.d(11, by + 3, 1, 2, hx("3A2A20"))
        return
    t.d(4, by, 8, 3, c)
    t.d(5, by - 1, 6, 1, c)
    t.d(4, by, 8, 1, acik(c, 0.15))
    if stil in ("kisa", "kivircik"):
        t.d(4, by + 3, 1, 2, c)
        t.d(11, by + 3, 1, 2, c)
        if stil == "kivircik":
            for x in range(4, 12, 2):
                t.n(x, by - 1, k)
    elif stil == "yan":
        t.d(4, by + 3, 2, 2, c)
        t.d(10, by + 3, 2, 1, c)
        t.d(6, by + 2, 5, 1, k)
    elif stil in ("uzun", "dalgali"):
        t.d(3, by + 2, 2, 9, c)
        t.d(11, by + 2, 2, 9, c)
        if stil == "dalgali":
            for y in range(by + 3, by + 11, 2):
                t.n(3, y, k)
                t.n(12, y, k)
    elif stil == "topuz":
        t.elips(8, by - 2, 2, 2, c)
        t.d(4, by + 3, 1, 2, c)
        t.d(11, by + 3, 1, 2, c)
    elif stil == "at_kuyrugu":
        t.d(4, by + 3, 1, 2, c)
        t.d(11, by + 3, 1, 2, c)
        if yon in "ug":
            t.d(11, by + 3, 2, 6, c)
        if yon == "s":
            t.d(3, by + 3, 2, 6, c)
    if yon == "u":
        t.d(4, by + 1, 8, 6, c)
        t.d(5, by + 7, 6, 1, k)


# ======================================================================= atlas
class Atlas:
    def __init__(self, gen: int = 1024):
        self.gen = gen
        self.parcalar: list[tuple[str, Tuval]] = []

    def ekle(self, ad: str, t: Tuval):
        self.parcalar.append((ad, t))

    def paketle(self) -> tuple[Image.Image, dict]:
        # rafa yerleştir (yüksekliğe göre)
        sira = sorted(self.parcalar, key=lambda p: -p[1].h)
        x = y = raf_h = 0
        yer = {}
        for ad, t in sira:
            if x + t.w > self.gen:
                x, y = 0, y + raf_h
                raf_h = 0
            yer[ad] = (x, y, t.w, t.h)
            x += t.w
            raf_h = max(raf_h, t.h)
        yuk = y + raf_h
        im = Image.new("RGBA", (self.gen, yuk), (0, 0, 0, 0))
        for ad, t in self.parcalar:
            px, py, _, _ = yer[ad]
            im.paste(t.im, (px, py))
        return im, {k: list(v) for k, v in yer.items()}


def atlas_uret(karakterler: dict[str, dict], hedef: Path) -> dict:
    a = Atlas()
    for ad in ("parke", "parke_koyu", "mermer", "lab", "beton", "seramik", "hali_lacivert", "hali_bordo", "hali_yesil",
               "hali_gri", "hali_mor", "hali_turkuaz"):
        a.ekle(f"z_{ad}", karo_zemin(ad))
    for tip in ("ust", "yuz", "yuz_pencere_gun", "yuz_pencere_aksam", "yuz_pencere_gece"):
        a.ekle(f"d_{tip}", karo_duvar(tip))
    for ad in MOBILYA:
        a.ekle(f"m_{ad}", mob(ad))
    for kod, spec in karakterler.items():
        for kare, t in karakter_kareleri(spec).items():
            a.ekle(f"k_{kod}_{kare}", t)
    im, yer = a.paketle()
    hedef.mkdir(parents=True, exist_ok=True)
    im.save(hedef / "atlas.png", optimize=True)
    (hedef / "atlas.json").write_text(json.dumps(yer), encoding="utf-8")
    return yer
