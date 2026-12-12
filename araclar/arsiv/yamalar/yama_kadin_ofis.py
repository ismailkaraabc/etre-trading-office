"""21 Eki (kullanıcı isteği): patron dışında ofisteki herkes kadın — personel ve trader'lar. Kıyafetler şık, yazlık
ofis tarzı (askılı bluz, elbise, etek, topuklu). Erkek isimleri kadın isimlerine çevrilir; Türkçe ek uyumu korunsun diye
son hecesi ve harf tipi aynı isimler seçildi (Kaan'a -> Nurcan'a, Murat Bey'e -> Meltem Hanım'a)."""
import re
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"

BEY_EK = [("Bey'e", "Hanım'a"), ("Bey'in", "Hanım'ın"), ("Bey'i", "Hanım'ı"), ("Bey'le", "Hanım'la"),
          ("Bey'den", "Hanım'dan"), ("Bey'de", "Hanım'da"), ("Bey'ler", "Hanım'lar")]
ISIM = [("Murat Bey", "Meltem Hanım"), ("Hakan Bey", "Hande Hanım"), ("Hasan Usta", "Hatice Abla"),
        ("Kemal Usta", "Kevser Abla"), ("Volkan", "Vildan"), ("Tolga", "Tuğba"), ("Rıza", "Rana"), ("Kaan", "Nurcan"),
        ("Burak", "Bahar"), ("Sinan", "Canan"), ("Ozan", "Nazan"), ("Dr. Emre", "Dr. Emine"), ("Arda", "Asya")]


def cevir(metin: str) -> str:
    for eski, yeni in ISIM:
        if eski.endswith(" Bey"):
            kok = eski[:-4]
            for ek, yek in BEY_EK:
                metin = metin.replace(f"{kok} {ek}", f"{yeni.split(' ')[0]} {yek}")
        metin = re.sub(rf"(?<![\wçğıöşüÇĞİÖŞÜ]){re.escape(eski)}(?![\wçğıöşüÇĞİÖŞÜ])", yeni, metin)
    return metin


dosyalar = list((KOK / "sozler").glob("*.py")) + [KOK / "ajanlar" / "bolumler.py", KOK / "gorsel" / "izo.py",
                                                  KOK / "web" / "ofis.js"]
for p in dosyalar:
    s = p.read_text(encoding="utf-8")
    y = cevir(s)
    if y != s:
        p.write_text(y, encoding="utf-8")
        print("isimler:", p.name)

# ---------------------------------------------------------------- görünüm: personel ve trader'lar
P = KOK / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")

# insan(): kadın detayları — askılı (kollar ten), elbise (gövde + etek aynı renk), ruj, kirpik, topuklu
s = s.replace('''    kol = koyu(ust, 0.92)
    for yan in (-1, 1):''', '''    kol = ten if k.get("askili") else koyu(ust, 0.92)      # askılı bluz/elbise: kollar açık
    for yan in (-1, 1):''', 1)
s = s.replace('''        if k.get("etek"):
            B(-w - 0.01, w + 0.01, -d_ - 0.01, d_ + 0.01, z_bel - 4, z_bel + 1, alt)''',
              '''        if k.get("etek"):
            etek_r = ust if k.get("elbise") else alt
            B(-w - 0.01, w + 0.01, -d_ - 0.01, d_ + 0.01, z_bel - 4, z_bel + 1, etek_r)''', 1)
s = s.replace('''        x, y = Pf(0.0, fy, z_bas + 2)
        s.r(x - 1, y, x + 1, y, koyu(ten, 0.72))                                             # ağız''',
              '''        x, y = Pf(0.0, fy, z_bas + 2)
        s.r(x - 1, y, x + 1, y, hx(k.get("ruj") or "B8475A") if k.get("kadin") else koyu(ten, 0.72))   # ağız
        if k.get("kadin"):                                                                   # kirpik
            for sv in (-0.05, 0.05):
                x2, y2 = Pf(sv + 0.02, fy, z_bas + 6)
                s.n(x2, y2, goz)''', 1)
s = s.replace('''        if k.get("askili") if False else False:''', '', 1)
if '"askili"' in s and 'askı izi' not in s:
    s = s.replace('''        if k.get("kravat"):
            kr = hx(k["kravat"])''', '''        if k.get("askili"):                                                                  # askı izi
            for sv in (-w * 0.6, w * 0.6):
                s.d.line([Pf(sv, fz, z_omuz), Pf(sv, fz, z_omuz - 2)], fill=ust)
        if k.get("kravat"):
            kr = hx(k["kravat"])''', 1)

