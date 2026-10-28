"""Fiyat yolu kaydedici: her alım sinyalinin token'ı için sinyalden itibaren 24 saat boyunca 1 dakikalık mumlar.

Amaç: farklı giriş/çıkış kurallarını geçmiş sinyaller üzerinde yeniden oynatmak (backtest.py) ve her akşam
incelemede "ne olurdu" sorularını veriyle cevaplamak. Kaynak: GeckoTerminal (ücretsiz, dakikada 30 istek).
Fiyatlar USD; kurallar giriş fiyatına ORAN olarak değerlendirildiği için birim önemli değildir.

11 Ekim (ölçüm katmanı): 5 günde alım sinyallerinin yalnız %67'si mumla ölçülebiliyordu - (a) her 30 dk HER aktif
token baştan isteniyordu (6,5 sn aralıkla saatte ~550 istek) -> kuyruk geride kalıyordu; (b) havuz ilk sorguda
kaydedilip hiç yenilenmiyordu -> pump.fun'dan PumpSwap'a geçen ya da birden çok havuzda işlem gören token'larda mum
yok. Şimdi: 5 dk'da bir ÖNCELİK sırasıyla (0: laboratuvarda mum bekleyen boşluk, 2: ilk 30 dk'sı eksik sinyal,
3: havuz yenileme, 4: 24 saatin tamamlanması (8 sa'te bir), 5: geçmiş doldurma), uyarlanır hız (2,4-12 sn), eski mumlar
RETAIN_D gün sonra silinir (ölçümler measure.sig_marks'ta kalır).
"""
from __future__ import annotations

import asyncio
import logging
import time

import httpx

log = logging.getLogger("paths")
GT = "https://api.geckoterminal.com/api/v2/networks/solana"
HORIZON = 24 * 3600
PASS_SEC = 300                # tur aralığı
PASS_BUDGET = 110             # tur başına istek (2,4 sn aralıkla 5 dk = 125; pay bırakıldı)
REFRESH_OPEN = 1500           # açık pozisyon token'ı en az bu kadar sn'de bir tazelenir
REFRESH_TAIL = 8 * 3600       # 24 saatlik kuyruk bu aralıkla tamamlanır (her turda değil)
REPOOL_AGE = 3600             # havuz kaydı bundan eskiyse ve sinyal anında mum yoksa havuz yeniden sorulur
RETAIN_D = 30                 # bundan eski mumlar silinir (açık pozisyonların token'ları hariç)
BACKFILL_D = 10               # geçmiş doldurma bu kadar gün geriye
MAX_INTERVAL = 12.0           # istek aralığı üst sınırı (429 sonrası yavaşlama)

SCHEMA = """
CREATE TABLE IF NOT EXISTS token_pools (mint TEXT PRIMARY KEY, pool TEXT, dex TEXT, liq REAL, ts REAL);
CREATE TABLE IF NOT EXISTS candles (mint TEXT, ts INTEGER, o REAL, h REAL, l REAL, c REAL, v REAL,
    PRIMARY KEY (mint, ts));
CREATE INDEX IF NOT EXISTS idx_candles_ts ON candles(ts);   -- 15 Ekim: parçalı silme hızlı
CREATE TABLE IF NOT EXISTS path_status (mint TEXT PRIMARY KEY, first_ts REAL, done_until REAL, complete INTEGER DEFAULT 0,
    fails INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS pool_checks (mint TEXT PRIMARY KEY, ts REAL, n INTEGER DEFAULT 0, changed INTEGER DEFAULT 0);
"""


