"""Telegram / panel görselleri: ofis ekran görüntüsü + teknik, sade panolar (Pillow).

Tasarım: koyu zemin (#0f1115), kart yüzeyi (#171a21), ince çizgi (#262b35), metin (#d7dce3), sessiz etiket
(#8b93a1), tek vurgu altın (#c9a24a), veri renkleri yalnız kâr/zarar (yeşil #5ad08a / kırmızı #ff7b6e).
Rakamlar Consolas (eş aralıklı), etiketler Segoe UI. Telefon için 1440 px genişlik, büyük yazılar (≥ 26 px),
yükseklik içerikle büyür (≤ 2500 px). Emoji yok.
"""
from __future__ import annotations

import io
import time
from datetime import datetime
from pathlib import Path

from . import ofis3 as ofis

BG, CARD, CARD2, LINE, TXT, MUTED, GOLD = "#0f1115", "#171a21", "#1d212a", "#262b35", "#d7dce3", "#8b93a1", "#c9a24a"
UP, DOWN = "#5ad08a", "#ff7b6e"
W = 1440
_FONTS: dict = {}


def _font(kind: str, size: int):
    from PIL import ImageFont
    key = (kind, size)
    if key in _FONTS:
        return _FONTS[key]
    cands = {"mono": ["consola.ttf", "lucon.ttf", "cour.ttf"], "monob": ["consolab.ttf", "consola.ttf"],
             "sans": ["segoeui.ttf", "arial.ttf"], "sansb": ["segoeuib.ttf", "seguisb.ttf", "arialbd.ttf"],
             "light": ["segoeuil.ttf", "segoeui.ttf"]}[kind]
    f = None
    for name in cands:
        for d in (Path("C:/Windows/Fonts"), Path.home() / "AppData/Local/Microsoft/Windows/Fonts"):
            p = d / name
            if p.exists():
                try:
                    f = ImageFont.truetype(str(p), size)
                    break
                except OSError:
                    continue
        if f:
            break
    if f is None:
        f = ImageFont.load_default()
    _FONTS[key] = f
    return f


def num(v: float, d: int = 2) -> str:
    """Türkçe sayı: binlik nokta, ondalık virgül."""
    return f"{float(v):,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def money(v: float, cur: str = "$", sign: bool = True) -> str:
    v = float(v or 0)
    pre = ("+" if v >= 0 else "−") if sign else ("−" if v < 0 else "")
    if cur != "$":
        return f"{pre}{num(abs(v), 4)} SOL"
    return pre + "$" + num(abs(v), 2 if abs(v) < 1000 else 0)


def pct(v: float, d: int = 1) -> str:
    v = float(v or 0)
    return f"{'+' if v >= 0 else '−'}{num(abs(v), d)}%"


def dur(sec: float) -> str:
    sec = max(0.0, float(sec or 0))
    if sec < 3600:
        return f"{sec / 60:.0f} dk"
    if sec < 2 * 86400:
        return f"{num(sec / 3600, 1)} sa"
    return f"{num(sec / 86400, 1)} gün"


def tone(v: float) -> str:
    return UP if v > 0 else DOWN if v < 0 else TXT


