"""SPOT REJİM ve KOŞUCU CEBİ ölçümü (28 Kas) — salt okunur.

Soru (kullanıcı): "piyasa iyi olsa ve meme token piyasasına hareket gelse, sistem bundan para kazanacak şekilde kurulu mu?"
28 Kas bulguları (DURUM.md): 29 Eki–28 Kas arasında hiç iyi hafta yok; yürürlükteki kural evreninde (alım ≥ 3000 $, likidite ≥ 30k)
3 katına çıkan gölge ≈ %0 — kural koşucuları yapısı gereği almıyor. Koşucular küçük piyasa değerinde ve yüksek puanlı trader'da.

Bu araç üç şeyi haftalık izler (hepsi gerçek teklifle girişli 'kopya' kolu; sonuç +%300'de kırpılır):
 A) REJİM: bütün gölgelerde ortalama sonuç ve "koşucu" payı (pozisyon içi zirve ≥ 3x). Kötü dönem tabanı: ort ≈ −%7, pay ≈ %3.
 B) ÇIKIŞ: 'ana2x' − 'ana' eşli farkı (kârı uzun tutan çıkış). Kötü dönemde eksi; büyük kazanan payı arttıkça artıya döner.
 C) KOŞUCU CEBİ (önceden sabitlendi, sonuca bakıp oynanmaz): piyasa değeri 150–500 bin $, trader puanı ≥ 60, teklif bant içinde.

ÖNCEDEN YAZILAN ÖLÇÜTLER
 - Cep adayı (küçük boylu gerçek pilot önerilir): son 14 günde ≥ 300 gölge / 80 token · ortalama > 0 · iki zaman yarısı > 0 ·
   token kümeli %95 GA alt ucu > −%2 · en çok kazandıran 3 token çıkınca da > 0.
 - Çıkış adayı (ana2x): son 14 günde ≥ 2000 eşli gölge · fark ortalaması > 0 · iki yarı > 0.
 Ölçütler tutmadan kural önerilmez; tutarsa karar kullanıcıda.

Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_kosucu.py [--hafta 6]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sqlite3
import statistics as st
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
G = 86400
CEP = {"mcap_alt": 150e3, "mcap_ust": 500e3, "min_puan": 60.0}


def kirp(y: float) -> float:
    return max(-1.0, min(3.0, y))


def ga(P: list[dict], n: int = 1500) -> tuple[float, float]:
    cl: dict = {}
    for d in P:
        cl.setdefault(d["tok"], []).append(d["y"])
    L = list(cl.values())
    rnd = random.Random(7)
    o = sorted(st.fmean([x for _ in L for x in rnd.choice(L)]) for _ in range(n))
    return o[int(.025 * n)], o[int(.975 * n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hafta", type=int, default=6)
    a = ap.parse_args()
    now = time.time()
    bas = now - a.hafta * 7 * G
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    K, E = [], {}
    for pid, kol, s, ts, dj, tok in c.execute(
            """SELECT l.pozisyon_id, l.kol, l.sonuc, l.acilis_ts, p.durum_json, p.varlik FROM lab_sonuc l
               JOIN pozisyon p ON p.id=l.pozisyon_id
               WHERE l.taraf='spot' AND l.kol IN ('kopya','ana','ana2x') AND l.kaynak<>'gecmis' AND l.acilis_ts>=?""", (bas,)):
        if kol == "kopya":
            d = json.loads(dj or "{}")
            oz = d.get("oz") or {}
            K.append({"ts": ts, "y": kirp(s), "tok": tok, "z": float(((d.get("kollar") or {}).get("kopya") or {}).get("z") or 1),
                      "mcap": oz.get("mcap"), "puan": oz.get("puan")})
        else:
            E.setdefault(pid, {"ts": ts})[kol] = max(-1.0, min(10.0, s))
    hf = lambda ts: int((now - ts) // (7 * G))      # 0 = son 7 gün

    print("A) REJİM — bütün 'kopya' gölgeleri (taban: ort ≈ −%7, koşucu ≈ %3)")
    for h in range(a.hafta - 1, -1, -1):
        v = [d for d in K if hf(d["ts"]) == h]
        if not v:
            continue
        print(f"  {dt.datetime.fromtimestamp(now - (h + 1) * 7 * G):%d.%m}+  n{len(v):6}  ort {st.fmean(d['y'] for d in v) * 100:+5.1f}%"
              f"  kazanma %{100 * sum(d['y'] > 0 for d in v) / len(v):2.0f}  zirve ≥2x %{100 * sum(d['z'] >= 2 for d in v) / len(v):4.1f}"
              f"  ≥3x %{100 * sum(d['z'] >= 3 for d in v) / len(v):4.1f}  ≥5x %{100 * sum(d['z'] >= 5 for d in v) / len(v):4.1f}")

    print("\nB) ÇIKIŞ — 'ana2x' − 'ana' eşli fark (okunan fiyat; başa baş için büyük kazanan payı ≈ %4)")
    for h in range(a.hafta - 1, -1, -1):
        v = [d for d in E.values() if "ana" in d and "ana2x" in d and hf(d["ts"]) == h]
        if not v:
            continue
        f = [d["ana2x"] - d["ana"] for d in v]
        b = [d["ana2x"] - d["ana"] for d in v if d["ana"] >= 1.0]
        print(f"  {dt.datetime.fromtimestamp(now - (h + 1) * 7 * G):%d.%m}+  n{len(v):6}  fark {st.fmean(f) * 100:+5.2f} puan"
              f"  büyük kazanan (ana ≥ +%100) %{100 * len(b) / len(v):4.1f}, onlarda fark {(st.fmean(b) * 100 if b else 0):+5.0f}")
    son = sorted((d for d in E.values() if "ana" in d and "ana2x" in d and d["ts"] >= now - 14 * G), key=lambda d: d["ts"])
    if len(son) >= 2000:
        f = [d["ana2x"] - d["ana"] for d in son]
        y = len(f) // 2
        gecti = st.fmean(f) > 0 and st.fmean(f[:y]) > 0 and st.fmean(f[y:]) > 0
        print(f"  son 14 gün n{len(f)} fark {st.fmean(f) * 100:+.2f} (yarılar {st.fmean(f[:y]) * 100:+.2f} / {st.fmean(f[y:]) * 100:+.2f})"
              f" -> ölçüt: {'GEÇTİ (aday)' if gecti else 'GEÇMEDİ'}")
    else:
        print(f"  son 14 gün eşli gölge {len(son)} < 2000 -> VERİ YETERSİZ (kol 28 Kas'ta yeniden açıldı)")

    print(f"\nC) KOŞUCU CEBİ — piyasa değeri {CEP['mcap_alt'] / 1e3:.0f}–{CEP['mcap_ust'] / 1e3:.0f} bin $, puan ≥ {CEP['min_puan']:.0f}")
    cep = [d for d in K if d["mcap"] is not None and CEP["mcap_alt"] <= d["mcap"] < CEP["mcap_ust"] and (d["puan"] or 0) >= CEP["min_puan"]]
    for h in range(a.hafta - 1, -1, -1):
        v = [d for d in cep if hf(d["ts"]) == h]
        if len(v) < 10:
            continue
        print(f"  {dt.datetime.fromtimestamp(now - (h + 1) * 7 * G):%d.%m}+  n{len(v):5} tok{len({d['tok'] for d in v}):4}"
              f"  ort {st.fmean(d['y'] for d in v) * 100:+5.1f}%  medyan {st.median(d['y'] for d in v) * 100:+5.1f}%"
              f"  zirve ≥3x %{100 * sum(d['z'] >= 3 for d in v) / len(v):4.1f}")
    P = sorted((d for d in cep if d["ts"] >= now - 14 * G), key=lambda d: d["ts"])
    if len(P) >= 30:
        y = [d["y"] for d in P]
        h = len(y) // 2
        lo, hi = ga(P)
        tk: dict = {}
        for d in P:
            tk.setdefault(d["tok"], []).append(d["y"])
        en = sorted(tk, key=lambda t: -sum(tk[t]))[:3]
        h3 = [d["y"] for d in P if d["tok"] not in en] or [0.0]
        yeter = len(P) >= 300 and len(tk) >= 80
        gecti = st.fmean(y) > 0 and st.fmean(y[:h]) > 0 and st.fmean(y[h:]) > 0 and lo > -0.02 and st.fmean(h3) > 0
        print(f"  son 14 gün n{len(P)} / {len(tk)} token  ort {st.fmean(y) * 100:+.1f}%  yarılar {st.fmean(y[:h]) * 100:+.1f} / {st.fmean(y[h:]) * 100:+.1f}"
              f"  GA {lo * 100:+.1f}..{hi * 100:+.1f}  en iyi 3 token hariç {st.fmean(h3) * 100:+.1f}"
              f" -> ölçüt: {'VERİ YETERSİZ' if not yeter else 'GEÇTİ (pilot adayı)' if gecti else 'GEÇMEDİ'}")
    print("\nNot: 28 Kas 08:58 öncesi gölgelerde tek okumalı sıçrama kârı var (yukarı yanlı); zirve okunan fiyattır, satılabilir fiyat değil.")


if __name__ == "__main__":
    main()
