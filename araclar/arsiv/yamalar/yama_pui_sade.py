"""24 Eki: Telegram görselleri (pui araç seti: durum kartı, bülten, gün sonu, ofis görsel çerçeveleri) panelle aynı sade dile.
Segoe UI (semibold kalın), piksel başlık yerine büyük harf kalın yazı, 1 birim ince nötr çerçeve, kaydırılmış gölge yok,
beyaz başlık bandı + sol renk şeridi. Ofis piksel sahneleri değişmez. Tek seferlik yama; satır sonu korunur."""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2" / "gorsel"


def yama(ad, degisim):
    p = K / ad
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for a, y in degisim:
        assert a in s, (ad, a[:80])
        s = s.replace(a, y, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))


yama("pui.py", [
    # palet: panel sade temasıyla aynı zemin/yüzey/ince çizgi
    ('''    "arti": (24, 148, 71), "eksi": (214, 58, 42), "beyaz": (255, 255, 255), "sari": (255, 233, 168),
}''',
     '''    "arti": (24, 148, 71), "eksi": (214, 58, 42), "beyaz": (255, 255, 255), "sari": (255, 233, 168),
}
# 24 Eki sade tema (panelle aynı): nötr zemin, beyaz yüzey, ince çizgi; koyu "cizgi" yazı/vurgu ve ofis sahneleri için kalır
C.update({"zemin": (239, 236, 229), "yuzey": (255, 255, 255), "yuzey2": (247, 245, 241), "kesik": (236, 231, 220),
          "ince": (216, 210, 196), "arti": (18, 128, 63), "eksi": (200, 50, 31)})'''),
    # yazı tipi: Segoe UI (kalın = semibold), yoksa Consolas
    ('''    for a in (("consolab.ttf",) if kalin else ()) + ("consola.ttf", "lucon.ttf", "cour.ttf"):''',
     '''    for a in (("seguisb.ttf", "segoeuib.ttf", "consolab.ttf") if kalin else ("segoeui.ttf",)) + ("consola.ttf", "lucon.ttf", "cour.ttf"):'''),
    ('''        # Consolas üst boşluğu: 1× eski fontmode '1' çizimiyle aynı hizaya oturt
        self._d.text((x * OLCEK, y * OLCEK - boy * 0.08 * OLCEK), metin, font=f, fill=renk or C["metin"])''',
     '''        # Segoe UI üst boşluğu: satırı eski (Consolas) yerleşimle aynı hizaya oturt
        self._d.text((x * OLCEK, y * OLCEK - boy * 0.16 * OLCEK), metin, font=f, fill=renk or C["metin"])'''),
    # piksel başlık -> büyük harf kalın, harf aralıklı (aynı imza; dönen genişlik yerleşim için)
    ('''    def piksel(self, x, y, metin, renk=None, olcek=1, sag=False, orta=False, golge=None) -> int:
        """Programın piksel başlık yazısı; son çözünürlükte tam katsayıyla (keskin)."""
        g = _pgen(_tr(metin), olcek)
        if sag:
            x -= g
        elif orta:
            x -= g // 2
        _pciz(self._d, x * OLCEK, y * OLCEK, _tr(metin), renk or C["metin"], olcek=olcek * OLCEK,
              aralik=1, golge=golge)
        return g''',
     '''    def piksel(self, x, y, metin, renk=None, olcek=1, sag=False, orta=False, golge=None) -> int:
        """Başlık yazısı (24 Eki: piksel font yerine büyük harf, kalın, harf aralıklı Segoe UI; imza aynı)."""
        boy, aralik = 9.5 * olcek, 0.9 * olcek
        f = F(boy, True)
        metin = str(metin).upper().replace("İ", "İ")
        g = sum(self._olc(ch, f) + aralik for ch in metin) - aralik
        if sag:
            x -= g
        elif orta:
            x -= g / 2
        for ch in metin:
            self._d.text((x * OLCEK, (y - 1.5 * olcek) * OLCEK), ch, font=f, fill=renk or C["metin"])
            x += self._olc(ch, f) + aralik
        return int(round(g))'''),
    # kutu: ince çerçeve, kaydırılmış gölge yok
    ('''    def kutu(self, x, y, w, h, dolgu=None, cizgi=None, golge=3):
        if golge:
            self.d.rectangle([x + golge, y + golge, x + w + golge - 1, y + h + golge - 1], fill=C["cizgi"])
        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=dolgu or C["yuzey"], outline=cizgi or C["cizgi"], width=2)''',
     '''    def kutu(self, x, y, w, h, dolgu=None, cizgi=None, golge=0):
        if golge:                                       # sade tema: varsayılan gölge yok; istenirse yumuşak tek çizgi
            self.d.rectangle([x + 1, y + h, x + w - 1, y + h], fill=C["ince"])
        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=dolgu or C["yuzey"], outline=cizgi or C["ince"], width=1)'''),
    # başlık bandı: beyaz + sol renk şeridi + alt ince çizgi; sağ etiket hap
    ('''        renk = renk or C["cizgi"]
        if baslik:
            self.d.rectangle([x + 2, y + 2, x + w - 3, y + bant], fill=renk)
            self.d.rectangle([x + 2, y + bant + 1, x + w - 3, y + bant + 1], fill=C["cizgi"])
            self.piksel(x + 7, y + 5, baslik, C["beyaz"])
            if sag:
                self.piksel(x + w - 8, y + 5, sag, sag_renk or C["beyaz"], sag=True)
        return y + bant + 6''',
     '''        renk = renk or C["cizgi"]
        if baslik:
            self.d.rectangle([x + 1, y + 1, x + w - 2, y + bant], fill=C["yuzey"])
            self.d.rectangle([x + 1, y + 1, x + 3, y + bant], fill=renk)
            self.d.rectangle([x + 1, y + bant + 1, x + w - 2, y + bant + 1], fill=C["ince"])
            self.piksel(x + 9, y + 5, baslik, renk)
            if sag:
                dolgu = C["altin"] if sag_renk == C["sari"] else C["yuzey2"]
                self.rozet(x + w - 8, y + 3, sag, dolgu, C["metin"], sag=True)
        return y + bant + 6'''),
    ('''        w = _pgen(_tr(metin), 1) + 8
        if sag:
            x -= w
        self.d.rectangle([x, y, x + w - 1, y + 12], fill=dolgu, outline=C["cizgi"])
        self.piksel(x + 4, y + 3, metin, yazi or C["cizgi"])
        return w''',
     '''        f = F(8.5, True)
        w = int(round(self._olc(str(metin), f))) + 8
        if sag:
            x -= w
        self.d.rectangle([x, y, x + w - 1, y + 12], fill=dolgu, outline=C["ince"])
        self.yazi(x + 4, y + 1.5, str(metin), 8.5, yazi or C["metin"], kalin=True)
        return w'''),
    ('''        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C["yuzey2"], outline=C["cizgi"])
        self.yazi(x + 5, y + 4, et, 10.5, C["soluk"], sigdir=w - 8)''',
     '''        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C["yuzey2"], outline=C["ince"])
        self.yazi(x + 5, y + 4, et, 10.5, C["soluk"], sigdir=w - 8)'''),
    ('''        self.d.rectangle([x + 1, yy + 4, x + 8, yy + 11], fill=ikon or C["cizgi"], outline=C["cizgi"])''',
     '''        self.d.rectangle([x + 2, yy + 5, x + 7, yy + 10], fill=ikon or C["soluk"])'''),
    ('''        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C["yuzey2"], outline=C["cizgi"])
        p = [(t, v) for t, v in (seri or []) if v]''',
     '''        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C["beyaz"], outline=C["ince"])
        p = [(t, v) for t, v in (seri or []) if v]'''),
    # üst şerit: panel üst çubuğuyla aynı koyu ton, ince alt çizgi
    ('''    t.d.rectangle([0, 0, t.w - 1, h - 1], fill=C["cizgi"])
    t.d.rectangle([0, h, t.w - 1, h + 1], fill=(0, 0, 0))''',
     '''    t.d.rectangle([0, 0, t.w - 1, h - 1], fill=(30, 26, 46))
    t.d.rectangle([0, h, t.w - 1, h], fill=(0, 0, 0))'''),
])

