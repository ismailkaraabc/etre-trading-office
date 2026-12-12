"""Kaldıraç masası testleri (ağ yok): HL tek net pozisyon kuralı, saat başı funding, gerçek modda kısmi dolum,
dolmayan/kısmi kapatmanın yeniden denenmesi, belirsiz emrin hesapla eşleştirilmesi, likidasyonun borsada doğrulanması
(24 Eki tarama 2). Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_kaldirac.py  (çıkış 0 = geçti)"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl import api as HA  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteFiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class SahteHL:
    """mid + kendi hesabımızın clearinghouseState'i (hesap: coin -> szi)."""

    def __init__(self):
        self.mids = {"BTC": 100.0}
        self.hesap: dict[str, float] = {}
        self.durum_n = 0

    async def mid(self, coin):
        return self.mids.get(coin)

    async def durum(self, adres, dex=None, ek=0):
        self.durum_n += 1
        return {"assetPositions": [{"position": {"coin": c, "szi": str(s), "entryPx": "100", "leverage": {"value": 5}}}
                                   for c, s in self.hesap.items() if s]}


class SahteBorsa:
    def __init__(self, hl):
        self.hl, self.mod, self.oran, self.emir = hl, "tamam", 1.0, []

    async def kaldirac_ayarla(self, coin, lev):
        return {}

    async def piyasa(self, coin, alis, boy, kayma=0.01, azalt=False):
        self.emir.append((coin, alis, boy, azalt))
        if self.mod == "dolmadi":
            return {"durum": "dolmadi", "ham": {}}
        dolan = boy * self.oran
        if self.mod in ("tamam", "ag_dustu"):
            self.hl.hesap[coin] = self.hl.hesap.get(coin, 0.0) + dolan * (1 if alis else -1)
        if self.mod in ("ag_dustu", "ag_gitmedi"):
            raise httpx.ConnectError("bağlantı koptu")
        return {"durum": "tamam", "dolan_boy": dolan, "ort_fiyat": self.hl.mids[coin], "ham": {}}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.hl = SahteHL()
        self.borsa = SahteBorsa(self.hl)
        self.hl_meta = {"BTC": {"maks_kaldirac": 50, "funding": 0.001}}
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.kal_cuzdan = type("C", (), {"adres": "0xbiz"})()
        self.kal_masa = KaldiracMasa(self)
        self.sonuclar = []

    def kadro_sonuc(self, taraf, tid, s):
        self.sonuclar.append((taraf, tid, s))


def olay(m, t, eylem="open", yon="long", lev=5, once=0.0, sonra=1.0):
    now = time.time()
    sid = m.db.ekle("sinyal", dict(uid=f"{t['id']}{now}{eylem}{yon}", taraf="kaldirac", trader_id=t["id"], ts=now,
                                   alinan_ts=now, yon=eylem, varlik="BTC", kaynak="test"))
    return dict(adres=t["kimlik"], coin="BTC", eylem=eylem, yon=yon, once=once, sonra=sonra, px=100.0, giris=100.0,
                kaldirac=lev, ts=now), sid


