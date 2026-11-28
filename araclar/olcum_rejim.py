"""Rejime göre kural: geçmişe dönük test (spot + kaldıraç). Salt okunur. 21 Kas (kullanıcı).
Rejim göstergeleri YALNIZ işlem anından önceki veriden: BTC / SOL son 24 sa (HL saatlik mum), BTC son 72 sa, spot strateji ivmesi
(son 24 sa'te KAPANMIŞ kural büyüklüğü gerçek teklif gölgelerinin ortalaması, en az 5).
Doğrulama: kova eşikleri ve 'hangi rejimde dur / ters yönü atla' kararı İLK YARIDA seçilir, İKİNCİ YARIDA sınanır.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_rejim.py
"""
from __future__ import annotations

import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

from olcum_secim_btc import turlar_yonlu  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.kaldirac.secim import YONLER  # noqa: E402

SA = 3600


def mum(coin: str, bas: float, son: float) -> tuple[list[float], list[float]]:
    ts, px = [], []
    t = int(bas * 1000)
    while t < son * 1000:
        g = json.dumps({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": t,
                                                         "endTime": min(int(son * 1000), t + 4000 * SA * 1000)}}).encode()
        d = json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", data=g,
                                                                    headers={"Content-Type": "application/json"}), timeout=30))
        if not d:
            break
        ts += [m["t"] / 1000 + SA for m in d]          # kapanış anı
        px += [float(m["c"]) for m in d]
        t = int(d[-1]["t"]) + SA * 1000
    return ts, px


def degisim(seri, t: float, saat: float) -> float | None:
    ts, px = seri
    i = bisect.bisect_right(ts, t) - 1
    j = bisect.bisect_right(ts, t - saat * SA) - 1
    return (px[i] / px[j] - 1) if i >= 0 and j >= 0 and px[j] else None


