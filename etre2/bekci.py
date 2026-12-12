"""9 Kas: BEKÇİLER — sistemin kendini denetlemesi (para açmaz, kural değiştirmez; yalnız ölçer ve haber verir).

1. Kural bekçisi (her gece 04:00): yürürlükteki spot giriş kuralı son `gun` günün lab gölgelerinde iki zaman yarısında ve gerçek
   Jupiter teklif kolunda ('kopya') hâlâ artıda mı. 9 Kas dersi: "taze" süzgeci + 1000–3000$ bandı günlerce zarar ettirdi, fark
   edilmedi. Bozulunca Telegram'a uyarı (günde en çok bir), düzelince bir kez haber.
2. Giriş kaybı: aynı gölgede lab (orta fiyat) ile kopya (kendi tutarımızla teklif) farkı — kaynağa ve gecikmeye göre. Kârın
   yarıdan fazlası girişte gidiyor (11 g: lab +%4,4 / kopya +%1,8); hangi yolda gittiğini gösterir.
3. Çoklu balina: kural alımından önceki 30 dk'da AYNI tokene başka bir izlenen trader da ≥ eşik almış mı (spot uzlaşısı).
4. Dip girişi: lab 'dip3' kolu (trader alımından sonra 5 dk içinde %3 geri çekilmede gir) sonucu ve giriş oranı.
5. Kaldıraç seçimli kopya karnesi piyasadan arındırılmış: coin yönlü getirisi − aynı penceredeki BTC yönlü getirisi.
   (Kârın tamamı düşen piyasada short'lardan; piyasa dönünce ham sonuç yanıltır.)
6. Değişiklik bekçisi: commit edilmemiş kod ve settings.json farkları (8 Kas: belgesiz değişiklikler + veri silme 1 gün fark edilmedi).
7. Sinyal arşivi: 14 günden eski, hiçbir pozisyonun bağlı olmadığı, küçük/kaldıraç sinyalleri arsiv.db'ye TAŞINIR (silinmez).
"""
from __future__ import annotations

import bisect
import hashlib
import html
import json
import logging
import random
import shutil
import sqlite3
import statistics as st
import subprocess
import time
from pathlib import Path

log = logging.getLogger("bekci")
KOK = Path(__file__).resolve().parent.parent
GECIKME_KOVA = ((0, 3), (3, 8), (8, 15), (15, 9e9))


