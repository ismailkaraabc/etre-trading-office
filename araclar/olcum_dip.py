"""Dip girişi ölçümü (14 Kas 2026, salt okunur): "sinyal anında gir" ile "5 dk içinde %3 geri çekilmeyi bekle" karşılaştırması,
kural büyüklüğündeki lab gölgelerinde (alım ≥3000 $, likidite ≥30k $).

Kollar: ana (okunan fiyat) · kopya (sinyal anında gerçek teklif) · dip3 (dipte okunan fiyat) · dipq (dipte GERÇEK teklif, 14 Kas+).
Sorular:
  1) Geri çekilen gölgelerde dip girişi sinyal anı girişinden ne kadar iyi (aynı gölgede eşli fark)?
  2) Dipte okunan fiyat satın alınabilir miydi (dqf: teklif / dip okuması − 1)?
  3) Hiç geri çekilmeyenler (kaçan koşucular) ne yaptı? Beklemek onları kaçırır.
  4) SİNYAL BAŞINA sonuç: "hemen gir" (kopya) vs "dip bekle" (dipte dipq/dip3, geri çekilmezse 0).
Kullanım: python araclar/olcum_dip.py [--gun 14]
"""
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


def oz(ad, xs):
    if not xs:
        print(f"  {ad:52s} n   0")
        return
    n = len(xs)
    m = sum(xs) / n
    sd = st.pstdev(xs)
    h3 = sorted(xs)[:-3] if n > 6 else None
    print(f"  {ad:52s} n{n:4d} ort {m * 100:+6.2f}% ±{1.96 * sd / math.sqrt(n) * 100:5.2f} med {st.median(xs) * 100:+6.1f}%"
          f" w%{sum(x > 0 for x in xs) / n * 100:3.0f}" + (f" | en iyi 3 hariç {sum(h3) / len(h3) * 100:+6.2f}" if h3 else ""))


