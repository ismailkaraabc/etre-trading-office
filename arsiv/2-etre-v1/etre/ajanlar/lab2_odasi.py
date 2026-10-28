"""LAB 2 MÜDÜRÜ + 20 ANALİST (Hyperliquid kaldıraç, SİM): kârlı kaldıraçlı trader'ları bul, sim'de birebir kopyala,
gerçeğe hazırlık kontrol listesi tut (veri sağlığı, gecikme, dolum, funding, likidasyon). Sim işlemler Telegram'a
"KALDIRAÇ · SİM" etiketiyle gider (sessiz). İleride gerçek: lab2.gercek=true + keys.hl_wallet / hl_private_key (Finans)."""
from __future__ import annotations

import html
import time

from ..ajan import Ajan, kural_defteri_olustur
from .. import analist, gorsel

KURAL = """
Lab 2 kuralları:
- Kadro süzgeci (lab2.*): hesap $20k-5M, hafta ve ay kârı > 0, hacim > 0, 7 günde 10-1500 dolum, aylık düşüş ≤ %35.
  6 saatte bir liderlik tablosu; kadro = kaldıraç odası (Gözcü Teyze gözler).
- Sim: trader notional/hesap oranı x sim kasa; kaldıraç ≤ max_leverage; taker ücreti + kayma; saatlik funding; likidasyon marjın %90'ında.
- 20 analist (analist.LAB2_SISTEMLER) -> kurul puanı; eşik uyarlanır (lab2.hedef_min..hedef_max). Toplantıda değerlendirme.
- Gerçeğe hazırlık: WS bağlı, mid yaşı < 60 sn, dolum izleme ≤ 60 sn, funding verisi taze (< 2 sa), liderlik < 8 sa, son 7 gün
  sim gecikmesi ort < 20 sn, likidasyon 0, API hatası az, sim 14 gün net kârlı. Hepsi yeşil değilse gerçek para yok.
- Sim bildirimleri: açılış / kapanış (sessiz, "KALDIRAÇ · SİM"); likidasyon sesli.
"""