def _ro(yol: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def _kirp(y: float) -> float:
    return max(-1.0, min(3.0, y))


def _ozet(rows: list[dict], orta: float) -> dict | None:
    y = [r["y"] for r in rows]
    if not y:
        return None
    a = [r["y"] for r in rows if r["acilis_ts"] < orta]
    b = [r["y"] for r in rows if r["acilis_ts"] >= orta]
    return {"n": len(y), "ort": st.fmean(y), "med": st.median(y), "w": sum(v > 0 for v in y) / len(y),
            "y1": st.fmean(a) if a else None, "n1": len(a), "y2": st.fmean(b) if b else None, "n2": len(b)}


def kural_fn(sp: dict):
    """Yürürlükteki spot havuz kuralı (masa._giris ile aynı tutar/likidite koşulları; taze süzgeci ayrı)."""
    mu, ml = float(sp.get("kopya_min_usd") or 3000), float(sp.get("kopya_min_lik") or 30000)
    bantlar = [tuple(map(float, b)) for b in (sp.get("ek_bantlar") or []) if len(b) == 3]

    def f(usd: float, lik: float) -> bool:
        return (usd >= mu and lik >= ml) or any(a <= usd < b and lik >= lk for a, b, lk in bantlar)
    return f


def suzgec_fn(sp: dict):
    """10 Kas: masa._giris süzgeçlerinin aynısı, gölgenin sinyal anı özellikleri (durum_json.oz) üstünde.
    Döner: True = geçer, False = elenir, None = gölgede özellik kaydı yok (10 Kas öncesi, geri doldurulmamış).
    Süzgeçler ayarda kapalıysa da aday değerlerle (puan 45, trend 0) ölçülür: karne süzgecin işe yarayıp yaramadığını gösterir."""
    mp = float(sp.get("kopya_min_puan") or 0) or 45.0
    tm = float(sp.get("trend_min_pct") or 0) / 100
    tx = float(sp.get("trend_maks_pct") or 0) / 100              # 27 Kas: fırlamış token üst sınırı (0 = kapalı)
    # 20 Kas (kullanıcı: bekçi yürürlükteki kuralın aynısını ölçsün): 19 Kas süzgeçleri de — likidite üst sınırı (kopya_maks_lik)
    # ve genç havuz (kopya_min_yas_sa; yaş bilinmiyorsa geçer). 24 sa kalabalık süzgeci sinyal tablosu ister: kural_karnesi'nde.
    maks_lik = float(sp.get("kopya_maks_lik") or 0)
    min_yas = float(sp.get("kopya_min_yas_sa") or 0)

    def f(dj: dict) -> bool | None:
        oz = dj.get("oz")
        if oz is None:
            return None
        if oz.get("puan") is not None and float(oz["puan"]) < mp:
            return False
        if oz.get("m") is not None and float(oz["m"]) <= tm:
            return False
        if tx > 0 and oz.get("m") is not None and float(oz["m"]) >= tx:
            return False
        if maks_lik > 0 and float(dj.get("lik") or 0) > maks_lik:
            return False
        if min_yas > 0 and oz.get("yas") is not None and float(oz["yas"]) < min_yas:
            return False
        return True
    return f


def kural_karnesi(yol: Path, sp: dict, gun: float = 10.0, simdi: float | None = None) -> dict:
    """Son `gun` günün lab gölgelerinde aktif kural: kol başına sonuç, iki yarı, giriş kaybı, çoklu balina, dip girişi."""
    now = simdi or time.time()
    bas = now - gun * 86400
    orta = (bas + now) / 2
    fn = kural_fn(sp)
    suz = suzgec_fn(sp)
    suz_acik = (float(sp.get("kopya_min_puan") or 0) > 0 or bool(sp.get("trend_suzgec"))
                or float(sp.get("trend_maks_pct") or 0) > 0)       # 27 Kas: fırlamış token sınırı da yürürlükteki süzgeç
    esik = float(sp.get("kopya_min_usd") or 3000)
    c = _ro(yol)
    try:
        R = [dict(r) for r in c.execute(
            """SELECT l.pozisyon_id pid, l.kol, l.sonuc, l.acilis_ts, l.cikis_ts, p.varlik, p.kayma_pct, p.gecikme_sn, p.durum_json,
                      s.usd, s.trader_id, s.ts sts, s.kaynak
               FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id
               WHERE l.taraf='spot' AND l.kol IN ('ana','kopya','dip3') AND l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL
                 AND l.acilis_ts>=? ORDER BY l.acilis_ts""", (bas - 86400,))]
        # 28 Kas: SAĞ SANSÜR — pencere açılışa göre ama lab_sonuc satırı ancak kol KAPANINCA yazılıyor: son günlerin gölgelerinden
        # yalnız erken kapananlar (stop, hızlı trader satışı) sayılıyor, uzun tutulan (ortalaması daha iyi) kollar yoktu. 14 günde
        # tutuş < 6 sa ≈ −%6,8 ↔ ≥ 6 sa ≈ −%1,7 -> "son yarı" ~0,5 puan kötü görünüyor, bekçinin "son yarı < −%3" alarmını yanlış
        # yöne itiyordu. Artık hâlâ AÇIK kollar anlık değerle (gerçekleşen + kalan × son fiyat − maliyet) sayılır; 'acik': 1.
        acik_say = {"ana": 0, "kopya": 0, "dip3": 0}
        try:
            from .sim import Dolum
            from .spot.lab import _fiyatsiz, _kx
            dolum = Dolum()
            yazili = {(r["pid"], r["kol"]) for r in R}
            for p in c.execute(
                    """SELECT p.id pid, p.acilis_ts, p.varlik, p.kayma_pct, p.gecikme_sn, p.durum_json, p.son_x,
                              s.usd, s.trader_id, s.ts sts, s.kaynak
                       FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id
                       WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='acik' AND p.acilis_ts>=?""", (bas - 86400,)).fetchall():
                p = dict(p)
                dj = json.loads(p["durum_json"] or "{}")
                # kapanınca ':gec' ile işaretlenecek gölgeler (ölçüm / bozuk) karneye de girmez
                if p["son_x"] is None or _fiyatsiz(dj) or any(dj.get(k) for k in (
                        "kontrol", "gec_akis", "ek", "bayat", "gt_bozuk", "kayip", "fiyat_bozuk")):
                    continue
                for k in ("ana", "kopya", "dip3"):
                    d = (dj.get("kollar") or {}).get(k)
                    if not d or d.get("b") or (p["pid"], k) in yazili:
                        continue
                    mal = dolum.lab_maliyet_kopya(dj.get("lik")) if k == "kopya" else dolum.lab_maliyet(dj.get("lik"))
                    deger = float(d.get("g") or 0) + float(d.get("k", 1.0)) * _kx(dj, k, float(p["son_x"])) - 1.0 - mal
                    R.append({**{a: p[a] for a in ("pid", "acilis_ts", "varlik", "kayma_pct", "gecikme_sn", "durum_json", "usd",
                                                   "trader_id", "sts", "kaynak")},
                              "kol": k, "sonuc": deger, "cikis_ts": now, "acik": 1})
                    acik_say[k] += 1
            R.sort(key=lambda r: r["acilis_ts"])
        except Exception:  # noqa: BLE001
            log.warning("bekçi: açık lab kolları karneye eklenemedi (yalnız kapananlar sayıldı)", exc_info=True)
        # trader'ın aynı tokene 24 sa içindeki tekrar alımı (masa yalnız ilk alımı alır)
        son: dict = {}
        tekrar: dict = {}
        for r in R:
            if r["kol"] != "ana":
                continue
            k = (r["trader_id"], r["varlik"])
            tekrar[r["pid"]] = r["acilis_ts"] - son.get(k, 0) < 86400
            son[k] = r["acilis_ts"]
        satir: dict[str, list] = {"ana": [], "kopya": [], "dip3": []}
        k24 = int(sp.get("kalabalik_24sa") or 0)
        kal_bel: dict = {}
        ana_s: dict[int, float] = {}
        gap = []
        for r in R:
            if r["acilis_ts"] < bas or r["kayma_pct"] is not None and r["kayma_pct"] > 0.03:
                continue
            dj = json.loads(r["durum_json"] or "{}")
            lik = dj.get("lik")
            r["y"] = _kirp(r["sonuc"])
            if r["kol"] == "ana":
                ana_s[r["pid"]] = r["y"]
            if lik is None or tekrar.get(r["pid"]):
                continue
            r["kural"] = fn(round(r["usd"] or 0, 2), float(lik))
            if r["kural"]:
                r["suz"] = suz(dj)
                if r["suz"] is True and k24 > 0:      # 20 Kas: 24 sa kalabalık süzgeci (masa ile aynı sayım)
                    if (r["varlik"], r["sts"]) not in kal_bel:
                        kal_bel[(r["varlik"], r["sts"])] = c.execute(
                            "SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND usd>=1000"
                            " AND kaynak!='zincir-pump' AND ts>=? AND ts<?", (r["varlik"], r["sts"] - 86400, r["sts"])).fetchone()[0]
                    if kal_bel[(r["varlik"], r["sts"])] >= k24:
                        r["suz"] = False
                satir[r["kol"]].append(r)
        for r in R:                                  # giriş kaybı: bütün eşli gölgeler (kural dışı da: icra farkı)
            if r["kol"] == "kopya" and r["pid"] in ana_s and r["acilis_ts"] >= bas:
                gap.append({"d": _kirp(r["sonuc"]) - ana_s[r["pid"]], "kaynak": r["kaynak"] or "?", "gec": r["gecikme_sn"] or 0})
        # çoklu balina: kural gölgesinden önceki 30 dk'da başka trader aynı tokene ≥ eşik aldı mı
        balina: dict[int, bool] = {}
        for r in satir["ana"]:
            balina[r["pid"]] = bool(c.execute(
                "SELECT 1 FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=? AND usd>=? AND ts>=? AND ts<? AND trader_id<>? LIMIT 1",
                (r["varlik"], esik, r["sts"] - 1800, r["sts"] - 1, r["trader_id"])).fetchone())
        dip_n = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf='spot' AND defter='lab' AND acilis_ts>=?"
                          " AND json_extract(durum_json,'$.dipn') IS NULL AND json_extract(durum_json,'$.dx') IS NOT NULL", (bas,)).fetchone()[0]
        dip_yok = c.execute("SELECT COUNT(*) FROM pozisyon WHERE taraf='spot' AND defter='lab' AND acilis_ts>=?"
                            " AND json_extract(durum_json,'$.dipn')='girmedi'", (bas,)).fetchone()[0]
    finally:
        c.close()
    kol = {k: _ozet(v, orta) for k, v in satir.items()}
    for b, ad in ((True, "balina2"), (False, "tek")):
        kol[f"ana_{ad}"] = _ozet([r for r in satir["ana"] if balina.get(r["pid"]) == b], orta)
        pids = {r["pid"] for r in satir["ana"] if balina.get(r["pid"]) == b}
        kol[f"kopya_{ad}"] = _ozet([r for r in satir["kopya"] if r["pid"] in pids], orta)
    kayip = {"n": len(gap), "ort": st.fmean(g["d"] for g in gap) if gap else None, "kaynak": {}, "gecikme": {}}
    for g in gap:
        kayip["kaynak"].setdefault(g["kaynak"], []).append(g["d"])
        for a, b in GECIKME_KOVA:
            if a <= g["gec"] < b:
                kayip["gecikme"].setdefault(f"{a}-{b if b < 1e9 else '+'} sn", []).append(g["d"])
    for k in ("kaynak", "gecikme"):
        kayip[k] = {a: {"n": len(v), "ort": st.fmean(v)} for a, v in kayip[k].items()}
    # kopya kolu yalnız teklif bant/fiyat etkisi süzgecinden geçince açılır: lab ile kopya arasındaki farkın ne kadarı fiyattan,
    # ne kadarı "teklif alınamayan / bant dışı kaçan" gölgelerden geliyor
    kp_pid = {r["pid"]: r["y"] for r in satir["kopya"]}
    esli = [r for r in satir["ana"] if r["pid"] in kp_pid]
    kol["ana_kopyali"] = _ozet(esli, orta)
    kol["ana_kopyasiz"] = _ozet([r for r in satir["ana"] if r["pid"] not in kp_pid], orta)
    kayip["kural_fiyat"] = st.fmean(kp_pid[r["pid"]] - r["y"] for r in esli) if esli else None
    # 10 Kas: giriş süzgeçleri (trader puanı + 12 sa trend) — geçen / elenen ayrı; özellik kaydı olmayan gölgeler dışarıda
    for ad, deger in (("gecen", True), ("elenen", False)):
        for kl in ("ana", "kopya"):
            kol[f"{kl}_{ad}"] = _ozet([r for r in satir[kl] if r.get("suz") is deger], orta)
    # 10 Kas: MASA GİBİ seri — masa bir tokende aynı anda tek işlem tutar; gölgelerin ~%40'ı aynı tokende açık bir gölgeyle
    # çakışır (5 token toplam sonucun %90'ı). Token başına, öncekinin kapanışından sonra açılan gölgeler: masanın görebileceği sonuç.
    def masa_gibi(rows):
        son_cikis: dict = {}
        out = []
        for r in sorted(rows, key=lambda r: r["acilis_ts"]):
            if r["acilis_ts"] >= son_cikis.get(r["varlik"], 0):
                out.append(r)
                son_cikis[r["varlik"]] = r["cikis_ts"] or r["acilis_ts"]
        return out
    kol["kopya_masa"] = _ozet(masa_gibi(satir["kopya"]), orta)
    kol["kopya_gecen_masa"] = _ozet(masa_gibi([r for r in satir["kopya"] if r.get("suz") is True]), orta)
    # ALARM gerçek teklif kolundan (girilebilen işlemler). Lab 'ana' kolu teklifle girilemeyen koşucuları da sayar (bant_ust: lab
    # +%11, girilebilenler −%1) -> kuralın sağlığını göstermez, bilgi olarak kalır. Süzgeç yürürlükteyse ve yeterli veri varsa
    # alarm süzgeçten GEÇEN gölgelere bakar. BOZUK = ortalama eksi ya da son yarı −%3'ün altında.
    a, k = kol["ana"], kol["kopya"]
    kg = kol["kopya_gecen"]
    # 20 Kas: süzgeç yürürlükteyse karar YALNIZ süzgeçten geçenlere bakar (önceden geçen < 15 ise süzgeçsiz kümeye dönüyordu ->
    # yürürlükteki kural değil eski kural yargılanıyordu); veri azsa 'az veri'.
    if suz_acik:
        k, a = kg, kol["ana_gecen"]
    sorun = []
    if k and k["n"] >= 15 and (k["ort"] < 0 or (k["y2"] is not None and k["n2"] >= 8 and k["y2"] < -0.03)):
        sorun.append(f"gerçek teklif kolu {_p(k['ort'])} (n{k['n']}), son yarı {_p(k['y2'])}")
    if (not k or k["n"] < 15) and a and a["n"] >= 20 and a["ort"] < 0:
        sorun.append(f"lab ort {_p(a['ort'])} (teklif kolu verisi az)")
    return {"ts": now, "gun": gun, "kol": kol, "kayip": kayip, "dip": {"girdi": dip_n, "girmedi": dip_yok},
            "acik_kol": acik_say,          # 28 Kas: anlık değerle sayılan açık kol sayısı (pencere geneli, kural süzgecinden önce)
            "suzgec": {"acik": suz_acik, "min_puan": float(sp.get("kopya_min_puan") or 0) or 45.0,
                       "trend_saat": float(sp.get("trend_saat") or 12), "trend_min_pct": float(sp.get("trend_min_pct") or 0),
                       "maks_lik": float(sp.get("kopya_maks_lik") or 0), "min_yas_sa": float(sp.get("kopya_min_yas_sa") or 0),
                       "kalabalik_24sa": int(sp.get("kalabalik_24sa") or 0)},
            "durum": "bozuk" if sorun else ("az_veri" if (not k or k["n"] < 15) and (not a or a["n"] < 20) else "saglam"),
            "sorun": sorun}


