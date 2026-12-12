"""9 Ara: boyut.tavan_kasa_usd 0 = sınırsız (kullanıcı: "10.000 $ sınırını kaldır, orada da büyümeye devam etsin"). Ağ yok.

1. Tavan 10.000 iken 20.000 $ kasada trend tutarı 10.000 üstünden, fazla para 10.000.
2. Tavan 0 iken tutar kasanın tamamından, fazla para 0; islem_usd de sınırsız.
3. Ayar kapısı: 0 ve 100+ geçer, 0 < v < 100 ve eksi reddedilir.
4. Kaldıraç çekim tamponu 0'ı 10.000'e çevirmez.
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar, ayar_denetle  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2 import kal_cekim  # noqa: E402

GECEN = 0
KALAN: list[str] = []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Fiyat:
    async def sol_usd(self):
        return 100.0

    def sol_usd_hizli(self):
        return 100.0


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        ayar = Ayar(Path(td) / "s.json")
        ayar.data["genel"]["mod_kaldirac"] = "gercek"
        db = DB(Path(td) / "t.db", SEMA)
        db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=200.0, usd=20000.0, mod="gercek"))
        kasa = Kasa(ayar, db, Fiyat())
        kasa.zincir_bakiye["kaldirac"] = 20000.0
        oran = 3.0 / (20 * 5)                                   # trend: kat 3, 20 coin, 5x -> teminat oranı

        ayar.data["boyut"]["tavan_kasa_usd"] = 10000.0
        marj, engel = kasa.tutar("kaldirac", oran=oran, lev=5.0, maruziyet=False, marj_tavani=False)
        ok(engel is None and abs(marj - 10000 * oran) < 1e-6, f"tavan 10.000: teminat 10.000 üstünden ({marj:.2f})")
        ok(abs(kasa.ozet("kaldirac")["fazla_usd"] - 10000) < 1e-6, "tavan 10.000: fazla para 10.000")
        i10 = kasa.islem_usd(20000)

        ayar.data["boyut"]["tavan_kasa_usd"] = 0
        marj, engel = kasa.tutar("kaldirac", oran=oran, lev=5.0, maruziyet=False, marj_tavani=False)
        ok(engel is None and abs(marj - 20000 * oran) < 1e-6, f"tavan 0: teminat kasanın tamamından ({marj:.2f})")
        ok(kasa.ozet("kaldirac")["fazla_usd"] == 0, "tavan 0: fazla para yok")
        ok(kasa.islem_usd(20000) > i10, "tavan 0: islem_usd de büyür")
        ok(kasa.tavan_usd() == float("inf"), "tavan 0 = sonsuz")

        m = type("M", (), {})()
        m.kasa, m.ayar = kasa, ayar
        ayar.data["kaldirac"]["secim_marj_oran"], ayar.data["kaldirac"]["secim_maks_poz"] = 0.5, 10
        ok(abs(kal_cekim.tampon_usd(m) - 2 * 20000 * 0.5 / 10) < 1e-6, "çekim tamponu 0'ı 10.000'e çevirmez")

    ok(ayar_denetle({"boyut.tavan_kasa_usd": 0}) is None, "ayar: 0 geçer")
    ok(ayar_denetle({"boyut.tavan_kasa_usd": 250000}) is None, "ayar: 250.000 geçer")
    ok(ayar_denetle({"boyut.tavan_kasa_usd": 50}) is not None, "ayar: 50 reddedilir")
    ok(ayar_denetle({"boyut.tavan_kasa_usd": -1}) is not None, "ayar: eksi reddedilir")
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
