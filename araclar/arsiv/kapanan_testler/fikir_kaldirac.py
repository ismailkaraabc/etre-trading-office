"""Kaldıraç fikirleri geriye dönük (24 Eki): #4 kalıcı kaybedenin TERSİ, #5 funding/OI/BTC rejimi.

Yalnız ileri test (10-24 05:30) öncesi. Kaynak: lab_sonuc kaldıraç 'ana' (geçmiş yeniden oynatma + v2 canlı gölge).
Geçmiş satırlarının coin/yönü pozisyon_id hash'inde: arsiv.db hl_dolum'dan poz_id() yeniden hesaplanıp eşlenir.
Ters işlem yaklaşığı: −sonuc − 2×maliyet (maliyet ≈ kaldıraç × (2×taker + makas); stoplar simetrik değil -> kaba tarama).
Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/fikir_kaldirac.py
"""
from __future__ import annotations

import bisect
import sqlite3
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

from etre2.kaldirac.gecmis import poz_id  # noqa: E402
from fikir_analiz import SON, cl, kume_bs, ort  # noqa: E402

MALIYET = 5 * (2 * 0.045 / 100 + 2 / 1e4)        # tipik 5x: ~%0,55 marj üzerinde, tek yön tur


def yukle():
    c = sqlite3.connect(KOK / "veri" / "etre2.db")
    c.row_factory = sqlite3.Row
    a = sqlite3.connect(KOK / "veri" / "arsiv.db")
    rows = [dict(r) for r in c.execute(
        "SELECT l.pozisyon_id pid, l.trader_id, l.sonuc, l.acilis_ts ts, l.cikis_ts, l.kaynak, t.kimlik FROM lab_sonuc l"
        " JOIN trader t ON t.id=l.trader_id WHERE l.taraf='kaldirac' AND l.kol='ana' AND l.sonuc IS NOT NULL"
        " AND l.acilis_ts < ? AND l.cikis_ts < ?", (SON, SON))]
    # v2 canlı gölgeler: coin/yön pozisyon tablosunda
    for r in rows:
        r["y"] = cl(r["sonuc"])
        r["coin"] = r["yon"] = None
    v2 = {r["pid"]: r for r in rows if r["pid"] > 0}
    for p in c.execute("SELECT id, varlik, yon FROM pozisyon WHERE taraf='kaldirac'"):
        if p["id"] in v2:
            v2[p["id"]]["coin"], v2[p["id"]]["yon"] = p["varlik"], p["yon"]
    # geçmiş: hash eşleme
    gerek = {r["pid"]: r for r in rows if r["pid"] < -10 ** 12}
    tid_of = {r["kimlik"].lower(): r["trader_id"] for r in rows}
    for adres, coin, tid, d in a.execute("SELECT adres, coin, tid, dir FROM hl_dolum"):
        t = tid_of.get((adres or "").lower())
        if t is None:
            continue
        p = poz_id(t, coin, str(tid))
        r = gerek.get(p)
        if r is not None and r["coin"] is None:
            r["coin"] = coin
            r["yon"] = "long" if "Long" in (d or "") else ("short" if "Short" in (d or "") else None)
    return rows, a


def fade(rows):
    print("\n== Fikir 4 — kalıcı kaybedenin TERSİ (walk-forward: yalnız bu işlemden ÖNCE kapanmış işlemler)")
    by = defaultdict(list)
    for r in sorted(rows, key=lambda x: x["ts"]):
        by[r["trader_id"]].append(r)
    for min_n, esik in ((10, -0.05), (10, -0.10), (20, -0.05), (20, -0.10)):
        sec = []
        for lst in by.values():
            cik = sorted((x["cikis_ts"], x["y"]) for x in lst)
            ts_c = [t for t, _ in cik]
            for r in lst:
                k = bisect.bisect_left(ts_c, r["ts"])
                gecmis = [y for _, y in cik[:k]]
                if len(gecmis) >= min_n and ort(gecmis) < esik:
                    sec.append(r)
        if len(sec) < 30:
            print(f"  geçmiş ≥{min_n} işlem, ort < %{esik*100:.0f}: n {len(sec)} (yetersiz)")
            continue
        tr = len({r["trader_id"] for r in sec})
        y = ort([r["y"] for r in sec])
        ters = [-r["y"] - 2 * MALIYET for r in sec]
        g = defaultdict(list)
        for r in sec:
            g[r["trader_id"]].append(-r["y"] - 2 * MALIYET)
        # trader kümeli bootstrap (aynı trader'ın işlemleri bağımsız değil)
        lo, hi = kume_bs([dict(mint=r["trader_id"], v=-r["y"] - 2 * MALIYET) for r in sec], lambda r: r["v"])
        print(f"  geçmiş ≥{min_n} işlem, ort < %{esik*100:.0f}: n {len(sec):5d} ({tr} trader)  takip %{y*100:+.2f}"
              f"  TERS ≈ %{ort(ters)*100:+.2f} [{lo*100:+.1f},{hi*100:+.1f}]  kazanma %{sum(v > 0 for v in ters)/len(ters)*100:.0f}")


