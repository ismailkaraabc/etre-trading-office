"""MUM ARŞİVİ (Lab 1 replay için): GeckoTerminal'den 1 dk mumlar, saatlik istek bütçesi, 429'da uyarlanır aralık.

Canlı sistemin kendi mum tablosu 30 gün sonra budanır ve yalnız sinyal gelen token'ları kapsar; replay'in "eklenmeden
önceki" alımlar ve eski girişler için kalıcı mumu burada tutulur (arşiv tablosu lab1_mum; budama yok).
Kaynak GeckoTerminal (anahtarsız, resmi sınır ~30 istek/dk; canlı sistem de aynı kaynağı 5 dk'da ~110 istekle kullanıyor)
-> Etre saatte en çok lab1.candle_budget_h istek atar (0 = kapalı), 2,4 sn aralıkla, 429 görünce aralığı x1,5 büyütür
(en çok 12 sn), 40 başarılı istekte geri küçültür. Havuz seçimi: en yüksek 24 sa hacim + rezerv. Durum: lab1_mum_durum.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import deque

log = logging.getLogger("mum")

GT = "https://api.geckoterminal.com/api/v2/networks/solana"
HORIZON = 24 * 3600
PRE_SEC = 120
BASE_INTERVAL = 2.4
MAX_INTERVAL = 12.0
PAGE = 1000
MIN_ROWS = 20            # bu kadar mum varsa aralık "kapsanmış" sayılır

SCHEMA = """
CREATE TABLE IF NOT EXISTS lab1_mum (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL, PRIMARY KEY (mint, ts));
CREATE TABLE IF NOT EXISTS lab1_mum_durum (mint TEXT PRIMARY KEY, pool TEXT, dex TEXT, first_ts REAL, done_until REAL,
    fails INTEGER DEFAULT 0, ts REAL);
