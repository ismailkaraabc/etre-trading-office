"""SQLite kayıt defteri. Tüm tutarlar SOL cinsindendir (dolar karşılıkları sol_usd_* ile hesaplanır).

İki defter (book):
  shadow = her takip edilen trader'ın HER alımı kendi bağımsız kâğıt pozisyonunu açar (kasa/limit yok) -> karne
  live   = sadece canlı kadronun işlemleri; kasa ve risk limitleri uygulanır. SİM modunda kâğıt, CANLI modda gerçek.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS traders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    handle TEXT, wallet TEXT UNIQUE,
    tier TEXT DEFAULT 'bench',          -- live | bench | cooldown
    tier_since REAL, cooldown_until REAL, last_proposed REAL,
    source TEXT, added_ts REAL, active INTEGER DEFAULT 1, note TEXT
);
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT UNIQUE, ts REAL, received_ts REAL, trader_id INTEGER, side TEXT, mint TEXT, symbol TEXT,
    usd REAL, trader_price_usd REAL, fraction REAL, source TEXT, lag REAL, chase_pct REAL,
    shadow_action TEXT, shadow_reason TEXT, live_action TEXT, live_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_sig_ts ON signals(ts);
CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book TEXT, trader_id INTEGER, mint TEXT, symbol TEXT, status TEXT,
    opened_ts REAL, closed_ts REAL, signal_ts REAL, latency REAL, chase_pct REAL, trader_price_usd REAL,
    entry_price_sol REAL, tokens REAL, cost_sol REAL, realized_sol REAL DEFAULT 0, last_mark_sol REAL,
    proceeds_sol REAL, pnl_sol REAL, exit_reason TEXT, exit_requested TEXT, fail_count INTEGER DEFAULT 0,
    initial_taken INTEGER DEFAULT 0, ladder_done INTEGER DEFAULT 0, peak_price_sol REAL,
    max_ratio REAL, min_ratio REAL, sol_usd_open REAL, sol_usd_close REAL,
    real INTEGER DEFAULT 0, entry_sig TEXT, exit_sigs TEXT, last_quote_ts REAL
);
CREATE INDEX IF NOT EXISTS idx_pos_status ON positions(status, book);
CREATE TABLE IF NOT EXISTS roster_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, trader_id INTEGER,
    old TEXT, new TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS txs (                -- gerçek işlem defteri: göndermeden ÖNCE yazılır
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL, kind TEXT, position_id INTEGER, mint TEXT, sig TEXT UNIQUE, last_valid INTEGER,
    status TEXT,                                 -- sending | confirmed | failed | expired | unknown
    applied INTEGER DEFAULT 0, ctx TEXT, result TEXT, error TEXT, fee_sol REAL, updated_ts REAL
);
CREATE TABLE IF NOT EXISTS trader_bt (trader_id INTEGER PRIMARY KEY, ts REAL, n INTEGER, avg REAL, med REAL, win REAL,
    pf REAL, ex_top REAL, lcb REAL, total REAL);
"""

