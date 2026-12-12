"""Kadro yöneticisinin ikinci kaynağı (kazanan token ortakları) ve liderlik penceresi dönüşümü. Ağ yok, para yok.
Çalıştırma: python tests/test_sources.py   (proje kökünden)
"""
import asyncio
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fomokiller import profile as prof  # noqa: E402
from fomokiller import scout  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from fomokiller.db import DB  # noqa: E402

OK, FAIL = [], []


def check(name, cond):
    (OK if cond else FAIL).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name)


def setup(**over):
    d = Path(tempfile.mkdtemp())
    cfg = Settings(d / "s.json")
    cfg.update({"scout": {"holder_min_cost_usd": 1000}})
    cfg.update(over)
    db = DB(d / "t.db")
    prof.ensure_schema(db)
    return cfg, db


def position(db, mint, sym, ratio, age_h=5):
    tid = db.add_trader("x" + mint[:3], (mint + "W" * 44)[:44])
    db.insert_position(book="shadow", trader_id=tid, mint=mint, symbol=sym, opened_ts=time.time() - age_h * 3600,
                       entry_price_sol=1e-4, cost_sol=0.1, tokens=1000.0, last_mark_sol=0.1, max_ratio=ratio)


def H(handle, wallet, cost, pnl, dev=False):
    return {"handle": handle, "wallet": {"solana": wallet} if wallet else {}, "costBasisUsd": cost, "pnlUsd": pnl,
            "isDev": dev}


def test_winners():
    print("1) Kazanan token seçimi")
    cfg, db = setup()
    position(db, "A" * 44, "AAA", 4.0)
    position(db, "B" * 44, "BBB", 2.5)
    position(db, "C" * 44, "CCC", 1.6)           # yeterince yükselmemiş
    position(db, "D" * 44, "DDD", 9.0, age_h=72)  # pencere dışı (48 sa)
    w = scout.winner_tokens(db, cfg)
    check("sadece son 48 sa'de ≥2x olanlar, en büyük önce", [x["symbol"] for x in w] == ["AAA", "BBB"])
    scout.mark_queried(db, "A" * 44)
    check("sahipleri okunan token 7 gün tekrar seçilmez", [x["symbol"] for x in scout.winner_tokens(db, cfg)] == ["BBB"])


def test_filter():
    print("2) Sahiplerden aday süzme")
    cfg, _ = setup()
    a, b = {"mint": "A" * 44, "symbol": "AAA"}, {"mint": "B" * 44, "symbol": "BBB"}
    got = [(a, [H("iyi", "W1", 5000, 900), H("kucuk", "W2", 300, 500), H("zararda", "W3", 5000, -10),
                H("dev", "W4", 9000, 9000, dev=True), H("cuzdansiz", None, 5000, 100), H("havuzda", "W5", 5000, 100),
                H("iki", "W6", 2000, 50)]),
           (b, [H("iki", "W6", 1500, 70)])]
    c = scout.holder_candidates(got, cfg, skip={"W5"})
    names = [x["handle"] for x in c]
    check("küçük giriş, zararda, geliştirici, cüzdansız ve havuzdaki elendi", set(names) == {"iyi", "iki"})
    check("iki kazananda görünen önce", names[0] == "iki" and c[0]["hits"] == 2 and c[0]["tokens"] == ["AAA", "BBB"])


class Api:
    def __init__(self, credits=150000):
        self.calls, self.held, self.credits_left = [], [], credits

    async def leaderboard(self, win, limit):
        self.calls.append(win)
        return [{"handle": "Lider", "wallets": {"solana": "LIDER" + "1" * 39}, "pnlUsd": 1e6}]

    async def holders(self, mint):
        self.held.append(mint)
        return [H("Ortak", "ORTAK" + "1" * 39, 3000, 800)]


class Feed:
    def solana_activity(self, hours):
        return []


def screened():
    async def screen(w, source, handle):
        screen.sources.append((handle, source))
        return {"verdict": "ok", "verdict_tr": "uygun", "young_share": 0.1, "n_age": 10, "style_tr": "swing",
                "last_buy_ts": time.time() - 600, "buys_per_day": 5, "mints": 10, "style": "swing", "reasons": [], "med_hold_min": 60,
                "med_mcap": 2e6, "rt_pf": 1.5, "rt_n": 6, "copyable_per_day": 2}
    screen.sources = []
    return screen


async def test_research():
    print("3) Araştırma turu: iki kaynak, kredi koruması, pencere dönüşümü")
    cfg, db = setup(scout={"pool_max": 50})
    position(db, "A" * 44, "AAA", 3.0)
    sent = []

    async def notify(text, buttons=None, silent=False):
        sent.append(text)
    scr = screened()
    sc = scout.Scout(cfg, db, Api(), Feed(), scr, notify, lambda: None, lambda: None)
    rep = await sc.run("test", force=True)
    check("kazanan token'ın sahipleri okundu", sc.api.held == ["A" * 44] and rep["holder_tokens"] == 1)
    check("ortak önce, sonra liderlik incelendi", [h for h, _ in scr.sources] == ["Ortak", "Lider"])
    o = db.trader_by_handle("Ortak")
    check("ortak 'oto-ortak' kaynağıyla eklendi", o is not None and o["source"] == "oto-ortak")
    check("liderlikten gelen de eklendi", db.trader_by_handle("Lider") is not None)
    check("rapor sade: eklenen sayısı ve isimler (14 Ekim, kaynak ayrıntısı panelde)", "Havuz güncellendi</b> · +2" in sent[-1]
          and "Ortak" in sent[-1] and "Lider" in sent[-1] and sent[-1].count("\n") <= 3)
    rep = await sc.run("test", force=True)
    check("aynı token ikinci turda tekrar okunmadı", sc.api.held == ["A" * 44] and rep["holder_tokens"] == 0)
    await sc.run("test", force=True)
    await sc.run("test", force=True)
    check("liderlik penceresi 7d → 30d → all → 7d", sc.api.calls == ["7d", "30d", "all", "7d"])
    cfg2, db2 = setup()
    position(db2, "Z" * 44, "ZZZ", 5.0)
    sc2 = scout.Scout(cfg2, db2, Api(credits=1000), Feed(), screened(), notify, lambda: None, lambda: None)
    rep2 = await sc2.run("test", force=True)
    check("FOMO kredisi azsa sahipler okunmaz (not düşülür)", not sc2.api.held and "kredisi az" in rep2.get("holder_note", ""))


async def main():
    test_winners()
    test_filter()
    await test_research()
    print(f"\n{len(OK)} geçti, {len(FAIL)} başarısız")
    if FAIL:
        print("BAŞARISIZ:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
