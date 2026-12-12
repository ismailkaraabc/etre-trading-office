r"""9 Ara: BTC şokunda trend yönü dönem beklenmeden yeniden okunur (kaldirac.trend_sok_pct / trend_sok_saat). Ağ yok.
 1. trend_sok_pct 0 -> şok okuması yok (davranış eski).
 2. BTC 2 saatte +%4 -> aynı dönemde yön yeniden hesaplanır, hedefe 'sok' yazılır, olay çıkar, esitle yeni yönle çalışır.
 3. Aynı dönemde ikinci şok okuması yapılmaz.
 4. Eşik altı hareket (+%3) şok saymaz.
 5. Ayar kapısı: trend_sok_pct 0..0,5.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.kaldirac import trend as TR  # noqa: E402
from etre2.ayar import ayar_denetle  # noqa: E402

GECEN, KALAN = 0, []
H = TR.SAAT_MS


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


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
        self.fiyat = {"BTC": 130.0, "ETH": 130.0}
        self.btc_ref = 100.0

    async def mid(self, c):
        return self.fiyat[c]

    async def mumlar(self, c, ar, bas, bit, ek=0):
        if bit - bas < 10 * H:                                  # şok okuması: son birkaç saatlik mum
            t0 = bit // H * H
            return [{"t": t0 - i * H, "c": self.btc_ref} for i in range(6)]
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
        self.ayar = A({"kaldirac": {"trend_ana": True, "trend_coinler": ["BTC", "ETH"], "trend_gunler": [6, 7], "trend_aralik_saat": 12,
                                    "trend_sok_pct": 0.0, "trend_sok_saat": 2}, "genel": {}})
        self.db, self.hl, self.kal_masa, self.hl_meta = DB(), HL(), Masa(), {}


m = M()
t = TR.Trend(m)
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok(h["yon"] == {"BTC": "long", "ETH": "long"}, f"ilk okuma long ({h['yon']})")

# 1. kapalıyken BTC sert düşse de dönem içinde okuma yok
m.hl.fiyat["BTC"] = 100.0 * 0.95
m.hl.btc_ref = 100.0
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok("sok" not in h and h["yon"]["BTC"] == "long", "trend_sok_pct 0 -> şok okuması yok")

# 4. eşik altı (+%3) şok değil
m.ayar["kaldirac"]["trend_sok_pct"] = 0.04
m.hl.fiyat["BTC"] = 103.0
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok("sok" not in h, "+%3 şok sayılmaz")

# 2. +%4 (BTC 104, 120'nin altında -> short okunur)
m.hl.fiyat["BTC"] = 104.5
m.kal_masa.acilan.clear()
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok(h.get("sok") and abs(h["sok"]["btc_deg"] - 0.045) < 1e-9, f"şok hedefe yazıldı ({h.get('sok')})")
ok(h["yon"]["BTC"] == "short" and h["yon"]["ETH"] == "long", f"yön dönem beklenmeden yeniden okundu ({h['yon']})")
ok(any("Trend erken okuma" in o and "BTC short" in o for o in m.db.olaylar), f"olay çıktı ({m.db.olaylar[-1:]})")
ok(("BTC", "short") in m.kal_masa.acilan, f"esitle yeni yönle ({m.kal_masa.acilan})")

# 3. aynı dönemde ikinci şok okuması yok
ilk = h["sok"]["ts"]
m.hl.fiyat["BTC"] = 130.0                                    # yukarı döndü: okunsa long olurdu
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok(h["sok"]["ts"] == ilk and h["yon"]["BTC"] == "short", "aynı dönemde ikinci şok okuması yok")

# yeni dönem: şok kaydı sıfırlanır
h["gun"] = "eski-donem"
m.db.m["trend_hedef"] = json.dumps(h)
asyncio.run(t.tur())
h = json.loads(m.db.m["trend_hedef"])
ok("sok" not in h and h["yon"]["BTC"] == "long", f"yeni dönem: şok kaydı yok, zamanlı okuma ({h['yon']})")

# 5. ayar kapısı
ok(ayar_denetle({"kaldirac.trend_sok_pct": 0.04}) is None and ayar_denetle({"kaldirac.trend_sok_pct": 4}) is not None,
   "trend_sok_pct oran olarak sınırlı")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
