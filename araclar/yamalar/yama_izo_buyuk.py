"""Yama: izometrik kat planı 40×30 -> 54×34 (1920 px ekranda ofis bölmesini 1:1 keskin doldurur, daha ayrıntılı).
Trader odaları 12 masa (oda tavanı 10 + 2 yedek), dinlenme / toplantı / ekran köşeleri; personel yeni yerlerde."""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")


def arasi(bas, son, yeni):
    global s
    i = s.index(bas)
    j = s.index(son, i)
    s = s[:i] + yeni + s[j:]


def degis(eski, yeni):
    global s
    assert eski in s, eski[:60]
    s = s.replace(eski, yeni, 1)


degis("W, H = 40, 30              # ızgara", "W, H = 54, 34              # ızgara (W+H=88 → 1432 px: 1920 px ekranda 1:1)")
s = s.replace("""Kat planı 40×30 karo:
  gy 0–7   Makam · Sekreterlik · Finans · Denetim · Haberleşme · Arşiv
  gy 8–10  Koridor (sağ uçtan giriş, solda asansör)
  gy 11–29 Spot Trader Odası (20 masa) · Spot Masası · Spot Lab · Kaldıraç Lab · Kaldıraç Masası · Kaldıraç Trader Odası""",
              """Kat planı 54×34 karo:
  gy 0–8   Makam · Sekreterlik · Finans · Denetim · Haberleşme · Arşiv
  gy 9–11  Koridor (sağ uçtan giriş, solda asansör)
  gy 12–33 Spot Trader Odası (12 masa) · Spot Masası · Spot Lab · Kaldıraç Lab · Kaldıraç Masası · Kaldıraç Trader Odası""")
