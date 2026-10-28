"""Öğrenme katmanı (numpy; ağır kütüphane yok -> az RAM). Ajanlar her gece kendi alanlarında eğitilir.

İlke: hiçbir model geçmişe uydurularak (in-sample) kural değiştiremez. Her model ileriye dönük (walk-forward) ölçülür;
öneri yalnız ileriye dönük kanıtla açılır, konsey oylar, sınırlar (SINIR) dışına çıkılamaz. v1'in dersi: geçmişte iyi
görünen her filtre ileride boşa çıktı -> kanıt eşiği yüksek tutulur.

Modeller:
  puan_agirlik (lab ajanları): parametre yüzdelikleri (T anı) -> sonraki 48 sa gölge sonucu; Spearman + ridge.
  kollar (masa ajanları): lab kural varyantları vs 'ana' — aynı pozisyonda eşleştirilmiş fark, bootstrap GA, gün tutarlılığı.
  giris (spot masa): giriş özellikleri -> gölge kazanma olasılığı (lojistik, L2). Yalnız danışma puanı.
  gecikme (denetçi): üstel hareketli ortalama + z-puanı ile anomali.
"""
from __future__ import annotations

import json
import math
import random
import time
from collections import defaultdict

import numpy as np

from .puan import KAL_P, SPOT_P


def spearman(x: list[float], y: list[float]) -> float | None:
    if len(x) < 10:
        return None
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    if rx.std() == 0 or ry.std() == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def ridge(X: np.ndarray, y: np.ndarray, lam: float = 5.0) -> np.ndarray:
    n, k = X.shape
    return np.linalg.solve(X.T @ X + lam * np.eye(k), X.T @ y)


def lojistik(X: np.ndarray, y: np.ndarray, lam: float = 1.0, adim: int = 300, lr: float = 0.1) -> np.ndarray:
    w = np.zeros(X.shape[1])
    for _ in range(adim):
        p = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (p - y) / len(y) + lam * w / len(y)
        w -= lr * g
    return w


def bootstrap_ga(d: list[float], n: int = 400, tohum: int = 7) -> tuple[float, float]:
    r = random.Random(tohum)
    ms = sorted(sum(r.choices(d, k=len(d))) / len(d) for _ in range(n))
    return ms[int(0.025 * n)], ms[int(0.975 * n)]


def model_yaz(db, ajan: str, ad: str, metrik: dict, agirlik: dict | None = None):
    eski = db.one("SELECT surum FROM model WHERE ajan=? AND ad=?", (ajan, ad))
    db.x("INSERT OR REPLACE INTO model(ajan, ad, ts, surum, metrik, agirlik) VALUES (?,?,?,?,?,?)",
         (ajan, ad, time.time(), (eski or {}).get("surum", 0) + 1, json.dumps(metrik, ensure_ascii=False),
          json.dumps(agirlik) if agirlik is not None else None))


# ------------------------------------------------------------------ puan ağırlıkları
def param_anlik(db, taraf: str):
    """Kadro turundan sonra çağrılır: her trader'ın parametre yüzdeliklerini kaydeder (6 sa'te bir)."""
    son = db.val("SELECT MAX(ts) FROM param_gecmis WHERE taraf=?", (taraf,), 0)
    if time.time() - son < 6 * 3600:
        return 0
    rows = []
    now = time.time()
    for t in db.q("SELECT id, puan, param FROM trader WHERE taraf=? AND durum IN ('izleniyor','aday','oda','deneme')",
                  (taraf,)):
        if t["param"]:
            rows.append((now, taraf, t["id"], t["puan"], t["param"]))
    db.xmany("INSERT INTO param_gecmis(ts, taraf, trader_id, puan, param) VALUES (?,?,?,?,?)", rows)
    return len(rows)


# 23 Eki 19:04: spot lab eski önbellek fiyatı düzeltildi. Bu andan önceki spot param_gecmis anlarında gölge-tabanlı
# parametreler (golge, kazanma, tutarli, bagimsiz, ivme, yakala) sahte kârlı lab satırlarından hesaplanmıştı -> öğrenmeye girmez.
SPOT_LAB_TEMIZ_TS = 1792771482.5


