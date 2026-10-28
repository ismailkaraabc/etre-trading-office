"""21 Eki — MİMARİ YENİDEN TASARIM (kullanıcı: "cetvelle simetrik", "ekranlar bize bakıyor", "çevre gerçekçi değil").

Kat planı (54×34 karo, giriş ön cephede u=43):
  arka pencere duvarı boyunca farklı derinlikte kapalı odalar: makam (köşe, iki cephe pencere) · sekreterlik (makamın
  önü, iç kapı) · finans · haberleşme · denetim/sunucu (masif duvar) · arşiv (masif) · köşede kaldıraç trading masası;
  sol kanat: spot trading masası (ekran duvarına dönük sıralar) + spot trader açık ofisi (karşılıklı 4'lü masa grupları,
  dinlenme köşesi); orta çekirdek: cam laboratuvarlar, açık mutfak/kafe, ortak çalışma alanı, cam toplantı odaları,
  WC; sağ kanat: kaldıraç trader açık ofisi; ön cephede lobi + resepsiyon + depo. Koridorlar odalardan arta kalan alan.
Monitörler: masada kişi ekranına bakar; kişi bize dönükse monitörün ARKASI (koyu kasa) görünür, kişi sırtı bize dönükse
  ekranın ÖNÜ ve içeriği (mum, çizgi, ısı haritası, kod, tablo, haber) görünür. Duvar ekranları her biri farklı içerik.
Site: ön cephede giriş meydanı, yürüyüş yolu, aşağıda iki sıralı otopark (ağaçlı ayırıcı ve sıra sonu adaları, engelli
  park yeri, patronun Lamborghini'si girişe en yakın), en altta cadde + kaldırım ağaçları; bina çevresinde çit dibi
  bitkileri, arka bahçede doğal ağaç grupları, arka-sağda servis alanı (çöp konteyneri, klima üniteleri)."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")


def degistir(eski, yeni, sayi=1):
    global s
    assert eski in s, f"bulunamadı: {eski[:70]}"
    s = s.replace(eski, yeni, sayi)


def aralik(bas, son, yeni):
    """bas işaretinden son işaretine kadar (son hariç) değiştir."""
    global s
    a = s.index(bas)
    b = s.index(son, a + 1)
    s = s[:a] + yeni + s[b:]


# ======================================================================= monitör / masa / koltuk / ekran
aralik("def _monitor(s: S, u, v, sabah=True):", "def _pc(s: S, u, v, tur: str = \"tek\"):", r'''def _icerik(s: S, u0, u1, v, z0, z1, tur: str, k: int = 0):
    """Ekran yüzü (+gy yüzü, izleyiciye dönük) içeriği. tur: mum · cizgi · isi · kod · tablo · haber · sayi · dunya."""
    import random as _r
    r = _r.Random(hash((tur, k, round(u0, 2))) & 0xFFFF)
    yuz_sol(s, u0, u1, v, z0, z1, hx("0F1426"))
    w, h = u1 - u0, z1 - z0
    if tur == "mum":
        n = max(4, int(w / 0.09))
        z = z0 + h * 0.5
        for i in range(n):
            uu = u0 + w * (i + 0.5) / n
            dz = r.uniform(-0.18, 0.2) * h
            c = hx("2EE59D") if dz >= 0 else hx("FF5B6E")
            a, b = sorted((z, z + dz))
            yuz_sol(s, uu - w / n * 0.3, uu + w / n * 0.3, v, max(z0 + 1, a - 1), min(z1 - 1, b + 1), c)
            z = max(z0 + 2, min(z1 - 3, z + dz))
    elif tur == "cizgi":
        pts, z = [], z0 + h * 0.3
        for i in range(8):
            z = max(z0 + 1, min(z1 - 2, z + r.uniform(-0.12, 0.2) * h))
            pts.append((u0 + w * i / 7, z))
        for a, b in zip(pts, pts[1:]):
            s.cizgi((a[0], v, a[1]), (b[0], v, b[1]), hx("4FD1FF"))
        s.cizgi((u0, v, z0 + 1), (u1, v, z0 + 1), hx("2A3560"))
    elif tur == "isi":
        for i in range(4):
            for j in range(3):
                c = r.choice([hx("1F9D55"), hx("2EE59D"), hx("C0392B"), hx("FF5B6E"), hx("1F9D55")])
                yuz_sol(s, u0 + w * i / 4 + 0.01, u0 + w * (i + 1) / 4 - 0.01, v, z0 + h * j / 3 + 0.5,
                        z0 + h * (j + 1) / 3 - 0.5, c)
    elif tur == "kod":
        for j in range(5):
            zz = z1 - 2 - j * (h - 3) / 5
            ind = r.choice((0, 0.08, 0.16))
            uu = u0 + 0.03 + ind
            for c in r.sample([hx("C792EA"), hx("82AAFF"), hx("C3E88D"), hx("F78C6C"), hx("EEFFFF")], 2):
                du = r.uniform(0.06, 0.18) * w / 0.6
                s.cizgi((uu, v, zz), (min(u1 - 0.02, uu + du), v, zz), c)
                uu += du + 0.03
    elif tur == "tablo":
        yuz_sol(s, u0 + 0.02, u1 - 0.02, v, z0 + 1, z1 - 1, hx("EEF3F8"))
        for j in range(1, 4):
            s.cizgi((u0 + 0.02, v, z0 + h * j / 4), (u1 - 0.02, v, z0 + h * j / 4), hx("9DB3C8"))
        s.cizgi((u0 + w / 3, v, z0 + 1), (u0 + w / 3, v, z1 - 1), hx("9DB3C8"))
        yuz_sol(s, u0 + 0.02, u1 - 0.02, v, z1 - h / 4, z1 - 1, hx("2EB872"))
    elif tur == "haber":
        yuz_sol(s, u0, u1, v, z1 - h * 0.28, z1, hx("D63A2A"))
        for j in range(3):
            zz = z0 + 2 + j * h * 0.2
            s.cizgi((u0 + 0.04, v, zz), (u1 - 0.04 - r.uniform(0, w * 0.4), v, zz), hx("EEFFFF"))
    elif tur == "sayi":
        for j in range(3):
            zz = z0 + 2 + j * h * 0.3
            c = hx("2EE59D") if r.random() < 0.6 else hx("FF5B6E")
            s.cizgi((u0 + 0.05, v, zz), (u0 + w * 0.45, v, zz), hx("9DB3C8"))
            s.cizgi((u1 - w * 0.35, v, zz), (u1 - 0.05, v, zz), c)
    elif tur == "dunya":
        cx = (u0 + u1) / 2
        for j, ww in enumerate((0.3, 0.42, 0.3)):
            yuz_sol(s, cx - w * ww / 2, cx + w * ww / 2, v, z0 + h * (0.25 + j * 0.18), z0 + h * (0.4 + j * 0.18),
                    hx("2E7FD6"))
        for _ in range(4):
            uu, zz = r.uniform(cx - w * 0.15, cx + w * 0.15), r.uniform(z0 + h * 0.3, z0 + h * 0.75)
            s.cizgi((uu, v, zz), (uu + 0.04, v, zz + 1), hx("2EE59D"))


def _monitor(s: S, u, v, bize: bool = False, icerik: str = "mum", k: int = 0):
    """Masa üstü monitör. bize=False: kişi bize dönük -> monitörün ARKASI (koyu kasa) görünür;
    bize=True: kişi sırtı bize dönük -> ekranın önü ve içeriği görünür."""
    kasa_r = hx("3A3F55")
    kutu(s, u - 0.05, v - 0.04, u + 0.05, v + 0.04, 15, 19, hx("2A2E3E"), cizgi=False)
    kutu(s, u - 0.17, v - 0.12, u + 0.17, v + 0.06, 15, 16, hx("2A2E3E"), cizgi=False)
    kutu(s, u - 0.36, v - 0.03, u + 0.36, v + 0.05, 19, 32, kasa_r, ust=acik(kasa_r, 0.25))
    if bize:
        _icerik(s, u - 0.32, u + 0.32, v + 0.05, 20, 31, icerik, k)
    else:
        x, y = s.P(u, v + 0.05, 27)
        s.n(x, y, hx("8A93AE"))                                  # arkadaki logo


'''.replace("'''", "'''"))

aralik("def _pc(s: S, u, v, tur: str = \"tek\"):", "def masa(", r'''def _pc(s: S, u, v, tur: str = "tek", bize: bool = False, icerik: str = "mum"):
    """Masa üstü bilgisayar türleri (u, v = ana ekranın ayak merkezi)."""
    if tur == "tek":
        return _monitor(s, u, v, bize, icerik)
    if tur == "cift":
        _monitor(s, u - 0.05, v, bize, icerik)
        _monitor(s, u + 0.72, v, bize, {"mum": "cizgi", "cizgi": "isi"}.get(icerik, "mum"), 1)
        return
    if tur == "uc":                                          # trading: üç monitör
        for i, ic in enumerate((icerik, {"mum": "isi", "cizgi": "mum"}.get(icerik, "cizgi"), "sayi")):
            _monitor(s, u - 0.1 + i * 0.66, v, bize, ic, i)
        return
    if tur == "laptop":
        kutu(s, u - 0.25, v - 0.1, u + 0.25, v + 0.25, 15, 16, K["metal"], cizgi=False)
        kutu(s, u - 0.25, v - 0.12, u + 0.25, v - 0.06, 16, 24, acik(K["metal"], 0.2), ust=acik(K["metal"], 0.5))
        if bize:
            _icerik(s, u - 0.22, u + 0.22, v - 0.06, 17, 23, icerik)
        return
    if tur == "imac":
        kutu(s, u - 0.04, v - 0.03, u + 0.04, v + 0.03, 15, 18, hx("D9DDE6"), cizgi=False)
        kutu(s, u - 0.4, v - 0.02, u + 0.4, v + 0.03, 18, 34, hx("F4F5F8"), ust=hx("FFFFFF"))
        if bize:
            _icerik(s, u - 0.36, u + 0.36, v + 0.03, 22, 33, icerik)
        return
    if tur == "genis":
        kutu(s, u + 0.1, v - 0.04, u + 0.2, v + 0.04, 15, 19, hx("2A2E3E"), cizgi=False)
        kutu(s, u - 0.35, v - 0.03, u + 0.75, v + 0.05, 19, 29, hx("2B2F3E"), ust=acik(hx("2B2F3E"), 0.35))
        if bize:
            _icerik(s, u - 0.32, u + 0.72, v + 0.05, 20, 28, icerik)
        return
    _monitor(s, u, v, bize, icerik)


''')

degistir('''def masa(renk=None, ust=None, monitor=True, susler=0, pc="tek") -> S:''',
         '''def masa(renk=None, ust=None, monitor=True, susler=0, pc="tek", karsi=False, icerik="mum") -> S:
    """karsi=False: kişi masanın −gy tarafında oturur, bize bakar (monitör arkası görünür).
    karsi=True: kişi +gy tarafında oturur, sırtı bize dönük (monitör önü + içerik görünür)."""''')
degistir('''    if monitor:
        _pc(s, 0.42, 0.5, pc)''', '''    if monitor:
        _pc(s, 0.42, 0.28 if karsi else 0.5, pc, bize=karsi, icerik=icerik)''')
degistir('''    kutu(s, 0.75, 0.12, 1.3, 0.3, 15, 16, K["koyu"], cizgi=False)          # klavye (kişinin önünde)''',
         '''    if karsi:
        kutu(s, 0.3, 0.68, 0.85, 0.84, 15, 16, K["koyu"], cizgi=False)      # klavye (+gy kenarında, kişinin önünde)
    else:
        kutu(s, 0.75, 0.12, 1.3, 0.3, 15, 16, K["koyu"], cizgi=False)      # klavye (kişinin önünde)''')

degistir('''def koltuk(renk=None, deri=False, tip: str = "ofis") -> S:''',
         '''def koltuk(renk=None, deri=False, tip: str = "ofis", ters: bool = False) -> S:''')
degistir('''    else:
        yuk = 26 if deri else 22
        kutu(s, 0.2, 0.16, 0.8, 0.3, 10, yuk, koyu(renk, 0.95))              # sırt (−gy tarafı)''',
         '''    elif ters:                                                               # sırt +gy tarafında, alçak
        kutu(s, 0.2, 0.7, 0.8, 0.84, 10, 20 if deri else 18, koyu(renk, 0.95))
    else:
        yuk = 26 if deri else 22
        kutu(s, 0.2, 0.16, 0.8, 0.3, 10, yuk, koyu(renk, 0.95))              # sırt (−gy tarafı)''')

degistir('''def ekran(renk=None, kare=0) -> S:
    renk = renk or K["yesil"]''', '''def ekran(renk=None, kare=0, icerik: str | None = None) -> S:
    """Ayaklı büyük ekran (2 karo). icerik verilirse o içerik (her ekran farklı), yoksa renkli mum grafiği."""
    renk = renk or K["yesil"]
    if icerik:
        s = nesne_tuvali(2, 1, 50)
        kutu(s, 0.9, 0.42, 1.1, 0.58, 0, 16, K["koyu"], cizgi=False)
        kutu(s, 0.5, 0.3, 1.5, 0.7, 0, 2, K["koyu"], cizgi=False)
        kutu(s, 0.05, 0.44, 1.95, 0.56, 16, 46, hx("1E2340"))
        _icerik(s, 0.12, 1.88, 0.56, 18, 44, icerik, kare)
        return s''')

# ---- yeni mobilya: karşılıklı masalar, ters koltuklar, ekran içerikleri, masif iç duvar, lobi logo panosu
degistir('''SPOT_MASALAR = ["masa_cift",''', r'''def logo_pano() -> S:
    s = nesne_tuvali(2, 1, 46)
    kutu(s, 0.05, 0.4, 1.95, 0.6, 0, 40, hx("2B2440"), ust=hx("3A3157"))
    from .pfont import ciz
    x, y = s.P(0.35, 0.6, 30)
    ciz(s.d, x, y - 4, "ETRE", K["altin"], olcek=1)
    return s


def iki_duvar(yon: str) -> S:
    """Masif iç duvar (sunucu, arşiv, WC, depo): alçak kesit (içi görünsün), krem sıva + süpürgelik."""
    s = nesne_tuvali(1, 1, 36)
    t = 0.09
    if yon == "y":
        kutu(s, 0, -t, 1, t, 0, 26, K["duvar_a"], ust=K["duvar_kapak"])
        yuz_sol(s, 0, 1, t, 0, 3, K["supurge"])
    else:
        kutu(s, -t, 0, t, 1, 0, 26, K["duvar_b"], ust=K["duvar_kapak"])
        yuz_sag(s, t, 0, 1, 0, 3, koyu(K["supurge"], 0.88))
    return s


def bisiklet_park() -> S:
    s = nesne_tuvali(2, 1, 16)
    for i in range(5):
        x, y = s.P(0.2 + i * 0.4, 0.5, 0)
        s.d.arc([x - 4, y - 12, x + 4, y - 2], 180, 360, fill=K["metal"])
    return s


def konteyner(renk=None) -> S:
    s = nesne_tuvali(2, 1, 22)
    renk = renk or hx("2E7D4F")
    kutu(s, 0.1, 0.15, 1.9, 0.85, 1, 13, renk, ust=koyu(renk, 0.8))
    for u in (0.3, 1.7):
        x, y = s.P(u, 0.85, 1)
        s.d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=hx("1E1E24"))
    return s


def klima() -> S:
    s = nesne_tuvali(1, 1, 18)
    kutu(s, 0.1, 0.1, 0.9, 0.9, 0, 12, hx("C9CED9"), ust=hx("E4E8EF"))
    cx, cy = s.P(0.5, 0.5, 12)
    s.d.ellipse([cx - 5, cy - 3, cx + 5, cy + 3], fill=hx("8F97A8"))
    s.d.line([cx - 4, cy, cx + 4, cy], fill=hx("5A6070"))
    return s


def tabela_anit() -> S:
    """Giriş yolundaki alçak şirket tabelası (ETRE)."""
    s = nesne_tuvali(2, 1, 26)
    kutu(s, 0.1, 0.35, 1.9, 0.65, 0, 4, hx("8F97A8"), ust=hx("B5BCCB"))
    kutu(s, 0.2, 0.4, 1.8, 0.6, 4, 18, hx("2B2440"), ust=hx("3A3157"))
    from .pfont import ciz
    x, y = s.P(0.5, 0.6, 14)
    ciz(s.d, x, y - 3, "ETRE", K["altin"], olcek=1)
    return s


SPOT_MASALAR = ["masa_cift",''')

degistir('''KAL_KOLTUK = ["koltuk_deri", "koltuk_file", "koltuk_mor", "koltuk_file_gri", "koltuk_oyun_mor", "koltuk_deri"]''',
         '''KAL_KOLTUK = ["koltuk_deri", "koltuk_file", "koltuk_mor", "koltuk_file_gri", "koltuk_oyun_mor", "koltuk_deri"]
# 21 Eki mimari: karşılıklı (sırtı bize dönük) masalar ekran içeriğiyle, ters koltuklar, içerikli ekranlar
for _ic in ("mum", "cizgi", "isi", "kod", "tablo", "haber"):
    MOBILYA[f"masa_k_{_ic}"] = (lambda ic: lambda: masa(susler=2, karsi=True, icerik=ic, pc="cift" if ic in ("mum", "isi") else "tek"))(_ic)
    MOBILYA[f"masa_kb_{_ic}"] = (lambda ic: lambda: masa(K["beyaz_y"], K["beyaz"], susler=1, karsi=True, icerik=ic,
                                                         pc="genis" if ic == "cizgi" else "tek"))(_ic)
    TABAN[f"masa_k_{_ic}"] = TABAN[f"masa_kb_{_ic}"] = (2, 1)
for _i, _ic in enumerate(("mum", "cizgi", "isi")):
    MOBILYA[f"masa_trade{_i + 1}"] = (lambda ic: lambda: masa(hx("3A3F55"), hx("4A5068"), susler=0, karsi=True, icerik=ic, pc="uc"))(_ic)
    TABAN[f"masa_trade{_i + 1}"] = (2, 1)
for _ad, _r, _tip, _deri in (("koltuk_t_mavi", "mavi", "ofis", False), ("koltuk_t_mor", "mor", "ofis", False),
                             ("koltuk_t_file", "koyu", "file", False), ("koltuk_t_yesil", "yesil", "ofis", False),
                             ("koltuk_t_deri", "deri", "ofis", True), ("koltuk_t_gri", "gri_k", "ofis", False)):
    MOBILYA[_ad] = (lambda r, t, d: lambda: koltuk(K[r], deri=d, tip="ofis" if t == "file" else t, ters=True))(_r, _tip, _deri)
    ENGELSIZ.add(_ad)
for _ic in ("mum", "cizgi", "isi", "sayi", "dunya", "haber"):
    MOBILYA[f"ekran_{_ic}"] = (lambda ic: lambda: ekran(kare=0, icerik=ic))(_ic)
    MOBILYA[f"ekran_{_ic}_2"] = (lambda ic: lambda: ekran(kare=1, icerik=ic))(_ic)
    TABAN[f"ekran_{_ic}"] = (2, 1)
    ANIM[f"ekran_{_ic}"] = f"ekran_{_ic}_2"
MOBILYA.update({"logo_pano": logo_pano, "tabure": MOBILYA["tabure"]})
TABAN["logo_pano"] = (2, 1)''')

# ======================================================================= karşıdan oturma karesi
degistir('''KARELER = [("on", "dur", 0), ("on", "yuru", 0), ("on", "yuru", 1), ("on", "yuru", 2), ("on", "yuru", 3),
           ("on", "otur", 0), ("on", "otur", 1), ("on", "el", 0), ("on", "tasi", 0),''',
         '''KARELER = [("on", "dur", 0), ("on", "yuru", 0), ("on", "yuru", 1), ("on", "yuru", 2), ("on", "yuru", 3),
           ("on", "otur", 0), ("on", "otur", 1), ("on", "el", 0), ("on", "tasi", 0), ("arka", "otur", 0), ("arka", "otur", 1),''')

# ======================================================================= kat planı
aralik("# kod, ad, x0, y0, x1, y1 (dahil), zemin, kapı", "ZEMIN = {", r'''# kod, ad, x0, y0, x1, y1 (dahil), zemin — kodlu odalar (tıklanır, sayfası var). Koridor = odalardan arta kalan alan.
ODALAR = [
    ("makam", "Makam", 0, 0, 9, 8, "parke_koyu"),
    ("sekreterlik", "Sekreterlik", 10, 0, 15, 5, "lav"),
    ("finans", "Finans · Cüzdanlar", 16, 0, 23, 6, "nane"),
    ("haberlesme", "Haberleşme", 24, 0, 30, 5, "turkuaz"),
    ("denetim", "Denetim · Sunucu", 31, 0, 36, 7, "gri"),
    ("arsiv", "Arşiv", 37, 0, 41, 4, "parke"),
    ("kaldirac_masa", "Kaldıraç Masası", 42, 0, 53, 9, "mor_hali"),
    ("spot_masa", "Spot Masası", 0, 10, 11, 17, "mavi_hali"),
    ("lab_spot", "Spot Lab", 14, 10, 20, 18, "beyaz"),
    ("lab_kaldirac", "Kaldıraç Lab", 31, 10, 37, 17, "beyaz"),
    ("spot_oda", "Spot Trader Odası", 0, 20, 17, 33, "halifleks"),
    ("kaldirac_oda", "Kaldıraç Trader Odası", 41, 12, 53, 24, "lila"),
    ("koridor", "Lobi · Resepsiyon", 36, 26, 49, 33, "tas"),
]
# kodsuz mekânlar (yalnız zemin ve duvar)
EK_MEKAN = [
    ("mutfak", "Mutfak · Kafe", 22, 10, 29, 17, "parke"),
    ("toplanti1", "Toplantı", 20, 27, 27, 33, "lav"),
    ("toplanti2", "Odak odası", 28, 28, 31, 31, "lav"),
    ("wc", "WC", 32, 29, 35, 33, "gri"),
    ("depo", "Depo · Posta", 50, 26, 53, 33, "gri"),
]
DUVAR_TUR = {"makam": "cam", "sekreterlik": "cam", "finans": "cam", "haberlesme": "cam", "denetim": "duvar", "arsiv": "duvar",
             "lab_spot": "cam", "lab_kaldirac": "cam", "toplanti1": "cam", "toplanti2": "cam", "wc": "duvar", "depo": "duvar"}
# kapılar: (karo x, karo y, yön) — odanın içindeki karo ve dışarı açılan yön (u+, u-, v+, v-)
KAPILAR = {"makam": [(8, 8, "v+"), (9, 2, "u+")], "sekreterlik": [(13, 5, "v+")], "finans": [(20, 6, "v+")],
           "haberlesme": [(27, 5, "v+")], "denetim": [(33, 7, "v+")], "arsiv": [(39, 4, "v+")],
           "lab_spot": [(14, 15, "u-"), (17, 18, "v+")], "lab_kaldirac": [(34, 17, "v+"), (37, 13, "u+")],
           "toplanti1": [(20, 29, "u-"), (24, 27, "v-")], "toplanti2": [(29, 28, "v-")], "wc": [(33, 29, "v-")],
           "depo": [(50, 29, "u-")]}
GIRIS = (43, 33)                     # ön cephe giriş kapısı (lobi)
# trader odalarında karşılıklı 4'lü masa grupları (sol üst karo); her grup: 2 kişi bize dönük, 2 kişi sırtı bize dönük
SPOT_GRUP = [(1, 21), (6, 21), (11, 22), (2, 27), (8, 28)]
KAL_GRUP = [(42, 13), (47, 14), (42, 19), (48, 20)]
''')

degistir('''ZEMIN = {   # dolgu, ızgara çizgisi''', '''ZEMIN = {   # dolgu, ızgara çizgisi
    "koridor": (hx("E7E3D8"), hx("D8D3C5")), "tas": (hx("EEE9DE"), hx("DAD3C4")), "halifleks": (hx("CFE3D9"), hx("BCD6C9")),''')

aralik("def koltuklar() -> dict[str, list]:", "def _personel() -> list[dict]:", r'''def _grup_koltuk(x, y) -> list[list]:
    """4'lü grup koltukları: [x, y, yön] — iki kişi bize dönük ('on'), iki kişi sırtı bize dönük ('arka')."""
    return [[x, y, "on"], [x + 2, y, "on"], [x, y + 3, "arka"], [x + 2, y + 3, "arka"]]


