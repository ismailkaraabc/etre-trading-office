r"""8 Ara: trend dönem okumaları + spot kasa yeri gösterimi. Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_8ara_trend_okuma.py
 1. yon_oku: gün başına ±1; yon_hesapla aynı sonucu verir (yeniden düzenleme davranışı değiştirmedi).
 2. sonraki_okuma_ts: 12 sa -> sıradaki 00:00 / 12:00 UTC; 24 -> ertesi gün.
 3. Trend.tur okumaları trend_hedef'e yazar; okumasız eski hedef aynı dönemde yön değiştirmeden doldurulur.
 4. durum.trend_ozet / koruma_ozet alanları; sayfa.ciz_sayfalar trend + kasa yeri ile çizilir.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.kaldirac import trend as TR  # noqa: E402
from etre2 import durum as DR  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


H = TR.SAAT_MS
simdi = 100 * 24 * H
# fiyat: 40 gün önce 100, 10 gün önce 120, şimdi 110 -> 6,8 gün önceye göre aşağıda (fiyat 120), 10+ gün önceye göre...
mum = [{"t": simdi - g * 24 * H, "c": c} for g, c in ((40, 100), (20, 105), (10, 120), (8, 120), (6, 120))]
gun = [6, 8, 10, 20, 40]
o = TR.yon_oku(mum, 110, gun, simdi)
ok(o == [-1, -1, -1, 1, 1], f"yon_oku ({o})")
ok(TR.yon_hesapla(mum, 110, gun, simdi) == "short", "yon_hesapla çoğunluk short")
ok(TR.yon_hesapla(mum, 110, gun, simdi, min_oy=3) == TR.BELIRSIZ, "min_oy belirsiz korunur")
ok(TR.yon_oku(mum, 110, [60], simdi) is None and TR.yon_hesapla(mum, 110, [60], simdi) is None, "geçmiş eksik -> None")

# 2. sonraki okuma
t0 = 1_765_000_000 // 86400 * 86400                 # UTC gece yarısı
ok(TR.sonraki_okuma_ts(12, t0 + 3600) == t0 + 12 * 3600, "12 sa: öğlen")
ok(TR.sonraki_okuma_ts(12, t0 + 13 * 3600) == t0 + 86400, "12 sa: gece yarısı")
ok(TR.sonraki_okuma_ts(24, t0 + 5) == t0 + 86400, "24 sa: ertesi gün")


# 3. Trend.tur
class A(dict):
    def get(self, yol, v=None):
        cur = self
        for p in yol.split("."):
            if not isinstance(cur, dict) or p not in cur:
                return v
            cur = cur[p]
        return cur


class DB:
    def __init__(self):
        self.m, self.olaylar = {}, []

    def meta(self, k):
        return self.m.get(k)

    def meta_yaz(self, k, v):
        self.m[k] = v

    def olay(self, *a, **kw):
        self.olaylar.append(a[1])


class HL:
    def __init__(self):
        self.fiyat = {"BTC": 110, "ETH": 130}

    async def mid(self, c):
        return self.fiyat[c]

    async def mumlar(self, c, ar, bas, bit, ek=0):
        sn = int(time.time() * 1000)
        return [{"t": sn - g * 24 * H, "c": 120} for g in (45, 30, 7, 6)]


class Masa:
    def __init__(self):
        self.acilan = []

    def acik(self):
        return []

    async def trend_ac(self, coin, y, n):
        self.acilan.append((coin, y))


class M:
    def __init__(self):
        self.ayar = A({"kaldirac": {"trend_ana": True, "trend_coinler": ["BTC", "ETH"], "trend_gunler": [6, 7], "trend_aralik_saat": 12},
                       "genel": {}})
        self.db, self.hl, self.kal_masa, self.hl_meta = DB(), HL(), Masa(), {}


m = M()
t = TR.Trend(m)
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok(h["yon"] == {"BTC": "short", "ETH": "long"} and h["oku"] == {"BTC": [-1, -1], "ETH": [1, 1]} and h["gunler"] == [6, 7],
   f"okumalar hedefe yazıldı ({h})")
# okumasız eski hedef: aynı dönem, yön korunur (fiyat değişse bile)
h2 = {"gun": h["gun"], "yon": {"BTC": "long", "ETH": "long"}}
m.db.m["trend_hedef"] = json.dumps(h2)
asyncio.run(t.tur())
h3 = json.loads(m.db.m["trend_hedef"])
ok(h3["yon"] == {"BTC": "long", "ETH": "long"} and h3["oku"]["BTC"] == [-1, -1], f"okumasız hedef dolduruldu, yön aynı ({h3})")

# 4. durum özetleri
m.db.m["trend_evren_ts"] = time.time() - 86400
m.ayar["kaldirac"].update(trend_evren=20, trend_evren_yenile_gun=30)
T = DR.trend_ozet(m)
ok(T and [c["coin"] for c in T["coinler"]] == ["BTC", "ETH"] and T["coinler"][0]["oku"] == [-1, -1] and T["sonraki_ts"] > time.time(),
   f"trend_ozet ({T})")
ok(abs(T["evren_sonraki_ts"] - (time.time() + 29 * 86400)) < 5, "coin seçimine 29 gün")
m.ayar["spot"] = {"koruma_aktif": True}
m.db.m["spot_koruma"] = json.dumps({"durum": "usdc", "u": 120.0, "s_out": 2.0, "yon": "short", "oku": [-1, 1], "gunler": [6, 7]})
K = DR.koruma_ozet(m, {"sol_usd": 60.0, "nakit": 2.8})
ok(K["yer"] == "USDC" and abs(K["park_sol"] - 2.0) < 1e-9 and abs(K["cuzdan_sol"] - 0.8) < 1e-9, f"koruma_ozet ({K})")
m.db.m["spot_koruma"] = json.dumps({"durum": "sol", "yon": "long"})
ok(DR.koruma_ozet(m, {"sol_usd": 60.0, "nakit": 2.8})["yer"] == "SOL", "kasa yeri SOL")
m.ayar["spot"]["koruma_aktif"] = False
ok(DR.koruma_ozet(m, {"sol_usd": 60.0, "nakit": 2.8}) is None, "koruma kapalı ve park yok -> gösterilmez")

# sayfa çizimi (trend + kasa yeri)
from etre2.gorsel.sayfa import ciz_sayfalar  # noqa: E402

kasa = {"toplam_usd": 170, "toplam": 2.9, "sol_usd": 60, "yatirilan": 3.0, "nakit": 2.8}
veri = {"ts": time.time(), "genel": {},
        "spot": {"kasa": kasa, "mod": "gercek", "acik": [], "kapali": [], "seri_tum": [],
                 "koruma": {"yer": "USDC", "u": 125.0, "park_sol": 2.1, "cuzdan_sol": 0.8, "yon": "short", "oku": [-1] * 7 + [1, 1],
                            "gunler": [6, 8, 10, 12, 16, 20, 24, 32, 40], "sonraki_ts": time.time() + 3600, "aktif": True}},
        "kaldirac": {"kasa": {"toplam_usd": 250}, "mod": "gercek", "acik": [], "kapali": [], "seri_tum": [],
                     "trend": {"gunler": [6, 8, 10, 12, 16, 20, 24, 32, 40], "sonraki_ts": time.time() + 3600, "evren_n": 20,
                               "evren_sonraki_ts": time.time() + 29 * 86400,
                               "coinler": [{"coin": f"C{i}", "yon": "long" if i % 2 else "short", "oku": [1, -1, 0, 1, 1, -1, 1, 1, -1]}
                                           for i in range(20)]}}}
s = ciz_sayfalar(veri)
ok(len(s) == 2 and all(b[:4] == b"\x89PNG" for b in s), "sayfalar çizildi")
veri["kaldirac"]["trend"]["coinler"][0]["oku"] = None
ok(len(ciz_sayfalar(veri)) == 2, "okuması olmayan coinle de çizilir")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