class Pano:
    """Dikey akan kart yerleşimi (y imleci)."""

    def __init__(self, width: int = W, height: int = 2600):
        from PIL import Image, ImageDraw
        self.im = Image.new("RGB", (width, height), BG)
        self.d = ImageDraw.Draw(self.im)
        self.w, self.y, self.L, self.R = width, 0, 48, width - 48

    def text(self, x, y, s, kind="sans", size=24, fill=TXT, anchor="la"):
        self.d.text((x, y), str(s), font=_font(kind, size), fill=fill, anchor=anchor)

    def tw(self, s, kind="sans", size=24) -> int:
        return int(self.d.textlength(str(s), font=_font(kind, size)))

    def fit(self, s: str, maxw: int, kind="sans", size=24) -> str:
        s = str(s)
        while s and self.tw(s, kind, size) > maxw:
            s = s[:-2].rstrip(" ·") + "…"
        return s

    def card(self, h: int, title: str | None = None, right: str | None = None, right_fill=MUTED):
        y0 = self.y
        self.d.rounded_rectangle((self.L, y0, self.R, y0 + h), radius=14, fill=CARD, outline=LINE)
        if title:
            self.text(self.L + 28, y0 + 18, title, "sansb", 23, TXT)
        if right:
            self.text(self.R - 28, y0 + 22, right, "mono", 19, right_fill, "ra")
        return y0

    def line(self, y, x0=None, x1=None, fill=LINE):
        self.d.line(((x0 or self.L + 28), y, (x1 or self.R - 28), y), fill=fill, width=1)

    def paste(self, im, x, y):
        self.im.paste(im, (x, y))

    def png(self) -> bytes:
        out = self.im.crop((0, 0, self.w, min(self.im.height, self.y + 24)))
        buf = io.BytesIO()
        out.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def header(p: Pano, tag: str, now: float, sub: str | None = None):
    p.y = 26
    p.text(p.L, p.y + 2, "ETRE", "sansb", 34, GOLD)
    x = p.L + p.tw("ETRE", "sansb", 34) + 14
    p.text(x, p.y + 12, "TRADING-BOT OFFICE", "sans", 17, MUTED)
    x += p.tw("TRADING-BOT OFFICE", "sans", 17) + 26
    p.d.rounded_rectangle((x, p.y + 8, x + p.tw(tag, "mono", 17) + 24, p.y + 36), radius=8, outline=GOLD)
    p.text(x + 12, p.y + 12, tag, "mono", 17, GOLD)
    p.text(p.R, p.y + 14, datetime.fromtimestamp(now).strftime("%d.%m.%Y  ·  %H:%M"), "mono", 19, MUTED, "ra")
    if sub:
        p.text(p.L, p.y + 50, sub, "sans", 18, MUTED)
    p.y += 86 if sub else 64


def kasa_card(p: Pano, k: dict):
    """Kasa: nakit / açık (gerçekleşmemiş) / kapalı (gerçekleşen) ayrı ayrı."""
    fx = k.get("sol_usd") or 0
    cur = "$" if fx > 0 else "SOL"
    mul = fx if fx > 0 else 1.0
    M = lambda v, s=True: money(float(v or 0) * mul, cur, s)  # noqa: E731
    y0 = p.card(372, None)
    p.text(p.L + 28, y0 + 22, "KASA DEĞERİ", "mono", 16, MUTED)
    p.text(p.L + 26, y0 + 46, M(k.get("nav"), False), "light", 64, TXT)
    sol = f"{num(k.get('nav') or 0, 4)} SOL" if fx > 0 else ""
    mode = "gerçek para" if k.get("real") else "simülasyon"
    p.text(p.L + 30, y0 + 124, "  ·  ".join(x for x in (sol, mode, ("durduruldu" if k.get("paused") else "")) if x), "sans", 18, MUTED)
    pp = float(k.get("profit_pct") or 0)
    p.text(p.R - 28, y0 + 30, pct(pp), "monob", 34, tone(pp), "ra")
    p.text(p.R - 28, y0 + 74, f"başlangıçtan beri  ·  {M(k.get('profit'))}", "sans", 17, MUTED, "ra")
    if k.get("block"):
        p.text(p.R - 28, y0 + 100, f"yeni giriş yok: {k['block']}", "sans", 17, DOWN, "ra")
    p.line(y0 + 158)
    cols = [("NAKİT", M(k.get("cash"), False), TXT, "serbest SOL"),
            ("AÇIK POZİSYONLAR", M(k.get("open_value"), False), TXT,
             f"{int(k.get('open_n') or 0)} adet  ·  maliyet {M(k.get('open_cost'), False)}"),
            ("GERÇEKLEŞMEMİŞ", M(k.get("open_pnl")), tone(float(k.get("open_pnl") or 0)), "açıklar şu an satılsa"),
            ("GERÇEKLEŞEN", M(k.get("closed_pnl")), tone(float(k.get("closed_pnl") or 0)),
             f"{int(k.get('closed_n') or 0)} kapalı işlem  ·  {k.get('since_label') or 'sıfırlamadan beri'}")]
    cw = (p.R - p.L - 56) / 4
    for i, (lab, val, col, sub) in enumerate(cols):
        x = p.L + 28 + i * cw
        p.text(x, y0 + 176, lab, "mono", 14, MUTED)
        p.text(x - 1, y0 + 198, val, "monob", 30, col)
        p.text(x, y0 + 240, p.fit(sub, cw - 20, "sans", 15), "sans", 15, MUTED)
        if i:
            p.d.line((x - 20, y0 + 176, x - 20, y0 + 262), fill=LINE)
    p.line(y0 + 282)
    tiles = [("bugün", pct(k.get("day_pct")), tone(float(k.get("day_pct") or 0))),
             ("bu hafta", pct(k.get("week_pct")), tone(float(k.get("week_pct") or 0))),
             ("zirveden", f"−{num(k.get('dd_pct') or 0, 1)}%" if (k.get("dd_pct") or 0) > 0.05 else "0,0%", MUTED),
             ("işlem tutarı", M(k.get("size"), False), TXT),
             ("yatırılan", M(k.get("invested"), False), TXT)]
    tw = (p.R - p.L - 56) / 5
    for i, (lab, val, col) in enumerate(tiles):
        x = p.L + 28 + i * tw
        p.text(x, y0 + 300, lab, "sans", 15, MUTED)
        p.text(x, y0 + 322, val, "monob", 24, col)
    p.y = y0 + 372 + 22


