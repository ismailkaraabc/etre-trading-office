"""Gerçek para yolu denetimi (7 Ekim 2026, para yatırmadan önce): aktarım güvenliği, pay hesabı, para giriş/çıkış
tespiti, boş cüzdan. Ağ yok, para yok (sahte RPC).

Çalıştırma: python tests/test_funds.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from solders.keypair import Keypair  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402

from fomokiller.app import Core  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.engine import Engine  # noqa: E402
from fomokiller.executor import ExecError, Executor  # noqa: E402
from fomokiller.ledger import SYSTEM_PROGRAM, Ledger  # noqa: E402

OK, FAIL = [], []
KP = Keypair()
ME = str(KP.pubkey())
OTHER = str(Keypair().pubkey())
PDA = str(Pubkey.find_program_address([b"vault"], Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"))[0])


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


class FakeWallet:
    keypair = KP
    pubkey = ME

    def exists(self):
        return True


class Rpc:
    """Sahte zincir: bakiye, imza listesi (en yeni önce), işlemler; gönderilen işlemler onaylanır."""

    def __init__(self, balance=1.0):
        self.balance, self.sigs, self.txs, self.sent, self.fail_tx = balance, [], {}, [], set()
        self.on_sig_call = None

    async def call(self, method, params, **k):
        if method == "getBalance":
            return {"value": int(self.balance * 1e9)}
        if method == "getLatestBlockhash":
            return {"value": {"blockhash": "11111111111111111111111111111111", "lastValidBlockHeight": 100}}
        if method == "sendTransaction":
            import base64
            from solders.transaction import Transaction
            tx = Transaction.from_bytes(base64.b64decode(params[0]))
            lam = int.from_bytes(bytes(tx.message.instructions[0].data)[4:12], "little")
            left = int(self.balance * 1e9) - lam - 5000
            if left < 0 or 0 < left < 890_880:  # Solana: InsufficientFunds / InsufficientFundsForRent
                self.rejected = getattr(self, "rejected", 0) + 1
                return "x"
            self.sent.append(params[0])
            self.balance = left / 1e9
            return "x"
        if method == "getSignatureStatuses":
            if getattr(self, "rejected", 0):
                self.rejected -= 1
                return {"value": [{"confirmationStatus": "confirmed", "err": {"InsufficientFundsForRent": 0}}]}
            return {"value": [{"confirmationStatus": "confirmed", "err": None}]}
        if method == "getSignaturesForAddress":
            if self.on_sig_call:
                self.on_sig_call()
            opts = params[1]
            lst = self.sigs
            if opts.get("before"):
                lst = lst[[s["signature"] for s in lst].index(opts["before"]) + 1:]
            if opts.get("until"):
                names = [s["signature"] for s in lst]
                lst = lst[:names.index(opts["until"])] if opts["until"] in names else lst
            return lst[:opts.get("limit", 1000)]
        raise AssertionError(method)

    async def get_tx(self, sig, tries=3):
        return None if sig in self.fail_tx else self.txs.get(sig)


def transfer_tx(amount_sol, incoming=True):
    pre, post = (int(1e9), int(1e9 + amount_sol * 1e9)) if incoming else (int(2e9), int(2e9 - amount_sol * 1e9 - 5000))
    return {"meta": {"err": None, "fee": 5000, "preBalances": [pre, 0], "postBalances": [post, 0],
                     "preTokenBalances": [], "postTokenBalances": []},
            "transaction": {"message": {"accountKeys": [ME, OTHER], "instructions": [
                {"programId": SYSTEM_PROGRAM, "parsed": {"type": "transfer"}}]}}}


def setup(balance=1.0):
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "s.json")
    cfg.update({"notify": {"fun": False}})
    db = DB(d / "t.db")
    rpc = Rpc(balance)
    ex = Executor(cfg, db, rpc, None, FakeWallet())
    return cfg, db, rpc, ex


async def test_transfer():
    print("1) Kumbaraya aktarım güvenliği")
    cfg, db, rpc, ex = setup(1.0)
    try:
        await ex.transfer_sol(PDA, 0.1, "t")
        check("program (PDA) adresine gönderim reddedildi", False)
    except ExecError as e:
        check("program (PDA) adresine gönderim reddedildi (SOL geri alınamazdı)", e.code == "dest" and not rpc.sent)
    try:
        await ex.transfer_sol(ME, 0.1, "t")
        check("botun kendi adresine gönderim reddedildi", False)
    except ExecError as e:
        check("botun kendi adresine gönderim reddedildi", e.code == "dest")
    try:
        await ex.transfer_sol(OTHER, 0.0005, "t")
        check("0.001 SOL altı reddedildi", False)
    except ExecError as e:
        check("0.001 SOL altı reddedildi (boş hesaba zincir kabul etmez, ücret boşa gider)", e.code == "amount")
    try:
        await ex.transfer_sol(OTHER, 0.96, "t")
        check("rezerv korunur", False)
    except ExecError as e:
        check("satış ücretleri için 0.05 SOL rezerv korunur (0.96/1.0 reddedildi)", e.code == "balance" and not rpc.sent)
    try:
        await ex.transfer_sol(OTHER, 0.95, "t")
        check("ücret de hesaba katılır", False)
    except ExecError as e:
        check("ücret de hesaba katılır (0.95 gönderilse rezerv 0.049995 kalırdı: reddedildi)", e.code == "balance")
    r = await ex.transfer_sol(OTHER, 0.9499, "t")
    check("rezerv kadarı kalacak şekilde gönderim yapıldı", r["status"] == "confirmed" and len(rpc.sent) == 1)
    tx = db.one("SELECT kind, applied FROM txs WHERE id=?", (r["tx_id"],))
    check("aktarım deftere 'withdraw' olarak yazıldı", tx["kind"] == "withdraw")
    check("...gönderimden sonra cüzdanda ~0.05 SOL kaldı", abs(rpc.balance - 0.050095) < 1e-9)
    try:
        await ex.transfer_sol(OTHER, 0.0497, "t", keep_reserve=False)
        check("kira sınırı altında bakiye bırakan çekme reddedildi", False)
    except ExecError as e:
        check("cüzdanda 0 ile kira sınırı arası bakiye bırakacak çekme reddedildi (zincir de reddederdi)", e.code == "rent")
    try:
        await ex.transfer_sol(OTHER, None, "t")
        check("rezervli 'tamamı' reddedilir", False)
    except ExecError as e:
        check("rezervli 'tamamı' reddedilir", e.code == "amount")
    r = await ex.transfer_sol(OTHER, None, "tamamı", keep_reserve=False)
    check("'tamamını çek' zincirde ONAYLANDI (sahte zincir kira kuralını uyguluyor)", r["status"] == "confirmed")
    check("...ve cüzdan tam 0 kaldı", rpc.balance == 0)


def test_ledger():
    print("2) Pay hesabı: tamamı çekilince artık pay kalmaz")
    d = Path(tempfile.mkdtemp())
    db = DB(d / "t.db")
    led = Ledger(db)
    led.record("live", "deposit", 1.0, 0.0, "s1")
    led.record("live", "withdraw", 1.0000000004, 1.0000000004, "s2")
    check("tamamı çekildi: pay tam sıfır (kayan nokta artığı yok)", led.units("live") == 0)
    led.record("live", "deposit", 0.5, 0.0, "s3")
    check("yeniden yatırmada birim değeri 1.0'dan başlar", abs(led.npu(0.5, "live") - 1.0) < 1e-9)
    led.record("live", "withdraw", 0.2, 0.5, "s4")
    check("kısmi çekme payı orantılı düşürür", abs(led.units("live") - 0.3) < 1e-9)


def core_like(rpc, db, balance):
    tg = []
    fake = NS(wallet=FakeWallet(), db=db, rpc=rpc, ledger=Ledger(db), engine=NS(wallet_balance=balance),
              jup=NS(sol_usd=lambda: _ret(120.0)), ex=NS(balance_sol=lambda: _ret(rpc.balance)), tg=NS(send=None), msgs=tg)

    async def send(text, buttons=None):
        tg.append(text)
    fake.tg.send = send
    fake.nav_for = lambda real: fake.engine.wallet_balance or 0
    fake._sigs_since = lambda pub, last, cap_pages=20: Core._sigs_since(fake, pub, last, cap_pages)
    fake.scan = lambda: Core.scan_flows(fake)
    return fake


async def _ret(v):
    return v


async def test_flows():
    print("3) Para giriş/çıkış tespiti")
    d = Path(tempfile.mkdtemp())
    db = DB(d / "t.db")
    rpc = Rpc(1.0)
    c = core_like(rpc, db, 1.0)
    rpc.sigs = [{"signature": "dep1"}]
    rpc.txs["dep1"] = transfer_tx(1.0)
    flip = {"n": 0}

    def race():  # ilk imza okuması ile ikincisi arasında yeni işlem gelir
        flip["n"] += 1
        if flip["n"] == 2:  # birinci okuma [dep1] döndü; ikinci okumadan önce dep2 gelir
            rpc.sigs = [{"signature": "dep2"}, {"signature": "dep1"}]
    rpc.on_sig_call = race
    await c.scan()
    check("ilk bakiye okunurken yeni işlem geldi: bu tur beklendi (çift/eksik sayım yok)",
          not db.one("SELECT 1 FROM cashflows WHERE mode='live'"))
    rpc.on_sig_call = None
    rpc.balance = c.engine.wallet_balance = 1.5
    await c.scan()
    check("ikinci turda kasa başladı (1.5 SOL, son imza dep2)", abs(c.ledger.units("live") - 1.5) < 1e-9
          and db.get_meta("flow_last_sig") == "dep2" and "Kasa başladı" in c.msgs[-1])
    # 150 yeni işlem: en eskisi para yatırma (eski kod sadece son 50'ye bakıp onu kaçırıyordu)
    new = [{"signature": f"n{i}"} for i in range(150)]  # n0 en yeni
    rpc.sigs = new + [{"signature": "dep2"}, {"signature": "dep1"}]
    for s in new:
        rpc.txs[s["signature"]] = {"meta": {"err": None, "preTokenBalances": [{"owner": ME, "mint": "X"}]},
                                   "transaction": {"message": {"accountKeys": [ME]}}}  # alım-satım (para hareketi değil)
    rpc.txs["n149"] = transfer_tx(0.5)
    c.engine.wallet_balance = 2.0
    await c.scan()
    check("150 işlemin en eskisindeki 0.5 SOL yatırma bulundu (sayfalama)", abs(c.ledger.deposits("live") - 2.0) < 1e-9)
    check("son işlenen imza en yenisi", db.get_meta("flow_last_sig") == "n0")
    # okunamayan işlem: ilerleme durur, sonraki işlem kaydedilmez; 30 dk sonra atlanır ve uyarılır
    rpc.sigs = [{"signature": "w2"}, {"signature": "bad"}, {"signature": "w1"}] + rpc.sigs
    rpc.txs["w1"] = transfer_tx(0.3, incoming=False)
    rpc.txs["w2"] = transfer_tx(0.2, incoming=False)
    rpc.fail_tx.add("bad")
    c.engine.wallet_balance = 1.5
    await c.scan()
    check("okunamayan işlemden önceki çekme kaydedildi", abs(c.ledger.withdrawn("live") - 0.3) < 1e-6)
    check("okunamayan işlemde durdu (sonraki işlem bekliyor)", db.get_meta("flow_last_sig") == "w1"
          and abs(c.ledger.withdrawn("live") - 0.3) < 1e-6)
    await c.scan()
    check("tekrar denendi, hâlâ bekliyor", db.get_meta("flow_last_sig") == "w1")
    c._flow_stuck["bad"] = time.time() - 31 * 60
    await c.scan()
    check("30 dk sonra atlandı ve devam edildi", db.get_meta("flow_last_sig") == "w2"
          and abs(c.ledger.withdrawn("live") - 0.5) < 1e-6)
    check("atlanan işlem Telegram'a bildirildi", any("okunamadı, atlandı" in m for m in c.msgs))


async def test_empty_wallet():
    print("4) Boş cüzdan: sahte düşüş kilidi yok")
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "s.json")
    cfg.update({"mode": "live", "notify": {"fun": False}})
    db = DB(d / "t.db")
    db.set_meta("live_test_ok", time.time())
    led = Ledger(db)
    led.record("live", "deposit", 1.0, 0.0, "s1")
    db.set_meta("hwm_live", 1.0)

    class TG:
        async def send(self, *a, **k):
            return True
    eng = Engine(cfg, db, NS(sol_usd=lambda: _ret(120.0)), None, None, TG(), NS(wallet=FakeWallet(), inflight=0),
                 ledger=led)
    eng.wallet_balance = 0.0
    d_ = eng.risk()
    check("bakiye 0 ve pay var: giriş yok ama 'cüzdan boş' (düşüş kilidi değil)", d_.block == "empty_wallet")
    eng.latch_drawdown()
    check("kalıcı düşüş kilidi konmadı", not db.get_meta("dd_lock_live"))
    eng.wallet_balance = 0.6
    check("para gelince normal risk hesabı (gerçek %40 düşüş görünür)", eng.risk().block != "empty_wallet")


async def main():
    await test_transfer()
    test_ledger()
    await test_flows()
    await test_empty_wallet()
    print(f"\n{len(OK)} geçti, {len(FAIL)} başarısız")
    if FAIL:
        print("BAŞARISIZ:", *FAIL, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
