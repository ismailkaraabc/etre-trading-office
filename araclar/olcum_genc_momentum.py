"""Genç havuz + kaçan fiyat girişi: ELDEKİ VERİYLE doğrudan oynatma (25 Kas, kullanıcı: "tüm veri elimizde, neden bekliyoruz"). Salt okunur.

Her kural büyüklüğündeki gölge (alım ≥ 3000 $, likidite ≥ 30 bin; pump kaynağı ve kontrol hariç) için lab'ın o an aldığı GERÇEK Jupiter
teklifi kayıtlı (durum_json kx = teklif / trader fiyatı − 1). Giriş = trader fiyatı × (1 + kx). Sonra tokenin DAKİKA MUMLARI (mum
tablosu) üstünde yürürlükteki spot çıkış kuralı (kurallar.spot_adim: stop, ana para, merdiven, zirve, süreli stop / kâr, en çok süre)
ve trader'ın satışları (ayna) oynatılır. Her dakikada önce mumun DÜŞÜĞÜ (stop kötümser), sonra kapanışı verilir. Maliyet: gidiş-dönüş
MALIYET (ücret + çıkış kayması, kötümser) düşülür; giriş kayması zaten teklifin içinde.
Doğrulama: bant içi (kx ≤ %3) gölgelerde oynatma sonucu, lab'ın kendi 'kopya' kolu sonucuyla karşılaştırılır.
Masa gibi: aynı tokende açık pozisyon varken yeni giriş yok (token başına tek).
Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_genc_momentum.py [--gun 21] [--maliyet 0.03]
"""
from __future__ import annotations

