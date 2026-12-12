"""Lab 1: bölümler (kendi geçmişi), replay (canlı kural mumlarla), karar puanı, spearman, karne (sahte canlı DB ile)."""
import sqlite3
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import lab1
from etre.arsiv import Arsiv
from etre.ayar import Ayar
from etre.kaynak import CanliDB

# ---- bölümler
rows = [
    {"trader_id": 1, "mint": "A", "side": "buy", "usd": 100, "px": 1.0, "fraction": None, "ts": 100},
    {"trader_id": 1, "mint": "A", "side": "sell", "usd": 150, "px": 1.5, "fraction": 1.0, "ts": 200},
    {"trader_id": 1, "mint": "B", "side": "buy", "usd": 50, "px": 2.0, "fraction": None, "ts": 300},
    {"trader_id": 1, "mint": "B", "side": "sell", "usd": 20, "px": 1.6, "fraction": 0.5, "ts": 400},
    {"trader_id": 1, "mint": "C", "side": "buy", "usd": 10, "px": 1.0, "fraction": None, "ts": 500},   # toz
    {"trader_id": 1, "mint": "D", "side": "buy", "usd": 100, "px": 1.0, "fraction": None, "ts": 600},
    {"trader_id": 1, "mint": "D", "side": "sell", "usd": 5000, "px": 2.0, "fraction": 1.0, "ts": 700},  # fazla satış: sınırlanır
]
eps = lab1.episodes(rows)
check("4 bölüm", len(eps) == 4)
A = next(e for e in eps if e["m"] == "A")
check("A kapandı 1.5x", A["end"] == 200 and abs(A["sell"] - 150) < 1e-9)
B = next(e for e in eps if e["m"] == "B")
check("B açık, yarısı satıldı", B["end"] is None and abs(B["rem"] - 0.5) < 1e-9 and abs(B["sell"] - 20) < 1e-9)
D = next(e for e in eps if e["m"] == "D")
check("fazla satış gördüğümüz alımla sınırlı", abs(D["sell"] - 200) < 1e-9)
sc = lab1.own_score(eps, {"B": 1.0}, 0, 10000, 7)
check("own_score n (toz hariç) = 3", sc["n"] == 3)
check("own usd", abs(sc["usd"] - (50 + (20 + 0.5 * 25 * 1.0 - 50) + 100)) < 1e-6)
check("fs_med", sc["fs_med"] == 100)

# ---- replay
def candles(prices, t0=1000):
    return [{"ts": t0 + i * 60, "o": p, "h": p * 1.01, "l": p * 0.99, "c": p, "v": 1} for i, p in enumerate(prices)]

r = lab1.replay_episode(1000, 1.0, candles([1.0, 1.1, 1.2, 1.6, 1.4, 1.3]), [], 0.0, 0.0, 0.0)
check("replay: 1,5x merdiven sonra süre", r and r["reason"] in ("max_hold_time",) and r["ret"] > 0)
r = lab1.replay_episode(1000, 1.0, candles([1.0, 0.9, 0.8, 0.65, 0.5]), [], 0.0, 0.0, 0.0)
check("replay: stop %30 (açılış eşiğin altındaysa açılıştan)", r and r["reason"] == "stop_loss" and -0.36 < r["ret"] <= -0.30)
r = lab1.replay_episode(1000, 1.0, candles([1.0, 1.05, 1.1, 1.1]), [(1000 + 150, 1.0, 1.08)], 0.0, 0.0, 0.0)
check("replay: trader sattı", r and r["reason"] == "trader_sold" and abs(r["ret"] - 0.08) < 1e-6)
r = lab1.replay_episode(1000, 1.0, candles([1.0, 1.02] + [1.12] * 2 + [1.12] * 400), [], 0.0, 0.0, 0.0)
check("replay: süreli kâr hedefi (6 sa +%10)", r and r["reason"] == "age_tp")
r = lab1.replay_episode(1000, 1.0, candles([1.0] * 3 + [0.75] * 70), [], 0.0, 0.0, 0.0)
check("replay: süreli stop (1 sa −%20)", r and r["reason"] == "age_sl")
r = lab1.replay_episode(1000, 1.0, candles([1.0, 1.0]), [], 0.03, 0.025, 0.01)
check("replay: giriş farkı + makas + ücret negatif", r and r["ret"] < -0.05)
check("replay: mum yok -> None", lab1.replay_episode(1000, 1.0, [], [], 0, 0) is None)