MIGRATIONS = {  # tablo -> {sütun: tip}; eski veritabanına eksik sütunlar eklenir
    # x30/x60/x300: dolumumuzdan X sn sonra aynı token'ları SATSAYDIK gelen SOL / ödenen SOL - 1 (%, teklif bazlı,
    # iki yönlü fiyat etkisi dahil, ücret/kira hariç) -> "avantaj masrafı karşılıyor mu" sorusunun ölçülen cevabı
    "signals": {"d30": "REAL", "d60": "REAL", "d300": "REAL", "fill_tokens": "REAL", "fill_size": "REAL",
                "consensus": "INTEGER", "d_base": "TEXT", "mcap": "REAL", "liq": "REAL", "holders": "INTEGER",
                "age_min": "REAL", "organic": "REAL", "top_pct": "REAL", "pc5m": "REAL", "bs5m": "REAL",
                "launchpad": "TEXT", "x30": "REAL", "x60": "REAL", "x300": "REAL",
                "is_sus": "INTEGER", "verified": "INTEGER", "mint_auth_off": "INTEGER",
                # ek çıkış anları (strategy.EXIT_MARKS_SEC): 2 / 10 / 30 dk'da satsaydık (girilen sinyaller)
                "x120": "REAL", "x600": "REAL", "x1800": "REAL",
                # v5 beyin kararı: opened | skipped, neden, seçilen yöntem
                "brain_action": "TEXT", "brain_reason": "TEXT", "brain_arm": "TEXT",
                # karar anındaki durum (alım büyüklüğü x token yaşı); öğrenme bunu kullanır
                "brain_cell": "TEXT"},
    "positions": {"consensus": "INTEGER", "exit_vs_trader_pct": "REAL", "rent_sol": "REAL DEFAULT 0",
                  "fee_paid_sol": "REAL DEFAULT 0",
                  # trader'ın kısmi satışından henüz satmadığımız (parça ücrete değmeyecek kadar küçük) birikmiş oran
                  "mirror_pending": "REAL DEFAULT 0",
                  # çıkış politikası (strategy v4): follow = seçilen trader (30 dk, %90+ satışta çık) | quick = gözlem
                  # | mirror = birebir kopya defteri (sadece trader satınca)
                  "policy": "TEXT",
                  # birebir defter: trader'ın bu alımı ($), 90 sn içindeki emir toplamı ($), sinyal kaydı
                  "trader_usd": "REAL", "order_usd": "REAL", "signal_id": "INTEGER",
                  # birebir defter: son fiyatın alındığı an (fiyatı kaybolan/ölmüş token'lar karnede eski değerle
                  # kârda görünmesin)
                  "mark_ts": "REAL",
                  # v5: canlı defter pozisyonunun yöntem durumu (zirve, kademe, trader satış birikimi) - brain.arm_step
                  "arm_state": "TEXT"},
    # a_/b_: trader'ın penceresinin ilk ve ikinci yarısındaki backtest ortalaması (tutarlılık testi)
    "trader_bt": {"a_n": "INTEGER", "a_avg": "REAL", "b_n": "INTEGER", "b_avg": "REAL"},
    # kadro yöneticisi: ne zaman / neden çıkarıldı (pasif olanlar bir süre sonra yeniden aday olabilir; bot olamaz)
    "traders": {"removed_ts": "REAL", "removed_code": "TEXT"},
}
INDEXES = """
CREATE INDEX IF NOT EXISTS idx_pos_trader ON positions(trader_id, mint, status);
CREATE INDEX IF NOT EXISTS idx_sig_trader ON signals(trader_id, ts);
CREATE INDEX IF NOT EXISTS idx_sig_mint ON signals(mint, side, received_ts);
CREATE INDEX IF NOT EXISTS idx_sig_tms ON signals(trader_id, mint, side, ts);
CREATE INDEX IF NOT EXISTS idx_tx_status ON txs(status);
-- 8 Ekim: canlı/gözlem pozisyonlarının 10 sn'lik değer izi (ratio = şimdi satılsa net / maliyet; q=1 gerçek teklif,
-- 0 orta fiyat). Ölçüm: 30 dk içindeki her çıkış kuralı (1,5x'te sat, 15 dk, iz süren stop) kendi fiyatlarımızla
-- yeniden oynatılabilsin. Kararı değiştirmez.
CREATE TABLE IF NOT EXISTS pos_marks (pid INTEGER, ts REAL, ratio REAL, q INTEGER);
CREATE INDEX IF NOT EXISTS idx_pos_marks ON pos_marks(pid, ts);
"""


