"""Spot araştırma paketi (1 Ara, kullanıcı: "Neon'a spot için araştırma yaptır: nereden, nasıl, hangi yolla para kazanabiliriz;
tüm işlemleri ver, tüm detaylarıyla"). derin_inceleme.py paketinin veri/ klasörüne SPOT'a özel ayrıntılı dışa aktarım ekler.
Gemini komut çalıştıramaz: ham dosyaların yanında hazır kırılım tabloları (spot_kesitler_tum.md) da yazılır.

Kullanım: .venv\\Scripts\\python.exe -X utf8 araclar\\spot_arastirma_paket.py <paket klasörü>
Salt okunur (mode=ro). Anahtar / adres yazılmaz: trader ve token kimlikleri ilk 10 karakterle kısaltılır."""
from __future__ import annotations

import json
import re
import sqlite3
import statistics as st
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "araclar"))
from derin_inceleme import _t, _yaz  # noqa: E402

OZ = ("puan", "m", "yas", "d1", "d5", "d6", "d24", "v1", "v24", "al5", "sat5", "mcap", "gd")
KOLLAR = ("kopya", "ana", "stop20", "stop25", "stop40", "tp_erken", "tp_zirve", "tp_genis", "zirve30", "zirve50", "sure_yok",
          "sure_eski", "ana2x", "dip3", "erken35", "dipq")


def kirp(x):
    return None if x is None else max(-1.0, min(10.0, float(x)))


