"""Piksel çizgi grafik kartı: ofis görselinde kasa serisi; veri yok / tek nokta / düşüş / yükseliş."""
import io
import math
import time

from _ortak import check, bitir
from etre import gorsel, ofis3 as ofis

now = time.time()
scene = ofis.build_scene({}, [], [], {}, now)
K = {"nav": 1.1, "cash": 0.9, "open_value": 0.2, "open_cost": 0.18, "open_pnl": 0.02, "open_n": 1, "closed_pnl": 0.05, "closed_n": 4,
     "closed_win": 2, "profit": 0.07, "profit_pct": 6.5, "dd_pct": 3.2, "day_pct": 1.1, "week_pct": 2.0, "sol_usd": 100.0, "real": True,
     "fees": 0.001, "closed_24h": 0.01, "closed_24h_n": 1, "closed_24h_win": 1, "today_closed": 0.01, "today_n": 1, "since_label": "x"}


def png_size(b):
    from PIL import Image
    im = Image.open(io.BytesIO(b))
    return im.width, im.height


base = gorsel.ofis_png(scene, dict(K), [], [], ["sistem ok"], "TEST", now)
w0, h0 = png_size(base)
check("seri yok: görsel çıkar", w0 == gorsel.W and h0 > 600)

seri = [(now - 7 * 86400 + i * 1800, 100 + 8 * math.sin(i / 20) + i * 0.02) for i in range(7 * 48)]
up = gorsel.ofis_png(scene, {**K, "nav_seri": seri, "nav_seri_cur": "$"}, [], [], ["sistem ok"], "TEST", now)
w1, h1 = png_size(up)
check(f"seri var: kart eklenir (daha uzun görsel: {h0} -> {h1})", h1 - h0 >= 250)

down = [(t, 300 - v) for t, v in seri]
dn = gorsel.ofis_png(scene, {**K, "nav_seri": down, "nav_seri_cur": "SOL"}, [], [], [], "TEST", now)
check("düşüş serisi de çizilir", png_size(dn)[1] == h1)

one = gorsel.ofis_png(scene, {**K, "nav_seri": [(now, 1.0)]}, [], [], [], "TEST", now)
check("tek nokta: 'veri yok' kartı, hata yok", png_size(one)[1] > h0)

flat = gorsel.ofis_png(scene, {**K, "nav_seri": [(now - 3600 * i, 5.0) for i in range(10, 0, -1)]}, [], [], [], "TEST", now)
check("düz seri (aralık 0) hata vermez", png_size(flat)[1] > h0)

# kart tek başına
p = gorsel.Pano(gorsel.W, 800)
gorsel.cizgi_card(p, "Deneme", seri, "$", "son 7 gün")
check("kart y imlecini ilerletir", p.y >= 300)
bitir()
