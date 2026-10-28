"""Yerel web sunucusu (127.0.0.1): panel + API. Dışarıya açılmaz.

GET  /api/durum                 canlı durum (sol ekran)            GET /api/ofis       personel, kadro, vardiya, son olaylar
GET  /api/oda/{kod}             oda sayfası verisi                 GET /api/kurallar   Sekreter kural kitabı
GET  /api/konsey                kararlar                           GET /api/cuzdan     cüzdanlar + içerik
GET  /api/trader/{id}           trader karnesi                     GET /api/soz/{kod}  karakter sözü (balon)
GET  /api/kart.png              Telegram durum kartı önizleme      GET /api/saglik     sistem sağlığı
POST /api/cek                   {taraf, sol | fazla}               POST /api/ana_cuzdan {adres}
POST /api/ayar                  {yol: değer}  (konsey: patron emri)  POST /api/durdur {taraf, durdur}
POST /api/telegram              {aktif}                             POST /api/gercek/{adim}  gerçeğe geçiş sihirbazı
POST /api/telegram/test         {tur: durum|gunsonu|soz}
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

from aiohttp import web

from . import SURUM, durum as DR
from .gorsel.kart import ciz_kart
from .trader import ad
from .zincir.cuzdan import gecerli_solana_adresi

log = logging.getLogger("sunucu")
WEB = __import__("pathlib").Path(__file__).resolve().parent / "web"
GORSEL = WEB.parent / "gorsel"
BASLAMA = time.time()


@web.middleware
async def _onbelleksiz(req, handler):
    """Panel dosyaları hiç önbelleğe alınmaz: pencere her yenilemede diskteki son sürümü alır."""
    yan = await handler(req)
    if req.path == "/" or req.path.startswith("/web/"):
        yan.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        yan.headers["Pragma"] = "no-cache"
        if req.path.endswith(".webp"):               # 24 Eki: aiohttp kendi mime tablosunda webp yok (octet-stream veriyordu)
            yan.headers["Content-Type"] = "image/webp"
    return yan


PANEL_BASLIK = "X-Etre-Panel"


def _izinli_host(req) -> bool:
    port = req.url.port or 80
    return req.host in (f"127.0.0.1:{port}", f"localhost:{port}", "127.0.0.1", "localhost")


@web.middleware
async def _guvenlik(req, handler):
    """24 Eki: yerel panel başka sitelerden korunur.
    * Host yalnız 127.0.0.1 / localhost (DNS yeniden bağlama ile dış sitenin panel verisini okuması engellenir).
    * POST /api/* yalnız panelin kendi isteği: özel başlık (tarayıcı başka kökenden bunu ön-denetimsiz gönderemez) ve
      Origin varsa yerel olmalı. Önceden herhangi bir web sayfası düz metin POST ile ana cüzdan adresini değiştirip
      çekim isteyebilir, gerçeğe geçiş adımlarını tetikleyebilirdi (req.json() içerik türüne bakmıyor)."""
    if not _izinli_host(req):
        return web.json_response({"hata": "izin yok"}, status=403)
    if req.method not in ("GET", "HEAD") and req.path.startswith("/api/"):
        org = req.headers.get("Origin")
        if req.headers.get(PANEL_BASLIK) != "1" or (org and org.split("://", 1)[-1] not in (req.host, f"127.0.0.1:{req.url.port}",
                                                                                           f"localhost:{req.url.port}")):
            log.warning("panel: yetkisiz POST reddedildi %s (Origin %s)", req.path, org)
            return web.json_response({"hata": "izin yok"}, status=403)
    return await handler(req)


def web_imzasi() -> str:
    """web/ altındaki her dosyanın (ad, boyut, değişme zamanı) özeti + motor açılış anı."""
    import zlib
    h = 0
    for p in sorted(WEB.rglob("*")):
        if p.is_file():
            st = p.stat()
            h = zlib.crc32(f"{p.name}:{st.st_size}:{st.st_mtime_ns}".encode(), h)
    return f"{h:08x}-{int(BASLAMA)}"


def gorsel_eski_mi() -> bool:
    """Ofis çizim kodu, üretilmiş görsellerden yeniyse True."""
    hedef = [WEB / n for n in ("izo_atlas.png", "izo.json", "izo_zemin_gun.png")]
    if not all(p.exists() for p in hedef):
        return True
    kaynak = max(p.stat().st_mtime for p in GORSEL.glob("*.py"))
    return kaynak > min(p.stat().st_mtime for p in hedef)


def _js(veri, durum=200):
    return web.json_response(veri, status=durum, dumps=lambda o: json.dumps(o, ensure_ascii=False, default=str))


class Sunucu:
    def __init__(self, m):
        self.m = m
        self.app = web.Application(client_max_size=1 << 20, middlewares=[_guvenlik, _onbelleksiz])
        self.uretiliyor = False
        r = self.app.router
        r.add_get("/", self.ana)
        r.add_get("/api/durum", self.durum)
        r.add_get("/api/ofis", self.ofis)
        r.add_get("/api/akis", self.akis)
        r.add_get("/api/oda/{kod}", self.oda)
        r.add_get("/api/kurallar", self.kurallar)
        r.add_get("/api/konsey", self.konsey)
        r.add_get("/api/cuzdan", self.cuzdan)
        r.add_get("/api/trader/{id}", self.trader)
        r.add_get("/api/soz/{kod}", self.soz)
        r.add_get("/api/sahne", self.sahne_sozleri)
        r.add_get("/api/kart.png", self.kart)
        r.add_get("/api/saglik", self.saglik)
        r.add_get("/api/ping", lambda _: _js({"ok": True, "surum": SURUM}))
        r.add_get("/api/surum", self.surum)
        r.add_post("/api/cek", self.cek)
        r.add_post("/api/ana_cuzdan", self.ana_cuzdan)
        r.add_post("/api/ayar", self.ayar)
        r.add_post("/api/durdur", self.durdur)
        r.add_post("/api/telegram", self.telegram)
        r.add_post("/api/telegram/test", self.telegram_test)
        r.add_post("/api/gercek/{adim}", self.gercek)
        r.add_static("/web/", WEB, show_index=False)
        self._onbellek: dict = {}

    async def baslat(self):
        run = web.AppRunner(self.app, access_log=None)
        await run.setup()
        port = int(self.m.ayar.get("web.port"))
        await web.TCPSite(run, "127.0.0.1", port).start()
        log.info("panel http://127.0.0.1:%d", port)
        if gorsel_eski_mi():
            asyncio.get_running_loop().create_task(self._gorsel_uret())

    async def _gorsel_uret(self):
        """Çizim kodu değişmişse ofis görsellerini yeniden üret; bitene kadar panel eski sürümde kalır."""
        self.uretiliyor = True
        try:
            # 24 Eki v6: HD üretim ağır (mobilya 4×, insan ışın yürütme, HD zemin) -> AYRI SÜREÇ: motorun olay döngüsü GIL
            # yüzünden takılmaz; süreç kendi içinde insan karelerini çekirdeklere dağıtır (motor içinde çoklu süreç güvenli değil)
            import sys as _sys
            t0 = time.time()
            sp = await asyncio.create_subprocess_exec(
                _sys.executable, "-X", "utf8", "-m", "etre2.gorsel.ofis", cwd=str(WEB.parent.parent),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                # 24 Eki: düşük öncelik (havuz işçileri de devralır) — makine 16 GB, ani kapanmalar yaşandı
                creationflags=getattr(__import__("subprocess"), "CREATE_NO_WINDOW", 0) | 0x00004000)   # BELOW_NORMAL
            cikti, hata = await sp.communicate()
            if sp.returncode != 0:
                raise RuntimeError((hata or b"").decode("utf-8", "replace")[-800:])
            from .gorsel import izo as _izo
            _izo.onbellek_sifirla()                     # Telegram sahnesi yeni dosyaları okusun
            log.info("ofis görselleri yeniden üretildi (%.1f sn): %s", time.time() - t0,
                     (cikti or b"").decode("utf-8", "replace").strip()[-300:])
        except Exception:  # noqa: BLE001
            log.exception("ofis görselleri üretilemedi")
        finally:
            self.uretiliyor = False
            self._onbellek.pop("surum", None)

    async def surum(self, _):
        """Panel 3 sn'de bir sorar; değer değişince kendini yeniler (görsel üretimi sürerken 'hazir' false)."""
        if self.uretiliyor:
            return _js({"hazir": False})
        return _js({"hazir": True, "imza": self._cache("surum", 1.5, web_imzasi), "surum": SURUM})

    def _buda(self):
        """24 Eki: önbellek anahtarı istek sorgusunu içeriyor (oda:kod:sorgu) -> farklı sorgularla sınırsız büyüyebilirdi."""
        if len(self._onbellek) > 200:
            sinir = time.time() - 300
            self._onbellek = {k: v for k, v in self._onbellek.items() if v[0] >= sinir}

    def _cache(self, ad_: str, ttl: float, fn):
        v = self._onbellek.get(ad_)
        if v and time.time() - v[0] < ttl:
            return v[1]
        r = fn()
        self._onbellek[ad_] = (time.time(), r)
        return r

    async def ana(self, _):
        return web.FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})

    async def durum(self, req):
        v = self._cache("durum", 2.0, lambda: DR.tum(self.m))
        # 24 Eki: panel 4 sn'de bir ister; seri_tum (~70 KB) dakikalarca aynı. Panel elindeki serinin son damgasını
        # ?seri=<spot_ts>,<kal_ts> ile bildirir, aynıysa gönderilmez (WebView'de çekme yolu belleği büyütüyordu).
        bilinen = (req.query.get("seri") or "").split(",")
        if len(bilinen) == 2:
            v = dict(v)
            for i, t in enumerate(("spot", "kaldirac")):
                s = v[t].get("seri_tum") or []
                if s and bilinen[i] == str(s[-1][0]):
                    v[t] = {k: x for k, x in v[t].items() if k != "seri_tum"}
        return _js(v)

    async def ofis(self, _):
        def yap():
            m = self.m
            kadro = {}
            for taraf, od in (("spot", "spot_oda"), ("kaldirac", "kaldirac_oda")):
                kadro[od] = [{"id": t["id"], "ad": ad(t), "puan": t.get("puan"), "deneme": t["durum"] == "deneme"}
                             for t in sorted(m.kayit.liste(taraf, ("oda", "deneme")), key=lambda t: t["id"])][:20]
            olay = m.db.q("SELECT id, ts, tur, taraf, metin, veri FROM olay WHERE id > ? AND tur IN"
                          " ('acilis','kapanis','kismi','kadro','uyari','cekim','karar') ORDER BY id DESC LIMIT 30",
                          (int(m.db.val("SELECT COALESCE(MAX(id),0) FROM olay", (), 0)) - 400,))
            return {"kadro": kadro, "olay": olay, "saat": time.localtime().tm_hour, "ts": time.time(),
                    "acik": {t: m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='acik'",
                                         (t,), 0) for t in ("spot", "kaldirac")}}
        return _js(self._cache("ofis", 3.0, yap))

    async def akis(self, _):
        def yap():
            m = self.m
            t0 = time.time() - 3600
            olay = m.db.q("SELECT id, ts, tur, taraf, metin, veri FROM olay WHERE ts>=? AND (tur IN ('acilis','kapanis',"
                          "'kismi','atla','uyari','cekim','ara') OR (tur='kadro' AND onem>=3)) ORDER BY id DESC LIMIT 12",
                          (time.time() - 6 * 3600,))
            oda = m.db.val("SELECT COUNT(*) FROM sinyal s JOIN trader t ON t.id=s.trader_id WHERE s.alinan_ts>=? AND"
                           " t.durum IN ('oda','deneme')", (t0,), 0)
            say = {"oda_sinyal": oda,
                   "sinyal": m.db.val("SELECT COUNT(*) FROM sinyal WHERE alinan_ts>=?", (t0,), 0),
                   "golge": m.db.val("SELECT COUNT(*) FROM pozisyon WHERE defter='lab' AND acilis_ts>=?", (t0,), 0),
                   "ana": m.db.val("SELECT COUNT(*) FROM pozisyon WHERE defter='ana' AND acilis_ts>=?", (t0,), 0)}
            return {"olay": olay, "sayim": say}
        return _js(self._cache("akis", 3.0, yap))

    async def oda(self, req):
        from .odalar import oda_verisi
        kod = req.match_info["kod"]
        try:
            # 24 Eki: kısa önbellek (uygulama + tarayıcı aynı odayı 8 sn'de bir ister; keşif hesabı 1,4 sn sürüyor)
            sorgu = dict(req.query)
            anahtar = f"oda:{kod}:{sorted(sorgu.items())}"
            v = self._onbellek.get(anahtar)
            if v and time.time() - v[0] < (60 if kod == "kesif" else 4):
                return _js(v[1])
            veri = await asyncio.to_thread(oda_verisi, self.m, kod, sorgu)
            self._buda()
            self._onbellek[anahtar] = (time.time(), veri)
            return _js(veri)
        except KeyError:
            return _js({"hata": "oda yok"}, 404)

    async def kurallar(self, _):
        return _js(self.m.ayar.kurallar())

    async def konsey(self, _):
        rows = self.m.db.q("SELECT * FROM oneri ORDER BY id DESC LIMIT 60")
        for r in rows:
            r["oylar"] = json.loads(r["oylar"] or "{}")
            r["degisiklik"] = json.loads(r["degisiklik"] or "{}")
        return _js(rows)

    async def cuzdan(self, _):
        from .odalar import cuzdan_verisi
        return _js(await cuzdan_verisi(self.m))

    async def trader(self, req):
        from .odalar import trader_karnesi
        try:
            tid = int(req.match_info["id"])
        except ValueError:
            return _js({"hata": "geçersiz trader numarası"}, 400)
        return _js(trader_karnesi(self.m, tid))

    async def soz(self, req):
        try:
            from .sozler import soz
            return _js({"metin": soz(req.match_info["kod"], self.m, ofis=True)})
        except Exception:  # noqa: BLE001
            return _js({"metin": None})

    async def sahne_sozleri(self, req):
        """Ofis patron sahneleri için replik havuzları (panel ofisi: para sayma, puro, sekreter)."""
        from .sozler import sahne as SH
        from .sozler import flort as FL
        from .sozler.ask import ASK
        return _js({"ask": ASK, "para": SH.PARA, "puro": SH.PURO, "sekreter": SH.SEKRETER, "flort": FL.FLORT,
                    "kadin_soz": FL.KADIN_SOZ, "cikis": FL.CIKIS, "giris": FL.GIRIS})

    async def kart(self, req):
        gun = req.query.get("gun") == "1"
        veri = DR.tum(self.m)
        if gun:
            png = await asyncio.to_thread(ciz_kart, veri, "gün sonu özeti",
                                          {t: DR.gun_ozeti(self.m, t) for t in ("spot", "kaldirac")})
        else:
            png = await asyncio.to_thread(ciz_kart, veri)
        return web.Response(body=png, content_type="image/png", headers={"Cache-Control": "no-store"})

    async def saglik(self, _):
        m = self.m
        d = m.ajanlar.kod["denetci"].saglik() if m.ajanlar else {}
        d.update(kalite=getattr(getattr(m, "kalite", None), "durum", {}),
                 izleyici=[m.izleyici_oda.durum(), m.izleyici_aday.durum(), m.pump_akis.durum()], hl=m.kal_izle.durum_ozet(),
                 fomo=m.fomo.durum(), telegram={"aktif": bool(m.ayar.get("telegram.aktif")),
                                                "saatlik": m.haberci.api.saatlik() if m.haberci else 0,
                                                "cakisma": m.haberci.api.cakisma if m.haberci else 0},
                 motor={"baslangic": m.basladi, "sinyal": m.say, "surum": SURUM,
                        "bekci": getattr(m, "say_bekci", None),
                        "son_calisma": {r["k"].split(":", 1)[1]: float(r["v"]) for r in
                                        m.db.q("SELECT k, v FROM meta WHERE k LIKE 'dongu_son:%'")}})
        return _js(d)

    # ------------------------------------------------------------------ eylemler
    async def _govde(self, req) -> dict:
        try:
            return await req.json()
        except Exception:  # noqa: BLE001
            return {}

    async def cek(self, req):
        g = await self._govde(req)
        hedef = self.m.ayar.get("anahtar.ana_cuzdan")
        if not hedef:
            return _js({"hata": "Önce ana cüzdan adresini girin"}, 400)
        taraf = "kaldirac" if g.get("taraf") == "kaldirac" else "spot"
        try:
            if g.get("fazla"):
                cid = self.m.kasa.cekim_iste(taraf, None, hedef, hepsi_fazla=True)
            else:
                cid = self.m.kasa.cekim_iste(taraf, float(str(g.get("sol")).replace(",", ".")), hedef)
        except (ValueError, TypeError) as e:
            return _js({"hata": str(e)}, 400)
        self.m.db.olay("cekim", f"{taraf}: çekim talebi #{cid} alındı (en yakın güvenli anda gönderilecek)", taraf=taraf, onem=2)
        return _js({"ok": True, "id": cid})

    async def ana_cuzdan(self, req):
        g = await self._govde(req)
        a = (g.get("adres") or "").strip()
        if not gecerli_solana_adresi(a):
            return _js({"hata": "Geçerli bir Solana cüzdan adresi değil"}, 400)
        if a in (self.m.spot_cuzdan.adres,):
            return _js({"hata": "Botun kendi adresi ana cüzdan olamaz"}, 400)
        self.m.ayar.ayarla({"anahtar.ana_cuzdan": a}, "panel")
        self.m.db.olay("sistem", f"Ana cüzdan adresi ayarlandı: {a[:4]}…{a[-4:]}", onem=2)
        return _js({"ok": True})

    async def ayar(self, req):
        g = await self._govde(req)
        if not g:
            return _js({"hata": "boş"}, 400)
        korumali = [k for k in g if k.startswith(("anahtar.", "genel.mod_"))]
        if korumali:
            return _js({"hata": f"bu ayar buradan değişmez: {', '.join(korumali)}"}, 400)
        if self.m.ajanlar:
            o = self.m.ajanlar.konsey.kullanici_komutu(g, "Panel ayarı")
            return _js({"ok": True, "karar": o})
        self.m.ayar.ayarla(g, "panel")
        return _js({"ok": True})

    async def durdur(self, req):
        g = await self._govde(req)
        taraf = "kaldirac" if g.get("taraf") == "kaldirac" else "spot"
        deg = {f"genel.durdur_{taraf}": bool(g.get("durdur"))}
        if self.m.ajanlar:
            self.m.ajanlar.konsey.kullanici_komutu(deg, f"Panel: {taraf} {'dur' if g.get('durdur') else 'devam'}")
        else:
            self.m.ayar.ayarla(deg, "panel")
        return _js({"ok": True})

    async def telegram(self, req):
        g = await self._govde(req)
        self.m.ayar.ayarla({"telegram.aktif": bool(g.get("aktif"))}, "panel")
        return _js({"ok": True})

    async def telegram_test(self, req):
        g = await self._govde(req)
        h = self.m.haberci
        if not h or not h.api.token:
            return _js({"hata": "Telegram anahtarı yok"}, 400)
        tur = g.get("tur", "durum")
        if tur == "gunsonu":
            ok = await h.gunsonu_gonder()
        elif tur == "soz":
            ok = await h.soz_gonder(g.get("kod"))
        else:
            ok = await h.durum_gonder()
        return _js({"ok": bool(ok)})

    async def gercek(self, req):
        from .gercek import Gecis
        adim = req.match_info["adim"]
        g = await self._govde(req)
        try:
            return _js(await Gecis(self.m).adim(adim, g))
        except Exception as e:  # noqa: BLE001
            log.exception("gerçeğe geçiş adımı %s", adim)
            return _js({"ok": False, "hata": str(e)[:300]}, 400)
