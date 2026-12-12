"""2 Ara (GitHub incelemesi: jesse kural anlamlılık testi, freqtrade korumaları, passivbot/jesse Monte Carlo): istatistik disiplini.

1) TRADER ANLAMLILIĞI (çoklu test düzeltmeli): gölge sonuçlarında trader başına ortalama > 0 mı? Durağan blok bootstrap
   (zaman sırasıyla, sıfıra merkezlenmiş) ile tek yönlü p-değeri; Benjamini-Hochberg ile yanlış keşif oranı (q) düzeltmesi.
   "Kaç trader gerçekten artı?" sorusunun şansla ayrılmış cevabı. Kaldıraçta BTC'nin aynı süredeki hareketi çıkarılmaz
   (lab_sonuc'ta yok); sonuçlar ham fiyat getirisidir.
2) KORUMA ÖLÇÜMÜ (freqtrade LowProfitPairs / StoplossGuard): trader'ın son N kapanmış gölgesinin toplamı < 0 iken açılan
   gölgeler (kilitlenseydi atlanacak olanlar) ile diğerleri — ortalama, iki yarı, en iyi 3 hariç.
3) MONTE CARLO ZARAR BÜTÇESİ: bir kümenin gölge sonuçları karıştırılarak N işlemlik dönemde %95 en kötü birikimli düşüş
   (cep bütçesini elle değil dağılımdan seçmek için).

Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_istatistik.py [--gun 21] [--taraf kaldirac|spot]
Yalnız okur (DB mode=ro)."""
from __future__ import annotations

import argparse
import random
import sqlite3
import statistics as st
import time
from collections import defaultdict
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "veri" / "etre2.db"
KOL = {"kaldirac": "ana", "spot": "kopyab"}


def bootstrap_p(x: list[float], n: int = 2000, blok: float = 5.0, tohum: int = 1) -> float:
    """Durağan blok bootstrap (Politis-Romano), sıfıra merkezlenmiş: P(ortalama* ≥ gözlenen | gerçek ortalama 0)."""
    if len(x) < 5:
        return 1.0
    r = random.Random(tohum)
    m = st.mean(x)
    y = [v - m for v in x]
    L = len(y)
    p = 1.0 / blok
    say = 0
    for _ in range(n):
        top, i = 0.0, r.randrange(L)
        for _k in range(L):
            top += y[i]
            i = r.randrange(L) if r.random() < p else (i + 1) % L
        if top / L >= m:
            say += 1
    return (say + 1) / (n + 1)


def bh(pler: list[float]) -> list[float]:
    """Benjamini-Hochberg q-değerleri (aynı sırada)."""
    m = len(pler)
    sira = sorted(range(m), key=lambda i: pler[i])
    q = [0.0] * m
    en = 1.0
    for k in range(m - 1, -1, -1):
        i = sira[k]
        en = min(en, pler[i] * m / (k + 1))
        q[i] = en
    return q