def _h(x) -> str:
    """21 Kas: Telegram HTML metninde ham '<' / '>' mesajı bozuyordu ("kapanış 36 < 60")."""
    return html.escape(str(x), quote=False)


def _p(v) -> str:
    return "—" if v is None else f"{v * 100:+.1f}%"


# ---------------------------------------------------------------- kaldıraç: piyasadan arındırılmış seçim karnesi
def _hl_mumlar(httpx_mod, coin: str, t0: float, t1: float) -> list[tuple[float, float]]:
    son_hata = None
    for deneme in range(4):                       # HL sunucusu bağlantıyı ara sıra keser (WinError 10054)
        try:
            r = httpx_mod.post("https://api.hyperliquid.xyz/info", timeout=30, json={
                "type": "candleSnapshot", "req": {"coin": coin, "interval": "15m", "startTime": int((t0 - 3600) * 1000),
                                                  "endTime": int(t1 * 1000)}}).json()
            return [(x["t"] / 1000, float(x["o"]), float(x["c"])) for x in r or []]
        except Exception as e:  # noqa: BLE001
            son_hata = e
            time.sleep(1.5 * (deneme + 1))
    raise son_hata


SECIM_BITIS_GUN, SECIM_BITIS_N = 7.0, 60      # 6 Kas bitiş ölçütü: 7 gün ya da 60 kapanışta toplam ≤ 0 ise seçimli kopya kapatılır
# 11 Kas (kullanıcı: "Evet, kur"): kâr düşen piyasada short'lardan geliyordu -> 'piyasasız' ölçü. Geçmek için: en az 60 kapanış,
# her yönde en az PIYASASIZ_YON_N, yön dengeli ortalama > 0 VE BTC'den arındırılmış ortalama bir standart hatadan fazla > 0.
PIYASASIZ_YON_N = 15


