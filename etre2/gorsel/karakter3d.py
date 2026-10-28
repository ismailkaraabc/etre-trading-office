"""Karakter 3D motoru: işaretli uzaklık alanı (SDF) ile modellenmiş gerçek oranlı insan → ofisin izometrik kamerasıyla
ışın yürütme → ton gölgeleme + malzeme kenar çizgisi + dış kontur → piksel sanat sprite.

Kamera ofis izdüşümüyle birebir: ekran x = (u − v)·16·S, ekran y = (u + v)·8·S − z·20·S (u, v metre = karo, z metre).
S = 1 ofis atlası, S = 2 Telegram yakın çekimleri. Işık sol-ön-üst. Model yerel eksenleri: x yan, y ileri, z yukarı.
Görünüm anahtarları izo.insan ile aynı (ten, sac, sac_stil, ust, ust2, alt, ayakkabi, beden, boy, desen, etek, elbise,
askili, kadin, kravat, gozluk, kulaklik, sapka, kep (sac_stil), puro, tepsi, paspas, fener, kupe, kolye).
Kareler diskte önbelleklenir (veri/karakter3d/S<ölçek>/<özet>.png): aynı görünüm + poz ikinci kez çizilmez."""
from __future__ import annotations

import hashlib
import json
import math

import numpy as np
from PIL import Image, ImageDraw

from .. import VERI

SURUM = "k3d-2"
ONBELLEK = VERI / "karakter3d"


# ---------------------------------------------------------------- SDF ilkelleri (p: (N,3))
def _len(v):
    return np.sqrt((v * v).sum(-1))


def elips(p, c, r):
    q = (p - c) / r
    k0 = _len(q)
    k1 = _len(q / r)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def kapsul(p, a, b, r0, r1=None):
    r1 = r0 if r1 is None else r1
    pa, ba = p - a, b - a
    h = np.clip((pa * ba).sum(-1) / max(float((ba * ba).sum()), 1e-9), 0, 1)
    return _len(pa - ba * h[:, None]) - (r0 + (r1 - r0) * h)


def koni(p, a, b, ra, rb):
    ba = b - a
    L = math.sqrt(float((ba * ba).sum()))
    ax = ba / L
    pa = p - a
    y = (pa * ax).sum(-1)
    x = _len(pa - y[:, None] * ax)
    r = ra + (rb - ra) * np.clip(y / L, 0, 1)
    return np.maximum((x - r) * L / math.hypot(L, ra - rb), np.maximum(-y, y - L))


def silindir(p, c, r, h):
    q = p - c
    d = np.stack([_len(q[:, :2]) - r, np.abs(q[:, 2]) - h], -1)
    return np.minimum(np.maximum(d[:, 0], d[:, 1]), 0) + _len(np.maximum(d, 0))


def yumusak(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def _hx(s):
    s = str(s).lstrip("#")
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float)


V = np.array


