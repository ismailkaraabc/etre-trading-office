"""Kanıt kapısı (10 Ekim gece): gerçek modda gerçek para yalnız laboratuvarda kanıtlı trader'a, onun kanıtlı yöntemiyle
(prv:<yöntem>), tam tutarla; kanıtsız trader 'unproven' ile atlanır. SİM'de kapı yok (keşif sürer). follow'da canlı stop.
Çalıştırma: python tests/test_proof.py   (proje kökünden, PYTHONIOENCODING=utf-8)
"""
import asyncio
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig  # noqa: E402


def lab_rows(arm, rets, tid=1, mints=None, t0=0):
    return [{"arm": arm, "ret": r, "mint": (mints[i % len(mints)] if mints else f"m{i}"), "ts": t0 + i,
             "trader_id": tid} for i, r in enumerate(rets)]


def test_pure():
    print("1) Kanıt kuralı (saf fonksiyon)")
    check("arm_of: prv: de yöntem", brain.arm_of("prv:follow") == "follow" and brain.arm_of("prv:t10") == "t10")
    check("sonuç yok → kanıt yok", brain.proof_of([]) is None)
    STRICT = (12, 8, True)
    good = [0.08, -0.03, 0.12, 0.05, -0.02, 0.09, 0.04, -0.01, 0.07, 0.03, 0.06, -0.04]
    check("sert kural: 11 sonuç yetmez", brain.proof_of(lab_rows("t10", good[:-1]), STRICT) is None)
    p = brain.proof_of(lab_rows("t10", good), STRICT)
    check("sert kural: 12 sonuç, ort/en iyi hariç/iki yarı > 0 → kanıtlı", p and p["arm"] == "t10" and p["n"] == 12
          and p["mean"] > 0 and p["ex_top"] > 0 and p["a"] > 0 and p["b"] > 0)
    check("az token (aynı 3 token) → kanıt yok", brain.proof_of(lab_rows("t10", good, mints=["a", "b", "c"]), STRICT) is None)
    one_big = [-0.05] * 11 + [3.0]
    check("tek dev işlem (en iyi hariç negatif) → kanıt yok", brain.proof_of(lab_rows("t10", one_big), STRICT) is None)
    halves = [0.3] * 6 + [-0.05] * 6
    check("sert kural: ilk yarı kârlı, ikinci yarı zararlı → kanıt yok", brain.proof_of(lab_rows("t10", halves), STRICT) is None)
    check("varsayılan (8/6, yarısız): aynı veri geçer", brain.proof_of(lab_rows("t10", halves)) is not None)
    check("varsayılan: 8 sonuç yeter, 7 yetmez", brain.proof_of(lab_rows("t10", good[:8])) is not None
          and brain.proof_of(lab_rows("t10", good[:7])) is None)
    check("proof_rules: ayar yoksa sabitler", brain.proof_rules(None) == (brain.PROOF_N, brain.PROOF_MINTS, brain.PROOF_HALVES))
    check("aykırı değer kırpılır (EXP_CAP) ama kural yine geçerli",
          brain.proof_of(lab_rows("t10", [0.05] * 11 + [40.0]))["mean"] < 1.0)
    rows = lab_rows("t10", good) + lab_rows("follow", [x * 3 for x in good])
    check("birden çok yöntem geçerse en iyi hariç ortalaması yüksek olan (follow)", brain.proof_of(rows)["arm"] == "follow")
    rows += lab_rows("runner", [0.02] * 12)
    tbl = brain.proof_table(rows + lab_rows("t10", [-0.1] * 12, tid=2))
    check("tablo: yalnız kanıtlı trader'lar", list(tbl) == [1] and tbl[1]["arm"] == "follow")
    txt = brain.proof_text(tbl, {1: "glabuz"}, STRICT)
    check("metin: isim + yöntem + sayılar", "glabuz" in txt and "trader %90+ satınca" in txt and "12 sonuç" in txt)
    check("metin: kanıt yoksa açıklama", "Kanıtlı trader yok" in brain.proof_text({}, {}))


