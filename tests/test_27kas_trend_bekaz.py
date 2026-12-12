"""27 Kas: (1) spot fırlamış token üst sınırı (spot.trend_maks_pct), (2) kaldıraç azaltması dolmazsa bekleyen azaltma korunur (bek_az),
(3) ölü kaldıraç gölge kolları (stop30 = ana, canli15 = canli) yeni gölgelerde açılmaz.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_27kas_trend_bekaz.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_on = (Path(__file__).parent / "test_kaldirac.py").read_text(encoding="utf-8").split("\nasync def main():")[0]
exec(compile(_on, "test_kaldirac_on", "exec"), globals())

from etre2 import bekci as B  # noqa: E402
from etre2 import kurallar as KR  # noqa: E402


async def trend_ust():
    import test_v3_usdc_risk as T
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "spot.trend_suzgec": True})
        m.kasa.baslat("spot")
        mm = {"v": 0.15}
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: {"m": mm["v"], "yas": 500.0}
        for k in "ABCDE":
            m.fiyat.px[k] = 0.001
        M_ = m.spot_masa
        n = [0]

        async def al(mint):
            n[0] += 1
            t = m.kayit.ekle("spot", f"W{n[0]}", f"tr{n[0]}", f"W{n[0]}", "test", durum="izleniyor", takip="zincir")
            s = T.sinyal(m, t, mint, f"u{n[0]}", 5000.0)
            await M_.sinyal(s, t, True)
            return m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],))

        r = await al("A")
        ok(r["karar"] == "acildi", f"sınır kapalı (0): %15 yükselmiş tokene girilir ({r['karar']}, {r['karar_neden']})")  # noqa: F821
        m.ayar.ayarla({"spot.trend_maks_pct": 10.0}, "test")
        r = await al("B")
        ok(r["karar_neden"] == "yukselen_trend", f"sınır %10: %15 yükselmiş token atlanır ({r['karar_neden']})")  # noqa: F821
        mm["v"] = 0.10
        r = await al("C")
        ok(r["karar_neden"] == "yukselen_trend", f"tam sınırda (%10) atlanır ({r['karar_neden']})")  # noqa: F821
        mm["v"] = 0.05
        r = await al("D")
        ok(r["karar"] == "acildi", f"%5 yükselmiş tokene girilir ({r['karar']}, {r['karar_neden']})")  # noqa: F821
        mm["v"] = None
        r = await al("E")
        ok(r["karar"] == "acildi", f"trend bilinmiyorsa geçer ({r['karar']}, {r['karar_neden']})")  # noqa: F821
        m.db.kapat()
    # bekçi karnesi aynı kuralı ölçer
    f = B.suzgec_fn({"trend_maks_pct": 10.0})
    ok(f({"oz": {"m": 0.12}}) is False and f({"oz": {"m": 0.05}}) is True and B.suzgec_fn({})({"oz": {"m": 0.5}}) is True,  # noqa: F821
       "bekçi süzgeci: %10 üstü elenir, sınır kapalıyken geçer")


async def bek_az():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)  # noqa: F821
        m.kasa.baslat("kaldirac")
        K = m.kal_masa
        tr = m.kayit.ekle("kaldirac", "0xa", "ta", "0xa", "test", durum="oda", takip="hl")
        e, sid = olay(m, tr, lev=2)  # noqa: F821
        await K.olay(e, tr, sid)
        p = poz(m, tr["id"])  # noqa: F821
        ok(p and p["durum"] == "acik", "pozisyon açıldı")  # noqa: F821
        m.db.guncelle("pozisyon", p["id"], {"kalan": 0.30, "miktar": 0.30})
        gercek_kapat = K._kapat

        async def hata(*a, **k):
            raise RuntimeError("test: emir dolmadı")

        async def bos(*a, **k):
            return None

        K._kapat = hata
        try:
            await K._azalt(m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],)), 0.5)
        except RuntimeError:
            pass
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(q["durum"] == "acik" and abs(json.loads(q["durum_json"]).get("bek_az", 0) - 0.5) < 1e-9,  # noqa: F821
           f"kapatma hata verdi: bekleyen %50 azaltma korunur ({json.loads(q['durum_json']).get('bek_az')})")
        K._kapat = bos
        await K._azalt(q, 0.0)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(abs(json.loads(q["durum_json"]).get("bek_az", 0) - 0.5) < 1e-9,  # noqa: F821
           f"emir dolmadı (kalan değişmedi): bekleyen azaltma yine korunur ({json.loads(q['durum_json']).get('bek_az')})")
        K._kapat = gercek_kapat
        await K._azalt(q, 0.0)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(q["durum"] == "acik" and abs((q["kalan"] or 0) - 0.15) < 1e-6 and not json.loads(q["durum_json"]).get("bek_az"),  # noqa: F821
           f"azaltma doldu: kalan yarıya indi, bekleyen sıfırlandı (kalan {q['kalan']}, bek_az {json.loads(q['durum_json']).get('bek_az')})")

        # (Neon denetimi) sonuç belirsiz: _kapat azalt_bekle yazar -> bek_az YAZILMAZ (belirsiz_coz karar verir; çift azaltma yok)
        m.db.guncelle("pozisyon", p["id"], {"kalan": 0.30, "miktar": 0.30, "durum_json": {**json.loads(q["durum_json"]), "bek_az": 0.0}})

        async def belirsiz(pp, oran, neden, *a, **k):
            K._dj_yaz(pp["id"], azalt_bekle={"ts": 0, "boy": 0.30 * oran, "neden": neden})
            raise RuntimeError("test: zaman aşımı")
        K._kapat = belirsiz
        try:
            await K._azalt(m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],)), 0.5)
        except RuntimeError:
            pass
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        dj = json.loads(q["durum_json"])
        ok(dj.get("azalt_bekle") and not dj.get("bek_az"), f"belirsiz azaltmada bek_az yazılmaz ({dj.get('bek_az')}, {dj.get('azalt_bekle')})")  # noqa: F821
        # belirsiz_coz dolmamış bulursa (hesapta eksik yok) bekleyen azaltma geri yazılır
        m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "azalt_bekle": {"ts": 0, "boy": 0.15, "neden": "trader_azaltti"}}})
        K._kapat = gercek_kapat

        # kısmi dolum: hedef kalan 0,15; kapatma yalnız 0,05 doldurdu -> kalan 0,25, bekleyen = 1 − 0,15/0,25 = 0,4
        m.db.guncelle("pozisyon", p["id"], {"kalan": 0.30, "durum_json": {k: v for k, v in dj.items() if k != "azalt_bekle"}})

        async def kismi(pp, oran, neden, *a, **k):
            m.db.guncelle("pozisyon", pp["id"], {"kalan": 0.25})
        K._kapat = kismi
        await K._azalt(m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],)), 0.5)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(abs(json.loads(q["durum_json"]).get("bek_az", 0) - 0.4) < 1e-6,  # noqa: F821
           f"kısmi dolumda kalan azaltma payı korunur (bek_az {json.loads(q['durum_json']).get('bek_az')})")
        K._kapat = gercek_kapat
        m.db.kapat()


def kollar():
    ok("stop30" not in KR.KAL_AKTIF_KOLLAR and "canli15" not in KR.KAL_AKTIF_KOLLAR, "ölü kaldıraç kolları yeni gölgelerde yok")  # noqa: F821
    ok({"ana", "canli", "canli10"} <= set(KR.KAL_AKTIF_KOLLAR), "canlı ikizi ve karşılaştırma kolları sürüyor")  # noqa: F821


async def soguma_elendi():
    """27 Kas (2): aynı tokene 48 sa soğuma açılışta DB'den yüklenir; elenmiş trader'ın alımı havuzda kopyalanmaz."""
    import time as _t
    import test_v3_usdc_risk as T
    from etre2.spot.masa import SpotMasa
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {**T.USDC_AYAR, "spot.tekrar_giris_dk": 2880})
        now = _t.time()
        for mint, sa in (("ESKI20", 20), ("ESKI50", 50)):
            m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=1, varlik=mint, sembol=mint, durum="kapali",
                                       acilis_ts=now - sa * 3600 - 60, kapanis_ts=now - sa * 3600, maliyet=0.1, pnl=0.0, birim="USDC"))
        M2 = SpotMasa(m)
        ok("ESKI20" in M2.cikis_ts and "ESKI50" not in M2.cikis_ts, f"açılışta 48 sa içindeki çıkış yüklenir, 50 sa önceki yüklenmez ({sorted(M2.cikis_ts)})")  # noqa: F821
        m.ayar.ayarla({"spot.tekrar_giris_dk": 30}, "test")
        M3 = SpotMasa(m)
        ok("ESKI20" not in M3.cikis_ts, "bekleme 30 dk iken eski davranış (4 sa geriye)")  # noqa: F821
        M_ = m.spot_masa
        # ayar sıcak 48 sa'e çıktıktan sonra bellekte olmayan (açılıştan sonra / eski pencere dışında) çıkış defterden okunur
        m.ayar.ayarla({"spot.tekrar_giris_dk": 2880}, "test")
        m.fiyat.px["ESKI20"] = 0.001
        m.fiyat.ozellik = lambda mint, saat=12.0, simdi=None: {"m": 0.02, "yas": 500.0}
        M_.cikis_ts.pop("ESKI20", None)
        tt = m.kayit.ekle("spot", "WS1", "trs1", "WS1", "test", durum="izleniyor", takip="zincir")
        s1 = T.sinyal(m, tt, "ESKI20", "us1", 5000.0)
        await M_.sinyal(s1, tt, True)
        r1 = m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s1["id"],))
        ok(r1["karar_neden"] == "tekrar_giris", f"20 sa önce çıkılan tokene girilmez (defterden; {r1['karar_neden']})")  # noqa: F821
        ok(M_.havuz(), "test ortamı havuz modunda")  # noqa: F821
        ok(not M_.kopyalar({"durum": "elendi"}), "elenmiş trader'ın alımı kopyalanmaz")  # noqa: F821
        ok(M_.kopyalar({"durum": "izleniyor"}) and M_.kopyalar({"durum": "oda"}), "izlenen / oda kopyalanır")  # noqa: F821
        m.ayar.ayarla({"spot.kopya_elendi": True}, "test")
        ok(M_.kopyalar({"durum": "elendi"}), "kopya_elendi açıkken eski davranış")  # noqa: F821
        m.db.kapat()


async def main():
    await trend_ust()
    await bek_az()
    kollar()
    await soguma_elendi()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")  # noqa: F821
sys.exit(1 if KALAN else 0)  # noqa: F821
