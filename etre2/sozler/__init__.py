"""Karakter sözleri: her konuşan karakterin 250 sözü (sozler/<kod>.py içinde SOZ listesi).

Sözlerde canlı veri yer tutucuları kullanılabilir: {spot_kasa} {kal_kasa} {spot_pc} {kal_pc} {acik} {oda_spot}
{oda_kal} {aday} {sol} {saat} {en_iyi} {en_kotu} {bugun} {trader} {vardiya} {izlenen}. Veri yoksa söz atlanır.
Telegram (haberci) ve ofis balonları aynı havuzu kullanır.
"""
from __future__ import annotations

import importlib
import random
import time

KARAKTER = {
    "patron": {"ad": "Etre", "unvan": "Patron", "oda": "makam", "agirlik": 1.4},
    "sekreter": {"ad": "Selin", "unvan": "Sekreter", "oda": "sekreterlik", "agirlik": 1.0},
    "finans": {"ad": "Meltem Hanım", "unvan": "Finans Müdürü", "oda": "finans", "agirlik": 1.1},
    "risk": {"ad": "Vildan", "unvan": "Risk Müdürü", "oda": "finans", "agirlik": 0.8},
    "spot_masa": {"ad": "Nurcan", "unvan": "Spot İşlem Şefi", "oda": "spot_masa", "agirlik": 1.2},
    "kaldirac_masa": {"ad": "Deniz", "unvan": "Kaldıraç İşlem Şefi", "oda": "kaldirac_masa", "agirlik": 1.2},
    "lab_spot": {"ad": "Dr. Aylin", "unvan": "Spot Lab Müdürü", "oda": "lab_spot", "agirlik": 1.0},
    "lab_kaldirac": {"ad": "Dr. Emine", "unvan": "Kaldıraç Lab Müdürü", "oda": "lab_kaldirac", "agirlik": 1.0},
    "gozcu": {"ad": "Nuriye Teyze", "unvan": "Gözcü", "oda": "koridor", "agirlik": 1.3},
    "denetci": {"ad": "Hande Hanım", "unvan": "Denetçi", "oda": "denetim", "agirlik": 0.8},
    "arsivci": {"ad": "Kevser Abla", "unvan": "Arşivci", "oda": "arsiv", "agirlik": 0.8},
    "haberci": {"ad": "Ece", "unvan": "Haber Şefi", "oda": "haberlesme", "agirlik": 0.9},
    "cayci": {"ad": "Hatice Abla", "unvan": "Çaycı", "oda": "koridor", "agirlik": 1.1},
}
_HAVUZ: dict[str, list[str]] = {}
_SON: dict[str, list[int]] = {}
_VERI: tuple[float, dict] = (0.0, {})


def havuz(kod: str) -> list[str]:
    if kod not in _HAVUZ:
        try:
            _HAVUZ[kod] = list(importlib.import_module(f".{kod}", __name__).SOZ)
        except (ImportError, AttributeError):
            _HAVUZ[kod] = []
    return _HAVUZ[kod]


def _veri(m) -> dict:
    global _VERI
    if time.time() - _VERI[0] < 30 and _VERI[1]:
        return _VERI[1]
    from ..yardim import usd, yuzde
    d: dict = {"saat": time.strftime("%H:%M")}
    h = time.localtime().tm_hour
    d["vardiya"] = "gündüz" if 8 <= h < 18 else ("akşam" if h >= 18 or h < 2 else "gece")
    if m is not None:
        try:
            s, k = m.kasa.ozet("spot"), m.kasa.ozet("kaldirac")
            d.update(spot_kasa=usd(s["toplam_usd"]), kal_kasa=usd(k["toplam_usd"]), spot_pc=yuzde(s["kar_zarar_pct"]),
                     kal_pc=yuzde(k["kar_zarar_pct"]), sol=usd(s["sol_usd"]), acik=str(s["acik_n"] + k["acik_n"]))
            d["oda_spot"] = str(len(m.kayit.liste("spot", ("oda", "deneme"))))
            d["oda_kal"] = str(len(m.kayit.liste("kaldirac", ("oda", "deneme"))))
            d["aday"] = str(len(m.kayit.liste("spot", ("aday",))) + len(m.kayit.liste("kaldirac", ("aday",))))
            d["izlenen"] = str(len(m.kayit.liste("spot")) + len(m.kayit.liste("kaldirac")))
            oda = m.kayit.liste("spot", ("oda",)) + m.kayit.liste("kaldirac", ("oda",))
            if oda:
                d["trader"] = random.choice(oda).get("ad") or "isimsiz"
            r = m.db.q("SELECT sembol, son_x FROM pozisyon WHERE defter='ana' AND durum='acik' AND taraf='spot' ORDER BY son_x DESC")
            if r:
                d["en_iyi"] = f"{r[0]['sembol']} ({yuzde((r[0]['son_x'] or 1) - 1)})"
                d["en_kotu"] = f"{r[-1]['sembol']} ({yuzde((r[-1]['son_x'] or 1) - 1)})"
            b = m.kasa.bugun("spot")
            d["bugun"] = str((b.get("n") or 0) + (m.kasa.bugun("kaldirac").get("n") or 0))
        except Exception:  # noqa: BLE001
            pass
    _VERI = (time.time(), d)
    return d


def soz(kod: str, m=None, ofis: bool = False) -> str | None:
    lst = havuz(kod)
    if not lst:
        return None
    d = _veri(m)
    son = _SON.setdefault(kod, [])
    for _ in range(12):
        i = random.randrange(len(lst))
        if i in son:
            continue
        try:
            metin = lst[i].format(**d)
        except (KeyError, IndexError):
            continue
        son.append(i)
        if len(son) > min(120, len(lst) // 2):
            son.pop(0)
        return metin
    return None
