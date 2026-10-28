"""ilk10_v1 ileri testi değerlendirmesi (ölçütler araclar/ileri_test_ilk10_v1.json, DONDURULMUŞ).

Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/ileri_test_ilk10.py
           ... --once   aynı yöntem pencere ÖNCESİNE (yalnız kod/yöntem kontrolü, karar değil)
Pencere bitmeden çalıştırmak serbest (ara durum); karar yalnız pencere sonunda geçerli.
"""
from __future__ import annotations

import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
OLCUT = json.loads((KOK / "araclar" / "ileri_test_ilk10_v1.json").read_text(encoding="utf-8"))
GRUPLAR = ("ilk10", "11-20", "havuz")


def _ts(s):
    return datetime.fromisoformat(s).timestamp()


def _ort(xs):
    return st.mean(xs) if xs else float("nan")


def _gruplar(golge, bas, bit, kirp):
    """golge: {tid: [(acilis, cikis, sonuc)]} -> {grup: {tid: [sonuç]}}, adım başı (ilk10, 11-20) listeleri."""
    S = OLCUT["siralama"]
    adim = S["adim_sa"] * 3600
    alt, ust = S["kirp_skor"]
    G = {g: defaultdict(list) for g in GRUPLAR}
    adimlar = []
    t0 = bas
    while t0 < bit:
        t1 = min(t0 + adim, bit)
        skor = {}
        for tid, xs in golge.items():
            once = [max(alt, min(ust, s)) for a, b, s in xs if b < t0][-S["son_n"]:]
            if len(once) >= S["min_n"] and sum(once) > 0:
                skor[tid] = sum(once)
        sira = sorted(skor, key=skor.get, reverse=True)
        grup = {t: ("ilk10" if i < 10 else "11-20" if i < 20 else "havuz") for i, t in enumerate(sira)}
        a = {"ilk10": [], "11-20": []}
        for tid, xs in golge.items():
            g = grup.get(tid, "havuz")
            sonra = [max(kirp[0], min(kirp[1], s)) for o, b, s in xs if t0 <= o < t1]
            if sonra:
                G[g][tid] += sonra
                if g in a:
                    a[g] += sonra
        adimlar.append(a)
        t0 = t1
    return G, adimlar


