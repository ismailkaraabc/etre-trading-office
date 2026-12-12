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
GENEL_WS = "wss://api.mainnet-beta.solana.com"
GENEL_WS_PARCA = 80        # 10 Kas ölçümü: bağlantı başına 100 abonelik denemesi, sonra 1013 -> pay bırakılır (liste değişimi)

IKINCIYE = frozenset({"getTransaction", "getBalance", "getMultipleAccounts", "getAccountInfo", "getSlot",
                      "getBlockHeight", "getLatestBlockhash", "simulateTransaction"})


class RpcHata(Exception):
    pass


class UcSecici:
    """12 Kas: aynı sağlayıcının birden çok ucu (ör. iki Chainstack hesabı; anahtar.rpc2_http + anahtar.rpc2_ek). Kotası dolmamış
    ilk uç kullanılır; etkin uç dolmadıkça değişmez (6 saatte bir dolu uca dönüp bağlantı düşürmesin). Dolu bilgisi uç ÖZETİYLE
    tutulur (adres anahtar içerir; meta tablosuna adres yazılmaz)."""

    def __init__(self, liste_fn, sure: float = 6 * 3600.0):
        self.liste_fn, self.sure = liste_fn, sure
        self.dolu: dict[str, float] = {}     # uç özeti -> kotanın dolduğu an
        self.aktif = ""

    @staticmethod
    def ozet(u: str) -> str:
        import hashlib
        return hashlib.sha1((u or "").strip().encode()).hexdigest()[:12]

    def liste(self) -> list[str]:
        return list(dict.fromkeys(u.strip() for u in (self.liste_fn() or []) if u and u.strip()))

    def bos(self, u: str) -> bool:
        return time.time() - self.dolu.get(self.ozet(u), 0.0) >= self.sure

    def url(self) -> str:
        L = self.liste()
        if not L:
            self.aktif = ""
        elif not (self.aktif in L and self.bos(self.aktif)):
            self.aktif = next((u for u in L if self.bos(u)), L[0])
        return self.aktif

    def doldu(self, u: str | None = None) -> bool:
        """Ucu (verilmediyse etkin ucu) dolu işaretler. Döner: kotası dolmamış başka uç var mı (varsa o artık etkin)."""
        L = self.liste()
        u = u.strip() if u and u.strip() in L else self.url()
        if u:
            self.dolu[self.ozet(u)] = time.time()
        y = self.url()
        return bool(y) and self.bos(y)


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
        self.kota_ts = 0.0                   # 25 Eki: aylık kota doldu ('max usage') -> kota_sure boyunca kullanılmaz
        self.kota_sure = self.KOTA_SN
        self.kota_bildir = None              # kota ilk dolduğunda çağrılır (motor: olay/Telegram uyarısı)

    KOTA_SN = 3600.0
    AYLIK_KOTA_SN = 6 * 3600.0              # 10 Kas: Chainstack 'monthly quota' -> ay dolmadan açılmaz; saatlik deneme bağlantı yeniler
    YEDEK_RPS = 4.0                          # herkese açık RPC: 40 istek/10 sn yöntem başı (IP başına)

    def kota_dolu(self) -> bool:
        return time.time() - self.kota_ts < self.kota_sure

    @staticmethod
    def kota_mesaji(metin: str) -> bool:
        """Sağlayıcının 'kota bitti' yanıtı mı (geçici hız sınırı değil). 10 Kas: Chainstack HTTP 403 + -32005
        'You've reached your monthly quota of Request Units' döndürüyordu; yalnız 429 'max usage' tanındığından
        her istek önce Chainstack'te ~2 sn soğuyup sonra yedeğe düşüyordu (11:33'ten beri)."""
        m = (metin or "").lower()
        return any(k in m for k in ("max usage", "usage cap", "monthly quota", "quota of request units"))

    def kota_isaretle(self, neden: str, sure: float | None = None, url: str | None = None):
        yeni = not self.kota_dolu()
        self.kota_url = url                  # 12 Kas: kotası dolan uç (çok uçlu sağlayıcıda hangisi; None = etkin uç)
        self.kota_ts = time.time()
        self.kota_sure = float(sure or self.KOTA_SN)
        if yeni:
            log.warning("%s kotası dolu (%s): %d dk yedek sağlayıcı kullanılacak", self.ad, neden, self.kota_sure // 60)
            if self.kota_bildir:               # günde-bir sınırı çağıranda (motor: veritabanında, yeniden başlatmaya dayanıklı)
                try:
                    self.kota_bildir(neden)
                except Exception:  # noqa: BLE001
                    log.exception("kota bildirimi")

    kota_url: str | None = None
    toplam = 0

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
            rps = min(self.rps, self.YEDEK_RPS) if (self.yedek and self.kota_dolu()) else self.rps
            if len(self._son) < rps and now >= self.soguma:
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
            # 19 Kas (dış inceleme): tries=1 iken i < tries-1 hiç doğru olmuyordu -> TEK denemeli her çağrı (gerçek
            # sendTransaction'ların hepsi) birincil sağlayıcı yerine public yedeğe gidiyordu. Yedek yalnız ÇOK denemenin sonuncusu.
            hedef = url if (tries <= 1 or i < tries - 1 or not self.yedek) else self.yedek
            self._id += 1
            try:
                self.sayac.append((time.time(), method))
                if hedef != self.yedek:
                    self.toplam += 1             # 12 Kas: sağlayıcının kendi ucuna giden istek sayısı (kota sayacı)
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
                if r.status_code in (402, 403) and self.kota_mesaji(r.text[:400]) and hedef != self.yedek:
                    self.kota_isaretle(f"HTTP {r.status_code} kota", self.AYLIK_KOTA_SN, url=hedef)
                    self.hata["kota"] += 1
                    son = f"HTTP {r.status_code} kota"
                    if self.yedek:
                        url = self.yedek
                        continue
                    break
                if r.status_code >= 500:
                    son = f"HTTP {r.status_code}"
                    await asyncio.sleep(0.4 * (i + 1))
                    continue
                j = r.json()
                if "error" in j:
                    e = j["error"]
                    msg = e.get("message") if isinstance(e, dict) else str(e)
                    if self.kota_mesaji(msg) and hedef != self.yedek:
                        self.kota_isaretle("kota yanıtı", self.AYLIK_KOTA_SN, url=hedef)
                        self.hata["kota"] += 1
                        son = msg
                        if self.yedek:
                            url = self.yedek
                            continue
                        break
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

    async def tx(self, imza: str, tries: int = 5, hata: bool = False) -> dict | None:
        # 22 Eki: FOMO uygulaması işlemleri sürüm 1 (ücreti AgmLJB… öder, USDC ile takas); 0 ile istenince RPC hata
        # dönüyordu -> bu cüzdanlar zincirde görünmüyordu (85 trader yalnız akıştan). jsonParsed yapısı aynı.
        son_hata = None
        for i in range(tries):
            try:
                r = await self.call("getTransaction", [imza, {"encoding": "jsonParsed", "commitment": "confirmed",
                                                               "maxSupportedTransactionVersion": 1}], tries=2)
                son_hata = None
            except RpcHata as e:
                r, son_hata = None, e
            if r:
                return r
            await asyncio.sleep(0.6 * (i + 1))
        if hata and son_hata is not None:      # 19 Kas: son deneme de RPC hatasıysa 'yok' denmez (mutabakat çift çekim koruması)
            raise son_hata
        return None

    async def kapat(self):
        await self.c.aclose()


class Bolusum:
    """Yöntemi uygun sağlayıcıya yönlendirir. ikinci yoksa her şey ana sağlayıcıya gider."""

    def __init__(self, ana: Rpc, ikinci: Rpc | None, arsiv: Rpc | None = None, oncelikli: bool = False):
        self.ana, self.ikinci, self.arsiv = ana, ikinci, arsiv
        # 11 Kas: oncelikli=True (gerçek işlem yolu, yürütücü): ikinci sağlayıcının kotası doluyken çağrılar ana sağlayıcıya
        # gider. Önceden blockhash/bakiye/dolum okuması herkese açık RPC'ye (≤4 rps, lab/fiyat trafiğiyle aynı sırada)
        # düşüyordu -> daha çok 'belirsiz' ve geç dolum. Diğer trafik Helius kredisini korumak için yedekte kalır.
        self.oncelikli = oncelikli

    def _ikinci_uygun(self) -> bool:
        return bool(self.ikinci and self.ikinci.url_fn() and not (self.oncelikli and self.ikinci.kota_dolu()
                                                                    and not self.ana.kota_dolu()))

    def _sec(self, method: str, arka: bool) -> Rpc:
        if method in IKINCIYE and self._ikinci_uygun():
            return self.ikinci
        if self.ana.kota_dolu() and self.ikinci and self.ikinci.url_fn() and method != "getSignaturesForAddress":
            return self.ikinci                 # ana sağlayıcının kotası dolu: her şey ikinciye (Chainstack imza sorgusunu reddeder)
        if arka and self.arsiv and method == "getSignaturesForAddress":
            return self.arsiv
        return self.ana

    async def call(self, method: str, params: list | None = None, tries: int = 3, arka: bool = False):
        return await self._sec(method, arka).call(method, params, tries)

    async def tx(self, imza: str, tries: int = 5, hata: bool = False):
        return await (self.ikinci if self._ikinci_uygun() else self.ana).tx(imza, tries, hata)

    def durum(self) -> dict:
        d = {"ana": self.ana.saatlik(), "ana_yontem": self.ana.yontemler()}
        if self.ikinci:
            d["ikinci"] = self.ikinci.saatlik()
            d["ikinci_yontem"] = self.ikinci.yontemler()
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
