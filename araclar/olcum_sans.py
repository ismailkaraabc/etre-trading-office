"""Seçilen trader'lar ve kendi masalarımız: beceri mi, şans mı? (28 Kas; yalnız ÖLÇER, kural değiştirmez)

1. Kaldıraç seçimi: izlenen bütün adayların seçim penceresindeki (kaldirac.secim_gun) kapanmış turlarından işlem başına Sharpe
   hesaplanır. Seçilenler yüzlerce adayın EN İYİLERİ olduğu için her biri iki soruyla sınanır:
     PSR  = tek başına bakınca gerçek SR > 0 olasılığı
     DSR  = "N adayın en iyisinden şans eseri beklenen SR"yi aşma olasılığı (seçim yanlılığı düzeltilmiş)
   Ayrıca Benjamini–Hochberg ile yanlış keşif oranı %10'da kaç trader'ın 'gerçek' sayılabileceği.
2. Kendi masalarımız (ana defter, kopya işlemler): sonuc_pct dizisinin PSR'si ve `--deneme N` kural denenmiş sayılırsa DSR'si.

    .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_sans.py [--deneme 20]
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from statistics import fmean, pvariance

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import istatistik as IS  # noqa: E402
from etre2.ayar import DEFAULTS  # noqa: E402
from etre2.kaldirac.secim import pencere_turlari  # noqa: E402


def _ayar() -> dict:
    k = dict(DEFAULTS["kaldirac"])
    try:
        canli = json.load(open(os.path.join(KOK, "settings.json"), encoding="utf-8")).get("kaldirac") or {}
        k.update({a: v for a, v in canli.items() if a.startswith("secim_") and isinstance(v, (int, float)) and not isinstance(v, bool)})
    except (OSError, ValueError):
        pass
    return k


def _ro(ad: str) -> sqlite3.Connection:
    return sqlite3.connect("file:" + os.path.join(KOK, "veri", ad).replace("\\", "/") + "?mode=ro", uri=True, timeout=30)


def secim_olc() -> None:
    k = _ayar()
    gun, n_min, hold, esik = float(k["secim_gun"]), int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]), float(k["secim_min_ort"])
    db, ar = _ro("etre2.db"), _ro("arsiv.db")
    adres = [r[0].lower() for r in db.execute("SELECT kimlik FROM trader WHERE taraf='kaldirac' AND durum IN ('izleniyor','aday','oda','deneme') AND kimlik != ''")]
    try:
        secilen = set(json.loads(db.execute("SELECT v FROM meta WHERE k='kal_secim_son'").fetchone()[0]).get("secilen") or [])
    except (TypeError, ValueError):
        secilen = set()
    bas = int((time.time() - gun * 86400) * 1000)
    A = []
    from statistics import median
    for a in adres:
        T = pencere_turlari(ar, a, bas)
        if len(T) < n_min or median(x["h"] for x in T) < hold:
            continue
        r = [max(-0.1, min(0.1, x["r"])) for x in T]
        A.append({"a": a, "n": len(r), "ort": fmean(r), "sr": IS.sharpe(r), "r": r, "sec": a in secilen})
    if len(A) < 3:
        print("yeterli aday yok")
        return
    V = pvariance([x["sr"] for x in A])
    sr0 = IS.beklenen_en_iyi_sr(len(A), V)
    for x in A:
        x["psr"], x["dsr"] = IS.psr(x["r"]), IS.psr(x["r"], sr0)
    S = sorted((x for x in A if x["sec"]), key=lambda x: -x["dsr"])
    print(f"== Kaldıraç seçimi · pencere {gun:g} gün · en az {n_min} tur · medyan tutma ≥ {hold:g} sa · eşik > %{esik * 100:g}")
    print(f"izlenen {len(adres)} · şartı sağlayan aday {len(A)} · seçili (canlı kayıt) {len(secilen)} · ikisi birden {len(S)}")
    print(f"adaylar arası SR: ortalama {fmean(x['sr'] for x in A):+.3f}, standart sapma {V ** 0.5:.3f}"
          f" -> {len(A)} adayın en iyisinden ŞANS ESERİ beklenen SR = {sr0:.3f}")
    print(f"\n{'trader':<12}{'tur':>5}{'ort %':>8}{'SR':>7}{'PSR':>7}{'DSR':>7}  en kısa geçmiş (SR>şans)")
    for x in S:
        g = IS.en_kisa_gecmis(x["r"], sr0)
        print(f"{x['a'][:6] + '…' + x['a'][-4:]:<12}{x['n']:>5}{x['ort'] * 100:>+8.2f}{x['sr']:>+7.2f}{x['psr']:>7.2f}{x['dsr']:>7.2f}  "
              f"{'ulaşılmaz' if g == float('inf') else f'{g:.0f} tur (elde {x[chr(110)]})'}")
    p = [1 - x["psr"] for x in A]
    print(f"\nseçililerde PSR ≥ 0,95: {sum(x['psr'] >= 0.95 for x in S)}/{len(S)} · DSR ≥ 0,95: {sum(x['dsr'] >= 0.95 for x in S)}/{len(S)}")
    print(f"bütün adaylarda Benjamini–Hochberg (yanlış keşif %10): {IS.bh_gecen(p, 0.10)}/{len(A)} aday 'şansla açıklanamaz'")
    print(f"en iyi adayın Šidák düzeltmeli p değeri: {IS.sidak(min(p), len(A)):.3f}")


def masa_olc(deneme: int) -> None:
    db = _ro("etre2.db")
    print(f"\n== Kendi masalarımız (ana defter, kopya işlemler) · {deneme} kural denenmiş sayılırsa")
    for taraf in ("spot", "kaldirac"):
        q = db.execute("SELECT sonuc_pct, gercek FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND trader_id != 0"
                       " AND sonuc_pct IS NOT NULL ORDER BY kapanis_ts", (taraf,)).fetchall()
        for ad, r in (("hepsi", [x[0] for x in q]), ("gerçek para", [x[0] for x in q if x[1]])):
            if len(r) < 10:
                continue
            sr = IS.sharpe(r)
            # denenen kurallar arası SR varyansı bilinmiyor: tek dizinin örnekleme varyansı (1/n) alt sınır olarak kullanılır
            d = IS.dsr(r, deneme, 1 / len(r))
            g = IS.en_kisa_gecmis(r)
            print(f"{taraf:<9}{ad:<12} n {len(r):>4} · ort {fmean(r) * 100:+.2f}% · SR {sr:+.3f} · PSR(SR>0) {IS.psr(r):.2f} · DSR {d:.2f} · "
                  f"SR>0 için gereken: {'ulaşılmaz (SR ≤ 0)' if g == float('inf') else f'{g:.0f} işlem'}")


if __name__ == "__main__":
    dn = int(sys.argv[sys.argv.index("--deneme") + 1]) if "--deneme" in sys.argv else 20
    secim_olc()
    masa_olc(dn)
