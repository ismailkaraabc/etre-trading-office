"""19 Kas: spot 24 sa kalabalık süzgeci (spot.kalabalik_24sa). Ağ yok.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_19kas_kalabalik.py"""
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

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def doldur(m, mint, n, usd=2000.0, kaynak="zincir-ws", once_sn=3600):
    now = time.time()
    for i in range(n):
        m.db.ekle("sinyal", dict(uid=f"k{mint}{i}{time.time_ns()}", taraf="spot", trader_id=10_000 + i, ts=now - once_sn,
                                 alinan_ts=now - once_sn, yon="buy", varlik=mint, sembol=mint, usd=usd, fiyat_usd=0.001,
                                 kaynak=kaynak))


async def senaryo():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, T.USDC_AYAR)
        m.kasa.baslat("spot")
        ok(int(m.ayar.get("spot.kalabalik_24sa")) == 30, "varsayılan eşik 30")
        for mint, n, usd, kaynak, once, beklenen, ad in (
                ("A", 30, 2000.0, "zincir-ws", 3600, None, "24 sa'te 30 farklı trader -> girilmez"),
                ("B", 29, 2000.0, "zincir-ws", 3600, "acik", "29 trader -> girilir"),
                ("C", 40, 500.0, "zincir-ws", 3600, "acik", "1000 $ altı alımlar sayılmaz"),
                ("D", 40, 2000.0, "zincir-pump", 3600, "acik", "pump akışı alımları sayılmaz"),
                ("E", 40, 2000.0, "zincir-ws", 30 * 3600, "acik", "24 saatten eski alımlar sayılmaz")):
            m.fiyat.px[mint] = 0.001
            t = m.kayit.ekle("spot", f"W{mint}", f"tr{mint}", f"W{mint}", "test", durum="izleniyor", takip="zincir")
            doldur(m, mint, n, usd, kaynak, once)
            s = T.sinyal(m, t, mint, f"s{mint}", 5000.0)
            await m.spot_masa.sinyal(s, t, True)
            p = T.poz(m, mint)
            karar = m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],))
            if beklenen is None:
                ok(p is None and karar["karar_neden"] == "kalabalik_24sa", f"{ad} ({karar['karar']}, {karar['karar_neden']})")
            else:
                ok(p is not None and p["durum"] == beklenen, f"{ad} ({karar['karar']}, {karar['karar_neden']})")
        m.ayar.ayarla({"spot.kalabalik_24sa": 0}, "test")
        m.fiyat.px["F"] = 0.001
        t = m.kayit.ekle("spot", "WF", "trF", "WF", "test", durum="izleniyor", takip="zincir")
        doldur(m, "F", 50)
        s = T.sinyal(m, t, "F", "sF", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        ok(T.poz(m, "F") is not None, "eşik 0 = kapalı")

        # likidite üst sınırı (spot.kopya_maks_lik 1 M $)
        ok(float(m.ayar.get("spot.kopya_maks_lik")) == 1_000_000.0, "varsayılan likidite üst sınırı 1 M $")

        async def lik2m(mint):
            return 2_000_000.0

        eski = m.spot_masa._likidite
        m.spot_masa._likidite = lik2m
        m.fiyat.px["G"] = 0.001
        t = m.kayit.ekle("spot", "WG", "trG", "WG", "test", durum="izleniyor", takip="zincir")
        s = T.sinyal(m, t, "G", "sG", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        k = m.db.one("SELECT karar_neden FROM sinyal WHERE id=?", (s["id"],))
        ok(T.poz(m, "G") is None and k["karar_neden"] == "yuksek_likidite", f"2 M $ likidite -> girilmez ({k['karar_neden']})")
        m.ayar.ayarla({"spot.kopya_maks_lik": 0}, "test")
        m.fiyat.px["H"] = 0.001
        t = m.kayit.ekle("spot", "WH", "trH", "WH", "test", durum="izleniyor", takip="zincir")
        s = T.sinyal(m, t, "H", "sH", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        ok(T.poz(m, "H") is not None, "üst sınır 0 = kapalı")
        m.spot_masa._likidite = eski
        m.db.kapat()


def main():
    asyncio.run(senaryo())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
