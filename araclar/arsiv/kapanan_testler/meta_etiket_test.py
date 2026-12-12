"""Meta-etiketleme (işlem seçimi) geriye dönük walk-forward testi — 29 Eki.

Ön kayıt: araclar/meta_etiket_v1_onkayit.json (ölçütler oradan; burada değiştirilmez).
Fikir: trader seçmek yerine her alım sinyalini, sinyal anında bilinen özelliklerle puanla; havuzun tamamından en iyi %20'yi seç.
Yalnız okur (etre2.db salt-okunur). Canlı sisteme dokunmaz.
Çalıştır:  .venv/Scripts/python.exe -X utf8 araclar/meta_etiket_test.py [--json cikti.json]
"""
from __future__ import annotations

import bisect
import json
import math
import sqlite3
import sys
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
DB = KOK / "veri" / "etre2.db"
BAS = datetime(2026, 10, 23, 19, 0).timestamp()      # temiz spot verisi
KOL = "zirve30"
ALFA = 50.0
TOHUM = 29


def kirp(x, a=-1.0, b=1.0):
    return max(a, min(b, x))


def yukle():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    golge = c.execute(
        """SELECT l.pozisyon_id, l.trader_id, l.sonuc, l.acilis_ts, l.cikis_ts, p.varlik, p.gecikme_sn, p.kayma_pct,
                  p.durum_json, p.sinyal_id, s.usd, s.ts, s.kaynak, a.sonuc
           FROM lab_sonuc l JOIN pozisyon p ON p.id = l.pozisyon_id
           JOIN sinyal s ON s.id = p.sinyal_id
           LEFT JOIN lab_sonuc a ON a.pozisyon_id = l.pozisyon_id AND a.kol = 'ana'
           WHERE l.taraf = 'spot' AND l.kol = ? AND COALESCE(l.kaynak, 'v2') = 'v2' AND l.acilis_ts >= ?
             AND l.cikis_ts IS NOT NULL AND s.yon = 'buy'""", (KOL, BAS)).fetchall()
    alim = c.execute("""SELECT id, trader_id, ts, varlik, usd FROM sinyal
                        WHERE taraf = 'spot' AND yon = 'buy' AND trader_id IS NOT NULL ORDER BY ts, id""").fetchall()
    olusma = dict(c.execute("SELECT mint, olusma FROM token WHERE olusma IS NOT NULL"))
    return golge, alim, olusma