class PathRecorder:
    def __init__(self, db, min_interval: float = 2.4):
        self.db = db
        self.db.db.executescript(SCHEMA)
        self.db.db.commit()
        self.client = httpx.AsyncClient(timeout=20, headers={"Accept": "application/json"})
        self.min_interval = min_interval      # uyarlanır: 429'da x1,5 (en çok MAX_INTERVAL), 40 başarıda x0,9 (en az base)
        self.base_interval = min_interval
        self._ok_run = 0
        self._last = 0.0
        self.calls = 0
        self.stats = {"passes": 0, "calls": 0, "r429": 0, "fetched": 0, "repool": 0, "repool_changed": 0, "pruned": 0,
                      "by_prio": {}, "backlog": 0, "last_pass": 0.0}
        self._pruned_day = None

    async def _get(self, url: str, params: dict | None = None, count: bool = True):
        """GeckoTerminal isteği (hız sınırı ortak). count=False: başka modülün isteği, yol kaydedicinin bütçesinden düşmez."""
        for attempt in range(4):
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last = time.monotonic()
            self.calls += 1 if count else 0
            self.stats["calls"] += 1
            try:
                r = await self.client.get(url, params=params)
            except httpx.HTTPError:
                await asyncio.sleep(3 + attempt * 3)
                continue
            if r.status_code == 429:
                # 11 Ekim: belgede dakikada 30 denmesine rağmen 2,4 sn aralıkla 12 dk'da 27 kez 429 -> uyarlanır hız
                self.stats["r429"] += 1
                self._ok_run = 0
                self.min_interval = min(MAX_INTERVAL, self.min_interval * 1.5)
                await asyncio.sleep(20 + attempt * 10)
                continue
            self._ok_run += 1
            if self._ok_run >= 40 and self.min_interval > self.base_interval:
                self._ok_run = 0
                self.min_interval = max(self.base_interval, self.min_interval * 0.9)
            if r.status_code == 404:
                return None
            if r.status_code >= 400:
                await asyncio.sleep(3)
                continue
            return r.json()
        return None

    async def pool_of(self, mint: str) -> str | None:
        row = self.db.one("SELECT pool FROM token_pools WHERE mint=?", (mint,))
        if row:
            return row["pool"]
        j = await self._get(f"{GT}/tokens/{mint}/pools", {"page": 1})
        pools = (j or {}).get("data") or []
        best, best_v = None, -1.0
        for p in pools:
            a = p.get("attributes") or {}
            vol = float(((a.get("volume_usd") or {}).get("h24")) or 0) + float(a.get("reserve_in_usd") or 0) * 0.1
            if vol > best_v:
                best, best_v = p, vol
        if not best:
            return None
        a = best["attributes"]
        dex = ((best.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id")
        self.db.x("INSERT OR REPLACE INTO token_pools(mint, pool, dex, liq, ts) VALUES (?,?,?,?,?)",
                  (mint, a["address"], dex, float(a.get("reserve_in_usd") or 0), time.time()))
        return a["address"]

    async def fetch(self, mint: str, start: float, end: float) -> int:
        """[start, end] aralığının 1 dk mumlarını kaydet (GeckoTerminal en yeniden geriye 1000'er verir)."""
        pool = await self.pool_of(mint)
        if not pool:
            return 0
        n, before = 0, int(min(end, time.time()))
        while before > start:
            j = await self._get(f"{GT}/pools/{pool}/ohlcv/minute",
                                {"aggregate": 1, "limit": 1000, "currency": "usd", "token": mint,
                                 "before_timestamp": before})
            rows = (((j or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            if not rows:
                break
            batch = [(mint, int(r[0]), r[1], r[2], r[3], r[4], r[5]) for r in rows if start - 120 <= r[0] <= end]
            self.db.db.executemany("INSERT OR IGNORE INTO candles(mint, ts, o, h, l, c, v) VALUES (?,?,?,?,?,?,?)",
                                   batch)
            self.db.db.commit()
            n += len(batch)
            oldest = min(int(r[0]) for r in rows)
            if oldest >= before or len(rows) < 1000:
                break
            before = oldest
        return n

    def targets(self, since: float) -> list[tuple[str, float, float]]:
        """Kaydedilmesi gereken yollar: (mint, başlangıç, bitiş). Her alım sinyalinden itibaren 24 saat kapsanmalı.
        8 Ekim düzeltmesi: eskiden token İLK sinyalinden 24 sa sonra 'tamam' sayılıp bir daha sorulmuyordu -> aynı
        token'a sonraki girişlerin (STONK, X7, CLAY... canlı defterin 30 dk çıkışlarının 2/3'ü) hiç mumu yoktu."""
        rows = self.db.q("SELECT mint, MAX(ts) last FROM signals WHERE side='buy' AND ts>=? GROUP BY mint", (since,))
        now = time.time()
        out = []
        for r in rows:
            st = self.db.one("SELECT done_until, fails FROM path_status WHERE mint=?", (r["mint"],))
            done = st["done_until"] if st and st["done_until"] else None
            if st and done is None and (st["fails"] or 0) >= 3:
                continue  # havuzu/mumu hiç bulunamayan token
            end = min(now, r["last"] + HORIZON)
            if done is not None and done >= end - 90:
                continue
            # kapsanmamış ilk sinyal: yolu done_until'dan önce bitecek olanlar zaten tamam
            first = self.db.one("SELECT MIN(ts) t FROM signals WHERE side='buy' AND mint=? AND ts>=? AND ts+?>?",
                                (r["mint"], since, HORIZON, done or 0))["t"]
            if first is None:
                continue
            start = (done - 120) if done is not None and done >= first - 120 else first - 120
            out.append((r["mint"], start, end))
        return out

    # ------------------------------------------------------------------ öncelikli zamanlayıcı (11 Ekim)
    def plan(self, now: float | None = None) -> list[tuple[int, str, float, float]]:
        """[(öncelik, mint, başlangıç, bitiş)] - düşük öncelik önce. Her mint bir kez (en acil nedeniyle)."""
        now = now or time.time()
        st = {r["mint"]: r for r in self.db.q("SELECT mint, done_until, fails FROM path_status")}
        out: dict[str, tuple[int, float, float]] = {}

        def put(prio, mint, start, end):
            s = st.get(mint)
            if s and s["done_until"] is None and (s["fails"] or 0) >= 3:
                return                                   # havuzu/mumu hiç bulunamayan token
            done = s["done_until"] if s and s["done_until"] else None
            if done is not None and done >= end - 90:
                return
            if done is not None and done > start:
                start = done - 120
            if mint not in out or prio < out[mint][0]:
                out[mint] = (prio, start, end)

        try:
            for r in self.db.q("SELECT DISTINCT p.mint, p.opened_ts FROM lab_arms a JOIN positions p ON p.id=a.pid "
                               "WHERE a.done=0 AND a.st LIKE '%\"gap\"%'"):
                put(0, r["mint"], r["opened_ts"] - 120, now)
        except Exception:  # noqa: BLE001  (laboratuvar tablosu yok)
            pass
        # (öncelik 1 - açık pozisyonları 25 dk'da bir tazeleme - 11 Ekim'de kaldırıldı: ~150 açık laboratuvar token'ı saatte
        # ~360 istek istiyordu, GeckoTerminal'in pratik sınırı ~300/sa. Laboratuvarın mum ihtiyacını öncelik 0 karşılar.)
        sig = self.db.q("SELECT mint, MIN(ts) first, MAX(ts) last FROM signals WHERE ts>=? GROUP BY mint",
                        (now - BACKFILL_D * 86400,))
        for r in sig:
            s = st.get(r["mint"])
            done = s["done_until"] if s and s["done_until"] else 0
            last_end = min(now, r["last"] + HORIZON)
            # ilk 30 dk'sı eksik sinyal (35 dk geçmiş): en yeni eksik sinyalin 30. dakikasına kadar
            if r["last"] < now - 2100 and done < r["last"] + 1800 and r["last"] >= now - 2 * 86400:
                put(2, r["mint"], r["first"] - 120, min(now, r["last"] + 1800 + 600))
            elif r["last"] >= now - 2 * 86400 and done < last_end - 90 and now - done >= REFRESH_TAIL:
                put(4, r["mint"], r["first"] - 120, last_end)
            elif r["last"] < now - 2 * 86400 and done < last_end - 90:
                put(5, r["mint"], r["first"] - 120, last_end)
        try:
            for r in self.db.q("SELECT m.mint, MIN(m.ts) t FROM sig_marks m LEFT JOIN token_pools tp ON tp.mint=m.mint "
                               "LEFT JOIN pool_checks pc ON pc.mint=m.mint WHERE m.status='no_trade' AND m.ts>=? AND "
                               "COALESCE(tp.ts, 0)<? AND COALESCE(pc.n, 0)<2 AND COALESCE(pc.ts, 0)<? GROUP BY m.mint",
                               (now - BACKFILL_D * 86400, now - REPOOL_AGE, now - 6 * 3600)):
                out[r["mint"]] = (3, r["t"] - 120, min(now, r["t"] + HORIZON))
        except Exception:  # noqa: BLE001  (ölçüm tablosu henüz yok)
            pass
        return sorted(((p, m, a, b) for m, (p, a, b) in out.items()), key=lambda x: (x[0], -x[3]))

    async def repool(self, mint: str) -> bool:
        """Havuzu yeniden sor (token taşınmış / başka havuzda işlem görüyor olabilir). Değiştiyse True."""
        old = self.db.one("SELECT pool FROM token_pools WHERE mint=?", (mint,))
        self.db.x("DELETE FROM token_pools WHERE mint=?", (mint,))
        new = await self.pool_of(mint)
        if not new and old:
            self.db.x("INSERT OR REPLACE INTO token_pools(mint, pool, ts) VALUES (?,?,?)", (mint, old["pool"], time.time()))
        changed = bool(new and old and new != old["pool"])
        self.db.x("INSERT INTO pool_checks(mint, ts, n, changed) VALUES (?,?,1,?) ON CONFLICT(mint) DO UPDATE SET "
                  "ts=excluded.ts, n=n+1, changed=changed+excluded.changed", (mint, time.time(), int(changed)))
        self.stats["repool"] += 1
        self.stats["repool_changed"] += int(changed)
        return changed

    async def run_pass(self, budget: int = PASS_BUDGET) -> dict:
        self.calls = 0
        plan = self.plan()
        by: dict = {}
        for prio, mint, start, end in plan:
            if self.calls >= budget:
                break
            if prio == 3:
                if not await self.repool(mint):
                    continue
                self.db.x("UPDATE path_status SET done_until=? WHERE mint=?", (start, mint))  # yeni havuzdan yeniden
            try:
                n = await self.fetch(mint, start, end)
            except Exception as e:  # noqa: BLE001
                log.debug("yol %s: %s", mint[:6], e)
                n = -1
            if n < 0 or (n == 0 and not self.db.one("SELECT 1 FROM candles WHERE mint=? LIMIT 1", (mint,))):
                self.db.x("INSERT INTO path_status(mint, first_ts, fails) VALUES (?,?,1) ON CONFLICT(mint) DO UPDATE "
                          "SET fails=fails+1", (mint, start + 120))
                continue
            self.db.x("INSERT INTO path_status(mint, first_ts, done_until, complete) VALUES (?,?,?,?) ON CONFLICT(mint) "
                      "DO UPDATE SET done_until=MAX(COALESCE(done_until, 0), excluded.done_until), complete=excluded.complete",
                      (mint, start + 120, end, 1 if end < time.time() - 60 else 0))
            by[prio] = by.get(prio, 0) + 1
            self.stats["fetched"] += max(0, n)
        s = self.stats
        s["passes"] += 1
        s["last_pass"] = time.time()
        s["backlog"] = max(0, len(plan) - sum(by.values()))
        for k, v in by.items():
            s["by_prio"][k] = s["by_prio"].get(k, 0) + v
        return {"plan": len(plan), "done": by, "calls": self.calls}

    def prune(self, now: float | None = None, batch: int = 5000) -> int:
        """Günde bir: RETAIN_D günden eski mumlar (açık pozisyon token'ları hariç). Tek parça (testler / elle)."""
        n = 0
        for k in self.prune_steps(now, batch):
            n += k
        return n

    def prune_steps(self, now: float | None = None, batch: int = 5000):
        """15 Ekim: silme `batch`'lik parçalarla, her parça ayrı işlem (tek büyük DELETE olay döngüsünü 8 sn
        kilitliyordu). Üreteç: her parçadan sonra silinen sayıyı verir (çağıran arada döngüye yol verir)."""
        now = now or time.time()
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if self._pruned_day == day:
            return
        self._pruned_day = day
        cut = int(now - RETAIN_D * 86400)
        while True:
            cur = self.db.db.execute("DELETE FROM candles WHERE rowid IN (SELECT rowid FROM candles WHERE ts<? AND mint "
                                     "NOT IN (SELECT mint FROM positions WHERE status='open') LIMIT ?)", (cut, batch))
            self.db.db.commit()
            k = cur.rowcount or 0
            self.stats["pruned"] += k
            if k <= 0:
                return
            yield k
            if k < batch:
                return

    async def update(self, since: float, budget: int = 200) -> dict:
        """Eksik yolları tamamla (her sinyalden itibaren 24 saat; aynı token'a yeni sinyal gelince yol uzar)."""
        done = got = 0
        for mint, start, end in self.targets(since):
            if self.calls >= budget:
                break
            try:
                n = await self.fetch(mint, start, end)
            except Exception as e:  # noqa: BLE001
                log.debug("yol %s: %s", mint[:6], e)
                n = -1
            if n < 0 or (n == 0 and not self.db.one("SELECT 1 FROM candles WHERE mint=? LIMIT 1", (mint,))):
                self.db.x("INSERT INTO path_status(mint, first_ts, fails) VALUES (?,?,1) ON CONFLICT(mint) DO UPDATE "
                          "SET fails=fails+1", (mint, start + 120))
                continue
            complete = 1 if end < time.time() - 60 else 0  # bilgi amaçlı; yeni sinyal gelirse yol yine uzatılır
            self.db.x("INSERT INTO path_status(mint, first_ts, done_until, complete) VALUES (?,?,?,?) ON CONFLICT(mint) "
                      "DO UPDATE SET done_until=MAX(COALESCE(done_until, 0), excluded.done_until), complete=excluded.complete",
                      (mint, start + 120, end, complete))
            done += 1
            got += max(0, n)
            if done % 25 == 0:
                log.info("fiyat yolları: %d token, %d mum", done, got)
        return {"tokens": done, "candles": got, "calls": self.calls}

    async def loop(self):
        """Bot içinde: 5 dk'da bir öncelik sırasıyla (bkz. plan)."""
        await asyncio.sleep(60)
        while True:
            t0 = time.time()
            try:
                r = await self.run_pass()
                if r["done"]:
                    log.info("Fiyat yolları: %d token (%s), %d istek, kuyruk %d", sum(r["done"].values()),
                             ", ".join(f"ö{k}:{v}" for k, v in sorted(r["done"].items())), r["calls"], self.stats["backlog"])
                n = 0
                for k in self.prune_steps():
                    n += k
                    await asyncio.sleep(0.05)   # parçalar arasında olay döngüsüne yol ver
                if n:
                    log.info("Eski mumlar silindi: %d", n)
            except Exception:  # noqa: BLE001
                log.exception("fiyat yolu kaydedici hatası")
            await asyncio.sleep(max(30.0, PASS_SEC - (time.time() - t0)))

    async def aclose(self):
        await self.client.aclose()


async def backfill_main():
    """Komut satırı: python -m fomokiller.paths  -> tüm geçmiş sinyallerin yollarını doldur."""
    from .config import DATA
    from .db import DB
    rec = PathRecorder(DB(DATA / "fomokiller.db"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    total = len(rec.targets(0))
    print(f"{total} token için fiyat yolu doldurulacak (~{total * 2.5 / 60:.0f} dk)", flush=True)
    r = await rec.update(0, budget=10 ** 9)
    print(f"bitti: {r}", flush=True)
    await rec.aclose()


if __name__ == "__main__":
    asyncio.run(backfill_main())
