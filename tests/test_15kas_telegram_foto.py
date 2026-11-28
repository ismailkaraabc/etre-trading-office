"""15 Kas: Telegram foto — büyük PNG JPEG'e çevrilir; ReadTimeout'ta en çok 2 deneme (çoğaltma yok); gitmezse altyazı düz mesaj."""
from __future__ import annotations

import asyncio
import io
import sys
from pathlib import Path

import httpx
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import etre2.telegram.api as A  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Ayar(dict):
    def get(self, k, v=None):
        return {"anahtar.telegram_token": "t", "anahtar.telegram_chat_id": "1"}.get(k, v)


def png(w=1280, h=3600):
    b = io.BytesIO()
    im = Image.effect_noise((w, h), 60).convert("RGB")
    im.save(b, "PNG")
    return b.getvalue()


buyuk = png()
g, ad, tur = A.TgApi._jpeg(buyuk)
ok(tur == "image/jpeg" and ad.endswith(".jpg") and g[:2] == b"\xff\xd8", f"büyük PNG JPEG'e çevrildi ({len(buyuk) // 1024} -> {len(g) // 1024} KB)")
kucuk = png(40, 40)
ok(A.TgApi._jpeg(kucuk)[2] == "image/png", "küçük PNG olduğu gibi")
ok(A.TgApi._jpeg(b"\x89PNGbozuk" + b"0" * 200000)[2] == "image/png", "çözülemeyen görsel PNG kalır")


class SahteIstemci:
    def __init__(self, hata):
        self.hata, self.foto, self.metin = hata, 0, 0

    async def post(self, url, **kw):
        if url.endswith("sendPhoto"):
            self.foto += 1
            raise self.hata
        self.metin += 1
        return httpx.Response(200, json={"ok": True}, request=httpx.Request("POST", url))


async def ana():
    eski = asyncio.sleep

    async def hizli(_s):
        await eski(0)
    A.asyncio.sleep = hizli
    try:
        t = A.TgApi(Ayar())
        t.c = SahteIstemci(httpx.ReadTimeout("zaman aşımı"))
        r = await t.foto(kucuk, "altyazı metni")
        ok(r is False and t.c.foto == 2, f"ReadTimeout'ta 2 deneme, çoğaltma yok ({t.c.foto})")
        ok(t.c.metin == 1, "görsel gitmeyince altyazı düz mesaj olarak gitti")
        t = A.TgApi(Ayar())
        t.c = SahteIstemci(httpx.ConnectError("bağlantı"))
        await t.foto(kucuk, "")
        ok(t.c.foto == 3 and t.c.metin == 0, f"bağlantı hatasında 3 deneme, boş altyazıda mesaj yok ({t.c.foto}, {t.c.metin})")
    finally:
        A.asyncio.sleep = eski


asyncio.run(ana())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