arasi("ODALAR = [", "ZEMIN = {", '''ODALAR = [
    ("makam", "Makam", 0, 0, 11, 8, "parke_koyu"),
    ("sekreterlik", "Sekreterlik", 12, 0, 18, 8, "lav"),
    ("finans", "Finans · Cüzdanlar", 19, 0, 28, 8, "nane"),
    ("denetim", "Denetim", 29, 0, 36, 8, "gri"),
    ("haberlesme", "Haberleşme", 37, 0, 45, 8, "turkuaz"),
    ("arsiv", "Arşiv", 46, 0, 53, 8, "parke"),
    ("koridor", "Koridor", 0, 9, 53, 11, "lav_buyuk"),
    ("spot_oda", "Spot Trader Odası", 0, 12, 11, 33, "nane"),
    ("spot_masa", "Spot Masası", 12, 12, 18, 33, "mavi_hali"),
    ("lab_spot", "Spot Lab", 19, 12, 26, 33, "beyaz"),
    ("lab_kaldirac", "Kaldıraç Lab", 27, 12, 34, 33, "beyaz"),
    ("kaldirac_masa", "Kaldıraç Masası", 35, 12, 41, 33, "mor_hali"),
    ("kaldirac_oda", "Kaldıraç Trader Odası", 42, 12, 53, 33, "lila"),
]
UST_KAPI = {"makam": 6, "sekreterlik": 15, "finans": 23, "denetim": 32, "haberlesme": 41, "arsiv": 49}
ALT_KAPI = {"spot_oda": 6, "spot_masa": 15, "lab_spot": 22, "lab_kaldirac": 30, "kaldirac_masa": 38, "kaldirac_oda": 47}
UST_ALT, ALT_UST = 8, 12            # üst odaların son satırı · alt odaların ilk satırı
''')
arasi("def koltuklar() -> dict[str, list]:", "def _personel() -> list[dict]:", '''def koltuklar() -> dict[str, list]:
    """Trader odaları: 12'şer masa (oda tavanı 10 + 2 yedek) — 4 sütun (2 karo masa) × 3 sıra; koltuk masanın arkasında."""
    out = {}
    for oda, x0 in (("spot_oda", 0), ("kaldirac_oda", 42)):
        out[oda] = [[x0 + sx, 13 + sira * 3] for sira in range(3) for sx in (1, 3, 7, 9)]
    return out


''')
# personel yerleri (koltuk karoları)
for eski, yeni in ((('"patron", "Etre", "Patron", "makam", 3, 2,'), ('"patron", "Etre", "Patron", "makam", 5, 2,')),
                   (('"sekreterlik", 9, 3,'), ('"sekreterlik", 14, 3,')),
                   (('"Finans Müdürü", "finans", 15, 1,'), ('"Finans Müdürü", "finans", 22, 1,')),
                   (('"Risk Müdürü", "finans", 17, 4,'), ('"Risk Müdürü", "finans", 25, 5,')),
                   (('"Muhasebe", "finans", 13, 4,'), ('"Muhasebe", "finans", 20, 5,')),
                   (('"Denetçi", "denetim", 22, 3,'), ('"Denetçi", "denetim", 32, 3,')),
                   (('"Bilgi İşlem", "denetim", 20, 5,'), ('"Bilgi İşlem", "denetim", 29, 5,')),
                   (('"Haber Şefi", "haberlesme", 28, 2,'), ('"Haber Şefi", "haberlesme", 40, 2,')),
                   (('"Muhabir", "haberlesme", 26, 5,'), ('"Muhabir", "haberlesme", 37, 5,')),
                   (('"Muhabir", "haberlesme", 30, 5,'), ('"Muhabir", "haberlesme", 43, 5,')),
                   (('"Arşivci", "arsiv", 36, 3,'), ('"Arşivci", "arsiv", 49, 3,')),
                   (('"Gözcü", "koridor", 18, 8,'), ('"Gözcü", "koridor", 24, 9,')),
                   (('"Resepsiyon", "koridor", 37, 8,'), ('"Resepsiyon", "koridor", 50, 9,')),
                   (('"Çaycı", "koridor", 12, 9,'), ('"Çaycı", "koridor", 14, 10,')),
                   (('"Temizlik", "koridor", 3, 9,'), ('"Temizlik", "koridor", 3, 10,')),
                   (('"Güvenlik", "koridor", 37, 8,'), ('"Güvenlik", "koridor", 50, 9,')),
                   (('"Spot İşlem Şefi", "spot_masa", 12, 13,'), ('"Spot İşlem Şefi", "spot_masa", 13, 14,')),
                   (('"Spot Analist", "spot_masa", 11, 17,'), ('"Spot Analist", "spot_masa", 16, 14,')),
                   (('"Akşam İşlemcisi", "spot_masa", 13, 21,'), ('"Akşam İşlemcisi", "spot_masa", 13, 18,')),
                   (('"Gece Nöbetçisi", "spot_masa", 12, 13,'), ('"Gece Nöbetçisi", "spot_masa", 13, 14,')),
                   (('"Kaldıraç İşlem Şefi", "kaldirac_masa", 25, 13,'), ('"Kaldıraç İşlem Şefi", "kaldirac_masa", 36, 14,')),
                   (('"Kaldıraç Analist", "kaldirac_masa", 24, 17,'), ('"Kaldıraç Analist", "kaldirac_masa", 39, 14,')),
                   (('"Akşam İşlemcisi", "kaldirac_masa", 26, 21,'), ('"Akşam İşlemcisi", "kaldirac_masa", 36, 18,')),
                   (('"Gece Nöbetçisi", "kaldirac_masa", 25, 13,'), ('"Gece Nöbetçisi", "kaldirac_masa", 36, 14,')),
                   (('"Spot Lab Müdürü", "lab_spot", 16, 13,'), ('"Spot Lab Müdürü", "lab_spot", 20, 14,')),
                   (('"Kaldıraç Lab Müdürü", "lab_kaldirac", 20, 13,'), ('"Kaldıraç Lab Müdürü", "lab_kaldirac", 28, 14,'))):
    degis(eski, yeni)
