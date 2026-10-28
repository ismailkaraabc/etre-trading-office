"""İleri test: büyük alım filtresi (ölçütler araclar/ileri_test_buyuk_alim.json — önceden yazıldı, değiştirilmez).
Kullanım:
  python araclar/ileri_test_buyuk_alim.py                 # durum / karar (dosyadaki pencere)
  python araclar/ileri_test_buyuk_alim.py --dogrula BAS BIT  # yöntem doğrulama: geçmiş pencerede aynı hesap (karar değildir)
"""
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
# 24 Eki: varsayılan buyuk_alim_v2 (v1 verisi GT mumlarıyla kirlenmişti); arşiv için --v1
K = json.loads((KOK / "araclar" / ("ileri_test_buyuk_alim.json" if "--v1" in sys.argv else "ileri_test_buyuk_alim_v2.json"))
               .read_text(encoding="utf-8"))
BAS, BIT = K["pencere"]["baslangic_ts"], K["pencere"]["bitis_ts"]
DOGRULA = "--dogrula" in sys.argv
if DOGRULA:
    i = sys.argv.index("--dogrula")
    BAS, BIT = float(sys.argv[i + 1]), float(sys.argv[i + 2])

c = sqlite3.connect(str(KOK / "veri" / "etre2.db"))
c.row_factory = sqlite3.Row


def lik(r):
    try:
        v = json.loads(r["durum_json"] or "{}").get("lik")
    except (TypeError, ValueError):
        v = None
    return v if v is not None else r["tlik"]


def grup(r):
    bant = r["kayma_pct"] is None or r["kayma_pct"] <= 0.03
    if not bant:
        return None
    return "A" if (lik(r) or 0) >= 30000 and (r["usd"] or 0) >= 3000 else "B"


# 24 Eki: hesap etre2/ileri_test.py'de (panel/Telegram aynı fonksiyonu kullanır); aşağıdaki ayrıntılı döküm aynı kalır
kapali = [dict(r) for r in c.execute(
    "SELECT l.sonuc, l.acilis_ts, p.kayma_pct, p.durum_json, s.usd, t.likidite tlik FROM lab_sonuc l"
    " JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id LEFT JOIN token t ON t.mint=p.varlik"
    " WHERE l.taraf='spot' AND l.kol='ana' AND l.kaynak<>'gecmis' AND l.acilis_ts>=? AND l.acilis_ts<?", (BAS, BIT))]
acik = [dict(r) for r in c.execute(
    "SELECT p.kayma_pct, p.durum_json, s.usd, t.likidite tlik FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id"
    " LEFT JOIN token t ON t.mint=p.varlik WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='acik'"
    " AND p.acilis_ts>=? AND p.acilis_ts<?", (BAS, BIT))]
G = defaultdict(list)
gun = defaultdict(lambda: defaultdict(list))
for r in kapali:
    g = grup(r)
    if g:
        y = max(-1.0, min(3.0, r["sonuc"]))
        G[g].append((y, max(-1.0, min(0.5, r["sonuc"]))))
        gun[time.strftime("%Y-%m-%d", time.localtime(r["acilis_ts"]))][g].append(y)
acik_A = sum(1 for r in acik if grup(r) == "A")

f = lambda t: time.strftime("%m-%d %H:%M", time.localtime(t))
print(f"{K['ad']} · pencere {f(BAS)} – {f(BIT)}" + ("  [DOĞRULAMA: geçmiş pencere, karar değildir]" if DOGRULA else ""))
print(f"  şimdi {f(time.time())} · kapanmış A {len(G['A'])}, B {len(G['B'])} · hâlâ açık A {acik_A}")
for g in ("A", "B"):
    if G[g]:
        y3 = [a for a, _ in G[g]]
        y5 = [b for _, b in G[g]]
        print(f"  {g}: n {len(y3):4}  ort {st.mean(y3)*100:+6.2f}%  medyan {st.median(y3)*100:+6.2f}%  kazanma {sum(x > 0 for x in y3)/len(y3):.0%}"
              f"   (bilgi: +%50 kırpık ort {st.mean(y5)*100:+.2f}%)")
if not (G["A"] and G["B"]):
    print("  sonuç yok (gruplardan biri boş)")
    sys.exit(0)
rnd = random.Random(24)
a, b = [x for x, _ in G["A"]], [x for x, _ in G["B"]]
farklar = sorted(st.mean(rnd.choices(a, k=len(a))) - st.mean(rnd.choices(b, k=len(b))) for _ in range(2000))
alt, ust = farklar[50], farklar[1949]
gunler = [(d, st.mean(v["A"]) > st.mean(v["B"])) for d, v in sorted(gun.items()) if len(v["A"]) >= 5 and len(v["B"]) >= 5]
oran = sum(x for _, x in gunler) / len(gunler) if gunler else 0
print(f"  fark A−B {(st.mean(a) - st.mean(b))*100:+.2f} pt  GA95 [{alt*100:+.2f}, {ust*100:+.2f}]"
      f" · A>B gün {sum(x for _, x in gunler)}/{len(gunler)}")
olcut = [("n(A) ≥ 100", len(a) >= 100), ("ort(A) > 0", st.mean(a) > 0), ("fark GA alt > 0", alt > 0),
         ("A>B gün oranı ≥ %57", bool(gunler) and oran >= 4 / 7 - 1e-9)]
for ad, ok in olcut:
    print(f"    [{'✓' if ok else '✗'}] {ad}")
if DOGRULA:
    sys.exit(0)
if time.time() < BIT or acik_A:
    print(f"  KARAR YOK: pencere {'sürüyor' if time.time() < BIT else 'bitti ama A gölgeleri kapanmadı'} (erken karar yok — ölçüt kuralı)")
elif len(a) < 100:
    print("  KARAR: YETERSİZ VERİ — pencere bir kez 7 gün uzatılabilir (önceden yazılı kural)")
else:
    print("  KARAR: " + ("GEÇTİ — filtre gerçek kurala aday (uygulama kullanıcı onayıyla, önce sim ana masada)"
                         if all(ok for _, ok in olcut) else "GEÇMEDİ — hipotez reddedildi, kural değişmez"))