# ---------------------------------------------------------------- model
def model(k: dict, poz: str = "dur", kare: int = 0):
    """Görünüm -> [(grup, sdf(p), renk)], baş merkezi, kadın mı. Ölçüler metre, ayak z=0."""
    kadin = bool(k.get("kadin"))
    ince = {"ince": 0.9, "genis": 1.15}.get(k.get("beden"), 1.0)
    boy = {"kisa": 0.95, "uzun": 1.05}.get(k.get("boy"), 1.0)
    otur = poz == "otur"
    adim = [1, 0, -1, 0][kare] if poz == "yuru" else 0
    ten, sac = _hx(k["ten"]), _hx(k["sac"])
    ust, alt = _hx(k["ust"]), _hx(k["alt"])
    ust2 = _hx(k.get("ust2") or k["ust"])
    ayk = _hx(k.get("ayakkabi", "2A2420"))
    koyu = V([40, 42, 56.0])
    Z = lambda z: z * boy                                                   # noqa: E731
    P = []
    kalca = V([0, -0.02, Z(0.5) if otur else Z(0.86)])
    omuz_z = Z(1.04) if otur else Z(1.40)
    bas_z = Z(1.27) if otur else Z(1.63)
    etekli = kadin and k.get("etek")
    # ---- bacaklar ve ayakkabılar
    for yan, ilerle in ((-1, adim), (1, -adim)):
        hx_ = 0.085 * yan * ince
        if otur:
            diz, ayak = V([hx_, 0.40, Z(0.5)]), V([hx_ * 0.9, 0.46, Z(0.06)])
            P.append(("bacak", lambda p, a=kalca + [hx_, 0, 0], b=diz: kapsul(p, a, b, 0.075 * ince, 0.06),
                      ten if etekli else alt))
            P.append(("bacak", lambda p, a=diz, b=ayak: kapsul(p, a, b, 0.055, 0.042), ten if kadin else alt))
            P.append(("ayak", lambda p, c=ayak + [0, 0.06, -0.01]: elips(p, c, V([0.045, 0.1, 0.04])), ayk))
        else:
            ayak = V([hx_ * 0.85, 0.16 * ilerle, Z(0.06)])
            diz = V([hx_ * 0.92, 0.08 * ilerle + 0.01, Z(0.47)])
            renk = ten if kadin else alt
            P.append(("bacak", lambda p, a=kalca + [hx_, 0, 0], b=diz: kapsul(p, a, b, 0.075 * ince, 0.055), renk))
            P.append(("bacak", lambda p, a=diz, b=ayak: kapsul(p, a, b, 0.052, 0.04), renk))
            P.append(("ayak", lambda p, c=ayak + [0, 0.05, -0.02]: elips(p, c, V([0.045, 0.1, 0.04])), ayk))
    # ---- gövde + etek/kalça
    gogus, bel = V([0, 0, omuz_z - 0.14]), V([0, -0.01, Z(0.66) if otur else Z(1.0)])
    P.append(("govde", lambda p, a=gogus, b=bel: yumusak(elips(p, a, V([0.16 * ince, 0.1, 0.17])),
                                                        elips(p, b, V([0.12 * ince, 0.085, 0.15])), 0.06), ust))
    if k.get("desen") in ("ceket", "yelek"):                                # açık ceket: içte gömlek şeridi
        P.append(("gomlek", lambda p, a=V([0, 0.08, omuz_z - 0.04]), b=V([0, 0.075, bel[2] + 0.02]):
                  kapsul(p, a, b, 0.035), ust2))
    if k.get("kravat"):
        P.append(("kravat", lambda p, a=V([0, 0.1, omuz_z - 0.06]), b=V([0, 0.088, bel[2] + 0.04]):
                  kapsul(p, a, b, 0.016, 0.022), _hx(k["kravat"])))
    if k.get("desen") == "kapsonlu":
        P.append(("kapuson", lambda p, c=V([0, -0.1, omuz_z + 0.02]): elips(p, c, V([0.13, 0.07, 0.07])), ust * 0.85))
    if etekli:
        er = ust if k.get("elbise") else alt
        if otur:
            P.append(("etek", lambda p, a=V([0, 0.05, Z(0.62)]), b=V([0, 0.33, Z(0.47)]): kapsul(p, a, b, 0.17, 0.13), er))
        else:
            P.append(("etek", lambda p, a=V([0, -0.01, Z(0.98)]), b=V([0, -0.01, Z(0.62)]):
                      koni(p, a, b, 0.13 * ince, 0.2 * ince), er))
    else:
        P.append(("kalca", lambda p, c=kalca + [0, 0, 0.06]: elips(p, c, V([0.15 * ince, 0.1, 0.12])), alt))
    # ---- kollar ve eller
    kol_renk = ten if k.get("askili") else ust
    for yan in (-1, 1):
        om = V([0.19 * yan * ince, 0, omuz_z - 0.02])
        sal = -0.1 * adim * yan
        dirsek = V([0.22 * yan * ince, sal, omuz_z - 0.28])
        bilek = V([0.21 * yan * ince, 0.06 + sal * 1.4, omuz_z - 0.52])
        if otur:
            dy = 0.015 * (kare % 2) * yan
            dirsek, bilek = V([0.2 * yan * ince, 0.1, omuz_z - 0.27]), V([0.12 * yan, 0.33 + dy, omuz_z - 0.3])
        elif poz == "tasi":
            dirsek, bilek = V([0.2 * yan * ince, 0.12, omuz_z - 0.27]), V([0.13 * yan, 0.34, omuz_z - 0.26])
        elif poz == "el" and yan > 0:
            dirsek, bilek = V([0.3 * ince, 0.02, omuz_z + 0.08]), V([0.3 * ince, 0.06, omuz_z + 0.36])
        P.append(("kol", lambda p, a=om, b=dirsek: kapsul(p, a, b, 0.048, 0.04), kol_renk))
        P.append(("kol", lambda p, a=dirsek, b=bilek: kapsul(p, a, b, 0.04, 0.033),
                  ten if (k.get("askili") or not k.get("uzun_kol", True)) else kol_renk))
        P.append(("el", lambda p, c=bilek + [0, 0.02, -0.03]: elips(p, c, V([0.032, 0.035, 0.045])), ten))
    if poz == "tasi" or (k.get("tepsi") and poz == "tasi"):
        P.append(("tepsi", lambda p, c=V([0, 0.36, omuz_z - 0.27]): silindir(p, c, 0.2, 0.01), V([170, 178, 192.0])))
        for dx in (-0.07, 0.07):
            P.append(("bardak", lambda p, c=V([dx, 0.36, omuz_z - 0.22]): silindir(p, c, 0.03, 0.04), V([196, 60, 50.0])))
    # ---- boyun + baş
    P.append(("boyun", lambda p, a=V([0, -0.01, omuz_z - 0.02]), b=V([0, 0, bas_z - 0.1]): kapsul(p, a, b, 0.045), ten))
    bas = V([0, 0.01, bas_z])
    P.append(("bas", lambda p, c=bas: elips(p, c, V([0.1, 0.112, 0.125])), ten))
    # ---- saç
    stil = k.get("sac_stil", "kisa")
    if stil == "basortu":
        P.append(("sac", lambda p, c=bas + [0, -0.015, 0.0]: np.maximum(elips(p, c, V([0.118, 0.13, 0.15])),
                                                                     -elips(p, bas + [0, 0.1, -0.005], V([0.08, 0.06, 0.09]))), sac))
    elif stil != "kel":
        P.append(("sac", lambda p, c=bas + [0, -0.018, 0.02]: np.maximum(
            elips(p, c, V([0.113, 0.123, 0.136])), (p[:, 1] - (c[1] + 0.055)) * (p[:, 2] < c[2] + 0.07)), sac))
        if stil in ("uzun", "dalgali", "at_kuyrugu"):
            uz = 0.3 if stil == "at_kuyrugu" else (0.44 if kadin else 0.3)
            dal = 0.012 if stil == "dalgali" or kadin else 0.0
            P.append(("sac", lambda p, a=bas + [0, -0.05, 0.02], b=bas + [0, -0.08, -uz], d=dal:
                      kapsul(p, a, b, 0.118, 0.09) + d * np.sin(p[:, 2] * 60) * np.cos(p[:, 0] * 40), sac))
        if stil == "topuz":
            P.append(("sac", lambda p, c=bas + [0, -0.07, 0.12]: elips(p, c, V([0.06, 0.06, 0.055])), sac))
        if stil == "kivircik":
            P.append(("sac", lambda p, c=bas + [0, -0.01, 0.06]: elips(p, c, V([0.13, 0.13, 0.11]))
                      + 0.01 * np.sin(p[:, 0] * 90) * np.sin(p[:, 2] * 90), sac))
        if stil == "kep":
            kr = _hx(k.get("kep_renk") or "D63A2A")
            P.append(("kep", lambda p, c=bas + [0, -0.005, 0.06]: np.maximum(elips(p, c, V([0.118, 0.126, 0.09])),
                                                                            bas[2] + 0.03 - p[:, 2]), kr))
            P.append(("kep", lambda p, c=bas + [0, 0.12, 0.045]: elips(p, c, V([0.09, 0.08, 0.012])), kr * 0.8))
    if k.get("sapka"):
        sr = _hx(k.get("sapka_renk") or "3A2E28")
        P.append(("sapka", lambda p, c=bas + [0, 0, 0.075]: silindir(p, c, 0.17, 0.008), sr * 0.85))
        P.append(("sapka", lambda p, c=bas + [0, 0, 0.13]: silindir(p, c, 0.1, 0.05), sr))
    if k.get("kulaklik"):
        P.append(("kulaklik", lambda p, a=bas + [-0.12, 0, 0.03], b=bas + [0.12, 0, 0.03]:
                  kapsul(p, a + [0, 0, 0.11], b + [0, 0, 0.11], 0.016), koyu))
        for yan in (-1, 1):
            P.append(("kulaklik", lambda p, c=bas + [0.112 * yan, 0, 0.0]: elips(p, c, V([0.03, 0.045, 0.05])), koyu))
    if k.get("puro"):
        P.append(("puro", lambda p, a=bas + [0.02, 0.11, -0.06], b=bas + [0.05, 0.22, -0.08]: kapsul(p, a, b, 0.013),
                  V([122, 74, 42.0])))
    if k.get("paspas") and poz == "yuru":
        P.append(("paspas", lambda p, a=V([0.28, 0.12, 1.1]), b=V([0.3, 0.3, 0.05]): kapsul(p, a, b, 0.012), V([181, 138, 90.0])))
        P.append(("paspas", lambda p, c=V([0.3, 0.32, 0.03]): elips(p, c, V([0.12, 0.06, 0.03])), V([216, 216, 232.0])))
    return P, bas, kadin


