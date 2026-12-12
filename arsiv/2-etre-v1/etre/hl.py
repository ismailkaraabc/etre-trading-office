"""Hyperliquid istemcisi (salt-okunur, anahtarsız): info uç noktası + liderlik tablosu + WebSocket.

Resmi sınır: IP başına dakikada 1200 ağırlık (l2Book/allMids/clearinghouseState 2; diğer info istekleri 20;
dolum/funding listeleri + her 20 öğe için ek). Burada kayan pencereli bütçe (ayar lab2.weight_per_min) ile
istekler sıraya alınır; 429'da bekler. Liderlik tablosu ~40 MB JSON (47 bin cüzdan) - 6 saatte bir indirilir.
Doğrulanmış cevap şekilleri (15 Ekim 2026): bkz. tests/test_hl.py içindeki örnekler.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque

import httpx

log = logging.getLogger("hl")

WEIGHT = {"l2Book": 2, "allMids": 2, "clearinghouseState": 2, "orderStatus": 2}
LIST_TYPES = {"userFills", "userFillsByTime", "fundingHistory", "userFunding", "candleSnapshot"}


def w_of(body: dict, n_items: int = 0) -> int:
    t = body.get("type")
    base = WEIGHT.get(t, 20)
    if t in LIST_TYPES:
        per = 60 if t == "candleSnapshot" else 20
        base += n_items // per
    return base


class HL:
    def __init__(self, info_url_fn, lb_url_fn, budget_fn, ws_url_fn=None):
        self.info_url_fn, self.lb_url_fn, self.budget_fn, self.ws_url_fn = info_url_fn, lb_url_fn, budget_fn, ws_url_fn
        self.client = httpx.AsyncClient(timeout=30, headers={"Content-Type": "application/json"})
        self._sent: deque = deque()       # (monotonic, ağırlık)
        self._lock = asyncio.Lock()
        self.calls = 0
        self.errors = 0
        self.limited = 0
        self.last_error: str | None = None
        self.weight_min = 0

    # ---------------------------------------------------------------- bütçe
    async def _slot(self, w: int):
        while True:
            async with self._lock:
                now = time.monotonic()
                while self._sent and self._sent[0][0] <= now - 60:
                    self._sent.popleft()
                used = sum(x[1] for x in self._sent)
                if used + w <= int(self.budget_fn()):
                    self._sent.append((now, w))
                    self.weight_min = used + w
                    return
                self.weight_min = used
                oldest = self._sent[0][0] if self._sent else now
                wait = max(0.2, oldest + 60 - now)
            await asyncio.sleep(min(wait, 5.0))

    async def info(self, body: dict, expect_items: int = 0, tries: int = 3):
        await self._slot(w_of(body, expect_items))
        last = None
        for i in range(tries):
            self.calls += 1
            try:
                r = await self.client.post(self.info_url_fn(), content=json.dumps(body))
            except httpx.HTTPError as e:
                last = f"{type(e).__name__}"
                await asyncio.sleep(1 + i)
                continue
            if r.status_code == 429:
                self.limited += 1
                await asyncio.sleep(3 + 3 * i)
                continue
            if r.status_code != 200:
                last = f"HTTP {r.status_code} {r.text[:80]}"
                await asyncio.sleep(1 + i)
                continue
            try:
                return r.json()
            except ValueError:
                last = "json"
                continue
        self.errors += 1
        self.last_error = last
        raise RuntimeError(f"HL {body.get('type')}: {last}")

    # ---------------------------------------------------------------- piyasa
    async def meta_ctx(self, dex: str | None = None) -> tuple[list[dict], list[dict]]:
        """dex=None ana perp'ler; dex='xyz' gibi HIP-3 borsası (coin adları 'xyz:DELL' biçiminde gelir)."""
        m = await self.info({"type": "metaAndAssetCtxs", "dex": dex} if dex else {"type": "metaAndAssetCtxs"})
        return m[0]["universe"], m[1]

    async def all_mids(self) -> dict:
        return await self.info({"type": "allMids"})

    async def predicted_fundings(self) -> list:
        return await self.info({"type": "predictedFundings"})

    async def funding_history(self, coin: str, start_ms: int, end_ms: int | None = None) -> list[dict]:
        body = {"type": "fundingHistory", "coin": coin, "startTime": int(start_ms)}
        if end_ms:
            body["endTime"] = int(end_ms)
        return await self.info(body, 24)

    async def l2(self, coin: str) -> dict:
        return await self.info({"type": "l2Book", "coin": coin})

    async def candles(self, coin: str, interval: str, start_ms: int, end_ms: int | None = None) -> list[dict]:
        return await self.info({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval, "startTime": int(start_ms),
                                                                 "endTime": int(end_ms or time.time() * 1000)}}, 300)

    # ---------------------------------------------------------------- kullanıcı
    async def state(self, user: str, dex: str | None = None) -> dict:
        """dex=None ana perp'ler; dex='xyz' HIP-3 borsasındaki pozisyonlar (ayrı çağrı, aynı ağırlık 2)."""
        body = {"type": "clearinghouseState", "user": user}
        if dex:
            body["dex"] = dex
        return await self.info(body)

    async def fills_since(self, user: str, start_ms: int, end_ms: int | None = None) -> list[dict]:
        body = {"type": "userFillsByTime", "user": user, "startTime": int(start_ms)}
        if end_ms:
            body["endTime"] = int(end_ms)
        return await self.info(body, 100)

    async def fills(self, user: str) -> list[dict]:
        return await self.info({"type": "userFills", "user": user}, 400)

    async def funding(self, user: str, start_ms: int) -> list[dict]:
        return await self.info({"type": "userFunding", "user": user, "startTime": int(start_ms)}, 50)

    async def portfolio(self, user: str) -> dict:
        p = await self.info({"type": "portfolio", "user": user})
        return dict(p) if isinstance(p, list) else (p or {})

    async def open_orders(self, user: str) -> list[dict]:
        return await self.info({"type": "frontendOpenOrders", "user": user})

    # ---------------------------------------------------------------- liderlik tablosu
    async def leaderboard(self) -> list[dict]:
        """Ham satırlar: {ethAddress, accountValue, windowPerformances [[win, {pnl, roi, vlm}]...], displayName}"""
        r = await self.client.get(self.lb_url_fn(), timeout=120)
        r.raise_for_status()
        j = r.json()
        return j.get("leaderboardRows") if isinstance(j, dict) else j

    async def aclose(self):
        await self.client.aclose()


