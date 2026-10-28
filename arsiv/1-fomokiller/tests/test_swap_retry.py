"""11 Ekim 2026 13:29: gerçek alım 'FAILED_TO_SIMULATE_SWAP / Failed to simulate the swap: RPC failed' ile atlandı
(Jupiter'in KENDİ simülasyon RPC'si düştü; işlem zincire hiç gitmedi, sinyal kaçtı). Testler (para yok, ağ yok):
  - geçici Jupiter hatasında (sim RPC, ağ, 429) yeni teklifle yeniden denenir; program hatasında hemen vazgeçilir
  - Jupiter simüle edemeyip işlemi verdiyse kendi RPC'mizde simüle edilir; geçmezse deftere yazılmaz, gönderilmez
  - fiyat API'si bayat bağlantıda (ConnectError) bir kez daha dener (lab turu boşa gitmesin)
Çalıştırma: python tests/test_swap_retry.py   (proje kökünden, PYTHONIOENCODING=utf-8)
"""
import asyncio
import base64
import json
import sys
import tempfile
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller import executor as exmod  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.executor import ExecError, Executor  # noqa: E402
from fomokiller.pricing import Jupiter  # noqa: E402
from fomokiller.solana import WSOL  # noqa: E402

OK, FAIL = [], []
MINT = "GWSD6vTestMint1111111111111111111111111111pump"
SIM_RPC = {"errorCode": "FAILED_TO_SIMULATE_SWAP", "error": "Failed to simulate the swap: RPC failed"}
PROG = {"errorCode": "SIMULATION_ERROR", "error": "Program log: custom program error: 0x1771"}


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


def tmp():
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "settings.json")
    cfg.update({"live": {"sender": False}})   # bu dosya Jupiter /swap yolunun yeniden denemelerini test eder
    return cfg, DB(d / "t.db")


class Resp:
    def __init__(self, code, body):
        self.status_code, self._b, self.text = code, body, json.dumps(body)

    def json(self):
        return self._b


class FakeJup:
    def __init__(self, posts):
        self.posts, self.quotes, self.n_post = list(posts), 0, 0

    async def quote(self, inp, out, amount_raw, bps=300, low=False):
        self.quotes += 1
        return {"outAmount": "1000", "inAmount": str(amount_raw)}

    async def post(self, url, json):
        self.n_post += 1
        item = self.posts.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeRpc:
    def __init__(self, sim=None, raise_=None):
        self.sim, self.raise_, self.calls = sim, raise_, []

    async def call(self, method, params, tries=4, bg=None):
        self.calls.append(method)
        if self.raise_:
            raise self.raise_
        return {"value": self.sim}


class FakeWallet:
    def __init__(self):
        from solders.keypair import Keypair
        self.keypair = Keypair()
        self.pubkey = str(self.keypair.pubkey())

    def exists(self):
        return True


def tx_b64(kp) -> str:
    from solders.hash import Hash
    from solders.message import Message
    from solders.system_program import TransferParams, transfer
    from solders.transaction import VersionedTransaction
    ix = transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=kp.pubkey(), lamports=1))
    msg = Message.new_with_blockhash([ix], kp.pubkey(), Hash.default())
    return base64.b64encode(bytes(VersionedTransaction(msg, [kp]))).decode()


async def build(ex):
    return await ex._build_swap("buy", WSOL, MINT, 10 ** 8, MINT, 0.1, {})


async def test_build():
    exmod.SIM_RETRY_WAIT = (0.0, 0.0)
    cfg, db = tmp()
    print("1) Jupiter simülasyon RPC'si düştü ama işlem geldi -> hemen döner, simulationError taşır")
    fj = FakeJup([Resp(200, {"swapTransaction": "AA==", "simulationError": SIM_RPC})])
    ex = Executor(cfg, db, FakeRpc(), fj, FakeWallet())
    j = await build(ex)
    check("işlem döndü (kendi simülasyonumuza gidecek)",
          j.get("swapTransaction") == "AA==" and bool(j.get("simulationError")))
    check("1 teklif + 1 swap isteği", fj.quotes == 1 and fj.n_post == 1)
    check("sayaç sim_rpc=1", ex.stats["sim_rpc"] == 1)

    print("2) geçici hata + işlem yok, sonra ağ kopması, 3. denemede temiz işlem -> her denemede YENİ teklif")
    fj = FakeJup([Resp(200, {"simulationError": SIM_RPC}), httpx.ConnectError(""),
                  Resp(200, {"swapTransaction": "AA==", "simulationError": None})])
    ex = Executor(cfg, db, FakeRpc(), fj, FakeWallet())
    j = await build(ex)
    check("temiz işlem döndü", j.get("swapTransaction") == "AA==" and not j.get("simulationError"))
    check("3 teklif + 3 swap isteği", fj.quotes == 3 and fj.n_post == 3)

    print("3) 429 -> yeniden dener")
    fj = FakeJup([Resp(429, {}), Resp(200, {"swapTransaction": "AA=="})])
    ex = Executor(cfg, db, FakeRpc(), fj, FakeWallet())
    j = await build(ex)
    check("ikinci denemede işlem", j.get("swapTransaction") == "AA==" and fj.n_post == 2)

    print("4) program hatası (kayma vb.) -> ilk seferde ExecError('simulation'), yeniden denenmez")
    fj = FakeJup([Resp(200, {"swapTransaction": "AA==", "simulationError": PROG}),
                  Resp(200, {"swapTransaction": "AA=="})])
    ex = Executor(cfg, db, FakeRpc(), fj, FakeWallet())
    try:
        await build(ex)
        ok = False
    except ExecError as e:
        ok = e.code == "simulation" and fj.n_post == 1 and "0x1771" in str(e)
    check("hemen vazgeçildi, 1 istek", ok)

    print("5) 3 denemede de geçici hata -> ExecError, deftere hiçbir şey yazılmaz")
    fj = FakeJup([Resp(200, {"simulationError": SIM_RPC})] * 3)
    ex = Executor(cfg, db, FakeRpc(), fj, FakeWallet())
    try:
        await build(ex)
        ok = False
    except ExecError as e:
        ok = e.code == "simulation" and fj.n_post == 3 and "3 denemede" in str(e)
    check("3 denemeden sonra vazgeçildi", ok)
    check("txs boş", db.one("SELECT COUNT(*) c FROM txs")["c"] == 0)

    print("6) HTTP 400 -> hemen ExecError")
    fj = FakeJup([Resp(400, {"error": "bad"}), Resp(200, {"swapTransaction": "AA=="})])
    ex = Executor(cfg, db, FakeRpc(), fj, FakeWallet())
    try:
        await build(ex)
        ok = False
    except ExecError as e:
        ok = "HTTP 400" in str(e) and fj.n_post == 1
    check("400'de yeniden denenmez", ok)