def koltuklar() -> dict[str, list]:
    """Trader odaları: karşılıklı masa gruplarındaki koltuklar (oda tavanı 10 + yedek)."""
    out = {}
    for oda, gruplar in (("spot_oda", SPOT_GRUP), ("kaldirac_oda", KAL_GRUP)):
        out[oda] = [k for g in gruplar for k in _grup_koltuk(*g)][:12]
    return out


''')

aralik("def _personel() -> list[dict]:", "AYAKTA = {", r'''def _personel() -> list[dict]:
    """kod, ad, unvan, oda, koltuk (gx, gy), yon ('on' bize dönük · 'arka' sırtı bize dönük), vardiya, görünüm."""
    P = []

    def ek(kod, ad, unvan, oda, kx, ky, vardiya, yon="on", **g):
        P.append({"kod": kod, "ad": ad, "unvan": unvan, "oda": oda, "koltuk": [kx, ky], "yon": yon, "vardiya": vardiya,
                  "gorunum": g})
    ek("patron", "Etre", "Patron", "makam", 4, 2, "gunduz", ten="D9A27A", sac="1E1A18", sac_stil="yan",
       ust="20232B", ust2="E9EEF5", kravat="9B2335", alt="20232B", puro=True, beden="genis", desen="ceket", kolye=True)
    ek("sekreter", "Selin", "Sekreter", "sekreterlik", 12, 2, "gunduz", ten="F0C7A4", sac="E8C46A", sac_stil="uzun",
       ust="E2493B", alt="2A2F3A", etek=True, beden="ince", kupe=True, kolye=True)
    ek("finans", "Murat Bey", "Finans Müdürü", "finans", 17, 2, "gunduz", ten="D8A47F", sac="6B6B6B", sac_stil="kel",
       ust="5D6470", ust2="E9EEF5", kravat="2D3F66", alt="3A3F4A", gozluk=True, biyik=True, beden="genis", desen="yelek",
       boy="kisa")
    ek("risk", "Volkan", "Risk Müdürü", "finans", 21, 2, "gunduz", ten="C68E66", sac="2A1F1A", sac_stil="kisa",
       ust="22324F", ust2="E9EEF5", alt="22324F", sakal=True, boy="uzun", desen="ceket")
    ek("finans_memur", "Ayşe", "Muhasebe", "finans", 18, 5, "gunduz", "arka", ten="E7B892", sac="4A2C1E", sac_stil="topuz",
       ust="2EB872", alt="2A2F3A", gozluk=True, etek=True)
    ek("denetci", "Hakan Bey", "Denetçi", "denetim", 34, 3, "gunduz", ten="CF9A72", sac="3A2A22", sac_stil="kisa",
       ust="8A5A35", ust2="E9EEF5", alt="4A3A2E", biyik=True, gozluk=True, desen="ceket", sapka=True)
    ek("bilgi_islem", "Tolga", "Bilgi İşlem", "denetim", 31, 5, "aksam", "arka", ten="E2B08A", sac="1E1A18",
       sac_stil="kivircik", ust="2B2F36", alt="2A3550", kulaklik=True, desen="kapsonlu", ust2="F59A3B", beden="ince")
    ek("haberci", "Ece", "Haber Şefi", "haberlesme", 25, 3, "gunduz", "arka", ten="EBBE98", sac="7A3B22",
       sac_stil="dalgali", ust="1FB8B2", alt="2A2F3A", etek=True)
    ek("muhabir1", "Arda", "Muhabir", "haberlesme", 28, 3, "gunduz", "arka", ten="D49F78", sac="2A1F1A", sac_stil="kep",
       ust="F59A3B", alt="34405A", desen="logo", ust2="FFFFFF")
    ek("muhabir2", "Derya", "Muhabir", "haberlesme", 24, 4, "aksam", ten="F0C7A4", sac="1E1A18", sac_stil="at_kuyrugu",
       ust="7B5CE0", alt="2A2F3A")
    ek("arsivci", "Kemal Usta", "Arşivci", "arsiv", 39, 2, "gunduz", ten="D9A27A", sac="C9C9C9", sac_stil="kisa",
       ust="9A6A40", ust2="E9EEF5", alt="4A3F35", gozluk=True, desen="yelek", boy="kisa", beden="genis")
    ek("gozcu", "Nuriye Teyze", "Gözcü", "koridor", 40, 28, "gunduz", ten="E2AE88", sac="B4507A", sac_stil="basortu",
       ust="C04A6A", alt="4A3A4F", etek=True)
    ek("resepsiyon", "Melis", "Resepsiyon", "koridor", 43, 27, "gunduz", ten="F0C7A4", sac="2A1F1A", sac_stil="uzun",
       ust="3B6CE6", alt="2A2F3A", etek=True)
    ek("cayci", "Hasan Usta", "Çaycı", "koridor", 24, 12, "gunduz", ten="C68E66", sac="4A4A4A", sac_stil="kisa",
       ust="FAFBFF", ust2="B33A3A", alt="2A2F3A", biyik=True, tepsi=True, beden="genis", desen="yelek")
    ek("temizlik", "Fadime Abla", "Temizlik", "koridor", 20, 9, "aksam", ten="E2AE88", sac="3A7BD5", sac_stil="basortu",
       ust="3F8FD5", alt="34405A", paspas=True, etek=True)
    ek("guvenlik", "Rıza", "Güvenlik", "koridor", 45, 31, "gece", ten="B98060", sac="1E1A18", sac_stil="kisa",
       ust="1E2430", alt="1E2430", fener=True)
    ek("spot_masa", "Kaan", "Spot İşlem Şefi", "spot_masa", 1, 13, "gunduz", "arka", ten="E2B08A", sac="2A1F1A",
       sac_stil="kisa", ust="0E9F7E", alt="2A2F3A", kulaklik=True, desen="kapsonlu", boy="uzun")
    ek("spot_analist1", "Zeynep", "Spot Analist", "spot_masa", 4, 13, "gunduz", "arka", ten="F0C7A4", sac="5A2F1E",
       sac_stil="at_kuyrugu", ust="2CC6A8", alt="34405A", gozluk=True)
    ek("spot_aksam", "Burak", "Akşam İşlemcisi", "spot_masa", 2, 16, "aksam", "arka", ten="D49F78", sac="1E1A18",
       sac_stil="kep", ust="2B5F78", alt="2A2F3A", kulaklik=True)
    ek("spot_gece", "Sinan", "Gece Nöbetçisi", "spot_masa", 1, 13, "gece", "arka", ten="C68E66", sac="2A1F1A",
       sac_stil="kivircik", ust="27303D", alt="2A2F3A", kulaklik=True)
    ek("kaldirac_masa", "Deniz", "Kaldıraç İşlem Şefi", "kaldirac_masa", 43, 3, "gunduz", "arka", ten="EBBE98",
       sac="1E1A18", sac_stil="yan", ust="6C47DA", ust2="E9EEF5", alt="2A2F3A", desen="ceket", beden="genis")
    ek("kal_analist1", "Elif", "Kaldıraç Analist", "kaldirac_masa", 46, 3, "gunduz", "arka", ten="F0C7A4", sac="C98D2C",
       sac_stil="dalgali", ust="9B83E6", alt="34405A", etek=True)
    ek("kal_aksam", "Ozan", "Akşam İşlemcisi", "kaldirac_masa", 44, 6, "aksam", "arka", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="4A3F72", alt="2A2F3A", sakal=True)
    ek("kal_gece", "Ilgaz", "Gece Nöbetçisi", "kaldirac_masa", 43, 3, "gece", "arka", ten="E2B08A", sac="1E1A18",
       sac_stil="uzun", ust="2E2850", alt="2A2F3A", kulaklik=True)
    ek("lab_spot", "Dr. Aylin", "Spot Lab Müdürü", "lab_spot", 18, 11, "gunduz", ten="F0C7A4", sac="2A1F1A",
       sac_stil="at_kuyrugu", ust="FAFBFF", ust2="2CC6A8", alt="2A2F3A", gozluk=True)
    ek("lab_kaldirac", "Dr. Emre", "Kaldıraç Lab Müdürü", "lab_kaldirac", 35, 11, "gunduz", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="FAFBFF", ust2="8E7CF2", alt="2A2F3A", sakal=True)
    asist = [("lab_spot", 15, 13), ("lab_spot", 18, 14), ("lab_spot", 15, 16), ("lab_spot", 18, 17),
             ("lab_kaldirac", 32, 12), ("lab_kaldirac", 32, 15), ("lab_kaldirac", 35, 14), ("lab_kaldirac", 35, 16)]
    r = random.Random(42)
    for i, (oda, x, y) in enumerate(asist):
        ek(f"asistan{i+1}", r.choice(["Mert", "Ceren", "Bora", "Nil", "Onur", "Pelin", "Kerem", "İpek"]),
           "Lab Asistanı", oda, x, y, "aksam" if i % 4 == 3 else "gunduz",
           ten=r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66"]), sac=r.choice(["1E1A18", "4A2C1E", "7A3B22", "C98D2C"]),
           sac_stil=r.choice(["kisa", "uzun", "topuz", "yan", "kivircik"]), ust="FAFBFF",
           ust2="2CC6A8" if oda == "lab_spot" else "8E7CF2", alt="34405A", gozluk=r.random() < 0.4,
           beden=r.choice(["ince", "normal", "genis"]), boy=r.choice(["kisa", "normal", "uzun"]))
    return P


