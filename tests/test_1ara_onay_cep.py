"""1 Ara: SPOT ONAY CEBİ + çekirdek kapatma (etre2/spot/cep.py: onay, spot/masa.py). Ağ yok.

 1. Çekirdek kapalı (cep.cekirdek_aktif False): büyük alım kuralına uyan sinyal artık açılmaz (cekirdek_kapali).
 2. Onay cebi: puan ≥ onay_min_puan VE fiyat (≤3 sn taze DEX, yoksa teklif) trader'ın %0,1–3 üstünde -> kasanın %onay_boy_pct'si,
    'cep: onay' işaretli, onay_fark yazılı. Fiyat yerinde (0) ya da çok yukarıda -> girilmez.
 3. Batma koruması: havuz < onay_min_yas_sa ya da 5 dk alım/satım ≥ onay_maks_alsat -> girilmez.
 4. Kalabalık süzgeçleri onay cebini engellemez; açık / günlük sınır yok; zarar bütçesi dolunca durur.
 5. Varsayılan (çekirdek açık, onay kapalı): eski davranış.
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
        m = T.M(td, {**T.USDC_AYAR, "cep.aktif": True, "cep.cekirdek_aktif": False, "cep.onay_aktif": True,
                     "cep.secim_aktif": False, "cep.kosucu_aktif": False, "cep.onay_yalniz_yassiz": False})
        m.kasa.baslat("spot")
        m.spot_cep = SpotCep(m)
        oz = {"mcap": 300_000.0, "yas": 30.0, "al5": 20, "sat5": 15}
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: dict(oz)
        M = m.spot_masa
        n = [0]

        def trader(puan):
            n[0] += 1
            t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
            m.db.x("UPDATE trader SET puan=? WHERE id=?", (puan, t["id"]))
            t["puan"] = puan
            return t

        async def al(t, mint, usd, sonra=1.01):
            """Trader 0,001'den alır; sinyal geldiğinde piyasa fiyatı 0,001 × sonra."""
            n[0] += 1
            m.fiyat.px[mint] = 0.001
            m.fiyat.bilgi.pop(mint, None)
            s = T.sinyal(m, t, mint, f"u{n[0]}", usd)
            m.fiyat.px[mint] = 0.001 * sonra
            await M.sinyal(s, t, True)
            return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)), T.poz(m, mint)

        iyi, orta = trader(80.0), trader(60.0)
        # 1-2: onay girişi
        r, p = await al(iyi, "A1", 300.0, 1.01)
        ok(r["karar"] == "acildi" and r["karar_neden"] == "cep_onay" and p, f"puan 80 + fiyat %1 üstü -> onay cebi ({r})")
        dj = (p or {}).get("durum_json") or ""
        ok('"cep": "onay"' in dj and '"onay_fark"' in dj, f"pozisyon onay işaretli, fark yazılı ({dj[:160]})")
        kasa = m.kasa.ozet("spot")["toplam"]
        ok(p and abs(p["maliyet"] / kasa - 0.02) < 0.004, f"boy kasanın %2'si ({p and p['maliyet']} / {kasa})")
        r, p = await al(iyi, "A2", 300.0, 1.0)
        ok(p is None and r["karar_neden"] == "onay_fark", f"fiyat yerinde (fark 0) -> girilmez ({r})")
        r, p = await al(iyi, "A3", 300.0, 0.97)
        ok(p is None and r["karar_neden"] == "onay_fark", f"fiyat aşağıda -> girilmez ({r})")
        r, p = await al(iyi, "A4", 300.0, 1.045)
        ok(p is None and r["karar_neden"] in ("bant_ust", "onay_fark"), f"fiyat %4,5 yukarıda -> girilmez ({r})")
        r, p = await al(orta, "A5", 300.0, 1.01)
        ok(p is None and r["karar_neden"] == "kucuk_alim", f"puan 60 -> onay adayı değil ({r})")
        # 1: çekirdek kapalı
        oz["yas"] = 500.0
        r, p = await al(orta, "A6", 5000.0, 1.0)
        oz["yas"] = 30.0
        ok(p is None and r["karar_neden"] == "cekirdek_kapali", f"çekirdek kuralına uyan büyük alım artık açılmaz ({r})")
        # 3: batma koruması
        oz["yas"] = 0.5
        r, p = await al(iyi, "A7", 300.0, 1.01)
        ok(p is None and r["karar_neden"] == "onay_genc_havuz", f"havuz 30 dk -> girilmez ({r})")
        oz["yas"] = None
        r, p = await al(iyi, "A8", 300.0, 1.01)
        ok(p is not None, f"havuz yaşı bilinmiyorsa geçer ({r})")
        # 1 Ara 22:00: yalnız yaşı bilinmeyen taze token
        m.ayar.ayarla({"cep.onay_yalniz_yassiz": True}, "test")
        oz["yas"] = 30.0
        r, p = await al(iyi, "A8y", 300.0, 1.01)
        ok(p is None and r["karar_neden"] == "onay_yasi_bilinen", f"daraltma: yaşı bilinen (30 sa) -> girilmez ({r})")
        oz["yas"] = None
        r, p = await al(iyi, "A8z", 300.0, 1.01)
        ok(p is not None, f"daraltma: yaşı bilinmeyen -> girer ({r})")
        m.ayar.ayarla({"cep.onay_yalniz_yassiz": False}, "test")
        oz.update(yas=30.0, al5=40, sat5=10)
        r, p = await al(iyi, "A9", 300.0, 1.01)
        ok(p is None and r["karar_neden"] == "onay_alim_cilginligi", f"5 dk alım/satım 4 -> girilmez ({r})")
        oz.update(al5=20, sat5=15)
        # 4: kalabalık engellemez, sınır yok
        m.ayar.ayarla({"spot.maks_uzlasi": 1, "spot.kalabalik_24sa": 1}, "test")
        T.sinyal(m, orta, "B1", "kb1", 5000.0) if m.fiyat.px.setdefault("B1", 0.001) else None
        r, p = await al(iyi, "B1", 300.0, 1.01)
        ok(p is not None and r["karar_neden"] == "cep_onay", f"kalabalık süzgeçleri onay cebini engellemez ({r})")
        acilan = 0
        for i in range(8):                          # farklı trader'lar (tek trader patlama freni ayrı bir koruma)
            r, p = await al(trader(80.0), f"C{i}", 300.0, 1.01)
            acilan += 1 if p is not None else 0
            if p is None:
                print("   neden:", r)
        ok(acilan == 8, f"cebe açık / günlük sınır yok ({acilan}/8; tek trader patlama freni ayrı)")
        # 4: zarar bütçesi
        now = time.time()
        for i in range(2):
            m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=iyi["id"], varlik=f"Z{i}", sembol=f"Z{i}", yon="long",
                                       durum="kapali", acilis_ts=now, kapanis_ts=now, pnl=-0.06, gercek=0,
                                       durum_json='{"oz": {"cep": "onay"}}'))
        # 1 Ara (kullanıcı: "Evet, saysın"): açık işlemlerin anlık zararı da bütçeye sayılır
        az = m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=iyi["id"], varlik="ZA", sembol="ZA", yon="long",
                                        durum="acik", acilis_ts=now, maliyet=0.1, gelen=0.0, miktar=100.0, kalan=100.0,
                                        giris_fiyat=1.0, son_fiyat=0.5, gercek=0, durum_json='{"oz": {"cep": "onay"}}'))
        b = m.spot_cep.butce("onay")
        ok(abs(b["acik_zarar"] + 0.05) < 1e-9, f"açık zarar = −0,05 ({b})")
        r, p = await al(trader(80.0), "D0", 300.0, 1.01)
        ok(p is None and r["karar_neden"] == "cep_butce", f"kapanan −0,12 + açık zarar −0,05 ≤ −0,15 -> durur ({r})")
        m.db.guncelle("pozisyon", az, {"son_fiyat": 1.5})          # toparlandı: açık KAZANÇ mahsup edilmez, zarar 0
        ok(m.spot_cep.butce("onay")["acik_zarar"] == 0, "açık kazanç sayılmaz")
        r, p = await al(trader(80.0), "D2", 300.0, 1.01)
        ok(p is not None and r["karar_neden"] == "cep_onay", f"açık zarar kalkınca giriş sürer ({r})")
        m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=iyi["id"], varlik="Z2", sembol="Z2", yon="long",
                                   durum="kapali", acilis_ts=now, kapanis_ts=now, pnl=-0.06, gercek=0,
                                   durum_json='{"oz": {"cep": "onay"}}'))
        r, p = await al(trader(80.0), "D1", 300.0, 1.01)
        ok(p is None and r["karar_neden"] == "cep_butce", f"net −0,18 ≤ −0,15 bütçe -> durur ({r})")

    # 5: varsayılan davranış (çekirdek açık, onay kapalı)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "cep.aktif": True, "cep.secim_aktif": False, "cep.kosucu_aktif": False})
        m.kasa.baslat("spot")
        m.spot_cep = SpotCep(m)
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: {"mcap": 300_000.0, "yas": 500.0}
        t = m.kayit.ekle("spot", "Wx", "trx", "Wx", "test", durum="izleniyor", takip="zincir")
        m.db.x("UPDATE trader SET puan=80 WHERE id=?", (t["id"],))
        t["puan"] = 80.0
        m.fiyat.px["E1"] = 0.001
        s = T.sinyal(m, t, "E1", "e1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        r = m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],))
        ok(r["karar"] == "acildi" and T.poz(m, "E1") is not None, f"varsayılan: çekirdek büyük alımı açar ({r})")
        m.fiyat.px["E2"] = 0.001
        s = T.sinyal(m, t, "E2", "e2", 300.0)
        m.fiyat.px["E2"] = 0.00101
        await m.spot_masa.sinyal(s, t, True)
        ok(T.poz(m, "E2") is None, "varsayılan: onay cebi kapalı")


asyncio.run(kos())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
