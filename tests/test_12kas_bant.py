r"""12 Kas gece: gerçek alımda bant tavanı zincirdeki alt sınıra da uygulanır. Önceden bant yalnız teklifin outAmount'una karşı
denetleniyordu; zincirdeki alt sınır outAmount×(1−400 bps) olduğundan alım bant tavanının ~%4 üstüne dolabiliyordu. Artık alt sınır
(otherAmountThreshold) min_cikis'in altındaysa işlem daha dar kaymayla yeniden kurulur (v2 /build ve v1 /quote yolu); pay
30 bps'ten azsa gönderilmez ('bant'). Satış etkilenmez. Ağ yok, gerçek anahtar yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_12kas_bant.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

# test_11kas_v2'nin sahte ortamı (Jup, Rpc, Cuzdan, ok) — dosya içe aktarılınca kendi testlerini koştuğu için yalnız üst kısmı
_on = (Path(__file__).parent / "test_11kas_v2.py").read_text(encoding="utf-8").split("\nasync def ana():")[0]
exec(compile(_on, "test_11kas_v2_on", "exec"), globals())

from etre2.zincir.yurutucu import MIN_BANT_KAYMA_BPS, _bant_kayma  # noqa: E402


class EsikJup(Jup):  # noqa: F821
    """otherAmountThreshold = outAmount × (1 − slippageBps) — gerçek Jupiter gibi."""

    def __init__(self):
        super().__init__()
        self.bps_v2, self.bps_v1 = [], []

    async def istek(self, method, yol, dusuk=False, **kw):
        y = await super().istek(method, yol, dusuk, **kw)
        if y.status_code == 200:
            b = int(kw["params"]["slippageBps"])
            self.bps_v2.append(b)
            y._g["otherAmountThreshold"] = str(self.out * (10_000 - b) // 10_000)
        return y

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        q = await super().teklif(giris, cikis, ham, bps, dusuk)
        self.bps_v1.append(bps)
        q["otherAmountThreshold"] = str(self.out * (10_000 - bps) // 10_000)
        return q


def saf():
    q = {"outAmount": "1000000", "otherAmountThreshold": "960000"}
    ok(_bant_kayma(q, 400, None) is None, "min_cikis yoksa (satış) dokunulmaz")  # noqa: F821
    ok(_bant_kayma(q, 400, 950_000) is None, "alt sınır bandın üstündeyse olduğu gibi")  # noqa: F821
    b = _bant_kayma(q, 400, 980_000)
    ok(b is not None and 1_000_000 * (10_000 - b) // 10_000 >= 980_000 and b >= 190, f"alt sınır bant tavanına çekildi ({b} bps)")  # noqa: F821
    try:
        _bant_kayma(q, 400, 999_000)
        ok(False, "pay < 30 bps bant hatası bekleniyordu")  # noqa: F821
    except YurutmeHata as e:  # noqa: F821
        ok(e.kod == "bant", "bant tavanına pay < 30 bps -> gönderilmez")  # noqa: F821
    ok(_bant_kayma({"outAmount": "1000000"}, 400, 980_000) is not None, "otherAmountThreshold yoksa outAmount×(1−bps) ile")  # noqa: F821
    ok(MIN_BANT_KAYMA_BPS == 30, "en küçük pay 30 bps")  # noqa: F821


async def yol():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        ayar = Ayar(Path(td) / "s.json")  # noqa: F821
        db = DB(Path(td) / "t.db", SEMA)  # noqa: F821
        jup, rpc = EsikJup(), Rpc()  # noqa: F821
        y = Yurutucu(ayar, db, rpc, jup, Cuzdan(), None)  # noqa: F821
        await y.c.aclose()

        async def kayit(tur, q, kurulan, sender, bahsis, mint, pid, kote=None):
            return {"q": q, "tur": tur}
        y._gonder_kayit = kayit
        mn = int(jup.out * 0.98)                                       # bant tavanına %2 pay (400 bps kaymada %4 açık)
        r = await y._takas("alim", WSOL, "M", 100_000_000, "M", 0.1, None, min_cikis=mn)  # noqa: F821
        ok(jup.bps_v2[0] == 400 and len(jup.bps_v2) == 2 and jup.bps_v2[1] < 200, f"v2 dar kaymayla yeniden kuruldu {jup.bps_v2}")  # noqa: F821
        ok(int(r["q"]["otherAmountThreshold"]) >= mn, "gönderilen işlemin zincir alt sınırı ≥ bant tavanı (v2)")  # noqa: F821
        # bant geniş: tek kurulum, kayma değişmez
        jup.bps_v2.clear()
        await y._takas("alim", WSOL, "M", 100_000_000, "M", 0.1, None, min_cikis=int(jup.out * 0.9))  # noqa: F821
        ok(jup.bps_v2 == [400], f"bandın içinde kalan alt sınırda tek kurulum {jup.bps_v2}")  # noqa: F821
        # satış: min_cikis yok -> kayma olduğu gibi (1500)
        jup.bps_v2.clear()
        await y._takas("satim", "M", WSOL, 1000, "M", 0.1, None)  # noqa: F821
        ok(jup.bps_v2 == [1500], f"satış etkilenmedi {jup.bps_v2}")  # noqa: F821
        # pay çok dar: gönderim yok, v1'e düşülmez
        n = len(jup.bps_v1)
        try:
            await y._takas("alim", WSOL, "M", 100_000_000, "M", 0.1, None, min_cikis=jup.out - 10)  # noqa: F821
            ok(False, "bant hatası bekleniyordu")  # noqa: F821
        except YurutmeHata as e:  # noqa: F821
            ok(e.kod == "bant" and len(jup.bps_v1) == n, "pay < 30 bps: gönderilmedi, v1'e düşülmedi")  # noqa: F821
        # v1 yolu (jup_v2 kapalı): aynı düzeltme teklif tekrarıyla
        ayar.ayarla({"spot.jup_v2": False}, "test")
        sonuc = {}

        async def v1_kur(q, sol, kat):
            sonuc["q"] = q
            return ("tx", 1)
        y._kur_sender = v1_kur
        y._kur_swap = v1_kur
        await y._takas("alim", WSOL, "M", 100_000_000, "M", 0.1, None, min_cikis=mn)  # noqa: F821
        ok(jup.bps_v1[-2:][0] == 400 and jup.bps_v1[-1] < 200, f"v1 dar kaymayla yeniden teklif {jup.bps_v1}")  # noqa: F821
        ok(int(sonuc["q"]["otherAmountThreshold"]) >= mn, "gönderilen teklifin zincir alt sınırı ≥ bant tavanı (v1)")  # noqa: F821


saf()
asyncio.run(yol())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")  # noqa: F821
sys.exit(1 if KALAN else 0)  # noqa: F821
