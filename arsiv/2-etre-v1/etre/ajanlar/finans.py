"""FİNANS DEPARTMANI: muhasebe müdürü + 2 memur. Kasayı sayar, DEFTER tutar (para girişi/çıkışı, işlem kâr/zararı,
ücretler, kimden geldiği), trader kâr/zarar tablosu, cüzdanlar (alım-satım / ana para / kaldıraç), ruh hali (gün K/Z).
6 saatte bir ruh hali görseli (finans odası + kasa özeti) Telegram'a gider."""
from __future__ import annotations

import time

from ..ajan import Ajan, kural_defteri_olustur
from .. import gorsel, sozler

KURAL = """
Finans kuralları:
- Kasa değeri = nakit (serbest SOL) + açık pozisyonların şu anki satış değeri. Gerçekleşen (kapalı) ve gerçekleşmemiş (açık) ayrı.
- DEFTER (finans_defter): her kapanan gerçek işlem (kaynak = trader), para yatırma / çekme / kumbara aktarımı (canlı DB
  cashflows), ücretler. Satırlar bir kez yazılır (ref ile), silinmez; toplantı raporunda dönem özeti.
- Trader kâr/zarar: son 7 gün, trader başına işlem sayısı, kârlı sayısı, toplam SOL.
- Ruh hali: bugün gerçekleşen > 0 keyifli, < 0 gergin, aksi sakin. Her 6 saatte bir Telegram'a finans odası görseli + söz.
- Eşikler: zirveden düşüş %10/15/20/30 geçişleri not; yeni giriş engeli değişimi; gün içi −%5.
- Cüzdanlar: alım-satım (canlı bot cüzdanı), ana para (kumbara adresi; patron Finans dosyasından çekim yapar),
  kaldıraç (keys.hl_wallet; ileride). İşlem tutarı kasaya oranlı (risk.size_pct), üst sınır yok (max_size_sol yüksek).
"""


