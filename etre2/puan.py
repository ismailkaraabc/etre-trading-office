"""Trader puanı: her taraf için 10 parametre -> yüzdelik sıra (0–100) × ağırlık -> puan (0–100).

Ağırlıklar başlangıçta "50 yıllık piyasacı" önsel'idir (mantık); Lab Müdürü ajanı her gece ileriye dönük
(walk-forward) ölçümle hangi parametrenin sonraki gölge sonucunu gerçekten öngördüğünü hesaplar ve ağırlığı
sınırlı biçimde (harman ≤ ml.harman_max) veriyle harmanlar. Tek parametrenin tek başına karar vermesine izin yok.

Spot parametreleri:
  P1 golge      gölge kopya sonucu (lab, büzülmüş ortalama, k=8)         — "bizim kopyamız para kazandırıyor mu"
  P2 kendi      trader'ın kendi gerçekleşen kârı (FOMO realizedPnl / zincir) — "kendisi kazanıyor mu"
  P3 gecmis     cüzdan geçmişi kârlılığı (lab'a girişte çekilen tarih)     — "uzun vadede kazanmış mı"
  P4 kazanma    gölge kazanma oranı                                        — "tutarlı mı yoksa piyango mu"
  P5 siklik     günlük yeni token — bot sınırının altında, çok yavaş değil  — "kopyalanacak kadar aktif mi"
  P6 tutma      medyan tutma süresi (uzun daha iyi; <2 dk scalper)          — "biz yetişebilir miyiz"
  P7 yakala     fiyat bandına girebildiğimiz alım oranı                    — "fiyatı biz gelince kaçmış mı"
  P8 tutarli    gölgede pozitif gün oranı                                  — "tek iyi günün adamı mı"
  P9 bagimsiz   en iyi işlem hariç sonuç                                   — "tek büyük vuruşa mı bağlı"
  P10 ivme      son 3 gün − 14 gün (gölge)                                  — "formda mı"
Kaldıraç parametreleri:
  K1 golge · K2 ay_roi · K3 hafta_roi · K4 hesap (büyüklük) · K5 dusus (aylık azami düşüş, az=iyi) ·
  K6 kazanma · K7 siklik (HFT değil) · K8 tutma · K9 kaldirac (ölçülü kullanım) · K10 tutarli
"""
from __future__ import annotations

import math
import statistics as st
import time

SPOT_P = ["golge", "kendi", "gecmis", "kazanma", "siklik", "tutma", "yakala", "tutarli", "bagimsiz", "ivme"]
KAL_P = ["golge", "ay_roi", "hafta_roi", "hesap", "dusus", "kazanma", "siklik", "tutma", "kaldirac", "tutarli"]

# 22 Eki 2026 yeniden ağırlıklama (3 günlük v2 verisi, parametre anı -> sonraki 48 sa gölge, spot n=341 / kal n=380):
#   spot: golge rho −0.26 (kısa pencere gölge ortalaması TERS öngörüyor: iyi seri geri dönüyor), kazanma +0.34,
#         tutarli +0.19, ivme +0.13, bagimsiz +0.10, siklik −0.27 (1–3 token/gün en iyi, 8+ kötü), tutma −0.17.
#   kaldıraç: hiçbir parametre güçlü değil; dusus +0.10, tutarli +0.07 en iyileri; golge −0.10, ay_roi 0.
#   Geçmiş oynatma (kaynak gecmis) canlı gölgeyle TERS ilişkili (rho −0.44, n=42) -> puana girmez.
ONSEL = {
    "spot": {"golge": 1.0, "kendi": 0.8, "gecmis": 0.5, "kazanma": 2.0, "siklik": 1.5, "tutma": 0.8, "yakala": 0.8,
             "tutarli": 1.8, "bagimsiz": 1.5, "ivme": 0.8},
    "kaldirac": {"golge": 1.0, "ay_roi": 0.8, "hafta_roi": 0.6, "hesap": 0.6, "dusus": 2.0, "kazanma": 1.0,
                 "siklik": 0.7, "tutma": 0.8, "kaldirac": 0.9, "tutarli": 1.8},
}
DUSUK_IYI = {"dusus"}
BUZ_K = 8


