"""28 Kas: SPOT CEPLERİ (etre2/spot/cep.py) — çekirdek + koşucu cebi, dönem anahtarı, bütçe ve sınırlar. Ağ yok.

 1. cep.aktif kapalıyken masa eskisi gibi (küçük alım elenir, çekirdek tam boy).
 2. Çekirdek: dönem anahtarı kapalıyken boy × cekirdek_kat_kapali, açıkken tam boy.
 3. Koşucu cebi: çekirdeğin elediği sinyal (küçük alım / genç havuz) piyasa değeri + trader puanı süzgecinden geçerse küçük sabit
    boyla açılır, işaretlenir; süzgeçten geçmeyen asıl nedenle elenir; açık / günlük / bütçe sınırları.
 4. Çıkış: koşucu pozisyonu 1,5x'te satmaz, 2x'te yarısını satar; çekirdek 1,5x'te satar.
 5. Dönem göstergesi: genişlik şartı (en iyi 3 token hariç > 0), yeterli gölge, açık kollar anlık değerle, gecikmeli kapanma.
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
sys.path.insert(0, str(KOK / "tests"))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.spot import cep as CEP  # noqa: E402
from etre2.spot.cep import SpotCep  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def masa():
    import test_v3_usdc_risk as T
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "cep.aktif": False})
        m.kasa.baslat("spot")
        m.spot_cep = SpotCep(m)
        oz = {"mcap": 300000.0, "yas": 500.0}
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: dict(oz)
        M = m.spot_masa
        n = [0]

        async def al(mint, usd, puan=70.0, kaynak="zincir-ws"):
            n[0] += 1
            m.fiyat.px.setdefault(mint, 0.001)
            t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
            if puan is not None:
                m.db.x("UPDATE trader SET puan=? WHERE id=?", (puan, t["id"]))
                t["puan"] = puan
            s = T.sinyal(m, t, mint, f"u{n[0]}", usd)
            s["kaynak"] = kaynak
            await M.sinyal(s, t, True)
            return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)), T.poz(m, mint)

        # ---- 1. cep kapalı: eski davranış
        r, p = await al("K0", 500.0)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, f"cep kapalı: küçük alım elenir ({r})")
        r, p0 = await al("B0", 5000.0)
        ok(p0 and abs(p0["maliyet"] - 16.0) < 1e-6, f"cep kapalı: çekirdek tam boy 16 USDC ({p0 and p0['maliyet']})")

        # ---- 2. cep açık, dönem anahtarı kapalı: çekirdek yarım boy
        m.ayar.ayarla({"cep.aktif": True}, "test")
        ok(m.spot_cep.kat_cekirdek() == 0.5 and not m.spot_cep.anahtar("cekirdek"), "anahtar kapalı: çekirdek çarpanı 0,5")
        r, p1 = await al("B1", 5000.0)
        ok(p1 and r["karar_neden"] == "kural_buyuk" and abs(p1["maliyet"] / p0["maliyet"] - 0.5) < 0.03,
           f"anahtar kapalı: çekirdek yarım boy ({p1 and p1['maliyet']})")
        ok('"cep"' not in (p1["durum_json"] or ""), "çekirdek pozisyonu cep etiketi taşımaz")
        m.spot_cep.durum = {"ts": time.time(), "cekirdek": {"acik": True}, "kosucu": {"acik": False}}
        ok(m.spot_cep.kat_cekirdek() == 1.0, "anahtar açık: çekirdek çarpanı 1,0")
        m.spot_cep.durum["ts"] = time.time() - 6 * 3600
        ok(m.spot_cep.kat_cekirdek() == 0.5, "gösterge bayat: anahtar kapalı sayılır (ihtiyatlı boy)")
        m.spot_cep.durum = {}

        # ---- 3. koşucu cebi
        r, pk = await al("K1", 500.0)
        ok(r["karar"] == "acildi" and r["karar_neden"] == "cep_kosucu" and pk, f"küçük alım + yüksek puan + küçük piyasa değeri: cep girişi ({r})")
        ok('"cep": "kosucu"' in (pk["durum_json"] or ""), "pozisyon koşucu cebi olarak işaretli")
        ok(pk["maliyet"] <= 2.0 + 1e-9 and pk["maliyet"] < p1["maliyet"] / 3, f"cep boyu çok küçük (taban {pk['maliyet']} USDC)")
        r, p = await al("K2", 500.0, puan=50.0)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, f"puan düşük: cep değil, asıl neden ({r})")
        r, p = await al("K3", 500.0, puan=None)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, "puanı olmayan trader: cep değil")
        r, p = await al("K4", 50.0)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, "alım 100 $'ın altında: cep değil")
        r, p = await al("K5", 500.0, kaynak="zincir-pump")
        ok(p is None and r["karar_neden"] in ("kucuk_alim", "pump_kaynak"), f"pump akışı kaynağı: cep değil ({r})")
        oz["mcap"] = 2_000_000.0
        r, p = await al("K6", 500.0)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, "piyasa değeri aralık dışı: cep değil")
        oz.pop("mcap")
        r, p = await al("K7", 500.0)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, "piyasa değeri bilinmiyor: cep değil")
        oz["mcap"] = 300000.0
        # büyük alım, çekirdek genç havuz diye eler -> cep alır
        m.ayar.ayarla({"spot.kopya_min_yas_sa": 168.0}, "test")
        oz["yas"] = 5.0
        r, pg = await al("K8", 5000.0)
        ok(r["karar_neden"] == "cep_kosucu" and pg and pg["maliyet"] <= 2.0 + 1e-9, f"çekirdeğin 'genç havuz' elemesi cebe düşer ({r})")
        r, p = await al("K9", 5000.0, puan=50.0)
        ok(r["karar_neden"] == "genc_havuz" and p is None, f"cep süzgecinden geçmeyen genç havuz: asıl nedenle elenir ({r})")
        # sınırlar (tohum: aynı anda 3, günde 3)
        r, p = await al("K10", 500.0)
        ok(r["karar_neden"] == "cep_kosucu" and p, "üçüncü cep pozisyonu açılır")
        r, p = await al("K11", 500.0)
        ok(r["karar_neden"] == "cep_dolu" and p is None, f"aynı anda en çok 3 (tohum) ({r})")
        m.ayar.ayarla({"cep.kosucu_maks_acik_tohum": 9}, "test")
        r, p = await al("K12", 500.0)
        ok(r["karar_neden"] == "cep_gunluk" and p is None, f"24 saatte en çok 3 giriş (tohum) ({r})")
        b = m.spot_cep.butce()
        ok(b["acik"] == 3 and b["gun"] == 3 and b["kapanan"] == 0, f"cep sayaçları ({b})")
        # anahtar açılınca sınırlar ve boy büyür
        m.spot_cep.durum = {"ts": time.time(), "cekirdek": {"acik": False}, "kosucu": {"acik": True}}
        r, pa = await al("K13", 500.0)
        ok(r["karar_neden"] == "cep_kosucu" and pa and pa["maliyet"] > pk["maliyet"] * 1.3,
           f"koşucu anahtarı açık: sınır 5 / gün 6, boy %1,5 ({pa and pa['maliyet']})")
        # bütçe
        m.db.x("UPDATE pozisyon SET durum='kapali', pnl=-0.2, kapanis_ts=? WHERE id=?", (time.time(), pk["id"]))
        r, p = await al("K14", 500.0)
        ok(r["karar_neden"] == "cep_butce" and p is None, f"bütçe (−0,15) aşıldı: cep durur ({r})")
        await al("K15", 500.0)
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Koşucu cebi durdu%'", (), 0) == 1, "durma olayı bir kez yazılır")
        m.ayar.ayarla({"cep.kosucu_bas_ts": time.time() + 1}, "test")
        ok(m.spot_cep.butce()["net"] == 0, "bütçe dönemi bugüne çekilince sayaç sıfırlanır")
        m.ayar.ayarla({"cep.kosucu_aktif": False, "cep.kosucu_iyi_piyasa": False, "cep.kosucu_bas_ts": 0.0}, "test")
        r, p = await al("K16", 500.0)
        ok(r["karar_neden"] == "kucuk_alim" and p is None, "kosucu_aktif kapalı (iyi piyasa modu kapalı): küçük alım elenir")
        # 2 Ara: elle kapalı ama gösterge açık (iyi piyasa) -> cep yine aday olur
        m.ayar.ayarla({"cep.kosucu_iyi_piyasa": True}, "test")
        r, p = await al("K17", 500.0)
        ok(r["karar_neden"] != "kucuk_alim" and m.spot_cep.kosucu_acik(), f"iyi piyasa: gösterge açıkken kapalı koşucu da aday ({r})")

        # ---- 4. çıkış kuralı: çekirdek 1,5x'te satar, koşucu satmaz; koşucu 2x'te yarısını satar
        ok(KR.spot_kural_cep(KR.spot_kural(m.ayar), "kosucu") is not None and KR.spot_kural_cep(KR.spot_kural(m.ayar), "kosucu").ana_x
           == KR.spot_kural(m.ayar).ana_x, "29 Kas: varsayılanda koşucu cebi çekirdek kuralla çıkar")
        m.ayar.ayarla({"cep.kosucu_cikis_2x": True}, "test")
        K = KR.spot_kural(m.ayar)
        Kk = KR.spot_kural_cep(K, "kosucu")
        ok(Kk.ana_x == 2.0 and Kk.ana_oran == 0.5 and Kk.sureli_kar == () and Kk.stop == K.stop and KR.spot_kural_cep(K, None) is K,
           "koşucu çıkışı: ana para 2x'te yarım, süreli kâr yok, stop aynı")
        for mint in ("B1", "K8"):
            m.fiyat.px[mint] = 0.0016
        await M.izle()
        b1, k8 = T.poz(m, "B1"), T.poz(m, "K8")
        ok(b1["kalan"] < b1["miktar"] * 0.5 and b1["ana_para"], f"çekirdek x1,6'da ana parayı aldı (kalan {b1['kalan'] / b1['miktar']:.2f})")
        ok(abs(k8["kalan"] - k8["miktar"]) < 1e-9 and not k8["ana_para"], "koşucu x1,6'da satmadı")
        m.fiyat.px["K8"] = 0.0021
        await M.izle()
        k8 = T.poz(m, "K8")
        ok(abs(k8["kalan"] / k8["miktar"] - 0.5) < 0.02 and k8["ana_para"], f"koşucu x2,1'de yarısını sattı (kalan {k8['kalan'] / k8['miktar']:.2f})")
        m.db.kapat()


def gosterge():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        A = Ayar(Path(td) / "s.json")
        C, sp = dict(A["cep"]), dict(A["spot"])
        C.update(kosucu_min_n=20, kosucu_min_tok=8, cekirdek_min_n=10, cekirdek_min_tok=4)
        dbp = Path(td) / "g.db"
        DB(dbp, SEMA).c.close()
        c = sqlite3.connect(dbp)
        now = time.time()
        n = [0]

        def golge(tok, sonuc, usd=500.0, lik=50000.0, mcap=300000.0, puan=70.0, kaynak="zincir-ws", yas_gun=1.0, acik_x=None):
            n[0] += 1
            ts = now - yas_gun * 86400
            c.execute("INSERT INTO sinyal (id, uid, taraf, trader_id, ts, yon, varlik, usd, kaynak) VALUES (?,?,?,?,?,?,?,?,?)",
                      (n[0], f"g{n[0]}", "spot", 1, ts, "buy", tok, usd, kaynak))
            dj = {"lik": lik, "ausd": usd, "fk": "dex", "jx": 1.0, "oz": {"mcap": mcap, "puan": puan},
                  "kollar": {"kopya": KR.Durum().js()} if acik_x is not None else {}}
            pid = c.execute("INSERT INTO pozisyon (taraf, defter, varlik, durum, acilis_ts, sinyal_id, son_x, durum_json) VALUES"
                            " ('spot','lab',?,?,?,?,?,?)", (tok, "acik" if acik_x is not None else "kapali", ts, n[0], acik_x,
                                                           json.dumps(dj))).lastrowid
            if acik_x is None:
                c.execute("INSERT INTO lab_sonuc (pozisyon_id, taraf, trader_id, kol, sonuc, acilis_ts, cikis_ts) VALUES (?,?,?,?,?,?,?)",
                          (pid, "spot", 1, "kopya", sonuc, ts, ts + 60))

        # geniş artı: 12 token × 2 gölge, hepsi +%5
        for i in range(12):
            golge(f"T{i}", 0.05)
            golge(f"T{i}", 0.05)
        # süzgeç dışı (sayılmaz): düşük puan, büyük piyasa değeri, pump kaynağı, pencere dışı, küçük alım
        golge("X1", -0.9, puan=40.0)
        golge("X2", -0.9, mcap=5e6)
        golge("X3", -0.9, kaynak="zincir-pump")
        golge("X4", -0.9, yas_gun=9.0)
        golge("X5", -0.9, usd=50.0)
        c.commit()
        g = CEP.gosterge_hesapla(dbp, C, sp, simdi=now)
        k = g["kosucu"]
        ok(k["n"] == 24 and k["tok"] == 12 and abs(k["ort"] - 0.05) < 1e-9 and k["acik"], f"geniş artı: koşucu anahtarı açık ({k})")
        ok(g["cekirdek"]["n"] == 0 and not g["cekirdek"]["acik"], "çekirdek kümesinde gölge yok: kapalı")
        # tek token şansı: 21 gölge −%5, bir tokenin 3 gölgesi +%300 -> ortalama artı ama en iyi 3 token hariç eksi -> kapalı
        c.execute("UPDATE lab_sonuc SET sonuc=-0.05")
        c.execute("UPDATE lab_sonuc SET sonuc=3.0 WHERE pozisyon_id IN (SELECT id FROM pozisyon WHERE varlik='T0')")
        golge("T0", 3.0)
        c.commit()
        g2 = CEP.gosterge_hesapla(dbp, C, sp, simdi=now)
        k = g2["kosucu"]
        ok(k["ort"] > 0 and k["haric3"] < 0 and not k["acik"], f"tek tokenin şansı anahtarı açmaz ({k})")
        # önceden açıksa: ortalama artıda kaldıkça açık kalır (gecikmeli kapanma), ortalama eksiye inince kapanır
        g3 = CEP.gosterge_hesapla(dbp, C, sp, onceki=g, simdi=now)
        ok(g3["kosucu"]["acik"], "açık anahtar, ortalama artıdayken açık kalır")
        c.execute("UPDATE lab_sonuc SET sonuc=-0.05")
        c.commit()
        ok(not CEP.gosterge_hesapla(dbp, C, sp, onceki=g, simdi=now)["kosucu"]["acik"], "ortalama eksiye inince kapanır")
        # yetersiz gölge: artı olsa da açılmaz
        C2 = {**C, "kosucu_min_n": 500}
        c.execute("UPDATE lab_sonuc SET sonuc=0.05")
        c.commit()
        ok(not CEP.gosterge_hesapla(dbp, C2, sp, simdi=now)["kosucu"]["acik"], "gölge sayısı yetersiz: açılmaz")
        # açık kol anlık değerle sayılır (x1,5 -> +%50 − maliyet)
        once = CEP.gosterge_hesapla(dbp, C, sp, simdi=now)["kosucu"]
        golge("T20", 0.0, acik_x=1.5)
        c.commit()
        sonra = CEP.gosterge_hesapla(dbp, C, sp, simdi=now)["kosucu"]
        ok(sonra["n"] == once["n"] + 1 and sonra["ort"] > once["ort"], f"açık kol anlık değerle sayıldı ({once['n']} -> {sonra['n']})")
        # çekirdek kümesi: alım ≥ 3000 $, likidite 30k–1M
        for i in range(6):
            golge(f"C{i}", 0.04, usd=4000.0, mcap=5e6, puan=40.0)
            golge(f"C{i}", 0.04, usd=4000.0, mcap=5e6, puan=40.0)
        golge("C9", -0.9, usd=4000.0, lik=5e6, mcap=5e7)          # 1 M $ üstü likidite: çekirdek kümesi değil
        c.commit()
        g4 = CEP.gosterge_hesapla(dbp, C, sp, simdi=now)
        ok(g4["cekirdek"]["n"] == 12 and g4["cekirdek"]["acik"], f"çekirdek kümesi artıda ve geniş: anahtar açık ({g4['cekirdek']})")
        c.close()

        # SpotCep.guncelle: durum yazılır, anahtar değişimi olay üretir
        class Mm:
            pass
        m = Mm()
        m.ayar = A
        A.ayarla({"cep.kosucu_min_n": 20, "cep.kosucu_min_tok": 8, "cep.cekirdek_min_n": 10, "cep.cekirdek_min_tok": 4}, "test")
        m.db = DB(dbp, SEMA)
        sc = SpotCep(m)
        asyncio.run(sc.guncelle())
        ok(sc.anahtar("kosucu") and sc.anahtar("cekirdek") and sc.kat_cekirdek() == 1.0, "güncelleme sonrası iki anahtar açık")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%dönem anahtarı AÇILDI%'", (), 0) == 2, "anahtar değişimi olay yazar")
        asyncio.run(sc.guncelle())
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%dönem anahtarı%'", (), 0) == 2, "değişmeyen anahtar yeniden olay yazmaz")
        ok(SpotCep(m).anahtar("kosucu"), "durum meta'dan geri yüklenir (yeniden başlatma)")
        oz = sc.ozet()
        ok(oz["aktif"] and oz["kosucu"]["anahtar"] and "butce" in oz["kosucu"] and oz["cekirdek"]["kat"] == 1.0, f"sağlık özeti ({list(oz)})")
        m.db.kapat()


def dusus():
    """28 Kas: düşüş ölçüsü para giriş / çıkışından arındırılır (çekim 'düşüş' sayılıp boyu yarılamasın; yatırma düşüşü gizlemesin)."""
    import test_v3_usdc_risk as T
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, T.USDC_AYAR)
        m.kasa.baslat("spot")                                    # 200 USDC yatırma
        mod = m.kasa.mod("spot")
        t0 = time.time()
        m.db.x("UPDATE kasa_hareket SET ts=? WHERE taraf='spot'", (t0 - 1000,))

        def seri(ts, deger):
            m.db.ekle("kasa_seri", dict(ts=ts, taraf="spot", mod=mod, deger=deger, deger_usd=deger, nakit=deger, acik=0.0, sol_usd=1.0))

        def nakit(v):                                            # kasanın bugünkü değeri: zincir bakiyesi yerine defter (sim)
            m.kasa.ozet = lambda taraf: {"toplam": v, "toplam_usd": v}

        seri(t0 - 900, 200.0)
        seri(t0 - 800, 220.0)                                    # kâr zirvesi +20
        nakit(220.0)
        ok(m.risk._dusus("spot") == 0.0, "zirvede: düşüş 0")
        nakit(198.0)
        d = m.risk._dusus("spot")
        ok(abs(d - 0.10) < 1e-9, f"akış yokken eski formülle aynı: 220 -> 198 = %10 ({d})")
        # 100 çekim (kasa_hareket'te eksi): kasa 120'ye iner ama işlem zararı yok -> düşüş 0
        m.db.ekle("kasa_hareket", dict(ts=t0 - 700, taraf="spot", tur="cekim", sol=-100.0, usd=-100.0, mod=mod))
        seri(t0 - 600, 120.0)
        nakit(120.0)
        d = m.risk._dusus("spot")
        ok(d == 0.0, f"para çekmek düşüş sayılmaz (önceden 1 − 120/220 = %45 çıkar, boy yarılanırdı) ({d})")
        nakit(108.0)                                             # çekimden sonra gerçek 12 zarar: 12 / (108 + 12) = %10
        d = m.risk._dusus("spot")
        ok(abs(d - 0.10) < 1e-9, f"çekimden sonraki gerçek zarar bugünkü kasaya oranlanır ({d})")
        # 500 yatırma gerçek düşüşü gizlemez: kâr/zarar eğrisi zirvesi +20, şimdi +8 -> kayıp 12
        m.db.ekle("kasa_hareket", dict(ts=t0 - 500, taraf="spot", tur="yatirma", sol=500.0, usd=500.0, mod=mod))
        seri(t0 - 400, 608.0)
        nakit(608.0)
        d = m.risk._dusus("spot")
        ok(abs(d - 12.0 / 620.0) < 1e-9, f"para yatırmak düşüşü silmez ama büyüyen kasaya oranlar ({d})")
        m.db.kapat()


asyncio.run(masa())
gosterge()
dusus()
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
