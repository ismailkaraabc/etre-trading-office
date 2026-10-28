"""Lab 2 gölge kopya: anlık görüntü farkı -> gölge aç / büyüt / azalt / kapat / yön değiştir; ilk görüş kopyalanmaz;
HIP-3 dex çağrısı; kanıt (büzülmüş) ve sim kadrosu seçimi (kanıtlı > ısınma, olumsuz alınmaz)."""
import asyncio
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import golge as gmod, lab2
from etre.arsiv import Arsiv
from etre.ayar import Ayar


def st(*pos):
    return {"assetPositions": [{"position": {"coin": c, "szi": str(s), "positionValue": str(abs(s) * px), "entryPx": str(px),
                                             "leverage": {"type": "cross", "value": 5}}} for c, s, px in pos]}


class FakeHL:
    weight_min, errors, limited = 0, 0, 0

    def __init__(self):
        self.main, self.xyz, self.calls = {}, {}, []

    async def state(self, addr, dex=None):
        self.calls.append((addr, dex))
        return (self.xyz if dex else self.main).get(addr, {"assetPositions": []})


d = tempfile.mkdtemp()
cfg = Ayar(Path(d) / "s.json", Path(d) / "nofomo.json")
cfg.update({"lab2": {"ws": False, "golge_kasa": 10000, "slippage": 0.0, "taker_fee": 0.0}})
ar = Arsiv(Path(d) / "a.db")
fake = FakeHL()
L = lab2.Lab2(cfg, ar, fake)
G = L.golge
check("parse_state px = değer/büyüklük", gmod.parse_state(st(("BTC", 2, 100)))["BTC"]["px"] == 100)
ar.x("INSERT INTO hl_traders(addr, state, acct, score) VALUES ('0xa','lab',100000,1)")
fake.main["0xa"] = st(("BTC", 1, 100))
asyncio.run(G.tur())
check("ilk görüş kopyalanmaz", not G.acik("0xa"))
check("HIP-3 dex de okundu", ("0xa", "xyz") in fake.calls)
fake.main["0xa"] = st(("BTC", 1, 100), ("ETH", 10, 50))
asyncio.run(G.tur())
check("yeni pozisyon açıldı", "ETH" in G.acik("0xa") and "BTC" not in G.acik("0xa"))
fake.main["0xa"] = st(("BTC", 1, 100), ("ETH", 20, 60))
asyncio.run(G.tur())
p = G.acik("0xa")["ETH"]
check("büyüme: ortalama giriş", abs(p["entry"] - 55) < 1e-9 and abs(p["sz"] - 20 * 0.1) < 1e-9)
fake.main["0xa"] = st(("BTC", 1, 100), ("ETH", 10, 66))
asyncio.run(G.tur())
check("azaltma yarı", abs(G.acik("0xa")["ETH"]["sz"] - 1.0) < 1e-9)
fake.xyz["0xa"] = st(("xyz:DELL", -5, 400))
fake.main["0xa"] = st(("BTC", 1, 100))
asyncio.run(G.tur())
rows = ar.q("SELECT * FROM hl_golge_pos WHERE coin='ETH'")
check("kapanış + getiri", rows[0]["status"] == "closed" and rows[0]["ret"] > 0.15)
check("HIP-3 short açıldı", G.acik("0xa")["xyz:DELL"]["side"] == "short")
fake.xyz["0xa"] = st(("xyz:DELL", 5, 380))
asyncio.run(G.tur())
dl = ar.q("SELECT * FROM hl_golge_pos WHERE coin='xyz:DELL' ORDER BY id")
check("yön değişimi: short kapandı kârda, long açıldı", dl[0]["status"] == "closed" and dl[0]["ret"] > 0 and dl[1]["side"] == "long")
# uzun boşluk -> açıklar geçersiz, yeniden başlar
ar.x("UPDATE hl_golge_snap SET ts=ts-100000")
asyncio.run(G.tur())
check("veri boşluğu: açık gölge void", not G.acik("0xa") and ar.one("SELECT COUNT(*) n FROM hl_golge_pos WHERE status='void'")["n"] >= 1)
# kanıt ve kadro seçimi
now = time.time()
for addr, rets in (("0xgood", [0.05] * 6), ("0xbad", [-0.05] * 6), ("0xnew", [0.2])):
    ar.x("INSERT INTO hl_traders(addr, state, acct, score) VALUES (?,?,?,?)", (addr, "lab", 100000, 0.5 if addr != "0xnew" else 0.9))
    for r in rets:
        ar.x("INSERT INTO hl_golge_pos(addr, coin, side, opened_ts, closed_ts, entry, sz, cost_ntl, status, ret) "
             "VALUES (?,?,?,?,?,1,1,1,'closed',?)", (addr, "SOL", "long", now - 100, now - 50, r))
kn = G.kanit()
check("kanıt: iyi kanıtlı, kötü olumsuz, yeni az", kn["0xgood"][0] == "kanitli" and kn["0xbad"][0] == "olumsuz" and kn["0xnew"][0] == "az")
cfg.update({"lab2": {"isinma_min": 2}})
ev = L.kadro_sec(["0xgood", "0xbad", "0xnew"], {}, now)
st_ = {r["addr"]: r["state"] for r in ar.q("SELECT addr, state FROM hl_traders")}
check("kadro: kanıtlı + ısınma, olumsuz yok", st_["0xgood"] == "onayli" and st_["0xnew"] == "onayli" and st_["0xbad"] == "lab")
check("terfi olayı", any(e["addr"] == "0xgood" and e["new"] == "onayli" for e in ev))
ar.close()
bitir()
