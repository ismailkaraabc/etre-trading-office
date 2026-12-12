"""9 Ekim bağlantı fırtınası: tek denetim, 429 soğuması, arka plan yeniden denemeleri hız sınırında."""
import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fomokiller import solana  # noqa: E402

ok = bad = 0


def check(name, cond):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
        print("KALDI:", name)


class FakeRpc(solana.Rpc):
    def __init__(self, answers, rps=0):
        super().__init__(lambda: "http://ana", None, (lambda: rps) if rps else None)
        self.answers = list(answers)
        self.posts = []

    async def _post(self, url, method, params):
        self.posts.append((time.monotonic(), method))
        a = self.answers.pop(0) if self.answers else "ok"
        if a == "429":
            self._limited("2")
            return None, "HTTP 429"
        return a, None


async def t_cooldown():
    r = FakeRpc(["429", "ok"])
    t0 = time.time()
    res = await r.call("getBalance", ["x"], tries=3, bg=False)
    check("429 sonrası sonuç döner", res == "ok")
    check("429 sayıldı", r.limited == 1)
    check("Retry-After (2 sn) beklendi", time.time() - t0 >= 1.9)
    check("soğuma zamanı ayarlandı", r.cool_until > t0 + 1.5)


async def t_bg_retry_slot():
    r = FakeRpc(["429", "429", "ok"], rps=10)
    t0 = time.time()
    res = await r.call("getSignaturesForAddress", ["w"], tries=4)
    check("arka plan yeniden denemesi sonuç döner", res == "ok")
    gaps = [b[0] - a[0] for a, b in zip(r.posts, r.posts[1:])]
    check("arka plan denemeleri arasında soğuma beklendi", all(g >= 1.9 for g in gaps))
    check("üç istek gönderildi", len(r.posts) == 3)
    check("süre makul", time.time() - t0 < 12)


async def t_retry_after_parse():
    r = FakeRpc([])
    r._limited(None)
    check("Retry-After yoksa 1 sn", 0.5 < r.cool_until - time.time() <= 1.01)
    r.cool_until = 0
    r._limited("999")
    check("Retry-After en çok 30 sn", r.cool_until - time.time() <= 30.01)
    r.cool_until = 0
    r._limited("abc")
    check("bozuk Retry-After 1 sn", r.cool_until - time.time() <= 1.01)


async def t_single_audit():
    calls = []

    class R:
        async def call(self, method, params, **kw):
            calls.append(params[0])
            await asyncio.sleep(0.05)
            return []

    w = solana.WalletWatcher(lambda: "ws://x", R(), None, lambda s: None)
    w.wallets = {f"w{i}": f"t{i}" for i in range(10)}
    await asyncio.gather(*[w.audit_once("yeniden bağlanma") for _ in range(20)])
    check("20 eşzamanlı denetim isteği -> tek tur (10 cüzdan)", len(calls) == 10)
    check("denetim bitti, bayrak indi", w._auditing is False)
    await w.audit_once("periyodik")
    check("sonraki denetim yine çalışır", len(calls) == 20)


async def t_reconnect_backoff():
    """Bağlanıp hemen kopan sunucu: bekleme büyür, yeniden bağlanma denetimi 10 dk'da bir, yedekte takılmaz."""
    import websockets

    attempts = []

    class FakeWS:
        def __init__(self, url):
            self.url = url

        async def __aenter__(self):
            attempts.append((time.monotonic(), self.url))
            return self

        async def __aexit__(self, *a):
            return False

        async def send(self, m):
            pass

        async def recv(self):
            raise ConnectionError("kapandı")

    audits = []

    class R:
        async def call(self, method, params, **kw):
            return []

    orig_connect, orig_sleep = websockets.connect, asyncio.sleep
    sleeps = []

    async def fast_sleep(s):
        sleeps.append(s)
        await orig_sleep(0)

    websockets.connect = lambda url, **kw: FakeWS(url)
    solana.asyncio.sleep = fast_sleep
    try:
        w = solana.WalletWatcher(lambda: "ws://ana", R(), None, lambda s: None, ws_fallback_fn=lambda: "ws://yedek")
        w.wallets = {"a": "t"}
        orig_audit = w.audit_once

        async def counting(why):
            audits.append(why)
            await orig_audit(why)

        w.audit_once = counting
        task = asyncio.ensure_future(w.run())
        for _ in range(400):
            await orig_sleep(0)
            if len(attempts) >= 14:
                break
        task.cancel()
        try:
            await task
        except BaseException:  # noqa: BLE001
            pass
    finally:
        websockets.connect = orig_connect
        solana.asyncio.sleep = orig_sleep
    waits = [s for s in sleeps if s in (1, 2, 4, 8, 16, 30)]
    check("en az 14 deneme oldu", len(attempts) >= 14)
    check("bekleme sıfırlanmadan büyüdü (30 sn'ye ulaştı)", 30 in waits)
    check("hızlı kopuşta yeniden bağlanma denetimi tek kez", audits.count("yeniden bağlanma") <= 1)
    urls = [u for _, u in attempts]
    check("yedeğe geçti", "ws://yedek" in urls)
    i = urls.index("ws://yedek")
    check("yedek kopunca ana sunucu tekrar denendi", i + 1 < len(urls) and urls[i + 1] == "ws://ana")


async def main():
    await t_cooldown()
    await t_bg_retry_slot()
    await t_retry_after_parse()
    await t_single_audit()
    await t_reconnect_backoff()
    print(f"SONUÇ: {ok} geçti, {bad} kaldı")
    sys.exit(1 if bad else 0)


asyncio.run(main())
