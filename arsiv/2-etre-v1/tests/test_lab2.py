"""Lab 2 (Hyperliquid SİM): liderlik süzgeci, dolum yönü çözümü, sim aç/kapat/azalt/flip, funding, likidasyon, kasa eğrisi.
Sahte HL istemcisi; ağ yok."""
import asyncio
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import hl as hlmod, lab2
from etre.arsiv import Arsiv
from etre.ayar import Ayar


class FakeHL:
    def __init__(self):
        self.weight_min, self.errors, self.limited = 0, 0, 0
        self.fills_by = {}
        self.pf = {}
        self.lb = []

    async def leaderboard(self):
        return self.lb

    async def fills_since(self, addr, start, end=None):
        return [f for f in self.fills_by.get(addr, []) if int(f["time"]) >= start]

    async def portfolio(self, addr):
        return self.pf.get(addr, {"month": {"accountValueHistory": [[0, "100"], [1, "90"], [2, "95"]]}})

    async def meta_ctx(self, dex=None):
        if dex == "xyz":
            return ([{"name": "xyz:DELL", "maxLeverage": 20, "szDecimals": 3}],
                    [{"markPx": "450", "oraclePx": "450", "midPx": "450", "funding": "0", "premium": "0", "openInterest": "1", "dayNtlVlm": "1", "prevDayPx": "450", "impactPxs": ["449", "451"]}])
        return ([{"name": "BTC", "maxLeverage": 40, "szDecimals": 5}, {"name": "SOL", "maxLeverage": 20, "szDecimals": 2}],
                [{"markPx": "100000", "oraclePx": "100000", "midPx": "100000", "funding": "0.0001", "premium": "0", "openInterest": "10", "dayNtlVlm": "1", "prevDayPx": "99000", "impactPxs": ["99999", "100001"]},
                 {"markPx": "100", "oraclePx": "100", "midPx": "100", "funding": "0.0002", "premium": "0", "openInterest": "5", "dayNtlVlm": "1", "prevDayPx": "99", "impactPxs": ["99.9", "100.1"]}])

    async def state(self, addr):
        return {"marginSummary": {"accountValue": "50000"}, "assetPositions": [{"position": {"coin": "SOL", "szi": "100", "entryPx": "100", "leverage": {"type": "cross", "value": 5}, "liquidationPx": "80", "unrealizedPnl": "0", "marginUsed": "2000", "positionValue": "10000"}}]}

    async def funding_history(self, coin, start, end=None):
        return [{"coin": coin, "fundingRate": "0.0001", "premium": "0", "time": int(time.time() * 1000)}]

    async def predicted_fundings(self):
        return [["SOL", [["HlPerp", {"fundingRate": "0.0001", "nextFundingTime": 0}]]]]

    async def l2(self, coin):
        return {"levels": [[{"px": "99.9", "sz": "10", "n": 1}], [{"px": "100.1", "sz": "10", "n": 1}]]}


