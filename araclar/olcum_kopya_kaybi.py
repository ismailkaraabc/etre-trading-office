"""Kaldıraç kopyalama kaybı: trader'ın kendi işlemi -> bizim kopyamız arasında getiri nerede kayboluyor? Salt okunur.
21 Kas (kullanıcı: "Kopyalama kaybını ölç"). Hepsi KALDIRAÇSIZ fiyat getirisi (ücret + funding düşülmüş).

Zincir:  trader turu (kendi giriş/çıkış fiyatı)
   -> A) giriş gecikmesi: bizim lab girişimiz (tespit anının orta fiyatı) ile trader'ın giriş fiyatı farkı
   -> B) çıkış / takip farkı: saf ayna gölgesi (ayna_saf: trader kapatınca çık, ek kural yok) ile trader turu farkı (A hariç kalan)
   -> C) bizim kurallar: canli gölgesi (%10 fiyat stopu, 48 sa) − ayna_saf, AYNI gölgelerde
   -> D) yürütme: gerçek işlem − aynı sinyalin canli gölgesi
Eşleme: lab gölgesi (trader, coin, yön) ↔ trader'ın hl_dolum turu: tur başlangıcı gölge açılışından önceki 15 dk içinde.
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_kopya_kaybi.py [--gun 14]
"""
from __future__ import annotations

import argparse
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

from olcum_secim_btc import turlar_yonlu  # noqa: E402
from etre2.kaldirac.secim import YONLER  # noqa: E402

KIR = lambda v: max(-0.5, min(0.5, v))  # noqa: E731


