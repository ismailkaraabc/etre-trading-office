"""Botu arka plan thread'inde çalıştıran sarmalayıcı (GUI ve testler için)."""
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from collections import Counter

from .config import Config, norm_chain
from .coverage import MissedTradeChecker
from .engine import Engine
from .notifier import build_notifier
from .onchain import Deduper, OnchainManager
from .pricing import build_pricer
from .sources import FomoAlertSource
from .backup import DailyBackup
from .status_report import StatusReporter
from .tg_commands import TelegramCommands
from .store import Store

log = logging.getLogger("runner")


def _keep_awake(on: bool):
    """Windows: bot çalışırken bilgisayarın uykuya geçmesini engeller (ekran kapanabilir)."""
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
    except Exception:  # noqa: BLE001  (Windows dışında yok)
        pass


class Runner:
    def __init__(self, cfg: Config, status_cb=None, pricer=None):
        self.cfg = cfg
        self.status_cb = status_cb or (lambda msg: None)
        self._pricer = pricer  # testlerde MockPricer enjekte edilir
        self.alerts_seen = 0
        self.onchain_seen = 0  # cüzdanların zincirden doğrudan yakalanan işlemleri
        self.followed_seen = 0  # takip listesindeki trader'lara ait alarm sayısı
        self._window: Counter = Counter()  # son özet aralığında görülen trader'lar
        self._all_seen: Counter = Counter()
        self._server_msgs = 0
        self._maybe = 0
        self.last_alert_ts: float | None = None
        self.error: str | None = None
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task | None = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self):
        if self.running:
            return
        if not self.cfg.api_key:
            raise ValueError("API anahtarı boş.")
        if not self.cfg.fomo.traders:
            raise ValueError("En az bir trader handle'ı girin.")
        self.error = None
        self._thread = threading.Thread(target=self._thread_main, name="bot", daemon=True)
        self._thread.start()

    def update_traders(self, traders: list[str]):
        """Program çalışırken takip listesini değiştir (yeniden başlatmadan). Liste nesnesi yerinde güncellenir;
        motor, rapor ve zincir izleme aynı listeyi okuduğu için hemen geçerli olur. Yeni eklenenlerin cüzdanları
        arka planda çözülüp zincirden izlenmeye başlanır."""
        old = {t.lower() for t in self.cfg.fomo.traders}
        new = list(dict.fromkeys(traders))
        self.cfg.fomo.traders[:] = new
        added = [t for t in new if t.lower() not in old]
        removed = sorted(old - {t.lower() for t in new})
        if added or removed:
            log.info("Takip listesi güncellendi (yeniden başlatmadan)%s%s",
                     f" - eklendi: {', '.join(added)}" if added else "",
                     f" - çıkarıldı: {', '.join(removed)}" if removed else "")
        manager = getattr(self, "_manager", None)
        if added and manager and self._loop:
            self._loop.call_soon_threadsafe(lambda: asyncio.ensure_future(manager.add_traders(added)))

    def stop(self, timeout: float = 8.0):
        if self._loop and self._task:
            self._loop.call_soon_threadsafe(self._task.cancel)
        if self._thread:
            self._thread.join(timeout)
        self.status_cb("Durduruldu")

    # ------------------------------------------------------------------
    def _thread_main(self):
        try:
            _keep_awake(True)  # aynı thread'de kurulmalı; thread bitince kendiliğinden kalkar
            asyncio.run(self._main())
        except asyncio.CancelledError:
            pass
        except Exception as e:  # noqa: BLE001
            log.exception("bot durdu")
            self.error = f"{type(e).__name__}: {e}"
            self.status_cb(f"Hata: {self.error}")
        finally:
            _keep_awake(False)

    def _init_stream_log(self):
        """Akıştaki HER alarmın kısa özetini data/stream.log'a yazar (sorun incelemek için)."""
        self._stream = None
        try:
            from logging.handlers import RotatingFileHandler
            from pathlib import Path
            d = Path(self.cfg.sim.db_path).parent
            d.mkdir(parents=True, exist_ok=True)
            lg = logging.getLogger("stream")
            lg.propagate = False
            lg.setLevel(logging.INFO)
            if not lg.handlers:
                h = RotatingFileHandler(d / "stream.log", maxBytes=5_000_000, backupCount=1, encoding="utf-8")
                h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
                lg.addHandler(h)
            self._stream = lg
        except Exception:  # noqa: BLE001
            self._stream = None

    def _observe(self, a: dict):
        """Tanı: akıştan ne geliyor? Takip edilenler eşleşiyor mu? (log'a yazar)"""
        if a.get("type") != "alert":
            if self._server_msgs < 30:  # welcome / hata mesajları
                self._server_msgs += 1
                log.info("Sunucu mesajı: %s", json.dumps(a, ensure_ascii=False)[:300])
            return
        name = str(a.get("trader") or "?").lower()
        if getattr(self, "_stream", None):
            self._stream.info("%s|%s|%s|%s|$%s|ts=%s", a.get("trader"), a.get("alertType"), a.get("token"),
                              a.get("chain"), a.get("usdValue"), a.get("ts"))
        self._window[name] += 1
        self._all_seen[name] += 1
        follow = {t.lower() for t in self.cfg.fomo.traders}
        followed = name in follow
        if not followed and self._maybe < 30:
            # Tam eşleşme yok ama handle/isim benzer mi? (ör. "ali" ↔ "ali_sol" ya da metinde geçiyor)
            text = str(a.get("text") or "").lower()
            hit = [f for f in follow if len(f) > 2 and (f in name or name in f or f in text)]
            if hit:
                self._maybe += 1
                log.info("OLASI EŞLEŞME (takip edilmiyor!): trader=%r metin=%r zincir=%s -> aranan: %s",
                         a.get("trader"), a.get("text"), a.get("chain"), ", ".join(hit))
        if followed:
            self.followed_seen += 1
            chain = norm_chain(a.get("chain"))
            note = "" if chain in {norm_chain(c) for c in self.cfg.fomo.chains} else "  (zincir seçili değil, atlanacak)"
            log.info("Takip edilen trader alarmı: %s %s %s [%s] $%s%s", a.get("trader"), a.get("alertType"),
                     a.get("token"), a.get("chain"), a.get("usdValue"), note)

    async def _summary_loop(self):
        follow = [t.lower() for t in self.cfg.fomo.traders]
        minutes = 0
        while True:
            await asyncio.sleep(60)
            minutes += 1
            n = sum(self._window.values())
            if n == 0:
                log.info("Son 60 sn: akıştan hiç alarm gelmedi.")
            else:
                top = ", ".join(f"{k}({v})" for k, v in self._window.most_common(5))
                log.info("Son 60 sn: %d alarm, %d farklı trader (en çok: %s). Takip edilenlerden toplam: %d",
                         n, len(self._window), top, self.followed_seen)
            self._window.clear()
            if minutes % 5 == 0 and self._all_seen:
                for f in follow:  # yazım farkı olabilir: benzer isimleri göster
                    if f in self._all_seen:
                        continue
                    near = [k for k in self._all_seen if (f in k or k in f) and len(k) > 2]
                    log.info("'%s' akışta HİÇ görülmedi%s", f,
                             f"; benzer isimler: {', '.join(near[:5])}" if near else "")

    async def _main(self):
        self._loop = asyncio.get_running_loop()
        self._task = asyncio.current_task()
        cfg = self.cfg
        self._init_stream_log()
        store = Store(cfg.sim.db_path)
        pricer = self._pricer or build_pricer(cfg)
        notifier = build_notifier(cfg)
        log.info("Telegram bildirimleri: %s", "açık" if notifier.enabled else "kapalı")
        engine = Engine(cfg, store, pricer, notifier=notifier)
        source = FomoAlertSource(cfg.fomo.ws_url, cfg.api_key, cfg.fomo.traders, cfg.fomo.chains, self.status_cb)
        tasks: set[asyncio.Task] = set()
        self.status_cb("Bağlanıyor...")
        monitor = asyncio.create_task(engine.monitor_loop())
        summary = asyncio.create_task(self._summary_loop())
        coverage = asyncio.create_task(MissedTradeChecker(cfg, store, self.status_cb).run())
        reporter = asyncio.create_task(StatusReporter(cfg, store, notifier).run())
        commands = asyncio.create_task(TelegramCommands(cfg, store, notifier).run())
        backup = asyncio.create_task(DailyBackup(cfg, store).run())
        # İki kaynak tek kuyruğa akar: fomoapi.io akışı + (açıksa) cüzdanların doğrudan zincirden izlenmesi.
        q: asyncio.Queue = asyncio.Queue()
        dedup = Deduper(cfg.onchain.dedupe_window_sec)
        manager = OnchainManager(cfg, q.put_nowait) if cfg.onchain.enabled else None
        self._manager = manager

        async def pump_feed():
            try:
                async for alert in source.stream():
                    q.put_nowait(alert)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 - ana döngüde yeniden fırlatılır
                q.put_nowait({"type": "_fatal", "error": e})

        async def boot_onchain():
            try:
                await manager.start()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("Zincir izleme başlatılamadı; sadece fomoapi.io akışı kullanılıyor")

        feed = asyncio.create_task(pump_feed())
        boot = asyncio.create_task(boot_onchain()) if manager else None
        try:
            while True:
                alert = await q.get()
                if alert.get("type") == "_fatal":
                    raise alert["error"]
                if alert.get("source") == "onchain":
                    self.onchain_seen += 1
                    self.last_alert_ts = time.time()
                    lag = alert.get("lagSec")
                    frac = alert.get("sellFraction")
                    log.info("ZİNCİR: %s %s%s %s [%s] $%s (zincirdeki işlemden %s sonra)", alert.get("trader"),
                             alert.get("alertType"), f" (elindekinin %{frac * 100:.0f}'i)" if frac is not None else "",
                             alert.get("token"), alert.get("chain"), alert.get("usdValue"),
                             f"{lag:.1f} sn" if isinstance(lag, (int, float)) else "?")
                    if getattr(self, "_stream", None):
                        self._stream.info("ONCHAIN %s|%s|%s|%s|$%s|ts=%s", alert.get("trader"), alert.get("alertType"),
                                          alert.get("token"), alert.get("chain"), alert.get("usdValue"), alert.get("ts"))
                else:
                    self.alerts_seen += 1
                    self.last_alert_ts = time.time()
                    self._observe(alert)
                    if manager:  # cüzdanı bilinmeyen trader'ın işlemi -> cüzdanını zincirde ara (arka planda)
                        t = asyncio.create_task(manager.observe(alert))
                        tasks.add(t)
                        t.add_done_callback(tasks.discard)
                if not dedup.accept(alert):
                    if alert.get("source") == "onchain":
                        log.info("  (fomoapi.io akışı bu işlemi zaten %.0f sn önce bildirmişti)", dedup.last_match_age)
                    else:
                        log.info("  (zincir bu işlemi akıştan %.0f sn ÖNCE yakalamıştı; akıştaki kopya atlandı)",
                                 dedup.last_match_age)
                    continue
                ats = alert.get("ts")
                fresh = isinstance(ats, (int, float)) and time.time() - ats / 1000 < cfg.onchain.dedupe_window_sec
                if manager and alert.get("source") != "onchain" and fresh:
                    # akış bu işlemi zincirden ÖNCE getirdi = zincir izleme kaçırdı; cüzdanı biliniyorsa doğrula
                    v = asyncio.create_task(manager.observe(alert, verify=True))
                    tasks.add(v)
                    v.add_done_callback(tasks.discard)
                t = asyncio.create_task(engine.on_alert(alert))
                tasks.add(t)
                t.add_done_callback(tasks.discard)
        finally:
            feed.cancel()
            if boot:
                boot.cancel()
            if manager:
                manager.cancel()
            for t in (monitor, summary, coverage, reporter, commands, backup, *tasks):
                t.cancel()
            await pricer.aclose()