# _personel(): patron hariç herkes kadın görünümü
a = s.index("def _personel() -> list[dict]:")
b = s.index("AYAKTA = {", a)
blok = s[a:b]
blok = blok.replace('''    asist = [("lab_spot", 15, 13),''', '''    KADIN_SAC = ["uzun", "dalgali", "at_kuyrugu", "topuz", "uzun", "dalgali"]
    asist = [("lab_spot", 15, 13),''')
blok = blok.replace('''        ek(f"asistan{i+1}", r.choice(["Mert", "Ceren", "Bora", "Nil", "Onur", "Pelin", "Kerem", "İpek"]),''',
                    '''        ek(f"asistan{i+1}", ["Merve", "Ceren", "Burcu", "Nil", "Oya", "Pelin", "Gizem", "İpek"][i],''')
blok = blok.replace('''           sac_stil=r.choice(["kisa", "uzun", "topuz", "yan", "kivircik"]), ust="FAFBFF",''',
                    '''           sac_stil=r.choice(KADIN_SAC), ust="FAFBFF",''')
blok = blok.replace('''    return P
''', '''    # 21 Eki (kullanıcı isteği): patron hariç herkes kadın — şık yazlık ofis kıyafetleri
    rk = random.Random(7)
    for i, p in enumerate(P):
        if p["kod"] == "patron":
            continue
        g = p["gorunum"]
        for x in ("sakal", "biyik", "kravat"):
            g.pop(x, None)
        if g.get("sac_stil") in (None, "kisa", "kel", "kivircik", "yan", "kep"):
            g["sac_stil"] = rk.choice(["uzun", "dalgali", "at_kuyrugu", "topuz"])
        g.update(kadin=True, etek=True, ruj=rk.choice(["B8475A", "C2566B", "9E3D52"]),
                 ayakkabi=rk.choice(["2A2420", "B5523F", "1E1A18", "7A4428"]))
        if g.get("desen") in ("ceket", "yelek", "kapsonlu"):
            g["desen"] = rk.choice(["ceket", None])
        if p["kod"] not in ("temizlik", "guvenlik", "cayci") and not str(p["kod"]).startswith(("asistan", "lab_")):
            if rk.random() < 0.6:
                g.update(askili=True, elbise=rk.random() < 0.5, desen=None)
        g["beden"] = rk.choice(["ince", "normal"])
    return P
''')
s = s[:a] + blok + s[b:]

# trader_gorunum(): kadın trader'lar
a = s.index("def trader_gorunum(taraf: str, i: int) -> dict:")
b = s.index("def plan() -> dict:", a)
s = s[:a] + r'''def trader_gorunum(taraf: str, i: int) -> dict:
    """Trader'lar (21 Eki: hepsi kadın): ten, saç, kıyafet ve aksesuar çeşitli; taraf başına 24 görünüm."""
    r = random.Random(f"{taraf}{i}")
    ten = r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66", "A8714E", "EBBE98", "8D5A3B", "F3D2B5"])
    sac = r.choice(["1E1A18", "2A1F1A", "4A2C1E", "7A3B22", "C98D2C", "E8C46A", "B4507A", "D9A066", "5A2F1E"])
    g = {"ten": ten, "sac": sac, "kadin": True, "etek": True, "beden": r.choice(["ince", "normal"]),
         "boy": r.choice(["kisa", "normal", "normal", "uzun"]), "sac_stil": r.choice(["uzun", "dalgali", "at_kuyrugu", "topuz", "uzun"]),
         "alt": r.choice(["2A2F3A", "34405A", "6B4A3A", "1E1A18", "7A2E3E"]),
         "ayakkabi": r.choice(["2A2420", "B5523F", "1E1A18", "E2AE45"]), "gozluk": r.random() < 0.2,
         "kupe": r.random() < 0.5, "kolye": r.random() < 0.35, "ruj": r.choice(["B8475A", "C2566B", "9E3D52"])}
    if taraf == "spot":
        g.update(ust=r.choice(["2CC6A8", "F59A3B", "3B6CE6", "E2493B", "F07AA8", "1FB8B2", "B04A9A", "F6CB45"]),
                 ust2=r.choice(["FFFFFF", "2B2F36", "F6CB45"]), kulaklik=r.random() < 0.3,
                 desen=r.choice([None, None, "cizgili", "logo"]), askili=r.random() < 0.55)
    else:
        g.update(ust=r.choice(["E9EEF5", "2D3F66", "6B2F3A", "3A3F4A", "C9B79C", "F2E6E6", "7A2E3E"]),
                 ust2=r.choice(["E9EEF5", "2D3F66", "F2E6E6"]), desen=r.choice([None, "ceket", "ceket"]),
                 askili=r.random() < 0.4)
    if g.get("askili"):
        g["elbise"] = r.random() < 0.5
        g["desen"] = None
    return g


''' + s[b:]
P.write_text(s, encoding="utf-8")
print("görünüm tamam")
