"""10 Kas (3. bölüm): gerçek paraya geçiş öncesi kapatılan açıklar. Ağ yok, gerçek cüzdan yok, hiçbir şey gönderilmez.
Spot: gönderilecek teklifin bandı ve dar kayma sınırı, band aşımında işlem gönderilmez, cüzdanda token görünmüyorsa hemen
sıfırlanmaz, süresi dolma blok yüksekliğine bakar, Sender yanıtı okunur. Kaldıraç: kasa hesap değerinden, hesap ↔ defter kasa
uyarısı, yatırma/çekme kaydı, borsada kendiliğinden kapanan pozisyonun gerçek dolumu, eşzamanlı giriş kilidi. Gözetmen uyarısı."""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.gercek import Gecis  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.motor import Motor, kal_defter_usd  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.masa import TOKEN_YOK_SN, SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import WSOL  # noqa: E402
from etre2.zincir.yurutucu import SON_MARJ, YurutmeHata, Yurutucu  # noqa: E402

SOL = 100.0
GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteFiyat:
    def __init__(self):
        self.px, self.bilgi, self.son = {}, {}, {}

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def dex(self, mintler):
        now = time.time()
        out = {k: {"fiyat": self.px[k], "likidite": 50000.0, "ts": now} for k in mintler if k in self.px}
        self.bilgi.update(out)
        return out

    def ozellik(self, mint, saat=12.0, simdi=None):
        return {}

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return []

    def token(self, mint):
        return {}


class SahteJup:
    """teklif(): alımda px'ten token; 'kac' verilirse İKİNCİ ve sonraki alım teklifleri o oranda pahalı (fiyat kaçtı)."""

    def __init__(self, f):
        self.f, self.kac, self.n, self.bps = f, 0.0, 0, []

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        self.bps.append(bps)
        if giris == WSOL:
            self.n += 1
            px = self.f.px[cikis] * (1 + (self.kac if self.n > 1 else 0.0))
            return {"outAmount": str(int(ham / 1e9 * SOL / px * 1e6)), "priceImpactPct": "0.001"}
        return {"outAmount": str(int(ham / 1e6 * self.f.px[giris] / SOL * 1e9)), "priceImpactPct": "0.001"}


class KayitYurutucu:
    """masa -> yürütücü çağrısını kaydeder (gerçek Yurutucu._takas ayrı sınanır)."""

    def __init__(self, db):
        self.db, self.ucusta, self.cagri = db, set(), []
        self.hata = None
        self.token_yok = False

    async def bakiye(self):
        return 5.0

    async def alim(self, mint, sol, pid=None, min_cikis=None):
        self.cagri.append({"mint": mint, "sol": sol, "min_cikis": min_cikis})
        if self.hata:
            raise self.hata
        d = {"miktar": 1000.0, "sol": -(sol + 0.00204 + 0.0001), "ucret": 0.0001, "kalan": 1000.0, "imza": "a"}
        iid = self.db.ekle("islem", dict(pozisyon_id=pid, ts=time.time(), tur="tx_alim", gercek=1, imza="a", durum="tamam",
                                         ham={"mint": mint, "sonuc": d}))
        return {"durum": "tamam", "islem_id": iid, "sonuc": d}

    async def satim(self, mint, miktar, sol_tahmin, pid=None, kat=1.0, kayma_bps=None, birim=None):
        if self.token_yok:
            raise YurutmeHata("cüzdanda bu token yok", "token_yok")
        d = {"miktar": 1000.0 if miktar is None else miktar, "sol": 0.2, "ucret": 0.0001, "kalan": 0.0, "imza": "s"}
        iid = self.db.ekle("islem", dict(pozisyon_id=pid, ts=time.time() - 5, tur="tx_satim", gercek=1, imza="s", durum="tamam",
                                         ham={"mint": mint, "sonuc": d}))
        return {"durum": "tamam", "islem_id": iid, "sonuc": d}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.yurutucu = KayitYurutucu(self.db)
        self.spot_masa = SpotMasa(self)
        self.hl_meta = {}

    def kadro_sonuc(self, *a):
        pass


