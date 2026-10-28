"""14 Ekim gece (kullanıcı): canlı v2 - bölünmüş giriş, başka trader satınca çık, satış baskısında çık; lab eşi cl2.
Ağ yok, para yok. Çalıştırma: python tests/test_live_v2.py   (proje kökünden)
"""
import asyncio
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain, kopya, fikir  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig  # noqa: E402

M = "S" * 44


class Exec:
    """Gerçek yürütücü taklidi: her işlem deftere 'confirmed' yazılır; buy_delay ile alım süresi."""

    def __init__(self, db):
        self.db = db
        self.wallet = NS(exists=lambda: True)
        self.inflight, self.live_ids, self.calls = 0, set(), []
        self.buy_delay = 0.0

    async def balance_sol(self):
        return 5.0

    async def close_empty(self, mint):
        return 0.0

    def _tx(self, kind, mint, ctx, res, pid=None):
        tx_id = self.db.x("INSERT INTO txs(ts, kind, position_id, mint, sig, last_valid, status, ctx) VALUES "
                          "(?,?,?,?,?,?,?,?)", (time.time(), kind, pid, mint, f"sig{kind}{time.time()}{len(self.calls)}",
                                                1000, "confirmed", json.dumps(ctx, default=str)))
        return {"status": "confirmed", "tx_id": tx_id, "result": res}

    async def buy(self, mint, sol, ctx):
        self.calls.append(("buy", round(sol, 6), ctx.get("op")))
        await asyncio.sleep(self.buy_delay)
        tok = sol / 0.0001 if ctx.get("op") != "add" else sol / 0.000093
        return self._tx("buy", mint, ctx, {"sig": "b", "tokens": tok, "sol": -sol, "sol_spent": sol + (0.002 if ctx.get("op") != "add" else 0),
                                            "fee": 0.00005, "remaining": tok})

    async def sell(self, mint, tokens, ctx, position_id=None):
        self.calls.append(("sell", ctx.get("reason") or ctx.get("op"), bool(ctx.get("orphan"))))
        return self._tx("sell", mint, ctx, {"sig": "s", "tokens": 1.0, "sol": 0.05, "sol_received": 0.05, "fee": 0.00005,
                                             "remaining": 0.0}, position_id)


def real_engine():
    cfg, db, eng, tid = setup()
    eng.__class__ = type("RealEngine", (eng.__class__,), {"real_mode": property(lambda self: True)})
    ex = Exec(db)
    eng.ex = ex
    eng.wallet_balance = 5.0
    return cfg, db, eng, tid, ex


def open_split(db, eng, tid, mint=M, tr_usd=0.0095):
    """apply_tx yolu: bölünmüş ilk yarı (0,05 SOL takasa, 500 token, trader fiyatı $tr_usd = tr_usd/100 SOL)."""
    ctx = {"trader_id": tid, "symbol": "SPL", "signal_ts": time.time(), "policy": kopya.POLICY, "trader_price_usd": tr_usd,
           "sol_usd_open": 100.0, "rt": 2, "in_sol": 0.05, "split": {"sol": 0.03}, "brain": {"copy": True, "split": True}}
    tx_id = db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx) VALUES (?,?,?,?,?,?,?)",
                 (time.time(), "buy", mint, f"sb{time.time()}", 1000, "confirmed", json.dumps(ctx)))
    return tx_id, {"sig": "x", "tokens": 500.0, "sol_spent": 0.052, "fee": 0.00005, "remaining": 500.0}


