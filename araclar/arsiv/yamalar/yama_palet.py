"""21 Eki — gerçekçi ama renkli palet (kullanıcının gönderdiği üstten ofis görseli: arduvaz mavi-gri duvarlar,
açık meşe parke, kahverengi deri koltuklar, ahşap masalar, doğal kumaş tonları). Ayrıca saç yan hacmi."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")
a = s.index("K = {   # palet:")
b = s.index("}\n", a) + 2
s = s[:a] + '''K = {   # palet (21 Eki): gerçekçi ama renkli — arduvaz mavi-gri duvar, meşe parke, ceviz/meşe masa, deri koltuk
    "kontur": hx("232634"), "golge": (24, 28, 44, 58),
    "duvar_a": hx("7F98A8"), "duvar_b": hx("6C8595"), "duvar_kapak": hx("B7C7D1"), "supurge": hx("44576A"),
    "masa": hx("D9B385"), "masa_y": hx("C39966"), "masa_k": hx("9E784C"),
    "ceviz": hx("9A6038"), "ceviz_y": hx("7C4A28"), "beyaz": hx("F1F2F0"), "beyaz_y": hx("D3D7D6"),
    "mavi": hx("4D6E9E"), "mavi_k": hx("3A5680"), "mor": hx("7A68A8"), "yesil": hx("4C8F62"), "kirmizi": hx("B5523F"),
    "turuncu": hx("D98B48"), "sari": hx("E2BF5E"), "turkuaz": hx("3E9C98"), "pembe": hx("C97A94"),
    "gri": hx("BFC4C8"), "gri_k": hx("7E868F"), "koyu": hx("343A48"), "metal": hx("A3AAB3"),
    "ekran": hx("232A3E"), "cam": (170, 205, 225, 105), "bolme": hx("AEBCC8"), "bolme_k": hx("8597A6"),
    "toprak": hx("B86A44"), "yaprak": hx("4E9B4A"), "yaprak_k": hx("2F6E35"), "yaprak_a": hx("8CC46A"),
    "deri": hx("7A4428"), "altin": hx("E2AE45"),
}
''' + s[b:]
a = s.index("ZEMIN = {   # dolgu, ızgara çizgisi")
b = s.index("}\n", a) + 2
s = s[:a] + '''ZEMIN = {   # dolgu, ızgara çizgisi (21 Eki: gerçekçi tonlar)
    "koridor": (hx("DCD6C8"), hx("CBC4B4")), "tas": (hx("E3DDD0"), hx("CFC7B6")), "halifleks": (hx("A9B9B3"), hx("9AABA4")),
    "lav": (hx("D2D0CB"), hx("C1BEB7")), "lav_buyuk": (hx("D8D3C8"), hx("C6C0B3")), "beyaz": (hx("E9ECEC"), hx("D2D7D8")),
    "nane": (hx("C3D2C2"), hx("B0C2AF")), "lila": (hx("BDB6C8"), hx("ACA4B9")), "gri": (hx("C6CBD0"), hx("B2B8BF")),
    "turkuaz": (hx("A9C6C3"), hx("94B5B1")), "mavi_hali": (hx("51688C"), hx("475D80")), "mor_hali": (hx("6A5C84"), hx("5E5078")),
    "parke": (hx("D7B68A"), hx("C29F72")), "parke_koyu": (hx("A97A4E"), hx("8F6540")),
}
''' + s[b:]
# trader odası koltuk paletleri: daha doğal (deri, kumaş)
s = s.replace('''    "koltuk": lambda: koltuk(), "koltuk_mor": lambda: koltuk(K["mor"]), "koltuk_yesil": lambda: koltuk(K["yesil"]),''',
              '''    "koltuk": lambda: koltuk(K["deri"]), "koltuk_mor": lambda: koltuk(K["mor"]), "koltuk_yesil": lambda: koltuk(K["yesil"]),''', 1)
# saç: yanlar da kapalı (kafanın yan yüzü çıplak görünmesin), tepe öne doğru daha uzun
s = s.replace('''        B(-hb - 0.01, hb + 0.01, -hb - 0.01, hb * 0.35, z_bas + 9, z_bas + 12, sac, acik(sac, 0.2))   # tepe''',
              '''        B(-hb - 0.01, hb + 0.01, -hb - 0.01, hb * 0.7, z_bas + 9, z_bas + 12, sac, acik(sac, 0.2))    # tepe
        B(hb - 0.005, hb + 0.02, -hb - 0.01, hb * 0.2, z_bas + 5, z_bas + 11, sac)                   # yan (sağ)
        B(-hb - 0.02, -hb + 0.005, -hb - 0.01, hb * 0.2, z_bas + 5, z_bas + 11, sac)                 # yan (sol)''', 1)
P.write_text(s, encoding="utf-8")
print("palet tamam")
