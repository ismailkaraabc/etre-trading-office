r"""7 Ara: trend belirsiz (kaldirac/trend.py). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_7ara_trend_belirsiz.py
 1. |oy| < trend_min_oy -> 'belirsiz'; geçmiş eksik -> None (eski hedef korunur); min_oy 0 -> eski davranış.
 2. boy_n: dağıt 0 -> coin sayısı (pay nakitte); dağıt 1,5 -> max(net, n / 1,5).
 3. esitle: belirsiz coindeki pozisyon 'trend_belirsiz' ile kapanır, belirsiz coinde açılmaz, açılanlar boy_n ile.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.kaldirac.trend import BELIRSIZ, Trend, yon_hesapla  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


SA = 3_600_000
GUN = 24 * SA
simdi = 100 * GUN
G = [6, 8, 10, 12, 16, 20, 24, 32, 40]


def mum(fiyat_gun):
    """gün önce -> fiyat; her saat için o güne en yakın kapanış."""
    return [{"t": simdi - g * GUN, "c": f} for g, f in fiyat_gun.items()]


# 9 dönemin 5'i aşağıda (fiyat yüksek), 4'ü yukarıda -> oy +1
karisik = mum({6: 90, 8: 90, 10: 90, 12: 90, 16: 90, 20: 110, 24: 110, 32: 110, 40: 110})
ok(yon_hesapla(karisik, 100, G, simdi) == "long", "min_oy 0: 5–4 -> long (eski davranış)")
ok(yon_hesapla(karisik, 100, G, simdi, 3) == BELIRSIZ, "min_oy 3: 5–4 -> belirsiz")
net = mum({g: 90 for g in G})
ok(yon_hesapla(net, 100, G, simdi, 3) == "long", "9–0 -> long")
ok(yon_hesapla(mum({6: 110, 8: 110, 10: 110, 12: 110, 16: 110, 20: 110, 24: 110, 32: 90, 40: 90}), 100, G, simdi, 3) == "short", "7–2 -> short")
ok(yon_hesapla(mum({6: 90}), 100, G, simdi, 3) is None, "geçmiş eksik -> None")


class Masa:
    def __init__(self, acik):
        self.a, self.kapanan, self.acilan, self.cikis_ts = acik, [], [], {}

    def acik(self):
        return list(self.a)

    async def _kapat(self, p, oran, neden):
        self.kapanan.append((p["varlik"], neden))
        self.a.remove(p)

    async def trend_ac(self, coin, y, n):
        self.acilan.append((coin, y, n))


class M:
    def __init__(self, dagit, acik):
        self.ayar = A({"kaldirac": {"trend_dagit": dagit, "trend_kopya_kapat": False}})
        self.kal_masa = Masa(acik)


class A(dict):
    def get(self, yol, v=None):
        cur = self
        for p in yol.split("."):
            if not isinstance(cur, dict) or p not in cur:
                return v
            cur = cur[p]
        return cur


yon = {f"C{i}": "long" for i in range(14)} | {f"B{i}": BELIRSIZ for i in range(6)}
ok(Trend(M(0, [])).boy_n(yon) == 20, "dağıt 0: pay coin sayısına göre (belirsizin payı nakitte)")
ok(abs(Trend(M(1.5, [])).boy_n(yon) - 14) < 1e-9, "dağıt 1,5: 14 net coin -> n 14")
yon2 = {f"C{i}": "short" for i in range(8)} | {f"B{i}": BELIRSIZ for i in range(12)}
ok(abs(Trend(M(1.5, [])).boy_n(yon2) - 20 / 1.5) < 1e-9, "dağıt 1,5: 8 net coin -> tavan n 13,33")

acik = [{"varlik": "B0", "yon": "long", "trader_id": 0, "durum_json": '{"trend": 1}'},
        {"varlik": "C0", "yon": "long", "trader_id": 0, "durum_json": '{"trend": 1}'}]
m = M(1.5, acik)
asyncio.run(Trend(m).esitle(yon))
ok(m.kal_masa.kapanan == [("B0", "trend_belirsiz")], f"belirsiz coin kapandı ({m.kal_masa.kapanan})")
ok(all(c.startswith("C") for c, _, _ in m.kal_masa.acilan) and len(m.kal_masa.acilan) == 13, f"yalnız net coinler açıldı ({len(m.kal_masa.acilan)})")
ok(all(abs(n - 14) < 1e-9 for _, _, n in m.kal_masa.acilan), "açılış boyu boy_n ile")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
