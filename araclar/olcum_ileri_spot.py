"""SPOT ileriye dönük (walk-forward) trader seçimi: D gününe kadar bilinen sonuçla seç, D gününün sinyallerinde ölç."""
import pickle, sys, statistics as st, time
from collections import defaultdict
V = pickle.load(open(sys.argv[1], "rb"))
S = V["spot"]
GUN = 86400
kirp = lambda y: max(-1.0, min(3.0, y))


def hazirla(kol, min_usd=100.0):
    # trader -> liste (ts, cts, tok, y, yas, mcap) ; token başına ilk sinyal seçimi pencere içinde yapılır
    R = [d for d in S if d["kol"] == kol and d["usd"] >= min_usd and d["kaynak"] != "zincir-pump" and d["tid"] is not None]
    R.sort(key=lambda d: d["ts"])
    return R


def ozet(ad, v, toks=None):
    if len(v) < 5:
        print(f"  {ad:<46} n {len(v)}"); return
    s = sorted(v, reverse=True)
    h = len(v) // 2
    print(f"  {ad:<46} n {len(v):>5} · ort {100*st.fmean(v):+6.2f}% (H1 {100*st.fmean(v[:h]):+6.2f} / H2 {100*st.fmean(v[h:]):+6.2f}) · medyan {100*st.median(v):+6.2f}% · en iyi 3 hariç {100*st.fmean(s[3:]):+6.2f}%"
          f" · artı %{100*sum(1 for x in v if x>0)/len(v):3.0f} · batan %{100*sum(1 for x in v if x<=-0.8)/len(v):4.1f}" + (f" · tok {toks}" if toks else ""))


def ileri(R, W=21, min_tok=8, min_ort=0.05, haric1=True, topk=None, adim=1.0, filtre=None, ad=""):
    t0 = R[0]["ts"]; t1 = R[-1]["ts"]
    D = t0 + W * GUN
    out, gunluk, sec_say = [], [], []
    by_tr = defaultdict(list)
    for d in R:
        by_tr[d["tid"]].append(d)
    while D < t1:
        sec = {}
        for tid, L in by_tr.items():
            tk = {}
            for d in L:
                if D - W * GUN <= d["ts"] < D and (d["cts"] or d["ts"]) < D:      # sonucu D'den önce BİLİNEN
                    if d["tok"] not in tk:
                        tk[d["tok"]] = kirp(d["y"])
            if len(tk) < min_tok:
                continue
            v = sorted(tk.values(), reverse=True)
            o = st.fmean(v)
            if o > min_ort and (not haric1 or st.fmean(v[1:]) > 0):
                sec[tid] = o
        if topk:
            sec = dict(sorted(sec.items(), key=lambda kv: -kv[1])[:topk])
        sec_say.append(len(sec))
        g = []
        gor = set()
        for tid in sec:
            for d in by_tr[tid]:
                if D <= d["ts"] < D + adim * GUN and (tid, d["tok"]) not in gor:
                    gor.add((tid, d["tok"]))
                    if filtre is None or filtre(d):
                        g.append(d)
        out += g
        if g:
            gunluk.append(st.fmean(kirp(d["y"]) for d in g))
        D += adim * GUN
    out.sort(key=lambda d: d["ts"])
    v = [kirp(d["y"]) for d in out]
    ozet(ad, v, len({d["tok"] for d in out}))
    if gunluk:
        print(f"      seçili trader/gün ort {st.fmean(sec_say):.0f} · gün sayısı {len(gunluk)} · artı gün %{100*sum(1 for x in gunluk if x>0)/len(gunluk):.0f} · günlük ort {100*st.fmean(gunluk):+.2f}%")
    return out


for kol in ("ana", "kopya"):
    R = hazirla(kol)
    print(f"\n===== SPOT kol '{kol}' · {len(R)} sonuç · {time.strftime('%d.%m', time.localtime(R[0]['ts']))} → {time.strftime('%d.%m', time.localtime(R[-1]['ts']))}")
    tumu = [kirp(d["y"]) for d in R]
    ozet("TÜM sinyaller (seçim yok)", tumu)
    o = ileri(R, ad="seçim cebi kuralı (21g, ≥8 tok, >%5, en iyi hariç>0)")
    ileri(R, W=14, ad="14 gün pencere")
    ileri(R, min_ort=0.15, ad="eşik > %15")
    ileri(R, min_tok=15, ad="≥15 token")
    ileri(R, topk=10, ad="en iyi 10 trader")
    ileri(R, topk=5, min_tok=12, ad="en iyi 5 trader, ≥12 token")
    ileri(R, filtre=lambda d: d["yas"] is not None and float(d["yas"]) >= 0.25, ad="seçim + havuz ≥ 15 dk")
    ileri(R, filtre=lambda d: d["yas"] is not None and float(d["yas"]) >= 24, ad="seçim + havuz ≥ 24 sa")
    ileri(R, filtre=lambda d: d["yas"] is not None and float(d["yas"]) < 0.25, ad="seçim + havuz < 15 dk")
    ileri(R, filtre=lambda d: d["usd"] >= 3000, ad="seçim + alım ≥ 3000 $")
    ileri(R, filtre=lambda d: d["usd"] >= 1000, ad="seçim + alım ≥ 1000 $")
    # ters test: en KÖTÜ trader'lar ileride de kötü mü (kalıcılık var mı)
    Rn = [dict(d, y=-d["y"]) for d in R]
    print("  -- kalıcılık kontrolü: geçmişi KÖTÜ olanların ileri sonucu (işaret çevrili: + değer = ileride de kötü)")
    ileri(Rn, min_ort=0.05, haric1=False, ad="geçmiş ort < −%5 olanlar")
