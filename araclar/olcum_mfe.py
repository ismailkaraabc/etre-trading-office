"""MFE teşhisi (15 Kas 2026, salt okunur; Gemini önerisi 3.1): girdiğimiz işlemler hiç anlamlı kâr bölgesine uğruyor mu?

ÖN YAZILI ÖLÇÜT (çalıştırmadan önce):
  - Birincil metrik: kural büyüklüğündeki (alım ≥3000 $, likidite ≥30k) gölgelerin 'kopya' kolunda (gerçek Jupiter teklifiyle giriş)
    görülen en yüksek katsayının (durum_json.kollar.kopya.z) MEDYANI.
  - Medyan z < 1,05 (+%5)  -> girdiğimiz işlemler kâr bölgesine uğramıyor; hiçbir çıkış kuralı masayı kurtaramaz (fikir çürür).
  - Medyan z ≥ 1,10 ve 1,5x'e ulaşan pay küçükse -> çıkış merdiveni girdiğimiz işlemlere göre fazla yukarıda; kâr alma kollarının
    eşli farkına bakılır (B). Bir kol ancak eşli fark GA altı > 0 ve iki yarıda artıysa aday sayılır.
UYARILAR:
  - z pozisyon İÇİ zirvedir: kolun çıkışıyla (trader satışı, stop, süre) kesilir ve fiyat yoklamasında okunan fiyattır (satılabilir
    teklif değil, yoklama aralığı tepeyi kaçırabilir). Üst sınırdır ama aynı zamanda kesiktir.
  - Sabit ufuklu MFE mum verisiyle yapılmadı: 14 Kas öncesinde ileri fiyat yalnız gölge açıkken kaydediliyordu (hayatta kalma yanlı).
C) Bant sorusu: kural büyüklüğündeki gölgelerin kaçında 'kopya' kolu var, olmayanlarda neden (durum_json.kn).
Kullanım: python araclar/olcum_mfe.py
"""
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
TP_KOLLAR = ("erken35", "tp_erken", "tp_zirve", "zirve30", "zirve50", "sure_yok", "tp_genis")


def ga(deg, tok):
    k = defaultdict(list)
    for x, t in zip(deg, tok):
        k[t].append(x)
    ad = list(k)
    if len(ad) < 5:
        return None
    r = random.Random(9)
    o = []
    for _ in range(1000):
        xs = []
        for _ in ad:
            xs += k[ad[r.randrange(len(ad))]]
        o.append(sum(xs) / len(xs))
    o.sort()
    return o[25], o[975]


def satir(ad, deg, tok, ts, orta):
    if not deg:
        print(f"  {ad:30s} n   0")
        return
    n = len(deg)
    g = ga(deg, tok)
    x1 = [x for x, t in zip(deg, ts) if t < orta]
    x2 = [x for x, t in zip(deg, ts) if t >= orta]
    h3 = sorted(deg)[:-3] if n > 6 else None
    print(f"  {ad:30s} n{n:5d} ort {sum(deg) / n * 100:+6.2f}" + (f" GA [{g[0] * 100:+5.1f},{g[1] * 100:+5.1f}]" if g else " GA [ yok ]")
          + f" med {st.median(deg) * 100:+6.1f} | yarı {(sum(x1) / len(x1) * 100 if x1 else float('nan')):+5.1f}/"
          f"{(sum(x2) / len(x2) * 100 if x2 else float('nan')):+5.1f}" + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else ""))


def mfe(baslik, G):
    G = [g for g in G if "kz" in g]
    if not G:
        print(f"\n== {baslik}: veri yok")
        return
    z = [g["kz"] for g in G]
    s = [g["kopya"] for g in G]
    print(f"\n== {baslik} · n{len(G)} gölge, {len({g['tok'] for g in G})} token")
    q = sorted(z)
    print(f"  kopya kolu zirvesi (MFE) medyan x{st.median(z):.3f} · p25 x{q[len(q) // 4]:.3f} · p75 x{q[3 * len(q) // 4]:.3f}"
          f" · p90 x{q[9 * len(q) // 10]:.3f} · kopya sonucu ort {sum(s) / len(s) * 100:+.1f}% med {st.median(s) * 100:+.1f}%")
    for esik in (1.0001, 1.05, 1.10, 1.20, 1.30, 1.50, 2.0):
        ul = [g for g in G if g["kz"] >= esik]
        if not ul:
            print(f"  x{esik:.2f}'e ulaşan   0")
            continue
        ss = [g["kopya"] for g in ul]
        print(f"  x{esik:.2f}'e ulaşan {len(ul):5d} (%{len(ul) / len(G) * 100:4.1f}) · bunların kopya sonucu ort {sum(ss) / len(ss) * 100:+6.1f}%"
              f" med {st.median(ss) * 100:+6.1f}% · kârla kapanan %{sum(x > 0 for x in ss) / len(ss) * 100:3.0f}")
    hic = [g for g in G if g["kz"] < 1.0001]
    print(f"  hiç artıya geçmeyen {len(hic)} (%{len(hic) / len(G) * 100:.1f})")
    nd = Counter(g["kn_cikis"] for g in G)
    print("  kopya kolu çıkış nedeni:", dict(nd.most_common(8)))


