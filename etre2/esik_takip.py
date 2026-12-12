"""Spot alım eşiği takibi (ön kayıt araclar/ileri_test_esik_v1.json — değiştirilmez).

1 Kas: canlı kural ≥3000$ alım + ≥30k$ likidite. Kullanıcı: "belki 2000 üstü, belki 500 üstü de kazandırıyordur, hepsini
takip edecek bir sistem olsun". Her alım bandı × likidite hücresi lab gölgelerinden AYRI ölçülür (birikimli '≥X$' toplamı
3000$+ kârıyla taşınabilir; yalnız bilgi). Token başına ilk gölge (ana masa bir token'a bir kez girer). Canlı kurala
dokunmaz; etiketler izleme içindir, eşik değişikliği kullanıcı onayıyla.
2 Kas (kullanıcı: "sadece 30k değil, likiditeyi de parçalara ayıralım"): likidite 5 banda bölündü (0 = havuz yok,
<10k, 10–30k, 30–100k, 100k+) -> 20 hücre, ön kayıt esik_v2 (çoklu test: %99,5 GA)."""
from __future__ import annotations

import json
import random
import statistics as st
import time
from collections import defaultdict

from . import KOK

OLCUT = KOK / "araclar" / "ileri_test_esik_v2.json"
TEMIZ_BAS = 1793279460          # 29 Eki 16:11: lab fiyatsız açılış düzeltmesi (öncesi gölgeler güvenilmez)
BANTLAR = ((500, 1000), (1000, 2000), (2000, 3000), (3000, None))
LIK = 30000.0                   # yürürlükteki kural (kopya_min_lik) ve birikimli satır
LIK_BANTLAR = ((0, 0), (0, 10000), (10000, 30000), (30000, 100000), (100000, None))   # (0, 0) = tam 0 (havuz yok)
MIN_N, MIN_KOPYA, GUN_ORAN, GUN_MIN = 100, 30, 0.60, 5


def olcut() -> dict:
    return json.loads(OLCUT.read_text(encoding="utf-8"))


def hucre_ad(bant: tuple) -> str:
    a, b = bant
    return f"{a}–{b}$" if b else f"{a}$+"


def lik_ad(lb: tuple) -> str:
    k = lambda x: f"{x // 1000:g}k"
    a, b = lb
    return "0 (havuz yok)" if b == 0 else (f"<{k(b)}" if a == 0 else (f"{k(a)}–{k(b)}" if b else f"{k(a)}+"))


def _lik_bant(lik: float) -> tuple:
    if lik <= 0:
        return LIK_BANTLAR[0]
    for lb in LIK_BANTLAR[1:]:
        if lik >= lb[0] and (lb[1] is None or lik < lb[1]):
            return lb
    return LIK_BANTLAR[-1]


def _hucre(usd: float, lik: float) -> tuple | None:
    for bant in BANTLAR:
        if usd >= bant[0] and (bant[1] is None or usd < bant[1]):
            return bant, _lik_bant(lik)
    return None


def _bootstrap_ga(y: list, n: int = 2000, tohum: int = 24, alt: float = 0.25, ust: float = 99.75) -> tuple:
    """Ortalamanın yüzdelik bootstrap aralığı (varsayılan %99,5: 20 hücre; hücre başına token zaten tekil)."""
    rnd = random.Random(tohum)
    try:
        import numpy as np
        rs = np.random.RandomState(rnd.randrange(2 ** 31))
        x = np.asarray(y, dtype=float)
        m = x[rs.randint(0, len(x), size=(n, len(x)))].mean(axis=1) if len(x) * n <= 4_000_000 else \
            np.array([x[rs.randint(0, len(x), len(x))].mean() for _ in range(n)])
        return float(np.percentile(m, alt)), float(np.percentile(m, ust))
    except ImportError:
        m = sorted(st.fmean(rnd.choices(y, k=len(y))) for _ in range(n))
        return m[int(n * alt / 100)], m[min(n - 1, int(n * ust / 100))]


