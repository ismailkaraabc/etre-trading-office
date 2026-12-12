"""İki spot ölçümü (24 Kas, kullanıcı). Salt okunur.
A) dipq: trader alımından sonra 5 dk içinde %3 geri çekilmeyi bekleyip GERÇEK TEKLİFLE girmek ↔ hemen girmek (kopya), aynı gölgeler.
   Strateji karşılaştırması: 'bekle' = dip gelirse dipq sonucu, gelmezse işlem yok (0); 'hemen' = kopya sonucu.
B) ML harmanı: sinyal anındaki puan (ML ağırlıkları %50 harmanlı, oz.puan) ↔ yalnız önsel ağırlıklarla yeniden hesaplanan puan
   (param_gecmis'teki o anki yüzdelik sıralar × puan.ONSEL). Eşik 45; diğer süzgeçler aynı. Hangisi daha iyi ayırıyor?
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_dipq_ml.py
"""
from __future__ import annotations

import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from etre2 import puan as P  # noqa: E402

KIR = lambda v: max(-1.0, min(10.0, v))  # noqa: E731


def oz(ad, R):
    """R: (değer, t, token)"""
    if len(R) < 8:
        print(f"  {ad:46s} n={len(R)}")
        return
    R = sorted(R, key=lambda r: r[1])
    v = [r[0] for r in R]
    y = len(v) // 2
    g: dict = {}
    for r in R:
        g.setdefault(r[2], []).append(r[0])
    ks = list(g)
    bs = sorted(st.fmean([q for k in random.choices(ks, k=len(ks)) for q in g[k]]) for _ in range(1000))
    print(f"  {ad:46s} n={len(v):4d} tok={len(ks):3d} ort {st.fmean(v) * 100:+6.2f}% (en iyi hariç {st.fmean(sorted(v)[:-1]) * 100:+6.2f}; "
          f"H1 {st.fmean(v[:y]) * 100:+.2f} / H2 {st.fmean(v[y:]) * 100:+.2f}) GA[{bs[25] * 100:+.2f}, {bs[975] * 100:+.2f}] toplam {sum(v) * 100:+.0f}")


