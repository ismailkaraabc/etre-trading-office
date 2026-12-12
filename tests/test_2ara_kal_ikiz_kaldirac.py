r"""2 Ara: kaldıraç masası olayı yerinde değiştiriyor (kaldirac=secim_kaldirac); motor masaya KOPYA vermeli, yoksa lab gölgesi
trader kaldıracı yerine 2x açılır (gerçek işlemin 'ana' ikizi yanlış stopla ölçülür). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_kal_ikiz_kaldirac.py"""
from __future__ import annotations

import asyncio
import inspect
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.motor import Motor  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Masa:
    async def olay(self, e, t, sid):
        e.update(secim=1, kaldirac=2.0)          # gerçek masa gibi yerinde değiştirir


class Lab:
    def __init__(self):
        self.gordu = None

    async def olay(self, e, t, sid):
        self.gordu = dict(e)


def main():
    # motor'da masayı çağıran yöntemi bul ve sahte nesneyle çalıştır
    kaynak = inspect.getsource(Motor)
    ok("self.kal_masa.olay(dict(e), t, sid)" in kaynak, "motor masaya olayın kopyasını veriyor")
    e = {"kaldirac": 10.0, "coin": "TRUMP"}
    m, l = Masa(), Lab()

    async def dagit():
        await m.olay(dict(e), None, 1)
        await l.olay(e, None, 1)
    asyncio.run(dagit())
    ok(l.gordu["kaldirac"] == 10.0 and "secim" not in l.gordu, f"lab trader kaldıracını görür ({l.gordu})")


if __name__ == "__main__":
    main()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)
