r"""7 Ara: spot SOL koruması (spot/koruma.py, zincir/yurutucu.kasa_bakiye). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_7ara_sol_koruma.py
 1. SOL yönü short -> serbest SOL (bırakılan hariç) USDC'ye; durum, s_out, u yazılır; olay.
 2. Yön long -> USDC SOL'e döner; kasa_hareket tur='koruma' sonuç = s_in − s_out; durum sol.
 3. Belirsiz takas: bekleyen yazılır, islem 'tamam' olunca sonuçlandırılır; başarısızsa bekleme kalkar.
 4. Kapalıyken / sim modda / USDC biriminde takas yok; kapatılınca park varsa SOL'e döner.
 5. Aynı dönemde yön yeniden hesaplanmaz; serbest SOL azsa takas yok.
 6. kasa_bakiye: SOL + park USDC / SOL fiyatı.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.spot import koruma as K  # noqa: E402
from etre2.spot.koruma import SolKoruma, park_usdc  # noqa: E402

GECEN, KALAN = 0, []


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
        self.m, self.olaylar, self.hareket, self.islem = {}, [], [], {}

    def meta(self, k):
        return self.m.get(k)

    def meta_yaz(self, k, v):
        self.m[k] = v

    def olay(self, *a, **kw):
        self.olaylar.append(a[1])

    def ekle(self, tablo, d):
        if tablo == "kasa_hareket":
            self.hareket.append(d)
        return 1

    def one(self, sql, args=()):
        return self.islem.get(args[0])


class Yur:
    def __init__(self, sol=2.9, usdc=0.4):
        self.sol, self.usdc, self.istek, self.cevap = sol, usdc, [], None

    async def bakiye(self):
        return self.sol

    async def kote_bakiye(self):
        return self.usdc

    async def koruma_takas(self, hedef, ham):
        self.istek.append((hedef, ham))
        if self.cevap:
            return self.cevap
        if hedef == "usdc":
            s = ham / 1e9
            self.sol -= s + 0.00001
            self.usdc += s * 60
            return {"durum": "tamam", "sonuc": {"sol": -(s + 0.00001), "miktar": s * 60, "imza": "x1"}}
        u = ham / 1e6
        s = u / 50
        self.sol += s - 0.00001
        self.usdc -= u
        return {"durum": "tamam", "sonuc": {"sol": s - 0.00001, "miktar": u, "imza": "x2"}}


class Fiyat:
    def __init__(self):
        self.su = 60.0

    def sol_usd_hizli(self):
        return self.su


class Kasa:
    def __init__(self, birim="SOL"):
        self.b, self.zincir_bakiye = birim, {"spot": 2.9}

    def birim(self, taraf):
        return self.b


class Cuz:
    def var(self):
        return True


class M:
    def __init__(self, aktif=True, mod="gercek", birim="SOL"):
        self.ayar = A({"spot": {"koruma_aktif": aktif, "koruma_birak_sol": 0.8}, "genel": {"mod_spot": mod},
                       "kaldirac": {"trend_aralik_saat": 12, "trend_gunler": [6, 40]}})
        self.db, self.yurutucu, self.fiyat, self.kasa, self.spot_cuzdan = DB(), Yur(), Fiyat(), Kasa(birim), Cuz()


def kur(yon, **kw):
    m = M(**kw)
    k = SolKoruma(m)
    k.yon_cagri = 0

    async def y():
        k.yon_cagri += 1
        return yon
    k.yon = y
    return m, k


# 1. short -> USDC
m, k = kur("short")
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok(m.yurutucu.istek and m.yurutucu.istek[0][0] == "usdc" and abs(m.yurutucu.istek[0][1] / 1e9 - 2.1) < 1e-6,
   f"short: 2,9 − 0,8 = 2,1 SOL USDC'ye ({m.yurutucu.istek})")
ok(d["durum"] == "usdc" and abs(d["s_out"] - 2.10001) < 1e-6 and abs(d["u"] - 126) < 1e-4, f"durum yazıldı ({d})")
ok(any("SOL koruması" in o for o in m.db.olaylar), "olay düştü")
ok(abs(park_usdc(m.db) - 126) < 1e-6, "park USDC okunur")
asyncio.run(k.tur())
ok(len(m.yurutucu.istek) == 1 and k.yon_cagri == 1, "aynı dönemde yeniden takas / yön hesabı yok")

# 2. long -> SOL'e dönüş, sonuç kasa_hareket
d["donem"] = "eski"
m.db.m[K.META] = json.dumps(d)
k.yon = (lambda: _sabit("long"))


async def _sabit(v):
    return v
asyncio.run(k.tur())
ok(m.yurutucu.istek[-1][0] == "sol" and abs(m.yurutucu.istek[-1][1] / 1e6 - 126) < 1e-6, f"long: 126 USDC SOL'e ({m.yurutucu.istek})")
h = m.db.hareket
s_in = 126 / 50 - 0.00001
ok(len(h) == 1 and h[0]["tur"] == "koruma" and abs(h[0]["sol"] - (s_in - 2.10001)) < 1e-6, f"kasa_hareket koruma sonucu ({h})")
d = json.loads(m.db.m[K.META])
ok(d["durum"] == "sol" and "s_out" not in d and park_usdc(m.db) == 0, f"durum SOL'e döndü ({d})")

# 3. belirsiz -> bekleyen -> tamam
m, k = kur("short")
m.yurutucu.cevap = {"durum": "belirsiz", "islem_id": 77}
m.db.islem[77] = {"durum": "gonderiliyor", "ham": "{}"}
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok(d.get("bekleyen", {}).get("islem_id") == 77 and d.get("durum") != "usdc", "belirsiz: bekleyen yazıldı")
m.yurutucu.cevap = None
asyncio.run(k.tur())
ok(len(m.yurutucu.istek) == 1, "bekleyen varken yeni takas gönderilmez")
m.db.islem[77] = {"durum": "tamam", "ham": json.dumps({"sonuc": {"sol": -2.1, "miktar": 125.0, "imza": "z"}})}
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok(d["durum"] == "usdc" and abs(d["u"] - 125) < 1e-9 and "bekleyen" not in d, f"bekleyen sonuçlandı ({d})")
m, k = kur("short")
m.yurutucu.cevap = {"durum": "belirsiz", "islem_id": 78}
asyncio.run(k.tur())
m.db.islem[78] = {"durum": "suresi_doldu", "ham": "{}"}
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok("bekleyen" not in d and d.get("hata_ts") and d.get("durum") != "usdc", "süresi dolan takas: bekleme kalktı, 10 dk ara")

# 4. kapalı / sim / USDC birimi
for kw, ad in (({"aktif": False}, "kapalı"), ({"mod": "sim"}, "sim"), ({"birim": "USDC"}, "USDC birimi")):
    m, k = kur("short", **kw)
    asyncio.run(k.tur())
    ok(not m.yurutucu.istek, f"{ad}: takas yok")
m, k = kur("short")
asyncio.run(k.tur())
m.ayar["spot"]["koruma_aktif"] = False
asyncio.run(k.tur())
ok(m.yurutucu.istek[-1][0] == "sol" and json.loads(m.db.m[K.META])["durum"] == "sol", "kapatılınca park SOL'e döner")

# 5. serbest SOL az
m, k = kur("short")
m.yurutucu.sol = 0.82
asyncio.run(k.tur())
ok(not m.yurutucu.istek, "serbest SOL < 0,05: takas yok")
m, k = kur("long")
asyncio.run(k.tur())
ok(not m.yurutucu.istek and json.loads(m.db.m[K.META]).get("yon") == "long", "long ve SOL'de: bir şey yapılmaz")

# 6. kasa_bakiye
from etre2.zincir.yurutucu import Yurutucu  # noqa: E402


class Rpc:
    async def call(self, *a, **kw):
        return {"value": int(0.8 * 1e9)}


class C:
    adres = "x"

    def var(self):
        return True


y = Yurutucu(A({"spot": {"birim": "SOL"}}), DB(), Rpc(), None, C(), Fiyat())
ok(abs(asyncio.run(y.kasa_bakiye()) - 0.8) < 1e-9, "park yokken kasa = SOL")
y.db.m[K.META] = json.dumps({"durum": "usdc", "u": 126.0, "s_out": 2.1})
ok(abs(asyncio.run(y.kasa_bakiye()) - (0.8 + 126 / 60)) < 1e-9, "park varken kasa = SOL + USDC / fiyat")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
