"""Kadro yöneticisi v5 (9 Ekim yeniden tasarım): havuz beyne veri sağlar. Karne (yeni alım/gün, laboratuvara giren
oran, laboratuvar skoru, keşif), çıkarma (boşta / beyin zayıf / kopyalanamıyor / bot, karne koruması), kabul ($1k yok,
sadece bot/hızlı al-sat + hacim), kazanan token ortakları ($100, laboratuvar dahil). Ağ yok, para yok.
Çalıştırma: python tests/test_scout_v5.py   (proje kökünden)
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import profile as prof  # noqa: E402
from fomokiller import scout  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402

DAY = 86400
N = [0]


def env():
    cfg, db, eng, tid0 = setup()
    cfg.update({"copy": {"enabled": False}})   # v5 laboratuvar karnesi yolu (kopya v7 yolu: test_copy.py)
    prof.ensure_schema(db)
    db.set_meta("brain_since", time.time() - 3 * DAY)
    db.x("UPDATE traders SET active=0 WHERE id=?", (tid0,))  # setup'ın trader'ı bu testlerde yok sayılır
    now = time.time()
    for h in range(int(2.5 * 24)):  # bot son günlerde çalışıyordu (saatlik sinyal kapsaması)
        N[0] += 1
        db.claim_signal({"uid": f"u{N[0]}", "ts": now - h * 3600 - 60, "side": "sell", "mint": "UP", "source": "t"}, tid0)
    return cfg, db


def trader(db, h, age_days=10, source="liderlik"):
    tid = db.add_trader(h, (h.upper() + "W" * 44)[:44], source=source)
    db.x("UPDATE traders SET added_ts=? WHERE id=?", (time.time() - age_days * DAY, tid))
    return tid


def buy(db, tid, ts, mint=None, lag=1.0):
    N[0] += 1
    return db.claim_signal({"uid": f"b{N[0]}", "ts": ts, "side": "buy", "mint": mint or f"M{N[0]}", "usd": 100,
                            "source": "t", "lag": lag}, tid)


def lab(db, tid, ts, rets: dict, mint=None):
    pid = db.insert_position(book="lab", policy="lab", trader_id=tid, mint=mint or f"L{ts}{tid}", symbol="L",
                             opened_ts=ts, cost_sol=0.1, tokens=1.0, entry_price_sol=0.1)
    for arm, r in rets.items():
        db.x("INSERT INTO lab_arms(pid, arm, done, ret, reason) VALUES (?,?,1,?,?)",
             (pid, arm, r, None if r is not None else "gap"))
    return pid


def test_board():
    print("1) Karne")
    cfg, db = env()
    now = time.time()
    t = trader(db, "aktif")
    for i in range(10):
        buy(db, t, now - i * 3600, lag=1.0 if i < 8 else 40.0)
    buy(db, t, now - 100, mint="M_rep")
    buy(db, t, now - 50, mint="M_rep")          # aynı token 24 sa içinde: yeni alım değil
    for i in range(6):
        lab(db, t, now - i * 3600, {"t2": 0.10, "t10": 0.30, "tp2": None})
    lab(db, t, now - 7 * 3600, {"t2": 5.0, "t10": 5.0})   # kırpılır (+%200)
    # tp2'nin çoğu 'gap' -> güvenilmez yöntem, karne ortalamasına girmez
    b = scout.brain_board(db, cfg)[t]
    check("yeni alım sayısı (tekrar alım hariç)", b["legs"] == 11)
    check("zamanında gelen yeni alım", b["ontime"] == 9)
    check("laboratuvara giren oranı = lab / zamanında", b["lab"] == 7 and abs(b["rate"] - 7 / 9) < 1e-9)
    check("ortalama: güvenilir yöntemler, +%200 kırpma", b["n"] == 7 and abs(b["mean"] - (6 * 0.2 + 2.0) / 7) < 1e-9)
    check("skor büzülür: ort x n/(n+10)", abs(b["score"] - b["mean"] * 7 / 17) < 1e-9)
    db.insert_position(book="live", policy="exp:t2", trader_id=t, mint="E" * 44, symbol="E", opened_ts=now - 600,
                       status="closed", pnl_sol=0.01, cost_sol=0.05)
    check("keşif işlemleri karnede", scout.brain_board(db, cfg)[t]["exp_n"] == 1)


def test_removal():
    print("2) Çıkarma (v5)")
    cfg, db = env()
    now = time.time()
    idle = trader(db, "bosta")
    buy(db, idle, now - 3 * DAY)
    new = trader(db, "yeni", age_days=1)
    weak = trader(db, "zayif")
    for i in range(16):
        buy(db, weak, now - i * 1800)
        lab(db, weak, now - i * 1800, {"t2": -0.2, "t10": -0.2})
    untr = trader(db, "teklifyok")
    for i in range(12):
        buy(db, untr, now - i * 1800)
    lab(db, untr, now - 100, {"t2": 0.0})
    guard = trader(db, "korunan")
    for i in range(12):
        buy(db, guard, now - i * 1800)
    for i in range(9):
        lab(db, guard, now - i * 1800, {"t2": 0.3})
    ok_t = trader(db, "iyi")
    for i in range(12):
        buy(db, ok_t, now - i * 1800)
        lab(db, ok_t, now - i * 1800, {"t2": 0.01})
    small = trader(db, "kucuk")                 # eski $1k kuralı: v5'te çıkarma nedeni değil
    for i in range(5):
        buy(db, small, now - i * 3600)
    rc = {r["handle"]: r for r in scout.removal_candidates(db, cfg)}
    check("boşta (2 gündür yeni alım yok) çıkarılır", rc.get("bosta", {}).get("code") == "idle")
    check("yeni eklenen korunur", "yeni" not in rc)
    check("beyin karnesi zayıf (16 sonuç, skor ≤ −%5) çıkarılır", rc.get("zayif", {}).get("code") == "weak")
    check("kopyalanamıyor (12 yeni alımın 1'i laboratuvara) çıkarılır", rc.get("teklifyok", {}).get("code") == "untradable")
    check("iyi trader ve küçük alımcı çıkarılmaz (v5'te $1k kuralı yok)", "iyi" not in rc and "kucuk" not in rc)
    for i in range(30):   # 42 yeni alımın 9'u laboratuvarda (%21 < %30) ama karne pozitif
        buy(db, guard, now - i * 1200 - 10)
    rc2 = {r["handle"]: r for r in scout.removal_candidates(db, cfg)}
    check("koruma olmasa kopyalanamaz sayılırdı (oran < %30)", scout.brain_board(db, cfg)[guard]["rate"] < 0.3)
    check("karnesi pozitif (≥8 sonuç) kopyalanamaz diye çıkarılmaz", "korunan" not in
          {r["handle"] for r in scout.removal_candidates(db, cfg)})
    cfg.update({"scout": {"idle_days": 0}})
    check("idle_days 0 → boşta kuralı kapalı", "bosta" not in {r["handle"] for r in scout.removal_candidates(db, cfg)})


def test_no_uptime():
    print("3) Bilgisayar kapalıydı: kimse boşta sayılmaz")
    cfg, db = env()
    db.x("DELETE FROM signals")
    t = trader(db, "x")
    check("kapsama yoksa boşta yok", not [r for r in scout.removal_candidates(db, cfg) if r["code"] == "idle"])


def test_accept():
    print("4) Kabul (v5)")
    cfg, db = env()
    now = time.time()
    base = {"verdict": "bad", "style": "swing", "buys_per_day": 5, "mints": 10, "last_buy_ts": now - 3600,
            "rt_n": 10, "rt_pf": 0.3, "young_share": 0.9, "n_age": 10, "copyable_per_day": 0}
    check("yumuşak şartlar (küçük/yeni token, kendi PF, $1k) engellemez", scout.accept(base, cfg, now)[0])
    check("bot reddedilir", not scout.accept({**base, "style": "bot"}, cfg, now)[0])
    check("hızlı al-sat reddedilir", not scout.accept({**base, "style": "scalp"}, cfg, now)[0])
    check("az alım reddedilir", scout.accept({**base, "buys_per_day": 1}, cfg, now) == (False, "az alım yapıyor"))
    check("az çeşit token reddedilir", not scout.accept({**base, "mints": 2}, cfg, now)[0])
    check("son 2 günde alımı yok reddedilir", not scout.accept({**base, "last_buy_ts": now - 3 * DAY}, cfg, now)[0])
    check("veri az reddedilir", not scout.accept({**base, "verdict": "thin"}, cfg, now)[0])


def test_holders():
    print("5) Kazanan token ortakları")
    cfg, db = env()
    t = trader(db, "a")
    db.insert_position(book="lab", policy="lab", trader_id=t, mint="W" * 44, symbol="WIN", opened_ts=time.time() - 3600,
                       cost_sol=0.1, max_ratio=3.0)
    check("laboratuvardaki kazanan token da sayılır", [w["mint"] for w in scout.winner_tokens(db, cfg)] == ["W" * 44])
    hs = [{"wallet": {"solana": "S" * 44}, "handle": "s", "costBasisUsd": 150, "pnlUsd": 40},
          {"wallet": {"solana": "Z" * 44}, "handle": "z", "costBasisUsd": 50, "pnlUsd": 40}]
    out = scout.holder_candidates([({"mint": "W" * 44, "symbol": "WIN"}, hs)], cfg, set())
    check("$100+ ile giren kârdaki ortak aday ($1k şartı yok), $50 değil", [c["handle"] for c in out] == ["s"])


def main():
    test_board()
    test_removal()
    test_no_uptime()
    test_accept()
    test_holders()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
