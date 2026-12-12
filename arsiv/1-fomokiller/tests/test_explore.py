"""Keşif (9 Ekim): katı şart geçmeyen durumda SİM canlı defter Thompson örneklemesiyle yarım tutarla girer;
gerçek para ölçütüne sayılmaz, gerçek modda çalışmaz, çıkışlar aynı yöntem fonksiyonuyla.
Çalıştırma: python tests/test_explore.py   (proje kökünden)
"""
import asyncio
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig, rows_for  # noqa: E402


def test_pure():
    print("1) Keşif kararı (saf fonksiyon)")
    check("arm_of: arm:/exp: yöntemi, diğerleri None", brain.arm_of("arm:t10") == "t10" and brain.arm_of("exp:t2") == "t2"
          and brain.arm_of("follow") is None and brain.arm_of(None) is None and brain.arm_of("lab") is None)
    check("model yok → brain_cold", brain.explore(None, 500, 100, 1)[1]["reason"] == "brain_cold")
    rnd = random.Random(3)
    rows = (rows_for(500, 100, "t2", [0.05 + rnd.gauss(0, 0.1) for _ in range(60)])
            + rows_for(500, 100, "follow", [-0.3 + rnd.gauss(0, 0.2) for _ in range(60)]))
    m = brain.build_model(rows)
    check("katı şart bu veride geçmez (keşif gerekir)", brain.decide(m, 500, 100, 1)[1]["reason"] == "brain_no_edge")
    r = random.Random(1)
    picks = [brain.explore(m, 500, 100, 1, r) for _ in range(400)]
    arms = [a for a, _ in picks if a]
    check("pozitif beklenen yöntemle sık girer", len(arms) > 250)
    check("çok kötü yöntem (follow) neredeyse hiç seçilmez", arms.count("follow") <= 2)
    a, info = next(p for p in picks if p[0])
    check("bilgi: keşif işareti, yarım tutar, tahmin alanları", info["explore"] and info["mult"] == brain.EXP_MULT
          and "mean" in info and "n" in info and "lcb" in info)
    neg = brain.build_model(rows_for(500, 100, "t2", [-0.08 + rnd.gauss(0, 0.05) for _ in range(200)]))
    res = [brain.explore(neg, 500, 100, 1, r) for _ in range(300)]
    check("tüm yöntemler net zararda → neredeyse hiç girmez", sum(1 for a, _ in res if a) <= 3
          and res[0][1].get("reason") == "explore_negative")
    few = brain.build_model(rows_for(500, 100, "t2", [0.1] * 10))
    check("havuzda 20'den az sonuçlu yöntem örneklenmez", brain.explore(few, 500, 100, 1, r)[1]["reason"] == "brain_cold")
    outl = brain.build_model(rows_for(500, 100, "t2", [-0.06] * 99 + [40.0]))
    res = [brain.explore(outl, 500, 100, 1, r) for _ in range(300)]
    check("tek dev işlem (+%4000) kırpılır, kararı sürüklemez", sum(1 for a, _ in res if a) < 30)
    lot = brain.build_model(rows_for(500, 100, "t2", [-0.05] * 60) + rows_for(500, 100, "tp2", [0.5, -0.6] * 30),
                            {"t2": 1.0, "tp2": 0.3})
    res = [brain.explore(lot, 500, 100, 1, r) for _ in range(200)]
    check("tamamlanma oranı düşük (%30) yöntem keşifte seçilmez", all(a != "tp2" for a, _ in res))
    lot2 = brain.build_model(rows_for(500, 100, "tp2", [0.5, -0.4] * 30), {"tp2": 0.9})
    check("tamamlanma oranı yüksekse seçilebilir", any(brain.explore(lot2, 500, 100, 1, r)[0] == "tp2" for _ in range(50)))
    bad_tr = rows + rows_for(500, 100, "t2", [-0.6] * 40, tid=9, t0=900)
    mt = brain.build_model(bad_tr)
    res = [brain.explore(mt, 500, 100, 9, r) for _ in range(100)]
    check("trader seçilen yöntemde belirgin kötü → girmez", all(a is None for a, _ in res)
          and any(i.get("reason") == "brain_trader_weak" for _, i in res))


