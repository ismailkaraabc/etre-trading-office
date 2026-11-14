"""24 Eki ofis görseli v6: tüm bina HD (kullanıcı: Spot Masası örneği onaylandı -> bütün mobilya, zemin/duvar, insanlar).

Yöntem: izo.S çizim tuvaline ölçek (_HDK). Mobilya kodu 1×-piksel koordinatlarıyla yazılı kalır; _Ciz vekili her koordinatı
ölçekler (dikdörtgen/nokta piksel hücresi olarak), kutu/silindir/yaprak HD'de ışık geçişli 3B gölgeleme yapar. HD geçişi
4× çizer, 2×'e LANCZOS (HD_IC). İnsanlar karakter3d HD modunda (S=2). Örnekteki özel çizimler (hd_ic) doğrudan kullanılır.
1× çıktılar (Telegram) değişmez; HD çıktılar: izo_atlas_hd.webp + izo_atlas_hd.json, izo_zemin_{gun,aksam,gece}_hd.webp."""
from pathlib import Path

p = Path("etre2/gorsel/izo.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
D = []

# ---- S + çizim vekili
D.append(('''# ======================================================================= tuval
class S:
    """Sprite: RGBA tuval + çapa (ox, oy). İzometrik noktalar P(u, v, z) çapaya göredir."""

    def __init__(self, w: int, h: int, ox: int, oy: int):
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.ox, self.oy = ox, oy
''', '''# ======================================================================= tuval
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
'''))
D.append(('''    def n(self, x, y, renk):
        if 0 <= x < self.im.width and 0 <= y < self.im.height:
            self.im.putpixel((x, y), renk)''', '''    def n(self, x, y, renk):
        if 0 <= x < self.w1 and 0 <= y < self.h1:
            if self.k == 1:
                self.im.putpixel((x, y), renk)
            else:
                self.d.rectangle([x, y, x, y], fill=renk)'''))

# ---- kutu / silindir / yaprak: HD'de 3B gölgeleme
D.append(('''def kutu(s: S, u0, v0, u1, v1, z0, z1, renk, ust=None, cizgi=True):
    ust = ust or acik(renk, 0.28)
    sol, sag = renk, koyu(renk, 0.8)''', '''def kutu(s: S, u0, v0, u1, v1, z0, z1, renk, ust=None, cizgi=True):
    ust = ust or acik(renk, 0.28)
    sol, sag = renk, koyu(renk, 0.8)
    if s.k > 1:                                       # HD: yüz başına ışık geçişi (üstte açık, altta koyu), kenar parlaması
        a = renk[3] if len(renk) > 3 else 255
        s.gecis([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], saydam(acik(sol, 0.07), a), saydam(koyu(sol, 0.8), a))
        s.gecis([(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], saydam(koyu(sol, 0.82), a), saydam(koyu(sol, 0.62), a))
        s.gecis([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], saydam(acik(ust, 0.1), a), saydam(koyu(ust, 0.96), a), "x")
        if cizgi and z1 - z0 >= 1.5:
            s.d.line([s.P(u0, v1, z1), s.P(u1, v1, z1)], fill=saydam(acik(ust, 0.45), min(a, 200)), width=0.5)
        return'''))
D.append(('''def silindir(s: S, u, v, r, z0, z1, renk, ust=None):
    cx, cy = s.P(u, v, 0)
    ry = max(1, r // 2)''', '''def silindir(s: S, u, v, r, z0, z1, renk, ust=None):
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
        return'''))
D.append(('''def yaprak(s: S, cx, cy, r, renk=None):
    renk = renk or K["yaprak"]''', '''def yaprak(s: S, cx, cy, r, renk=None):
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
        return'''))
# ---- logo panosu: 1× resmi HD'de ölçekli bindir
D.append(('''    s.im.alpha_composite(lg, (int(x), int(y)))
    return s''', '''    s.yapistir(lg, int(x), int(y))
    return s'''))
# ---- insan: HD geçişinde karakter3d HD (S=HD_IC)
D.append(('''    try:
        from .karakter3d import sprite
        im, (ax, ay) = sprite(k, gorus, poz, kare, 1)
        out = S(im.width, im.height, int(round(ax)), int(round(ay)))
        out.im = im
        return out''', '''    try:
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
        return out'''))
# ---- zemin: HD ölçeğinde çizim (vekil), dokular ölçekli
D.append(('''def zemin_ciz(p: dict, vakit: str) -> Image.Image:
    im = Image.new("RGBA", (GEN, YUK), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
''', '''def zemin_ciz(p: dict, vakit: str) -> Image.Image:
    """Zemin + arka duvarlar + pencereler. _HDK > 1 iken o ölçekte (1× koordinatlar vekille ölçeklenir)."""
    kz = _HDK[0]
    im = Image.new("RGBA", (GEN * kz, YUK * kz), (0, 0, 0, 0))
    d = _ciz(im)
'''))
D.append(('''    u, v = doku.iso_uv(w, h, OX, OY)
    iu, iv = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    ic = (iu >= 0) & (iu < W) & (iv >= 0) & (iv < H) & (a[..., 3] > 0)''', '''    kz = _HDK[0]
    u, v = doku.iso_uv(w, h, OX * kz, OY * kz)
    u, v = u / kz, v / kz
    iu, iv = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    ic = (iu >= 0) & (iu < W) & (iv >= 0) & (iv < H) & (a[..., 3] > 0)'''))
D.append(('''    damar = doku.gurultu(w, h, 1.2, 33)''', '''    damar = doku.gurultu(w, h, 1.2 * kz, 33)'''))
D.append(('''    f = np.where(m_("mavi_hali", "mor_hali", "halifleks"), 0.93 + 0.1 * doku.gurultu(w, h, 2.5, 35) + 0.04 * ince, f)''',
          '''    f = np.where(m_("mavi_hali", "mor_hali", "halifleks"), 0.93 + 0.1 * doku.gurultu(w, h, 2.5 * kz, 35) + 0.04 * ince, f)'''))
D.append(('''    dm = np.abs(doku.fbm(w, h, 70, 37, 3) - 0.5) < 0.009''', '''    dm = np.abs(doku.fbm(w, h, 70 * kz, 37, 3) - 0.5) < 0.009'''))
D.append(('''    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32) + 0.5, np.arange(h, dtype=np.float32) + 0.5)
    z_y = OY + (X - OX) / 16 * 8 - Y''', '''    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    kz = _HDK[0]
    X, Y = np.meshgrid((np.arange(w, dtype=np.float32) + 0.5) / kz, (np.arange(h, dtype=np.float32) + 0.5) / kz)
    z_y = OY + (X - OX) / 16 * 8 - Y'''))
D.append(('''    sv = doku.gurultu(w, h, 2.2, 41)''', '''    sv = doku.gurultu(w, h, 2.2 * kz, 41)'''))
D.append(('''        isik = Image.new("RGBA", im.size, (0, 0, 0, 0))
        idr = ImageDraw.Draw(isik)''', '''        isik = Image.new("RGBA", im.size, (0, 0, 0, 0))
        idr = _ciz(isik)'''))
D.append(('''        im.alpha_composite(isik.filter(ImageFilter.GaussianBlur(2.2)))''', '''        im.alpha_composite(isik.filter(ImageFilter.GaussianBlur(2.2 * kz)))'''))
D.append(('''    gk = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(gk)''', '''    gk = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = _ciz(gk)'''))
D.append(('''    im.alpha_composite(gk.filter(ImageFilter.GaussianBlur(1.1)))''', '''    im.alpha_composite(gk.filter(ImageFilter.GaussianBlur(1.1 * kz)))'''))

# ---- HD üretim geçişi + özel HD karşılıklar
D.append(('''def uret(hedef: Path = WEB) -> dict:''', '''def _hd_son(s) -> tuple:
    """HD geçişindeki S -> (HD_IC ölçekli resim, çapa x, çapa y)."""
    if getattr(s, "_son", False):
        return s.im, s.ax, s.ay
    im = s.im.resize((s.w1 * HD_IC, s.h1 * HD_IC), Image.LANCZOS) if s.k != HD_IC else s.im
    return im, s.ox * HD_IC, s.oy * HD_IC


def _hd_ozel(ad: str):
    """Örnekte (Spot Masası) onaylanan özel HD çizimler (hd_ic, 3×) -> HD_IC ölçeğine. Karşılığı yoksa None."""
    from . import hd_ic as HI
    from .doku import HD as _HD3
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


def uret_hd(p: dict, hedef: Path, kaydet, yaz, paralel: bool = False) -> dict:
    """HD geçişi: mobilya + bölme/duvar + insan kareleri (izo_atlas_hd.webp/.json) ve zemin (izo_zemin_*_hd.webp)."""
    kars = {x["kod"]: x["gorunum"] for x in p["personel"]}
    for taraf in ("spot", "kaldirac"):
        for i in range(24):
            kars[f"t{taraf[0]}{i}"] = trader_gorunum(taraf, i)
    if paralel:                                      # insan karelerini çekirdeklere dağıt (disk önbelleğine)
        from .karakter3d import isci_hd
        from concurrent.futures import ProcessPoolExecutor
        isler = [(g, gor, poz, k) for g in kars.values() for gor, poz, k in KARELER]
        with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 4)) as ex:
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


def uret(hedef: Path = WEB, paralel: bool = False) -> dict:'''))
D.append(('''        if ad.endswith(".webp"):                     # 24 Eki v4: dokulu dış resim PNG'de ~10 MB; WebP q90 ~1,5 MB (opak)
            resim.convert("RGB").save(gec, "WEBP", quality=90, method=6)''', '''        if ad.endswith("_hd.webp"):                  # HD atlas/zemin: saydamlıklı WebP (kayıplı q90)
            resim.save(gec, "WEBP", quality=90, method=5)
        elif ad.endswith(".webp"):                   # 24 Eki v4: dokulu dış resim PNG'de ~10 MB; WebP q90 ~1,5 MB (opak)
            resim.convert("RGB").save(gec, "WEBP", quality=90, method=6)'''))
D.append(('''    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI, "hd": doku.HD, "hd_atlas": ag_yer}''', '''    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI, "hd": doku.HD, "hd_atlas": ag_yer}
    sonuc_hd = uret_hd(p, hedef, kaydet, yaz, paralel)
    p["ic_hd"] = HD_IC'''))
for eski, yeni in D:
    assert s.count(eski) == 1, ("eşleşmedi", eski[:90])
    s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam", len(D))
