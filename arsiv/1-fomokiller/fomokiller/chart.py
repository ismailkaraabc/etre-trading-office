"""Telegram / panel kasa görseli (11 Ekim 2026, editoryal tasarım dili): kasanın başlangıçtan beri durumu tek resimde.
Telefon için dikey 1440x1800 px (4:5; Telegram 1024x1280'e küçültür, telefonda ~400 px genişlikte görünür): az ama iri
bilgi, en küçük yazı 12 pt (telefonda ~9 px), değerler 26 pt ve üstü. Beyaz zemin, lacivert ana renk, az altın vurgu,
ince gri çizgiler, koyu ayraç. Rakamlar eş aralıklı yazı tipinde. Yeşil–altın–kırmızı yalnız veri (kâr/zarar, durum)
için. matplotlib Agg (ekransız), nesne API'si (iş parçacığında güvenli). Veri hazırlığı app.kasa_image_data'da; burası
sadece çizer. Emoji, gradyan yok.
Yazı tipleri: IBM Plex Sans/Mono, Newsreader, Bricolage Grotesque fomokiller/fonts/*.ttf'de varsa kullanılır; yoksa
Windows karşılıkları (Segoe UI, Consolas, Georgia; logo Segoe UI 900)."""
from __future__ import annotations

import io
import time
from datetime import datetime
from pathlib import Path

# zemin / yüzey / çizgi
PAGE, SURF, SURF2, LINE, NAVY_L = "#ffffff", "#f5f8fa", "#eaeff4", "#dde3e9", "#e6eff6"
# mürekkep
INK, INK2, INK3 = "#10161d", "#4a5766", "#5c6875"
NAVY, GOLD = "#17324f", "#a8741a"
# veri renkleri (yalnız kâr/zarar ve durum)
GOOD, MID, BAD = "#14624a", "#7a5310", "#a12a20"
GOOD_BG, MID_BG, BAD_BG = "#e3f0ea", "#fbf0dc", "#fae6e4"
W, H, DPI = 7.2, 9.0, 200           # 1440 x 1800 px (dikey, telefon)
FONT_DIR = Path(__file__).with_name("fonts")
_FONTS: dict | None = None


def _fonts() -> dict:
    """Aile adları (yalnız kurulu olanlar; olmayan ad matplotlib'de 'findfont' uyarısı üretir)."""
    global _FONTS
    if _FONTS is not None:
        return _FONTS
    from matplotlib import font_manager as fm
    if FONT_DIR.is_dir():
        for f in sorted(FONT_DIR.glob("*.[ot]tf")):
            try:
                fm.fontManager.addfont(str(f))
            except Exception:  # noqa: BLE001
                pass
    have = {f.name for f in fm.fontManager.ttflist}

    def pick(*names):
        return [n for n in names if n in have][:1] or ["DejaVu Sans"]
    _FONTS = {"sans": pick("IBM Plex Sans", "Segoe UI", "DejaVu Sans"),
              "mono": pick("IBM Plex Mono", "Consolas", "DejaVu Sans Mono"),
              "serif": pick("Newsreader", "Georgia", "DejaVu Serif"),
              "logo": pick("Bricolage Grotesque", "Segoe UI", "DejaVu Sans")}
    return _FONTS


def _num(v: float, digits: int) -> str:
    """Türkçe sayı: binlik nokta, ondalık virgül (1.234,56)."""
    return f"{v:,.{digits}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _fmt_money(v: float, cur: str = "$", sign: bool = True) -> str:
    """$ (varsayılan) ya da SOL (fiyat bilinmiyorsa)."""
    pre = ("+" if v >= 0 else "−") if sign else ("−" if v < 0 else "")
    if cur != "$":
        return f"{pre}{_num(abs(v), 4)} SOL"
    return pre + "$" + _num(abs(v), 2 if abs(v) < 1000 else 0)


def _fmt_pct(v: float, digits: int = 1) -> str:
    return f"{'+' if v >= 0 else '−'}{_num(abs(v), digits)}%"


def _ago(ts: float, now: float) -> str:
    d = max(0.0, now - ts)
    if d < 3600:
        return f"{d / 60:.0f} dk"
    if d < 2 * 86400:
        return f"{_num(d / 3600, 1)} saat"
    return f"{_num(d / 86400, 1)} gün"


