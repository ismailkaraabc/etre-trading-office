"""BİLANÇO çizim katmanı (11 Kas) — Telegram görselleri panelle aynı dilde: beyaz kâğıt, siyah mürekkep, 1 px çizgi,
metin Geist, rakamlar Geist Mono (etre2/web/fonts, OFL). Ölçüler CSS pikseli; çıktı 2x (telefonda keskin).

    k = Kagit(600)
    k.yazi(24, 20, "Kasa", 12, renk=GRAFIT)
    k.yazi(576, 40, "209,18", 28, kalin=500, sag=True, aralik=-0.04)
    png = k.bitir(yukseklik)
"""
from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).resolve().parent.parent / "web" / "fonts"
OLCEK = 2
# AÇIK tema (28 Kas: koyu tema denendi, kullanıcı açık temayı istedi): beyaz kâğıt, siyah mürekkep; renk yalnız anlam taşır.
MUREKKEP = (10, 10, 10)
GRAFIT = (82, 82, 82)
KURSUN = (115, 115, 115)
SILIK = (163, 163, 163)
CIZGI = (229, 229, 229)
SATIR = (240, 240, 240)
KAGIT = (255, 255, 255)
ARTI = (21, 128, 61)
EKSI = (185, 28, 28)
SPOT = (29, 78, 216)
KAL = (194, 65, 12)
VURGU = MUREKKEP
KIVILCIM = (161, 98, 7)


def renk_isaret(v) -> tuple:
    if v is None or abs(v) < 1e-9:
        return MUREKKEP
    return ARTI if v > 0 else EKSI


@lru_cache(maxsize=64)
def _font(mono: bool, boy: float, kalin: int, olcek: int = OLCEK) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT / ("GeistMono.ttf" if mono else "Geist.ttf")), max(6, round(boy * olcek)))
    try:
        f.set_variation_by_axes([kalin])
    except Exception:  # noqa: BLE001  (değişken eksen yoksa varsayılan ağırlık)
        pass
    return f


