"""24 Eki (kullanıcı): spot süreli stop/kâr daha geniş zamana yayıldı.
stop: 6 sa −%25, 12 sa −%20, 18 sa −%15, 24 sa −%10 (zamanla sıkılaşan) · kâr: 12 sa +%10, 24 sa +%5, 36 sa +%3, 48 sa +%1.
Eski kural lab'da 'sure_eski' kolu olarak ölçülmeye devam eder."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def yama(ad, pairs):
    p = KOK / ad
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (ad, a[:70], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("etre2/ayar.py", [
    ('''        "sureli_stop": [[1, 20], [2, 10], [4, 5]],
        "sureli_kar": [[6, 10], [12, 5], [18, 3], [24, 1]],''',
     '''        "sureli_stop": [[6, 25], [12, 20], [18, 15], [24, 10]],   # 24 Eki kullanıcı: geniş zaman (eski 1/2/4 sa lab'da sure_eski)
        "sureli_kar": [[12, 10], [24, 5], [36, 3], [48, 1]],'''),
    ('''"Süreli stop: 1 saatte −%20, 2 saatte −%10, 4 saatte −%5 altındaysa kalan satılır."''',
     '''"Süreli stop: 6 saatte −%25, 12 saatte −%20, 18 saatte −%15, 24 saatte −%10 altındaysa kalan satılır."'''),
    ('''"Süreli kâr: 6 saatte +%10, 12 saatte +%5, 18 saatte +%3, 24 saatte +%1 üstündeyse kalan satılır."''',
     '''"Süreli kâr: 12 saatte +%10, 24 saatte +%5, 36 saatte +%3, 48 saatte +%1 üstündeyse kalan satılır."'''),
])

yama("etre2/kurallar.py", [
    ('''    sureli_stop: tuple = ((1, 0.20), (2, 0.10), (4, 0.05))
    sureli_kar: tuple = ((6, 0.10), (12, 0.05), (18, 0.03), (24, 0.01))''',
     '''    sureli_stop: tuple = ((6, 0.25), (12, 0.20), (18, 0.15), (24, 0.10))
    sureli_kar: tuple = ((12, 0.10), (24, 0.05), (36, 0.03), (48, 0.01))'''),
    ('''        "tp_zirve": replace(K, sureli_kar=((3, 0.10), (6, 0.05), (12, 0.01)), zirve_dusus=0.30, zirve_ana_sonra=True),
    }''',
     '''        "tp_zirve": replace(K, sureli_kar=((3, 0.10), (6, 0.05), (12, 0.01)), zirve_dusus=0.30, zirve_ana_sonra=True),
        # 24 Eki: ana kural geniş zamana geçti; eski kısa süreli kural karşılaştırma için ölçülmeye devam eder
        "sure_eski": replace(K, sureli_stop=((1, 0.20), (2, 0.10), (4, 0.05)),
                             sureli_kar=((6, 0.10), (12, 0.05), (18, 0.03), (24, 0.01))),
    }'''),
])

yama("tests/test_cekirdek.py", [
    ('''D = Durum()
KR.spot_adim(D, 0.85, 1.2, K)
D = Durum()
KR.spot_adim(D, 0.79, 1.2, K)
ok(D.bitti and D.neden == "sureli_stop", "süreli stop: 1 saatte −%21")
D = Durum()
KR.spot_adim(D, 0.92, 2.5, K)
D = Durum()
KR.spot_adim(D, 0.89, 2.5, K)
ok(D.bitti and D.neden == "sureli_stop", "süreli stop: 2,5 saatte −%11")
D = Durum()
KR.spot_adim(D, 1.11, 6.5, K)
ok(D.bitti and D.neden == "sureli_kar", "süreli kâr: 6 saatte +%11")''',
     '''D = Durum()
KR.spot_adim(D, 0.79, 1.2, K)
ok(not D.bitti, "süreli stop: 1 saatte −%21 artık satmaz (ilk basamak 6 sa)")
D = Durum()
KR.spot_adim(D, 0.74, 6.5, K)
ok(D.bitti and D.neden == "sureli_stop", "süreli stop: 6 saatte −%26")
D = Durum()
KR.spot_adim(D, 0.88, 13, K)
ok(not D.bitti, "süreli stop: 13 saatte −%12 satmaz (eşik −%20)")
D = Durum()
KR.spot_adim(D, 0.89, 24.5, K)
ok(D.bitti and D.neden == "sureli_stop", "süreli stop: 24 saatte −%11")
D = Durum()
KR.spot_adim(D, 1.11, 6.5, K)
ok(not D.bitti, "süreli kâr: 6 saatte +%11 satmaz (ilk basamak 12 sa)")
D = Durum()
KR.spot_adim(D, 1.11, 12.5, K)
ok(D.bitti and D.neden == "sureli_kar", "süreli kâr: 12 saatte +%11")'''),
])

yama("tests/test_fiyat_gt.py", [
    ('''        ok(dict(K.sureli_kar)[24.0] == 0.01 and dict(K.sureli_stop)[4.0] == 0.05, f"süreli kademeler yüzde ({K.sureli_kar})")
        D = KR.Durum()
        ok(KR.spot_adim(D, 1.02, 25, K) and D.neden == "sureli_kar", "24 saat sonra +%2 süreli kârla kapanır")''',
     '''        ok(dict(K.sureli_kar)[48.0] == 0.01 and dict(K.sureli_stop)[24.0] == 0.10, f"süreli kademeler yüzde ({K.sureli_kar})")
        D = KR.Durum()
        ok(KR.spot_adim(D, 1.04, 37, K) and D.neden == "sureli_kar", "36 saat sonra +%4 süreli kârla kapanır")'''),
])
print("tamam")
