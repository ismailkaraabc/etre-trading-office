"""Jupiter (api.jup.ag, ücretsiz anahtar: 10 istek / 10 sn kayan pencere) — teklif, takas işlemi, fiyat.

Tek kapı: bütün Jupiter istekleri buradan geçer. Öncelik sırası: gerçek giriş/çıkış > ana defter (sim) teklifleri >
lab ölçümleri. Pencerede `rezerv` kadar hak her zaman öncelikliler için saklanır; düşük öncelikli istek 8 sn içinde
sıra bulamazsa atlanır (Atlandi) — lab fiyatı o tur DexScreener'dan gelir.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import deque

import httpx

from . import WSOL

log = logging.getLogger("jupiter")
TABAN = "https://api.jup.ag"


class TeklifHata(Exception):
    pass


class Atlandi(TeklifHata):
    pass


class Jupiter:
    BEKLE_DUSUK = 8.0

    def __init__(self, ayar):
        self.ayar = ayar
        self.c = httpx.AsyncClient(timeout=15, limits=httpx.Limits(max_connections=10))
        self._kilit = asyncio.Lock()
        self._gonderilen: deque = deque()
        self._blok = 0.0
        self._dusuk_blok = 0.0
        self._oncelikli_bekleyen = 0
        self.say = {"istek": 0, "429": 0, "atlanan": 0, "hata": 0}
        self._sol = (0.0, 0.0)

    def _limit(self):
        n = max(2, int(self.ayar.get("rpc.jup_limit", 10)))
        w = max(1.0, float(self.ayar.get("rpc.jup_pencere", 10)))
        r = max(0, min(int(self.ayar.get("rpc.jup_rezerv", 3)), n - 1))
        return n, w, r

    def _basliklar(self) -> dict:
        k = (self.ayar.get("anahtar.jupiter_api_key") or "").strip()
        return {"x-api-key": k} if k else {}

    async def _sira(self, dusuk: bool):
        n, w, rez = self._limit()
        son = time.monotonic() + self.BEKLE_DUSUK
        if not dusuk:
            self._oncelikli_bekleyen += 1
        try:
            while True:
                async with self._kilit:
                    now = time.monotonic()
                    while self._gonderilen and self._gonderilen[0] <= now - w:
                        self._gonderilen.popleft()
                    cap = n - (rez if dusuk else 0)
                    bek = [self._blok - now]
                    if dusuk:
                        bek.append(self._dusuk_blok - now)
                        if self._oncelikli_bekleyen:
                            bek.append(0.1)
                    if len(self._gonderilen) >= cap:
                        bek.append(self._gonderilen[len(self._gonderilen) - cap] + w - now)
                    b = max(bek)
                    if b <= 0:
                        self._gonderilen.append(now)
                        return
                if dusuk and time.monotonic() + min(b, 0.5) > son:
                    self.say["atlanan"] += 1
                    raise Atlandi("Jupiter sırası dolu (ölçüm atlandı)")
                await asyncio.sleep(min(max(b, 0.02), 0.5))
        finally:
            if not dusuk:
                self._oncelikli_bekleyen -= 1

    def _not(self, r: httpx.Response):
        try:
            kalan = int(r.headers.get("x-ratelimit-remaining"))
            sifir = max(0.5, float(r.headers.get("x-ratelimit-reset")) - time.time())
        except (TypeError, ValueError):
            kalan, sifir = None, 2.0
        now = time.monotonic()
        if r.status_code == 429:
            self.say["429"] += 1
            self._blok = max(self._blok, now + min(sifir, 15.0))
        elif kalan is not None and kalan <= self._limit()[2]:
            self._dusuk_blok = max(self._dusuk_blok, now + min(sifir, 15.0))

    async def istek(self, method: str, yol: str, dusuk: bool = False, **kw) -> httpx.Response:
        await self._sira(dusuk)
        self.say["istek"] += 1
        r = await self.c.request(method, f"{TABAN}{yol}", headers=self._basliklar() or None, **kw)
        self._not(r)
        return r

    async def teklif(self, giris: str, cikis: str, ham: int, kayma_bps: int = 800, dusuk: bool = False) -> dict:
        if ham <= 0:
            raise TeklifHata("tutar sıfır")
        p = {"inputMint": giris, "outputMint": cikis, "amount": str(int(ham)), "slippageBps": str(int(kayma_bps)),
             "swapMode": "ExactIn"}
        for deneme in range(4):
            try:
                r = await self.istek("GET", "/swap/v1/quote", dusuk, params=p)
            except httpx.HTTPError as e:
                self.say["hata"] += 1
                if deneme == 3:
                    raise TeklifHata(f"ağ hatası: {type(e).__name__}") from e
                await asyncio.sleep(0.4 + deneme)
                continue
            if r.status_code == 429:
                continue
            if r.status_code >= 400:
                raise TeklifHata(f"teklif HTTP {r.status_code}: {r.text[:100]}")
            j = r.json()
            if not j.get("outAmount"):
                raise TeklifHata("rota yok")
            return j
        raise TeklifHata("istek sınırı")

    async def fiyatlar(self, mintler: list[str], dusuk: bool = True) -> dict[str, float]:
        """Toplu orta fiyat (Price API v3, 50'şer)."""
        out: dict[str, float] = {}
        tek = list(dict.fromkeys(m for m in mintler if m))
        for i in range(0, len(tek), 50):
            parca = tek[i:i + 50]
            j = {}
            for deneme in range(3):
                try:
                    r = await self.istek("GET", "/price/v3", dusuk, params={"ids": ",".join(parca)})
                    j = r.json() if r.status_code == 200 else {}
                    break
                except httpx.HTTPError:
                    self.say["hata"] += 1
                    await asyncio.sleep(0.3 + deneme * 0.7)
                except TeklifHata:
                    break
            for m in parca:
                try:
                    p = float((j.get(m) or {}).get("usdPrice") or 0)
                except (TypeError, ValueError, AttributeError):
                    p = 0.0
                if p > 0:
                    out[m] = p
        if out.get(WSOL):
            self._sol = (time.monotonic(), out[WSOL])
        return out

    async def sol_usd(self) -> float | None:
        t, p = self._sol
        if p and time.monotonic() - t < 30:
            return p
        try:
            g = (await self.fiyatlar([WSOL], dusuk=False)).get(WSOL)
        except Exception:  # noqa: BLE001
            g = None
        return g or p or None

    def durum(self) -> dict:
        n, w, r = self._limit()
        now = time.monotonic()
        return {**self.say, "pencere": sum(1 for t in self._gonderilen if t > now - w), "limit": n}

    async def kapat(self):
        await self.c.aclose()
