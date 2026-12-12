"""13 Ekim gece: fikir kolları (cl*) - yalnız laboratuvar ölçümü; gerçek paraya hiçbir yoldan girmez.
Çalıştırma: python tests/test_idea_arms.py   (proje kökünden)
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig  # noqa: E402

H = 3600.0


def test_rules():
    print("1) Fikir kolu kuralları")
    check("8 fikir kolu ARMS'ta, hepsi LAB_ONLY ve trader satışını izliyor",
          all(a in brain.ARMS and a in brain.LAB_ONLY and a in brain.TRADER_ARMS and a in brain.ARM_TR for a in brain.CL_ARMS))
    check("eski kollar LAB_ONLY değil", not ({"copy15s30", "t10", "follow"} & brain.LAB_ONLY))
    st = {"v": 1.0}
    check("cl: 1,5x merdiven copy15s30 ile aynı", brain.arm_step("cl", st, 1.5, 60) == ("frac", 0.6667, "ladder"))
    check("cl: %30 stop", brain.arm_step("cl", {"v": 0.7}, 0.7, 60) == ("all", "stop_loss")
          and brain.arm_step("cl", {"v": 0.71}, 0.71, 60) is None)
    check("cl: 6 sa'te değer +%10 -> age_tp, +%9 tutulur", brain.arm_step("cl", {"v": 1.10}, 1.1, 6.1 * H) == ("all", "age_tp")
          and brain.arm_step("cl", {"v": 1.09}, 1.09, 6.1 * H) is None)
    check("cl: 1 sa'te -%20 -> age_sl, 50 dk'da tutulur", brain.arm_step("cl", {"v": 0.8}, 0.8, 1.1 * H) == ("all", "age_sl")
          and brain.arm_step("cl", {"v": 0.75}, 0.75, 0.83 * H) is None)
    check("cl: 4 sa'te -%5 -> age_sl", brain.arm_step("cl", {"v": 0.95}, 0.95, 4.1 * H) == ("all", "age_sl"))
    check("cl: 24 sa tavanı", brain.arm_step("cl", {"v": 1.0}, 1.0, 24 * H) == ("all", "max_hold_time"))
    st = {"v": 1.25}
    brain.arm_step("cl_be", st, 1.25, 60)
    check("cl_be: +%20 gördükten sonra değer 1,0 -> breakeven", brain.arm_step("cl_be", dict(st, v=1.0), 1.0, 120) == ("all", "breakeven"))
    check("cl_be: +%20 görülmeden 1,0 -> tutulur", brain.arm_step("cl_be", {"v": 1.0}, 1.0, 120) is None)
    check("cl (eşi): aynı durumda breakeven yok", brain.arm_step("cl", dict(st, v=1.0), 1.0, 120) is None)
    check("cl_nl: 15 dk'da zirve +%4 -> no_lift; 14 dk'da tutulur", brain.arm_step("cl_nl", {"v": 1.0, "pv": 1.04}, 1.0, 900) == ("all", "no_lift")
          and brain.arm_step("cl_nl", {"v": 1.0, "pv": 1.04}, 1.0, 840) is None)
    check("cl_nl: zirve +%6 gördüyse tutulur", brain.arm_step("cl_nl", {"v": 1.0, "pv": 1.06}, 1.0, 900) is None)
    # onaylı giriş
    check("cl_conf: 3 dk'dan önce bekler (çıkış da yok)", brain.arm_step("cl_conf", {"tr": 1.0}, 0.5, 100) is None)
    st = {"tr": 1.0}
    check("cl_conf: 3. dk fiyat trader altında -> girmez (skip)", brain.arm_step("cl_conf", st, 0.95, 190) == ("skip", "conf_skip"))
    st = {"tr": 1.0}
    check("cl_conf: 3. dk fiyat trader üstünde -> girer (e = orta x 1,02)", brain.arm_step("cl_conf", st, 1.089, 190) is None
          and abs(st["e"] - 1.1 * 1.02) < 1e-6 and st["u"] == 1.0)
    check("cl_conf: girişten sonra fiyat katı kendi girişine göre (1,5x kademe)",
          brain.arm_step("cl_conf", dict(st, v=1.5), st["e"] * 1.5, 400) == ("frac", 0.6667, "ladder"))
    check("cl_conf: 5 dk geçtiyse geç (skip late)", brain.arm_step("cl_conf", {"tr": 1.0}, 1.2, 320) == ("skip", "late"))
    st = {"tr": 1.0}
    check("cl_conf: trader girmeden çıktı -> tx, sonra girmez", brain.arm_trader_sell("cl_conf", st, None) is None and st.get("tx")
          and brain.arm_step("cl_conf", st, 1.2, 190) == ("skip", "conf_skip"))
    # bölünmüş giriş
    st = {"tr": 0.9}
    check("cl_split: başlangıç yarım (u 0,5)", brain.arm_step("cl_split", st, 0.95, 60) is None and st["u"] == 0.5 and not st.get("f"))
    st2 = dict(st)
    check("cl_split: trader fiyatının %2 altı -> ikinci yarı trader fiyatından", brain.arm_step("cl_split", st2, 0.87, 120) is None
          and st2["f"] == 1 and st2["u"] == 1.0 and abs(st2["e"] - 1 / (0.5 + 0.5 / 0.9)) < 1e-6)
    st3 = dict(st)
    check("cl_split: 10 dk sonra dolmaz", brain.arm_step("cl_split", st3, 0.87, 700) is None and not st3.get("f"))
    st4 = {"tr": 1.05}
    check("cl_split: trader fiyatı girişin üstündeyse dolmaz", brain.arm_step("cl_split", st4, 0.8, 60) is None and not st4.get("f"))


async def test_lab():
    print("2) Laboratuvar: değer hesabı, onaylı/bölünmüş giriş muhasebesi, başka trader satışı")
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="C" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    lab = eng.lab
    check("fikir kolları açıldı (14 Ekim: + cl2 canlı v2 eşi)", db.one("SELECT COUNT(*) c FROM lab_arms WHERE pid=? AND arm LIKE 'cl%'", (pid,))["c"] == 9)
    p = db.position(pid)
    tr = p["trader_price_usd"] / (p["entry_price_sol"] * p["sol_usd_open"])
    db.x("UPDATE positions SET opened_ts=? WHERE id=?", (time.time() - 200, pid))
    eng.jup.mult["C" * 44] = 1.2 * tr / 0.99 * 0.99 + 0.0   # orta fiyat trader fiyatının %20 üstü
    await lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    stc = json.loads(arms["cl_conf"]["st"])
    check("cl_conf girdi (e, u kayıtlı), açık", arms["cl_conf"]["done"] == 0 and stc.get("e") and stc.get("u") == 1.0)
    stl = json.loads(arms["cl"]["st"])
    check("cl: değer (v) ve trader oranı (tr) yazıldı", stl.get("v") is not None and stl.get("tr") is not None)
    # trader tamamen sattı -> cl_conf kendi girişine göre getiri: fiyat aynı kaldı -> ~ -(%2 giriş + %2 satış farkı + ücret)
    await lab.on_trader_sell(db.position(pid), None)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    r_conf, r_cl = arms["cl_conf"]["ret"], arms["cl"]["ret"]
    check("trader sattı: cl ve cl_conf kapandı", arms["cl"]["done"] == 1 and arms["cl_conf"]["done"] == 1)
    check("cl_conf getirisi kendi girişine göre (cl'den ~%18 daha kötü değil, ~ -%5..0)", -0.08 < r_conf < 0.0 and r_cl > 0.1)

    # onaylı giriş şartı tutmadı -> sonuç yok (NULL), ortalamayı seyreltmez
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="D" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    p = db.position(pid)
    tr = p["trader_price_usd"] / (p["entry_price_sol"] * p["sol_usd_open"])
    db.x("UPDATE positions SET opened_ts=? WHERE id=?", (time.time() - 200, pid))
    eng.jup.mult["D" * 44] = 0.9 * tr
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='cl_conf'", (pid,))
    check("cl_conf: şart tutmadı -> done, ret NULL, conf_skip", r["done"] == 1 and r["ret"] is None and r["reason"] == "conf_skip")

    # bölünmüş giriş: trader fiyatı girişin %10 altı, fiyat oraya inince ikinci yarı -> ortalama maliyet düşer
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="E" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    p = db.position(pid)
    db.x("UPDATE positions SET trader_price_usd=?, opened_ts=? WHERE id=?",
         (0.9 * p["entry_price_sol"] * p["sol_usd_open"], time.time() - 120, pid))
    eng.jup.mult["E" * 44] = 0.85
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    st = json.loads(db.one("SELECT st FROM lab_arms WHERE pid=? AND arm='cl_split'", (pid,))["st"])
    check("cl_split: ikinci yarı doldu", st.get("f") == 1 and st.get("u") == 1.0 and st["e"] < 1.0)
    eng.jup.mult["E" * 44] = 1.0
    await eng.lab.on_trader_sell(db.position(pid), None)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("cl_split ortalaması ucuz -> fiyat girişe dönünce cl'den iyi", arms["cl_split"]["ret"] > arms["cl"]["ret"] + 0.03)

    # başka trader satışı (3-5)
    cfg, db, eng, tid = setup()
    tid2 = db.add_trader("t2", "V" * 44)
    s, sid = sig(db, tid, 1500, mint="F" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    s2, sid2 = sig(db, tid2, 800, mint="F" * 44, side="sell", frac=0.3)
    await eng._sell(db.trader(tid2), s2, sid2)
    await asyncio.sleep(0.05)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='cl_ot'", (pid,))
    check("başka trader %30 sattı: cl_ot açık", r["done"] == 0)
    s3, sid3 = sig(db, tid2, 800, mint="F" * 44, side="sell", frac=None)
    await eng._sell(db.trader(tid2), s3, sid3)
    await asyncio.sleep(0.05)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("başka trader hepsini sattı: cl_ot kapandı (other_sold), diğerleri açık",
          arms["cl_ot"]["done"] == 1 and arms["cl_ot"]["reason"] == "other_sold" and arms["cl"]["done"] == 0
          and arms["copy15s30"]["done"] == 0)

    # öğrenme / keşif / kanıt fikir kollarını görmez
    db.x("UPDATE lab_arms SET done=1, ret=0.5 WHERE arm LIKE 'cl%'")
    db.set_meta("brain_since", time.time() - 86400)
    rows = brain.Brain(db).rows()
    check("Brain.rows fikir kollarını içermez (eski kollar var)", rows and not any(r["arm"] in brain.LAB_ONLY for r in rows)
          if db.one("SELECT COUNT(*) c FROM lab_arms WHERE done=1 AND ret IS NOT NULL AND arm NOT LIKE 'cl%'")["c"]
          else not any(r["arm"] in brain.LAB_ONLY for r in rows))
    check("Brain.completion fikir kollarını içermez", not (set(brain.Brain(db).completion()) & brain.LAB_ONLY))
    model = {"explore": {"pool": {a: {"n": 100, "mean": 0.5, "sd": 0.1} for a in brain.CL_ARMS}, "cell": {}, "compl": {}}}
    check("keşif fikir kolunu seçmez (havuzda tek onlar olsa da)", brain.explore(model, 1500, 180, tid)[0] is None)


async def test_flow():
    print("3) Veri toplama: akış (3-3 / 3-4 kolları) ve trader bakiyesi (1-4)")
    from fomokiller import fikir
    check("cl_sp: satış baskısı -> çık", brain.arm_step("cl_sp", {"v": 1.0, "sp": 1}, 1.0, 60) == ("all", "sell_pressure")
          and brain.arm_step("cl_sp", {"v": 1.0, "sp": 0}, 1.0, 60) is None)
    check("cl_lq: likidite %80 -> çık, %81 tutulur", brain.arm_step("cl_lq", {"v": 1.0, "lqr": 0.8}, 1.0, 60) == ("all", "liq_drop")
          and brain.arm_step("cl_lq", {"v": 1.0, "lqr": 0.81}, 1.0, 60) is None)
    check("cl (eşi) akışa tepki vermez", brain.arm_step("cl", {"v": 1.0, "sp": 1, "lqr": 0.5}, 1.0, 60) is None)
    cfg, db, eng, tid = setup()
    fw = fikir.FlowWatch(db)
    s, sid = sig(db, tid, 1500, mint="Q" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    t0 = db.position(pid)["opened_ts"]

    class R:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    class C:
        def __init__(self):
            self.urls = []

        async def get(self, url):
            self.urls.append(url)
            return R([{"baseToken": {"address": "Q" * 44}, "liquidity": {"usd": 50000}, "txns": {"m5": {"buys": 3, "sells": 4}}, "priceUsd": "0.01"},
                      {"baseToken": {"address": "Q" * 44}, "liquidity": {"usd": 900}, "txns": {"m5": {"buys": 0, "sells": 99}}, "priceUsd": "0.02"}])
    fw.client = C()
    await fw.once()
    rows = db.q("SELECT * FROM lab_flow WHERE mint=?", ("Q" * 44,))
    check("akış: en likit havuz kaydedildi", len(rows) == 1 and rows[0]["liq"] == 50000 and rows[0]["s5"] == 4)
    check("akış: yalnız açık lab token'ları soruldu", fw.client.urls and "Q" * 44 in fw.client.urls[0])
    fs = fikir.flow_state(db, "Q" * 44, t0)
    check("akış durumu: baskı yok, likidite oranı 1", fs.get("sp") == 0 and fs.get("lqr") == 1.0)
    db.x("INSERT INTO lab_flow(mint, ts, liq, b5, s5, px) VALUES (?,?,?,?,?,?)", ("Q" * 44, time.time() + 1, 39000, 4, 12, 0.009))
    fs = fikir.flow_state(db, "Q" * 44, t0)
    check("akış durumu: 12 satış / 4 alım = baskı, likidite 0,78", fs.get("sp") == 1 and abs(fs["lqr"] - 0.78) < 1e-6)
    db.x("UPDATE positions SET opened_ts=? WHERE id=?", (time.time() - 60, pid))
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("lab: cl_sp ve cl_lq akışla kapandı, cl açık", arms["cl_sp"]["reason"] == "sell_pressure"
          and arms["cl_lq"]["reason"] == "liq_drop" and arms["cl"]["done"] == 0)
    check("eski akış kaydı (taze değil) okunmaz", fikir.flow_state(db, "Q" * 44, t0, now=time.time() + 600) == {})

    class Rpc:
        async def call(self, method, params, tries=4, bg=None):
            if method == "getBalance":
                return {"value": 2_500_000_000}
            return {"value": [{"account": {"data": {"parsed": {"info": {"tokenAmount": {"uiAmount": 120.5}}}}}}]}
    await fikir.log_balance(Rpc(), db, pid, "W" * 44)
    b = db.one("SELECT * FROM trader_bal WHERE pid=?", (pid,))
    check("trader bakiyesi: 2,5 SOL + 120,5 USDC", b and abs(b["sol"] - 2.5) < 1e-9 and abs(b["usdc"] - 120.5) < 1e-9)

    class Bad:
        async def call(self, *a, **k):
            raise Exception("rpc yok")
    await fikir.log_balance(Bad(), db, pid + 99, "W" * 44)
    check("RPC hatası: kayıt yok, hata yükselmez", not db.one("SELECT 1 FROM trader_bal WHERE pid=?", (pid + 99,)))
    txt = fikir.report(str(db.path) if hasattr(db, "path") else "")
    check("rapor çalışır (veri yokken)", "FİKİR LABORATUVARI" in txt and "KOLLAR" in txt)


if __name__ == "__main__":
    test_rules()
    asyncio.run(test_lab())
    asyncio.run(test_flow())
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)
