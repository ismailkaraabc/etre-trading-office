"""21 Eki — karakterler gerçek izometrik hacimle (kullanıcının gönderdiği izometrik piksel karakter seti tarzı):
kafa, gövde, kollar, bacaklar, ayakkabılar ayrı küçük izometrik kutular; aydınlık sol-ön yüz, gölgeli sağ-ön yüz,
üst yüz en açık; yüz detayları (göz, kaş, ağız, sakal, gözlük) bakılan yüzde; saç/şapka/kulaklık hacimli.
Yerel eksenler: f = ileri (bakış), s = yan. 'on': ileri = +gy (izleyicinin sol-önü, yüz görünür);
'arka': ileri = −gx (sırt/ense ve sol yan görünür). Öbür yönler panelde aynalanır."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")
a = s.index("def insan(k: dict, gorus: str, poz: str, kare: int) -> S:")
b = s.index("def _sac(s: S, X: int, hy: int, stil: str, c, on: bool, ten):")

YENI = r'''def insan(k: dict, gorus: str, poz: str, kare: int) -> S:
    """İzometrik hacimli karakter. gorus: 'on' (yüzü görünür) | 'arka' (sırtı görünür); poz: dur | yuru | otur | el |
    tasi; kare: yürüyüş/oturuş karesi. Çapa: ayak ortası. Görünüm anahtarları: ten, sac, sac_stil, ust, ust2, alt,
    ayakkabi, beden, boy, desen, etek, kravat, gozluk, sakal, biyik, kulaklik, sapka, kupe, kolye, puro, tepsi, paspas, fener."""
    s = S(34, 50, 17, 45)
    ten, sac = hx(k["ten"]), hx(k["sac"])
    ust, alt = hx(k["ust"]), hx(k["alt"])
    ust2 = hx(k.get("ust2") or k["ust"])
    ayk = hx(k.get("ayakkabi", "2A2420"))
    stil = k.get("sac_stil", "kisa")
    desen = k.get("desen")
    gen = {"ince": 0.85, "genis": 1.2}.get(k.get("beden"), 1.0)
    dboy = {"kisa": -2, "uzun": 2}.get(k.get("boy"), 0)
    on = gorus == "on"
    otur, yuru = poz == "otur", poz == "yuru"
    adim = [1, 0, -1, 0][kare] if yuru else 0
    kutular = []                                      # (derinlik, u0, v0, u1, v1, z0, z1, renk, ust)

    def B(s0, s1, f0, f1, z0, z1, renk, ust_=None):
        """Yerel (yan s, ileri f) kutu -> dünya (u, v)."""
        if on:
            u0, u1, v0, v1 = s0, s1, f0, f1
        else:
            u0, u1, v0, v1 = -f1, -f0, s0, s1
        kutular.append(((u0 + u1) / 2 + (v0 + v1) / 2, z0, u0, v0, u1, v1, z0, z1, renk, ust_))

    def Pf(sv, fv, z):
        """Yerel noktayı ekrana çevir (yüz detayları için)."""
        return s.P(sv, fv, z) if on else s.P(-fv, sv, z)

    s.d.ellipse([s.ox - 9, s.oy - 3, s.ox + 9, s.oy + 4], fill=K["golge"])
    w = 0.13 * gen                                    # gövde yarı genişliği
    d_ = 0.085                                        # gövde yarı derinliği
    z_bel = (10 if otur else 12) + dboy
    z_omuz = z_bel + 11
    z_bas = z_omuz + 1
    # ---- bacaklar
    if otur:
        B(-w + 0.01, -0.005, -0.04, 0.2, z_bel - 3, z_bel, alt)            # uyluklar ileri
        B(0.005, w - 0.01, -0.04, 0.2, z_bel - 3, z_bel, alt)
        B(-w + 0.01, -0.005, 0.15, 0.22, 0, z_bel - 3, koyu(alt, 0.9))     # baldırlar aşağı
        B(0.005, w - 0.01, 0.15, 0.22, 0, z_bel - 3, koyu(alt, 0.9))
        B(-w + 0.01, -0.005, 0.18, 0.27, 0, 2, ayk)
        B(0.005, w - 0.01, 0.18, 0.27, 0, 2, ayk)
    else:
        for yan, ilerle in ((-1, adim), (1, -adim)):
            f0 = -0.05 + 0.07 * ilerle
            s0, s1 = (-w + 0.015, -0.01) if yan < 0 else (0.01, w - 0.015)
            bacak = ten if k.get("etek") else (alt if ilerle >= 0 else koyu(alt, 0.88))
            B(s0, s1, f0, f0 + 0.09, 2, z_bel, bacak)
            B(s0 - 0.005, s1 + 0.005, f0 - 0.01, f0 + 0.13, 0, 2, ayk)     # ayakkabı ucu ileri
        if k.get("etek"):
            B(-w - 0.01, w + 0.01, -d_ - 0.01, d_ + 0.01, z_bel - 4, z_bel + 1, alt)
    # ---- gövde
    B(-w, w, -d_, d_, z_bel, z_omuz, ust, acik(ust, 0.25))
    if desen == "kapsonlu":
        B(-w * 0.8, w * 0.8, -d_ - 0.04, -d_ + 0.02, z_omuz - 3, z_omuz + 2, koyu(ust, 0.85))   # kapüşon ensede
    # ---- kollar (yürürken bacağa ters salınır)
    kol = koyu(ust, 0.92)
    for yan in (-1, 1):
        s0, s1 = (-w - 0.06, -w) if yan < 0 else (w, w + 0.06)
        if poz == "el" and yan > 0:
            B(s0, s1, -0.03, 0.03, z_omuz - 1, z_omuz + 8, kol)
            B(s0, s1, -0.03, 0.03, z_omuz + 8, z_omuz + 10, ten)
            continue
        if otur or poz == "tasi":                      # kollar öne (klavye / tepsi)
            ileri = 0.16 if poz == "tasi" else 0.13
            B(s0, s1, -0.03, 0.04, z_omuz - 6, z_omuz, kol)
            B(s0, s1, 0.0, ileri, z_omuz - 7, z_omuz - 5, kol)
            dz = (kare % 2) if otur and on else 0
            B(s0, s1, ileri, ileri + 0.04, z_omuz - 7 + dz, z_omuz - 5 + dz, ten)
            continue
        sal = 0.06 * (-adim if yan < 0 else adim)
        B(s0, s1, -0.03 + sal, 0.03 + sal, z_omuz - 9, z_omuz, kol)
        B(s0, s1, -0.03 + sal, 0.03 + sal, z_omuz - 11, z_omuz - 9, ten)
    # ---- boyun + baş
    B(-0.035, 0.035, -0.03, 0.03, z_omuz, z_bas, koyu(ten, 0.9))
    hb = 0.125                                         # baş yarı boyu
    B(-hb, hb, -hb, hb, z_bas, z_bas + 10, ten, acik(ten, 0.15))
    # ---- saç / şapka hacmi
    st_ = stil
    if st_ == "basortu":
        B(-hb - 0.02, hb + 0.02, -hb - 0.03, hb - 0.03, z_bas - 2, z_bas + 12, sac)
    elif st_ != "kel":
        B(-hb - 0.01, hb + 0.01, -hb - 0.01, hb * 0.35, z_bas + 9, z_bas + 12, sac, acik(sac, 0.2))   # tepe
        B(-hb - 0.01, hb + 0.01, -hb - 0.02, -hb + 0.05, z_bas + 2, z_bas + 11, sac)                 # ense
        if st_ in ("uzun", "dalgali"):
            B(-hb - 0.03, hb + 0.03, -hb - 0.04, -hb + 0.08, z_bas - 6, z_bas + 10, sac)
            B(-hb - 0.03, -hb + 0.01, -hb, hb * 0.5, z_bas - 2, z_bas + 10, sac)
            B(hb - 0.01, hb + 0.03, -hb, hb * 0.5, z_bas - 2, z_bas + 10, sac)
        if st_ == "at_kuyrugu":
            B(-0.03, 0.03, -hb - 0.08, -hb - 0.01, z_bas + 1, z_bas + 9, sac)
        if st_ == "topuz":
            B(-0.05, 0.05, -hb - 0.02, -hb + 0.07, z_bas + 11, z_bas + 15, sac)
        if st_ == "kivircik":
            for sv in (-0.07, 0.0, 0.07):
                B(sv - 0.04, sv + 0.04, -0.06, 0.05, z_bas + 11, z_bas + 13, sac)
        if st_ == "yan":
            B(-hb - 0.01, 0.02, hb * 0.3, hb + 0.01, z_bas + 7, z_bas + 11, sac)
        if st_ == "kep":
            kp = hx(k.get("kep_renk") or "D63A2A")
            B(-hb - 0.015, hb + 0.015, -hb - 0.015, hb + 0.01, z_bas + 9, z_bas + 13, kp)
            B(-hb + 0.02, hb - 0.02, hb, hb + 0.1, z_bas + 9, z_bas + 10, koyu(kp, 0.8))           # siper
    if k.get("sapka"):
        sp = hx(k.get("sapka_renk") or "3A2E28")
        B(-hb - 0.06, hb + 0.06, -hb - 0.06, hb + 0.06, z_bas + 10, z_bas + 11, koyu(sp, 0.85))
        B(-hb + 0.01, hb - 0.01, -hb + 0.01, hb - 0.01, z_bas + 11, z_bas + 16, sp)
    if k.get("kulaklik"):
        B(-hb - 0.03, hb + 0.03, -0.02, 0.02, z_bas + 12, z_bas + 13, K["koyu"])
        for sv in (-hb - 0.045, hb + 0.005):
            B(sv, sv + 0.04, -0.05, 0.05, z_bas + 3, z_bas + 8, K["koyu"])
    if poz == "tasi" or k.get("tepsi") and poz == "tasi":
        B(-0.16, 0.16, 0.12, 0.3, z_omuz - 6, z_omuz - 5, K["metal"])
        for sv in (-0.07, 0.06):
            B(sv - 0.025, sv + 0.025, 0.18, 0.23, z_omuz - 5, z_omuz - 1, hx("F8E2E2"))
    kutular.sort(key=lambda x: (x[0], x[1]))
    for _, _, u0, v0, u1, v1, z0, z1, renk, ust_ in kutular:
        kutu(s, u0, v0, u1, v1, z0, z1, renk, ust=ust_, cizgi=False)
    # ---- ön yüz (gövde) detayları: yalnız yüzü görünen pozda
    fz = d_                                            # gövde ön düzlemi (f)
    if on:
        orta = 0.0
        if desen == "cizgili":
            for z in range(z_bel + 2, z_omuz - 1, 2):
                s.d.line([Pf(-w, fz, z), Pf(w, fz, z)], fill=ust2)
        elif desen == "kareli":
            for z in range(z_bel + 1, z_omuz, 3):
                s.d.line([Pf(-w, fz, z), Pf(w, fz, z)], fill=ust2)
            for sv in (-w / 2, 0, w / 2):
                s.d.line([Pf(sv, fz, z_bel), Pf(sv, fz, z_omuz)], fill=ust2)
        elif desen == "ceket":
            s.d.polygon([Pf(-0.035, fz, z_omuz), Pf(0.035, fz, z_omuz), Pf(0.0, fz, z_bel + 3)], fill=ust2)
        elif desen == "yelek":
            s.d.polygon([Pf(-0.05, fz, z_omuz), Pf(0.05, fz, z_omuz), Pf(0.0, fz, z_bel + 5)], fill=ust2)
        elif desen == "logo":
            s.d.rectangle([*Pf(-0.03, fz, z_omuz - 3), *[c + 2 for c in Pf(0.01, fz, z_omuz - 5)]], fill=ust2)
        elif desen == "kapsonlu":
            for sv in (-0.025, 0.025):
                s.d.line([Pf(sv, fz, z_omuz), Pf(sv, fz, z_omuz - 4)], fill=hx("F4F4F4"))
            s.d.line([Pf(-w * 0.7, fz, z_bel + 3), Pf(w * 0.7, fz, z_bel + 3)], fill=koyu(ust, 0.8))
        elif not k.get("etek"):
            s.d.line([Pf(-0.03, fz, z_omuz), Pf(0.03, fz, z_omuz)], fill=ust2)              # yaka
        if k.get("kravat"):
            kr = hx(k["kravat"])
            s.d.line([Pf(orta, fz, z_omuz - 1), Pf(orta, fz, z_bel + 2)], fill=kr, width=2)
        if k.get("kolye"):
            s.d.line([Pf(-0.03, fz, z_omuz - 1), Pf(0.03, fz, z_omuz - 1)], fill=K["altin"])
        # ---- yüz
        fy = hb                                        # yüz düzlemi
        goz = hx("231C30")
        for sv in (-0.05, 0.05):
            x, y = Pf(sv, fy, z_bas + 5)
            s.r(x, y - 1, x, y, goz)
            x2, y2 = Pf(sv - 0.015, fy, z_bas + 7)
            s.r(x2, y2, x2 + 1, y2, koyu(sac, 0.9) if st_ != "kel" else koyu(ten, 0.7))     # kaş
        x, y = Pf(0.0, fy, z_bas + 2)
        s.r(x - 1, y, x + 1, y, koyu(ten, 0.72))                                             # ağız
        x, y = Pf(0.075, fy, z_bas + 3)
        s.n(x, y, acik(hx("F07AA8"), 0.5))                                                   # yanak
        if k.get("gozluk"):
            for sv in (-0.05, 0.05):
                x, y = Pf(sv, fy, z_bas + 5)
                s.d.rectangle([x - 2, y - 2, x + 1, y + 1], outline=goz)
            x1, y1 = Pf(-0.03, fy, z_bas + 5)
            x2, y2 = Pf(0.03, fy, z_bas + 5)
            s.d.line([x1, y1 - 1, x2, y2 - 1], fill=goz)
        if k.get("sakal"):
            s.d.polygon([Pf(-hb, fy, z_bas + 3), Pf(hb, fy, z_bas + 3), Pf(hb * 0.6, fy, z_bas), Pf(-hb * 0.6, fy, z_bas)],
                        fill=sac)
            x, y = Pf(0.0, fy, z_bas + 2)
            s.r(x - 1, y, x + 1, y, koyu(ten, 0.6))
        if k.get("biyik"):
            s.d.line([Pf(-0.04, fy, z_bas + 3), Pf(0.04, fy, z_bas + 3)], fill=sac)
        if k.get("puro"):
            a_, b_ = Pf(0.02, fy, z_bas + 2), Pf(0.02, fy + 0.12, z_bas + 1)
            s.d.line([a_, b_], fill=hx("7A4A2A"), width=2)
            s.n(b_[0], b_[1], hx("FF6B2A"))
        if k.get("kupe"):
            x, y = Pf(-hb, 0.02, z_bas + 3)
            s.n(x, y, K["altin"])
        if st_ in ("uzun", "dalgali", "yan", "kisa", "kivircik") :                         # perçem
            s.d.line([Pf(-hb, fy, z_bas + 9), Pf(hb * (0.2 if st_ == "yan" else 0.6), fy, z_bas + 9)], fill=sac)
        if st_ == "basortu":
            s.d.polygon([Pf(-hb + 0.02, fy - 0.03, z_bas + 9), Pf(hb - 0.02, fy - 0.03, z_bas + 9),
                         Pf(hb - 0.02, fy - 0.03, z_bas), Pf(-hb + 0.02, fy - 0.03, z_bas)], fill=sac)
            s.d.polygon([Pf(-hb + 0.05, fy, z_bas + 8), Pf(hb - 0.05, fy, z_bas + 8),
                         Pf(hb - 0.05, fy, z_bas + 1), Pf(-hb + 0.05, fy, z_bas + 1)], fill=ten)
            for sv in (-0.04, 0.04):
                x, y = Pf(sv, fy, z_bas + 5)
                s.r(x, y - 1, x, y, goz)
    if yuru and k.get("paspas"):
        a_, b_ = Pf(w + 0.08, 0.1, z_omuz), Pf(w + 0.08, 0.25, 0)
        s.d.line([a_, b_], fill=hx("B58A5A"))
        s.r(b_[0] - 2, b_[1] - 1, b_[0] + 2, b_[1] + 1, hx("D8D8E8"))
    if poz in ("yuru", "dur") and k.get("fener") and on:
        x, y = Pf(w + 0.06, 0.12, z_bel + 2)
        s.r(x, y, x + 2, y + 2, K["koyu"])
        s.n(x + 3, y + 1, hx("FFF2A8"))
    out = S(34, 50, 17, 45)
    out.im = kontur(s.im)
    return out


'''
s = s[:a] + YENI + s[b:]
P.write_text(s, encoding="utf-8")
print("izometrik karakter tamam")
