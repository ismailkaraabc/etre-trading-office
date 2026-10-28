"""KOPYA SİSTEMİ (v7, 11 Ekim akşam): trader seçimi (kendi işlemleri), 2x'te yarısı + kademeler, trader'ın satış
oranını kopyalama, %50 felaket stop'u, süre sınırı yok, ısınma tutarı, askı (kill switch), kadro yöneticisi uyumu.
Çalıştırma: python tests/test_copy.py   (proje kökünden)
"""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import kopya, scout  # noqa: E402
from fomokiller import profile as prof  # noqa: E402
from fomokiller.config import Settings  # noqa: E402
from test_brain import check, OK, FAIL, setup, sig  # noqa: E402

H = 3600.0
NOW = 2_000_000_000.0


def row(tid, mint, side, usd, ts, px=1.0, frac=None):
    return {"trader_id": tid, "mint": mint, "side": side, "usd": usd, "px": px, "fraction": frac, "ts": ts}


def test_pure():
    print("1) Trader'ın kendi işlemleri: bölüm, puan, onay şartı")
    t0 = NOW - 3 * 86400
    rows = [row(1, "A", "buy", 100, t0), row(1, "A", "buy", 100, t0 + 30),            # ekleme alımı aynı bölüm
            row(1, "A", "sell", 150, t0 + 600, px=1.5, frac=0.5), row(1, "A", "sell", 150, t0 + 900, px=1.5, frac=1.0),
            row(1, "B", "buy", 100, t0 + 50), row(1, "B", "sell", 40, t0 + 70, px=0.4, frac=None),
            row(1, "C", "buy", 100, t0 + 100, px=2.0),                                    # açık: 50 token
            row(1, "D", "buy", 100, t0 + 200), row(1, "D", "sell", None, t0 + 300, frac=None),  # taşıdı: bilinmiyor
            row(1, "E", "sell", 100, t0 + 5)]                                             # alımı görülmemiş satış
    eps = kopya.episodes(rows)
    a = next(e for e in eps if e["m"] == "A")
    check("bölüm: ekleme alımı aynı bölümde, iki satış toplanır, tam satışta kapanır",
          a["buy"] == 200 and a["sell"] == 300 and a["end"] == t0 + 900 and a["fs"] == t0 + 600)
    check("alımı görülmemiş satış bölüm açmaz", not any(e["m"] == "E" for e in eps))
    check("tutarı bilinmeyen tam satış bölümü 'bilinmiyor' kapatır", next(e for e in eps if e["m"] == "D")["unknown"])
    since = NOW - 7 * 86400
    check("açık bölümün fiyatı istenir (2 sa'ten eski)", kopya.open_mints(eps, since, NOW) == ["C"])
    sc = kopya.score(eps, {"C": 3.0}, since, NOW, 7)   # C: 50 token x $3 = $150 → +%50
    check("puan: A +%50, B −%60, C (açık, bugünkü fiyat) +%50 → ort +%13; D sayılmaz",
          sc["n"] == 3 and abs(sc["roi"] - (0.5 - 0.6 + 0.5) / 3) < 1e-9 and sc["n_open"] == 1)
    check("en iyi hariç = (−60 + 50)/2", abs(sc["ex_best"] - (-0.6 + 0.5) / 2) < 1e-9)
    check("$ kârı: +100 −60 +50", abs(sc["usd"] - 90) < 1e-9)
    check("ilk satış medyanı (kapanmış bölümler): 600 sn ve 20 sn → 310", sc["fs_med"] == 310)
    sc0 = kopya.score(eps, {}, since, NOW, 7)
    check("fiyatı olmayan açık bölüm değersiz sayılır (elinde batık tutan kârlı görünmez)",
          abs(sc0["roi"] - (0.5 - 0.6 - 1.0) / 3) < 1e-9)
    # 13 Ekim gece: aldığından fazla satan (önceden elinde / transferle gelen token) — yalnız görülen alımın payı sayılır
    ov = kopya.episodes([row(4, "F", "sell", 30, t0 - 60, px=1.0, frac=0.3),           # önceden elindeydi (bölüm açmaz)
                         row(4, "F", "buy", 100, t0, px=1.0),                            # 100 token aldı
                         row(4, "F", "sell", 500, t0 + 600, px=2.0, frac=0.5),           # cüzdanın yarısı = 250 token
                         row(4, "F", "sell", 500, t0 + 900, px=2.0, frac=1.0)])          # kalan 250 token
    f = ov[0]
    check("transferle gelen token'ların satışı sayılmaz: 100 token x 2$ = 200$ (1000$ değil)",
          abs(f["sell"] - 200) < 1e-9 and f["end"] == t0 + 900)
    cl = kopya.episodes([row(5, "G", "buy", 100, t0, px=1.0), row(5, "G", "sell", 75, t0 + 60, px=1.5, frac=0.5),
                         row(5, "G", "sell", 75, t0 + 90, px=1.5, frac=1.0)])
    check("temiz bölüm aynen sayılır (150$)", abs(cl[0]["sell"] - 150) < 1e-9)
    nopx = kopya.episodes([row(6, "H", "buy", 100, t0, px=1.0), {**row(6, "H", "sell", 300, t0 + 60, frac=1.0), "px": None}])
    check("satış fiyatı yoksa eski hesap (tutar aynen)", abs(nopx[0]["sell"] - 300) < 1e-9)
    young = kopya.episodes([row(2, "Y", "buy", 100, NOW - 600)])
    check("yeni (2 sa'ten genç) açık bölüm puana girmez", kopya.score(young, {"Y": 9}, since, NOW, 7)["n"] == 0)
    check("toz alımlar (< $20) sayılmaz", kopya.score(kopya.episodes([row(3, "Z", "buy", 5, t0), row(3, "Z", "sell", 50, t0 + 900)]),
                                                     {}, since, NOW, 7)["n"] == 0)

    cfg = Settings(Path(tempfile.mkdtemp()) / "s.json")
    v8 = kopya.tp_levels(cfg.copy)
    check("v8 varsayılan merdiven: 1,5x'te 2/3 (ana para), 3x/6x yarı, 12x hepsi",
          v8 == [(1.5, 0.6667), (3.0, 0.5), (6.0, 0.5), (12.0, 1.0)]
          and kopya.copy_step(1.49, 0, cfg.copy) is None
          and kopya.copy_step(1.5, 0, cfg.copy) == ("frac", 0.6667, 1, 1.5)
          and kopya.copy_step(3.2, 1, cfg.copy) == ("frac", 0.5, 2, 3.0)
          and kopya.copy_step(12.5, 2, cfg.copy) == ("all", "take_profit")
          and kopya.copy_step(0.5, 1, cfg.copy) == ("all", "stop_loss"))
    check("v8 limit giriş varsayılanı: %1 içinde hemen, değilse trader fiyatı +%1'e inince",
          float(cfg.copy.max_chase_pct) == 1 and float(cfg.copy.chase_wait_pct) == 1)
    cfg.update({"copy": {"tp": [[2, 0.5], [4, 0.5], [8, 0.5], [16, 1.0]], "max_chase_pct": 15, "chase_wait_pct": 0}})   # aşağıdaki mekanik testler v7 merdiveniyle yazıldı
    k = cfg.copy
    good = {"n": 20, "roi": 0.3, "ex_best": 0.1, "usd": 500, "fs_med": 900}
    check("şartları geçen trader onaylanır", kopya.qualify(good, k)[0] and "işlem başı +30%" in kopya.qualify(good, k)[1])
    for name, bad, word in (("az işlem", {"n": 5}, "en az"), ("zararda", {"roi": -0.1}, "kârlı değil"),
                            ("tek şanslı işlem", {"ex_best": -0.05}, "şanslı"), ("$ zararda", {"usd": -10}, "kazanmamış"),
                            ("saniyelik al-sat", {"fs_med": 40}, "kopyalanamaz")):
        ok, why = kopya.qualify({**good, **bad}, k)
        check(f"elenir: {name}", not ok and word in why)
    check("min_trades 0 iken veri yoksa çökmez", not kopya.qualify({"n": 0, "roi": None}, type("K", (), {
        "window_days": 7, "min_trades": 0, "min_roi_pct": 0, "require_ex_best": True, "require_usd_profit": True,
        "min_hold_sec": 120})())[0])

    print("2) Çıkış kuralları: 2x yarısı, kademeler, stop, süre yok")
    check("1,9x: bir şey yapma", kopya.copy_step(1.9, 0, k) is None)
    check("2x: kalanın yarısı (kademe 1)", kopya.copy_step(2.0, 0, k) == ("frac", 0.5, 1, 2.0))
    check("2x alındıktan sonra 3x: bekle", kopya.copy_step(3.0, 1, k) is None)
    check("4x: kalanın yarısı (kademe 2)", kopya.copy_step(4.1, 1, k) == ("frac", 0.5, 2, 4.0))
    a = kopya.copy_step(4.5, 0, k)
    check("fiyat 2x'i görmeden 4,5x'e sıçradı: iki kademe birleşir (%75, kademe 2)", a[0] == "frac" and abs(a[1] - 0.75) < 1e-9
          and a[2] == 2)
    check("16x: hepsi (kâr alındı)", kopya.copy_step(16.0, 3, k) == ("all", "take_profit"))
    check("8x'te kademe 3 sonra 20x: hepsi", kopya.copy_step(20.0, 3, k) == ("all", "take_profit"))
    check("değer yarıya indi: hepsi (felaket stop'u)", kopya.copy_step(0.5, 0, k) == ("all", "stop_loss"))
    check("0,55x: tutulur (trader'a güven)", kopya.copy_step(0.55, 0, k) is None)
    check("2x alındıktan sonra 0,5x: kalan da stop'la satılır", kopya.copy_step(0.49, 1, k) == ("all", "stop_loss"))
    cfg.update({"copy": {"stop_pct": 0}})
    check("stop 0 = kapalı", kopya.copy_step(0.05, 0, cfg.copy) is None)
    cfg.update({"copy": {"stop_pct": 50}})
    check("kural metni", "2x'te yarısı; 4x'te kalanın yarısı" in kopya.rules_text(k) and "16x'te hepsi" in kopya.rules_text(k)
          and "süre sınırı yok" in kopya.rules_text(k) and "%50 düşerse" in kopya.rules_text(k))

    print("3) Trader'ın satışını kopyalama")
    check("tamamını sattı (oran yok) → hepsi", kopya.mirror(0, None, 0.1, 0.005) == ("all",))
    check("%95 sattı → hepsi", kopya.mirror(0, 0.95, 0.1, 0.005) == ("all",))
    check("%30 sattı → kalanımızın %30'u", kopya.mirror(0, 0.3, 0.1, 0.005) == ("frac", 0.3))
    check("küçük dilim (%3 x 0,1 SOL < 0,005) birikir", kopya.mirror(0, 0.03, 0.1, 0.005) == ("wait", 0.03))
    a = kopya.mirror(0.03, 0.05, 0.1, 0.005)
    check("birikim + yeni satış eşiği geçince birlikte satılır", a[0] == "frac" and abs(a[1] - (1 - 0.97 * 0.95)) < 1e-6)
    check("birikim %90'ı geçerse hepsi", kopya.mirror(0.8, 0.6, 0.1, 0.005) == ("all",))


