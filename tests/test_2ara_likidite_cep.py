r"""2 Ara: DÜŞÜK LİKİDİTE cebi (etre2/spot/cep.py: likidite, spot/masa.py). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_likidite_cep.py

 1. Çekirdeğin dusuk_likidite ile elediği, trader puanı ≥ likidite_min_puan sinyal -> kasanın %likidite_boy_pct'si, 'cep: likidite'.
 2. Puan eşiğin altında -> dusuk_likidite reddi sürer. Likidite yeterliyse (başka neden) cebe girmez.
 3. Puan ≥70 + yaşı bilinen (onay reddi verir) sinyal de likidite cebine düşer.
 4. Zarar bütçesi (açık zarar dahil) dolunca durur. Cep kapalıyken eski davranış.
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
    for aktif in (True, False):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            m = T.M(td, {**T.USDC_AYAR, "cep.aktif": True, "cep.cekirdek_aktif": False, "cep.onay_aktif": True,
                         "cep.secim_aktif": False, "cep.kosucu_aktif": False, "cep.likidite_aktif": aktif})
            m.kasa.baslat("spot")
            m.spot_cep = SpotCep(m)
            oz = {"mcap": 300_000.0, "yas": 30.0, "al5": 2, "sat5": 2}
            m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: dict(oz)
            M = m.spot_masa
            LIK = {"v": 5000.0}

            async def lik(mint):
                return LIK["v"]
            M._likidite = lik
            n = [0]

            def trader(puan):
                n[0] += 1
                t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
                m.db.x("UPDATE trader SET puan=? WHERE id=?", (puan, t["id"]))
                t["puan"] = puan
                return t

            async def al(t, mint, usd=5000.0, sonra=1.0):
                n[0] += 1
                m.fiyat.px[mint] = 0.001
                m.fiyat.bilgi.pop(mint, None)
                s = T.sinyal(m, t, mint, f"u{n[0]}", usd)
                m.fiyat.px[mint] = 0.001 * sonra
                await M.sinyal(s, t, True)
                return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)), T.poz(m, mint)

            if not aktif:
                r, p = await al(trader(65.0), "K1")
                ok(p is None and r["karar_neden"] == "dusuk_likidite", f"cep kapalı: eski davranış ({r})")
                continue
            r, p = await al(trader(65.0), "L1")
            ok(r["karar"] == "acildi" and r["karar_neden"] == "cep_likidite" and p, f"puan 65 + düşük likidite -> cep ({r})")
            dj = (p or {}).get("durum_json") or ""
            ok('"cep": "likidite"' in dj, f"pozisyon işaretli ({dj[:120]})")
            kasa = m.kasa.ozet("spot")["toplam"]
            ok(p and p["maliyet"] / kasa <= 0.0105, f"boy en çok kasanın %1'i ({p and p['maliyet']} / {kasa})")
            r, p = await al(trader(55.0), "L2")
            ok(p is None and r["karar_neden"] == "dusuk_likidite", f"puan 55 -> girilmez ({r})")
            r, p = await al(trader(80.0), "L3")
            ok(p is not None and r["karar_neden"] == "cep_likidite", f"puan 80, yaşı bilinen (onay reddi) -> likidite cebi ({r})")
            LIK["v"] = 2_000_000.0
            r, p = await al(trader(65.0), "L4")
            ok(r["karar_neden"] != "cep_likidite", f"likidite yüksek -> bu cebe girmez ({r})")
            LIK["v"] = 5000.0
            now = time.time()
            for i in range(2):
                m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=1, varlik=f"Z{i}", sembol=f"Z{i}", yon="long",
                                           durum="kapali", acilis_ts=now, kapanis_ts=now, pnl=-0.06, gercek=0,
                                           durum_json='{"oz": {"cep": "likidite"}}'))
            r, p = await al(trader(65.0), "L5")
            ok(p is None and r["karar_neden"] == "cep_butce", f"net −0,12 ≤ −0,10 bütçe -> durur ({r})")


asyncio.run(kos())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
