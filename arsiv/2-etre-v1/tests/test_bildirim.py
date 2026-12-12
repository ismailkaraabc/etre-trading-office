"""Telegram devri: gözcünün alım / satış / kısmi satış bildirimleri ve denetçinin canlı kayıt iletimi (sahte çekirdek, sahte canlı DB)."""
import asyncio
import json
import sqlite3
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import ajan as ajanmod
from etre.arsiv import Arsiv
from etre.ayar import Ayar
from etre.kaynak import CanliDB

d = tempfile.mkdtemp()
ajanmod.AJANLAR_DIR = Path(d) / "ajanlar"
dbp = Path(d) / "f.db"
c = sqlite3.connect(dbp)
c.executescript("""
CREATE TABLE traders (id INTEGER PRIMARY KEY, handle TEXT, wallet TEXT, source TEXT, added_ts REAL, active INTEGER DEFAULT 1, removed_ts REAL, removed_code TEXT);
CREATE TABLE positions (id INTEGER PRIMARY KEY, book TEXT, real INTEGER, trader_id INTEGER, mint TEXT, symbol TEXT, status TEXT, opened_ts REAL, closed_ts REAL,
  cost_sol REAL, pnl_sol REAL, exit_reason TEXT, policy TEXT, realized_sol REAL, last_mark_sol REAL, chase_pct REAL, order_usd REAL, trader_usd REAL);
CREATE TABLE kopya_life (trader_id INTEGER PRIMARY KEY, state TEXT, since REAL, reason TEXT, until REAL, anchor REAL);
CREATE TABLE kopya_log (ts REAL, trader_id INTEGER, old TEXT, new TEXT, reason TEXT);
CREATE TABLE txs (id INTEGER PRIMARY KEY, ts REAL, kind TEXT, position_id INTEGER, mint TEXT, sig TEXT, status TEXT, applied INTEGER, ctx TEXT, result TEXT, fee_sol REAL, error TEXT);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
INSERT INTO traders VALUES (1,'ali','W1','x',0,1,NULL,NULL);
INSERT INTO kopya_life VALUES (1,'onayli',0,'ok',NULL,0);
""")
c.commit()
c.close()


class FakeTg:
    enabled = True
    ok = True

    def stats(self):
        return {"n": 0, "loud": 0, "commands": 0, "avg_reply_ms": 0, "enabled": True}


class FakePanel:
    ok = True
    state = {"kopya": {"roster": [{"id": 1, "state": "onayli", "roi": 0.12, "n": 6}]}, "live_open": [], "summary": {"real": True}}

    def kasa(self):
        return {"sol_usd": 100.0, "real": True, "ok": True}

    def roster(self):
        return self.state["kopya"]["roster"]

    def open_positions(self):
        return []

    def health(self):
        return {}

    def jup(self):
        return {}

    def logs(self, lvl=()):
        return []

    fails = 0


class Core:
    def __init__(self):
        self.cfg = Ayar(Path(d) / "s.json", Path(d) / "nofomo.json")
        self.ar = Arsiv(Path(d) / "a.db")
        self.db = CanliDB(dbp)
        self.panel = FakePanel()
        self.tg = FakeTg()
        self.ajanlar = {}
        self.kuyruk = []
        self.haberler = []
        self.hl = None
        self.lab2 = type("L", (), {"roster": staticmethod(lambda: []), "summary": staticmethod(lambda: {})})()

    async def in_thread(self, fn, *args):
        return fn(*args)

    def haberci_kuyruk(self, kind, veri):
        self.kuyruk.append((kind, veri))

    def haber(self, kaynak, tur, metin, onem=1, tg=None):
        self.haberler.append((kaynak, tur, metin))
        if tg:
            self.kuyruk.append(("metin_sesli", tg))

    def oda_foto(self, rid, caption, silent=True, bubbles=None, bekle=0.0):
        self.kuyruk.append(("oda_foto", (rid, caption, silent, bubbles)))