def istat(v: list[float], tok: list[str] | None = None) -> str:
    if not v:
        return "n=0"
    s = f"n={len(v):4d} ort {st.fmean(v) * 100:+6.2f}% en iyi hariç {st.fmean(sorted(v)[:-1]) * 100 if len(v) > 1 else 0:+6.2f}%"
    if tok and len(v) >= 10:
        g: dict = {}
        for x, k in zip(v, tok):
            g.setdefault(k, []).append(x)
        ks = list(g)
        bs = sorted(st.fmean([y for k in random.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(1000))
        s += f" GA[{bs[25] * 100:+.2f}, {bs[975] * 100:+.2f}] tok {len(ks)}"
    return s


def kova_tablo(baslik: str, R: list[dict], gost: str, deger: str, sinir: list[float]) -> None:
    R = [r for r in R if r.get(gost) is not None]
    if not R:
        return
    R.sort(key=lambda r: r["t"])
    orta = R[len(R) // 2]["t"]
    print(f"\n  {baslik} · gösterge {gost}")

    def ad(x):
        for i, b in enumerate(sinir):
            if x < b:
                return f"< {b * 100:+.0f}%" if i == 0 else f"{sinir[i - 1] * 100:+.0f}%..{b * 100:+.0f}%"
        return f"≥ {sinir[-1] * 100:+.0f}%"
    G: dict = {}
    for r in R:
        G.setdefault(ad(r[gost]), []).append(r)
    for k in sorted(G, key=lambda k: min(r[gost] for r in G[k])):
        L = G[k]
        h1 = [r[deger] for r in L if r["t"] < orta]
        h2 = [r[deger] for r in L if r["t"] >= orta]
        print(f"    {k:14s} {istat([r[deger] for r in L], [r['tok'] for r in L])} · H1 {st.fmean(h1) * 100 if h1 else 0:+.2f} (n{len(h1)})"
              f" / H2 {st.fmean(h2) * 100 if h2 else 0:+.2f} (n{len(h2)})")


def yari_secimi(baslik: str, R: list[dict], gost: str, deger: str) -> None:
    """İlk yarıda gösterge eşiğini seç (girme / atla kuralı ortalamayı en çok artıran eşik, en az %20 örnek kalsın), ikinci yarıda sına."""
    R = sorted([r for r in R if r.get(gost) is not None], key=lambda r: r["t"])
    if len(R) < 60:
        return
    h1, h2 = R[: len(R) // 2], R[len(R) // 2:]
    adaylar = sorted({round(r[gost], 4) for r in h1})
    en = None
    for e in adaylar[len(adaylar) // 10: -len(adaylar) // 10 or None: max(1, len(adaylar) // 40)]:
        for yon in (1, -1):                              # yon=1: gösterge ≥ e iken gir ; -1: gösterge < e iken gir
            kalan = [r[deger] for r in h1 if (r[gost] >= e) == (yon == 1)]
            if len(kalan) < 0.2 * len(h1):
                continue
            kaz = sum(kalan) - sum(r[deger] for r in h1)  # toplam K/Z farkı (işlem sayısı düşüşü dahil)
            if en is None or kaz > en[0]:
                en = (kaz, e, yon)
    if not en:
        return
    _, e, yon = en
    f = lambda r: (r[gost] >= e) == (yon == 1)  # noqa: E731
    t1 = [r[deger] for r in h1 if f(r)]
    t2 = [r[deger] for r in h2 if f(r)]
    print(f"    [{baslik}] 1. yarıda seçilen kural: {gost} {'≥' if yon == 1 else '<'} {e * 100:+.2f}% iken gir")
    print(f"      1. yarı: hepsi toplam {sum(r[deger] for r in h1) * 100:+.1f} puan (n{len(h1)}) -> kuralla {sum(t1) * 100:+.1f} (n{len(t1)})")
    print(f"      2. yarı: hepsi toplam {sum(r[deger] for r in h2) * 100:+.1f} puan (n{len(h2)}) -> kuralla {sum(t2) * 100:+.1f} (n{len(t2)})"
          f"  {'ÖNDE' if sum(t2) > sum(r[deger] for r in h2) else 'GERİDE'}")


def main() -> int:
    now = time.time()
    bas = now - 32 * 86400
    print("mumlar alınıyor…", flush=True)
    BTC, SOL = mum("BTC", bas - 4 * 86400, now), mum("SOL", bas - 4 * 86400, now)
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row

    # ---------------- SPOT
    S = []
    for r in c.execute("SELECT l.pozisyon_id pid, l.sonuc, l.acilis_ts, l.cikis_ts, p.varlik, p.durum_json, s.usd FROM lab_sonuc l"
                       " JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol='kopya'"
                       " AND l.sonuc IS NOT NULL AND l.kaynak='v2' AND l.acilis_ts>=?", (bas,)):
        dj = json.loads(r["durum_json"] or "{}")
        lik = float(dj.get("lik") or 0)
        if (r["usd"] or 0) < 3000 or lik < 30000 or dj.get("kontrol"):
            continue
        oz = dj.get("oz") or {}
        p_, m, y = oz.get("puan"), oz.get("m"), oz.get("yas")
        S.append({"pid": r["pid"], "s": max(-1.0, min(10.0, r["sonuc"])), "t": r["acilis_ts"], "c": r["cikis_ts"] or r["acilis_ts"],
                  "tok": r["varlik"], "suz": (p_ is None or p_ >= 45) and (m is None or m > 0) and lik <= 1e6 and (y is None or y >= 168)})
    S.sort(key=lambda r: r["c"])
    cik = [r["c"] for r in S]
    for r in S:
        r["btc24"], r["sol24"] = degisim(BTC, r["t"], 24), degisim(SOL, r["t"], 24)
        i, j = bisect.bisect_left(cik, r["t"] - 24 * SA), bisect.bisect_left(cik, r["t"])
        onceki = [S[k]["s"] for k in range(i, j)]
        r["ivme"] = st.fmean(onceki) if len(onceki) >= 5 else None
    F = [r for r in S if r["suz"]]
    print(f"\n==================== SPOT · gerçek teklif gölgesi (kural büyüklüğü) · {len(S)} gölge, süzgeçten geçen {len(F)}")
    for ad, R in (("süzgeçten geçen (masanın girdiği küme)", F), ("kural büyüklüğü tümü", S)):
        print(f"\n -- {ad}")
        kova_tablo("SOL 24 sa", R, "sol24", "s", [-0.05, 0, 0.05])
        kova_tablo("BTC 24 sa", R, "btc24", "s", [-0.03, 0, 0.03])
        kova_tablo("strateji ivmesi (son 24 sa kapanan gölgeler ort.)", R, "ivme", "s", [-0.10, -0.03, 0.03])
        for g in ("sol24", "btc24", "ivme"):
            yari_secimi(f"spot {ad[:12]} · {g}", R, g, "s")

    # spot çıkış: tp_erken − ana farkı rejime göre (aynı gölge)
    K: dict = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc, acilis_ts FROM lab_sonuc WHERE taraf='spot' AND kol IN ('ana','tp_erken')"
                       " AND sonuc IS NOT NULL AND kaynak='v2' AND acilis_ts>=?", (now - 6 * 86400,)):
        K.setdefault(r[0], {})[r[1]] = (max(-1.0, min(10.0, r[2])), r[3])
    E = []
    ivme = {r["pid"]: r["ivme"] for r in S}
    for pid, v in K.items():
        if "ana" in v and "tp_erken" in v:
            t = v["ana"][1]
            E.append({"s": v["tp_erken"][0] - v["ana"][0], "t": t, "tok": str(pid), "sol24": degisim(SOL, t, 24),
                      "btc24": degisim(BTC, t, 24), "ivme": ivme.get(pid)})
    print(f"\n -- spot çıkış: tp_erken − ana (aynı gölge, 16 Kas+ temiz pencere) · n={len(E)}")
    kova_tablo("tp_erken farkı · SOL 24 sa", E, "sol24", "s", [-0.05, 0, 0.05])
    kova_tablo("tp_erken farkı · BTC 24 sa", E, "btc24", "s", [-0.03, 0, 0.03])

    # ---------------- KALDIRAÇ: ileriye dönük seçilen trader'ların altcoin turları
    A = Ayar(KOK / "settings.json")
    k = A["kaldirac"]
    pen, n_min, hold, esik, haric = float(k["secim_gun"]), int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]), float(k["secim_min_ort"]), set(k["secim_haric"])
    adres = [r[0].lower() for r in c.execute("SELECT kimlik FROM trader WHERE taraf='kaldirac' AND durum IN ('izleniyor','aday','oda','deneme','elendi')"
                                              " AND kimlik IS NOT NULL")]
    c.close()
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    T = {}
    for ad in adres:
        rows = ar.execute(f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
                          " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'", (ad, int((bas - pen * 86400) * 1000), *YONLER)).fetchall()
        T[ad] = turlar_yonlu([tuple(x) for x in rows])
    ar.close()
    kir = lambda v: max(-0.1, min(0.1, v))  # noqa: E731
    L = []
    gun = int((now - bas) / 86400)
    for g in range(gun):
        G0 = (now - gun * 86400 + g * 86400) * 1000
        for ad, tt in T.items():
            onc = [x for x in tt if G0 - pen * 86400 * 1000 <= x["t1"] < G0]
            if len(onc) < n_min or st.median(x["h"] for x in onc) < hold or st.fmean(kir(x["r"]) for x in onc) <= esik:
                continue
            for x in tt:
                if G0 <= x["t0"] < G0 + 86400 * 1000 and x["c"] not in haric:
                    t = x["t0"] / 1000
                    b24, b72 = degisim(BTC, t, 24), degisim(BTC, t, 72)
                    L.append({"s": kir(x["r"]), "t": t, "tok": x["c"], "d": x["d"], "btc24": b24, "btc72": b72,
                              "btc24_yon": None if b24 is None else b24 * x["d"], "btc72_yon": None if b72 is None else b72 * x["d"]})
    print(f"\n==================== KALDIRAÇ · ileriye dönük seçilen trader'ların altcoin turları · {len(L)} tur (kaldıraçsız, ±%10)")
    for yon_ad, f in (("LONG", lambda r: r["d"] > 0), ("SHORT", lambda r: r["d"] < 0)):
        R = [r for r in L if f(r)]
        print(f"\n -- {yon_ad} (n={len(R)})")
        kova_tablo("BTC 24 sa", R, "btc24", "s", [-0.03, -0.01, 0.01, 0.03])
        kova_tablo("BTC 72 sa", R, "btc72", "s", [-0.05, -0.02, 0.02, 0.05])
    print("\n -- işlem yönüyle aynı yöndeki BTC trendi (+ = trendle aynı yön, − = trende karşı)")
    kova_tablo("BTC 24 sa × yön", L, "btc24_yon", "s", [-0.02, 0, 0.02])
    kova_tablo("BTC 72 sa × yön", L, "btc72_yon", "s", [-0.04, 0, 0.04])
    yari_secimi("kaldıraç · trende karşı işlemi atla (24 sa)", L, "btc24_yon", "s")
    yari_secimi("kaldıraç · trende karşı işlemi atla (72 sa)", L, "btc72_yon", "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
