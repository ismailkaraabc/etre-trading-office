"""Gerçekçi doku ve ışık yardımcıları (24 Eki, ofis görseli v4) — izo.py üretim anında bir kez çağırır; panelde maliyet sıfır.

Işık yönü sahnenin geri kalanıyla aynı: SOL-ÜSTTEN (kutuların sol yüzü açık, sağ yüzü koyu) -> gölgeler ekranda sağ-aşağı düşer.
- gurultu / fbm: değer gürültüsü (küçük rastgele ızgara + bikübik büyütme), izometrik zemin için dikeyde 2:1 basık.
- iso_uv: piksel -> ızgara (u, v) dönüşümü; malzeme dokuları karo/tahta/taş kimliğini buradan alır.
- agac / cali_resmi: yükseklik haritasından normal + Lambert ışık, yaprak kümesi gürültüsü, düzensiz siluet (konturlu
  piksel ağaç yerine hacimli, gerçekçi taç). Türler: 0 geniş yapraklı · 1 çam · 2 sonbahar akçaağaç · 3 huş.
- yumusak_golge: bulanık, yönlü yer gölgesi.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ISIK = np.array([-0.55, -0.62, 0.56], dtype=np.float32)
ISIK /= np.linalg.norm(ISIK)


# ======================================================================= gürültü
def gurultu(w: int, h: int, olcek: float, tohum: int) -> np.ndarray:
    rng = np.random.default_rng(tohum)
    gw, gh = max(2, int(w / olcek) + 3), max(2, int(h / olcek) + 3)
    g = (rng.random((gh, gw)) * 255).astype(np.uint8)
    im = Image.fromarray(g, "L").resize((max(1, int(gw * olcek)), max(1, int(gh * olcek))), Image.BICUBIC)
    a = np.asarray(im, dtype=np.float32)[:h, :w] / 255.0
    if a.shape != (h, w):                                    # küçük ölçekte yuvarlama payı
        a = np.pad(a, ((0, h - a.shape[0]), (0, w - a.shape[1])), mode="edge")
    return a


def fbm(w: int, h: int, olcek: float, tohum: int, oktav: int = 4, iso: bool = False) -> np.ndarray:
    """Çok oktavlı gürültü [0,1]. iso: zemin düzlemi için dikeyde 2:1 basık (uzaktaki çim lekeleri yatay yayvan)."""
    hh = h * 2 if iso else h
    top = np.zeros((hh, w), dtype=np.float32)
    gen, s = 1.0, 0.0
    for i in range(oktav):
        top += gurultu(w, hh, max(1.0, olcek / (2 ** i)), tohum + i * 101) * gen
        s += gen
        gen *= 0.5
    top /= s
    if iso:
        top = np.asarray(Image.fromarray((top * 255).astype(np.uint8), "L").resize((w, h), Image.BILINEAR),
                         dtype=np.float32) / 255.0
    lo, hi = np.percentile(top, 1), np.percentile(top, 99)
    return np.clip((top - lo) / max(1e-6, hi - lo), 0, 1)


def iso_uv(w: int, h: int, ox: float, oy: float, z: float = 0.0):
    """Her piksel için ızgara koordinatı (u, v): X = ox + (u−v)·16, Y = oy + (u+v)·8 − z."""
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32) + 0.5, np.arange(h, dtype=np.float32) + 0.5)
    a = (X - ox) / 16.0
    b = (Y + z - oy) / 8.0
    return (a + b) / 2.0, (b - a) / 2.0


def hash2(a: np.ndarray, b: np.ndarray, tohum: int = 0) -> np.ndarray:
    """Tamsayı ızgara hücresine sabit rastgele [0,1)."""
    a = a.astype(np.int64)
    b = b.astype(np.int64)
    x = (a * 73856093) ^ (b * 19349663) ^ (tohum * 83492791)
    x = (x ^ (x >> 13)) * 1274126177
    return ((x ^ (x >> 16)) & 0xFFFF).astype(np.float32) / 65536.0


def renk_rampa(t: np.ndarray, duraklar: list[tuple[float, tuple]]) -> np.ndarray:
    """t -> RGB (duraklar: [(t, (r,g,b)), ...] artan)."""
    t = np.clip(t, duraklar[0][0], duraklar[-1][0])
    out = np.zeros(t.shape + (3,), dtype=np.float32)
    for (t0, c0), (t1, c1) in zip(duraklar, duraklar[1:]):
        m = (t >= t0) & (t <= t1)
        f = ((t - t0) / max(1e-6, t1 - t0))[m][:, None]
        out[m] = np.array(c0, np.float32) * (1 - f) + np.array(c1, np.float32) * f
    return out


# ======================================================================= ağaçlar
RAMPA = {
    0: [(0.0, (22, 44, 26)), (0.35, (44, 88, 42)), (0.7, (86, 138, 58)), (1.0, (150, 186, 86)), (1.2, (196, 214, 132))],
    1: [(0.0, (14, 36, 30)), (0.35, (28, 70, 52)), (0.7, (52, 106, 70)), (1.0, (96, 146, 96)), (1.2, (150, 186, 140))],
    2: [(0.0, (66, 22, 14)), (0.35, (150, 52, 24)), (0.7, (214, 110, 38)), (1.0, (242, 172, 64)), (1.2, (252, 214, 120))],
    3: [(0.0, (38, 60, 28)), (0.35, (78, 112, 44)), (0.7, (128, 162, 66)), (1.0, (182, 202, 98)), (1.2, (222, 230, 150))],
}


def _gove(px: np.ndarray, al: np.ndarray, x0: int, x1: int, y0: int, y1: int, tur: int, rng):
    """Silindirik gövde: sol açık, sağ koyu; kabuk gürültüsü; huşta beyaz + kara benekler."""
    w = x1 - x0 + 1
    for x in range(x0, x1 + 1):
        f = (x - x0) / max(1, w - 1)
        isik = 1.05 - 0.55 * f
        for y in range(y0, y1 + 1):
            if tur == 3:
                c = np.array((226, 222, 210)) * isik
                if rng.random() < 0.18:
                    c = np.array((40, 36, 34))
            else:
                c = np.array((112, 78, 52)) * isik * (0.85 + 0.3 * rng.random())
            px[y, x] = np.clip(c, 0, 255)
            al[y, x] = 255


def _temizle(m: np.ndarray, en_az: int = 2) -> np.ndarray:
    """Kopuk tek pikselleri at (4 komşudan en az 'en_az' dolu olmalı) — havada uçuşan yaprak kırıntısı olmasın."""
    k = np.zeros(m.shape, np.int8)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        k += np.roll(np.roll(m, dy, 0), dx, 1)
    return m & (k >= en_az)


def agac(tur: int, tohum: int, boy: float = 1.0):
    """Gerçekçi ağaç sprite'ı -> (RGBA resim, gövde dibi x, gövde dibi y, taç yarıçapı)."""
    rng = np.random.default_rng(tohum)
    if tur == 1:
        return _cam(tohum, boy)
    R = (14 if tur != 3 else 11) * boy * rng.uniform(0.88, 1.12)
    gov_h = (12 if tur != 3 else 19) * boy * rng.uniform(0.9, 1.1)
    Wd, Hd = int(R * 2 + 10), int(gov_h + R * 2.4 + 8)
    ax, ay = Wd // 2, Hd - 3
    px = np.zeros((Hd, Wd, 3), np.float32)
    al = np.zeros((Hd, Wd), np.float32)
    # gövde + kökler
    gw = 2 if tur == 3 else 3
    _gove(px, al, ax - gw // 2 - 1, ax + gw // 2, int(ay - gov_h - R * 0.4), ay, tur, rng)
    # taç: küre kümelerinden yükseklik haritası
    cx, cy = ax + rng.uniform(-1.5, 1.5), ay - gov_h - R * 0.95
    Y, X = np.mgrid[0:Hd, 0:Wd].astype(np.float32)
    yuk = np.full((Hd, Wd), -1e9, np.float32)
    n = int(rng.integers(26, 38))
    for i in range(n):                                       # çok sayıda küçük küme: dış kabukta yoğun (yapraklı siluet)
        a = rng.uniform(0, 2 * math.pi)
        d = R * (rng.uniform(0.55, 0.95) if i % 3 else rng.uniform(0.0, 0.5))
        bx, by = cx + math.cos(a) * d * 1.0, cy + math.sin(a) * d * 1.02
        r = R * rng.uniform(0.24, 0.4) * (1.0 if tur != 3 else 0.8)
        z0 = (by - cy) * 0.35 + rng.uniform(-1, 1)          # aşağıdaki kümeler izleyiciye daha yakın
        k = r * r - (X - bx) ** 2 - ((Y - by) * 1.08) ** 2
        h = np.where(k > 0, np.sqrt(np.maximum(k, 0)) + z0, -1e9)
        yuk = np.maximum(yuk, h)
    tac = yuk > -1e8
    # yaprak tümsekleri: yükseklik haritasına iki ölçekli gürültü -> normaller tek tek yaprak kümelerini yakalar
    tumsek = gurultu(Wd, Hd, 1.7, tohum + 21) * 2.2 + gurultu(Wd, Hd, 3.2, tohum + 22) * 1.6
    hh = np.where(tac, yuk + tumsek, 0)
    gy, gx = np.gradient(hh)
    nx, ny, nz = -gx, -gy, np.ones_like(hh)
    nn = np.sqrt(nx * nx + ny * ny + nz * nz)
    dif = np.clip((nx * ISIK[0] + ny * ISIK[1] + nz * ISIK[2]) / nn, 0, 1)
    # yaprak kümeleri: ince + orta gürültü; iç boşluklar koyu (derinlik)
    f1 = gurultu(Wd, Hd, 1.6, tohum + 7)
    f2 = gurultu(Wd, Hd, 3.4, tohum + 13)
    dikey = np.clip((Y - (cy - R)) / (2.2 * R), 0, 1)       # tacın altı kendi gölgesinde
    t = (0.18 + 0.82 * dif) * (0.78 + 0.42 * f2) * (1.0 - 0.32 * dikey)
    t += np.where(f1 > 0.82, 0.16, 0) * dif                  # tek tek parlayan yapraklar
    bosluk = (f2 < 0.2) & (hh < R * 0.55)
    t = np.where(bosluk, t * 0.45, t)
    renk = renk_rampa(t, RAMPA[tur])
    # siluet: kenarda (alçak yükseklik) gürültüyle yırtık yaprak sınırı; huşta daha seyrek
    esik = 2.2 if tur != 3 else 3.0
    kenar_sil = tac & (hh < esik) & (f1 < (0.55 if tur != 3 else 0.68))
    tac = _temizle(tac & ~kenar_sil)
    kenar_yumusak = tac & (hh - tumsek < 1.2)
    # taç altındaki gövde kendi gölgesinde (üst 6 px koyulaşır)
    alt_tac = int(cy + R * 0.75)
    for y in range(alt_tac, min(Hd, alt_tac + 6)):
        px[y] *= 0.55 + 0.075 * (y - alt_tac)
    px[tac] = renk[tac]
    al[tac] = np.where(kenar_yumusak[tac], 200, 255)
    rgba = np.dstack([np.clip(px, 0, 255), al]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA"), ax, ay, R


def _cam(tohum: int, boy: float):
    """Çam/göknar: üst üste katlı koniler; her katın altı koyu, sol yüzü aydınlık; iğne dokusu yatay."""
    rng = np.random.default_rng(tohum)
    R = 12.5 * boy * rng.uniform(0.9, 1.1)
    Ht = 52 * boy * rng.uniform(0.9, 1.12)
    Wd, Hd = int(R * 2 + 8), int(Ht + 14)
    ax, ay = Wd // 2, Hd - 3
    px = np.zeros((Hd, Wd, 3), np.float32)
    al = np.zeros((Hd, Wd), np.float32)
    _gove(px, al, ax - 1, ax + 1, ay - 10, ay, 0, rng)
    Y, X = np.mgrid[0:Hd, 0:Wd].astype(np.float32)
    f1 = gurultu(Wd, Hd, 1.4, tohum + 5)
    yatay = np.asarray(Image.fromarray((rng.random((Hd, max(2, Wd // 4))) * 255).astype(np.uint8), "L")
                       .resize((Wd, Hd), Image.BICUBIC), np.float32) / 255
    tepe = ay - 7 - Ht
    katlar = int(rng.integers(5, 7))
    t_al = np.zeros((Hd, Wd), bool)
    t_t = np.zeros((Hd, Wd), np.float32)
    for k in range(katlar):                                   # alttan üste: üst katlar alttakileri örter
        f0 = k / katlar
        alt = ay - 7 - Ht * f0 * 0.92
        ust = tepe + (Ht * 0.08 if k < katlar - 1 else 0) + (katlar - 1 - k) * 0
        ust = alt - Ht * (0.42 if k < katlar - 1 else 0.36) * (1.0 - 0.25 * f0)
        gen = R * (1.0 - 0.78 * f0) * rng.uniform(0.92, 1.08)
        oran = np.clip((Y - ust) / max(1.0, alt - ust), 0, 1)
        yari = gen * oran + rng.normal(0, 0.6, size=(Hd, 1)).astype(np.float32) * oran
        dx = X - ax
        m = (Y >= ust) & (Y <= alt) & (np.abs(dx) <= yari) & (np.abs(dx) <= yari - (f1 < 0.35) * 1.2 * (oran > 0.7))
        yan = np.clip(0.62 - 0.55 * dx / np.maximum(yari, 1), 0, 1.2)   # sol yüz açık
        t = (0.22 + 0.75 * yan) * (0.55 + 0.55 * (1 - oran) ** 0.6 + 0.0) * (0.8 + 0.35 * yatay)
        t += np.where(f1 > 0.85, 0.12, 0)
        t_t = np.where(m, t, t_t)
        t_al |= m
    renk = renk_rampa(t_t, RAMPA[1])
    t_al = _temizle(t_al)
    px[t_al] = renk[t_al]
    al[t_al] = 255
    rgba = np.dstack([np.clip(px, 0, 255), al]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA"), ax, ay, R


def cali_resmi(tohum: int, renk_tur: int = 0, boy: float = 1.0):
    """Hacimli çalı: alçak küre kümesi, aynı ışık. -> (RGBA, dip x, dip y, yarıçap)."""
    rng = np.random.default_rng(tohum)
    R = 8.5 * boy * rng.uniform(0.9, 1.1)
    Wd, Hd = int(R * 2 + 6), int(R * 1.5 + 6)
    ax, ay = Wd // 2, Hd - 3
    Y, X = np.mgrid[0:Hd, 0:Wd].astype(np.float32)
    yuk = np.full((Hd, Wd), -1e9, np.float32)
    for _ in range(int(rng.integers(5, 8))):
        bx, by = ax + rng.uniform(-R * 0.55, R * 0.55), ay - R * 0.55 + rng.uniform(-R * 0.25, R * 0.15)
        r = R * rng.uniform(0.42, 0.6)
        k = r * r - (X - bx) ** 2 - ((Y - by) * 1.15) ** 2
        yuk = np.maximum(yuk, np.where(k > 0, np.sqrt(np.maximum(k, 0)) + (by - ay) * 0.3, -1e9))
    m = yuk > -1e8
    hh = np.where(m, yuk, 0)
    gy, gx = np.gradient(hh)
    nn = np.sqrt(gx * gx + gy * gy + 1)
    dif = np.clip((-gx * ISIK[0] - gy * ISIK[1] + ISIK[2]) / nn, 0, 1)
    f1 = gurultu(Wd, Hd, 1.5, tohum + 3)
    t = (0.2 + 0.8 * dif) * (0.8 + 0.35 * f1)
    m = _temizle(m & ~((hh < 1.0) & (f1 < 0.4)))
    rampa = RAMPA[0] if renk_tur == 0 else [(0.0, (16, 48, 30)), (0.4, (34, 92, 52)), (0.75, (64, 132, 70)),
                                            (1.0, (118, 172, 96)), (1.2, (170, 206, 140))]
    renk = renk_rampa(t, rampa)
    rgba = np.zeros((Hd, Wd, 4), np.uint8)
    rgba[..., :3][m] = np.clip(renk[m], 0, 255).astype(np.uint8)
    rgba[..., 3][m] = 255
    return Image.fromarray(rgba, "RGBA"), ax, ay, R


# ======================================================================= gölge
def yumusak_golge(katman: Image.Image, x: float, y: float, rx: float, ry: float, kayma: float = 0.6, alfa: int = 80):
    """Sol-üst ışıkla sağ-aşağı uzanan yer gölgesi (katmana çizer; bulanıklaştırma çağıranda, toplu)."""
    d = ImageDraw.Draw(katman)
    ox = rx * kayma
    d.ellipse([x - rx * 0.55 + ox * 0.4, y - ry, x + rx + ox, y + ry * 0.9], fill=(18, 26, 22, alfa))
    d.ellipse([x - rx * 0.4, y - ry * 0.6, x + rx * 0.5, y + ry * 0.55], fill=(10, 16, 12, min(255, alfa + 30)))


def bulanik(katman: Image.Image, r: float) -> Image.Image:
    return katman.filter(ImageFilter.GaussianBlur(r))


# ======================================================================= yüksek çözünürlüklü 3B görünümlü ağaç (v4b)
# Kullanıcı referansı: gerçekçi 3B render izometrik ağaç (dallanan gövde, tek tek yaprak, kümeler arası derinlik, uzun yumuşak
# gölge). Sahne ölçeğinin HD katı çözünürlükte üretilir; panel yumuşatarak küçültür (yakınlaşınca detay görünür).
HD = 3
YAPRAK_RENK = {
    0: [(0.0, (18, 38, 16)), (0.3, (38, 74, 28)), (0.6, (74, 118, 42)), (0.85, (120, 160, 62)), (1.0, (172, 196, 98))],
    2: [(0.0, (60, 18, 10)), (0.3, (142, 46, 20)), (0.6, (206, 98, 30)), (0.85, (238, 156, 52)), (1.0, (252, 206, 104))],
    3: [(0.0, (34, 52, 18)), (0.3, (70, 102, 36)), (0.6, (118, 152, 58)), (0.85, (170, 194, 88)), (1.0, (214, 226, 140))],
    1: [(0.0, (10, 30, 24)), (0.3, (22, 58, 42)), (0.6, (40, 92, 62)), (0.85, (74, 126, 86)), (1.0, (120, 162, 120))],
}


def _rampa1(t: float, d) -> tuple:
    t = min(max(t, d[0][0]), d[-1][0])
    for (t0, c0), (t1, c1) in zip(d, d[1:]):
        if t <= t1:
            f = (t - t0) / max(1e-6, t1 - t0)
            return tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
    return d[-1][1]


def _dal(dr, x0, y0, x1, y1, w0, w1, kabuk, beyaz=False, rng=None):
    """Konik dal: kalınlık w0 -> w1, sol kenar ışıklı, sağ kenar gölgeli; huşta kara kabuk izleri."""
    n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 2))
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        xa, ya = x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0
        xb, yb = x0 + (x1 - x0) * f1, y0 + (y1 - y0) * f1
        w = w0 + (w1 - w0) * f0
        dr.line([xa, ya, xb, yb], fill=tuple(int(c * 0.62) for c in kabuk), width=max(1, round(w)))
        if w >= 2.5:
            dr.line([xa - w * 0.22, ya, xb - w * 0.22, yb], fill=kabuk, width=max(1, round(w * 0.5)))
            dr.line([xa - w * 0.3, ya, xb - w * 0.3, yb], fill=tuple(min(255, int(c * 1.25)) for c in kabuk), width=1)
        if beyaz and rng is not None and w >= 3 and rng.random() < 0.35:
            dr.line([xa - w * 0.3, ya, xa + w * 0.2, ya], fill=(36, 32, 30), width=1)


def agac_hd(tur: int, tohum: int, boy: float = 1.0):
    """3B görünümlü ağaç, HD x çözünürlük -> (RGBA, gövde dibi x, y [HD px], taç yarıçapı [sahne px])."""
    if tur == 1:
        return _cam_hd(tohum, boy)
    rng = np.random.default_rng(tohum)
    S_ = HD
    R = (15.5 if tur != 3 else 12.5) * boy * rng.uniform(0.9, 1.1)
    gov = (13 if tur != 3 else 19) * boy * rng.uniform(0.9, 1.1)
    Wd, Hd = int((R * 2.5 + 8) * S_), int((gov + R * 2.3 + 8) * S_)
    ax, ay = Wd // 2, Hd - 3 * S_
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    kabuk = (226, 220, 206) if tur == 3 else (104, 76, 54)
    cx, cy = ax + rng.uniform(-1, 1) * S_, ay - (gov + R) * S_
    kumeler = []
    for i in range(int(rng.integers(15, 22))):
        a = rng.uniform(0, 2 * math.pi)
        d = R * S_ * math.sqrt(rng.uniform(0.1, 0.92))
        kx, ky = cx + math.cos(a) * d, cy + math.sin(a) * d * 0.9 - R * S_ * 0.05
        kz = rng.uniform(-0.5, 0.6) * R * S_ + (ky - cy) * 0.4
        rc = R * S_ * rng.uniform(0.28, 0.42) * (0.85 if tur == 3 else 1.0)
        kumeler.append((kx, ky, kz, rc))
    kumeler.append((cx, cy - R * S_ * 0.35, R * S_ * 0.2, R * S_ * 0.5))
    gw = (2.3 if tur == 3 else 3.6) * S_ * boy
    catal = (ax + rng.uniform(-2, 2) * S_, ay - gov * S_ * 0.95)
    _dal(dr, ax, ay, *catal, gw, gw * 0.8, kabuk, tur == 3, rng)
    for kx, ky, kz, rc in kumeler:
        ox, oy = catal
        mx, my = (ox + kx) / 2 + rng.uniform(-3, 3) * S_, (oy + ky) / 2 + rng.uniform(-2, 1) * S_
        _dal(dr, ox, oy, mx, my, gw * 0.7, gw * 0.42, kabuk, tur == 3, rng)
        _dal(dr, mx, my, kx, ky, gw * 0.42, 1.2, kabuk, tur == 3, rng)
        for _ in range(3):
            tx, ty = kx + rng.uniform(-rc, rc) * 0.8, ky + rng.uniform(-rc, rc) * 0.7
            _dal(dr, kx, ky, tx, ty, 1.4, 1, kabuk)
    L = ISIK
    # kümelerin koyu çekirdeği (iç gölge): yaprak aralıklarından arka plan değil tacın içi görünsün
    for kx, ky, kz, rc in sorted(kumeler, key=lambda k: k[2]):
        for i, (f, t0) in enumerate(((0.86, 0.10), (0.7, 0.2), (0.5, 0.3))):
            ox, oy = -rc * 0.12 * i, -rc * 0.1 * i
            c = _rampa1(t0, YAPRAK_RENK[tur])
            dr.ellipse([kx + ox - rc * f, ky + oy - rc * f * 0.9, kx + ox + rc * f, ky + oy + rc * f * 0.9], fill=c + (255,))
    rampa = YAPRAK_RENK[tur]
    yap = []
    sik = 1.6 if tur == 3 else 3.2
    for kx, ky, kz, rc in kumeler:
        n = int((rc * rc) / (2.2 * S_ * S_ / 3) * sik)
        for _ in range(n):
            v = rng.normal(size=3)
            v /= np.linalg.norm(v)
            r = rc * (0.8 + 0.32 * rng.random())
            px, py, pz = kx + v[0] * r, ky + v[1] * r * 0.92, kz + v[2] * r
            yap.append((pz, px, py, v, rc, kx, ky))
    yap.sort(key=lambda t: t[0])
    zmin, zmax = yap[0][0], yap[-1][0]
    for pz, px, py, v, rc, kx, ky in yap:
        dif = max(0.0, float(v[0] * L[0] + v[1] * L[1] + v[2] * L[2]))
        derin = (pz - zmin) / max(1e-6, zmax - zmin)
        alt = min(1.0, max(0.0, (py - (cy - R * S_)) / (2 * R * S_)))
        t = (0.12 + 0.62 * dif) * (0.55 + 0.45 * derin) * (1.0 - 0.28 * alt) + rng.normal(0, 0.06)
        if dif > 0.82 and rng.random() < 0.3:
            t += 0.18
        if tur == 2 and rng.random() < 0.15:
            t += rng.uniform(-0.2, 0.2)
        c = _rampa1(t, rampa)
        lw, lh = rng.uniform(1.0, 1.9) * S_ / 3 * 1.6, rng.uniform(0.8, 1.4) * S_ / 3 * 1.6
        ang = rng.uniform(0, math.pi)
        dx, dy = math.cos(ang) * lw, math.sin(ang) * lw * 0.6
        dr.polygon([(px - dx, py - dy), (px - lh * 0.4, py + lh * 0.5), (px + dx, py + dy), (px + lh * 0.4, py - lh * 0.5)],
                   fill=c + (255,))
    return im, ax, ay, R


def _cam_hd(tohum: int, boy: float):
    """Çam (HD): katlı iğne demetleri — gövdeden sarkan fırça darbeleri; sol yüz ışıklı, öne bakan dallar açık."""
    rng = np.random.default_rng(tohum)
    S_ = HD
    R = 13 * boy * rng.uniform(0.9, 1.1)
    Ht = 56 * boy * rng.uniform(0.9, 1.1)
    Wd, Hd = int((R * 2.3 + 8) * S_), int((Ht + 14) * S_)
    ax, ay = Wd // 2, Hd - 3 * S_
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    tepe = ay - (Ht + 6) * S_
    _dal(dr, ax, ay, ax, tepe + 6 * S_, 2.6 * S_, 1, (92, 64, 44))
    rampa = YAPRAK_RENK[1]
    katlar = int(rng.integers(11, 15))
    darbeler = []
    for _ in range(int(2600 * boy)):
        f = rng.uniform(0, 1) ** 1.15                                         # yükseklik (0 dip, 1 tepe)
        kat = (f * katlar) % 1.0                                              # kat içi konum: katın altı geniş
        gen = R * S_ * (1 - f) ** 0.95 * (0.62 + 0.38 * (1 - kat)) * rng.uniform(0.85, 1.12)
        ky = ay - 8 * S_ - (Ht - 4) * S_ * f
        a_ = rng.uniform(0, 2 * math.pi)
        l = gen * math.sqrt(rng.uniform(0.3, 1.0))
        x0, y0 = ax + math.cos(a_) * l * 0.2, ky - 2 * S_
        x1, y1 = ax + math.cos(a_) * l, ky + math.sin(a_) * l * 0.3 + l * 0.28
        z = math.sin(a_)
        yan = -math.cos(a_)
        t = 0.14 + 0.36 * (yan * 0.5 + 0.5) + 0.26 * (z * 0.5 + 0.5) - 0.18 * kat + rng.normal(0, 0.07)
        darbeler.append((z * (1 - f) + f * 0.2, x0, y0, x1, y1, t, f))
    darbeler.sort(key=lambda d: d[0])
    for z, x0, y0, x1, y1, t, f in darbeler:
        c = _rampa1(t + 0.1 * f, rampa)
        dr.line([x0, y0, x1, y1], fill=c + (255,), width=max(1, round(S_ * 0.8)))
        dr.line([x1, y1, x1 + rng.uniform(-1.2, 1.2) * S_, y1 + S_ * 1.6], fill=_rampa1(t - 0.1, rampa) + (255,), width=1)
    return im, ax, ay, R
