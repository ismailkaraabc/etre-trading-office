"""Panel "Ölçüm" sayfası (15 Kas 2026): süren ölçümlerin özeti tek yerde. Salt okunur; kural değiştirmez, para açmaz.

Hesap ayrı iş parçacığında, kendi salt okunur bağlantısıyla yapılır (sunucu asyncio.to_thread ile çağırır, sonucu önbelleğe alır).
Bölümler araclar/olcum_dip.py, olcum_kontrol.py, olcum_kadro.py ve olcum_stop.py ile aynı tanımları kullanır:
  dip     : sinyal anında gir (kopya) / geri çekilmeyi bekle (dip3 okunan fiyat, dipq gerçek teklif), aynı gölgede eşli fark
  kontrol : izlenen trader alımları / listede olmayan cüzdanların aynı büyüklükteki alımları, sabit ufuklu getiri
  kadro   : sinyal ANINDA trader'ın durumu (trader_log geçişlerinden; gelecekten bilgi yok) -> gerçek teklif kolunun sonucu
  stop    : stop −%40 (15 Kas'tan beri ana kural) / eski −%30, aynı gölgede eşli fark
Kural büyüklüğü: alım ≥3000 $, likidite ≥30 bin $. Güven aralığı token kümeli bootstrap (aynı tokendeki gölgeler bağımlıdır).
"""
from __future__ import annotations

import bisect
import json
import math
import random
import sqlite3
import statistics as st
import time
from collections import defaultdict
from pathlib import Path

TREND_UST_TS = time.mktime((2026, 11, 27, 1, 59, 0, 0, 0, -1))   # 27 Kas: spot.trend_maks_pct 10 canlıda (masa %10+ yükselen tokene girmez)
TREND_UST = 0.10

MIN_USD, MIN_LIK = 3000.0, 30000.0
DIP_BAS = 1794249000.0          # 9 Kas 2026 21:30: dip3 kolu eklendi
LAB_BAS = 1793232000.0          # 29 Eki 2026: bugünkü lab kolları
STOP40_TS = 1794725215.0        # 15 Kas 2026: ana stop −%30 -> −%40 (öncesinde 'ana' kolu = stop30, sonrasında 'stop30' kolu ayrı)
UFUK = ((30, "30 dk"), (120, "2 sa"), (360, "6 sa"))
YETER_N, YETER_KONTROL, YETER_TOKEN = 60, 100, 30
KOLLAR = ("ana", "kopya", "dip3", "dipq", "stop20", "stop25", "stop30", "stop40")
BOZUK = ("gec_akis", "ek", "fiyat_bozuk", "bayat", "gt_bozuk")


def _kirp(x) -> float:
    return max(-1.0, min(10.0, float(x)))


