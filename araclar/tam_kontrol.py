"""TAM KONTROL (28 Kas, kullanıcı: "sistemi kontrol et dediğimde çok basit kontroller yapıyorsun; cepler, durumlar, işlemler,
yaptıklarımız ne durumda, işlemler ne yapmış, ne yapabilirdi…"). Salt okunur. aksam_kontrol.py (para / sağlık) ile BİRLİKTE koşulur.

  A. CEPLER        : dört cebin dönem anahtarı, göstergesi, açılmaya uzaklığı, bütçe ve sayaçlar
  B. DEĞİŞİKLİKLER : son kural değişikliklerinin canlıdaki izi (ters sinyal dönüşü, aktif çıkış, koşucu sınırları, seçim penceresi)
  C. KAPANANLAR    : her gerçek işlem ne yaptı, ne yapabilirdi — gerçekleşen, görülen zirve, yakalanan pay, aynı sinyalin gölge kolları
  D. AÇIKLAR       : yaş, anlık getiri, zirve, hangi kurala ne kadar uzak
  E. KAÇANLAR      : reddedilip gölgede iyi sonuç veren sinyaller (neden + sonuç) ve nedene göre özet

    .venv\\Scripts\\python.exe -X utf8 araclar\\tam_kontrol.py [--saat 24]
"""
from __future__ import annotations

import json
import os
import sqlite3
import statistics as st
import sys
import time
import urllib.request
from dataclasses import replace
from pathlib import Path

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.kurallar import Durum  # noqa: E402

SAAT = float(sys.argv[sys.argv.index("--saat") + 1]) if "--saat" in sys.argv else 24.0
now = time.time()
t0 = now - SAAT * 3600
A = Ayar(Path(KOK) / "settings.json")
c = sqlite3.connect("file:" + os.path.join(KOK, "veri", "etre2.db").replace("\\", "/") + "?mode=ro", uri=True, timeout=60)
c.row_factory = sqlite3.Row
sa = lambda ts: time.strftime("%d.%m %H:%M", time.localtime(ts))  # noqa: E731
yz = lambda x: "    —  " if x is None else f"{x * 100:+6.1f}%"  # noqa: E731


def api(yol):
    try:
        return json.loads(urllib.request.urlopen("http://127.0.0.1:8800/api/" + yol, timeout=10).read())
    except Exception:  # noqa: BLE001
        return {}


def golge(sinyal_id, taraf):
    """Aynı sinyalin gölge kolları: {kol: getiri} (kaldıraçta kaldıraçsız fiyat getirisi)."""
    if not sinyal_id:
        return {}
    l = c.execute("SELECT id, kaldirac FROM pozisyon WHERE sinyal_id=? AND defter='lab' AND taraf=?", (sinyal_id, taraf)).fetchone()
    if not l:
        return {}
    kd = max(1.0, float(l["kaldirac"] or 1)) if taraf == "kaldirac" else 1.0
    return {r["kol"]: r["sonuc"] / kd for r in c.execute("SELECT kol, sonuc FROM lab_sonuc WHERE pozisyon_id=?", (l["id"],)) if ":" not in r["kol"]}


# ============================================================ A. CEPLER
S = api("saglik")
print(f"TAM KONTROL {sa(now)} · pencere son {SAAT:g} saat\n")
print("=== A. CEPLER (dönem anahtarı: son 7 gün gölge ortalaması > 0 VE en iyi 3 hariç > 0) ===")
for ad, d, birim in (("spot", S.get("cep") or {}, "tok"), ("kaldıraç", S.get("kal_cep") or {}, "coin")):
    for cep, v in d.items():
        if isinstance(v, dict) and "anahtar" not in v and v.get("aktif"):
            # 3 Ara: dönem anahtarı olmayan AÇIK cepler (onay / likidite / kaçan) de görünsün; asıl işlem açanlar bunlar
            b = v.get("butce") or {}
            print(f"  {ad:<9}{cep:<9} AÇIK (anahtarsız) · boy %{v.get('boy_pct', '?')} · kapanan {b.get('kapanan', 0)} · net {b.get('net', 0):+.4f}"
                  f" · açık {b.get('acik', 0)} (açık zarar {b.get('acik_zarar', 0):+.4f})" + (f" · min puan {v['min_puan']:g}" if v.get("min_puan") else ""))
            continue
        if not isinstance(v, dict) or "anahtar" not in v:
            continue
        ort = v.get("dengeli", v.get("ort"))
        eksik = []
        if ort is not None and ort <= 0:
            eksik.append(f"ortalama {ort * 100:+.2f}% (0'ın üstü gerek)")
        if v.get("haric3") is not None and v["haric3"] <= 0:
            eksik.append(f"en iyi 3 hariç {v['haric3'] * 100:+.2f}%")
        ek = {k: v[k] for k in ("kat", "poz_siniri", "net_siniri", "long", "short") if k in v}
        print(f"  {ad:<9}{cep:<9} anahtar {'AÇIK ' if v.get('anahtar') else 'kapalı'} · gölge n {v.get('n')} / {v.get(birim, v.get('tok', v.get('coin')))} {birim}"
              f" · ort {yz(v.get('ort'))} · en iyi 3 hariç {yz(v.get('haric3'))} · {ek}" + (f"\n{'':20}açılması için: " + "; ".join(eksik) if eksik and not v.get("anahtar") else ""))
        if v.get("butce"):
            print(f"{'':20}bütçe/sayaç: {json.dumps(v['butce'], ensure_ascii=False)[:170]}")
    if d.get("say"):
        print(f"  {ad} cep ret sayaçları (bu oturum): {d['say']}")
