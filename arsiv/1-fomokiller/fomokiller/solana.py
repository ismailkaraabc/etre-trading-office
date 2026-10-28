"""Solana: RPC istemcisi, token bilgisi, işlem çözümleme ve cüzdan izleyici.

İzleyici iki katmanlıdır:
  1) logsSubscribe (WebSocket): cüzdanın geçtiği her işlem anında bildirilir.
  2) Denetim: birkaç dakikada bir (ve her yeniden bağlanmada) her cüzdanın son işlemleri RPC'den okunur;
     WebSocket'in kaçırdığı işlem varsa işlenir ve "kaçırıldı" sayacı artar. Böylece kopmada işlem (özellikle
     SATIŞ) kaybolmaz ve yakalama oranı ölçülür.
FOMO işlemlerinde trader'ın ana cüzdanı FOMO'nun aracı hesabıyla birlikte imzalar; cüzdan işlemde yer aldığı
için abonelik bunları yakalar (2026-10-04'te doğrulandı).
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections import OrderedDict, deque
from typing import Callable

import httpx

log = logging.getLogger("solana")

WSOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYb"
QUOTE_MINTS = {WSOL, USDC, USDT}
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"  # spl-token-2022 declare_id! (doğrulandı)


def short(a: str | None) -> str:
    return f"{a[:4]}…{a[-4:]}" if a and len(a) > 10 else (a or "-")


class RpcError(Exception):
    pass


class Rpc:
    """JSON-RPC istemcisi. Ana sunucu (Helius) art arda hata verirse o istek için yedek (genel) sunucu denenir ve
    olay sayılır; çekirdek bunu uyarı olarak bildirir (Helius kotası bitmişse sessizce maskelenmesin)."""

    # Arka plan taraması: bunlar saniyede rpc_bg_rps ile sınırlanır (açılışta 137 cüzdanın geçmişini okumak gibi
    # patlamalar Helius'un saniyelik sınırını aşıp 429 verdiriyordu). İşlem gönderme/onay, sinyal okuma etkilenmez.
    BG_METHODS = {"getSignaturesForAddress"}

    def __init__(self, url_fn: Callable[[], str], fallback_fn: Callable[[], str] | None = None,
                 bg_rps_fn: Callable[[], float] | None = None):
        self.url_fn, self.fallback_fn = url_fn, fallback_fn
        self.bg_rps_fn = bg_rps_fn
        self._bg_next = 0.0
        self.bg_waited = 0.0
        self.client = httpx.AsyncClient(timeout=20)
        self.calls = 0
        self.errors = 0
        self.fallbacks = 0
        self.last_fallback: float | None = None
        self.last_error: str | None = None
        self._recent: deque = deque()
        self._recent_m: deque = deque()   # (zaman, yöntem): son 1 saatte hangi çağrı ne kadar (Helius kredisi)
        self._fb: deque = deque()
        self.cool_until = 0.0         # 429 sonrası (Retry-After) arka plan istekleri bu ana kadar bekler
        self.limited = 0              # 429 / kota cevabı sayısı

    def fallbacks_recent(self, window: float = 600) -> int:
        """Son 10 dk'da yedek sunucuya düşülen istek sayısı (tek tük yavaş cevap uyarı sebebi değildir)."""
        cutoff = time.time() - window
        while self._fb and self._fb[0] < cutoff:
            self._fb.popleft()
        return len(self._fb)

    def calls_per_hour(self) -> int:
        cutoff = time.time() - 3600
        while self._recent and self._recent[0] < cutoff:
            self._recent.popleft()
        return len(self._recent)

    def methods_per_hour(self) -> dict[str, int]:
        """Son 1 saatte yönteme göre çağrı sayısı (çoktan aza). Helius'ta standart çağrı = 1 kredi
        (getProgramAccounts 10); ücretsiz plan ayda 1M kredi -> ~1.370 çağrı/saat sürekli kullanım sınırı."""
        cutoff = time.time() - 3600
        while self._recent_m and self._recent_m[0][0] < cutoff:
            self._recent_m.popleft()
        c: dict[str, int] = {}
        for _, m in self._recent_m:
            c[m] = c.get(m, 0) + 1
        return dict(sorted(c.items(), key=lambda kv: -kv[1]))

    async def _post(self, url: str, method: str, params: list):
        self.calls += 1
        now = time.time()
        self._recent.append(now)
        self._recent_m.append((now, method))
        r = await self.client.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        if r.status_code == 429:
            self._limited(r.headers.get("retry-after"))
        if r.status_code in (401, 403, 429) or r.status_code >= 500:
            return None, f"HTTP {r.status_code}"
        j = r.json()
        err = j.get("error")
        if err and isinstance(err, dict) and err.get("code") in (429, -32429, -32005):
            self._limited(None)
            return None, str(err)[:120]
        if err:
            raise RpcError(f"{method}: {err}")
        return j.get("result"), None

    def _limited(self, retry_after):
        """Sunucu 'çok istek' dedi: arka plan istekleri Retry-After kadar (en az 1, en çok 30 sn) dursun."""
        self.limited += 1
        try:
            wait = float(retry_after) if retry_after else 1.0
        except ValueError:
            wait = 1.0
        self.cool_until = max(self.cool_until, time.time() + min(30.0, max(1.0, wait)))

    async def _bg_slot(self):
        """Arka plan isteği için sıra bekle (eşzamanlı çağıranlar sırayla aralıklı yuvalar alır). 429 sonrası
        soğuma süresi de beklenir: 9 Ekim'de yeniden deneme fırtınası Helius'u saatlerce 429'da tuttu."""
        cool = self.cool_until - time.time()
        if cool > 0:
            self.bg_waited += cool
            await asyncio.sleep(cool)
        try:
            rps = float(self.bg_rps_fn()) if self.bg_rps_fn else 0.0
        except Exception:  # noqa: BLE001
            rps = 0.0
        if rps <= 0:
            return
        now = time.monotonic()
        slot = max(now, self._bg_next)
        self._bg_next = slot + 1.0 / rps
        if slot > now:
            self.bg_waited += slot - now
            await asyncio.sleep(slot - now)

    async def call(self, method: str, params: list, tries: int = 4, bg: bool | None = None):
        is_bg = bool(bg or (bg is None and method in self.BG_METHODS))
        last = None
        for i in range(tries):
            if is_bg:
                await self._bg_slot()   # her deneme yeni bir yuva alır: yeniden denemeler hız sınırını delmesin
            url = self.url_fn()
            if i == tries - 1 and i >= 2 and self.fallback_fn and self.fallback_fn() != url:
                url = self.fallback_fn()  # ana sunucu art arda 2+ kez cevap vermedi: son deneme yedek sunucuda
                self.fallbacks += 1
                self.last_fallback = time.time()
                self._fb.append(self.last_fallback)
            try:
                res, soft = await self._post(url, method, params)
            except RpcError:
                self.errors += 1
                raise
            except Exception as e:  # noqa: BLE001
                res, soft = None, type(e).__name__
            if soft is None:
                return res
            last = soft
            self.last_error = soft
            # arka plan bir sonraki denemede _bg_slot'ta soğumayı da bekler; diğerleri burada (en çok 5 sn)
            await asyncio.sleep(0.6 + i if is_bg else max(0.6 + i, min(5.0, self.cool_until - time.time())))
        self.errors += 1
        raise RpcError(f"{method}: {last}")

    tx_version = 1  # 2026'da Solana v1 işlemleri geldi; sunucu daha yenisini isterse mesajdan öğrenilir

    async def get_tx(self, sig: str, tries: int = 6) -> dict | None:
        """Bildirim bazen işlem sorgulanabilir olmadan gelir -> birkaç kez dener."""
        for i in range(tries):
            try:
                res = await self.call("getTransaction", [sig, {
                    "encoding": "jsonParsed", "commitment": "confirmed",
                    "maxSupportedTransactionVersion": Rpc.tx_version}], tries=2)
            except RpcError as e:
                m = re.search(r"version \((\d+)\) is not supported", str(e))
                if m and int(m.group(1)) > Rpc.tx_version:
                    Rpc.tx_version = int(m.group(1))
                    log.warning("Solana: işlem sürümü %d desteği açıldı", Rpc.tx_version)
                    continue
                log.warning("İşlem okunamadı %s: %s", short(sig), str(e)[:150])
                res = None
            if res:
                return res
            await asyncio.sleep(0.4 * (i + 1))
        return None

    async def aclose(self):
        await self.client.aclose()