def positions_card(p: Pano, title: str, rows: list[dict], fx: float, kind: str, right: str | None = None,
                   right_fill=MUTED, max_rows: int = 10, empty: str = "yok"):
    """kind: open (sym, trader, age_s, pct, pnl_sol, cost_sol) | closed (sym, trader, closed, dur_s, pct, pnl_sol, cost_sol, reason)"""
    cur = "$" if fx > 0 else "SOL"
    mul = fx if fx > 0 else 1.0
    M = lambda v, s=True: money(float(v or 0) * mul, cur, s)  # noqa: E731
    rows = list(rows)[:max_rows]
    RH = 66
    h = 72 + max(1, len(rows)) * RH + 16
    y0 = p.card(h, title, right, right_fill)
    y = y0 + 66
    if not rows:
        p.text(p.L + 56, y + 18, empty, "sans", 19, MUTED)
    for i, r in enumerate(rows):
        if i:
            p.line(y)
        v = float(r.get("pct") or 0)
        col = tone(v)
        p.d.rounded_rectangle((p.L + 28, y + 14, p.L + 34, y + RH - 14), radius=3, fill=col if v else LINE)
        p.text(p.L + 52, y + 10, p.fit(str(r.get("sym") or "?"), 420, "sansb", 22), "sansb", 22, TXT)
        if kind == "open":
            sub = "  ·  ".join(x for x in (str(r.get("trader") or "?"), f"açık {dur(r.get('age_s'))}", r.get("note")) if x)
        else:
            when = datetime.fromtimestamp(float(r["closed"])).strftime("%H:%M") if r.get("closed") else ""
            sub = "  ·  ".join(x for x in (str(r.get("trader") or "?"), when, dur(r.get("dur_s")), r.get("reason")) if x)
        p.text(p.L + 52, y + 38, p.fit(sub, 640, "sans", 16), "sans", 16, MUTED)
        p.text(p.R - 28, y + 10, M(r.get("pnl_sol")), "monob", 22, col, "ra")
        cost = float(r.get("cost_sol") or 0)
        p.text(p.R - 28, y + 40, f"{pct(v, 0)}   ·   {M(cost, False)} → {M(cost + float(r.get('pnl_sol') or 0), False)}",
               "mono", 16, MUTED, "ra")
        y += RH
    p.y = y0 + h + 22


def lines_card(p: Pano, title: str, lines: list, right: str | None = None, size: int = 18, mono: bool = False,
               min_h: int = 0):
    """Basit satır listesi; satır (metin) ya da (metin, renk)."""
    LH = size + 14
    h = max(min_h, 70 + max(1, len(lines)) * LH + 10)
    y0 = p.card(h, title, right)
    y = y0 + 64
    if not lines:
        p.text(p.L + 28, y, "—", "sans", size, MUTED)
    for ln in lines:
        txt, col = (ln, TXT) if isinstance(ln, str) else (ln[0], ln[1] or TXT)
        p.text(p.L + 28, y, p.fit(txt, p.R - p.L - 56, "mono" if mono else "sans", size), "mono" if mono else "sans",
               size, col)
        y += LH
    p.y = y0 + h + 22