def seed_trader(db, tid, good: bool, n=10, t0=None):
    """Trader'ın kendi işlemleri: good → her biri +%50, değilse −%40; ilk satış 10 dk sonra."""
    t0 = t0 or time.time() - 2 * 86400
    for i in range(n):
        m = f"M{tid}x{i:03d}".ljust(44, "z")
        ts = t0 + i * 600
        for side, usd, frac, dt in (("buy", 100, None, 0), ("sell", 150 if good else 60, 1.0, 600)):
            s = {"uid": f"own{tid}-{i}-{side}", "ts": ts + dt, "side": side, "mint": m, "usd": usd, "wallet": "x",
                 "symbol": "X", "fraction": frac, "trader_price_usd": usd / 10000, "source": "chain-ws"}
            db.claim_signal(s, tid)


async def test_roster():
    print("4) Kadro: onay, sınırda gidip gelme, askı (kill switch), havuzdan çıkan")
    cfg, db, eng, tid = setup()
    cfg.update({"copy": {"tp": [[2, 0.5], [4, 0.5], [8, 0.5], [16, 1.0]], "max_chase_pct": 15, "chase_wait_pct": 0, "select": "own"}})
    k = eng.kopya
    bad = db.add_trader("kotu", "B" * 44)
    seed_trader(db, tid, True)
    seed_trader(db, bad, False)
    ev = await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("kârlı trader onaylandı, zararlı izleniyor", k.approved(tid) and not k.approved(bad)
          and k.state(bad) == kopya.IZLENIYOR and [x["tid"] for x in ev] == [tid])
    check("olay metni: kadroya girdi + neden", "kadroya girdi" in kopya.Kopya.events_text(ev, {tid: "t1"})
          and "işlem başı +50%" in kopya.Kopya.events_text(ev, {tid: "t1"}))
    check("kadro metni ve tablo", "1 onaylı" in k.roster_text() and k.roster()[0]["handle"] == "t1"
          and k.roster()[0]["state"] == kopya.ONAYLI)
    db.x("UPDATE signals SET usd=50, trader_price_usd=0.005 WHERE trader_id=? AND side='sell'", (tid,))   # artık zararda
    for i in range(kopya.GRACE - 1):
        await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check(f"şart {kopya.GRACE - 1} yenilemede tutmadı: onay sürer (sınırda gidip gelmez)", k.approved(tid))
    k2 = kopya.Kopya(db, cfg)
    check("ardışık sayaç yeniden başlatmada korunur", k2._miss.get(tid) == kopya.GRACE - 1)
    eng.kopya = k = k2
    ev = await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check(f"{kopya.GRACE}. yenilemede onay düşer + olay", not k.approved(tid) and ev and ev[0]["new"] == kopya.IZLENIYOR)
    db.x("UPDATE signals SET usd=150, trader_price_usd=0.015 WHERE trader_id=? AND side='sell'", (tid,))
    await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("yeniden kârlı → yeniden onaylı", k.approved(tid))
    anchor = db.one("SELECT anchor FROM kopya_life WHERE trader_id=?", (tid,))["anchor"]
    for i in range(5):   # bizim kopya sonucumuz: 5 işlem −%50 = −2,5 pozisyon
        db.insert_position(book="live", policy=kopya.POLICY, trader_id=tid, mint=f"Q{i}".ljust(44, "q"), symbol="Q",
                           status="closed", opened_ts=anchor, closed_ts=anchor + 1, cost_sol=0.1, pnl_sol=-0.05,
                           tokens=1.0, entry_price_sol=0.1)
    ev = await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("onaydan beri 5 işlem toplam −2,5 pozisyon → askı", k.state(tid) == kopya.ASKIDA and not k.approved(tid)
          and ev and ev[0]["new"] == kopya.ASKIDA and "askı" in ev[0]["reason"])
    await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("askı süresi bitmeden kârlı olsa da onaylanmaz", k.state(tid) == kopya.ASKIDA)
    db.x("UPDATE kopya_life SET until=? WHERE trader_id=?", (time.time() - 1, tid))
    await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    na = db.one("SELECT anchor FROM kopya_life WHERE trader_id=?", (tid,))["anchor"]
    check("askı bitti → yeniden değerlendirilir, sayaç yeni onaydan (eski zararlar saymaz)", k.approved(tid)
          and na > anchor and k.results(tid, na, False) == [])
    db.x("UPDATE traders SET active=0 WHERE id=?", (tid,))
    check("havuzdan çıkarılan trader'a hemen girilmez", not k.approved(tid))
    ev = await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("yenilemede 'havuzdan çıkarıldı' olayı", ev and ev[0]["reason"] == "havuzdan çıkarıldı")
    db.x("UPDATE traders SET active=1 WHERE id=?", (tid,))
    await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    calls = []

    async def no_price(ms):
        calls.append(ms)
        return {}
    db.claim_signal({"uid": "open1", "ts": time.time() - 3 * H, "side": "buy", "mint": "O" * 44, "usd": 100,
                     "wallet": "x", "symbol": "O", "trader_price_usd": 0.01, "source": "chain-ws"}, tid)
    before = db.one("SELECT ts FROM kopya_score WHERE trader_id=?", (tid,))["ts"]
    ev = await k.refresh(no_price, real=False)
    check("açık işlemlerin fiyatı alınamazsa yenileme ertelenir (batıkları değersiz sayıp herkesi elemesin)",
          calls and ev == [] and db.one("SELECT ts FROM kopya_score WHERE trader_id=?", (tid,))["ts"] == before)
    for i in range(9):
        db.claim_signal({"uid": f"open-p{i}", "ts": time.time() - 3 * H, "side": "buy", "mint": f"P{i}".ljust(44, "p"),
                         "usd": 100, "wallet": "x", "symbol": "P", "trader_price_usd": 0.01, "source": "chain-ws"}, tid)

    async def part_price(ms):   # 10 açık işlemin 5'inin fiyatı geldi (%50 < %60: API sorunu olabilir)
        return {m: 0.01 for m in ms[:5]}
    ev = await k.refresh(part_price, real=False)
    check("fiyatların yarısı eksikse ertelenir (API sorunu olabilir)",
          ev == [] and db.one("SELECT ts FROM kopya_score WHERE trader_id=?", (tid,))["ts"] == before)

    async def most_price(ms):   # 8/10 (%80 ≥ %60): eksikler ölü token sayılır, yenilenir
        return {m: 0.01 for m in ms[:8]}
    await k.refresh(most_price, real=False)
    check("fiyatların %80'i geldiyse yenilenir (eksikler ölü token = değersiz)",
          db.one("SELECT ts FROM kopya_score WHERE trader_id=?", (tid,))["ts"] > before)
    before = db.one("SELECT ts FROM kopya_score WHERE trader_id=?", (tid,))["ts"]
    time.sleep(0.01)

    async def all_price(ms):
        return {m: 0.01 for m in ms}
    await k.refresh(all_price, real=False)
    check("fiyatlar tamamsa yenilenir", db.one("SELECT ts FROM kopya_score WHERE trader_id=?", (tid,))["ts"] > before)
    usd_all = db.one("SELECT usd FROM kopya_score WHERE trader_id=?", (tid,))["usd"]

    async def one_missing(ms):   # 13 Ekim: büyük pozisyonun fiyatı tek turda gelmedi -> değersiz sayılmamalı
        return {m: 0.01 for m in ms if not m.startswith("P0")}
    await k.refresh(one_missing, real=False)
    check("bir turda fiyatı gelmeyen token son bilinen fiyatıyla değerlenir (puan zıplamaz)",
          abs(db.one("SELECT usd FROM kopya_score WHERE trader_id=?", (tid,))["usd"] - usd_all) < 1e-6)
    db.x("UPDATE kopya_px SET ts=? WHERE mint LIKE 'P0%'", (time.time() - kopya.PX_KEEP - 60,))
    await k.refresh(one_missing, real=False)
    check("son fiyat PX_KEEP'ten eskiyse değersiz sayılır",
          db.one("SELECT usd FROM kopya_score WHERE trader_id=?", (tid,))["usd"] < usd_all - 50)

    print("5) Isınma tutarı")
    cfg.update({"copy": {"warmup_trades": 2, "warmup_mult": 0.5}})
    db.x("DELETE FROM positions WHERE policy=?", (kopya.POLICY,))
    db.set_meta("copy_since", time.time() - 10)
    check("ilk işlemler yarım tutar", k.size_mult(False) == 0.5)
    for i in range(2):
        db.insert_position(book="live", policy=kopya.POLICY, trader_id=tid, mint=f"W{i}".ljust(44, "w"), symbol="W",
                           opened_ts=time.time(), cost_sol=0.1, tokens=1.0, entry_price_sol=0.1, status="closed")
    check("ısınma bitti → tam tutar", k.size_mult(False) == 1.0 and k.size_mult(True) == 0.5)

    print("6) Kadro yöneticisi: onaylı korunur, zayıf/değiş-tokuş kendi işlemlerine göre")
    check("onaylı trader otomatik çıkarılmaz (proven_ids)", tid in scout.proven_ids(db))
    prof.ensure_schema(db)
    cfg.update({"scout": {"weak_min_n": 5, "swap_min_n": 5, "protect_days": 0}})
    db.x("UPDATE traders SET added_ts=? WHERE id=?", (time.time() - 30 * 86400, bad))
    rem = {c["id"]: c for c in scout.removal_candidates(db, cfg)}
    check("kendi işlemlerinde zararda (−%40) olan 'karnesi zayıf' çıkarılır", bad in rem and rem[bad]["code"] == "weak"
          and "kendi işlemleri" in rem[bad]["reason"])
    sw = scout.swap_out(db, cfg, 2)
    check("havuz doluyken kendi işlemlerinde en zararlı yer açar, onaylı hariç", [x["id"] for x in sw] == [bad])


