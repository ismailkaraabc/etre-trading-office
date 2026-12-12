"""KURAL DENETİMİ (28 Kas, kullanıcı: "kuralların hepsine baştan bak, tek tek söylemek zorunda mıyım"). Salt okunur.

Her giriş kuralının dayandığı ÖLÇÜYÜ (alım tutarı, likidite, puan, havuz yaşı, trend, kaynak… / kaldıraçta işlem tutarı, hesap,
inanç, fonlama, yön…) bütün gölge kayıtları üstünde dilimlere ayırır ve her dilimin sonucunu verir. Kuralın ELEDİĞİ dilim, GİRDİĞİ
dilimden kötü değilse o kural için neden yoktur. Ret nedeni kaydı yalnız İLK takılan süzgeci yazdığı için ölçüye bakılır; ölçüsü
olmayan kurallar (ilk alım değil, tekrar giriş, bant, güvenlik…) ret nedenine göre ayrı tabloda.

Spot: gerçek teklifli 'kopya' kolu, token başına ilk sinyal. Kaldıraç: seçili trader sinyalleri, 'ana' kolu (canlı çıkış kuralının
ikizi), kaldıraçsız fiyat getirisi, coin kümeli.

    .venv\\Scripts\\python.exe -X utf8 araclar\\olcum_kural_denetim.py [--gun 21]
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import statistics as st
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUN = int(sys.argv[sys.argv.index("--gun") + 1]) if "--gun" in sys.argv else 21
c = sqlite3.connect("file:" + os.path.join(KOK, "veri", "etre2.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=60)
c.row_factory = sqlite3.Row
t0 = time.time() - GUN * 86400


def satir(ad: str, L: list[dict], alan: str = "s", kume: str = "tok", ilk: bool = True, min_n: int = 12, isaret: str = " ") -> None:
    if ilk:
        d: dict = {}
        for x in sorted(L, key=lambda x: x["ts"]):
            d.setdefault(x[kume], x)
        L = list(d.values())
    L = sorted((x for x in L if x.get(alan) is not None), key=lambda x: x["ts"])
    if len(L) < min_n:
        print(f"   {isaret} {ad:<22} n {len(L):>4} (az)")
        return
    v = [x[alan] for x in L]
    h = len(v) // 2
    g: dict = {}
    for x in L:
        g.setdefault(x[kume], []).append(x[alan])
    ks = list(g)
    rnd = random.Random(4)
    bs = sorted(st.fmean([y for k in rnd.choices(ks, k=len(ks)) for y in g[k]]) for _ in range(500))
    ust = set(sorted(ks, key=lambda k: -sum(g[k]))[:3])
    h3 = [y for k in ks if k not in ust for y in g[k]]
    print(f"   {isaret} {ad:<22} n {len(v):>4} · ort {st.fmean(v) * 100:+6.1f}% (H1 {st.fmean(v[:h]) * 100:+6.1f} / H2 {st.fmean(v[h:]) * 100:+6.1f})"
          f" · en iyi 3 hariç {st.fmean(h3) * 100 if h3 else 0:+6.1f}% · GA[{bs[12] * 100:+6.1f}, {bs[487] * 100:+6.1f}] · artı %{sum(x > 0 for x in v) / len(v) * 100:.0f}"
          + (f" · 2x+ %{sum(x >= 1 for x in v) / len(v) * 100:.1f}" if kume == "tok" else ""))


def tablo(baslik: str, L: list[dict], f, kovalar, **kw) -> None:
    """kovalar: [(etiket, koşul, işaret)] — işaret '✓' = canlı kural GİRER, '✗' = ELER, ' ' = nötr"""
    print(f"  {baslik}")
    for et, g, isr in kovalar:
        satir(et, [x for x in L if f(x) is not None and g(f(x))], isaret=isr, **kw)
    bos = [x for x in L if f(x) is None]
    if len(bos) >= 12:
        satir("(bilinmiyor)", bos, isaret=" ", **kw)


# ================================================================ SPOT
print(f"=== SPOT · son {GUN} gün · 'kopya' kolu (gerçek teklif; trader'la gir/çık) · token başına ilk sinyal ===")
S = []
for r in c.execute("""SELECT s.ts, s.varlik, s.usd, s.kaynak, s.karar, s.karar_neden, p.id pid, p.durum_json FROM sinyal s JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab'
                      WHERE s.taraf='spot' AND s.yon='buy' AND s.usd>=500 AND s.ts>?""", (t0,)):
    K = {x["kol"]: x["sonuc"] for x in c.execute("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol IN ('kopya','ana')", (r["pid"],))}
    if "kopya" not in K:
        continue
    dj = json.loads(r["durum_json"] or "{}")
    oz = dj.get("oz") or {}
    S.append(dict(ts=r["ts"], tok=r["varlik"], usd=r["usd"], kay=r["kaynak"], karar=r["karar"], neden=r["karar_neden"], s=K["kopya"], ana=K.get("ana"),
                  lik=dj.get("lik") or None, puan=oz.get("puan"), yas=oz.get("yas"), m=oz.get("m"), mcap=oz.get("mcap"), d1=oz.get("d1"), d24=oz.get("d24"),
                  al5=oz.get("al5"), sat5=oz.get("sat5"), v24=oz.get("v24")))
print(f"  gölge (alım ≥ 500 $, kopya kolu var): {len(S)} sinyal, {len({x['tok'] for x in S})} token")
B = [x for x in S if x["usd"] >= 3000]
tablo("ALIM TUTARI (kural: ≥ 3000 $)", S, lambda x: x["usd"], [("500–1000 $", lambda v: v < 1000, "✗"), ("1000–3000 $", lambda v: 1000 <= v < 3000, "✗"),
                                                             ("3000–10000 $", lambda v: 3000 <= v < 10000, "✓"), ("10000 $+", lambda v: v >= 10000, "✓")])
for ad, L in (("alım ≥ 3000 $", B), ("alım 1000–3000 $", [x for x in S if 1000 <= x["usd"] < 3000])):
    print(f" --- {ad} kümesinde diğer ölçüler")
    tablo("LİKİDİTE (kural: 30 bin–1 M $)", L, lambda x: x["lik"], [("< 30 bin", lambda v: v < 3e4, "✗"), ("30–100 bin", lambda v: 3e4 <= v < 1e5, "✓"),
                                                                  ("100 bin–1 M", lambda v: 1e5 <= v < 1e6, "✓"), ("> 1 M", lambda v: v >= 1e6, "✗")])
    tablo("TRADER PUANI (kural: ≥ 45)", L, lambda x: x["puan"], [("< 30", lambda v: v < 30, "✗"), ("30–45", lambda v: 30 <= v < 45, "✗"), ("45–60", lambda v: 45 <= v < 60, "✓"),
                                                               ("60–75", lambda v: 60 <= v < 75, "✓"), ("75+", lambda v: v >= 75, "✓")])
    tablo("HAVUZ YAŞI (kural: ≥ 7 gün; genç havuz pilotu ayrı)", L, lambda x: x["yas"], [("< 1 sa", lambda v: v < 1, "✗"), ("1–24 sa", lambda v: 1 <= v < 24, "✗"),
                                                                                    ("1–7 gün", lambda v: 24 <= v < 168, "✗"), ("7 gün+", lambda v: v >= 168, "✓")])
    tablo("12 SA TREND (kural: 0 < değişim < %10)", L, lambda x: x["m"], [("≤ 0 (düşen)", lambda v: v <= 0, "✗"), ("0–%10", lambda v: 0 < v < 0.10, "✓"),
                                                                        ("%10–50", lambda v: 0.10 <= v < 0.5, "✗"), ("> %50", lambda v: v >= 0.5, "✗")])
    tablo("KAYNAK (kural: zincir-pump girilmez)", L, lambda x: x["kay"], [("zincir-pump", lambda v: v == "zincir-pump", "✗"), ("zincir-ws", lambda v: v == "zincir-ws", "✓"),
                                                                       ("akis", lambda v: v == "akis", "✓")])
    tablo("PİYASA DEĞERİ (çekirdekte kural yok)", L, lambda x: x["mcap"], [("< 150 bin", lambda v: v < 1.5e5, " "), ("150–500 bin", lambda v: 1.5e5 <= v < 5e5, " "),
                                                                        ("500 bin–2 M", lambda v: 5e5 <= v < 2e6, " "), ("2–10 M", lambda v: 2e6 <= v < 1e7, " "), ("10 M+", lambda v: v >= 1e7, " ")])
    tablo("SON 5 DK ALIŞ/SATIŞ (kural yok)", L, lambda x: (x["al5"] / max(1, x["sat5"])) if x["al5"] is not None and x["sat5"] is not None else None,
          [("alış < satış", lambda v: v < 1, " "), ("1–2 kat", lambda v: 1 <= v < 2, " "), ("2 kat+", lambda v: v >= 2, " ")])
print(" --- RET NEDENİNE GÖRE (ölçüsü olmayan kurallar; alım ≥ 1000 $, o aşamaya ulaşan sinyaller)")
N: dict = {}
for x in S:
    if x["usd"] >= 1000:
        N.setdefault(x["neden"] if x["karar"] == "atlandi" else ("AÇILDI" if x["karar"] == "acildi" else "(karar yok)"), []).append(x)
for ad in sorted(N, key=lambda k: -len(N[k])):
    satir(str(ad), N[ad], isaret="✓" if ad == "AÇILDI" else "✗", min_n=8)

# ================================================================ KALDIRAÇ
print(f"\n=== KALDIRAÇ · son {GUN} gün · SEÇİLİ trader sinyalleri · 'ana' kolu (canlı çıkışın ikizi), kaldıraçsız · coin kümeli ===")
Kd = []
for r in c.execute("""SELECT s.ts, s.varlik, s.usd, s.karar, s.karar_neden, s.ekstra, s.fiyat_usd, p.id pid, p.kaldirac, p.durum_json FROM sinyal s
                      JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab' WHERE s.taraf='kaldirac' AND s.yon='open' AND s.ts>?""", (t0,)):
    dj = json.loads(r["durum_json"] or "{}")
    if not dj.get("secili"):
        continue
    kd = max(1.0, float(r["kaldirac"] or 1))
    K = {x["kol"]: x["sonuc"] / kd for x in c.execute("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol IN ('ana','canli')", (r["pid"],))}
    if "ana" not in K:
        continue
    ek = json.loads(r["ekstra"] or "{}")
    try:
        t_usd = abs(float(ek.get("sonra") or 0) - float(ek.get("once") or 0)) * float(r["fiyat_usd"] or 0)
    except (TypeError, ValueError):
        t_usd = None
    hesap = ek.get("hesap")
    rej = dj.get("rejim") or {}
    yon = ek.get("yon")
    fr = rej.get("fnd")
    Kd.append(dict(ts=r["ts"], coin=r["varlik"], s=K["ana"], canli=K.get("canli"), usd=t_usd or None, hesap=hesap, yon=yon, tlev=ek.get("kaldirac"),
                   inanc=(t_usd / float(hesap)) if t_usd and hesap else None, fnd=(fr * (1 if yon == "long" else -1)) if fr is not None and yon else None,
                   btc4=(rej.get("btc4") * (1 if yon == "long" else -1)) if rej.get("btc4") is not None and yon else None, neden=r["karar_neden"], karar=r["karar"],
                   katman=dj.get("katman"), sb=dj.get("sb")))
