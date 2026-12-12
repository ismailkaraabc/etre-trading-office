"""9 Ara: TREND GÖLGE DEFTERİ — ileriye dönük kâğıt ölçüm (kullanıcı: "farklı kurulması gereken gölge sistemler").

Gerçek parayla çalışan trend kuralının yanında birkaç alternatif, AYNI fiyatlarla ve yalnız BAŞLANGIÇ (9 Ara 15:00) sonrası
sayılarak ölçülür. Kurallar ve coin listeleri ilk koşuda dondurulur (veri/trend_golge_ayar.json): sonradan değiştirilmez, yoksa
ölçüm yine geçmişe uydurmaya döner. Simülatör (olcum_trend_karsi_olgu.py) başlangıçtan 20 gün önce ısıtılır (testere freninin
14 günlük yön dönüşü geçmişi dolsun) ama getiri yalnız başlangıçtan sayılır.

Ayrıca: (1) gerçek kaldıraç kasası aynı dönemde (simülatörün 'canli' koluyla farkı = yürütme farkı), (2) kopyanın gölgesi
(seçili trader sinyalleri, 'ana' kolu; 9 Ara 13:36'da yeniden açıldı) gerçek kopyanın ortalama teminatıyla dolara çevrilmiş.

HL: kolları SIRAYLA koşar (mum / fonlama önbelleği ilk kolda tazelenir, sonrakiler önbellekten) — motorla aynı IP'nin hız sınırı.
Kullanım: python -X utf8 araclar/trend_golge.py [--kaydetme] [--json]
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
VERI = KOK / "veri"
AYAR = VERI / "trend_golge_ayar.json"
GECMIS = VERI / "trend_golge.jsonl"
SIM = KOK / "araclar" / "olcum_trend_karsi_olgu.py"
F0 = "2026-12-09 15:00"                 # ileriye dönük ölçüm başı (yerel saat)
ISIT_GUN = 20
KOPYA_BAS = "2026-12-09 13:36"          # seçim gölgesinin yeniden hesaplandığı ilk an
KOPYA_TEMINAT = 9.16                    # gerçek kopyanın son haftaki ortalama teminatı ($, 29 Kas–6 Ara)

# canlı kural (9 Ara 12:23): 9 dönem oyu, 12 saatte bir okuma, BTC şoku %4 / 2 sa, brüt kasa ×3, risk eşitleme K=2,5, tavan 5x
TEMEL = ["--kat", "3", "--lev", "5", "--gunler", "6,8,10,12,16,20,24,32,40", "--aralik", "12", "--min_notional", "11"]
KOLLAR = {
    "canli":      {"ek": ["--sok", "0.04,2", "--risk_esit", "2.5", "--lev_maks", "5"],
                   "ne": "gerçekte çalışan kural (risk eşitleme)"},
    "esit_boy":   {"ek": ["--sok", "0.04,2"], "ne": "8 Ara'ya kadarki kural: eşit boy, tek kaldıraç"},
    "testere":    {"ek": ["--sok", "0.04,2", "--risk_esit", "2.5", "--lev_maks", "5", "--testere", "3,14"],
                   "ne": "testere freni: 14 günde 3 kez yön dönen coin boşta bekler"},
    "notr6":      {"ek": ["--sok", "0.04,2", "--notr", "6"], "ne": "piyasa-nötr: en güçlü 6 long, en zayıf 6 short"},
    "sok_yok":    {"ek": ["--risk_esit", "2.5", "--lev_maks", "5"], "ne": "BTC şok okuması kapalı"},
    "dis20":      {"ek": ["--sok", "0.04,2", "--risk_esit", "2.5", "--lev_maks", "5"], "liste": "dis",
                   "ne": "seçmediğimiz 20 coin (hacim sırası 21–40), canlı kural"},
}


def ts(s: str) -> float:
    return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M"))


def db():
    c = sqlite3.connect(f"file:{VERI / 'etre2.db'}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def kasa_an(c, t: float):
    r = c.execute("SELECT ts, deger_usd FROM kasa_seri WHERE taraf='kaldirac' AND mod='gercek' AND ts <= ? ORDER BY ts DESC LIMIT 1",
                  (t,)).fetchone()
    return (r["ts"], float(r["deger_usd"])) if r else (None, None)


def sim(args: list[str]) -> tuple[dict, str]:
    o = subprocess.run([sys.executable, "-X", "utf8", str(SIM), *args], capture_output=True, text=True, encoding="utf-8",
                       cwd=str(KOK), timeout=900)
    sonuc = {}
    for ln in o.stdout.splitlines():
        if ln.startswith("SONUC|"):
            x = ln.split("|")
            sonuc = {"getiri": float(x[2]), "dd": float(x[3]), "stop": int(x[4]), "cevirme": int(x[5]), "red": int(x[7])}
    return sonuc, o.stdout + o.stderr


def dondur(c) -> dict:
    """İlk koşu: canlı coin listesini ve 'dış 20' listesini dondurur."""
    v = c.execute("SELECT v FROM meta WHERE k='trend_hedef'").fetchone()
    h = json.loads(v[0])
    if isinstance(h, str):
        h = json.loads(h)
    canli = sorted(h["yon"])
    # hacim sırasında ilk 45 (o anki 30 g hacim), canlı listede OLMAYANLARIN ilk 20'si
    _, cikti = sim(["--bas", F0, "--bit", time.strftime("%Y-%m-%d %H:%M"), "--kasa", "200", *TEMEL, "--evren", "45"])
    sira = []
    for ln in cikti.splitlines():
        if ln.startswith("EVREN "):
            sira = ln.split(": ", 1)[1].split(",")
    dis = [x for x in sira if x not in canli][:20]
    if len(canli) < 10 or len(dis) < 10:
        raise SystemExit(f"liste dondurulamadı: canlı {len(canli)} / dış {len(dis)}\n{cikti[-800:]}")
    k0 = kasa_an(c, ts(F0))[1] or 0.0
    d = {"f0": F0, "kasa0": round(k0, 2), "hacim_sira": sira, "canli": canli, "dis": dis, "kollar": {k: v["ek"] for k, v in KOLLAR.items()},
         "temel": TEMEL, "donduruldu": time.strftime("%Y-%m-%d %H:%M")}
    AYAR.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def kopya_golge(c, t0: float) -> dict:
    sys.path.insert(0, str(KOK))
    from etre2.kaldirac.cep import _ikiz_bozuk
    L, acik = [], 0
    for r in c.execute("""SELECT p.id, p.acilis_ts, p.yon, p.kaldirac, p.durum, p.durum_json, s.ekstra FROM pozisyon p
                          JOIN sinyal s ON s.id = p.sinyal_id
                          WHERE p.taraf='kaldirac' AND p.defter='lab' AND p.acilis_ts > ?""", (t0,)):
        dj = json.loads(r["durum_json"] or "{}")
        if not dj.get("secili") or _ikiz_bozuk(r["acilis_ts"], r["kaldirac"], r["ekstra"]):
            continue
        l = c.execute("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol='ana'", (r["id"],)).fetchone()
        if l is None:
            acik += 1
            continue
        L.append((float(l[0]), float(l[0]) / max(1.0, float(r["kaldirac"] or 1)), r["yon"]))
    gun = max(1e-9, (time.time() - t0) / 86400)
    out = {"n": len(L), "acik": acik, "gun": round(gun, 2), "usd": round(sum(x[0] for x in L) * KOPYA_TEMINAT, 2)}
    for y in ("long", "short"):
        A = [x for x in L if x[2] == y]
        out[y] = {"n": len(A), "usd": round(sum(x[0] for x in A) * KOPYA_TEMINAT, 2),
                  "fiyat_ort": round(100 * sum(x[1] for x in A) / len(A), 3) if A else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaydetme", action="store_true", help="veri/trend_golge.jsonl'e yazma")
    ap.add_argument("--json", action="store_true", help="yalnız JSON özet")
    a = ap.parse_args()
    c = db()
    d = json.loads(AYAR.read_text(encoding="utf-8")) if AYAR.exists() else dondur(c)
    t0, simdi = ts(d["f0"]), time.time()
    bit = time.strftime("%Y-%m-%d %H:%M", time.localtime(simdi - simdi % 3600))
    isit = time.strftime("%Y-%m-%d %H:%M", time.localtime(t0 - ISIT_GUN * 86400))
    sonuc = {"ts": simdi, "f0": d["f0"], "gun": round((simdi - t0) / 86400, 2), "kollar": {}}
    seri_yol = VERI / "kal_mum" / "_golge_seri.json"
    for ad, ek in d["kollar"].items():
        liste = d["dis"] if KOLLAR.get(ad, {}).get("liste") == "dis" else d["canli"]
        s, cikti = sim(["--bas", isit, "--bit", bit, "--kasa", "1000", *d["temel"], *ek, "--coinler", ",".join(liste),
                        "--seri", str(seri_yol)])
        if not s:
            sonuc["kollar"][ad] = {"hata": cikti[-300:]}
            continue
        seri = json.loads(seri_yol.read_text())
        k0 = next((v for t_, v in seri if t_ >= t0), None)
        son = 1000 * (1 + s["getiri"] / 100)
        ileri = [v for t_, v in seri if t_ >= t0] + [son]
        zirve, dd = ileri[0], 0.0
        for v in ileri:
            zirve = max(zirve, v)
            dd = min(dd, v / zirve - 1)
        r = (son / k0 - 1) if k0 else None
        sonuc["kollar"][ad] = {"getiri_pct": round(100 * r, 2) if r is not None else None,
                               "usd": round(r * d["kasa0"], 2) if r is not None else None, "dd_pct": round(100 * dd, 2)}
    # simülatörde t saatinin fiyatı o saatlik mumun KAPANIŞI (t + 1 sa): gerçek kasa da aynı anlara hizalanır
    bit_ts = ts(bit)
    _, kg0 = kasa_an(c, t0 + 3600)
    _, kg1 = kasa_an(c, min(bit_ts + 3600, simdi))
    sonuc["gercek"] = {"kasa0": kg0, "kasa": kg1}
    if t0 + 3600 > simdi:
        kg0 = kg1 = None
    sonuc["gercek"] |= {"getiri_pct": round(100 * (kg1 / kg0 - 1), 2) if kg0 and kg1 else None,
                       "usd": round(kg1 - kg0, 2) if kg0 and kg1 else None}
    sonuc["kopya"] = kopya_golge(c, ts(KOPYA_BAS))
    if not a.kaydetme:
        with GECMIS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(sonuc, ensure_ascii=False) + "\n")
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False))
        return
    print(f"TREND GÖLGE DEFTERİ · başlangıç {d['f0']} ({sonuc['gun']:.1f} gün) · kasa başı {d['kasa0']} $ · kurallar ve listeler "
          f"{d['donduruldu']} tarihinde donduruldu")
    g = sonuc["gercek"]
    print(f"  {'GERÇEK HESAP':12s} {g['getiri_pct'] or 0:+7.2f}%  {g['usd'] or 0:+8.2f} $   (HL kasası {g['kasa0'] or 0:.2f} -> {g['kasa'] or 0:.2f}; sim ile aynı saatler)")
    for ad, x in sonuc["kollar"].items():
        if "hata" in x:
            print(f"  {ad:12s} HATA {x['hata'][-160:]}")
            continue
        print(f"  {ad:12s} {x['getiri_pct']:+7.2f}%  {x['usd']:+8.2f} $   en büyük düşüş {x['dd_pct']:6.2f}%  · {KOLLAR.get(ad, {}).get('ne', '')}")
    k = sonuc["kopya"]
    print(f"  {'KOPYA gölge':12s} {'':8s} {k['usd']:+8.2f} $   n{k['n']} kapanan ({k['n'] / k['gun']:.0f}/gün), {k['acik']} açık · "
          f"long n{k['long']['n']} {k['long']['usd']:+.2f} $ · short n{k['short']['n']} {k['short']['usd']:+.2f} $ "
          f"(her işlem {KOPYA_TEMINAT} $ teminatla; {KOPYA_BAS}'ten beri)")
    if g["getiri_pct"] is not None and "getiri_pct" in sonuc["kollar"].get("canli", {}):
        fark = g["getiri_pct"] - sonuc["kollar"]["canli"]["getiri_pct"]
        print(f"  gerçek − sim 'canli' = {fark:+.2f} puan (yürütme farkı: kayma, stop dolumu, gecikme, liste farkı)")


if __name__ == "__main__":
    main()