async def test_self_simulation():
    exmod.SIM_RETRY_WAIT = (0.0, 0.0)

    def swap_resp(w, sim_err):
        return Resp(200, {"swapTransaction": tx_b64(w.keypair), "simulationError": sim_err,
                          "lastValidBlockHeight": 100})

    async def run(rpc, sim_err):
        cfg, db = tmp()
        w = FakeWallet()
        ex = Executor(cfg, db, rpc, FakeJup([swap_resp(w, sim_err)]), w)
        sent = {}

        async def fake_send(tx_id, sig, wire, last_valid, mint, sender=False):
            sent["tx_id"] = tx_id
            return {"status": "confirmed", "tx_id": tx_id, "result": {}}
        ex._send_until_final = fake_send
        try:
            r = await ex._swap("buy", WSOL, MINT, 10 ** 8, MINT, 0.1, {})
            err = None
        except ExecError as e:
            r, err = None, e
        return ex, db, sent, r, err

    print("7) Jupiter simüle edemedi + işlem geldi -> kendi RPC simülasyonu geçti -> deftere yazıldı, gönderildi")
    rpc = FakeRpc(sim={"err": None, "unitsConsumed": 150000, "logs": []})
    ex, db, sent, r, err = await run(rpc, SIM_RPC)
    check("simulateTransaction çağrıldı", rpc.calls == ["simulateTransaction"])
    check("gönderildi", err is None and r["status"] == "confirmed" and bool(sent.get("tx_id")))
    check("deftere 1 işlem yazıldı", db.one("SELECT COUNT(*) c FROM txs")["c"] == 1)
    check("sayaç sim_fallback=1", ex.stats["sim_fallback"] == 1)

    print("8) kendi simülasyonda program hatası -> ExecError, deftere yazılmaz, gönderilmez")
    rpc = FakeRpc(sim={"err": {"InstructionError": [6, {"Custom": 6001}]},
                       "logs": ["Program log: Instruction: Route", "Program log: Error: Slippage tolerance exceeded"]})
    ex, db, sent, r, err = await run(rpc, SIM_RPC)
    check("ExecError('simulation') ve hata metninde 6001 + log", err is not None and err.code == "simulation"
          and "6001" in str(err) and "Slippage" in str(err))
    check("gönderilmedi, defter boş", not sent and db.one("SELECT COUNT(*) c FROM txs")["c"] == 0)

    print("9) kendi RPC de cevap vermedi -> ExecError (simüle edilmemiş işlem asla gönderilmez)")
    rpc = FakeRpc(raise_=RuntimeError("timeout"))
    ex, db, sent, r, err = await run(rpc, SIM_RPC)
    check("ExecError, gönderilmedi", err is not None and err.code == "simulation" and not sent
          and db.one("SELECT COUNT(*) c FROM txs")["c"] == 0)

    print("10) Jupiter temiz simüle etti -> kendi RPC çağrılmaz (ek yük yok)")
    rpc = FakeRpc()
    ex, db, sent, r, err = await run(rpc, None)
    check("simulateTransaction çağrılmadı, gönderildi", rpc.calls == [] and err is None and bool(sent.get("tx_id")))


async def test_price_retry():
    def mk(fail_times):
        calls = {"n": 0}

        def handler(req):
            calls["n"] += 1
            if calls["n"] <= fail_times:
                raise httpx.ConnectError("")
            return httpx.Response(200, json={WSOL: {"usdPrice": 150.0}})
        j = Jupiter(lambda: "https://api.jup.ag", None, min_interval=0, headers_fn=lambda: {},
                    limits_fn=lambda: (10, 10.0, 3))
        j.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        return j, calls

    print("11) fiyat API'si: ilk istek ConnectError -> bir kez daha dener, lab turu boşa gitmez")
    j, calls = mk(1)
    p = await j.prices_usd([WSOL], low=True)
    check("fiyat ikinci denemede geldi", p.get(WSOL) == 150.0 and calls["n"] == 2)
    check("başarısız sayılmadı, retry sayıldı",
          j.price_fail == 0 and j.price_retry == 1 and j.stats()["price_retry"] == 1)

    print("12) üç kez de kopuk -> boş sonuç, price_fail=1, hata metni yazılır (4. deneme yok)")
    j, calls = mk(5)
    p = await j.prices_usd([WSOL], low=True)
    check("boş sonuç, 3 deneme", p == {} and calls["n"] == 3)
    check("price_fail=1, ConnectError yazıldı", j.price_fail == 1 and "ConnectError" in (j.price_err or ""))


async def main():
    await test_build()
    await test_self_simulation()
    await test_price_retry()
    print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALANLAR:", FAIL)
        sys.exit(1)


asyncio.run(main())
