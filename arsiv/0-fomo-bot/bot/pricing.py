"""Fiyat sağlayıcılar.

Tüm fiyat sağlayıcılar aynı arayüzü kullanır: buy(chain, mint, usd) / sell(chain, mint, tokens).

JupiterPricer (Solana): gerçek Jupiter quote'ları ("bu tutarı şimdi alsam/satsam ne olurdu",
  likidite ve fiyat etkisi dahil). Sadece OKUR, hiçbir işlem göndermez.
DexScreenerPricer (BNB, Base, Ethereum, Robinhood, Monad...): havuzun fiyatı ve likiditesinden
  sabit-çarpım (x*y=k) modeliyle TAHMİNİ fiyat/kayma hesaplar. Solana'daki kadar kesin değildir.
MockPricer: test ve demo için.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

import httpx

log = logging.getLogger("pricing")

USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


class QuoteError(Exception):
    """Rota yok / fiyat alınamadı."""


@dataclass
class BuyQuote:
    price_usd: float  # token başına efektif alış fiyatı
    tokens: float


@dataclass
class SellQuote:
    price_usd: float  # token başına efektif satış fiyatı
    proceeds_usd: float


class JupiterPricer:
    def __init__(self, quote_url: str, rpc_url: str, slippage_bps: int, min_interval: float = 0.3):
        self.quote_url = quote_url
        self.rpc_url = rpc_url
        self.slippage_bps = slippage_bps
        self.min_interval = min_interval
        self.client = httpx.AsyncClient(timeout=15)
        self._decimals: dict[str, int] = {}
        self._last = 0.0
        self._lock = asyncio.Lock()

    async def _throttle(self):
        async with self._lock:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()

    async def decimals(self, mint: str) -> int:
        if mint in self._decimals:
            return self._decimals[mint]
        body = {"jsonrpc": "2.0", "id": 1, "method": "getTokenSupply", "params": [mint]}
        try:
            r = await self.client.post(self.rpc_url, json=body)
            r.raise_for_status()
            d = int(r.json()["result"]["value"]["decimals"])
        except Exception as e:  # noqa: BLE001
            raise QuoteError(f"decimals alınamadı: {e}") from e
        self._decimals[mint] = d
        return d

    async def _quote(self, inp: str, out: str, amount_raw: int) -> dict:
        params = {
            "inputMint": inp, "outputMint": out, "amount": str(amount_raw),
            "slippageBps": str(self.slippage_bps), "swapMode": "ExactIn",
        }
        for attempt in range(3):
            await self._throttle()
            try:
                r = await self.client.get(self.quote_url, params=params)
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise QuoteError(f"ağ hatası: {e}") from e
                await asyncio.sleep(1 + attempt)
                continue
            if r.status_code == 429:
                await asyncio.sleep(2 * (attempt + 1))
                continue
            if r.status_code >= 400:
                raise QuoteError(f"quote HTTP {r.status_code}: {r.text[:120]}")
            j = r.json()
            if not j.get("outAmount"):
                raise QuoteError("rota yok")
            return j
        raise QuoteError("rate limit")

    async def buy(self, chain: str, mint: str, usd: float) -> BuyQuote:
        d = await self.decimals(mint)
        j = await self._quote(USDC, mint, int(usd * 1e6))
        tokens = int(j["outAmount"]) / 10**d
        if tokens <= 0:
            raise QuoteError("çıktı sıfır")
        return BuyQuote(price_usd=usd / tokens, tokens=tokens)

    async def sell(self, chain: str, mint: str, tokens: float) -> SellQuote:
        d = await self.decimals(mint)
        j = await self._quote(mint, USDC, int(tokens * 10**d))
        proceeds = int(j["outAmount"]) / 1e6
        return SellQuote(price_usd=proceeds / tokens, proceeds_usd=proceeds)

    async def aclose(self):
        await self.client.aclose()


class DexScreenerPricer:
    """EVM zincirleri için TAHMİNİ fiyat. En likit havuzu seçer; alım/satım etkisini
    sabit-çarpım modeliyle hesaplar (yarı likidite = token tarafı, yarısı = dolar tarafı).
    Honeypot'u tespit EDEMEZ; bunun yerine minimum likidite şartı koyar."""

    def __init__(self, base_url: str, chain_slugs: dict, min_liquidity_usd: float, fee_pct: float,
                 ttl: float = 2.0, min_interval: float = 1.1, client: httpx.AsyncClient | None = None):
        self.base_url, self.slugs = base_url.rstrip("/"), chain_slugs
        self.min_liq, self.fee = min_liquidity_usd, fee_pct / 100.0
        self.ttl, self.min_interval = ttl, min_interval  # DexScreener limiti dakikada 60 istek
        self.client = client or httpx.AsyncClient(timeout=15)
        self._cache: dict[tuple, tuple[float, tuple[float, float]]] = {}
        self._last = 0.0
        self._lock = asyncio.Lock()

    async def _pool(self, chain: str, mint: str) -> tuple[float, float]:
        """(priceUsd, liquidityUsd) - en likit havuz."""
        key = (chain, mint)
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        slug = self.slugs.get(chain)
        if not slug:
            raise QuoteError(f"{chain} için DexScreener zincir adı tanımlı değil")
        async with self._lock:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()
        try:
            r = await self.client.get(f"{self.base_url}/token-pairs/v1/{slug}/{mint}")
        except httpx.HTTPError as e:
            raise QuoteError(f"ağ hatası: {e}") from e
        if r.status_code >= 400:
            raise QuoteError(f"DexScreener HTTP {r.status_code}")
        pairs = r.json()
        pairs = pairs if isinstance(pairs, list) else (pairs.get("pairs") or [])
        best = None
        for p in pairs:
            try:
                price = float(p.get("priceUsd"))
                liq = float((p.get("liquidity") or {}).get("usd") or 0)
            except (TypeError, ValueError):
                continue
            if price > 0 and (best is None or liq > best[1]):
                best = (price, liq)
        if best is None:
            raise QuoteError("havuz bulunamadı")
        if best[1] < self.min_liq:
            raise QuoteError(f"likidite düşük (${best[1]:,.0f})")
        self._cache[key] = (time.monotonic(), best)
        return best

    async def buy(self, chain: str, mint: str, usd: float) -> BuyQuote:
        price, liq = await self._pool(chain, mint)
        r = liq / 2  # dolar tarafı rezerv
        x = usd * (1 - self.fee)
        tokens = (x / price) * r / (r + x)  # x*y=k
        return BuyQuote(price_usd=usd / tokens, tokens=tokens)

    async def sell(self, chain: str, mint: str, tokens: float) -> SellQuote:
        price, liq = await self._pool(chain, mint)
        r = liq / 2
        v = tokens * price * (1 - self.fee)
        proceeds = r * v / (r + v)
        return SellQuote(price_usd=proceeds / tokens, proceeds_usd=proceeds)

    async def aclose(self):
        await self.client.aclose()


