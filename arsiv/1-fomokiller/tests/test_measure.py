"""Ölçüm katmanı (11 Ekim): sinyal türleri, mum getirileri (giriş = sinyal dakikası kapanışı, ölü token -%100,
ölçülemeyenler satır olarak), likiditeye göre kalibrasyon, sabit segment taraması, aday -> ileriye dönük doğrulama,
fiyat yolu öncelik sırası. Ağ yok. Çalıştırma: python tests/test_measure.py   (proje kökünden, PYTHONIOENCODING=utf-8)
"""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fomokiller import analysis, measure  # noqa: E402
from fomokiller import brain  # noqa: E402
from fomokiller.db import DB  # noqa: E402
from fomokiller.paths import PathRecorder  # noqa: E402
from test_brain import check, OK, FAIL  # noqa: E402

T0 = 1_790_000_000 - 1_790_000_000 % 60   # dakika başı


def test_legs():
    print("1) Sinyal türleri")
    s = [{"id": 1, "ts": 0, "trader_id": 1, "mint": "A", "side": "buy", "trader_price_usd": 1.0},
         {"id": 2, "ts": 60, "trader_id": 1, "mint": "A", "side": "buy", "trader_price_usd": 0.7},
         {"id": 3, "ts": 120, "trader_id": 1, "mint": "A", "side": "sell", "trader_price_usd": 0.8},
         {"id": 4, "ts": 600, "trader_id": 1, "mint": "A", "side": "buy", "trader_price_usd": 1.2},
         {"id": 5, "ts": 90000, "trader_id": 1, "mint": "A", "side": "buy", "trader_price_usd": 2.0},
         {"id": 6, "ts": 60, "trader_id": 2, "mint": "A", "side": "buy", "trader_price_usd": 0.7}]
    L = measure.legs(s)
    check("ilk alım / ek alım / satış", L[1]["leg"] == "first" and L[2]["leg"] == "add" and L[3]["leg"] == "sell")
    check("ek alım fiyatı ilk alıma oranla (düşüşte 0,7x), süre dk", abs(L[2]["rel_first"] - 0.7) < 1e-9
          and L[2]["since_first_min"] == 1 and L[2]["leg_no"] == 2 and not L[2]["sold_between"])
    check("arada sattı → satıp geri alma", L[4]["sold_between"] == 1 and abs(L[4]["rel_first"] - 1.2) < 1e-9)
    check("24 sa sonra yeniden ilk alım (engine._first_leg ile aynı)", L[5]["leg"] == "first")
    check("başka trader'ın aynı token alımı kendi bölümü", L[6]["leg"] == "first")


def candles(ts0, closes, step=60):
    return [(ts0 + i * step, c, c * 1.05, c * 0.95, c) for i, c in enumerate(closes)]


def test_marks():
    print("2) Mum ölçümü")
    rows = candles(T0, [1.0] + [1.1] * 40)
    tss = [r[0] for r in rows]
    m = measure.marks(T0 + 10, tss, rows, T0 + 41 * 60, None, T0 + 99999)
    check("giriş = sinyal dakikasının kapanışı", m["entry_src"] == "sig" and m["entry_px"] == 1.0)
    check("10 dk getiri = +%10, 60 dk henüz yok (veri yok)", abs(m["r10"] - 0.1) < 1e-9 and m.get("r60") is None
          and m["status"] == "ok")
    check("en yüksek / en düşük (30 dk)", abs(m["mfe30"] - (1.1 * 1.05 - 1)) < 1e-9 and abs(m["mae30"] - (1.1 * 0.95 - 1)) < 1e-9)
    rows = candles(T0, [1.0, 0.5])                       # sonra 4 saat işlem yok = ölü
    tss = [r[0] for r in rows]
    m = measure.marks(T0 + 5, tss, rows, T0 + 5 * 3600, None, T0 + 99999)
    check("ölü token: işlemsiz STALE_H sonrası -%100 (laboratuvarla aynı)", m["r240"] == -1.0 and m["status"] == "dead"
          and abs(m["r30"] + 0.5) < 1e-9)
    rows = [(T0 - 900, 1, 1, 1, 1.0), (T0 + 900, 1, 1, 1, 1.0)]
    tss = [r[0] for r in rows]
    check("sinyal anında mum yok + veri gelmiş → no_trade (yanlış havuz olabilir)",
          measure.marks(T0 + 5, tss, rows, T0 + 3600, None, T0 + 9999)["status"] == "no_trade")
    rows = [(T0 - 300, 1, 1, 1, 2.0), (T0 + 900, 1, 1, 1, 3.0)]
    tss = [r[0] for r in rows]
    check("likit (çok havuzlu) token: 10 dk içindeki önceki kapanış kabul",
          measure.marks(T0 + 5, tss, rows, T0 + 3600, 500_000, T0 + 9999)["entry_src"] == "prev")