class SplitRpc:
    """İki sağlayıcı (15 Ekim): SECONDARY yöntemler ikinci sağlayıcıya (yoksa ana), diğerleri ana sunucuya (Helius).
    İkinci sağlayıcı art arda hata verirse kendi Rpc'si son denemede Helius'a düşer (fallback_fn)."""
    SECONDARY = frozenset({"getTransaction", "getBalance", "getMultipleAccounts", "getAccountInfo", "getSlot"})
    SECOND_RPS = 12               # Chainstack ücretsiz: 25 istek/sn - abonelikler de aynı sınırdan yer

    def __init__(self, main: Rpc, second: Rpc | None, sigs: Rpc | None = None):
        self.main, self.second = main, second
        self.sigs = sigs              # 15 Ekim: getSignaturesForAddress buradan (laboratuvar: ücretsiz genel RPC)
        self._sent: deque = deque()

    async def _slot(self):
        while True:
            now = time.monotonic()
            while self._sent and self._sent[0] <= now - 1.0:
                self._sent.popleft()
            if len(self._sent) < self.SECOND_RPS:
                self._sent.append(now)
                return
            await asyncio.sleep(0.05)

    async def call(self, method: str, params: list, tries: int = 4, bg: bool | None = None):
        if self.sigs is not None and method == "getSignaturesForAddress":
            return await self.sigs.call(method, params, tries=min(tries, 3), bg=True)
        if self.second is not None and method in self.SECONDARY:
            await self._slot()
            return await self.second.call(method, params, tries=tries, bg=bg)
        return await self.main.call(method, params, tries=tries, bg=bg)

    async def get_tx(self, sig: str, tries: int = 6) -> dict | None:
        return await Rpc.get_tx(self, sig, tries)   # aynı mantık, istekler self.call üzerinden

    def __getattr__(self, name):
        return getattr(self.main, name)


