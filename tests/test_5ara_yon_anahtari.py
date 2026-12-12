"""5 Ara: kaldıraç YÖN ANAHTARI (kaldirac/cep.py yon_kat + gosterge_hesapla 'yon'; masa._secim_giris). Ağ yok.
 1. Gösterge: kopyalanan kümenin (seçili + bant) son yon_gun günlük gölgesi yön başına; ortalama ≤ 0 -> kapalı; pencere dışı ve
    etiketsiz gölge sayılmaz; yon_min_n altında kısıt yok.
 2. yon_kat: özellik / cep kapalıyken ve gösterge bayatken 1,0; kapalı yönde yon_kapali_kat.
 3. Masa: kapalı yönde giriş ATLANMAZ, en küçük emirle açılır (yon_k izi); açık yönde boy değişmez.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_5ara_yon_anahtari.py  (çıkış 0 = geçti)"""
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

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac import cep as KC  # noqa: E402
from etre2.kaldirac.cep import KalCep  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kaldirac.secim import Secim  # noqa: E402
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


def gosterge():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        C = dict(Ayar(Path(td) / "s.json")["kal_cep"])
        C.update(yon_min_n=5)
        dbp = Path(td) / "g.db"
        DB(dbp, SEMA).c.close()
        c = sqlite3.connect(dbp)
        now = time.time()

        def golge(coin, yon, fiyat_getiri, secili=1, sb=0, lev=3.0, yas_gun=1.0):
            ts = now - yas_gun * 86400
            pid = c.execute("INSERT INTO pozisyon (taraf, defter, varlik, yon, durum, acilis_ts, kaldirac, giris_fiyat, son_fiyat, durum_json)"
                            " VALUES ('kaldirac','lab',?,?,'kapali',?,?,100,100,?)",
                            (coin, yon, ts, lev, json.dumps({"secili": secili, "sb": sb, "kollar": {}}))).lastrowid
            c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                      (pid, "kaldirac", 1, "ana", fiyat_getiri * lev, ts, ts + 60))

        for i in range(10):
            golge(f"S{i}", "short", 0.02)
        for i in range(6):
            golge(f"L{i}", "long", -0.025)
        for i in range(10):
            golge(f"E{i}", "long", 0.20, yas_gun=6.0)             # 7 günlük gösterge penceresinde ama 5 günlük yön penceresinin dışında
        for i in range(10):
            golge(f"X{i}", "long", 0.20, secili=0, sb=0)          # etiketsiz (kopyalanmayan trader): sayılmaz
        c.commit()
        y = KC.gosterge_hesapla(dbp, C, simdi=now)["yon"]
        ok(y["gun"] == 5.0 and y["long"]["n"] == 6 and y["short"]["n"] == 10, f"yalnız pencere içi ve etiketli gölge sayılır ({y})")
        ok(y["long"]["acik"] is False and abs(y["long"]["ort"] + 0.025) < 1e-9, "long ortalaması eksi: kapalı")
        ok(y["short"]["acik"] is True and y["short"]["ort"] > 0, "short ortalaması artı: açık")
        golge("B0", "long", -0.05, secili=0, sb=1)                # bant kümesi de sayılır
        c.commit()
        ok(KC.gosterge_hesapla(dbp, C, simdi=now)["yon"]["long"]["n"] == 7, "bant gölgesi yön penceresine girer")
        ok(KC.gosterge_hesapla(dbp, {**C, "yon_min_n": 30}, simdi=now)["yon"]["long"]["acik"] is True, "yeterli gölge yok: kısıt yok (açık)")
        ok(KC.gosterge_hesapla(dbp, {**C, "yon_gun": 7.0}, simdi=now)["yon"]["long"]["acik"] is True, "pencere 7 gün: eski kârlı long'lar girer, açık")
        c.execute("UPDATE lab_sonuc SET sonuc=0.03 WHERE pozisyon_id IN (SELECT id FROM pozisyon WHERE yon='long' AND varlik LIKE 'L%')")
        c.execute("UPDATE lab_sonuc SET sonuc=0.03 WHERE pozisyon_id IN (SELECT id FROM pozisyon WHERE varlik='B0')")
        c.commit()
        ok(KC.gosterge_hesapla(dbp, C, simdi=now)["yon"]["long"]["acik"] is True, "ortalama artıya dönünce kendiliğinden açılır")
        c.close()


class HL:
    async def mid(self, coin):
        return 100.0


class Fiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "settings.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat, self.hl, self.hl_meta = Fiyat(), HL(), {}
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.dolum = Dolum()
        self.kal_masa = KaldiracMasa(self)
        self.kal_secim = Secim(self)
        self.kal_cep = KalCep(self)

    def kadro_sonuc(self, *a):
        pass

    def kadro_lab_sonuc(self, *a):
        pass