def degerlendir(db_yol=KOK / "veri" / "etre2.db", once=False) -> dict:
    bas, bit = _ts(OLCUT["pencere"]["bas"]), _ts(OLCUT["pencere"]["bit"])
    if once:  # pencere öncesi aynı uzunlukta kontrol (temiz veri başlangıcına kadar)
        bit, bas = bas, bas - (bit - bas)
    simdi = time.time()
    c = sqlite3.connect(f"file:{db_yol}?mode=ro", uri=True)
    out: dict = {"pencere_bitti": (not once) and simdi >= bit, "simdi": datetime.now().isoformat(timespec="minutes"),
                 "bas": datetime.fromtimestamp(bas).isoformat(timespec="minutes"),
                 "bit": datetime.fromtimestamp(bit).isoformat(timespec="minutes")}
    rnd = random.Random(31)
    for taraf in ("spot", "kaldirac"):
        temiz = _ts(OLCUT["kaynak"]["temiz_veri_bas"][taraf])
        b0 = max(bas, temiz + 24 * 3600) if once else bas
        golge = defaultdict(list)
        for tid, s, a, b in c.execute(
                "SELECT trader_id, sonuc, acilis_ts, cikis_ts FROM lab_sonuc WHERE taraf=? AND kol='ana'"
                " AND COALESCE(kaynak,'v2')='v2' AND acilis_ts>=? AND sonuc IS NOT NULL ORDER BY cikis_ts", (taraf, temiz)):
            golge[tid].append((a, b, s))
        # yalnız sonucu pencere içinde (bit'e kadar) bilinen gölgeler sayılır: açılış < bit, kapanış <= şimdi zaten DB'de
        G, adimlar = _gruplar(golge, b0, min(bit, simdi), OLCUT["sonuc"]["kirp"])
        Gb, _ = _gruplar(golge, b0, min(bit, simdi), [-1, 3])
        O = OLCUT["olcutler"][taraf]
        r: dict = {}
        for g in GRUPLAR:
            xs = [x for v in G[g].values() for x in v]
            xb = [x for v in Gb[g].values() for x in v]
            r[g] = dict(n=len(xs), trader=len(G[g]), ort=_ort(xs), med=st.median(xs) if xs else float("nan"),
                        kazanma=(sum(x > 0 for x in xs) / len(xs)) if xs else float("nan"), ort_kirp3=_ort(xb))
        r["n_yeterli"] = r["ilk10"]["n"] >= O["ilk10_min_n"] and r["11-20"]["n"] >= O["diger_min_n"]
        r["fark"] = r["ilk10"]["ort"] - r["11-20"]["ort"]
        r["F1"] = r["fark"] >= O["fark_gte"]
        fark = [_ort(a["ilk10"]) - _ort(a["11-20"]) for a in adimlar if len(a["ilk10"]) >= 3 and len(a["11-20"]) >= 3]
        if len(fark) >= 8:
            bs = sorted(st.mean(rnd.choice(fark) for _ in fark) for _ in range(2000))
            r["ga"] = (bs[50], bs[1949])
        else:
            r["ga"] = None
        r["adim_n"], r["adim_pozitif"] = len(fark), sum(f > 0 for f in fark)
        r["F2"] = bool(r["ga"]) and r["ga"][0] > 0

        def _cikar(g):
            d = dict(G[g])
            if d:
                d.pop(max(d, key=lambda t: sum(d[t])))
            return [x for v in d.values() for x in v]
        a1, a2 = _cikar("ilk10"), _cikar("11-20")
        r["fark_tek_cikar"] = _ort(a1) - _ort(a2) if a1 and a2 else float("nan")
        r["F3"] = r["fark_tek_cikar"] > 0
        r["F4"] = r["ilk10"]["ort"] >= O["kar_ort_gte"] and r["ilk10"]["med"] > 0
        K = OLCUT["karar"]
        if not r["n_yeterli"]:
            r["karar"] = "YETERSİZ: " + K["yetersiz"]
        elif not (r["F1"] and r["F2"] and r["F3"]):
            r["karar"] = "RED: " + K["red"]
        elif r["F4"]:
            r["karar"] = "KÂR: " + K["kar"]
        else:
            r["karar"] = "AZ ZARAR: " + K["az_zarar"]
        out[taraf] = r
    return out


def main():
    once = "--once" in sys.argv
    s = degerlendir(once=once)
    durum = "PENCERE ÖNCESİ KONTROL (karar değil)" if once else ("BİTTİ" if s["pencere_bitti"] else "SÜRÜYOR (ara durum)")
    print(f"ilk10_v1 · {s['bas']} – {s['bit']} · {durum} · {s['simdi']}")
    ok = lambda b: "GEÇTİ" if b else "kaldı"  # noqa: E731
    for taraf in ("spot", "kaldirac"):
        r = s[taraf]
        print(f"\n{taraf.upper()}")
        for g in GRUPLAR:
            x = r[g]
            print(f"  {g:6} n{x['n']:5} trader {x['trader']:4} ort %{x['ort']*100:+6.2f} medyan %{x['med']*100:+6.2f}"
                  f" kazanma %{x['kazanma']*100:3.0f} (kırpık +%300: %{x['ort_kirp3']*100:+.2f})")
        ga = f"GA [{r['ga'][0]*100:+.2f}, {r['ga'][1]*100:+.2f}]" if r["ga"] else "GA yok (<8 adım)"
        print(f"  F1 fark {r['fark']*100:+.2f} puan -> {ok(r['F1'])}")
        print(f"  F2 adım {r['adim_pozitif']}/{r['adim_n']} pozitif, {ga} -> {ok(r['F2'])}")
        print(f"  F3 en iyi trader çıkınca fark {r['fark_tek_cikar']*100:+.2f} puan -> {ok(r['F3'])}")
        print(f"  F4 ilk10 gerçek kâr -> {ok(r['F4'])}   n yeterli: {r['n_yeterli']}")
        print("  KARAR:", r["karar"] if s["pencere_bitti"] else "(pencere bitmeden karar yok) ara: " + r["karar"].split(":")[0])


if __name__ == "__main__":
    main()
