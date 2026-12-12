"""KÖR NOKTA DENETİMİ (6 Ara 2026; kullanıcı: "kontrol aracı hep aynı şeyleri kontrol ettiğinden başka detayları kaçırıyor mudur").

aksam_kontrol.py / tam_kontrol.py para mutabakatını, motoru ve sabit kırılımları denetler. 5 Ara'da elle bulunan ve o araçların
GÖSTERMEDİĞİ şeyler burada toplanır (salt okunur; ağ yalnız yerel sağlık ucu):
  1. Sessiz ölü parça : açık görünen ama hiç / uzun süredir işlem açmayan cep (5 Ara: onay cebi 4 günde 0 işlem); ayarda açık
                       ama motorda kapalı cep (7 Ara: kaçan, onaya bağlıydı); trend hedefi bayat / bacak eksik.
  2. Takılı durum      : bekleyen azaltma / kapatma / ekleme, uzun süredir 'aciliyor' ya da 'belirsiz' (5 Ara: STRK bek_az 0,69).
  3. Boy zamanlaması   : gerçek $ sonuç ↔ her işlem aynı boyla açılsaydı (5 Ara: −14 $ ↔ +7,5 $).
  4. Gölge ↔ gerçek    : aynı sinyalde karar verdiğimiz gölge kolu gerçeği tutuyor mu (5 Ara: 'ana' +%0,66 ↔ gerçek +%0,10).
  5. Stop aşımı        : stopla kapananlarda gerçekleşen fiyat, stop mesafesinin ne kadar ötesinde (5 Ara: LIT −%20, stop −%6).
  6. Açılış kuraklığı  : son gerçek açılıştan beri geçen süre, masanın olağan aralığına göre.
  7. Sinyal hunisi     : son 24 sa karar nedenlerinin payı, önceki 7 güne göre belirgin değişenler.
  8. Tek işlem / tek trader bağımlılığı: cep ve masa sonucunun ne kadarı tek işlemden.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 araclar\\kor_nokta.py"""
from __future__ import annotations

import json
import sqlite3
import statistics as st
import sys
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
DB = KOK / "veri" / "etre2.db"
GERCEK_BAS = time.mktime(time.strptime("2026-11-15 20:53", "%Y-%m-%d %H:%M"))
# 5 Ara 19:46: borsada duran yedek stop canlı; öncesindeki tasfiye (LIT #366115) bilinen nedenli, bayrak değil bilgi
YEDEK_STOP_BAS = time.mktime(time.strptime("2026-12-05 19:46", "%Y-%m-%d %H:%M"))
BAYRAK: list[str] = []


def P(s: str = ""):
    sys.stdout.buffer.write((s + "\n").encode("utf-8"))


def bayrak(s: str):
    BAYRAK.append(s)
    P("   !! " + s)


def z(ts) -> str:
    return time.strftime("%d.%m %H:%M", time.localtime(ts)) if ts else "-"


def dj(r) -> dict:
    try:
        return json.loads(r["durum_json"] or "{}")
    except (ValueError, TypeError):
        return {}


def fg(r) -> float:
    """Kaldıraçsız fiyat getirisi (%)."""
    g, s = r["giris_fiyat"] or 0, r["son_fiyat"] or 0
    return (s / g - 1) * 100 * (1 if r["yon"] == "long" else -1) if g else 0.0