async def test_engine():
    print("7) Motor: giriş (onaylı / değil), yönlendirme, ısınma tutarı, mesaj")
    cfg, db, eng, tid = setup()
    cfg.update({"copy": {"tp": [[2, 0.5], [4, 0.5], [8, 0.5], [16, 1.0]], "max_chase_pct": 15, "chase_wait_pct": 0, "select": "own"}})
    cfg.update({"copy": {"warmup_trades": 30, "warmup_mult": 0.5, "conviction_mode": "rel"}, "risk": {"per_trader_max": 10}})
    s, sid = sig(db, tid, 1500, mint="A" * 44)
    await eng._copy_buy(db.trader(tid), s, sid)
    r = db.one("SELECT brain_action, brain_reason FROM signals WHERE id=?", (sid,))
    check("kadroda olmayan trader'a girilmez (not_approved)", r["brain_action"] == "skipped"
          and r["brain_reason"] == "not_approved" and not db.one("SELECT 1 FROM positions WHERE book='live'"))
    db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason, anchor) VALUES (?,?,?,?,?)",
                  (tid, kopya.ONAYLI, time.time(), "test", time.time()))
    db.db.execute("INSERT OR REPLACE INTO kopya_score(trader_id, ts, n, roi, ex_best, usd, ok) VALUES (?,?,?,?,?,?,1)",
                  (tid, time.time(), 20, 0.4, 0.2, 900))
    db.db.commit()
    s, sid = sig(db, tid, 1500, mint="B" * 44)
    ok = await eng._copy_buy(db.trader(tid), s, sid)
    p = db.one("SELECT * FROM positions WHERE book='live' AND mint=?", ("B" * 44,))
    check("onaylı trader: kopya pozisyonu açıldı (policy copy)", ok and p and p["policy"] == kopya.POLICY)
    full = eng.risk(tid).size
    check("ısınma: yarım tutar (asgari tutar tabanıyla)", p and abs((p["cost_sol"] - eng.fee() - eng.rent())
                                                             - max(float(cfg.risk.min_size_sol), round(full * 0.5, 4))) < 1e-6)
    msg = eng.tg.sent[-1][0]
    check("mesaj: Alım + trader'ın 7 günü + ısınma (14 Ekim sade biçim)", msg.startswith("<b>Alım") and "20 işlem"
          in msg and "+40%" in msg and "ısınma" in msg)
    check("sinyal kararı: girdi (kopya)", db.one("SELECT brain_action, brain_arm FROM signals WHERE id=?", (sid,))["brain_arm"]
          == kopya.POLICY)
    s2 = {"uid": "route1", "ts": time.time(), "side": "buy", "mint": "C" * 44, "usd": 900, "wallet": "W" * 44,
          "symbol": "C", "fraction": None, "trader_price_usd": 0.01, "source": "test"}
    await eng.on_signal(s2)
    check("on_signal: ilk alım kopya yoluna gider (beyin değil)",
          db.one("SELECT policy FROM positions WHERE mint=?", ("C" * 44,))["policy"] == kopya.POLICY)
    s3 = dict(s2, uid="route2", ts=time.time())
    await eng.on_signal(s3)
    check("ekleme alımı yeni pozisyon açmaz (not_first)", db.one("SELECT brain_reason FROM signals WHERE uid='route2'")
          ["brain_reason"] == "not_first")
    s_d = dict(s2, uid="dust1", mint="J" * 44, usd=4)
    await eng.on_signal(s_d)
    check("$20'den küçük deneme alımına girilmez (dust)",
          db.one("SELECT brain_reason FROM signals WHERE uid='dust1'")["brain_reason"] == "dust")
    s4 = dict(s2, uid="chase1", mint="D" * 44, trader_price_usd=0.005)   # dolumumuz 0,01$ → %100 pahalı
    await eng.on_signal(s4)
    check("fiyat trader'ınkinden %100 kaçmış → girilmez; tepe kuralı (≥%10): beklemeye de alınmaz ('chase')",
          db.one("SELECT brain_reason FROM signals WHERE uid='chase1'")["brain_reason"] == "chase"
          and not db.one("SELECT 1 FROM positions WHERE mint=?", ("D" * 44,)) and "D" * 44 not in eng._chase_waits)
    eng.cancel[(tid, "D" * 44)] = time.time()   # izlemeyi bitir (trader sattı)
    cfg.update({"copy": {"enabled": False}})
    s5 = dict(s2, uid="route3", mint="E" * 44)
    await eng.on_signal(s5)
    check("kopya kapalıyken beyin yolu (kopya pozisyonu açılmaz)",
          not db.one("SELECT 1 FROM positions WHERE mint=? AND policy=?", ("E" * 44, kopya.POLICY)))
    cfg.update({"copy": {"enabled": True}})

    print("8) Çıkış: 2x'te yarısı, kademe, trader'ı izleme, stop, süre yok")
    pid = p["id"]
    mint = "B" * 44
    check("süreli hedef: 48 saat sonra 1,1x'te satılır (≥%1)", eng._trigger(db.position(pid), 1.1, p["entry_price_sol"] * 1.1,
                                                                        time.time() + 48 * H) == ("age_tp", None))
    t0 = db.position(pid)["opened_ts"]
    tr = lambda r, h: eng._trigger(db.position(pid), r, p["entry_price_sol"] * r, t0 + h * H)
    check("5 saatte +%20 tutulur (hedef yok)", tr(1.2, 5) is None)
    check("6 saatte +%9 tutulur, +%10 satılır", tr(1.09, 6.1) is None and tr(1.10, 6.1) == ("age_tp", None))
    check("12 saatte +%5 satılır, +%4 tutulur", tr(1.05, 12.1) == ("age_tp", None) and tr(1.04, 12.1) is None)
    check("18 saatte +%3 satılır", tr(1.03, 18.1) == ("age_tp", None) and tr(1.02, 18.1) is None)
    check("24 saatte +%1 satılır, zararda tutulur", tr(1.01, 24.1) == ("age_tp", None) and tr(0.97, 24.1) is None)
    check("süreli stop: 50 dk'da -%25 tutulur (yalnız %30 stop)", tr(0.75, 0.83) is None)
    check("1 saatte -%20 satılır, -%19 tutulur", tr(0.80, 1.1) == ("age_sl", None) and tr(0.81, 1.1) is None)
    check("2 saatte -%10 satılır, -%9 tutulur", tr(0.90, 2.1) == ("age_sl", None) and tr(0.91, 2.1) is None)
    check("4 saatte -%5 satılır, -%4 tutulur", tr(0.95, 4.1) == ("age_sl", None) and tr(0.96, 4.1) is None)
    check("30 saatte -%5 satılır", tr(0.95, 30) == ("age_sl", None))
    cfg.update({"copy": {"age_tp": [], "age_sl": []}})
    check("age_tp [] = kapalı: 48 saatte tutulur", tr(1.1, 48) is None)
    check("age_sl [] = kapalı: 48 saatte -%10 tutulur", tr(0.9, 48) is None)
    cfg.update({"copy": {"age_tp": [[6, 10], [12, 5], [18, 3], [24, 1]], "age_sl": [[1, 20], [2, 10], [4, 5]]}})
    eng.jup.mult[mint] = 2.05 / 0.98   # satış teklifi = orta x 0,98 → fiyat katı 2,05
    tok0 = db.position(pid)["tokens"]
    await eng.check()
    q = db.position(pid)
    check("2x: yarısı satıldı, kademe 1, ana para kasada", abs(q["tokens"] - tok0 / 2) < 1e-6 and q["ladder_done"] == 1
          and q["initial_taken"] == 1 and q["realized_sol"] > 0 and q["status"] == "open")
    check("mesaj: Kâr satışı · 2x, ana para çıktı", "Kâr satışı" in eng.tg.sent[-1][0] and "· 2x" in eng.tg.sent[-1][0]
          and "ana para" in eng.tg.sent[-1][0])
    await eng.check()
    check("aynı fiyatta ikinci kez satmaz", abs(db.position(pid)["tokens"] - tok0 / 2) < 1e-6)
    eng.jup.mult[mint] = 4.2 / 0.98
    await eng.check()
    q = db.position(pid)
    check("4x: kalanın yarısı (kademe 2)", abs(q["tokens"] - tok0 / 4) < 1e-6 and q["ladder_done"] == 2)
    s6, sid6 = sig(db, tid, 300, mint=mint, side="sell", frac=0.4)
    await eng._sell(db.trader(tid), s6, sid6)
    q = db.position(pid)
    check("trader %40 sattı → kalanımızın %40'ı satıldı", abs(q["tokens"] - tok0 / 4 * 0.6) < 1e-6
          and (q["mirror_pending"] or 0) == 0)
    check("mesaj: Kısmi satış · trader sattı, biz de", "Kısmi satış" in eng.tg.sent[-1][0]
          and "sattı, biz de" in eng.tg.sent[-1][0])
    cfg.update({"copy": {"mirror_min_sol": 10.0}})
    s7, sid7 = sig(db, tid, 10, mint=mint, side="sell", frac=0.02)
    await eng._sell(db.trader(tid), s7, sid7)
    q = db.position(pid)
    check("küçük kısmi satış birikir (satılmaz)", abs(q["tokens"] - tok0 / 4 * 0.6) < 1e-6 and abs(q["mirror_pending"] - 0.02) < 1e-9)
    cfg.update({"copy": {"mirror_min_sol": 0.005}})
    s8, sid8 = sig(db, tid, 900, mint=mint, side="sell", frac=None)
    await eng._sell(db.trader(tid), s8, sid8)
    q = db.position(pid)
    check("trader tamamını sattı → hepsi satıldı (trader_sold), kârda", q["status"] == "closed"
          and q["exit_reason"] == "trader_sold" and q["pnl_sol"] > 0)
    # stop
    s9, sid9 = sig(db, tid, 1500, mint="F" * 44)
    await eng._copy_buy(db.trader(tid), s9, sid9)
    pf = db.one("SELECT id FROM positions WHERE mint=?", ("F" * 44,))["id"]
    eng.jup.mult["F" * 44] = 0.45 / 0.98
    await eng.check()
    check("değer yarının altına indi → hepsi (stop_loss)", db.position(pf)["status"] == "closed"
          and db.position(pf)["exit_reason"] == "stop_loss")
    # 16x tek seferde
    s10, sid10 = sig(db, tid, 1500, mint="G" * 44)
    await eng._copy_buy(db.trader(tid), s10, sid10)
    pg = db.one("SELECT id FROM positions WHERE mint=?", ("G" * 44,))["id"]
    eng.jup.mult["G" * 44] = 17 / 0.98
    await eng.check()
    check("16x'e sıçradı → hepsi (take_profit)", db.position(pg)["status"] == "closed"
          and db.position(pg)["exit_reason"] == "take_profit")

    print("9) Eski beyin pozisyonları kendi kurallarıyla; ölü pozisyon tavanı doldurmaz; gerçek kısmi satış kaydı")
    old = db.insert_position(book="live", policy="exp:t10", trader_id=tid, mint="H" * 44, symbol="H",
                             opened_ts=time.time() - 700, entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0,
                             arm_state="{}")
    check("exp:t10 hâlâ 10. dakikada kapanır", eng._trigger(db.position(old), 1.0, 0.0001, time.time()) == ("max_hold_time", None))
    db.x("DELETE FROM positions WHERE id=?", (old,))
    for i in range(12):
        db.insert_position(book="live", policy=kopya.POLICY, trader_id=tid, mint=f"Z{i:02d}".ljust(44, "z"), symbol="Z",
                           opened_ts=time.time() - 2 * 86400, entry_price_sol=0.0001, cost_sol=0.5, tokens=1.0, fail_count=6)
    check("satılamayan (5+ başarısız teklif) pozisyonlar sayı/toplam tavanını doldurmaz", eng.risk(tid + 1).block is None)
    db.x("DELETE FROM positions WHERE mint LIKE 'Z%'")
    rp = db.insert_position(book="live", policy=kopya.POLICY, trader_id=tid, mint="R" * 44, symbol="R", real=1,
                            opened_ts=time.time(), entry_price_sol=0.0001, cost_sol=0.05, tokens=500.0, last_mark_sol=0.1,
                            mirror_pending=0.3)
    eng._apply_partial(db.position(rp), 250.0, 0.09, "copy_tp", 0.5, 1)
    q = db.position(rp)
    check("gerçek 2x satışı (apply_tx yolu): kademe 1 + ana para işaretli", q["ladder_done"] == 1 and q["initial_taken"] == 1
          and abs(q["tokens"] - 250) < 1e-9 and abs(q["realized_sol"] - 0.09) < 1e-9)
    eng._apply_partial(db.position(rp), 50.0, 0.01, "partial", 0.2, None)
    check("gerçek kısmi kopya satışı birikimi sıfırlar", (db.position(rp)["mirror_pending"] or 0) == 0)