def sinyal(m, t, mint, uid, usd, fiyat=None):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon="buy", varlik=mint, sembol=mint,
             usd=usd, fiyat_usd=fiyat if fiyat is not None else m.fiyat.px[mint], oran=None, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


async def spot():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=5.0, usd=500.0, mod="gercek"))
        m.kasa.zincir_bakiye["spot"] = 5.0
        m.ayar.ayarla({"spot.kopya_kaynak": "havuz", "spot.kasa_pct": 8.0, "spot.maks_gidis_donus_pct": 0.0}, "test")
        m.ayar.data["genel"]["mod_spot"] = "gercek"            # yalnız bellekte: test sahte yürütücüyle çalışır
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        for k in "ABC":
            m.fiyat.px[k] = 0.001

        # ---- masa yürütücüye band tavanındaki alt sınırı iletir
        s = sinyal(m, t, "A", "a1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        c = m.yurutucu.cagri[-1]
        beklenen = int(c["sol"] * SOL / (0.001 * 1.03) * 1e6)
        ok(abs(c["min_cikis"] - beklenen) <= 2, f"alt sınır = band tavanındaki fiyattan token ({c['min_cikis']} ≈ {beklenen})")
        ok(m.db.one("SELECT durum FROM pozisyon WHERE varlik='A'")["durum"] == "acik", "gerçek alım açıldı (sahte yürütücü)")

        # ---- yürütücü 'bant' derse hiçbir şey gönderilmemiştir: pozisyon iptal, karar atlandı/bant_ust
        m.yurutucu.hata = YurutmeHata("gönderilecek teklif bandı aştı", "bant")
        s = sinyal(m, t, "B", "b1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        k = m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],))
        ok(m.db.one("SELECT durum FROM pozisyon WHERE varlik='B'")["durum"] == "iptal" and (k["karar"], k["karar_neden"]) == ("atlandi", "bant_ust"),
           f"ikinci teklif bandı aşınca alım gönderilmez ({k})")
        m.yurutucu.hata = None

        # ---- fiyatı bilinmeyen (akış) alımda alt sınır denetlenen teklifin %3 altı
        s = sinyal(m, t, "C", "c1", 5000.0, fiyat=0)
        s["kaynak"] = "akis"
        m.db.x("UPDATE sinyal SET kaynak='akis', fiyat_usd=NULL WHERE id=?", (s["id"],))
        s["fiyat_usd"] = None
        await m.spot_masa.sinyal(s, t, True)
        c = m.yurutucu.cagri[-1]
        ok(c["mint"] == "C" and abs(c["min_cikis"] - int(c["sol"] * SOL / 0.001 * 1e6 * 0.97)) <= 2, "trader fiyatı yoksa teklifin %3 altı")

        # ---- cüzdanda token görünmüyor: hemen sıfırlanmaz, TOKEN_YOK_SN sürerse kapanır
        p = m.db.one("SELECT * FROM pozisyon WHERE varlik='A'")
        m.yurutucu.token_yok = True
        await m.spot_masa._sat(p, 1.0, "stop", 0.0005, SOL)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        dj = json.loads(q["durum_json"] or "{}")
        ok(q["durum"] == "acik" and dj.get("token_yok_ts") and "bekleyen_satis" not in dj, "token görünmüyor: pozisyon açık kaldı, sayaç başladı")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE tur='uyari' AND metin LIKE '%token görünmüyor%'") == 1, "ilk görülmede uyarı")
        await m.spot_masa._sat(q, 1.0, "stop", 0.0005, SOL)        # 60 sn dolmadan yeniden denenmez
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE tur='uyari' AND metin LIKE '%token görünmüyor%'") == 1, "dakikada bir denenir")
        m.yurutucu.token_yok = False
        dj["token_yok_son"] -= 61
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        await m.spot_masa._sat(q, 0.5, "ayna", 0.001, SOL)         # token geri göründü: satış olur, sayaç silinir
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(q["durum"] == "acik" and q["kalan"] < p["kalan"] and "token_yok_ts" not in (q["durum_json"] or ""), "token görününce satış yapıldı, sayaç silindi")
        m.yurutucu.token_yok = True
        await m.spot_masa._sat(q, 1.0, "stop", 0.0005, SOL)
        dj = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],))["durum_json"])
        dj["token_yok_ts"] -= TOKEN_YOK_SN + 1
        dj["token_yok_son"] -= 61
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        await m.spot_masa._sat(q, 1.0, "stop", 0.0005, SOL)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "cuzdanda_yok", f"{TOKEN_YOK_SN // 60} dk boyunca yoksa kapatıldı")


