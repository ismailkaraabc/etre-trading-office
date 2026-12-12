"""Jupiter: SOL bazlı gerçek teklifler (likidite ve fiyat etkisi dahil), toplu fiyat, token bilgisi. Tek kapı.

Jupiter'e giden HER istek (teklif, takas işlemi, fiyat, token arama) buradan geçer:
  - API anahtarı (x-api-key) eklenir; adres config.jup_base (anahtar varsa api.jup.ag).
  - İstek sınırı istemci tarafında uygulanır: kayan pencerede en fazla N istek (ücretsiz anahtar: 10 sn'de 10).
    Sunucunun x-ratelimit-remaining / x-ratelimit-reset başlıkları okunur; 429 gelirse sıfırlanma anına kadar beklenir.
  - Öncelik: giriş/çıkış teklifleri ve takas işlemi önce gelir. Düşük öncelikli istekler (fiyat ölçümü, gözlem
    defteri değerlemesi, token bilgisi) penceredeki son `reserve` hakkı kullanmaz ve öncelikli istek beklerken yol
    verir; LOW_GIVE_UP sn içinde sıra gelmezse atlanır (QuoteError) - istek sınırı gerçek işlemi geciktirmesin.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import deque

import httpx

from .solana import WSOL, MintInfo

log = logging.getLogger("pricing")


class QuoteError(Exception):
    pass


class Jupiter:
    LOW_GIVE_UP = 10.0  # düşük öncelikli istek en fazla bu kadar sn sıra bekler, sonra atlanır

    def __init__(self, base_fn, mints: MintInfo, min_interval: float = 0.05, headers_fn=None, limits_fn=None):
        self.base_fn, self.mints = base_fn, mints
        self.headers_fn = headers_fn or (lambda: {})
        self.limits_fn = limits_fn or (lambda: (10, 10.0, 3))
        self.client = httpx.AsyncClient(timeout=15)
        self.min_interval = min_interval
        self._last = 0.0
        self._lock = asyncio.Lock()
        self._sent: deque = deque()   # penceredeki isteklerin zamanları (monotonic)
        self._block_until = 0.0       # sunucu "hak kalmadı" dedi: bu ana kadar kimse istek atmaz
        self._low_block_until = 0.0   # sunucuda kalan hak yedeğe indi: düşük öncelikliler bekler
        self._hi_waiting = 0          # sırada bekleyen öncelikli istek sayısı
        self._sol = (0.0, 0.0)
        self.calls = 0
        self.limited = 0              # 429 sayısı
        self.skipped = 0              # sıra gelmediği için atlanan düşük öncelikli istek
        self.price_err = None         # son toplu fiyat isteğinin hatası (laboratuvar "API yok" teşhisi için)
        self.price_fail = 0
        self.price_retry = 0          # bayat bağlantı (ConnectError/ReadError) sonrası başarılı ikinci deneme

    # ------------------------------------------------------------------ hız sınırı
    def _limits(self) -> tuple[int, float, int]:
        try:
            n, w, r = self.limits_fn()
            n = max(1, int(n))
            return n, max(1.0, float(w)), max(0, min(int(r), n - 1))
        except Exception:  # noqa: BLE001
            return 10, 10.0, 3

    async def _throttle(self, low: bool = False):
        n, w, reserve = self._limits()
        give_up = time.monotonic() + self.LOW_GIVE_UP
        if not low:
            self._hi_waiting += 1
        try:
            while True:
                async with self._lock:
                    now = time.monotonic()
                    while self._sent and self._sent[0] <= now - w:
                        self._sent.popleft()
                    cap = n - (reserve if low else 0)
                    waits = [self._block_until - now, self._last + self.min_interval - now]
                    if low:
                        waits.append(self._low_block_until - now)
                        if self._hi_waiting:
                            waits.append(0.1)
                    if len(self._sent) >= cap:  # penceredeki en eski (len-cap+1) isteğin düşmesini bekle
                        waits.append(self._sent[len(self._sent) - cap] + w - now)
                    wait = max(waits)
                    if wait <= 0:
                        self._sent.append(now)
                        self._last = now
                        return
                if low and time.monotonic() + min(wait, 0.5) > give_up:
                    self.skipped += 1
                    raise QuoteError("ölçüm atlandı (Jupiter istek sınırı)")
                await asyncio.sleep(min(max(wait, 0.02), 0.5))
        finally:
            if not low:
                self._hi_waiting -= 1

    def _note(self, r: httpx.Response):
        """Sunucunun limit başlıklarına uy: 429 -> sıfırlanmaya kadar herkes bekler; hak yedeğe indi -> ölçümler bekler."""
        try:
            rem = int(r.headers.get("x-ratelimit-remaining"))
            reset_in = max(0.5, float(r.headers.get("x-ratelimit-reset")) - time.time())
        except (TypeError, ValueError):
            rem, reset_in = None, 2.0
        now = time.monotonic()
        if r.status_code == 429:
            self.limited += 1
            self._block_until = max(self._block_until, now + min(reset_in, 15.0))
        elif rem is not None and rem <= self._limits()[2]:
            self._low_block_until = max(self._low_block_until, now + min(reset_in, 15.0))

    async def _send(self, method: str, url: str, low: bool = False, **kw) -> httpx.Response:
        await self._throttle(low)
        self.calls += 1
        r = await self.client.request(method, url, headers=self.headers_fn() or None, **kw)
        self._note(r)
        return r

    async def get(self, url: str, params: dict | None = None, timeout: float | None = None,
                  low: bool = True) -> httpx.Response:
        """Genel GET (token bilgisi vb.). Varsayılan düşük öncelik: sıra gelmezse QuoteError. low=False: canlı kadronun
        giriş kararı bu bilgiyi bekliyorsa (kötü bölge filtresi) öncelikli sırada."""
        kw = {"params": params} if params else {}
        if timeout:
            kw["timeout"] = timeout
        return await self._send("GET", url, low, **kw)

    async def post(self, url: str, json: dict) -> httpx.Response:
        """Öncelikli POST (takas işlemi oluşturma)."""
        return await self._send("POST", url, False, json=json)

    # ------------------------------------------------------------------ teklif
    async def quote(self, inp: str, out: str, amount_raw: int, slippage_bps: int = 300, low: bool = False) -> dict:
        if amount_raw <= 0:
            raise QuoteError("tutar sıfır")
        params = {"inputMint": inp, "outputMint": out, "amount": str(amount_raw),
                  "slippageBps": str(slippage_bps), "swapMode": "ExactIn"}
        for attempt in range(4):
            try:
                r = await self._send("GET", f"{self.base_fn()}/swap/v1/quote", low, params=params)
            except httpx.HTTPError as e:
                if attempt == 3:
                    raise QuoteError(f"ağ hatası: {type(e).__name__}") from e
                await asyncio.sleep(0.5 + attempt)
                continue
            if r.status_code == 429:
                continue  # _note sıfırlanma anına kadar bekletir
            if r.status_code >= 400:
                raise QuoteError(f"quote HTTP {r.status_code}: {r.text[:100]}")
            j = r.json()
            if not j.get("outAmount"):
                raise QuoteError("rota yok")
            return j
        raise QuoteError("istek sınırı")

    async def buy(self, mint: str, sol: float, slippage_bps: int = 300, low: bool = False) -> tuple[float, dict]:
        """sol kadar SOL ile alınacak token (ui miktar) ve ham teklif."""
        d = (await self.mints.get(mint))["decimals"]
        q = await self.quote(WSOL, mint, int(sol * 1e9), slippage_bps, low=low)
        tokens = int(q["outAmount"]) / 10 ** d
        if tokens <= 0:
            raise QuoteError("çıktı sıfır")
        return tokens, q

    async def sell(self, mint: str, tokens: float, slippage_bps: int = 300, low: bool = False) -> tuple[float, dict]:
        """tokens (ui) satılınca gelecek SOL ve ham teklif."""
        d = (await self.mints.get(mint))["decimals"]
        q = await self.quote(mint, WSOL, int(tokens * 10 ** d), slippage_bps, low=low)
        return int(q["outAmount"]) / 1e9, q

    # ------------------------------------------------------------------ fiyat
    async def prices_usd(self, mints: list[str], low: bool = False) -> dict[str, float]:
        """Toplu orta fiyat (Jupiter Price API v3, 50'şer). Fiyatı olmayan token sonuçta yer almaz.
        SOL listede varsa SOL fiyatı önbelleği de tazelenir (ayrı istek harcanmaz)."""
        out: dict[str, float] = {}
        uniq = list(dict.fromkeys(mints))
        for i in range(0, len(uniq), 50):
            chunk = uniq[i:i + 50]
            j = {}
            for attempt in range(3):  # 10-11 Ekim: bayat bağlantı (ConnectError '') tek denemede lab turunu boşa çıkarıyordu;
                # 2 deneme de yetmedi (16:00'da 52 tekrar, 6 tur kaybı): havuzdaki ikinci bağlantı da bayat olabiliyor
                try:
                    r = await self._send("GET", f"{self.base_fn()}/price/v3", low, params={"ids": ",".join(chunk)})
                    j = r.json() if r.status_code == 200 else {}
                    if r.status_code != 200:
                        self.price_err, self.price_fail = f"HTTP {r.status_code}", self.price_fail + 1
                    break
                except httpx.HTTPError as e:
                    if attempt < 2:
                        self.price_retry += 1
                        await asyncio.sleep(0.3 if attempt == 0 else 1.0)
                        continue
                    self.price_err, self.price_fail = f"{type(e).__name__}: {str(e)[:80]}", self.price_fail + 1
                except Exception as e:  # noqa: BLE001  (QuoteError: düşük öncelikli sıra gelmedi)
                    self.price_err, self.price_fail = f"{type(e).__name__}: {str(e)[:80]}", self.price_fail + 1
                    break
            for m in chunk:
                try:
                    p = float((j.get(m) or {}).get("usdPrice") or 0)
                except (TypeError, ValueError, AttributeError):
                    p = 0
                if p > 0:
                    out[m] = p
        if out.get(WSOL):
            self._sol = (time.monotonic(), out[WSOL])
        return out

    async def sol_usd(self) -> float | None:
        t, p = self._sol
        if p and time.monotonic() - t < 30:
            return p
        got = (await self.prices_usd([WSOL])).get(WSOL)
        return got or (p or None)

    def stats(self) -> dict:
        n, w, reserve = self._limits()
        now = time.monotonic()
        return {"calls": self.calls, "limited": self.limited, "skipped": self.skipped,
                "window_used": sum(1 for t in self._sent if t > now - w), "limit": n, "window_sec": w,
                "price_fail": self.price_fail, "price_retry": self.price_retry, "price_err": self.price_err}

    async def aclose(self):
        await self.client.aclose()
