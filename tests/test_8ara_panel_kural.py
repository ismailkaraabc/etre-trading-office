r"""8 Ara (kullanıcı: panel kuralları ve sayfalar son sisteme göre). Ağ yok.
 1. kural_ozet spot: çekirdek kapalıyken çekirdek süzgeçleri yazılmaz; açık cepler (kaçan / likidite) ve SOL koruması yazılır.
 2. kural_ozet kaldıraç trend: okuma aralığı, liste çıkışı, yedek stop.
 3. Ayar.yururlukte: trend modunda kopya kuralları kapalı, trend kuralları açık; kapalı cep kapalı; liste değerleri düz metin.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_8ara_panel_kural.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.ayar import Ayar  # noqa: E402
from etre2 import durum as DR  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Cep:
    def __init__(self, cek):
        self.cek = cek

    def aktif(self):
        return True

    def cekirdek_acik(self):
        return self.cek

    def anahtar(self, ad):
        return False

    def kat_cekirdek(self):
        return 0.5


class M:
    pass


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    a = Ayar(Path(td) / "s.json")
    C = a.data["cep"]
    C.update(aktif=True, cekirdek_aktif=False, onay_aktif=False, kosucu_aktif=False, secim_aktif=False, kacan_aktif=True, likidite_aktif=True)
    a.data["spot"]["koruma_aktif"] = True
    a.data["kaldirac"].update(trend_ana=True, trend_coinler=["BTC", "ETH"], trend_gunler=[6.0, 8.0], trend_aralik_saat=12, trend_evren=20)
    m = M()
    m.ayar, m.spot_cep = a, Cep(False)
    DR._kanit_etiket = lambda m, t: (1.0, "")
    g = DR.kural_ozet(m, "spot")["giris"]
    ok(any(x.startswith("çekirdek kapalı") for x in g) and not any(x.startswith("puan ≥") for x in g), f"çekirdek kapalı, süzgeçleri yok ({g})")
    ok(any(x.startswith("kaçan cebi") for x in g) and any(x.startswith("likidite cebi") for x in g), "kaçan + likidite cebi yazılı")
    ok(any(x.startswith("SOL koruması") for x in g), "SOL koruması yazılı")
    m.spot_cep = Cep(True)
    g = DR.kural_ozet(m, "spot")["giris"]
    ok(any(x.startswith("dönem anahtarı kapalı") for x in g) and any(x.startswith("likidite ") and "bin" in x for x in g), f"çekirdek açıkken süzgeçler ({g})")
    K = DR.kural_ozet(m, "kaldirac")
    ok("12 saatte bir okuma" in K["giris"] and "listeden çıkan coin kapanır" in K["cikis"] and any("yedek stop" in x for x in K["cikis"]), f"trend etiketleri ({K})")
    ok(a.yururlukte("kaldirac.trend_ana") and not a.yururlukte("kaldirac.stop_marj_pct") and not a.yururlukte("lab_kaldirac.izle_max"),
       "trend modunda kopya kuralları kapalı")
    ok(not a.yururlukte("cep.onay_aktif") and a.yururlukte("cep.kacan_aktif"), "kapalı / açık cep")
    a.data["kaldirac"]["trend_ana"] = False
    ok(not a.yururlukte("kaldirac.trend_ana") and a.yururlukte("kaldirac.stop_marj_pct"), "trend kapalıyken kopya kuralları yürürlükte")
    a.data["kaldirac"]["trend_ana"] = True
    r = {x["yol"]: x for x in a.kurallar()}
    ok("BTC, ETH" in r["kaldirac.trend_ana"]["metin"] and "6/8" in r["kaldirac.trend_ana"]["metin"] and r["kaldirac.trend_ana"]["yururlukte"],
       f"liste değerleri düz metin ({r['kaldirac.trend_ana']['metin'][:90]})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
