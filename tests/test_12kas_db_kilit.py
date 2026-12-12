r"""12 Kas: sızmış işlem / eski anlık görüntü takılması (00:26–08:15 ana bağlantı 8 saat yazamadı).
Senaryo: başka bağlantı yazma kilidini tutarken ana bağlantının yazımı "database is locked" alır -> Python örtük BEGIN'i
açık bırakır -> sonraki SELECT anlık görüntüyü sabitler -> başka bağlantı yazınca ana bağlantının HER yazımı kalıcı hata.
Düzeltme sonrası: hata anında geri alma, okuma öncesi sızıntı temizliği, tx() içinde dokunulmaz, bekçi sayaçları.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_12kas_db_kilit.py"""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.db import DB, SEMA  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def kur():
    d = Path(tempfile.mkdtemp()) / "t.db"
    db = DB(d, SEMA)
    db.c.execute("PRAGMA busy_timeout=100")
    dis = sqlite3.connect(d, timeout=5)
    return db, dis


def kilitle_ve_dene(db, dis):
    """dış bağlantı kilidi tutarken ana bağlantı yazmayı dener (başarısız olmalı)."""
    dis.execute("BEGIN IMMEDIATE")
    dis.execute("INSERT INTO meta(k,v) VALUES('dis1','1')")
    hata = None
    try:
        db.meta_yaz("ana1", 1)
    except sqlite3.OperationalError as e:
        hata = e
    dis.commit()
    return hata


# 1) asıl senaryo: kilit hatasından sonra işlem açık kalmamalı, sonraki yazımlar çalışmalı
db, dis = kur()
h = kilitle_ve_dene(db, dis)
ok(h is not None and "locked" in str(h), "ilk yazım kilit hatası almalı")
ok(not db.c.in_transaction, "kilit hatasından sonra ana bağlantıda açık işlem kalmamalı")
ok(db.yazma_hata == 1, "yazma_hata sayacı 1")
db.val("SELECT COUNT(*) FROM meta")                       # eskiden anlık görüntüyü burada sabitliyordu
dis.execute("INSERT INTO meta(k,v) VALUES('dis2','2')")
dis.commit()
ok(db.val("SELECT v FROM meta WHERE k='dis2'") == "2", "ana bağlantı başka bağlantının yeni yazımını görmeli (eski anlık görüntü yok)")
try:
    db.meta_yaz("ana2", 2)
    yazdi = True
except sqlite3.OperationalError:
    yazdi = False
ok(yazdi, "dış yazımdan sonra ana bağlantı yazabilmeli (eskiden kalıcı 'database is locked')")
ok(db.yazma_hata == 0 and time.time() - db.son_yazma_ok < 5, "başarılı yazım sayaçları sıfırlar")

# 2) sızıntı temizliği: bir şekilde açık kalmış işlem (eski davranışın taklidi) okumadan önce geri alınır
db.c.execute("BEGIN")
db.c.execute("SELECT COUNT(*) FROM meta").fetchone()
dis.execute("INSERT INTO meta(k,v) VALUES('dis3','3')")
dis.commit()
ok(db.val("SELECT v FROM meta WHERE k='dis3'") == "3", "sızmış işlem okuma öncesi geri alınmalı (taze veri)")
ok(db.sizinti >= 1, "sızıntı sayacı arttı")
db.c.execute("BEGIN")
db.c.execute("SELECT 1").fetchone()
dis.execute("INSERT INTO meta(k,v) VALUES('dis4','4')")
dis.commit()
try:
    db.meta_yaz("ana3", 3)
    yazdi = True
except sqlite3.OperationalError:
    yazdi = False
ok(yazdi, "sızmış işlem yazım öncesi de geri alınmalı")

# 3) tx() içinde sızıntı temizliği/commit devreye girmez; hata olursa geri alınır; asıl hata görünür
with db.tx():
    db.x("INSERT INTO meta(k,v) VALUES('tx1','1')")
    ok(db.c.in_transaction, "tx() içinde x() commit etmemeli")
    db.val("SELECT COUNT(*) FROM meta")
    ok(db.c.in_transaction, "tx() içinde okuma işlemi geri almamalı")
