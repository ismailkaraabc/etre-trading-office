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


_ETIKET = r"/?(?:b|i|u|s|code|pre|a|strong|em|blockquote|tg-spoiler)\b[^<>]*>"


def html_guvenli(metin: str) -> str:
    """24 Kas (Neon denetimi, doğrulandı): metindeki ham '<' ("<10k", "kapanış 36 < 60") Telegram HTML'ini bozuyor, yedek
    temizleyici de '<' ile sonraki '>' arasındaki bütün metni siliyordu. Bilinen etiket başlatmayan her '<' kaçışlanır."""
    return re.sub(r"<(?!" + _ETIKET + ")", "&lt;", metin or "")


def etiketsiz(metin: str) -> str:
    """Düz metin yedeği: yalnız bilinen etiketler silinir, kaçışlar açılır."""
    import html as _h
    return _h.unescape(re.sub(r"<" + _ETIKET, "", metin or ""))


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
        # 3 Ara (dış inceleme, doğrulandı): kilitsizken aynı anda bekleyen görevler birlikte uyanıp aralığı paylaşıyordu
        if self.__dict__.get("_hiz_kilit") is None:
            self._hiz_kilit = asyncio.Lock()
        async with self._hiz_kilit:
            bek = 1.1 - (time.monotonic() - self._son)      # grup sohbeti: ~1 mesaj/sn
            if bek > 0:
                await asyncio.sleep(bek)
            self._son = time.monotonic()

    async def mesaj(self, metin: str, sohbet: str | None = None, sessiz: bool = True, dugmeler=None) -> bool:
        if not self.token:
            return False
        await self._hiz()
        metin = html_guvenli(metin)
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
                    g["text"] = etiketsiz(g["text"])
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

    async def album(self, pngler: list[bytes], altyazi: str = "", sohbet: str | None = None, sessiz: bool = True) -> bool:
        """28 Kas: durum SAYFALARI tek albüm olarak gider (sendMediaGroup; kaydırılır). Altyazı ilk görselde. Albüm gönderilemezse
        sayfalar tek tek fotoğraf olarak denenir (bilgi kaybolmasın). Tek görselde doğrudan foto()."""
        if not self.token or not pngler:
            return False
        if len(pngler) == 1:
            return await self.foto(pngler[0], altyazi, sohbet=sohbet, sessiz=sessiz)
        import json as _json
        await self._hiz()
        altyazi = html_guvenli(altyazi)
        gorseller = [await asyncio.to_thread(self._jpeg, p, 92) for p in pngler]
        medya = [{"type": "photo", "media": f"attach://s{i}"} for i in range(len(gorseller))]
        if altyazi.strip():
            medya[0].update(caption=altyazi[:MAKS_ALTYAZI], parse_mode="HTML")
        veri = {"chat_id": sohbet or self.sohbet, "media": _json.dumps(medya), "disable_notification": "true" if sessiz else "false"}
        dosya = {f"s{i}": (ad, g, tur) for i, (g, ad, tur) in enumerate(gorseller)}
        t0 = time.monotonic()
        for i in range(2):
            try:
                r = await self.c.post(self._url("sendMediaGroup"), data=veri, files=dosya, timeout=httpx.Timeout(120, connect=15))
                j = r.json()
                if j.get("ok"):
                    self.gonderilen.append(time.time())
                    if time.monotonic() - t0 > 20:
                        log.info("Telegram albüm gönderildi (%d görsel, %d KB, %.1f sn)", len(gorseller), sum(len(g[0]) for g in gorseller) // 1024,
                                 time.monotonic() - t0)
                    return True
                if r.status_code == 429:
                    await asyncio.sleep(float((j.get("parameters") or {}).get("retry_after") or 3))
                    continue
                log.warning("Telegram albüm: %s", str(j.get("description"))[:150])
                break
            except httpx.ReadTimeout:
                # yanıt gelmedi ama Telegram albümü almış olabilir: yeniden gönderip çoğaltma
                log.warning("Telegram albüm ağı: ReadTimeout (%.0f sn); yeniden gönderilmedi", time.monotonic() - t0)
                self.hata += 1
                return False
            except (httpx.HTTPError, ValueError) as e:
                log.warning("Telegram albüm ağı: %s (%.0f sn)", type(e).__name__, time.monotonic() - t0)
                await asyncio.sleep(3)
        tamam = True
        for n, p in enumerate(pngler):                     # yedek yol: tek tek
            tamam = await self.foto(p, altyazi if n == 0 else "", sohbet=sohbet, sessiz=sessiz, yedek_metin=n == 0) and tamam
        return tamam

    @staticmethod
    def _jpeg(png: bytes, kalite: int = 88) -> tuple[bytes, str, str]:
        """15 Kas: büyük PNG kart JPEG'e çevrilir. 20:09'dan beri her sendPhoto 60 sn'de ReadTimeout veriyordu; aynı kart
        geçersiz sohbete 0,3 sn'de yükleniyordu (yükleme yolu sağlam) -> takılma Telegram'ın 1280x3600 PNG işlemesinde.
        JPEG (kalite 88) hem küçük hem Telegram'ın kendi dönüşümüne gerek bırakmaz. Çevrilemezse PNG aynen gider."""
        if len(png) < 120_000 or png[:4] != b"\x89PNG":
            return png, "etre.png", "image/png"
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(png)).convert("RGB")
            b = io.BytesIO()
            im.save(b, "JPEG", quality=kalite, optimize=True, progressive=True, subsampling=0 if kalite >= 90 else 2)
            return b.getvalue(), "etre.jpg", "image/jpeg"
        except Exception:  # noqa: BLE001
            return png, "etre.png", "image/png"

    async def foto(self, png: bytes, altyazi: str = "", sohbet: str | None = None, sessiz: bool = True,
                   yedek_metin: bool = True) -> bool:
        if not self.token:
            return False
        await self._hiz()
        altyazi = html_guvenli(altyazi)
        veri = {"chat_id": sohbet or self.sohbet, "caption": altyazi[:MAKS_ALTYAZI], "parse_mode": "HTML",
                "disable_notification": "true" if sessiz else "false"}
        gorsel, ad, tur = await asyncio.to_thread(self._jpeg, png)
        zaman_asimi = 0
        for i in range(3):
            t0 = time.monotonic()
            try:
                r = await self.c.post(self._url("sendPhoto"), data=veri, files={"photo": (ad, gorsel, tur)},
                                      timeout=httpx.Timeout(90, connect=15))
                j = r.json()
                if j.get("ok"):
                    self.gonderilen.append(time.time())
                    if zaman_asimi or time.monotonic() - t0 > 20:
                        log.info("Telegram foto gönderildi (%d KB %s, %.1f sn, %d. deneme)", len(gorsel) // 1024, tur,
                                 time.monotonic() - t0, i + 1)
                    return True
                if "parse" in str(j.get("description") or "").lower() and "parse_mode" in veri:
                    # 24 Eki: altyazıdaki HTML bozuksa görsel kaybolmasın (mesaj() gibi düz metne düşer)
                    veri.pop("parse_mode", None)
                    veri["caption"] = etiketsiz(veri["caption"])
                    continue
                if r.status_code == 429:
                    await asyncio.sleep(float((j.get("parameters") or {}).get("retry_after") or 3))
                    continue
                log.warning("Telegram foto: %s", str(j.get("description"))[:150])
                break
            except (httpx.HTTPError, ValueError) as e:
                log.warning("Telegram foto ağı: %s (%d KB %s, %.0f sn)", type(e).__name__, len(gorsel) // 1024, tur,
                            time.monotonic() - t0)
                if isinstance(e, httpx.ReadTimeout):
                    # yanıt gelmedi ama Telegram görseli almış olabilir: aynı görseli üçüncü kez yollayıp çoğaltma
                    zaman_asimi += 1
                    if zaman_asimi >= 2:
                        break
                await asyncio.sleep(3 + i * 3)
        self.hata += 1
        # 15 Kas: görsel gitmezse bilgi kaybolmasın: altyazı düz mesaj olarak gider
        # 19 Kas (dış inceleme): çağıran kendi yedek metnini gönderiyorsa (bülten) burada gönderilmez — çift mesaj oluyordu
        if yedek_metin and altyazi.strip():
            await self.mesaj(altyazi, sohbet=sohbet, sessiz=sessiz)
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
