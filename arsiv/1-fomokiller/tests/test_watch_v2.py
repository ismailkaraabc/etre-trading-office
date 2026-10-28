"""14 Ekim gece: Solana izleyici - liste değişince bağlantı kopmadan abonelik ekle/çıkar; öncelikli denetim.
Ağ yok. Çalıştırma: python tests/test_watch_v2.py   (proje kökünden)
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fomokiller import solana  # noqa: E402

ok = bad = 0


def check(name, cond):
    global ok, bad
    if cond:
        ok += 1
        print("  ✓", name)
    else:
        bad += 1
        print("  ✗", name)


class FakeWS:
    connects = 0

    def __init__(self, url):
        FakeWS.connects += 1
        self.sent, self.q, self.next_sub = [], asyncio.Queue(), 100
        FakeWS.last = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send(self, raw):
        m = json.loads(raw)
        self.sent.append(m)
        if m["method"] == "logsSubscribe":
            self.next_sub += 1
            await self.q.put(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": self.next_sub}))
        elif m["method"] == "logsUnsubscribe":
            await self.q.put(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": True}))

    async def recv(self):
        return await self.q.get()

    def notify(self, sub, sig):
        self.q.put_nowait(json.dumps({"method": "logsNotification", "params": {
            "subscription": sub, "result": {"value": {"signature": sig, "err": None}}}}))


class Rpc:
    def __init__(self):
        self.order = []

    async def call(self, method, params, **k):
        if method == "getSignaturesForAddress":
            self.order.append(params[0])
        return []


def test_prefilter():
    print("4) RPC tasarrufu: kesin alım-satım olmayan işlem okunmaz")
    sys_ = "Program 11111111111111111111111111111111 invoke [1]"
    tok = "Program TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA invoke [1]"
    jup = "Program JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4 invoke [1]"
    check("SOL transferi: okunmaz", solana.surely_not_swap([sys_, "Program 11111111111111111111111111111111 success"]))
    check("token transferi + hesap açma: okunmaz", solana.surely_not_swap(
        ["Program ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL invoke [1]", tok]))
    check("Jupiter (ya da bilinmeyen program) varsa okunur", not solana.surely_not_swap([sys_, jup, tok]))
    check("kesik log: okunur", not solana.surely_not_swap([sys_, "Log truncated"]))
    check("log yok: okunur", not solana.surely_not_swap(None) and not solana.surely_not_swap([]))


async def test_split_rpc():
    print("5) İki sağlayıcı: hız gerektirmeyen yöntemler ikinci sağlayıcıya")

    class R:
        def __init__(self, name):
            self.name, self.calls = name, []

        async def call(self, method, params, tries=4, bg=None):
            self.calls.append(method)
            return {"slot": 1} if method == "getTransaction" else []
    main, second = R("helius"), R("chainstack")
    s = solana.SplitRpc(main, second)
    await s.call("getTransaction", ["x"])
    await s.call("getBalance", ["w"])
    await s.call("getSignaturesForAddress", ["w"])
    await s.call("getTokenAccountsByOwner", ["w"])
    tx = await s.get_tx("sig")
    check("getTransaction / getBalance ikinci sağlayıcıda", second.calls[:2] == ["getTransaction", "getBalance"])
    check("işlem listesi / token hesapları Helius'ta (Chainstack ücretsizde yok)",
          main.calls == ["getSignaturesForAddress", "getTokenAccountsByOwner"])
    check("get_tx ikinci sağlayıcıdan okur", tx == {"slot": 1} and second.calls[-1] == "getTransaction")
    only = solana.SplitRpc(main, None)
    n = len(main.calls)
    await only.call("getTransaction", ["x"])
    check("ikinci sağlayıcı yoksa her şey Helius'ta", main.calls[n:] == ["getTransaction"])


async def main():
    import websockets
    websockets.connect = lambda url, **kw: FakeWS(url)
    rpc = Rpc()
    w = solana.WalletWatcher(lambda: "ws://x", rpc, None, None, priority_fn=lambda: {"C"})
    handled = []

    async def handle(sig, addr, src):
        handled.append((sig, addr))
        return True
    w._handle = handle

    async def no_audit_loop():
        await asyncio.sleep(3600)
    w._audit_loop = no_audit_loop
    w.wallets = {"A": "a", "B": "b"}
    task = asyncio.create_task(w.run())
    for _ in range(50):
        await asyncio.sleep(0.05)
        if w.subs == 2:
            break
    ws = FakeWS.last
    print("1) Başlangıç aboneliği")
    check("iki cüzdana abone, tek bağlantı", w.subs == 2 and FakeWS.connects == 1)
    print("2) Liste değişti (B çıktı, C girdi): bağlantı kopmaz")
    w.set_wallets({"A": "a", "C": "c"})
    for _ in range(50):
        await asyncio.sleep(0.05)
        if any(m["method"] == "logsUnsubscribe" for m in ws.sent) and w.subs == 2:
            break
    unsub = [m for m in ws.sent if m["method"] == "logsUnsubscribe"]
    subs = [m["params"][0]["mentions"][0] for m in ws.sent if m["method"] == "logsSubscribe"]
    check("yeniden bağlanma yok", FakeWS.connects == 1)
    check("B bırakıldı (logsUnsubscribe), C eklendi", len(unsub) == 1 and subs == ["A", "B", "C"] and w.subs == 2)
    ids = [m["id"] for m in ws.sent]
    check("istek kimlikleri benzersiz", len(ids) == len(set(ids)))
    ws.notify(103, "sigC")          # C'nin aboneliği 103
    ws.notify(102, "sigB")          # B'nin eski aboneliği: yok sayılır
    await asyncio.sleep(0.2)
    check("yeni cüzdanın (C) işlemi işlendi, çıkarılanınki (B) yok sayıldı", handled == [("sigC", "C")])
    print("3) Öncelikli denetim")
    rpc.order.clear()
    await w._audit("test")
    check("tam denetimde açık pozisyonun trader'ı (C) önce", rpc.order and rpc.order[0] == "C" and set(rpc.order) == {"A", "C"})
    rpc.order.clear()
    await w.priority_audit("test")
    check("öncelikli denetim yalnız C", rpc.order == ["C"])
    test_prefilter()
    await test_split_rpc()
    task.cancel()
    try:
        await task
    except BaseException:  # noqa: BLE001
        pass
    print(f"\n{ok} geçti, {bad} kaldı")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