degis('''    asist = [("lab_spot", 16, 17), ("lab_spot", 18, 19), ("lab_spot", 16, 22), ("lab_spot", 18, 24),
             ("lab_kaldirac", 20, 17), ("lab_kaldirac", 22, 19), ("lab_kaldirac", 20, 22), ("lab_kaldirac", 22, 24)]''',
      '''    asist = [("lab_spot", 19, 18), ("lab_spot", 23, 18), ("lab_spot", 19, 22), ("lab_spot", 23, 22),
             ("lab_kaldirac", 27, 18), ("lab_kaldirac", 31, 18), ("lab_kaldirac", 27, 22), ("lab_kaldirac", 31, 22)]''')
# mobilya
arasi("    # ---- Makam", "    # ---- ızgara", '''    # ---- Makam (0–11)
    m("kitaplik", 0, 0); m("kitaplik_2", 1, 0); m("kure", 2, 0); m("dolap", 9, 0); m("kupa", 10, 0); m("kasa", 11, 0)
    m("kitaplik_x", 0, 3); m("kitaplik_x", 0, 4)
    oturak("patron_masasi", "koltuk_deri", 5, 2)
    m("toplanti", 2, 5); m("koltuk_kirmizi", 2, 4); m("koltuk_kirmizi", 3, 4)
    m("kanepe", 8, 7); m("sehpa", 8, 8); m("agac", 11, 7); m("bitki", 0, 8); m("lamba", 11, 3); m("bonsai", 9, 3)
    # ---- Sekreterlik (12–18)
    m("dolap", 12, 0); m("dolap", 18, 0); m("tahta", 16, 0); m("kitaplik", 13, 0); m("yazici", 18, 4)
    m("bitki_2", 12, 8); m("kutular", 17, 7); m("kanepe_tek", 12, 5)
    oturak("masa_b", "koltuk", 14, 3)
    # ---- Finans (19–28)
    m("tahta", 19, 0); m("dolap", 24, 0); m("kasa", 27, 0); m("kasa", 28, 0); m("agac", 28, 6); m("bitki", 19, 8); m("su", 28, 3)
    oturak("masa_a", "koltuk_yesil", 22, 1)
    oturak("masa_c", "koltuk_yesil", 20, 5)
    oturak("masa_b", "koltuk_yesil", 25, 5)
    # ---- Denetim (29–36)
    for x in (29, 30, 31, 35, 36):
        m("sunucu", x, 0)
    m("dolap", 36, 4); m("bitki", 36, 8); m("yazici", 34, 7)
    oturak("masa_a", "koltuk", 32, 3)
    oturak("masa_c", "koltuk", 29, 5)
    # ---- Haberleşme (37–45)
    m("ekran_haber", 41, 0); m("anten", 45, 0); m("bitki_2", 37, 0); m("bitki", 45, 8); m("kanepe_tek", 45, 3)
    oturak("masa", "koltuk", 40, 2)
    oturak("masa_b", "koltuk", 37, 5)
    oturak("masa_a", "koltuk", 43, 5)
    # ---- Arşiv (46–53)
    for i, x in enumerate(range(46, 53)):
        m("kitaplik" if i % 2 else "kitaplik_2", x, 0)
    oturak("masa_ceviz", "koltuk", 49, 3)
    m("kutular", 46, 5); m("kutular_2", 46, 6); m("kutular", 47, 6); m("dolap", 53, 3); m("lamba", 53, 6); m("bitki", 53, 8)
    # ---- Koridor (gy 9–11)
    m("resepsiyon", 50, 10); m("koltuk", 50, 9)
    m("masa_b", 24, 10); m("koltuk_kirmizi", 24, 9)
    m("kahve", 12, 9); m("semaver", 13, 9); m("su", 16, 9)
    m("otomat", 31, 9); m("cop", 29, 9); m("yazici", 44, 9)
    m("kanepe", 35, 11); m("bitki", 34, 11); m("bitki_2", 37, 11)
    m("agac", 0, 11); m("bitki", 9, 9); m("kanepe_tek", 3, 11); m("kanepe_mor", 8, 11); m("bitki", 19, 11); m("bonsai", 53, 9)
    # ---- trader odaları (12 masa + dinlenme / toplantı / ekran köşeleri)
    for oda, liste in koltuklar().items():
        kal = oda == "kaldirac_oda"
        for i, (kx, ky) in enumerate(liste):
            oturak(["masa", "masa_a", "masa_b", "masa_c"][(i * 7) % 4], "koltuk_mor" if kal else "koltuk", kx, ky)
        x0 = 42 if kal else 0
        ek = "ekran_kal" if kal else "ekran_spot"
        m(ek, x0 + 1, 23); m(ek, x0 + 7, 23); m("tahta", x0 + 4, 23)
        m("toplanti", x0 + 4, 26); m("koltuk_kirmizi" if not kal else "koltuk_mor", x0 + 4, 25)
        m("koltuk_kirmizi" if not kal else "koltuk_mor", x0 + 5, 25)
        m("kanepe_mor" if kal else "kanepe", x0 + 8, 29); m("sehpa", x0 + 8, 30); m("kanepe_tek", x0 + 10, 29)
        m("kanepe_yesil", x0 + 1, 29); m("sehpa", x0 + 1, 30)
        m("agac", x0, 33); m("bonsai", x0 + 11, 33); m("su", x0 + 11, 22); m("bitki_2", x0 + 11, 26)
        m("kahve", x0, 26); m("yazici", x0 + 11, 13); m("bitki", x0 + 5, 33); m("cop", x0 + 6, 22); m("lamba", x0 + 11, 30)
        m("kitaplik_x", x0, 23); m("kitaplik_x", x0, 24)
    # ---- Spot Masası (12–18) ve Kaldıraç Masası (35–41): şef + analist + akşam masası, 3 yedek masa, ekran duvarı
    for x0, tur, kol in ((12, "ekran_spot", "koltuk"), (35, "ekran_kal", "koltuk_mor")):
        m(tur, x0, 12); m(tur, x0 + 5, 12)
        oturak("masa", kol, x0 + 1, 14)
        oturak("masa_a", kol, x0 + 4, 14)
        oturak("masa_c", kol, x0 + 1, 18)
        oturak("masa_b", kol, x0 + 4, 18)
        oturak("masa", kol, x0 + 1, 22)
        oturak("masa_a", kol, x0 + 4, 22)
        m("tahta", x0, 27); m("dolap", x0 + 6, 26); m("sunucu", x0 + 6, 22); m("bitki", x0 + 6, 33); m("kahve", x0, 33)
        m("kanepe_mor" if kol != "koltuk" else "kanepe", x0 + 2, 30); m("sehpa", x0 + 2, 31); m("bitki_2", x0, 30)
    # ---- Laboratuvarlar (19–26, 27–34): müdür masası + 6 tezgâh (2 sütun × 3 sıra), sunucular
    for x0, oda in ((19, "lab_spot"), (27, "lab_kaldirac")):
        oturak("masa_beyaz", "koltuk_yesil" if oda == "lab_spot" else "koltuk_mor", x0 + 1, 14)
        for j, yy in enumerate((18, 22, 26)):
            oturak("lab_tezgah" if j % 2 == 0 else "lab_tezgah_2", "koltuk", x0, yy)
            oturak("lab_tezgah_2" if j % 2 == 0 else "lab_tezgah", "koltuk", x0 + 4, yy)
        m("sunucu", x0 + 7, 12); m("sunucu", x0 + 7, 13); m("yazici", x0 + 6, 12); m("dolap", x0 + 7, 16)
        m("bitki", x0, 33); m("bitki_2", x0 + 7, 33); m("su", x0 + 7, 30); m("kutular", x0, 30)
''')
degis("    giris = (39, 9)", "    giris = (53, 10)")
degis('''    noktalar = {"cikis": [39, 9], "cay": [9, 9], "kahve": [8, 9], "su": [13, 9], "asansor": [0, 9],
                "bekleme": [31, 9], "wc": [1, 8], "otomat": [24, 9], "pencere_makam": [1, 2],
                "toplanti": [[1, 4], [2, 4], [3, 5]]}''',
      '''    noktalar = {"cikis": [53, 10], "cay": [13, 10], "kahve": [12, 10], "su": [16, 10], "asansor": [0, 10],
                "bekleme": [35, 10], "wc": [1, 9], "otomat": [31, 10], "pencere_makam": [1, 2],
                "toplanti": [[2, 4], [3, 4], [4, 5]]}''')
