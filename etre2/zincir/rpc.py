"""Solana JSON-RPC istemcisi: sağlayıcı bölüşümü, saatlik bütçe sayacı, 429 soğuması, arka plan hız sınırı.

Sağlayıcılar (ücretsiz katmanlar):
  * ana (Helius)    : gönderim, onay, getSignaturesForAddress, getTokenAccountsByOwner, ana oda izleme.
  * ikinci (Chainstack): getTransaction, getBalance, getMultipleAccounts, getAccountInfo, aday izleme.
  * genel (api.mainnet-beta): son çare yedek; arşiv istekleri (yavaş, 2 istek/sn).
"""
from __future__ import annotations

import asyncio
import logging
import random
import time
from collections import Counter, deque

import httpx

log = logging.getLogger("rpc")
GENEL = "https://api.mainnet-beta.solana.com"

IKINCIYE = frozenset({"getTransaction", "getBalance", "getMultipleAccounts", "getAccountInfo", "getSlot",
                      "getBlockHeight", "getLatestBlockhash", "simulateTransaction"})


class RpcHata(Exception):
    pass


class Rpc:
    def __init__(self, url_fn, ad: str, rps: float = 8.0, yedek: str | None = GENEL):
        self.url_fn, self.ad, self.yedek = url_fn, ad, yedek
        self.c = httpx.AsyncClient(timeout=httpx.Timeout(20, connect=8), limits=httpx.Limits(max_connections=20))
        self.rps = rps
        self._son: deque = deque(maxlen=400)
        self.soguma = 0.0
        self.sayac: deque = deque()          # (ts, method)
        self.hata = Counter()
        self._id = 0
        self.kota_ts = 0.0                   # 25 Eki: aylık kota doldu ('max usage') -> KOTA_SN boyunca kullanılmaz
        self.kota_bildir = None              # kota ilk dolduğunda çağrılır (motor: olay/Telegram uyarısı)

    KOTA_SN = 3600.0

    def kota_dolu(self) -> bool:
        return time.time() - self.kota_ts < self.KOTA_SN

    def kota_isaretle(self, neden: str):
        yeni = not self.kota_dolu()
        self.kota_ts = time.time()
        if yeni:
            log.warning("%s kotası dolu (%s): %d dk yedek sağlayıcı kullanılacak", self.ad, neden, self.KOTA_SN // 60)
            if self.kota_bildir:               # günde-bir sınırı çağıranda (motor: veritabanında, yeniden başlatmaya dayanıklı)
                try:
                    self.kota_bildir(neden)
                except Exception:  # noqa: BLE001
                    log.exception("kota bildirimi")

    def saatlik(self) -> int:
        cut = time.time() - 3600
        while self.sayac and self.sayac[0][0] < cut:
            self.sayac.popleft()
        return len(self.sayac)

    def yontemler(self) -> dict:
        self.saatlik()
        return dict(Counter(m for _, m in self.sayac).most_common(8))

    async def _hiz(self):
        """Saniyede rps'i aşma (kayan pencere)."""
        while True:
            now = time.monotonic()
            while self._son and now - self._son[0] > 1.0:
                self._son.popleft()
            if len(self._son) < self.rps and now >= self.soguma:
                self._son.append(now)
                return
            await asyncio.sleep(max(0.02, self.soguma - now if now < self.soguma else 0.05))

    async def call(self, method: str, params: list | None = None, tries: int = 3):
        url = self.url_fn() or self.yedek
        if self.kota_dolu() and self.yedek:
            url = self.yedek
        if not url:
            raise RpcHata(f"{self.ad}: RPC adresi yok")
        son = None
        for i in range(tries):
            await self._hiz()
            hedef = url if (i < tries - 1 or not self.yedek) else self.yedek
            self._id += 1
            try:
                self.sayac.append((time.time(), method))
                r = await self.c.post(hedef, json={"jsonrpc": "2.0", "id": self._id, "method": method,
                                                   "params": params or []})
                if r.status_code == 429:
                    if "max usage" in r.text[:200].lower():
                        self.kota_isaretle("HTTP 429 max usage")
                        if self.yedek:
                            url = self.yedek
                    ra = float(r.headers.get("retry-after") or 0) or (1.0 + i)
                    self.soguma = time.monotonic() + min(10.0, ra)
                    self.hata["429"] += 1
                    son = "HTTP 429"
                    continue
                if r.status_code >= 500:
                    son = f"HTTP {r.status_code}"
                    await asyncio.sleep(0.4 * (i + 1))
                    continue
                j = r.json()
                if "error" in j:
                    e = j["error"]
                    msg = e.get("message") if isinstance(e, dict) else str(e)
                    if isinstance(e, dict) and e.get("code") in (-32005, -32429):
                        self.soguma = time.monotonic() + 2
                        son = msg
                        continue
                    raise RpcHata(f"{method}: {msg}")
                return j.get("result")
            except (httpx.HTTPError, ValueError) as e:
                son = f"{type(e).__name__}"
                self.hata[type(e).__name__] += 1
                await asyncio.sleep(0.3 * (i + 1) + random.random() * 0.2)
        raise RpcHata(f"{self.ad} {method}: {son}")

    async def tx(self, imza: str, tries: int = 5) -> dict | None:
        # 22 Eki: FOMO uygulaması işlemleri sürüm 1 (ücreti AgmLJB… öder, USDC ile takas); 0 ile istenince RPC hata
        # dönüyordu -> bu cüzdanlar zincirde görünmüyordu (85 trader yalnız akıştan). jsonParsed yapısı aynı.
        for i in range(tries):
            try:
                r = await self.call("getTransaction", [imza, {"encoding": "jsonParsed", "commitment": "confirmed",
                                                               "maxSupportedTransactionVersion": 1}], tries=2)
            except RpcHata:
                r = None
            if r:
                return r
            await asyncio.sleep(0.6 * (i + 1))
        return None

    async def kapat(self):
        await self.c.aclose()


class Bolusum:
    """Yöntemi uygun sağlayıcıya yönlendirir. ikinci yoksa her şey ana sağlayıcıya gider."""

    def __init__(self, ana: Rpc, ikinci: Rpc | None, arsiv: Rpc | None = None):
        self.ana, self.ikinci, self.arsiv = ana, ikinci, arsiv

    def _sec(self, method: str, arka: bool) -> Rpc:
        if self.ikinci and self.ikinci.url_fn() and method in IKINCIYE:
            return self.ikinci
        if self.ana.kota_dolu() and self.ikinci and self.ikinci.url_fn() and method != "getSignaturesForAddress":
            return self.ikinci                 # ana sağlayıcının kotası dolu: her şey ikinciye (Chainstack imza sorgusunu reddeder)
        if arka and self.arsiv and method == "getSignaturesForAddress":
            return self.arsiv
        return self.ana

    async def call(self, method: str, params: list | None = None, tries: int = 3, arka: bool = False):
        return await self._sec(method, arka).call(method, params, tries)

    async def tx(self, imza: str, tries: int = 5):
        return await (self.ikinci if self.ikinci and self.ikinci.url_fn() else self.ana).tx(imza, tries)

    def durum(self) -> dict:
        d = {"ana": self.ana.saatlik(), "ana_yontem": self.ana.yontemler()}
        if self.ikinci:
            d["ikinci"] = self.ikinci.saatlik()
        if self.arsiv:
            d["genel"] = self.arsiv.saatlik()
        return d

    async def kapat(self):
        for r in {id(x): x for x in (self.ana, self.ikinci, self.arsiv) if x}.values():
            await r.kapat()


def ws_adresi(http_url: str) -> str:
    if not http_url:
        return ""
    return http_url.replace("https://", "wss://").replace("http://", "ws://")
