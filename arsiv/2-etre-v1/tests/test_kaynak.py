"""Kaynak katmanı: canlı DB salt-okunur (yazma denemesi başarısız olmalı), panel özeti çözümü (nakit/açık/kapalı), etiketler, log kuyruğu."""
import sqlite3
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import kaynak
from etre.ayar import Ayar, DEFAULTS, deep_merge

d = tempfile.mkdtemp()
dbp = Path(d) / "f.db"
c = sqlite3.connect(dbp)
c.executescript("""
CREATE TABLE traders (id INTEGER PRIMARY KEY, handle TEXT, wallet TEXT, source TEXT, added_ts REAL, active INTEGER DEFAULT 1, removed_ts REAL, removed_code TEXT);
CREATE TABLE positions (id INTEGER PRIMARY KEY, book TEXT, real INTEGER, trader_id INTEGER, mint TEXT, symbol TEXT, status TEXT, opened_ts REAL, closed_ts REAL,
  cost_sol REAL, pnl_sol REAL, exit_reason TEXT, policy TEXT, realized_sol REAL, last_mark_sol REAL);
CREATE TABLE kopya_life (trader_id INTEGER PRIMARY KEY, state TEXT, since REAL, reason TEXT, until REAL, anchor REAL);
CREATE TABLE kopya_log (ts REAL, trader_id INTEGER, old TEXT, new TEXT, reason TEXT);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
INSERT INTO traders VALUES (1,'ali','W1','x',0,1,NULL,NULL);
INSERT INTO kopya_life VALUES (1,'onayli',0,'ok',NULL,0);
INSERT INTO kopya_log VALUES (100,1,'izleniyor','onayli','lab');
INSERT INTO positions(book, real, trader_id, mint, symbol, status, opened_ts, closed_ts, cost_sol, pnl_sol, exit_reason, policy) VALUES ('live',1,1,'M','SYM','closed',50,120,0.05,0.01,'trader_sold','copy');
INSERT INTO meta VALUES ('copy_since','1');
""")
c.commit()
c.close()
db = kaynak.CanliDB(dbp)
check("ok", db.ok())
check("traders", db.traders()[0]["handle"] == "ali")
check("kopya_life", db.kopya_life()[0]["state"] == "onayli" and db.kopya_life()[0]["handle"] == "ali")
check("kopya_log since", len(db.kopya_log(50)) == 1 and not db.kopya_log(100))
check("closed_real", db.closed_real(0)[0]["symbol"] == "SYM" and not db.closed_real(0, "exp:t10"))
check("meta", db.meta("copy_since") == "1" and db.meta("yok", 7) == 7)
check("hatalı sorgu boş liste", db.q("SELECT * FROM yok_tablo") == [] and db.errors == 1)
# salt-okunur: yazma denemesi başarısız
try:
    con = db._con()
    con.execute("INSERT INTO meta VALUES ('x','y')")
    con.commit()
    check("salt-okunur bağlantı yazdırmadı", False)
except sqlite3.OperationalError:
    check("salt-okunur bağlantı yazdırmadı", True)
check("etiket", kaynak.label("trader_sold") == "Trader sattı" and kaynak.label("bilinmez") == "bilinmez" and kaynak.label(None) == "-")
check("emoji temizliği", kaynak.no_emoji("🤝 kopya") == "kopya" and kaynak.no_emoji("abc") == "abc")
# panel özeti
p = kaynak.CanliPanel(lambda: "http://127.0.0.1:1", lambda: 20)
p.state = {"summary": {"mode": "live", "real": True, "paused": False, "sol_usd": 100.0, "cash_sol": 0.5, "open_value_sol": 0.6, "equity_sol": 1.1, "today_sol": -0.01, "uptime": 5},
           "kasa": {"nav": 1.1, "net_invested": 1.3, "profit": -0.2, "profit_pct": -15.0, "drawdown_pct": 16.0, "dd_lock": False,
                    "risk": {"day_pct": -5.0, "week_pct": -15.0, "size": 0.05, "block_tr": None, "state": "reduced"}},
           "wallet": {"pubkey": "CZ3Z", "balance": 0.5, "live_ready": True},
           "live_open": [{"real": True, "cost": 0.05, "pnl": -0.002, "symbol": "A"}, {"real": False, "cost": 0.05, "pnl": 1.0}],
           "kopya": {"roster": [{"id": 1, "state": "onayli", "roi": 0.1}, {"id": 2, "state": "izleniyor"}], "book": {"n": 3}}}
p.ok = True
k = p.kasa()
check("kasa ayrımı", k["cash"] == 0.5 and k["open_value"] == 0.6 and k["open_n"] == 1 and abs(k["open_pnl"] + 0.002) < 1e-9 and k["nav"] == 1.1)
check("risk alanları", k["day_pct"] == -5.0 and k["risk_state"] == "reduced" and k["wallet"] == "CZ3Z")
check("approved", [r["id"] for r in p.approved()] == [1])
check("open_positions yalnız gerçek", len(p.open_positions()) == 1)
lp = Path(d) / "app.log"
lp.write_text("\n".join(f"satır {i}" for i in range(500)), encoding="utf-8")
check("log_tail", kaynak.log_tail(lp, 3) == ["satır 497", "satır 498", "satır 499"] and kaynak.log_tail(Path(d) / "yok.log") == [])
# ayar: miras
fomo = Path(d) / "fomo.json"
fomo.write_text('{"keys": {"telegram_chat_id": "-5", "rpc2_http": "https://x.chainstack.com/abc"}, "mode": "live", "paused": false}', encoding="utf-8")
cfg = Ayar(Path(d) / "s.json", fomo)
check("sohbet id miras", cfg.telegram_chat_id == "-5" and cfg.rpc_http.startswith("https://x.chainstack") and cfg.fomo_mode == "live")
cfg.update({"keys": {"telegram_chat_id": "-9"}})
check("kendi sohbet id öncelikli", cfg.telegram_chat_id == "-9")
check("public anahtar gizler", cfg.public()["keys"]["telegram_token"] is False and cfg.public()["fomo"]["mode"] == "live")
check("deep_merge", deep_merge(DEFAULTS, {"lab2": {"roster_max": 5}})["lab2"]["roster_max"] == 5 and deep_merge(DEFAULTS, {})["lab2"]["poll_sec"] == 45)
bitir()
