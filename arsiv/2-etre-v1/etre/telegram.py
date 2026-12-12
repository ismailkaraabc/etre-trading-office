"""Etre Telegram botu: hızlı cevap (her güncelleme ayrı görev, görseller önceden hazır), komutlar, onay düğmeleri.

Token: ya Etre'nin kendi botu, ya da devir (`keys.telegram_takeover`): canlı sistemin botu Etre'de çalışır; o zaman canlı
sistemde bildirim kapalı olmalı (aynı token iki programda dinlenemez: 409). Sohbet id'si canlı sistemden miras alınır.
Token yoksa gönderim ve dinleme kapalıdır; panel çalışır.
"""
from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from collections import deque

import httpx

log = logging.getLogger("tg")
_TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{20,}")

COMMANDS = [
    ("durum", "Durum kartı: kasa (nakit / açık / kapalı) + açık işlemler"),
    ("rapor", "Saat raporu kartı: kasa, grafik, 24 sa işlemler, lab, sistem"),
    ("ofis", "Tüm ofisin görüntüsü"),
    ("kadro", "Spot odası kadrosu, giriş / çıkışlar, Lab 1 adayları"),
    ("oda", "Trader odası görüntüsü (spot) · /oda lev kaldıraç odası"),
    ("patron", "Makam: patron ne dedi, kasa, bekleyen öneriler"),
    ("finans", "Finans: defter, trader kâr/zarar, cüzdanlar"),
    ("lab1", "Lab 1 (Solana): karne, adaylar, 20 analist"),
    ("lab2", "Lab 2 (Hyperliquid): sim, kadro, gerçeğe hazırlık"),
    ("denetim", "Denetim: uyarılar, gecikmeler, veri kaynakları"),
    ("haber", "Haber günlüğü: son olaylar"),
    ("ajanlar", "Çalışanlar ve son notları"),
    ("oneriler", "Onay bekleyen öneriler"),
    ("toplanti", "Toplantı: raporlar, değerlendirme, öneriler"),
    ("arastir", "Canlı sistemde havuz araştırması başlat"),
    ("dur", "Canlı sistem: yeni giriş yok (açıklar yönetilir)"),
    ("devam", "Canlı sistem: durdurmayı / kilidi kaldır"),
    ("ayar", "Canlı ayar: /ayar bölüm.anahtar değer (onay düğmesiyle)"),
    ("ekle", "Canlı havuza trader: /ekle handle cüzdan (onay düğmesiyle)"),
    ("arsiv", "Arşiv envanteri · /ara <kelime>"),
    ("yardim", "Komutlar"),
]
ALIASES = {"kasa": "finans", "islemler": "durum", "işlemler": "durum", "status": "durum",
           "yardım": "yardim", "help": "yardim", "start": "yardim", "toplantı": "toplanti", "güncelle": "toplanti",
           "guncelle": "toplanti", "öneriler": "oneriler", "onay": "oneriler", "arşiv": "arsiv", "araştır": "arastir",
           "pozisyonlar": "durum", "ozet": "rapor", "özet": "rapor", "ayarlar": "ayar", "ayarla": "ayar", "trader": "ekle",
           "makam": "patron", "etre": "patron", "defter": "finans", "cüzdan": "finans", "cuzdan": "finans", "haberler": "haber",
           "denetci": "denetim", "denetçi": "denetim", "teyze": "oda", "spot": "oda", "kaldirac": "lab2", "kaldıraç": "lab2"}


def plain(text: str) -> str:
    return html.unescape(re.sub(r"</?(b|i|u|s|code|pre|a)(\s[^>]*)?>", "", text or ""))


