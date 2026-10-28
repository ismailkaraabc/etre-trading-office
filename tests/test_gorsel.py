"""Görsel motor testleri (24 Eki tarama 14): Telegram sahneleri aynı anda birden çok iş parçacığında çizilirken ortak
önbellek temizlense de çökmez; sahnedeki kişiler listesi her çizimin kendisine aittir; Telegram kartı ve oda resmi üretilir.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_gorsel.py"""
from __future__ import annotations

import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.gorsel import izo  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


hatalar = []
dur = threading.Event()


def temizleyici():
    while not dur.is_set():
        izo.onbellek_sifirla()
        dur.wait(0.01)


def ciz(saat):
    try:
        im = izo.sahne(saat=saat, etiket=False)
        return im.info.get("kisiler")
    except Exception as e:  # noqa: BLE001
        hatalar.append(repr(e))
        return None


t = threading.Thread(target=temizleyici, daemon=True)
t.start()
with ThreadPoolExecutor(4) as ex:
    sonuc = list(ex.map(ciz, [10, 21, 3, 11, 22, 4, 12, 23]))
dur.set()
t.join()
ok(not hatalar, f"eşzamanlı çizim + önbellek temizleme çökmedi ({hatalar[:2]})")
gunduz, gece = sonuc[0], sonuc[2]
ok(gunduz is not None and gece is not None and {k for k, *_ in gunduz} != {k for k, *_ in gece},
   "her çizimin kişi listesi kendine ait (gündüz ≠ gece vardiyası)")
png = izo.oda_resmi(None, None, balonlar=2)
ok(isinstance(png, (bytes, bytearray)) and png[:4] == b"\x89PNG", "bütün ofis resmi (balonlu) üretildi")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
