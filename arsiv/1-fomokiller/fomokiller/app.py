"""FomoKiller çekirdeği (v6): botu ve yerel web panelini (http://127.0.0.1:8765) çalıştırır.

Çıkış kodu 3 = "bağlantı ayarı değişti, beni hemen yeniden başlat" (supervisor bunu bekler).
Çalıştırma: python -m fomokiller.app  (normalde supervisor.py başlatır)

Döngüler: sinyal tüketici, zincir izleyici (WalletWatcher), FOMO akışı (yedek), motor izleme/laboratuvar/mutabakat/
kaçan satış, Telegram komutları, rapor (30 dk durum + günlük), uyarılar, ayar dosyası, cüzdan bakiyesi, kasa (pay
hesabı, para giriş/çıkışı, kumbara), haftalık rapor + yedek, fiyat yolları (mum), trader profilleri, kadro yöneticisi,
beyin modeli.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import ctypes
import functools
import html
import json
import logging
import os
import subprocess
import sys
import time
from collections import Counter, deque
from logging.handlers import RotatingFileHandler
from pathlib import Path

from aiohttp import web

from . import analysis as anmod
from . import brain as brainmod
from . import kopya as kopyamod
from . import profile as prof
from . import scout as scoutmod
from .config import DATA, ROOT, Settings
from .db import DB
from .engine import Engine, label, local_midnight
from .executor import Executor, Wallet
from .fomo import FomoApi, FomoFeed
from .poolwatch import PoolWatch
from .fikir import FlowWatch
from .ledger import EMPTY_NAV_SOL, Ledger, classify_flow
from .measure import Measure
from .paths import PathRecorder
from .pricing import Jupiter
from .risk import sweep_decision
from .scout import Scout
from .solana import MintInfo, Rpc, RpcError, WalletWatcher, short, SplitRpc
from .telegram import Telegram


def _n(v: float, d: int = 1) -> str:
    """Türkçe sayı (Telegram metinleri): binlik nokta, ondalık virgül."""
    return f"{float(v or 0):,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _pc(v: float, d: int = 1) -> str:
    """İşaretli yüzde: +9,8% / −9,8%."""
    v = float(v or 0)
    return f"{'+' if v >= 0 else '−'}{_n(abs(v), d)}%"


def _dd(v: float) -> str:
    """Zirveden düşüş: 0,5'in altı "0%" (−0% yazmasın)."""
    return "0%" if float(v or 0) < 0.5 else f"−{_n(v, 0)}%"

def _dur(sec: float) -> str:
    m = max(0.0, sec) / 60
    return f"{m:.0f} dk" if m < 90 else f"{_n(m / 60, 1)} sa" if m < 48 * 60 else f"{_n(m / 1440, 1)} gün"


WEB = Path(__file__).parent / "web"
log = logging.getLogger("app")
LAB_AUDIT_SEC = 6 * 3600        # 15 Ekim: ikinci sağlayıcıdaki (laboratuvar) cüzdanların denetim aralığı
LOGBUF: deque = deque(maxlen=400)
STARTUP_LNK = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup\FomoKiller.lnk"
SETTINGS_SECTIONS = ("trade", "live", "notify", "monitor", "risk", "vault", "system", "scout", "profile", "brain", "copy")


class _Buf(logging.Handler):
    def emit(self, record):
        LOGBUF.append({"t": record.created, "lvl": record.levelname, "msg": self.format(record)})


def setup_logging():
    DATA.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = RotatingFileHandler(DATA / "app.log", maxBytes=10_000_000, backupCount=15, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"))
    root.addHandler(fh)
    b = _Buf()
    b.setFormatter(logging.Formatter("%(message)s"))
    root.addHandler(b)
    for noisy in ("httpx", "aiohttp.access", "websockets"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def keep_awake(on: bool, display: bool = True):
    """Windows: bot çalışırken bilgisayar uykuya geçmesin; Modern Bekleme'li dizüstülerde ekran da açık kalsın."""
    try:
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002
        flags = ES_CONTINUOUS | ((ES_SYSTEM_REQUIRED | (ES_DISPLAY_REQUIRED if display else 0)) if on else 0)
        ok = bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))
        if on:
            log.info("Uyku engeli %s: sistem açık%s", "etkin" if ok else "BAŞARISIZ", ", ekran açık" if display else "")
    except Exception:  # noqa: BLE001
        pass


