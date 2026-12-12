"""Otomatik kadro + trader yaşam döngüsü (11 Ekim): karma çıkış (hybrid), kanıt penceresi, kill switch (askı ve
yeniden kanıt), kaynak karnesi, değiş-tokuş, kanıtlı trader koruması, öncü cüzdan taraması, Birdeye ayrıştırma.
Ağ yok, para yok. Çalıştırma: python tests/test_lifecycle.py   (proje kökünden, PYTHONIOENCODING=utf-8)
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain, scout  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402
from test_scout_v5 import env, trader, lab  # noqa: E402

DAY = 86400


def test_hybrid():
    print("1) Karma çıkış (hybrid)")
    check("stop %35", brain.arm_step("hybrid", {}, 0.64, 60) == ("all", "stop_loss"))
    check("20 dk'da hedef gelmezse çık", brain.arm_step("hybrid", {}, 1.1, 1199) is None
          and brain.arm_step("hybrid", {}, 1.1, 1200) == ("all", "max_hold_time"))
    st = {}
    a = brain.arm_step("hybrid", st, 1.6, 300)
    check("1,5x'te ana para (1/p) çıkar", a[0] == "frac" and abs(a[1] - 1 / 1.6) < 1e-9 and a[2] == "initial"
          and st["principal"] == 1)
    check("ana paradan sonra 20 dk kuralı yok", brain.arm_step("hybrid", st, 1.6, 3000) is None)
    brain.arm_step("hybrid", st, 3.0, 3100)
    check("zirveden %30 düşünce kalan satılır", brain.arm_step("hybrid", st, 2.09, 3200) == ("all", "trailing_stop"))
    check("en çok 6 sa", brain.arm_step("hybrid", {"principal": 1, "peak": 2.0}, 1.9, 6 * 3600) == ("all", "max_hold_time"))
    st = {}
    check("trader %30 sattı: tutulur", brain.arm_trader_sell("hybrid", st, 0.3) is None and st["pend"] == 0.3)
    check("birikim %50'yi geçince kalanla çık", brain.arm_trader_sell("hybrid", st, 0.3) == ("all", "trader_sold"))
    check("trader tamamını sattı → çık", brain.arm_trader_sell("hybrid", {}, None) == ("all", "trader_sold"))
    check("tutma sonu: ana paradan önce 20 dk, sonra 6 sa",
          brain.hold_end("hybrid", {}) == 1200 and brain.hold_end("hybrid", {"principal": 1}) == 6 * 3600
          and brain.hold_end("tp2", {}) == 3600)
    check("boşluk: eşiğe değmemiş mum = devam", not brain.Lab._crossed("hybrid", {}, 0.8, 1.3))
    check("boşluk: 1,5x ya da stop görülmüş olabilir = geçersiz", brain.Lab._crossed("hybrid", {}, 0.8, 1.48)
          and brain.Lab._crossed("hybrid", {}, 0.66, 1.0))
    check("trader satışına tepki veren yöntemler", "hybrid" in brain.TRADER_ARMS and "hybrid" in brain.ARMS)


def rows(arm, rets, tid=1, t0=0.0):
    return [{"arm": arm, "ret": r, "mint": f"m{i}", "ts": t0 + i, "trader_id": tid} for i, r in enumerate(rets)]


def test_window():
    print("2) Kanıt penceresi + askı filtresi")
    rules = (8, 6, False)
    good_then_bad = rows("t10", [0.3] * 30 + [-0.1] * 30)
    check("tüm geçmiş: kanıtlı olurdu", brain.proof_of(good_then_bad, rules, window=0) is not None)
    check("son 30 sonuç: bozulan trader kanıtını kaybeder", brain.proof_of(good_then_bad, rules, window=30) is None)
    t = brain.proof_table(rows("t10", [0.2] * 10, tid=5, t0=100), rules, None, {5: 105.0})
    check("askıdaki trader: askıdan önceki sonuçlar sayılmaz (4 < 8)", 5 not in t)
    t = brain.proof_table(rows("t10", [0.2] * 10, tid=5, t0=100), rules, None, {5: 50.0})
    check("askıdan sonra yeterli yeni sonuç → yeniden kanıtlı", 5 in t)


def test_kill():
    print("3) Kill switch kuralı")
    r = brain.kill_rules(None)
    check("varsayılan: 5 işlem / -%10 / 2 pozisyon", r == (5, -0.10, 2.0))
    check("4 işlem ort -%30 (toplam -1,2 poz.) → henüz askı yok", brain.kill_verdict([-0.3] * 4, [-0.03] * 4, r) is None)
    check("5 işlem ort -%12 → askı", "ortalama" in (brain.kill_verdict([-0.12] * 5, [-0.012] * 5, r) or ""))
    check("3 işlemde toplam -2,1 pozisyon → askı", "pozisyon" in (brain.kill_verdict([-0.7] * 3, [-0.07] * 3, r) or ""))
    check("büyük kazanç kayıpları örter → askı yok (üst üste zarar kuralı yok)",
          brain.kill_verdict([-0.3, -0.3, -0.3, -0.3, 1.5], [-0.03] * 4 + [0.15], r) is None)


def real_pos(db, tid, ret, ts):
    return db.insert_position(book="live", policy="prv:t10", trader_id=tid, mint=f"R{ts}", symbol="R", opened_ts=ts,
                              status="closed", real=1, cost_sol=0.1, pnl_sol=0.1 * ret)


def test_lifecycle_db():
    print("4) Yaşam döngüsü (veritabanı)")
    cfg, db, eng, tid = setup()
    b = eng.brain
    now = time.time()
    p = {"arm": "t10", "n": 10, "mints": 10, "mean": 0.1, "ex_top": 0.05, "a": 0.1, "b": 0.1, "win": 0.5}
    b.model = {"proof": {tid: dict(p)}}
    ev = b.lifecycle(now)
    check("ilk kanıt → terfi olayı", len(ev) == 1 and ev[0]["new"] == "proven" and b.life()[tid]["state"] == "proven")
    check("aynı durum tekrar olay üretmez", b.lifecycle(now + 1) == [])
    for i in range(2):
        real_pos(db, tid, -0.3, now + 10 + i)
    b.model = {"proof": {}}
    check("kanıt 1-2 yenilemede düşerse durum yazılmaz (gidip gelme)", b.lifecycle(now + 12) == [] and b.lifecycle(now + 13) == []
          and b.life()[tid]["state"] == "proven")
    check("3. yenilemede de yoksa → gözlem", b.lifecycle(now + 14)[0]["new"] == "none")
    b.model = {"proof": {tid: dict(p)}}
    ev = b.lifecycle(now + 15)
    check("gözlemden geri dönüş: sessiz olay, sayaç sıfırlanmaz", ev and ev[0]["quiet"] and b.life()[tid]["anchor"] == now)
    for i in range(3):
        real_pos(db, tid, -0.3, now + 16 + i)
    ev = b.lifecycle(now + 20)
    check("gidip gelmeden önceki zararlar da sayılır: 5 işlem -%30 → ASKI", ev and ev[0]["new"] == "suspended"
          and b.life()[tid]["state"] == "suspended")
    check("askıdaki trader kanıt tablosundan hemen çıkar → engine 'unproven'", b.proof(tid) is None)
    txt = brain.life_events_text(ev, {tid: "<kötü>"})
    check("Telegram metni kaçışlı", "&lt;kötü&gt;" in txt and "ASKIYA" in txt)
    b.model = {"proof": {tid: dict(p)}}       # askıdan sonra yeni sonuçlarla yeniden kanıtladı
    ev = b.lifecycle(now + 30)
    check("yeniden kanıt → tekrar kanıtlı (sesli), sayaç sıfırlanır", ev and ev[0]["old"] == "suspended"
          and ev[0]["new"] == "proven" and not ev[0]["quiet"] and b.life()[tid]["anchor"] == now + 30)
    check("eski gerçek zararlar yeni dönemde sayılmaz", b.lifecycle(now + 40) == [])
    b.model = {"proof": {}}
    b.lifecycle(now + 48), b.lifecycle(now + 49)
    ev = b.lifecycle(now + 50)
    check("laboratuvar kanıtı düşünce → gözlem", ev and ev[0]["new"] == "none")
    check("yaşam özeti metni", "kanıtlı" in brain.life_summary(b.life(), {tid: "x"}))
    # refresh askı filtresi gerçek veritabanından okur
    db.x("INSERT OR REPLACE INTO trader_life(trader_id, state, since, reason) VALUES (?,?,?,?)", (tid, "suspended", now, "x"))
    db.set_meta("brain_since", now - DAY)
    for i in range(10):
        pid = db.insert_position(book="lab", policy="lab", trader_id=tid, mint=f"Q{i}", symbol="Q", opened_ts=now - 3600 + i,
                                 cost_sol=0.1, tokens=1.0, entry_price_sol=0.1)
        db.x("INSERT INTO lab_arms(pid, arm, done, ret) VALUES (?,?,1,?)", (pid, "t10", 0.3))
    m = b.refresh()
    check("refresh: askı anından önceki laboratuvar sonuçları kanıt saymaz", tid not in m["proof"])


def test_scout():
    print("5) Kadro: koruma, değiş-tokuş, kaynak karnesi")
    cfg, db = env()
    now = time.time()
    db.db.executescript(brain.LIFE_SCHEMA)
    good = trader(db, "kanitli", source="oto-ortak")
    bad = trader(db, "kotu", source="oto-7d")
    worse = trader(db, "dahakotu", source="oto-öncü")
    new = trader(db, "yeni", age_days=1, source="oto-öncü")
    for i in range(16):
        lab(db, good, now - i * 3600, {"t10": -0.4})
        lab(db, bad, now - i * 3600, {"t10": -0.2})
        lab(db, worse, now - i * 3600, {"t10": -0.5})
        lab(db, new, now - i * 3600, {"t10": -0.9})
    db.x("INSERT INTO trader_life(trader_id, state, since) VALUES (?,?,?)", (good, "proven", now))
    rem = {c["id"] for c in scout.removal_candidates(db, cfg)}
    check("kanıtlı trader zayıf karneyle bile çıkarılmaz", good not in rem and bad in rem)
    sw = scout.swap_out(db, cfg, 2)
    check("değiş-tokuş: en kötü önce, kanıtlı ve yeni (korumalı) hariç",
          [c["id"] for c in sw] == [worse, bad] and all(c["code"] == "swap" for c in sw))
    check("kaynak grupları", scout.source_group("oto-ortak") == "FOMO ortak" and scout.source_group("oto-30d") == "FOMO liderlik"
          and scout.source_group("oto-öncü") == "öncü (zincir)" and scout.source_group("panel") == "elle / liste")
    st = scout.source_stats(db, scout.brain_board(db, cfg), {good: {"state": "proven"}})
    check("kaynak karnesi: sayı + kanıtlı + laboratuvar ort", st["FOMO ortak"]["proven"] == 1
          and st["öncü (zincir)"]["n"] == 2 and st["FOMO liderlik"]["mean"] is not None)


class FakeRpc:
    def __init__(self, sigs, txs):
        self.sigs, self.txs, self.calls = sigs, txs, 0

    async def call(self, method, params, **kw):
        self.calls += 1
        if method == "getSignaturesForAddress":
            return self.sigs
        return self.txs.get(params[0])


def swap_tx(wallet, mint, sol_spent, ts):
    return {"blockTime": ts, "meta": {"err": None, "preBalances": [int(10e9)], "postBalances": [int(10e9 - sol_spent * 1e9)],
                                      "preTokenBalances": [], "postTokenBalances": [
                                          {"owner": wallet, "mint": mint, "uiTokenAmount": {"uiAmountString": "1000"}}]},
            "transaction": {"message": {"accountKeys": [{"pubkey": wallet, "signer": True}]}}}


async def test_leaders():
    print("6) Öncü cüzdanlar (zincir, sahte RPC)")
    cfg, db = env()
    now = time.time()
    t = trader(db, "bizim")
    mints = ["A" * 44, "B" * 44]
    for m in mints:
        db.claim_signal({"uid": f"sol:SIG{m[0]}:{m}", "ts": now - 3600, "side": "buy", "mint": m, "usd": 500,
                         "source": "chain-ws"}, t)
        db.insert_position(book="lab", policy="lab", trader_id=t, mint=m, symbol=m[0], opened_ts=now - 3600,
                           cost_sol=0.1, tokens=1.0, entry_price_sol=0.1, max_ratio=3.0)
    toks = scout.leader_tokens(db, cfg)
    check("kazanan token + bizim ilk alım imzası", len(toks) == 2 and toks[0]["sig"] in ("SIGA", "SIGB"))
    L1, L2 = "L" * 44, "K" * 44
    sigs = [{"signature": "x1", "blockTime": now - 3700}, {"signature": "x2", "blockTime": now - 3800},
            {"signature": "old", "blockTime": now - 9000}]
    rpcs = {}
    for m in mints:
        rpcs[m] = {"x1": swap_tx(L1, m, 2.0, now - 3700), "x2": swap_tx(L2, m, 0.1, now - 3800)}

    class R(FakeRpc):
        async def call(self, method, params, **kw):
            self.calls += 1
            if method == "getSignaturesForAddress":
                self.cur = params[0]
                return sigs
            return rpcs[self.cur].get(params[0])

    async def sol_usd():
        return 150.0
    sc = scout.Scout(cfg, db, None, None, None, None, lambda: None, lambda: None, rpc=R([], {}), sol_usd_fn=sol_usd)
    rep = {}
    out = await sc._leader_candidates(rep, set(), dry=False)
    check("pencere dışı işlem okunmaz", rep["leader_tx"] == 4)
    check("$100 altı alım öncü sayılmaz ($15)", rep["leader_hits"] == 2)
    check("2 kazananda öncü olan cüzdan aday", [c["wallet"] for c in out] == [L1] and out[0]["hits"] == 2
          and abs(out[0]["lead"] - 100) < 1)
    check("taranan token tekrar taranmaz", scout.leader_tokens(db, cfg) == [])
    db.x("DELETE FROM leader_hits")
    db.set_meta("scout_leader_tokens", "{}")
    sigs[:] = [{"signature": "x1", "blockTime": now - 3605}]
    rpcs[mints[0]]["x1"] = rpcs[mints[1]]["x1"] = swap_tx(L1, mints[0], 2.0, now - 3605)
    rpcs[mints[1]]["x1"] = swap_tx(L1, mints[1], 2.0, now - 3605)
    rep = {}
    await sc._leader_candidates(rep, set(), dry=False)
    check("trader'ımızla aynı anda (5 sn) alan = kopya bot, öncü sayılmaz", rep["leader_hits"] == 0)
    check("Birdeye: bot / sniper etiketliler elenir",
          [x["wallet"] for x in scout.birdeye_items({"data": {"items": [
              {"owner": "w1", "tags": []}, {"owner": "w2", "tags": ["sniper-bot"]}, {"address": "w3"}]}})] == ["w1", "w3"])
    check("Birdeye anahtarı yoksa sorgu yok", await sc._birdeye_candidates({}, set(), False) == [])


async def test_engine_hybrid():
    print("7) Canlı defterde karma çıkış (aynı arm_step)")
    cfg, db, eng, tid = setup()
    pid = db.insert_position(book="live", policy="prv:hybrid", trader_id=tid, mint="H" * 44, symbol="H",
                             opened_ts=time.time() - 300, cost_sol=0.1, tokens=1.0, entry_price_sol=0.1, arm_state="{}")
    p = db.position(pid)
    check("1,5x'te 'initial' (ana para satışı)", eng._trigger(p, 1.6, 0.16, time.time()) == ("initial", None))
    db.update(pid, initial_taken=1, arm_state=json.dumps({"peak": 3.0}))
    check("ana paradan sonra zirveden %30 → kalan satılır",
          eng._trigger(db.position(pid), 2.0, 0.2, time.time()) == ("trailing_stop", None))


async def main():
    test_hybrid()
    test_window()
    test_kill()
    test_lifecycle_db()
    test_scout()
    await test_leaders()
    await test_engine_hybrid()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
