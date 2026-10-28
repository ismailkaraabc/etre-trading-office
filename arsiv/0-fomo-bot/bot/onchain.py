"""Takip edilen trader'ların cüzdanlarını DOĞRUDAN zincirden izler.

Neden: fomoapi.io'nun /ws/alerts akışı FOMO uygulamasının yayınladığı akıştır; FOMO bir
işlemi zincirde gerçekleştikten ~15 sn sonra yayınlar, üstüne akışın kendi gecikmesi
eklenir. Cüzdanı zincirden izlemek bu gecikmeyi birkaç saniyeye indirir ve FOMO'nun
akışına hiç düşmeyen işlemleri de yakalar.

Akış:
  1) WalletBook: trader handle -> {solana, evm} cüzdan adresi (fomoapi.io /v2/users/{handle},
     trader başına BİR KEZ 2.500 kredi; data/wallets.json'a kaydedilir, Sıfırla silmez).
  2) SolanaWatcher: her cüzdan için logsSubscribe (WebSocket). Cüzdanın geçtiği her işlem
     gelince getTransaction ile token/SOL/USDC bakiye değişimi okunur -> alım/satım.
  3) EvmWatcher (Robinhood, BNB, Base, Ethereum): her birkaç saniyede yeni bloklardaki
     ERC-20 Transfer olaylarını cüzdan filtresiyle çeker -> alım/satım.
Çıktı, fomoapi.io alarmıyla AYNI biçimde bir sözlüktür (source="onchain"); motor değişmez.
Sadece OKUR; hiçbir işlem göndermez.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections import Counter, OrderedDict
from pathlib import Path

import httpx

log = logging.getLogger("onchain")

FOMOAPI = "https://api.fomoapi.io"
DEXSCREENER = "https://api.dexscreener.com"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
# ERC-4337 EntryPoint sözleşmeleri (v0.6, v0.7, v0.8): akıllı hesap işlemleri bunlar üzerinden gönderilir
ENTRYPOINTS = {"0x5ff137d4b0fdcd49dca30c7cf57e578a026d2789", "0x0000000071727de22e5e9d8baf0edac6f37da032",
               "0x4337084d9e255ff0702461cf8895ce9e3b5ff108"}
WSOL = "So11111111111111111111111111111111111111112"
USDC_SOL = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDT_SOL = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYb"
DEX_SLUGS = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base",
             "robinhood": "robinhood", "monad": "monad"}


def short(addr: str | None) -> str:
    return f"{addr[:4]}…{addr[-4:]}" if addr and len(addr) > 10 else (addr or "-")


# --------------------------------------------------------------------------- cüzdanlar
class WalletBook:
    """handle -> {"handle", "solana", "evm"}; fomoapi.io'dan bir kez çekilip dosyada saklanır."""

    def __init__(self, path: Path, api_key: str | None, fetch=None):
        self.path = Path(path)
        self.api_key = api_key
        self._fetch = fetch or self._fetch_http
        self.data: dict[str, dict] = {}
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - dosya yok/bozuk -> boş başla
            self.data = {}

    def _save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            log.warning("cüzdan listesi kaydedilemedi: %s", e)

    async def _fetch_http(self, handle: str) -> dict:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=45, headers=headers) as c:
            r = await c.get(f"{FOMOAPI}/v2/users/{handle}")
            r.raise_for_status()
            return r.json()

    @staticmethod
    def _wallets_of(payload) -> dict:
        """Önce bilinen biçim ({"wallets": {"solana","evm"}}, gerekirse {"data": {...}} içinde),
        bulunamazsa adında 'wallet' geçen HER alanda adres biçimli değer aranır."""
        sol = evm = None
        for obj in (payload, (payload or {}).get("data") if isinstance(payload, dict) else None):
            if isinstance(obj, dict) and isinstance(obj.get("wallets"), dict):
                w = obj["wallets"]
                s = w.get("solana") or w.get("sol")
                e = w.get("evm") or w.get("eth") or w.get("ethereum") or w.get("robinhood") or w.get("base")
                sol = s if isinstance(s, str) and SOL_RE.fullmatch(s) else None
                evm = e.lower() if isinstance(e, str) and EVM_RE.fullmatch(e) else None
                break
        if not (sol or evm):
            found = {"solana": [], "evm": []}
            _scan_wallets(payload, found, "")
            sol = sol or (found["solana"][0] if found["solana"] else None)
            evm = evm or (found["evm"][0] if found["evm"] else None)
        return {"solana": sol, "evm": evm}

    def get(self, handle: str) -> dict:
        return self.data.get(handle.lower()) or {}

    def set_wallet(self, handle: str, kind: str, addr: str):
        """Zincirden bulunan cüzdanı kaydet (kind: 'solana' | 'evm'). Eskisi varsa 'replaced' listesinde saklanır."""
        e = self.data.setdefault(handle.lower(), {"handle": handle, "solana": None, "evm": None,
                                                  "checked": time.time()})
        e.pop("missing", None)
        e.pop("empty", None)
        old = e.get(kind)
        new = addr if kind == "solana" else addr.lower()
        if old and old != new:
            e.setdefault("replaced", []).append({"kind": kind, "addr": old, "ts": time.time()})
        e[kind] = new
        e.setdefault("found_onchain", []).append(kind)
        self._save()

    async def resolve(self, handles: list[str]) -> dict[str, dict]:
        out = {}
        for h in dict.fromkeys(handles):
            key = h.lower()
            hit = self.data.get(key)
            if hit:
                age = time.time() - hit.get("checked", 0)
                has = bool(hit.get("solana") or hit.get("evm"))
                # 404 günde bir, boş dönen 7 günde bir yeniden sorulur (her sorgu 2.500 kredi)
                if has or (hit.get("missing") and age < 86400) or (not hit.get("missing") and age < 7 * 86400):
                    if has:
                        out[key] = hit
                    continue
            try:
                payload = await self._fetch(h)
            except Exception as e:  # noqa: BLE001
                code = getattr(getattr(e, "response", None), "status_code", None)
                if code == 404:
                    self.data[key] = {"handle": h, "missing": True, "checked": time.time()}
                    self._save()
                    log.warning("Zincir izleme: '%s' fomoapi.io'da bulunamadı (404) - handle'ı kontrol edin", h)
                else:
                    log.warning("Zincir izleme: '%s' cüzdanı alınamadı (%s) - bir sonraki başlatmada tekrar denenecek",
                                h, f"HTTP {code}" if code else type(e).__name__)
                continue
            w = self._wallets_of(payload)
            entry = {"handle": h, **w, "checked": time.time()}
            self.data[key] = entry
            self._save()
            if w["solana"] or w["evm"]:
                log.info("Zincir izleme: %s cüzdanları bulundu - Solana %s, EVM %s (2.500 kredi, bir kez)",
                         h, short(w["solana"]), short(w["evm"]))
                out[key] = entry
            else:
                keys = sorted(payload.keys())[:40] if isinstance(payload, dict) else type(payload).__name__
                wf = payload.get("wallets") if isinstance(payload, dict) else None
                log.warning("Zincir izleme: fomoapi.io '%s' için cüzdan adresi vermedi (wallets=%r; alanlar: %s). "
                            "Cüzdan, bu trader'ın akıştaki işlemlerinden zincirde aranacak.", h, wf, keys)
        return out


