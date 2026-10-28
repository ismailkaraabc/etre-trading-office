"""Piksel ofis planı ve personeli (yalnız görsel; sistemin işleyişini etkilemez).

Plan 74×42 karo (16 px) = 1184×672. Üst sıra: Makam · Sekreterlik · Finans · Denetim · Haberleşme · Arşiv.
Koridor: giriş + resepsiyon (sol), bekleme, çay ocağı, Gözcü Teyze masası (orta), asansör ve WC (sağ).
Alt sıra: Spot Trader Odası (20 masa) · Spot Masası · Spot Lab · Kaldıraç Lab · Kaldıraç Masası · Kaldıraç Trader Odası.
Çıktı: web/ofis.json (katmanlar, mobilya, odalar, koltuklar, yürüme ızgarası, noktalar, personel) + web/atlas.*.
"""
from __future__ import annotations

import io
import json
import random
import zlib
from pathlib import Path

from PIL import Image, ImageDraw

from . import RENK
from .pfont import ciz, genislik
from .piksel import T, atlas_uret

W, H = 74, 48
WEB = Path(__file__).resolve().parent.parent / "web"

# oda: kod, ad, x0, y0, x1, y1 (iç zemin, dahil), zemin
ODALAR = [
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


def kaydir_y(y: float) -> int:
    return int(y + KAY) if y >= 12 * 16 else int(y)


def ky_(y):
    return kaydir_y(y)


def _personel() -> list[dict]:
    """kod, ad, unvan, oda, koltuk (x,y piksel), vardiya, görünüm."""
    P = []

    def ek(kod, ad, unvan, oda, kx, ky, vardiya, yon="a", **g):
        P.append({"kod": kod, "ad": ad, "unvan": unvan, "oda": oda, "koltuk": [kx * T, ky_(ky * T)], "vardiya": vardiya,
                  "yon": yon, "gorunum": g})
    ek("patron", "Etre", "Patron", "makam", 7, 4, "gunduz", ten="D9A27A", sac="1E1A18", sac_stil="yan",
       ust="20232B", ust2="E9EEF5", kravat="9B2335", alt="20232B", puro=True)
    ek("sekreter", "Selin", "Sekreter", "sekreterlik", 19, 5, "gunduz", ten="F0C7A4", sac="E8C46A", sac_stil="uzun",
       ust="B33A3A", alt="2A2F3A")
    ek("finans", "Murat Bey", "Finans Müdürü", "finans", 30, 4, "gunduz", ten="D8A47F", sac="6B6B6B", sac_stil="kel",
       ust="5D6470", ust2="E9EEF5", kravat="2D3F66", alt="3A3F4A", gozluk=True, biyik=True)
    ek("risk", "Volkan", "Risk Müdürü", "finans", 34, 8, "gunduz", ten="C68E66", sac="2A1F1A", sac_stil="kisa",
       ust="22324F", ust2="E9EEF5", alt="22324F", sakal=True)
    ek("finans_memur", "Ayşe", "Muhasebe", "finans", 27, 8, "gunduz", ten="E7B892", sac="4A2C1E", sac_stil="topuz",
       ust="3E7D6B", alt="2A2F3A", gozluk=True)
    ek("denetci", "Hakan Bey", "Denetçi", "denetim", 41, 5, "gunduz", ten="CF9A72", sac="3A2A22", sac_stil="kisa",
       ust="6B4A2E", ust2="E9EEF5", alt="4A3A2E", biyik=True, gozluk=True)
    ek("bilgi_islem", "Tolga", "Bilgi İşlem", "denetim", 43, 9, "aksam", ten="E2B08A", sac="1E1A18", sac_stil="kivircik",
       ust="2B2F36", alt="2A3550", kulaklik=True)
    ek("haberci", "Ece", "Haber Şefi", "haberlesme", 52, 4, "gunduz", ten="EBBE98", sac="7A3B22", sac_stil="dalgali",
       ust="2F6B4F", alt="2A2F3A")
    ek("muhabir1", "Arda", "Muhabir", "haberlesme", 49, 8, "gunduz", ten="D49F78", sac="2A1F1A", sac_stil="kep",
       ust="C9703A", alt="34405A")
    ek("muhabir2", "Derya", "Muhabir", "haberlesme", 55, 8, "aksam", ten="F0C7A4", sac="1E1A18", sac_stil="at_kuyrugu",
       ust="6B5BB5", alt="2A2F3A")
    ek("arsivci", "Kemal Usta", "Arşivci", "arsiv", 66, 6, "gunduz", ten="D9A27A", sac="C9C9C9", sac_stil="kisa",
       ust="7A5B3A", ust2="E9EEF5", alt="4A3F35", gozluk=True)
    ek("gozcu", "Nuriye Teyze", "Gözcü", "koridor", 36, 15, "gunduz", ten="E2AE88", sac="7E4F7A", sac_stil="basortu",
       ust="A04A5A", alt="4A3A4F")
    ek("resepsiyon", "Melis", "Resepsiyon", "koridor", 4, 13, "gunduz", ten="F0C7A4", sac="2A1F1A", sac_stil="uzun",
       ust="2D3F66", alt="2A2F3A")
    ek("cayci", "Hasan Usta", "Çaycı", "koridor", 35, 13, "gunduz", ten="C68E66", sac="4A4A4A", sac_stil="kisa",
       ust="E9EEF5", ust2="6B2F3A", alt="2A2F3A", biyik=True, tepsi=True)
    ek("temizlik", "Fadime Abla", "Temizlik", "koridor", 70, 16, "aksam", ten="E2AE88", sac="3A6B9B", sac_stil="basortu",
       ust="3F6FB5", alt="34405A", paspas=True)
    ek("guvenlik", "Rıza", "Güvenlik", "koridor", 4, 13, "gece", ten="B98060", sac="1E1A18", sac_stil="kisa",
       ust="1E2430", alt="1E2430", fener=True)
    # spot masası (gündüz şef + akşam/gece nöbet)
    ek("spot_masa", "Kaan", "Spot İşlem Şefi", "spot_masa", 21, 22, "gunduz", ten="E2B08A", sac="2A1F1A", sac_stil="kisa",
       ust="1F8A78", alt="2A2F3A", kulaklik=True)
    ek("spot_analist1", "Zeynep", "Spot Analist", "spot_masa", 18, 27, "gunduz", ten="F0C7A4", sac="5A2F1E",
       sac_stil="at_kuyrugu", ust="2CC6A8", alt="34405A", gozluk=True)
    ek("spot_aksam", "Burak", "Akşam İşlemcisi", "spot_masa", 23, 27, "aksam", ten="D49F78", sac="1E1A18",
       sac_stil="kep", ust="2B5F78", alt="2A2F3A", kulaklik=True)
    ek("spot_gece", "Sinan", "Gece Nöbetçisi", "spot_masa", 21, 22, "gece", ten="C68E66", sac="2A1F1A",
       sac_stil="kivircik", ust="27303D", alt="2A2F3A", kulaklik=True)
    ek("kaldirac_masa", "Deniz", "Kaldıraç İşlem Şefi", "kaldirac_masa", 51, 22, "gunduz", ten="EBBE98", sac="1E1A18",
       sac_stil="yan", ust="6B5BB5", ust2="E9EEF5", alt="2A2F3A")
    ek("kal_analist1", "Elif", "Kaldıraç Analist", "kaldirac_masa", 48, 27, "gunduz", ten="F0C7A4", sac="C98D2C",
       sac_stil="dalgali", ust="8E7CF2", alt="34405A")
    ek("kal_aksam", "Ozan", "Akşam İşlemcisi", "kaldirac_masa", 53, 27, "aksam", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="4A3F72", alt="2A2F3A", sakal=True)
    ek("kal_gece", "Ilgaz", "Gece Nöbetçisi", "kaldirac_masa", 51, 22, "gece", ten="E2B08A", sac="1E1A18",
       sac_stil="uzun", ust="2E2850", alt="2A2F3A", kulaklik=True)
    ek("lab_spot", "Dr. Aylin", "Spot Lab Müdürü", "lab_spot", 31, 22, "gunduz", ten="F0C7A4", sac="2A1F1A",
       sac_stil="at_kuyrugu", ust="F2F4F7", ust2="2CC6A8", alt="2A2F3A", gozluk=True)
    ek("lab_kaldirac", "Dr. Emre", "Kaldıraç Lab Müdürü", "lab_kaldirac", 41, 22, "gunduz", ten="D9A27A", sac="3A2A22",
       sac_stil="kisa", ust="F2F4F7", ust2="8E7CF2", alt="2A2F3A", sakal=True)
    asist = [("lab_spot", 28, 27), ("lab_spot", 33, 27), ("lab_spot", 28, 32), ("lab_spot", 33, 32),
             ("lab_kaldirac", 38, 27), ("lab_kaldirac", 43, 27), ("lab_kaldirac", 38, 32), ("lab_kaldirac", 43, 32)]
    r = random.Random(42)
    for i, (oda, x, y) in enumerate(asist):
        ek(f"asistan{i+1}", r.choice(["Mert", "Ceren", "Bora", "Nil", "Onur", "Pelin", "Kerem", "İpek"]),
           "Lab Asistanı", oda, x, y, "aksam" if i % 4 == 3 else "gunduz",
           ten=r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66"]), sac=r.choice(["1E1A18", "4A2C1E", "7A3B22", "C98D2C"]),
           sac_stil=r.choice(["kisa", "uzun", "topuz", "yan", "kivircik"]), ust="F2F4F7",
           ust2="2CC6A8" if oda == "lab_spot" else "8E7CF2", alt="34405A", gozluk=r.random() < 0.4)
    return P


def trader_gorunum(taraf: str, i: int) -> dict:
    r = random.Random(f"{taraf}{i}")
    ten = r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66", "A8714E", "EBBE98"])
    sac = r.choice(["1E1A18", "2A1F1A", "4A2C1E", "7A3B22", "C98D2C", "E8C46A", "6B6B6B"])
    if taraf == "spot":
        return {"ten": ten, "sac": sac, "sac_stil": r.choice(["kisa", "kep", "kivircik", "uzun", "yan", "dalgali", "at_kuyrugu"]),
                "ust": r.choice(["2CC6A8", "C9703A", "3F6FB5", "B33A3A", "2B2F36", "6B8E23", "D4A017", "7A3B6B"]),
                "alt": r.choice(["34405A", "2A2F3A", "4A3F35"]), "kulaklik": r.random() < 0.4, "gozluk": r.random() < 0.2}
    return {"ten": ten, "sac": sac, "sac_stil": r.choice(["kisa", "yan", "uzun", "topuz", "kel", "dalgali"]),
            "ust": r.choice(["E9EEF5", "D6E4F0", "F2E6E6", "DDE8DA"]), "ust2": r.choice(["2D3F66", "6B2F3A", "3A3F4A"]),
            "kravat": r.choice(["2D3F66", "9B2335", "4A3F72", None]) or None, "alt": r.choice(["2A2F3A", "3A3F4A", "22324F"]),
            "gozluk": r.random() < 0.3, "sakal": r.random() < 0.2}


def koltuklar() -> dict[str, list]:
    """Trader odaları: 20'şer masa (4 sütun × 5 sıra)."""
    out = {}
    for oda, x0 in (("spot_oda", 1), ("kaldirac_oda", 57)):
        k = []
        for sira in range(5):
            for sut in range(4):
                k.append([(x0 + 1 + sut * 4) * T, kaydir_y((21 + sira * 4) * T)])
        out[oda] = k
    return out


def plan() -> dict:
    zemin = [["" for _ in range(W)] for _ in range(H)]
    duvar = [["" for _ in range(W)] for _ in range(H)]
    for y in range(H):
        for x in range(W):
            duvar[y][x] = "ust"
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                zemin[y][x] = z
                duvar[y][x] = ""
    # duvar yüzleri: üst odaların üst duvarı (pencereli dış cephe) ve alt odaların üst duvarı (iç yüz)
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        if kod == "koridor":
            continue
        for x in range(x0, x1 + 1):
            pencere = y0 == 2 and (x - x0) % 4 == 2
            duvar[y0 - 1][x] = "yuz_pencere" if pencere else "yuz"
    for x, y in KAPILAR:
        duvar[y][x] = ""
        zemin[y][x] = "mermer" if y in (12, 18) else "mermer"
        if x == 0:
            for yy in (16, 17, 18):
                duvar[yy][0] = ""
                zemin[yy][0] = "mermer"
    mob: list[list] = []

    def m(ad, x, y, engel=True, ust=False, kaydir=True):
        mob.append([ad, int(x), kaydir_y(y) if kaydir else int(y), 1 if engel else 0, 1 if ust else 0])
    # ---- Makam
    m("hali_bordo", 4 * T, 3 * T, False)
    m("patron_masasi", 5 * T, 4 * T)
    m("koltuk_deri", 7 * T, 3 * T + 8, False)
    m("kitaplik", 1 * T, 2 * T)
    m("kitaplik", 12 * T, 2 * T)
    m("toplanti", 4 * T, 8 * T)
    m("kasa", 12 * T, 9 * T)
    m("bitki_buyuk", 1 * T, 9 * T)
    m("kure", 3 * T, 3 * T)
    m("kupa", 10 * T + 4, 2 * T + 12)
    m("tablo", 9 * T, 1 * T + 2, False, True)
    # ---- Sekreterlik
    m("masa", 18 * T, 6 * T)
    m("koltuk", 19 * T, 5 * T + 8, False)
    m("dolap", 22 * T, 2 * T)
    m("dolap", 16 * T, 2 * T)
    m("dosya", 18 * T, 9 * T)
    m("yazici", 22 * T, 9 * T)
    m("bitki", 16 * T, 9 * T)
    m("saat", 20 * T, 1 * T, False, True)
    # ---- Finans
    m("masa_altin", 29 * T, 5 * T)
    m("koltuk", 30 * T, 4 * T + 8, False)
    m("masa", 26 * T, 9 * T)
    m("koltuk", 27 * T, 8 * T + 8, False)
    m("masa_kirmizi", 33 * T, 9 * T)
    m("koltuk", 34 * T, 8 * T + 8, False)
    m("kasa", 34 * T, 2 * T)
    m("para", 32 * T, 6 * T, False)
    m("para", 26 * T, 3 * T, False)
    m("tahta", 26 * T, 2 * T)
    m("bitki_buyuk", 35 * T, 6 * T)
    # ---- Denetim
    m("sunucu", 38 * T, 2 * T)
    m("sunucu_2", 39 * T, 2 * T)
    m("sunucu", 44 * T, 2 * T)
    m("masa", 40 * T, 6 * T)
    m("koltuk", 41 * T, 5 * T + 8, False)
    m("masa_kirmizi", 42 * T, 10 * T)
    m("koltuk", 43 * T, 9 * T + 8, False)
    m("dolap", 38 * T, 8 * T)
    # ---- Haberleşme
    m("tv", 50 * T, 1 * T + 4, False, True)
    m("masa_genis", 51 * T, 5 * T)
    m("koltuk", 52 * T, 4 * T + 8, False)
    m("masa", 48 * T, 9 * T)
    m("koltuk", 49 * T, 8 * T + 8, False)
    m("masa", 54 * T, 9 * T)
    m("koltuk", 55 * T, 8 * T + 8, False)
    m("anten", 57 * T, 2 * T)
    m("bitki", 47 * T, 2 * T)
    # ---- Arşiv
    for i in range(5):
        m("kitaplik", (60 + i * 2) * T + i * 4, 2 * T)
    m("masa_genis", 65 * T, 7 * T)
    m("koltuk", 66 * T, 6 * T + 8, False)
    m("dosya", 61 * T, 8 * T)
    m("dosya", 62 * T, 9 * T)
    m("dolap", 71 * T, 8 * T)
    m("lamba", 70 * T, 6 * T)
    # ---- Koridor
    m("resepsiyon", 2 * T, 13 * T + 6)
    m("kanepe", 10 * T, 13 * T + 2)
    m("bitki_buyuk", 1 * T, 16 * T)
    m("bitki", 14 * T, 13 * T)
    m("semaver", 32 * T, 13 * T)
    m("kahve", 30 * T, 13 * T)
    m("su", 34 * T, 13 * T)
    m("masa_beyaz", 35 * T, 16 * T)
    m("otomat", 45 * T, 13 * T - 8)
    m("kanepe_bordo", 56 * T, 13 * T + 2)
    m("bitki_buyuk", 60 * T, 13 * T)
    m("asansor", 68 * T, 13 * T - 16, True, False)
    m("cop", 26 * T, 13 * T + 6)
    m("cop", 47 * T, 16 * T + 6)
    # ---- trader odaları (20'şer masa)
    for oda, liste in koltuklar().items():
        for i, (kx, ky) in enumerate(liste):
            m("masa" if oda == "spot_oda" else ["masa", "masa_mor", "masa_kirmizi", "masa_altin"][i % 4], kx - 8, ky + 8,
              kaydir=False)
            m("koltuk" if oda == "spot_oda" else "koltuk_mavi", kx, ky - 2, False, kaydir=False)
    # uzayan alanlara dekor (yeni koordinatlar, kaydırmasız)
    for x, y, ad in ((3, 12, "kanepe"), (9, 12, "bitki_buyuk"), (17, 12, "dosya"), (21, 12, "bitki"), (26, 12, "kanepe_bordo"),
                     (33, 12, "su"), (39, 12, "yazici"), (43, 11, "sunucu_2"), (48, 12, "kanepe"), (56, 12, "bitki_buyuk"),
                     (61, 12, "dosya"), (68, 12, "kanepe_bordo"), (2, 43, "bitki_buyuk"), (7, 43, "kanepe"), (12, 43, "bitki"),
                     (18, 43, "kahve"), (23, 43, "bitki_buyuk"), (28, 43, "kure"), (33, 43, "bitki"), (38, 43, "dolap"),
                     (43, 43, "bitki_buyuk"), (48, 43, "su"), (53, 43, "bitki"), (59, 43, "kanepe"), (66, 43, "bitki_buyuk"),
                     (70, 43, "bitki")):
        m(ad, x * T, y * T, kaydir=False)
    m("hali_lacivert", 30 * T, 16 * T, False, kaydir=False)
    m("tahta", 6 * T, 19 * T + 2, False, True)
    m("tahta", 62 * T, 19 * T + 2, False, True)
    m("bitki_buyuk", 14 * T, 38 * T - 8)
    m("bitki_buyuk", 57 * T, 38 * T - 8)
    # ---- spot masası
    m("tv", 19 * T, 19 * T + 4, False, True)
    m("masa_genis", 20 * T, 23 * T)
    m("koltuk", 21 * T, 22 * T - 2, False)
    m("masa", 17 * T + 8, 28 * T)
    m("koltuk", 18 * T, 27 * T - 2, False)
    m("masa_kirmizi", 22 * T + 8, 28 * T)
    m("koltuk", 23 * T, 27 * T - 2, False)
    m("tahta", 18 * T, 33 * T)
    m("bitki", 24 * T, 33 * T)
    m("kahve", 25 * T, 37 * T)
    # ---- laboratuvarlar
    for x0, oda in ((27, "lab_spot"), (37, "lab_kaldirac")):
        m("masa_beyaz", (x0 + 3) * T, 23 * T)
        m("koltuk", (x0 + 4) * T, 22 * T - 2, False)
        for sx, sy in ((x0 + 1, 28), (x0 + 6, 28), (x0 + 1, 33), (x0 + 6, 33)):
            m("lab_tezgah", (sx - 1) * T, sy * T - 6)
        m("sunucu_2", (x0 + 8) * T, 20 * T)
        m("tahta", (x0 + 1) * T, 19 * T + 2, False, True)
        m("bitki", (x0 + 8) * T, 37 * T)
    # ---- kaldıraç masası
    m("tv_2", 49 * T, 19 * T + 4, False, True)
    m("masa_genis", 50 * T, 23 * T)
    m("koltuk", 51 * T, 22 * T - 2, False)
    m("masa_mor", 47 * T + 8, 28 * T)
    m("koltuk", 48 * T, 27 * T - 2, False)
    m("masa_altin", 52 * T + 8, 28 * T)
    m("koltuk", 53 * T, 27 * T - 2, False)
    m("tahta", 48 * T, 33 * T)
    m("bitki", 54 * T, 33 * T)
    # yürüme ızgarası
    yurur = [[1 if zemin[y][x] and not duvar[y][x] else 0 for x in range(W)] for y in range(H)]
    for ad, x, y, engel, ust in mob:
        if not engel:
            continue
        from .piksel import MOBILYA
        t = MOBILYA[ad]()
        x0, y0 = x // T, (y + t.h * 2 // 3) // T
        x1, y1 = (x + t.w - 1) // T, (y + t.h - 1) // T
        for yy in range(max(0, y0), min(H, y1 + 1)):
            for xx in range(max(0, x0), min(W, x1 + 1)):
                yurur[yy][xx] = 0
    personel = _personel()
    for p in personel:
        kx, ky = p["koltuk"][0] // T, (p["koltuk"][1] + 16) // T
        if 0 <= ky < H:
            yurur[ky][kx] = 1
    for oda, liste in koltuklar().items():
        for kx, ky in liste:
            yurur[(ky + 16) // T][kx // T] = 1
    noktalar = {"cikis": [0, 17], "cay": [32, 17], "kahve": [30, 17], "su": [34, 17], "asansor": [69, 17],
                "bekleme": [11, 17], "wc": [72, 16], "pencere_makam": [3, 6], "toplanti": [[5, 10], [9, 10], [7, 7]],
                "otomat": [45, 17]}
    for kod, ad, x0, y0, x1, y1, z in ODALAR:
        noktalar[f"oda_{kod}"] = [(x0 + x1) // 2, (y0 + y1) // 2]
    return {"w": W, "h": H, "karo": T, "zemin": zemin, "duvar": duvar, "mobilya": mob, "yurur": yurur,
            "odalar": [{"kod": k, "ad": a, "x0": x0, "y0": y0, "x1": x1, "y1": y1} for k, a, x0, y0, x1, y1, _ in ODALAR],
            "kapilar": KAPILAR, "personel": personel, "koltuk": koltuklar(), "noktalar": noktalar}


def uret(hedef: Path = WEB) -> dict:
    p = plan()
    kars = {x["kod"]: x["gorunum"] for x in p["personel"]}
    for taraf in ("spot", "kaldirac"):
        for i in range(24):
            kars[f"t{taraf[0]}{i}"] = trader_gorunum(taraf, i)
    atlas = atlas_uret(kars, hedef)
    (hedef / "ofis.json").write_text(json.dumps(p, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    from .pfont import glif_json, logo
    (hedef / "glif.json").write_text(glif_json(), encoding="utf-8")
    logo(6).save(hedef / "logo.png")
    simge(hedef / "simge.png", hedef.parent.parent / "simge.ico")
    return {"atlas": len(atlas), "mobilya": len(p["mobilya"]), "personel": len(p["personel"])}


def simge(png: Path, ico: Path | None = None):
    """Uygulama simgesi: koyu yuvarlak kare üzerinde altın piksel 'E' + camgöbeği 'v2' noktası."""
    from PIL import Image as _I, ImageDraw as _D
    n = 256
    im = _I.new("RGBA", (n, n), (0, 0, 0, 0))
    d = _D.Draw(im)
    d.rounded_rectangle([8, 8, n - 8, n - 8], 44, fill=RENK["zemin"] + (255,), outline=RENK["cizgi"] + (255,), width=6)
    E_ = ["######", "######", "##    ", "##### ", "##### ", "##    ", "##    ", "######", "######"]
    o = 18
    x0, y0 = (n - 6 * o) // 2 - 10, (n - 9 * o) // 2
    for sy, sat in enumerate(E_):
        for sx, c in enumerate(sat):
            if c == "#":
                d.rectangle([x0 + sx * o + 6, y0 + sy * o + 6, x0 + (sx + 1) * o + 5, y0 + (sy + 1) * o + 5], fill=(120, 80, 20, 255))
                d.rectangle([x0 + sx * o, y0 + sy * o, x0 + (sx + 1) * o - 1, y0 + (sy + 1) * o - 1], fill=RENK["altin"] + (255,))
    d.rectangle([n - 70, n - 74, n - 44, n - 48], fill=RENK["spot"] + (255,))
    im.save(png)
    if ico:
        im.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


# ----------------------------------------------------------------------- sahne (Pillow) — Telegram oda görseli
_ON: dict = {}


def _yukle():
    if not _ON:
        if not (WEB / "atlas.png").exists():
            uret()
        _ON["atlas"] = Image.open(WEB / "atlas.png").convert("RGBA")
        _ON["yer"] = json.loads((WEB / "atlas.json").read_text(encoding="utf-8"))
        _ON["plan"] = json.loads((WEB / "ofis.json").read_text(encoding="utf-8"))
    return _ON


def _parca(ad: str):
    o = _yukle()
    x, y, w, h = o["yer"][ad]
    return o["atlas"].crop((x, y, x + w, y + h))


def vardiya(saat: int) -> str:
    if 8 <= saat < 18:
        return "gunduz"
    if saat >= 18 or saat < 2:
        return "aksam"
    return "gece"


def sahne(saat: int | None = None, traderlar: dict | None = None) -> Image.Image:
    """Tüm ofisin anlık görüntüsü (oturan personel + odadaki trader'lar)."""
    import time as _t
    o = _yukle()
    p = o["plan"]
    saat = _t.localtime().tm_hour if saat is None else saat
    v = vardiya(saat)
    pencere = {"gunduz": "gun", "aksam": "aksam", "gece": "gece"}[v]
    im = Image.new("RGBA", (W * T, H * T), RENK["zemin"] + (255,))
    for y in range(H):
        for x in range(W):
            z = p["zemin"][y][x]
            if z:
                im.alpha_composite(_parca(f"z_{z}"), (x * T, y * T))
            d = p["duvar"][y][x]
            if d:
                ad = f"d_{d}_{pencere}" if d == "yuz_pencere" else f"d_{d}"
                im.alpha_composite(_parca(ad), (x * T, y * T))
    cizilecek = []
    for ad, x, y, engel, ust in p["mobilya"]:
        cizilecek.append((y + (_yukle()["yer"][f"m_{ad}"][3]) - (0 if not ust else 1000), "m", f"m_{ad}", x, y))
    for kisi in p["personel"]:
        if kisi["vardiya"] in (v, "surekli") or (kisi["vardiya"] == "gunduz" and v == "aksam" and saat < 20 and
                                                 kisi["kod"] in ("patron", "finans", "lab_spot")):
            kx, ky = kisi["koltuk"]
            cizilecek.append((ky + 22, "k", f"k_{kisi['kod']}_a_otur0", kx, ky - 4))
    for oda, kim in (traderlar or {}).items():
        for i, (tid, isim) in enumerate(kim[:20]):
            kx, ky = p["koltuk"][oda][i]
            harf = "s" if oda == "spot_oda" else "k"
            cizilecek.append((ky + 22, "k", f"k_t{harf}{zlib.crc32(str(tid).encode()) % 24}_a_otur0", kx, ky - 4))
    for _, tur, ad, x, y in sorted(cizilecek, key=lambda c: c[0]):
        im.alpha_composite(_parca(ad), (int(x), int(y)))
    if v != "gunduz":
        kat = Image.new("RGBA", im.size, (10, 16, 40, 70 if v == "aksam" else 120))
        im.alpha_composite(kat)
    return im


def oda_resmi(m, oda: str, kod: str | None = None, olcek: int = 3) -> bytes | None:
    o = _yukle()
    rr = next((r for r in o["plan"]["odalar"] if r["kod"] == oda), None)
    if not rr:
        return None
    traderlar = {}
    if m is not None:
        for taraf, od in (("spot", "spot_oda"), ("kaldirac", "kaldirac_oda")):
            traderlar[od] = [(t["id"], t.get("ad")) for t in m.kayit.liste(taraf, ("oda", "deneme"))]
    im = sahne(traderlar=traderlar)
    x0, y0 = max(0, (rr["x0"] - 1) * T), max(0, (rr["y0"] - 2) * T)
    x1, y1 = min(W * T, (rr["x1"] + 2) * T), min(H * T, (rr["y1"] + 2) * T)
    if oda == "koridor":
        x0, x1 = 20 * T, 52 * T
    kes = im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * olcek, (y1 - y0) * olcek), Image.NEAREST)
    son = Image.new("RGB", (kes.width, kes.height + 56), RENK["zemin"])
    son.paste(kes, (0, 56))
    d = ImageDraw.Draw(son)
    ciz(d, 16, 14, rr["ad"], RENK["altin"], olcek=4)
    ciz(d, son.width - genislik("ETRE V2", 3) - 16, 18, "ETRE V2", RENK["soluk"], olcek=3, ingilizce=True)
    b = io.BytesIO()
    son.save(b, "PNG", optimize=True)
    return b.getvalue()


if __name__ == "__main__":
    print(uret())
