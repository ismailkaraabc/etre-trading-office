"""24 Kas: Neon denetimi S34'ten kalan dört gerçek-para senaryosu (DAVRANIŞ testi; ağ yok).
  1. spot aynı mint yarışı: iki trader aynı tokeni aynı anda alır -> tek alım; stop + ayna satış aynı anda -> tek satış
  2. spot bakiye_mutabakat: bakiye>0 dokunmaz; ilk 0 okuma yalnız işaretler; ikinci 0 okuma satar; okunamayan çift ve
     bekleyen (belirsiz) satış varken satış yapılmaz
  3. kaldıraç secim_ana gerçek akış: kanıt çarpanı × güçlü katı × en küçük emir × boy şişme tavanı; aynı coin yarışı;
     dolmayan / belirsiz emir; yön değişimi (flip)
  4. kal_cekim yarışı: hesap okunurken emir uçuşa geçerse / talep başka yerden işlenirse çekim gönderilmez; çift gönderim yok
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_24kas_bosluklar2.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK))

import test_17kas_kal_cekim as KT  # noqa: E402
from etre2 import kal_cekim as KC  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kaldirac.secim import Secim  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []
SOL = 100.0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# ---------------------------------------------------------------- spot sahteleri (test_spot_gercek.py ile aynı davranış)
class SFiyat:
    def __init__(self):
        self.px, self.bilgi = {}, {}

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return []

    def token(self, mint):
        return {}


class SJup:
    def __init__(self, f):
        self.f, self.bekle = f, 0.0

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if self.bekle:
            await asyncio.sleep(self.bekle)
        if giris.startswith("So1"):
            return {"outAmount": str(int(ham / 1e9 * SOL / self.f.px[cikis] * 1e6)), "priceImpactPct": "0.001"}
        return {"outAmount": str(int(ham / 1e6 * self.f.px[giris] / SOL * 1e9)), "priceImpactPct": "0.001"}


class SYurutucu:
    def __init__(self, db):
        self.db, self.ucusta, self.alis, self.satis = db, set(), [], []
        self.satim_sonuc, self.bekle, self.bal = "tamam", 0.0, 2.0

    async def bakiye(self):
        return self.bal

    def _tx(self, tur, pid, durum, sonuc=None):
        ham = {"mint": "M", **({"sonuc": sonuc} if sonuc else {})}
        return self.db.ekle("islem", dict(pozisyon_id=pid, ts=time.time(), tur=tur, gercek=1, imza=f"imza{pid}{tur}{time.time()}",
                                          durum=durum, ham=ham))

    async def alim(self, mint, sol, pid=None, min_cikis=None):
        self.alis.append(mint)
        if self.bekle:
            await asyncio.sleep(self.bekle)
        d = {"miktar": 1000.0, "sol": -(sol + 0.00204 + 0.0001), "ucret": 0.0001, "kalan": 1000.0, "imza": "a"}
        return {"durum": "tamam", "islem_id": self._tx("tx_alim", pid, "tamam", d), "sonuc": d}

    async def satim(self, mint, miktar, sol_tahmin, pid=None, kat=1.0, kayma_bps=None, birim=None):
        self.satis.append(pid)
        if self.bekle:
            await asyncio.sleep(self.bekle)
        if self.satim_sonuc == "tamam":
            d = {"miktar": 1000.0, "sol": 0.05 - 0.0001, "ucret": 0.0001, "kalan": 0.0, "imza": "s"}
            return {"durum": "tamam", "islem_id": self._tx("tx_satim", pid, "tamam", d), "sonuc": d}
        return {"durum": "belirsiz", "islem_id": self._tx("tx_satim", pid, "belirsiz")}


class SM:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SFiyat()
        self.jup = SJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.yurutucu = SYurutucu(self.db)
        self.spot_masa = SpotMasa(self)

    def kadro_sonuc(self, *a):
        pass


def ssinyal(m, t, mint, uid, yon="buy", oran=None):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon=yon, varlik=mint, sembol=mint,
             usd=100.0, fiyat_usd=0.001, oran=oran, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


def spoz(m, mint):
    return m.db.one("SELECT * FROM pozisyon WHERE varlik=? AND defter='ana' ORDER BY id DESC LIMIT 1", (mint,))


def neden(m, s):
    return m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (s["id"],))


def spot_m(td):
    m = SM(td)
    m.kasa.baslat("spot")
    m.ayar.ayarla({"genel.mod_spot": "gercek"}, "test")
    m.kasa.zincir_bakiye["spot"] = 2.0
    for k in ("X", "Y", "Z", "Q"):
        m.fiyat.px[k] = 0.001
    t1 = m.kayit.ekle("spot", "W1", "tr1", "W1", "test", durum="oda", takip="zincir")
    t2 = m.kayit.ekle("spot", "W2", "tr2", "W2", "test", durum="oda", takip="zincir")
    return m, t1, t2


async def ayni_mint():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m, t1, t2 = spot_m(td)
        M = m.spot_masa
        m.jup.bekle = m.yurutucu.bekle = 0.05
        s1, s2 = ssinyal(m, t1, "X", "x1"), ssinyal(m, t2, "X", "x2")
        await asyncio.gather(M.sinyal(s1, t1, True), M.sinyal(s2, t2, True))
        n = m.db.val("SELECT COUNT(*) FROM pozisyon WHERE varlik='X' AND defter='ana'", (), 0)
        ok(n == 1 and m.yurutucu.alis == ["X"], f"aynı tokene eşzamanlı iki alım -> tek pozisyon, tek zincir alımı ({n}, {m.yurutucu.alis})")
        ok(sorted(str(neden(m, s)) for s in (s1, s2)) == ["None", "acik_var"] or "acik_var" in (neden(m, s1), neden(m, s2)),
           f"ikinci sinyal 'acik_var' ({neden(m, s1)}, {neden(m, s2)})")
        p = spoz(m, "X")
        ok(p["durum"] == "acik" and p["gercek"] == 1, "pozisyon gerçek ve açık")
        sahip = t1 if p["trader_id"] == t1["id"] else t2
        ss = ssinyal(m, sahip, "X", "x3", yon="sell", oran=1.0)
        await asyncio.gather(M._sat(p, 1.0, "stop", 0.0005, SOL), M.sinyal(ss, sahip, False), M._sat(p, 1.0, "sure", 0.0005, SOL))
        q = spoz(m, "X")
        ok(len(m.yurutucu.satis) == 1 and q["durum"] == "kapali", f"stop + ayna + süre aynı anda -> tek satış ({len(m.yurutucu.satis)}, {q['durum']})")
        hareket = m.db.val("SELECT COUNT(*) FROM islem WHERE pozisyon_id=? AND tur='tx_satim'", (p["id"],), 0)
        ok(hareket == 1, f"tek satış işlemi kaydı ({hareket})")

        # sonucu belirsiz satış uçuştayken ikinci satış gönderilmez (eşzamanlı)
        sy = ssinyal(m, t1, "Y", "y1")
        await M.sinyal(sy, t1, True)
        py = spoz(m, "Y")
        m.yurutucu.satim_sonuc, once = "belirsiz", len(m.yurutucu.satis)
        await asyncio.gather(M._sat(py, 1.0, "stop", 0.0005, SOL), M._sat(py, 1.0, "trader_satti", 0.0005, SOL))
        q = spoz(m, "Y")
        ok(len(m.yurutucu.satis) - once == 1 and q["durum"] == "acik" and json.loads(q["durum_json"]).get("bekleyen_satis"),
           f"belirsiz satış: tek gönderim, pozisyon açık ve izli ({len(m.yurutucu.satis) - once}, {q['durum']})")
        m.db.kapat()


async def bakiye_mutabakat():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m, t1, t2 = spot_m(td)
        M = m.spot_masa
        for mint, t, uid in (("X", t1, "a"), ("Y", t2, "b")):
            await M.sinyal(ssinyal(m, t, mint, uid), t, True)
        px, py = spoz(m, "X"), spoz(m, "Y")
        ok(px["durum"] == "acik" and py["durum"] == "acik", "iki gerçek pozisyon açık")
        okuma = {}

        async def bakiyeler(ciftler):
            return {c: okuma[c] for c in ciftler if c in okuma}
        M._trader_bakiyeler = bakiyeler
        okuma[("W1", "X")] = 0.0
        await M.bakiye_mutabakat()
        ok(not m.yurutucu.satis and "bakiye0" not in (spoz(m, "X")["durum_json"] or ""), "5 dk'dan genç pozisyona bakılmaz")
        m.db.x("UPDATE pozisyon SET acilis_ts=acilis_ts-400")
        okuma.clear()
        okuma[("W1", "X")] = 500.0                                # trader hâlâ tutuyor; Y okunamadı (sonuçta yok)
        await M.bakiye_mutabakat()
        ok(not m.yurutucu.satis and spoz(m, "X")["durum"] == "acik", "bakiye > 0: satış yok")
        ok("bakiye0" not in (spoz(m, "Y")["durum_json"] or "") and "bk_ts" not in (spoz(m, "Y")["durum_json"] or ""),
           "okunamayan çift: işaret konmaz")
        okuma[("W1", "X")] = 0.0
        await M.bakiye_mutabakat()
        ok(not m.yurutucu.satis and json.loads(spoz(m, "X")["durum_json"]).get("bakiye0"), "ilk 0 okuma: yalnız işaretlenir, satılmaz")
        okuma[("W1", "X")] = 500.0
        await M.bakiye_mutabakat()
        ok(not json.loads(spoz(m, "X")["durum_json"]).get("bakiye0"), "bakiye geri gelirse işaret silinir (tek hatalı okuma sattırmaz)")
        okuma[("W1", "X")] = 0.0
        await M.bakiye_mutabakat()
        await M.bakiye_mutabakat()
        q = spoz(m, "X")
        ok(m.yurutucu.satis == [px["id"]] and q["durum"] == "kapali" and q["cikis_neden"] == "trader_satti",
           f"art arda iki 0 okuma: ayna tam satış ({m.yurutucu.satis}, {q['durum']}, {q['cikis_neden']})")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE tur='uyari' AND metin LIKE '%kaçmış%'", (), 0) == 1, "kaçan satış olayı yazıldı")
        ok(spoz(m, "Y")["durum"] == "acik", "diğer trader'ın pozisyonuna dokunulmadı")

        # bekleyen (sonucu belirsiz) satış varken mutabakat yeniden satmaz, pozisyonu kapatmaz
        dj = json.loads(py["durum_json"] or "{}")
        m.db.guncelle("pozisyon", py["id"], {"durum_json": {**dj, "bekleyen_satis": {"tx": 999, "ts": time.time(), "neden": "stop", "son": True}}})
        okuma[("W2", "Y")] = 0.0
        await M.bakiye_mutabakat()
        await M.bakiye_mutabakat()
        q = spoz(m, "Y")
        ok(m.yurutucu.satis == [px["id"]] and q["durum"] == "acik" and json.loads(q["durum_json"]).get("bekleyen_satis"),
           f"bekleyen satış varken ikinci satış / yanlış kapatma yok ({m.yurutucu.satis}, {q['durum']})")
        m.db.kapat()


# ---------------------------------------------------------------- kaldıraç sahteleri (test_kaldirac.py ile aynı davranış)
class KHL:
    def __init__(self):
        self.mids, self.hesap = {}, {}

    async def mid(self, coin):
        return self.mids.get(coin, 100.0)

    async def durum(self, adres, dex=None, ek=0):
        return {"assetPositions": [{"position": {"coin": c, "szi": str(s), "entryPx": "100", "leverage": {"value": 2}}}
                                   for c, s in self.hesap.items() if s]}


class KBorsa:
    def __init__(self, hl):
        self.hl, self.mod, self.emir, self.bekle, self.lev = hl, "tamam", [], 0.0, {}

    async def kaldirac_ayarla(self, coin, lev):
        self.lev[coin] = lev
        return {}

    async def piyasa(self, coin, alis, boy, kayma=0.01, azalt=False):
        self.emir.append((coin, alis, boy, azalt))
        if self.bekle:
            await asyncio.sleep(self.bekle)
        if self.mod == "dolmadi":
            return {"durum": "dolmadi", "ham": {}}
        if self.mod in ("tamam", "ag_dustu"):
            self.hl.hesap[coin] = self.hl.hesap.get(coin, 0.0) + boy * (1 if alis else -1)
        if self.mod == "ag_dustu":
            raise httpx.ConnectError("bağlantı koptu")
        return {"durum": "tamam", "dolan_boy": boy, "ort_fiyat": await self.hl.mid(coin), "ham": {}}


class KRisk:
    c = 0.5

    def carpan(self, taraf):
        return self.c

    def gecersiz(self, *a):
        pass


class KM:
    def __init__(self, td, kasa=250.0):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = KT.Fiyat()
        self.hl = KHL()
        self.borsa = KBorsa(self.hl)
        self.hl_meta = {f"C{i}": {"maks_kaldirac": 10, "funding": 0.0} for i in range(20)}
        self.hl_meta["TEK"] = {"maks_kaldirac": 2, "funding": 0.0}            # maks_alti 1 -> 1x
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.kal_cuzdan = type("C", (), {"adres": "0xbiz"})()
        self.risk = KRisk()
        self.kal_masa = KaldiracMasa(self)
        self.kal_secim = Secim(self)
        self.ayar.ayarla({"genel.mod_kaldirac": "gercek", "kaldirac.secim_ana": True, "kaldirac.trader_kopya": False,
                          "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99, "boyut.trader_maks_oran": 1.0,
                          "kaldirac.secim_marj_oran": 0.75, "kaldirac.secim_maks_poz": 15, "kaldirac.secim_guclu_kat": 1.25,
                          "kaldirac.maks_boy_sisme": 1.5, "kaldirac.secim_kaldirac": 2.0}, "test")
        self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=kasa / 100, usd=kasa, mod="gercek"))
        self.kasa.zincir_bakiye["kaldirac"] = kasa

    def kadro_sonuc(self, *a):
        pass


def kolay(coin, yon="long", eylem="open", once=0.0, sonra=10.0):
    return {"eylem": eylem, "coin": coin, "yon": yon, "ts": time.time(), "giris": 100.0, "px": 100.0, "kaldirac": 10,
            "once": once, "sonra": sonra, "hesap": 5000.0}


def ksid(m, t, e):
    return m.db.ekle("sinyal", dict(uid=f"k{time.time()}{e['coin']}{t['id']}", taraf="kaldirac", trader_id=t["id"], ts=e["ts"],
                                    alinan_ts=e["ts"], yon=e["yon"], varlik=e["coin"], sembol=e["coin"], usd=1000.0,
                                    fiyat_usd=100.0, kaynak="hl"))


def kpoz(m, coin):
    return m.db.one("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND varlik=? ORDER BY id DESC LIMIT 1", (coin,))


async def kac(m, t, e):
    sid = ksid(m, t, e)
    await m.kal_masa.olay(e, t, sid)
    return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (sid,))


async def secim_gercek():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = KM(td)
        K = m.kal_masa
        m.kayit.ekle("kaldirac", "0xaaa", "a", None, "hl")
        m.kayit.ekle("kaldirac", "0xbbb", "b", None, "hl")
        m.kayit.ekle("kaldirac", "0xccc", "c", None, "hl")
        ta, tb, tc = m.kayit.liste("kaldirac")[:3]
        ta, tb, tc = sorted((ta, tb, tc), key=lambda x: x["kimlik"])
        S = m.kal_secim
        S.secilen, S.guclu = {"0xaaa", "0xbbb"}, {"0xbbb"}
        S.coinler = set(m.hl_meta)
        ok(m.kasa.ozet("kaldirac")["toplam_usd"] == 250.0, f"gerçek kasa 250 $ ({m.kasa.ozet('kaldirac')['toplam_usd']})")

        await kac(m, tc, kolay("C0"))
        ok(not m.borsa.emir, "seçilmemiş trader: borsaya emir gitmez")

        # kanıt çarpanı ×0,5 (pilot): teminat = 250 × 0,75 / 15 × 0,5 = 6,25 $; 2x -> 12,5 $ emir
        await kac(m, ta, kolay("C0"))
        p = kpoz(m, "C0")
        ok(p and p["durum"] == "acik" and p["gercek"] == 1 and json.loads(p["durum_json"]).get("secim"), "seçimli gerçek pozisyon açıldı")
        ok(abs(p["maliyet"] - 6.25) < 1e-6 and p["kaldirac"] == 2 and m.borsa.lev.get("C0") == 2,
           f"pilot boyu: teminat 6,25 $, 2x ({p['maliyet']:.4f}, {p['kaldirac']})")
        ok(len(m.borsa.emir) == 1 and abs(m.borsa.emir[0][2] * 100.0 - 12.5) < 1e-6 and m.borsa.emir[0][1] is True,
           f"borsaya tek long emir, 12,5 $ ({m.borsa.emir})")
        ok(abs(m.hl.hesap["C0"] - p["miktar"]) < 1e-9, "borsa hesabı = defter")

        # güçlü trader ×1,25
        await kac(m, tb, kolay("C1", "short"))
        g = kpoz(m, "C1")
        ok(g["durum"] == "acik" and abs(g["maliyet"] - 6.25 * 1.25) < 1e-6 and m.borsa.emir[-1][1] is False,
           f"güçlü trader: teminat ×1,25, short emir ({g['maliyet']:.4f})")

        # aynı coin: ikinci trader açamaz; eşzamanlı iki açılış tek emir
        r = await kac(m, tb, kolay("C0"))
        ok(r["karar_neden"] == "acik_var", f"aynı coinde ikinci giriş yok ({r})")
        m.borsa.bekle, once = 0.05, len(m.borsa.emir)
        ea, eb = kolay("C2"), kolay("C2")
        await asyncio.gather(kac(m, ta, ea), kac(m, tb, eb))
        n = m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND varlik='C2'", (), 0)
        ok(n == 1 and len(m.borsa.emir) - once == 1, f"aynı coine eşzamanlı iki açılış -> tek emir ({n}, {len(m.borsa.emir) - once})")
        m.borsa.bekle = 0.0

        # zayıf kanıt (×0,25): hedef 6,25 $ en küçük emre (11 $) yükselir; tavan en az ×0,5'le hesaplandığı için masa kilitlenmez
        m.risk.c = 0.25
        r = await kac(m, ta, kolay("C3"))
        z = kpoz(m, "C3")
        ok(z and z["durum"] == "acik" and abs(z["maliyet"] - 5.5) < 1e-6, f"zayıf kanıt: en küçük emirle (11 $) girilir ({r}, {z and z['maliyet']})")
        # 1x coin: en küçük emir (11 $) hedefin (6,25 $ × 1x) 1,5 katını aşar -> girilmez
        m.risk.c = 0.5
        once = len(m.borsa.emir)
        r = await kac(m, ta, kolay("TEK"))
        ok(r["karar_neden"] == "boy_sisme" and len(m.borsa.emir) == once and kpoz(m, "TEK") is None, f"1x coinde boy şişmesi: emir gitmez ({r})")
        m.ayar.ayarla({"kaldirac.maks_boy_sisme": 0}, "test")
        await kac(m, ta, kolay("TEK"))
        k1 = kpoz(m, "TEK")
        ok(k1 and k1["durum"] == "acik" and k1["kaldirac"] == 1 and abs(k1["maliyet"] - 11.0) < 1e-6,
           f"tavan kapalıyken 1x coin en küçük emirle açılır (11 $ teminat) ({k1 and k1['maliyet']})")
        m.ayar.ayarla({"kaldirac.maks_boy_sisme": 1.5}, "test")

        # dolmayan emir: pozisyon açık kalmaz, olay yazılır; ağ koparsa belirsiz kalır ve sınırlarda sayılır
        m.borsa.mod = "dolmadi"
        r = await kac(m, ta, kolay("C4"))
        d = kpoz(m, "C4")
        ok((d is None or d["durum"] not in ("acik", "aciliyor", "belirsiz")) and "C4" not in m.hl.hesap, f"dolmayan emir pozisyon bırakmaz ({r}, {d and d['durum']})")
        m.borsa.mod = "ag_dustu"
        r = await kac(m, ta, kolay("C5"))
        b = kpoz(m, "C5")
        ok(b and b["durum"] == "belirsiz" and r["karar"] == "belirsiz", f"ağ koparsa pozisyon 'belirsiz' ({r}, {b and b['durum']})")
        m.borsa.mod = "tamam"
        K.cikis_ts.clear()
        r = await kac(m, tb, kolay("C5"))
        ok(r["karar_neden"] == "acik_var", f"belirsiz emir varken aynı coin açılmaz ({r})")

        # yön değişimi (flip): pozisyon kapanır, seçimli kopyada ters yön açılmaz
        once = len(m.borsa.emir)
        r = await kac(m, ta, kolay("C0", "short", eylem="flip", once=10.0, sonra=-10.0))
        f = kpoz(m, "C0")
        ok(f["durum"] == "kapali" and f["cikis_neden"] == "yon_degisti" and m.borsa.emir[-1][3] is True and len(m.borsa.emir) - once == 1,
           f"flip: tek azaltan emirle kapanır, ters yön açılmaz ({f['durum']}, {f['cikis_neden']}, {len(m.borsa.emir) - once})")
        ok(abs(m.hl.hesap.get("C0", 0.0)) < 1e-9, "flip sonrası borsada C0 pozisyonu yok")
        m.db.kapat()


# ---------------------------------------------------------------- kal_cekim yarışı
async def cekim_yarisi():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = KT.M(td, 10600.0)
        m.ayar.ayarla({"anahtar.ana_cuzdan_evm": KT.EVM}, "test")
        m.db.meta_yaz("ana_cuzdan_evm_degisti", 0)
        cid = m.kasa.cekim_iste("kaldirac", None, "x", hepsi_fazla=True)

        class YavasHL(KT.HL):
            araya = None

            async def durum(self, adres):
                await asyncio.sleep(0.05)
                if self.araya:
                    self.araya()
                return await super().durum(adres)
        m.hl = YavasHL()

        def emir_ucusa():
            m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=1, varlik="C0", sembol="C0", yon="long",
                                       durum="aciliyor", acilis_ts=time.time(), gercek=1, kaldirac=2, birim="USD", maliyet=6.25))
        m.hl.araya = emir_ucusa
        r = await KC.isle(m, KT.talep(m, cid))
        ok(r == "bekliyor" and not m.borsa.giden and KT.talep(m, cid)["durum"] == "bekliyor",
           f"hesap okunurken emir uçuşa geçti -> çekim gönderilmez ({r}, {m.borsa.giden})")
        m.hl.araya = None
        r = await KC.isle(m, KT.talep(m, cid))
        ok(r == "bekliyor" and not m.borsa.giden, "uçuşta emir varken çekim bekler")
        m.db.x("UPDATE pozisyon SET durum='acik'")

        c = KT.talep(m, cid)
        sonuc = await asyncio.gather(KC.isle(m, dict(c)), KC.isle(m, dict(c)))
        ok(len(m.borsa.giden) == 1 and sorted(sonuc) == ["bekliyor", "gonderildi"], f"aynı talep eşzamanlı iki kez işlenirse TEK çekim ({sonuc}, {m.borsa.giden})")
        c = KT.talep(m, cid)
        ok(c["durum"] == "tamam" and abs(c["gonderilen_sol"] - 600.0) < 0.01, f"talep tek gönderimle tamam ({c['durum']}, {c['gonderilen_sol']})")

        # talep okuma sırasında iptal edilirse gönderilmez
        m.kasa.zincir_bakiye["kaldirac"] = 10700.0
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=1.0, usd=100.0, mod="gercek", notlar="t"))
        try:
            cid2 = m.kasa.cekim_iste("kaldirac", None, "x", hepsi_fazla=True)
        except ValueError as e:
            cid2 = None
            ok(False, f"ikinci talep açılamadı ({e})")
        if cid2:
            m.hl.araya = lambda: m.db.x("UPDATE cekim SET durum='iptal' WHERE id=?", (cid2,))
            r = await KC.isle(m, KT.talep(m, cid2))
            ok(r == "bekliyor" and len(m.borsa.giden) == 1 and KT.talep(m, cid2)["durum"] == "iptal",
               f"okuma sırasında iptal edilen talep gönderilmez ({r}, {len(m.borsa.giden)})")
        m.db.kapat()


async def neon_24kas():
    """24 Kas akşam (dış göz): boy şişme tavanı adım yuvarlamasını sayar; pump akışı kaynaklı alım anahtarı."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = KM(td)
        m.kayit.ekle("kaldirac", "0xaaa", "a", None, "hl")
        ta = m.kayit.liste("kaldirac")[0]
        m.kal_secim.secilen, m.kal_secim.guclu = {"0xaaa"}, set()
        for coin, mid in (("IRI", 2000.0), ("ORTA", 700.0)):
            m.hl_meta[coin] = {"maks_kaldirac": 10, "funding": 0.0, "sz_ondalik": 2}
            m.hl.mids[coin] = mid
        m.kal_secim.coinler = set(m.hl_meta)
        e = {**kolay("IRI", sonra=1.0), "giris": 2000.0, "px": 2000.0}
        r = await kac(m, ta, e)                 # hedef 12,5 $; adım 0,01 × 2000 = 20 $ -> emir 20 $ > 12,5 × 1,5
        ok(r["karar_neden"] == "boy_sisme" and not m.borsa.emir, f"iri adımlı coinde yuvarlanmış emir tavanı aşarsa girilmez ({r})")
        e = {**kolay("ORTA", sonra=1.0), "giris": 700.0, "px": 700.0}
        r = await kac(m, ta, e)                 # adım 7 $ -> 0,02 × 700 = 14 $ ≤ 18,75 $
        o = kpoz(m, "ORTA")
        ok(o and o["durum"] == "acik" and len(m.borsa.emir) == 1, f"yuvarlama tavanın içindeyse girilir ({r})")
        m.db.kapat()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m, t1, t2 = spot_m(td)
        M = m.spot_masa
        m.ayar.ayarla({"spot.kopya_pump_kaynak": False}, "test")
        s1 = ssinyal(m, t1, "X", "p1")
        s1["kaynak"] = "zincir-pump"
        await M.sinyal(s1, t1, True)
        ok(spoz(m, "X") is None and neden(m, s1) == "pump_kaynak" and not m.yurutucu.alis, f"anahtar kapalı: pump akışı alımı kopyalanmaz ({neden(m, s1)})")
        s2 = ssinyal(m, t2, "X", "p2")
        await M.sinyal(s2, t2, True)
        ok(spoz(m, "X") is not None, "aynı token zincir-ws kaynağından kopyalanır")
        m.ayar.ayarla({"spot.kopya_pump_kaynak": True}, "test")
        s3 = ssinyal(m, t1, "Y", "p3")
        s3["kaynak"] = "zincir-pump"
        await M.sinyal(s3, t1, True)
        ok(spoz(m, "Y") is not None, "anahtar açık (varsayılan): davranış değişmez")
        m.db.kapat()