def table_card(p: Pano, title: str, cols: list[tuple], rows: list[list], right: str | None = None, size: int = 17,
               max_rows: int = 20):
    """cols: [(başlık, genişlik, hiza)] hiza: l|r ; rows: [[hücre|(hücre, renk)]]"""
    RH = size + 16
    rows = rows[:max_rows]
    h = 70 + 30 + max(1, len(rows)) * RH + 12
    y0 = p.card(h, title, right)
    y = y0 + 62
    x = p.L + 28
    xs = []
    for name, w, al in cols:
        xs.append((x, w, al))
        p.text(x + (w - 8 if al == "r" else 0), y, name, "mono", 14, MUTED, "ra" if al == "r" else "la")
        x += w
    y += 26
    p.line(y - 4)
    if not rows:
        p.text(p.L + 28, y + 4, "—", "sans", size, MUTED)
    for r in rows:
        for (x, w, al), cell in zip(xs, r):
            txt, col = (cell, TXT) if not isinstance(cell, tuple) else (cell[0], cell[1] or TXT)
            txt = p.fit(str(txt), w - 10, "mono", size)
            p.text(x + (w - 8 if al == "r" else 0), y + 6, txt, "mono", size, col, "ra" if al == "r" else "la")
        y += RH
    p.y = y0 + h + 22