def main():
    gun = float(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 14.0
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    bas = max(time.time() - gun * 86400, time.mktime((2026, 11, 9, 21, 30, 0, 0, 0, -1)))      # dip3 kolu 9 Kas 21:30'da eklendi
    P = defaultdict(dict)
    for r in c.execute(
            "SELECT p.id, p.acilis_ts t, p.varlik, p.durum, p.durum_json, s.usd, l.kol, l.sonuc FROM pozisyon p"
            " LEFT JOIN sinyal s ON s.id=p.sinyal_id LEFT JOIN lab_sonuc l ON l.pozisyon_id=p.id AND l.kol IN ('ana','kopya','dip3','dipq')"
            " WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='kapali' AND p.acilis_ts>=?", (bas,)):
        if (r["usd"] or 0) < MIN_USD:
            continue
        v = P[r["id"]]
        if "dj" not in v:
            try:
                v["dj"] = json.loads(r["durum_json"] or "{}")
            except ValueError:
                v["dj"] = {}
            v["t"], v["tok"] = r["t"], r["varlik"]
        if r["kol"]:
            v[r["kol"]] = max(-1.0, min(10.0, r["sonuc"]))
    G = [v for v in P.values() if float(v["dj"].get("lik") or 0) >= MIN_LIK and "ana" in v
         and not any(v["dj"].get(k) for k in ("gec_akis", "ek", "kayip", "fiyat_bozuk", "bayat", "gt_bozuk"))]
    if not G:
        print("kural büyüklüğünde kapanmış gölge yok")
        return 0
    print(f"kural gölgesi {len(G)} · token {len({v['tok'] for v in G})} · {time.strftime('%m-%d %H:%M', time.localtime(min(v['t'] for v in G)))}"
          f" – {time.strftime('%m-%d %H:%M', time.localtime(max(v['t'] for v in G)))}")
    dip = [v for v in G if "dx" in v["dj"]]
    yok = [v for v in G if v["dj"].get("dipn") == "girmedi"]
    once = [v for v in G if v["dj"].get("dipn") == "satis_once"]
    print(f"geri çekildi {len(dip)} (%{len(dip) / len(G) * 100:.0f}) · geri çekilmedi {len(yok)} · trader önce sattı {len(once)}"
          f" · belirsiz {len(G) - len(dip) - len(yok) - len(once)}")

    print("\n== 1) GERİ ÇEKİLEN gölgeler: aynı gölgede kollar")
    oz("ana (sinyal anı, okunan fiyat)", [v["ana"] for v in dip])
    oz("kopya (sinyal anı, gerçek teklif)", [v["kopya"] for v in dip if "kopya" in v])
    oz("dip3 (dipte okunan fiyat)", [v["dip3"] for v in dip if "dip3" in v])
    oz("dipq (dipte GERÇEK teklif)", [v["dipq"] for v in dip if "dipq" in v])
    es = [v["dip3"] - v["kopya"] for v in dip if "dip3" in v and "kopya" in v]
    oz("eşli fark dip3 − kopya", es)
    es = [v["dipq"] - v["kopya"] for v in dip if "dipq" in v and "kopya" in v]
    oz("eşli fark dipq − kopya (asıl soru)", es)
    es = [v["dipq"] - v["dip3"] for v in dip if "dipq" in v and "dip3" in v]
    oz("eşli fark dipq − dip3 (okuma iyimserliği)", es)

    print("\n== 2) Dip okuması satın alınabilir miydi?")
    dqf = [v["dj"]["dqf"] for v in G if v["dj"].get("dqf") is not None]
    if dqf:
        s = sorted(dqf)
        print(f"  teklif / dip okuması − 1: n{len(s)} medyan {st.median(s) * 100:+.2f}% p25 {s[len(s) // 4] * 100:+.2f}% p75 {s[3 * len(s) // 4] * 100:+.2f}%"
              f" · teklif dipten pahalı olan %{sum(x > 0.005 for x in s) / len(s) * 100:.0f}")
    else:
        print("  henüz dipq teklifi yok (kol 14 Kas'ta eklendi)")
    nd = defaultdict(int)
    for v in G:
        if "dqn" in v["dj"] or "dipq" in v["dj"].get("kollar", {}):
            nd[v["dj"].get("dqn") or "acildi"] += 1
    print("  dipq kararları:", dict(nd) or "yok")

    print("\n== 3) GERİ ÇEKİLMEYEN gölgeler (beklersek kaçanlar)")
    oz("ana", [v["ana"] for v in yok])
    oz("kopya (gerçek teklif)", [v["kopya"] for v in yok if "kopya" in v])

    print("\n== 4) SİNYAL BAŞINA sonuç (kopya kolu olan gölgeler; girilmeyen sinyal 0 sayılır)")
    K = [v for v in G if "kopya" in v]
    oz("hemen gir (kopya)", [v["kopya"] for v in K])
    oz("dip bekle, okunan fiyat (dip3; yoksa 0)", [v.get("dip3", 0.0) if "dx" in v["dj"] else 0.0 for v in K])
    # dipq dönemi: kolun ilk karar verdiği gölgeden itibaren (öncesinde kol yoktu; 0 saymak yanıltır)
    dq_bas = min((v["t"] for v in G if "dipq" in v or v["dj"].get("dqn")), default=None)
    Q = [v for v in K if dq_bas is not None and v["t"] >= dq_bas and ("dx" not in v["dj"] or "dipq" in v or v["dj"].get("dqn"))]
    oz("dip bekle, GERÇEK teklif (dipq; yoksa 0)", [v.get("dipq", 0.0) for v in Q])
    oz("  aynı gölgelerde hemen gir (kopya)", [v["kopya"] for v in Q])
    if len(K) > 20:
        T = sorted(v["t"] for v in K)
        orta = T[len(T) // 2]
        for ad, sec in (("1. yarı", lambda v: v["t"] < orta), ("2. yarı", lambda v: v["t"] >= orta)):
            oz(f"{ad}: hemen gir", [v["kopya"] for v in K if sec(v)])
            oz(f"{ad}: dip bekle (dip3; yoksa 0)", [v.get("dip3", 0.0) if "dx" in v["dj"] else 0.0 for v in K if sec(v)])
    print("\nnot: dip3 okunan fiyatla girer (iyimser olabilir); karar için dipq satırları birikmeli. ± değerleri işlemleri bağımsız"
          " sayar; aynı tokendeki gölgeler bağımlıdır, gerçek belirsizlik daha geniştir.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
