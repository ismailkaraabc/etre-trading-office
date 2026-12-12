"""21 Eki: lobi logo panosu — programın kendi logosu (pfont.logo: altın kalın ETRE + yeşil v2) panonun izleyiciye
bakan yüzüne izometrik eğimle (her 1 px sağa 0,5 px aşağı) işlenir; 3 karo genişliğinde koyu lacivert, ince çerçeveli,
alt kenarında altın şerit ve arkadan aydınlatma parıltısı olan bir resepsiyon duvarı."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")
a = s.index("def logo_pano() -> S:")
b = s.index("def iki_duvar(yon: str) -> S:")
s = s[:a] + r'''def logo_pano() -> S:
    """Resepsiyon arkasındaki logo duvarı (3×1 karo): logo panonun +gy yüzüne izometrik eğimle işlenir."""
    from .pfont import logo
    s = nesne_tuvali(3, 1, 52)
    lac = hx("1F2236")
    kutu(s, 0.04, 0.42, 2.96, 0.6, 0, 46, lac, ust=hx("2E3352"))                 # pano gövdesi
    yuz_sol(s, 0.1, 2.9, 0.6, 3, 43, hx("262A42"))                              # yüz (çerçeve içi)
    s.cizgi((0.1, 0.6, 43), (2.9, 0.6, 43), hx("3A4068"))                       # üst çerçeve ışığı
    yuz_sol(s, 0.25, 2.75, 0.6, 9, 10, K["altin"])                              # altın şerit
    for z in range(4, 9):                                                       # alttan arka ışık
        yuz_sol(s, 0.2, 2.8, 0.6, z, z + 1, (233, 162, 27, max(0, 70 - (z - 4) * 14)))
    lg = logo(1, alt=False)                                                     # 46×11 px
    lg = lg.transform((lg.width, lg.height + lg.width // 2 + 1), Image.AFFINE, (1, 0, 0, -0.5, 1, 0),
                      resample=Image.NEAREST)
    u0 = 1.5 - lg.width / 32                                                    # yatayda ortala (1 karo = 16 px)
    x, y = s.P(u0, 0.6, 31)
    s.im.alpha_composite(lg, (int(x), int(y)))
    return s


''' + s[b:]
s = s.replace('TABAN["logo_pano"] = (2, 1)', 'TABAN["logo_pano"] = (3, 1)', 1)
s = s.replace('m("logo_pano", 43, 26)', 'm("logo_pano", 42, 26)', 1)
P.write_text(s, encoding="utf-8")
print("logo panosu tamam")
