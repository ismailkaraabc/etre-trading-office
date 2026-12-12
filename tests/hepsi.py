"""Bütün testler tek komutla (24 Eki tarama 15): her test dosyası ayrı süreçte çalışır (çoğu sys.exit ile biter, ağ yok),
sonuçlar tek tabloda toplanır; çıkış kodu 0 = hepsi geçti. Ayrıca motorun içe aktarma testi (gözetmenin yaptığıyla aynı).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\hepsi.py"""
from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
PY = sys.executable


def calistir(dosya: Path) -> tuple[bool, str, float]:
    t0 = time.time()
    try:
        r = subprocess.run([PY, "-X", "utf8", str(dosya)], cwd=str(KOK), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600)
    except subprocess.TimeoutExpired:
        return False, "zaman aşımı (600 sn)", time.time() - t0
    son = [x for x in (r.stdout or "").strip().splitlines() if x.strip()]
    ozet = son[-1] if son else (r.stderr or "").strip().splitlines()[-1:] and (r.stderr or "").strip().splitlines()[-1] or "?"
    return r.returncode == 0, ozet, time.time() - t0


def main() -> int:
    dosyalar = sorted((KOK / "tests").glob("test_*.py"))
    toplam_gecen = basarisiz = 0
    for d in dosyalar:
        ok, ozet, sn = calistir(d)
        m = re.search(r"(\d+) (?:test )?geçti", ozet)
        toplam_gecen += int(m.group(1)) if m else 0
        basarisiz += 0 if ok else 1
        print(f"{'✓' if ok else '✗'} {d.name:28s} {sn:5.1f} sn  {ozet}")
    sys.path.insert(0, str(KOK))
    from calistir import TEST                          # gözetmenin içe aktarma testi
    r = subprocess.run([PY, "-X", "utf8", "-c", TEST], cwd=str(KOK), capture_output=True, text=True)
    ice = r.returncode == 0
    print(f"{'✓' if ice else '✗'} içe aktarma testi (gözetmen)")
    print(f"\n{len(dosyalar)} dosya, {toplam_gecen} test geçti, {basarisiz} dosya başarısız" + ("" if ice else " · İÇE AKTARMA HATASI"))
    return 0 if basarisiz == 0 and ice else 1


if __name__ == "__main__":
    sys.exit(main())
