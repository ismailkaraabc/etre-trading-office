"""23 Eki: eski/düşük önbellek fiyatıyla (trader fiyatından >%5 ucuz) açılmış spot lab gölgelerini hariç tut.
Kapanmış sonuçlar: kol -> kol||':bayat:gec' (her sorguda dışarıda). Açık olanlar: durum_json.bayat=1 (kapanınca öyle yazılır).
Geri alma: veri/bayat_golge_23eki.json'daki pozisyon kimlikleri için kol'dan ':bayat:gec' çıkarılır."""
import json
import sqlite3
import time
from pathlib import Path

VERI = Path(__file__).resolve().parents[1] / "veri"
c = sqlite3.connect(VERI / "etre2.db", timeout=30)
ids = [r[0] for r in c.execute("SELECT id FROM pozisyon WHERE taraf='spot' AND defter='lab' AND kayma_pct < -0.05")]
acik = [r[0] for r in c.execute("SELECT id FROM pozisyon WHERE taraf='spot' AND defter='lab' AND kayma_pct < -0.05 AND durum='acik'")]
(VERI / "bayat_golge_23eki.json").write_text(json.dumps({"ts": time.time(), "pozisyon": ids, "acik": acik}), encoding="utf-8")
with c:
    n = 0
    for i in range(0, len(ids), 500):
        parca = ids[i:i + 500]
        q = ",".join("?" * len(parca))
        n += c.execute(f"UPDATE lab_sonuc SET kol=kol||':bayat:gec' WHERE taraf='spot' AND kol NOT LIKE '%:gec'"
                       f" AND pozisyon_id IN ({q})", parca).rowcount
    for pid in acik:
        dj = json.loads(c.execute("SELECT durum_json FROM pozisyon WHERE id=?", (pid,)).fetchone()[0] or "{}")
        dj["bayat"] = 1
        c.execute("UPDATE pozisyon SET durum_json=? WHERE id=?", (json.dumps(dj), pid))
print(f"pozisyon {len(ids)} (açık {len(acik)}), işaretlenen lab_sonuc satırı {n}")
