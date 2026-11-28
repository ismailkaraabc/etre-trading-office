"""Spot "eskiden çok işlem ve çok katlı kazanç vardı, şimdi yok" ölçümü (25 Kas, kullanıcı). Salt okunur.

Soru: büyük kazançlar (≥ +%50, ≥ 2x) azaldı mı; azaldıysa PİYASA mı üretmiyor, yoksa bizim SÜZGEÇLER mi eliyor?
A) Ana masa (ana + ana_arsiv, sim + gerçek): hafta hafta açılan işlem, ortalama, ≥+%50 ve ≥2x sayısı.
B) Lab 'ana' kolu (okunan fiyat; her izlenen alımın gölgesi), kural büyüklüğü (alım ≥ 3000 $, likidite ≥ 30 bin): hafta hafta kaç
   gölge, kaçı ≥+%50 / ≥2x, ortalama — bu "piyasanın sunduğu".
C) Aynı gölgelerde yürürlükteki süzgeçler (likidite ≤ 1 M, havuz ≥ 7 gün, puan ≥ 45 / yok, trend > 0 / yok, kalabalık < 30): geçen ↔
   elenen kümede büyük kazanç payı ve ortalama; büyük kazananları HANGİ süzgeç eliyor.
D) Gerçek teklifli 'kopya' kolunda aynı tablo (okunan fiyatla görünen büyük kazancın ne kadarı gerçekten alınabilirdi).
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_spot_firsat.py
"""
from __future__ import annotations

import bisect
import datetime as dt
import json
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
HAFTA = 7 * 86400


