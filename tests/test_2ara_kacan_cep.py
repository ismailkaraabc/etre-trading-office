r"""2 Ara: KAÇAN cebi (etre2/spot/cep.py: kacan, spot/masa.py _fiyatla_ac). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_kacan_cep.py

 1. Onay adayı (puan ≥ 70), havuz yaşı bilinmiyor, teklif bandın üstünde -> kasanın %kacan_boy_pct'si, 'cep: kacan'.
 2. Yaşı bilinen tokende ya da puan eşiğin altında bant üstü -> eski ret sürer. Bant içindeki onay girişi değişmez.
 3. Fark kacan_maks_fark_pct üstünde -> bant_ust. Zarar bütçesi (açık zarar dahil) dolunca durur.
 4. Cep kapalıyken eski davranış (bant_ust). Kaçan işlemi risk karnesine girmez.
 5. 7 Ara: onay cebi KAPALI, kaçan açık -> bant üstü yine kaçana girer; bant içi 'onay_kapali' ile atlanır.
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
    for aktif in (True, False, "yalniz"):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            m = T.M(td, {**T.USDC_AYAR, "cep.aktif": True, "cep.cekirdek_aktif": False, "cep.onay_aktif": aktif != "yalniz",
                         "cep.secim_aktif": False, "cep.kosucu_aktif": False, "cep.likidite_aktif": False,
                         "cep.onay_yalniz_yassiz": True, "cep.kacan_aktif": bool(aktif)})
            m.kasa.baslat("spot")
            m.spot_cep = SpotCep(m)
            oz = {"mcap": 300_000.0, "yas": None, "al5": 2, "sat5": 2}
            m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: dict(oz)
            M = m.spot_masa
            n = [0]

            def trader(puan):
                n[0] += 1
                t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
                m.db.x("UPDATE trader SET puan=? WHERE id=?", (puan, t["id"]))
                t["puan"] = puan
                return t

            async def al(t, mint, usd=300.0, sonra=1.30, ikinci=None):
                """Trader 0,001'den alır; sinyal geldiğinde piyasa fiyatı 0,001 × sonra. ikinci: bu tokendeki İLK alım
                teklifinden sonra fiyat 0,001 × ikinci olur (3 Ara: küçük boyla yenilenen teklif farklı gelir)."""
                n[0] += 1
                m.fiyat.px[mint] = 0.001
                m.fiyat.bilgi.pop(mint, None)
                s = T.sinyal(m, t, mint, f"u{n[0]}", usd)
                m.fiyat.px[mint] = 0.001 * sonra
                asil = m.jup.teklif
                if ikinci is not None:
                    gordu = [0]

                    async def teklif(giris, cikis, ham, bps=800, dusuk=False):
                        r = await asil(giris, cikis, ham, bps, dusuk)
                        if cikis == mint:
                            gordu[0] += 1
                            if gordu[0] == 1:
                                m.fiyat.px[mint] = 0.001 * ikinci
                        return r
                    m.jup.teklif = teklif
                try:
                    await M.sinyal(s, t, True)
                finally:
                    m.jup.teklif = asil
                return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)), T.poz(m, mint)

            if aktif == "yalniz":
                r, p = await al(trader(80.0), "Y1")
                ok(r["karar_neden"] == "cep_kacan" and p, f"onay kapalı: bant üstü -> kaçan cebi ({r})")
                r, p = await al(trader(80.0), "Y2", sonra=1.01)
                ok(p is None and r["karar_neden"] == "onay_kapali", f"onay kapalı: bant içi girilmez ({r})")
                ok("kacan" in m.spot_cep.ozet(), "onay kapalıyken sağlık ucunda kaçan görünür")
                continue
            if not aktif:
                r, p = await al(trader(80.0), "K1")
                ok(p is None and r["karar_neden"] == "bant_ust", f"cep kapalı: eski davranış ({r})")
                continue
            r, p = await al(trader(80.0), "C1")
            ok(r["karar"] == "acildi" and r["karar_neden"] == "cep_kacan" and p, f"puan 80 + yaşsız + fiyat %30 üstü -> kaçan cebi ({r})")
            dj = (p or {}).get("durum_json") or ""
            ok('"cep": "kacan"' in dj and '"kacan_fark"' in dj, f"pozisyon işaretli, fark yazılı ({dj[:160]})")
            kasa = m.kasa.ozet("spot")["toplam"]
            ok(p and 0.008 <= p["maliyet"] / kasa <= 0.0105, f"boy kasanın %1'i ({p and p['maliyet']} / {kasa})")
            ok(not M._ayri and not (M.__dict__.get("_cep_ad") or {}), "ayrım ve cep adı temizlendi")
            r, p = await al(trader(80.0), "C2", sonra=1.01)
            ok(p is not None and r["karar_neden"] == "cep_onay", f"bant içinde onay girişi değişmedi ({r})")
            ok(p and abs(p["maliyet"] / kasa - 0.02) < 0.004, f"onay boyu %2 kaldı ({p and p['maliyet']})")
            oz["yas"] = 30.0
            r, p = await al(trader(80.0), "C3")
            ok(p is None and r["karar_neden"] == "onay_yasi_bilinen", f"yaşı bilinen -> girilmez ({r})")
            oz["yas"] = None
            r, p = await al(trader(60.0), "C4")
            ok(p is None and r["karar_neden"] != "cep_kacan", f"puan 60 -> kaçan adayı değil ({r})")
            r, p = await al(trader(80.0), "C5", sonra=5.0)
            ok(p is None and r["karar_neden"] == "bant_ust", f"fark %400 > %300 sınırı -> girilmez ({r})")
            # 3 Ara (dış inceleme): yenilenen teklif de tavana ve tazeliğe bakar
            r, p = await al(trader(80.0), "D1", sonra=1.30, ikinci=4.5)
            ok(p is None and r["karar_neden"] == "bant_ust", f"ilk +%30, yenilenen +%350 > %300 -> girilmez ({r})")
            ok(not M._ayri and not (M.__dict__.get("_cep_ad") or {}), "ret sonrası ayrım ve cep adı temizlendi")
            r, p = await al(trader(80.0), "D2", sonra=1.30, ikinci=1.01)
            ok(p is not None and r["karar_neden"] == "cep_kacan" and p["maliyet"] / kasa <= 0.0105,
               f"yenilenen teklif banda döndü -> küçük boyla kaçan cebi ({r}, {p and p['maliyet']})")
            ok(m.spot_cep.kacan_sinir(0.30, 19.0) and not m.spot_cep.kacan_sinir(0.30, 21.0), "tazelik: 19 sn geçer, 21 sn geçmez")
            ok(m.spot_cep.kacan_sinir(3.0, 5.0) and not m.spot_cep.kacan_sinir(3.01, 5.0), "fark tavanı: %300 geçer, %301 geçmez")
            ok(m.risk.karne("spot")["n"] == 0 if hasattr(m.risk, "karne") else True, "kaçan / onay işlemi risk karnesinde yok")
            now = time.time()
            for i in range(2):
                m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=1, varlik=f"Z{i}", sembol=f"Z{i}", yon="long",
                                           durum="kapali", acilis_ts=now, kapanis_ts=now, pnl=-0.06, gercek=0,
                                           durum_json='{"oz": {"cep": "kacan"}}'))
            r, p = await al(trader(80.0), "C6")
            ok(p is None and r["karar_neden"] == "cep_butce", f"net −0,12 ≤ −0,10 bütçe -> durur ({r})")
            oz_ = m.spot_cep.ozet()
            ok("kacan" in oz_ and oz_["kacan"].get("butce", {}).get("kapanan") == 2, f"sağlık ucunda kaçan sayaçları ({oz_.get('kacan')})")


asyncio.run(kos())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
