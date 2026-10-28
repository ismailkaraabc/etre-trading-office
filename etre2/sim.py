"""Gerçeğe birebir simülasyon dolum modeli — v1'in 353 gerçek işleminden ve 93 bin teklif/orta fiyat ölçümünden.

Ana defter (sim modunda) her giriş ve çıkışta GERÇEK Jupiter teklifi alır (gerçek mod ne yapıyorsa o); teklifin üstüne
gerçek işlemlerde ölçülen yürütme sapması (gönderim -> onay arasındaki fiyat kayması) ve gerçek ücret dağılımı eklenir.
Teklif alınamazsa (istek sınırı) orta fiyat + likiditeye göre maliyet tablosu kullanılır.
Lab gölgesi teklif almaz (500 trader'a Jupiter yetmez): orta fiyat + aynı likidite tablosu + akış gecikmesi.

Kalibrasyon (`veri/kalibrasyon.json`, v1 göçünde üretilir; ajanlar v2 gerçek işlemleriyle günceller):
  alim_sapma   : gerçek dolum / karar anı teklifi − 1 (%)    — medyan ≈ +0,45, p90 ≈ +4
  satis_sapma  : gerçek gelen / teklif − 1 (%)
  satis_sapma_stop : aynısı yalnız stop satışlarından (kuyruğu daha kalın)
  ucret_sol    : işlem başı ağ + öncelik ücreti (SOL)        — medyan ≈ 0,00003
  likidite     : likidite bandı -> tek yön maliyet (%)       — <10k 1,9 · 10–30k 1,45 · 30–100k 0,75 · 100k–1M 0,5 · >1M 0,15
"""
from __future__ import annotations

import json
import random
from bisect import bisect_right

from . import VERI

DOSYA = VERI / "kalibrasyon.json"
VARSAYILAN = {
    "alim_sapma": [-1.5, -0.6, -0.2, 0.0, 0.2, 0.35, 0.45, 0.7, 1.2, 2.2, 4.0, 6.5],
    "satis_sapma": [-4.0, -1.5, -0.6, -0.3, -0.1, 0.0, 0.0, 0.1, 0.2, 0.3],
    "ucret_sol": [0.000012, 0.000015, 0.00002, 0.00003, 0.00005, 0.00008, 0.00012, 0.0002],
    "likidite": [[10000, 1.9], [30000, 1.45], [100000, 0.75], [1000000, 0.5], [1e18, 0.15]],
    "kira_sol": 0.00203928,
    "kapatma_ucret_sol": 0.000005,
    "bahsis_sol": 0.00001,
    "hl_taker_pct": 0.045,
    "hl_makas_bps": {"varsayilan": 2.0},
    "kaynak": "varsayılan (v1 ölçümleri)",
}


