"""Telegram kartlarını canlı veritabanının KOPYASIYLA çizer (motoru etkilemez). Çıktı veri/onizleme/.
Kullanım: .venv\\Scripts\\python -X utf8 araclar\\kart_onizle.py"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import durum as DR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.gorsel.bulten import ciz_bulten  # noqa: E402
from etre2.gorsel.kart import ciz_kart  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402


class Fiyat:
    def __init__(self, db):
        self.db, self.bilgi = db, {}

    def sol_usd_hizli(self):
        return float(self.db.meta("son_sol_usd", 0) or 0) or 150.0

    def token(self, mint):
        return self.db.one("SELECT * FROM token WHERE mint=?", (mint,)) or {}


class M:
    def __init__(self, yol):
        self.ayar = Ayar(KOK / "settings.json")
        self.db = DB(yol, SEMA)
        self.fiyat = Fiyat(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.kayit = Kayit(self.db)


def main():
    cik = KOK / "veri" / "onizleme"
    cik.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        kopya = Path(td) / "k.db"
        kaynak = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
        hedef = sqlite3.connect(kopya)
        kaynak.backup(hedef)
        kaynak.close()
        hedef.close()
        m = M(kopya)
        veri = DR.tum(m) if hasattr(m, "x") else {"ts": None, "spot": DR.taraf_durum(m, "spot"),
                                                 "kaldirac": DR.taraf_durum(m, "kaldirac"), "sol_usd": m.fiyat.sol_usd_hizli()}
        if "genel" not in veri:
            veri["genel"] = DR.genel_ozet(m, veri)        # 17 Kas: 3×2 özet (panel bandıyla aynı)
        (cik / "kart.png").write_bytes(ciz_kart(veri))
        olay = m.db.q("SELECT * FROM olay WHERE tur IN ('acilis','kapanis','kismi') AND taraf='spot' ORDER BY id DESC LIMIT 4")
        png = ciz_bulten(olay[::-1], m.kayit, "önizleme")
        if png:
            (cik / "bulten.png").write_bytes(png)
        m.db.kapat()
    print("yazıldı:", cik)


if __name__ == "__main__":
    main()
