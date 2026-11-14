"""İleri test bootstrap'ı (29 Eki numpy hızlandırması): ön kayıttaki çekimlerle (random.choices, tohum 24) birebir aynı."""
from __future__ import annotations

import random
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import ileri_test as IT  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


r0 = random.Random(5)
A = [r0.uniform(-1, 3) for _ in range(120)]
B = [r0.uniform(-1, 3) for _ in range(3000)]
rnd = random.Random(24)
eski = sorted(st.mean(rnd.choices(A, k=len(A))) - st.mean(rnd.choices(B, k=len(B))) for _ in range(200))
yeni = IT._bootstrap(A, B, n=200)
ok(len(yeni) == 200 and max(abs(x - y) for x, y in zip(eski, yeni)) < 1e-12, "bootstrap eski hesapla aynı")

B2 = [r0.uniform(-1, 3) for _ in range(74000)]
t = time.time()
IT._bootstrap(A, B2)
ok(time.time() - t < 15, f"2000 örnekleme, B 74 bin: {time.time() - t:.1f} sn (eskisi ~100 sn)")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
