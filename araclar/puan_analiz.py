"""Puan ↔ sonraki sonuç (walk-forward). Her param_gecmis anı t0: o anki puan/parametreler -> trader'ın sonraki lab gölgeleri
ve ana defter işlemleri. Spot gölge-tabanlı parametreler temiz lab verisinden t0 öncesiyle yeniden hesaplanır (23 Eki öncesi kirli).
Kullanım: python araclar/puan_analiz.py [spot|kaldirac] [--cakismasiz] [--kirp3]
  --cakismasiz: pencere bir sonraki ana kadar (~6 sa; anlar bağımsız). Yoksa 48 sa (çakışan pencereler, güveni abartır).
  --kirp3: kazanç üst sınırı +%300 (sistemin kendi sınırı); yoksa +%50."""
import json
import random
import sqlite3
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
from etre2 import puan as P  # noqa: E402

rnd = random.Random(7)
DB = str(KOK / "veri" / "etre2.db")
UFUK = 48 * 3600
CAKISMASIZ = "--cakismasiz" in sys.argv
KIRP = 3.0 if "--kirp3" in sys.argv else 0.5
sys.argv = [a for a in sys.argv if a not in ("--cakismasiz", "--kirp3")]
c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
GOLGE_P = {"golge", "kazanma", "tutarli", "bagimsiz", "ivme", "yakala"}


def spearman(x, y):
    n = len(x)
    if n < 5:
        return None
    def rank(v):
        o = sorted(range(n), key=lambda i: v[i]); r = [0.0] * n; i = 0
        while i < n:
            j = i
            while j + 1 < n and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    sx = sum((a - mx) ** 2 for a in rx) ** .5; sy = sum((b - my) ** 2 for b in ry) ** .5
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / (sx * sy) if sx and sy else None


def lab(taraf):
    rows = c.execute("SELECT trader_id, sonuc, acilis_ts, cikis_ts, bant FROM lab_sonuc WHERE taraf=? AND kol='ana' AND kaynak<>'gecmis'",
                     (taraf,)).fetchall()
    d = defaultdict(list)
    for r in rows:
        d[r["trader_id"]].append(dict(r))
    return d


def analiz(taraf):
    params = P.SPOT_P if taraf == "spot" else P.KAL_P
    L = lab(taraf)
    ana = defaultdict(list)
    for r in c.execute("SELECT trader_id, acilis_ts, sonuc_pct, deneme FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali'", (taraf,)):
        ana[r["trader_id"]].append(dict(r))
    anlar = [r[0] for r in c.execute("SELECT DISTINCT ts FROM param_gecmis WHERE taraf=? ORDER BY ts", (taraf,))]
    ornek = []   # (t0, tid, puan, ham{p}, y_mean, y_kirp, n, kazanma)
    for i, t0 in enumerate(anlar):
        bit = (anlar[i + 1] if i + 1 < len(anlar) else t0 + 6 * 3600) if CAKISMASIZ else t0 + UFUK
        for r in c.execute("SELECT trader_id, puan, param FROM param_gecmis WHERE taraf=? AND ts=?", (taraf, t0)):
            tid = r["trader_id"]
            prm = json.loads(r["param"] or "{}")
            ham = dict(prm.get("p") or {})
            if taraf == "spot":                         # gölge parametreleri temiz veriyle, t0 öncesi 14 gün
                gec = [x for x in L.get(tid, []) if t0 - 14 * 86400 <= x["cikis_ts"] < t0]
                g = P.golge_ozet(gec)
                ham.update(golge=g.get("buz") if g.get("n") else None,
                           kazanma=g.get("kazanma") if g.get("n", 0) >= 3 else (prm.get("fg_kazanma")),
                           tutarli=g.get("poz_gun") if g.get("gun_n", 0) >= 2 else None,
                           bagimsiz=g.get("ex") if g.get("n", 0) >= 3 else None,
                           ivme=g.get("ivme") if g.get("n", 0) >= 5 else None, yakala=g.get("yakala"))
            sonra = [max(-1.0, min(3.0, x["sonuc"])) for x in L.get(tid, []) if t0 <= x["acilis_ts"] < bit]
            gercek = [x["sonuc_pct"] for x in ana.get(tid, []) if t0 <= x["acilis_ts"] < (anlar[i + 1] if i + 1 < len(anlar) else t0 + 6 * 3600) and x["sonuc_pct"] is not None]
            ornek.append(dict(t0=t0, tid=tid, puan=r["puan"] or 0, ham=ham, y=sonra, g=gercek))
    return params, anlar, ornek


def sira(ornek_t0, params):
    """anlık görüntü içinde parametre yüzdelikleri (puan.yuzdelik ile aynı; değersiz 35)."""
    ham = {o["tid"]: {p: o["ham"].get(p) for p in params} for o in ornek_t0}
    return P.siralar("spot" if "kendi" in params else "kaldirac", ham)


def skor(ornek_t0, params, w, s):
    tw = sum(max(0, w.get(p, 0)) for p in params) or 1
    return {o["tid"]: sum(s[p][o["tid"]] * max(0, w.get(p, 0)) for p in params) / tw for o in ornek_t0}