def _upper(s: str) -> str:
    """Türkçe büyük harf (i → İ, ı → I)."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def _tone(v: float) -> str:
    return GOOD if v > 0 else BAD if v < 0 else INK


def kasa_png(data: dict) -> bytes:
    """data: mode ('live'|'sim'), now, started, sol_usd, nav, nav_sol, profit, profit_pct, invested, withdrawn, dd_pct,
    day_pct, week_pct, curve [[ts, pct]...], daily [(label, usd)...], trades {n, win, pnl_usd, best, worst},
    open [(sym, pct)], size_usd, cur, limits {day, week, dd_half} (%). Döner: PNG (1440x1800). open / size_usd / best / worst telefonda okunmadığı için
    çizilmez (panelde ve /kasa metninde var)."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    from matplotlib import dates as mdates, patches as mpatches, ticker as mticker
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
    from matplotlib.transforms import Affine2D

    F = _fonts()
    MW = 500 if F["mono"][0] == "IBM Plex Mono" else "normal"     # Consolas: yalnız normal/kalın
    LW = 800 if F["logo"][0] == "Bricolage Grotesque" else 900
    now = float(data.get("now") or time.time())
    live = data.get("mode") == "live"
    cur = data.get("cur") or "$"
    M = lambda v, sign=True: _fmt_money(float(v or 0), cur, sign)  # noqa: E731
    fig = Figure(figsize=(W, H), dpi=DPI, facecolor=PAGE)
    canvas = FigureCanvasAgg(fig)
    inv_t = fig.transFigure.inverted()

    def text(x, y, s, size, color=INK, weight="normal", ha="left", va="center", font="sans", **kw):
        return fig.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, fontfamily=F[font],
                        parse_math=False, **kw)   # "$" iki kez geçince mathtext olmasın

    def box(t):
        return t.get_window_extent(canvas.get_renderer()).transformed(inv_t)

    def eyebrow(x, y, s, color=INK3, ha="left", size=12):
        return text(x, y, _upper(s), size, color, ha=ha, font="mono")

    def hline(y, x0, x1, color=LINE, lw=1.6):
        fig.lines.append(Line2D([x0, x1], [y, y], transform=fig.transFigure, color=color, linewidth=lw,
                                solid_capstyle="butt"))

    def vline(x, y0, y1, color=LINE, lw=1.6):
        fig.lines.append(Line2D([x, x], [y0, y1], transform=fig.transFigure, color=color, linewidth=lw,
                                solid_capstyle="butt"))

    def style_ax(ax):
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(colors=INK2, labelsize=12, length=0, pad=8)

    def mono_ticks(ax):
        for lab in ax.get_xticklabels() + ax.get_yticklabels():
            lab.set_fontfamily(F["mono"])

    LM, RM = 0.06, 0.94            # sol / sağ kenar

    # ---------------------------------------------------------------- başlık: kelime işareti + kubbe, tarih
    wm = text(LM, 0.952, "fomokiller", 24, NAVY, LW, va="baseline", font="logo")
    dome_r = 0.0125                # yarıçap (figür genişliği cinsinden); dikeyde en/boy oranıyla düzeltilir
    cx = box(wm).x1 + 0.003 + dome_r
    fig.patches.append(mpatches.Wedge((0, 0), 1, 0, 180, facecolor=GOLD, edgecolor="none",
                                      transform=Affine2D().scale(dome_r, dome_r * W / H).translate(cx, 0.952)
                                      + fig.transFigure))
    text(RM, 0.958, datetime.fromtimestamp(now).strftime("%d.%m  %H:%M"), 14, INK2, ha="right", font="mono")
    hline(0.928, LM, RM, INK, 3.2)

    # ---------------------------------------------------------------- kasa değeri
    eyebrow(LM, 0.897, "kasa  ·  " + ("gerçek para" if live else "simülasyon"), GOLD, size=13)
    text(LM - 0.006, 0.845, M(data.get("nav"), False), 46, INK, MW, font="mono")
    nav_sol = float(data.get("nav_sol") or 0)
    started = data.get("started")
    sub = f"{_num(nav_sol, 3)} SOL" if cur == "$" else "SOL fiyatı alınamadı"
    sub += f"  ·  başlangıç {_ago(started, now)} önce" if started else "  ·  kasa henüz başlamadı"
    text(LM, 0.793, sub, 14, INK2, font="mono")

    # ---------------------------------------------------------------- başlangıçtan beri kâr/zarar
    profit = float(data.get("profit") or 0)
    pct = float(data.get("profit_pct") or 0)
    col = _tone(profit)
    hline(0.765, LM, RM)
    eyebrow(LM, 0.738, "başlangıçtan beri kâr / zarar")
    pv = text(LM - 0.004, 0.697, M(profit), 32, col, MW, font="mono")
    t = text(box(pv).x1 + 0.04, 0.697, _fmt_pct(pct), 17, col, "bold", font="mono")
    tb = box(t)
    fig.patches.append(mpatches.FancyBboxPatch(
        (tb.x0 - 0.014, tb.y0 - 0.007), tb.width + 0.028, tb.height + 0.014, boxstyle="round,pad=0,rounding_size=0.008",
        transform=fig.transFigure, facecolor=GOOD_BG if profit > 0 else BAD_BG if profit < 0 else SURF,
        edgecolor="none", zorder=-1))
    inv = f"yatırılan {M(data.get('invested'), False)}"
    if float(data.get("withdrawn") or 0) > 0:
        inv += f"  ·  çekilen {M(data.get('withdrawn'), False)}"
    text(LM, 0.655, inv, 14, INK2)
    hline(0.632, LM, RM)

    # ---------------------------------------------------------------- 2 x 2 kutu
    tr = data.get("trades") or {}
    dd = float(data.get("dd_pct") or 0)
    day, week = float(data.get("day_pct") or 0), float(data.get("week_pct") or 0)
    n = int(tr.get("n") or 0)
    lims = data.get("limits") or {}
    lim = lambda v, d: "limit yok" if float(v if v is not None else d) >= 100 else f"limit −{_num(float(v if v is not None else d), 0)}%"  # noqa: E731
    tiles = [
        ("bugün", _fmt_pct(day), lim(lims.get("day"), 10), _tone(day)),
        ("bu hafta", _fmt_pct(week), lim(lims.get("week"), 20), _tone(week)),
        ("zirveden düşüş", f"−{_num(dd, 1)}%" if dd > 0.05 else "0,0%",
         f"−{_num(float(lims.get('dd_half') or 15), 0)}%'te tutar yarıya",
         BAD if dd >= 15 else MID if dd >= 5 else INK),
        ("kapanan işlem", f"{n}", f"%{tr.get('win', 0) * 100:.0f} kârlı  ·  {M(tr.get('pnl_usd'))}" if n else "henüz yok",
         INK),
    ]
    mid = (LM + RM) / 2
    for i, (lab, val, sub2, c) in enumerate(tiles):
        top = 0.632 if i < 2 else 0.522
        x0 = LM if i % 2 == 0 else mid + 0.035
        eyebrow(x0, top - 0.026, lab)
        text(x0 - 0.003, top - 0.060, val, 26, c, MW, font="mono")
        text(x0, top - 0.092, sub2, 12.5, INK3)
    vline(mid, 0.422, 0.622)
    hline(0.522, LM, RM)
    hline(0.412, LM, RM)

    # ---------------------------------------------------------------- eğri: başlangıca göre %
    eyebrow(LM, 0.385, "kasa eğrisi  ·  başlangıca göre %")
    ax = fig.add_axes([LM + 0.13, 0.215, RM - LM - 0.13, 0.15], facecolor=PAGE)
    style_ax(ax)
    ax.grid(True, axis="y", color=SURF2, linewidth=1.4)
    ax.grid(False, axis="x")
    ax.set_axisbelow(True)
    curve = [(float(t), float(v)) for t, v in (data.get("curve") or []) if t]
    if len(curve) >= 2:
        xs = [datetime.fromtimestamp(t) for t, _ in curve]
        ys = [v for _, v in curve]
        ax.axhline(0, color=INK3, linewidth=1.4, zorder=1)
        ax.fill_between(xs, ys, 0, color=NAVY_L, linewidth=0, zorder=2)
        ax.plot(xs, ys, color=NAVY, linewidth=3.0, zorder=3, solid_joinstyle="round")
        ax.plot([xs[-1]], [ys[-1]], "o", color=NAVY, markersize=10, markeredgecolor=PAGE, markeredgewidth=2.4,
                zorder=4)
        span = curve[-1][0] - curve[0][0]
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M" if span < 36 * 3600 else "%d.%m"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=4))
        lo, hi = min(ys), max(ys)
        pad = max(0.5, (hi - lo) * 0.15)
        ax.set_ylim(min(lo, 0) - pad, max(hi, 0) + pad)
        ax.set_xlim(xs[0], xs[-1] + (xs[-1] - xs[0]) * 0.03)
        span_y = (max(hi, 0) + pad) - (min(lo, 0) - pad)
        ax.yaxis.set_major_locator(mticker.MaxNLocator(nbins=3))

        def yfmt(v, _):
            d = 1 if span_y < 6 else 0
            return "0%" if round(v, d) == 0 else _fmt_pct(v, d)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(yfmt))
        mono_ticks(ax)
    else:
        ax.set_position([LM, 0.215, RM - LM, 0.15])
        ax.text(0.5, 0.5, "eğri için henüz kayıt yok", color=INK3, ha="center", va="center", transform=ax.transAxes,
                fontsize=14, fontfamily=F["sans"])
        ax.set_xticks([])
        ax.set_yticks([])
    hline(0.165, LM, RM)

    # ---------------------------------------------------------------- günlük gerçekleşen kâr (son 7 gün)
    eyebrow(LM, 0.14, "günlük kâr / zarar  ·  kapanan işlemler")
    ax2 = fig.add_axes([LM, 0.035, RM - LM, 0.083], facecolor=PAGE)
    style_ax(ax2)
    ax2.tick_params(pad=6)
    daily = list(data.get("daily") or [])[-7:]
    if daily:
        labels = [d for d, _ in daily]
        vals = [float(v) for _, v in daily]
        m = max(abs(v) for v in vals) or 1.0
        top = m * 1.9 if max(vals) > 0 else m * 0.35
        bot = -m * 1.9 if min(vals) < 0 else -m * 0.35
        ax2.set_ylim(bot, top)
        ax2.set_xlim(-0.6, max(len(vals), 7) - 0.4)
        ax2.axhline(0, color=INK3, linewidth=1.4, zorder=1)
        bw = 0.5
        for i, v in enumerate(vals):
            if v:
                ax2.add_patch(mpatches.Rectangle((i - bw / 2, min(0.0, v)), bw, abs(v), facecolor=_tone(v),
                                                 edgecolor="none", zorder=2))
            lab = M(round(v)) if cur == "$" and abs(v) >= 100 else M(v)
            ax2.text(i, v + (top - bot) * (0.05 if v >= 0 else -0.05), lab, color=_tone(v), fontsize=12,
                     ha="center", va="bottom" if v >= 0 else "top", fontfamily=F["mono"], parse_math=False, zorder=3)
        ax2.set_xticks(range(len(vals)))
        ax2.set_xticklabels(labels)
        ax2.set_yticks([])
        mono_ticks(ax2)
    else:
        ax2.text(0.5, 0.5, "kapanan işlem yok", color=INK3, ha="center", va="center", transform=ax2.transAxes,
                 fontsize=14, fontfamily=F["sans"])
        ax2.set_xticks([])
        ax2.set_yticks([])

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=PAGE, dpi=DPI)
    return buf.getvalue()


