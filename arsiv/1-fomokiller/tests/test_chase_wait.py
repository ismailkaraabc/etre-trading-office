"""12 Ekim: (1) fiyat kaçınca düşüş bekleme (kopya): trader tamamını satmadıkça fiyat trader'ınkine inerse gir;
(2) gerçek parada son günlerde zararda olduğumuz trader'a gerçek para gitmez.
Çalıştırma: python tests/test_chase_wait.py   (proje kökünden)
"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import kopya  # noqa: E402
from fomokiller.engine import Engine  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402


def approve(db, tid):
    db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason, anchor) VALUES (?,?,?,?,?)",
                  (tid, kopya.ONAYLI, time.time(), "test", time.time()))
    db.db.execute("INSERT OR REPLACE INTO kopya_score(trader_id, ts, n, roi, ex_best, usd, ok) VALUES (?,?,?,?,?,?,1)",
                  (tid, time.time(), 20, 0.4, 0.2, 900))
    db.db.commit()


def make(price_mult):
    """Alım fiyatı mint bazında: dolum $0.01 x bm[mint]."""
    cfg, db, eng, tid = setup()
    cfg.update({"copy": {"chase_wait_sec": 0.02, "chase_wait_min": 0.05, "warmup_trades": 0, "chase_wait_peak_pct": 0},
                "risk": {"per_trader_max": 10}})
    approve(db, tid)

    async def buy(mint, size, low=False):
        eng.jup.mult[mint] = price_mult.get(mint, 1.0)   # satış teklifi aynı fiyattan (al-sat maliyeti normal)
        return size / (0.0001 * price_mult.get(mint, 1.0)), {"priceImpactPct": "0.001"}
    eng.jup.buy = buy
    return cfg, db, eng, tid


def signal(db, tid, mint, uid):
    s = {"uid": uid, "ts": time.time(), "side": "buy", "mint": mint, "usd": 900, "wallet": "W" * 44, "symbol": "TST",
         "fraction": None, "trader_price_usd": 0.01, "source": "test"}
    return s


async def wait_done(eng, mint, limit=2.0):
    t0 = time.time()
    while mint in eng._chase_waits and time.time() - t0 < limit:
        await asyncio.sleep(0.01)


async def test_chase_wait():
    print("1) Fiyat kaçtı → bekle; düşerse gir")
    pm = {}
    cfg, db, eng, tid = make(pm)
    m = "A" * 44
    pm[m] = 1.30   # dolum trader'ınkinden %30 pahalı
    await eng.on_signal(signal(db, tid, m, "c1"))
    r = db.one("SELECT brain_reason FROM signals WHERE uid='c1'")
    check("hemen girilmedi, bekleme başladı (chase_wait)", r["brain_reason"] == "chase_wait" and m in eng._chase_waits
          and not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m,)))
    await asyncio.sleep(0.05)
    check("fiyat hâlâ yüksek: girilmedi", not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m,)))
    pm[m] = 0.97   # trader'ın fiyatının altına indi
    await wait_done(eng, m)
    p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", (m,))
    check("düşünce girildi (kopya pozisyonu, fiyat farkı ≤ 0)", p is not None and p["policy"] == kopya.POLICY
          and p["chase_pct"] is not None and p["chase_pct"] <= 0)
    check("sinyal kaydı: girdi, bekleyerek girildiği iz olarak kaldı", tuple(db.one("SELECT brain_action, brain_reason FROM "
          "signals WHERE uid='c1'")) == ("opened", "chase_wait_opened"))
    check("mesaj: düşünce girildi", "düşünce girildi" in eng.tg.sent[-1][0])
    check("izleme listesi boşaldı", m not in eng._chase_waits)

    print("2) Trader tamamını sattı → izleme biter, girilmez")
    m2 = "B" * 44
    pm[m2] = 1.5
    s = signal(db, tid, m2, "c2")
    await eng.on_signal(s)
    check("bekleme başladı", m2 in eng._chase_waits)
    eng.cancel[(tid, m2)] = time.time()
    pm[m2] = 0.9
    await wait_done(eng, m2)
    check("satış sonrası girilmedi, kayıt trader_exited",
          not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m2,))
          and db.one("SELECT brain_reason FROM signals WHERE uid='c2'")["brain_reason"] == "trader_exited")

    print("3) Süre doldu, fiyat inmedi → girilmez, kayıt chase")
    m3 = "C" * 44
    pm[m3] = 1.5
    await eng.on_signal(signal(db, tid, m3, "c3"))
    await wait_done(eng, m3, 5.0)
    check("süre bitti: pozisyon yok, kayıt 'chase'",
          not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m3,))
          and db.one("SELECT brain_reason FROM signals WHERE uid='c3'")["brain_reason"] == "chase")

    print("4) Sınırlar: aynı token ikinci kez izlenmez, eşzamanlı tavan, kapalıyken eskisi gibi")
    cfg.update({"copy": {"chase_wait_min": 5, "chase_wait_max": 1}})
    m4, m5 = "D" * 44, "E" * 44
    pm[m4] = pm[m5] = 1.5
    await eng.on_signal(signal(db, tid, m4, "c4"))
    await eng.on_signal(signal(db, tid, m5, "c5"))
    check("tavan 1: ikinci token beklemeye alınmaz (chase)", m4 in eng._chase_waits and m5 not in eng._chase_waits
          and db.one("SELECT brain_reason FROM signals WHERE uid='c5'")["brain_reason"] == "chase")
    eng.cancel[(tid, m4)] = time.time()
    await wait_done(eng, m4)
    cfg.update({"copy": {"chase_wait_min": 0, "chase_wait_max": 4}})
    m6 = "F" * 44
    pm[m6] = 1.5
    await eng.on_signal(signal(db, tid, m6, "c6"))
    check("chase_wait_min 0 = kapalı: eskisi gibi atlanır", m6 not in eng._chase_waits
          and db.one("SELECT brain_reason FROM signals WHERE uid='c6'")["brain_reason"] == "chase")

    print("5) Limit giriş (v8 varsayılan): fark ≤ %1 beklemeden girer, +%10 beklemeye alınır")
    cfg.update({"copy": {"chase_wait_min": 0.05}})
    m7 = "G" * 44
    pm[m7] = 1.005
    await eng.on_signal(signal(db, tid, m7, "c7"))
    check("+%0,5: hemen girildi", db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m7,)) is not None)
    m8 = "H" * 44
    pm[m8] = 1.10
    await eng.on_signal(signal(db, tid, m8, "c8"))
    check("+%10: hemen girilmedi, bekleme başladı", m8 in eng._chase_waits
          and db.one("SELECT brain_reason FROM signals WHERE uid='c8'")["brain_reason"] == "chase_wait")
    pm[m8] = 1.008
    await wait_done(eng, m8)
    check("fiyat trader'ın +%1 içine indi: girildi", db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m8,)) is not None)


async def test_peak():
    print("7) Tepe kuralı: fiyat trader'ınkinin %10+ üstüne çıktıysa girilmez")
    pm = {}
    cfg, db, eng, tid = make(pm)
    cfg.update({"copy": {"chase_wait_peak_pct": 10}})
    check("varsayılan %10", True)
    m = "P" * 44
    pm[m] = 1.53   # sinyalde +%53 (EQsU)
    await eng.on_signal(signal(db, tid, m, "pk1"))
    check("sinyalde +%53: beklemeye alınmadı, kayıt 'chase'", m not in eng._chase_waits
          and db.one("SELECT brain_reason FROM signals WHERE uid='pk1'")["brain_reason"] == "chase")
    m2 = "Q" * 44
    pm[m2] = 1.05  # +%5: bekleme başlar
    await eng.on_signal(signal(db, tid, m2, "pk2"))
    check("+%5: bekleme başladı", m2 in eng._chase_waits)
    pm[m2] = 1.15  # beklerken +%15'e çıktı
    await asyncio.sleep(0.1)
    pm[m2] = 0.99  # sonra trader'ın fiyatına döndü
    await wait_done(eng, m2)
    check("beklerken +%15: geri dönünce de girilmedi, kayıt 'spiked'",
          not db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m2,))
          and db.one("SELECT brain_reason FROM signals WHERE uid='pk2'")["brain_reason"] == "spiked")
    m3 = "R" * 44
    pm[m3] = 1.06
    await eng.on_signal(signal(db, tid, m3, "pk3"))
    pm[m3] = 0.995  # tepe +%6 (<%10), geri geldi
    await wait_done(eng, m3)
    check("tepe +%6: geri gelince girildi", db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m3,)) is not None)


async def test_real_loser():
    print("6) Gerçek parada zararda olduğumuz trader")
    cfg, db, eng, tid = make({})
    check("varsayılan: 4 işlem, 7 gün", int(cfg.risk.real_block_n) == 4 and float(cfg.risk.real_block_days) == 7)
    now = time.time()
    db.set_meta("copy_since", now - 30 * 86400)

    def closed(pnl, ago_days, real=1):
        db.insert_position(book="live", real=real, policy=kopya.POLICY, trader_id=tid, mint=f"R{closed.n}".ljust(44, "r"),
                           symbol="R", opened_ts=now - ago_days * 86400, closed_ts=now - ago_days * 86400,
                           cost_sol=0.05, pnl_sol=pnl, tokens=1.0, entry_price_sol=0.05, status="closed")
        closed.n += 1
    closed.n = 0
    for pnl in (-0.02, 0.01, -0.01):
        closed(pnl, 1)
    check("3 işlem (eşiğin altında): engel yok", not eng._real_loser(tid))
    closed(0.005, 1)
    check("4 işlem, toplam eksi: engel", eng._real_loser(tid))
    closed(0.03, 2)
    check("toplam artıya dönünce engel kalkar", not eng._real_loser(tid))
    db.x("UPDATE positions SET closed_ts=? WHERE pnl_sol=0.03", (now - 9 * 86400,))
    check("7 günden eski işlem sayılmaz", eng._real_loser(tid))
    closed(-0.5, 1, real=0)
    db.x("UPDATE positions SET pnl_sol=0.5 WHERE real=0")
    check("SİM işlemleri sayılmaz", eng._real_loser(tid))
    cfg.update({"risk": {"real_block_n": 0}})
    check("0 = kapalı", not eng._real_loser(tid))
    cfg.update({"risk": {"real_block_n": 4}})
    db.set_meta("copy_since", now - 0.5 * 86400)
    check("kopya (yeniden) başlangıcından önce açılan işlemler sayılmaz", not eng._real_loser(tid))
    db.set_meta("copy_since", now - 30 * 86400)

    old = Engine.real_mode
    Engine.real_mode = property(lambda self: True)
    try:
        bought = []

        async def ex_buy(*a, **kw):
            bought.append(a)
            raise RuntimeError("çağrılmamalı")
        eng.ex.buy = ex_buy
        eng.wallet_balance = 5.0
        m = "Z" * 44
        await eng.on_signal(signal(db, tid, m, "rl1"))
        check("gerçek modda zarardaki trader'a girilmez (real_loser), alım gönderilmez",
              db.one("SELECT brain_reason FROM signals WHERE uid='rl1'")["brain_reason"] == "real_loser" and not bought)
    finally:
        Engine.real_mode = old
    m2 = "Y" * 44
    await eng.on_signal(signal(db, tid, m2, "rl2"))
    check("SİM modda engel uygulanmaz", db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", (m2,)) is not None)


async def main():
    await test_chase_wait()
    await test_peak()
    await test_real_loser()
    await asyncio.sleep(0.1)


if __name__ == "__main__":
    asyncio.run(main())
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    sys.exit(1 if FAIL else 0)
