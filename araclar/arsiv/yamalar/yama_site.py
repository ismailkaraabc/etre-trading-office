"""21 Eki — gerçekçi site planı (gerçek ofis binası/otopark hava fotoğraflarına göre):
ön cephede giriş meydanı (taş döşeme, saksılar, bank, bisiklet parkı), meydandan aşağı yaya yolu + yaya geçidi,
aşağıda iki park adası (karşılıklı sıralar, sıra sonlarında ve ortada ağaçlı yeşil adalar, engelli park yerleri,
patronun Lamborghini'si girişe en yakın yerde), sağda çevre yolu, en altta kaldırımlı ve ağaçlı cadde;
bina dibinde çalı şeridi, arka ve yanlarda doğal ağaç kümeleri, arka-sağda servis avlusu (konteyner, klima)."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")
a = s.index("def dis_ciz() -> Image.Image:")
b = s.index("# ======================================================================= sahne (Pillow)")

YENI = r'''def dis_ciz() -> Image.Image:
    """Bina çevresi (gündüz; akşam/gece ışığı sahnede eklenir). Çapa: bina dünyası (0,0) = (DX, DY).
    Binanın ÖNÜNDE (v > H) uzun şey yok: ağaçlar yalnız otopark adalarında ve caddede (binayı örtmez)."""
    import random as _r
    im = Image.new("RGBA", (GEN + 2 * DX, YUK + 2 * DY), hx("86BF5E"))
    d = ImageDraw.Draw(im)
    r = _r.Random(2110)

    def Pd(u, v, z=0):
        x, y = _Pz(u, v, z)
        return x + DX, y + DY

    def alan(u0, v0, u1, v1, renk):
        d.polygon([Pd(u0, v0), Pd(u1, v0), Pd(u1, v1), Pd(u0, v1)], fill=renk)

    def cizgi(a, b_, renk, w=1):
        d.line([Pd(*a), Pd(*b_)], fill=renk, width=w)

    # çim: biçilmiş şeritler + benekler
    for v in range(-60, H + 70, 2):
        alan(-80, v, W + 80, v + 1, hx("8CC463"))
    for _ in range(9000):
        x, y = r.randrange(im.width), r.randrange(im.height)
        im.putpixel((x, y), r.choice([(120, 176, 84, 255), (150, 204, 110, 255), (132, 190, 96, 255)]))
    # bina dibi: malç şerit + kaldırım (ön ve sağ cephe), arka/sol cephe dibinde çakıl
    alan(-1.2, -1.2, W + 1.2, 0, hx("CFC8B6")); alan(-1.2, 0, 0, H, hx("CFC8B6"))
    alan(0, H, W, H + 1, hx("8A6A4A")); alan(W, -1.2, W + 1, H, hx("8A6A4A"))
    alan(-3, H + 1, W + 6, H + 2.6, hx("D9D6CC")); alan(W + 1, -2, W + 2.6, H + 2.6, hx("D9D6CC"))
    for u in range(-3, W + 6):
        cizgi((u, H + 1), (u, H + 2.6), hx("C8C4B8"))
    # giriş meydanı (taş döşeme, desenli) + yaya yolu
    alan(38, H + 1, 49, H + 7, hx("E3D9C3"))
    for u in range(38, 49):
        for v in range(H + 1, H + 7):
            if (u + v) % 2:
                alan(u, v, u + 1, v + 1, hx("D6CAB0"))
    alan(41.5, H + 7, 45.5, H + 10, hx("E3D9C3"))
    # otopark: iki ada (karşılıklı sıralar), çevre yolu, cadde
    pu0, pu1 = 18, 64
    asf, asf2, beyaz = hx("4C505E"), hx("474B58"), hx("EDEDED")
    v1 = H + 10                                              # 1. ada üst kenarı
    alan(pu0 - 1, v1 - 0.4, pu1 + 5, H + 27.4, hx("BFC3CC"))     # bordür
    alan(pu0, v1, pu1 + 4, H + 27, asf)
    for v in range(v1, H + 27, 2):
        alan(pu0, v, pu1 + 4, v + 1, asf2)
    sira = {"A": (v1, v1 + 2.6), "B": (v1 + 5.6, v1 + 8.2), "C": (v1 + 9.2, v1 + 11.8), "D": (v1 + 14.8, v1 + 17.4)}
    for _, (a0, a1) in sira.items():                          # park çizgileri
        for u in range(pu0, pu1 + 1):
            cizgi((u, a0), (u, a1), beyaz)
    alan(pu0, v1 + 8.2, pu1, v1 + 9.2, hx("7DB357"))           # iki ada arası yeşil ayırıcı
    alan(pu0, v1 + 8.2, pu1, v1 + 8.35, hx("BFC3CC")); alan(pu0, v1 + 9.05, pu1, v1 + 9.2, hx("BFC3CC"))
    for u0_, u1_ in ((pu0 - 3, pu0), (40.6, 41.9), (45.1, 46.4)):  # sıra sonu ve ortadaki yeşil adalar
        for a0, a1 in ((v1, v1 + 2.6), (v1 + 5.6, v1 + 8.2), (v1 + 9.2, v1 + 11.8), (v1 + 14.8, v1 + 17.4)):
            alan(u0_, a0, u1_, a1, hx("7DB357"))
    for a0, a1 in ((v1 + 2.6, v1 + 5.6), (v1 + 11.8, v1 + 14.8)):  # şerit ok işaretleri
        for u in range(pu0 + 3, pu1, 9):
            cizgi((u, (a0 + a1) / 2), (u + 1.2, (a0 + a1) / 2), hx("D6D6D6"))
    for u in (41, 42, 43, 44, 45):                               # yaya geçidi (zebra) iki şeritte
        for a0, a1 in ((v1 + 2.6, v1 + 5.6), (v1 + 11.8, v1 + 14.8)):
            pass
    for i in range(6):
        for a0 in (v1 + 2.6, v1 + 11.8):
            alan(42, a0 + 0.2 + i * 0.5, 45, a0 + 0.4 + i * 0.5, hx("F2F2F2"))
    for u in (pu0 + 1, pu0 + 2):                               # engelli park yerleri (girişe yakın değil: yürüme yolu kenarı)
        pass
    for u in (39, 40):
        alan(u + 0.1, v1 + 0.1, u + 0.9, v1 + 2.5, hx("2F6FD6"))
        cx, cy = Pd(u + 0.5, v1 + 1.3)
        d.ellipse([cx - 3, cy - 2, cx + 3, cy + 2], outline=beyaz)
    alan(pu1, v1, pu1 + 4, H + 27, asf)                          # sağ çevre yolu
    # cadde + kaldırımlar
    cv0 = H + 30
    alan(-80, cv0 - 2, W + 80, cv0, hx("D9D6CC")); alan(-80, cv0 + 5, W + 80, cv0 + 7, hx("D9D6CC"))
    alan(-80, cv0, W + 80, cv0 + 5, hx("50545F"))
    for u in range(-78, W + 78, 3):
        alan(u, cv0 + 2.4, u + 1.5, cv0 + 2.6, hx("F2C230"))
    alan(pu1, H + 27, pu1 + 4, cv0, asf)                          # otopark çıkışı caddeye
    for i in range(8):
        alan(pu1 + 0.2 + i * 0.5, cv0 + 0.3, pu1 + 0.4 + i * 0.5, cv0 + 4.7, hx("F2F2F2"))
    # servis avlusu (arka-sağ)
    alan(44, -7, 54, -1.4, hx("B8BCC6"))
    # ---- nesneler: (u, v, sprite, aynalı)
    yer = []

    def kume(u, v, n, yay=2.2, turler=(0, 0, 1, 2)):
        for _ in range(n):
            yer.append((u + r.uniform(-yay, yay), v + r.uniform(-yay, yay), agac_dis(r.choice(turler)), False))
    for u, v, n in ((-8, -9, 6), (6, -12, 5), (18, -8, 4), (30, -14, 6), (40, -10, 3), (58, -12, 5), (-14, 4, 5),
                    (-10, 16, 4), (-16, 26, 6), (-26, -6, 7), (66, -4, 4), (72, 10, 5), (68, 22, 3), (-30, 18, 6)):
        kume(u, v, n)
    for v in range(1, H, 3):                                    # sağ cephe dibi çalılar
        yer.append((W + 0.2, v + 0.5, cali(hx("3DAE5E")), False))
    for u in list(range(1, 38, 2)) + list(range(50, W, 2)):      # ön cephe dibi çalılar
        yer.append((u + 0.2, H + 0.1, cali(), False))
    for u, v in ((38.3, H + 1.3), (47.6, H + 1.3), (38.3, H + 5.6), (47.6, H + 5.6)):  # meydan saksıları
        yer.append((u, v, cicek_tarhi(1), False))
    yer.append((39.5, H + 3.5, bank(), False)); yer.append((45.5, H + 3.5, bank(), False))
    yer.append((34.5, H + 1.5, bisiklet_park(), False))
    yer.append((37.2, H + 8.6, sokak_lambasi(), False)); yer.append((47.8, H + 8.6, sokak_lambasi(), False))
    # park adası ağaçları ve lambalar
    for u in (pu0 - 2, 41, 45.6):
        for a0 in (v1, v1 + 5.6, v1 + 9.2, v1 + 14.8):
            yer.append((u + 0.2, a0 + 0.9, agac_dis(r.choice((0, 2))) if u != 41 else cali(), False))
    for u in range(pu0 + 2, pu1, 5):
        yer.append((u, v1 + 8.4, agac_dis(r.choice((0, 0, 2))), False))
    for u in range(pu0, pu1, 11):
        yer.append((u + 0.5, v1 + 8.6, sokak_lambasi(), False))
    # cadde ağaçları ve lambalar
    for u in range(-60, W + 70, 5):
        yer.append((u, cv0 - 1.2, agac_dis(0), False))
    for u in range(-58, W + 70, 10):
        yer.append((u, cv0 + 6, sokak_lambasi(), False))
    yer.append((pu1 - 2, cv0 - 1.6, tabela_anit(), False))
    # servis avlusu
    yer.append((45, -6, konteyner(), False)); yer.append((48, -6, konteyner(hx("3A5A8A")), False))
    for u in (51, 52, 53):
        yer.append((u, -5, klima(), False)); yer.append((u, -3, klima(), False))
    # arabalar: sıra A en üst (girişe en yakın); patronun Lambo'su yaya yolunun yanında, tabelasıyla
    renkler = [K["mavi"], hx("E2493B"), hx("F4F4F4"), hx("2B2F36"), K["turkuaz"], hx("9AA0AE"), hx("2E5E3A"), hx("7A2E2E")]
    for ad_, (a0, a1) in sira.items():
        for u in range(pu0, pu1):
            if u in (41, 45) or (40.6 <= u < 41.9) or (45.1 <= u < 46.4):
                continue
            if ad_ == "A" and u == 46:
                yer.append((u, a0 + 0.2, araba(hx("F6C21A"), lambo=True), True))
                yer.append((u + 0.5, a0 - 0.7, tabela("PATRON"), False))
                continue
            if ad_ == "A" and u in (39, 40):
                continue
            if r.random() < (0.75 if ad_ in "AB" else 0.45):
                yer.append((u, a0 + 0.2, araba(r.choice(renkler)), True))
    for u, v in ((pu1 + 1.5, cv0 + 1), (12, cv0 + 2.8), (-20, cv0 + 0.5), (80, cv0 + 2.8)):   # caddede geçen arabalar
        yer.append((u, v, araba(r.choice(renkler)), False))
    yer.sort(key=lambda x: x[0] + x[1])
    for u, v, sp, ayna in yer:
        x, y = Pd(u, v)
        g = kontur(sp.im)
        ox = sp.ox
        if ayna:                                             # +gx yönündeki sprite'ı +gy yönüne çevir (dikey park)
            g = ImageOps.mirror(g)
            ox = g.width - sp.ox
        im.alpha_composite(g, (int(x - ox), int(y - sp.oy)))
    return im


'''
s = s[:a] + YENI + s[b:]
s = s.replace("DX, DY = 700, 460 ", "DX, DY = 760, 640 ", 1)
P.write_text(s, encoding="utf-8")
print("site tamam")
