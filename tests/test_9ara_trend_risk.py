"""9 Ara: trend oynaklığa göre risk eşitleme (kaldirac.trend_risk_k) — oynaklık, kaldıraç, paylar, esitle'nin trend_ac çağrısı."""
from __future__ import annotations

import asyncio
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.kaldirac import trend as T  # noqa: E402

GUN = T.GUN_MS
SA = T.SAAT_MS


def _mumlar(gunluk_kapanis: list[float], simdi_ms: int) -> list[dict]:
    """gunluk_kapanis[0] = en eski; her gün tek saatlik mum (kapanış), son mum şimdi − 1 gün."""
    n = len(gunluk_kapanis)
    return [{"t": simdi_ms - (n - i) * GUN - SA, "c": c} for i, c in enumerate(gunluk_kapanis)]


def test_oynaklik_sabit_getiri_sifir():
    now = 1_800_000_000_000
    seri = [100 * 1.01 ** i for i in range(40)]
    s = T.oynaklik(_mumlar(seri, now), seri[-1] * 1.01, now)
    assert s is not None and s < 1e-9


def test_oynaklik_bilinen_seri():
    now = 1_800_000_000_000
    seri = [100.0]
    for i in range(40):
        seri.append(seri[-1] * (1.05 if i % 2 else 0.95))
    s = T.oynaklik(_mumlar(seri, now), seri[-1] * 1.05, now)
    assert 0.048 < s < 0.054                                  # ±%5 gün (geriye oran: +0,05 / +0,0526 / −0,0476)


def test_oynaklik_kisa_gecmis_none():
    now = 1_800_000_000_000
    assert T.oynaklik(_mumlar([100, 101, 102, 103, 104], now), 105, now) is None
    assert T.oynaklik([], 100, now) is None


def test_risk_kaldirac():
    # BTC σ %3, K 3: istenen ≈ 1/(0.1125 + 1/80) = 8 -> tavan 5 (ayar), coin maks 40 − 1
    assert T.risk_kaldirac(0.03, 3, 40, 5, 1) == 5
    # STRK σ %13, K 3: 1/(0.4875 + 0.05) ≈ 1,86 -> 1 (aşağı)
    assert T.risk_kaldirac(0.13, 3, 10, 5, 1) == 1
    # ENA σ %5,1, K 3: 1/(0.191 + 0.05) ≈ 4,1 -> 4
    assert T.risk_kaldirac(0.051, 3, 10, 5, 1) == 4
    # coin tavanı: maks 3, maks_alti 1 -> en çok 2
    assert T.risk_kaldirac(0.01, 3, 3, 5, 1) == 2
    # stop gerçekten en az K σ uzakta (tavana takılmayan durumda)
    for sig in (0.02, 0.04, 0.07, 0.1):
        lev = T.risk_kaldirac(sig, 3, 50, 50, 1)
        d = 0.8 * (1 / lev - 1 / 100)
        assert d >= 3 * sig - 1e-9


def test_risk_paylari():
    yon = {"A": "long", "B": "short", "C": "belirsiz", "D": "long"}
    sig = {"A": 0.02, "B": 0.04, "C": 0.04, "X": 0.01}      # D σ'sız, X listede değil
    p = T.risk_paylari(sig, yon, 4)
    assert set(p) == {"A", "B", "C"}
    assert math.isclose(sum(p.values()), 3 / 4)
    assert math.isclose(p["A"], 2 * p["B"])                  # 1/σ
    # dolar risk eşit: pay × σ sabit
    assert math.isclose(p["A"] * 0.02, p["B"] * 0.04)
    assert T.risk_paylari({}, yon, 4) == {}
    assert T.risk_paylari(sig, yon, 0) == {}


class _Ayar(dict):
    def get(self, a, v=None):
        if "." in a:
            b, c = a.split(".", 1)
            return self[b].get(c, v)
        return super().get(a, v)


class _Masa:
    def __init__(self):
        self.ac = []

    def acik(self):
        return []

    async def trend_ac(self, coin, yon, n, oran=None, lev=None):
        self.ac.append((coin, yon, n, oran, lev))


