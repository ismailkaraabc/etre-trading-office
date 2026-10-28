"""LAB 2 GÖLGE KOPYA (16 Ekim 2026, kullanıcı: "lab kadrosunu genişlet, lab iyi sonuç verirse sim'e al").

Sim kasası yalnız kadroyu (onaylı) kopyalar; kurul bu yüzden kadro dışındaki trader'lar için 'bizim kopya sonucumuz'
bilgisine sahip değildi. Gölge: izlenen TÜM trader'ların (onaylı + lab + izleniyor) pozisyonları golge_sec saniyede bir
clearinghouseState ile okunur (ağırlık 2; HIP-3 borsaları için dex başına ek çağrı) ve kâğıt üzerinde kopyalanır:
  - yeni pozisyon / büyüme / küçülme / kapanış / yön değişimi -> bizim gölge pozisyonumuz aynı oranda,
  - fiyat = o anki pozisyon değeri / büyüklük (trader'ın giriş fiyatı DEĞİL) ± kayma, taker ücreti (HIP-3 x çarpan),
  - ilk görüşte zaten açık olan pozisyonlar kopyalanmaz (giriş anını bilmiyoruz; geçmişe bakış yanlılığı olmasın).
Sonuç = gerçekleşen net kâr / girilen toplam notional (kaldıraçsız %). Kasa sınırı yok (her trader ayrı ölçülür).
Kaçan çok hızlı al-satlar (< golge_sec) görülmez; süzgeç zaten medyan tutması < 2 dk olanları reddediyor.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

log = logging.getLogger("golge")

SCHEMA = """
CREATE TABLE IF NOT EXISTS hl_golge_pos (id INTEGER PRIMARY KEY AUTOINCREMENT, addr TEXT, coin TEXT, side TEXT,
    opened_ts REAL, closed_ts REAL, entry REAL, exit REAL, sz REAL, cost_ntl REAL, fees REAL DEFAULT 0,
    realized REAL DEFAULT 0, ret REAL, status TEXT, reason TEXT, lev REAL, last_px REAL);
