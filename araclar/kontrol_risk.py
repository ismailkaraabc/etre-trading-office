"""Kanıt kapısı + düşüş devre kesici (salt okunur; 12 Kas, backtest-expert ve drawdown-circuit-breaker skill'lerinden uyarlandı).

Kanıt kapısı (backtest-expert): ana defterin kapanan KOPYA işlemleri (elle açılanlar ayrı gösterilir, sonuca karışmaz) için
beklenti, kâr faktörü, ortalama sonucun bootstrap %95 güven aralığı, en iyi işlemin toplamdaki payı, en iyi 3 hariç toplam,
gerçekleşen en büyük düşüş ve en uzun kayıp serisi -> karar: DEGERLENDIRILEMEZ (<30 işlem) / KANIT_YOK / ZAYIF / KANIT_VAR.
Skill'in "≥5 yıl" kapısı 24/7 kripto kopya botuna uymadığı için alınmadı; yerine güven aralığı ve tek işlem bağımlılığı.

Devre kesici (drawdown-circuit-breaker; ABD borsa takvimi yerine 24/7 yerel gün): yalnız gerçekleşen pnl, kasa yüzdesi olarak.
Varsayılan: günlük −%2 -> DURDUR (ertesi gün), art arda N kayıp -> SOGUMA (son kayıptan 24 sa), 7 gün −%5 / 30 gün −%8 -> DURDUR.
TAVSİYEDİR: motoru durdurmaz, emir engellemez. Gerçek moda geçerken motor kapısına bağlanması ayrı karar (DURUM.md).

Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\kontrol_risk.py [--json] [--seri 3] [--gun 2] [--hafta 5] [--ay 8]"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import statistics as st
import sys
import time
from pathlib import Path

GUN = 86400.0


def sans(sonuclar: list[float], guven: float = 0.95, blok: int = 10, tekrar: int = 2000) -> dict:
    """3 Ara (pypbo / Bailey–López de Prado ve hypergrok strateji laboratuvarından uyarlandı; YALNIZ gösterim, kararı değiştirmez):
    psr      : işlem başı Sharpe'ın gerçekte > 0 olma olasılığı (çarpıklık ve kalın kuyruk düzeltmeli)
    min_islem: bu Sharpe'ın %95 güvenle > 0 sayılması için gereken işlem sayısı (MinTRL); Sharpe ≤ 0 ise yok
    blok_p5  : işlem sırası 10'luk bloklarla yeniden örneklenince beklentinin 5. yüzdeliği (art arda gelen işlemler birbirine
               bağlıysa düz bootstrap aralığı fazla dar çıkar); ≤ 0 ise "gösterilmiş kenar yok"."""
    n = len(sonuclar)
    out = {"psr": None, "min_islem": None, "blok_p5": None}
    if n < 10:
        return out
    ort = st.fmean(sonuclar)
    sap = st.stdev(sonuclar)
    if sap <= 0:
        return out
    sr = ort / sap
    m2 = sum((x - ort) ** 2 for x in sonuclar) / n
    carp = (sum((x - ort) ** 3 for x in sonuclar) / n) / m2 ** 1.5
    bas = (sum((x - ort) ** 4 for x in sonuclar) / n) / m2 ** 2          # ham basıklık (normal = 3)
    payda = 1 - carp * sr + (bas - 1) / 4 * sr * sr
    if payda > 0:
        nd = st.NormalDist()
        out["psr"] = nd.cdf(sr * (n - 1) ** 0.5 / payda ** 0.5)
        if sr > 0:
            out["min_islem"] = 1 + payda * (nd.inv_cdf(guven) / sr) ** 2
    rnd = random.Random(2)
    b = max(1, min(blok, n // 3))
    ortlar = []
    for _ in range(tekrar):
        x = []
        while len(x) < n:
            i = rnd.randrange(n)
            x.extend(sonuclar[(i + j) % n] for j in range(b))
        ortlar.append(st.fmean(x[:n]))
    ortlar.sort()
    out["blok_p5"] = ortlar[int(tekrar * 0.05)]
    return out


def kanit(sonuclar: list[float], pnl: list[float], kasa: float | None, tekrar: int = 4000) -> dict:
    """sonuclar: işlem başı getiri (oran), pnl: aynı sırada (kapanış zamanına göre) gerçekleşen kâr/zarar."""
    n = len(sonuclar)
    d: dict = {"n": n}
    if n == 0:
        d["karar"] = "DEGERLENDIRILEMEZ"
        d["nedenler"] = ["işlem yok"]
        return d
    kaz = [x for x in sonuclar if x > 0]
    kay = [x for x in sonuclar if x <= 0]
    brut_k, brut_z = sum(x for x in pnl if x > 0), -sum(x for x in pnl if x < 0)
    toplam = sum(pnl)
    sirali = sorted(pnl, reverse=True)
    tepe = cum = dd = 0.0
    for x in pnl:
        cum += x
        tepe = max(tepe, cum)
        dd = max(dd, tepe - cum)
    seri = en = 0
    for x in pnl:
        seri = seri + 1 if x <= 0 else 0
        en = max(en, seri)
    rnd = random.Random(1)
    bs = sorted(st.fmean(rnd.choices(sonuclar, k=n)) for _ in range(tekrar))
    alt, ust = bs[int(tekrar * 0.025)], bs[int(tekrar * 0.975) - 1]
    d.update({
        "kazanma": len(kaz) / n, "ort_kazanc": st.fmean(kaz) if kaz else 0.0, "ort_kayip": st.fmean(kay) if kay else 0.0,
        "beklenti": st.fmean(sonuclar), "ga95": (alt, ust),
        "kar_faktoru": (brut_k / brut_z) if brut_z > 0 else None,
        "toplam": toplam, "en_iyi_pay": (sirali[0] / toplam) if toplam > 0 else None,
        "en_iyi3_haric": toplam - sum(sirali[:3]),
        "maks_dusus": dd, "maks_dusus_kasa": (dd / kasa) if kasa else None, "en_uzun_kayip_serisi": en,
    })
    d.update(sans(sonuclar))
    nedenler = []
    if n < 30:
        d["karar"] = "DEGERLENDIRILEMEZ"
        nedenler.append(f"{n} işlem < 30")
    else:
        if alt <= 0:
            nedenler.append("ortalama sonucun %95 güven aralığı sıfırı kapsıyor")
        if d["en_iyi3_haric"] <= 0:
            nedenler.append("en iyi 3 işlem çıkınca toplam ≤ 0 (birkaç koşucuya bağımlı)")
        if d["en_iyi_pay"] is not None and d["en_iyi_pay"] > 0.5:
            nedenler.append(f"tek işlemin toplamdaki payı %{d['en_iyi_pay'] * 100:.0f} (> %50)")
        if d["beklenti"] <= 0:
            nedenler.append("beklenti ≤ 0")
        if not nedenler:
            d["karar"] = "KANIT_VAR" if n >= 100 else "ZAYIF"
            if n < 100:
                nedenler.append(f"{n} işlem < 100 (tercih edilen örnek)")
        else:
            d["karar"] = "KANIT_YOK"
    d["nedenler"] = nedenler
    return d


def devre_kesici(kapanislar: list[tuple[float, float]], kasa: float, simdi: float, seri_n: int = 3,
                 soguma_sa: float = 24.0, gun_pct: float = 2.0, hafta_pct: float = 5.0, ay_pct: float = 8.0) -> dict:
    """kapanislar: (kapanis_ts, pnl) kapanış zamanına göre sıralı. Yerel gün sınırı. Döner: karar + tetiklenen kurallar."""
    lt = time.localtime(simdi)
    gun_bas = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
    gecmis = [(t, p) for t, p in kapanislar if t <= simdi]
    bugun = sum(p for t, p in gecmis if t >= gun_bas)
    hafta = sum(p for t, p in gecmis if t >= simdi - 7 * GUN)
    ay = sum(p for t, p in gecmis if t >= simdi - 30 * GUN)
    seri, son_kayip = 0, None
    for t, p in reversed(gecmis):
        if p > 0:
            break
        seri += 1
        son_kayip = son_kayip or t
    kurallar = []
    if kasa > 0 and bugun < -kasa * gun_pct / 100:
        kurallar.append(("gunluk_kayip", "DURDUR", f"bugün {bugun / kasa * 100:+.2f}% < −{gun_pct}%", gun_bas + GUN))
    if kasa > 0 and hafta < -kasa * hafta_pct / 100:
        kurallar.append(("haftalik_dusus", "DURDUR", f"7 gün {hafta / kasa * 100:+.2f}% < −{hafta_pct}%", None))
    if kasa > 0 and ay < -kasa * ay_pct / 100:
        kurallar.append(("aylik_dusus", "DURDUR", f"30 gün {ay / kasa * 100:+.2f}% < −{ay_pct}%", None))
    if seri >= seri_n and son_kayip and simdi < son_kayip + soguma_sa * 3600:
        kurallar.append(("kayip_serisi", "SOGUMA", f"art arda {seri} kayıp (≥{seri_n})", son_kayip + soguma_sa * 3600))
    karar = "DURDUR" if any(k[1] == "DURDUR" for k in kurallar) else ("SOGUMA" if kurallar else "ISLEM_SERBEST")
    return {"karar": karar, "kurallar": kurallar, "bugun": bugun, "hafta": hafta, "ay": ay, "seri": seri,
            "oran": {"bugun": bugun / kasa if kasa else None, "hafta": hafta / kasa if kasa else None,
                     "ay": ay / kasa if kasa else None}}


def _kasa(c, taraf: str) -> tuple[float | None, str, str]:
    r = c.execute("SELECT mod, deger, deger_usd FROM kasa_seri WHERE taraf=? ORDER BY ts DESC LIMIT 1", (taraf,)).fetchone()
    if not r:
        return None, "sim", ""
    # pnl birimi: spot hesap birimi (kasa 'deger': SOL ya da v3'te USDC), kaldıraç USD (kasa 'deger_usd')
    if taraf == "kaldirac":
        return float(r["deger_usd"]), r["mod"], "USD"
    b = c.execute("SELECT birim FROM pozisyon WHERE taraf='spot' AND defter='ana' ORDER BY id DESC LIMIT 1").fetchone()
    birim = (b["birim"] if b else None) or ("USDC" if abs(float(r["deger"]) - float(r["deger_usd"] or 0)) < 1e-6 else "SOL")
    return float(r["deger"]), r["mod"], birim


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--seri", type=int, default=3)
    ap.add_argument("--soguma", type=float, default=24.0)
    ap.add_argument("--gun", type=float, default=2.0)
    ap.add_argument("--hafta", type=float, default=5.0)
    ap.add_argument("--ay", type=float, default=8.0)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    db = Path(__file__).resolve().parent.parent / "veri" / "etre2.db"
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
    c.row_factory = sqlite3.Row
    simdi = time.time()
    cikti = {}
    for taraf in ("spot", "kaldirac"):
        kasa, mod, birim = _kasa(c, taraf)
        gercek = 1 if mod == "gercek" else 0
        rows = [dict(r) for r in c.execute(
            "SELECT trader_id, sonuc_pct, pnl, kapanis_ts FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali'"
            " AND COALESCE(gercek,0)=? AND kapanis_ts IS NOT NULL ORDER BY kapanis_ts", (taraf, gercek))]
        kopya = [r for r in rows if r["trader_id"]]
        elle = [r for r in rows if not r["trader_id"]]
        k = kanit([r["sonuc_pct"] or 0.0 for r in kopya], [r["pnl"] or 0.0 for r in kopya], kasa)
        dk = devre_kesici([(r["kapanis_ts"], r["pnl"] or 0.0) for r in rows], kasa or 0.0, simdi,
                          a.seri, a.soguma, a.gun, a.hafta, a.ay)
        cikti[taraf] = {"mod": mod, "birim": birim, "kasa": kasa, "kanit": k, "devre_kesici": dk,
                        "elle": {"n": len(elle), "pnl": sum(r["pnl"] or 0 for r in elle)}}
    if a.json:
        print(json.dumps(cikti, ensure_ascii=False, default=str))
        return 0
    for taraf, o in cikti.items():
        k, dk, b = o["kanit"], o["devre_kesici"], o["birim"]
        print(f"\n######## {taraf.upper()} ({o['mod']}) — kasa {o['kasa'] or 0:.3f} {b}")
        print(f"KANIT KAPISI (kopya işlemleri): {k['karar']}  n={k['n']}")
        if k["n"]:
            ga = k["ga95"]
            kf = f"{k['kar_faktoru']:.2f}" if k["kar_faktoru"] is not None else "-"
            print(f"  kazanma {k['kazanma'] * 100:.1f}% | ort kazanç {k['ort_kazanc'] * 100:+.2f}% ort kayıp {k['ort_kayip'] * 100:+.2f}%"
                  f" | beklenti {k['beklenti'] * 100:+.2f}% (%95 GA {ga[0] * 100:+.2f} .. {ga[1] * 100:+.2f}) | kâr faktörü {kf}")
            pay = f"%{k['en_iyi_pay'] * 100:.0f}" if k["en_iyi_pay"] is not None else "-"
            mdk = f" (%{k['maks_dusus_kasa'] * 100:.1f} kasa)" if k["maks_dusus_kasa"] is not None else ""
            print(f"  toplam {k['toplam']:+.4f} {b} | en iyi işlem payı {pay} | en iyi 3 hariç {k['en_iyi3_haric']:+.4f}"
                  f" | en büyük düşüş {k['maks_dusus']:.4f}{mdk} | en uzun kayıp serisi {k['en_uzun_kayip_serisi']}")
            if k.get("psr") is not None:
                mi = f"{k['min_islem']:.0f}" if k.get("min_islem") else "yok (Sharpe ≤ 0)"
                print(f"  şans denetimi: kenarın gerçek olma olasılığı (PSR) %{k['psr'] * 100:.0f} | %95 güven için gereken işlem {mi}"
                      f" (eldeki {k['n']}) | blok bootstrap 5. yüzdelik {k['blok_p5'] * 100:+.2f}%"
                      + (" -> gösterilmiş kenar yok" if k["blok_p5"] <= 0 else " -> kenar var"))
        for n in k["nedenler"]:
            print(f"  - {n}")
        if o["elle"]["n"]:
            print(f"  (elle açılan {o['elle']['n']} işlem, {o['elle']['pnl']:+.4f} {b}: kanıta katılmadı, devre kesiciye katıldı)")
        r = dk["oran"]
        print(f"DEVRE KESİCİ (tavsiye): {dk['karar']} | bugün {(r['bugun'] or 0) * 100:+.2f}% · 7 gün {(r['hafta'] or 0) * 100:+.2f}%"
              f" · 30 gün {(r['ay'] or 0) * 100:+.2f}% · son kayıp serisi {dk['seri']}")
        for ad, kr, acik, bitis in dk["kurallar"]:
            print(f"  - {ad}: {kr} — {acik}" + (f" (bitiş {time.strftime('%m-%d %H:%M', time.localtime(bitis))})" if bitis else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