async def test_engine():
    print("2) Motor: gerçek modda kanıt kapısı, SİM'de yok, prv: ile giriş, follow'da canlı stop")
    cfg, db, eng, tid = setup()
    tid2 = db.add_trader("t2", "V" * 44)
    rnd = random.Random(4)
    # keşif modeli: t10 havuzu pozitif (SİM'de keşif girişi olsun)
    from test_brain import rows_for
    eng.brain.model = brain.build_model(rows_for(1500, None, "t10", [0.04 + rnd.gauss(0, 0.05) for _ in range(30)]))
    eng.brain.model["proof"] = brain.proof_table(lab_rows("follow", [0.08, -0.03, 0.12, 0.05, -0.02, 0.09, 0.04,
                                                                      -0.01, 0.07, 0.03, 0.06, -0.04], tid=tid))
    check("model: t1 follow ile kanıtlı, t2 değil", eng.brain.proof(tid)["arm"] == "follow" and eng.brain.proof(tid2) is None)
    s, sid = sig(db, tid2, 1500, mint="E" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid2), s, sid, None)
    p = db.one("SELECT * FROM positions WHERE book='live'")
    check("SİM'de kapı yok: kanıtsız trader keşifle girer (exp:)", ok and p and p["policy"] == "exp:t10")
    orig = eng.__class__
    eng.__class__ = type("RealEngine", (orig,), {"real_mode": property(lambda self: True)})
    try:
        eng.wallet_balance = 1.65
        calls = []

        async def fake_buy(mint, size, ctx):
            calls.append((mint, size, ctx))
            return {"status": "failed"}
        eng.ex.buy = fake_buy
        s, sid = sig(db, tid2, 1500, mint="G" * 44)
        await eng._brain_buy(db.trader(tid2), s, sid, None)
        r = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
        check("gerçek mod: kanıtsız trader 'unproven' ile atlanır, alım denenmez",
              r["brain_action"] == "skipped" and r["brain_reason"] == "unproven" and not calls)
        s, sid = sig(db, tid, 1500, mint="H" * 44)
        await eng._brain_buy(db.trader(tid), s, sid, None)
        check("gerçek mod: kanıtlı trader kendi yöntemiyle (prv:follow) gerçek alım dener",
              len(calls) == 1 and calls[0][2].get("policy") == "prv:follow")
        full = eng.risk(tid).size
        check("kanıtlı giriş tam tutar (keşif yarımı değil)", abs(calls[0][1] - full) < 1e-6)
        cfg.update({"brain": {"proven_only": False, "explore_real": True}})
        s, sid = sig(db, tid2, 1500, mint="I" * 44)
        await eng._brain_buy(db.trader(tid2), s, sid, None)
        check("proven_only kapalı: eski davranış (keşif, exp:)", len(calls) == 2 and str(calls[1][2].get("policy")).startswith("exp:"))
        cfg.update({"brain": {"proven_only": True}})
        # gerçek kanıtlı pozisyon (sahte zincir): prv:follow real=1, mesaj KANITLI, trader satınca kapanır, -%50'de stop
        txid = db.x("INSERT INTO txs(ts, kind, mint, sig, last_valid, status, ctx, updated_ts) VALUES (?,?,?,?,?,?,?,?)",
                    (time.time(), "buy", "R" * 44, "sigR", 0, "confirmed", json.dumps(
                        {"trader_id": tid, "symbol": "RTK", "policy": "prv:follow", "signal_ts": time.time(), "rt": 2,
                         "brain": {"cell": "$1–5k · ?", "proven": True, "mult": 1.0, "n": 12, "lcb": 0.03}}), time.time()))
        ok_tx = await eng.apply_tx(txid, {"sol_spent": 0.06, "tokens": 600.0, "fee": 0.0006})
        rp = db.one("SELECT * FROM positions WHERE mint=?", ("R" * 44,))
        check("gerçek kanıtlı alım: pozisyon real=1, prv:follow", ok_tx and rp and rp["real"] == 1 and rp["policy"] == "prv:follow")
        check("giriş mesajı: Alım · kanıtlı trader", "kanıtlı trader" in eng.tg.sent[-1][0])
        check("follow: fiyat düşmeden, trader satmadan tutulur", eng._trigger(rp, 0.8, 0.00008, rp["opened_ts"] + 3600) is None)
        check("follow: canlı stop -%50'de satar (gerçek parada felaket koruması)",
              eng._trigger(rp, 0.45, 0.000045, rp["opened_ts"] + 3600) == ("stop_loss", None))
        st = json.loads(db.position(rp["id"])["arm_state"] or "{}")
        check("follow: trader %50 satınca tutulur, %90'ı geçince kapanır", brain.arm_trader_sell("follow", st, 0.5) is None
              and brain.arm_trader_sell("follow", st, 0.9) == ("all", "trader_sold"))
        db.x("UPDATE positions SET status='closed', closed_ts=?, pnl_sol=0.001 WHERE id=?", (time.time(), rp["id"]))
        g = brain.gate(db, 0)
        check("gerçek para ölçütü prv: işlemi sayar (gerçek kısım dahil)", g["n"] == 1 and g["n_real"] == 1)
    finally:
        eng.__class__ = orig


