"""Mutabakat yarışı (11 Ekim 16:20): gerçek alım ~2,5 sn'de onaylanırken 20 sn'lik mutabakat turu aynı işlemi
'sending' durumunda yakalayıp uyguluyordu; alım döngüsünün apply_tx'i False dönünce alım "başarısız" sayılıyordu
(30 gerçek alımın 3'ü: sinyal exec_failed, 14:07'den beri sahte "zincirde başarısız: confirmed" uyarısı).
Düzeltme iki katman: yürütücü gönderimi süren işlemleri bildirir (live_ids) ve mutabakat onlara dokunmaz; motor
"onaylandı ama zaten uygulanmış" durumunu başarı sayar. Ayrıca trader_exited (engine.cancel) zaman damgalı.
Ağ yok, para yok. Çalıştırma: python tests/test_race.py   (proje kökünden)
"""
import asyncio
import json
import random
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import brain  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig, rows_for  # noqa: E402


class RaceExec:
    """Gönderim sırasında mutabakat turu çalışır. tracked=True: yeni yürütücü (live_ids), False: eski davranış."""

    def __init__(self, db, tracked):
        self.db, self.tracked = db, tracked
        self.wallet = NS(exists=lambda: True)
        self.inflight, self.live_ids, self.resolved = 0, set(), []
        self.eng, self.res = None, None

    async def balance_sol(self):
        return 5.0

    async def close_empty(self, mint):
        return 0.0

    async def resolve(self, tx):
        self.resolved.append(tx["id"])
        self.db.x("UPDATE txs SET status='confirmed' WHERE id=?", (tx["id"],))
        return "confirmed", self.res, None

    async def _race(self, kind, mint, ctx, res, pid=None):
        tx_id = self.db.x("INSERT INTO txs(ts, kind, position_id, mint, sig, last_valid, status, ctx) VALUES "
                          "(?,?,?,?,?,?,?,?)", (time.time(), kind, pid, mint, f"sig{kind}{time.time()}", 1000,
                                                "sending", json.dumps(ctx, default=str)))
        self.res = res
        if self.tracked:
            self.live_ids.add(tx_id)
        await self.eng.reconcile_once()   # 20 sn'lik tur tam onay anına denk geldi
        self.live_ids.discard(tx_id)
        self.db.x("UPDATE txs SET status='confirmed' WHERE id=?", (tx_id,))
        return {"status": "confirmed", "tx_id": tx_id, "result": res}

    async def buy(self, mint, sol, ctx):
        return await self._race("buy", mint, ctx, {"sig": "b", "tokens": 1000.0, "sol": -sol, "sol_spent": sol,
                                                    "fee": 0.0005, "remaining": 1000.0})

    async def sell(self, mint, tokens, ctx, position_id=None):
        return await self._race("sell", mint, ctx, {"sig": "s", "tokens": 1000.0, "sol": 0.06, "sol_received": 0.06,
                                                     "fee": 0.0005, "remaining": 0.0}, position_id)


def real_engine(tracked):
    cfg, db, eng, tid = setup()
    cfg.update({"brain": {"proven_only": False, "explore_real": True}})
    rnd = random.Random(4)
    eng.brain.model = brain.build_model(rows_for(1500, None, "t10", [0.04 + rnd.gauss(0, 0.05) for _ in range(30)]))
    eng.__class__ = type("RealEngine", (eng.__class__,), {"real_mode": property(lambda self: True)})
    ex = RaceExec(db, tracked)
    ex.eng = eng
    eng.ex = ex
    eng.wallet_balance = 5.0
    return cfg, db, eng, tid, ex


async def test_buy_race():
    for tracked in (False, True):
        print(f"{1 if not tracked else 2}) Gerçek alım onaylanırken mutabakat turu ({'yeni yürütücü: live_ids' if tracked else 'eski yürütücü: işlem kimliği bildirilmez'})")
        cfg, db, eng, tid, ex = real_engine(tracked)
        s, sid = sig(db, tid, 1500, mint=("R1" if tracked else "R0") + "R" * 42)
        random.seed(5)
        ok = await eng._brain_buy(db.trader(tid), s, sid, None)
        row = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
        poss = db.q("SELECT * FROM positions WHERE book='live' AND real=1")
        check("alım başarılı sayıldı", ok is True)
        check("sinyal 'opened' (exec_failed değil)", row["brain_action"] == "opened" and row["brain_reason"] is None)
        check("tek gerçek pozisyon", len(poss) == 1)
        check("sahte 'başarısız' uyarısı yok", not any("başarısız" in m for m, _ in eng.tg.sent))
        if tracked:
            check("mutabakat gönderimi süren işleme dokunmadı", ex.resolved == [])
        else:
            check("(eski yol) mutabakat uyguladı, motor yine de doğru raporladı", len(ex.resolved) == 1)


async def test_sell_race():
    print("3) Gerçek satış onaylanırken mutabakat uyguladı -> elle kapatma 'Kapatıldı' der, pozisyon bir kez kapanır")
    cfg, db, eng, tid, ex = real_engine(False)
    pid = db.insert_position(book="live", real=1, policy="exp:t10", trader_id=tid, mint="S" * 44, symbol="SEL",
                             opened_ts=time.time() - 300, entry_price_sol=0.00005, cost_sol=0.05, tokens=1000.0,
                             arm_state="{}", last_mark_sol=0.05)
    msg = await eng.manual_close(pid)
    p = db.position(pid)
    check("'Kapatıldı' (eskiden 'Şu an satılamadı')", msg == "Kapatıldı")
    check("pozisyon kapandı, gelir yazıldı", p["status"] == "closed" and abs((p["proceeds_sol"] or 0) - 0.06) < 1e-9)
    check("tek çıkış mesajı", sum(1 for m, _ in eng.tg.sent if m.startswith("<b>Satış")) == 1)


async def test_cancel():
    print("4) trader_exited: sadece bu alımdan SONRAKİ tam satış engeller (eskiden küme hiç boşalmıyordu)")
    cfg, db, eng, tid = setup()
    rnd = random.Random(4)
    eng.brain.model = brain.build_model(rows_for(1500, None, "t10", [0.04 + rnd.gauss(0, 0.05) for _ in range(30)]))
    mint = "C" * 44
    s, sid = sig(db, tid, 1500, mint=mint)
    eng.cancel[(tid, mint)] = s["ts"] - 3600   # trader bu token'ı bir saat önce tamamen satmıştı (önceki bölüm)
    random.seed(5)
    ok = await eng._brain_buy(db.trader(tid), s, sid, None)
    check("önceki bölümün satışı yeni alımı engellemez", ok is True)
    mint2 = "D" * 44
    s2, sid2 = sig(db, tid, 1500, mint=mint2)
    eng.cancel[(tid, mint2)] = s2["ts"] + 1     # biz girerken trader sattı
    random.seed(5)
    await eng._brain_buy(db.trader(tid), s2, sid2, None)
    row = db.one("SELECT brain_reason FROM signals WHERE id=?", (sid2,))
    check("girerken tamamen sattıysa girilmez (trader_exited)", row["brain_reason"] == "trader_exited")
    from fomokiller.engine import label
    check("trader_exited etiketi var", label("trader_exited") != "trader_exited")


async def main():
    await test_buy_race()
    await test_sell_race()
    await test_cancel()
    print(f"\nSONUÇ: {len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALANLAR:", FAIL)
        sys.exit(1)


asyncio.run(main())
