"""v3 (14 Kas): spot kasanın USDC hesap birimi, kanıta bağlı boyutlama (etre2/risk.py), kaldıraç kapanış kilidi,
sinyal sırası (önce ana masa, sonra lab). Ağ yok; sahte fiyat / Jupiter."""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import muhasebe as MH  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.risk import Risk, kanit  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import USDC, WSOL  # noqa: E402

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
        self.px, self.bilgi, self.sol = {}, {}, 100.0

    async def sol_usd(self):
        return self.sol

    def sol_usd_hizli(self):
        return self.sol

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
    """Karşı para SOL (9 ondalık) ya da USDC (6 ondalık); token 6 ondalık. Hangi mint'le çağrıldığını kaydeder."""

    def __init__(self, f):
        self.f, self.cagri = f, []

    def _kote(self, mint):
        return (1e9, self.f.sol) if mint == WSOL else (1e6, 1.0)

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        self.cagri.append((giris, cikis))
        if giris in (WSOL, USDC):
            ond, fiyat = self._kote(giris)
            return {"outAmount": str(int(ham / ond * fiyat / self.f.px[cikis] * 1e6)), "priceImpactPct": "0.001"}
        ond, fiyat = self._kote(cikis)
        return {"outAmount": str(int(ham / 1e6 * self.f.px[giris] / fiyat * ond)), "priceImpactPct": "0.001"}


class M:
    def __init__(self, td, ayarlar=None):
        self.ayar = Ayar(Path(td) / "s.json")
        if ayarlar:
            self.ayar.ayarla(ayarlar, "test")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.dolum.kal.d["alim_basarisiz"] = 0.0
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.risk = Risk(self)
        self.spot_masa = SpotMasa(self)

    def kadro_sonuc(self, taraf, *a):
        self.risk.gecersiz(taraf)


def sinyal(m, t, mint, uid, usd, yon="buy", oran=None):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon=yon, varlik=mint, sembol=mint,
             usd=usd, fiyat_usd=m.fiyat.px[mint], oran=oran, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


def poz(m, mint):
    return m.db.one("SELECT * FROM pozisyon WHERE varlik=? AND defter='ana' ORDER BY id DESC LIMIT 1", (mint,))


USDC_AYAR = {"spot.birim": "USDC", "genel.baslangic_usd": 200.0, "spot.kopya_kaynak": "havuz", "spot.kasa_pct": 8.0,
             "spot.maks_gidis_donus_pct": 0.0}