class _M:
    def __init__(self, k):
        self.ayar = _Ayar({"kaldirac": {"trend_kat": 3.0, "maks_kaldirac": 5.0, "maks_alti": 1.0, **k}})
        self.hl_meta = {"BTC": {"maks_kaldirac": 40}, "STRK": {"maks_kaldirac": 10}}
        self.kal_masa = _Masa()


def test_esitle_kapaliyken_eski_boy():
    m = _M({"trend_risk_k": 0})
    asyncio.run(T.Trend(m).esitle({"BTC": "long", "STRK": "short"}, {"BTC": 0.03, "STRK": 0.13}))
    assert sorted(m.kal_masa.ac) == [("BTC", "long", 2, None, None), ("STRK", "short", 2, None, None)]


def test_esitle_risk_esit():
    m = _M({"trend_risk_k": 3})
    asyncio.run(T.Trend(m).esitle({"BTC": "long", "STRK": "short"}, {"BTC": 0.03, "STRK": 0.13}))
    a = {c: (o, l) for c, _, _, o, l in m.kal_masa.ac}
    assert a["BTC"][1] == 5 and a["STRK"][1] == 1
    # brüt = oran × lev × kasa; toplam brüt = kasa × trend_kat
    brut = {c: o * l for c, (o, l) in a.items()}
    assert math.isclose(sum(brut.values()), 3.0)
    assert math.isclose(brut["BTC"] * 0.03, brut["STRK"] * 0.13)


def test_esitle_sigsiz_coin_eski_boy():
    m = _M({"trend_risk_k": 3})
    asyncio.run(T.Trend(m).esitle({"BTC": "long", "STRK": "short"}, {"BTC": 0.03}))
    a = {c: (o, l) for c, _, _, o, l in m.kal_masa.ac}
    assert a["STRK"] == (None, None)                          # σ yok -> eşit boy yolu
    assert a["BTC"][0] is not None


def test_tasi_tek_sefer():
    import json as js

    class Masa2(_Masa):
        def __init__(self):
            super().__init__()
            self.kapanan = []
            self.cikis_ts = {(0, "STRK"): 1e12}
            self.poz = [{"varlik": "STRK", "yon": "short", "kaldirac": 4.0, "durum_json": js.dumps({"trend": 2})},
                        {"varlik": "BTC", "yon": "long", "kaldirac": 5.0, "durum_json": js.dumps({"trend": 2})}]

        def acik(self):
            return [p for p in self.poz if p["varlik"] not in self.kapanan]

        async def _kapat(self, p, oran, neden):
            self.kapanan.append(p["varlik"])
            assert neden == "trend_risk"

    class Db:
        def __init__(self):
            self.olaylar = []

        def olay(self, *a, **k):
            self.olaylar.append(a)

    m = _M({"trend_risk_k": 3, "trend_risk_tasi": True})
    m.kal_masa = Masa2()
    m.db = Db()
    yazilan = {}
    m.ayar.ayarla = lambda d, kim="": yazilan.update(d)
    asyncio.run(T.Trend(m).esitle({"BTC": "long", "STRK": "short"}, {"BTC": 0.03, "STRK": 0.13}))
    assert m.kal_masa.kapanan == ["STRK"]                    # BTC zaten 5x: dokunulmaz
    assert (0, "STRK") not in m.kal_masa.cikis_ts
    assert [c for c, *_ in m.kal_masa.ac] == ["STRK"] and m.kal_masa.ac[0][4] == 1
    assert yazilan == {"kaldirac.trend_risk_tasi": False} and m.db.olaylar

if __name__ == "__main__":
    import traceback
    gecen, kalan = 0, []
    for ad, f in sorted(globals().items()):
        if ad.startswith("test_") and callable(f):
            try:
                f()
                gecen += 1
            except Exception:  # noqa: BLE001
                kalan.append(ad)
                traceback.print_exc()
    from etre2.ayar import ayar_denetle
    if ayar_denetle({"kaldirac.trend_risk_k": 3}) is None and ayar_denetle({"kaldirac.trend_risk_k": 50}) is not None:
        gecen += 1
    else:
        kalan.append("ayar_siniri")
    print(f"{gecen} test geçti, {len(kalan)} başarısız {kalan}")
    sys.exit(1 if kalan else 0)
