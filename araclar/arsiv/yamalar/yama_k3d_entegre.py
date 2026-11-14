"""21 Eki: 3D karakter motoru ofise ve yakın çekimlere bağlanır.
- izo.insan -> karakter3d.sprite (S=1, önbellekli); eski kutu karakter insan_kutu olarak kalır (yedek).
- sahne(olcek=2, kirp=...) : yakın çekim — kırpılan bölgede mobilya/zemin 2× büyütülür, insanlar 2× 3D çizilir,
  derinlik sırası korunur (masanın arkasındaki kişi doğru görünür). flort_resmi / kapi_resmi bunu kullanır."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")


def degistir(eski, yeni):
    global s
    assert eski in s, f"bulunamadı: {eski[:80]}"
    s = s.replace(eski, yeni, 1)


# ---- insan -> 3D (eski kutu karakter yedek)
degistir("def insan(k: dict, gorus: str, poz: str, kare: int) -> S:",
         '''def insan(k: dict, gorus: str, poz: str, kare: int) -> S:
    """Karakter sprite'ı: 3D motor (karakter3d, önbellekli). Hata olursa kutu karakter."""
    try:
        from .karakter3d import sprite
        im, (ax, ay) = sprite(k, gorus, poz, kare, 1)
        out = S(im.width, im.height, int(round(ax)), int(round(ay)))
        out.im = im
        return out
    except Exception:  # noqa: BLE001
        return insan_kutu(k, gorus, poz, kare)


def insan_kutu(k: dict, gorus: str, poz: str, kare: int) -> S:''')

# ---- karakter görünümü: sprite anahtarından (k_<kod>_<gorus>_<poz><kare>)
degistir('''_SON_KISI: list[tuple] = []          # son sahnede çizilen personel: (kod, u, v)''', '''_SON_KISI: list[tuple] = []          # son sahnede çizilen personel: (kod, u, v)


def _gorunum_bul(kod: str) -> dict | None:
    """Sprite kodu -> görünüm (personel kodu ya da 'ts7' / 'tk3' trader)."""
    if kod[:2] in ("ts", "tk") and kod[2:].isdigit():
        return trader_gorunum("spot" if kod[1] == "s" else "kaldirac", int(kod[2:]))
    return next((p["gorunum"] for p in _personel() if p["kod"] == kod), None)


def _kare_coz(sp: str):
    """'k_patron_on_otur0' -> ('patron', 'on', 'otur', 0)."""
    govde = sp[2:]
    for gor in ("_on_", "_arka_"):
        if gor in govde:
            kod, kalan = govde.split(gor, 1)
            poz = kalan.rstrip("0123456789")
            kare = int(kalan[len(poz):] or 0)
            return kod, gor.strip("_"), poz, kare
    return None''')

degistir('''          patron: tuple | None = None, ekstra: list | None = None, gizle: set | None = None) -> Image.Image:''',
         '''          patron: tuple | None = None, ekstra: list | None = None, gizle: set | None = None,
          olcek: int = 1, kirp: tuple | None = None) -> Image.Image:''')
# çizim döngüsü: olcek=2 ise kırpılan bölge 2× (mobilya büyütülür, insanlar 3D S=2)
degistir('''    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):
        x, y, w, h, ax, ay = yer[sp]
        par = at.crop((x, y, x + w, y + h))
        if ayna:
            par = ImageOps.mirror(par)
            ax = w - ax
        sx, sy = _Pz(u, vv)
        im.alpha_composite(par, (sx - ax, sy - ay))''', '''    if olcek > 1:
        return _sahne_buyuk(im, p, yer, at, kisiler, v, olcek, kirp or (0, 0, GEN, YUK))
    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):
        x, y, w, h, ax, ay = yer[sp]
        par = at.crop((x, y, x + w, y + h))
        if ayna:
            par = ImageOps.mirror(par)
            ax = w - ax
        sx, sy = _Pz(u, vv)
        im.alpha_composite(par, (sx - ax, sy - ay))''')
degistir('''def balon(t, x: float, y: float, metin: str''', r'''def _sahne_buyuk(taban: Image.Image, p: dict, yer: dict, at: Image.Image, kisiler: list, vakit: str, S: int,
                 kirp: tuple) -> Image.Image:
    """Yakın çekim: kirp (x0, y0, x1, y1; 1× px) bölgesi S kat. Zemin/mobilya en-yakın-komşu büyütülür,
    insanlar 3D motorla S ölçeğinde çizilir (derinlik sırası 1× sahneyle aynı)."""
    from .karakter3d import sprite
    x0, y0, x1, y1 = [int(round(c)) for c in kirp]
    im = taban.crop((x0, y0, x1, y1)).resize(((x1 - x0) * S, (y1 - y0) * S), Image.NEAREST)
    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):
        sx, sy = _Pz(u, vv)
        x, y, w, h, ax, ay = yer[sp]
        if sx - ax > x1 + 40 or sx - ax + w < x0 - 40 or sy - ay > y1 + 60 or sy < y0 - 10:
            continue
        kc = _kare_coz(sp) if sp.startswith("k_") else None
        g = _gorunum_bul(kc[0]) if kc else None
        if kc and g:
            par, (bx, by) = sprite(g, kc[1], kc[2], kc[3], S)
            if ayna:
                par = ImageOps.mirror(par)
                bx = par.width - bx
            im.alpha_composite(par, (int(round((sx - x0) * S - bx)), int(round((sy - y0) * S - by))))
            continue
        par = at.crop((x, y, x + w, y + h))
        if ayna:
            par = ImageOps.mirror(par)
            ax = w - ax
        par = par.resize((w * S, h * S), Image.NEAREST)
        im.alpha_composite(par, ((sx - ax - x0) * S, (sy - ay - y0) * S))
    if vakit != "gunduz":
        im.alpha_composite(Image.new("RGBA", im.size, (40, 30, 110, 30) if vakit == "aksam" else (10, 16, 60, 80)))
    return im


