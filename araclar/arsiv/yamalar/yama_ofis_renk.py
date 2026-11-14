"""Yama: ofis paleti açık ve doygun; kat planı 74x48 (ekranı doldursun): y>=12 karo olan her şey 2 karo aşağı,
üst odalar 2, alt odalar 4 karo uzar; boş kalan yerlere dekor."""
from pathlib import Path

K = Path(__file__).resolve().parent.parent / "etre2" / "gorsel"


def yama(dosya, eski, yeni):
    p = K / dosya
    s = p.read_text(encoding="utf-8")
    assert eski in s, (dosya, eski[:70])
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


# ---------------- palet
yama("piksel.py", '''P = {
    "ah_acik": hx("C89B6D"), "ah_koyu": hx("8E6440"), "ah_cizgi": hx("6B4A2E"),
    "ceviz": hx("7A4E2D"), "ceviz_k": hx("5A3820"), "ceviz_a": hx("9A6A40"),
    "mermer": hx("D9DDE3"), "mermer_k": hx("C4C9D1"), "beton": hx("8C939E"),
    "duvar": hx("E8E2D6"), "duvar_k": hx("CFC6B5"), "duvar_ust": hx("39414F"), "supurge": hx("6E5A45"),
    "hali_lacivert": hx("2D3F66"), "hali_bordo": hx("6B2F3A"), "hali_yesil": hx("2F5A4C"), "hali_gri": hx("5B6270"),
    "hali_mor": hx("4A3F72"), "hali_turkuaz": hx("21656A"),
    "lab": hx("EEF2F5"), "lab_k": hx("D3DBE2"),''', '''P = {
    "ah_acik": hx("EDB36E"), "ah_koyu": hx("D18E4A"), "ah_cizgi": hx("B4713A"),
    "ceviz": hx("A8612E"), "ceviz_k": hx("7E4520"), "ceviz_a": hx("C97C3E"),
    "mermer": hx("F7F8FB"), "mermer_k": hx("E4E9F2"), "beton": hx("B8C4D4"),
    "duvar": hx("FFF5E1"), "duvar_k": hx("F0DDBA"), "duvar_ust": hx("3B6E8F"), "supurge": hx("9C5F2C"),
    "hali_lacivert": hx("2F62D8"), "hali_bordo": hx("D24B3E"), "hali_yesil": hx("2FB36B"), "hali_gri": hx("8C9BB2"),
    "hali_mor": hx("8B4FD1"), "hali_turkuaz": hx("17B3B0"),
    "lab": hx("FFFFFF"), "lab_k": hx("DCE8F3"),''')
# ---------------- kat planı
yama("ofis.py", '''W, H = 74, 42''', '''W, H = 74, 48''')
yama("ofis.py", '''ODALAR = [
    ("makam", "Makam", 1, 2, 14, 11, "parke_koyu"),
    ("sekreterlik", "Sekreterlik", 16, 2, 23, 11, "hali_gri"),
    ("finans", "Finans · Cüzdanlar", 25, 2, 36, 11, "hali_yesil"),
    ("denetim", "Denetim", 38, 2, 45, 11, "beton"),
    ("haberlesme", "Haberleşme", 47, 2, 58, 11, "hali_turkuaz"),
    ("arsiv", "Arşiv", 60, 2, 72, 11, "parke"),
    ("koridor", "Koridor", 1, 13, 72, 17, "mermer"),
    ("spot_oda", "Spot Trader Odası", 1, 20, 15, 39, "parke"),
    ("spot_masa", "Spot Masası", 17, 20, 25, 39, "hali_lacivert"),
    ("lab_spot", "Spot Lab", 27, 20, 35, 39, "lab"),
    ("lab_kaldirac", "Kaldıraç Lab", 37, 20, 45, 39, "lab"),
    ("kaldirac_masa", "Kaldıraç Masası", 47, 20, 55, 39, "hali_mor"),
    ("kaldirac_oda", "Kaldıraç Trader Odası", 57, 20, 72, 39, "parke_koyu"),
]
KAPILAR = [(7, 12), (19, 12), (30, 12), (41, 12), (52, 12), (66, 12),       # üst odalar -> koridor
           (8, 18), (21, 18), (31, 18), (41, 18), (51, 18), (64, 18),       # alt odalar -> koridor
           (0, 15)]                                                          # ana giriş''', '''ODALAR = [
    ("makam", "Makam", 1, 2, 14, 13, "parke_koyu"),
    ("sekreterlik", "Sekreterlik", 16, 2, 23, 13, "hali_gri"),
    ("finans", "Finans · Cüzdanlar", 25, 2, 36, 13, "hali_yesil"),
    ("denetim", "Denetim", 38, 2, 45, 13, "beton"),
    ("haberlesme", "Haberleşme", 47, 2, 58, 13, "hali_turkuaz"),
    ("arsiv", "Arşiv", 60, 2, 72, 13, "parke"),
    ("koridor", "Koridor", 1, 15, 72, 19, "mermer"),
    ("spot_oda", "Spot Trader Odası", 1, 22, 15, 45, "parke"),
    ("spot_masa", "Spot Masası", 17, 22, 25, 45, "hali_lacivert"),
    ("lab_spot", "Spot Lab", 27, 22, 35, 45, "lab"),
    ("lab_kaldirac", "Kaldıraç Lab", 37, 22, 45, 45, "lab"),
    ("kaldirac_masa", "Kaldıraç Masası", 47, 22, 55, 45, "hali_mor"),
    ("kaldirac_oda", "Kaldıraç Trader Odası", 57, 22, 72, 45, "parke_koyu"),
]
KAPILAR = [(7, 14), (19, 14), (30, 14), (41, 14), (52, 14), (66, 14),       # üst odalar -> koridor
           (8, 20), (21, 20), (31, 20), (41, 20), (51, 20), (64, 20),       # alt odalar -> koridor
           (0, 17)]                                                          # ana giriş
KAY = 2 * 16             # eski plan (74x42) koordinatlarında y >= 12 karo olan her şey bu kadar aşağı kayar


def ky(y: float) -> int:
    return int(y + KAY) if y >= 12 * 16 else int(y)''')