"""


class MumArsivi:
    def __init__(self, arsiv, budget_fn, client=None):
        self.ar = arsiv
        self.ar.executescript(SCHEMA)
        self.budget_fn = budget_fn
        self._client = client
        self.min_interval = BASE_INTERVAL
        self._ok_run = 0
        self._last = 0.0
        self._calls: deque = deque()
        self.stats = {"calls": 0, "r429": 0, "fetched": 0, "targets": 0, "done": 0, "fails": 0, "last_pass": None,
                      "backlog": 0, "budget_waits": 0}
        self.busy = False

    @property
    def client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(timeout=20, headers={"Accept": "application/json"})
        return self._client

    # ---------------------------------------------------------------- bütçe
    def calls_last_hour(self, now: float | None = None) -> int:
        now = now if now is not None else time.monotonic()
        while self._calls and self._calls[0] <= now - 3600:
            self._calls.popleft()
        return len(self._calls)

    def budget_left(self) -> int:
        try:
            b = int(float(self.budget_fn()))
        except (TypeError, ValueError):
            b = 0
        return max(0, b - self.calls_last_hour())

    async def _get(self, url: str, params: dict | None = None):
        """Tek GET; aralık + bütçe + 429 yavaşlama. Bütçe yoksa None (çağıran durur)."""
        for attempt in range(3):
            if self.budget_left() <= 0:
                self.stats["budget_waits"] += 1
                return None
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()
            self._calls.append(self._last)
            self.stats["calls"] += 1
            try:
                r = await self.client.get(url, params=params)
            except Exception as e:  # noqa: BLE001
                log.debug("GT isteği: %s", type(e).__name__)
                await asyncio.sleep(2 + attempt * 2)
                continue
            if r.status_code == 429:
                self.stats["r429"] += 1
                self._ok_run = 0
                self.min_interval = min(MAX_INTERVAL, self.min_interval * 1.5)
                await asyncio.sleep(10 + attempt * 10)
                continue
            self._ok_run += 1
            if self._ok_run >= 40 and self.min_interval > BASE_INTERVAL:
                self._ok_run = 0
                self.min_interval = max(BASE_INTERVAL, self.min_interval * 0.9)
            if r.status_code == 404:
                return {}
            if r.status_code >= 400:
                await asyncio.sleep(2)
                continue
            try:
                return r.json()
            except ValueError:
                return {}
        return None

    # ---------------------------------------------------------------- havuz / mum
    def durum(self, mint: str) -> dict | None:
        return self.ar.one("SELECT * FROM lab1_mum_durum WHERE mint=?", (mint,))

    async def pool_of(self, mint: str) -> str | None:
        d = self.durum(mint)
        if d and d.get("pool"):
            return d["pool"]
        j = await self._get(f"{GT}/tokens/{mint}/pools", {"page": 1})
        if j is None:
            return None
        best, best_v = None, -1.0
        for p in (j or {}).get("data") or []:
            a = p.get("attributes") or {}
            vol = float(((a.get("volume_usd") or {}).get("h24")) or 0) + float(a.get("reserve_in_usd") or 0) * 0.1
            if vol > best_v:
                best, best_v = p, vol
        if not best:
            self.ar.x("INSERT INTO lab1_mum_durum(mint, fails, ts) VALUES (?,1,?) ON CONFLICT(mint) DO UPDATE SET fails=fails+1, ts=excluded.ts",
                      (mint, time.time()))
            return None
        a = best["attributes"]
        dex = ((best.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id")
        self.ar.x("INSERT INTO lab1_mum_durum(mint, pool, dex, ts) VALUES (?,?,?,?) ON CONFLICT(mint) DO UPDATE SET pool=excluded.pool, "
                  "dex=excluded.dex, ts=excluded.ts", (mint, a["address"], dex, time.time()))
        return a["address"]

    async def fetch(self, mint: str, start: float, end: float) -> int | None:
        """[start, end] 1 dk mumları lab1_mum'a yaz (GT en yeniden geriye 1000'er). None = bütçe bitti / havuz yok."""
        pool = await self.pool_of(mint)
        if not pool:
            return None
        n, before = 0, int(min(end, time.time()))
        while before > start:
            j = await self._get(f"{GT}/pools/{pool}/ohlcv/minute",
                                {"aggregate": 1, "limit": PAGE, "currency": "usd", "token": mint, "before_timestamp": before})
            if j is None:
                return n if n else None
            rows = (((j or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            if not rows:
                break
            batch = [(mint, int(r[0]), r[1], r[2], r[3], r[4], r[5]) for r in rows if start - PRE_SEC <= r[0] <= end]
            self.ar.xmany("INSERT OR IGNORE INTO lab1_mum(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)", batch)
            n += len(batch)
            oldest = min(int(r[0]) for r in rows)
            if oldest >= before or len(rows) < PAGE:
                break
            before = oldest
        self.stats["fetched"] += n
        return n

    # ---------------------------------------------------------------- kapsama / hedef
    def covered(self, mint: str, start: float, end: float, canli_db=None) -> bool:
        """Canlı DB'de ya da arşivde bu aralıkta yeterli mum var mı."""
        if canli_db is not None:
            r = canli_db.one("SELECT COUNT(*) n FROM candles WHERE mint=? AND ts BETWEEN ? AND ?", (mint, int(start), int(end)))
            if r and (r.get("n") or 0) >= MIN_ROWS:
                return True
        r = self.ar.one("SELECT COUNT(*) n FROM lab1_mum WHERE mint=? AND ts BETWEEN ? AND ?", (mint, int(start), int(end)))
        return bool(r and (r.get("n") or 0) >= MIN_ROWS)

    def plan(self, targets: list[tuple], canli_db=None) -> list[tuple]:
        """targets [(mint, start, end)] -> kapsanmamış, havuzu bulunamaz olmayan, yeni önce."""
        out, seen = [], set()
        for mint, start, end in sorted(targets, key=lambda t: -t[1]):
            if mint in seen:
                continue
            seen.add(mint)
            d = self.durum(mint)
            if d and not d.get("pool") and (d.get("fails") or 0) >= 3:
                continue
            if d and d.get("done_until") and float(d["done_until"]) >= end - 90:
                continue
            if self.covered(mint, start, end, canli_db):
                continue
            out.append((mint, start, end))
        self.stats["backlog"] = len(out)
        return out

    async def run_pass(self, targets: list[tuple], canli_db=None, max_targets: int = 40) -> dict:
        """Plan + bütçe dahilinde çek. Döner: {planned, done, fetched, calls}."""
        if self.busy:
            return {"planned": 0, "done": 0, "fetched": 0, "calls": 0, "busy": True}
        self.busy = True
        calls0 = self.stats["calls"]
        done = fetched = 0
        try:
            plan = self.plan(targets, canli_db)
            self.stats["targets"] = len(plan)
            for mint, start, end in plan[:max_targets]:
                if self.budget_left() <= 0:
                    break
                try:
                    n = await self.fetch(mint, start, end)
                except Exception as e:  # noqa: BLE001
                    log.debug("mum %s: %s", mint[:6], e)
                    n = None
                if n is None:
                    if self.budget_left() <= 0:
                        break
                    self.stats["fails"] += 1
                    self.ar.x("INSERT INTO lab1_mum_durum(mint, fails, ts) VALUES (?,1,?) ON CONFLICT(mint) DO UPDATE SET "
                              "fails=fails+1, ts=excluded.ts", (mint, time.time()))
                    continue
                done += 1
                fetched += n
                self.ar.x("INSERT INTO lab1_mum_durum(mint, first_ts, done_until, ts) VALUES (?,?,?,?) ON CONFLICT(mint) DO UPDATE "
                          "SET first_ts=MIN(COALESCE(first_ts, excluded.first_ts), excluded.first_ts), "
                          "done_until=MAX(COALESCE(done_until, 0), excluded.done_until), ts=excluded.ts",
                          (mint, start, end, time.time()))
            self.stats["done"] += done
            self.stats["last_pass"] = time.time()
            self.stats["backlog"] = max(0, len(plan) - done)
            return {"planned": len(plan), "done": done, "fetched": fetched, "calls": self.stats["calls"] - calls0}
        finally:
            self.busy = False

    def coverage(self, targets: list[tuple], canli_db=None) -> dict:
        """Hedeflerin ne kadarı mumla kapsanıyor (canlı DB + arşiv)."""
        seen, ok = set(), 0
        for mint, start, end in targets:
            if mint in seen:
                continue
            seen.add(mint)
            if self.covered(mint, start, end, canli_db):
                ok += 1
        n = len(seen)
        return {"n": n, "ok": ok, "pct": (ok / n * 100) if n else None}

    def summary(self) -> dict:
        d = self.ar.one("SELECT COUNT(*) n, COUNT(DISTINCT mint) m FROM lab1_mum") or {}
        return {**self.stats, "rows": d.get("n") or 0, "mints": d.get("m") or 0, "calls_h": self.calls_last_hour(),
                "budget_left": self.budget_left(), "interval": round(self.min_interval, 1), "busy": self.busy}

    async def aclose(self):
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:  # noqa: BLE001
                pass
