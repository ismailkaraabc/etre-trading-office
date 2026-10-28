"""RPC kota testleri (25 Eki): Helius aylık kotası dolunca ('max usage reached') sağlayıcı 1 saat 'kota dolu' sayılır,
istekler yedeğe / ikinci sağlayıcıya gider, bildirim bir kez yapılır; ana oda izleyicisinin WS adresi yedeğe geçer.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_rpc_kota.py"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.rpc import Bolusum, Rpc  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def ana():
    gelen = []

    def isle(req: httpx.Request):
        gelen.append(req.url.host)
        if req.url.host == "helius.test":
            return httpx.Response(429, text="max usage reached")
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": 42})

    tasima = httpx.MockTransport(isle)
    h = Rpc(lambda: "https://helius.test/?k=1", "helius", rps=100, yedek="https://yedek.test")
    c2 = Rpc(lambda: "https://ikinci.test", "rpc2", rps=100)
    for r in (h, c2):
        await r.c.aclose()
        r.c = httpx.AsyncClient(transport=tasima)
    bildirim = []
    h.kota_bildir = bildirim.append
    ok(await h.call("getSignaturesForAddress", ["x"]) == 42, "kota dolu yanıtında yedeğe geçip sonuç aldı")
    ok(h.kota_dolu() and len(bildirim) == 1, "kota dolu işaretlendi, bir kez bildirildi")
    gelen.clear()
    await h.call("getSignaturesForAddress", ["x"])
    ok(gelen == ["yedek.test"], f"kota dolu iken Helius'a hiç gidilmedi ({gelen})")
    h.kota_isaretle("tekrar")
    ok(len(bildirim) == 1, "kota süresi içinde ikinci bildirim yok")
    h.kota_ts = 0
    h.kota_isaretle("süre bitti, yine dolu")
    ok(len(bildirim) == 2, "kota yeniden dolunca çağırana bildirilir (günde-bir sınırı motorda)")
    b = Bolusum(h, c2)
    ok(b._sec("getTokenAccountsByOwner", False) is c2, "kota dolu: ana yöntemler ikinciye")
    ok(b._sec("getSignaturesForAddress", False) is h, "imza sorgusu ikinciye gitmez (yedeğe düşer)")
    h.kota_ts = 0
    ok(not h.kota_dolu() and b._sec("getTokenAccountsByOwner", False) is h, "süre bitince ana sağlayıcıya dönüş")
    for r in (h, c2):
        await r.kapat()


asyncio.run(ana())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