def piyasasiz(yon: dict, n: int, arin_ort, arin_se) -> dict:
    """Yön dengeli = (long ort + short ort) / 2: piyasa x kadar düşerse long'lar ~βx kaybeder, short'lar ~βx kazanır; ortalamada
    piyasa etkisi β'dan bağımsız silinir (iki yönün tutuş süreleri benzer varsayımı). BTC'den arındırılmış ölçü β=1 varsayar."""
    lo, so = yon.get("long") or {}, yon.get("short") or {}
    denge = ((lo["ort"] + so["ort"]) / 2) if (lo.get("n", 0) >= 10 and so.get("n", 0) >= 10) else None
    alt = (arin_ort - arin_se) if (arin_ort is not None and arin_se) else None
    sorun = []
    if n < SECIM_BITIS_N:
        sorun.append(f"kapanış {n} < {SECIM_BITIS_N}")
    if min(lo.get("n", 0), so.get("n", 0)) < PIYASASIZ_YON_N:
        sorun.append(f"her yönde en az {PIYASASIZ_YON_N} kapanış gerekli (long {lo.get('n', 0)}, short {so.get('n', 0)})")
    if denge is None or denge <= 0:
        sorun.append("yön dengeli ortalama ≤ 0" if denge is not None else "yön dengeli ölçü yok")
    if alt is None or alt <= 0:
        sorun.append("BTC'den arındırılmış sonuç sıfırdan bir standart hata uzak değil")
    return {"denge": denge, "btc": arin_ort, "btc_se": arin_se, "btc_alt": alt, "gecti": not sorun, "sorun": sorun}



def _mum_fiyat(mumlar: list[tuple], ts: float) -> float | None:
    """15 dk mumlardan ts anındaki fiyat: mumun açılışı ile kapanışı arasında doğrusal (kapanışı almak 15 dk ileriye bakmaktı)."""
    son = None
    for t, o, c in mumlar:
        if t > ts:
            break
        son = (t, o, c)
    if not son:
        return None
    t, o, c = son
    return o + (c - o) * min(1.0, max(0.0, (ts - t) / 900.0))


def secim_karnesi(yol: Path, simdi: float | None = None, btc_mum: list | None = None, gercek: int = 0) -> dict:
    """Seçimli kopya karnesi — 10 Kas: DEFTERDEN (bizim dolumlarımız, ücret + funding dahil), açık pozisyonlar da sayılır,
    long / short ayrı. Önceki sürüm 15 dk mum kapanışlarından fiyat getirisi hesaplıyordu: ücret/funding yok, iki bacakta
    15 dk'ya kadar ileriye bakış, 15 dk'dan kısa işlem ≈ 0, açık zarardakiler hiç yok (karne +%0,99, defter +%0,79 / açıklarla +%0,57).
    ham = net K/Z ÷ açılış büyüklüğü (kaldıraçsız). arin = ham − yön × BTC'nin aynı penceredeki getirisi (β = 1 varsayımı:
    altcoin short'larını düşen piyasada biraz kayırır; long / short satırlarına ayrıca bak)."""
    now = simdi or time.time()
    c = _ro(yol)
    try:
        R = [dict(r) for r in c.execute(
            "SELECT varlik, yon, durum, acilis_ts, kapanis_ts, pnl, maliyet, kaldirac, notional, giris_fiyat, son_fiyat, miktar,"
            " kalan, gelen, ucret, funding FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum IN ('kapali','acik')"
            " AND json_extract(durum_json,'$.secim')=1 AND gercek=? ORDER BY acilis_ts", (int(gercek),))]
        # 11 Kas: yalnız o anki moddaki işlemler (gerçeğe geçince sim geçmişi gerçek kararı etkilemez; ölçüt baştan sayılır)
    finally:
        c.close()
    P = [r for r in R if r["durum"] == "kapali" and r["kapanis_ts"]]
    A = [r for r in R if r["durum"] == "acik"]
    if not R:
        return {"ts": now, "n": 0}

    def buyukluk(p):
        return float(p["notional"] or 0) or float(p["maliyet"] or 0) * float(p["kaldirac"] or 1) or 1.0

    def acik_net(p):
        g, s, k, m = p["giris_fiyat"] or 0, p["son_fiyat"] or p["giris_fiyat"] or 0, p["kalan"] or 0, p["miktar"] or 0
        ko = (k / m) if m else 0.0
        return ((s - g) * k * (1 if p["yon"] == "long" else -1) + (p["gelen"] or 0) - (p["maliyet"] or 0) * (1 - ko)
                - (p["ucret"] or 0) - (p["funding"] or 0))
    if btc_mum is None and P:
        try:
            import httpx
            btc_mum = _hl_mumlar(httpx, "BTC", P[0]["acilis_ts"], now)
        except Exception:  # noqa: BLE001
            btc_mum = []
    ham, arin, yon = [], [], {"long": [], "short": []}
    for p in P:
        r = (p["pnl"] or 0) / buyukluk(p)
        ham.append(r)
        yon[p["yon"] if p["yon"] in yon else "long"].append((r, p["pnl"] or 0))
        b0, b1 = _mum_fiyat(btc_mum or [], p["acilis_ts"]), _mum_fiyat(btc_mum or [], p["kapanis_ts"])
        if b0 and b1:
            arin.append(r - (1 if p["yon"] == "long" else -1) * (b1 / b0 - 1))
    pnl = sum(p["pnl"] or 0 for p in P)
    acik_pnl = sum(acik_net(p) for p in A)
    ilk = R[0]["acilis_ts"]
    dolu = (now - ilk) >= SECIM_BITIS_GUN * 86400 or len(P) >= SECIM_BITIS_N
    ozet = {"ts": now, "n": len(P), "olculen": len(arin), "pnl_usd": pnl, "ilk_ts": ilk,
            "long": len(yon["long"]), "short": len(yon["short"]),
            "yon": {k: {"n": len(v), "ort": st.fmean(x[0] for x in v) if v else None, "pnl_usd": sum(x[1] for x in v)}
                    for k, v in yon.items()},
            "acik": {"n": len(A), "pnl_usd": acik_pnl}, "toplam_usd": pnl + acik_pnl,
            "bitis": {"dolu": dolu, "kapat": bool(dolu and pnl + acik_pnl <= 0), "gun": (now - ilk) / 86400}}
    if ham:
        ozet.update(ham_ort=st.fmean(ham), ham_med=st.median(ham))
    if arin:
        ozet.update(arin_ort=st.fmean(arin), arin_se=(st.stdev(arin) / len(arin) ** 0.5) if len(arin) > 2 else None)
    ozet["piyasasiz"] = piyasasiz(ozet["yon"], len(P), ozet.get("arin_ort"), ozet.get("arin_se"))
    if gercek:
        # GERÇEK modda bitiş: ölçüt dolunca toplam ≤ 0 YA DA piyasasız ölçü artıda değilse kapat (şansla kazanç sayılmaz).
        # Sim'de eski ölçüt (toplam ≤ 0) sürer: veri toplamaya devam eder, gerçeğe geçiş kapısı piyasasız ölçüye bakar.
        pz = ozet["piyasasiz"]
        ozet["bitis"]["kapat"] = bool(dolu and (pnl + acik_pnl <= 0 or (pz["denge"] is not None and pz["denge"] <= 0)
                                                or (pz["btc"] is not None and pz["btc"] <= 0)))
    return ozet