class Finans(Ajan):
    ad, unvan, oda, aralik = "finans", "Muhasebe Müdürü", "finans", 60.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Finans Departmanı", KURAL)
        self.ar.x("CREATE TABLE IF NOT EXISTS finans_defter (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, tur TEXT NOT NULL, "
                  "kaynak TEXT, sol REAL, usd REAL, not_ TEXT, ref TEXT UNIQUE)")
        self.ar.x("CREATE INDEX IF NOT EXISTS ix_fd_ts ON finans_defter(ts)")
        self._dd_level = int(float(self.ar.get_meta("kasadar_dd_lvl") or 0))
        self._block = self.ar.get_meta("kasadar_block") or None
        self._snap = 0.0
        self._son_mood_foto = float(self.ar.get_meta("finans_son_mood_foto") or 0)
        self.kasa: dict = {}
        self.sec = {m: sozler.Secici(v, 4) for m, v in sozler.FINANS.items()}
        self.bubble_bitis = 0.0

    # ---------------------------------------------------------------- kasa
    def hesapla(self) -> dict:
        k = self.core.panel.kasa()
        db = self.core.db
        now = time.time()
        cf = db.cashflows("live" if k.get("real") else "sim")
        since = float(cf[0]["ts"]) if cf else 0.0
        real = 1 if k.get("real") else 0
        tot = db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl_sol),0) p, COALESCE(SUM(pnl_sol>0),0) w, COALESCE(SUM(fee_paid_sol),0) f "
                     "FROM positions WHERE book='live' AND real=? AND status='closed' AND closed_ts>=?", (real, since)) or {}
        d24 = db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl_sol),0) p, COALESCE(SUM(pnl_sol>0),0) w FROM positions WHERE book='live' "
                     "AND real=? AND status='closed' AND closed_ts>=?", (real, now - 86400)) or {}
        mid = time.mktime(time.localtime(now)[:3] + (0, 0, 0) + time.localtime(now)[6:])
        today = db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl_sol),0) p FROM positions WHERE book='live' AND real=? AND "
                       "status='closed' AND closed_ts>=?", (real, max(mid, since))) or {}
        try:
            rows = db.nav_history("live" if real else "sim", max(now - 7 * 86400, since))
            fx0 = float(k.get("sol_usd") or 0)
            usd = all((r.get("sol_usd") or fx0) for r in rows)
            k["nav_seri"] = [(float(r["ts"]), float(r["nav"] or 0) * (float(r["sol_usd"] or fx0) if usd else 1.0)) for r in rows]
            k["nav_seri_cur"] = "$" if usd else "SOL"
        except Exception:  # noqa: BLE001
            k["nav_seri"], k["nav_seri_cur"] = [], "$"
        k.update(closed_pnl=float(tot.get("p") or 0), closed_n=int(tot.get("n") or 0), closed_win=int(tot.get("w") or 0),
                 fees=float(tot.get("f") or 0), closed_24h=float(d24.get("p") or 0), closed_24h_n=int(d24.get("n") or 0),
                 closed_24h_win=int(d24.get("w") or 0), today_closed=float(today.get("p") or 0), today_n=int(today.get("n") or 0),
                 since=since, since_label=(f"{time.strftime('%d.%m %H:%M', time.localtime(since))} sıfırlamasından beri" if since else "başından beri"))
        return k

    # ---------------------------------------------------------------- defter
    def defter_yaz(self, k: dict) -> int:
        """Canlı DB'den defter satırları (bir kez): kapanan işlemler, nakit akışları. Dönüş: yeni satır sayısı."""
        db = self.core.db
        fx = float(k.get("sol_usd") or 0)
        n = 0
        real = 1 if k.get("real") else 0
        son = float(self.ar.get_meta("finans_defter_pos_ts") or 0)
        rows = db.q("SELECT p.id, p.symbol, p.closed_ts, p.pnl_sol, p.cost_sol, p.fee_paid_sol, p.exit_reason, t.handle FROM positions p "
                    "LEFT JOIN traders t ON t.id=p.trader_id WHERE p.book='live' AND p.real=? AND p.status='closed' AND p.closed_ts>? "
                    "ORDER BY p.closed_ts LIMIT 500", (real, son))
        for p in rows:
            ref = f"pos:{p['id']}"
            if self.ar.one("SELECT 1 FROM finans_defter WHERE ref=?", (ref,)):
                continue
            self.ar.x("INSERT OR IGNORE INTO finans_defter(ts, tur, kaynak, sol, usd, not_, ref) VALUES (?,?,?,?,?,?,?)",
                      (float(p["closed_ts"]), "işlem", p.get("handle") or "?", float(p["pnl_sol"] or 0), float(p["pnl_sol"] or 0) * fx,
                       f"{p['symbol']} · {p.get('exit_reason') or ''} · maliyet {float(p['cost_sol'] or 0):.4f} SOL", ref))
            if p.get("fee_paid_sol"):
                self.ar.x("INSERT OR IGNORE INTO finans_defter(ts, tur, kaynak, sol, usd, not_, ref) VALUES (?,?,?,?,?,?,?)",
                          (float(p["closed_ts"]), "ücret", "ağ", -float(p["fee_paid_sol"] or 0), -float(p["fee_paid_sol"] or 0) * fx,
                           f"{p['symbol']} işlem ücreti", f"fee:{p['id']}"))
            son = max(son, float(p["closed_ts"]))
            n += 1
        if rows:
            self.ar.set_meta("finans_defter_pos_ts", son)
        for c in db.cashflows("live" if real else "sim"):
            ref = f"cf:{c.get('id') or c.get('ts')}"
            if self.ar.one("SELECT 1 FROM finans_defter WHERE ref=?", (ref,)):
                continue
            amt = float(c.get("sol") or 0)
            kind = str(c.get("kind") or "")                       # deposit | withdraw | reset (canlı DB cashflows)
            tur = {"deposit": "yatırma", "withdraw": "çekme", "reset": "sıfırlama"}.get(kind, kind or "akış")
            if tur == "çekme" and amt > 0:
                amt = -amt
            self.ar.x("INSERT OR IGNORE INTO finans_defter(ts, tur, kaynak, sol, usd, not_, ref) VALUES (?,?,?,?,?,?,?)",
                      (float(c.get("ts") or 0), tur, "patron", amt, amt * (float(c.get("sol_usd") or 0) or fx), str(c.get("note") or ""), ref))
            n += 1
        return n

    def defter(self, n: int = 30, since: float | None = None) -> list[dict]:
        if since:
            rows = self.ar.q("SELECT ts, tur, kaynak, sol, usd, not_ AS 'not' FROM finans_defter WHERE ts>=? ORDER BY ts DESC LIMIT ?", (since, n))
        else:
            rows = self.ar.q("SELECT ts, tur, kaynak, sol, usd, not_ AS 'not' FROM finans_defter ORDER BY ts DESC LIMIT ?", (n,))
        return [dict(r) for r in rows]

    def trader_pnl(self, gun: float = 7) -> list[dict]:
        rows = self.ar.q("SELECT kaynak handle, COUNT(*) n, SUM(sol>0) win, SUM(sol) sol, SUM(usd) usd FROM finans_defter "
                         "WHERE tur='işlem' AND ts>=? GROUP BY kaynak ORDER BY sol DESC", (time.time() - gun * 86400,))
        return [dict(r) for r in rows]

    def donem_ozeti(self, since: float) -> dict:
        r = self.ar.one("SELECT COALESCE(SUM(CASE WHEN tur='işlem' THEN sol END),0) islem, COALESCE(SUM(CASE WHEN tur='ücret' THEN sol END),0) ucret, "
                        "COALESCE(SUM(CASE WHEN tur='yatırma' THEN sol END),0) yatirma, COALESCE(SUM(CASE WHEN tur IN ('çekme','kumbara') THEN sol END),0) cekme, "
                        "COUNT(CASE WHEN tur='işlem' THEN 1 END) n FROM finans_defter WHERE ts>=?", (since,)) or {}
        return {k: float(r.get(k) or 0) for k in ("islem", "ucret", "yatirma", "cekme", "n")}

    # ---------------------------------------------------------------- tick
    async def tick(self):
        k = await self.core.in_thread(self.hesapla)
        self.kasa = k
        now = time.time()
        if not k.get("ok"):
            self.status, self.mood, self.monitor = "canlı panel kapalı", "r", "off"
            self.not_yaz("panel", "Canlı panel cevap vermiyor; kasa sayılamıyor", onem=2, en_az_sn=1800)
            return
        fx = k.get("sol_usd") or 0
        yeni = await self.core.in_thread(self.defter_yaz, k)
        if yeni:
            self.not_yaz("defter", f"Deftere {yeni} satır işlendi", onem=1)
        self.status = f"kasa {gorsel.money(k['nav'] * fx, '$', False) if fx else f'{k['nav']:.3f} SOL'} · nakit {k['cash']:.3f} SOL"
        gun = float(k.get("today_closed") or 0)
        self.mood = "g" if gun > 0 else ("r" if gun < 0 else "y")
        self.monitor = "green" if k["day_pct"] > 0 else "red" if k["day_pct"] < 0 else "on"
        self.ar.olc_coklu([("kasa.nav", k["nav"], None), ("kasa.cash", k["cash"], None), ("kasa.open_value", k["open_value"], None),
                           ("kasa.open_pnl", k["open_pnl"], None), ("kasa.closed_pnl", k["closed_pnl"], None),
                           ("kasa.dd", k["dd_pct"], None), ("kasa.day", k["day_pct"], None), ("kasa.sol_usd", fx, None),
                           ("kasa.nav_usd", k["nav"] * fx, None)], now)
        if now - self._snap >= float(self.cfg.arsiv.snapshot_min) * 60:
            self._snap = now
            self.ar.kaydet("finans", "kasa", {x: k.get(x) for x in ("nav", "cash", "open_value", "open_cost", "open_pnl", "open_n",
                                                                    "closed_pnl", "closed_n", "profit", "profit_pct", "dd_pct",
                                                                    "day_pct", "week_pct", "invested", "size", "block", "sol_usd",
                                                                    "mode", "paused")}, "snapshot")
        lvl = next((x for x in (30, 20, 15, 10) if k["dd_pct"] >= x), 0)
        if lvl < self._dd_level and k["dd_pct"] > self._dd_level - 3:
            lvl = self._dd_level        # histerezis (16 Ekim): eşiğin 3 puan altına inmeden seviye düşmez (19,9 ↔ 20,6 yağmuru olmasın)
        if lvl != self._dd_level:
            if lvl > self._dd_level:
                self.not_yaz("dusus", f"Zirveden düşüş −%{gorsel.num(k['dd_pct'], 1)}: %{lvl} eşiği aşıldı (tutar {k.get('size') or 0:.3f} SOL)",
                             {"dd": k["dd_pct"], "lvl": lvl}, onem=2 if lvl >= 15 else 1)
                self.mesaj("denetci", "düşüş", f"Zirveden düşüş %{lvl} eşiğini geçti (%{k['dd_pct']:.1f}).")
                self.core.haber("finans", "dusus", f"Zirveden düşüş %{lvl} eşiği aşıldı (−%{k['dd_pct']:.1f})", 2,
                                tg=f"<b>Kasa</b> · zirveden −%{k['dd_pct']:.1f} ({lvl}% eşiği) · işlem tutarı {k.get('size') or 0:.3f} SOL")
            else:
                self.not_yaz("dusus", f"Zirveden düşüş geriledi: %{k['dd_pct']:.1f}", onem=1)
            self._dd_level = lvl
            self.ar.set_meta("kasadar_dd_lvl", lvl)
        if k.get("block") != self._block:
            self.not_yaz("engel", f"Yeni giriş engeli: {k.get('block') or 'yok'}", onem=2 if k.get("block") else 1)
            self.core.haber("finans", "engel", f"Yeni giriş engeli: {k.get('block') or 'kalktı'}", 2,
                            tg=f"<b>Kasa</b> · yeni giriş engeli: {k.get('block') or 'kalktı'}")
            self._block = k.get("block")
            self.ar.set_meta("kasadar_block", k.get("block") or "")
        if k["day_pct"] <= -5:
            self.not_yaz("gun", f"Bugün {gorsel.pct(k['day_pct'])} (gerçekleşen {k['today_closed']:+.4f} SOL, {k['today_n']} işlem)", onem=2,
                         en_az_sn=6 * 3600)
        # 6 saatte bir ruh hali görseli
        if now - self._son_mood_foto >= 6 * 3600 and self.core.tg.enabled:
            self._son_mood_foto = now
            self.ar.set_meta("finans_son_mood_foto", now)
            soz = self.sec[self.mood].sec()
            self.bubble, self.bubble_bitis = soz, now + 30
            cap = (f"<b>Finans · {'keyifli' if self.mood == 'g' else 'gergin' if self.mood == 'r' else 'sakin'}</b> · {soz}\n"
                   f"kasa {gorsel.money(k['nav'] * fx, '$', False)} · bugün {gorsel.money(gun * fx, '$')} ({k['today_n']} işlem) · "
                   f"24 sa {gorsel.money(k['closed_24h'] * fx, '$')} · zirveden −%{k['dd_pct']:.1f}")
            self.core.oda_foto("finans", cap, True, {"finans": soz}, bekle=2.0)
        if self.bubble and now > self.bubble_bitis:
            self.bubble = None
        for m in self.gelen():
            self.not_yaz("mesaj", f"{m['kimden']}: {m['konu']} - {m['metin']}", onem=1)

    def cuzdanlar(self) -> dict:
        return self.core.cuzdanlar()

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        k = self.kasa or {}
        fx = k.get("sol_usd") or 0
        M = lambda v: gorsel.money(float(v or 0) * fx, "$") if fx else f"{float(v or 0):+.4f} SOL"  # noqa: E731
        d = self.donem_ozeti(since)
        first = self.ar.seri("kasa.nav", since)
        nav0 = first[0][1] if first else None
        r["ozet"] = [f"Kasa {gorsel.money(k.get('nav', 0) * fx, '$', False) if fx else '-'} ({k.get('nav', 0):.4f} SOL) · "
                     f"nakit {k.get('cash', 0):.4f} · açık {k.get('open_n', 0)} ({M(k.get('open_pnl'))} gerçekleşmemiş)",
                     f"Defter (dönem): {int(d['n'])} işlem {M(d['islem'])} · ücret {M(d['ucret'])} · yatırma {d['yatirma']:+.4f} SOL · "
                     f"çekme/kumbara {d['cekme']:+.4f} SOL" + (f" · kasa {nav0:.4f} → {k.get('nav', 0):.4f} SOL" if nav0 else ""),
                     f"Zirveden −%{k.get('dd_pct', 0):.1f} · bugün {gorsel.pct(k.get('day_pct', 0))} · hafta {gorsel.pct(k.get('week_pct', 0))}"
                     f" · ücretler {k.get('fees', 0):.4f} SOL"] + r["ozet"]
        tp = self.trader_pnl(7)
        for t in tp[:3]:
            if (t.get("sol") or 0) > 0:
                r["bulgular"].append({"metin": f"{t['handle']}: 7 günde {int(t['n'])} işlem, {M(t['sol'])}", "onem": 1, "veri": t})
        for t in tp[-3:]:
            if (t.get("sol") or 0) < 0 and int(t["n"]) >= 2:
                r["bulgular"].append({"metin": f"{t['handle']}: 7 günde {int(t['n'])} işlem, {M(t['sol'])} (zararda)", "onem": 2, "veri": t})
        if (k.get("dd_pct") or 0) >= 20 and (k.get("closed_24h") or 0) < 0:
            r["oneriler"].append({"baslik": "Kasa: düşüş %20'yi aştı", "metin":
                                  f"Zirveden −%{k['dd_pct']:.1f}, son 24 sa gerçekleşen {M(k['closed_24h'])}. Tutar yarıya inmiş durumda; "
                                  "ara vermek ya da kadroyu daraltmak patronun kararı. (Bilgi; uygulama yok.)", "uygula": {"tur": "bilgi"}})
        return r

    def yorum(self, raporlar: dict) -> list[str]:
        out = []
        l1 = raporlar.get("lab1_mudur") or {}
        for o in l1.get("oneriler") or []:
            if (o.get("uygula") or {}).get("tur") in ("canli_api", "canli_ayar"):
                out.append(f"Lab 1'in '{o['baslik']}' önerisi kasayı etkiler: açık pozisyonlar sürerken kadro değişimi yeni girişleri "
                           "azaltır, mevcutlar kurallarıyla kapanır - uygun.")
                break
        tp = {t["handle"]: t for t in self.trader_pnl(7)}
        for b in (l1.get("bulgular") or [])[:6]:
            m = b.get("metin") or ""
            if m.startswith("ODA · "):
                h = m[6:].split(":")[0]
                if h in tp:
                    t = tp[h]
                    out.append(f"{h}: defterde 7 günde {int(t['n'])} gerçek işlem, {float(t['sol'] or 0):+.4f} SOL - lab puanıyla karşılaştırın.")
        return out[:4]
