"""15 Kas: FOMO akışı başka mesajlar gelse de Solana alarmı kesilince yeniden bağlanmalı (yerel sahte WS sunucusu)."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import etre2.fomo as F  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Ayar(dict):
    def get(self, k, v=None):
        return {"anahtar.fomo_api_key": "test"}.get(k, v)


async def senaryo(solana: bool) -> dict:
    durum = {"baglanti": 0}

    async def sunucu(ws):
        durum["baglanti"] += 1
        await ws.send(json.dumps({"type": "welcome", "delaySeconds": 0}))
        try:
            for i in range(200):
                if solana and i % 3 == 0:
                    m = {"type": "alert", "alertType": "buy", "chain": "solana", "tokenAddress": f"T{i}"}
                else:
                    m = {"type": "alert", "alertType": "buy", "chain": "base", "tokenAddress": f"B{i}"}   # Solana değil
                await ws.send(json.dumps(m))
                await asyncio.sleep(0.03)
        except Exception:  # noqa: BLE001
            pass
        await ws.wait_closed()

    s = await websockets.serve(sunucu, "127.0.0.1", 0)
    eski = F.WS
    F.WS = f"ws://127.0.0.1:{s.sockets[0].getsockname()[1]}"
    gelen = []

    async def cb(a):
        gelen.append(a["tokenAddress"])

    fa = F.FomoAkis(Ayar(), cb)
    fa.SESSIZ_SN = 0.4
    fa._gecikmeli = {}
    fa._gecikmeli_yaz = lambda: None
    g = asyncio.create_task(fa.calis())
    await asyncio.sleep(1.6)
    g.cancel()
    try:
        await g
    except (asyncio.CancelledError, Exception):  # noqa: BLE001
        pass
    F.WS = eski
    s.close()
    await s.wait_closed()
    return {"sessiz": fa.sessiz, "baglanti": durum["baglanti"], "gelen": len(gelen), "alarm": fa.alarm}


async def ana():
    r = await senaryo(solana=False)
    ok(r["sessiz"] >= 1 and r["baglanti"] >= 2, f"yalnız başka zincir mesajı gelirken yeniden bağlandı ({r})")
    ok(r["gelen"] == 0, "Solana dışı alarm işlenmedi")
    r = await senaryo(solana=True)
    ok(r["sessiz"] == 0 and r["baglanti"] == 1 and r["gelen"] > 5, f"Solana alarmı akarken bağlantı korundu ({r})")


asyncio.run(ana())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
