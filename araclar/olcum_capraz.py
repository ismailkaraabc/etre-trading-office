"""ÇAPRAZ TARAMA (28 Kas, kullanıcı: "tüm sisteme tek bir kural uygulamak zorunda değilsin, parçalayabilirsin; bu gözle tüm kurallara
geri bak"). Salt okunur.

Bir kural bir dilimde korur, başka dilimde iyi işlemleri eler. Burada bütün ölçüler İKİŞER İKİŞER çaprazlanır ve her hücrenin
(ör. "kalabalık 8+" × "havuz < 24 sa") sonucu çıkarılır. Sağlam hücre ölçütü (çok hücre denendiği için sıkı):
  n ≥ MIN_N küme · ortalama > 0 · İKİ YARI da > 0 · en iyi 3 küme hariç > 0 · güven aralığının alt ucu > −%1 (spot) / > −%0,2 (kaldıraç)
Spot: gerçek teklifli 'kopya' kolu, token başına ilk sinyal. Kaldıraç: seçili sinyaller, 'ana' kolu (canlı çıkışın ikizi), coin kümeli.

    .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_capraz.py [--gun 21] [--hepsi]
"""
from __future__ import annotations

import itertools
import json
import os
import random
import sqlite3
import statistics as st
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUN = int(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 21
HEPSI = "--hepsi" in sys.argv
c = sqlite3.connect("file:" + os.path.join(KOK, "veri", "etre2.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=60)
c.row_factory = sqlite3.Row
t0 = time.time() - GUN * 86400


def kova(v, sinirlar, etiketler):
    if v is None:
        return None
    for s, e in zip(sinirlar, etiketler):
        if v < s:
            return e
    return etiketler[-1]


def olc(L, kume, ilk):
    if ilk:
        d: dict = {}
        for x in sorted(L, key=lambda x: x["ts"]):
            d.setdefault(x[kume], x)
        L = list(d.values())
    L = sorted(L, key=lambda x: x["ts"])
    v = [x["s"] for x in L]
    if len(v) < 6:
        return None
    h = len(v) // 2
    g: dict = {}
    for x in L:
        g.setdefault(x[kume], []).append(x["s"])
    ks = list(g)
    rnd = random.Random(9)
    bs = sorted(st.fmean([y for k in rnd.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(300))
    ust = set(sorted(ks, key=lambda k: -sum(g[k]))[:3])
    h3 = [y for k in ks if k not in ust for y in g[k]]
    return dict(n=len(v), kn=len(ks), ort=st.fmean(v), h1=st.fmean(v[:h]), h2=st.fmean(v[h:]), h3=st.fmean(h3) if h3 else 0.0, alt=bs[7], ust=bs[292],
                arti=sum(x > 0 for x in v) / len(v), x2=sum(x >= 1 for x in v))


def tara(ad, R, ozellikler, kume, ilk, min_n, alt_esik):
    print(f"\n=== {ad} · {len(R)} sinyal · hücre ölçütü: n ≥ {min_n}, ort > 0, iki yarı > 0, en iyi 3 hariç > 0, GA alt ucu > {alt_esik * 100:g}% ===")
    T = olc(R, kume, ilk)
    print(f"  HEPSİ: n {T['n']} · ort {T['ort'] * 100:+.2f}% (H1 {T['h1'] * 100:+.2f} / H2 {T['h2'] * 100:+.2f}) · en iyi 3 hariç {T['h3'] * 100:+.2f}%")
    H = []
    for a, b in itertools.combinations(ozellikler, 2):
        g: dict = {}
        for x in R:
            if x.get(a) is not None and x.get(b) is not None:
                g.setdefault((x[a], x[b]), []).append(x)
        for (va, vb), L in g.items():
            m = olc(L, kume, ilk)
            if m and m["n"] >= min_n:
                H.append((a, va, b, vb, m))
    tek = []
    for a in ozellikler:
        g = {}
        for x in R:
            if x.get(a) is not None:
                g.setdefault(x[a], []).append(x)
        for va, L in g.items():
            m = olc(L, kume, ilk)
            if m and m["n"] >= min_n:
                tek.append((a, va, "", "", m))
    saglam = lambda m: m["ort"] > 0 and m["h1"] > 0 and m["h2"] > 0 and m["h3"] > 0 and m["alt"] > alt_esik  # noqa: E731
    print(f"  denenen hücre: tek ölçü {len(tek)}, ikili {len(H)}")

    def yaz(a, va, b, vb, m, isr=""):
        print(f"   {isr}{(a + '=' + str(va) + ((' × ' + b + '=' + str(vb)) if b else '')):<58} n {m['n']:>4} · ort {m['ort'] * 100:+6.2f}% (H1 {m['h1'] * 100:+6.2f} / H2 {m['h2'] * 100:+6.2f})"
              f" · en iyi 3 hariç {m['h3'] * 100:+6.2f}% · GA[{m['alt'] * 100:+6.2f}, {m['ust'] * 100:+6.2f}] · artı %{m['arti'] * 100:.0f}" + (f" · 2x+ {m['x2']}" if ilk else ""))
    S = sorted((h for h in tek + H if saglam(h[4])), key=lambda h: -h[4]["h3"])
    print(f"  SAĞLAM HÜCRELER ({len(S)}):")
    for h in S[:25]:
        yaz(*h, isr="★ ")
    if not S:
        print("   (yok)")
    Y = sorted((h for h in tek + H if not saglam(h[4]) and h[4]["ort"] > 0 and h[4]["h3"] > 0), key=lambda h: -h[4]["h3"])
    print(f"  YAKIN (ortalama ve en iyi 3 hariç artı, ama bir yarı eksi ya da güven aralığı geniş) ({len(Y)}):")
    for h in Y[:12]:
        yaz(*h, isr="· ")
    K = sorted(tek + H, key=lambda h: h[4]["ort"])
    print("  EN KÖTÜ HÜCRELER (buralarda süzgeç gerekli):")
    for h in K[:10]:
        yaz(*h, isr="✗ ")
    if HEPSI:
        print("  TEK ÖLÇÜ TABLOSU:")
        for h in sorted(tek, key=lambda h: (h[0], str(h[1]))):
            yaz(*h)
    return S


# ================================================================ SPOT
S = []
for r in c.execute("""SELECT s.ts, s.varlik, s.usd, s.kaynak, s.trader_id, p.id pid, p.durum_json FROM sinyal s JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab'
                      WHERE s.taraf='spot' AND s.yon='buy' AND s.usd>=250 AND s.ts>?""", (t0,)):
    l = c.execute("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='kopya'", (r["pid"],)).fetchone()
    if not l:
        continue
    dj = json.loads(r["durum_json"] or "{}")
    oz = dj.get("oz") or {}
    lik = dj.get("lik") or None
    n10 = c.execute("SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND ts>=? AND ts<? AND trader_id!=?",
                    (r["varlik"], r["ts"] - 600, r["ts"], r["trader_id"])).fetchone()[0]
    S.append(dict(ts=r["ts"], tok=r["varlik"], s=l["sonuc"],
                  alim=kova(r["usd"], (1000, 3000, 10000), ("250–1000$", "1000–3000$", "3000–10000$", "10000$+")),
                  lik=kova(lik, (3e4, 1e5, 1e6), ("<30bin", "30–100bin", "100bin–1M", ">1M")),
                  puan=kova(oz.get("puan"), (45, 60, 75), ("<45", "45–60", "60–75", "75+")),
                  yas=kova(oz.get("yas"), (1, 24, 168), ("<1sa", "1–24sa", "1–7gün", "7gün+")),
                  trend=kova(oz.get("m"), (0.0000001, 0.10, 0.50), ("düşen", "0–%10", "%10–50", ">%50")),
                  mcap=kova(oz.get("mcap"), (1.5e5, 5e5, 2e6, 1e7), ("<150bin", "150–500bin", "500bin–2M", "2–10M", "10M+")),
                  kalabalik=kova(n10, (1, 4, 8), ("0", "1–3", "4–7", "8+")),
                  kaynak=r["kaynak"],
                  oran=kova((r["usd"] / lik) if lik else None, (0.01, 0.03, 0.06), ("<%1", "%1–3", "%3–6", "%6+")),
                  akis5=kova((oz["al5"] / max(1, oz["sat5"])) if oz.get("al5") is not None and oz.get("sat5") is not None else None, (1, 2), ("satış>alış", "1–2kat", "2kat+"))))
SP = tara(f"SPOT · son {GUN} gün · 'kopya' kolu · token başına ilk sinyal · alım ≥ 250 $", S,
          ("alim", "lik", "puan", "yas", "trend", "mcap", "kalabalik", "kaynak", "oran", "akis5"), "tok", True, 25, -0.01)

# ================================================================ KALDIRAÇ
K = []
for r in c.execute("""SELECT s.ts, s.varlik, s.ekstra, s.fiyat_usd, p.id pid, p.kaldirac, p.durum_json FROM sinyal s JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab'
                      WHERE s.taraf='kaldirac' AND s.yon='open' AND s.ts>?""", (t0,)):
    dj = json.loads(r["durum_json"] or "{}")
    if not dj.get("secili"):
        continue
    l = c.execute("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='ana'", (r["pid"],)).fetchone()
    if not l:
        continue
    ek = json.loads(r["ekstra"] or "{}")
    try:
        usd = abs(float(ek.get("sonra") or 0) - float(ek.get("once") or 0)) * float(r["fiyat_usd"] or 0) or None
    except (TypeError, ValueError):
        usd = None
    hesap = ek.get("hesap")
    yon = ek.get("yon")
    rej = dj.get("rejim") or {}
    isr = 1 if yon == "long" else -1
    saat = time.gmtime(r["ts"]).tm_hour
    K.append(dict(ts=r["ts"], coin=r["varlik"], s=l["sonuc"] / max(1.0, float(r["kaldirac"] or 1)),
                  islem=kova(usd, (250, 1000, 10000), ("<250$", "250–1000$", "1000–10000$", "10000$+")),
                  hesap=kova(hesap, (1e4, 1e5), ("<10bin", "10–100bin", "100bin+")),
                  inanc=kova((usd / float(hesap)) if usd and hesap else None, (0.1, 0.5, 1.5), ("<0,1", "0,1–0,5", "0,5–1,5", "1,5+")),
                  yon=yon, tlev=kova(ek.get("kaldirac"), (3, 6), ("1–2x", "3–5x", "6x+")),
                  fonlama=kova((rej["fnd"] * isr) if rej.get("fnd") is not None else None, (0, 0.0005), ("lehe", "aleyhe küçük", "aleyhe büyük")),
                  btc4=kova((rej["btc4"] * isr) if rej.get("btc4") is not None else None, (-0.01, 0.01), ("aleyhe", "yatay", "lehe")),
                  saat=kova(saat, (6, 12, 18), ("00–06 UTC", "06–12", "12–18", "18–24"))))
KP = tara(f"KALDIRAÇ · son {GUN} gün · seçili sinyaller · 'ana' kolu, kaldıraçsız · coin kümeli", K,
          ("islem", "hesap", "inanc", "yon", "tlev", "fonlama", "btc4", "saat"), "coin", False, 25, -0.002)
