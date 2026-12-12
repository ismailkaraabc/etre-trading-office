"""2 Ara (kullanıcı: "spotu bırakıp kaldıraca odaklanalım, gerekirse mum grafik okuma dahil edelim"): KALDIRAÇ SİNYALLERİNDE MUM
ÖZELLİKLERİ sonucu öngörüyor mu?

Veri: kaldıraç lab gölgeleri (her trader açılışı), kollar:
  - 'ayna_saf' (stop yok, trader kapatınca kapanır: SİNYALİN saf kalitesi);
  - 'ana' (canlı kural).
Fiyat getirisi = sonuc / gölge kaldıracı. Mumlar Hyperliquid candleSnapshot'tan (ücretsiz) çekilir, veri/kal_mum/ önbelleğine yazılır.
Özellikler giriş anından ÖNCE kapanmış mumlardan, işlem YÖNÜNE göre işaretli (+ = fiyat zaten işlem yönünde gidiyor):
  r15m, r1s, r4s, r24s (getiri) · ema1s (kapanış / EMA50(1s) − 1) · rsi15 (RSI14, 15 dk; yöne göre: short'ta 100 − RSI) ·
  atr1s (ATR14(1s) / fiyat) · aralik24 (24 sa aralığında konum, yöne göre) · btc4s (BTC 4 sa getirisi, yöne göre)
Test: ilk %60 zaman öğrenme, son %40 test; her özellik için öğrenmede seçilen üçte birlik dilimin testteki sonucu (iki yarı,
en iyi 3 coin hariç, coin sayısı). Kullanım: araclar/olcum_kal_mum.py [--gun 35] [--secili]"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import statistics as st
import time
from collections import defaultdict
from pathlib import Path

import httpx

KOK = Path(__file__).resolve().parent.parent
DB = KOK / "veri" / "etre2.db"
ONB = KOK / "veri" / "kal_mum"
URL = "https://api.hyperliquid.xyz/info"
ARALIK = {"15m": 900, "1h": 3600}


def mumlar(coin: str, aralik: str, bas: float, bit: float) -> list[tuple]:
    """[(t_acilis_sn, o, h, l, c)] — önbellekli (aynı coin/aralık dosyası, eksik uçlar çekilir)."""
    ONB.mkdir(parents=True, exist_ok=True)
    yol = ONB / f"{coin.replace('/', '_')}_{aralik}.json"
    d = {}
    if yol.exists():
        d = {int(k): v for k, v in json.loads(yol.read_text()).items()}
    if not d or min(d) > bas or max(d) < bit - 2 * ARALIK[aralik]:
        bas_ms = int(bas * 1000)
        while bas_ms < bit * 1000:
            for dene in range(4):
                try:
                    r = httpx.post(URL, json={"type": "candleSnapshot", "req": {"coin": coin, "interval": aralik, "startTime": bas_ms,
                                                                               "endTime": int(bit * 1000)}}, timeout=30)
                    j = r.json()
                    break
                except Exception:  # noqa: BLE001
                    time.sleep(2 + dene * 2)
            else:
                break
            if not isinstance(j, list) or not j:
                break
            for m in j:
                d[int(m["t"]) // 1000] = [float(m["o"]), float(m["h"]), float(m["l"]), float(m["c"])]
            son = max(int(m["t"]) for m in j)
            if son <= bas_ms:
                break
            bas_ms = son + ARALIK[aralik] * 1000
            time.sleep(0.25)
        yol.write_text(json.dumps(d))
    return sorted((t, *v) for t, v in d.items())


def kapanmis(L, t, aralik):
    """t anından önce KAPANMIŞ mumlar."""
    return [m for m in L if m[0] + ARALIK[aralik] <= t]


def ema(x, n):
    k = 2 / (n + 1)
    e = x[0]
    for v in x[1:]:
        e = v * k + e * (1 - k)
    return e


def rsi(c, n=14):
    if len(c) < n + 1:
        return None
    a = [max(0.0, c[i] - c[i - 1]) for i in range(len(c) - n, len(c))]
    b = [max(0.0, c[i - 1] - c[i]) for i in range(len(c) - n, len(c))]
    ga, gb = sum(a) / n, sum(b) / n
    return 100.0 if gb == 0 else 100 - 100 / (1 + ga / gb)


def ozellik(m15, m1h, btc1h, t, yon):
    s = 1 if yon == "long" else -1
    a = kapanmis(m15, t, "15m")[-120:]
    b = kapanmis(m1h, t, "1h")[-80:]
    bb = kapanmis(btc1h, t, "1h")[-6:]
    if len(a) < 20 or len(b) < 30:
        return None
    c15, c1 = [m[4] for m in a], [m[4] for m in b]
    px = c15[-1]
    tr = [max(m[2], b[i - 1][4]) - min(m[3], b[i - 1][4]) for i, m in enumerate(b) if i > 0][-14:]
    h24, l24 = max(m[2] for m in b[-24:]), min(m[3] for m in b[-24:])
    r = rsi(c15)
    o = {"r15m": s * (px / c15[-2] - 1), "r1s": s * (px / c15[-5] - 1), "r4s": s * (px / c1[-5] - 1),
         "r24s": s * (px / c1[-25] - 1) if len(c1) >= 25 else None, "ema1s": s * (px / ema(c1[-60:], 50) - 1),
         "rsi15": (r if s > 0 else 100 - r) if r is not None else None, "atr1s": (sum(tr) / len(tr)) / px if tr else None,
         "aralik24": ((px - l24) / (h24 - l24) if s > 0 else (h24 - px) / (h24 - l24)) if h24 > l24 else None,
         "btc4s": s * (bb[-1][4] / bb[-5][4] - 1) if len(bb) >= 5 else None}
    return o


def ozet(L, et=""):
    if len(L) < 15:
        return f"{et} n{len(L)}"
    s = [x["y"] for x in L]
    h = len(s) // 2
    cs = defaultdict(float)
    for x in L:
        cs[x["coin"]] += x["y"]
    en = sorted(cs, key=lambda k: cs[k], reverse=True)[:3]
    har = [x["y"] for x in L if x["coin"] not in en]
    return (f"{et} n{len(s):4}/{len(cs):3}c ort {st.mean(s):+.2%} yarılar {st.mean(s[:h]):+.2%}/{st.mean(s[h:]):+.2%} "
            f"3c hariç {st.mean(har) if har else 0:+.2%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=35)
    ap.add_argument("--secili", action="store_true", help="yalnız seçili trader gölgeleri")
    ap.add_argument("--kol", default="ayna_saf")
    a = ap.parse_args()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    t0 = time.time() - a.gun * 86400
    q = ("SELECT p.varlik coin, p.yon, p.acilis_ts t, p.kaldirac lev, l.sonuc FROM lab_sonuc l JOIN pozisyon p ON p.id = l.pozisyon_id"
         " WHERE l.taraf='kaldirac' AND l.kol=? AND p.acilis_ts>=? AND p.varlik NOT LIKE '#%'"
         + (" AND p.durum_json LIKE '%\"secili\": 1%'" if a.secili else "") + " ORDER BY p.acilis_ts")
    rows = c.execute(q, (a.kol, t0)).fetchall()
    print(f"kol '{a.kol}' · {'seçili' if a.secili else 'tüm'} gölgeler · {a.gun:g} gün · n{len(rows)}")
    coinler = sorted({r["coin"] for r in rows})
    bas, bit = t0 - 5 * 86400, time.time()
    M15, M1 = {}, {}
    btc = mumlar("BTC", "1h", bas, bit)
    for i, cn in enumerate(coinler):
        try:
            M15[cn], M1[cn] = mumlar(cn, "15m", bas, bit), mumlar(cn, "1h", bas, bit)
        except Exception as ex:  # noqa: BLE001
            print("mum alınamadı", cn, ex)
    X = []
    for r in rows:
        if r["coin"] not in M15:
            continue
        o = ozellik(M15[r["coin"]], M1[r["coin"]], btc, r["t"], r["yon"])
        if o is None:
            continue
        o.update(coin=r["coin"], t=r["t"], y=float(r["sonuc"]) / max(1.0, float(r["lev"] or 1)))
        X.append(o)
    print(f"özellik çıkarılan n{len(X)} · {len({x['coin'] for x in X})} coin")
    k = int(len(X) * 0.6)
    og, ts = X[:k], X[k:]
    print(ozet(og, "ÖĞRENME hepsi"))
    print(ozet(ts, "TEST    hepsi"))
    for oz in ("r15m", "r1s", "r4s", "r24s", "ema1s", "rsi15", "atr1s", "aralik24", "btc4s"):
        v = sorted(x[oz] for x in og if x.get(oz) is not None)
        if len(v) < 60:
            continue
        s1, s2 = v[len(v) // 3], v[2 * len(v) // 3]

        def dil(L, i):
            return [x for x in L if x.get(oz) is not None and (x[oz] < s1 if i == 0 else x[oz] >= s2 if i == 2 else s1 <= x[oz] < s2)]
        ogr_ort = [st.mean(y["y"] for y in dil(og, i)) if dil(og, i) else -9 for i in range(3)]
        en = max(range(3), key=lambda i: ogr_ort[i])
        print(f"\n{oz}: sınırlar {s1:+.4f} / {s2:+.4f} · öğrenme üçte birler " + " · ".join(f"{m:+.2%}" for m in ogr_ort)
              + f" -> seçilen {['alt', 'orta', 'üst'][en]}")
        for i in range(3):
            print("   ", ozet(dil(ts, i), f"TEST {['alt ', 'orta', 'üst '][i]}{' ←' if i == en else '  '}"))


if __name__ == "__main__":
    main()
