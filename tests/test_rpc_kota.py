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

    # 12 Kas: ikinci sağlayıcının yedek ucu (anahtar.rpc2_ek) — etkin ucun aylık kotası dolunca sıradakine geçilir
    from etre2.zincir.rpc import UcSecici
    gelen2 = []

    def isle2(req: httpx.Request):
        gelen2.append(req.url.host)
        if req.url.host == "eski.test":
            return httpx.Response(403, text="You've reached your monthly quota of Request Units")
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": 7})

    uc = UcSecici(lambda: ["https://eski.test/a", " https://yeni.test/b ", ""], Rpc.AYLIK_KOTA_SN)
    r2 = Rpc(uc.url, "rpc2", rps=100, yedek="https://yedek.test")
    await r2.c.aclose()
    r2.c = httpx.AsyncClient(transport=httpx.MockTransport(isle2))
    gecis = []

    def bildir(neden):
        onceki = uc.aktif
        if uc.doldu(r2.kota_url):
            r2.kota_ts = 0.0
            if uc.aktif != onceki:
                gecis.append(neden)
    r2.kota_bildir = bildir
    ok(uc.url() == "https://eski.test/a", "ilk uç birincil")
    ok(await r2.call("getSlot") == 7, "birincil uç kota yanıtı verince istek yine sonuç aldı")
    ok(len(gecis) == 1 and not r2.kota_dolu() and uc.url() == "https://yeni.test/b", f"yedek uca geçildi ({uc.url()})")
    gelen2.clear()
    ok(await r2.call("getSlot") == 7 and gelen2 == ["yeni.test"], f"sonraki istek doğrudan yedek uca ({gelen2})")
    r2.kota_isaretle("geç gelen eski yanıt", Rpc.AYLIK_KOTA_SN, url="https://eski.test/a")
    ok(not r2.kota_dolu() and uc.url() == "https://yeni.test/b", "eski uca ait geç kota yanıtı yeni ucu doldurmaz")
    r2.kota_isaretle("yeni uç da doldu", Rpc.AYLIK_KOTA_SN, url="https://yeni.test/b")
    ok(r2.kota_dolu() and len(gecis) == 1, "bütün uçlar dolunca sağlayıcı kota dolu sayılır")
    ok(len(uc.dolu) == 2 and all(len(k) == 12 for k in uc.dolu), "dolu kaydı uç özetiyle tutulur (adres yazılmaz)")
    uc.dolu[UcSecici.ozet("https://eski.test/a")] = 0.0
    ok(uc.url() == "https://eski.test/a", "süresi dolan birincil uç yeniden kullanılabilir")
    await r2.kapat()


asyncio.run(ana())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
