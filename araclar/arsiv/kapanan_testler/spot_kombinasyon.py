"""2 Kas: spot yeni kombinasyon ölçümü (kullanıcı: 3000$+ alanların diğer alımları, birikimli alım, alım/likidite oranı,
trader'ın normaline göre büyüklük). Temiz lab (29 Eki 16:11+, lab_sonuc kol='ana', bant içi kayma ≤%3, token başına ilk
gölge, sonuç [-1,3] kırpık). Zaman ikiye bölünür: iki yarıda da aynı yönde olmayan bulgu sayılmaz."""
import json, sqlite3, statistics as st, sys, random
from collections import defaultdict
TEMIZ = 1793279460
c = sqlite3.connect("file:veri/etre2.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
R = [dict(r) for r in c.execute("""SELECT l.sonuc, l.acilis_ts, p.varlik, p.trader_id, p.kayma_pct, p.durum_json, s.usd, s.kaynak
  FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id
  WHERE l.taraf='spot' AND l.kol=? AND l.kaynak<>'gecmis' AND l.acilis_ts>=? AND l.sonuc IS NOT NULL ORDER BY l.acilis_ts""", (sys.argv[1] if len(sys.argv) > 1 else 'ana', TEMIZ))]
for r in R:
    r["y"] = max(-1, min(3, r["sonuc"])); r["lik"] = (json.loads(r["durum_json"] or "{}").get("lik"))
R = [r for r in R if (r["kayma_pct"] is None or r["kayma_pct"] <= 0.03) and r["lik"] is not None]
t0, t1 = R[0]["acilis_ts"], R[-1]["acilis_ts"]; orta = (t0 + t1) / 2
print(f"temiz gölge n={len(R)}  {((t1-t0)/86400):.1f} gün")
# büyük alıcılar: dönem içinde (veya önce) en az bir ≥3000$ alım yapmış trader
tum = c.execute("SELECT trader_id, MIN(ts) t FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>=3000 GROUP BY trader_id").fetchall()
buyuk_ilk = {r[0]: r[1] for r in tum}
# trader medyan alım (sinyal geçmişi)
med = {}
for tid, u in c.execute("SELECT trader_id, usd FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>0"):
    med.setdefault(tid, []).append(u)
med = {k: st.median(v) for k, v in med.items() if len(v) >= 5}
def tekil(rs):
    g = {}
    for r in rs: g.setdefault(r["varlik"], r)
    return list(g.values())
def rap(ad, f):
    rs = tekil([r for r in R if f(r)])
    if len(rs) < 15: print(f"{ad:58s} n={len(rs)}"); return
    y = [r["y"] for r in rs]; a = [r["y"] for r in rs if r["acilis_ts"] < orta]; b = [r["y"] for r in rs if r["acilis_ts"] >= orta]
    rnd = random.Random(1); bs = sorted(st.fmean(rnd.choices(y, k=len(y))) for _ in range(1000))
    print(f"{ad:58s} n={len(rs):4d} ort={st.fmean(y)*100:+6.1f}% med={st.median(y)*100:+5.1f}% GA90[{bs[50]*100:+.1f},{bs[950]*100:+.1f}]"
          f"  1.yarı {st.fmean(a)*100 if a else 0:+.1f}%(n{len(a)}) 2.yarı {st.fmean(b)*100 if b else 0:+.1f}%(n{len(b)})")
L = lambda r: r["lik"] >= 30000
print("--- referans")
rap("KURAL: ≥3000$ & lik≥30k", lambda r: r["usd"] >= 3000 and L(r))
rap("tüm likit (lik≥30k) alımlar", lambda r: L(r))
print("--- 1) büyük alıcıların (bir kez ≥3000$ almış) diğer alımları, likit")
rap("büyük alıcı · 1000–3000$ · likit", lambda r: r["trader_id"] in buyuk_ilk and 1000 <= r["usd"] < 3000 and L(r))
rap("büyük alıcı · 300–1000$ · likit", lambda r: r["trader_id"] in buyuk_ilk and 300 <= r["usd"] < 1000 and L(r))
rap("büyük alıcı · <300$ · likit", lambda r: r["trader_id"] in buyuk_ilk and r["usd"] < 300 and L(r))
rap("büyük alıcı OLMAYAN · 1000–3000$ · likit", lambda r: r["trader_id"] not in buyuk_ilk and 1000 <= r["usd"] < 3000 and L(r))
rap("büyük alıcı (ÖNCEDEN, sızıntısız) · 1000–3000$ · likit", lambda r: buyuk_ilk.get(r["trader_id"], 9e18) < r["acilis_ts"] and 1000 <= r["usd"] < 3000 and L(r))
rap("büyük alıcı (ÖNCEDEN) · 300–1000$ · likit", lambda r: buyuk_ilk.get(r["trader_id"], 9e18) < r["acilis_ts"] and 300 <= r["usd"] < 1000 and L(r))
print("--- 2) 2000$+ bandı")
rap("2000–3000$ · likit", lambda r: 2000 <= r["usd"] < 3000 and L(r))
rap("2000–3000$ · lik≥100k", lambda r: 2000 <= r["usd"] < 3000 and r["lik"] >= 100000)
print("--- 3) alım / likidite oranı")
for a, b in ((0, .01), (.01, .03), (.03, .1), (.1, 9)):
    rap(f"alım/lik %{a*100:g}–{b*100:g} · alım≥1000$ · lik≥10k", lambda r, a=a, b=b: r["usd"] >= 1000 and r["lik"] >= 10000 and a <= r["usd"] / r["lik"] < b)
print("--- 4) trader'ın normaline göre (alım / trader medyanı)")
for a, b in ((0, 1), (1, 3), (3, 10), (10, 1e9)):
    rap(f"normalin {a:g}–{b:g} katı · alım≥500$ · likit", lambda r, a=a, b=b: r["usd"] >= 500 and L(r) and r["trader_id"] in med and a <= r["usd"] / med[r["trader_id"]] < b)
print("--- 5) büyük alım ama sığ")
rap("≥3000$ · lik 10–30k", lambda r: r["usd"] >= 3000 and 10000 <= r["lik"] < 30000)
rap("≥3000$ · lik ≥100k", lambda r: r["usd"] >= 3000 and r["lik"] >= 100000)
rap("≥5000$ · likit", lambda r: r["usd"] >= 5000 and L(r))
rap("≥10000$ · likit", lambda r: r["usd"] >= 10000 and L(r))