ATA_PROGRAM = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"


def ata_address(owner: str, mint: str, prog: str) -> str:
    from solders.pubkey import Pubkey
    pda, _ = Pubkey.find_program_address([bytes(Pubkey.from_string(owner)), bytes(Pubkey.from_string(prog)),
                                          bytes(Pubkey.from_string(mint))], Pubkey.from_string(ATA_PROGRAM))
    return str(pda)


async def ata_balances(rpc, owner: str, mints: list[str]) -> dict[str, float] | None:
    """15 Ekim: sahibin ATA'larındaki token miktarı (iki token programı), tek getMultipleAccounts (ikinci sağlayıcıda,
    Helius kredisi yemez). Hesap yok -> 0. Cevap eksik / hatalı -> None: çağıran kesin kaynakla (Helius) doğrular.
    ATA dışındaki hesaplar görülmez: 0 çıkan sonuç tek başına 'satmış' kanıtı DEĞİLDİR."""
    mints = list(dict.fromkeys(mints))
    if rpc is None or not owner or not mints:
        return None
    try:
        keys = [(m, ata_address(owner, m, prog)) for m in mints for prog in (TOKEN_PROGRAM_ID, TOKEN_2022)]
        out = {m: 0.0 for m in mints}
        for i in range(0, len(keys), 100):
            part = keys[i:i + 100]
            res = await rpc.call("getMultipleAccounts", [[k for _, k in part],
                                                         {"encoding": "jsonParsed", "commitment": "confirmed"}], tries=2)
            vals = (res or {}).get("value") if isinstance(res, dict) else None
            if not isinstance(vals, list) or len(vals) != len(part):
                return None
            for (m, _), v in zip(part, vals):
                if not v:
                    continue
                info = (((v.get("data") or {}).get("parsed") or {}).get("info") or {}) if isinstance(v, dict) else {}
                ta = info.get("tokenAmount")
                if not isinstance(ta, dict) or info.get("mint") != m:
                    return None
                out[m] += float(ta.get("uiAmountString") or 0)
        return out
    except Exception as e:  # noqa: BLE001
        log.debug("ATA bakiyesi okunamadı: %s", e)
        return None