class SahteRpc:
    def __init__(self):
        self.yukseklik, self.durum = 1000, None

    async def call(self, method, params=None, tries=3):
        if method == "getSignatureStatuses":
            return {"value": [self.durum]}
        if method == "getBlockHeight":
            return self.yukseklik
        return None

    async def tx(self, imza, tries=5, hata=False):             # 12 Kas: süresi doldu demeden önce işlem bir kez daha aranır
        return None


async def yurutucu():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        ayar = Ayar(Path(td) / "s.json")
        db = DB(Path(td) / "t.db", SEMA)
        f = SahteFiyat()
        f.px["A"] = 0.001
        jup = SahteJup(f)
        rpc = SahteRpc()
        y = Yurutucu(ayar, db, rpc, jup, None, f)
        await y.c.aclose()

        # ---- _takas: gönderilecek teklif alt sınırın altındaysa hiçbir şey kurulmadan/gönderilmeden hata
        jup.n, jup.kac = 1, 0.05                               # yürütücünün teklifi denetlenenden %5 pahalı
        min_cikis = int(0.1 * SOL / (0.001 * 1.03) * 1e6)
        try:
            await y._takas("alim", WSOL, "A", int(0.1 * 1e9), "A", 0.1, None, min_cikis=min_cikis)
            ok(False, "bant hatası bekleniyordu")
        except YurutmeHata as e:
            ok(e.kod == "bant" and not db.val("SELECT COUNT(*) FROM islem"), "bandı aşan teklif gönderilmedi (defterde işlem yok)")
        ok(jup.bps[-1] == 400, f"gerçek alımın kayma sınırı dar ({jup.bps[-1]} bps)")
        ayar.ayarla({"spot.gercek_alim_kayma_bps": 1200}, "test")
        try:
            await y._takas("alim", WSOL, "A", int(0.1 * 1e9), "A", 0.1, None, min_cikis=min_cikis)
        except YurutmeHata:
            pass
        ok(jup.bps[-1] == 800, "dar sınır genel alım kaymasını aşamaz (en küçüğü)")

        # ---- mutabakat: işlem zincirde görünmüyor; yalnız süre dolunca DEĞİL, geçerlilik bloğu da geçince 'süresi doldu'
        iid = db.ekle("islem", dict(ts=time.time() - 400, tur="tx_alim", gercek=1, imza="i1", durum="belirsiz",
                                    ham={"mint": "A", "son_gecerli": 2000}))
        rpc.yukseklik = 2000 + SON_MARJ - 1
        await y.mutabakat()
        ok(db.one("SELECT durum FROM islem WHERE id=?", (iid,))["durum"] == "belirsiz", "geçerlilik bloğu geçmeden süresi dolmuş sayılmaz")
        rpc.yukseklik = 2000 + SON_MARJ + 1
        await y.mutabakat()
        ok(db.one("SELECT durum FROM islem WHERE id=?", (iid,))["durum"] == "suresi_doldu", "blok geçince süresi doldu")
        iid2 = db.ekle("islem", dict(ts=time.time() - 400, tur="tx_alim", gercek=1, imza="i2", durum="belirsiz", ham={"mint": "A"}))
        await y.mutabakat()
        ok(db.one("SELECT durum FROM islem WHERE id=?", (iid2,))["durum"] == "belirsiz", "geçerlilik bilgisi yoksa 15 dk beklenir")
        db.x("UPDATE islem SET ts=? WHERE id=?", (time.time() - 901, iid2))
        await y.mutabakat()
        ok(db.one("SELECT durum FROM islem WHERE id=?", (iid2,))["durum"] == "suresi_doldu", "15 dk sonra süresi doldu")

        # ---- Sender yanıtı okunur
        class Yanit:
            def __init__(self, kod, govde):
                self.status_code, self._g, self.text = kod, govde, str(govde)

            def json(self):
                return self._g

        class C:
            def __init__(self, yanit):
                self.yanit = yanit

            async def post(self, *a, **k):
                return self.yanit
        y.c = C(Yanit(400, {"jsonrpc": "2.0", "error": {"code": -32602, "message": "Invalid request"}, "id": "1"}))
        await y._gonder_sender("AAAA")
        y.c = C(Yanit(200, {"jsonrpc": "2.0", "result": "imza", "id": "1"}))
        await y._gonder_sender("AAAA")
        ok(y.say.get("sender_hata") == 1, "Sender reddi sayılıyor, kabulü sayılmıyor")
        db.kapat()