# bölmeler: üst odaların alt kenarı gy=9, alt odaların üst kenarı gy=12
degis('''        if y1 == 7:                                       # üst oda: alt kenar gy=8
            for x in range(x0, x1 + 1):
                if x != UST_KAPI[kod]:
                    kenar.append(["y", 8, x])
        else:                                             # alt oda: üst kenar gy=11
            for x in range(x0, x1 + 1):
                if x != ALT_KAPI[kod]:
                    kenar.append(["y", 11, x])''', '''        if y1 == UST_ALT:                                 # üst oda: alt kenar (koridora)
            for x in range(x0, x1 + 1):
                if x != UST_KAPI[kod]:
                    kenar.append(["y", UST_ALT + 1, x])
        else:                                             # alt oda: üst kenar (koridora)
            for x in range(x0, x1 + 1):
                if x != ALT_KAPI[kod]:
                    kenar.append(["y", ALT_UST, x])''')
# halılar
arasi("    # halılar (zemin süsü)", "    # nesne gölgeleri", '''    # halılar (zemin süsü)
    for u0, v0, u1, v1, c in ((1.5, 4.5, 4.5, 7.9, hx("2FB36B")), (3.6, 1.5, 7.6, 4.6, hx("D24B3E")), (7.6, 6.6, 10.6, 8.9, hx("3B6CE6")),
                              (19.6, 1.4, 28.4, 7.8, hx("17B3B0")), (33.5, 9.2, 38.5, 11.8, hx("8B4FD1")), (6.5, 9.3, 10.5, 11.8, hx("3B6CE6")),
                              (0.5, 28.3, 4.5, 32.6, hx("2FB36B")), (7.5, 28.3, 11.5, 32.6, hx("3B6CE6")), (3.4, 24.6, 6.6, 28.4, hx("E2A23B")),
                              (42.5, 28.3, 46.5, 32.6, hx("8B4FD1")), (49.5, 28.3, 53.5, 32.6, hx("2FB36B")), (45.4, 24.6, 48.6, 28.4, hx("E2A23B")),
                              (12.4, 29.4, 16.6, 32.6, hx("2FB36B")), (35.4, 29.4, 39.6, 32.6, hx("D24B3E"))):
        poli([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], c)
        poli([(u0 + .25, v0 + .25), (u1 - .25, v0 + .25), (u1 - .25, v1 - .25), (u0 + .25, v1 - .25)], acik(c, 0.18))
        cizgi((u0 + .25, v0 + .25), (u1 - .25, v0 + .25), koyu(c, 0.9))
''')
# pencereler, asansör, duvar süsleri, saatler
arasi("    for u0, u1 in ((3.4, 5.6)", "    return im\n", '''    # duvar süsleri önce yer ayırır, pencereler aradaki boşluklara dizilir
    sus_y = [(1.4, 2.4, "resim"), (7.2, 8.2, "altin"), (15.0, 16.2, "pano"), (25.2, 26.0, "saat"), (26.6, 27.4, "poster"),
             (33.2, 34.0, "saat"), (43.4, 44.4, "haber")]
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
        pencere_x(v0, v0 + 2.0)
    # asansör (koridor, gx=0 duvarı)
    poli([(0, 9.2, 0), (0, 11.8, 0), (0, 11.8, 40), (0, 9.2, 40)], hx("9AA4BE"))
    poli([(0, 9.45, 0), (0, 11.55, 0), (0, 11.55, 36), (0, 9.45, 36)], hx("C9D0E0"))
    cizgi((0, 10.5, 0), (0, 10.5, 36), hx("8A94AE"))
    poli([(0, 10.2, 38), (0, 10.8, 38), (0, 10.8, 40), (0, 10.2, 40)], hx("FF6B4A"))

    def cerceve_y(u0, u1, z0, z1, ic, c=None):
        poli([(u0, 0, z0), (u1, 0, z0), (u1, 0, z1), (u0, 0, z1)], c or hx("E58A3A"))
        poli([(u0 + .07, 0, z0 + 2), (u1 - .07, 0, z0 + 2), (u1 - .07, 0, z1 - 2), (u0 + .07, 0, z1 - 2)], ic)

    def saat(cx, cy):
        d.ellipse([cx - 6, cy - 7, cx + 6, cy + 7], fill=hx("F26B3A"))
        d.ellipse([cx - 4, cy - 5, cx + 4, cy + 5], fill=K["beyaz"])
        d.line([cx, cy, cx, cy - 4], fill=K["koyu"])
        d.line([cx, cy, cx + 3, cy + 1], fill=K["koyu"])
    for a, b, tur in sus_y:
        if tur == "resim":
            cerceve_y(a, b, 22, 38, hx("F6E7C1"))
            cizgi((a + .15, 0, 26), (b - .15, 0, 34), K["kirmizi"])
        elif tur == "altin":
            cerceve_y(a, b, 24, 38, hx("9FD8F5"), K["altin"])
        elif tur == "pano":
            cerceve_y(a, b, 20, 34, hx("E9D3A8"), hx("B5703C"))
            for du, z, c in ((0.2, 30, K["sari"]), (0.6, 26, K["pembe"]), (0.9, 29, K["turkuaz"])):
                poli([(a + du, 0, z), (a + du + .2, 0, z), (a + du + .2, 0, z - 4), (a + du, 0, z - 4)], c)
        elif tur == "poster":
            cerceve_y(a, b, 22, 36, hx("FFFFFF"), hx("C9CED9"))
            for i, c in enumerate((K["yesil"], K["kirmizi"], K["yesil"])):
                u_ = a + 0.15 + i * .2
                poli([(u_, 0, 25), (u_ + .12, 0, 25), (u_ + .12, 0, 28 + i * 3), (u_, 0, 28 + i * 3)], c)
        elif tur == "haber":
            cerceve_y(a, b, 22, 36, hx("1E2340"), hx("3A3F55"))
            cizgi((a + .15, 0, 26), (b - .15, 0, 32), K["sari"])
        elif tur == "saat":
            saat(*_Pz((a + b) / 2, 0, 38))
    saat(*_Pz(0, 4.3, 38))
    saat(*_Pz(0, 26.2, 38))
    return im
''')
degis("        for i, (tid, _isim) in enumerate(kim[:20]):", "        for i, (tid, _isim) in enumerate(kim[:len(p[\"koltuk\"][oda])]):")
degis("def bant(m=None, w: int = 580, h: int = 150, merkez=(20, 16)) -> Image.Image:",
      "def bant(m=None, w: int = 580, h: int = 150, merkez=(27, 18)) -> Image.Image:")
P.write_text(s, encoding="utf-8")

# bot: ofis şeridi merkezleri; ofis.js: koltuk sayısı plandan, tam katsayı ölçek
B = P.parent.parent / "telegram" / "bot.py"
b = B.read_text(encoding="utf-8")
assert "[(6, 18), (20, 16), (34, 18)]" in b
B.write_text(b.replace("[(6, 18), (20, 16), (34, 18)]", "[(6, 20), (27, 18), (48, 20)]"), encoding="utf-8")
J = P.parent.parent / "web" / "ofis.js"
j = J.read_text(encoding="utf-8")
assert "        if (no >= 20) continue;" in j
j = j.replace("        if (no >= 20) continue;", "        if (no >= P.koltuk[oda].length) continue;")
J.write_text(j, encoding="utf-8")
print("tamam")