# ---------------------------------------------------------------- bileşik görseller
def cizgi_card(p: Pano, title: str, seri: list, cur: str = "$", right: str | None = None, h: int = 300, sc: int = 4,
               gun_cizgi: bool = True):
    """Piksel çizgi grafik: seri = [(ts, değer)] artan. Düşük çözünürlükte çizilir, NEAREST ile büyütülür (ofis konsepti).
    Sağda son / zirve / dip / başlangıç; altta gün etiketleri; başlangıç değeri kesikli çizgi."""
    from PIL import Image, ImageDraw
    pts = [(float(t), float(v)) for t, v in seri if v is not None]
    y0 = p.card(h, title, right)
    if len(pts) < 2:
        p.text(p.L + 28, y0 + 60, "Henüz yeterli veri yok", "sans", 18, MUTED)
        p.y += h + 18
        return
    pts.sort()
    lx, rx = p.L + 28, p.R - 28 - 190
    cw, chh = (rx - lx) // sc, (h - 96) // sc
    im = Image.new("RGB", (cw, chh), CARD)
    d = ImageDraw.Draw(im)
    t0, t1 = pts[0][0], pts[-1][0]
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-9:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad

    def X(t):
        return int((t - t0) / max(1e-9, (t1 - t0)) * (cw - 2)) + 1

    def Y(v):
        return int((hi - v) / (hi - lo) * (chh - 2)) + 1

    # nokta ızgara
    for gy in range(0, chh, max(4, chh // 5)):
        for gx in range(0, cw, 3):
            d.point((gx, gy), fill=LINE)
    # gün sınırları
    days = []
    if gun_cizgi:
        t = time.mktime(time.localtime(t0)[:3] + (0, 0, 0) + time.localtime(t0)[6:]) + 86400
        while t < t1:
            days.append(t)
            for gy in range(0, chh, 2):
                d.point((X(t), gy), fill=LINE)
            t += 86400
    # başlangıç çizgisi (kesikli)
    yb = Y(pts[0][1])
    for gx in range(0, cw, 4):
        d.line((gx, yb, gx + 1, yb), fill=MUTED)
    col = UP if pts[-1][1] >= pts[0][1] else DOWN
    # alan dolgusu (karanlık ton) + çizgi
    fill = tuple(int(c * 0.55 + b * 0.45) for c, b in zip(_rgb(col), _rgb(CARD)))
    poly = [(X(t), Y(v)) for t, v in pts]
    d.polygon(poly + [(poly[-1][0], chh - 1), (poly[0][0], chh - 1)], fill=fill)
    d.line(poly, fill=col, width=1)
    # son nokta
    ex, ey = poly[-1]
    d.rectangle((ex - 1, ey - 1, ex + 1, ey + 1), fill=TXT)
    p.paste(im.resize((cw * sc, chh * sc), Image.NEAREST), lx, y0 + 56)
    # gün etiketleri
    yl = y0 + 56 + chh * sc + 6
    for t in days:
        xd = lx + X(t) * sc
        if xd - lx < 120 or lx + cw * sc - xd < 120:      # baş/son etiketiyle çakışmasın
            continue
        p.text(xd, yl, time.strftime("%d.%m", time.localtime(t)), "mono", 15, MUTED, "ma")
    p.text(lx, yl, time.strftime("%d.%m %H:%M", time.localtime(t0)), "mono", 15, MUTED, "la")
    p.text(lx + cw * sc, yl, time.strftime("%d.%m %H:%M", time.localtime(t1)), "mono", 15, MUTED, "ra")
    # sağ sütun
    bx, by = rx + 24, y0 + 60
    son, bas = pts[-1][1], pts[0][1]
    chg = (son / bas - 1) * 100 if bas else 0
    for lab, val, f in (("son", money(son, cur, False), TXT), ("değişim", pct(chg), tone(chg)),
                        ("zirve", money(max(vals), cur, False), MUTED), ("dip", money(min(vals), cur, False), MUTED),
                        ("başlangıç", money(bas, cur, False), MUTED)):
        p.text(bx, by, lab, "sans", 15, MUTED)
        p.text(p.R - 28, by - 2, val, "mono", 19, f, "ra")
        by += 40
    p.y += h + 18


def _rgb(c):
    from PIL import ImageColor
    return ImageColor.getrgb(c) if isinstance(c, str) else tuple(c)


def ofis_png(scene: dict, k: dict, opens: list[dict], closed: list[dict], sistem: list, tag: str = "OFİS",
             now: float | None = None, scale: int = 2, caption: str | None = None) -> bytes:
    """Telegram ana görseli: ofis sahnesi + kasa (nakit/açık/kapalı) + açık pozisyonlar + son kapananlar + sistem."""
    now = now or time.time()
    p = Pano(W, 3400)
    header(p, tag, now, caption)
    from PIL import Image
    sc = Image.open(io.BytesIO(ofis.render(scene, 1)))
    if sc.width != W:
        sc = sc.resize((W, int(sc.height * W / sc.width)), Image.NEAREST)
    p.paste(sc, 0, p.y)
    p.y += sc.height + 22
    kasa_card(p, k)
    seri = k.get("nav_seri") or []
    if seri:
        gun = (seri[-1][0] - seri[0][0]) / 86400
        cizgi_card(p, "Kasa değeri", seri, k.get("nav_seri_cur") or "$",
                   f"son {gun:.0f} gün" if gun >= 1.5 else f"son {gun * 24:.0f} saat")
    fx = k.get("sol_usd") or 0
    oc = sum(float(o.get("cost_sol") or 0) for o in opens)
    op = sum(float(o.get("pnl_sol") or 0) for o in opens)
    mul = fx if fx > 0 else 1.0
    cur = "$" if fx > 0 else "SOL"
    positions_card(p, f"Açık pozisyonlar  ·  {len(opens)}", opens, fx, "open",
                   f"maliyet {money(oc * mul, cur, False)}  ·  şu an {money((oc + op) * mul, cur, False)}  ·  {money(op * mul, cur)}"
                   if opens else None, tone(op), empty="Açık pozisyon yok")
    n = len(closed)
    cp = sum(float(c.get("pnl_sol") or 0) for c in closed)
    wins = sum(1 for c in closed if float(c.get("pnl_sol") or 0) > 0)
    positions_card(p, f"Son 24 saat kapananlar  ·  {n}", closed, fx, "closed",
                   f"{wins} kâr / {n - wins} zarar  ·  {money(cp * mul, cur)}" if n else None, tone(cp),
                   empty="Son 24 saatte kapanan işlem yok")
    lines_card(p, "Sistem", sistem, size=17, mono=True)
    return p.png()


def oda_png(scene: dict, title: str, lines: list, now: float | None = None) -> bytes:
    """Trader odası ekran görüntüsü (oda kırpması 3x) + giriş/çıkış satırları."""
    now = now or time.time()
    p = Pano(W, 1800)
    header(p, "TRADER ODASI", now)
    from PIL import Image
    sc = Image.open(io.BytesIO(ofis.render(scene, 2, ofis.room_crop("spot", 1))))
    if sc.width > W:
        sc = sc.resize((W, int(sc.height * W / sc.width)), Image.NEAREST)
    p.paste(sc, (W - sc.width) // 2, p.y)
    p.y += sc.height + 22
    lines_card(p, title, lines, size=19)
    return p.png()


def kart_png(tag: str, title: str, sections: list, now: float | None = None) -> bytes:
    """Genel pano görseli: sections = [("lines", başlık, satırlar) | ("table", başlık, cols, rows)]"""
    now = now or time.time()
    p = Pano(W, 4000)
    header(p, tag, now, title)
    for s in sections:
        if s[0] == "lines":
            lines_card(p, s[1], s[2], size=18, mono=bool(s[3]) if len(s) > 3 else False)
        elif s[0] == "table":
            table_card(p, s[1], s[2], s[3])
    return p.png()


# ---------------------------------------------------------------- v3 Telegram kartları (büyük yazı, az öğe)
def lab2_kart(p: Pano, l2: dict, l2_open: list[dict], l2_closed: list[dict], l2_seri: list):
    """Kaldıraç (Hyperliquid, SİM) bölümü: sim kasa özeti + sim kasa grafiği + açık / kapanan sim işlemler."""
    l2 = l2 or {}
    hz = l2.get("hazirlik") or []
    lines_card(p, "Kaldıraç · Hyperliquid (SİM)", [
        (f"sim kasa {money(l2.get('equity') or 0, '$', False)}  ·  {pct(l2.get('pnl_pct') or 0)} başlangıçtan  ·  nakit {money(l2.get('cash') or 0, '$', False)}  ·  "
         f"gerçekleşmemiş {money(l2.get('upnl') or 0, '$')}", tone(float(l2.get('pnl') or 0))),
        f"açık {l2.get('n_open', 0)}  ·  kapanan {l2.get('closed_n', 0)}  ·  kârlı %{(l2.get('win') or 0) * 100:.0f}  ·  kadro {l2.get('roster', 0)}  ·  "
        f"gerçeğe hazırlık {sum(1 for h in hz if h.get('ok'))}/{len(hz)}"], size=19)
    if l2_seri and len(l2_seri) >= 2:
        gun = (l2_seri[-1][0] - l2_seri[0][0]) / 86400
        cizgi_card(p, "Sim kasa değeri · kaldıraç", l2_seri, "$", f"son {gun:.0f} gün" if gun >= 1.5 else f"son {gun * 24:.0f} saat", h=260)
    if l2_open:
        table_card(p, f"Açık sim işlemler  ·  {len(l2_open)}", [("COİN", 150, "l"), ("YÖN", 90, "l"), ("TRADER", 300, "l"), ("KALD", 90, "r"),
                                                              ("MARJ $", 160, "r"), ("K/Z $", 170, "r"), ("%", 110, "r")],
                   [[p2["coin"], p2["side"], p2["name"], f"{p2['lev']:g}x", money(p2["margin"], "$", False), (money(p2["pnl"], "$"), tone(p2["pnl"])),
                     (pct(p2["pct"], 1), tone(p2["pnl"]))] for p2 in l2_open[:8]], size=19)
    if l2_closed:
        table_card(p, "Son kapanan sim işlemler", [("COİN", 150, "l"), ("YÖN", 90, "l"), ("TRADER", 300, "l"), ("NEDEN", 260, "l"),
                                                   ("K/Z $", 170, "r"), ("%", 110, "r")],
                   [[p2["coin"], p2["side"], p2["name"], p2.get("reason") or "", (money(p2["pnl"], "$"), tone(p2["pnl"])), (pct(p2["pct"], 1), tone(p2["pnl"]))]
                    for p2 in l2_closed[:6]], size=19)


def durum_png(k: dict, opens: list[dict], closed: list[dict], now: float | None = None, lab2: dict | None = None, lab2_open: list | None = None,
              lab2_closed: list | None = None, lab2_seri: list | None = None) -> bytes:
    """5 dk'da bir DURUM: spot kasa + kasa grafiği + açık işlemler + son kapananlar + kaldıraç (sim) kasası ve işlemleri."""
    now = now or time.time()
    p = Pano(W, 4600)
    header(p, "DURUM", now)
    kasa_card(p, k)
    seri = k.get("nav_seri") or []
    if seri:
        gun = (seri[-1][0] - seri[0][0]) / 86400
        cizgi_card(p, "Kasa değeri · spot", seri, k.get("nav_seri_cur") or "$", f"son {gun:.0f} gün" if gun >= 1.5 else f"son {gun * 24:.0f} saat", h=320)
    fx = k.get("sol_usd") or 0
    mul = fx if fx > 0 else 1.0
    cur = "$" if fx > 0 else "SOL"
    oc = sum(float(o.get("cost_sol") or 0) for o in opens)
    op = sum(float(o.get("pnl_sol") or 0) for o in opens)
    positions_card(p, f"Açık işlemler  ·  {len(opens)}", opens, fx, "open",
                   f"maliyet {money(oc * mul, cur, False)}  ·  şu an {money((oc + op) * mul, cur, False)}  ·  {money(op * mul, cur)}" if opens else None,
                   tone(op), empty="Açık işlem yok", max_rows=12)
    n = len(closed)
    cp = sum(float(c.get("pnl_sol") or 0) for c in closed)
    wins = sum(1 for c in closed if float(c.get("pnl_sol") or 0) > 0)
    positions_card(p, f"Son kapananlar  ·  {n}", closed, fx, "closed", f"{wins} kâr / {n - wins} zarar  ·  {money(cp * mul, cur)}" if n else None,
                   tone(cp), empty="Son 24 saatte kapanan yok", max_rows=6)
    if lab2 is not None:
        lab2_kart(p, lab2, lab2_open or [], lab2_closed or [], lab2_seri or [])
    return p.png()


def saatlik_png(k: dict, opens: list[dict], closed: list[dict], sistem: list, lab1_aday: list[dict], lab2: dict, haber: list[dict],
                gecikme: dict | None = None, now: float | None = None) -> bytes:
    """Saat başı AYRINTILI RAPOR: kasa + grafik + 24 sa işlemler + Lab 1 adayları + Lab 2 sim + sistem + haber özeti."""
    now = now or time.time()
    p = Pano(W, 4200)
    header(p, "SAAT RAPORU", now)
    kasa_card(p, k)
    seri = k.get("nav_seri") or []
    if seri:
        gun = (seri[-1][0] - seri[0][0]) / 86400
        cizgi_card(p, "Kasa değeri", seri, k.get("nav_seri_cur") or "$", f"son {gun:.0f} gün" if gun >= 1.5 else f"son {gun * 24:.0f} saat")
    fx = k.get("sol_usd") or 0
    mul = fx if fx > 0 else 1.0
    cur = "$" if fx > 0 else "SOL"
    n = len(closed)
    cp = sum(float(c.get("pnl_sol") or 0) for c in closed)
    wins = sum(1 for c in closed if float(c.get("pnl_sol") or 0) > 0)
    positions_card(p, f"Son 24 saat  ·  {n} işlem", closed, fx, "closed", f"{wins} kâr / {n - wins} zarar  ·  {money(cp * mul, cur)}" if n else None,
                   tone(cp), empty="Son 24 saatte kapanan yok", max_rows=10)
    if opens:
        positions_card(p, f"Açık işlemler  ·  {len(opens)}", opens, fx, "open", None, max_rows=8)
    lines_card(p, "Lab 1 · aday panosu", [(f"{x['handle']} · puan {x['puan']:.0f} · {' · '.join((x.get('why') or [])[:2])}", UP) for x in lab1_aday[:6]] or ["şimdilik aday yok"], size=19)
    l2 = lab2 or {}
    lab2_kart(p, l2, l2.get("_open") or [], l2.get("_closed") or [], l2.get("_seri") or [])
    g = gecikme or {}
    sat = list(sistem)
    if g.get("alim_sn") is not None:
        sat.append((f"gecikme (24 sa): sinyal {g.get('sinyal_sn') or 0:.1f} sn · alım {g['alim_sn']:.1f} sn" + (f" · satış {g['satis_sn']:.1f} sn" if g.get("satis_sn") is not None else ""), MUTED))
    lines_card(p, "Sistem", sat, size=17, mono=True)
    if haber:
        lines_card(p, "Haber günlüğü · son", [(f"{datetime.fromtimestamp(h['ts']).strftime('%H:%M')} {h['kaynak']}: {h['metin']}", TXT if h.get('onem', 1) >= 2 else MUTED) for h in haber[:8]], size=17)
    return p.png()
