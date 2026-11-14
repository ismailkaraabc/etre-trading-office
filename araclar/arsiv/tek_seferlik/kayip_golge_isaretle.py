"""25 Eki: geçmişteki yetim lab gölgelerini işaretle.
Bakiye mutabakatı (satış kaçtı -> 15-30 dk sonra o anki fiyatla ayna satış) ile kapanan spot lab gölgelerinin O ANDA yazılan
lab_sonuc satırları ':kayip:gec' ekini alır (puan/oda testi/öğrenme/ileri test dışı). Daha önce kendi kuralıyla (stop, süreli)
bitmiş kollar ölçümdür, dokunulmaz. Kaynak: veri/kayit/motor.log "bakiye mutabakatı (lab)" satırlarındaki #pozisyon.
Geri alma: veri/kayip_golge_<tarih>.json (pozisyon_id, kol) listesi.
Çalıştırma: .venv\\Scripts\\python -X utf8 araclar\\kayip_golge_isaretle.py [--kuru]"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KURU = "--kuru" in sys.argv

ids: set[int] = set()
for ln in (KOK / "veri/kayit/motor.log").open(encoding="utf-8", errors="ignore"):
    if "bakiye mutabakatı (lab)" in ln:
        m = re.search(r"#(\d+)", ln)
        if m:
            ids.add(int(m.group(1)))
print("günlükte mutabakat kapanışı:", len(ids), "gölge")

db = sqlite3.connect(str(KOK / "veri/etre2.db"), timeout=30)
db.row_factory = sqlite3.Row
q = ",".join(map(str, ids)) or "0"
satir = db.execute(f"""SELECT l.pozisyon_id, l.kol, l.sonuc FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id
    WHERE l.pozisyon_id IN ({q}) AND l.kol NOT LIKE '%:gec' AND p.kapanis_ts IS NOT NULL
      AND ABS(l.cikis_ts - p.kapanis_ts) < 2""").fetchall()
ana = [r for r in satir if r["kol"] == "ana"]
print(f"işaretlenecek: {len(satir)} satır, {len(ana)} ana kolu (ana ort. {100 * sum(r['sonuc'] for r in ana) / max(1, len(ana)):+.1f}%)")
if KURU:
    sys.exit(0)
yedek = KOK / "veri" / f"kayip_golge_{time.strftime('%d%b').lower()}.json"
yedek.write_text(json.dumps([[r["pozisyon_id"], r["kol"]] for r in satir]), encoding="utf-8")
with db:
    n = 0
    for r in satir:
        n += db.execute("UPDATE lab_sonuc SET kol=kol||':kayip:gec' WHERE pozisyon_id=? AND kol=?",
                        (r["pozisyon_id"], r["kol"])).rowcount
print("güncellenen:", n, "| geri alma:", yedek.name)
print("kalan sağlam ana (bu gölgelerde, önceden bitmiş):",
      db.execute(f"SELECT COUNT(*) FROM lab_sonuc WHERE pozisyon_id IN ({q}) AND kol='ana'").fetchone()[0])
