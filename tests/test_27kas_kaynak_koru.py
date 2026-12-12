"""27 Kas: Kolscan / uzun keşif kaynaklı trader izlemeye alındıktan (ya da geri alındıktan) sonra lab_spot.koru_gun gün
izleme kapasitesi çıkarmasına girmez; süre dolunca ya da başka kaynakta eski davranış.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_27kas_kaynak_koru.py"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kadro import Kadro  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    m = M(td)
    K = m.kayit
    kd = Kadro(m, "spot")
    now = time.time()
    # (kaynak, eklenme gün önce, durum_ts gün önce)
    plan = [("kolscan", 5, 5), ("uzun-gt", 5, 5), ("kolscan", 30, 30), ("kolscan", 30, 3), ("fomo-akis", 5, 5), ("pump-akis", 5, 5)]
    tr = []
    for i, (kay, ek, dts) in enumerate(plan):
        t = K.ekle("spot", f"W{i}", f"t{i}", f"W{i}", kay, durum="izleniyor", takip="zincir")
        m.db.x("UPDATE trader SET eklenme_ts=?, durum_ts=? WHERE id=?", (now - ek * 86400, now - dts * 86400, t["id"]))
        tr.append(t)
    K.yenile() if hasattr(K, "yenile") else None
    ok(m.ayar.get("lab_spot.koru_kaynak") == ["kolscan", "uzun-gt", "erken-alici"] and m.ayar.get("lab_spot.koru_gun") == 14, "varsayılan ayar")
    m.ayar.ayarla({"lab_spot.izle_max": 2}, "test")
    kd._kapasite({t["id"]: 10 for t in tr}, {})       # hepsi aynı (düşük) puan
    d = [K.get(t["id"])["durum"] for t in tr]
    ok(d[0] == "izleniyor" and d[1] == "izleniyor", f"5 günlük Kolscan / uzun-gt korunur ({d})")
    ok(d[3] == "izleniyor", f"30 gün önce eklenmiş ama 3 gün önce geri alınmış Kolscan korunur ({d})")
    ok(d[2] == "cikarildi", f"30 günlük Kolscan (koruma süresi dolmuş) çıkarılabilir ({d})")
    ok(d[4] == "cikarildi" and d[5] == "cikarildi", f"diğer kaynaklar eskisi gibi çıkarılır ({d})")

    # koruma kapatılınca eski davranış
    t9 = K.ekle("spot", "W9", "t9", "W9", "kolscan", durum="izleniyor", takip="zincir")
    m.db.x("UPDATE trader SET eklenme_ts=?, durum_ts=? WHERE id=?", (now - 5 * 86400, now - 5 * 86400, t9["id"]))
    K.yenile() if hasattr(K, "yenile") else None
    m.ayar.ayarla({"lab_spot.koru_kaynak": [], "lab_spot.izle_max": 0}, "test")
    kd._kapasite({t["id"]: 10 for t in tr + [t9]}, {})
    ok(K.get(t9["id"])["durum"] == "cikarildi", "koru_kaynak boşken Kolscan da çıkarılabilir")
    # kaldıraç kadrosunda ayar yok: hata vermez
    Kadro(m, "kaldirac")._kapasite({}, {})
    ok(True, "kaldıraç kadrosu ayarsız çalışır")
    m.db.kapat()

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