def sinyal_ozellikleri(alim):
    """Her alım sinyali için yalnız ÖNCESİNE bakan özellikler: göreli tutar, giriş sırası, erkencilik huyu, patlama."""
    gorulen = defaultdict(set)            # mint -> o ana dek alan trader'lar
    usdler = defaultdict(list)            # trader -> sıralı önceki usd
    ilk_say = defaultdict(lambda: [0, 0]) # trader -> [ilk alan olduğu token, toplam ilk alımı]
    son_saat = defaultdict(deque)
    oz = {}
    for sid, tid, ts, mint, usd in alim:
        g = gorulen[mint]
        yeni = tid not in g
        sira = len(g) - (0 if yeni else 1)
        u = usdler[tid]
        rel = math.log(usd / u[len(u) // 2]) if (usd and len(u) >= 3 and u[len(u) // 2] > 0) else float("nan")
        ik = ilk_say[tid]
        erken = ik[0] / ik[1] if ik[1] >= 5 else float("nan")
        q = son_saat[tid]
        while q and q[0] < ts - 3600:
            q.popleft()
        oz[sid] = (rel, sira, erken, len(q))
        # güncelle (bu sinyal artık "geçmiş")
        if yeni:
            ik[1] += 1
            ik[0] += (sira == 0)
            g.add(tid)
        if usd and usd > 0:
            bisect.insort(u, usd)
        q.append(ts)
    return oz


ADLAR = ["goreli_tutar", "giris_sirasi", "erkencilik", "patlama", "token_yasi_dk", "likidite", "usd",
         "trader_gecmis", "son2", "saat", "gecikme_sn", "kayma_pct", "kaynak"]


def satirlar(golge, oz, olusma):
    gecmis = defaultdict(list)   # trader -> [(cikis_ts, sonuc)]
    for r in golge:
        gecmis[r[1]].append((r[4], kirp(r[2])))
    for v in gecmis.values():
        v.sort()
    R = []
    for (pid, tid, son, ats, cts, mint, gec, kay, dj, sid, usd, sts, kayn, ana) in golge:
        rel, sira, erken, pat = oz.get(sid, (float("nan"),) * 4)
        try:
            dj_ = json.loads(dj or "{}")
        except Exception:
            dj_ = {}
        lik_ham = dj_.get("lik")
        fk = dj_.get("fk")                 # 29 Eki 16:10 sonrası: dex | jup | yok (jup gölgelerinde lik NULL ama fiyat gerçek)
        lik = float(lik_ham or 0) or float("nan")
        ol = olusma.get(mint)
        yas = (sts - ol) / 60 if ol and sts >= ol else float("nan")
        h = gecmis[tid]
        k = bisect.bisect_left(h, (ats, -9))
        onc = [x for _, x in h[max(0, k - 10):k]]
        tg = sum(onc) / len(onc) if len(onc) >= 3 else float("nan")
        s2 = sum(onc[-2:]) if len(onc) >= 2 else float("nan")
        saat = datetime.fromtimestamp(sts).hour // 4
        # lik NULL = açılışta taze DEX fiyatı yoktu -> lab trader'ın fiyatından girdi (gecikmeye rağmen sıfır kayma: iyimser)
        R.append(dict(pid=pid, tid=tid, mint=mint, taze=(fk != "yok") if fk else lik_ham is not None, ats=ats, cts=cts, y=kirp(son), y3=kirp(son, -1, 3),
                      ana=kirp(ana) if ana is not None else float("nan"),
                      x=[rel, sira, erken, pat, yas, lik, usd if usd else float("nan"), tg, s2, saat,
                         gec if gec is not None else float("nan"), kay if kay is not None else float("nan"),
                         kayn or "?"]))
    return R


KATEGORIK = {"saat", "kaynak"}


def kova_kur(X, idx):
    """Eğitim satırlarından kova sınırları (beşte bir dilim) ya da kategori listesi."""
    sinir = []
    for j, ad in enumerate(ADLAR):
        if ad in KATEGORIK:
            sinir.append(sorted({X[i][j] for i in idx}, key=str))
        else:
            v = np.array([X[i][j] for i in idx], float)
            v = v[~np.isnan(v)]
            sinir.append(np.unique(np.quantile(v, [.2, .4, .6, .8])) if len(v) else np.array([]))
    return sinir


def kodla(X, idx, sinir):
    bloklar = []
    for j, ad in enumerate(ADLAR):
        if ad in KATEGORIK:
            kat = {k: n for n, k in enumerate(sinir[j])}
            M = np.zeros((len(idx), len(kat) + 1))
            for r, i in enumerate(idx):
                M[r, kat.get(X[i][j], len(kat))] = 1
        else:
            e = sinir[j]
            M = np.zeros((len(idx), len(e) + 2))
            for r, i in enumerate(idx):
                v = X[i][j]
                M[r, len(e) + 1 if (v is None or (isinstance(v, float) and math.isnan(v))) else int(np.searchsorted(e, v, "right"))] = 1
        bloklar.append(M)
    return np.hstack(bloklar)


def ridge(A, y):
    m = y.mean()
    mu = A.mean(0)
    Ac = A - mu
    b = np.linalg.solve(Ac.T @ Ac + ALFA * np.eye(A.shape[1]), Ac.T @ (y - m))
    return lambda B: (B - mu) @ b + m


def kumeli_fark(rows, sec_mask, rng, n=2000, anahtar="mint"):
    """ort(seçilen) − ort(havuz), kümeli bootstrap (mint ya da trader)."""
    mintler = {m: k for k, m in enumerate(sorted({r[anahtar] for r in rows}))}
    g = np.array([mintler[r[anahtar]] for r in rows])
    y = np.array([r["y"] for r in rows])
    s = np.asarray(sec_mask, bool)
    K = len(mintler)
    sa = np.bincount(g, y, K); na = np.bincount(g, None, K)
    ss = np.bincount(g, y * s, K); ns = np.bincount(g, s.astype(float), K)
    out = []
    for _ in range(n):
        w = np.bincount(rng.integers(0, K, K), minlength=K)
        if (w * ns).sum() == 0:
            continue
        out.append((w * ss).sum() / (w * ns).sum() - (w * sa).sum() / (w * na).sum())
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def spearman(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def main():
    golge, alim, olusma = yukle()
    oz = sinyal_ozellikleri(alim)
    R = satirlar(golge, oz, olusma)
    print(f"Taze DEX fiyatıyla açılan: {sum(r['taze'] for r in R)}/{len(R)}; fiyatsız (trader fiyatından) ort "
          f"{np.mean([r['y'] for r in R if not r['taze']]):+.4f}, taze ort {np.mean([r['y'] for r in R if r['taze']]):+.4f}")
    if "--taze" in sys.argv:          # 29 Eki sonradan eklenen veri kalitesi kısıtı (ön kayıtta yoktu; raporda belirtilir)
        R = [r for r in R if r["taze"]]
    R.sort(key=lambda r: r["ats"])
    X = [r["x"] for r in R]
    print(f"Gölge: {len(R)}  ({datetime.fromtimestamp(R[0]['ats']):%m-%d %H:%M} – {datetime.fromtimestamp(R[-1]['ats']):%m-%d %H:%M}), "
          f"havuz ort {np.mean([r['y'] for r in R]):+.4f}")

    gun0 = datetime.fromtimestamp(R[0]["ats"]).replace(hour=0, minute=0, second=0, microsecond=0)
    gunler = []
    d = gun0 + timedelta(days=2)
    while d.timestamp() <= R[-1]["ats"]:
        gunler.append(d)
        d += timedelta(days=1)

    sec = np.zeros(len(R), bool); tg_sec = np.zeros(len(R), bool); test = np.zeros(len(R), bool)
    tahmin = np.full(len(R), np.nan)
    gun_satir = []
    for D in gunler:
        a, b = D.timestamp(), (D + timedelta(days=1)).timestamp()
        egit = [i for i, r in enumerate(R) if r["cts"] < a]
        tst = [i for i, r in enumerate(R) if a <= r["ats"] < b]
        if len(egit) < 2000 or not tst:
            continue
        sinir = kova_kur(X, egit)
        A = kodla(X, egit, sinir)
        f = ridge(A, np.array([R[i]["y"] for i in egit]))
        esik = np.quantile(f(A), 0.8)
        p = f(kodla(X, tst, sinir))
        tg_e = np.array([X[i][7] for i in egit], float)
        tg_esik = np.nanquantile(tg_e, 0.8)
        for k, i in enumerate(tst):
            test[i] = True
            tahmin[i] = p[k]
            sec[i] = p[k] > esik
            v = X[i][7]
            tg_sec[i] = (not math.isnan(v)) and v > tg_esik
        ys = [R[i]["y"] for i in tst]
        ss = [R[i]["y"] for i in tst if sec[i]]
        gun_satir.append((D.strftime("%m-%d"), len(tst), float(np.mean(ys)), len(ss), float(np.mean(ss)) if ss else float("nan")))

    T = [R[i] for i in np.where(test)[0]]
    s_mask = sec[test]; t_mask = tg_sec[test]
    y = np.array([r["y"] for r in T]); y3 = np.array([r["y3"] for r in T]); ana = np.array([r["ana"] for r in T])
    rng = np.random.default_rng(TOHUM)
    lo, hi = kumeli_fark(T, s_mask, rng)
    tlo, thi = kumeli_fark(T, s_mask, np.random.default_rng(TOHUM), anahtar="tid")   # bilgi: trader kümeli
    n_s = int(s_mask.sum())
    m_s, m_h, m_t = float(y[s_mask].mean()), float(y.mean()), float(y[t_mask].mean()) if t_mask.any() else float("nan")
    gun_iyi = sum(1 for g in gun_satir if g[3] and g[4] > g[2])

    print("\nGün      test_n  havuz     seçilen_n  seçilen")
    for g in gun_satir:
        print(f"{g[0]}   {g[1]:6d}  {g[2]:+.4f}   {g[3]:6d}     {g[4]:+.4f}")
    print(f"\nHavuz (test günleri) n={len(T)} ort {m_h:+.4f}")
    print(f"Model seçimi        n={n_s} ort {m_s:+.4f}  fark {m_s - m_h:+.4f}  GA95 [{lo:+.4f}, {hi:+.4f}]  "
          f"[-1,3]: {y3[s_mask].mean():+.4f} vs {y3.mean():+.4f}  ana kol: {np.nanmean(ana[s_mask]):+.4f} vs {np.nanmean(ana):+.4f}")
    print(f"Trader kümeli GA95 (bilgi) [{tlo:+.4f}, {thi:+.4f}]")
    print(f"Trader geçmişi seçici n={int(t_mask.sum())} ort {m_t:+.4f}")
    print(f"Seçilen trader sayısı {len({r['tid'] for r, s in zip(T, s_mask) if s})}, seçilen gölge/gün ≈ {n_s / max(1, len(gun_satir)):.0f}")

    # Ondalık kalibrasyon: tahmin onda birlik dilimine göre gerçek ortalama
    p = tahmin[test]
    q = np.quantile(p, np.linspace(0, 1, 11))
    print("\nTahmin ondalığı -> gerçek ort (test):")
    for k in range(10):
        m = (p >= q[k]) & (p <= q[k + 1])
        print(f"  D{k + 1:2d}: n {m.sum():6d}  {y[m].mean():+.4f}")

    G = {"G1_n>=300": n_s >= 300, "G2_GA_alt>0": lo > 0, "G3_ort>0": m_s > 0,
         "G4_gun>=%60": gun_iyi >= 0.6 * len(gun_satir), "G5_>trader_gecmisi": m_s > m_t}
    print(f"\nÖlçütler (gün {gun_iyi}/{len(gun_satir)}):")
    for k, v in G.items():
        print(f"  {k}: {'GEÇTİ' if v else 'KALDI'}")

    # Tek özellik dilimleri: iki zaman yarısında aynı yön mü (bilgi)
    orta = R[len(R) // 2]["ats"]
    print("\nTek özellik (beşte bir dilim; 1. yarı / 2. yarı ort):")
    yarim = {}
    for j, ad in enumerate(ADLAR):
        if ad in KATEGORIK:
            continue
        v = np.array([x[j] for x in X], float)
        ok = ~np.isnan(v)
        if ok.sum() < 1000:
            continue
        e = np.unique(np.quantile(v[ok], [.2, .4, .6, .8]))
        kov = np.searchsorted(e, v, "right")
        satir = []
        for k in range(len(e) + 1):
            h1 = [R[i]["y"] for i in range(len(R)) if ok[i] and kov[i] == k and R[i]["ats"] < orta]
            h2 = [R[i]["y"] for i in range(len(R)) if ok[i] and kov[i] == k and R[i]["ats"] >= orta]
            satir.append((np.mean(h1) if h1 else float("nan"), np.mean(h2) if h2 else float("nan"), len(h1) + len(h2)))
        yarim[ad] = {"sinir": [float(x) for x in e], "kova": satir}
        print(f"  {ad:14s} " + "  ".join(f"{a:+.3f}/{b:+.3f}" for a, b, _ in satir) + f"   bilinmiyor n={int((~ok).sum())}")

    # Kalıcılık: trader başına iki yarı
    print("\nKalıcılık (trader başına zaman yarıları, her yarıda >=5 gölge; Spearman):")
    T1 = defaultdict(list); T2 = defaultdict(list)
    for r in R:
        (T1 if r["ats"] < orta else T2)[r["tid"]].append(r)
    ort = [t for t in T1 if len(T1[t]) >= 5 and len(T2.get(t, [])) >= 5]
    kal = {}
    for ad, fn in [("sonuc", lambda L: np.mean([r["y"] for r in L])),
                   ("erken_giris", lambda L: np.mean([r["x"][1] == 0 for r in L])),
                   ("log_usd", lambda L: np.nanmean([math.log(r["x"][6]) for r in L if r["x"][6] and r["x"][6] > 0] or [float("nan")])),
                   ("goreli_tutar", lambda L: np.nanmean([r["x"][0] for r in L]) if any(not math.isnan(r["x"][0]) for r in L) else float("nan"))]:
        a = np.array([fn(T1[t]) for t in ort]); b = np.array([fn(T2[t]) for t in ort])
        ok = ~(np.isnan(a) | np.isnan(b))
        kal[ad] = spearman(a[ok], b[ok]) if ok.sum() > 10 else float("nan")
        print(f"  {ad:12s} rho {kal[ad]:+.3f}  (n trader {int(ok.sum())})")

    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(dict(
            n_golge=len(R), n_test=len(T), havuz=m_h, secilen=m_s, n_secilen=n_s, ga95=[lo, hi], trader_gecmisi=m_t,
            gunler=gun_satir, olcutler=G, tek_ozellik=yarim, kalicilik=kal), ensure_ascii=False, indent=1, default=float),
            encoding="utf-8")


if __name__ == "__main__":
    main()