def kopyab_kolu():
    """25 Kas: bant üstü teklifte 'kopyab' kolu açılır (gerçek teklif fiyatından); bant içinde 'kopya'; satış önce geldiyse hiçbiri."""
    from etre2 import kurallar as KR
    from etre2.spot import lab as SL
    L = object.__new__(SL.SpotLab)
    ok('kopyab' in KR.SPOT_AKTIF_KOLLAR and 'kopyab' in KR.spot_kollar(KR.SpotKural()) and 'kopyab' in SL.SONRADAN, 'kopyab kolu tanımlı ve sonradan eklenir')
    p = {'id': 1, 'giris_fiyat': 1.0}
    L._kopya_bekleyen = {1: {'bizim': 1.4, 'kx': 0.4, 'kn': 'bant_ust'}}
    dj = {'kollar': {'ana': {}}}
    L._kopya_birlestir(p, dj)
    ok('kopyab' in dj['kollar'] and 'kopya' not in dj['kollar'] and abs(dj['jx'] - 1 / 1.4) < 1e-9 and dj['kn'] == 'bant_ust', f'bant üstü teklif -> kopyab ({sorted(dj["kollar"])})')
    ok(abs(SL._kx(dj, 'kopyab', 2.8) - 2.0) < 1e-9 and SL._kx(dj, 'ana', 2.8) == 2.8, 'kopyab getirisi teklif fiyatına göre ölçülür')
    L._kopya_bekleyen = {1: {'bizim': 1.01, 'kx': 0.01, 'kn': None}}
    dj = {'kollar': {'ana': {}}}
    L._kopya_birlestir(p, dj)
    ok('kopya' in dj['kollar'] and 'kopyab' not in dj['kollar'], 'bant içi teklif -> kopya (değişmedi)')
    L._kopya_bekleyen = {1: {'bizim': 1.4, 'kx': 0.4, 'kn': 'bant_ust'}}
    dj = {'kollar': {'ana': {}}, 'satis_n': 1}
    L._kopya_birlestir(p, dj)
    ok('kopyab' not in dj['kollar'], 'trader teklif gelmeden sattıysa kopyab açılmaz')
    L._kopya_bekleyen = {1: {'bizim': 0.9, 'kx': -0.1, 'kn': 'bant_alt'}}
    dj = {'kollar': {'ana': {}}}
    L._kopya_birlestir(p, dj)
    ok(set(dj['kollar']) == {'ana'}, 'bant altı / diğer nedenlerde kol açılmaz')