''')

aralik("def plan() -> dict:", "def _gecis(yurur, kenar) -> list[list[int]]:", r'''def plan() -> dict:
    nes: list[list] = []                         # [sprite, u0, v0, u1, v1, engel]

    def m(ad, x, y, engel=None):
        a, b = TABAN.get(ad, (1, 1))
        nes.append([ad, x, y, x + a, y + b, (ad not in ENGELSIZ) if engel is None else engel])

    def oturak(ad_masa, ad_koltuk, kx, ky):     # kişi (kx, ky) bize dönük, masa önünde (+gy)
        m(ad_koltuk, kx, ky)
        m(ad_masa, kx, ky + 1)

    def karsi(ad_masa, ad_koltuk, kx, ky):      # kişi (kx, ky) sırtı bize dönük, masa arkasında (−gy): ekranı görünür
        m(ad_koltuk, kx, ky)
        m(ad_masa, kx, ky - 1)

    def grup(x, y, masalar, karsilar, kol, kol_t, i):
        for j, dx in enumerate((0, 2)):
            oturak(masalar[(i * 2 + j) % len(masalar)], kol[(i + j) % len(kol)], x + dx, y)
            karsi(karsilar[(i * 2 + j) % len(karsilar)], kol_t[(i + j) % len(kol_t)], x + dx, y + 3)
    # ---- Makam (köşe ofis): kitaplıklar, kasa, patron masası + misafir koltukları, oturma köşesi
    m("kitaplik", 0, 0); m("kitaplik_2", 1, 0); m("kure", 6, 0); m("kasa", 7, 0); m("dolap", 8, 0); m("kupa", 9, 0)
    m("kitaplik_x", 0, 3); m("kitaplik_x", 0, 4)
    oturak("patron_masasi", "koltuk_deri", 4, 2)
    m("koltuk_t_deri", 4, 4); m("koltuk_t_deri", 5, 4)
    m("kanepe", 1, 6); m("sehpa", 1, 7); m("kanepe_tek", 3, 7); m("lamba", 0, 8)
    m("agac", 9, 7); m("bonsai", 7, 5); m("lamba", 9, 4)
    # ---- Sekreterlik
    m("dolap", 10, 0); m("dolap", 11, 0); m("kitaplik", 14, 0); m("yazici", 15, 2); m("bitki_2", 10, 5)
    oturak("masa_b", "koltuk", 12, 2)
    m("koltuk_kirmizi", 14, 5); m("koltuk_kirmizi", 15, 5)
    # ---- Finans
    m("dolap", 16, 0); m("tahta", 18, 0); m("kasa", 22, 0); m("kasa", 23, 0)
    oturak("masa_a", "koltuk_yesil", 17, 2)
    oturak("masa_c", "koltuk_yesil", 21, 2)
    karsi("masa_k_tablo", "koltuk_t_yesil", 18, 5)
    m("su", 16, 5); m("agac", 23, 5); m("bitki", 16, 6)
    # ---- Haberleşme: haber ekranları duvarda, ekip ekranlara dönük
    m("bitki_2", 24, 0); m("ekran_haber", 25, 0); m("ekran_dunya", 27, 0); m("anten", 30, 0)
    karsi("masa_k_haber", "koltuk_t_mavi", 25, 3)
    karsi("masa_k_kod", "koltuk_t_mavi", 28, 3)
    oturak("masa_laptop", "koltuk", 24, 4)
    m("kanepe_tek", 30, 4)
    # ---- Denetim · sunucu odası (masif duvar)
    for x in (31, 32, 33, 35, 36):
        m("sunucu", x, 0)
    oturak("masa_a", "koltuk", 34, 3)
    karsi("masa_k_kod", "koltuk_t_gri", 31, 5)
    m("dolap", 36, 6); m("yazici", 35, 7)
    # ---- Arşiv (masif duvar)
    for i, x in enumerate(range(37, 42)):
        m("kitaplik" if i % 2 else "kitaplik_2", x, 0)
    oturak("masa_ceviz", "koltuk", 39, 2)
    m("kutular", 37, 3); m("kutular_2", 41, 3)
    # ---- Kaldıraç trading masası: ekran duvarı + ekrana dönük iki sıra işlem masası
    for x, ic in ((43, "mum"), (45, "isi"), (47, "cizgi"), (49, "sayi"), (51, "dunya")):
        m(f"ekran_{ic}", x, 0)
    for (x, y), md in zip(((43, 3), (46, 3), (49, 3), (44, 6), (47, 6), (50, 6)),
                          ("masa_trade1", "masa_trade2", "masa_trade3", "masa_trade2", "masa_trade3", "masa_trade1")):
        karsi(md, "koltuk_t_mor" if x % 2 else "koltuk_t_file", x, y)
    m("su", 53, 5); m("bitki", 53, 8); m("kahve", 42, 9); m("bitki_2", 42, 7)
    # ---- Spot trading masası
    for x, ic in ((1, "mum"), (4, "cizgi"), (7, "isi")):
        m(f"ekran_{ic}", x, 10)
    for (x, y), md in zip(((1, 13), (4, 13), (7, 13), (2, 16), (5, 16), (8, 16)),
                          ("masa_trade1", "masa_trade3", "masa_trade2", "masa_trade2", "masa_trade1", "masa_trade3")):
        karsi(md, "koltuk_t_mavi" if x % 2 else "koltuk_t_file", x, y)
    m("sunucu", 11, 10); m("su", 10, 10); m("bitki", 11, 17)
    # ---- Laboratuvarlar (cam): müdür masası + 4 tezgâh, sunucular
    oturak("masa_beyaz", "koltuk_yesil", 18, 11)
    oturak("lab_tezgah", "koltuk", 15, 13); oturak("lab_tezgah_2", "koltuk", 18, 14)
    oturak("lab_tezgah_2", "koltuk", 15, 16); oturak("lab_tezgah", "koltuk", 18, 17)
    m("sunucu", 20, 10); m("yazici", 14, 10); m("dolap", 20, 13); m("su", 14, 18)
    oturak("masa_beyaz", "koltuk_mor", 35, 11)
    oturak("lab_tezgah", "koltuk", 32, 12); oturak("lab_tezgah_2", "koltuk", 32, 15)
    oturak("lab_tezgah_2", "koltuk", 35, 14); oturak("lab_tezgah", "koltuk", 35, 16)
    m("sunucu", 37, 10); m("sunucu", 37, 11); m("bitki", 37, 17); m("su", 31, 17)
    # ---- Mutfak · kafe (açık): tezgâh, otomat, iki masa
    m("kahve", 22, 10); m("semaver", 23, 10); m("su", 24, 10); m("otomat", 26, 10); m("cop", 27, 10); m("dolap", 29, 10)
    m("toplanti", 23, 13); m("tabure", 22, 13); m("tabure", 22, 14); m("tabure", 25, 13)
    m("toplanti", 26, 14); m("tabure", 28, 14); m("tabure", 28, 15); m("tabure", 26, 16)
    m("bitki", 29, 17); m("bitki_2", 22, 17)
    # ---- Ortak çalışma alanı (koridor ortası)
    m("kanepe_yesil", 22, 21); m("sehpa", 22, 22); m("kanepe_mor", 31, 21); m("sehpa", 31, 22)
    m("tahta", 26, 20); m("bitki", 19, 20); m("bonsai", 28, 25); m("agac", 36, 23); m("bitki_2", 18, 25)
    # ---- Spot trader açık ofisi: 5 grup + dinlenme köşesi
    for i, g in enumerate(SPOT_GRUP):
        grup(*g, SPOT_MASALAR, ["masa_k_mum", "masa_k_cizgi", "masa_kb_kod", "masa_k_isi", "masa_kb_tablo"],
             SPOT_KOLTUK, ["koltuk_t_mavi", "koltuk_t_file", "koltuk_t_yesil"], i)
    m("ekran_cizgi", 14, 27); m("kanepe", 13, 31); m("sehpa", 13, 32); m("kanepe_tek", 15, 31)
    m("agac", 16, 33); m("bitki", 17, 20); m("kahve", 0, 26); m("yazici", 17, 26); m("bitki_2", 0, 33)
    # ---- Kaldıraç trader açık ofisi: 4 grup + ayakta toplantı + dinlenme
    for i, g in enumerate(KAL_GRUP):
        grup(*g, KAL_MASALAR, ["masa_kb_cizgi", "masa_k_mum", "masa_kb_tablo", "masa_k_isi"],
             KAL_KOLTUK, ["koltuk_t_mor", "koltuk_t_deri", "koltuk_t_file"], i)
    m("toplanti", 51, 12); m("ekran_sayi", 46, 23); m("kanepe_mor", 52, 22); m("bitki", 41, 24); m("agac", 53, 17)
    # ---- Lobi · resepsiyon (giriş ön cephede)
    m("logo_pano", 43, 26); oturak("resepsiyon", "koltuk", 43, 27)
    m("kanepe", 37, 30); m("sehpa", 37, 31); m("kanepe_tek", 39, 31); m("koltuk_kirmizi", 37, 32)
    m("agac", 36, 26); m("agac", 49, 26); m("bonsai", 48, 32); m("bitki", 36, 33); m("ekran_haber", 46, 26)
    # ---- Toplantı odaları, WC, depo
    m("toplanti", 22, 29); m("toplanti", 24, 29)
    for x in (22, 23, 24, 25):
        m("koltuk", x, 28); m("koltuk_t_mavi", x, 31)
    m("ekran_cizgi", 26, 27); m("bitki", 27, 33)
    m("toplanti", 29, 29); m("koltuk", 30, 28); m("koltuk_t_mavi", 29, 31)
    m("dolap", 32, 33); m("cop", 35, 30); m("su", 35, 33)
    m("kutular", 52, 27); m("kutular_2", 53, 28); m("dolap", 53, 31); m("yazici", 51, 33); m("kutular", 52, 32)
    # ---- koridor
    m("bitki", 15, 8); m("cop", 30, 8); m("su", 41, 7); m("bitki", 38, 25); m("bitki_2", 12, 19)
    # ---- ızgara
    yurur = [[1] * W for _ in range(H)]
    for ad, u0, v0, u1, v1, engel in nes:
        if engel:
            for y in range(max(0, v0), min(H, v1)):
                for x in range(max(0, u0), min(W, u1)):
                    yurur[y][x] = 0
    # duvarlar: kapalı mekânın sınır kenarları (kapılar hariç); [yon, k, i, tur] — 'y' kenarı gy=k karo gx=i,
    # 'x' kenarı gx=k karo gy=i; tur 'cam' (alçak bölme + cam) | 'duvar' (masif iç duvar)
    hucre = {}
    for kod, ad, x0, y0, x1, y1, z in ODALAR + EK_MEKAN:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                hucre[(x, y)] = kod
    kapi = {(kod, x, y, d) for kod, lst in KAPILAR.items() for x, y, d in lst}
    kenar_d = {}
    for kod, ad, x0, y0, x1, y1, z in ODALAR + EK_MEKAN:
        tur = DUVAR_TUR.get(kod)
        if not tur:
            continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                for dx, dy, d in ((1, 0, "u+"), (-1, 0, "u-"), (0, 1, "v+"), (0, -1, "v-")):
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < W and 0 <= ny < H) or hucre.get((nx, ny)) == kod or (kod, x, y, d) in kapi:
                        continue
                    komsu = hucre.get((nx, ny))
                    if komsu and any((komsu, nx, ny, ters) in kapi for ters in ({"u+": "u-", "u-": "u+", "v+": "v-", "v-": "v+"}[d],)):
                        continue
                    anahtar = ("x", max(x, nx), y) if dx else ("y", max(y, ny), x)
                    onceki = kenar_d.get(anahtar)
                    kenar_d[anahtar] = "duvar" if "duvar" in (tur, onceki) else tur
    kenar = [[k[0], k[1], k[2], t] for k, t in sorted(kenar_d.items())]
    personel = _personel()
    gecis = _gecis(yurur, kenar)
    erisim = _bfs(yurur, gecis, GIRIS)
    hedefler = [tuple(p["koltuk"]) for p in personel] + [tuple(k[:2]) for v in koltuklar().values() for k in v]
    kopuk = [h for h in hedefler if h not in erisim]
    assert not kopuk, f"ulaşılamayan koltuk: {kopuk}"
    noktalar = {"cikis": list(GIRIS), "cay": [23, 11], "kahve": [22, 11], "su": [24, 11], "otomat": [26, 11],
                "wc": [33, 31], "bekleme": [39, 29], "pencere_makam": [1, 2], "sekreter_ziyaret": [14, 2],
                "toplanti": [[22, 28], [23, 28], [24, 31]]}
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        en = min(((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) in erisim),
                 key=lambda p: abs(p[0] - cx) + abs(p[1] - cy))
        noktalar[f"oda_{kod}"] = list(en)
    return {"w": W, "h": H, "tw": TW, "th": TH, "duvar": DUVAR, "ox": OX, "oy": OY, "gen": GEN, "yuk": YUK,
            "odalar": [{"kod": k, "ad": a, "x0": x0, "y0": y0, "x1": x1, "y1": y1} for k, a, x0, y0, x1, y1, _ in ODALAR],
            "nesne": nes, "kenar": kenar, "yurur": yurur, "gecis": gecis, "personel": personel, "koltuk": koltuklar(),
            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM}