SOL_RE = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")
EVM_RE = re.compile(r"0x[0-9a-fA-F]{40}")


def _scan_wallets(obj, found: dict, path: str):
    """Adında 'wallet' geçen alanlardaki adres biçimli değerleri topla (token adreslerini karıştırmamak için
    yalnızca 'wallet' yolları)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            _scan_wallets(v, found, f"{path}.{str(k).lower()}")
    elif isinstance(obj, list):
        for v in obj[:50]:
            _scan_wallets(v, found, path)
    elif isinstance(obj, str) and "wallet" in path:
        if EVM_RE.fullmatch(obj):
            found["evm"].append(obj.lower())
        elif SOL_RE.fullmatch(obj):
            found["solana"].append(obj)


# --------------------------------------------------------------------------- token bilgisi
class TokenInfo:
    """DexScreener'dan sembol + fiyat (önbellekli). EVM'de 'ödeme' token'larını (WETH/USDC...)
    de öğrenir: bir memecoin'in havuzlarının karşı tarafındaki token ödeme token'ıdır."""

    def __init__(self, client: httpx.AsyncClient | None = None, ttl: float = 20.0):
        self.client = client or httpx.AsyncClient(timeout=10)
        self.ttl = ttl
        self._cache: dict[tuple, tuple[float, tuple[str | None, float | None]]] = {}
        self.learned_quotes: dict[str, set[str]] = {}
        self._sol_price: tuple[float, float] = (0.0, 0.0)

    async def get(self, chain: str, addr: str) -> tuple[str | None, float | None]:
        key = (chain, addr.lower() if chain != "solana" else addr)
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        symbol, price = None, None
        slug = DEX_SLUGS.get(chain)
        if slug:
            try:
                r = await self.client.get(f"{DEXSCREENER}/tokens/v1/{slug}/{addr}")
                pairs = r.json() if r.status_code == 200 else []
                pairs = pairs if isinstance(pairs, list) else (pairs.get("pairs") or [])
                best_liq = -1.0
                for p in pairs:
                    base, quote = p.get("baseToken") or {}, p.get("quoteToken") or {}
                    same = (base.get("address") or "").lower() == addr.lower()
                    if same and quote.get("address") and chain != "solana":
                        self.learned_quotes.setdefault(chain, set()).add(quote["address"].lower())
                    liq = float((p.get("liquidity") or {}).get("usd") or 0)
                    if same and liq > best_liq:
                        best_liq = liq
                        symbol = base.get("symbol") or symbol
                        try:
                            price = float(p.get("priceUsd"))
                        except (TypeError, ValueError):
                            pass
            except Exception as e:  # noqa: BLE001
                log.debug("DexScreener %s %s: %s", chain, addr, e)
        self._cache[key] = (time.monotonic(), (symbol, price))
        return symbol, price

    async def sol_usd(self) -> float | None:
        t, p = self._sol_price
        if p and time.monotonic() - t < 60:
            return p
        try:
            r = await self.client.get("https://lite-api.jup.ag/price/v3", params={"ids": WSOL})
            p = float(r.json()[WSOL]["usdPrice"])
        except Exception:  # noqa: BLE001
            _, p = await self.get("solana", WSOL)
        if p:
            self._sol_price = (time.monotonic(), p)
        return p or None

    async def aclose(self):
        await self.client.aclose()


def sell_fraction(sold: float, remaining: float | None) -> float | None:
    """Trader'ın elindekinin ne kadarını sattığı (0-1). Kalan bakiye bilinmiyorsa None."""
    if remaining is None or sold <= 0 or remaining < 0:
        return None
    return round(min(1.0, sold / (sold + remaining)), 4)


def _alert(side, handle, symbol, token, chain, usd, ts, event_id, lag=None, fraction=None) -> dict:
    a = {"type": "alert", "alertType": side, "trader": handle, "token": symbol or short(token),
         "tokenAddress": token, "chain": chain, "usdValue": round(usd, 2) if usd is not None else None,
         "ts": int(ts * 1000), "eventId": event_id, "source": "onchain", "lagSec": lag}
    if side == "sell" and fraction is not None:
        a["sellFraction"] = fraction
    return a


# --------------------------------------------------------------------------- Solana
def parse_solana_tx(tx: dict, wallet: str) -> dict | None:
    """getTransaction (jsonParsed) -> cüzdanın bu işlemdeki alım/satımı ya da None.

    Alım: cüzdanın bir token bakiyesi arttı VE karşılığında SOL/USDC azaldı.
    Satım: token azaldı VE SOL/USDC arttı. (Başkasının gönderdiği hediye/spam token alım sayılmaz.)
    """
    if not isinstance(tx, dict):
        return None
    meta = tx.get("meta") or {}
    if meta.get("err"):
        return None
    keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
    keys = [k.get("pubkey") if isinstance(k, dict) else k for k in keys]
    sol_delta = 0.0
    if wallet in keys:
        i = keys.index(wallet)
        pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
        if i < len(pre) and i < len(post):
            sol_delta = (post[i] - pre[i]) / 1e9

    def amt(b):
        ui = b.get("uiTokenAmount") or {}
        try:
            return float(ui.get("uiAmountString") or ui.get("uiAmount") or 0)
        except (TypeError, ValueError):
            try:
                return int(ui.get("amount") or 0) / 10 ** int(ui.get("decimals") or 0)
            except (TypeError, ValueError):
                return 0.0

    deltas: dict[str, float] = {}
    for sign, bals in ((-1, meta.get("preTokenBalances") or []), (1, meta.get("postTokenBalances") or [])):
        for b in bals:
            if b.get("owner") == wallet and b.get("mint"):
                deltas[b["mint"]] = deltas.get(b["mint"], 0.0) + sign * amt(b)
    quote_sol = sol_delta + deltas.pop(WSOL, 0.0)
    stable = deltas.pop(USDC_SOL, 0.0) + deltas.pop(USDT_SOL, 0.0)
    cands = {m: v for m, v in deltas.items() if abs(v) > 0}
    if not cands:
        return None
    mint, delta = max(cands.items(), key=lambda kv: abs(kv[1]))
    side = "buy" if delta > 0 else "sell"
    if side == "buy" and not (quote_sol < -0.003 or stable < -0.5):
        return None  # karşılığında ödeme yok: hediye/spam token
    if side == "sell" and not (quote_sol > 0.0005 or stable > 0.5):
        return None  # karşılığında para gelmemiş: başka cüzdana gönderim
    remaining = sum(amt(b) for b in meta.get("postTokenBalances") or []
                    if b.get("owner") == wallet and b.get("mint") == mint)
    return {"side": side, "mint": mint, "amount": abs(delta), "quote_sol": quote_sol,
            "stable": stable, "ts": tx.get("blockTime"), "remaining": remaining}