def degerlendir(ornek, anlar, params, w, ad, kume=None, ozet=True, degerli=None):
    """kume: anlık görüntü listesi (alt küme). Döner: ort rho, top20 - havuz farkı (kırpık y), n."""
    rhos, farklar, top_y, havuz_y, ntop = [], [], [], [], []
    for t0 in (kume or anlar):
        ot = [o for o in ornek if o["t0"] == t0]
        if not ot:
            continue
        s = sira(ot, params)
        sk = skor(ot, params, w, s) if w else {o["tid"]: o["puan"] for o in ot}
        aktif = [o for o in ot if o["y"] and (degerli is None or o["ham"].get(degerli) is not None)]
        if len(aktif) < (8 if degerli else 15):
            continue
        x = [sk[o["tid"]] for o in aktif]
        y = [st.mean(min(v, KIRP) for v in o["y"]) for o in aktif]     # trader başı ort. (kazanç KIRP ile kırpık)
        r = spearman(x, y)
        if r is not None:
            rhos.append(r)
        top = sorted(aktif, key=lambda o: -sk[o["tid"]])[:(max(3, len(aktif) // 4) if degerli else 20)]
        ty = [min(v, KIRP) for o in top for v in o["y"]]
        hy = [min(v, KIRP) for o in aktif for v in o["y"]]
        top_y.append(st.mean(ty)); havuz_y.append(st.mean(hy)); farklar.append(st.mean(ty) - st.mean(hy)); ntop.append(len(ty))
    def ga(v):
        if len(v) < 3:
            return (float("nan"), float("nan"))
        b = sorted(st.mean(rnd.choice(v) for _ in v) for _ in range(2000))
        return b[50], b[1949]
    if ozet:
        lo, hi = ga(farklar)
        print(f"  {ad:34} rho ort {st.mean(rhos):+.3f} (pozitif {sum(r > 0 for r in rhos)}/{len(rhos)})  "
              f"en iyi 20 {st.mean(top_y)*100:+.1f}% vs havuz {st.mean(havuz_y)*100:+.1f}% = fark {st.mean(farklar)*100:+.1f} pt [GA {lo*100:+.1f},{hi*100:+.1f}] "
              f"(havuzu yendiği an {sum(f > 0 for f in farklar)}/{len(farklar)})")
    return st.mean(rhos) if rhos else 0, st.mean(farklar) if farklar else 0


def main(taraf):
    params, anlar, ornek = analiz(taraf)
    print(f"\n===================== {taraf.upper()} — {len(anlar)} an, {len(ornek)} trader-an, "
          f"{sum(1 for o in ornek if o['y'])} aktif (48 sa içinde gölgesi olan)")
    print("1) Sistemin o an kullandığı puan (kayıtlı) vs sonraki 48 sa gölge (kazanç kırpık):")
    degerlendir(ornek, anlar, params, None, "kayıtlı puan")
    print("   puan dilimlerine göre sonraki gölge (tüm anlar birleşik):")
    dil = defaultdict(list)
    for o in ornek:
        if o["y"]:
            dil[min(4, int(o["puan"] // 20))].extend(min(v, KIRP) for v in o["y"])
    for k in sorted(dil):
        xs = dil[k]
        print(f"     puan {k*20:3}-{k*20+19:3}: n {len(xs):5}  ort {st.mean(xs)*100:+6.1f}%  medyan {st.median(xs)*100:+6.1f}%  kazanma {sum(x>0 for x in xs)/len(xs):.0%}")
    print("2) Tek parametre (o parametrenin yüzdeliği tek başına puan olsaydı):")
    sonuc_p = {}
    for p in params:
        sonuc_p[p] = degerlendir(ornek, anlar, params, {p: 1}, f"{p} (yalnız değerli)", degerli=p)
    print("   + kapsama (değeri olan trader oranı, aktiflerde):", {p: f"{sum(1 for o in ornek if o['y'] and o['ham'].get(p) is not None)/max(1,sum(1 for o in ornek if o['y'])):.0%}" for p in params})
    print("3) Ağırlık şemaları (ilk yarı anlarda seç, ikinci yarıda sına):")
    yari = len(anlar) // 2
    ilk, ikinci = anlar[:yari], anlar[yari:]
    semalar = {"şimdiki ONSEL": P.ONSEL[taraf], "eşit": {p: 1 for p in params}}
    # ilk yarıda rho'su pozitif parametreler, rho ile orantılı
    ilk_p = {p: degerlendir(ornek, anlar, params, {p: 1}, p, ilk, ozet=False)[0] for p in params}
    semalar["ilk yarı rho>0 orantılı"] = {p: max(0, r) for p, r in ilk_p.items()}
    en_iyi3 = sorted(ilk_p, key=lambda p: -ilk_p[p])[:3]
    semalar[f"ilk yarı en iyi 3 ({','.join(en_iyi3)})"] = {p: 1 for p in en_iyi3}
    for ad, w in semalar.items():
        print(f"   [{ad}]")
        degerlendir(ornek, anlar, params, w, "   ilk yarı (eğitim)", ilk)
        degerlendir(ornek, anlar, params, w, "   ikinci yarı (sınama)", ikinci)
    print("4) Ana defter (gerçek kopya, sim) işlemleri — açılış öncesi son anlık puana göre:")
    gercek = defaultdict(list)
    son_puan = {}
    for o in sorted(ornek, key=lambda o: o["t0"]):
        for g in o["g"]:
            gercek[min(4, int(o["puan"] // 20))].append(g)
    tum = []
    for k in sorted(gercek):
        xs = gercek[k]; tum += xs
        print(f"     puan {k*20:3}-{k*20+19:3}: n {len(xs):4}  ort {st.mean(xs)*100:+6.1f}%  medyan {st.median(xs)*100:+6.1f}%  kazanma {sum(x>0 for x in xs)/len(xs):.0%}")
    xy = [(o["puan"], g) for o in ornek for g in o["g"]]
    if len(xy) >= 10:
        print(f"     rho(puan, gerçek sonuç) = {spearman([a for a, _ in xy], [b for _, b in xy]):+.3f}  (n {len(xy)})")


for t in sys.argv[1:] or ("spot", "kaldirac"):
    main(t)
