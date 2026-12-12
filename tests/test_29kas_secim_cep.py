"""29 Kas: SPOT SEÇİM CEBİ (etre2/spot/cep.py) — trader alım büyüklüğüne göre değil, kendi ölçülmüş kopya getirisine göre seçilir. Ağ yok.

 1. secim_hesapla: token başına ilk sinyalin 'kopya' sonucu; en az N token, ortalama > eşik VE en iyi token hariç > 0; pump kaynağı
    ve küçük alımlar sayılmaz; tek tokenin şansı seçtirmez.
 2. Masa: seçili trader'ın çekirdeğin elediği küçük alımı cebe girer (puan / piyasa değeri / kalabalık şartı aranmaz), işaretlenir,
    cep boyuyla açılır, çıkış ÇEKİRDEK kuraldır (29 Kas ölçümü). Seçili olmayan trader aynı alımda elenir.
 3. Sınırlar: günlük giriş sınırı, pump kaynağı, 100 $ altı alım, bayat liste (6 saatten eski) -> cep değil.
 4. Kanıt karnesi seçim cebi işlemlerini saymaz.
"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "tests"))

from etre2 import kurallar as KR  # noqa: E402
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


async def kos():
    import test_v3_usdc_risk as T
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "cep.aktif": True, "cep.secim_aktif": True, "cep.secim_min_tok": 8, "cep.secim_min_ort": 0.05,
                     "cep.secim_boy_pct": 2.0, "cep.secim_gunluk": 3, "cep.secim_maks_acik": 6, "cep.secim_min_lik": 0.0, "cep.secim_trader_maks": 0})
        m.kasa.baslat("spot")
        m.spot_cep = SpotCep(m)
        oz = {"mcap": 2_000_000.0, "yas": 1.0}          # koşucu cebinin aralığı DIŞINDA (2 M $), genç havuz
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: dict(oz)
        M = m.spot_masa
        now = time.time()
        n = [0]

        def trader(puan=30.0):
            n[0] += 1
            t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
            m.db.x("UPDATE trader SET puan=? WHERE id=?", (puan, t["id"]))
            t["puan"] = puan
            return t

        # ---- 1. secim_hesapla
        def golge(t, tok, sonuc, usd=300.0, kaynak="zincir-ws", gun_once=3.0):
            n[0] += 1
            ts = now - gun_once * 86400
            sid = m.db.ekle("sinyal", dict(uid=f"g{n[0]}", taraf="spot", trader_id=t["id"], ts=ts, alinan_ts=ts, yon="buy", varlik=tok,
                                           sembol=tok, usd=usd, kaynak=kaynak))
            pid = m.db.ekle("pozisyon", dict(taraf="spot", defter="lab", trader_id=t["id"], varlik=tok, sembol=tok, yon="long", durum="kapali",
                                             acilis_ts=ts, kapanis_ts=ts + 600, sinyal_id=sid, durum_json="{}"))
            m.db.ekle("lab_sonuc", dict(pozisyon_id=pid, taraf="spot", trader_id=t["id"], kol="kopya", sonuc=sonuc, acilis_ts=ts, cikis_ts=ts + 600,
                                        neden="trader_satti", kaynak="canli"))
        tA, tB, tC, tD, tE = trader(), trader(), trader(), trader(), trader()
        for i, s in enumerate((0.4, 0.3, -0.2, 0.25, 0.1, -0.1, 0.5, 0.2)):
            golge(tA, f"A{i}", s)
        golge(tA, "A0", -0.9, gun_once=1.0)                      # aynı tokene SONRAKİ sinyal: sayılmaz (token başına ilk)
        for i, s in enumerate((3.0, -0.1, -0.1, -0.1, -0.1, -0.1, -0.1, -0.1)):
            golge(tB, f"B{i}", s)                                 # tek token taşıyor: en iyisi çıkınca eksi
        for i in range(5):
            golge(tC, f"C{i}", 0.5)                               # 5 token: aday değil
        for i in range(9):
            golge(tD, f"D{i}", -0.15)                             # kaybeden
        for i in range(9):
            golge(tE, f"E{i}", 0.6, kaynak="zincir-pump")         # pump kaynağı: sayılmaz
        for i in range(9):
            golge(tE, f"F{i}", 0.6, usd=50.0)                     # 100 $ altı: sayılmaz
        tG = trader()
        for i in range(9):
            golge(tG, f"G{i}", 0.4)
        m.db.x("UPDATE trader SET durum='cikarildi' WHERE id=?", (tG["id"],))    # izlemeden çıkarılmış: sinyali gelmez
        r = CEP.secim_hesapla(m.db.yol, dict(m.ayar["cep"]))
        sec = r["secilen"]
        ok(str(tG["id"]) not in sec, "izlemeden çıkarılmış trader seçilmez")
        ok(str(tA["id"]) in sec and sec[str(tA["id"])]["n"] == 8, f"kopyası artıda olan trader seçilir, token başına ilk sinyal sayılır ({sec.get(str(tA['id']))})")
        ok(abs(sec[str(tA["id"])]["ort"] - 0.18125) < 1e-3, "seçim ortalaması = token başına ilk sonuçların ortalaması")
        ok(str(tB["id"]) not in sec, "tek tokenin taşıdığı trader seçilmez (en iyi token hariç ≤ 0)")
        ok(str(tC["id"]) not in sec and str(tD["id"]) not in sec, "az tokenli ve kaybeden trader seçilmez")
        ok(str(tE["id"]) not in sec, "pump kaynağı ve 100 $ altı alımlar seçime girmez")
        ok(r["aday"] == 3, f"aday = yeterli tokeni olan trader sayısı ({r['aday']})")

        # ---- 2. masa
        cp = m.spot_cep
        cp.secim_durum = {"ts": now, "gun": 21, "aday": 3, "secilen": {str(tA["id"]): sec[str(tA["id"])]}}

        async def al(t, mint, usd, kaynak="zincir-ws"):
            n[0] += 1
            m.fiyat.px.setdefault(mint, 0.001)
            s = T.sinyal(m, t, mint, f"u{n[0]}", usd)
            s["kaynak"] = kaynak
            await M.sinyal(s, t, True)
            return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)), T.poz(m, mint)
        r0, p0 = await al(tD, "X0", 300.0)
        ok(r0["karar_neden"] == "kucuk_alim" and p0 is None, f"seçili OLMAYAN trader'ın küçük alımı elenir ({r0})")
        r1, p1 = await al(tA, "X1", 300.0)
        ok(r1["karar"] == "acildi" and r1["karar_neden"] == "cep_secim" and p1, f"seçili trader'ın küçük alımı (puan 30, 2 M $, genç havuz) cebe girer ({r1})")
        ok(p1 and '"cep": "secim"' in (p1["durum_json"] or "") and '"secim_ort"' in (p1["durum_json"] or ""), "pozisyon seçim cebi olarak işaretli")
        kasa = m.kasa.ozet("spot")["toplam"]
        ok(p1 and abs(p1["maliyet"] / kasa - 0.02) < 0.004, f"cep boyu kasanın %2'si ({p1 and p1['maliyet']} / {kasa})")
        ok(cp.say.get("s_uygun") == 1, "aday sayacı arttı")
        # kalabalık şartı aranmaz
        m.ayar.ayarla({"spot.maks_uzlasi": 1}, "test")
        m.fiyat.px["X2"] = 0.001
        T.sinyal(m, tB, "X2", f"u{n[0]}k", 5000.0)
        T.sinyal(m, tC, "X2", f"u{n[0]}m", 5000.0)
        r2, p2 = await al(tA, "X2", 300.0)
        ok(r2["karar_neden"] == "cep_secim" and p2, f"kalabalık (başka iki trader aynı tokeni aldı) seçim cebini engellemez ({r2})")
        # çıkış kuralı koşucu kuralı
        K0 = KR.spot_kural(m.ayar)
        import inspect as _i
        from etre2.spot import masa as _MS
        ok('"kosucu" if \'"cep": "kosucu"\' in _dj else None' in _i.getsource(_MS) and KR.spot_kural_cep(K0, None) is K0,
           "seçim cebi çekirdek çıkış kuralını kullanır (koşucu kuralı yalnız koşucu cebinde)")
        # ---- 3. sınırlar
        r3, p3 = await al(tA, "X3", 300.0, kaynak="zincir-pump")
        ok(p3 is None, f"pump kaynağı: cep değil ({r3})")
        r4, p4 = await al(tA, "X4", 50.0)
        ok(p4 is None and r4["karar_neden"] == "kucuk_alim", "100 $ altı alım: cep değil")
        r5, p5 = await al(tA, "X5", 300.0)
        ok(p5 is not None, "üçüncü cep girişi açılır (günlük sınır 3)")
        r6, p6 = await al(tA, "X6", 300.0)
        ok(p6 is None and r6["karar_neden"] == "cep_gunluk", f"günlük sınır dolunca cep_gunluk ({r6})")
        m.ayar.ayarla({"cep.secim_gunluk": 99}, "test")
        cp.secim_durum["ts"] = now - 7 * 3600
        r7, p7 = await al(tA, "X7", 300.0)
        ok(p7 is None and r7["karar_neden"] == "kucuk_alim", "liste 6 saatten eskiyse trader seçili sayılmaz")
        cp.secim_durum["ts"] = time.time()
        m.ayar.ayarla({"cep.secim_aktif": False}, "test")
        r8, p8 = await al(tA, "X8", 300.0)
        ok(p8 is None, "secim_aktif kapalı: cep değil")
        b = cp.butce(CEP.SECIM)
        ok(b["acik"] == 3 and b["gun"] == 3, f"cep sayaçları yalnız seçim cebi pozisyonlarını sayar ({b})")
        ok(cp.butce(CEP.KOSUCU)["acik"] == 0, "koşucu cebinin sayacı etkilenmez")
        m.ayar.ayarla({"cep.secim_aktif": True}, "test")
        oz_ = cp.ozet()
        ok((oz_.get("secim") or {}).get("secili") == 1 and (oz_["secim"].get("butce") or {}).get("acik") == 3, f"sağlık özeti seçim cebini gösterir ({oz_.get('secim')})")
        m.ayar.ayarla({"cep.secim_trader_maks": 2}, "test")
        r9, p9 = await al(tA, "X9", 300.0)
        ok(p9 is None and r9["karar_neden"] == "cep_dolu", f"trader başına açık işlem sınırı: tek trader cebi dolduramaz ({r9})")
        # ---- 30 Kas: genç havuz koruması (15 dk'dan genç havuzda yarım boy, aynı anda en çok N)
        for r_ in m.db.q("SELECT id FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'"):
            m.db.x("UPDATE pozisyon SET durum='kapali', pnl=0 WHERE id=?", (r_["id"],))
        m.ayar.ayarla({"cep.secim_trader_maks": 0, "cep.secim_genc_sa": 0.25, "cep.secim_genc_boy_pct": 1.0, "cep.secim_genc_maks_acik": 2}, "test")
        oz["yas"] = 0.1
        rg, pg = await al(tA, "G1", 300.0)
        ok(pg and abs(pg["maliyet"] / m.kasa.ozet("spot")["toplam"] - 0.01) < 0.003, f"genç havuzda (6 dk) seçim boyu %1 ({pg and pg['maliyet']})")
        await al(tA, "G2", 300.0)
        rg3, pg3 = await al(tA, "G3", 300.0)
        ok(pg3 is None and rg3["karar_neden"] == "cep_dolu", f"aynı anda en çok 2 genç havuz işlemi ({rg3})")
        oz["yas"] = 30.0
        rg4, pg4 = await al(tA, "G4", 300.0)
        ok(pg4 and abs(pg4["maliyet"] / m.kasa.ozet("spot")["toplam"] - 0.02) < 0.004, "yaşlı havuzda boy %2, genç sınırı engellemez")
        oz["yas"] = 1.0
        # ---- 4. kanıt karnesi seçim cebini saymaz
        import inspect
        from etre2 import risk as RISK
        ok('"cep": "secim"' in inspect.getsource(RISK), "kanıt karnesi sorgusu seçim cebini dışarıda tutar")
        m.db.kapat()


asyncio.run(kos())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
