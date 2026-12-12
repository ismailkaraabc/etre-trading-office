"""v3 (14 Kas): spot GERÇEK yürütmenin USDC yolu. Ağ yok: sahte RPC / Jupiter / yürütücü.
Kapsam: dolum ayrıştırma (USDC karşı parası), yürütücü alım/satım yönü ve tutar birimi, bakiye / gaz denetimi, mutabakat,
masa muhasebesi (maliyet/gelen USDC, ücret SOL -> USDC, kira 0), dışarıdan USDC yatırma/çekme taraması, çekim reddi,
gerçeğe geçiş denetimleri."""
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
from etre2.kasa import Kasa  # noqa: E402
from etre2.risk import Risk  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot import masa as MS  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import USDC, WSOL  # noqa: E402
from etre2.zincir.ayristir import ata_adresi, kendi_dolum  # noqa: E402
from etre2.zincir.yurutucu import Yurutucu, YurutmeHata  # noqa: E402

GECEN, KALAN = 0, []
SOL = 100.0
BOT = "6swiTCWtSwqi8sm9wzNwKA9NEpJWbXjLcVz654u7zz4W"      # geçerli bir Solana adresi (ata_adresi için)


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def tb(owner, mint, ui, ond=6):
    return {"owner": owner, "mint": mint, "uiTokenAmount": {"uiAmountString": str(ui), "amount": str(int(ui * 10 ** ond)),
                                                             "decimals": ond}}


def tx_ornek(once, sonra, sol_once, sol_sonra, fee=5000, hesap=BOT):
    return {"meta": {"err": None, "fee": fee, "preBalances": [int(sol_once * 1e9)], "postBalances": [int(sol_sonra * 1e9)],
                     "preTokenBalances": once, "postTokenBalances": sonra},
            "transaction": {"message": {"accountKeys": [{"pubkey": hesap}]}}}


def ayristirma():
    # alım: 16 USDC -> 1000 TOK; SOL yalnız ücret + kira
    tx = tx_ornek([tb(BOT, USDC, 200.0)], [tb(BOT, USDC, 184.0), tb(BOT, "TOK", 1000.0)], 1.0, 1.0 - 0.00204 - 0.000005)
    d = kendi_dolum(tx, BOT, "TOK", USDC)
    ok(d and d["yon"] == "buy" and abs(d["miktar"] - 1000) < 1e-9 and abs(d["kote"] + 16.0) < 1e-9, f"alım: USDC −16 ({d})")
    ok(abs(d["sol"] + 0.002045) < 1e-9 and abs(d["ucret"] - 0.000005) < 1e-12, f"alım: SOL değişimi yalnız ücret + kira ({d['sol']})")
    # satış: 1000 TOK -> 20 USDC
    tx = tx_ornek([tb(BOT, USDC, 184.0), tb(BOT, "TOK", 1000.0)], [tb(BOT, USDC, 204.0), tb(BOT, "TOK", 0.0)], 1.0, 0.999995)
    d = kendi_dolum(tx, BOT, "TOK", USDC)
    ok(d["yon"] == "sell" and abs(d["kote"] - 20.0) < 1e-9 and d["kalan"] == 0.0, f"satış: USDC +20 ({d})")
    # kote verilmezse eski davranış: 'kote' anahtarı yok
    ok("kote" not in kendi_dolum(tx, BOT, "TOK"), "kote verilmezse SOL davranışı aynı")
    # başkasının USDC'si sayılmaz
    tx = tx_ornek([tb("BASKA", USDC, 50.0), tb(BOT, USDC, 10.0)], [tb("BASKA", USDC, 66.0), tb(BOT, USDC, 0.0), tb(BOT, "TOK", 5.0)], 1, 1)
    ok(abs(kendi_dolum(tx, BOT, "TOK", USDC)["kote"] + 10.0) < 1e-9, "yalnız botun USDC hesabı sayılır")
    # 30 Kas: SOL satışında Jupiter'in ara rota token'ı için açıp boş bıraktığı hesabın kirası (ara_kira) gelirden düşmez
    def ix(owner, mint, ui, j):
        return {**tb(owner, mint, ui), "accountIndex": j}
    tx = {"meta": {"err": None, "fee": 5000, "preBalances": [int(1.0 * 1e9), 2039280, 0, 0],
                   "postBalances": [int((1.0 + 0.05 - 0.00156) * 1e9), 0, 1560000, 2039280],
                   "preTokenBalances": [ix(BOT, "TOK", 1000.0, 1)],
                   "postTokenBalances": [ix(BOT, "TOK", 0.0, 1), ix(BOT, "ARA", 0.0, 2), ix(BOT, "DOLU", 3.0, 3)]},
          "transaction": {"message": {"accountKeys": [{"pubkey": BOT}, {"pubkey": "h1"}, {"pubkey": "h2"}, {"pubkey": "h3"}]}}}
    d = kendi_dolum(tx, BOT, "TOK")
    ok(abs(d.get("ara_kira", 0) - 0.00156) < 1e-12, f"ara rota hesabı kirası okunur, dolu yeni hesap sayılmaz ({d})")
    gelen, _ = MS._gercek_satis(d)
    ok(abs(gelen - (0.05 - 0.00156 + 0.000005 + 0.00156)) < 1e-9, f"satış geliri ara kirayı geri ekler ({gelen})")
    ok("ara_kira" not in kendi_dolum(tx_ornek([tb(BOT, "TOK", 5.0)], [tb(BOT, "TOK", 0.0)], 1.0, 1.01), BOT, "TOK"),
       "ara hesap yoksa ara_kira yok")


