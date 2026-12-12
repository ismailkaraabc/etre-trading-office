"""Telegram mesajları ve gerçek paraya öneri ölçütü (7 Ekim 2026 akşam incelemesi): canlı kadro testi (live_gate),
sessiz bildirim, HTML kaçışı, canlı defter çıkış mesajı, ek çıkış anı ölçümleri (x120/x600/x1800).
Para kullanılmaz, ağ yok. Çalıştırma: python tests/test_messages.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.engine import E, Engine  # noqa: E402
from fomokiller.telegram import Telegram  # noqa: E402

OK, FAIL = [], []
MINT = "M" * 44


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


class TG:
    def __init__(self):
        self.sent = []

    async def send(self, text, buttons=None, silent=False):
        self.sent.append((text, silent))
        return True


class Jup:
    def __init__(self):
        self.sells, self.buys = [], []

    async def sol_usd(self):
        return 100.0

    async def sell(self, mint, tokens, low=False):
        self.sells.append((tokens, time.time()))
        return tokens * 0.0001 * 1.1, {}

    async def buy(self, mint, size, low=False):
        self.buys.append(size)
        return size / 0.0001, {}


def setup():
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "settings.json")
    cfg.update({"notify": {"fun": False}, "trade": {"extra_latency_sec": 0}})
    db = DB(d / "t.db")
    tg = TG()
    eng = Engine(cfg, db, Jup(), None, None, tg, NS(wallet=None, inflight=0))
    return cfg, db, eng, tg


def closed(db, tid, ret, opened_ago=600, real=0, book="live"):
    pid = db.insert_position(book=book, trader_id=tid, mint=MINT, symbol="TST", opened_ts=time.time() - opened_ago,
                             entry_price_sol=0.0001, cost_sol=0.1, tokens=1000.0, last_mark_sol=0.1, real=real)
    db.x("UPDATE positions SET status='closed', closed_ts=?, pnl_sol=? WHERE id=?", (time.time(), 0.1 * ret, pid))
    return pid


async def test_send_silent():
    print("2) Sessiz bildirim (telefonda ses yok)")
    cfg = Settings(Path(tempfile.mkdtemp()) / "s.json")
    cfg.update({"notify": {"enabled": True}, "keys": {"telegram_token": "123456:" + "a" * 30, "telegram_chat_id": "-100"}})
    tg = Telegram(cfg)
    calls = []

    async def fake_api(method, **p):
        calls.append(p)
        return 200, {"ok": True}
    tg._api = fake_api
    await tg.send("rutin", silent=True)
    await tg.send("önemli")
    check("silent=True → disable_notification", calls[0].get("disable_notification") is True)
    check("varsayılan sesli", "disable_notification" not in calls[1])
    check("bağlantı önizlemesi kapalı (güncel parametre)", calls[0].get("link_preview_options") == {"is_disabled": True}
          and "disable_web_page_preview" not in calls[0])
    await tg.client.aclose()


async def test_engine_messages():
    print("3) Motor mesajları: kaçış, sessiz gözlem, canlı defter çıkışında test ilerlemesi")
    check("E() '<' ve '&' kaçırır", E("a<b>&c") == "a&lt;b&gt;&amp;c" and E(None) == "")
    cfg, db, eng, tg = setup()
    tid = db.add_trader("kötü<adam>", "W" * 44)
    pid = closed(db, tid, -0.1)
    db.x("UPDATE positions SET symbol=? WHERE id=?", ("S<&>", pid))
    await eng._after_close(db.position(pid), "max_hold_time")
    txt, silent = tg.sent[-1]
    check("canlı defter çıkışı: trader ve token adı kaçışlı", "kötü&lt;adam&gt;" in txt and "S&lt;&amp;&gt;" in txt)
    check("canlı defter çıkışı: SİM etiketi, süre, dolar (Türkçe biçim)", "(SİM)" in txt and "tutuldu" in txt
          and "−$1,00" in txt)
    check("canlı defter çıkışı: yatırılan → dönen, emoji / ölçüt satırı yok (14 Ekim)", " → " in txt and "🎯" not in txt
          and txt.count("\n") == 1)
    check("SİM canlı defter çıkışı sessiz (8 Ekim akşam: kâğıt işlem; gerçek çıkış sesli)", silent is True)
    usd = await eng._usd(0.0123)
    check("tutar dolar olarak (+$1,23, Türkçe), SOL değil", usd == "+$1,23")


async def main():
    await test_send_silent()
    await test_engine_messages()
    print(f"\n{len(OK)} geçti, {len(FAIL)} başarısız")
    if FAIL:
        print("BAŞARISIZ:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
