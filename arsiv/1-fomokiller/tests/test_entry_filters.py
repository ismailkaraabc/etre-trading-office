"""v5.1 giriş filtreleri (10 Ekim gece): beyin/keşif yolunda kalabalık (başka takipli trader son 30 dk'da aynı token'ı
aldıysa) ve fiyat farkı tavanı. Laboratuvar etkilenmez. Çalıştırma: python tests/test_entry_filters.py"""
import asyncio
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain  # noqa: E402
from fomokiller.engine import label  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig, rows_for  # noqa: E402


async def main():
    print("1) Kalabalık filtresi")
    cfg, db, eng, tid = setup()
    rnd = random.Random(4)
    eng.brain.model = brain.build_model(rows_for(1500, None, "t10", [0.04 + rnd.gauss(0, 0.05) for _ in range(30)]))
    check("varsayılan crowd_skip_at 1, max_chase_pct 10, max_bs5m 2", int(cfg.brain.crowd_skip_at) == 1
          and float(cfg.brain.max_chase_pct) == 10 and float(cfg.brain.max_bs5m) == 2.0)
    other = db.add_trader("t2", "V" * 44)
    s0, sid0 = sig(db, other, 800, mint="C" * 44, ts=time.time() - 600)      # başka trader 10 dk önce aldı
    s, sid = sig(db, tid, 1500, mint="C" * 44)
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, None)
    r = db.one("SELECT brain_action, brain_reason, consensus FROM signals WHERE id=?", (sid,))
    check("başka trader son 30 dk'da almış → girilmez (crowded), sayı kaydedildi",
          r["brain_action"] == "skipped" and r["brain_reason"] == "crowded" and r["consensus"] == 1
          and not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", ("C" * 44,)))
    check("laboratuvar yine açılır (ölçüm)", eng._first_leg(tid, "C" * 44, s["ts"], sid) is not None)
    s1, sid1 = sig(db, other, 800, mint="D" * 44, ts=time.time() - 40 * 60)   # 40 dk önce: pencere dışı
    db.x("UPDATE signals SET received_ts=? WHERE id=?", (time.time() - 40 * 60, sid1))  # kalabalık alınış anına bakar
    s, sid = sig(db, tid, 1500, mint="D" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    check("pencere dışı alım kalabalık sayılmaz → girer", ok and db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", ("D" * 44,)))
    s2, sid2 = sig(db, tid, 300, mint="E" * 44, ts=time.time() - 300)        # aynı trader'ın kendi önceki alımı
    s, sid = sig(db, tid, 1500, mint="E" * 44)
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, None)
    r = db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))
    check("kendi önceki alımı kalabalık değil (başka neden: ekleme / zaten açık)", r["brain_reason"] != "crowded")
    cfg.update({"brain": {"crowd_skip_at": 0}})
    s3, sid3 = sig(db, other, 800, mint="F" * 44, ts=time.time() - 60)
    s, sid = sig(db, tid, 1500, mint="F" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    check("crowd_skip_at 0 = kapalı", ok)
    cfg.update({"brain": {"crowd_skip_at": 1}})

    print("2) Fiyat farkı tavanı")
    s, sid = sig(db, tid, 1500, mint="G" * 44)
    s["trader_price_usd"] = 0.005   # bizim dolum $0.01/token → +%100 kaçmış
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, None)
    r = db.one("SELECT brain_action, brain_reason, chase_pct FROM signals WHERE id=?", (sid,))
    check("+%100 kaçmış → girilmez (chase), fark kaydedildi", r["brain_action"] == "skipped" and r["brain_reason"] == "chase"
          and r["chase_pct"] and r["chase_pct"] > 90)
    s, sid = sig(db, tid, 1500, mint="H" * 44)
    s["trader_price_usd"] = 0.0094  # +%6: tavanın (%10) altında
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    check("+%6 → girer", ok)
    s, sid = sig(db, tid, 1500, mint="H2" + "H" * 42)
    s["trader_price_usd"] = 0.008   # +%25: 10 Ekim gece tavan %30 → %10 (lab: %10-30 iki yarıda da zararlı)
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, None)
    check("+%25 → artık girilmez (chase)", db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))["brain_reason"] == "chase")
    cfg.update({"brain": {"max_chase_pct": 0}})
    s, sid = sig(db, tid, 1500, mint="I" * 44)
    s["trader_price_usd"] = 0.001
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    check("max_chase_pct 0 = kapalı", ok)

    print("3) Momentum tepesi (5 dk alım/satım hacmi oranı)")

    async def feat(v):
        return {"age_min": 100, "bs5m": v}
    s, sid = sig(db, tid, 1500, mint="M" * 44)
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(feat(3.0)))
    r = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
    check("alım hacmi satımın 3 katı → girilmez (momentum)", r["brain_action"] == "skipped" and r["brain_reason"] == "momentum")
    s, sid = sig(db, tid, 1500, mint="N" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(feat(1.2)))
    check("oran 1,2 → girer", ok)
    s, sid = sig(db, tid, 1500, mint="O" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(feat(None)))
    check("oran bilinmiyor → filtre uygulanmaz, girer", ok)
    cfg.update({"brain": {"max_bs5m": 0}})
    s, sid = sig(db, tid, 1500, mint="P" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(feat(9.0)))
    check("max_bs5m 0 = kapalı", ok)
    cfg.update({"brain": {"max_bs5m": 2.0}})
    check("açıklamada giriş filtresi satırı", any("GİRİŞ FİLTRESİ" in x for x in brain.Brain.describe()))

    print("4) Likidite bandı (11 Ekim)")
    check("varsayılan min_liq_usd 20000, max_liq_usd 100000", float(cfg.brain.min_liq_usd) == 20000
          and float(cfg.brain.max_liq_usd) == 100000)

    async def featl(liq):
        return {"age_min": 100, "bs5m": 1.0, "liq": liq}
    s, sid = sig(db, tid, 1500, mint="Q" * 44)
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(featl(8000)))
    r = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
    check("likidite $8k → girilmez (liq_thin)", r["brain_action"] == "skipped" and r["brain_reason"] == "liq_thin"
          and not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", ("Q" * 44,)))
    s, sid = sig(db, tid, 1500, mint="R" * 44)
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(featl(350000)))
    check("likidite $350k → girilmez (liq_deep)", db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))["brain_reason"] == "liq_deep")
    s, sid = sig(db, tid, 1500, mint="S" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(featl(45000)))
    check("likidite $45k → girer", ok and db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", ("S" * 44,)))
    s, sid = sig(db, tid, 1500, mint="T" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(featl(None)))
    check("likidite bilinmiyor → filtre uygulanmaz, girer", ok)
    cfg.update({"brain": {"min_liq_usd": 0, "max_liq_usd": 0}})
    s, sid = sig(db, tid, 1500, mint="U" * 44)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, asyncio.ensure_future(featl(8000)))
    check("0 = kapalı", ok)
    cfg.update({"brain": {"min_liq_usd": 20000, "max_liq_usd": 100000}})
    check("açıklamada likidite bandı satırı", any("LİKİDİTE BANDI" in x for x in brain.Brain.describe()))
    check("neden etiketleri", "likidite" in label("liq_thin").lower() and "likidite" in label("liq_deep").lower())
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
