"""24 Eki tarama 14: izo.py iş parçacığı güvenliği — önbellek (_ON) yarım dolu görülmesin / temizlenirken çizim çökmesin,
sahnedeki kişiler listesi (_SON_KISI) eşzamanlı çizimlerde karışmasın."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def yama(p, pairs):
    p = KOK / p
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (p.name, a[:70], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("etre2/gorsel/izo.py", [
("""_ON: dict = {}


def _yukle():
    if not _ON:
        if not (WEB / "izo_atlas.png").exists():
            uret()
        _ON["atlas"] = Image.open(WEB / "izo_atlas.png").convert("RGBA")
        _ON["yer"] = json.loads((WEB / "izo_atlas.json").read_text(encoding="utf-8"))
        _ON["plan"] = json.loads((WEB / "izo.json").read_text(encoding="utf-8"))
        _ON["zemin"] = {v: Image.open(WEB / f"izo_zemin_{v}.png").convert("RGBA") for v in ("gun", "aksam", "gece")}
        dis = WEB / "izo_dis_tg.webp"                   # ağaçlar işlenmiş (web resmi ağaçsız; panel HD çizer)
        if not dis.exists():
            dis = WEB / "izo_dis.webp"
        _ON["dis"] = Image.open(dis).convert("RGBA").crop((DX, DY, DX + GEN, DY + YUK)) if dis.exists() else None
    return _ON""",
"""_ON: dict = {}
_ON_KILIT = __import__("threading").Lock()


def _yukle() -> dict:
    \"\"\"Telegram çizimlerinin ortak kaynakları. 24 Eki: çizimler ayrı iş parçacıklarında AYNI ANDA çalışabiliyor (durum kartı
    bandı, bülten, /ofis, sahneler); önceden sözlük anahtar anahtar dolduruluyordu (öteki iş parçacığı yarım görüp KeyError)
    ve yeniden üretimden sonra çizim sürerken temizleniyordu. Artık kilit altında bütün kurulur, çağırana kendi kopyası döner.\"\"\"
    with _ON_KILIT:
        if not _ON:
            if not (WEB / "izo_atlas.png").exists():
                uret()
            d = {"atlas": Image.open(WEB / "izo_atlas.png").convert("RGBA"),
                 "yer": json.loads((WEB / "izo_atlas.json").read_text(encoding="utf-8")),
                 "plan": json.loads((WEB / "izo.json").read_text(encoding="utf-8")),
                 "zemin": {v: Image.open(WEB / f"izo_zemin_{v}.png").convert("RGBA") for v in ("gun", "aksam", "gece")}}
            dis = WEB / "izo_dis_tg.webp"                   # ağaçlar işlenmiş (web resmi ağaçsız; panel HD çizer)
            if not dis.exists():
                dis = WEB / "izo_dis.webp"
            d["dis"] = Image.open(dis).convert("RGBA").crop((DX, DY, DX + GEN, DY + YUK)) if dis.exists() else None
            _ON.update(d)
        return dict(_ON)


def onbellek_sifirla():
    \"\"\"Ofis görselleri yeniden üretilince (sunucu): sıradaki çizim yeni dosyaları okur; süren çizimler kendi kopyasıyla biter.\"\"\"
    with _ON_KILIT:
        _ON.clear()"""),
("""    kisiler = []
    _SON_KISI.clear()
    gun = gun_no()""",
"""    kisiler = []
    son_kisi: list[tuple] = []                       # 24 Eki: yerel (eşzamanlı çizimler ortak listeyi karıştırmasın)
    gun = gun_no()"""),
("""            _SON_KISI.append((kisi["kod"], kx + 0.5, ky + 0.5))""",
"""            son_kisi.append((kisi["kod"], kx + 0.5, ky + 0.5))"""),
("""        _SON_KISI[:] = [k for k in _SON_KISI if k[0] != "patron"] + [("patron", patron[0], patron[1])]""",
"""        son_kisi = [k for k in son_kisi if k[0] != "patron"] + [("patron", patron[0], patron[1])]
    _SON_KISI[:] = son_kisi"""),
("""    if olcek > 1:
        return _sahne_buyuk(im, p, yer, at, kisiler, v, olcek, kirp or (0, 0, GEN, YUK))
    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):""",
"""    if olcek > 1:
        im = _sahne_buyuk(im, p, yer, at, kisiler, v, olcek, kirp or (0, 0, GEN, YUK))
        im.info["kisiler"] = son_kisi
        return im
    im.info["kisiler"] = son_kisi
    for _, sp, u, vv, ayna in cizim_listesi(p, kisiler):"""),
("""    im = sahne(traderlar=traderlar, etiket=not rr)
    if rr:""",
"""    im = sahne(traderlar=traderlar, etiket=not rr)
    son_kisi = im.info.get("kisiler") or []
    if rr:"""),
("""        aday = [k for k in _SON_KISI if k[0] in kadin]""",
"""        aday = [k for k in son_kisi if k[0] in kadin]"""),
])
yama("etre2/sunucu.py", [
("""            _izo._ON.clear()                             # Telegram sahnesi yeni dosyaları okusun""",
"""            _izo.onbellek_sifirla()                     # Telegram sahnesi yeni dosyaları okusun"""),
])
print("tamam")
