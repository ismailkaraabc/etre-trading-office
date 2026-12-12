"""3 Ara: lab_kaldirac.elle_izle listesindeki cüzdan izlemeye eklenir, çıkarılmışsa (kapasite beklemesi dahil) geri alınır ve
izleme kapasitesi dolduğunda çıkarılmaz; elenmiş trader'a dokunulmaz; liste boşken ve spot kadrosunda davranış değişmez.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_3ara_elle_izle.py"""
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
    kd = Kadro(m, "kaldirac")
    now = time.time()
    ok(m.ayar.get("lab_kaldirac.elle_izle") == [], "varsayılan: liste boş")

    def eski(ad, durum="izleniyor"):
        t = K.ekle("kaldirac", ad, ad[:6], ad, "hl-lider", durum=durum, takip="hl")
        m.db.x("UPDATE trader SET eklenme_ts=?, durum_ts=? WHERE id=?", (now - 30 * 86400, now - 30 * 86400, t["id"]))
        return t

    a, b, c, d, e = eski("0xaaa"), eski("0xbbb"), eski("0xccc"), eski("0xddd"), eski("0xeee", "elendi")
    K.durum(c["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz", olay=False)   # 3 günlük bekleme içinde
    K.yenile() if hasattr(K, "yenile") else None

    kd._elle_izle()
    ok(K.get(c["id"])["durum"] == "cikarildi" and len(K.liste("kaldirac")) == 5, "liste boşken hiçbir şey değişmez")

    m.ayar.ayarla({"lab_kaldirac.elle_izle": ["0xAAA", " 0xccc ", "0xEEE", "0xYENI", "adres-degil"]}, "test")
    kd._elle_izle()
    ok(K.get(c["id"])["durum"] == "izleniyor", "kapasiteyle çıkarılmış listedeki cüzdan beklemeden geri alınır")
    y = [t for t in K.liste("kaldirac") if t["kimlik"] == "0xyeni"]
    ok(len(y) == 1 and y[0]["durum"] == "izleniyor" and y[0]["kaynak"] == "elle" and y[0]["takip"] == "hl", "kayıtlı olmayan cüzdan eklenir")
    ok(len(K.liste("kaldirac")) == 6, "0x ile başlamayan satır eklenmez")
    ok(K.get(e["id"])["durum"] == "elendi", "elenmiş trader'a dokunulmaz")
    kd._elle_izle()
    ok(len(K.liste("kaldirac")) == 6, "ikinci tur yinelenen kayıt açmaz")

    m.db.x("UPDATE trader SET eklenme_ts=?, durum_ts=? WHERE taraf='kaldirac'", (now - 30 * 86400, now - 30 * 86400))
    K.yenile() if hasattr(K, "yenile") else None
    m.ayar.ayarla({"lab_kaldirac.izle_max": 0}, "test")
    kd._kapasite({t["id"]: 10 for t in K.liste("kaldirac")}, {})
    dr = {t["kimlik"]: K.get(t["id"])["durum"] for t in K.liste("kaldirac")}
    ok(dr["0xaaa"] == "izleniyor" and dr["0xccc"] == "izleniyor" and dr["0xyeni"] == "izleniyor", f"listedekiler kapasiteden çıkarılmaz ({dr})")
    ok(dr["0xbbb"] == "cikarildi" and dr["0xddd"] == "cikarildi", f"listede olmayanlar eskisi gibi çıkarılır ({dr})")

    ks = Kadro(m, "spot")
    ok(ks._elle_kimlik() == set(), "spot kadrosunda liste yok")
    ks._elle_izle()
    ok(len(K.liste("spot")) == 0, "spot kadrosu kaldıraç listesinden trader eklemez")
    m.db.kapat()

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
