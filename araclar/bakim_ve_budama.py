"""Veritabanı bakımı (8 Kas eklendi, 9 Kas güvenli hale getirildi).

8 Kas sürümü sinyal (14 g) ve lab_sonuc (21 g) satırlarını SİLİYORDU; 8 Kas 09:57'de çalıştı, 9 Kas'ta yedekten geri yüklendi
(veri/yedek/etre2_bakim_20261108_095717.db). Bu veriler kullanıcı verisidir ve trader puanlarını / kural_sinav ölçümlerini besler:
kullanıcı onayı olmadan silinmez. Bu betik artık yalnız:
  1. yedek alır,
  2. 3 günden eski mumları arsiv.db'ye taşır (motorun saatlik arşivcisiyle aynı iş),
  3. VACUUM yapar.
Motor çalışırken ÇALIŞMAZ (VACUUM uzun süre yazma kilidi tutar; motorun 30 sn bekleme süresini aşar).
"""
from __future__ import annotations

import socket
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "veri"
DB_YOL = VERI / "etre2.db"
ARSIV_YOL = VERI / "arsiv.db"
YEDEK_DIR = VERI / "yedek"
MOTOR_PORT = 8803


def motor_calisiyor() -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", MOTOR_PORT)) == 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if motor_calisiyor():
        print(f"Motor çalışıyor (port {MOTOR_PORT}); önce uygulamayı kapatın. Bakım yapılmadı.")
        return 1
    YEDEK_DIR.mkdir(parents=True, exist_ok=True)
    yedek = YEDEK_DIR / f"etre2_bakim_{time.strftime('%Y%m%d_%H%M%S')}.db"
    print(f"1. Yedek: {yedek.name}")
    kaynak, hedef = sqlite3.connect(DB_YOL), sqlite3.connect(yedek)
    kaynak.backup(hedef)
    hedef.close()
    kaynak.close()

    print("2. Eski mumlar arşive taşınıyor...")
    db = sqlite3.connect(DB_YOL, timeout=60)
    ar = sqlite3.connect(ARSIV_YOL, timeout=60)
    sinir = int(time.time() - 3 * 86400)
    tasinan = 0
    while True:
        rows = db.execute("SELECT varlik, ts, o, h, l, c, v FROM mum WHERE ts < ? LIMIT 50000", (sinir,)).fetchall()
        if not rows:
            break
        ar.executemany("INSERT OR IGNORE INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)", rows)
        ar.commit()
        db.executemany("DELETE FROM mum WHERE varlik=? AND ts=?", [(r[0], r[1]) for r in rows])
        db.commit()
        tasinan += len(rows)
    ar.close()
    print(f"   {tasinan:,d} mum taşındı.")

    print("3. VACUUM...")
    t0 = time.time()
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.execute("VACUUM")
    db.execute("PRAGMA optimize")
    db.close()
    print(f"   {time.time() - t0:.0f} sn · etre2.db {DB_YOL.stat().st_size / 2**20:,.0f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