async def usdc_masa():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td, USDC_AYAR)
        m.kasa.baslat("spot")
        o = m.kasa.ozet("spot")
        ok(o["birim"] == "USDC" and abs(o["toplam"] - 200) < 1e-9 and abs(o["toplam_usd"] - 200) < 1e-9,
           f"USDC kasa 200 $ ile başlar ({o['toplam']}, {o['toplam_usd']})")
        ok(o["sol_usd"] == 1.0 and o["sol_fiyat"] == 100.0, "ozet: hesap birimi fiyatı 1,0; SOL fiyatı ayrı")
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        m.fiyat.px["A"] = 0.001
        s = sinyal(m, t, "A", "a1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        p = poz(m, "A")
        ok(p and p["durum"] == "acik" and p["birim"] == "USDC", "USDC pozisyonu açıldı")
        ok(abs(p["maliyet"] - 16.0) < 1e-6, f"tutar kasanın %8'i = 16 USDC ({p['maliyet']})")
        ok(p["sol_usd_acilis"] == 1.0, "açılışta hesap birimi fiyatı 1,0")
        ok(m.jup.cagri[0] == (USDC, "A"), f"alım teklifi USDC ile ({m.jup.cagri[0]})")
        ok(abs(p["giris_fiyat"] / 0.001 - 1) < 0.08, f"giriş fiyatı $ ({p['giris_fiyat']})")
        # ücret ve kira SOL olarak ölçülür, USDC'ye çevrilir: kira 0,00204 SOL × 100 $ ≈ 0,204 $
        ok(0.19 < p["kira"] < 0.22, f"kira USDC cinsinden ({p['kira']})")
        ok(0.001 < p["ucret"] < 0.05, f"ağ ücreti USDC cinsinden ({p['ucret']})")
        o = m.kasa.ozet("spot")
        ok(abs(o["nakit"] - (200 - 16 - p["ucret"] - p["kira"])) < 1e-6, f"nakit = 200 − tutar − ücret − kira ({o['nakit']})")

        # SOL fiyatı düşer: USDC kasası ve pozisyon katsayısı etkilenmez
        await m.spot_masa.izle()                             # son fiyat güncel okumaya otursun
        once = m.kasa.ozet("spot")["toplam_usd"]
        m.fiyat.sol = 50.0
        await m.spot_masa.izle()
        p = poz(m, "A")
        ok(p["durum"] == "acik" and abs(p["son_x"] - p["son_fiyat"] / p["giris_fiyat"]) < 1e-9, f"SOL −%50: x token fiyatından ({p['son_x']})")
        ok(abs(m.kasa.ozet("spot")["toplam_usd"] - once) < 1e-6, "SOL −%50: USDC kasa değeri değişmedi")
        m.fiyat.sol = 100.0

        # stop: fiyat −%40 -> USDC'ye satılır
        m.fiyat.px["A"] = 0.0006
        await m.spot_masa.izle()
        p = poz(m, "A")
        ok(p["durum"] == "kapali" and p["cikis_neden"] == "stop", f"stop çalıştı ({p['durum']}, {p['cikis_neden']})")
        ok(any(c == ("A", USDC) for c in m.jup.cagri), "satış teklifi USDC'ye")
        ok(-7.5 < p["pnl"] < -5.5 and abs(p["sonuc_pct"] - p["pnl"] / 16.0) < 1e-9, f"K/Z USDC ({p['pnl']})")
        ok(p["sol_usd_kapanis"] == 1.0, "kapanışta hesap birimi fiyatı 1,0")
        o = m.kasa.ozet("spot")
        ok(abs(o["toplam_usd"] - (200 + p["pnl"])) < 1e-6 and o["acik_n"] == 0, f"kasa = 200 + K/Z ({o['toplam_usd']})")
        h = MH.spot_islem(m, p, 77.0)                        # yanlış 'su' verilse de USDC pozisyonu dolardır
        ok(abs(h["kz_usd"] - p["pnl"]) < 1e-9 and abs(h["yatirilan_usd"] - 16.0) < 1e-9 and h["birim"] == "USDC",
           "muhasebe: USDC işleminde $ = hesap birimi")
        ay = MH.kasa_ayrimi(m, "spot")
        ok(abs(ay["sol_etkisi_usd"]) < 1e-6 and abs(ay["islem_kari_usd"] - p["pnl"]) < 1e-6, "kasa ayrımı: SOL etkisi 0")

        # kısmi ayna satış + toz eşiği (0,002 SOL × 100 $ = 0,2 USDC)
        m.spot_masa.cikis_ts.clear()
        m.fiyat.px["B"] = 0.002
        await m.spot_masa.sinyal(sinyal(m, t, "B", "b1", 4000.0), t, True)
        p0 = poz(m, "B")
        await m.spot_masa.sinyal(sinyal(m, t, "B", "b-toz", 1.0, yon="sell", oran=0.005), t, False)
        ok(abs(poz(m, "B")["kalan"] - p0["kalan"]) < 1e-9, "toz kısmi ayna satışı (0,08 USDC) atlandı")
        await m.spot_masa.sinyal(sinyal(m, t, "B", "b-yari", 50.0, yon="sell", oran=0.5), t, False)
        p = poz(m, "B")
        ok(abs(p["kalan"] - p0["kalan"] * 0.5) < p0["kalan"] * 1e-6 and 7.0 < p["gelen"] < 8.1, f"yarım ayna satış USDC geldi ({p['gelen']})")


async def sol_modu_degismedi():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td, {"spot.kopya_kaynak": "havuz", "spot.kasa_pct": 8.0, "spot.maks_gidis_donus_pct": 0.0})
        m.kasa.baslat("spot")
        o = m.kasa.ozet("spot")
        ok(o["birim"] == "SOL" and abs(o["toplam"] - 2.0) < 1e-9 and abs(o["toplam_usd"] - 200) < 1e-9, "varsayılan: SOL kasa 2 SOL")
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        m.fiyat.px["A"] = 0.001
        await m.spot_masa.sinyal(sinyal(m, t, "A", "a1", 5000.0), t, True)
        p = poz(m, "A")
        ok(p["birim"] == "SOL" and abs(p["maliyet"] - 0.16) < 1e-9 and m.jup.cagri[0] == (WSOL, "A"), "SOL modunda alım SOL ile")
        ok(abs(p["kira"] - 0.00203928) < 1e-9, "SOL modunda kira SOL")