def main():
    c = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    now = time.time()
    P(f"KÖR NOKTA DENETİMİ {time.strftime('%d.%m %H:%M')}")
    try:
        sag = json.loads(urllib.request.urlopen("http://127.0.0.1:8800/api/saglik", timeout=10).read().decode())
    except Exception as ex:  # noqa: BLE001
        sag = {}
        bayrak(f"sağlık ucu okunamadı ({type(ex).__name__})")

    # ---------------- 1. sessiz ölü parça
    # 7 Ara: onay kapatılınca kaçan cebi de (onay adayından beslendiği için) sessizce durdu; araç ayara bakıp "açık" demişti.
    # Artık üç katman: (a) ayarda açık cep motorun sağlık ucunda da açık mı, (b) cep başına son gerçek açılış ve kendi olağan
    # aralığına göre kuraklık, (c) kaldıraç trend modunda hedef dönemi güncel mi, açık bacaklar hedefle aynı mı.
    P("\n=== 1. SESSİZ ÖLÜ PARÇA (ayarda açık ama motorda kapalı / uzun süredir işlem açmayan cep) ===")
    sys.path.insert(0, str(KOK))
    from etre2.ayar import Ayar   # salt okunur (dosyaya yazmaz)
    A = Ayar()
    C, K, KC = A["cep"], A["kaldirac"], A["kal_cep"]
    spot_acik = []
    if C.get("aktif"):
        if C.get("cekirdek_aktif", True):
            spot_acik.append("cekirdek")
        spot_acik += [ad for ad in ("onay", "kacan", "likidite", "secim", "kosucu") if C.get(f"{ad}_aktif")]
    sc = sag.get("cep") or {}
    if sag and C.get("aktif") and not sc.get("aktif"):
        bayrak("spot cep katmanı ayarda açık, motor kapalı görüyor")
    for ad in spot_acik:
        if sag and ad in ("onay", "kacan", "likidite", "secim") and ad not in sc:
            bayrak(f"spot {ad} cebi ayarda açık ama motorun sağlık ucunda yok (başka bir anahtara bağlı olabilir)")
    poz: dict = {}
    for r in c.execute("SELECT acilis_ts, durum_json FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1 AND trader_id>0"
                       " AND acilis_ts>=? AND durum!='iptal' ORDER BY acilis_ts", (GERCEK_BAS - 60,)):
        ad = (dj(r).get("oz") or {}).get("cep") or "cekirdek"
        poz.setdefault(ad, []).append(r["acilis_ts"])
    for ad in spot_acik:
        ts = poz.get(ad) or []
        b = (sc.get(ad) or {}).get("butce") or {}
        net = f" · cep net {float(b['net']):+.4f}" if b.get("net") is not None else ""
        if not ts:
            P(f"   spot {ad:<9} açık · gerçek işlem yok{net}")
            continue
        ar = sorted(y - x for x, y in zip(ts, ts[1:]))
        p95 = ar[min(len(ar) - 1, int(len(ar) * 0.95))] / 3600 if len(ar) >= 5 else None
        sa = (now - ts[-1]) / 3600
        P(f"   spot {ad:<9} açık · işlem {len(ts)} (7 gün {sum(1 for x in ts if x > now - 7 * 86400)}) · son {z(ts[-1])} ({sa:.1f} sa önce)"
          + (f" · olağan en uzun ara {p95:.1f} sa" if p95 else "") + net)
        if p95 and sa > max(2 * p95, 12):
            bayrak(f"spot {ad} cebi {sa:.0f} saattir işlem açmadı (olağan en uzun ara {p95:.1f} sa) -> girişi kesen bir şey var mı bak")
    for ad in sorted(set(poz) - set(spot_acik)):
        if poz[ad][-1] > now - 86400 and ad != "cekirdek":
            P(f"   spot {ad:<9} kapalı ama son 24 sa'te açılışı var ({z(poz[ad][-1])})")
    if K.get("trend_ana"):
        try:
            h = json.loads(c.execute("SELECT v FROM meta WHERE k='trend_hedef'").fetchone()[0] or "{}")
            h = json.loads(h) if isinstance(h, str) else h     # meta değeri JSON metni olarak da saklanıyor
        except Exception:  # noqa: BLE001
            h = {}
        ar_sa = int(K.get("trend_aralik_saat") or 24)
        g = time.gmtime(now)
        bek = time.strftime("%Y-%m-%d", g) + (f"-{g.tm_hour // ar_sa}" if 0 < ar_sa < 24 else "")
        dk = ((g.tm_hour % ar_sa if 0 < ar_sa < 24 else g.tm_hour) * 60 + g.tm_min)
        yon = h.get("yon") or {}
        P(f"   kaldıraç trend · hedef dönemi {h.get('gun')} (beklenen {bek}) · hedef {len(yon)} coin / ayar {len(K.get('trend_coinler') or [])}")
        if h.get("gun") != bek and dk > 20:
            bayrak(f"kaldıraç trend hedefi bayat: {h.get('gun')} (beklenen {bek}, dönem {dk} dk önce başladı)")
        eks = sorted(set(K.get("trend_coinler") or []) - set(yon))
        if eks:
            bayrak(f"kaldıraç trend: hedefte yönü olmayan coin {', '.join(eks)} (mum / fiyat okunamıyor olabilir)")
        tp, kopya = {}, []
        for r in c.execute("SELECT varlik, yon, trader_id, durum_json, acilis_ts FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                           " AND durum='acik'"):
            (tp.__setitem__(r["varlik"], r["yon"]) if dj(r).get("trend") else kopya.append(r))
        eksik = [f"{k} {v}" for k, v in yon.items() if v in ("long", "short") and tp.get(k) != v]
        fazla = [k for k in tp if yon.get(k) not in ("long", "short")]       # 7 Ara: belirsiz coinde açık bacak da fazla
        P(f"   kaldıraç trend · belirsiz {sum(1 for v in yon.values() if v == 'belirsiz')} · açık bacak {len(tp)} · hedefle uyuşmayan {len(eksik)} · hedef dışı {len(fazla)} · trend dışı açık {len(kopya)}")
        if eksik and dk > 20:
            bayrak(f"kaldıraç trend: hedefteki bacak açık değil / ters yönde: {', '.join(eksik[:8])} (teminat, en küçük emir, coin kilidi?)")
        if fazla:
            bayrak(f"kaldıraç trend: hedef dışı açık trend bacağı {', '.join(fazla)}")
        if kopya and K.get("trend_kopya_kapat"):
            bayrak(f"kaldıraç: trend_kopya_kapat açık ama {len(kopya)} kopya pozisyonu açık")
    else:
        for ad, ac in (("bant", KC.get("aktif") and KC.get("bant_aktif")), ("liste", KC.get("liste_aktif"))):
            if not ac:
                continue
            n = c.execute("SELECT COUNT(*), MAX(acilis_ts) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                          " AND json_extract(durum_json,'$.cep')=?", (ad,)).fetchone()
            P(f"   kaldıraç {ad:<6} açık · işlem {n[0]} · son {z(n[1])}")
            if not n[0]:
                bayrak(f"kaldıraç {ad} cebi açık ama hiç işlem açmamış")
    son = c.execute("SELECT taraf, MAX(acilis_ts) t FROM pozisyon WHERE defter='ana' AND gercek=1 AND trader_id>0 GROUP BY 1").fetchall()

    # ---------------- 2. takılı durum
    P("\n=== 2. TAKILI DURUM (bekleyen azaltma / kapatma / ekleme, uçuşta kalan emir) ===")
    n_tak = 0
    for r in c.execute("SELECT * FROM pozisyon WHERE defter='ana' AND gercek=1 AND durum IN ('acik','aciliyor','belirsiz')"):
        d = dj(r)
        yas = (now - (r["acilis_ts"] or now)) / 60
        if r["durum"] in ("aciliyor", "belirsiz") and yas > 10:
            n_tak += 1
            bayrak(f"#{r['id']} {r['sembol'] or r['varlik']} {yas:.0f} dk'dır '{r['durum']}'")
        for k, ad in (("kapat_bekle", "kapatma bekliyor"), ("azalt_bekle", "azaltma sonucu belirsiz"), ("ekle_bekle", "ekleme sonucu belirsiz")):
            if d.get(k):
                n_tak += 1
                bayrak(f"#{r['id']} {r['sembol'] or r['varlik']}: {ad} ({d.get(k)}; deneme {d.get('kb_n')})")
        bek = float(d.get("bek_az") or 0)
        if bek >= 0.3:
            n_tak += 1
            deger = (r["kalan"] or 0) * (r["son_fiyat"] or 0)
            bayrak(f"#{r['id']} {r['sembol'] or r['varlik']}: trader %{bek * 100:.0f} azalttı, biz azaltamadık "
                   f"(parça {deger * bek:.1f} $, borsanın en küçük emri 10 $) -> pozisyon trader'ınkinden büyük")
        if r["taraf"] == "kaldirac" and r["durum"] == "acik" and not d.get("bs_oid") and yas > 5:
            n_tak += 1
            bayrak(f"#{r['id']} {r['varlik']}: borsada yedek stopu yok ({yas:.0f} dk; ret izi {z(d.get('bs_red_ts'))})")
    if not n_tak:
        P("   takılı durum yok")

    # ---------------- 3. boy zamanlaması
    P("\n=== 3. BOY ZAMANLAMASI (gerçek sonuç ↔ her işlem aynı boyla açılsaydı) ===")
    for taraf, birim in (("kaldirac", "$"), ("spot", "SOL")):
        R = c.execute("SELECT pnl, maliyet, kaldirac, kapanis_ts FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=1 AND durum='kapali'"
                      " AND trader_id>0 AND acilis_ts>=? AND pnl IS NOT NULL AND maliyet>0", (taraf, GERCEK_BAS - 60)).fetchall()
        if len(R) < 20:
            continue
        boy = [r["maliyet"] * (r["kaldirac"] or 1 if taraf == "kaldirac" else 1) for r in R]
        get = [r["pnl"] / b for r, b in zip(R, boy)]
        gercek, esit = sum(r["pnl"] for r in R), sum(get) * st.fmean(boy)
        son7 = [b for r, b in zip(R, boy) if r["kapanis_ts"] > now - 7 * 86400]
        P(f"   {taraf}: n{len(R)} · gerçek {gercek:+.3f} {birim} · eşit boyla {esit:+.3f} {birim} · fark {gercek - esit:+.3f} · "
          f"ort boy {st.fmean(boy):.3f}, son 7 gün {st.fmean(son7) if son7 else 0:.3f}")
        if abs(gercek - esit) > 0.5 * max(abs(gercek), abs(esit), 1e-9) and abs(gercek - esit) > (5 if taraf == "kaldirac" else 0.05):
            bayrak(f"{taraf}: sonucun büyük kısmı boy zamanlamasından ({gercek - esit:+.2f} {birim}); işlem başı getiriyi ayrı oku")

    # ---------------- 4. gölge ↔ gerçek
    # 6 Ara: yalnız 2 Ara 13:12 SONRASI açılanlar — öncesinde kopyalanan sinyalin gölgesi yanlış kaldıraçla (2x) açılıyordu, stopu
    # gevşekti ve farkı şişiriyordu (ilk koşu: 7 günde +0,57 puan; temiz kümede +0,31 ve bunun 25 puanının 22'si TEK işlem).
    ikiz_ts = time.mktime((2026, 12, 2, 13, 12, 0, 0, 0, -1))
    P("\n=== 4. GÖLGE ↔ GERÇEK (aynı sinyal, 2 Ara 13:12 sonrası açılan, son 14 gün; kaldıraçsız fiyat getirisi) ===")
    R = c.execute("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND durum='kapali' AND trader_id>0"
                  " AND kapanis_ts>? AND acilis_ts>=? AND sinyal_id IS NOT NULL", (now - 14 * 86400, ikiz_ts)).fetchall()
    ik: dict = {}
    if R:
        idl = ",".join(str(int(r["sinyal_id"])) for r in R)
        for x in c.execute(f"SELECT p.sinyal_id sid, l.kol, l.sonuc, p.kaldirac lev FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id"
                           f" WHERE l.taraf='kaldirac' AND p.defter='lab' AND p.sinyal_id IN ({idl})"):
            ik.setdefault(x["sid"], {})[x["kol"]] = x["sonuc"] / max(1.0, x["lev"] or 1) * 100
    for kol in ("ana", "canli", "ayna_saf"):
        E = [(fg(r), ik[r["sinyal_id"]][kol]) for r in R if kol in (ik.get(r["sinyal_id"]) or {})]
        if len(E) < 15:
            continue
        b, g = st.fmean(e[0] for e in E), st.fmean(e[1] for e in E)
        # 6 Ara (bağımsız denetim): ilk sürüm yalnız EN BÜYÜK farkı (gölgenin en iyimser olduğu işlemi) atıp bayrağı ona bağlıyordu —
        # tek yönlü kırpma, gölgenin lehine. Artık ham fark ± standart hata başta; uçlar İKİ yandan birer tane atılarak ayrıca gösterilir.
        fk = sorted(e[1] - e[0] for e in E)
        ham = st.fmean(fk)
        se = st.pstdev(fk) / len(fk) ** 0.5
        kirp = st.fmean(fk[1:-1]) if len(fk) > 4 else ham
        P(f"   kaldıraç '{kol:<8}' n{len(E):<4} gölge {g:+.2f}% ↔ gerçek {b:+.2f}% · fark {ham:+.2f} ± {se:.2f} puan · iki uç hariç {kirp:+.2f} "
          f"(uçlar {fk[0]:+.1f} / {fk[-1]:+.1f})")
        if kol == "ana" and ham - 2 * se > 0:
            bayrak(f"karar kolu 'ana' gerçeği {ham:.2f} ± {se:.2f} puan iyimser gösteriyor (n{len(E)}): gölge rakamıyla karar verme")
        elif kol == "ana" and abs(ham) > 0.2:
            P(f"      (fark sıfırdan ayırt edilemiyor: ±2 standart hata {2 * se:.2f}; 'doğru ikiz' de 'iyimser' de denemez)")

    # ---------------- 5. stop aşımı
    P("\n=== 5. STOP AŞIMI (stopla kapananlarda gerçekleşen fiyat, son 7 gün) ===")
    # 9 Ara: trend bacakları (trader_id 0) da — önce yalnız kopya sayılıyordu, trend döneminin borsa stopları görünmüyordu
    R = c.execute("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND durum='kapali' AND cikis_neden!='elle'"
                  " AND kapanis_ts>?", (now - 7 * 86400,)).fetchall()
    S = [r for r in R if r["cikis_neden"] in ("stop", "borsa_stop", "likidasyon")]
    if S:
        v = sorted(fg(r) for r in S)
        P(f"   n{len(S)} · ort {st.fmean(v):+.1f}% · medyan {v[len(v) // 2]:+.1f}% · en kötü {v[0]:+.1f}% · borsa yedek stopuyla kapanan "
          f"{sum(1 for r in S if r['cikis_neden'] == 'borsa_stop')}")
        bs = [r for r in S if r["cikis_neden"] == "borsa_stop" and r["giris_fiyat"] and r["likidasyon"]]
        if bs:
            # 9 Ara: yedek stop tetiği likidasyon mesafesinin %80'i; dolum tetikten ne kadar kötü (kayma, + = kötü)
            ka = [abs(fg(r)) - 0.8 * abs(r["likidasyon"] / r["giris_fiyat"] - 1) * 100 for r in bs]
            net = sum(float(r["gelen"] or 0) - float(r["maliyet"] or 0) - float(r["ucret"] or 0) - float(r["funding"] or 0) for r in bs)
            P(f"   borsa yedek stopu n{len(bs)} · tetiğe göre dolum kayması ort {st.fmean(ka):+.2f} puan · en kötü {max(ka):+.2f} puan "
              f"(+ = tetikten kötü) · toplam {net:+.2f} $")
            if max(ka) > 2:
                bayrak(f"borsa yedek stopu tetikten {max(ka):.1f} puan kötü doldu")
        for r in S:
            lik = r["likidasyon"] or 0
            if r["giris_fiyat"] and lik and abs(fg(r)) >= 0.95 * abs(lik / r["giris_fiyat"] - 1) * 100:
                s = f"#{r['id']} {r['varlik']} {z(r['kapanis_ts'])}: 'stop' yazıyor ama fiyat tasfiye düzeyinde ({fg(r):+.1f}%) -> borsa tasfiyesi"
                if (r["kapanis_ts"] or 0) < YEDEK_STOP_BAS:
                    P(f"   (bilinen, yedek stop öncesi) {s}")
                else:
                    bayrak(s + " — YEDEK STOP VARKEN")
    else:
        P("   stop yok")

    # ---------------- 6. açılış kuraklığı
    P("\n=== 6. AÇILIŞ KURAKLIĞI (son gerçek açılıştan beri) ===")
    for r in son:
        if r["taraf"] == "kaldirac" and K.get("trend_ana"):
            P("   kaldirac: trend modunda kopya girişi yok; trend bacakları 1. bölümde denetlendi")
            continue
        ts = [x[0] for x in c.execute("SELECT acilis_ts FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=1 AND trader_id>0 AND acilis_ts>?"
                                      " ORDER BY acilis_ts", (r["taraf"], now - 7 * 86400))]
        ar = sorted(b - a for a, b in zip(ts, ts[1:]))
        p95 = ar[int(len(ar) * 0.95)] / 3600 if len(ar) >= 20 else None
        sa = (now - (r["t"] or now)) / 3600
        P(f"   {r['taraf']}: son açılış {z(r['t'])} ({sa:.1f} sa önce) · son 7 gün açılış {len(ts)} · olağan en uzun ara (95. yüzdelik) "
          f"{p95:.1f} sa" if p95 else f"   {r['taraf']}: son açılış {z(r['t'])} ({sa:.1f} sa önce) · son 7 gün açılış {len(ts)}")
        if p95 and sa > 2 * p95:
            bayrak(f"{r['taraf']}: {sa:.0f} saattir açılış yok (olağan en uzun ara {p95:.1f} sa)")

    # ---------------- 7. sinyal hunisi
    P("\n=== 7. SİNYAL HUNİSİ (karar nedeni payı: son 24 sa ↔ önceki 7 gün; belirgin değişenler) ===")
    for taraf, yonler in (("kaldirac", "('open','flip')"), ("spot", "('buy')")):
        a = {r[0]: r[1] for r in c.execute(f"SELECT COALESCE(karar_neden, karar), COUNT(*) FROM sinyal WHERE taraf=? AND yon IN {yonler}"
                                           " AND ts>? AND karar IS NOT NULL GROUP BY 1", (taraf, now - 86400))}
        b = {r[0]: r[1] for r in c.execute(f"SELECT COALESCE(karar_neden, karar), COUNT(*) FROM sinyal WHERE taraf=? AND yon IN {yonler}"
                                           " AND ts>? AND ts<=? AND karar IS NOT NULL GROUP BY 1", (taraf, now - 8 * 86400, now - 86400))}
        ta, tb = sum(a.values()) or 1, sum(b.values()) or 1
        deg = []
        for k in set(a) | set(b):
            pa, pb = a.get(k, 0) / ta, b.get(k, 0) / tb
            if max(a.get(k, 0), b.get(k, 0) / 7) >= 5 and (pa > 2 * pb + 0.02 or pb > 2 * pa + 0.02):
                deg.append((abs(pa - pb), f"{str(k)[:34]} %{pb * 100:.1f} -> %{pa * 100:.1f} (n{a.get(k, 0)})"))
        P(f"   {taraf}: karar verilen {ta} (önceki 7 gün günde {tb / 7:.0f}) · " + (" · ".join(x[1] for x in sorted(deg, reverse=True)[:5]) or "belirgin değişim yok"))

    # ---------------- 8. bağımlılık
    P("\n=== 8. TEK İŞLEM / TEK TRADER BAĞIMLILIĞI (gerçek dönem) ===")
    for taraf, birim in (("spot", "SOL"), ("kaldirac", "$")):
        R2 = c.execute("SELECT pnl, trader_id, sembol, varlik FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=1 AND durum='kapali'"
                       " AND trader_id>0 AND acilis_ts>=? AND pnl IS NOT NULL", (taraf, GERCEK_BAS - 60)).fetchall()
        if not R2:
            continue
        top = sum(r["pnl"] for r in R2)
        en = max(R2, key=lambda r: r["pnl"])
        kot = min(R2, key=lambda r: r["pnl"])
        tr: dict = {}
        for r in R2:
            tr[r["trader_id"]] = tr.get(r["trader_id"], 0.0) + r["pnl"]
        P(f"   {taraf}: n{len(R2)} net {top:+.3f} {birim} · en iyi işlem {en['pnl']:+.3f} ({en['sembol'] or en['varlik']}) · en kötü {kot['pnl']:+.3f} "
          f"({kot['sembol'] or kot['varlik']}) · en iyi trader {max(tr.values()):+.3f} · en kötü trader {min(tr.values()):+.3f} · kârda trader {sum(1 for v in tr.values() if v > 0)}/{len(tr)}")
        if top > 0 and en["pnl"] > 0.6 * top:
            bayrak(f"{taraf}: net {top:+.3f} {birim} tek işleme bağlı — en iyi işlem ({en['sembol'] or en['varlik']} {en['pnl']:+.3f}) "
                   f"çıkınca {top - en['pnl']:+.3f} {birim}")

    # ---------------- 9. açık risk (6 Ara, iki dış denetim: araçlar açık zararı, toplam maruziyeti, liste dahil net yönü ve yedek
    # stopun DOĞRU yerde / boyda olup olmadığını göstermiyordu)
    P("\n=== 9. AÇIK RİSK (kaldıraç): maruziyet, net yön, açık zarar, yedek stopun yeri ===")
    A = c.execute("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND durum='acik'").fetchall()
    if A:
        kasa = float((((sag.get("risk") or {}).get("kaldirac") or {}).get("kasa")) or 0) or None
        if not kasa:
            ks = c.execute("SELECT deger_usd FROM kasa_seri WHERE taraf='kaldirac' AND mod='gercek' ORDER BY ts DESC LIMIT 1").fetchone()
            kasa = float(ks[0]) if ks else None
        notional = sum((r["kalan"] or 0) * (r["son_fiyat"] or r["giris_fiyat"] or 0) for r in A)
        teminat = sum((r["maliyet"] or 0) * (r["kalan"] or 0) / (r["miktar"] or 1) for r in A)
        upnl = sum(((r["son_fiyat"] or 0) - (r["giris_fiyat"] or 0)) * (r["kalan"] or 0) * (1 if r["yon"] == "long" else -1) for r in A if r["son_fiyat"])
        sec = [r for r in A if dj(r).get("secim")]
        net_s = sum(1 if r["yon"] == "long" else -1 for r in sec)
        net_h = sum(1 if r["yon"] == "long" else -1 for r in A if (r["trader_id"] or 0) > 0)
        nl = sum((r["kalan"] or 0) * (r["son_fiyat"] or 0) * (1 if r["yon"] == "long" else -1) for r in A)
        P(f"   açık {len(A)} · pozisyon değeri {notional:.0f} $" + (f" (kasanın {notional / kasa:.2f} katı)" if kasa else "")
          + f" · teminat {teminat:.0f} $ · açık kâr / zarar {upnl:+.2f} $ · net yön: seçim {net_s:+d}, liste dahil {net_h:+d} · net dolar yönü {nl:+.0f} $")
        net_lim = int((((sag.get("kal_cep") or {}).get("cekirdek") or {}).get("net_siniri")) or 0)
        if net_lim and abs(net_h) > net_lim:
            bayrak(f"kaldıraç net yön liste dahil {net_h:+d} (sınır {net_lim} yalnız seçim + bant pozisyonlarını sayıyor; seçim {net_s:+d})")
        if kasa and upnl < -0.05 * kasa:
            bayrak(f"kaldıraç açık zarar {upnl:+.2f} $ (kasanın %{-100 * upnl / kasa:.1f}'i)")
        # tek pozisyonun stopunda ve hepsinin stopunda kaybedilecek tutar (yedek stop fiyatından)
        kayip = 0.0
        for r in A:
            d = dj(r)
            g, lik, bs, kal = r["giris_fiyat"] or 0, r["likidasyon"] or 0, d.get("bs_px"), r["kalan"] or 0
            long = r["yon"] == "long"
            if not bs:
                continue                                   # stopsuz pozisyon bölüm 2'de bayraklanır
            bs = float(bs)
            dogru_yon = (bs < g) if long else (bs > g)
            lik_once = (bs > lik) if long else (bs < lik) if lik else True
            if not dogru_yon or (lik and not lik_once):
                bayrak(f"#{r['id']} {r['varlik']}: yedek stop YANLIŞ yerde (giriş {g}, stop {bs}, tasfiye {lik})")
            if float(d.get("bs_boy") or 0) < kal * 0.999:
                bayrak(f"#{r['id']} {r['varlik']}: yedek stop boyu {d.get('bs_boy')} < pozisyon {kal} (bir dakikada yenilenmeli)")
            kayip += abs(bs - g) * kal
        P(f"   bütün yedek stoplar aynı anda çalışırsa kayıp ≈ {kayip:.2f} $" + (f" (kasanın %{100 * kayip / kasa:.1f}'i)" if kasa else ""))
    else:
        P("   açık pozisyon yok")

    P("\n=== BAYRAKLAR ===")
    for s in BAYRAK:
        P("  - " + s)
    if not BAYRAK:
        P("  yok")
    c.close()


if __name__ == "__main__":
    main()