''')

# _gecis: 4. alan (tur) olabilir
degistir('''    for yon, k, i in kenar:
        if yon == "y":                 # gy=k kenarı, karo gx=i: (i,k-1) ile (i,k) arası''',
         '''    for yon, k, i, *_ in kenar:
        if yon == "y":                 # gy=k kenarı, karo gx=i: (i,k-1) ile (i,k) arası''')

# ======================================================================= zemin: koridor her yer, yeni halılar, asansör yok, giriş paspası
degistir('''    tur = {}
    for kod, ad, x0, y0, x1, y1, z in ODALAR:''', '''    tur = {(x, y): "koridor" for x in range(W) for y in range(H)}
    for kod, ad, x0, y0, x1, y1, z in ODALAR + EK_MEKAN:''')
degistir('''        elif z == "lav_buyuk":''', '''        elif z in ("lav_buyuk", "tas"):''')
aralik("    for u0, v0, u1, v1, c in ((1.5, 4.5, 4.5, 7.9, hx(\"2FB36B\"))", "        poli([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], c)",
       '''    for u0, v0, u1, v1, c in ((3.4, 1.5, 7.2, 5.6, hx("D24B3E")), (0.6, 5.6, 4.6, 8.6, hx("2FB36B")),
                              (11.5, 1.5, 14.6, 4.6, hx("3B6CE6")), (24.4, 1.6, 30.4, 4.6, hx("17B3B0")),
                              (21.6, 20.6, 25.4, 23.6, hx("E2A23B")), (30.6, 20.6, 34.4, 23.6, hx("8B4FD1")),
                              (12.5, 30.4, 16.6, 33.0, hx("2FB36B")), (36.6, 29.6, 41.4, 33.0, hx("3B6CE6")),
                              (21.5, 28.5, 26.5, 31.5, hx("6B7A99")), (50.6, 11.6, 53.6, 14.4, hx("E2A23B")),
                              (42.2, 32.0, 44.8, 33.0, hx("4A4E5C"))):
''')
aralik("    # asansör (koridor, gx=0 duvarı)", "    def cerceve_y(u0, u1, z0, z1, ic, c=None):", "")
degistir('''    sus_y = [(1.4, 2.4, "resim"), (7.2, 8.2, "altin"), (15.0, 16.2, "pano"), (25.2, 26.0, "saat"), (26.6, 27.4, "poster"),
             (33.2, 34.0, "saat"), (43.4, 44.4, "haber")]''',
         '''    sus_y = [(1.4, 2.4, "resim"), (5.2, 6.0, "altin"), (12.6, 13.8, "pano"), (20.6, 21.4, "saat"), (29.0, 29.8, "poster"),
             (34.0, 34.8, "saat"), (39.4, 40.4, "haber")]''')

