"""24 Kas: piyasadan arındırılmış kaldıraç kanıtı (bekci.alfa_karnesi) — yalnız gösterim; boy çarpanını değiştirmez."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import bekci as BK  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.risk import Risk  # noqa: E402

GECEN = KALAN = 0


def ok(kosul, ad):
    global GECEN, KALAN
    if kosul:
        GECEN += 1
    else:
        KALAN += 1
        print("  KALDI:", ad)


def saf():
    # mum içi fiyat + kapsama dışı
    m = [(0.0, 100.0, 110.0), (900.0, 110.0, 120.0)]
    tsl = [x[0] for x in m]
    ok(abs(BK._mum_fiyat_b(tsl, m, 450.0) - 105.0) < 1e-9, "mum içi doğrusal fiyat")
    ok(abs(BK._mum_fiyat_b(tsl, m, 900.0) - 110.0) < 1e-9, "mum başı = açılış")
    ok(BK._mum_fiyat_b(tsl, m, -1.0) is None, "ilk mumdan önce: yok")
    ok(BK._mum_fiyat_b(tsl, m, 900.0 + 900 + 1700) is not None, "son mumdan 30 dk'ya kadar: son kapanış")
    ok(BK._mum_fiyat_b(tsl, m, 900.0 + 900 + 1900) is None, "kapsama dışı: bayat fiyat kullanılmaz")
    ok(BK._alfa_haric("BTC") and BK._alfa_haric("#12") and BK._alfa_haric("@5") and BK._alfa_haric("xyz:ABC")
       and not BK._alfa_haric("ZEC"), "BTC ve tahmin piyasaları hariç")
    # gün kümeli GA
    ok(BK.gun_kumeli_ga([0.0, 86400.0 * 1, 86400.0 * 2], [0.1, 0.2, 0.3]) is None, "5 günden az: GA yok")
    ts = [g * 86400.0 + i for g in range(6) for i in range(10)]
    x = [(0.05 if g % 2 else -0.05) for g in range(6) for _ in range(10)]        # gün içinde tam bağımlı
    ga = BK.gun_kumeli_ga(ts, x)
    ok(ga is not None and ga[0] < 0 < ga[1], f"günler arası oynaklık GA'ya yansır ({ga})")
    ok(BK.gun_kumeli_ga(ts, x) == ga, "tohum sabit: aynı veri aynı GA")
    sabit = BK.gun_kumeli_ga(ts, [0.01] * 60)
    ok(abs(sabit[0] - 0.01) < 1e-12 and abs(sabit[1] - 0.01) < 1e-12, "sabit seri: GA tek nokta")
    # sayfalı mum: tekrar eden mumlar eklenmez, ilerleme yoksa durur
    cagri = []

    class H:
        def post(self, url, timeout, json):
            t0 = json["req"]["startTime"] / 1000
            cagri.append(t0)

            class R:
                def json(self_inner):
                    bas = int(t0 // 900) * 900
                    return [{"t": (bas + i * 900) * 1000, "o": "1", "c": "2"} for i in range(4) if bas + i * 900 <= 9000]
            return R()
    M = BK._hl_mumlar_tum(H(), "BTC", 3600.0, 9000.0)
    ok(len(M) == len({x[0] for x in M}) and M == sorted(M) and M[-1][0] >= 9000 - 1800, f"sayfalı mumlar tekil ve sıralı ({len(M)})")
    ok(len(cagri) <= 12, "sayfa sayısı sınırlı")


def karne():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        now = 1_795_000_000.0
        t0 = now - 6 * 3600
        btc = [(t0 + i * 900, 100.0 + i, 101.0 + i) for i in range(24)]          # her 15 dk +1 (düzgün yükseliş)

        def poz(yon, acilis, kapanis, pnl, sembol="XYZ", gercek=1, trader=1, neden="trader_kapatti", defter="ana", dj=None, kal=2.0):
            return db.ekle("pozisyon", dict(taraf="kaldirac", defter=defter, trader_id=trader, varlik=sembol, sembol=sembol, yon=yon,
                                            durum="kapali", acilis_ts=acilis, kapanis_ts=kapanis, pnl=pnl, maliyet=10.0, kaldirac=kal,
                                            notional=20.0, giris_fiyat=10.0, son_fiyat=10.0, miktar=2.0, kalan=0.0, gelen=0.0,
                                            ucret=0.0, funding=0.0, cikis_neden=neden, gercek=gercek, durum_json=dj or {"secim": 1},
                                            birim="USD"))
        a, k = t0 + 900, t0 + 900 * 5                        # BTC 101 -> 105
        b = 105.0 / 101.0 - 1
        poz("long", a, k, 0.40)                              # ham +%2
        poz("short", a, k, 0.40)                             # ham +%2
        poz("long", a, k, 5.0, sembol="BTC")                 # hariç
        poz("long", a, k, 5.0, sembol="#77")                 # hariç
        poz("long", a, k, 5.0, gercek=0)                     # sim: hariç
        poz("long", a, k, 5.0, trader=0, neden="elle")       # elle: hariç
        poz("long", a - 86400 * 30, k - 86400 * 30, 5.0)     # dönem öncesi: hariç
        poz("long", now + 86400, now + 86400 + 900, 1.0)     # mum kapsamı dışı: ölçülmez
        g1 = poz("long", a, k, None, defter="lab", dj={"secili": 1}, kal=5.0)
        g2 = poz("short", a, k, None, defter="lab", dj={"secili": 0}, kal=5.0)
        g3 = poz("short", a, k, None, defter="lab", dj={"secili": 1}, kal=4.0)
        for pid, sonuc, kol in ((g1, 0.10, "ana"), (g2, 0.10, "ana"), (g3, 4.0, "ana"), (g1, 0.9, "canli")):   # 1 Ara: ikiz 'ana'
            db.ekle("lab_sonuc", dict(pozisyon_id=pid, taraf="kaldirac", trader_id=1, kol=kol, sonuc=sonuc, acilis_ts=a, cikis_ts=k,
                                      neden="trader_kapatti"))
        s = BK.alfa_karnesi(db.yol, now, btc_mum=btc, gercek=1, donem=t0 - 3600)
        g = s["gercek"]
        ok(g["n"] == 2, f"yalnız dönemin gerçek kopya altcoin işlemleri ({g['n']})")
        ok(abs(g["ham_ort"] - 0.02) < 1e-9, f"ham = pnl / notional ({g.get('ham_ort')})")
        ok(abs(g["alfa_ort"] - 0.02) < 1e-9, "long + short eşitken piyasa etkisi ortalamada silinir")
        ok(abs(g["alfa_sapma"] - b) < 1e-9 and g["ham_sapma"] < 1e-12, "long alfa = ham − BTC, short alfa = ham + BTC")
        ok(g["ga"] is None and g["gun"] == 1, "tek gün: GA yok")
        z = s["golge"]
        ok(z["n"] == 2, f"gölge: yalnız seçili + 'ana' kolu (1 Ara) ({z['n']})")
        ok(abs(z["ham_ort"] - (0.10 / 5.0 + 0.5) / 2) < 1e-9, f"gölge ham = sonuc / kaldıraç, ±%50 kırpık ({z.get('ham_ort')})")
        ok(s["beta"] == 1.0 and s["mod"] == "gercek" and "gösterim" in s["not"], "β sabit, mod ve not")
        bos = BK.alfa_karnesi(db.yol, now, btc_mum=[], gercek=1, donem=t0 - 3600)
        ok(bos["gercek"]["n"] == 0 and bos["golge"]["n"] == 0, "mum yoksa işlem ölçülmez (hata yok)")
        sim = BK.alfa_karnesi(db.yol, now, btc_mum=btc, gercek=0, donem=t0 - 3600)
        ok(sim["gercek"]["n"] == 1 and sim["mod"] == "sim", "sim modunda yalnız sim işlemleri")

        # Risk.ozet: alfa yalnız eklenir, karne / çarpan aynı kalır
        class Ayar:
            def get(self, k):
                return {"risk.aktif": True}.get(k)

        class Kasa:
            def mod(self, t):
                return "gercek"

            def ozet(self, t):
                return {"toplam": 1.0, "toplam_usd": 1.0}

        class M:
            pass
        m = M()
        m.ayar, m.kasa, m.db = Ayar(), Kasa(), db
        r = Risk(m)
        once = r.ozet()
        ok("alfa" not in once, "hesap yokken alfa alanı yok")
        c0 = (once["kaldirac"]["carpan"], once["kaldirac"]["duzey"], once["spot"]["carpan"])
        db.meta_yaz("risk_alfa", s)
        r2 = Risk(m)
        sonra = r2.ozet()
        ok(sonra.get("alfa", {}).get("gercek", {}).get("n") == 2, "yeniden başlatmada son hesap meta'dan okunur")
        ok((sonra["kaldirac"]["carpan"], sonra["kaldirac"]["duzey"], sonra["spot"]["carpan"]) == c0, "çarpan ve düzey DEĞİŞMEZ")
        ok(r2.carpan("kaldirac") == c0[0], "carpan() alfa'dan etkilenmez")
        r.alfa = {"gercek": {"n": 9}}
        ok(r.ozet()["alfa"]["gercek"]["n"] == 9, "bekçinin yazdığı güncel değer gösterilir")
        ok(set(r.ozet()) == {"aktif", "spot", "kaldirac", "alfa"}, "özet anahtarları")
        db.kapat()


if __name__ == "__main__":
    saf()
    karne()
    print(f"test_24kas_alfa: {GECEN} geçti, {KALAN} kaldı")
    sys.exit(1 if KALAN else 0)