async def test_split():
    print("1) Bölünmüş giriş: ilk yarı kaydı, ikinci yarı tetiği, ekleme hesabı")
    cfg, db, eng, tid, ex = real_engine()
    tx_id, res = open_split(db, eng, tid)
    await eng.apply_tx(tx_id, res)
    p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", (M,))
    sp = json.loads(p["arm_state"])["split"]
    check("giriş fiyatı piyasa bazlı (kira hariç): 0,05 / 500", abs(p["entry_price_sol"] - 0.0001) < 1e-12
          and abs(p["cost_sol"] - 0.052) < 1e-12)
    check("bölünme bekliyor: kalan 0,03 SOL, trader fiyatı 0,000095 SOL, 10 dk", sp["st"] == "wait"
          and abs(sp["sol"] - 0.03) < 1e-9 and abs(sp["tr"] - 0.000095) < 1e-12 and sp["until"] > time.time() + 590)
    check("giriş mesajında 'ilk yarı'", "ilk yarı" in eng.tg.sent[-1][0])
    eng._maybe_split(db.position(p["id"]), 0.0000935, time.time())
    check("fiyat trader fiyatının %2 altına inmedi: alım yok", not ex.calls and not eng._adds)
    eng._maybe_split(db.position(p["id"]), 0.000093, time.time())
    check("%2 altı: ikinci yarı başladı", p["id"] in eng._adds)
    await asyncio.sleep(0.05)
    q = db.position(p["id"])
    tok2 = 0.03 / 0.000093
    check("yürütücüye 0,03 SOL 'add' alımı", ex.calls == [("buy", 0.03, "add")])
    check("token / maliyet toplandı, giriş fiyatı ağırlıklı", abs(q["tokens"] - (500 + tok2)) < 1e-6
          and abs(q["cost_sol"] - 0.082) < 1e-9 and abs(q["entry_price_sol"] - (0.05 + 0.03) / (500 + tok2)) < 1e-12)
    check("bölünme bitti, mesaj 'İkinci yarı alındı'", json.loads(q["arm_state"])["split"]["st"] == "done"
          and "İkinci yarı alındı" in eng.tg.sent[-1][0])
    eng._maybe_split(db.position(p["id"]), 0.00008, time.time())
    check("ikinci kez alınmaz", len(ex.calls) == 1)

    tx2, res2 = open_split(db, eng, tid, mint="T" * 44, tr_usd=0.0105)
    await eng.apply_tx(tx2, res2)
    p2 = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", ("T" * 44,))
    check("trader fiyatı girişimizin üstündeyse ikinci yarı yok (lab kuralı)",
          json.loads(p2["arm_state"])["split"]["st"] == "none")


async def test_gates():
    print("2) İkinci yarı kapıları")
    for name, upd, cfgu, exp in (("kâr kademesi alındı", {"ladder_done": 1}, None, "expired"),
                                 ("çıkış istendi", {"exit_requested": "stop_loss"}, None, "expired"),
                                 ("kısmi satış yapıldı", {"realized_sol": 0.01}, None, "expired"),
                                 ("durduruldu", {}, {"paused": True}, "blocked"),
                                 ("ayar kapalı", {}, {"copy": {"split_enabled": False}}, "expired")):
        cfg, db, eng, tid, ex = real_engine()
        tx_id, res = open_split(db, eng, tid)
        await eng.apply_tx(tx_id, res)
        p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", (M,))
        if upd:
            db.update(p["id"], **upd)
        if cfgu:
            cfg.update(cfgu)
        eng._maybe_split(db.position(p["id"]), 0.00009, time.time())
        await asyncio.sleep(0.02)
        st = json.loads(db.position(p["id"])["arm_state"])["split"]["st"]
        check(f"{name}: alım yok ({exp})", not ex.calls and st == exp)
    cfg, db, eng, tid, ex = real_engine()
    tx_id, res = open_split(db, eng, tid)
    await eng.apply_tx(tx_id, res)
    p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", (M,))
    eng._maybe_split(db.position(p["id"]), 0.00009, time.time() + 601)
    check("10 dk geçti: alım yok (expired)", not ex.calls and json.loads(db.position(p["id"])["arm_state"])["split"]["st"]
          == "expired")


async def test_race_and_reconcile():
    print("3) Çıkış ikinci alımı bekler; mutabakattan gelen ekleme; kapalı pozisyona geç ekleme")
    cfg, db, eng, tid, ex = real_engine()
    ex.buy_delay = 0.3
    tx_id, res = open_split(db, eng, tid)
    await eng.apply_tx(tx_id, res)
    p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", (M,))
    eng._maybe_split(db.position(p["id"]), 0.00009, time.time())
    await asyncio.sleep(0.01)
    await eng._close(db.position(p["id"]), "trader_sold")
    check("önce ikinci yarı alındı, sonra hepsi satıldı (sahipsiz token kalmaz)",
          [c[0] for c in ex.calls] == ["buy", "sell"] and db.position(p["id"])["status"] == "closed")

    cfg, db, eng, tid, ex = real_engine()
    tx_id, res = open_split(db, eng, tid)
    await eng.apply_tx(tx_id, res)
    p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", (M,))
    ctx = {"op": "add", "position_id": p["id"], "trader_id": tid, "symbol": "SPL", "policy": kopya.POLICY, "in_sol": 0.03}
    tx_a = db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx) VALUES (?,?,?,?,?,?,?)",
                (time.time(), "buy", M, "sigadd", 1000, "confirmed", json.dumps(ctx)))
    await eng.apply_tx(tx_a, {"sig": "a", "tokens": 300.0, "sol_spent": 0.03, "fee": 0.00005, "remaining": 800.0})
    n_live = db.one("SELECT COUNT(*) c FROM positions WHERE book='live'")["c"]
    q = db.position(p["id"])
    check("mutabakattan gelen 'add' yeni pozisyon açmaz, mevcuda eklenir", n_live == 1 and abs(q["tokens"] - 800) < 1e-9
          and db.one("SELECT position_id FROM txs WHERE id=?", (tx_a,))["position_id"] == p["id"])
    db.update(p["id"], status="closed")
    tx_b = db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx) VALUES (?,?,?,?,?,?,?)",
                (time.time(), "buy", M, "sigadd2", 1000, "confirmed", json.dumps(ctx)))
    await eng.apply_tx(tx_b, {"sig": "a", "tokens": 300.0, "sol_spent": 0.03, "fee": 0.00005, "remaining": 300.0})
    await asyncio.sleep(0.02)
    check("pozisyon kapandıktan sonra gelen ekleme: token sahipsiz olarak satılır",
          ex.calls and ex.calls[-1] == ("sell", "split_late", True))