# personel koltukları ve trader masaları
yama("ofis.py', '''".replace("'''", "") if False else "ofis.py", '''        P.append({"kod": kod, "ad": ad, "unvan": unvan, "oda": oda, "koltuk": [kx * T, ky * T], "vardiya": vardiya,''',
     '''        P.append({"kod": kod, "ad": ad, "unvan": unvan, "oda": oda, "koltuk": [kx * T, ky_(ky * T)], "vardiya": vardiya,''')
yama("ofis.py", '''def _personel() -> list[dict]:''', '''def ky_(y):
    return ky(y)


def _personel() -> list[dict]:''')
yama("ofis.py", '''                k.append([(x0 + 1 + sut * 4) * T, (21 + sira * 4) * T])''',
     '''                k.append([(x0 + 1 + sut * 4) * T, ky((21 + sira * 4) * T)])''')
yama("ofis.py", '''    def m(ad, x, y, engel=True, ust=False):
        mob.append([ad, int(x), int(y), 1 if engel else 0, 1 if ust else 0])''', '''    def m(ad, x, y, engel=True, ust=False, kaydir=True):
        mob.append([ad, int(x), ky(y) if kaydir else int(y), 1 if engel else 0, 1 if ust else 0])''')
# trader masaları m() çağrısında zaten kaydırılmış koltuk kullanıyor: çift kaydırmayı önle
yama("ofis.py", '''            m("masa" if oda == "spot_oda" else ["masa", "masa_mor", "masa_kirmizi", "masa_altin"][i % 4], kx - 8, ky + 8)
            m("koltuk" if oda == "spot_oda" else "koltuk_mavi", kx, ky - 2, False)''', '''            m("masa" if oda == "spot_oda" else ["masa", "masa_mor", "masa_kirmizi", "masa_altin"][i % 4], kx - 8, ky + 8,
              kaydir=False)
            m("koltuk" if oda == "spot_oda" else "koltuk_mavi", kx, ky - 2, False, kaydir=False)''')
yama("ofis.py", '''    m("tahta", 6 * T, 19 * T + 2, False, True)''', '''    # uzayan alanlara dekor (yeni koordinatlar, kaydırmasız)
    for x, y, ad in ((3, 12, "kanepe"), (9, 12, "bitki_buyuk"), (17, 12, "dosya"), (21, 12, "bitki"), (26, 12, "kanepe_bordo"),
                     (33, 12, "su"), (39, 12, "yazici"), (43, 11, "sunucu_2"), (48, 12, "kanepe"), (56, 12, "bitki_buyuk"),
                     (61, 12, "dosya"), (68, 12, "kanepe_bordo"), (2, 43, "bitki_buyuk"), (7, 43, "kanepe"), (12, 43, "bitki"),
                     (18, 43, "kahve"), (23, 43, "bitki_buyuk"), (28, 43, "kure"), (33, 43, "bitki"), (38, 43, "dolap"),
                     (43, 43, "bitki_buyuk"), (48, 43, "su"), (53, 43, "bitki"), (59, 43, "kanepe"), (66, 43, "bitki_buyuk"),
                     (70, 43, "bitki")):
        m(ad, x * T, y * T, kaydir=False)
    m("hali_lacivert", 30 * T, 16 * T, False, kaydir=False)
    m("tahta", 6 * T, 19 * T + 2, False, True)''')
yama("ofis.py", '''    noktalar = {"cikis": [0, 15], "cay": [32, 15], "kahve": [30, 15], "su": [34, 15], "asansor": [69, 15],
                "bekleme": [11, 15], "wc": [72, 14], "pencere_makam": [3, 6], "toplanti": [[5, 10], [9, 10], [7, 7]],
                "otomat": [45, 15]}''', '''    noktalar = {"cikis": [0, 17], "cay": [32, 17], "kahve": [30, 17], "su": [34, 17], "asansor": [69, 17],
                "bekleme": [11, 17], "wc": [72, 16], "pencere_makam": [3, 6], "toplanti": [[5, 10], [9, 10], [7, 7]],
                "otomat": [45, 17]}''')
print("tamam")