def _clean_sym(s) -> str:
    """Token adı: yazdırılamayan / yazı tipinde olmayan karakterler (ör. '\ufffd') atılır, 10 karakter."""
    out = "".join(ch for ch in str(s or "?") if ch.isprintable() and ch != "�" and ord(ch) < 0x2000).strip()
    return (out or "?")[:10]


def since_label(ts) -> str:
    """Son kasa sıfırlaması etiketi (Türkçe ek derdi olmasın diye parantezli)."""
    return f"sıfırlama ({datetime.fromtimestamp(float(ts)).strftime('%d.%m %H:%M')}) sonrası" if ts else "başından beri"


def legs_text(r: dict, M) -> str:
    """Kısmi satışlı işlemin dökümü (13 Ekim 2026): her satış ne kadar (ilk token miktarının %'si) ve cüzdana ne
    geldi; açıksa ne kadarı hâlâ tokende. r: legs [{kind, mult, share, money, reason}], rest, cost. M: para biçimi."""
    legs = list(r.get("legs") or [])
    parts = []
    for g in legs:
        sh = f" %{g['share']:.0f}" if g.get("share") is not None else ""
        k = g.get("kind")
        if k == "tp":
            lab = f"{float(g.get('mult') or 0):g}".replace(".", ",") + "x kâr satışı" + sh
        elif k == "initial":
            lab = "ana para satışı" + sh
        elif k == "partial":
            lab = "trader kısmen sattı, biz de" + sh
        elif k == "sum":
            lab = "kısmi satışlardan"
        else:
            why = str(g.get("reason") or "")
            why = ({"I": "ı", "İ": "i"}.get(why[:1], why[:1].lower()) + why[1:]) if why else ""
            lab = "kalan" + sh + (f" ({why})" if why else "")
        parts.append(f"{lab} → {M(g.get('money'), False)}")
    got = sum(float(g.get("money") or 0) for g in legs)
    cost = f" (yatırılan {M(r['cost'], False)})" if r.get("cost") else ""
    if r.get("rest") is not None or r.get("age_s") is not None:      # açık pozisyon
        if len(parts) == 1:
            parts[0] += f" cüzdana geldi{cost}"
        else:
            parts.append(f"cüzdana toplam {M(got, False)}{cost}")
        if r.get("rest") is not None:
            parts.append(f"%{r['rest']:.0f} hâlâ tokende")
    elif r.get("back") is not None:     # kapalı: dönen = satışlar + hesap kirası iadesi − ücretler (= maliyet + kâr)
        parts.append(f"toplam dönen {M(r['back'], False)} (kira iadesi dahil)"
                     + (f"  ·  yatırılan {M(r['cost'], False)}" if r.get("cost") else ""))
    else:
        parts.append(f"toplam {M(got, False)}{cost}")
    return "  ·  ".join(parts)


