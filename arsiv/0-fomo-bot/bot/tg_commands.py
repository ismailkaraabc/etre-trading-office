"""Telegram komutları: gruba/sohbete /durum, /pozisyonlar, /analiz, /yardim yazınca bot cevap verir.

Sadece Ayarlar'daki chat id'den gelen komutlara cevap verilir (başka sohbetlerden gelenler yok sayılır).
Komutlar sadece bilgi verir; hiçbir işlem açmaz/kapatmaz. Telegram gizlilik modundaki botlar da '/' ile başlayan
komutları gruplarda görür."""
from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx

from .status_report import build_positions_message, build_status_message
from .whatif import build_whatif_message

log = logging.getLogger("telegram")

COMMANDS = [
    ("durum", "Anlık durum raporu (bakiye, açık işlemler, karne)"),
    ("pozisyonlar", "Açık pozisyonların tam listesi"),
    ("analiz", "Ne olurdu analizi (stop-loss seviyeleri)"),
    ("yardim", "Komut listesi"),
]
HELP = "🤖 <b>Komutlar</b>\n" + "\n".join(f"/{c} – {d}" for c, d in COMMANDS) + \
       "\n\n<i>Bu bot sadece simülasyon yapar; gerçek işlem yok.</i>"


class TelegramCommands:
    def __init__(self, cfg, store, notifier, client: httpx.AsyncClient | None = None, sleep=asyncio.sleep):
        self.cfg, self.store, self.notifier = cfg, store, notifier
        self.client = client
        self.sleep = sleep
        self.offset: int | None = None

    @property
    def base(self) -> str:
        return f"https://api.telegram.org/bot{self.notifier.token}"

    def answer(self, text: str) -> str | None:
        """Komut metni -> cevap metni (komut değilse None)."""
        if not text or not text.startswith("/"):
            return None
        cmd = text.split()[0][1:].split("@")[0].lower()
        if cmd in ("durum", "status", "rapor"):
            last = float(self.store.get_meta("last_status_report") or 0) or None
            return build_status_message(self.store, self.cfg, since=last)
        if cmd in ("pozisyonlar", "pozisyon", "acik"):
            return build_positions_message(self.store, self.cfg)
        if cmd in ("analiz", "neolurdu"):
            return build_whatif_message(self.store, self.cfg)
        if cmd in ("yardim", "yardım", "help", "start", "komutlar"):
            return HELP
        return None

    async def handle_updates(self, updates: list[dict]):
        for u in updates:
            self.offset = max(self.offset or 0, int(u.get("update_id", 0)) + 1)
            msg = u.get("message") or u.get("channel_post") or {}
            chat = str((msg.get("chat") or {}).get("id", ""))
            if chat != str(self.notifier.chat_id):
                continue  # sadece ayarlı sohbet/gruptan gelen komutlar
            try:
                reply = self.answer((msg.get("text") or "").strip())
            except Exception:  # noqa: BLE001
                log.exception("Telegram komutu işlenemedi")
                reply = "⚠️ Komut işlenirken hata oluştu."
            if reply:
                await self.notifier.send(reply)

    async def _call(self, method: str, **params):
        r = await self.client.post(f"{self.base}/{method}", json=params)
        return r.status_code, (r.json() if r.content else {})

    async def run(self):
        if not getattr(self.notifier, "enabled", False):
            return
        own = self.client is None
        self.client = self.client or httpx.AsyncClient(timeout=40)
        try:
            try:  # Telegram'daki '/' menüsünde komutlar görünsün
                await self._call("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
            except Exception:  # noqa: BLE001
                pass
            # Başlarken birikmiş eski komutlara cevap verme: en son güncellemenin sonrasından başla
            try:
                code, j = await self._call("getUpdates", offset=-1, timeout=0)
                res = j.get("result") or []
                if res:
                    self.offset = int(res[-1]["update_id"]) + 1
            except Exception:  # noqa: BLE001
                pass
            log.info("Telegram komutları açık: /durum /pozisyonlar /analiz /yardim")
            warned, fails = False, 0
            while True:
                try:
                    code, j = await self._call("getUpdates", offset=self.offset, timeout=25,
                                               allowed_updates=["message", "channel_post"])
                except Exception as e:  # noqa: BLE001
                    fails += 1
                    if fails in (1, 10):
                        log.info("Telegram komutları: bağlantı sorunu (%s), tekrar denenecek", type(e).__name__)
                    await self.sleep(min(60, 5 * fails))
                    continue
                fails = 0
                if code == 409:  # aynı bot başka yerde de getUpdates yapıyor (ör. ikinci kopya / webhook)
                    if not warned:
                        log.warning("Telegram komutları: bu bot başka bir yerde de çalışıyor (409); komutlar o kopyaya gidiyor")
                        warned = True
                    await self.sleep(60)
                    continue
                if code != 200:
                    await self.sleep(15)
                    continue
                await self.handle_updates(j.get("result") or [])
        finally:
            if own:
                await self.client.aclose()