def main(hedef: Path) -> int:
    v = hedef / "veri"
    v.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(f"file:{KOK / 'veri' / 'etre2.db'}?mode=ro", uri=True, timeout=60)
    c.row_factory = sqlite3.Row
    now = time.time()
    trader = {r["id"]: dict(r) for r in c.execute("SELECT id, kimlik, kaynak, durum, puan FROM trader WHERE taraf='spot'")}

    def tad(tid):
        return ((trader.get(tid) or {}).get("kimlik") or "")[:10]

    # ---- lab sonuçları: pozisyon -> {kol: (sonuc, neden)} (yalnız temiz kollar; ':' ekli bozuk ölçüm etiketleri ayrı sayılır)
    print("lab sonuçları okunuyor…", flush=True)
    L: dict[int, dict] = defaultdict(dict)
    bozuk = 0
    for r in c.execute("SELECT pozisyon_id, kol, sonuc, neden FROM lab_sonuc WHERE taraf='spot' AND sonuc IS NOT NULL"):
        if ":" in r["kol"]:
            bozuk += 1
            continue
        L[r["pozisyon_id"]][r["kol"]] = (r["sonuc"], r["neden"])

    # ---- 1) GERÇEK + eski sim ana defter spot işlemleri, ikiz gölgeleriyle
    print("gerçek işlemler…", flush=True)
    ikiz = {}
    for r in c.execute("SELECT id, sinyal_id FROM pozisyon WHERE taraf='spot' AND defter='lab' AND sinyal_id IN "
                       "(SELECT sinyal_id FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','ana_arsiv') AND sinyal_id IS NOT NULL)"):
        ikiz[r["sinyal_id"]] = r["id"]
    R = []
    for r in c.execute("SELECT p.*, s.usd s_usd, s.kaynak s_kaynak FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                       " WHERE p.taraf='spot' AND p.defter IN ('ana','ana_arsiv') ORDER BY p.acilis_ts"):
        dj = json.loads(r["durum_json"] or "{}")
        oz = dj.get("oz") or {}
        g = L.get(ikiz.get(r["sinyal_id"]), {})
        R.append({"id": r["id"], "defter": r["defter"], "gercek": r["gercek"], "birim": r["birim"], "durum": r["durum"],
                  "acilis": _t(r["acilis_ts"]), "kapanis": _t(r["kapanis_ts"]), "sure_sa": ((r["kapanis_ts"] or now) - r["acilis_ts"]) / 3600,
                  "token": (r["varlik"] or "")[:10], "sembol": r["sembol"], "trader": tad(r["trader_id"]),
                  "trader_kaynak": (trader.get(r["trader_id"]) or {}).get("kaynak"), "sinyal_usd": r["s_usd"], "sinyal_kaynak": r["s_kaynak"],
                  "kural": dj.get("kural"), "cep": oz.get("cep"), "pilot": oz.get("pilot"), "maliyet": r["maliyet"], "gelen": r["gelen"],
                  "pnl": r["pnl"], "sonuc_pct": r["sonuc_pct"], "ucret": r["ucret"], "kira": r["kira"], "cikis_neden": r["cikis_neden"],
                  "gecikme_sn": r["gecikme_sn"], "kayma_pct": r["kayma_pct"], "giris_fiyat": r["giris_fiyat"], "trader_fiyat": r["trader_fiyat"],
                  "zirve_x": r["zirve"], "dip_x": r["dip"], "merdiven": r["merdiven"],   # DB'de zaten kat (x = fiyat / giriş)
                  "lik": dj.get("lik") if dj.get("lik") is not None else oz.get("lik"),
                  **{k: oz.get(k) for k in OZ},
                  "ikiz_kopya": (g.get("kopya") or (None,))[0], "ikiz_ana": (g.get("ana") or (None,))[0]})
    n_g = _yaz(v / "spot_islemler_tum.csv", R)

    # ---- 2) BÜTÜN spot gölgeleri: özellik + karar + temiz kolların sonucu
    print("gölgeler…", flush=True)
    G = []
    for r in c.execute("SELECT p.id, p.trader_id, p.varlik, p.acilis_ts, p.gecikme_sn, p.kayma_pct, p.durum_json, s.usd, s.kaynak,"
                       " s.karar, s.karar_neden FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id"
                       " WHERE p.taraf='spot' AND p.defter='lab' ORDER BY p.acilis_ts"):
        k = L.get(r["id"])
        if not k or ("ana" not in k and "kopya" not in k):
            continue
        dj = json.loads(r["durum_json"] or "{}")
        oz = dj.get("oz") or {}
        t = trader.get(r["trader_id"]) or {}
        G.append({"pid": r["id"], "ts": r["acilis_ts"], "acilis": _t(r["acilis_ts"]), "token": (r["varlik"] or "")[:10],
                  "trader": (t.get("kimlik") or "")[:10], "trader_kaynak": t.get("kaynak"), "trader_durum": t.get("durum"),
                  "sinyal_usd": r["usd"], "sinyal_kaynak": r["kaynak"], "masa_karar": r["karar"], "masa_neden": r["karar_neden"],
                  "gecikme_sn": r["gecikme_sn"], "fark_trader": r["kayma_pct"], "fk": dj.get("fk"), "lik": dj.get("lik"),
                  "kontrol": dj.get("kontrol"), **{k_: oz.get(k_) for k_ in OZ},
                  **{f"{kol}": kirp((k.get(kol) or (None,))[0]) for kol in KOLLAR},
                  "ana_cikis": (k.get("ana") or (None, None))[1], "kopya_cikis": (k.get("kopya") or (None, None))[1]})
    # ayrıntılı dosya: gerçek teklif kolu olan gölgeler (bizim Jupiter teklifimizle fiyatlanan, en gerçekçi ölçüm)
    n_k = _yaz(v / "spot_golge_kopya_tum.csv", [{k_: x[k_] for k_ in x if k_ != "ts"} for x in G if x["kopya"] is not None])
    # okunan fiyatlı 'ana' kolunun tamamı çok büyük: ≥ 1000 $ sinyaller ayrıntılı
    n_a = _yaz(v / "spot_golge_ana_1000usd.csv",
               [{k_: x[k_] for k_ in ("acilis", "token", "trader", "trader_kaynak", "sinyal_usd", "sinyal_kaynak", "masa_karar", "masa_neden",
                                      "gecikme_sn", "lik", *OZ, "ana", "stop20", "stop40", "tp_erken", "tp_zirve", "zirve30", "sure_yok",
                                      "ana2x", "dip3", "ana_cikis")}
                for x in G if x["ana"] is not None and (x["sinyal_usd"] or 0) >= 1000])

    # ---- 3) kırılım tabloları (bütün gölgeler)
    print("kırılımlar…", flush=True)
    md = [f"# Spot gölge kırılımları ({_t(now)})\n",
          "Değerler sonuç oranı (0,05 = +%5), [-1, +10] kırpık. `kopya` = bizim Jupiter teklifimizle giriş + çekirdek çıkış (EN GERÇEKÇİ);",
          "`ana` = okunan fiyatla giriş (iyimser; teklif alınamayan küçük tokenleri de içerir). en iyi 3 hariç = en çok kazandıran 3 TOKEN",
          "çıkarılınca ortalama. 1./2. yarı = zamana göre ikiye bölünmüş. Bozuk ölçüm etiketli (':' ekli) kol kayıtları dışarıda: "
          f"{bozuk} kayıt.\n"]

    def ist(rows, kol):
        xs = sorted(((x[kol], x["ts"], x["token"]) for x in rows if x.get(kol) is not None), key=lambda z: z[1])
        if len(xs) < 20:
            return None
        vals = [z[0] for z in xs]
        tok = defaultdict(float)
        for z in xs:
            tok[z[2]] += z[0]
        en = set(sorted(tok, key=lambda q: -tok[q])[:3])
        kal = [z[0] for z in xs if z[2] not in en]
        h = len(vals) // 2
        return (len(vals), len(tok), st.fmean(vals), st.median(vals), st.fmean(kal) if kal else float("nan"),
                sum(1 for q in vals if q > 0) / len(vals), sum(1 for q in vals if q <= -0.5) / len(vals), st.fmean(vals[:h]), st.fmean(vals[h:]))

    def tablo(baslik, kova, kollar=("kopya", "ana")):
        Gr = defaultdict(list)
        for x in G:
            try:
                b = kova(x)
            except (TypeError, ValueError):
                b = None
            if b is not None:
                Gr[b].append(x)
        md.append(f"\n## {baslik}\n")
        md.append("| kova | kol | n | token | ort | medyan | en iyi 3 hariç | kazanma | batan(≤-%50) | 1. yarı | 2. yarı |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for b in sorted(Gr, key=str):
            for kol in kollar:
                s = ist(Gr[b], kol)
                if s:
                    md.append(f"| {b} | {kol} | {s[0]} | {s[1]} | {s[2]:+.3f} | {s[3]:+.3f} | {s[4]:+.3f} | {s[5]:.0%} | {s[6]:.0%} |"
                              f" {s[7]:+.3f} | {s[8]:+.3f} |")

    def kv(x, sinirlar, etiket=None):
        if x is None:
            return "bilinmiyor"
        x = float(x)
        for i, s in enumerate(sinirlar):
            if x < s:
                return f"{i:02d} <{s:g}" if etiket is None else etiket[i]
        return f"{len(sinirlar):02d} ≥{sinirlar[-1]:g}"

    tablo("Hepsi", lambda x: "hepsi", KOLLAR)
    tablo("Sinyal tutarı (USD)", lambda x: kv(x["sinyal_usd"], [100, 300, 1000, 3000, 10000, 30000]))
    tablo("Trader puanı (sinyal anı)", lambda x: kv(x["puan"], [30, 45, 60, 70, 80, 90]))
    tablo("Likidite (USD)", lambda x: kv(x["lik"], [10e3, 30e3, 100e3, 300e3, 1e6, 3e6]))
    tablo("Piyasa değeri (mcap)", lambda x: kv(x["mcap"], [100e3, 300e3, 1e6, 3e6, 10e6, 100e6]))
    tablo("Havuz yaşı (saat)", lambda x: kv(x["yas"], [1, 6, 24, 72, 168, 720]))
    tablo("Fiyat kaynağı (fk)", lambda x: x["fk"] or "?")
    tablo("Fiyat farkı: bizim giriş ↔ trader fiyatı", lambda x: kv(x["fark_trader"], [-0.02, 0.0, 0.001, 0.01, 0.03, 0.1]))
    tablo("Gecikme (sn)", lambda x: kv(x["gecikme_sn"], [2, 5, 10, 20, 60, 300]))
    tablo("Son 5 dk değişim (d5)", lambda x: kv(x["d5"], [-0.1, -0.03, 0, 0.03, 0.1, 0.3]))
    tablo("Son 1 sa değişim (d1)", lambda x: kv(x["d1"], [-0.2, -0.05, 0, 0.05, 0.2, 0.5]))
    tablo("Trend (m, 12 sa)", lambda x: kv(x["m"], [-0.3, -0.1, 0, 0.1, 0.3, 1.0]))
    tablo("5 dk alım/satım oranı", lambda x: None if x["al5"] is None or x["sat5"] is None else kv(x["al5"] / max(1, x["sat5"]), [0.5, 1, 1.5, 2, 3, 5]))
    tablo("1 sa hacim / likidite", lambda x: None if not x["v1"] or not x["lik"] else kv(x["v1"] / x["lik"], [0.05, 0.2, 0.5, 1, 3]))
    tablo("Sinyal kaynağı", lambda x: x["sinyal_kaynak"] or "?")
    tablo("Trader kaynağı", lambda x: x["trader_kaynak"] or "?")
    tablo("Trader durumu (şimdi)", lambda x: x["trader_durum"] or "?")
    tablo("Masa kararı / ret nedeni", lambda x: f"{x['masa_karar']}/{x['masa_neden']}" if x["masa_karar"] else None)
    tablo("Saat (yerel)", lambda x: f"{time.localtime(x['ts']).tm_hour:02d}")
    tablo("Haftanın günü", lambda x: "Pzt Sal Çar Per Cum Cmt Paz".split()[time.localtime(x["ts"]).tm_wday])
    tablo("Hafta", lambda x: time.strftime("%Y-%W", time.localtime(x["ts"])))
    tablo("Çıkış nedeni ('ana' kolu)", lambda x: x["ana_cikis"], ("ana",))
    tablo("Çıkış nedeni ('kopya' kolu)", lambda x: x["kopya_cikis"], ("kopya",))
    (v / "spot_kesitler_tum.md").write_text("\n".join(md), encoding="utf-8")

    # ---- 4) trader özeti (gölge): her trader'ın kopya / ana sonucu, iki yarı
    T = defaultdict(list)
    for x in G:
        T[x["trader"]].append(x)
    R = []
    for tr, rows in T.items():
        a = ist(rows, "ana")
        k = ist(rows, "kopya")
        if not a and not k:
            continue
        R.append({"trader": tr, "kaynak": rows[0]["trader_kaynak"], "durum": rows[0]["trader_durum"],
                  "puan_son": next((x["puan"] for x in reversed(rows) if x["puan"] is not None), None),
                  "ilk": rows[0]["acilis"], "son": rows[-1]["acilis"],
                  **({"ana_n": a[0], "ana_token": a[1], "ana_ort": a[2], "ana_medyan": a[3], "ana_eniyi3_haric": a[4], "ana_h1": a[7],
                      "ana_h2": a[8]} if a else {}),
                  **({"kopya_n": k[0], "kopya_ort": k[2], "kopya_eniyi3_haric": k[4], "kopya_h1": k[7], "kopya_h2": k[8]} if k else {})})
    alan = ["trader", "kaynak", "durum", "puan_son", "ilk", "son", "ana_n", "ana_token", "ana_ort", "ana_medyan", "ana_eniyi3_haric",
            "ana_h1", "ana_h2", "kopya_n", "kopya_ort", "kopya_eniyi3_haric", "kopya_h1", "kopya_h2"]
    R = [{k_: r.get(k_) for k_ in alan} for r in sorted(R, key=lambda r: -(r.get("ana_n") or 0))]
    n_t = _yaz(v / "spot_trader_ozet.csv", R)

    # ---- 5) günlük huni: sinyal -> karar
    R = [dict(r) for r in c.execute(
        "SELECT date(ts, 'unixepoch', 'localtime') gun, karar, karar_neden, COUNT(*) n, SUM(usd>=3000) n_3000 FROM sinyal"
        " WHERE taraf='spot' AND yon='buy' GROUP BY 1,2,3 ORDER BY 1,4 DESC")]
    n_h = _yaz(v / "spot_huni_gunluk.csv", R)
    c.close()

    for p in v.iterdir():
        metin = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\d{8,10}:[A-Za-z0-9_-]{30,}|[1-9A-HJ-NP-Za-km-z]{80,}|0x[0-9a-fA-F]{64}", metin):
            raise SystemExit(f"GÜVENLİK: {p.name} anahtar biçimli dize içeriyor — paket iptal")
    print(f"islemler {n_g} · golge_kopya {n_k} · golge_ana_1000usd {n_a} · trader {n_t} · huni {n_h} · bütün gölge {len(G)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
