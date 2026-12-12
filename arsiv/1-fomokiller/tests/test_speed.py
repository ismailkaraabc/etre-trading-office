"""12 Ekim akşam: giriş hızı. (1) gönderimden sonraki ilk saniyelerde sık yeniden gönderim + durum sorgusu,
(2) alımda bakiye kontrolü swap kurulumuyla paralel; yetersizse işlem gönderilmez.
Çalıştırma: python tests/test_speed.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller import executor as exmod  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.executor import ExecError, Executor  # noqa: E402

OK, FAIL = [], []


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


class FakeWallet:
    pubkey = "OurWallet1111111111111111111111111111111111"

    def __init__(self):
        from solders.keypair import Keypair
        self.keypair = Keypair()

    def exists(self):
        return True


class FakeRpc:
    def __init__(self, land_after: float, balance: float = 5.0):
        self.t0 = time.time()
        self.land_after, self.balance = land_after, balance
        self.sends, self.calls = [], []

    async def call(self, method, params, tries=3):
        self.calls.append(method)
        if method == "sendTransaction":
            self.sends.append(time.time() - self.t0)
            return "sig"
        if method == "getSignatureStatuses":
            if time.time() - self.t0 >= self.land_after:
                return {"value": [{"confirmationStatus": "confirmed", "slot": 1234, "err": None}]}
            return {"value": [None]}
        if method == "getBlockHeight":
            return 10
        if method == "getBalance":
            await asyncio.sleep(0.05)
            return {"value": int(self.balance * 1e9)}
        raise AssertionError(method)


def make(rpc):
    cfg = Settings(Path(tempfile.mkdtemp()) / "s.json")
    db = DB(Path(tempfile.mkdtemp()) / "t.db")
    ex = Executor(cfg, db, rpc, None, FakeWallet())

    async def result(sig, mint):
        return {"sig": sig, "tokens": 10.0, "sol": -0.05, "sol_spent": 0.05, "fee": 0.0001, "remaining": 10.0}
    ex._result = result
    return cfg, db, ex


async def test_resend():
    print("1) Hızlı yeniden gönderim")
    rpc = FakeRpc(land_after=1.6)
    cfg, db, ex = make(rpc)
    tx_id = db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status) VALUES (?,?,?,?,?,?)",
                 (time.time(), "buy", "M", "sig", 100, "sending"))
    t0 = time.time()
    r = await ex._send_until_final(tx_id, "sig", "wire", 100, "M")
    took = time.time() - t0
    check("onaylandı, zincir bloğu kaydedildi", r["status"] == "confirmed" and r["result"]["slot"] == 1234)
    check(f"ilk saniyelerde ≥3 gönderim ({len(rpc.sends)})", len(rpc.sends) >= 3)
    check(f"onay ~0,5 sn içinde fark edildi ({took:.2f} sn, eskiden ≥2 sn adım)", took < 2.3)
    check("blok yüksekliği her turda sorulmaz", rpc.calls.count("getBlockHeight") <= 2)
    check("sabitler", exmod.FAST_STEP == 0.5 and exmod.FAST_RESEND_SEC == 10.0)


async def test_parallel_balance():
    print("2) Bakiye kontrolü paralel")
    rpc = FakeRpc(land_after=0.0)
    cfg, db, ex = make(rpc)
    order = []

    async def build(kind, inp, out, amount_raw, mint, sol_value, ctx):
        order.append(("build_start", "getBalance" in rpc.calls))
        await asyncio.sleep(0.1)
        raise ExecError("swap alınamadı (test)")
    ex._build_swap = build
    try:
        await ex.buy("M" * 44, 0.05, {})
        raised = None
    except ExecError as e:
        raised = str(e)
    check("kurulum hatası yukarı iletilir", raised and "test" in raised)
    check("bakiye sorgusu kurulumla aynı anda başladı", order and len(order) == 1)
    n_before = db.one("SELECT COUNT(*) c FROM txs")["c"]

    rpc2 = FakeRpc(land_after=0.0, balance=0.01)
    cfg, db, ex = make(rpc2)
    built = []

    async def build_ok(kind, inp, out, amount_raw, mint, sol_value, ctx):
        built.append(1)
        return {"swapTransaction": "", "lastValidBlockHeight": 1}
    ex._build_swap = build_ok
    try:
        await ex.buy("M" * 44, 0.05, {})
        err = None
    except ExecError as e:
        err = e
    check("yetersiz bakiye: ExecError('balance')", err is not None and err.code == "balance")
    check("yetersiz bakiyede hiçbir şey gönderilmedi / deftere yazılmadı",
          "sendTransaction" not in rpc2.calls and db.one("SELECT COUNT(*) c FROM txs")["c"] == 0 and n_before == 0)


async def test_sender():
    print("3) Helius Sender yolu")
    from solders.instruction import Instruction
    from solders.pubkey import Pubkey
    cb = Pubkey.from_string("ComputeBudget111111111111111111111111111111")
    ix = Instruction(cb, bytes([2]) + (200_000).to_bytes(4, "little"), [])
    b = exmod._cu_bump(ix, 3000)
    check("hesaplama sınırı +3000", int.from_bytes(bytes(b.data)[1:5], "little") == 203_000)
    other = Instruction(cb, bytes([3]) + (5).to_bytes(8, "little"), [])
    check("birim fiyatı talimatı değişmez", bytes(exmod._cu_bump(other, 3000).data) == bytes(other.data))
    check("RPC adresinden anahtar", exmod._url_key("https://x.helius-rpc.com/?api-key=ABC") == "ABC"
          and exmod._url_key("https://x.com/") is None)

    rpc = FakeRpc(land_after=0.0)
    cfg, db, ex = make(rpc)
    check("varsayılan açık", ex.sender_on() and int(cfg.live.sender_tip_lamports) == 10_000)
    cfg.update({"keys": {"helius_rpc": "https://mainnet.helius-rpc.com/?api-key=K1"}})
    check("Sender adresi swqos_only + anahtar", ex._sender_url().endswith("?swqos_only=true&api-key=K1"))
    # kurulamazsa eski yol (/swap) kullanılır
    used = []

    async def no_sender(*a, **k):
        used.append("sender")
        return None

    async def old_build(*a, **k):
        used.append("swap")
        raise ExecError("test: eski yol çağrıldı")
    ex._build_sender, ex._build_swap = no_sender, old_build
    try:
        await ex._swap("buy", "A", "B", 1, "M", 0.05, {})
    except ExecError:
        pass
    check("Sender kurulamadı -> eski yol", used == ["sender", "swap"] and ex.stats["sender_fallback"] == 1)
    # Sender ile kurulan işlem iki yoldan gönderilir
    from solders.keypair import Keypair
    from solders.message import MessageV0
    from solders.hash import Hash
    from solders.transaction import VersionedTransaction
    kp = ex.wallet.keypair
    tx = VersionedTransaction(MessageV0.try_compile(kp.pubkey(), [], [], Hash.default()), [kp])
    sent = []

    async def built(*a, **k):
        return {"tx": tx, "last_valid": 100}

    async def to_sender(wire):
        sent.append(wire)
    ex._build_sender, ex._send_sender = built, to_sender
    r = await ex._swap("buy", "A", "B", 1, "M", 0.05, {})
    await asyncio.sleep(0.05)
    row = db.one("SELECT ctx FROM txs ORDER BY id DESC LIMIT 1")
    check("onaylandı; Sender'a da gönderildi; defterde via=sender",
          r["status"] == "confirmed" and sent and '"via": "sender"' in row["ctx"] and ex.stats["sender"] == 1)
    # 3 kez üst üste zincire girmezse kapanır
    ex.sender_expired = exmod.SENDER_MAX_EXPIRED
    check("3 kez girmeyince kapanır", not ex.sender_on())
    cfg.update({"live": {"sender": False}})
    ex.sender_expired = 0
    check("ayarla kapatılabilir", not ex.sender_on())


async def main():
    await test_resend()
    await test_parallel_balance()
    await test_sender()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