def poz(m, tid=None, gercek=None):
    s = "SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
    a = []
    if tid is not None:
        s += " AND trader_id=?"
        a.append(tid)
    if gercek is not None:
        s += " AND gercek=?"
        a.append(gercek)
    return m.db.one(s + " ORDER BY id DESC LIMIT 1", tuple(a))


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("kaldirac")
        K = m.kal_masa
        tr = [m.kayit.ekle("kaldirac", f"0x{i}", f"t{i}", f"0x{i}", "test", durum="oda", takip="hl") for i in range(8)]

        # ---------------- 1) HL tek net pozisyon: ters yön atlanır, aynı yön aynı kaldıraçla
        e, sid = olay(m, tr[0], lev=5)
        await K.olay(e, tr[0], sid)
        ok(poz(m, tr[0]["id"])["durum"] == "acik", "sim long açıldı")
        e, sid = olay(m, tr[1], yon="short")
        await K.olay(e, tr[1], sid)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sid,)) == "ters_yon_acik", "aynı coinde ters yön atlandı")
        e, sid = olay(m, tr[2], lev=3)
        await K.olay(e, tr[2], sid)
        p2 = poz(m, tr[2]["id"])
        ok(p2["durum"] == "acik" and p2["kaldirac"] == 5.0, f"aynı yön mevcut kaldıraçla açıldı ({p2['kaldirac']})")

        # ---------------- 2) funding saat başı, yeniden başlatmaya dayanıklı
        p = poz(m, tr[0]["id"])
        dj = json.loads(p["durum_json"])
        ok(dj.get("f_h") == int(time.time() // 3600), "açılışta funding saati yazıldı")
        dj["f_h"] -= 3
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj, "funding": 0.0})
        K._funding(K.acik())
        f1 = poz(m, tr[0]["id"])["funding"]
        beklenen = 0.001 * p["kalan"] * p["son_fiyat"] * 3
        ok(abs(f1 - beklenen) < 1e-9, f"3 saat başı funding ({f1:.6f} / {beklenen:.6f})")
        K2 = KaldiracMasa(m)                                  # yeniden başlatma
        K2._funding(K2.acik())
        ok(abs(poz(m, tr[0]["id"])["funding"] - f1) < 1e-12, "yeniden başlatmada fazladan funding yok")
        dj = json.loads(poz(m, tr[0]["id"])["durum_json"])
        dj.pop("f_h")
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        K._funding(K.acik())
        q = poz(m, tr[0]["id"])
        ok(abs(q["funding"] - f1) < 1e-12 and "f_h" in json.loads(q["durum_json"]), "eski pozisyon: saat ücretsiz başlatıldı")
        for x in K.acik():
            await K._kapat(x, 1.0, "test")

        # ---------------- 3) gerçek mod: kısmi açılış dolumu -> teminat dolan boydan
        m.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2, usd=200.0, mod="gercek"))
        K.cikis_ts.clear()
        m.borsa.oran = 0.5
        e, sid = olay(m, tr[3])
        await K.olay(e, tr[3], sid)
        p = poz(m, tr[3]["id"], 1)
        ok(p["durum"] == "acik" and abs(p["maliyet"] - p["miktar"] * p["giris_fiyat"] / p["kaldirac"]) < 1e-9,
           f"kısmi dolum: teminat dolan boydan ({p['maliyet']:.3f})")
        ok(abs(m.hl.hesap["BTC"] - p["miktar"]) < 1e-12, "hesap = defter")

        # ---------------- 4) kısmi kapatma açık kalır, yeniden denenir; dolmayan kapatma da
        m.borsa.oran = 0.6
        await K._kapat(p, 1.0, "trader_kapatti")
        q = poz(m, tr[3]["id"], 1)
        ok(q["durum"] == "acik" and abs(q["kalan"] - p["kalan"] * 0.4) < 1e-9 and
           json.loads(q["durum_json"]).get("kapat_bekle") == "trader_kapatti", "kısmi kapatma: kalan açık, kapatma bekliyor")
        m.borsa.mod, m.borsa.oran = "dolmadi", 1.0
        dj = json.loads(q["durum_json"])
        dj["kb_ts"] = 0
        m.db.guncelle("pozisyon", q["id"], {"durum_json": dj})
        await K.izle()
        ok(poz(m, tr[3]["id"], 1)["durum"] == "acik", "dolmayan kapatma: açık, beklemede")
        m.borsa.mod = "tamam"
        dj = json.loads(poz(m, tr[3]["id"], 1)["durum_json"])
        dj["kb_ts"] = 0
        m.db.guncelle("pozisyon", q["id"], {"durum_json": dj})
        await K.izle()
        q = poz(m, tr[3]["id"], 1)
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "trader_kapatti" and abs(m.hl.hesap["BTC"]) < 1e-9,
           "yeniden denemede kapandı, hesap sıfır")

        # ---------------- 5) ağ hatası: emir borsaya ulaştıysa belirsiz -> hesapla eşleşip açılır
        K.cikis_ts.clear()
        m.borsa.mod = "ag_dustu"
        e, sid = olay(m, tr[4])
        await K.olay(e, tr[4], sid)
        p = poz(m, tr[4]["id"], 1)
        ok(p["durum"] == "belirsiz", f"ağ hatası belirsiz ({p['durum']})")
        m.db.guncelle("pozisyon", p["id"], {"durum_json": {**json.loads(p["durum_json"] or "{}"), "secim": 1}})
        await K.belirsiz_coz()
        p = poz(m, tr[4]["id"], 1)
        ok(p["durum"] == "acik" and abs(p["kalan"] - m.hl.hesap["BTC"]) < 1e-9, "belirsiz emir hesapta bulundu, açıldı")
        ok(json.loads(p["durum_json"]).get("secim") == 1, "27 Kas: kurtarılan seçim pozisyonunda 'secim' bayrağı korunur")
        # ulaşmadıysa iptal (aynı yön, fazla yok)
        m.borsa.mod = "ag_gitmedi"
        e, sid = olay(m, tr[5])
        await K.olay(e, tr[5], sid)
        K._son_coz = 0
        await K.belirsiz_coz()
        ok(poz(m, tr[5]["id"], 1)["durum"] == "belirsiz", "12 Kas: 2 dk dolmadan iptal edilmez (geç ulaşan emir)")
        m.db.x("UPDATE pozisyon SET acilis_ts=acilis_ts-200 WHERE id=?", (poz(m, tr[5]["id"], 1)["id"],))
        K._son_coz = 0
        await K.belirsiz_coz()
        ok(poz(m, tr[5]["id"], 1)["durum"] == "iptal", "ulaşmayan emir iptal")

        # ---------------- 6) likidasyon: borsada pozisyon duruyorsa piyasa emriyle kapatılır
        m.borsa.mod = "tamam"
        p = poz(m, tr[4]["id"], 1)
        n0 = len(m.borsa.emir)
        await K._kapat(p, 1.0, "likidasyon", likide_px=50.0)
        q = poz(m, tr[4]["id"], 1)
        ok(len(m.borsa.emir) == n0 + 1 and q["durum"] == "kapali" and q["son_fiyat"] == 100.0,
           "likidasyon borsada yoksa piyasa emriyle kapatıldı")

        # ---------------- 7) kapatma beklerken borsada pozisyon yok -> emir yok, defter eşitlenir
        K.cikis_ts.clear()
        e, sid = olay(m, tr[6])
        await K.olay(e, tr[6], sid)
        p = poz(m, tr[6]["id"], 1)
        m.hl.hesap["BTC"] = 0.0
        K._kapat_bekle(p, "stop")
        n0 = len(m.borsa.emir)
        await K._kapat(p, 1.0, "stop")
        q = poz(m, tr[6]["id"], 1)
        ok(q["durum"] == "kapali" and len(m.borsa.emir) == n0, "borsada kapalı pozisyon: emirsiz defter eşitlendi")

        # ---------------- 7b) cevabı kaybolan ekleme emri hesapla eşleşir
        K.cikis_ts.clear()
        m.borsa.mod = "tamam"
        e, sid = olay(m, tr[7])
        await K.olay(e, tr[7], sid)
        m.borsa.mod = "ag_dustu"
        e, sid = olay(m, tr[7], eylem="increase", once=1.0, sonra=1.5)
        await K.olay(e, tr[7], sid)
        p = poz(m, tr[7]["id"], 1)
        dj = json.loads(p["durum_json"])
        ok("ekle_bekle" in dj and m.hl.hesap["BTC"] > p["kalan"] + 1e-9, "ekleme belirsiz: iz bırakıldı, hesap fazla")
        dj["ekle_bekle"]["ts"] -= 120
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        K._son_coz = 0
        await K.belirsiz_coz()
        p = poz(m, tr[7]["id"], 1)
        ok(abs(p["kalan"] - m.hl.hesap["BTC"]) < 1e-9 and "ekle_bekle" not in json.loads(p["durum_json"]),
           f"belirsiz ekleme deftere işlendi ({p['kalan']:.6f} / {m.hl.hesap['BTC']:.6f})")
        m.borsa.mod = "tamam"

        # ---------------- 7c) 12 Kas: sonucu belirsiz KISMİ kapatma hesapla eşleşir
        p = poz(m, tr[7]["id"], 1)
        k0 = p["kalan"]
        m.borsa.mod = "ag_dustu"                         # emir doldu ama yanıt kayboldu
        await K._kapat(p, 0.5, "ana_para")
        p = poz(m, tr[7]["id"], 1)
        dj = json.loads(p["durum_json"])
        ok("azalt_bekle" in dj and abs(p["kalan"] - k0) < 1e-12, "belirsiz kısmi kapatma: iz bırakıldı, defter değişmedi")
        dj["azalt_bekle"]["ts"] -= 120
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        K._son_coz = 0
        await K.belirsiz_coz()
        p = poz(m, tr[7]["id"], 1)
        ok(abs(p["kalan"] - m.hl.hesap["BTC"]) < 1e-9 and p["kalan"] < k0 and "azalt_bekle" not in json.loads(p["durum_json"]),
           f"dolmuş belirsiz kısmi kapatma deftere işlendi ({p['kalan']:.6f} / {m.hl.hesap['BTC']:.6f})")
        k1 = p["kalan"]
        m.borsa.mod = "ag_gitmedi"                       # emir gitmedi, yanıt da yok
        m.db.guncelle("pozisyon", p["id"], {"durum_json": {**json.loads(p["durum_json"]), "a": 1}})
        await K._kapat(poz(m, tr[7]["id"], 1), 0.5, "ana_para")
        p = poz(m, tr[7]["id"], 1)
        dj = json.loads(p["durum_json"])
        dj["azalt_bekle"]["ts"] -= 120
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        K._son_coz = 0
        await K.belirsiz_coz()
        p = poz(m, tr[7]["id"], 1)
        dj = json.loads(p["durum_json"])
        ok(abs(p["kalan"] - k1) < 1e-12 and "azalt_bekle" not in dj and not dj.get("a"),
           "dolmamış belirsiz ana para satışı: defter aynı, yeniden denenecek (a=0)")
        m.borsa.mod = "dolmadi"                          # kesin dolmadı
        m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "a": 1}})
        await K._kapat(poz(m, tr[7]["id"], 1), 0.5, "ana_para")
        ok(not json.loads(poz(m, tr[7]["id"], 1)["durum_json"]).get("a"), "kesin dolmayan ana para satışı yeniden denenir")
        m.borsa.mod = "tamam"

        # ---------------- 8) bayat orta fiyat karar vermez
        h = HA.HL()
        h.mids, h.mids_ts = {"BTC": 1.0}, time.time() - HA.MID_BAYAT_SN - 5

        async def bozuk():
            raise RuntimeError("ağ yok")
        h.tum_mid = bozuk
        ok(await h.mid("BTC") is None, "bayat orta fiyat None")
        await h.kapat()
        m.db.kapat()


