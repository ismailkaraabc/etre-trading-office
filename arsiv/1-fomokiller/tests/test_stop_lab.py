"""11 Ekim gece: (a) laboratuvara kopya v7 kolu ('copy': canlı kopya kuralının birebir eşi), (b) stop yakınında hızlı
izleme (monitor.fast_*: değeri girişin %70'inin altındaki gerçek pozisyonlar her turda gerçek teklifle).
Çalıştırma: python tests/test_stop_lab.py   (proje kökünden)
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain, kopya  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402


def test_arm():
    print("1) Laboratuvar kopya kolu = canlı kopya kuralı")
    check("'copy' yöntemlerde ve trader satışını izleyenlerde", "copy" in brain.ARMS and "copy" in brain.TRADER_ARMS
          and "copy" in brain.ARM_TR)
    check("1,9x: bir şey yok", brain.arm_step("copy", {}, 1.9, 60) is None)
    st = {}
    check("2x: kalanın yarısı (kademe 1)", brain.arm_step("copy", st, 2.0, 60) == ("frac", 0.5, "ladder") and st["ladder"] == 1)
    check("2x'te ikinci kez satmaz", brain.arm_step("copy", st, 2.1, 70) is None)
    check("4x: kalanın yarısı (kademe 2)", brain.arm_step("copy", st, 4.1, 80) == ("frac", 0.5, "ladder") and st["ladder"] == 2)
    st = {}
    a = brain.arm_step("copy", st, 9.0, 60)
    check("tek seferde 9x: 3 kademe birleşir (kalanın %87,5'i)", a == ("frac", 0.875, "ladder") and st["ladder"] == 3)
    check("16x: hepsi", brain.arm_step("copy", {}, 17.0, 60) == ("all", "take_profit"))
    check("%50 düşüş: stop", brain.arm_step("copy", {"ladder": 2}, 0.5, 60) == ("all", "stop_loss"))
    check("24 sa tavanı (laboratuvar)", brain.arm_step("copy", {}, 1.0, 24 * 3600) == ("all", "max_hold_time"))
    check("trader %40 sattı: kalanın %40'ı", brain.arm_trader_sell("copy", {}, 0.4) == ("frac", 0.4, "partial"))
    check("trader hepsini sattı: hepsi", brain.arm_trader_sell("copy", {}, None) == ("all", "trader_sold")
          and brain.arm_trader_sell("copy", {}, 0.95) == ("all", "trader_sold"))
    # canlı kural (kopya.copy_step, varsayılan ayarlar) ile her fiyat / kademe durumunda aynı karar
    cfg, _, _, _ = setup()
    k = cfg.copy
    check("copy15 kolu: 1,5x'te 2/3, trader satışını izler", brain.arm_step("copy15", {}, 1.5, 60) == ("frac", 0.6667, "ladder")
          and "copy15" in brain.TRADER_ARMS and brain.arm_trader_sell("copy15", {}, None) == ("all", "trader_sold"))
    check("copy15s30: %30 düşüşte stop, 0,71'de değil, merdiven copy15 ile aynı",
          brain.arm_step("copy15s30", {}, 0.7, 60) == ("all", "stop_loss") and brain.arm_step("copy15s30", {}, 0.71, 60) is None
          and brain.arm_step("copy15s30", {}, 1.5, 60) == ("frac", 0.6667, "ladder") and "copy15s30" in brain.TRADER_ARMS
          and brain.Lab._crossed("copy15s30", {"ladder": 1}, 0.71, 1.2) and not brain.Lab._crossed("copy15", {"ladder": 1}, 0.71, 1.2))
    check("varsayılan canlı ayarlar = laboratuvar v8 sabitleri", [tuple(map(float, x)) for x in k.tp] == list(brain.COPY15_TP)
          and abs(1 - float(k.stop_pct) / 100 - brain.COPY_STOP) < 1e-12)
    same = True
    for done in range(4):
        for pm in (0.3, 0.5, 0.51, 0.9, 1.49, 1.5, 1.99, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 9.0, 11.9, 12.0, 15.9, 16.0, 30.0):
            live = kopya.copy_step(pm, done, k)
            st = {"ladder": done}
            lab = brain.arm_step("copy15", st, pm, 60)
            if live is None:
                same &= lab is None
            elif live[0] == "all":
                same &= lab == live
            else:
                same &= lab is not None and lab[0] == "frac" and abs(lab[1] - live[1]) < 1e-9 and st["ladder"] == live[2]
    check("her fiyat/kademe durumunda canlı kuralla aynı karar", same)
    st = {"ladder": 1}
    check("boşluk: mum stop'a ya da sonraki kademeye değdiyse geçersiz",
          brain.Lab._crossed("copy", dict(st), 0.51, 1.2) and brain.Lab._crossed("copy", dict(st), 0.9, 3.9)
          and not brain.Lab._crossed("copy", dict(st), 0.6, 3.5))


async def test_lab():
    print("2) Laboratuvar: kopya kolu açılır, trader satışını oranında izler")
    cfg, db, eng, tid = setup()
    pid = db.insert_position(book="lab", policy="lab", trader_id=tid, mint="L" * 44, symbol="L", opened_ts=time.time(),
                             entry_price_sol=0.0001, cost_sol=0.0525, tokens=500.0, last_mark_sol=0.05)
    eng.lab.open(pid)
    check("yeni laboratuvar pozisyonunda kopya kolu var", db.one("SELECT 1 FROM lab_arms WHERE pid=? AND arm='copy'", (pid,)))
    await eng.lab.on_trader_sell(db.position(pid), 0.4)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='copy'", (pid,))
    check("trader %40 sattı: kolun %40'ı satıldı, açık", abs(r["held"] - 0.6) < 1e-9 and r["realized"] > 0 and not r["done"])
    await eng.lab.on_trader_sell(db.position(pid), None)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='copy'", (pid,))
    check("trader hepsini sattı: kol kapandı (trader_sold)", r["done"] == 1 and r["reason"] == "trader_sold"
          and r["ret"] is not None)
    check("t10 kolu trader satışından etkilenmez", not db.one("SELECT done FROM lab_arms WHERE pid=? AND arm='t10'", (pid,))["done"])


async def test_fast():
    print("3) Stop yakını: hızlı izleme, gerçek teklif, Jupiter hakkı korunur")
    cfg, db, eng, tid = setup()

    cfg.update({"monitor": {"fast_max": 2}})
    fee = eng.fee()

    def pos(mint, mark, real=1, fail=0, realized=0.0):   # mark = fiyat katı x giriş değeri (0,05)
        return db.insert_position(book="live", policy=kopya.POLICY, trader_id=tid, mint=mint * 44, symbol=mint, real=real,
                                  opened_ts=time.time(), entry_price_sol=0.0001, cost_sol=0.0525, tokens=500.0,
                                  last_mark_sol=mark - fee, realized_sol=realized, last_quote_ts=time.time(),
                                  fail_count=fail)
    a = pos("A", 0.03)      # 0,60
    b = pos("B", 0.025)     # 0,50
    c = pos("C", 0.034)     # 0,68
    pos("D", 0.045)         # 0,90 - uzak
    pos("E", 0.02, real=0)  # SİM: hızlı izlenmez
    pos("F", 0.02, fail=3)  # teklif alınamıyor: her turda istek harcanmaz
    d = eng._danger(db.open_positions("live"))
    check("en kötü 2 gerçek pozisyon seçilir (SİM / teklifsiz hariç)", d == {a, b})
    db.x("DELETE FROM positions WHERE id<>?", (c,))
    h = pos("H", 0.0125 * 0.55, realized=0.055)   # 2x'te 3/4'ü satılmış (kasada > maliyet), kalan 0,55x
    check("ölçü fiyat katı: kâr alınmış pozisyonun kalanı çökerken de izlenir", eng._danger(db.open_positions("live")) == {c, h}
          or eng._danger(db.open_positions("live")) == {h, c})
    db.x("UPDATE positions SET tokens=125.0 WHERE id=?", (h,))
    check("(kalan token ile) yine izlenir", h in eng._danger(db.open_positions("live")))
    cfg.update({"monitor": {"fast_max": 1}})
    check("varsayılan fast_max 1: yalnız en kötüsü", eng._danger(db.open_positions("live")) == {h})
    db.x("DELETE FROM positions")
    a = pos("A", 0.03)
    cfg.update({"monitor": {"fast_max": 0}})
    check("fast_max 0 = kapalı", eng._danger(db.open_positions("live")) == set())
    cfg.update({"monitor": {"fast_max": 1}})
    eng.jup.mult["A" * 44] = 0.62 / 0.98   # stop'a yakın ama üstünde
    calls = {"n": 0}
    orig = eng.jup.prices_usd

    async def counted(ms, low=False):
        calls["n"] += 1
        return await orig(ms, low)
    eng.jup.prices_usd = counted
    s0 = eng.jup.sells
    await eng.check()
    check("tam tur: fiyat API'si + stop yakını gerçek teklifle (orta fiyat beklenmez)", calls["n"] == 1 and eng.jup.sells == s0 + 1
          and eng._fast)
    await eng.check()
    check("ara tur: fiyat API'si çağrılmaz, yalnız teklif", calls["n"] == 1 and eng.jup.sells == s0 + 2)
    check("açık kaldı (stop'un üstünde)", db.position(a)["status"] == "open")
    db.update(a, last_mark_sol=0.045 - fee)
    eng._last_full = 0
    await eng.check()
    check("toparlandı: hızlı izleme kapanır", not eng._fast)
    db.update(a, real=0, last_mark_sol=0.03 - fee)
    eng.jup.mult["A" * 44] = 0.45 / 0.98
    await eng.check()
    check("SİM pozisyon normal turda stop'la kapanır (davranış değişmedi)", db.position(a)["exit_reason"] == "stop_loss")
    check("açık pozisyon yok: hızlı izleme kapalı", (await eng.check()) is None and not eng._fast)


async def test_reentry():
    print("4) Tekrar giriş beklemesi: az önce çıktığımız token'a başka trader'la girilmez")
    from test_brain import sig
    cfg, db, eng, tid = setup()
    tid2 = db.add_trader("t2", "V" * 44)
    for t in (tid, tid2):
        db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason, anchor) VALUES (?,?,?,?,?)",
                      (t, kopya.ONAYLI, time.time(), "test", time.time()))
    db.db.commit()
    m1, m2, m3 = "K" * 44, "M" * 44, "N" * 44
    db.insert_position(book="live", policy=kopya.POLICY, trader_id=tid, mint=m1, symbol="K", status="closed",
                       opened_ts=time.time() - 900, closed_ts=time.time() - 600, entry_price_sol=0.0001, cost_sol=0.05,
                       tokens=500.0)
    s, sid = sig(db, tid2, 1500, mint=m1)
    await eng._copy_buy(db.trader(tid2), s, sid)
    check("canlı defterde 10 dk önce kapandı → girilmez (reentry)",
          db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))["brain_reason"] == "reentry")
    lp = db.insert_position(book="lab", policy="lab", trader_id=tid, mint=m2, symbol="M", opened_ts=time.time() - 900,
                            entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0)
    db.db.execute("INSERT INTO lab_arms(pid, arm, st, held, realized, done, ret, exit_ts, reason) "
                  "VALUES (?,?,?,?,?,?,?,?,?)", (lp, "runner", "{}", 0, 0.02, 1, -0.6, time.time() - 300, "stop_loss"))
    db.db.commit()
    s, sid = sig(db, tid2, 1500, mint=m2)
    await eng._copy_buy(db.trader(tid2), s, sid)
    check("laboratuvar runner kolu 5 dk önce çıktı → girilmez",
          db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))["brain_reason"] == "reentry")
    lp3 = db.insert_position(book="lab", policy="lab", trader_id=tid, mint=m3, symbol="N", opened_ts=time.time() - 9000,
                             entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0)
    db.db.execute("INSERT INTO lab_arms(pid, arm, st, held, realized, done, ret, exit_ts, reason) "
                  "VALUES (?,?,?,?,?,?,?,?,?)", (lp3, "runner", "{}", 0, 0.02, 1, -0.6, time.time() - 2400, "stop_loss"))
    db.db.execute("INSERT INTO lab_arms(pid, arm, st, held, realized, done, ret, exit_ts, reason) "
                  "VALUES (?,?,?,?,?,?,?,?,?)", (lp3, "t10", "{}", 0, 0.02, 1, -0.6, time.time() - 60, "max_hold_time"))
    db.db.commit()
    s, sid = sig(db, tid2, 1500, mint=m3)
    ok = await eng._copy_buy(db.trader(tid2), s, sid)
    check("40 dk önceki çıkış / süre kolu (t10) engellemez → girildi",
          ok and db.one("SELECT 1 FROM positions WHERE book='live' AND mint=? AND status='open'", (m3,)))
    cfg.update({"copy": {"reentry_cooldown_min": 0}})
    check("0 = kapalı", not (float(cfg.copy.reentry_cooldown_min) > 0))
    check("panel etiketi var", "tekrar giriş" in __import__("fomokiller.engine", fromlist=["label"]).label("reentry"))


async def main():
    test_arm()
    await test_lab()
    await test_fast()
    await test_reentry()
    print(f"\n{len(OK)} geçti, {len(FAIL)} başarısız")
    if FAIL:
        print("BAŞARISIZ:", *FAIL, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
