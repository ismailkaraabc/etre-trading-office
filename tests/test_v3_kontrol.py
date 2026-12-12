"""v3 (14 Kas): kontrol grubu — listemizde OLMAYAN cüzdanların kural büyüklüğündeki alımları lab'da ölçülür.
pumpakis._kontrol_aday (ön süzgeç, saatlik sınır, token başı bekleme) + spot_lab.kontrol_ac (likidite / tazelik süzgeci,
yapay trader, ':kontrol:gec' etiketi, sinyal satırı yazılmaz). Ağ yok."""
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
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir.pumpakis import PumpAkis  # noqa: E402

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
        out = {k: {"fiyat": self.px[k], "likidite": self.lik, "ts": now, "sembol": k} for k in mintler if k in self.px}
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
    def __init__(self, f):
        self.f = f

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        return {"outAmount": str(int(ham / 1e9 * SOL / self.f.px[cikis] * 1e6)), "priceImpactPct": "0.001"}


class Gorev:
    def __init__(self):
        self.isler = []

    def baslat(self, co, ad=None):
        self.isler.append(asyncio.ensure_future(co))


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.gorev = Gorev()
        self.spot_lab = SpotLab(self)
        self.pump_akis = PumpAkis(self)

    def kadro_lab_sonuc(self, *a):
        self.kadro_cagri = getattr(self, "kadro_cagri", 0) + 1


def olay(user, mint, sol, alim=True, ts=None):
    """pump.fun olayı: 6 ondalıklı token, fiyat 0,001 $ -> token adedi = usd / 0,001."""
    return {"tur": "pump", "mint": mint, "lamport": int(sol * 1e9), "token": int(sol * SOL / 0.001 * 1e6), "alim": alim,
            "user": user, "ts": ts or time.time()}


async def bekle(m):
    while m.gorev.isler:
        g = m.gorev.isler.pop(0)
        await g


def golgeler(m):
    return m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='lab' ORDER BY id")


