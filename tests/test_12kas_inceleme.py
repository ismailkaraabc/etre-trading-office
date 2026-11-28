r"""12 Kas: becerilerle (güvenlik, sessiz hata, asyncio, birim, tasarım) yapılan genel inceleme düzeltmeleri.
Ağ yok, gerçek anahtar yok. Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_12kas_inceleme.py"""
from __future__ import annotations

import asyncio

import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl.izle import KaldiracIzleyici  # noqa: E402
from etre2.zincir.yurutucu import Yurutucu  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def kaynak(yol: str) -> str:
    return (KOK / yol).read_text(encoding="utf-8")


class Rpc:
    def __init__(self):
        self.bakiye, self.durum, self.yukseklik, self.bulunan = {"value": 5_000_000_000}, None, None, None

    async def call(self, method, params=None, tries=3):
        if method == "getBalance":
            return self.bakiye
        if method == "getSignatureStatuses":
            return {"value": [self.durum]}
        if method == "getBlockHeight":
            return self.yukseklik
        return None

    async def tx(self, imza, tries=5, hata=False):
        return self.bulunan


class Cuzdan:
    adres = "Cuzdan1111111111111111111111111111111111111"

    def var(self):
        return True


async def yurutucu_testleri(td: Path):
    ayar = Ayar(td / "s.json")
    db = DB(td / "t.db", SEMA)
    rpc = Rpc()
    y = Yurutucu(ayar, db, rpc, None, Cuzdan(), None)
    await y.c.aclose()

    # bakiye: boş yanıt 0 sayılmaz
    ok(await y.bakiye() == 5.0, "bakiye lamport -> SOL")
    rpc.bakiye = {}
    try:
        await y.bakiye()
        ok(False, "boş bakiye yanıtı hata vermeli")
    except RuntimeError:
        ok(True, "boş bakiye yanıtı hata (kasa sıfıra inmez)")
    rpc.bakiye = None
    try:
        await y.bakiye()
        ok(False, "None bakiye yanıtı hata vermeli")
    except RuntimeError:
        ok(True, "None bakiye yanıtı hata")

    # mutabakat: geçerlilik bloğu biliniyorsa duvar saati tek başına 'süresi doldu' demez
    def ekle(son_gecerli):
        return db.ekle("islem", dict(ts=time.time() - 1000, tur="tx_aktarim", gercek=1, imza=f"imza{time.time_ns()}",
                                     durum="gonderiliyor", ham={"son_gecerli": son_gecerli}))

    def durum(iid):
        return db.one("SELECT durum FROM islem WHERE id=?", (iid,))["durum"]

    i1 = ekle(100)
    rpc.yukseklik = None                                   # blok yüksekliği okunamadı
    await y.mutabakat()
    ok(durum(i1) == "gonderiliyor", "yükseklik okunamadı + 1000 sn: süresi doldu SAYILMAZ (eskiden sayılıyordu)")
    rpc.yukseklik = 120                                    # henüz geçerlilik + marj içinde
    await y.mutabakat()
    ok(durum(i1) == "gonderiliyor", "geçerlilik bloğu geçmedi: bekler")
    rpc.yukseklik, rpc.bulunan = 10_000, {"slot": 1}       # blok geçti ama işlem zincirde bulundu
    await y.mutabakat()
    ok(durum(i1) == "gonderiliyor", "işlem zincirde bulunduysa süresi doldu yazılmaz")
    rpc.bulunan = None
    await y.mutabakat()
    ok(durum(i1) == "gonderiliyor", "zincirde bulunan işlem 10 dk yeniden aranmaz (kota)")
    y._bulundu.clear()
    await y.mutabakat()
    ok(durum(i1) == "suresi_doldu", "blok geçti + işlem yok: süresi doldu")
    i2 = ekle(0)                                           # geçerlilik bilgisi olmayan eski kayıt: 15 dk kuralı sürer
    await y.mutabakat()
    ok(durum(i2) == "suresi_doldu", "geçerlilik bilgisi yoksa 900 sn kuralı")
    db.kapat()


class Hl:
    def __init__(self):
        self.mids, self.n = {}, 0

    async def durum(self, a, ek=0):
        self.n += 1
        n = self.n
        if n == 2:                                         # işlemden ÖNCE gönderilmiş, GEÇ dönen okuma
            await asyncio.sleep(0.05)
            return st(0.0)
        return st(1.0 if n >= 3 else 0.0)


def st(szi):
    ap = [{"position": {"coin": "BTC", "szi": str(szi), "entryPx": "100"}}] if szi else []
    return {"assetPositions": ap, "marginSummary": {"accountValue": "1000"}}


