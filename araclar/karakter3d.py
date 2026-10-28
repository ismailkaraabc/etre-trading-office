"""Karakter 3D motoru (prototip): işaretli uzaklık alanı (SDF) ile modellenmiş gerçek oranlı insan → ofisin izometrik
kamerasıyla ışın yürütme (raymarch) → ton gölgeleme (3–4 ton) + malzeme kenar çizgisi + dış kontur → piksel sanat.

Kamera ofis izdüşümüyle birebir: ekran x = (u − v)·16·S, ekran y = (u + v)·8·S − z·20·S  (u, v metre/karo, z metre;
S = ölçek: 1 ofis, 3 yakın çekim). Işık sol-üst-önden. Model yerel eksenleri: x yan, y ileri (bakış), z yukarı.
Kullanım: python araclar/karakter3d.py  -> önizleme PNG'leri (oturum scratchpad'ine)."""
from __future__ import annotations

import math
import sys

import numpy as np
from PIL import Image, ImageDraw

# ---------------------------------------------------------------- SDF ilkelleri (p: (N,3))


def _len(v):
    return np.sqrt((v * v).sum(-1))


def kure_elips(p, c, r):
    q = (p - c) / r
    k0 = _len(q)
    k1 = _len(q / r)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def kapsul(p, a, b, r0, r1=None):
    r1 = r0 if r1 is None else r1
    pa, ba = p - a, b - a
    h = np.clip((pa * ba).sum(-1) / (ba * ba).sum(), 0, 1)
    return _len(pa - ba * h[:, None]) - (r0 + (r1 - r0) * h)


def koni(p, a, b, ra, rb):
    """Kesik koni (a tabanı ra, b tabanı rb) — etek/elbise."""
    ba = b - a
    L = math.sqrt((ba * ba).sum())
    ax = ba / L
    pa = p - a
    y = (pa * ax).sum(-1)
    x = _len(pa - y[:, None] * ax)
    r = ra + (rb - ra) * np.clip(y / L, 0, 1)
    d_yan = (x - r) * L / math.hypot(L, ra - rb)
    d_kap = np.maximum(-y, y - L)
    return np.maximum(d_yan, d_kap)


def yumusak_bir(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def _hx(s):
    s = s.lstrip("#")
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float)