class SahteFiyat:
    def __init__(self):
        self.px, self.bilgi = {}, {}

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


class Cuz:
    adres = BOT

    def var(self):
        return True


class Rpc:
    """getBalance / getTokenAccountsByOwner sahtesi."""

    def __init__(self, sol=0.5, usdc=200.0):
        self.sol, self.usdc, self.cagri = sol, usdc, []

    async def call(self, yontem, params=None, tries=None):
        self.cagri.append(yontem)
        if yontem == "getBalance":
            return {"value": int(self.sol * 1e9)}
        if yontem == "getTokenAccountsByOwner":
            if self.usdc is None:
                return None
            if (params[1] or {}).get("mint") == USDC:
                return {"value": [{"pubkey": "ATA1", "account": {"data": {"parsed": {"info": {
                    "mint": USDC, "tokenAmount": {"uiAmountString": str(self.usdc), "amount": str(int(self.usdc * 1e6))}}}}}}]}
            return {"value": []}
        return None


async def yurutucu_yonu():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        ayar = Ayar(Path(td) / "s.json")
        ayar.ayarla({"spot.birim": "USDC"}, "test")
        db = DB(Path(td) / "t.db", SEMA)
        rpc = Rpc()
        y = Yurutucu(ayar, db, rpc, None, Cuz(), SahteFiyat())
        cagri = []

        async def takas(tur, giris, cikis, ham, mint, sol_degeri, pid, kat=1.0, min_cikis=None, kayma_bps=None):
            cagri.append(dict(tur=tur, giris=giris, cikis=cikis, ham=ham, sol_degeri=sol_degeri))
            return {"durum": "tamam"}

        y._takas = takas
        ok(y.birim == "USDC" and abs(await y.kote_bakiye() - 200.0) < 1e-9 and abs(await y.kasa_bakiye() - 200.0) < 1e-9,
           "kasa bakiyesi USDC hesabından")
        await y.alim("TOK", 16.0, 1)
        c = cagri[-1]
        ok(c["giris"] == USDC and c["cikis"] == "TOK" and c["ham"] == 16_000_000, f"alım USDC ile, 6 ondalık ({c})")
        ok(abs(c["sol_degeri"] - 0.16) < 1e-9, "öncelik ücreti için tutarın SOL karşılığı (16 $ / 100)")
        rpc.usdc = 10.0
        try:
            await y.alim("TOK", 16.0, 1)
            h = None
        except YurutmeHata as e:
            h = e.kod
        ok(h == "bakiye", "USDC yetmiyorsa alım gönderilmez")
        rpc.usdc, rpc.sol = 200.0, 0.005
        try:
            await y.alim("TOK", 16.0, 1)
            h = None
        except YurutmeHata as e:
            h = (e.kod, "gaz" in str(e))
        ok(h == ("bakiye", True), "gaz için SOL yetmiyorsa alım gönderilmez")
        rpc.usdc = None
        try:
            await y.kote_bakiye()
            h = False
        except RuntimeError:
            h = True
        ok(h, "okunamayan USDC bakiyesi 0 sayılmaz (istisna)")

        # satış: token hesabı sahtesi
        async def tokenlar():
            return [{"mint": "TOK", "miktar": 1000.0, "ham": 1_000_000_000, "hesap": "H", "program": "P", "vergi_tutulan": 0}]

        y.tokenlar = tokenlar
        await y.satim("TOK", None, 20.0, 1, birim="USDC")
        c = cagri[-1]
        ok(c["giris"] == "TOK" and c["cikis"] == USDC and abs(c["sol_degeri"] - 0.2) < 1e-9, f"satış USDC'ye ({c})")
        await y.satim("TOK", 500.0, 0.1, 1, birim="SOL")           # eski SOL pozisyonu kendi birimiyle satılır
        c = cagri[-1]
        ok(c["cikis"] == WSOL and c["ham"] == 500_000_000 and abs(c["sol_degeri"] - 0.1) < 1e-9, "SOL pozisyonu SOL'e satılır")

        # _takas karşı parayı işleme yazar; mutabakat onunla okur
        y2 = Yurutucu(ayar, db, rpc, None, Cuz(), SahteFiyat())
        gorulen = {}

        async def kayit(tur, q, kurulan, sender, bahsis, mint, pid, kote=None):
            gorulen["kote"] = kote
            return {"durum": "tamam"}

        async def kur_v2(giris, cikis, ham, bps, sol, kat, sender, min_cikis=None):
            return {"outAmount": "1", "_v2": True}, ("tx", 1)

        y2._gonder_kayit, y2._kur_v2 = kayit, kur_v2
        await y2._takas("alim", USDC, "TOK", 1, "TOK", 0.1, None)
        ok(gorulen["kote"] == USDC, "USDC alımında karşı para işleme yazılır")
        await y2._takas("satim", "TOK", WSOL, 1, "TOK", 0.1, None)
        ok(gorulen["kote"] is None, "SOL satışında karşı para yok")

        class RpcM(Rpc):
            async def call(self, yontem, params=None, tries=None):
                if yontem == "getSignatureStatuses":
                    return {"value": [{"confirmationStatus": "confirmed", "err": None}]}
                return await super().call(yontem, params, tries)

            async def tx(self, imza, tries=None):
                return tx_ornek([tb(BOT, USDC, 184.0), tb(BOT, "TOK", 1000.0)], [tb(BOT, USDC, 204.0), tb(BOT, "TOK", 0.0)], 1.0, 0.999995)

        y3 = Yurutucu(ayar, db, RpcM(), None, Cuz(), SahteFiyat())
        iid = db.ekle("islem", dict(ts=time.time() - 30, tur="tx_satim", gercek=1, imza="zz", durum="belirsiz",
                                    ham={"mint": "TOK", "kote": USDC}))
        await y3.mutabakat()
        r = db.one("SELECT durum, ham FROM islem WHERE id=?", (iid,))
        s = json.loads(r["ham"])["sonuc"]
        ok(r["durum"] == "tamam" and abs(s["kote"] - 20.0) < 1e-9, f"mutabakat USDC dolumunu okur ({s})")
        for x in (y, y2, y3):
            await x.kapat()


