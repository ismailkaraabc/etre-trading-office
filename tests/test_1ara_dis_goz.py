"""1 Ara: dış göz (Neon) denetiminden doğrulanıp düzeltilen kaldıraç maker kusurları.
  * kısmi maker dolumundan sonra yedek IOC kesin hatayla düşerse dolan maker kısmı pozisyon olarak döner ('iptal' yazılmaz)
  * acik_emir_iptal: yalnız istenen coindeki bekleyen emirler iptal edilir (belirsiz_coz hesabı okumadan önce çağırır)
Ağ yok. Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_1ara_dis_goz.py"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
import httpx  # noqa: E402

from etre2.hl import borsa as HB  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# ---- test_30kas_maker.py'deki sahte borsa düzeneği (o modül içe aktarılınca kendi testlerini koşup çıkıyor)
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



def gonder_ioc_red(eylem, b):
    if eylem["type"] == "cancel":
        return {"status": "ok", "response": {"data": {"statuses": ["success"]}}}
    o = eylem["orders"][0]
    if o["t"]["limit"]["tif"] == "Alo":
        return {"status": "ok", "response": {"data": {"statuses": [RESTING]}}}
    raise RuntimeError("borsa reddetti")       # IOC: _gonder status != ok -> RuntimeError (kesin hata)


class HLAcik(HLs):
    def __init__(self, emirler):
        super().__init__({"durumlar": [("open", 1.2)]})
        self.emirler = emirler

    async def info(self, govde):
        if govde["type"] == "openOrders":
            return self.emirler
        return await super().info(govde)


async def main():
    # 1) 0,7 maker doldu, kalan IOC borsa reddi -> 'tamam', yalnız maker kısmı
    b = borsa({"durumlar": [("open", 1.2), ("canceled", 0.5)]}, gonder_ioc_red)
    r = await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
    ok(r["durum"] == "tamam" and abs(r["dolan_boy"] - 0.7) < 1e-9 and abs(r["maker_boy"] - 0.7) < 1e-9 and r["taker_boy"] == 0,
       f"kısmi maker + IOC hatası -> dolan kısım pozisyon ({r})")
    # 2) hiç dolmadı + IOC kesin hata -> hata yükselir (masa 'iptal'; borsada pozisyon yok)
    b = borsa({"durumlar": [("open", 1.2), ("canceled", 1.2)]}, gonder_ioc_red)
    try:
        await b.maker_giris("AAA", True, 1.2, bekle_sn=0.01, aralik=0.01)
        ok(False, "hiç dolmadıysa IOC hatası yükselmeli")
    except RuntimeError:
        ok(True, "hiç dolmadı + IOC hatası -> RuntimeError")
    # 3) acik_emir_iptal: yalnız o coin
    b = borsa({"durumlar": [("open", 1.2)]}, gonder_std(RESTING))
    b.hl = HLAcik([{"coin": "AAA", "oid": 11}, {"coin": "BBB", "oid": 12}, {"coin": "AAA", "oid": 13}])
    n = await b.acik_emir_iptal("AAA")
    iptaller = [e["cancels"][0]["o"] for e in b.gonderilen if e["type"] == "cancel"]
    ok(n == 2 and iptaller == [11, 13], f"yalnız AAA emirleri iptal ({n}, {iptaller})")
    b.gonderilen.clear()
    ok(await b.acik_emir_iptal("CCC") == 0 and not b.gonderilen, "açık emir yoksa istek yok")
    # 4) açık emir listesi okunamadı -> hata (belirsiz_coz o turda karar vermez)
    b.hl = HLAcik({"hata": 1})
    try:
        await b.acik_emir_iptal("AAA")
        ok(False, "bozuk yanıt yükselmeli")
    except RuntimeError:
        ok(True, "bozuk açık emir yanıtı -> RuntimeError")


if __name__ == "__main__":
    asyncio.run(main())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)
