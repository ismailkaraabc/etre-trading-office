"""12 Ekim akşam: (1) GeckoTerminal kaynağı (FOMO dışı aday cüzdanlar), (2) ön eleme zincir geçmişinin kopya puanına
katılması (havuza eklenmeden önceki işlemler), (3) liderlik tablosundan FOMO takipçi sayısının saklanması.
Çalıştırma: python tests/test_discover_v8.py   (proje kökünden)
"""
import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import profile as prof  # noqa: E402
from fomokiller import scout  # noqa: E402
from test_brain import check, OK, FAIL, setup  # noqa: E402


def trade(w, kind, usd):
    return {"attributes": {"tx_from_address": w, "kind": kind, "volume_in_usd": str(usd)}}


def test_pure():
    print("1) GeckoTerminal saf kurallar")
    cfg, db, eng, tid = setup()
    items = scout.gt_items({"data": [trade("A", "buy", 300), {"attributes": {"kind": "buy"}}, None, trade("B", "sell", 50)]})
    check("işlem listesi okunur, bozuk satır atlanır", [i["wallet"] for i in items] == ["A", "B"])
    check("bozuk cevap: boş", scout.gt_items(None) == [] and scout.gt_items({"success": False}) == [])
    p1 = [trade("A", "buy", 300), trade("A", "sell", 500), trade("B", "buy", 150), trade("SKIP", "buy", 900)]
    p1 += [trade("BOT", "buy", 100) for _ in range(13)]
    p2 = [trade("A", "buy", 250), trade("C", "buy", 400)]
    out = scout.gt_candidates([("X", scout.gt_items({"data": p1})), ("Y", scout.gt_items({"data": p2}))], cfg, {"SKIP"})
    ws = [c["wallet"] for c in out]
    check("iki havuzda alıcı önce gelir", ws[0] == "A" and out[0]["hits"] == 2 and out[0]["tokens"] == ["X", "Y"])
    check("$200 altı alım aday değil", "B" not in ws)
    check("bir havuzda 12'den çok işlem = bot, aday değil", "BOT" not in ws)
    check("havuzdaki / dışlanan cüzdan aday değil", "SKIP" not in ws)
    check("tek havuzlu aday da var", "C" in ws)
    relay = next(iter(scout.GT_IGNORE))
    out = scout.gt_candidates([("Z", scout.gt_items({"data": [trade(relay, "buy", 5000)]}))], cfg, set())
    check("FOMO aktarıcısı aday olmaz", out == [])


async def test_scout_source():
    print("2) GeckoTerminal kaynağı (sahte HTTP)")
    cfg, db, eng, tid = setup()
    cfg.update({"scout": {"gt_pools": 1}})
    asked = []

    async def http_get(url, params, headers):
        asked.append(url)
        if url.endswith("/trending_pools"):
            return {"data": [{"attributes": {"address": "SHALLOW", "name": "S / SOL", "reserve_in_usd": "5000"}},
                             {"attributes": {"address": "DEEP", "name": "D / SOL", "reserve_in_usd": "90000"}}]}
        return {"data": [trade("NEWW", "buy", 500)]}
    sc = scout.Scout(cfg, db, None, None, None, None, None, lambda: None, http_get=http_get)
    rep = {}
    out = await sc._gt_candidates(rep, set())
    check("sığ havuz atlanır, derin havuzun işlemleri okunur", any("/pools/DEEP/trades" in u for u in asked)
          and not any("SHALLOW" in u for u in asked))
    check("aday döner", [c["wallet"] for c in out] == ["NEWW"] and rep.get("gt_cands") == 1)

    async def down(url, params, headers):
        return {"success": False, "message": "HTTP 429"}
    sc.http_get = down
    rep = {}
    check("erişim yoksa boş + not", await sc._gt_candidates(rep, set()) == [] and "429" in rep.get("gt_note", ""))
    cfg.update({"scout": {"gt_pools": 0}})
    check("gt_pools 0 = kapalı", await sc._gt_candidates({}, set()) == [])
    check("kaynak etiketi", scout.source_group("oto-gt") == "GeckoTerminal")


def test_hist():
    print("3) Ön eleme geçmişi kopya puanına katılır")
    cfg, db, eng, tid = setup()
    prof.ensure_schema(db)
    now = time.time()
    w = db.trader(tid)["wallet"]
    db.x("UPDATE traders SET added_ts=? WHERE id=?", (now - 3600, tid))
    swaps = [{"ts": now - 5 * 3600, "side": "buy", "mint": "H1".ljust(44, "h"), "usd": 100.0, "price_usd": 0.01},
             {"ts": now - 4 * 3600, "side": "sell", "mint": "H1".ljust(44, "h"), "usd": 250.0, "price_usd": 0.025,
              "fraction": 1.0},
             {"ts": now - 600, "side": "buy", "mint": "H2".ljust(44, "h"), "usd": 100.0, "price_usd": 0.01},
             {"ts": now - 300, "side": "swap?", "mint": "H3".ljust(44, "h"), "usd": 1.0}]
    check("geçerli satırlar saklanır", prof.store_hist(db, w, swaps) == 3)
    check("tekrar saklama çoğaltmaz", prof.store_hist(db, w, swaps) == 3
          and db.one("SELECT COUNT(*) c FROM hist_swaps")["c"] == 3)
    by, since = eng.kopya.load_episodes(now)
    eps = by.get(tid) or []
    check("eklenmeden önceki al-sat bölüm olarak sayılır", any(e["m"].startswith("H1") and e["end"] for e in eps))
    check("eklendikten sonraki geçmiş satırı sayılmaz (sinyal tablosu zaten var)", not any(e["m"].startswith("H2") for e in eps))
    sc = __import__("fomokiller.kopya", fromlist=["score"]).score(eps, {}, since, now, 7)
    check("bölümün getirisi puanda (+%150)", sc["n"] == 1 and abs(sc["roi"] - 1.5) < 1e-9)
    db.x("UPDATE traders SET active=0 WHERE id=?", (tid,))
    by, _ = eng.kopya.load_episodes(now)
    check("havuzdan çıkarılan cüzdanın geçmişi okunmaz", not by.get(tid))


def test_followers():
    print("4) FOMO takipçi sayısı saklanır")
    cfg, db, eng, tid = setup()
    db.db.executescript(scout.LEADER_SCHEMA)
    lb = [{"handle": "a", "followers": 1234, "wallets": {"solana": "WA"}},
          {"handle": "b", "followers": None, "wallets": {"solana": "WB"}},
          {"handle": "c", "followers": 50, "wallets": {}},
          {"handle": "d", "followers": True, "wallets": {"solana": "WD"}}]
    check("yalnız sayı + cüzdanı olanlar", scout.store_followers(db, lb, "liderlik-7d") == 1)
    r = db.one("SELECT * FROM trader_followers WHERE wallet='WA'")
    check("satır doğru", r["followers"] == 1234 and r["src"] == "liderlik-7d")
    scout.store_followers(db, [{"handle": "a", "followers": 2000, "wallets": {"solana": "WA"}}], "liderlik-30d")
    check("güncellenir", db.one("SELECT followers FROM trader_followers WHERE wallet='WA'")["followers"] == 2000)
    from fomokiller import analysis
    check("gruplar", analysis.crowd_bucket(None) == "takipçi bilinmiyor" and analysis.crowd_bucket(9999) == "<10 bin"
          and analysis.crowd_bucket(10000) == "10–40 bin" and analysis.crowd_bucket(40000) == "≥40 bin")


async def main():
    test_pure()
    await test_scout_source()
    test_hist()
    test_followers()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