async def genc_pilot():
    """25 Kas: genç havuz pilotu — kapalıyken eski süzgeç; açıkken fiyat kaçmışsa çeyrek boyla girer; bant içi / açık sınırı /
    işlem sayısı / zarar sınırı durumlarında girmez."""
    import test_v3_usdc_risk as T
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "spot.kopya_min_yas_sa": 168.0})
        m.kasa.baslat("spot")
        yas = {"v": 5.0}
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: {"yas": yas["v"]}
        for k in "ABCDEFG":
            m.fiyat.px[k] = 0.0013                                   # teklif fiyatı; trader fiyatı 0,001 -> +%30
        M = m.spot_masa
        n = [0]

        async def al(mint, tf=0.001):
            n[0] += 1
            t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
            s = T.sinyal(m, t, mint, f"u{n[0]}", 5000.0)
            s["fiyat_usd"] = tf
            await M.sinyal(s, t, True)
            return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)), T.poz(m, mint)

        r, p = await al("A")
        ok(r["karar_neden"] == "genc_havuz" and p is None, f"pilot kapalı: genç havuz süzgeci aynen ({r})")
        m.ayar.ayarla({"spot.genc_pilot": True}, "test")
        r, p = await al("A", tf=0.0013)
        ok(r["karar_neden"] == "genc_havuz" and p is None, f"pilot açık ama fiyat kaçmamış (bant içi): girilmez ({r})")
        yas["v"] = 30.0
        r, p = await al("A")
        ok(r["karar_neden"] == "genc_havuz" and p is None, f"havuz 1 günden yaşlı (1–7 gün): pilot değil ({r})")
        yas["v"] = 5.0
        r, pa = await al("A")
        ok(r["karar"] == "acildi" and r["karar_neden"] == "genc_pilot" and pa and pa["durum"] == "acik", f"fiyat +%30 kaçmış genç havuz: pilot girişi ({r})")
        ok('"pilot": "genc"' in (pa["durum_json"] or ""), "pozisyon pilot olarak işaretli")
        yas["v"] = 500.0
        r, pn = await al("G", tf=0.0013)
        ok(pn and abs(pa["maliyet"] / pn["maliyet"] - 0.25) < 0.02, f"pilot boyu normalin çeyreği ({pa['maliyet']:.3f} / {pn['maliyet']:.3f})")
        yas["v"] = 5.0
        r, pb = await al("B")
        ok(r["karar_neden"] == "genc_pilot" and pb, "ikinci pilot pozisyonu açılır")
        r, pc = await al("C")
        ok(r["karar_neden"] == "pilot_dolu" and pc is None, f"aynı anda en çok 2 pilot pozisyonu ({r})")
        m.fiyat.px["D"] = 0.0030
        m.ayar.ayarla({"spot.genc_pilot_maks_acik": 3}, "test")
        r, pd = await al("D")
        m.ayar.ayarla({"spot.genc_pilot_maks_acik": 2}, "test")
        ok(r["karar_neden"] == "bant_ust" and pd is None, f"teklif +%100'ün üstünde: girilmez ({r})")
        m.db.x("UPDATE pozisyon SET durum='kapali', pnl=-0.5, kapanis_ts=? WHERE id=?", (time.time(), pa["id"]))
        m.ayar.ayarla({"spot.genc_pilot_maks_zarar": 0.4}, "test")
        r, pe = await al("E")
        ok(r["karar_neden"] == "pilot_bitti" and pe is None, f"zarar sınırı aşıldı: pilot durur ({r})")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Genç havuz pilotu bitti%'", (), 0) == 1, "bitiş olayı bir kez yazılır")
        await al("F")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Genç havuz pilotu bitti%'", (), 0) == 1, "bitiş olayı yinelenmez")
        m.db.kapat()