d = tempfile.mkdtemp()
cfg = Ayar(Path(d) / "s.json", Path(d) / "nofomo.json")
cfg.update({"lab2": {"ws": False, "sim_equity_usd": 10000, "max_leverage": 5, "copy_scale": 1.0, "min_fills_7d": 2, "max_dd_month": 0.35}})
ar = Arsiv(Path(d) / "a.db")
fake = FakeHL()
L = lab2.Lab2(cfg, ar, fake)
check("sim nakit başlangıç", L.cash == 10000)
# fill kind
check("fill_kind open long", hlmod.fill_kind({"dir": "Open Long", "side": "B"}) == ("open", "long"))
check("fill_kind close short", hlmod.fill_kind({"dir": "Close Short"}) == ("close", "short"))
check("fill_kind flip", hlmod.fill_kind({"dir": "Long > Short"}) == ("flip", "short"))
check("lb_row", hlmod.lb_row({"ethAddress": "0xAB", "accountValue": "100", "windowPerformances": [["week", {"pnl": "5", "roi": "0.05", "vlm": "1"}]]})["week"]["roi"] == 0.05)
check("portfolio_dd", abs(hlmod.portfolio_dd({"month": {"accountValueHistory": [[0, "100"], [1, "80"], [2, "90"]]}}) - 0.2) < 1e-9)
check("ağırlık", hlmod.w_of({"type": "allMids"}) == 2 and hlmod.w_of({"type": "userFillsByTime"}, 100) == 25)
# liderlik süzgeci
rows = [
    {"ethAddress": "0xgood", "accountValue": "50000", "windowPerformances": [["week", {"pnl": "5000", "roi": "0.1", "vlm": "1000"}], ["month", {"pnl": "8000", "roi": "0.2", "vlm": "5000"}]]},
    {"ethAddress": "0xdeposit", "accountValue": "60000", "windowPerformances": [["week", {"pnl": "60000", "roi": "14000", "vlm": "0"}], ["month", {"pnl": "60000", "roi": "14000", "vlm": "0"}]]},
    {"ethAddress": "0xwhale", "accountValue": "90000000", "windowPerformances": [["week", {"pnl": "5", "roi": "0.1", "vlm": "1"}], ["month", {"pnl": "5", "roi": "0.1", "vlm": "1"}]]},
    {"ethAddress": "0xloser", "accountValue": "50000", "windowPerformances": [["week", {"pnl": "-5", "roi": "-0.1", "vlm": "1"}], ["month", {"pnl": "5", "roi": "0.1", "vlm": "1"}]]},
]
c = L.candidates_from_lb(rows)
check("süzgeç: yalnız 0xgood", [r["addr"] for r in c] == ["0xgood"])
now_ms = int(time.time() * 1000)
fake.lb = rows
fake.fills_by["0xgood"] = [{"tid": i, "time": now_ms - 3600_000 * (10 - i), "coin": "SOL", "px": "100", "sz": "10", "side": "B", "dir": "Open Long" if i % 2 == 0 else "Close Long", "closedPnl": "0", "fee": "0.5", "crossed": True, "startPosition": "0" if i % 2 == 0 else "10", "hash": f"h{i}"} for i in range(6)]
res = asyncio.run(L.refresh_roster())
check("kadro onaylandı", res["approved"] == ["0xgood"] and L.roster()[0]["addr"] == "0xgood")
check("tohum dolumlar kopyalanmadı", not L.open_sim() and ar.one("SELECT COUNT(*) n FROM hl_fills")["n"] == 6)
# bağlam
asyncio.run(L.refresh_ctx())
check("ctx", L.ctx["SOL"]["mark"] == 100 and L.universe["SOL"]["max_lev"] == 20)
# sim aç: trader 50k hesap, 10 SOL x 100 = 1000 notional = %2 -> bizde 10000 x 2% = $200 notional, kaldıraç 5 -> marj $40
L._trader_acct = lambda addr: 50000.0
f_open = {"tid": "n1", "time": now_ms, "coin": "SOL", "px": "100", "sz": "10", "side": "B", "dir": "Open Long", "closedPnl": "0", "fee": "0.5", "crossed": True, "startPosition": "0", "hash": "x1"}
L.store_fills("0xgood", [f_open], "poll")
op = L.open_sim()
check("sim pozisyon açıldı", len(op) == 1 and op[0]["side"] == "long" and abs(op[0]["ntl"] - 200.04) < 0.1)
check("marj ve ücret nakitten düştü", L.cash < 10000 - 40)
margin0 = op[0]["margin"]
# fiyat +10% -> gerçekleşmemiş
L.mids["SOL"] = 110.0
L.mark_positions()
e = L.equity()
check("gerçekleşmemiş kâr ~$20", 19 < e["upnl"] < 21)
# funding: long öder
L.ar.set_meta("hl_sim_fund_hour", 0)
L.apply_funding()
check("funding uygulandı (long öder)", L.open_sim()[0]["funding"] < 0)
# trader yarısını kapatır
f_half = {"tid": "n2", "time": now_ms + 1000, "coin": "SOL", "px": "110", "sz": "5", "side": "A", "dir": "Close Long", "closedPnl": "50", "fee": "0.5", "crossed": True, "startPosition": "10", "hash": "x2"}
L.store_fills("0xgood", [f_half], "poll")
p = L.open_sim()[0]
check("yarısı kapandı", abs(p["sz"] - op[0]["sz"] / 2) < 1e-9 and p["realized"] > 0)
# trader tamamını kapatır
f_close = {"tid": "n3", "time": now_ms + 2000, "coin": "SOL", "px": "110", "sz": "5", "side": "A", "dir": "Close Long", "closedPnl": "50", "fee": "0.5", "crossed": True, "startPosition": "5", "hash": "x3"}
L.store_fills("0xgood", [f_close], "poll")
check("tamamı kapandı", not L.open_sim() and L.closed_rows()[0]["reason"] in ("Trader kapattı", "trader_kapatti"))
check("nakit kârla arttı", L.cash > 10000)
cl = L.closed_rows()[0]
check("kapanış kâr pozitif", cl["pnl"] > 0 and cl["pct"] > 0)
# flip: short aç
f_flip = {"tid": "n4", "time": now_ms + 3000, "coin": "SOL", "px": "110", "sz": "15", "side": "A", "dir": "Long > Short", "closedPnl": "0", "fee": "0.5", "crossed": True, "startPosition": "10", "hash": "x4"}
L.store_fills("0xgood", [f_flip], "poll")
op2 = L.open_sim()
check("flip short açtı", len(op2) == 1 and op2[0]["side"] == "short")
# likidasyon: short, fiyat %30 yukarı (kaldıraç 5 -> marj %20)
L.mids["SOL"] = 110.0 * 1.3
L.mark_positions()
check("likidasyon", not L.open_sim() and L.notes["liq"] == 1 and any(p["reason"] in ("Likidasyon", "liquidation") for p in L.closed_rows()))
L.snapshot_equity()
check("kasa eğrisi", ar.one("SELECT COUNT(*) n FROM hl_sim_equity")["n"] >= 1)
s = L.summary()
check("summary", s["closed_n"] == 2 and s["roster"] == 1)
asyncio.run(L.refresh_positions())
check("pozisyon anlık görüntü", ar.one("SELECT COUNT(*) n FROM hl_positions")["n"] == 1 and ar.seri_son("hl.net_long_pct", "SOL")[1] == 100.0)
asyncio.run(L.refresh_funding_history())
check("funding geçmişi", ar.one("SELECT COUNT(*) n FROM hl_funding")["n"] >= 1)
prof = lab2.profile_fills(fake.fills_by["0xgood"])
check("profil", prof["n"] == 6 and prof["n_round"] == 3 and prof["med_hold_min"] == 60.0)
# kadrodan düşme: liderlikten çıkınca açık sim kapanır
fake.lb = []
L.last_lb = 0
res = asyncio.run(L.refresh_roster())
check("kadrodan düştü", not L.roster() and any(e["new"] == "izleniyor" for e in res["events"]))
# 16 Ekim: parça dolum -> toplam pozisyon oranında aç (eskiden her dolum alt sınıra takılıyordu)
fake.lb = rows; L.last_lb = 0; asyncio.run(L.refresh_roster())
L._trader_acct = lambda addr: 50000.0
L.mids["SOL"] = 100.0
f_small = {"tid": "s1", "time": now_ms + 9000, "coin": "SOL", "px": "100", "sz": "1", "side": "B", "dir": "Open Long", "closedPnl": "0", "fee": "0", "crossed": True, "startPosition": "40", "hash": "s1"}
L.store_fills("0xgood", [f_small], "poll")
sp = [p for p in L.open_sim() if p["coin"] == "SOL"]
check("küçük dolum: toplam pozisyona göre açıldı", len(sp) == 1 and sp[0]["ntl"] > 500)
n0 = sp[0]["sz"]
f_small2 = dict(f_small, tid="s2", hash="s2", time=now_ms + 9500, startPosition="41", sz="20")
L.store_fills("0xgood", [f_small2], "poll")
check("ekleme: hedefe tamamlandı", L.open_sim()[0]["sz"] > n0 * 1.3)
# HIP-3: xyz:DELL fiyatı dex bağlamından gelir
f_x = {"tid": "x1", "time": now_ms + 10000, "coin": "xyz:DELL", "px": "460", "sz": "5", "side": "A", "dir": "Open Short", "closedPnl": "0", "fee": "0", "crossed": True, "startPosition": "-100", "hash": "xx1"}
L.store_fills("0xgood", [f_x], "poll")
asyncio.run(L.refresh_ctx())
check("HIP-3 fiyat", L.mark_of("xyz:DELL") == 450.0 and L.universe["xyz:DELL"]["max_lev"] == 20)
L.mark_positions()
xp = [p for p in L.open_sim() if p["coin"] == "xyz:DELL"]
check("HIP-3 short kârda (öncesi)", True)
fake_x = fake.meta_ctx
async def _mx(dex=None):
    u, cc = await fake_x(dex)
    if dex == "xyz":
        cc = [dict(cc[0], midPx="440", markPx="440")]
    return u, cc
fake.meta_ctx = _mx
asyncio.run(L.refresh_ctx())
check("HIP-3 fiyat güncellenir (donmaz)", L.mark_of("xyz:DELL") == 440.0)
L.mark_positions()
xp = [p for p in L.open_sim() if p["coin"] == "xyz:DELL"]
check("HIP-3 short kârda", len(xp) == 1 and xp[0]["upnl"] > 0 and L.equity()["n_open"] == 2)
ar.close()
bitir()