async def test_impact_retry():
    print("11) Fiyat etkisi: sınır aşılınca bir kez daha teklif, hâlâ yüksekse atla")
    from fomokiller import engine as engmod
    engmod.IMPACT_RETRY_SEC = 0
    cfg, db, eng, tid = setup()
    cfg.update({"copy": {"tp": [[2, 0.5], [4, 0.5], [8, 0.5], [16, 1.0]], "max_chase_pct": 15, "chase_wait_pct": 0, "select": "own"}})
    cfg.update({"risk": {"per_trader_max": 10}})
    db.db.execute("INSERT OR REPLACE INTO kopya_life(trader_id, state, since, reason, anchor) VALUES (?,?,?,?,?)",
                  (tid, kopya.ONAYLI, time.time(), "test", time.time()))
    db.db.execute("INSERT OR REPLACE INTO kopya_score(trader_id, ts, n, roi, ex_best, usd, ok) VALUES (?,?,?,?,?,?,1)",
                  (tid, time.time(), 20, 0.4, 0.2, 900))
    db.db.commit()
    calls = []

    def fake(impacts):
        async def buy(mint, size, low=False):
            calls.append(size)
            return size / 0.0001, {"priceImpactPct": str(impacts[min(len(calls), len(impacts)) - 1])}
        return buy
    eng.jup.buy = fake([0.20, 0.004])   # ilk teklif %20 (kötü rota), ikincisi %0,4
    s, sid = sig(db, tid, 1500, mint="I" * 44)
    ok = await eng._copy_buy(db.trader(tid), s, sid)
    check("ilk teklif %20, ikinci %0,4 → girildi (2 teklif + SİM dolum teklifi)", ok and len(calls) == 3
          and db.one("SELECT 1 FROM positions WHERE book='live' AND mint=?", ("I" * 44,)))
    calls.clear()
    eng.jup.buy = fake([0.20, 0.20])
    s, sid = sig(db, tid, 1500, mint="K" * 44)
    ok = await eng._copy_buy(db.trader(tid), s, sid)
    check("iki teklif de %20 → illiquid atlandı", not ok and len(calls) == 2
          and db.one("SELECT brain_reason FROM signals WHERE id=?", (sid,))["brain_reason"] == "illiquid")
    calls.clear()
    eng.jup.buy = fake([0.001])
    s, sid = sig(db, tid, 1500, mint="L" * 44)
    ok = await eng._copy_buy(db.trader(tid), s, sid)
    check("sınırın altında: tek teklif yeter (+ SİM dolum teklifi)", ok and len(calls) == 2)


