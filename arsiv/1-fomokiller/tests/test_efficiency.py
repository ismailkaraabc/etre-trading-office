"""8 Ekim incelemesi: RPC (Helius kredisi) sayımı, birebir defterin dürüst değerlemesi, canlı kadro testinin gidişat
göstergesi, Telegram mesaj sayacı, panel önbelleği / sıkıştırma ve yanlış "KAÇAN SATIŞ" uyarısı. Ağ yok, para yok.
Çalıştırma: python tests/test_efficiency.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller.app import Core  # noqa: E402
from fomokiller.config import DEFAULTS, Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.engine import Engine  # noqa: E402
from fomokiller.solana import Rpc  # noqa: E402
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
        self.sent.append(text)
        return True


def setup():
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "settings.json")
    cfg.update({"notify": {"fun": False}, "trade": {"extra_latency_sec": 0}})
    db = DB(d / "t.db")
    return cfg, db


async def test_rpc_methods():
    print("1) RPC çağrıları yönteme göre sayılır (Helius kredisi tahmini)")
    rpc = Rpc(lambda: "http://x")

    class R:
        status_code = 200

        @staticmethod
        def json():
            return {"result": 1}

    async def post(url, json=None):
        return R()
    rpc.client = NS(post=post)
    for m in ["getTransaction"] * 3 + ["getSignaturesForAddress"] * 5 + ["getBalance"]:
        await rpc.call(m, [])
    mh = rpc.methods_per_hour()
    check("toplam = yöntemlerin toplamı", rpc.calls_per_hour() == 9 == sum(mh.values()))
    check("çoktan aza sıralı", list(mh) == ["getSignaturesForAddress", "getTransaction", "getBalance"])
    rpc._recent_m[0] = (time.time() - 4000, rpc._recent_m[0][1])
    check("1 saatten eski sayılmaz", rpc.methods_per_hour()["getTransaction"] == 2)
    check("aylık not: düşük kullanımda yok", Core._rpc_month_note({"rpc_per_hour": 1000}) == "")
    note = Core._rpc_month_note({"rpc_per_hour": 1936})
    check("aylık not: saatte 1.936 → ≈1,4M/ay uyarısı", "1,4M/ay" in note and "1M" in note)
    check("varsayılan denetim aralığı 60 dk (14 Ekim: RPC bütçesi), cüzdan kontrolü 3 dk",
          DEFAULTS["monitor"]["audit_sec"] == 3600 and DEFAULTS["monitor"]["wallet_check_sec"] == 180)


async def test_telegram_counter():
    print("4) Telegram mesaj sayacı")
    cfg = Settings(Path(tempfile.mkdtemp()) / "s.json")
    cfg.update({"notify": {"enabled": True}, "keys": {"telegram_token": "123456:" + "a" * 30, "telegram_chat_id": "-100"}})
    tg = Telegram(cfg)
    code = {"v": 200}

    async def fake_api(method, **p):
        return code["v"], {"ok": code["v"] == 200}
    tg._api = fake_api
    await tg.send("📊 <b>Durum 08:00</b> · 🧪 SİM\nkasa", silent=True)
    await tg.send("📊 <b>Durum 08:30</b> · 🧪 SİM\nkasa", silent=True)
    await tg.send("🟢 <b>CANLI GİRİŞ</b> bystevenr\n…")
    code["v"] = 500
    await tg.send("gitmeyen mesaj")
    s = tg.sent_stats(24)
    check("sadece gidenler sayılır (3), 1 sesli", s["n"] == 3 and s["loud"] == 1)
    check("türler sayı/saat olmadan gruplanır", s["kinds"].get("📊 Durum") == 2)
    await tg.client.aclose()


async def test_engine_quiet():
    print("5) Yanlış KAÇAN SATIŞ uyarısı yok (kontrol sırasında kapanan pozisyon)")
    cfg, db = setup()
    evs = []
    eng = Engine(cfg, db, None, None, None, TG(), NS(wallet=None, inflight=0), evs.append)
    eng._event("open", "live", "t", "X")
    check("akış olayı kaydedilir", len(evs) == 1 and evs[0]["book"] == "live")
    tid = db.add_trader("t", "A" * 44)
    pid = db.insert_position(book="live", policy="arm:follow", trader_id=tid, mint=MINT, symbol="X",
                             opened_ts=time.time() - 600, entry_price_sol=0.0001, cost_sol=0.1, tokens=1000.0,
                             last_mark_sol=0.1, arm_state="{}")
    sold, called = [], []

    async def fake_call(method, params, **kw):
        called.append(method)
        db.x("UPDATE positions SET status='closed' WHERE id=?", (pid,))  # bu arada zincirden gelen satışla kapandı
        return {"value": []}

    async def fake_sell(t, s, sid):
        sold.append(s)
    eng.rpc = NS(call=fake_call)
    eng._sell = fake_sell
    cfg.update({"monitor": {"missed_sell_check_sec": 20}})
    real_sleep = asyncio.sleep

    async def fast_sleep(x):
        await real_sleep(0)
    asyncio.sleep = fast_sleep
    try:
        task = asyncio.create_task(eng.missed_sell_loop())
        for _ in range(50):
            await real_sleep(0)
        task.cancel()
    finally:
        asyncio.sleep = real_sleep
    check("bakiye kontrolü çalıştı", called == ["getTokenAccountsByOwner"])
    check("kontrol sırasında kapanan pozisyon için satış/uyarı yok", not sold)


async def main():
    await test_rpc_methods()
    await test_telegram_counter()
    await test_engine_quiet()
    print(f"\n{len(OK)} geçti, {len(FAIL)} başarısız")
    if FAIL:
        print("BAŞARISIZ:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
