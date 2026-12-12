"""v3 (14 Kas): 'dipq' lab kolu — dip3'ün gerçek teklifli ikizi. Kural büyüklüğündeki gölgede 5 dk içinde %3 geri çekilme
canlı turda görülünce Jupiter teklifi alınır; kol teklif fiyatından başlar. Küçük alım / sığ havuz / teklif yok / trader önce
sattı durumlarında açılmaz ve neden yazılır. Ağ yok."""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot import lab as LAB  # noqa: E402
from etre2.spot.lab import SpotLab, _kx, dip_karar  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import WSOL  # noqa: E402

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
        self.px, self.bilgi, self.lik = {}, {}, 50000.0

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def dex(self, mintler):
        now = time.time()
        out = {k: {"fiyat": self.px[k], "likidite": self.lik, "ts": now} for k in mintler if k in self.px}
        self.bilgi.update(out)
        return out

    def bilgi_kaydet(self, mint):
        pass

    def ozellik(self, mint, saat=12.0, simdi=None):
        return {}

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    def mumlar(self, *a):
        return []


class SahteJup:
    """Teklif fiyatı = okunan fiyat × (1 + prim): dipte satın alınabilir fiyat okumadan pahalı olabilir."""

    def __init__(self, f):
        self.f, self.prim, self.hata, self.n = f, 0.0, None, 0

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        self.n += 1
        if self.hata:
            raise self.hata
        assert giris == WSOL
        fiyat = self.f.px[cikis] * (1 + self.prim)
        return {"outAmount": str(int(ham / 1e9 * SOL / fiyat * 1e6)), "priceImpactPct": "0.001"}


class Gorev:
    def __init__(self):
        self.isler = []

    def baslat(self, co, ad=None):
        self.isler.append(asyncio.ensure_future(co))


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.ayar.ayarla({"lab_spot.kopya_acik": False}, "test")        # yalnız dipq'nun teklif istekleri sayılsın
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.gorev = Gorev()
        self.spot_lab = SpotLab(self)

    def kadro_lab_sonuc(self, *a):
        pass