def eslik(baslik, G):
    G = [g for g in G if "ana" in g]
    if not G:
        return
    T = sorted(g["t"] for g in G)
    orta = T[len(T) // 2]
    print(f"\n== {baslik}: kâr alma / süre kollarının EŞLİ FARKI (kol − ana, puan; okunan fiyatla giriş, giriş fiyatından bağımsız)")
    for k in TP_KOLLAR:
        E = [g for g in G if k in g]
        satir(f"{k} − ana", [g[k] - g["ana"] for g in E], [g["tok"] for g in E], [g["t"] for g in E], orta)


def main():
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    kollar = ("ana", "kopya") + TP_KOLLAR
    yer = ",".join("?" * len(kollar))
    P = defaultdict(dict)
    for r in c.execute(f"SELECT l.pozisyon_id pid, l.kol, l.sonuc, l.acilis_ts t FROM lab_sonuc l WHERE l.taraf='spot'"
                       f" AND l.kol IN ({yer}) AND l.kaynak='v2' AND l.acilis_ts>=strftime('%s','2026-10-29')", kollar):
        P[r["pid"]][r["kol"]] = max(-1.0, min(10.0, r["sonuc"]))
        P[r["pid"]]["t"] = r["t"]
    ids = list(P)
    meta = {}
    for i in range(0, len(ids), 900):
        parca = ids[i:i + 900]
        for r in c.execute(f"SELECT p.id, p.varlik, p.durum_json, s.usd FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                           f" WHERE p.id IN ({','.join('?' * len(parca))})", parca):
            meta[r["id"]] = r
    G = []
    for pid, v in P.items():
        r = meta.get(pid)
        if not r or (r["usd"] or 0) < 3000:
            continue
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            continue
        if float(d.get("lik") or 0) < 30000:
            continue
        oz = d.get("oz") or {}
        v.update(tok=r["varlik"], puan=oz.get("puan"), m=oz.get("d24") if oz.get("m") is None else oz.get("m"),
                 kn=d.get("kn"), bant=d.get("bant"))
        kk = (d.get("kollar") or {}).get("kopya")
        if kk and "kopya" in v:
            v["kz"] = float(kk.get("z") or 1.0)
            v["kn_cikis"] = kk.get("n")
        G.append(v)
    print(f"kural büyüklüğü gölge {len(G)} · {time.strftime('%m-%d', time.localtime(min(g['t'] for g in G)))} – "
          f"{time.strftime('%m-%d', time.localtime(max(g['t'] for g in G)))}")
    masa = [g for g in G if (g["puan"] is None or g["puan"] >= 45)]
    mfe("A) MFE, kural büyüklüğü (bütün trader'lar)", G)
    mfe("A2) MFE, puan ≥45 ya da puansız (masanın puan süzgeci)", masa)
    eslik("B) bütün trader'lar", G)
    eslik("B2) puan ≥45 ya da puansız", masa)

    print("\n== C) Kopya kolu olan / olmayan (kural büyüklüğü)")
    var = [g for g in G if "kopya" in g]
    yok = [g for g in G if "kopya" not in g]
    print(f"  ana kolu {sum('ana' in g for g in G)} · kopya kolu {len(var)} · kopya yok {len(yok)}")
    print("  kopya yokken neden (kn):", dict(Counter(str(g["kn"]) for g in yok).most_common(10)))
    print("  kopya varken kn:", dict(Counter(str(g["kn"]) for g in var).most_common(6)))
    a_var = [g["ana"] for g in var if "ana" in g]
    a_yok = [g["ana"] for g in yok if "ana" in g]
    if a_var and a_yok:
        print(f"  'ana' kolu sonucu (okunan fiyat): kopyası olanlar ort {sum(a_var) / len(a_var) * 100:+.1f}% med {st.median(a_var) * 100:+.1f}% ·"
              f" kopyası OLMAYANLAR ort {sum(a_yok) / len(a_yok) * 100:+.1f}% med {st.median(a_yok) * 100:+.1f}%")
    T = sorted(g["t"] for g in G)
    orta = T[len(T) // 2]
    print("  'ana' kolu (okunan fiyat), nedene göre:")
    for ad, S in (("kopyası olanlar", [g for g in var if "ana" in g]),
                  ("kopya yok: bant_ust", [g for g in yok if "ana" in g and g["kn"] == "bant_ust"]),
                  ("kopya yok: diğer", [g for g in yok if "ana" in g and g["kn"] != "bant_ust"])):
        satir(ad, [g["ana"] for g in S], [g["tok"] for g in S], [g["t"] for g in S], orta)
    bu = [g for g in yok if "ana" in g and g["kn"] == "bant_ust"]
    satir("bant_ust, −3 puan (en az bant farkı)", [g["ana"] - 0.03 for g in bu], [g["tok"] for g in bu], [g["t"] for g in bu], orta)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
