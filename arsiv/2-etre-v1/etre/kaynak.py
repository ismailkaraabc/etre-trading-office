"""Canlı sistemi (FomoKiller) SALT-OKUNUR izleyen kaynak katmanı.

İki kanal:
  1. Canlı panelin yerel API'si (GET /api/state): kasa, cüzdan, kadro, açık/kapanan işlemler, sağlık. Anlık ve
     kesin (bakiye bellekte, DB'de yok). 20 sn'de bir çekilir, bellekte tutulur.
  2. Canlı veritabanı (sqlite, mode=ro URI): geçmiş - sinyaller, pozisyonlar, laboratuvar sonuçları, kadro kaydı,
     mumlar, cüzdan geçmişi. Her okuma kendi kısa bağlantısıyla (WAL: yazanı engellemez, uzun okuma yapılmaz).
Hiçbir yazma yok. Etre canlı sisteme yalnız müdür onaylı bir öneriyle ve app.canli_ayar_uygula üzerinden dokunur.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import time
from pathlib import Path

log = logging.getLogger("kaynak")

REASONS = {
    "trader_sold": "Trader sattı", "stop_loss": "Stop-loss", "max_hold_time": "Süre doldu", "take_profit": "Kâr alındı",
    "age_tp": "Süreli kâr hedefi", "age_sl": "Süreli stop", "other_sold": "Başka trader sattı", "sell_pressure": "Satış baskısı",
    "trailing_stop": "Zirveden düştü", "unsellable_writeoff": "Satılamadı (0'a yazıldı)", "manual": "Elle kapatıldı",
    "external": "Cüzdanda yok (dışarıdan)", "stale": "Ölü token", "fresh_start": "Temiz başlangıç", "mode_switch": "Mod değişti",
    "liquidation": "Likidasyon", "trader_kapatti": "Trader kapattı", "trader_azaltti": "Trader azalttı", "kadro_dusu": "Kadrodan düştü",
    "marj_stop": "Marj stop'u",
}


def label(code) -> str:
    return REASONS.get(str(code or ""), str(code or "-"))


def no_emoji(s) -> str:
    """Canlı panelden gelen metinlerdeki emoji ve simgeler atılır (Etre dili: simge yok)."""
    return "".join(ch for ch in str(s or "") if ord(ch) < 0x2300 or 0x2500 <= ord(ch) < 0x2700 and False).strip()


_DK = {"t": 0.0, "v": ("real=1", [])}


def defter_kosul(alias: str = "") -> tuple[str, list]:
    """17 Ekim: canlı motor birebir SİM'deyse (mode=sim, live.paper_exact) 'bizim işlemlerimiz' = gerçek işlemler + SİM
    başlangıcından (live.sim_since) sonra açılan sim işlemleri. Değilse yalnız gerçek. Döner: (SQL koşulu, argümanlar).
    fomokiller settings.json 30 sn önbellekle okunur."""
    import time as _t
    now = _t.time()
    if now - _DK["t"] > 30:
        v = ("real=1", [])
        try:
            from .ayar import FOMO_SETTINGS
            s = json.loads(FOMO_SETTINGS.read_text(encoding="utf-8"))
            lv = s.get("live") or {}
            if s.get("mode") == "sim" and lv.get("paper_exact") and float(lv.get("sim_since") or 0) > 0:
                v = ("(real=1 OR (real=0 AND opened_ts>=?))", [float(lv["sim_since"])])
        except Exception:  # noqa: BLE001
            pass
        _DK.update(t=now, v=v)
    sql, args = _DK["v"]
    if alias:
        sql = sql.replace("real=", f"{alias}.real=").replace("opened_ts", f"{alias}.opened_ts")
    return sql, list(args)


class CanliDB:
    """fomokiller.db salt-okunur sorgular. Her çağrı yeni bağlantı açar (kısa yaşar; iş parçacığı güvenli)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.errors = 0
        self.last_error: str | None = None

    def ok(self) -> bool:
        return self.path.exists()

    def _con(self) -> sqlite3.Connection:
        c = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def q(self, sql: str, args=()) -> list[dict]:
        try:
            c = self._con()
            try:
                return [dict(r) for r in c.execute(sql, args).fetchall()]
            finally:
                c.close()
        except Exception as e:  # noqa: BLE001
            self.errors += 1
            self.last_error = f"{type(e).__name__}: {str(e)[:120]}"
            log.debug("canlı DB okunamadı: %s", self.last_error)
            return []

    def one(self, sql: str, args=()) -> dict | None:
        r = self.q(sql + (" LIMIT 1" if "limit" not in sql.lower() else ""), args)
        return r[0] if r else None

    def meta(self, key: str, default=None):
        r = self.one("SELECT value FROM meta WHERE key=?", (key,))
        return r["value"] if r else default

    # ---------------------------------------------------------------- kadro
    def traders(self, active_only: bool = True) -> list[dict]:
        return self.q("SELECT id, handle, wallet, source, added_ts, active, removed_ts, removed_code FROM traders"
                      + (" WHERE active=1" if active_only else "") + " ORDER BY id")

    def kopya_life(self) -> list[dict]:
        return self.q("SELECT l.*, t.handle, t.wallet, t.active FROM kopya_life l JOIN traders t ON t.id=l.trader_id")

    def kopya_log(self, since: float, limit: int = 200) -> list[dict]:
        return self.q("SELECT k.ts, k.trader_id, t.handle, k.old, k.new, k.reason FROM kopya_log k "
                      "JOIN traders t ON t.id=k.trader_id WHERE k.ts>? ORDER BY k.ts LIMIT ?", (since, limit))

    def kopya_scores(self) -> list[dict]:
        return self.q("SELECT * FROM kopya_score")

    def roster_log(self, since: float, limit: int = 200) -> list[dict]:
        return self.q("SELECT r.ts, r.trader_id, t.handle, r.old, r.new, r.reason FROM roster_log r "
                      "JOIN traders t ON t.id=r.trader_id WHERE r.ts>? ORDER BY r.ts LIMIT ?", (since, limit))

    # ---------------------------------------------------------------- işlemler
    def positions(self, book: str = "live", real: int | None = 1, status: str | None = None, since: float = 0.0,
                  limit: int = 500) -> list[dict]:
        sql = ("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE p.book=?")
        args: list = [book]
        if real is not None:
            sql += " AND p.real=?"
            args.append(real)
        if status:
            sql += " AND p.status=?"
            args.append(status)
        if since:
            sql += " AND COALESCE(p.closed_ts, p.opened_ts)>=?"
            args.append(since)
        sql += " ORDER BY p.id DESC LIMIT ?"
        args.append(limit)
        return self.q(sql, tuple(args))

    def closed_real(self, since: float, policy: str | None = "copy") -> list[dict]:
        kq, ka = defter_kosul("p")
        sql = ("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE p.book='live' "
               f"AND {kq} AND p.status='closed' AND p.closed_ts>=?")
        args: list = ka + [since]
        if policy:
            sql += " AND p.policy=?"
            args.append(policy)
        return self.q(sql + " ORDER BY p.closed_ts DESC", tuple(args))

    def sell_legs(self, pid: int) -> list[dict]:
        out = []
        for r in self.q("SELECT ctx, result, ts FROM txs WHERE kind='sell' AND status='confirmed' AND applied=1 "
                        "AND position_id=? ORDER BY ts", (pid,)):
            try:
                out.append({"ctx": json.loads(r["ctx"] or "{}"), "res": json.loads(r["result"] or "{}"), "ts": r["ts"]})
            except ValueError:
                continue
        return out

    def txs(self, since: float, limit: int = 500) -> list[dict]:
        return self.q("SELECT id, ts, kind, position_id, mint, sig, status, applied, fee_sol, error FROM txs WHERE ts>=? "
                      "ORDER BY id DESC LIMIT ?", (since, limit))

    # ---------------------------------------------------------------- sinyaller / cüzdan geçmişi
    def signals(self, since: float, trader_id: int | None = None, limit: int = 20000) -> list[dict]:
        sql = ("SELECT id, ts, received_ts, trader_id, side, mint, symbol, usd, trader_price_usd px, fraction, source, "
               "lag, chase_pct, liq, mcap, age_min, holders, organic, launchpad, bs5m, consensus, brain_action, "
               "brain_reason FROM signals WHERE ts>=?")
        args: list = [since]
        if trader_id is not None:
            sql += " AND trader_id=?"
            args.append(trader_id)
        return self.q(sql + " ORDER BY ts, id LIMIT ?", (*args, limit))

    def hist_swaps(self, wallet: str, since: float = 0.0) -> list[dict]:
        return self.q("SELECT wallet, ts, side, mint, usd, px, fraction FROM hist_swaps WHERE wallet=? AND ts>=? "
                      "ORDER BY ts", (wallet, since))

    def signal_count(self, since: float) -> dict:
        r = self.one("SELECT COUNT(*) n, SUM(side='buy') b, MAX(received_ts) last FROM signals WHERE received_ts>=?", (since,))
        return r or {"n": 0, "b": 0, "last": None}

    # ---------------------------------------------------------------- laboratuvar
    def lab_results(self, arm: str, since: float, trader_id: int | None = None) -> list[dict]:
        sql = ("SELECT p.id pid, p.trader_id, p.mint, p.symbol, p.opened_ts, p.cost_sol, p.last_mark_sol, p.chase_pct, "
               "p.trader_usd, a.held, a.realized, a.done, a.ret, a.exit_ts, a.reason FROM lab_arms a "
               "JOIN positions p ON p.id=a.pid WHERE p.book='lab' AND a.arm=? AND p.opened_ts>=?")
        args: list = [arm, since]
        if trader_id is not None:
            sql += " AND p.trader_id=?"
            args.append(trader_id)
        return self.q(sql + " ORDER BY p.opened_ts", tuple(args))

    def lab_counts(self, since: float) -> dict:
        r = self.one("SELECT COUNT(*) n, SUM(status='open') open FROM positions WHERE book='lab' AND opened_ts>=?", (since,))
        return r or {"n": 0, "open": 0}

    def lab_arm_summary(self, since: float) -> list[dict]:
        return self.q("SELECT a.arm, COUNT(*) n, SUM(a.ret IS NULL) voided, AVG(a.ret) mean, SUM(a.ret>0) wins "
                      "FROM lab_arms a JOIN positions p ON p.id=a.pid WHERE p.book='lab' AND p.opened_ts>=? AND a.done=1 "
                      "GROUP BY a.arm ORDER BY a.arm", (since,))

    # ---------------------------------------------------------------- mumlar / ölçüm
    def candles(self, mint: str, start: float, end: float) -> list[dict]:
        return self.q("SELECT ts, o, h, l, c, v FROM candles WHERE mint=? AND ts BETWEEN ? AND ? ORDER BY ts",
                      (mint, int(start), int(end)))

    def candle_coverage(self, mint: str) -> dict | None:
        return self.one("SELECT first_ts, done_until, complete, fails FROM path_status WHERE mint=?", (mint,))

    def sig_marks(self, since: float, limit: int = 50000) -> list[dict]:
        return self.q("SELECT * FROM sig_marks WHERE ts>=? ORDER BY ts LIMIT ?", (since, limit))

    def nav_history(self, mode: str, since: float) -> list[dict]:
        return self.q("SELECT ts, nav, units, npu, sol_usd FROM nav_history WHERE mode=? AND ts>=? ORDER BY ts", (mode, since))

    def cashflows(self, mode: str) -> list[dict]:
        return self.q("SELECT * FROM cashflows WHERE mode=? ORDER BY ts", (mode,))

    def lab_flow(self, mint: str, since: float) -> list[dict]:
        return self.q("SELECT ts, liq, b5, s5, px FROM lab_flow WHERE mint=? AND ts>=? ORDER BY ts", (mint, since))

    def trader_bal(self, wallet: str, limit: int = 50) -> list[dict]:
        return self.q("SELECT ts, sol, usdc FROM trader_bal WHERE wallet=? ORDER BY ts DESC LIMIT ?", (wallet, limit))

    def followers(self) -> dict:
        return {r["wallet"]: r["followers"] for r in self.q("SELECT wallet, followers FROM trader_followers")}

    def profile(self, tid: int) -> dict | None:
        r = self.one("SELECT data, ts, verdict FROM trader_profile WHERE trader_id=?", (tid,))
        if not r:
            return None
        try:
            return {**json.loads(r["data"]), "ts": r["ts"], "verdict": r["verdict"]}
        except ValueError:
            return None

    def table_counts(self) -> dict:
        out = {}
        for t in ("signals", "positions", "lab_arms", "candles", "sig_marks", "txs", "traders", "hist_swaps",
                  "lab_flow", "nav_history", "kopya_log", "roster_log"):
            r = self.one(f"SELECT COUNT(*) n FROM {t}")
            out[t] = r["n"] if r else None
        return out