class SahteYurutucu:
    """USDC gerçek yürütücünün defter davranışı."""

    def __init__(self, db):
        self.db, self.ucusta, self.cagri = db, set(), []
        self.usdc, self.satis_usdc = 200.0, 20.0

    async def bakiye(self):
        return 0.5

    async def kote_bakiye(self):
        return self.usdc

    async def kasa_bakiye(self):
        return self.usdc

    def _tx(self, tur, pid, durum, sonuc=None):
        ham = {"mint": "M", "kote": USDC}
        if sonuc:
            ham["sonuc"] = sonuc
        return self.db.ekle("islem", dict(pozisyon_id=pid, ts=time.time(), tur=tur, gercek=1, imza=f"imza{pid}{tur}",
                                          durum=durum, ham=ham))

    async def alim(self, mint, sol, pid=None, min_cikis=None):
        self.cagri.append(("alim", sol))
        self.usdc -= sol
        d = {"miktar": 1000.0, "kote": -sol, "sol": -(0.00204 + 0.0001), "ucret": 0.0001, "kalan": 1000.0, "imza": "a"}
        return {"durum": "tamam", "islem_id": self._tx("tx_alim", pid, "tamam", d), "sonuc": d}

    async def satim(self, mint, miktar, sol_tahmin, pid=None, kat=1.0, kayma_bps=None, birim=None):
        self.cagri.append(("satim", birim, sol_tahmin))
        self.usdc += self.satis_usdc
        d = {"miktar": 1000.0, "kote": self.satis_usdc, "sol": -0.0001, "ucret": 0.0001, "kalan": 0.0, "imza": "s"}
        return {"durum": "tamam", "islem_id": self._tx("tx_satim", pid, "tamam", d), "sonuc": d}


