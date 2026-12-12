"""Paylaşılabilir veri seti üretir (ETRE v2): CSV + JSON + README, tek zip.

Gizlilik: anahtar/token/sohbet/kendi cüzdanlarımız/işlem imzaları YOK. Trader kimliği (cüzdan, HL adresi, takma ad)
kararlı kodlara çevrilir (S0001 / K0001) — analiz yapılabilir, keşfedilen trader listesi verilmez. Token adresleri,
fiyatlar ve mumlar herkese açık zincir/borsa verisidir, olduğu gibi kalır. Çalıştırma: python araclar/veri_seti.py
"""
from __future__ import annotations

import csv
import json
import sqlite3
import time
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DB = KOK / "veri" / "etre2.db"
GUN = time.strftime("%Y%m%d")
CIKTI = KOK / "disa_aktarim" / f"etre_v2_veri_seti_{GUN}"
YASAK_PARAM = ("v1_id", "v1_not", "v1_kaynak")          # iç kimlik / not


def iso(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)) if ts else ""


def main():
    c = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    CIKTI.mkdir(parents=True, exist_ok=True)
    kod = {}
    for r in c.execute("SELECT id, taraf FROM trader ORDER BY id"):
        kod[r["id"]] = f"{'S' if r['taraf'] == 'spot' else 'K'}{len([1 for v in kod.values() if v[0] == ('S' if r['taraf'] == 'spot' else 'K')]) + 1:04d}"
    T = lambda tid: kod.get(tid, "")                     # noqa: E731
    # serbest metinlerde (neden, not) geçen trader adı / adresi / kısaltılmış adresi koda çevir
    import re
    esle = {}
    for r in c.execute("SELECT id, kimlik, ad, cuzdan FROM trader"):
        for x in (r["kimlik"], r["cuzdan"], r["ad"]):
            if x and len(x) >= 4:
                esle[x.lower()] = kod[r["id"]]
        for x in (r["kimlik"], r["cuzdan"]):
            if x and len(x) > 20:
                esle[f"{x[:4]}…{x[-4:]}".lower()] = kod[r["id"]]
                esle[x[:10].lower()] = kod[r["id"]]
    desen = re.compile("|".join(re.escape(k) for k in sorted(esle, key=len, reverse=True)), re.I) if esle else None

    def temiz(metin):
        if not metin or not desen:
            return metin
        return desen.sub(lambda m_: esle.get(m_.group(0).lower(), "?"), str(metin))
    say = {}

    def yaz(ad, basliklar, satirlar):
        with (CIKTI / ad).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(basliklar)
            n = 0
            for s in satirlar:
                w.writerow(s)
                n += 1
        say[ad] = n

    # 1) ana defter işlemleri (simülasyon, gerçekçi dolum modeli)
    yaz("ana_islemler.csv",
        ["islem_no", "taraf", "trader", "token_ya_da_coin", "sembol", "yon", "durum", "acilis", "kapanis", "sure_dk",
         "giris_fiyat", "trader_fiyat", "giris_farki_pct", "gecikme_sn", "kaldirac", "maliyet", "birim", "pnl",
         "sonuc_pct", "cikis_nedeni", "ana_para_alindi", "zirve_x", "dip_x", "ucret", "funding", "deneme_koltugu"],
        ([p["id"], p["taraf"], T(p["trader_id"]), p["varlik"], p["sembol"], p["yon"], p["durum"], iso(p["acilis_ts"]),
          iso(p["kapanis_ts"]), round((p["kapanis_ts"] - p["acilis_ts"]) / 60, 1) if p["kapanis_ts"] else "",
          p["giris_fiyat"], p["trader_fiyat"], round(p["kayma_pct"] * 100, 3) if p["kayma_pct"] is not None else "",
          round(p["gecikme_sn"], 2) if p["gecikme_sn"] is not None else "", p["kaldirac"], p["maliyet"],
          "SOL" if p["taraf"] == "spot" else "USD", p["pnl"], round(p["sonuc_pct"] * 100, 2) if p["sonuc_pct"] is not None else "",
          temiz(p["cikis_neden"]), p["ana_para"], p["zirve"], p["dip"], p["ucret"], p["funding"], p["deneme"]]
         for p in c.execute("SELECT * FROM pozisyon WHERE defter='ana' ORDER BY id")))
    # 2) işlem adımları (alım, kısmi satış, satış; kaldıraçta açılış/ekleme/azaltma/kapanış)
    yaz("islem_adimlari.csv", ["islem_no", "zaman", "adim", "miktar", "fiyat", "tutar", "ucret", "neden"],
        ([r["pozisyon_id"], iso(r["ts"]), r["tur"], r["miktar"], r["fiyat"], r["tutar"], r["ucret"], r["neden"]]
         for r in c.execute("SELECT i.* FROM islem i JOIN pozisyon p ON p.id=i.pozisyon_id WHERE p.defter='ana' ORDER BY i.id")))
    # 3) lab gölge pozisyonları (her izlenen trader'ın ilk alımı kâğıt üzerinde)
    def lab_satir(p):
        d = json.loads(p["durum_json"] or "{}")
        return [p["id"], p["taraf"], T(p["trader_id"]), p["varlik"], p["sembol"], p["yon"], p["durum"], iso(p["acilis_ts"]),
                iso(p["kapanis_ts"]), p["giris_fiyat"], p["trader_fiyat"],
                round(p["kayma_pct"] * 100, 3) if p["kayma_pct"] is not None else "",
                round(p["gecikme_sn"], 1) if p["gecikme_sn"] is not None else "", d.get("lik"), d.get("bant"),
                p["kaldirac"], p["cikis_neden"]]
    yaz("lab_golge_pozisyonlar.csv",
        ["golge_no", "taraf", "trader", "token_ya_da_coin", "sembol", "yon", "durum", "acilis", "kapanis", "giris_fiyat",
         "trader_fiyat", "giris_farki_pct", "gecikme_sn", "likidite_usd", "bant_icinde", "kaldirac", "cikis_nedeni"],
        (lab_satir(p) for p in c.execute("SELECT * FROM pozisyon WHERE defter='lab' ORDER BY id")))
    # 4) lab sonuçları: aynı gölge işlem farklı çıkış kurallarıyla (kol)
    yaz("lab_sonuclar.csv", ["golge_no", "taraf", "trader", "kural_kolu", "sonuc_pct", "acilis", "kapanis", "cikis_nedeni",
                             "bant_icinde", "fiyat_boslugu", "veri_kaynagi"],
        ([r["pozisyon_id"], r["taraf"], T(r["trader_id"]), r["kol"], round(r["sonuc"] * 100, 3) if r["sonuc"] is not None else "",
          iso(r["acilis_ts"]), iso(r["cikis_ts"]), r["neden"], r["bant"], r["bosluk"], r["kaynak"]]
         for r in c.execute("SELECT * FROM lab_sonuc ORDER BY cikis_ts")))
    # 5) sinyaller (trader alım/satımları; 'ekstra' alanı — takma ad/imza içerir — verilmez)
    yaz("sinyaller.csv", ["sinyal_no", "taraf", "trader", "islem_zamani", "bize_ulasti", "gecikme_sn", "yon",
                          "token_ya_da_coin", "sembol", "usd", "fiyat_usd", "satis_orani", "kaynak", "masa_karari", "karar_nedeni"],
        ([r["id"], r["taraf"], T(r["trader_id"]), iso(r["ts"]), iso(r["alinan_ts"]),
          round(r["alinan_ts"] - r["ts"], 2) if r["ts"] and r["alinan_ts"] else "", r["yon"], r["varlik"], r["sembol"],
          round(r["usd"], 2) if r["usd"] is not None else "", r["fiyat_usd"], r["oran"], r["kaynak"], r["karar"],
          temiz(r["karar_neden"])] for r in c.execute("SELECT * FROM sinyal ORDER BY ts")))
    # 6) trader'lar: durum, puan ve 10 parametre (kimliksiz)
    def trader_satir(t):
        p = json.loads(t["param"] or "{}")
        for k in YASAK_PARAM:
            p.pop(k, None)
        bil = p.pop("p", None) or {}
        return [T(t["id"]), t["taraf"], t["kaynak"], t["durum"], temiz(t["durum_neden"]), t["puan"], iso(t["eklenme_ts"]),
                iso(t["lab_giris_ts"]), json.dumps(bil, ensure_ascii=False),
                temiz(json.dumps({k: v for k, v in p.items() if not isinstance(v, (dict, list))}, ensure_ascii=False))]
    yaz("traderlar.csv", ["trader", "taraf", "kesif_kaynagi", "durum", "durum_nedeni", "puan_0_100", "eklenme", "lab_giris",
                          "puan_bilesenleri_json", "istatistikler_json"],
        (trader_satir(t) for t in c.execute("SELECT * FROM trader ORDER BY id")))
    yaz("trader_gecisleri.csv", ["zaman", "trader", "eski_durum", "yeni_durum", "neden"],
        ([iso(r["ts"]), T(r["trader_id"]), r["eski"], r["yeni"], temiz(r["neden"])]
         for r in c.execute("SELECT * FROM trader_log ORDER BY id")))
    yaz("puan_gecmisi.csv", ["zaman", "taraf", "trader", "puan", "parametreler_json"],
        ([iso(r["ts"]), r["taraf"], T(r["trader_id"]), r["puan"], temiz(r["param"])]
         for r in c.execute("SELECT * FROM param_gecmis ORDER BY ts")))
    # 7) kasa eğrisi, tokenler, mumlar, HL varlıkları
    yaz("kasa_egrisi.csv", ["zaman", "taraf", "mod", "kasa_birim", "kasa_usd", "nakit", "acik", "sol_usd"],
        ([iso(r["ts"]), r["taraf"], r["mod"], r["deger"], r["deger_usd"], r["nakit"], r["acik"], r["sol_usd"]]
         for r in c.execute("SELECT * FROM kasa_seri ORDER BY ts")))
    yaz("tokenler.csv", ["mint", "sembol", "ondalik", "program", "olusma", "likidite_usd", "havuz", "dex", "mcap",
                         "dondurulabilir", "vergi_bps", "guncelleme"],
        ([r["mint"], r["sembol"], r["ondalik"], r["program"], iso(r["olusma"]), r["likidite"], r["havuz"], r["dex"], r["mcap"],
          r["dondurulabilir"], r["vergi_bps"], iso(r["ts"])] for r in c.execute("SELECT * FROM token")))
    yaz("mumlar_1dk.csv", ["token", "zaman", "acilis", "yuksek", "dusuk", "kapanis", "hacim"],
        ([r["varlik"], iso(r["ts"]), r["o"], r["h"], r["l"], r["c"], r["v"]] for r in c.execute("SELECT * FROM mum ORDER BY varlik, ts")))
    yaz("hl_varliklar.csv", ["coin", "maks_kaldirac", "son_mark", "funding", "acik_pozisyon", "hacim", "guncelleme"],
        ([r["coin"], r["maks_kaldirac"], r["mark"], r["funding"], r["oi"], r["hacim"], iso(r["ts"])]
         for r in c.execute("SELECT * FROM hl_varlik")))
    # 8) kurallar (anahtarsız ayarlar + okunur kural metinleri) ve dolum kalibrasyonu
    import sys
    sys.path.insert(0, str(KOK))
    from etre2.ayar import Ayar
    a = Ayar()
    from etre2.ayar import DEFAULTS
    ayarlar = {k: a[k] for k in DEFAULTS if k != "anahtar"}          # canlı değerler, anahtar bölümü hariç
    (CIKTI / "kurallar.json").write_text(json.dumps({"ayarlar": ayarlar, "kural_metinleri": [r["metin"] for r in a.kurallar()]},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
    kal = KOK / "veri" / "kalibrasyon.json"
    if kal.exists():
        (CIKTI / "dolum_kalibrasyonu.json").write_text(kal.read_text(encoding="utf-8"), encoding="utf-8")
    ilk, son = c.execute("SELECT MIN(ts), MAX(ts) FROM sinyal").fetchone()
    (CIKTI / "ozet.json").write_text(json.dumps({"uretim": iso(time.time()), "donem": [iso(ilk), iso(son)], "satirlar": say},
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    (CIKTI / "README.md").write_text((Path(__file__).parent / "veri_seti_README.md").read_text(encoding="utf-8"), encoding="utf-8")
    zp = CIKTI.with_suffix(".zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(CIKTI.iterdir()):
            z.write(f, f"{CIKTI.name}/{f.name}")
    print(json.dumps(say, ensure_ascii=False), zp, round(zp.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
