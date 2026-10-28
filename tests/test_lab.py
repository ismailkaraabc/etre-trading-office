"""Lab ve öğrenme testleri (24 Eki tarama 8): kaldıraç lab funding'i saat başı ve yeniden başlatmaya dayanıklı; spot lab
fiyat kaynağı tümden kesilince gölgeleri −%100 kapatmaz; gece eğitimi kaldıraç geçmiş oynatmasını hedefe katmaz.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_lab.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import ogrenme as OG  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402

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
        self.mids, self.mids_ts = {"BTC": 100.0}, time.time()

    async def mid(self, c):
        return self.mids.get(c)

    async def tum_mid(self):
        self.mids_ts = time.time()
        return self.mids


class Fiyat:
    def __init__(self):
        self.px = {}

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    def sol_usd_hizli(self):
        return 100.0


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.hl = HL()
        self.hl_meta = {"BTC": {"maks_kaldirac": 50, "funding": 0.001}}
        self.dolum = Dolum()
        self.fiyat = Fiyat()

    def kadro_lab_sonuc(self, taraf, tid):
        pass


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        lab = KaldiracLab(m)
        await lab._ac({"coin": "BTC", "yon": "long", "kaldirac": 5, "giris": 100.0, "ts": time.time()}, {"id": 1}, 0)
        p = m.db.one("SELECT * FROM pozisyon WHERE defter='lab' AND taraf='kaldirac'")
        dj = json.loads(p["durum_json"])
        ok(dj.get("f_h") == int(time.time() // 3600), "gölge açılışında funding saati")
        dj["f_h"] -= 2
        m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        await lab.izle()
        f1 = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],))["durum_json"])["fnd"]
        ok(abs(f1 - 0.001 * 2 * 5) < 1e-12, f"2 saat başı funding ({f1})")
        await KaldiracLab(m).izle()                          # yeniden başlatma
        f2 = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],))["durum_json"])["fnd"]
        ok(abs(f2 - f1) < 1e-12, "yeniden başlatmada fazladan funding yok")

        # spot lab: hiçbir fiyat gelmeyen turda 3 sa fiyatsız gölge −%100 kapanmaz; başka token fiyatı varsa kapanır
        sl = SpotLab.__new__(SpotLab)
        sl.m, sl.say = m, {"acilan": 0, "kapanan": 0, "bosluk": 0, "fiyatsiz": 0, "gec": 0}
        eski = time.time() - 4 * 3600
        from etre2 import kurallar as KR
        kollar = {k: KR.Durum().js() for k in KR.spot_kollar(KR.spot_kural(m.ayar))}
        pid = m.db.ekle("pozisyon", dict(taraf="spot", defter="lab", trader_id=1, varlik="OLU", durum="acik",
                                         acilis_ts=eski, giris_fiyat=1.0, son_fiyat=1.0, son_fiyat_ts=eski, miktar=1.0,
                                         kalan=1.0, maliyet=1.0, durum_json={"kollar": kollar}))
        await sl.izle()
        ok(m.db.one("SELECT durum FROM pozisyon WHERE id=?", (pid,))["durum"] == "acik", "fiyat kaynağı kesik: gölge açık kaldı")
        m.fiyat.px["CANLI"] = 2.0
        m.db.ekle("pozisyon", dict(taraf="spot", defter="lab", trader_id=2, varlik="CANLI", durum="acik",
                                   acilis_ts=time.time(), giris_fiyat=2.0, son_fiyat=2.0, son_fiyat_ts=time.time(), miktar=1.0,
                                   kalan=1.0, maliyet=1.0, durum_json={"kollar": kollar}))
        await sl.izle()
        r = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (pid,))
        ok(r["durum"] == "kapali" and r["cikis_neden"] == "fiyat_yok", f"kaynak çalışırken fiyatsız token kapandı ({r})")

        # öğrenme: kaldıraç 'gecmis' satırları hedefe girmez
        t0 = time.time() - 60 * 3600
        for i in range(20):
            m.db.x("INSERT INTO param_gecmis(ts, taraf, trader_id, puan, param) VALUES (?,?,?,?,?)",
                   (t0, "kaldirac", 100 + i, 50, json.dumps({"p": {"golge": i / 20}})))
            m.db.x("INSERT INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,kaynak) VALUES (?,?,?,?,?,?,?,?)",
                   (-1000 - i, "kaldirac", 100 + i, "ana", 0.5, t0 + 3600, t0 + 7200, "gecmis"))
        mt = OG.agirlik_ogren(m.db, "kaldirac", min_ornek=1)
        ok(mt["n"] == 0, f"geçmiş oynatma eğitim hedefine girmedi (n={mt['n']})")
        m.db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