async def test_engine():
    print("2) Motor: SİM'de keşif girişi, ölçüte sayılmaz, gerçek modda yok, çıkış aynı yöntemle")
    cfg, db, eng, tid = setup()
    rnd = random.Random(4)
    eng.brain.model = brain.build_model(rows_for(1500, None, "t10", [0.04 + rnd.gauss(0, 0.05) for _ in range(30)]))
    s, sid = sig(db, tid, 1500, mint="E" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    p = db.one("SELECT * FROM positions WHERE book='live'")
    check("katı şart geçmedi ama keşifle girdi (exp:)", ok and p and p["policy"] == "exp:t10")
    check("yarım tutar", p and abs(p["cost_sol"] - (eng.risk(tid).size * brain.EXP_MULT)) < 0.01)
    check("giriş mesajı: keşif, sessiz", eng.tg.sent and "keşif" in eng.tg.sent[-1][0] and eng.tg.sent[-1][1] is True)
    check("çıkış aynı yöntem fonksiyonuyla (10. dakikada)", eng._trigger(db.position(p["id"]), 1.1, 0.00011,
                                                                      p["opened_ts"] + 601) == ("max_hold_time", None))
    db.x("UPDATE positions SET status='closed', closed_ts=?, pnl_sol=0.001 WHERE id=?", (time.time(), p["id"]))
    check("gerçek para ölçütüne sayılır (keşif ana sistem)", brain.gate(db, 0)["n"] == 1)
    db.set_meta("gate_since", time.time() + 1)
    check("ölçüt gate_since'ten önceki işlemleri saymaz (ileriye dönük)", brain.gate(db, 0)["n"] == 0)
    db.set_meta("gate_since", 0)
    e = brain.book_stats(db, 0, brain.EXP_PREFIX)
    check("keşif sonucu ayrı ölçülür", e["n"] == 1 and e["mean"] > 0 and "Keşif" in brain.explore_text(e))
    d_exp, d_arm = eng.risk(tid, explore=True), eng.risk(tid)
    check("keşif açık pozisyonu katı girişin sayaçlarını yemez", d_arm.block is None)
    for i in range(8):
        db.insert_position(book="live", policy="exp:t2", trader_id=tid, mint=f"X{i}" * 22, symbol="X",
                           opened_ts=time.time(), entry_price_sol=0.0001, cost_sol=0.01, tokens=100.0, arm_state="{}")
    d_free = eng.risk(tid + 1, explore=True)
    check("keşif: sayı sınırı yok (varsayılan), tutar dolu", d_free.block is None and d_free.size > 0)
    for i in range(30):
        db.insert_position(book="live", policy="exp:t2", trader_id=tid, mint=f"Y{i:02d}" * 11, symbol="Y",
                           opened_ts=time.time(), entry_price_sol=0.0001, cost_sol=0.05, tokens=100.0, arm_state="{}")
    check("keşif: toplam açık maliyet koruması geçerli", eng.risk(tid + 1, explore=True).block == "max_exposure")
    db.x("DELETE FROM positions WHERE mint LIKE 'Y%'")
    cfg.update({"brain": {"explore_limits": True}})
    check("explore_limits açıkken keşif kendi tavanına takılır",
          eng.risk(tid + 1, explore=True).block in ("max_positions", "entries_hour"))
    cfg.update({"brain": {"explore_limits": False}})
    cfg.update({"paused": True})
    check("elle durdurma keşfi de durdurur", eng.risk(tid + 1, explore=True).block == "paused")
    cfg.update({"paused": False})
    check("katı giriş keşif doluyken yine girebilir", eng.risk(tid + 1).block is None)
    cfg.update({"brain": {"explore": False}})
    s, sid = sig(db, tid, 1500, mint="F" * 44)
    await eng._brain_buy(db.trader(tid), s, sid, None)
    check("keşif kapalıyken girmez (brain_no_edge)", db.one("SELECT brain_reason FROM signals WHERE id=?",
                                                         (sid,))["brain_reason"] == "brain_no_edge")
    cfg.update({"brain": {"explore": True}})
    orig = eng.__class__
    eng.__class__ = type("RealEngine", (orig,), {"real_mode": property(lambda self: True)})
    try:
        s, sid = sig(db, tid, 1500, mint="G0" + "G" * 42)
        await eng._brain_buy(db.trader(tid), s, sid, None)
        check("gerçek modda kanıt kapısı (varsayılan) keşiften önce gelir: kanıtsız trader 'unproven'",
              db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))["brain_reason"] == "unproven")
        cfg.update({"brain": {"proven_only": False}})   # aşağısı: kapı kapalıyken keşif davranışı
        s, sid = sig(db, tid, 1500, mint="G" * 44)
        await eng._brain_buy(db.trader(tid), s, sid, None)
        r = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
        check("gerçek modda explore_real kapalıyken keşif çalışmaz", r["brain_action"] == "skipped"
              and r["brain_reason"] == "brain_no_edge" and not db.one("SELECT 1 FROM positions WHERE mint=?", ("G" * 44,)))
        cfg.update({"brain": {"explore_real": True}})
        calls = []

        async def fake_buy(mint, size, ctx):
            calls.append((mint, size, ctx.get("policy")))
            return {"status": "failed"}
        eng.ex.buy = fake_buy
        eng.wallet_balance = 1.65
        s, sid = sig(db, tid, 1500, mint="H" * 44)
        await eng._brain_buy(db.trader(tid), s, sid, None)
        check("explore_real açık: gerçek modda aynı keşif kararıyla gerçek alım denenir (exp:)",
              len(calls) == 1 and str(calls[0][2]).startswith("exp:"))
        # gerçek keşif tam tur (sahte zincir): onaylı alım -> pozisyon exp:t10 real, 💎 mesaj; 10. dk -> gerçek satış
        import json as _json
        txid = db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx, updated_ts) VALUES (?,?,?,?,?,?,?,?)",
                    (time.time(), "buy", "R" * 44, "sigR", 0, "confirmed", _json.dumps(
                        {"trader_id": tid, "symbol": "RTK", "policy": "exp:t10", "signal_ts": time.time(), "rt": 2,
                         "brain": {"cell": "$1–5k · ?", "explore": True, "mult": 0.5}}), time.time()))
        ok_tx = await eng.apply_tx(txid, {"sol_spent": 0.06, "tokens": 600.0, "fee": 0.0006})
        rp = db.one("SELECT * FROM positions WHERE mint=?", ("R" * 44,))
        check("gerçek keşif alımı: pozisyon real=1, exp:t10", ok_tx and rp and rp["real"] == 1 and rp["policy"] == "exp:t10")
        check("gerçek keşif giriş mesajı (keşif sistemi)", eng.tg.sent[-1][0].startswith("<b>Alım · keşif</b>"))
        check("gerçek keşif çıkışı aynı yöntemle (10. dk)",
              eng._trigger(rp, 1.1, 0.00011, rp["opened_ts"] + 601) == ("max_hold_time", None))
        sells = []

        async def fake_sell(mint, tokens, ctx, position_id=None):
            sells.append((mint, tokens, ctx.get("reason"), position_id))
            return {"status": "failed"}
        eng.ex.sell = fake_sell
        await eng._close(rp, "max_hold_time")
        check("çıkış gerçek satışa gider (tamamı, sebep max_hold_time)",
              sells and sells[0][0] == "R" * 44 and sells[0][1] is None and sells[0][2] == "max_hold_time")
        cfg.update({"brain": {"explore_real": False}})
    finally:
        eng.__class__ = orig


async def main():
    test_pure()
    await test_engine()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