class Lab2Mudur(Ajan):
    ad, unvan, oda, aralik = "lab2_mudur", "Lab 2 Müdürü", "lab2", 300.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Lab 2 Müdürü (Hyperliquid)", KURAL)
        self.lab = core.lab2
        c = self.cfg.lab2
        self.kurul = analist.Kurul("lab2", analist.LAB2_SISTEMLER, self.ar, getattr(c, "sistem_agirlik", None) and dict(c.sistem_agirlik),
                                   int(getattr(c, "hedef_min", 5)), int(getattr(c, "hedef_max", 16)), 60.0, 50.0)
        self.lab.kurul = self.kurul
        self._seen_close = 0
        self._seen_liq = 0
        self._seen_open_id = int(float(self.ar.get_meta("lab2_seen_open_id") or 0))
        self._last_kurul = 0.0
        self._last_deg_day = ""

    def kurul_hesapla(self):
        self.kurul.agirlik_cfg = dict(getattr(self.cfg.lab2, "sistem_agirlik", None) or {})
        hes = analist.lab2_hesaplayicilar(self.lab, self.ar)
        addrs = [r["addr"] for r in self.ar.q("SELECT addr FROM hl_traders WHERE state IN ('onayli','lab','izleniyor','aday')")]
        res = self.kurul.hesapla(addrs, hes, {r["addr"] for r in self.lab.roster()})
        self.lab.kurul_puan = {a: v["puan"] for a, v in res.items()}
        self.lab.esik = self.kurul.esik
        self.lab.saglik = self.kurul.saglik
        self.lab.analistler = self.kurul.analist_durumlari()
        self._last_kurul = time.time()

    def hazirlik(self) -> list[dict]:
        s = self.lab.summary()
        now = time.time()
        hl = self.core.hl
        L = [dict(ad="WebSocket bağlı", ok=bool(s.get("ws")), not_="userFills anında" if s.get("ws") else "yalnız 45 sn poll"),
             dict(ad="Liderlik tablosu taze", ok=(now - float(s.get("last_lb") or 0)) < 8 * 3600, not_=f"{(now - float(s.get('last_lb') or 0)) / 3600:.1f} sa önce"),
             dict(ad="API hatası az", ok=hl.errors < 20 and hl.limited < 20, not_=f"{hl.errors} hata · {hl.limited} x 429"),
             dict(ad="Kadro var", ok=(s.get("roster") or 0) >= 3, not_=f"{s.get('roster')} trader")]
        try:
            r = self.ar.one("SELECT AVG(latency_s) l, SUM(reason='liquidation') liq, COUNT(*) n, SUM(COALESCE(realized,0)+COALESCE(funding,0)) pnl "
                            "FROM hl_sim_pos WHERE status='closed' AND closed_ts>=?", (now - 14 * 86400,)) or {}
            L.append(dict(ad="Kopya gecikmesi < 20 sn", ok=(r.get("l") or 0) < 20 and (r.get("n") or 0) > 0, not_=f"ort {float(r.get('l') or 0):.1f} sn ({int(r.get('n') or 0)} işlem)"))
            L.append(dict(ad="Likidasyon yok (14 g)", ok=int(r.get("liq") or 0) == 0, not_=f"{int(r.get('liq') or 0)}"))
            L.append(dict(ad="Sim 14 gün net kârlı", ok=float(r.get("pnl") or 0) > 0 and int(r.get("n") or 0) >= 10, not_=f"{gorsel.money(float(r.get('pnl') or 0), '$')} · {int(r.get('n') or 0)} işlem"))
            c = self.ar.one("SELECT MAX(ts) t FROM hl_ctx") or {}
            L.append(dict(ad="Piyasa verisi taze", ok=bool(c.get("t")) and now - float(c.get("t") or 0) < 300, not_=f"{(now - float(c.get('t') or now)):.0f} sn önce"))
            f = self.ar.one("SELECT MAX(time_ms) t FROM hl_funding") or {}
            L.append(dict(ad="Funding verisi taze", ok=bool(f.get("t")) and now - float(f.get("t") or 0) / 1000 < 2 * 3600, not_=f"{(now - float(f.get('t') or 0) / 1000) / 3600:.1f} sa önce" if f.get("t") else "yok"))
        except Exception as e:  # noqa: BLE001
            L.append(dict(ad="Sim verisi okunamadı", ok=False, not_=type(e).__name__))
        L.append(dict(ad="Gerçek cüzdan tanımlı", ok=bool((self.cfg.data.get("keys") or {}).get("hl_wallet")), not_="keys.hl_wallet (Finans)"))
        return L

    async def tick(self):
        s = self.lab.summary()
        now = time.time()
        self.status = f"{s['status']} · sim {gorsel.money(s['equity'], '$', False)} ({gorsel.pct(s['pnl_pct'])})"
        self.mood = "g" if s["pnl"] >= 0 else "r"
        self.monitor = "train" if self.lab.busy else ("green" if s["pnl"] >= 0 else "red")
        self.state = "train" if self.lab.busy else "work"
        n = s["notes"]
        # sim açılışları (sessiz bildirim)
        try:
            rows = self.ar.q("SELECT id, addr, coin, side, entry, lev, margin, ntl, opened_ts FROM hl_sim_pos WHERE id>? AND status='open' ORDER BY id LIMIT 10",
                             (self._seen_open_id,))
            for p in rows:
                self._seen_open_id = max(self._seen_open_id, int(p["id"]))
                nm = self.lab._name(p["addr"])
                self.core.haber("lev", "sim_acilis", f"SİM açıldı {p['coin']} {p['side']} {p['lev']:g}x · marj {gorsel.money(p['margin'], '$', False)} · {nm}", 1)
                if self.core.tg.enabled:
                    self.core.haberci_kuyruk("metin", f"<b>KALDIRAÇ · SİM açılış</b> · {html.escape(str(p['coin']))} {p['side']} {float(p['lev'] or 0):g}x\n"
                                             f"giriş {float(p['entry'] or 0):g} · marj {gorsel.money(p['margin'], '$', False)} · notional {gorsel.money(p['ntl'], '$', False)} · {html.escape(nm)}")
            if rows:
                self.ar.set_meta("lab2_seen_open_id", self._seen_open_id)
        except Exception:  # noqa: BLE001
            pass
        if n["sim_close"] > self._seen_close:
            for p in self.lab.closed_rows(n["sim_close"] - self._seen_close):
                self.not_yaz("kapanis", f"SİM kapandı {p['coin']} {p['side']} {p['pct']:+.1f}% ({gorsel.money(p['pnl'], '$')}) · {p['name']} · {p['reason']}",
                             {"id": p["id"]}, onem=2 if abs(p["pct"]) >= 20 else 1)
                self.core.haber("lev", "sim_kapanis", f"SİM kapandı {p['coin']} {p['side']} {p['pct']:+.1f}% ({gorsel.money(p['pnl'], '$')}) · {p['name']}", 1)
                if self.core.tg.enabled:
                    self.core.haberci_kuyruk("metin", f"<b>KALDIRAÇ · SİM kapanış</b> · {html.escape(str(p['coin']))} {p['side']} · {gorsel.money(p['pnl'], '$')} ({gorsel.pct(p['pct'])})\n"
                                             f"{html.escape(str(p['reason']))} · ücret {gorsel.money(p.get('fees') or 0, '$', False)} · funding {gorsel.money(p.get('funding') or 0, '$')} · {html.escape(str(p['name']))}")
            self._seen_close = n["sim_close"]
        if n["liq"] > self._seen_liq:
            self.not_yaz("likidasyon", f"SİM likidasyon: toplam {n['liq']}", onem=3)
            self.mesaj("denetci", "likidasyon", f"Lab 2 sim'de likidasyon sayısı {n['liq']}")
            self.core.haber("lev", "likidasyon", f"SİM likidasyon (toplam {n['liq']})", 3)
            self.core.haberci_kuyruk("uyari", f"<b>KALDIRAÇ · SİM likidasyon</b> · toplam {n['liq']} · kaldıraç tavanı gözden geçirilmeli")
            self._seen_liq = n["liq"]
        if now - self._last_kurul >= 1800:
            await self.core.in_thread(self.kurul_hesapla)
        day = time.strftime("%Y-%m-%d")
        if time.localtime().tm_hour >= 4 and self._last_deg_day != day:
            self._last_deg_day = day
            await self.core.in_thread(self.kurul.degerlendir, analist.lab2_sonuc(self.ar))
        self.lab.hazirlik = self.hazirlik()
        self.ar.olc("hl.roster", s["roster"], None)

    def analistler(self) -> list[dict]:
        return self.kurul.analist_durumlari()

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        s = self.lab.summary()
        closed = self.lab.closed_rows(200)
        per = [p for p in closed if (p.get("closed_ts") or 0) >= since]
        wins = sum(1 for p in per if p["pnl"] > 0)
        fees = sum(float(p.get("fees") or 0) for p in per)
        fund = sum(float(p.get("funding") or 0) for p in per)
        oz = self.kurul.ozet()
        r["ozet"] = [f"SİM kasa {gorsel.money(s['equity'], '$', False)} ({gorsel.pct(s['pnl_pct'])} başlangıçtan) · açık {s['n_open']} "
                     f"· zirveden −%{s['dd_pct']:.1f} · kadro {s['roster']} · kurul eşik {oz['esik']:.0f} · aday {oz['aday']}",
                     f"Dönemde {len(per)} sim işlem, {wins} kârlı, net {gorsel.money(sum(p['pnl'] for p in per), '$')} · ücret "
                     f"{gorsel.money(fees, '$', False)} · funding {gorsel.money(fund, '$')} · WS {'açık' if s['ws'] else 'kapalı'}"]
        deg = self.kurul.degerlendir(analist.lab2_sonuc(self.ar))
        iyi = [d for d in deg if d["durum"] == "işe yarıyor"]
        ters = [d for d in deg if d["durum"] == "ters"]
        r["ozet"].append(f"20 sistem: işe yarıyor {len(iyi)} ({', '.join(d['kod'] for d in iyi) or '-'}) · ters {len(ters)} · belirsiz "
                         f"{sum(1 for d in deg if d['durum'] == 'belirsiz')}")
        hz = self.hazirlik()
        eksik = [h["ad"] for h in hz if not h["ok"]]
        r["ozet"].append(f"Gerçeğe hazırlık: {len(hz) - len(eksik)}/{len(hz)}" + (f" · eksik: {', '.join(eksik)}" if eksik else " · HAZIR (karar patronun)"))
        by: dict = {}
        for p in per:
            d = by.setdefault(p["name"], [0, 0.0])
            d[0] += 1
            d[1] += p["pnl"]
        for nm, (n, v) in sorted(by.items(), key=lambda kv: kv[1][1])[:2]:
            if v < 0:
                r["bulgular"].append({"metin": f"{nm}: {n} sim işlem, {gorsel.money(v, '$')}", "onem": 1})
        for nm, (n, v) in sorted(by.items(), key=lambda kv: -kv[1][1])[:2]:
            if v > 0:
                r["bulgular"].append({"metin": f"{nm}: {n} sim işlem, {gorsel.money(v, '$')}", "onem": 1})
        for d in ters[:2]:
            r["bulgular"].append({"metin": f"{d['kod']} {d['ad']} ters: {d['not']}", "onem": 2})
        liq = sum(1 for p in per if p.get("reason") == "liquidation")
        if liq >= 2:
            lev = float(self.cfg.lab2.max_leverage)
            r["oneriler"].append({"baslik": "Lab 2: kaldıraç tavanı düşürülsün", "metin":
                                  f"Dönemde {liq} likidasyon. max_leverage {lev:g} → {max(1.0, lev / 2):g} (Etre ayarı, sim).",
                                  "uygula": {"tur": "etre_ayar", "patch": {"lab2": {"max_leverage": max(1.0, lev / 2)}}}})
        r["oneriler"] += self.kurul.oneriler("lab2.sistem_agirlik")
        return r

    def yorum(self, raporlar: dict) -> list[str]:
        k = raporlar.get("finans") or {}
        if any("düşüş" in (o.get("baslik") or "") for o in k.get("oneriler") or []):
            s = self.lab.summary()
            return [f"Solana kasası düşerken Lab 2 sim {gorsel.pct(s['pnl_pct'])}; kaldıraç labı SİM, karşılaştırma için en az 2 hafta veri gerekir."]
        return []
