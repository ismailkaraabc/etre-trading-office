"""10 fikir geriye dönük ölçüm (24 Eki, kullanıcı: 1,2,4-10 denensin; 3 hayır).

YALNIZ ileri test penceresi (10-24 05:30) ÖNCESİ veri kullanılır — buyuk_alim_v1 kirlenmesin.
Spot kaynak: arsiv.db v1 lab'ı (12 804 gölge, sinyal özellikleriyle) — sonuç kolu 'cl' (v2 'ana'nın atası, maliyetli) + 'follow'.
  K = keşif yarısı, D = doğrulama yarısı (bölme: verinin medyan zamanı; v1 lab 10-13..10-19). Bir koşul ancak İKİSİNDE de tabanı geçerse "aday".
Güven aralığı token (mint) kümeli bootstrap: aynı tokena giren trader'ların sonuçları bağımsız değil.
Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/fikir_analiz.py [--json cikti.json]
"""
from __future__ import annotations

import bisect
import json
import random
import sqlite3
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
ARSIV = KOK / "veri" / "arsiv.db"
BOLME = 0.0                                          # main(): medyan açılış zamanı
SON = datetime(2026, 10, 24, 5, 30).timestamp()      # ileri test başlangıcı: sonrası ASLA okunmaz


def cl(x):
    return max(-1.0, min(3.0, x))


def ort(v):
    return st.mean(v) if v else float("nan")


def kume_bs(satirlar, deger, n=600, tohum=24):
    """Token kümeli bootstrap: ortalamanın %90 aralığı."""
    g = defaultdict(list)
    for r in satirlar:
        g[r["mint"]].append(deger(r))
    kl = list(g.values())
    if len(kl) < 5:
        return float("nan"), float("nan")
    rnd = random.Random(tohum)
    out = []
    for _ in range(n):
        s = c = 0
        for _ in range(len(kl)):
            k = kl[rnd.randrange(len(kl))]
            s += sum(k)
            c += len(k)
        out.append(s / c)
    out.sort()
    return out[int(n * .05)], out[int(n * .95)]


def yukle():
    a = sqlite3.connect(ARSIV)
    a.row_factory = sqlite3.Row
    arms = defaultdict(dict)
    for r in a.execute("SELECT pid, arm, ret FROM v1_lab_arms WHERE done=1 AND arm IN ('cl','follow','t2') AND ret IS NOT NULL"):
        arms[r["pid"]][r["arm"]] = r["ret"]
    rows = []
    for r in a.execute("""SELECT p.id pid, p.trader_id, p.mint, p.opened_ts ts, s.usd, s.liq, s.mcap, s.holders, s.age_min,
                                 s.organic, s.top_pct, s.pc5m, s.bs5m, s.launchpad, s.is_sus, s.mint_auth_off, s.verified, s.chase_pct
                          FROM v1_positions p JOIN v1_signals s ON s.id = p.signal_id WHERE p.book='lab' AND p.opened_ts < ?""",
                       (SON,)):
        ar = arms.get(r["pid"])
        if not ar or "cl" not in ar:
            continue
        d = dict(r)
        d["y"] = cl(ar["cl"])
        d["yf"] = cl(ar.get("follow", ar["cl"]))
        rows.append(d)
    # tüm izlenen trader alımları (konsensüs + kümeleme için): ilk alım (trader, mint)
    alim = defaultdict(list)          # mint -> [(ts, trader)]
    gor = set()
    for r in a.execute("SELECT ts, trader_id, mint FROM v1_signals WHERE side='buy' AND ts < ? ORDER BY ts", (SON,)):
        k = (r["trader_id"], r["mint"])
        if k in gor:
            continue
        gor.add(k)
        alim[r["mint"]].append((r["ts"], r["trader_id"]))
    return rows, alim


def kumeler(alim, pencere=15, esik=3):
    """Fikir 6: aynı tokena <=15 sn arayla en az 3 kez birlikte giren cüzdan çiftleri -> birleşik küme (union-find)."""
    ortak = defaultdict(int)
    for lst in alim.values():
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                if lst[j][0] - lst[i][0] > pencere:
                    break
                a, b = sorted((lst[i][1], lst[j][1]))
                if a != b:
                    ortak[(a, b)] += 1
    ata = {}

    def bul(x):
        while ata.get(x, x) != x:
            ata[x] = ata.get(ata[x], ata[x])
            x = ata[x]
        return x
    ciftler = [k for k, v in ortak.items() if v >= esik]
    for a, b in ciftler:
        ra, rb = bul(a), bul(b)
        if ra != rb:
            ata[ra] = rb
    return bul, ciftler


