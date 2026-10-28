"""DENETÇİ: hatalar, gecikmeler (sinyal → alım, satış), veri kaynaklarının sağlığı, bütçeler; her şeyi toplantı için kaydeder.
Gerçek bir arıza / yavaşlık olunca huysuz bir sözle (100 söz) + kısa teknik açıklamayla Telegram'a bildirir (sesli).
Canlı kayıt dosyasındaki önemli satırlar teknik olarak iletilir (eğlenceden bağımsız)."""
from __future__ import annotations

import html
import time

from ..ajan import Ajan, kural_defteri_olustur
from ..ayar import FOMO_LOG
from ..kaynak import log_tail
from .. import sozler

KURAL = """
Denetim kuralları:
- Her dakika: canlı panel, zincir bağlantısı, yakalama oranı, Helius / Chainstack bütçeleri, Jupiter 429, canlı kayıt hataları,
  Etre ajan hataları, Hyperliquid API, GeckoTerminal 429 (mum arşivi). Sorun = bayrak (30 dk'da bir tekrar), düzelince not.
- Gecikme ölçümleri (24 sa, gerçek işlemler): sinyal gecikmesi (signals.lag: zincirden bize), alım gecikmesi (positions.latency:
  sinyal → zincirde alım), satış gecikmesi (trader sattı → bizim kapanış). Seriler: sys.sinyal_sn, sys.alim_sn, sys.satis_sn.
  Alım / satış MEDYAN (16 Ekim: ortalamayı 3 kademeli satış 96 sn'ye şişirmişti, medyan 2,4 sn). Eşikler: alım > 8 sn ya da
  satış > 20 sn medyan -> "yavaşlık" bayrağı (sessiz: Telegram'a gitmez, 6 saatte bir not).
- Veri kaynakları raporu: her kaynak için durum (iyi / zayıf / yok) ve sayı; toplantıda Lab 1 ve Lab 2 verisinin sağlığı denetlenir
  (kapsama, eksik mum, eski liderlik tablosu, WS kopukluğu).
- Telegram: gerçek arızada huysuz söz + teknik satır (sesli); canlı kayıt önemli satırları teknik (sesli); önemsiz satırlar yok.
"""

ILET_ANAHTAR = ("BAŞARISIZ", "Sahipsiz", "Düşüş kilidi", "MUTABAKAT", "Para yatırıldı", "Para çekildi", "Kumbara",
                "DENEME İŞLEMİ", "Zincir bağlantısı", "Helius", "zarar limiti", "ücreti için SOL", "bakiyesi düşük", "çöktü",
                "GERÇEK ALIM", "GERÇEK SATIŞ", "Alım zincirde", "orphan", "KASA:")
ILET_HARIC = ("kaçırdı", "kaçırdığı", "yakalandı", "KAÇAN SATIŞ")


