"""Veri kalitesi bekçisi testleri (25 Eki): eşik mantığı saf fonksiyonda (kalite.kontrol).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_kalite.py"""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.kalite import ESIK, kontrol  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def adlar(d, esik=None):
    return [a for a, _ in kontrol(d, esik)]


ok(adlar({}) == [], "boş ölçüm uyarı vermez")
ok(adlar({"yetim": {"n": 100, "pct": 12.0}}) == ["yetim"], "yetim payı eşiği")
ok(adlar({"yetim": {"n": 10, "pct": 50.0}}) == [], "az örnekle yetim uyarısı yok")
ok(adlar({"kayma_pct": 6.0}) == ["kayma"], "giriş kayması")
ok(adlar({"pump": {"ham_akis": {"pump1": 30, "amm1": 25}}}) == ["pump_gecikme"], "tüm bacaklar geride")
ok(adlar({"pump": {"ham_akis": {"pump1": 2, "amm1": 70}}}) == ["pump_bacak"], "tek bacak çok geride")
ok(adlar({"pump": {"ham_akis": {"pump1": 2, "amm1": 25}}}) == [], "bir bacak sağlamsa uyarı yok")
ok(adlar({"pump": {"kopma_saat": 500}}) == ["pump_kopma"] and adlar({"pump": {"kopma_saat": 300}}) == [], "saatlik kopma (10 Kas: eşik 450)")
ok(adlar({"coken": ["kaldirac_izle"]}) == ["gorev_kaldirac_izle"] and adlar({"hl_poll_durdu": True}) == ["hl_poll"], "çöken görev / duran yoklama uyarısı")
ok(adlar({"pump": {"kopma_saat": None}}) == [], "kopma ölçülemediyse uyarı yok")
ok(adlar({"pump": {"dusen": 3}}) == ["pump_dusen"], "kuyruk düşen")
ok(adlar({"pump": {"sessiz_dk": 20}}) == ["pump_sessiz"], "pump sessiz")
ok(adlar({"izleyici": {"oda": False, "aday": True}}) == ["izleyici_oda"], "izleyici kopuk")
ok(adlar({"fomo": {"bagli": False}}) == ["fomo"], "fomo kopuk")
ok(adlar({"fomo": {"bagli": True, "sessiz_dk": 30}}) == ["fomo_sessiz"], "fomo sessiz")
ok(adlar({"hl_ws": False}) == ["hl"], "HL kopuk")
ok(adlar({"hata_saat": 25}) == ["hata"], "saatlik hata")
ok(adlar({"takilma_sn": 7.0}) == ["takilma"], "döngü takılması")
ok(adlar({"yedek_saat": 40}) == ["yedek"], "yedek yaşı")
ok(adlar({"disk_gb": 2.0}) == ["disk"], "disk boşluğu")
ok(adlar({"helius_kota": True}) == ["helius"], "helius kotası")
ok(adlar({"yetim": {"n": 100, "pct": 12.0}}, {"yetim_pct": 20}) == [], "ayar eşiği geçersiz kılar")
ok(set(ESIK) >= {"yetim_pct", "gecikme_sn", "tekrar_dk"}, "varsayılan eşikler tam")
# metinler Türkçe ve kısa
m = dict(kontrol({"yetim": {"n": 100, "pct": 12.0}, "disk_gb": 1.0}))
ok(all(len(v) < 160 for v in m.values()) and "yetim" in m["yetim"], "uyarı metni kısa ve anlamlı")

# 28 Eki: Helius gelişmiş API sayacı (gün + modül başı, meta'da birikir)
import tempfile  # noqa: E402
import time  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kesif import helius_say  # noqa: E402
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    db = DB(Path(td) / "t.db", SEMA)
    helius_say(db, "eslesme")
    helius_say(db, "eslesme")
    helius_say(db, "uzun", 6)
    helius_say(db, "uzun", 0)
    ok(db.meta("helius_say:" + time.strftime("%Y-%m-%d")) == {"eslesme": 2, "uzun": 6}, "helius sayacı modül başı birikir")
    db.kapat()

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
