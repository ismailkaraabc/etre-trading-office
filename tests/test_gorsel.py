"""Görsel testleri (11 Kas, Bilanço tasarımı): Telegram durum kartı, gün sonu kartı ve işlem bülteni Geist ile PNG üretir;
boş veride çökmez; logo dosyaları var; ofis ve eski piksel katmanı gitti.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_gorsel.py"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.gorsel.bilanco import Kagit  # noqa: E402
from etre2.gorsel.bulten import ciz_bulten  # noqa: E402
from etre2.gorsel.kart import ciz_kart  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def png(b):
    return isinstance(b, (bytes, bytearray)) and b[:4] == b"\x89PNG"


def taraf(t, acik, kapali):
    return {"taraf": t, "mod": "sim", "durdur": False, "sol_usd": 80.0,
            "kasa": {"toplam_usd": 160.0 if t == "spot" else 210.0, "toplam": 2.0, "kar_zarar_pct": -0.01, "nakit": 1.5, "acik_deger": 0.5},
            "ayrim": {"net_yatirilan_usd": 190.0, "net_yatirilan_sol": 2.0, "islem_kari_usd": -3.0, "islem_kari_sol": -0.03,
                      "sol_etkisi_usd": -27.0, "sol_usd_bas": 95.0},
            "bugun": {"n": 2, "kazanan": 1, "pnl": 0.01, "acilan": 1}, "acik": acik, "kapali": kapali,
            "kural": {"giris": ["alım ≥3.000 $"], "cikis": ["stop −%30"]}, "seri_tum": [[0, 2.0], [1, 2.1]]}


a = {"id": 1, "sembol": "BONK", "yon": "long", "pnl_usd": 0.4, "sonuc": 0.03, "yas": 3600, "h": {"yatirilan_usd": 13.0, "ic_usd": 13.4, "geri_usd": 0}}
c = {"id": 2, "sembol": "WIF", "yon": "short", "pnl_usd": -0.8, "sonuc": -0.06, "sure": 5400, "neden": "trader sattı",
     "h": {"yatirilan_usd": 13.0, "geri_usd": 12.2}}
veri = {"ts": time.time(), "sol_usd": 80.0, "spot": taraf("spot", [a], [c]), "kaldirac": taraf("kaldirac", [a] * 14, [c] * 5)}
ok(png(ciz_kart(veri)), "durum kartı PNG")
ok(png(ciz_kart(veri, "gün sonu özeti", {"spot": {"n": 1, "kazanan": 0, "pnl_usd": -0.8, "en_iyi": [c], "en_kotu": []},
                                         "kaldirac": {"n": 0, "kazanan": 0, "pnl_usd": 0, "en_iyi": [], "en_kotu": []}})), "gün sonu kartı PNG")
bos = {"ts": time.time(), "sol_usd": 0, "spot": taraf("spot", [], []), "kaldirac": taraf("kaldirac", [], [])}
ok(png(ciz_kart(bos)), "boş veride kart çökmez")
# 28 Kas: Telegram durum SAYFALARI (gorsel/sayfa.py): iki tam ekran sayfa, 3 kat ölçek, masanın kendi eğrisi
from etre2.gorsel import sayfa as SY  # noqa: E402
import io as _io  # noqa: E402
from PIL import Image as _Im  # noqa: E402
sy = SY.ciz_sayfalar(veri)
ok(len(sy) == 2 and all(png(x) for x in sy), "durum sayfaları: iki PNG (spot, kaldıraç)")
boyut = [_Im.open(_io.BytesIO(x)).size for x in sy]
ok(all(g == 1620 and 900 < h <= round(1620 * 19.5 / 9) + 3 for g, h in boyut), f"sayfalar 1620 px genişlik, yükseklik içeriğe göre, en çok 9 : 19,5 ({boyut})")
ok(all(png(x) for x in SY.ciz_sayfalar(veri, {"spot": {"n": 1, "kazanan": 0, "pnl_usd": -0.8, "en_iyi": [c], "en_kotu": [c]},
                                             "kaldirac": {"n": 0, "kazanan": 0, "pnl_usd": 0, "en_iyi": [], "en_kotu": []}})), "gün sonu sayfaları PNG")
ok(all(png(x) for x in SY.ciz_sayfalar(bos)), "boş veride sayfalar çökmez")
cok = dict(veri, kaldirac=taraf("kaldirac", [dict(a, id=i, sembol=f"COIN{i}", trader="0xabc", teminat=13.0, fiyat_deg=0.01 * (i - 7), kaldirac=2) for i in range(15)], [c] * 12))
ck = SY.ciz_sayfalar(cok)
ok(all(png(x) for x in ck) and _Im.open(_io.BytesIO(ck[1])).size[1] <= round(1620 * 19.5 / 9) + 3, "15 açık işlemde sayfa telefon oranını aşmaz, çökmez")
tek = dict(veri, spot=dict(taraf("spot", [a], [c]), seri_tum=[]))
ok(all(png(x) for x in SY.ciz_sayfalar(tek)), "eğri verisi yokken sayfa çökmez")
ok(png(SY.ciz_onizleme(veri)), "panel önizlemesi (iki sayfa yan yana) PNG")
ok(SY._neden({"neden_kod": "kar_kilidi", "neden": "kâr kilidi (zirveden sonra taban)"}) == "kâr kilidi" and SY._neden({"neden": "özel (ayrıntı)"}) == "özel", "kapanış nedeni kısa yazılır")
olay = [{"tur": "kapanis", "taraf": "spot", "veri": json.dumps({"sembol": "bonk", "pnl_usd": 1.2, "sonuc": 0.09, "neden": "stop",
                                                                 "h": {"yatirilan_usd": 13, "geri_usd": 14.2}})},
        {"tur": "uyari", "taraf": None, "metin": "deneme uyarısı " * 12, "veri": "{}"}]
ok(png(ciz_bulten(olay, None, "1 kapanış · 1 bildirim")), "işlem bülteni PNG (uzun metin sarılır)")
ok(ciz_bulten([{"tur": "bilinmeyen", "veri": "{}"}], None, "") is None, "gösterilecek olay yoksa bülten yok")
# 11 Kas: ana para / kısmi satış / kapanış açıkça yazılır; kural seviyeleri alımda görünür
from etre2.gorsel.bulten import _satirlar  # noqa: E402
ap = _satirlar({"tur": "kismi", "taraf": "spot", "veri": json.dumps({"sembol": "x", "neden": "ana_para", "oran": 0.67, "x": 1.53,
                "gelen_usd": 9.97, "h": {"yatirilan_usd": 15.2, "geri_usd": 15.0, "ic_usd": 5.0, "ic_pay": 0.23}})}, None)
ok(ap["baslik"].startswith("Spot ana para alındı") and "zarar riski kalmadı" in ap["aciklama"], "ana para satışı açıkça yazılır")
al = _satirlar({"tur": "acilis", "taraf": "spot", "veri": json.dumps({"sembol": "x", "usd": 13, "sol": 0.16, "fiyat": 1.0, "kasa_pct": 8}),
                "_kural": {"stop": 0.3, "ana_x": 1.5, "merdiven": [3, 6, 12], "spot_saat": 48}}, None)
ok(any(e == "Stop seviyesi" and "0,700" in d for e, d, _ in al["alanlar"]) and any(e == "Ana para seviyesi" for e, _, _ in al["alanlar"]),
   "alımda stop ve ana para seviyesi")
kp = _satirlar({"tur": "kapanis", "taraf": "spot", "veri": json.dumps({"sembol": "x", "neden": "stop", "pnl_usd": -3, "x": 0.7,
                "h": {"yatirilan_usd": 13, "geri_usd": 9.1}}), "_poz": {"giris_fiyat": 1.0, "zirve": 1.2}}, None)
ok("Stop seviyesine indi" in kp["aciklama"] and any(e == "Zirve" and d == "1,20x" for e, d, _ in kp["alanlar"]), "kapanış nedeni ve zirve")
from etre2 import durum as DR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
MM = type("M", (), {"ayar": Ayar(KOK / "tests" / "_yok_settings.json")})()
et = DR.durum_etiket(MM, "spot", {"x": 0.75, "zirve": 1.4, "ana_para": True, "yas": 46 * 3600, "h": {"geri_usd": 13}}, {"merdiven": 1})
ok("ana para alındı" in et and "1. kademe satıldı" in et and any(e.startswith("stopa") for e in et) and any("sınırına" in e for e in et),
   f"spot durum etiketleri ({et})")
et = DR.durum_etiket(MM, "kaldirac", {"liq_uzak": 0.2, "yas": 3600, "h": {"geri_usd": 5}}, {"kalan": 1, "miktar": 2})
ok(et == ["trader azalttı · %50 içeride", "likidasyona %20"], f"kaldıraç durum etiketleri ({et})")
k = Kagit(200, 60)
ok(k.olc("209,18", 26, 500, aralik=-0.04) < k.olc("209,18", 26, 500), "negatif harf aralığı daraltır")
ok(k.sigdir("çok uzun bir metin " * 5, 80, 12).endswith("…"), "sığdırma üç nokta ekler")

web = KOK / "etre2" / "web"
ok(all((web / "fonts" / n).exists() for n in ("Geist.ttf", "GeistMono.ttf", "OFL.txt")), "yazı tipi dosyaları ve lisans")
ok((web / "simge.png").exists() and (KOK / "simge.ico").exists() and (web / "logo.png").exists(), "logo dosyaları")
for mod in ("etre2.gorsel.izo", "etre2.gorsel.ofis", "etre2.gorsel.pui", "etre2.gorsel.pfont", "etre2.sozler", "etre2.ajanlar"):
    ok(importlib.util.find_spec(mod) is None, f"{mod} kaldırıldı")
ok("ofis" not in (web / "index.html").read_text(encoding="utf-8").lower(), "index.html ofis içermiyor")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
