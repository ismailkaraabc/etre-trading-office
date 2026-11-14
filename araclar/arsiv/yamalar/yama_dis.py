"""21 Eki: dış mekân — zemin kat ofis: bina çevresinde çim, kaldırım, ağaçlar, çalılar, çiçek tarhları, banklar,
sokak lambaları, çeşme ve girişin yanında otopark (patronun sarı Lamborghini'si + personel arabaları).
Tek resim (web/izo_dis.png) bina dünyasının etrafını DX/DY payıyla kaplar; panel bunu binanın arkasına çizer,
Telegram sahnesi kendi tuvalinin boş kenarlarına aynı resmi koyar. Uzun şeyler (ağaçlar) yalnız binanın ARKA ve yan
taraflarında: binanın önünde yalnız alçak şeyler (çiçek, çalı, araba) — işlem alanını kapatmaz."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")

DIS = r'''
# ======================================================================= dış mekân (bahçe + otopark)
DX, DY = 700, 460                       # dış resmin bina dünyasına göre payı (px)


def agac_dis(tur=0) -> S:
    """Bahçe ağacı: 0 yuvarlak yapraklı · 1 çam · 2 sonbahar."""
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


def araba(govde=None, lambo=False) -> S:
    """+gx yönünde duran araba (2×1 karo). lambo: alçak kama gövde, büyük arka kanat, sarı."""
    govde = govde or K["mavi"]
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
        x, y = s.P(1.95, 0.25, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))      # farlar
        x, y = s.P(1.95, 0.75, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))
        x, y = s.P(0.05, 0.3, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))           # stoplar
        x, y = s.P(0.05, 0.7, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))
        return s
    kutu(s, 0.05, 0.12, 1.95, 0.88, 2, 8, govde, ust=acik(govde, 0.2))
    kutu(s, 0.45, 0.16, 1.45, 0.84, 8, 14, hx("9FC8E8"), ust=koyu(govde, 0.92))
    kutu(s, 0.5, 0.2, 1.4, 0.8, 14, 15, govde, cizgi=False)
    x, y = s.P(1.95, 0.3, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    x, y = s.P(1.95, 0.7, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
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


def dis_ciz() -> Image.Image:
    """Binanın çevresi (gündüz renkleri; akşam/gece ışığı üstüne sahnede eklenir). Çapa: bina dünyası (0,0) = (DX, DY)."""
    im = Image.new("RGBA", (GEN + 2 * DX, YUK + 2 * DY), hx("8FCB6A"))
    d = ImageDraw.Draw(im)

    def Pd(u, v, z=0):
        x, y = _Pz(u, v, z)
        return x + DX, y + DY

    def karo(u, v, renk):
        d.polygon([Pd(u, v), Pd(u + 1, v), Pd(u + 1, v + 1), Pd(u, v + 1)], fill=renk)

    # çim (dama) — bina altı da çizilir, bina üstüne biner
    for u in range(-46, W + 46):
        for v in range(-30, H + 34):
            karo(u, v, hx("94CF6E") if (u + v) % 2 else hx("8AC765"))
    # kaldırım halkası
    for u in range(-2, W + 2):
        for v in (-2, -1, H, H + 1):
            karo(u, v, hx("D9D6CC") if (u + v) % 2 else hx("CFCBBF"))
    for v in range(-2, H + 2):
        for u in (-2, -1, W, W + 1):
            karo(u, v, hx("D9D6CC") if (u + v) % 2 else hx("CFCBBF"))
    # girişten otoparka taş yol (çıkış kapısı gx=53, gy=10)
    for u in range(W, W + 5):
        for v in range(9, 12):
            karo(u, v, hx("E6DCC6") if (u + v) % 2 else hx("D8CDB4"))
    # otopark (asfalt + şerit çizgileri)
    pu0, pu1, pv0, pv1 = W + 5, W + 15, 0, 22
    for u in range(pu0, pu1):
        for v in range(pv0, pv1):
            karo(u, v, hx("4A4E5C") if (u + v) % 2 else hx("464A57"))
    for v in range(pv0, pv1 + 1, 2):
        for uu in ((pu0, pu0 + 3), (pu1 - 3, pu1)):
            d.line([Pd(uu[0], v), Pd(uu[1], v)], fill=hx("F4F4F4"))
    for u in range(pu0 + 4, pu1 - 4):                        # orta şerit kesik çizgi
        if u % 2:
            d.line([Pd(u + 0.5, pv0), Pd(u + 0.5, pv0 + 0.4)], fill=hx("F6CB45"))
    # nesneler (derinlik sıralı): (u, v, sprite)
    import random as _r
    r = _r.Random(2110)
    yer = []
    for u in range(-40, W + 40, 3):                          # bina ARKASI: ağaç sırası
        for v in (-6, -10, -15, -21):
            if r.random() < 0.75:
                yer.append((u + r.uniform(-0.6, 0.6), v + r.uniform(-0.6, 0.6), agac_dis(r.choice((0, 0, 1, 2)))))
    for v in range(-4, H + 6, 3):                            # bina SOLU (batı): ağaçlar
        for u in (-6, -10, -15, -21):
            if r.random() < 0.7:
                yer.append((u + r.uniform(-0.6, 0.6), v + r.uniform(-0.6, 0.6), agac_dis(r.choice((0, 1, 1, 2)))))
    for u in range(-3, W + 2, 4):                            # bina ÖNÜ: yalnız alçak çiçek/çalı
        yer.append((u, H + 3, cicek_tarhi(2) if (u // 4) % 2 else cali()))
    for u in range(4, W, 12):
        yer.append((u, H + 6, bank()))
        yer.append((u + 3, H + 5, sokak_lambasi()))
    yer.append((24, H + 9, cesme()))
    for u, v in ((W + 3, 6), (W + 3, 14), (W + 17, 3), (W + 17, 12), (W + 17, 20)):
        yer.append((u, v, cali(hx("3DAE5E"))))
    for u, v in ((W + 20, -3), (W + 22, 8), (W + 21, 18), (W + 25, 0), (W + 24, 26)):   # otoparkın ötesi ağaçlar
        yer.append((u, v, agac_dis(r.choice((0, 1, 2)))))
    yer.append((W + 2, 7, sokak_lambasi())); yer.append((W + 2, 13, sokak_lambasi()))
    # arabalar: patronun Lamborghini'si girişe en yakın yerde + tabela
    yer.append((pu0 + 0.6, 8.2, araba(hx("F6C21A"), lambo=True)))
    yer.append((pu0 - 0.6, 7.6, tabela("PATRON")))
    for i, (u, v, c) in enumerate(((pu0 + 0.6, 2.2, K["mavi"]), (pu0 + 0.6, 14.2, hx("E2493B")),
                                   (pu1 - 2.6, 4.2, hx("F4F4F4")), (pu1 - 2.6, 10.2, hx("2B2F36")),
                                   (pu1 - 2.6, 16.2, K["turkuaz"]))):
        yer.append((u, v, araba(c)))
    yer.sort(key=lambda x: x[0] + x[1])
    for u, v, sp in yer:
        x, y = Pd(u, v)
        im.alpha_composite(kontur(sp.im), (int(x - sp.ox), int(y - sp.oy)))
    return im
'''

i = s.index("# ======================================================================= sahne (Pillow)")
s = s[:i] + DIS + "\n\n" + s[i:]

# uret(): dış resmi de üret, plana pay bilgisini yaz
s = s.replace('''    for v in ("gun", "aksam", "gece"):
        zemin_ciz(p, v).save(hedef / f"izo_zemin_{v}.png", optimize=True)''', '''    for v in ("gun", "aksam", "gece"):
        zemin_ciz(p, v).save(hedef / f"izo_zemin_{v}.png", optimize=True)
    dis_ciz().save(hedef / "izo_dis.png", optimize=True)
    p["dis"] = {"dx": DX, "dy": DY}''', 1)
# _yukle: dış resmi oku
s = s.replace('''        _ON["zemin"] = {v: Image.open(WEB / f"izo_zemin_{v}.png").convert("RGBA") for v in ("gun", "aksam", "gece")}''',
              '''        _ON["zemin"] = {v: Image.open(WEB / f"izo_zemin_{v}.png").convert("RGBA") for v in ("gun", "aksam", "gece")}
        dis = WEB / "izo_dis.png"
        _ON["dis"] = Image.open(dis).convert("RGBA").crop((DX, DY, DX + GEN, DY + YUK)) if dis.exists() else None''', 1)
# sahne: lavanta zemin yerine bahçe
s = s.replace('''    im = Image.new("RGBA", (GEN, YUK), hx("E4E3F6"))
    im.alpha_composite(o["zemin"]''', '''    im = Image.new("RGBA", (GEN, YUK), hx("8FCB6A"))
    if o.get("dis") is not None:
        im.alpha_composite(o["dis"])
    im.alpha_composite(o["zemin"]''', 1)
P.write_text(s, encoding="utf-8")
print("dış mekân tamam")
