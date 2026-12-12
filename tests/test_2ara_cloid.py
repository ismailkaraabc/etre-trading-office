r"""2 Ara: HL emir kimliği (cloid) ve başıboş bot emri taraması (hl/borsa.py). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_cloid.py"""
from __future__ import annotations

import asyncio
import re
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.hl import borsa as HB  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class HLs:
    def __init__(self, acik=None):
        self.acik = acik or []

    async def mid(self, coin):
        return 100.0

    async def info(self, g):
        assert g["type"] == "frontendOpenOrders"
        return self.acik


class Cz:
    adres = "0xbiz"
    hesap = None


def borsa(gonder, acik=None):
    b = HB.Borsa(Cz(), HLs(acik))
    b.evren = {"AAA": (0, 1, 5), "BBB": (1, 1, 5)}
    b.gonderilen = []

    async def _g(eylem, imza, nonce):
        b.gonderilen.append(eylem)
        return gonder(eylem, b)
    b._gonder = _g
    HB.l1_imza = lambda h, e, n: {}
    return b


DOLDU = {"status": "ok", "response": {"data": {"statuses": [{"filled": {"totalSz": "1.0", "avgPx": "100"}}]}}}


async def kos():
    c = HB.yeni_cloid()
    ok(re.fullmatch(r"0x[0-9a-f]{32}", c) and c.startswith(HB.CLOID_ONEK), f"cloid biçimi 16 bayt hex, önekli ({c})")
    ok(HB.yeni_cloid() != c, "her emirde yeni cloid")
    b = borsa(lambda e, b: DOLDU)
    r = await b.piyasa("AAA", True, 1.0)
    o = b.gonderilen[0]["orders"][0]
    ok(list(o)[-1] == "c" and o["c"] == r["cloid"], f"IOC emrinde cloid SON alan (SDK sırası) ve sonuçta döner ({list(o)})")

    def red(e, b):
        if "c" in e["orders"][0]:
            raise RuntimeError("HL borsa: Invalid cloid")
        return DOLDU
    b = borsa(red)
    r = await b.piyasa("AAA", True, 1.0)
    ok(r["durum"] == "tamam" and len(b.gonderilen) == 2 and "c" not in b.gonderilen[1]["orders"][0] and not b.cloid_acik,
       "borsa cloid'i reddederse kimliksiz yeniden gönderilir, cloid kapanır")
    await b.piyasa("AAA", True, 1.0)
    ok("c" not in b.gonderilen[2]["orders"][0], "kapandıktan sonra cloid eklenmez")

    def baska_red(e, b):
        raise RuntimeError("HL borsa: Insufficient margin")
    b = borsa(baska_red)
    try:
        await b.piyasa("AAA", True, 1.0)
        ok(False, "başka ret yükselmeli")
    except RuntimeError:
        ok(len(b.gonderilen) == 1 and b.cloid_acik, "cloid dışı ret yeniden gönderilmez")

    now = time.time() * 1000
    acik = [{"coin": "AAA", "oid": 1, "cloid": HB.CLOID_ONEK + "a" * 24, "timestamp": now - 120_000},   # eski bot emri -> iptal
            {"coin": "AAA", "oid": 2, "cloid": HB.CLOID_ONEK + "b" * 24, "timestamp": now - 5_000},     # taze -> kalır
            {"coin": "BBB", "oid": 3, "cloid": HB.CLOID_ONEK + "c" * 24, "timestamp": now - 120_000},   # uçuşta coin -> kalır
            {"coin": "AAA", "oid": 4, "cloid": None, "timestamp": now - 120_000},                       # elle emir -> dokunma
            {"coin": "AAA", "oid": 5, "cloid": "0x" + "1" * 32, "timestamp": now - 120_000}]            # başka kimlik -> dokunma
    b = borsa(lambda e, b: {"status": "ok", "response": {"data": {"statuses": ["success"]}}}, acik)
    n, yab = await b.basibos_emir_temizle(60.0, {"BBB"})
    iptaller = [x["cancels"][0]["o"] for x in b.gonderilen if x["type"] == "cancel"]
    ok(n == 1 and iptaller == [1] and yab == 2, f"yalnız eski, önekli, uçuşta olmayan bot emri iptal ({iptaller}, yabancı {yab})")


asyncio.run(kos())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
