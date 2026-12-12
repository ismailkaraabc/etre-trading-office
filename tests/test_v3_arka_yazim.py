"""v3 (14 Kas): veritabanı arka plan yazıcısı (DB.xmany_arka). Toplu, sonucu beklenmeyen yazımlar (HL dolum arşivi, dakika
mumları) olay döngüsünü kilitlemeden ayrı iş parçacığında yazılır; kapalıyken ve ana iş parçacığı dışında eşzamanlı çalışır."""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.db import ARSIV_SEMA, DB, SEMA  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402

GECEN, KALAN = 0, []
MUM = "INSERT INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)"


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def n(db):
    return db.val("SELECT COUNT(*) FROM mum", (), 0)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        # ---- kapalıyken (varsayılan): eşzamanlı, iş parçacığı açılmaz
        db.xmany_arka(MUM, [("A", 60, 1, 1, 1, 1, 1)])
        ok(n(db) == 1 and db._arka_t is None, "kapalıyken hemen yazar, iş parçacığı yok")
        db.xmany_arka(MUM, [])
        ok(db._arka_q.unfinished_tasks == 0, "boş liste sıraya girmez")

        # ---- açıkken: ana iş parçacığı beklemez, yazım arka planda ve sırayla
        db.arka_yazim = True
        yazan = []
        asil = db.xmany

        def yavas(sql, rows):
            yazan.append(threading.get_ident())
            time.sleep(0.3)
            return asil(sql, rows)

        db.xmany = yavas
        t0 = time.monotonic()
        db.xmany_arka(MUM, [("B", 60, 1, 1, 1, 1, 1)])
        db.xmany_arka("UPDATE mum SET c=? WHERE varlik=?", [(7, "B")])
        gec = time.monotonic() - t0
        ok(gec < 0.15, f"çağıran beklemedi ({gec:.3f} sn; yazım 0,6 sn sürüyor)")
        ok(db.arka_bosalt(5), "sıra boşaldı")
        ok(yazan and all(t != threading.get_ident() for t in yazan), "yazım ana iş parçacığında değil")
        ok(len(set(yazan)) == 1, "tek yazıcı iş parçacığı (sıra korunur)")
        ok(db.val("SELECT c FROM mum WHERE varlik='B'") == 7, "ikinci yazım birincinin üstüne uygulandı (sıra korundu)")
        ok(db.arka_say["yazilan"] == 2 and db.arka_say["hata"] == 0, f"sayaç ({db.arka_say})")
        db.xmany = asil

        # ---- ana iş parçacığı dışından çağrı: kendi bağlantısıyla hemen yazar (zaten döngü dışı)
        def dis():
            db.xmany_arka(MUM, [("C", 60, 1, 1, 1, 1, 1)])

        once = db.arka_say["yazilan"]
        t = threading.Thread(target=dis)
        t.start()
        t.join()
        ok(n(db) == 3 and db.arka_say["yazilan"] == once, "iş parçacığından çağrı sıraya girmeden yazıldı")

        # ---- hata: bozuk yazım atılır, sayılır, yazıcı ölmez
        db.xmany_arka("INSERT INTO yok_tablo VALUES (?)", [(1,)])
        db.xmany_arka(MUM, [("D", 60, 1, 1, 1, 1, 1)])
        ok(db.arka_bosalt(10), "hatalı işten sonra sıra boşaldı")
        ok(db.arka_say["hata"] == 1 and n(db) == 4, f"hatalı yazım atıldı, sonraki yazıldı ({db.arka_say})")

        # ---- yazma kilidi: başka bağlantı kilidi tutarken arka plan bekler, ana iş parçacığı kilitlenmez
        kilit = sqlite3.connect(str(Path(td) / "t.db"), timeout=1)
        kilit.execute("BEGIN IMMEDIATE")
        t0 = time.monotonic()
        db.xmany_arka(MUM, [("E", 60, 1, 1, 1, 1, 1)])
        ok(time.monotonic() - t0 < 0.1, "yazma kilidi varken çağıran beklemedi")
        time.sleep(0.4)
        kilit.execute("COMMIT")
        kilit.close()
        ok(db.arka_bosalt(40) and n(db) == 5, "kilit kalkınca bekleyen yazım tamamlandı")

        # ---- Fiyat.mum_yaz: düzenli tur arka planda, kapanış (hepsi=True) eşzamanlı
        fy = Fiyat.__new__(Fiyat)
        fy.db, fy._mum = db, {("F", 60): [1, 2, 0.5, 1.5, 3], ("G", int(time.time() // 60 * 60) + 600): [1, 1, 1, 1, 1]}
        ok(fy.mum_yaz() == 1 and ("F", 60) not in fy._mum, "biten dakika sıraya verildi, bellekten düştü")
        ok(db.arka_bosalt(5) and db.val("SELECT h FROM mum WHERE varlik='F'") == 2, "mum arka planda yazıldı")
        ok(fy.mum_yaz(hepsi=True) == 1 and db.val("SELECT COUNT(*) FROM mum WHERE varlik='G'", (), 0) == 1,
           "kapanışta bitmemiş dakika hemen (eşzamanlı) yazıldı")

        # ---- kapat sırayı boşaltır
        db.xmany_arka(MUM, [("H", 60, 1, 1, 1, 1, 1)])
        db.kapat()
        c = sqlite3.connect(str(Path(td) / "t.db"))
        ok(c.execute("SELECT COUNT(*) FROM mum WHERE varlik='H'").fetchone()[0] == 1, "kapat() bekleyen yazımı bitirdi")
        c.close()

        # ---- arşiv veritabanı: hl_dolum yolu (motor.arsiv_hl_dolum aynı çağrıyı yapar)
        ar = DB(Path(td) / "a.db", ARSIV_SEMA)
        ar.arka_yazim = True
        ar.xmany_arka("INSERT OR IGNORE INTO hl_dolum VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      [("t1", "0xa", 1, "BTC", 1.0, 1.0, "B", "Open Long", 0.0, 0.0, 0.0)] * 2)
        ok(ar.arka_bosalt(5) and ar.val("SELECT COUNT(*) FROM hl_dolum", (), 0) == 1, "dolum arşivi arka planda, yineleneni yok sayar")
        ar.kapat()
        mo = (KOK / "etre2" / "motor.py").read_text(encoding="utf-8")
        ok("self.db.arka_yazim = self.arsiv.arka_yazim = True" in mo and 'self.arsiv.xmany_arka("INSERT OR IGNORE INTO hl_dolum' in mo,
           "motor arka plan yazımını açar ve dolum arşivinde kullanır")
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