class SahteHL:
    def __init__(self):
        self.dolum, self.defter, self.hesap, self.mids = [], [], 0.0, {}

    async def mid(self, coin):
        return self.mids.get(coin)

    async def durum(self, a, dex=None, ek=0):
        return {"assetPositions": [], "marginSummary": {"accountValue": str(self.hesap)}}

    async def dolumlar(self, a, bas_ms, son_ms=None):
        return [f for f in self.dolum if f["time"] >= bas_ms]

    async def info(self, g, beklenen=0, tries=3):
        return [x for x in self.defter if x["time"] >= g.get("startTime", 0)]


class KM:
    """Kaldıraç tarafı için küçük motor: Motor'un bağlı olmayan yöntemleri bu nesneyle çağrılır."""

    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.hl = SahteHL()
        self.kal_cuzdan = type("C", (), {"adres": "0xBEN"})()
        self.spot_cuzdan = type("C", (), {"adres": None, "var": lambda s: False})()
        self.kayit = Kayit(self.db)
        self.dolum = Dolum()
        self.hl_meta = {}
        self.yurutucu = type("Y", (), {"ucusta": set()})()
        self.kal_masa = KaldiracMasa(self)

    def kadro_sonuc(self, *a):
        pass

    kal_liq_esitle = Motor.kal_liq_esitle                       # 9 Ara: mutabakat likidasyonu HL'den eşitler
    _kal_acik_gercek_say = Motor._kal_acik_gercek_say           # 9 Ara: bakiye_guncelle sayımı bu yöntemle yapar


