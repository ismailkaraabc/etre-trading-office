"""Telegram arayüz takımı (Pillow) — panelle aynı dil: krem zemin, mürekkep çerçeve, sert gölge, piksel başlıklar;
gövde yazısı ve sayılar panel gibi YUMUŞAK (kenar yumuşatmalı) ve son çözünürlükte çizilir.

Koordinatlar 1× birimdir (eski çizim kodu aynen çalışır); her şey doğrudan OLCEK× çözünürlükte çizilir:
  * gövde yazısı Consolas (eşit genişlikli rakam, panelin JetBrains Mono'suna en yakın sistem yazısı), kenar yumuşatmalı
  * başlıklar programın piksel yazı tipi (pfont) — tam katsayıyla, keskin
  * ofis görüntüleri (piksel sanat) en-yakın-komşu büyütülerek yapıştırılır (t.yapistir)
  * grafikler: yumuşak çizgi + saydam dolgu, yüzde ekseni, sıfır çizgisi, uzun dönemde tarih işaretleri."""
from __future__ import annotations

import io

from datetime import datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont


OLCEK = 2
C = {
    "zemin": (243, 233, 210), "yuzey": (255, 251, 241), "yuzey2": (248, 238, 216), "cizgi": (43, 36, 64),
    "metin": (35, 30, 51), "soluk": (110, 101, 132), "kesik": (227, 214, 184), "altin": (233, 162, 27),
    "spot": (14, 159, 126), "spot_a": (211, 244, 234), "kal": (108, 71, 218), "kal_a": (230, 222, 255),
    "arti": (24, 148, 71), "eksi": (214, 58, 42), "beyaz": (255, 255, 255), "sari": (255, 233, 168),
}
# 24 Eki sade tema (panelle aynı): nötr zemin, beyaz yüzey, ince çizgi; koyu "cizgi" yazı/vurgu ve ofis sahneleri için kalır
C.update({"zemin": (239, 236, 229), "yuzey": (255, 255, 255), "yuzey2": (247, 245, 241), "kesik": (236, 231, 220),
          "ince": (216, 210, 196), "arti": (18, 128, 63), "eksi": (200, 50, 31)})
AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def renk_isaret(v):
    if v is None or abs(v) < 1e-9:
        return C["soluk"]
    return C["arti"] if v > 0 else C["eksi"]


@lru_cache(maxsize=32)
def F(boy: float = 13, kalin: bool = False):
    """Son çözünürlükte yazı tipi (boy 1× birim)."""
    px = max(6, int(round(boy * OLCEK)))
    for a in (("seguisb.ttf", "segoeuib.ttf", "consolab.ttf") if kalin else ("segoeui.ttf",)) + ("consola.ttf", "lucon.ttf", "cour.ttf"):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{a}", px)
        except OSError:
            continue
    return ImageFont.load_default()