def test_completion():
    print("3) Kanıt kapısı ölçüm tamlığı + boşlukta biten tutma süresi (11 Ekim)")
    good = [0.08, -0.03, 0.12, 0.05, -0.02, 0.09, 0.04, -0.01]
    rows = lab_rows("tp2", good, tid=1) + lab_rows("t10", good, tid=2)
    tbl = brain.proof_table(rows, None, {"tp2": 0.4, "t10": 0.99})
    check("geçerli oranı düşük yöntem (tp2 %40) kanıt sayılmaz; t10 sayılır", 1 not in tbl and tbl[2]["arm"] == "t10")
    tbl = brain.proof_table(rows, None, {"tp2": 0.9, "t10": 0.99})
    check("oran yeterliyse tp2 de kanıt olur", tbl[1]["arm"] == "tp2")
    check("tamlık verilmezse eski davranış", brain.proof_table(rows)[1]["arm"] == "tp2")
    check("ölçüm aralığı kademesi 60 dk ile çakışmaz", brain.CADENCE[0][0] > 3600 and brain.cadence(3650) == 20)


async def test_gap_close():
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="K" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    now = time.time()
    # 62 dk'lık pozisyon, son ölçüm 58 dk önce (uzun boşluk): follow/runner düşer, tp15/tp2/trail mum bekler
    db.x("UPDATE positions SET opened_ts=?, last_quote_ts=? WHERE id=?", (now - 3720, now - 3500, pid))
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {a["arm"]: a for a in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("boşluk: tp15/tp2/trail mum bekliyor", all(arms[a]["done"] == 0 and "gap" in json.loads(arms[a]["st"])
                                                   for a in ("tp15", "tp2", "trail")))
    db.db.executescript("CREATE TABLE IF NOT EXISTS candles (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL, "
                        "PRIMARY KEY (mint, ts)); CREATE TABLE IF NOT EXISTS path_status (mint TEXT PRIMARY KEY, first_ts REAL, "
                        "done_until REAL, complete INTEGER DEFAULT 0, fails INTEGER DEFAULT 0)")
    t0 = int(now) - 3720
    # mumlar: giriş $0.01; boşlukta fiyat 0,9x-1,1x (eşik yok), son kapanış $0,0105 (= +%5 orta fiyat)
    db.db.executemany("INSERT OR REPLACE INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)",
                      [("K" * 44, t0 + 60 * i, 0.01, 0.011, 0.009, 0.0105, 1) for i in range(63)])
    db.x("INSERT OR REPLACE INTO path_status(mint, first_ts, done_until) VALUES (?,?,?)", ("K" * 44, t0, now))
    eng.lab._tried.clear()
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {a["arm"]: a for a in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("tutma süresi boşlukta bitti (tp15 30 dk, tp2/trail 60 dk): iptal değil, mum kapanışıyla max_hold_time",
          all(arms[a]["done"] == 1 and arms[a]["reason"] == "max_hold_time" and arms[a]["ret"] is not None
              for a in ("tp15", "tp2", "trail")) and eng.lab.counts["gap_closed"] == 3)
    check("sonuç mum kapanışına göre (+%5 orta fiyat, satış farkı ve ücret düşülmüş: -%5..+%5)",
          all(-0.05 < arms[a]["ret"] < 0.05 for a in ("tp15", "tp2", "trail")))
    check("sonuç öğrenmeye girer (ret var)", arms["tp2"]["ret"] is not None)
    # eşik aşılmışsa yine iptal
    s, sid = sig(db, tid, 1500, mint="L" * 44)
    pid2 = await eng._lab_buy(db.trader(tid), s, sid)
    db.x("UPDATE positions SET opened_ts=?, last_quote_ts=? WHERE id=?", (now - 3720, now - 3500, pid2))
    eng.lab._tried.clear()
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    db.db.executemany("INSERT OR REPLACE INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)",
                      [("L" * 44, t0 + 60 * i, 0.01, 0.011, 0.003, 0.0105, 1) for i in range(63)])
    db.x("INSERT OR REPLACE INTO path_status(mint, first_ts, done_until) VALUES (?,?,?)", ("L" * 44, t0, now))
    eng.lab._tried.clear()
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='tp2'", (pid2,))
    check("boşlukta stop aşılmış olabilir (-%70) -> yine 'gap' iptal", r["done"] == 1 and r["ret"] is None and r["reason"] == "gap")


async def main():
    test_pure()
    await test_engine()
    test_completion()
    await test_gap_close()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
