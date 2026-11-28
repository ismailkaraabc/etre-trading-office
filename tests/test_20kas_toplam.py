"""20 Kas: toplam kasa serisi (iki masa $ toplamı) + panel delta + Telegram kartı + seçim listesinin açılışta yüklenmesi. Ağ yok.
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_20kas_toplam.py"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import durum as DR  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.secim import Secim  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    db = DB(Path(td) / "t.db", SEMA)
    t0 = time.time() - 3600
    for i in range(5):
        ts = t0 + i * 300
        db.ekle("kasa_seri", dict(ts=ts, taraf="spot", mod="gercek", deger=3.0, deger_usd=220.0 + i))
        db.ekle("kasa_seri", dict(ts=ts + 0.001, taraf="kaldirac", mod="gercek", deger=2.0, deger_usd=250.0 - i * 0.5))
    db.ekle("kasa_seri", dict(ts=t0 + 9999, taraf="kaldirac", mod="gercek", deger=2.0, deger_usd=1.0))   # eşi yok
    db.ekle("kasa_seri", dict(ts=t0 - 999, taraf="spot", mod="sim", deger=3.0, deger_usd=10.0))          # başka mod
    m = SimpleNamespace(db=db, kasa=SimpleNamespace(mod=lambda t: "gercek"))
    DR._SERI_ONBELLEK.clear()
    s = DR._seri_toplam(m)
    ok(len(s) == 5, f"yalnız iki masanın da olduğu damgalar ({len(s)})")
    ok(abs(s[0][1] - 470.0) < 1e-9 and abs(s[-1][1] - (224.0 + 248.0)) < 1e-9, f"toplam = spot $ + kaldıraç $ ({s[0][1]}, {s[-1][1]})")
    ok(s == sorted(s), "zaman sıralı")

    # seçim listesi kaydı -> yeni nesnede yüklenir
    m2 = SimpleNamespace(db=db, ayar=None)
    db.meta_yaz("kal_secim_son", {"ts": time.time(), "secilen": ["0xaa"], "coinler": ["SKY"]})
    sc = Secim(m2)
    ok(sc.uygun({"kimlik": "0xAA"}, "SKY"), "açılışta son seçim listesi yüklenir (ilk 5 dk boş kalmaz)")
    db.meta_yaz("kal_secim_son", {"ts": time.time() - 3 * 3600, "secilen": ["0xaa"], "coinler": ["SKY"]})
    ok(not Secim(m2).secilen, "2 saatten eski liste yüklenmez")
    db.kapat()

src = (KOK / "etre2" / "sunucu.py").read_text(encoding="utf-8")
ok("len(bilinen) == 3" in src and "abs(float(a) - float(s[-1][0])) < 1e-3" in src, "panel delta: toplam seri + sayı karşılaştırması")
js = (KOK / "etre2" / "web" / "terminal.js").read_text(encoding="utf-8")
ok('class="b-toplam"' in js and "${gts}" in js, "panel: toplam kasa bölümü + delta")

# Telegram kartı: genel.seri varsa bölüm çizilir, görsel uzar
from etre2.gorsel import kart as KT  # noqa: E402
ok(callable(getattr(KT, "_toplam_egri", None)) and KT.TOPLAM_H > 100, "kart: toplam eğri bölümü")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