# ---- karar puanı
w = {"twin": 0.45, "own": 0.25, "replay": 0.15, "consistency": 0.10, "activity": 0.05}
tw = {"n": 10, "mean": 0.10, "ex_best": 0.05, "days_pos": 4, "days": 5}
own = {"n": 10, "roi": 0.2, "ex_best": 0.1, "usd": 500, "fs_med": 600}
p, k, why = lab1.karar_puani(tw, own, {"n": 8, "mean": 0.05}, 2.0, w)
check("iyi trader aday", k == "aday" and p >= 62)
p2, k2, _ = lab1.karar_puani({"n": 0, "days": 0, "days_pos": 0}, own, None, 2.0, w)
check("yalnız kendi geçmişiyle aday olmaz", k2 == "izle" and p2 < p)
p3, k3, _ = lab1.karar_puani({"n": 12, "mean": -0.2, "ex_best": -0.25, "days_pos": 0, "days": 4}, {"n": 0}, None, 0.5, w)
check("kötü ikiz çıkar", k3 == "çıkar" and p3 < 45)
p4, k4, _ = lab1.karar_puani({"n": 1}, {"n": 1}, None, 0.0, w)
check("veri yok nötr 50", k4 == "veri yok" and p4 == 50.0)
own_fast = dict(own, fs_med=30)
p5, _, why5 = lab1.karar_puani(tw, own_fast, None, 2.0, w)
check("hızlı satış cezası", p5 < p and any("hızlı" in x for x in why5))
check("spearman +1", abs(lab1.spearman([1, 2, 3, 4, 5], [2, 4, 6, 8, 10]) - 1) < 1e-9)
check("spearman −1", abs(lab1.spearman([1, 2, 3, 4, 5], [5, 4, 3, 2, 1]) + 1) < 1e-9)
check("spearman az veri None", lab1.spearman([1, 2], [2, 1]) is None)

# ---- karne (sahte canlı DB)
d = tempfile.mkdtemp()
dbp = Path(d) / "fomo.db"
c = sqlite3.connect(dbp)
c.executescript("""
CREATE TABLE traders (id INTEGER PRIMARY KEY, handle TEXT, wallet TEXT, source TEXT, added_ts REAL, active INTEGER DEFAULT 1, removed_ts REAL, removed_code TEXT);
CREATE TABLE signals (id INTEGER PRIMARY KEY, ts REAL, received_ts REAL, trader_id INTEGER, side TEXT, mint TEXT, symbol TEXT, usd REAL,
  trader_price_usd REAL, fraction REAL, source TEXT, lag REAL, chase_pct REAL, liq REAL, mcap REAL, age_min REAL, holders INTEGER,
  organic REAL, launchpad TEXT, bs5m REAL, consensus INTEGER, brain_action TEXT, brain_reason TEXT);
CREATE TABLE positions (id INTEGER PRIMARY KEY, book TEXT, real INTEGER DEFAULT 0, trader_id INTEGER, mint TEXT, symbol TEXT, status TEXT,
  opened_ts REAL, closed_ts REAL, cost_sol REAL, last_mark_sol REAL, realized_sol REAL, pnl_sol REAL, exit_reason TEXT, chase_pct REAL,
  trader_usd REAL, signal_id INTEGER, policy TEXT, fee_paid_sol REAL, rent_sol REAL);
CREATE TABLE lab_arms (pid INTEGER, arm TEXT, st TEXT, held REAL, realized REAL, done INTEGER, ret REAL, exit_ts REAL, reason TEXT, q INTEGER);
CREATE TABLE hist_swaps (wallet TEXT, ts REAL, side TEXT, mint TEXT, usd REAL, px REAL, fraction REAL);
CREATE TABLE kopya_life (trader_id INTEGER PRIMARY KEY, state TEXT, since REAL, reason TEXT, until REAL, anchor REAL);
CREATE TABLE kopya_px (mint TEXT PRIMARY KEY, px REAL, ts REAL);
CREATE TABLE candles (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL, PRIMARY KEY (mint, ts));
CREATE TABLE path_status (mint TEXT PRIMARY KEY, first_ts REAL, done_until REAL, complete INTEGER, fails INTEGER);
CREATE TABLE sig_marks (signal_id INTEGER PRIMARY KEY, ts REAL, leg TEXT, status TEXT);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE cashflows (id INTEGER PRIMARY KEY, ts REAL, sig TEXT, kind TEXT, sol REAL, units REAL, npu REAL, sol_usd REAL, mode TEXT, note TEXT);
CREATE TABLE nav_history (ts REAL, mode TEXT, nav REAL, units REAL, npu REAL, sol_usd REAL);
CREATE TABLE txs (id INTEGER PRIMARY KEY, ts REAL, kind TEXT, position_id INTEGER, mint TEXT, sig TEXT, status TEXT, applied INTEGER, ctx TEXT, result TEXT, fee_sol REAL, error TEXT);
""")
now = time.time()
c.execute("INSERT INTO traders(id, handle, wallet, source, added_ts) VALUES (1,'ali','W1','oto-gt',?)", (now - 5 * 86400,))
c.execute("INSERT INTO traders(id, handle, wallet, source, added_ts) VALUES (2,'veli','W2','oto-gt',?)", (now - 5 * 86400,))
c.execute("INSERT INTO kopya_life VALUES (1,'onayli',?, 'lab', NULL, ?)", (now - 86400, now - 86400))
sid = 0
for i in range(8):
    t = now - (6 - i * 0.5) * 86400
    sid += 1
    c.execute("INSERT INTO signals(id, ts, received_ts, trader_id, side, mint, usd, trader_price_usd) VALUES (?,?,?,1,'buy',?,200,1.0)", (sid, t, t, f"M{i}"))
    sid += 1
    c.execute("INSERT INTO signals(id, ts, received_ts, trader_id, side, mint, usd, trader_price_usd, fraction) VALUES (?,?,?,1,'sell',?,260,1.3,1.0)", (sid, t + 600, t + 600, f"M{i}"))
    c.execute("INSERT INTO positions(id, book, trader_id, mint, status, opened_ts, cost_sol, last_mark_sol, policy, signal_id) VALUES (?,?,1,?,?,?,0.05,0.05,'lab',?)",
              (100 + i, "lab", f"M{i}", "closed", t + 5, sid - 1))
    c.execute("INSERT INTO lab_arms VALUES (?, 'cl_split', '{}', 0, 0, 1, ?, ?, 'trader_sold', 1)", (100 + i, 0.08 if i % 3 else -0.02, t + 700))
    for k in range(30):
        c.execute("INSERT OR IGNORE INTO candles VALUES (?,?,?,?,?,?,1)", (f"M{i}", int(t) + k * 60, 1.0 + k * 0.01, 1.01 + k * 0.01, 0.99 + k * 0.01, 1.0 + k * 0.01))
