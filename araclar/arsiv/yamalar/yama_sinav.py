from pathlib import Path
K = Path(__file__).resolve().parents[1] / "araclar/kural_sinav.py"
t = K.read_text(encoding="utf-8")
def d(a, b):
    global t
    assert t.count(a) == 1, a
    t = t.replace(a, b)
d('''Jupiter teklifi) ve verinin iki zaman yarısında ayrı ölçülür. Kural ancak dördünde de artıysa ve kopya n ≥ 15 ise 'GEÇER'."""
''', '''Jupiter teklifi) ve verinin iki zaman yarısında ayrı ölçülür. Kural ancak dördünde de artıysa ve kopya n ≥ 15 ise 'GEÇER'.
5 Kas DÜZELTME: önceden token başına yalnız İLK gölge sayılıyordu; masa ise her alımı alır. 1000–2000$ lik≥100k bu yüzden +%10 "geçiyordu",
tüm gölgelerde −%4, ana masada −%5,7 (n25). Artık bütün gölgeler sayılır; 'taze' = tokende son 24 sa içinde ≥1000$ izlenen alım yok."""
''')
d('''    out, son = [], {}
    for r in R:
''', '''    out, son, g = [], {}, {}
    for v, ts in c.execute("SELECT varlik, ts FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>=1000 ORDER BY ts"):
        g.setdefault(v, []).append(ts)
    for r in R:
        r["taze"] = not any(r["ts"] - 86400 <= x < r["ts"] - 1 for x in g.get(r["varlik"], ()))
''')
d('''p.durum_json, s.usd, s.trader_id FROM''', '''p.durum_json, s.usd, s.trader_id, s.ts FROM''')
d('''    g = {}
    for r in rs: g.setdefault(r["varlik"], r)
    rs = list(g.values()); y = [r["y"] for r in rs]
''', '''    y = [r["y"] for r in rs]
''')
d('''KURAL = {
''', '''KURAL = {
 "AKTİF: taze (≥3000$ lik≥30k | ≥1000$ lik≥100k)": lambda r: r["taze"] and ((r["usd"] >= 3000 and r["lik"] >= 30000) or (r["usd"] >= 1000 and r["lik"] >= 100000)),
 "tekrar (≥3000$ lik≥30k | ≥1000$ lik≥100k)": lambda r: not r["taze"] and ((r["usd"] >= 3000 and r["lik"] >= 30000) or (r["usd"] >= 1000 and r["lik"] >= 100000)),
''')
K.write_text(t, encoding="utf-8")
