"""3D karakter karelerini önceden çizip önbelleğe yazar (paralel). Motor/atlas sonra yalnız önbellekten okur.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\karakter3d_on.py [işçi sayısı]"""
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _is(arg):
    from etre2.gorsel import karakter3d as K3
    k, gor, poz, kare = arg
    K3.sprite(k, gor, poz, kare, 1)
    return 1


def isler():
    from etre2.gorsel import izo
    kars = [p["gorunum"] for p in izo._personel()]
    for taraf in ("spot", "kaldirac"):
        kars += [izo.trader_gorunum(taraf, i) for i in range(24)]
    return [(k, g, p, n) for k in kars for g, p, n in izo.KARELER]


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    liste = isler()
    t0 = time.time()
    with Pool(n) as havuz:
        for i, _ in enumerate(havuz.imap_unordered(_is, liste, chunksize=4), 1):
            if i % 100 == 0:
                print(f"{i}/{len(liste)} ({time.time() - t0:.0f} sn)", flush=True)
    print(f"tamam: {len(liste)} kare, {time.time() - t0:.0f} sn", flush=True)