def lb_row(row: dict) -> dict:
    """Liderlik satırını düzleştir: {addr, name, acct, day/week/month/all: {pnl, roi, vlm}}."""
    out = {"addr": (row.get("ethAddress") or "").lower(), "name": row.get("displayName"),
           "acct": float(row.get("accountValue") or 0)}
    for win, d in row.get("windowPerformances") or []:
        out[win] = {"pnl": float(d.get("pnl") or 0), "roi": float(d.get("roi") or 0), "vlm": float(d.get("vlm") or 0)}
    return out


def fill_kind(f: dict) -> tuple[str, str]:
    """dir alanı -> (eylem: open|close|flip, yön: long|short). Örn 'Open Long', 'Close Short', 'Long > Short'."""
    d = str(f.get("dir") or "")
    if ">" in d:
        a, b = [x.strip().lower() for x in d.split(">")]
        return "flip", b
    parts = d.lower().split()
    if len(parts) >= 2:
        return ("open" if parts[0] == "open" else "close"), parts[1]
    side = "long" if f.get("side") == "B" else "short"
    return "open", side


def portfolio_dd(pf: dict, win: str = "month") -> float | None:
    """Hesap değeri serisinden azami düşüş (0-1)."""
    d = (pf or {}).get(win) or {}
    hist = d.get("accountValueHistory") or []
    peak, dd = 0.0, 0.0
    for _, v in hist:
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        peak = max(peak, v)
        if peak > 0:
            dd = max(dd, 1 - v / peak)
    return dd if hist else None


class HLWs:
    """WebSocket: allMids + en çok 10 kullanıcı için userFills (resmi sınır 10 benzersiz kullanıcı / IP)."""

    def __init__(self, url_fn, on_fill, on_mids=None):
        self.url_fn, self.on_fill, self.on_mids = url_fn, on_fill, on_mids
        self.users: list[str] = []
        self.connected = False
        self.msgs = 0
        self.reconnects = 0
        self._resub = asyncio.Event()

    def set_users(self, users: list[str]):
        new = [u.lower() for u in users][:10]
        if new != self.users:
            self.users = new
            self._resub.set()

    async def run(self):
        import websockets
        backoff = 2
        while True:
            try:
                async with websockets.connect(self.url_fn(), ping_interval=20, ping_timeout=30, max_size=None) as ws:
                    self.connected = True
                    subs: set = set()

                    async def sub_all():
                        await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "allMids"}}))
                        for u in self.users:
                            if u not in subs:
                                await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "userFills", "user": u}}))
                                subs.add(u)
                                await asyncio.sleep(0.1)
                        for u in list(subs):
                            if u not in self.users:
                                await ws.send(json.dumps({"method": "unsubscribe", "subscription": {"type": "userFills", "user": u}}))
                                subs.discard(u)
                    await sub_all()
                    self._resub.clear()
                    backoff = 2
                    while True:
                        if self._resub.is_set():
                            self._resub.clear()
                            await sub_all()
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=2)
                        except asyncio.TimeoutError:
                            continue
                        self.msgs += 1
                        try:
                            m = json.loads(raw)
                        except ValueError:
                            continue
                        ch = m.get("channel")
                        if ch == "userFills":
                            d = m.get("data") or {}
                            if not d.get("isSnapshot"):
                                await self.on_fill(str(d.get("user") or "").lower(), d.get("fills") or [])
                        elif ch == "allMids" and self.on_mids:
                            await self.on_mids(((m.get("data") or {}).get("mids")) or {})
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                self.connected = False
                self.reconnects += 1
                log.warning("HL WebSocket koptu (%s), %ss sonra yeniden", type(e).__name__, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)
