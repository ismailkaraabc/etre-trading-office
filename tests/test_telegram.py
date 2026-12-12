"""Telegram testleri (24 Eki tarama 12): gönderilemeyen bülten olayları kaybolmaz (geri çekilmeyle yeniden denenir);
fotoğraf altyazısındaki bozuk HTML görseli düşürmez; ofis/söz/flört özellikleri ve komutları yok (10 Kas).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_telegram.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

import etre2.gorsel.bulten as BU  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.telegram.api import TgApi  # noqa: E402
from etre2.telegram.bot import Haberci  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Api:
    def __init__(self):
        self.calisir, self.n = False, 0

    async def foto(self, *a, **k):
        self.n += 1
        return self.calisir

    async def album(self, *a, **k):          # 28 Kas: durum sayfaları albüm olarak gider
        self.n += 1
        return self.calisir

    async def mesaj(self, *a, **k):
        self.n += 1
        return self.calisir


class Yanit:
    def __init__(self, j):
        self.j, self.status_code = j, 200 if j.get("ok") else 400

    def json(self):
        return self.j


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        A = Ayar(Path(td) / "s.json")
        db = DB(Path(td) / "t.db", SEMA)
        m = type("M", (), {"ayar": A, "db": db, "kayit": Kayit(db)})()
        h = Haberci.__new__(Haberci)
        h.m, h.api = m, Api()
        BU._satirlar = lambda o, k: ["satır"]
        BU.ciz_bulten = lambda *a: b"png"
        oid = db.olay("sistem", "deneme")
        db.x("UPDATE olay SET ts=? WHERE id=?", (time.time() - 120, oid))
        await h._olaylar()
        ok(db.val("SELECT tg FROM olay WHERE id=?", (oid,)) == 0 and h._bulten_bekle > time.time(),
           "gönderilemeyen bülten bekletildi, olay kaybolmadı")
        n = h.api.n
        await h._olaylar()
        ok(h.api.n == n, "geri çekilme süresinde yeniden denenmedi")
        h._bulten_bekle = 0
        h.api.calisir = True
        await h._olaylar()
        ok(db.val("SELECT tg FROM olay WHERE id=?", (oid,)) == 1 and h._bulten_hata == 0, "ağ düzelince gönderildi")

        # 10 Kas: ofis kaldırıldı — ofis/söz/flört komutları ve zamanlayıcıları yok
        from etre2.telegram import bot as BOT
        ok(not {"ofis", "patron", "flort"} & {k for k, _ in BOT.KOMUTLAR}, "Telegram menüsünde ofis komutu yok")
        ok(not any(hasattr(Haberci, a) for a in ("_flort_zamani", "_soz_zamani", "_sahne_zamani", "_cift_zamani", "soz_gonder")),
           "ofis zamanlayıcıları yok")
        ok(await Haberci.cevap(h, "ofis", []) is None, "/ofis artık bilinmeyen komut")

        # 29 Kas: /durum ve /gunluk iki sayfa (liste) döndürür; komut yolu albüm göndermeli (28 Kas'ta foto(liste) ile hata veriyordu)
        class Kayitci:
            def __init__(self):
                self.cagri = []

            async def album(self, sayfalar, altyazi="", sohbet=None, **k):
                self.cagri.append(("album", len(sayfalar), altyazi, sohbet))
                return True

            async def foto(self, png, altyazi="", sohbet=None, **k):
                self.cagri.append(("foto", type(png).__name__, altyazi, sohbet))
                return isinstance(png, (bytes, bytearray))

            async def mesaj(self, *a, **k):
                self.cagri.append(("mesaj",))
                return True
        eski_api = h.api
        h.api = Kayitci()
        h._kart = lambda gun=False: [b"s1", b"s2"]
        h.yetki = lambda k, kimden: None
        await h.komut("/durum@bot", "-5", "1")
        ok(h.api.cagri == [("album", 2, "", "-5")], f"/durum iki sayfayı albüm olarak gönderir ({h.api.cagri})")
        h.api.cagri.clear()
        await h.komut("/gunluk", "-5", "1")
        ok(h.api.cagri and h.api.cagri[0][:2] == ("album", 2) and "özeti" in h.api.cagri[0][2], "/gunluk iki sayfa + altyazı albüm olarak gider")
        h.api.cagri.clear()
        ok(await h.durum_gonder("-7") and h.api.cagri == [("album", 2, "", "-7")], "durum_gonder albüm kullanır")
        h.api = eski_api

        # foto: bozuk HTML altyazı -> düz metinle yeniden
        A.ayarla({"anahtar.telegram_token": "123:abc", "anahtar.telegram_chat_id": "-1"}, "test")
        api = TgApi(A)
        istekler = []

        async def post(url, data=None, files=None, timeout=None, json=None):
            istekler.append(dict(data or {}))
            return Yanit({"ok": False, "description": "Bad Request: can't parse entities"} if len(istekler) == 1
                         else {"ok": True})
        api.c.post = post
        api._son = 0
        sonuc = await api.foto(b"png", "<b>bozuk")
        ok(sonuc and "parse_mode" not in istekler[1] and istekler[1]["caption"] == "bozuk", "altyazı HTML yedeği")
        await api.kapat()
        db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