print(f"  seçili gölge ('ana' kolu kapanmış): {len(Kd)} sinyal, {len({x['coin'] for x in Kd})} coin")
kw = dict(kume="coin", ilk=False)
satir("HEPSİ", Kd, **kw)
tablo("İŞLEM TUTARI (kural: trader ≥ 250 $)", Kd, lambda x: x["usd"], [("< 250 $", lambda v: v < 250, "✗"), ("250–1000 $", lambda v: 250 <= v < 1000, "✓"),
                                                                      ("1000–10000 $", lambda v: 1e3 <= v < 1e4, "✓"), ("10000 $+", lambda v: v >= 1e4, "✓")], **kw)
tablo("TRADER HESABI (kural: ≥ 1000 $)", Kd, lambda x: x["hesap"], [("< 1000 $", lambda v: v < 1e3, "✗"), ("1000–10000 $", lambda v: 1e3 <= v < 1e4, "✓"),
                                                                    ("10–100 bin $", lambda v: 1e4 <= v < 1e5, "✓"), ("100 bin $+", lambda v: v >= 1e5, "✓")], **kw)
tablo("İNANÇ = işlem / hesap (kural: < 1,5 kat)", Kd, lambda x: x["inanc"], [("< 0,1", lambda v: v < 0.1, "✓"), ("0,1–0,5", lambda v: 0.1 <= v < 0.5, "✓"),
                                                                           ("0,5–1,5", lambda v: 0.5 <= v < 1.5, "✓"), ("1,5 kat+", lambda v: v >= 1.5, "✗")], **kw)
