"""GÖZCÜ TEYZE: iki trader odasını gözler (spot = gerçek para kadrosu, kaldıraç = Lab 2 sim kadrosu). Giren / çıkan
trader'lar kapıdan sözle girer / çıkar (balon + oda görseli); gerçek alım / satış / kâr satışı bildirimleri (sesli);
saatte bir rastgele dakikada bir teyze sözü (balon + oda görseli, sessiz)."""
from __future__ import annotations

import json
import time

from ..ajan import Ajan, kural_defteri_olustur
from ..kaynak import label
from .. import gorsel, sozler

KURAL = """
Gözcü Teyze kuralları:
- Spot odası = canlı sistemde durumu 'onayli' olan trader'lar (kaynak: canlı DB + panel). Kaldıraç odası = Lab 2 kadrosu.
- Giriş: kopya_log'da 'onayli'ye geçiş -> trader kapıdan girer, 20 giriş sözünden biri; çıkış: 'onayli'den çıkış -> 20 çıkış sözü.
  Olay arşive (oda_olay) ve Telegram'a oda görseli ile gider (sessiz). Lab 1 kararı belirler, teyze yalnız gözler.
- Gerçek işlemler (sesli): yeni gerçek alım "Alım · TOKEN · tutar", kâr satışı / kısmi satış / ana para çıkarıldı,
  kapanış "Satış · TOKEN · ±$ (±%)". Kaynak canlı DB positions + txs (salt-okunur).
- Teyze sözü: her saat rastgele dakikada bir (100 söz), bulunduğu odanın görseli ile, sessiz (notify.teyze_sozleri=false kapatır).
- Günde en iyi / en kötü işlem raporda; zararda trader'lar bulgu olarak Lab 1'e iletilir.
"""


def _e(x) -> str:
    import html
    return html.escape(str(x if x is not None else ""), quote=False)


