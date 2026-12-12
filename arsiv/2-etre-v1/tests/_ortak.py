"""Test yardımcıları: bağımsız betik düzeni (pytest yok): check(ad, koşul), FAILS, bitir()."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
FAILS = []


def check(name, cond):
    print(("  ✓ " if cond else "  ✗ ") + name)
    if not cond:
        FAILS.append(name)


def bitir():
    print("HATA:", FAILS if FAILS else "yok")
    sys.exit(1 if FAILS else 0)