def test_tiers():
    print("11) Kademeli onay: az işlem + çok yüksek kâr")
    cfg = Settings(Path(tempfile.mkdtemp()) / "s.json")
    k = cfg.copy
    sc = lambda n, roi, ex, usd=1000, fs=600: {"n": n, "roi": roi, "ex_best": ex, "usd": usd, "fs_med": fs}
    check("varsayılan kademeler", kopya.tiers(k) == [(3, 100.0, 50.0), (5, 50.0, 25.0)])
    ok, why = kopya.qualify(sc(5, 1.16, 0.85), k)
    check("5 işlem, +%116 / en iyi hariç +%85: onaylı (kademeli)", ok and "kademeli" in why)
    check("3 işlem, +%100 / +%50: onaylı", kopya.qualify(sc(3, 1.0, 0.5), k)[0])
    check("3 işlem, +%90: onaysız", not kopya.qualify(sc(3, 0.9, 0.6), k)[0])
    check("4 işlem, +%120 ama en iyi hariç +%40: onaysız", not kopya.qualify(sc(4, 1.2, 0.4), k)[0])
    check("6 işlem, +%60 / +%30: onaylı (5+ kademesi)", kopya.qualify(sc(6, 0.6, 0.3), k)[0])
    check("6 işlem, +%45: onaysız", not kopya.qualify(sc(6, 0.45, 0.3), k)[0])
    check("2 işlem, +%500: onaysız (en az 3)", not kopya.qualify(sc(2, 5.0, 4.0), k)[0])
    check("kademede de $ kârı şart", not kopya.qualify(sc(5, 1.16, 0.85, usd=-5), k)[0])
    check("kademede de ilk satış süresi şart", not kopya.qualify(sc(5, 1.16, 0.85, fs=30), k)[0])
    check("8+ işlemde eski kural (işlem başı >0 yeter)", kopya.qualify(sc(9, 0.05, 0.02), k)[0])
    cfg.update({"copy": {"tiers": []}})
    check("tiers [] = kapalı", not kopya.qualify(sc(5, 1.16, 0.85), cfg.copy)[0])