R = S.get("risk") or {}
for t, v in R.items():
    if isinstance(v, dict):
        print(f"  kanıt {t}: {json.dumps({k: v[k] for k in list(v)[:8]}, ensure_ascii=False)[:200]}")

# ============================================================ B. DEĞİŞİKLİKLER
print("\n=== B. SON KURAL DEĞİŞİKLİKLERİNİN CANLIDAKİ İZİ ===")
g7 = now - 7 * 86400
n_ters = c.execute("SELECT COUNT(*), COALESCE(SUM(pnl),0) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND cikis_neden='ters_sinyal'").fetchone()
print(f"  ters sinyalde dönüş (28 Kas 16:21): kapatılan {n_ters[0]} pozisyon, o pozisyonların sonucu {n_ters[1]:+.2f} $")
for r in c.execute("SELECT id, varlik, yon, acilis_ts FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum_json LIKE '%\"don\":%' ORDER BY id DESC LIMIT 5"):
    print(f"     dönüşle açılan #{r['id']} {r['varlik']} {r['yon']} {sa(r['acilis_ts'])}")
av = c.execute("SELECT COUNT(*) FROM sinyal WHERE taraf='kaldirac' AND karar_neden='acik_var' AND ts>?", (t0,)).fetchone()[0]
print(f"     aynı dönemde 'acik_var' ile atlanan sinyal: {av} (dönüş koşulu sağlanmayanlar: aynı yön / daha iyi olmayan trader)")
print("  aktif çıkış (28 Kas 16:47) — kaldıraç kapanışları, çıkış nedenine göre (son 7 gün):")
for r in c.execute("SELECT cikis_neden, COUNT(*) n, SUM(pnl) p, AVG(sonuc_pct) o, MAX(kapanis_ts) son FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                   " AND durum='kapali' AND trader_id!=0 AND kapanis_ts>? GROUP BY 1 ORDER BY 2 DESC", (g7,)):
    print(f"     {r['cikis_neden']:<16} n {r['n']:>3} · toplam {r['p']:+7.2f} $ · ort {r['o'] * 100:+6.1f}% teminat · son {sa(r['son'])}")
kc = c.execute("SELECT durum, COUNT(*) n, COALESCE(SUM(pnl),0) p FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1 AND durum_json LIKE '%\"cep\": \"kosucu\"%' GROUP BY 1").fetchall()
print("  koşucu cebi (sınırlar 28 Kas 16:42'de günde 10 / 8 açık / %1): " + (" · ".join(f"{r['durum']} {r['n']} ({r['p']:+.4f} SOL)" for r in kc) or "henüz işlem yok"))
sc_ = (S.get("cep") or {}).get("secim") or {}
ks = c.execute("SELECT durum, COUNT(*) n, COALESCE(SUM(pnl),0) p FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1 AND durum_json LIKE ? GROUP BY 1",
               ('%"cep": "secim"%',)).fetchall()
print(f"  seçim cebi (29 Kas): seçili trader {sc_.get('secili')} / aday {sc_.get('aday')} · işlemler: "
      + (" · ".join(f"{r['durum']} {r['n']} ({r['p']:+.4f} SOL)" for r in ks) or "henüz yok") + f" · sayaç {sc_.get('butce')}")
for nd in ("cep_gunluk", "cep_dolu", "cep_butce"):
    n = c.execute("SELECT COUNT(*) FROM sinyal WHERE taraf='spot' AND karar_neden=? AND ts>?", (nd, t0)).fetchone()[0]
    if n:
        print(f"     sınıra takılan sinyal: {nd} {n}")
try:
    ss = json.loads(c.execute("SELECT v FROM meta WHERE k='kal_secim_son'").fetchone()[0])
    print(f"  seçim penceresi {A.get('kaldirac.secim_gun')} gün: seçili trader {len(ss.get('secilen') or [])} · güçlü {len(ss.get('guclu') or [])} · bant {len(ss.get('bant') or [])} · coin {len(ss.get('coinler') or [])} · {sa(ss.get('ts') or 0)}")
except Exception:  # noqa: BLE001
    pass
print("  açılan işlem sayısı (gerçek), gün gün: " + " · ".join(
    f"{r[0][5:]} S{r[1]}/K{r[2]}" for r in c.execute("SELECT date(acilis_ts,'unixepoch','+3 hours') g, SUM(taraf='spot'), SUM(taraf='kaldirac') FROM pozisyon"
                                                    " WHERE defter='ana' AND gercek=1 AND durum!='iptal' AND acilis_ts>? GROUP BY 1 ORDER BY 1", (g7,))))

# ============================================================ C. KAPANANLAR
print(f"\n=== C. KAPANAN GERÇEK İŞLEMLER (son {SAAT:g} sa): ne yaptı, ne yapabilirdi ===")
for taraf, kollar in (("kaldirac", ("ana", "canli", "ayna_saf", "sure_yok")), ("spot", ("kopya", "ana", "stop30", "tp_erken", "sure_yok", "ana2x"))):
    # 10 Ara: trend bacakları trader_id=0 ile açılır; önce 'elle' sanılıp burada hiç görünmüyordu (AAVE yedek stopu kaçtı).
    P = [dict(r) for r in c.execute("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=1 AND durum='kapali'"
                                    " AND (trader_id!=0 OR durum_json LIKE '%\"trend\": 1%') AND kapanis_ts>? ORDER BY kapanis_ts",
                                    (taraf, t0))]
    print(f"  -- {taraf}: {len(P)} kapanış · net {sum(p['pnl'] or 0 for p in P):+.4f} {'$' if taraf == 'kaldirac' else 'SOL'}")
    top = {k: [] for k in kollar}
    ger, zrv = [], []
    for p in P:
        dj = json.loads(p["durum_json"] or "{}")
        lev = max(1.0, float(p["kaldirac"] or 1)) if taraf == "kaldirac" else 1.0
        g = (p["sonuc_pct"] or 0) / lev
        z = float(dj.get("z") or 0) / lev if taraf == "kaldirac" else (float(p["zirve"] or 0) - 1 if (p["zirve"] or 0) > 0 else None)
        G = golge(p["sinyal_id"], taraf)
        ger.append(g)
        if z is not None:
            zrv.append(z)
        for k in kollar:
            if k in G:
                top[k].append((g, G[k]))
        eniyi = max(G.items(), key=lambda x: x[1]) if G else None
        print(f"     #{p['id']} {(p['sembol'] or p['varlik'])[:9]:<9} {p['yon'] or '':<5} {sa(p['acilis_ts'])[6:]}→{sa(p['kapanis_ts'])[6:]} {(p['cikis_neden'] or '')[:14]:<14}"
              f" gerçekleşen {yz(g)} · zirve {yz(z)} · " + " · ".join(f"{k} {yz(G.get(k))}" for k in kollar[:4])
              + (f" · en iyi kol {eniyi[0]} {yz(eniyi[1])}" if eniyi else " · gölgesi yok"))
    if ger:
        print(f"     ÖZET fiyat getirisi: gerçekleşen ort {yz(st.fmean(ger))} · görülen zirve ort {yz(st.fmean(zrv)) if zrv else '—'}"
              + (f" · zirvenin yakalanan payı %{sum(ger) / sum(zrv) * 100:.0f}" if zrv and sum(zrv) > 0 else ""))
        for k in kollar:
            if len(top[k]) >= 2:
                print(f"       aynı işlemlerde '{k}' kolu: ort {yz(st.fmean(x[1] for x in top[k]))} (bizimki {yz(st.fmean(x[0] for x in top[k]))}, n {len(top[k])})")

# ============================================================ D. AÇIKLAR
print("\n=== D. AÇIK GERÇEK İŞLEMLER: durum ve kurallara uzaklık ===")
D_ = api("durum")
K = KR.kaldirac_kural(A)
for p in (dict(r) for r in c.execute("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND durum='acik' ORDER BY acilis_ts")):
    dj = json.loads(p["durum_json"] or "{}")
    mid = float(p["son_fiyat"] or 0)
    m0 = p["maliyet"] or 1
    if dj.get("trend"):
        # 8 Ara: trend bacağında kopya çıkış kuralları (stop / süreli kâr / zirve) YOK; çıkış yalnız yön dönünce ya da borsadaki yedek
        # stopla. Önce bu satırlar kopya kurallarına uzaklık yazıyordu (yanıltıcı).
        yon_i = 1 if p["yon"] == "long" else -1
        fg = (mid / p["giris_fiyat"] - 1) * yon_i if p["giris_fiyat"] and mid else 0.0
        bs = float(dj.get("bs_px") or 0)
        bs_uz = (bs / mid - 1) * yon_i * -1 if bs and mid else None          # fiyatın yedek stopa lehimize/aleyhimize uzaklığı
        try:
            th = json.loads(c.execute("SELECT v FROM meta WHERE k='trend_hedef'").fetchone()[0] or "{}")
            th = json.loads(th) if isinstance(th, str) else th
        except Exception:  # noqa: BLE001
            th = {}
        hy, ok_ = (th.get("yon") or {}).get(p["varlik"]), (th.get("oku") or {}).get(p["varlik"])
        oy = f"{sum(1 for o in ok_ if o > 0)}L–{sum(1 for o in ok_ if o < 0)}S" if ok_ else "okuma yok"
        print(f"  K #{p['id']} {p['varlik']:<8}{p['yon']:<6} yaş {(now - p['acilis_ts']) / 3600:5.1f} sa · TREND · fiyat getirisi {yz(fg)}"
              f" · zirve {yz(float(dj.get('z') or 0) / max(1.0, float(p['kaldirac'] or 1)))} · hedef {hy or '—'} ({oy})"
              + (f" · yedek stopa {yz(bs_uz)} uzakta" if bs_uz is not None else " · YEDEK STOP YOK")
              + ("  !! hedefle uyuşmuyor" if hy and hy != p["yon"] else ""))
        continue
    r = (mid - p["giris_fiyat"]) * (p["kalan"] or 0) * (1 if p["yon"] == "long" else -1) / m0
    s = c.execute("SELECT ekstra FROM sinyal WHERE id=?", (p["sinyal_id"],)).fetchone() if p["sinyal_id"] else None
    tl = float(json.loads((s["ekstra"] if s else None) or "{}").get("kaldirac") or p["kaldirac"])
    sl = max(1.0, min(tl, float(A.get("kaldirac.maks_kaldirac") or 5)))
    Ks = KR.secim_stop(KR.kaldirac_trend(K, 48), p["kaldirac"], dj.get("maks_lev"), float(A.get("kaldirac.secim_stop_fiyat_pct") or 0))
    Kp = KR.kaldirac_stop_kirp(replace(KR.kaldirac_aktif(K, p["kaldirac"], sl), stop=min(KR.kaldirac_aktif(K, p["kaldirac"], sl).stop, Ks.stop)), p["kaldirac"], dj.get("maks_lev")) \
        if A.get("kaldirac.secim_aktif_cikis") else Ks
    if dj.get("cep") == "liste":       # 3 Ara: liste cebi — çıkışı trader verir; yalnız uzak fiyat stopu
        Kp = KR.secim_stop(KR.kaldirac_trend(K, float(A.get("kal_cep.liste_maks_saat") or 0) or float("inf")), p["kaldirac"], dj.get("maks_lev"),
                           float(A.get("kal_cep.liste_stop_fiyat_pct") or 0))
    yas = (now - p["acilis_ts"]) / 3600
    sk = KR._gecerli(Kp.sureli_kar, yas)
    ss_ = KR._gecerli(Kp.sureli_stop, yas)
    lev = max(1.0, float(p["kaldirac"] or 1))
    not_ = []
    if sk is not None:
        not_.append(f"süreli kâr eşiği {yz(sk / lev)}")
    if ss_ is not None:
        not_.append(f"süreli stop {yz(-ss_ / lev)}")
    if float(dj.get("z") or 0) >= Kp.zirve_kur:
        not_.append(f"zirve kuralı devrede (≤ {yz(float(dj['z']) * (1 - Kp.zirve_dusus) / lev)} olursa çıkar)")
    print(f"  K #{p['id']} {p['varlik']:<8}{p['yon']:<6} yaş {yas:5.1f} sa · fiyat getirisi {yz(r / lev)} · zirve {yz(float(dj.get('z') or 0) / lev)}"
          f" · stop {yz(-Kp.stop / lev)} · trader {tl:g}x{' · ' + dj['cep'] if dj.get('cep') else ''}" + (" · " + "; ".join(not_) if not_ else ""))
for p in (dict(r) for r in c.execute("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1 AND durum='acik' ORDER BY acilis_ts")):
    dj = json.loads(p["durum_json"] or "{}")
    cep_ = (dj.get("oz") or {}).get("cep")
    kos = cep_ in ("kosucu", "secim")                  # etiket için; çıkış kuralı yalnız koşucuda farklı (seçim = çekirdek kural)
    Ksp = KR.spot_kural_cep(KR.spot_kural(A), "kosucu" if cep_ == "kosucu" else None)
    yas = (now - p["acilis_ts"]) / 3600
    x = (p["son_fiyat"] or 0) / (p["giris_fiyat"] or 1) if p["giris_fiyat"] else 0
    print(f"  S #{p['id']} {(p['sembol'] or '')[:10]:<10} {('seçim' if cep_ == 'secim' else 'koşucu') if kos else 'çekirdek':<8} yaş {yas:5.1f} sa · şu an x{x:.2f} · zirve x{float(p['zirve'] or 0):.2f} · dip x{float(p['dip'] or 0):.2f}"
          f" · stop x{1 - Ksp.stop:.2f} · ana para x{Ksp.ana_x:g} · süre {Ksp.maks_saat:g} sa (kalan {max(0, Ksp.maks_saat - yas):.0f})")

# ============================================================ E. KAÇANLAR
print(f"\n=== E. KAÇANLAR (son {SAAT:g} sa): reddedilip gölgede iyi sonuç verenler ===")
for taraf, kol, esik, kosul in (("kaldirac", "ana", 0.03, "s.yon='open'"), ("spot", "kopya", 0.30, "s.yon='buy' AND s.usd>=100")):
    L, N = [], {}
    for r in c.execute(f"""SELECT s.id, s.ts, s.karar, s.karar_neden, s.sembol, s.varlik, s.usd, s.ekstra, p.id pid, p.kaldirac, p.durum_json FROM sinyal s
                           JOIN pozisyon p ON p.sinyal_id=s.id AND p.defter='lab' WHERE s.taraf=? AND s.ts>? AND s.karar IS NOT NULL AND {kosul}""", (taraf, t0)):
        if taraf == "kaldirac" and '"secili": 1' not in (r["durum_json"] or ""):
            continue
        l = c.execute("SELECT sonuc FROM lab_sonuc WHERE pozisyon_id=? AND kol=?", (r["pid"], kol)).fetchone()
        if not l:
            continue
        v = l["sonuc"] / (max(1.0, float(r["kaldirac"] or 1)) if taraf == "kaldirac" else 1.0)
        ad = r["karar_neden"] if r["karar"] == "atlandi" else "AÇILDI"
        N.setdefault(ad, []).append(v)
        if r["karar"] == "atlandi" and v >= esik:
            L.append((v, r))
    print(f"  -- {taraf} ('{kol}' kolu; eşik {esik * 100:.0f}%): nedene göre  " + " · ".join(f"{k} n{len(v)} ort {st.fmean(v) * 100:+.1f}%" for k, v in sorted(N.items(), key=lambda x: -len(x[1]))[:9]))
    gorulen = set()
    for v, r in sorted(L, key=lambda x: -x[0]):
        if r["varlik"] in gorulen:
            continue
        gorulen.add(r["varlik"])
        yon = json.loads(r["ekstra"] or "{}").get("yon", "") if taraf == "kaldirac" else ""
        print(f"     {sa(r['ts'])} {(r['sembol'] or r['varlik'])[:10]:<10} {yon:<5} gölge {yz(v)} · ret nedeni: {KR.neden_tr(r['karar_neden']) if hasattr(KR, 'neden_tr') else r['karar_neden']}"
              + (f" · alım {r['usd']:.0f} $" if taraf == "spot" else ""))
        if len(gorulen) >= 8:
            break
    if not L:
        print("     eşiği geçen kaçan yok")
