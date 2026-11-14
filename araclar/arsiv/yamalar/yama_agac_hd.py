"""24 Eki ofis görseli v4b: 3B görünümlü yüksek çözünürlüklü ağaçlar (kullanıcı referansı: gerçekçi render izometrik ağaç).
Ağaçlar web dış resminden çıkar, izo_agac.png (HD×) atlasından panelde yumuşatılarak çizilir; Telegram sahnesi için küçültülüp
izo_dis_tg.png'ye işlenir."""
from pathlib import Path

p = Path("etre2/gorsel/izo.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
D = []
D.append(('''def agac_dis(tur=0) -> S:
    """24 Eki v4: gerçekçi ağaç (doku.agac — ışıklı hacim, yaprak kümeleri, yırtık siluet). 0 geniş yapraklı (her 4.
    huş) · 1 çam · 2 sonbahar akçaağaç. Eski piksel ağaç: _agac_piksel."""
    _DOGAL[0] += 1
    n = _DOGAL[0]
    t = 3 if (tur == 0 and n % 4 == 0) else tur
    im, ax, ay, R = doku.agac(t, 7919 * n + 13 * tur, boy=1.25 + (n * 37 % 26) / 100)
    return _dogal_s(im, ax, ay, R)''', '''_HD_HAVUZ: list = []                   # (tür, HD resim, gövde dibi x, y, taç yarıçapı) — 4 tür × 8 varyant
DIS_TG: list = []                      # [Telegram için ağaçları işlenmiş dış resim] (dis_ciz doldurur)


def _hd_havuz() -> list:
    if not _HD_HAVUZ:
        for tur in (0, 1, 2, 3):
            for i in range(8):
                im, ax, ay, R = doku.agac_hd(tur, 1000 * tur + 97 * i + 5, boy=1.06 + 0.035 * i)
                _HD_HAVUZ.append((tur, im, ax, ay, R))
    return _HD_HAVUZ


def agac_dis(tur=0) -> S:
    """24 Eki v4b: 3B görünümlü ağaç (doku.agac_hd: dallanan gövde, küre kümelerinde tek tek yaprak, iç gölge). 0 geniş
    yapraklı (her 4. huş) · 1 çam · 2 sonbahar akçaağaç. Panel HD atlastan çizer; bu S yalnız Telegram için küçültülmüş kopya."""
    _DOGAL[0] += 1
    n = _DOGAL[0]
    t = 3 if (tur == 0 and n % 4 == 0) else tur
    havuz = _hd_havuz()
    adaylar = [i for i, h in enumerate(havuz) if h[0] == t]
    idx = adaylar[(n * 5) % len(adaylar)]
    _, im, ax, ay, R = havuz[idx]
    k = doku.HD
    kucuk = im.resize((max(1, round(im.width / k)), max(1, round(im.height / k))), Image.LANCZOS)
    s_ = _dogal_s(kucuk, round(ax / k), round(ay / k), R)
    s_._hd = idx
    s_._ayna = n % 3 == 1
    return s_'''))
D.append(('''        R = getattr(sp, "_golge", 0)
        if R:
            x, y = Pd(u + 0.5, v + 0.5)
            doku.yumusak_golge(golge, x, y, R, R * 0.42, alfa=66)''', '''        R = getattr(sp, "_golge", 0)
        if R:
            x, y = Pd(u + 0.5, v + 0.5)
            if hasattr(sp, "_hd"):                       # ağaç: alçak güneş, uzun gölge (referanstaki gibi)
                doku.yumusak_golge(golge, x, y, R * 1.35, R * 0.5, kayma=0.95, alfa=74)
            else:
                doku.yumusak_golge(golge, x, y, R, R * 0.42, alfa=66)'''))
D.append(('''    im.alpha_composite(doku.bulanik(golge, 2.6))
    for u, v, sp, ayna in yer:
        x, y = Pd(u, v)''', '''    im.alpha_composite(doku.bulanik(golge, 2.6))
    tg = im.copy()                                   # Telegram: ağaçlar bu kopyaya işlenir; web resmi ağaçsız (panel HD çizer)
    agaclar = []
    for u, v, sp, ayna in yer:
        x, y = Pd(u, v)
        if hasattr(sp, "_hd"):
            agaclar.append([round(u, 3), round(v, 3), sp._hd, 1 if sp._ayna else 0])
            g = ImageOps.mirror(sp.im) if sp._ayna else sp.im
            ox_ = g.width - sp.ox if sp._ayna else sp.ox
            tg.alpha_composite(g, (int(x - ox_), int(y - sp.oy)))
            continue'''))
D.append(('''        im.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
    _atmosfer(im)
    return im''', '''        im.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
        tg.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
    _atmosfer(im)
    _atmosfer(tg)
    DIS_BILGI["agaclar"] = agaclar
    DIS_TG[:] = [tg]
    return im'''))
D.append(('''    kaydet(dis_ciz(), "izo_dis.png")
    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI}''', '''    kaydet(dis_ciz(), "izo_dis.png")
    if DIS_TG:
        kaydet(DIS_TG[0], "izo_dis_tg.png")
    # HD ağaç atlası (çapa = gövde dibi, HD px)
    class _Hd:
        def __init__(self, im, ax, ay):
            self.im, self.ox, self.oy = im, ax, ay
    ag_im, ag_yer = _atlas([(str(i), _Hd(im_, ax_, ay_)) for i, (_, im_, ax_, ay_, _) in enumerate(_hd_havuz())])
    kaydet(ag_im, "izo_agac.png")
    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI, "hd": doku.HD, "agac_atlas": ag_yer}'''))
D.append(('''        dis = WEB / "izo_dis.png"''', '''        dis = WEB / "izo_dis_tg.png"                    # ağaçlar işlenmiş (web resmi ağaçsız; panel HD çizer)
        if not dis.exists():
            dis = WEB / "izo_dis.png"'''))
for eski, yeni in D:
    assert s.count(eski) == 1, ("eşleşmedi", eski[:80])
    s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam", len(D))
