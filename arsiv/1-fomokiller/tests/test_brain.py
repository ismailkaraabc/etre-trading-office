"""Strateji v5 (beyin): yöntem kuralları, öğrenme şartları (şans / aykırı değer koruması), laboratuvar sanal satışları,
canlı defter girişi ve çıkışı aynı yöntem fonksiyonuyla, temiz başlangıç (veri silinmez). Ağ yok, para yok.
Çalıştırma: python tests/test_brain.py   (proje kökünden)
"""
import asyncio
import json
import random
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller import brain, strategy  # noqa: E402
from fomokiller.app import Core  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.engine import Engine  # noqa: E402
from fomokiller.ledger import Ledger  # noqa: E402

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
    """Fiyat = 0.0001 SOL x mult (mint bazında), SOL = $100. sell teklifi orta fiyatın %2 altı."""
    def __init__(self):
        self.mult = {}
        self.sells = 0
        self.fail_sell = False

    async def sol_usd(self):
        return 100.0

    async def buy(self, mint, size, low=False):
        return size / 0.0001, {"priceImpactPct": "0.001"}

    async def sell(self, mint, tokens, low=False):
        if self.fail_sell:
            raise Exception("istek sınırı")
        self.sells += 1
        return tokens * 0.0001 * self.mult.get(mint, 1.0) * 0.98, {}

    async def prices_usd(self, mints, low=False):
        if getattr(self, "api_down", False):
            return {}
        out = {m: 0.0001 * self.mult.get(m, 1.0) * 100 for m in mints if self.mult.get(m, 1.0) > 0}
        out["So11111111111111111111111111111111111111112"] = 100.0
        return out


class Mints:
    async def get(self, mint):
        return {"freeze": False, "transfer_fee_bps": 0, "decimals": 6}


def setup():
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "s.json")
    cfg.update({"notify": {"fun": False}, "trade": {"extra_latency_sec": 0, "zone_wait_sec": 0.05},
                "mirror": {"enabled": False}})
    db = DB(d / "t.db")
    eng = Engine(cfg, db, Jup(), Mints(), None, TG(), NS(wallet=NS(exists=lambda: False), inflight=0))
    tid = db.add_trader("t1", "W" * 44)
    return cfg, db, eng, tid


def sig(db, tid, usd, mint=MINT, ts=None, side="buy", frac=None):
    setup.n = getattr(setup, "n", 0) + 1
    s = {"uid": f"s{setup.n}", "ts": ts or time.time(), "side": side, "mint": mint, "usd": usd, "wallet": "W" * 44,
         "symbol": "TST", "fraction": frac, "trader_price_usd": 0.01, "source": "test"}
    return s, db.claim_signal(s, tid)


