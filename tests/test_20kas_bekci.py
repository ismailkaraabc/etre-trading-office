"""20 Kas: bekçi süzgeci yürürlükteki kuralın aynısı (likidite üst sınırı, genç havuz). Ağ yok.
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_20kas_bekci.py"""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import bekci as BK  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


sp = {"kopya_min_puan": 45.0, "trend_min_pct": 0.0, "kopya_maks_lik": 1_000_000.0, "kopya_min_yas_sa": 168.0}
f = BK.suzgec_fn(sp)
ok(f({"oz": {"puan": 60, "m": 0.01, "yas": 500}, "lik": 200_000}) is True, "geçer")
ok(f({"oz": {"puan": 60, "m": 0.01, "yas": 500}, "lik": 2_000_000}) is False, "1 M $ üstü elenir")
ok(f({"oz": {"puan": 60, "m": 0.01, "yas": 20}, "lik": 200_000}) is False, "genç havuz elenir")
ok(f({"oz": {"puan": 60, "m": 0.01}, "lik": 200_000}) is True, "yaş bilinmiyorsa geçer")
ok(BK.suzgec_fn({"kopya_min_puan": 45.0})({"oz": {"puan": 60, "yas": 1}, "lik": 9e9}) is True, "ayarlar kapalıysa yeni süzgeç yok")
src = (KOK / "etre2" / "bekci.py").read_text(encoding="utf-8")
ok("if suz_acik:\n        k, a = kg, kol[\"ana_gecen\"]" in src.replace("\r\n", "\n"), "süzgeç açıkken karar yalnız geçenlerle")
ok("kalabalik_24sa" in src and "COUNT(DISTINCT trader_id)" in src, "24 sa kalabalık süzgeci bekçide")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
