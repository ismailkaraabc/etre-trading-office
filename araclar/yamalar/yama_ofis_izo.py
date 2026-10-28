"""24 Eki ofis görsel v3: hareketli araçlar + lamba/yol dışa aktarımı (izo.py)."""
from pathlib import Path
p = Path("etre2/gorsel/izo.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
D = []
D.append(('''def araba(govde=None, lambo=False) -> S:
    """+gx yönünde duran araba (2×1 karo). lambo: alçak kama gövde, büyük arka kanat, sarı."""
    govde = govde or K["mavi"]''', '''def araba(govde=None, lambo=False, ters=False) -> S:
    """+gx yönünde duran araba (2×1 karo). lambo: alçak kama gövde, büyük arka kanat, sarı.
    ters: −gx yönüne giden (far/stop yer değiştirir; gövde simetrik) — panelde hareketli trafik için."""
    govde = govde or K["mavi"]
    on_u, arka_u = (0.05, 1.95) if ters else (1.95, 0.05)'''))
D.append(('''        x, y = s.P(1.95, 0.25, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))      # farlar
        x, y = s.P(1.95, 0.75, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))
        x, y = s.P(0.05, 0.3, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))           # stoplar
        x, y = s.P(0.05, 0.7, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))''', '''        x, y = s.P(on_u, 0.25, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))      # farlar
        x, y = s.P(on_u, 0.75, 4); s.r(x - 1, y - 1, x + 1, y, hx("FFFFFF"))
        x, y = s.P(arka_u, 0.3, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))           # stoplar
        x, y = s.P(arka_u, 0.7, 4); s.r(x - 1, y, x + 1, y, hx("E2493B"))'''))
D.append(('''    x, y = s.P(1.95, 0.3, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    x, y = s.P(1.95, 0.7, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    return s''', '''    x, y = s.P(on_u, 0.3, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    x, y = s.P(on_u, 0.7, 5); s.r(x - 1, y - 1, x, y, hx("FFF2A8"))
    x, y = s.P(arka_u, 0.3, 5); s.r(x - 1, y - 1, x, y, hx("C8322A"))
    x, y = s.P(arka_u, 0.7, 5); s.r(x - 1, y - 1, x, y, hx("C8322A"))
    return s'''))
D.append(('''# ======================================================================= dış mekân (bahçe + otopark)
DX, DY = 760, 640                       # dış resmin bina dünyasına göre payı (px)
''', '''# ======================================================================= dış mekân (bahçe + otopark)
DX, DY = 760, 640                       # dış resmin bina dünyasına göre payı (px)
ARABA_RENK = ["2E6BD6", "E2493B", "F4F4F4", "2B2F36", "1FA5A0", "9AA0AE", "2E5E3A", "7A2E2E"]
DIS_BILGI: dict = {}                    # 24 Eki: panel için lamba konumları + yol geometrisi (dis_ciz doldurur)
'''))
D.append(('''    for u, v in ((pu1 + 1.5, cv0 + 1), (12, cv0 + 2.8), (-20, cv0 + 0.5), (80, cv0 + 2.8)):   # caddede geçen arabalar
        yer.append((u, v, araba(r.choice(renkler)), False))
    yer.sort(key=lambda x: x[0] + x[1])''', '''    # 24 Eki: caddedeki arabalar ve patronun Lambo'su artık panelde HAREKETLİ (sabit resimde yok; Telegram sahnesi aynı)
    yer = [y_ for y_ in yer if not getattr(y_[2], "_lambo", False)]
    DIS_BILGI.clear()
    DIS_BILGI.update({"lambalar": [[round(u, 2), round(v, 2)] for u, v, sp, _ in yer if getattr(sp, "_lamba", False)],
                      "cadde": [cv0, cv0 + 5], "serit": [round(cv0 + 0.55, 2), round(cv0 + 2.85, 2)],
                      "otopark": {"pu0": pu0, "pu1": pu1, "v1": v1, "lambo": [46, round(v1 + 0.2, 2)]}})
    yer.sort(key=lambda x: x[0] + x[1])'''))
D.append(('''            if ad_ == "A" and u == 46:
                yer.append((u, a0 + 0.2, araba(hx("F6C21A"), lambo=True), True))''', '''            if ad_ == "A" and u == 46:
                lb = araba(hx("F6C21A"), lambo=True)
                lb._lambo = True
                yer.append((u, a0 + 0.2, lb, True))'''))
D.append(('''def sokak_lambasi() -> S:
    s = nesne_tuvali(1, 1, 64)''', '''def sokak_lambasi() -> S:
    s = nesne_tuvali(1, 1, 64)
    s._lamba = True'''))
D.append(('''    im, yer = _atlas(parca)
    hedef.mkdir(parents=True, exist_ok=True)''', '''    for i, c in enumerate(ARABA_RENK):                       # 24 Eki: hareketli trafik (iki yön; ayna ile ±gy)
        for yon, ters in (("ileri", False), ("geri", True)):
            s = araba(hx(c), ters=ters)
            s.im = kontur(s.im)
            parca.append((f"a_{i}_{yon}", s))
    for yon, ters in (("ileri", False), ("geri", True)):
        s = araba(hx("F6C21A"), lambo=True, ters=ters)
        s.im = kontur(s.im)
        parca.append((f"a_lambo_{yon}", s))
    im, yer = _atlas(parca)
    hedef.mkdir(parents=True, exist_ok=True)'''))
D.append(('''    kaydet(dis_ciz(), "izo_dis.png")
    p["dis"] = {"dx": DX, "dy": DY}''', '''    kaydet(dis_ciz(), "izo_dis.png")
    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI}'''))
for eski, yeni in D:
    assert s.count(eski) == 1, eski[:60]
    s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam")
