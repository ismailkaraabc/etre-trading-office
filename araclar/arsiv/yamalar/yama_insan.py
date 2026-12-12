"""21 Eki: insan sprite'ı (beden/boy/desen/aksesuar + zıplamasız yürüyüş) ve trader görünüm çeşitliliği."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "izo.py"
s = P.read_text(encoding="utf-8")

INSAN = r'''def insan(k: dict, gorus: str, poz: str, kare: int) -> S:
    """gorus: 'on' (güneybatıya bakar) | 'arka' (kuzeybatıya bakar); öbür iki yön aynalanır.
    poz: dur | yuru | otur | el | tasi. Çapa: ayak ortası (9, 36).
    Görünüm: beden (ince/normal/genis), boy (kisa/normal/uzun), desen (cizgili/kareli/yelek/ceket/kapsonlu/logo),
    aksesuar (sapka/kupe/kolye) + saç, sakal, gözlük, kulaklık. Yürüyüş: gövde SABİT (zıplama yok), 4 kare:
    sol öne · geçiş · sağ öne · geçiş; öndeki ayak 1 px aşağıda (izleyiciye yakın), kollar bacaklara ters sallanır."""
    s = S(20, 40, 10, 37)
    ten, sac = hx(k["ten"]), hx(k["sac"])
    ust, alt = hx(k["ust"]), hx(k["alt"])
    ust2 = hx(k.get("ust2") or k["ust"])
    ayk = hx(k.get("ayakkabi", "2A2420"))
    stil = k.get("sac_stil", "kisa")
    beden = k.get("beden", "normal")
    dboy = {"kisa": -2, "uzun": 2}.get(k.get("boy"), 0)
    desen = k.get("desen")
    on = gorus == "on"
    otur = poz == "otur"
    yuru = poz == "yuru"
    adim = [1, 0, -1, 0][kare] if yuru else 0          # +1: sol ayak önde
    dy = 5 if otur else 0
    X = 2                                                    # yatay kaydırma (tuval 20 px)
    bx0, bx1 = {"ince": (X + 4, X + 12), "genis": (X + 2, X + 14)}.get(beden, (X + 3, X + 13))
    s.d.ellipse([X + 2, 34, X + 14, 39], fill=K["golge"])
    tt = 15 + dy - dboy                                      # gövde üstü (uzun boy -> yukarı)
    by = tt + 11
    if not otur:
        ayak_sol, ayak_sag = 34 + adim, 34 - adim            # öndeki ayak aşağıda, arkadaki yukarıda
        ls = (X + 4, X + 7) if beden != "genis" else (X + 3, X + 7)
        rs = (X + 9, X + 12) if beden != "genis" else (X + 9, X + 13)
        if yuru:                                             # adımda bacaklar hafif açılır
            ls = (ls[0] - max(0, adim), ls[1] - max(0, adim))
            rs = (rs[0] + max(0, -adim), rs[1] + max(0, -adim))
        if k.get("etek"):
            s.r(X + 4, by - 1, X + 12, by + 3, alt)
            s.r(ls[0] + 1, by + 4, ls[0] + 2, ayak_sol - 1, ten)
            s.r(rs[0] + 1, by + 4, rs[0] + 2, ayak_sag - 1, ten)
        else:
            for (x0, x1), ay, ark in ((ls, ayak_sol, adim < 0), (rs, ayak_sag, adim > 0)):
                s.r(x0, by, x1, ay - 1, koyu(alt, 0.86) if ark else alt)
            s.r(X + 7, by, X + 9, by + 2, alt)
        s.r(ls[0] - (1 if on else 0), ayak_sol, ls[1], ayak_sol + 1, ayk)
        s.r(rs[0], ayak_sag, rs[1] + (0 if on else 1), ayak_sag + 1, ayk)
    else:
        s.r(X + 4, 30, X + 12, 33, alt)
    # gövde
    s.r(bx0, tt + 1, bx1, tt + 10, ust)
    s.r(bx0 + 1, tt, bx1 - 1, tt, ust)
    s.r(bx1 - 1, tt + 1, bx1, tt + 10, koyu(ust, 0.86))
    s.r(bx0, tt + 1, bx0, tt + 9, acik(ust, 0.18))
    if not k.get("etek") and not otur:
        s.r(bx0 + 1, tt + 10, bx1 - 1, tt + 10, koyu(alt, 0.75))
    orta = (bx0 + bx1) // 2
    if desen == "cizgili":
        for y in range(tt + 2, tt + 10, 2):
            s.r(bx0 + 1, y, bx1 - 2, y, ust2)
    elif desen == "kareli":
        for y in range(tt + 1, tt + 10):
            for x in range(bx0 + 1, bx1 - 1):
                if (x + y) % 3 == 0:
                    s.n(x, y, ust2)
    elif desen == "logo" and on:
        s.r(orta - 1, tt + 3, orta + 1, tt + 5, ust2)
    elif desen == "kapsonlu":
        s.r(bx0 + 1, tt + 7, bx1 - 1, tt + 8, koyu(ust, 0.85))           # kanguru cebi
        if on:
            s.r(orta - 1, tt + 1, orta - 1, tt + 4, hx("F4F4F4"))
            s.r(orta + 1, tt + 1, orta + 1, tt + 4, hx("F4F4F4"))
    if on:
        if desen == "ceket":                                 # açık ceket: içte gömlek + yaka
            s.r(orta - 2, tt, orta + 2, tt + 9, ust2)
            s.n(orta - 2, tt + 1, koyu(ust, 0.7))
            s.n(orta + 2, tt + 1, koyu(ust, 0.7))
        elif desen == "yelek":
            s.r(orta - 1, tt, orta + 1, tt + 9, ust2)
            for y in range(tt + 3, tt + 9, 2):
                s.n(orta, y, koyu(ust2, 0.7))
        elif desen != "kapsonlu":
            s.r(orta - 2, tt, orta + 2, tt + 1, ust2)
            s.r(orta - 1, tt + 2, orta + 1, tt + 2, ust2)
        if k.get("kravat"):
            kr = hx(k["kravat"])
            s.r(orta, tt + 1, orta, tt + 8, kr)
            s.r(orta - 1, tt + 1, orta + 1, tt + 1, kr)
        if k.get("kolye"):
            s.r(orta - 2, tt + 2, orta + 2, tt + 2, K["altin"])
    # kollar (yürürken bacağa ters sallanır)
    kol, kol_k = koyu(ust, 0.93), koyu(ust, 0.8)
    aL, aR = (bx0 - 2, bx0 - 1), (bx1 + 1, bx1 + 2)
    if poz == "el":
        s.r(aL[0], tt + 1, aL[1], tt + 8, kol)
        s.r(aL[0], tt + 9, aL[1], tt + 9, ten)
        s.r(aR[0], tt - 6, aR[1], tt + 2, kol_k)
        s.r(aR[0], tt - 8, aR[1], tt - 7, ten)
    elif poz == "tasi":
        s.r(bx0 - 1, tt + 2, bx0 + 1, tt + 6, kol)
        s.r(bx1 - 1, tt + 2, bx1 + 1, tt + 6, kol_k)
        s.d.ellipse([X + 1, tt + 4, X + 15, tt + 8], fill=K["metal"])
        for dx in (4, 9):
            s.r(X + dx, tt + 2, X + dx + 2, tt + 5, hx("F8E2E2"))
            s.r(X + dx, tt + 3, X + dx + 2, tt + 4, hx("C0392B"))
    elif otur and on:
        a = kare % 2
        s.r(bx0 - 1, tt + 2, bx0, tt + 7, kol)
        s.r(bx1, tt + 2, bx1 + 1, tt + 7, kol_k)
        s.r(X + 4, tt + 8 - a, X + 5, tt + 8 - a, ten)
        s.r(X + 11, tt + 7 + a, X + 12, tt + 7 + a, ten)
    else:
        sL, sR = -adim, adim                                  # +: kol önde (el aşağı ve öne)
        s.r(aL[0], tt + 1, aL[1], tt + 8 + sL, kol)
        s.r(aL[0] + (1 if sL > 0 else 0), tt + 9 + sL, aL[1] + (1 if sL > 0 else 0), tt + 9 + sL, ten)
        s.r(aR[0], tt + 1, aR[1], tt + 8 + sR, kol_k)
        s.r(aR[0] - (1 if sR > 0 else 0), tt + 9 + sR, aR[1] - (1 if sR > 0 else 0), tt + 9 + sR, ten)
    # baş
    hy = tt - 10
    s.r(X + 8, tt - 1, X + 9, tt - 1, koyu(ten, 0.85))
    s.r(X + 4, hy, X + 12, hy + 8, ten)
    for x, y in ((4, hy), (12, hy), (4, hy + 8), (12, hy + 8)):
        s.im.putpixel((X + x, y), (0, 0, 0, 0))
    s.r(X + 12, hy + 1, X + 12, hy + 7, koyu(ten, 0.9))
    s.r(X + 3, hy + 4, X + 3, hy + 5, ten)
    s.r(X + 13, hy + 4, X + 13, hy + 5, koyu(ten, 0.9))
    if desen == "kapsonlu":                                  # kapüşon ensede
        s.r(X + 3, hy + 6, X + 4, hy + 9, ust if on else koyu(ust, 0.9))
        s.r(X + 12, hy + 6, X + 13, hy + 9, koyu(ust, 0.85))
        if not on:
            s.r(X + 4, hy + 5, X + 12, hy + 9, koyu(ust, 0.9))
    goz = hx("2A2240")
    if on:
        s.n(X + 6, hy + 5, goz)
        s.n(X + 9, hy + 5, goz)
        s.r(X + 7, hy + 7, X + 8, hy + 7, koyu(ten, 0.78))
        s.n(X + 10, hy + 6, acik(hx("F07AA8"), 0.45))
        if k.get("gozluk"):
            for gx in (5, 8):
                s.r(X + gx, hy + 4, X + gx + 2, hy + 4, goz)
                s.r(X + gx, hy + 6, X + gx + 2, hy + 6, goz)
                s.n(X + gx, hy + 5, goz)
                s.n(X + gx + 2, hy + 5, goz)
        if k.get("sakal"):
            s.r(X + 4, hy + 6, X + 12, hy + 8, sac)
            s.r(X + 7, hy + 7, X + 8, hy + 7, koyu(ten, 0.7))
        if k.get("biyik"):
            s.r(X + 6, hy + 6, X + 10, hy + 6, sac)
        if k.get("puro"):
            s.r(X + 9, hy + 7, X + 12, hy + 7, hx("7A4A2A"))
            s.n(X + 13, hy + 7, hx("FF6B2A"))
        if k.get("kupe"):
            s.n(X + 3, hy + 6, K["altin"])
    _sac(s, X, hy, stil, sac, on, ten)
    if k.get("sapka"):                                       # fötr şapka
        sp = hx(k.get("sapka_renk") or "3A2E28")
        s.r(X + 2, hy + 1, X + 14, hy + 1, koyu(sp, 0.8))
        s.r(X + 4, hy - 3, X + 12, hy, sp)
        s.r(X + 4, hy - 1, X + 12, hy - 1, hx("C0392B") if k.get("sapka_bant") else koyu(sp, 0.7))
    if k.get("kulaklik"):
        s.r(X + 3, hy - 2, X + 13, hy - 2, K["koyu"])
        s.r(X + 2, hy + 3, X + 3, hy + 6, K["koyu"])
        s.r(X + 13, hy + 3, X + 14, hy + 6, K["koyu"])
    if yuru and k.get("paspas"):
        s.r(X + 15, tt - 2, X + 15, tt + 16, hx("B58A5A"))
        s.r(X + 13, tt + 16, X + 17, tt + 18, hx("D8D8E8"))
    if poz in ("yuru", "dur") and k.get("fener") and on:
        s.r(X + 14, tt + 8, X + 16, tt + 10, K["koyu"])
        s.n(X + 17, tt + 9, hx("FFF2A8"))
    out = S(20, 40, 10, 37)
    out.im = kontur(s.im)
    return out


'''

TRADER = r'''def trader_gorunum(taraf: str, i: int) -> dict:
    """Trader'lar birbirine benzemesin: beden, boy, desen, aksesuar, saç, ten çeşitli (taraf başına 24)."""
    r = random.Random(f"{taraf}{i}")
    ten = r.choice(["F0C7A4", "E2B08A", "D49F78", "C68E66", "A8714E", "EBBE98", "8D5A3B", "F3D2B5"])
    sac = r.choice(["1E1A18", "2A1F1A", "4A2C1E", "7A3B22", "C98D2C", "E8C46A", "6B6B6B", "B4507A", "D9D9D9", "3B6CE6"])
    g = {"ten": ten, "sac": sac, "beden": r.choice(["ince", "normal", "normal", "genis"]),
         "boy": r.choice(["kisa", "normal", "normal", "uzun"]),
         "alt": r.choice(["34405A", "2A2F3A", "4A3F35", "5A6B8A", "2E3B2E", "6B4A3A"]),
         "ayakkabi": r.choice(["2A2420", "F4F4F4", "8A4B2A", "D63A2A"]), "gozluk": r.random() < 0.25,
         "sakal": r.random() < 0.2, "biyik": r.random() < 0.1, "kupe": r.random() < 0.15, "kolye": r.random() < 0.1}
    if taraf == "spot":                          # meme token tayfası: kapüşon, tişört, kep, kulaklık
        g.update(sac_stil=r.choice(["kisa", "kep", "kivircik", "uzun", "yan", "dalgali", "at_kuyrugu", "topuz", "kel"]),
                 ust=r.choice(["2CC6A8", "F59A3B", "3B6CE6", "E2493B", "2B2F36", "6BB82E", "F6CB45", "B04A9A",
                               "F07AA8", "1FB8B2"]),
                 ust2=r.choice(["FFFFFF", "2B2F36", "F6CB45", "E2493B"]),
                 desen=r.choice([None, "kapsonlu", "kapsonlu", "logo", "cizgili", "kareli"]),
                 kulaklik=r.random() < 0.35, sapka=r.random() < 0.08)
    else:                                         # kaldıraç: masa başı finans: gömlek, yelek, ceket
        g.update(sac_stil=r.choice(["kisa", "yan", "uzun", "topuz", "kel", "dalgali", "kivircik"]),
                 ust=r.choice(["E9EEF5", "D6E4F0", "F2E6E6", "DDE8DA", "2D3F66", "3A3F4A", "6B2F3A", "C9B79C"]),
                 ust2=r.choice(["E9EEF5", "2D3F66", "6B2F3A", "3A3F4A", "F2E6E6"]),
                 desen=r.choice([None, "ceket", "ceket", "yelek", "cizgili"]),
                 kravat=r.choice(["2D3F66", "9B2335", "4A3F72", None, None]), sapka=r.random() < 0.06, sapka_bant=True)
    return g


'''

a = s.index("def insan(k: dict, gorus: str, poz: str, kare: int) -> S:")
b = s.index("def _sac(s: S, X: int, hy: int, stil: str, c, on: bool, ten):")
s = s[:a] + INSAN + s[b:]
a = s.index("def trader_gorunum(taraf: str, i: int) -> dict:")
b = s.index("def plan() -> dict:")
s = s[:a] + TRADER + s[b:]
P.write_text(s, encoding="utf-8")
print("yama tamam")
