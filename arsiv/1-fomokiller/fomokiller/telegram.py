"""Telegram: bildirim gönderme (metin ve kasa görseli), komutlar ve düğmeler. 10 Ekim 2026: sadeleştirildi.

Sadece ayarlı sohbetten (chat id) gelen komut/düğmelere cevap verilir. Grup süper gruba yükseltilirse yeni id'ye
kendiliğinden geçilir ve ayarlara yazılır. Komut işleyicisi metin ya da (metin, png) döndürebilir; png varsa resim
altyazısı olarak gönderilir.
"""
from __future__ import annotations

import asyncio
import inspect
import html
import logging
import re
import time
from collections import deque

import httpx

log = logging.getLogger("telegram")
_TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{20,}")
CAPTION_MAX = 1000   # Telegram resim altyazısı 1024; daha uzun metin ayrı mesaj + resim olarak gider

COMMANDS = [
    ("durum", "Kasa + işlemler (görsel)"),
    ("kadro", "Kopya kadrosu: onaylı trader'lar ve puanları"),
    ("rapor", "Tam rapor: gerçek ve SİM kasa, sistem"),
    ("arastir", "Havuzu şimdi araştır ve güncelle"),
    ("dur", "Acil durdur: yeni giriş yok"),
    ("devam", "Durdurmayı / kilidi kaldır"),
    ("yardim", "Komutlar"),
]
ALIASES = {"yardım": "yardim", "help": "yardim", "start": "yardim", "status": "durum", "pozisyonlar": "islemler",
           "işlemler": "islemler", "islem": "islemler", "görsel": "durum", "gorsel": "durum", "ozet": "rapor", "özet": "rapor", "araştır": "arastir"}


def plain_text(text: str) -> str:
    """HTML mesajı düz metne çevir (etiketler atılır, &lt; gibi kodlar çözülür)."""
    return html.unescape(re.sub(r"</?(b|i|u|s|code|pre|a)(\s[^>]*)?>", "", text or ""))


def clean_token(raw: str) -> str:
    m = _TOKEN_RE.search(raw or "")
    return m.group(0) if m else re.sub(r"\s+", "", raw or "")


