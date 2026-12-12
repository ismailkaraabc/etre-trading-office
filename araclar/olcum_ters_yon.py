"""Aynı coinde pozisyon açıkken gelen TERS YÖN sinyali: kapatıp dönsek ne olurdu? (28 Kas, kullanıcı; yalnız ÖLÇER)

Canlı kural: coin başına tek pozisyon; açıkken gelen seçili sinyal yönüne bakılmadan 'acik_var' ile atlanır (ilk gelen kalır).
Soru: ters yönde sinyal veren trader daha iyiyse pozisyonu kapatıp yeni yönde açmak daha mı iyi?

Her atlanan seçili sinyal S (an t, coin C) için, o an açık olan GERÇEK ana pozisyon P bulunur:
  kal    = P'nin t anından kapanışına kadarki fiyat getirisi (S'nin fiyatından P'nin çıkış fiyatına, P'nin yönünde)
  yeni   = S'nin 'canli' gölge kolunun fiyat getirisi (lab_sonuc / kaldıraç; maliyet dahil, canlı çıkış kuralıyla)
  dön    = yeni − kal − ek maliyet (erken kapatmanın bir bacağı; yeni açılışın maliyeti 'yeni'nin içinde)
'dön' > 0 ise kapatıp dönmek daha iyiydi. Trader karşılaştırması: sinyal anındaki puan bilinmediği için BUGÜNKÜ puan kullanılır
(ileri bakış riski taşır; yalnız kaba ayrım).

    .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_ters_yon.py
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import statistics as st
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from etre2.kaldirac.secim import MALIYET  # noqa: E402

c = sqlite3.connect("file:" + os.path.join(KOK, "veri", "etre2.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=30)
c.row_factory = sqlite3.Row
bas = c.execute("SELECT min(acilis_ts) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1").fetchone()[0]
P = [dict(r) for r in c.execute("SELECT id, trader_id, varlik, yon, acilis_ts, kapanis_ts, giris_fiyat, son_fiyat, durum, sonuc_pct, kaldirac, cikis_neden"
                                " FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND durum IN ('acik','kapali') AND trader_id != 0")]
puan = {r[0]: r[1] for r in c.execute("SELECT id, puan FROM trader WHERE taraf='kaldirac'")}
S = c.execute("SELECT s.id, s.ts, s.trader_id, s.varlik, s.fiyat_usd, s.ekstra, l.id AS lab_id, l.kaldirac AS lk, l.durum_json AS dj"
              " FROM sinyal s JOIN pozisyon l ON l.sinyal_id = s.id AND l.defter='lab' AND l.taraf='kaldirac'"
              " WHERE s.taraf='kaldirac' AND s.karar_neden='acik_var' AND s.ts >= ?", (bas,)).fetchall()
R = []
for s in S:
    try:
        if not json.loads(s["dj"] or "{}").get("secili"):
            continue
        yon = json.loads(s["ekstra"] or "{}").get("yon")
    except ValueError:
        continue
    acik = [p for p in P if p["varlik"] == s["varlik"] and p["acilis_ts"] <= s["ts"] and (p["kapanis_ts"] or 1e18) > s["ts"]]
    if not acik or yon not in ("long", "short") or not s["fiyat_usd"]:
        continue
    p = acik[0]
    l = c.execute("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='canli'", (s["lab_id"],)).fetchone()
    if not l or not p["son_fiyat"]:
        continue                                    # gölge henüz kapanmadı
    d = 1 if p["yon"] == "long" else -1
    kal = d * (p["son_fiyat"] / s["fiyat_usd"] - 1)
    yeni = l["sonuc"] / max(1.0, float(s["lk"] or 1))
    R.append({"ters": yon != p["yon"], "kal": kal, "yeni": yeni, "don": yeni - kal - MALIYET / 2, "coin": s["varlik"], "ts": s["ts"],
              "iyi": (puan.get(s["trader_id"]) or 0) > (puan.get(p["trader_id"]) or 0), "acik": p["durum"] == "acik",
              "p_karda": d * (s["fiyat_usd"] / p["giris_fiyat"] - 1) > 0, "pid": p["id"]})


def yaz(ad, L, alan="don"):
    if len(L) < 8:
        print(f"  {ad:<46} n={len(L)} (az)")
        return
    v = [x[alan] for x in L]
    L2 = sorted(L, key=lambda x: x["ts"])
    h1, h2 = [x[alan] for x in L2[:len(L2) // 2]], [x[alan] for x in L2[len(L2) // 2:]]
    g: dict = {}
    for x in L:
        g.setdefault(x["coin"], []).append(x[alan])
    ks = list(g)
    rnd = random.Random(3)
    bs = sorted(st.fmean([y for k in rnd.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(1000))
    top = sorted(ks, key=lambda k: -sum(g[k]))[:3]
    h3 = [y for k in ks if k not in top for y in g[k]]
    print(f"  {ad:<46} n {len(v):>3} · coin {len(ks):>2} · ort {st.fmean(v) * 100:+.2f}% (H1 {st.fmean(h1) * 100:+.2f} / H2 {st.fmean(h2) * 100:+.2f})"
          f" · GA[{bs[25] * 100:+.2f}, {bs[975] * 100:+.2f}] · en iyi 3 coin hariç {st.fmean(h3) * 100 if h3 else 0:+.2f}% · artı {sum(x > 0 for x in v)}/{len(v)}")


T, A = [x for x in R if x["ters"]], [x for x in R if not x["ters"]]
print(f"gerçek dönemde 'acik_var' ile atlanan seçili sinyal (gölgesi kapanmış, o an gerçek pozisyon açık): {len(R)} · ters yön {len(T)} · aynı yön {len(A)}")
print(f"ters yön sinyali alan farklı pozisyon: {len({x['pid'] for x in T})} · fiyat getirisi, kaldıraçsız · ek maliyet %{MALIYET / 2 * 100:.3f}")
print("\nTERS YÖN — kapatıp dönmenin farkı (dön = yeni − kal − maliyet; artı = dönmek daha iyiydi)")
yaz("hepsi: DÖN farkı", T)
yaz("  parçaları: YENİ yönün getirisi", T, "yeni")
yaz("  parçaları: KALAN pozisyonun getirisi", T, "kal")
yaz("ters sinyal veren trader DAHA yüksek puanlı", [x for x in T if x["iyi"]])
yaz("ters sinyal veren trader daha düşük puanlı", [x for x in T if not x["iyi"]])
yaz("o an pozisyonumuz kârda", [x for x in T if x["p_karda"]])
yaz("o an pozisyonumuz zararda", [x for x in T if not x["p_karda"]])
# aynı pozisyona gelen İLK ters sinyal (sonrakiler aynı olayın tekrarı)
ilk: dict = {}
for x in sorted(T, key=lambda x: x["ts"]):
    ilk.setdefault(x["pid"], x)
yaz("pozisyon başına yalnız İLK ters sinyal", list(ilk.values()))
print("\nAYNI YÖN (bilgi): atlanan ikinci trader'ın gölgesi ile bizim kalan pozisyonun farkı")
yaz("aynı yön: yeni − kal", A)