async def masa():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=20.0, usd=2000.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.secim_ana": True, "kaldirac.trader_kopya": False, "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99,
                       "boyut.trader_maks_oran": 1.0, "kaldirac.secim_min_trader_usd": 0.0, "kaldirac.secim_min_hesap_usd": 0.0,
                       "kaldirac.secim_maks_poz": 10, "kaldirac.secim_net": 8, "kaldirac.maks_marj_oran": 0.0,
                       "kal_cep.cekirdek_poz_kat_kapali": 1.0, "kal_cep.cekirdek_net_kapali": 8}, "test")
        m.kayit.ekle("kaldirac", "0xaaa", "a", None, "hl")
        ta = m.kayit.liste("kaldirac")[0]
        S = m.kal_secim
        S.secilen, S.bant, S.coinler = {"0xaaa"}, set(), {f"C{i}" for i in range(20)}
        kc, A = m.kal_cep, m.kal_masa
        sayac = [0]

        async def ac(coin, yon):
            sayac[0] += 1
            sid = m.db.ekle("sinyal", dict(uid=f"k{sayac[0]}", taraf="kaldirac", trader_id=ta["id"], ts=time.time(), alinan_ts=time.time(),
                                           yon="buy", varlik="X", sembol="X", usd=1.0))
            await A.olay({"eylem": "open", "coin": coin, "yon": yon, "ts": time.time(), "giris": 100.0, "px": 100.0, "kaldirac": 10,
                          "once": 0.0, "sonra": 5.0 if yon == "long" else -5.0}, ta, sid)
            p = m.db.one("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND varlik=? ORDER BY id DESC LIMIT 1", (coin,))
            return p, m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (sid,))

        now = time.time()
        kc.durum = {"ts": now, "gun": 7.0, "yon": {"gun": 5.0, "long": {"n": 200, "ort": -0.004, "acik": False},
                                                   "short": {"n": 200, "ort": 0.003, "acik": True}}}
        # ---- yon_kat
        ok(m.ayar.get("kal_cep.yon_aktif") is False and kc.yon_kat("long") == 1.0, "varsayılan kapalı: çarpan 1")
        p0, _ = await ac("C0", "long")
        ok(p0 and p0["durum"] == "acik" and "yon_k" not in json.loads(p0["durum_json"]), "özellik kapalı: long tam boy")
        m.ayar.ayarla({"kal_cep.yon_aktif": True}, "test")
        ok(kc.yon_kat("long") == 0.25 and kc.yon_kat("short") == 1.0, "kapalı yön 0,25; açık yön 1,0")
        kc.durum["ts"] = now - 10 * 3600
        ok(kc.yon_kat("long") == 1.0, "gösterge bayat: kısıt yok")
        kc.durum["ts"] = now
        m.ayar.ayarla({"kal_cep.aktif": False}, "test")
        ok(kc.yon_kat("long") == 1.0, "kal_cep kapalı: kısıt yok")
        m.ayar.ayarla({"kal_cep.aktif": True}, "test")
        del kc.durum["yon"]
        ok(kc.yon_kat("long") == 1.0, "eski gösterge kaydı (yon alanı yok): kısıt yok")
        kc.durum["yon"] = {"gun": 5.0, "long": {"n": 200, "ort": -0.004, "acik": False}, "short": {"n": 200, "ort": 0.003, "acik": True}}

        # ---- masa: kapalı yönde en küçük emir, açık yönde tam boy
        p1, k1 = await ac("C1", "long")
        ok(p1 and p1["durum"] == "acik", f"kapalı yönde giriş atlanmaz ({k1})")
        mn = float(m.ayar.get("kaldirac.min_notional_usd"))
        ok(json.loads(p1["durum_json"]).get("yon_k") == 1, "pozisyonda yon_k izi")
        ok(p1["notional"] < p0["notional"] * 0.6 and p1["notional"] >= mn - 1e-6,
           f"kapalı yön: boy küçüldü, en küçük emrin altına inmedi ({p1['notional']:.2f} $ / tam {p0['notional']:.2f} $ / en küçük {mn:g} $)")
        p2, _ = await ac("C2", "short")
        ok(p2 and abs(p2["notional"] - p0["notional"]) < 0.02 * p0["notional"] and "yon_k" not in json.loads(p2["durum_json"]),
           f"açık yön: tam boy ({p2['notional']:.2f} $)")
        # küçük kasada küçülen hedef en küçük emre oturur, 'boy_sisme' ile atlanmaz
        m.ayar.ayarla({"kal_cep.yon_kapali_kat": 0.05}, "test")
        p3, k3 = await ac("C3", "long")
        ok(p3 and p3["durum"] == "acik" and abs(p3["notional"] - mn) < 0.5, f"çok küçük çarpan: en küçük emirle açılır ({k3}; {p3['notional'] if p3 else None})")
        oz = kc.ozet()["yon"]
        ok(oz["aktif"] and oz["long"]["acik"] is False and oz["long"]["kat"] == 0.05 and oz["short"]["kat"] == 1.0, "özet: yön durumu ve çarpanlar")
        m.db.kapat()


gosterge()
asyncio.run(masa())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
