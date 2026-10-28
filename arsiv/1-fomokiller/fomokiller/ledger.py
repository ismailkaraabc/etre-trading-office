"""Kasa muhasebesi (fon mantığı): para yatırma/çekme, pay (birim), birim değeri, zirve, geçmiş.

  NAV (kasa değeri) = serbest SOL + açık canlı pozisyonların değeri
  Para yatırılınca o anki birim değerinden PAY verilir, çekilince pay iade edilir.
  Birim değeri (NAV / pay) sadece işlemlerle değişir -> düşüş/kâr ölçümü yatırma/çekmeden etkilenmez.

Cüzdana dışarıdan gelen/giden SOL otomatik tanınır (sadece gerçek modda; botun kendi cüzdanı):
  - işlem defterinde (txs) OLMAYAN,
  - sadece System Program transferi içeren (token hareketi yok),
  - en az min_flow_sol büyüklüğündeki işlemler.
Botun kendi işlemleri (alım, satım, hesap kapatma, deneme, para çekme) defterde olduğu için karışmaz.
Küçük "toz" gönderimler (spam) sayılmaz.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta

log = logging.getLogger("ledger")
SYSTEM_PROGRAM = "11111111111111111111111111111111"
COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
# Memo programları (v1, v2): borsalar çekimlere not ekleyebilir; para taşımaz, transferin para yatırma sayılmasını engellemesin
MEMO_PROGRAMS = {"Memo1UhkJRfHyvLMcVucJwxXeuD728EqVDDwQDxFMNo", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"}
MIN_FLOW_SOL = 0.01
EMPTY_NAV_SOL = 0.01  # kasa bunun altındaysa "boş cüzdan": düşüş/zirve hesaplanmaz (sahte %100 düşüş kilidi olmasın)

SCHEMA = """
CREATE TABLE IF NOT EXISTS cashflows (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, sig TEXT UNIQUE, kind TEXT,   -- deposit | withdraw | reset
    sol REAL, units REAL, npu REAL, sol_usd REAL, mode TEXT, note TEXT
);
CREATE TABLE IF NOT EXISTS nav_history (ts REAL, mode TEXT, nav REAL, units REAL, npu REAL, sol_usd REAL);
CREATE INDEX IF NOT EXISTS idx_nav_ts ON nav_history(mode, ts);
"""


def classify_flow(tx: dict, wallet: str, min_sol: float = MIN_FLOW_SOL) -> float | None:
    """Dışarıdan para yatırma (+SOL) / çekme (-SOL) ise miktar, değilse None. Saf fonksiyon (test edilir)."""
    if not isinstance(tx, dict):
        return None
    meta = tx.get("meta") or {}
    if meta.get("err"):
        return None
    msg = (tx.get("transaction") or {}).get("message") or {}
    keys = [k.get("pubkey") if isinstance(k, dict) else k for k in msg.get("accountKeys") or []]
    if wallet not in keys:
        return None
    for b in (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or []):
        if b.get("owner") == wallet:
            return None  # token hareketi var: alım/satım/hesap işlemi, para transferi değil
    progs = {i.get("programId") for i in msg.get("instructions") or []}
    if not progs or not progs <= {SYSTEM_PROGRAM, COMPUTE_BUDGET, *MEMO_PROGRAMS}:
        return None
    for i in msg.get("instructions") or []:
        if i.get("programId") == SYSTEM_PROGRAM:
            t = (i.get("parsed") or {}).get("type") if isinstance(i.get("parsed"), dict) else None
            if t not in ("transfer", "transferWithSeed"):
                return None
    idx = keys.index(wallet)
    pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
    if idx >= len(pre) or idx >= len(post):
        return None
    delta = (post[idx] - pre[idx]) / 1e9
    if delta < 0:  # giden transferde ücreti biz ödedik; çekilen tutar ücret hariç
        delta += (meta.get("fee") or 0) / 1e9
    return round(delta, 9) if abs(delta) >= min_sol else None


class Ledger:
    def __init__(self, db):
        self.db = db
        self.db.db.executescript(SCHEMA)
        self.db.db.commit()

    # -- pay hesabı
    def units(self, mode: str) -> float:
        r = self.db.one("SELECT COALESCE(SUM(units),0) u FROM cashflows WHERE mode=?", (mode,))
        return r["u"] or 0.0

    def net_invested(self, mode: str) -> float:
        r = self.db.one("SELECT COALESCE(SUM(CASE WHEN kind='deposit' THEN sol WHEN kind='withdraw' THEN -sol "
                        "ELSE 0 END),0) s FROM cashflows WHERE mode=?", (mode,))
        return r["s"] or 0.0

    def deposits(self, mode: str) -> float:
        return self.db.one("SELECT COALESCE(SUM(sol),0) s FROM cashflows WHERE mode=? AND kind='deposit'",
                           (mode,))["s"] or 0.0

    def withdrawn(self, mode: str) -> float:
        return self.db.one("SELECT COALESCE(SUM(sol),0) s FROM cashflows WHERE mode=? AND kind='withdraw'",
                           (mode,))["s"] or 0.0

    def npu(self, nav: float, mode: str) -> float:
        u = self.units(mode)
        return nav / u if u > 0 else 1.0

    def record(self, mode: str, kind: str, sol: float, nav_before: float, sig: str | None = None,
               sol_usd: float | None = None, note: str = "") -> bool:
        """Para hareketi kaydı: yatırmada pay verilir, çekmede pay iade edilir (o anki birim değeriyle)."""
        u = self.units(mode)
        npu = nav_before / u if u > 0 and nav_before > 0 else 1.0
        units = sol / npu if kind == "deposit" else -sol / npu
        if kind != "deposit" and u + units < 1e-9 * max(1.0, u):
            units = -u  # tamamı çekildi: kayan nokta artığı (1e-12 pay) sonraki birim değerini sonsuza çıkarmasın
        try:
            self.db.x("INSERT INTO cashflows(ts, sig, kind, sol, units, npu, sol_usd, mode, note) VALUES "
                      "(?,?,?,?,?,?,?,?,?)", (time.time(), sig, kind, sol, units, npu, sol_usd, mode, note))
        except Exception:  # noqa: BLE001 - aynı imza ikinci kez (zaten kayıtlı)
            return False
        log.info("KASA: %s %.4f SOL (birim değeri %.4f, pay %+.4f)", kind, sol, npu, units)
        return True

    def reset(self, mode: str, nav: float, note: str = "başlangıç"):
        """Pay hesabını şimdiki kasa değerinden yeniden başlat (birim değeri 1.0)."""
        self.db.x("DELETE FROM cashflows WHERE mode=?", (mode,))
        self.db.x("INSERT INTO cashflows(ts, sig, kind, sol, units, npu, mode, note) VALUES (?,?,?,?,?,?,?,?)",
                  (time.time(), None, "deposit", nav, nav, 1.0, mode, note))
        self.db.set_meta(f"hwm_{mode}", 1.0)
        self.db.set_meta(f"sweeps_done_{mode}", "")
        self.db.set_meta(f"dd_lock_{mode}", "")

    def ensure_started(self, mode: str, nav: float):
        if not self.db.one("SELECT 1 FROM cashflows WHERE mode=? LIMIT 1", (mode,)) and nav > 0:
            self.reset(mode, nav, "otomatik başlangıç")

    # -- zirve ve geçmiş
    def peak(self, mode: str, npu: float) -> float:
        """Kayıtlı zirve (yazmaz). Zirveyi sadece kasa döngüsü hwm() ile yazar: kaydı gecikmiş bir para yatırma
        birim değerini geçici şişirip zirveyi kalıcı bozmasın."""
        h = float(self.db.get_meta(f"hwm_{mode}") or 0)
        return max(h, npu) if h else npu

    def hwm(self, mode: str, npu: float) -> float:
        h = float(self.db.get_meta(f"hwm_{mode}") or 0)
        if npu > h:
            self.db.set_meta(f"hwm_{mode}", npu)
            return npu
        return h or npu

    def snapshot(self, mode: str, nav: float, sol_usd: float | None):
        u = self.units(mode)
        self.db.x("INSERT INTO nav_history(ts, mode, nav, units, npu, sol_usd) VALUES (?,?,?,?,?,?)",
                  (time.time(), mode, nav, u, nav / u if u > 0 else 1.0, sol_usd))

    def started(self, mode: str) -> float:
        """Bu modun pay hesabının (son) başlangıcı: ilk para kaydı. Temiz başlangıçta eski kayıtlar başka moda taşınır."""
        r = self.db.one("SELECT MIN(ts) t FROM cashflows WHERE mode=?", (mode,))
        return float(r["t"] or 0) if r else 0.0

    def npu_at(self, mode: str, ts: float, default: float) -> float:
        """ts anındaki (ya da sonraki ilk) birim değeri. Kasa yeniden başlatıldıysa önceki geçmiş sayılmaz (8 Ekim v5:
        gece yarısının eski birim değeri 0,893 alınıp "bugün +%12" görünüyordu -> günlük kayıp limiti şişiyordu)."""
        ts = max(ts, self.started(mode))
        r = self.db.one("SELECT npu FROM nav_history WHERE mode=? AND ts>=? ORDER BY ts LIMIT 1", (mode, ts))
        return r["npu"] if r else default

    @staticmethod
    def day_start(now: float | None = None) -> float:
        d = datetime.fromtimestamp(now or time.time()).replace(hour=0, minute=0, second=0, microsecond=0)
        return d.timestamp()

    @staticmethod
    def week_start(now: float | None = None) -> float:
        d = datetime.fromtimestamp(now or time.time()).replace(hour=0, minute=0, second=0, microsecond=0)
        return (d - timedelta(days=d.weekday())).timestamp()

    def curve(self, mode: str, points: int = 300) -> list[list[float]]:
        rows = self.db.q("SELECT ts, npu FROM nav_history WHERE mode=? AND ts>=? ORDER BY ts", (mode, self.started(mode)))
        out = [[r["ts"], round((r["npu"] - 1) * 100, 3)] for r in rows]
        if len(out) > points:
            step = len(out) / points
            out = [out[int(i * step)] for i in range(points)] + [out[-1]]
        return out
