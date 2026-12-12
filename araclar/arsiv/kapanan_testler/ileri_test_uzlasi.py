"""uzlasi_v1 ileri test değerlendiricisi (ön kayıt: araclar/ileri_test_uzlasi_v1.json). Salt okunur.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\ileri_test_uzlasi.py"""
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
K = json.loads((KOK / "araclar" / "ileri_test_uzlasi_v1.json").read_text(encoding="utf-8"))


def degerlendir(c, bas=None, bit=None):
    bas = K["pencere"]["baslangic_ts"] if bas is None else bas
    bit = K["pencere"]["bitis_ts"] if bit is None else bit
    rows = c.execute("SELECT l.kol, l.sonuc, l.acilis_ts, p.varlik FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                     " WHERE l.taraf='kaldirac_uzlasi' AND l.sonuc IS NOT NULL AND l.acilis_ts>=? AND l.acilis_ts<?",
                     (bas, bit)).fetchall()
    kol = defaultdict(list)
    for k, s, ts, coin in rows:
        kol[k].append((s, ts, coin))
    out = {"ad": K["ad"], "kollar": {k: {"n": len(v), "ort": st.mean(x[0] for x in v),
                                         "medyan": st.median(x[0] for x in v)} for k, v in sorted(kol.items())}}
    A = kol.get(K["birincil"], [])
    acik = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='uzlasi' AND durum='acik'"
                     " AND acilis_ts>=? AND acilis_ts<? AND json_extract(durum_json,'$.v')='n6'", (bas, bit)).fetchone()[0]
    if not A:
        out["karar"] = "veri birikiyor"
        return out
    y = [x[0] for x in A]
    coin = defaultdict(list)
    for s, _, co in A:
        coin[co].append(s)
    ks = sorted(coin)
    rnd = random.Random(24)
    bs = sorted(st.mean([s for k in rnd.choices(ks, k=len(ks)) for s in coin[k]]) for _ in range(2000))
    gun = defaultdict(list)
    for s, ts, _ in A:
        gun[time.strftime("%Y-%m-%d", time.localtime(ts))].append(s)
    gl = [st.mean(v) > 0 for _, v in sorted(gun.items()) if len(v) >= 3]
    oran = sum(gl) / len(gl) if gl else 0.0
    olc = [("n >= 30", len(y) >= 30), ("ort > +0,003", st.mean(y) > 0.003),
           ("coin kümeli %90 GA alt > 0", bs[100] > 0), ("artı gün oranı >= %57", bool(gl) and oran >= 4 / 7 - 1e-9)]
    out.update(ga90=(bs[100], bs[1899]), gun=(sum(gl), len(gl)), olcutler=olc, acik_birincil=acik)
    if time.time() < bit + 12 * 3600 or acik:
        out["karar"] = "pencere sürüyor" if time.time() < bit else "birincil pozisyonlar kapanıyor"
    elif len(y) < 30:
        out["karar"] = "yetersiz veri (bir kez +7 gün uzatılabilir)"
    else:
        out["karar"] = "GEÇTİ" if all(o for _, o in olc) else "GEÇMEDİ"
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    hepsi = "--hepsi" in sys.argv          # ısınma dahil (karar için değil)
    print(json.dumps(degerlendir(c, 0 if hepsi else None), ensure_ascii=False, indent=1, default=str))
