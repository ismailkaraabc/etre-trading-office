"""29 Eki: geçmişte fiyatsız açılmış spot lab gölgelerini işaretle.
DEX fiyatı yokken lab trader'ın fiyatından ~5 sn gecikmeye rağmen sıfır kaymayla açıyordu (durum_json.lik NULL, 'fk' yok;
giris_fiyat = trader_fiyat, taban değil). Bu gölgelerin bütün lab_sonuc satırları ':fiyatsiz:gec' ekini alır (puan, oda
testi, öğrenme, ileri test dışı). Hâlâ açık olanları lab._fiyatsiz kapanışta aynı şekilde işaretler.
Geri alma: veri/fiyatsiz_golge_<tarih>.json (pozisyon_id, kol) listesi.
Çalıştırma: .venv\\Scripts\\python -X utf8 araclar\\fiyatsiz_golge_isaretle.py [--kuru]"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KURU = "--kuru" in sys.argv

db = sqlite3.connect(str(KOK / "veri/etre2.db"), timeout=60)
db.row_factory = sqlite3.Row
satir = db.execute("""SELECT l.pozisyon_id, l.kol, l.sonuc FROM lab_sonuc l JOIN pozisyon p ON p.id = l.pozisyon_id
    WHERE p.taraf = 'spot' AND p.defter = 'lab' AND l.kol NOT LIKE '%:gec'
      AND json_type(p.durum_json, '$.lik') = 'null' AND json_type(p.durum_json, '$.fk') IS NULL""").fetchall()
ana = [r for r in satir if r["kol"] == "ana"]
print(f"işaretlenecek: {len(satir)} satır, {len({r['pozisyon_id'] for r in satir})} gölge, {len(ana)} ana kolu "
      f"(ana ort. {100 * sum(max(-1, min(3, r['sonuc'])) for r in ana) / max(1, len(ana)):+.1f}%)")
if KURU:
    sys.exit(0)
yedek = KOK / "veri" / f"fiyatsiz_golge_{time.strftime('%d%b').lower()}.json"
yedek.write_text(json.dumps([[r["pozisyon_id"], r["kol"]] for r in satir]), encoding="utf-8")
with db:
    n = db.executemany("UPDATE lab_sonuc SET kol = kol || ':fiyatsiz:gec' WHERE pozisyon_id = ? AND kol = ?",
                       [(r["pozisyon_id"], r["kol"]) for r in satir]).rowcount
print("güncellenen:", n, "| geri alma:", yedek.name)