class Gozcu(Ajan):
    ad, unvan, oda, aralik = "gozcu", "Gözcü Teyze", "spot", 30.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Gözcü Teyze", KURAL)
        self.last_log_ts = float(self.ar.get_meta("gozcu_last_log") or (time.time() - 600))
        self.last_close_ts = float(self.ar.get_meta("gozcu_last_close") or (time.time() - 60))
        self.last_open_ts = float(self.ar.get_meta("gozcu_last_open") or time.time())
        self.last_tx_ts = float(self.ar.get_meta("gozcu_last_tx") or time.time())
        self.son_soz_ts = float(self.ar.get_meta("gozcu_son_soz") or 0)
        self.traders: list[dict] = []
        self.lev: list[dict] = []
        self._lev_prev: set | None = None
        self.transitions: dict = {}
        self.last_events: list[dict] = []
        self.sozler: list[dict] = []
        self.sec = sozler.Secici(sozler.TEYZE, 40)
        self.giris = sozler.Secici(sozler.TRADER_GIRIS, 8)
        self.cikis = sozler.Secici(sozler.TRADER_CIKIS, 8)
        self.bubbles: dict = {}          # aktör id -> (söz, bitiş)
        self.bubble_bitis = 0.0
        self.oda_simdi = "spot"

    def kadro(self) -> list[dict]:
        ro = {r["id"]: r for r in self.core.panel.roster()}
        out = []
        for L in self.core.db.kopya_life():
            if L["state"] != "onayli" or not L["active"]:
                continue
            r = ro.get(L["trader_id"]) or {}
            roi = r.get("roi")
            out.append({"id": L["trader_id"], "handle": L["handle"], "wallet": L["wallet"], "since": L["since"],
                        "pnl_pct": (float(roi) * 100) if roi is not None else None, "n": r.get("n"),
                        "ex_best": r.get("ex_best"), "reason": L["reason"]})
        out.sort(key=lambda r: -(r["pnl_pct"] if r["pnl_pct"] is not None else -999))
        return out

    async def tick(self):
        db = self.core.db
        now = time.time()
        self.traders = await self.core.in_thread(self.kadro)
        n_open = len(self.core.panel.open_positions())
        # kaldıraç odası (Lab 2 kadrosu)
        lev = []
        for t in self.core.lab2.roster():
            lev.append({"id": t.get("addr"), "handle": t.get("name") or (t.get("addr") or "?")[:7], "pnl_pct": float(t.get("week_roi") or 0) * 100,
                        "since": t.get("since") or t.get("ts")})
        cur = {t["id"] for t in lev}
        if self._lev_prev is not None and cur != self._lev_prev:
            ev = []
            for t in lev:
                if t["id"] not in self._lev_prev:
                    soz = self.giris.sec()
                    self.bubbles[f"lv_{t['id']}"] = (soz, now + 40)
                    self.ar.oda_olay_ekle("lev", t["handle"], "girdi", "Lab 2 kadrosu", {"addr": t["id"]})
                    ev.append({"handle": t["handle"], "kind": "girdi", "reason": "Lab 2 kadrosu", "oda": "lev", "aid": f"lv_{t['id']}", "soz": soz})
                    self.core.haber("lev", "giris", f"{t['handle']} kaldıraç odasına girdi: {soz}", 1)
            for aid in self._lev_prev - cur:
                soz = self.cikis.sec()
                ev.append({"handle": str(aid)[:7], "kind": "çıktı", "reason": "Lab 2 kadrosu", "oda": "lev", "aid": f"lv_{aid}", "soz": soz})
                self.ar.oda_olay_ekle("lev", str(aid)[:10], "çıktı", "Lab 2 kadrosu", {"addr": aid})
                self.core.haber("lev", "cikis", f"{str(aid)[:7]} kaldıraç odasından çıktı: {soz}", 1)
            if ev:
                self.core.haberci_kuyruk("oda", ev)
        self._lev_prev = cur
        self.lev = lev
        self.status = f"{len(self.traders)} spot · {len(lev)} kaldıraç · {n_open} açık"
        self.mood = "g" if self.traders else "y"
        # spot odası olayları
        events = db.kopya_log(self.last_log_ts)
        new_ev = []
        for e in events:
            self.last_log_ts = max(self.last_log_ts, float(e["ts"]))
            if e["new"] == "onayli":
                kind = "girdi"
                soz = self.giris.sec()
                self.transitions[e["trader_id"]] = ("enter", now)
            elif e["old"] == "onayli":
                kind = "çıktı" if e["new"] != "askida" else "askıya alındı"
                soz = self.cikis.sec()
                self.transitions[e["trader_id"]] = ("leave", now)
            else:
                continue
            self.bubbles[f"tr_{e['trader_id']}"] = (soz, now + 40)
            self.ar.oda_olay_ekle("trader", e["handle"], kind, e["reason"] or "", {"tid": e["trader_id"], "old": e["old"], "new": e["new"]})
            self.not_yaz("oda", f"{e['handle']} odaya {kind}: {e['reason'] or ''} · \"{soz}\"", {"tid": e["trader_id"], "new": e["new"]}, onem=1)
            self.core.haber("spot", "giris" if kind == "girdi" else "cikis", f"{e['handle']} odaya {kind} ({e['reason'] or ''}): {soz}", 1)
            new_ev.append({"handle": e["handle"], "kind": kind, "reason": e["reason"] or "", "tid": e["trader_id"], "new": e["new"],
                           "oda": "spot", "aid": f"tr_{e['trader_id']}", "soz": soz})
        if new_ev:
            self.ar.set_meta("gozcu_last_log", self.last_log_ts)
            self.last_events = (new_ev + self.last_events)[:30]
            self.core.haberci_kuyruk("oda", new_ev)
            self.mesaj("lab1_mudur", "kadro değişti", "; ".join(f"{e['handle']} {e['kind']}" for e in new_ev), new_ev)
        self.transitions = {t: v for t, v in self.transitions.items() if now - v[1] < 90}
        # gerçek kapanışlar (sesli)
        fx = float(self.core.panel.kasa().get("sol_usd") or 0)
        M = lambda v, s=True: gorsel.money(float(v or 0) * fx, "$", s) if fx else gorsel.money(float(v or 0), "SOL", s)  # noqa: E731
        closes = [p for p in db.closed_real(self.last_close_ts, None) if float(p["closed_ts"] or 0) > self.last_close_ts]
        for p in sorted(closes, key=lambda r: r["closed_ts"]):
            self.last_close_ts = max(self.last_close_ts, float(p["closed_ts"]))
            self.ar.set_meta("gozcu_last_close", self.last_close_ts)
            pct = (p["pnl_sol"] or 0) / p["cost_sol"] * 100 if p["cost_sol"] else 0
            self.not_yaz("islem", f"Kapandı {p['symbol']} {pct:+.0f}% ({(p['pnl_sol'] or 0):+.4f} SOL) · {p['handle']} · {label(p['exit_reason'])}",
                         {"pid": p["id"], "pct": pct}, onem=2 if abs(pct) >= 30 else 1)
            self.ar.kaydet("gozcu", "kapanis", {k: p.get(k) for k in ("id", "symbol", "mint", "handle", "trader_id", "opened_ts", "closed_ts",
                                                                       "cost_sol", "pnl_sol", "exit_reason", "chase_pct", "policy")}, str(p["id"]))
            self.core.haber("spot", "satis", f"{p['symbol']} kapandı {pct:+.0f}% ({M(p['pnl_sol'])}) · {p['handle']} · {label(p['exit_reason'])}", 2)
            if self.core.tg.enabled:
                mins = ((p["closed_ts"] or now) - (p["opened_ts"] or now)) / 60
                held = f"{mins:.0f} dk" if mins < 90 else f"{gorsel.num(mins / 60, 1)} sa"
                self.core.haberci_kuyruk("metin_sesli", f"<b>Satış</b> · {_e(p['symbol'])} · {M(p['pnl_sol'])} ({gorsel.pct(pct)})\n"
                                         f"{M(p['cost_sol'], False)} → {M((p['cost_sol'] or 0) + (p['pnl_sol'] or 0), False)} · {held} tutuldu · "
                                         f"{_e(label(p['exit_reason']))} · {_e(p['handle'])}")
        if not closes:
            self.last_close_ts = max(self.last_close_ts, now - 1)
        # yeni gerçek alımlar (sesli)
        from ..kaynak import defter_kosul
        kq, ka = defter_kosul("p")
        for p in sorted(db.q("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE p.book='live' AND " + kq +
                             " AND p.opened_ts>? ORDER BY p.opened_ts", tuple(ka) + (self.last_open_ts,)), key=lambda r: r["opened_ts"]):
            self.last_open_ts = max(self.last_open_ts, float(p["opened_ts"]))
            self.ar.set_meta("gozcu_last_open", self.last_open_ts)
            self.not_yaz("alim", f"Alım {p['symbol']} {(p['cost_sol'] or 0):.4f} SOL · {p['handle']}", {"pid": p["id"]}, onem=1)
            self.core.haber("spot", "alim", f"{p['symbol']} alındı {M(p['cost_sol'], False)} · {p['handle']}", 2)
            if self.core.tg.enabled:
                ro = next((r for r in self.traders if r["id"] == p["trader_id"]), None)
                parts = [f"{_e(p['handle'])} {gorsel.money(float(p.get('order_usd') or p.get('trader_usd') or 0), '$', False)} aldı"]
                if p.get("chase_pct") is not None:
                    parts.append(f"fiyat farkı {gorsel.pct(float(p['chase_pct']))}")
                if p.get("latency") is not None:
                    parts.append(f"gecikme {float(p['latency']):.1f} sn")
                if ro and ro.get("pnl_pct") is not None:
                    parts.append(f"lab kopyamız {ro.get('n') or 0} sonuç {gorsel.pct(ro['pnl_pct'], 0)}")
                self.core.haberci_kuyruk("metin_sesli", f"<b>Alım</b> · {_e(p['symbol'])} · {M(p['cost_sol'], False)}\n" + " · ".join(parts))
        # kısmi satışlar
        for tx in db.q("SELECT t.ts, t.ctx, t.result, p.symbol FROM txs t LEFT JOIN positions p ON p.id=t.position_id WHERE t.kind='sell' "
                       "AND t.status='confirmed' AND t.applied=1 AND t.ts>? ORDER BY t.ts", (self.last_tx_ts,)):
            self.last_tx_ts = max(self.last_tx_ts, float(tx["ts"]))
            self.ar.set_meta("gozcu_last_tx", self.last_tx_ts)
            try:
                c, res = json.loads(tx["ctx"] or "{}"), json.loads(tx["result"] or "{}")
            except ValueError:
                continue
            op = c.get("op") or "close"
            if op == "close" or not self.core.tg.enabled:
                continue
            got = float(res.get("sol_received") or res.get("sol") or 0)
            frac = float(c.get("frac") or 0) * 100
            if op in ("copy_tp", "ladder"):
                mult = c.get("mult")
                self.core.haber("spot", "kar_satis", f"{tx['symbol']} kâr satışı {gorsel.num(float(mult or 0), 1)}x · %{frac:.0f} → {M(got, False)}", 2)
                self.core.haberci_kuyruk("metin_sesli", f"<b>Kâr satışı</b> · {_e(tx['symbol'])} · {gorsel.num(float(mult or 0), 1).rstrip('0').rstrip(',')}x\n"
                                         f"%{frac:.0f} satıldı → {M(got, False)} cüzdana")
            elif op == "partial":
                self.core.haber("spot", "kismi_satis", f"{tx['symbol']} kısmi satış %{frac:.0f} → {M(got, False)}", 2)
                self.core.haberci_kuyruk("metin_sesli", f"<b>Kısmi satış</b> · {_e(tx['symbol'])}\ntrader sattı, biz de: %{frac:.0f} satıldı → {M(got, False)} cüzdana")
            elif op == "initial":
                self.core.haber("spot", "anapara", f"{tx['symbol']} ana para çıkarıldı {M(got, False)}", 2)
                self.core.haberci_kuyruk("metin_sesli", f"<b>Ana para çıkarıldı</b> · {_e(tx['symbol'])}\n{M(got, False)} cüzdana · kalan sürüyor")
        # teyze sözü (saatte bir, rastgele dakika)
        if getattr(self.cfg.notify, "teyze_sozleri", True) and sozler.sira_geldi_mi(now, "teyze", self.son_soz_ts):
            self.son_soz_ts = now
            self.ar.set_meta("gozcu_son_soz", now)
            soz = self.sec.sec()
            self.oda_simdi = "lev" if (lev and int(now // 3600) % 3 == 0) else "spot"
            self.bubble, self.bubble_bitis = soz, now + 25
            self.sozler = ([{"ts": now, "metin": soz, "oda": self.oda_simdi}] + self.sozler)[:30]
            self.not_yaz("soz", soz, onem=1)
            self.core.oda_foto(self.oda_simdi, f"<b>Gözcü Teyze:</b> {_e(soz)}\n{len(self.traders)} onaylı · {n_open} açık işlem", True,
                               {"gozcu": soz}, bekle=1.0)
        if self.bubble and now > self.bubble_bitis:
            self.bubble = None
        self.bubbles = {k: v for k, v in self.bubbles.items() if v[1] > now}
        self.ar.olc_coklu([("oda.onayli", len(self.traders), None), ("oda.acik", n_open, None), ("oda.lev", len(lev), None)], now)

    def scene_state(self) -> dict:
        d = super().scene_state()
        d["state"] = "idle"
        return d

    def scene_traders(self) -> list[dict]:
        out = []
        now = time.time()
        for t in self.traders:
            tr = self.transitions.get(t["id"])
            b = self.bubbles.get(f"tr_{t['id']}")
            out.append({**t, "state": tr[0] if tr else "in", "bubble": b[0] if b and b[1] > now else None})
        return out

    def scene_lev(self) -> list[dict]:
        now = time.time()
        out = []
        for t in self.lev:
            b = self.bubbles.get(f"lv_{t['id']}")
            out.append({**t, "state": "in", "bubble": b[0] if b and b[1] > now else None})
        return out

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        db = self.core.db
        closed = db.closed_real(since, None)
        wins = [p for p in closed if (p["pnl_sol"] or 0) > 0]
        best = max(closed, key=lambda p: (p["pnl_sol"] or 0) / (p["cost_sol"] or 1), default=None)
        worst = min(closed, key=lambda p: (p["pnl_sol"] or 0) / (p["cost_sol"] or 1), default=None)
        ev = self.ar.oda_olaylari("trader", since, 200)
        r["ozet"] = [f"Spot odası: {len(self.traders)} onaylı · dönemde {sum(1 for e in ev if e['olay'] == 'girdi')} girdi / "
                     f"{sum(1 for e in ev if e['olay'] != 'girdi')} çıktı · kaldıraç odası {len(self.lev)} (Lab 2 sim)",
                     f"Gerçek işlem: {len(closed)} kapandı, {len(wins)} kârlı, {sum((p['pnl_sol'] or 0) for p in closed):+.4f} SOL"
                     + (f" · en iyi {best['symbol']} {(best['pnl_sol'] or 0) / (best['cost_sol'] or 1) * 100:+.0f}%" if best else "")
                     + (f" · en kötü {worst['symbol']} {(worst['pnl_sol'] or 0) / (worst['cost_sol'] or 1) * 100:+.0f}%" if worst else "")]
        by: dict = {}
        for p in closed:
            d = by.setdefault(p["handle"], [0, 0.0])
            d[0] += 1
            d[1] += (p["pnl_sol"] or 0)
        for h, (n, s) in sorted(by.items(), key=lambda kv: kv[1][1])[:3]:
            if s < 0 and n >= 3:
                r["bulgular"].append({"metin": f"{h}: dönemde {n} gerçek işlem, toplam {s:+.4f} SOL (zararda)", "onem": 2})
        for h, (n, s) in sorted(by.items(), key=lambda kv: -kv[1][1])[:2]:
            if s > 0 and n >= 2:
                r["bulgular"].append({"metin": f"{h}: dönemde {n} gerçek işlem, toplam {s:+.4f} SOL", "onem": 1})
        return r