class Telegram:
    def __init__(self, cfg, on_chat_migrated=None):
        self.cfg = cfg
        self.on_chat_migrated = on_chat_migrated
        self.client = httpx.AsyncClient(timeout=40)
        self.handlers: dict[str, callable] = {}   # komut -> async fn() -> str | (str, bytes|None)
        self.callbacks: dict[str, callable] = {}  # önek -> async fn(arg) -> str
        self.ok = None
        self.sent: deque = deque(maxlen=3000)     # (zaman, sessiz mi, ilk satır): hangi mesaj ne sıklıkta gidiyor

    @property
    def token(self) -> str:
        return clean_token(self.cfg.keys.telegram_token)

    @property
    def chat_id(self) -> str:
        return str(self.cfg.keys.telegram_chat_id or "").strip()

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.notify.enabled and self.token and self.chat_id)

    async def _api(self, method: str, **params):
        r = await self.client.post(f"https://api.telegram.org/bot{self.token}/{method}", json=params)
        return r.status_code, (r.json() if r.content else {})

    async def _api_files(self, method: str, data: dict, files: dict):
        r = await self.client.post(f"https://api.telegram.org/bot{self.token}/{method}", data=data, files=files)
        return r.status_code, (r.json() if r.content else {})

    def _record(self, code: int, text: str, silent: bool):
        self.ok = code == 200
        if code == 200:
            head = plain_text((text or "").split("\n", 1)[0]).strip()
            self.sent.append((time.time(), bool(silent), head[:48]))

    async def send(self, text: str, buttons: list[list[tuple[str, str]]] | None = None, silent: bool = False) -> bool:
        """silent=True: mesaj gelir ama telefonda ses/titreşim olmaz (30 dk durum, kâğıt işlemler, havuz raporu).
        Para, kasa, uyarı ve onay mesajları sesli kalır."""
        if not self.enabled:
            return False
        payload = {"chat_id": self.chat_id, "text": text[:4090], "parse_mode": "HTML",
                   "link_preview_options": {"is_disabled": True}}  # Bot API 7.0+: disable_web_page_preview yerine
        if silent:
            payload["disable_notification"] = True
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row]
                                                           for row in buttons]}
        try:
            code, j = await self._api("sendMessage", **payload)
            new_id = ((j or {}).get("parameters") or {}).get("migrate_to_chat_id")
            if code == 400 and new_id:
                log.warning("Telegram grubu süper gruba yükseltilmiş; chat id %s olarak güncellendi", new_id)
                if self.on_chat_migrated:
                    self.on_chat_migrated(str(new_id))
                payload["chat_id"] = str(new_id)
                code, j = await self._api("sendMessage", **payload)
            if code == 400 and "can't parse entities" in str((j or {}).get("description", "")):
                # HTML bozuk (token adında '<' / '&', hata metninde HTML, kesilmiş etiket): mesaj kaybolmasın,
                # etiketsiz düz metin olarak tekrar gönder
                log.warning("Telegram HTML hatası, düz metin gönderiliyor: %s", str(j)[:150])
                payload["text"] = plain_text(text)[:4090]
                payload.pop("parse_mode", None)
                code, j = await self._api("sendMessage", **payload)
            self._record(code, text, silent)
            if code != 200:
                log.warning("Telegram gönderilemedi (%s): %s", code, str(j)[:200])
            return code == 200
        except Exception as e:  # noqa: BLE001
            self.ok = False
            log.warning("Telegram gönderilemedi: %s", type(e).__name__)
            return False

    async def send_photo(self, png: bytes | None, caption: str, silent: bool = False) -> bool:
        """Resim + altyazı. Resim yoksa / gönderilemezse ya da altyazı uzunsa metin ayrı gider (mesaj kaybolmaz):
        uzun metin -> önce metin, sonra resim kısa başlıkla."""
        if not self.enabled:
            return False
        if not png:
            return await self.send(caption, silent=silent)
        cap = caption
        if len(caption) > CAPTION_MAX:
            if not await self.send(caption, silent=silent):
                return False
            cap = plain_text(caption.split("\n", 1)[0])[:100]
        data = {"chat_id": self.chat_id, "caption": cap[:1024], "parse_mode": "HTML"}
        if silent:
            data["disable_notification"] = "true"
        try:
            code, j = await self._api_files("sendPhoto", data, {"photo": ("kasa.png", png, "image/png")})
            if code == 400 and "can't parse entities" in str((j or {}).get("description", "")):
                data["caption"] = plain_text(cap)[:1024]
                data.pop("parse_mode", None)
                code, j = await self._api_files("sendPhoto", data, {"photo": ("kasa.png", png, "image/png")})
            if code != 200:
                log.warning("Telegram resim gönderilemedi (%s): %s", code, str(j)[:200])
                return await self.send(caption or "Görsel gönderilemedi (Telegram) - panelden bakın.", silent=silent) \
                    if cap is caption else False
            self._record(code, caption, silent)
            return True
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram resim gönderilemedi: %s", type(e).__name__)
            return await self.send(caption, silent=silent) if cap is caption else False

    async def reply(self, res, silent: bool = False) -> bool:
        """Komut işleyicisinin sonucu: metin ya da (metin, png)."""
        if isinstance(res, tuple):
            text, png = res
            return await self.send_photo(png, text, silent=silent)
        return await self.send(res, silent=silent)

    def sent_stats(self, hours: float = 24) -> dict:
        """Son `hours` saatte gönderilen mesajlar: toplam, sesli, türlere göre (ilk satırın ilk 2 kelimesi).
        Program yeniden başlayınca sıfırlanır."""
        cutoff = time.time() - hours * 3600
        rows = [r for r in self.sent if r[0] >= cutoff]
        kinds: dict[str, int] = {}
        for _, _, head in rows:
            k = " ".join(re.sub(r"[\d.,:%$+−-]+", "", head).split()[:2]) or "?"
            kinds[k] = kinds.get(k, 0) + 1
        return {"n": len(rows), "loud": sum(1 for _, s, _ in rows if not s),
                "since": self.sent[0][0] if self.sent else None,
                "kinds": dict(sorted(kinds.items(), key=lambda kv: -kv[1]))}

    async def run(self):
        """Komut ve düğme dinleyici."""
        offset = None
        registered = False
        while True:
            if not self.enabled:
                await asyncio.sleep(15)
                continue
            if not registered:
                try:
                    await self._api("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
                    code, j = await self._api("getUpdates", offset=-1, timeout=0,
                                              allowed_updates=["message", "channel_post", "callback_query"])
                    res = (j or {}).get("result") or []
                    offset = (res[-1]["update_id"] + 1) if res else None
                    registered = True
                except Exception:  # noqa: BLE001
                    await asyncio.sleep(10)
                    continue
            try:
                code, j = await self._api("getUpdates", offset=offset, timeout=25,
                                          allowed_updates=["message", "channel_post", "callback_query"])
            except Exception:  # noqa: BLE001
                await asyncio.sleep(5)
                continue
            if code == 409:
                log.warning("Bu Telegram botu başka bir programda da çalışıyor (409); komutlar oraya gidiyor")
                await asyncio.sleep(60)
                continue
            if code != 200:
                await asyncio.sleep(10)
                continue
            for u in (j or {}).get("result") or []:
                offset = u["update_id"] + 1
                try:
                    await self._dispatch(u)
                except Exception:  # noqa: BLE001
                    log.exception("Telegram güncellemesi işlenemedi")

    async def _dispatch(self, u: dict):
        cq = u.get("callback_query")
        if cq:
            chat = str(((cq.get("message") or {}).get("chat") or {}).get("id", ""))
            if chat != self.chat_id:
                return
            data = cq.get("data") or ""
            prefix, _, arg = data.partition(":")
            fn = self.callbacks.get(prefix)
            reply = (await _maybe(fn(arg))) if fn else "Bilinmeyen işlem"
            await self._api("answerCallbackQuery", callback_query_id=cq["id"], text=reply[:190])
            msg = cq.get("message") or {}
            if msg.get("message_id"):
                await self._api("editMessageReplyMarkup", chat_id=self.chat_id, message_id=msg["message_id"],
                                reply_markup={"inline_keyboard": []})
            await self.send(html.escape(reply))  # buton cevapları düz metin ("<" gibi karakterler HTML'i bozmasın)
            return
        msg = u.get("message") or u.get("channel_post") or {}
        if str((msg.get("chat") or {}).get("id", "")) != self.chat_id:
            return
        text = (msg.get("text") or "").strip()
        if not text.startswith("/"):
            return
        cmd = text.split()[0][1:].split("@")[0].lower()
        cmd = ALIASES.get(cmd, cmd)
        fn = self.handlers.get(cmd)
        if fn:
            await self.reply(await _maybe(fn()))   # işleyici sync ya da async olabilir (/kadro sync)
        else:
            await self.send("Bilinmeyen komut. /yardim")

    async def aclose(self):
        await self.client.aclose()


async def _maybe(x):
    """Değer ya da awaitable → değer."""
    return await x if inspect.isawaitable(x) else x
