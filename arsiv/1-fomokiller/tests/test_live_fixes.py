"""10 Ekim akşam düzeltmeleri: gerçek para ölçütü gerçek işlemleri sayar, keşif özeti gerçek kısmı gösterir, canlı
defterde süre yöntemlerine felaket stopu, panel 'Bugün' canlıda sadece gerçek, cüzdan kontrolü seyrekleşti.
Çalıştırma: python tests/test_live_fixes.py   (proje kökünden)
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain  # noqa: E402
from fomokiller.engine import label  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402


def _pos(db, tid, real, pnl, cost=0.05, policy="exp:t10", mint=None, closed=True):
    now = time.time()
    kw = dict(book="live", real=real, policy=policy, trader_id=tid, mint=mint or (("R" if real else "S") + f"{pnl:+.4f}").ljust(44, "x"),
              symbol="T", opened_ts=now - 700, entry_price_sol=0.0001, cost_sol=cost, tokens=cost / 0.0001, arm_state="{}")
    if closed:
        kw.update(status="closed", closed_ts=now - 10, pnl_sol=pnl)
    return db.insert_position(**kw)


def test_gate_real():
    print("1) Gerçek para ölçütü ve keşif özeti gerçek işlemleri sayar")
    cfg, db, eng, tid = setup()
    _pos(db, tid, 0, 0.004)
    _pos(db, tid, 0, 0.002)
    _pos(db, tid, 1, -0.010)
    g = brain.gate(db, 0)
    check("ölçüt: 3 işlem (2 SİM + 1 gerçek)", g["n"] == 3 and g["n_real"] == 1)
    check("gerçek kısmı ayrı: ortalama -%20, -0.01 SOL", abs(g["mean_real"] + 0.2) < 1e-9 and abs(g["pnl_real"] + 0.01) < 1e-9)
    t = brain.gate_text(g)
    check("metinde gerçek para satırı", "gerçek para: 1 işlem" in t and "-20.0%" in t)
    e = brain.book_stats(db, 0, brain.EXP_PREFIX)
    check("keşif özeti: 3 kapandı, 1 gerçek", e["n"] == 3 and e["n_real"] == 1 and e["win_real"] == 0)
    check("keşif metni gerçek kısmı gösterir", "SİM+gerçek" in brain.explore_text(e) and "gerçek: 1 işlem" in brain.explore_text(e))
    cfg2, db2, _, tid2 = setup()
    _pos(db2, tid2, 0, 0.001)
    check("gerçek işlem yoksa gerçek satırı yazılmaz", "gerçek para:" not in brain.gate_text(brain.gate(db2, 0))
          and "gerçek:" not in brain.explore_text(brain.book_stats(db2, 0, brain.EXP_PREFIX)))


def test_live_stop():
    print("2) Canlı defter koruması: süre yöntemlerinde -%50 stop (laboratuvar değişmez)")
    cfg, db, eng, tid = setup()
    pid = _pos(db, tid, 0, 0, policy="exp:t10", closed=False)
    p = db.position(pid)
    now = p["opened_ts"] + 300  # 5. dakika (10 dk yöntemi henüz süre dolmadı)
    check("varsayılan live_stop 0.5", abs(float(cfg.brain.live_stop) - 0.5) < 1e-9)
    check("değer -%40: bekler", eng._trigger(p, 0.6, 0.00006, now) is None)
    check("değer -%55: stop_loss (süre dolmadan)", eng._trigger(db.position(pid), 0.45, 0.000045, now) == ("stop_loss", None))
    check("etiket var", label("stop_loss") == "Stop-loss")
    check("t2 ve t30 için de", eng._trigger(dict(db.position(pid), policy="exp:t30"), 0.3, 0.00003, now) == ("stop_loss", None)
          and eng._trigger(dict(db.position(pid), policy="arm:t2"), 0.3, 0.00003, p["opened_ts"] + 60) == ("stop_loss", None))
    check("süre dolduysa süre çıkışı önce gelir (t2, 5. dk)", eng._trigger(dict(db.position(pid), policy="arm:t2"), 0.3,
                                                                     0.00003, now) == ("max_hold_time", None))
    check("laboratuvar yöntem fonksiyonu değişmedi (t10 -%70'te bile bekler)", brain.arm_step("t10", {}, 0.3, 300) is None)
    check("hedef yöntemlerinin kendi stopu olduğu gibi (tp15 %60)", eng._trigger(dict(db.position(pid), policy="exp:tp15"),
                                                                           0.45, 0.000045, now) is None)
    cfg.update({"brain": {"live_stop": 0}})
    check("live_stop 0 = kapalı", eng._trigger(db.position(pid), 0.3, 0.00003, now) is None)
    cfg.update({"brain": {"live_stop": 0.5}})
    lab = db.insert_position(book="lab", policy="lab", trader_id=tid, mint="L" * 44, symbol="L", opened_ts=now - 300,
                             entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0, arm_state="{}")
    check("sadece canlı defter (laboratuvar/diğer defterler değil)", eng._trigger(dict(db.position(lab), policy="exp:t10"),
                                                                        0.3, 0.00003, now) is None)


def test_today_real():
    print("3) Panel 'Bugün': canlı modda sadece gerçek işlemler")
    cfg, db, eng, tid = setup()
    _pos(db, tid, 0, 0.40)
    _pos(db, tid, 1, -0.08)
    op = _pos(db, tid, 1, 0, closed=False)
    db.update(op, last_mark_sol=0.01)  # açık gerçek pozisyon -0.04
    mid = time.time() - 3600
    check("hepsi: +0.40 -0.08 -0.04", abs(db.live_today_pnl(mid) - 0.28) < 1e-9)
    check("gerçek: -0.08 -0.04", abs(db.live_today_pnl(mid, True) + 0.12) < 1e-9)
    check("SİM: +0.40", abs(db.live_today_pnl(mid, False) - 0.40) < 1e-9)


async def test_wallet_check_throttle():
    print("4) Cüzdan kontrolü: hareket yokken wallet_check_sec, hareket varken her tur")
    cfg, db, eng, tid = setup()
    calls = []

    async def fake_check():
        calls.append(time.time())

    async def fake_reconcile():
        return None
    eng.wallet_check = fake_check
    eng.reconcile_once = fake_reconcile
    eng.ex.wallet = type("W", (), {"exists": staticmethod(lambda: True)})()
    eng.ex.inflight = 0
    eng.__class__ = type("RealEngine", (eng.__class__,), {"real_mode": property(lambda self: True)})
    cfg.update({"monitor": {"reconcile_sec": 10, "wallet_check_sec": 180}})
    check("varsayılan wallet_check_sec 180", int(cfg.monitor.wallet_check_sec) == 180)
    # döngünün tek turunu elle oynat: ilk tur (0 sn geçti) kontrol eder, ikinci tur (hareket yok) etmez
    async def one_tick():
        now = time.time()
        busy = bool(eng.ex.inflight) or bool(eng.pending_tx_mints()) or bool(db.one(
            "SELECT 1 FROM positions WHERE real=1 AND status='closed' AND closed_ts>=? LIMIT 1", (now - 180,)))
        if busy or now - eng._wcheck_ts >= float(cfg.monitor.wallet_check_sec):
            eng._wcheck_ts = now
            await eng.wallet_check()
    await one_tick()
    await one_tick()
    check("hareket yokken ikinci tur kontrol etmez", len(calls) == 1)
    _pos(db, tid, 1, -0.01)  # az önce kapanan gerçek işlem
    await one_tick()
    check("az önce gerçek kapanış varsa kontrol eder", len(calls) == 2)
    eng.ex.inflight = 1
    await one_tick()
    check("işlem gönderiliyorsa kontrol eder", len(calls) == 3)


async def main():
    test_gate_real()
    test_live_stop()
    test_today_real()
    await test_wallet_check_throttle()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