# ---------------------------------------------------------------- kaldıraç: piyasadan arındırılmış kanıt ('alfa'; YALNIZ GÖSTERİM)
# 24 Kas (kullanıcı: "Evet, ekle"; ölçüm araclar/olcum_piyasa_pay.py): gerçek kaldıraç sonucundaki oynaklığın ~%40'ı piyasa yönü ve
# işlemler aynı günlerde birlikte kazanıp kaybediyor -> risk.py'deki işlem başı GA hem geniş hem iyimser. Bu karne aynı kopya
# işlemlerini (ve seçili trader'ların 'canli' gölgelerini) yön × BTC getirisi çıkarılmış olarak, GÜN kümeli GA ile özetler.
# Boyu / kanıt düzeyini DEĞİŞTİRMEZ; /api/saglik -> risk.alfa.
def _alfa_haric(sembol: str) -> bool:
    s = sembol or ""
    return s == "BTC" or s.startswith(("#", "@")) or ":" in s


def _mum_fiyat_b(tsl: list[float], mumlar: list[tuple], ts: float) -> float | None:
    """_mum_fiyat ile aynı (mum içi doğrusal), ikili aramayla; ts son mumun bitişinden 30 dk'dan fazla ilerideyse None
    (mum kapsamı dışındaki işlem bayat fiyatla arındırılmaz)."""
    i = bisect.bisect_right(tsl, ts) - 1
    if i < 0:
        return None
    t, o, c = mumlar[i]
    if ts - t > 900.0 + 1800.0:
        return None
    return o + (c - o) * min(1.0, max(0.0, (ts - t) / 900.0))


def _hl_mumlar_tum(httpx_mod, coin: str, t0: float, t1: float) -> list[tuple]:
    """15 dk mumlar, sayfalı (HL tek yanıtta en çok ~5000 mum verir)."""
    out: list[tuple] = []
    bas = t0
    for _ in range(12):
        parca = _hl_mumlar(httpx_mod, coin, bas, t1)
        yeni = [m for m in parca if not out or m[0] > out[-1][0]]
        if not yeni:
            break
        out.extend(yeni)
        if out[-1][0] >= t1 - 1800:
            break
        bas = out[-1][0] + 3600 + 900          # _hl_mumlar başlangıçtan 1 sa geri alır
    return out


