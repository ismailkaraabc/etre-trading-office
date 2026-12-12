"""Veri katmanı testleri (24 Eki tarama 10): günlük yedek tutarlı, bütünlük denetimli, eski yedekler budanır; aynı gün
ikinci kez alınmaz. Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_veri.py"""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import threading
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


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    db = DB(Path(td) / "etre2.db", SEMA)
    db.meta_yaz("deneme", {"a": 1})
    yk = Path(td) / "yedek"
    yk.mkdir()
    for g in ("20261001", "20261002", "20261003"):
        (yk / f"etre2_{g}.db").write_bytes(b"x")
    dosya, kontrol = db.yedekle(yk, tut=3)
    ok(dosya and dosya.exists() and kontrol == "ok", f"yedek alındı ({kontrol})")
    c = sqlite3.connect(dosya)
    ok(c.execute("SELECT v FROM meta WHERE k='deneme'").fetchone()[0] == '{"a": 1}', "yedek içeriği tam")
    c.close()
    ok(sorted(p.name for p in yk.glob("etre2_*.db"))[0] == "etre2_20261002.db" and len(list(yk.glob("etre2_*.db"))) == 3,
       "en eski yedek budandı, 3 kaldı")
    ok(db.yedekle(yk, tut=3)[1] == "zaten var", "aynı gün ikinci yedek alınmaz")
    # 5 Kas: sürekli yazım altında yedek biter, yarım dosyalar temizlenir, sıfırlama yedeği budanmaz
    db.x("CREATE TABLE IF NOT EXISTS dolgu (v TEXT)")
    for _ in range(3000):
        db.x("INSERT INTO dolgu VALUES (?)", ("x" * 2000,))
    yk2 = Path(td) / "yedek2"
    yk2.mkdir()
    for ad in ("etre2_20261001.db", "etre2_20261002.db", "etre2_20261003.db", "etre2_20261001_0900_kasa_sifirlama_oncesi.db"):
        (yk2 / ad).write_bytes(b"x")
    (yk2 / "etre2_20261001.db.tmp").write_bytes(b"x")
    (yk2 / "etre2_20261001.db.tmp-wal").write_bytes(b"x")
    dur = threading.Event()

    def yazar():
        y = sqlite3.connect(Path(td) / "etre2.db", timeout=30)
        while not dur.is_set():
            y.execute("INSERT INTO dolgu VALUES ('y')")
            y.commit()
        y.close()

    th = threading.Thread(target=yazar)
    th.start()
    t0 = time.time()
    dosya, kontrol = db.yedekle(yk2, tut=3)
    sure = time.time() - t0
    dur.set()
    th.join()
    ok(kontrol == "ok" and sure < 20, f"sürekli yazım altında yedek bitti ({kontrol}, {sure:.1f} sn)")
    ok(not list(yk2.glob("*.tmp*")), "yarım yedek dosyaları temizlendi")
    ok((yk2 / "etre2_20261001_0900_kasa_sifirlama_oncesi.db").exists(), "sıfırlama yedeği budanmadı")
    ok(not (yk2 / "etre2_20261001.db").exists() and (yk2 / "etre2_20261002.db").exists(), "günlük budama sürüyor")
    db.kapat()

    # ayar: art arda yazımlar (aynı dosya zaman damgası) bellekte hep uygulanır
    from etre2.ayar import Ayar
    A = Ayar(Path(td) / "s.json")
    kayip = 0
    for i in range(200):
        A.ayarla({"spot.stop_pct": 30.0 + i % 2}, "test")
        A.ayarla({"genel.mod_spot": "gercek" if i % 2 else "sim"}, "test")
        kayip += A.get("genel.mod_spot") != ("gercek" if i % 2 else "sim") or A.get("spot.stop_pct") != 30.0 + i % 2
    ok(kayip == 0, f"art arda ayar yazımları uygulandı (kayıp {kayip})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
