"""'Sistemi kontrol et' dökümü (salt okunur): spot + kaldıraç ana masa özeti, çıkış nedenleri, gün gün sonuç, son kapanan 18,
açık pozisyonlar, son 24 sa karar nedenleri, önemli olaylar. Eşlikçiler: kontrol_kal_masa.py (seçimli kopya kırılımları),
kontrol_kal_oruntu.py (lab gölgelerinde işlem/hesap büyüklüğü örüntüsü). Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\kontrol_islem.py"""
import sqlite3, sys, json, time, statistics as st
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
K = str(Path(__file__).resolve().parent.parent / "veri") + "\\"
c = sqlite3.connect(f"file:{K}etre2.db?mode=ro", uri=True, timeout=10); c.row_factory = sqlite3.Row
def t(x):
    return time.strftime("%m-%d %H:%M", time.localtime(float(x))) if x else "-"
def J(s):
    try: return json.loads(s) if s else {}
    except Exception: return {}
now = time.time()
for taraf in ("spot", "kaldirac"):
    rows = [dict(r) for r in c.execute(
        "SELECT p.*, s.usd s_usd, s.ekstra s_eks, s.kaynak s_kay, s.karar_neden s_kn, s.ts s_ts, s.alinan_ts s_al, tr.ad t_ad, tr.puan t_puan"
        " FROM pozisyon p LEFT JOIN sinyal s ON s.id=p.sinyal_id LEFT JOIN trader tr ON tr.id=p.trader_id"
        " WHERE p.taraf=? AND p.defter='ana' ORDER BY p.acilis_ts", (taraf,))]
    kap = [r for r in rows if r["durum"] == "kapali"]
    ack = [r for r in rows if r["durum"] == "acik"]
    print(f"\n################ {taraf.upper()} ANA MASA — {len(kap)} kapalı, {len(ack)} açık (dönem {t(rows[0]['acilis_ts'])}+)")
    tp = sum(r["pnl"] or 0 for r in kap)
    print(f"gerçekleşen toplam pnl {tp:+.4f} {kap[0]['birim']} | kazanma {sum((r['pnl'] or 0)>0 for r in kap)}/{len(kap)} | ort sonuç {st.fmean(r['sonuc_pct'] or 0 for r in kap)*100:+.2f}% med {st.median(r['sonuc_pct'] or 0 for r in kap)*100:+.2f}%")
    srt = sorted(kap, key=lambda r: -(r["pnl"] or 0))
    print("en iyi 3:", [(r["sembol"], round(r["pnl"], 4)) for r in srt[:3]], "| en kötü 3:", [(r["sembol"], round(r["pnl"], 4)) for r in srt[-3:]])
    print(f"en iyi 3 hariç toplam: {tp - sum(r['pnl'] for r in srt[:3]):+.4f}")
    g = defaultdict(list)
    for r in kap: g[r["cikis_neden"]].append(r)
    print("çıkış nedeni:")
    for k, v in sorted(g.items(), key=lambda kv: -len(kv[1])):
        print(f"   {k:22s} n{len(v):3d} toplam {sum(x['pnl'] or 0 for x in v):+8.4f} ort {st.fmean(x['sonuc_pct'] or 0 for x in v)*100:+6.1f}%")
    g = defaultdict(list)
    for r in kap: g[time.strftime("%m-%d", time.localtime(r["kapanis_ts"]))].append(r)
    print("gün (kapanış):", " | ".join(f"{k} n{len(v)} {sum(x['pnl'] or 0 for x in v):+.3f}" for k, v in sorted(g.items())))
    if taraf == "kaldirac":
        g = defaultdict(list)
        for r in kap: g[r["yon"]].append(r)
        print("yön:", {k: (len(v), round(sum(x["pnl"] or 0 for x in v), 2)) for k, v in g.items()})
    gk = [r["gecikme_sn"] for r in rows if r["gecikme_sn"] is not None]
    if gk:
        gk.sort(); print(f"gecikme_sn: medyan {st.median(gk):.1f} p25 {gk[len(gk)//4]:.1f} p75 {gk[3*len(gk)//4]:.1f} maks {gk[-1]:.0f}")
    ky = [r["kayma_pct"] for r in rows if r["kayma_pct"] is not None]
    if ky: print(f"kayma_pct (giriş, trader fiyatına göre): medyan {st.median(ky)*100:+.2f}% ort {st.fmean(ky)*100:+.2f}%")
    g = defaultdict(list)
    for r in kap: g[r["s_kay"]].append(r)
    print("sinyal kaynağı:", {k: (len(v), round(sum(x["pnl"] or 0 for x in v), 3)) for k, v in g.items()})
    def satir(r):
        e = J(r["s_eks"]); d = J(r["durum_json"])
        ek = ""
        if taraf == "kaldirac":
            ek = f" tr$ {r['s_usd'] or 0:>9.0f} hesap {e.get('hesap') or 0:>10.0f} trKal {e.get('kaldirac')}"
        else:
            ek = f" alım$ {r['s_usd'] or 0:>7.0f} zirve x{r['zirve'] or 0:.2f} dip x{r['dip'] or 0:.2f} puan {r['t_puan']} kay {r['s_kay']}"
        sure = ((r["kapanis_ts"] or now) - r["acilis_ts"]) / 3600
        return (f"  #{r['id']} {t(r['acilis_ts'])}→{t(r['kapanis_ts'])} {sure:5.1f}sa {r['sembol'][:10]:10s} {r['yon'][:5]:5s} "
                f"mal {r['maliyet']:.3f} pnl {(r['pnl'] if r['pnl'] is not None else 0):+.4f} {((r['sonuc_pct'] if r['sonuc_pct'] is not None else (r['son_x'] if taraf=='kaldirac' else (r['son_x'] or 1)-1)) or 0)*100:+6.1f}% "
                f"{(r['cikis_neden'] or 'AÇIK'):16s} gec {r['gecikme_sn'] or 0:5.0f}sn{ek} {(r['t_ad'] or '')[:12]}")
    print("--- SON KAPANAN 18")
    for r in sorted(kap, key=lambda r: r["kapanis_ts"])[-18:]: print(satir(r))
    print("--- AÇIK")
    for r in ack: print(satir(r), "| son fiyat yaşı", round((now - (r["son_fiyat_ts"] or 0)) / 60, 1), "dk", J(r["durum_json"]) if taraf == "kaldirac" else "")
    # son 24 sa sinyal kararları
    print("--- son 24 sa sinyal karar nedenleri (kural adayı / seçim)")
    q = ("SELECT karar, karar_neden, COUNT(*) n FROM sinyal WHERE taraf=? AND ts>? AND karar IS NOT NULL GROUP BY 1,2 ORDER BY n DESC LIMIT 25")
    for r in c.execute(q, (taraf, now - 86400)): print("   ", r["karar"], "|", r["karar_neden"], "|", r["n"])
print("\n--- spot: son 48 sa ≥3000$ alım sinyalleri kaynak/karar")
for r in c.execute("SELECT kaynak, karar, karar_neden, COUNT(*) n, AVG(alinan_ts-ts) g FROM sinyal WHERE taraf='spot' AND yon IN ('buy','al','long') AND usd>=3000 AND ts>? GROUP BY 1,2,3 ORDER BY n DESC LIMIT 30", (now - 172800,)):
    print("   ", dict(r))
print("yon degerleri spot:", [tuple(r) for r in c.execute("SELECT yon, COUNT(*) FROM sinyal WHERE taraf='spot' AND ts>? GROUP BY 1", (now - 86400,))])
print("olay son önem>=2:")
for r in c.execute("SELECT ts,tur,taraf,metin,onem FROM olay WHERE onem>=2 AND ts>? ORDER BY id DESC LIMIT 25", (now - 86400,)):
    print("   ", t(r["ts"]), r["tur"], r["taraf"], (r["metin"] or "")[:170].replace("\n", " "))