def _satirlar(q, bas: float, bit: float) -> list[dict]:
    rows = q("SELECT l.kol, l.sonuc, l.acilis_ts, p.varlik, p.kayma_pct, p.durum_json, s.usd, s.kaynak FROM lab_sonuc l"
             " JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id"
             " WHERE l.taraf='spot' AND l.kol IN ('ana','kopya') AND l.kaynak<>'gecmis' AND l.acilis_ts>=? AND l.acilis_ts<?"
             " AND s.usd>=? ORDER BY l.acilis_ts", (bas, bit, BANTLAR[0][0]))
    out = []
    for r in rows:
        if not (r["kayma_pct"] is None or r["kayma_pct"] <= 0.03) or r["sonuc"] is None:
            continue
        try:
            lik = json.loads(r["durum_json"] or "{}").get("lik")
        except (TypeError, ValueError):
            lik = None
        if lik is None:
            continue
        h = _hucre(float(r["usd"] or 0), float(lik))
        if h:
            out.append({**r, "hucre": h, "y": max(-1.0, min(3.0, float(r["sonuc"])))})
    return out


def _tekil(rows: list[dict]) -> dict:
    """(kol, hücre) -> token başına ilk gölge (satırlar açılış sırasında)."""
    G: dict = defaultdict(dict)
    for r in rows:
        G[(r["kol"], r["hucre"])].setdefault(r["varlik"], r)
    return {k: list(v.values()) for k, v in G.items()}


def _ozet(rs: list[dict], gun_sayisi: float, ga: bool) -> dict:
    if not rs:
        return {"n": 0}
    y = [r["y"] for r in rs]
    hizli = [r["y"] for r in rs if r["kaynak"] == "akis"]
    o = {"n": len(y), "ort": st.fmean(y), "medyan": st.median(y), "kazanma": sum(v > 0 for v in y) / len(y),
         "gunluk": len(y) / max(gun_sayisi, 1e-9), "akis_n": len(hizli), "akis_ort": st.fmean(hizli) if hizli else None}
    zincir = [r["y"] for r in rs if r["kaynak"] != "akis"]
    o["zincir_ort"] = st.fmean(zincir) if zincir else None
    if ga and len(y) >= 10:
        o["ga"] = _bootstrap_ga(y)
    gun: dict = defaultdict(list)
    for r in rs:
        gun[time.strftime("%Y-%m-%d", time.localtime(r["acilis_ts"]))].append(r["y"])
    o["seri"] = [[d, len(v), st.fmean(v)] for d, v in sorted(gun.items())][-10:]
    sayilan = [st.fmean(v) > 0 for v in gun.values() if len(v) >= GUN_MIN]
    o["gun"] = (sum(sayilan), len(sayilan))
    return o


def _etiket(a: dict, k: dict, pencere_doldu: bool) -> tuple[str, list]:
    ga = a.get("ga")
    pos, top = a.get("gun") or (0, 0)
    olc = [("n ≥ 100", a["n"] >= MIN_N), ("ort > 0", (a.get("ort") or 0) > 0), ("%99,5 GA alt > 0", bool(ga) and ga[0] > 0),
           ("kopya n ≥ 30 ve ort > 0", k.get("n", 0) >= MIN_KOPYA and (k.get("ort") or 0) > 0),
           ("artı gün ≥ %60", top > 0 and pos / top >= GUN_ORAN)]
    if ga and ga[1] < 0:
        return "ZARARDA", olc
    if a["n"] < MIN_N or not pencere_doldu:
        return "VERİ BİRİKİYOR", olc
    return ("KÂRLI ADAY" if all(x for _, x in olc) else "BELİRSİZ"), olc


