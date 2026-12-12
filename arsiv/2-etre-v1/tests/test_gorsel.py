"""Görseller: ofis_png / oda_png / kart_png boyutları ve boş veriyle çökmeme; uzun listelerle yükseklik sınırı."""
import io
import time

from _ortak import check, bitir
from etre import gorsel, ofis3 as ofis

sc = ofis.build_scene({a: {"state": "work"} for a in ofis.EV}, [{"id": 1, "handle": "x", "pnl_pct": 1}], [], {"signs": {"finans": "KASA"}})
k = {"sol_usd": 100.0, "real": True, "nav": 1.1, "cash": 0.5, "open_value": 0.6, "open_cost": 0.62, "open_pnl": -0.02, "open_n": 2,
     "closed_pnl": -0.2, "closed_n": 10, "profit": -0.2, "profit_pct": -15, "dd_pct": 16, "day_pct": -5, "week_pct": -15, "size": 0.05,
     "invested": 1.3, "block": "zirveden −%30", "since_label": "x"}
opens = [{"sym": f"T{i}", "trader": "ali", "age_s": 100 * i, "pct": i, "pnl_sol": 0.001 * i, "cost_sol": 0.05} for i in range(30)]
closed = [{"sym": f"C{i}", "trader": "veli", "closed": time.time(), "dur_s": 60 * i, "pct": -i, "pnl_sol": -0.001 * i, "cost_sol": 0.05, "reason": "Trader sattı"} for i in range(30)]
png = gorsel.ofis_png(sc, k, opens, closed, [("sistem", gorsel.TXT)], "GERÇEK PARA", caption="deneme")
from PIL import Image
im = Image.open(io.BytesIO(png))
check("ofis png 1440 genişlik", im.width == 1440)
check("ofis png yükseklik sınırlı (≤10 satır/liste)", 1500 < im.height <= 3800)
png0 = gorsel.ofis_png(sc, dict(k, sol_usd=0), [], [], [], "SİM")
im0 = Image.open(io.BytesIO(png0))
check("boş veri / SOL para birimi", im0.width == 1440 and im0.height > 1000)
png_oda = gorsel.oda_png(sc, "Kadro değişti", [("+ x girdi", gorsel.UP), ("− y çıktı", gorsel.DOWN)])
imo = Image.open(io.BytesIO(png_oda))
check("oda png", imo.width == 1440 and 500 < imo.height < 2400)
png_k = gorsel.kart_png("LAB", "başlık", [("lines", "a", ["b", ("c", gorsel.UP)]), ("table", "t", [("X", 100, "l"), ("Y", 80, "r")], [["1", ("2", gorsel.DOWN)], ["3", "4"]]), ("lines", "boş", [])])
imk = Image.open(io.BytesIO(png_k))
check("kart png", imk.width == 1440 and imk.height > 400)
check("num Türkçe", gorsel.num(1234567.891, 2) == "1.234.567,89")
p = gorsel.Pano(400, 200)
check("fit kırpar", len(p.fit("çok uzun bir metin " * 10, 120, "sans", 16)) < 40)
bitir()