def dusus_mc(x: list[float], n_islem: int, n: int = 5000, tohum: int = 2) -> tuple[float, float]:
    """x'ten (yerine koyarak) n_islem çekilen dönemlerde birikimli en büyük düşüşün medyanı ve %95'liği (aynı birimde)."""
    r = random.Random(tohum)
    d = []
    for _ in range(n):
        e = tep = 0.0
        en = 0.0
        for _k in range(n_islem):
            e += r.choice(x)
            tep = max(tep, e)
            en = min(en, e - tep)
        d.append(en)
    d.sort()
    return d[n // 2], d[int(0.05 * n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=21)
    ap.add_argument("--taraf", default="kaldirac", choices=("kaldirac", "spot"))
    ap.add_argument("--min_n", type=int, default=12)
    ap.add_argument("--kilit_n", type=int, default=3)
    a = ap.parse_args()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    t0 = time.time() - a.gun * 86400
    kol = KOL[a.taraf]
    if a.taraf == "kaldirac":
        rows = c.execute("SELECT l.trader_id, l.sonuc / COALESCE(p.kaldirac, 1) s, l.acilis_ts, l.cikis_ts, p.varlik v FROM lab_sonuc l"
                         " JOIN pozisyon p ON p.id = l.pozisyon_id WHERE l.taraf='kaldirac' AND l.kol=? AND l.acilis_ts>=?"
                         " AND p.durum_json LIKE '%\"secili\": 1%' ORDER BY l.acilis_ts", (kol, t0)).fetchall()
    else:
        rows = c.execute("SELECT l.trader_id, l.sonuc s, l.acilis_ts, l.cikis_ts, p.varlik v FROM lab_sonuc l JOIN pozisyon p"
                         " ON p.id = l.pozisyon_id WHERE l.taraf='spot' AND l.kol=? AND l.acilis_ts>=? ORDER BY l.acilis_ts",
                         (kol, t0)).fetchall()
    print(f"{a.taraf} · kol '{kol}' · son {a.gun:g} gün · {len(rows)} gölge")
    if not rows:
        return

    # 1) trader anlamlılığı
    g = defaultdict(list)
    for r in rows:
        g[r["trader_id"]].append(float(r["s"]))
    adaylar = [(tid, x) for tid, x in g.items() if len(x) >= a.min_n]
    ps = [bootstrap_p(x) for _, x in adaylar]
    qs = bh(ps)
    ham = sum(1 for p in ps if p < 0.05)
    duz = sum(1 for q in qs if q < 0.10)
    print(f"\n1) Trader anlamlılığı (n ≥ {a.min_n}): {len(adaylar)} trader · ham p<0,05: {ham} "
          f"(şansla beklenen ~{0.05 * len(adaylar):.1f}) · BH q<0,10: {duz}")
    for (tid, x), p, q in sorted(zip(adaylar, ps, qs), key=lambda z: z[1])[:8]:
        print(f"   trader {tid:>6} n{len(x):4} ort {st.mean(x):+.2%} p={p:.3f} q={q:.3f}")

    # 2) koruma: son N kapanmış gölge toplamı < 0 iken açılanlar
    kap = defaultdict(list)            # trader -> [(cikis_ts, s)]
    kilitli, serbest = [], []
    for r in rows:
        onceki = sorted((ct, s) for ct, s in kap[r["trader_id"]] if ct and ct <= r["acilis_ts"])[-a.kilit_n:]
        hedef = kilitli if len(onceki) == a.kilit_n and sum(s for _, s in onceki) < 0 else serbest
        hedef.append((r["acilis_ts"], float(r["s"]), r["v"]))
        kap[r["trader_id"]].append((r["cikis_ts"], float(r["s"])))

    def ozet(L):
        if len(L) < 6:
            return f"n{len(L)}"
        s = [x[1] for x in L]
        h = len(s) // 2
        return (f"n{len(s)} / {len({x[2] for x in L})} varlık · ort {st.mean(s):+.2%} · yarılar {st.mean(s[:h]):+.2%} / "
                f"{st.mean(s[h:]):+.2%} · en iyi 3 hariç {st.mean(sorted(s)[:-3]):+.2%}")
    print(f"\n2) Trader kilidi (son {a.kilit_n} kapanmış gölge toplamı < 0 iken):")
    print(f"   kilitlenecekler: {ozet(kilitli)}")
    print(f"   diğerleri      : {ozet(serbest)}")

    # 3) Monte Carlo düşüş (30 işlemlik dönem, tüm küme)
    x = [float(r["s"]) for r in rows]
    for n_islem in (30, 60):
        med, p95 = dusus_mc(x, n_islem)
        print(f"\n3) Monte Carlo: {n_islem} işlemde birikimli düşüş (işlem başı getiri toplamı, birim = 1 işlem boyu): "
              f"medyan {med:+.2f} · %95 en kötü {p95:+.2f}")


if __name__ == "__main__":
    main()