class Kalibrasyon:
    def __init__(self):
        self.d = dict(VARSAYILAN)
        try:
            if DOSYA.exists():
                self.d.update(json.loads(DOSYA.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass

    def kaydet(self):
        DOSYA.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding="utf-8")

    def ornek(self, ad: str, rng: random.Random) -> float:
        xs = self.d.get(ad) or [0.0]
        return float(rng.choice(xs))

    def lik_maliyet(self, likidite: float | None) -> float:
        """Tek yön maliyet (oran)."""
        tablo = self.d["likidite"]
        if not likidite or likidite <= 0:
            return tablo[0][1] / 100
        esik = [t[0] for t in tablo]
        i = min(bisect_right(esik, likidite), len(tablo) - 1)
        return tablo[i][1] / 100


class Dolum:
    """Simülasyon dolumları. rng pozisyon kimliğiyle tohumlanır: aynı pozisyon yeniden hesaplanırsa aynı sonuç."""

    def __init__(self, kal: Kalibrasyon | None = None):
        self.kal = kal or Kalibrasyon()

    def rng(self, tohum) -> random.Random:
        import zlib
        return random.Random(zlib.crc32(str(tohum).encode()))

    # ---- spot ana defter (teklif var)
    def spot_alim(self, sol: float, teklif_token: float, tohum) -> dict:
        r = self.rng(("a", tohum))
        sapma = self.kal.ornek("alim_sapma", r) / 100
        token = teklif_token / (1 + sapma)
        ucret = self.kal.ornek("ucret_sol", r) + self.kal.d["bahsis_sol"]
        return {"token": token, "ucret": ucret, "kira": self.kal.d["kira_sol"], "sapma": sapma}

    def spot_satim(self, teklif_sol: float, tohum, son: bool, neden: str | None = None) -> dict:
        r = self.rng(("s", tohum))
        # stop satışları düşen fiyata gider: v1'de dağılımın kuyruğu çok daha kalın (p10 −%10,6 vs genel −%4,3)
        anahtar = "satis_sapma_stop" if neden == "stop" and self.kal.d.get("satis_sapma_stop") else "satis_sapma"
        sapma = self.kal.ornek(anahtar, r) / 100
        ucret = self.kal.ornek("ucret_sol", r) + self.kal.d["bahsis_sol"]
        if son:
            ucret += self.kal.d["kapatma_ucret_sol"]
        return {"sol": max(0.0, teklif_sol * (1 + sapma)), "ucret": ucret, "sapma": sapma}

    # ---- teklif yok (yedek) ya da lab
    def spot_orta_alim(self, sol: float, fiyat_usd: float, sol_usd: float, likidite: float | None, tohum) -> dict:
        r = self.rng(("ao", tohum))
        m = self.kal.lik_maliyet(likidite) + max(0.0, self.kal.ornek("alim_sapma", r) / 100)
        token = sol * sol_usd / fiyat_usd / (1 + m)
        return {"token": token, "ucret": self.kal.ornek("ucret_sol", r) + self.kal.d["bahsis_sol"],
                "kira": self.kal.d["kira_sol"], "sapma": m}

    def spot_orta_satim(self, token: float, fiyat_usd: float, sol_usd: float, likidite: float | None, tohum,
                        son: bool) -> dict:
        r = self.rng(("so", tohum))
        m = self.kal.lik_maliyet(likidite)
        ucret = self.kal.ornek("ucret_sol", r) + self.kal.d["bahsis_sol"] + (self.kal.d["kapatma_ucret_sol"] if son else 0)
        return {"sol": max(0.0, token * fiyat_usd / sol_usd * (1 - m)), "ucret": ucret, "sapma": -m}

    def lab_maliyet(self, likidite: float | None) -> float:
        """Lab gölgesi gidiş-dönüş maliyeti (oran): iki yön likidite + ücretlerin ~0,05 SOL işlemdeki payı."""
        return 2 * self.kal.lik_maliyet(likidite) + 0.004

    # ---- kaldıraç
    def hl_dolum(self, mid: float, alis: bool, notional: float, coin: str, tohum, defter: dict | None = None) -> dict:
        """mid ± (makas/2 + derinlik etkisi) ; ücret = notional × taker."""
        r = self.rng(("h", tohum))
        mk = self.kal.d["hl_makas_bps"]
        bps = float(mk.get(coin, mk.get("varsayilan", 2.0)))
        etki = 0.0
        if defter:
            derin = defter.get("alis_derinlik" if alis else "satis_derinlik") or 0
            if derin > 0:
                etki = min(0.01, notional / derin * 0.002)
        kayma = (bps / 2 / 1e4) + etki + abs(r.gauss(0, 0.0002))
        px = mid * (1 + kayma) if alis else mid * (1 - kayma)
        return {"fiyat": px, "ucret": notional * self.kal.d["hl_taker_pct"] / 100, "kayma": kayma}


def hl_likidasyon(giris: float, kaldirac: float, long: bool, maks_kaldirac: int) -> float:
    """İzole teminat likidasyon fiyatı (yaklaşık, HL: bakım teminatı = başlangıç teminatının yarısı @ maks kaldıraç)."""
    mm = 1.0 / (2.0 * max(1, maks_kaldirac))
    if long:
        return giris * (1 - 1.0 / kaldirac + mm)
    return giris * (1 + 1.0 / kaldirac - mm)