def risk_saf():
    k = kanit([], [])
    ok(k["duzey"] == "pilot" and k["n"] == 0, "işlem yok: pilot")
    k = kanit([0.05] * 10, [1.0] * 10)
    ok(k["duzey"] == "pilot", "n < 30: pilot (sonuç iyi olsa da)")
    kotu = [-0.05, -0.08, -0.03, -0.06, -0.04] * 8
    k = kanit(kotu, [x * 10 for x in kotu])
    ok(k["duzey"] == "zayif" and k["ga"][1] < 0, f"anlamlı zarar: zayıf ({k['ga']})")
    # ortalama artı ama tek büyük kazanana bağlı: en iyi 3 hariç eksi -> pilot
    tek = [-0.02] * 39 + [3.0]
    k = kanit(tek, [x * 10 for x in tek])
    ok(k["duzey"] == "pilot" and k["en_iyi3_haric"] < 0, "tek kazanana bağlı kâr kanıt sayılmaz")
    iyi = ([0.06, -0.02, 0.04, 0.03, -0.01, 0.05] * 6)[:35]
    k = kanit(iyi, [x * 10 for x in iyi])
    ok(k["duzey"] == "aday", f"n 35, ortalama artı, yaygın: aday ({k['duzey']})")
    iyi = [0.06, -0.02, 0.04, 0.03, -0.01, 0.05] * 12
    k = kanit(iyi, [x * 10 for x in iyi])
    ok(k["duzey"] == "kanit" and k["ga"][0] > 0, f"n 72, GA altı > 0: kanıtlı ({k['duzey']}, {k['ga']})")
    ok(kanit(iyi, [x * 10 for x in iyi])["ga"] == k["ga"], "bootstrap tekrarlanabilir (sabit tohum)")


async def risk_masa():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td, {**USDC_AYAR, "risk.aktif": True})
        m.kasa.baslat("spot")
        m.db.meta_yaz("kasa_donem_ts:spot", time.time() - 3600)
        ok(m.risk.carpan("spot") == 0.5, "kanıt yok: pilot çarpanı 0,5")
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        m.fiyat.px["A"] = 0.001
        await m.spot_masa.sinyal(sinyal(m, t, "A", "a1", 5000.0), t, True)
        p = poz(m, "A")
        ok(abs(p["maliyet"] - 8.0) < 1e-6, f"pilot: tutar kasanın %4'ü = 8 USDC ({p['maliyet']})")
        # 36 kapanmış kârlı ve yaygın işlem -> aday (0,75)
        now = time.time()
        for i in range(36):
            r = (0.06, -0.02, 0.04, 0.03, -0.01, 0.05)[i % 6]
            m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=t["id"], varlik=f"X{i}", durum="kapali",
                                       acilis_ts=now - 1000 + i, kapanis_ts=now - 500 + i, maliyet=10.0, gelen=10 * (1 + r),
                                       pnl=10 * r, sonuc_pct=r, gercek=0, birim="USDC", cikis_neden="trader_satti"))
        m.risk.gecersiz("spot")
        k = m.risk.karne("spot")
        ok(k["duzey"] == "aday" and abs(m.risk.carpan("spot") - 0.75) < 1e-9, f"36 yaygın kârlı işlem: aday 0,75 ({k['duzey']})")
        # elle açılan (trader_id 0) ve dönem öncesi işlemler sayılmaz
        m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=0, varlik="E", durum="kapali", acilis_ts=now - 10,
                                   kapanis_ts=now, maliyet=10.0, pnl=-9.0, sonuc_pct=-0.9, gercek=0, cikis_neden="elle"))
        m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=t["id"], varlik="ESKI", durum="kapali",
                                   acilis_ts=now - 99999, kapanis_ts=now - 99000, maliyet=10.0, pnl=-9.0, sonuc_pct=-0.9, gercek=0))
        m.risk.gecersiz()
        ok(m.risk.karne("spot")["n"] == 36, "elle açılan ve dönem öncesi işlemler karneye girmez")
        # düşüş: kasa zirveden %10+ gerideyse çarpan yarıya iner
        m.db.x("INSERT INTO kasa_seri(ts,taraf,mod,deger,deger_usd,nakit,acik,sol_usd) VALUES (?,?,?,?,?,?,?,?)",
               (now, "spot", "sim", 260.0, 260.0, 260.0, 0.0, 1.0))
        m.risk.gecersiz()
        k = m.risk.karne("spot")
        ok(k.get("dusus_etkin") and abs(k["carpan"] - 0.375) < 1e-9, f"zirveden −%10+: çarpan 0,75 × 0,5 ({k['carpan']})")
        ok(len(m.risk.ozet_satirlari()) == 2 and "Spot" in m.risk.ozet_satirlari()[0], "özet satırları")
        m.ayar.ayarla({"risk.aktif": False}, "test")
        ok(m.risk.carpan("spot") == 1.0 and m.risk.ozet_satirlari() == [], "risk kapalı: çarpan 1,0")