async def izle_testleri():
    olay = []

    async def emit(e):
        olay.append(e["eylem"])

    class A(dict):
        def get(self, k, v=None):
            return v

    iz = KaldiracIzleyici(A(lab_kaldirac={}), Hl(), emit)
    await iz.oku("0xa", "poll")                            # ilk görüş (boş)
    # yoklama ve WS tetiği aynı anda: kilit olmadan geç dönen eski yanıt durumu geri yazıp sahte close üretirdi
    await asyncio.gather(iz.oku("0xa", "poll"), iz.oku("0xa", "ws"))
    await iz.oku("0xa", "poll")
    ok(olay.count("close") == 0, f"eşzamanlı okumada sahte 'close' yok ({olay})")
    ok(olay.count("open") == 1, f"tek 'open' ({olay})")

    iz.katman = {"0xb": "oda"}
    await iz._ws_dolum("0xb", [{}])
    await iz._ws_dolum("0xb", [{}])
    ok(iz._tetik.qsize() == 1, "aynı trader'ın art arda dolumları tek okumaya birleşir")

    def bozuk(k, d):
        raise RuntimeError("arşiv kilitli")
    iz.dolum_arsiv = bozuk
    iz._tetikte.clear()
    try:
        await iz._ws_dolum("0xb", [{}])
        ok(True, "arşiv hatası WS akışını düşürmez")
    except Exception:  # noqa: BLE001
        ok(False, "arşiv hatası WS akışını düşürmez")


def sunucu_testleri():
    from aiohttp.test_utils import make_mocked_request

    from etre2.sunucu import _guvenlik

    async def isleyici(req):
        return "gecti"

    async def dene(yol, baslik):
        req = make_mocked_request("GET", yol, headers={"Host": "127.0.0.1:8800", **baslik})
        r = await _guvenlik(req, isleyici)
        return r == "gecti"

    async def hepsi():
        ok(not await dene("/api/kart.png", {"Sec-Fetch-Site": "cross-site"}), "başka site <img> ile /api yükleyemez")
        ok(not await dene("/api/bekci", {"Sec-Fetch-Site": "same-site"}), "aynı-site başka köken de reddedilir")
        ok(await dene("/api/kart.png", {"Sec-Fetch-Site": "same-origin"}), "panelin kendi isteği geçer")
        ok(await dene("/api/kart.png", {}), "başlıksız (araç / eski tarayıcı) GET geçer")
        ok(await dene("/web/stil.css", {"Sec-Fetch-Site": "cross-site"}), "statik dosyalar etkilenmez")
    asyncio.run(hepsi())


def kaynak_testleri():
    m = kaynak("etre2/spot/masa.py")
    j = m.index("self._satis_hatasi(p, dj, f\"Gerçek satış {r['durum']}\")")
    ok('self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})' in m[j - 400:j],
       "kesin başarısız gerçek satışta bekleyen_satis izi _satis_hatasi'ndan önce silinir")
    ok('"(geri satış teklifi alınamadı)"' in m, "gerçek parada geri satış teklifi alınamazsa alım yok")
    ok('return float("inf")  ' in m and 'float("inf") if self.gercek' not in m, "arz kontrolü hata verirse geçmiş sayılmaz (sim de)")
    ok("if self.gercek and se >" not in m and "sim: geçici hata" not in m, "satış etkisi ve geri satış kontrolünde sim/gerçek ayrımı yok")
    y = kaynak("etre2/zincir/yurutucu.py")
    ok('"insufficient" in str(e).lower() and ilk' in y, "yeniden gönderimde 'insufficient' kesin hata sayılmaz")
    k = kaynak("etre2/kaldirac/masa.py")
    ok("now - float(p[\"acilis_ts\"] or now) < 120" in k, "belirsiz HL emri en az 2 dk beklemeden iptal edilmez")
    ok(k.count('raise RuntimeError("Hyperliquid hesap durumu okunamadı")') >= 2, "belirsiz çözümünde yanıt biçimi denetlenir")
    g = kaynak("etre2/gercek.py")
    ok("Cüzdan geçmişi okunamadı" in g, "gerçeğe geçişte son imza okunamazsa geçiş durur")
    s = kaynak("etre2/sunucu.py")
    ok('meta_yaz("ana_cuzdan_degisti"' in s, "çekim adresi değişince bekleme damgası")
    mo = kaynak("etre2/motor.py")
    ok('self.db.meta("ana_cuzdan_degisti") or 0) < 12 * 3600' in mo, "adres değişince gerçek çekim 12 sa bekler")
    yd = kaynak("etre2/yedek.py")
    ok("özel anahtarı panelde gösterildi" in yd and "yedek_goster_" in yd, "anahtar gösterimi uyarı + sınır")
    b = kaynak("etre2/telegram/bot.py")
    ok('u.get("edited_message")' not in b, "düzenlenen eski Telegram komutu yeniden çalışmaz")
    ok('"telegram.", "genel.nabiz_url"' in kaynak("etre2/ayar.py") and "yol.startswith(KORUMALI_ONEK)" in b,
       "Telegram'dan yönetici listesi / nabız adresi değişmez")   # 19 Kas: önekler ayar.py'de tek merkez
    iz = kaynak("etre2/zincir/izleyici.py")
    i = iz.index('log.exception("%s işlem işlenemedi')
    ok("self.gorulen.pop(imza, None)" in iz[i:i + 500], "işlenemeyen imza denetimde yeniden denenir")
    ok("gerek = s + self.solden(0.004)" in kaynak("etre2/kasa.py"), "boyut tamponu alımla aynı (sim ve gerçek)")
    ok('PRAGMA busy_timeout=250' in mo and "deneme: int = 40" in mo, "sinyal yazımında kısa SQLite beklemesi")
    ok("await asyncio.wait(gorevler, timeout=5)" in mo, "kapanışta görevlerin temizliği beklenir")
    ok("azalt_bekle={" in k and "async def _azalt_coz" in k and 'self._dj_yaz(p["id"], a=0)' in k,
       "belirsiz kısmi kapatma hesapla eşleşir; dolmayan ana para yeniden denenir")
    css = kaynak("etre2/web/terminal.css")
    ok("@media (max-width: 900px)" in css and "#t-ray { position: absolute" in css, "panel dar ekran düzeni")
    ok("kârlı kapanış\"" not in kaynak("etre2/gorsel/kart.py"), "kart 'Bugün' alt yazısı kesilmez")