def gun_kumeli_ga(ts: list[float], x: list[float], tekrar: int = 1000, min_gun: int = 5) -> tuple[float, float] | None:
    """Ortalamanın %95 güven aralığı; yeniden örnekleme birimi GÜN (aynı günün işlemleri birlikte çekilir). Tohum sabit."""
    g: dict[int, list[float]] = {}
    for t, v in zip(ts, x):
        g.setdefault(int(t // 86400), []).append(v)
    K = [(sum(v), len(v)) for v in g.values()]
    if len(K) < min_gun:
        return None
    r = random.Random(20261124)
    ort = []
    for _ in range(tekrar):
        top, n = 0.0, 0
        for _ in K:
            s, k = K[r.randrange(len(K))]
            top += s
            n += k
        ort.append(top / n)
    ort.sort()
    return ort[int(0.025 * tekrar)], ort[min(tekrar - 1, int(0.975 * tekrar))]


def _alfa_ozet(S: list[tuple[float, float, float]]) -> dict:
    """S: (kapanış ts, ham, alfa)"""
    if not S:
        return {"n": 0}
    ts, ham, alfa = [s[0] for s in S], [s[1] for s in S], [s[2] for s in S]
    return {"n": len(S), "gun": len({int(t // 86400) for t in ts}), "ham_ort": st.fmean(ham), "alfa_ort": st.fmean(alfa),
            "ham_sapma": st.pstdev(ham), "alfa_sapma": st.pstdev(alfa), "ga": gun_kumeli_ga(ts, alfa)}


def alfa_karnesi(yol: Path, simdi: float | None = None, btc_mum: list | None = None, gercek: int = 1, donem: float = 0.0) -> dict:
    """ham = kaldıraçsız net sonuç (gerçek: pnl ÷ notional; gölge: sonuc ÷ kaldıraç, ±%50 kırpık); alfa = ham − yön × BTC'nin aynı
    penceredeki getirisi (β = 1, veriden uydurulmaz). BTC ve tahmin piyasası coinleri hariç. İşlem kümesi risk.py karnesiyle aynı
    (dönem, mod, elle açılanlar hariç); gölge = seçili trader'ın 'ana' kolu (1 Ara: canlının aktif çıkışlı ikizi; önceden eski kuralı ölçen 'canli')."""
    now = simdi or time.time()
    c = _ro(yol)
    try:
        P = c.execute(
            "SELECT sembol, yon, acilis_ts, kapanis_ts, pnl, notional FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
            " AND durum='kapali' AND gercek=? AND COALESCE(trader_id, 0) != 0 AND COALESCE(cikis_neden, '') != 'elle'"
            " AND pnl IS NOT NULL AND notional > 0 AND kapanis_ts IS NOT NULL AND acilis_ts>=? ORDER BY kapanis_ts",
            (int(gercek), float(donem))).fetchall()
        G = c.execute(
            "SELECT p.sembol, p.yon, l.acilis_ts, l.cikis_ts, l.sonuc, p.kaldirac FROM lab_sonuc l JOIN pozisyon p"
            " ON p.id = l.pozisyon_id WHERE l.taraf='kaldirac' AND l.kol='ana' AND l.acilis_ts>=? AND l.cikis_ts > l.acilis_ts"
            " AND l.sonuc IS NOT NULL AND p.kaldirac > 0 AND json_extract(p.durum_json,'$.secili')=1 ORDER BY l.cikis_ts",
            (float(donem),)).fetchall()
    finally:
        c.close()
    ilkler = [r[2] for r in list(P[:1]) + list(G[:1])]
    if btc_mum is None and ilkler:
        import httpx
        btc_mum = _hl_mumlar_tum(httpx, "BTC", min(ilkler), now)
    btc_mum = sorted(btc_mum or [])
    tsl = [m[0] for m in btc_mum]

    def arindir(satirlar, ham_fn) -> list[tuple[float, float, float]]:
        out = []
        for sembol, yon, t0, t1, a, b in satirlar:
            if _alfa_haric(sembol):
                continue
            b0, b1 = _mum_fiyat_b(tsl, btc_mum, t0), _mum_fiyat_b(tsl, btc_mum, t1)
            if not b0 or not b1:
                continue
            ham = ham_fn(a, b)
            out.append((t1, ham, ham - (1 if yon == "long" else -1) * (b1 / b0 - 1)))
        return out

    return {"ts": now, "beta": 1.0, "piyasa": "BTC", "mod": "gercek" if gercek else "sim",
            "gercek": _alfa_ozet(arindir(P, lambda pnl, notional: pnl / notional)),
            "golge": _alfa_ozet(arindir(G, lambda sonuc, kal: max(-0.5, min(0.5, sonuc / kal)))),
            "not": "yalnız gösterim: boy çarpanını ve kanıt düzeyini değiştirmez; GA gün kümeli (en az 5 gün)"}


# ---------------------------------------------------------------- değişiklik bekçisi
def git_degisiklik(kok: Path = KOK) -> list[str] | None:
    """Commit edilmemiş kod dosyaları (etre2, araclar, tests). git yoksa None."""
    git = shutil.which("git")
    if not git:
        return None
    try:
        r = subprocess.run([git, "-C", str(kok), "status", "--porcelain", "--", "etre2", "araclar", "tests", "EtreV2.pyw",
                            "calistir.py"], capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        return None
    if r.returncode != 0:
        return None
    return sorted(x[3:] for x in r.stdout.splitlines() if x.strip() and not x[3:].endswith((".pyc", ".json")))


def _duz(d, on="") -> dict:
    out = {}
    for k, v in (d or {}).items():
        if on == "" and k == "anahtar":
            continue
        y = f"{on}{k}"
        if isinstance(v, dict):
            out.update(_duz(v, y + "."))
        else:
            out[y] = v
    return out


def ayar_farki(eski: dict, yeni: dict) -> list[str]:
    a, b = _duz(eski), _duz(yeni)
    return [f"{k}: {json.dumps(a.get(k), ensure_ascii=False)} → {json.dumps(b.get(k), ensure_ascii=False)}"
            for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


# ---------------------------------------------------------------- sinyal arşivi
ARSIV_SINYAL = """CREATE TABLE IF NOT EXISTS sinyal (id INTEGER PRIMARY KEY, uid TEXT, taraf TEXT, trader_id INTEGER, ts REAL,
  alinan_ts REAL, yon TEXT, varlik TEXT, sembol TEXT, usd REAL, fiyat_usd REAL, oran REAL, kaynak TEXT, ekstra TEXT,
  karar TEXT, karar_neden TEXT);
CREATE INDEX IF NOT EXISTS ix_asinyal_ts ON sinyal(ts);
CREATE INDEX IF NOT EXISTS ix_asinyal_tv ON sinyal(trader_id, varlik, ts);"""
KOLON = "id, uid, taraf, trader_id, ts, alinan_ts, yon, varlik, sembol, usd, fiyat_usd, oran, kaynak, ekstra, karar, karar_neden"


def sinyal_arsivle(db_yol: Path, arsiv_yol: Path, gun: float = 14, parca: int = 400, maks: int = 60000,
                   koru_usd: float = 1000.0) -> int:
    """`gun` günden eski sinyalleri arsiv.db'ye taşır. KORUNAN (ana DB'de kalır): bir pozisyonun bağlı olduğu sinyal (lab/masa
    sonuç analizleri sinyal.usd/ts okur) ve ≥ koru_usd spot alımı ('taze' / kural sınavı geçmişe bakar). Kısa işlemlerle."""
    sinir = time.time() - gun * 86400
    # 12 Kas (python-performance-optimization teşhisi): 4000 satırlık tek DELETE (sinyal'de 7 indeks) ~2 MB varsayılan önbellekle
    # yazma kilidini 1–2 sn tutuyordu; motorun döngüdeki yazımları bekleyip her saat :44'te olay döngüsü donuyordu. Parça 400 +
    # 64 MB önbellek: kilit ~0,1–0,2 sn, silinen toplam aynı.
    db = sqlite3.connect(db_yol, timeout=30)
    db.execute("PRAGMA cache_size=-65536")
    ar = sqlite3.connect(arsiv_yol, timeout=30)
    toplam = 0
    try:
        ar.executescript(ARSIV_SINYAL)
        while toplam < maks:
            rows = db.execute(
                f"SELECT {KOLON} FROM sinyal s WHERE ts < ? AND NOT (taraf='spot' AND yon='buy' AND usd>=?)"
                " AND NOT EXISTS (SELECT 1 FROM pozisyon p WHERE p.sinyal_id=s.id) ORDER BY ts LIMIT ?",
                (sinir, koru_usd, parca)).fetchall()
            if not rows:
                break
            ar.executemany(f"INSERT OR IGNORE INTO sinyal ({KOLON}) VALUES ({','.join('?' * 16)})", rows)
            ar.commit()
            db.executemany("DELETE FROM sinyal WHERE id=?", [(r[0],) for r in rows])
            db.commit()
            toplam += len(rows)
            time.sleep(0.2)                              # motorun yazıcısına nefes
    finally:
        db.close()
        ar.close()
    return toplam


# ---------------------------------------------------------------- motor bağlantısı
def karne_metni(k: dict | None, s: dict | None) -> str:
    """Telegram /bekci ve uyarı metni (HTML)."""
    L = ["<b>Bekçi karnesi</b>"]
    if k:
        a, kp = k["kol"].get("ana"), k["kol"].get("kopya")
        durum = {"saglam": "SAĞLAM", "bozuk": "BOZUK", "az_veri": "az veri"}[k["durum"]]
        L.append(f"Spot kuralı (son {k['gun']:g} gün): <b>{durum}</b>")
        if a:
            L.append(f"• lab n{a['n']} ort {_p(a['ort'])} · med {_p(a['med'])} · yarılar {_p(a['y1'])} / {_p(a['y2'])}")
        if kp:
            L.append(f"• gerçek teklif n{kp['n']} ort {_p(kp['ort'])} · kazanma %{kp['w'] * 100:.0f}")
        km, kgm = k["kol"].get("kopya_masa"), k["kol"].get("kopya_gecen_masa")
        if km:
            L.append(f"• masa gibi (token başına tek açık işlem): teklif n{km['n']} {_p(km['ort'])}"
                     + (f" · süzgeçli n{kgm['n']} {_p(kgm['ort'])}" if kgm else ""))
        sz = k.get("suzgec") or {}
        g, e = k["kol"].get("kopya_gecen"), k["kol"].get("kopya_elenen")
        ga, ea = k["kol"].get("ana_gecen"), k["kol"].get("ana_elenen")
        if ga or ea:
            L.append(f"• süzgeç (puan ≥ {sz.get('min_puan', 45):g}, {sz.get('trend_saat', 12):g} sa trend > %{sz.get('trend_min_pct', 0):g}"
                     + (f", likidite ≤ {sz['maks_lik'] / 1e6:g} M$" if sz.get('maks_lik') else "")
                     + (f", havuz ≥ {sz['min_yas_sa'] / 24:g} gün" if sz.get('min_yas_sa') else "")
                     + (f", kalabalık &lt; {sz['kalabalik_24sa']}/24 sa" if sz.get('kalabalik_24sa') else "") + "; "
                     + f"{'AÇIK' if sz.get('acik') else 'kapalı, yalnız ölçüm'}): geçen lab n{ga['n'] if ga else 0} {_p(ga and ga['ort'])}"
                     f" · teklif n{g['n'] if g else 0} {_p(g and g['ort'])} | elenen lab n{ea['n'] if ea else 0} {_p(ea and ea['ort'])}"
                     f" · teklif n{e['n'] if e else 0} {_p(e and e['ort'])}")
        for ad, yazi in (("balina2", "çoklu balina"), ("tek", "tek alıcı")):
            o, ok_ = k["kol"].get(f"ana_{ad}"), k["kol"].get(f"kopya_{ad}")
            if o:
                L.append(f"• {yazi}: lab n{o['n']} {_p(o['ort'])}" + (f" · teklif n{ok_['n']} {_p(ok_['ort'])}" if ok_ else ""))
        d = k["kol"].get("dip3")
        L.append(f"• dip girişi (−%3 / 5 dk): {k['dip']['girdi']} girdi, {k['dip']['girmedi']} gelmedi"
                 + (f" · sonuç n{d['n']} {_p(d['ort'])}" if d else ""))
        e, y = k["kol"].get("ana_kopyali"), k["kol"].get("ana_kopyasiz")
        if e or y:
            L.append(f"• teklifle girilebilen gölgeler lab {_p(e and e['ort'])} (n{e['n'] if e else 0}) · girilemeyen {_p(y and y['ort'])}"
                     f" (n{y['n'] if y else 0}) · aynı gölgede fiyat farkı {_p(k['kayip'].get('kural_fiyat'))}")
        ky = k["kayip"]
        if ky["n"]:
            L.append(f"• giriş kaybı (teklif − lab) {_p(ky['ort'])} n{ky['n']}: "
                     + ", ".join(f"{a} {_p(v['ort'])}" for a, v in sorted(ky["gecikme"].items())))
            L.append("  kaynak: " + ", ".join(f"{a} {_p(v['ort'])} n{v['n']}" for a, v in
                                              sorted(ky["kaynak"].items(), key=lambda x: -x[1]["n"])[:4]))
        if k["sorun"]:
            L.append("Sorun: " + "; ".join(_h(x) for x in k["sorun"]))
    if s and (s.get("n") or (s.get("acik") or {}).get("n")):
        ac = s.get("acik") or {}
        L.append(f"Kaldıraç seçimli kopya: {s['n']} kapanış {s['pnl_usd']:+.2f}$ · {ac.get('n', 0)} açık {ac.get('pnl_usd', 0):+.2f}$"
                 f" · toplam {s.get('toplam_usd', s['pnl_usd']):+.2f}$")
        if s.get("ham_ort") is not None:
            se = f" ± {s['arin_se'] * 100:.2f}" if s.get("arin_se") else ""
            L.append(f"• işlem başı net (büyüklüğe göre) {_p(s['ham_ort'])}"
                     + (f" · BTC'den arındırılmış {_p(s['arin_ort'])}{se} (n{s['olculen']})" if s.get("arin_ort") is not None else ""))
        y = s.get("yon") or {}
        if y:
            L.append("• " + " · ".join(f"{k} n{v['n']} {_p(v['ort'])} ({v['pnl_usd']:+.2f}$)" for k, v in y.items() if v["n"]))
        pz = s.get("piyasasiz") or {}
        if pz:
            L.append(f"• piyasasız: yön dengeli {_p(pz.get('denge'))} · BTC'den arındırılmış − 1 standart hata {_p(pz.get('btc_alt'))}"
                     f" -> {'GEÇTİ (yalnız ölçüm, gerçeğe geçişi engellemez)' if pz.get('gecti') else 'geçmedi: ' + '; '.join(_h(x) for x in pz.get('sorun') or [])}")
        b = s.get("bitis") or {}
        if b.get("kapat"):
            L.append("• BİTİŞ ÖLÇÜTÜ: süre/kapanış sayısı doldu ve toplam ≤ 0 — uyarı (masa açık kalır, boyu kanıt katmanı belirler)")
        elif b:
            L.append(f"• bitiş ölçütü ({SECIM_BITIS_GUN:g} gün ya da {SECIM_BITIS_N} kapanış, toplam ≤ 0 ise uyar): "
                     f"{b.get('gun', 0):.1f} gün, {s['n']} kapanış — {'doldu, toplam artıda: sürüyor' if b.get('dolu') else 'dolmadı'}")
    return "\n".join(L)


class Bekci:
    def __init__(self, m):
        self.m = m

    async def saatlik(self):
        import asyncio
        try:
            n = await asyncio.to_thread(sinyal_arsivle, self.m.db.yol, self.m.arsiv.yol)
            if n:
                log.info("bekçi: %d eski sinyal arşive taşındı", n)
        except Exception:  # noqa: BLE001
            log.exception("bekçi: sinyal arşivi")
        await self.alfa()
        lt = time.localtime()
        gun = time.strftime("%Y-%m-%d", lt)
        if lt.tm_hour >= 4 and self.m.db.meta("bekci_gun", "") != gun:
            self.m.db.meta_yaz("bekci_gun", gun)
            await self.karne(bildir=True)

    async def alfa(self) -> dict | None:
        """24 Kas: piyasadan arındırılmış kaldıraç kanıtı (yalnız gösterim) -> risk.alfa + meta 'risk_alfa'. Saatte bir."""
        import asyncio
        try:
            gk = 1 if self.m.kasa.mod("kaldirac") == "gercek" else 0
            donem = float(self.m.db.meta("kasa_donem_ts:kaldirac") or 0)
            a = await asyncio.to_thread(alfa_karnesi, self.m.db.yol, None, None, gk, donem)
            self.m.db.meta_yaz("risk_alfa", a)
            if getattr(self.m, "risk", None) is not None:
                self.m.risk.alfa = a
            return a
        except Exception:  # noqa: BLE001
            log.warning("bekçi: alfa karnesi hesaplanamadı", exc_info=True)
            return None

    async def karne(self, bildir: bool = False) -> str:
        import asyncio
        k = s = None
        try:
            k = await asyncio.to_thread(kural_karnesi, self.m.db.yol, self.m.ayar["spot"])
        except Exception:  # noqa: BLE001
            log.exception("bekçi: kural karnesi")
        if self.m.ayar.get("kaldirac.secim_ana"):
            try:
                gk = 1 if self.m.kasa.mod("kaldirac") == "gercek" else 0
                s = await asyncio.to_thread(secim_karnesi, self.m.db.yol, None, None, gk)
                s["mod"] = "gercek" if gk else "sim"
            except Exception:  # noqa: BLE001
                log.exception("bekçi: seçim karnesi")
        metin = karne_metni(k, s)
        self.m.db.meta_yaz("bekci_karne", json.dumps({"kural": k, "secim": s}, ensure_ascii=False, default=str))
        # 10 Kas: 6 Kas'ta yazılan bitiş ölçütü elle takip ediliyordu, kodda yoktu. Ölçüt dolunca ve toplam (kapanan + açık) ≤ 0
        # ise yeni seçimli giriş kapatılır (açık pozisyonlar trader kapatınca / süre dolunca kapanmaya devam eder) ve haber verilir.
        # v3 (14 Kas): kanıta bağlı boy açıkken (risk.aktif) bekçi ayarı DEĞİŞTİRMEZ, yalnız ölçer ve bir kez haber verir:
        # zarardaki masanın boyunu risk katmanı küçültür (zayıf ×0,25), masayı kapatmak kanıt toplamayı da durdururdu.
        # 21 Kas (kullanıcı: "hiçbir şeyi durdurmak istemiyorum"): bekçi masayı HİÇBİR ZAMAN kapatmaz — risk katmanı kapalıyken de
        # yalnız uyarır (önceden risk.aktif false iken kaldirac.secim_ana'yı false yapıyordu).
        if bildir and s and (s.get("bitis") or {}).get("kapat"):
            if self.m.db.meta("bekci_secim_bitis_haber") != s.get("n"):
                self.m.db.meta_yaz("bekci_secim_bitis_haber", s.get("n"))
                self.m.db.olay("uyari", f"Seçim bekçisi: {s['bitis']['gun']:.1f} gün / {s['n']} kapanışta toplam "
                                        f"{s['toplam_usd']:+.2f}$ ≤ 0. Masa açık kalıyor; işlem boyunu kanıt katmanı belirliyor.",
                               taraf="kaldirac", onem=2, veri={"secim": s})
        if bildir and k:
            onceki = self.m.db.meta("bekci_durum", "")
            if k["durum"] == "bozuk" or (onceki == "bozuk" and k["durum"] == "saglam"):
                metin_k = (("Kural bekçisi: aktif spot kuralı bozuldu. " if k["durum"] == "bozuk"
                            else "Kural bekçisi: spot kuralı yeniden sağlam. ") + "; ".join(k["sorun"]))
                # 12 Ara: çekirdek cep kapalıyken (cep.cekirdek_aktif false, dönem anahtarı kapalı) bu kural gerçek işlem açmıyor;
                # 9–12 Ara her gece "aktif kural bozuldu" diye Telegram'a gidiyordu (kullanıcı yalnız gerçek olay istiyor). Cep
                # kapalıyken olay yalnız panelde kalır (tg=1: gönderilmiş say); cep açılınca uyarı yine Telegram'a gider.
                try:
                    cek_acik = bool(self.m.spot_cep.cekirdek_acik())
                except Exception:  # noqa: BLE001
                    cek_acik = True
                if cek_acik:
                    self.m.db.olay("uyari", metin_k, taraf="spot", onem=3, veri={"bekci": k["durum"]})
                else:
                    self.m.db.ekle("olay", dict(ts=time.time(), tur="uyari", taraf="spot", kim=None,
                                                metin=metin_k.replace("aktif spot kuralı", "spot çekirdek kuralı (cep kapalı, gerçek işlem yok)"),
                                                veri={"bekci": k["durum"], "cep_kapali": True}, onem=1, tg=1))
            self.m.db.meta_yaz("bekci_durum", k["durum"])
        log.info("bekçi karnesi: %s", metin.replace("\n", " | "))
        return metin

    async def degisiklik(self):
        """Commit edilmemiş kod + settings.json farkı -> yeni bir durumsa Telegram uyarısı (aynı durum tekrar bildirilmez)."""
        import asyncio
        try:
            dosyalar = await asyncio.to_thread(git_degisiklik)
        except Exception:  # noqa: BLE001
            dosyalar = None
        if dosyalar is not None:
            iz = hashlib.sha1("\n".join(dosyalar).encode()).hexdigest()[:12] if dosyalar else ""
            if iz != (self.m.db.meta("bekci_git", "") or ""):
                self.m.db.meta_yaz("bekci_git", iz)
                if dosyalar:
                    self.m.db.olay("uyari", f"Değişiklik bekçisi: commit edilmemiş {len(dosyalar)} kod dosyası canlıda: "
                                   + ", ".join(dosyalar[:8]) + (" …" if len(dosyalar) > 8 else ""), onem=2)
        try:
            yeni = json.loads(Path(self.m.ayar.dosya).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return
        yeni.pop("anahtar", None)
        eski_s = self.m.db.meta("bekci_ayar", "")
        if not eski_s:
            self.m.db.meta_yaz("bekci_ayar", json.dumps(yeni, ensure_ascii=False))
            return
        fark = ayar_farki(json.loads(eski_s), yeni)
        if fark:
            self.m.db.meta_yaz("bekci_ayar", json.dumps(yeni, ensure_ascii=False))
            self.m.db.olay("uyari", "Ayar değişti: " + " · ".join(fark[:10]) + (" …" if len(fark) > 10 else ""), onem=2)
