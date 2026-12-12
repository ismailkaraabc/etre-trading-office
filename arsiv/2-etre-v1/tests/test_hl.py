"""Hyperliquid istemcisi: ağırlık bütçesi (kayan pencere), 429 yeniden deneme, hata sayımı, WS kullanıcı listesi (ağ yok)."""
import asyncio
import json
import time

from _ortak import check, bitir
from etre import hl as hlmod


class Resp:
    def __init__(self, code, body):
        self.status_code, self._b, self.text = code, body, json.dumps(body)

    def json(self):
        return self._b


class FakeClient:
    def __init__(self, script):
        self.script, self.posts = list(script), []

    async def post(self, url, content=None):
        self.posts.append(json.loads(content))
        return self.script.pop(0) if self.script else Resp(200, {})


h = hlmod.HL(lambda: "u", lambda: "lb", lambda: 50)
h.client = FakeClient([Resp(200, {"a": 1})])
r = asyncio.run(h.info({"type": "allMids"}))
check("info cevap", r == {"a": 1} and h.calls == 1 and h.weight_min == 2)
h.client = FakeClient([Resp(429, {}), Resp(200, {"ok": 1})])
r = asyncio.run(h.info({"type": "allMids"}))
check("429 sonra yeniden", r == {"ok": 1} and h.limited == 1)
h.client = FakeClient([Resp(500, {}), Resp(500, {}), Resp(500, {})])
try:
    asyncio.run(h.info({"type": "allMids"}, tries=3))
    check("hata fırlatır", False)
except RuntimeError:
    check("hata fırlatır", h.errors == 1)


async def budget():
    hh = hlmod.HL(lambda: "u", lambda: "lb", lambda: 25)
    hh.client = FakeClient([Resp(200, {}) for _ in range(10)])
    t0 = time.monotonic()
    await hh.info({"type": "clearinghouseState", "user": "x"})   # 2
    await hh.info({"type": "portfolio", "user": "x"})            # 20 -> 22
    # bir sonraki 20'lik istek bütçeyi (25) aşar: beklemesi gerekir -> 0,2 sn+ gecikme
    task = asyncio.create_task(hh.info({"type": "portfolio", "user": "y"}))
    await asyncio.sleep(0.1)
    waiting = not task.done()
    hh._sent.clear()                                            # pencereyi boşalt: istek geçsin
    await task
    return waiting, time.monotonic() - t0

waiting, dt = asyncio.run(budget())
check("bütçe aşımında bekler", waiting)
check("pencere boşalınca devam", dt < 6)
ws = hlmod.HLWs(lambda: "wss://x", lambda u, f: None)
ws.set_users(["0xA", "0xB"] + [f"0x{i}" for i in range(20)])
check("WS en çok 10 kullanıcı, küçük harf", len(ws.users) == 10 and ws.users[0] == "0xa")
check("resub bayrağı", ws._resub.is_set())
bitir()