ok(db.val("SELECT v FROM meta WHERE k='tx1'") == "1", "tx() sonunda commit")
try:
    with db.tx():
        db.x("INSERT INTO meta(k,v) VALUES('tx2','1')")
        raise ValueError("asıl hata")
except ValueError as e:
    ok(str(e) == "asıl hata", "tx() asıl hatayı yükseltir")
ok(db.val("SELECT v FROM meta WHERE k='tx2'") is None, "tx() hatada geri aldı")
ok(not db.c.in_transaction and not getattr(db, "_ana_tx", 0), "tx() sayaç/işlem temiz")

# 4) UNIQUE hatası da işlemi açık bırakmamalı
db.x("INSERT INTO sinyal(uid, taraf, ts) VALUES('u1','spot',1)")
try:
    db.x("INSERT INTO sinyal(uid, taraf, ts) VALUES('u1','spot',1)")
except sqlite3.IntegrityError:
    pass
ok(not db.c.in_transaction, "UNIQUE hatasından sonra açık işlem yok")

# 5) iş parçacığı bağlantısı da korunur
import threading  # noqa: E402

sonuc = {}


def is_parcacigi():
    dis = sqlite3.connect(db.yol, timeout=5)
    dis.execute("BEGIN IMMEDIATE")
    dis.execute("INSERT INTO meta(k,v) VALUES('d5','1')")
    try:
        db.c.execute("PRAGMA busy_timeout=100")
        db.meta_yaz("t1", 1)
    except sqlite3.OperationalError:
        pass
    dis.commit()
    sonuc["acik"] = db.c.in_transaction
    db.val("SELECT 1")
    dis.execute("INSERT INTO meta(k,v) VALUES('d6','1')")
    dis.commit()
    try:
        db.meta_yaz("t2", 2)
        sonuc["yazdi"] = True
    except sqlite3.OperationalError:
        sonuc["yazdi"] = False


th = threading.Thread(target=is_parcacigi)
th.start()
th.join()
ok(sonuc.get("acik") is False and sonuc.get("yazdi") is True, "iş parçacığı bağlantısı da kilit hatasından sonra yazabilir")

# 6) motor bekçisi: uzun süre yazamama -> kurtar, daha uzun -> doğrudan Telegram + çıkış
from etre2 import motor as MT  # noqa: E402


class SahteMotor:
    DB_KURTAR_SN = MT.Motor.DB_KURTAR_SN
    DB_CIKIS_SN = MT.Motor.DB_CIKIS_SN
    db_saglik = MT.Motor.db_saglik

    def __init__(self, db):
        self.db, self.ayar = db, {}


sm = SahteMotor(db)
kurtarildi, cikis, tg = [], [], []
db.kurtar = lambda: kurtarildi.append(1)
eski_exit, eski_tg, eski_veri = MT.os._exit, MT.dogrudan_telegram, MT.VERI
MT.VERI = Path(tempfile.mkdtemp())
MT.os._exit = lambda k: cikis.append(k)
MT.dogrudan_telegram = lambda a, m: tg.append(m) or True
try:
    db.yazma_hata, db.son_yazma_ok = 0, time.time() - 9999
    sm.db_saglik()
    ok(not kurtarildi and not cikis, "hata yoksa bekçi bir şey yapmaz")
    db.yazma_hata, db.son_yazma_ok = 5, time.time() - 60
    sm.db_saglik()
    ok(not kurtarildi and not cikis, "kısa süreli hata: bekçi bekler")
    db.yazma_hata, db.son_yazma_ok = 50, time.time() - 300
    sm.db_saglik()
    ok(kurtarildi and not cikis, "3 dk+: açık işlem zorla geri alınır")
    db.yazma_hata, db.son_yazma_ok = 500, time.time() - 900
    MT.logging.shutdown = lambda: None
    sm.db_saglik()
    ok(cikis == [3] and tg and "yazamıyor" in tg[0], "10 dk+: doğrudan Telegram + çıkış kodu 3")
finally:
    MT.os._exit, MT.dogrudan_telegram, MT.VERI = eski_exit, eski_tg, eski_veri

print(f"{GECEN} test geçti" if not KALAN else f"{GECEN} geçti, {len(KALAN)} BAŞARISIZ")
sys.exit(1 if KALAN else 0)