# Solana işlem sürümü: v0 ve 2026'da gelen v1. Sunucu daha yenisini isterse mesajdan okuyup uyum sağlarız.
_SOL_TX_VERSION = [1]
_VER_RE = re.compile(r"maxSupportedTransactionVersion\D{0,5}(\d+)|version \((\d+)\)")


async def solana_get_tx(client: httpx.AsyncClient, url: str, sig: str, tries: int = 6) -> dict | None:
    """getTransaction (jsonParsed). Bildirim bazen işlem sorgulanabilir olmadan gelir -> birkaç kez dener.
    Sunucu hata döndürürse (ör. desteklenmeyen işlem sürümü) SESSİZCE düşürmez: sürümü yükseltir ya da loglar."""
    last_err = None
    for attempt in range(tries):
        body = {"jsonrpc": "2.0", "id": 1, "method": "getTransaction",
                "params": [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": _SOL_TX_VERSION[0],
                                 "commitment": "confirmed"}]}
        try:
            j = (await client.post(url, json=body)).json()
        except Exception as e:  # noqa: BLE001
            last_err = type(e).__name__
            j = {}
        if j.get("result"):
            return j["result"]
        err = j.get("error")
        if err:
            msg = str(err.get("message") if isinstance(err, dict) else err)
            last_err = msg[:160]
            m = _VER_RE.search(msg)
            if "version" in msg.lower() and m:
                v = int(m.group(1) or m.group(2))
                if v > _SOL_TX_VERSION[0]:
                    _SOL_TX_VERSION[0] = v
                    log.info("Solana: işlem sürümü %d desteği açıldı", v)
                    continue
        await asyncio.sleep(0.4 * (attempt + 1))
    if last_err:
        log.warning("Solana işlem okunamadı %s: %s", short(sig), last_err)
    return None


def payment_usd(p: dict, sol_price: float | None) -> float | None:
    """İşlemin dolar karşılığı: ödemenin (alımda) / gelirin (satışta) USDC ve SOL ayaklarının toplamı."""
    sign = -1 if p["side"] == "buy" else 1
    stable = max(0.0, sign * p["stable"])
    sol = max(0.0, sign * p["quote_sol"])
    if sol and not sol_price:
        return stable or None
    return stable + sol * (sol_price or 0)