def buzul(ort: float, n: int, k: int = BUZ_K) -> float:
    return ort * n / (n + k) if n else 0.0


def golge_ozet(sonuclar: list[dict]) -> dict:
    """Gölge sonuçlarından: n, ortalama, büzülmüş, kazanma, en iyi hariç, pozitif gün oranı, ivme."""
    xs = [max(-1.0, min(3.0, r["sonuc"])) for r in sonuclar if r.get("sonuc") is not None]
    n = len(xs)
    if not n:
        return {"n": 0}
    ort = sum(xs) / n
    gunler: dict[str, list] = {}
    for r in sonuclar:
        if r.get("sonuc") is None:
            continue
        g = time.strftime("%Y-%m-%d", time.localtime(r["cikis_ts"]))
        gunler.setdefault(g, []).append(max(-1.0, min(3.0, r["sonuc"])))   # 24 Eki: diğer ölçülerle aynı kırpma
    poz_gun = sum(1 for v in gunler.values() if sum(v) > 0) / len(gunler)
    ex = (sum(xs) - max(xs)) / (n - 1) if n > 1 else None
    son3 = [max(-1.0, min(3.0, r["sonuc"])) for r in sonuclar if r["cikis_ts"] >= time.time() - 3 * 86400]
    ivme = (sum(son3) / len(son3) - ort) if son3 else None
    bant = [r["bant"] for r in sonuclar if r.get("bant") is not None]
    return {"n": n, "ort": ort, "buz": buzul(ort, n), "kazanma": sum(1 for x in xs if x > 0) / n,
            "ex": ex, "poz_gun": poz_gun, "gun_n": len(gunler), "ivme": ivme,
            "yakala": (sum(bant) / len(bant)) if bant else None, "ort_med": st.median(xs)}


def siklik_puan(gunluk: float | None, bot: float) -> float | None:
    """Kopyalanabilir aktivite: 0 -> 0, 1–3 yeni token/gün en iyi (22 Eki verisi: +3,5%; 3–8 −0,8%; 8–20 −10,8%),
    8/günde yarı, 20/günde ve üstünde sıfır (bot sınırından önce)."""
    if gunluk is None:
        return None
    if gunluk <= 0 or gunluk >= min(20.0, bot):
        return 0.0
    alt = min(1.0, gunluk / 1.0)
    ust = 1.0 if gunluk <= 3 else max(0.0, 1 - (gunluk - 3) / (min(20.0, bot) - 3))
    return alt * ust


def tutma_puan(dk: float | None) -> float | None:
    """Medyan tutma: 2 dk altı scalper (0), 5–30 dk en iyi (1), 30 dk sonrası yavaşça azalır (240 dk+ -> 0,4).
    22 Eki verisi: 5–30 dk −0,2%, 30–120 dk −6,3%, 120 dk+ −9,8% (uzun tutanlar sonraki 48 sa'te daha kötü)."""
    if dk is None:
        return None
    if dk < 2:
        return 0.0
    if dk <= 5:
        return (dk - 2) / 3
    if dk <= 30:
        return 1.0
    return max(0.4, 1.0 - 0.6 * (math.log10(dk / 30) / math.log10(8)))


