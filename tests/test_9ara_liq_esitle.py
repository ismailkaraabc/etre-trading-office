"""9 Ara: kaldıraç likidasyonu HL'den eşitleme (Motor.kal_liq_esitle), başlangıçta meta yedeği (hl_meta_dbden), meta yokken gerçek
açılış engeli (masa._giris 'meta_yok')."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.motor import Motor  # noqa: E402

GECEN, KALAN = 0, []


def ok(kosul, ad):
    global GECEN
    if kosul:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Db:
    def __init__(self, poz, varlik=()):
        self.poz = poz
        self.varlik = list(varlik)
        self.guncel = []
        self.olaylar = []

    def q(self, sql, a=()):
        if "hl_varlik" in sql:
            return self.varlik
        return [p for p in self.poz if p["durum"] == "acik"]

    def guncelle(self, tablo, pid, d):
        self.guncel.append((pid, d))
        for p in self.poz:
            if p["id"] == pid:
                p.update(d)

    def olay(self, *a, **k):
        self.olaylar.append(a)


class Masa:
    def __init__(self):
        self.iptal = []
        self.dj = {}
        self._bs_son = 99.0

    async def _bs_iptal(self, coin, oid):
        self.iptal.append((coin, oid))
        return True

    def _dj_yaz(self, pid, **k):
        self.dj[pid] = k


class M:
    kal_liq_esitle = Motor.kal_liq_esitle
    hl_meta_dbden = Motor.hl_meta_dbden

    def __init__(self, poz, varlik=()):
        self.db = Db(poz, varlik)
        self.kal_masa = Masa()
        self.hl_meta = {}


def poz(i, coin, yon, lev, liq, g, oid=None):
    return {"id": i, "varlik": coin, "yon": yon, "kaldirac": lev, "likidasyon": liq, "giris_fiyat": g, "durum": "acik",
            "durum_json": json.dumps({"bs_oid": oid} if oid else {})}


# 1. VVV: defter 4x / liq 28,32 ; HL 3x / liq 26,42 -> eşitlenir, stop iptal, tur hemen
m = M([poz(1, "VVV", "short", 4.0, 28.322, 23.12, oid=555), poz(2, "BTC", "short", 5.0, 55150.0, 94000.0, oid=777)])
st = {"VVV": {"szi": -1.01, "likidasyon": 26.4174, "kaldirac": 3.0, "giris": 23.12},
      "BTC": {"szi": -0.00075, "likidasyon": 55152.78, "kaldirac": 5.0, "giris": 94000.0}}
asyncio.run(m.kal_liq_esitle(st, set()))
ok(m.db.guncel == [(1, {"likidasyon": 26.4174, "kaldirac": 3.0})], f"VVV likidasyon + kaldıraç eşitlendi ({m.db.guncel})")
ok(m.kal_masa.iptal == [("VVV", 555)] and m.kal_masa.dj.get(1) == {"bs_oid": None, "bs_px": None, "bs_boy": None},
   "VVV yedek stopu iptal edildi, BTC'ye dokunulmadı (fark < %0,5)")
ok(m.kal_masa._bs_son == 0.0 and len(m.db.olaylar) == 1, "stop turu hemen + olay")

# 2. askıda / iki pozisyon / yön ters / HL'de yok -> dokunma
m = M([poz(1, "A", "long", 5.0, 90.0, 100.0, oid=1), poz(2, "B", "long", 5.0, 90.0, 100.0), poz(3, "B", "long", 5.0, 90.0, 100.0),
       poz(4, "C", "long", 5.0, 90.0, 100.0), poz(5, "D", "long", 5.0, 90.0, 100.0)])
st = {"A": {"szi": 1, "likidasyon": 85.0, "kaldirac": 5}, "B": {"szi": 2, "likidasyon": 85.0, "kaldirac": 5},
      "C": {"szi": -1, "likidasyon": 85.0, "kaldirac": 5}}
asyncio.run(m.kal_liq_esitle(st, {"A"}))
ok(m.db.guncel == [] and m.kal_masa.iptal == [], "askıda / çift / ters yön / HL'de olmayan atlandı")

# 3. stopsuz pozisyon: likidasyon yazılır, iptal yok
m = M([poz(1, "HYPE", "short", 5.0, 71.11, 60.52)])
asyncio.run(m.kal_liq_esitle({"HYPE": {"szi": -0.57, "likidasyon": 69.14, "kaldirac": 5.0}}, set()))
ok(m.db.guncel == [(1, {"likidasyon": 69.14})] and m.kal_masa.iptal == [], "stopsuz: yalnız likidasyon, kaldıraç aynı")

# 4. meta yedeği
m = M([], varlik=[{"coin": "VVV", "maks_kaldirac": 3, "sz_ondalik": 2, "mark": 23.0, "mid": None, "funding": 0.0, "oi": 1.0,
                   "hacim": 5.0}])
m.hl_meta_dbden()
ok(m.hl_meta.get("VVV", {}).get("maks_kaldirac") == 3, "başlangıç meta yedeği hl_varlik'ten")

# 5. masa: meta yokken gerçek açılış engeli (kaynakta)
src = (Path(__file__).resolve().parent.parent / "etre2" / "kaldirac" / "masa.py").read_text(encoding="utf-8")
ok('self.gercek and not meta.get("maks_kaldirac")' in src and '"meta_yok"' in src, "masa._giris meta_yok engeli")

# 6. stop taraması: tetik güncel likidasyondan kaymışsa yenilenir
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402


class MS:
    _bs_kaymis = KaldiracMasa._bs_kaymis

    def __init__(self, t):
        self.t = t

    def _bs_tetik(self, p, K):
        return self.t


pv = {"giris_fiyat": 23.12}
ok(MS(25.76)._bs_kaymis(pv, {"bs_px": 27.282}, None) is True, "VVV tetik 27,28 -> 25,76: yenilenir")
ok(MS(27.30)._bs_kaymis(pv, {"bs_px": 27.282}, None) is False, "küçük fark (<%0,5): dokunma")
ok(MS(25.76)._bs_kaymis(pv, {}, None) is False and MS(None)._bs_kaymis(pv, {"bs_px": 27.0}, None) is False, "stop yok / tetik yok")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
