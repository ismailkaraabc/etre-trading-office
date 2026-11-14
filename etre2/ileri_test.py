"""Önceden yazılmış ileri testlerin değerlendirmesi (ölçüt dosyası araclar/ileri_test_*.json — değiştirilmez).

24 Eki: araclar/ileri_test_buyuk_alim.py betiğindeki hesap pakete taşındı; panel (Lab odası) ve Telegram aynı fonksiyonu
kullanır. Betik de bunu çağırır. Karar ancak pencere bitip A grubunun açık gölgeleri kapanınca verilir (erken karar yok)."""
from __future__ import annotations

import json
import math
import random
import statistics as st
import time
from collections import defaultdict

from . import KOK

OLCUT = KOK / "araclar" / "ileri_test_buyuk_alim_v2.json"     # 24 Eki: v2 (v1 verisi kirlenmişti, arşivde)


def olcut() -> dict:
    return json.loads(OLCUT.read_text(encoding="utf-8"))


def _lik(r: dict):
    try:
        v = json.loads(r["durum_json"] or "{}").get("lik")
    except (TypeError, ValueError):
        v = None
    return v if v is not None else r["tlik"]


def _grup(r: dict) -> str | None:
    if not (r["kayma_pct"] is None or r["kayma_pct"] <= 0.03):
        return None
    return "A" if (_lik(r) or 0) >= 30000 and (r["usd"] or 0) >= 3000 else "B"


def _bootstrap(a: list, b: list, n: int = 2000, tohum: int = 24) -> list:
    """Ön kayıttaki bootstrap (2000 örnekleme, tohum 24): ort(A*) − ort(B*), sıralı.
    29 Eki: eski hali (random.choices + statistics.mean, B ~74 bin) 108 sn sürüyor, GIL'i tutup tüm motoru kilitliyordu
    (Lab odası açılmıyordu, spot_masa döngüsü 188 sn). numpy'ye Python random'un MT durumu aktarılır: çekimler birebir aynı
    (random.choices = floor(random()*n)), yalnız toplama kayan nokta sırası farklı (~1e-16)."""
    rnd = random.Random(tohum)
    try:
        import numpy as np
    except ImportError:
        return sorted(math.fsum(rnd.choices(a, k=len(a))) / len(a) - math.fsum(rnd.choices(b, k=len(b))) / len(b)
                      for _ in range(n))
    s = rnd.getstate()[1]
    rs = np.random.RandomState()
    rs.set_state(("MT19937", np.array(s[:624], dtype=np.uint32), s[624]))
    xa, xb = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    out = []
    for _ in range(n):
        ia = (rs.random_sample(len(xa)) * len(xa)).astype(np.int64)
        ib = (rs.random_sample(len(xb)) * len(xb)).astype(np.int64)
        out.append(float(xa[ia].mean() - xb[ib].mean()))
    return sorted(out)


def degerlendir(db,bas: float | None = None, bit: float | None = None) -> dict:
    """db: etre2.db.DB ya da sqlite3 bağlantısı (row_factory=Row). Döner: gruplar, fark, ölçütler, karar."""
    K = olcut()
    bas = K["pencere"]["baslangic_ts"] if bas is None else bas
    bit = K["pencere"]["bitis_ts"] if bit is None else bit
    q = (lambda sql, a: db.q(sql, a)) if hasattr(db, "q") else (lambda sql, a: [dict(r) for r in db.execute(sql, a)])
    kapali = q("SELECT l.sonuc, l.acilis_ts, p.kayma_pct, p.durum_json, s.usd, t.likidite tlik FROM lab_sonuc l"
               " JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id LEFT JOIN token t ON t.mint=p.varlik"
               " WHERE l.taraf='spot' AND l.kol='ana' AND l.kaynak<>'gecmis' AND l.acilis_ts>=? AND l.acilis_ts<?", (bas, bit))
    acik = q("SELECT p.kayma_pct, p.durum_json, s.usd, t.likidite tlik FROM pozisyon p JOIN sinyal s ON s.id=p.sinyal_id"
             " LEFT JOIN token t ON t.mint=p.varlik WHERE p.taraf='spot' AND p.defter='lab' AND p.durum='acik'"
             " AND p.acilis_ts>=? AND p.acilis_ts<?", (bas, bit))
    G: dict[str, list] = defaultdict(list)
    gun: dict = defaultdict(lambda: defaultdict(list))
    for r in kapali:
        g = _grup(r)
        if g:
            y = max(-1.0, min(3.0, r["sonuc"]))
            G[g].append((y, max(-1.0, min(0.5, r["sonuc"]))))
            gun[time.strftime("%Y-%m-%d", time.localtime(r["acilis_ts"]))][g].append(y)
    out = {"ad": K["ad"], "bas": bas, "bit": bit, "acik_A": sum(1 for r in acik if _grup(r) == "A"), "gruplar": {}}
    for g in ("A", "B"):
        if G[g]:
            y3 = [a for a, _ in G[g]]
            out["gruplar"][g] = {"n": len(y3), "ort": st.mean(y3), "medyan": st.median(y3),
                                 "kazanma": sum(x > 0 for x in y3) / len(y3), "ort50": st.mean(b for _, b in G[g])}
    if not (G["A"] and G["B"]):
        out.update(karar="veri birikiyor", olcutler=[])
        return out
    a, b = [x for x, _ in G["A"]], [x for x, _ in G["B"]]
    farklar = _bootstrap(a, b)
    gunler = [st.mean(v["A"]) > st.mean(v["B"]) for _, v in sorted(gun.items()) if len(v["A"]) >= 5 and len(v["B"]) >= 5]
    oran = sum(gunler) / len(gunler) if gunler else 0
    olc = [("n(A) ≥ 100", len(a) >= 100), ("ort(A) > 0", st.mean(a) > 0), ("fark GA alt > 0", farklar[50] > 0),
           ("A>B gün oranı ≥ %57", bool(gunler) and oran >= 4 / 7 - 1e-9)]
    out.update(fark=st.mean(a) - st.mean(b), ga=(farklar[50], farklar[1949]), gun=(sum(gunler), len(gunler)),
               olcutler=olc)
    if time.time() < bit or out["acik_A"]:
        out["karar"] = "pencere sürüyor" if time.time() < bit else "A gölgeleri kapanıyor"
    elif len(a) < 100:
        out["karar"] = "yetersiz veri (bir kez +7 gün uzatılabilir)"
    else:
        out["karar"] = "GEÇTİ" if all(ok for _, ok in olc) else "GEÇMEDİ"
    return out
