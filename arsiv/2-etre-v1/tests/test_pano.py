"""Piksel durum panosu: boyut, boş veri, dolu veri, kaldıraç bölümü, grafik."""
import io
import math
import time

from _ortak import check, bitir
from etre import pano

now = time.time()
K = {"nav": 1.118, "cash": 1.06, "open_value": 0.055, "open_cost": 0.05, "open_pnl": 0.003, "open_n": 1, "closed_pnl": -0.27, "closed_n": 182,
     "closed_win": 70, "profit": -0.24, "profit_pct": -17.4, "dd_pct": 17.5, "day_pct": -7.2, "week_pct": -17.4, "sol_usd": 105.5, "real": True,
     "size": 0.05, "invested": 1.35, "since_label": "x"}
opens = [{"sym": "STONK", "trader": "3xBm…oG4C", "age_s": 22000, "pct": 6, "pnl_sol": 0.003, "cost_sol": 0.05}]
closed = [{"sym": f"TOK{i}", "trader": "GFcy…S7nx", "closed": now - i * 600, "dur_s": 120 * i, "pct": (-1) ** i * 12, "pnl_sol": (-1) ** i * 0.01,
           "cost_sol": 0.05, "reason": "Trader sattı"} for i in range(9)]
seri = [(now - 7 * 86400 + i * 3600, 140 - i * 0.12 + 3 * math.sin(i / 9)) for i in range(168)]
K["nav_seri"], K["nav_seri_cur"] = seri, "$"
l2 = {"equity": 502.6, "cash": 339.7, "pnl": 2.6, "pnl_pct": 0.52, "n_open": 3, "closed_n": 0, "roster": 13, "hazirlik": [{"ok": True}] * 7 + [{"ok": False}] * 3}
l2o = [{"coin": "HYPE", "side": "short", "lev": 5, "name": "0x1af6…c454", "pnl": -1.2, "pct": -2.1}, {"coin": "WLD", "side": "long", "lev": 5, "name": "0x92e0", "pnl": 0.8, "pct": 1.4}]
seri2 = [(now - 3 * 86400 + i * 1800, 500 + i * 0.02) for i in range(144)]


def size(b):
    from PIL import Image
    im = Image.open(io.BytesIO(b))
    return im.width, im.height


png = pano.durum_png(K, opens, closed, l2, l2o, [], seri2, now)
w, h = size(png)
check("durum png 1040 genişlik (2x)", w == 1040)
check("durum png daha küçük (yükseklik < 2200)", 1200 < h < 2200)
png0 = pano.durum_png(dict(K, nav_seri=[], sol_usd=0), [], [], None, None, None, None, now)
w0, h0 = size(png0)
check("boş veri / SOL / kaldıraç yok", w0 == 1040 and 500 < h0 < h)
png2 = pano.durum_png(K, opens * 12, closed, l2, [], [], [], now)
check("açık işlem listesi 8 ile sınırlı", size(png2)[1] <= h + 8 * 40 + 80)
p = pano.Pano()
y = p.panel(100, "DENEME", "SAĞ")
check("panel başlık altı y", y > 0 and p.y == 10)
p.cizgi(16, y, 200, 60, [(now, 1.0)])
p.cizgi(16, y, 200, 60, seri)
p.end_panel(100)
check("tek nokta / dolu seri hata vermez", p.y == 118)
check("kısa ad", pano.kisa("abcdefghij") == "abcdef…" and pano.kisa("ab") == "ab")
check("süre biçimi", pano._dur(600) == "10 DK" and pano._dur(7200) == "2,0 SA")
bitir()
