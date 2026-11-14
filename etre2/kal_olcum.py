"""Kaldıraç işlem ölçümü (ön kayıt araclar/ileri_test_kal_olcum_v1.json — değiştirilmez).

2 Kas (kullanıcı: "kaldıraçta belki işlem büyüklüğünün ya da başka bir şeyin etkisi var; bilmiyorsak bile ölçecek sistem
kuralım"): spot eşik takibinin kaldıraç karşılığı. Her lab gölgesi açılış sinyalinin trader İNANCI (pozisyon değişimi $ /
trader hesap değeri) ve BÜYÜKLÜĞÜ ($) hücresine düşer; hücre sonuçları ön kayıt penceresinde ayrı ölçülür. Geçmiş (19 Eki'den
beri) yalnız bilgi. Canlı kurala dokunmaz."""
from __future__ import annotations

import json
import statistics as st
import time
from collections import defaultdict

from . import KOK
from .esik_takip import _bootstrap_ga

OLCUT = KOK / "araclar" / "ileri_test_kal_olcum_v1.json"
GECMIS_BAS = 1792438800          # 19 Eki 22:40 (v2 başlangıcı)
MIN_N, GUN_ORAN, GUN_MIN = 150, 0.60, 5


def olcut() -> dict:
    return json.loads(OLCUT.read_text(encoding="utf-8"))


def _bant(v: float, bantlar: list) -> tuple | None:
    for a, b in bantlar:
        if v >= a and (b is None or v < b):
            return (a, b)
    return None


def _ad_inanc(b: tuple) -> str:
    a, c = b
    return f"<%{c * 100:g}" if a == 0 else (f"%{a * 100:g}–{c * 100:g}" if c else f"%{a * 100:g}+")


def _ad_usd(b: tuple) -> str:
    k = lambda x: f"{x / 1000:g}k"
    a, c = b
    return f"<{k(c)}$" if a == 0 else (f"{k(a)}–{k(c)}$" if c else f"{k(a)}$+")


def _satirlar(q, bas: float, bit: float, H: dict) -> list[dict]:
    rows = q("SELECT l.sonuc, l.acilis_ts, s.usd, json_extract(s.ekstra,'$.hesap') hesap FROM lab_sonuc l"
             " JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id"
             " WHERE l.taraf='kaldirac' AND l.kol='ana' AND l.sonuc IS NOT NULL AND l.acilis_ts>=? AND l.acilis_ts<?",
             (bas, bit))
    out = []
    for r in rows:
        usd, hes = float(r["usd"] or 0), float(r["hesap"] or 0)
        if usd <= 0 or hes <= 0:
            continue
        i, b = _bant(usd / hes, H["inanc"]), _bant(usd, H["buyukluk_usd"])
        if i and b:
            out.append({"hucre": (i, b), "y": max(-1.0, min(1.0, float(r["sonuc"]))), "ts": r["acilis_ts"]})
    return out


def _ozet(rs: list[dict], ga: bool) -> dict:
    if not rs:
        return {"n": 0}
    y = [r["y"] for r in rs]
    o = {"n": len(y), "ort": st.fmean(y), "medyan": st.median(y), "kazanma": sum(v > 0 for v in y) / len(y)}
    if ga and len(y) >= 10:
        o["ga"] = _bootstrap_ga(y, alt=0.3, ust=99.7)
    gun: dict = defaultdict(list)
    for r in rs:
        gun[time.strftime("%Y-%m-%d", time.localtime(r["ts"]))].append(r["y"])
    say = [st.fmean(v) > 0 for v in gun.values() if len(v) >= GUN_MIN]
    o["gun"] = (sum(say), len(say))
    return o


def _etiket(a: dict, doldu: bool) -> str:
    ga = a.get("ga")
    if ga and ga[1] < 0:
        return "ZARARDA"
    if a["n"] < MIN_N or not doldu:
        return "VERİ BİRİKİYOR"
    pos, top = a.get("gun") or (0, 0)
    tamam = a["ort"] > 0 and bool(ga) and ga[0] > 0 and top > 0 and pos / top >= GUN_ORAN
    return "KÂRLI ADAY" if tamam else "BELİRSİZ"


def hesapla(db, bas: float | None = None, bit: float | None = None, simdi: float | None = None,
            doldu: bool | None = None) -> dict:
    K = olcut()
    H = {k: [tuple(x) for x in v] for k, v in K["hucreler"].items()}
    simdi = time.time() if simdi is None else simdi
    bas = K["pencere"]["baslangic_ts"] if bas is None else bas
    bit = K["pencere"]["bitis_ts"] if bit is None else bit
    q = (lambda sql, a: db.q(sql, a)) if hasattr(db, "q") else (lambda sql, a: [dict(r) for r in db.execute(sql, a)])
    G: dict = defaultdict(list)
    for r in _satirlar(q, bas, bit, H):
        G[r["hucre"]].append(r)
    doldu = simdi >= bit if doldu is None else doldu
    hucreler = []
    for i in H["inanc"]:
        for b in H["buyukluk_usd"]:
            a = _ozet(G.get((i, b), []), ga=True)
            hucreler.append({"inanc": _ad_inanc(i), "buyukluk": _ad_usd(b), "ana": a, "etiket": _etiket(a, doldu)})
    tum = [r for v in G.values() for r in v]
    return {"ad": K["ad"], "bas": bas, "bit": bit, "hucreler": hucreler, "tum": _ozet(tum, ga=False), "ts": simdi}


def ikisi(db, simdi: float | None = None) -> dict:
    simdi = time.time() if simdi is None else simdi
    return {"pencere": hesapla(db, simdi=simdi), "gecmis": hesapla(db, GECMIS_BAS, simdi + 1, simdi=simdi, doldu=True)}


def tg_satir(r: dict) -> str:
    """Gün sonu satırı: pencerede n ≥ 30 hücreler ortalamaya göre + KÂRLI ADAY."""
    if not r or r.get("hata"):
        return ""
    p = sorted((h for h in r["pencere"]["hucreler"] if (h["ana"].get("n") or 0) >= 30), key=lambda h: -h["ana"]["ort"])
    par = [f"{h['inanc']}/{h['buyukluk']} {h['ana']['ort'] * 100:+.1f}% n{h['ana']['n']}" for h in p[:4]]
    aday = [f"{h['inanc']}/{h['buyukluk']}" for h in r["pencere"]["hucreler"] if h["etiket"] == "KÂRLI ADAY"]
    s = "<b>Kaldıraç ölçümü</b> (inanç/büyüklük) · " + (" · ".join(par) or "veri birikiyor")
    return s + (" · kârlı aday: " + ", ".join(aday) if aday else "")
