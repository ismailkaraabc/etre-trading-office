"""24 Eki ofis görseli v4 — gerçekçi sabit sanat (izo.py). Kullanıcı: ağaçlar hareketsiz/işlevsiz -> fotogerçekçi olabilir;
görünen tasarımda 10 detay. Hepsi üretim anında: panelde çalışma maliyeti yok."""
from pathlib import Path

p = Path("etre2/gorsel/izo.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
D = []

# ---- içe aktarımlar
D.append(('''from PIL import Image, ImageChops, ImageDraw, ImageOps
''', '''import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from . import doku
'''))

# ---- 1+6: gerçekçi ağaç ve çalı
D.append(('''def agac_dis(tur=0) -> S:
    """Bahçe ağacı: 0 yuvarlak yapraklı · 1 çam · 2 sonbahar."""''', '''_DOGAL = [0]                           # dış doğa sprite sayacı (çeşitlilik tohumu; dis_ciz başında sıfırlanır)


def _dogal_s(im: Image.Image, ax: int, ay: int, R: float) -> S:
    """doku.* çıktısını S'ye sar: gövde dibi = P(0.5, 0.5). Kontursuz (gerçekçi), yumuşak yer gölgesi dis_ciz'de."""
    s = S(im.width, im.height, ax, ay - 8)
    s.im = im
    s._dogal = True
    s._golge = R
    return s


def agac_dis(tur=0) -> S:
    """24 Eki v4: gerçekçi ağaç (doku.agac — ışıklı hacim, yaprak kümeleri, yırtık siluet). 0 geniş yapraklı (her 4.
    huş) · 1 çam · 2 sonbahar akçaağaç. Eski piksel ağaç: _agac_piksel."""
    _DOGAL[0] += 1
    n = _DOGAL[0]
    t = 3 if (tur == 0 and n % 4 == 0) else tur
    im, ax, ay, R = doku.agac(t, 7919 * n + 13 * tur, boy=0.92 + (n * 37 % 22) / 100)
    return _dogal_s(im, ax, ay, R)


def _agac_piksel(tur=0) -> S:
    """Bahçe ağacı (v3 piksel): 0 yuvarlak yapraklı · 1 çam · 2 sonbahar."""'''))
D.append(('''def cali(renk=None) -> S:
    s = nesne_tuvali(1, 1, 18)''', '''def cali(renk=None) -> S:
    """24 Eki v4: hacimli gerçekçi çalı (koyu yeşil renk -> budanmış çit tonu)."""
    _DOGAL[0] += 1
    im, ax, ay, R = doku.cali_resmi(104729 * _DOGAL[0], 1 if renk == hx("2E7D4F") else 0)
    s_ = _dogal_s(im, ax, ay, R * 0.75)
    return s_


def _cali_piksel(renk=None) -> S:
    s = nesne_tuvali(1, 1, 18)'''))

# ---- 7: araba cilası (cam gökyüzü yansıması, gövde ışık geçişi, gövde tonunda kontur)
D.append(('''def araba(govde=None, lambo=False, ters=False) -> S:''', '''def _parlat(im: Image.Image, renk, ust, alt, yansima=False) -> Image.Image:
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


def _araba_ham(govde=None, lambo=False, ters=False) -> S:'''))

# ---- 2/3/4/5/10: dış dokular, gölgeler, atmosfer
D.append(('''def dis_ciz() -> Image.Image:''', '''def _dis_doku(im: Image.Image):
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
    f = 0.84 + 0.24 * n1 + 0.11 * n2 + 0.035 * ince
    kuru = (np.clip(0.42 - n1, 0, 1) ** 1.4 * 0.75)[..., None]
    yeni = rgb * f[..., None] * (1 - kuru) + np.array([170, 164, 98], np.float32) * f[..., None] * kuru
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
    f = (0.93 + 0.12 * jit) * np.where(derz, 0.86, 1.0) * (1 + 0.025 * ince)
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
    pus = (0.17 * (1 - t) ** 1.7)[..., None]
    a[..., :3] = a[..., :3] * (1 - pus) + np.array([198, 212, 224], np.float32) * pus
    X = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    Y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    vin = (np.clip(X * X + Y * Y - 0.45, 0, None) * 0.13)[..., None]
    a[..., :3] *= (1 - vin)
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"))


def dis_ciz() -> Image.Image:'''))
D.append(('''    import random as _r
    im = Image.new("RGBA", (GEN + 2 * DX, YUK + 2 * DY), hx("79A35A"))''', '''    import random as _r
    _DOGAL[0] = 0
    im = Image.new("RGBA", (GEN + 2 * DX, YUK + 2 * DY), hx("79A35A"))'''))
D.append(('''    # ---- nesneler: (u, v, sprite, aynalı)
    yer = []''', '''    _dis_doku(im)
    # ---- nesneler: (u, v, sprite, aynalı)
    yer = []'''))
D.append(('''    yer.sort(key=lambda x: x[0] + x[1])
    for u, v, sp, ayna in yer:
        x, y = Pd(u, v)
        g = kontur(sp.im)
        ox = sp.ox''', '''    yer.sort(key=lambda x: x[0] + x[1])
    # yumuşak yer gölgeleri (sol-üst ışık -> sağ-aşağı) + binanın dış cephe dibi temas gölgesi
    golge = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for u, v, sp, ayna in yer:
        R = getattr(sp, "_golge", 0)
        if R:
            x, y = Pd(u + 0.5, v + 0.5)
            doku.yumusak_golge(golge, x, y, R, R * 0.42, alfa=66)
    gd_ = ImageDraw.Draw(golge)
    gd_.polygon([Pd(W, -1.2), Pd(W + 1.5, -0.6), Pd(W + 1.5, H + 1.0), Pd(W, H)], fill=(14, 22, 18, 72))
    gd_.polygon([Pd(0, H), Pd(W, H), Pd(W + 0.5, H + 0.8), Pd(0.5, H + 0.8)], fill=(14, 22, 18, 56))
    im.alpha_composite(doku.bulanik(golge, 2.6))
    for u, v, sp, ayna in yer:
        x, y = Pd(u, v)
        g = sp.im if getattr(sp, "_dogal", False) else kontur(sp.im, getattr(sp, "_kontur", None))
        ox = sp.ox'''))
D.append(('''        im.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
    return im
''', '''        im.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
    _atmosfer(im)
    return im
'''))
# atlas arabaları da gövde tonunda kontur
D.append(('''            s = araba(hx(c), ters=ters)
            s.im = kontur(s.im)''', '''            s = araba(hx(c), ters=ters)
            s.im = kontur(s.im, s._kontur)'''))
D.append(('''        s = araba(hx("F6C21A"), lambo=True, ters=ters)
        s.im = kontur(s.im)''', '''        s = araba(hx("F6C21A"), lambo=True, ters=ters)
        s.im = kontur(s.im, s._kontur)'''))

# ---- 8: iç zemin malzemeleri  ·  9: pencere ışık havuzu + duvar sıvası/cam geçişi  ·  3: yumuşak iç gölge + duvar dibi
D.append(('''def zemin_ciz(p: dict, vakit: str) -> Image.Image:''', '''SUS_Y = [(1.4, 2.4, "resim"), (5.2, 6.0, "altin"), (12.6, 13.8, "pano"), (20.6, 21.4, "saat"), (29.0, 29.8, "poster"),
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
    u, v = doku.iso_uv(w, h, OX, OY)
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
    damar = doku.gurultu(w, h, 1.2, 33)
    f = np.where(m_("parke", "parke_koyu"), (0.86 + 0.24 * ton) * np.where(uc, 0.8, 1.0) * (0.95 + 0.1 * damar), f)
    f = np.where(m_("mavi_hali", "mor_hali", "halifleks"), 0.93 + 0.1 * doku.gurultu(w, h, 2.5, 35) + 0.04 * ince, f)
    kton = doku.hash2(iu, iv, 6)
    dm = np.abs(doku.fbm(w, h, 40, 37, 4) - 0.5) < 0.022
    f = np.where(m_("tas", "lav_buyuk", "lav"), (0.95 + 0.08 * kton) * np.where(dm, 0.9, 1.0) * (1 + 0.012 * ince), f)
    f = np.where(m_("beyaz", "nane", "lila", "gri", "turkuaz", "koridor"), (0.97 + 0.05 * kton) * (1 + 0.015 * ince), f)
    a[..., :3] = np.clip(a[..., :3] * f[..., None], 0, 255)
    im.paste(Image.fromarray(a.astype(np.uint8), "RGBA"))


def _duvar_doku(im: Image.Image, camlar: list):
    """Duvar sıvası (ince gürültü + altta koyulaşan ışık) ve pencere camı (yukarı doğru aydınlanan gökyüzü)."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32) + 0.5, np.arange(h, dtype=np.float32) + 0.5)
    z_y = OY + (X - OX) / 16 * 8 - Y                         # gy=0 duvarı (u = (X−OX)/16)
    z_x = OY - (X - OX) / 16 * 8 - Y                         # gx=0 duvarı (v = −(X−OX)/16)
    sv = doku.gurultu(w, h, 2.2, 41)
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


def zemin_ciz(p: dict, vakit: str) -> Image.Image:'''))
D.append(('''    # halılar (zemin süsü)
    for u0, v0, u1, v1, c in''', '''    _zemin_doku(im, tur)
    # pencerelerden içeri düşen ışık (gündüz sıcak beyaz, akşam turuncu ve uzun; gece yok)
    if vakit != "gece":
        isik = Image.new("RGBA", im.size, (0, 0, 0, 0))
        idr = ImageDraw.Draw(isik)
        renk = (255, 244, 212, 44) if vakit == "gun" else (255, 168, 104, 50)
        uz = 2.0 if vakit == "gun" else 3.2
        for u in _pencere_yerleri():
            idr.polygon([_Pz(u + .2, .15), _Pz(u + 1.7, .15), _Pz(u + 1.7 + uz * .55, uz), _Pz(u + .2 + uz * .55, uz)], fill=renk)
        for v0 in PENCERE_X:
            idr.polygon([_Pz(.15, v0 + .2), _Pz(.15, v0 + 1.8), _Pz(uz, v0 + 1.8 + uz * .55), _Pz(uz, v0 + .2 + uz * .55)], fill=renk)
        im.alpha_composite(isik.filter(ImageFilter.GaussianBlur(2.2)))
    # halılar (zemin süsü)
    for u0, v0, u1, v1, c in'''))
D.append(('''        gd.polygon([_Pz(*n) for n in [(u0 + .15, v0 + .2), (u1 + .12, v0 + .2), (u1 + .12, v1 + .14), (u0 + .15, v1 + .14)]],
                   fill=K["golge"])
    im.alpha_composite(gk)''', '''        gd.polygon([_Pz(*n) for n in [(u0 + .15, v0 + .2), (u1 + .12, v0 + .2), (u1 + .12, v1 + .14), (u0 + .15, v1 + .14)]],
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
    im.alpha_composite(gk.filter(ImageFilter.GaussianBlur(1.5)))'''))
D.append(('''    sus_y = [(1.4, 2.4, "resim"), (5.2, 6.0, "altin"), (12.6, 13.8, "pano"), (20.6, 21.4, "saat"), (29.0, 29.8, "poster"),
             (34.0, 34.8, "saat"), (39.4, 40.4, "haber")]
    dolu = [(a - 0.3, b + 0.3) for a, b, _ in sus_y]
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        if y0 != 0:
            continue
        u = x0 + 0.6
        while u + 1.9 <= x1 + 0.8:
            if not any(a < u + 1.9 and u < b for a, b in dolu):
                pencere_y(u, u + 1.9)
                u += 2.9
            else:
                u += 0.5
    for v0 in (0.6, 5.6, 13.0, 16.6, 20.2, 27.6, 31.0):          # gx=0 duvarı (kitaplıkların arkası boş)
        pencere_x(v0, v0 + 2.0)''', '''    sus_y = SUS_Y
    for u in _pencere_yerleri():
        pencere_y(u, u + 1.9)
    for v0 in PENCERE_X:
        pencere_x(v0, v0 + 2.0)'''))
D.append(('''    saat(*_Pz(0, 4.3, 38))
    saat(*_Pz(0, 26.2, 38))
    return im
    return im''', '''    saat(*_Pz(0, 4.3, 38))
    saat(*_Pz(0, 26.2, 38))
    _duvar_doku(im, cam[:2])
    return im'''))

for eski, yeni in D:
    assert s.count(eski) == 1, ("eşleşmedi", eski[:80])
    s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam", len(D))
