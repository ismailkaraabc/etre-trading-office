"""10 Kas: ön kayıtlı ileri test spot_suzgec_v1 değerlendiricisi (salt okunur).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\ileri_test_spot_suzgec.py [--hepsi]
  --hepsi : pencere öncesi geri doldurulmuş ('gd') gölgeleri de sayar (yalnız bilgi; ölçüt değil)."""
from __future__ import annotations

import json
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KOK = Path(__file__).resolve().parent.parent
ON = json.loads((KOK / "araclar" / "ileri_test_spot_suzgec_v1.json").read_text(encoding="utf-8"))


def kirp(y: float) -> float:
    return max(-1.0, min(3.0, y))


def gecer(oz: dict) -> bool:
    s = ON["suzgec"]
    if oz.get("puan") is not None and float(oz["puan"]) < s["min_puan"]:
        return False
    if oz.get("m") is not None and float(oz["m"]) <= s["trend_min_pct"] / 100:
        return False
    return True


def yukle(c, bas: float, son: float, gd: bool) -> dict[str, list[dict]]:
    R = [dict(r) for r in c.execute(
        """SELECT l.pozisyon_id pid, l.kol, l.sonuc, l.acilis_ts, p.varlik, p.kayma_pct, p.durum_json, s.usd, s.trader_id
           FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id
           WHERE l.taraf='spot' AND l.kol IN ('ana','kopya') AND l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL
             AND l.acilis_ts>=? AND l.acilis_ts<? ORDER BY l.acilis_ts""", (bas - 86400, son))]
    son_alim: dict = {}
    tekrar: dict = {}
    for r in R:
        if r["kol"] == "ana":
            k = (r["trader_id"], r["varlik"])
            tekrar[r["pid"]] = r["acilis_ts"] - son_alim.get(k, 0) < 86400
            son_alim[k] = r["acilis_ts"]
    out: dict[str, list[dict]] = {"ana": [], "kopya": []}
    for r in R:
        if r["acilis_ts"] < bas or (r["kayma_pct"] is not None and r["kayma_pct"] > 0.03) or tekrar.get(r["pid"]):
            continue
        dj = json.loads(r["durum_json"] or "{}")
        oz = dj.get("oz")
        if oz is None or (oz.get("gd") and not gd):
            continue
        lik = dj.get("lik")
        if lik is None or round(r["usd"] or 0, 2) < 3000 or float(lik) < 30000:
            continue
        r["y"], r["gecer"] = kirp(r["sonuc"]), gecer(oz)
        out[r["kol"]].append(r)
    return out


def ozet(v: list[float]) -> str:
    if not v:
        return "n0"
    return f"n{len(v)} ort {st.fmean(v) * 100:+.2f}% · medyan {st.median(v) * 100:+.2f}% · kazanma %{100 * sum(y > 0 for y in v) / len(v):.0f}"


def kume_ga(rows: list[dict], n: int = 2000) -> tuple[float, float, float] | None:
    g: dict = {}
    for r in rows:
        g.setdefault(r["varlik"], []).append(r)
    keys = list(g)
    rnd = random.Random(7)
    out = []
    for _ in range(n):
        a, b = [], []
        for k in rnd.choices(keys, k=len(keys)):
            for r in g[k]:
                (a if r["gecer"] else b).append(r["y"])
        if a and b:
            out.append(st.fmean(a) - st.fmean(b))
    if len(out) < n * 0.5:
        return None
    out.sort()
    return out[int(len(out) * 0.05)], out[len(out) // 2], out[int(len(out) * 0.95)]


def main() -> int:
    gd = "--hepsi" in sys.argv
    p = ON["pencere"]
    bas, son = (1793279460 if gd else p["bas_ts"]), p["son_ts"]
    now = time.time()
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    S = yukle(c, bas, min(son, now), gd)
    print(f"spot_suzgec_v1 · pencere {p['bas']} – {p['son']}" + (" · --hepsi: geri doldurulmuş gölgeler DAHİL (ölçüt değil)" if gd else ""))
    print("durum:", "PENCERE AÇILMADI" if now < p["bas_ts"] else ("pencere sürüyor (ARA BAKIŞ, karar değil)" if now < son else "PENCERE KAPANDI"))
    for kol in ("kopya", "ana"):
        ge = [r["y"] for r in S[kol] if r["gecer"]]
        el = [r["y"] for r in S[kol] if not r["gecer"]]
        print(f"  {kol:5s} geçen  {ozet(ge)}")
        print(f"  {kol:5s} elenen {ozet(el)}")
    ge = sorted(r["y"] for r in S["kopya"] if r["gecer"])
    el = [r["y"] for r in S["kopya"] if not r["gecer"]]
    ga = kume_ga(S["kopya"]) if ge and el else None
    k1 = len(ge) >= 80
    k2 = bool(ge) and st.fmean(ge) > 0
    k3 = bool(ga) and st.fmean(ge) - st.fmean(el) > 0 and ga[0] > 0
    k4 = len(ge) > 3 and st.fmean(ge[:-3]) > 0
    m = c.execute("SELECT COUNT(*) n, COALESCE(SUM(pnl),0) pnl FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='kapali'"
                  " AND acilis_ts>=? AND acilis_ts<?", (p["bas_ts"], son)).fetchone()
    k5 = (m["pnl"] or 0) > 0
    print(f"K1 n ≥ 80: {len(ge)} -> {'GEÇTİ' if k1 else 'kaldı'}")
    print(f"K2 geçen ort > 0: {st.fmean(ge) * 100 if ge else 0:+.2f}% -> {'GEÇTİ' if k2 else 'kaldı'}")
    print("K3 fark > 0 ve GA90 alt > 0: " + (f"fark {(st.fmean(ge) - st.fmean(el)) * 100:+.2f} puan, GA90 [{ga[0] * 100:+.1f}, {ga[2] * 100:+.1f}]"
                                             if ga else "ölçülemedi") + f" -> {'GEÇTİ' if k3 else 'kaldı'}")
    print(f"K4 en iyi 3 hariç ort > 0: {st.fmean(ge[:-3]) * 100 if len(ge) > 3 else 0:+.2f}% -> {'GEÇTİ' if k4 else 'kaldı'}")
    print(f"K5 ana masa pencere K/Z > 0: {m['pnl']:+.4f} SOL (n{m['n']}) -> {'GEÇTİ' if k5 else 'kaldı'}")
    if now >= son:
        K = ON["karar"]
        karar = (K["K1_kalirsa"] if not k1 else K["hepsi_gecerse"] if all((k2, k3, k4, k5))
                 else K["K2_K4_K5_gecer_K3_kalir"] if (k2 and k4 and k5) else K["K2_ya_da_K5_kalirsa"])
        print("KARAR:", karar)
    return 0


if __name__ == "__main__":
    sys.exit(main())