class DB:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = None if str(path) == ":memory:" else str(path)
        self._tl = threading.local()
        self._main = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        if str(path) != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        for table, cols in MIGRATIONS.items():
            have = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})")}
            for name, ddl in cols.items():
                if name not in have:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
        self.db.executescript(INDEXES)
        self.db.commit()

    @property
    def db(self) -> sqlite3.Connection:
        """Bağlantı: thread_conn() içindeki iş parçacığında kendi bağlantısı, diğer her yerde ana bağlantı."""
        c = getattr(self._tl, "conn", None)
        return c if c is not None else self._main

    @db.setter
    def db(self, conn: sqlite3.Connection):
        self._main = conn

    @contextmanager
    def thread_conn(self):
        """15 Ekim: arka plan iş parçacığı için ayrı bağlantı - uzun sorgular olay döngüsünün bağlantısını kilitlemez."""
        if not self.path or getattr(self._tl, "conn", None) is not None:
            yield
            return
        c = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        self._tl.conn = c
        try:
            yield
            c.commit()
        finally:
            self._tl.conn = None
            c.close()

    def q(self, sql: str, args=()) -> list[sqlite3.Row]:
        return self.db.execute(sql, args).fetchall()

    def one(self, sql: str, args=()):
        return self.db.execute(sql, args).fetchone()

    def x(self, sql: str, args=()) -> int:
        cur = self.db.execute(sql, args)
        self.db.commit()
        return cur.lastrowid

    # ------------------------------------------------------------------ traders
    def traders(self, active_only=True) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM traders" + (" WHERE active=1" if active_only else "") + " ORDER BY id")

    def trader(self, tid: int):
        return self.one("SELECT * FROM traders WHERE id=?", (tid,))

    def trader_by_wallet(self, wallet: str):
        return self.one("SELECT * FROM traders WHERE wallet=?", (wallet,))

    def trader_by_handle(self, handle: str):
        return self.one("SELECT * FROM traders WHERE lower(handle)=lower(?) AND active=1", (handle,))

    def add_trader(self, handle: str, wallet: str, source: str = "manual", tier: str = "bench") -> int:
        row = self.trader_by_wallet(wallet)
        if row:
            self.x("UPDATE traders SET active=1, handle=COALESCE(?, handle) WHERE id=?", (handle or None, row["id"]))
            return row["id"]
        return self.x("INSERT INTO traders(handle, wallet, tier, tier_since, source, added_ts) VALUES (?,?,?,?,?,?)",
                      (handle, wallet, tier, time.time(), source, time.time()))

    def set_tier(self, tid: int, tier: str, reason: str, cooldown_until: float | None = None):
        old = self.trader(tid)["tier"]
        self.x("UPDATE traders SET tier=?, tier_since=?, cooldown_until=? WHERE id=?",
               (tier, time.time(), cooldown_until, tid))
        self.x("INSERT INTO roster_log(ts, trader_id, old, new, reason) VALUES (?,?,?,?,?)",
               (time.time(), tid, old, tier, reason))

    # ------------------------------------------------------------------ signals
    def claim_signal(self, s: dict, trader_id: int) -> int | None:
        try:
            return self.x(
                "INSERT INTO signals(uid, ts, received_ts, trader_id, side, mint, symbol, usd, trader_price_usd,"
                " fraction, source, lag) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (s["uid"], s["ts"], time.time(), trader_id, s["side"], s["mint"], s.get("symbol"), s.get("usd"),
                 s.get("trader_price_usd"), s.get("fraction"), s.get("source"), s.get("lag")))
        except sqlite3.IntegrityError:
            return None

    def signal_result(self, sid: int, **kw):
        if sid:
            sets = ",".join(f"{k}=?" for k in kw)
            self.x(f"UPDATE signals SET {sets} WHERE id=?", (*kw.values(), sid))

    # ------------------------------------------------------------------ positions
    def open_positions(self, book: str | None = None) -> list[sqlite3.Row]:
        if book:
            return self.q("SELECT * FROM positions WHERE status='open' AND book=? ORDER BY id", (book,))
        return self.q("SELECT * FROM positions WHERE status='open' ORDER BY id")

    def position(self, pid: int):
        return self.one("SELECT * FROM positions WHERE id=?", (pid,))

    def insert_position(self, **kw) -> int:
        kw.setdefault("status", "open")
        cols = ",".join(kw)
        return self.x(f"INSERT INTO positions({cols}) VALUES ({','.join('?' * len(kw))})", tuple(kw.values()))

    def update(self, pid: int, **kw):
        sets = ",".join(f"{k}=?" for k in kw)
        self.x(f"UPDATE positions SET {sets} WHERE id=?", (*kw.values(), pid))

    def close_position(self, pid: int, proceeds_net: float, reason: str, sol_usd: float | None, sig: str | None = None):
        p = self.position(pid)
        total = proceeds_net + (p["realized_sol"] or 0)
        sigs = json.loads(p["exit_sigs"] or "[]") + ([sig] if sig else [])
        self.x("UPDATE positions SET status='closed', closed_ts=?, proceeds_sol=?, pnl_sol=?, exit_reason=?,"
               " last_mark_sol=0, sol_usd_close=?, exit_sigs=? WHERE id=?",
               (time.time(), total, total - (p["cost_sol"] or 0), reason, sol_usd, json.dumps(sigs), pid))

    # ------------------------------------------------------------------ hesap
    def live_cash(self, start: float, since: float = 0.0) -> float:
        """SİM canlı kasası: başlangıç + kapanan kâr/zarar - açık pozisyonlara bağlanan tutar (kira dahil).
        since: 17 Ekim birebir SİM yeniden başlangıcı - yalnız bu andan sonra açılan sim pozisyonları sayılır."""
        r = self.one("SELECT COALESCE(SUM(CASE WHEN status='open' THEN cost_sol - COALESCE(realized_sol,0) ELSE 0 END),0) oc,"
                     " COALESCE(SUM(CASE WHEN status='closed' THEN pnl_sol ELSE 0 END),0) rp"
                     " FROM positions WHERE book='live' AND real=0 AND opened_ts>=?", (since,))
        return start + r["rp"] - r["oc"]

    def live_today_pnl(self, midnight: float, real: bool | None = None) -> float:
        """Bugün kapanan + şu an açık canlı pozisyonların kâr/zararı (açık zarar da sayılır).
        real verilirse sadece o tür (10 Ekim: canlı modda panel 'Bugün' SİM keşif kârını gerçek kârla topluyordu)."""
        extra, args = "", [midnight]
        if real is not None:
            extra, args = " AND real=?", [midnight, 1 if real else 0]
        closed = self.one("SELECT COALESCE(SUM(pnl_sol),0) p FROM positions WHERE book='live' AND status='closed'"
                          " AND closed_ts>=?" + extra, tuple(args))["p"]
        opened = sum((p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"])
                     + (p["realized_sol"] or 0) - p["cost_sol"] for p in self.open_positions("live")
                     if real is None or bool(p["real"]) == bool(real))
        return closed + min(0.0, opened)

    def last_closed(self, book: str, mint: str, trader_id: int | None = None, reason: str | None = None):
        sql = "SELECT MAX(closed_ts) t FROM positions WHERE status='closed' AND book=? AND mint=?"
        args: list = [book, mint]
        if trader_id is not None:
            sql += " AND trader_id=?"
            args.append(trader_id)
        if reason:
            sql += " AND exit_reason=?"
            args.append(reason)
        return self.one(sql, args)["t"]

    def get_meta(self, k: str, default=None):
        r = self.one("SELECT value FROM meta WHERE key=?", (k,))
        return r["value"] if r else default

    def set_meta(self, k: str, v):
        self.x("INSERT INTO meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (k, str(v)))
