"""ETRE v2 · Trading Office — spot meme token + kaldıraçlı kopya ticaret ofisi (tek motor, tek düzen)."""
from pathlib import Path

SURUM = "2.0.0"
AD = "ETRE v2 · Trading Office"

KOK = Path(__file__).resolve().parent.parent          # EtreV2/
VERI = KOK / "veri"                                     # çalışma verisi (veritabanı, kayıtlar, görseller)
VERI.mkdir(exist_ok=True)
