"""19 Kas: lab sadeleştirme — kaldıraç 'canli' kolu (canlı masa ikizi), aktif kol listesi, trader kartı karar özeti. Ağ yok.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_19kas_lab_sade.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.odalar import karar_ozeti  # noqa: E402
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
        self.mids, self.mids_ts = {"SKY": 100.0}, time.time()

    async def mid(self, coin):
        return self.mids.get(coin)

    async def tum_mid(self):
        self.mids_ts = time.time()


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.hl = HL()
        self.hl_meta = {"SKY": {"maks_kaldirac": 10, "funding": 0.0}}
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kal_lab = KaldiracLab(self)

    def kadro_lab_sonuc(self, *a):
        pass


def kural_testleri():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        A = Ayar(Path(td) / "s.json")
        kol = KR.kaldirac_kollar(KR.kaldirac_kural(A), 48)
        c = kol["canli"]
        ok(c.ayna and c.maks_saat == 48 and c.sureli_stop == () and c.sureli_kar == () and c.ana_r == float("inf")
           and c.zirve_kur == float("inf"), "canli: yalnız ayna + süre (ana para / zirve / süreli yok)")
        k5 = KR.secim_stop(c, 5, 10, 10.0)
        ok(abs(k5.stop - 0.5) < 1e-9, f"5x gölgede %10 fiyat stopu = r −0,5 ({k5.stop})")
        D = KR.Durum(zirve=0.0)
        KR.kaldirac_adim(D, -0.45, 1, k5)
        ok(not D.bitti, "fiyat −%9 (5x r −0,45): açık")
        KR.kaldirac_adim(D, -0.51, 2, k5)
        ok(D.bitti and D.neden == "stop", "fiyat −%10,2: stop")
        D = KR.Durum(zirve=0.0)
        KR.kaldirac_adim(D, 0.9, 30, k5)
        ok(not D.bitti, "büyük kârda ana para / zirve satışı yok")
        KR.kaldirac_adim(D, 0.2, 49, k5)
        ok(D.bitti and D.neden == "maks_sure", "48 sa dolunca çık")
    ok(set(KR.SPOT_AKTIF_KOLLAR) <= set(KR.spot_kollar(KR.SpotKural())), "aktif spot kolları tanımlı")
    ok(set(KR.KAL_AKTIF_KOLLAR) <= set(KR.kaldirac_kollar(KR.KaldiracKural())), "aktif kaldıraç kolları tanımlı")
    ok("kopya" in KR.SPOT_AKTIF_KOLLAR and "dipq" in KR.SPOT_AKTIF_KOLLAR and "dip3" in KR.SPOT_AKTIF_KOLLAR,
       "kopya + dip3/dipq sürer")


async def lab_testleri():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        t = m.kayit.ekle("kaldirac", "0xaa", "tr", "0xaa", "test", durum="izleniyor", takip="hl")
        now = time.time()
        e = {"adres": "0xaa", "coin": "SKY", "eylem": "open", "yon": "long", "once": 0.0, "sonra": 1.0, "px": 100.0,
             "giris": 100.0, "kaldirac": 5, "ts": now}
        sid = m.db.ekle("sinyal", dict(uid="a1", taraf="kaldirac", trader_id=t["id"], ts=now, yon="open", varlik="SKY"))
        await m.kal_lab.olay(e, t, sid)
        p = m.db.one("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='lab'")
        kl = set(json.loads(p["durum_json"])["kollar"])
        ok(kl == set(KR.KAL_AKTIF_KOLLAR), f"yeni gölgede yalnız aktif kollar ({sorted(kl)})")
        # fiyat −%11: canli (fiyat stopu %10) kapanır; ana (teminat stopu %30, 5x -> fiyat %6) zaten kapanır
        m.hl.mids["SKY"] = 89.0
        await m.kal_lab.izle()
        r = {x["kol"]: x for x in m.db.q("SELECT kol, sonuc, neden FROM lab_sonuc")}
        ok("canli" in r and r["canli"]["neden"] == "stop", f"canli: fiyat −%11 -> stop ({r.get('canli')})")
        # ikinci gölge: trader kapatınca canli da kapanır
        m.hl.mids["SKY"] = 100.0
        sid2 = m.db.ekle("sinyal", dict(uid="a2", taraf="kaldirac", trader_id=t["id"], ts=now, yon="open", varlik="SKY"))
        await m.kal_lab.olay(dict(e, ts=time.time()), t, sid2)
        m.hl.mids["SKY"] = 103.0
        await m.kal_lab.olay(dict(e, eylem="close", once=1.0, sonra=0.0), t, sid2)
        r2 = m.db.one("SELECT l.sonuc, l.neden, p.kaldirac FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                      " WHERE l.kol='canli' ORDER BY l.cikis_ts DESC, l.pozisyon_id DESC LIMIT 1")
        ok(r2 and r2["neden"] == "trader_kapatti", f"canli: trader kapatınca kapanır ({dict(r2) if r2 else None})")
        # kart özeti: 2x'e çevrilmiş sonuç
        k = karar_ozeti(m, m.kayit.get(t["id"]))
        g = k["golge"]
        ok(k["tur"] == "kaldirac" and k["kol"] == "canli" and len(g) == 2, f"kart: canli gölgeleri ({len(g)})")
        son = [x for x in g if x["neden"] == "trader_kapatti"][0]["sonuc"]
        beklenen = r2["sonuc"] / r2["kaldirac"] * 2
        ok(abs(son - beklenen) < 1e-9 and 0.05 < son < 0.06, f"kart: sonuç masanın 2x'ine çevrilir ({son:.4f})")
        m.db.kapat()


def kart_kaynak():
    js = (KOK / "etre2" / "web" / "odalar.js").read_text(encoding="utf-8")
    ok("Canlı kural gölgesi" in js and "Seçimli kopya" in js and "Gerçek teklif gölgesi (kopya)" in js, "kart metinleri")
    ok('olcu("Lab testi"' not in js, "eski 'Lab testi' kartta yok")


async def ana():
    kural_testleri()
    await lab_testleri()
    kart_kaynak()


def main():
    asyncio.run(ana())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
