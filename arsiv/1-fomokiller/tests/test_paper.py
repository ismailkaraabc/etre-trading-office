"""17 Ekim: birebir SİM (live.paper_exact) - gerçek modun giriş kuralları SİM'de: bölünmüş giriş (ilk yarı + ikinci yarı),
gerçek-zarar bloğu (gerçek + yeni sim işlemleri), SİM kasası yalnız sim_since sonrası."""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import kopya  # noqa: E402
from test_brain import check, OK, FAIL  # noqa: E402
from test_chase_wait import make  # noqa: E402


async def main():
    print("1) birebir SİM kapalı: eski davranış")
    cfg, db, eng, tid = make({})
    check("exact kapalı", not eng.exact)
    check("bölünme yok", eng._split_first(0.1, {"copy": True}) == 0.1)
    print("2) birebir SİM açık")
    now = time.time()
    cfg.update({"mode": "sim", "live": {"paper_exact": True, "sim_since": now - 10, "start_balance_sol": 1.0},
                "copy": {"split_enabled": True, "split_first": 0.5, "split_min_sol": 0.01}, "risk": {"min_size_sol": 0.02}})
    check("exact açık", eng.exact and not eng.real_mode)
    check("ilk yarı", abs(eng._split_first(0.1, {"copy": True}) - 0.05) < 1e-9)
    # eski sim pozisyonu kasaya sayılmaz
    db.insert_position(book="live", real=0, policy=kopya.POLICY, trader_id=tid, mint="OLD".ljust(44, "o"), symbol="O",
                       opened_ts=now - 86400, closed_ts=now - 86000, cost_sol=0.05, pnl_sol=-0.5, tokens=1.0,
                       entry_price_sol=0.05, status="closed")
    check("SİM kasası sim_since öncesini saymaz", abs(db.live_cash(1.0, eng.sim_since()) - 1.0) < 1e-9)
    # gerçek-zarar bloğu: 2 gerçek (eski) + 2 yeni sim zarar = 4 -> engel
    db.set_meta("copy_since", now - 30 * 86400)
    for i, (real, ago) in enumerate(((1, 86400), (1, 86400), (0, 1), (0, 1))):
        db.insert_position(book="live", real=real, policy=kopya.POLICY, trader_id=tid, mint=f"L{i}".ljust(44, "l"), symbol="L",
                           opened_ts=now - ago, closed_ts=now - ago + 1, cost_sol=0.05, pnl_sol=-0.01, tokens=1.0,
                           entry_price_sol=0.05, status="closed")
    check("gerçek + yeni sim zararları birlikte sayılır", eng._real_loser(tid))
    # ikinci yarı (SİM): teklifle eklenir
    pid = db.insert_position(book="live", real=0, policy=kopya.POLICY, trader_id=tid, mint="S".ljust(44, "s"), symbol="S",
                             opened_ts=now, cost_sol=0.052, tokens=500.0, entry_price_sol=0.0001, last_mark_sol=0.05,
                             arm_state=json.dumps({"split": {"sol": 0.05, "tr": 0.0002, "until": now + 600, "st": "buying"}}),
                             status="open")
    cfg.update({"trade": {"extra_latency_sec": 0}})
    await eng._split_add(pid, 0.05)
    p = db.position(pid)
    check("SİM ikinci yarı eklendi", p["tokens"] > 500 and p["cost_sol"] > 0.1 and json.loads(p["arm_state"])["split"]["st"] == "done")


asyncio.run(main())
print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
