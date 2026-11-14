"""Telegram Bot API istemcisi (sessiz gönderim varsayılan; HTML ayrıştırma hatasında düz metne düşer)."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import deque

import httpx

log = logging.getLogger("telegram")
MAKS_METIN = 4000
MAKS_ALTYAZI = 1000


class TgApi:
    def __init__(self, ayar):
        self.ayar = ayar
        self.c = httpx.AsyncClient(timeout=40)
        self.gonderilen: deque = deque(maxlen=500)
        self.hata = 0
        self.cakisma = 0
        self._son = 0.0

    @property
    def token(self) -> str:
        return self.ayar.get("anahtar.telegram_token") or ""

    @property
    def sohbet(self) -> str:
        return str(self.ayar.get("anahtar.telegram_chat_id") or "")

    def _url(self, m: str) -> str:
        return f"https://api.telegram.org/bot{self.token}/{m}"

    async def _hiz(self):
        bek = 1.1 - (time.monotonic() - self._son)          # grup sohbeti: ~1 mesaj/sn
        if bek > 0:
            await asyncio.sleep(bek)
        self._son = time.monotonic()

    async def mesaj(self, metin: str, sohbet: str | None = None, sessiz: bool = True, dugmeler=None) -> bool:
        if not self.token:
            return False
        await self._hiz()
        g = {"chat_id": sohbet or self.sohbet, "text": metin[:MAKS_METIN], "parse_mode": "HTML",
             "disable_notification": sessiz, "disable_web_page_preview": True}
        if dugmeler:
            g["reply_markup"] = {"inline_keyboard": dugmeler}
        for i in range(3):
            try:
                r = await self.c.post(self._url("sendMessage"), json=g)
                j = r.json()
                if j.get("ok"):
                    self.gonderilen.append(time.time())
                    return True
                d = str(j.get("description") or "")
                if "parse" in d.lower():
                    g.pop("parse_mode", None)
                    g["text"] = re.sub(r"<[^>]+>", "", g["text"])
                    continue
                if r.status_code == 429:
                    await asyncio.sleep(float((j.get("parameters") or {}).get("retry_after") or 3))
                    continue
                log.warning("Telegram mesaj: %s", d[:150])
                break
            except (httpx.HTTPError, ValueError) as e:
                log.warning("Telegram mesaj ağı: %s", type(e).__name__)
                await asyncio.sleep(2 + i * 2)
        self.hata += 1
        return False

    async def foto(self, png: bytes, altyazi: str = "", sohbet: str | None = None, sessiz: bool = True) -> bool:
        if not self.token:
            return False
        await self._hiz()
        veri = {"chat_id": sohbet or self.sohbet, "caption": altyazi[:MAKS_ALTYAZI], "parse_mode": "HTML",
                "disable_notification": "true" if sessiz else "false"}
        for i in range(3):
            try:
                r = await self.c.post(self._url("sendPhoto"), data=veri,
                                      files={"photo": ("etre.png", png, "image/png")}, timeout=60)
                j = r.json()
                if j.get("ok"):
                    self.gonderilen.append(time.time())
                    return True
                if "parse" in str(j.get("description") or "").lower() and "parse_mode" in veri:
                    # 24 Eki: altyazıdaki HTML bozuksa görsel kaybolmasın (mesaj() gibi düz metne düşer)
                    veri.pop("parse_mode", None)
                    veri["caption"] = re.sub(r"<[^>]+>", "", veri["caption"])
                    continue
                if r.status_code == 429:
                    await asyncio.sleep(float((j.get("parameters") or {}).get("retry_after") or 3))
                    continue
                log.warning("Telegram foto: %s", str(j.get("description"))[:150])
                break
            except (httpx.HTTPError, ValueError) as e:
                log.warning("Telegram foto ağı: %s", type(e).__name__)
                await asyncio.sleep(3 + i * 3)
        self.hata += 1
        return False

    async def cagri(self, yontem: str, veri: dict | None = None) -> dict:
        """Genel Bot API çağrısı (setMyCommands vb.). Döner: yanıt JSON'u ({} hata)."""
        if not self.token:
            return {}
        try:
            r = await self.c.post(self._url(yontem), json=veri or {}, timeout=20)
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Telegram %s: %s", yontem, type(e).__name__)
            return {}

    async def guncellemeler(self, ofset: int) -> list[dict]:
        if not self.token:
            await asyncio.sleep(10)
            return []
        try:
            r = await self.c.get(self._url("getUpdates"), params={"offset": ofset, "timeout": 25,
                                                                  "allowed_updates": '["message","edited_message","channel_post","callback_query"]'},
                                 timeout=35)
            j = r.json()
            if r.status_code == 409:
                self.cakisma += 1
                log.warning("Telegram: başka bir program aynı botu dinliyor (409) — 60 sn bekleniyor")
                await asyncio.sleep(60)
                return []
            if not j.get("ok"):                       # 10 Kas: 401/429'da bekleme yoktu, komut döngüsü API'yi dövüyordu
                await asyncio.sleep(5)
                return []
            return j.get("result") or []
        except (httpx.HTTPError, ValueError):
            await asyncio.sleep(5)
            return []

    def saatlik(self) -> int:
        cut = time.time() - 3600
        return sum(1 for t in self.gonderilen if t >= cut)

    async def kapat(self):
        await self.c.aclose()
