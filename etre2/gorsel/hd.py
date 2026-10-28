"""Dış mekân HD nesneleri (24 Eki, ofis görseli v5): araba (iki yön + Lambo), sokak lambası, bank, çeşme.

Ağaçlarla aynı dil (doku.agac_hd): 3B görünümlü, kontursuz, yumuşak gölgeli. Geometri ızgara biriminde (u, v, z px) tanımlanır,
HD × YUMUSAK katında çizilir (her yüz kendi ışık geçişiyle), sonra HD katına LANCZOS ile küçültülür -> pürüzsüz kenar.
Işık sol-üstten: +gy yüzü (ekranda sol-ön) açık, +gx yüzü (sağ-ön) koyu, üst yüz en açık; gölge sağ-aşağı.
Çıktı: (RGBA [HD px], çapa x, çapa y) — çapa = nesnenin P(0, 0) köşesi (izo.S ile aynı sözleşme).
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter

from .doku import HD

YUMUSAK = 2                                   # süper örnekleme (kenar yumuşatma)
GOLGE_ACIK = [True]                           # 24 Eki v7: bina içi özel çizimlerde kapalı


def _k(c, f):
    return tuple(max(0, min(255, int(x * f))) for x in c[:3]) + (c[3] if len(c) > 3 else 255,)


def _a(c, f):
    return tuple(int(x + (255 - x) * f) for x in c[:3]) + (c[3] if len(c) > 3 else 255,)


def _karis(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3)) + (255,)


class H:
    """HD tuval: a×b karo taban, yuk px yükseklik. P(u, v, z) çizim pikseline (süper örneklemeli) çevirir."""

    def __init__(self, a: float, b: float, yuk: float, pay: float = 10):
        self.K = HD * YUMUSAK
        self.w = int(((a + b) * 16 + 2 * pay) * self.K)
        self.h = int(((a + b) * 8 + yuk + 2 * pay) * self.K)
        self.ox, self.oy = (b * 16 + pay) * self.K, (yuk + pay) * self.K
        self.im = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def P(self, u, v, z=0.0):
        return (self.ox + (u - v) * 16 * self.K, self.oy + ((u + v) * 8 - z) * self.K)

    def poli(self, nok, renk):
        self.d.polygon([self.P(*n) for n in nok], fill=renk)

    def yuz(self, nok, c0, c1, yon: str = "y"):
        """Geçişli yüz: c0 -> c1 (yon 'y': ekranda yukarıdan aşağı, 'x': soldan sağa)."""
        pts = [self.P(*n) for n in nok]
        m = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        bb = m.getbbox()
        if not bb:
            return
        x0, y0, x1, y1 = bb
        g = Image.linear_gradient("L")
        if yon == "x":
            g = g.rotate(90, expand=True).transpose(Image.FLIP_LEFT_RIGHT)
        g = g.resize((max(1, x1 - x0), max(1, y1 - y0)))
        katman = Image.composite(Image.new("RGBA", g.size, c1), Image.new("RGBA", g.size, c0), g)
        self.im.paste(katman, (x0, y0), m.crop(bb))

    def cizgi(self, a, b, renk, w=1.0):
        self.d.line([self.P(*a), self.P(*b)], fill=renk, width=max(1, round(w * YUMUSAK)))

    def golge(self, u, v, ru, rv, alfa=110, bulan=2.2, kay=0.25):
        if not GOLGE_ACIK[0]:                        # iç mekân: gölgeyi zemin çiziyor (çift gölge olmasın)
            return
        """Zemin düzleminde yumuşak gölge elipsi (ışık sol-üst -> +u yönüne kayık)."""
        k = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        pts = [self.P(u + kay + ru * math.cos(t), v + kay * 0.4 + rv * math.sin(t)) for t in [i * math.pi / 24 for i in range(48)]]
        ImageDraw.Draw(k).polygon(pts, fill=(14, 18, 16, alfa))
        self.im.alpha_composite(k.filter(ImageFilter.GaussianBlur(bulan * self.K)))

    def daire_dikey_v(self, u0, v, zc, r, renk):
        """+gy yüzü düzleminde (v sabit) daire — tekerlek."""
        pts = [self.P(u0 + r / 16 * 1.25 * math.cos(t), v, zc + r * math.sin(t)) for t in [i * math.pi / 16 for i in range(32)]]
        self.d.polygon(pts, fill=renk)

    def elips_zemin(self, u, v, r, z, renk, rv=None):
        rv = r if rv is None else rv
        pts = [self.P(u + r * math.cos(t), v + rv * math.sin(t), z) for t in [i * math.pi / 32 for i in range(64)]]
        self.d.polygon(pts, fill=renk)

    def bitir(self):
        im = self.im.resize((self.w // YUMUSAK, self.h // YUMUSAK), Image.LANCZOS)
        return im, self.ox / YUMUSAK, self.oy / YUMUSAK


# ======================================================================= araba
def araba(govde=(46, 107, 214), lambo=False, ters=False):
    """2×1 karo, +gx yönünde (ters: −gx). Yuvarlak hatlı gövde, eğimli ön cam, gökyüzü yansıyan camlar, jantlı tekerler,
    farlar/stoplar, cilalı boya parlaması, yumuşak gölge."""
    g = tuple(govde[:3]) + (255,)
    s = H(2, 1, 22 if not lambo else 16)
    U = (lambda u: 2 - u) if ters else (lambda u: u)
    s.golge(1.0, 0.5, 1.12, 0.6, alfa=125, bulan=1.6, kay=0.18)
    zt = 5.6 if lambo else 7.6                                       # gövde üst kotu
    za = 1.8                                                         # gövde alt kotu
    # gövde yan yüzü (+gy): üstte ışık, belde parlak çizgi, altta koyu
    s.yuz([(0.05, 0.88, za), (1.95, 0.88, za), (1.95, 0.88, zt), (0.05, 0.88, zt)], _a(g, 0.22), _k(g, 0.55))
    # uç yüz (+gx): ileri -> ön (ızgara + farlar), ters -> arka (stoplar)
    s.yuz([(1.95, 0.12, za), (1.95, 0.88, za), (1.95, 0.88, zt), (1.95, 0.12, zt)], _k(g, 0.85), _k(g, 0.5))
    if lambo:                                                        # kama: üst yüz önde alçalır
        on, ark = (0.05, 1.95) if ters else (1.95, 0.05)
        s.yuz([(ark, 0.12, zt + 0.8), (on, 0.12, zt - 1.2), (on, 0.88, zt - 1.2), (ark, 0.88, zt + 0.8)], _a(g, 0.45), _a(g, 0.1), "x")
    else:
        s.yuz([(0.05, 0.12, zt), (1.95, 0.12, zt), (1.95, 0.88, zt), (0.05, 0.88, zt)], _a(g, 0.42), _a(g, 0.12), "x")
    s.cizgi((0.08, 0.88, zt - 0.4), (1.92, 0.88, zt - 0.4), _a(g, 0.6), 1.0)        # omuz parlaması
    s.cizgi((0.08, 0.88, za + 0.3), (1.92, 0.88, za + 0.3), (20, 22, 28, 255), 1.0)  # marşpiye
    # uç yüz detayları
    if not ters:
        for v0, v1 in ((0.17, 0.32), (0.68, 0.83)):
            s.yuz([(1.96, v0, zt - 2.6), (1.96, v1, zt - 2.6), (1.96, v1, zt - 1.0), (1.96, v0, zt - 1.0)], (255, 252, 232, 255), (226, 222, 200, 255))
        s.poli([(1.96, 0.38, za + 1.4), (1.96, 0.62, za + 1.4), (1.96, 0.62, za + 3.0), (1.96, 0.38, za + 3.0)], (28, 30, 36, 255))
    else:
        for v0, v1 in ((0.14, 0.3), (0.7, 0.86)):
            s.yuz([(1.96, v0, zt - 2.4), (1.96, v1, zt - 2.4), (1.96, v1, zt - 1.0), (1.96, v0, zt - 1.0)], (255, 90, 80, 255), (170, 20, 24, 255))
        s.poli([(1.96, 0.36, za + 1.2), (1.96, 0.64, za + 1.2), (1.96, 0.64, za + 2.6), (1.96, 0.36, za + 2.6)], (222, 224, 230, 255))
    # kabin
    if lambo:
        cb = [(U(0.62), 0.2, zt + 0.4), (U(1.4), 0.2, zt - 0.2), (U(1.05), 0.3, zt + 3.4), (U(0.72), 0.3, zt + 3.6)]
        ust_u0, ust_u1, zc, cv0, cv1 = 0.72, 1.05, zt + 3.4, 0.3, 0.7
        alt_u0, alt_u1, zb = 0.62, 1.4, zt
    else:
        ust_u0, ust_u1, zc, cv0, cv1 = 0.7, 1.22, 13.6, 0.25, 0.75
        alt_u0, alt_u1, zb = 0.5, 1.48, zt
    cam_ust, cam_alt = ((206, 228, 244, 255), (52, 76, 108, 255)) if not lambo else ((120, 146, 186, 255), (16, 20, 34, 255))
    a0, a1 = sorted((U(alt_u0), U(alt_u1)))
    b0, b1 = sorted((U(ust_u0), U(ust_u1)))
    # yan cam (+gy) + direkler
    s.yuz([(a0, 0.82, zb), (a1, 0.82, zb), (b1, cv1, zc), (b0, cv1, zc)], cam_ust, cam_alt)
    orta = (a0 + a1) / 2
    s.poli([(orta - 0.04, 0.82, zb), (orta + 0.04, 0.82, zb), ((b0 + b1) / 2 + 0.04, cv1, zc), ((b0 + b1) / 2 - 0.04, cv1, zc)], _k(g, 0.7))
    # uç cam (+gx yüzü): ileride ön cam, tersde arka cam
    s.yuz([(a1, 0.18, zb), (a1, 0.82, zb), (b1, cv1, zc), (b1, cv0, zc)], cam_ust if not ters else _k(cam_ust, 0.8), cam_alt)
    for i in range(2):                                               # ön camda çapraz parlama
        f = 0.3 + i * 0.25
        s.cizgi((a1 + (b1 - a1) * 0.15, 0.18 + 0.64 * f, zb + 1), (a1 + (b1 - a1) * 0.8, 0.18 + 0.64 * (f + 0.12), zc - 1),
                (240, 248, 255, 150), 1.2)
    # tavan
    s.yuz([(b0, cv0, zc), (b1, cv0, zc), (b1, cv1, zc), (b0, cv1, zc)], _a(g, 0.5), _a(g, 0.15), "x")
    if lambo:                                                        # arka kanat
        ka = U(0.12)
        for v_ in (0.25, 0.75):
            s.poli([(ka - 0.03, v_, zt), (ka + 0.03, v_, zt), (ka + 0.03, v_, zt + 2.6), (ka - 0.03, v_, zt + 2.6)], (24, 24, 28, 255))
        s.yuz([(ka - 0.1, 0.14, zt + 2.6), (ka + 0.1, 0.14, zt + 2.6), (ka + 0.1, 0.86, zt + 2.6), (ka - 0.1, 0.86, zt + 2.6)],
              (60, 60, 66, 255), (20, 20, 24, 255), "x")
    # tekerlekler (+gy tarafı): lastik, jant, göbek
    for uu in (0.42, 1.56):
        u_ = U(uu)
        s.daire_dikey_v(u_, 0.885, 2.7, 2.9, (22, 22, 26, 255))
        s.daire_dikey_v(u_, 0.89, 2.7, 1.7, (168, 174, 186, 255))
        s.daire_dikey_v(u_ - 0.01, 0.895, 2.75, 0.9, (90, 96, 108, 255))
    # boya parlaması: kaput/tavan üstünde yumuşak beyaz leke
    pr = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))
    ImageDraw.Draw(pr).ellipse([*s.P((b0 + b1) / 2 - 0.15, cv0 + 0.1, zc + 0.5), *s.P((b0 + b1) / 2 + 0.25, cv0 + 0.4, zc - 0.5)],
                               fill=(255, 255, 255, 70))
    s.im.alpha_composite(pr.filter(ImageFilter.GaussianBlur(1.2 * s.K)))
    return s.bitir()


# ======================================================================= sokak lambası
def lamba():
    """Metal direk (silindir geçişi), kol, LED başlık (alt yüzü ışıklı), taban kaidesi, uzun ince gölge."""
    s = H(1, 1, 66)
    k = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))                  # gölge: güneşten uzağa uzanan ince şerit
    ImageDraw.Draw(k).polygon([s.P(0.48, 0.52), s.P(0.56, 0.48), s.P(2.6, 1.35), s.P(2.5, 1.45)], fill=(14, 18, 16, 80))
    s.im.alpha_composite(k.filter(ImageFilter.GaussianBlur(1.2 * s.K)))
    s.yuz([(0.38, 0.62, 0), (0.62, 0.62, 0), (0.62, 0.62, 3), (0.38, 0.62, 3)], (96, 102, 118, 255), (48, 52, 62, 255))
    s.yuz([(0.62, 0.38, 0), (0.62, 0.62, 0), (0.62, 0.62, 3), (0.62, 0.38, 3)], (62, 66, 78, 255), (34, 36, 44, 255))
    s.poli([(0.38, 0.38, 3), (0.62, 0.38, 3), (0.62, 0.62, 3), (0.38, 0.62, 3)], (120, 126, 142, 255))
    cx, cy = s.P(0.5, 0.5, 3)
    _, ty = s.P(0.5, 0.5, 58)
    r = 1.1 * s.K
    for i in range(int(2 * r) + 1):                                  # silindir: soldan sağa ışık -> gölge
        f = i / max(1, 2 * r)
        c = _karis((150, 158, 176), (30, 34, 44), f ** 0.8)
        s.d.line([cx - r + i, ty, cx - r + i, cy], fill=c)
    hx_, hy_ = s.P(0.5, 0.5, 58)                                     # kol (ekranda sağa) + başlık
    s.d.line([hx_, hy_, hx_ + 7 * s.K, hy_ - 1.2 * s.K], fill=(52, 58, 72, 255), width=round(0.9 * s.K))
    s.d.polygon([(hx_ + 4 * s.K, hy_ - 2.4 * s.K), (hx_ + 11 * s.K, hy_ - 2.8 * s.K), (hx_ + 11.5 * s.K, hy_ - 0.6 * s.K),
                 (hx_ + 4.2 * s.K, hy_ - 0.2 * s.K)], fill=(44, 48, 60, 255))
    s.d.polygon([(hx_ + 4.6 * s.K, hy_ - 0.3 * s.K), (hx_ + 11 * s.K, hy_ - 0.7 * s.K), (hx_ + 10.6 * s.K, hy_ + 0.5 * s.K),
                 (hx_ + 5 * s.K, hy_ + 0.8 * s.K)], fill=(255, 246, 206, 255))
    s.d.line([hx_ + 4.2 * s.K, hy_ - 2.3 * s.K, hx_ + 11 * s.K, hy_ - 2.7 * s.K], fill=(120, 128, 146, 255), width=s.K // 2)
    return s.bitir()


# ======================================================================= bank
def bank():
    """2×1: dökme demir ayaklar + kolçaklar, aralıklı ahşap oturak ve sırt çıtaları (damar tonlu), yumuşak gölge."""
    s = H(2, 1, 20)
    s.golge(1.0, 0.5, 1.0, 0.45, alfa=90, bulan=1.6)
    demir_a, demir_k = (70, 74, 86, 255), (30, 32, 40, 255)
    for u in (0.18, 1.82):                                           # yan ayak + kolçak
        s.yuz([(u - 0.05, 0.75, 0), (u + 0.05, 0.75, 0), (u + 0.05, 0.75, 6), (u - 0.05, 0.75, 6)], demir_a, demir_k)
        s.yuz([(u - 0.05, 0.25, 0), (u - 0.05, 0.75, 0), (u - 0.05, 0.75, 1.2), (u - 0.05, 0.25, 1.2)], demir_a, demir_k)
        s.yuz([(u - 0.05, 0.28, 6), (u + 0.05, 0.28, 6), (u + 0.05, 0.8, 9.5), (u - 0.05, 0.8, 9.5)], demir_a, demir_k)
    ahsap = [((196, 138, 86), (136, 88, 50)), ((188, 128, 78), (128, 82, 46)), ((202, 146, 92), (142, 94, 54))]
    for i, (v0, v1) in enumerate(((0.3, 0.43), (0.47, 0.6), (0.64, 0.77))):          # oturak çıtaları
        a, b = ahsap[i % 3]
        s.yuz([(0.1, v1, 5.4), (1.9, v1, 5.4), (1.9, v1, 6.6), (0.1, v1, 6.6)], b + (255,), _k(b + (255,), 0.75))
        s.yuz([(0.1, v0, 6.6), (1.9, v0, 6.6), (1.9, v1, 6.6), (0.1, v1, 6.6)], a + (255,), b + (255,), "x")
    for i, (z0, z1) in enumerate(((8.2, 10.0), (11.0, 12.8))):       # sırt çıtaları (eğik)
        a, b = ahsap[(i + 1) % 3]
        s.yuz([(0.1, 0.26, z0), (1.9, 0.26, z0), (1.9, 0.22, z1), (0.1, 0.22, z1)], a + (255,), b + (255,), "x")
        s.poli([(0.1, 0.22, z1), (1.9, 0.22, z1), (1.9, 0.28, z1), (0.1, 0.28, z1)], _a(a + (255,), 0.25))
    return s.bitir()


# ======================================================================= çeşme
def cesme():
    """2×2: taş havuz (yan duvar geçişi + açık kenar taşı), dalgalı su yüzü, orta sütun + üst çanak, fıskiye suyu, damlalar."""
    s = H(2, 2, 34)
    s.golge(1.0, 1.0, 1.15, 1.0, alfa=95, bulan=2.0, kay=0.2)
    cu, cv, R = 1.0, 1.0, 0.95
    tas_a, tas_k = (214, 208, 196, 255), (150, 144, 134, 255)
    # havuz yan duvarı: ön yarı çember şeridi (z 0..6), açıdan açıya geçiş
    n = 48
    for i in range(n):
        t0, t1 = -math.pi / 4 + i * math.pi / n, -math.pi / 4 + (i + 1) * math.pi / n
        f = 0.5 + 0.5 * math.cos(t0 + math.pi / 4 - math.pi / 2 - 0.6)                # sol-ön aydınlık
        c = _karis(tas_k, tas_a, max(0.0, min(1.0, f)))
        s.poli([(cu + R * math.cos(t0), cv + R * math.sin(t0), 0), (cu + R * math.cos(t1), cv + R * math.sin(t1), 0),
                (cu + R * math.cos(t1), cv + R * math.sin(t1), 6), (cu + R * math.cos(t0), cv + R * math.sin(t0), 6)], c)
    s.elips_zemin(cu, cv, R, 6, (226, 220, 208, 255))                 # kenar taşı
    s.elips_zemin(cu, cv, R * 0.8, 6, (110, 116, 120, 255))           # iç duvar gölgesi
    su = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))                  # su yüzü: derinden açığa + dalga halkaları
    sd = ImageDraw.Draw(su)
    for i in range(10):
        f = i / 9
        r_ = R * 0.78 * (1 - f * 0.92)
        sd.polygon([s.P(cu + r_ * math.cos(t) - 0.05 * f, cv + r_ * math.sin(t) - 0.05 * f, 4.6)
                    for t in [j * math.pi / 32 for j in range(64)]], fill=_karis((52, 118, 164), (132, 196, 228), f))
    for r_ in (0.32, 0.5, 0.66):
        sd.line([s.P(cu + r_ * math.cos(t), cv + r_ * math.sin(t), 4.7) for t in [j * math.pi / 24 for j in range(49)]],
                fill=(214, 238, 250, 120), width=s.K // 2)
    s.im.alpha_composite(su)
    # orta sütun + üst çanak
    bx, by = s.P(cu, cv, 4.6)
    _, ty = s.P(cu, cv, 15)
    r = 0.11 * 16 * s.K
    for i in range(int(2 * r) + 1):
        f = i / max(1, 2 * r)
        s.d.line([bx - r + i, ty, bx - r + i, by], fill=_karis(tas_a, tas_k, f ** 0.9))
    s.elips_zemin(cu, cv, 0.36, 15, (190, 184, 172, 255))
    s.elips_zemin(cu, cv, 0.3, 15.4, (92, 156, 196, 255))
    # fıskiye: tepeden yükselen su + çanaktan ve tepeden düşen yaylar (yarı saydam), damlalar
    sp = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(sp)
    tx, tyy = s.P(cu, cv, 24)
    _, cy15 = s.P(cu, cv, 15.6)
    pd.line([bx, cy15, tx, tyy], fill=(226, 244, 255, 200), width=round(0.8 * s.K))
    for k_ in range(10):
        a = k_ * 2 * math.pi / 10
        ex, ey = s.P(cu + 0.34 * math.cos(a), cv + 0.34 * math.sin(a), 15.4)
        pts = []
        for j in range(13):
            f = j / 12
            pts.append((tx + (ex - tx) * f, tyy + (ey - tyy) * f - math.sin(f * math.pi) * 3.2 * s.K))
        pd.line(pts, fill=(214, 238, 252, 150), width=max(1, s.K // 2))
    for k_ in range(14):                                              # çanaktan havuza süzülen perde
        a = k_ * 2 * math.pi / 14
        x0, y0 = s.P(cu + 0.36 * math.cos(a), cv + 0.36 * math.sin(a), 15)
        x1, y1 = s.P(cu + 0.52 * math.cos(a), cv + 0.52 * math.sin(a), 4.7)
        pd.line([x0, y0, (x0 + x1) / 2 + (x1 - x0) * 0.2, (y0 + y1) / 2, x1, y1], fill=(220, 240, 252, 110), width=max(1, s.K // 2))
    s.im.alpha_composite(sp.filter(ImageFilter.GaussianBlur(0.35 * s.K)))
    return s.bitir()


# ======================================================================= reklam panosu (otopark çıkışı, caddeye bakar)
def _pano_doku(w: int, h: int) -> Image.Image:
    """Pano yüzü: lacivert geçiş, ETRE v2 logosu, parlayan yükseliş grafiği, ince çerçeve ışığı."""
    from .pfont import logo
    im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    g = Image.linear_gradient("L").resize((w, h))
    im = Image.composite(Image.new("RGBA", (w, h), (8, 14, 34, 255)), Image.new("RGBA", (w, h), (24, 40, 86, 255)), g)
    d = ImageDraw.Draw(im)
    for i in range(1, 7):                                             # arka ızgara
        d.line([0, h * i / 7, w, h * i / 7], fill=(36, 54, 104, 255), width=1)
    lg = logo(6, alt=True)
    olc = min(w * 0.5 / lg.width, h * 0.62 / lg.height)
    lg = lg.resize((int(lg.width * olc), int(lg.height * olc)), Image.NEAREST)
    im.alpha_composite(lg, (int(w * 0.06), int((h - lg.height) / 2)))
    pts, y = [], h * 0.78                                             # yükseliş grafiği (sağ yarı)
    for i in range(16):
        y = max(h * 0.18, min(h * 0.85, y - math.sin(i * 1.7) * h * 0.05 - h * 0.035))
        pts.append((w * 0.6 + w * 0.36 * i / 15, y))
    alan = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(alan).polygon(pts + [(pts[-1][0], h * 0.9), (pts[0][0], h * 0.9)], fill=(46, 229, 157, 50))
    im.alpha_composite(alan)
    par = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(par).line(pts, fill=(46, 229, 157, 140), width=max(8, w // 50))
    im.alpha_composite(par.filter(ImageFilter.GaussianBlur(max(3, w // 90))))
    d.line(pts, fill=(140, 255, 200, 255), width=max(3, w // 160), joint="curve")
    x, y = pts[-1]
    d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255, 255))
    d.rectangle([0, 0, w - 1, h - 1], outline=(242, 181, 68, 255), width=max(2, w // 220))
    return im


def bilboard(b: float = 1.5):
    """(4·b)×1 karo reklam panosu: iki çelik direk + bakım iskelesi, geniş pano (yüzü +gy, caddeye bakar), üstte üç spot
    lamba ve panoya düşen ışık konileri, yumuşak yer gölgesi."""
    from .hd_ic import ekran_oturt
    s = H(4 * b, 1, 74 * b)
    _P, _cz, _yz = s.P, s.cizgi, s.yuz
    s.P = lambda u, v, z=0.0: _P(u * b, v, z * b)                       # ölçekli geometri (4×1 tasarım)
    s.golge(2.0, 0.5, 2.1, 0.55, alfa=90, bulan=2.6, kay=0.35)
    celik_a, celik_k = (150, 156, 170, 255), (70, 74, 88, 255)
    for u in (1.0, 3.0):                                              # direkler (kare profil)
        s.yuz([(u - 0.07, 0.57, 0), (u + 0.07, 0.57, 0), (u + 0.07, 0.57, 34), (u - 0.07, 0.57, 34)], celik_a, celik_k)
        s.yuz([(u + 0.07, 0.43, 0), (u + 0.07, 0.57, 0), (u + 0.07, 0.57, 34), (u + 0.07, 0.43, 34)], celik_k, (40, 42, 52, 255))
        s.yuz([(u - 0.16, 0.36, 0), (u + 0.16, 0.36, 0), (u + 0.16, 0.64, 0), (u - 0.16, 0.64, 0)], (120, 124, 132, 255), (90, 94, 102, 255))
    # pano kasası
    s.yuz([(0.05, 0.6, 32), (3.95, 0.6, 32), (3.95, 0.6, 66), (0.05, 0.6, 66)], (40, 44, 58, 255), (24, 26, 36, 255))
    s.yuz([(3.95, 0.4, 32), (3.95, 0.6, 32), (3.95, 0.6, 66), (3.95, 0.4, 66)], (30, 32, 42, 255), (18, 20, 28, 255))
    s.yuz([(0.05, 0.4, 66), (3.95, 0.4, 66), (3.95, 0.6, 66), (0.05, 0.6, 66)], (96, 102, 120, 255), (70, 74, 90, 255), "x")
    s.P = _P
    ekran_oturt(s, _pano_doku(1200, 520), 0.15 * b, 3.85 * b, 0.601, 33.5 * b, 64.5 * b)
    s.P = lambda u, v, z=0.0: _P(u * b, v, z * b)
    # bakım iskelesi (alt kenarda ızgara + korkuluk)
    s.yuz([(0.0, 0.6, 31), (4.0, 0.6, 31), (4.0, 0.95, 31), (0.0, 0.95, 31)], (110, 116, 130, 200), (80, 84, 96, 200), "x")
    for i in range(21):
        s.cizgi((i * 0.2, 0.6, 31), (i * 0.2, 0.95, 31), (60, 64, 76, 255), 0.3)
    s.cizgi((0.0, 0.95, 31), (4.0, 0.95, 31), (60, 64, 76, 255), 0.6)
    s.cizgi((0.0, 0.95, 35.5), (4.0, 0.95, 35.5), (150, 156, 170, 255), 0.5)
    for i in range(9):
        s.cizgi((i * 0.5, 0.95, 31), (i * 0.5, 0.95, 35.5), (120, 126, 140, 255), 0.4)
    # üst spot lambalar + ışık konileri
    isik = Image.new("RGBA", (s.w, s.h), (0, 0, 0, 0))
    idr = ImageDraw.Draw(isik)
    for u in (0.7, 2.0, 3.3):
        s.cizgi((u, 0.6, 66), (u, 0.95, 68), (50, 54, 66, 255), 0.6)
        x, y = s.P(u, 0.97, 68.5)
        s.d.ellipse([x - 2.2 * s.K, y - 1.4 * s.K, x + 2.2 * s.K, y + 1.4 * s.K], fill=(40, 44, 54, 255))
        s.d.ellipse([x - 1.4 * s.K, y - 0.2 * s.K, x + 1.4 * s.K, y + 1.0 * s.K], fill=(255, 246, 210, 255))
        idr.polygon([s.P(u - 0.15, 0.95, 68), s.P(u + 0.15, 0.95, 68), s.P(u + 0.55, 0.61, 38), s.P(u - 0.55, 0.61, 38)],
                    fill=(255, 240, 200, 34))
    s.im.alpha_composite(isik.filter(ImageFilter.GaussianBlur(1.5 * s.K)))
    s.P = _P
    return s.bitir()