def db_with_data():
    d = Path(tempfile.mkdtemp())
    db = DB(d / "t.db")
    PathRecorder(db)
    db.db.executescript(brain.SCHEMA + brain.LIFE_SCHEMA + measure.SCHEMA)
    return db, d / "t.db"


def add_signal(db, sid, ts, mint, tid=1, side="buy", px=1.0, usd=500):
    db.x("INSERT INTO signals(id, uid, ts, received_ts, trader_id, side, mint, symbol, usd, trader_price_usd, source) "
         "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (sid, f"u{sid}", ts, ts, tid, side, mint, mint[:3], usd, px, "t"))


def test_compute_calib():
    print("3) Hesap + kalibrasyon (veritabanı)")
    db, path = db_with_data()
    now = time.time()
    t0 = int(now - 2 * 86400) // 60 * 60
    for i in range(40):
        mint = f"M{i:02d}" + "x" * 40
        ts = t0 + i * 600 + 5
        add_signal(db, i + 1, ts, mint)
        db.db.executemany("INSERT INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)",
                          [(mint, t0 + i * 600 + k * 60, 1, 1, 1, 1.0 + 0.01 * k, 1) for k in range(0, 40)])
        db.x("INSERT INTO path_status(mint, first_ts, done_until) VALUES (?,?,?)", (mint, ts, ts + 86400 + 120))
        db.x("INSERT INTO token_pools(mint, pool, liq, ts) VALUES (?,?,?,?)", (mint, "p", 50_000, now))
        pid = db.insert_position(book="lab", policy="lab", trader_id=1, mint=mint, symbol="M", opened_ts=ts,
                                 cost_sol=0.1, tokens=1, entry_price_sol=0.1, signal_id=i + 1)
        db.x("INSERT INTO lab_arms(pid, arm, done, ret) VALUES (?,?,1,?)", (pid, "t10", 0.10 - 0.025))
    add_signal(db, 99, t0 + 5, "NOPOOL" + "x" * 38)
    db.x("INSERT INTO path_status(mint, first_ts, fails) VALUES (?,?,3)", ("NOPOOL" + "x" * 38, t0))
    rows = measure.compute(path, now - 3 * 86400, now)
    measure.write(db, rows)
    r = db.one("SELECT * FROM sig_marks WHERE signal_id=1")
    check("satır: 10 dk +%10 (sinyal dk kapanışı 1,00 → 1,10)", abs(r["r10"] - 0.10) < 1e-6 and r["leg"] == "first")
    check("ölçülemeyen sinyal de satır (no_pool)", db.one("SELECT status FROM sig_marks WHERE signal_id=99")["status"] == "no_pool")
    check("24 sa verisi tamam → kesinleşti", r["final"] == 1)
    cal = measure.calibration(path, 0)
    check("kalibrasyon: likidite kovası $20-100k, medyan fark -2,5 puan", abs(cal["buckets"]["$20-100k"]["offset"] + 0.025) < 1e-6)
    check("satıra kendi kovasının maliyeti eklenir", abs(measure.cost_of(cal, 60_000) + 0.025) < 1e-6
          and measure.cost_of({}, None) == measure.DEFAULT_COST)
    check("ikinci geçiş: kesinleşenler yeniden hesaplanmaz", len(measure.compute(path, now - 3 * 86400, now)) == 0)


def rows_for(mints, vals, ts0, leg="first", liq=50_000):
    return [{"mint": m, "ts": ts0 + i, "trader_id": i % 7, "status": "ok", "r10": v, "leg": leg, "pool_liq": liq,
             "usd": 500, "hour": 3, "source": "FOMO ortak", "proven": False, "liq": liq} for i, (m, v) in enumerate(zip(mints, vals))]


def test_stats_watch():
    print("4) Analiz: istatistik, aday, ileriye dönük doğrulama")
    cal = {"buckets": {}, "all": {"offset": 0.0}}
    good = rows_for([f"g{i}" for i in range(80)], [0.05 + (0.02 if i % 2 else -0.02) for i in range(80)], 1000)
    s = analysis.stats(good, 10, cal)
    check("tutarlı kârlı grup geçer (alt sınır, iki yarı, en iyi 5 hariç)", analysis.passes(s, analysis.HIST) and s["mints"] == 80)
    one = rows_for([f"o{i}" for i in range(80)], [5.0] + [-0.02] * 79, 1000)
    check("tek dev işleme dayanan grup geçmez", not analysis.passes(analysis.stats(one, 10, cal), analysis.HIST))
    bad = rows_for([f"b{i}" for i in range(80)], [-0.05 + (0.01 if i % 2 else -0.01) for i in range(80)], 1000)
    check("tutarlı zararlı grup = zararlı", analysis.harmful(analysis.stats(bad, 10, cal)))
    check("kapsam: ölçülemeyenler paydada", analysis.stats(good + [dict(good[0], status="no_trade")], 10, cal)["cover"] < 1)
    check("katalog sabit ve sürümlü", len(analysis.catalog()) == 46 and analysis.SEG_VERSION == "1")
    db, path = db_with_data()
    t = time.time()
    seg = analysis.seg_id("liq", "$20-100k")
    prep = {"rows": good, "cal": cal, "scan": [{"seg": seg, "label": "Likidite: $20-100k", "h": 10, "cand": True,
                                                "harm": False, **s}]}
    ev = analysis.update_watch(db, path, t, prep)["events"]
    check("geçmişte geçen segment ADAY olarak kaydedilir (doğrulandı değil)", ev and ev[0]["kind"] == "new"
          and db.one("SELECT state FROM seg_watch")["state"] == "aday")
    fwd = rows_for([f"f{i}" for i in range(80)], [0.04 + (0.02 if i % 2 else -0.02) for i in range(80)], t + 10)
    ev = analysis.update_watch(db, path, t + 100, dict(prep, rows=good + fwd, scan=[]))["events"]
    check("kayıttan SONRAKİ veride de tuttu → doğrulandı", ev and ev[0]["kind"] == "dogrulandi")
    db.x("UPDATE seg_watch SET state='aday', flagged_ts=?", (t + 5,))
    fwd_bad = rows_for([f"z{i}" for i in range(80)], [-0.03] * 80, t + 10)
    ev = analysis.update_watch(db, path, t + 200, dict(prep, rows=good + fwd_bad, scan=[]))["events"]
    check("kayıttan sonra tutmadı → düştü", ev and ev[0]["kind"] == "dustu")


def test_plan():
    print("5) Fiyat yolu öncelik sırası")
    db, path = db_with_data()
    rec = PathRecorder(db)
    now = time.time()
    add_signal(db, 1, now - 3600, "GAP" + "x" * 41)
    pid = db.insert_position(book="lab", policy="lab", trader_id=1, mint="GAP" + "x" * 41, symbol="G", opened_ts=now - 3600,
                             cost_sol=0.1, tokens=1, entry_price_sol=0.1, status="open")
    db.x("INSERT INTO lab_arms(pid, arm, st) VALUES (?,?,?)", (pid, "tp2", '{"gap": [1, 2]}'))
    add_signal(db, 2, now - 3000, "NEW" + "x" * 41)                         # ilk 30 dk'sı eksik
    add_signal(db, 3, now - 5 * 86400, "OLD" + "x" * 41)                    # geçmiş doldurma
    add_signal(db, 4, now - 3000, "DEAD" + "x" * 40)
    db.x("INSERT INTO path_status(mint, first_ts, fails) VALUES (?,?,3)", ("DEAD" + "x" * 40, now))
    pl = {m[:4]: p for p, m, _, _ in rec.plan(now)}
    check("laboratuvarda mum bekleyen boşluk en önce (0)", pl.get("GAPx") == 0)
    check("ilk 30 dk'sı eksik yeni sinyal (2)", pl.get("NEWx") == 2)
    check("eski sinyal geçmiş doldurmada (5)", pl.get("OLDx") == 5)
    check("havuzu bulunamayan token sorulmaz", "DEAD" not in pl)
    db.x("INSERT INTO path_status(mint, first_ts, done_until) VALUES (?,?,?)", ("NEW" + "x" * 41, now, now - 60))
    check("tamamlanmış aralık tekrar istenmez", "NEWx" not in {m[:4] for _, m, _, _ in rec.plan(now)})
    db.x("INSERT INTO sig_marks(signal_id, ts, mint, status) VALUES (?,?,?,?)", (9, now - 7200, "NEW" + "x" * 41, "no_trade"))
    db.x("INSERT INTO token_pools(mint, pool, ts) VALUES (?,?,?)", ("NEW" + "x" * 41, "p", now - 7200))
    check("sinyal anında mum yok + eski havuz kaydı → havuz yenileme (3)",
          {m[:4]: p for p, m, _, _ in rec.plan(now)}.get("NEWx") == 3)


def main():
    test_legs()
    test_marks()
    test_compute_calib()
    test_stats_watch()
    test_plan()
    print(f"\n{len(OK)} geçti, {len(FAIL)} kaldı")
    if FAIL:
        print("KALAN:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
