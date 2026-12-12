"""DuckDB ile hızlı analiz (28 Kas): canlı SQLite dosyalarını SALT OKUNUR bağlar; toplu (GROUP BY, pencere) sorgular için.

Motorun ortamında değil, araç ortamında çalışır (motorun bağımlılıklarına dokunulmaz):
    .venv-arac\\Scripts\\python.exe -X utf8 araclar\\duck.py "SELECT taraf, defter, count(*) FROM e.pozisyon GROUP BY ALL"
    .venv-arac\\Scripts\\python.exe -X utf8 araclar\\duck.py --ornek

Tablolar: `e.` = veri/etre2.db, `a.` = veri/arsiv.db (ör. e.pozisyon, e.sinyal, e.lab_sonuc, a.hl_dolum).
Başka betikten: `from duck import bagla; con = bagla(); con.sql("...").fetchall()`
İlk çalıştırmada DuckDB'nin resmî sqlite eklentisi bir kez indirilir.
"""
from __future__ import annotations

import os
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ORNEK = {
    "masa özeti (ana defter, kopya işlemler)":
        "SELECT taraf, gercek, count(*) AS n, round(avg(sonuc_pct) * 100, 2) AS ort_pct, round(sum(pnl), 4) AS pnl, "
        "round(avg(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) * 100, 0) AS karli_pct "
        "FROM e.pozisyon WHERE defter = 'ana' AND durum = 'kapali' AND trader_id != 0 GROUP BY ALL ORDER BY ALL",
    "çıkış nedenine göre (ana defter)":
        "SELECT taraf, cikis_neden, count(*) AS n, round(avg(sonuc_pct) * 100, 2) AS ort_pct, round(sum(pnl), 4) AS pnl "
        "FROM e.pozisyon WHERE defter = 'ana' AND durum = 'kapali' AND trader_id != 0 GROUP BY ALL ORDER BY taraf, n DESC",
    "gölge kolları, son 7 gün":
        "SELECT taraf, kol, count(*) AS n, round(avg(sonuc) * 100, 3) AS ort_pct, round(median(sonuc) * 100, 3) AS medyan_pct "
        "FROM e.lab_sonuc WHERE cikis_ts > epoch(now()) - 7 * 86400 GROUP BY ALL ORDER BY taraf, n DESC LIMIT 30",
}


def bagla(arsiv: bool = True):
    """Salt okunur bağlantı: e = etre2.db, a = arsiv.db."""
    import duckdb
    con = duckdb.connect(":memory:")
    con.execute("INSTALL sqlite; LOAD sqlite; SET sqlite_all_varchar = false;")
    yol = lambda ad: os.path.join(KOK, "veri", ad).replace("\\", "/")  # noqa: E731
    con.execute(f"ATTACH '{yol('etre2.db')}' AS e (TYPE sqlite, READ_ONLY)")
    if arsiv and os.path.exists(yol("arsiv.db")):
        con.execute(f"ATTACH '{yol('arsiv.db')}' AS a (TYPE sqlite, READ_ONLY)")
    return con


def _yaz(con, sql: str) -> None:
    t = time.time()
    r = con.sql(sql)
    print(r)
    print(f"({time.time() - t:.2f} sn)")


if __name__ == "__main__":
    con = bagla()
    if "--ornek" in sys.argv or len(sys.argv) < 2:
        for ad, sql in ORNEK.items():
            print("\n==", ad)
            try:
                _yaz(con, sql)
            except Exception as e:  # noqa: BLE001 — şema farkı: örnek atlanır, diğerleri çalışır
                print("  atlandı:", str(e)[:160])
    else:
        _yaz(con, sys.argv[1])
