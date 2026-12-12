"""2 Kas (kullanıcı: "sadece kâr edecek işlemler açılsın"): her spot giriş kuralı iki kolda (lab ana: orta fiyat, kopya: gerçek
Jupiter teklifi) ve verinin iki zaman yarısında ayrı ölçülür. Kural ancak dördünde de artıysa ve kopya n ≥ 15 ise 'GEÇER'.
5 Kas DÜZELTME: önceden token başına yalnız İLK gölge sayılıyordu; masa ise her alımı alır. 1000–2000$ lik≥100k bu yüzden +%10 "geçiyordu",
tüm gölgelerde −%4, ana masada −%5,7 (n25). Artık bütün gölgeler sayılır; 'taze' = tokende son 24 sa içinde ≥1000$ izlenen alım yok."""
import json, random, sqlite3, statistics as st, sys
sys.stdout.reconfigure(encoding="utf-8")   # 3 Kas: Windows konsolu cp1254 -> ≥ / — karakterlerinde çöküyordu
TEMIZ = 1793279460
c = sqlite3.connect("file:veri/etre2.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
def yukle(kol):
    R = [dict(r) for r in c.execute("""SELECT l.sonuc, l.acilis_ts, p.varlik, p.kayma_pct, p.durum_json, s.usd, s.trader_id, s.ts FROM lab_sonuc l
      JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol=? AND l.kaynak<>'gecmis'
      AND l.acilis_ts>=? AND l.sonuc IS NOT NULL ORDER BY l.acilis_ts""", (kol, TEMIZ))]
    out, son, g = [], {}, {}
    for v, ts in c.execute("SELECT varlik, ts FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>=1000 ORDER BY ts"):
        g.setdefault(v, []).append(ts)
    for r in R:
        r["taze"] = not any(r["ts"] - 86400 <= x < r["ts"] - 1 for x in g.get(r["varlik"], ()))
        lik = json.loads(r["durum_json"] or "{}").get("lik")
        # 3 Kas: aynı trader aynı tokene son 24 saatte yeniden girdiyse 'tekrar' (MPLX: tek cüzdan 8 tur, kâr yok)
        k = (r["trader_id"], r["varlik"]); r["tekrar"] = r["acilis_ts"] - son.get(k, 0) < 86400; son[k] = r["acilis_ts"]
        if lik is None or not (r["kayma_pct"] is None or r["kayma_pct"] <= 0.03): continue
        r["lik"], r["y"] = float(lik), max(-1, min(3, r["sonuc"])); out.append(r)
    return out
A, K = yukle("ana"), yukle("kopya")
t0, t1 = A[0]["acilis_ts"], A[-1]["acilis_ts"]; orta = (t0 + t1) / 2
def ozet(rs):
    y = [r["y"] for r in rs]
    if not y: return None
    a = [r["y"] for r in rs if r["acilis_ts"] < orta]; b = [r["y"] for r in rs if r["acilis_ts"] >= orta]
    rnd = random.Random(3); bs = sorted(st.fmean(rnd.choices(y, k=len(y))) for _ in range(1000)) if len(y) > 2 else [0]*1000
    return dict(n=len(y), ort=st.fmean(y), ga=bs[50], y1=st.fmean(a) if a else None, n1=len(a), y2=st.fmean(b) if b else None, n2=len(b))
KURAL = {
 "AKTİF: taze (≥3000$ lik≥30k | ≥1000$ lik≥100k)": lambda r: r["taze"] and ((r["usd"] >= 3000 and r["lik"] >= 30000) or (r["usd"] >= 1000 and r["lik"] >= 100000)),
 "tekrar (≥3000$ lik≥30k | ≥1000$ lik≥100k)": lambda r: not r["taze"] and ((r["usd"] >= 3000 and r["lik"] >= 30000) or (r["usd"] >= 1000 and r["lik"] >= 100000)),
 "buyuk ≥3000$ lik≥30k": lambda r: r["usd"] >= 3000 and r["lik"] >= 30000,
 "buyuk ≥3000$ lik≥100k": lambda r: r["usd"] >= 3000 and r["lik"] >= 100000,
 "buyuk ≥3000$ lik 30–100k": lambda r: r["usd"] >= 3000 and 30000 <= r["lik"] < 100000,
 "bant 1000–2000$ lik≥30k": lambda r: 1000 <= r["usd"] < 2000 and r["lik"] >= 30000,
 "bant 1000–2000$ lik≥100k": lambda r: 1000 <= r["usd"] < 2000 and r["lik"] >= 100000,
 "oran ≥1000$ lik≥10k alım/lik≥10%": lambda r: r["usd"] >= 1000 and r["lik"] >= 10000 and r["usd"] / r["lik"] >= 0.10,
 "≥5000$ lik≥30k": lambda r: r["usd"] >= 5000 and r["lik"] >= 30000,
 # 3 Kas ölçüm: aktif iki kuralda tek cüzdanın aynı tokene 24 sa içinde yeniden girişi ayrı sayılır (deploy değil, ölçüm)
 "buyuk ≥3000$ lik≥30k · ilk giriş": lambda r: r["usd"] >= 3000 and r["lik"] >= 30000 and not r["tekrar"],
 "buyuk ≥3000$ lik≥30k · tekrar": lambda r: r["usd"] >= 3000 and r["lik"] >= 30000 and r["tekrar"],
 "bant 1000–2000$ lik≥100k · ilk giriş": lambda r: 1000 <= r["usd"] < 2000 and r["lik"] >= 100000 and not r["tekrar"],
 "bant 1000–2000$ lik≥100k · tekrar": lambda r: 1000 <= r["usd"] < 2000 and r["lik"] >= 100000 and r["tekrar"],
}
f = lambda v: "—" if v is None else f"{v*100:+.1f}%"
print(f"lab n={len(A)} kopya n={len(K)} gün={(t1-t0)/86400:.1f}")
for ad, fn in KURAL.items():
    a, k = ozet([r for r in A if fn(r)]), ozet([r for r in K if fn(r)])
    gecer = bool(a and k and k["n"] >= 15 and all(x is not None and x > 0 for x in (a["y1"], a["y2"], k["y1"], k["y2"])))
    print(f"{ad:36s} LAB n{a['n'] if a else 0:3d} {f(a and a['ort'])} [1.y {f(a and a['y1'])} 2.y {f(a and a['y2'])}] GA5 {f(a and a['ga'])}"
          f" | KOPYA n{k['n'] if k else 0:3d} {f(k and k['ort'])} [1.y {f(k and k['y1'])}/{k['n1'] if k else 0} 2.y {f(k and k['y2'])}/{k['n2'] if k else 0}] -> {'GEÇER' if gecer else 'kalmaz'}")
print("ana masa gerçek sonuçlar (havuz dönemi, kurala göre):")
for r in c.execute("SELECT COALESCE(s.karar_neden,'kural_buyuk') k, COUNT(*) n, AVG(p.sonuc_pct) o, SUM(p.pnl) pnl FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter IN ('ana','ana_arsiv') AND p.durum='kapali' AND p.acilis_ts>1793375820 GROUP BY 1"):
    print(" ", dict(r))