# --------------------------------------------------------------------------- token bilgisi
class MintInfo:
    """decimals, dondurma/basma yetkisi, Token-2022 transfer ücreti (önbellekli)."""

    def __init__(self, rpc: Rpc):
        self.rpc = rpc
        self.cache: dict[str, dict] = {}

    async def get(self, mint: str) -> dict:
        if mint in self.cache:
            return self.cache[mint]
        res = await self.rpc.call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        v = (res or {}).get("value") or {}
        info = ((v.get("data") or {}).get("parsed") or {}).get("info") or {}
        if "decimals" not in info:
            raise RpcError(f"token bilgisi yok: {short(mint)}")
        exts = {e.get("extension"): e.get("state") for e in info.get("extensions") or [] if isinstance(e, dict)}
        fee_bps = 0
        tf = exts.get("transferFeeConfig") or {}
        try:
            fee_bps = int(((tf.get("newerTransferFee") or {}).get("transferFeeBasisPoints")) or 0)
        except (TypeError, ValueError):
            fee_bps = 0
        out = {"decimals": int(info["decimals"]), "freeze": info.get("freezeAuthority"),
               "mint_auth": info.get("mintAuthority"), "program": v.get("owner"), "transfer_fee_bps": fee_bps}
        self.cache[mint] = out
        return out


# --------------------------------------------------------------------------- işlem çözümleme
def _amt(b: dict) -> float:
    ui = b.get("uiTokenAmount") or {}
    try:
        return float(ui.get("uiAmountString") or ui.get("uiAmount") or 0)
    except (TypeError, ValueError):
        try:
            return int(ui.get("amount") or 0) / 10 ** int(ui.get("decimals") or 0)
        except (TypeError, ValueError):
            return 0.0


def parse_swap(tx: dict, wallet: str) -> dict | None:
    """Cüzdanın bu işlemdeki alım/satımı. Alım: token arttı VE SOL/USDC azaldı. Satım: tersi.
    Karşılığında ödeme olmayan token hareketleri (hediye/spam/gönderim) sayılmaz."""
    if not isinstance(tx, dict):
        return None
    meta = tx.get("meta") or {}
    if meta.get("err"):
        return None
    keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
    keys = [k.get("pubkey") if isinstance(k, dict) else k for k in keys]
    sol = 0.0
    if wallet in keys:
        i = keys.index(wallet)
        pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
        if i < len(pre) and i < len(post):
            sol = (post[i] - pre[i]) / 1e9
    deltas: dict[str, float] = {}
    for sign, bals in ((-1, meta.get("preTokenBalances") or []), (1, meta.get("postTokenBalances") or [])):
        for b in bals:
            if b.get("owner") == wallet and b.get("mint"):
                deltas[b["mint"]] = deltas.get(b["mint"], 0.0) + sign * _amt(b)
    sol += deltas.pop(WSOL, 0.0)
    stable = deltas.pop(USDC, 0.0) + deltas.pop(USDT, 0.0)
    cands = {m: v for m, v in deltas.items() if abs(v) > 0}
    if not cands:
        return None
    mint, delta = max(cands.items(), key=lambda kv: abs(kv[1]))
    side = "buy" if delta > 0 else "sell"
    if side == "buy" and not (sol < -0.003 or stable < -0.5):
        return None
    if side == "sell" and not (sol > 0.0005 or stable > 0.5):
        return None
    remaining = sum(_amt(b) for b in meta.get("postTokenBalances") or []
                    if b.get("owner") == wallet and b.get("mint") == mint)
    return {"side": side, "mint": mint, "amount": abs(delta), "sol": sol, "stable": stable,
            "ts": tx.get("blockTime"), "remaining": remaining}


def swap_usd(p: dict, sol_usd: float | None) -> float | None:
    sign = -1 if p["side"] == "buy" else 1
    stable = max(0.0, sign * p["stable"])
    sol = max(0.0, sign * p["sol"])
    if sol and not sol_usd:
        return stable or None
    return stable + sol * (sol_usd or 0)


def sell_fraction(sold: float, remaining: float | None) -> float | None:
    if remaining is None or sold <= 0 or remaining < 0:
        return None
    return round(min(1.0, sold / (sold + remaining)), 4)


# --------------------------------------------------------------------------- izleyici
# 15 Ekim: bu programlardan başkasını çağırmayan işlem alım-satım değildir (transfer, hesap açma/kapama, not)
NON_SWAP_PROGRAMS = frozenset({
    "11111111111111111111111111111111", "ComputeBudget111111111111111111111111111111",
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
    "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr",
    "Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo"})
