"""Spot lab 'kopya' kolu (29 Eki): giriş Jupiter teklifiyle; kol teklif gelince birleşir, kendi giriş fiyatına göre x."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import kurallar as KR  # noqa: E402
from etre2.spot import lab as LAB  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


lab = SpotLab.__new__(SpotLab)
lab._kopya_bekleyen = {}

# kopya kolu gölge açılırken eklenmez, kural ana ile aynı
ok("kopya" in KR.spot_kollar(KR.SpotKural()) and KR.spot_kollar(KR.SpotKural())["kopya"] == KR.SpotKural(),
   "kopya kolu = ana kural")
ok("kopya" in LAB.SONRADAN, "kopya sonradan eklenir")

# teklif lab girişinden %4 pahalı: jx = 1/1.04, x ölçeklenir
p = {"id": 1, "giris_fiyat": 1.00}
dj = {"kollar": {"ana": KR.Durum().js()}, "satis_n": 0}
lab._kopya_bekleyen[1] = {"bizim": 1.04, "kx": 0.04, "kn": None}
lab._kopya_birlestir(p, dj)
ok("kopya" in dj["kollar"] and abs(dj["jx"] - 1 / 1.04) < 1e-12, "bant içi teklif: kol eklendi, jx doğru")
ok(abs(LAB._kx(dj, "kopya", 1.04) - 1.0) < 1e-12 and LAB._kx(dj, "ana", 1.04) == 1.04, "kopya x kendi girişine göre")
ok(1 in lab._kopya_bekleyen, "28 Kas: bekleyen kayıt satır yazılana dek durur (_kaydet sonunda silinir)")

# bant dışı: kol yok, neden yazılır
p2 = {"id": 2, "giris_fiyat": 1.0}
dj2 = {"kollar": {"ana": KR.Durum().js()}, "satis_n": 0}
lab._kopya_bekleyen[2] = {"bizim": 1.10, "kx": 0.10, "kn": "bant_ust"}
lab._kopya_birlestir(p2, dj2)
ok("kopya" not in dj2["kollar"] and dj2["kn"] == "bant_ust", "bant dışı: ölçülmez, neden kayıtlı")

# trader biz teklif alamadan sattı: ölçülmez
p3 = {"id": 3, "giris_fiyat": 1.0}
dj3 = {"kollar": {"ana": KR.Durum().js()}, "satis_n": 1}
lab._kopya_bekleyen[3] = {"bizim": 1.0, "kx": 0.0, "kn": None}
lab._kopya_birlestir(p3, dj3)
ok("kopya" not in dj3["kollar"] and dj3["kn"] == "satis_once", "satıştan sonra gelen teklif ölçülmez")

# ikinci birleştirme etkisiz
lab._kopya_bekleyen[1] = {"bizim": 2.0, "kx": 1.0, "kn": None}
lab._kopya_birlestir(p, dj)
ok(abs(dj["jx"] - 1 / 1.04) < 1e-12, "kol bir kez eklenir")

# kural motoru: kopya %4 pahalı girdiyse aynı fiyat yolunda stop daha erken
Da, Dk = KR.Durum(), KR.Durum()
for px in (1.0, 0.80, 0.72):
    KR.spot_adim(Da, LAB._kx(dj, "ana", px), 0.1, KR.SpotKural())
    KR.spot_adim(Dk, LAB._kx(dj, "kopya", px), 0.1, KR.SpotKural())
ok(Dk.bitti and Dk.neden == "stop" and not Da.bitti, "pahalı kopya girişi stop'a önce değer")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