def agirlik_ogren(db, taraf: str, ufuk_sa: float = 48, min_ornek: int = 200) -> dict:
    params = SPOT_P if taraf == "spot" else KAL_P
    anlar = db.q("SELECT DISTINCT ts FROM param_gecmis WHERE taraf=? AND ts <= ? AND ts >= ? ORDER BY ts",
                 (taraf, time.time() - ufuk_sa * 3600, SPOT_LAB_TEMIZ_TS if taraf == "spot" else 0))
    X, Y = [], []
    for a in anlar[-28:]:
        t0 = a["ts"]
        snap = db.q("SELECT trader_id, param FROM param_gecmis WHERE taraf=? AND ts=?", (taraf, t0))
        sonuc = defaultdict(list)
        # 24 Eki: kaldıraç geçmiş oynatması (kaynak='gecmis', geçmiş tarihli) hedefe girmez — puandan ve testten
        # çıkarılmıştı (canlıyla ters ilişkili) ama gece eğitiminin hedef değişkenine karışıyordu
        for r in db.q("SELECT trader_id, sonuc FROM lab_sonuc WHERE taraf=? AND kol='ana' AND COALESCE(kaynak,'')<>'gecmis'"
                      " AND acilis_ts>=? AND acilis_ts<?", (taraf, t0, t0 + ufuk_sa * 3600)):
            sonuc[r["trader_id"]].append(max(-1.0, min(3.0, r["sonuc"])))
        degerler = {p: [] for p in params}
        idler = []
        for s in snap:
            if s["trader_id"] not in sonuc:
                continue
            prm = json.loads(s["param"] or "{}")
            idler.append((s["trader_id"], sum(sonuc[s["trader_id"]]) / len(sonuc[s["trader_id"]])))
            for p in params:
                degerler[p].append((prm.get("p") or {}).get(p))
        if len(idler) < 15:
            continue
        for i, (tid, y) in enumerate(idler):
            satir = []
            for p in params:
                vs = [v for v in degerler[p] if v is not None]
                v = degerler[p][i]
                if v is None or not vs:
                    satir.append(0.0)
                else:
                    satir.append((sum(1 for x in vs if x < v) + 0.5) / len(vs) - 0.5)
            X.append(satir)
            Y.append(y)
    metrik = {"n": len(Y), "ufuk_sa": ufuk_sa, "anlar": len(anlar)}
    if len(Y) < min_ornek:
        metrik["durum"] = f"veri az ({len(Y)} < {min_ornek})"
        model_yaz(db, f"lab_{taraf}", "puan_agirlik", metrik, None)
        return metrik
    Xa, Ya = np.array(X), np.array(Y)
    rho = {p: spearman(list(Xa[:, i]), list(Ya)) for i, p in enumerate(params)}
    w = ridge(Xa, Ya - Ya.mean())
    agr = {}
    for i, p in enumerate(params):
        r = rho[p] or 0.0
        agr[p] = round(max(0.0, r) * 10 + max(0.0, float(w[i])) * 5, 3)
    # walk-forward: ilk %70'te öğren, son %30'da ölç
    k = int(len(Y) * 0.7)
    w2 = ridge(Xa[:k], Ya[:k] - Ya[:k].mean())
    tahmin = Xa[k:] @ w2
    wf = spearman(list(tahmin), list(Ya[k:]))
    metrik.update(rho={p: (round(v, 3) if v is not None else None) for p, v in rho.items()},
                  ileri_rho=round(wf, 3) if wf is not None else None, durum="hazır" if (wf or 0) > 0.05 else "zayıf")
    model_yaz(db, f"lab_{taraf}", "puan_agirlik", metrik, agr if (wf or 0) > 0.05 else None)
    return metrik