# ---------------------------------------------------------------- model
def model(k: dict, poz: str = "dur", kare: int = 0):
    """Görünüm k -> parçalar listesi: (ad, sdf_fonksiyonu(p), renk). Ölçüler metre; ayak z=0."""
    kadin = k.get("kadin", False)
    ince = {"ince": 0.9, "genis": 1.15}.get(k.get("beden"), 1.0)
    boy = {"kisa": 0.95, "uzun": 1.05}.get(k.get("boy"), 1.0)
    otur = poz == "otur"
    adim = [1, 0, -1, 0][kare] if poz == "yuru" else 0
    ten, sac = _hx(k["ten"]), _hx(k["sac"])
    ust, alt = _hx(k["ust"]), _hx(k["alt"])
    ust2 = _hx(k.get("ust2") or k["ust"])
    ayk = _hx(k.get("ayakkabi", "2A2420"))
    Z = lambda z: z * boy                                                   # noqa: E731
    P = []
    kalca = np.array([0, -0.02, Z(0.86 if not otur else 0.5)])
    omuz_z = Z(1.40 if not otur else 1.04)
    bas_z = Z(1.63 if not otur else 1.27)
    # bacaklar
    for yan, ilerle in ((-1, adim), (1, -adim)):
        hx_ = 0.085 * yan * ince
        if otur:
            diz = np.array([hx_, 0.40, Z(0.5)])
            ayak = np.array([hx_ * 0.9, 0.46, Z(0.06)])
            renk = ten if kadin and k.get("etek") else alt
            P.append(("bacak", lambda p, a=kalca + [hx_, 0, 0], b=diz: kapsul(p, a, b, 0.075, 0.06), renk))
            P.append(("bacak", lambda p, a=diz, b=ayak: kapsul(p, a, b, 0.055, 0.045), ten if kadin else alt))
            P.append(("ayak", lambda p, c=ayak + [0, 0.06, 0]: kure_elips(p, c, np.array([0.05, 0.11, 0.045])), ayk))
        else:
            ayak = np.array([hx_ * 0.85, 0.16 * ilerle, Z(0.06)])
            diz = np.array([hx_ * 0.92, 0.08 * ilerle + 0.01, Z(0.47)])
            renk = ten if kadin else alt
            P.append(("bacak", lambda p, a=kalca + [hx_, 0, 0], b=diz: kapsul(p, a, b, 0.075 * ince, 0.055), renk))
            P.append(("bacak", lambda p, a=diz, b=ayak: kapsul(p, a, b, 0.052, 0.04), renk))
            P.append(("ayak", lambda p, c=ayak + [0, 0.05, -0.02]: kure_elips(p, c, np.array([0.045, 0.1, 0.04])), ayk))
    # gövde: göğüs + bel (yumuşak birleşim), etek/elbise
    gogus = np.array([0, 0, omuz_z - 0.14])
    bel = np.array([0, -0.01, Z(1.0 if not otur else 0.66)])
    P.append(("govde", lambda p, a=gogus, b=bel: yumusak_bir(
        kure_elips(p, a, np.array([0.16 * ince, 0.1, 0.17])), kure_elips(p, b, np.array([0.12 * ince, 0.085, 0.15])), 0.06), ust))
    if kadin and k.get("etek"):
        etek_renk = ust if k.get("elbise") else alt
        if otur:
            P.append(("etek", lambda p, a=np.array([0, 0.05, Z(0.62)]), b=np.array([0, 0.33, Z(0.47)]):
                      kapsul(p, a, b, 0.17, 0.13), etek_renk))
        else:
            P.append(("etek", lambda p, a=np.array([0, -0.01, Z(0.98)]), b=np.array([0, -0.01, Z(0.62)]):
                      koni(p, a, b, 0.13 * ince, 0.2 * ince), etek_renk))
    else:
        P.append(("kalca", lambda p, c=kalca + [0, 0, 0.06]: kure_elips(p, c, np.array([0.15 * ince, 0.1, 0.12])), alt))
    # kollar
    kol_renk = ten if k.get("askili") else ust
    for yan in (-1, 1):
        om = np.array([0.19 * yan * ince, 0, omuz_z - 0.02])
        sal = -0.1 * adim * yan
        dirsek = np.array([0.22 * yan * ince, sal, omuz_z - 0.28])
        bilek = np.array([0.21 * yan * ince, 0.06 + sal * 1.4, omuz_z - 0.52])
        if otur:
            dirsek = np.array([0.2 * yan * ince, 0.1, omuz_z - 0.27])
            bilek = np.array([0.12 * yan, 0.33, omuz_z - 0.3])
        P.append(("kol", lambda p, a=om, b=dirsek: kapsul(p, a, b, 0.048, 0.04), kol_renk))
        P.append(("kol", lambda p, a=dirsek, b=bilek: kapsul(p, a, b, 0.04, 0.033), ten if not k.get("uzun_kol") else kol_renk))
        P.append(("el", lambda p, c=bilek + [0, 0.02, -0.04]: kure_elips(p, c, np.array([0.032, 0.035, 0.045])), ten))
    # boyun + baş
    P.append(("boyun", lambda p, a=np.array([0, -0.01, omuz_z - 0.02]), b=np.array([0, 0, bas_z - 0.1]): kapsul(p, a, b, 0.045), ten))
    bas = np.array([0, 0.01, bas_z])
    P.append(("bas", lambda p, c=bas: kure_elips(p, c, np.array([0.1, 0.112, 0.125])), ten))
    # saç: başın arkası/üstü kabuğu + stile göre uzun/dalgalı/topuz
    stil = k.get("sac_stil", "kisa")
    if stil != "kel":
        P.append(("sac", lambda p, c=bas + [0, -0.018, 0.02]: np.maximum(
            kure_elips(p, c, np.array([0.112, 0.122, 0.135])), -((p[:, 1] - (c[1] + 0.06)) * -1) - 0.0
            + 0 * p[:, 0] - (p[:, 2] < c[2] - 0.1) * -1.0) if False else
            np.maximum(kure_elips(p, c, np.array([0.113, 0.123, 0.136])), (p[:, 1] - (c[1] + 0.055)) * ((p[:, 2] < c[2] + 0.07))
                       - 0.0), sac))
        if stil in ("uzun", "dalgali", "at_kuyrugu") or kadin:
            dalga = 0.012 if stil == "dalgali" or kadin else 0.0
            uz = 0.42 if stil != "at_kuyrugu" else 0.3
            P.append(("sac", lambda p, a=bas + [0, -0.05, 0.02], b=bas + [0, -0.08, -uz], d=dalga:
                      kapsul(p, a, b, 0.118, 0.09) + d * np.sin(p[:, 2] * 60) * np.cos(p[:, 0] * 40), sac))
        if stil == "topuz":
            P.append(("sac", lambda p, c=bas + [0, -0.06, 0.13]: kure_elips(p, c, np.array([0.06, 0.06, 0.055])), sac))
    return P, bas, kadin