async def genc_pilot_gercek():
    """27 Kas: gerçek modda yürütücüye giden en az çıktı (min_cikis) pilot bandından hesaplanır. Öncesi %3 bandını kullanıyordu;
    pilot yalnız fiyat +%10'dan fazla kaçmışken açıldığı için gerçekte her pilot alımı 'teklif bandı aştı' ile iptal oluyordu."""
    import test_v3_usdc_risk as T
    from etre2.spot import masa as SM
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "spot.kopya_min_yas_sa": 168.0, "spot.genc_pilot": True})
        m.kasa.baslat("spot")
        yas = {"v": 5.0}
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: {"yas": yas["v"]}
        for k in "AB":
            m.fiyat.px[k] = 0.0013                                   # teklif +%30 (trader fiyatı 0,001)
        M = m.spot_masa
        gelen = []

        class Y:
            async def alim(self, mint, sol, pid=None, min_cikis=None):
                gelen.append((mint, sol, min_cikis))
                raise RuntimeError("test: gönderim yok")

        eski_y, eski_g = m.yurutucu if hasattr(m, "yurutucu") else None, SM.SpotMasa.gercek
        m.yurutucu = Y()
        SM.SpotMasa.gercek = property(lambda self: True)
        try:
            for i, (mint, y) in enumerate((("A", 5.0), ("B", 500.0))):
                yas["v"] = y
                if mint == "B":
                    m.fiyat.px["B"] = 0.00101                        # normal giriş: bant içi (+%1)
                t = m.kayit.ekle("spot", f"WG{i}", f"trg{i}", f"WG{i}", "test", durum="izleniyor", takip="zincir")
                s = T.sinyal(m, t, mint, f"ug{i}", 5000.0)
                s["fiyat_usd"] = 0.001
                await M.sinyal(s, t, True)
        finally:
            SM.SpotMasa.gercek = eski_g
            m.yurutucu = eski_y
        ok(len(gelen) == 2, f"iki gerçek alım yürütücüye ulaştı ({len(gelen)})")
        if len(gelen) == 2:
            (_, sa, mna), (_, sb, mnb) = gelen
            # en az çıktı = tutar × su / (trader fiyatı × (1 + tavan)); token ondalığı test sahtesinde aynı -> oranla karşılaştır
            beklenen_a = sa / (0.001 * 2.0)                          # pilot tavanı +%100
            beklenen_b = sb / (0.001 * 1.03)                         # normal tavan +%3
            ok(mna is not None and abs(mna / mnb - (beklenen_a / beklenen_b)) / (beklenen_a / beklenen_b) < 0.01,
               f"pilot alımında tavan +%100, normal alımda +%3 ({mna} / {mnb})")
            teklif_a = sa / 0.0013
            ok(mna / (mnb / beklenen_b) < teklif_a, "pilot en az çıktısı +%30 teklifin altında: gönderim bant yüzünden düşmez")
        m.db.kapat()


async def main():
    await genc_pilot_gercek()
    await genc_pilot()
    kopyab_kolu()
    await neon_24kas()
    await ayni_mint()
    await bakiye_mutabakat()
    await secim_gercek()
    await cekim_yarisi()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