# ---------------------------------------------------------------- 12 Kas: geç gelen akış alımı zincirden fiyatlanır
TRADER, MINT, FOMO = "Trader11111111111111111111111111111111111111", "Mint1111111111111111111111111111111111111111", None


def akis_tx(token_al=1000.0, sol_harca=1.0, kalan=1000.0, imzaci=TRADER):
    from etre2.zincir import FOMO_ROLE
    keys = [{"pubkey": FOMO_ROLE, "signer": True}, {"pubkey": imzaci, "signer": True}]
    return {"blockTime": 1, "transaction": {"message": {"accountKeys": keys}},
            "meta": {"err": None, "preBalances": [5_000_000_000, 10_000_000_000],
                     "postBalances": [5_000_000_000, 10_000_000_000 - int(sol_harca * 1e9)],
                     "preTokenBalances": [{"owner": imzaci, "mint": MINT, "uiTokenAmount": {"uiAmountString": str(kalan - token_al)}}],
                     "postTokenBalances": [{"owner": imzaci, "mint": MINT, "uiTokenAmount": {"uiAmountString": str(kalan)}}]}}


class AkisRpc:
    def __init__(self, tx, bakiye):
        self._tx, self.bakiye = tx, bakiye

    async def tx(self, imza, tries=5, hata=False):
        return self._tx

    async def call(self, method, params=None, tries=3):
        assert method == "getTokenAccountsByOwner"
        return {"value": [{"account": {"data": {"parsed": {"info": {"tokenAmount": {"uiAmount": self.bakiye}}}}}}]}


class AkisFiyat:
    async def sol_usd(self):
        return 100.0


async def akis_testleri():
    from etre2.motor import Motor

    class Ben:
        fiyat = AkisFiyat()

    async def dene(tx, bakiye, cuzdan=TRADER):
        b = Ben()
        b.izleyici_aday = type("I", (), {"rpc": AkisRpc(tx, bakiye)})()
        return await Motor._akis_zincir(b, {"txHash": "h"}, {"cuzdan": cuzdan}, MINT)

    z = await dene(akis_tx(), 1000.0)
    ok(z and abs(z["fiyat_usd"] - 0.1) < 1e-9 and not z["trader_satti_gec"],
       f"akış alımı zincirden fiyatlandı (1 SOL x 100 $ / 1000 token = 0,1 $) {z}")
    z = await dene(akis_tx(), 200.0)
    ok(z and z["trader_satti_gec"], "trader yarıdan fazlasını sattıysa işaretlenir")
    z = await dene(akis_tx(), 1000.0, cuzdan=None)
    ok(z and abs(z["fiyat_usd"] - 0.1) < 1e-9, "cüzdan bilinmiyorsa imzacı (FOMO aktarıcısı hariç) kullanılır")
    tx = akis_tx()
    tx["meta"]["err"] = {"x": 1}
    ok(await dene(tx, 1000.0) is None, "başarısız işlem fiyat vermez")
    ok(await dene(None, 1000.0) is None, "işlem bulunamazsa None (eski davranış: fiyatsız)")
    m = kaynak("etre2/spot/masa.py")
    ok('_ek.get("trader_satti_gec")' in m and m.index('_ek.get("trader_satti_gec")') < m.index('"gec_sinyal"'),
       "masa: trader sattıysa geç akış alımı atlanır (gecikme kuralından önce)")
    ok("not kopyalanir(x[0])" in kaynak("etre2/motor.py"), "kopyalanabilir trader zincir listesinde öne")
    pk = kaynak("etre2/zincir/pumpakis.py")
    ok('self._alici(websockets, FOMO_ROLE, f"fomo{i + 1}")' in pk, "pump akışında FOMO aktarıcı bacağı")
    src = kaynak("etre2/kalite.py")
    ok('not a.startswith("fomo")' in src and "fomo_zincir_gecikme" in src, "kalite: FOMO bacağı pump gecikme uyarısını gizlemez")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        asyncio.run(yurutucu_testleri(Path(td)))
    asyncio.run(izle_testleri())
    sunucu_testleri()
    kaynak_testleri()
    asyncio.run(akis_testleri())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)


if __name__ == "__main__":
    main()