_INVOKE_RE = re.compile(r"Program (\w{32,44}) invoke")


def surely_not_swap(logs) -> bool:
    """Log listesi kesin olarak alım-satım dışı bir işlemi mi gösteriyor (yalnız NON_SWAP_PROGRAMS çağrılmış)."""
    if not logs or not isinstance(logs, list):
        return False
    progs = set()
    for line in logs:
        s = str(line)
        if "truncated" in s.lower():
            return False
        m = _INVOKE_RE.search(s)
        if m:
            progs.add(m.group(1))
    return bool(progs) and progs <= NON_SWAP_PROGRAMS


class WalletWatcher:
    """wallets: adres -> etiket. emit(signal_dict) her alım/satım için çağrılır."""

    STABLE_SEC = 60.0            # bu kadar ayakta kalan bağlantı "sağlam" sayılır (bekleme süresi sıfırlanır)
    RECONNECT_AUDIT_SEC = 600.0  # yeniden bağlanma denetimi en fazla 10 dk'da bir
    DOWN_AUDIT_SEC = 300.0       # bağlantı yokken periyodik denetim aralığı

    def __init__(self, ws_url_fn: Callable[[], str], rpc: Rpc, sol_usd_fn, emit, audit_sec_fn=lambda: 300,
                 ws_fallback_fn: Callable[[], str] | None = None, priority_fn: Callable[[], set] | None = None):
        self.ws_url_fn, self.rpc, self.sol_usd_fn, self.emit = ws_url_fn, rpc, sol_usd_fn, emit
        self.priority_fn = priority_fn or (lambda: set())   # 14 Ekim: açık pozisyonu olan trader cüzdanları (önce denetlenir)
        self.sub_batch, self.sub_pause = 25, 0.2    # abonelik gönderme hızı (15 Ekim: Chainstack için 5 / 0,5 sn)
        self.prime_enabled = True     # 15 Ekim: laboratuvar izleyicisinde kapalı (açılışta 263 cüzdan taranmaz)
        self._primed: set = set()     # her cüzdan bir kez taranır (eskiden açılışta iki kez)
        self.ws_fallback_fn = ws_fallback_fn
        self.fail_streak = 0
        self.using_fallback = False
        self.connected_since: float | None = None
        self.disconnected_since: float | None = None
        self.audit_sec_fn = audit_sec_fn
        self.wallets: dict[str, str] = {}
        self.seen: OrderedDict[str, None] = OrderedDict()
        self._retry: dict[str, int] = {}  # okunamayan (429 vb.) işlemlerin yeniden deneme sayısı
        self._ws = None
        self._resubscribe = asyncio.Event()
        self.started = time.time()
        # sağlık
        self.connected = False
        self.subs = 0
        self.last_notification: float | None = None
        self.notifications = 0
        self.swaps_ws = 0
        self.swaps_audit = 0  # WebSocket'in kaçırıp denetimin yakaladığı alım-satımlar
        self.skipped_nonswap = 0  # 15 Ekim: logdan alım-satım olmadığı kesin -> okunmadı (RPC tasarrufu)
        self.last_audit: float | None = None
        self.reconnects = 0
        self._auditing = False        # aynı anda tek denetim (9 Ekim: her yeniden bağlanma yeni bir 123 cüzdanlık
        self._reconnect_audit = 0.0   # denetim başlatıp saatte 33 bin istek üretti -> Helius 429 kilidi)

    def set_wallets(self, wallets: dict[str, str]):
        if set(wallets) != set(self.wallets):
            new = set(wallets) - set(self.wallets)
            self.wallets = dict(wallets)
            if new:
                asyncio.create_task(self._prime(list(new)))
            self._resubscribe.set()
        else:
            self.wallets = dict(wallets)

    def _mark(self, sig: str) -> bool:
        if sig in self.seen:
            return False
        self.seen[sig] = None
        while len(self.seen) > 20000:
            self.seen.popitem(last=False)
        return True

    async def _prime(self, wallets: list[str]):
        """Cüzdanların eski işlemlerini 'görüldü' say. Son 3 dakikadakileri işle: çekirdek yeniden başlarken
        (kod/ayar güncellemesi) yapılan bir SATIŞ kaybolmasın. Eski alımlar motorda 'geç ulaştı' diye elenir."""
        if not self.prime_enabled:
            return
        wallets = [w for w in wallets if w not in self._primed]
        self._primed.update(wallets)
        for w in wallets:
            try:
                sigs = await self.rpc.call("getSignaturesForAddress", [w, {"limit": 25}]) or []
            except Exception as e:  # noqa: BLE001
                log.debug("prime %s: %s", short(w), e)
                continue
            for s in reversed(sigs):
                recent = time.time() - (s.get("blockTime") or 0) < 180
                if recent and not s.get("err") and self._mark(s["signature"]):
                    asyncio.create_task(self._handle(s["signature"], w, "startup"))
                else:
                    self.seen[s["signature"]] = None
            await asyncio.sleep(0.05)

    async def run(self):
        import websockets
        # geçmiş taraması arka planda (sınırlı hızda ~30 sn sürer); WebSocket beklemeden hemen bağlansın
        prime = asyncio.create_task(self._prime(list(self.wallets)))
        audit = asyncio.create_task(self._audit_loop())
        backoff = 1
        try:
            while True:
                up_since = None
                try:
                    url = self.ws_url_fn() if self.fail_streak < 5 or not self.ws_fallback_fn else self.ws_fallback_fn()
                    self.using_fallback = url != self.ws_url_fn()
                    async with websockets.connect(url, ping_interval=20, ping_timeout=30, max_size=None) as ws:
                        self._ws, self._resubscribe = ws, asyncio.Event()
                        pending, subs, by_addr, nid = {}, {}, {}, [0]

                        async def subscribe(addrs):
                            for k, addr in enumerate(addrs, 1):
                                nid[0] += 1
                                pending[nid[0]] = ("sub", addr)
                                await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsSubscribe",
                                                          "params": [{"mentions": [addr]}, {"commitment": "confirmed"}]}))
                                if k % self.sub_batch == 0:
                                    await asyncio.sleep(self.sub_pause)   # aboneliği tek patlamada göndermeyelim

                        async def unsubscribe(addrs):
                            for addr in addrs:
                                sid = by_addr.pop(addr, None)
                                if sid is None:
                                    continue
                                subs.pop(sid, None)
                                nid[0] += 1
                                pending[nid[0]] = ("unsub", addr)
                                await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsUnsubscribe",
                                                          "params": [sid]}))
                            self.subs = len(subs)

                        await subscribe(list(self.wallets))
                        self.connected = True
                        up_since = time.time()
                        self.connected_since = up_since
                        if self.reconnects:
                            # 14 Ekim: kopmada kaçmış olabilecek SATIŞLAR için açık pozisyonların trader'ları hemen
                            # (tam denetim 2 dk sürüyordu -> çıkışlar geç kalıyordu)
                            asyncio.create_task(self.priority_audit("yeniden bağlanma"))
                        # yeniden bağlanma denetimi en fazla RECONNECT_AUDIT_SEC'te bir (bağlantı sık kopuyorsa her
                        # seferinde 123 cüzdanı okumak isteği katlıyordu)
                        if self.reconnects and up_since - self._reconnect_audit >= self.RECONNECT_AUDIT_SEC:
                            self._reconnect_audit = up_since
                            asyncio.create_task(self.audit_once("yeniden bağlanma"))
                        while True:
                            if self._resubscribe.is_set():
                                # 14 Ekim: cüzdan listesi değişti -> AYNI bağlantıda ekle / çıkar (eskiden bağlantı
                                # baştan kuruluyordu; arada gelen işlemler ~2 dk sonra denetimde bulunuyordu)
                                self._resubscribe.clear()
                                want = set(self.wallets)
                                have = set(by_addr) | {a for k, a in pending.values() if k == "sub"}
                                await unsubscribe([a for a in list(by_addr) if a not in want])
                                await subscribe([a for a in self.wallets if a not in have])
                                continue
                            if self.using_fallback and time.time() - (self.connected_since or 0) > 1800:
                                self.fail_streak = 0  # 30 dk yedekte kaldık: ana sunucuyu tekrar dene
                                log.info("Solana: ana sunucuya (Helius) dönülmeye çalışılıyor")
                                break
                            try:
                                raw = await asyncio.wait_for(ws.recv(), timeout=2)
                            except asyncio.TimeoutError:
                                continue
                            msg = json.loads(raw)
                            if msg.get("id") in pending:
                                kind, addr = pending.pop(msg["id"])
                                if kind != "sub":
                                    continue                # abonelik bırakma onayı
                                if "result" in msg:
                                    sid = msg["result"]
                                    if addr in self.wallets:
                                        subs[sid], by_addr[addr] = addr, sid
                                    else:                   # beklerken listeden çıkarıldı
                                        by_addr[addr] = sid
                                        await unsubscribe([addr])
                                    self.subs = len(subs)
                                    if not any(k == "sub" for k, _ in pending.values()):
                                        self.disconnected_since = None
                                        log.info("Solana: %d cüzdan anlık izleniyor%s", len(subs),
                                                 " (YEDEK sunucu)" if self.using_fallback else "")
                                else:
                                    err = msg.get("error") or {}
                                    if isinstance(err, dict) and err.get("code") in (-32005, 429, -32429):
                                        # sağlayıcı hız sınırı: 3 sn sonra eksik abonelikler yeniden gönderilir
                                        self.sub_retries = getattr(self, "sub_retries", 0) + 1
                                        asyncio.get_running_loop().call_later(3.0, self._resubscribe.set)
                                    else:
                                        log.warning("Solana abonelik hatası (%s): %s", self.wallets.get(addr), err)
                            elif msg.get("method") == "logsNotification":
                                p = msg.get("params") or {}
                                addr = subs.get(p.get("subscription"))
                                val = ((p.get("result") or {}).get("value")) or {}
                                sig = val.get("signature")
                                self.notifications += 1
                                self.last_notification = time.time()
                                if addr and addr in self.wallets and sig and not val.get("err") and self._mark(sig):
                                    if surely_not_swap(val.get("logs")):
                                        self.skipped_nonswap += 1
                                    else:
                                        asyncio.create_task(self._handle(sig, addr, "ws"))
                except asyncio.CancelledError:
                    raise
                except Exception as e:  # noqa: BLE001
                    self.connected = False
                    self.subs = 0               # 15 Ekim: panel eski abone sayısını göstermesin
                    self.disconnected_since = self.disconnected_since or time.time()
                    self.reconnects += 1
                    stable = up_since is not None and time.time() - up_since >= self.STABLE_SEC
                    if stable:
                        backoff = 1           # bağlantı bir süre ayakta kaldı: kısa beklemeyle yeniden dene
                    if self.using_fallback:
                        self.fail_streak = 0  # yedek de koptu: bir sonraki deneme yine ana sunucu (yedekte takılma)
                    elif not stable:
                        self.fail_streak += 1
                    else:
                        self.fail_streak = 1
                    code = getattr(getattr(e, "response", None), "status_code", None)
                    log.warning("Solana bağlantısı koptu (%s%s%s), %ss sonra yeniden", type(e).__name__,
                                f" HTTP {code}" if code else "",
                                f": {str(e)[:120]}" if str(e) else "", backoff)
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, 30)
                finally:
                    self._ws = None
        finally:
            audit.cancel()
            prime.cancel()

    async def _audit_loop(self):
        # 15 Ekim: aralık her 15 sn'de yeniden değerlendirilir (eskiden açılışta henüz bağlanmamış izleyici 'bağlantı
        # yok' sayılıp 5 dk sonra tüm cüzdanları tarıyordu)
        last = time.time()
        while True:
            await asyncio.sleep(15)
            sec = max(60, float(self.audit_sec_fn()))
            if not self.connected:
                sec = min(sec, self.DOWN_AUDIT_SEC)   # anlık izleme yokken denetim tek kaynak: daha sık
            if time.time() - last >= sec:
                last = time.time()
                await self.audit_once("periyodik" if self.connected else "bağlantı yok")

    async def audit_once(self, why: str):
        """Her cüzdanın son işlemlerini oku; görülmemiş olanları işle (WebSocket kaçırmış demektir).
        Aynı anda yalnız bir denetim çalışır; çalışan varsa yenisi atlanır."""
        if self._auditing:
            return
        self._auditing = True
        try:
            await self._audit(why)
        finally:
            self._auditing = False

    async def priority_audit(self, why: str):
        """Açık pozisyonu olan trader'ların cüzdanları (az sayıda) - kilitsiz, hemen."""
        try:
            prio = [w for w in (self.priority_fn() or ()) if w in self.wallets]
        except Exception:  # noqa: BLE001
            prio = []
        if prio:
            await self._audit(f"{why}, öncelikli", prio)

    async def _audit(self, why: str, wallets: list | None = None):
        found = 0
        if wallets is None:          # 14 Ekim: açık pozisyonların trader'ları önce
            try:
                prio = set(self.priority_fn() or ())
            except Exception:  # noqa: BLE001
                prio = set()
            wallets = sorted(self.wallets, key=lambda w: w not in prio)
        for addr in list(wallets):
            try:
                sigs = await self.rpc.call("getSignaturesForAddress", [addr, {"limit": 15}]) or []
            except Exception as e:  # noqa: BLE001
                log.debug("denetim %s: %s", short(addr), e)
                continue
            # 15 Ekim: açılışta taranmamış cüzdan (laboratuvar izleyicisi): eski işlemleri 'görüldü' say, yalnız son
            # 3 dk'dakileri işle (eskiden yüzlerce eski işlem 'kaçırılmış' diye baştan işleniyordu)
            fresh_only = not self.prime_enabled and addr not in self._primed
            if fresh_only:
                self._primed.add(addr)
            for s in reversed(sigs):
                if fresh_only and time.time() - (s.get("blockTime") or 0) >= 180:
                    self.seen[s["signature"]] = None
                    continue
                if s.get("err") or not self._mark(s["signature"]):
                    continue
                if time.time() - (s.get("blockTime") or 0) > 3 * 3600:
                    continue
                if await self._handle(s["signature"], addr, "audit"):
                    found += 1
            await asyncio.sleep(0.15)
        self.last_audit = time.time()
        if found:
            log.warning("Denetim (%s): WebSocket'in kaçırdığı %d alım-satım bulundu ve işlendi", why, found)

    async def _handle(self, sig: str, addr: str, via: str) -> bool:
        try:
            tx = await self.rpc.get_tx(sig)
            if tx is None:
                # işlem OKUNAMADI (429 / ağ): 'görüldü' işaretini kaldır ki denetim tekrar denesin (en fazla 3 kez);
                # yoksa trader'ın bu işlemi (belki bir SATIŞ) kalıcı olarak kaybolurdu
                n = self._retry.get(sig, 0) + 1
                if n <= 3:
                    self._retry[sig] = n
                    self.seen.pop(sig, None)
                if len(self._retry) > 2000:
                    self._retry.clear()
                return False
            p = parse_swap(tx, addr)
            if not p:
                return False
            ts = p["ts"] or time.time()
            sol_usd = await self.sol_usd_fn()
            usd = swap_usd(p, sol_usd)
            price = (usd / p["amount"]) if usd and p["amount"] else None
            if via == "ws":
                self.swaps_ws += 1
            elif via == "audit":
                self.swaps_audit += 1
            self.emit({"uid": f"sol:{sig}:{p['mint']}", "wallet": addr, "side": p["side"], "mint": p["mint"],
                       "amount": p["amount"], "usd": usd, "trader_price_usd": price, "ts": ts,
                       "lag": max(0.0, time.time() - ts), "source": f"chain-{via}", "sig": sig,
                       "fraction": sell_fraction(p["amount"], p["remaining"]) if p["side"] == "sell" else None})
            return True
        except Exception:  # noqa: BLE001
            log.exception("Solana işlemi işlenemedi %s", short(sig))
            return False

    def health(self) -> dict:
        total = self.swaps_ws + self.swaps_audit
        return {"connected": self.connected, "wallets": len(self.wallets), "subs": self.subs,
                "notifications": self.notifications, "last_notification": self.last_notification,
                "swaps_ws": self.swaps_ws, "swaps_audit": self.swaps_audit, "skipped_nonswap": self.skipped_nonswap,
                "catch_rate": (self.swaps_ws / total * 100) if total else None,
                "last_audit": self.last_audit, "reconnects": self.reconnects, "fallback": self.using_fallback,
                "disconnected_since": self.disconnected_since, "rpc_per_hour": self.rpc.calls_per_hour(),
                "rpc_methods": self.rpc.methods_per_hour(),
                "rpc_fallbacks": self.rpc.fallbacks, "rpc_last_error": self.rpc.last_error}
