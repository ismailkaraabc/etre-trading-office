r"""7 Ara: trend coin listesi aylık hacimle (kaldirac/trend.py hacim_sirala, Trend.evren_tur / _evren_hesapla). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_7ara_trend_evren.py
 1. hacim_sirala: son N günün USD hacmine göre sıralar; pencere dışı gün sayılmaz; kısa geçmişli coin elenir.
 2. _evren_hesapla: liste ayara yazılır, hedef dönemi sıfırlanır, olay düşer; uygun coin azsa liste değişmez.
 3. evren_tur: kapalıyken / yenileme süresi dolmadan görev başlatmaz.
 4. esitle: listeden çıkan coinin pozisyonu 'trend_liste' ile kapanır.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.kaldirac.trend import Trend, hacim_sirala  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


GUN = 86_400_000
simdi = 1000 * GUN


def seri(hacim_usd, gun_sayi=50, eski_hacim=0.0):
    """gun_sayi gün geriye günlük mum; son 30 gün hacim_usd/gün, öncesi eski_hacim/gün (c=1 -> v = USD)."""
    return [{"t": simdi - g * GUN, "v": hacim_usd if g <= 30 else eski_hacim, "c": 1.0} for g in range(gun_sayi, -1, -1)]


g = {"A": seri(100), "B": seri(300), "C": seri(200), "D": seri(1, eski_hacim=10_000), "YENI": seri(10_000, gun_sayi=20)}
liste, puan = hacim_sirala(g, simdi, 3, 30, 42)
ok(liste == ["B", "C", "A"], f"sıra hacme göre ({liste})")
ok("YENI" not in puan, "42 günden kısa geçmiş elenir")
ok(puan["D"] < puan["A"], "30 gün öncesinin hacmi sayılmaz")
ok(hacim_sirala({"X": [{"t": 1}]}, simdi, 3, 30, 42)[0] == [], "bozuk mum atlanır")


class A(dict):
    def get(self, yol, v=None):
        cur = self
        for p in yol.split("."):
            if not isinstance(cur, dict) or p not in cur:
                return v
            cur = cur[p]
        return cur

    def ayarla(self, d, kim="?"):
        for yol, v in d.items():
            b, a = yol.split(".")
            self[b][a] = v
        self.kim = kim


class DB:
    def __init__(self):
        self.m, self.olaylar = {}, []

    def meta(self, k):
        return self.m.get(k)

    def meta_yaz(self, k, v):
        self.m[k] = v

    def olay(self, *a, **kw):
        self.olaylar.append(a)


class HL:
    def __init__(self, veri):
        self.veri, self.istek = veri, []

    async def mumlar(self, coin, aralik, bas, son, ek=0):
        self.istek.append((coin, aralik))
        return self.veri.get(coin, [])


class M:
    def __init__(self, n=3, eski=("A", "B", "C")):
        self.ayar = A({"kaldirac": {"trend_evren": n, "trend_evren_gun": 30, "trend_evren_yenile_gun": 30,
                                    "trend_gunler": [6, 40], "trend_coinler": list(eski)}})
        self.db = DB()
        self.db.m["trend_hedef"] = json.dumps({"gun": "2026-12-07-1", "yon": {"A": "long"}})
        now = time.time() * 1000
        v = {c: [{"t": now - gg * GUN, "v": h, "c": 1.0} for gg in range(50, -1, -1)]
             for c, h in {"A": 100, "B": 300, "C": 50, "E": 500, "F": 1}.items()}
        self.hl = HL(v)
        self.hl_meta = {c: {"hacim": 1.0} for c in ["A", "B", "C", "E", "F", "#TAHMIN"]}


m = M()
asyncio.run(Trend(m)._evren_hesapla(bekle_sn=0))
ok(m.ayar["kaldirac"]["trend_coinler"] == ["E", "B", "A"], f"yeni liste ayarda ({m.ayar['kaldirac']['trend_coinler']})")
ok(json.loads(m.db.m["trend_hedef"])["gun"] == "", "hedef dönemi sıfırlandı (yön hemen yeniden hesaplanır)")
ok(m.db.olaylar and "çıkan C" in m.db.olaylar[0][1] and "giren E" in m.db.olaylar[0][1], "olay: çıkan / giren")
ok(all(c != "#TAHMIN" for c, _ in m.hl.istek) and all(a == "1d" for _, a in m.hl.istek), "tahmin piyasası okunmaz, günlük mum")
ok(float(m.db.m["trend_evren_ts"]) > 0, "yenileme zamanı yazıldı")

m2 = M(n=10)
asyncio.run(Trend(m2)._evren_hesapla(bekle_sn=0))
ok(m2.ayar["kaldirac"]["trend_coinler"] == ["A", "B", "C"] and not m2.db.olaylar and "trend_evren_ts" not in m2.db.m,
   "uygun coin az -> liste değişmez")

m3 = M(eski=("E", "B", "A"))
asyncio.run(Trend(m3)._evren_hesapla(bekle_sn=0))
ok(not m3.db.olaylar and json.loads(m3.db.m["trend_hedef"])["gun"] == "2026-12-07-1" and "trend_evren_ts" in m3.db.m,
   "liste aynı -> ayar / hedef değişmez, zaman yazılır")


async def tur_kontrol(m, meta_ts):
    if meta_ts is not None:
        m.db.m["trend_evren_ts"] = meta_ts
    t = Trend(m)
    t.evren_tur()
    return t._evren_gorev


m4 = M(n=0)
ok(asyncio.run(tur_kontrol(m4, None)) is None, "trend_evren 0 -> görev yok")
m5 = M()
ok(asyncio.run(tur_kontrol(m5, time.time() - 5 * 86400)) is None, "30 gün dolmadan görev yok")


async def tur_baslar():
    m6 = M()
    m6.db.m["trend_evren_ts"] = time.time() - 31 * 86400
    t = Trend(m6)
    t.evren_tur()
    g_ = t._evren_gorev
    if g_:
        g_.cancel()
    return g_


ok(asyncio.run(tur_baslar()) is not None, "süre dolunca görev başlar")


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


m7 = M()
m7.ayar["kaldirac"].update({"trend_dagit": 0, "trend_kopya_kapat": False})
m7.kal_masa = Masa([{"varlik": "C", "yon": "long", "trader_id": 0, "durum_json": '{"trend": 1}'},
                    {"varlik": "A", "yon": "long", "trader_id": 0, "durum_json": '{"trend": 1}'},
                    {"varlik": "B", "yon": "long", "trader_id": 0, "durum_json": '{"trend": 1}'}])
asyncio.run(Trend(m7).esitle({"A": "long", "B": "short", "E": "short"}))
ok(("C", "trend_liste") in m7.kal_masa.kapanan and ("B", "trend_don") in m7.kal_masa.kapanan, f"kapanış nedenleri ({m7.kal_masa.kapanan})")
ok({c for c, _, _ in m7.kal_masa.acilan} == {"B", "E"}, f"açılanlar ({m7.kal_masa.acilan})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