tablo("FONLAMA, bizim yönümüze göre saatlik (kural: aleyhe > %0,05 girilmez)", Kd, lambda x: x["fnd"],
      [("lehe (alıyoruz)", lambda v: v < 0, "✓"), ("aleyhe ≤ %0,05", lambda v: 0 <= v <= 0.0005, "✓"), ("aleyhe > %0,05", lambda v: v > 0.0005, "✗")], **kw)
tablo("YÖN (kural yok; net yön sınırı var)", Kd, lambda x: x["yon"], [("long", lambda v: v == "long", " "), ("short", lambda v: v == "short", " ")], **kw)
tablo("BTC SON 4 SA, yönümüze göre (kural yok)", Kd, lambda x: x["btc4"], [("aleyhe > %1", lambda v: v < -0.01, " "), ("±%1 içinde", lambda v: -0.01 <= v <= 0.01, " "),
                                                                          ("lehe > %1", lambda v: v > 0.01, " ")], **kw)
tablo("TRADER KALDIRACI (kural yok; biz 2x)", Kd, lambda x: x["tlev"], [("1–2x", lambda v: v <= 2, " "), ("3–5x", lambda v: 2 < v <= 5, " "), ("6–10x", lambda v: 5 < v <= 10, " "),
                                                                       ("10x+", lambda v: v > 10, " ")], **kw)
print(" --- RET NEDENİNE GÖRE")
N = {}
for x in Kd:
    N.setdefault(x["neden"] if x["karar"] == "atlandi" else ("AÇILDI" if x["karar"] == "acildi" else str(x["karar"])), []).append(x)
for ad in sorted(N, key=lambda k: -len(N[k])):
    satir(str(ad), N[ad], isaret="✓" if ad == "AÇILDI" else "✗", min_n=8, **kw)
