"""12 Ekim gece: (1) inanca göre tutar (trader'ın alımı / kendi medyanı), (2) kalabalık alımında sabit yüksek öncelik ücreti.
Çalıştırma: python tests/test_conviction.py   (proje kökünden)
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import kopya, scout  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig  # noqa: E402


def test_pure():
    print("1) Çarpan tablosu")
    cfg, db, eng, tid = setup()
    k = cfg.copy
    check("veri az: 1x", kopya.conviction(None, k) == 1.0)
    check("0,3x alım: 0,5x", kopya.conviction(0.3, k) == 0.5)
    check("1x alım: 1x", kopya.conviction(1.0, k) == 1.0)
    check("2x alım: 1,5x", kopya.conviction(2.0, k) == 1.5)
    check("5x alım: 2x", kopya.conviction(5.0, k) == 2.0)
    cfg.update({"copy": {"conviction": []}})
    check("[] = kapalı", kopya.conviction(5.0, cfg.copy) == 1.0)
    print("1b) $ tablosu (14 Ekim)")
    cfg, db, eng, tid = setup()
    k = cfg.copy
    c = lambda u: kopya.conviction(u, k, "conviction_usd")  # noqa: E731
    check("varsayılan mod usd", k.conviction_mode == "usd")
    check("$ yok: 1x", c(None) == 1.0)
    check("28$: 1x", c(28) == 1.0)
    check("99$: 1x", c(99) == 1.0)
    check("100$: 1,1x", c(100) == 1.1)
    check("250$: 1,2x", c(250) == 1.2)
    check("500$: 1,5x", c(500) == 1.5)
    check("999$: 1,9x", c(999) == 1.9)
    check("1000$: 2x", c(1000) == 2.0)
    check("50.000$: 2x", c(50000) == 2.0)


def test_engine():
    print("2) Motor: trader medyanı, kalabalık")
    cfg, db, eng, tid = setup()
    now = time.time()
    check("alım geçmişi yok: oran yok", eng._trader_rel(tid, 1000, now) is None)
    for i, u in enumerate((100, 200, 300, 400, 500)):
        sig(db, tid, u, mint=f"M{i}".ljust(44, "m"), ts=now - 3600 * (i + 1))
    sig(db, tid, 99999, mint="OLD".ljust(44, "o"), ts=now - 8 * 86400)   # pencere dışı
    r = eng._trader_rel(tid, 900, now)
    check("medyan 300 -> 900$ alım = 3x", r is not None and abs(r - 3.0) < 1e-9)
    t = db.trader(tid)
    check("tablo yokken kalabalık değil", not eng._crowd(t, {"usd": 100}))
    check("3000$+ alım kalabalık", eng._crowd(t, {"usd": 3000}))
    db.db.executescript(scout.LEADER_SCHEMA)
    scout.store_followers(db, [{"handle": "t1", "followers": 25000, "wallets": {"solana": t["wallet"]}}], "test")
    check("10 bin+ takipçili trader kalabalık", eng._crowd(t, {"usd": 100}))
    scout.store_followers(db, [{"handle": "t1", "followers": 900, "wallets": {"solana": t["wallet"]}}], "test")
    check("az takipçi + küçük alım: değil", not eng._crowd(t, {"usd": 100}))
    cfg.update({"copy": {"crowd_priority_lamports": 0}})
    check("öncelik 0 = kapalı", not eng._crowd(t, {"usd": 5000}))


def test_fee_body():
    print("3) Sabit öncelik ücreti Jupiter isteğinde")
    from fomokiller.executor import Executor
    from solders.keypair import Keypair

    class W:
        keypair = Keypair()
    cfg, db, eng, tid = setup()
    ex = Executor(cfg, db, None, None, W())
    b = ex._swap_body({"q": 1}, 0.05, {"priority_lamports": 300000})
    check("kalabalık: sabit 300.000 lamport", b["prioritizationFeeLamports"] == 300000)
    b = ex._swap_body({"q": 1}, 0.05, {})
    check("normal: veryHigh + tavan", b["prioritizationFeeLamports"]["priorityLevelWithMaxLamports"]["priorityLevel"] == "veryHigh")


async def main():
    test_pure()
    test_engine()
    test_fee_body()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