def test_arms():
    print("1) Yöntem kuralları (laboratuvar ve canlı defter AYNI fonksiyon)")
    st = {}
    check("t2: 119 sn tut, 120 sn sat", brain.arm_step("t2", st, 1.0, 119) is None and brain.arm_step("t2", {}, 1.0, 120)[0] == "all")
    check("tp15: 1,5x'te kâr al", brain.arm_step("tp15", {}, 1.5, 60) == ("all", "take_profit"))
    check("tp15: %60 düşüşte stop", brain.arm_step("tp15", {}, 0.4, 60) == ("all", "stop_loss"))
    check("tp2: 2x yoksa 60 dk'da sat", brain.arm_step("tp2", {}, 1.3, 3600) == ("all", "max_hold_time"))
    st = {}
    brain.arm_step("trail", st, 1.4, 60)
    check("trail: 1,25x'ten sonra zirveden %25 düşüş", brain.arm_step("trail", st, 1.04, 90) == ("all", "trailing_stop"))
    check("trail: 1,25x görülmeden düşüş = stop değil (yalnız %50)", brain.arm_step("trail", {}, 0.8, 60) is None)
    st = {}
    a = brain.arm_step("runner", st, 2.0, 60)
    check("runner: 2x'te ana para (yarısı)", a[0] == "frac" and abs(a[1] - 0.5) < 1e-9 and a[2] == "initial" and st["principal"])
    a = brain.arm_step("runner", st, 5.0, 120)
    check("runner: 5x kademe %25", a == ("frac", 0.25, "ladder") and st["ladder"] == 1)
    check("runner: zirveden %50 düşünce kalan satılır", brain.arm_step("runner", st, 2.4, 180) == ("all", "trailing_stop"))
    check("runner: ana paradan önce %40 değer = stop", brain.arm_step("runner", {}, 0.6, 60) == ("all", "stop_loss"))
    check("follow: fiyatla çıkmaz, 24 sa'te çıkar", brain.arm_step("follow", {}, 0.1, 3600) is None
          and brain.arm_step("follow", {}, 1.0, 86400)[0] == "all")
    st = {}
    check("follow: trader %50 + %50 = %75 birikim, tutulur", brain.arm_trader_sell("follow", st, 0.5) is None
          and brain.arm_trader_sell("follow", st, 0.5) is None and abs(st["pend"] - 0.75) < 1e-9)
    check("follow: birikim %90'ı geçince sat", brain.arm_trader_sell("follow", st, 0.7) == ("all", "trader_sold"))
    check("runner: trader %30 sattı → %30", brain.arm_trader_sell("runner", {}, 0.3) == ("frac", 0.3, "partial"))
    check("süre/hedef yöntemleri trader satışını yok sayar",
          all(brain.arm_trader_sell(a, {}, None) is None for a in ("t2", "t10", "t30", "tp15", "tp2", "trail")))
    check("16 durum, 21 yöntem (11 Ekim: + kopya v7, 12 Ekim: + v8 ve v8 %30 stop, 13 Ekim: + 8 fikir kolu, 14 Ekim: + cl2)", len(brain.CELLS) == 16 and len(brain.ARMS) == 21)
    check("hücre: $1.500 alım, 3 saatlik token", brain.cell_of(1500, 180) == "$1–5k · 1–24 sa")
    check("hücre: yaş bilinmiyor", brain.cell_of(200, None) == "<$300 · yaş ?")


def rows_for(cell_usd, age, arm, rets, mints=None, tid=1, t0=0):
    return [{"arm": arm, "ret": r, "mint": (mints[i % len(mints)] if mints else f"m{i}"), "ts": t0 + i, "trader_id": tid,
             "order_usd": cell_usd, "age_min": age} for i, r in enumerate(rets)]


def test_learning():
    print("2) Öğrenme: gerçek avantaj geçer; şans, aykırı değer ve tek token geçmez")
    rnd = random.Random(1)
    good = [0.06 + rnd.gauss(0, 0.05) for _ in range(120)]
    noise = [rnd.gauss(0, 0.2) for _ in range(120)]
    outlier = [-0.05] * 99 + [8.0]                       # ortalama +%3 ama tek işlem taşıyor
    rows = (rows_for(1500, 180, "t10", good) + rows_for(1500, 180, "t30", noise)
            + rows_for(200, 2000, "runner", outlier) + rows_for(200, 2000, "t2", good, mints=["a", "b", "c"]))
    m = brain.build_model(rows)
    c1 = m["cells"]["$1–5k · 1–24 sa"]
    check("tutarlı +%6 (120 işlem, 120 token) geçer", c1["t10"]["ok"] and m["best"]["$1–5k · 1–24 sa"] == "t10")
    check("gürültü (ort ~0) geçmez", not c1["t30"]["ok"])
    c2 = m["cells"]["<$300 · ≥1 gün"]
    check("tek dev işlemin taşıdığı ortalama geçmez (en iyi hariç zararda)", not c2["runner"]["ok"]
          and "en iyi işlem hariç" in c2["runner"]["why"])
    check("3 token'a yığılmış sonuç geçmez (çeşitlilik)", not c2["t2"]["ok"] and "çeşitliliği" in c2["t2"]["why"])
    check("az veri: 'veri birikiyor'", not brain.passes(brain.stats([("a", 0, 0.1)] * 10))[0])
    early = [0.15 + rnd.gauss(0, 0.03) for _ in range(60)] + [-0.10 + rnd.gauss(0, 0.03) for _ in range(60)]
    s = brain.stats([(f"m{i}", i, r) for i, r in enumerate(early)])
    check("ilk yarı kârlı, ikinci yarı zararlı → geçmez", not brain.passes(s)[0] and s["b"] < 0)
    arm, info = brain.decide(m, 1500, 180, 1)
    check("karar: öğrenilen hücrede yöntem + güven çarpanı", arm == "t10" and 0.5 <= info["mult"] <= 2.0)
    check("karar: kârlı yöntem olmayan hücre → girmez", brain.decide(m, 200, 2000, 1)[1]["reason"] == "brain_no_edge")
    check("karar: model yok → girmez", brain.decide(None, 1500, 180, 1)[1]["reason"] == "brain_cold")
    bad = rows_for(1500, 180, "t10", [-0.3] * 15, tid=7, t0=500)
    m2 = brain.build_model(rows + bad + rows_for(1500, 180, "t10", good, t0=1000))
    check("trader bu yöntemde belirgin kötü → girmez", brain.decide(m2, 1500, 180, 7)[1]["reason"] == "brain_trader_weak")