# ======================================================================= atlas: masif duvar parçaları
degistir('''    for yon in ("x", "y"):
        s = bolme(yon)
        s.im = kontur(s.im, hx("8E9AC6"))
        parca.append((f"b_{yon}", s))''', '''    for yon in ("x", "y"):
        s = bolme(yon)
        s.im = kontur(s.im, hx("8E9AC6"))
        parca.append((f"b_{yon}", s))
        s = iki_duvar(yon)
        s.im = kontur(s.im, hx("A69F88"))
        parca.append((f"d_{yon}", s))''')

# ======================================================================= çizim listesi: duvar türü, ters koltuk kişinin ÖNÜNDE
degistir('''        k = (u0 + u1) / 2 + (v0 + v1) / 2 - (0.05 if ad.startswith("koltuk") else 0)
        L.append((k, f"m_{ad}", u0, v0, False))
    for yon, kk, i in p["kenar"]:
        if yon == "y":
            L.append((i + 0.5 + kk + 0.01, "b_y", i, kk, False))
        else:
            L.append((kk + i + 0.5 + 0.01, "b_x", kk, i, False))''',
         '''        k = (u0 + u1) / 2 + (v0 + v1) / 2 + (0.3 if ad.startswith("koltuk_t_") else
                                             (-0.05 if ad.startswith("koltuk") else 0))
        L.append((k, f"m_{ad}", u0, v0, False))
    for yon, kk, i, *tur in p["kenar"]:
        on = "d" if tur and tur[0] == "duvar" else "b"
        if yon == "y":
            L.append((i + 0.5 + kk + 0.01, f"{on}_y", i, kk, False))
        else:
            L.append((kk + i + 0.5 + 0.01, f"{on}_x", kk, i, False))''')