def ozellik_ekle(rows, alim, bul):
    # fikir 1 (konsensüs) + 6 (kümeli konsensüs): bu alımdan ÖNCEKİ 30 dk'da aynı tokena giren BAŞKA trader sayısı
    zaman = {m: [t for t, _ in v] for m, v in alim.items()}
    for r in rows:
        lst = alim.get(r["mint"], [])
        z = zaman.get(r["mint"], [])
        i = bisect.bisect_left(z, r["ts"] - 1800)
        j = bisect.bisect_right(z, r["ts"])
        once = [tr for t, tr in lst[i:j] if tr != r["trader_id"]]
        r["kons"] = len(set(once))
        r["kons_kume"] = len({bul(x) for x in once} - {bul(r["trader_id"])})
        r["kumede"] = 1 if bul(r["trader_id"]) != r["trader_id"] or any(bul(x) == bul(r["trader_id"]) for x in [r["trader_id"]]) else 0
    # fikir 10 (ısınma): trader'ın bu girişten önce KAPANMIŞ son 5 lab sonucu (cl). Kapanış yok -> açılış+4 sa varsayımı yok:
    # v1_lab_arms exit_ts kullanılamadığından güvenli taraf: açılışı >=24 sa önce olanlar (lab gölgeleri <24 sa'te kapanır)
    gecmis = defaultdict(list)
    for r in sorted(rows, key=lambda x: x["ts"]):
        gecmis[r["trader_id"]].append((r["ts"], r["y"]))
    for r in rows:
        g = [y for t, y in gecmis[r["trader_id"]] if t < r["ts"] - 86400][-5:]
        r["isinma"] = ort(g) if len(g) >= 3 else None
        r["isinma_n"] = len(g)


def kova_rapor(ad, rows, anahtar, sinirlar=None, etiketler=None, kategorik=False):
    """K ve D yarılarında kova ortalaması (taban farkı), birleşik kümeli %90 aralık."""
    v = [r for r in rows if anahtar(r) is not None]
    if not v:
        return []
    if kategorik:
        kova = lambda x: str(anahtar(x))  # noqa: E731
        adlar = sorted({kova(r) for r in v})
    else:
        if sinirlar is None:
            xs = sorted(anahtar(r) for r in v)
            sinirlar = [xs[int(len(xs) * q)] for q in (.2, .4, .6, .8)]
        adlar = etiketler or ([f"≤{sinirlar[0]:.3g}"] + [f"{sinirlar[i]:.3g}–{sinirlar[i+1]:.3g}" for i in range(len(sinirlar) - 1)]
                              + [f">{sinirlar[-1]:.3g}"])
        kova = lambda x: adlar[bisect.bisect_left(sinirlar, anahtar(x))]  # noqa: E731
    tabK = ort([r["y"] for r in v if r["ts"] < BOLME])
    tabD = ort([r["y"] for r in v if r["ts"] >= BOLME])
    out = []
    print(f"\n== {ad}  (n {len(v)}; taban K %{tabK*100:+.2f}, D %{tabD*100:+.2f})")
    for k in adlar:
        g = [r for r in v if kova(r) == k]
        if len(g) < 40:
            continue
        gK = [r["y"] for r in g if r["ts"] < BOLME]
        gD = [r["y"] for r in g if r["ts"] >= BOLME]
        lo, hi = kume_bs(g, lambda r: r["y"])
        fK, fD = ort(gK) - tabK, ort(gD) - tabD
        aday = len(gK) >= 30 and len(gD) >= 30 and fK > 0.01 and fD > 0.01
        print(f"  {k:>16s}  n{len(g):5d}  ort %{ort([r['y'] for r in g])*100:+6.2f} [{lo*100:+.1f},{hi*100:+.1f}]"
              f"  follow %{ort([r['yf'] for r in g])*100:+6.2f}  | K n{len(gK):4d} fark {fK*100:+5.1f}  D n{len(gD):4d} fark {fD*100:+5.1f}"
              f"{'  <- ADAY' if aday else ''}")
        out.append(dict(kova=k, n=len(g), ort=ort([r["y"] for r in g]), lo=lo, hi=hi, fK=fK, fD=fD, aday=aday))
    return out