async def test_lab():
    print("3) Laboratuvar: 8 yöntem sanal, gerçek satış teklifi / orta fiyat, ölü token, trader satışı")
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500)
    check("bölümün ilk alımı", eng._first_leg(tid, MINT, s["ts"], sid))
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    check("laboratuvar pozisyonu + 21 yöntem satırı", pid and db.one("SELECT COUNT(*) c FROM lab_arms WHERE pid=?", (pid,))["c"] == 21)
    s2, sid2 = sig(db, tid, 900)
    check("aynı token'a ikinci alım ilk alım değil", not eng._first_leg(tid, MINT, s2["ts"], sid2))
    lab = eng.lab
    db.x("UPDATE positions SET opened_ts=? WHERE id=?", (time.time() - 130, pid))
    eng.jup.mult[MINT] = 1.6
    await lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("2 dk'da t2 kapandı (gerçek teklifle, q=1)", arms["t2"]["done"] == 1 and arms["t2"]["q"] == 1)
    check("1,5x'te tp15 kâr aldı", arms["tp15"]["done"] == 1 and arms["tp15"]["reason"] == "take_profit"
          and arms["tp15"]["ret"] > 0.4)
    check("t10 / follow henüz açık", arms["t10"]["done"] == 0 and arms["follow"]["done"] == 0)
    check("satış farkı ölçüldü (orta fiyat vs teklif)", db.one("SELECT COUNT(*) c FROM lab_cal")["c"] == 1)
    await lab.on_trader_sell(db.position(pid), 0.3)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("trader %30 sattı: runner %30 sattı, follow birikti", abs(arms["runner"]["held"] - 0.7) < 1e-9
          and arms["follow"]["done"] == 0 and json.loads(arms["follow"]["st"])["pend"] == 0.3)
    # ölü token TEK BAŞINA (turda başka token yok): API çalışıyor (SOL fiyatı geliyor) -> ölü sayılır, −%100
    eng.jup.mult[MINT] = 0
    db.x("UPDATE positions SET mark_ts=?, opened_ts=? WHERE id=?", (time.time() - 4 * 3600, time.time() - 5 * 3600, pid))
    lab._tried.clear()
    await lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {r["arm"]: r for r in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("ölü token: açık yöntemler kapandı (stale)", all(r["done"] == 1 for r in arms.values())
          and arms["follow"]["reason"] == "stale" and arms["follow"]["ret"] < -0.9)
    check("bütün yöntemler bitti → laboratuvar pozisyonu kapandı", db.position(pid)["status"] == "closed"
          and db.position(pid)["exit_reason"] == "lab_done")
    # gözlem boşluğu: bot kapalıydı (son deneme 10 dk önce, 5 dk'lık pozisyon) -> açık yöntemler geçersiz, öğrenmeye girmez
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="G" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    db.x("UPDATE positions SET opened_ts=?, last_quote_ts=? WHERE id=?", (time.time() - 900, time.time() - 600, pid))
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {a["arm"]: a for a in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("boşluk: t2/t10 hedef anı boşlukta -> 'late'; t30 ve follow açık kalır (fiyat yolu önemsiz)",
          arms["t2"]["reason"] == "late" and arms["t10"]["reason"] == "late" and arms["t30"]["done"] == 0
          and arms["follow"]["done"] == 0 and db.position(pid)["status"] == "open")
    check("boşluk: hedef/stop yöntemleri mum verisi bekler (st.gap), geçersiz sayılmadı",
          all(arms[a]["done"] == 0 and "gap" in json.loads(arms[a]["st"]) for a in ("tp15", "tp2", "trail", "runner")))
    db.set_meta("brain_since", 0)
    check("geçersiz sonuçlar öğrenmeye girmez", not [r for r in eng.brain.rows() if r["mint"] == "G" * 44])
    # mumlar geldi (paths.py), boşlukta fiyat 0,9x-1,1x: eşik aşılmamış -> ertelenen yöntemler devam eder
    db.db.executescript("CREATE TABLE IF NOT EXISTS candles (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL, "
                        "PRIMARY KEY (mint, ts)); CREATE TABLE IF NOT EXISTS path_status (mint TEXT PRIMARY KEY, first_ts REAL, "
                        "done_until REAL, complete INTEGER DEFAULT 0, fails INTEGER DEFAULT 0)")
    t0 = int(time.time()) - 660
    db.db.executemany("INSERT INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)",
                      [("G" * 44, t0 + 60 * i, 0.01, 0.011, 0.009, 0.01, 1) for i in range(12)])  # giriş $0.01/token
    db.x("INSERT INTO path_status(mint, first_ts, done_until) VALUES (?,?,?)", ("G" * 44, t0, time.time()))
    eng.lab._tried.clear()
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {a["arm"]: a for a in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("mumda eşik aşılmamış -> ertelenen yöntemler devam etti (gap silindi, açık)",
          all(arms[a]["done"] == 0 and "gap" not in json.loads(arms[a]["st"]) for a in ("tp15", "tp2", "trail", "runner", "hybrid", "copy", "copy15", "copy15s30", "cl", "cl_split"))
          and eng.lab.counts["gap_bridged"] == 5 and eng.lab.counts.get("gap_replayed") == 12)   # 14 Ekim: kopya + cl kolları mumla oynatılır
    # ikinci boşluk: mumda -%70 var -> stop aşılmış olabilir -> hedef/stop yöntemleri 'gap'; t30/follow yine kalır
    db.x("UPDATE positions SET last_quote_ts=? WHERE id=?", (time.time() - 400, pid))
    t1 = int(time.time()) - 400
    db.db.executemany("INSERT OR REPLACE INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)",
                      [("G" * 44, t1 + 60 * i, 0.01, 0.0105, 0.003, 0.01, 1) for i in range(7)])
    db.x("UPDATE path_status SET done_until=? WHERE mint=?", (time.time(), "G" * 44))
    eng.lab._tried.clear()
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {a["arm"]: a for a in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("mumda stop aşılmış olabilir -> tp15/tp2/trail/runner 'gap' (ret yok)",
          all(arms[a]["done"] == 1 and arms[a]["ret"] is None and arms[a]["reason"] == "gap"
              for a in ("tp15", "tp2", "trail", "runner")) and arms["t30"]["done"] == 0 and arms["follow"]["done"] == 0)
    check("14 Ekim: kopya kolu boşlukta stop'a geldi -> mumla oynatıldı, GEÇERLİ sonuç (eskiden silinirdi)",
          arms["copy15s30"]["done"] == 1 and arms["copy15s30"]["reason"] == "stop_loss" and arms["copy15s30"]["ret"] is not None)
    # uzun boşluk (bot kapalıydı, 20 dk): follow/runner düşer; mum yoksa hedef yöntemleri 30 dk bekler sonra düşer
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="H" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    db.x("UPDATE positions SET opened_ts=?, last_quote_ts=? WHERE id=?", (time.time() - 1300, time.time() - 1200, pid))
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    arms = {a["arm"]: a for a in db.q("SELECT * FROM lab_arms WHERE pid=?", (pid,))}
    check("uzun boşluk: follow/runner 'gap' (trader satışı kaçmış olabilir), tp2 mum bekliyor, t30 açık",
          arms["follow"]["reason"] == "gap" and arms["runner"]["reason"] == "gap" and arms["tp2"]["done"] == 0
          and "gap" in json.loads(arms["tp2"]["st"]) and arms["t30"]["done"] == 0)
    st = json.loads(arms["tp2"]["st"])
    st["gap"][1] = time.time() - 2000
    db.x("UPDATE lab_arms SET st=? WHERE pid=? AND arm='tp2'", (json.dumps(st), pid))
    eng.lab._tried.clear()
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    check("mum 30 dk içinde gelmedi -> ertelenen yöntem geçersiz", db.one("SELECT reason FROM lab_arms WHERE pid=? AND arm='tp2'",
                                                                      (pid,))["reason"] == "gap")
    # API çalışmıyor (SOL dahil hiç fiyat yok): hiçbir şey değerlendirilmez, ölü sayılmaz
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="H" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    eng.jup.api_down = True
    db.x("UPDATE positions SET opened_ts=?, mark_ts=?, last_quote_ts=? WHERE id=?",
         (time.time() - 5 * 3600, time.time() - 4 * 3600, time.time() - 60, pid))
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    check("API yokken ölü sayılmaz, değerlendirme yok", eng.lab.counts["api_down"] == 1 and eng.lab.counts["stale"] == 0
          and db.one("SELECT COUNT(*) c FROM lab_arms WHERE pid=? AND done=1", (pid,))["c"] == 0)
    # sabit süreli yöntem hedef anından çok sonra değerlendirilirse geçersiz
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="J" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    db.x("UPDATE positions SET opened_ts=?, last_quote_ts=? WHERE id=?", (time.time() - 200, time.time() - 15, pid))
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='t2'", (pid,))
    check("t2 hedefinden 80 sn geç: geçersiz ('late')", r["done"] == 1 and r["ret"] is None and r["reason"] == "late")
    # teklif alınamazsa orta fiyat x (1 - satış farkı)
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500, mint="N" * 44)
    pid = await eng._lab_buy(db.trader(tid), s, sid)
    db.x("UPDATE positions SET opened_ts=? WHERE id=?", (time.time() - 125, pid))
    eng.jup.fail_sell = True
    await eng.lab.mark_pass(db.q("SELECT * FROM positions WHERE book='lab' AND status='open'"), eng.jup.sol_usd)
    r = db.one("SELECT * FROM lab_arms WHERE pid=? AND arm='t2'", (pid,))
    check("teklif yok: orta fiyatla (q=0), varsayılan %2 fark", r["done"] == 1 and r["q"] == 0 and -0.06 < r["ret"] < 0)
    # model satırları: biten yöntemler öğrenmeye girer
    db.set_meta("brain_since", time.time() - 3600)
    rows = eng.brain.rows()
    check("öğrenme satırları: hücre bilgisiyle", rows and rows[0]["order_usd"] == 1500 and rows[0]["arm"] == "t2")


async def test_live():
    print("4) Canlı defter (SİM): beyin kararıyla giriş, çıkış aynı yöntem fonksiyonuyla")
    cfg, db, eng, tid = setup()
    s, sid = sig(db, tid, 1500)
    await eng._brain_buy(db.trader(tid), s, sid, None)
    r = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
    check("model yokken girmez (brain_cold)", r["brain_action"] == "skipped" and r["brain_reason"] == "brain_cold")
    check("karar anındaki durum kaydedildi (yaş bilinmiyor)", db.one("SELECT brain_cell FROM signals WHERE id=?",
                                                                    (sid,))["brain_cell"] == "$1–5k · yaş ?")
    check("öğrenme karar anı durumunu kullanır", brain.row_cell({"brain_cell": "$1–5k · yaş ?", "order_usd": 1500,
                                                               "age_min": 300}) == "$1–5k · yaş ?"
          and brain.row_cell({"order_usd": 1500, "age_min": 300}) == "$1–5k · 1–24 sa")
    rnd = random.Random(2)
    eng.brain.model = brain.build_model(rows_for(1500, None, "t10", [0.06 + rnd.gauss(0, 0.04) for _ in range(100)]))
    s, sid = sig(db, tid, 1500, mint="P" * 44)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    p = db.one("SELECT * FROM positions WHERE book='live'")
    check("öğrenilen hücrede yöntemle girdi", ok and p and p["policy"] == "arm:t10" and p["arm_state"] == "{}")
    check("sinyal: beyin açtı, yöntem kaydedildi", db.one("SELECT brain_action, brain_arm FROM signals WHERE id=?", (sid,))["brain_arm"] == "t10")
    check("giriş mesajı: durum + yöntem + sessiz (SİM)", eng.tg.sent and "10 dk'da sat" in eng.tg.sent[-1][0]
          and eng.tg.sent[-1][1] is True)
    check("10. dakikadan önce tetik yok", eng._trigger(p, 1.2, 0.00012, p["opened_ts"] + 300) is None)
    check("10. dakikada max_hold_time", eng._trigger(db.position(p["id"]), 1.2, 0.00012, p["opened_ts"] + 601) == ("max_hold_time", None))
    s3, sid3 = sig(db, tid, 100, mint="P" * 44, side="sell", frac=None)
    await eng._sell(db.trader(tid), s3, sid3)
    check("t10 yöntemi trader satışında satmaz (tanım)", db.position(p["id"])["status"] == "open")
    # runner: ana para / kademe tetikleri motorun kısmi satışlarına eşlenir
    pr = db.insert_position(book="live", policy="arm:runner", trader_id=tid, mint="R" * 44, symbol="R",
                            opened_ts=time.time() - 60, entry_price_sol=0.0001, cost_sol=0.1, tokens=1000.0, arm_state="{}")
    check("runner 2x → 'initial'", eng._trigger(db.position(pr), 2.0, 0.0002, time.time()) == ("initial", None))
    db.update(pr, initial_taken=1)
    check("runner 5x → kademe (5x, %25, 1. adım)", eng._trigger(db.position(pr), 3.0, 0.0005, time.time()) == ("ladder", (5.0, 0.25, 1)))
    pf = db.insert_position(book="live", policy="arm:follow", trader_id=tid, mint="F" * 44, symbol="F",
                            opened_ts=time.time() - 60, entry_price_sol=0.0001, cost_sol=0.1, tokens=1000.0, arm_state="{}")
    await eng._exit(db.position(pf), "trader_sold", 0.5)
    check("follow: trader %50 → tutulur, birikim kaydedildi", db.position(pf)["status"] == "open"
          and json.loads(db.position(pf)["arm_state"])["pend"] == 0.5)
    await eng._exit(db.position(pf), "trader_sold", None)
    check("follow: trader tamamen sattı → kapandı", db.position(pf)["status"] == "closed")
    g = brain.gate(db, 0)
    check("gerçek para ölçütü: sadece beynin işlemleri sayılır", g["n"] == 1)


async def test_v5_consistency():
    print("5) Kasa tabanı: temiz başlangıçtan önceki birim değeri geçmişi riske karışmaz")
    cfg, db, eng, tid = setup()
    # temiz başlangıçtan önceki birim değeri geçmişi günlük/haftalık riske karışmaz
    from fomokiller.ledger import Ledger
    L = Ledger(db)
    day0 = L.day_start()
    db.x("INSERT INTO nav_history(ts, mode, nav, units, npu) VALUES (?,?,?,?,?)", (day0 + 10, "sim", 1.47, 1.65, 0.893))
    db.x("INSERT INTO cashflows(ts, kind, sol, units, npu, mode) VALUES (?,?,?,?,?,?)", (day0 + 20, "deposit", 1.65, 1.65, 1.0, "sim"))
    db.x("INSERT INTO nav_history(ts, mode, nav, units, npu) VALUES (?,?,?,?,?)", (day0 + 30, "sim", 1.65, 1.65, 1.0))
    check("gün başı birim değeri temiz başlangıçtan sonra (0,893 değil 1,0)", L.npu_at("sim", day0, 1.0) == 1.0)
    check("kasa eğrisi temiz başlangıçtan sonra", len(L.curve("sim")) == 1)


async def main():
    test_arms()
    test_learning()
    await test_lab()
    await test_live()
    await test_v5_consistency()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
