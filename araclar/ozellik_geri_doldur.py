"""10 Kas: sinyal anı özelliklerini (durum_json.oz) 10 Kas öncesi KAPANMIŞ spot lab gölgelerine geri doldurur.
Yalnız iki alan, ikisi de sinyal anında bilinen bilgiyle: m = tokenın 12 sa değişimi (kendi 1 dk mumlarımız, ana + arşiv),
puan = trader'ın sinyalden önceki son puan anlık görüntüsü (param_gecmis). 'gd': 1 işareti = geri doldurma (ön kayıtlı ileri
test bunları SAYMAZ; bekçi karnesi geçmiş 10 günü görebilsin diye).
Güvenli: yalnız durum='kapali' gölgeler, satır başına atomik json_set, 200'lük kısa işlemler (motor çalışırken çalışır).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\ozellik_geri_doldur.py [--uygula] [--min-usd 1000]"""
from __future__ import annotations

import bisect
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KOK = Path(__file__).resolve().parent.parent
TEMIZ = 1793279460          # 29 Eki 16:11: fiyatsız açılış düzeltmesinden sonraki temiz lab dönemi
SAAT = 12.0


def main() -> int:
    uygula = "--uygula" in sys.argv
    min_usd = float(sys.argv[sys.argv.index("--min-usd") + 1]) if "--min-usd" in sys.argv else 1000.0
    db = sqlite3.connect(KOK / "veri" / "etre2.db", timeout=60)
    db.row_factory = sqlite3.Row
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True, timeout=60)
    rows = [dict(r) for r in db.execute(
        """SELECT p.id, p.trader_id, p.varlik, s.ts sts FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id
           WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='kapali' AND p.acilis_ts>=? AND s.usd>=?
             AND json_extract(p.durum_json,'$.oz') IS NULL""", (TEMIZ, min_usd))]
    print(f"geri doldurulacak gölge: {len(rows)} (alım ≥ {min_usd:g}$)")
    puanlar: dict[int, tuple[list, list]] = {}

    def puan(tid: int, ts: float):
        if tid not in puanlar:
            g = db.execute("SELECT ts, puan FROM param_gecmis WHERE taraf='spot' AND trader_id=? ORDER BY ts", (tid,)).fetchall()
            puanlar[tid] = ([x[0] for x in g], [x[1] for x in g])
        tss, ps = puanlar[tid]
        i = bisect.bisect_right(tss, ts) - 1
        return ps[i] if i >= 0 else None

    def mum(varlik: str, a: float, b: float, son: bool):
        """[a, b] aralığındaki ilk (son=False) ya da son (son=True) mum kapanışı; önce ana, sonra arşiv."""
        sira = "DESC" if son else "ASC"
        for c in (db, ar):
            r = c.execute(f"SELECT c FROM mum WHERE varlik=? AND ts>=? AND ts<=? ORDER BY ts {sira} LIMIT 1",
                          (varlik, int(a), int(b))).fetchone()
            if r and r[0]:
                return float(r[0])
        return None

    yaz, m_var, p_var = [], 0, 0
    for r in rows:
        t = r["sts"]
        oz: dict = {"gd": 1}
        hedef = t - SAAT * 3600
        eski = mum(r["varlik"], hedef - 60, hedef + max(180.0, SAAT * 3600 * 0.2), False)
        yeni = mum(r["varlik"], t - 360, t // 60 * 60 - 1, True) if eski else None
        if eski and yeni:
            oz["m"] = round(yeni / eski - 1, 4)
            m_var += 1
        pu = puan(r["trader_id"], t)
        if pu is not None:
            oz["puan"] = round(float(pu), 1)
            p_var += 1
        yaz.append((json.dumps(oz), r["id"]))
    print(f"12 sa trend ölçülebilen: {m_var} · puanı bilinen: {p_var}")
    if not uygula:
        print("kuru çalıştırma: yazmak için --uygula")
        return 0
    n = 0
    for i in range(0, len(yaz), 200):
        db.executemany("UPDATE pozisyon SET durum_json=json_set(durum_json,'$.oz',json(?)) WHERE id=? AND durum='kapali'"
                       " AND json_extract(durum_json,'$.oz') IS NULL", yaz[i:i + 200])
        db.commit()
        n += len(yaz[i:i + 200])
        time.sleep(0.15)                      # motorun yazıcısına nefes
    print(f"yazıldı: {n} gölge")
    return 0


if __name__ == "__main__":
    sys.exit(main())