def hafta(t: float, t0: float) -> int:
    return int((t - t0) // HAFTA)


def main() -> int:
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    now = time.time()
    t0 = now - 6 * HAFTA
    etiket = lambda h: dt.datetime.fromtimestamp(t0 + h * HAFTA).strftime("%d.%m")  # noqa: E731

    print("A) ANA MASA (ana + ana_arsiv; kopya işlemleri), hafta hafta")
    H = defaultdict(list)
    for r in c.execute("SELECT acilis_ts, pnl, maliyet, gercek FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','ana_arsiv')"
                       " AND durum='kapali' AND COALESCE(trader_id,0)!=0 AND maliyet>0 AND pnl IS NOT NULL AND acilis_ts>=?", (t0,)):
        H[hafta(r["acilis_ts"], t0)].append((r["pnl"] / r["maliyet"], r["gercek"]))
    for h in sorted(H):
        v = [x[0] for x in H[h]]
        print(f"  {etiket(h)} haftası: işlem {len(v):4d} (gerçek {sum(1 for x in H[h] if x[1]):3d}) · günde {len(v) / 7:5.1f} · ort {st.fmean(v) * 100:+6.2f}%"
              f" · ≥+%50: {sum(1 for x in v if x >= 0.5):3d} · ≥2x: {sum(1 for x in v if x >= 1.0):3d} · en iyi {max(v) * 100:+.0f}%")

    # 24 sa kalabalık için alımlar
    alim = defaultdict(list)
    for r in c.execute("SELECT varlik, ts, trader_id FROM sinyal WHERE taraf='spot' AND yon='buy' AND usd>=1000 AND kaynak!='zincir-pump'"
                       " AND ts>=?", (t0 - 86400,)):
        alim[r[0]].append((r[1], r[2]))
    for v in alim.values():
        v.sort()
    zaman = {k: [x[0] for x in v] for k, v in alim.items()}

    def kal(tok, t):
        z = zaman.get(tok) or []
        i, j = bisect.bisect_left(z, t - 86400), bisect.bisect_left(z, t - 1)
        return len({alim[tok][q][1] for q in range(i, j)})

    def yukle(kol):
        out = []
        for r in c.execute("SELECT l.sonuc, l.acilis_ts t, p.varlik, p.durum_json, s.usd, s.kaynak FROM lab_sonuc l"
                           " JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol=?"
                           " AND l.kaynak='v2' AND l.sonuc IS NOT NULL AND l.acilis_ts>=? AND s.usd>=3000", (kol, t0)):
            try:
                d = json.loads(r["durum_json"] or "{}")
            except ValueError:
                continue
            oz = d.get("oz") or {}
            lik = float(d.get("lik") or 0)
            if lik < 30000 or d.get("kontrol"):
                continue
            ned = []
            if lik > 1e6:
                ned.append("yüksek likidite")
            if oz.get("yas") is not None and float(oz["yas"]) < 168:
                ned.append("genç havuz")
            if oz.get("puan") is not None and oz["puan"] < 45:
                ned.append("düşük puan")
            if oz.get("m") is not None and oz["m"] <= 0:
                ned.append("düşen trend")
            if kal(r["varlik"], r["t"]) >= 30:
                ned.append("kalabalık")
            if r["kaynak"] == "zincir-pump":
                ned.append("pump kaynağı")
            out.append(dict(s=max(-1.0, min(10.0, r["sonuc"])), t=r["t"], tok=r["varlik"], ned=ned, h=hafta(r["t"], t0)))
        return out

    def satir(ad, L):
        if not L:
            return f"{ad} n0"
        v = [x["s"] for x in L]
        return (f"{ad} n{len(v):5d} tok{len({x['tok'] for x in L}):4d} ort {st.fmean(v) * 100:+6.2f}% · ≥+%50: {sum(1 for x in v if x >= 0.5):3d}"
                f" (%{sum(1 for x in v if x >= 0.5) / len(v) * 100:4.1f}) · ≥2x: {sum(1 for x in v if x >= 1.0):3d}")

    for kol, baslik in (("ana", "B/C) LAB 'ana' kolu (okunan fiyat) — piyasanın sunduğu"), ("kopya", "D) LAB 'kopya' kolu (gerçek teklif) — alınabilen")):
        X = yukle(kol)
        print(f"\n{baslik} · alım ≥3000 $, likidite ≥30 bin")
        for h in sorted({x["h"] for x in X}):
            L = [x for x in X if x["h"] == h]
            print(f"  {etiket(h)} haftası  {satir('tümü ', L)}")
            print(f"  {'':14s}  {satir('GEÇEN', [x for x in L if not x['ned']])}")
            print(f"  {'':14s}  {satir('elenen', [x for x in L if x['ned']])}")
        son = [x for x in X if x["t"] >= now - 14 * 86400]
        print(f"  son 14 gün, büyük kazananlar (≥+%50) n{sum(1 for x in son if x['s'] >= 0.5)}: hangi süzgeç eledi")
        say = defaultdict(lambda: [0, 0, []])
        for x in son:
            for n in (x["ned"] or ["(geçti)"]):
                say[n][0] += 1
                say[n][1] += x["s"] >= 0.5
                say[n][2].append(x["s"])
        for n, (a, b, v) in sorted(say.items(), key=lambda kv: -kv[1][1]):
            print(f"    {n:16s} gölge {a:5d} · ≥+%50: {b:3d} · ort {st.fmean(v) * 100:+6.2f}% · en iyi hariç {((sum(v) - max(v)) / max(1, len(v) - 1)) * 100:+6.2f}%")
        tek = [x for x in son if len(x["ned"]) == 1]
        print("    yalnız TEK süzgeçle elenenler (o süzgeç kalksa girerdik):")
        for n in sorted({x["ned"][0] for x in tek}):
            v = [x["s"] for x in tek if x["ned"][0] == n]
            y = len(v) // 2
            print(f"      {n:16s} n{len(v):4d} ort {st.fmean(v) * 100:+6.2f}% (yarılar {st.fmean(v[:y]) * 100 if y else 0:+.1f} / {st.fmean(v[y:]) * 100:+.1f})"
                  f" · ≥+%50: {sum(1 for x in v if x >= 0.5)} · en iyi hariç {((sum(v) - max(v)) / max(1, len(v) - 1)) * 100:+6.2f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
