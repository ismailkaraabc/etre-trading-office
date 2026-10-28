"""Mum arşivi: havuz seçimi, sayfalı çekim, bütçe, 429 yavaşlama, 404/havuz yok, kapsama, plan, run_pass (sahte HTTP)."""
import asyncio
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import mum as mummod
from etre.arsiv import Arsiv


class Resp:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body if body is not None else {}

    def json(self):
        return self._b


class FakeHttp:
    """Havuz + mum uç noktaları; script: url parçası -> cevap listesi (sırayla), 429 enjekte edilebilir."""

    def __init__(self, candles_by_pool, pools, inject=None):
        self.candles_by_pool, self.pools, self.inject = candles_by_pool, pools, list(inject or [])
        self.calls = []

    async def get(self, url, params=None):
        self.calls.append((url, dict(params or {})))
        if self.inject:
            r = self.inject.pop(0)
            if r is not None:
                return r
        if "/tokens/" in url:
            mint = url.split("/tokens/")[1].split("/")[0]
            ps = self.pools.get(mint)
            if ps is None:
                return Resp(404)
            return Resp(200, {"data": [{"attributes": {"address": a, "volume_usd": {"h24": v}, "reserve_in_usd": 0},
                                         "relationships": {"dex": {"data": {"id": "pumpswap"}}}} for a, v in ps]})
        pool = url.split("/pools/")[1].split("/")[0]
        before = int(params["before_timestamp"])
        rows = [r for r in self.candles_by_pool.get(pool, []) if r[0] < before]
        rows.sort(key=lambda r: -r[0])
        return Resp(200, {"data": {"attributes": {"ohlcv_list": rows[:int(params["limit"])]}}})


now = int(time.time())
t0 = now - 3 * 3600
cands = [[t0 + i * 60, 1.0 + i * 0.001, 1.01, 0.99, 1.0, 5] for i in range(180)]     # 3 saat, 180 mum
http = FakeHttp({"POOL1": cands}, {"M1": [("POOLX", 10), ("POOL1", 1000)], "M2": []})
d = tempfile.mkdtemp()
ar = Arsiv(Path(d) / "a.db")
budget = {"v": 100}
M = mummod.MumArsivi(ar, lambda: budget["v"], client=http)
M.min_interval = 0.0   # test hızlı
check("bütçe başlangıç", M.budget_left() == 100)
pool = asyncio.run(M.pool_of("M1"))
check("en hacimli havuz seçildi ve kaydedildi", pool == "POOL1" and M.durum("M1")["pool"] == "POOL1")
check("havuz önbellekten (istek yok)", asyncio.run(M.pool_of("M1")) == "POOL1" and len(http.calls) == 1)
n = asyncio.run(M.fetch("M1", t0 - 120, t0 + 3 * 3600))
check("mumlar yazıldı", n == 180 and ar.one("SELECT COUNT(*) n FROM lab1_mum WHERE mint='M1'")["n"] == 180)
check("kapsama", M.covered("M1", t0, t0 + 3600) and not M.covered("M1", t0 + 4 * 3600, t0 + 5 * 3600))
check("tekrar çekim idempotent", asyncio.run(M.fetch("M1", t0 - 120, t0 + 3 * 3600)) == 180 and ar.one("SELECT COUNT(*) n FROM lab1_mum")["n"] == 180)
# sayfalama: 1000'den çok mum
big = [[t0 - 2 * 86400 + i * 60, 1, 1, 1, 1, 1] for i in range(1500)]
http.candles_by_pool["POOL2"] = big
http.pools["M3"] = [("POOL2", 5)]
calls0 = len(http.calls)
n = asyncio.run(M.fetch("M3", t0 - 2 * 86400 - 120, t0 - 2 * 86400 + 1500 * 60))
check("sayfalı çekim 1500 mum, 1 havuz + 2 sayfa", n == 1500 and len(http.calls) - calls0 == 3)
# havuz yok
check("havuz bulunamadı -> None ve fails", asyncio.run(M.fetch("M2", t0, t0 + 60)) is None and M.durum("M2")["fails"] == 1)
check("404 token -> None", asyncio.run(M.fetch("MYOK", t0, t0 + 60)) is None)
# 429 yavaşlama
http.inject = [Resp(429), None]
iv0 = M.min_interval
M.min_interval = mummod.BASE_INTERVAL
orig_sleep = asyncio.sleep
slept = []


async def fast_sleep(s):
    slept.append(s)
    await orig_sleep(0)

mummod.asyncio.sleep = fast_sleep
try:
    j = asyncio.run(M._get("x/pools/POOL1/ohlcv/minute", {"before_timestamp": now, "limit": 10}))
finally:
    mummod.asyncio.sleep = orig_sleep
check("429: aralık büyüdü ve istek tekrarlandı", M.stats["r429"] == 1 and M.min_interval > mummod.BASE_INTERVAL and j is not None and any(s >= 10 for s in slept))
M.min_interval = 0.0
# bütçe tükenince durur
budget["v"] = len(http.calls) + 1
check("bütçe hesabı", M.budget_left() == 1)
http.pools["M4"] = [("POOL1", 1)]
http.pools["M5"] = [("POOL1", 1)]
res = asyncio.run(M.run_pass([("M4", t0, t0 + 3600), ("M5", t0, t0 + 3600)]))
check("bütçe bitince geçiş durdu", res["done"] <= 1 and M.budget_left() == 0 and M.stats["budget_waits"] >= 1)
budget["v"] = 10_000
# plan: kapsanan atlanır, kötü havuz atlanır, yeni önce
ar.x("UPDATE lab1_mum_durum SET fails=3 WHERE mint='M2'")
plan = M.plan([("M1", t0, t0 + 3600), ("M2", t0, t0 + 60), ("M6", t0 - 100, t0 + 60), ("M7", t0 + 100, t0 + 200), ("M7", t0, t0 + 50)])
check("plan: kapsanan ve 3 kez başarısız olan atlandı, aynı mint bir kez, yeni önce", [p[0] for p in plan] == ["M7", "M6"])
# canlı DB'de mumu olan atlanır (sahte canlı DB)
class FakeCanli:
    def one(self, sql, args=()):
        return {"n": 50} if args and args[0] == "M6" else {"n": 0}
plan2 = M.plan([("M6", t0, t0 + 60), ("M7", t0, t0 + 60)], FakeCanli())
check("canlı DB'de mumu olan plan dışı", [p[0] for p in plan2] == ["M7"])
http.pools["M7"] = [("POOL1", 1)]
res = asyncio.run(M.run_pass([("M7", t0, t0 + 3600)]))
check("run_pass: tamamlandı ve durum yazıldı", res["done"] == 1 and M.durum("M7")["done_until"] >= t0 + 3600 - 1)
check("ikinci geçişte plan boş", M.plan([("M7", t0, t0 + 3600)]) == [])
cov = M.coverage([("M1", t0, t0 + 3600), ("M7", t0, t0 + 3600), ("MZ", t0, t0 + 60)])
check("coverage 2/3", cov["n"] == 3 and cov["ok"] == 2 and abs(cov["pct"] - 66.67) < 0.1)
s = M.summary()
check("summary", s["mints"] >= 3 and s["rows"] >= 1680 and s["budget_left"] > 0)
check("kapalı bütçe (0) -> istek yok", (budget.__setitem__("v", 0), asyncio.run(M._get("x/tokens/M9/pools")))[1] is None)
ar.close()
bitir()