# ======================================================================= sahne: oturma yönü
degistir('''            kx, ky = kisi["koltuk"]
            poz = "on_dur" if kisi["kod"] in AYAKTA else "on_otur0"''',
         '''            kx, ky = kisi["koltuk"]
            poz = "on_dur" if kisi["kod"] in AYAKTA else f"{kisi.get('yon', 'on')}_otur0"''')
degistir('''            kisiler.append(("k_sekreter_on_otur0", 14.5, 3.5, False))''',
         '''            kisiler.append(("k_sekreter_on_otur0", 12.5, 2.5, False))''')
degistir('''            kx, ky = p["koltuk"][oda][i]
            harf = "s" if oda == "spot_oda" else "k"
            kisiler.append((f"k_t{harf}{zlib.crc32(str(tid).encode()) % 24}_on_otur0", kx + 0.5, ky + 0.5, False))''',
         '''            kx, ky, yon = (p["koltuk"][oda][i] + ["on"])[:3]
            harf = "s" if oda == "spot_oda" else "k"
            kisiler.append((f"k_t{harf}{zlib.crc32(str(tid).encode()) % 24}_{yon}_otur0", kx + 0.5, ky + 0.5, False))''')

# ======================================================================= patron sahneleri: yeni makam/sekreterlik konumları
degistir('''    "para_say": (("makam",), (5.5, 2.5), "on_otur0", False),
    "puro": (("makam",), (1.6, 3.4), "on_dur", True),
    "sekreter": (("makam", "sekreterlik"), (16.5, 3.6), "on_dur", False),''',
         '''    "para_say": (("makam",), (4.5, 2.5), "on_otur0", False),
    "puro": (("makam",), (1.5, 2.4), "on_dur", True),
    "sekreter": (("makam", "sekreterlik"), (14.5, 2.6), "on_dur", False),''')
degistir('''        mx, my = _Pz(6.0, 3.55, 17)''', '''        mx, my = _Pz(5.0, 3.55, 17)''')
degistir('''        sx, sy = _Pz(14.5, 3.5)''', '''        sx, sy = _Pz(12.5, 2.5)''')

P.write_text(s, encoding="utf-8")
print("mimari tamam")
