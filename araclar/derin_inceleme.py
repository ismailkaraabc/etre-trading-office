"""Derin dış inceleme (21 Kas, kullanıcı: "Neon ile tüm sistemi paylaşıp detaylı yorum iste, 100 soru"):
Gemini'ye (agy, salt okunur) tüm kod + belgeler + ANAHTARSIZ bir veri dışa aktarımı verilir; SORULAR.md'deki soruları turlar halinde
cevaplar. Gemini komut çalıştıramaz / DB'ye erişemez: veri CSV olarak pakette.

Kullanım:
  .venv\\Scripts\\python.exe -X utf8 araclar\\derin_inceleme.py --sorular SORULAR.md [--tur 4] [--model gemini-4-neon-high]
  --yalniz-paket: yalnız dışa aktar.  --klasor <var olan paket>: paketi yeniden kurmadan yalnız soruları sor.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

from dis_goz import AGY, KOD_KLASOR  # noqa: E402

GUN = 86400


def _ro(yol: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=60)
    c.row_factory = sqlite3.Row
    return c


def _yaz(yol: Path, satirlar: list[dict]) -> int:
    if not satirlar:
        yol.write_text("", encoding="utf-8")
        return 0
    alan = list(satirlar[0].keys())
    with yol.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=alan, extrasaction="ignore")
        w.writeheader()
        for r in satirlar:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})
    return len(satirlar)


def _t(ts) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""


def _oz(dj: dict) -> dict:
    oz = dj.get("oz") or {}
    return {k: oz.get(k) for k in ("puan", "m", "yas", "d1", "d5", "d6", "d24", "v1", "v24", "al5", "sat5", "mcap", "gd")}


def _istat(rows: list[dict], val: str, tkey: str) -> dict | None:
    xs = [(r[val], r["_t"], r.get(tkey)) for r in rows if r.get(val) is not None]
    if len(xs) < 5:
        return None
    xs.sort(key=lambda x: x[1])
    v = [max(-1.0, min(10.0, x[0])) for x in xs]
    yari = len(v) // 2
    en = sorted(v)
    return {"n": len(v), "tok": len({x[2] for x in xs}), "ort": sum(v) / len(v),
            "ort_eniyi_haric": sum(en[:-1]) / (len(en) - 1), "kazanma": sum(1 for x in v if x > 0) / len(v),
            "h1": sum(v[:yari]) / max(1, yari), "h2": sum(v[yari:]) / max(1, len(v) - yari)}


def _kesit_tablo(baslik: str, rows: list[dict], kova, val: str, tkey: str) -> str:
    G: dict = {}
    for r in rows:
        k = kova(r)
        if k is not None:
            G.setdefault(k, []).append(r)
    L = [f"\n### {baslik}\n", "| kova | n | token | ort | en iyi hariç | kazanma | 1. yarı | 2. yarı |", "|---|---|---|---|---|---|---|---|"]
    for k in sorted(G, key=str):
        s = _istat(G[k], val, tkey)
        if s:
            L.append(f"| {k} | {s['n']} | {s['tok']} | {s['ort']*100:+.2f}% | {s['ort_eniyi_haric']*100:+.2f}% | {s['kazanma']*100:.0f}% |"
                     f" {s['h1']*100:+.2f}% | {s['h2']*100:+.2f}% |")
    return "\n".join(L)


def _kova(x, sinir):
    if x is None:
        return "bilinmiyor"
    for i, b in enumerate(sinir):
        if x < b:
            return f"{i}:<{b:g}"
    return f"{len(sinir)}:≥{sinir[-1]:g}"


def _f(r, k):
    v = r.get(k)
    return float(v) if v not in (None, "") else None


def _saat(r):
    a = r.get("acilis") or ""
    if len(a) < 13:
        return None
    h = int(a[11:13]) // 4 * 4
    return f"{h:02d}-{h + 3:02d}"


def kesitler(SPOT: list[dict], KAL: list[dict]) -> str:
    """Önceden hesaplanmış kesitler (Gemini büyük CSV'yi satır satır hesaplayamaz). Değer: spot kopya_sonuc (gerçek teklif, oran),
    kaldıraç fiyat getirisi (kaldıraçsız). −%100..+%1000 kırpık; 'en iyi hariç' = tek uç işlemsiz ortalama."""
    for r in SPOT + KAL:
        r["_t"] = r["acilis"]
    kural = [r for r in SPOT if (r["sinyal_usd"] or 0) >= 3000 and (r["lik"] or 0) >= 30000]
    T = _kesit_tablo
    out = ["# Kesitler (dışa aktarım anı)",
           "Spot: kural büyüklüğü (sinyal ≥3000 $, likidite ≥30 bin $) gerçek teklif gölgeleri, 21 gün. Değer = kopya_sonuc.",
           "Kaldıraç: kaldıraçsız fiyat getirisi (canlı masa 2x kullanır)."]
    out.append(T("Spot · masa kararı / atlama nedeni", kural, lambda r: r["masa_neden"] or r["masa_karari"], "kopya_sonuc", "token"))
    out.append(T("Spot · sinyal büyüklüğü ($)", kural, lambda r: _kova(r["sinyal_usd"], [5000, 10000, 25000, 100000]), "kopya_sonuc", "token"))
    out.append(T("Spot · likidite ($)", kural, lambda r: _kova(r["lik"], [50e3, 100e3, 250e3, 1e6, 5e6]), "kopya_sonuc", "token"))
    out.append(T("Spot · havuz yaşı (sa)", kural, lambda r: _kova(_f(r, "yas"), [24, 168, 720, 2160]), "kopya_sonuc", "token"))
    out.append(T("Spot · trader puanı", kural, lambda r: _kova(_f(r, "puan"), [35, 45, 55, 65, 75]), "kopya_sonuc", "token"))
    out.append(T("Spot · 12 sa trend (m)", kural, lambda r: _kova(_f(r, "m"), [-0.2, -0.05, 0, 0.05, 0.2, 1.0]), "kopya_sonuc", "token"))
    out.append(T("Spot · son 5 dk değişim (d5)", kural, lambda r: _kova(_f(r, "d5"), [-0.05, 0, 0.05, 0.15, 0.3]), "kopya_sonuc", "token"))
    out.append(T("Spot · son 1 sa değişim (d1)", kural, lambda r: _kova(_f(r, "d1"), [-0.1, 0, 0.1, 0.3, 1.0]), "kopya_sonuc", "token"))
    out.append(T("Spot · 24 sa değişim (d24)", kural, lambda r: _kova(_f(r, "d24"), [-0.3, -0.1, 0, 0.1, 0.5, 2.0]), "kopya_sonuc", "token"))
    out.append(T("Spot · 24 sa hacim ($)", kural, lambda r: _kova(_f(r, "v24"), [1e5, 5e5, 2e6, 1e7]), "kopya_sonuc", "token"))
    out.append(T("Spot · piyasa değeri ($)", kural, lambda r: _kova(_f(r, "mcap"), [5e5, 2e6, 1e7, 5e7]), "kopya_sonuc", "token"))
    out.append(T("Spot · son 5 dk alım/satım sayısı oranı", kural,
                 lambda r: _kova(((_f(r, "al5") or 0) / max(1.0, _f(r, "sat5") or 0)) if _f(r, "al5") is not None else None, [0.8, 1.2, 2, 4]),
                 "kopya_sonuc", "token"))
    out.append(T("Spot · sinyal kaynağı", kural, lambda r: r["kaynak"], "kopya_sonuc", "token"))
    out.append(T("Spot · gecikme (sn)", kural, lambda r: _kova(_f(r, "gecikme_sn"), [3, 8, 15, 30]), "kopya_sonuc", "token"))
    out.append(T("Spot · trader durumu (ŞİMDİKİ — sızıntılı, yalnız ipucu)", kural, lambda r: r["trader_durum"], "kopya_sonuc", "token"))
    out.append(T("Spot · gün saati (yerel, 4 sa)", kural, _saat, "kopya_sonuc", "token"))
    out.append(T("Spot · gölgenin çıkış nedeni", kural, lambda r: r["cikis_neden"], "kopya_sonuc", "token"))
    out.append(T("Spot · TÜM boyutlar, sinyal büyüklüğü ($) (kural dışı küçükler dahil)", SPOT,
                 lambda r: _kova(r["sinyal_usd"], [500, 1000, 3000, 10000]), "kopya_sonuc", "token"))
    canli = [r for r in KAL if r["canli_fiyat_getiri"] is not None]
    out.append("\n## Kaldıraç (değer = kaldıraçsız fiyat getirisi; canlı masa 2x kullanır)")
    for kol in ("canli", "ana", "ayna_saf", "stop30", "sure_yok"):
        out.append(T(f"Kaldıraç · {kol} kolu · şu an seçili mi", KAL, lambda r: f"seçili={r['secili_simdi']}", f"{kol}_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · canli · seçili/yön", canli, lambda r: f"{r['secili_simdi']}/{r['yon']}", "canli_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · canli · katman", canli, lambda r: r["katman"], "canli_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · canli · çıkış nedeni", canli, lambda r: r["canli_neden"], "canli_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · ana (14 g) · trader kaldıracı", KAL, lambda r: _kova(r["golge_kaldirac"], [2, 3, 5, 10]), "ana_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · ayna_saf (14 g) · giriş funding", KAL, lambda r: _kova(r["funding_giris"], [-0.0001, -0.00001, 0.00001, 0.0001]),
                 "ayna_saf_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · ayna_saf (14 g) · seçili/yön", KAL, lambda r: f"{r['secili_simdi']}/{r['yon']}", "ayna_saf_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · ayna_saf (14 g) · BTC son 4 sa", KAL, lambda r: _kova(r["btc_4sa"], [-0.02, -0.005, 0.005, 0.02]),
                 "ayna_saf_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · ayna_saf (14 g) · gecikme (sn)", KAL, lambda r: _kova(r["gecikme_sn"], [5, 30, 90, 300]), "ayna_saf_fiyat_getiri", "coin"))
    out.append(T("Kaldıraç · ayna_saf (14 g) · gün saati", KAL, _saat, "ayna_saf_fiyat_getiri", "coin"))
    return "\n".join(out) + "\n"


def disari_aktar(hedef: Path) -> dict:
    v = hedef / "veri"
    v.mkdir(parents=True, exist_ok=True)
    c = _ro(KOK / "veri" / "etre2.db")
    say = {}
    now = time.time()
    trader = {r["id"]: dict(r) for r in c.execute("SELECT id, taraf, kimlik, ad, kaynak, durum, puan, eklenme_ts FROM trader")}
    secilen = set((json.loads(c.execute("SELECT v FROM meta WHERE k='kal_secim_son'").fetchone()[0] or "{}") or {}).get("secilen") or [])

    def tad(tid):
        t = trader.get(tid) or {}
        return (t.get("kimlik") or "")[:10]

    # 1) gerçek işlemler (iki masa, 15 Kas'tan beri)
    R = []
    for r in c.execute("SELECT * FROM pozisyon WHERE defter='ana' AND gercek=1 ORDER BY acilis_ts"):
        dj = json.loads(r["durum_json"] or "{}")
        R.append({"id": r["id"], "taraf": r["taraf"], "sembol": r["sembol"], "yon": r["yon"], "durum": r["durum"],
                  "acilis": _t(r["acilis_ts"]), "kapanis": _t(r["kapanis_ts"]),
                  "sure_sa": ((r["kapanis_ts"] or now) - r["acilis_ts"]) / 3600, "birim": r["birim"], "maliyet": r["maliyet"],
                  "pnl": r["pnl"], "getiri_maliyete": (r["pnl"] / r["maliyet"]) if r["maliyet"] and r["pnl"] is not None else None,
                  "kaldirac": r["kaldirac"], "cikis_neden": r["cikis_neden"], "gecikme_sn": r["gecikme_sn"], "kayma_pct": r["kayma_pct"],
                  "ucret": r["ucret"], "funding": r["funding"], "trader": tad(r["trader_id"]),
                  "trader_puan_simdi": (trader.get(r["trader_id"]) or {}).get("puan"), "lik": dj.get("lik"), "secim": dj.get("secim"),
                  **_oz(dj)})
    say["gercek_islemler.csv"] = _yaz(v / "gercek_islemler.csv", R)

    # 2) spot gerçek teklif gölgeleri (kopya kolu) + aynı gölgenin okunan fiyat (ana) sonucu, 21 gün
    ana = {r[0]: r[1] for r in c.execute("SELECT pozisyon_id, sonuc FROM lab_sonuc WHERE taraf='spot' AND kol='ana' AND acilis_ts>=?",
                                         (now - 21 * GUN,))}
    R = []
    for r in c.execute("SELECT l.pozisyon_id pid, l.sonuc, l.neden, l.acilis_ts, l.cikis_ts, p.trader_id, p.varlik, p.durum_json,"
                       " p.gecikme_sn, s.usd, s.kaynak, s.karar, s.karar_neden FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                       " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE l.taraf='spot' AND l.kol='kopya' AND l.sonuc IS NOT NULL"
                       " AND l.acilis_ts>=?", (now - 21 * GUN,)):
        dj = json.loads(r["durum_json"] or "{}")
        R.append({"pid": r["pid"], "acilis": _t(r["acilis_ts"]), "sure_sa": ((r["cikis_ts"] or now) - r["acilis_ts"]) / 3600,
                  "token": (r["varlik"] or "")[:10], "trader": tad(r["trader_id"]), "trader_durum": (trader.get(r["trader_id"]) or {}).get("durum"),
                  "sinyal_usd": r["usd"], "kaynak": r["kaynak"], "masa_karari": r["karar"], "masa_neden": r["karar_neden"],
                  "lik": dj.get("lik"), "kontrol": dj.get("kontrol"), "gecikme_sn": r["gecikme_sn"],
                  "kopya_sonuc": r["sonuc"], "ana_sonuc": ana.get(r["pid"]), "cikis_neden": r["neden"], **_oz(dj)})
    SPOT = R
    say["spot_golge_kopya_21g.csv"] = _yaz(v / "spot_golge_kopya_21g.csv",
                                          [x for x in R if (x["sinyal_usd"] or 0) >= 3000 and (x["lik"] or 0) >= 30000])

    # 3) kaldıraç gölgeleri: canlı masa ikizi (20 Kas'tan) + eski kollar (14 gün), fiyat getirisi = sonuç / gölge kaldıracı
    kol_s: dict = {}
    for r in c.execute("SELECT pozisyon_id, kol, sonuc, neden FROM lab_sonuc WHERE taraf='kaldirac' AND sonuc IS NOT NULL AND acilis_ts>=?",
                       (now - 14 * GUN,)):
        kol_s.setdefault(r[0], {})[r[1]] = (r[2], r[3])
    R = []
    for r in c.execute("SELECT id, trader_id, varlik, yon, kaldirac, acilis_ts, gecikme_sn, kayma_pct, durum_json FROM pozisyon"
                       " WHERE taraf='kaldirac' AND defter='lab' AND acilis_ts>=?", (now - 14 * GUN,)):
        k = kol_s.get(r["id"])
        if not k:
            continue
        lev = max(1.0, r["kaldirac"] or 1)
        dj = json.loads(r["durum_json"] or "{}")
        rj = dj.get("rejim") or {}
        t = trader.get(r["trader_id"]) or {}
        R.append({"pid": r["id"], "acilis": _t(r["acilis_ts"]), "trader": (t.get("kimlik") or "")[:10],
                  "secili_simdi": int((t.get("kimlik") or "").lower() in secilen), "katman": dj.get("katman"), "coin": r["varlik"],
                  "yon": r["yon"], "golge_kaldirac": lev, "gecikme_sn": r["gecikme_sn"], "kayma_pct": r["kayma_pct"],
                  "funding_giris": rj.get("fnd"), "btc_giris": rj.get("btc"), "btc_4sa": rj.get("btc4"),
                  **{f"{kk}_fiyat_getiri": (k[kk][0] / lev if kk in k else None) for kk in ("canli", "ana", "ayna_saf", "stop30", "sure_yok")},
                  "canli_neden": (k.get("canli") or (None, None))[1], "ana_neden": (k.get("ana") or (None, None))[1]})
    KAL = R
    say["kal_golge_canli.csv"] = _yaz(v / "kal_golge_canli.csv", [x for x in R if x["canli_fiyat_getiri"] is not None])
    (v / "kesitler.md").write_text(kesitler(SPOT, KAL), encoding="utf-8")

    # 4) karar nedenleri (7 gün)
    R = [dict(r) for r in c.execute("SELECT taraf, karar, karar_neden, COUNT(*) n, SUM(usd>=3000) n_3000 FROM sinyal WHERE ts>=?"
                                    " GROUP BY 1,2,3 ORDER BY n DESC", (now - 7 * GUN,))]
    say["karar_ozet_7g.csv"] = _yaz(v / "karar_ozet_7g.csv", R)

    # 5) lab kol özeti
    R = []
    for g in (7, 14):
        for r in c.execute("SELECT taraf, kol, COUNT(*) n, AVG(MAX(-1, MIN(10, sonuc))) ort FROM lab_sonuc WHERE sonuc IS NOT NULL"
                           " AND acilis_ts>=? AND taraf IN ('spot','kaldirac') GROUP BY 1,2", (now - g * GUN,)):
            R.append({"gun": g, **dict(r)})
    say["lab_kol_ozet.csv"] = _yaz(v / "lab_kol_ozet.csv", R)

    # 6) trader listesi (izlenenler): durum, puan, kaynak
    R = [{"taraf": t["taraf"], "trader": (t["kimlik"] or "")[:10], "ad": t["ad"], "kaynak": t["kaynak"], "durum": t["durum"],
          "puan": t["puan"], "eklenme": _t(t["eklenme_ts"]),
          "secili": int(t["taraf"] == "kaldirac" and (t["kimlik"] or "").lower() in secilen)}
         for t in trader.values() if t["durum"] not in ("cikarildi",)]
    say["traderlar.csv"] = _yaz(v / "traderlar.csv", R)

    # 7) kasa serisi (saatlik, iki masa)
    R = []
    son: dict = {}
    for r in c.execute("SELECT ts, taraf, deger, deger_usd, nakit FROM kasa_seri WHERE mod='gercek' ORDER BY ts"):
        h = int(r["ts"] // 3600)
        if son.get(r["taraf"]) != h:
            son[r["taraf"]] = h
            R.append({"saat": _t(r["ts"]), "taraf": r["taraf"], "deger_birim": r["deger"], "deger_usd": r["deger_usd"], "nakit": r["nakit"]})
    say["kasa_saatlik.csv"] = _yaz(v / "kasa_saatlik.csv", R)
    c.close()

    # 8) ayarlar — ANAHTARSIZ (anahtar.*, telegram.*, adres / jeton / url içeren her alan çıkarılır)
    ham = json.loads((KOK / "settings.json").read_text(encoding="utf-8"))
    from etre2.ayar import Ayar
    A = Ayar(KOK / "settings.json").data

    def temizle(d):
        if isinstance(d, dict):
            return {k: temizle(x) for k, x in d.items()
                    if k not in ("anahtar", "telegram") and not re.search(r"token|jeton|key|anahtar|url|adres|cuzdan|chat|sifre", k, re.I)}
        return d
    (v / "ayarlar_anahtarsiz.json").write_text(json.dumps(temizle(A), ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    del ham
    # güvenlik denetimi: dışa aktarımda anahtar biçimli dize olmasın
    for p in v.iterdir():
        metin = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\d{8,10}:[A-Za-z0-9_-]{30,}|[1-9A-HJ-NP-Za-km-z]{80,}|0x[0-9a-fA-F]{64}", metin):
            raise SystemExit(f"GÜVENLİK: {p.name} anahtar biçimli dize içeriyor — paket iptal")
    return say


def paket(hedef: Path) -> dict:
    hedef.mkdir(parents=True, exist_ok=True)
    say = disari_aktar(hedef)
    for ad in ("DURUM.md", "DEVIR_NOTLARI.md"):
        shutil.copyfile(KOK / ad, hedef / ad)
    if (KOK.parent / "CLAUDE.md").exists():
        shutil.copyfile(KOK.parent / "CLAUDE.md", hedef / "CLAUDE.md")
    son = sorted((KOK / "veri" / "dis_goz").glob("2*/aksam.txt"))
    if son:
        shutil.copyfile(son[-1], hedef / "aksam_son.txt")
    return say


GOREV = """# Görev: EtreV2 DERİN İNCELEME — {bas}–{son}. soruları cevapla

Bu bir kopya-işlem botu: Solana spot (birim SOL) + Hyperliquid kaldıraç (USDC); 15 Kas'tan beri GERÇEK PARA (~470 $). Sen bağımsız
bir kantitatif incelemecisin. Kullanıcının amacı: sistemi daha kârlı, daha çok işlem açan ve daha sağlam hâle getirmek.

## Elindekiler
- `SORULAR.md` — numaralı soru / denetim görevi listesi. SEN YALNIZ {bas}–{son}. MADDELERİ cevapla; acele etme, kodu gerçekten oku.
- `veri/` — canlı DB'nin ANAHTARSIZ dışa aktarımı (CSV): `gercek_islemler.csv` (iki masa gerçek işlemler + giriş özellikleri),
  `kesitler.md` (ÖNCE BUNU OKU: önceden hesaplanmış kesitler — ortalama, en iyi hariç, iki yarı, token), `spot_golge_kopya_21g.csv` (spot: her kural büyüklüğündeki sinyalin GERÇEK Jupiter teklifiyle gölgesi; masa_karari/masa_neden = masanın
  o sinyale kararı; kopya_sonuc = gerçek teklifli sonuç oranı, ana_sonuc = okunan fiyatla), `kal_golge_canli.csv` (kaldıraç canlı-kural gölgeleri;
  *_fiyat_getiri = kaldıraçsız fiyat getirisi; canli = canlı masanın ikizi 2x/%10 stop/48 sa, 20 Kas'tan beri; secili_simdi = trader şu an
  seçili mi), `karar_ozet_7g.csv`, `lab_kol_ozet.csv`, `traderlar.csv`, `kasa_saatlik.csv`, `ayarlar_anahtarsiz.json`.
- `DURUM.md` (tüm proje günlüğü: her kural, ölçüm, reddedilen fikir), `DEVIR_NOTLARI.md`, `CLAUDE.md`, `aksam_son.txt`.
- Kod: `etre2/` (motor), `araclar/` (ölçüm), `tests/`.

## Kurallar
- Hiçbir dosyayı değiştirme / oluşturma / komut çalıştırma. Yalnız oku, cevabını yaz.
- Sistemi durdurmayı önerme. Ücretli servis önerme. Borsada stop emri konusunu açma (kullanıcı reddetti).
- DURUM.md'de denenmiş ve reddedilmiş fikri tekrar önerirsen bunu belirt ve neden şimdi farklı olduğunu söyle.
- Sayısal iddiada: ORTALAMA (medyan değil), zaman ikiye bölünmüş iki yarı, en iyi işlem hariç ortalama, token sayısı. CSV'den
  hesaplayamıyorsan "hesaplanmalı" de ve nasıl hesaplanacağını yaz. Sayı uydurma.
- Ders: tek bir uç işlem ortalamayı taşıyabilir (20 Kas'ta +%253'lük tek işlem süzgeç farkını yarattı) — buna karşı dikkat.

## Cevap biçimi (her soru için; Türkçe)
### S<no>. <kısa soru başlığı>
- **Cevap:** 2–6 cümle, net görüş.
- **Kanıt:** veri (CSV + hesap) ya da kod (`dosya:satır`).
- **Öneri / deney:** somut değişiklik ya da ölçüm; beklenen etki. (Gerekmiyorsa "yok".)
- **Güven:** düşük / orta / yüksek.
Sonda: **Bu turun en önemli 5 bulgusu** (önem sırasıyla).
"""


def tur_calistir(hedef: Path, bas: int, son: int, model: str, sure: int, efor: str | None = None) -> str:
    (hedef / "GOREV.md").write_text(GOREV.format(bas=bas, son=son), encoding="utf-8")
    komut = [AGY, "--print", f"GOREV.md'yi oku ve SORULAR.md'deki {bas}–{son}. soruları görevdeki biçimde cevapla.",
             "--model", model, "--sandbox", "--print-timeout", f"{sure}s"]
    if efor:
        komut += ["--effort", efor]
    for k in KOD_KLASOR:
        komut += ["--add-dir", str(KOK / k)]
    t0 = time.time()
    r = subprocess.run(komut, cwd=hedef, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=sure + 180)
    out = (r.stdout or "").strip()
    if r.returncode or not out:
        out += f"\n\n[agy çıkış kodu {r.returncode}]\n{(r.stderr or '')[-2000:]}"
    return out + f"\n\n_(Gemini · {model} · sorular {bas}–{son} · {time.time() - t0:.0f} sn)_\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sorular", type=Path)
    ap.add_argument("--klasor", type=Path)
    ap.add_argument("--tur", type=int, default=4)
    ap.add_argument("--model", default="gemini-4-neon-high")
    ap.add_argument("--sure", type=int, default=2400)
    ap.add_argument("--yalniz-paket", action="store_true")
    ap.add_argument("--efor", default=None, help="agy --effort (low|medium|high|xhigh|max)")
    a = ap.parse_args()
    hedef = a.klasor or (KOK / "veri" / "dis_goz" / ("derin_" + datetime.now().strftime("%Y%m%d_%H%M")))
    if not a.klasor:
        print("paket:", hedef, paket(hedef), flush=True)
    if a.sorular:
        shutil.copyfile(a.sorular, hedef / "SORULAR.md")
    if a.yalniz_paket:
        return 0
    n = len(re.findall(r"(?m)^\s*(\d+)\.", (hedef / "SORULAR.md").read_text(encoding="utf-8")))
    adim = -(-n // a.tur)
    for i in range(a.tur):
        bas, son = i * adim + 1, min(n, (i + 1) * adim)
        if bas > son:
            break
        cikti = tur_calistir(hedef, bas, son, a.model, a.sure, a.efor)
        (hedef / f"cevap_{bas:03d}_{son:03d}.md").write_text(cikti, encoding="utf-8")
        print(f"tur {i + 1}: {bas}–{son} bitti ({len(cikti)} karakter)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