class MultiPricer:
    """Solana -> Jupiter, diğer zincirler -> DexScreener."""

    def __init__(self, solana, evm):
        self.solana, self.evm = solana, evm

    def _p(self, chain: str):
        return self.solana if chain == "solana" else self.evm

    async def buy(self, chain, mint, usd):
        return await self._p(chain).buy(chain, mint, usd)

    async def sell(self, chain, mint, tokens):
        return await self._p(chain).sell(chain, mint, tokens)

    async def aclose(self):
        await self.solana.aclose()
        await self.evm.aclose()


def build_pricer(cfg) -> MultiPricer:
    p = cfg.pricing
    return MultiPricer(
        JupiterPricer(p.quote_url, p.rpc_url, cfg.sim.slippage_bps, p.min_request_interval_sec),
        DexScreenerPricer(p.dexscreener_url, p.chain_slugs, p.min_liquidity_usd, p.dex_fee_pct),
    )


class MockPricer:
    """Test/demo: mid fiyat + tutara göre basit fiyat etkisi. `fail_sell` = honeypot."""

    def __init__(self, impact_per_100usd: float = 0.01):
        self.mid: dict[str, float] = {}
        self.fail_buy: set[str] = set()
        self.fail_sell: set[str] = set()
        self.impact = impact_per_100usd

    async def buy(self, chain: str, mint: str, usd: float) -> BuyQuote:
        if mint in self.fail_buy or mint not in self.mid:
            raise QuoteError("rota yok")
        price = self.mid[mint] * (1 + self.impact * usd / 100)
        return BuyQuote(price_usd=price, tokens=usd / price)

    async def sell(self, chain: str, mint: str, tokens: float) -> SellQuote:
        if mint in self.fail_sell or mint not in self.mid:
            raise QuoteError("rota yok")
        usd = tokens * self.mid[mint]
        price = self.mid[mint] * (1 - self.impact * usd / 100)
        return SellQuote(price_usd=price, proceeds_usd=tokens * price)

    async def aclose(self):
        pass