CREATE INDEX IF NOT EXISTS idx_golge_addr ON hl_golge_pos(addr, status);
CREATE TABLE IF NOT EXISTS hl_golge_snap (addr TEXT PRIMARY KEY, ts REAL, data TEXT);
"""
CAP_RET = 0.5        # istatistikte tek işlem en çok +%50 (kaldıraçsız) sayılır


def parse_state(st: dict) -> dict:
    """clearinghouseState -> {coin: {szi, px, lev}} (px = pozisyon değeri / |szi| = o anki işaret fiyatı)."""
    out = {}
    for ap in (st or {}).get("assetPositions") or []:
        p = (ap or {}).get("position") or {}
        try:
            szi = float(p.get("szi") or 0)
            if not szi:
                continue
            px = abs(float(p.get("positionValue") or 0) / szi) or float(p.get("entryPx") or 0)
            lev = float(((p.get("leverage") or {}).get("value")) or 1)
            out[str(p["coin"])] = {"szi": szi, "px": px, "lev": lev}
        except (TypeError, ValueError, KeyError, ZeroDivisionError):
            continue
    return out


class Golge:
    def __init__(self, lab2):
        self.lab = lab2
        self.ar = lab2.ar
        for s in SCHEMA.strip().split(";"):
            if s.strip():
                self.ar.x(s.strip())
        self.notes = {"tur": 0, "okuma": 0, "hata": 0, "acilis": 0, "kapanis": 0, "izlenen": 0}
        self.last_tur = 0.0

    # ---------------------------------------------------------------- yardımcılar
    def cfg(self):
        return self.lab.cfg.lab2

    def izlenecekler(self) -> list[dict]:
        n = int(getattr(self.cfg(), "golge_max", 150) or 0)
        return self.ar.q("SELECT addr, acct, state FROM hl_traders WHERE state IN ('onayli','lab','izleniyor') "
                         "ORDER BY (state='onayli') DESC, score DESC LIMIT ?", (n,))

    def dexler(self) -> list[str]:
        return [str(d) for d in (getattr(self.cfg(), "golge_dexler", None) or ["xyz"]) if d]

    def _fee(self, coin: str) -> float:
        c = self.cfg()
        return float(c.taker_fee) * (float(getattr(c, "hip3_fee_mult", 2.0) or 1) if ":" in coin else 1.0)

    def acik(self, addr: str) -> dict:
        return {p["coin"]: p for p in self.ar.q("SELECT * FROM hl_golge_pos WHERE addr=? AND status='open'", (addr,))}

    def acik_coinler(self) -> set:
        return {r["coin"] for r in self.ar.q("SELECT DISTINCT coin FROM hl_golge_pos WHERE status='open'")}

    # ---------------------------------------------------------------- gölge defter
    def _ac(self, addr, coin, side, units, px, lev, now):
        slip = float(self.cfg().slippage)
        e = px * (1 + slip) if side == "long" else px * (1 - slip)
        ntl = abs(units) * e
        self.ar.x("INSERT INTO hl_golge_pos(addr, coin, side, opened_ts, entry, sz, cost_ntl, fees, status, lev, last_px) "
                  "VALUES (?,?,?,?,?,?,?,?,'open',?,?)", (addr, coin, side, now, e, abs(units), ntl, ntl * self._fee(coin), lev, px))
        self.notes["acilis"] += 1

    def _ekle(self, p, units, px):
        slip = float(self.cfg().slippage)
        e = px * (1 + slip) if p["side"] == "long" else px * (1 - slip)
        nsz = p["sz"] + abs(units)
        entry = (p["entry"] * p["sz"] + e * abs(units)) / nsz
        ntl = abs(units) * e
        self.ar.x("UPDATE hl_golge_pos SET sz=?, entry=?, cost_ntl=cost_ntl+?, fees=fees+?, last_px=? WHERE id=?",
                  (nsz, entry, ntl, ntl * self._fee(p["coin"]), px, p["id"]))

    def _azalt(self, p, frac, px, now, reason):
        frac = max(0.0, min(1.0, frac))
        sz = p["sz"] * frac
        if sz <= 0:
            return
        slip = float(self.cfg().slippage)
        x = px * (1 - slip) if p["side"] == "long" else px * (1 + slip)
        pnl = (x - p["entry"]) * sz * (1 if p["side"] == "long" else -1)
        fee = x * sz * self._fee(p["coin"])
        rem = p["sz"] - sz
        if rem <= p["sz"] * 1e-6:
            realized = (p["realized"] or 0) + pnl
            fees = (p["fees"] or 0) + fee
            ret = (realized - fees) / p["cost_ntl"] if p["cost_ntl"] else None
            self.ar.x("UPDATE hl_golge_pos SET status='closed', closed_ts=?, exit=?, sz=0, realized=?, fees=?, ret=?, reason=?, "
                      "last_px=? WHERE id=?", (now, x, realized, fees, ret, reason, px, p["id"]))
            self.notes["kapanis"] += 1
        else:
            self.ar.x("UPDATE hl_golge_pos SET sz=?, realized=realized+?, fees=fees+?, last_px=? WHERE id=?",
                      (rem, pnl, fee, px, p["id"]))

    def uygula(self, addr: str, acct: float, onceki: dict | None, simdi: dict, now: float):
        """Bir trader'ın iki anlık görüntüsü arasındaki farkı gölge deftere işle (saf mantık + DB)."""
        if onceki is None:
            return            # ilk görüş: mevcut pozisyonlar kopyalanmaz
        k = float(getattr(self.cfg(), "golge_kasa", 10000) or 10000) / max(1.0, float(acct or 0) or 1.0)
        acik = self.acik(addr)
        for coin in set(onceki) | set(simdi):
            a = float((onceki.get(coin) or {}).get("szi") or 0)
            b = float((simdi.get(coin) or {}).get("szi") or 0)
            if a == b:
                if coin in acik and coin in simdi:
                    self.ar.x("UPDATE hl_golge_pos SET last_px=? WHERE id=?", (simdi[coin]["px"], acik[coin]["id"]))
                continue
            px = float((simdi.get(coin) or {}).get("px") or 0) or self.lab.mark_of(coin) or float(
                (acik.get(coin) or {}).get("last_px") or (onceki.get(coin) or {}).get("px") or 0)
            if not px:
                continue
            lev = float((simdi.get(coin) or onceki.get(coin) or {}).get("lev") or 1)
            p = acik.get(coin)
            if a == 0 or (a > 0) != (b > 0) and b != 0:          # yeni ya da yön değişimi
                if p is not None:
                    self._azalt(p, 1.0, px, now, "yon_degisti")
                self._ac(addr, coin, "long" if b > 0 else "short", b * k, px, lev, now)
            elif b == 0:
                if p is not None:
                    self._azalt(p, 1.0, px, now, "trader_kapatti")
            elif abs(b) > abs(a):
                if p is not None:
                    self._ekle(p, (abs(b) - abs(a)) * k, px)
            else:
                if p is not None:
                    self._azalt(p, (abs(a) - abs(b)) / abs(a), px, now, "trader_azaltti")

    # ---------------------------------------------------------------- tur
    async def tur(self):
        now = time.time()
        hl = self.lab.hl
        liste = self.izlenecekler()
        self.notes["izlenen"] = len(liste)
        snaps = {r["addr"]: r for r in self.ar.q("SELECT * FROM hl_golge_snap")}
        for t in liste:
            addr = t["addr"]
            try:
                st = parse_state(await hl.state(addr))
                for dex in self.dexler():
                    st.update(parse_state(await hl.state(addr, dex=dex)))
            except Exception as e:  # noqa: BLE001
                self.notes["hata"] += 1
                log.debug("gölge %s: %s", addr[:8], e)
                continue
            self.notes["okuma"] += 1
            prev = snaps.get(addr)
            onceki = json.loads(prev["data"]) if prev else None
            if prev and now - float(prev["ts"] or 0) > 6 * float(getattr(self.cfg(), "golge_sec", 120) or 120):
                onceki = None      # uzun boşluk (kapanma / kesinti): arada olanı bilmiyoruz, yeniden başla
                for p in self.acik(addr).values():
                    self.ar.x("UPDATE hl_golge_pos SET status='void', reason='veri boşluğu', closed_ts=? WHERE id=?", (now, p["id"]))
            self.uygula(addr, float(t["acct"] or 0), onceki, st, now)
            self.ar.x("INSERT OR REPLACE INTO hl_golge_snap(addr, ts, data) VALUES (?,?,?)", (addr, now, json.dumps(st)))
        self.notes["tur"] += 1
        self.last_tur = now

    async def loop(self):
        await asyncio.sleep(30)
        while True:
            c = self.cfg()
            if c.enabled and int(getattr(c, "golge_max", 150) or 0) > 0:
                try:
                    await self.tur()
                except Exception:  # noqa: BLE001
                    log.exception("gölge turu")
            await asyncio.sleep(max(30.0, float(getattr(c, "golge_sec", 120) or 120)))

    # ---------------------------------------------------------------- sonuçlar
    def istatistik(self, gun: float = 14) -> dict:
        """{addr: {n, ort (tavanlı), kazanma, toplam}} kapanmış gölge işlemlerden."""
        rows = self.ar.q("SELECT addr, ret FROM hl_golge_pos WHERE status='closed' AND ret IS NOT NULL AND closed_ts>=?",
                         (time.time() - gun * 86400,))
        acc: dict = {}
        for r in rows:
            acc.setdefault(r["addr"], []).append(float(r["ret"]))
        return {a: {"n": len(v), "ort": sum(min(x, CAP_RET) for x in v) / len(v), "kazanma": sum(1 for x in v if x > 0) / len(v),
                    "toplam": sum(v)} for a, v in acc.items()}

    def kanit(self, k: float = 10.0, n_min: int = 5) -> dict:
        """{addr: (durum, büzülmüş ort, n)} durum: 'kanitli' (n ≥ n_min, büzülmüş > 0), 'olumsuz' (n ≥ n_min, ≤ 0), 'az'."""
        from .analist import buzul
        s = self.istatistik()
        tot = sum(v["n"] for v in s.values())
        on = sum(v["ort"] * v["n"] for v in s.values()) / tot if tot else 0.0
        out = {}
        for a, v in s.items():
            b = buzul(v["n"], v["ort"], on, k)
            out[a] = ("az" if v["n"] < n_min else ("kanitli" if (b or 0) > 0 else "olumsuz"), b, v["n"])
        return out

    def ozet(self) -> dict:
        r = self.ar.one("SELECT COUNT(*) n, SUM(status='open') acik, SUM(status='closed') kapali, "
                        "AVG(CASE WHEN status='closed' THEN ret END) ort FROM hl_golge_pos") or {}
        kn = self.kanit()
        return {"izlenen": self.notes["izlenen"], "acik": int(r.get("acik") or 0), "kapali": int(r.get("kapali") or 0),
                "ort": r.get("ort"), "kanitli": sum(1 for v in kn.values() if v[0] == "kanitli"),
                "olumsuz": sum(1 for v in kn.values() if v[0] == "olumsuz"), "son_tur": self.last_tur, "notes": dict(self.notes)}
