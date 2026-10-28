"""15 Ekim sabah: ATA bakiyesi (ikinci sağlayıcı), imza okumalarının ayrı kaynağa yönlenmesi, taranmamış cüzdan denetimi."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fomokiller import solana  # noqa: E402

FAILS = []


def check(name, cond):
    print(("  \u2713 " if cond else "  \u2717 ") + name)
    if not cond:
        FAILS.append(name)


class FakeRpc:
    def __init__(self, reply=None):
        self.reply, self.calls = reply, []

    async def call(self, method, params, tries=4, bg=None):
        self.calls.append(method)
        return self.reply(method, params) if callable(self.reply) else self.reply


W, M = "So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"


async def test_ata():
    acc = {"data": {"parsed": {"info": {"mint": M, "tokenAmount": {"uiAmountString": "12.5"}}}}}
    r = await solana.ata_balances(FakeRpc(lambda m, p: {"value": [acc, None]}), W, [M])
    check("ATA: iki programdan toplanır", r == {M: 12.5})
    r = await solana.ata_balances(FakeRpc(lambda m, p: {"value": [None, None]}), W, [M])
    check("ATA: hesap yok -> 0", r == {M: 0.0})
    r = await solana.ata_balances(FakeRpc(lambda m, p: {"value": [None]}), W, [M])
    check("ATA: eksik cevap -> None (Helius doğrular)", r is None)
    bad = {"data": {"parsed": {"info": {"mint": W, "tokenAmount": {"uiAmountString": "1"}}}}}
    r = await solana.ata_balances(FakeRpc(lambda m, p: {"value": [bad, None]}), W, [M])
    check("ATA: başka mint -> None", r is None)
    check("ATA: rpc yok -> None", await solana.ata_balances(None, W, [M]) is None)


async def test_split():
    main, second, sigs = FakeRpc([]), FakeRpc([]), FakeRpc([])
    sr = solana.SplitRpc(main, second, sigs=sigs)
    await sr.call("getSignaturesForAddress", [W, {}])
    await sr.call("getTransaction", ["x"])
    await sr.call("getTokenAccountsByOwner", [W])
    check("imza -> ayrı kaynak, işlem -> ikinci, diğer -> ana",
          sigs.calls == ["getSignaturesForAddress"] and second.calls == ["getTransaction"]
          and main.calls == ["getTokenAccountsByOwner"])


async def test_audit_fresh():
    now = time.time()
    sigs = [{"signature": "new", "blockTime": now - 30}, {"signature": "old", "blockTime": now - 3600}]
    w = solana.WalletWatcher(lambda: "", FakeRpc(sigs), None, None)
    w.prime_enabled = False
    w.wallets = [W] if isinstance(getattr(w, "wallets", None), list) else {W}
    handled = []

    async def h(sig, wallet, src):
        handled.append(sig)
    w._handle = h
    await w._audit("test", [W])
    await asyncio.sleep(0)
    check("taranmamış cüzdan: yalnız son 3 dk işlenir, eskisi 'görüldü'", handled == ["new"] and "old" in w.seen)


async def main():
    await test_ata()
    await test_split()
    await test_audit_fresh()
    print("HATA:", FAILS if FAILS else "yok")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    asyncio.run(main())
