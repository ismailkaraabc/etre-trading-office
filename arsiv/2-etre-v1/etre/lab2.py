"""LAB 2 - HYPERLIQUID KALDIRAÇ LABORATUVARI (SİM): kârlı kaldıraçlı trader'ları bul, izle, birebir kopyala (kâğıt).

Hiçbir gerçek emir yok; anahtar yok. Akış:
  1. Liderlik tablosu (6 saatte bir): hesap büyüklüğü, hafta/ay kâr ve getirisi, hacim süzgeci -> adaylar.
  2. Doğrulama (userFillsByTime 7 gün + portfolio): dolum sayısı, azami düşüş, yapı -> kadro (en çok roster_max).
  3. İzleme: kadro cüzdanlarının dolumları (poll_sec; ilk 10'u WebSocket ile anında), pozisyon anlık görüntüleri,
     funding, OI, mark/oracle/premium, hacim, l2 makas, mumlar.
  4. SİM KOPYA: trader "Open Long/Short" dolumu -> bizim sanal pozisyon (trader'ın notional / hesap oranı x sim kasa x
     copy_scale; kaldıraç tavanı; mark +/- kayma; taker ücreti). Trader kapatınca/azaltınca aynı oranda kapanır
     (gerçekleşen kâr = fiyat farkı - ücretler - funding). Saatlik funding gerçek orandan düşülür/eklenir.
     Likidasyon: zarar marjı aşarsa pozisyon 0'a gider (marj kaybı). İsteğe bağlı marj stop'u.
  5. 20 VERİ SİSTEMİ (VERI_SISTEMLERI): her biri bir ölçüm serisi ya da kayıt türü - bkz. liste.
Tablolar arşiv dosyasında: hl_traders, hl_fills, hl_positions (anlık), hl_ctx, hl_funding, hl_sim_pos, hl_sim_fills,
hl_sim_equity, hl_lb (liderlik üst satırları), hl_book.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

from . import hl as hlmod

log = logging.getLogger("lab2")

SCHEMA = """
CREATE TABLE IF NOT EXISTS hl_traders (addr TEXT PRIMARY KEY, name TEXT, added_ts REAL, state TEXT, reason TEXT,
    acct REAL, week_roi REAL, month_roi REAL, week_pnl REAL, month_pnl REAL, fills_7d INTEGER, dd_month REAL,
    last_fill_ms INTEGER, last_check REAL, score REAL, profile TEXT);
CREATE TABLE IF NOT EXISTS hl_fills (tid TEXT, addr TEXT, time_ms INTEGER, coin TEXT, px REAL, sz REAL, side TEXT,
    dir TEXT, closed_pnl REAL, fee REAL, crossed INTEGER, start_pos REAL, hash TEXT, seen_ts REAL, via TEXT,
    PRIMARY KEY (addr, tid));
CREATE INDEX IF NOT EXISTS idx_hl_fills ON hl_fills(addr, time_ms);
CREATE TABLE IF NOT EXISTS hl_positions (ts REAL, addr TEXT, coin TEXT, szi REAL, entry REAL, lev REAL, lev_type TEXT,
    liq_px REAL, upnl REAL, margin REAL, ntl REAL, acct REAL);
CREATE INDEX IF NOT EXISTS idx_hl_pos ON hl_positions(addr, ts);
CREATE TABLE IF NOT EXISTS hl_ctx (ts REAL, coin TEXT, mark REAL, oracle REAL, mid REAL, funding REAL, premium REAL,
    oi REAL, vlm24 REAL, prev_day REAL, imp_bid REAL, imp_ask REAL);
CREATE INDEX IF NOT EXISTS idx_hl_ctx ON hl_ctx(coin, ts);
CREATE TABLE IF NOT EXISTS hl_funding (coin TEXT, time_ms INTEGER, rate REAL, premium REAL, PRIMARY KEY (coin, time_ms));
CREATE TABLE IF NOT EXISTS hl_sim_pos (id INTEGER PRIMARY KEY AUTOINCREMENT, addr TEXT, coin TEXT, side TEXT,
    opened_ts REAL, closed_ts REAL, entry REAL, exit REAL, sz REAL, sz_open REAL, lev REAL, ntl REAL, margin REAL,
    fees REAL DEFAULT 0, funding REAL DEFAULT 0, realized REAL DEFAULT 0, upnl REAL DEFAULT 0, status TEXT,
    reason TEXT, trader_entry REAL, latency_s REAL, peak_r REAL, trough_r REAL);
CREATE INDEX IF NOT EXISTS idx_hl_sim_pos ON hl_sim_pos(status, addr);
CREATE TABLE IF NOT EXISTS hl_sim_fills (ts REAL, pos_id INTEGER, kind TEXT, px REAL, sz REAL, fee REAL, pnl REAL,
    note TEXT);
CREATE TABLE IF NOT EXISTS hl_sim_equity (ts REAL, equity REAL, cash REAL, upnl REAL, n_open INTEGER, ntl REAL,
    fees_cum REAL, funding_cum REAL, peak REAL);
CREATE TABLE IF NOT EXISTS hl_lb (ts REAL, rank INTEGER, addr TEXT, name TEXT, acct REAL, week_pnl REAL, week_roi REAL,
    month_pnl REAL, month_roi REAL, all_pnl REAL, vlm_week REAL);
