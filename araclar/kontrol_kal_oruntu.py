"""Kaldıraç: işlem büyüklüğü / hesap büyüklüğü -> kopya sonucu örüntüsü (lab gölgeleri, 19 Eki+)."""
import sqlite3, sys, json, time, random, bisect, statistics as st
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
K = str(Path(__file__).resolve().parent.parent / "veri") + "\\"
c = sqlite3.connect(f"file:{K}etre2.db?mode=ro", uri=True, timeout=10); c.row_factory = sqlite3.Row
random.seed(7)
BAS = 1792438800
GAP = (time.mktime((2026, 11, 12, 0, 26, 0, 0, 0, -1)), time.mktime((2026, 11, 12, 8, 20, 0, 0, 0, -1)))

print("açık ana pozisyon kalan/miktar:")
for r in c.execute("SELECT id,sembol,yon,miktar,kalan,son_fiyat,maliyet,notional,durum_json FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum='acik'"):
    print(f"   #{r['id']} {r['sembol']:6s} {r['yon']:5s} kalan/miktar {r['kalan']/r['miktar']:.2f} kalan$ {r['kalan']*r['son_fiyat']:.2f} bek_az {json.loads(r['durum_json']).get('bek_az')}")

rows = c.execute(
    "SELECT p.id, p.trader_id, p.varlik, p.yon, p.acilis_ts, p.kaldirac, p.gecikme_sn, p.durum_json, s.yon s_yon, s.usd, s.kaynak,"
    " json_extract(s.ekstra,'$.hesap') hesap, json_extract(s.ekstra,'$.kaldirac') tlev, json_extract(s.ekstra,'$.once') once,"
    " la.sonuc ana, la.cikis_ts cikis, la.neden neden, ls.sonuc saf"
    " FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id"
    " JOIN lab_sonuc la ON la.pozisyon_id=p.id AND la.kol='ana'"
    " LEFT JOIN lab_sonuc ls ON ls.pozisyon_id=p.id AND ls.kol='sure_yok'"
    " WHERE p.taraf='kaldirac' AND p.defter='lab' AND la.sonuc IS NOT NULL AND p.acilis_ts>=?", (BAS,)).fetchall()
print("ham satır:", len(rows))
# BTC serisi: gölgelerin açılış anındaki rejim.btc
btc = []
for r in c.execute("SELECT acilis_ts, json_extract(durum_json,'$.rejim.btc') b FROM pozisyon WHERE taraf='kaldirac' AND defter IN ('lab','uzlasi') AND acilis_ts>=?", (BAS,)):
    if r["b"]: btc.append((r["acilis_ts"], float(r["b"])))
btc.sort(); bt = [x[0] for x in btc]
def btc_at(ts):
    i = bisect.bisect_left(bt, ts)
    cand = [j for j in (i - 1, i) if 0 <= j < len(bt)]
    j = min(cand, key=lambda j: abs(bt[j] - ts))
    return btc[j][1] if abs(bt[j] - ts) < 1800 else None
print("btc noktası:", len(btc))
D = []
atla = defaultdict(int)
for r in rows:
    usd, hes = float(r["usd"] or 0), float(r["hesap"] or 0)
    lev = float(r["kaldirac"] or 5)
    if usd <= 0 or hes <= 0: atla["usd/hesap yok"] += 1; continue
    if r["cikis"] and r["acilis_ts"] < GAP[1] and r["cikis"] > GAP[0]: atla["12 Kas boşluğu"] += 1; continue
    y = max(-1.0, min(1.0, float(r["ana"]))) / lev          # kaldıraçsız net fiyat getirisi
    b0, b1 = btc_at(r["acilis_ts"]), btc_at(r["cikis"] or r["acilis_ts"])
    sgn = 1 if r["yon"] == "long" else -1
    adj = y - sgn * (b1 / b0 - 1) if (b0 and b1) else None
    if adj is None: atla["btc yok"] += 1
    D.append(dict(tid=r["trader_id"], coin=r["varlik"], yon=r["yon"], ts=r["acilis_ts"], usd=usd, hes=hes, inanc=usd / hes,
                  tlev=float(r["tlev"] or 0), s_yon=r["s_yon"], y=y, adj=adj, sure=((r["cikis"] or r["acilis_ts"]) - r["acilis_ts"]) / 3600,
                  neden=r["neden"], ilk=not float(r["once"] or 0), kat=json.loads(r["durum_json"] or "{}").get("katman")))
