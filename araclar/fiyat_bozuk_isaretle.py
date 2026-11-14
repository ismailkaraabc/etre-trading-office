"""10 Kas: bozuk fiyat okumasıyla kapanmış spot lab gölgelerini işaretler (silmez).
Ölçüt: gölgenin işaretsiz (':gec' ile bitmeyen) herhangi bir kolunda sonuç > ESIK (x101+). Kural merdiveni en çok +2 (ana) /
+4 (ana2x) verebilir; bu büyüklük ancak fiyat kaynağının yanlış çift/yanlış fiyat vermesiyle olur (ZEC 1212 $ -> 5,77 M$:
lab bütün kolları 12x'ten "sattı", karne kırpıp +%300 kazanç saydı). İşaretlenen kolların adı ':fiyatbozuk:gec' olur: puan,
oda testi, karne, kural sınavı ve ileri testler bu son eki zaten dışarıda tutar. Geri alma listesi veri/ altına yazılır.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\fiyat_bozuk_isaretle.py [--uygula]"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KOK = Path(__file__).resolve().parent.parent
ESIK = 100.0


def main() -> int:
    uygula = "--uygula" in sys.argv
    db = sqlite3.connect(KOK / "veri" / "etre2.db", timeout=60)
    db.row_factory = sqlite3.Row
    pid = [r[0] for r in db.execute("SELECT DISTINCT pozisyon_id FROM lab_sonuc WHERE taraf='spot' AND sonuc>? AND kol NOT LIKE '%:gec'", (ESIK,))]
    geri = []
    for p in pid:
        poz = db.execute("SELECT sembol, varlik, acilis_ts FROM pozisyon WHERE id=?", (p,)).fetchone()
        kollar = db.execute("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol NOT LIKE '%:gec'", (p,)).fetchall()
        print(f"#{p} {poz['sembol']} {time.strftime('%m-%d %H:%M', time.localtime(poz['acilis_ts']))}: {len(kollar)} kol, "
              f"en yüksek sonuç x{max(k['sonuc'] for k in kollar) + 1:.0f}")
        geri.append({"pozisyon_id": p, "kollar": [k["kol"] for k in kollar]})
    if not pid:
        print("işaretlenecek gölge yok")
        return 0
    if not uygula:
        print("kuru çalıştırma: yazmak için --uygula")
        return 0
    dosya = KOK / "veri" / f"fiyat_bozuk_{time.strftime('%Y%m%d_%H%M')}.json"
    dosya.write_text(json.dumps(geri, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in geri:
        db.execute("UPDATE lab_sonuc SET kol=kol||':fiyatbozuk:gec' WHERE pozisyon_id=? AND kol NOT LIKE '%:gec'", (g["pozisyon_id"],))
        db.execute("UPDATE pozisyon SET durum_json=json_set(durum_json,'$.fiyat_bozuk',1) WHERE id=? AND durum='kapali'", (g["pozisyon_id"],))
        db.commit()
    print(f"işaretlendi: {len(geri)} gölge · geri alma listesi {dosya.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