class SahteJup:
    def __init__(self, f):
        self.f = f

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if giris == USDC:
            return {"outAmount": str(int(ham / 1e6 / self.f.px[cikis] * 1e6)), "priceImpactPct": "0.001"}
        return {"outAmount": str(int(ham / 1e6 * self.f.px[giris] * 1e6)), "priceImpactPct": "0.001"}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.ayar.ayarla({"spot.birim": "USDC", "genel.mod_spot": "gercek", "spot.kopya_kaynak": "havuz", "spot.kasa_pct": 8.0,
                          "spot.maks_gidis_donus_pct": 0.0}, "test")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.risk = Risk(self)
        self.yurutucu = SahteYurutucu(self.db)
        self.spot_masa = SpotMasa(self)

    def kadro_sonuc(self, *a):
        pass


async def masa_gercek():
    ok(MS._gercek_alim({"miktar": 5.0, "kote": -16.0, "sol": -0.00214, "ucret": 0.0001}, 16.0, "USDC", 100.0) == (5.0, 16.0, 0.01, 0.0),
       "alım dolumu: maliyet USDC, ücret SOL -> USDC, kira 0")
    ok(MS._gercek_satis({"miktar": 5.0, "kote": 20.0, "sol": -0.0001, "ucret": 0.0001}, "USDC", 100.0) == (20.0, 0.01),
       "satış dolumu: gelen USDC")
    t, m_, u, k = MS._gercek_alim({"miktar": 5.0, "sol": -0.1021, "ucret": 0.0001}, 0.1, "SOL", 100.0)
    ok(abs(m_ - 0.1) < 1e-9 and abs(k - 0.002) < 1e-9 and u == 0.0001, "SOL alım dolumu değişmedi")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=200.0, usd=200.0, mod="gercek"))
        m.kasa.zincir_bakiye["spot"] = 200.0
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        m.fiyat.px["A"] = 0.016
        s = dict(uid="a1", taraf="spot", trader_id=t["id"], ts=time.time(), alinan_ts=time.time(), yon="buy", varlik="A",
                 sembol="A", usd=5000.0, fiyat_usd=0.016, oran=None, kaynak="zincir-ws")
        s["id"] = m.db.ekle("sinyal", s)
        await m.spot_masa.sinyal(s, t, True)
        p = m.db.one("SELECT * FROM pozisyon WHERE varlik='A'")
        ok(p and p["durum"] == "acik" and p["gercek"] == 1 and p["birim"] == "USDC", f"gerçek USDC pozisyonu açıldı ({p and p['durum']})")
        ok(m.yurutucu.cagri[0] == ("alim", 16.0), f"yürütücüye 16 USDC ({m.yurutucu.cagri[0]})")
        ok(abs(p["maliyet"] - 16.0) < 1e-9 and p["kira"] == 0.0 and abs(p["ucret"] - 0.01) < 1e-9,
           f"defter: maliyet 16 USDC, kira 0, ücret 0,01 $ ({p['maliyet']}, {p['kira']}, {p['ucret']})")
        ok(abs(p["giris_fiyat"] - 0.016) < 1e-9, f"giriş fiyatı $ ({p['giris_fiyat']})")
        o = m.kasa.ozet("spot")
        ok(abs(o["nakit"] - 184.0) < 1e-9 and abs(o["toplam_usd"] - 200.0) < 1e-6, f"kasa: nakit zincirdeki USDC, toplam 200 ({o['nakit']}, {o['toplam_usd']})")
        await m.spot_masa._sat(p, 1.0, "stop", 0.02, SOL)
        p = m.db.one("SELECT * FROM pozisyon WHERE varlik='A'")
        c = m.yurutucu.cagri[-1]
        ok(c[0] == "satim" and c[1] == "USDC" and abs(c[2] - 20.0) < 1e-9, f"satış: birim USDC, tahmin 20 USDC ({c})")
        ok(p["durum"] == "kapali" and abs(p["gelen"] - 20.0) < 1e-9 and abs(p["pnl"] - (20 - 16 - 0.02)) < 1e-9,
           f"kapanış: gelen 20 USDC, K/Z +3,98 ({p['gelen']}, {p['pnl']})")
        o = m.kasa.ozet("spot")
        ok(abs(o["toplam_usd"] - 204.0) < 1e-9 and o["acik_n"] == 0, f"kasa 204 USDC ({o['toplam_usd']})")
        # USDC gerçek modda çekimi bot yapmaz
        try:
            m.kasa.cekim_iste("spot", 10.0, "HEDEF")
            h = False
        except ValueError as e:
            h = "elle" in str(e)
        ok(h, "USDC gerçek modda çekim talebi reddedilir (yol tarifi)")
        ok(m.db.val("SELECT COUNT(*) FROM cekim", (), 0) == 0, "reddedilen çekim kaydedilmez")