print("kullanılan:", len(D), "atlanan:", dict(atla), "| trader sayısı:", len({d["tid"] for d in D}))
ts_all = sorted(d["ts"] for d in D); ORTA = ts_all[len(ts_all) // 2]
print("dönem:", time.strftime("%m-%d", time.localtime(ts_all[0])), "→", time.strftime("%m-%d", time.localtime(ts_all[-1])), "| yarı sınırı", time.strftime("%m-%d %H:%M", time.localtime(ORTA)))

def boot(G, key="adj", B=600):
    """Trader kümeli bootstrap: ortalamanın %95 GA'sı."""
    by = defaultdict(list)
    for d in G:
        if d[key] is not None: by[d["tid"]].append(d[key])
    ks = list(by)
    if len(ks) < 8: return (None, None)
    ms = []
    for _ in range(B):
        s = n = 0
        for k in random.choices(ks, k=len(ks)):
            s += sum(by[k]); n += len(by[k])
        ms.append(s / n)
    ms.sort()
    return ms[int(B * 0.025)], ms[int(B * 0.975)]

def satir(ad, G):
    if len(G) < 20:
        print(f"  {ad:26s} n{len(G):5d}  (az)"); return
    A = [d["adj"] for d in G if d["adj"] is not None]
    y = [d["y"] for d in G]
    by = defaultdict(list)
    for d in G:
        if d["adj"] is not None: by[d["tid"]].append(d["adj"])
    tm = st.fmean(st.fmean(v) for v in by.values())          # trader eşit ağırlıklı
    h1 = [d["adj"] for d in G if d["ts"] < ORTA and d["adj"] is not None]; h2 = [d["adj"] for d in G if d["ts"] >= ORTA and d["adj"] is not None]
    lo, hi = boot(G)
    L = [d["adj"] for d in G if d["yon"] == "long" and d["adj"] is not None]; S = [d["adj"] for d in G if d["yon"] == "short" and d["adj"] is not None]
    f = lambda v: f"{st.fmean(v)*100:+.2f}" if v else "  –  "
    isr = "  ◄ GA>0" if lo is not None and lo > 0 else ("  ◄ GA<0" if hi is not None and hi < 0 else "")
    print(f"  {ad:26s} n{len(G):5d} tr{len(by):4d} | ham {st.fmean(y)*100:+.2f} | piyasasız {f(A)} med {st.median(A)*100:+.2f} w%{100*sum(a>0 for a in A)/len(A):.0f}"
          f" | tr-eşit {tm*100:+.2f} | yarı1 {f(h1)} (n{len(h1)}) yarı2 {f(h2)} (n{len(h2)}) | L {f(L)} S {f(S)} | GA [{(lo or 0)*100:+.2f},{(hi or 0)*100:+.2f}]{isr}")

def bantla(ad, key, bantlar, G=None, fmt=lambda a, b: f"{a:g}–{b:g}" if b else f"{a:g}+"):
    G = D if G is None else G
    print(f"\n== {ad} (değerler: kaldıraçsız net %; piyasasız = BTC hareketi çıkarılmış)")
    for a, b in bantlar:
        satir(fmt(a, b), [d for d in G if d[key] >= a and (b is None or d[key] < b)])

print("\n===== TÜMÜ"); satir("tüm gölgeler", D)
satir("ilk açılış (once=0)", [d for d in D if d["ilk"]]); satir("flip / ekleme", [d for d in D if not d["ilk"]])
usdB = [(0, 250), (250, 1000), (1000, 5000), (5000, 25000), (25000, 100000), (100000, 500000), (500000, None)]
hesB = [(0, 1000), (1000, 10000), (10000, 50000), (50000, 250000), (250000, 1000000), (1000000, None)]
inB = [(0, 0.02), (0.02, 0.1), (0.1, 0.5), (0.5, 1.5), (1.5, 5), (5, None)]
bantla("İŞLEM BÜYÜKLÜĞÜ $ (ilk görülen pozisyon değişimi)", "usd", usdB)
bantla("HESAP BÜYÜKLÜĞÜ $", "hes", hesB)
bantla("İNANÇ = işlem$ / hesap$", "inanc", inB)
bantla("TRADER KALDIRACI", "tlev", [(0, 3), (3, 6), (6, 11), (11, 21), (21, None)])
bantla("TUTUŞ SÜRESİ (sa) [sonradan bilinir, yalnız bilgi]", "sure", [(0, 0.25), (0.25, 1), (1, 4), (4, 24), (24, None)])
print("\n== ÇAPRAZ: hesap × işlem büyüklüğü (piyasasız ort %, n)")
uB = [(0, 1000), (1000, 10000), (10000, 100000), (100000, None)]
hB = [(0, 10000), (10000, 100000), (100000, 1000000), (1000000, None)]
print("            " + "".join(f"işlem {a/1000:g}k–{(str(b/1000)+'k') if b else '+':8s} " for a, b in uB))
en = []
for ha, hb in hB:
    s = f"hesap {ha/1000:g}k–{(str(hb/1000)+'k') if hb else '+':7s}"
    for ua, ub in uB:
        G = [d for d in D if d["adj"] is not None and ha <= d["hes"] and (hb is None or d["hes"] < hb) and ua <= d["usd"] and (ub is None or d["usd"] < ub)]
        if len(G) >= 30:
            m = st.fmean(d["adj"] for d in G); s += f"  {m*100:+.2f} (n{len(G):4d})   "
            en.append((m, ha, hb, ua, ub, G))
        else: s += f"    –   (n{len(G):4d})   "
    print(s)
print("\n== çapraz hücrelerin ayrıntısı (en iyi 4, en kötü 3)")
en.sort(key=lambda x: -x[0])
for m, ha, hb, ua, ub, G in en[:4] + en[-3:]:
    satir(f"h{ha/1000:g}k+ / i{ua/1000:g}k+" + (f"<{ub/1000:g}k" if ub else ""), G)
print("\n== EŞİK TARAMASI: 'işlem ≥ X $ VE hesap ≥ Y $' (kullanıcının sorusu)")
for Y in (0, 1000, 10000, 50000, 250000, 1000000):
    for X in (0, 1000, 5000, 25000, 100000):
        satir(f"hesap≥{Y/1000:g}k işlem≥{X/1000:g}k", [d for d in D if d["hes"] >= Y and d["usd"] >= X])
print("\n== yalnız ALTCOIN (BTC ETH SOL HYPE BNB XRP hariç) — seçimli kopyanın evreni")
BUY = {"BTC", "ETH", "SOL", "HYPE", "BNB", "XRP"}
ALT = [d for d in D if d["coin"] not in BUY]
satir("altcoin tümü", ALT); satir("büyük coin tümü", [d for d in D if d["coin"] in BUY])
bantla("ALTCOIN · işlem büyüklüğü", "usd", usdB, ALT)
bantla("ALTCOIN · hesap büyüklüğü", "hes", hesB, ALT)
bantla("ALTCOIN · inanç", "inanc", inB, ALT)