class Kagit:
    def __init__(self, w: int, h: int = 3200, zemin=KAGIT, olcek: int = OLCEK):
        # 28 Kas: ölçek kâğıt başına (Telegram sayfaları 3 kat, diğer görseller 2 kat). Önceden modül sabitiydi.
        self.w, self.h, self.o = w, h, int(olcek)
        self.im = Image.new("RGB", (w * self.o, h * self.o), zemin)
        self.d = ImageDraw.Draw(self.im)

    # ------------------------------------------------------------------ ölçüm
    def olc(self, metin: str, boy: float, kalin: int = 400, mono: bool = False, aralik: float = 0.0) -> float:
        f = _font(mono, boy, kalin, self.o)
        if not aralik:
            return f.getlength(metin) / self.o
        return (sum(f.getlength(c) for c in metin) + aralik * boy * self.o * max(0, len(metin) - 1)) / self.o

    def sar(self, metin: str, genislik: float, boy: float, kalin: int = 400, mono: bool = False) -> list[str]:
        out, sat = [], ""
        for k in str(metin).split(" "):
            aday = f"{sat} {k}".strip()
            if self.olc(aday, boy, kalin, mono) <= genislik or not sat:
                sat = aday
            else:
                out.append(sat)
                sat = k
        if sat:
            out.append(sat)
        return out

    def sigdir(self, metin: str, genislik: float, boy: float, kalin: int = 400, mono: bool = False) -> str:
        if self.olc(metin, boy, kalin, mono) <= genislik:
            return metin
        while metin and self.olc(metin + "…", boy, kalin, mono) > genislik:
            metin = metin[:-1]
        return metin + "…"

    # ------------------------------------------------------------------ çizim
    def yazi(self, x: float, y: float, metin, boy: float, renk=MUREKKEP, kalin: int = 400, mono: bool = False,
             sag: bool = False, orta: bool = False, aralik: float = 0.0, genislik: float | None = None) -> float:
        """y = satırın üstü (CSS gibi). Döner: yazının genişliği."""
        metin = str(metin)
        if genislik:
            metin = self.sigdir(metin, genislik, boy, kalin, mono)
        f = _font(mono, boy, kalin, self.o)
        w = self.olc(metin, boy, kalin, mono, aralik)
        if sag:
            x -= w
        elif orta:
            x -= w / 2
        asc = f.getmetrics()[0]
        ust = y * self.o + (boy * 1.25 * self.o - (asc + f.getmetrics()[1])) / 2
        if not aralik:
            self.d.text((x * self.o, ust), metin, font=f, fill=renk)
        else:
            xx = x * self.o
            for c in metin:
                self.d.text((xx, ust), c, font=f, fill=renk)
                xx += f.getlength(c) + aralik * boy * self.o
        return w

    def cizgi(self, x0: float, x1: float, y: float, renk=CIZGI, kalin: float = 1):
        self.d.rectangle([x0 * self.o, y * self.o, x1 * self.o - 1, y * self.o + kalin * self.o - 1], fill=renk)

    def dikey(self, x: float, y0: float, y1: float, renk=CIZGI):
        self.d.rectangle([x * self.o, y0 * self.o, x * self.o + self.o - 1, y1 * self.o], fill=renk)

    def kare(self, x: float, y: float, w: float, h: float, renk, r: float = 0):
        k = [x * self.o, y * self.o, (x + w) * self.o - 1, (y + h) * self.o - 1]
        if r:
            self.d.rounded_rectangle(k, radius=r * self.o, fill=renk)
        else:
            self.d.rectangle(k, fill=renk)

    def nokta(self, x: float, y: float, r: float, renk):
        self.d.ellipse([(x - r) * self.o, (y - r) * self.o, (x + r) * self.o, (y + r) * self.o], fill=renk)

    def isaret(self, x: float, y: float, boy: float, renk=MUREKKEP):
        """Kayık daire (logo): 32 birim ızgara, r 12, boşluk 2 (küçükte 3), kayma ±2."""
        o = boy / 32 * self.o
        g = (3.0 if boy <= 24 else 2.0) / 2
        cx, cy, r = x * self.o + 16 * o, y * self.o + 16 * o, 12 * o
        for yon, dy in ((-1, 2), (1, -2)):
            x0 = cx + yon * g * o
            self.d.pieslice([x0 - r, cy + dy * o - r, x0 + r, cy + dy * o + r], 90 if yon < 0 else 270, 270 if yon < 0 else 450, fill=renk)

    def logo(self, x: float, y: float, boy: float = 22) -> float:
        """İşaret + 'etre'. Döner: bitiş x."""
        self.isaret(x, y, boy, VURGU)
        return x + boy + boy * 0.42 + self.yazi(x + boy + boy * 0.42, y + boy * 0.5 - boy * 0.86 * 1.25 / 2, "etre", boy * 0.86, kalin=500, aralik=-0.05)

    def egri(self, x: float, y: float, w: float, h: float, seri: list, taban: float | None = None, renk=MUREKKEP):
        if not seri or len(seri) < 2:
            return
        adim = max(1, len(seri) // 240)
        p = seri[::adim] + [seri[-1]]
        v = [q[1] for q in p]
        lo, hi = min(v + ([taban] if taban is not None else [])), max(v + ([taban] if taban is not None else []))
        ar = (hi - lo) or 1
        yy = lambda z: y + h - 3 - (z - lo) / ar * (h - 6)  # noqa: E731
        if taban is not None:
            ty = yy(taban)
            xx = x
            while xx < x + w:
                self.cizgi(xx, min(x + w, xx + 2), ty, SILIK)
                xx += 5
        pts = [((x + i / (len(p) - 1) * w) * self.o, yy(q[1]) * self.o) for i, q in enumerate(p)]
        kal = max(2, round(1.6 * self.o))
        if taban is None:
            self.d.line(pts, fill=renk, width=kal, joint="curve")
            son_renk = renk
        else:
            # 11 Kas: yatırılanın üstü yeşil, altı kırmızı (kesişen parça kesişim noktasında bölünür)
            t0 = yy(taban) * self.o
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                a0, a1 = y0 <= t0, y1 <= t0
                if a0 == a1:
                    self.d.line([(x0, y0), (x1, y1)], fill=ARTI if a0 else EKSI, width=kal)
                else:
                    k = (t0 - y0) / (y1 - y0)
                    xm = x0 + (x1 - x0) * k
                    self.d.line([(x0, y0), (xm, t0)], fill=ARTI if a0 else EKSI, width=kal)
                    self.d.line([(xm, t0), (x1, y1)], fill=ARTI if a1 else EKSI, width=kal)
            son_renk = ARTI if p[-1][1] >= taban else EKSI
        sx, sy = pts[-1]
        self.nokta(sx / self.o, sy / self.o, 5, KAGIT)
        self.nokta(sx / self.o, sy / self.o, 3.5, son_renk)
        return sx / self.o, sy / self.o, son_renk

    def bitir(self, yukseklik: float) -> bytes:
        im = self.im.crop((0, 0, self.w * self.o, int(min(self.h, yukseklik) * self.o)))
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        return b.getvalue()