async def ac(m, t, mint, usd, fiyat=0.001):
    m.fiyat.px[mint] = fiyat
    now = time.time()
    s = dict(uid=f"u{mint}", taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon="buy", varlik=mint, sembol=mint,
             usd=usd, fiyat_usd=fiyat, oran=None, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    await m.spot_lab.sinyal(s, t, True)
    return m.db.one("SELECT * FROM pozisyon WHERE varlik=? AND defter='lab'", (mint,))


def dj(m, mint):
    return json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE varlik=? AND defter='lab'", (mint,))["durum_json"])


async def bekle(m):
    for g in m.gorev.isler:
        await g
    m.gorev.isler.clear()


async def senaryo():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")

        # ---- kural büyüklüğü + dip: teklif alınır, kol teklif fiyatından başlar
        p = await ac(m, t, "A", 5000.0)
        ok(p and dj(m, "A").get("ausd") == 5000.0 and "dipq" not in dj(m, "A")["kollar"], "gölge açıldı, alım tutarı kayıtlı, dipq henüz yok")
        m.fiyat.px["A"] = 0.00095                      # −%5 geri çekilme
        m.jup.prim = 0.02                              # satın alınabilir fiyat okumadan %2 pahalı
        await m.spot_lab.izle()
        d = dj(m, "A")
        ok("dip3" in d["kollar"] and abs(d["dx"] - 0.95) < 1e-6, "dip3 açıldı (okunan fiyattan)")
        ok(len(m.gorev.isler) == 1 and "dipq" not in d["kollar"], "dipq teklifi istendi, kol henüz açılmadı")
        await bekle(m)
        ok(m.jup.n == 1, "tek Jupiter isteği")
        await m.spot_lab.izle()
        d = dj(m, "A")
        ok("dipq" in d["kollar"] and d.get("dqn") is None, f"dipq kolu açıldı ({d.get('dqn')})")
        bizim = 0.00095 * 1.02
        ok(abs(d["dqx"] - 0.001 / bizim) < 1e-6, f"dqx = lab giriş / teklif fiyatı ({d['dqx']})")
        ok(abs(d["dqf"] - 0.02) < 1e-4, f"dqf: teklif dip okumasından %2 pahalı ({d['dqf']})")
        ok(abs(_kx(d, "dipq", bizim / 0.001) - 1.0) < 1e-9, "teklif fiyatında dipq x = 1")
        ok(_kx(d, "dipq", 0.95) < _kx(d, "dip3", 0.95), "dipq girişi dip3'ten pahalı: aynı fiyatta x daha düşük")
        await m.spot_lab.izle()
        ok(m.jup.n == 1 and not m.gorev.isler, "ikinci tur yeniden teklif istemez")

        # ---- çıkış: fiyat ikiye katlanır -> iki kol da yazılır, dipq sonucu dip3'ten düşük
        m.fiyat.px["A"] = 0.0004                       # stop (her kol kendi girişine göre)
        await m.spot_lab.izle()
        await m.spot_lab.izle()                        # tek okuma teyidi
        r = {x["kol"]: x["sonuc"] for x in m.db.q("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id=?", (p["id"],))}
        ok("dipq" in r and "dip3" in r and r["dipq"] < r["dip3"] + 0.02, f"dipq ve dip3 sonuçları yazıldı ({r.get('dipq')}, {r.get('dip3')})")
        maliyet_k, maliyet = m.dolum.lab_maliyet_kopya(50000.0), m.dolum.lab_maliyet(50000.0)
        ok(maliyet_k < maliyet, "dipq tek yön maliyet kullanır (giriş teklifin içinde)")

        # ---- küçük alım: dip3 açılır, dipq için teklif istenmez
        await ac(m, t, "B", 500.0)
        m.fiyat.px["B"] = 0.0009
        await m.spot_lab.izle()
        d = dj(m, "B")
        ok("dip3" in d["kollar"] and not m.gorev.isler and "dqn" not in d, "küçük alımda dipq yok (istek bütçesi)")

        # ---- sığ havuz
        m.fiyat.lik = 10000.0
        await ac(m, t, "C", 5000.0)
        m.fiyat.px["C"] = 0.0009
        await m.spot_lab.izle()
        ok("dip3" in dj(m, "C")["kollar"] and not m.gorev.isler, "likidite eşiğin altında: dipq yok")
        m.fiyat.lik = 50000.0

        # ---- teklif alınamadı
        await ac(m, t, "D", 5000.0)
        m.fiyat.px["D"] = 0.0009
        m.jup.hata = RuntimeError("istek sınırı")
        await m.spot_lab.izle()
        await bekle(m)
        m.jup.hata = None
        await m.spot_lab.izle()
        d = dj(m, "D")
        ok(d.get("dqn") == "teklif_yok" and "dipq" not in d["kollar"], f"teklif yok: kol açılmaz, neden yazılır ({d.get('dqn')})")

        # ---- trader teklif GELMEDEN (kısmi) sattı: masa da kaçırırdı -> ölçülmez
        await ac(m, t, "E", 5000.0)
        m.fiyat.px["E"] = 0.0009
        await m.spot_lab.izle()
        sat = dict(uid="e-sat", taraf="spot", trader_id=t["id"], ts=time.time(), alinan_ts=time.time(), yon="sell", varlik="E",
                   sembol="E", usd=100.0, fiyat_usd=0.0009, oran=0.5, kaynak="zincir-ws")
        sat["id"] = m.db.ekle("sinyal", sat)
        await m.spot_lab.sinyal(sat, t, False)          # teklif isteği sürerken satış geldi
        await bekle(m)
        await m.spot_lab.izle()
        d = dj(m, "E")
        ok(d.get("dqn") == "satis_once" and "dipq" not in d["kollar"], f"trader önce sattı: ölçülmez ({d.get('dqn')})")

        # ---- teklif satıştan ÖNCE geldiyse kol açılır ve o satışı görür (kopya koluyla aynı kural)
        p = await ac(m, t, "H", 5000.0)
        m.fiyat.px["H"] = 0.0009
        await m.spot_lab.izle()
        await bekle(m)
        sat = dict(uid="h-sat", taraf="spot", trader_id=t["id"], ts=time.time(), alinan_ts=time.time(), yon="sell", varlik="H",
                   sembol="H", usd=100.0, fiyat_usd=0.0009, oran=1.0, kaynak="zincir-ws")
        sat["id"] = m.db.ekle("sinyal", sat)
        await m.spot_lab.sinyal(sat, t, False)
        r = m.db.one("SELECT neden FROM lab_sonuc WHERE pozisyon_id=? AND kol='dipq'", (p["id"],))
        ok(r and r["neden"] == "trader_satti", f"teklif önce geldi: dipq trader satışıyla kapandı ({r})")

        # ---- geri çekilme yok: ne dip3 ne dipq; 'girmedi' yazılır (kaçan koşucu sayımı için)
        p = await ac(m, t, "F", 5000.0)
        m.db.x("UPDATE pozisyon SET acilis_ts=? WHERE id=?", (time.time() - 400, p["id"]))
        m.fiyat.px["F"] = 0.0012
        await m.spot_lab.izle()
        d = dj(m, "F")
        ok(d.get("dipn") == "girmedi" and "dipq" not in d["kollar"] and "dqn" not in d and not m.gorev.isler, "geri çekilme yok: girmedi")

        # ---- 5 Ara: dipq'nun kendi eşiği — küçük alımda da gerçek teklif istenir (eşik −1 iken kural eşiği geçerli, yukarıda sınandı)
        m.ayar.ayarla({"lab_spot.dipq_min_usd": 100.0, "lab_spot.dipq_min_lik": 0.0}, "test")
        await ac(m, t, "K", 500.0)
        m.fiyat.px["K"] = 0.0009
        await m.spot_lab.izle()
        await bekle(m)
        await m.spot_lab.izle()
        ok("dipq" in dj(m, "K")["kollar"], f"kendi eşiğiyle küçük alımda dipq açıldı ({dj(m, 'K').get('dqn')})")
        await ac(m, t, "K2", 50.0)
        m.fiyat.px["K2"] = 0.0009
        await m.spot_lab.izle()
        ok("dqn" not in dj(m, "K2") and "dipq" not in dj(m, "K2")["kollar"], "kendi eşiğinin altı: istek yok")
        m.ayar.ayarla({"lab_spot.dipq_min_usd": -1.0, "lab_spot.dipq_min_lik": -1.0}, "test")

        # ---- kapatılabilir
        m.ayar.ayarla({"lab_spot.dipq_acik": False}, "test")
        await ac(m, t, "G", 5000.0)
        m.fiyat.px["G"] = 0.0009
        await m.spot_lab.izle()
        ok("dip3" in dj(m, "G")["kollar"] and not m.gorev.isler, "dipq_acik kapalı: istek yok")


def saf():
    ok("dipq" in LAB.SONRADAN and "dipq" in KR.spot_kollar(KR.SpotKural()), "dipq kolu tanımlı ve sonradan eklenir")
    d = {"kollar": {"ana": {}}, "satis_n": 0}
    ok(dip_karar(d, 0.99, 10) is False and dip_karar(d, 0.96, 20) is True and dip_karar(d, 0.90, 30) is False,
       "dip_karar tetiklendiği çağrıda True döner (bir kez)")
    d = {"kollar": {"ana": {}}, "satis_n": 1}
    ok(dip_karar(d, 0.9, 10) is False and d.get("dipn") == "satis_once", "satıştan sonra dip tetiklenmez")
    ok(_kx({"dqx": 1.05}, "dipq", 1.0) == 1.05 and _kx({}, "dipq", 1.2) == 1.2, "dipq x çevirimi")


def main():
    saf()
    asyncio.run(senaryo())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
