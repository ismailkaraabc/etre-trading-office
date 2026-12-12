"""SQLite kayıt defteri. Nakit bakiye ayrıca tutulmaz; pozisyonlardan hesaplanır
(bu sayede tutarsızlık/çift sayım riski olmaz)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    ts REAL, trader TEXT, alert_type TEXT, mint TEXT, symbol TEXT, usd REAL,
    action TEXT, reason TEXT, raw TEXT
);
CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trader TEXT, mint TEXT, symbol TEXT, chain TEXT DEFAULT 'solana',
    status TEXT,                 -- open | closed
    opened_ts REAL, closed_ts REAL,
    ref_price REAL,              -- alert anındaki referans fiyat
    entry_price REAL,            -- bizim simüle fill fiyatımız
    entry_slip_pct REAL,         -- fill vs referans
    latency_sec REAL,            -- alert zamanı -> bizim fill
    tokens REAL, cost_usd REAL,  -- cost = alım tutarı + ücret
    exit_price REAL, proceeds_usd REAL, pnl_usd REAL, exit_reason TEXT,
    exit_requested TEXT,         -- trader_sold vb. (satış beklerken)
    fail_count INTEGER DEFAULT 0,
    last_mark_usd REAL,
    realized_usd REAL DEFAULT 0,     -- kısmi satışlardan (ana para çıkarma) alınan net tutar
    initial_taken INTEGER DEFAULT 0, -- 1 = ana para çıkarıldı, kalan kısım "bedava" tutuluyor
    peak_price REAL,                 -- görülen en yüksek (satış) fiyatı: zirveden düşüş koruması için
    ladder_done INTEGER DEFAULT 0,   -- kaç kademeli kâr alma adımı yapıldı
    max_ratio REAL,                  -- "ne olurdu" analizi: görülen en yüksek toplam değer / maliyet
    min_ratio_pre REAL,              -- ana para çıkarılmadan ÖNCE görülen en düşük toplam değer / maliyet (stop-loss bunu görür)
    min_ratio REAL                   -- tüm süre boyunca en düşük toplam değer / maliyet
);
CREATE INDEX IF NOT EXISTS idx_pos_status ON positions(status);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


class Store:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        if path != ":memory:":
            self.db.execute("PRAGMA journal_mode=WAL")  # GUI okurken bot yazabilsin
        self.db.executescript(SCHEMA)
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(positions)")}
        for name, ddl in (("chain", "TEXT DEFAULT 'solana'"), ("realized_usd", "REAL DEFAULT 0"),
                          ("initial_taken", "INTEGER DEFAULT 0"), ("peak_price", "REAL"),
                          ("ladder_done", "INTEGER DEFAULT 0"), ("max_ratio", "REAL"), ("min_ratio_pre", "REAL"),
                          ("min_ratio", "REAL")):
            if name not in cols:  # eski veritabanı -> göç
                self.db.execute(f"ALTER TABLE positions ADD COLUMN {name} {ddl}")
        self.db.commit()

    # -- events -----------------------------------------------------------
    def claim_event(self, a: dict, ts: float) -> bool:
        """Event daha önce görülmediyse kaydeder ve True döner (tekrar işlemeyi önler)."""
        try:
            self.db.execute(
                "INSERT INTO events(event_id, ts, trader, alert_type, mint, symbol, usd, action, reason, raw)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    a["eventId"], ts, (a.get("trader") or "").lower(), a.get("alertType"),
                    a.get("tokenAddress"), a.get("token"), a.get("usdValue"),
                    "received", None, json.dumps(a),
                ),
            )
            self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def set_event_result(self, event_id: str, action: str, reason: str | None = None):
        self.db.execute("UPDATE events SET action=?, reason=? WHERE event_id=?", (action, reason, event_id))
        self.db.commit()

    # -- positions --------------------------------------------------------
    def open_positions(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM positions WHERE status='open' ORDER BY id").fetchall()

    def open_position_for(self, mint: str, chain: str = "solana"):
        return self.db.execute(
            "SELECT * FROM positions WHERE status='open' AND mint=? AND chain=?", (mint, chain)
        ).fetchone()

    def last_stop_ts(self, mint: str, chain: str = "solana") -> float | None:
        r = self.db.execute("SELECT MAX(closed_ts) AS t FROM positions WHERE status='closed' AND exit_reason='stop_loss'"
                            " AND mint=? AND chain=?", (mint, chain)).fetchone()
        return r["t"]

    def last_closed_ts(self, mint: str, chain: str = "solana") -> float | None:
        r = self.db.execute(
            "SELECT MAX(closed_ts) AS t FROM positions WHERE status='closed' AND mint=? AND chain=?", (mint, chain)
        ).fetchone()
        return r["t"]

    def insert_position(self, **kw) -> int:
        cols = ",".join(kw)
        q = ",".join("?" for _ in kw)
        cur = self.db.execute(f"INSERT INTO positions({cols}, status) VALUES ({q}, 'open')", tuple(kw.values()))
        self.db.commit()
        return cur.lastrowid

    def close_position(self, pid: int, ts: float, exit_price: float, proceeds: float, reason: str):
        row = self.db.execute("SELECT cost_usd, COALESCE(realized_usd,0) AS realized FROM positions WHERE id=?", (pid,)).fetchone()
        self.db.execute(
            "UPDATE positions SET status='closed', closed_ts=?, exit_price=?, proceeds_usd=?,"
            " pnl_usd=?, exit_reason=? WHERE id=?",
            (ts, exit_price, proceeds + row["realized"], proceeds + row["realized"] - row["cost_usd"], reason, pid),
        )
        self.db.commit()

    def update(self, pid: int, **kw):
        sets = ",".join(f"{k}=?" for k in kw)
        self.db.execute(f"UPDATE positions SET {sets} WHERE id=?", (*kw.values(), pid))
        self.db.commit()

    # -- accounting -------------------------------------------------------
    def cash(self, start_balance: float) -> float:
        r = self.db.execute(
            "SELECT COALESCE(SUM(CASE WHEN status='open' THEN cost_usd - COALESCE(realized_usd,0) ELSE 0 END),0) AS open_cost,"
            " COALESCE(SUM(CASE WHEN status='closed' THEN pnl_usd ELSE 0 END),0) AS realized"
            " FROM positions"
        ).fetchone()
        return start_balance + r["realized"] - r["open_cost"]

    def realized_since(self, ts: float) -> float:
        r = self.db.execute(
            "SELECT COALESCE(SUM(pnl_usd),0) AS p FROM positions WHERE status='closed' AND closed_ts>=?", (ts,)
        ).fetchone()
        return r["p"]

    # -- meta (küçük kalıcı ayarlar; ör. son kapsam kontrolü zamanı) ------
    def get_meta(self, key: str, default: str | None = None) -> str | None:
        r = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_meta(self, key: str, value: str):
        self.db.execute("INSERT INTO meta(key, value) VALUES (?,?)"
                         " ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        self.db.commit()

    def event_seen_near(self, trader: str, symbol: str, ts: float, tol_sec: float = 600.0) -> bool:
        """Bu trader/token için ts'e yakın (± tol_sec) işlenmiş bir alarm var mı?"""
        r = self.db.execute(
            "SELECT 1 FROM events WHERE trader=? AND symbol=? AND ABS(ts-?)<=? LIMIT 1",
            (trader.lower(), symbol, ts, tol_sec),
        ).fetchone()
        return r is not None