# ---------------------------------------------------------------- çizim
def ciz(k: dict, gorus: str = "on", poz: str = "dur", kare: int = 0, S: int = 1, ss: int = 3, hd: bool = False) -> Image.Image:
    """RGBA sprite (W×H = 34S × 54S); ayak noktası (W/2, H − 5S). hd (24 Eki, ofis v6): yumuşak Lambert ışık (ton basamağı
    yok), iç çizgi ve dış kontur yok, kenarda kapsama oranıyla kısmi saydamlık — dış mekân/HD mobilya diliyle aynı."""
    parcalar, bas, kadin = model(k, poz, kare)
    W, H = int(34 * S), int(54 * S)
    ox, oy = W / 2, H - 5 * S
    R = ss
    xs = (np.arange(W * R) + 0.5) / R - ox
    ys = (np.arange(H * R) + 0.5) / R - oy
    X, Y = np.meshgrid(xs, ys)
    X, Y = X.ravel(), Y.ravel()
    u0 = (X / (16 * S) + Y / (8 * S)) / 2
    v0 = (Y / (8 * S) - X / (16 * S)) / 2
    d = V([1.0, 1.0, 0.8])
    d = d / np.linalg.norm(d)
    o = np.stack([u0, v0, np.zeros_like(u0)], -1) + d * 6.0
    yon = -d
    if gorus == "on":
        donus = lambda p: p                                                  # noqa: E731
    else:
        donus = lambda p: np.stack([p[:, 1], -p[:, 0], p[:, 2]], -1)         # noqa: E731
    gruplar = sorted({g for g, _, _ in parcalar})
    g_id = {g: i for i, g in enumerate(gruplar)}
    tab = np.array([c for _, _, c in parcalar])
    pg = np.array([g_id[g] for g, _, _ in parcalar])

    def sdf(p):
        q = donus(p)
        ds = np.stack([f(q) for _, f, _ in parcalar], -1)
        return ds.min(-1), ds.argmin(-1)
    # kutu dışında kalan ışınları baştan ele (karakterin kapladığı alan dar)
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
    renk = np.zeros((len(X), 3))
    mat = np.full(len(X), -1)
    hi = np.where(vurdu)[0]
    if len(hi):
        p = o[hi] + yon * t[hi, None]
        _, m = sdf(p)
        e = 0.004
        nrm = np.stack([sdf(p + V(v))[0] - sdf(p - V(v))[0] for v in ([e, 0, 0], [0, e, 0], [0, 0, e])], -1)
        nrm /= np.maximum(_len(nrm)[:, None], 1e-6)
        isik = V([-0.35, 0.55, 0.75])
        isik /= np.linalg.norm(isik)
        lam = np.clip((nrm * isik).sum(-1), 0, 1)
        if hd:
            ton = 0.5 + 0.68 * lam ** 0.85
        else:
            ton = np.where(lam > 0.62, 1.12, np.where(lam > 0.32, 0.95, np.where(lam > 0.1, 0.78, 0.64)))
        renk[hi] = np.clip(tab[m] * ton[:, None], 0, 255)
        mat[hi] = pg[m]
    if hd:                                                                   # ortalama renk + kapsama saydamlığı
        vm = vurdu.reshape(H, R, W, R).transpose(0, 2, 1, 3).reshape(H, W, R * R)
        vc = renk.reshape(H, R, W, R, 3).transpose(0, 2, 1, 3, 4).reshape(H, W, R * R, 3)
        say_ = vm.sum(-1)
        out = np.zeros((H, W, 4))
        out[..., :3] = (vc * vm[..., None]).sum(2) / np.maximum(say_[..., None], 1)
        out[..., 3] = say_ / (R * R) * 255
        im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
    else:
        im = _pikselle(H, W, R, gruplar, mat, renk)
    return _ayrinti(im, k, gorus, bas, kadin, S, ox, oy)


