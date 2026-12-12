"""Gerçek işlem durum makinesi testleri (sahte zincir/yürütücü ile; para kullanılmaz).

Çalıştırma: python tests/test_reconcile.py   (proje kökünden)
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
from fomokiller.executor import ExecError, Executor  # noqa: E402

MINT = "MintAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
OK, FAIL = [], []


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


class FakeWallet:
    pubkey = "OurWallet1111111111111111111111111111111111"

    def exists(self):
        return True


class FakeJup:
    async def sol_usd(self):
        return 120.0

    async def prices_usd(self, mints):
        return {}

    async def sell(self, mint, tokens, *a):
        return tokens * 0.001, {}


class FakeTG:
    def __init__(self):
        self.msgs = []

    async def send(self, text, buttons=None, silent=False):
        self.msgs.append(text)
        return True


class FakeExec:
    """Yürütücünün dış davranışı: buy/sell -> deftere yaz, belirlenen durumu döndür; resolve -> zincirdeki 'gerçek'."""

    def __init__(self, db):
        self.db, self.wallet, self.inflight = db, FakeWallet(), 0
        self.chain = {}  # sig -> ("confirmed"|"failed"|None, result)
        self.next_status = "confirmed"
        self.n = 0
        self.wallet_tokens = 0.0

    def _journal(self, kind, ctx, pid=None):
        self.n += 1
        sig = f"sig{self.n}"
        tx_id = self.db.x("INSERT INTO txs(ts, kind, position_id, mint, sig, last_valid, status, ctx) VALUES "
                          "(?,?,?,?,?,?,?,?)", (time.time(), kind, pid, MINT, sig, 1000, "sending", json.dumps(ctx)))
        return tx_id, sig

    async def buy(self, mint, sol, ctx):
        tx_id, sig = self._journal("buy", ctx)
        res = {"sig": sig, "tokens": 1000.0, "sol": -sol - 0.0025, "sol_spent": sol + 0.0025, "fee": 0.0005,
               "remaining": 1000.0}
        self.chain[sig] = ("confirmed", res)
        st = self.next_status
        self.db.x("UPDATE txs SET status=? WHERE id=?", (st if st != "confirmed" else "confirmed", tx_id))
        if st == "confirmed":
            self.wallet_tokens += 1000
            return {"status": "confirmed", "tx_id": tx_id, "result": res}
        if st == "unknown":
            self.chain[sig] = (None, res)  # henüz zincirde görünmüyor
        return {"status": st, "tx_id": tx_id, "error": "x" if st == "failed" else None}

    async def token_accounts(self, mint):
        return [("ata", "prog", int(self.wallet_tokens * 1e6), float(self.wallet_tokens))] if self.wallet_tokens > 0 else []

    async def sell(self, mint, tokens, ctx, position_id=None):
        if self.wallet_tokens <= 0:
            raise ExecError("cüzdanda bu token yok", "no_tokens")
        tx_id, sig = self._journal("sell", ctx, position_id)
        sold = tokens or self.wallet_tokens
        res = {"sig": sig, "tokens": sold, "sol": 0.15, "sol_received": 0.15, "fee": 0.0005,
               "remaining": self.wallet_tokens - sold}
        st = self.next_status
        self.chain[sig] = ("confirmed", res) if st == "confirmed" else (None, res)
        self.db.x("UPDATE txs SET status=? WHERE id=?", (st, tx_id))
        if st == "confirmed":
            self.wallet_tokens -= sold
            return {"status": "confirmed", "tx_id": tx_id, "result": res}
        return {"status": st, "tx_id": tx_id}

    def land(self, sig):
        """Zaman aşımına uğramış işlem sonradan zincirde gerçekleşti."""
        st, res = self.chain[sig]
        self.chain[sig] = ("confirmed", res)
        if res.get("sol_spent"):
            self.wallet_tokens += res["tokens"]
        else:
            self.wallet_tokens -= res["tokens"]

    async def resolve(self, tx):
        st, res = self.chain.get(tx["sig"], (None, None))
        if st == "confirmed":
            self.db.x("UPDATE txs SET status='confirmed' WHERE id=?", (tx["id"],))
            return "confirmed", res, None
        if tx["status"] == "sending" and tx["sig"] == "crash":
            self.db.x("UPDATE txs SET status='expired' WHERE id=?", (tx["id"],))
            return "expired", None, None
        return "unknown", None, None

    async def holdings(self):
        return {MINT: {"ui": self.wallet_tokens, "raw": int(self.wallet_tokens), "accounts": []}} if self.wallet_tokens else {}

    async def close_empty(self, mint):
        return 0.002


def make():
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "settings.json")
    cfg.update({"mode": "live", "notify": {"fun": False}})
    db = DB(d / "t.db")
    db.set_meta("live_test_ok", time.time())
    tid = db.add_trader("t1", "TraderWallet11111111111111111111111111111111", tier="live")
    ex = FakeExec(db)
    eng = Engine(cfg, db, FakeJup(), None, None, FakeTG(), ex)
    eng.wallet_balance = 5.0
    return cfg, db, ex, eng, tid


def ctx(tid):
    return {"trader_id": tid, "symbol": "TST", "signal_ts": time.time(), "chase_pct": 1.0, "consensus": 0,
            "trader_price_usd": 0.01, "sol_usd_open": 120, "rt": 2}


async def main():
    print("1) Onaylanan alım + mutabakat tekrar uygulamamalı")
    cfg, db, ex, eng, tid = make()
    r = await ex.buy(MINT, 0.1, ctx(tid))
    check("pozisyon açıldı", await eng.apply_tx(r["tx_id"], r["result"]))
    await eng.reconcile_once()
    check("tek pozisyon", len(db.open_positions("live")) == 1)
    check("gerçek pozisyon", db.open_positions("live")[0]["real"] == 1)

    print("2) Aynı sonucun iki yoldan aynı anda uygulanması")
    res = await asyncio.gather(eng.apply_tx(r["tx_id"], r["result"]), eng.apply_tx(r["tx_id"], r["result"]))
    check("ikinci uygulama reddedildi", res == [False, False])
    check("hâlâ tek pozisyon", len(db.open_positions("live")) == 1)

    print("3) Zaman aşımına uğrayıp SONRADAN gerçekleşen alım")
    cfg, db, ex, eng, tid = make()
    ex.next_status = "unknown"
    r = await ex.buy(MINT, 0.1, ctx(tid))
    check("pozisyon henüz yok", len(db.open_positions("live")) == 0)
    check("token için yeni alım engelli (v5: beynin giriş engeli)", eng._brain_block(MINT, 0.1) == "tx_pending")
    ex.land("sig1")
    await eng.reconcile_once()
    check("mutabakatla pozisyon açıldı", len(db.open_positions("live")) == 1)
    await eng.reconcile_once()
    check("tekrar mutabakat çift açmadı", len(db.open_positions("live")) == 1)

    print("4) Zaman aşımına uğrayan satış: tekrar satış gönderilmemeli, sonradan gerçekleşince kapanmalı")
    cfg, db, ex, eng, tid = make()
    r = await ex.buy(MINT, 0.1, ctx(tid))
    await eng.apply_tx(r["tx_id"], r["result"])
    p = db.open_positions("live")[0]
    ex.next_status = "unknown"
    ok = await eng._close(p, "stop_loss")
    check("satış belirsiz -> pozisyon açık", not ok and db.position(p["id"])["status"] == "open")
    sent_before = ex.n
    ex.next_status = "confirmed"
    await eng._close(db.position(p["id"]), "stop_loss")
    check("bekleyen satış varken ikinci satış gönderilmedi", ex.n == sent_before)
    ex.land("sig2")
    await eng.reconcile_once()
    pp = db.position(p["id"])
    check("mutabakatla kapandı", pp["status"] == "closed")
    check("gerçek gelir yazıldı", abs((pp["proceeds_sol"] or 0) - 0.15) < 1e-9)

    print("5) Kaydedilmeden gerçekleşmiş satış (cüzdanda token yok)")
    cfg, db, ex, eng, tid = make()
    r = await ex.buy(MINT, 0.1, ctx(tid))
    await eng.apply_tx(r["tx_id"], r["result"])
    p = db.open_positions("live")[0]
    ex.wallet_tokens = 0  # kullanıcı elle sattı / kayıt dışı satış
    eng.rpc_bg = None     # ikinci sağlayıcı yok -> ATA cevabı belirsiz sayılır; test için sıfır kabul edilsin
    import fomokiller.engine as _em
    _orig_ata = _em.ata_balances

    async def _ata0(rpc, owner, mints):
        return {m: 0.0 for m in mints}
    _em.ata_balances = _ata0
    await eng._close(p, "trader_sold")
    check("17 Ekim: tek sıfır okumayla kapatılmaz", db.position(p["id"])["status"] == "open")
    eng._zero_seen[p["id"]] -= 60      # 45 sn sonra ikinci okuma
    await eng._close(db.position(p["id"]), "trader_sold")
    _em.ata_balances = _orig_ata
    pp = db.position(p["id"])
    check("dışarıdan kapandı olarak işaretlendi", pp["status"] == "closed" and pp["exit_reason"] == "external")
    check("kullanıcı uyarıldı", any("Pozisyon cüzdanda yok" in m for m in eng.tg.msgs))

    print("6) İşlem ortasında çöküş ('sending' kaldı) -> açılışta sonuçlandırılır")
    cfg, db, ex, eng, tid = make()
    db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx) VALUES (?,?,?,?,?,?,?)",
         (time.time(), "buy", MINT, "crash", 10, "sending", json.dumps(ctx(tid))))
    await eng.reconcile_once()
    check("süresi dolmuş sayıldı, pozisyon yok",
          db.one("SELECT status FROM txs WHERE sig='crash'")["status"] == "expired" and not db.open_positions("live"))

    print("7) Zincirde başarısız alım")
    cfg, db, ex, eng, tid = make()
    ex.next_status = "failed"
    r = await ex.buy(MINT, 0.1, ctx(tid))
    await eng.reconcile_once()
    check("pozisyon açılmadı", not db.open_positions("live"))
    check("token tekrar alınabilir (v5: beynin giriş engeli)", eng._brain_block(MINT, 0.1) in (None, "insufficient_cash"))

    print("8) Cüzdan kontrolü: kayıt dışı bakiye farkı ve sahipsiz token")
    cfg, db, ex, eng, tid = make()
    r = await ex.buy(MINT, 0.1, ctx(tid))
    await eng.apply_tx(r["tx_id"], r["result"])
    ex.wallet_tokens = 0.0
    await eng.wallet_check()
    check("yeni açılan pozisyon (90 sn içinde) bakiye görünmese de kapatılmadı", len(db.open_positions("live")) == 1)
    db.x("UPDATE positions SET opened_ts=opened_ts-120")
    ex.wallet_tokens = 600.0
    await eng.wallet_check()
    check("token miktarı cüzdana göre düzeltildi", abs(db.open_positions("live")[0]["tokens"] - 600) < 1e-6)

    print("9) Gerçek Executor.resolve (sahte RPC ile)")

    class R:
        def __init__(self, status, height):
            self.status, self.height = status, height

        async def call(self, method, params, tries=4):
            if method == "getSignatureStatuses":
                return {"value": [self.status]}
            if method == "getBlockHeight":
                return self.height
            raise AssertionError(method)

    d = Path(tempfile.mkdtemp())
    db2 = DB(d / "r.db")
    e = Executor(Settings(d / "s.json"), db2, None, None, FakeWallet())
    tid2 = db2.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status) VALUES (?,?,?,?,?,?)",
                 (time.time(), "buy", MINT, "s1", 1000, "sending"))
    tx = db2.one("SELECT * FROM txs WHERE id=?", (tid2,))
    e.rpc = R({"confirmationStatus": "confirmed", "err": {"InstructionError": [2, "x"]}}, 900)
    check("onay + hata -> failed", (await e.resolve(tx))[0] == "failed")
    e.rpc = R(None, 1000 + 151)
    check("bulunamadı + süre geçti -> expired", (await e.resolve(tx))[0] == "expired")
    e.rpc = R(None, 1000 + 10)
    check("bulunamadı + süre geçmedi -> unknown", (await e.resolve(tx))[0] == "unknown")

    print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALANLAR:", FAIL)
        sys.exit(1)


asyncio.run(main())
