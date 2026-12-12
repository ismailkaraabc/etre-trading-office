"""Ana masa seçimli kopya işlemlerinde aday süzgeçler + lab'da 'seçilmiş trader' evreni (ana masada işlem açmış trader'lar)."""
import sqlite3, sys, json, time, statistics as st
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
K = str(Path(__file__).resolve().parent.parent / "veri") + "\\"
c = sqlite3.connect(f"file:{K}etre2.db?mode=ro", uri=True, timeout=10); c.row_factory = sqlite3.Row
now = time.time()
R = [dict(r) for r in c.execute(
    "SELECT p.*, s.usd s_usd, s.ekstra s_eks FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id"
    " WHERE p.taraf='kaldirac' AND p.defter='ana' AND json_extract(p.durum_json,'$.secim')=1 AND p.durum IN ('kapali','acik')")]
for r in R:
    e = json.loads(r["s_eks"] or "{}")
    r["hes"] = float(e.get("hesap") or 0); r["tlev"] = float(e.get("kaldirac") or 0); r["usd"] = float(r["s_usd"] or 0)
    r["inanc"] = r["usd"] / r["hes"] if r["hes"] else None
    # $ sonucu: kapalıysa pnl, açıksa işaretli (son_x = teminat getirisi?) -> maliyet × son_x yaklaşık
    r["k"] = r["pnl"] if r["durum"] == "kapali" else (r["maliyet"] or 0) * (r["son_x"] or 0) * (r["kalan"] / r["miktar"] if r["miktar"] else 1) + json.loads(r["durum_json"]).get("gr", 0)
def ozet(ad, G):
    if not G: print(f"  {ad:34s} n  0"); return
    k = [g["k"] for g in G]
    print(f"  {ad:34s} n{len(G):3d} toplam {sum(k):+7.2f}$ ort {st.fmean(k):+.3f}$ med {st.median(k):+.3f} w%{100*sum(x>0 for x in k)/len(k):.0f}"
          f" | L n{sum(g['yon']=='long' for g in G)} {sum(g['k'] for g in G if g['yon']=='long'):+.2f} · S n{sum(g['yon']=='short' for g in G)} {sum(g['k'] for g in G if g['yon']=='short'):+.2f}")
print(f"SEÇİMLİ KOPYA ana masa: {len(R)} işlem (kapalı+açık, açıklar anlık değerle)")
ozet("tümü", R)
ozet("yalnız kapalı", [r for r in R if r["durum"] == "kapali"])
print("- trader kaldıracı"); ozet("≤5x", [r for r in R if r["tlev"] <= 5]); ozet("6–10x", [r for r in R if 5 < r["tlev"] <= 10]); ozet("≥11x", [r for r in R if r["tlev"] > 10])
print("- inanç (işlem$/hesap$)")
for a, b in ((0, 0.02), (0.02, 0.5), (0.5, 1.5), (1.5, 1e9)): ozet(f"{a:g}–{b:g}", [r for r in R if r["inanc"] is not None and a <= r["inanc"] < b])
print("- trader işlem büyüklüğü $")
for a, b in ((0, 250), (250, 1000), (1000, 5000), (5000, 25000), (25000, 1e12)): ozet(f"{a:g}–{b:g}", [r for r in R if a <= r["usd"] < b])
print("- trader hesabı $")
for a, b in ((0, 1000), (1000, 10000), (10000, 100000), (100000, 1e6), (1e6, 1e12)): ozet(f"{a:g}–{b:g}", [r for r in R if a <= r["hes"] < b])
print("- giriş gecikmesi"); ozet("<5 sn (WS / taze)", [r for r in R if (r["gecikme_sn"] or 0) < 5]); ozet("5–100 sn", [r for r in R if 5 <= (r["gecikme_sn"] or 0) < 100]); ozet("≥100 sn (yoklama)", [r for r in R if (r["gecikme_sn"] or 0) >= 100])
print("- süre");
for a, b in ((0, 1), (1, 6), (6, 24), (24, 49)): ozet(f"{a}–{b} sa", [r for r in R if a <= ((r["kapanis_ts"] or now) - r["acilis_ts"]) / 3600 < b])
print("- trader başına (≥3 işlem)")
g = defaultdict(list)
for r in R: g[r["trader_id"]].append(r)
for tid, G in sorted(g.items(), key=lambda kv: sum(x["k"] for x in kv[1])):
    if len(G) >= 3:
        ad = c.execute("SELECT ad FROM trader WHERE id=?", (tid,)).fetchone()[0]
        ozet(f"{ad[:14]} hes~{st.median(x['hes'] for x in G):.0f}", G)
print(f"trader sayısı {len(g)}; tek işlemli {sum(len(v)==1 for v in g.values())}")
print("- coin başına en kötü/iyi")
g = defaultdict(list)
for r in R: g[r["varlik"]].append(r)
L = sorted(((sum(x["k"] for x in v), k, len(v)) for k, v in g.items()))
print("   en kötü:", [(k, n, round(s, 2)) for s, k, n in L[:6]]); print("   en iyi:", [(k, n, round(s, 2)) for s, k, n in L[-6:]])
print("- gün"); g = defaultdict(list)
for r in R: g[time.strftime("%m-%d", time.localtime(r["acilis_ts"]))].append(r)
for k, v in sorted(g.items()): ozet(k, v)
# atlanan secim_siniri sinyalleri: lab ikizi nasıl gitti?
print("\nSEÇİM SINIRI yüzünden atlanan açılışların lab sonucu (kaldıraçsız, kol ana):")
rows = c.execute("SELECT s.karar_neden kn, COUNT(*) n, AVG(l.sonuc/p.kaldirac) o FROM sinyal s JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab'"
                 " JOIN lab_sonuc l ON l.pozisyon_id=p.id AND l.kol='ana' WHERE s.taraf='kaldirac' AND s.karar='atlandi' AND s.ts>? GROUP BY 1 ORDER BY n DESC", (now - 7 * 86400,)).fetchall()
for r in rows: print(f"   {r['kn']:20s} n{r['n']:4d} ort {100*(r['o'] or 0):+.2f}%")
rows = c.execute("SELECT COUNT(*) n, AVG(l.sonuc/p.kaldirac) o FROM sinyal s JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab'"
                 " JOIN lab_sonuc l ON l.pozisyon_id=p.id AND l.kol='ana' WHERE s.taraf='kaldirac' AND s.karar='acildi' AND s.ts>?", (now - 7 * 86400,)).fetchone()
print(f"   açılanların lab ikizi: n{rows['n']} ort {100*(rows['o'] or 0):+.2f}%")
