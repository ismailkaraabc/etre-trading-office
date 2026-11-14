"""12 Kas akşam: aday izleyicinin günlük WS bildirim bütçesi (kotalı sağlayıcıda her bildirim kotadan düşer) ve akış alımında
zincir bakiyesiyle 'ek alım' denetimi. Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_12kas_butce.py"""
from __future__ import annotations

import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.izleyici import Izleyici  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def kur(butce, koru=()):
    iz = Izleyici("aday", lambda: "", None, None, None, butce_fn=lambda: butce, gurultu_dk=12, oncelik_fn=lambda: set(koru))
    iz.cuzdanlar = {f"W{i}": f"t{i}" for i in range(10)}
    return iz


def pencere(iz, sayilar: dict, sn: float = 900.0):
    """sn saniyelik pencerede cüzdan başı bildirim sayıları: dakikalık denetim + bütçe penceresi kapanışı."""
    now = time.time()
    iz._adres_say = dict(sayilar)
    iz._say_ts = now - sn                      # dakikalık hız = n / (sn/60)
    iz._butce_ts = now - sn
    iz._gurultu_denetle()


# 900 sn'de 1000 bildirim = günde 96.000; bütçe 45.000 -> en gürültülüler çıkar, hız bütçeye iner
iz = kur(45000)
pencere(iz, {"W0": 500, "W1": 150, "W2": 100, **{f"W{i}": 36 for i in range(3, 10)}})   # toplam 1002 (hiçbiri 12/dk değil... W0 33/dk)
ok("W0" not in iz.cuzdanlar and "W0" in iz.gurultu, "dakikada 12'yi aşan cüzdan anında dışarı")
iz = kur(45000)
pencere(iz, {"W0": 170, "W1": 160, "W2": 150, **{f"W{i}": 75 for i in range(3, 10)}})   # 1005 bildirim, en çok 11,3/dk
cikan = [a for a in ("W0", "W1", "W2") if a not in iz.cuzdanlar]
kalan_gunluk = sum(n for a, n in {"W0": 170, "W1": 160, "W2": 150, **{f"W{i}": 75 for i in range(3, 10)}}.items()
                   if a in iz.cuzdanlar) / 900 * 86400
ok(len(cikan) >= 2 and "W9" in iz.cuzdanlar, f"bütçe aşımında en gürültülüler çıkar, sakinler kalır ({cikan})")
ok(kalan_gunluk <= 45000 * 1.25, f"kalan hız bütçeye yakın ({kalan_gunluk:,.0f}/gün)")
ok(round(iz.bildirim_gunluk) == round(1005 / 900 * 86400), f"günlük hız raporlanır ({iz.bildirim_gunluk:,.0f})")

iz = kur(45000, koru={"W0"})
pencere(iz, {"W0": 170, "W1": 160, "W2": 150, **{f"W{i}": 75 for i in range(3, 10)}})
ok("W0" in iz.cuzdanlar and "W1" not in iz.cuzdanlar, "açık pozisyonu olan trader'ın cüzdanı bütçeyle elenmez")

iz = kur(45000)
pencere(iz, {f"W{i}": 40 for i in range(10)})                                           # 400 / 900 sn = günde 38.400
ok(len(iz.cuzdanlar) == 10, "bütçe altındayken kimse çıkmaz")
iz = kur(0)
pencere(iz, {"W0": 170, "W1": 160, "W2": 150})
ok(len(iz.cuzdanlar) == 10, "bütçe 0 = sınırsız (eski davranış)")

# ek alım denetimi kaynakta: akış alımında zincir bakiyesi alınanın 1,5 katını aşıyorsa ilk alım sayılmaz
m = (KOK / "etre2" / "spot" / "masa.py").read_text(encoding="utf-8")
ok("_bak > _alinan * 1.5" in m and '"alinan": p["miktar"]' in (KOK / "etre2" / "motor.py").read_text(encoding="utf-8"),
   "akış alımında zincir bakiyesiyle ek alım denetimi")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