async def senaryo():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        p = m.pump_akis
        for k in "ABCDEFGHIJ":
            m.fiyat.px[k] = 0.001

        # ---- kural büyüklüğünde, listede olmayan cüzdan: kontrol gölgesi açılır
        p._dagit(olay("YABANCI1", "A", 50.0), "imza1")               # 50 SOL × 100 $ = 5000 $
        await bekle(m)
        g = golgeler(m)
        ok(len(g) == 1, f"kontrol gölgesi açıldı ({len(g)})")
        d = json.loads(g[0]["durum_json"])
        ok(d.get("kontrol") == 1 and d.get("kcz") == "YABANCI1" and d.get("ausd") == 5000.0, f"gölge kontrol işaretli, cüzdan ve tutar kayıtlı ({d.get('ausd')})")
        t = m.db.one("SELECT * FROM trader WHERE id=?", (g[0]["trader_id"],))
        ok(t["kimlik"] == "kontrol-grubu" and t["durum"] == "cikarildi" and t["cuzdan"] is None, "yapay trader: çıkarılmış durumda, cüzdansız")
        ok(m.kayit.cuzdanla("YABANCI1") is None, "yabancı cüzdan izleme listesine EKLENMEDİ")
        ok(m.db.val("SELECT COUNT(*) FROM sinyal", (), 0) == 0 and g[0]["sinyal_id"] is None, "sinyal satırı yazılmadı (masa sayımları etkilenmez)")
        ok(abs(g[0]["trader_fiyat"] - 0.001) < 1e-9, "alıcının fiyatı olaydan hesaplandı")
        ok(p.say.get("kontrol") == 1, "sayaç")

        # ---- küçük alım, satış, bot: açılmaz
        p._dagit(olay("YABANCI2", "B", 5.0), "i2")                    # 500 $
        p._dagit(olay("YABANCI3", "B", 50.0, alim=False), "i3")       # satış
        p._aday["BOT"] = {"ilk": time.time(), "n": 999, "alim": 1, "satis": 0, "mint": set(), "sol": 0.0, "bot": True}
        p._dagit(olay("BOT", "B", 50.0), "i4")
        await bekle(m)
        ok(len(golgeler(m)) == 1, "küçük alım / satış / bot cüzdan kontrol gölgesi açmaz")

        # ---- aynı token: bekleme süresi içinde ikinci gölge yok (saatlik yer geri bırakılır)
        once = len(p._kontrol_ts)
        p._dagit(olay("YABANCI4", "A", 60.0), "i5")
        await bekle(m)
        ok(len(golgeler(m)) == 1 and len(p._kontrol_ts) == once, "aynı tokende ikinci kontrol gölgesi yok, yer geri bırakıldı")

        # ---- sığ havuz ve geç olay: açılmaz
        m.fiyat.lik = 10000.0
        p._dagit(olay("YABANCI5", "C", 50.0), "i6")
        await bekle(m)
        m.fiyat.lik = 50000.0
        p._dagit(olay("YABANCI6", "D", 50.0, ts=time.time() - 60), "i7")
        await bekle(m)
        ok(len(golgeler(m)) == 1 and len(p._kontrol_ts) == once, "likidite eşiğin altı ve geç olay: gölge yok")

        # ---- izlenen cüzdan kontrol grubuna girmez (kendi yolundan işlenir)
        m.kayit.ekle("spot", "IZLENEN", "tr", "IZLENEN", "test", durum="izleniyor", takip="zincir")
        n0 = p.say.get("kontrol", 0)
        p._kontrol_aday(olay("YABANCI7", "E", 50.0))
        await bekle(m)
        ok(p.say.get("kontrol", 0) == n0 + 1, "yabancı cüzdanın ikinci tokeni: yeni kontrol gölgesi")
        kontrol_n = len([g for g in golgeler(m) if json.loads(g["durum_json"]).get("kontrol")])
        ok(kontrol_n == 2, f"iki kontrol gölgesi ({kontrol_n})")

        # ---- saatlik sınır
        m.ayar.ayarla({"pump_akis.kontrol_saatlik": 3}, "test")
        for i, k in enumerate("FGHIJ"):
            p._kontrol_aday(olay(f"Y{i}", k, 50.0))
        await bekle(m)
        kontrol_n = len([g for g in golgeler(m) if json.loads(g["durum_json"]).get("kontrol")])
        ok(kontrol_n == 3 and p.say.get("kontrol_sinir", 0) >= 4, f"saatte en çok 3 kontrol gölgesi ({kontrol_n}, sınır {p.say.get('kontrol_sinir')})")

        # ---- kapatılabilir
        m.ayar.ayarla({"pump_akis.kontrol": False, "pump_akis.kontrol_saatlik": 99}, "test")
        m.fiyat.px["K"] = 0.001
        p._kontrol_aday(olay("Y9", "K", 50.0))
        await bekle(m)
        ok(len([g for g in golgeler(m) if json.loads(g["durum_json"]).get("kontrol")]) == 3, "pump_akis.kontrol kapalı: gölge yok")

        # ---- sonuç etiketi: ':kontrol:gec' (puan / oda / kadro dışı), dipq açılmaz
        m.fiyat.px["A"] = 0.0005                                       # −%50: stop
        await m.spot_lab.izle()
        await m.spot_lab.izle()
        await bekle(m)
        pid = golgeler(m)[0]["id"]
        kollar = [r["kol"] for r in m.db.q("SELECT kol FROM lab_sonuc WHERE pozisyon_id=?", (pid,))]
        ok(kollar and all(k.endswith(":kontrol:gec") for k in kollar), f"bütün kollar ':kontrol:gec' ({kollar[:3]})")
        ok("ana:kontrol:gec" in kollar and not any(k.startswith("dipq") for k in kollar), "ana kolu etiketli; dipq kontrol gölgesinde açılmaz")
        ok(getattr(m, "kadro_cagri", 0) == 0, "kadro / puan kontrol gölgesinden haberdar edilmez")
        ok(m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE kol='ana'", (), 0) == 0, "temiz 'ana' koluna kontrol sonucu karışmadı")


def main():
    asyncio.run(senaryo())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