def islemler_png(data: dict) -> bytes:
    """/islemler görseli (12 Ekim 2026). Her işlem tek satır: ad + trader/süre, sıfır çizgisinden yeşil (kâr) ya da
    kırmızı (zarar) çubuk (±%100'de kırpılır, değer yine yazılır), sağda iri yüzde + $. Dikey 1440x1800, kasa_png ile
    aynı dil. data: mode, now, cur, since, open [{sym, trader, age_s, pct, pnl, legs, rest, cost}], closed [{sym,
    trader, dur_s, pct, pnl, reason, legs, cost}], open_pnl, closed_n/closed_wins/closed_pnl (son sıfırlamadan beri
    hepsi). Kısmi satış yapılmış işlemin altında tam genişlik döküm satırı (legs_text). Satır sayısı app'te sınırlanır."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    from matplotlib import patches as mpatches
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
    from matplotlib.transforms import Affine2D

    F = _fonts()
    MW = 500 if F["mono"][0] == "IBM Plex Mono" else "normal"
    LW = 800 if F["logo"][0] == "Bricolage Grotesque" else 900
    now = float(data.get("now") or time.time())
    live = data.get("mode") == "live"
    cur = data.get("cur") or "$"
    M = lambda v, sign=True: _fmt_money(float(v or 0), cur, sign)  # noqa: E731
    fig = Figure(figsize=(W, H), dpi=DPI, facecolor=PAGE)
    canvas = FigureCanvasAgg(fig)
    inv_t = fig.transFigure.inverted()

    def text(x, y, s, size, color=INK, weight="normal", ha="left", va="center", font="sans", **kw):
        return fig.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, fontfamily=F[font],
                        parse_math=False, **kw)

    def box(t):
        return t.get_window_extent(canvas.get_renderer()).transformed(inv_t)

    def eyebrow(x, y, s, color=INK3, ha="left", size=12):
        return text(x, y, _upper(s), size, color, ha=ha, font="mono")

    def hline(y, x0, x1, color=LINE, lw=1.6):
        fig.lines.append(Line2D([x0, x1], [y, y], transform=fig.transFigure, color=color, linewidth=lw,
                                solid_capstyle="butt"))

    def rect(x, y, w, h, color):
        fig.patches.append(mpatches.Rectangle((x, y), w, h, transform=fig.transFigure, facecolor=color,
                                              edgecolor="none", zorder=-1))

    def dur(sec):
        sec = max(0.0, float(sec or 0))
        if sec < 3600:
            return f"{sec / 60:.0f} dk"
        if sec < 2 * 86400:
            return f"{_num(sec / 3600, 1)} sa"
        return f"{_num(sec / 86400, 1)} gün"

    LM, RM = 0.06, 0.94

    # ---------------------------------------------------------------- başlık
    wm = text(LM, 0.952, "fomokiller", 24, NAVY, LW, va="baseline", font="logo")
    dome_r = 0.0125
    cx = box(wm).x1 + 0.003 + dome_r
    fig.patches.append(mpatches.Wedge((0, 0), 1, 0, 180, facecolor=GOLD, edgecolor="none",
                                      transform=Affine2D().scale(dome_r, dome_r * W / H).translate(cx, 0.952)
                                      + fig.transFigure))
    text(RM, 0.958, datetime.fromtimestamp(now).strftime("%d.%m  %H:%M"), 14, INK2, ha="right", font="mono")
    hline(0.928, LM, RM, INK, 3.2)

    # ---------------------------------------------------------------- özet: açık / son kapanan
    opens, closed = list(data.get("open") or []), list(data.get("closed") or [])
    eyebrow(LM, 0.897, "işlemler  ·  " + ("gerçek para" if live else "simülasyon"), GOLD, size=13)
    if data.get("since"):
        eyebrow(RM, 0.897, since_label(data.get("since")), INK3, ha="right", size=12)
    mid = (LM + RM) / 2
    op = float(data.get("open_pnl") or 0)
    cp = float(data.get("closed_pnl") or 0)
    nc = int(data.get("closed_n", len(closed)) or 0)
    nw = int(data.get("closed_wins", sum(1 for c in closed if (c.get("pct") or 0) > 0)) or 0)
    tiles = [(LM, f"açık  ·  {len(opens)}", M(op) if opens else "—", _tone(op) if opens else INK3,
              (f"{sum(1 for o in opens if (o.get('pct') or 0) > 0)} kârda  ·  "
               f"{sum(1 for o in opens if (o.get('pct') or 0) < 0)} zararda") if opens else "açık pozisyon yok"),
             (mid + 0.035, f"kapanan  ·  {nc}", M(cp) if nc else "—", _tone(cp) if nc else INK3,
              f"{nw} kâr  ·  {nc - nw} zarar" if nc else "henüz yok")]
    for x0, lab, val, c, sub in tiles:
        eyebrow(x0, 0.862, lab)
        text(x0 - 0.003, 0.826, val, 26, c, MW, font="mono")
        text(x0, 0.792, sub, 12.5, INK3)
    fig.lines.append(Line2D([mid, mid], [0.776, 0.880], transform=fig.transFigure, color=LINE, linewidth=1.6))
    hline(0.768, LM, RM, INK, 2.2)

    # ---------------------------------------------------------------- satırlar
    LEG, LEG_PT = 0.5, 11.5          # kısmi satış döküm satırı: satır yüksekliğinin payı, yazı boyu

    def wrap(s):
        """Dökümü tam genişliğe sığan satırlara böler (en çok 3; "  ·  " sınırlarından), kırpmaz."""
        t = text(LM, 0.5, "", LEG_PT, alpha=0)
        out, cur = [], ""
        for part in s.split("  ·  "):
            cand = f"{cur}  ·  {part}" if cur else part
            t.set_text(cand)
            if cur and box(t).x1 > RM:
                out.append(cur)
                cur = part
            else:
                cur = cand
        out.append(cur)
        t.remove()
        if len(out) > 3:
            out = out[:2] + ["  ·  ".join(out[2:])]
        return out

    for r in opens + closed:
        r["_lines"] = wrap(legs_text(r, M)) if r.get("legs") else []
    sec_h = 0.048

    def fit():
        n = len(opens) + len(closed) + LEG * sum(len(r["_lines"]) for r in opens + closed)
        avail = 0.768 - 0.030 - sec_h * ((1 if opens or not closed else 0) + (1 if closed else 0))
        return min(0.062, avail / max(1, n))

    rh = fit()
    while rh < 0.05 and len(closed) > 3:   # sıkışmasın: en eski kapananlar listeden düşer (özet sayıları hepsini sayar)
        closed.pop()
        rh = fit()
    BX0, BX1 = 0.520, 0.760          # çubuk alanı
    ZX = (BX0 + BX1) / 2             # sıfır çizgisi
    SCALE = 100.0                    # ±%100 = yarım genişlik
    big = 15 if rh >= 0.045 else 14

    def row(y_top, sym, sub, pct, money, r):
        """Satır çizer, kullandığı yüksekliği döner (döküm satırı varsa rh × (1 + LEG))."""
        yc = y_top - rh / 2
        col = _tone(pct)
        text(LM, yc + rh * 0.21, _clean_sym(sym), big, INK, "bold")
        st = text(LM, yc - rh * 0.25, sub, 12, INK3)
        while sub and box(st).x1 > BX0 - 0.02:      # alt yazı çubuğa taşmasın
            sub = sub[:-2].rstrip(" ·") + "…"
            st.set_text(sub)
        hh = min(0.016, rh * 0.36)
        rect(BX0, yc - hh / 2, BX1 - BX0, hh, SURF)
        frac = max(-1.0, min(1.0, pct / SCALE))
        if abs(frac) > 0.002:
            w = (BX1 - ZX) * frac
            fig.patches.append(mpatches.Rectangle((ZX if w > 0 else ZX + w, yc - hh / 2), abs(w), hh,
                                                  transform=fig.transFigure, facecolor=col, edgecolor="none"))
            if abs(pct) > SCALE:     # kırpıldı: uçta küçük çentik
                xe = BX1 if w > 0 else BX0
                fig.lines.append(Line2D([xe, xe], [yc - hh, yc + hh], transform=fig.transFigure, color=col,
                                        linewidth=3))
        fig.lines.append(Line2D([ZX, ZX], [yc - hh * 0.95, yc + hh * 0.95], transform=fig.transFigure, color=INK3,
                                linewidth=1.4))
        text(RM, yc + rh * 0.19, _fmt_pct(pct, 0), big + 1, col, "bold", ha="right", font="mono")
        text(RM, yc - rh * 0.26, money, 12, INK2, ha="right", font="mono")
        h = rh
        for i, s in enumerate(r.get("_lines") or []):
            lt = text(LM, y_top - rh - rh * LEG * (i + 0.42), s, LEG_PT, GOOD if r.get("pct", 0) > 0 else INK2)
            while box(lt).x1 > RM and len(s) > 10:      # 2. satır da taşarsa (çok uzun döküm) son çare kırp
                s = s[:-2].rstrip(" ·") + "…"
                lt.set_text(s)
            h += rh * LEG
        hline(y_top - h, LM, RM)
        return h

    def section(y, lab, right=None):
        eyebrow(LM, y - sec_h * 0.55, lab, NAVY, size=12.5)
        if right:
            eyebrow(RM, y - sec_h * 0.55, right, INK3, ha="right", size=11.5)
        hline(y - sec_h, LM, RM, INK3, 1.4)
        return y - sec_h

    y = 0.768
    if opens or not closed:
        y = section(y, "açık pozisyonlar", "toplam (satılan dahil)")
        if not opens:
            text(LM, y - 0.03, "açık pozisyon yok", 14, INK3)
            y -= 0.06
        for o in opens:
            sub = "  ·  ".join(x for x in (str(o.get("trader") or "?")[:16], dur(o.get("age_s")), o.get("note")) if x)
            y -= row(y, o.get("sym"), sub, float(o.get("pct") or 0), M(o.get("pnl")), o)
    if closed:
        y = section(y, "son kapananlar", "sıfırlamadan sonra")
        for c in closed:
            sub = "  ·  ".join(x for x in (str(c.get("trader") or "?")[:16], dur(c.get("dur_s")),
                                           str(c.get("reason") or "")[:22]) if x)
            y -= row(y, c.get("sym"), sub, float(c.get("pct") or 0), M(c.get("pnl")), c)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=PAGE, dpi=DPI)
    return buf.getvalue()


def _legs_short(r: dict) -> str:
    """Kısmi satış özeti tek parça: "1,5x·3x kâr" / "kısmi"."""
    legs = list(r.get("legs") or [])
    tps = [f"{float(g.get('mult') or 0):g}".replace(".", ",") + "x" for g in legs if g.get("kind") == "tp"]
    out = ("·".join(tps) + " kâr") if tps else ""
    if any(g.get("kind") in ("partial", "sum") for g in legs):
        out = (out + " · " if out else "") + "kısmi"
    return out


COMBO_CLOSED = 10      # son kapanan işlem sayısı
COMBO_OPEN = 5         # gösterilen en çok açık pozisyon


def combo_png(data: dict) -> bytes:
    """14 Ekim 2026 (kullanıcı: "daha premium, daha estetik; son 10 işlem"): Telegram'ın tek görseli, altyazısız.
    1440 px genişlik, ~2000-2300 px yükseklik (Telegram küçültmez). Açık gri zemin üstünde kartlar: lacivert özet kartı
    (cüzdanda toplam, başlangıçtan beri kâr %, yatırılan, kâr $, bugün, bu hafta), kasa eğrisi kartı, açık pozisyonlar,
    son 10 kapanan işlem (her satır: token, trader · saat · süre · nasıl; sağda kâr $, altında % ve yatırılan → dönen).
    Tek yazı ailesi (Segoe UI: büyük rakamlar ince, değerler yarı kalın). Çizim piksel koordinatlı tek eksende.
    data: kasa_image_data alanları + open [{sym, trader, age_s, pct, pnl, cost, legs}] + open_pnl +
    today {n, wins, pnl, cost, back, hours, rows [{sym, trader, closed, dur_s, pct, pnl, cost, back, reason, legs}]}
    + blocked (yeni giriş yoksa kısa neden)."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    from matplotlib import dates as mdates, ticker as mticker
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.font_manager import fontManager
    from matplotlib.patches import FancyBboxPatch, Wedge

    fam = "Segoe UI" if any(f.name == "Segoe UI" for f in fontManager.ttflist) else _fonts()["sans"][0]
    now = float(data.get("now") or time.time())
    live = data.get("mode") == "live"
    cur = data.get("cur") or "$"
    M = lambda v, sign=True: _fmt_money(float(v or 0), cur, sign)  # noqa: E731
    opens = list(data.get("open") or [])
    td = data.get("today") or {}
    rows = list(td.get("rows") or [])[:COMBO_CLOSED]

    # renkler (editoryal dil: lacivert ana, az altın, veri renkleri yalnız kâr/zarar)
    BG, CARD, BORDER, SEP = "#f2f4f7", "#ffffff", "#e3e8ee", "#edf0f4"
    HERO, HERO_LINE, HERO_PILL, HERO_MUTED = "#132a43", "#284563", "#1f3b5a", "#9fb0c3"
    UP, DOWN = "#14624a", "#a12a20"
    UP_H, DOWN_H = "#7fd6b0", "#ff978b"          # lacivert zemin üstünde

    WPX, L, R = 1440, 56, 1384
    RH, HEAD = 74, 76
    n_open = min(len(opens), COMBO_OPEN)
    open_h = HEAD + max(1, n_open) * RH + (40 if len(opens) > COMBO_OPEN else 0) + 14
    closed_h = HEAD + max(1, len(rows)) * RH + 14
    Y_OPEN = 860
    Y_CLOSED = Y_OPEN + open_h + 28
    HPX = Y_CLOSED + closed_h + 48

    fig = Figure(figsize=(WPX / DPI, HPX / DPI), dpi=DPI, facecolor=BG)
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WPX)
    ax.set_ylim(HPX, 0)
    ax.axis("off")
    rend = canvas.get_renderer()
    inv = ax.transData.inverted()

    def T(x, y, s, size, color=INK, weight="normal", ha="left", va="center", **kw):
        return ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, fontfamily=fam,
                       parse_math=False, **kw)

    def ext(t):
        b = t.get_window_extent(rend)
        (x0, y1), (x1, y0) = inv.transform((b.x0, b.y0)), inv.transform((b.x1, b.y1))
        return x0, y0, x1, y1

    def card(x0, y0, x1, y1, fill=CARD, edge=BORDER, r=22, z=0):
        ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle=f"round,pad=0,rounding_size={r}",
                                    facecolor=fill, edgecolor=edge, linewidth=1.0 if edge != "none" else 0, zorder=z))

    def pill(t, fill, px=14, py=7, r=None):
        x0, y0, x1, y1 = ext(t)
        h = y1 - y0 + 2 * py
        card(x0 - px, y0 - py, x1 + px, y1 + py, fill, "none", r if r is not None else h / 2, z=t.get_zorder() - 0.5)

    def line(x0, y0, x1, y1, color=SEP, lw=1.2, z=1):
        ax.plot([x0, x1], [y0, y1], color=color, linewidth=lw, solid_capstyle="butt", zorder=z)

    def fit(t, x1, s):
        while s and ext(t)[2] > x1:
            s = s[:-2].rstrip(" ·") + "…"
            t.set_text(s)

    def dur(sec):
        sec = max(0.0, float(sec or 0))
        if sec < 3600:
            return f"{sec / 60:.0f} dk"
        if sec < 2 * 86400:
            return f"{_num(sec / 3600, 1)} sa"
        return f"{_num(sec / 86400, 1)} gün"

    def tone(v, hero=False):
        return (UP_H if hero else UP) if v > 0 else (DOWN_H if hero else DOWN) if v < 0 else (HERO_MUTED if hero else INK2)

    # ---------------------------------------------------------------- üst şerit
    wm = T(L, 70, "fomokiller", 19, NAVY, 900, va="baseline")
    _, _, wx1, _ = ext(wm)
    ax.add_patch(Wedge((wx1 + 17, 70), 12, 180, 360, facecolor=GOLD, edgecolor="none"))   # y ekseni ters: üst yarım
    tag = T(wx1 + 62, 58, str(data.get("tag") or ("GERÇEK PARA" if live else "SİMÜLASYON")), 8.5, GOLD, 600)
    x0, y0, x1, y1 = ext(tag)
    card(x0 - 12, y0 - 6, x1 + 12, y1 + 6, "none", GOLD, (y1 - y0 + 12) / 2)
    T(R, 60, datetime.fromtimestamp(now).strftime("%d.%m.%Y  ·  %H:%M"), 10.5, INK3, ha="right")

    # ---------------------------------------------------------------- lacivert özet kartı
    card(L, 112, R, 540, HERO, "none", 30)
    T(L + 44, 168, "Cüzdanda toplam", 11, HERO_MUTED)
    T(L + 38, 246, M(data.get("nav"), False), 40, "#ffffff", 300)
    sol = f"{_num(float(data.get('nav_sol') or 0), 3)} SOL" if cur == "$" else "SOL fiyatı alınamadı"
    if data.get("started"):
        sol += f"   ·   başlangıç {_ago(data['started'], now)} önce"
    T(L + 44, 318, sol, 10.5, HERO_MUTED)
    profit, ppct = float(data.get("profit") or 0), float(data.get("profit_pct") or 0)
    pt = T(R - 58, 176, _fmt_pct(ppct), 17, tone(profit, True), 600, ha="right", zorder=3)
    pill(pt, HERO_PILL, 20, 10)
    T(R - 44, 236, "başlangıçtan beri", 10, HERO_MUTED, ha="right")
    if data.get("blocked"):
        bt = T(R - 44, 296, "Yeni giriş yok · " + str(data["blocked"]), 10, "#ffffff", 600, ha="right", zorder=3)
        pill(bt, DOWN, 14, 7)
    line(L + 44, 372, R - 44, 372, HERO_LINE, 1.2, 2)
    day, week = float(data.get("day_pct") or 0), float(data.get("week_pct") or 0)
    stats = [("Yatırılan", M(data.get("invested"), False), "#ffffff"),
             ("Kâr / zarar", M(profit), tone(profit, True)),
             ("Bugün", _fmt_pct(day), tone(day, True)),
             ("Bu hafta", _fmt_pct(week), tone(week, True))]
    sw = (R - L - 88) / 4
    for i, (lab, val, c) in enumerate(stats):
        x = L + 44 + i * sw
        T(x, 420, lab, 9.5, HERO_MUTED)
        T(x - 2, 478, val, 19, c, 600)
        if i:
            line(x - 26, 404, x - 26, 500, HERO_LINE, 1.2, 2)

    # ---------------------------------------------------------------- kasa eğrisi kartı
    card(L, 572, R, 828)
    T(L + 32, 614, "Kasa eğrisi", 11.5, INK, 600)
    dd = float(data.get("dd_pct") or 0)
    T(R - 32, 614, f"başlangıca göre %   ·   zirveden {('−' + _num(dd, 1)) if dd > 0.05 else '0,0'}%", 9.5, INK3,
      ha="right")
    cx = fig.add_axes([(L + 96) / WPX, 1 - 800 / HPX, (R - 32 - L - 96) / WPX, (800 - 648) / HPX], facecolor=CARD)
    for sp in cx.spines.values():
        sp.set_visible(False)
    cx.tick_params(colors=INK3, labelsize=8.5, length=0, pad=6)
    for lab in cx.get_xticklabels() + cx.get_yticklabels():
        lab.set_fontfamily(fam)
    cx.grid(True, axis="y", color=SEP, linewidth=1.0)
    cx.set_axisbelow(True)
    curve = [(float(t), float(v)) for t, v in (data.get("curve") or []) if t]
    if len(curve) >= 2:
        xs = [datetime.fromtimestamp(t) for t, _ in curve]
        ys = [v for _, v in curve]
        cx.axhline(0, color=BORDER, linewidth=1.2, zorder=1)
        cx.fill_between(xs, ys, 0, color=NAVY_L, linewidth=0, zorder=2, alpha=0.9)
        cx.plot(xs, ys, color=NAVY, linewidth=1.9, zorder=3, solid_joinstyle="round")
        cx.plot([xs[-1]], [ys[-1]], "o", color=GOLD, markersize=6, markeredgecolor=CARD, markeredgewidth=1.6, zorder=4)
        lo, hi = min(ys), max(ys)
        pad = max(0.5, (hi - lo) * 0.12)
        cx.set_ylim(min(lo, 0) - pad, max(hi, 0) + pad)
        cx.set_xlim(xs[0], xs[-1])
        span = curve[-1][0] - curve[0][0]
        if span < 36 * 3600:
            cx.xaxis.set_major_locator(mdates.HourLocator(interval=max(1, int(span / 3600 / 5))))
            cx.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        else:
            cx.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
            cx.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m %H:%M"))
        cx.yaxis.set_major_locator(mticker.MaxNLocator(nbins=3))
        cx.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: "0%" if round(v) == 0 else _fmt_pct(v, 0)))
        for lab in cx.get_xticklabels() + cx.get_yticklabels():
            lab.set_fontfamily(fam)
    else:
        cx.set_xticks([])
        cx.set_yticks([])
        cx.text(0.5, 0.5, "eğri için henüz kayıt yok", color=INK3, ha="center", va="center", transform=cx.transAxes,
                fontsize=10, fontfamily=fam)

    # ---------------------------------------------------------------- liste kartları
    def list_card(y0, h, title, right=None, right_col=INK3):
        card(L, y0, R, y0 + h)
        T(L + 32, y0 + 42, title, 11.5, INK, 600)
        if right:
            T(R - 32, y0 + 42, right, 9.5, right_col, ha="right")
        return y0 + HEAD

    def row(y, sym, sub, pnl, pct, cin, cout, first):
        yc = y + RH / 2
        if not first:
            line(L + 32, y, R - 32, y, SEP, 1.0)
        col = tone(pct)
        ax.add_patch(FancyBboxPatch((L + 32, yc - 18), 5, 36, boxstyle="round,pad=0,rounding_size=2.5",
                                    facecolor=col if pct else BORDER, edgecolor="none", zorder=2))
        st = T(L + 56, yc - 12, _clean_sym(sym), 12, INK, 600)
        fit(st, L + 520, _clean_sym(sym))
        bt = T(L + 56, yc + 17, sub, 9, INK3)
        T(R - 32, yc - 12, M(pnl), 12.5, col, 600, ha="right")
        rt = T(R - 32, yc + 17, f"{_fmt_pct(pct, 0)}   ·   {M(cin, False)} → {M(cout, False)}", 9, INK2, ha="right")
        fit(bt, ext(rt)[0] - 36, sub)
        return y + RH

    op = float(data.get("open_pnl") or 0)
    oc = sum(float(o.get("cost") or 0) for o in opens)
    y = list_card(Y_OPEN, open_h, f"Açık pozisyonlar  ·  {len(opens)}",
                  f"yatırılan {M(oc, False)}   ·   şu an {M(oc + op, False)}   ·   {M(op)}" if opens else None,
                  tone(op) if opens else INK3)
    if not opens:
        T(L + 56, y + RH / 2, "Açık pozisyon yok", 10.5, INK3)
    for i, o in enumerate(opens[:COMBO_OPEN]):
        cost = float(o.get("cost") or 0)
        sub = "  ·  ".join(x for x in (str(o.get("trader") or "?"),
                                       datetime.fromtimestamp(now - float(o.get("age_s") or 0)).strftime("%H:%M"),
                                       f"açık {dur(o.get('age_s'))}", _legs_short(o)) if x)
        y = row(y, o.get("sym"), sub, float(o.get("pnl") or 0), float(o.get("pct") or 0), cost,
                cost + float(o.get("pnl") or 0), i == 0)
    if len(opens) > COMBO_OPEN:
        T(L + 56, y + 20, f"+{len(opens) - COMBO_OPEN} açık pozisyon daha", 9.5, INK3)

    hrs = float(td.get("hours") or 24)
    win = f"{hrs / 24:g} gün" if hrs >= 48 else f"{hrs:g} sa"
    tn, tw = int(td.get("n") or 0), int(td.get("wins") or 0)
    tp, tc, tb = float(td.get("pnl") or 0), float(td.get("cost") or 0), float(td.get("back") or 0)
    right = (f"son {win}: {tn} işlem · {tw} kâr   ·   {M(tc, False)} → {M(tb, False)}   ·   {M(tp)}"
             if tn else None)
    y = list_card(Y_CLOSED, closed_h, f"Son {len(rows) or COMBO_CLOSED} işlem", right, tone(tp) if tn else INK3)
    if not rows:
        T(L + 56, y + RH / 2, f"Son {win} içinde kapanan işlem yok", 10.5, INK3)
    for i, c in enumerate(rows):
        when = datetime.fromtimestamp(float(c["closed"])).strftime("%H:%M") if c.get("closed") else ""
        sub = "  ·  ".join(x for x in (str(c.get("trader") or "?"), when, dur(c.get("dur_s")),
                                       _legs_short(c), str(c.get("reason") or "")) if x)
        y = row(y, c.get("sym"), sub, float(c.get("pnl") or 0), float(c.get("pct") or 0), float(c.get("cost") or 0),
                float(c.get("back") or 0), i == 0)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=BG, dpi=DPI)
    return buf.getvalue()
