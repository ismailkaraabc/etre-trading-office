"""Şans mı, beceri mi? — seçim yanlılığını hesaba katan istatistikler (28 Kas; bağımlılık yok, yalnız standart kitaplık).

Kaynak: Bailey & López de Prado, "The Sharpe Ratio Efficient Frontier" (2012) ve "The Deflated Sharpe Ratio" (2014).
Fikir (evidence-deflator, purgedcv, skill-backtest-overfit depolarından): bir sonucu N adayın arasından EN İYİ diye seçtiysek,
"sıfırdan büyük mü?" diye değil "N adayın en iyisinden beklenen şans eseri değerden büyük mü?" diye sormak gerekir.

Hepsi İŞLEM BAŞINA getiri dizisiyle çalışır (yıllıklandırma yok): SR = ortalama / standart sapma.
"""
from __future__ import annotations

import math
from statistics import NormalDist, fmean, pstdev, stdev

_N = NormalDist()
EULER = 0.5772156649015329


def sharpe(r: list[float]) -> float:
    """İşlem başına Sharpe (ortalama / örneklem standart sapması). Yetersiz veri ya da sıfır oynaklıkta 0."""
    if len(r) < 2:
        return 0.0
    s = stdev(r)
    return fmean(r) / s if s > 0 else 0.0


def carpiklik_basiklik(r: list[float]) -> tuple[float, float]:
    """(çarpıklık γ3, basıklık γ4; normal dağılımda 0 ve 3)."""
    n = len(r)
    if n < 3:
        return 0.0, 3.0
    m, s = fmean(r), pstdev(r)
    if s <= 0:
        return 0.0, 3.0
    return sum((x - m) ** 3 for x in r) / n / s ** 3, sum((x - m) ** 4 for x in r) / n / s ** 4


def psr(r: list[float], sr_esik: float = 0.0) -> float:
    """Olasılıksal Sharpe: gerçek SR'nin `sr_esik`ten büyük olma olasılığı (0–1). Çarpıklık ve kalın kuyruk hesaba katılır."""
    n = len(r)
    if n < 3:
        return 0.5
    sr = sharpe(r)
    g3, g4 = carpiklik_basiklik(r)
    payda = 1 - g3 * sr + (g4 - 1) / 4 * sr * sr
    if payda <= 0:
        return 0.5
    return _N.cdf((sr - sr_esik) * math.sqrt(n - 1) / math.sqrt(payda))


def beklenen_en_iyi_sr(n_aday: int, sr_varyans: float) -> float:
    """Gerçek becerisi SIFIR olan n_aday adayın en iyisinden şans eseri beklenen SR (adaylar arası SR varyansı verilir)."""
    if n_aday < 2 or sr_varyans <= 0:
        return 0.0
    return math.sqrt(sr_varyans) * ((1 - EULER) * _N.inv_cdf(1 - 1 / n_aday) + EULER * _N.inv_cdf(1 - 1 / (n_aday * math.e)))


def dsr(r: list[float], n_aday: int, sr_varyans: float) -> float:
    """Söndürülmüş (deflated) Sharpe: bu dizi n_aday arasından en iyi diye seçildiyse, gerçek SR'nin şans beklentisini
    aşma olasılığı. 0,95 üstü 'şansla açıklanamaz' sayılır."""
    return psr(r, beklenen_en_iyi_sr(n_aday, sr_varyans))


def en_kisa_gecmis(r: list[float], sr_esik: float = 0.0, guven: float = 0.95) -> float:
    """Gözlenen SR'nin `sr_esik`i `guven` olasılıkla aştığını söyleyebilmek için gereken en az işlem sayısı (inf = hiç)."""
    sr = sharpe(r)
    if sr <= sr_esik:
        return math.inf
    g3, g4 = carpiklik_basiklik(r)
    return 1 + (1 - g3 * sr + (g4 - 1) / 4 * sr * sr) * (_N.inv_cdf(guven) / (sr - sr_esik)) ** 2


def sidak(p: float, n_aday: int) -> float:
    """Tek adayın p değeri -> n_aday aday denenmişken en az birinin bu kadar iyi görünme olasılığı."""
    return 1 - (1 - min(max(p, 0.0), 1.0)) ** max(1, n_aday)


def bh_gecen(p: list[float], q: float = 0.10) -> int:
    """Benjamini–Hochberg: yanlış keşif oranı q ile 'gerçek' sayılabilecek aday sayısı."""
    s = sorted(p)
    k = 0
    for i, x in enumerate(s, 1):
        if x <= q * i / len(s):
            k = i
    return k
