"""30 Kas: kaldıraç GİRİŞİ önce maker (ALO), dolmayan kısım IOC (hl/borsa.maker_giris) + masa ücret muhasebesi.
Ağ yok: borsa._gonder ve hl.info/l2 sahte. Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_1ara_maker.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl import borsa as HB  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# ------------------------------------------------------------------ borsa birimi
class HLs:
    def __init__(self, senaryo):
        self.s = senaryo          # dict: durumlar (orderStatus yanıt sırası), kitap
        self.info_n = 0

    async def mid(self, coin):
        return 100.0

    async def meta(self):
        return [{"name": "AAA", "szDecimals": 1, "maxLeverage": 5}], None

    async def l2(self, coin):
        if self.s.get("kitap_hata"):
            raise httpx.ReadError("kitap")
        return {"levels": [[{"px": "99.9", "sz": "50"}], [{"px": "100.1", "sz": "50"}]]}

    async def info(self, govde):
        assert govde["type"] == "orderStatus"
        self.info_n += 1
        L = self.s["durumlar"]
        d = L.pop(0) if len(L) > 1 else L[0]
        if d is None:
            raise httpx.ReadError("durum")
        st, kalan = d
        return {"status": "order", "order": {"order": {"sz": str(kalan), "origSz": "1.2", "oid": 7}, "status": st}}


class Cz:
    adres = "0xbiz"
    hesap = None


def borsa(senaryo, gonder):
    b = HB.Borsa(Cz(), HLs(senaryo))
    b.evren = {"AAA": (0, 1, 5)}
    b.gonderilen = []

    async def _g(eylem, imza, nonce):
        b.gonderilen.append(eylem)
        return gonder(eylem, b)
    b._gonder = _g
    HB.l1_imza = lambda h, e, n: {}
    return b


def ioc_dolum(eylem, kalan_boy=None):
    o = eylem["orders"][0]
    return {"status": "ok", "response": {"data": {"statuses": [{"filled": {"totalSz": o["s"], "avgPx": "100.2"}}]}}}


def gonder_std(alo_yanit, iptal_hata=None):
    def g(eylem, b):
        if eylem["type"] == "cancel":
            if iptal_hata:
                raise iptal_hata
            return {"status": "ok", "response": {"data": {"statuses": ["success"]}}}
        o = eylem["orders"][0]
        if o["t"]["limit"]["tif"] == "Alo":
            if isinstance(alo_yanit, Exception):
                raise alo_yanit
            return {"status": "ok", "response": {"data": {"statuses": [alo_yanit]}}}
        return ioc_dolum(eylem)
    return g


RESTING = {"resting": {"oid": 7}}


async def borsa_testleri():
    # 1) bekleme içinde tam doldu -> yalnız maker, IOC yok, iptal yok
    b = borsa({"durumlar": [("open", 1.2), ("filled", 0.0)]}, gonder_std(RESTING))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=3, aralik=0.01)
    tipler = [e["type"] for e in b.gonderilen]
    ok(r["durum"] == "tamam" and abs(r["maker_boy"] - 1.2) < 1e-9 and r["taker_boy"] == 0 and tipler == ["order"],
       f"tam maker dolum ({r}, {tipler})")
    ok(b.gonderilen[0]["orders"][0]["p"] == "99.9" and b.gonderilen[0]["orders"][0]["t"]["limit"]["tif"] == "Alo",
       "alış en iyi alış fiyatına ALO")
    ok(r.get("ioc_px0") == 100.1 and isinstance(r.get("maker_sn"), float), f"2 Ara ölçüm: alışta IOC fiyatı en iyi satış + süre ({r})")
    # 2) hiç dolmadı -> iptal + tam IOC
    b = borsa({"durumlar": [("open", 1.2), ("open", 1.2), ("canceled", 1.2)]}, gonder_std(RESTING))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.03, aralik=0.01)
    tipler = [e["type"] for e in b.gonderilen]
    ok(r["maker_boy"] == 0 and abs(r["taker_boy"] - 1.2) < 1e-9 and tipler == ["order", "cancel", "order"]
       and b.gonderilen[2]["orders"][0]["t"]["limit"]["tif"] == "Ioc", f"dolmadı -> iptal + IOC ({tipler})")
    # 3) kısmi (0,7 doldu, 0,5 kaldı = 50 $ >= 10,5) -> kalan IOC, ortalama fiyat karışık
    b = borsa({"durumlar": [("open", 1.2), ("canceled", 0.5)]}, gonder_std(RESTING))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
    ok(abs(r["maker_boy"] - 0.7) < 1e-9 and abs(r["taker_boy"] - 0.5) < 1e-9 and abs(r["dolan_boy"] - 1.2) < 1e-9
       and abs(r["ort_fiyat"] - (0.7 * 99.9 + 0.5 * 100.2) / 1.2) < 1e-9, f"kısmi maker + kalan IOC ({r})")
    # 4) kalan en küçük emirden küçük -> IOC yok, kısmi pozisyon
    b = borsa({"durumlar": [("open", 1.2), ("canceled", 0.1)]}, gonder_std(RESTING))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
    ok(abs(r["dolan_boy"] - 1.1) < 1e-9 and r["taker_boy"] == 0 and [e["type"] for e in b.gonderilen] == ["order", "cancel"],
       f"küçük kalan IOC'siz ({r})")
    # 4b) 1 Ara (kPEPE): boy en küçük emir civarındayken HİÇ dolmadıysa yedek IOC yine tam boyla gönderilir
    b = borsa({"durumlar": [("open", 1.2), ("canceled", 1.2)]}, gonder_std(RESTING))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01, min_notional=500.0)
    ok(r["durum"] == "tamam" and abs(r["taker_boy"] - 1.2) < 1e-9 and [e["type"] for e in b.gonderilen] == ["order", "cancel", "order"],
       f"hiç dolmadı + küçük boy -> yine tam IOC ({r})")
    # 5) post-only reddi -> doğrudan IOC
    b = borsa({"durumlar": [("open", 1.2)]}, gonder_std({"error": "Post only order would have immediately matched"}))
    r = await b.maker_giris("AAA", False, 1.2, bekle_sn=0.01, aralik=0.01)
    ok(r["maker_not"] == "red" and abs(r["taker_boy"] - 1.2) < 1e-9 and b.gonderilen[0]["orders"][0]["p"] == "100.1",
       "satış ALO en iyi satış fiyatına; red -> IOC")
    ok(r.get("ioc_px0") == 99.9 and "maker_sn" in r, f"2 Ara ölçüm: satışta IOC fiyatı en iyi alış, red yolunda da ({r})")
    # 5a) 3 Ara: karşı-olgusal IOC fiyatı boyumuzu karşılayan seviyelerin miktar ağırlıklı ortalaması
    sev = [{"px": "100.1", "sz": "0.5"}, {"px": "100.4", "sz": "0.5"}, {"px": "101.0", "sz": "10"}]
    ok(abs(HB.derinlik_fiyat(sev, 0.4) - 100.1) < 1e-9, "derinlik: boy ilk seviyede -> ilk fiyat")
    ok(abs(HB.derinlik_fiyat(sev, 1.2) - (0.5 * 100.1 + 0.5 * 100.4 + 0.2 * 101.0) / 1.2) < 1e-9, "derinlik: üç seviyeye yayılan boy")
    ok(abs(HB.derinlik_fiyat(sev[:1], 1.0) - 100.1) < 1e-9, "derinlik yetmiyor -> kalan son görülen fiyattan")
    ok(HB.derinlik_fiyat([], 1.0) is None and HB.derinlik_fiyat([{"px": "x"}], 1.0) is None, "boş / bozuk defter -> None")
    # 5b) 3 Ara (dış inceleme): boş / tanınmayan ALO yanıtı kesin ret DEĞİL -> BelirsizYanit, ikinci emir yok
    for ad, yanit in (("boş durum", {}), ("yeni durum adı", {"waitingForFill": {"oid": 7}}), ("metin durum", "success")):
        b = borsa({"durumlar": [("open", 1.2)]}, gonder_std(yanit))
        try:
            await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
            ok(False, f"{ad}: belirsiz yükseltmeli")
        except HB.BelirsizYanit:
            ok([e["type"] for e in b.gonderilen] == ["order"], f"{ad} -> BelirsizYanit, IOC gönderilmedi ({b.gonderilen})")
    b = borsa({"durumlar": [("open", 1.2)]}, lambda e, b_: {"status": "ok", "response": {"data": {}}})
    try:
        await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
        ok(False, "statuses yok: belirsiz yükseltmeli")
    except HB.BelirsizYanit:
        ok(len(b.gonderilen) == 1, "statuses yok -> BelirsizYanit, tek emir")
    # 6) iptal isteği ağ hatası -> BELİRSİZ (çift giriş yok)
    b = borsa({"durumlar": [("open", 1.2)]}, gonder_std(RESTING, iptal_hata=httpx.ReadError("x")))
    try:
        await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
        ok(False, "iptal hatası belirsiz yükseltmeli")
    except HB.BelirsizYanit:
        ok([e["type"] for e in b.gonderilen] == ["order", "cancel"], "iptal hatası -> BelirsizYanit, IOC gönderilmedi")
    # 7) iptalden sonra hâlâ 'open' -> BELİRSİZ
    b = borsa({"durumlar": [("open", 1.2)]}, gonder_std(RESTING))
    try:
        await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.001)
        ok(False, "hâlâ açık emir belirsiz yükseltmeli")
    except HB.BelirsizYanit:
        ok(True, "iptal sonrası açık -> BelirsizYanit")
    # 8) durum okunamıyor -> BELİRSİZ
    b = borsa({"durumlar": [None]}, gonder_std(RESTING))
    try:
        await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.001)
        ok(False, "okunamayan durum belirsiz yükseltmeli")
    except HB.BelirsizYanit:
        ok(True, "durum okunamadı -> BelirsizYanit")
    # 9) ALO bağlantı kurulamadı -> IOC; kitap okunamadı -> IOC
    b = borsa({"durumlar": [("open", 1.2)]}, gonder_std(httpx.ConnectError("yok")))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
    ok(r["maker_not"] == "baglanti" and abs(r["taker_boy"] - 1.2) < 1e-9, "ALO bağlantı hatası -> IOC")
    b = borsa({"durumlar": [("open", 1.2)], "kitap_hata": True}, gonder_std(RESTING))
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
    ok(r["maker_not"] == "kitap_yok" and [e["orders"][0]["t"]["limit"]["tif"] for e in b.gonderilen] == ["Ioc"], "kitap yok -> IOC")
    # 10) ALO yanıtı belirsiz (okuma hatası) -> yukarı yükselir (masa 'belirsiz')
    b = borsa({"durumlar": [("open", 1.2)]}, gonder_std(httpx.ReadError("yanıt yok")))
    try:
        await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
        ok(False, "ALO okuma hatası yükselmeli")
    except httpx.HTTPError:
        ok(len(b.gonderilen) == 1, "ALO yanıtı belirsiz -> HTTPError yükselir, IOC yok")


# ------------------------------------------------------------------ masa: ücret ve iz
class SahteFiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class SahteHL:
    def __init__(self):
        self.mids = {"BTC": 100.0}
        self.hesap = {}

    async def mid(self, coin):
        return self.mids.get(coin)

    async def durum(self, adres, dex=None, ek=0):
        return {"assetPositions": []}


class MakerBorsa:
    def __init__(self):
        self.cagri = []

    async def kaldirac_ayarla(self, coin, lev):
        return {}

    async def maker_giris(self, coin, alis, boy, bekle_sn=8, min_notional=10.5):
        self.cagri.append(("maker", coin, boy, bekle_sn))
        mb = boy * 0.75
        return {"durum": "tamam", "dolan_boy": boy, "ort_fiyat": 100.0, "maker_boy": mb, "maker_px": 100.0,
                "taker_boy": boy - mb, "taker_px": 100.0, "ham": {}, "ioc_px0": 100.05, "maker_sn": 1.5}

    async def piyasa(self, coin, alis, boy, kayma=0.01, azalt=False):
        self.cagri.append(("ioc", coin, boy, azalt))
        return {"durum": "tamam", "dolan_boy": boy, "ort_fiyat": 100.0, "ham": {}}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.hl = SahteHL()
        self.borsa = MakerBorsa()
        self.hl_meta = {"BTC": {"maks_kaldirac": 50, "funding": 0.001}}
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.kal_cuzdan = type("C", (), {"adres": "0xbiz"})()
        self.kal_masa = KaldiracMasa(self)
        self.sonuclar = []

    def kadro_sonuc(self, taraf, tid, s):
        self.sonuclar.append((taraf, tid, s))


def olay(m, t, yon="long", lev=5):
    now = time.time()
    sid = m.db.ekle("sinyal", dict(uid=f"{t['id']}{now}{yon}", taraf="kaldirac", trader_id=t["id"], ts=now,
                                   alinan_ts=now, yon="open", varlik="BTC", kaynak="test"))
    return dict(adres=t["kimlik"], coin="BTC", eylem="open", yon=yon, once=0.0, sonra=1.0, px=100.0, giris=100.0,
                kaldirac=lev, ts=now), sid


async def masa_testleri():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("kaldirac")
        K = m.kal_masa
        tr = [m.kayit.ekle("kaldirac", f"0x{i}", f"t{i}", f"0x{i}", "test", durum="oda", takip="hl") for i in range(3)]
        m.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2, usd=200.0, mod="gercek"))
        e, sid = olay(m, tr[0])
        await K.olay(e, tr[0], sid)
        p = m.db.one("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 ORDER BY id DESC LIMIT 1")
        ok(p and p["durum"] == "acik" and m.borsa.cagri and m.borsa.cagri[0][0] == "maker" and m.borsa.cagri[0][3] == 8.0,
           f"gerçek giriş maker yolundan ({m.borsa.cagri})")
        if p:
            n = p["miktar"] * p["giris_fiyat"]
            bek = (0.75 * n * 0.015 + 0.25 * n * 0.045) / 100
            ok(abs(p["ucret"] - bek) < 1e-12, f"ücret maker/taker payından ({p['ucret']:.6f} / {bek:.6f})")
            ok(json.loads(p["durum_json"]).get("giris_maker") == 0.75, "durum_json'da maker payı")
            ok(json.loads(p["durum_json"]).get("giris_ioc_px0") == 100.05 and json.loads(p["durum_json"]).get("giris_maker_sn") == 1.5, "2 Ara: durum_json'da IOC fiyatı + süre")
        # ayar kapalı -> IOC
        m.ayar.ayarla({"kaldirac.maker_giris": False}, "test")
        m.borsa.cagri.clear()
        e, sid = olay(m, tr[1])
        await K.olay(e, tr[1], sid)
        ok(m.borsa.cagri and m.borsa.cagri[0][0] == "ioc", f"maker_giris kapalı -> IOC ({m.borsa.cagri})")


asyncio.run(borsa_testleri())
asyncio.run(masa_testleri())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
