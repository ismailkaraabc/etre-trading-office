r"""2 Ara: kaldıraç seçim kilidi yalnız denetim + yer ayırmaya kadar tutulur (kaldirac/masa._kilitli). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_kal_kilit.py"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


async def kos():
    M = KaldiracMasa.__new__(KaldiracMasa)
    M._secim_kilit = asyncio.Lock()
    M._kilit_birak = {}
    zaman = {}

    async def giris(sid, bekle, yer_ayir=True):
        zaman[f"bas{sid}"] = time.monotonic()
        await asyncio.sleep(0.05)                       # denetim
        if yer_ayir:
            M._kilit_birak.pop(sid)()                   # 'aciliyor' yazıldı
        await asyncio.sleep(bekle)                      # borsa / maker beklemesi
        zaman[f"bit{sid}"] = time.monotonic()

    t0 = time.monotonic()
    await asyncio.gather(M._kilitli(1, giris(1, 0.8)), M._kilitli(2, giris(2, 0.8)))
    ok(zaman["bas2"] - t0 < 0.3, f"ikinci giriş birincinin emir beklemesini beklemez ({zaman['bas2'] - t0:.2f} sn)")
    ok(not M._secim_kilit.locked() and not M._kilit_birak, "kilit ve kayıt temiz")

    # yer ayırmadan biten (atlanan) giriş: kilit yine bırakılır; sıralama korunur
    t0 = time.monotonic()
    await asyncio.gather(M._kilitli(3, giris(3, 0.0, yer_ayir=False)), M._kilitli(4, giris(4, 0.0, yer_ayir=False)))
    ok(zaman["bas4"] >= zaman["bit3"] - 1e-6, "yer ayırmayan girişler sırayla denetlenir")
    ok(not M._secim_kilit.locked(), "atlanan girişte kilit bırakılır")

    async def hata(sid):
        await asyncio.sleep(0.01)
        raise RuntimeError("x")
    try:
        await M._kilitli(5, hata(5))
    except RuntimeError:
        pass
    ok(not M._secim_kilit.locked() and not M._kilit_birak, "hata olursa kilit bırakılır")


asyncio.run(kos())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
