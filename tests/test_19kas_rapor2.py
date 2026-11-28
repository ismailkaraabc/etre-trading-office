"""19 Kas: ikinci dış inceleme düzeltmeleri (anahtar yedeği 2FA, SOL tam çekim ücreti, Rpc.tx hata ayrımı, Telegram taraf /
ayar sınırları, genç havuz süzgeci, gün sonu tekrar). Ağ yok.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_19kas_rapor2.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK))

import test_v3_usdc_risk as T  # noqa: E402
from etre2.ayar import ayar_denetle  # noqa: E402
from etre2.sunucu import Sunucu, _uzak_host  # noqa: E402
from etre2.telegram.bot import Haberci, taraf_coz  # noqa: E402
from etre2.zincir import rpc as R  # noqa: E402
from etre2.zincir.yurutucu import AKTARIM_UCRET, Yurutucu  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# ---------------------------------------------------------------- anahtar yedeği 2FA
class SahteApi:
    def __init__(self, token="t", sohbet="1"):
        self.token, self.sohbet, self.giden = token, sohbet, []

    async def mesaj(self, metin, sohbet=None, sessiz=True, dugmeler=None):
        self.giden.append(metin)
        return True


class SahteHaberci:
    def __init__(self, api, aktif):
        self.api, self._a = api, aktif

    @property
    def aktif(self):                    # gerçek Haberci gibi property
        return self._a


async def yedek_testleri():
    for aktif in (True, False):
        api = SahteApi()
        s = SimpleNamespace(m=SimpleNamespace(haberci=SahteHaberci(api, aktif)))
        try:
            r = await Sunucu._yedek_kodu(s, "spot", "")
            ok(isinstance(r, dict) and r.get("kod_gerekli"), f"telegram.aktif={aktif}: kod istenir (TypeError yok, kapatarak atlanmaz)")
        except TypeError as e:
            ok(False, f"yedek kodu TypeError: {e}")
        kod = api.giden[-1].split("<code>")[1].split("</code>")[0] if api.giden else ""
        ok(isinstance(await Sunucu._yedek_kodu(s, "spot", "000000" if kod != "000000" else "111111"), dict), "yanlış kod reddedilir")
        ok(await Sunucu._yedek_kodu(s, "spot", kod) is None, "doğru kod -> göster")
    s = SimpleNamespace(m=SimpleNamespace(haberci=SahteHaberci(SahteApi(token=""), True)))
    ok(await Sunucu._yedek_kodu(s, "spot", "") is None, "Telegram hiç kurulu değilse eski davranış (onay metni)")


# ---------------------------------------------------------------- Tailscale fail-closed
def uzak_testleri():
    def req(host, **h):
        return SimpleNamespace(host=host, headers=h)
    ok(_uzak_host(req("pc.tail1.ts.net")), ".ts.net uzak")
    ok(not _uzak_host(req("127.0.0.1:8800")), "yerel istek uzak değil")
    ok(_uzak_host(req("127.0.0.1:8800", **{"X-Forwarded-For": "100.1.2.3"})), "Host yeniden yazılsa da vekil başlığı -> uzak")
    ok(_uzak_host(req("127.0.0.1:8800", **{"Tailscale-User-Login": "a@b"})), "Tailscale başlığı -> uzak")


# ---------------------------------------------------------------- SOL çekim ücreti / CU sınırı
async def yurutucu_testleri():
    from solders.keypair import Keypair
    y = object.__new__(Yurutucu)
    kp = Keypair()
    y.cuzdan = SimpleNamespace(kp=kp, adres=str(kp.pubkey()))
    y.ayar = SimpleNamespace(get=lambda k: 0.0)
    yakala = {}

    class Rpc_:
        async def call(self, method, params=None, tries=3):
            if method == "getBalance":
                return {"value": 1_000_000_000}
            if method == "getLatestBlockhash":
                return {"value": {"blockhash": "11111111111111111111111111111111", "lastValidBlockHeight": 100}}
            raise AssertionError(method)
    y.rpc = Rpc_()

    async def basit(tur, ixs, notlar, cu=None):
        yakala.update(tur=tur, ixs=ixs, notlar=notlar, cu=cu)
        return {"durum": "tamam"}
    y._basit = basit
    hedef = str(Keypair().pubkey())
    await y.aktar(hedef, None, tamami=True)
    ucret = AKTARIM_UCRET + Yurutucu.oncelik_lamport(Yurutucu.BASIT_CU_AKTAR)
    ok(yakala["notlar"]["lamport"] == 1_000_000_000 - ucret, f"tamamı: bakiye − (imza + öncelik ücreti) = {yakala['notlar']['lamport']}")
    ok(yakala["cu"] == Yurutucu.BASIT_CU_AKTAR, "aktarımda kesin CU sınırı")
    ok(Yurutucu.oncelik_lamport(2_000) == 40, "2000 CU × 20000 µlamport = 40 lamport")

    # _basit: CU sınırı + fiyat talimatları en başta
    del y._basit
    y.db = SimpleNamespace(ekle=lambda *a, **k: 1)
    y.ucusta = set()
    gonder = {}

    async def bg(iid, imza, tel):
        gonder["tel"] = tel
        return {"durum": "tamam"}
    y._basit_gonder = bg
    from solders.system_program import TransferParams, transfer
    from solders.transaction import Transaction
    import base64
    ix = transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=kp.pubkey(), lamports=1))
    await Yurutucu._basit(y, "aktarim", [ix], {}, cu=2_000)
    tx = Transaction.from_bytes(base64.b64decode(gonder["tel"]))
    msg = tx.message
    progs = [str(msg.account_keys[c.program_id_index]) for c in msg.instructions]
    cb = "ComputeBudget111111111111111111111111111111"
    ok(progs[:2] == [cb, cb] and len(progs) == 3, f"CU sınırı + CU fiyatı + transfer ({progs})")
    ok(bytes(msg.instructions[0].data)[0] == 2 and int.from_bytes(bytes(msg.instructions[0].data)[1:5], "little") == 2_000,
       "ilk talimat SetComputeUnitLimit(2000)")
    await Yurutucu._basit(y, "kira_iade", [ix] * 4, {})
    msg = Transaction.from_bytes(base64.b64decode(gonder["tel"])).message
    ok(int.from_bytes(bytes(msg.instructions[0].data)[1:5], "little") == 2_000 + Yurutucu.BASIT_CU_IX * 4, "kira iadesi: ix başına CU")


# ---------------------------------------------------------------- Rpc.tx hata ayrımı
async def rpc_testleri():
    r = object.__new__(R.Rpc)

    async def hatali(method, params=None, tries=3):
        raise R.RpcHata("kota")
    r.call = hatali
    eski = asyncio.sleep

    async def hizli(_):
        return None
    R.asyncio.sleep = hizli
    try:
        ok(await r.tx("x", tries=2) is None, "eski davranış: hata -> None")
        try:
            await r.tx("x", tries=2, hata=True)
            ok(False, "hata=True fırlatmalı")
        except R.RpcHata:
            ok(True, "hata=True: RPC hatası 'yok' sayılmaz")

        async def bos(method, params=None, tries=3):
            return None
        r.call = bos
        ok(await r.tx("x", tries=2, hata=True) is None, "hata=True ama zincirde gerçekten yok -> None")
    finally:
        R.asyncio.sleep = eski


# ---------------------------------------------------------------- Telegram taraf / ayar
def telegram_testleri():
    ok(taraf_coz("Kaldirac") == "kaldirac" and taraf_coz("KALDIRAÇ") == "kaldirac" and taraf_coz("Spot") == "spot", "büyük harf taraf")
    ok(taraf_coz("kasa") is None and taraf_coz("") is None, "bilinmeyen taraf -> None")
    istek = []
    cfg = {"anahtar.ana_cuzdan": "SOLADRES", "anahtar.ana_cuzdan_evm": "0xabc"}
    m = SimpleNamespace(ayar=SimpleNamespace(get=lambda k: cfg.get(k)),
                        kasa=SimpleNamespace(cekim_iste=lambda taraf, tutar, hedef, hepsi_fazla=False: istek.append((taraf, tutar, hedef)) or 7))
    h = object.__new__(Haberci)
    h.m = m
    h._cek(["Kaldirac", "50"])
    ok(istek and istek[-1] == ("kaldirac", 50.0, "0xabc"), f"/cek Kaldirac 50 -> kaldıraç ({istek[-1] if istek else None})")
    n = len(istek)
    cev = h._cek(["kasa", "50"])
    ok(len(istek) == n and "anlaşılamadı" in cev, "bilinmeyen tarafta çekim yok")
    ok(ayar_denetle({"spot.stop_pct": 0.3}) is not None, "stop %0,3 reddedilir")
    ok(ayar_denetle({"spot.stop_pct": float("nan")}) is not None, "NaN reddedilir")
    ok(ayar_denetle({"spot.stop_pct": 35}) is None, "stop 35 kabul")
    ok(ayar_denetle({"telegram.yoneticiler": []}) is not None, "telegram.* korumalı")


async def telegram_ayar_dur():
    deg = []
    cfg = {}
    m = SimpleNamespace(ayar=SimpleNamespace(get=lambda k: cfg.get(k)), ayar_komutu=lambda d, b: deg.append(d) or None)
    h = object.__new__(Haberci)
    h.m = m
    cev = await h.cevap("ayar", ["spot.stop_pct", "0,3"])
    ok(not deg and "reddedildi" in cev, "Telegram /ayar stop 0,3 uygulanmaz")
    await h.cevap("ayar", ["spot.stop_pct", "35"])
    ok(deg and deg[-1] == {"spot.stop_pct": 35}, "Telegram /ayar stop 35 uygulanır")
    await h.cevap("dur", ["Kaldirac"])
    ok(deg[-1] == {"genel.durdur_kaldirac": True}, f"/dur Kaldirac -> kaldıraç ({deg[-1]})")
    n = len(deg)
    cev = await h.cevap("dur", ["xyz"])
    ok(len(deg) == n and "anlaşılamadı" in cev, "/dur bilinmeyen taraf -> değişiklik yok")
    await h.cevap("dur", ["HEPSI"])
    ok(deg[-1] == {"genel.durdur_spot": True, "genel.durdur_kaldirac": True}, "/dur HEPSI")


# ---------------------------------------------------------------- genç havuz süzgeci
async def genc_havuz():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, T.USDC_AYAR)
        m.kasa.baslat("spot")
        ok(float(m.ayar.get("spot.kopya_min_yas_sa")) == 168.0, "varsayılan 168 sa")
        yaslar = {"A": 10.0, "B": 500.0}
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: ({"yas": yaslar[mint]} if mint in yaslar else {})
        for mint, beklenen, ad in (("A", None, "10 sa'lik havuz -> girilmez"), ("B", "acik", "500 sa'lik havuz -> girilir"),
                                   ("C", "acik", "yaş bilinmiyor -> girilir")):
            m.fiyat.px[mint] = 0.001
            t = m.kayit.ekle("spot", f"W{mint}", f"tr{mint}", f"W{mint}", "test", durum="izleniyor", takip="zincir")
            s = T.sinyal(m, t, mint, f"s{mint}", 5000.0)
            await m.spot_masa.sinyal(s, t, True)
            p = T.poz(m, mint)
            k = m.db.one("SELECT karar_neden FROM sinyal WHERE id=?", (s["id"],))
            if beklenen is None:
                ok(p is None and k["karar_neden"] == "genc_havuz", f"{ad} ({k['karar_neden']})")
            else:
                ok(p is not None and p["durum"] == beklenen, f"{ad} ({k['karar_neden']})")
        m.ayar.ayarla({"spot.kopya_min_yas_sa": 0}, "test")
        yaslar["D"] = 1.0
        m.fiyat.px["D"] = 0.001
        t = m.kayit.ekle("spot", "WD", "trD", "WD", "test", durum="izleniyor", takip="zincir")
        s = T.sinyal(m, t, "D", "sD", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        ok(T.poz(m, "D") is not None, "0 = kapalı")
        m.db.kapat()


# ---------------------------------------------------------------- gün sonu tekrarı
def gunsonu():
    kap = list(range(5))
    en_iyi, en_kotu = kap[:3], kap[3:][-3:][::-1]
    ok(not set(en_iyi) & set(en_kotu), "5 kapanışta en iyi / en kötü kesişmez")
    src = (KOK / "etre2" / "durum.py").read_text(encoding="utf-8")
    ok('"en_kotu": kap[3:][-3:][::-1]' in src, "durum.py düzeltmesi yerinde")
    js = (KOK / "etre2" / "web" / "terminal.js").read_text(encoding="utf-8")
    ok('d.duzey === "kanit"' in js and "a.x - spotOlcek()[0]" in js, "panel: kanıtlı rengi + dinamik stop")


async def ana():
    await yedek_testleri()
    uzak_testleri()
    await yurutucu_testleri()
    await rpc_testleri()
    telegram_testleri()
    await telegram_ayar_dur()
    await genc_havuz()
    gunsonu()


def main():
    asyncio.run(ana())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
