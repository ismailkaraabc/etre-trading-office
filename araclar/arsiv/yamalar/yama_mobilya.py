"""21 Eki: mobilya çeşitliliği — bilgisayar türleri (tek/çift monitör, laptop, iMac, geniş ekran), koltuk türleri
(ofis, file sırtlı, oyuncu, beyaz), masa renkleri; trader odalarında her koltuk/masa farklı birleşim."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")

PC = r'''def _pc(s: S, u, v, tur: str = "tek"):
    """Masa üstü bilgisayar türleri (u, v = ana ekranın ayak merkezi; ekranlar izleyiciye arkası dönük)."""
    if tur == "tek":
        return _monitor(s, u, v)
    if tur == "cift":                                   # iki monitör, hafif açılı
        _monitor(s, u - 0.05, v - 0.1)
        kutu(s, u + 0.55, v - 0.02, u + 0.6, v + 0.05, 15, 19, K["gri_k"], cizgi=False)
        kutu(s, u + 0.38, v - 0.04, u + 0.98, v + 0.06, 19, 31, K["koyu"], ust=acik(K["koyu"], 0.3))
        return
    if tur == "laptop":                                 # açık dizüstü: alçak taban + ekran
        kutu(s, u - 0.25, v - 0.1, u + 0.25, v + 0.25, 15, 16, K["metal"], cizgi=False)
        kutu(s, u - 0.25, v - 0.12, u + 0.25, v - 0.06, 16, 24, acik(K["metal"], 0.2), ust=acik(K["metal"], 0.5))
        s.n(*s.P(u, v - 0.06, 20), hx("FFFFFF"))
        return
    if tur == "imac":                                   # beyaz ince gövde, alt çene
        kutu(s, u - 0.04, v - 0.03, u + 0.04, v + 0.03, 15, 18, hx("D9DDE6"), cizgi=False)
        kutu(s, u - 0.4, v - 0.02, u + 0.4, v + 0.03, 18, 34, hx("F4F5F8"), ust=hx("FFFFFF"))
        kutu(s, u - 0.4, v - 0.02, u + 0.4, v + 0.03, 18, 21, hx("C9CED9"), cizgi=False)
        return
    if tur == "genis":                                  # kavisli geniş ekran
        kutu(s, u + 0.1, v - 0.04, u + 0.2, v + 0.04, 15, 19, K["gri_k"], cizgi=False)
        kutu(s, u - 0.35, v - 0.03, u + 0.75, v + 0.05, 19, 29, K["koyu"], ust=acik(K["koyu"], 0.35))
        kutu(s, u - 0.42, v - 0.08, u - 0.32, v + 0.04, 19, 29, K["koyu"], cizgi=False)
        kutu(s, u + 0.72, v - 0.08, u + 0.82, v + 0.04, 19, 29, K["koyu"], cizgi=False)
        return
    _monitor(s, u, v)


'''
s = s.replace("def masa(renk=None, ust=None, monitor=True, susler=0) -> S:", PC +
              "def masa(renk=None, ust=None, monitor=True, susler=0, pc=\"tek\") -> S:", 1)
s = s.replace("""    if monitor:
        _monitor(s, 0.42, 0.5)""", """    if monitor:
        _pc(s, 0.42, 0.5, pc)""", 1)

KOLTUK = r'''def koltuk(renk=None, deri=False, tip: str = "ofis") -> S:
    """tip: ofis (klasik) · file (file sırtlı, ızgara) · oyun (yüksek sırt, şeritli, baş yastığı) · tabure."""
    renk = renk or K["mavi"]
    s = nesne_tuvali(1, 1, 34)
    cx, cy = s.P(0.5, 0.5, 0)
    for dx, dy in ((-6, 0), (6, 0), (0, -3), (0, 3), (-4, 2), (4, -2)):
        s.r(cx + dx - 1, cy + dy - 1, cx + dx, cy + dy, K["koyu"])
    s.d.line([cx - 6, cy, cx + 6, cy], fill=K["koyu"])
    s.d.line([cx, cy - 3, cx, cy + 3], fill=K["koyu"])
    kutu(s, 0.46, 0.46, 0.54, 0.54, 1, 8, K["gri_k"], cizgi=False)
    kutu(s, 0.22, 0.25, 0.78, 0.78, 8, 11, renk)                             # oturak
    if tip == "tabure":
        return s
    if tip == "file":
        kutu(s, 0.22, 0.17, 0.78, 0.27, 10, 24, koyu(renk, 0.8))             # çerçeve
        kutu(s, 0.26, 0.18, 0.74, 0.26, 12, 22, acik(renk, 0.35), cizgi=False)
        for z in (14, 17, 20):
            s.cizgi((0.26, 0.26, z), (0.74, 0.26, z), koyu(renk, 0.75))
    elif tip == "oyun":
        vurgu = hx("E2493B") if renk != hx("E2493B") else K["koyu"]
        kutu(s, 0.2, 0.14, 0.8, 0.3, 10, 30, koyu(renk, 0.95))              # yüksek sırt
        kutu(s, 0.44, 0.27, 0.56, 0.31, 12, 29, vurgu, cizgi=False)          # orta şerit
        kutu(s, 0.3, 0.29, 0.7, 0.33, 25, 28, vurgu, cizgi=False)            # baş yastığı
        kutu(s, 0.16, 0.2, 0.24, 0.34, 18, 28, koyu(renk, 0.8), cizgi=False) # kanatlar
        kutu(s, 0.76, 0.2, 0.84, 0.34, 18, 28, koyu(renk, 0.8), cizgi=False)
    else:
        yuk = 26 if deri else 22
        kutu(s, 0.2, 0.16, 0.8, 0.3, 10, yuk, koyu(renk, 0.95))              # sırt (−gy tarafı)
    kutu(s, 0.18, 0.3, 0.26, 0.72, 11, 15, koyu(renk, 0.8), cizgi=False)     # kolçaklar
    kutu(s, 0.74, 0.3, 0.82, 0.72, 11, 15, koyu(renk, 0.8), cizgi=False)
    return s


'''
a = s.index("def koltuk(renk=None, deri=False) -> S:")
b = s.index("def kanepe(")
s = s[:a] + KOLTUK + s[b:]

EK = r'''
# 21 Eki: çeşitlilik — bilgisayar ve koltuk türleri, masa renkleri
MOBILYA.update({
    "masa_cift": lambda: masa(susler=1, pc="cift"), "masa_laptop": lambda: masa(susler=2, pc="laptop"),
    "masa_imac": lambda: masa(K["beyaz_y"], K["beyaz"], susler=3, pc="imac"), "masa_genis": lambda: masa(pc="genis"),
    "masa_ceviz_cift": lambda: masa(K["ceviz_y"], K["ceviz"], susler=2, pc="cift"),
    "masa_siyah_laptop": lambda: masa(hx("3A3F55"), hx("4A5068"), susler=1, pc="laptop"),
    "masa_ceviz_genis": lambda: masa(K["ceviz_y"], K["ceviz"], susler=3, pc="genis"),
    "masa_beyaz_cift": lambda: masa(K["beyaz_y"], K["beyaz"], susler=1, pc="cift"),
    "koltuk_file": lambda: koltuk(K["koyu"], tip="file"), "koltuk_file_gri": lambda: koltuk(K["gri_k"], tip="file"),
    "koltuk_oyun": lambda: koltuk(hx("2B2F36"), tip="oyun"), "koltuk_oyun_mavi": lambda: koltuk(K["mavi"], tip="oyun"),
    "koltuk_oyun_yesil": lambda: koltuk(hx("1F8F6B"), tip="oyun"), "koltuk_beyaz": lambda: koltuk(hx("F2F2F6")),
    "koltuk_oyun_mor": lambda: koltuk(K["mor"], tip="oyun"), "tabure": lambda: koltuk(K["turuncu"], tip="tabure"),
})
for _k in ("masa_cift", "masa_laptop", "masa_imac", "masa_genis", "masa_ceviz_cift", "masa_siyah_laptop",
           "masa_ceviz_genis", "masa_beyaz_cift"):
    TABAN[_k] = (2, 1)
ENGELSIZ |= {"koltuk_file", "koltuk_file_gri", "koltuk_oyun", "koltuk_oyun_mavi", "koltuk_oyun_yesil", "koltuk_beyaz",
             "koltuk_oyun_mor", "tabure"}
SPOT_MASALAR = ["masa_cift", "masa_laptop", "masa", "masa_genis", "masa_siyah_laptop", "masa_a", "masa_imac", "masa_b"]
SPOT_KOLTUK = ["koltuk_oyun", "koltuk_oyun_yesil", "koltuk_file", "koltuk", "koltuk_oyun_mavi", "koltuk_beyaz"]
KAL_MASALAR = ["masa_ceviz_cift", "masa_genis", "masa_ceviz", "masa_beyaz_cift", "masa_ceviz_genis", "masa_imac", "masa_c",
               "masa_cift"]
KAL_KOLTUK = ["koltuk_deri", "koltuk_file", "koltuk_mor", "koltuk_file_gri", "koltuk_oyun_mor", "koltuk_deri"]
'''
anahtar = 'ANIM = {"sunucu": "sunucu_2"'
i = s.index(anahtar)
j = s.index("\n", i) + 1
s = s[:j] + EK + s[j:]

s = s.replace('''            oturak(["masa", "masa_a", "masa_b", "masa_c"][(i * 7) % 4], "koltuk_mor" if kal else "koltuk", kx, ky)''',
              '''            ml, kl = (KAL_MASALAR, KAL_KOLTUK) if kal else (SPOT_MASALAR, SPOT_KOLTUK)
            oturak(ml[(i * 5) % len(ml)], kl[(i * 7 + i // 4) % len(kl)], kx, ky)''', 1)
s = s.replace('''        oturak("masa", kol, x0 + 1, 14)
        oturak("masa_a", kol, x0 + 4, 14)''', '''        oturak("masa_cift" if kol == "koltuk" else "masa_ceviz_cift", "koltuk_oyun" if kol == "koltuk" else "koltuk_deri",
               x0 + 1, 14)
        oturak("masa_genis", "koltuk_file", x0 + 4, 14)''', 1)
s = s.replace('''        oturak("masa_c", kol, x0 + 1, 18)
        oturak("masa_b", kol, x0 + 4, 18)''', '''        oturak("masa_laptop", kol, x0 + 1, 18)
        oturak("masa_b", "koltuk_file_gri", x0 + 4, 18)''', 1)
P.write_text(s, encoding="utf-8")
print("mobilya tamam")
