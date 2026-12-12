"""fomoapi.io REST uçlarından takip edilen trader'ların işlem geçmişini SEYREK
kontrol edip WebSocket akışının kaçırdığı işlemleri tespit eder.

Bu sadece bilgilendirme amaçlıdır: kaçırılan bir işlem için pozisyon AÇMAZ
(fiyat çoktan değişmiş olur, gerçekçi bir simülasyon olmaz). Amaç, akışın gerçek
kapsamını görmek ve raporu buna göre yorumlamak. REST çağrıları krediye tabi
olduğu için (250 kredi/çağrı) aralık kasıtlı olarak uzun tutulur.
"""
from __future__ import annotations

import asyncio
import datetime
import logging
import time

log = logging.getLogger("coverage")

DEFAULT_INTERVAL_SEC = 24 * 3600  # 16 trader x günde 1 tur x 250 kredi = ~120.000 kredi/ay (250.000 kota)
LOOKBACK_SEC = 24 * 3600  # yalnızca son 24 saati karşılaştır


class MissedTradeChecker:
    def __init__(self, cfg, store, on_status=None, interval_sec: float = DEFAULT_INTERVAL_SEC):
        self.cfg = cfg
        self.store = store
        self.on_status = on_status or (lambda msg: None)
        self.interval_sec = interval_sec

    async def run(self):
        while True:
            last = float(self.store.get_meta("last_coverage_check") or 0)
            wait = max(30.0, self.interval_sec - (time.time() - last))
            await asyncio.sleep(wait)
            try:
                await self.check_once()
            except Exception:  # noqa: BLE001 - bu tur atlanır, bot çalışmaya devam eder
                log.exception("kaçırılan işlem kontrolü başarısız")
            self.store.set_meta("last_coverage_check", str(time.time()))

    async def check_once(self):
        traders = list(dict.fromkeys(self.cfg.fomo.traders))  # sırayı koru, tekrarları at
        if not traders:
            return
        log.info("Kapsam kontrolü başlıyor: %s", ", ".join(traders))
        found_any = False
        for handle in traders:
            try:
                fills = await self._fetch(handle)
            except Exception as e:  # noqa: BLE001
                code = getattr(getattr(e, "response", None), "status_code", None)
                log.info("  %s için geçmiş alınamadı: %s", handle, f"HTTP {code}" if code else type(e).__name__)
                continue
            n = self._compare(handle, fills)
            found_any = found_any or n
        if not found_any:
            log.info("Kapsam kontrolü: kaçırılan işlem görünmüyor (son 24 saat).")

    async def _fetch(self, handle: str) -> list:
        import httpx  # geç import: testlerde ağ gerekmesin
        headers = {"Authorization": f"Bearer {self.cfg.api_key}"}
        async with httpx.AsyncClient(timeout=20, headers=headers) as client:
            r = await client.get(f"https://api.fomoapi.io/v2/users/{handle}/swaps", params={"limit": 25})
            r.raise_for_status()
            data = r.json()
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for k in ("data", "fills", "items", "results", "swaps"):
                v = data.get(k)
                if isinstance(v, list):
                    return v
        return []

    def _diff(self, handle: str, fills: list) -> tuple[list, list]:
        """(son 24 saatteki işlemler, bunlardan akışta HİÇ görülmeyenler) -> [(ts, side, symbol)]"""
        now = time.time()
        cutoff = now - LOOKBACK_SEC
        recent, missed = [], []
        for f in fills:
            if not isinstance(f, dict):
                continue
            ts = self._ts(f)
            if ts is None or ts < cutoff or ts > now + 60:
                continue
            side = self._side(f)
            symbol = self._symbol(f)
            if not side or not symbol:
                continue
            recent.append((ts, side, symbol))
            if not self.store.event_seen_near(handle, symbol, ts):
                missed.append((ts, side, symbol))
        return recent, missed

    def _compare(self, handle: str, fills: list) -> int:
        _recent, missed = self._diff(handle, fills)
        for ts, side, symbol in missed:
            when = time.strftime("%H:%M:%S", time.localtime(ts))
            log.warning("KAÇIRILDI: %s %s %s - %s (akışta bu işlem hiç görünmedi)", handle, side, symbol, when)
        return len(missed)

    async def check_handle(self, handle: str) -> dict:
        """Tek bir trader için ELLE tetiklenen kontrol (Kayıt sayfasındaki düğme). 250 kredi harcar.

        fomoapi.io'nun bu kullanıcının işlemlerini hiç bilip bilmediğini ve bunlardan hangilerinin
        canlı akışa (WebSocket) hiç düşmediğini okunur bir özet olarak döner.
        """
        handle = handle.strip().lstrip("@")
        out = {"handle": handle, "ok": False, "rows": 0, "recent": [], "missed": [], "message": ""}
        try:
            fills = await self._fetch(handle)
        except Exception as e:  # noqa: BLE001
            code = getattr(getattr(e, "response", None), "status_code", None)
            if code == 404:
                out["message"] = (f"fomoapi.io '{handle}' kullanıcısını tanımıyor (404). Handle yanlış yazılmış "
                                  "olabilir - fomo.family/profile/... adresindeki ismi kontrol edin.")
            elif code in (401, 403):
                out["message"] = f"API anahtarı reddedildi ({code})."
            elif code in (402, 429):
                out["message"] = f"Kredi/istek sınırına takıldı ({code})."
            elif code:
                out["message"] = f"fomoapi.io hata döndü (HTTP {code})."
            else:
                out["message"] = f"Bağlantı hatası: {type(e).__name__}"
            log.info("Elle kapsam kontrolü (%s): %s", handle, out["message"])
            return out
        out["ok"] = True
        out["rows"] = len(fills)
        out["recent"], out["missed"] = self._diff(handle, fills)
        n_recent, n_missed = len(out["recent"]), len(out["missed"])

        def fmt(items):
            return ", ".join(f"{s} {sym} ({time.strftime('%H:%M', time.localtime(t))})"
                             for t, s, sym in sorted(items)[-8:])

        if not fills:
            out["message"] = (f"fomoapi.io'da '{handle}' için HİÇ işlem kaydı yok. Yani bu kullanıcının "
                              "işlemleri fomoapi.io'ya hiç ulaşmıyor; bot bunları yakalayamaz.")
        elif n_recent == 0:
            out["message"] = (f"fomoapi.io '{handle}' için {len(fills)} işlem kaydı döndürdü ama son 24 saatte "
                              "(zamanı okunabilen) işlem yok.")
        elif n_missed == 0:
            out["message"] = (f"fomoapi.io'da '{handle}' için son 24 saatte {n_recent} işlem var ve hepsi "
                              "canlı akışta görülmüş. Kaçırılan yok.")
        else:
            out["message"] = (f"fomoapi.io'da '{handle}' için son 24 saatte {n_recent} işlem var; bunlardan "
                              f"{n_missed} tanesi canlı akışa HİÇ düşmedi: {fmt(out['missed'])}. Yani fomoapi.io "
                              "işlemi biliyor ama canlı alarm olarak yayınlamamış.")
        log.info("Elle kapsam kontrolü (%s): %s", handle, out["message"])
        self._compare(handle, fills)  # KAÇIRILDI satırlarını da log'a yaz
        return out

    @staticmethod
    def _ts(f: dict) -> float | None:
        for k in ("ts", "timestamp", "executedAt", "createdAt", "time"):
            v = f.get(k)
            if v is None:
                continue
            if isinstance(v, (int, float)):
                return v / 1000.0 if v > 10_000_000_000 else float(v)
            if isinstance(v, str):
                try:
                    return datetime.datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
                except ValueError:
                    continue
        return None

    @staticmethod
    def _side(f: dict) -> str | None:
        for k in ("side", "type", "alertType", "direction", "action"):
            v = f.get(k)
            if isinstance(v, str) and v.lower() in ("buy", "sell"):
                return v.lower()
        if f.get("boughtAmount"):
            return "buy"
        if f.get("soldAmount"):
            return "sell"
        return None

    @staticmethod
    def _symbol(f: dict) -> str | None:
        tok = f.get("token")
        if isinstance(tok, dict):
            return tok.get("symbol") or tok.get("address")
        return f.get("symbol") or f.get("token") or f.get("tokenSymbol")