c.execute("INSERT INTO hist_swaps VALUES ('W2', ?, 'buy', 'H1', 300, 1.0, NULL)", (now - 6 * 86400,))
c.execute("INSERT INTO hist_swaps VALUES ('W2', ?, 'sell', 'H1', 240, 0.8, 1.0)", (now - 6 * 86400 + 900,))
c.commit()
c.close()
cfg = Ayar(Path(d) / "s.json", Path(d) / "nofomo.json")
ar = Arsiv(Path(d) / "a.db")
L = lab1.Lab1(cfg, ar, CanliDB(dbp))
k = L.karne()
check("karne 2 trader", len(k) == 2)
ali = next(r for r in k if r["handle"] == "ali")
check("ali ikiz 8 sonuç", ali["twin"]["n"] == 8 and ali["twin"]["mean"] > 0)
check("ali kendi 8 bölüm +%30", ali["own"]["n"] == 8 and abs(ali["own"]["roi"] - 0.3) < 1e-6)
check("ali aday", ali["karar"] == "aday" and ali["state"] == "onayli")
veli = next(r for r in k if r["handle"] == "veli")
check("veli hist_swaps bölümü (eklenmeden önce)", veli["own"]["n"] == 1 and veli["own"]["roi"] < 0)
check("karne arşive yazıldı", ar.one("SELECT COUNT(*) n FROM lab1_karne")["n"] == 2)
rep = L.replay_trader(1, 14)
check("replay 8 giriş mumla", rep["n"] == 8 and rep["cover"] == 8)
check("replay trader satışı ile kapanır", rep["reasons"].get("trader_sold") == 8)
n = L.collect({"jup": {"limited": 1, "price_fail": 0}, "summary": {"health": {"rpc_per_hour": 500}}})
check("collect ölçüm yazdı", n > 0 and ar.seri_son("l1.lab_open") is not None and ar.seri_son("sys.rpc_h", "helius")[1] == 500)
# doğrulama: 7 gün önce karne satırı ekle
ar.x("INSERT INTO lab1_karne(ts, trader_id, handle, puan, karar) VALUES (?,1,'ali',80,'aday')", (now - 7 * 86400,))
ar.x("INSERT INTO lab1_karne(ts, trader_id, handle, puan, karar) VALUES (?,2,'veli',20,'çıkar')", (now - 7 * 86400,))
for t2 in range(3, 8):
    ar.x("INSERT INTO lab1_karne(ts, trader_id, handle, puan, karar) VALUES (?,?,?,?,'izle')", (now - 7 * 86400, t2, f"t{t2}", 50 + t2))
check("doğrulama az veri None", L.validate(7) is None)
ar.close()
bitir()
