"""GERÇEK işlem yürütücü (sadece CANLI mod + başarılı deneme işleminden sonra kullanılır).

Cüzdan: data/wallet.dat - private key Windows DPAPI ile şifreli (sadece bu Windows kullanıcısı çözebilir).
Anahtar asla log'a, ayar dosyasına ya da panele yazılmaz (yedek için açıkça istenirse bir kez gösterilir).

Her işlem için durum makinesi (txs tablosu):
  1) Jupiter teklif + swap işlemi alınır, imzalanır -> imza (sig) ve geçerlilik sınırı (last_valid) ile birlikte
     deftere 'sending' olarak YAZILIR (göndermeden önce).
  2) Onaylanana ya da süresi dolana kadar her 2 sn yeniden yayınlanır.
     onay + hata yok -> 'confirmed' (gerçek dolum miktarları zincirden okunur)
     onay + hata     -> 'failed'
     blok yüksekliği last_valid'i geçti ve işlem geçmişte de yok -> 'expired' (hiç gerçekleşmedi)
     zaman aşımı, sonuç belirsiz -> 'unknown' (mutabakat döngüsü sonradan sonuçlandırır)
  3) Etkisi (pozisyon aç / kapat) motorun apply_tx fonksiyonuyla TEK SEFER uygulanır.
"""
from __future__ import annotations

import asyncio
import base64
import ctypes
import json
import logging
import random
import time
from ctypes import wintypes
from urllib.parse import parse_qs, urlparse

import httpx

from .config import DATA
from .solana import WSOL, Rpc, _amt, short

log = logging.getLogger("executor")
WALLET_FILE = DATA / "wallet.dat"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"  # spl-token-2022 declare_id! (doğrulandı)
TEST_MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"  # deneme işlemi için likit token (JUP)
EXPIRY_MARGIN = 150  # blok
# Helius Sender (bkz. config live.sender): SWQOS yolu, bahşiş hesapları (dokümandan, mainnet)
SENDER_URL = "https://sender.helius-rpc.com/fast"
SENDER_TIP_ACCOUNTS = (
    "4ACfpUFoaSD9bfPdeu6DBt89gB6ENTeHBXCAi87NhDEE", "D2L6yPZ2FmmmTKPgzaMKdhu6EWZcTpLy1Vhx8uvZe7NZ",
    "9bnz4RShgq1hAnLnZbP8kbgBg1kEmcJBYQq3gQbmnSta", "5VY91ws6B2hMmBFRsXkoAAdsPHBJwRfBht4DXox3xkwn",
    "2nyhqdwKcJZR2vcqCyrYsaPVdAnFoJjiksCXJ7hfEYgD", "2q5pghRs6arqVjRvT5gfgWfWcHWmw1ZuCzphgd5KfWGJ",
    "wyvPkWjVZz1M8fHQnMMCDTQDbkManefNNhweYk5WkcF", "3KCKozbAaF75qEU33jtzozcJ29yJuaLJTy2jFdzUY8bT",
    "4vieeGHPYPG2MmyPRcYjdiDmmhN3ww7hsFNap8pVN3Ey", "4TQLFNWK8AovT1gFvda5jfw2oJeRMKEmw7aH6MGBJ3or")
SENDER_MAX_EXPIRED = 3       # Sender yoluyla üst üste bu kadar işlem zincire girmezse (expired) oturum boyunca kapanır
TX_MAX_BYTES = 1232
CU_TIP_MARGIN = 3000         # bahşiş aktarımı için hesaplama birimi sınırına eklenen pay
FAST_RESEND_SEC = 10.0       # gönderimden sonra bu kadar sn boyunca ...
FAST_STEP = 0.5              # ... her bu kadar sn'de yeniden gönder + durum sor (sonra 2 sn'de bir)
SIM_RETRIES = 3              # geçici hatada (ağ, 429, Jupiter'in kendi simülasyon RPC'si) teklif+swap kaç kez alınır
SIM_RETRY_WAIT = (0.7, 1.5)  # denemeler arası bekleme (sn)
MIN_TRANSFER_SOL = 0.001  # yeni (boş) hesaba gönderilen SOL kira sınırının (~0.00089) altındaysa zincir reddeder
TRANSFER_FEE_LAMPORTS = 5000  # basit aktarım: tek imza, öncelik ücreti yok
RENT_MIN_LAMPORTS = 890_880   # sistem hesabının kira muafiyeti: işlem sonrası bakiye 0 ya da en az bu olmalı


# --------------------------------------------------------------------------- DPAPI
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    inp = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("DPAPI işlemi başarısız")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


class Wallet:
    def __init__(self, path=None):
        self.path = path or WALLET_FILE
        self._kp = None

    def exists(self) -> bool:
        return self.path.exists()

    def _load(self):
        if self._kp is None:
            from solders.keypair import Keypair
            self._kp = Keypair.from_bytes(_dpapi(self.path.read_bytes(), protect=False))
        return self._kp

    @property
    def pubkey(self) -> str | None:
        return str(self._load().pubkey()) if self.exists() else None

    def create(self) -> str:
        from solders.keypair import Keypair
        if self.exists():
            raise RuntimeError("Cüzdan zaten var")
        kp = Keypair()
        self._save(kp)
        return str(kp.pubkey())

    def import_base58(self, secret: str) -> str:
        from solders.keypair import Keypair
        if self.exists():
            raise RuntimeError("Cüzdan zaten var")
        kp = Keypair.from_base58_string(secret.strip())
        self._save(kp)
        return str(kp.pubkey())

    def export_base58(self) -> str:
        return str(self._load())

    def _save(self, kp):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(_dpapi(bytes(kp), protect=True))
        self._kp = kp

    @property
    def keypair(self):
        return self._load()


