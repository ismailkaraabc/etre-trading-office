"""Kontrol grubu ölçümü (14 Kas 2026, salt okunur): izlenen trader'ların kural büyüklüğündeki alımları, listemizde OLMAYAN
cüzdanların aynı büyüklükteki alımlarından iyi mi?

İki grup aynı yoldan ölçülür: lab gölgesi (taze fiyat, alım ≥3000 $, likidite ≥30k $). Karşılaştırma SABİT UFUKLU getiriyle yapılır
(giriş fiyatından 30 dk / 2 sa / 6 sa sonraki dakika mumu; maliyet düşülmez): çıkış kuralı ve trader satışı karışmaz
(kontrol grubunda trader'ın satışı izlenmiyor). Ayrıca gerçek teklifli 'kopya' kolunun sonucu gösterilir (kontrolde ayna satış
yok: yalnız bilgi).
  izlenen : trader_id listemizde, kontrol/ek/geç akış işaretsiz gölgeler
  kontrol : durum_json.kontrol = 1 (etre2/zincir/pumpakis.py _kontrol_aday; pump.fun + PumpSwap akışı)
  kontrol-temiz : kontrol gölgesinin tokeninde ±30 dk içinde izlenen bir trader'ın ≥1000 $ alımı YOK (gerçekten "bizim görmediğimiz")
Kullanım: python araclar/olcum_kontrol.py [--gun 7]
"""
import bisect
import json
import math
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
MIN_USD, MIN_LIK = 3000.0, 30000.0
UFUK = ((30, "30 dk"), (120, "2 sa"), (360, "6 sa"))      # lab, kural gölgesinin tokenini 6 sa fiyatlar (SpotLab.UFUK_IZLE_SN)


def oz(ad, xs):
    if not xs:
        return f"  {ad:34s} n   0"
    n = len(xs)
    sd = st.pstdev(xs)
    return (f"  {ad:34s} n{n:4d} ort {sum(xs) / n * 100:+6.2f}% ±{1.96 * sd / math.sqrt(n) * 100:5.2f} med {st.median(xs) * 100:+6.1f}%"
            f" w%{sum(x > 0 for x in xs) / n * 100:3.0f}")


