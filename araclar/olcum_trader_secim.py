"""Trader seçimi ölçümü (14 Kas 2026, salt okunur): "kötü trader'ların alımını kopyalamasak kâr eder miyiz?"

İleri yürüyüş: kural büyüklüğündeki her lab gölgesi (alım ≥3000 $, likidite ≥30k $, gerçek teklifli 'kopya' kolu) için trader'ın
O ANDAN ÖNCE kapanmış gölgelerine bakılır (son GUN gün, 'ana' kolu, bütün alım büyüklükleri); gelecekten bilgi yok.
Geçmişe göre gruplar -> bu gölgenin kopya sonucu. Ayrıca yürürlükteki puan ≥45 süzgecinin üstüne ne kattığı.
Her satır: n, ortalama ± %95 (token kümeli bootstrap), medyan, kazanma, iki zaman yarısı, en iyi 3 hariç, trader sayısı.
Kullanım: python araclar/olcum_trader_secim.py [--gun 14]
"""
import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
MIN_USD, MIN_LIK = 3000.0, 30000.0


def ga(E, tekrar=1000):
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(11)
    ort = []
    for _ in range(tekrar):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        ort.append(sum(xs) / len(xs))
    ort.sort()
    return ort[int(0.025 * tekrar)], ort[int(0.975 * tekrar)]


def satir(ad, E, orta):
    if not E:
        print(f"  {ad:46s} n   0")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    g = ga(E)
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:46s} n{n:4d} ort {sum(xs) / n * 100:+6.2f}%"
          + (f" GA [{g[0] * 100:+6.1f},{g[1] * 100:+6.1f}]" if g else " GA [     yok     ]")
          + f" med {st.median(xs) * 100:+6.1f}% w%{sum(x > 0 for x in xs) / n * 100:3.0f}"
          + f" | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+6.1f}/{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+6.1f}"
          + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else "")
          + f" | tr {len({e['tr'] for e in E})}")


def main():
    gun = float(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 14.0
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    # trader geçmişi: 'ana' kolu, temiz sonuçlar (etiketli ':gec' kollar hariç), çıkış zamanına göre
    gec = defaultdict(list)
    for r in c.execute("SELECT trader_id, cikis_ts, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='ana' AND kaynak='v2'"
                       " AND cikis_ts IS NOT NULL ORDER BY cikis_ts"):
        gec[r["trader_id"]].append((r["cikis_ts"], max(-1.0, min(3.0, r["sonuc"]))))
    zaman = {k: [x[0] for x in v] for k, v in gec.items()}
    E = []
    for r in c.execute(
            "SELECT l.sonuc, l.acilis_ts t, p.trader_id tr, p.varlik, p.durum_json, s.usd FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
            " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol='kopya' AND l.acilis_ts>=strftime('%s','2026-10-29')"):
        if (r["usd"] or 0) < MIN_USD:
            continue
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            d = {}
        if float(d.get("lik") or 0) < MIN_LIK:
            continue
        zs = zaman.get(r["tr"], [])
        i1 = bisect.bisect_left(zs, r["t"])                       # yalnız bu gölge AÇILMADAN önce kapanmış olanlar
        i0 = bisect.bisect_left(zs, r["t"] - gun * 86400)
        h = [x[1] for x in gec[r["tr"]][i0:i1]] if zs else []
        E.append(dict(r=max(-1.0, min(10.0, r["sonuc"])), t=r["t"], tr=r["tr"], tok=r["varlik"], puan=(d.get("oz") or {}).get("puan"),
                      gn=len(h), gm=(sum(h) / len(h)) if h else None, gw=(sum(x > 0 for x in h) / len(h)) if h else None,
                      gmed=st.median(h) if h else None))
    if not E:
        print("veri yok")
        return 0
    T = sorted(e["t"] for e in E)
    orta = T[len(T) // 2]
    print(f"kural gölgesi (gerçek teklif) {len(E)} · trader {len({e['tr'] for e in E})} · token {len({e['tok'] for e in E})} · "
          f"{time.strftime('%m-%d', time.localtime(T[0]))} – {time.strftime('%m-%d', time.localtime(T[-1]))} · geçmiş penceresi {gun:g} gün")
    satir("tümü", E, orta)
    print(" - trader'ın önceki gölge sayısı")
    for lo, hi in ((0, 3), (3, 10), (10, 30), (30, 10 ** 9)):
        satir(f"geçmiş n {lo}–{hi if hi < 10 ** 8 else '+'}", [e for e in E if lo <= e["gn"] < hi], orta)
    B = [e for e in E if e["gn"] >= 5]
    print(" - geçmiş ORTALAMA sonucu (önceki ≥5 gölge)")
    for lo, hi in ((-9, -0.15), (-0.15, -0.08), (-0.08, -0.03), (-0.03, 0.03), (0.03, 9)):
        satir(f"geçmiş ort {lo * 100:+.0f}..{hi * 100:+.0f}%", [e for e in B if lo <= e["gm"] < hi], orta)
    print(" - geçmiş KAZANMA oranı (önceki ≥5 gölge)")
    for lo, hi in ((0, 0.15), (0.15, 0.25), (0.25, 0.35), (0.35, 0.5), (0.5, 1.01)):
        satir(f"geçmiş kazanma %{lo * 100:.0f}–{hi * 100:.0f}", [e for e in B if lo <= e["gw"] < hi], orta)
    print(" - 'hep zarar eden' tanımları (önceki ≥5 gölge) ve elenince kalan")
    for ad, kotu in (("ort < −%10", lambda e: e["gm"] < -0.10), ("kazanma < %20", lambda e: e["gw"] < 0.20),
                     ("ort < −%10 VE kazanma < %25", lambda e: e["gm"] < -0.10 and e["gw"] < 0.25),
                     ("medyan < −%15", lambda e: e["gmed"] < -0.15)):
        el = [e for e in B if kotu(e)]
        satir(f"ELENEN: {ad}", el, orta)
        satir("  kalan (geçmişi az olanlar dahil)", [e for e in E if e not in el], orta)
    print(" - yürürlükteki puan süzgecinin üstüne (puan ≥ 45 ya da puansız = bugün masanın girdiği küme)")
    M = [e for e in E if e["puan"] is None or e["puan"] >= 45]
    satir("masa kümesi", M, orta)
    MB = [e for e in M if e["gn"] >= 5]
    for ad, kotu in (("ort < −%10", lambda e: e["gm"] < -0.10), ("kazanma < %20", lambda e: e["gw"] < 0.20)):
        el = [e for e in MB if kotu(e)]
        satir(f"  masa kümesinde ELENEN: {ad}", el, orta)
        satir("  masa kümesinde kalan", [e for e in M if e not in el], orta)
    satir("puan < 45 (zaten eleniyor)", [e for e in E if e["puan"] is not None and e["puan"] < 45], orta)
    print(" - geçmişi İYİ olanlar (önceki ≥5 gölge)")
    satir("geçmiş ort > 0", [e for e in B if e["gm"] > 0], orta)
    satir("geçmiş ort > 0 VE kazanma ≥ %35", [e for e in B if e["gm"] > 0 and e["gw"] >= 0.35], orta)
    satir("puan ≥ 60", [e for e in E if e["puan"] is not None and e["puan"] >= 60], orta)
    satir("puan ≥ 75", [e for e in E if e["puan"] is not None and e["puan"] >= 75], orta)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
