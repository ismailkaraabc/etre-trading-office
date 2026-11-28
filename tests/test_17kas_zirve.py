"""17 Kas: bozuk tek fiyat okuması spot pozisyon zirvesini bozmasın (HYPE 98sMhvDw: 70 $ / 342.466 $ -> zirve x4905).
(1) satış teklifi okumayı yalanlarsa son_x / zirve teklifle yazılır, (2) merdiven satılmamışken ilk basamağın üstündeki zirve
teyitsizdir -> sıfırlanır, (3) gerçek yükselişte merdiven yine satar, (4) alım dolumu sıçrama referansıdır. Ağ yok."""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK))

import test_v3_usdc_risk as T  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class OkumaBozukFiyat(T.SahteFiyat):
    """Okuma (fiyatlar) 'okuma' sözlüğünden; Jupiter teklifi T.SahteJup ile gerçek fiyattan (px)."""

    def __init__(self):
        super().__init__()
        self.okuma = {}

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.okuma.get(m, self.px[m]) for m in mintler if m in self.px}


async def senaryo():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, T.USDC_AYAR)
        m.fiyat = OkumaBozukFiyat()
        m.jup = T.SahteJup(m.fiyat)
        m.kasa.fiyat = m.fiyat
        m.kasa.baslat("spot")
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        m.fiyat.px["H"] = 70.0
        await m.spot_masa.sinyal(T.sinyal(m, t, "H", "h1", 5000.0), t, True)
        p = T.poz(m, "H")
        ok(p and p["durum"] == "acik", "pozisyon açıldı")

        # (1) bozuk okuma x4900, teklif gerçek fiyattan -> satış yok, zirve/son_x teklifle
        m.fiyat.okuma["H"] = 70.0 * 4900
        await m.spot_masa.izle()
        p = T.poz(m, "H")
        ok(p["durum"] == "acik" and (p["kalan"] or 0) == (p["miktar"] or 0), "bozuk okumayla satış yok")
        ok(p["zirve"] < 1.2, f"zirve bozuk okumayla yazılmadı ({p['zirve']:.3f})")
        ok(p["son_x"] < 1.2, f"son_x teklifle yazıldı ({p['son_x']:.3f})")

        # (2) eski sürümden kalan bozuk zirve (merdiven satılmamış) sıfırlanır
        m.fiyat.okuma.pop("H")
        m.db.guncelle("pozisyon", p["id"], {"zirve": 4905.29})
        await m.spot_masa.izle()
        p = T.poz(m, "H")
        ok(p["durum"] == "acik" and p["zirve"] < 1.2, f"teyitsiz zirve sıfırlandı ({p['zirve']:.3f})")

        # (3) gerçek 3,5x (okuma da teklif de) -> merdiven ilk basamağı satar, zirve 3,5 civarı kalır
        m.fiyat.px["H"] = 70.0 * 3.5
        await m.spot_masa.izle()
        p = T.poz(m, "H")
        ok((p["merdiven"] or 0) >= 1, f"gerçek yükselişte merdiven sattı (mer {p['merdiven']})")
        ok(p["zirve"] > 3.0, f"gerçek zirve korundu ({p['zirve']:.3f})")
        await m.spot_masa.izle()
        p = T.poz(m, "H")
        ok(p["zirve"] > 3.0, f"merdiven satıldıktan sonra zirve sıfırlanmaz ({p['zirve']:.3f})")


def referans_testi():
    f = Fiyat(None, None, None)
    now = time.time()
    ok(f._makul("Y", 342466.0, now, "dex"), "referanssız ilk okuma kabul edilir (eski davranış)")
    f = Fiyat(None, None, None)
    f.referans("Y", 70.0, now)
    ok(not f._makul("Y", 342466.0, now + 7, "dex"), "dolum referansı varken x4900 okuma reddedilir")
    ok(f._makul("Y", 70.5, now + 8, "jup"), "doğru okuma kabul edilir")
    asyncio.run(f.c.aclose())


def main():
    asyncio.run(senaryo())
    referans_testi()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
