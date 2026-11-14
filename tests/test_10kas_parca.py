"""10 Kas akşam: Chainstack aylık kotası doldu (HTTP 403 'monthly quota'), aday izleyici 11:33'ten beri bağlanamıyordu.
- Rpc: 403 / -32005 'monthly quota' yanıtı kota sayılır (6 sa), istek hemen yedeğe gider, yedekte hız ≤ YEDEK_RPS.
- Izleyici: herkese açık WS bağlantı başına 100 abonelik denemesinden sonra 1013 ile keser -> cüzdanlar parçalara bölünür;
  sağlayıcı 403 verince kota_fn çağrılır, ws_fn yedeğe döner, abonelikler yedekte parçalı kurulur.
Yerel sahte sunucular (ağ yok). Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_10kas_parca.py"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx
import websockets

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.izleyici import Izleyici  # noqa: E402
from etre2.zincir.rpc import Rpc  # noqa: E402

GECEN, KALAN = 0, []
KOTA = "You've reached your monthly quota of Request Units (RUs). To continue using our services, either upgrade"


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def rpc_testleri():
    gelen = []

    def isle(req: httpx.Request):
        gelen.append(req.url.host)
        if req.url.host == "cs.test":
            return httpx.Response(403, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32005, "message": KOTA}})
        if req.url.host == "cs2.test":                 # 200 gövdede kota hatası
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32005, "message": KOTA}})
        if req.url.host == "hiz.test":                 # sıradan hız sınırı: kota DEĞİL
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1,
                                             "error": {"code": -32005, "message": "rate limited"}})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": 7})

    tasima = httpx.MockTransport(isle)
    for host in ("cs.test", "cs2.test"):
        r = Rpc(lambda h=host: f"https://{h}/k", "rpc2", rps=100, yedek="https://yedek.test")
        await r.c.aclose()
        r.c = httpx.AsyncClient(transport=tasima)
        bildirim = []
        r.kota_bildir = bildirim.append
        gelen.clear()
        ok(await r.call("getTransaction", ["x"], tries=2) == 7, f"{host}: kota yanıtında yedekten sonuç")
        ok(gelen == [host, "yedek.test"], f"{host}: tek deneme, bekleme yok, yedeğe ({gelen})")
        ok(r.kota_dolu() and r.kota_sure == Rpc.AYLIK_KOTA_SN and len(bildirim) == 1, f"{host}: 6 sa kota + bir bildirim")
        gelen.clear()
        await r.call("getTransaction", ["x"])
        ok(gelen == ["yedek.test"], f"{host}: kota süresince ikinci sağlayıcıya gidilmez")
        await r.kapat()
    r = Rpc(lambda: "https://hiz.test/k", "rpc2", rps=100, yedek="https://yedek.test")
    await r.c.aclose()
    r.c = httpx.AsyncClient(transport=tasima)
    gelen.clear()
    await r.call("getSlot", [], tries=2)
    ok(not r.kota_dolu(), "sıradan -32005 hız sınırı kota sayılmaz")
    await r.kapat()
    ok(Rpc.kota_mesaji(KOTA) and not Rpc.kota_mesaji("Node is behind"), "kota metni tanıma")
    # yedekte hız tavanı
    r = Rpc(lambda: "https://cs.test/k", "rpc2", rps=100, yedek="https://yedek.test")
    r.kota_isaretle("test", Rpc.AYLIK_KOTA_SN)
    t0 = asyncio.get_running_loop().time()
    for _ in range(int(Rpc.YEDEK_RPS) * 2 + 1):
        await r._hiz()
    ok(asyncio.get_running_loop().time() - t0 >= 1.9, "kota dolu iken yedekte saniyede ≤ YEDEK_RPS istek")
    await r.kapat()


def parca_atama_testleri():
    iz = Izleyici("t", lambda: None, None, None, None)
    iz.cuzdanlar = {f"W{i}": "x" for i in range(250)}
    n = iz._parca_ata(80)
    say = {}
    for k in iz._atama.values():
        say[k] = say.get(k, 0) + 1
    ok(n == 4 and max(say.values()) <= 80 and len(iz._atama) == 250, f"250 cüzdan -> 4 parça, ≤80 ({say})")
    once = dict(iz._atama)
    for i in range(10):
        iz.cuzdanlar.pop(f"W{i}")
    iz.cuzdanlar.update({f"Y{i}": "x" for i in range(10)})
    iz._parca_ata(80)
    ok(all(iz._atama[a] == once[a] for a in iz.cuzdanlar if a in once), "liste değişince eski atamalar korunur")
    ok(all(iz._atama[f"Y{i}"] == 0 for i in range(10)), "yeni cüzdanlar boşalan parçaya")
    ok(iz._parca_ata(0) == 1 and set(iz._atama.values()) == {0}, "sınırsız sağlayıcıda tek parça")


async def ws_testi():
    """İlk sağlayıcı 403 (kota) döndürür; yedek bağlantı başına 100 abonelik denemesinden sonra 1013 ile keser."""
    durum = {"maks": 0, "abone": set(), "kes": 0}

    async def yedek(ws):
        n = 0
        async for ham in ws:
            m = json.loads(ham)
            if m.get("method") == "logsSubscribe":
                n += 1
                durum["maks"] = max(durum["maks"], n)
                if n > 100:
                    durum["kes"] += 1
                    await ws.close(1013, "Too many subscriptions attempted")
                    return
                durum["abone"].add(m["params"][0]["mentions"][0])
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": hash(ham) & 0xFFFFFF}))
            elif m.get("method") == "logsUnsubscribe":
                await ws.send(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": True}))

    def kota_red(conn, req):
        return conn.respond(403, KOTA + "\n")

    async def bos(ws):
        await ws.wait_closed()

    s1 = await websockets.serve(bos, "127.0.0.1", 0, process_request=kota_red)
    s2 = await websockets.serve(yedek, "127.0.0.1", 0)
    p1, p2 = s1.sockets[0].getsockname()[1], s2.sockets[0].getsockname()[1]
    ana, yd = f"ws://127.0.0.1:{p1}", f"ws://127.0.0.1:{p2}"
    kota = {"dolu": False, "n": 0}

    def ws_fn():
        return yd if kota["dolu"] else ana

    def kota_fn(neden):
        kota["dolu"] = True
        kota["n"] += 1

    iz = Izleyici("aday", ws_fn, None, None, None, abone_paket=50, abone_ara=0.01, kota_fn=kota_fn,
                  parca_fn=lambda url: 80 if url == yd else 0)
    iz.ayarla({f"C{i:03d}": "x" for i in range(250)})
    g = asyncio.create_task(iz.calis())
    for _ in range(100):
        await asyncio.sleep(0.1)
        if iz.bagli and iz.abone == 250:
            break
    ok(kota["n"] >= 1, "403 kota yanıtında kota_fn çağrıldı")
    ok(iz.bagli and iz.abone == 250, f"yedekte 250 cüzdanın hepsi abone (abone={iz.abone}, bagli={iz.bagli})")
    ok(durum["kes"] == 0 and durum["maks"] <= 80, f"hiçbir bağlantı 100 sınırına ulaşmadı (maks {durum['maks']})")
    d = iz.durum()
    ok(d["parca"] == 4 and d["parca_bagli"] >= 4, f"durum: 4 parça bağlı ({d['parca']}/{d['parca_bagli']})")
    # liste değişimi: 30 çıkar, 30 yeni ekle -> yalnız fark abone olur, toplam 250
    yeni = {f"C{i:03d}": "x" for i in range(30, 250)}
    yeni.update({f"N{i:02d}": "x" for i in range(30)})
    iz.ayarla(yeni)
    for _ in range(60):
        await asyncio.sleep(0.1)
        if iz.abone == 250 and all(f"N{i:02d}" in durum["abone"] for i in range(30)):
            break
    ok(iz.abone == 250 and all(f"N{i:02d}" in durum["abone"] for i in range(30)), f"liste değişimi uygulandı ({iz.abone})")
    ok(durum["kes"] == 0, "liste değişiminde de 100 sınırına ulaşılmadı (temiz yeniden bağlantı)")
    # sunucu bir bağlantıyı 1013 ile keserse istemci fark edip yeniden abone olmalı
    kopma0 = iz.kopma
    for c in list(s2.connections)[:1]:
        await c.close(1013, "try again later")
    for _ in range(80):
        await asyncio.sleep(0.1)
        if iz.kopma > kopma0 and iz.abone == 250 and iz.bagli:
            break
    ok(iz.kopma > kopma0 and iz.abone == 250 and iz.bagli, f"sunucu kesince yeniden bağlandı (kopma {iz.kopma - kopma0}, "
                                                           f"abone {iz.abone})")
    g.cancel()
    try:
        await g
    except asyncio.CancelledError:
        pass
    s1.close()
    s2.close()


async def donma_testi():
    """10 Kas 21:44: ws adresi boşken (kota dolu, yedek kapalı) parça döngüsü kurulu olayı temizlemiyor, olay döngüsünü hiç
    bırakmadan dönüyordu -> motor dondu. Adres boşken de olay döngüsü akmalı."""
    iz = Izleyici("aday", lambda: "", None, None, None, parca_fn=lambda url: 80 if url else 0)
    iz.ayarla({f"C{i}": "x" for i in range(200)})
    g = asyncio.create_task(iz.calis())
    tik = 0
    t0 = asyncio.get_running_loop().time()
    while asyncio.get_running_loop().time() - t0 < 2.0:
        await asyncio.sleep(0.05)
        tik += 1
        iz.ayarla({f"C{i}": "x" for i in range(200 + tik % 3)})     # liste değişimi olayı tekrar tekrar kurar
    ok(tik >= 25, f"adres boşken olay döngüsü akıyor ({tik} tik / 2 sn)")
    ok(not iz.bagli and iz.abone == 0, "adres boşken bağlı değil")
    g.cancel()
    try:
        await g
    except asyncio.CancelledError:
        pass


async def main():
    await rpc_testleri()
    parca_atama_testleri()
    await asyncio.wait_for(donma_testi(), 20)
    await asyncio.wait_for(ws_testi(), 60)


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