async def yatirma_taramasi():
    from etre2.motor import Motor
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        ayar = Ayar(Path(td) / "s.json")
        ayar.ayarla({"spot.birim": "USDC", "genel.mod_spot": "gercek"}, "test")
        db = DB(Path(td) / "t.db", SEMA)
        ata = ata_adresi(BOT, USDC)
        txs = {
            "yat": tx_ornek([tb(BOT, USDC, 200.0), tb("X", USDC, 500.0)], [tb(BOT, USDC, 250.0), tb("X", USDC, 450.0)], 1, 1),
            "cek": tx_ornek([tb(BOT, USDC, 250.0)], [tb(BOT, USDC, 220.0)], 1, 1),
            "takas": tx_ornek([tb(BOT, USDC, 220.0)], [tb(BOT, USDC, 204.0), tb(BOT, "TOK", 9.0)], 1, 1),
            "bizim": tx_ornek([tb(BOT, USDC, 204.0)], [tb(BOT, USDC, 190.0)], 1, 1),
        }

        class R:
            sorulan = []

            async def call(self, yontem, params=None, tries=None):
                if yontem == "getSignaturesForAddress":
                    R.sorulan.append(params[0])
                    return [{"signature": k} for k in ("bizim", "takas", "cek", "yat", "eski")]     # yeniden eskiye
                return None

            async def tx(self, imza, tries=None):
                return txs.get(imza)

        class F(SahteFiyat):
            pass

        class Sahte:
            pass

        m = Sahte()
        m.ayar, m.db, m.rpc, m.fiyat = ayar, db, R(), F()
        m.spot_cuzdan = Cuz()
        m.kasa = Kasa(ayar, db, m.fiyat)
        db.meta_yaz("yatirma_son_imza:usdc", "eski")
        db.ekle("islem", dict(ts=time.time(), tur="tx_alim", gercek=1, imza="bizim", durum="tamam"))
        await Motor.yatirma_tara(m)
        ok(R.sorulan and R.sorulan[0] == ata, "tarama USDC token hesabının imzalarını okur")
        h = db.q("SELECT tur, sol, usd, imza FROM kasa_hareket WHERE taraf='spot' AND mod='gercek' ORDER BY id")
        ok([(x["tur"], round(x["sol"], 6), round(x["usd"], 6), x["imza"]) for x in h] == [("yatirma", 50.0, 50.0, "yat"), ("cekim", -30.0, -30.0, "cek")],
           f"dışarıdan +50 yatırma ve −30 çekim yazıldı; takas ve kendi işlemimiz yazılmadı ({[dict(x) for x in h]})")
        ok(db.meta("yatirma_son_imza:usdc") == "bizim" and db.meta("yatirma_son_imza") is None, "işaretçi USDC anahtarında ilerledi")
        await Motor.yatirma_tara(m)
        ok(db.val("SELECT COUNT(*) FROM kasa_hareket", (), 0) == 2, "ikinci tur aynı hareketleri yeniden yazmaz")