# ---------------------------------------------------------------- kamera + ışın yürütme
def ciz(k: dict, gorus: str = "on", poz: str = "dur", kare: int = 0, S: int = 1, ss: int = 3) -> tuple[Image.Image, tuple]:
    """Döner: (RGBA sprite, çapa (ox, oy) = ayak noktası). gorus 'on' (+gy'ye bakar) | 'arka' (−gx'e bakar)."""
    parcalar, bas, kadin = model(k, poz, kare)
    W, H = int(34 * S), int(52 * S)
    ox, oy = W / 2, H - 5 * S
    R = ss
    xs = (np.arange(W * R) + 0.5) / R - ox
    ys = (np.arange(H * R) + 0.5) / R - oy
    X, Y = np.meshgrid(xs, ys)
    X, Y = X.ravel(), Y.ravel()
    # ekran (X, Y) -> zemin noktası (z=0): X = (u−v)16S, Y = (u+v)8S
    u0 = (X / (16 * S) + Y / (8 * S)) / 2
    v0 = (Y / (8 * S) - X / (16 * S)) / 2
    d = np.array([1.0, 1.0, 0.8])                      # izleyiciye doğru (u, v, z) — ekranda sabit
    d = d / np.linalg.norm(d)
    bas_t = 6.0
    o = np.stack([u0, v0, np.zeros_like(u0)], -1) + d * bas_t
    yon = -d

    def dunya_yerel(p):                               # dünya (u, v, z) -> yerel (x yan, y ileri, z)
        if gorus == "on":
            return np.stack([p[:, 0], p[:, 1], p[:, 2]], -1)
        return np.stack([p[:, 1], -p[:, 0], p[:, 2]], -1)

    def sdf(p):
        q = dunya_yerel(p)
        ds = np.stack([f(q) for _, f, _ in parcalar], -1)
        return ds.min(-1), ds.argmin(-1)

    t = np.zeros(len(X))
    aktif = np.ones(len(X), bool)
    vurdu = np.zeros(len(X), bool)
    for _ in range(130):
        idx = np.where(aktif)[0]
        if not len(idx):
            break
        p = o[idx] + yon * t[idx, None]
        dd, _ = sdf(p)
        t[idx] += np.maximum(dd * 0.9, 0.0015)
        hit = dd < 0.002
        vurdu[idx[hit]] = True
        aktif[idx[hit | (t[idx] > 9.0)]] = False
    renk = np.zeros((len(X), 4))
    hi = np.where(vurdu)[0]
    if len(hi):
        p = o[hi] + yon * t[hi, None]
        dd, mat = sdf(p)
        e = 0.004
        nrm = np.stack([sdf(p + np.array(v))[0] - sdf(p - np.array(v))[0] for v in ([e, 0, 0], [0, e, 0], [0, 0, e])], -1)
        nrm /= np.maximum(_len(nrm)[:, None], 1e-6)
        isik = np.array([-0.35, 0.55, 0.75])            # sol-ön-üst
        isik /= np.linalg.norm(isik)
        lam = np.clip((nrm * isik).sum(-1), 0, 1)
        ton = np.where(lam > 0.62, 1.12, np.where(lam > 0.32, 0.95, np.where(lam > 0.1, 0.78, 0.64)))   # ton gölge
        tab = np.array([c for _, _, c in parcalar])
        rgb = np.clip(tab[mat] * ton[:, None], 0, 255)
        renk[hi, :3] = rgb
        renk[hi, 3] = 255
        mat_tam = np.full(len(X), -1)
        mat_tam[hi] = mat
    else:
        mat_tam = np.full(len(X), -1)
    img = renk.reshape(H * R, W * R, 4)
    mt = mat_tam.reshape(H * R, W * R)
    # aşağı örnekleme: her pikselde çoğunluk malzeme + o malzemenin ortalama rengi (kenar bulanmaz)
    out = np.zeros((H, W, 4))
    blok_m = mt.reshape(H, R, W, R).transpose(0, 2, 1, 3).reshape(H, W, R * R)
    blok_c = img.reshape(H, R, W, R, 4).transpose(0, 2, 1, 3, 4).reshape(H, W, R * R, 4)
    dolu = (blok_m >= 0).sum(-1)
    for i in range(H):
        for j in range(W):
            if dolu[i, j] < (R * R) / 2:
                continue
            vals, sayi = np.unique(blok_m[i, j][blok_m[i, j] >= 0], return_counts=True)
            m = vals[sayi.argmax()]
            sec = blok_m[i, j] == m
            out[i, j, :3] = blok_c[i, j][sec, :3].mean(0)
            out[i, j, 3] = 255
            out[i, j, 3] = 255
    pm = np.full((H, W), -1)
    for i in range(H):
        for j in range(W):
            if out[i, j, 3]:
                vals, sayi = np.unique(blok_m[i, j][blok_m[i, j] >= 0], return_counts=True)
                pm[i, j] = vals[sayi.argmax()]
    # malzeme sınırı: koyu iç çizgi (yalnız aydınlık olan tarafa değil, alttakine)
    kontur = np.array([35, 30, 52, 255], float)
    sonuc = out.copy()
    for i in range(1, H - 1):
        for j in range(1, W - 1):
            if pm[i, j] < 0:
                continue
            if pm[i - 1, j] >= 0 and pm[i - 1, j] != pm[i, j] and parcalar[pm[i - 1, j]][0] != parcalar[pm[i, j]][0]:
                sonuc[i, j, :3] = out[i, j, :3] * 0.72
    # dış kontur
    a = out[:, :, 3] > 0
    kenar = np.zeros_like(a)
    kenar[1:, :] |= a[:-1, :] & ~a[1:, :]
    kenar[:-1, :] |= a[1:, :] & ~a[:-1, :]
    kenar[:, 1:] |= a[:, :-1] & ~a[:, 1:]
    kenar[:, :-1] |= a[:, 1:] & ~a[:, :-1]
    sonuc[kenar] = kontur
    im = Image.fromarray(sonuc.astype(np.uint8), "RGBA")
    # yüz: göz, kaş, ağız (bakılan yüzde)
    if gorus == "on":
        d_ = ImageDraw.Draw(im)
        def ekran(xl, yl, z):                          # yerel -> ekran (on: u = x, v = y)
            return (ox + (xl - yl) * 16 * S, oy + (xl + yl) * 8 * S - z * 20 * S)
        gz = (35, 28, 48, 255)
        for xl in (-0.04, 0.04):
            x_, y_ = ekran(xl, bas[1] + 0.105, bas[2] + 0.01)
            if S < 2:
                d_.point((round(x_), round(y_)), fill=gz)
                continue
            r_ = S * 0.33
            d_.ellipse([x_ - r_, y_ - r_ * 1.5, x_ + r_, y_ + r_ * 0.5], fill=gz)
            if kadin and S >= 2:
                d_.line([x_ - r_ * 1.6, y_ - r_ * 1.6, x_ + r_ * 1.2, y_ - r_ * 2.0], fill=gz, width=max(1, S // 2))
        x_, y_ = ekran(0, bas[1] + 0.105, bas[2] - 0.065)
        if S >= 2:
            d_.line([x_ - S * 0.8, y_, x_ + S * 0.8, y_ + S * 0.3], fill=(184, 71, 90, 255) if kadin else (120, 70, 60, 255),
                    width=max(1, S // 3))
    # gölge
    zemin = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(zemin)
    gd.ellipse([ox - 8 * S, oy - 2.5 * S, ox + 8 * S, oy + 3 * S], fill=(20, 24, 40, 60))
    zemin.alpha_composite(im)
    return zemin, (ox, oy)


if __name__ == "__main__":
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
    from etre2.gorsel import izo
    hedef = sys.argv[1] if len(sys.argv) > 1 else "."
    kadin = next(p["gorunum"] for p in izo._personel() if p["kod"] == "haberci")
    patron = next(p["gorunum"] for p in izo._personel() if p["kod"] == "patron")
    kadin2 = izo.trader_gorunum("spot", 4)
    for S, ad in ((1, "ofis"), (3, "yakin")):
        tuval = Image.new("RGBA", (int(34 * S) * 8, int(52 * S)), (196, 204, 212, 255))
        x = 0
        for g, gor, poz, kare in ((kadin, "on", "dur", 0), (kadin, "on", "yuru", 0), (kadin, "on", "otur", 0),
                                  (kadin, "arka", "dur", 0), (patron, "on", "dur", 0), (patron, "on", "otur", 0),
                                  (kadin2, "on", "dur", 0), (kadin2, "arka", "otur", 0)):
            im, _ = ciz(g, gor, poz, kare, S=S)
            tuval.alpha_composite(im, (x, 0))
            x += im.width
        (tuval.resize((tuval.width * (4 if S == 1 else 2), tuval.height * (4 if S == 1 else 2)), Image.NEAREST)
         .save(f"{hedef}/k3d_{ad}.png"))
    print("tamam")
