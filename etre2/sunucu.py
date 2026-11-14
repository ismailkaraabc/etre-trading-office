"""Yerel web sunucusu (127.0.0.1): panel + API. Dışarıya açılmaz.

GET  /api/durum                 canlı durum                        GET /api/akis       son olaylar
GET  /api/oda/{kod}             sayfa verisi (Lab, Trader, Finans…) GET /api/kurallar   kural kitabı
GET  /api/konsey                karar defteri (ayar komutları)     GET /api/cuzdan     cüzdanlar + içerik
GET  /api/trader/{id}           trader karnesi                     GET /api/saglik     sistem sağlığı
GET  /api/kart.png              Telegram durum kartı önizleme
POST /api/cek                   {taraf, sol | fazla}               POST /api/ana_cuzdan {adres}
POST /api/ayar                  {yol: değer} (karar defterine yazılır)  POST /api/durdur {taraf, durdur}
POST /api/telegram              {aktif}                             POST /api/gercek/{adim}  gerçeğe geçiş sihirbazı
POST /api/telegram/test         {tur: durum|gunsonu}
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

from aiohttp import web

from . import SURUM, durum as DR
from .gorsel.kart import ciz_kart
from .zincir.cuzdan import gecerli_solana_adresi

log = logging.getLogger("sunucu")
WEB = __import__("pathlib").Path(__file__).resolve().parent / "web"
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
    # 12 Kas: başka bir sitenin <img src=127.0.0.1:8800/api/...> ile ağır uçları (kart, bekçi yenile, keşif) tetikleyip
    # olay döngüsünü (canlı stoplar) yormasını engeller. Panelin kendi istekleri 'same-origin', elle açılan adres 'none'.
    if req.path.startswith("/api/") and req.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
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


def _bellek_dokumu(m) -> dict:
    import ctypes
    import gc
    import sys
    import threading
    from collections import Counter
    out: dict = {"is_parcacigi": threading.active_count()}
    try:                                                  # Windows: özel (commit) ve çalışma kümesi
        import ctypes.wintypes as w

        class PMC(ctypes.Structure):
            _fields_ = [("cb", w.DWORD), ("pf", w.DWORD)] + [(a, ctypes.c_size_t) for a in
                                                               ("pws", "ws", "a", "b", "c", "d", "pagefile", "ppagefile", "ozel")]
        k32, ps = ctypes.windll.kernel32, ctypes.windll.psapi
        k32.GetCurrentProcess.restype = w.HANDLE
        ps.GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]
        p = PMC()
        p.cb = ctypes.sizeof(p)
        ps.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(p), p.cb)
        out.update(ozel_mb=round(p.ozel / 1048576, 1), calisma_mb=round(p.ws / 1048576, 1))
    except Exception:  # noqa: BLE001
        pass
    say, boy = Counter(), Counter()
    for o in gc.get_objects():
        t = type(o).__name__
        say[t] += 1
        try:
            boy[t] += sys.getsizeof(o)
        except Exception:  # noqa: BLE001
            pass
    out["python_nesne_mb"] = round(sum(boy.values()) / 1048576, 1)
    out["tur"] = [{"tur": t, "n": say[t], "mb": round(b / 1048576, 1)} for t, b in boy.most_common(14)]

    def uz(yol: str):
        o = m
        try:
            for p_ in yol.split("."):
                o = getattr(o, p_)
            return len(o)
        except Exception:  # noqa: BLE001
            return None
    out["yapi"] = {y: uz(y) for y in ("kayit._onbellek", "pump_akis._aday", "fiyat._mum", "kal_izle.durum", "kal_izle.katman")}
    # büyük kaplar: motordan başlayıp öznitelik / sözlük değeri / liste öğesi boyunca 4 düzey yürünür (yalnız atomik değer
    # taşıyan sözlükler gc listesinde görünmez), sığ boyutu ≥ 1 MB olanlar yoluyla raporlanır
    buyuk, gorulen = [], set()

    def yuru(o, yol: str, d: int):
        if id(o) in gorulen or d > 4:
            return
        gorulen.add(id(o))
        if isinstance(o, (dict, set, frozenset, list, tuple, bytearray, bytes, str)) or type(o).__name__ in ("deque", "OrderedDict"):
            try:
                b = sys.getsizeof(o)
                if b >= 1 << 20:
                    buyuk.append({"yol": yol, "tur": type(o).__name__, "n": len(o), "mb": round(b / 1048576, 1)})
            except Exception:  # noqa: BLE001
                pass
        if isinstance(o, dict):
            if len(o) <= 5000:
                for k_, v in list(o.items()):
                    yuru(v, f"{yol}[{str(k_)[:20]}]", d + 1)
        elif isinstance(o, (list, tuple)) and len(o) <= 200:
            for i, v in enumerate(list(o)):
                yuru(v, f"{yol}[{i}]", d + 1)
        elif hasattr(o, "__dict__") and not isinstance(o, type) and type(o).__module__.split(".")[0] in ("etre2", "__main__"):
            for k_, v in list(vars(o).items()):
                yuru(v, f"{yol}.{k_}", d if d == 0 else d + 1)
    try:
        yuru(m, "m", 0)
    except Exception as e:  # noqa: BLE001
        out["yuru_hata"] = repr(e)
    for o in gc.get_objects():                            # gc'nin izlediği, yukarıda ulaşılamayan büyük kaplar
        if id(o) not in gorulen and isinstance(o, (dict, set, list)):
            try:
                b = sys.getsizeof(o)
            except Exception:  # noqa: BLE001
                continue
            if b >= 1 << 20:
                buyuk.append({"yol": "gc:?", "tur": type(o).__name__, "n": len(o), "mb": round(b / 1048576, 1),
                              "ornek": repr(next(iter(o), None))[:80]})
    out["buyuk"] = sorted(buyuk, key=lambda x: -x["mb"])[:40]
    return out


def _js(veri, durum=200):
    return web.json_response(veri, status=durum, dumps=lambda o: json.dumps(o, ensure_ascii=False, default=str))


class Sunucu:
    def __init__(self, m):
        self.m = m
        self.app = web.Application(client_max_size=1 << 20, middlewares=[_guvenlik, _onbelleksiz])
        r = self.app.router
        r.add_get("/", self.ana)
        r.add_get("/api/durum", self.durum)
        r.add_get("/api/detay", self.detay)
        r.add_get("/api/akis", self.akis)
        r.add_get("/api/oda/{kod}", self.oda)
        r.add_get("/api/kurallar", self.kurallar)
        r.add_get("/api/islem/{id}", self.islem)          # 9 Kas: Terminal paneli işlem ayrıntısı
        r.add_get("/api/islemler", self.islemler)
        r.add_get("/api/bekci", self.bekci)
        r.add_get("/api/konsey", self.konsey)
        r.add_get("/api/cuzdan", self.cuzdan)
        r.add_get("/api/trader/{id}", self.trader)
        r.add_get("/api/kart.png", self.kart)
        r.add_get("/api/saglik", self.saglik)
        r.add_get("/api/bellek", self.bellek)
        r.add_get("/api/ping", lambda _: _js({"ok": True, "surum": SURUM}))
        r.add_get("/api/surum", self.surum)
        r.add_post("/api/cek", self.cek)
        r.add_post("/api/ana_cuzdan", self.ana_cuzdan)
        r.add_post("/api/ayar", self.ayar)
        r.add_post("/api/durdur", self.durdur)
        r.add_post("/api/telegram", self.telegram)
        r.add_post("/api/telegram/test", self.telegram_test)
        r.add_post("/api/gercek/{adim}", self.gercek)
        r.add_post("/api/yedek/{adim}", self.yedek)          # 11 Kas: anahtar yedeği
        r.add_post("/api/anahtar/rpc3", self.rpc3_anahtar)    # 11 Kas: yan RPC (Alchemy vb.) adresi; değer hiçbir yere yazılmaz
        r.add_static("/web/", WEB, show_index=False)
        self._onbellek: dict = {}

    async def baslat(self):
        run = web.AppRunner(self.app, access_log=None)
        await run.setup()
        port = int(self.m.ayar.get("web.port"))
        await web.TCPSite(run, "127.0.0.1", port).start()
        log.info("panel http://127.0.0.1:%d", port)

    async def surum(self, _):
        """Panel 3 sn'de bir sorar; değer değişince kendini yeniler."""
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

    async def detay(self, _):
        # 29 Eki: Detay istatistikleri; tüm kapanan işlemleri tarar -> 10 sn önbellek
        return _js(self._cache("detay", 10.0, lambda: {t: DR.detay(self.m, t) for t in ("spot", "kaldirac")}))

    async def akis(self, _):
        def yap():
            m = self.m
            t0 = time.time() - 3600
            olay = m.db.q("SELECT id, ts, tur, taraf, metin, veri FROM olay WHERE ts>=? AND (tur IN ('acilis','kapanis',"
                          "'kismi','atla','uyari','cekim','ara') OR (tur='kadro' AND onem>=3)) ORDER BY id DESC LIMIT 12",
                          (time.time() - 6 * 3600,))
            # 10 Kas: 'sayim' (saatlik sinyal/gölge sayıları) kaldırıldı — yeni panel okumuyor, sinyal×trader birleşimi zaman
            # sınırı olmadan indeks tarıyordu (6,5 sn'ye kadar olay döngüsü kilidi)
            return {"olay": olay, "sayim": {}}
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

    async def islem(self, req):
        from .islem_detay import islem_detay
        try:
            pid = int(req.match_info["id"])
        except ValueError:
            return _js({"hata": "geçersiz numara"}, 400)
        v = await asyncio.to_thread(islem_detay, self.m, pid)
        return _js(v) if v else _js({"hata": "işlem yok"}, 404)

    async def islemler(self, req):
        from .islem_detay import islem_defteri
        gun = min(60.0, float(req.query.get("gun", 14) or 14))
        return _js(await asyncio.to_thread(lambda: self._cache(f"islemler:{gun}", 5.0, lambda: islem_defteri(self.m, gun))))

    async def bekci(self, req):
        """9 Kas: son bekçi karnesi (gece 04:00); ?yenile=1 ile hemen hesaplanır."""
        if req.query.get("yenile") and getattr(self.m, "bekci", None):
            await self.m.bekci.karne()
        v = self.m.db.meta("bekci_karne", "")
        return _js(json.loads(v) if v else {"kural": None, "secim": None})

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
        d = m.saglik()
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

    async def bellek(self, _):
        """12 Kas: bellek dökümü (elle çağrılır; iş parçacığında ~1–3 sn sürer). Süreç özel/çalışma belleği, iş parçacığı
        sayısı, türe göre nesne sayısı + sığ boyut ve bilinen büyük yapıların uzunlukları."""
        return _js(await asyncio.to_thread(_bellek_dokumu, self.m))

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
        eski = self.m.ayar.get("anahtar.ana_cuzdan") or ""
        self.m.ayar.ayarla({"anahtar.ana_cuzdan": a}, "panel")
        if eski and eski != a:
            # 12 Kas güvenlik: adres DEĞİŞİRSE gerçek çekimler 12 saat bekler (motor.cekim_isle). Yerel bir süreç adresi
            # değiştirip hemen çekim isteyebilirdi; Telegram uyarısı para gittikten sonra geliyordu.
            import time as _t
            self.m.db.meta_yaz("ana_cuzdan_degisti", _t.time())
            self.m.db.olay("uyari", f"Ana cüzdan adresi DEĞİŞTİ: {eski[:4]}…{eski[-4:]} → {a[:4]}…{a[-4:]} · gerçek çekimler "
                                    "12 saat bekletilecek. Bunu siz yapmadıysanız hemen panelden eski adrese döndürün.", onem=3)
            return _js({"ok": True, "bekleme_saat": 12})
        self.m.db.olay("sistem", f"Ana cüzdan adresi ayarlandı: {a[:4]}…{a[-4:]}", onem=2)
        return _js({"ok": True})

    async def rpc3_anahtar(self, req):
        """Yan RPC adresi (anahtar içerir): yalnız settings.json'a; günlük/olay/karar defterine yazılmaz. Boş = kaldır."""
        g = await self._govde(req)
        url = str(g.get("url") or "").strip()
        if url and (not url.startswith("https://") or any(ch.isspace() for ch in url) or len(url) > 400):
            return _js({"hata": "adres https:// ile başlamalı (ör. https://solana-mainnet.g.alchemy.com/v2/...)"}, 400)
        self.m.ayar.ayarla({"anahtar.rpc3_http": url, "anahtar.rpc3_ws": ""}, "panel: yan RPC")
        try:
            self.m.rpc3.kota_ts = 0.0
        except Exception:  # noqa: BLE001
            pass
        return _js({"ok": True, "tanimli": bool(url)})

    async def ayar(self, req):
        g = await self._govde(req)
        if not g:
            return _js({"hata": "boş"}, 400)
        korumali = [k for k in g if k.startswith(("anahtar.", "genel.mod_"))]
        if korumali:
            return _js({"hata": f"bu ayar buradan değişmez: {', '.join(korumali)}"}, 400)
        o = self.m.ayar_komutu(g, "Panel ayarı")
        return _js({"ok": True, "karar": o})

    async def durdur(self, req):
        g = await self._govde(req)
        taraf = "kaldirac" if g.get("taraf") == "kaldirac" else "spot"
        deg = {f"genel.durdur_{taraf}": bool(g.get("durdur"))}
        self.m.ayar_komutu(deg, f"Panel: {taraf} {'dur' if g.get('durdur') else 'devam'}")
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
        else:
            ok = await h.durum_gonder()
        return _js({"ok": bool(ok)})

    async def yedek(self, req):
        """Anahtar yedeği: goster (onay metni şart) -> dogrula (3 parça). Yanıt önbelleğe alınmaz; anahtar hiçbir yere yazılmaz."""
        from .gercek import ONAY
        adim, g = req.match_info["adim"], await self._govde(req)
        taraf = "kaldirac" if g.get("taraf") == "kaldirac" else "spot"
        try:
            if adim == "durum":
                v = {"ok": True, **self.m.anahtar_yedek.durum()}
            elif adim == "goster":
                if (g.get("onay") or "").strip().upper() != ONAY:
                    return _js({"ok": False, "hata": f"Anahtarı göstermek için onay metni gerekli: {ONAY}"}, 400)
                v = self.m.anahtar_yedek.goster(taraf)
            elif adim == "dogrula":
                v = self.m.anahtar_yedek.dogrula(taraf, g.get("jeton"), g.get("cevaplar") or [])
            else:
                return _js({"hata": "bilinmeyen adım"}, 404)
        except ValueError as e:
            return _js({"ok": False, "hata": str(e)}, 400)
        yan = _js(v)
        yan.headers["Cache-Control"] = "no-store"
        return yan

    async def gercek(self, req):
        from .gercek import Gecis
        adim = req.match_info["adim"]
        g = await self._govde(req)
        try:
            return _js(await Gecis(self.m).adim(adim, g))
        except Exception as e:  # noqa: BLE001
            log.exception("gerçeğe geçiş adımı %s", adim)
            return _js({"ok": False, "hata": str(e)[:300]}, 400)