CREATE TABLE IF NOT EXISTS hl_book (ts REAL, coin TEXT, bid REAL, ask REAL, spread_bps REAL, depth_bid REAL, depth_ask REAL);
CREATE TABLE IF NOT EXISTS hl_universe (ts REAL, coin TEXT, max_lev INTEGER, sz_dec INTEGER, delisted INTEGER);
CREATE TABLE IF NOT EXISTS hl_meta (key TEXT PRIMARY KEY, value TEXT);
"""

# 20 veri sistemi: (kod, ad, ne / nerede, sıklık)
VERI_SISTEMLERI = [
    ("L2-01", "Liderlik tablosu", "hl_lb: üst 500 satır (hesap, gün/hafta/ay/tümü kâr-getiri-hacim)", "6 sa"),
    ("L2-02", "Trader dolumları", "hl_fills: her kadro cüzdanının her dolumu (coin, fiyat, boy, yön, kapanan kâr, ücret, taker mı)", "45 sn / WS"),
    ("L2-03", "Trader pozisyonları", "hl_positions: açık pozisyon anlık görüntüsü (boy, giriş, kaldıraç, likidasyon, marj)", "30 dk"),
    ("L2-04", "Trader kâr geçmişi", "hl_traders.profile: portfolio (gün/hafta/ay hesap değeri + kâr serisi), azami düşüş", "6 sa"),
    ("L2-05", "Funding oranları", "hl_funding + hl_ctx.funding: coin başına saatlik oran (long/short masrafı)", "60 sn / 1 sa"),
    ("L2-06", "Tahmini funding", "olcum hl.pred_funding: HL vs Binance/Bybit tahmini (coin)", "1 sa"),
    ("L2-07", "Açık pozisyon (OI)", "hl_ctx.oi: coin başına açık pozisyon - para nerede birikmiş", "60 sn"),
    ("L2-08", "Mark / oracle / premium", "hl_ctx: mark, oracle, mid, premium (baz)", "60 sn"),
    ("L2-09", "24 sa hacim", "hl_ctx.vlm24, prev_day: coin başına günlük notional hacim ve dünkü fiyat", "60 sn"),
    ("L2-10", "Emir defteri makası", "hl_book: sim pozisyon coin'lerinde en iyi alış/satış, makas (bps), 20 kademe derinlik", "5 dk"),
    ("L2-11", "Mumlar", "olcum hl.candle: sim coin'leri 1 dk kapanış (replay için)", "5 dk"),
    ("L2-12", "Kadro yapısı", "hl_traders: tutma süresi, ort. kaldıraç, coin dağılımı, kârlı oran, boy (profil)", "6 sa"),
    ("L2-13", "Net yön / yoğunlaşma", "olcum hl.net_long_pct: kadronun coin başına net long/short notional'ı", "30 dk"),
    ("L2-14", "Ücret & funding maliyeti", "hl_sim_pos.fees/funding: sim pozisyon başına ödenen taker ücreti + funding", "olay"),
    ("L2-15", "Sim dolumları", "hl_sim_fills: açılış/kapanış/kısmi/likidasyon, kayma dahil fiyat", "olay"),
    ("L2-16", "Kopya gecikmesi", "hl_sim_pos.latency_s: trader dolumu -> bizim görmemiz (WS ~0, poll ≤45 sn)", "olay"),
    ("L2-17", "Sim kasa eğrisi", "hl_sim_equity: değer, nakit, gerçekleşmemiş, zirve, düşüş", "60 sn"),
    ("L2-18", "Kadro yaşam döngüsü", "hl_traders.state + kayit hl/kadro: giriş/çıkış nedenleri, skor", "6 sa"),
    ("L2-19", "Evren değişimleri", "hl_universe: yeni listelenen / kaldırılan coin, azami kaldıraç değişimi", "6 sa"),
    ("L2-20", "API bütçesi / sağlık", "olcum hl.weight_min, hl.errors, hl.limited, ws bağlı", "60 sn"),
]


class Lab2:
    def __init__(self, cfg, arsiv, hl: hlmod.HL):
        self.cfg, self.ar, self.hl = cfg, arsiv, hl
        self.ar.executescript(SCHEMA)
        self.universe: dict = {}            # coin -> {max_lev, sz_dec}
        self.ctx: dict = {}                 # coin -> son bağlam (mark, funding, oi...)
        self.mids: dict = {}                # coin -> mid (WS ya da ctx)
        self.ctx_ts = 0.0
        self.last_lb = float(self.ar.get_meta("hl_last_lb") or 0)
        self.last_pos = 0.0
        self.last_fund = 0.0
        self.last_book = 0.0
        self.notes = {"fills": 0, "sim_open": 0, "sim_close": 0, "liq": 0, "ws_fills": 0, "lb_rows": 0}
        self.busy = False
        self.status = "başlıyor"
        self.ws: hlmod.HLWs | None = None
        if self.cfg.lab2.ws:
            self.ws = hlmod.HLWs(lambda: self.cfg.lab2.ws_url, self.on_ws_fills, self.on_mids)
        self._sim_init()
        from .golge import Golge
        self.golge = Golge(self)

    # ---------------------------------------------------------------- sim hesabı
    def _sim_init(self):
        if self.ar.get_meta("hl_sim_cash") is None:
            self.ar.set_meta("hl_sim_cash", float(self.cfg.lab2.sim_equity_usd))
            self.ar.set_meta("hl_sim_since", time.time())
            self.ar.set_meta("hl_sim_peak", float(self.cfg.lab2.sim_equity_usd))

    @property
    def cash(self) -> float:
        return float(self.ar.get_meta("hl_sim_cash") or 0)

    def _set_cash(self, v: float):
        self.ar.set_meta("hl_sim_cash", round(v, 6))

    def open_sim(self) -> list[dict]:
        return self.ar.q("SELECT * FROM hl_sim_pos WHERE status='open' ORDER BY id")

    def mark_of(self, coin: str) -> float | None:
        v = self.mids.get(coin)
        if v:
            return float(v)
        c = self.ctx.get(coin)
        return float(c["mark"]) if c and c.get("mark") else None

    def equity(self) -> dict:
        upnl, ntl, n = 0.0, 0.0, 0
        for p in self.open_sim():
            n += 1
            m = self.mark_of(p["coin"])
            if not m:
                continue
            d = (m - p["entry"]) * p["sz"] * (1 if p["side"] == "long" else -1)
            upnl += d + (p["funding"] or 0)
            ntl += m * p["sz"]
        cash = self.cash
        eq = cash + sum(p["margin"] for p in self.open_sim()) + upnl
        return {"equity": eq, "cash": cash, "upnl": upnl, "n_open": n, "ntl": ntl}

    # ---------------------------------------------------------------- kadro
    def roster(self, state: str = "onayli") -> list[dict]:
        rows = self.ar.q("SELECT * FROM hl_traders WHERE state=? ORDER BY score DESC", (state,))
        for r in rows:
            try:
                r["profile"] = json.loads(r["profile"] or "{}")
            except ValueError:
                r["profile"] = {}
        return rows

    def all_traders(self) -> list[dict]:
        return self.ar.q("SELECT addr, name, state, reason, acct, week_roi, month_roi, fills_7d, dd_month, score, added_ts "
                         "FROM hl_traders ORDER BY state, score DESC")

    def candidates_from_lb(self, rows: list[dict]) -> list[dict]:
        c = self.cfg.lab2
        out = []
        for raw in rows:
            r = hlmod.lb_row(raw)
            w, m = r.get("week") or {}, r.get("month") or {}
            if not (float(c.min_account_usd) <= r["acct"] <= float(c.max_account_usd)):
                continue
            if w.get("pnl", 0) <= 0 or m.get("pnl", 0) <= 0 or w.get("vlm", 0) <= 0:
                continue
            if not (float(c.min_week_roi) <= w.get("roi", 0) <= float(c.max_week_roi)):
                continue
            if m.get("roi", 0) > float(c.max_week_roi) * 2:
                continue   # para yatırma kaynaklı sahte getiri
            r["score0"] = 0.6 * min(w["roi"], 1.0) + 0.4 * min(m["roi"], 1.0)
            out.append(r)
        out.sort(key=lambda r: -r["score0"])
        return out

    async def refresh_roster(self) -> dict:
        """Liderlik tablosu -> aday -> doğrulama -> kadro. Kaynak bütçesi: aday başına ~40 ağırlık."""
        c = self.cfg.lab2
        self.status = "liderlik tablosu indiriliyor"
        rows = await self.hl.leaderboard()
        now = time.time()
        self.notes["lb_rows"] = len(rows)
        flat = [hlmod.lb_row(r) for r in rows]
        top = sorted(flat, key=lambda r: -((r.get("week") or {}).get("pnl") or 0))[:500]
        self.ar.xmany("INSERT INTO hl_lb(ts, rank, addr, name, acct, week_pnl, week_roi, month_pnl, month_roi, all_pnl, vlm_week) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      [(now, i + 1, r["addr"], r.get("name"), r["acct"], (r.get("week") or {}).get("pnl"),
                        (r.get("week") or {}).get("roi"), (r.get("month") or {}).get("pnl"), (r.get("month") or {}).get("roi"),
                        (r.get("allTime") or {}).get("pnl"), (r.get("week") or {}).get("vlm")) for i, r in enumerate(top)])
        cands = self.candidates_from_lb(rows)[:int(getattr(c, "aday_max", 150) or 60)]
        have = {r["addr"]: r for r in self.ar.q("SELECT * FROM hl_traders")}
        approved, events = [], []          # approved = süzgeçten geçen (lab); kadro (sim) aşağıda kanıtla seçilir
        self.status = f"{len(cands)} aday doğrulanıyor"
        for r in cands:
            addr = r["addr"]
            prev = have.get(addr)
            if prev and prev["state"] == "red" and now - (prev["last_check"] or 0) < 3 * 86400:
                continue
            if prev and prev["state"] in ("lab", "onayli") and now - (prev["last_check"] or 0) < 24 * 3600:
                approved.append(addr)      # 24 sa içinde doğrulandı: yeniden ağır sorgu yok, yalnız liderlik sayıları
                w, m = r.get("week") or {}, r.get("month") or {}
                self.ar.x("UPDATE hl_traders SET acct=?, week_roi=?, month_roi=?, week_pnl=?, month_pnl=? WHERE addr=?",
                          (r["acct"], w.get("roi"), m.get("roi"), w.get("pnl"), m.get("pnl"), addr))
                continue
            try:
                fills = await self.hl.fills_since(addr, int((now - 7 * 86400) * 1000))
                pf = await self.hl.portfolio(addr)
            except Exception as e:  # noqa: BLE001
                log.debug("aday %s: %s", addr[:8], e)
                continue
            n7 = len(fills)
            dd = hlmod.portfolio_dd(pf, "month")
            prof = profile_fills(fills)
            ok, why = True, "liderlik + doğrulama"
            if n7 < int(c.min_fills_7d):
                ok, why = False, f"7 günde {n7} dolum (en az {int(c.min_fills_7d)})"
            elif n7 > int(c.max_fills_7d):
                ok, why = False, f"7 günde {n7} dolum (bot gibi, en çok {int(c.max_fills_7d)})"
            elif dd is not None and dd > float(c.max_dd_month):
                ok, why = False, f"aylık azami düşüş %{dd * 100:.0f} (sınır %{float(c.max_dd_month) * 100:.0f})"
            elif prof.get("med_hold_min") is not None and prof["med_hold_min"] < 2:
                ok, why = False, f"medyan tutma {prof['med_hold_min']:.1f} dk (kopyalanamaz)"
            score = r["score0"] * (1 - (dd or 0)) * (1.0 if ok else 0.0)
            w, m = r.get("week") or {}, r.get("month") or {}
            self.ar.x("INSERT INTO hl_traders(addr, name, added_ts, state, reason, acct, week_roi, month_roi, week_pnl, "
                      "month_pnl, fills_7d, dd_month, last_check, score, profile) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                      "ON CONFLICT(addr) DO UPDATE SET name=excluded.name, state=excluded.state, reason=excluded.reason, "
                      "acct=excluded.acct, week_roi=excluded.week_roi, month_roi=excluded.month_roi, week_pnl=excluded.week_pnl, "
                      "month_pnl=excluded.month_pnl, fills_7d=excluded.fills_7d, dd_month=excluded.dd_month, "
                      "last_check=excluded.last_check, score=excluded.score, profile=excluded.profile",
                      (addr, r.get("name"), (prev or {}).get("added_ts") or now,
                       ((prev or {}).get("state") if (prev or {}).get("state") in ("lab", "onayli") else "lab") if ok else "red", why, r["acct"],
                       w.get("roi"), m.get("roi"), w.get("pnl"), m.get("pnl"), n7, dd, now, score,
                       json.dumps(prof, default=str)))
            if ok:
                approved.append(addr)
                if not prev:
                    self._seed_fills(addr, fills)     # son 7 gün kayıt (kopyalanmaz); kurulun dolum sistemleri için
            await asyncio.sleep(0.2)
        # süzgeçten bu turda geçmeyen lab / kadro üyeleri izlemeye
        for addr, prev in have.items():
            if prev["state"] in ("onayli", "lab") and addr not in approved:
                self.ar.x("UPDATE hl_traders SET state='izleniyor', reason=?, last_check=? WHERE addr=?",
                          ("liderlik süzgecini geçmedi / sıra dışı", now, addr))
                if prev["state"] == "onayli":
                    events.append({"addr": addr, "name": prev.get("name"), "new": "izleniyor", "why": "süzgeç dışı"})
        events += self.kadro_sec(approved, have, now)
        approved = [r["addr"] for r in self.roster()]
        self.last_lb = now
        self.ar.set_meta("hl_last_lb", now)
        self.ar.kaydet("lab2", "kadro", {"approved": approved, "events": events, "cands": len(cands)}, "refresh")
        for e in events:
            self.ar.oda_olay_ekle("lab2", e.get("name") or e["addr"][:10], "girdi" if e["new"] == "onayli" else "çıktı",
                                  e.get("why") or "", e)
        if self.ws:
            self.ws.set_users(approved[:10])
        self.status = f"kadro {len(approved)}"
        return {"approved": approved, "events": events, "candidates": len(cands)}

    def kadro_sec(self, lab_addrs: list[str], have: dict, now: float) -> list[dict]:
        """16 Ekim: sim kadrosu = gölge kopyada KANITLI olanlar (≥ kanit_n kapanmış işlem, büzülmüş ort > 0), en çok
        roster_max. Kanıtlı sayısı isinma_min'den azsa kanıtı henüz olmayan ('az') en iyi liderlik puanlılar tamamlar;
        gölgede olumsuz çıkan hiç alınmaz. Kadrodan düşen trader'ın açık sim pozisyonu ZORLA KAPATILMAZ: yeni giriş yok,
        trader kendi kapattıkça kapanır (eski kural 6 saatlik yenilemede pozisyonu kesiyordu, sim sonucunu bozuyordu)."""
        c = self.cfg.lab2
        kn = self.golge.kanit(n_min=int(getattr(c, "kanit_n", 5) or 5))
        rows = {r["addr"]: r for r in self.ar.q("SELECT addr, name, score, state, week_roi, acct FROM hl_traders WHERE state IN ('lab','onayli')")}
        pool = [a for a in lab_addrs if a in rows]
        kanitli = sorted((a for a in pool if kn.get(a, ("az",))[0] == "kanitli"), key=lambda a: -(kn[a][1] or 0))
        az = sorted((a for a in pool if kn.get(a, ("az",))[0] == "az"), key=lambda a: -(rows[a]["score"] or 0))
        sec = kanitli[:int(c.roster_max)]
        if len(sec) < int(getattr(c, "isinma_min", 5) or 0):
            sec += az[:int(getattr(c, "isinma_min", 5)) - len(sec)]
        sec_set = set(sec)
        ev = []
        for a in pool:
            r = rows[a]
            yeni = "onayli" if a in sec_set else "lab"
            if r["state"] != yeni:
                d = kn.get(a)
                why = (f"gölge kopya kanıtlı: {d[2]} işlem, büzülmüş ort {d[1] * 100:+.1f}%" if d and d[0] == "kanitli" else
                       "ısınma: gölge kanıtı henüz yok (en iyi liderlik puanı)" if yeni == "onayli" else
                       (f"gölge kopya olumsuz: {d[2]} işlem, büzülmüş ort {d[1] * 100:+.1f}%" if d and d[0] == "olumsuz" else "lab: gölge ölçülüyor"))
                self.ar.x("UPDATE hl_traders SET state=?, reason=? WHERE addr=?", (yeni, why, a))
                if yeni == "onayli" or r["state"] == "onayli":
                    ev.append({"addr": a, "name": r.get("name"), "new": "onayli" if yeni == "onayli" else "izleniyor",
                               "why": why, "week_roi": r.get("week_roi"), "acct": r.get("acct")})
                if yeni == "onayli":       # terfi anından sonrasını kopyala (lab dönemindeki dolumlar sim'e girmesin)
                    self.ar.x("UPDATE hl_traders SET last_fill_ms=MAX(COALESCE(last_fill_ms,0), ?) WHERE addr=?", (int(now * 1000), a))
        return ev

    def _seed_fills(self, addr: str, fills: list[dict]):
        """Yeni kadro üyesinin son 7 günü (kopyalanmaz, yalnız kayıt); izleme bundan sonrasını kopyalar."""
        self.store_fills(addr, fills, "seed", copy=False)
        last = max((int(f.get("time") or 0) for f in fills), default=int(time.time() * 1000))
        self.ar.x("UPDATE hl_traders SET last_fill_ms=? WHERE addr=?", (last, addr))

    # ---------------------------------------------------------------- dolumlar
    def store_fills(self, addr: str, fills: list[dict], via: str, copy: bool = True) -> int:
        rows, new = [], []
        for f in fills:
            tid = str(f.get("tid") or f.get("hash"))
            rows.append((tid, addr, int(f.get("time") or 0), f.get("coin"), float(f.get("px") or 0), float(f.get("sz") or 0),
                         f.get("side"), f.get("dir"), float(f.get("closedPnl") or 0), float(f.get("fee") or 0),
                         1 if f.get("crossed") else 0, float(f.get("startPosition") or 0), f.get("hash"), time.time(), via))
        before = self.ar.one("SELECT COUNT(*) n FROM hl_fills WHERE addr=?", (addr,))
        self.ar.xmany("INSERT OR IGNORE INTO hl_fills(tid, addr, time_ms, coin, px, sz, side, dir, closed_pnl, fee, crossed, "
                      "start_pos, hash, seen_ts, via) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        after = self.ar.one("SELECT COUNT(*) n FROM hl_fills WHERE addr=?", (addr,))
        n_new = (after["n"] if after else 0) - (before["n"] if before else 0)
        self.notes["fills"] += n_new
        if copy and n_new:
            known = {r["tid"] for r in self.ar.q("SELECT tid FROM hl_fills WHERE addr=? AND seen_ts<?", (addr, time.time() - 1))}
            for f in sorted(fills, key=lambda x: int(x.get("time") or 0)):
                tid = str(f.get("tid") or f.get("hash"))
                if tid in known:
                    continue
                new.append(f)
            for f in new:
                self.on_trader_fill(addr, f, via)
        return n_new

    async def poll_fills(self):
        ws_users = set(self.ws.users) if (self.ws and self.ws.connected) else set()
        kadro = self.roster()
        ek = {p["addr"] for p in self.open_sim()} - {t["addr"] for t in kadro}
        for t in kadro + ([dict(r) for r in self.ar.q("SELECT * FROM hl_traders WHERE addr IN (%s)" % ",".join("?" * len(ek)), tuple(ek))] if ek else []):
            if t["addr"] in ws_users:
                continue
            start = int(t.get("last_fill_ms") or (time.time() - 3600) * 1000) + 1
            try:
                fills = await self.hl.fills_since(t["addr"], start)
            except Exception as e:  # noqa: BLE001
                log.debug("dolum %s: %s", t["addr"][:8], e)
                continue
            if fills:
                self.store_fills(t["addr"], fills, "poll")
                last = max(int(f.get("time") or 0) for f in fills)
                self.ar.x("UPDATE hl_traders SET last_fill_ms=? WHERE addr=?", (max(last, int(t.get("last_fill_ms") or 0)), t["addr"]))
            await asyncio.sleep(0.1)

    async def on_ws_fills(self, addr: str, fills: list[dict]):
        self.notes["ws_fills"] += len(fills)
        self.store_fills(addr, fills, "ws")
        if fills:
            last = max(int(f.get("time") or 0) for f in fills)
            self.ar.x("UPDATE hl_traders SET last_fill_ms=MAX(COALESCE(last_fill_ms,0), ?) WHERE addr=?", (last, addr))

    async def on_mids(self, mids: dict):
        for k, v in mids.items():
            try:
                self.mids[k] = float(v)
            except (TypeError, ValueError):
                continue

    # ---------------------------------------------------------------- SİM kopya
    def on_trader_fill(self, addr: str, f: dict, via: str):
        """Trader'ın yeni dolumu -> sim pozisyon aç / kapat / azalt."""
        coin = f.get("coin")
        if not coin or coin.startswith("@") or "/" in coin:
            return                                      # spot; HIP-3 (xyz:...) perp'ler kopyalanır
        kind, side = hlmod.fill_kind(f)
        px = float(f.get("px") or 0)
        sz = float(f.get("sz") or 0)
        t_ms = int(f.get("time") or 0)
        now = time.time()
        latency = max(0.0, now - t_ms / 1000) if t_ms else None
        mark = self.mark_of(coin) or px
        if not px or not sz:
            return
        opens = [p for p in self.open_sim() if p["addr"] == addr and p["coin"] == coin]
        kadroda = bool(self.ar.one("SELECT 1 x FROM hl_traders WHERE addr=? AND state='onayli'", (addr,)))
        if not kadroda:              # kadro dışı: yalnız açık pozisyonun kapanışı / azalması izlenir, yeni giriş yok
            if kind in ("close", "flip"):
                for p in opens:
                    start = abs(float(f.get("startPosition") or 0))
                    frac = min(1.0, sz / start) if start > 0 else 1.0
                    self._close_pos(p, mark, frac, "trader_kapatti" if frac >= 0.999 else "trader_azaltti", now, px)
            return
        if kind in ("close", "flip"):
            for p in opens:
                start = abs(float(f.get("startPosition") or 0))
                frac = min(1.0, sz / start) if start > 0 else 1.0
                self._close_pos(p, mark, frac, "trader_kapatti" if frac >= 0.999 else "trader_azaltti", now, px)
            if kind == "flip":
                rem = abs(sz - abs(float(f.get("startPosition") or 0)))
                if rem > 0:
                    self._open_pos(addr, coin, side, mark, px, rem, now, latency, via)
            return
        # 16 Ekim: boy trader'ın dolumdan SONRAKİ toplam pozisyonuna göre (|startPosition| + sz). Trader'lar pozisyonu
        # onlarca küçük dolumla kuruyor; her dolum tek başına min_notional altında kaldığı için sim hiç açmıyordu.
        start = abs(float(f.get("startPosition") or 0))
        total = start + sz
        same = [p for p in opens if p["side"] == side]
        if same:
            self._add_pos(same[0], mark, total, now)
        else:
            self._open_pos(addr, coin, side, mark, px, total, now, latency, via)

    @staticmethod
    def _fee(c, coin: str) -> float:
        return float(c.taker_fee) * (float(c.hip3_fee_mult or 1) if ":" in (coin or "") else 1.0)

    def _trader_acct(self, addr: str) -> float:
        r = self.ar.one("SELECT acct FROM hl_traders WHERE addr=?", (addr,))
        return float(r["acct"] or 0) if r else 0.0

    def _size_for(self, addr: str, coin: str, px: float, trader_sz: float, floor: bool = True) -> tuple[float, float]:
        """(bizim boy, kaldıraç). Oran = trader notional / trader hesabı x copy_scale, sim kasaya uygulanır."""
        c = self.cfg.lab2
        acct = self._trader_acct(addr)
        eq = self.equity()["equity"]
        if acct <= 0 or eq <= 0:
            return 0.0, 1.0
        frac = min(1.0, trader_sz * px / acct) * float(c.copy_scale)
        ntl = min(eq * frac, eq * float(c.max_notional_pct) / 100)
        if floor and ntl < float(c.min_notional_usd):
            return 0.0, 1.0
        lev = min(float(c.max_leverage), float(self.universe.get(coin, {}).get("max_lev") or c.max_leverage))
        return ntl / px, lev

    def _open_pos(self, addr, coin, side, mark, trader_px, trader_sz, now, latency, via):
        c = self.cfg.lab2
        sz, lev = self._size_for(addr, coin, mark, trader_sz)
        if sz <= 0:
            return
        slip = float(c.slippage)
        px = mark * (1 + slip) if side == "long" else mark * (1 - slip)
        ntl = px * sz
        margin = ntl / lev
        fee = ntl * self._fee(c, coin)
        if self.cash < margin + fee:
            self.ar.kaydet("lab2", "sim_skip", {"addr": addr, "coin": coin, "why": "nakit yok"}, coin)
            return
        self._set_cash(self.cash - margin - fee)
        pid = self.ar.x("INSERT INTO hl_sim_pos(addr, coin, side, opened_ts, entry, sz, sz_open, lev, ntl, margin, fees, "
                        "status, trader_entry, latency_s, peak_r, trough_r) VALUES (?,?,?,?,?,?,?,?,?,?,?,'open',?,?,1,1)",
                        (addr, coin, side, now, px, sz, sz, lev, ntl, margin, fee, trader_px, latency))
        self.ar.x("INSERT INTO hl_sim_fills(ts, pos_id, kind, px, sz, fee, pnl, note) VALUES (?,?,?,?,?,?,?,?)",
                  (now, pid, "open", px, sz, fee, 0.0, via))
        self.notes["sim_open"] += 1
        self.ar.olc("hl.copy_latency", latency or 0, coin)

    def _add_pos(self, p, mark, trader_total, now):
        """Hedef boy (trader'ın toplam pozisyonu oranında) ile mevcut boyumuz arasındaki fark kadar ekle."""
        c = self.cfg.lab2
        target, _ = self._size_for(p["addr"], p["coin"], mark, trader_total, floor=False)
        sz = target - p["sz"]
        if sz <= 0 or sz * mark < float(c.min_notional_usd) / 5:
            return
        slip = float(c.slippage)
        px = mark * (1 + slip) if p["side"] == "long" else mark * (1 - slip)
        ntl = px * sz
        margin = ntl / p["lev"]
        fee = ntl * self._fee(c, p["coin"])
        if self.cash < margin + fee:
            return
        self._set_cash(self.cash - margin - fee)
        nsz = p["sz"] + sz
        entry = (p["entry"] * p["sz"] + px * sz) / nsz
        self.ar.x("UPDATE hl_sim_pos SET sz=?, sz_open=sz_open+?, entry=?, ntl=ntl+?, margin=margin+?, fees=fees+? WHERE id=?",
                  (nsz, sz, entry, ntl, margin, fee, p["id"]))
        self.ar.x("INSERT INTO hl_sim_fills(ts, pos_id, kind, px, sz, fee, pnl, note) VALUES (?,?,?,?,?,?,?,?)",
                  (now, p["id"], "add", px, sz, fee, 0.0, ""))

    def _close_pos(self, p, mark, frac, reason, now, trader_px=None):
        c = self.cfg.lab2
        frac = max(0.0, min(1.0, frac))
        sz = p["sz"] * frac
        if sz <= 0:
            return
        slip = float(c.slippage)
        px = mark * (1 - slip) if p["side"] == "long" else mark * (1 + slip)
        pnl = (px - p["entry"]) * sz * (1 if p["side"] == "long" else -1)
        fee = px * sz * self._fee(c, p["coin"])
        margin_back = p["margin"] * frac
        self._set_cash(self.cash + margin_back + pnl - fee)
        rem = p["sz"] - sz
        kind = "close" if rem <= 1e-9 else "reduce"
        self.ar.x("INSERT INTO hl_sim_fills(ts, pos_id, kind, px, sz, fee, pnl, note) VALUES (?,?,?,?,?,?,?,?)",
                  (now, p["id"], kind if reason != "liquidation" else "liq", px, sz, fee, pnl, reason))
        if rem <= 1e-9:
            self.ar.x("UPDATE hl_sim_pos SET status='closed', closed_ts=?, exit=?, sz=0, margin=0, realized=realized+?, "
                      "fees=fees+?, reason=?, upnl=0 WHERE id=?", (now, px, pnl, fee, reason, p["id"]))
            self.notes["sim_close"] += 1
        else:
            self.ar.x("UPDATE hl_sim_pos SET sz=?, margin=margin-?, realized=realized+?, fees=fees+? WHERE id=?",
                      (rem, margin_back, pnl, fee, p["id"]))

    def mark_positions(self, now: float | None = None):
        """Açık sim pozisyonlar: gerçekleşmemiş kâr, zirve/dip, likidasyon, isteğe bağlı marj stop'u."""
        now = now or time.time()
        c = self.cfg.lab2
        for p in self.open_sim():
            m = self.mark_of(p["coin"])
            if not m:
                continue
            d = (m - p["entry"]) * p["sz"] * (1 if p["side"] == "long" else -1)
            r = m / p["entry"] if p["entry"] else 1.0
            self.ar.x("UPDATE hl_sim_pos SET upnl=?, peak_r=MAX(peak_r, ?), trough_r=MIN(trough_r, ?) WHERE id=?",
                      (d, r, r, p["id"]))
            loss = -(d + (p["funding"] or 0))
            if loss >= p["margin"] * 0.9:                   # bakım marjı: pozisyon likide
                self.notes["liq"] += 1
                self._close_pos(dict(p, margin=p["margin"]), m, 1.0, "liquidation", now)
                self.ar.kaydet("lab2", "likidasyon", {"pos": p["id"], "coin": p["coin"], "loss": loss}, p["coin"])
            elif float(c.stop_margin_pct or 0) > 0 and loss >= p["margin"] * float(c.stop_margin_pct) / 100:
                self._close_pos(p, m, 1.0, "marj_stop", now)

    def apply_funding(self, now: float | None = None):
        """Saatte bir: açık sim pozisyonlara coin'in güncel funding oranı (saatlik) uygulanır.
        HL: funding > 0 -> long öder, short alır (oran x notional)."""
        now = now or time.time()
        hour = int(now // 3600)
        if int(self.ar.get_meta("hl_sim_fund_hour") or 0) >= hour:
            return
        self.ar.set_meta("hl_sim_fund_hour", hour)
        for p in self.open_sim():
            ctx = self.ctx.get(p["coin"]) or {}
            rate = float(ctx.get("funding") or 0)
            m = self.mark_of(p["coin"]) or p["entry"]
            pay = -rate * m * p["sz"] if p["side"] == "long" else rate * m * p["sz"]
            self.ar.x("UPDATE hl_sim_pos SET funding=funding+? WHERE id=?", (pay, p["id"]))
            self.ar.olc("hl.sim_funding", pay, p["coin"])

    def snapshot_equity(self):
        e = self.equity()
        peak = max(float(self.ar.get_meta("hl_sim_peak") or 0), e["equity"])
        self.ar.set_meta("hl_sim_peak", peak)
        f = self.ar.one("SELECT COALESCE(SUM(fees),0) f, COALESCE(SUM(funding),0) u FROM hl_sim_pos") or {"f": 0, "u": 0}
        self.ar.x("INSERT INTO hl_sim_equity(ts, equity, cash, upnl, n_open, ntl, fees_cum, funding_cum, peak) VALUES (?,?,?,?,?,?,?,?,?)",
                  (time.time(), e["equity"], e["cash"], e["upnl"], e["n_open"], e["ntl"], f["f"], f["u"], peak))
        self.ar.olc_coklu([("hl.sim_equity", e["equity"], None), ("hl.sim_upnl", e["upnl"], None),
                           ("hl.sim_open", e["n_open"], None), ("hl.weight_min", self.hl.weight_min, None),
                           ("hl.errors", self.hl.errors, None), ("hl.limited", self.hl.limited, None),
                           ("hl.ws", 1 if (self.ws and self.ws.connected) else 0, None)])

    # ---------------------------------------------------------------- piyasa verisi
    def hip3_dexes(self, now: float) -> set[str]:
        """Fiyatı gereken HIP-3 borsaları: açık sim pozisyonlar + kadronun son 2 saatteki dolumları ('xyz:DELL' -> 'xyz')."""
        coins = {p["coin"] for p in self.open_sim()} | {r["coin"] for r in self.ar.q(
            "SELECT DISTINCT coin FROM hl_fills WHERE seen_ts>=?", (now - 2 * 3600,))} | self.golge.acik_coinler()
        return {c.split(":", 1)[0] for c in coins if c and ":" in c}

    async def refresh_ctx(self):
        uni, ctxs = await self.hl.meta_ctx()
        now = time.time()
        pairs = list(zip(uni, ctxs))
        # 16 Ekim: HIP-3 (xyz:...) coin'lerinin fiyatı ana meta'da yok -> sim pozisyonlar giriş fiyatında donuyordu (kâr 0)
        for dex in sorted(self.hip3_dexes(now)):
            try:
                u2, c2 = await self.hl.meta_ctx(dex=dex)
                pairs += list(zip(u2, c2))
            except Exception as e:  # noqa: BLE001
                log.warning("lab2 HIP-3 bağlamı %s: %s", dex, e)
        rows = []
        changed = []
        for u, c in pairs:
            coin = u["name"]
            prev = self.universe.get(coin)
            self.universe[coin] = {"max_lev": u.get("maxLeverage"), "sz_dec": u.get("szDecimals"),
                                   "delisted": bool(u.get("isDelisted"))}
            if prev is not None and prev.get("max_lev") != u.get("maxLeverage"):
                changed.append((coin, prev.get("max_lev"), u.get("maxLeverage")))
            if u.get("isDelisted"):
                continue
            imp = c.get("impactPxs") or [None, None]
            d = {"mark": _f(c.get("markPx")), "oracle": _f(c.get("oraclePx")), "mid": _f(c.get("midPx")),
                 "funding": _f(c.get("funding")), "premium": _f(c.get("premium")), "oi": _f(c.get("openInterest")),
                 "vlm24": _f(c.get("dayNtlVlm")), "prev_day": _f(c.get("prevDayPx")), "imp_bid": _f(imp[0]), "imp_ask": _f(imp[1])}
            self.ctx[coin] = d
            if d["mid"] and (coin not in self.mids or ":" in coin):   # HIP-3: WebSocket allMids bunları vermez
                self.mids[coin] = d["mid"]
            rows.append((now, coin, d["mark"], d["oracle"], d["mid"], d["funding"], d["premium"], d["oi"], d["vlm24"],
                         d["prev_day"], d["imp_bid"], d["imp_ask"]))
        # bağlam: yalnız ilgili coin'ler (kadro pozisyonları + sim pozisyonları + en büyük 30 OI) kaydedilir
        watch = {p["coin"] for p in self.open_sim()} | {r["coin"] for r in self.ar.q(
            "SELECT DISTINCT coin FROM hl_positions WHERE ts>=?", (now - 2 * 3600,))}
        big = sorted(((d["oi"] or 0) * (d["mark"] or 0), coin) for coin, d in self.ctx.items())[-30:]
        watch |= {coin for _, coin in big}
        self.ar.xmany("INSERT INTO hl_ctx(ts, coin, mark, oracle, mid, funding, premium, oi, vlm24, prev_day, imp_bid, imp_ask) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [r for r in rows if r[1] in watch])
        if now - float(self.ar.get_meta("hl_uni_ts") or 0) > 6 * 3600:
            self.ar.set_meta("hl_uni_ts", now)
            self.ar.xmany("INSERT INTO hl_universe(ts, coin, max_lev, sz_dec, delisted) VALUES (?,?,?,?,?)",
                          [(now, u["name"], u.get("maxLeverage"), u.get("szDecimals"), 1 if u.get("isDelisted") else 0) for u in uni])
        for coin, a, b in changed:
            self.ar.kaydet("lab2", "evren", {"coin": coin, "max_lev_eski": a, "max_lev_yeni": b}, coin)
        self.ctx_ts = now

    async def refresh_positions(self):
        now = time.time()
        rows, net = [], {}
        for t in self.roster():
            try:
                st = await self.hl.state(t["addr"])
            except Exception as e:  # noqa: BLE001
                log.debug("durum %s: %s", t["addr"][:8], e)
                continue
            acct = _f((st.get("marginSummary") or {}).get("accountValue"))
            if acct:
                self.ar.x("UPDATE hl_traders SET acct=? WHERE addr=?", (acct, t["addr"]))
            for ap in st.get("assetPositions") or []:
                p = ap.get("position") or {}
                szi = _f(p.get("szi")) or 0.0
                if not szi:
                    continue
                lev = p.get("leverage") or {}
                ntl = _f(p.get("positionValue")) or 0.0
                rows.append((now, t["addr"], p.get("coin"), szi, _f(p.get("entryPx")), _f(lev.get("value")), lev.get("type"),
                             _f(p.get("liquidationPx")), _f(p.get("unrealizedPnl")), _f(p.get("marginUsed")), ntl, acct))
                net[p.get("coin")] = net.get(p.get("coin"), 0.0) + (ntl if szi > 0 else -ntl)
            await asyncio.sleep(0.1)
        self.ar.xmany("INSERT INTO hl_positions(ts, addr, coin, szi, entry, lev, lev_type, liq_px, upnl, margin, ntl, acct) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        tot = sum(abs(v) for v in net.values()) or 1.0
        self.ar.olc_coklu([("hl.net_long_pct", v / tot * 100, coin) for coin, v in net.items()])
        self.last_pos = now

    async def refresh_funding_history(self):
        now = time.time()
        coins = {p["coin"] for p in self.open_sim()} | {r["coin"] for r in self.ar.q(
            "SELECT DISTINCT coin FROM hl_positions WHERE ts>=?", (now - 3600,))}
        for coin in list(coins)[:40]:
            try:
                hist = await self.hl.funding_history(coin, int((now - 26 * 3600) * 1000))
            except Exception:  # noqa: BLE001
                continue
            self.ar.xmany("INSERT OR IGNORE INTO hl_funding(coin, time_ms, rate, premium) VALUES (?,?,?,?)",
                          [(coin, int(h.get("time") or 0), _f(h.get("fundingRate")), _f(h.get("premium"))) for h in hist])
            await asyncio.sleep(0.1)
        try:
            pf = await self.hl.predicted_fundings()
            rows = []
            for coin, venues in pf:
                for v, d in venues:
                    rows.append((f"hl.pred_funding.{v}", _f(d.get("fundingRate")) or 0.0, coin))
            self.ar.olc_coklu(rows)
        except Exception:  # noqa: BLE001
            pass
        self.last_fund = now

    async def refresh_book(self):
        now = time.time()
        for coin in {p["coin"] for p in self.open_sim()}:
            try:
                b = await self.hl.l2(coin)
            except Exception:  # noqa: BLE001
                continue
            lv = b.get("levels") or [[], []]
            bids, asks = lv[0], lv[1]
            if not bids or not asks:
                continue
            bid, ask = _f(bids[0]["px"]), _f(asks[0]["px"])
            spread = (ask - bid) / ((ask + bid) / 2) * 1e4 if bid and ask else None
            self.ar.x("INSERT INTO hl_book(ts, coin, bid, ask, spread_bps, depth_bid, depth_ask) VALUES (?,?,?,?,?,?,?)",
                      (now, coin, bid, ask, spread, sum(_f(x["sz"]) * _f(x["px"]) for x in bids),
                       sum(_f(x["sz"]) * _f(x["px"]) for x in asks)))
            self.ar.olc("hl.spread_bps", spread or 0, coin)
            await asyncio.sleep(0.1)
        self.last_book = now

    # ---------------------------------------------------------------- döngü
    async def loop(self):
        c = self.cfg.lab2
        await asyncio.sleep(5)
        if self.ws:
            asyncio.create_task(self.ws.run())
            self.ws.set_users([t["addr"] for t in self.roster()][:10])
        last_ctx = last_poll = 0.0
        while True:
            if not c.enabled:
                await asyncio.sleep(30)
                continue
            now = time.time()
            try:
                self.busy = True
                if now - last_ctx >= float(c.ctx_sec):
                    await self.refresh_ctx()
                    last_ctx = now
                    self.mark_positions()
                    self.apply_funding()
                    self.snapshot_equity()
                if now - self.last_lb >= float(c.leaderboard_hours) * 3600:
                    await self.refresh_roster()
                if now - last_poll >= float(c.poll_sec):
                    await self.poll_fills()
                    last_poll = now
                if now - self.last_pos >= float(c.positions_min) * 60:
                    await self.refresh_positions()
                if now - self.last_fund >= 3600:
                    await self.refresh_funding_history()
                if now - self.last_book >= 300:
                    await self.refresh_book()
                if not getattr(self, "_golge_task", None):
                    self._golge_task = asyncio.create_task(self.golge.loop())
                self.status = f"kadro {len(self.roster())} · sim {self.equity()['n_open']} açık"
            except Exception:  # noqa: BLE001
                log.exception("lab2 döngüsü")
            finally:
                self.busy = False
            await asyncio.sleep(5)

    # ---------------------------------------------------------------- özet
    def summary(self) -> dict:
        e = self.equity()
        since = float(self.ar.get_meta("hl_sim_since") or time.time())
        closed = self.ar.q("SELECT * FROM hl_sim_pos WHERE status='closed' ORDER BY closed_ts DESC LIMIT 200")
        rets = [((p["realized"] or 0) + (p["funding"] or 0)) / max(1e-9, (p["ntl"] or 0) / (p["lev"] or 1)) for p in closed]
        start = float(self.cfg.lab2.sim_equity_usd)
        peak = float(self.ar.get_meta("hl_sim_peak") or start)
        return {"equity": e["equity"], "cash": e["cash"], "upnl": e["upnl"], "n_open": e["n_open"], "ntl": e["ntl"],
                "start": start, "since": since, "pnl": e["equity"] - start, "pnl_pct": (e["equity"] / start - 1) * 100 if start else 0,
                "dd_pct": (1 - e["equity"] / peak) * 100 if peak else 0, "closed_n": len(closed),
                "win": (sum(1 for r in rets if r > 0) / len(rets)) if rets else None,
                "mean_ret": (sum(rets) / len(rets)) if rets else None, "roster": len(self.roster()),
                "status": self.status, "busy": self.busy, "notes": dict(self.notes), "weight_min": self.hl.weight_min,
                "ws": bool(self.ws and self.ws.connected), "last_lb": self.last_lb, "universe": len(self.universe),
                "esik": getattr(self, "esik", None), "saglik": getattr(self, "saglik", {}), "analistler": getattr(self, "analistler", []),
                "hazirlik": getattr(self, "hazirlik", []), "kurul_puan": getattr(self, "kurul_puan", {}),
                "degerlendirme": getattr(getattr(self, "kurul", None), "degerlendirme", []), "golge": self.golge.ozet(),
                "lab_n": (self.ar.one("SELECT COUNT(*) n FROM hl_traders WHERE state='lab'") or {}).get("n", 0)}

    def open_rows(self) -> list[dict]:
        out = []
        for p in self.open_sim():
            m = self.mark_of(p["coin"]) or p["entry"]
            d = (m - p["entry"]) * p["sz"] * (1 if p["side"] == "long" else -1) + (p["funding"] or 0)
            out.append({**p, "mark": m, "pnl": d, "pct": d / p["margin"] * 100 if p["margin"] else 0,
                        "name": self._name(p["addr"])})
        return out

    def closed_rows(self, limit: int = 20) -> list[dict]:
        rows = self.ar.q("SELECT * FROM hl_sim_pos WHERE status='closed' ORDER BY closed_ts DESC, id DESC LIMIT ?", (limit,))
        from .kaynak import label
        for p in rows:
            m0 = (p["ntl"] or 0) / (p["lev"] or 1)
            p["pnl"] = (p["realized"] or 0) + (p["funding"] or 0)
            p["pct"] = p["pnl"] / m0 * 100 if m0 else 0
            p["name"] = self._name(p["addr"])
            p["reason"] = label(p.get("reason"))
        return rows

    def _name(self, addr: str) -> str:
        r = self.ar.one("SELECT name FROM hl_traders WHERE addr=?", (addr,))
        return (r["name"] if r and r["name"] else addr[:6] + "…" + addr[-4:])


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def profile_fills(fills: list[dict]) -> dict:
    """Trader yapısı: tutma süresi (açılış->kapanış medyanı), coin dağılımı, taker oranı, kâr (closedPnl), boy."""
    opens: dict = {}
    holds, pnls, sizes, taker = [], [], [], 0
    coins: dict = {}
    for f in sorted(fills, key=lambda x: int(x.get("time") or 0)):
        coin = f.get("coin")
        kind, side = hlmod.fill_kind(f)
        t = int(f.get("time") or 0) / 1000
        coins[coin] = coins.get(coin, 0) + 1
        sizes.append(float(f.get("px") or 0) * float(f.get("sz") or 0))
        taker += 1 if f.get("crossed") else 0
        pnl = float(f.get("closedPnl") or 0)
        if pnl:
            pnls.append(pnl - float(f.get("fee") or 0))
        if kind == "open":
            opens.setdefault(coin, t)
        elif kind in ("close", "flip"):
            t0 = opens.pop(coin, None)
            if t0:
                holds.append((t - t0) / 60)
            if kind == "flip":
                opens[coin] = t
    holds.sort()
    tot = sum(1 for _ in fills) or 1
    return {"n": len(fills), "coins": sorted(coins.items(), key=lambda kv: -kv[1])[:8],
            "med_hold_min": holds[len(holds) // 2] if holds else None, "n_round": len(holds),
            "taker_share": taker / tot, "pnl_closed": sum(pnls), "win": (sum(1 for x in pnls if x > 0) / len(pnls)) if pnls else None,
            "med_ntl": sorted(sizes)[len(sizes) // 2] if sizes else None}
