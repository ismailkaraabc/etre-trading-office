"""Spot: ana para alındıktan sonra kalan pay süreli kârla (12 sa +%10 ...) satılmasaydı? Salt okunur. 23 Kas (kullanıcı; Neon denetimi S12).
Lab 'sure_yok' kolu (süreli stop + süreli kâr yok; 20 Kas'a kadar) ↔ 'ana', AYNI gölge, yalnız ANA PARANIN ALINDIĞI gölgeler:
ana para sonrası toplam ≥ 1 olduğundan süreli stop zaten tetiklenemez -> fark = kalan payın süreli kârla satılmasının etkisi.
Okunan fiyat yolu (zirveler iyimser olabilir). Kullanım: .venv/Scripts/python.exe -X utf8 araclar/olcum_kalan_pay.py"""
import json, random, sqlite3, statistics as st, sys, time
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True); c.row_factory = sqlite3.Row
bas = time.time() - 35 * 86400
K = {}
for r in c.execute("SELECT pozisyon_id, kol, sonuc, neden, cikis_ts FROM lab_sonuc WHERE taraf='spot' AND kol IN ('ana','sure_yok') AND sonuc IS NOT NULL AND kaynak='v2' AND acilis_ts>=?", (bas,)):
    K.setdefault(r[0], {})[r[1]] = (max(-1.0, min(10.0, r[2])), r[3], r[4])
R = []
for r in c.execute("SELECT p.id, p.varlik, p.acilis_ts, p.durum_json, s.usd FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter='lab' AND p.acilis_ts>=?", (bas,)):
    k = K.get(r["id"])
    if not k or "ana" not in k or "sure_yok" not in k:
        continue
    dj = json.loads(r["durum_json"] or "{}")
    ka = (dj.get("kollar") or {})
    if not (ka.get("ana") or {}).get("a") or not (ka.get("sure_yok") or {}).get("a"):
        continue                                  # iki kolda da ana para alınmış olmalı
    lik = float(dj.get("lik") or 0); oz = dj.get("oz") or {}
    p_, m, y = oz.get("puan"), oz.get("m"), oz.get("yas")
    R.append({"d": k["sure_yok"][0] - k["ana"][0], "a": k["ana"][0], "s": k["sure_yok"][0], "n": k["ana"][1], "ns": k["sure_yok"][1],
              "sa": ((k["ana"][2] or 0) - r["acilis_ts"]) / 3600, "t": r["acilis_ts"], "tok": r["varlik"], "usd": r["usd"] or 0,
              "kural": (r["usd"] or 0) >= 3000 and lik >= 30000,
              "suz": (r["usd"] or 0) >= 3000 and 30000 <= lik <= 1e6 and (p_ is None or p_ >= 45) and (m is None or m > 0) and (y is None or y >= 168)})
def yaz(ad, L):
    if len(L) < 8: print(f"  {ad:44s} n={len(L)}"); return
    L = sorted(L, key=lambda x: x["t"]); d = [x["d"] for x in L]; y = len(d) // 2
    g = {}
    for x in L: g.setdefault(x["tok"], []).append(x["d"])
    ks = list(g); bs = sorted(st.fmean([q for k in random.choices(ks, k=len(ks)) for q in g[k]]) for _ in range(1000))
    print(f"  {ad:44s} n={len(d):5d} tok={len(ks):4d} ana {st.fmean(x['a'] for x in L)*100:+7.2f}% -> tutulsaydı {st.fmean(x['s'] for x in L)*100:+7.2f}% · fark {st.fmean(d)*100:+6.2f} puan "
          f"(H1 {st.fmean(d[:y])*100:+.2f} / H2 {st.fmean(d[y:])*100:+.2f}; en iyi hariç {st.fmean(sorted(d)[:-1])*100:+.2f}; en iyi 3 hariç {st.fmean(sorted(d)[:-3])*100:+.2f}) GA[{bs[25]*100:+.2f}, {bs[975]*100:+.2f}] · tutmak iyi %{sum(1 for q in d if q > 1e-9)/len(d)*100:.0f} kötü %{sum(1 for q in d if q < -1e-9)/len(d)*100:.0f}")
print(f"ana para alınmış, iki kolu da olan gölge: {len(R)}")
yaz("hepsi (tüm boyutlar)", R)
yaz("ana kol süreli kârla çıkmış olanlar", [x for x in R if x["n"] == "sureli_kar"])
yaz("  … bunlardan çıkış 11–13. saatte", [x for x in R if x["n"] == "sureli_kar" and 11 <= x["sa"] <= 13.5])
yaz("ana kol başka nedenle çıkmış", [x for x in R if x["n"] != "sureli_kar"])
yaz("kural büyüklüğü (≥3000 $, lik ≥30 bin)", [x for x in R if x["kural"]])
yaz("yürürlükteki süzgeçlerden geçen", [x for x in R if x["suz"]])
sk = [x for x in R if x["n"] == "sureli_kar"]
from collections import Counter
print("  süreli kârla çıkanlarda, tutulsaydı kalan pay nasıl kapanırdı:", Counter(x["ns"] for x in sk).most_common(6))
for ad, f in (("kalan pay sonradan KAR MERDİVENİNE (3x+) ulaştı", lambda x: (x["ns"] or "").startswith("kar_")), ("zirveden düşüşle çıktı", lambda x: x["ns"] == "zirve"), ("48 sa doldu", lambda x: x["ns"] == "maks_sure"), ("trader sattı", lambda x: x["ns"] in ("trader_satti", "ayna"))):
    yaz("   " + ad, [x for x in sk if f(x)])
