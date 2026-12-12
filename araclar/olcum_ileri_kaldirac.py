"""KALDIRAÇ ileriye dönük trader seçimi (fiyat getirisi, kaldıraçsız). Geçmiş pencereyle seç, ertesi günün sinyallerinde ölç."""
import pickle, sys, statistics as st, time
from collections import defaultdict
# Not: pickle bu oturumda tum_veri_cek.py ile kendi DB'mizden üretildi.
V = pickle.load(open(sys.argv[1], "rb"))
K = [d for d in V["kal"] if d["tid"] is not None and not str(d["tok"]).startswith("#")]
GUN = 86400
kirp = lambda y: max(-0.5, min(0.5, y))
kc = defaultdict(lambda: [0, 1e18, 0])
for d in K:
    a = kc[d["kol"]]; a[0] += 1; a[1] = min(a[1], d["ts"]); a[2] = max(a[2], d["ts"])
print("kollar:")
for k, a in sorted(kc.items(), key=lambda kv: -kv[1][0]):
    v = [kirp(d["y"]) for d in K if d["kol"] == k]
    print(f"  {k:<12} n {a[0]:>6} · {time.strftime('%d.%m', time.localtime(a[1]))}→{time.strftime('%d.%m', time.localtime(a[2]))} · ort {100*st.fmean(v):+.3f}%")
BUYUK = {"BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "ADA", "LINK", "AVAX", "SUI", "HYPE", "LTC", "BCH", "TRX", "XMR", "ZEC", "TAO", "NEAR", "AAVE", "UNI", "DOT", "TON"}


def ozet(ad, L):
    if len(L) < 8:
        print(f"  {ad:<44} n {len(L)}"); return
    L = sorted(L, key=lambda d: d["ts"])
    v = [kirp(d["y"]) for d in L]
    h = len(v) // 2
    s = sorted(v, reverse=True)
    # coin-gün kümeli hata
    kume = defaultdict(list)
    for d in L:
        kume[(d["tok"], int(d["ts"] // GUN))].append(kirp(d["y"]))
    kv = [st.fmean(x) for x in kume.values()]
    se = st.pstdev(kv) / len(kv) ** 0.5
    print(f"  {ad:<44} n {len(v):>5} · ort {100*st.fmean(v):+6.3f}% (H1 {100*st.fmean(v[:h]):+6.3f} / H2 {100*st.fmean(v[h:]):+6.3f}) · medyan {100*st.median(v):+5.2f}% · en iyi 3 hariç {100*st.fmean(s[3:]):+6.3f}%"
          f" · artı %{100*sum(1 for x in v if x>0)/len(v):3.0f} · küme ort {100*st.fmean(kv):+.3f} ± {100*1.96*se:.3f} (n{len(kv)})")


def ileri(sec_kol, olc_kol, W=30, min_n=10, esik=0.01, topk=None, filtre=None, ad="", don=False):
    A = sorted([d for d in K if d["kol"] == sec_kol], key=lambda d: d["ts"])
    B = sorted([d for d in K if d["kol"] == olc_kol], key=lambda d: d["ts"])
    if not A or not B:
        return []
    bt = defaultdict(list)
    for d in A:
        bt[d["tid"]].append(d)
    bo = defaultdict(list)
    for d in B:
        bo[d["tid"]].append(d)
    D = A[0]["ts"] + min(W, 14) * GUN
    out, say = [], []
    while D < B[-1]["ts"]:
        sec = {}
        for tid, L in bt.items():
            v = [kirp(d["y"]) for d in L if D - W * GUN <= d["ts"] < D and (d["cts"] or d["ts"]) < D]
            if len(v) >= min_n and st.fmean(v) >= esik:
                sec[tid] = st.fmean(v)
        if topk:
            sec = dict(sorted(sec.items(), key=lambda kv: -kv[1])[:topk])
        say.append(len(sec))
        for tid in sec:
            for d in bo.get(tid, ()):
                if D <= d["ts"] < D + GUN and (filtre is None or filtre(d)):
                    out.append(d)
        D += GUN
    ozet(ad + f" [seçili/gün {st.fmean(say):.0f}]", out)
    return out if don else None




print("== CANLI KURALA YAKIN (30g, n>=5, >=%1): dilimler")
O = ileri("ayna_saf", "ana", min_n=5, ad="taban", don=True)
for ad, a, b in (("trader kal <=3x", 0, 3.01), ("3-5x", 3.01, 5.01), ("5-10x", 5.01, 10.01), (">10x", 10.01, 1e9)):
    ozet(ad, [d for d in O if d["tkal"] is not None and a <= float(d["tkal"]) < b])
ozet("kal bilinmiyor", [d for d in O if d["tkal"] is None])
ozet("long", [d for d in O if d["yon"] == "long"]); ozet("short", [d for d in O if d["yon"] == "short"])
ozet("buyuk coin", [d for d in O if d["tok"] in BUYUK]); ozet("kucuk alt", [d for d in O if d["tok"] not in BUYUK])
for ad, a, b in (("hesap <10 bin", 0, 1e4), ("10-100 bin", 1e4, 1e5), (">=100 bin", 1e5, 1e15)):
    ozet(ad, [d for d in O if d["hesap"] is not None and a <= float(d["hesap"]) < b])
import collections
hf = collections.defaultdict(list)
for d in O:
    hf[time.strftime("%m-%d", time.localtime(d["ts"] - (d["ts"] % (7 * GUN))))].append(kirp(d["y"]))
print("  haftalar: " + " · ".join("%s n%d %+.2f%%" % (k, len(v), 100 * st.fmean(v)) for k, v in sorted(hf.items())))
gn = collections.defaultdict(list)
for d in O:
    gn[int(d["ts"] // GUN)].append(kirp(d["y"]))
gs = [sum(v) for v in gn.values()]
print("  gunluk toplam puan: gun %d · arti gun %%%d · ort %+.2f · std %.2f · en kotu %.1f · en iyi %.1f" % (len(gs), 100 * sum(1 for x in gs if x > 0) / len(gs), 100 * st.fmean(gs), 100 * st.pstdev(gs), 100 * min(gs), 100 * max(gs)))
print("  islem basi std %.2f%% · gunde ort %.1f sinyal" % (100 * st.pstdev([kirp(d["y"]) for d in O]), len(O) / len(gs)))
# ayni coinde stop sonrasi 24 saat icinde yeniden giris
O.sort(key=lambda d: d["ts"])
son_stop = {}
ys, dg = [], []
for d in O:
    k = d["tok"]
    if k in son_stop and d["ts"] - son_stop[k] < GUN:
        ys.append(d)
    else:
        dg.append(d)
    if d["neden"] in ("stop", "sureli_stop"):
        son_stop[k] = d["cts"] or d["ts"]
ozet("ayni coinde stoptan sonra 24 sa icinde", ys); ozet("digerleri", dg)
