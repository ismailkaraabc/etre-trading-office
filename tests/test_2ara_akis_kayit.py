r"""2 Ara: piyasa akışı kaydı (etre2/zincir/kayitci.py). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_akis_kayit.py"""
from __future__ import annotations

import csv
import gzip
import io
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.kayitci import ALANLAR, HL_ALANLAR, AkisKayit, hl_piyasa_yaz  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


with tempfile.TemporaryDirectory() as td:
    k = AkisKayit(Path(td), yaz_sn=0)
    k.ekle({"tur": "pump", "mint": "M1", "user": "U1", "alim": True, "lamport": 10, "token": 20, "ts": 100}, "s1")
    k.ekle({"tur": "amm", "pool": "P1", "user": "U2", "alim": False, "lamport": 5, "token": 7, "ts": 101, "hb": 9, "hq": 3}, "s2", "MX")
    dosyalar = list(Path(td).glob("*.csv.gz"))
    ok(len(dosyalar) == 1, f"günlük tek dosya ({dosyalar})")
    satir = list(csv.reader(io.StringIO(gzip.open(dosyalar[0], "rb").read().decode("utf-8"))))
    ok(tuple(satir[0]) == ALANLAR, "başlık bir kez")
    ok(len(satir) == 3 and satir[1][2] == "pump" and satir[1][3] == "M1" and satir[2][4] == "P1" and satir[2][6] == "0" and satir[2][12] == "9",
       f"satırlar ve ekleme (çok üyeli gzip okunur) ({satir})")
    k2 = AkisKayit(Path(td), yaz_sn=10 ** 9, maks_tampon=1)
    k2.ekle({"tur": "pump"}, None)
    k2.ekle({"tur": "pump"}, None)
    ok(k2.say["dusen"] == 1 and k2.durum()["tampon"] == 1, "tampon dolunca düşer, sayılır")

with tempfile.TemporaryDirectory() as td:
    hl_piyasa_yaz(Path(td), [(1796200000, "BTC", "90000", "89990", "90001", "0.0000125", "0.0001", "1000", "5e9", "89995", "90005")])
    hl_piyasa_yaz(Path(td), [(1796200300, "BTC", "90100", "90090", "90101", "0.0000125", "0.0001", "1001", "5e9", None, None)])
    f = list(Path(td).glob("*.csv.gz"))
    s = list(csv.reader(io.StringIO(gzip.open(f[0], "rb").read().decode("utf-8"))))
    ok(len(f) == 1 and tuple(s[0]) == HL_ALANLAR and len(s) == 3 and s[2][3] == "90090", f"HL piyasa kaydı ({s})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
