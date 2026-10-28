"""Güvenlik testleri (24 Eki tarama 11): panel başka sitelerden tetiklenemez (Host, özel başlık, Origin); Telegram'da
çekim adresi / gerçek mod değişmez, yetkili komutlar gerçek modda yönetici ister; gerçek modda hesap ↔ defter uyumsuzluğu
uyarı üretir. Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_guvenlik.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import motor as MO  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.sunucu import _guvenlik  # noqa: E402
from etre2.telegram.bot import Haberci  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def panel():
    app = web.Application(middlewares=[_guvenlik])
    app.router.add_get("/api/ping", lambda r: web.json_response({"ok": True}))
    app.router.add_post("/api/ana_cuzdan", lambda r: web.json_response({"ok": True}))
    async with TestClient(TestServer(app, host="127.0.0.1")) as c:
        port = c.server.port
        r = await c.get("/api/ping")
        ok(r.status == 200, "yerel GET serbest")
        r = await c.post("/api/ana_cuzdan", data='{"adres":"X"}', headers={"Content-Type": "text/plain"})
        ok(r.status == 403, "başlıksız (başka siteden düz metin) POST reddedildi")
        r = await c.post("/api/ana_cuzdan", json={}, headers={"X-Etre-Panel": "1"})
        ok(r.status == 200, "panelin kendi POST'u geçti")
        r = await c.post("/api/ana_cuzdan", json={}, headers={"X-Etre-Panel": "1", "Origin": "https://kotu.example"})
        ok(r.status == 403, "yabancı Origin reddedildi")
        r = await c.post("/api/ana_cuzdan", json={}, headers={"X-Etre-Panel": "1", "Origin": f"http://127.0.0.1:{port}"})
        ok(r.status == 200, "yerel Origin geçti")
        r = await c.get("/api/ping", headers={"Host": f"kotu.example:{port}"})
        ok(r.status == 403, "yabancı Host (DNS yeniden bağlama) reddedildi")


class Hl:
    def __init__(self, szi):
        self.szi = szi

    async def durum(self, adres):
        return {"assetPositions": [{"position": {"coin": "BTC", "szi": str(self.szi), "entryPx": "1", "leverage": {"value": 3}}}]}


async def sunucu_kucuk():
    from etre2.sunucu import Sunucu
    s = Sunucu.__new__(Sunucu)
    s._onbellek = {f"oda:x:{i}": (time.time() - 600, {}) for i in range(250)}
    s._onbellek["taze"] = (time.time(), {})
    s._buda()
    ok(list(s._onbellek) == ["taze"], "panel önbelleği budandı")
    req = type("R", (), {"match_info": {"id": "abc"}})()
    r = await s.trader(req)
    ok(r.status == 400, "geçersiz trader numarası 400")


async def main():
    await panel()
    await sunucu_kucuk()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        A = Ayar(Path(td) / "s.json")
        db = DB(Path(td) / "t.db", SEMA)
        h = Haberci.__new__(Haberci)
        h.m = type("M", (), {"ayar": A, "ajanlar": object(), "db": db})()
        ok(h.yetki("ayar", "111") is None, "sim modda yönetici yokken /ayar serbest")
        ok(h.yetki("dur", "") is None, "/dur herkese açık")
        cev = await h.cevap("ayar", ["anahtar.ana_cuzdan", "SALDIRGAN"])
        ok("değiştirilemez" in cev and not A.get("anahtar.ana_cuzdan"), "Telegram'dan çekim adresi değişmedi")
        cev = await h.cevap("ayar", ["genel.mod_spot", "gercek"])
        ok("değiştirilemez" in cev and A.get("genel.mod_spot") == "sim", "Telegram'dan gerçek moda geçilemez")
        A.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
        ok(h.yetki("cek", "111") is not None, "gerçek modda yönetici tanımsızken /cek reddedildi")
        A.ayarla({"telegram.yonetici": ["222"]}, "test")
        ok(h.yetki("cek", "111") is not None and h.yetki("cek", "222") is None, "yalnız yönetici /cek verebilir")

        # hesap mutabakatı (kaldıraç gerçek): hesapta defterden fazla boy -> uyarı, aynı sorun 6 sa'te bir
        db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", varlik="BTC", yon="long", durum="acik", gercek=1,
                                 kalan=1.0, miktar=1.0, acilis_ts=time.time()))
        m = MO.Motor.__new__(MO.Motor)
        m.ayar, m.db, m.hl = A, db, Hl(1.5)
        m.kal_cuzdan = type("C", (), {"adres": "0xbiz"})()
        m.spot_cuzdan = type("S", (), {"var": lambda self: False})()
        s = await m.hesap_mutabakat()
        ok(len(s) == 1 and db.val("SELECT COUNT(*) FROM olay WHERE tur='uyari' AND metin LIKE 'Hesap%'", (), 0) == 1,
           f"hesap ↔ defter uyumsuzluğu uyarıldı ({s})")
        await m.hesap_mutabakat()
        ok(db.val("SELECT COUNT(*) FROM olay WHERE tur='uyari' AND metin LIKE 'Hesap%'", (), 0) == 1, "uyarı tekrarlanmadı")
        m.hl = Hl(1.0)
        ok(await m.hesap_mutabakat() == [], "eşitken uyarı yok")
        db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
