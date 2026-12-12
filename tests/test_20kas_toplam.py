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
    # 8 Ara: eğri yalnız kapanan işlemler; spot SOL defteri o anın SOL fiyatıyla $ (açık K/Z / deger_usd kullanılmaz)
    db.ekle("kasa_hareket", dict(ts=t0 - 5, taraf="spot", tur="yatirma", sol=3.0, usd=220.0, mod="gercek"))
    db.ekle("kasa_hareket", dict(ts=t0 - 5, taraf="kaldirac", tur="yatirma", sol=0, usd=250.0, mod="gercek"))
    db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", varlik="BTC", yon="long", durum="kapali", acilis_ts=t0, kapanis_ts=t0 + 700,
                             maliyet=10.0, gelen=8.0, ucret=0.0, funding=0.0, gercek=1))
    for i in range(5):
        ts = t0 + i * 300
        db.ekle("kasa_seri", dict(ts=ts, taraf="spot", mod="gercek", deger=3.0, deger_usd=999.0, sol_usd=70.0 + i))
        db.ekle("kasa_seri", dict(ts=ts + 0.001, taraf="kaldirac", mod="gercek", deger=2.0, deger_usd=999.0))
    db.ekle("kasa_seri", dict(ts=t0 - 999, taraf="spot", mod="sim", deger=3.0, deger_usd=10.0))          # başka mod
    m = SimpleNamespace(db=db, kasa=SimpleNamespace(mod=lambda t: "gercek", bu=lambda t: 80.0))
    DR._SERI_ONBELLEK.clear()
    s = DR._seri_toplam(m)
    ok(len(s) == 6, f"iki masanın damgaları + şimdi ({len(s)})")
    ok(abs(s[0][1] - (210.0 + 250.0)) < 1e-9 and abs(s[-2][1] - (222.0 + 248.0)) < 1e-9 and abs(s[-1][1] - (240.0 + 248.0)) < 1e-9,
       f"toplam = spot SOL × fiyat + kaldıraç yatırılan + kapanan ({s[0][1]}, {s[-2][1]}, {s[-1][1]})")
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