# --------------------------------------------------------------------------- yürütücü
def parse_own(tx: dict, wallet: str, mint: str) -> dict | None:
    """Botun KENDİ onaylanmış işleminin dolumu (mint biliniyor). parse_swap'tan farklı olarak SOL eşiği yoktur:
    ücreti gelirinden büyük toz satışlar da okunur (eskiden okunamayıp 'unknown'da sonsuza dek takılıyordu).
    sol = cüzdanın SOL + WSOL değişimi (ücretler dahil, işaretli)."""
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
    delta, remaining = 0.0, 0.0
    for sign, bals in ((-1, meta.get("preTokenBalances") or []), (1, meta.get("postTokenBalances") or [])):
        for b in bals:
            if b.get("owner") != wallet:
                continue
            if b.get("mint") == WSOL:
                sol += sign * _amt(b)
            elif b.get("mint") == mint:
                delta += sign * _amt(b)
                if sign > 0:
                    remaining += _amt(b)
    if delta == 0:
        return None
    return {"side": "buy" if delta > 0 else "sell", "mint": mint, "amount": abs(delta), "sol": sol,
            "remaining": remaining}


def _transient_sim(err) -> bool:
    """Jupiter'in simülasyon ALTYAPISI hatası mı (işlemin kendisi değil)? 11 Ekim 13:29: 'FAILED_TO_SIMULATE_SWAP /
    Failed to simulate the swap: RPC failed' -> gerçek alım hiç denenmeden atlanmıştı. Program hatası (kayma 0x1771,
    bakiye) burada False: o işlem zincirde de batar, yeniden denemek ücret yakar."""
    s = err if isinstance(err, str) else json.dumps(err, default=str)
    return "FAILED_TO_SIMULATE_SWAP" in s or "rpc failed" in s.lower()


QUOTE_REUSE_SEC = 3.0         # motorun ön kontrol teklifi bu kadar tazeyse alımda yeniden kullanılır


class ExecError(Exception):
    def __init__(self, msg: str, code: str | None = None):
        super().__init__(msg)
        self.code = code


