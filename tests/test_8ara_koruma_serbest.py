r"""8 Ara (Neon bulguları, doğrulandı): SOL koruması USDC'deyken
 1. kasa.ozet: toplam park USDC'nin SOL karşılığını içerir, SERBEST içermez (park USDC ile alım / çekim yapılamaz).
 2. muhasebe.kasa_ayrimi: açık koruma sonucu 'zincir farkı'na karışmaz.
 3. koruma._tamamla: cüzdan SOL'ü koruma_birak_sol'ün yarısının altına inerse USDC'nin bir kısmı SOL'e döner; kasa_hareket
    'koruma' kısmi sonuç oranla yazılır, u / s_out azalır; belirsiz takas bekleyende 'kismi' olarak sonuçlanır.
Ağ yok. Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_8ara_koruma_serbest.py
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2 import muhasebe as MH  # noqa: E402
from etre2.spot import koruma as K  # noqa: E402
from etre2.spot.koruma import SolKoruma  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Fiyat:
    def sol_usd_hizli(self):
        return 60.0

    async def sol_usd(self):
        return 60.0


# ---- 1-2. kasa + muhasebe (gerçek DB şeması, geçici dosya)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    ayar = Ayar(Path(td) / "s.json")
    ayar.data["genel"]["mod_spot"] = "gercek"
    ayar.data["spot"]["birim"] = "SOL"
    db = DB(Path(td) / "t.db", SEMA)
    kasa = Kasa(ayar, db, Fiyat())
    db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=3.0, usd=180.0, mod="gercek"))
    rez = float(ayar.get("boyut.rezerv_sol"))
    kasa.zincir_bakiye["spot"] = 3.0
    o = kasa.ozet("spot")
    ok(abs(o["serbest"] - (3.0 - rez)) < 1e-9 and o["park_sol"] == 0, f"park yokken serbest = nakit − rezerv ({o['serbest']})")
    # park: 2,1 SOL -> 126 USDC; cüzdan 0,9 SOL; zincir nakdi = 0,9 + 126/60 = 3,0
    db.meta_yaz(K.META, json.dumps({"durum": "usdc", "u": 126.0, "s_out": 2.1}))
    kasa.zincir_bakiye["spot"] = 0.9 + 126 / 60
    o = kasa.ozet("spot")
    ok(abs(o["toplam"] - 3.0) < 1e-9, f"toplam park dahil ({o['toplam']})")
    ok(abs(o["serbest"] - (0.9 - rez)) < 1e-9 and abs(o["park_sol"] - 2.1) < 1e-9, f"serbest yalnız cüzdan SOL'ü ({o['serbest']})")

    class MM:
        pass
    mm = MM()
    mm.db, mm.kasa, mm.ayar = db, kasa, ayar
    try:
        a = MH.kasa_ayrimi(mm, "spot")
        ok(abs(a["zincir_farki_sol"]) < 1e-9, f"açık koruma sonucu zincir farkında değil ({a['zincir_farki_sol']})")
        # SOL düştü: 126 USDC = 2,52 SOL -> açık koruma +0,42 SOL; zincir farkı yine 0
        class F2(Fiyat):
            def sol_usd_hizli(self):
                return 50.0
        kasa.fiyat = F2()
        kasa.zincir_bakiye["spot"] = 0.9 + 126 / 50
        a = MH.kasa_ayrimi(mm, "spot")
        ok(abs(a["zincir_farki_sol"]) < 1e-9, f"SOL düşünce de zincir farkı 0 ({a['zincir_farki_sol']})")
    except Exception as ex:  # noqa: BLE001
        ok(False, f"kasa_ayrimi çalışmadı: {ex!r}")
    # zincir nakdi başka fiyatla okunmuşsa (126 USDC @ 63 $ = 2,0 SOL): serbest ve zincir farkı o değeri kullanır
    K.SON["park_sol"] = 2.0
    kasa.zincir_bakiye["spot"] = 0.9 + 2.0
    o = kasa.ozet("spot")
    ok(abs(o["serbest"] - (0.9 - rez)) < 1e-9 and o["park_sol"] == 2.0, f"okuma anındaki park karşılığı kullanılır ({o['serbest']})")
    a = MH.kasa_ayrimi(mm, "spot")
    ok(abs(a["zincir_farki_sol"] - (0.9 + 2.0 - 3.0 - (2.0 - 2.1))) < 1e-9, f"zincir farkı aynı değerle ({a['zincir_farki_sol']})")
    K.SON["park_sol"] = None


# ---- 3. tamamlama
class A(dict):
    def get(self, yol, v=None):
        cur = self
        for p in yol.split("."):
            if not isinstance(cur, dict) or p not in cur:
                return v
            cur = cur[p]
        return cur


class FDB:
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
    def __init__(self, sol):
        self.sol, self.usdc, self.istek, self.cevap = sol, 126.0, [], None

    async def bakiye(self):
        return self.sol

    async def kote_bakiye(self):
        return self.usdc

    async def koruma_takas(self, hedef, ham):
        self.istek.append((hedef, ham))
        if self.cevap:
            return self.cevap
        u = ham / 1e6
        s = u / 50
        self.sol += s
        self.usdc -= u
        return {"durum": "tamam", "sonuc": {"sol": s, "miktar": u, "imza": "k"}}


class Kasa_:
    zincir_bakiye = {"spot": 1.0}

    def birim(self, t):
        return "SOL"


class Cuz:
    def var(self):
        return True


class M:
    def __init__(self, sol):
        self.ayar = A({"spot": {"koruma_aktif": True, "koruma_birak_sol": 0.8}, "genel": {"mod_spot": "gercek"},
                       "kaldirac": {"trend_aralik_saat": 12, "trend_gunler": [6, 40]}})
        self.db, self.yurutucu, self.fiyat, self.kasa, self.spot_cuzdan = FDB(), Yur(sol), Fiyat(), Kasa_(), Cuz()


def kur(sol, d=None):
    m = M(sol)
    k = SolKoruma(m)
    donem = k._donem()
    m.db.m[K.META] = json.dumps(d or {"durum": "usdc", "u": 126.0, "s_out": 2.1, "yon": "short", "donem": donem, "oku": []})
    return m, k


m, k = kur(0.6)
asyncio.run(k.tur())
ok(not m.yurutucu.istek, "cüzdan 0,6 SOL (≥ 0,4): tamamlama yok")
m, k = kur(0.3)
asyncio.run(k.tur())
x = (0.8 - 0.3) * 60 * 1.01
ok(len(m.yurutucu.istek) == 1 and m.yurutucu.istek[0][0] == "sol" and abs(m.yurutucu.istek[0][1] / 1e6 - x) < 1e-4,
   f"cüzdan 0,3: {x:.2f} USDC SOL'e ({m.yurutucu.istek})")
d = json.loads(m.db.m[K.META])
f = x / 126
ok(d["durum"] == "usdc" and abs(d["u"] - (126 - x)) < 1e-6 and abs(d["s_out"] - 2.1 * (1 - f)) < 1e-6, f"u / s_out oranla azaldı ({d})")
h = m.db.hareket
ok(len(h) == 1 and h[0]["tur"] == "koruma" and abs(h[0]["sol"] - (x / 50 - 2.1 * f)) < 1e-6, f"kısmi sonuç kasa_hareket ({h})")
asyncio.run(k.tur())
ok(len(m.yurutucu.istek) == 1, "cüzdan dolunca yeniden tamamlama yok")
# park küçükse hepsi döner
m, k = kur(0.3, {"durum": "usdc", "u": 30.0, "s_out": 0.5, "yon": "short", "oku": []})
d0 = json.loads(m.db.m[K.META]); d0["donem"] = k._donem(); m.db.m[K.META] = json.dumps(d0)
asyncio.run(k.tur())
ok(json.loads(m.db.m[K.META])["durum"] == "sol", "artakalan < 1 USDC olacaksa hepsi SOL'e döner")
# belirsiz kısmi -> bekleyen -> tamam
m, k = kur(0.3)
m.yurutucu.cevap = {"durum": "belirsiz", "islem_id": 9}
m.db.islem[9] = {"durum": "gonderiliyor", "ham": "{}"}
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok(d.get("bekleyen", {}).get("hedef") == "kismi", f"belirsiz kısmi bekleyende ({d.get('bekleyen')})")
m.db.islem[9] = {"durum": "tamam", "ham": json.dumps({"sonuc": {"sol": 0.6, "miktar": 30.3, "imza": "z"}})}
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok("bekleyen" not in d and d["durum"] == "usdc" and abs(d["u"] - (126 - x)) < 1e-6 and len(m.db.hareket) == 1,
   f"bekleyen kısmi sonuçlandı ({d})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