class SolanaWatcher:
    def __init__(self, ws_url: str, http_url: str, wallets: dict[str, str], emit, info: TokenInfo,
                 commitment: str = "confirmed"):
        self.ws_url, self.http_url = ws_url, http_url
        self.wallets = wallets  # adres -> handle
        self.emit, self.info, self.commitment = emit, info, commitment
        self.http = httpx.AsyncClient(timeout=15)
        self._seen: OrderedDict[str, None] = OrderedDict()
        self._ws = None
        self._pending: dict[int, str] = {}
        self._next_id = 0

    async def _subscribe(self, ws, addr: str):
        self._next_id += 1
        self._pending[self._next_id] = addr
        await ws.send(json.dumps({"jsonrpc": "2.0", "id": self._next_id, "method": "logsSubscribe",
                                  "params": [{"mentions": [addr]}, {"commitment": self.commitment}]}))

    async def add(self, addr: str, handle: str):
        """Çalışırken yeni cüzdan ekle (zincirden bulunan cüzdanlar için)."""
        if addr in self.wallets:
            return
        self.wallets[addr] = handle
        if self._ws is not None:
            try:
                await self._subscribe(self._ws, addr)
            except Exception:  # noqa: BLE001 - yeniden bağlanınca zaten abone olunur
                pass

    async def run(self):
        import websockets

        from .sources import describe_close
        backoff = 1
        while True:
            try:
                async with websockets.connect(self.ws_url, ping_interval=20, ping_timeout=20,
                                              max_size=None) as ws:
                    self._pending, subs = {}, {}
                    for addr in list(self.wallets):
                        await self._subscribe(ws, addr)
                    self._ws = ws
                    backoff = 1
                    announced = False
                    async for raw in ws:
                        msg = json.loads(raw)
                        if msg.get("id") in self._pending:
                            addr = self._pending.pop(msg["id"])
                            if "result" in msg:
                                subs[msg["result"]] = addr
                                if not self._pending:
                                    what = "izleniyor" if not announced else "izleniyor (yeni cüzdan eklendi)"
                                    announced = True
                                    log.info("Solana: %d cüzdan zincirden %s (%s)", len(subs), what,
                                             ", ".join(self.wallets[a] for a in subs.values()))
                            else:
                                log.warning("Solana abonelik hatası (%s): %s", self.wallets[addr], msg.get("error"))
                        elif msg.get("method") == "logsNotification":
                            p = msg.get("params") or {}
                            addr = subs.get(p.get("subscription"))
                            val = ((p.get("result") or {}).get("value")) or {}
                            sig = val.get("signature")
                            if not addr or not sig or val.get("err") or sig in self._seen:
                                continue
                            self._seen[sig] = None
                            if len(self._seen) > 5000:
                                self._seen.popitem(last=False)
                            asyncio.create_task(self._handle(sig, addr, time.time()))
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                self._ws = None
                why = describe_close(e) or type(e).__name__
                log.warning("Solana zincir bağlantısı koptu (%s), %ss sonra yeniden", why, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    async def _get_tx(self, sig: str) -> dict | None:
        return await solana_get_tx(self.http, self.http_url, sig)

    async def _handle(self, sig: str, addr: str, seen_at: float):
        try:
            tx = await self._get_tx(sig)
            p = parse_solana_tx(tx, addr)
            if not p:
                return
            usd = payment_usd(p, await self.info.sol_usd())
            symbol, _ = await self.info.get("solana", p["mint"])
            ts = p["ts"] or seen_at
            self.emit(_alert(p["side"], self.wallets[addr], symbol, p["mint"], "solana", usd, ts,
                             f"sol:{sig}:{p['mint']}", lag=max(0.0, time.time() - ts),
                             fraction=sell_fraction(p["amount"], p.get("remaining"))))
        except Exception:  # noqa: BLE001
            log.exception("Solana işlemi işlenemedi")

    async def aclose(self):
        await self.http.aclose()


# --------------------------------------------------------------------------- EVM
_RANGE_RE = re.compile(r"(\d+)\s*block range|block range[^\d]{0,40}(\d+)|up to (?:a )?(\d+)\s*block", re.I)


def _range_limit(msg: str) -> int | None:
    """'...eth_getLogs requests with up to a 10 block range...' -> 10. Aralık hatası değilse None."""
    m = _RANGE_RE.search(msg)
    if m:
        return max(1, int(next(g for g in m.groups() if g)))
    if "block range" in msg.lower() or ("free tier" in msg.lower() and "getlogs" in msg.lower()):
        return 10
    return None


def _pad(addr: str) -> str:
    return "0x" + "0" * 24 + addr.lower()[2:]


def group_transfers(logs: list[dict], wallets: set[str]) -> dict[tuple[str, str], dict]:
    """Transfer olaylarını (işlem, cüzdan) bazında topla -> {token: ham net miktar, "_block": n}."""
    out: dict[tuple[str, str], dict] = {}
    seen = set()
    for lg in logs:
        topics = lg.get("topics") or []
        if len(topics) != 3 or (topics[0] or "").lower() != TRANSFER_TOPIC:
            continue  # ERC-721 (4 topic) ve diğerleri
        uid = (lg.get("transactionHash"), lg.get("logIndex"))
        if uid in seen:
            continue
        seen.add(uid)
        frm, to = "0x" + topics[1][-40:].lower(), "0x" + topics[2][-40:].lower()
        try:
            value = int(lg.get("data") or "0x0", 16)
        except ValueError:
            continue
        token = (lg.get("address") or "").lower()
        for w, sign in ((frm, -1), (to, 1)):
            if w in wallets:
                g = out.setdefault((lg["transactionHash"], w), {"_block": lg.get("blockNumber")})
                g[token] = g.get(token, 0) + sign * value
    return out


class EvmWatcher:
    def __init__(self, chain: str, rpc_url: str, wallets: dict[str, str], emit, info: TokenInfo,
                 poll_sec: float = 1.5, quotes: set[str] | None = None, max_range: int = 100,
                 client: httpx.AsyncClient | None = None, ws_url: str | None = None):
        self.chain, self.rpc_url, self.ws_url = chain, rpc_url, ws_url
        self.mode = "ws" if ws_url else "logs"
        self.last_block: int | None = None
        self._seen_logs: OrderedDict[tuple, None] = OrderedDict()
        self.wallets = {a.lower(): h for a, h in wallets.items()}
        self.emit, self.info = emit, info
        self.poll_sec, self.max_range = poll_sec, max_range
        self.quotes = {q.lower() for q in (quotes or set())}
        self.client = client or httpx.AsyncClient(timeout=15)
        self._decimals: dict[str, int] = {}
        self._block_ts: OrderedDict[int, float] = OrderedDict()

    async def _rpc(self, method: str, params: list):
        r = await self.client.post(self.rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        j = r.json()
        if j.get("error"):
            raise RuntimeError(f"{method}: {j['error']}")
        return j.get("result")

    async def _decimals_of(self, token: str) -> int:
        if token not in self._decimals:
            try:
                res = await self._rpc("eth_call", [{"to": token, "data": "0x313ce567"}, "latest"])
                self._decimals[token] = int(res, 16) if res and res != "0x" else 18
            except Exception:  # noqa: BLE001
                self._decimals[token] = 18
        return self._decimals[token]

    async def _ts_of(self, block_hex) -> float:
        try:
            n = int(block_hex, 16)
        except (TypeError, ValueError):
            return time.time()
        if n not in self._block_ts:
            try:
                b = await self._rpc("eth_getBlockByNumber", [hex(n), False])
                self._block_ts[n] = float(int(b["timestamp"], 16))
            except Exception:  # noqa: BLE001
                return time.time()
            if len(self._block_ts) > 500:
                self._block_ts.popitem(last=False)
        return self._block_ts[n]

    async def _balance_of(self, token: str, wallet: str, block_hex) -> int | None:
        """Cüzdanın işlemden SONRAKİ token bakiyesi (ham). Okunamazsa None (o zaman tam çıkış varsayılır)."""
        data = "0x70a08231" + "0" * 24 + wallet.lower()[2:]
        for tag in ([block_hex] if block_hex else []) + ["latest"]:
            try:
                res = await self._rpc("eth_call", [{"to": token, "data": data}, tag])
                if res and res != "0x":
                    return int(res, 16)
            except Exception:  # noqa: BLE001 - bazı sunucular eski blokta durum sorgusuna izin vermez
                continue
        return None

    def _is_quote(self, token: str) -> bool:
        return token in self.quotes or token in self.info.learned_quotes.get(self.chain, set())

    def add(self, addr: str, handle: str, quiet: bool = False):
        """Çalışırken yeni cüzdan ekle (zincirden bulunan cüzdanlar için); bir sonraki turda devreye girer."""
        if addr.lower() not in self.wallets:
            self.wallets[addr.lower()] = handle
            if not quiet:
                log.info("%s: %s cüzdanı izlemeye eklendi (%s)", self.chain, handle, short(addr))

    async def _logs_mode(self, frm: int, to: int) -> list[dict]:
        """Blok aralığındaki cüzdan transferleri. Sunucu aralığı sınırlıyorsa (ör. Alchemy ücretsiz planı:
        istek başına en fazla 10 blok) sınırı mesajdan öğrenip aralığı parçalara bölerek tekrar dener."""
        try:
            return await self._logs_once(frm, to)
        except RuntimeError as e:
            limit = _range_limit(str(e))
            if limit is None or to - frm + 1 <= 1:
                raise
            if limit < self.max_range:
                log.info("%s: sunucu getLogs'u %d blokla sınırlıyor (ücretsiz plan) - sorgular bölünerek yapılacak",
                         self.chain, limit)
                self.max_range = limit
            step = max(1, min(limit, (to - frm + 1) // 2))
            out = []
            for start in range(frm, to + 1, step):
                out += await self._logs_once(start, min(to, start + step - 1))
            return out

    async def _logs_once(self, frm: int, to: int) -> list[dict]:
        padded = [_pad(a) for a in self.wallets]
        rng = {"fromBlock": hex(frm), "toBlock": hex(to)}
        return (await self._rpc("eth_getLogs", [{**rng, "topics": [TRANSFER_TOPIC, padded]}]) or []) + \
               (await self._rpc("eth_getLogs", [{**rng, "topics": [TRANSFER_TOPIC, None, padded]}]) or [])

    async def _blocks_mode(self, frm: int, to: int) -> list[dict]:
        """Sunucu adres filtresiz log sorgusuna izin vermiyorsa: her yeni bloğun işlemlerine bak,
        izlenen cüzdanın GÖNDERDİĞİ işlemlerin makbuzundaki Transfer olaylarını al."""
        logs = []
        for n in range(frm, to + 1):
            b = await self._rpc("eth_getBlockByNumber", [hex(n), True]) or {}
            try:
                self._block_ts[n] = float(int(b.get("timestamp", "0x0"), 16))
            except (TypeError, ValueError):
                pass
            for tx in b.get("transactions") or []:
                if isinstance(tx, dict) and (tx.get("from") or "").lower() in self.wallets:
                    rc = await self._rpc("eth_getTransactionReceipt", [tx["hash"]]) or {}
                    for lg in rc.get("logs") or []:
                        logs.append({**lg, "blockNumber": lg.get("blockNumber") or hex(n)})
        return logs

    async def run(self):
        if self.ws_url:
            await self._run_ws()  # sadece WebSocket kalıcı olarak çalışmazsa döner
        await self._run_poll()

    async def _backfill(self, head: int):
        """Bağlantı yokken geçen bloklardaki transferleri getLogs ile tamamla (işlem kaçmasın)."""
        if self.last_block is None or head <= self.last_block:
            return 0
        frm = max(self.last_block + 1, head - 2000)
        for start in range(frm, head + 1, self.max_range):
            await self.process(await self._logs_mode(start, min(head, start + self.max_range - 1)))
        return head - frm + 1

    async def _run_ws(self):
        """ANLIK mod: sunucuya 'bu cüzdanlara/cüzdanlardan token transferi olunca haber ver' aboneliği
        (eth_subscribe logs). Sorgulama yok -> gecikme yok, istek sınırı sorunu yok, kota çok az harcanır."""
        import websockets

        from .sources import describe_close
        fails, announced = 0, False
        while True:
            try:
                async with websockets.connect(self.ws_url, ping_interval=20, ping_timeout=20, max_size=None) as ws:
                    snapshot = set(self.wallets)
                    padded = [_pad(a) for a in snapshot]
                    for i, topics in enumerate(([TRANSFER_TOPIC, padded], [TRANSFER_TOPIC, None, padded]), 1):
                        await ws.send(json.dumps({"jsonrpc": "2.0", "id": i, "method": "eth_subscribe",
                                                  "params": ["logs", {"topics": topics}]}))
                    acks, early = 0, []
                    while acks < 2:  # iki aboneliğin onayı (arada gelen olaylar saklanır)
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
                        if msg.get("id") in (1, 2):
                            if msg.get("error"):
                                raise PermissionError(f"eth_subscribe: {msg['error']}")
                            acks += 1
                        elif msg.get("method") == "eth_subscription":
                            lg = (msg.get("params") or {}).get("result") or {}
                            if not lg.get("removed"):
                                early.append(lg)
                    head = int(await self._rpc("eth_blockNumber", []), 16)
                    filled = await self._backfill(head)
                    self.last_block = max(self.last_block or 0, head)
                    if not announced:
                        log.info("%s: %d cüzdan zincirden ANLIK izleniyor (WebSocket) (%s)", self.chain,
                                 len(snapshot), ", ".join(self.wallets[a] for a in snapshot) or "henüz cüzdan yok")
                        announced = True
                    elif fails or filled:
                        log.info("%s: anlık bağlantı yeniden kuruldu%s", self.chain,
                                 f"; aradaki {filled} blok tarandı" if filled else "")
                    fails = 0
                    buf: list[dict] = early
                    head_checked = time.monotonic()
                    while set(self.wallets) == snapshot:
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=0.3 if buf else 2)
                        except asyncio.TimeoutError:
                            if buf:
                                logs, buf = buf, []
                                await self.process(logs)
                            elif time.monotonic() - head_checked > 30:
                                # sessiz dönem: kopma olursa boşluğu doğru doldurmak için son bloğu güncelle
                                head_checked = time.monotonic()
                                self.last_block = max(self.last_block or 0,
                                                      int(await self._rpc("eth_blockNumber", []), 16))
                            continue
                        msg = json.loads(raw)
                        if msg.get("method") != "eth_subscription":
                            continue
                        lg = (msg.get("params") or {}).get("result") or {}
                        if lg.get("removed"):
                            continue  # zincir yeniden düzenlemesi (reorg): geri alınan olay
                        buf.append(lg)
                        try:
                            self.last_block = max(self.last_block or 0, int(lg.get("blockNumber"), 16))
                        except (TypeError, ValueError):
                            pass
                    if buf:
                        await self.process(buf)
                    log.info("%s: yeni cüzdan eklendi, anlık abonelik yenileniyor", self.chain)
            except asyncio.CancelledError:
                raise
            except PermissionError as e:
                log.warning("%s: sunucu anlık aboneliği desteklemiyor (%s); sorgulama moduna geçildi",
                            self.chain, str(e)[:150])
                self.mode = "logs"
                return
            except Exception as e:  # noqa: BLE001
                fails += 1
                why = describe_close(e) or f"{type(e).__name__}: {str(e)[:100]}"
                if fails <= 3 or fails % 20 == 0:
                    log.warning("%s anlık bağlantı koptu (%s), yeniden bağlanılıyor", self.chain, why)
                if fails >= 8 and not announced:
                    log.warning("%s: anlık bağlantı kurulamıyor; sorgulama moduna geçildi (RPC adresini kontrol edin)",
                                self.chain)
                    self.mode = "logs"
                    return
                await asyncio.sleep(min(30, 2 ** min(fails, 5)))

    async def _run_poll(self):
        last = self.last_block
        fails = 0
        self.mode = "logs"
        while True:
            try:
                latest = int(await self._rpc("eth_blockNumber", []), 16)
                if last is None:
                    last = latest
                    log.info("%s: %d cüzdan zincirden izleniyor (%s)", self.chain, len(self.wallets),
                             ", ".join(self.wallets.values()) or "henüz cüzdan yok")
                elif latest > last and not self.wallets:
                    last = latest
                elif latest > last:
                    cap = self.max_range if self.mode == "logs" else 20
                    frm, to = last + 1, min(latest, last + cap)
                    try:
                        logs = await (self._logs_mode(frm, to) if self.mode == "logs" else self._blocks_mode(frm, to))
                    except RuntimeError as e:
                        msg = str(e).lower()
                        if "beyond current head" in msg or "block not found" in msg:
                            await asyncio.sleep(self.poll_sec)  # yük dengeleyicideki bir sunucu geride: sonra dene
                            continue
                        if "429" in msg or "too many" in msg:  # ücretsiz sunucunun istek sınırı: veri kaybı yok, bekle
                            self._limited = getattr(self, "_limited", 0) + 1
                            if time.time() - getattr(self, "_limited_logged", 0) > 600:
                                self._limited_logged = time.time()
                                log.info("%s: ücretsiz sunucu istek sınırına takılıyor; birkaç sn bekleyip kaldığı "
                                         "bloktan devam ediyor (işlem kaçmaz, en fazla birkaç sn gecikir)", self.chain)
                            await asyncio.sleep(max(3.0, self.poll_sec * 2))
                            continue
                        if self.mode == "logs" and ("address" in msg or "-32701" in msg):
                            self.mode = "blocks"
                            log.info("%s: bu RPC adres filtresiz log sorgusuna izin vermiyor; blokları tek tek "
                                     "okuma moduna geçildi (cüzdanın kendi gönderdiği işlemler izlenir)", self.chain)
                            continue
                        raise
                    await self.process(logs)
                    last = to
                if fails:
                    log.info("%s zincir bağlantısı düzeldi", self.chain)
                fails = 0
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails in (1, 10) or fails % 60 == 0:
                    log.warning("%s zincir sorgusu başarısız (%s: %s) - tekrar deneniyor", self.chain,
                                type(e).__name__, str(e)[:120])
                await asyncio.sleep(min(30, self.poll_sec * fails))
                continue
            await asyncio.sleep(self.poll_sec if self.mode == "logs" or latest - last < 3 else 0.05)

    async def process(self, logs: list[dict]):
        fresh = []
        for lg in logs:
            uid = (lg.get("transactionHash"), lg.get("logIndex"))
            if uid in self._seen_logs:
                continue
            self._seen_logs[uid] = None
            fresh.append(lg)
        while len(self._seen_logs) > 5000:
            self._seen_logs.popitem(last=False)
        for (tx, wallet), g in group_transfers(fresh, set(self.wallets)).items():
            block = g.pop("_block", None)
            cands = {t: v for t, v in g.items() if v and not self._is_quote(t)}
            if len(cands) > 1:  # token->token: DexScreener ile hangisinin ödeme token'ı olduğunu öğren
                for t in list(cands):
                    await self.info.get(self.chain, t)
                cands = {t: v for t, v in cands.items() if not self._is_quote(t)}
            if not cands:
                continue
            token, raw = max(cands.items(), key=lambda kv: abs(kv[1]))
            amount = abs(raw) / 10 ** await self._decimals_of(token)
            symbol, price = await self.info.get(self.chain, token)
            usd = amount * price if price else None
            if usd is not None and usd < 1.0:
                continue  # toz/temettü transferi (ör. hisse token'larının küçük dağıtımları): işlem değil
            ts = await self._ts_of(block)
            frac = None
            if raw < 0:
                left = await self._balance_of(token, wallet, block)
                frac = sell_fraction(abs(raw), left) if left is not None else None
            self.emit(_alert("buy" if raw > 0 else "sell", self.wallets[wallet], symbol, token, self.chain,
                             usd, ts, f"{self.chain}:{tx}:{token}", lag=max(0.0, time.time() - ts), fraction=frac))

    async def aclose(self):
        await self.client.aclose()


# --------------------------------------------------------------------------- iki kaynağı birleştir
class Deduper:
    """Aynı işlem hem zincirden hem fomoapi.io akışından gelebilir. Hangisi önce gelirse o işlenir,
    diğer kaynaktan gelen eşi (aynı trader, zincir, token, yön; `window` sn içinde) atlanır."""

    def __init__(self, window: float = 120.0, now=time.time):
        self.window, self.now = window, now
        self.items: list[dict] = []

    @staticmethod
    def key(a: dict):
        from .config import norm_chain
        chain = norm_chain(a.get("chain"))
        token = a.get("tokenAddress") or ""
        return ((a.get("trader") or "").lower(), chain, token if chain == "solana" else token.lower(),
                a.get("alertType"))

    def accept(self, a: dict) -> bool:
        if a.get("type") != "alert" or a.get("alertType") not in ("buy", "sell") or not a.get("tokenAddress"):
            return True
        t, k, src = self.now(), self.key(a), a.get("source") or "feed"
        self.items = [e for e in self.items if t - e["t"] < self.window]
        for e in self.items:
            if e["k"] == k and e["src"] != src and not e["matched"]:
                e["matched"] = True
                self.last_match_age = t - e["t"]  # ilk kaynak ikinciden kaç sn önce getirdi
                return False
        self.items.append({"k": k, "src": src, "t": t, "matched": False})
        return True


# --------------------------------------------------------------------------- cüzdanı zincirden bul
class WalletFinder:
    """fomoapi.io cüzdan vermediyse: trader'ın akıştaki bir işlemini zincirde ara.

    Akış "ornek_trader 0xTOKEN aldı, ~$500" dediğinde, o token'ın o zaman aralığındaki transferlerinde
    yaklaşık $500'lık token ALAN (satışta: GÖNDEREN) adresler aday olur. Aynı adres FARKLI iki işlemde
    aday çıkarsa (ve başka bir aday onu geçmiyorsa) trader'ın cüzdanı kabul edilir, kaydedilir ve
    doğrudan izlenmeye başlanır.
    """
    LOW, HIGH = 0.6, 1.6  # akıştaki tutar ile zincirdeki tutar arasında izin verilen oran (fiyat oynar)
    NEED = 2

    def __init__(self, cfg, book: WalletBook, info: TokenInfo, on_found, client: httpx.AsyncClient | None = None):
        self.cfg, self.book, self.info, self.on_found = cfg, book, info, on_found
        self.client = client or httpx.AsyncClient(timeout=20)
        self.votes: dict[tuple[str, str], Counter] = {}
        self.seen_events: dict[tuple[str, str], set] = {}
        self.busy: set[tuple[str, str]] = set()
        self._bps: dict[str, tuple[float, float]] = {}
        self._dec: dict[tuple[str, str], int] = {}

    async def _rpc(self, url: str, method: str, params: list):
        r = await self.client.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        j = r.json()
        if j.get("error"):
            raise RuntimeError(f"{method}: {j['error']}")
        return j.get("result")

    def kind_needed(self, handle: str, chain: str) -> str | None:
        kind = "solana" if chain == "solana" else "evm"
        if kind == "evm" and not (self.cfg.onchain.evm_rpc or {}).get(chain):
            return None
        return None if self.book.get(handle).get(kind) else kind

    def kind_of(self, handle: str, chain: str) -> str | None:
        """Cüzdanı BİLİNEN trader için zincir türü (doğrulama modu)."""
        kind = "solana" if chain == "solana" else "evm"
        if kind == "evm" and not (self.cfg.onchain.evm_rpc or {}).get(chain):
            return None
        return kind if self.book.get(handle).get(kind) else None

    async def observe(self, a: dict, verify: bool = False):
        """verify=False: cüzdanı bilinmeyen trader için ara.
        verify=True: cüzdanı bilinen trader'ın bir işlemini zincir KAÇIRDI (akış önce getirdi) -> kayıtlı adres
        yanlış olabilir (ör. fomoapi.io'nun verdiği adres trader'ın komisyon cüzdanı); asıl işlem yapan adresi ara.
        Aynı yeni adres iki işlemde çıkarsa kayıtlı adres onunla değiştirilir."""
        from .config import norm_chain
        if a.get("type") != "alert" or a.get("alertType") not in ("buy", "sell") or not a.get("tokenAddress"):
            return
        handle, chain, side = a.get("trader") or "", norm_chain(a.get("chain")), a["alertType"]
        if handle.lower() not in {t.lower() for t in self.cfg.fomo.traders}:
            return
        kind = self.kind_of(handle, chain) if verify else self.kind_needed(handle, chain)
        current = self.book.get(handle).get(kind) if (verify and kind) else None
        try:
            usd = abs(float(a.get("usdValue") or 0))
        except (TypeError, ValueError):
            usd = 0.0
        if not kind or usd < 20:
            return
        key = (handle.lower(), kind)
        ev = f"{a.get('tokenAddress')}:{side}:{a.get('ts')}"
        if key in self.busy or ev in self.seen_events.setdefault(key, set()):
            return
        self.seen_events[key].add(ev)
        self.busy.add(key)
        if verify:
            log.info("Zincir, %s işlemini kaçırdı (%s %s) - kayıtlı %s cüzdanı (%s) doğru mu diye zincirde aranıyor",
                     handle, side, a.get("token"), "Solana" if kind == "solana" else "EVM", short(current))
        try:
            ts = (a.get("ts") or time.time() * 1000) / 1000.0
            token = a["tokenAddress"]
            cands = await (self.sol_candidates(token, side, usd, ts) if kind == "solana"
                           else self.evm_candidates(chain, token.lower(), side, usd, ts))
        except Exception as e:  # noqa: BLE001
            log.info("Cüzdan arama (%s): zincir sorgusu başarısız (%s)", handle, str(e)[:120] or type(e).__name__)
            return
        finally:
            self.busy.discard(key)
        if not cands:
            log.info("Cüzdan arama (%s): bu işlemle (%s %s ~$%.0f) eşleşen adres bulunamadı", handle, side,
                     a.get("token"), usd)
            return
        if verify and current and (current in cands or current.lower() in cands):
            log.info("Cüzdan doğrulama (%s): işlemi kayıtlı cüzdan yapmış; adres doğru (zincir bağlantısı o an "
                     "kopmuş olabilir)", handle)
            self.votes.pop(key, None)
            return
        votes = self.votes.setdefault(key, Counter())
        for addr in cands:
            votes[addr] += 1
        ranked = votes.most_common(2)
        best, n = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0
        if n >= self.NEED and n > second:
            self.book.set_wallet(handle, kind, best)
            if current:
                log.info("CÜZDAN DÜZELTİLDİ (zincirden): %s %s cüzdanı %s -> %s (%d işlemle eşleşti) - artık "
                         "doğru adres izleniyor", handle, "Solana" if kind == "solana" else "EVM", short(current),
                         best, n)
            else:
                log.info("CÜZDAN BULUNDU (zincirden): %s %s cüzdanı %s (%d işlemle eşleşti) - artık doğrudan izleniyor",
                         handle, "Solana" if kind == "solana" else "EVM", best, n)
            self.votes.pop(key, None)
            await self.on_found(handle, kind, best)
        else:
            log.info("Cüzdan arama (%s): %d aday, en güçlüsü %s (%d/%d eşleşme) - bir işlem daha bekleniyor",
                     handle, len(votes), short(best), n, self.NEED)

    async def _blocks_per_sec(self, url: str, chain: str, latest: int) -> float:
        hit = self._bps.get(chain)
        if hit and time.monotonic() - hit[0] < 600:
            return hit[1]
        span = 500
        a = await self._rpc(url, "eth_getBlockByNumber", [hex(latest), False])
        b = await self._rpc(url, "eth_getBlockByNumber", [hex(max(0, latest - span)), False])
        dt = int(a["timestamp"], 16) - int(b["timestamp"], 16)
        bps = span / dt if dt > 0 else 1.0
        self._bps[chain] = (time.monotonic(), bps)
        return bps

    async def evm_candidates(self, chain: str, token: str, side: str, usd: float, ts: float) -> dict[str, float]:
        url = self.cfg.onchain.evm_rpc[chain]
        latest = int(await self._rpc(url, "eth_blockNumber", []), 16)
        bps = await self._blocks_per_sec(url, chain, latest)
        now = time.time()
        hi = latest - max(0, int((now - (ts + 15)) * bps))
        lo = max(hi - 5000, latest - int((now - (ts - 120)) * bps))
        logs = []
        for start in range(lo, hi + 1, 1000):
            logs += await self._rpc(url, "eth_getLogs", [{"address": token, "topics": [TRANSFER_TOPIC],
                                                          "fromBlock": hex(start),
                                                          "toBlock": hex(min(hi, start + 999))}]) or []
        _, price = await self.info.get(chain, token)
        if not price:
            return {}
        if (chain, token) not in self._dec:
            try:
                res = await self._rpc(url, "eth_call", [{"to": token, "data": "0x313ce567"}, "latest"])
                self._dec[(chain, token)] = int(res, 16) if res and res != "0x" else 18
            except Exception:  # noqa: BLE001
                self._dec[(chain, token)] = 18
        matched = match_evm_transfers(logs, side, usd, price, self._dec[(chain, token)], token, self.LOW, self.HIGH)
        # Kesin eleme: trader'ın cüzdanı işlemi KENDİSİ gönderir; havuzlar/router'lar işlem başlatmaz.
        out, others = {}, 0
        for party, (ratio, tx) in sorted(matched.items(), key=lambda kv: abs(kv[1][0] - 1))[:10]:
            t = await self._rpc(url, "eth_getTransactionByHash", [tx]) or {}
            if (t.get("from") or "").lower() == party or (t.get("to") or "").lower() in ENTRYPOINTS:
                # ERC-4337 akıllı hesap: işlemi bir aracı (bundler) EntryPoint'e gönderir; token yine akıllı
                # hesaba gelir/gider (Robinhood Chain bunu destekliyor)
                out[party] = ratio
            else:
                others += 1
        if others and not out:
            log.info("Cüzdan arama: tutarı tutan %d adres var ama hiçbiri işlemi kendisi göndermemiş "
                     "(FOMO akıllı hesap/aracı kullanıyor olabilir)", others)
        return out

    async def sol_candidates(self, mint: str, side: str, usd: float, ts: float) -> dict[str, float]:
        url = self.cfg.onchain.solana_http
        sigs, before = [], None
        for _ in range(4):
            opts = {"limit": 200, "commitment": "confirmed", **({"before": before} if before else {})}
            page = await self._rpc(url, "getSignaturesForAddress", [mint, opts]) or []
            if not page:
                break
            sigs += page
            before = page[-1]["signature"]
            if (page[-1].get("blockTime") or 0) < ts - 120:
                break
        window = [s for s in sigs if not s.get("err") and s.get("blockTime") and ts - 120 <= s["blockTime"] <= ts + 15]
        window.sort(key=lambda s: abs(s["blockTime"] - (ts - 15)))
        sol_price = await self.info.sol_usd()
        cands: dict[str, float] = {}
        for s in window[:40]:
            await asyncio.sleep(0.12)  # genel RPC'nin istek sınırına takılmamak için
            tx = await solana_get_tx(self.client, url, s["signature"], tries=2)
            for owner, ratio in match_solana_tx(tx, mint, side, usd, sol_price, self.LOW, self.HIGH).items():
                if owner not in cands or abs(ratio - 1) < abs(cands[owner] - 1):
                    cands[owner] = ratio
        return cands


def match_evm_transfers(logs, side, usd, price, decimals, token, low=0.6, high=1.6) -> dict[str, tuple[float, str]]:
    """Token transferlerinden, akıştaki işleme (yön + yaklaşık tutar) uyan adresler -> {adres: (oran, tx)}.
    Pencerede 3'ten fazla işlemde geçen adresler (havuz, router) elenir; kesin eleme evm_candidates'te
    işlemi GÖNDERENİN aday olması şartıyla yapılır."""
    amounts: dict[tuple[str, str], int] = {}
    txs: dict[str, set] = {}
    for lg in logs:
        topics = lg.get("topics") or []
        if len(topics) != 3 or (topics[0] or "").lower() != TRANSFER_TOPIC:
            continue
        frm, to = "0x" + topics[1][-40:].lower(), "0x" + topics[2][-40:].lower()
        for addr in (frm, to):
            txs.setdefault(addr, set()).add(lg.get("transactionHash"))
        party = to if side == "buy" else frm
        try:
            amounts[(lg.get("transactionHash"), party)] = amounts.get((lg.get("transactionHash"), party), 0) + \
                int(lg.get("data") or "0x0", 16)
        except ValueError:
            continue
    out: dict[str, tuple[float, str]] = {}
    for (tx, party), raw in amounts.items():
        if party in ("0x" + "0" * 40, token.lower()) or len(txs.get(party, ())) > 3:
            continue
        ratio = raw / 10 ** decimals * price / usd
        if low <= ratio <= high and (party not in out or abs(ratio - 1) < abs(out[party][0] - 1)):
            out[party] = (ratio, tx)
    return out


def match_solana_tx(tx, mint, side, usd, sol_price, low=0.6, high=1.6) -> dict[str, float]:
    """Bir Solana işleminde bu token'ı akıştaki yönde ve yaklaşık tutarda alıp/satan cüzdanlar."""
    if not isinstance(tx, dict):
        return {}
    meta = tx.get("meta") or {}
    owners = {b.get("owner") for b in (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or [])
              if b.get("mint") == mint and b.get("owner")}
    keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
    signers = {k.get("pubkey") for k in keys if isinstance(k, dict) and k.get("signer")}
    if signers:  # işlemi imzalayan cüzdan = trader; havuz kasaları (PDA) imzalamaz
        owners &= signers
    out = {}
    for o in owners:
        p = parse_solana_tx(tx, o)
        if not p or p["mint"] != mint or p["side"] != side:
            continue
        est = payment_usd(p, sol_price) or 0
        ratio = est / usd if usd else 0
        if low <= ratio <= high:
            out[o] = ratio
    return out


# --------------------------------------------------------------------------- başlatma / yönetim
class OnchainManager:
    """Cüzdanları çözer, izleyicileri yönetir; cüzdanı olmayan trader'lar için WalletFinder'ı çalıştırır."""

    def __init__(self, cfg, emit, info: TokenInfo | None = None, book: WalletBook | None = None):
        from .config import norm_chain
        self.cfg, self.emit = cfg, emit
        self.info = info or TokenInfo()
        self.book = book or WalletBook(Path(cfg.sim.db_path).parent / "wallets.json", cfg.api_key)
        self.chains = {norm_chain(c) for c in cfg.fomo.chains}
        self.sol: SolanaWatcher | None = None
        self.evm: dict[str, EvmWatcher] = {}
        self.tasks: set[asyncio.Task] = set()
        self.finder = WalletFinder(cfg, self.book, self.info, self.attach)

    def _spawn(self, coro):
        t = asyncio.create_task(coro)
        self.tasks.add(t)
        return t

    async def attach(self, handle: str, kind: str, addr: str, quiet: bool = False):
        oc = self.cfg.onchain
        if kind == "solana" and "solana" in self.chains:
            if self.sol is None:
                ws = oc.solana_ws or oc.solana_http.replace("https://", "wss://").replace("http://", "ws://")
                self.sol = SolanaWatcher(ws, oc.solana_http, {}, self.emit, self.info)
                await self.sol.add(addr, handle)
                self._spawn(self.sol.run())
            else:
                await self.sol.add(addr, handle)
        if kind == "evm":
            for chain in sorted(self.chains - {"solana"}):
                url = (oc.evm_rpc or {}).get(chain)
                if not url:
                    continue
                w = self.evm.get(chain)
                if w is None:
                    w = self.evm[chain] = EvmWatcher(
                        chain, url, {}, self.emit, self.info,
                        poll_sec=float((oc.evm_poll_sec or {}).get(chain, 2.0)),
                        quotes=set((oc.evm_quotes or {}).get(chain, [])),
                        ws_url=(oc.evm_ws or {}).get(chain) or None)
                    w.add(addr, handle, quiet=True)
                    self._spawn(w.run())
                else:
                    w.add(addr, handle, quiet=quiet)

    async def start(self):
        wallets = await self.book.resolve(self.cfg.fomo.traders)
        for w in wallets.values():
            if w.get("solana"):
                await self.attach(w["handle"], "solana", w["solana"], quiet=True)
            if w.get("evm"):
                await self.attach(w["handle"], "evm", w["evm"], quiet=True)
        for chain in sorted(self.chains - {"solana"}):
            if not (self.cfg.onchain.evm_rpc or {}).get(chain):
                log.info("%s için RPC adresi tanımlı değil; bu zincir sadece akıştan izlenecek", chain)
        missing = [h for h in self.cfg.fomo.traders if h.lower() not in wallets]
        if missing:
            log.info("Zincir izleme: %s için cüzdan bilinmiyor; akışta işlem yaptıklarında cüzdanları zincirde "
                     "aranacak (iki işlemde eşleşince otomatik izlemeye alınır)", ", ".join(missing))
        if not self.tasks:
            log.info("Zincir izleme: şimdilik izlenecek cüzdan yok")

    async def add_traders(self, handles: list[str]):
        """Çalışırken takibe eklenen trader'ların cüzdanlarını çöz ve zincirden izlemeye başla."""
        try:
            wallets = await self.book.resolve(handles)
            for w in wallets.values():
                for kind in ("solana", "evm"):
                    if w.get(kind):
                        await self.attach(w["handle"], kind, w[kind])
            missing = [h for h in handles if h.lower() not in wallets]
            if missing:
                log.info("Zincir izleme: %s için cüzdan bilinmiyor; işlem yaptıklarında zincirde aranacak",
                         ", ".join(missing))
        except Exception:  # noqa: BLE001
            log.exception("yeni trader'ların cüzdanları eklenemedi")

    async def observe(self, alert: dict, verify: bool = False):
        try:
            await self.finder.observe(alert, verify=verify)
        except Exception:  # noqa: BLE001
            log.exception("cüzdan arama hatası")

    def cancel(self):
        for t in self.tasks:
            t.cancel()