# ------------------------------------------------------------------ kollar
def kol_karsilastir(db, taraf: str, gun: float = 7) -> dict:
    bas = time.time() - gun * 86400
    rows = db.q("SELECT pozisyon_id, kol, sonuc, cikis_ts FROM lab_sonuc WHERE taraf=? AND acilis_ts>=? AND kaynak='v2'"
                " AND kol NOT LIKE '%:gec'",
                (taraf, bas))
    by = defaultdict(dict)
    gunu = {}
    for r in rows:
        by[r["pozisyon_id"]][r["kol"]] = max(-1.0, min(3.0, r["sonuc"]))     # puanla aynı kırpma: tek uç okuma kolu yönetmesin
        if r["kol"] == "ana":
            gunu[r["pozisyon_id"]] = time.strftime("%m-%d", time.localtime(r["cikis_ts"]))
    kollar = {k for d in by.values() for k in d} - {"ana"}
    out = {}
    for k in sorted(kollar):
        fark, gun_f = [], defaultdict(list)
        for pid, d in by.items():
            if "ana" in d and k in d:
                fark.append((d[k] - d["ana"]) * 100)
                gun_f[gunu.get(pid, "?")].append(fark[-1])
        if len(fark) < 30:
            out[k] = {"n": len(fark)}
            continue
        lo, hi = bootstrap_ga(fark)
        pozitif = sum(1 for v in gun_f.values() if sum(v) > 0)
        out[k] = {"n": len(fark), "fark": round(sum(fark) / len(fark), 3), "ga": [round(lo, 3), round(hi, 3)],
                  "gun_pozitif": pozitif, "gun": len(gun_f),
                  "kanit": len(fark) >= 300 and lo > 0 and pozitif >= max(4, int(0.8 * len(gun_f)))}
    model_yaz(db, f"{taraf}_masa", "kollar", out)
    return out


# ------------------------------------------------------------------ giriş modeli (danışma)
OZ = ["lik", "bant_fark", "gecikme", "trader_usd", "saat_sin", "saat_cos", "puan"]


def giris_ozellik(r: dict) -> list[float]:
    s = (r.get("saat") or 12) / 24 * 2 * math.pi
    return [math.log10(max(1.0, r.get("lik") or 1.0)) / 7, max(-0.05, min(0.05, r.get("bant_fark") or 0)) * 20,
            min(60.0, r.get("gecikme") or 0) / 60, math.log10(max(1.0, r.get("trader_usd") or 1)) / 5,
            math.sin(s), math.cos(s), (r.get("puan") or 50) / 100]


def giris_ogren(db) -> dict:
    rows = db.q("""SELECT p.durum_json, p.gecikme_sn, p.kayma_pct, p.acilis_ts, s.usd, t.puan, l.sonuc FROM lab_sonuc l
        JOIN pozisyon p ON p.id=l.pozisyon_id JOIN sinyal s ON s.id=p.sinyal_id JOIN trader t ON t.id=p.trader_id
        WHERE l.taraf='spot' AND l.kol='ana' AND l.kaynak='v2' ORDER BY l.cikis_ts""")
    if len(rows) < 300:
        m = {"n": len(rows), "durum": "veri az"}
        model_yaz(db, "spot_masa", "giris", m)
        return m
    X, y = [], []
    for r in rows:
        dj = json.loads(r["durum_json"] or "{}")
        X.append([1.0] + giris_ozellik({"lik": dj.get("lik"), "bant_fark": r["kayma_pct"], "gecikme": r["gecikme_sn"],
                                         "trader_usd": r["usd"], "saat": time.localtime(r["acilis_ts"]).tm_hour,
                                         "puan": r["puan"]}))
        y.append(1.0 if r["sonuc"] > 0 else 0.0)
    X, y = np.array(X), np.array(y)
    k = int(len(y) * 0.7)
    w = lojistik(X[:k], y[:k])
    p = 1 / (1 + np.exp(-(X[k:] @ w)))
    taban = y[:k].mean()
    ust = y[k:][p >= np.quantile(p, 0.7)].mean() if len(p) > 10 else None
    alt = y[k:][p <= np.quantile(p, 0.3)].mean() if len(p) > 10 else None
    m = {"n": len(y), "taban_kazanma": round(float(taban), 3),
         "ileri_ust30": round(float(ust), 3) if ust is not None else None,
         "ileri_alt30": round(float(alt), 3) if alt is not None else None, "oz": OZ,
         "durum": "danışma (filtre değil)"}
    model_yaz(db, "spot_masa", "giris", m, {"w": [round(float(x), 4) for x in w]})
    return m


class Ewma:
    """Gecikme anomalisi: ortalama/varyans üstel; z > 3 anomali."""

    def __init__(self, alfa: float = 0.05):
        self.a, self.m, self.v, self.n = alfa, None, 0.0, 0

    def ekle(self, x: float) -> float:
        self.n += 1
        if self.m is None:
            self.m = x
            return 0.0
        d = x - self.m
        self.m += self.a * d
        self.v = (1 - self.a) * (self.v + self.a * d * d)
        sd = math.sqrt(self.v) if self.v > 0 else 0.0
        return d / sd if sd > 1e-9 and self.n > 30 else 0.0
