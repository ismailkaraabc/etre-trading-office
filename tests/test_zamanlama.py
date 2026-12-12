"""Kalıcı zamanlama (Motor._kalici): plan yeniden başlatmalarda sıfırlanmaz, vadesi geçen iş kısa beklemeyle çalışır."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import etre2.motor as MM  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.motor import Motor  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    m = Motor.__new__(Motor)
    m.db = DB(Path(td) / "t.db", SEMA)
    yakala: dict = {}
    eski = MM.dongu
    MM.dongu = lambda ad, sar, aralik, ilk: yakala.setdefault(ad, []).append(ilk)
    try:
        m._kalici("bakim", lambda: None, 86400, ilk=900)
        m.db.meta_yaz("dongu_son:bakim", float(m.db.meta("dongu_son:bakim")) - 600)   # 10 dk sonra yeniden başlatma
        m._kalici("bakim", lambda: None, 86400, ilk=900)
        m.db.meta_yaz("dongu_son:eski", time.time() - 90000)
        m._kalici("eski", lambda: None, 86400, ilk=900)
    finally:
        MM.dongu = eski
    b = yakala["bakim"]
    ok(abs(b[0] - 900) < 1, "ilk çalıştırma: ilk bekleme")
    ok(abs(b[1] - 300) < 2, f"yeniden başlatma plan sayacını sıfırlamaz ({b[1]:.0f} sn)")
    ok(yakala["eski"][0] == 225, "vadesi geçmiş iş ilk/4 bekler")
    # 24 Eki: BTC fiyat serisi (5 dk örnek, 8 sa) ve 4 sa değişim
    m.hl_meta = {}
    t0 = time.time() - 5 * 3600
    for i in range(0, 5 * 3600 + 1, 300):
        m.btc_seri_ekle(t0 + i, 100000 * (1 + i / (5 * 3600) * 0.05))
    m.btc_seri_ekle(t0 + 5 * 3600 + 60, 999)                       # 5 dk dolmadan ikinci örnek yazılmaz
    seri = m.db.meta("btc_seri")
    ok(len(seri) == 61 and seri[-1][1] != 999, f"btc serisi 5 dk'da bir ({len(seri)})")
    dg = m.btc_degisim(t0 + 5 * 3600)
    ok(dg is not None and abs(dg - (105000 / 101000 - 1)) < 0.002, f"btc 4 sa değişim ({dg})")
    m.db.kapat()

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
