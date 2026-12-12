"""24 Kas: Neon denetimi tur 4 düzeltmeleri — Telegram HTML kaçışı, bozuk ayar dosyasıyla açılış, toplam kasa serisi eşlemesi,
teklifsiz stop zaman şartı, ayar bölüm atlatması. Ağ yok.
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_24kas_tur4.py"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as N

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import durum as DR  # noqa: E402
from etre2.ayar import Ayar, ayar_denetle  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.telegram.api import etiketsiz, html_guvenli  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


t = '<b>Özet</b> likidite <10k · kapanış 36 < 60 · <code>x</code> <a href="u">l</a> <%10 · a &lt; b'
h = html_guvenli(t)
ok("&lt;10k" in h and "36 &lt; 60" in h and "&lt;%10" in h, "ham '<' kaçışlanır")
ok("<b>Özet</b>" in h and "<code>x</code>" in h and '<a href="u">l</a>' in h and "a &lt; b" in h, "bilinen etiketler ve mevcut kaçışlar korunur")
e = etiketsiz(h)
ok(e == "Özet likidite <10k · kapanış 36 < 60 · x l <%10 · a < b", f"düz metin yedeği metni kesmez ({e})")

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    yol = Path(td) / "s.json"
    yol.write_text("{bozuk", encoding="utf-8")
    try:
        Ayar(yol)
        ok(False, "bozuk settings.json ile açılış hata vermeli")
    except RuntimeError:
        ok(True, "bozuk settings.json ile açılış reddedilir (varsayılanlarla sim'e düşmez)")
    yol.write_text("{}", encoding="utf-8")
    A = Ayar(yol)
    yol.write_text("{bozuk", encoding="utf-8")
    ok(A.yukle() == set() and A.get("spot.stop_pct") is not None, "çalışırken bozulursa önceki ayarlar korunur")
    ok(not (Path(td) / "yok.json").exists() and Ayar(Path(td) / "yok.json").get("genel.mod_spot") == "sim", "dosya yoksa varsayılanlar (ilk kurulum)")

    db = DB(Path(td) / "t.db", SEMA)
    t0 = float(int(time.time()) - 5000)
    # 8 Ara: toplam eğri yalnız kapanan işlemlerden; kaldıraç spotun damgalarında hesaplanır (saniye sınırı eşleşmesi gereksiz)
    db.ekle("kasa_hareket", dict(ts=t0 - 10, taraf="spot", tur="yatirma", sol=3.0, usd=200.0, mod="gercek"))
    db.ekle("kasa_hareket", dict(ts=t0 - 10, taraf="kaldirac", tur="yatirma", sol=0, usd=250.0, mod="gercek"))
    for i in range(4):
        db.ekle("kasa_seri", dict(ts=t0 + i * 300 + 0.96, taraf="spot", mod="gercek", deger=3.0, deger_usd=200.0, sol_usd=200 / 3))
        db.ekle("kasa_seri", dict(ts=t0 + i * 300 + 1.02, taraf="kaldirac", mod="gercek", deger=2.0, deger_usd=250.0))
    DR._SERI_ONBELLEK.clear()
    s = DR._seri_toplam(N(db=db, kasa=N(mod=lambda _: "gercek", bu=lambda _: 200 / 3)))
    ok(len(s) == 5 and all(abs(x[1] - 450.0) < 1e-6 for x in s), f"her damga + 'şimdi' noktası ({len(s)})")
    db.kapat()

ok(ayar_denetle({"anahtar": {"telegram_token": ""}}) is not None and ayar_denetle({"spot": {"stop_pct": 1}}) is not None,
   "bölüm sözlüğüyle ayar denetimi atlatılamaz")
ok(ayar_denetle({"spot.stop_pct": 35}) is None, "tekil ayar geçer")

ms = (KOK / "etre2" / "spot" / "masa.py").read_text(encoding="utf-8")
ok("TEYITSIZ_SN = 25.0" in ms and ms.count("TEYITSIZ_SN") >= 3, "teklifsiz stop zaman şartı")
bt = (KOK / "etre2" / "telegram" / "bot.py").read_text(encoding="utf-8")
ok("UPDATE olay SET tg=2" in bt and "_durum_bekle" in bt, "atlanan olay tg=2, durum kartı geri çekilme")
js = (KOK / "etre2" / "web" / "terminal.js").read_text(encoding="utf-8")
ok('a.yon === "short" ? -a.fiyat_deg : a.fiyat_deg' in js, "SHORT fiyat rengi yöne göre")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