def ozet(ad: str, xs: list[tuple[float, float, str]], orta: float) -> None:
    """xs: (değer, zaman, coin)."""
    if len(xs) < 5:
        print(f"  {ad:44s} n={len(xs)}")
        return
    v = [x[0] for x in xs]
    h1 = [x[0] for x in xs if x[1] < orta]
    h2 = [x[0] for x in xs if x[1] >= orta]
    g: dict = {}
    for x in xs:
        g.setdefault(x[2], []).append(x[0])
    ks = list(g)
    bs = sorted(st.fmean([y for k in random.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(1000))
    print(f"  {ad:44s} n={len(v):5d} coin={len(ks):3d} ort={st.fmean(v) * 100:+7.3f}% (H1 {st.fmean(h1) * 100 if h1 else 0:+.3f} / "
          f"H2 {st.fmean(h2) * 100 if h2 else 0:+.3f}) GA[{bs[25] * 100:+.3f}, {bs[975] * 100:+.3f}]")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=14)
    a = ap.parse_args()
    now = time.time()
    bas = now - a.gun * 86400
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    G = [dict(r) for r in c.execute(
        "SELECT p.id, p.trader_id, lower(t.kimlik) ad, p.varlik coin, p.yon, p.acilis_ts, p.giris_fiyat, p.trader_fiyat, p.kaldirac,"
        " p.sinyal_id, p.gecikme_sn FROM pozisyon p JOIN trader t ON t.id=p.trader_id WHERE p.taraf='kaldirac' AND p.defter='lab'"
        " AND p.acilis_ts>=?", (bas,))]
    kol: dict = {}
    neden: dict = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc, neden FROM lab_sonuc WHERE taraf='kaldirac' AND sonuc IS NOT NULL AND acilis_ts>=?"
                       " AND kol IN ('ayna_saf','canli')", (bas,)):
        kol.setdefault(r[0], {})[r[1]] = r[2]
        if r[1] == "ayna_saf":
            neden[r[0]] = r[3]
    sec = set()
    m = c.execute("SELECT v FROM meta WHERE k='kal_secim_son'").fetchone()
    if m:
        import json
        sec = set(json.loads(m[0]).get("secilen") or [])
    print(f"lab gölgesi {len(G)} · ayna_saf/canli sonucu olan {sum(1 for g in G if g['id'] in kol)} · şimdiki seçili {len(sec)}")

    # trader turları
    ar = sqlite3.connect(f"file:{KOK / 'veri' / 'arsiv.db'}?mode=ro", uri=True)
    yer = ",".join("?" * len(YONLER))
    tur: dict = {}
    for ad in {g["ad"] for g in G if g["id"] in kol}:
        rows = ar.execute(f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
                          " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'",
                          (ad, int((bas - 86400) * 1000), *YONLER)).fetchall()
        for x in turlar_yonlu([tuple(y) for y in rows]):
            x["p0"] = None
            tur.setdefault((ad, x["c"], x["d"]), []).append(x)
        # giriş fiyatı (ilk dolum) gerekli: turlar_yonlu p0'ı dışarı vermiyor -> ilk dolumdan bul
        ilk: dict = {}
        for ts, _, coin, px, sz, yon, sp in sorted(rows, key=lambda r: (r[0], int(r[1]))):
            if abs(sp or 0) < 1e-9:
                ilk[(coin, ts)] = px
        for (aa, cc, dd), L in list(tur.items()):
            if aa != ad:
                continue
            for x in L:
                x["p0"] = ilk.get((cc, x["t0"]))
    ar.close()

    A, B, Tr, Ay, Cl, Cm = [], [], [], [], [], []
    BN: dict = {}
    esles = 0
    for g in G:
        k = kol.get(g["id"])
        if not k or "ayna_saf" not in k:
            continue
        d = 1 if g["yon"] == "long" else -1
        L = [x for x in tur.get((g["ad"], g["coin"], d), []) if 0 <= g["acilis_ts"] * 1000 - x["t0"] <= 15 * 60_000]
        if not L:
            continue
        x = min(L, key=lambda y: g["acilis_ts"] * 1000 - y["t0"])
        if not x.get("p0") or not g["giris_fiyat"]:
            continue
        esles += 1
        lev = max(1.0, g["kaldirac"] or 1)
        tr = KIR(x["r"])
        ay = KIR(k["ayna_saf"] / lev)
        gir = KIR(-d * (g["giris_fiyat"] / x["p0"] - 1))           # bizim geç girişin maliyeti (eksi = kayıp)
        t = g["acilis_ts"]
        s = g["ad"] in sec
        Tr.append((tr, t, g["coin"], s))
        Ay.append((ay, t, g["coin"], s))
        A.append((gir, t, g["coin"], s))
        B.append((ay - tr - gir, t, g["coin"], s))
        BN.setdefault(neden.get(g["id"]) or "?", []).append((ay - tr - gir, t, g["coin"], s, tr, ay, (g["acilis_ts"] * 1000 - x["t0"]) / 1000, x["h"]))
        if "canli" in k:
            cl = KIR(k["canli"] / lev)
            Cl.append((cl, t, g["coin"], s))
            Cm.append((cl - ay, t, g["coin"], s))
    print(f"trader turuyla eşleşen gölge: {esles}")
    tum = sorted(x[1] for x in Tr)
    orta = tum[len(tum) // 2] if tum else 0
    for baslik, f in (("TÜM izlenen trader'lar", lambda x: True), ("ŞİMDİ SEÇİLİ trader'lar", lambda x: x[3])):
        print(f"\n== {baslik} (kaldıraçsız fiyat getirisi, ±%50 kırpık)")
        sel = lambda L: [(x[0], x[1], x[2]) for x in L if f(x)]  # noqa: E731
        ozet("trader'ın kendi turu", sel(Tr), orta)
        ozet("A) giriş gecikmesi (bizim giriş − trader girişi)", sel(A), orta)
        ozet("B) çıkış / takip farkı (ayna − trader − A)", sel(B), orta)
        ozet("= saf ayna gölgesi (ayna_saf)", sel(Ay), orta)
        idx = {(x[1], x[2]) for x in Cl}
        ozet("   aynı gölgelerde ayna_saf (canli olanlar)", [(x[0], x[1], x[2]) for x in Ay if f(x) and (x[1], x[2]) in idx], orta)
        ozet("C) bizim kurallar (canli − ayna_saf)", sel(Cm), orta)
        ozet("= canlı kural gölgesi (canli)", sel(Cl), orta)

    print()
    print("== B'nin kırılımı: ayna_saf çıkış nedeni (tüm trader'lar)")
    for nd, L in sorted(BN.items(), key=lambda kv: -len(kv[1])):
        print(f"  {nd:16s} n={len(L):5d} B ort {st.fmean(x[0] for x in L) * 100:+.3f}% · trader {st.fmean(x[4] for x in L) * 100:+.3f}% ·"
              f" ayna {st.fmean(x[5] for x in L) * 100:+.3f}% · görme gecikmesi medyan {st.median(x[6] for x in L):.0f} sn ·"
              f" trader tutma medyan {st.median(x[7] for x in L):.1f} sa")
    print()
    print("== B: trader'ın tutma süresine göre (kısa işlemlerde sabit çıkış gecikmesi daha pahalı)")
    hep = [x for L in BN.values() for x in L]
    for a_, b_ in ((0, 0.25), (0.25, 1), (1, 4), (4, 24), (24, 1e9)):
        L = [x for x in hep if a_ <= x[7] < b_]
        if L:
            print(f"  tutma {a_:g}–{b_ if b_ < 1e9 else '∞'} sa  n={len(L):5d} B ort {st.fmean(x[0] for x in L) * 100:+.3f}% ·"
                  f" trader {st.fmean(x[4] for x in L) * 100:+.3f}% · ayna {st.fmean(x[5] for x in L) * 100:+.3f}%")

    # D) yürütme: gerçek işlem − aynı sinyalin canli gölgesi
    D = []
    for r in c.execute("SELECT p.sinyal_id, p.pnl, p.notional, p.maliyet, p.kaldirac, p.acilis_ts, p.varlik FROM pozisyon p WHERE p.taraf='kaldirac'"
                       " AND p.defter='ana' AND p.gercek=1 AND p.durum='kapali' AND p.acilis_ts>=?", (bas,)):
        if not r["sinyal_id"] or not r["maliyet"]:
            continue
        q = c.execute("SELECT l.sonuc, p.kaldirac FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id WHERE p.defter='lab' AND"
                      " p.sinyal_id=? AND l.kol='canli' AND l.sonuc IS NOT NULL", (r["sinyal_id"],)).fetchone()
        if q:
            gercek = KIR(r["pnl"] / r["maliyet"] / max(1.0, r["kaldirac"] or 1))
            D.append((gercek - KIR(q[0] / max(1.0, q[1] or 1)), r["acilis_ts"], r["varlik"]))
    print("\n== D) yürütme (gerçek işlem − aynı sinyalin canli gölgesi, kaldıraçsız)")
    ozet("gerçek − canli", D, st.median([x[1] for x in D]) if D else 0)
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