asyncio.run(main())


async def sinirlar():
    """27 Eki: trader başı açık pozisyon sınırı ve toplam teminat tavanı."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("kaldirac")
        for c in ("C1", "C2", "C3", "D1", "D2", "D3"):
            m.hl.mids[c] = 100.0

        async def ac(t, coin):
            now = time.time()
            sid = m.db.ekle("sinyal", dict(uid=f"sinir{t['id']}{coin}", taraf="kaldirac", trader_id=t["id"], ts=now,
                                           alinan_ts=now, yon="open", varlik=coin, kaynak="test"))
            e = dict(adres=t["kimlik"], coin=coin, eylem="open", yon="long", once=0.0, sonra=1.0, px=100.0, giris=100.0,
                     kaldirac=5, ts=now)
            await m.kal_masa.olay(e, t, sid)
            return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (sid,))

        a = m.kayit.ekle("kaldirac", "0xa", "ta", "0xa", "test", durum="oda", takip="hl")
        m.ayar.ayarla({"kaldirac.trader_maks_poz": 2}, kim="test")
        r = [await ac(a, c) for c in ("C1", "C2", "C3")]
        ok(r[0]["karar"] == r[1]["karar"] == "acildi" and r[2]["karar_neden"] == "trader_poz_siniri",
           f"trader başı 2 açık: üçüncü atlandı ({[x['karar_neden'] or x['karar'] for x in r]})")
        m.ayar.ayarla({"kaldirac.trader_maks_poz": 0}, kim="test")
        b = m.kayit.ekle("kaldirac", "0xb", "tb", "0xb", "test", durum="oda", takip="hl")
        top = m.kasa.ozet("kaldirac")["toplam_usd"]
        km = m.kasa.kal_marj(0)
        tek = m.kasa.tutar("kaldirac", 1.0)[0]
        m.ayar.ayarla({"kaldirac.maks_marj_oran": (km + tek * 1.5) / top}, kim="test")   # bir pozisyonluk yer var
        r = [await ac(b, c) for c in ("D1", "D2")]
        ok(r[0]["karar"] == "acildi" and r[1]["karar_neden"] == "marj_tavani",
           f"toplam teminat tavanı: ikinci açılmadı ({[x['karar_neden'] or x['karar'] for x in r]})")
        ok(m.kasa.kal_marj(0) <= top * float(m.ayar.get("kaldirac.maks_marj_oran")) + 1e-9, "teminat tavanın altında")
        m.db.kapat()


asyncio.run(sinirlar())


async def uzlasi_ana():
    """2 Kas: uzlaşı tetiği ana masada sanal trader 0 ile açılır (kapalıyken açılmaz, coin başına bir, süre dolunca kapanır)."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("kaldirac")
        m.hl.mids.update({"U1": 50.0, "U2": 20.0})
        await m.kal_masa.uzlasi_ac("U1", "short", 7)
        ok(not m.db.q("SELECT id FROM pozisyon WHERE trader_id=0"), "uzlasi_ana kapalıyken açılmadı")
        m.ayar.ayarla({"kaldirac.uzlasi_ana": True, "kaldirac.uzlasi_maks_poz": 1, "kaldirac.maks_marj_oran": 0.0001}, kim="test")
        await m.kal_masa.uzlasi_ac("U1", "short", 7)
        await m.kal_masa.uzlasi_ac("U2", "long", 6)
        ps = m.db.q("SELECT * FROM pozisyon WHERE trader_id=0 AND durum='acik'")
        ok(len(ps) == 1 and ps[0]["varlik"] == "U1" and ps[0]["yon"] == "short" and ps[0]["kaldirac"] == 2.0,
           f"uzlaşı açıldı (teminat tavanı dolu olsa da), sınır 1 ({[(p['varlik'], p['kaldirac']) for p in ps]})")
        m.db.x("UPDATE pozisyon SET acilis_ts=? WHERE id=?", (time.time() - 12.1 * 3600, ps[0]["id"]))
        await m.kal_masa.izle()
        q = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (ps[0]["id"],))
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "uzlasi_sure", f"12 saatte kapandı ({q['cikis_neden']})")
        # 2 Kas: bireysel trader kopyası kapalı -> trader açılışı ana masaya gelmez, uzlaşı yine açılır
        m.ayar.ayarla({"kaldirac.trader_kopya": False, "kaldirac.uzlasi_maks_poz": 6}, kim="test")
        t = m.kayit.ekle("kaldirac", "0xk", "tk", "0xk", "test", durum="oda", takip="hl")
        e, sid = olay(m, t, lev=5)
        await m.kal_masa.olay(e, t, sid)
        ok(not m.db.q("SELECT id FROM pozisyon WHERE trader_id=?", (t["id"],)), "trader_kopya kapalı: bireysel açılış yok")
        await m.kal_masa.uzlasi_ac("U2", "long", 6)
        ok(m.db.one("SELECT id FROM pozisyon WHERE trader_id=0 AND varlik='U2' AND durum='acik'"), "trader_kopya kapalı: uzlaşı açıldı")
        m.db.kapat()


