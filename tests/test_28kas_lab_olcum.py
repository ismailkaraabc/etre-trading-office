"""28 Kas: gölge ölçüm katmanındaki sapmaların düzeltmeleri (bağımsız denetim bulguları). Ağ yok.

1. Spot lab yukarı fiyat sıçramasını tek okumayla işlemez (üst sınır 2,0 -> 1,25); kural büyüklüğündeki gölgede masa gibi
   SATIŞ TEKLİFİYLE teyit eder: teklif okumayı yalanlarsa tur teklif fiyatıyla işlenir.
2. 'kopya' kolu için teklif alınamazsa sessizce düşmez: kural büyüklüğünde normal öncelikle yeniden denenir, yine yoksa
   gölgeye kn='teklif_yok' + neden yazılır.
3. Lab turunda tek bozuk satır bütün turu durdurmaz (spot ve kaldıraç); birleşen teklif kaydı satır yazılmadan silinmez.
4. Kaldıraç lab maliyeti masa / sim ile aynı makas tabanını kullanır; trader kapanışında satır fiyat beklemesinden sonra okunur.
5. Bekçi kural karnesi hâlâ açık kolları anlık değerle sayar (sağ sansür).
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import bekci  # noqa: E402
from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import ALT_MAKAS_BPS, Dolum  # noqa: E402
from etre2.spot import lab as LAB  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402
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
    """Alım teklifi okunan fiyattan; SATIŞ teklifi `satis` sözlüğündeki (yoksa okunan) fiyattan. `hata_dusuk`: düşük öncelikli
    istek atılır (sıra dolu), normal öncelikli geçer."""

    def __init__(self, f):
        self.f, self.satis, self.hata, self.hata_dusuk = f, {}, None, None
        self.alim, self.sat, self.oncelik = 0, 0, []

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        self.oncelik.append(dusuk)
        if self.hata:
            raise self.hata
        if dusuk and self.hata_dusuk:
            raise self.hata_dusuk
        if giris == WSOL:
            self.alim += 1
            return {"outAmount": str(int(ham / 1e9 * SOL / self.f.px[cikis] * 1e6)), "priceImpactPct": "0.001"}
        self.sat += 1
        fiyat = self.satis.get(giris, self.f.px[giris])
        return {"outAmount": str(int(ham / 1e6 * fiyat / SOL * 1e9)), "priceImpactPct": "0.001"}


class Gorev:
    def __init__(self):
        self.isler = []

    def baslat(self, co, ad=None):
        self.isler.append(asyncio.ensure_future(co))


class M:
    def __init__(self, td, ad="t"):
        self.ayar = Ayar(Path(td) / f"{ad}.json")
        self.ayar.ayarla({"lab_spot.dipq_acik": False}, "test")
        self.db = DB(Path(td) / f"{ad}.db", SEMA)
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


def poz(m, mint):
    p = m.db.one("SELECT * FROM pozisyon WHERE varlik=? AND defter='lab'", (mint,))
    return p, json.loads(p["durum_json"])


async def bekle(m):
    for g in m.gorev.isler:
        await g
    m.gorev.isler.clear()


async def spot():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        lab = m.spot_lab
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        ok(LAB.TEK_OKUMA_UST == 1.25 and LAB.TEK_OKUMA_ALT == 0.75, "üst tek okuma sınırı 1,25")

        # ---- 1a0. 6 Ara: satis_teyit_genis açıkken gerçek teklifli kolu açık küçük gölgede de teyit gerekir; kapalıyken yalnız kural boyu
        ok(lab._teyit_gerek({"ausd": 500.0, "lik": 1000.0, "kollar": {"kopya": {"b": 0}}}) is False, "geniş teyit kapalı: küçük gölgede teyit yok")
        m.ayar.ayarla({"lab_spot.satis_teyit_genis": True}, "test")
        ok(lab._teyit_gerek({"ausd": 500.0, "lik": 1000.0, "kollar": {"kopya": {"b": 0}}}) is True, "geniş teyit açık: kopya kolu açık küçük gölgede teyit")
        ok(lab._teyit_gerek({"ausd": 500.0, "lik": 1000.0, "kollar": {"kopya": {"b": 1}, "ana": {}}}) is False, "teklifli kolu kapanmış gölgede teyit yok")
        ok(lab._teyit_gerek({"ausd": 500.0, "lik": 1000.0, "kollar": {"dipq": {}}}) is True, "dipq kolu açık gölgede teyit")
        m.ayar.ayarla({"lab_spot.satis_teyit_genis": False}, "test")

        # ---- 1a. küçük alım (teklif bütçesi yok): x1,4 sıçrama ilk turda işlenmez, ikinci turda hâlâ oradaysa işlenir
        await ac(m, t, "K", 500.0)
        await bekle(m)
        await lab.izle()
        m.fiyat.px["K"] = 0.0014
        await lab.izle()
        p, d = poz(m, "K")
        ok(d.get("sup") == 1 and abs((p["son_x"] or 1.0) - 1.0) < 1e-9 and m.jup.sat == 0,
           f"küçük gölge: x1,4 tek okumayla işlenmedi, satış teklifi istenmedi (sup {d.get('sup')}, son_x {p['son_x']})")
        m.fiyat.px["K"] = 0.001                        # sıçrama geri döndü: hiçbir kol zirve görmez
        await lab.izle()
        p, d = poz(m, "K")
        ok("sup" not in d and all(k["z"] <= 1.0001 for k in d["kollar"].values()), "geri dönen sıçrama kollara hiç yansımadı")
        m.fiyat.px["K"] = 0.0014
        await lab.izle()
        await lab.izle()
        p, d = poz(m, "K")
        ok(abs(p["son_x"] - 1.4) < 1e-6 and d["kollar"]["ana"]["z"] >= 1.39, "iki turdur süren yükseliş işlendi")

        # ---- 1b. kural büyüklüğü: satış teklifi okumayı YALANLAR -> tur teklif fiyatıyla işlenir (kâr alınmaz)
        await ac(m, t, "Y", 5000.0)
        await bekle(m)
        await lab.izle()
        m.fiyat.px["Y"] = 0.002                        # okuma x2,0 (yanlış havuz / bayat fiyat)
        m.jup.satis["Y"] = 0.00102                     # satılabilir fiyat x1,02
        n0 = m.jup.sat
        await lab.izle()
        p, d = poz(m, "Y")
        ok(m.jup.sat == n0 + 1 and m.jup.oncelik[-1] is True, "kural gölgesinde sıçrama için düşük öncelikli satış teklifi alındı")
        ok(abs(p["son_x"] - 1.02) < 1e-6 and "sup" not in d and lab.say.get("sicrama_yalan") == 1,
           f"yalanlanan okuma: son_x teklifle yazıldı ({p['son_x']})")
        ok(all(k["z"] < 1.05 and not k["a"] and not k["b"] for k in d["kollar"].values()), "x2 okumasıyla ana para / zirve alınmadı")

        # ---- 1c. satış teklifi okumayı DOĞRULAR -> beklemeden işlenir
        await ac(m, t, "D", 5000.0)
        await bekle(m)
        await lab.izle()
        m.fiyat.px["D"] = 0.0015
        m.jup.satis["D"] = 0.00147                     # −%2 (makas + ücret): doğrulama
        await lab.izle()
        p, d = poz(m, "D")
        ok(abs(p["son_x"] - 1.5) < 1e-6 and lab.say.get("sicrama_teyit") == 1 and "sup" not in d,
           f"doğrulanan sıçrama aynı turda okuma fiyatıyla işlendi ({p['son_x']})")

        # ---- 1d. satış teklifi alınamaz -> iki okuma şartı
        await ac(m, t, "T", 5000.0)
        await bekle(m)
        await lab.izle()
        m.fiyat.px["T"] = 0.0015
        m.jup.hata = RuntimeError("ağ")
        await lab.izle()
        p, d = poz(m, "T")
        ok(d.get("sup") == 1 and abs((p["son_x"] or 1.0) - 1.0) < 1e-9, "teklif yok: ilk turda beklenir")
        await lab.izle()
        ok(abs(poz(m, "T")[0]["son_x"] - 1.5) < 1e-6, "teklif yok: ikinci turda hâlâ oradaysa işlenir")
        m.jup.hata = None

        # ---- 1e. ayar kapalıysa satış teklifi istenmez
        m.ayar.ayarla({"lab_spot.satis_teyit": False}, "test")
        await ac(m, t, "E", 5000.0)
        await bekle(m)
        await lab.izle()
        m.fiyat.px["E"] = 0.0015
        n0 = m.jup.sat
        await lab.izle()
        ok(m.jup.sat == n0 and poz(m, "E")[1].get("sup") == 1, "satis_teyit kapalı: teklif yok, iki okuma şartı")
        m.ayar.ayarla({"lab_spot.satis_teyit": True}, "test")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        # ---- 2. kopya kolu: teklif alınamayınca iz kalır; kural büyüklüğünde normal öncelikle yeniden denenir
        m = M(td, "k")
        lab = m.spot_lab
        t = m.kayit.ekle("spot", "W2", "tr", "W2", "test", durum="izleniyor", takip="zincir")
        m.jup.hata_dusuk = RuntimeError("Jupiter sırası dolu (ölçüm atlandı)")
        await ac(m, t, "B", 5000.0)                    # kural büyüklüğü
        await bekle(m)
        ok(m.jup.oncelik == [True, False] and lab.say.get("kopya_yeniden") == 1,
           f"düşük öncelik atıldı -> normal öncelikle bir kez yeniden denendi ({m.jup.oncelik})")
        await lab.izle()
        d = poz(m, "B")[1]
        ok("kopya" in d["kollar"] and d.get("kn") is None, "yeniden denemede teklif geldi: kopya kolu açıldı")

        m.jup.oncelik.clear()
        await ac(m, t, "S", 500.0)                     # küçük alım: yeniden deneme yok, ama iz var
        await bekle(m)
        ok(m.jup.oncelik == [True], "küçük alımda normal öncelikli deneme yok (bütçe)")
        await lab.izle()
        d = poz(m, "S")[1]
        ok("kopya" not in d["kollar"] and d.get("kn") == "teklif_yok" and "sırası dolu" in (d.get("kh") or ""),
           f"teklif yok: kn + neden gölgeye yazıldı ({d.get('kn')}, {d.get('kh')})")
        ok(lab.say.get("kopya_yok") == 1, "kopya_yok sayacı")

        m.jup.hata = RuntimeError("rota yok")          # iki öncelik de başarısız
        m.jup.oncelik.clear()
        await ac(m, t, "R", 5000.0)
        await bekle(m)
        await lab.izle()
        d = poz(m, "R")[1]
        ok(m.jup.oncelik == [True, False] and d.get("kn") == "teklif_yok" and "rota yok" in (d.get("kh") or ""),
           "yeniden deneme de başarısız: teklif_yok + son neden")
        m.jup.hata = m.jup.hata_dusuk = None

        # ---- 3a. birleşen teklif kaydı satır yazılmadan silinmez; yazılınca silinir
        p = {"id": 991, "giris_fiyat": 1.0}
        dj = {"kollar": {"ana": KR.Durum().js()}, "satis_n": 0}
        lab._kopya_bekleyen[991] = {"bizim": 1.04, "kx": 0.04, "kn": None}
        lab._kopya_birlestir(p, dj)
        ok("kopya" in dj["kollar"] and 991 in lab._kopya_bekleyen, "birleşti ama bellek kaydı duruyor (satır henüz yazılmadı)")
        lab._kopya_bekleyen.update({10_000 + i: {"bizim": 1.0, "kx": 0.0, "kn": None} for i in range(5001)})
        lab._bekleyen_kirp()
        ok(2400 < len(lab._kopya_bekleyen) < 2600 and 15_000 in lab._kopya_bekleyen, "taşınca en eski yarı atılır, tazeler kalır")
        lab._kopya_bekleyen.clear()

        # ---- 3b. tek bozuk satır turu durdurmaz
        await ac(m, t, "I1", 500.0)
        await ac(m, t, "I2", 500.0)
        await bekle(m)
        await lab.izle()
        bozuk = poz(m, "I1")[0]
        m.db.guncelle("pozisyon", bozuk["id"], {"durum_json": {"lik": 50000}})         # 'kollar' yok -> KeyError
        m.fiyat.px["I2"] = 0.0011
        await lab.izle()
        ok(abs(poz(m, "I2")[0]["son_x"] - 1.1) < 1e-6, "bozuk satırdan SONRAKİ gölge işlendi (tur geri alınmadı)")
        ok(lab.say.get("satir_hata", 0) >= 1 and poz(m, "I1")[0]["durum"] == "acik", "bozuk satır sayıldı, yerinde bırakıldı")


class HL:
    def __init__(self):
        self.mids, self.mids_ts = {"BTC": 100.0, "PEPE": 10.0, "ETH": 50.0}, time.time()
        self.araya = None

    async def mid(self, c):
        if self.araya:
            a, self.araya = self.araya, None
            await a()
        return self.mids.get(c)

    async def tum_mid(self):
        self.mids_ts = time.time()
        return self.mids


class MK:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.hl = HL()
        self.hl_meta = {c: {"maks_kaldirac": 50, "funding": 0.0} for c in ("BTC", "PEPE", "ETH")}
        self.dolum = Dolum()

    def kadro_lab_sonuc(self, taraf, tid):
        pass


async def kaldirac():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = MK(td)
        lab = KaldiracLab(m)
        taker = m.dolum.kal.d["hl_taker_pct"] / 100
        var = float(m.dolum.kal.d["hl_makas_bps"].get("varsayilan", 2.0))
        # ---- 4a. maliyet: altcoinde taban ALT_MAKAS_BPS, büyük coinde varsayılan (masa / sim ile aynı işlev)
        ok(abs(lab._maliyet(3, "PEPE") - 3 * (2 * taker + max(var, ALT_MAKAS_BPS) / 1e4)) < 1e-12, "altcoin maliyeti makas tabanıyla")
        mk = m.dolum.kal.d["hl_makas_bps"]
        ok(abs(lab._maliyet(3, "BTC") - 3 * (2 * taker + float(mk.get("BTC", var)) / 1e4)) < 1e-12, "BTC maliyeti kendi ölçümüyle / varsayılanla (taban yok)")
        ok(m.dolum.hl_makas_bps("PEPE") == max(var, ALT_MAKAS_BPS) and m.dolum.hl_makas_bps("SOL") == float(mk.get("SOL", var)),
           "sim ve lab aynı makas kaynağı")

        # ---- 4b. tek bozuk satır turu durdurmaz
        e = {"coin": "BTC", "yon": "long", "kaldirac": 5, "giris": 100.0, "ts": time.time()}
        await lab._ac(e, {"id": 1}, 0)
        await lab._ac({**e, "coin": "ETH", "giris": 50.0}, {"id": 2}, 0)
        p1 = m.db.one("SELECT * FROM pozisyon WHERE varlik='BTC'")
        m.db.guncelle("pozisyon", p1["id"], {"durum_json": {"fnd": 0.0}})               # 'kollar' yok
        m.hl.mids["ETH"] = 30.0                                                       # −%40 × 5: stop / likidasyon
        await lab.izle()
        p2 = m.db.one("SELECT * FROM pozisyon WHERE varlik='ETH'")
        ok(abs(p2["son_fiyat"] - 30.0) < 1e-9 and lab.say.get("satir_hata") == 1,
           f"bozuk satırdan sonraki kaldıraç gölgesi işlendi ({p2['son_fiyat']}, {lab.say})")

        # ---- 4c. trader kapanışı: satır fiyat beklemesinden SONRA okunur (bekleme sırasında yazılan durum ezilmez)
        await lab._ac({**e, "coin": "PEPE", "giris": 10.0}, {"id": 3}, 0)
        p3 = m.db.one("SELECT * FROM pozisyon WHERE varlik='PEPE'")

        async def araya():                       # mid beklenirken izle() başka bir alan yazmış olsun
            dj = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p3["id"],))["durum_json"])
            dj["fnd"] = 0.0123
            m.db.guncelle("pozisyon", p3["id"], {"durum_json": dj})
        m.hl.araya = araya
        await lab.olay({"eylem": "close", "coin": "PEPE", "once": 1.0, "sonra": 0.0, "ts": time.time()}, {"id": 3}, 0)
        p3 = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p3["id"],))
        dj = json.loads(p3["durum_json"])
        ok(abs(dj.get("fnd", 0) - 0.0123) < 1e-12, "bekleme sırasında yazılan funding kapanışta korunur (bayat satırla ezilmedi)")
        ok(p3["durum"] == "kapali" and p3["cikis_neden"] == "trader_kapatti", "trader kapanışı işlendi")


async def kilit():
    """28 Kas: kâr kilidi ölçüm kolları — 'canli' + tek ek kural, eşikler fiyat cinsinden (gölge kaldıracıyla r'ye çevrilir)."""
    K0 = KR.kaldirac_kollar(KR.KaldiracKural())
    ok(set(KR.KAL_KILIT) <= set(KR.KAL_AKTIF_KOLLAR) and set(KR.KAL_KILIT) <= set(K0), "kilit kolları tanımlı ve aktif")
    ok(all(K0[k] == K0["canli"] for k in KR.KAL_KILIT), "taban kural 'canli' ile aynı (ek kural lab'da kaldıraçla eklenir)")
    k5 = KR.kaldirac_kilit(K0["canli_sk"], "canli_sk", 5)
    ok(k5.sureli_kar == ((24.0, 0.03 * 5),) and k5.sureli_stop == () and k5.zirve_kur == float("inf"), "süreli kâr: +%3 fiyat = 5x'te r 0,15")
    kz = KR.kaldirac_kilit(K0["canli_zv"], "canli_zv", 2)
    ok(abs(kz.zirve_kur - 0.20) < 1e-12 and kz.zirve_dusus == 0.45, "zirve kilidi: +%10 fiyat = 2x'te r 0,20")
    ok(KR.kaldirac_kilit(K0["canli"], "canli", 5) == K0["canli"], "canli kolu değişmez")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = MK(td)
        lab = KaldiracLab(m)

        def kollar(coin):
            p = m.db.one("SELECT * FROM pozisyon WHERE varlik=?", (coin,))
            return p, json.loads(p["durum_json"])["kollar"]

        async def tur(coin, fiyat):
            m.hl.mids[coin] = fiyat
            await lab.izle()
            return kollar(coin)

        e = {"yon": "long", "kaldirac": 5, "ts": time.time()}
        # zirve kilidi: +%12 görüldü, +%6'ya geri verdi (zirvenin yarısı) -> canli_zv kapanır, canli açık kalır
        await lab._ac({**e, "coin": "PEPE", "giris": 10.0}, {"id": 1}, 0)
        p, k = kollar("PEPE")
        ok(set(KR.KAL_KILIT) <= set(k), f"yeni gölgede kilit kolları açıldı ({sorted(k)})")
        await tur("PEPE", 11.2)
        p, k = await tur("PEPE", 10.6)
        ok(k["canli_zv"]["b"] == 1 and k["canli_zv"]["n"] == "zirve" and abs(k["canli_zv"]["s"] - 0.06 * p["kaldirac"]) < 1e-6,
           f"zirve kilidi +%6'da kapattı ({k['canli_zv']})")
        ok(not k["canli"]["b"] and not k["canli_sk"]["b"] and not k["canli_ss"]["b"], "canli ve diğer kilit kolları açık")
        # süreli kâr: 25 sa sonra +%4 -> canli_sk kapanır; +%2'de kapanmaz
        await lab._ac({**e, "coin": "ETH", "giris": 50.0}, {"id": 2}, 0)
        p, k = kollar("ETH")
        m.db.guncelle("pozisyon", p["id"], {"acilis_ts": time.time() - 25 * 3600})
        p, k = await tur("ETH", 51.0)
        ok(not k["canli_sk"]["b"], "25 sa'te +%2: süreli kâr eşiğinin (+%3) altında, açık")
        p, k = await tur("ETH", 52.0)
        ok(k["canli_sk"]["b"] == 1 and k["canli_sk"]["n"] == "sureli_kar" and not k["canli"]["b"], f"25 sa'te +%4: süreli kâr kapattı ({k['canli_sk']['n']})")
        # süreli stop: 13 sa sonra −%8 -> canli_ss kapanır (fiyat stopu %15'e gelmeden), canli açık
        await lab._ac({**e, "coin": "BTC", "giris": 100.0}, {"id": 3}, 0)
        p, k = kollar("BTC")
        m.db.guncelle("pozisyon", p["id"], {"acilis_ts": time.time() - 13 * 3600})
        p, k = await tur("BTC", 92.0)
        ok(k["canli_ss"]["b"] == 1 and k["canli_ss"]["n"] == "sureli_stop" and not k["canli"]["b"] and not k["canli_sk"]["b"],
           f"13 sa'te −%8: süreli stop kapattı ({k['canli_ss']['n']})")
        r = {x["kol"] for x in m.db.q("SELECT kol FROM lab_sonuc WHERE taraf='kaldirac'")}
        ok({"canli_zv", "canli_sk", "canli_ss"} <= r, f"kilit kolu sonuçları lab_sonuc'a yazıldı ({sorted(r)})")


def karne():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        dbp = Path(td) / "b.db"
        DB(dbp, SEMA).c.close()
        c = sqlite3.connect(dbp)
        now = time.time()
        sp = {"kopya_min_usd": 3000, "kopya_min_lik": 30000, "ek_bantlar": []}
        dolum = Dolum()
        # 20 kapalı kural gölgesi (kopya −%4) + 10 AÇIK gölge (kopya kolu açık, anlık x1,10)
        for i in range(30):
            ts = now - 6 * 86400 + i * 3600 if i < 20 else now - 6 * 3600 + (i - 20) * 600
            acik = i >= 20
            c.execute("INSERT INTO sinyal (id, uid, taraf, trader_id, ts, yon, varlik, usd, kaynak) VALUES (?,?,?,?,?,?,?,?,?)",
                      (100 + i, f"k{i}", "spot", 1000 + i, ts, "buy", f"T{i}", 4000.0, "zincir-ws"))
            kollar = {}
            if acik:
                kollar = {"ana": KR.Durum().js(), "kopya": KR.Durum().js()}
            dj = {"lik": 50000, "kollar": kollar, "jx": 1.0, "fk": "dex"}
            if i == 29:
                dj["kontrol"] = 1                       # ölçüm gölgesi: karneye girmez
            pid = c.execute("INSERT INTO pozisyon (taraf, defter, varlik, durum, acilis_ts, sinyal_id, kayma_pct, gecikme_sn, son_x,"
                            " durum_json) VALUES ('spot','lab',?,?,?,?,0.0,2.0,?,?)",
                            (f"T{i}", "acik" if acik else "kapali", ts, 100 + i, 1.10 if acik else None, json.dumps(dj))).lastrowid
            if not acik:
                for kol, y in (("ana", -0.05), ("kopya", -0.04)):
                    c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                              (pid, "spot", 1000 + i, kol, y, ts, ts + 60))
        c.commit()
        k = bekci.kural_karnesi(dbp, sp, gun=7, simdi=now)
        kp = k["kol"]["kopya"]
        beklenen = 1.10 - 1.0 - dolum.lab_maliyet_kopya(50000)
        ok(k["acik_kol"]["kopya"] == 9 and k["acik_kol"]["ana"] == 9, f"9 açık gölgenin kolları sayıldı, ölçüm gölgesi dışarıda ({k['acik_kol']})")
        ok(kp["n"] == 29 and abs(kp["ort"] - (20 * -0.04 + 9 * beklenen) / 29) < 1e-9,
           f"kopya kolu = kapananlar + açıkların anlık değeri (n {kp['n']}, ort {kp['ort']:.4f})")
        ok(kp["y2"] is not None and kp["y2"] > kp["y1"], "son yarı artık yalnız erken kapananlardan oluşmuyor")
        # açık gölgenin kolu kapanınca (lab_sonuc yazılınca) iki kez sayılmaz
        pid = c.execute("SELECT id FROM pozisyon WHERE varlik='T20'").fetchone()[0]
        c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                  (pid, "spot", 1020, "kopya", 0.30, now - 6 * 3600, now - 60))
        c.commit()
        k2 = bekci.kural_karnesi(dbp, sp, gun=7, simdi=now)
        ok(k2["kol"]["kopya"]["n"] == 29 and k2["acik_kol"]["kopya"] == 8, "kapanmış kol yazılı sonucuyla, bir kez sayılır")
        c.close()


async def main():
    await spot()
    await kaldirac()
    await kilit()
    karne()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
