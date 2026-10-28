"""sure_yok_kal_v1 ileri test değerlendiricisi (ölçüt: araclar/ileri_test_sure_yok_kal_v1.json, DONMUŞ).
Kullanım: python araclar/ileri_test_sure_yok_kal.py"""
import json
import math
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
OLC = json.loads((KOK / "araclar" / "ileri_test_sure_yok_kal_v1.json").read_text(encoding="utf-8"))
T0, T1 = (time.mktime(time.strptime(OLC["pencere"][k], "%Y-%m-%d %H:%M")) for k in ("bas", "bit"))
KARAR = time.mktime(time.strptime("2026-11-10 00:00", "%Y-%m-%d %H:%M"))


def kirp(x):
    return max(-1.0, min(x or 0.0, 1.0))


def ort(v):
    return sum(v) / len(v) if v else float("nan")


def kume_se(satirlar):
    """Trader kümelenmiş ortalama standart hatası (satır: (d, trader))."""
    n = len(satirlar)
    if n < 2:
        return float("nan")
    m = ort([d for d, _ in satirlar])
    k = defaultdict(float)
    for d, tid in satirlar:
        k[tid] += d - m
    g = len(k)
    if g < 2:
        return float("nan")
    return math.sqrt(sum(v * v for v in k.values()) * g / (g - 1)) / n


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    rows = c.execute("""SELECT a.pozisyon_id, a.trader_id, a.acilis_ts, a.sonuc, b.sonuc, a.neden
        FROM lab_sonuc a JOIN lab_sonuc b ON b.pozisyon_id=a.pozisyon_id AND b.kol='sure_yok'
        WHERE a.taraf='kaldirac' AND a.kol='ana' AND COALESCE(a.kaynak,'v2')='v2' AND a.acilis_ts>=? AND a.acilis_ts<?""",
                     (T0, T1)).fetchall()
    acik = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='lab' AND durum='acik'"
                     " AND acilis_ts>=? AND acilis_ts<?", (T0, T1)).fetchone()[0]
    print(f"{OLC['ad']} · pencere {OLC['pencere']['bas']} – {OLC['pencere']['bit']} · şimdi {time.strftime('%m-%d %H:%M')}")
    s = [(kirp(y) - kirp(a), tid, time.strftime("%m-%d", time.localtime(t)), n) for _, tid, t, a, y, n in rows]
    ana = [kirp(a) for *_, a, _, _ in rows]
    yok = [kirp(y) for *_, y, _ in rows]
    d = [x[0] for x in s]
    se = kume_se([(x[0], x[1]) for x in s])
    m = ort(d)
    alt, ust = m - 1.96 * se, m + 1.96 * se
    print(f"  eşli n {len(s)} (pencerede hâlâ açık gölge {acik}) · ana {100*ort(ana):+.2f}% · sure_yok {100*ort(yok):+.2f}%")
    print(f"  fark sure_yok−ana {100*m:+.2f} pt · GA95 [{100*alt:+.2f}, {100*ust:+.2f}] (trader kümelenmiş)")
    gun = defaultdict(list)
    for x in s:
        gun[x[2]].append(x[0])
    gecerli = {g: v for g, v in gun.items() if len(v) >= 20}
    iyi = sum(1 for v in gecerli.values() if ort(v) > 0)
    print(f"  gün: {iyi}/{len(gecerli)} günde fark > 0 (≥20 eşli gün) · " +
          " ".join(f"{g} {100*ort(v):+.1f}({len(v)})" for g, v in sorted(gun.items())))
    ss = [x[0] for x in s if x[3] == "sureli_stop"]
    print(f"  bilgi: ana süreli stopla kapanan {len(ss)} gölgede fark {100*ort(ss):+.2f} pt")
    katki = defaultdict(float)
    for x in s:
        katki[x[1]] += x[0]
    if katki:
        enb = max(katki, key=lambda k: abs(katki[k]))
        kalan = [x[0] for x in s if x[1] != enb]
        print(f"  bilgi: en büyük katkılı trader ({enb}) çıkınca fark {100*ort(kalan):+.2f} pt")
    o = [len(s) >= 1000, m > 0 and alt > 0, len(gecerli) >= 5 and iyi / len(gecerli) >= 0.6]
    for ad, v in zip(OLC["olcutler"], o):
        print(f"    [{'✓' if v else ' '}] {ad}")
    if time.time() < KARAR:
        print("  KARAR YOK: karar zamanı 2026-11-10 00:00")
    elif all(o):
        print("  SONUÇ: GEÇTİ — kullanıcıya sim ana masada kaldirac.sureli_stop = [] önerilir")
    elif ust < 0:
        print("  SONUÇ: RED — süreli stop doğrulandı, kural kalır")
    else:
        print("  SONUÇ: BELİRSİZ — kural kalır")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
