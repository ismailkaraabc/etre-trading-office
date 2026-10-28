"""Fiyat motoru ve kurallar (24 Eki tarama 3): GeckoTerminal mumu doğru token için istenir ve kendi fiyatımızdan
20x uzak dış mum yazılmaz; ondalık okunamazsa varsayılmaz; dex fiyatı mumda iki kez sayılmaz; sözlük budama;
süreli kural yüzdeleri. Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_fiyat_gt.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Yanit:
    def __init__(self, j, kod=200):
        self.j, self.status_code = j, kod

    def json(self):
        return self.j


class Rpc:
    def __init__(self, deger):
        self.deger = deger

    async def call(self, yontem, params):
        return {"value": self.deger}


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        fy = Fiyat(db, jup=None, rpc=None)
        M = "MINT1111"
        bas = int(time.time() // 60 * 60) - 3600
        # kendi örneğimiz (tam sayı v): 0.0015
        db.x("INSERT INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)", (M, bas - 60, 0.0015, 0.0015, 0.0015, 0.0015, 3))
        istek = {}

        async def get(url, params=None):
            istek.update(params or {})
            return Yanit({"data": {"attributes": {"ohlcv_list": [
                [bas, 0.0015, 0.0016, 0.0014, 0.0015, 12.5],        # makul
                [bas + 60, 150.3, 150.3, 150.3, 150.3, 64.2],       # başka tokenın fiyatı
            ]}}, "meta": {"base": {"address": M}}})
        fy.c.get = get
        n = await fy.gt_doldur(M, "HAVUZ", bas, bas + 120)
        ok(istek.get("token") == M, "GT isteği token=mint ile")
        ok(n == 1 and db.val("SELECT COUNT(*) FROM mum WHERE varlik=? AND c>1", (M,), 0) == 0, f"20x uzak dış mum yazılmadı ({n})")

        async def get_baska(url, params=None):
            return Yanit({"data": {"attributes": {"ohlcv_list": [[bas + 120, 0.0015, 0.0015, 0.0015, 0.0015, 1.5]]}},
                          "meta": {"base": {"address": "ORE"}}})
        fy.c.get = get_baska
        ok(await fy.gt_doldur(M, "HAVUZ", bas, bas + 180) == 0, "GT başka tokenın serisini dönerse atlanır")

        # ondalık okunamazsa 6 varsayılıp kalıcı yazılmaz
        fy.rpc = Rpc(None)
        try:
            await fy.ondalik("YENI")
            hata = False
        except ValueError:
            hata = True
        ok(hata and not db.one("SELECT 1 FROM token WHERE mint='YENI'"), "ondalık okunamadı: hata, kayıt yok")
        fy.rpc = Rpc({"owner": "Tokenkeg", "data": {"parsed": {"info": {"decimals": 9}}}})
        ok(await fy.ondalik("YENI") == (9, "Tokenkeg"), "ondalık okununca yazılır")

        # dex fiyatı mumda bir kez sayılır
        async def dex(mintler):
            fy._isle(mintler[0], time.time(), 2.0)
            return {mintler[0]: {"fiyat": 2.0}}
        fy.dex = dex
        await fy.fiyatlar(["D1"], oncelik="lab")
        k = [v for (m, _), v in fy._mum.items() if m == "D1"]
        ok(k and k[0][4] == 1, f"dex fiyatı mumda bir kez ({k})")

        # budama
        fy.son["ESKI"] = (time.time() - 30 * 3600, 1.0)
        fy.bilgi["ESKI"] = {"ts": time.time() - 30 * 3600}
        fy._ref["ESKI"] = (time.time() - 30 * 3600, 1.0)
        fy.buda()
        ok("ESKI" not in fy.son and "ESKI" not in fy.bilgi and "ESKI" not in fy._ref and "D1" in fy.son, "eski kayıtlar budandı")
        await fy.kapat()

        # süreli kural yüzdeleri: [24, 1] = +%1
        A = Ayar(Path(td) / "s.json")
        K = KR.spot_kural(A)
        ok(dict(K.sureli_kar)[48.0] == 0.01 and dict(K.sureli_stop)[24.0] == 0.10, f"süreli kademeler yüzde ({K.sureli_kar})")
        D = KR.Durum()
        ok(KR.spot_adim(D, 1.04, 37, K) and D.neden == "sureli_kar", "36 saat sonra +%4 süreli kârla kapanır")
        db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