def main() -> int:
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    now = time.time()
    bas = now - 21 * 86400
    K: dict = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol IN ('kopya','dipq') AND sonuc IS NOT NULL"
                       " AND kaynak='v2' AND acilis_ts>=?", (bas,)):
        K.setdefault(r[0], {})[r[1]] = KIR(r[2])
    G = []
    for r in c.execute("SELECT p.id, p.varlik, p.acilis_ts, p.trader_id, p.durum, p.durum_json, s.usd FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                       " WHERE p.taraf='spot' AND p.defter='lab' AND p.acilis_ts>=?", (bas,)):
        if r["id"] not in K or (r["usd"] or 0) < 3000:
            continue
        dj = json.loads(r["durum_json"] or "{}")
        lik = float(dj.get("lik") or 0)
        if lik < 30000 or dj.get("kontrol"):
            continue
        o = dj.get("oz") or {}
        G.append({"pid": r["id"], "tok": r["varlik"], "t": r["acilis_ts"], "tr": r["trader_id"], "lik": lik, "oz": o,
                  "dqn": dj.get("dqn"), "durum": r["durum"], "k": K[r["id"]]})
    c2 = c

    def diger(g):
        o = g["oz"]
        m, y = o.get("m"), o.get("yas")
        return (m is None or m > 0) and g["lik"] <= 1e6 and (y is None or y >= 168)

    def suz(g):
        p = g["oz"].get("puan")
        return (p is None or p >= 45) and diger(g)

    # ---------------- A) dipq
    D0 = 1794690000                                           # 14 Kas: dipq kolu
    for baslik, f in (("kural büyüklüğü tümü", lambda g: True), ("süzgeçten geçen", suz)):
        E = [g for g in G if g["t"] >= D0 and "kopya" in g["k"] and g["durum"] == "kapali" and f(g)]
        dip = [g for g in E if "dipq" in g["k"]]
        yok = [g for g in E if "dipq" not in g["k"]]
        print(f"\nA) DİP GİRİŞİ (dipq, gerçek teklif) · {baslik} · kopyası olan kapalı gölge {len(E)} · dip gelen {len(dip)} (%{len(dip) / max(1, len(E)) * 100:.0f})"
              f" · dqn: {dict((k, sum(1 for g in yok if g['dqn'] == k)) for k in {g['dqn'] for g in yok})}")
        oz("dip gelenler: dipq sonucu", [(g["k"]["dipq"], g["t"], g["tok"]) for g in dip])
        oz("dip gelenler: aynı gölgede kopya (hemen gir)", [(g["k"]["kopya"], g["t"], g["tok"]) for g in dip])
        oz("dip gelenler: dipq − kopya (eşli)", [(g["k"]["dipq"] - g["k"]["kopya"], g["t"], g["tok"]) for g in dip])
        oz("dip GELMEYENLER: kopya (beklersek kaçan)", [(g["k"]["kopya"], g["t"], g["tok"]) for g in yok])
        oz("STRATEJİ 'hemen gir' (hepsi kopya)", [(g["k"]["kopya"], g["t"], g["tok"]) for g in E])
        oz("STRATEJİ 'dibi bekle' (dipq ya da 0)", [(g["k"].get("dipq", 0.0), g["t"], g["tok"]) for g in E])
        oz("fark: bekle − hemen (eşli)", [(g["k"].get("dipq", 0.0) - g["k"]["kopya"], g["t"], g["tok"]) for g in E])

    # ---------------- B) ML harmanı
    W = P.ONSEL["spot"]
    tw = sum(max(0.0, W.get(p, 0)) for p in P.SPOT_P) or 1.0
    H: dict = {}
    for tid in {g["tr"] for g in G}:
        rows = c2.execute("SELECT ts, puan, param FROM param_gecmis WHERE taraf='spot' AND trader_id=? AND ts>=? ORDER BY ts", (tid, bas - 3 * 86400)).fetchall()
        H[tid] = ([r[0] for r in rows], rows)
    n_es, R = 0, []
    for g in G:
        if "kopya" not in g["k"] or not diger(g) or g["oz"].get("puan") is None:
            continue
        ts, rows = H.get(g["tr"], ([], []))
        i = bisect.bisect_right(ts, g["t"]) - 1
        if i < 0:
            continue
        s = (json.loads(rows[i][2] or "{}").get("s") or {})
        onsel = sum((s.get(p) if isinstance(s.get(p), (int, float)) else 35.0) * max(0.0, W.get(p, 0)) for p in P.SPOT_P) / tw
        n_es += 1
        R.append({"h": float(g["oz"]["puan"]), "o": onsel, "y": g["k"]["kopya"], "t": g["t"], "tok": g["tok"], "kayit": rows[i][1]})
    print(f"\nB) ML HARMANI · diğer süzgeçlerden geçen, puanı olan kopya gölgesi {len(R)} · (param_gecmis eşleşen {n_es})")
    if R:
        print(f"   kayıtlı puan ↔ sinyaldeki puan farkı medyan {st.median(abs(r['h'] - r['kayit']) for r in R if r['kayit'] is not None):.1f} · "
              f"harmanlı ↔ önsel puan farkı medyan {st.median(abs(r['h'] - r['o']) for r in R):.1f} puan · "
              f"eşik 45'te farklı karar: {sum(1 for r in R if (r['h'] >= 45) != (r['o'] >= 45))}")
        T = lambda L: [(r["y"], r["t"], r["tok"]) for r in L]  # noqa: E731
        oz("HARMANLI (canlı) puan ≥ 45: geçen", T([r for r in R if r["h"] >= 45]))
        oz("HARMANLI puan < 45: elenen", T([r for r in R if r["h"] < 45]))
        oz("ÖNSEL puan ≥ 45: geçen", T([r for r in R if r["o"] >= 45]))
        oz("ÖNSEL puan < 45: elenen", T([r for r in R if r["o"] < 45]))
        oz("yalnız HARMANLI geçiriyor (önsel eler)", T([r for r in R if r["h"] >= 45 > r["o"]]))
        oz("yalnız ÖNSEL geçiriyor (harmanlı eler)", T([r for r in R if r["o"] >= 45 > r["h"]]))
        for ad, k in (("harmanlı", "h"), ("önsel", "o")):
            xs = sorted(R, key=lambda r: r[k])
            u = len(xs) // 3
            print(f"   {ad} puana göre üçte birlikler (alt/orta/üst) ort: " + " / ".join(f"{st.fmean(r['y'] for r in part) * 100:+.2f}%" for part in (xs[:u], xs[u:-u], xs[-u:])))
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