def kaynak_denetimi():
    mo = (KOK / "etre2" / "motor.py").read_text(encoding="utf-8")
    # 23 Kas: alımda lab masayla eşzamanlı görev olarak başlar (masa lab'ı BEKLEMEZ); satışta / masa yoksa lab masadan sonra
    i, j = mo.index("await self.spot_masa.sinyal(s, t, ilk)"), mo.index("if lab_gorev is None:")
    ok(i < j and 'self.gorev.baslat(_lab(), "spot_lab_sinyal")' in mo, "spot: masa lab'ı beklemez (alımda eşzamanlı, yoksa masadan sonra)")
    i, j = mo.index("await self.kal_masa.olay(dict(e), t, sid)"), mo.index("await self.kal_lab.olay(e, t, sid)")
    ok(i < j, "kaldıraç: önce ana masa, sonra lab")
    km = (KOK / "etre2" / "kaldirac" / "masa.py").read_text(encoding="utf-8")
    ok("async with k:\n            return await self._kapat_ic(p, oran, neden, likide_px)".replace("\n", "\r\n") in km
       or "async with k:\n            return await self._kapat_ic(p, oran, neden, likide_px)" in km, "kaldıraç kapanışı pozisyon başı kilitli")
    g = (KOK / "etre2" / "gercek.py").read_text(encoding="utf-8")
    ok('d.get("birim") == "USDC"' in g and "henüz yazılmadı" not in g, "USDC'de gerçeğe geçiş USDC denemesi ister (kilit kalktı)")


async def kapat_kilidi():
    """Aynı pozisyona eşzamanlı iki tam kapanış: yalnız biri defteri işler."""
    from etre2.kaldirac.masa import KaldiracMasa

    class HL:
        async def mid(self, coin):
            await asyncio.sleep(0.01)            # emir / fiyat beklemesi: ikinci çağrı araya girer
            return 110.0

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.hl = HL()
        m.kasa.baslat("kaldirac")
        km = KaldiracMasa(m)
        pid = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=1, varlik="XYZ", sembol="XYZ", yon="long",
                                         durum="acik", acilis_ts=time.time() - 60, giris_fiyat=100.0, miktar=1.0, kalan=1.0,
                                         maliyet=50.0, kaldirac=2.0, son_fiyat=100.0, gercek=0, birim="USD"))
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pid,))
        await asyncio.gather(km._kapat(p, 1.0, "trader_kapatti"), km._kapat(p, 1.0, "maks_sure"))
        n = m.db.val("SELECT COUNT(*) FROM islem WHERE pozisyon_id=? AND tur='kapanis'", (pid,), 0)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pid,))
        ok(n == 1 and q["durum"] == "kapali", f"eşzamanlı iki kapanış: tek defter kaydı ({n})")
        ok(9.0 < q["pnl"] < 10.1, f"K/Z bir kez yazıldı ({q['pnl']})")


def main():
    asyncio.run(usdc_masa())
    asyncio.run(sol_modu_degismedi())
    risk_saf()
    asyncio.run(risk_masa())
    kaynak_denetimi()
    asyncio.run(kapat_kilidi())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
