r"""10 Kas: ofis ajanlarının işlevleri etre2/arkaplan.py'de (isimsiz). Ayar komutu her zaman uygulanır ve karar defterine
yazılır; stopu çok gevşeten komutta karar notuna uyarı düşer; settings.json dışarıdan değişince 'gelistirme' kaydı açılır;
saatlik mum arşivi eski mumları taşır, yenilere dokunmaz; bağlantı kopukluğu 3 dk sonra bir kez uyarılır.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_10kas_arkaplan.py"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.arkaplan import Arkaplan  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import ARSIV_SEMA, DB, SEMA  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Iz:
    def __init__(self, bagli):
        self.cuzdanlar, self.bagli = {"W": "x"}, bagli


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    A = Ayar(Path(td) / "s.json")
    db, ar = DB(Path(td) / "t.db", SEMA), DB(Path(td) / "a.db", ARSIV_SEMA)
    m = type("M", (), {})()
    m.ayar, m.db, m.arsiv = A, db, ar
    m.izleyici_oda, m.izleyici_aday, m.pump_akis = Iz(False), Iz(True), None
    ap = Arkaplan(m)

    eski = float(A.get("spot.stop_pct"))
    o = ap.ayar_komutu({"spot.stop_pct": eski + 20}, "Test komutu")
    ok(float(A.get("spot.stop_pct")) == eski + 20, "kullanıcı komutu uygulandı")
    ok(o and o["durum"] == "uygulandi" and "stop çok gevşiyor" in (o["karar_notu"] or ""), "riskli komutta karar notuna uyarı")
    ok(db.val("SELECT COUNT(*) FROM olay WHERE tur='karar'", (), 0) == 1, "karar olayı yazıldı")
    ok(db.val("SELECT COUNT(*) FROM oneri WHERE kaynak='gelistirme'", (), 0) == 0, "kendi uyguladığı değişiklik 'geliştirme' sayılmadı")
    A.ayarla({"spot.bant_ust_pct": 4.0}, "dis")
    ok(db.val("SELECT COUNT(*) FROM oneri WHERE kaynak='gelistirme'", (), 0) == 1, "dışarıdan değişiklik kayda geçti")

    now = int(time.time())
    db.xmany("INSERT INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)",
             [("X", now - 5 * 86400 + i * 60, 1, 1, 1, 1, 0) for i in range(10)] + [("X", now - 60, 1, 1, 1, 1, 0)])
    ok(ap.mum_arsivle() == 10, "eski mumlar taşındı")
    ok(db.val("SELECT COUNT(*) FROM mum", (), 0) == 1 and ar.val("SELECT COUNT(*) FROM mum", (), 0) == 10, "yeni mum yerinde")

    # 10 Kas: Arşiv sayfası satır kimliksiz tabloları istek yolunda saymaz (arka planda sayar, önbellekten gösterir)
    from etre2 import odalar as O
    r = {x["ad"]: x for x in O.arsiv_tablolari(m)}
    ok(r["mum"]["satir"] is None and not r["mum"]["yaklasik"], "satır kimliksiz tablo istek yolunda sayılmadı")
    for _ in range(100):
        if not O._ARSIV_KILIT.locked():
            break
        time.sleep(0.05)
    r = {x["ad"]: x for x in O.arsiv_tablolari(m)}
    ok(r["mum"]["satir"] == 10 and r["mum"]["sayim_ts"], "arka plan sayımı önbellekten gösterildi")
    ok(r["gunluk"]["yaklasik"] and r["gunluk"]["satir"] == 0, "satır kimlikli tablo max(rowid) ile")

    ap.hatirla("gozcu", "kopuk_oda", time.time() - 400)
    ap.baglanti_denetimi()
    ap.baglanti_denetimi()
    ok(db.val("SELECT COUNT(*) FROM olay WHERE tur='uyari' AND metin LIKE 'oda izleyicisi%'", (), 0) == 1,
       "kopuk izleyici bir kez uyarıldı")
    m.izleyici_oda.bagli = True
    ap.baglanti_denetimi()
    ok(ap.hafiza("gozcu", "kopuk_oda") is None, "bağlanınca kopukluk sıfırlandı")
    db.kapat()
    ar.kapat()

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