core = Core()
from etre.ajanlar.teyze import Gozcu  # noqa: E402
g = Gozcu(core)
core.ajanlar["gozcu"] = g
asyncio.run(g.calis())
check(f"ilk tur: bildirim yok (hata: {g.last_error})", g.errors == 0 and not [x for x in core.kuyruk if x[0] != "oda_foto"])
now = time.time()
c = sqlite3.connect(dbp)
c.execute("INSERT INTO positions(id, book, real, trader_id, mint, symbol, status, opened_ts, cost_sol, chase_pct, order_usd, trader_usd) VALUES (10,'live',1,1,'M','TOK','open',?,0.05,1.2,300,300)", (now,))
c.execute("INSERT INTO txs(ts, kind, position_id, mint, sig, status, applied, ctx, result) VALUES (?,'sell',10,'M','s1','confirmed',1,?,?)",
          (now + 1, json.dumps({"op": "copy_tp", "frac": 0.6667, "mult": 1.5}), json.dumps({"sol_received": 0.04, "tokens": 5})))
c.commit()
asyncio.run(g.calis())
kinds = [k for k, _ in core.kuyruk if k != "oda_foto"]
texts = [v for k, v in core.kuyruk if k != "oda_foto"]
check("alım bildirimi", any("Alım" in t and "TOK" in t and "$5,00" in t for t in texts))
check("kâr satışı bildirimi", any("Kâr satışı" in t and "1,5x" in t and "%67" in t for t in texts))
check("hepsi sesli", all(k == "metin_sesli" for k in kinds))
core.kuyruk[:] = [x for x in core.kuyruk if x[0] != "oda_foto"]
n0 = len(core.kuyruk)
c.execute("UPDATE positions SET status='closed', closed_ts=?, pnl_sol=0.012, exit_reason='trader_sold' WHERE id=10", (now + 2,))
c.commit()
asyncio.run(g.calis())
core.kuyruk[:] = [x for x in core.kuyruk if x[0] != "oda_foto"]
texts = [v for _, v in core.kuyruk[n0:]]
check("satış bildirimi", any("Satış" in t and "+$1,20" in t and "Trader sattı" in t and "ali" in t for t in texts))
asyncio.run(g.calis())
core.kuyruk[:] = [x for x in core.kuyruk if x[0] != "oda_foto"]
check("tekrar tur: aynı olay ikinci kez gitmez", len(core.kuyruk) == n0 + 1)
check("kalıcı imleçler", float(core.ar.get_meta("gozcu_last_open")) >= now and float(core.ar.get_meta("gozcu_last_tx")) >= now + 1)
# denetçi: canlı kayıt iletimi
from etre.ajanlar import denetim as dmod  # noqa: E402
logp = Path(d) / "app.log"
dmod.FOMO_LOG = logp
D = dmod.Denetci(core)
core.ajanlar["denetci"] = D
stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 5))
logp.write_text("\n".join([f"{stamp} INFO engine: SİNYAL x buy", f"{stamp} WARNING executor: GERÇEK SATIŞ BAŞARISIZ ABC: rota yok",
                           f"{stamp} WARNING app: olay döngüsü 2.1 sn takıldı", f"{stamp} ERROR engine: Düşüş kilidi · zirveden −%30"]), encoding="utf-8")
core.kuyruk.clear()
asyncio.run(D.calis())
texts = [v for _, v in core.kuyruk]
texts = [v for k, v in core.kuyruk if k == "metin_sesli"]
check("önemli satırlar iletildi (2), sıradan WARNING iletilmedi", D.errors == 0 and len(texts) == 2 and any("BAŞARISIZ" in t for t in texts) and any("Düşüş kilidi" in t for t in texts))
asyncio.run(D.calis())
check("aynı satır ikinci kez iletilmez", len([1 for k, _ in core.kuyruk if k == "metin_sesli"]) == 2 and D.iletilen == 2)
core.ar.close()
bitir()
