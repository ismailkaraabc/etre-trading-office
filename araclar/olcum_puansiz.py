"""Puansız trader ölçümü (15 Kas 2026, salt okunur): spot kuralı "puanı 45'in altındaki trader kopyalanmaz" der ama puanı HENÜZ OLMAYAN
(yeni eklenen) trader geçer. Bu boşluk kâr mı zarar mı getiriyor?

A) Lab, kural büyüklüğü (alım ≥3000 $, likidite ≥30k $), gerçek teklif kolu ('kopya') ve okunan fiyat kolu ('ana'):
   sinyal ANINDAKİ puana göre: puansız / puan <45 / puan ≥45. Puansızlar ayrıca trader'ın sinyal anındaki yaşına göre
   (listeye ekleneli <60 sn = ilk kez görülen cüzdan; daha eski = izleniyor ama puanı hesaplanmamış) ve trend süzgecine göre bölünür.
B) Ana masa (ana + ana_arsiv): trader'ı işlemden <60 sn önce eklenmiş işlemler / diğerleri.
Not: "sonradan aldığı puan" gelecekten bilgidir, yalnız bilgi için gösterilir (karar ölçütü olamaz).
Kullanım: python araclar/olcum_puansiz.py
"""
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
MIN_USD, MIN_LIK, ESIK, YENI_SN = 3000.0, 30000.0, 45.0, 60.0


def ga(E):
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(11)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def satir(ad, E):
    if not E:
        print(f"  {ad:44s} n   0")
        return
    xs = [e["r"] for e in E]
    n = len(xs)
    T = sorted(e["t"] for e in E)
    orta = T[n // 2]
    x1 = [e["r"] for e in E if e["t"] < orta]
    x2 = [e["r"] for e in E if e["t"] >= orta]
    g = ga(E)
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:44s} n{n:4d} ort {sum(xs) / n * 100:+6.2f}%" + (f" GA [{g[0] * 100:+6.1f},{g[1] * 100:+6.1f}]" if g else " GA [     yok     ]")
          + f" med {st.median(xs) * 100:+6.1f}% w%{sum(x > 0 for x in xs) / n * 100:3.0f}"
          + f" | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+6.1f}/{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+6.1f}"
          + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else "") + f" | token {len({e['tok'] for e in E})} tr {len({e['tr'] for e in E})}")


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    tr = {r["id"]: r for r in c.execute("SELECT id, eklenme_ts, puan, kaynak FROM trader WHERE taraf='spot'")}
    for kol, ad in (("kopya", "GERÇEK TEKLİF kolu"), ("ana", "OKUNAN FİYAT kolu")):
        E = []
        for r in c.execute("SELECT l.sonuc, l.acilis_ts t, p.trader_id tid, p.varlik, p.durum_json, s.usd FROM lab_sonuc l JOIN pozisyon p"
                           " ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol=? AND l.kaynak='v2'"
                           " AND l.acilis_ts>=strftime('%s','2026-11-04')", (kol,)):       # puansız kaydı 4 Kas'tan beri var
            if (r["usd"] or 0) < MIN_USD:
                continue
            try:
                d = json.loads(r["durum_json"] or "{}")
            except ValueError:
                continue
            oz = d.get("oz")
            if oz is None or float(d.get("lik") or 0) < MIN_LIK or d.get("kontrol"):
                continue
            t = tr.get(r["tid"])
            yas = r["t"] - t["eklenme_ts"] if t and t["eklenme_ts"] else None
            E.append(dict(r=max(-1.0, min(10.0, r["sonuc"])), t=r["t"], tok=r["varlik"], tr=r["tid"], puan=oz.get("puan"), m=oz.get("m"),
                          yas=yas, sonra=t["puan"] if t else None))
        if not E:
            continue
        print(f"\n== A) LAB {ad}, kural büyüklüğü · n{len(E)} · {time.strftime('%m-%d', time.localtime(min(e['t'] for e in E)))} – "
              f"{time.strftime('%m-%d', time.localtime(max(e['t'] for e in E)))}")
        P0 = [e for e in E if e["puan"] is None]
        satir(f"puan ≥{ESIK:g} (kural: girilir)", [e for e in E if e["puan"] is not None and e["puan"] >= ESIK])
        satir(f"puan <{ESIK:g} (kural: elenir)", [e for e in E if e["puan"] is not None and e["puan"] < ESIK])
        satir("PUANSIZ (kural: girilir)", P0)
        satir("  puansız · ilk kez görülen (<60 sn)", [e for e in P0 if e["yas"] is not None and e["yas"] < YENI_SN])
        satir("  puansız · listede eski (≥60 sn)", [e for e in P0 if e["yas"] is None or e["yas"] >= YENI_SN])
        satir("  puansız · trend artı ya da bilinmiyor", [e for e in P0 if e["m"] is None or e["m"] > 0])
        satir("  puansız · trend eksi (zaten elenir)", [e for e in P0 if e["m"] is not None and e["m"] <= 0])
        print(" - yalnız bilgi (gelecekten): puansızın SONRADAN aldığı puana göre")
        satir(f"  sonradan ≥{ESIK:g}", [e for e in P0 if e["sonra"] is not None and e["sonra"] >= ESIK])
        satir(f"  sonradan <{ESIK:g}", [e for e in P0 if e["sonra"] is not None and e["sonra"] < ESIK])
        satir("  hâlâ puansız", [e for e in P0 if e["sonra"] is None])
        print(" - masanın girdiği küme (trend artı ya da bilinmiyor): puansızlar dahil / hariç")
        M = [e for e in E if (e["puan"] is None or e["puan"] >= ESIK) and (e["m"] is None or e["m"] > 0)]
        satir("  bugünkü kural (puansız dahil)", M)
        satir("  puansız hariç", [e for e in M if e["puan"] is not None])

    print("\n== B) ANA MASA (ana + ana_arsiv, 10 Kas+ süzgeç dönemi, ≥3000 $ kopya işlemleri)")
    B = []
    for r in c.execute("SELECT p.sonuc_pct, p.acilis_ts t, p.varlik, p.trader_id tid, p.durum_json FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                       " WHERE p.taraf='spot' AND p.defter IN ('ana','ana_arsiv') AND p.durum='kapali' AND p.gercek=0 AND COALESCE(p.trader_id,0)!=0"
                       " AND COALESCE(p.cikis_neden,'') NOT IN ('elle','sifirlama') AND p.sonuc_pct IS NOT NULL"
                       " AND p.acilis_ts>=strftime('%s','2026-11-10') AND COALESCE(s.usd,0)>=?", (MIN_USD,)):
        t = tr.get(r["tid"])
        yas = r["t"] - t["eklenme_ts"] if t and t["eklenme_ts"] else None
        try:
            oz = (json.loads(r["durum_json"] or "{}").get("oz")) or {}
        except ValueError:
            oz = {}
        B.append(dict(r=max(-1.0, min(10.0, r["sonuc_pct"])), t=r["t"], tok=r["varlik"], tr=r["tid"], yas=yas, puan=oz.get("puan")))
    satir("ilk kez görülen trader (<60 sn)", [e for e in B if e["yas"] is not None and e["yas"] < YENI_SN])
    satir("diğer", [e for e in B if e["yas"] is None or e["yas"] >= YENI_SN])
    print("\nnot: aralıklar token kümeli; 'ilk kez görülen' = trader listeye sinyalden en çok 60 sn önce eklendi (FOMO akışından).")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