class CanliPanel:
    """Canlı panelin GET /api/state özeti (bellekte, state_sec aralığıyla). Panel kapalıysa son bilinen değer ve
    'bağlı değil' bayrağı."""

    def __init__(self, url_fn, sec_fn):
        import httpx
        self.url_fn, self.sec_fn = url_fn, sec_fn
        self.client = httpx.AsyncClient(timeout=15, headers={"Accept-Encoding": "identity"})
        self.state: dict | None = None
        self.ts = 0.0
        self.ok = False
        self.err: str | None = None
        self.fails = 0

    async def fetch(self) -> dict | None:
        try:
            r = await self.client.get(self.url_fn().rstrip("/") + "/api/state")
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            j = r.json()
            if not j.get("ok"):
                raise RuntimeError("ok=false")
            self.state, self.ts, self.ok, self.err, self.fails = j, time.time(), True, None, 0
            return j
        except Exception as e:  # noqa: BLE001
            self.ok, self.err, self.fails = False, f"{type(e).__name__}: {str(e)[:80]}", self.fails + 1
            return None

    async def loop(self, on_update=None):
        import asyncio
        while True:
            s = await self.fetch()
            if s and on_update:
                try:
                    r = on_update(s)
                    if asyncio.iscoroutine(r):
                        await r
                except Exception:  # noqa: BLE001
                    log.exception("canlı özet işlenemedi")
            await asyncio.sleep(max(5.0, float(self.sec_fn())) if self.ok else min(60.0, 10.0 * max(1, self.fails)))

    # -- türetilmiş özetler (eski/yeni panel şemasına toleranslı)
    def kasa(self) -> dict:
        """Nakit / açık / kapalı ayrımıyla kasa (SOL ve $)."""
        s = self.state or {}
        sm, k, w = s.get("summary") or {}, s.get("kasa") or {}, s.get("wallet") or {}
        sol_usd = float(sm.get("sol_usd") or 0)
        cash = float(sm.get("cash_sol") or 0)
        open_val = float(sm.get("open_value_sol") or 0)
        opens = [p for p in (s.get("live_open") or []) if p.get("real") == sm.get("real")]
        open_cost = sum(float(p.get("cost") or 0) for p in opens)
        open_pnl = sum(float(p.get("pnl") or 0) for p in opens)
        r = k.get("risk") or {}
        return {"ok": self.ok, "ts": self.ts, "mode": sm.get("mode"), "real": bool(sm.get("real")),
                "paused": bool(sm.get("paused")), "sol_usd": sol_usd,
                "nav": float(k.get("nav") or sm.get("equity_sol") or 0), "cash": cash, "open_value": open_val,
                "open_cost": open_cost, "open_pnl": open_pnl, "open_n": len(opens),
                "invested": float(k.get("net_invested") or 0), "profit": float(k.get("profit") or 0),
                "profit_pct": float(k.get("profit_pct") or 0), "dd_pct": float(k.get("drawdown_pct") or 0),
                "dd_lock": bool(k.get("dd_lock")), "day_pct": float(r.get("day_pct") or 0),
                "week_pct": float(r.get("week_pct") or 0), "today_sol": float(sm.get("today_sol") or 0),
                "size": float(r.get("size") or 0), "block": r.get("block_tr") or r.get("block"),
                "risk_state": r.get("state"), "wallet": w.get("pubkey"), "balance": w.get("balance"),
                "live_ready": bool(w.get("live_ready")), "uptime": float(sm.get("uptime") or 0)}

    def roster(self) -> list[dict]:
        return list(((self.state or {}).get("kopya") or {}).get("roster") or [])

    def approved(self) -> list[dict]:
        return [r for r in self.roster() if r.get("state") == "onayli"]

    def health(self) -> dict:
        return dict(((self.state or {}).get("summary") or {}).get("health") or {})

    def open_positions(self) -> list[dict]:
        s = self.state or {}
        real = (s.get("summary") or {}).get("real")
        return [p for p in (s.get("live_open") or []) if p.get("real") == real]

    def closed_positions(self) -> list[dict]:
        return list((self.state or {}).get("live_closed") or [])

    def book(self) -> dict:
        return dict(((self.state or {}).get("kopya") or {}).get("book") or {})

    def jup(self) -> dict:
        return dict((self.state or {}).get("jup") or {})

    def exec_stats(self) -> dict:
        return dict((self.state or {}).get("exec_stats") or {})

    def logs(self, lvl: tuple = ("WARNING", "ERROR", "CRITICAL")) -> list[dict]:
        return [x for x in (self.state or {}).get("logs") or [] if x.get("lvl") in lvl]

    def scout(self) -> dict:
        return dict((self.state or {}).get("scout") or {})

    def telegram_ok(self) -> dict:
        return dict((self.state or {}).get("telegram") or {})

    async def aclose(self):
        await self.client.aclose()


def log_tail(path: Path, n: int = 200) -> list[str]:
    """Canlı kayıt dosyasının son satırları (salt-okunur)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 200_000))
            data = f.read().decode("utf-8", "replace")
        return data.splitlines()[-n:]
    except OSError:
        return []