def test_config():
    print("10) Ayarlar: copy bölümü korunur, panel API'si yazabilir")
    d = Path(tempfile.mkdtemp())
    (d / "s.json").write_text(json.dumps({"copy": {"stop_pct": 40, "bogus": 1}, "brain": {"enabled": True}}), encoding="utf-8")
    cfg = Settings(d / "s.json")
    check("copy.stop_pct dosyadan okunur, bilinmeyen anahtar temizlenir", cfg.copy.stop_pct == 40
          and "bogus" not in cfg.data["copy"] and cfg.copy.tp[0] == [1.5, 0.6667])
    from fomokiller import app
    check("/api/settings copy bölümünü kabul eder", "copy" in app.SETTINGS_SECTIONS)


async def test_lab_select():
    print("12) Seçim kaynağı lab (geleceğe güven): onay bizim lab kopya sonucumuzdan")
    cfg, db, eng, tid = setup()
    k = eng.kopya
    check("varsayılan seçim kaynağı lab, kol copy15s30, en az 5", cfg.copy.select == "lab"
          and cfg.copy.lab_arm == "copy15s30" and int(cfg.copy.lab_min_n) == 5)
    seed_trader(db, tid, False)   # kendi işlemlerinde ZARARDA: eski kuralla onaylanmazdı
    other = db.add_trader("kazanir_kendi", "K" * 44)
    seed_trader(db, other, True)   # kendi işlemlerinde kârlı ama lab sonucu yok
    now = time.time()

    def lab(t, ret, done=True, age=3 * H, held=0.0, realized=0.0, mark=0.0, arm="copy15s30"):
        pid = db.insert_position(book="lab", policy="lab", trader_id=t, mint=f"L{time.time_ns()}".ljust(44, "l")[:44],
                                 symbol="L", status="closed" if done else "open", opened_ts=now - age, cost_sol=0.1,
                                 tokens=1.0, entry_price_sol=0.1, last_mark_sol=mark)
        db.x("INSERT INTO lab_arms(pid, arm, st, held, realized, done, ret) VALUES (?,?,?,?,?,?,?)",
             (pid, arm, "{}", held, realized, 1 if done else 0, ret if done else None))
    for r in (0.3, 0.2, -0.1, 0.1):
        lab(tid, r)
    lab(tid, 0.5, arm="t10")   # başka kol sayılmaz
    await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("4 lab sonucu (< 5): onay yok", not k.approved(tid) and "4 sonuç" in k.scores()[tid]["why"])
    check("kendi kârlı ama lab sonucu olmayan onaylanmaz", not k.approved(other))
    lab(tid, None, done=False, held=1.0, mark=0.11)   # açık, 3 sa: +%10 anlık değer
    lab(tid, None, done=False, age=600, held=1.0, mark=0.01)   # açık ama 10 dk: sayılmaz
    ev = await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    sc = k.scores()[tid]
    check("5. sonuç = 2 sa'ten eski açık pozisyon anlık değeriyle; genç açık sayılmaz",
          sc["n"] == 5 and abs(sc["roi"] - (0.3 + 0.2 - 0.1 + 0.1 + 0.1) / 5) < 1e-9)
    check("kendi işlemlerinde zararda olsa da lab kopyamız kârlı → onaylı + olay", k.approved(tid)
          and ev and ev[0]["tid"] == tid and "lab kopyamız" in ev[0]["reason"])
    for _ in range(4):
        lab(tid, -0.3)
    for _ in range(kopya.GRACE):
        await k.refresh(lambda ms: asyncio.sleep(0, {}), real=False)
    check("lab sonucu zarara dönünce onay düşer", not k.approved(tid) and "kârlı değil" in k.scores()[tid]["why"])
    check("kadro metni lab kuralını anlatır", "laboratuvarda" in k.describe()[1])

    print("13) Huni: az yeni token alan aday alınmaz, havuzda 'yavaş' olan çıkar")
    base = {"verdict": "ok", "style": "swing", "buys_per_day": 10, "mints": 10, "span_days": 5, "last_buy_ts": now}
    check("günde 2 yeni token: kabul", scout.accept(base, cfg)[0])
    ok_, why = scout.accept({**base, "mints": 4, "span_days": 10}, cfg)
    check("günde 0,4 yeni token: ret (lab ölçemez)", not ok_ and "yeni token" in why)
    cfg.update({"scout": {"protect_days": 0}})
    prof.ensure_schema(db)
    fast = db.add_trader("hizli", "F" * 44)
    slow = db.add_trader("yavas", "S" * 44)
    db.x("UPDATE traders SET added_ts=? WHERE id IN (?,?)", (now - 30 * 86400, fast, slow))
    for h in range(int(4 * 24)):   # 4 gün boyunca saatte bir yeni token (izleme kesintisiz)
        db.claim_signal({"uid": f"fast{h}", "ts": now - h * 3600 - 60, "side": "buy", "mint": f"FT{h}".ljust(44, "f"),
                         "usd": 100, "wallet": "F" * 44, "symbol": "F", "trader_price_usd": 0.01, "source": "chain-ws",
                         "lag": 1}, fast)
    db.claim_signal({"uid": "slow1", "ts": now - 3600, "side": "buy", "mint": "SL1".ljust(44, "s"), "usd": 100,
                     "wallet": "S" * 44, "symbol": "S", "trader_price_usd": 0.01, "source": "chain-ws", "lag": 1}, slow)
    rem = {c["id"]: c for c in scout.removal_candidates(db, cfg)}
    check("4 günde 1 yeni token: 'yavaş' çıkar", slow in rem and rem[slow]["code"] == "slow")
    check("saatte bir yeni token alan kalır", fast not in rem)
    check("onaylı trader yavaş olsa da çıkmaz", not any(c["id"] in k.approved_ids() for c in rem.values()))


async def main():
    test_pure()
    await test_lab_select()
    await test_roster()
    await test_engine()
    await test_impact_retry()
    test_config()
    test_tiers()
    print(f"\n{len(OK)} geçti, {len(FAIL)} başarısız")
    if FAIL:
        print("BAŞARISIZ:", *FAIL, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