async def test_other_sold():
    print("4) Başka trader satınca çık")
    for frac, exp in ((0.4, False), (0.6, True), (None, True)):
        cfg, db, eng, tid, ex = real_engine()
        other = db.add_trader("t2", "V" * 44)
        pid = db.insert_position(book="live", real=1, policy=kopya.POLICY, trader_id=tid, mint=M, symbol="OTH",
                                 status="open", opened_ts=time.time() - 60, entry_price_sol=0.0001, cost_sol=0.05,
                                 tokens=500.0, last_mark_sol=0.05, arm_state="{}")
        s, sid = sig(db, other, 300, mint=M, side="sell", frac=frac)
        await eng._sell(db.trader(other), s, sid)
        await asyncio.sleep(0.05)
        closed = db.position(pid)["status"] == "closed"
        check(f"başka trader %{'tamamı' if frac is None else int(frac * 100)} sattı: {'çıkıldı' if exp else 'tutuldu'}",
              closed == exp and (not exp or db.position(pid)["exit_reason"] == "other_sold"))
    cfg, db, eng, tid, ex = real_engine()
    cfg.update({"copy": {"other_sold": False}})
    other = db.add_trader("t2", "V" * 44)
    pid = db.insert_position(book="live", real=1, policy=kopya.POLICY, trader_id=tid, mint=M, symbol="OTH", status="open",
                             opened_ts=time.time() - 60, entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0,
                             last_mark_sol=0.05, arm_state="{}")
    s, sid = sig(db, other, 300, mint=M, side="sell", frac=None)
    await eng._sell(db.trader(other), s, sid)
    await asyncio.sleep(0.05)
    check("ayar kapalı: tutuldu", db.position(pid)["status"] == "open")


async def test_sell_pressure():
    print("5) Satış baskısında çık (Dexscreener, 15 sn)")
    cfg, db, eng, tid, ex = real_engine()
    pid = db.insert_position(book="live", real=1, policy=kopya.POLICY, trader_id=tid, mint=M, symbol="SP", status="open",
                             opened_ts=time.time() - 60, entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0,
                             last_mark_sol=0.05, arm_state="{}")
    fw = fikir.FlowWatch(db)
    got = []

    async def fake_batch(mints):
        return [(M, time.time(), 50000.0, 4, 12, 0.01), ("Q" * 44, time.time(), 50000.0, 10, 12, 0.01)]
    fw._batch = fake_batch

    async def on_sp(m, b5, s5):
        got.append(m)
        await eng.on_sell_pressure(m, b5, s5)
    n = await fw.live_once(on_sp)
    await asyncio.sleep(0.05)
    check("yalnız baskılı token (12 satış ≥ 10 ve ≥ 2x4 alım) bildirildi", n == 1 and got == [M])
    check("pozisyondan çıkıldı (Satış baskısı)", db.position(pid)["status"] == "closed"
          and db.position(pid)["exit_reason"] == "sell_pressure")
    check("kayıt lab_flow'a yazıldı (lab kolları da okur)", db.one("SELECT COUNT(*) c FROM lab_flow")["c"] == 2)


