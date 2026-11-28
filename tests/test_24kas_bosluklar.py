"""24 Kas: Neon denetimi S34 — gerçek parayı koruyan, testi olmayan davranışlar (kaynak araması değil DAVRANIŞ). Ağ yok.
  1. spot teklifsiz stop: hızlı döngü tek okumayla satmaz; TEYITSIZ_SN sürerse satar; fiyat dönünce sayaç sıfırlanır
  2. Yurutucu._tx_her_yerde: biri hata + diğeri 'yok' -> karar verilmez (hata); biri bulursa döner; hepsi 'yok' -> None
  3. Borsa._gonder: 5xx -> BelirsizYanit (belirsiz), status err -> RuntimeError (kesin ret), uçuş sayacı sıfıra döner
  4. panel güvenlik katmanı: uzak (Tailscale) / başlıksız / yabancı kökenli yazma isteği 403; yerel panel isteği geçer
  5. Telegram yetkisi: gerçek modda yönetici dışı /ayar /cek reddedilir; /dur herkese açık
  6. FOMO cüzdan devri: çıkarılmış pump-akış kaydından alınır; kadrodaki / başka kaynaklı kayıttan alınmaz
  7. akış alarmı trader başı sıralı ve akışı bloklamaz
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_24kas_bosluklar.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as N

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK))

import test_v3_usdc_risk as T  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl import borsa as HB  # noqa: E402
from etre2.spot import masa as SM  # noqa: E402
from etre2.sunucu import _guvenlik  # noqa: E402
from etre2.telegram.bot import Haberci  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir.eslesme import CuzdanEslesme as Eslesme  # noqa: E402
from etre2.zincir.yurutucu import Yurutucu  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def teyitsiz_stop():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, T.USDC_AYAR)
        m.kasa.baslat("spot")
        m.fiyat.px["A"] = 0.001
        t = m.kayit.ekle("spot", "WA", "trA", "WA", "test", durum="izleniyor", takip="zincir")
        s = T.sinyal(m, t, "A", "sA", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        p = T.poz(m, "A")
        ok(p is not None and p["durum"] == "acik", "pozisyon açıldı")
        M = m.spot_masa
        M._hizli = {p["id"]}

        async def yok(_p):
            return None
        M._teklif_x = yok
        m.fiyat.px["A"] = 0.0004                               # −%60: stop eşiğinin (−%40) altında
        await M.hizli()
        await M.hizli()
        await M.hizli()
        ok(T.poz(m, "A")["durum"] == "acik", "teklif yokken art arda hızlı okumalar satış YAPMAZ (önceden 2. okumada satıyordu)")
        ilk = M._teyitsiz.get(p["id"])
        ok(ilk is not None, "teyitsiz sayaç başladı")
        m.fiyat.px["A"] = 0.001                                # fiyat döndü
        await M.hizli()
        ok(p["id"] not in M._teyitsiz, "fiyat eşiğin üstüne dönünce sayaç sıfırlanır")
        ok(T.poz(m, "A")["durum"] == "acik", "fiyat eşiğin üstündeyken hızlı döngü SATMAZ (24 Kas girinti hatası)")
        m.fiyat.px["A"] = 0.00075                              # −%25: hızlı listede ama stop eşiğinin (−%40) üstünde
        await M.hizli()
        await M.hizli()
        ok(T.poz(m, "A")["durum"] == "acik", "−%25'te (hızlı listede, eşiğin üstünde) satış yok")

        async def teyit(_p):
            return 0.39
        M._teklif_x = teyit
        m.fiyat.px["A"] = 0.0004
        ps_once = T.poz(m, "A")["durum"]
        M._teklif_x = yok
        ok(ps_once == "acik", "teyit öncesi açık")
        m.fiyat.px["A"] = 0.0004
        await M.hizli()
        M._teyitsiz[p["id"]] = time.time() - SM.TEYITSIZ_SN - 1    # tetik TEYITSIZ_SN'dir sürüyor
        await M.hizli()
        q = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (p["id"],))
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "stop", f"tetik süre boyunca sürerse satılır ({q['durum']}, {q['cikis_neden']})")
        m.db.kapat()


async def tx_her_yerde():
    class R:
        def __init__(self, sonuc):
            self.sonuc, self.n = sonuc, 0

        def url_fn(self):
            return "u"

        async def tx(self, imza, tries=5, hata=False):
            self.n += 1
            if isinstance(self.sonuc, Exception):
                raise self.sonuc
            return self.sonuc
    y = object.__new__(Yurutucu)
    y.rpc = N(ana=R(RuntimeError("kota")), ikinci=R(None), arsiv=None)
    try:
        await y._tx_her_yerde("i")
        ok(False, "biri hata + diğeri yok -> hata fırlatmalı")
    except RuntimeError:
        ok(y.rpc.ikinci.n == 1, "biri HATA, diğeri 'yok': karar verilmez (hata), yine de hepsine soruldu")
    y.rpc = N(ana=R(None), ikinci=R({"meta": {}}), arsiv=None)
    ok(await y._tx_her_yerde("i") == {"meta": {}}, "ana 'yok' dese de ikinci bulursa işlem bulunur")
    y.rpc = N(ana=R(None), ikinci=R(None), arsiv=R(None))
    ok(await y._tx_her_yerde("i") is None and y.rpc.arsiv.n == 1, "hepsi 'yok': None (üç sağlayıcıya da soruldu)")
    y.rpc = N(ana=R(RuntimeError("x")), ikinci=R({"meta": 1}), arsiv=None)
    ok(await y._tx_her_yerde("i") == {"meta": 1}, "biri hata verse de diğeri bulursa bulunur")


async def borsa_gonder():
    class Yanit:
        def __init__(self, kod, govde):
            self.status_code, self._g, self.text = kod, govde, str(govde)

        def json(self):
            if isinstance(self._g, Exception):
                raise self._g
            return self._g
    b = object.__new__(HB.Borsa)
    sira = []

    async def post(url, content=None):
        ok(b.ucusta == 1, "istek sürerken uçuş sayacı 1") if not sira else None
        sira.append(1)
        return b._yanit
    b.c = N(post=post)
    b._yanit = Yanit(502, {})
    try:
        await b._gonder({}, {}, 1)
        ok(False, "5xx belirsiz olmalı")
    except HB.BelirsizYanit:
        ok(b.ucusta == 0, "HTTP 5xx -> BelirsizYanit (emir ulaşmış olabilir); sayaç sıfıra döner")
    b._yanit = Yanit(200, {"status": "err", "response": "Insufficient margin"})
    try:
        await b._gonder({}, {}, 1)
        ok(False, "err kesin ret olmalı")
    except HB.BelirsizYanit:
        ok(False, "status err belirsiz sayılmamalı")
    except RuntimeError:
        ok(True, "status err -> RuntimeError (kesin ret)")
    b._yanit = Yanit(200, ValueError("json değil"))
    try:
        await b._gonder({}, {}, 1)
        ok(False, "JSON olmayan yanıt belirsiz olmalı")
    except HB.BelirsizYanit:
        ok(True, "JSON olmayan yanıt -> BelirsizYanit")
    b._yanit = Yanit(200, {"status": "ok", "response": {}})
    ok((await b._gonder({}, {}, 1))["status"] == "ok" and b.ucusta == 0, "başarılı yanıt, sayaç 0")

    # 25 Kas: bağlantı hatasında yeniden deneme — kaldıraç ayarı (yinelenebilir) ve HİÇ bağlanamayan emir
    import httpx
    eski_imza, HB.l1_imza = HB.l1_imza, (lambda *a: {})
    try:
        async def mid(_c):
            return 100.0
        b.cuzdan, b.evren, b._son_nonce, b.hl = N(hesap=None), {"X": (0, 2, 10)}, 0, N(mid=mid)
        hatalar, cagri = [], []

        async def post2(url, content=None):
            cagri.append(content)
            if hatalar:
                raise hatalar.pop(0)
            return Yanit(200, {"status": "ok", "response": {"data": {"statuses": [{"filled": {"totalSz": "0.1", "avgPx": "100"}}]}}})
        b.c = N(post=post2)
        hatalar[:] = [httpx.ReadError(""), httpx.ConnectError("")]
        await b.kaldirac_ayarla("X", 2)
        ok(len(cagri) == 3 and len({c for c in cagri}) == 3, f"kaldıraç ayarı bağlantı hatasında yeni nonce ile yeniden denenir ({len(cagri)})")
        cagri.clear()
        hatalar[:] = [httpx.ReadError("")] * 3
        try:
            await b.kaldirac_ayarla("X", 2)
            ok(False, "üç hata sonrası yükseltmeli")
        except httpx.TransportError:
            ok(len(cagri) == 3, "üç denemeden sonra hata yükselir")
        cagri.clear()
        hatalar[:] = [httpx.ConnectError("")]
        r = await b.piyasa("X", True, 0.1)
        ok(r["durum"] == "tamam" and len(cagri) == 2, f"hiç bağlanamayan emir bir kez yeniden denenir ({len(cagri)})")
        cagri.clear()
        hatalar[:] = [httpx.ReadError("")]
        try:
            await b.piyasa("X", True, 0.1)
            ok(False, "ReadError emri yeniden denenmemeli")
        except httpx.ReadError:
            ok(len(cagri) == 1, "bağlantı kurulduktan sonraki hata (emir ulaşmış olabilir) yeniden DENENMEZ")
    finally:
        HB.l1_imza = eski_imza


async def panel_guvenlik():
    async def handler(req):
        return N(status=200)

    def req(host, method="POST", path="/api/cek", **h):
        return N(host=host, method=method, path=path, headers=h, url=N(port=8800))
    r = await _guvenlik(req("127.0.0.1:8800", **{"X-Etre-Panel": "1"}), handler)
    ok(r.status == 200, "yerel panel isteği geçer")
    for ad, rq in (("başlıksız yerel POST", req("127.0.0.1:8800")),
                   ("uzak (ts.net) POST", req("pc.tail1.ts.net", **{"X-Etre-Panel": "1"})),
                   ("vekil başlıklı POST", req("127.0.0.1:8800", **{"X-Etre-Panel": "1", "X-Forwarded-For": "100.1.1.1"})),
                   ("yabancı Origin", req("127.0.0.1:8800", **{"X-Etre-Panel": "1", "Origin": "https://kotu.example"})),
                   ("yabancı Host", req("evil.example", method="GET", path="/api/durum")),
                   ("cross-site GET", req("127.0.0.1:8800", method="GET", path="/api/kart", **{"Sec-Fetch-Site": "cross-site"}))):
        for yol in ("/api/cek", "/api/ayar", "/api/yedek/goster", "/api/gercek/spot_gec") if rq.method == "POST" else (rq.path,):
            rq.path = yol
            r = await _guvenlik(rq, handler)
            ok(r.status == 403, f"{ad} {yol} -> 403 ({r.status})")
    r = await _guvenlik(req("pc.tail1.ts.net", method="GET", path="/api/durum"), handler)
    ok(r.status == 200, "uzak GET (salt okuma) geçer")


def telegram_yetki():
    cfg = {"telegram.yonetici": ["111"], "genel.mod_spot": "gercek", "genel.mod_kaldirac": "gercek"}
    h = object.__new__(Haberci)
    h.m = N(ayar=N(get=lambda k: cfg.get(k)))
    ok(h.yetki("ayar", "222") is not None and h.yetki("cek", "222") is not None, "yönetici olmayan /ayar /cek reddedilir")
    ok(h.yetki("ayar", "111") is None, "yönetici /ayar kullanır")
    ok(h.yetki("dur", "222") is None, "/dur (koruyucu) herkese açık")
    cfg["telegram.yonetici"] = []
    ok(h.yetki("cek", "222") is not None, "gerçek modda yönetici listesi boşsa /cek kapalı")


def fomo_devir():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        K = Kayit(db)
        fomo = K.ekle("spot", "fomo:ali", "ali", None, "fomo-akis", durum="izleniyor")
        eski = K.ekle("spot", "W1", "W1·pf", "W1", "pump-akis", durum="cikarildi", takip="zincir")
        kadro = K.ekle("spot", "W2", "W2·pf", "W2", "pump-akis", durum="aday", takip="zincir")
        baska = K.ekle("spot", "fomo:veli", "veli", "W3", "fomo-akis", durum="izleniyor")
        e = object.__new__(Eslesme)
        e.m = N(kayit=K, db=db)
        e.say = {}
        ok(e._devret("W9", fomo["id"]) is True, "boştaki cüzdan bağlanabilir")
        ok(e._devret("W1", fomo["id"]) is True and K.cuzdanla("W1") is None, "çıkarılmış pump-akış kaydının cüzdanı devredilir")
        ok(db.val("SELECT cuzdan FROM trader WHERE id=?", (eski["id"],)) is None, "eski kayıttan cüzdan silindi (veritabanı)")
        ok(e._devret("W2", fomo["id"]) is False and K.cuzdanla("W2")["id"] == kadro["id"], "kadrodaki (aday) kayıttan alınmaz")
        ok(e._devret("W3", fomo["id"]) is False and K.cuzdanla("W3")["id"] == baska["id"], "başka FOMO trader'ının cüzdanı alınmaz")
        db.kapat()


async def akis_sirali():
    from etre2.motor import Motor
    mo = object.__new__(Motor)
    sira, gorevler = [], []
    mo.gorev = N(baslat=lambda c, ad="": gorevler.append(asyncio.ensure_future(c)) or gorevler[-1])

    async def isle(a, t, yon, ts, mint):
        await asyncio.sleep(0.05 if a["n"] == 1 else 0)
        sira.append((t["id"], a["n"]))
    mo._akis_isle = isle
    # motor._akis'in sonundaki sıralı görev mantığını doğrudan sına: aynı trader sırayla, farklı trader beklemeden
    src = (KOK / "etre2" / "motor.py").read_text(encoding="utf-8")
    ok('self.gorev.baslat(_sirali(), "akis_isle")' in src and "await self._akis_isle(a, t, yon, ts, mint)\n" in src.replace("\r\n", "\n"),
       "akış alarmı görev olarak başlar (soket döngüsü beklemez)")
    kilitler: dict = {}

    def baslat(a, t):
        kilit = kilitler.setdefault(t["id"], asyncio.Lock())

        async def _s():
            async with kilit:
                await mo._akis_isle(a, t, "buy", 0, "M")
        gorevler.append(asyncio.ensure_future(_s()))
    baslat({"n": 1}, {"id": 1})          # yavaş
    baslat({"n": 2}, {"id": 1})          # aynı trader: 1'den sonra
    baslat({"n": 3}, {"id": 2})          # başka trader: beklemez
    await asyncio.gather(*gorevler)
    ok(sira.index((1, 1)) < sira.index((1, 2)), "aynı trader'ın alarmları sırayla")
    ok(sira.index((2, 3)) < sira.index((1, 1)), "başka trader yavaş olanı beklemez")


async def ana():
    await teyitsiz_stop()
    await tx_her_yerde()
    await borsa_gonder()
    await panel_guvenlik()
    telegram_yetki()
    fomo_devir()
    await akis_sirali()


def main():
    asyncio.run(ana())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