class Core:
    def __init__(self):
        self.cfg = Settings()
        self.db = DB(DATA / "fomokiller.db")
        self.rpc = Rpc(lambda: self.cfg.rpc_http, lambda: self.cfg.endpoints.public_rpc,
                       lambda: self.cfg.monitor.rpc_bg_rps)
        # 15 Ekim: ikinci sağlayıcı (Chainstack ücretsiz) - havuzun geri kalanı + işlem okuma; Helius yalnız hız işleri
        self.rpc2 = Rpc(lambda: self.cfg.rpc2_http, lambda: self.cfg.rpc_http,
                        lambda: self.cfg.monitor.rpc_bg_rps) if self.cfg.rpc2_http else None
        self.rpc_bg = SplitRpc(self.rpc, self.rpc2)
        # 15 Ekim: laboratuvar izleyicisi imza okumalarını ücretsiz genel RPC'den yapar (Chainstack ücretsizde yok,
        # Helius kredisini yiyordu); saniyede 2 (genel RPC yöntem başına sınırlı)
        self.rpc_pub = Rpc(lambda: self.cfg.endpoints.public_rpc, None, lambda: 2.0)
        self.rpc_lab = SplitRpc(self.rpc, self.rpc2, sigs=self.rpc_pub)
        self.rpc_lab._sent = self.rpc_bg._sent   # Chainstack hız sınırı ortak
        self.mints = MintInfo(self.rpc_bg)   # 15 Ekim: token bilgisi (önbellekli) ikinci sağlayıcıda
        self.jup = Jupiter(lambda: self.cfg.jup_base, self.mints, headers_fn=lambda: self.cfg.jup_headers,
                           limits_fn=lambda: (self.cfg.monitor.jup_limit, self.cfg.monitor.jup_window_sec,
                                              self.cfg.monitor.jup_reserve))
        self.wallet = Wallet()
        self.ex = Executor(self.cfg, self.db, self.rpc, self.jup, self.wallet)
        self.tg = Telegram(self.cfg, on_chat_migrated=lambda cid: self.cfg.update({"keys": {"telegram_chat_id": cid}}))
        self.events: deque = deque(maxlen=300)
        self.ledger = Ledger(self.db)
        self.paths = PathRecorder(self.db)
        self.measure = Measure(self.db, DATA / "fomokiller.db")
        try:   # son tarama yeniden başlatmada kaybolmasın (panel "ne kaybettiriyor" / temel çizgi)
            self._an_last: dict | None = json.loads(self.db.get_meta("analysis_last") or "null")
        except (ValueError, TypeError):
            self._an_last = None
        self.engine = Engine(self.cfg, self.db, self.jup, self.mints, self.rpc, self.tg, self.ex, self.events.append,
                             ledger=self.ledger)
        self.poolwatch = PoolWatch(self.cfg, self.db, self.rpc, lambda: self.cfg.rpc_ws, self.engine.poke)
        self.engine.poolwatch = self.poolwatch
        self.engine.rpc_bg = self.rpc_bg
        self.flow = FlowWatch(self.db)   # fikir laboratuvarı: açık lab token'larının akışı (3-3 / 3-4 kolları)
        if not self.db.get_meta("fikir_since"):
            self.db.set_meta("fikir_since", time.time())
        if not self.db.get_meta("gapfix_since"):   # 14 Ekim gece: lab boşluk oynatması bu andan itibaren
            self.db.set_meta("gapfix_since", time.time())
        self.api = FomoApi(self.cfg)
        self.feed = FomoFeed(self.cfg, self.on_feed_alert)
        self.watcher = WalletWatcher(lambda: self.cfg.rpc_ws, self.rpc, self.jup.sol_usd, self.emit,
                                     lambda: self.cfg.monitor.audit_sec,
                                     ws_fallback_fn=lambda: self.cfg.endpoints.public_rpc.replace("https://", "wss://"),
                                     priority_fn=lambda: {r["wallet"] for r in self.db.q(
                                         "SELECT DISTINCT t.wallet FROM positions p JOIN traders t ON t.id=p.trader_id "
                                         "WHERE p.status='open' AND p.book='live'")})
        # havuzun geri kalanı (laboratuvar) ikinci sağlayıcıda; denetimi 6 saatte bir (canlı izleme %98+ yakalıyor)
        self.watcher2 = WalletWatcher(lambda: self.cfg.rpc2_ws, self.rpc_lab, self.jup.sol_usd, self.emit,
                                      lambda: LAB_AUDIT_SEC, ws_fallback_fn=lambda: self.cfg.rpc_ws) \
            if self.rpc2 else None
        if self.watcher2 is not None:
            self.watcher2.sub_batch, self.watcher2.sub_pause = 5, 0.8   # Chainstack: saniyede ~6 abonelik
            self.watcher2.prime_enabled = False   # laboratuvar cüzdanları: açılış taraması yok (Helius kredisi)
        self.queue: asyncio.Queue = asyncio.Queue()
        self.inflight: set[asyncio.Task] = set()
        self.started = time.time()
        self.exit_code = 0
        self.stop_event = asyncio.Event()
        self.ready = asyncio.Event()
        self._state_cache: tuple[float, dict] | None = None
        prof.ensure_schema(self.db)
        self.scout = Scout(self.cfg, self.db, self.api, self.feed, self.screen,
                           functools.partial(self.tg.send, silent=True), self.sync_wallets,
                           lambda: self.wallet.pubkey if self.wallet.exists() else None,
                           rpc=self.rpc_bg, sol_usd_fn=self.jup.sol_usd, http_get=self.http_get)
        self._register_telegram()

    async def http_get(self, url: str, params: dict, headers: dict):
        """Dış veri kaynağı (Birdeye) - JSON ya da {success: False, message}."""
        try:
            r = await self.engine.http.get(url, params=params, headers=headers, timeout=20)
            if r.status_code != 200:
                return {"success": False, "message": f"HTTP {r.status_code}: {r.text[:60]}"}
            return r.json()
        except Exception as e:  # noqa: BLE001
            return {"success": False, "message": str(e)[:80]}

    # ------------------------------------------------------------------ sinyaller
    def emit(self, s: dict):
        self.queue.put_nowait(s)

    async def consume(self):
        await self.ready.wait()  # açılış mutabakatı bitmeden sinyal işlenmez
        while True:
            s = await self.queue.get()
            t = asyncio.create_task(self.engine.on_signal(s))
            self.inflight.add(t)
            t.add_done_callback(self.inflight.discard)

    async def on_feed_alert(self, a: dict):
        asyncio.create_task(self.engine.on_feed_alert(a))

    def priority_wallets(self) -> set[str]:
        """Hız gerektiren cüzdanlar (Helius): onaylı kopya trader'ları + açık canlı pozisyonu olan trader'lar."""
        return {r["wallet"] for r in self.db.q(
            "SELECT DISTINCT t.wallet FROM traders t WHERE t.id IN (SELECT trader_id FROM kopya_life WHERE state=?) "
            "OR t.id IN (SELECT trader_id FROM positions WHERE status='open' AND book='live')", (kopyamod.ONAYLI,))}

    def sync_wallets(self):
        allw = {t["wallet"]: t["handle"] for t in self.db.traders()}
        if self.watcher2 is None:
            self.watcher.set_wallets(allw)
        else:
            try:
                prio = self.priority_wallets()
            except Exception:  # noqa: BLE001  (tablo yoksa: hepsi Helius'ta)
                prio = set(allw)
            self.watcher.set_wallets({w: h for w, h in allw.items() if w in prio})
            self.watcher2.set_wallets({w: h for w, h in allw.items() if w not in prio})
        self._state_cache = None

    def _start_stall_watch(self):
        """Ayrı iş parçacığı: olay döngüsü 3 sn'den uzun cevap vermezse ana iş parçacığının yığını log'a (en çok 10 dk'da
        5 kez). Hangi kodun döngüyü bloke ettiğini gösterir."""
        import threading
        import traceback
        main_id = threading.main_thread().ident
        self._beat = time.monotonic()

        def watch():
            dumped, window = [], 600.0
            while True:
                time.sleep(0.5)
                if time.monotonic() - self._beat > 3.0:
                    now = time.time()
                    dumped[:] = [x for x in dumped if now - x < window]
                    if len(dumped) < 5:
                        dumped.append(now)
                        frames = sys._current_frames()
                        names = {t.ident: t.name for t in threading.enumerate()}
                        parts = []
                        for tid, fr in frames.items():
                            if tid == threading.get_ident():
                                continue
                            tag = "ANA" if tid == main_id else names.get(tid, str(tid))
                            parts.append(f"--- {tag}\n" + "".join(traceback.format_stack(fr)[-(10 if tid == main_id else 5):]))
                        log.warning("olay döngüsü takıldı (>3 sn), iş parçacıkları:\n%s", "".join(parts))
                    while time.monotonic() - self._beat > 3.0:
                        time.sleep(0.2)
        threading.Thread(target=watch, daemon=True, name="stall-watch").start()

    async def loop_lag_loop(self):
        """Teşhis (15 Ekim): olay döngüsü 2 sn'den uzun takılırsa log'a (WebSocket ping'leri / zamanlı işler gecikir)."""
        worst, last_log = 0.0, 0.0
        self._start_stall_watch()
        while True:
            t0 = time.monotonic()
            self._beat = t0
            await asyncio.sleep(0.5)
            self._beat = time.monotonic()
            await asyncio.sleep(0.5)
            lag = time.monotonic() - t0 - 1.0
            worst = max(worst, lag)
            if lag > 2.0 and time.time() - last_log > 60:
                last_log = time.time()
                log.warning("olay döngüsü %.1f sn takıldı (WebSocket ping'leri gecikmiş olabilir)", lag)
            self.loop_lag_max = worst

    async def wallet_split_loop(self):
        """Onay / pozisyon değiştikçe cüzdanlar iki izleyici arasında taşınır (abonelik bağlantı kopmadan)."""
        while True:
            await asyncio.sleep(30)
            if self.watcher2 is not None:
                try:
                    self.sync_wallets()
                except Exception:  # noqa: BLE001
                    log.exception("cüzdan dağıtımı hatası")

    def chain_health(self) -> dict:
        """Zincir sağlığı: Helius izleyicisi (uyarılar buna bakar) + ikinci sağlayıcının izleyicisi (sayılar toplanır)."""
        h = self.watcher.health()
        if self.watcher2 is None:
            return h
        h2 = self.watcher2.health()
        tot_ws, tot_au = h["swaps_ws"] + h2["swaps_ws"], h["swaps_audit"] + h2["swaps_audit"]
        return dict(h, subs=h["subs"] + h2["subs"], wallets=h["wallets"] + h2["wallets"], swaps_ws=tot_ws,
                    swaps_audit=tot_au, catch_rate=(tot_ws / (tot_ws + tot_au) * 100) if tot_ws + tot_au else None,
                    skipped_nonswap=h.get("skipped_nonswap", 0) + h2.get("skipped_nonswap", 0),
                    lab_connected=h2["connected"], lab_subs=h2["subs"], rpc2_per_hour=self.rpc2.calls_per_hour(),
                    rpc2_methods=self.rpc2.methods_per_hour())

    async def screen(self, wallet: str, source: str, handle: str | None = None) -> dict:
        """Aday cüzdanın zincir geçmişinden profil (~80 RPC isteği, arka plan hızında ~20 sn)."""
        return await prof.screen_wallet(self.db, self.rpc_bg, self.jup, self.cfg.jup_base, self.cfg,
                                        wallet, await self.jup.sol_usd(), source, handle)

    def seed(self):
        if self.db.one("SELECT COUNT(*) c FROM traders")["c"]:
            return
        try:
            book = json.loads((DATA / "wallets.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            book = {}
        for v in book.values():
            if v.get("solana"):
                self.db.add_trader(v.get("handle"), v["solana"], source="ilk-liste")

    # ------------------------------------------------------------------ kopya kadrosu (v7)
    async def kopya_loop(self):
        """copy.refresh_min dk'da bir: trader'ların kendi işlemlerinden puan → onay / askı; değişiklikler Telegram'a."""
        await asyncio.sleep(20)
        while True:
            try:
                if self.engine.copy_on():
                    ev = await self.engine.kopya.refresh(lambda ms: self.jup.prices_usd(ms, low=True),
                                                         self.engine.real_mode)
                    if ev:
                        names = {t["id"]: t["handle"] for t in self.db.q("SELECT id, handle FROM traders")}
                        log.info("Kopya kadrosu: %s", ", ".join(f"{names.get(x['tid'], x['tid'])}→{x['new']}" for x in ev))
                        await self.tg.send(kopyamod.Kopya.events_text(ev, names),
                                           silent=not (self.engine.real_mode and any(x["new"] == kopyamod.ASKIDA for x in ev)))
                    self._state_cache = None
                    self._kopya_cache = None
            except Exception:  # noqa: BLE001
                log.exception("kopya kadrosu hatası")
            # 16 Ekim: Etre modunda kadro dosyası değişince 15 sn içinde yenile (oda Etre ile anında eşleşsin)
            mt = kopyamod.Kopya.etre_kadro_mtime()
            t_end = time.time() + max(60.0, float(self.cfg.copy.refresh_min) * 60)
            while time.time() < t_end:
                await asyncio.sleep(15)
                if str(getattr(self.cfg.copy, "select", "")) == "etre" and kopyamod.Kopya.etre_kadro_mtime() != mt:
                    break

    def kopya_state(self) -> dict:
        c = getattr(self, "_kopya_cache", None)
        if c and time.time() - c[0] < 15:
            return c[1]
        k = self.engine.kopya
        real = self.engine.real_mode
        s = {"enabled": self.engine.copy_on(), "since": k.since(), "refreshed": k.refreshed,
             "roster": k.roster(), "book": k.book(real), "book_sim": k.book(False) if real else None,
             "book_text": k.book_text(real), "rules": kopyamod.rules_text(self.cfg.copy),
             "mult": k.size_mult(real), "counts": dict(self.engine.brain_counts)}
        self._kopya_cache = (time.time(), s)
        return s

    def kopya_line(self) -> str:
        """Telegram: kopya defteri + kadro (tek satır)."""
        k = self.engine.kopya
        real = self.engine.real_mode
        b = k.book(real)
        tag = "Kopya sistemi" + ("" if real else " (SİM)")
        if b["n"]:
            s = (f"{tag}: {b['n']} işlem · işlem başı {_pc(b['mean'] * 100)} · %{b['win'] * 100:.0f} kârlı · "
                 f"{self.usd(b['pnl'])} · {b['open']} açık")
        else:
            s = f"{tag}: henüz kapanan işlem yok · {b['open']} açık"
        s += f" · {len(k.approved_ids())} onaylı trader"
        if k.size_mult(real) < 1:
            s += f" · ısınma {_n(k.size_mult(real), 1)}x tutar"
        return s

    # ------------------------------------------------------------------ beyin
    async def brain_loop(self):
        """Modeli brain.refresh_min dk'da bir yeniden hesapla; kârlı yöntem bulunan durumlar değişince bildir."""
        await asyncio.sleep(1)
        prev = None
        while True:
            try:
                if self.cfg.brain.enabled:
                    m = await self.in_thread(self.engine.brain.refresh)
                    ev = self.engine.brain.lifecycle()   # terfi / askı (kill switch) - ana iş parçacığında yazılır
                    if ev and self.engine.copy_on():   # v7: gerçek para kopya kadrosunda; beyin kanıtı yalnız kayıt
                        log.info("Beyin yaşam döngüsü (bilgi, kopya sistemi açık): %d olay", len(ev))
                    elif ev:
                        names = {t["id"]: t["handle"] for t in self.db.q("SELECT id, handle FROM traders")}
                        log.info("Kadro yaşam döngüsü: %s", ", ".join(f"{names.get(x['tid'], x['tid'])}→{x['new']}" for x in ev))
                        loud = [x for x in ev if not x.get("quiet")]   # gözlemden geri dönüş: yalnız kayıt
                        if loud:
                            await self.tg.send(brainmod.life_events_text(loud, names),
                                               silent=not (self.engine.real_mode and any(x["new"] == "suspended" for x in loud)))
                    best = {c: a for c, a in (m.get("best") or {}).items() if a}
                    if prev is not None and best != prev and not self.engine.copy_on():
                        lines = [f"• {html.escape(c, quote=False)}: {brainmod.ARM_TR[a]} "
                                 f"(ort {m['cells'][c][a]['mean'] * 100:+.1f}%, güven sınırı "
                                 f"{m['cells'][c][a]['lcb'] * 100:+.1f}%, {m['cells'][c][a]['n']} sanal işlem)"
                                 for c, a in sorted(best.items())]
                        gone = sorted(set(prev) - set(best))
                        await self.tg.send("<b>Beyin modeli değişti</b>\n"
                                           + ("Kârlı yöntem bulunan durumlar:\n" + "\n".join(lines) if lines else
                                              "Şu an hiçbir durumda katı şartı geçen yöntem yok (keşif sürer).")
                                           + (f"\nArtık geçmeyen: {html.escape(', '.join(gone), quote=False)}" if gone else ""),
                                           silent=not self.engine.real_mode)
                    prev = best
                    self._state_cache = None
            except Exception:  # noqa: BLE001
                log.exception("beyin modeli hatası")
            await asyncio.sleep(max(60.0, float(self.cfg.brain.refresh_min) * 60))

    # ------------------------------------------------------------------ ölçüm (analysis.py)
    async def analysis_loop(self):
        """6 saatte bir sabit segment taraması: yeni aday kaydı, ileriye dönük doğrulama, günlük anlık görüntü."""
        await asyncio.sleep(420)
        while True:
            try:
                # 15 Ekim: ağır tarama (~25 sn CPU) AYRI SÜREÇTE: iş parçacığında GIL'i tutup olay döngüsünü
                # (WebSocket ping'leri dahil) 30 sn kilitliyordu
                with concurrent.futures.ProcessPoolExecutor(max_workers=1) as pool:
                    prep = await asyncio.get_running_loop().run_in_executor(pool, anmod.prepare,
                                                                            str(DATA / "fomokiller.db"))
                res = await self.in_thread(anmod.update_watch, self.db, None, None, prep)
                self._an_last = {"scan": res["scan"], "cal": res["cal"], "ts": time.time()}
                self.db.set_meta("analysis_last", json.dumps(self._an_last, default=str))
                self._ms_cache = None
                for e in res["events"]:
                    s = e["s"]
                    line = (f"{html.escape(e['label'], quote=False)} · {e['h']} dk · ort {(s['mean'] or 0) * 100:+.1f}% "
                            f"[{(s['lo'] or 0) * 100:+.1f}, {(s['hi'] or 0) * 100:+.1f}] · {s['n']} sonuç, {s['mints']} token")
                    # 14 Ekim: aday / düştü yalnız kayıtta (panel Ölçüm sekmesi); Telegram'a yalnız doğrulanan
                    if e["kind"] == "dogrulandi":
                        await self.tg.send(f"<b>Ölçüm doğrulandı</b>\n{line}", silent=True)
                    else:
                        log.info("ölçüm %s: %s", e["kind"], line)
            except Exception:  # noqa: BLE001
                log.exception("ölçüm taraması hatası")
            await asyncio.sleep(6 * 3600)

    def measure_state(self) -> dict:
        c = getattr(self, "_ms_cache", None)
        if c and time.time() - c[0] < 60:
            return c[1]
        s = anmod.panel(self.db, DATA / "fomokiller.db", self._an_last)
        ps = self.paths.stats
        up = max(1.0, time.time() - self.started)
        s["paths"] = {"calls_h": ps["calls"] / up * 3600, "r429": ps["r429"], "backlog": ps["backlog"],
                      "interval": round(self.paths.min_interval, 1),
                      "repool": ps["repool"], "repool_changed": ps["repool_changed"], "last": ps["last_pass"]}
        s["measure"] = dict(self.measure.stats)
        self._ms_cache = (time.time(), s)
        return s

    # ------------------------------------------------------------------ telegram
    def _register_telegram(self):
        """Komutlar (telegram.COMMANDS). İşleyici metin ya da (metin, png) döndürür."""
        self.tg.handlers.update({
            "durum": self.tg_combo, "kasa": self.tg_combo, "islemler": self.tg_combo, "kadro": self.pool_text,
            "rapor": self.report_text, "arastir": self._tg_scout, "dur": self._tg_pause, "devam": self._tg_resume,
            "yardim": self._tg_help})

    def kasa_image_data(self, mode: str | None = None) -> dict:
        """chart.kasa_png için veri (DB okumaları burada, çizim iş parçacığında)."""
        mode = mode or self.engine.mode_key
        real = mode == "live"
        k = self.kasa(mode)
        sol_usd = self._sol_usd_cached() or 0.0
        fx = sol_usd if sol_usd > 0 else 1.0
        now = time.time()
        started = self.ledger.started(mode) or None
        curve = [[t, v] for t, v in self.ledger.curve(mode, 400)]
        if started and (not curve or now - curve[-1][0] > 60) and not (real and self.engine.wallet_balance is None):
            curve.append([now, k["profit_pct"]])
        if started and curve and curve[0][0] > started + 60:
            curve.insert(0, [started, 0.0])
        rows = self.db.q("SELECT closed_ts, pnl_sol, cost_sol, sol_usd_close FROM positions WHERE book='live' AND "
                         "status='closed' AND real=? AND cost_sol>0 AND closed_ts>=? ORDER BY closed_ts",
                         (1 if real else 0, started or 0))
        daily: dict = {}
        for r in rows:
            d = time.strftime("%d.%m", time.localtime(r["closed_ts"]))
            daily[d] = daily.get(d, 0.0) + (r["pnl_sol"] or 0) * ((r["sol_usd_close"] or sol_usd) if sol_usd > 0 else 1.0)
        rets = [(r["pnl_sol"] or 0) / r["cost_sol"] * 100 for r in rows]
        trades = {"n": len(rows), "win": (sum(1 for x in rets if x > 0) / len(rets)) if rets else 0.0,
                  "pnl_usd": sum((r["pnl_sol"] or 0) * ((r["sol_usd_close"] or sol_usd) if sol_usd > 0 else 1.0) for r in rows),
                  "best": max(rets) if rets else 0.0, "worst": min(rets) if rets else 0.0}
        opens = []
        for p in self.db.open_positions("live"):
            if bool(p["real"]) != real:
                continue
            val = (p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]) + (p["realized_sol"] or 0)
            opens.append((str(p["symbol"] or "?")[:10], (val / p["cost_sol"] - 1) * 100 if p["cost_sol"] else 0.0))
        r = k.get("risk") or {}
        return {"mode": mode, "now": now, "started": started, "sol_usd": sol_usd, "cur": "$" if sol_usd > 0 else "SOL",
                "nav": k["nav"] * fx, "nav_sol": k["nav"], "profit": k["profit"] * fx, "profit_pct": k["profit_pct"],
                "invested": k["net_invested"] * fx, "withdrawn": k["withdrawn"] * fx,
                "dd_pct": k["drawdown_pct"], "day_pct": r.get("day_pct") or 0.0, "week_pct": r.get("week_pct") or 0.0,
                "curve": curve, "daily": list(daily.items()), "trades": trades, "open": opens,
                "size_usd": (r.get("size") or 0) * fx,
                "limits": {"day": self.cfg.risk.daily_loss_pct, "week": self.cfg.risk.weekly_loss_pct,
                           "dd_half": self.cfg.risk.dd_half_pct}}

    async def kasa_image(self, mode: str | None = None) -> bytes | None:
        try:
            from . import chart
            data = self.kasa_image_data(mode)
            return await asyncio.to_thread(chart.kasa_png, data)
        except Exception:  # noqa: BLE001
            log.exception("kasa görseli çizilemedi")
            return None

    def combo_image_data(self, hours: float = 24, tag: str | None = None) -> dict:
        """14 Ekim: Telegram'ın tek görseli (kasa + işlemler) için veri: kasa_image_data + açıklar + son 10 kapanan
        (yatırılan / dönen $) + son 24 saatin özeti (son kasa sıfırlamasından öncesi hariç) + yeni giriş engeli."""
        d = self.kasa_image_data()
        t = self.trades_image_data(max_open=50)
        real = self.engine.real_mode
        now = time.time()
        sol_usd = self._sol_usd_cached() or 0.0
        since = max(now - hours * 3600, self.ledger.started(self.engine.mode_key) or 0.0)
        pol_sql, pol = self._closed_policy()
        rows, n, wins, pnl, cost_t, back_t = [], 0, 0, 0.0, 0.0, 0.0
        for p in self.db.q("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE "
                           "p.book='live' AND p.status='closed' AND p.real=? AND p.cost_sol>0 AND p.closed_ts>=?"
                           + pol_sql + " ORDER BY p.closed_ts DESC", (1 if real else 0, since, *pol)):
            pfx = (p["sol_usd_close"] or sol_usd) if sol_usd > 0 else 1.0
            v = (p["pnl_sol"] or 0) * pfx
            c = p["cost_sol"] * pfx
            n, wins, pnl = n + 1, wins + (1 if (p["pnl_sol"] or 0) > 0 else 0), pnl + v
            cost_t, back_t = cost_t + c, back_t + c + v
            if len(rows) < 10:          # görselde son 10 işlem (özet sayılar 24 saatin hepsini sayar)
                legs, _ = self._sell_legs(p, pfx)
                rows.append({"sym": p["symbol"], "trader": p["handle"] or "?", "pct": (p["pnl_sol"] or 0) / p["cost_sol"] * 100,
                             "pnl": v, "cost": c, "back": c + v, "opened": p["opened_ts"], "closed": p["closed_ts"],
                             "dur_s": (p["closed_ts"] or now) - (p["opened_ts"] or now),
                             "reason": label(p["exit_reason"]), "legs": legs})
        k = self.kasa(self.engine.mode_key)
        blocked = "durduruldu" if self.cfg.paused else "kayıp kilidi" if k.get("dd_lock") else None
        d.update(open=t["open"], open_pnl=t["open_pnl"], blocked=blocked, tag=tag,
                 today={"n": n, "wins": wins, "pnl": pnl, "cost": cost_t, "back": back_t, "hours": hours, "rows": rows})
        return d

    async def combo_image(self, hours: float = 24, tag: str | None = None) -> bytes | None:
        try:
            from . import chart
            data = self.combo_image_data(hours, tag)
            return await asyncio.to_thread(chart.combo_png, data)
        except Exception:  # noqa: BLE001
            log.exception("birleşik görsel çizilemedi")
            return None

    async def tg_combo(self):
        """/durum, /kasa, /islemler: altyazısız tek görsel (14 Ekim, kullanıcı). Görsel çizilemezse kısa durum metni."""
        png = await self.combo_image()
        if png:
            return "", png
        return await self.status_brief(float(self.cfg.notify.status_minutes or 5), preview=True)

    def _mode_tag(self, real: bool | None = None) -> str:
        real = self.engine.real_mode if real is None else real
        return "CANLI" if real else "SİM"

    async def kasa_text(self) -> str:
        """/kasa: görselin altyazısı. Görselde olmayanlar: risk durumu, limitler, kumbara, en iyi / en kötü işlem."""
        mode = self.engine.mode_key
        real = mode == "live"
        k = self.kasa(mode)
        r = k.get("risk") or {}
        started = self.ledger.started(mode)
        rows = self.db.q("SELECT pnl_sol, cost_sol FROM positions WHERE book='live' AND status='closed' AND real=? "
                         "AND cost_sol>0 AND closed_ts>=?", (1 if real else 0, started or 0))
        rets = [(x["pnl_sol"] or 0) / x["cost_sol"] * 100 for x in rows]
        st = {"normal": "normal", "reduced": "tutar yarıya indi", "paused": "yeni giriş yok", "locked": "düşüş kilidi",
              "small": "kasa çok küçük"}.get(r.get("state") or "", "-")
        rk = self.cfg.risk
        lim = lambda v: "kapalı" if float(v or 0) >= 100 or not v else f"−{_n(v, 0)}%"  # noqa: E731
        L = [f"<b>Kasa</b> · {self._mode_tag(real)}"
             + (f" · {time.strftime('%d.%m %H:%M', time.localtime(started))}'den beri" if started else ""),
             f"Değer <b>{self.usd(k['nav'], False)}</b> ({_n(k['nav'], 3)} SOL)",
             f"Kâr / zarar <b>{self.usd(k['profit'])}</b> ({_pc(k['profit_pct'])}) · yatırılan {self.usd(k['net_invested'], False)}"
             + (f" · çekilen {self.usd(k['withdrawn'], False)}" if k["withdrawn"] else ""),
             f"Bugün {_pc(r.get('day_pct') or 0)} · bu hafta {_pc(r.get('week_pct') or 0)} · zirveden −{_n(k['drawdown_pct'], 1)}%",
             ""]
        if rows:
            L.append(f"<b>İşlemler</b> (kasa başından beri): {len(rows)} kapandı · %{sum(1 for x in rets if x > 0) / len(rets) * 100:.0f}"
                     f" kârlı · {self.usd(sum(x['pnl_sol'] or 0 for x in rows))} · en iyi {_pc(max(rets), 0)} · en kötü {_pc(min(rets), 0)}")
        else:
            L.append("<b>İşlemler</b>: kasa başından beri kapanan yok")
        L.append(f"<b>Risk</b>: {st} · işlem tutarı {self.usd(r.get('size') or 0, False)}"
                 + (f"\nEngel: {html.escape(r['block_tr'], quote=False)}" if r.get("block_tr") else ""))
        L.append(f"Limitler: günlük {lim(rk.daily_loss_pct)} · haftalık {lim(rk.weekly_loss_pct)} · zirveden "
                 f"−{_n(rk.dd_half_pct, 0)}% yarı tutar, −{_n(rk.dd_pause_pct, 0)}% kilit")
        v = k.get("vault") or {}
        L.append("Kumbara: " + (f"{v['address'][:4]}…{v['address'][-4:]}" + (" · otomatik aktarım açık" if v.get("ready")
                                                                          else " · 24 sa kilit") if v.get("address")
                              else "adres girilmedi (panel → Kasa)"))
        if k.get("dd_lock") or self.cfg.paused:
            L.append("\n<b>Yeni giriş yok</b> · açmak için /devam")
        return "\n".join(L)

    def _closed_policy(self) -> tuple[str, tuple]:
        """Kapanan listelerinde yalnız şimdiki sistem: kopya açıksa eski keşif/kanıt (exp:/prv:) işlemleri gizlenir
        (12 Ekim, kullanıcı isteği; DB'de ve CSV'de duruyorlar, kasa hesabı hepsini sayar)."""
        return (" AND p.policy=?", (kopyamod.POLICY,)) if self.engine.copy_on() else ("", ())

    def _sell_legs(self, p, fx: float) -> tuple[list[dict], float | None]:
        """Kısmi satış yapılmış pozisyonun satış dökümü (13 Ekim: "ne kadar satıldı, cüzdana ne geldi" açık yazılsın).
        Gerçek: txs'teki onaylı satışlar sırayla; SİM: yalnız toplam (realized_sol). Kısmi satış yoksa ([], None).
        legs [{kind tp|initial|partial|close|sum, mult, share (ilk token miktarının %'si), money, reason}], açıksa
        hâlâ tokende kalan pay (%)."""
        rows = []
        if p["real"]:
            for r in self.db.q("SELECT ctx, result FROM txs WHERE kind='sell' AND status='confirmed' AND applied=1 "
                               "AND position_id=? ORDER BY ts", (p["id"],)):
                try:
                    c, res = json.loads(r["ctx"] or "{}"), json.loads(r["result"] or "{}")
                except ValueError:
                    continue
                sol = res.get("sol_received") if res.get("sol_received") is not None else res.get("sol")
                rows.append((c, float(res.get("tokens") or 0), float(sol or 0)))
        is_open = p["status"] == "open"
        if not any((c.get("op") or "close") != "close" for c, _, _ in rows):
            if not rows and is_open and (p["realized_sol"] or 0) > 0:      # SİM: döküm yok, toplam
                return [{"kind": "sum", "money": p["realized_sol"] * fx}], None
            return [], None
        total = sum(t for _, t, _ in rows) + ((p["tokens"] or 0) if is_open else 0)
        kinds = {"copy_tp": "tp", "ladder": "tp", "initial": "initial", "partial": "partial"}
        legs = [{"kind": kinds.get(c.get("op") or "close", "close"), "mult": c.get("mult"),
                 "share": t / total * 100 if total > 0 else None, "money": sol * fx,
                 "reason": label(c.get("reason")) if c.get("reason") else ""} for c, t, sol in rows]
        rest = (p["tokens"] or 0) / total * 100 if is_open and total > 0 else None
        return legs, rest

    def trades_image_data(self, max_open: int = 8) -> dict:
        """chart.islemler_png için veri: açıklar (en çok 8) + son kapananlar (toplam satır ≤ 14, kapanan 4–8).
        13 Ekim: kapananlar yalnız son kasa sıfırlamasından (ledger.started) sonrası; özet de o andan beri hepsini sayar."""
        real = self.engine.real_mode
        now = time.time()
        sol_usd = self._sol_usd_cached() or 0.0
        fx = sol_usd if sol_usd > 0 else 1.0
        since = self.ledger.started(self.engine.mode_key) or 0.0
        opens = []
        for p in sorted((p for p in self.db.open_positions("live") if bool(p["real"]) == real),
                        key=lambda p: p["opened_ts"] or 0, reverse=True)[:max_open]:
            cost = p["cost_sol"] or 0
            val = (p["last_mark_sol"] if p["last_mark_sol"] is not None else cost) + (p["realized_sol"] or 0)
            t = self.db.trader(p["trader_id"])
            legs, rest = self._sell_legs(p, fx)
            opens.append({"sym": p["symbol"], "trader": t["handle"] if t else "?", "age_s": now - (p["opened_ts"] or now),
                          "pct": (val / cost - 1) * 100 if cost else 0.0, "pnl": (val - cost) * fx,
                          "legs": legs, "rest": rest, "cost": cost * fx})
        n_closed = max(4, min(8, 14 - len(opens)))
        pol_sql, pol = self._closed_policy()
        closed = []
        for p in self.db.q("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE "
                           "p.book='live' AND p.status='closed' AND p.real=? AND p.cost_sol>0 AND p.closed_ts>=?"
                           + pol_sql + " ORDER BY p.closed_ts DESC", (1 if real else 0, since, *pol)):
            pfx = (p["sol_usd_close"] or sol_usd) if sol_usd > 0 else 1.0
            c = {"sym": p["symbol"], "trader": p["handle"] or "?", "pct": (p["pnl_sol"] or 0) / p["cost_sol"] * 100,
                 "pnl": (p["pnl_sol"] or 0) * pfx}
            if len(closed) < n_closed:
                legs, _ = self._sell_legs(p, pfx)
                c.update(dur_s=(p["closed_ts"] or now) - (p["opened_ts"] or now), reason=label(p["exit_reason"]),
                         legs=legs, rest=None, cost=p["cost_sol"] * pfx,
                         back=(p["cost_sol"] + (p["pnl_sol"] or 0)) * pfx)
            closed.append(c)
        return {"mode": "live" if real else "sim", "now": now, "cur": "$" if sol_usd > 0 else "SOL", "since": since,
                "open": opens, "closed": closed[:n_closed], "open_pnl": sum(o["pnl"] for o in opens),
                "closed_n": len(closed), "closed_wins": sum(1 for c in closed if c["pct"] > 0),
                "closed_pnl": sum(c["pnl"] for c in closed)}

    async def trades_image(self) -> tuple[str, bytes | None]:
        """/islemler: görsel + kısa altyazı (kısmi satışların dökümü dahil). Görsel çizilemezse eski uzun metin gider."""
        try:
            from . import chart
            d = self.trades_image_data()
            png = await asyncio.to_thread(chart.islemler_png, d)
        except Exception:  # noqa: BLE001
            log.exception("işlemler görseli çizilemedi")
            return await self.trades_text(), None
        real = d["mode"] == "live"
        o = d["open"]
        M = lambda v, sign=True: chart._fmt_money(float(v or 0), d["cur"], sign)  # noqa: E731
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        L = [f"<b>İşlemler</b> · {self._mode_tag(real)}"]
        L.append(f"Açık {len(o)}" + (f" · şu an {M(d['open_pnl'])}" if o else ""))
        if d["closed_n"]:
            nw = d["closed_wins"]
            L.append(f"{chart.since_label(d['since'])}: {d['closed_n']} kapandı · {nw} kâr / {d['closed_n'] - nw} zarar · "
                     f"{M(d['closed_pnl'])}")
        elif d["since"]:
            L.append(f"{chart.since_label(d['since'])}: kapanan yok")
        legs = [x for x in o + d["closed"] if x.get("legs")]
        if legs:       # altyazı Telegram sınırını aşmasın (aşarsa ayrı metin mesajı giderdi); fazlası görselde
            L.append("")
            for x in legs:
                line = f"<b>{esc(chart._clean_sym(x['sym']))}</b>: {esc(chart.legs_text(x, M))}"
                if sum(len(t) + 1 for t in L) + len(line) > 950:
                    break
                L.append(line)
        return "\n".join(L), png

    async def trades_text(self) -> str:
        """/islemler yedek metni (görsel çizilemezse): açık pozisyonlar + son 10 kapanan (canlıda gerçek, SİM'de kâğıt)."""
        real = self.engine.real_mode
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        now = time.time()
        opens = [p for p in self.db.open_positions("live") if bool(p["real"]) == real]
        pol_sql, pol = self._closed_policy()
        L = [f"<b>İşlemler</b> · {self._mode_tag(real)}", ""]
        if opens:
            L.append(f"<b>Açık ({len(opens)})</b>")
            for p in opens[:10]:
                val = (p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]) + (p["realized_sol"] or 0)
                pct = (val / p["cost_sol"] - 1) * 100 if p["cost_sol"] else 0
                t = self.db.trader(p["trader_id"])
                L.append(f"{esc(p['symbol'])}  <b>{_pc(pct, 0)}</b> · {_dur(now - (p['opened_ts'] or now))}"
                         f" · {esc(t['handle'] if t else '?')}")
        else:
            L.append("Açık pozisyon yok.")
        rows = self.db.q("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE "
                         "p.book='live' AND p.status='closed' AND p.real=? AND p.cost_sol>0 AND p.closed_ts>=?" + pol_sql
                         + " ORDER BY p.closed_ts DESC LIMIT 10",
                         (1 if real else 0, self.ledger.started(self.engine.mode_key) or 0, *pol))
        if rows:
            L += ["", "<b>Son kapananlar</b> (son sıfırlamadan beri)"]
            for p in rows:
                pct = (p["pnl_sol"] or 0) / p["cost_sol"] * 100
                L.append(f"{esc(p['symbol'])}  <b>{self.usd(p['pnl_sol'] or 0)}</b> ({_pc(pct, 0)}) · "
                         f"{_dur((p['closed_ts'] or now) - (p['opened_ts'] or now))} · {esc(label(p['exit_reason']))}"
                         f" · {esc(p['handle'])}")
        return "\n".join(L)

    async def _tg_scout(self):
        if self.scout.running:
            return "<b>Havuz araştırması sürüyor</b>\nBitince sonuç gelecek."
        self._spawn_bg(self.scout.run("Telegram", force=True))
        return "<b>Havuz araştırması başladı</b>\nBirkaç dakika sürer; bitince sonuç gelecek."

    def _spawn_bg(self, coro):
        t = asyncio.create_task(coro)
        self._bg = getattr(self, "_bg", set())
        self._bg.add(t)
        t.add_done_callback(self._bg.discard)

    async def _tg_pause(self):
        self.cfg.update({"paused": True})
        self._state_cache = None
        return ("<b>Durduruldu</b>\nYeni giriş yapılmayacak; açık pozisyonlar yönetilmeye devam ediyor. "
                "Açmak için /devam")

    async def _tg_resume(self):
        return self.resume()

    def resume(self) -> str:
        """Durdurmayı ve düşüş kilidini kaldır. Kilit KONMUŞ modda zirve şimdiki birim değerine çekilir (aksi halde
        kilit 1 dk içinde yeniden konurdu)."""
        self.cfg.update({"paused": False})
        notes = []
        for m in ("live", "sim"):
            if not self.db.get_meta(f"dd_lock_{m}"):
                continue
            real = m == "live"
            u = self.ledger.units(m)
            if u > 0 and not (real and self.engine.wallet_balance is None):
                npu = self.nav_for(real) / u
                old = float(self.db.get_meta(f"hwm_{m}") or npu)
                self.db.set_meta(f"hwm_{m}", npu)
                notes.append(f"{'CANLI' if real else 'SİM'} düşüş kilidi kaldırıldı; zirve {_n(old, 3)} → {_n(npu, 3)}")
            self.db.set_meta(f"dd_lock_{m}", "")
        self._state_cache = None
        return "<b>Devam ediliyor</b>\nYeni girişler açık." + ("\n" + "\n".join(notes) if notes else "")

    async def _tg_help(self):
        from .telegram import COMMANDS
        d = dict(COMMANDS)
        grp = [("Bakış", ["durum"]), ("Kadro", ["kadro", "arastir"]),
               ("Rapor", ["rapor"]), ("Kontrol", ["dur", "devam"])]
        L = ["<b>Komutlar</b>"]
        for g, cs in grp:
            L += ["", f"<b>{g}</b>"] + [f"/{c} — {d[c]}" for c in cs if c in d]
        L += ["", "<b>Otomatik</b>",
              f"Her {_n(float(self.cfg.notify.status_minutes or 5), 0)} dk kasa + işlemler görseli (sessiz)",
              f"Her gün {int(self.cfg.notify.daily_hour or 21)}:00 günlük rapor · pazartesi haftalık rapor",
              "Gerçek alım, satış ve uyarılar anında"]
        return "\n".join(L)

    # ------------------------------------------------------------------ dolar biçimi
    def _sol_usd_cached(self) -> float:
        t, p = self.jup._sol
        return p or 0.0

    def usd(self, sol: float, sign: bool = True, sol_note: bool = False) -> str:
        """Türkçe biçim: +$1.234,56 / −$17,88; SOL fiyatı yoksa SOL."""
        p = self._sol_usd_cached()
        pre = ("+" if sol >= 0 else "−") if sign else ("−" if sol < 0 else "")
        if not p:
            return f"{pre}{_n(abs(sol), 4)} SOL"
        v = abs(sol * p)
        out = f"{pre}${_n(v, 2 if v < 1000 else 0)}"
        return out + (f" <i>({_n(sol, 3)} SOL)</i>" if sol_note else "")

    def quiet_now(self) -> bool:
        q = self.cfg.notify.quiet_hours or []
        if len(q) != 2:
            return False
        h = time.localtime().tm_hour
        a, b = int(q[0]), int(q[1])
        return a <= h < b if a < b else (h >= a or h < b)

    # ------------------------------------------------------------------ metinler
    async def report_text(self) -> str:
        """/rapor: tam durum (gerçek ve SİM kasa ayrı, sistem, cüzdan). Kadronun tamamı /kadro'da."""
        sol_usd = await self.jup.sol_usd() or 0
        real_mode = self.engine.real_mode
        L = [f"<b>Rapor</b> · {time.strftime('%d.%m.%Y %H:%M')}",
             f"{'Gerçek para' if real_mode else 'Simülasyon'}" + (f" · SOL ${_n(sol_usd, 2)}" if sol_usd else "")
             + (" · <b>durduruldu</b>" if self.cfg.paused else "")]
        if self.engine.copy_on():
            ok = [r for r in self.engine.kopya.roster() if r["state"] == kopyamod.ONAYLI]
            L += ["", "<b>Kopya</b>", self.kopya_line(),
                  "Kadro: " + (", ".join(html.escape(r["handle"], quote=False) for r in ok[:8]) + (f" +{len(ok) - 8}" if len(ok) > 8 else "")
                               if ok else "şartı geçen trader yok") + " · ayrıntı /kadro"]
        else:
            gb = brainmod.gate(self.db, self.engine.brain.since())
            L += ["", brainmod.gate_text(gb), self.brain_line(time.time() - 86400, long=True)]
        for mode in ("live", "sim"):
            if self.ledger.units(mode) <= 0:
                continue
            k = self.kasa(mode)
            rc = self.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl_sol),0) p, COALESCE(SUM(pnl_sol>0),0) w FROM positions "
                             "WHERE book='live' AND status='closed' AND real=? AND closed_ts>=?",
                             (1 if mode == "live" else 0, self.ledger.started(mode) or 0))
            L += ["", f"<b>{'Kasa' if mode == 'live' else 'SİM kasa'}</b> · {self.usd(k['nav'], False)} ({_n(k['nav'], 3)} SOL)",
                  f"Yatırılan {self.usd(k['net_invested'], False)} · kâr {self.usd(k['profit'])} ({_pc(k['profit_pct'])}) · "
                  f"zirveden {_dd(k['drawdown_pct'])}"
                  + (f" · {rc['n']} işlem, %{rc['w'] / rc['n'] * 100:.0f} kârlı" if rc["n"] else "")]
        pool = self.db.one("SELECT COUNT(*) c FROM traders WHERE active=1")["c"]
        L += ["", "<b>Sistem</b>", f"Havuz {pool} trader"]
        if self.wallet.exists():
            pub = self.wallet.pubkey
            bal = self.engine.wallet_balance
            L.append(f"Cüzdan {pub[:4]}…{pub[-4:]} · " + (f"{self.usd(bal, False)} ({_n(bal, 3)} SOL) nakit" if bal is not None
                                                        else "bakiye okunamadı")
                     + " · deneme işlemi " + ("tamam" if self.engine.live_ready() else "yapılmadı"))
        h = self.chain_health()
        L.append(f"Zincir {'bağlı' if h['connected'] else 'BAĞLI DEĞİL'}{' (YEDEK)' if h['fallback'] else ''} · {h['subs']} cüzdan"
                 + f" · RPC {_n(h['rpc_per_hour'], 0)}/sa" + self._rpc_month_note(h))
        return "\n".join(L)

    def pool_text(self) -> str:
        """/kadro: kopya kadrosu (onaylı trader'lar ve puanları) + havuz değişimi."""
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        pool = self.db.one("SELECT COUNT(*) c FROM traders WHERE active=1")["c"]
        rl = self.db.q("SELECT new FROM roster_log WHERE ts>=?", (time.time() - 86400,))
        add = sum(1 for x in rl if x["new"] == "gözlem")
        rem = sum(1 for x in rl if x["new"] == "çıkarıldı")
        names = {t["id"]: t["handle"] for t in self.db.traders()}
        board = [(names.get(tid, "?"), b) for tid, b in self.board().items() if (b.get("n") or 0) >= 3]
        board.sort(key=lambda kv: -(kv[1]["score"] or -9))
        head = f"Havuz {pool} trader izleniyor · son 24 sa +{add} / −{rem}"
        if self.engine.copy_on():
            return "\n".join(["<b>Kopya kadrosu</b>", esc(self.engine.kopya.roster_text(25)), "", self.kopya_line(),
                              head]).rstrip()
        L = [f"<b>Havuz</b> · {pool} trader · son 24 sa +{add} / −{rem}",
             "Kararı beyin verir (her sinyalde, duruma göre); havuzun işi beyne veri sağlamak.", "",
             esc(brainmod.proof_text((self.engine.brain.model or {}).get("proof") or {}, names, brainmod.proof_rules(self.cfg))),
             esc(brainmod.life_summary(self.engine.brain.life(), names)), esc(self.source_line())]
        if board:
            L += ["", "<b>Laboratuvar karnesi</b> (≥3 giriş, büzülmüş skor)"]
            L += [f"{esc(h)} · {b['n']} giriş · ort {_pc(b['mean'] * 100)} · skor {_pc(b['score'] * 100)}" for h, b in board[:5]]
            if len(board) > 5:
                L.append("…")
                L += [f"{esc(h)} · {b['n']} giriş · ort {_pc(b['mean'] * 100)} · skor {_pc(b['score'] * 100)}" for h, b in board[-3:]]
        return "\n".join(L)

    def source_line(self) -> str:
        """Kaynak kalitesi: hangi keşif kaynağı kanıtlı trader buluyor (scout.source_stats)."""
        st = scoutmod.source_stats(self.db, self.board(), self.engine.brain.life())
        if not st:
            return ""
        return "Kaynaklar: " + " · ".join(
            f"{k} {v['n']} ({v['proven']} kanıtlı" + (f", lab {_pc(v['mean'] * 100, 0)}" if v["mean"] is not None else "") + ")"
            for k, v in sorted(st.items(), key=lambda kv: -kv[1]["n"]))

    def board(self) -> dict:
        """scout.brain_board 60 sn önbellek."""
        c = getattr(self, "_board_cache", None)
        if c and time.time() - c[0] < 60:
            return c[1]
        b = scoutmod.brain_board(self.db, self.cfg)
        self._board_cache = (time.time(), b)
        return b

    async def status_brief(self, minutes: float = 30, preview: bool = False) -> str:
        """Kısa periyodik durum (kasa görselinin altyazısı). Görseldeki sayılar tekrar edilmez; burada olan:
        engel, kopya sonucu, açıklar, son X dk, sistem sağlığı."""
        now = time.time()
        since = now - minutes * 60
        k = self.kasa()
        real = self.engine.real_mode
        r = k.get("risk") or {}
        L = [f"<b>Durum</b> · {time.strftime('%H:%M')} · {self._mode_tag(real)}"
             + (" · DURDURULDU" if self.cfg.paused else "") + (" · düşüş kilidi" if k["dd_lock"] else ""),
             f"Kasa {self.usd(k['nav'], False)} · başlangıçtan {_pc(k['profit_pct'])} · bugün {_pc(r.get('day_pct') or 0)}"
             + (f" · zirveden {_dd(k['drawdown_pct'])}" if k["drawdown_pct"] >= 1 else "")]
        if r.get("block_tr"):
            L.append(f"<b>Yeni giriş engeli</b>: {html.escape(r['block_tr'], quote=False)}")
        started = self.ledger.started(self.engine.mode_key)
        rows = self.db.q("SELECT pnl_sol, cost_sol FROM positions WHERE book='live' AND status='closed' AND real=? AND "
                         "cost_sol>0 AND closed_ts>=?", (1 if real else 0, started or 0))
        g = brainmod.gate(self.db, self.engine.brain.since()) if not self.engine.copy_on() else None
        tag = "Gerçek" if real else "Keşif (SİM)"
        if self.engine.copy_on():
            L.append(self.kopya_line())
        elif rows:
            rets = [(x["pnl_sol"] or 0) / x["cost_sol"] for x in rows]
            L.append(f"{tag}: {len(rows)} işlem · işlem başı {_pc(sum(rets) / len(rets) * 100)} · "
                     f"%{sum(1 for x in rets if x > 0) / len(rets) * 100:.0f} kârlı · "
                     f"{self.usd(sum(x['pnl_sol'] or 0 for x in rows))} · ölçüt {g['n']}/{g['need']}")
        else:
            L.append(f"{tag}: henüz kapanan işlem yok · ölçüt {g['n']}/{g['need']}")
        lo = [p for p in self.db.open_positions("live") if bool(p["real"]) == real]
        if lo:
            parts = []
            for p in lo[:4]:
                val = (p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]) + (p["realized_sol"] or 0)
                pct = (val / p["cost_sol"] - 1) * 100 if p["cost_sol"] else 0
                parts.append(f"{html.escape(p['symbol'] or '?', quote=False)} {_pc(pct, 0)} ({_dur(now - (p['opened_ts'] or now))})")
            L.append(f"Açık ({len(lo)}): " + ", ".join(parts) + (" …" if len(lo) > 4 else ""))
        sig = self.db.one("SELECT COALESCE(SUM(side='buy'),0) b FROM signals WHERE received_ts>=?", (since,))["b"]
        opened = self.db.one("SELECT COUNT(*) c FROM signals WHERE side='buy' AND received_ts>=? AND brain_action='opened'",
                             (since,))["c"]
        lc = self.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl_sol),0) p FROM positions WHERE book='live' AND "
                         "status='closed' AND closed_ts>=? AND real=?", (since, 1 if real else 0))
        L.append(f"Son {_n(minutes, 0)} dk: {sig} sinyal → {opened} giriş"
                 + (f" · {lc['n']} kapanış {self.usd(lc['p'])}" if lc["n"] else ""))
        h = self.chain_health()
        j = self.jup.stats()
        prev = getattr(self, "_brief_prev", None)
        if not preview:
            self._brief_prev = {"limited": j["limited"]}
        d_lim = j["limited"] - prev["limited"] if prev else 0
        weak = h["catch_rate"] is not None and h["catch_rate"] < 90
        ok_sys = h["connected"] and not h["fallback"] and not d_lim and not weak
        L.append(("Sistem normal" if ok_sys else "<b>Sistem uyarısı</b>")
                 + f": zincir {'bağlı' if h['connected'] else 'BAĞLI DEĞİL'}"
                 + (" (YEDEK sunucu)" if h["fallback"] else "") + f" · {h['subs']} cüzdan"
                 + (f" · yakalama %{h['catch_rate']:.0f}" if weak else "")
                 + f" · RPC {_n(h['rpc_per_hour'], 0)}/sa" + self._rpc_month_note(h)
                 + (f" · Jupiter {d_lim}× sınır" if d_lim else ""))
        return "\n".join(L)

    async def daily_text(self) -> str:
        """Akşam raporu altyazısı (14 Ekim, sade): görselde olmayanlar - en iyi / en kötü işlem, kadro değişimi, sistem
        yalnız sorun varsa. Kasa ve 24 saat özeti görselde."""
        now = time.time()
        since = now - 86400
        real = self.engine.real_mode
        esc = lambda x: html.escape(str(x or "?").replace("\ufffd", ""), quote=False)  # noqa: E731
        L = [f"<b>Günlük rapor</b> · {time.strftime('%d.%m.%Y')}"]
        lv = self.db.q("SELECT p.pnl_sol, p.cost_sol, p.symbol FROM positions p WHERE p.book='live' AND "
                       "p.status='closed' AND p.closed_ts>=? AND p.real=? AND p.cost_sol>0", (since, 1 if real else 0))
        if len(lv) > 1:
            ret = lambda x: (x["pnl_sol"] or 0) / x["cost_sol"]  # noqa: E731
            best, worst = max(lv, key=ret), min(lv, key=ret)
            L.append(f"En iyi {esc(best['symbol'])} {_pc(ret(best) * 100, 0)} · en kötü {esc(worst['symbol'])} "
                     f"{_pc(ret(worst) * 100, 0)}")
        elif not lv:
            L.append("Son 24 saatte kapanan işlem yok")
        if self.engine.copy_on():
            lg = self.db.q("SELECT new FROM kopya_log WHERE ts>=?", (since,))
            n_ok = len(self.engine.kopya.approved_ids())
            ch = (f" · bugün +{sum(1 for x in lg if x['new'] == kopyamod.ONAYLI)} / "
                  f"−{sum(1 for x in lg if x['new'] == kopyamod.IZLENIYOR)}"
                  + (f" · {sum(1 for x in lg if x['new'] == kopyamod.ASKIDA)} askı"
                     if any(x["new"] == kopyamod.ASKIDA for x in lg) else "")) if lg else ""
            L.append(f"Kadro {n_ok} onaylı trader{ch}")
        h = self.chain_health()
        if not h["connected"] or h["fallback"]:
            L.append(f"<b>Sistem uyarısı</b>: zincir {'bağlı' if h['connected'] else 'BAĞLI DEĞİL'}"
                     + (" · yedek sunucu" if h["fallback"] else ""))
        return "\n".join(L)

    async def daily_text_old(self) -> str:
        """Eski uzun akşam raporu (kullanılmıyor; panel/önizleme için duruyor)."""
        now = time.time()
        since = now - 86400
        real = self.engine.real_mode
        esc = lambda x: html.escape(str(x or ""), quote=False)  # noqa: E731
        k = self.kasa()
        r = k.get("risk") or {}
        copy_on = self.engine.copy_on()
        gt = "" if copy_on else brainmod.gate_text(brainmod.gate(self.db, self.engine.brain.since()))
        L = [f"<b>Günlük rapor</b> · {time.strftime('%d.%m.%Y')} · {self._mode_tag(real)}",
             f"Kasa {self.usd(k['nav'], False)} · toplam {self.usd(k['profit'])} ({_pc(k['profit_pct'])})"
             f" · bugün {_pc(r.get('day_pct') or 0)}" + (f" · zirveden {_dd(k['drawdown_pct'])}" if k["drawdown_pct"] >= 1 else "")]
        lv = self.db.q("SELECT p.pnl_sol, p.cost_sol, p.symbol, t.handle FROM positions p JOIN traders t ON "
                       "t.id=p.trader_id WHERE p.book='live' AND p.status='closed' AND p.closed_ts>=? AND p.real=? "
                       "AND p.cost_sol>0", (since, 1 if real else 0))
        if lv:
            ret = lambda x: (x["pnl_sol"] or 0) / x["cost_sol"]  # noqa: E731
            best, worst = max(lv, key=ret), min(lv, key=ret)
            L.append(f"Son 24 saat: {len(lv)} işlem · {self.usd(sum(x['pnl_sol'] or 0 for x in lv))} · "
                     f"%{sum(1 for x in lv if ret(x) > 0) / len(lv) * 100:.0f} kârlı"
                     + (f" · en iyi {esc(best['symbol'])} {_pc(ret(best) * 100, 0)} · en kötü {esc(worst['symbol'])} "
                        f"{_pc(ret(worst) * 100, 0)}" if len(lv) > 1 else ""))
        else:
            L.append("Son 24 saat: işlem yok")
        if copy_on:
            L.append(self.kopya_line())
            lg = self.db.q("SELECT new FROM kopya_log WHERE ts>=?", (since,))
            if lg:
                L.append(f"Kadro bugün: +{sum(1 for x in lg if x['new'] == kopyamod.ONAYLI)} girdi, "
                         f"−{sum(1 for x in lg if x['new'] == kopyamod.IZLENIYOR)} çıktı, "
                         f"{sum(1 for x in lg if x['new'] == kopyamod.ASKIDA)} askı")
        else:
            L.append(gt[0].upper() + gt[1:] if gt else "")
            L.append(self.brain_line(since))
        rl = self.db.q("SELECT old, new FROM roster_log WHERE ts>=?", (since,))
        added = sum(1 for x in rl if x["new"] == "gözlem")
        removed = sum(1 for x in rl if x["new"] == "çıkarıldı")
        pool = self.db.one("SELECT COUNT(*) c FROM traders WHERE active=1")["c"]
        L.append(f"Havuz {pool} trader" + (f" · bugün +{added} / −{removed}" if added or removed else ""))
        lg = self.db.q("SELECT new FROM trader_life_log WHERE ts>=?", (since,))
        life = self.engine.brain.life()
        if not copy_on:
            L.append(f"Kanıtlı {sum(1 for x in life.values() if x['state'] == 'proven')} · askıda "
                     f"{sum(1 for x in life.values() if x['state'] == 'suspended')}"
                     + (f" · bugün +{sum(1 for x in lg if x['new'] == 'proven')} terfi / "
                        f"{sum(1 for x in lg if x['new'] == 'suspended')} askı" if lg else ""))
        h = self.chain_health()
        L.append(("Sistem normal" if h["connected"] and not h["fallback"] else "<b>Sistem uyarısı</b>") + ": zincir "
                 f"{'bağlı' if h['connected'] else 'BAĞLI DEĞİL'}{' (YEDEK)' if h['fallback'] else ''} · "
                 f"{h['subs']} cüzdan" + (f" · yakalama %{h['catch_rate']:.0f}" if h["catch_rate"] is not None else "")
                 + f" · RPC {_n(h['rpc_per_hour'], 0)}/sa" + self._rpc_month_note(h))
        return "\n".join(x for x in L if x != "")

    async def weekly_text(self) -> str:
        mode = self.engine.mode_key
        k = self.kasa(mode)
        since = time.time() - 7 * 86400
        w0 = self.ledger.npu_at(mode, since, k["npu"])
        c = self.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl_sol>0),0) w, COALESCE(SUM(pnl_sol),0) p, "
                        "COALESCE(SUM(fee_paid_sol),0) f FROM positions WHERE book='live' AND status='closed' AND "
                        "closed_ts>=? AND real=?", (since, 1 if mode == "live" else 0))
        sweeps = self.db.one("SELECT COALESCE(SUM(sol),0) s FROM cashflows WHERE mode=? AND kind='withdraw' AND ts>=?",
                             (mode, since))["s"]
        lines = [f"<b>Haftalık rapor</b> · {time.strftime('%d.%m', time.localtime(since))}–{time.strftime('%d.%m.%Y')}",
                 f"Kasa bu hafta {_pc((k['npu'] / w0 - 1) * 100 if w0 else 0)} · {c['n']} işlem, "
                 f"%{(c['w'] / c['n'] * 100) if c['n'] else 0:.0f} kârlı, {self.usd(c['p'])} · ücretler {self.usd(c['f'], False)}"]
        if sweeps:
            lines.append(f"Kumbaraya aktarılan {self.usd(sweeps, False)}")
        return "\n".join(lines)

    def brain_state(self) -> dict:
        """Panel her 3 sn sorar; ölçüt bootstrap'ı pahalı -> 30 sn önbellek."""
        c = getattr(self, "_bs_cache", None)
        if c and time.time() - c[0] < 30:
            return c[1]
        b = self.engine.brain
        s = b.summary()
        s["gate"] = brainmod.gate(self.db, b.since())
        s["gate_text"] = brainmod.gate_text(s["gate"])
        s["lab_counts"] = dict(self.engine.lab_counts)
        s["brain_counts"] = dict(self.engine.brain_counts)
        s["lab_stats"] = dict(self.engine.lab.counts)
        s["haircut"] = self.engine.lab.haircut(None)
        s["explore_on"] = self.engine.explore_on()
        names = {t["id"]: t["handle"] for t in self.db.traders()}
        pt = (b.model or {}).get("proof") or {}
        s["proof"] = [dict(p, handle=names.get(tid, tid)) for tid, p in pt.items()]
        s["proof_text"] = brainmod.proof_text(pt, names, brainmod.proof_rules(self.cfg))
        s["proven_only"] = bool(self.cfg.brain.proven_only)
        life = b.life()
        s["life"] = [dict(L, handle=names.get(tid, f"#{tid}")) for tid, L in life.items()]
        s["life_text"] = brainmod.life_summary(life, names) + "\n" + self.source_line()
        self._bs_cache = (time.time(), s)
        return s

    def brain_line(self, since: float, long: bool = False) -> str:
        b = self.engine.brain
        m = b.model or {}
        ok = {c: a for c, a in (m.get("best") or {}).items() if a}
        lab_new = self.db.one("SELECT COUNT(*) c FROM positions WHERE book='lab' AND opened_ts>=?", (since,))["c"]
        lab_open = self.db.one("SELECT COUNT(*) c FROM positions WHERE book='lab' AND status='open'")["c"]
        line = (f"Beyin: {len(brainmod.CELLS)} durumun {len(ok)}'{'ında' if len(ok) != 1 else 'inde'} kârlı yöntem var"
                f" · laboratuvar {lab_new} yeni giriş ({lab_open} açık) · {m.get('n', 0):,} sanal çıkış öğrenildi")
        if long and ok:
            line += "\n" + "\n".join(f"   • {html.escape(c, quote=False)}: {brainmod.ARM_TR[a]} (ort "
                                      f"{m['cells'][c][a]['mean'] * 100:+.1f}%, güven sınırı {m['cells'][c][a]['lcb'] * 100:+.1f}%)"
                                      for c, a in sorted(ok.items()))
        if long and self.engine.explore_on():
            line += "\n" + brainmod.explore_text(brainmod.book_stats(self.db, b.since(), brainmod.EXP_PREFIX))
        return line

    @staticmethod
    def _rpc_month_note(h: dict) -> str:
        month = (h.get("rpc_per_hour") or 0) * 24 * 30
        if month < 900_000:
            return ""
        return f" (≈{_n(month / 1e6, 1)}M/ay, Helius ücretsiz plan 1M)"

    # ------------------------------------------------------------------ rapor ve uyarı döngüleri
    async def report_loop(self):
        """Telegram düzeni: 30 dk durum (sessiz, görselli), açık işlem varken 10 dk işlemler görseli (sessiz),
        her akşam günlük rapor (görselli)."""
        while True:
            await asyncio.sleep(60)
            if not self.tg.enabled:
                continue
            now = time.time()
            lt = time.localtime(now)
            dh = self.cfg.notify.daily_hour
            dh = 21 if dh is None or dh == "" else int(dh)
            if lt.tm_hour == dh and now - float(self.db.get_meta("last_daily") or 0) > 20 * 3600:
                self.db.set_meta("last_daily", now)
                try:
                    from .review import build_review, save_review
                    text = await self.in_thread(build_review, self.db, 24, self.cfg)
                    path = await asyncio.to_thread(save_review, text)
                    log.info("günlük ayrıntılı rapor kaydedildi: %s", path.name)
                    await self.tg.send_photo(await self.combo_image(24, "GÜNLÜK RAPOR"), await self.daily_text())
                except Exception:  # noqa: BLE001
                    log.exception("günlük rapor hazırlanamadı")
                mins = float(self.cfg.notify.status_minutes or 0)   # aynı 5 dk diliminde ikinci görsel gitmesin
                if mins > 0:
                    self.db.set_meta("last_status_slot", int(now // (mins * 60)))
                self.db.set_meta("last_combo_ts", now)
                continue
            # 14 Ekim (kullanıcı): her X dk kasa + işlemler TEK görselde, altyazısız, sessiz. Boşta (açık pozisyon yok ve
            # son gönderimden beri kapanan yok) saatte bir. Eski 30 dk durum + 10 dk işlemler görseli bunun içinde.
            mins = float(self.cfg.notify.status_minutes or 0)
            if mins > 0:
                slot = int(now // (mins * 60))
                if str(slot) != (self.db.get_meta("last_status_slot") or "") and not self.quiet_now():
                    self.db.set_meta("last_status_slot", slot)
                    real = self.engine.real_mode
                    last = float(self.db.get_meta("last_combo_ts") or 0)
                    busy = any(bool(p["real"]) == real for p in self.db.open_positions("live")) or bool(self.db.one(
                        "SELECT 1 FROM positions WHERE book='live' AND status='closed' AND real=? AND closed_ts>=?",
                        (1 if real else 0, last)))
                    if busy or now - last >= 3600 - 30:
                        try:
                            png = await self.combo_image()
                            if png:
                                await self.tg.send_photo(png, "", silent=True)
                            else:
                                await self.tg.send(await self.status_brief(mins), silent=True)
                            self.db.set_meta("last_combo_ts", now)
                        except Exception:  # noqa: BLE001
                            log.exception("kasa + işlemler görseli gönderilemedi")

    async def alert_loop(self):
        """Gerçek hayattaki sorunları haber ver: kesinti sonrası açılış, zincir kopması, yedek sunucu, düşük bakiye."""
        last_alive = float(self.db.get_meta("alive_ts") or 0)
        down = time.time() - last_alive if last_alive else 0
        await asyncio.sleep(20)
        if self.cfg.notify.alerts and down > 180:
            await self.tg.send(f"<b>Bot yeniden başladı</b> · {down / 60:.0f} dk kapalıydı\n"
                               f"Bu sürede gelen alımlar kaçırıldı; açık pozisyonlar ve satışlar kontrol edildi.")
        flags: dict[str, float] = {}

        async def once(key: str, cond: bool, text: str, ok_text: str | None = None):
            if cond and key not in flags:
                flags[key] = time.time()
                await self.tg.send(text)
            elif not cond and key in flags:
                flags.pop(key)
                if ok_text:
                    await self.tg.send(ok_text)
        while True:
            self.db.set_meta("alive_ts", time.time())
            if self.cfg.notify.alerts:
                h = self.chain_health()
                ds = h["disconnected_since"]
                await once("ws", bool(ds and time.time() - ds > 120),
                           "<b>Zincir bağlantısı yok</b> · 2 dk\nİnternet ya da Helius sorunu olabilir.",
                           "<b>Zincir bağlantısı düzeldi</b>\nAradaki işlemler tarandı.")
                await once("fallback", bool(h["fallback"] or self.rpc.fallbacks_recent() >= 5),
                           "<b>Helius yanıt vermiyor</b>\nYedek sunucu kullanılıyor; Helius kotası dolmuş olabilir.",
                           "<b>Helius'a geri dönüldü</b>")
                stall = float(self.cfg.notify.stall_minutes or 0)
                if stall > 0 and time.time() - self.started > stall * 60:
                    last_sig = self.db.one("SELECT MAX(received_ts) t FROM signals")["t"] or 0
                    await once("stall", bool(h["connected"] and time.time() - last_sig > stall * 60),
                               f"<b>Sinyal yok</b> · {stall:g} dk\nZincir bağlı görünüyor; trader'lar sessiz ya da "
                               f"izleme takılmış olabilir.",
                               "<b>Sinyal akışı yeniden başladı</b>")
                errs = [e for e in list(LOGBUF) if e["lvl"] in ("ERROR", "CRITICAL") and e["t"] > time.time() - 600]
                await once("errors", len(errs) >= 5,
                           f"<b>Hata kaydı</b> · son 10 dk'da {len(errs)}\n<code>"
                           f"{html.escape((errs[-1]['msg'] if errs else '')[:300])}</code>", "<b>Hata kayıtları normale döndü</b>")
                js = self.jup.stats()
                jh = getattr(self, "_jup_hist", None)
                if jh is None:
                    jh = self._jup_hist = deque(maxlen=21)
                jh.append((time.time(), js["limited"], js["skipped"]))
                old = jh[0]
                # 14 Ekim: yalnız sunucunun reddettiği (429) istekler uyarı sebebi - alım/satış teklifini geciktirebilen tek
                # durum. "Atlanan" istekler laboratuvar ölçümleridir (gerçek işleme yol veren düşük öncelik), log'da kalır.
                # Düzeldi mesajı yok (her dalgada iki mesaj gidiyordu); 30 dk içinde tekrar uyarmaz.
                bad = js["limited"] - old[1] >= 10
                if bad and time.time() - flags.get("jupiter_ts", 0) > 1800:
                    flags["jupiter_ts"] = time.time()
                    await self.tg.send(f"<b>Jupiter istek sınırı</b> · son 10 dk'da {js['limited'] - old[1]} red\n"
                                       f"Alım/satış teklifleri birkaç saniye gecikebilir.")
                if js["skipped"] - old[2] >= 30 and time.time() - flags.get("jupiter_log", 0) > 600:
                    flags["jupiter_log"] = time.time()
                    log.info("Jupiter: son ~10 dk'da %d laboratuvar ölçümü sıra gelmediği için atlandı",
                             js["skipped"] - old[2])
                real_open = [p for p in self.db.open_positions("live") if p["real"]]
                if self.engine.wallet_balance is not None:
                    await once("nofee", bool(real_open) and self.engine.wallet_balance < 0.01,
                               f"<b>Satış ücreti için SOL yok</b> · {_n(self.engine.wallet_balance, 4)} SOL\n"
                               f"{len(real_open)} açık pozisyon satılamaz. Bot cüzdanına en az 0,02 SOL gönderin.",
                               "<b>Satış ücreti için SOL yeterli</b>")
                if self.cfg.mode == "live" and self.engine.wallet_balance is not None:
                    low = self.engine.wallet_balance < float(self.cfg.live.reserve_sol) + (self.engine.trade_size() or 0.05)
                    await once("low", low, f"<b>Cüzdan bakiyesi düşük</b> · {_n(self.engine.wallet_balance, 4)} SOL\n"
                                           "Yeni giriş yapılamıyor.")
            await asyncio.sleep(30)

    # ------------------------------------------------------------------ panel verisi
    async def in_thread(self, fn, *args):
        """İş parçacığında, KENDİ veritabanı bağlantısıyla çalıştır (ana bağlantı ve olay döngüsü kilitlenmez)."""
        def work():
            with self.db.thread_conn():
                return fn(*args)
        return await asyncio.to_thread(work)

    async def bg_cached(self, name: str, fn, ttl: float):
        """Ağır panel verisi: ilk seferde iş parçacığında hesaplanıp beklenir; sonra süresi dolunca arka planda yenilenir
        (panel bu arada son veriyi görür). Olay döngüsü hiç bloke olmaz."""
        cache = self.__dict__.setdefault("_bgc", {})
        running = self.__dict__.setdefault("_bgr", set())
        c = cache.get(name)
        if c is None:
            val = await self.in_thread(fn)
            cache[name] = (time.time(), val)
            return val
        if time.time() - c[0] > ttl and name not in running:
            running.add(name)

            async def refresh():
                try:
                    cache[name] = (time.time(), await self.in_thread(fn))
                except Exception:  # noqa: BLE001
                    log.exception("panel verisi (%s) hesaplanamadı", name)
                finally:
                    running.discard(name)
            self._spawn_bg(refresh())
        return c[1]

    def trader_rows(self) -> list[dict]:
        """Havuz tablosu (30 sn önbellek): profil + laboratuvar karnesi + çıkarılma durumu."""
        c = getattr(self, "_rows_cache", None)
        if c and time.time() - c[0] < 30:
            return c[1]
        profiles = prof.profiles(self.db)
        board = self.board()
        now = time.time()
        pend = {r["id"]: r for r in scoutmod.removal_candidates(self.db, self.cfg, now)}
        out = []
        for t in self.db.traders():
            b = board.get(t["id"]) or {}
            st = ("çıkarılacak: " + scoutmod.CODE_TR.get(pend[t["id"]]["code"], pend[t["id"]]["code"]) if t["id"] in pend
                  else ("korumada (yeni)" if scoutmod.protected(t, self.cfg, now) else ""))
            out.append({"id": t["id"], "handle": t["handle"] or short(t["wallet"]), "wallet": t["wallet"],
                        "source": t["source"], "added": t["added_ts"], "profile": profiles.get(t["id"]),
                        "board": {k: b.get(k) for k in ("legs_day", "legs", "rate", "lab", "n", "mean", "score", "exp_n", "exp_pnl")},
                        "status": st, "why": pend[t["id"]]["reason"] if t["id"] in pend else ""})
        out.sort(key=lambda r: -((r["board"].get("score") or -9)))
        self._rows_cache = (time.time(), out)
        return out

    # ------------------------------------------------------------------ kasa (fon muhasebesi) ve kumbara
    def nav_for(self, real: bool) -> float:
        if real:
            return (self.engine.wallet_balance or 0) + self.engine.open_marks(True)
        return self.db.live_cash(float(self.cfg.live.start_balance_sol), self.engine.sim_since()) + self.engine.open_marks(False)

    def vault(self) -> dict:
        addr = self.db.get_meta("vault_address") or ""
        ts = float(self.db.get_meta("vault_set_ts") or 0)
        unlock = ts + float(self.cfg.vault.address_lock_hours) * 3600 if addr else None
        return {"address": addr, "set_ts": ts or None, "unlock_ts": unlock, "ready": bool(addr) and time.time() >= (unlock or 0)}

    def kasa(self, mode: str | None = None) -> dict:
        mode = mode or self.engine.mode_key
        real = mode == "live"
        nav = self.nav_for(real)
        u = self.ledger.units(mode)
        npu = nav / u if u > 0 else 1.0
        hwm = self.ledger.peak(mode, npu)
        d = self.engine.risk(copy=self.engine.copy_on()) if mode == self.engine.mode_key else None
        inv = self.ledger.net_invested(mode)
        return {"mode": mode, "nav": nav, "units": u, "npu": npu, "hwm": hwm,
                "drawdown_pct": max(0.0, (1 - npu / hwm) * 100) if hwm and nav >= EMPTY_NAV_SOL else 0.0,
                "net_invested": inv, "withdrawn": self.ledger.withdrawn(mode), "profit": nav - inv,
                "profit_pct": (npu - 1) * 100, "dd_lock": bool(self.db.get_meta(f"dd_lock_{mode}")),
                "deposits": self.ledger.deposits(mode),
                "sweeps_done": [x for x in (self.db.get_meta(f"sweeps_done_{mode}") or "").split(",") if x],
                "risk": None if d is None else {"size": d.size, "raw": d.raw, "block": d.block,
                                                "block_tr": label(d.block) if d.block else None, "state": d.state,
                                                "day_pct": d.day_pct, "week_pct": d.week_pct, "notes": d.notes},
                "vault": self.vault()}

    async def _sigs_since(self, pub: str, last: str | None, cap_pages: int = 20) -> list[dict]:
        out, before = [], None
        for _ in range(cap_pages):
            opts = {"limit": 100, "commitment": "confirmed", **({"until": last} if last else {}),
                    **({"before": before} if before else {})}
            page = await self.rpc.call("getSignaturesForAddress", [pub, opts]) or []
            out += page
            if len(page) < 100:
                break
            before = page[-1]["signature"]
        return out

    async def scan_flows(self):
        """Bot cüzdanına dışarıdan gelen/giden SOL'u bul: para yatırma/çekme olarak kasaya işle (pay ver/iade et)."""
        if not self.wallet.exists():
            return
        pub = self.wallet.pubkey
        last = self.db.get_meta("flow_last_sig")
        if not self.db.one("SELECT 1 FROM cashflows WHERE mode='live' LIMIT 1"):
            a = await self.rpc.call("getSignaturesForAddress", [pub, {"limit": 1, "commitment": "confirmed"}]) or []
            bal = await self.ex.balance_sol()
            b = await self.rpc.call("getSignaturesForAddress", [pub, {"limit": 1, "commitment": "confirmed"}]) or []
            if (a[0]["signature"] if a else "") != (b[0]["signature"] if b else "") or bal is None:
                return
            self.engine.wallet_balance = bal
            nav = self.nav_for(True)
            if nav >= EMPTY_NAV_SOL:
                self.ledger.reset("live", nav, "ilk bakiye")
                self.db.set_meta("flow_last_sig", b[0]["signature"] if b else "")
                px = await self.jup.sol_usd() or 0
                await self.tg.send("<b>Kasa başladı</b> · " + (f"${_n(nav * px, 2)}" if px else f"{_n(nav, 4)} SOL")
                                   + f"\n{_n(nav, 4)} SOL başlangıç olarak kaydedildi.")
            return
        sigs = await self._sigs_since(pub, last)
        if not sigs:
            return
        journal = {r["sig"]: r for r in self.db.q("SELECT sig, kind, ctx, status FROM txs WHERE sig IN (%s)" %
                                                  ",".join("?" * len(sigs)), [x["signature"] for x in sigs])}
        sol_usd = await self.jup.sol_usd()
        stuck = self.__dict__.setdefault("_flow_stuck", {})
        for x in reversed(sigs):
            sig = x["signature"]
            j = journal.get(sig)
            if not x.get("err") and not (j and j["kind"] != "withdraw"):
                tx = await self.rpc.get_tx(sig, tries=3)
                if tx is None:
                    first = stuck.setdefault(sig, time.time())
                    if time.time() - first < 30 * 60:
                        return
                    stuck.pop(sig, None)
                    log.error("kasa: işlem 30 dk okunamadı, atlandı: %s", sig)
                    await self.tg.send(f"<b>Kasa uyarısı</b> · işlem okunamadı\n<code>{sig[:16]}…</code> 30 dk'dır "
                                       f"okunamadı, atlandı. Para yatırma/çekme ise kasada eksik görünebilir.")
                else:
                    stuck.pop(sig, None)
                    amt = classify_flow(tx, pub)
                    if amt is not None:
                        nav_after = self.nav_for(True)
                        kind = "deposit" if amt > 0 else "withdraw"
                        if self.ledger.record("live", kind, abs(amt), max(0.0, nav_after - amt), sig, sol_usd,
                                              "bot (kumbara)" if j else "dışarıdan"):
                            await self.tg.send(f"<b>{'Para yatırıldı' if amt > 0 else 'Para çekildi'}</b> · "
                                               + (f"${_n(abs(amt) * sol_usd, 2)}" if sol_usd else f"{_n(abs(amt), 4)} SOL")
                                               + f"\n{_n(abs(amt), 4)} SOL · kâr/zarar hesabını etkilemez.")
            self.db.set_meta("flow_last_sig", sig)

    async def maybe_sweep(self):
        """Kumbara: ana parayı ve kârın bir kısmını otomatik olarak kendi ana cüzdanına aktar (sadece CANLI)."""
        v = self.vault()
        if not (self.engine.real_mode and self.cfg.vault.auto_sweep and v["ready"]):
            return
        if self.ex.inflight or self.engine.pending_tx_mints() or self.db.one(
                "SELECT 1 FROM txs WHERE kind='withdraw' AND status IN ('sending','unknown')"):
            return
        k = self.kasa("live")
        done = (self.db.get_meta("sweeps_done_live") or "").split(",")
        dec = sweep_decision(k["nav"], self.ledger.deposits("live"), done, self.engine.wallet_balance or 0,
                             float(self.cfg.live.reserve_sol), self.cfg.vault, self.cfg.risk)
        if not dec:
            return
        amt, why = dec
        r = await self.ex.transfer_sol(v["address"], amt, why)
        if r["status"] == "confirmed":
            if why.startswith("m"):
                self.db.set_meta("sweeps_done_live", ",".join([x for x in done if x] + [why]))
            ms = self.cfg.vault.milestones or []
            msg = (f"Kasa yatırılanın {ms[int(why[1:])][0]} katına ulaştı; kasanın %{ms[int(why[1:])][1]}'i kenara alındı."
                   if why.startswith("m") else "Kasa çalışma sermayesini aştı; fazlası kenara alındı.")
            await self.tg.send(f"<b>Kumbaraya aktarıldı</b> · {self.usd(amt, False)} → {short(v['address'])}\n{msg}")
            self.engine.wallet_balance = await self.ex.balance_sol()
            await self.scan_flows()

    _bal_ts = 0.0
    _flow_bal = None
    _flow_ts = 0.0

    async def ledger_loop(self):
        """Her dakika: kasa başlangıcı, para giriş/çıkışları, zirve, 10 dk'da bir geçmiş kaydı, kumbara."""
        last_snap = 0.0
        while True:
            await asyncio.sleep(60)
            try:
                sim_nav = self.nav_for(False)
                self.ledger.ensure_started("sim", sim_nav)
                if self.wallet.exists():
                    hot = self._wallet_hot()
                    if time.time() - self._bal_ts > (50 if hot else 110):
                        self.engine.wallet_balance = await self.ex.balance_sol()
                        self._bal_ts = time.time()
                    bal = self.engine.wallet_balance
                    # 15 Ekim: her dakika değil (Helius kredisi): bakiye değiştiyse en çok 2 dk'da bir, en geç 10 dk
                    since = time.time() - self._flow_ts
                    if (bal != self._flow_bal and since >= 120) or since >= 600:
                        await self.scan_flows()
                        self._flow_bal, self._flow_ts = bal, time.time()
                for mode, nav in (("sim", sim_nav), ("live", self.nav_for(True) if self.wallet.exists() else 0)):
                    if self.ledger.units(mode) > 0 and nav >= EMPTY_NAV_SOL and (
                            mode == "sim" or self.engine.wallet_balance is not None):
                        self.ledger.hwm(mode, nav / self.ledger.units(mode))
                self.engine.latch_drawdown()
                if time.time() - last_snap >= 600:
                    last_snap = time.time()
                    sol_usd = await self.jup.sol_usd()
                    self.ledger.snapshot("sim", sim_nav, sol_usd)
                    if self.wallet.exists() and self.ledger.units("live") > 0:
                        self.ledger.snapshot("live", self.nav_for(True), sol_usd)
                await self.maybe_sweep()
            except RpcError as e:              # ağ / sağlayıcı kesintisi: bir sonraki turda tekrar (hata değil)
                log.warning("kasa döngüsü: RPC cevap vermedi (%s), sonraki turda tekrar", str(e)[:80])
            except Exception:  # noqa: BLE001
                log.exception("kasa döngüsü hatası")

    async def weekly_loop(self):
        """Haftalık rapor (Pazartesi 09:00 sonrası) + günlük veritabanı yedeği."""
        while True:
            await asyncio.sleep(300)
            now = time.time()
            try:
                if now - float(self.db.get_meta("last_backup") or 0) > 86400:
                    await asyncio.to_thread(self.backup_db)
                    self.db.set_meta("last_backup", now)
                lt = time.localtime(now)
                if lt.tm_wday == 0 and lt.tm_hour >= 9 and now - float(self.db.get_meta("last_weekly") or 0) > 3 * 86400:
                    self.db.set_meta("last_weekly", now)
                    await self.tg.send_photo(await self.combo_image(7 * 24, "HAFTALIK RAPOR"), await self.weekly_text())
            except Exception:  # noqa: BLE001
                log.exception("haftalık döngü hatası")

    async def profile_loop(self):
        """30 dakikada bir: izlenen trader'ların profili (hesap iş parçacığında)."""
        await asyncio.sleep(180)
        while True:
            try:
                pc = self.cfg.profile
                mints = await self.in_thread(prof.window_mints, self.db, float(pc.window_days))
                await prof.ensure_meta(self.db, self.jup, self.cfg.jup_base, mints)

                def work():
                    db2 = DB(DATA / "fomokiller.db")
                    try:
                        return prof.compute_profiles(db2, self.cfg)
                    finally:
                        db2.db.close()
                res = await asyncio.to_thread(work)
                log.info("Trader profilleri güncellendi: %d trader (%s)", len(res), ", ".join(
                    f"{prof.VERDICT_TR[v]} {n}" for v, n in Counter(p["verdict"] for p in res.values()).most_common()))
                self._state_cache = None
            except Exception:  # noqa: BLE001
                log.exception("trader profili hatası")
            await asyncio.sleep(1800)

    def backup_db(self):
        import sqlite3
        folder = DATA / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / f"fomokiller-{time.strftime('%Y%m%d')}.db"
        with sqlite3.connect(str(DATA / "fomokiller.db")) as src, sqlite3.connect(str(dest)) as d:
            src.backup(d)
        for old in sorted(folder.glob("fomokiller-2*.db"))[:-7]:
            try:
                old.unlink()
            except OSError:
                pass
        log.info("Günlük yedek alındı: %s", dest.name)

    async def summary(self) -> dict:
        cfg = self.cfg
        sol_usd = await self.jup.sol_usd() or 0
        real = self.engine.real_mode
        open_val = self.engine.open_marks(real)
        if real:
            cash = self.engine.wallet_balance or 0
            equity = cash + open_val
            base = float(self.db.get_meta("live_start_balance") or equity or 1)
        else:
            cash = self.db.live_cash(float(cfg.live.start_balance_sol), self.engine.sim_since())
            equity, base = cash + open_val, float(cfg.live.start_balance_sol)
        return {
            "mode": cfg.mode, "paused": cfg.paused, "sol_usd": sol_usd, "real": real,
            "equity_sol": equity, "equity_usd": equity * sol_usd, "cash_sol": cash, "open_value_sol": open_val,
            "pnl_sol": equity - base, "pnl_pct": (equity / base - 1) * 100 if base else 0,
            # 12 Ekim: kasa sıfırlandıysa "bugün" sıfırlamadan sonrasını sayar (risk tarafı gibi: ledger.started)
            "today_sol": self.db.live_today_pnl(max(local_midnight(), self.ledger.started(self.engine.mode_key)), real),
            "open_live": len([p for p in self.db.open_positions("live") if bool(p["real"]) == real]),
            "size_sol": self.engine.trade_size(), "pool_n": len(self.db.traders()),
            "health": self.chain_health(), "uptime": time.time() - self.started,
        }

    def position_rows(self, status: str = "open", limit: int = 100, real: bool | None = None,
                      policy: str | None = None) -> list[dict]:
        """real / policy verilirse yalnız o defter (12 Ekim: İşlemler sekmesinde kapananlar = yalnız kopya sistemi)."""
        where, args = "p.book='live' AND p.status=?", [status]
        if real is not None:
            where += " AND p.real=?"
            args.append(1 if real else 0)
        if policy is not None:
            where += " AND p.policy=?"
            args.append(policy)
        rows = self.db.q(f"SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE {where} "
                         f"ORDER BY {'p.opened_ts' if status == 'open' else 'p.closed_ts'} DESC LIMIT ?", (*args, limit))
        out = []
        for p in rows:
            if status == "open":
                val = (p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]) + (p["realized_sol"] or 0)
                pnl = val - p["cost_sol"]
            else:
                pnl = p["pnl_sol"] or 0
            arm = brainmod.arm_of(p["policy"])
            if p["policy"] == kopyamod.POLICY:
                lab = "🤝 kopya" + (f" · {int(p['ladder_done'])} kâr kademesi alındı" if p["ladder_done"] else "")
            else:
                lab = brainmod.ARM_TR.get(arm or "", p["policy"] or "")
            out.append({"id": p["id"], "trader": p["handle"], "symbol": p["symbol"], "mint": p["mint"],
                        "cost": p["cost_sol"], "pnl": pnl, "pct": pnl / p["cost_sol"] * 100 if p["cost_sol"] else 0,
                        "opened": p["opened_ts"], "closed": p["closed_ts"], "reason": label(p["exit_reason"]),
                        "arm": lab, "explore": str(p["policy"] or "").startswith("exp:"),
                        "chase": p["chase_pct"], "latency": p["latency"], "real": bool(p["real"]),
                        "failing": bool(p["fail_count"]), "maxr": p["max_ratio"], "order_usd": p["order_usd"]})
        return out

    def lab_copy_rows(self, limit: int = 60) -> dict:
        """Değerlendirme sekmesi: laboratuvarın 'copy' kolu (canlı kopya kuralının kâğıt üzerinde tüm havuza
        uygulanışı). Biten son `limit` işlem + özet (ortalama, kârlı oranı, açık sayısı)."""
        rows = self.db.q("SELECT p.id, p.symbol, p.opened_ts, p.chase_pct, t.handle, a.ret, a.exit_ts, a.reason "
                         "FROM lab_arms a JOIN positions p ON p.id=a.pid LEFT JOIN traders t ON t.id=p.trader_id "
                         "WHERE a.arm='copy' AND a.done=1 AND a.ret IS NOT NULL ORDER BY a.exit_ts DESC LIMIT ?", (limit,))
        agg = self.db.one("SELECT COUNT(*) n, AVG(ret) m, SUM(ret>0) w FROM lab_arms WHERE arm='copy' AND done=1 "
                          "AND ret IS NOT NULL") or {}
        n_open = (self.db.one("SELECT COUNT(*) n FROM lab_arms WHERE arm='copy' AND done=0") or {"n": 0})["n"]
        n = agg["n"] if agg else 0
        # 12 Ekim: v8 merdiveni (copy15) ile v7 (copy) AYNI girişlerde - ikisi de bitmiş pozisyonlar
        cmp = self.db.one("SELECT COUNT(*) n, AVG(a.ret) old, AVG(b.ret) new FROM lab_arms a JOIN lab_arms b ON b.pid=a.pid "
                          "AND b.arm='copy15' WHERE a.arm='copy' AND a.done=1 AND b.done=1 AND a.ret IS NOT NULL "
                          "AND b.ret IS NOT NULL")
        cmp = dict(cmp) if cmp else {}
        # v8 %50 stop vs %30 stop, aynı girişler
        c2 = self.db.one("SELECT COUNT(*) n, AVG(a.ret) s50, AVG(b.ret) s30 FROM lab_arms a JOIN lab_arms b ON b.pid=a.pid "
                         "AND b.arm='copy15s30' WHERE a.arm='copy15' AND a.done=1 AND b.done=1 AND a.ret IS NOT NULL "
                         "AND b.ret IS NOT NULL")
        cmp.update({"n_stop": (c2["n"] if c2 else 0) or 0, "s50": c2["s50"] if c2 else None,
                    "s30": c2["s30"] if c2 else None})
        return {"n": n, "mean": agg["m"] if n else None, "win": (agg["w"] or 0) / n if n else None, "open": n_open,
                "cmp": {"n": cmp.get("n") or 0, "old": cmp.get("old"), "new": cmp.get("new"),
                        "n_stop": cmp.get("n_stop") or 0, "s50": cmp.get("s50"), "s30": cmp.get("s30")},
                "rows": [{"id": r["id"], "trader": r["handle"], "symbol": r["symbol"], "pct": (r["ret"] or 0) * 100,
                          "opened": r["opened_ts"], "closed": r["exit_ts"], "reason": label(r["reason"]),
                          "chase": r["chase_pct"]} for r in rows]}

    def recent_signals(self, limit: int = 80) -> list[dict]:
        rows = self.db.q("SELECT s.*, t.handle FROM signals s LEFT JOIN traders t ON t.id=s.trader_id "
                         "ORDER BY s.id DESC LIMIT ?", (limit,))
        ids = [r["id"] for r in rows]
        lab = {r["signal_id"] for r in self.db.q(
            f"SELECT signal_id FROM positions WHERE book='lab' AND signal_id IN ({','.join('?' * len(ids))})", ids)} if ids else set()
        return [{"id": r["id"], "ts": r["received_ts"], "trader": r["handle"], "side": r["side"], "symbol": r["symbol"],
                 "brain": r["brain_action"], "brain_reason": label(r["brain_reason"]) if r["brain_reason"] else "",
                 "brain_arm": ("kopya" if r["brain_arm"] == kopyamod.POLICY else brainmod.ARM_TR.get(r["brain_arm"] or "", ""))
                 if r["brain_action"] == "opened" else "",
                 "cell": brainmod.cell_of(r["usd"], r["age_min"]) if r["side"] == "buy" else "", "lab": r["id"] in lab,
                 "usd": r["usd"], "lag": r["lag"], "source": r["source"], "chase": r["chase_pct"], "consensus": r["consensus"]}
                for r in rows]

    # ------------------------------------------------------------------ arka plan
    async def settings_loop(self):
        known = {t["wallet"] for t in self.db.traders()}
        while True:
            await asyncio.sleep(2)
            changed = self.cfg.reload_if_changed()
            if changed:
                log.info("Ayarlar yeniden yüklendi (%s)", ", ".join(sorted(changed)))
                if "system" in changed:
                    keep_awake(True, bool(self.cfg.system.keep_display_on))
                self._state_cache = None
                if changed & {"keys", "endpoints", "web"}:
                    log.info("Bağlantı ayarı değişti - çekirdek yeniden başlatılıyor")
                    self.exit_code = 3
                    self.stop_event.set()
                    return
            now = {t["wallet"] for t in self.db.traders()}
            if now != known:
                known = now
                self.sync_wallets()

    def _wallet_hot(self) -> bool:
        if self.cfg.mode == "live" or self.ex.inflight:
            return True
        return bool(self.db.one("SELECT 1 FROM positions WHERE status='open' AND real=1 LIMIT 1")
                    or self.db.one("SELECT 1 FROM txs WHERE status IN ('sending','unknown') LIMIT 1"))

    async def wallet_loop(self):
        while True:
            hot = True
            try:
                hot = self._wallet_hot()
                if self.wallet.exists():
                    self.engine.wallet_balance = await self.ex.balance_sol()
                    self._bal_ts = time.time()
            except Exception:  # noqa: BLE001
                pass
            busy = False
            try:
                busy = bool(self.ex.inflight) or bool(self.db.one("SELECT 1 FROM txs WHERE status IN ('sending','unknown') LIMIT 1"))
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep((20 if busy else 60) if hot else 120)

    async def run(self):
        self.seed()
        self.sync_wallets()
        self.db.x("UPDATE signals SET brain_action='interrupted' WHERE brain_action IS NULL AND side='buy' AND received_ts<?",
                  (time.time() - 60,))
        if self.wallet.exists():
            try:
                self.engine.wallet_balance = await self.ex.balance_sol()
            except Exception:  # noqa: BLE001
                log.warning("açılışta cüzdan bakiyesi okunamadı; okunana kadar yeni gerçek giriş yapılmaz")
        runner = web.AppRunner(make_web(self), access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", int(self.cfg.web.port)).start()
        log.info("FomoKiller v7 (kopya) çalışıyor · panel http://127.0.0.1:%s · mod: %s · RPC: %s · Jupiter: %s%s · işlem tutarı "
                 "%.3f SOL", self.cfg.web.port, self.cfg.mode, "Helius" if "helius" in self.cfg.rpc_http else "genel",
                 self.cfg.jup_base.replace("https://", ""), " (anahtarlı)" if self.cfg.jup_headers else " (anahtarsız)",
                 self.engine.trade_size())
        tasks = [asyncio.create_task(c) for c in (
            self.consume(), self.watcher.run(), self.feed.run(), self.engine.monitor_loop(), self.poolwatch.run(),
            self.engine.missed_sell_loop(), self.engine.reconcile_loop(), self.tg.run(), self.report_loop(),
            self.alert_loop(), self.settings_loop(), self.wallet_loop(), self.ledger_loop(), self.weekly_loop(),
            self.paths.loop(), self.profile_loop(), self.scout.loop(), self.brain_loop(), self.kopya_loop(),
            self.engine.lab_loop(), self.flow.run(), self.flow.live_run(self.engine.on_sell_pressure),
            self.engine.sweep_loop(), self.wallet_split_loop(), self.loop_lag_loop(),
            *([self.watcher2.run()] if self.watcher2 is not None else []),
            self.measure.loop(), self.analysis_loop())]
        if self.wallet.exists():
            try:
                self.engine.wallet_balance = await self.ex.balance_sol()
                await self.engine.reconcile_once()
            except Exception:  # noqa: BLE001
                log.exception("açılış mutabakatı başarısız")
        self.ready.set()
        await self.stop_event.wait()
        for t in tasks:
            t.cancel()
        await runner.cleanup()
        for c in (self.jup.aclose(), self.api.aclose(), self.tg.aclose(), self.engine.http.aclose(), self.paths.aclose()):
            try:
                await c
            except Exception:  # noqa: BLE001
                pass


def set_autostart(on: bool) -> bool:
    if not on:
        try:
            STARTUP_LNK.unlink()
        except FileNotFoundError:
            pass
        return False
    pyw = Path(sys.executable).with_name("pythonw.exe")
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');$s.TargetPath='{t}';"
          "$s.Arguments='\"{a}\"';$s.WorkingDirectory='{w}';$s.WindowStyle=7;$s.Save()").format(
        lnk=STARTUP_LNK, t=pyw, a=ROOT / "supervisor.py", w=ROOT)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=30,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return STARTUP_LNK.exists()


def public_settings(cfg) -> dict:
    d = json.loads(json.dumps(cfg.data))
    keys = d.get("keys", {})
    d["keys"] = {k: bool(v) for k, v in keys.items()}  # anahtarlar panele asla gönderilmez
    d["keys"]["telegram_chat_id_value"] = keys.get("telegram_chat_id", "")
    d["rpc"] = "Helius" if "helius" in cfg.rpc_http else "genel"
    return d


def make_web(core: Core) -> web.Application:
    port = int(core.cfg.web.port)
    own = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @web.middleware
    async def guard(req, handler):
        """Panel sadece bu bilgisayardan; cüzdan işlemleri sadece panelden (Origin başlığı)."""
        if req.host not in own:
            return web.json_response({"ok": False, "error": "izin yok"}, status=403)
        if req.method != "GET":
            origin = req.headers.get("Origin")
            if origin is not None and origin not in {f"http://{h}" for h in own}:
                return web.json_response({"ok": False, "error": "izin yok"}, status=403)
            if req.path.startswith(("/api/wallet/", "/api/orphans/", "/api/vault/", "/api/kasa/")) and origin is None:
                return web.json_response({"ok": False, "error": "cüzdan işlemleri sadece panelden"}, status=403)
            if req.content_type != "application/json" and req.path.startswith("/api/") and req.can_read_body:
                return web.json_response({"ok": False, "error": "JSON bekleniyor"}, status=415)
        return await handler(req)

    app = web.Application(middlewares=[guard])
    r = app.router

    def ok(data=None, **kw):
        return web.json_response({"ok": True, **(data or {}), **kw}, dumps=lambda o: json.dumps(o, default=str))

    def err(msg, code=400):
        return web.json_response({"ok": False, "error": msg}, status=code)

    async def index(_):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})

    async def state(_):
        c = core._state_cache
        if c and time.time() - c[0] < 2.5:
            resp = ok(c[1])
            resp.enable_compression()
            return resp
        s = await core.summary()
        sc = core.scout
        data = dict(
            summary=s, traders=await core.bg_cached("traders", core.trader_rows, 30),
            brain=await core.bg_cached("brain", core.brain_state, 30), kopya=core.kopya_state(),
            strategy_lines=(core.engine.kopya.describe() if core.engine.copy_on() else brainmod.Brain.describe()),
            live_open=[p for p in core.position_rows("open") if p["real"] == s["real"]],
            live_closed=core.position_rows("closed", 60, real=s["real"],
                                           policy=kopyamod.POLICY if core.engine.copy_on() else None),
            lab_copy=await core.bg_cached("lab_copy", core.lab_copy_rows, 30),
            signals=core.recent_signals(), logs=list(LOGBUF)[-150:], events=list(core.events)[-80:],
            feed={"connected": core.feed.connected, "delay": core.feed.delay, "coverage": core.engine.feed_cov},
            telegram={"enabled": core.tg.enabled, "ok": core.tg.ok},
            wallet={"exists": core.wallet.exists(), "pubkey": core.wallet.pubkey if core.wallet.exists() else None,
                    "balance": core.engine.wallet_balance, "live_ready": core.engine.live_ready(),
                    "backup_ok": bool(core.db.get_meta("wallet_backup_ok")),
                    "test": json.loads(core.db.get_meta("live_test_report") or "null")},
            orphans=list(core.engine.orphans.values()),
            txs=[dict(t) for t in core.db.q("SELECT id, ts, kind, mint, sig, status, applied, error FROM txs ORDER BY id DESC LIMIT 20")],
            kasa=core.kasa(), nav_curve={"sim": core.ledger.curve("sim"), "live": core.ledger.curve("live")},
            scout={"running": sc.running, "last": sc.last, "pool_max": int(core.cfg.scout.pool_max),
                   "next_maintain": float(core.db.get_meta("last_scout_maintain") or 0) + float(core.cfg.scout.maintain_hours) * 3600,
                   "next_research": float(core.db.get_meta("last_scout_research") or 0) + float(core.cfg.scout.research_hours) * 3600,
                   "log": [dict(x) for x in core.db.q(
                       "SELECT t.handle, r.ts, r.new, r.reason FROM roster_log r JOIN traders t ON t.id=r.trader_id "
                       "WHERE r.new IN ('çıkarıldı','gözlem') ORDER BY r.ts DESC LIMIT 40")]},
            ui_version=int((WEB / "index.html").stat().st_mtime), exec_stats={**core.ex.stats, "sender_note": core.ex.sender_note, "pool_ws": dict(core.poolwatch.notes,
                        mb_h=round(core.poolwatch.mb_last_hour(), 2), off=core.poolwatch.off, n=len(core.poolwatch.targets))},
            jup={**core.jup.stats(), "key": bool(core.cfg.jup_headers), "base": core.cfg.jup_base},
            credits=core.api.credits_left, autostart=STARTUP_LNK.exists(), settings=public_settings(core.cfg))
        core._state_cache = (time.time(), data)
        resp = ok(data)
        resp.enable_compression()
        return resp

    async def ping(_):
        return ok(pid=os.getpid())

    async def shutdown(_):
        core.stop_event.set()
        return ok()

    async def set_settings(req):
        body = await req.json()
        patch = {sec: body[sec] for sec in SETTINGS_SECTIONS if isinstance(body.get(sec), dict)}
        if "paused" in body:
            patch["paused"] = bool(body["paused"])
        if "keys" in body and isinstance(body["keys"], dict):
            patch["keys"] = {k: v for k, v in body["keys"].items() if v and k in core.cfg.data["keys"]}
        if "mode" in body:
            if body["mode"] == "live":
                if not core.engine.live_ready():
                    return err("Önce cüzdan oluşturup 'Deneme işlemi'ni başarıyla tamamlayın.")
                if body.get("confirm") != "CANLI":
                    return err("Onay metni hatalı")
                bal = await core.ex.balance_sol() or 0
                core.db.set_meta("live_start_balance", bal)
                for p in core.db.open_positions("live"):  # SİM kâğıt pozisyonlar arşivlenir
                    if not p["real"]:
                        core.db.close_position(p["id"], p["last_mark_sol"] or 0, "mode_switch", await core.jup.sol_usd())
                        core.db.x("UPDATE positions SET book='archive' WHERE id=?", (p["id"],))
            patch["mode"] = "live" if body["mode"] == "live" else "sim"
        core.cfg.update(patch)
        core._state_cache = None
        if patch.get("keys"):
            log.info("Panelden bağlantı anahtarı değişti - çekirdek yeniden başlatılıyor")
            core.exit_code = 3
            asyncio.get_running_loop().call_later(1.0, core.stop_event.set)
        return ok(settings=public_settings(core.cfg))

    async def add_trader(req):
        b = await req.json()
        handle = (b.get("handle") or "").strip().lstrip("@")
        wallet = (b.get("wallet") or "").strip()
        if handle and core.db.trader_by_handle(handle):
            return err(f"{handle} zaten takipte")
        if not wallet and handle:
            try:
                book = json.loads((DATA / "wallets.json").read_text(encoding="utf-8"))
                wallet = (book.get(handle.lower()) or {}).get("solana") or ""
            except Exception:  # noqa: BLE001
                pass
            if not wallet:
                try:
                    u = await core.api.user(handle)  # 2.500 kredi
                    wallet = ((u.get("wallets") or {}).get("solana")) or ""
                    handle = u.get("handle") or handle
                except Exception as e:  # noqa: BLE001
                    return err(f"fomoapi.io: {e}")
        if not wallet or len(wallet) < 32 or wallet.startswith("0x"):
            return err("Solana cüzdan adresi bulunamadı")
        if (core.db.trader_by_wallet(wallet) or {"active": 0})["active"]:
            return err("Bu cüzdan zaten takipte")
        tid = scoutmod.add(core.db, handle or short(wallet), wallet, b.get("source") or "panel", "panelden eklendi")
        core.sync_wallets()
        log.info("Trader eklendi: %s (%s)", handle or short(wallet), short(wallet))
        return ok(id=tid)

    async def trader_action(req):
        tid = int(req.match_info["tid"])
        b = await req.json()
        if b.get("action") == "remove":
            scoutmod.remove(core.db, tid, "manual", "panelden çıkarıldı")
            core.sync_wallets()
            return ok(message="Takipten çıkarıldı")
        return err("bilinmeyen işlem")

    async def close_pos(req):
        core._state_cache = None
        return ok(message=await core.engine.manual_close(int(req.match_info["pid"])))

    async def scout_run(req):
        if core.scout.running:
            return err("Kadro yöneticisi zaten çalışıyor")
        dry = req.query.get("dry") == "1"
        core._spawn_bg(core.scout.run("elle, deneme" if dry else "elle", force=True, dry=dry))
        return ok(message=("Deneme" if dry else "Tur") + " başladı: birkaç dakika sürer; sonuç Telegram'a ve bu sayfaya gelir.")

    async def screen_wallet(req):
        b = await req.json()
        w = (b.get("wallet") or "").strip()
        if len(w) < 32 or w.startswith("0x"):
            return err("Solana cüzdan adresi değil")
        try:
            p = await core.screen(w, b.get("source") or "panel", b.get("handle"))
        except Exception as e:  # noqa: BLE001
            return err(f"profil çıkarılamadı: {e}")
        return ok(profile=p)

    async def wallet_api(req):
        act = req.match_info["act"]
        b = await req.json() if req.can_read_body else {}
        try:
            if act == "create":
                core.db.set_meta("wallet_backup_ok", "")
                return ok(pubkey=core.wallet.create())
            if act == "import":
                pub = core.wallet.import_base58(b.get("secret", ""))
                core.db.set_meta("wallet_backup_ok", time.time())
                return ok(pubkey=pub)
            if act == "export":
                if b.get("confirm") != "YEDEK":
                    return err("Onay metni hatalı")
                core.db.set_meta("wallet_backup_shown", time.time())
                return ok(secret=core.wallet.export_base58())
            if act == "verify":
                if (b.get("secret") or "").strip() != core.wallet.export_base58():
                    return err("Yedek EŞLEŞMİYOR: kaydettiğiniz anahtar eksik ya da yanlış. Tekrar gösterip doğru kopyalayın.")
                core.db.set_meta("wallet_backup_ok", time.time())
                return ok(message="Yedek doğrulandı: bu anahtarla cüzdan her zaman geri yüklenebilir.")
            if act == "test":
                if not core.wallet.exists():
                    return err("Önce cüzdan oluşturun")
                if not core.db.get_meta("wallet_backup_ok"):
                    return err("Önce private key yedeğini alıp doğrulayın (Ayarlar > Cüzdan).")
                rep = await core.ex.test_round_trip(0.01)
                core.db.set_meta("live_test_report", json.dumps({**rep, "ts": time.time()}, default=str))
                if rep.get("ok"):
                    core.db.set_meta("live_test_ok", time.time())
                    log.info("DENEME İŞLEMİ BAŞARILI: %s", rep)
                    await core.tg.send(f"<b>Deneme işlemi başarılı</b>\nAlım {_n(rep['buy_latency'], 1)} sn · satış "
                                       f"{_n(rep['sell_latency'], 1)} sn · maliyet {_n(rep['net_cost'], 5)} SOL. CANLI mod "
                                       f"açılabilir.")
                else:
                    log.warning("DENEME İŞLEMİ BAŞARISIZ: %s", rep)
                return ok(report=rep)
        except Exception as e:  # noqa: BLE001
            return err(str(e))
        return err("bilinmeyen işlem")

    async def orphan_sell(req):
        mint = req.match_info["mint"]
        if mint not in core.engine.orphans:
            return err("Bu token sahipsiz listesinde yok")
        try:
            r = await core.ex.sell(mint, None, {"orphan": True})
            if r["status"] == "confirmed":
                core.db.x("UPDATE txs SET applied=1 WHERE id=?", (r["tx_id"],))
                core.engine.orphans.pop(mint, None)
                return ok(message=f"Satıldı: {r['result']['sol_received']:.4f} SOL")
            return ok(message=f"Durum: {r['status']}")
        except Exception as e:  # noqa: BLE001
            return err(str(e))

    async def autostart(req):
        b = await req.json()
        return ok(on=set_autostart(bool(b.get("on"))))

    async def test_tg(_):
        return ok(sent=await core.tg.send("<b>Bağlantı testi</b>\nTelegram bağlantısı çalışıyor."))

    async def tg_report(req):
        if req.query.get("kind") == "status":
            text = await core.status_brief(float(core.cfg.notify.status_minutes or 30), preview=bool(req.query.get("preview")))
        else:
            text = await core.report_text()
        if req.query.get("preview"):
            return ok(sent=False, text=text)
        if req.query.get("kind") == "status":
            return ok(sent=await core.tg.send_photo(await core.combo_image(), ""), text=text)
        return ok(sent=await core.tg.send(text), text=text)

    async def tg_preview(req):
        cmd = req.query.get("cmd") or ""
        fn = {"daily": core.daily_text, "weekly": core.weekly_text, **core.tg.handlers}.get(cmd)
        if not fn:
            return err(f"bilinmeyen: {cmd}", 404)
        res = fn()
        if asyncio.iscoroutine(res):
            res = await res
        if isinstance(res, tuple):
            return ok(text=res[0], image=bool(res[1]))
        return ok(text=res)

    async def kasa_png(req):
        png = await core.kasa_image(req.query.get("mode") or None)
        if not png:
            return web.Response(status=503, text="görsel üretilemedi")
        return web.Response(body=png, content_type="image/png", headers={"Cache-Control": "no-store"})

    async def tg_stats(req):
        return ok(**core.tg.sent_stats(float(req.query.get("hours") or 24)))

    async def measure_api(req):
        return ok(**core.measure_state())

    async def vault_address(req):
        b = await req.json()
        addr = (b.get("address") or "").strip()
        if b.get("confirm") != "KUMBARA":
            return err("Onay metni hatalı")
        try:
            from solders.pubkey import Pubkey
            pk = Pubkey.from_string(addr)
        except Exception:  # noqa: BLE001
            return err("Geçerli bir Solana adresi değil")
        if not pk.is_on_curve():
            return err("Bu bir cüzdan adresi değil (program/hesap adresi). Phantom gibi bir cüzdanın 'Al' adresini girin.")
        if core.wallet.exists() and addr == core.wallet.pubkey:
            return err("Kumbara, botun kendi cüzdanı olamaz")
        core.db.set_meta("vault_address", addr)
        core.db.set_meta("vault_set_ts", time.time())
        core._state_cache = None
        await core.tg.send(f"<b>Kumbara adresi değişti</b> · {short(addr)}\nAktarımlar "
                           f"{core.cfg.vault.address_lock_hours:g} saat sonra bu adrese yapılır. Siz yapmadıysanız hemen /dur")
        return ok(vault=core.vault())

    async def vault_withdraw(req):
        b = await req.json()
        v = core.vault()
        if b.get("confirm") != "CEK":
            return err("Onay metni hatalı")
        if not v["address"]:
            return err("Önce kumbara (kendi ana cüzdanınız) adresini girin")
        if not core.wallet.exists():
            return err("Bot cüzdanı yok")
        if core.ex.inflight or core.engine.pending_tx_mints() or core.db.one("SELECT 1 FROM txs WHERE status IN ('sending','unknown')"):
            return err("Sonuçlanmamış gerçek işlem var; 1-2 dakika sonra tekrar deneyin.")
        try:
            if b.get("all"):
                if any(p["real"] for p in core.db.open_positions("live")):
                    return err("Açık gerçek pozisyon var: önce pozisyonlar kapanmalı (ya da 'Acil' düğmesi).")
                await core.engine.wallet_check(full=True)   # sahipsiz token listesi taze olsun
                if core.engine.orphans:
                    return err("Cüzdanda değeri olan token var (sahipsiz token listesi): önce satın.")
                r = await core.ex.transfer_sol(v["address"], None, "elle (tamamı)", keep_reserve=False)
            else:
                try:
                    amt = float(str(b.get("sol")).replace(",", "."))
                except (TypeError, ValueError):
                    return err("Tutar hatalı")
                r = await core.ex.transfer_sol(v["address"], amt, "elle")
        except Exception as e:  # noqa: BLE001
            return err(str(e))
        core.engine.wallet_balance = await core.ex.balance_sol()
        await core.scan_flows()
        core._state_cache = None
        return ok(status=r["status"], sig=r.get("sig"))

    async def vault_panic(req):
        """Acil durum: yeni girişi durdur, tüm gerçek pozisyonları sat, serbest SOL'u kumbaraya aktar."""
        b = await req.json()
        if b.get("confirm") != "ACIL":
            return err("Onay metni hatalı")
        core.cfg.update({"paused": True})
        real = [p for p in core.db.open_positions("live") if p["real"]]
        res = await asyncio.gather(*[core.engine._close(p, "manual") for p in real], return_exceptions=True)
        closed = sum(1 for x in res if x is True)
        msg = f"{closed}/{len(real)} pozisyon satıldı"
        v = core.vault()
        if v["address"] and core.wallet.exists():
            await asyncio.sleep(3)
            bal = await core.ex.balance_sol() or 0
            amt = round(bal - float(core.cfg.live.reserve_sol) - 0.00001, 6)
            if amt > 0.001:
                rr = await core.ex.transfer_sol(v["address"], amt, "acil")
                msg += f"; {amt:.4f} SOL kumbaraya ({rr['status']})"
        await core.tg.send(f"<b>Acil durum uygulandı</b>\n{msg}. Bot durduruldu; açmak için /devam")
        core._state_cache = None
        return ok(message=msg)

    async def risk_resume(_):
        return ok(message=core.resume())

    async def kasa_reset(req):
        b = await req.json()
        if b.get("confirm") != "SIFIRLA":
            return err("Onay metni hatalı")
        mode = core.engine.mode_key
        old = core.db.q("SELECT 1 FROM cashflows WHERE mode=? LIMIT 1", (mode,))
        if old:  # eski kayıtlar silinmez: arşiv moduna taşınır
            core.db.x("UPDATE cashflows SET mode=? WHERE mode=?", (f"{mode}_arsiv_{time.strftime('%m%d%H%M')}", mode))
        nav = core.nav_for(mode == "live")
        core.ledger.reset(mode, nav, "elle sıfırlandı")
        if mode == "live":
            core.db.set_meta("live_start_balance", nav)
        core._state_cache = None
        return ok(kasa=core.kasa())

    async def export_csv(req):
        import csv
        import io
        what = req.match_info["what"]
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        if what == "islemler":
            w.writerow(["gercek", "trader", "token", "mint", "yontem", "acilis", "kapanis", "maliyet_SOL", "gelir_SOL",
                        "kar_SOL", "SOL_USD_acilis", "SOL_USD_kapanis", "kar_USD", "neden", "giris_imza", "cikis_imzalari"])
            for p in core.db.q("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id "
                               "WHERE p.status='closed' AND p.book='live' ORDER BY p.closed_ts"):
                fmt = lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) if t else ""  # noqa: E731
                w.writerow([p["real"], p["handle"], p["symbol"], p["mint"], p["policy"], fmt(p["opened_ts"]),
                            fmt(p["closed_ts"]), f"{p['cost_sol']:.9f}", f"{p['proceeds_sol'] or 0:.9f}",
                            f"{p['pnl_sol'] or 0:.9f}", p["sol_usd_open"], p["sol_usd_close"],
                            f"{(p['pnl_sol'] or 0) * (p['sol_usd_close'] or 0):.2f}", p["exit_reason"], p["entry_sig"],
                            p["exit_sigs"]])
        elif what == "kasa":
            w.writerow(["zaman", "mod", "tur", "SOL", "pay", "birim_degeri", "SOL_USD", "imza", "not"])
            for c in core.db.q("SELECT * FROM cashflows ORDER BY ts"):
                w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(c["ts"])), c["mode"], c["kind"],
                            f"{c['sol']:.9f}", f"{c['units']:.9f}", f"{c['npu']:.6f}", c["sol_usd"], c["sig"], c["note"]])
        else:
            return err("bilinmeyen dışa aktarma")
        return web.Response(body=("﻿" + buf.getvalue()).encode("utf-8"), content_type="text/csv",
                            headers={"Content-Disposition": f'attachment; filename="fomokiller-{what}.csv"'})

    r.add_get("/", index)
    r.add_static("/static", WEB)
    r.add_get("/api/state", state)
    r.add_get("/api/ping", ping)
    r.add_post("/api/shutdown", shutdown)
    r.add_post("/api/settings", set_settings)
    r.add_post("/api/traders", add_trader)
    r.add_post("/api/traders/{tid}", trader_action)
    r.add_post("/api/positions/{pid}/close", close_pos)
    r.add_post("/api/scout/run", scout_run)
    r.add_post("/api/profile/screen", screen_wallet)
    r.add_post("/api/wallet/{act}", wallet_api)
    r.add_post("/api/orphans/{mint}/sell", orphan_sell)
    r.add_post("/api/autostart", autostart)
    r.add_post("/api/telegram/test", test_tg)
    r.add_post("/api/telegram/report", tg_report)
    r.add_get("/api/telegram/preview", tg_preview)
    r.add_get("/api/telegram/stats", tg_stats)
    r.add_get("/api/measure", measure_api)
    r.add_get("/api/kasa.png", kasa_png)
    r.add_post("/api/vault/address", vault_address)
    r.add_post("/api/vault/withdraw", vault_withdraw)
    r.add_post("/api/vault/panic", vault_panic)
    r.add_post("/api/risk/resume", risk_resume)
    r.add_post("/api/kasa/reset", kasa_reset)
    r.add_get("/api/export/{what}.csv", export_csv)
    return app


def main():
    setup_logging()
    try:
        keep_awake(True, bool(Settings().system.keep_display_on))
    except Exception:  # noqa: BLE001
        keep_awake(True)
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
    finally:
        keep_awake(False)
    sys.exit(core.exit_code if core else 1)


if __name__ == "__main__":
    main()
