"""6 Ara: Neon (Gemini) sıfırdan denetiminde doğrulanıp düzeltilenler — ağ yok.
 1. fiyat.ozellik: DexScreener sorgusu BAŞARISIZSA oz['dex_ok'] False (yaş "bilinmiyor" ile "okunamadı" ayrılır); başarılıysa True.
 2. spot cep: dex_ok False iken onay 'onay_veri_yok' ile reddeder, kaçan girmez; dex_ok True / yok iken eskisi gibi.
 3. kaldıraç _borsa_kapanis: kapanış dolumu pozisyonun kendi yönünü taşımalı (ters dönüşte önceki 'Close Long' okunmaz).
 4. Borsa.acik_emir_iptal: haric_oid (yedek stop emirleri) iptal edilmez.
 5. kaldıraç bant bütçesi açık zararı sayar.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_6ara_neon.py  (çıkış 0 = geçti)"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402
from etre2.hl.borsa import Borsa  # noqa: E402
from etre2.kaldirac.cep import KalCep  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.spot.cep import SpotCep  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        ayar = Ayar(Path(td) / "s.json")

        # ---- 1. fiyat.ozellik dex_ok
        f = Fiyat.__new__(Fiyat)
        f.bilgi = {}
        f.trend = lambda mint, saat, now: None
        ok("dex_ok" not in f.ozellik("M1", 12), "hiç sorgulanmamış token: dex_ok alanı yok")
        f._dex_iz(["M1", "M2"], False)
        ok(f.ozellik("M1", 12).get("dex_ok") is False and "yas" not in f.ozellik("M1", 12), "sorgu başarısız: dex_ok False, yaş yok")
        f._dex_iz(["M1"], True)
        ok(f.ozellik("M1", 12).get("dex_ok") is True and f.ozellik("M2", 12).get("dex_ok") is False, "başarılı sorgu True; öteki token False kalır")
        f.dex_durum["M2"] = (time.time() - 500, False)
        ok("dex_ok" not in f.ozellik("M2", 12), "bayat iz (> 2 dk) sayılmaz")

        # ---- 2. spot cep: onay / kaçan
        class M:
            pass
        m = M()
        m.ayar, m.db = ayar, db
        ayar.ayarla({"cep.aktif": True, "cep.onay_aktif": True, "cep.kacan_aktif": True, "cep.onay_butce": 0.0, "cep.kacan_butce": 0.0}, "test")
        sc = SpotCep(m)
        s = {"fiyat_usd": 1.0, "kaynak": "zincir-ws", "usd": 200.0}
        t = {"id": 1, "puan": 80.0}
        r = sc.onay(s, t, {"dex_ok": False}, 0.0)
        ok(r == (None, "onay_veri_yok"), f"onay: DexScreener okunamadıysa girilmez ({r})")
        r = sc.onay(s, t, {"dex_ok": True}, 0.0)
        ok(r[0] is not None and r[1] is None, f"onay: sorgu başarılı + yaş yok (taze token) -> uygun ({r})")
        r = sc.onay(s, t, {}, 0.0)
        ok(r[0] is not None, f"onay: iz yokken eski davranış ({r})")
        ok(sc.kacan({"dex_ok": False}, 0.2, 1.0) == (None, None), "kaçan: DexScreener okunamadıysa girmez")
        ok(sc.kacan({"dex_ok": True}, 0.2, 1.0)[0] is not None, "kaçan: sorgu başarılı + yaş yok -> girer")
        ok(sc.kacan({"dex_ok": True, "yas": 30.0}, 0.2, 1.0) == (None, None), "kaçan: yaşı bilinen tokene girmez (değişmedi)")

        # ---- 3. _borsa_kapanis yön süzgeci
        class HL:
            dolum: list = []

            async def dolumlar(self, adres, bas_ms):
                return self.dolum
        km = KaldiracMasa.__new__(KaldiracMasa)
        km.m = M()
        km.m.hl = HL()
        km.m.kal_cuzdan = type("C", (), {"adres": "0xbiz"})()
        ms = int(time.time() * 1000)
        p = {"id": 7, "varlik": "XYZ", "yon": "short", "kalan": 2.0, "acilis_ts": time.time() - 30}
        km.m.hl.dolum = [{"coin": "XYZ", "dir": "Close Long", "px": "9.0", "sz": "2", "fee": "0.01", "time": ms - 29_000}]
        ok(await km._borsa_kapanis(p) is None, "short pozisyon: önceki 'Close Long' dolumu kapanış sayılmaz")
        km.m.hl.dolum.append({"coin": "XYZ", "dir": "Close Short", "px": "11.0", "sz": "2", "fee": "0.02", "time": ms - 1_000})
        r = await km._borsa_kapanis(p)
        ok(r is not None and abs(r[0] - 11.0) < 1e-9, f"short pozisyon: 'Close Short' dolumu okunur ({r})")
        pl = {**p, "yon": "long"}
        km.m.hl.dolum = [{"coin": "XYZ", "dir": "Long > Short", "px": "8.0", "sz": "2", "fee": "0.01", "time": ms - 500}]
        r = await km._borsa_kapanis(pl)
        ok(r is not None and abs(r[0] - 8.0) < 1e-9, "long pozisyon: 'Long > Short' dönüşü kapanış sayılır")
        ok(await km._borsa_kapanis(p) is None, "short pozisyon: 'Long > Short' kapanış sayılmaz")
        km.m.hl.dolum = [{"coin": "XYZ", "dir": "Liquidated Isolated Short", "px": "12.0", "sz": "2", "fee": "0", "time": ms - 500}]
        r = await km._borsa_kapanis(p)
        ok(r is not None and km._bk_tasfiye.get(7) is True, "short tasfiyesi okunur ve tasfiye izi kalır")

        # ---- 4. acik_emir_iptal haric_oid
        class HLs:
            async def info(self, g):
                return [{"coin": "AAA", "oid": 1}, {"coin": "AAA", "oid": 2}, {"coin": "BBB", "oid": 3}]

            async def meta(self):
                return [{"name": "AAA", "szDecimals": 1, "maxLeverage": 10}], None
        b = Borsa.__new__(Borsa)
        b.hl, b.evren, b._son_nonce = HLs(), {}, 0
        b.cuzdan = type("C", (), {"adres": "0xbiz"})()
        ipt = []

        async def _iptal(idx, oid):
            ipt.append(oid)
        b._iptal = _iptal
        n = await b.acik_emir_iptal("AAA", haric_oid={2})
        ok(n == 1 and ipt == [1], f"yedek stop (oid 2) korunur, öteki iptal edilir ({ipt})")
        ipt.clear()
        ok(await b.acik_emir_iptal("AAA") == 2 and ipt == [1, 2], "haric_oid yokken eski davranış")

        # ---- 5. bant bütçesi açık zarar
        m2 = M()
        m2.ayar, m2.db = ayar, db
        ayar.ayarla({"kal_cep.aktif": True, "kal_cep.bant_aktif": True, "kal_cep.bant_butce": 6.0, "kal_cep.bant_maks_poz": 3}, "test")
        kc = KalCep(m2)
        kc.durum = {"ts": time.time(), "bant": {"acik": True}}
        now = time.time()
        db.meta_yaz("kal_cep_bant_bas", now - 100)
        db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", gercek=0, durum="acik", acilis_ts=now, varlik="AAA", yon="long",
                                 giris_fiyat=10.0, son_fiyat=9.0, kalan=7.0, durum_json={"cep": "bant"}))
        bt = kc.butce()
        ok(abs(bt["acik_zarar"] + 7.0) < 1e-9 and bt["net"] == 0, f"bant bütçesi açık zararı sayar ({bt})")
        ok(kc.bant() == "bant_butce", f"açık zarar bütçeyi aşınca bant yeni giriş yapmaz ({kc.bant()})")
        db.x("UPDATE pozisyon SET son_fiyat=10.5 WHERE varlik='AAA'")
        ok(kc.bant() is None, "açık zarar toparlanınca giriş kendiliğinden sürer")
        db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