def rejim(rows, a):
    print("\n== Fikir 5 — funding / OI / BTC rejimi (girişteki değer)")
    ctx = defaultdict(list)
    for ts, coin, fnd, oi in a.execute("SELECT ts, coin, funding, oi FROM v1e_hl_ctx ORDER BY ts"):
        ctx[coin].append((ts, fnd, oi))
    zt = {k: [x[0] for x in v] for k, v in ctx.items()}
    btc = [(t / 1000 if t > 1e11 else t, cc) for t, cc in a.execute("SELECT ts, c FROM hl_mum WHERE coin='BTC' ORDER BY ts")]
    bt = [t for t, _ in btc]
    for r in rows:
        r["fnd"] = r["oi_deg"] = r["btc4"] = None
        if r["coin"] in ctx:
            z = zt[r["coin"]]
            i = bisect.bisect_right(z, r["ts"]) - 1
            if i >= 0 and r["ts"] - z[i] < 900:
                r["fnd"] = ctx[r["coin"]][i][1]
                j = bisect.bisect_right(z, r["ts"] - 3600) - 1
                if j >= 0 and ctx[r["coin"]][j][2]:
                    r["oi_deg"] = ctx[r["coin"]][i][2] / ctx[r["coin"]][j][2] - 1
        i = bisect.bisect_right(bt, r["ts"]) - 1
        j = bisect.bisect_right(bt, r["ts"] - 4 * 3600) - 1
        if i >= 0 and j >= 0 and r["ts"] - bt[i] < 1800:
            r["btc4"] = btc[i][1] / btc[j][1] - 1
    yonlu = [r for r in rows if r["yon"] in ("long", "short")]
    print(f"  coin/yön eşlenen {len(yonlu)}/{len(rows)}; funding bilinen {sum(r['fnd'] is not None for r in yonlu)}"
          f" (hl_ctx yalnız 10-15..10-19); BTC 4 sa bilinen {sum(r['btc4'] is not None for r in yonlu)}")

    def g(ad, f):
        v = [r for r in yonlu if f(r)]
        if len(v) < 30:
            print(f"  {ad:44s} n {len(v)} (yetersiz)")
            return
        lo, hi = kume_bs([dict(mint=r["coin"], v=r["y"]) for r in v], lambda r: r["v"])
        print(f"  {ad:44s} n {len(v):5d}  ort %{ort([r['y'] for r in v])*100:+6.2f} [{lo*100:+.1f},{hi*100:+.1f}]"
              f"  coin {len({r['coin'] for r in v})}")
    g("tümü (yönü bilinen)", lambda r: True)
    g("long", lambda r: r["yon"] == "long")
    g("short", lambda r: r["yon"] == "short")
    # funding yönü: kalabalık tarafa girmek (long & funding>0 yüksek) vs karşı taraf
    fv = sorted(r["fnd"] for r in yonlu if r["fnd"] is not None)
    if len(fv) > 50:
        yuk = fv[int(len(fv) * .8)]
        g(f"kalabalık tarafa (long & fnd≥p80 {yuk:.2e} | short & fnd≤0)", lambda r: r["fnd"] is not None and (
            (r["yon"] == "long" and r["fnd"] >= yuk) or (r["yon"] == "short" and r["fnd"] <= 0)))
        g("kalabalığa karşı (short & fnd≥p80 | long & fnd≤0)", lambda r: r["fnd"] is not None and (
            (r["yon"] == "short" and r["fnd"] >= yuk) or (r["yon"] == "long" and r["fnd"] <= 0)))
    g("OI son 1 sa ↑ >%2 yönünde", lambda r: r["oi_deg"] is not None and r["oi_deg"] > 0.02)
    g("OI son 1 sa ↓ <−%2", lambda r: r["oi_deg"] is not None and r["oi_deg"] < -0.02)
    g("BTC 4 sa ↑ >%1 & long", lambda r: r["btc4"] is not None and r["btc4"] > 0.01 and r["yon"] == "long")
    g("BTC 4 sa ↓ <−%1 & long", lambda r: r["btc4"] is not None and r["btc4"] < -0.01 and r["yon"] == "long")
    g("BTC 4 sa ↑ >%1 & short", lambda r: r["btc4"] is not None and r["btc4"] > 0.01 and r["yon"] == "short")
    g("BTC 4 sa ↓ <−%1 & short", lambda r: r["btc4"] is not None and r["btc4"] < -0.01 and r["yon"] == "short")
    g("BTC yatay (|4 sa| ≤ %1)", lambda r: r["btc4"] is not None and abs(r["btc4"]) <= 0.01)
    g("trend yönünde (BTC4>%1 long | <−%1 short)", lambda r: r["btc4"] is not None and (
        (r["btc4"] > 0.01 and r["yon"] == "long") or (r["btc4"] < -0.01 and r["yon"] == "short")))
    g("trende karşı", lambda r: r["btc4"] is not None and (
        (r["btc4"] > 0.01 and r["yon"] == "short") or (r["btc4"] < -0.01 and r["yon"] == "long")))


def main():
    rows, a = yukle()
    print(f"kaldıraç 'ana' (ileri test öncesi): n {len(rows)}, ort %{ort([r['y'] for r in rows])*100:+.2f}, "
          f"geçmiş {sum(r['kaynak']=='gecmis' for r in rows)}, v2 {sum(r['kaynak']=='v2' for r in rows)}")
    fade(rows)
    rejim(rows, a)


if __name__ == "__main__":
    main()
