"""24 Eki ofis görseli v5: dış mekân HD nesneleri (araba, Lambo, sokak lambası, bank, çeşme) ağaçlarla aynı HD atlasta.
izo_agac.png -> izo_hd.png; izo.json dis.agaclar/agac_atlas -> dis.hd_nesne/hd_atlas (çapa dünya noktası + ad + ayna)."""
from pathlib import Path

p = Path("etre2/gorsel/izo.py")
b = p.read_bytes(); crlf = b"\r\n" in b; s = b.decode("utf-8").replace("\r\n", "\n")
D = []
D.append(('''from . import doku
''', '''from . import doku
from . import hd as hdn
'''))
D.append(('''def agac_dis(tur=0) -> S:''', '''_HD_TUM: dict = {}                     # ad -> (HD resim, çapa x, çapa y): ağaçlar + araba/lamba/bank/çeşme


def _hd_tum() -> dict:
    if not _HD_TUM:
        for i, (_, im, ax, ay, _) in enumerate(_hd_havuz()):
            _HD_TUM[f"agac_{i}"] = (im, ax, ay)
        for i, c in enumerate(ARABA_RENK):
            for yon, ters in (("ileri", False), ("geri", True)):
                _HD_TUM[f"a_{i}_{yon}"] = hdn.araba(hx(c), ters=ters)
        for yon, ters in (("ileri", False), ("geri", True)):
            _HD_TUM[f"a_lambo_{yon}"] = hdn.araba(hx("F6C21A"), lambo=True, ters=ters)
        _HD_TUM["lamba"] = hdn.lamba()
        _HD_TUM["bank"] = hdn.bank()
        _HD_TUM["cesme"] = hdn.cesme()
    return _HD_TUM


def _hd_s(ad: str) -> S:
    """HD nesnenin Telegram için küçültülmüş S kopyası (çapa P(0,0)); panel HD atlastan çizer."""
    im, ax, ay = _hd_tum()[ad]
    k = doku.HD
    s_ = S(1, 1, 0, 0)
    s_.im = im.resize((max(1, round(im.width / k)), max(1, round(im.height / k))), Image.LANCZOS)
    s_.ox, s_.oy = round(ax / k), round(ay / k)
    s_._hd = ad
    s_._dogal = True
    s_._ayna = False
    s_._capa = (0.0, 0.0)
    return s_


def agac_dis(tur=0) -> S:'''))
D.append(('''    s_._hd = idx
    s_._ayna = n % 3 == 1
    return s_''', '''    s_._hd = f"agac_{idx}"
    s_._ayna = n % 3 == 1
    s_._capa = (0.5, 0.5)                    # gövde dibi = P(0.5, 0.5)
    return s_'''))
# yerleşimler: lamba / bank / park arabaları HD; meydana çeşme
D.append(('''    yer.append((39.5, H + 3.5, bank(), False)); yer.append((45.5, H + 3.5, bank(), False))''',
          '''    yer.append((39.5, H + 3.5, _hd_s("bank"), False)); yer.append((45.5, H + 3.5, _hd_s("bank"), False))
    yer.append((42.3, H + 2.2, _hd_s("cesme"), False))                # 24 Eki v5: giriş meydanında çeşme'''))
D.append(('''    yer.append((37.2, H + 8.6, sokak_lambasi(), False)); yer.append((47.8, H + 8.6, sokak_lambasi(), False))''',
          '''    yer.append((37.2, H + 8.6, _hd_s("lamba"), False)); yer.append((47.8, H + 8.6, _hd_s("lamba"), False))'''))
D.append(('''        yer.append((u + 0.5, v1 + 8.6, sokak_lambasi(), False))''', '''        yer.append((u + 0.5, v1 + 8.6, _hd_s("lamba"), False))'''))
D.append(('''        yer.append((u, cv0 + 6, sokak_lambasi(), False))''', '''        yer.append((u, cv0 + 6, _hd_s("lamba"), False))'''))
D.append(('''                yer.append((u, a0 + 0.2, araba(r.choice(renkler)), True))''',
          '''                yer.append((u, a0 + 0.2, _hd_s(f"a_{r.randrange(len(ARABA_RENK))}_ileri"), True))'''))
# son döngü: tüm HD nesneler listeye (çapa dünya noktası), Telegram kopyasına küçültülmüş hâli
D.append(('''        if hasattr(sp, "_hd"):
            agaclar.append([round(u, 3), round(v, 3), sp._hd, 1 if sp._ayna else 0])
            g = ImageOps.mirror(sp.im) if sp._ayna else sp.im
            ox_ = g.width - sp.ox if sp._ayna else sp.ox
            tg.alpha_composite(g, (int(x - ox_), int(y - sp.oy)))
            continue''', '''        if hasattr(sp, "_hd"):
            ay_ = bool(sp._ayna or ayna)
            cu, cv_ = sp._capa
            agaclar.append([round(u + cu, 3), round(v + cv_, 3), sp._hd, 1 if ay_ else 0])
            g = ImageOps.mirror(sp.im) if ay_ else sp.im
            ox_ = g.width - sp.ox if ay_ else sp.ox
            tg.alpha_composite(g, (int(x - ox_), int(y - sp.oy)))
            continue'''))
D.append(('''    DIS_BILGI["agaclar"] = agaclar''', '''    DIS_BILGI["hd_nesne"] = agaclar'''))
# atlas
D.append(('''    ag_im, ag_yer = _atlas([(str(i), _Hd(im_, ax_, ay_)) for i, (_, im_, ax_, ay_, _) in enumerate(_hd_havuz())])
    kaydet(ag_im, "izo_agac.png")
    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI, "hd": doku.HD, "agac_atlas": ag_yer}''',
          '''    ag_im, ag_yer = _atlas([(ad_, _Hd(im_, ax_, ay_)) for ad_, (im_, ax_, ay_) in _hd_tum().items()], gen=2048)
    kaydet(ag_im, "izo_hd.png")
    (hedef / "izo_agac.png").unlink(missing_ok=True)
    p["dis"] = {"dx": DX, "dy": DY, **DIS_BILGI, "hd": doku.HD, "hd_atlas": ag_yer}'''))
for eski, yeni in D:
    assert s.count(eski) == 1, ("eşleşmedi", eski[:80])
    s = s.replace(eski, yeni)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("tamam", len(D))