def oda_testi(sonuclar: list[float], n: int, kazanma: float = 0.5, kirp: float = 0.30) -> dict:
    """Ana oda giriş testi (şansa dayanıklı, 22 Eki): lab'a girişten sonraki son n canlı gölge:
      * her kazanç +kirp ile sınırlanınca toplam > 0 (tek uç kazanç zararları örtmesin),
      * kazanma oranı >= kazanma,
      * en iyi işlem hariç toplam > 0 (tek vuruşa bağlı olmasın).
    Eski test (son 5 toplam > 0) kısa iyi seriyi seçiyordu; sonraki 48 sa havuzdan kötüydü (geri dönüş).
    22 Eki 21:00 ayar: kırpma +%30 memecoin profilini (kazanma %36, ort kayıp −%22, ort kazanç +%45) herkesi eliyordu
    (471 trader'dan 1 geçti); varsayılan kırpma %100, kazanma ≥ %40, n 6 (ayar: lab_*.test_n / test_kirp_pct / test_kazanma_oran)."""
    son = [float(x) for x in sonuclar][-n:] if n > 0 else [float(x) for x in sonuclar]
    m = len(son)
    top = sum(son)
    kirpik = sum(min(x, kirp) for x in son)
    kaz = (sum(1 for x in son if x > 0) / m) if m else 0.0
    ex = (top - max(son)) if m > 1 else 0.0
    gecti = m >= n and kirpik > 0 and kaz >= kazanma and ex > 0
    neden = (None if gecti else "gölge yetersiz" if m < n else "kırpık toplam ≤ 0" if kirpik <= 0
             else f"kazanma {kaz:.0%} < {kazanma:.0%}" if kaz < kazanma else "en iyi işlem hariç ≤ 0")
    return {"n": m, "gerek": n, "toplam": top, "kirpik": kirpik, "kazanma": kaz, "ex": ex, "gecti": gecti, "neden": neden}


def yuzdelik(degerler: dict[int, float | None], dusuk_iyi: bool = False) -> dict[int, float]:
    """Değeri olanlar 0–100 sıra; olmayanlar 35 (bilinmiyor: ortanın biraz altı — kanıt yoksa ödül yok)."""
    var = sorted((v, k) for k, v in degerler.items() if v is not None)
    out = {k: 35.0 for k in degerler}
    n = len(var)
    # 23 Kas (Neon denetimi, doğrulandı): eşit değerler trader_id sırasıyla diziliyordu (yeni eklenen trader aynı değerle daha
    # yüksek sıra alıyordu). Eşit değerler ORTALAMA sırayı paylaşır.
    i = 0
    while i < n:
        j = i
        while j + 1 < n and var[j + 1][0] == var[i][0]:
            j += 1
        p = 100.0 * ((i + j) / 2 + 0.5) / n
        for q in range(i, j + 1):
            out[var[q][1]] = 100.0 - p if dusuk_iyi else p
        i = j + 1
    return out


def siralar(taraf: str, ham: dict[int, dict]) -> dict[str, dict[int, float]]:
    """param -> trader -> yüzdelik sıra (0–100; değeri olmayan 35)."""
    params = SPOT_P if taraf == "spot" else KAL_P
    return {p: yuzdelik({t: h.get(p) for t, h in ham.items()}, p in DUSUK_IYI) for p in params}


def puanla(taraf: str, ham: dict[int, dict], agirlik: dict[str, float],
           sira: dict[str, dict[int, float]] | None = None) -> dict[int, float]:
    """ham: trader -> {param: değer}. Döner: trader -> puan (0–100)."""
    params = SPOT_P if taraf == "spot" else KAL_P
    sira = sira or siralar(taraf, ham)
    toplam_w = sum(max(0.0, agirlik.get(p, 0)) for p in params) or 1.0
    out = {}
    for t in ham:
        out[t] = sum(sira[p][t] * max(0.0, agirlik.get(p, 0)) for p in params) / toplam_w
    return out


def esik_ayarla(puanlar: list[float], hedef: int, esik: float, mn: float, mx: float) -> float:
    """Aday kadro hedefe (≤100) yakın kalsın diye eşiği yumuşak kaydır (tur başı en çok 2 puan)."""
    n = sum(1 for p in puanlar if p >= esik)
    if n > hedef:
        esik += min(2.0, (n - hedef) / 20)
    elif n < hedef * 0.6:
        esik -= min(2.0, (hedef * 0.6 - n) / 20)
    return max(mn, min(mx, esik))
