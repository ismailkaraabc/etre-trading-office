"""24 Kas: net yön dengeleme LAB kolu (etre2/kaldirac/korunma_lab.py) — kâğıt üstünde; gerçek emir yok, kasaya dokunmaz."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import DEFAULTS  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac import korunma_lab as KL  # noqa: E402

GECEN = KALAN = 0
T0 = 1_795_000_000.0 - (1_795_000_000.0 % 3600) + 60      # saat başından 1 dk sonra


def ok(kosul, ad):
    global GECEN, KALAN
    if kosul:
        GECEN += 1
    else:
        KALAN += 1
        print("  KALDI:", ad)


def yakin(a, b, e=1e-9):
    return abs(a - b) < e


def saf():
    d = KL.bos_durum("gercek", T0)
    ok(not KL.adim(d, 5.0, 100.0, T0) and d["q"] == 0, "eşiğin altındaki net: işlem yok")
    ok(KL.adim(d, 50.0, 100.0, T0, taker=0.001, makas_bps=0.0), "net long 50 $ -> işlem")
    ok(yakin(d["q"], -0.5) and yakin(d["px"], 100.0), f"karşı pozisyon short 0,5 BTC ({d['q']})")
    ok(yakin(d["ucret"], 50.0 * 0.001) and d["islem"] == 1, "ücret = işlem tutarı × taker")
    # piyasa %10 düşer: masa long'u 5 $ kaybeder, karşı pozisyon 5 $ kazanır (ücret hariç)
    ok(yakin(KL.kz(d, 90.0), 0.5 * 10 - 0.05), f"short K/Z ({KL.kz(d, 90.0)})")
    # fiyat 90, net hâlâ 50 $ -> eldeki 45 $, fark 5 < eşik: dokunulmaz
    ok(not KL.adim(d, 50.0, 90.0, T0 + 60), "küçük sapma yeniden dengelenmez")
    # net 20 $'a iner: 25 $'lık kısım kapanır, kâr gerçekleşir
    ok(KL.adim(d, 20.0, 90.0, T0 + 120, taker=0.0, makas_bps=0.0), "azaltma")
    kapanan = (45.0 - 20.0) / 90.0
    ok(yakin(d["ger"], kapanan * 10.0) and yakin(d["q"] * 90.0, -20.0) and yakin(d["px"], 100.0), "azaltmada gerçekleşen K/Z, giriş aynı")
    # ters çevirme: net −40 $ (masa net short) -> karşı pozisyon long 40 $
    ger0 = d["ger"]
    kalan = abs(d["q"])
    ok(KL.adim(d, -40.0, 90.0, T0 + 180, taker=0.0, makas_bps=0.0), "ters çevirme")
    ok(yakin(d["q"] * 90.0, 40.0) and yakin(d["px"], 90.0) and yakin(d["ger"], ger0 + kalan * 10.0), "yön değişince yeni giriş fiyatı")
    # büyütme: ağırlıklı ortalama
    ok(KL.adim(d, -80.0, 100.0, T0 + 240, taker=0.0, makas_bps=0.0), "büyütme")
    q_eski = 40.0 / 90.0
    eklenen = (80.0 - q_eski * 100.0) / 100.0
    ok(yakin(d["px"], (q_eski * 90.0 + eklenen * 100.0) / (q_eski + eklenen)), "ağırlıklı ortalama giriş")
    # masa boşaldı: eşiğin altındaki kırıntı da kapanır
    d2 = KL.bos_durum("gercek", T0)
    KL.adim(d2, 12.0, 100.0, T0, taker=0.0, makas_bps=0.0)
    ok(not KL.adim(d2, 6.0, 100.0, T0 + 60), "kırıntı fark: masa doluyken beklenir")
    ok(KL.adim(d2, 0.0, 100.0, T0 + 120, bos=True) and d2["q"] == 0.0, "masa boşalınca tam kapanış")
    ok(not KL.adim(d2, 0.0, 100.0, T0 + 180, bos=True), "boşken yeniden işlem yok")
    # funding: short pozisyon artı funding'de ALIR (fnd eksi = gelir), yalnız saat değişince
    d3 = KL.bos_durum("gercek", T0)
    KL.adim(d3, 100.0, 100.0, T0, taker=0.0, makas_bps=0.0)
    KL.adim(d3, 100.0, 100.0, T0 + 600, fonlama_saat=0.001)
    ok(d3["fnd"] == 0.0, "saat değişmeden funding yok")
    KL.adim(d3, 100.0, 100.0, T0 + 2 * 3600, fonlama_saat=0.001)
    ok(yakin(d3["fnd"], -100.0 * 0.001 * 2), f"2 saatlik funding ({d3['fnd']})")
    ok(yakin(KL.kz(d3, 100.0), 0.2), "funding K/Z'ye yansır")
    ok(not KL.adim(d3, 100.0, 0.0, T0 + 3 * 3600), "fiyat 0: işlem yok")
    # β
    d4 = KL.bos_durum("sim", T0)
    KL.adim(d4, 100.0, 50.0, T0, beta=0.5, taker=0.0, makas_bps=0.0)
    ok(yakin(d4["q"] * 50.0, -50.0), "β = 0,5 -> yarım karşı pozisyon")
    # net yön
    P = [{"varlik": "A", "yon": "long", "kalan": 2.0, "son_fiyat": 9.0, "giris_fiyat": 8.0},
         {"varlik": "B", "yon": "short", "kalan": 1.0, "son_fiyat": 30.0, "giris_fiyat": 25.0},
         {"varlik": "C", "yon": "long", "kalan": 1.0, "son_fiyat": None, "giris_fiyat": 4.0}]
    ok(yakin(KL.net_yon(P, {"A": 10.0}), 2 * 10.0 - 30.0 + 4.0), "net = Σ yön × kalan × fiyat (güncel > son > giriş)")
    ok(KL.net_yon([], {}) == 0.0, "boş masa")


class _HL:
    def __init__(self):
        self.mids = {"BTC": 100.0, "XYZ": 10.0}
        self.bayat = False

    async def mid(self, coin):
        return None if self.bayat else self.mids.get(coin)


class _Ayar:
    def __init__(self):
        self.d = {"kaldirac.korunma_lab": True, "kaldirac.korunma_lab_beta": 1.0, "kaldirac.korunma_lab_esik_usd": 11.0}

    def get(self, k):
        return self.d.get(k)


class _Kasa:
    m = "gercek"

    def mod(self, t):
        return self.m


class _M:
    pass


async def akis():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        m = _M()
        m.db, m.hl, m.ayar, m.kasa, m.hl_meta = db, _HL(), _Ayar(), _Kasa(), {"BTC": {"funding": 0.0}}

        def poz(yon, kalan, gercek=1, durum="acik", defter="ana"):
            return db.ekle("pozisyon", dict(taraf="kaldirac", defter=defter, trader_id=1, varlik="XYZ", sembol="XYZ", yon=yon,
                                            durum=durum, acilis_ts=T0, giris_fiyat=10.0, son_fiyat=10.0, miktar=kalan, kalan=kalan,
                                            maliyet=kalan * 5, kaldirac=2.0, notional=kalan * 10, gercek=gercek, birim="USD"))
        K = KL.KorunmaLab(m)
        await K.tur()
        ok(K.d["q"] == 0 and db.val("SELECT COUNT(*) FROM korunma_lab") == 1, "boş masa: pozisyon yok, seri satırı yazılır")
        a = poz("long", 3.0)                      # +30 $
        poz("short", 1.0)                         # −10 $
        poz("long", 50.0, gercek=0)               # sim: sayılmaz
        poz("long", 50.0, defter="lab")           # lab: sayılmaz
        poz("long", 50.0, durum="kapali")         # kapalı: sayılmaz
        await K.tur()
        ok(yakin(K.d["q"] * 100.0, -20.0), f"net +20 $ -> short 20 $ ({K.d['q'] * 100})")
        s = db.q("SELECT * FROM korunma_lab ORDER BY ts DESC LIMIT 1")[0]
        ok(yakin(s["net_usd"], 20.0) and yakin(s["poz_usd"], -20.0) and s["islem"] == 1 and s["mod"] == "gercek", "seri satırı")
        ok(isinstance(db.meta(KL.META), dict) and yakin(db.meta(KL.META)["q"], K.d["q"]), "durum meta'da")
        n0 = db.val("SELECT COUNT(*) FROM korunma_lab")
        await K.tur()
        ok(db.val("SELECT COUNT(*) FROM korunma_lab") == n0, "işlem yoksa 5 dk dolmadan seri yazılmaz")
        m.hl.bayat = True
        db.guncelle("pozisyon", a, {"kalan": 30.0})
        await K.tur()
        ok(yakin(K.d["q"] * 100.0, -20.0), "BTC fiyatı bayatken tur atlanır")
        m.hl.bayat = False
        # yeniden başlatma: durum meta'dan sürer
        K2 = KL.KorunmaLab(m)
        await K2.tur()
        ok(K2.d["islem"] == 2 and yakin(K2.d["q"] * 100.0, -290.0), f"yeniden başlatmada durum sürer ({K2.d['islem']}, {K2.d['q'] * 100})")
        # kapalı ayar: hiçbir şey yapmaz
        m.ayar.d["kaldirac.korunma_lab"] = False
        db.guncelle("pozisyon", a, {"kalan": 1.0})
        await K2.tur()
        ok(K2.d["islem"] == 2, "ayar kapalıyken tur yok")
        m.ayar.d["kaldirac.korunma_lab"] = True
        # mod değişimi: ölçüm baştan
        _Kasa.m = "sim"
        await K2.tur()
        ok(K2.d["mod"] == "sim" and K2.d["islem"] == 1 and yakin(K2.d["q"] * 100.0, -500.0), "mod değişince durum sıfırlanır, sim pozisyonları sayılır")
        _Kasa.m = "gercek"
        o = K2.ozet()
        ok(o and {"poz_usd", "kz_usd", "ucret_usd", "islem", "gun"} <= set(o), "özet alanları")
        # hiçbir gerçek kayda dokunulmadı
        ok(db.val("SELECT COUNT(*) FROM kasa_hareket") == 0 and db.val("SELECT COUNT(*) FROM olay") == 0, "kasa / olay yazılmaz")
        db.kapat()


def kaynak():
    k = DEFAULTS["kaldirac"]
    ok(k.get("korunma_lab") is True and k.get("korunma_lab_beta") == 1.0 and k.get("korunma_lab_esik_usd") == 11.0, "ayar varsayılanları")
    src = (KOK / "etre2" / "kaldirac" / "korunma_lab.py").read_text(encoding="utf-8")
    ok("borsa" not in src.replace("borsanın", "").replace("borsa tam", "") and "emir_gonder" not in src and "kasa.hareket" not in src,
       "modül borsaya / kasaya uzanmıyor")
    ms = (KOK / "etre2" / "motor.py").read_text(encoding="utf-8")
    ok("self.kal_korunma = KorunmaLab(self)" in ms and 'dongu("kal_korunma", self.kal_korunma.tur, 60' in ms, "motor döngüsü bağlı")


if __name__ == "__main__":
    saf()
    asyncio.run(akis())
    kaynak()
    print(f"test_24kas_korunma: {GECEN} geçti, {KALAN} kaldı")
    sys.exit(1 if KALAN else 0)