import argparse
import bisect
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", type=int, default=21)
    ap.add_argument("--maliyet", type=float, default=0.03)
    a = ap.parse_args()
    K = KR.spot_kural(Ayar(KOK / "settings.json"))
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    now = time.time()
    t0 = now - a.gun * 86400

    alim = defaultdict(list)
    satis = defaultdict(list)
    for r in c.execute("SELECT varlik, ts, trader_id, yon, usd, oran, kaynak FROM sinyal WHERE taraf='spot' AND ts>=?", (t0 - 86400,)):
        if r["yon"] == "buy":
            if (r["usd"] or 0) >= 1000 and r["kaynak"] != "zincir-pump":
                alim[r["varlik"]].append((r["ts"], r["trader_id"]))
        else:
            satis[(r["trader_id"], r["varlik"])].append((r["ts"], r["oran"]))
    for v in alim.values():
        v.sort()
    for v in satis.values():
        v.sort(key=lambda z: z[0])
    zaman = {k: [x[0] for x in v] for k, v in alim.items()}

    def kal(tok, t):
        z = zaman.get(tok) or []
        i, j = bisect.bisect_left(z, t - 86400), bisect.bisect_left(z, t - 1)
        return len({alim[tok][q][1] for q in range(i, j)})

    aday = []
    for r in c.execute("SELECT l.sonuc, l.acilis_ts t, l.trader_id tr, p.id pid, p.varlik, p.sembol, p.durum_json, s.usd, s.fiyat_usd tf, s.kaynak, s.id sid"
                       " FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot'"
                       " AND l.kol='ana' AND l.kaynak='v2' AND l.acilis_ts>=? AND s.usd>=3000", (t0,)):
        try:
            d = json.loads(r["durum_json"] or "{}")
        except ValueError:
            continue
        oz = d.get("oz") or {}
        lik = float(d.get("lik") or 0)
        if lik < 30000 or d.get("kontrol") or r["kaynak"] == "zincir-pump" or "kx" not in d or not r["tf"]:
            continue
        if d.get("kn") not in (None, "bant_ust"):          # geç / fiyat etkisi / bant altı: masa da girmezdi
            continue
        diger = lik > 1e6 or (oz.get("puan") is not None and oz["puan"] < 45) or (oz.get("m") is not None and oz["m"] <= 0) \
            or kal(r["varlik"], r["t"]) >= 30
        aday.append(dict(t=r["t"], tr=r["tr"], tok=r["varlik"], sem=r["sembol"], kx=float(d["kx"]), giris=r["tf"] * (1 + float(d["kx"])),
                         yas=None if oz.get("yas") is None else float(oz["yas"]), diger=diger, sid=r["sid"], lik=lik))
    kopya = {r[0]: r[1] for r in c.execute("SELECT p.sinyal_id, l.sonuc FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                                           " WHERE l.taraf='spot' AND l.kol='kopya' AND l.kaynak='v2' AND l.sonuc IS NOT NULL AND l.acilis_ts>=?", (t0,))}
    aday.sort(key=lambda x: x["t"])
    print(f"aday (gerçek teklifi bilinen kural büyüklüğü gölge) {len(aday)} · {a.gun} gün · çıkış: stop %{K.stop * 100:g}, süreli stop {K.sureli_stop},"
          f" süreli kâr {K.sureli_kar}, en çok {K.maks_saat:g} sa · gidiş-dönüş maliyet %{a.maliyet * 100:g}", flush=True)

    mumlar: dict = {}

    def mum(tok):
        if tok not in mumlar:
            rows = c.execute("SELECT ts, l, c FROM mum WHERE varlik=? AND ts>=? ORDER BY ts", (tok, int(t0 - 120))).fetchall()
            mumlar[tok] = ([x[0] for x in rows], [x[1] for x in rows], [x[2] for x in rows])
        return mumlar[tok]

    def oynat(x):
        """Döner (sonuç, çıkış_ts, neden) ya da None (mum yok / hâlâ açık)."""
        ts, lo, cl = mum(x["tok"])
        i = bisect.bisect_left(ts, int(x["t"]))
        if i >= len(ts) or ts[i] - x["t"] > 300:
            return None
        D = KR.Durum()
        S = [s for s in satis.get((x["tr"], x["tok"]), []) if s[0] > x["t"]]
        si = 0
        son_ts = x["t"]
        while i < len(ts):
            if ts[i] - son_ts > 3600 and (ts[i] - x["t"]) / 3600 < K.maks_saat:      # fiyat akışı kesilmiş (token ölü / izlenmiyor)
                break
            son_ts = ts[i]
            yas = (ts[i] - x["t"]) / 3600
            while si < len(S) and S[si][0] <= ts[i] and not D.bitti:
                KR.spot_ayna(D, 1.0 if S[si][1] is None else S[si][1], cl[i] / x["giris"], K)
                si += 1
            for px in (lo[i], cl[i]):
                if not D.bitti and px:
                    KR.spot_adim(D, px / x["giris"], yas, K)
            if D.bitti:
                return D.sonuc - a.maliyet, ts[i], D.neden
            i += 1
        if (son_ts - x["t"]) / 3600 >= 6:             # akış kesildi: en az 6 sa izlendiyse son fiyattan kapat (kalan + gerçekleşen)
            j = bisect.bisect_right(ts, son_ts) - 1
            return D.gelen + D.kalan * cl[j] / x["giris"] - 1 - a.maliyet, son_ts, "veri_bitti"
        return None

    for x in aday:
        r = oynat(x)
        x["s"], x["cik"], x["ned"] = r if r else (None, None, None)
    var = [x for x in aday if x["s"] is not None]
    print(f"oynatılabilen {len(var)} / {len(aday)} (dakika mumu olan ve kapanan)")

    def ga(L):
        by = defaultdict(list)
        for v in L:
            by[v["tok"]].append(v["s"])
        k = list(by)
        if len(k) < 4:
            return float("nan"), float("nan")
        rr = random.Random(7)
        m = sorted(st.mean([y for kk in rr.choices(k, k=len(k)) for y in by[kk]]) for _ in range(2000))
        return m[50] * 100, m[1949] * 100

    def tekil(L):
        acik, out = {}, []
        for x in sorted(L, key=lambda v: v["t"]):
            if acik.get(x["tok"], 0) > x["t"]:
                continue
            acik[x["tok"]] = x["cik"]
            out.append(x)
        return out

    def ozet(ad, L):
        if len(L) < 5:
            print(f"  {ad:<34} n{len(L)}")
            return
        L = sorted(L, key=lambda v: v["t"])
        s = [v["s"] * 100 for v in L]
        y = len(s) // 2
        sir = sorted(s, reverse=True)
        lo, hi = ga(L)
        print(f"  {ad:<34} n{len(s):>4} tok{len({v['tok'] for v in L}):>4} ort {st.fmean(s):+6.1f}% (yarılar {st.fmean(s[:y]):+.1f} / {st.fmean(s[y:]):+.1f})"
              f" · en iyi 3 hariç {st.fmean(sir[3:]) if len(sir) > 3 else 0:+6.1f}% · GA[{lo:+.1f}, {hi:+.1f}] · kazanan %{sum(1 for v in s if v > 0) / len(s) * 100:.0f}"
              f" · ≥+%50: {sum(1 for v in s if v >= 50)} · ≥2x: {sum(1 for v in s if v >= 100)} · ≤−%30: {sum(1 for v in s if v <= -30)} · toplam {sum(s):+.0f}")

    print("\n0) DOĞRULAMA — bant içi (kx ≤ %3), lab 'kopya' kolu sonucu olanlar: oynatma ↔ lab")
    D = [x for x in var if x["kx"] <= 0.03 and x["sid"] in kopya]
    if D:
        print(f"  n{len(D)} · oynatma ort {st.fmean(x['s'] for x in D) * 100:+.2f}% · lab kopya ort {st.fmean(max(-1, min(10, kopya[x['sid']])) for x in D) * 100:+.2f}%"
              f" · işlem başı fark medyan {st.median(x['s'] - kopya[x['sid']] for x in D) * 100:+.2f} puan")

    genc1 = lambda x: x["yas"] is not None and x["yas"] < 24 and not x["diger"]          # noqa: E731
    genc7 = lambda x: x["yas"] is not None and 24 <= x["yas"] < 168 and not x["diger"]   # noqa: E731
    canli = lambda x: (x["yas"] is None or x["yas"] >= 168) and not x["diger"]           # noqa: E731
    for baslik, F in (("1) HAVUZ < 1 GÜN (diğer süzgeçleri geçen)", genc1), ("2) HAVUZ 1–7 GÜN", genc7), ("3) YÜRÜRLÜKTEKİ KÜME (havuz ≥ 7 gün)", canli)):
        L = [x for x in var if F(x)]
        print(f"\n{baslik} · n{len(L)}")
        for ad, f in (("teklif ≤ +%3 (bant içi)", lambda k: k <= 0.03), ("+%3 .. +%10", lambda k: 0.03 < k <= 0.10), ("+%10 .. +%25", lambda k: 0.10 < k <= 0.25),
                      ("+%25 .. +%60", lambda k: 0.25 < k <= 0.60), ("+%60 üstü", lambda k: k > 0.60), ("> +%25 (hepsi)", lambda k: k > 0.25),
                      ("> +%10 (hepsi)", lambda k: k > 0.10), ("bant yok (hepsi)", lambda k: True)):
            ozet(ad, [x for x in L if f(x["kx"])])
        print("   -- masa gibi (token başına tek açık pozisyon)")
        for ad, f in (("> +%25", lambda k: k > 0.25), ("> +%10", lambda k: k > 0.10), ("bant yok", lambda k: True)):
            ozet(ad + " · tekil", tekil([x for x in L if f(x["kx"])]))
    G = tekil([x for x in var if genc1(x) and x["kx"] > 0.25])
    print("\n4) HAVUZ < 1 GÜN, teklif > +%25, masa gibi — işlem işlem")
    import datetime as dt
    for x in G:
        print(f"   {dt.datetime.fromtimestamp(x['t']).strftime('%d.%m %H:%M')} {str(x['sem'])[:12]:<12} teklif +%{x['kx'] * 100:3.0f} lik {x['lik'] / 1000:5.0f}k yaş {x['yas']:5.1f}sa"
              f" -> {x['s'] * 100:+7.1f}% {x['ned']} ({(x['cik'] - x['t']) / 3600:.1f} sa)")
    gun = defaultdict(list)
    for x in G:
        gun[dt.datetime.fromtimestamp(x["t"]).strftime("%d.%m")].append(x["s"] * 100)
    print("   gün gün:", " · ".join(f"{g} n{len(v)} {sum(v):+.0f}" for g, v in sorted(gun.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