def main():
    gun = float(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 7.0
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    bas = time.time() - gun * 86400
    G = []
    for r in c.execute("SELECT p.id, p.acilis_ts t, p.varlik, p.giris_fiyat g, p.durum_json, p.trader_id, s.usd FROM pozisyon p"
                       " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter='lab' AND p.acilis_ts>=?", (bas,)):
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            continue
        usd = d.get("ausd") or r["usd"] or 0
        if usd < MIN_USD or float(d.get("lik") or 0) < MIN_LIK or not r["g"]:
            continue
        if any(d.get(k) for k in ("gec_akis", "ek", "fiyat_bozuk", "bayat", "gt_bozuk")):
            continue
        # 18 Kas: --pump -> yalnız pump.fun kökenli tokenler (mint '...pump'); kontrol grubu yalnız pump.fun + PumpSwap akışından
        # geldiği için izlenenlerle AYNI token evreninde karşılaştırma (aksi halde fark token türünden gelebilir)
        if "--pump" in sys.argv and not str(r["varlik"]).endswith("pump"):
            continue
        G.append(dict(id=r["id"], t=r["t"], tok=r["varlik"], g=r["g"], grup="kontrol" if d.get("kontrol") else "izlenen", usd=usd))
    if not G:
        print("kural büyüklüğünde gölge yok")
        return 0
    # kontrol-temiz: tokende ±30 dk içinde izlenen trader'ın ≥1000 $ alımı var mı
    for e in G:
        if e["grup"] == "kontrol":
            e["temiz"] = not c.execute("SELECT 1 FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND usd>=1000 AND ts BETWEEN ? AND ?"
                                       " LIMIT 1", (e["tok"], e["t"] - 1800, e["t"] + 1800)).fetchone()
    # sabit ufuklu getiriler (dakika mumlarından)
    mum = {}
    for tok in {e["tok"] for e in G}:
        rows = c.execute("SELECT ts, c FROM mum WHERE varlik=? AND ts>=? ORDER BY ts", (tok, int(bas))).fetchall()
        mum[tok] = ([x[0] for x in rows], [x[1] for x in rows])
    now = time.time()
    for e in G:
        ts, cs = mum[e["tok"]]
        for dk, _ in UFUK:
            hedef = e["t"] + dk * 60
            if hedef > now or not ts:
                continue
            i = bisect.bisect_left(ts, hedef)
            # en yakın mum: hedefe en çok 10 dk uzak (token ölmüşse / fiyat akışı kesilmişse ölçülmez)
            aday = [j for j in (i - 1, i) if 0 <= j < len(ts) and abs(ts[j] - hedef) <= 600]
            if aday:
                j = min(aday, key=lambda k: abs(ts[k] - hedef))
                e[dk] = max(-1.0, min(10.0, cs[j] / e["g"] - 1))
    kopya = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol IN ('kopya','kopya:kontrol:gec')"
                       " AND acilis_ts>=?", (bas,)):
        kopya[r["pozisyon_id"]] = max(-1.0, min(10.0, r["sonuc"]))
    iz = [e for e in G if e["grup"] == "izlenen"]
    ko = [e for e in G if e["grup"] == "kontrol"]
    kt = [e for e in ko if e.get("temiz")]
    print(f"son {gun:g} gün · izlenen {len(iz)} gölge / {len({e['tok'] for e in iz})} token · kontrol {len(ko)} gölge / "
          f"{len({e['tok'] for e in ko})} token (temiz {len(kt)})")
    if ko:
        print(f"kontrol dönemi: {time.strftime('%m-%d %H:%M', time.localtime(min(e['t'] for e in ko)))} – "
              f"{time.strftime('%m-%d %H:%M', time.localtime(max(e['t'] for e in ko)))}")
        k0 = min(e["t"] for e in ko)
        iz_d = [e for e in iz if e["t"] >= k0]
    else:
        print("henüz kontrol gölgesi yok (kol 14 Kas'ta eklendi)")
        iz_d = iz
    for dk, ad in UFUK:
        print(f"\n== {ad} sonraki getiri (giriş fiyatına göre, maliyetsiz)")
        print(oz("izlenen (bütün dönem)", [e[dk] for e in iz if dk in e]))
        print(oz("izlenen (kontrolle aynı dönem)", [e[dk] for e in iz_d if dk in e]))
        print(oz("kontrol", [e[dk] for e in ko if dk in e]))
        print(oz("kontrol-temiz", [e[dk] for e in kt if dk in e]))
        a, b = [e[dk] for e in iz_d if dk in e], [e[dk] for e in ko if dk in e]
        if len(a) >= 20 and len(b) >= 20:
            fark = sum(a) / len(a) - sum(b) / len(b)
            se = math.sqrt(st.pvariance(a) / len(a) + st.pvariance(b) / len(b))
            print(f"  fark izlenen − kontrol: {fark * 100:+.2f} puan ± {1.96 * se * 100:.2f}")
    print("\n== gerçek teklifli 'kopya' kolu (kontrolde trader satışı izlenmez: yalnız bilgi)")
    print(oz("izlenen (aynı dönem)", [kopya[e["id"]] for e in iz_d if e["id"] in kopya]))
    print(oz("kontrol", [kopya[e["id"]] for e in ko if e["id"] in kopya]))
    print("\nnot: 14 Kas 18:30 öncesi gölgelerde ileri fiyat yalnız gölge açıkken kaydedildi (erken kapananlar eksik: o dönemin"
          " 'izlenen' satırı iyimser olabilir); karşılaştırma için 'kontrolle aynı dönem' satırına bakın.")
    print("not: ± işlemleri bağımsız sayar; aynı tokendeki gölgeler bağımlıdır (gerçek belirsizlik daha geniş). Karar için her grupta"
          " ≥100 gölge ve ≥30 token beklenmeli.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