def _pikselle(H, W, R, gruplar, mat, renk):
    # aşağı örnekleme: piksel başına çoğunluk grubu + o grubun ortalama rengi (kenar bulanmaz)
    G = len(gruplar)
    bm = mat.reshape(H, R, W, R).transpose(0, 2, 1, 3).reshape(H, W, R * R)
    bc = renk.reshape(H, R, W, R, 3).transpose(0, 2, 1, 3, 4).reshape(H, W, R * R, 3)
    oh = (bm[..., None] == np.arange(G)).astype(float)                       # (H,W,R²,G)
    say = oh.sum(2)
    dolu = (bm >= 0).sum(-1) >= (R * R) / 2
    cog = say.argmax(-1)
    sec = oh[..., :][np.arange(H)[:, None, None], np.arange(W)[None, :, None], np.arange(R * R)[None, None, :], cog[..., None]]
    ort = (bc * sec[..., None]).sum(2) / np.maximum(sec.sum(2)[..., None], 1)
    out = np.zeros((H, W, 4))
    out[dolu, :3] = ort[dolu]
    out[dolu, 3] = 255
    pm = np.where(dolu, cog, -1)
    # iç çizgi: üstündeki komşu başka gruptaysa koyulaştır (saç-yüz, gövde-kol ayrımı)
    ust_f = np.zeros_like(dolu)
    ust_f[1:] = (pm[1:] >= 0) & (pm[:-1] >= 0) & (pm[1:] != pm[:-1])
    out[ust_f, :3] *= 0.72
    # dış kontur
    a = out[:, :, 3] > 0
    kenar = np.zeros_like(a)
    kenar[1:, :] |= a[:-1, :] & ~a[1:, :]
    kenar[:-1, :] |= a[1:, :] & ~a[:-1, :]
    kenar[:, 1:] |= a[:, :-1] & ~a[:, 1:]
    kenar[:, :-1] |= a[:, 1:] & ~a[:, :-1]
    out[kenar] = (35, 30, 52, 255)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def _ayrinti(im, k, gorus, bas, kadin, S, ox, oy):
    # yüz ayrıntıları (bakılan yüzde): göz, kaş/kirpik, ağız, gözlük
    if gorus == "on":
        dr = ImageDraw.Draw(im)

        def ekran(xl, yl, z):
            return (ox + (xl - yl) * 16 * S, oy + (xl + yl) * 8 * S - z * 20 * S)
        gz = (35, 28, 48, 255)
        for xl in (-0.04, 0.04):
            x_, y_ = ekran(xl, bas[1] + 0.105, bas[2] + 0.01)
            if S < 2:
                dr.point((round(x_), round(y_)), fill=gz)
            else:
                r_ = S * 0.33
                dr.ellipse([x_ - r_, y_ - r_ * 1.5, x_ + r_, y_ + r_ * 0.5], fill=gz)
                if kadin:
                    dr.line([x_ - r_ * 1.6, y_ - r_ * 1.6, x_ + r_ * 1.2, y_ - r_ * 2.1], fill=gz, width=1)
            if k.get("gozluk") and S >= 2:
                dr.rectangle([x_ - S * 0.9, y_ - S * 0.9, x_ + S * 0.9, y_ + S * 0.5], outline=gz)
        if k.get("gozluk") and S < 2:
            a_, b_ = ekran(-0.05, bas[1] + 0.105, bas[2] + 0.015), ekran(0.05, bas[1] + 0.105, bas[2] + 0.015)
            dr.line([a_, b_], fill=gz)
        if S >= 2:
            x_, y_ = ekran(0, bas[1] + 0.105, bas[2] - 0.065)
            dr.line([x_ - S * 0.8, y_, x_ + S * 0.8, y_ + S * 0.3],
                    fill=(184, 71, 90, 255) if kadin else (120, 70, 60, 255), width=max(1, S // 3))
        if k.get("kupe") and S >= 2:
            x_, y_ = ekran(-0.1, bas[1] + 0.01, bas[2] - 0.04)
            dr.point((round(x_), round(y_)), fill=(226, 174, 69, 255))
    zemin = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(zemin)
    gd.ellipse([ox - 7 * S, oy - 2 * S, ox + 7 * S, oy + 2.5 * S], fill=(20, 24, 40, 46))
    gd.ellipse([ox - 5 * S, oy - 1 * S, ox + 5 * S, oy + 1.6 * S], fill=(20, 24, 40, 72))
    zemin.alpha_composite(im)
    return zemin


def anahtar(k: dict, gorus: str, poz: str, kare: int, S: int, hd: bool = False) -> str:
    ham = json.dumps([SURUM, k, gorus, poz, kare, S] + (["hd"] if hd else []), sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(ham.encode()).hexdigest()[:20]


def isci_hd(a):
    """Paralel HD kare üretimi (izo.uret_hd): disk önbelleğine yazar."""
    g, gorus, poz, kare = a
    sprite(g, gorus, poz, kare, 2, hd=True)


def sprite(k: dict, gorus: str, poz: str, kare: int, S: int = 1, hd: bool = False) -> tuple[Image.Image, tuple[float, float]]:
    """Önbellekli sprite + ayak noktası. Önbellekte yoksa çizer ve kaydeder."""
    yol = ONBELLEK / f"S{S}{'hd' if hd else ''}" / f"{anahtar(k, gorus, poz, kare, S, hd)}.png"
    if yol.exists():
        try:
            im = Image.open(yol).convert("RGBA")
            return im, (im.width / 2, im.height - 5 * S)
        except OSError:
            pass
    im = ciz(k, gorus, poz, kare, S, ss=2 if hd else 3, hd=hd)       # HD: 2² örnek (bellek/hız; kenar yine yumuşak)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gec = yol.with_suffix(".tmp")
    im.save(gec, "PNG")
    gec.replace(yol)
    return im, (im.width / 2, im.height - 5 * S)