class _Kalem:
    """ImageDraw sarmalayıcı: 1× koordinat alır, OLCEK× çizer (kart/bülten kodu t.d.rectangle(...) diye kullanır)."""

    def __init__(self, d: ImageDraw.ImageDraw):
        self.d = d

    @staticmethod
    def _k(xy):
        s = OLCEK
        if len(xy) == 4 and not isinstance(xy[0], (tuple, list)):
            x0, y0, x1, y1 = xy
            return [x0 * s, y0 * s, (x1 + 1) * s - 1, (y1 + 1) * s - 1]
        return [(p[0] * s, p[1] * s) for p in xy]

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self.d.rectangle(self._k(list(xy)), fill=fill, outline=outline, width=width * OLCEK if outline else 0)

    def rounded_rectangle(self, xy, radius=3, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(self._k(list(xy)), radius=radius * OLCEK, fill=fill, outline=outline,
                                 width=width * OLCEK if outline else 0)

    def polygon(self, xy, fill=None, outline=None):
        self.d.polygon([(p[0] * OLCEK, p[1] * OLCEK) for p in xy], fill=fill, outline=outline)

    def point(self, xy, fill=None):
        x, y = xy
        self.d.rectangle([x * OLCEK, y * OLCEK, (x + 1) * OLCEK - 1, (y + 1) * OLCEK - 1], fill=fill)

    def line(self, xy, fill=None, width=1):
        self.d.line([(p[0] * OLCEK, p[1] * OLCEK) for p in xy], fill=fill, width=max(1, int(width * OLCEK)))

    def textlength(self, metin, font=None):
        return self.d.textlength(metin, font=font) / OLCEK


class Tuval:
    def __init__(self, w: int, h: int, zemin=None):
        self.w = w
        self.logo_xy = None                         # programın logosu bitir()'de basılır
        self.im = Image.new("RGB", (w * OLCEK, h * OLCEK), zemin or C["zemin"])
        self._d = ImageDraw.Draw(self.im)
        self.d = _Kalem(self._d)

    # -------------------------------------------------------------- görüntü
    def yapistir(self, img: Image.Image, xy):
        """Piksel sanatı (1×) en-yakın-komşu büyütüp yapıştırır."""
        im = img.convert("RGB").resize((img.width * OLCEK, img.height * OLCEK), Image.NEAREST)
        self.im.paste(im, (int(xy[0] * OLCEK), int(xy[1] * OLCEK)))

    # -------------------------------------------------------------- yazı
    def _olc(self, metin, f) -> float:
        return self._d.textlength(metin, font=f) / OLCEK

    def yazi(self, x, y, metin, boy=13, renk=None, kalin=False, sag=False, orta=False, sigdir=None) -> int:
        f = F(boy, kalin)
        metin = "".join(ch for ch in str(metin) if ord(ch) <= 0xFFFF)   # yazı tipinde olmayan semboller kutu çıkıyordu (ör. 𓃵)
        if sigdir:
            while self._olc(metin, f) > sigdir and len(metin) > 2:
                metin = metin[:-2] + "…"
        g = self._olc(metin, f)
        if sag:
            x -= g
        elif orta:
            x -= g / 2
        # Segoe UI üst boşluğu: satırı eski (Consolas) yerleşimle aynı hizaya oturt
        self._d.text((x * OLCEK, y * OLCEK - boy * 0.16 * OLCEK), metin, font=f, fill=renk or C["metin"])
        return int(round(g))

    def piksel(self, x, y, metin, renk=None, olcek=1, sag=False, orta=False, golge=None) -> int:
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
        return int(round(g))

    def sayi(self, x, y, metin, boy=24, renk=None, sag=False) -> int:
        """Büyük, okunur sayı (kalın, yumuşak)."""
        return self.yazi(x, y, metin, boy, renk, kalin=True, sag=sag)

    def sar(self, metin, gen, boy=13) -> list[str]:
        f, out, s = F(boy), [], ""
        for k in str(metin).split():
            t = (s + " " + k).strip()
            if self._olc(t, f) > gen and s:
                out.append(s)
                s = k
            else:
                s = t
        return out + ([s] if s else [])

    # -------------------------------------------------------------- bileşenler
    def kutu(self, x, y, w, h, dolgu=None, cizgi=None, golge=0):
        if golge:                                       # sade tema: varsayılan gölge yok; istenirse yumuşak tek çizgi
            self.d.rectangle([x + 1, y + h, x + w - 1, y + h], fill=C["ince"])
        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=dolgu or C["yuzey"], outline=cizgi or C["ince"], width=1)

    def blok(self, x, y, w, h, baslik="", renk=None, sag="", sag_renk=None, bant=17) -> int:
        self.kutu(x, y, w, h)
        return self.baslik_bandi(x, y, w, baslik, renk, sag, sag_renk, bant)

    def baslik_bandi(self, x, y, w, baslik="", renk=None, sag="", sag_renk=None, bant=17) -> int:
        renk = renk or C["cizgi"]
        if baslik:
            self.d.rectangle([x + 1, y + 1, x + w - 2, y + bant], fill=C["yuzey"])
            self.d.rectangle([x + 1, y + 1, x + 3, y + bant], fill=renk)
            self.d.rectangle([x + 1, y + bant + 1, x + w - 2, y + bant + 1], fill=C["ince"])
            self.piksel(x + 9, y + 5, baslik, renk)
            if sag:
                dolgu = C["altin"] if sag_renk == C["sari"] else C["yuzey2"]
                self.rozet(x + w - 8, y + 3, sag, dolgu, C["metin"], sag=True)
        return y + bant + 6

    def rozet(self, x, y, metin, dolgu, yazi=None, sag=False) -> int:
        f = F(8.5, True)
        w = int(round(self._olc(str(metin), f))) + 8
        if sag:
            x -= w
        self.d.rectangle([x, y, x + w - 1, y + 12], fill=dolgu, outline=C["ince"])
        self.yazi(x + 4, y + 1.5, str(metin), 8.5, yazi or C["metin"], kalin=True)
        return w

    def olcu(self, x, y, w, h, et, deger, alt="", renk=None):
        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C["yuzey2"], outline=C["ince"])
        self.yazi(x + 5, y + 4, et, 10.5, C["soluk"], sigdir=w - 8)
        self.sayi(x + 5, y + 17, deger, 16, renk or C["metin"])
        if alt:
            self.yazi(x + 5, y + h - 14, alt, 10.5, C["soluk"], sigdir=w - 8)

    def satir(self, x, y, w, ust, alt="", sag="", sag_alt="", ikon=None, sag_renk=None, sag_alt_renk=None, ayrac=True) -> int:
        """Tek satır kayıt: renkli kare · başlık + açıklama · sağda değer. Döner: yükseklik."""
        if ayrac:
            for xx in range(x, x + w, 4):
                self.d.rectangle([xx, y, xx + 1, y], fill=C["kesik"])
        yy = y + 4
        self.d.rectangle([x + 2, yy + 5, x + 7, yy + 10], fill=ikon or C["soluk"])
        sg = self.yazi(x + w - 2, yy, sag, 13, sag_renk or C["metin"], kalin=True, sag=True) if sag else 0
        sg2 = self.yazi(x + w - 2, yy + 15, sag_alt, 11, sag_alt_renk or C["soluk"], sag=True) if sag_alt else 0
        self.yazi(x + 14, yy, ust, 13, C["metin"], kalin=True, sigdir=w - 22 - sg)
        if alt:
            self.yazi(x + 14, yy + 15, alt, 11, C["soluk"], sigdir=w - 24 - sg2)
        return 33 if alt or sag_alt else 22

    def grafik(self, x, y, w, h, seri, renk, birim="USD", taban: float | None = None):
        """Kasa grafiği, YÜZDE cinsinden: taban (yatırılan) = %0. Yumuşak çizgi + saydam dolgu, yatay ızgara ve
        yüzde etiketleri, sıfır çizgisi kesikli, uçta son değer. Süre uzadıkça seri sütun başına toplanır
        (aylar sonra da aynı okunurluk), zaman ekseni saat → gün → ay işaretlerine geçer."""
        self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=C["beyaz"], outline=C["ince"])
        p = [(t, v) for t, v in (seri or []) if v]
        if len(p) < 2:
            self.yazi(x + w / 2, y + h / 2 - 6, "veri birikiyor", 11, C["soluk"], orta=True)
            return
        taban = taban or p[0][1]
        S = OLCEK
        sol_pay, alt_pay = 40, 14                    # yüzde etiketleri solda, tarih altta
        gx0, gy0, gx1, gy1 = x + sol_pay, y + 10, x + w - 8, y + h - alt_pay
        t0, t1 = p[0][0], p[-1][0]
        # sütun başına son değer (uzun seride sabit çözünürlük)
        n = max(2, int((gx1 - gx0) * S))
        kova = [None] * n
        for t, v in p:
            i = min(n - 1, int((t - t0) / max(1.0, t1 - t0) * (n - 1)))
            kova[i] = (v / taban - 1) * 100
        yuz = []
        son = None
        for v in kova:
            son = v if v is not None else son
            yuz.append(son)
        vals = [v for v in yuz if v is not None]
        lo, hi = min(min(vals), 0.0), max(max(vals), 0.0)
        adim = _guzel_adim((hi - lo) or 1.0)
        lo = adim * int(lo // adim) - (adim if abs(lo % adim) < 1e-9 and lo < 0 else 0)
        hi = adim * (int(hi // adim) + 1)
        if hi - lo < 2 * adim:
            hi += adim

        def Y(v):
            return gy1 - (v - lo) / (hi - lo) * (gy1 - gy0)
        # ızgara + yüzde etiketleri (24 Eki: kısa grafikte etiketler üst üste biniyordu -> aralık < 11 ise atlanır, 0 hep yazılır)
        yazilan = [Y(0.0)]
        v = lo
        while v <= hi + 1e-9:
            yy = Y(v)
            if abs(v) < 1e-9:
                for xx in range(int(gx0), int(gx1), 6):
                    self.d.line([(xx, yy), (xx + 3, yy)], fill=C["soluk"], width=1)
            else:
                self.d.line([(gx0, yy), (gx1, yy)], fill=(238, 233, 223), width=0.5)
            et = ("+" if v > 0 else ("−" if v < 0 else "")) + f"%{_tr_sayi(abs(v), adim)}"
            if abs(v) < 1e-9 or all(abs(yy - o) >= 11 for o in yazilan):
                self.yazi(gx0 - 4, yy - 6, et, 10, C["soluk"], sag=True)
                yazilan.append(yy)
            v += adim
        # zaman işaretleri
        for ts, et in _zaman_isaretleri(t0, t1):
            xx = gx0 + (ts - t0) / max(1.0, t1 - t0) * (gx1 - gx0)
            self.d.line([(xx, gy1), (xx, gy1 + 2)], fill=C["soluk"], width=0.5)
            self.yazi(xx, gy1 + 2, et, 9.5, C["soluk"], orta=True)
        # dolgu + çizgi: taban (%0) üstü yeşil, altı kırmızı (panelle aynı; 24 Eki). Her renk ayrı katmanda, sıfır çizgisinde maskelenir.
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
            if q == nokta[-1] or abs(q[0] - nokta[-1][0]) < 70 * S:      # son değer kutusuyla çakışmasın
                continue
            rk = C["arti"] if yuk else C["eksi"]
            self._d.ellipse([q[0] - 2.2 * S, q[1] - 2.2 * S, q[0] + 2.2 * S, q[1] + 2.2 * S], fill=rk)
            v = (gy1 - q[1] / S) / (gy1 - gy0) * (hi - lo) + lo
            et = ("+" if v > 0 else ("−" if v < 0 else "")) + f"%{_tr_sayi(abs(v), 0.1)}"
            qx = q[0] / S
            hiza = {"sag": qx > gx1 - 30, "orta": gx0 + 30 <= qx <= gx1 - 30}
            if yuk:
                self.yazi(qx, q[1] / S - 14, et, 9.5, rk, kalin=True, sag=hiza["sag"], orta=hiza["orta"])
            else:                                       # en düşük: noktanın yanında (alttaki tarih etiketlerine çarpmasın)
                sol = qx > gx1 - 40
                self.yazi(qx + (-5 if sol else 5), q[1] / S - 6, et, 9.5, rk, kalin=True, sag=sol)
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

    def bitir(self, yuk: int | None = None) -> bytes:
        im = self.im if yuk is None else self.im.crop((0, 0, self.im.width, yuk * OLCEK))
        if self.logo_xy:                            # panelle aynı logo (pfont.logo)
            from .pfont import logo
            lg = logo(6)
            k = 0.5                                     # panel logosunun yarısı (son çözünürlükte 3 px/hücre)
            lg = lg.resize((int(lg.width * k), int(lg.height * k)), Image.NEAREST)
            im.paste(lg, (self.logo_xy[0] * OLCEK, self.logo_xy[1] * OLCEK), lg)
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        return b.getvalue()


def _guzel_adim(aralik: float) -> float:
    """Izgara adımı: aralığı 3–5 çizgiye bölen 1/2/2,5/5×10^k."""
    import math
    ham = aralik / 4
    k = 10 ** math.floor(math.log10(ham))
    for m in (1, 2, 2.5, 5, 10):
        if ham <= m * k:
            return m * k
    return 10 * k


def _tr_sayi(v: float, adim: float) -> str:
    d = 0 if adim >= 1 else (1 if adim >= 0.1 else 2)
    return f"{v:.{d}f}".replace(".", ",")


def _zaman_isaretleri(t0: float, t1: float) -> list[tuple[float, str]]:
    """Süreye göre 3–6 işaret: < 2 gün saat, < 60 gün gün, sonrası ay."""
    sure = t1 - t0
    out = []
    if sure < 2 * 86400:
        adim = next(a for a in (3600, 2 * 3600, 3 * 3600, 6 * 3600, 12 * 3600) if sure / a <= 6)
        t = (int(t0 // adim) + 1) * adim
        while t < t1:
            d = datetime.fromtimestamp(t)
            out.append((t, f"{d:%H:%M}" if d.hour or d.minute else f"{d.day} {AY_KISA[d.month - 1]}"))
            t += adim
    elif sure < 60 * 86400:
        gun = next(g for g in (1, 2, 3, 7, 14) if sure / (g * 86400) <= 6)
        d = datetime.fromtimestamp(t0).replace(hour=0, minute=0, second=0, microsecond=0)
        t = d.timestamp() + 86400
        while t < t1:
            dd = datetime.fromtimestamp(t)
            if (dd.toordinal() % gun) == 0 or gun == 1:
                out.append((t, f"{dd.day} {AY_KISA[dd.month - 1]}"))
            t += 86400
    else:
        d = datetime.fromtimestamp(t0)
        y, a = d.year, d.month
        while True:
            a += 1
            if a > 12:
                y, a = y + 1, 1
            t = datetime(y, a, 1).timestamp()
            if t >= t1:
                break
            out.append((t, f"{AY_KISA[a - 1]} {str(y)[2:]}"))
        if len(out) > 6:
            out = out[::(len(out) + 5) // 6]
    return out


def _tr(s) -> str:
    return str(s).replace("–", "-").replace("—", "-").replace("…", "...")


def _usd(v):
    from ..yardim import usd
    return usd(v)


def baslik_seridi(t: Tuval, sag_ust: str, sag_alt: str, h: int = 36) -> int:
    """Üst şerit: koyu bant + programın kendi logosu + tarih. Döner: alt kenar y."""
    t.d.rectangle([0, 0, t.w - 1, h - 1], fill=(30, 26, 46))
    t.d.rectangle([0, h, t.w - 1, h], fill=(0, 0, 0))
    t.logo_xy = (9, 4)
    t.yazi(t.w - 10, 6, sag_ust, 13, C["beyaz"], kalin=True, sag=True)
    t.yazi(t.w - 10, 21, sag_alt, 11, (200, 192, 230), sag=True)
    return h + 2



