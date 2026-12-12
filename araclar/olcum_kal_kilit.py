"""Kaldıraç KÂR KİLİDİ ölçümü (28 Kas) — salt okunur.

Aynı gölgede 'canli' (yürürlükteki kural: ayna + fiyat stopu + maks saat) ile kâr kilidi ölçüm kollarının (canli_sk süreli kâr,
canli_ss süreli stop, canli_zv zirve kilidi; kurallar.KAL_KILIT) EŞLİ farkı. Yalnız açılış anında seçili gölgeler; birim fiyat
getirisi (sonuc / kaldirac). Eşli olduğu için piyasa (BTC) hareketi farktan düşer.

ÖNCEDEN YAZILAN ÖLÇÜT (bir kol kural adayı sayılır):
  en az 150 eşli gölge / 25 coin / 10 gün · fark ortalaması > 0 · iki zaman yarısı da > 0 · coin kümeli %95 GA alt ucu > 0 ·
  farka en çok katkı yapan 3 trader çıkınca da > 0.
Üç kol birlikte sınandığı için tek kolun geçmesi zayıf kanıttır; karar kullanıcıda.

Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_kal_kilit.py [--gun 30] [--hepsi]
"""
from __future__ import annotations

import argparse
import datetime as dt
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.kurallar import KAL_KILIT  # noqa: E402


def ga(P: list[dict], f, n: int = 2000) -> tuple[float, float]:
    """Coin kümeli bootstrap %95 güven aralığı (aynı coindeki gölgeler birlikte çekilir)."""
    cl: dict = {}
    for d in P:
        cl.setdefault(d["coin"], []).append(f(d))
    K = list(cl.values())
    rnd = random.Random(7)
    out = sorted(st.fmean([x for _ in K for x in rnd.choice(K)]) for _ in range(n))
    return out[int(.025 * n)], out[int(.975 * n)]


def rapor(ad: str, P: list[dict], f) -> dict | None:
    if len(P) < 5:
        print(f"{ad:26} n{len(P):4}  (veri az)")
        return None
    v = [f(d) for d in P]
    orta = sorted(d["ts"] for d in P)[len(P) // 2]
    h1 = [f(d) for d in P if d["ts"] < orta]
    h2 = [f(d) for d in P if d["ts"] >= orta]
    a, b = ga(P, f)
    tr: dict = {}
    for d in P:
        tr.setdefault(d["tr"], []).append(f(d))
    en = sorted(tr, key=lambda t: -sum(tr[t]))[:3]
    h3 = [f(d) for d in P if d["tr"] not in en] or [0.0]
    gun = (max(d["ts"] for d in P) - min(d["ts"] for d in P)) / 86400
    o = {"n": len(v), "coin": len({d["coin"] for d in P}), "gun": gun, "ort": st.fmean(v), "h1": st.fmean(h1) if h1 else 0.0,
         "h2": st.fmean(h2) if h2 else 0.0, "ga": (a, b), "haric3": st.fmean(h3)}
    print(f"{ad:26} n{o['n']:4} / {o['coin']:3} coin / {gun:4.1f} g  ort {o['ort'] * 100:+.3f}%  H1 {o['h1'] * 100:+.3f} / H2 {o['h2'] * 100:+.3f}"
          f"  GA {a * 100:+.2f}..{b * 100:+.2f}  en iyi 3 trader hariç {o['haric3'] * 100:+.3f}")
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=float, default=30.0)
    ap.add_argument("--hepsi", action="store_true", help="açılışta seçili olmayan gölgeler de")
    a = ap.parse_args()
    kollar = ("canli", *KAL_KILIT)
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    R: dict = {}
    for pid, kol, s, lev, coin, tr, ts, neden in c.execute(
            f"""SELECT l.pozisyon_id, l.kol, l.sonuc, p.kaldirac, p.varlik, p.trader_id, l.acilis_ts, l.neden
                FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id
                WHERE l.taraf='kaldirac' AND l.kol IN ({','.join('?' * len(kollar))}) AND l.kaynak<>'gecmis' AND l.acilis_ts>=?"""
            + ("" if a.hepsi else " AND json_extract(p.durum_json,'$.secili')=1"), (*kollar, time.time() - a.gun * 86400)):
        if coin.startswith("#"):
            continue
        d = R.setdefault(pid, {"coin": coin, "tr": tr, "ts": ts})
        d[kol] = s / (lev or 1)
        d[kol + "_n"] = neden
    print(f"KALDIRAÇ KÂR KİLİDİ — eşli fark (kol − canli), fiyat getirisi, son {a.gun:.0f} gün"
          + ("" if a.hepsi else ", açılışta seçili gölgeler"))
    # yalnız BÜTÜN kolları kapanmış gölgeler: kilit kolu erken kapanır, 'canli' sonradan -> yarım çiftler yanlı olur
    tam = [d for d in R.values() if all(k in d for k in kollar)]
    yarim = sum(1 for d in R.values() if any(k in d for k in KAL_KILIT)) - len(tam)
    if not tam:
        print("  henüz bütün kolları kapanmış gölge yok (kollar 28 Kas'ta eklendi; yalnız yeni gölgelerde açılır)"
              f" · yarım (canli kolu hâlâ açık) {max(0, yarim)}")
        return
    print(f"  dönem {dt.datetime.fromtimestamp(min(d['ts'] for d in tam)):%d.%m %H:%M} → "
          f"{dt.datetime.fromtimestamp(max(d['ts'] for d in tam)):%d.%m %H:%M} · yarım (sayılmadı) {max(0, yarim)}")
    rapor("canli (yürürlükte)", tam, lambda d: d["canli"])
    for k in KAL_KILIT:
        o = rapor(f"FARK {k} − canli", tam, lambda d, k=k: d[k] - d["canli"])
        if o:
            yeter = o["n"] >= 150 and o["coin"] >= 25 and o["gun"] >= 10
            gecti = o["ort"] > 0 and o["h1"] > 0 and o["h2"] > 0 and o["ga"][0] > 0 and o["haric3"] > 0
            print(f"{'':26} ölçüt: {'VERİ YETERSİZ' if not yeter else 'GEÇTİ (aday)' if gecti else 'GEÇMEDİ'}"
                  f" · kolun farklı kapandığı gölge {sum(1 for d in tam if d[k + '_n'] != d['canli_n'])}")


if __name__ == "__main__":
    main()
