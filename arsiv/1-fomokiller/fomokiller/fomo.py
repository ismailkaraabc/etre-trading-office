"""fomoapi.io: canlı akış (yedek + doğrulama + aday keşfi) ve REST (liderlik tablosu, trader geçmişi).

Akış alım için KULLANILMAZ (15-30 sn geç gelir); zincirden yakalanan işlemleri doğrulamak, zincirin kaçırdığı
SATIŞLARI yakalamak ve Solana'da aktif trader'ları saymak için kullanılır.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import Counter, deque

import httpx

log = logging.getLogger("fomo")


class FomoApi:
    def __init__(self, cfg):
        self.cfg = cfg
        self.client = httpx.AsyncClient(timeout=45)
        self.credits_left: int | None = None

    async def get(self, path: str, **params):
        key = self.cfg.keys.fomo_api_key
        if not key:
            raise RuntimeError("fomoapi.io anahtarı yok")
        for attempt in range(3):
            r = await self.client.get(f"{self.cfg.endpoints.fomo_api}{path}", params=params or None,
                                      headers={"Authorization": f"Bearer {key}"})
            left = r.headers.get("x-credits-remaining")
            if left and left.isdigit():
                self.credits_left = int(left)
            if r.status_code == 503 and attempt < 2:  # yavaş okuma, ücret alınmaz: tekrar dene
                await asyncio.sleep(3 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()

    async def leaderboard(self, window: str = "7d", limit: int = 150) -> list[dict]:
        j = await self.get(f"/v2/leaderboard/{window}", limit=limit)
        return j.get("traders") or []

    async def user(self, handle: str) -> dict:
        return await self.get(f"/v2/users/{handle}")

    async def holders(self, mint: str) -> list[dict]:
        """Token'ı ŞU AN tutan en büyük (≤50) FOMO trader'ı: handle, wallet.solana, costBasisUsd, pnlUsd, isDev
        (250 kredi). Kazanan token'larda büyük girip kârda olanları bulmak için (kadro yöneticisi)."""
        j = await self.get(f"/token/{mint}/holders")
        return (j or {}).get("holders") or [] if isinstance(j, dict) else []

    async def positions(self, handle: str, limit: int = 100) -> list[dict]:
        j = await self.get(f"/v2/users/{handle}/positions", limit=limit)
        if isinstance(j, dict):
            for k in ("positions", "trades", "data", "items"):
                if isinstance(j.get(k), list):
                    return j[k]
        return j if isinstance(j, list) else []

    async def aclose(self):
        await self.client.aclose()


class FomoFeed:
    """Genel akış. on_alert(alert) her alım/satım alarmı için çağrılır. Solana aktivitesini trader bazında sayar."""

    def __init__(self, cfg, on_alert):
        self.cfg, self.on_alert = cfg, on_alert
        self.connected = False
        self.delay: int | None = None
        self.alerts = 0
        self.last_alert: float | None = None
        self.sol_activity: deque = deque()  # (ts, handle, usd)

    def solana_activity(self, hours: float = 24) -> list[tuple[str, int, float]]:
        cutoff = time.time() - hours * 3600
        while self.sol_activity and self.sol_activity[0][0] < cutoff:
            self.sol_activity.popleft()
        n, v = Counter(), Counter()
        for _, h, usd in self.sol_activity:
            n[h] += 1
            v[h] += usd or 0
        return [(h, c, v[h]) for h, c in n.most_common()]

    async def run(self):
        import websockets
        backoff = 1
        while True:
            key = self.cfg.keys.fomo_api_key
            if not key:
                await asyncio.sleep(30)
                continue
            try:
                async with websockets.connect(f"{self.cfg.endpoints.fomo_ws}?key={key}", ping_interval=20,
                                              ping_timeout=30, max_size=None) as ws:
                    self.connected, backoff = True, 1
                    async for raw in ws:
                        try:
                            a = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
                        if a.get("type") == "welcome":
                            self.delay = a.get("delaySeconds")
                            log.info("FOMO akışı bağlandı (gecikme: %s sn)", self.delay or 0)
                            continue
                        if a.get("type") != "alert" or a.get("alertType") not in ("buy", "sell"):
                            continue
                        self.alerts += 1
                        self.last_alert = time.time()
                        if str(a.get("chain")).lower() == "solana":
                            try:
                                usd = float(a.get("usdValue") or 0)
                            except (TypeError, ValueError):
                                usd = 0.0
                            self.sol_activity.append((time.time(), a.get("trader") or "?", usd))
                        try:
                            await self.on_alert(a)
                        except Exception:  # noqa: BLE001
                            log.exception("akış alarmı işlenemedi")
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                self.connected = False
                msg = str(e).replace(key, "***")
                log.warning("FOMO akışı koptu (%s: %s), %ss sonra yeniden", type(e).__name__, msg[:100], backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)