class Denetci(Ajan):
    ad, unvan, oda, aralik = "denetci", "Denetçi", "denetim", 60.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Denetçi", KURAL)
        self.flags: dict = {}
        self.incidents: list[dict] = []
        self._agent_err: dict = {}
        self._helius_over = 0
        self._seen_log: set = set()
        self.iletilen = 0
        self._log_start = time.strftime("%Y-%m-%d %H:%M:%S")
        self.sec = sozler.Secici(sozler.DENETCI, 40)
        self.olcum: dict = {}
        self.kaynaklar_son: list[dict] = []
        self.bubble_bitis = 0.0

    def _flag(self, key: str, cond: bool, text: str, ok_text: str | None = None, loud: bool = True, tekrar_sn: float = 1800.0):
        """Bayrak: koşul sürerken tekrar_sn'de bir not (varsayılan 30 dk); loud ise Telegram'a sesli uyarı (düzelme de)."""
        now = time.time()
        if cond and (key not in self.flags or now - self.flags[key] > tekrar_sn):
            self.flags[key] = now
            self.incidents = ([{"ts": now, "key": key, "text": text}] + self.incidents)[:50]
            self.not_yaz("uyari", text, {"key": key}, onem=3)
            self.core.haber("denetim", "uyari", text, 3)
            soz = self.sec.sec()
            self.bubble, self.bubble_bitis = soz, now + 30
            if loud:
                self.core.haberci_kuyruk("uyari", f"<b>Denetçi:</b> {html.escape(soz)}\n{html.escape(text)}")
        elif not cond and key in self.flags and now - self.flags[key] > 60:
            self.flags.pop(key)
            if ok_text:
                self.not_yaz("duzeldi", ok_text, onem=1)
                self.core.haber("denetim", "duzeldi", ok_text, 1)
                if loud:
                    self.core.haberci_kuyruk("metin", f"<b>Denetçi</b> · {html.escape(ok_text)}")

    # ---------------------------------------------------------------- ölçümler
    def gecikmeler(self) -> dict:
        db = self.core.db
        since = time.time() - 86400
        out: dict = {"alim_sn": None, "satis_sn": None, "sinyal_sn": None, "alim_n": 0, "satis_n": 0, "sinyal_n": 0,
                     "alim_ort": None, "satis_ort": None}

        def med(xs):
            s = sorted(xs)
            n = len(s)
            return None if not n else (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)

        try:
            from ..kaynak import defter_kosul
            kq, ka = defter_kosul()
            xs = [float(x["latency"]) for x in db.q("SELECT latency FROM positions WHERE book='live' AND " + kq + " AND opened_ts>=? "
                                                     "AND latency IS NOT NULL AND latency<600", tuple(ka) + (since,))]
            if xs:
                out["alim_sn"], out["alim_n"], out["alim_ort"] = med(xs), len(xs), sum(xs) / len(xs)
            r = db.one("SELECT AVG(lag) a, COUNT(*) n FROM signals WHERE ts>=? AND lag IS NOT NULL AND lag>=0 AND lag<600", (since,))
            if r and r.get("n"):
                out["sinyal_sn"], out["sinyal_n"] = float(r["a"] or 0), int(r["n"])
            rows = db.q("SELECT p.closed_ts, (SELECT MAX(s.ts) FROM signals s WHERE s.trader_id=p.trader_id AND s.mint=p.mint AND s.side='sell' "
                        "AND s.ts<=p.closed_ts AND s.ts>=p.closed_ts-900) st FROM positions p WHERE p.book='live' AND p.real=1 AND p.status='closed' "
                        "AND p.closed_ts>=? AND p.exit_reason='trader_sold'", (since,))
            d = [float(x["closed_ts"]) - float(x["st"]) for x in rows if x.get("st")]
            if d:
                out["satis_sn"], out["satis_n"], out["satis_ort"] = med(d), len(d), sum(d) / len(d)
        except Exception as e:  # noqa: BLE001
            out["hata"] = f"{type(e).__name__}"
        return out

    def kaynaklar(self) -> list[dict]:
        p = self.core.panel
        h = p.health() if p.ok else {}
        L = [dict(ad="Canlı motor (panel)", durum="iyi" if p.ok else "YOK", n=p.fails),
             dict(ad="Canlı DB", durum="iyi" if self.core.db.ok() else "YOK", n=0),
             dict(ad="Zincir WebSocket", durum=("iyi" if h.get("connected") else "KOPUK") if h else "?", n=int(h.get("subs") or 0)),
             dict(ad="Yakalama oranı", durum=f"%{(h.get('catch_rate') or 0):.0f}" if h else "?", n=int(h.get("swaps_ws") or 0)),
             dict(ad="Helius RPC", durum=f"{int(h.get('rpc_per_hour') or 0)}/sa" + (" (bütçe üstü)" if float(h.get("rpc_per_hour") or 0) > 700 else ""), n=0),
             dict(ad="Chainstack RPC", durum=f"{int(h.get('rpc2_per_hour') or 0)}/sa", n=0),
             dict(ad="Jupiter fiyat", durum=f"429: {int((p.jup() or {}).get('limited') or 0)}", n=0)]
        try:
            m = self.core.lab1.summary().get("mum") or {}
            L.append(dict(ad="GeckoTerminal mum", durum=f"bu saat {m.get('calls_h', 0)} istek · 429: {m.get('r429', 0)}", n=int(m.get("mints") or 0)))
        except Exception:  # noqa: BLE001
            pass
        hl = getattr(self.core, "hl", None)
        if hl:
            s2 = self.core.lab2.summary()
            L.append(dict(ad="Hyperliquid API", durum=f"{hl.errors} hata · {hl.limited} x 429 · WS {'bağlı' if s2.get('ws') else 'yok'}", n=int(s2.get("universe") or 0)))
        return L

    async def tick(self):
        p = self.core.panel
        now = time.time()
        self._flag("panel", p.fails >= 3, "Canlı sistem cevap vermiyor (panel /api/state 3 kez başarısız). Bot kapalı ya da "
                   "yeniden başlıyor olabilir.", "Canlı sistem yeniden cevap veriyor.")
        h = p.health()
        if p.ok and h:
            ds = h.get("disconnected_since")
            self._flag("ws", bool(ds and now - ds > 120), "Zincir bağlantısı 2 dk'dır yok.", "Zincir bağlantısı düzeldi.")
            cr = h.get("catch_rate")
            self._flag("catch", cr is not None and cr < 90 and (h.get("swaps_ws", 0) + h.get("swaps_audit", 0)) > 200,
                       f"Yakalama oranı %{cr or 0:.0f} (WebSocket kaçırıyor).", loud=False)
            rpc = float(h.get("rpc_per_hour") or 0)
            self._helius_over = self._helius_over + 1 if rpc > 700 else 0
            self._flag("helius", rpc > 900, f"Helius {rpc:.0f} çağrı/sa (ücretsiz plan ~658/sa bütçesinin üstünde).", loud=False)
            self._flag("chainstack", float(h.get("rpc2_per_hour") or 0) > 3500,
                       f"Chainstack {h.get('rpc2_per_hour')} çağrı/sa (aylık 3M tavanına gidiyor).", loud=False)
            self.ar.olc_coklu([("sys.helius_h", rpc, None), ("sys.chainstack_h", float(h.get("rpc2_per_hour") or 0), None),
                               ("sys.catch", float(cr or 0), None), ("sys.connected", 1.0 if h.get("connected") else 0.0, None)], now)
        j = p.jup()
        if j:
            hist = self.__dict__.setdefault("_jh", [])
            hist.append((now, int(j.get("limited") or 0)))
            hist[:] = [x for x in hist if now - x[0] <= 600]
            self._flag("jup", hist[-1][1] - hist[0][1] >= 10, f"Jupiter istek sınırı: 10 dk'da {hist[-1][1] - hist[0][1]} red.", loud=False)
        errs = [x for x in p.logs(("ERROR", "CRITICAL")) if x.get("t", 0) > now - 600]
        last_err = str(errs[-1].get("msg", ""))[:120] if errs else ""
        self._flag("logerr", len(errs) >= 5, f"Canlı kayıtta son 10 dk'da {len(errs)} hata: {last_err}", "Canlı kayıttaki hatalar durdu.")
        if p.ok:
            dbn = self.core.db.one("SELECT COUNT(*) n FROM positions WHERE book='live' AND real=1 AND status='open'")
            pn = len(p.open_positions())
            if dbn and p.kasa().get("real") and abs((dbn["n"] or 0) - pn) > 1:
                self.not_yaz("tutarlilik", f"Panel {pn} açık, DB {dbn['n']} açık gerçek pozisyon", onem=2, en_az_sn=3600)
        for a in self.core.ajanlar.values():
            if a.ad == self.ad:
                continue
            prev = self._agent_err.get(a.ad, 0)
            if a.errors > prev:
                self.not_yaz("ajan", f"{a.unvan} tick hatası ({a.errors}): {a.last_error}", onem=2, en_az_sn=600)
                self.core.haber("denetim", "ajan_hata", f"{a.unvan}: {a.last_error}", 2)
                self._agent_err[a.ad] = a.errors
        hl = getattr(self.core, "hl", None)
        if hl:
            self._flag("hl", hl.limited >= 5 and hl.errors >= 5, f"Hyperliquid API: {hl.errors} hata, {hl.limited} x 429.", loud=False)
        # gecikmeler (5 dk'da bir)
        if now - float(self.olcum.get("ts") or 0) >= 300:
            g = await self.core.in_thread(self.gecikmeler)
            g["ts"] = now
            self.olcum = g
            self.ar.olc_coklu([(k, float(g[k2]), None) for k, k2 in (("sys.alim_sn", "alim_sn"), ("sys.satis_sn", "satis_sn"), ("sys.sinyal_sn", "sinyal_sn")) if g.get(k2) is not None], now)
            self._flag("yavas", (g.get("alim_sn") or 0) > 8 or (g.get("satis_sn") or 0) > 20,
                       f"Yavaşlık: alım {g.get('alim_sn') or 0:.1f} sn, satış {g.get('satis_sn') or 0:.1f} sn (24 sa medyan; "
                       f"ort {g.get('alim_ort') or 0:.1f} / {g.get('satis_ort') or 0:.1f}).", "Gecikmeler normale döndü.", loud=False, tekrar_sn=6 * 3600)
            self.kaynaklar_son = self.kaynaklar()
        # canlı kayıt satırları
        tail = log_tail(FOMO_LOG, 300)
        n_err = sum(1 for ln in tail if " ERROR " in ln)
        self.ar.olc("sys.log_err_300", n_err, None)
        if self.core.tg.enabled:
            for ln in tail:
                if len(ln) < 20 or ln[:19] < self._log_start or (" WARNING " not in ln and " ERROR " not in ln):
                    continue
                if not any(k in ln for k in ILET_ANAHTAR) or any(k in ln for k in ILET_HARIC) or ln in self._seen_log:
                    continue
                self._seen_log.add(ln)
                if len(self._seen_log) > 2000:
                    self._seen_log = set(list(self._seen_log)[-1000:])
                self.iletilen += 1
                msg = ln[20:].split(": ", 1)[-1] if ": " in ln[20:] else ln[20:]
                self.core.haberci_kuyruk("metin_sesli", f"<b>Canlı sistem</b> · {ln[11:16]}\n{html.escape(msg[:300], quote=False)}")
                self.not_yaz("canli_kayit", msg[:200], onem=2)
                self.core.haber("denetim", "canli_kayit", msg[:200], 2)
        if self.bubble and now > self.bubble_bitis:
            self.bubble = None
        g = self.olcum
        self.status = (f"{len(self.flags)} uyarı · alım {g['alim_sn']:.1f} sn" if g.get("alim_sn") is not None else f"{len(self.flags)} uyarı") + \
                      (f" · Helius {h.get('rpc_per_hour', '?')}/sa" if h else "")
        self.mood = "r" if any(k in self.flags for k in ("panel", "ws", "logerr")) else ("y" if self.flags else "g")
        self.monitor = "red" if self.mood == "r" else "on"
        for m in self.gelen():
            self.not_yaz("mesaj", f"{m['kimden']}: {m['konu']} - {m['metin']}", onem=1)

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        inc = [i for i in self.incidents if i["ts"] >= since]
        h = self.core.panel.health()
        g = self.olcum or {}
        r["ozet"] = [f"Dönemde {len(inc)} uyarı · açık {len(self.flags)} · zincir {'bağlı' if h.get('connected') else 'YOK'} · "
                     f"Helius {h.get('rpc_per_hour', '?')}/sa · Chainstack {h.get('rpc2_per_hour', '?')}/sa · yakalama %{(h.get('catch_rate') or 0):.0f}",
                     "Gecikme (24 sa): " + (f"sinyal {g['sinyal_sn']:.1f} sn ({g['sinyal_n']})" if g.get("sinyal_sn") is not None else "sinyal -")
                     + (f" · alım {g['alim_sn']:.1f} sn ({g['alim_n']})" if g.get("alim_sn") is not None else " · alım -")
                     + (f" · satış {g['satis_sn']:.1f} sn ({g['satis_n']})" if g.get("satis_sn") is not None else " · satış -"),
                     "Veri kaynakları: " + " · ".join(f"{k['ad']} {k['durum']}" for k in (self.kaynaklar_son or self.kaynaklar())[:8]),
                     "Ajan hataları: " + (", ".join(f"{a.unvan} {a.errors}" for a in self.core.ajanlar.values() if a.errors) or "yok")]
        for i in inc[:6]:
            r["bulgular"].append({"metin": f"{time.strftime('%H:%M', time.localtime(i['ts']))} {i['text']}", "onem": 2})
        # Lab veri sağlığı denetimi
        try:
            s1 = self.core.lab1.summary()
            mc = s1.get("mum_cover") or {}
            sag = s1.get("saglik") or {}
            zayif = [k for k, v in sag.items() if (v or {}).get("kapsama", 1) < 0.5]
            r["bulgular"].append({"metin": f"Lab 1 veri sağlığı: {s1['n']} karne · replay kapsama " +
                                  (f"%{mc['pct']:.0f}" if mc.get("pct") is not None else "ölçülmedi") +
                                  (f" · zayıf kapsama: {', '.join(zayif[:5])}" if zayif else " · sistem kapsamaları yeterli"), "onem": 2 if zayif else 1})
            s2 = self.core.lab2.summary()
            r["bulgular"].append({"metin": f"Lab 2 veri sağlığı: kadro {s2.get('roster')} · WS {'bağlı' if s2.get('ws') else 'yok'} · "
                                  f"liderlik {(time.time() - float(s2.get('last_lb') or 0)) / 3600:.1f} sa önce · bütçe {s2.get('weight_min')}/dk", "onem": 1})
        except Exception:  # noqa: BLE001
            pass
        if self._helius_over >= 1440:
            pm = int(((self.core.panel.state or {}).get("settings") or {}).get("scout", {}).get("pool_max") or 300)
            r["oneriler"].append({"baslik": "Helius bütçesi aşılıyor: havuz küçültülsün", "metin":
                                  f"24 saattir Helius > 700/sa. scout.pool_max {pm} → {int(pm * 0.7)} (canlı ayar; onay gerekir).",
                                  "uygula": {"tur": "canli_ayar", "patch": {"scout": {"pool_max": int(pm * 0.7)}}}})
        return r

    def yorum(self, raporlar: dict) -> list[str]:
        out = []
        l2 = raporlar.get("lab2_mudur") or {}
        if any("likidasyon" in (b.get("metin") or "").lower() for b in l2.get("bulgular") or []):
            out.append("Lab 2 likidasyonları sim'de; gerçek paraya geçmeden marj stop'u (lab2.stop_margin_pct) ölçülmeli.")
        l1 = raporlar.get("lab1_mudur") or {}
        for b in l1.get("bulgular") or []:
            if "işe yaramıyor" in (b.get("metin") or ""):
                out.append("Lab 1'in işe yaramayan sistemleri için veri kapsaması önce denetlenmeli; az veriyle ters korelasyon yanıltıcı.")
                break
        return out
