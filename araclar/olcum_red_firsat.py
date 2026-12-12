"""Kendi kurallarımız bize ne kaybettiriyor? (28 Kas, kullanıcı: "kurallara kendin yazıp kendin güveniyorsun, çık şu kalıplardan")

Tek tek ayar ölçmek yerine TOPLU bakış; hepsi gölge (lab) kayıtlarından, salt okunur:
  1. RET NEDENLERİ: her 'atlandi' nedeni için, reddedilen sinyallerin gölge sonucu (spot: 'kopya' kolu; kaldıraç: 'canli' kolu,
     kaldıraçsız). Açılanlar ('acildi') karşılaştırma satırı. Bir neden reddettiklerinde açılanlardan İYİ sonuç veriyorsa o kural
     bize para kaybettiriyor demektir.
  2. ÇIKIŞ KOLLARI: aynı sinyaller üstünde bütün çıkış kurallarının sonucu yan yana.
Her satır: n, farklı token/coin, ortalama (iki yarı), en iyi 3 token/coin hariç ortalama, güven aralığı (token/coin kümeli).

    .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_red_firsat.py [--gun 14]
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import statistics as st
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUN = int(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 14
c = sqlite3.connect("file:" + os.path.join(KOK, "veri", "etre2.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=60)
c.row_factory = sqlite3.Row
t0 = time.time() - GUN * 86400


def satir(ad: str, L: list[tuple], min_n: int = 15) -> None:
    """L: [(sonuc, ts, küme)]"""
    if len(L) < min_n:
        return
    L = sorted(L, key=lambda x: x[1])
    v = [x[0] for x in L]
    h1, h2 = v[:len(v) // 2], v[len(v) // 2:]
    g: dict = {}
    for x in L:
        g.setdefault(x[2], []).append(x[0])
    ks = list(g)
    rnd = random.Random(5)
    bs = sorted(st.fmean([y for k in rnd.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(500))
    ust = set(sorted(ks, key=lambda k: -sum(g[k]))[:3])
    h3 = [y for k in ks if k not in ust for y in g[k]]
    print(f"  {ad:<26} n {len(v):>5} · küme {len(ks):>4} · ort {st.fmean(v) * 100:+7.2f}% (H1 {st.fmean(h1) * 100:+6.2f} / H2 {st.fmean(h2) * 100:+6.2f})"
          f" · en iyi 3 hariç {st.fmean(h3) * 100 if h3 else 0:+7.2f}% · GA[{bs[12] * 100:+6.2f}, {bs[487] * 100:+6.2f}] · artı %{sum(x > 0 for x in v) / len(v) * 100:.0f}")


# ---------------------------------------------------------------- SPOT
print(f"=== SPOT · son {GUN} gün · gölge 'kopya' kolu (trader'la gir, trader'la çık) · alım ≥ 100 $")
R: dict = {}
KOL: dict = {}
for r in c.execute("""SELECT s.karar, s.karar_neden, s.usd, p.id, p.acilis_ts, p.varlik FROM sinyal s JOIN pozisyon p ON p.sinyal_id = s.id AND p.defter = 'lab'
                      WHERE s.taraf = 'spot' AND s.yon = 'buy' AND s.ts > ? AND s.usd >= 100 AND s.karar IS NOT NULL""", (t0,)):
    for l in c.execute("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id = ?", (r["id"],)):
        if l["kol"] == "kopya":
            R.setdefault(r["karar_neden"] if r["karar"] == "atlandi" else "AÇILDI", []).append((l["sonuc"], r["acilis_ts"], r["varlik"]))
        if r["karar"] == "acildi" or r["karar_neden"] in ("kucuk_alim", "genc_havuz", "dusuk_likidite", "dusen_trend"):
            KOL.setdefault(("açılan" if r["karar"] == "acildi" else "büyük alım kuralının elediği", l["kol"]), []).append((l["sonuc"], r["acilis_ts"], r["varlik"]))
for ad in sorted(R, key=lambda k: -len(R[k])):
    satir(ad, R[ad])
print("  -- çıkış kolları (aynı sinyaller)")
for (kume, kol) in sorted(KOL, key=lambda k: (k[0], -st.fmean(x[0] for x in KOL[k]))):
    satir(f"{kume[:8]}·{kol}", KOL[(kume, kol)], 20)

# ---------------------------------------------------------------- KALDIRAÇ
print(f"\n=== KALDIRAÇ · son {GUN} gün · SEÇİLİ trader sinyalleri · gölge 'ana' kolu (canlının ikizi, 1 Ara), kaldıraçsız fiyat getirisi")
R, KOL = {}, {}
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from etre2.kaldirac.cep import _ikiz_bozuk  # noqa: E402
IKIZ_ATLANAN = 0
for r in c.execute("""SELECT s.karar, s.karar_neden, s.ekstra, p.id, p.acilis_ts, p.varlik, p.kaldirac, p.durum_json FROM sinyal s JOIN pozisyon p ON p.sinyal_id = s.id AND p.defter = 'lab'
                      WHERE s.taraf = 'kaldirac' AND s.yon = 'open' AND s.ts > ?""", (t0,)):
    try:
        dj = json.loads(r["durum_json"] or "{}")
    except ValueError:
        continue
    if not dj.get("secili"):
        continue
    if _ikiz_bozuk(r["acilis_ts"], r["kaldirac"], r["ekstra"]):
        # 3 Ara: 2 Ara 13:12 öncesi kopyalanan sinyalin ikizi yanlış kaldıraçla (2x) açılmış; sonucu şişkin -> ölçüme alınmaz
        IKIZ_ATLANAN += 1
        continue
    kd = max(1.0, float(r["kaldirac"] or 1))
    for l in c.execute("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id = ?", (r["id"],)):
        x = (l["sonuc"] / kd, r["acilis_ts"], r["varlik"])
        if l["kol"] == "ana":
            R.setdefault(r["karar_neden"] if r["karar"] == "atlandi" else ("AÇILDI" if r["karar"] == "acildi" else str(r["karar"])), []).append(x)
        KOL.setdefault(l["kol"], []).append(x)
for ad in sorted(R, key=lambda k: -len(R[k])):
    satir(ad, R[ad])
print("  -- çıkış kolları (bütün seçili sinyaller)")
for kol in sorted(KOL, key=lambda k: -st.fmean(x[0] for x in KOL[k])):
    satir(kol, KOL[kol], 30)