def _withheld_amount(account_value: dict) -> int:
    """Token-2022 hesabında tutulan (henüz mint'e aktarılmamış) transfer vergisi. Sıfır değilse hesap kapatılamaz."""
    info = (((account_value or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
    for e in info.get("extensions") or []:
        if isinstance(e, dict) and e.get("extension") == "transferFeeAmount":
            try:
                return int((e.get("state") or {}).get("withheldAmount") or 0)
            except (TypeError, ValueError):
                return 0
    return 0


def close_instructions(mint: str, owner: str, accounts: list[tuple[str, str]], withheld: set[str]) -> list:
    """Boş token hesaplarını kapatma talimatları. Token-2022 hesabında tutulan transfer vergisi varsa kapatma
    reddedilir; önce herkesin çağırabildiği HarvestWithheldTokensToMint ile vergi mint'e aktarılır.
    Kodlama (spl-token-2022 interface): TransferFeeExtension = 26, HarvestWithheldTokensToMint = 4,
    hesaplar: [yazılabilir] mint, [yazılabilir] kaynak hesaplar. CloseAccount = 9: hesap, hedef, sahip (imzalı)."""
    from solders.instruction import AccountMeta, Instruction
    from solders.pubkey import Pubkey
    own = Pubkey.from_string(owner)
    ixs = []
    harvest = [pub for pub, prog in accounts if prog == TOKEN_2022 and pub in withheld]
    if harvest:
        ixs.append(Instruction(Pubkey.from_string(TOKEN_2022), bytes([26, 4]),
                               [AccountMeta(Pubkey.from_string(mint), False, True)]
                               + [AccountMeta(Pubkey.from_string(p), False, True) for p in harvest]))
    for pub, prog in accounts:
        ixs.append(Instruction(Pubkey.from_string(prog), bytes([9]), [
            AccountMeta(Pubkey.from_string(pub), False, True), AccountMeta(own, False, True),
            AccountMeta(own, True, False)]))
    return ixs


def _jix(d: dict):
    """Jupiter /swap-instructions talimatı -> solders Instruction."""
    from solders.instruction import AccountMeta, Instruction
    from solders.pubkey import Pubkey
    return Instruction(Pubkey.from_string(d["programId"]), base64.b64decode(d["data"]),
                       [AccountMeta(Pubkey.from_string(a["pubkey"]), bool(a["isSigner"]), bool(a["isWritable"]))
                        for a in d.get("accounts") or []])


def _cu_bump(ix, extra: int):
    """ComputeBudget SetComputeUnitLimit (veri[0]=2, u32) ise sınırı extra kadar artır; değilse aynen döndür."""
    from solders.instruction import Instruction
    data = bytes(ix.data)
    if str(ix.program_id) == "ComputeBudget111111111111111111111111111111" and len(data) == 5 and data[0] == 2:
        units = int.from_bytes(data[1:5], "little") + int(extra)
        return Instruction(ix.program_id, bytes([2]) + min(units, 1_400_000).to_bytes(4, "little"), list(ix.accounts))
    return ix


def _url_key(url: str) -> str | None:
    try:
        return (parse_qs(urlparse(url).query).get("api-key") or [None])[0]
    except Exception:  # noqa: BLE001
        return None


class Executor:
    def __init__(self, cfg, db, rpc: Rpc, jupiter, wallet: Wallet):
        self.cfg, self.db, self.rpc, self.jup, self.wallet = cfg, db, rpc, jupiter, wallet
        self.client = httpx.AsyncClient(timeout=20)
        self.inflight = 0
        self._alt_cache: dict = {}            # adres tablosu (ALT) önbelleği: Jupiter rotaları aynı tabloları kullanır
        self.sender_expired = 0               # Sender yoluyla üst üste zincire girmeyen işlem
        self.sender_note: str | None = None
        # gönderim döngüsü sürmekte olan işlem kimlikleri: mutabakat bunlara dokunmaz (11 Ekim: aynı saniyede iki yol
        # yarışıyordu -> mutabakat uyguluyor, alım döngüsü "başarısız" sanıyordu; 30 alımın 3'ü)
        self.live_ids: set[int] = set()
        self.stats = {"sent": 0, "confirmed": 0, "failed": 0, "unknown": 0,
                      "sim_rpc": 0, "sim_fallback": 0, "sender": 0, "sender_fallback": 0}  # Jupiter simüle edemedi / kendi RPC simülasyonu geçti

    # -- okuma
    async def balance_sol(self) -> float | None:
        if not self.wallet.exists():
            return None
        res = await self.rpc.call("getBalance", [self.wallet.pubkey, {"commitment": "confirmed"}])
        return (res or {}).get("value", 0) / 1e9

    async def holdings(self) -> dict[str, dict]:
        """Cüzdandaki tüm token bakiyeleri: mint -> {ui, raw, accounts:[(pubkey, program, raw)]}."""
        out: dict[str, dict] = {}
        for prog in (TOKEN_PROGRAM, TOKEN_2022):
            # commitment 'confirmed': verilmezse RPC 'finalized' kullanır (~13 sn geriden gelir) ve yeni alınan token
            # cüzdanda yok görünür -> pozisyon 'dışarıdan kapandı' sanılıyordu
            res = await self.rpc.call("getTokenAccountsByOwner", [self.wallet.pubkey, {"programId": prog},
                                                                  {"encoding": "jsonParsed", "commitment": "confirmed"}])
            for a in (res or {}).get("value") or []:
                info = (((a.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
                ta = info.get("tokenAmount") or {}
                m = info.get("mint")
                if not m or m == WSOL:
                    continue
                h = out.setdefault(m, {"ui": 0.0, "raw": 0, "accounts": []})
                raw = int(ta.get("amount") or 0)
                h["ui"] += float(ta.get("uiAmountString") or 0)
                h["raw"] += raw
                h["accounts"].append((a["pubkey"], prog, raw))
        return out

    async def token_accounts(self, mint: str) -> list[tuple[str, str, int, float]]:
        res = await self.rpc.call("getTokenAccountsByOwner", [self.wallet.pubkey, {"mint": mint},
                                                              {"encoding": "jsonParsed", "commitment": "confirmed"}])
        out = []
        for a in (res or {}).get("value") or []:
            info = (((a.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
            ta = info.get("tokenAmount") or {}
            out.append((a["pubkey"], (a.get("account") or {}).get("owner"), int(ta.get("amount") or 0),
                        float(ta.get("uiAmountString") or 0)))
        return out

    # -- durum makinesi
    async def _status(self, sig: str) -> dict | None:
        res = await self.rpc.call("getSignatureStatuses", [[sig], {"searchTransactionHistory": True}])
        return ((res or {}).get("value") or [None])[0]

    async def _result(self, sig: str, mint: str) -> dict:
        tx = await self.rpc.get_tx(sig, tries=8)
        p = parse_own(tx, self.wallet.pubkey, mint)
        if not p:
            raise ExecError(f"onaylandı ama dolum okunamadı ({short(sig)})", "parse")
        fee = ((tx or {}).get("meta") or {}).get("fee", 0) / 1e9
        r = {"sig": sig, "tokens": p["amount"], "sol": p["sol"], "fee": fee, "remaining": p["remaining"]}
        if p["side"] == "buy":
            r["sol_spent"] = max(0.0, -p["sol"])
        else:  # ücret gelirden büyükse net değişim negatiftir: gelir 0 (abs() sahte kâr yazardı)
            r["sol_received"] = max(0.0, p["sol"])
        return r

    async def resolve(self, tx) -> tuple[str, dict | None, str | None]:
        """Defterdeki bir işlemin kesin sonucunu zincirden bul ve deftere yaz."""
        st = await self._status(tx["sig"])
        if tx["kind"] in ("withdraw", "close"):  # basit işlemler: dolum okunmaz, sadece sonuç
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                status = "failed" if st.get("err") else "confirmed"
                self._mark(tx["id"], status, error=str(st["err"]) if st.get("err") else None)
                return status, None, None
            height = await self.rpc.call("getBlockHeight", [{"commitment": "confirmed"}])
            if st is None and height and tx["last_valid"] and height > tx["last_valid"] + EXPIRY_MARGIN:
                self._mark(tx["id"], "expired")
                return "expired", None, None
            return "unknown", None, None
        if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
            if st.get("err"):
                self._mark(tx["id"], "failed", error=str(st["err"]))
                return "failed", None, str(st["err"])
            res = await self._result(tx["sig"], tx["mint"])
            self._mark(tx["id"], "confirmed", result=res)
            return "confirmed", res, None
        height = await self.rpc.call("getBlockHeight", [{"commitment": "confirmed"}])
        if st is None and height and tx["last_valid"] and height > tx["last_valid"] + EXPIRY_MARGIN:
            self._mark(tx["id"], "expired")
            return "expired", None, None
        if tx["status"] == "sending":
            self._mark(tx["id"], "unknown")
        return "unknown", None, None

    def _mark(self, tx_id: int, status: str, result: dict | None = None, error: str | None = None):
        self.db.x("UPDATE txs SET status=?, result=COALESCE(?, result), error=COALESCE(?, error), updated_ts=?,"
                  " fee_sol=COALESCE(?, fee_sol) WHERE id=?",
                  (status, json.dumps(result) if result else None, error, time.time(),
                   (result or {}).get("fee"), tx_id))

    def _priority_lamports(self, sol_value: float, boost: float = 1.0) -> int:
        """Öncelik ücreti: işlem tutarının %'si, alt/üst sınırlı. Takılan satışlarda boost ile kademeli artar
        (en fazla tavanın 3 katı): çıkış, girişten daha önemlidir."""
        lv, tr = self.cfg.live, self.cfg.trade
        want = int(sol_value * float(tr.priority_fee_pct) / 100 * 1e9 * boost)
        cap = int(int(lv.max_priority_lamports) * min(3.0, max(1.0, boost)))
        return max(int(int(lv.min_priority_lamports) * max(1.0, boost)), min(cap, want))

    async def _swap(self, kind: str, inp: str, out: str, amount_raw: int, mint: str, sol_value: float,
                    ctx: dict, position_id: int | None = None, precheck=None, quote: dict | None = None) -> dict:
        """Dönüş: {"status": confirmed|failed|expired|unknown, "tx_id", "result", "error"}.
        Göndermeden önceki hatalar (teklif/swap API) ExecError olarak fırlatılır; o durumda zincire hiçbir şey gitmez.
        precheck: işlem kurulurken paralel çalışan kontrol (alımda bakiye); imzalamadan önce beklenir, hata -> gönderilmez."""
        from solders.transaction import VersionedTransaction
        kp = self.wallet.keypair
        built = None
        try:
            if self.sender_on():
                built = await self._build_sender(kind, inp, out, amount_raw, sol_value, ctx, quote)
                if built is None:
                    self.stats["sender_fallback"] += 1
            j = None if built else await self._build_swap(kind, inp, out, amount_raw, mint, sol_value, ctx)
        except BaseException:
            if precheck is not None:
                precheck.cancel()
            raise
        if precheck is not None:
            await precheck
        if isinstance(ctx.get("t"), dict):
            ctx = {**ctx, "t": {**ctx["t"], "built": time.time(), "reused": bool(quote)}}
        if built:
            signed, last_valid = built["tx"], built["last_valid"]
            ctx = {**ctx, "via": "sender"}
        else:
            unsigned = VersionedTransaction.from_bytes(base64.b64decode(j["swapTransaction"]))
            signed = VersionedTransaction(unsigned.message, [kp])
            last_valid = int(j.get("lastValidBlockHeight") or 0)
        sig = str(signed.signatures[0])
        wire = base64.b64encode(bytes(signed)).decode()
        if j is not None and j.get("simulationError"):  # Jupiter simüle edemedi: biz ediyoruz; geçmeyen işlem gitmez
            await self._simulate(wire, kind, mint)
        tx_id = self.db.x("INSERT INTO txs(ts, kind, position_id, mint, sig, last_valid, status, ctx, updated_ts)"
                          " VALUES (?,?,?,?,?,?,?,?,?)", (time.time(), kind, position_id, mint, sig, last_valid,
                                                          "sending", json.dumps(ctx, default=str), time.time()))
        self.inflight += 1
        self.live_ids.add(tx_id)
        self.stats["sent"] += 1
        try:
            r = await self._send_until_final(tx_id, sig, wire, last_valid, mint, sender=bool(built))
            if built:
                self.stats["sender"] += 1
                if r["status"] == "expired":
                    self.sender_expired += 1
                    if self.sender_expired >= SENDER_MAX_EXPIRED:
                        self.sender_note = f"{SENDER_MAX_EXPIRED} işlem üst üste zincire girmedi - Sender kapatıldı"
                        log.warning("Helius Sender: %s (yeniden başlatınca tekrar denenir)", self.sender_note)
                elif r["status"] == "confirmed":
                    self.sender_expired = 0
            return r
        finally:
            self.inflight -= 1
            self.live_ids.discard(tx_id)

    def sender_on(self) -> bool:
        return bool(getattr(self.cfg.live, "sender", False)) and self.sender_expired < SENDER_MAX_EXPIRED

    def _sender_url(self) -> str:
        key = _url_key(str(getattr(self.cfg.keys, "helius_rpc", "") or ""))
        return f"{SENDER_URL}?swqos_only=true" + (f"&api-key={key}" if key else "")

    async def _alts(self, addrs: list[str]) -> list:
        """Adres tabloları (önbellekli; eksikler tek getMultipleAccounts ile)."""
        from solders.address_lookup_table_account import AddressLookupTable, AddressLookupTableAccount
        from solders.pubkey import Pubkey
        miss = [a for a in addrs if a not in self._alt_cache]
        if miss:
            res = await self.rpc.call("getMultipleAccounts", [miss, {"encoding": "base64"}])
            for a, v in zip(miss, (res or {}).get("value") or []):
                if not v:
                    raise ExecError(f"adres tablosu okunamadı: {short(a)}")
                t = AddressLookupTable.deserialize(base64.b64decode(v["data"][0]))
                if len(self._alt_cache) > 500:
                    self._alt_cache.clear()
                self._alt_cache[a] = AddressLookupTableAccount(Pubkey.from_string(a), list(t.addresses))
        return [self._alt_cache[a] for a in addrs]

    def _swap_body(self, q: dict, sol_value: float, ctx: dict) -> dict:
        fixed = int(ctx.get("priority_lamports") or 0)   # kalabalık alımı: sabit öncelik ücreti (engine._crowd)
        return {"quoteResponse": q, "userPublicKey": str(self.wallet.keypair.pubkey()), "wrapAndUnwrapSol": True,
                "dynamicComputeUnitLimit": True,
                "prioritizationFeeLamports": fixed if fixed > 0 else {"priorityLevelWithMaxLamports": {
                    "maxLamports": self._priority_lamports(sol_value, float(ctx.get("boost") or 1.0)),
                    "priorityLevel": "veryHigh"}}}

    async def _build_sender(self, kind: str, inp: str, out: str, amount_raw: int, sol_value: float,
                            ctx: dict, quote: dict | None = None) -> dict | None:
        """Sender için işlemi kendimiz kur: teklif + /swap-instructions + bahşiş aktarımı + ALT + son blok hash'i
        (hash isteği teklifle paralel). Kurulamazsa None -> çağıran eski yola (/swap) döner; zincire bir şey gitmez."""
        from solders.hash import Hash
        from solders.message import MessageV0
        from solders.pubkey import Pubkey
        from solders.system_program import TransferParams, transfer
        from solders.transaction import VersionedTransaction
        kp = self.wallet.keypair
        bh_task = asyncio.ensure_future(self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))
        try:
            bps = self.cfg.trade.slippage_bps_buy if kind == "buy" else self.cfg.trade.slippage_bps
            q = quote or await self.jup.quote(inp, out, amount_raw, int(bps))
            r = await self.jup.post(f"{self.cfg.jup_base}/swap/v1/swap-instructions",
                                    json=self._swap_body(q, sol_value, ctx))
            if r.status_code == 429:   # 14 Ekim: yavaş yola (/swap, 2 istek daha) düşmeden bir kez daha (kapı bekletir)
                self.stats["si_429"] = self.stats.get("si_429", 0) + 1
                r = await self.jup.post(f"{self.cfg.jup_base}/swap/v1/swap-instructions",
                                        json=self._swap_body(q, sol_value, ctx))
            if r.status_code != 200:
                raise ExecError(f"swap-instructions HTTP {r.status_code}: {r.text[:80]}")
            j = r.json()
            if j.get("error") or not j.get("swapInstruction"):
                raise ExecError(f"swap-instructions: {str(j.get('error'))[:80]}")
            ixs = [_cu_bump(_jix(x), CU_TIP_MARGIN) for x in j.get("computeBudgetInstructions") or []]
            ixs += [_jix(x) for x in j.get("setupInstructions") or []]
            ixs.append(_jix(j["swapInstruction"]))
            if j.get("cleanupInstruction"):
                ixs.append(_jix(j["cleanupInstruction"]))
            ixs += [_jix(x) for x in j.get("otherInstructions") or []]
            ixs.append(transfer(TransferParams(from_pubkey=kp.pubkey(),
                                               to_pubkey=Pubkey.from_string(random.choice(SENDER_TIP_ACCOUNTS)),
                                               lamports=int(getattr(self.cfg.live, "sender_tip_lamports", 10_000)))))
            alts = await self._alts(list(j.get("addressLookupTableAddresses") or []))
            bh = ((await bh_task) or {}).get("value") or {}
            msg = MessageV0.try_compile(kp.pubkey(), ixs, alts, Hash.from_string(bh["blockhash"]))
            tx = VersionedTransaction(msg, [kp])
            if len(bytes(tx)) > TX_MAX_BYTES:
                raise ExecError(f"işlem çok büyük ({len(bytes(tx))} bayt)")
            return {"tx": tx, "last_valid": int(bh.get("lastValidBlockHeight") or 0)}
        except Exception as e:  # noqa: BLE001
            self.sender_note = f"kurulamadı: {str(e)[:100]}"
            log.info("Helius Sender %s: %s - eski yol (/swap)", kind, self.sender_note)
            return None
        finally:
            if not bh_task.done():
                bh_task.cancel()

    async def _send_sender(self, wire: str):
        try:
            await self.client.post(self._sender_url(), json={
                "jsonrpc": "2.0", "id": 1, "method": "sendTransaction",
                "params": [wire, {"encoding": "base64", "skipPreflight": True, "maxRetries": 0}]}, timeout=5)
        except Exception as e:  # noqa: BLE001
            log.debug("Sender gönderimi: %s", e)

    async def _build_swap(self, kind: str, inp: str, out: str, amount_raw: int, mint: str, sol_value: float,
                          ctx: dict) -> dict:
        """Teklif + imzasız swap işlemi (Jupiter /swap). Geçici hatalarda (ağ kopması, 429, Jupiter'in kendi simülasyon
        RPC'sinin düşmesi) kısa aralıkla YENİ teklifle yeniden denenir (11 Ekim: tek deneme -> alım kaçtı). Jupiter
        simüle edemedi ama işlemi verdiyse cevap 'simulationError' ile döner; _swap imzaladıktan sonra kendi RPC'mizde
        simüle eder. Gerçek simülasyon hatası (program hatası) ilk seferde ExecError('simulation'): yeniden denenmez."""
        bps = self.cfg.trade.slippage_bps_buy if kind == "buy" else self.cfg.trade.slippage_bps
        last = "?"
        for attempt in range(SIM_RETRIES):
            if attempt:
                await asyncio.sleep(SIM_RETRY_WAIT[min(attempt - 1, len(SIM_RETRY_WAIT) - 1)])
            q = await self.jup.quote(inp, out, amount_raw, int(bps))
            body = self._swap_body(q, sol_value, ctx)
            try:  # anahtar + istek sınırı ortak kapıdan
                r = await self.jup.post(f"{self.cfg.jup_base}/swap/v1/swap", json=body)
            except httpx.HTTPError as e:  # ConnectError/ReadError '': sunucu bayat bağlantıyı kesmiş olabilir
                last = f"ağ hatası: {type(e).__name__} {str(e)[:60]}".rstrip()
                log.warning("%s %s: swap isteği %s (%d/%d)", kind, short(mint), last, attempt + 1, SIM_RETRIES)
                continue
            if r.status_code == 429:
                last = "swap HTTP 429 (istek sınırı)"
                continue  # _note sıfırlanma anına kadar bekletir
            if r.status_code >= 400:
                raise ExecError(f"swap HTTP {r.status_code}: {r.text[:150]}")
            j = r.json()
            err = j.get("simulationError")
            if not err:
                return j
            if not _transient_sim(err):
                raise ExecError(f"simülasyon hatası: {str(err)[:150]}", "simulation")
            last = f"Jupiter simülasyon RPC'si: {str(err)[:100]}"
            self.stats["sim_rpc"] += 1
            log.warning("%s %s: %s (%d/%d, işlem %s)", kind, short(mint), last, attempt + 1, SIM_RETRIES,
                        "geldi -> kendi RPC'mizde simüle edilecek" if j.get("swapTransaction") else "gelmedi")
            if j.get("swapTransaction"):
                return j
        raise ExecError(f"{SIM_RETRIES} denemede swap alınamadı: {last}", "simulation")

    async def _simulate(self, wire: str, kind: str, mint: str):
        """Jupiter simüle edemediyse kendi RPC'mizde simüle et. Program hatası -> ExecError (zincire gitmez, ücret
        ödenmez). RPC de cevap vermezse -> ExecError: simüle edilmemiş işlem asla gönderilmez."""
        try:
            res = await self.rpc.call("simulateTransaction", [wire, {"encoding": "base64", "sigVerify": False,
                                                                     "replaceRecentBlockhash": True,
                                                                     "commitment": "confirmed"}], tries=3)
        except Exception as e:  # noqa: BLE001
            raise ExecError(f"simülasyon yapılamadı (Jupiter RPC'si de bizimki de): {str(e)[:80]}",
                            "simulation") from e
        v = (res or {}).get("value") or {}
        if v.get("err"):
            logs = [x for x in (v.get("logs") or []) if "rror" in x or "failed" in x][-2:]
            raise ExecError(f"simülasyon hatası (kendi RPC): {str(v['err'])[:80]} {' | '.join(logs)[:120]}".rstrip(),
                            "simulation")
        self.stats["sim_fallback"] += 1
        log.info("%s %s: Jupiter simüle edemedi, kendi RPC simülasyonu geçti (%s CU)", kind, short(mint),
                 v.get("unitsConsumed"))

    async def _send_until_final(self, tx_id, sig, wire, last_valid, mint, sender: bool = False) -> dict:
        """12 Ekim akşam: ilk FAST_RESEND_SEC sn'de işlem her FAST_STEP sn'de yeniden gönderilir ve durumu sorulur
        (eskiden: gönder, 2 sn bekle). maxRetries 0 + ücretsiz RPC: ilk gönderim düşerse en az 2 sn kaybediliyordu;
        ölçüm: trader'ın alımı ile bizimki arasında ortanca 9 blok (~3,6 sn), en kötü %25'te 15+ blok.
        Aynı imzalı işlem yalnız bir kez zincire girer: tekrar göndermek güvenli."""
        t0 = time.time()
        last_send = last_height = 0.0
        while time.time() - t0 < 90:
            fast = time.time() - t0 < FAST_RESEND_SEC
            if time.time() - last_send >= (FAST_STEP if fast else 2.0):
                last_send = time.time()
                if sender:   # aynı imzalı işlem iki yoldan: hangisi önce ulaşırsa (zincire tek kez girer)
                    asyncio.ensure_future(self._send_sender(wire))
                try:
                    await self.rpc.call("sendTransaction", [wire, {"encoding": "base64", "skipPreflight": True,
                                                                   "maxRetries": 0}], tries=1 if fast else 2)
                except Exception as e:  # noqa: BLE001
                    log.debug("gönderim: %s", e)
            await asyncio.sleep(FAST_STEP if fast else 2.0)
            try:
                st = await self._status(sig)
            except Exception:  # noqa: BLE001
                continue
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                if st.get("err"):
                    self._mark(tx_id, "failed", error=str(st["err"]))
                    self.stats["failed"] += 1
                    return {"status": "failed", "tx_id": tx_id, "error": str(st["err"])}
                try:
                    res = await self._result(sig, mint)
                except ExecError as e:
                    self._mark(tx_id, "unknown", error=str(e))  # onaylandı ama okunamadı: mutabakat tekrar okur
                    self.stats["unknown"] += 1
                    return {"status": "unknown", "tx_id": tx_id}
                res["latency"] = time.time() - t0
                res["slot"] = st.get("slot")   # zincire girdiği blok (trader'ınkiyle fark = kopya gecikmesi)
                self._mark(tx_id, "confirmed", result=res)
                self.stats["confirmed"] += 1
                return {"status": "confirmed", "tx_id": tx_id, "result": res}
            if last_valid and time.time() - last_height >= 2.0:
                last_height = time.time()
                try:
                    height = await self.rpc.call("getBlockHeight", [{"commitment": "confirmed"}])
                except Exception:  # noqa: BLE001
                    height = None
                if st is None and height and height > last_valid + EXPIRY_MARGIN:
                    self._mark(tx_id, "expired")
                    self.stats["failed"] += 1
                    return {"status": "expired", "tx_id": tx_id, "error": "işlem süresi doldu (zincire girmedi)"}
        self._mark(tx_id, "unknown")
        self.stats["unknown"] += 1
        return {"status": "unknown", "tx_id": tx_id}

    # -- işlemler
    async def buy(self, mint: str, sol: float, ctx: dict) -> dict:
        """ctx['_quote'] = (Jupiter teklifi, alındığı an): motorun ön kontrol teklifi; QUOTE_REUSE_SEC'ten tazeyse
        yeniden sorulmaz (14 Ekim: girişte bir Jupiter isteği az). Deftere yazılmaz."""
        ctx = dict(ctx)
        quote = ctx.pop("_quote", None)
        if not self.wallet.exists():
            raise ExecError("cüzdan yok")

        async def balance_ok():   # 12 Ekim: teklif + swap kurulumuyla paralel (kritik yoldan bir RPC turu çıkar)
            bal = await self.balance_sol()
            if bal is None:
                raise ExecError("cüzdan yok")
            need = sol + float(self.cfg.trade.ata_rent_sol) + 0.002
            if bal - need < float(self.cfg.live.reserve_sol):
                raise ExecError(f"yetersiz bakiye ({bal:.4f} SOL)", "balance")
        q = None
        if quote and quote[0] and time.time() - float(quote[1]) <= QUOTE_REUSE_SEC \
                and str(quote[0].get("inAmount")) == str(int(sol * 1e9)):
            q = quote[0]
        r = await self._swap("buy", WSOL, mint, int(sol * 1e9), mint, sol, ctx,
                             precheck=asyncio.ensure_future(balance_ok()), quote=q)
        if r["status"] == "confirmed":
            log.info("GERÇEK ALIM %s: %.4f SOL -> %.4g token (%.1f sn)", short(mint), r["result"]["sol_spent"],
                     r["result"]["tokens"], r["result"].get("latency", 0))
        return r

    async def sell(self, mint: str, tokens_ui: float | None, ctx: dict, position_id: int | None = None) -> dict:
        """tokens_ui=None -> cüzdandaki tamamı."""
        for attempt in range(3):  # RPC düğümleri birkaç sn geriden gelebilir: yeni alınan token hemen görünmeyebilir
            accs = await self.token_accounts(mint)
            have_raw = sum(a[2] for a in accs)
            have_ui = sum(a[3] for a in accs)
            if have_raw > 0:
                break
            if attempt < 2:
                await asyncio.sleep(2)
        if have_raw <= 0:
            raise ExecError("cüzdanda bu token yok", "no_tokens")
        raw = have_raw if tokens_ui is None or tokens_ui >= have_ui * 0.999 else int(have_raw * tokens_ui / have_ui)
        est_sol = float(ctx.get("est_sol") or 0.05)
        r = await self._swap("sell", mint, WSOL, raw, mint, est_sol, ctx, position_id)
        if r["status"] == "confirmed":
            log.info("GERÇEK SATIŞ %s: %.4g token -> %.4f SOL (%.1f sn)", short(mint), r["result"]["tokens"],
                     r["result"]["sol_received"], r["result"].get("latency", 0))
        return r

    async def _send_simple(self, kind: str, ixs: list, mint: str | None, ctx: dict) -> dict:
        """Basit (Jupiter dışı) işlem: deftere yaz -> gönder -> onay bekle. Dönüş _send_until_final gibi."""
        from solders.hash import Hash
        from solders.message import Message
        from solders.transaction import Transaction
        kp = self.wallet.keypair
        info = (await self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))["value"]
        h = Hash.from_string(info["blockhash"])
        tx = Transaction([kp], Message.new_with_blockhash(ixs, kp.pubkey(), h), h)
        sig = str(tx.signatures[0])
        wire = base64.b64encode(bytes(tx)).decode()
        tx_id = self.db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx, applied, updated_ts)"
                          " VALUES (?,?,?,?,?,?,?,?,?)", (time.time(), kind, mint, sig,
                                                          int(info.get("lastValidBlockHeight") or 0), "sending",
                                                          json.dumps(ctx, default=str), 1, time.time()))
        self.inflight += 1
        self.live_ids.add(tx_id)
        try:
            t0 = time.time()
            while time.time() - t0 < 75:
                try:
                    await self.rpc.call("sendTransaction", [wire, {"encoding": "base64", "skipPreflight": True,
                                                                   "maxRetries": 0}], tries=2)
                except Exception:  # noqa: BLE001
                    pass
                await asyncio.sleep(2)
                try:
                    st = await self._status(sig)
                except Exception:  # noqa: BLE001
                    continue
                if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                    status = "failed" if st.get("err") else "confirmed"
                    self._mark(tx_id, status, error=str(st["err"]) if st.get("err") else None)
                    return {"status": status, "tx_id": tx_id, "sig": sig}
            self._mark(tx_id, "unknown")
            return {"status": "unknown", "tx_id": tx_id, "sig": sig}
        finally:
            self.inflight -= 1
            self.live_ids.discard(tx_id)

    async def empty_accounts(self, skip: set) -> list[dict]:
        """Kapatılabilir boş token hesapları: [{pub, prog, mint, lamports, withheld}]."""
        own = str(self.wallet.pubkey)
        out = []
        for prog in (TOKEN_PROGRAM, TOKEN_2022):
            res = await self.rpc.call("getTokenAccountsByOwner", [own, {"programId": prog},
                                                                  {"encoding": "jsonParsed", "commitment": "confirmed"}])
            for a in (res or {}).get("value") or []:
                acc = a.get("account") or {}
                info = ((acc.get("data") or {}).get("parsed") or {}).get("info") or {}
                m = info.get("mint")
                if not m or m == WSOL or m in skip or int((info.get("tokenAmount") or {}).get("amount") or 0) != 0:
                    continue
                if info.get("state") == "frozen" or (info.get("closeAuthority") and info["closeAuthority"] != own):
                    continue
                out.append({"pub": a["pubkey"], "prog": prog, "mint": m, "lamports": int(acc.get("lamports") or 0),
                            "withheld": prog == TOKEN_2022 and _withheld_amount(acc) > 0})
        return out

    async def sweep_empty(self, skip: set, batch: int = 8) -> float:
        """Boş hesapları toplu kapat (her işlem en çok `batch` hesap, gönderimden önce simülasyon). Dönüş: geri alınan SOL."""
        from solders.hash import Hash
        from solders.message import Message
        from solders.transaction import Transaction
        accs = await self.empty_accounts(skip)
        got = 0.0
        own = str(self.wallet.keypair.pubkey())
        for i in range(0, len(accs), batch):
            part = accs[i:i + batch]
            ixs = []
            for m in dict.fromkeys(a["mint"] for a in part):
                grp = [a for a in part if a["mint"] == m]
                ixs += close_instructions(m, own, [(a["pub"], a["prog"]) for a in grp],
                                          {a["pub"] for a in grp if a["withheld"]})
            kp = self.wallet.keypair
            info = (await self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))["value"]
            h = Hash.from_string(info["blockhash"])
            wire = base64.b64encode(bytes(Transaction([kp], Message.new_with_blockhash(ixs, kp.pubkey(), h), h))).decode()
            sim = await self.rpc.call("simulateTransaction", [wire, {"encoding": "base64", "sigVerify": False,
                                                                     "commitment": "confirmed"}], tries=2)
            if ((sim or {}).get("value") or {}).get("err"):
                log.info("boş hesap temizliği: %d hesaplık işlem simülasyonda reddedildi (%s), atlandı", len(part),
                         str(sim["value"]["err"])[:80])
                continue
            r = await self._send_simple("close", ixs, part[0]["mint"], {"sweep": True, "accounts": len(part)})
            if r["status"] == "confirmed":
                got += sum(a["lamports"] for a in part) / 1e9 - 0.000005
        return got

    async def close_empty(self, mint: str) -> float:
        """Boş token hesaplarını kapatıp kira SOL'unu geri al (deftere 'close' olarak yazılır, para yatırma
        sanılmaz). Dönüş: geri alınan SOL (onaylanırsa)."""
        owner = self.wallet.keypair.pubkey()
        accs = [a for a in await self.token_accounts(mint) if a[2] == 0 and a[1] in (TOKEN_PROGRAM, TOKEN_2022)]
        if not accs:
            return 0.0
        rents, withheld = [], set()
        for pub, prog, _, _ in accs:
            info = await self.rpc.call("getAccountInfo", [pub, {"encoding": "jsonParsed", "commitment": "confirmed"}])
            v = (info or {}).get("value") or {}
            rents.append(v.get("lamports", 0) / 1e9)
            if prog == TOKEN_2022 and _withheld_amount(v) > 0:
                withheld.add(pub)
        ixs = close_instructions(mint, str(owner), [(pub, prog) for pub, prog, _, _ in accs], withheld)
        r = await self._send_simple("close", ixs, mint, {"accounts": len(accs), "harvest": len(withheld)})
        return sum(rents) - 0.000005 if r["status"] == "confirmed" else 0.0

    async def transfer_sol(self, dest: str, sol: float | None, reason: str, keep_reserve: bool = True) -> dict:
        """Kendi cüzdanına (kumbara) SOL gönder. Deftere 'withdraw' yazılır. keep_reserve: satış ücretleri için
        live.reserve_sol bırakılır (varsayılan). sol=None ve keep_reserve=False: "tamamını çek" - bakiye lamport
        hassasiyetiyle ücret düşülerek gönderilir, cüzdan TAM 0 kalır (0 ile kira sınırı arası bir bakiye bırakan işlemi
        Solana reddeder: InsufficientFundsForRent)."""
        from solders.pubkey import Pubkey
        from solders.system_program import TransferParams, transfer
        to = Pubkey.from_string(dest)
        if not to.is_on_curve():  # program/PDA adresi: kimsenin anahtarı yok, gönderilen SOL geri alınamaz
            raise ExecError("hedef adres bir cüzdan adresi değil (program adresi); para gönderilmedi", "dest")
        if str(to) == str(self.wallet.keypair.pubkey()):
            raise ExecError("hedef, botun kendi cüzdanı", "dest")
        res = await self.rpc.call("getBalance", [self.wallet.pubkey, {"commitment": "confirmed"}])
        bal_l = int((res or {}).get("value", 0))
        bal = bal_l / 1e9
        if sol is None:  # tamamı
            if keep_reserve:
                raise ExecError("tamamı ancak rezervsiz çekilebilir", "amount")
            lamports = bal_l - TRANSFER_FEE_LAMPORTS
        else:
            lamports = int(round(sol * 1e9))
        if lamports < int(MIN_TRANSFER_SOL * 1e9):
            raise ExecError(f"en az {MIN_TRANSFER_SOL} SOL gönderilebilir (daha azını boş hesaba zincir kabul etmez)",
                            "amount")
        left = bal_l - lamports - TRANSFER_FEE_LAMPORTS
        if keep_reserve and left < int(float(self.cfg.live.reserve_sol) * 1e9):
            raise ExecError(f"yetersiz serbest bakiye ({bal:.4f} SOL, satış ücretleri için {self.cfg.live.reserve_sol} "
                            f"SOL rezerv kalır)", "balance")
        if left < 0:
            raise ExecError(f"yetersiz bakiye ({bal:.4f} SOL)", "balance")
        if 0 < left < RENT_MIN_LAMPORTS:
            raise ExecError(f"cüzdanda {left / 1e9:.6f} SOL kalırdı (kira sınırının altı, zincir reddeder); "
                            f"daha az çekin ya da 'tamamını çek'i kullanın", "rent")
        sol = lamports / 1e9
        ix = transfer(TransferParams(from_pubkey=self.wallet.keypair.pubkey(), to_pubkey=to, lamports=lamports))
        r = await self._send_simple("withdraw", [ix], None, {"dest": dest, "sol": sol, "reason": reason})
        log.info("PARA ÇEKME %s: %.4f SOL -> %s (%s)", r["status"], sol, short(dest), reason)
        return r

    async def test_round_trip(self, sol: float = 0.01) -> dict:
        """Gerçek deneme: küçük bir JUP alımı ve hemen satışı. Tüm zinciri (teklif, imza, gönderim, onay, dolum
        okuma, hesap kapatma) gerçek parayla dener. Sadece mutlu yolu kanıtlar."""
        t0 = time.time()
        bal0 = await self.balance_sol()
        b = await self.buy(TEST_MINT, sol, {"test": True})
        if b["status"] != "confirmed":
            return {"ok": False, "step": "alım", "status": b["status"], "error": b.get("error")}
        self.db.x("UPDATE txs SET applied=1 WHERE id=?", (b["tx_id"],))
        await asyncio.sleep(3)
        s = await self.sell(TEST_MINT, None, {"test": True})
        if s["status"] != "confirmed":
            return {"ok": False, "step": "satış", "status": s["status"], "error": s.get("error"),
                    "buy": b["result"]}
        self.db.x("UPDATE txs SET applied=1 WHERE id=?", (s["tx_id"],))
        rent = 0.0
        for _ in range(3):
            await asyncio.sleep(2)
            rent = await self.close_empty(TEST_MINT)
            if rent:
                break
        bal1 = await self.balance_sol()
        return {"ok": True, "spent": b["result"]["sol_spent"], "received": s["result"]["sol_received"],
                "rent_back": rent, "net_cost": (bal0 or 0) - (bal1 or 0),
                "buy_latency": b["result"].get("latency"), "sell_latency": s["result"].get("latency"),
                "seconds": time.time() - t0}

    async def aclose(self):
        await self.client.aclose()
