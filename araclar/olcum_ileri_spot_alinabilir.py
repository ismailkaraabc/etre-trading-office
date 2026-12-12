"""İleri seçilen gölgelerde gerçek teklif durumu (kn/kx): alınabilir miydi, ne fiyata; alınabilenlerde / alınamayanlarda 'ana' sonucu."""
import json, pickle, sqlite3, sys, statistics as st, time
from collections import defaultdict
# Not: pickle bu oturumda tum_veri_cek.py ile kendi DB'mizden üretildi.
V = pickle.load(open(sys.argv[1], "rb"))
S = V["spot"]
GUN = 86400
kirp = lambda y: max(-1.0, min(3.0, y))
R = sorted([d for d in S if d["kol"] == "ana" and d["usd"] >= 100 and d["kaynak"] != "zincir-pump" and d["tid"] is not None], key=lambda d: d["ts"])
by_tr = defaultdict(list)
for d in R:
    by_tr[d["tid"]].append(d)
W = 21
D = R[0]["ts"] + W * GUN
OUT = []
while D < R[-1]["ts"]:
    sec = set()
    for tid, L in by_tr.items():
        tk = {}
        for d in L:
            if D - W * GUN <= d["ts"] < D and (d["cts"] or d["ts"]) < D and d["tok"] not in tk:
                tk[d["tok"]] = kirp(d["y"])
        if len(tk) >= 8:
            v = sorted(tk.values(), reverse=True)
            if st.fmean(v) > 0.05 and st.fmean(v[1:]) > 0:
                sec.add(tid)
    gor = set()
    for tid in sec:
        for d in by_tr[tid]:
            if D <= d["ts"] < D + GUN and (tid, d["tok"]) not in gor:
                gor.add((tid, d["tok"])); OUT.append(d)
    D += GUN
c = sqlite3.connect("file:veri/etre2.db?mode=ro", uri=True, timeout=30); c.row_factory = sqlite3.Row
kop = {d["pid"]: d for d in S if d["kol"] == "kopya"}
kopb = {d["pid"]: d for d in S if d["kol"] == "kopyab"}
G = defaultdict(list)
KX = defaultdict(list)
for i in range(0, len(OUT), 500):
    ids = [d["pid"] for d in OUT[i:i + 500]]
    m = {r["id"]: r["durum_json"] for r in c.execute(f"SELECT id, durum_json FROM pozisyon WHERE id IN ({','.join('?' * len(ids))})", ids)}
    for d in OUT[i:i + 500]:
        dj = json.loads(m.get(d["pid"]) or "{}")
        kn = "kopya AÇILDI" if d["pid"] in kop else ("(teklif hiç istenmedi)" if "kn" not in dj else str(dj.get("kn")))
        G[kn].append(d)
        if dj.get("kx") is not None:
            KX[kn].append(float(dj["kx"]))
print(f"ileri seçilen gölge: {len(OUT)} · 'ana' ort {100*st.fmean(kirp(d['y']) for d in OUT):+.2f}%")
print("gerçek teklif durumu -> n · o gölgelerin 'ana' sonucu · teklifin gölge fiyatına farkı (kx)")
for k, L in sorted(G.items(), key=lambda kv: -len(kv[1])):
    v = [kirp(d["y"]) for d in L]
    kx = KX.get(k) or []
    ek = ""
    if k == "kopya AÇILDI":
        ek = f" · aynı gölgelerde 'kopya' ort {100*st.fmean(kirp(kop[d['pid']]['y']) for d in L):+.1f}%"
    print(f"  {k:<24} n {len(L):>4} (%{100*len(L)/len(OUT):4.1f}) · ana ort {100*st.fmean(v):+6.1f}% · medyan {100*st.median(v):+6.1f}%"
          + (f" · kx medyan {100*st.median(kx):+.1f}% (n{len(kx)})" if kx else "") + ek)
# zamana göre: teklif istenen pay (29 Kas sonrası seçim cebi ön elemesi teklif istetir)
print("\ndönemlere göre teklif istenme payı")
for ad, a, b in (("9–20 Kas", "11-09", "11-21"), ("21–28 Kas", "11-21", "11-29"), ("29–30 Kas", "11-29", "12-31")):
    L = [d for d in OUT if a <= time.strftime("%m-%d", time.localtime(d["ts"])) < b]
    ist = [d for d in L if d not in G["(teklif hiç istenmedi)"]]
    print(f"  {ad}: n {len(L)} · teklif istenen {len(ist)}")
# kopyab (bant üstü de olsa al) varsa
Lb = [d for d in OUT if d["pid"] in kopb]
if Lb:
    print(f"\nbant üstü olup 'kopyab' ile yine de alınanlar: n {len(Lb)} · kopyab ort {100*st.fmean(kirp(kopb[d['pid']]['y']) for d in Lb):+.1f}% · aynı gölgede ana {100*st.fmean(kirp(d['y']) for d in Lb):+.1f}%")