class Tg:
    def __init__(self, token_fn, chat_fn, enabled_fn=lambda: True):
        self.token_fn, self.chat_fn, self.enabled_fn = token_fn, chat_fn, enabled_fn
        self.client = httpx.AsyncClient(timeout=40)
        self.handlers: dict = {}          # komut -> async fn(args: str) -> str | (str, png) | None
        self.callbacks: dict = {}         # önek -> async fn(arg) -> str
        self.ok: bool | None = None
        self.sent: deque = deque(maxlen=2000)
        self.replies: deque = deque(maxlen=500)   # (ts, ms)
        self.n_commands = 0
        self._tasks: set = set()

    @property
    def token(self) -> str:
        m = _TOKEN_RE.search(self.token_fn() or "")
        return m.group(0) if m else ""

    @property
    def chat_id(self) -> str:
        return str(self.chat_fn() or "").strip()

    @property
    def enabled(self) -> bool:
        return bool(self.enabled_fn() and self.token and self.chat_id)

    async def _api(self, method: str, **params):
        r = await self.client.post(f"https://api.telegram.org/bot{self.token}/{method}", json=params)
        return r.status_code, (r.json() if r.content else {})

    async def send(self, text: str, silent: bool = False, buttons: list | None = None) -> bool:
        if not self.enabled:
            return False
        payload = {"chat_id": self.chat_id, "text": text[:4090], "parse_mode": "HTML",
                   "link_preview_options": {"is_disabled": True}}
        if silent:
            payload["disable_notification"] = True
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]}
        try:
            code, j = await self._api("sendMessage", **payload)
            if code == 400 and "can't parse entities" in str((j or {}).get("description", "")):
                payload["text"] = plain(text)[:4090]
                payload.pop("parse_mode", None)
                code, j = await self._api("sendMessage", **payload)
            self.ok = code == 200
            if code == 200:
                self.sent.append((time.time(), silent, plain(text.split("\n", 1)[0])[:48]))
            else:
                log.warning("Telegram gönderilemedi (%s): %s", code, str(j)[:160])
            return code == 200
        except Exception as e:  # noqa: BLE001
            self.ok = False
            log.warning("Telegram gönderilemedi: %s", type(e).__name__)
            return False

    async def send_photo(self, png: bytes | None, caption: str = "", silent: bool = False, buttons: list | None = None) -> bool:
        if not self.enabled:
            return False
        if not png:
            return await self.send(caption or "Görsel üretilemedi.", silent=silent, buttons=buttons)
        data = {"chat_id": self.chat_id, "caption": caption[:1024], "parse_mode": "HTML"}
        if silent:
            data["disable_notification"] = "true"
        if buttons:
            import json
            data["reply_markup"] = json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]})
        try:
            r = await self.client.post(f"https://api.telegram.org/bot{self.token}/sendPhoto", data=data,
                                       files={"photo": ("etre.png", png, "image/png")})
            code = r.status_code
            if code == 400 and "can't parse entities" in r.text:
                data["caption"] = plain(caption)[:1024]
                data.pop("parse_mode", None)
                r = await self.client.post(f"https://api.telegram.org/bot{self.token}/sendPhoto", data=data,
                                           files={"photo": ("etre.png", png, "image/png")})
                code = r.status_code
            self.ok = code == 200
            if code == 200:
                self.sent.append((time.time(), silent, "[görsel] " + plain(caption.split("\n", 1)[0])[:40]))
            else:
                log.warning("Telegram resim gönderilemedi (%s): %s", code, r.text[:160])
            return code == 200
        except Exception as e:  # noqa: BLE001
            self.ok = False
            log.warning("Telegram resim gönderilemedi: %s", type(e).__name__)
            return False

    async def reply(self, res, silent: bool = False) -> bool:
        if res is None:
            return False
        if isinstance(res, tuple):
            text, png = res[0], res[1]
            buttons = res[2] if len(res) > 2 else None
            return await self.send_photo(png, text, silent=silent, buttons=buttons)
        return await self.send(res, silent=silent)

    def stats(self) -> dict:
        cutoff = time.time() - 86400
        rows = [r for r in self.sent if r[0] >= cutoff]
        rp = [ms for t, ms in self.replies if t >= cutoff]
        return {"n": len(rows), "loud": sum(1 for _, s, _ in rows if not s), "commands": self.n_commands,
                "avg_reply_ms": (sum(rp) / len(rp)) if rp else 0.0, "ok": self.ok, "enabled": self.enabled}

    # ---------------------------------------------------------------- dinleme
    async def run(self):
        offset = None
        registered = False
        while True:
            if not self.enabled:
                await asyncio.sleep(15)
                registered = False
                continue
            if not registered:
                try:
                    await self._api("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
                    code, j = await self._api("getUpdates", offset=-1, timeout=0, allowed_updates=["message", "callback_query"])
                    res = (j or {}).get("result") or []
                    offset = (res[-1]["update_id"] + 1) if res else None
                    registered = True
                except Exception:  # noqa: BLE001
                    await asyncio.sleep(10)
                    continue
            try:
                code, j = await self._api("getUpdates", offset=offset, timeout=25, allowed_updates=["message", "callback_query"])
            except Exception:  # noqa: BLE001
                await asyncio.sleep(5)
                continue
            if code == 409:
                log.warning("Bu Telegram token'ı başka bir programda da dinleniyor (409); canlı sistemde bildirim kapatılmalı "
                            "(notify.enabled=false) ya da Etre'ye ayrı bot verilmeli")
                await asyncio.sleep(60)
                continue
            if code != 200:
                await asyncio.sleep(10)
                continue
            for u in (j or {}).get("result") or []:
                offset = u["update_id"] + 1
                t = asyncio.create_task(self._dispatch(u))     # her güncelleme ayrı: biri yavaşsa diğeri beklemez
                self._tasks.add(t)
                t.add_done_callback(self._tasks.discard)

    async def _dispatch(self, u: dict):
        t0 = time.monotonic()
        try:
            cq = u.get("callback_query")
            if cq:
                chat = str(((cq.get("message") or {}).get("chat") or {}).get("id", ""))
                if chat != self.chat_id:
                    return
                prefix, _, arg = (cq.get("data") or "").partition(":")
                fn = self.callbacks.get(prefix)
                reply = (await fn(arg)) if fn else "Bilinmeyen işlem"
                await self._api("answerCallbackQuery", callback_query_id=cq["id"], text=str(reply)[:190])
                await self.send(html.escape(str(reply)))
                return
            msg = u.get("message") or {}
            if str((msg.get("chat") or {}).get("id", "")) != self.chat_id:
                return
            text = (msg.get("text") or "").strip()
            if not text.startswith("/"):
                return
            parts = text.split(maxsplit=1)
            cmd = parts[0][1:].split("@")[0].lower()
            cmd = ALIASES.get(cmd, cmd)
            args = parts[1] if len(parts) > 1 else ""
            fn = self.handlers.get(cmd)
            self.n_commands += 1
            if fn:
                await self.reply(await fn(args))
            else:
                await self.send("Bilinmeyen komut. /yardim")
        except Exception:  # noqa: BLE001
            log.exception("Telegram güncellemesi işlenemedi")
        finally:
            self.replies.append((time.time(), (time.monotonic() - t0) * 1000))

    async def aclose(self):
        await self.client.aclose()