yama("kart.py", [
    # ölçü ızgarası: ince çerçeve
    ('''    t.d.rectangle([x0, y, x0 + IC - 1, y + 2 * hh - 1], fill=C["yuzey2"], outline=C["cizgi"], width=2)''',
     '''    t.d.rectangle([x0, y, x0 + IC - 1, y + 2 * hh - 1], fill=C["yuzey2"], outline=C["ince"], width=1)'''),
    ('''    t.d.rectangle([x, y, x + IC - 1, y + 40], fill=C["yuzey2"], outline=C["cizgi"], width=2)''',
     '''    t.d.rectangle([x, y, x + IC - 1, y + 40], fill=C["yuzey2"], outline=C["ince"], width=1)'''),
    # toplam ayracı: koyu ama tek birim
    ('''    if kalin:
        t.d.rectangle([x, y, x + w - 1, y + 1], fill=C["cizgi"])
        return''',
     '''    if kalin:
        t.d.rectangle([x, y, x + w - 1, y], fill=C["metin"])
        return'''),
    ('''    t.d.rectangle([PAD, y, W - PAD - 1, y + 1], fill=C["cizgi"])
    t.piksel(PAD, y + 7, "ETRE V2 · TRADING OFFICE", C["soluk"])''',
     '''    t.d.rectangle([PAD, y, W - PAD - 1, y], fill=C["ince"])
    t.piksel(PAD, y + 7, "ETRE V2 · TRADING OFFICE", C["soluk"])'''),
])

yama("bulten.py", [
    ('''        t.d.rectangle([PAD + 2, y + 2, PAD + 7, y + h - 3], fill=k["renk"])''',
     '''        t.d.rectangle([PAD + 1, y + 1, PAD + 3, y + h - 2], fill=k["renk"])'''),
    ('''    t.d.rectangle([PAD, y, W - PAD - 1, y + 1], fill=C["cizgi"])
    t.piksel(PAD, y + 7, "ETRE V2 · İŞLEM BÜLTENİ", C["soluk"])''',
     '''    t.d.rectangle([PAD, y, W - PAD - 1, y], fill=C["ince"])
    t.piksel(PAD, y + 7, "ETRE V2 · İŞLEM BÜLTENİ", C["soluk"])'''),
])
print("ok")
