"""24 Eki: Telegram kart grafiği (pui.Tuval.grafik) panelle aynı dil: taban üstü yeşil / altı kırmızı çizgi ve dolgu, en yüksek /
en düşük işaret + etiket, son değer renkli kutuda, silik ızgara. Tek seferlik yama; satır sonu korunur."""
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "etre2" / "gorsel" / "pui.py"
b = P.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
ESKI = '''        # dolgu (saydam) + çizgi
        nokta = [((gx0 * S) + i, Y(v) * S) for i, v in enumerate(yuz) if v is not None]
        kat = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        kd = ImageDraw.Draw(kat)
        sifir = Y(0.0) * S
        kd.polygon([(nokta[0][0], sifir)] + nokta + [(nokta[-1][0], sifir)], fill=renk + (52,))
        kd.line(nokta, fill=renk + (255,), width=max(2, int(1.6 * S)), joint="curve")
        self.im.paste(Image.alpha_composite(self.im.convert("RGBA"), kat).convert("RGB"))
        self._d = ImageDraw.Draw(self.im)
        self.d = _Kalem(self._d)
        sx, sy = nokta[-1]
        self._d.ellipse([sx - 3.5 * S, sy - 3.5 * S, sx + 3.5 * S, sy + 3.5 * S], fill=C["altin"], outline=C["cizgi"],
                        width=S)
        sonv = yuz[-1]
        et = ("+" if sonv > 0 else ("−" if sonv < 0 else "")) + f"%{_tr_sayi(abs(sonv), 0.01)}"
        self.yazi(gx1 - 2, max(gy0, sy / S - 18), et, 11.5, renk_isaret(sonv), kalin=True, sag=True)
'''
YENI = '''        # dolgu + çizgi: taban (%0) üstü yeşil, altı kırmızı (panelle aynı; 24 Eki). Her renk ayrı katmanda, sıfır çizgisinde maskelenir.
        nokta = [((gx0 * S) + i, Y(v) * S) for i, v in enumerate(yuz) if v is not None]
        sifir = Y(0.0) * S
        taban_im = self.im.convert("RGBA")
        for ustte, rk in ((True, C["arti"]), (False, C["eksi"])):
            kat = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
            kd = ImageDraw.Draw(kat)
            kd.polygon([(nokta[0][0], sifir)] + nokta + [(nokta[-1][0], sifir)], fill=rk + (46,))
            kd.line(nokta, fill=rk + (255,), width=max(2, int(1.5 * S)), joint="curve")
            maske = Image.new("L", self.im.size, 0)
            md = ImageDraw.Draw(maske)
            md.rectangle([0, 0, self.im.width, sifir] if ustte else [0, sifir, self.im.width, self.im.height], fill=255)
            kat.putalpha(Image.composite(kat.getchannel("A"), Image.new("L", self.im.size, 0), maske))
            taban_im = Image.alpha_composite(taban_im, kat)
        self.im.paste(taban_im.convert("RGB"))
        self._d = ImageDraw.Draw(self.im)
        self.d = _Kalem(self._d)
        # en yüksek / en düşük
        ust = min(nokta, key=lambda q: q[1])
        alt = max(nokta, key=lambda q: q[1])
        for q, yuk in ((ust, True), (alt, False)):
            if q == nokta[-1]:
                continue
            rk = C["arti"] if yuk else C["eksi"]
            self._d.ellipse([q[0] - 2.2 * S, q[1] - 2.2 * S, q[0] + 2.2 * S, q[1] + 2.2 * S], fill=rk)
            v = (gy1 - q[1] / S) / (gy1 - gy0) * (hi - lo) + lo
            et = ("+" if v > 0 else ("−" if v < 0 else "")) + f"%{_tr_sayi(abs(v), 0.1)}"
            qx = q[0] / S
            hiza = {"sag": qx > gx1 - 30, "orta": gx0 + 30 <= qx <= gx1 - 30}
            self.yazi(qx, q[1] / S + (-14 if yuk else 3), et, 9.5, rk, kalin=True, sag=hiza["sag"], orta=hiza["orta"])
        # son değer: beyaz nokta + renkli kutu (noktanın solunda)
        sx, sy = nokta[-1]
        sonv = yuz[-1]
        rk = C["arti"] if sonv >= 0 else C["eksi"]
        self._d.ellipse([sx - 3 * S, sy - 3 * S, sx + 3 * S, sy + 3 * S], fill=C["beyaz"], outline=rk, width=S)
        et = ("+" if sonv > 0 else ("−" if sonv < 0 else "")) + f"%{_tr_sayi(abs(sonv), 0.01)}"
        ew = self._olc(et, F(11, True)) + 8
        ex = max(gx0, min(gx1 - ew, sx / S - ew - 7))
        ey = min(max(gy0, sy / S - 8), gy1 - 16)
        self.d.rectangle([ex, ey, ex + ew, ey + 15], fill=rk)
        self.yazi(ex + 4, ey + 2, et, 11, C["beyaz"], kalin=True)
'''
assert ESKI in s, "eski blok bulunamadı"
s = s.replace(ESKI, YENI)
# ızgara: silik çizgi (kesik renk yerine daha açık)
s = s.replace('self.d.line([(gx0, yy), (gx1, yy)], fill=C["kesik"], width=0.5)', 'self.d.line([(gx0, yy), (gx1, yy)], fill=(238, 233, 223), width=0.5)')
if crlf:
    s = s.replace("\n", "\r\n")
P.write_bytes(s.encode("utf-8"))
print("ok")