asyncio.run(uzlasi_ana())

# 26 Eki: lab 'sure_yok' kolu — yalnız süreli stop kapalı; 13. saatte −%30 marjda ana kapanır, sure_yok açık kalır
from etre2 import kurallar as KR  # noqa: E402
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    kol = KR.kaldirac_kollar(KR.kaldirac_kural(Ayar(Path(td) / "s.json")))
    ok("sure_yok" in kol and kol["sure_yok"].sureli_stop == () and kol["sure_yok"].sureli_kar == kol["ana"].sureli_kar,
       "sure_yok: süreli stop yok, süreli kâr aynı")
    Da, Ds = KR.Durum(zirve=0.0), KR.Durum(zirve=0.0)
    KR.kaldirac_adim(Da, -0.30 * Da.kalan, 13, kol["ana"])
    KR.kaldirac_adim(Ds, -0.30 * Ds.kalan, 13, kol["sure_yok"])
    ok(Da.bitti and Da.neden == "sureli_stop" and not Ds.bitti, "13 sa −%30: ana süreli stop, sure_yok açık")

    # 28 Eki: stop likidasyon mesafesine kırpılır (3x / maks 3x: likidasyon r −0,5 -> stop −0,35; 5x / maks 10x değişmez)
    ana = kol["ana"]
    k3 = KR.kaldirac_stop_kirp(ana, 3, 3)
    ok(abs(k3.stop - 0.35) < 1e-9, f"3x/maks 3x stop 0,35 ({k3.stop})")
    ok(KR.kaldirac_stop_kirp(ana, 5, 10).stop == ana.stop, "5x/maks 10x stop aynı (likidasyon −0,75)")
    ok(KR.kaldirac_stop_kirp(kol["ayna_saf"], 3, 3).stop == kol["ayna_saf"].stop, "ayna_saf kırpılmaz")
    ok(KR.kaldirac_stop_kirp(kol["stop30"], 3, 3).stop == 0.30, "stop30 zaten içeride")
    D = KR.Durum(zirve=0.0)
    e = KR.kaldirac_adim(D, -0.40, 1, k3)
    ok(D.bitti and D.neden == "stop" and e[0][0] == "stop", "3x/maks 3x −%40: likidasyondan önce stop")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
