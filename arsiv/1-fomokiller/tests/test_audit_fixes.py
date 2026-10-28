"""6 Ekim 2026 sistem denetiminde bulunan hataların testleri (para kullanılmaz, ağ yok).

Kapsam: cüzdan okumalarında 'confirmed' commitment, yeni alınan token'ın geç görünmesi, toz satışın okunması,
açılışta bakiye yokken sahte düşüş kilidi, kilidin sadece kasa döngüsünde konması, zirvenin yazılmaması,
deneme/sahipsiz işlemlerin pozisyon açmaması, Telegram HTML hatasında düz metin, okunamayan işlemin tekrar denenmesi.
Çalıştırma: python tests/test_audit_fixes.py   (proje kökünden)
"""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.engine import Engine  # noqa: E402
from fomokiller.executor import ExecError, Executor, parse_own  # noqa: E402
from fomokiller.ledger import Ledger  # noqa: E402
from fomokiller.solana import WalletWatcher, parse_swap  # noqa: E402
from fomokiller.telegram import Telegram, plain_text  # noqa: E402

OK, FAIL = [], []
WALLET = "OurWallet1111111111111111111111111111111111"
MINT = "MintAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


class FakeWallet:
    pubkey = WALLET

    def exists(self):
        return True


class FakeTG:
    def __init__(self):
        self.msgs = []

    async def send(self, text, buttons=None, silent=False):
        self.msgs.append(text)
        return True


class FakeJup:
    async def sol_usd(self):
        return 120.0


def tmp():
    d = Path(tempfile.mkdtemp())
    return Settings(d / "settings.json"), DB(d / "t.db")


def acc(amount: int, ui: str, owner_prog="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"):
    return {"pubkey": "Acc1111111111111111111111111111111111111111", "account": {"owner": owner_prog, "data": {
        "parsed": {"info": {"mint": MINT, "tokenAmount": {"amount": str(amount), "uiAmountString": ui}}}}}}


def sell_tx(lamport_delta: int, fee: int = 5000):
    return {"meta": {"err": None, "fee": fee, "preBalances": [1_000_000_000], "postBalances": [1_000_000_000 + lamport_delta],
                     "preTokenBalances": [{"owner": WALLET, "mint": MINT, "uiTokenAmount": {"uiAmountString": "1000"}}],
                     "postTokenBalances": [{"owner": WALLET, "mint": MINT, "uiTokenAmount": {"uiAmountString": "0"}}]},
            "transaction": {"message": {"accountKeys": [{"pubkey": WALLET}]}}}


async def test_executor():
    print("1) Cüzdan okumaları 'confirmed' ile yapılır; yeni alınan token geç görünse de satılır")

    class R:
        def __init__(self):
            self.params, self.calls = [], 0

        async def call(self, method, params, tries=4, bg=None):
            self.params.append((method, params))
            self.calls += 1
            if method == "getTokenAccountsByOwner":
                return {"value": [] if self.calls == 1 else [acc(1000, "1000")]}
            return {"value": {"lamports": 2039280}}

    cfg, db = tmp()
    r = R()
    ex = Executor(cfg, db, r, None, FakeWallet())
    await ex.holdings()
    await ex.token_accounts(MINT)
    tok = [p for m, p in r.params if m == "getTokenAccountsByOwner"]
    check("getTokenAccountsByOwner: commitment=confirmed (varsayılan 'finalized' ~13 sn geriden gelir)",
          tok and all(p[2].get("commitment") == "confirmed" for p in tok))

    r2 = R()
    ex2 = Executor(cfg, db, r2, None, FakeWallet())
    sent = {}

    async def fake_swap(kind, inp, out, raw, mint, sol_value, ctx, position_id=None):
        sent["raw"] = raw
        return {"status": "failed", "tx_id": 1}
    ex2._swap = fake_swap
    try:
        await ex2.sell(MINT, None, {})
        ok = sent.get("raw") == 1000
    except ExecError:
        ok = False
    check("ilk okumada token yok, ikinci okumada var -> 'dışarıdan kapandı' sanılmadan satış gönderildi", ok)

    print("2) Toz satış (ücret > gelir) okunur; sahte gelir yazılmaz")
    dust = sell_tx(50_000 - 105_000)  # 0.00005 SOL gelir, 0.000105 ücret+öncelik
    check("eski ayrıştırıcı bu satışı okuyamıyordu (sonsuza dek 'unknown' kalıyordu)", parse_swap(dust, WALLET) is None)
    p = parse_own(dust, WALLET, MINT)
    check("yeni ayrıştırıcı satışı okur", p is not None and p["side"] == "sell" and abs(p["amount"] - 1000) < 1e-9)

    class G:
        def __init__(self, tx):
            self.tx = tx

        async def get_tx(self, sig, tries=6):
            return self.tx
    ex3 = Executor(cfg, db, G(dust), None, FakeWallet())
    res = await ex3._result("s", MINT)
    check("net değişim negatifken gelir 0 (abs() sahte +0.000055 SOL yazardı)", res["sol_received"] == 0.0)
    ex4 = Executor(cfg, db, G(sell_tx(150_000_000)), None, FakeWallet())
    res = await ex4._result("s", MINT)
    check("normal satışta gelir doğru", abs(res["sol_received"] - 0.15) < 1e-9 and res["remaining"] == 0)


def live_engine():
    cfg, db = tmp()
    cfg.update({"mode": "live", "notify": {"fun": False}})
    db.set_meta("live_test_ok", time.time())

    class Ex:
        wallet = FakeWallet()
    led = Ledger(db)
    tg = FakeTG()
    eng = Engine(cfg, db, FakeJup(), None, None, tg, Ex(), ledger=led)
    led.reset("live", 1.65)
    return cfg, db, eng, led, tg


