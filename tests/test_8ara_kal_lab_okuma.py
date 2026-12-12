"""8 Ara: kaldıraç lab turu açık gölgeleri olay döngüsü dışında (iş parçacığında) okur. Ağ yok.

1. izle() satırları iş parçacığında okur ve işler (fiyat yazılır).
2. Okuma sürerken olay() bir gölgeyi trader kapanışıyla kapatırsa, izle() o satırın bayat kopyasını yazmaz (kapanış korunur).
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.sim import Dolum  # noqa: E402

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
        self.mids, self.mids_ts = {"BTC": 100.0, "PEPE": 10.0}, time.time()

    async def mid(self, c):
        return self.mids.get(c)

    async def tum_mid(self):
        self.mids_ts = time.time()
        return self.mids


class MK:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.hl = HL()
        self.hl_meta = {c: {"maks_kaldirac": 50, "funding": 0.0} for c in ("BTC", "PEPE")}
        self.dolum = Dolum()

    def kadro_lab_sonuc(self, taraf, tid):
        pass


def poz(m, coin):
    return m.db.one("SELECT * FROM pozisyon WHERE varlik=?", (coin,))


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = MK(td)
        lab = KaldiracLab(m)
        e = {"yon": "long", "kaldirac": 5, "ts": time.time()}
        await lab._ac({**e, "coin": "BTC", "giris": 100.0}, {"id": 1}, 0)
        await lab._ac({**e, "coin": "PEPE", "giris": 10.0}, {"id": 2}, 0)

        # ---- 1. okuma iş parçacığında, satırlar işlenir
        ana = threading.get_ident()
        okuyan: list[int] = []
        asil = lab.acik

        def izli():
            okuyan.append(threading.get_ident())
            return asil()
        lab.acik = izli
        m.hl.mids["BTC"] = 101.0
        await lab.izle()
        ok(okuyan and okuyan[0] != ana, "açık gölgeler olay döngüsü dışında okundu")
        ok(abs(poz(m, "BTC")["son_fiyat"] - 101.0) < 1e-9, "okunan satır işlendi (fiyat yazıldı)")

        # ---- 2. okuma sürerken trader kapanışı: bayat kopya kapanışı ezmez
        alindi, birak = threading.Event(), threading.Event()

        def yavas():
            r = asil()                      # anlık görüntü kapanıştan ÖNCE alındı
            alindi.set()
            birak.wait(5)
            return r
        lab.acik = yavas
        m.hl.mids["PEPE"] = 10.5
        gorev = asyncio.ensure_future(lab.izle())
        while not alindi.is_set():
            await asyncio.sleep(0.01)
        ok(lab._okuma, "okuma sürüyor işareti açık")
        await lab.olay({"eylem": "close", "coin": "PEPE", "once": 1.0, "sonra": 0.0, "ts": time.time()}, {"id": 2}, 0)
        ok(poz(m, "PEPE")["durum"] == "kapali", "olay() gölgeyi kapattı")
        birak.set()
        await gorev
        p = poz(m, "PEPE")
        dj = json.loads(p["durum_json"])
        ok(p["durum"] == "kapali" and p["cikis_neden"] == "trader_kapatti",
           f"kapanış bayat satırla ezilmedi ({p['durum']}, {p['cikis_neden']})")
        ok(all(k.get("b") for k in dj["kollar"].values()), "bütün kollar kapalı kaldı")
        ok(not lab._okuma and not lab._kirli, "tur sonunda işaretler temizlendi")

        # ---- 3. sonraki tur normal (kirli kümesi taşınmaz)
        lab.acik = asil
        m.hl.mids["BTC"] = 60.0                       # −%40 × 5: kollar kapanır, satır yazılır
        await lab.izle()
        ok(abs(poz(m, "BTC")["son_fiyat"] - 60.0) < 1e-9, "sonraki tur satırı yeniden işledi")


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