def balon(t, x: float, y: float, metin: str''')

# yakın çekim kırpması: 2× sahne doğrudan Tuval'in son çözünürlüğüne (OLCEK=2) yapıştırılır
degistir('''def _kirpik_resim(m, im, merkez, w=560, h=330, baslik="", alt=""):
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
    t.yapistir(kes, (ox, oy))''', '''def _kirp_kutu(merkez, w=420, h=250):
    cx, cy = merkez
    x0, y0 = int(max(0, min(GEN - w, cx - w / 2))), int(max(0, min(YUK - h, cy - h / 2 - 30)))
    return x0, y0, x0 + w, y0 + h


def _kirpik_resim(m, im, merkez, w=420, h=250, baslik="", alt=""):
    """im: _kirp_kutu bölgesinin 2× yakın çekimi (sahne(olcek=2, kirp=...))."""
    from .kart import tarih
    from .pui import OLCEK, Tuval, baslik_seridi
    x0, y0, x1, y1 = _kirp_kutu(merkez, w, h)
    gen = w + 20
    t = Tuval(gen, h + 60)
    y = baslik_seridi(t, baslik, alt or tarih())
    t.kutu(8, y + 8, w + 4, h + 4)
    ox, oy = 10, y + 10
    buyuk = im if im.width == w * OLCEK else im.resize((w * OLCEK, h * OLCEK), Image.NEAREST)
    t.im.paste(buyuk.convert("RGB"), (ox * OLCEK, oy * OLCEK))''')
degistir('''    return t, (lambda u, v, z=0: (_Pz(u, v, z)[0] - x0 + ox, _Pz(u, v, z)[1] - y0 + oy)), y + kes.height + 20''',
         '''    return t, (lambda u, v, z=0: (_Pz(u, v, z)[0] - x0 + ox, _Pz(u, v, z)[1] - y0 + oy)), y + h + 20''')
degistir('''    im = sahne(patron=(yan[0], yan[1], f"{yan[2]}_dur", yan[3]), etiket=False)
    t, ek, son = _kirpik_resim(m, im, _Pz(kx + 0.5, ky + 0.5), baslik=f"Patron · {hedef['ad']}")''',
         '''    merkez = _Pz(kx + 0.5, ky + 0.5)
    im = sahne(patron=(yan[0], yan[1], f"{yan[2]}_dur", yan[3]), etiket=False, olcek=2, kirp=_kirp_kutu(merkez))
    t, ek, son = _kirpik_resim(m, im, merkez, baslik=f"Patron · {hedef['ad']}")''')
degistir('''    im = sahne(saat=9 if giris else 18, patron=(pu, pv, f"{poz}_dur", ayna),
               ekstra=[(f"k_{kod}_{poz}_dur", ku, kv, ayna)], gizle={kod}, etiket=False)
    t, ek, son = _kirpik_resim(m, im, _Pz(gx + 0.6, gy), baslik="Günaydın ofis" if giris else "İyi akşamlar ofis")''',
         '''    merkez = _Pz(gx + 0.6, gy)
    im = sahne(saat=9 if giris else 18, patron=(pu, pv, f"{poz}_dur", ayna),
               ekstra=[(f"k_{kod}_{poz}_dur", ku, kv, ayna)], gizle={kod}, etiket=False, olcek=2,
               kirp=_kirp_kutu(merkez))
    t, ek, son = _kirpik_resim(m, im, merkez, baslik="Günaydın ofis" if giris else "İyi akşamlar ofis")''')
# balon kafa yüksekliği: 3D karakter daha uzun (ayakta ~1,7 m = 34 px)
s = s.replace("    bx, by = ek(yan[0], yan[1], 56)", "    bx, by = ek(yan[0], yan[1], 44)", 1)
s = s.replace("    bx, by = ek(pu, pv, 56)\n    hx_, hy_ = ek(ku, kv, 56)", "    bx, by = ek(pu, pv, 44)\n    hx_, hy_ = ek(ku, kv, 44)", 1)
P.write_text(s, encoding="utf-8")
print("3D entegrasyon tamam")