async def test_risk():
    print("3) Açılışta bakiye henüz okunmadıysa sahte düşüş kilidi YOK")
    cfg, db, eng, led, tg = live_engine()
    check("gerçek mod etkin (test kurgusu)", eng.real_mode)
    eng.wallet_balance = None
    d = eng.risk()
    eng.trade_size()
    await asyncio.sleep(0)
    check("bakiye yok -> giriş engeli 'no_balance'", d.block == "no_balance" and d.size == 0)
    check("kilit konmadı, uyarı gitmedi", not db.get_meta("dd_lock_live") and not tg.msgs)

    print("4) Düşüş kilidi sadece kasa döngüsünde (latch_drawdown) konur")
    eng.wallet_balance = 1.0  # birim değeri 0.61 -> zirveden %39
    d = eng.risk()
    await asyncio.sleep(0)
    check("anlık değerlendirme girişi engeller", d.block == "drawdown_pause")
    check("...ama kalıcı kilit koymaz (kaydı gecikmiş para çekme sahte kilit açmasın)", not db.get_meta("dd_lock_live"))
    db.x("INSERT INTO txs(ts, kind, mint, sig, status, ctx) VALUES (?,?,?,?,?,?)",
         (time.time(), "withdraw", None, "w1", "unknown", "{}"))
    eng.latch_drawdown()
    check("bekleyen işlem varken kilit konmaz", not db.get_meta("dd_lock_live"))
    db.x("UPDATE txs SET status='confirmed'")
    eng.latch_drawdown()
    await asyncio.sleep(0)
    check("kasa döngüsü kilidi koyar ve haber verir", bool(db.get_meta("dd_lock_live")) and
          any("Düşüş kilidi" in m for m in tg.msgs))

    print("5) Zirve (hwm) risk hesabında yazılmaz")
    cfg, db, eng, led, tg = live_engine()
    eng.wallet_balance = 3.3  # kaydı gecikmiş para yatırma: birim değeri geçici 2.0
    eng.risk()
    check("hwm değişmedi (sadece kasa döngüsü yazar)", float(db.get_meta("hwm_live")) == 1.0)
    check("peak() okur ama yazmaz", led.peak("live", 2.0) == 2.0 and float(db.get_meta("hwm_live")) == 1.0)

    print("6) Deneme / sahipsiz token işlemi sonradan onaylansa da pozisyon açmaz")
    for c in ({"test": True}, {"orphan": True}):
        tx_id = db.x("INSERT INTO txs(ts, kind, mint, sig, status, ctx, applied) VALUES (?,?,?,?,?,?,0)",
                     (time.time(), "buy", MINT, f"t{len(c)}{list(c)[0]}", "confirmed", json.dumps(c)))
        r = await eng.apply_tx(tx_id, {"sol_spent": 0.01, "tokens": 5.0, "fee": 0.000005})
        check(f"{list(c)[0]}: uygulanmadı, pozisyon yok, tekrar denenmez",
              r is False and not db.open_positions("live") and
              db.one("SELECT applied FROM txs WHERE id=?", (tx_id,))["applied"] == 1)


async def test_telegram():
    print("7) Telegram HTML hatası: mesaj düz metin olarak yine gider")
    cfg, _ = tmp()
    cfg.update({"keys": {"telegram_token": "123456789:" + "A" * 30, "telegram_chat_id": "-100"}, "notify": {"enabled": True}})
    tg = Telegram(cfg)
    calls = []

    async def fake_api(method, **p):
        calls.append(dict(p))
        if "parse_mode" in p:
            return 400, {"ok": False, "description": "Bad Request: can't parse entities: Unsupported start tag"}
        return 200, {"ok": True}
    tg._api = fake_api
    ok = await tg.send("⚠️ <b>Gerçek alım başarısız</b>: A&lt;B\nswap HTTP 502: <html>")
    check("ikinci deneme düz metin (parse_mode yok) ve başarılı", ok and len(calls) == 2 and "parse_mode" not in calls[1])
    check("etiketler atıldı, kodlar çözüldü", calls[1]["text"].startswith("⚠️ Gerçek alım başarısız: A<B"))
    check("plain_text bilinmeyen '<html>' metnini korur", "<html>" in plain_text("x <html> <b>y</b>"))


async def test_watcher():
    print("8) Okunamayan işlem (429) tekrar denenir; takas olmayan işlem denenmez")

    class R:
        def __init__(self, tx):
            self.tx = tx

        async def get_tx(self, sig, tries=6):
            return self.tx

    async def sol_usd():
        return 120.0
    w = WalletWatcher(lambda: "", R(None), sol_usd, lambda s: None)
    w._mark("sigA")
    await w._handle("sigA", "Addr", "audit")
    check("okunamadı -> 'görüldü' işareti kaldırıldı (denetim tekrar dener)", "sigA" not in w.seen)
    for _ in range(3):
        w._mark("sigA")
        await w._handle("sigA", "Addr", "audit")
    check("en fazla 3 deneme, sonra bırakılır", "sigA" in w.seen)
    w2 = WalletWatcher(lambda: "", R({"meta": {}, "transaction": {"message": {"accountKeys": []}}}), sol_usd, lambda s: None)
    w2._mark("sigB")
    await w2._handle("sigB", "Addr", "audit")
    check("okundu ama takas değil -> işaret kalır (boşuna tekrar okunmaz)", "sigB" in w2.seen)


async def main():
    await test_executor()
    await test_risk()
    await test_telegram()
    await test_watcher()
    print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALANLAR:", FAIL)
        sys.exit(1)


asyncio.run(main())