async def kaldirac():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = KM(td)
        m.ayar.data["genel"]["mod_kaldirac"] = "gercek"
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2.0, usd=200.0, mod="gercek"))

        # ---- kasa: hesap değeri okununca doğruluk kaynağı o; defter kasası ayrıca döner
        o = m.kasa.ozet("kaldirac")
        ok(abs(o["toplam_usd"] - 200.0) < 1e-9 and abs(o["defter_usd"] - 200.0) < 1e-9, "hesap okunmadan kasa defterden")
        m.hl.hesap = 212.5
        await Motor.bakiye_guncelle(m)
        o = m.kasa.ozet("kaldirac")
        ok(m.kasa.zincir_bakiye["kaldirac"] == 212.5 and abs(o["toplam_usd"] - 212.5) < 1e-9 and abs(o["defter_usd"] - 200.0) < 1e-9,
           f"gerçek kasa Hyperliquid hesap değerinden ({o['toplam_usd']})")
        m.hl.hesap = 0.0                                        # ayrıştırılamayan yanıt: bilinen son değer korunur
        await Motor.bakiye_guncelle(m)
        ok(m.kasa.zincir_bakiye["kaldirac"] == 212.5, "0 dönen okuma kasayı sıfırlamaz")
        marj, engel = m.kasa.tutar("kaldirac", oran=0.05)
        ok(engel is None and abs(marj - 212.5 * 0.05) < 1e-6, "işlem tutarı hesap değerine göre")

        # ---- hesap ↔ defter kasa farkı uyarısı (%2 ve 2 $ üstü)
        sorun = await Motor.hesap_mutabakat(m)
        ok(any(s[1] == "kasa" for s in sorun), f"kasa farkı uyarıldı ({[s[2][:40] for s in sorun]})")
        m.kasa.zincir_bakiye["kaldirac"] = 201.0
        ok(not any(s[1] == "kasa" for s in await Motor.hesap_mutabakat(m)), "küçük fark uyarılmaz")

        # ---- defter kayıtlarının perp hesabına etkisi (biçim canlı yanıtla doğrulandı)
        ben = "0xben"
        ok(kal_defter_usd({"type": "deposit", "usdc": "150.0"}, ben) == 150.0, "deposit +")
        ok(kal_defter_usd({"type": "withdraw", "usdc": "49.0", "fee": "1.0"}, ben) == -50.0, "withdraw − (ücret dahil)")
        ok(kal_defter_usd({"type": "accountClassTransfer", "usdc": "20", "toPerp": True}, ben) == 20.0
           and kal_defter_usd({"type": "accountClassTransfer", "usdc": "20", "toPerp": False}, ben) == -20.0, "spot <-> perp aktarımı")
        ok(kal_defter_usd({"type": "send", "user": "0xbaska", "destination": "0xBEN", "sourceDex": "spot", "destinationDex": "",
                           "token": "USDC", "amount": "75", "usdcValue": "75", "fee": "0"}, ben) == 75.0, "send: perp hesabımıza gelen +")
        ok(kal_defter_usd({"type": "send", "user": "0xBEN", "destination": "0xbaska", "sourceDex": "", "destinationDex": "",
                           "token": "USDC", "amount": "30", "usdcValue": "30", "fee": "0.5"}, ben) == -30.5, "send: perp hesabımızdan giden −")
        ok(kal_defter_usd({"type": "send", "user": "0xBEN", "destination": "0xBEN", "sourceDex": "spot", "destinationDex": "spot",
                           "token": "USDC", "amount": "30"}, ben) == 0.0, "send: perp dışı hareket etkisiz")
        ok(kal_defter_usd({"type": "send", "user": "0xa", "destination": "0xBEN", "destinationDex": "", "token": "HYPE", "amount": "3"}, ben) == 0.0,
           "USDC olmayan token etkisiz")
        ok(kal_defter_usd({"type": "spotTransfer", "token": "HYPE"}, ben) == 0.0 and kal_defter_usd({"type": "yeniTur"}, ben) is None,
           "perp dışı tür 0, tanınmayan tür None")

        # ---- yatırma/çekme taraması: ilk çalışmada geçmiş alınmaz, sonra kasa hareketi yazılır
        await Motor.kal_yatirma_tara(m)
        son = int(m.db.meta("kal_yatirma_son"))
        ok(son > 0 and m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf='kaldirac'") == 1, "ilk çalışma: yalnız başlangıç noktası")
        m.hl.defter = [{"time": son + 1000, "hash": "0xh1", "delta": {"type": "deposit", "usdc": "100.0"}},
                       {"time": son + 2000, "hash": "0xh2", "delta": {"type": "withdraw", "usdc": "39.0", "fee": "1.0"}},
                       {"time": son + 3000, "hash": "0xh3", "delta": {"type": "rewardsClaim", "amount": "1"}}]
        await Motor.kal_yatirma_tara(m)
        h = m.db.q("SELECT tur, usd FROM kasa_hareket WHERE taraf='kaldirac' ORDER BY id")
        ok([(x["tur"], x["usd"]) for x in h[1:]] == [("yatirma", 100.0), ("cekim", -40.0)], f"yatırma ve çekim kaydedildi ({h[1:]})")
        await Motor.kal_yatirma_tara(m)
        ok(m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf='kaldirac'") == 3, "aynı kayıt ikinci kez yazılmaz")
        ok(abs(m.kasa.ozet("kaldirac")["defter_usd"] - 260.0) < 1e-9, "defter kasası yatırma/çekmeyi izler")

        # ---- borsada kendiliğinden kapanan pozisyon: gerçek kapanış dolumlarından fiyat ve ücret
        now = time.time()
        pid = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=1, varlik="XYZ", sembol="XYZ", yon="long",
                                         durum="acik", acilis_ts=now - 3600, giris_fiyat=10.0, miktar=2.0, kalan=2.0, maliyet=10.0,
                                         kaldirac=2.0, notional=20.0, likidasyon=5.5, gercek=1, birim="USD", durum_json={"secim": 1}))
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pid,))
        ok(await m.kal_masa._borsa_kapanis(p) is None, "kapanış dolumu yoksa None")
        ms = int(now * 1000)
        m.hl.dolum = [{"coin": "XYZ", "dir": "Open Long", "px": "10", "sz": "2", "fee": "0.009", "time": ms - 3_500_000},
                      {"coin": "XYZ", "dir": "Close Long", "px": "6.0", "sz": "0.5", "fee": "0.002", "time": ms - 60_000},
                      {"coin": "XYZ", "dir": "Liquidated Isolated Long", "px": "5.6", "sz": "1.5", "fee": "0.004", "time": ms - 30_000},
                      {"coin": "ABC", "dir": "Close Long", "px": "1", "sz": "9", "fee": "1", "time": ms - 10_000}]
        px, ucret = await m.kal_masa._borsa_kapanis(p)
        ok(abs(px - (6.0 * 0.5 + 5.6 * 1.5) / 2.0) < 1e-9 and abs(ucret - 0.006) < 1e-9, f"ortalama kapanış fiyatı ve ücret ({px}, {ucret})")
        ok(m.kal_masa._bk_tasfiye.get(p["id"]) is True, "6 Ara: kapanışın çoğu tasfiye dolumu -> tasfiye izi")
        ok(isinstance(m.kal_masa._secim_kilit, asyncio.Lock), "seçimli girişler sıraya alınır (kilit)")

        # ---- gerçeğe geçiş kontrolleri dolar eşiğiyle
        m.yurutucu = type("Y", (), {"bakiye": lambda s: _yap(1.5), "ucusta": set()})()
        m.spot_cuzdan = type("C", (), {"adres": "W", "var": lambda s: True})()
        d = await Gecis(m)._durum({})
        k = next(x for x in d["spot"]["kontroller"] if x["ad"].startswith("Bakiye"))
        ok(k["ok"] and "100" in k["ad"], f"1,5 SOL (150 $) ≥ 100 $ eşiği ({k['ad']})")
        m.ayar.ayarla({"genel.gercek_min_usd": 200.0}, "test")
        d = await Gecis(m)._durum({})
        k = next(x for x in d["spot"]["kontroller"] if x["ad"].startswith("Bakiye"))
        ok(not k["ok"], "eşik 200 $ iken 150 $ yetmez")


async def _yap(v):
    return v


def gozetmen():
    import calistir
    eski = calistir.KOK
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        calistir.KOK = Path(td)                                 # settings.json yok: hiçbir yere bağlanmadan False
        try:
            ok(calistir.telegram_uyar("deneme") is False, "ayar yoksa gözetmen uyarısı sessizce False")
            (Path(td) / "settings.json").write_text(json.dumps({"anahtar": {"telegram_token": "", "telegram_chat_id": ""}}), encoding="utf-8")
            ok(calistir.telegram_uyar("deneme") is False, "jeton/sohbet boşsa gönderim denenmez")
        finally:
            calistir.KOK = eski


def main():
    asyncio.run(spot())
    asyncio.run(yurutucu())
    asyncio.run(kaldirac())
    gozetmen()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
