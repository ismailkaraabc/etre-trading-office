"""FOMO akışı ve eşleştirme testleri (ağ yok, 24 Eki tarama 5): param_guncelle alan silme, eşleştirme parametre yazımı
eşzamanlı değişiklikleri ezmez, bot şüpheli ortak cüzdan bağlanmaz, sessiz akış yeniden bağlanır.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_fomo_eslesme.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import fomo as FM  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import eslesme as E  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Fiyat:
    def sol_usd_hizli(self):
        return 100.0


class Kesif:
    def __init__(self, m):
        self.m = m

    def _cuzdan_bagla(self, t, w):
        self.m.db.x("UPDATE trader SET cuzdan=? WHERE id=?", (w, t["id"]))
        self.m.kayit.param_guncelle(t["id"], {"cuzdan_ts": 1.0})
        self.m.kayit.yenile()


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)
        self.fiyat = Fiyat()
        self.kesif = Kesif(self)


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        K = m.kayit
        t = K.ekle("spot", "fomo:hedef", "hedef", None, "fomo-akis", durum="aday")
        K.param_guncelle(t["id"], {"a": 1, "b": 2})
        K.param_guncelle(t["id"], {"c": 3}, sil=("a",))
        p = json.loads(K.get(t["id"])["param"])
        ok(p == {"b": 2, "c": 3}, f"param_guncelle sil ({p})")

        es = E.CuzdanEslesme(m)
        # kanıt yazılırken kadro turu (başka iş parçacığı) aynı trader'a puan parametresi yazmış olsun: ezilmemeli
        K.param_guncelle(t["id"], {"_n": 7, "_ort": 0.05})
        es._kanit_yaz(t["id"], "MINT1", {"W1": -0.5, "W2": -0.3}, None)
        p = json.loads(K.get(t["id"])["param"])
        ok(p.get("_n") == 7 and "W1" in (p.get("cuzdan_aday") or {}), "kanıt yazımı diğer alanları korur")

        # bot şüphesi: W1 üç başka trader'ın kanıtında da var -> iki tokenda görünse de bağlanmaz
        for i in range(3):
            d = K.ekle("spot", f"fomo:diger{i}", f"diger{i}", None, "fomo-akis", durum="izleniyor")
            K.param_guncelle(d["id"], {"cuzdan_aday": {"W1": ["X"]}})
        es._kanit_yaz(t["id"], "MINT2", {"W1": -0.5}, None)
        t2 = K.get(t["id"])
        ok(not t2.get("cuzdan") and "W1" not in (json.loads(t2["param"]).get("cuzdan_aday") or {}),
           "çok trader'da görünen cüzdan bağlanmadı, kanıttan çıktı")
        # temiz cüzdan W2 iki tokenda -> bağlanır, kaynak yazılır, puan alanı korunur
        es._kanit_yaz(t["id"], "MINT3", {"W2": -0.3}, None)
        t3 = K.get(t["id"])
        p = json.loads(t3["param"])
        ok(t3.get("cuzdan") == "W2" and (p.get("cuzdan_kaynak") or {}).get("guven") == "cift" and p.get("_n") == 7
           and p.get("cuzdan_ts") == 1.0 and "cuzdan_aday" not in p, f"temiz cüzdan bağlandı ({t3.get('cuzdan')}, {p})")
        # çözme: alanlar silinir, geçmiş yazılır, diğerleri kalır
        es._coz(K.get(t["id"]), json.loads(K.get(t["id"])["param"]), "test")
        p = json.loads(K.get(t["id"])["param"])
        ok(not K.get(t["id"]).get("cuzdan") and "cuzdan_kaynak" not in p and p.get("_n") == 7 and
           p["cuzdan_coz_gecmis"][-1]["cuzdan"] == "W2", "çözme: yalnız eşleşme alanları silindi")
        m.db.kapat()

    # sessiz akış: SESSIZ_SN boyunca mesaj yoksa yeniden bağlanılır
    baglanti = []

    class Ws:
        async def __aenter__(self):
            baglanti.append(1)
            return self

        async def __aexit__(self, *a):
            return False

        async def recv(self):
            await asyncio.sleep(3600)

    import websockets
    eski = websockets.connect
    websockets.connect = lambda *a, **k: Ws()
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            A = Ayar(Path(td) / "s.json")
            A.ayarla({"anahtar.fomo_api_key": "K1"}, "test")
            ak = FM.FomoAkis(A, lambda a: None)
            ak._gecikmeli = {}
            ak.SESSIZ_SN = 0.05
            g = asyncio.create_task(ak.calis())
            await asyncio.sleep(0.3)
            g.cancel()
            try:
                await g
            except asyncio.CancelledError:
                pass
            ok(ak.sessiz >= 2 and len(baglanti) >= 2, f"sessiz akış yeniden bağlandı ({ak.sessiz}, {len(baglanti)})")
    finally:
        websockets.connect = eski


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
