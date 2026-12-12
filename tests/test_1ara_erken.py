"""1 Ara: erken alıcı keşfi (etre2/zincir/erken.py). Ağ yok, sahte kayıt / ayar.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_1ara_erken.py"""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.erken import KAYNAK, ErkenKesif  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Ayar(dict):
    def get(self, k, v=None):
        return super().get(k, v)


class Kayit:
    def __init__(self):
        self.eklenen, self.param = [], {}

    def cuzdanla(self, w):
        return next((t for t in self.eklenen if t["cuzdan"] == w), None)

    def liste(self, taraf, durumlar):
        return list(self.eklenen)

    def ekle(self, taraf, kimlik, ad, cuzdan, kaynak, takip="akis"):
        t = {"id": len(self.eklenen) + 1, "kimlik": kimlik, "cuzdan": cuzdan, "kaynak": kaynak, "takip": takip}
        self.eklenen.append(t)
        return t

    def param_guncelle(self, tid, p):
        self.param[tid] = p


class M:
    def __init__(self, **ek):
        self.ayar = Ayar({"lab_spot.izle_max": 1500, "erken_kesif.tur_sn": 10 ** 9, **ek})
        self.kayit = Kayit()


def olay(mint, w, alim, sol, fiyat, ts):
    lam = int(sol * 1e9)
    return {"tur": "pump", "mint": mint, "user": w, "alim": alim, "lamport": lam, "token": max(1, int(lam / fiyat)), "ts": ts}


def kazanan_token(E, mint, t0, alicilar, sniper=(), erken_satan=(), kat=4.0):
    """t0'da doğan token: 1. dk sniper alımı, 10. dk alıcılar (fiyat 1), 30. dk fiyat kat×."""
    E.kaydet(olay(mint, "olusturan", True, 0.1, 1.0, t0), now=t0)
    for w in sniper:
        E.kaydet(olay(mint, w, True, 1.0, 1.0, t0 + 60), now=t0 + 60)
    for w in alicilar + list(erken_satan):
        E.kaydet(olay(mint, w, True, 0.5, 1.0, t0 + 600), now=t0 + 600)
    for w in erken_satan:
        E.kaydet(olay(mint, w, False, 0.5, 1.5, t0 + 900), now=t0 + 900)       # 1,5x'te sattı (2x olmadan)
    E.kaydet(olay(mint, "baska", True, 0.5, 1.8, t0 + 1200), now=t0 + 1200)
    E.kaydet(olay(mint, "baska", True, 0.5, kat, t0 + 1800), now=t0 + 1800)


def main():
    t0 = 1_800_000_000.0
    m = M()
    E = ErkenKesif(m)
    kazanan_token(E, "T1", t0, ["iyi", "tek"], sniper=["sniper"], erken_satan=["kacak"])
    kazanan_token(E, "T2", t0 + 3600, ["iyi"], sniper=["sniper"], erken_satan=["kacak"])
    # 'bot' : iki kazananı da aldı ama saatte çok işlem yapıyor
    for i in range(200):
        E.kaydet(olay(f"B{i}", "bot", True, 0.5, 1.0, t0 + i * 10), now=t0 + i * 10)
    E.kaydet(olay("T1", "bot", True, 0.5, 1.0, t0 + 600), now=t0 + 600)
    E.kaydet(olay("T2", "bot", True, 0.5, 1.0, t0 + 4200), now=t0 + 4200)
    # kaybeden token: alıcı 'kotu' iki token aldı, hiçbiri 3x yapmadı
    for j, mt in enumerate(("K1", "K2")):
        b = t0 + 100 + j * 50
        E.kaydet(olay(mt, "olusturan", True, 0.1, 1.0, b), now=b)
        E.kaydet(olay(mt, "kotu", True, 0.5, 1.0, b + 600), now=b + 600)
        E.kaydet(olay(mt, "baska", True, 0.5, 1.5, b + 1800), now=b + 1800)
    E.tur(now=t0 + 3600 + 2400)
    ad = {t["cuzdan"] for t in m.kayit.eklenen}
    ok("iyi" in ad, f"iki kazananı yükselişten önce alan eklendi ({ad})")
    ok("sniper" not in ad, "sniper (ilk dakika) eklenmedi")
    ok("kacak" not in ad, "2x olmadan satan eklenmedi")
    ok("tek" not in ad, "tek isabet yetmez")
    ok("bot" not in ad, f"çok tokena giren bot eklenmedi (isabet oranı düşük; {E.say})")
    ok("kotu" not in ad, "kazanmayan alıcı eklenmedi")
    t = m.kayit.cuzdanla("iyi")
    ok(t and t["kaynak"] == KAYNAK and t["takip"] == "zincir", "kaynak / takip")
    ok(t and m.kayit.param[t["id"]]["erken"]["isabet"] == 2, "param: isabet sayısı")
    # tepe alımdan hemen sonra (tepe_dk içinde) ise sayılmaz
    m2 = M(**{"erken_kesif.tepe_dk": 30})
    E2 = ErkenKesif(m2)
    kazanan_token(E2, "T1", t0, ["iyi"])
    kazanan_token(E2, "T2", t0 + 3600, ["iyi"])
    E2.tur(now=t0 + 3600 + 2400)
    ok(not m2.kayit.eklenen, "yükseliş alımdan sonra tepe_dk içinde -> sayılmaz")
    # kapasite dolu
    m3 = M(**{"lab_spot.izle_max": -100})
    E3 = ErkenKesif(m3)
    kazanan_token(E3, "T1", t0, ["iyi"])
    kazanan_token(E3, "T2", t0 + 3600, ["iyi"])
    E3.tur(now=t0 + 3600 + 2400)
    ok(not m3.kayit.eklenen and E3.say["kapasite"] >= 1, "kapasite doluysa eklenmez")
    # pencere dışı eski token bellekten silinir
    E.tur(now=t0 + 30 * 3600)
    ok(not E.mint, f"pencere dışı tokenler silindi ({len(E.mint)})")


if __name__ == "__main__":
    main()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)
