"""9 Ara: kaldıraç bakiye güncellemesindeki açık pozisyon sayımı olay döngüsünden çıktı. Ağ yok.

1. Hesap değeri > 0 iken sayım hiç yapılmaz (önceden her turda yapılıyordu; 0,7-3 sn kilit).
2. Hesap 0 okunur ve defterde açık gerçek pozisyon yoksa: sayım iş parçacığında yapılır, 5 dk sürünce kasa 0 olur.
3. Hesap 0 okunur ama defterde açık gerçek pozisyon varsa: bilinen son değer korunur.
"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.motor import Motor  # noqa: E402

GECEN = 0
KALAN: list[str] = []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class HL:
    def __init__(self):
        self.hesap = 0.0

    async def durum(self, a, dex=None, ek=0):
        return {"assetPositions": [], "marginSummary": {"accountValue": str(self.hesap)}}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.ayar.data["genel"]["mod_kaldirac"] = "gercek"
        self.ayar.data["genel"]["mod_spot"] = "sim"
        self.db = DB(Path(td) / "t.db", SEMA)
        self.hl = HL()
        self.kal_cuzdan = type("C", (), {"adres": "0xBEN"})()
        self.spot_cuzdan = type("C", (), {"adres": None, "var": lambda s: False})()
        self.kasa = type("K", (), {"zincir_bakiye": {}})()
        self.sayim: list[bool] = []                 # her sayımda: ana iş parçacığında mı?
        self._ana = threading.get_ident()

    def _kal_acik_gercek_say(self):
        self.sayim.append(threading.get_ident() == self._ana)
        return Motor._kal_acik_gercek_say(self)


async def calis():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.hl.hesap = 210.0
        for _ in range(3):
            await Motor.bakiye_guncelle(m)
        ok(m.kasa.zincir_bakiye.get("kaldirac") == 210.0, "hesap değeri yazıldı")
        ok(m.sayim == [], f"hesap > 0 iken sayım yapılmadı ({len(m.sayim)})")

        # açık gerçek pozisyon var -> 0 okuması kasayı sıfırlamaz
        m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", durum="acik", gercek=1, varlik="BTC", acilis_ts=time.time()))
        m.hl.hesap = 0.0
        await Motor.bakiye_guncelle(m)
        ok(m.sayim == [False], f"0 okumasında sayım iş parçacığında yapıldı ({m.sayim})")
        ok(m.kasa.zincir_bakiye["kaldirac"] == 210.0, "açık pozisyon varken 0 okuması kasayı korur")

        # açık pozisyon yok -> ilk 0 okuması bekler, 5 dk sürünce kasa 0
        m.db.x("UPDATE pozisyon SET durum='kapali'")
        await Motor.bakiye_guncelle(m)
        ok(m.kasa.zincir_bakiye["kaldirac"] == 210.0, "tek 0 okumasına güvenilmez")
        m._kal_sifir_ts = time.time() - 301
        await Motor.bakiye_guncelle(m)
        ok(m.kasa.zincir_bakiye["kaldirac"] == 0.0, "5 dk süren boş hesap kasayı 0 yapar")

        # hesap yeniden > 0: sayaç sıfırlanır, sayım yapılmaz
        n = len(m.sayim)
        m.hl.hesap = 50.0
        await Motor.bakiye_guncelle(m)
        ok(m.kasa.zincir_bakiye["kaldirac"] == 50.0 and m._kal_sifir_ts == 0.0 and len(m.sayim) == n,
           "hesap dolunca sayaç sıfır, sayım yok")


def main():
    asyncio.run(calis())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
