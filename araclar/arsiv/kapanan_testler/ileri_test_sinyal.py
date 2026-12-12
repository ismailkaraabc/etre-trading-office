"""sinyal_v1 ileri testi değerlendirmesi (ölçütler araclar/ileri_test_sinyal_v1.json, DONDURULMUŞ).

Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/ileri_test_sinyal.py
Pencere bitmeden çalıştırmak serbest (ara durum); karar yalnız pencere sonunda geçerli.
"""
from __future__ import annotations

import json
import random
import sqlite3
import statistics as st
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
OLCUT = json.loads((KOK / "araclar" / "ileri_test_sinyal_v1.json").read_text(encoding="utf-8"))


def cl(x):
    return max(-1.0, min(3.0, x))


def ort(v):
    return st.mean(v) if v else float("nan")


def kume_bs(a: dict, b: dict, n=2000, tohum=24):
    """Trader kümeli bootstrap: ort(a) − ort(b) dağılımının %90 aralığı."""
    rnd = random.Random(tohum)
    A, B = list(a.values()), list(b.values())
    if len(A) < 3 or len(B) < 3:
        return float("nan"), float("nan")

    def cek(kl):
        s = c = 0
        for _ in range(len(kl)):
            k = kl[rnd.randrange(len(kl))]
            s += sum(k)
            c += len(k)
        return s / c
    out = sorted(cek(A) - cek(B) for _ in range(n))
    return out[int(n * .05)], out[int(n * .95)]


def kume(rows):
    g = defaultdict(list)
    for r in rows:
        g[r["trader_id"]].append(r["y"])
    return g


def degerlendir(db_yol=KOK / "veri" / "etre2.db") -> dict:
    bas = datetime.fromisoformat(OLCUT["pencere"]["bas"]).timestamp()
    bit = datetime.fromisoformat(OLCUT["pencere"]["bit"]).timestamp()
    c = sqlite3.connect(f"file:{db_yol}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute(
        "SELECT l.sonuc, l.trader_id, p.id pid, p.varlik, p.acilis_ts, p.durum_json, t.olusma"
        " FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN token t ON t.mint=p.varlik"
        " WHERE l.taraf='spot' AND l.kol='ana' AND COALESCE(l.kaynak,'v2')='v2' AND p.acilis_ts>=? AND p.acilis_ts<?",
        (bas, bit))]
    for r in rows:
        r["y"] = cl(r["sonuc"])
        r["uzlasi"] = c.execute("SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND varlik=? AND yon='buy'"
                                " AND trader_id<>? AND ts>=? AND ts<=?",
                                (r["varlik"], r["trader_id"], r["acilis_ts"] - 300, r["acilis_ts"])).fetchone()[0]
        ol = r["olusma"]
        r["yas_dk"] = (r["acilis_ts"] - float(ol)) / 60 if ol else None
        try:
            r["lik"] = json.loads(r["durum_json"] or "{}").get("lik")
        except (TypeError, ValueError):
            r["lik"] = None
    out: dict = {"pencere_bitti": time.time() >= bit, "n": len(rows), "simdi": datetime.now().isoformat(timespec="minutes")}
    H = OLCUT["hipotezler"]

    def hip(ad, secim, karsi):
        a = [r for r in rows if secim(r)]
        b = [r for r in rows if karsi(r)]
        G = H[ad]["gecme"]
        lo, hi = kume_bs(kume(a), kume(b))
        s = dict(n=len(a), n_karsi=len(b), ort=ort([r["y"] for r in a]), ort_karsi=ort([r["y"] for r in b]))
        s["fark"] = s["ort"] - s["ort_karsi"] if a and b else float("nan")
        s["fark_90"] = (lo, hi)
        s["gecti"] = (len(a) >= G["min_n"] and len(b) >= G["min_n"] and s["fark"] * 100 >= G["fark_puan_gte"]
                      and lo > G["fark_90_alt_gt"] and s["ort"] > G["ort_gt"])
        out[ad] = s

    hip("S1_uzlasi", lambda r: r["uzlasi"] >= 2, lambda r: r["uzlasi"] <= 1)
    hip("S2_genc_token", lambda r: r["yas_dk"] is not None and r["yas_dk"] <= 60, lambda r: r["yas_dk"] is not None and r["yas_dk"] > 60)
    hip("S3_likidite_bandi", lambda r: r["lik"] is not None and 10_000 <= r["lik"] <= 100_000,
        lambda r: r["lik"] is not None and not (10_000 <= r["lik"] <= 100_000))
    return out


def main():
    s = degerlendir()
    pc = OLCUT["pencere"]
    print(f"sinyal_v1 · pencere {pc['bas']} – {pc['bit']} · {'BİTTİ' if s['pencere_bitti'] else 'SÜRÜYOR (ara durum)'} · gölge {s['n']} · {s['simdi']}")
    for ad in ("S1_uzlasi", "S2_genc_token", "S3_likidite_bandi"):
        h = s[ad]
        lo, hi = h["fark_90"]
        print(f"{ad}: n{h['n']} %{h['ort']*100:+.2f} | karşı n{h['n_karsi']} %{h['ort_karsi']*100:+.2f} | fark {h['fark']*100:+.1f} puan"
              f" [{lo*100:+.1f}, {hi*100:+.1f}] -> {'GEÇTİ' if h['gecti'] else 'kaldı'}")
    if not s["pencere_bitti"]:
        print("(pencere bitmeden karar yok)")


if __name__ == "__main__":
    main()
