"""12 Kas gece: araclar/kontrol_risk.py (kanıt kapısı + düşüş devre kesici) saf işlevleri. Ağ ve DB yok.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_12kas_risk.py"""
from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sp = importlib.util.spec_from_file_location("kontrol_risk", KOK / "araclar" / "kontrol_risk.py")
assert sp is not None
kr = importlib.util.module_from_spec(sp)
sp.loader.exec_module(kr)  # type: ignore[union-attr]

GECEN, KALAN = 0, []


def ok(kosul, ad):
    global GECEN
    if kosul:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("✗", ad)


# --- kanıt kapısı
d = kr.kanit([0.1] * 10, [1.0] * 10, 100)
ok(d["karar"] == "DEGERLENDIRILEMEZ", "30'dan az işlem değerlendirilemez")
ok(kr.kanit([], [], 100)["karar"] == "DEGERLENDIRILEMEZ", "boş liste çökmez")
# tek koşucuya bağımlı: 1 büyük kazanç + 39 küçük kayıp
s = [3.0] + [-0.02] * 39
p = [3.0] + [-0.02] * 39
d = kr.kanit(s, p, 100)
ok(d["karar"] == "KANIT_YOK", f"tek koşucuya bağımlı seri kanıt değil ({d['karar']})")
ok(any("en iyi 3" in n for n in d["nedenler"]), "en iyi 3 hariç nedeni yazıldı")
ok(abs(d["en_iyi_pay"] - 3.0 / (3.0 - 0.78)) < 1e-9, "en iyi işlem payı doğru")
# istikrarlı pozitif: 60 işlem, 0.02 ± küçük
s = [0.03, 0.01, 0.02, 0.025, 0.015] * 12
d = kr.kanit(s, s, 10)
ok(d["karar"] == "ZAYIF", f"60 istikrarlı pozitif işlem ZAYIF (≥100 değil) ({d['karar']})")
ok(d["ga95"][0] > 0, "güven aralığı sıfırın üstünde")
d = kr.kanit(s * 2, s * 2, 10)
ok(d["karar"] == "KANIT_VAR", "120 istikrarlı pozitif işlem KANIT_VAR")
# düşüş ve seri
d = kr.kanit([0.1, -0.1, -0.1, -0.1, 0.3] * 6, [1, -1, -1, -1, 3] * 6, 10)
ok(d["maks_dusus"] == 3 and d["en_uzun_kayip_serisi"] == 3, f"düşüş 3, seri 3 ({d['maks_dusus']}, {d['en_uzun_kayip_serisi']})")
ok(abs(d["maks_dusus_kasa"] - 0.3) < 1e-9, "düşüş kasa oranı")

# --- devre kesici
simdi = time.mktime((2026, 11, 12, 15, 0, 0, 0, 0, -1))
d = kr.devre_kesici([], 100, simdi)
ok(d["karar"] == "ISLEM_SERBEST", "geçmiş yoksa serbest")
d = kr.devre_kesici([(simdi - 3600, -2.5)], 100, simdi, seri_n=5)
ok(d["karar"] == "DURDUR" and d["kurallar"][0][0] == "gunluk_kayip", "bugün −%2,5 -> günlük DURDUR")
d = kr.devre_kesici([(simdi - 20 * 3600, -2.5)], 100, simdi, seri_n=5)
ok(d["karar"] == "ISLEM_SERBEST", "dünkü kayıp bugünü durdurmaz (7 gün sınırı −%5 aşılmadı)")
d = kr.devre_kesici([(simdi - 3 * 86400, -3.0), (simdi - 2 * 86400, -2.5)], 100, simdi, seri_n=5)
ok(d["karar"] == "DURDUR" and d["kurallar"][0][0] == "haftalik_dusus", "7 günde −%5,5 -> haftalık DURDUR")
k = [(simdi - 5 * 3600, 1.0), (simdi - 4 * 3600, -0.1), (simdi - 3 * 3600, -0.1), (simdi - 2 * 3600, -0.1)]
d = kr.devre_kesici(k, 100, simdi, seri_n=3)
ok(d["karar"] == "SOGUMA" and d["seri"] == 3, "art arda 3 kayıp -> SOĞUMA")
d = kr.devre_kesici(k, 100, simdi + 21 * 3600, seri_n=3)        # son kayıp simdi−2 sa -> bitiş simdi+22 sa
ok(d["karar"] == "SOGUMA", "soğuma son kayıptan 24 sa sürer")
d = kr.devre_kesici(k, 100, simdi + 23 * 3600, seri_n=3)
ok(d["karar"] == "ISLEM_SERBEST", "24 sa sonra soğuma biter")
d = kr.devre_kesici(k + [(simdi - 3600, 0.5)], 100, simdi, seri_n=3)
ok(d["seri"] == 0 and d["karar"] == "ISLEM_SERBEST", "kazanç seriyi sıfırlar")
d = kr.devre_kesici([(simdi + 3600, -50.0)], 100, simdi)
ok(d["karar"] == "ISLEM_SERBEST", "gelecekteki kayıt sayılmaz")
d = kr.devre_kesici([(simdi - 3600, -50.0)], 0, simdi, seri_n=5)
ok(d["karar"] == "ISLEM_SERBEST", "kasa 0 iken bölme hatası yok")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