def main():
    global BOLME
    rows, alim = yukle()
    BOLME = st.median(r["ts"] for r in rows)
    print("bölme:", datetime.fromtimestamp(BOLME).strftime("%m-%d %H:%M"),
          "| aralık", datetime.fromtimestamp(min(r["ts"] for r in rows)).strftime("%m-%d"), "–",
          datetime.fromtimestamp(max(r["ts"] for r in rows)).strftime("%m-%d"))
    bul, ciftler = kumeler(alim)
    ozellik_ekle(rows, alim, bul)
    hepsi = [r["y"] for r in rows]
    lo, hi = kume_bs(rows, lambda r: r["y"])
    print(f"v1 lab gölgeleri: n {len(rows)}, 'cl' ort %{ort(hepsi)*100:+.2f} [{lo*100:+.1f},{hi*100:+.1f}], "
          f"follow %{ort([r['yf'] for r in rows])*100:+.2f}, kazanma %{sum(y > 0 for y in hepsi)/len(hepsi)*100:.1f}")
    kume_say = len({bul(t) for c in ciftler for t in c})
    print(f"Fikir 6: ≥3 kez ≤15 sn arayla birlikte giren {len(ciftler)} cüzdan çifti -> {kume_say} küme")
    R = {}
    R["1_konsensus"] = kova_rapor("Fikir 1 — konsensüs: önceki 30 dk'da aynı tokena giren BAŞKA izlenen trader", rows,
                                  lambda r: r["kons"], [0, 1, 3], ["0", "1", "2–3", "4+"])
    R["6_konsensus_kumeli"] = kova_rapor("Fikir 6 — kümeli konsensüs (aynı kişinin cüzdanları tek sayılır)", rows,
                                         lambda r: r["kons_kume"], [0, 1, 3], ["0", "1", "2–3", "4+"])
    R["2_mint_yetkisi"] = kova_rapor("Fikir 2a — mint yetkisi kapalı mı", rows, lambda r: r["mint_auth_off"], kategorik=True)
    R["2_top_pct"] = kova_rapor("Fikir 2b — ilk 10 sahibin payı (%)", rows, lambda r: r["top_pct"])
    R["2_holders"] = kova_rapor("Fikir 2c — sahip sayısı", rows, lambda r: r["holders"])
    R["2_organic"] = kova_rapor("Fikir 2d — organik skor", rows, lambda r: r["organic"])
    R["2_sus"] = kova_rapor("Fikir 2e — şüpheli işaretli", rows, lambda r: r["is_sus"], kategorik=True)
    R["2_launchpad"] = kova_rapor("Fikir 2f — launchpad", rows, lambda r: r["launchpad"] or "yok", kategorik=True)
    R["8_yas"] = kova_rapor("Fikir 8 — token yaşı (dk)", rows, lambda r: r["age_min"], [30, 240, 1440, 10080],
                            ["≤30dk", "30dk–4sa", "4sa–1g", "1g–7g", ">7g"])
    R["9_pc5m"] = kova_rapor("Fikir 9a — girişten önceki 5 dk fiyat değişimi (%)", rows, lambda r: r["pc5m"])
    R["9_bs5m"] = kova_rapor("Fikir 9b — 5 dk alım/satım dengesi", rows, lambda r: r["bs5m"])
    R["9_likidite"] = kova_rapor("Fikir 9c — likidite ($)", rows, lambda r: r["liq"])
    R["10_isinma"] = kova_rapor("Fikir 10 — trader'ın son 5 lab sonucu ortalaması (≥3, 24 sa önce kapanmış)", rows,
                                lambda r: r["isinma"], [-0.15, -0.05, 0.0, 0.05])
    # fikir 7: pozitif kova varsa Kelly kesri (f* = ortalama / varyans, yarım Kelly önerilir)
    print("\n== Fikir 7 — kova bazlı boyut (yarım Kelly), yalnız iki yarıda da tabanı geçen kovalar:")
    adaylar = [(k, x) for k, v in R.items() for x in v if x["aday"]]
    if not adaylar:
        print("  aday kova yok")
    for k, x in adaylar:
        tag = "POZİTİF" if x["lo"] > 0 else ("taban üstü ama negatif" if x["ort"] < 0 else "pozitif ama aralık 0'ı içeriyor")
        print(f"  {k:22s} {x['kova']:>14s} n{x['n']:5d} ort %{x['ort']*100:+.2f} [{x['lo']*100:+.1f},{x['hi']*100:+.1f}] -> {tag}")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