async def gecis_denetimi():
    from etre2.gercek import Gecis
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        class Sahte:
            pass

        m = Sahte()
        m.ayar = Ayar(Path(td) / "s.json")
        m.ayar.ayarla({"spot.birim": "USDC", "genel.gercek_min_usd": 100.0}, "test")
        m.db = DB(Path(td) / "t.db", SEMA)
        m.fiyat = SahteFiyat()
        m.kasa = Kasa(m.ayar, m.db, m.fiyat)
        m.spot_cuzdan = Cuz()

        class KC:
            adres = None

        m.kal_cuzdan = KC()

        class Y:
            usdc, sol = 150.0, 0.2

            async def bakiye(self):
                return Y.sol

            async def kote_bakiye(self):
                return Y.usdc

        m.yurutucu = Y()

        class HL:
            async def durum(self, a):
                return {}

        m.hl = HL()
        g = Gecis(m)
        K = {k["ad"]: k["ok"] for k in (await g._durum({}))["spot"]["kontroller"]}
        ok(K.get("Bakiye ≥ 100 USDC") is True and any(a.startswith("Gaz için") and v for a, v in K.items()), f"USDC bakiye ve gaz denetimi ({K})")
        ok(K.get("1 USDC deneme alım-satımı") is False, "USDC denemesi yapılmadan hazır değil")
        m.db.meta_yaz("spot_deneme", {"ok": True})                       # eski SOL denemesi
        K = {k["ad"]: k["ok"] for k in (await g._durum({}))["spot"]["kontroller"]}
        ok(K.get("1 USDC deneme alım-satımı") is False, "eski SOL denemesi USDC için sayılmaz")
        m.db.meta_yaz("spot_deneme", {"ok": True, "birim": "USDC"})
        K = {k["ad"]: k["ok"] for k in (await g._durum({}))["spot"]["kontroller"]}
        ok(K.get("1 USDC deneme alım-satımı") is True, "USDC denemesi sayılır")
        Y.usdc, Y.sol = 50.0, 0.01
        K = {k["ad"]: k["ok"] for k in (await g._durum({}))["spot"]["kontroller"]}
        ok(K.get("Bakiye ≥ 100 USDC") is False and not any(a.startswith("Gaz için") and v for a, v in K.items()),
           "yetersiz USDC ve gaz: hazır değil")
        ok(not any("henüz yazılmadı" in a for a in K), "eski kilit denetimi kalktı")


def main():
    ayristirma()
    asyncio.run(yurutucu_yonu())
    asyncio.run(masa_gercek())
    asyncio.run(yatirma_taramasi())
    asyncio.run(gecis_denetimi())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
