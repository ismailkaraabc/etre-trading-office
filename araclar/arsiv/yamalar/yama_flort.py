"""21 Eki: patron ofisin çapkını — sahne motoru genelleşir (patron konumu, ek kişiler, gizlenen kişiler, çizilen kişi
konumları), konuşma balonları (Telegram görseli, son çözünürlükte), günlük çift sırası (her akşam sıradaki kadınla çıkar,
sabah onunla gelir), flört / kapı / bütün ofis balonlu görseller."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")


def degistir(eski, yeni):
    global s
    assert eski in s, f"bulunamadı: {eski[:80]}"
    s = s.replace(eski, yeni, 1)


# ---- plan: günlük çift sırası (gündüz vardiyasındaki, masası olan kadınlar)
degistir('''            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM, "gorus": _gorus(False), "gorus_tam": _gorus(True)}''',
         '''            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM, "gorus": _gorus(False), "gorus_tam": _gorus(True),
            "cift_sira": cift_sira(personel)}


def cift_sira(personel=None) -> list[str]:
    """Patronun akşam birlikte çıktığı kadınların sırası (gündüz vardiyası, masası olan; kod sırasıyla)."""
    personel = personel or _personel()
    return sorted(p["kod"] for p in personel if p["gorunum"].get("kadin") and p["vardiya"] == "gunduz"
                  and p["kod"] not in AYAKTA)


def gun_no(ts: float | None = None) -> int:
    """Yerel takvim günü sayısı (JS: Math.floor((Date.now() − tzOffset·60000) / 86400000) ile aynı)."""
    import datetime as _dt
    d = _dt.datetime.fromtimestamp(ts) if ts else _dt.datetime.now()
    return (d.date() - _dt.date(1970, 1, 1)).days


def cift(gun: int | None = None) -> str | None:
    """O günün akşamı patronla çıkan kadın (sabah = bir önceki günün çifti)."""
    sira = cift_sira()
    return sira[(gun if gun is not None else gun_no()) % len(sira)] if sira else None''')

# ---- sahne: patron konumu, ek kişiler, gizleme, çift varlığı, çizilen kişilerin konumu
degistir('''def sahne(saat: int | None = None, traderlar: dict | None = None, etiket: bool = True, an: str | None = None) -> Image.Image:''',
         '''_SON_KISI: list[tuple] = []          # son sahnede çizilen personel: (kod, u, v)


def sahne(saat: int | None = None, traderlar: dict | None = None, etiket: bool = True, an: str | None = None,
          patron: tuple | None = None, ekstra: list | None = None, gizle: set | None = None) -> Image.Image:
    """patron = (u, v, poz, ayna) patronu oraya koyar; ekstra = [(sprite, u, v, ayna)]; gizle = koltuğunda çizilmeyecek kodlar."""''')
degistir('''    kisiler = []
    for kisi in p["personel"]:
        if kisi["vardiya"] == v or (kisi["kod"] == "patron" and 8 <= saat < 19):''',
         '''    kisiler = []
    _SON_KISI.clear()
    gun = gun_no()
    aksam_cift, sabah_cift = cift(gun), cift(gun - 1)
    patron_burada = 8 <= saat < 19
    for kisi in p["personel"]:
        if gizle and kisi["kod"] in gizle:
            continue
        burada = kisi["vardiya"] == v or (kisi["kod"] == "patron" and patron_burada)
        if kisi["kod"] == aksam_cift and 18 <= saat < 19:          # akşam çifti patronla birlikte çıkar
            burada = True
        if kisi["kod"] == sabah_cift and saat < 9 and kisi["vardiya"] == "gunduz":   # sabah çifti patronla gelir
            burada = patron_burada
        if burada:''')
degistir('''            kisiler.append((f"k_{kisi['kod']}_{poz}", kx + 0.5, ky + 0.5, False))
    if an in AN:''', '''            kisiler.append((f"k_{kisi['kod']}_{poz}", kx + 0.5, ky + 0.5, False))
            _SON_KISI.append((kisi["kod"], kx + 0.5, ky + 0.5))
    if patron:
        kisiler = [k for k in kisiler if not k[0].startswith("k_patron_")]
        kisiler.append((f"k_patron_{patron[2]}", patron[0], patron[1], patron[3]))
        _SON_KISI[:] = [k for k in _SON_KISI if k[0] != "patron"] + [("patron", patron[0], patron[1])]
    for e in ekstra or []:
        kisiler.append(e)
    if an in AN:''')

# ---- balon + yeni görseller (oda_resmi'nin önüne)
degistir('''def oda_resmi(m, oda: str | None, kod: str | None = None, olcek: int = 2) -> bytes | None:''', r'''def balon(t, x: float, y: float, metin: str, kenar=None, ad: str | None = None, yon: int = 0):
    """Konuşma balonu (Tuval 1× koordinatı; yazı son çözünürlükte yumuşak). (x, y) = konuşanın başının üstü;
    yon −1 sola, +1 sağa kaydırır (iki balon üst üste binmesin)."""
    from .pui import C
    kenar = kenar or C["cizgi"]
    satirlar = t.sar(metin, 150, 10.5)[:4]
    gen = max([t._olc(x_, __import__("etre2.gorsel.pui", fromlist=["F"]).F(10.5)) for x_ in satirlar] + [40]) + 14
    yuk = 14 * len(satirlar) + 8 + (13 if ad else 0)
    bx = x - gen / 2 + yon * (gen / 2 - 14)
    bx = max(4, min(t.w - gen - 4, bx))
    by = y - yuk - 9
    t.d.rounded_rectangle([bx + 2, by + 2, bx + gen + 2, by + yuk + 2], radius=4, fill=(0, 0, 0, 70))
    t.d.rounded_rectangle([bx, by, bx + gen, by + yuk], radius=4, fill=C["yuzey"], outline=kenar, width=1)
    t.d.polygon([(x - 4, by + yuk - 1), (x + 4, by + yuk - 1), (x, y - 2)], fill=C["yuzey"])
    t.d.line([(x - 4, by + yuk), (x, y - 2), (x + 4, by + yuk)], fill=kenar, width=1)
    yy = by + 4
    if ad:
        t.yazi(bx + 7, yy, ad, 9.5, kenar, kalin=True)
        yy += 13
    for sat in satirlar:
        t.yazi(bx + 7, yy, sat, 10.5, C["metin"])
        yy += 14


def _bitisik(p: dict, x: int, y: int) -> tuple[float, float, str, bool] | None:
    """(x, y) koltuğunun yanında yürünebilir bir karo + oraya bakış (poz yönü, ayna)."""
    dolu = {tuple(k["koltuk"][:2]) for k in p["personel"]} | {tuple(k[:2]) for v in p["koltuk"].values() for k in v}
    for dx, dy in ((1, 0), (-1, 0), (0, -1), (1, -1), (-1, -1), (0, 1), (1, 1), (-1, 1), (2, 0), (-2, 0)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < W and 0 <= ny < H and p["yurur"][ny][nx] and (nx, ny) not in dolu:
            ddx, ddy = x - nx, y - ny
            if abs(ddx) >= abs(ddy):
                yon, ayna = ("arka", False) if ddx < 0 else ("on", True)
            else:
                yon, ayna = ("on", False) if ddy > 0 else ("arka", True)
            return nx + 0.5, ny + 0.5, yon, ayna
    return None


def _kirpik_resim(m, im, merkez, w=560, h=330, baslik="", alt=""):
    from .kart import tarih
    from .pui import Tuval, baslik_seridi
    cx, cy = merkez
    x0, y0 = int(max(0, min(GEN - w, cx - w / 2))), int(max(0, min(YUK - h, cy - h / 2 - 30)))
    kes = im.crop((x0, y0, x0 + w, y0 + h))
    gen = kes.width + 20
    t = Tuval(gen, kes.height + 60)
    y = baslik_seridi(t, baslik, alt or tarih())
    t.kutu(8, y + 8, kes.width + 4, kes.height + 4)
    ox, oy = 10, y + 10
    t.yapistir(kes, (ox, oy))
    return t, (lambda u, v, z=0: (_Pz(u, v, z)[0] - x0 + ox, _Pz(u, v, z)[1] - y0 + oy)), y + kes.height + 20


def flort_resmi(m, kod: str, satir_p: str, satir_k: str) -> bytes | None:
    """Patron bir kadının masasının yanında; ikisinin de balonu (Telegram flört anı)."""
    o = _yukle()
    p = o["plan"]
    hedef = next((k for k in p["personel"] if k["kod"] == kod), None)
    if not hedef:
        return None
    kx, ky = hedef["koltuk"][:2]
    yan = _bitisik(p, kx, ky)
    if not yan:
        return None
    im = sahne(patron=(yan[0], yan[1], f"{yan[2]}_dur", yan[3]), etiket=False)
    t, ek, son = _kirpik_resim(m, im, _Pz(kx + 0.5, ky + 0.5), baslik=f"Patron · {hedef['ad']}")
    bx, by = ek(yan[0], yan[1], 56)
    hx_, hy_ = ek(kx + 0.5, ky + 0.5, 50 if hedef.get("yon") else 50)
    sol_ilk = bx <= hx_
    balon(t, bx, by, satir_p, ad="Etre", yon=-1 if sol_ilk else 1)
    balon(t, hx_, hy_, satir_k, ad=hedef["ad"], kenar=hx("B0306A"), yon=1 if sol_ilk else -1)
    return t.bitir(son)


def kapi_resmi(m, kod: str, satir_p: str, satir_k: str, giris: bool) -> bytes | None:
    """Patron ve çifti lobi kapısında: sabah içeri girerken (yüzleri içeri), akşam çıkarken (yüzleri dışarı)."""
    o = _yukle()
    p = o["plan"]
    hedef = next((k for k in p["personel"] if k["kod"] == kod), None)
    if not hedef:
        return None
    poz, ayna = ("arka", True) if giris else ("on", False)
    gx, gy = p["noktalar"]["cikis"]
    pu, pv, ku, kv = gx + 0.1, gy + 0.3, gx + 1.1, gy + 0.5
    im = sahne(saat=9 if giris else 18, patron=(pu, pv, f"{poz}_dur", ayna),
               ekstra=[(f"k_{kod}_{poz}_dur", ku, kv, ayna)], gizle={kod}, etiket=False)
    t, ek, son = _kirpik_resim(m, im, _Pz(gx + 0.6, gy), baslik="Günaydın ofis" if giris else "İyi akşamlar ofis")
    bx, by = ek(pu, pv, 56)
    hx_, hy_ = ek(ku, kv, 56)
    balon(t, bx, by, satir_p, ad="Etre", yon=-1)
    balon(t, hx_, hy_, satir_k, ad=hedef["ad"], kenar=hx("B0306A"), yon=1)
    return t.bitir(son)


def oda_resmi(m, oda: str | None, kod: str | None = None, olcek: int = 2, balonlar: int = 0) -> bytes | None:''')
degistir('''    t.yapistir(im, ((gen - im.width) // 2, y + 10))
    return t.bitir(y + im.height + 20)''', '''    t.yapistir(im, ((gen - im.width) // 2, y + 10))
    if balonlar and not rr:                                     # bütün ofis: kadınlar patrona laf atar
        import random as _r
        from ..sozler.flort import KADIN_SOZ
        kadin = {k["kod"]: k for k in o["plan"]["personel"] if k["gorunum"].get("kadin")}
        aday = [k for k in _SON_KISI if k[0] in kadin]
        ox, oy = (gen - im.width) // 2, y + 10
        for i, (kd, u, v) in enumerate(_r.sample(aday, min(balonlar, len(aday)))):
            x, yy = _Pz(u, v, 50)
            balon(t, x + ox, yy + oy, _r.choice(KADIN_SOZ), ad=f"{kadin[kd]['ad']} → Patron", kenar=hx("B0306A"),
                  yon=(-1, 1, 0)[i % 3])
    return t.bitir(y + im.height + 20)''')
P.write_text(s, encoding="utf-8")
print("flört sahneleri tamam")
