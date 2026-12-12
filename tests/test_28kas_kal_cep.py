"""28 Kas: KALDIRAÇ CEPLERİ (etre2/kaldirac/cep.py) — çekirdek (seçimli kopya) + bant, dönem anahtarı. Ağ yok.

 1. kal_cep.aktif kapalıyken sınırlar ayardaki gibi; açık + anahtar kapalıyken pozisyon sayısı ve net yön sınırı daralır, teminat aynı.
 2. Bant cebi: eşik altı trader yalnız cebin anahtarı açıkken kopyalanır; sayı sınırı ve bütçe; pozisyon işaretlenir.
 3. Seçim: bant kümesi (bant_alt < ortalama ≤ eşik) ayrılır; gölge 'sb' etiketi alır.
 4. Gösterge: yön dengeli ortalama (piyasa yönü anahtarı açmaz), genişlik (en iyi 3 coin hariç), yeterli gölge, açık kollar.
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac import cep as KC  # noqa: E402
from etre2.kaldirac.cep import KalCep  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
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


class HL:
    def __init__(self):
        self.px, self.mids, self.mids_ts = {}, {}, time.time()

    async def mid(self, coin):
        return self.px.get(coin, 100.0)

    async def tum_mid(self):
        return self.mids


class Fiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "settings.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = Fiyat()
        self.hl = HL()
        self.hl_meta = {}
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


def olay(coin, yon, sonra=None):
    return {"eylem": "open", "coin": coin, "yon": yon, "ts": time.time(), "giris": 100.0, "px": 100.0, "kaldirac": 10,
            "once": 0.0, "sonra": (5.0 if yon == "long" else -5.0) if sonra is None else sonra}


async def masa():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=20.0, usd=2000.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.secim_ana": True, "kaldirac.trader_kopya": False, "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99,
                       "boyut.trader_maks_oran": 1.0, "kaldirac.secim_min_trader_usd": 0.0, "kaldirac.secim_min_hesap_usd": 0.0,
                       "kaldirac.secim_maks_poz": 10, "kaldirac.secim_net": 8, "kaldirac.maks_marj_oran": 0.0,
                       "kal_cep.aktif": False}, "test")
        m.kayit.ekle("kaldirac", "0xaaa", "a", None, "hl")
        m.kayit.ekle("kaldirac", "0xbbb", "b", None, "hl")
        ta, tb = sorted(m.kayit.liste("kaldirac"), key=lambda t: t["kimlik"])
        coinler = [f"C{i}" for i in range(20)]
        S = m.kal_secim
        S.secilen, S.bant, S.coinler = {"0xaaa"}, {"0xbbb"}, set(coinler)
        kc = m.kal_cep
        A = m.kal_masa

        def neden(sid):
            return (m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (sid,)) or {}).get("karar_neden")

        sayac = [0]

        def sinyal():
            sayac[0] += 1
            return m.db.ekle("sinyal", dict(uid=f"k{sayac[0]}", taraf="kaldirac", trader_id=ta["id"], ts=time.time(),
                                            alinan_ts=time.time(), yon="buy", varlik="X", sembol="X", usd=1.0))

        # ---- 1. cep kapalı: sınırlar ayardaki gibi (10 pozisyon, net 8)
        ok(kc.poz_siniri(10) == 10 and kc.net_siniri(8) == 8, "kal_cep kapalı: sınırlar ayardaki gibi")
        for i in range(6):
            await A.olay(olay(f"C{i}", "long"), ta, sinyal())
        ok(len(A.acik()) == 6, f"cep kapalı: 6 long açılır (net 6 ≤ 8) ({len(A.acik())})")
        marj0 = A.acik()[0]["maliyet"]
        # cep açık, anahtar kapalı: net sınırı 4 -> yeni long girilmez, short girilir
        m.ayar.ayarla({"kal_cep.aktif": True}, "test")
        ok(kc.poz_siniri(10) == 6 and kc.net_siniri(8) == 4 and not kc.anahtar("cekirdek"), "anahtar kapalı: sınır 10 × 0,6 = 6, net 4")
        sid = sinyal()
        await A.olay(olay("C6", "short"), ta, sid)
        ok(neden(sid) == "secim_siniri" and len(A.acik()) == 6, f"anahtar kapalı: 6 açıkken yenisi girilmez ({neden(sid)})")
        m.ayar.ayarla({"kal_cep.cekirdek_poz_kat_kapali": 1.0}, "test")
        sid = sinyal()
        await A.olay(olay("C6", "long"), ta, sid)
        ok(neden(sid) == "net_siniri", f"anahtar kapalı: net +6 iken yeni long net sınırına (4) takılır ({neden(sid)})")
        sid = sinyal()
        await A.olay(olay("C7", "short"), ta, sid)
        p7 = next((p for p in A.acik() if p["varlik"] == "C7"), None)
        ok(p7 is not None and abs(p7["maliyet"] / marj0 - 1) < 0.02, f"net'i azaltan yön girilir; teminat aynı (boy değişmez) ({p7 and p7['maliyet']} / {marj0})")
        # anahtar açık: ayardaki sınırlar
        kc.durum = {"ts": time.time(), "cekirdek": {"acik": True}, "bant": {"acik": False}}
        ok(kc.poz_siniri(10) == 10 and kc.net_siniri(8) == 8, "anahtar açık: sınırlar ayardaki gibi")
        sid = sinyal()
        await A.olay(olay("C8", "long"), ta, sid)
        ok(any(p["varlik"] == "C8" for p in A.acik()), "anahtar açık: long yeniden girilir")
        kc.durum["ts"] = time.time() - 6 * 3600
        ok(kc.net_siniri(8) == 4, "gösterge bayat: anahtar kapalı sayılır")

        # ---- 2. bant cebi
        kc.durum = {"ts": time.time(), "cekirdek": {"acik": True}, "bant": {"acik": False}}
        m.ayar.ayarla({"kaldirac.secim_maks_poz": 20, "kaldirac.secim_net": 20}, "test")
        n0 = len(A.acik())
        await A.olay(olay("C10", "short"), tb, sinyal())
        ok(len(A.acik()) == n0 and kc.say.get("bant_kapali") == 1, "bant anahtarı kapalı: eşik altı trader kopyalanmaz")
        kc.durum["bant"] = {"acik": True}
        await A.olay(olay("C10", "short"), tb, sinyal())
        pb = next((p for p in A.acik() if p["varlik"] == "C10"), None)
        ok(pb is not None and '"cep": "bant"' in (pb["durum_json"] or "") and '"secim": 1' in (pb["durum_json"] or ""),
           "bant anahtarı açık: girilir ve işaretlenir")
        ok(pb["maliyet"] <= marj0 * 1.02, f"bant boyu çekirdek tabanını aşmaz (güçlü katı yok) ({pb['maliyet']} / {marj0})")
        await A.olay(olay("C11", "short"), tb, sinyal())
        await A.olay(olay("C12", "short"), tb, sinyal())
        sid = sinyal()
        await A.olay(olay("C13", "short"), tb, sid)
        ok(neden(sid) == "bant_dolu" and kc.butce()["acik"] == 3, f"bant: aynı anda en çok 3 ({neden(sid)}, {kc.butce()})")
        m.db.x("UPDATE pozisyon SET durum='kapali', pnl=-7.0, kapanis_ts=? WHERE id=?", (time.time(), pb["id"]))
        sid = sinyal()
        await A.olay(olay("C13", "short"), tb, sid)
        ok(neden(sid) == "bant_butce", f"bant bütçesi (−6 $) aşıldı: cep durur ({neden(sid)})")
        await A.olay(olay("C14", "short"), tb, sinyal())
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Kaldıraç bant cebi durdu%'", (), 0) == 1, "durma olayı bir kez")
        m.ayar.ayarla({"kal_cep.bant_aktif": False}, "test")
        n0 = len(A.acik())
        await A.olay(olay("C15", "short"), tb, sinyal())
        ok(len(A.acik()) == n0, "bant_aktif kapalı: eşik altı trader hiç değerlendirilmez")
        ok(S.uygun(ta, "C1") and not S.uygun(tb, "C1") and S.uygun_bant(tb, "C1") and not S.uygun_bant(ta, "C1"), "uygun / uygun_bant ayrımı")

        # ---- 3. gölge etiketi
        lab = KaldiracLab(m)
        await lab._ac({"coin": "C16", "yon": "long", "kaldirac": 3, "giris": 100.0, "ts": time.time()}, tb, 0)
        await lab._ac({"coin": "C17", "yon": "long", "kaldirac": 3, "giris": 100.0, "ts": time.time()}, ta, 0)
        dj = {r["varlik"]: json.loads(r["durum_json"]) for r in m.db.q("SELECT varlik, durum_json FROM pozisyon WHERE defter='lab'")}
        ok(dj["C16"]["sb"] == 1 and dj["C16"]["secili"] == 0 and dj["C17"]["sb"] == 0 and dj["C17"]["secili"] == 1, "gölgede 'sb' / 'secili' etiketi")
        m.db.kapat()


def gosterge():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        A = Ayar(Path(td) / "s.json")
        C = dict(A["kal_cep"])
        C.update(cekirdek_min_n=20, cekirdek_min_coin=6, bant_min_n=10, bant_min_coin=4)
        dbp = Path(td) / "g.db"
        DB(dbp, SEMA).c.close()
        c = sqlite3.connect(dbp)
        now = time.time()

        def golge(coin, yon, fiyat_getiri, secili=1, sb=0, lev=3.0, yas_gun=1.0, acik_fiyat=None):
            ts = now - yas_gun * 86400
            dj = {"secili": secili, "sb": sb, "fnd": 0.0, "kollar": {"ana": KR.Durum(zirve=0.0).js()} if acik_fiyat else {}}
            pid = c.execute("INSERT INTO pozisyon (taraf, defter, varlik, yon, durum, acilis_ts, kaldirac, giris_fiyat, son_fiyat, durum_json)"
                            " VALUES ('kaldirac','lab',?,?,?,?,?,?,?,?)", (coin, yon, "acik" if acik_fiyat else "kapali", ts, lev, 100.0,
                                                                         acik_fiyat or 100.0, json.dumps(dj))).lastrowid
            if not acik_fiyat:
                c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                          (pid, "kaldirac", 1, "ana", fiyat_getiri * lev, ts, ts + 60))

        # piyasa düşüyor: short'lar +%2, long'lar −%2,5 -> ham ortalama artı (short çok) ama yön dengeli eksi -> KAPALI
        for i in range(10):
            golge(f"S{i}", "short", 0.02)
            golge(f"S{i}", "short", 0.02)
        for i in range(6):
            golge(f"L{i}", "long", -0.025)
        c.commit()
        g = KC.gosterge_hesapla(dbp, C, simdi=now)["cekirdek"]
        ok(g["n"] == 26 and g["ort"] > 0 and g["dengeli"] < 0 and not g["acik"], f"piyasa yönü anahtarı açmaz: ham ort artı, yön dengeli eksi ({g})")
        # iki yön de artıda ve geniş -> AÇIK
        c.execute("UPDATE lab_sonuc SET sonuc=0.01*3 WHERE pozisyon_id IN (SELECT id FROM pozisyon WHERE yon='long')")
        c.commit()
        g1 = KC.gosterge_hesapla(dbp, C, simdi=now)
        ok(g1["cekirdek"]["acik"] and abs(g1["cekirdek"]["dengeli"] - 0.015) < 1e-9, f"iki yön de artıda, geniş: açık ({g1['cekirdek']})")
        # tek coin şansı: hepsi hafif eksi, bir coin çok artı -> dengeli artı olsa da en iyi 3 coin hariç eksi -> KAPALI
        c.execute("UPDATE lab_sonuc SET sonuc=-0.002*3")
        c.execute("UPDATE lab_sonuc SET sonuc=0.4*3 WHERE pozisyon_id IN (SELECT id FROM pozisyon WHERE varlik IN ('S0','L0'))")
        c.commit()
        g2 = KC.gosterge_hesapla(dbp, C, simdi=now)["cekirdek"]
        ok(g2["dengeli"] > 0 and g2["haric3"] < 0 and not g2["acik"], f"birkaç coinin şansı anahtarı açmaz ({g2})")
        ok(KC.gosterge_hesapla(dbp, C, onceki=g1, simdi=now)["cekirdek"]["acik"], "açık anahtar, yön dengeli ortalama artıdayken açık kalır")
        # tek yönlü küme (long yok denecek kadar az): yeterli sayılmaz
        c.execute("UPDATE lab_sonuc SET sonuc=0.01*3")
        c.execute("DELETE FROM lab_sonuc WHERE pozisyon_id IN (SELECT id FROM pozisyon WHERE yon='long' AND varlik<>'L0')")
        c.commit()
        g3 = KC.gosterge_hesapla(dbp, C, simdi=now)["cekirdek"]
        ok(g3["long"] == 1 and not g3["yeter"] and not g3["acik"], f"tek yönlü küme: yetersiz ({g3['long']} long / {g3['short']} short)")
        # bant kümesi ayrı sayılır; açık kol anlık değerle; tahmin piyasası coini dışarıda; pencere dışı dışarıda
        for i in range(6):
            golge(f"B{i}", "long" if i % 2 else "short", 0.01, secili=0, sb=1)
        golge("B9", "long", 0.0, secili=0, sb=1, acik_fiyat=110.0)             # +%10 açık
        golge("#123", "long", 0.5, secili=0, sb=1)
        golge("B8", "long", 0.5, secili=0, sb=1, yas_gun=9.0)
        golge("Z1", "long", 0.5, secili=0, sb=0)                                # etiketsiz: hiçbir cepte değil
        c.commit()
        gb = KC.gosterge_hesapla(dbp, {**C, "bant_min_n": 6, "bant_min_coin": 4}, simdi=now)["bant"]
        ok(gb["n"] == 7 and gb["coin"] == 7 and gb["ort"] > 0.02, f"bant kümesi: 6 kapalı + 1 açık (anlık), diğerleri dışarıda ({gb})")
        c.close()

        class Mm:
            pass
        m = Mm()
        m.ayar = A
        A.ayarla({"kal_cep.bant_min_n": 6, "kal_cep.bant_min_coin": 4}, "test")
        m.db = DB(dbp, SEMA)
        kc = KalCep(m)
        asyncio.run(kc.guncelle())
        ok(kc.anahtar("bant") and not kc.anahtar("cekirdek"), "güncelleme: bant açık, çekirdek kapalı")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Kaldıraç bant cebi: dönem anahtarı AÇILDI%'", (), 0) == 1, "anahtar değişimi olay yazar")
        o = kc.ozet()
        ok(o["cekirdek"]["poz_siniri"] == 6 and o["cekirdek"]["net_siniri"] == 4 and o["bant"]["anahtar"], f"sağlık özeti ({o['cekirdek']})")
        ok(KalCep(m).anahtar("bant"), "durum meta'dan geri yüklenir")
        m.db.kapat()
        c = sqlite3.connect(dbp)
        # 3 Ara: 2 Ara 13:12 öncesi kopyalanan sinyalin ikizi 2x açılmış (trader 5x) -> gölge sonucu yerine GERÇEK sonuç; gerçek yoksa atlanır
        c.execute("DELETE FROM lab_sonuc"); c.execute("DELETE FROM pozisyon")
        t_once, t_sonra = KC.IKIZ_DUZELTME_TS - 3600, KC.IKIZ_DUZELTME_TS + 600

        def ikiz(coin, ts, lab_lev, trader_lev, golge_r, gercek_r=None):
            sid = c.execute("INSERT INTO sinyal (uid, taraf, trader_id, ts, yon, varlik, ekstra) VALUES (?,?,?,?,?,?,?)",
                            (f"u{coin}{ts}", "kaldirac", 1, ts, "open", coin, json.dumps({"kaldirac": trader_lev}))).lastrowid
            pid = c.execute("INSERT INTO pozisyon (taraf, defter, varlik, yon, durum, acilis_ts, kaldirac, giris_fiyat, son_fiyat, sinyal_id, durum_json)"
                            " VALUES ('kaldirac','lab',?,?,?,?,?,?,?,?,?)", (coin, "long", "kapali", ts, lab_lev, 100.0, 100.0, sid,
                                                                           json.dumps({"secili": 1}))).lastrowid
            c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                      (pid, "kaldirac", 1, "ana", golge_r * lab_lev, ts, ts + 60))
            if gercek_r is not None:
                c.execute("INSERT INTO pozisyon (taraf, defter, varlik, yon, durum, acilis_ts, kaldirac, sinyal_id, gercek, pnl, notional)"
                          " VALUES ('kaldirac','ana',?,?,?,?,?,?,1,?,?)", (coin, "long", "kapali", ts, 2.0, sid, gercek_r * 15.0, 15.0))
        ikiz("K1", t_once, 2.0, 5.0, +0.10, gercek_r=-0.06)       # bozuk ikiz +%10, gerçek stop −%6 -> −0,06 sayılır
        ikiz("K2", t_once, 2.0, 5.0, +0.10)                       # bozuk ikiz, gerçek yok -> atlanır
        ikiz("K3", t_once, 5.0, 5.0, +0.03)                       # reddedilen sinyalin ikizi doğru kaldıraçla -> olduğu gibi
        ikiz("K4", t_once, 2.0, 2.0, +0.02)                       # trader zaten 2x -> bozuk değil
        ikiz("K5", t_sonra, 2.0, 5.0, +0.04)                      # düzeltmeden SONRA (coin tavanı 2x olabilir) -> olduğu gibi
        c.commit()
        gk = KC.gosterge_hesapla(dbp, C, simdi=KC.IKIZ_DUZELTME_TS + 3600)["cekirdek"]
        ok(gk["n"] == 4 and abs(gk["ort"] - (-0.06 + 0.03 + 0.02 + 0.04) / 4) < 1e-9, f"hatalı 2x ikiz yerine gerçek sonuç, gerçeksiz olan atlanır ({gk})")
        c.close()


if __name__ == "__main__":          # 28 Kas: test_28kas_ters_don.py kurulum sınıflarını içe aktarır
    asyncio.run(masa())
    gosterge()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)
