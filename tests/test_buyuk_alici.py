"""30 Eki: spot havuz kopyada büyük alıcılar (son 7 günde ≥spot.kopya_min_usd alım) kapasiteden çıkarılmaz; kapasite
yüzünden çıkarılmış olanlar izlemeye geri alınır. Havuz kapalıyken (oda modu) eski davranış.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_buyuk_alici.py"""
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


def alim(m, t, usd, yas_gun=1.0):
    ts = time.time() - yas_gun * 86400
    m.db.ekle("sinyal", dict(uid=f"u{t['id']}-{usd}-{yas_gun}", taraf="spot", trader_id=t["id"], ts=ts, alinan_ts=ts,
                             yon="buy", varlik="M", usd=usd, kaynak="zincir-ws"))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    m = M(td)
    K = m.kayit
    kd = Kadro(m, "spot")
    eski = time.time() - 5 * 86400
    tr = [K.ekle("spot", f"W{i}", f"t{i}", f"W{i}", "test", durum="izleniyor", takip="zincir") for i in range(6)]
    for t in tr:
        m.db.x("UPDATE trader SET eklenme_ts=? WHERE id=?", (eski, t["id"]))
    K.yenile() if hasattr(K, "yenile") else None
    alim(m, tr[0], 5000)                     # büyük alıcı
    alim(m, tr[1], 200)                      # küçük
    alim(m, tr[2], 9000, yas_gun=8)          # büyük ama 7 günden eski
    m.ayar.ayarla({"lab_spot.izle_max": 3}, "test")

    # oda modu: koruma yok (eski davranış)
    ok(kd._buyuk_alicilar(time.time()) == set(), "oda modunda büyük alıcı kümesi boş")
    m.ayar.ayarla({"spot.kopya_kaynak": "havuz"}, "test")
    ok(kd._buyuk_alicilar(time.time()) == {tr[0]["id"]}, "havuz: yalnız son 7 günün ≥3000$ alıcısı")

    kd._kapasite({t["id"]: 50 for t in tr} | {tr[0]["id"]: 0}, {})    # en düşük puan büyük alıcıda
    d = {t["id"]: K.get(t["id"])["durum"] for t in tr}
    ok(d[tr[0]["id"]] == "izleniyor", "en düşük puanlı ama büyük alıcı çıkarılmadı")
    ok(sum(1 for v in d.values() if v == "cikarildi") == 3, f"fazlalık başkalarından çıkarıldı ({d})")

    # kapasite yüzünden çıkarılmış büyük alıcı geri alınır; başka nedenle çıkarılan alınmaz
    t6 = K.ekle("spot", "W6", "t6", "W6", "test", durum="izleniyor", takip="zincir")
    t7 = K.ekle("spot", "W7", "t7", "W7", "test", durum="izleniyor", takip="zincir")
    K.durum(t6["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz", olay=False)
    K.durum(t7["id"], "cikarildi", "elle çıkarıldı", olay=False)
    alim(m, t6, 4000)
    alim(m, t7, 4000)
    kd._buyuk_alici_geri_al()
    ok(K.get(t6["id"])["durum"] == "izleniyor", "kapasiteden çıkarılmış büyük alıcı geri alındı")
    ok(K.get(t7["id"])["durum"] == "cikarildi", "başka nedenle çıkarılan geri alınmadı")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