def _dj(s) -> dict:
    try:
        d = json.loads(s or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def ozet(E: list[dict], tekrar: int = 400) -> dict:
    """E: [{r, t, tok}] -> n, ortalama, token kümeli %95 aralık, medyan, kazanma, iki zaman yarısı, en iyi 3 hariç ortalama."""
    n = len(E)
    if not n:
        return {"n": 0}
    xs = [e["r"] for e in E]
    T = sorted(e["t"] for e in E)
    orta = T[n // 2]
    y1 = [e["r"] for e in E if e["t"] < orta]
    y2 = [e["r"] for e in E if e["t"] >= orta]
    k = defaultdict(list)
    for e in E:
        k[e["tok"]].append(e["r"])
    ga = None
    if len(k) >= 5:
        ad = list(k)
        r = random.Random(7)
        o = []
        for _ in range(tekrar):
            top = say = 0.0
            for _ in ad:
                g = k[ad[r.randrange(len(ad))]]
                top += sum(g)
                say += len(g)
            o.append(top / say)
        o.sort()
        ga = [o[int(tekrar * 0.025)], o[min(tekrar - 1, int(tekrar * 0.975))]]
    return {"n": n, "ort": sum(xs) / n, "ga": ga, "med": st.median(xs), "w": sum(x > 0 for x in xs) / n,
            "y1": sum(y1) / len(y1) if y1 else None, "y2": sum(y2) / len(y2) if y2 else None,
            "h3": sum(sorted(xs)[:-3]) / (n - 3) if n > 6 else None, "tok": len(k)}


def _satir(ad: str, E: list[dict], acik: str = "") -> dict:
    return {"ad": ad, "acik": acik, **ozet(E)}


def _hukum(o: dict, yeter: int = YETER_N) -> dict:
    """Eşli fark satırı için okuma: veri yeterli mi, aralık sıfırı dışlıyor mu, iki yarı ve en iyi 3 hariç aynı yönde mi."""
    n = o.get("n", 0)
    if n < yeter:
        return {"kod": "az", "metin": f"veri az ({n} / {yeter})"}
    ga = o.get("ga")
    if not ga:
        return {"kod": "az", "metin": "token sayısı az"}
    if ga[0] > 0:
        saglam = (o.get("y1") or 0) > 0 and (o.get("y2") or 0) > 0 and (o.get("h3") or 0) > 0
        return {"kod": "arti" if saglam else "kirilgan", "metin": "artı, iki yarıda ve en iyi 3 hariç de" if saglam
                else "artı ama tek döneme ya da birkaç işleme bağlı"}
    if ga[1] < 0:
        return {"kod": "eksi", "metin": "eksi (aralık sıfırın altında)"}
    return {"kod": "belirsiz", "metin": "fark sıfırdan ayrılmıyor"}


# ---------------------------------------------------------------------------------------------------------------- bölümler
def _lab_golgeler(c, bas: float, kollar: tuple[str, ...], kapali: bool = True) -> list[dict]:
    """Kural büyüklüğündeki lab gölgeleri: {id, t, tok, tr, dj, <kol>: sonuc...}."""
    yer = ",".join("?" * len(kollar))
    P: dict[int, dict] = {}
    for r in c.execute(
            "SELECT p.id, p.acilis_ts t, p.varlik, p.trader_id tr, p.durum_json, s.usd, l.kol, l.sonuc FROM pozisyon p"
            f" LEFT JOIN sinyal s ON s.id=p.sinyal_id LEFT JOIN lab_sonuc l ON l.pozisyon_id=p.id AND l.kol IN ({yer})"
            " WHERE p.taraf='spot' AND p.defter='lab' AND p.acilis_ts>=?" + (" AND p.durum='kapali'" if kapali else ""),
            (*kollar, bas)):
        v = P.get(r["id"])
        if v is None:
            d = _dj(r["durum_json"])
            usd = d.get("ausd") or r["usd"] or 0
            if usd < MIN_USD or float(d.get("lik") or 0) < MIN_LIK:
                P[r["id"]] = {}
                continue
            v = P[r["id"]] = {"id": r["id"], "t": r["t"], "tok": r["varlik"], "tr": r["tr"], "dj": d}
        if v and r["kol"] and r["sonuc"] is not None:
            v[r["kol"]] = _kirp(r["sonuc"])
    return [v for v in P.values() if v]


def _es(G: list[dict], a: str, b: str) -> list[dict]:
    return [{"r": v[a] - v[b], "t": v["t"], "tok": v["tok"]} for v in G if a in v and b in v]


def _kol(G: list[dict], k: str) -> list[dict]:
    return [{"r": v[k], "t": v["t"], "tok": v["tok"]} for v in G if k in v]


def dip(c, L: list[dict] | None = None) -> dict:
    L = _lab_golgeler(c, DIP_BAS, KOLLAR) if L is None else [v for v in L if v["t"] >= DIP_BAS]
    G = [v for v in L if "ana" in v and not v["dj"].get("kontrol")
         and not any(v["dj"].get(k) for k in BOZUK + ("kayip",))]
    cek = [v for v in G if "dx" in v["dj"]]
    yok = [v for v in G if v["dj"].get("dipn") == "girmedi"]
    dqf = sorted(float(v["dj"]["dqf"]) for v in G if v["dj"].get("dqf") is not None)
    karar: dict[str, int] = defaultdict(int)
    for v in G:
        if "dqn" in v["dj"] or "dipq" in v:
            karar[v["dj"].get("dqn") or "acildi"] += 1
    asil = _satir("dipq − kopya", _es(cek, "dipq", "kopya"), "dipte gerçek teklif − sinyal anında gerçek teklif (asıl soru)")
    return {
        "golge": len(G), "token": len({v["tok"] for v in G}), "cekilen": len(cek), "cekilmeyen": len(yok),
        "bas": min((v["t"] for v in G), default=None), "son": max((v["t"] for v in G), default=None),
        "kollar": [_satir("kopya", _kol(cek, "kopya"), "geri çekilenlerde sinyal anı, gerçek teklif"),
                   _satir("dip3", _kol(cek, "dip3"), "dipte okunan fiyat (iyimser olabilir)"),
                   _satir("dipq", _kol(cek, "dipq"), "dipte gerçek teklif"),
                   _satir("çekilmeyenler", _kol(yok, "kopya"), "beklersek kaçırdıklarımız (gerçek teklif)")],
        "esli": [asil, _satir("dip3 − kopya", _es(cek, "dip3", "kopya"), "okunan fiyatla; üst sınır"),
                 _satir("dipq − dip3", _es(cek, "dipq", "dip3"), "okumanın iyimserliği")],
        "hukum": _hukum(asil),
        "dqf": ({"n": len(dqf), "med": st.median(dqf), "pahali": sum(x > 0.005 for x in dqf) / len(dqf)} if dqf else None),
        "karar": dict(karar),
    }


def kontrol(c, gun: float = 7.0, simdi: float | None = None) -> dict:
    simdi = simdi or time.time()
    bas = simdi - gun * 86400
    G = []
    for r in c.execute("SELECT p.id, p.acilis_ts t, p.varlik, p.giris_fiyat g, p.durum_json, s.usd FROM pozisyon p"
                       " LEFT JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter='lab' AND p.acilis_ts>=?", (bas,)):
        d = _dj(r["durum_json"])
        usd = d.get("ausd") or r["usd"] or 0
        if usd < MIN_USD or float(d.get("lik") or 0) < MIN_LIK or not r["g"] or any(d.get(k) for k in BOZUK):
            continue
        G.append({"t": r["t"], "tok": r["varlik"], "g": r["g"], "kontrol": bool(d.get("kontrol"))})
    ko = [e for e in G if e["kontrol"]]
    k0 = min((e["t"] for e in ko), default=None)
    iz = [e for e in G if not e["kontrol"] and (k0 is None or e["t"] >= k0)]
    mum: dict[str, tuple[list, list]] = {}
    for tok in {e["tok"] for e in iz + ko}:
        rows = c.execute("SELECT ts, c FROM mum WHERE varlik=? AND ts>=? ORDER BY ts", (tok, int(bas))).fetchall()
        mum[tok] = ([x[0] for x in rows], [x[1] for x in rows])
    for e in iz + ko:
        ts, cs = mum[e["tok"]]
        for dk, _ in UFUK:
            hedef = e["t"] + dk * 60
            if hedef > simdi or not ts:
                continue
            i = bisect.bisect_left(ts, hedef)
            aday = [j for j in (i - 1, i) if 0 <= j < len(ts) and abs(ts[j] - hedef) <= 600]
            if aday:
                j = min(aday, key=lambda q: abs(ts[q] - hedef))
                e[dk] = _kirp(cs[j] / e["g"] - 1)
    ufuk = []
    for dk, ad in UFUK:
        a = [{"r": e[dk], "t": e["t"], "tok": e["tok"]} for e in iz if dk in e]
        b = [{"r": e[dk], "t": e["t"], "tok": e["tok"]} for e in ko if dk in e]
        fark = None
        if len(a) >= 20 and len(b) >= 20:
            xa, xb = [x["r"] for x in a], [x["r"] for x in b]
            se = math.sqrt(st.pvariance(xa) / len(xa) + st.pvariance(xb) / len(xb))
            f = sum(xa) / len(xa) - sum(xb) / len(xb)
            fark = {"ort": f, "ga": [f - 1.96 * se, f + 1.96 * se]}
        ufuk.append({"ad": ad, "izlenen": ozet(a), "kontrol": ozet(b), "fark": fark})
    nk, tk = len(ko), len({e["tok"] for e in ko})
    yeterli = nk >= YETER_KONTROL and tk >= YETER_TOKEN
    return {"izlenen": len(iz), "izlenen_token": len({e["tok"] for e in iz}), "kontrol": nk, "kontrol_token": tk, "bas": k0,
            "ufuk": ufuk, "hukum": {"kod": "hazir" if yeterli else "az",
                                    "metin": "karşılaştırma okunabilir" if yeterli
                                    else f"veri az ({nk} / {YETER_KONTROL} gölge, {tk} / {YETER_TOKEN} token)"}}


def kadro(c, L: list[dict] | None = None) -> dict:
    gecis = defaultdict(list)
    for r in c.execute("SELECT trader_id, ts, yeni FROM trader_log WHERE yeni IS NOT NULL ORDER BY ts"):
        gecis[r["trader_id"]].append((r["ts"], r["yeni"]))
    zaman = {k: [x[0] for x in v] for k, v in gecis.items()}

    def durum(tid, t):
        z = zaman.get(tid)
        if not z:
            return "?"
        i = bisect.bisect_right(z, t) - 1
        return gecis[tid][i][1] if i >= 0 else "?"

    G = [v for v in (_lab_golgeler(c, LAB_BAS, KOLLAR) if L is None else L) if not v["dj"].get("kontrol")]
    for v in G:
        v["d"] = durum(v["tr"], v["t"])
    ic = [v for v in G if v["d"] in ("oda", "deneme")]
    dis = [v for v in G if v["d"] not in ("oda", "deneme")]
    say = {r[0]: r[1] for r in c.execute("SELECT durum, count(*) FROM trader WHERE taraf='spot' AND durum IN ('oda','deneme','aday')"
                                         " GROUP BY 1")}
    return {"golge": len(G), "bas": min((v["t"] for v in G), default=None), "simdi": say,
            "satir": [_satir("kadro · gerçek teklif", _kol(ic, "kopya"), "sinyal anında oda ya da deneme"),
                      _satir("kadro dışı · gerçek teklif", _kol(dis, "kopya"), "aday, izleniyor, elenmiş"),
                      _satir("kadro · okunan fiyat", _kol(ic, "ana"), "satın alınamayan fiyat: yalnız karşılaştırma"),
                      _satir("kadro dışı · okunan fiyat", _kol(dis, "ana"), "")]}


def stop(c, L: list[dict] | None = None) -> dict:
    G = [dict(v) for v in (_lab_golgeler(c, LAB_BAS, KOLLAR) if L is None else L)]
    for v in G:
        if "stop30" not in v and "ana" in v and v["t"] < STOP40_TS:
            v["stop30"] = v["ana"]          # 15 Kas öncesi ana kural stop −%30 idi
    G = [v for v in G if "stop30" in v and not v["dj"].get("kontrol")]

    def masa(v):
        oz = v["dj"].get("oz") or {}
        puan, m = oz.get("puan"), oz.get("m")
        return ((puan is None or puan >= 45) and (m is None or m > 0)
                and not (m is not None and m >= TREND_UST and v["t"] >= TREND_UST_TS))   # 27 Kas: %10+ yükselen tokene girilmez

    M = [v for v in G if masa(v)]
    yeni = [v for v in M if v["t"] >= STOP40_TS]
    asil = _satir("stop40 − stop30 · masanın girdiği küme", _es(M, "stop40", "stop30"), "puan ≥45 ya da puansız, trend artı")
    return {"golge": len(G), "masa": len(M), "degisim_ts": STOP40_TS,
            "esli": [asil, _satir("stop40 − stop30 · bütün trader'lar", _es(G, "stop40", "stop30"), ""),
                     _satir("stop40 − stop30 · değişiklikten sonra", _es(yeni, "stop40", "stop30"), "15 Kas'tan beri (ileriye dönük)"),
                     _satir("stop25 − stop30 · masa kümesi", _es(M, "stop25", "stop30"), ""),
                     _satir("stop20 − stop30 · masa kümesi", _es(M, "stop20", "stop30"), "")],
            "hukum": _hukum(asil)}


def hesapla(yol: Path | str, simdi: float | None = None) -> dict:
    """Bütün bölümler. Bir bölüm hata verirse diğerleri yine döner (o bölümde {"hata": ...})."""
    t0 = time.time()
    c = sqlite3.connect(f"file:{Path(yol).as_posix()}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    out: dict = {"ts": simdi or t0, "esik": {"usd": MIN_USD, "lik": MIN_LIK, "n": YETER_N}}
    try:
        try:
            L = _lab_golgeler(c, LAB_BAS, KOLLAR)      # ağır tarama bir kez; dip, kadro ve stop aynı listeyi kullanır
        except Exception:  # noqa: BLE001 — bölümler kendi hatasını bildirir
            L = None
        for ad, fn in (("dip", lambda k: dip(k, L)), ("kontrol", lambda k: kontrol(k, simdi=simdi)), ("kadro", lambda k: kadro(k, L)),
                       ("stop", lambda k: stop(k, L))):
            try:
                out[ad] = fn(c)
            except Exception as e:  # noqa: BLE001 — sayfa tek bölüm yüzünden boş kalmasın
                out[ad] = {"hata": f"{type(e).__name__}: {e}"}
    finally:
        c.close()
    out["sure"] = round(time.time() - t0, 2)
    return out