def hesapla(db, bas: float | None = None, bit: float | None = None, simdi: float | None = None,
            doldu: bool | None = None) -> dict:
    """db: etre2.db.DB ya da sqlite3 bağlantısı (row_factory=Row). bas/bit verilmezse ön kayıt penceresi.
    doldu: etiket için pencere bitti sayılsın mı (None = simdi ≥ bit; temiz geçmişte True = bilgi etiketi).
    Döner: hücreler (bant × likidite, ana + kopya kolu, etiket), birikimli '≥X$ & likit' (bilgi), açık gölge sayısı."""
    K = olcut()
    simdi = time.time() if simdi is None else simdi
    bas = K["pencere"]["baslangic_ts"] if bas is None else bas
    bit = K["pencere"]["bitis_ts"] if bit is None else bit
    q = (lambda sql, a: db.q(sql, a)) if hasattr(db, "q") else (lambda sql, a: [dict(r) for r in db.execute(sql, a)])
    son = min(simdi, bit)
    gun_sayisi = max(0.0, son - bas) / 86400
    G = _tekil(_satirlar(q, bas, bit))
    acik = q("SELECT COUNT(*) n FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id WHERE p.taraf='spot' AND p.defter='lab'"
             " AND p.durum='acik' AND p.acilis_ts>=? AND p.acilis_ts<? AND s.usd>=?", (bas, bit, BANTLAR[0][0]))
    doldu = simdi >= bit if doldu is None else doldu
    hucreler = []
    for lb in reversed(LIK_BANTLAR):
        for bant in BANTLAR:
            a = _ozet(G.get(("ana", (bant, lb)), []), gun_sayisi, ga=True)
            k = _ozet(G.get(("kopya", (bant, lb)), []), gun_sayisi, ga=False)
            et, olc = _etiket(a, k, doldu)
            likit = lb[0] >= LIK
            hucreler.append({"ad": hucre_ad(bant), "alt": bant[0], "ust": bant[1], "lik": lik_ad(lb),
                             "lik_alt": lb[0], "lik_ust": lb[1], "likit": likit, "kural": bant == (3000, None) and likit,
                             "ana": a, "kopya": k, "etiket": et, "olcutler": [[x, bool(v)] for x, v in olc]})
    birikimli = []
    for esik in (500, 1000, 2000, 3000):
        tek: dict = {}                                 # likit bantlar birleşince de token başına ilk gölge
        for (kol, (bant, lb)), rs in G.items():
            if kol == "ana" and lb[0] >= LIK and bant[0] >= esik:
                for r in rs:
                    if r["varlik"] not in tek or r["acilis_ts"] < tek[r["varlik"]]["acilis_ts"]:
                        tek[r["varlik"]] = r
        y = [r["y"] for r in tek.values()]
        birikimli.append({"esik": esik, "n": len(y), "ort": st.fmean(y) if y else None})
    return {"ad": K["ad"], "bas": bas, "bit": bit, "gun": gun_sayisi, "acik": (acik[0]["n"] if acik else 0),
            "hucreler": hucreler, "birikimli": birikimli, "ts": simdi}


def ikisi(db, simdi: float | None = None) -> dict:
    """Panel/Telegram: ön kayıt penceresi (karar) + 29 Eki 16:11'den beri temiz geçmiş (bilgi)."""
    simdi = time.time() if simdi is None else simdi
    return {"pencere": hesapla(db, simdi=simdi), "gecmis": hesapla(db, TEMIZ_BAS, simdi + 1, simdi=simdi, doldu=True)}


def tg_satir(r: dict) -> str:
    """Gün sonu Telegram satırı: geçmişte n ≥ 20 hücreler (ortalamaya göre) kısaca + pencerede KÂRLI ADAY olanlar."""
    if not r or r.get("hata"):
        return ""
    g = sorted((h for h in r["gecmis"]["hucreler"] if (h["ana"].get("n") or 0) >= 20), key=lambda h: -h["ana"]["ort"])
    par = [f"{h['ad']}/{h['lik']} {h['ana']['ort'] * 100:+.1f}% n{h['ana']['n']}" for h in g]
    aday = [f"{h['ad']}/{h['lik']}" for h in r["pencere"]["hucreler"] if h["etiket"] == "KÂRLI ADAY"]
    s = "<b>Eşik takibi</b> (lab, alım/likidite) · " + (" · ".join(par) or "veri birikiyor")
    if aday:
        s += " · KÂRLI ADAY: " + ", ".join(aday)
    return s
