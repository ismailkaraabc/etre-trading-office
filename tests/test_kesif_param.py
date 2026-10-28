"""Keşif param yazımı testleri (24 Eki tarama 7): ağ isteği beklerken kadro turunun yazdığı puan/parametre, keşfin
elindeki eski kopyayla ezilmez (param_fark_yaz / param_guncelle). Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_kesif_param.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kesif import Kesif  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        K = m.kayit
        m.ayar.ayarla({"anahtar.helius_rpc": "https://rpc.example?api-key=K"}, "test")
        t = K.ekle("spot", "W1", "tr", "W1", "test", durum="aday")
        K.param_guncelle(t["id"], {"p": {"golge": 0.1}}, 50.0, puan_yaz=True)
        ks = Kesif.__new__(Kesif)
        ks.m, ks.say = m, {"gecmis": 0}

        async def helius(w, key):
            # istek sürerken kadro turu (başka iş parçacığı) yeni puan ve parametre yazıyor
            K.param_guncelle(t["id"], {"p": {"golge": 0.9}, "_n": 6}, 77.0, puan_yaz=True)
            return 0.12, 5
        ks._helius_gecmis = helius
        orig_sleep = asyncio.sleep

        async def hizli(_):
            await orig_sleep(0)
        asyncio.sleep = hizli
        try:
            await ks.gecmisler()
        finally:
            asyncio.sleep = orig_sleep
        r = m.db.one("SELECT puan, param FROM trader WHERE id=?", (t["id"],))
        p = json.loads(r["param"])
        ok(r["puan"] == 77.0 and p["p"]["golge"] == 0.9 and p["_n"] == 6 and p["gecmis_roi"] == 0.12,
           f"geçmiş yazımı kadronun puan/param'ını korudu ({r['puan']}, {p})")

        # param_fark_yaz: yalnız değişen ve silinen alanlar
        K.param_fark_yaz(t["id"], {"a": 1, "uzun": {"x": 1}, "eski": 1}, {"a": 1, "uzun": {"x": 2}})
        p = json.loads(m.db.one("SELECT param FROM trader WHERE id=?", (t["id"],))["param"])
        ok(p["uzun"] == {"x": 2} and "eski" not in p and p["_n"] == 6 and "a" not in p,
           f"fark yazımı ({p})")
        m.db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