def test_lab_twin():
    print("6) Lab eşi cl2")
    check("cl2 kolu: lab'e özel, akış + kendi girişi + başka satış", "cl2" in brain.ARMS and "cl2" in brain.LAB_ONLY
          and "cl2" in brain.FLOW_ARMS and "cl2" in brain.SELF_ACC and "cl2" in brain.OT_ARMS)
    st = {"tr": 0.97}
    brain.cl_step("cl2", st, 0.94, 60)
    check("cl2 bölünmüş giriş: %2 altında ikinci yarı (u=1)", st.get("f") == 1 and st.get("u") == 1.0)
    st = {"tr": 0.97, "sp": 1}
    check("cl2 satış baskısında çıkar", brain.cl_step("cl2", st, 1.0, 60) == ("all", "sell_pressure"))
    check("cl (eski eş) satış baskısına bakmaz", brain.cl_step("cl", {"tr": 0.97, "sp": 1}, 1.0, 60) is None)


async def test_entry_sizing():
    print("7) Giriş: ilk alım tutarın yarısı (en az asgari tutar), kalan bölünme olarak")
    for size_mult, exp_split in ((4.0, True), (1.0, False)):
        cfg, db, eng, tid, ex = real_engine()
        cfg.update({"copy": {"max_chase_pct": 15, "chase_wait_pct": 0, "select": "own", "warmup_trades": 0,
                             "conviction": [], "conviction_mode": "rel"}, "risk": {"per_trader_max": 10}})
        db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason, anchor) VALUES (?,?,?,?,?)",
                      (tid, kopya.ONAYLI, time.time(), "test", time.time()))
        db.db.execute("INSERT OR REPLACE INTO kopya_score(trader_id, ts, n, roi, ex_best, usd, ok) VALUES (?,?,?,?,?,?,1)",
                      (tid, time.time(), 20, 0.4, 0.2, 900))
        db.db.commit()
        full = eng.risk(tid, copy=True).size
        cfg.update({"risk": {"min_size_sol": full / size_mult * 1.0}})
        full = eng.risk(tid, copy=True).size
        s, sid = sig(db, tid, 1500, mint="Z" * 44)
        await eng._copy_buy(db.trader(tid), s, sid)
        b = [c for c in ex.calls if c[0] == "buy"]
        ctx = json.loads(db.one("SELECT ctx FROM txs WHERE kind='buy'")["ctx"]) if b else {}
        mn = float(cfg.risk.min_size_sol)
        if exp_split:
            first = max(round(full * 0.5, 4), mn)
            check(f"tutar {full:.4f}, asgari {mn:.4f}: ilk alım {first:.4f}, kalan bölünme",
                  b and abs(b[0][1] - first) < 1e-6 and abs(ctx["split"]["sol"] - (full - first)) < 1e-6
                  and ctx["in_sol"] == b[0][1])
        else:
            check(f"tutar {full:.4f}, asgari {mn:.4f}: kalan < 0,01 SOL -> bölünmez, tam tutar",
                  b and abs(b[0][1] - full) < 1e-6 and "split" not in ctx)


async def test_quote_reuse():
    print("8) Giriş hızı: ön kontrol teklifi alımda yeniden kullanılır (taze ve aynı tutar)")
    from fomokiller import executor as exmod
    seen = []

    class X(exmod.Executor):
        def __init__(self):
            self.wallet = NS(exists=lambda: True)
            self.cfg = NS(trade=NS(ata_rent_sol=0.002), live=NS(reserve_sol=0.05))

        async def balance_sol(self):
            return 5.0

        async def _swap(self, kind, inp, out, amount_raw, mint, sol_value, ctx, position_id=None, precheck=None, quote=None):
            if precheck is not None:
                await precheck
            seen.append((quote, "_quote" in ctx))
            return {"status": "failed", "tx_id": 0, "result": {}}
    x = X()
    q = {"inAmount": str(int(0.05 * 1e9)), "outAmount": "500"}
    await x.buy(M, 0.05, {"_quote": (q, time.time())})
    await x.buy(M, 0.05, {"_quote": (q, time.time() - 10)})
    await x.buy(M, 0.06, {"_quote": (q, time.time())})
    check("taze + aynı tutar: kullanıldı; deftere giden ctx'te teklif yok", seen[0] == (q, False))
    check("eski teklif (10 sn): yeniden sorulur", seen[1][0] is None)
    check("farklı tutar: yeniden sorulur", seen[2][0] is None)


async def main():
    await test_split()
    await test_gates()
    await test_race_and_reconcile()
    await test_other_sold()
    await test_sell_pressure()
    test_lab_twin()
    await test_entry_sizing()
    await test_quote_reuse()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
