"""Etre Ofis çekirdeği: canlı sistemi izler (salt-okunur), ajanları çalıştırır, paneli ve Telegram'ı sunar.

Çalıştırma: python -m etre.app  (normalde calistir.py gözetmeni başlatır). Çıkış kodu 3 = ayar değişti, yeniden başlat.
Panel: http://127.0.0.1:8790
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import os
import re
import sys
import time
from collections import deque
from logging.handlers import RotatingFileHandler

from aiohttp import web

from . import AD, SURUM, gorsel, ofis3, pano, piksel3, qr
from .ajan import UYGULA_TR, toplanti
from .ajanlar import AJANLAR
from .ajanlar.arsiv_odasi import toplanti_dosyasi
from .arsiv import Arsiv
from .ayar import DATA, WEB, Ayar
from .hl import HL
from .kaynak import CanliDB, CanliPanel, label, no_emoji
from .lab1 import Lab1, VERI_SISTEMLERI as VS1
from .lab2 import Lab2, VERI_SISTEMLERI as VS2
from .telegram import COMMANDS, Tg

log = logging.getLogger("app")
LOGBUF: deque = deque(maxlen=400)
# Canlı ayar editörü (Makam / Telegram): yalnız bu bölümler; keys / mode / paused Etre'den hiç gönderilmez (canlı panel).
CANLI_AYAR_BOLUMLERI = ("trade", "copy", "risk", "brain", "scout", "notify")
CANLI_AYAR_YASAK = ("keys", "mode", "paused")
_B58 = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
TG_ONAY_SN = 15 * 60                   # Telegram onay düğmesi bu kadar sn geçerli


class _Buf(logging.Handler):
    def emit(self, record):
        LOGBUF.append({"t": record.created, "lvl": record.levelname, "msg": self.format(record)})


def setup_logging():
    DATA.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = RotatingFileHandler(DATA / "etre.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"))
    root.addHandler(fh)
    b = _Buf()
    b.setFormatter(logging.Formatter("%(name)s: %(message)s"))
    root.addHandler(b)
    for noisy in ("httpx", "aiohttp.access", "websockets", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class Core:
    def __init__(self):
        self.cfg = Ayar()
        self.ar = Arsiv(DATA / "arsiv.db")
        self.db = CanliDB(self.cfg.fomo_db)
        self.panel = CanliPanel(lambda: self.cfg.canli.panel_url, lambda: self.cfg.canli.state_sec)
        self.hl = HL(lambda: self.cfg.lab2.info_url, lambda: self.cfg.lab2.leaderboard_url,
                     lambda: self.cfg.lab2.weight_per_min, lambda: self.cfg.lab2.ws_url)
        self.lab1 = Lab1(self.cfg, self.ar, self.db)
        self.lab2 = Lab2(self.cfg, self.ar, self.hl)
        self.tg = Tg(lambda: self.cfg.telegram_token, lambda: self.cfg.telegram_chat_id, lambda: bool(self.cfg.notify.enabled))
        self.ajanlar = {}
        for cls in AJANLAR:
            a = cls(self)
            self.ajanlar[a.ad] = a
        self.cache: dict = {}                 # "ofis" -> png, "scene" -> dict
        self.cache_ts = 0.0
        self.son_toplanti: dict | None = None
        self.meeting_until = 0.0
        self.started = time.time()
        self.exit_code = 0
        self.stop_event = asyncio.Event()
        self._bg: set = set()
        self._register_tg()
        piksel3.write_atlas(WEB)  # v3 ofis atlası (32 px karo, 32x48 karakter); her açılışta yenilenir

    # ---------------------------------------------------------------- yardımcılar
    async def in_thread(self, fn, *args):
        def work():
            with self.ar.thread_conn():
                return fn(*args)
        return await asyncio.to_thread(work)

    def spawn(self, coro, what: str = ""):
        t = asyncio.create_task(coro)
        self._bg.add(t)

        def done(task):
            self._bg.discard(task)
            if not task.cancelled() and task.exception() is not None:
                log.error("%s hatası", what or "görev", exc_info=task.exception())
        t.add_done_callback(done)
        return t

    def haberci_kuyruk(self, kind: str, veri):
        h = self.ajanlar.get("haber_sef")
        if h:
            h.ekle(kind, veri)

    def haber(self, kaynak: str, tur: str, metin: str, onem: int = 1, tg: str | None = None):
        """Haber günlüğü (haber şefi kaydeder); tg verilirse Telegram'a sesli teknik mesaj."""
        h = self.ajanlar.get("haber_sef")
        if h:
            h.haber(kaynak, tur, metin, onem)
        if tg:
            self.haberci_kuyruk("metin_sesli", tg)

    def oda_foto(self, rid: str, caption: str, silent: bool = True, bubbles: dict | None = None, bekle: float = 0.0):
        """Telegram'a yalnız o odanın görseli (persona sözleri, patron geliş/gidiş, para sayma...)."""
        self.haberci_kuyruk("oda_foto", (rid, caption, silent, bubbles or {}))

    def kasa_ozet(self) -> dict:
        k = dict((self.ajanlar.get("finans").kasa if self.ajanlar.get("finans") else None) or self.panel.kasa() or {})
        fx = float(k.get("sol_usd") or 0)
        M = lambda v, s=True: gorsel.money(float(v or 0) * fx, "$", s) if fx else gorsel.money(float(v or 0), "SOL", s)  # noqa: E731
        return {**k, "nav_txt": M(k.get("nav"), False), "cash_txt": M(k.get("cash"), False), "open_n": int(k.get("open_n") or 0),
                "open_pnl_txt": M(k.get("open_pnl")), "closed_txt": M(k.get("closed_pnl")), "closed24_txt": M(k.get("closed_24h")),
                "closed24_n": int(k.get("closed_24h_n") or 0), "day_txt": gorsel.pct(k.get("day_pct") or 0), "dd_pct": float(k.get("dd_pct") or 0)}

    # ---------------------------------------------------------------- sahne / görseller
    def boards(self) -> dict:
        k = self.ajanlar["finans"].kasa or {}
        fx = k.get("sol_usd") or 0
        s2 = self.lab2.summary()
        s1 = self.lab1.summary()
        env = self.ajanlar["arsivci"].envanter or {}
        tgs = self.tg.stats()
        g = self.ajanlar["gozcu"]
        d = self.ajanlar["denetci"]
        kasa_txt = (f"{gorsel.money(k.get('nav', 0) * fx, '$', False)} · {gorsel.pct(k.get('profit_pct', 0), 0)}" if k.get("ok") else "CANLI PANEL YOK")
        signs = {
            "makam": "MAKAM · " + ("MESAİDE" if ofis3.patron_mesaide() else "MESAİ DIŞI"),
            "sekreter": f"SEKRETERLİK · {len(self.ar.kararlar(500))} KARAR",
            "finans": f"FİNANS · {kasa_txt}",
            "haber": f"HABERLEŞME · TG {tgs['n']} · {'OK' if tgs['enabled'] else 'KAPALI'}",
            "denetim": f"DENETİM · {len(d.flags)} UYARI · HELİUS {int(self.panel.health().get('rpc_per_hour') or 0)}/SA",
            "spot": f"SPOT · {len(g.traders)} ONAYLI · {len(self.panel.open_positions())} AÇIK",
            "lev": f"KALDIRAÇ · {s2['roster']} KADRO · SİM {gorsel.pct(s2['pnl_pct'], 1)}",
            "lab1": f"LAB 1 · {s1['n']} KARNE · ADAY {s1['aday']}",
            "lab2": f"LAB 2 · {s2['roster']} KADRO",
            "arsiv": f"ARŞİV · {env.get('boyut_mb') or 0} MB",
            "koridor": "RESEPSİYON",
        }
        # eski görsel kodu için eski anahtarlar da dursun
        signs.update({"kasa": signs["finans"], "trader": signs["spot"], "haberlesme": signs["haber"]})
        return {"signs": signs}

    def scene(self) -> dict:
        agents = {ad: a.scene_state() for ad, a in self.ajanlar.items()}
        g = self.ajanlar["gozcu"]
        spot = g.scene_traders()
        lev = g.scene_lev()
        for lab, obj in (("lab1", self.lab1), ("lab2", self.lab2)):
            for a in (getattr(obj, "analistler", None) or []):
                agents[f"{lab}_{a['i']}"] = {"state": "work", "dot": a.get("dot"), "label": a["kod"]}
        for i in range(10):
            agents[f"haberci_{i}"] = {"state": "work"}
        agents["finans_1"] = agents["finans_2"] = {"state": "work"}
        k = self.ajanlar["finans"].kasa or {}
        nav_usd = float(k.get("nav") or 0) * float(k.get("sol_usd") or 0)
        cash_level = 0 if nav_usd <= 0 else min(6, 1 + int(nav_usd // 60))
        pt = self.ajanlar["patron"]
        durum = dict(meeting=time.time() < self.meeting_until, patron=pt.mesaide, patron_count=(pt.state == "count"), cash_level=cash_level,
                     mess=int(getattr(self.ajanlar.get("arsivci"), "dagiliklik", 0) or 0), signs=self.boards()["signs"],
                     finans_mood=self.ajanlar["finans"].mood)
        return ofis3.build_scene(agents, spot, lev, durum)

    def son_toplanti_ts(self) -> float:
        try:
            r = self.ar.raporlar(limit=1)
            return float(r[0]["ts"]) if r else time.time() - 86400
        except Exception:  # noqa: BLE001
            return time.time() - 86400

    def cuzdanlar(self) -> dict:
        """Finans departmanı cüzdan görünümü (salt-okunur; kaynak canlı panel durumu)."""
        s = self.panel.state or {}
        w, k = s.get("wallet") or {}, s.get("kasa") or {}
        v = k.get("vault") or {}
        hl = (self.cfg.data.get("keys") or {}).get("hl_wallet") or ""
        return dict(spot_adres=w.get("pubkey") or "", spot_sol=w.get("balance"), spot_hazir=bool(w.get("live_ready")),
                    ana_adres=v.get("address") or "", ana_hazir=bool(v.get("ready")), ana_sol=None,
                    hl_adres=hl, hl_usd=None, withdrawn=k.get("withdrawn"), deposits=k.get("deposits"))

    def _rows_open(self) -> list[dict]:
        now = time.time()
        out = []
        for p in self.panel.open_positions():
            out.append({"sym": p.get("symbol"), "trader": p.get("trader"), "age_s": now - float(p.get("opened") or now),
                        "pct": p.get("pct"), "pnl_sol": p.get("pnl"), "cost_sol": p.get("cost"), "note": no_emoji(p.get("arm"))})
        return out

    def _rows_closed(self, hours: float = 24) -> list[dict]:
        out = []
        for p in self.db.closed_real(time.time() - hours * 3600, None)[:50]:
            pct = (p["pnl_sol"] or 0) / p["cost_sol"] * 100 if p["cost_sol"] else 0
            out.append({"sym": p["symbol"], "trader": p["handle"], "closed": p["closed_ts"], "dur_s": (p["closed_ts"] or 0) - (p["opened_ts"] or 0),
                        "pct": pct, "pnl_sol": p["pnl_sol"], "cost_sol": p["cost_sol"], "reason": label(p["exit_reason"])})
        return out

    def sistem_satirlari(self) -> list:
        h = self.panel.health()
        k = self.ajanlar["finans"].kasa or {}
        d = self.ajanlar["denetci"]
        s2 = self.lab2.summary()
        L = []
        if self.panel.ok:
            L.append((f"canlı sistem · {k.get('mode', '?')}{' · DURDURULDU' if k.get('paused') else ''} · zincir {'bağlı' if h.get('connected') else 'YOK'} · "
                      f"{h.get('subs', 0)} cüzdan · yakalama %{(h.get('catch_rate') or 0):.0f}", gorsel.TXT))
            L.append((f"Helius {int(h.get('rpc_per_hour') or 0)}/sa · Chainstack {int(h.get('rpc2_per_hour') or 0)}/sa · "
                      f"Jupiter 429: {int((self.panel.jup() or {}).get('limited') or 0)}", gorsel.MUTED))
        else:
            L.append(("canlı panel cevap vermiyor: " + str(self.panel.err or ""), gorsel.DOWN))
        L.append((f"Etre: {len(self.ajanlar)} ajan · uyarı {len(d.flags)} · lab2 kadro {s2['roster']} sim {gorsel.money(s2['equity'], '$', False)} · "
                  f"arşiv {(self.ajanlar['arsivci'].envanter or {}).get('boyut_mb') or 0} MB", gorsel.MUTED))
        return L

    def ofis_png(self, tag: str | None = None, caption: str | None = None) -> bytes:
        sc = self.scene()
        k = dict(self.ajanlar["finans"].kasa or {})
        if not k:
            k = self.panel.kasa()
        return gorsel.ofis_png(sc, k, self._rows_open(), self._rows_closed(24), self.sistem_satirlari(),
                               tag or ("GERÇEK PARA" if k.get("real") else "SİMÜLASYON"), caption=caption)

    def oda_png(self, rid: str = "spot", bubbles: dict | None = None) -> bytes:
        """Yalnız bir odanın görseli (2x); balonlar: aktör id -> söz."""
        sc = self.scene()
        return ofis3.room_png(sc, rid, 2, bubbles)

    def sim_seri(self, gun: float = 7) -> list:
        """Lab 2 sim kasa eğrisi (hl_sim_equity), son `gun` gün, en çok ~400 nokta."""
        try:
            rows = self.ar.q("SELECT ts, equity FROM hl_sim_equity WHERE ts>=? ORDER BY ts", (time.time() - gun * 86400,))
        except Exception:  # noqa: BLE001
            return []
        step = max(1, len(rows) // 400)
        return [(float(r["ts"]), float(r["equity"])) for r in rows[::step]]

    def _lab2_paket(self) -> dict:
        s2 = dict(self.lab2.summary())
        s2["_open"] = self.lab2.open_rows()
        s2["_closed"] = self.lab2.closed_rows(6)
        s2["_seri"] = self.sim_seri(7)
        return s2

    def durum_png(self) -> bytes:
        """5 dk DURUM: piksel pano (küçük görsel, büyük yazı); editoryal kart gorsel.durum_png yedekte."""
        k = dict(self.ajanlar["finans"].kasa or {}) or self.panel.kasa()
        s2 = self._lab2_paket()
        return pano.durum_png(k, self._rows_open(), self._rows_closed(24), s2, s2["_open"], s2["_closed"], s2["_seri"])

    def saatlik_png(self) -> bytes:
        k = dict(self.ajanlar["finans"].kasa or {}) or self.panel.kasa()
        return gorsel.saatlik_png(k, self._rows_open(), self._rows_closed(24), self.sistem_satirlari(), self.lab1.adaylar(6),
                                  self._lab2_paket(), self.ajanlar["haber_sef"].son, self.ajanlar["denetci"].olcum)

    def lab1_png(self) -> bytes:
        k = self.lab1.karne_cached()
        s = self.lab1.summary()
        rows = [[r["handle"], r["state"], (f"{r['puan']:.0f}", gorsel.tone(r["puan"] - 50)), r["karar"], str(r["twin"]["n"]),
                 (gorsel.pct((r["twin"]["mean"] or 0) * 100, 0), gorsel.tone(r["twin"]["mean"] or 0)) if r["twin"]["n"] else "—",
                 (gorsel.pct(((r.get("real") or {}).get("mean") or 0) * 100, 0), gorsel.tone((r.get("real") or {}).get("mean") or 0)) if (r.get("real") or {}).get("n") else "—",
                 str(r["own"]["n"]), (gorsel.pct((r["own"]["roi"] or 0) * 100, 0), gorsel.tone(r["own"]["roi"] or 0)) if r["own"]["n"] else "—",
                 (gorsel.pct((r["replay"]["mean"] or 0) * 100, 0) if r.get("replay") and r["replay"].get("n") else "—")] for r in k[:30]]
        cols = [("TRADER", 220, "l"), ("DURUM", 100, "l"), ("PUAN", 70, "r"), ("KARAR", 90, "l"), ("İKİZ N", 70, "r"), ("İKİZ %", 85, "r"),
                ("GERÇEK %", 95, "r"), ("KENDİ N", 85, "r"), ("KENDİ %", 90, "r"), ("REPLAY", 85, "r")]
        v = s.get("validations") or []
        mc = s.get("mum_cover") or {}
        ad = self.lab1.adaylar(8)
        sec = [("lines", "Özet", [f"{s['n']} trader · aday {s['aday']} · izle {s['izle']} · çıkar {s['cikar']} · ikiz kolu {s['twin_arm']} · pencere {s['window_days']:g} gün",
                                  (f"Seçim doğrulama: rho {v[0]['rho']:+.2f} (n {v[0]['n']}) · üst çeyrek {v[0]['top_mean'] * 100:+.1f}% / alt {v[0]['bottom_mean'] * 100:+.1f}%"
                                   if v else "Seçim doğrulama: ilk ölçüm 7 gün sonra")
                                  + (f" · replay kapsama %{mc['pct']:.0f}" if mc.get("pct") is not None else "")]),
               ("lines", "Aday panosu · odada olmayan güçlü adaylar",
                [(f"{x['handle']} · puan {x['puan']:.0f} · {' · '.join(x['why'][:2])}", gorsel.UP) for x in ad] or ["şimdilik yok"]),
               ("table", "Cüzdan karnesi (puana göre)", cols, rows)]
        return gorsel.kart_png("LAB 1 · SOLANA", "Cüzdan karnesi: ikiz (canlı kural, lab) · kendi geçmişi · replay", sec)

    def lab2_png(self) -> bytes:
        s = self.lab2.summary()
        op = self.lab2.open_rows()
        cl = self.lab2.closed_rows(12)
        ro = self.lab2.roster()
        sec = [("lines", "Sim kasa", [f"{gorsel.money(s['equity'], '$', False)} ({gorsel.pct(s['pnl_pct'])}) · nakit {gorsel.money(s['cash'], '$', False)} · "
                                      f"gerçekleşmemiş {gorsel.money(s['upnl'], '$')} · açık {s['n_open']} · zirveden −%{s['dd_pct']:.1f}",
                                      f"kapanan {s['closed_n']} · kârlı %{(s['win'] or 0) * 100:.0f} · ort {gorsel.pct((s['mean_ret'] or 0) * 100)} · "
                                      f"kadro {s['roster']} · bütçe {s['weight_min']}/dk · WS {'bağlı' if s['ws'] else 'yok'}"]),
               ("table", "Açık sim pozisyonlar", [("COIN", 110, "l"), ("YÖN", 80, "l"), ("TRADER", 220, "l"), ("GİRİŞ", 130, "r"), ("MARK", 130, "r"),
                                                  ("KALD", 70, "r"), ("MARJ $", 120, "r"), ("K/Z $", 130, "r"), ("%", 90, "r")],
                [[p["coin"], p["side"], p["name"], f"{p['entry']:g}", f"{p['mark']:g}", f"{p['lev']:g}x", gorsel.money(p["margin"], "$", False),
                  (gorsel.money(p["pnl"], "$"), gorsel.tone(p["pnl"])), (gorsel.pct(p["pct"], 1), gorsel.tone(p["pnl"]))] for p in op]),
               ("table", "Son kapananlar", [("COIN", 110, "l"), ("YÖN", 80, "l"), ("TRADER", 220, "l"), ("NEDEN", 200, "l"), ("ÜCRET", 110, "r"),
                                            ("FUNDING", 120, "r"), ("K/Z $", 130, "r"), ("%", 90, "r")],
                [[p["coin"], p["side"], p["name"], p.get("reason") or "", gorsel.money(p.get("fees") or 0, "$", False),
                  gorsel.money(p.get("funding") or 0, "$"), (gorsel.money(p["pnl"], "$"), gorsel.tone(p["pnl"])), (gorsel.pct(p["pct"], 1), gorsel.tone(p["pnl"]))] for p in cl]),
               ("table", "Kadro", [("TRADER", 260, "l"), ("HESAP $", 150, "r"), ("HAFTA", 110, "r"), ("AY", 110, "r"), ("DOLUM 7G", 110, "r"),
                                   ("DÜŞÜŞ", 100, "r"), ("SKOR", 90, "r")],
                [[(t.get("name") or t["addr"][:10] + "…"), gorsel.money(t.get("acct") or 0, "$", False), gorsel.pct((t.get("week_roi") or 0) * 100, 0),
                  gorsel.pct((t.get("month_roi") or 0) * 100, 0), str(t.get("fills_7d") or 0), f"−{(t.get('dd_month') or 0) * 100:.0f}%",
                  f"{(t.get('score') or 0):.2f}"] for t in ro[:20]])]
        return gorsel.kart_png("LAB 2 · HYPERLIQUID", "Kaldıraçlı kopya laboratuvarı (SİM, gerçek emir yok)", sec)

    def toplanti_png(self, t: dict) -> bytes:
        sec = []
        for ad, r in (t.get("raporlar") or {}).items():
            lines = list(r.get("ozet") or []) + [f"• {b['metin']}" for b in (r.get("bulgular") or [])[:6]]
            sec.append(("lines", r.get("unvan", ad), lines))
        y = t.get("yorumlar") or {}
        if y:
            sec.append(("lines", "Karşılıklı yorumlar", [f"{self.ajanlar[a].unvan}: {x}" for a, xs in y.items() for x in xs]))
        bk = self.ar.oneriler("bekliyor")
        sec.append(("lines", f"Öneriler · {len(bk)} onay bekliyor",
                    [(f"#{o['id']} {o['baslik']} · {UYGULA_TR.get((o.get('uygula') or {}).get('tur'), '?')}", gorsel.GOLD if (o.get('uygula') or {}).get('tur', '').startswith('canli') else gorsel.TXT)
                     for o in bk[:12]] or ["öneri yok"]))
        return gorsel.kart_png("AKŞAM TOPLANTISI", time.strftime("%d.%m.%Y %H:%M"), sec)

    async def render_cache(self, force: bool = False):
        if not force and time.time() - self.cache_ts < 30:
            return
        try:
            sc = self.scene()
            self.cache["scene"] = sc
            self.cache["ofis"] = await self.in_thread(self.ofis_png)
            self.cache["durum"] = await self.in_thread(self.durum_png)
            self.cache_ts = time.time()
        except Exception:  # noqa: BLE001
            log.exception("görsel önbelleği")

    # ---------------------------------------------------------------- öneriler
    async def oneri_uygula(self, oid: int, karar: str, kim: str = "panel") -> str:
        o = self.ar.oneri(oid)
        if not o:
            return f"#{oid} yok"
        if o["durum"] != "bekliyor":
            return f"#{oid} zaten {o['durum']}"
        if karar != "onaylandi":
            self.ar.oneri_karar(oid, "reddedildi", f"{kim} reddetti")
            return f"#{oid} reddedildi"
        u = o.get("uygula") or {}
        tur = u.get("tur") or "bilgi"
        sonuc = ""
        try:
            if tur == "bilgi":
                sonuc = "bilgi notu, uygulama yok"
            elif tur == "etre_ayar":
                self.cfg.update(u.get("patch") or {})
                sonuc = f"Etre ayarı güncellendi: {json.dumps(u.get('patch'), ensure_ascii=False)}"
            elif tur == "lab2_kadro":
                addr = u.get("addr")
                self.ar.x("UPDATE hl_traders SET state=?, reason=? WHERE addr=?", (u.get("state") or "izleniyor", f"müdür kararı #{oid}", addr))
                sonuc = f"Lab 2 kadrosu: {addr[:10]}… → {u.get('state')}"
            elif tur == "canli_ayar":
                sonuc = await self.canli_istek("POST", "/api/settings", u.get("patch") or {})
            elif tur == "canli_api":
                sonuc = await self.canli_istek(u.get("method") or "POST", u.get("path") or "", u.get("body") or {})
            else:
                sonuc = f"bilinmeyen tür {tur}"
            self.ar.oneri_karar(oid, "onaylandi", f"{kim} onayladı", sonuc, u)
            for a in self.ajanlar.values():
                if a.ad == o["ajan"]:
                    a.kural_ekle(f"Müdür onayladı: {o['baslik']} → {sonuc}")
            return f"#{oid} onaylandı · {sonuc}"
        except Exception as e:  # noqa: BLE001
            self.ar.oneri_karar(oid, "hata", f"{kim} onayladı, uygulanamadı", f"{type(e).__name__}: {e}", u)
            return f"#{oid} uygulanamadı: {type(e).__name__}: {str(e)[:120]}"

    CUZDAN_IZINLI = ("/api/vault/withdraw", "/api/vault/address")

    async def canli_istek(self, method: str, path: str, body: dict, izin_cuzdan: bool = False) -> str:
        """CANLI SİSTEME tek, kayıtlı istek (yalnız patron onayı / doğrudan komutuyla). Canlı panelin kendi API'si ve kuralları geçerli.
        Cüzdan yolları kapalıdır; yalnız Finans Departmanı'ndaki patron işlemi (ana cüzdana çekim / kumbara adresi) izinlidir."""
        if not path.startswith("/api/") or path.startswith(("/api/wallet", "/api/kasa", "/api/orphans")):
            raise ValueError("bu yol Etre'den çağrılamaz (cüzdan işlemleri yalnız canlı panelden)")
        if path.startswith("/api/vault") and not (izin_cuzdan and path in self.CUZDAN_IZINLI):
            raise ValueError("kumbara işlemleri yalnız Finans Departmanı'ndan, patronun eliyle")
        url = self.cfg.canli.panel_url.rstrip("/") + path
        self.ar.kaydet("mudur", "canli_istek", {"method": method, "path": path, "body": body}, path)
        r = await self.panel.client.request(method, url, json=body, headers={"Content-Type": "application/json"})
        txt = r.text[:300]
        log.warning("CANLI SİSTEME İSTEK %s %s %s -> %s %s", method, path, json.dumps(body, ensure_ascii=False)[:200], r.status_code, txt)
        return f"canlı sistem {r.status_code}: {txt}"

    async def toplanti_yap(self, tetik: str = "elle") -> dict:
        self.meeting_until = time.time() + 240          # yöneticiler makamdaki masaya gider (sahne)
        t = await toplanti(self, tetik)
        try:
            t["dosya"] = await self.in_thread(toplanti_dosyasi, t)
            a = self.ajanlar.get("arsivci")
            if a:
                await self.in_thread(a.temizle_ve_beyin, t)
            self.haber("makam", "toplanti", f"Toplantı yapıldı ({tetik}): {len(t.get('oneri_ids') or [])} yeni öneri", 2)
        except Exception:  # noqa: BLE001
            log.exception("toplantı sonrası")
        self.haberci_kuyruk("toplanti", t)
        return t

    # ---------------------------------------------------------------- canlı sistem kontrol komutları (kullanıcının kendi emri)
    async def canli_komut(self, kind: str, kim: str = "telegram") -> str:
        """/dur, /devam, /arastir: kullanıcının doğrudan emri (öneri değil) -> canlı panelin kendi API'si; kayıt tutulur."""
        if not self.panel.ok:
            return "Canlı sistem cevap vermiyor; komut iletilemedi."
        try:
            if kind == "dur":
                r = await self.canli_istek("POST", "/api/settings", {"paused": True})
                msg = "<b>Durduruldu</b>\nCanlı sistemde yeni giriş yapılmayacak; açık pozisyonlar yönetilmeye devam ediyor. Açmak için /devam"
            elif kind == "devam":
                r = await self.canli_istek("POST", "/api/risk/resume", {})
                msg = "<b>Devam ediliyor</b>\nCanlı sistemde yeni girişler açık (düşüş kilidi varsa kaldırıldı)."
            elif kind == "arastir":
                r = await self.canli_istek("POST", "/api/scout/run", {})
                msg = "<b>Havuz araştırması başladı</b>\nCanlı sistemin kadro yöneticisi çalışıyor; sonuç birkaç dakikada oda olaylarında görünür."
            else:
                return "bilinmeyen komut"
            self.ar.kaydet("mudur", "canli_komut", {"kind": kind, "kim": kim, "sonuc": r}, kind)
            await self.panel.fetch()
            return msg if " 200" in r else f"{msg}\n(canlı sistem: {html.escape(r)})"
        except Exception as e:  # noqa: BLE001
            return f"Komut iletilemedi: {type(e).__name__}: {html.escape(str(e)[:120])}"

    # ---------------------------------------------------------------- canlı ayarlar / trader / cüzdan (Makam + Telegram)
    def canli_ayarlar(self) -> dict:
        """Canlı panelin /api/state 'settings' içinden düzenlenebilir bölümler ve şu anki değerleri (salt-okunur)."""
        st = (self.panel.state or {}).get("settings") or {}
        return {b: dict(st.get(b) or {}) for b in CANLI_AYAR_BOLUMLERI}

    @staticmethod
    def _deger_cevir(eski, yeni):
        """Girilen değeri mevcut değerin türüne çevirir (açık/kapalı, tam sayı, ondalık, liste (JSON), metin)."""
        if isinstance(yeni, str):
            t = yeni.strip()
            if isinstance(eski, bool):
                if t.lower() in ("1", "true", "evet", "açık", "acik", "on", "yes"):
                    return True
                if t.lower() in ("0", "false", "hayır", "hayir", "kapalı", "kapali", "off", "no"):
                    return False
                raise ValueError(f"'{t}' açık/kapalı değil")
            if isinstance(eski, (int, float)):
                f = float(t.replace(",", "."))
                return int(f) if isinstance(eski, int) and f == int(f) else f
            if isinstance(eski, list):
                v = json.loads(t)
                if not isinstance(v, list):
                    raise ValueError("liste bekleniyor (JSON, ör. [[2, 0.5]])")
                return v
            return t
        if isinstance(eski, bool) or isinstance(yeni, bool):
            if isinstance(eski, bool) and isinstance(yeni, bool):
                return yeni
            raise ValueError("açık/kapalı bekleniyor")
        if isinstance(eski, (int, float)) and isinstance(yeni, (int, float)):
            return int(yeni) if isinstance(eski, int) and float(yeni) == int(yeni) else yeni
        if isinstance(eski, list) and isinstance(yeni, list):
            return yeni
        if isinstance(eski, str) and isinstance(yeni, (str, int, float)):
            return str(yeni)
        if eski is None:
            return yeni
        raise ValueError("tür uyuşmuyor")

    def canli_ayar_hazirla(self, patch: dict) -> dict:
        """Yamayı doğrular, canlı panelin derin birleştirme biçimine getirir: {bölüm: {anahtar: değer}}.
        keys / mode / paused, bilinmeyen bölüm ya da anahtar ve tür uyuşmazlığı ValueError; hiçbir şey gönderilmez."""
        if not isinstance(patch, dict) or not patch:
            raise ValueError("yama boş")
        for b in patch:
            if b in CANLI_AYAR_YASAK:
                raise ValueError(f"'{b}' Etre'den değiştirilemez (yalnız canlı panelden: http://127.0.0.1:8765)")
            if b not in CANLI_AYAR_BOLUMLERI:
                raise ValueError(f"bilinmeyen bölüm: {b} (bölümler: {', '.join(CANLI_AYAR_BOLUMLERI)})")
        cur = self.canli_ayarlar()
        if not self.panel.ok or not any(cur.values()):
            raise ValueError("canlı panel cevap vermiyor; ayarlar okunamadı")
        out: dict = {}
        for b, d in patch.items():
            if not isinstance(d, dict) or not d:
                raise ValueError(f"{b}: {{anahtar: değer}} bekleniyor")
            for k, v in d.items():
                if k not in cur[b]:
                    raise ValueError(f"bilinmeyen anahtar: {b}.{k}")
                try:
                    nv = self._deger_cevir(cur[b][k], v)
                except (ValueError, TypeError) as e:
                    raise ValueError(f"{b}.{k}: {e}") from None
                if b == "notify" and k == "enabled" and nv and self.cfg.takeover:
                    raise ValueError("devir açıkken canlı sistemde bildirim açılamaz (aynı bot iki programda dinlenemez: 409); "
                                     "önce etre/settings.json keys.telegram_takeover=false")
                out.setdefault(b, {})[k] = nv
        return out

    def ayar_ozeti(self, patch: dict) -> str:
        cur = self.canli_ayarlar()
        return " · ".join(f"{b}.{k}: {json.dumps(cur.get(b, {}).get(k), ensure_ascii=False)} → {json.dumps(v, ensure_ascii=False)}"
                          for b, d in patch.items() for k, v in d.items())

    async def canli_ayar_uygula(self, patch: dict, kim: str = "panel") -> str:
        """Canlı ayar değişikliği: doğrula -> canlı panel POST /api/settings (kayıtlı) -> karar defteri. Dönüş: düz metin."""
        p = self.canli_ayar_hazirla(patch)
        ozet = self.ayar_ozeti(p)
        r = await self.canli_istek("POST", "/api/settings", p)
        self.ar.karar_ekle("canlı ayar", r[:160], {"baslik": ozet, "patch": p, "kim": kim})
        await self.panel.fetch()
        return f"{ozet} · " + (r.split(":", 1)[0] if " 200" in r else r)

    async def canli_trader_ekle(self, handle: str | None, wallet: str | None, kim: str = "panel") -> str:
        """Canlı havuza trader: POST /api/traders {handle, wallet, source: manual} (manual = elle ekleme koruma süresi)."""
        handle = (handle or "").strip().lstrip("@")
        wallet = (wallet or "").strip()
        if not _B58.match(wallet):
            raise ValueError("Solana cüzdan adresi geçersiz (base58, 32-44 karakter)")
        if re.search(r"\s", handle) or len(handle) > 40:
            raise ValueError("handle geçersiz (boşluksuz, en çok 40 karakter)")
        body = {"handle": handle, "wallet": wallet, "source": "manual"}
        r = await self.canli_istek("POST", "/api/traders", body)
        ad = handle or wallet[:6] + "…"
        self.ar.karar_ekle("trader ekle", r[:160], {"baslik": f"{ad} canlı havuza eklendi", "body": body, "kim": kim})
        return f"{ad} havuza eklendi · " + (r.split(":", 1)[0] if " 200" in r else r)

    async def canli_trader_cikar(self, tid: int, kim: str = "panel") -> str:
        """Canlı havuzdan çıkar: POST /api/traders/{id} {action: remove} (geri alınabilir; geçmiş silinmez)."""
        tid = int(tid)
        t = self.db.one("SELECT id, handle, wallet, active FROM traders WHERE id=?", (tid,))
        if not t:
            raise ValueError(f"trader #{tid} canlı veritabanında yok")
        if not t["active"]:
            raise ValueError(f"{t['handle']} zaten takipte değil")
        r = await self.canli_istek("POST", f"/api/traders/{tid}", {"action": "remove"})
        self.ar.karar_ekle("trader çıkar", r[:160], {"baslik": f"{t['handle']} canlı havuzdan çıkarıldı", "id": tid, "kim": kim})
        return f"{t['handle']} takipten çıkarıldı · " + (r.split(":", 1)[0] if " 200" in r else r)

    def cuzdan_ozeti(self) -> dict:
        """Salt-okunur cüzdan özeti (canlı panel /api/state): açık adres, bakiye, hazırlık, kumbara adresi. Özel işlem yok."""
        s = self.panel.state or {}
        w, sm, v = s.get("wallet") or {}, s.get("summary") or {}, (s.get("kasa") or {}).get("vault") or {}
        pub = str(w.get("pubkey") or "")
        return {"ok": self.panel.ok, "exists": bool(w.get("exists")), "pubkey": pub, "balance": w.get("balance"),
                "sol_usd": sm.get("sol_usd"), "mode": sm.get("mode"), "live_ready": bool(w.get("live_ready")),
                "backup_ok": bool(w.get("backup_ok")), "vault_address": str(v.get("address") or ""), "vault_ready": bool(v.get("ready")),
                "explorer": f"https://solscan.io/account/{pub}" if pub else "", "uri": f"solana:{pub}" if pub else "",
                "qr": "/api/canli/cuzdan/qr.png" if pub else ""}

    # ---------------------------------------------------------------- Telegram onay akışı (/ayar, /ekle -> düğme -> canlı istek)
    def _tg_beklet(self, tur: str, veri: dict, ozet: str) -> int:
        now = time.time()
        for k in [k for k, v in self.tg_bekleyen.items() if now - v["ts"] > TG_ONAY_SN]:
            self.tg_bekleyen.pop(k, None)
        self._tg_seq += 1
        self.tg_bekleyen[self._tg_seq] = {"tur": tur, "veri": veri, "ozet": ozet, "ts": now}
        return self._tg_seq

    async def tg_ayar(self, args: str):
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        parts = args.split(maxsplit=1)
        cur = self.canli_ayarlar()
        if not parts:
            return ("<b>Canlı ayarlar</b> · bölümler: " + ", ".join(CANLI_AYAR_BOLUMLERI) + "\n/ayar copy — bölümün anahtarları"
                    "\n/ayar copy.stop_pct 40 — değiştir (onay düğmesiyle)\nkeys / mode / paused yalnız canlı panelden.")
        yol = parts[0].strip()
        bolum, _, anahtar = yol.partition(".")
        if bolum not in CANLI_AYAR_BOLUMLERI:
            return f"Bilinmeyen bölüm: {esc(bolum)}. Bölümler: " + ", ".join(CANLI_AYAR_BOLUMLERI)
        if not cur.get(bolum):
            return "Canlı panel cevap vermiyor; ayarlar okunamadı."
        if not anahtar:
            L = [f"<b>{bolum}</b> · {len(cur[bolum])} anahtar"] + [f"{esc(k)} = <code>{esc(json.dumps(v, ensure_ascii=False))}</code>"
                                                                     for k, v in cur[bolum].items()]
            return "\n".join(L)[:4000]
        if anahtar not in cur[bolum]:
            return f"Bilinmeyen anahtar: {esc(yol)}"
        if len(parts) < 2:
            return f"{esc(yol)} = <code>{esc(json.dumps(cur[bolum][anahtar], ensure_ascii=False))}</code>\nDeğiştirmek: /ayar {esc(yol)} değer"
        try:
            p = self.canli_ayar_hazirla({bolum: {anahtar: parts[1].strip()}})
        except ValueError as e:
            return f"Uygulanamaz: {esc(e)}"
        ozet = self.ayar_ozeti(p)
        oid = self._tg_beklet("ayar", {"patch": p}, ozet)
        return (f"<b>Canlı ayar</b>\n{esc(ozet)}\nCanlı sisteme gönderilsin mi? ({TG_ONAY_SN // 60} dk geçerli)", None,
                [[("Onayla", f"tgonay:{oid}"), ("Vazgeç", f"tgred:{oid}")]])

    async def tg_ekle(self, args: str):
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        parts = args.split()
        if not parts:
            return "Kullanım: /ekle handle cüzdan (ya da yalnız cüzdan). Trader canlı havuza eklenir; onay düğmesiyle."
        handle, wallet = (parts[0], parts[1]) if len(parts) >= 2 else ("", parts[0])
        handle = handle.lstrip("@")
        if not _B58.match(wallet):
            return "Cüzdan adresi geçersiz (Solana base58, 32-44 karakter)."
        t = self.db.one("SELECT handle, active FROM traders WHERE wallet=?", (wallet,))
        if t and t["active"]:
            return f"Bu cüzdan zaten takipte: {esc(t['handle'])}"
        ozet = f"{handle or wallet[:6] + '…'} ({wallet[:4]}…{wallet[-4:]}) canlı havuza eklenecek"
        oid = self._tg_beklet("ekle", {"handle": handle, "wallet": wallet}, ozet)
        return (f"<b>Trader ekle</b>\n{esc(ozet)}\nCanlı sisteme gönderilsin mi?", None,
                [[("Onayla", f"tgonay:{oid}"), ("Vazgeç", f"tgred:{oid}")]])

    async def tg_onay(self, arg: str) -> str:
        try:
            b = self.tg_bekleyen.pop(int(arg))
        except (ValueError, KeyError):
            return "Bu onay artık geçerli değil (süresi doldu ya da uygulandı)."
        if time.time() - b["ts"] > TG_ONAY_SN:
            return "Süresi doldu; komutu yeniden verin."
        try:
            if b["tur"] == "ayar":
                return await self.canli_ayar_uygula(b["veri"]["patch"], "telegram")
            if b["tur"] == "ekle":
                return await self.canli_trader_ekle(b["veri"]["handle"], b["veri"]["wallet"], "telegram")
            return "bilinmeyen işlem"
        except Exception as e:  # noqa: BLE001
            return f"Uygulanamadı: {type(e).__name__}: {str(e)[:160]}"

    async def tg_red(self, arg: str) -> str:
        try:
            b = self.tg_bekleyen.pop(int(arg))
        except (ValueError, KeyError):
            return "Zaten kapalı."
        return f"Vazgeçildi: {b['ozet']}"

    def rapor_metni(self) -> str:
        """/rapor: metin rapor (görsel istemeyenler / hızlı bakış)."""
        k = self.ajanlar["finans"].kasa or self.panel.kasa()
        fx = k.get("sol_usd") or 0
        M = lambda v, s=True: gorsel.money(float(v or 0) * fx, "$", s) if fx else gorsel.money(float(v or 0), "SOL", s)  # noqa: E731
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        L = [f"<b>Rapor</b> · {time.strftime('%d.%m.%Y %H:%M')} · {'gerçek para' if k.get('real') else 'simülasyon'}"
             + (" · <b>durduruldu</b>" if k.get("paused") else "")]
        if k.get("ok"):
            L += ["", f"<b>Kasa</b> {M(k.get('nav'), False)} ({gorsel.num(k.get('nav') or 0, 4)} SOL) · {gorsel.pct(k.get('profit_pct') or 0)} başlangıçtan",
                  f"Nakit {M(k.get('cash'), False)} · açık {k.get('open_n', 0)} ({M(k.get('open_value'), False)}, gerçekleşmemiş {M(k.get('open_pnl'))})",
                  f"Gerçekleşen {M(k.get('closed_pnl'))} ({k.get('closed_n', 0)} kapalı) · son 24 sa {M(k.get('closed_24h'))} ({k.get('closed_24h_n', 0)} işlem)",
                  f"Bugün {gorsel.pct(k.get('day_pct') or 0)} · hafta {gorsel.pct(k.get('week_pct') or 0)} · zirveden −%{gorsel.num(k.get('dd_pct') or 0, 1)}"
                  + (f" · engel: {esc(k.get('block'))}" if k.get("block") else "")]
        else:
            L += ["", "<b>Kasa</b>: canlı panel cevap vermiyor"]
        g = self.ajanlar["gozcu"]
        L += ["", f"<b>Trader odası</b> · {len(g.traders)} onaylı · {len(self.panel.open_positions())} açık pozisyon"]
        L += [f"{esc(t['handle'])} {gorsel.pct(t['pnl_pct'], 0) if t.get('pnl_pct') is not None else '-'} ({t.get('n') or 0})" for t in g.traders[:10]]
        s1, s2 = self.lab1.summary(), self.lab2.summary()
        ad = self.lab1.adaylar(5)
        L += ["", f"<b>Lab 1</b> · {s1['n']} karne · aday {s1['aday']} · izle {s1['izle']} · çıkar {s1['cikar']}"
              + (" · adaylar: " + ", ".join(f"{esc(x['handle'])} ({x['puan']:.0f})" for x in ad) if ad else ""),
              f"<b>Lab 2</b> (SİM) · {gorsel.money(s2['equity'], '$', False)} ({gorsel.pct(s2['pnl_pct'])}) · açık {s2['n_open']} · kadro {s2['roster']}"]
        L += [""] + [esc(x[0] if isinstance(x, tuple) else x) for x in self.sistem_satirlari()]
        bk = self.ar.oneriler("bekliyor")
        if bk:
            L += ["", f"<b>{len(bk)} öneri onay bekliyor</b> · /oneriler"]
        return "\n".join(L)

    def kadro_metni(self) -> str:
        g = self.ajanlar["gozcu"]
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        pool = ((self.panel.state or {}).get("summary") or {}).get("pool_n")
        L = [f"<b>Trader odası</b> · {len(g.traders)} onaylı · gerçek para yalnız bunların yeni alımlarına"
             + (f" · havuz {pool} trader" if pool else "")]
        for t in g.traders:
            L.append(f"{esc(t['handle'])} · lab {gorsel.pct(t['pnl_pct'], 0) if t.get('pnl_pct') is not None else '-'} "
                     f"({t.get('n') or 0} sonuç) · {gorsel.dur(time.time() - float(t.get('since') or time.time()))} odada")
        if not g.traders:
            L.append("Oda boş: canlı sistemin kopya kuralını geçen trader yok.")
        ev = self.ar.oda_olaylari("trader", time.time() - 86400, 10)
        if ev:
            L += ["", "<b>Son 24 sa</b>"] + [f"{'+' if e['olay'] == 'girdi' else '−'} {esc(e['kim'])} {esc(e['olay'])}" for e in ev]
        ad = self.lab1.adaylar(5)
        if ad:
            L += ["", "<b>Lab 1 adayları</b> (odada değil): " + ", ".join(f"{esc(x['handle'])} ({x['puan']:.0f})" for x in ad)]
        return "\n".join(L)

    # ---------------------------------------------------------------- Telegram
    def _register_tg(self):
        tg = self.tg
        self.tg_bekleyen: dict = {}       # Telegram onay bekleyen /ayar, /ekle istekleri (id -> {tur, veri, ozet, ts})
        self._tg_seq = 0

        async def durum(args):
            png = self.cache.get("durum")
            if not png:
                await self.render_cache(force=True)
                png = self.cache.get("durum")
            k = self.kasa_ozet()
            return (f"kasa {k['nav_txt']} · nakit {k['cash_txt']} · açık {k['open_n']} ({k['open_pnl_txt']}) · bugün {k['day_txt']}", png)

        async def ofis_cmd(args):
            png = self.cache.get("ofis")
            if not png:
                await self.render_cache(force=True)
                png = self.cache.get("ofis")
            return ("", png)

        async def oda(args):
            rid = "lev" if "lev" in (args or "").lower() or "kald" in (args or "").lower() else "spot"
            g = self.ajanlar["gozcu"]
            cap = (f"{len(g.traders)} onaylı spot trader · {len(self.panel.open_positions())} açık" if rid == "spot"
                   else f"{len(g.lev)} kaldıraç trader'ı (Lab 2 sim kadrosu)")
            return (cap, await self.in_thread(self.oda_png, rid, None))

        async def patron_cmd(args):
            pt = self.ajanlar["patron"]
            k = self.kasa_ozet()
            L = [f"<b>Makam</b> · patron {'mesaide' if pt.mesaide else 'mesai dışı'} · bugün {pt.sayim_n} kez para saydı",
                 f"kasa {k['nav_txt']} · bugün {k['day_txt']} · açık {k['open_n']} · {pt.bekleyen} öneri bekliyor"]
            for s in pt.sozler[-5:][::-1]:
                L.append(f"{time.strftime('%H:%M', time.localtime(s['ts']))} «{html.escape(s['metin'])}»")
            return ("\n".join(L), await self.in_thread(self.oda_png, "makam", {"patron": pt.son_soz} if pt.son_soz else None))

        async def finans_cmd(args):
            f = self.ajanlar["finans"]
            k = self.kasa_ozet()
            cz = self.cuzdanlar()
            M = lambda v: gorsel.money(float(v or 0) * float(k.get("sol_usd") or 0), "$") if k.get("sol_usd") else f"{float(v or 0):+.4f} SOL"  # noqa: E731
            L = [f"<b>Finans Departmanı</b> · {'keyifli' if f.mood == 'g' else 'gergin' if f.mood == 'r' else 'sakin'}",
                 f"kasa {k['nav_txt']} · nakit {k['cash_txt']} · açık {k['open_n']} ({k['open_pnl_txt']}) · gerçekleşen {k['closed_txt']}",
                 f"bugün {k['day_txt']} · 24 sa {k['closed24_txt']} ({k['closed24_n']} işlem) · zirveden −%{k['dd_pct']:.1f}", "",
                 f"<b>Cüzdanlar</b> · alım-satım {html.escape((cz.get('spot_adres') or '')[:8])}… {float(cz.get('spot_sol') or 0):.4f} SOL · "
                 f"ana para {html.escape((cz.get('ana_adres') or 'ayarlanmadı')[:8])}{'…' if cz.get('ana_adres') else ''} · kaldıraç {'tanımlı' if cz.get('hl_adres') else 'ileride'}", "",
                 "<b>Trader kâr/zarar · 7 gün</b>"]
            for t in f.trader_pnl(7)[:8]:
                L.append(f"{html.escape(str(t['handle']))} · {int(t['n'])} işlem · {M(t['sol'])}")
            L += ["", "<b>Defter · son</b>"]
            for d in f.defter(6):
                L.append(f"{time.strftime('%d.%m %H:%M', time.localtime(d['ts']))} {d['tur']} {html.escape(str(d.get('kaynak') or ''))} {M(d['sol'])}")
            return "\n".join(L)

        async def denetim_cmd(args):
            d = self.ajanlar["denetci"]
            g = d.olcum or {}
            L = [f"<b>Denetim</b> · {len(d.flags)} açık uyarı · {d.iletilen} kayıt satırı iletildi",
                 "gecikme (24 sa): " + (f"sinyal {g['sinyal_sn']:.1f} sn" if g.get("sinyal_sn") is not None else "sinyal -")
                 + (f" · alım {g['alim_sn']:.1f} sn ({g['alim_n']})" if g.get("alim_sn") is not None else " · alım -")
                 + (f" · satış {g['satis_sn']:.1f} sn ({g['satis_n']})" if g.get("satis_sn") is not None else " · satış -")]
            for k2 in (d.kaynaklar_son or d.kaynaklar()):
                L.append(f"· {html.escape(k2['ad'])}: {html.escape(str(k2['durum']))}")
            for key, ts in list(d.flags.items())[:6]:
                L.append(f"⚠ {html.escape(key)} ({time.strftime('%H:%M', time.localtime(ts))})")
            return "\n".join(L)

        async def haber_cmd(args):
            h = self.ajanlar["haber_sef"]
            L = ["<b>Haber günlüğü</b> · son"]
            for x in h.son[:15]:
                L.append(f"{time.strftime('%H:%M', time.localtime(x['ts']))} <b>{html.escape(x['kaynak'])}</b> {html.escape(x['metin'][:140])}")
            return "\n".join(L) if len(L) > 1 else "Henüz haber yok."

        async def lab1(args):
            return ("", await self.in_thread(self.lab1_png))

        async def lab2(args):
            return ("", await self.in_thread(self.lab2_png))

        async def ajanlar(args):
            L = ["<b>Çalışanlar</b>"]
            for a in self.ajanlar.values():
                L.append(f"{html.escape(a.unvan)} · {html.escape(a.status or '-')}" + (f" · {a.errors} hata" if a.errors else ""))
                for n in self.ar.notlar(a.ad, time.time() - 6 * 3600, 2):
                    L.append(f"   · {html.escape(n['metin'][:140])}")
            return "\n".join(L)

        async def oneriler(args):
            bk = self.ar.oneriler("bekliyor")
            if not bk:
                return "Onay bekleyen öneri yok."
            L = ["<b>Onay bekleyen öneriler</b>"]
            for o in bk[:12]:
                tur = UYGULA_TR.get((o.get("uygula") or {}).get("tur"), "?")
                L.append(f"#{o['id']} <b>{html.escape(o['baslik'])}</b> ({html.escape(tur)})\n{html.escape(o['metin'][:300])}")
            L.append("\n/onayla N · /reddet N")
            buttons = [[(f"Onayla #{o['id']}", f"onay:{o['id']}"), (f"Reddet #{o['id']}", f"red:{o['id']}")] for o in bk[:8]]
            return ("\n".join(L), None, buttons)

        async def onayla(args):
            try:
                return html.escape(await self.oneri_uygula(int(args.strip()), "onaylandi", "telegram"))
            except ValueError:
                return "Kullanım: /onayla N"

        async def reddet(args):
            try:
                return html.escape(await self.oneri_uygula(int(args.strip()), "reddedildi", "telegram"))
            except ValueError:
                return "Kullanım: /reddet N"

        async def toplanti_cmd(args):
            self.spawn(self.toplanti_yap("telegram"), "toplantı")
            return "<b>Toplantı başladı</b>\nAjanlar raporlarını hazırlıyor; derleme birkaç saniye içinde gelecek."

        async def arsiv(args):
            e = self.ajanlar["arsivci"].envanter or {}
            t = e.get("tablolar") or {}
            return (f"<b>Arşiv</b> · {e.get('boyut_mb') or 0} MB\nkayıt {t.get('kayit', 0)} · ölçüm {t.get('olcum', 0)} · not {t.get('ajan_not', 0)}"
                    f" · mesaj {t.get('ajan_mesaj', 0)} · HL dolum {t.get('hl_fills', 0)} · seri {len(e.get('seriler') or [])}\n"
                    f"raf: {len(e.get('raf') or [])} gün\nArama: /ara kelime")

        async def ara(args):
            if not args.strip():
                return "Kullanım: /ara kelime"
            r = await self.ajanlar["arsivci"].arastir(args.strip())
            L = [f"<b>Araştırma</b> · {html.escape(args.strip())}", ", ".join(f"{k} {v}" for k, v in r["sayilar"].items()),
                 f"{len(r['seriler'])} seri"]
            for k, rows in r["ornek"].items():
                for x in rows[:3]:
                    L.append(f"· {k}: {html.escape(str(x.get('metin') or x.get('baslik') or x.get('anahtar') or '')[:120])}")
            return "\n".join(L)

        async def yardim(args):
            L = ["<b>Etre Trading-Bot Office · komutlar</b>"] + [f"/{c} — {d}" for c, d in COMMANDS] + ["/ara kelime — arşivde ara", "/onayla N · /reddet N"]
            L += ["", f"Otomatik: her {float(self.cfg.notify.ofis_minutes or 0):g} dk durum kartı (sessiz), saat başı rapor kartı (sessiz), "
                  f"gerçek alım/satış ve uyarılar anında (sesli), persona sözleri saatte bir oda görseliyle (sessiz), akşam {self.cfg.notify.aksam_saat} toplantı."]
            return "\n".join(L)

        async def rapor(args):
            try:
                png = await self.in_thread(self.saatlik_png)
            except Exception:  # noqa: BLE001
                log.exception("saatlik rapor")
                return self.rapor_metni()
            k = self.kasa_ozet()
            return (f"kasa {k['nav_txt']} · 24 sa {k['closed24_txt']} ({k['closed24_n']} işlem) · açık {k['open_n']} · zirveden −%{k['dd_pct']:.1f}", png)

        async def kadro(args):
            return self.kadro_metni()

        async def dur(args):
            return await self.canli_komut("dur")

        async def devam(args):
            return await self.canli_komut("devam")

        async def arastir(args):
            return await self.canli_komut("arastir")

        tg.handlers.update({"durum": durum, "ofis": ofis_cmd, "oda": oda, "lab1": lab1, "lab2": lab2, "ajanlar": ajanlar, "oneriler": oneriler,
                            "patron": patron_cmd, "finans": finans_cmd, "denetim": denetim_cmd, "haber": haber_cmd,
                            "onayla": onayla, "reddet": reddet, "toplanti": toplanti_cmd, "arsiv": arsiv, "ara": ara, "yardim": yardim,
                            "rapor": rapor, "kadro": kadro, "dur": dur, "devam": devam, "arastir": arastir,
                            "ayar": self.tg_ayar, "ekle": self.tg_ekle})
        tg.callbacks.update({"onay": lambda arg: self.oneri_uygula(int(arg), "onaylandi", "telegram düğmesi"),
                             "red": lambda arg: self.oneri_uygula(int(arg), "reddedildi", "telegram düğmesi"),
                             "tgonay": self.tg_onay, "tgred": self.tg_red})

    # ---------------------------------------------------------------- döngüler
    async def ajan_loop(self):
        await asyncio.sleep(3)
        while True:
            now = time.time()
            for a in self.ajanlar.values():
                if now - a.last_tick >= a.aralik or (a.ticks == 0 and now - self.started >= a.ilk_bekleme):
                    await a.calis()
                    now = time.time()
            await asyncio.sleep(2)

    async def settings_loop(self):
        while True:
            await asyncio.sleep(2)
            ch = self.cfg.reload_if_changed()
            if ch:
                log.info("Ayarlar yeniden yüklendi (%s)", ", ".join(sorted(ch)))
                if ch & {"keys", "web", "canli"}:
                    self.exit_code = 3
                    self.stop_event.set()
                    return

    async def _devir_duyuru(self):
        """Canlı botun devri ilk kez etkinleştiğinde gruba tek seferlik duyuru (ofis görüntüsü)."""
        if not (self.tg.enabled and self.cfg.takeover) or self.ar.get_meta("tg_devir_duyuru"):
            return
        await asyncio.sleep(45)          # panel verisi ve kasa gelsin
        try:
            self.ar.set_meta("tg_devir_duyuru", time.time())
            png = await self.in_thread(self.ofis_png, None, "Etre Ofis devrede")
            self.haberci_kuyruk("foto", (png, "<b>Etre Ofis devrede.</b> Canlı sistemin Telegram bildirimleri artık buradan: "
                                              "alım / satış / kâr satışı (sesli), önemli uyarılar, ofis görüntüsü, akşam toplantısı. "
                                              "Alım-satım motoru, cüzdan ve kasa aynı; değişen yalnız anlatan. Komutlar: /yardim", False))
            log.info("Devir duyurusu kuyruğa alındı")
        except Exception:  # noqa: BLE001
            log.exception("Devir duyurusu hazırlanamadı")

    async def run(self):
        runner = web.AppRunner(make_web(self), access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", int(self.cfg.web.port)).start()
        log.info("%s v%s çalışıyor · panel http://127.0.0.1:%s · canlı DB %s · Telegram %s", AD, SURUM, self.cfg.web.port,
                 "var" if self.db.ok() else "YOK", "açık" if self.tg.enabled else "kapalı (token yok)")
        tasks = [asyncio.create_task(c) for c in (self.panel.loop(), self.ajan_loop(), self.lab2.loop(), self.tg.run(),
                                                  self.settings_loop(), self._devir_duyuru())]
        await self.stop_event.wait()
        for t in tasks:
            t.cancel()
        await runner.cleanup()
        for c in (self.tg.aclose(), self.panel.aclose(), self.hl.aclose()):
            try:
                await c
            except Exception:  # noqa: BLE001
                pass
        self.ar.close()


# ---------------------------------------------------------------- web
def make_web(core: Core) -> web.Application:
    port = int(core.cfg.web.port)
    own = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @web.middleware
    async def guard(req, handler):
        if req.host not in own:
            return web.json_response({"ok": False, "error": "izin yok"}, status=403)
        if req.method != "GET":
            origin = req.headers.get("Origin")
            if origin is not None and origin not in {f"http://{h}" for h in own}:
                return web.json_response({"ok": False, "error": "izin yok"}, status=403)
        return await handler(req)

    app = web.Application(middlewares=[guard])
    r = app.router

    def ok(data=None, **kw):
        return web.json_response({"ok": True, **(data or {}), **kw}, dumps=lambda o: json.dumps(o, default=str, ensure_ascii=False))

    def err(msg, code=400):
        return web.json_response({"ok": False, "error": msg}, status=code)

    async def index(_):
        return web.FileResponse(WEB / "index3.html", headers={"Cache-Control": "no-store"})

    async def finans_cek(req):
        b = await req.json()
        try:
            sol = float(str(b.get("sol") or "").replace(",", "."))
        except ValueError:
            return err("tutar hatalı")
        if sol <= 0:
            return err("tutar hatalı")
        try:
            txt = await core.canli_istek("POST", "/api/vault/withdraw", {"sol": sol, "confirm": "CEK"}, izin_cuzdan=True)
        except Exception as e:  # noqa: BLE001
            return err(str(e))
        core.ar.kaydet("finans", "cekim", {"sol": sol, "sonuc": txt}, "elle")
        core.haberci_kuyruk("metin_sesli", f"<b>Ana cüzdana çekim</b> · {sol:g} SOL · {html.escape(txt, quote=False)}")
        return ok(message=txt)

    async def finans_ana_adres(req):
        b = await req.json()
        addr = (b.get("address") or "").strip()
        if len(addr) < 32:
            return err("adres hatalı")
        try:
            txt = await core.canli_istek("POST", "/api/vault/address", {"address": addr, "confirm": "KUMBARA"}, izin_cuzdan=True)
        except Exception as e:  # noqa: BLE001
            return err(str(e))
        return ok(message=txt)

    async def state(_):
        k = core.ajanlar["finans"].kasa or core.panel.kasa()
        sc = core.scene()
        sc = {kk: v for kk, v in sc.items() if kk != "tiles"}
        resp = ok(dict(
            ad=AD, surum=SURUM, now=time.time(), uptime=time.time() - core.started, scene=sc, kasa=k,
            ajanlar=[a.durum() for a in core.ajanlar.values()], traders=core.ajanlar["gozcu"].traders,
            oda_olaylari=core.ar.oda_olaylari("trader", time.time() - 7 * 86400, 30),
            open=core._rows_open(), closed=core._rows_closed(24), sistem=core.sistem_satirlari(),
            canli={"ok": core.panel.ok, "err": core.panel.err, "ts": core.panel.ts, "health": core.panel.health(),
                   "db": core.db.ok(), "db_err": core.db.last_error},
            oneriler=core.ar.oneriler("bekliyor"), kararlar=core.ar.kararlar(20), son_toplanti=(core.son_toplanti or {}).get("ts"),
            lab1=core.lab1.summary(), lab1_aday=core.lab1.adaylar(8), lab1_fren=(core.lab1.cache.get("fren") or [])[:12], lab2=core.lab2.summary(), lab2_open=core.lab2.open_rows(),
            lab2_closed=core.lab2.closed_rows(15), tg_son=list(core.tg.sent)[-15:][::-1],
            lab2_roster=[{k2: t.get(k2) for k2 in ("addr", "name", "acct", "week_roi", "month_roi", "fills_7d", "dd_month", "score", "state")} for t in core.lab2.roster()],
            patron=dict(mesaide=core.ajanlar["patron"].mesaide, son_soz=core.ajanlar["patron"].son_soz, son_soz_ts=core.ajanlar["patron"].son_soz_ts,
                        sayim_n=core.ajanlar["patron"].sayim_n, sozler=core.ajanlar["patron"].sozler[-12:][::-1], bekleyen=core.ajanlar["patron"].bekleyen),
            gozcu=dict(sozler=core.ajanlar["gozcu"].sozler[:12], lev=core.ajanlar["gozcu"].lev),
            finans=dict(cuzdanlar=core.cuzdanlar(), mood=core.ajanlar["finans"].mood, defter=core.ajanlar["finans"].defter(30),
                        trader_pnl=core.ajanlar["finans"].trader_pnl(7)),
            haber=dict(son=core.ajanlar["haber_sef"].son[:25], muhabir=core.ajanlar["haber_sef"].muhabir_oda),
            toplantilar=core.ajanlar["sekreter"].tutanaklar(8),
            veri_sistemleri={"lab1": VS1, "lab2": VS2}, arsiv=core.ajanlar["arsivci"].envanter,
            arastirmalar=core.ajanlar["arsivci"].arastirmalar[:5], tg=core.tg.stats(), logs=list(LOGBUF)[-80:],
            settings={**core.cfg.public(), "canli_select": (((core.panel.state or {}).get("settings") or {}).get("copy") or {}).get("select")}, cuzdan=core.cuzdan_ozeti(), denetim={"flags": core.ajanlar["denetci"].flags, "incidents": core.ajanlar["denetci"].incidents[:20],
                                                 "iletilen": core.ajanlar["denetci"].iletilen, "olcum": core.ajanlar["denetci"].olcum,
                                                 "kaynaklar": core.ajanlar["denetci"].kaynaklar_son},
            notlar=core.ar.notlar(None, time.time() - 86400, 60), mesajlar=core.ar.mesajlar(time.time() - 86400, 40)))
        resp.enable_compression()
        return resp

    async def tiles(_):
        return ok(**ofis3.statik())

    async def sahne_png(req):
        kind = req.query.get("kind") or "ofis"
        try:
            if kind == "ofis":
                png = core.cache.get("ofis")
                if not png or req.query.get("fresh"):
                    await core.render_cache(force=True)
                    png = core.cache.get("ofis")
            elif kind == "oda":
                png = await core.in_thread(core.oda_png, None)
            elif kind == "lab1":
                png = await core.in_thread(core.lab1_png)
            elif kind == "lab2":
                png = await core.in_thread(core.lab2_png)
            elif kind == "durum":
                png = await core.in_thread(core.durum_png)
            elif kind == "saatlik":
                png = await core.in_thread(core.saatlik_png)
            elif kind == "sahne":
                png = await core.in_thread(ofis3.render, core.scene(), int(req.query.get("scale") or 1))
            elif kind.startswith("oda:"):
                png = await core.in_thread(ofis3.room_png, core.scene(), kind[4:], 2)
            else:
                return err("bilinmeyen görsel", 404)
        except Exception as e:  # noqa: BLE001
            log.exception("görsel")
            return err(f"görsel üretilemedi: {type(e).__name__}", 503)
        return web.Response(body=png, content_type="image/png", headers={"Cache-Control": "no-store"})

    async def oneri_karar(req):
        oid = int(req.match_info["oid"])
        karar = req.match_info["karar"]
        if karar not in ("onayla", "reddet"):
            return err("karar: onayla | reddet")
        msg = await core.oneri_uygula(oid, "onaylandi" if karar == "onayla" else "reddedildi", "panel")
        return ok(message=msg, oneriler=core.ar.oneriler("bekliyor"))

    async def toplanti_api(_):
        t = await core.toplanti_yap("claude")
        return ok(id=t["id"], metin=t["metin"], oneri_ids=t["oneri_ids"], dosya=str(t.get("dosya") or ""))

    async def toplanti_son(_):
        rs = core.ar.raporlar("toplanti", 5)
        return ok(raporlar=rs)

    async def ajan_api(req):
        ad = req.match_info["ad"]
        a = core.ajanlar.get(ad)
        if not a:
            return err("ajan yok", 404)
        return ok(durum=a.durum(), kurallar=a.kurallar(), notlar=core.ar.notlar(ad, time.time() - 7 * 86400, 100),
                  gelen=core.ar.gelen_kutusu(ad, False, 50))

    async def ajan_kural(req):
        a = core.ajanlar.get(req.match_info["ad"])
        if not a:
            return err("ajan yok", 404)
        b = await req.json()
        s = (b.get("satir") or "").strip()
        if not s:
            return err("satır boş")
        a.kural_ekle("(müdür) " + s)
        return ok(kurallar=a.kurallar())

    async def arsiv_envanter(_):
        return ok(envanter=await core.in_thread(core.ar.envanter))

    async def arsiv_ara(req):
        q = (req.query.get("q") or "").strip()
        if not q:
            return err("q boş")
        return ok(sonuc=await core.ajanlar["arsivci"].arastir(q))

    async def arsiv_seri(req):
        seri = req.query.get("seri") or ""
        since = float(req.query.get("since") or (time.time() - 7 * 86400))
        return ok(seri=seri, rows=core.ar.seri(seri, since, limit=int(req.query.get("limit") or 3000)))

    async def arsiv_kayit(req):
        return ok(rows=core.ar.sorgu(req.query.get("kaynak"), req.query.get("tur"), req.query.get("anahtar"),
                                     float(req.query.get("since") or 0), limit=int(req.query.get("limit") or 200)))

    async def lab1_karne(req):
        if req.query.get("fresh"):
            await core.in_thread(core.lab1.karne)
        return ok(karne=core.lab1.karne_cached(), summary=core.lab1.summary())

    async def lab1_replay(req):
        tid = int(req.match_info["tid"])
        return ok(replay=await core.in_thread(core.lab1.replay_trader, tid))

    async def lab2_kadro(_):
        core.spawn(core.lab2.refresh_roster(), "lab2 kadro")
        return ok(message="Liderlik tablosu indiriliyor ve adaylar doğrulanıyor (1-3 dk).")

    async def canli_cmd(req):
        kind = req.match_info["kind"]
        if kind not in ("dur", "devam", "arastir"):
            return err("komut: dur | devam | arastir")
        return ok(message=html.unescape(re.sub(r"<[^>]+>", "", await core.canli_komut(kind, "panel"))))

    # -- Makam: canlı ayar editörü, trader ekle / çıkar, cüzdan özeti (hepsi Core.canli_istek üzerinden, kayıtlı)
    async def canli_ayarlar_api(_):
        return ok(bolumler=core.canli_ayarlar(), canli_ok=core.panel.ok, takeover=core.cfg.takeover, yasak=list(CANLI_AYAR_YASAK))

    async def canli_ayar_api(req):
        b = await req.json()
        patch = b.get("patch")
        if not isinstance(patch, dict):
            bolum, anahtar = str(b.get("bolum") or "").strip(), str(b.get("anahtar") or "").strip()
            if not bolum or not anahtar or "deger" not in b:
                return err("bolum, anahtar, deger bekleniyor")
            patch = {bolum: {anahtar: b["deger"]}}
        try:
            msg = await core.canli_ayar_uygula(patch, "panel")
        except ValueError as e:
            return err(str(e))
        return ok(message=msg, bolumler=core.canli_ayarlar(), kararlar=core.ar.kararlar(20))

    async def canli_havuz(_):
        return ok(havuz=core.db.traders(True))

    async def canli_trader_ekle_api(req):
        b = await req.json()
        try:
            msg = await core.canli_trader_ekle(b.get("handle"), b.get("wallet"), "panel")
        except ValueError as e:
            return err(str(e))
        return ok(message=msg)

    async def canli_trader_cikar_api(req):
        try:
            msg = await core.canli_trader_cikar(int(req.match_info["tid"]), "panel")
        except ValueError as e:
            return err(str(e))
        return ok(message=msg)

    async def canli_cuzdan_api(_):
        return ok(cuzdan=core.cuzdan_ozeti())

    async def canli_cuzdan_qr(_):
        pub = core.cuzdan_ozeti().get("pubkey")
        if not pub:
            return err("cüzdan adresi yok", 404)
        png = await asyncio.to_thread(qr.png, pub, 6)
        return web.Response(body=png, content_type="image/png", headers={"Cache-Control": "max-age=3600"})

    async def tg_onizle(req):
        cmd = (req.query.get("cmd") or "").strip().lower()
        if cmd in ("dur", "devam", "arastir", "onayla", "reddet", "toplanti", "ekle") or (cmd == "ayar" and len((req.query.get("args") or "").split()) > 1):
            return err("bu komut önizlenemez (canlı sisteme etki eder)")
        fn = core.tg.handlers.get(cmd)
        if not fn:
            return err(f"bilinmeyen: {cmd}", 404)
        res = await fn(req.query.get("args") or "")
        if isinstance(res, tuple):
            return ok(text=res[0], image=bool(res[1]))
        return ok(text=res, image=False)

    async def set_settings(req):
        b = await req.json()
        patch = {k: v for k, v in b.items() if k in ("notify", "lab1", "lab2", "arsiv", "ajan", "system", "canli", "web") and isinstance(v, dict)}
        if "keys" in b and isinstance(b["keys"], dict):
            patch["keys"] = {k: v for k, v in b["keys"].items() if k in core.cfg.data["keys"]}
        core.cfg.update(patch)
        return ok(settings=core.cfg.public())

    async def ping(_):
        return ok(pid=os.getpid(), ad=AD)

    async def shutdown(_):
        core.stop_event.set()
        return ok()

    r.add_get("/", index)
    r.add_post("/api/finans/cek", finans_cek)
    r.add_post("/api/finans/ana_adres", finans_ana_adres)
    r.add_static("/static", WEB)
    r.add_get("/api/state", state)
    r.add_get("/api/tiles", tiles)
    r.add_get("/api/sahne.png", sahne_png)
    r.add_post("/api/oneri/{oid}/{karar}", oneri_karar)
    r.add_post("/api/toplanti", toplanti_api)
    r.add_get("/api/toplanti", toplanti_son)
    r.add_get("/api/ajan/{ad}", ajan_api)
    r.add_post("/api/ajan/{ad}/kural", ajan_kural)
    r.add_get("/api/arsiv/envanter", arsiv_envanter)
    r.add_get("/api/arsiv/ara", arsiv_ara)
    r.add_get("/api/arsiv/seri", arsiv_seri)
    r.add_get("/api/arsiv/kayit", arsiv_kayit)
    r.add_get("/api/lab1/karne", lab1_karne)
    r.add_post("/api/lab1/replay/{tid}", lab1_replay)
    r.add_post("/api/lab2/kadro", lab2_kadro)
    r.add_post("/api/settings", set_settings)
    r.add_get("/api/canli/ayarlar", canli_ayarlar_api)          # sabit yollar {kind}'dan önce (ilk eşleşen kazanır)
    r.add_post("/api/canli/ayar", canli_ayar_api)
    r.add_get("/api/canli/havuz", canli_havuz)
    r.add_post("/api/canli/trader", canli_trader_ekle_api)
    r.add_post("/api/canli/trader/{tid}/cikar", canli_trader_cikar_api)
    r.add_get("/api/canli/cuzdan", canli_cuzdan_api)
    r.add_get("/api/canli/cuzdan/qr.png", canli_cuzdan_qr)
    r.add_post("/api/canli/{kind}", canli_cmd)
    r.add_get("/api/tg/onizle", tg_onizle)
    r.add_get("/api/ping", ping)
    r.add_post("/api/shutdown", shutdown)
    return app


def main():
    setup_logging()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    core = None
    try:
        core = Core()
        asyncio.run(core.run())
    except KeyboardInterrupt:
        pass
    except Exception:  # noqa: BLE001
        log.exception("çekirdek çöktü")
        sys.exit(1)
    sys.exit(core.exit_code if core else 1)


if __name__ == "__main__":
    main()
