"""21 Eki mimari — panel ofisi yeni plana uyar: masif duvar parçası (d_x/d_y), ters koltuk kişinin önünde,
sırtı dönük oturma pozu, sekreter ziyaret noktası, para destesi konumu, görüş kutusu (normal: bina + giriş meydanı,
0 tuşu tam ekran: + otopark). izo.plan()'a görüş kutuları eklenir."""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = K / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert eski in s, f"{yol}: bulunamadı: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("gorsel/izo.py", [(
    '''            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM}''',
    '''            "noktalar": noktalar, "ayakta": sorted(AYAKTA), "anim": ANIM, "gorus": _gorus(False), "gorus_tam": _gorus(True)}


def _gorus(tam: bool) -> list[int]:
    """Panelin sığdıracağı dünya kutusu (px): bina + giriş meydanı; tam=True ayrıca otopark."""
    pts = [_Pz(0, 0, DUVAR + 14), _Pz(W, 0), _Pz(0, H), _Pz(W, H), _Pz(38, H + 7), _Pz(49, H + 7)]
    if tam:
        pts += [_Pz(28, H + 27), _Pz(68, H + 27), _Pz(68, H + 10)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs) - 12, min(ys) - 4, max(xs) + 12, max(ys) + 10]''')])

yama("web/ofis.js", [
    ('''    for (const [ad, u0, v0, u1, v1] of P.nesne) sabit.push([(u0 + u1) / 2 + (v0 + v1) / 2 - (ad.startsWith("koltuk") ? 0.05 : 0), "m_" + ad, u0, v0, false, ad]);
    for (const [yon, k, i] of P.kenar) sabit.push(yon === "y" ? [i + 0.5 + k + 0.01, "b_y", i, k, false] : [k + i + 0.5 + 0.01, "b_x", k, i, false]);''',
     '''    // ters koltuk (kişi sırtı bize dönük) kişinin ÖNÜNDE çizilir; diğer koltuklar kişinin arkasında
    for (const [ad, u0, v0, u1, v1] of P.nesne) sabit.push([(u0 + u1) / 2 + (v0 + v1) / 2 + (ad.startsWith("koltuk_t_") ? 0.3 : (ad.startsWith("koltuk") ? -0.05 : 0)), "m_" + ad, u0, v0, false, ad]);
    for (const [yon, k, i, tur] of P.kenar) {
      const on = tur === "duvar" ? "d" : "b";             // masif iç duvar | cam bölme
      sabit.push(yon === "y" ? [i + 0.5 + k + 0.01, on + "_y", i, k, false] : [k + i + 0.5 + 0.01, on + "_x", k, i, false]);
    }'''),
    ('''      if (burada && !a) aktorEkle(p.kod, "k_" + p.kod, p.koltuk, p.oda, p.ad, ilk);''',
     '''      if (burada && !a) aktorEkle(p.kod, "k_" + p.kod, [p.koltuk[0], p.koltuk[1], p.yon || "on"], p.oda, p.ad, ilk);'''),
    ('''      kare: 0, sonraki: performance.now() + rnd(30, 240) * 1000, balon: null, bekle: 0, tasi: false };''',
     '''      kare: 0, sonraki: performance.now() + rnd(30, 240) * 1000, balon: null, bekle: 0, tasi: false, oturYon: koltuk[2] || "on" };'''),
    ('''git(a, [16, 3]); return; }''', '''git(a, P.noktalar.sekreter_ziyaret || [14, 2]); return; }'''),
    ('''          a.gor = "on"; a.ayna = false; balon(a, p_, "#B0306A", 6);''',
     '''          a.gor = "arka"; a.ayna = false; balon(a, p_, "#B0306A", 6);    // sekretere (−gx) döner'''),
    ('''        const mx = ekX(6.0, 3.55), my = ekY(6.0, 3.55, 17);''', '''        const mx = ekX(5.0, 3.55), my = ekY(5.0, 3.55, 17);'''),
    ('''    if (a.durum === "oturuyor") return AYAKTA.has(a.kod) ? `${a.sprite}_on_dur` : `${a.sprite}_on_otur${a.balon ? 0 : a.kare}`;''',
     '''    if (a.durum === "oturuyor") return AYAKTA.has(a.kod) ? `${a.sprite}_on_dur` : `${a.sprite}_${a.oturYon || "on"}_otur${a.balon ? 0 : a.kare}`;'''),
    ('''    olcek = Math.max(0.3, Math.min(W / P.gen, H / P.yuk));            // kat planı bölmeyi tam doldurur
    if (olcek * dpr >= 1) olcek = Math.floor(olcek * dpr + 0.02) / dpr;  // 1× ve üstü: tam katsayı (her piksel eşit, bulanıklık yok)
    ofx = Math.round((W - P.gen * olcek) / 2); ofy = Math.round((H - P.yuk * olcek) / 2);''',
     '''    // görüş kutusu: bina + giriş meydanı; 0 tuşu (tam ekran) otoparkı da gösterir
    const g = (document.body.classList.contains("ofis-tam") ? P.gorus_tam : P.gorus) || [0, 0, P.gen, P.yuk];
    const gw = g[2] - g[0], gh = g[3] - g[1];
    olcek = Math.max(0.3, Math.min(W / gw, H / gh));
    if (olcek * dpr >= 1) olcek = Math.floor(olcek * dpr + 0.02) / dpr;  // 1× ve üstü: tam katsayı (her piksel eşit, bulanıklık yok)
    ofx = Math.round((W - gw * olcek) / 2 - g[0] * olcek); ofy = Math.round((H - gh * olcek) / 2 - g[1] * olcek);'''),
])
print("js tamam")
