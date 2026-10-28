"""Piksel DURUM panosu (Telegram, 5 dk'da bir): ofisle aynı piksel dilinde, küçük görsel, büyük yazı.

Taban 520 px genişlik, 5x7 piksel yazı 2-4 kat; NEAREST ile 2x büyütülür (1040 px). Bölümler: kasa (nakit / açık / gerçekleşen),
7 günlük piksel çizgi grafiği, açık işlemler, son kapananlar, kaldıraç (sim) kasası + grafik + açık sim işlemler.
"""
from __future__ import annotations

import io
import time

from . import piksel3 as px
from .gorsel import money, num, pct

BG, PANEL, PANEL2, LINE = "#1a1c22", "#262a35", "#1f232c", "#3c4354"
TXT, MUTED, GOLD, UP, DOWN, WARN, BLUE = "#f6f3ea", "#9aa3b5", "#e4bd52", "#5ad08a", "#ff7b6e", "#f2c14e", "#7fb7e8"
W = 520


def tone(v: float) -> str:
    return UP if v > 0 else DOWN if v < 0 else TXT


def kisa(s, n: int = 7) -> str:
    s = str(s or "?")
    return s if len(s) <= n else s[: n - 1] + "…"


class Pano:
    def __init__(self, h: int = 2200):
        self.tv = px.Tuval(W, h, BG, px.sprites())
        self.y = 10

    # ---------------------------------------------------------------- temel
    def tw(self, s: str, sc: int) -> int:
        return px.text_width(px.font_text(s)) * sc

    def text(self, x: int, y: int, s: str, col: str = TXT, sc: int = 2, right: bool = False, center: bool = False):
        w = self.tw(s, sc)
        if right:
            x = x - w
        elif center:
            x = x - w // 2
        self.tv.text(x, y, s, col, None, sc)
        return w

    def fit(self, s: str, maxw: int, sc: int) -> str:
        s = str(s)
        while s and self.tw(s, sc) > maxw:
            s = s[:-2].rstrip(" ·") + "…"
        return s

    def panel(self, h: int, title: str, right: str | None = None, right_col: str = MUTED) -> int:
        y0 = self.y
        self.tv.rect(8, y0, W - 16, h, PANEL, LINE)
        self.tv.rect(8, y0, W - 16, 20, PANEL2)
        self.tv.rect(9, y0 + 20, W - 18, 1, LINE)
        self.text(16, y0 + 3, title, GOLD, 2)
        if right:
            self.text(W - 16, y0 + 3, right, right_col, 2, right=True)
        return y0 + 26

    def hline(self, y: int):
        self.tv.rect(16, y, W - 32, 1, LINE)

    def bar(self, x: int, y: int, h: int, col: str):
        self.tv.rect(x, y, 4, h, col)

    def end_panel(self, h: int):
        self.y += h + 8

    # ---------------------------------------------------------------- çizgi grafik (piksel)
    def cizgi(self, x: int, y: int, w: int, h: int, seri: list, cur: str = "$", etiket: bool = True):
        from PIL import ImageDraw
        pts = [(float(t), float(v)) for t, v in seri if v is not None]
        d = ImageDraw.Draw(self.tv.im)
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=PANEL2, outline=LINE)
        if len(pts) < 2:
            self.text(x + 8, y + h // 2 - 7, "HENÜZ VERİ YOK", MUTED, 2)
            return
        pts.sort()
        t0, t1 = pts[0][0], pts[-1][0]
        vals = [v for _, v in pts]
        lo, hi = min(vals), max(vals)
        if hi - lo < 1e-9:
            lo, hi = lo - 1, hi + 1
        pad = (hi - lo) * 0.1
        lo, hi = lo - pad, hi + pad
        ix, iy, iw, ih = x + 2, y + 2, w - 4, h - 4

        def X(t):
            return ix + int((t - t0) / max(1e-9, (t1 - t0)) * (iw - 1))

        def Y(v):
            return iy + int((hi - v) / (hi - lo) * (ih - 1))

        for gy in range(iy, iy + ih, max(6, ih // 4)):
            for gx in range(ix, ix + iw, 4):
                d.point((gx, gy), fill=LINE)
        t = time.mktime(time.localtime(t0)[:3] + (0, 0, 0) + time.localtime(t0)[6:]) + 86400
        days = []
        while t < t1:
            days.append(t)
            for gy in range(iy, iy + ih, 3):
                d.point((X(t), gy), fill=LINE)
            t += 86400
        yb = Y(pts[0][1])
        for gx in range(ix, ix + iw, 5):
            d.line((gx, yb, gx + 1, yb), fill=MUTED)
        col = UP if pts[-1][1] >= pts[0][1] else DOWN
        poly = [(X(t), Y(v)) for t, v in pts]
        d.polygon(poly + [(poly[-1][0], iy + ih - 1), (poly[0][0], iy + ih - 1)], fill=px.mix(col, PANEL2, 0.72))
        d.line(poly, fill=col, width=1)
        ex, ey = poly[-1]
        d.rectangle((ex - 1, ey - 1, ex + 1, ey + 1), fill=TXT)
        if etiket:
            self.text(ix + 2, iy + 2, money(max(vals), cur, False), MUTED, 1)
            self.text(ix + 2, iy + ih - 9, money(min(vals), cur, False), MUTED, 1)
            self.text(ix + iw - 2, iy + 2, money(pts[-1][1], cur, False), col, 1, right=True)
            for t in days:
                if 56 <= X(t) - ix <= iw - 30:
                    self.text(X(t), iy + ih - 9, time.strftime("%d.%m", time.localtime(t)), MUTED, 1, center=True)

    def png(self, scale: int = 2) -> bytes:
        from PIL import Image
        im = self.tv.im.crop((0, 0, W, self.y + 4))
        if scale != 1:
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        buf = io.BytesIO()
        im.convert("RGB").save(buf, format="PNG", optimize=False)
        return buf.getvalue()


# ---------------------------------------------------------------- DURUM
def durum_png(k: dict, opens: list[dict], closed: list[dict], lab2: dict | None = None, lab2_open: list | None = None,
              lab2_closed: list | None = None, lab2_seri: list | None = None, now: float | None = None) -> bytes:
    now = now or time.time()
    p = Pano()
    fx = float(k.get("sol_usd") or 0)
    cur = "$" if fx > 0 else "SOL"
    mul = fx if fx > 0 else 1.0
    M = lambda v, s=True: money(float(v or 0) * mul, cur, s)  # noqa: E731
    # başlık
    p.text(10, p.y, "ETRE", GOLD, 3)
    p.text(10 + p.tw("ETRE", 3) + 10, p.y + 7, "DURUM", MUTED, 2)
    p.text(W - 10, p.y + 7, time.strftime("%d.%m %H:%M", time.localtime(now)), MUTED, 2, right=True)
    p.y += 30
    # kasa
    y0 = p.panel(150, "KASA", "GERÇEK PARA" if k.get("real") else "SİMÜLASYON", GOLD if k.get("real") else BLUE)
    p.text(16, y0 + 2, M(k.get("nav"), False), TXT, 4)
    pp = float(k.get("profit_pct") or 0)
    p.text(W - 16, y0 + 2, pct(pp, 1), tone(pp), 3, right=True)
    p.text(16, y0 + 34, (f"{num(k.get('nav') or 0, 4)} SOL" if fx > 0 else "") + ("  ·  DURDURULDU" if k.get("paused") else ""), MUTED, 2)
    p.text(W - 16, y0 + 34, "BAŞLANGIÇTAN", MUTED, 2, right=True)
    p.hline(y0 + 54)
    cols = [("NAKİT", M(k.get("cash"), False), TXT), ("AÇIK " + str(int(k.get("open_n") or 0)), M(k.get("open_value"), False), TXT),
            ("GERÇEKLEŞMEMİŞ", M(k.get("open_pnl")), tone(float(k.get("open_pnl") or 0))), ("GERÇEKLEŞEN", M(k.get("closed_pnl")), tone(float(k.get("closed_pnl") or 0)))]
    cw = (W - 32) // 4
    for i, (lab, val, col) in enumerate(cols):
        x = 16 + i * cw
        p.text(x, y0 + 62, p.fit(lab, cw - 6, 1), MUTED, 1)
        p.text(x, y0 + 72, p.fit(val, cw - 6, 2), col, 2)
    p.hline(y0 + 94)
    tiles = [("BUGÜN", pct(k.get("day_pct") or 0), tone(float(k.get("day_pct") or 0))), ("HAFTA", pct(k.get("week_pct") or 0), tone(float(k.get("week_pct") or 0))),
             ("ZİRVEDEN", f"−{num(k.get('dd_pct') or 0, 1)}%", DOWN if (k.get("dd_pct") or 0) > 0.05 else MUTED), ("TUTAR", M(k.get("size"), False), TXT)]
    for i, (lab, val, col) in enumerate(tiles):
        x = 16 + i * cw
        p.text(x, y0 + 102, lab, MUTED, 1)
        p.text(x, y0 + 112, p.fit(val, cw - 6, 2), col, 2)
    p.end_panel(150)
    # grafik
    seri = k.get("nav_seri") or []
    if seri:
        gun = (seri[-1][0] - seri[0][0]) / 86400
        y0 = p.panel(118, "KASA DEĞERİ", f"SON {gun:.0f} GÜN" if gun >= 1.5 else f"SON {gun * 24:.0f} SAAT")
        p.cizgi(16, y0, W - 32, 86, seri, k.get("nav_seri_cur") or "$")
        p.end_panel(118)
    # açık işlemler
    rows = list(opens)[:8]
    h = 30 + max(1, len(rows)) * 20
    op = sum(float(o.get("pnl_sol") or 0) for o in rows)
    y0 = p.panel(h, f"AÇIK İŞLEMLER · {len(opens)}", M(op) if rows else None, tone(op))
    if not rows:
        p.text(16, y0 + 2, "AÇIK İŞLEM YOK", MUTED, 2)
    for i, r in enumerate(rows):
        y = y0 + i * 20
        v = float(r.get("pct") or 0)
        p.bar(16, y + 1, 14, tone(v))
        p.text(26, y + 1, p.fit(str(r.get("sym") or "?"), 120, 2), TXT, 2)
        p.text(152, y + 1, p.fit(f"{kisa(r.get('trader'))} · {_dur(r.get('age_s'))}", 200, 2), MUTED, 2)
        p.text(W - 16, y + 1, f"{pct(v, 0)}  {M(r.get('pnl_sol'))}", tone(v), 2, right=True)
    p.end_panel(h)
    # son kapananlar
    rows = list(closed)[:6]
    n = len(closed)
    cp = sum(float(c.get("pnl_sol") or 0) for c in closed)
    wins = sum(1 for c in closed if float(c.get("pnl_sol") or 0) > 0)
    h = 30 + max(1, len(rows)) * 32
    y0 = p.panel(h, f"SON KAPANANLAR · {n}", f"{wins}K/{n - wins}Z · {M(cp)}" if n else None, tone(cp))
    if not rows:
        p.text(16, y0 + 2, "SON 24 SAATTE KAPANAN YOK", MUTED, 2)
    for i, r in enumerate(rows):
        y = y0 + i * 32
        v = float(r.get("pct") or 0)
        p.bar(16, y + 1, 26, tone(v))
        p.text(26, y, p.fit(str(r.get("sym") or "?"), 200, 2), TXT, 2)
        p.text(W - 16, y, f"{pct(v, 0)}  {M(r.get('pnl_sol'))}", tone(v), 2, right=True)
        when = time.strftime("%H:%M", time.localtime(float(r["closed"]))) if r.get("closed") else ""
        p.text(26, y + 16, p.fit(f"{kisa(r.get('trader'))} · {when} · {_dur(r.get('dur_s'))} · {r.get('reason') or ''}", W - 60, 1), MUTED, 1)
    p.end_panel(h)
    # kaldıraç (sim)
    if lab2 is not None:
        l2 = lab2
        hz = l2.get("hazirlik") or []
        lo = list(lab2_open or [])[:5]
        seri2 = lab2_seri or []
        h = 76 + (76 if len(seri2) >= 2 else 0) + (max(0, len(lo)) * 20 if lo else 20)
        pnl = float(l2.get("pnl") or 0)
        y0 = p.panel(h, "KALDIRAÇ · HYPERLIQUID", "SİM", BLUE)
        p.text(16, y0 + 2, money(l2.get("equity") or 0, "$", False), TXT, 4)
        p.text(W - 16, y0 + 2, pct(l2.get("pnl_pct") or 0, 1), tone(pnl), 3, right=True)
        p.text(16, y0 + 34, p.fit(f"NAKİT {money(l2.get('cash') or 0, '$', False)} · AÇIK {l2.get('n_open', 0)} · KAPANAN {l2.get('closed_n', 0)} · KADRO {l2.get('roster', 0)} · "
                                  f"HAZIRLIK {sum(1 for x in hz if x.get('ok'))}/{len(hz)}", W - 32, 1), MUTED, 1)
        yy = y0 + 46
        if len(seri2) >= 2:
            p.cizgi(16, yy, W - 32, 68, seri2, "$")
            yy += 76
        if lo:
            for i, r in enumerate(lo):
                y = yy + i * 20
                v = float(r.get("pnl") or 0)
                p.bar(16, y + 1, 14, tone(v))
                p.text(26, y + 1, p.fit(f"{r.get('coin')} {str(r.get('side') or '').upper()} {float(r.get('lev') or 0):g}X", 180, 2), TXT, 2)
                p.text(212, y + 1, p.fit(kisa(r.get("name"), 9), 120, 2), MUTED, 2)
                p.text(W - 16, y + 1, f"{pct(r.get('pct') or 0, 0)}  {money(v, '$')}", tone(v), 2, right=True)
        else:
            p.text(16, yy + 2, "AÇIK SİM İŞLEM YOK", MUTED, 2)
        p.end_panel(h)
    p.text(W // 2, p.y, "ETRE TRADING-BOT OFFICE · AUTOMATED", MUTED, 1, center=True)
    p.y += 10
    return p.png(2)


def _dur(s) -> str:
    s = float(s or 0)
    return f"{s / 60:.0f} DK" if s < 3600 else f"{s / 3600:.1f} SA".replace(".", ",") if s < 172800 else f"{s / 86400:.1f} GÜN".replace(".", ",")
