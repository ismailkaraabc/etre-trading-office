"""Hyperliquid liderlik tablosu işleyicisi — AYRI SÜREÇTE çalışır (`python -m etre2.hl.lider <çıktı.json>`).

Tablo ~40 MB JSON (~47 bin cüzdan); ana süreçte açmak ~300 MB anlık bellek demek. Burada indirilir, süzülür,
yalnız aday olabilecek ilk N satır küçük bir JSON'a yazılır ve süreç kapanır (bellek işletim sistemine döner).
"""
from __future__ import annotations

import json
import math
import sys

import httpx

from . import LIDER


def satir(r: dict) -> dict:
    out = {"adres": (r.get("ethAddress") or "").lower(), "ad": r.get("displayName"),
           "hesap": float(r.get("accountValue") or 0)}
    for pencere, d in r.get("windowPerformances") or []:
        out[pencere] = {"pnl": float(d.get("pnl") or 0), "roi": float(d.get("roi") or 0), "vlm": float(d.get("vlm") or 0)}
    return out


def _indir():
    """~40 MB tablo; Hyperliquid sunucusu indirme ortasında bağlantıyı zaman zaman keser (WinError 10054): 3 deneme."""
    import time
    for i in range(3):
        try:
            r = httpx.get(LIDER, timeout=180)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError):
            if i == 2:
                raise
            time.sleep(10 * (i + 1))


def isle(min_hesap: float = 5000, n: int = 1500) -> list[dict]:
    ham = _indir()
    rows = ham.get("leaderboardRows") if isinstance(ham, dict) else ham
    del ham
    out = []
    for x in rows or []:
        s = satir(x)
        ay, hafta = s.get("month") or {}, s.get("week") or {}
        gun, tum = s.get("day") or {}, s.get("allTime") or {}
        # tutarlılık (22 Eki): ay VE tüm zaman kârda, hafta zararda değil. Eski sıra (ay/hafta ROI) kısa vadeli
        # şanslı patlamayı (küçük hesap, tek büyük işlem) öne çıkarıyordu; 3.028 her pencerede kârlı hesap geride kalıyordu
        if (s["hesap"] < min_hesap or ay.get("pnl", 0) <= 0 or ay.get("vlm", 0) <= 0 or tum.get("pnl", 0) <= 0
                or hafta.get("pnl", 0) < 0):
            continue
        # hacim/hesap oranı çok yüksek = piyasa yapıcı / HFT (kopyalanamaz)
        devir = ay.get("vlm", 0) / max(1.0, s["hesap"])
        if devir > 400:
            continue
        s["devir"] = round(devir, 1)
        # her pencere tavanlı (tek pencere sırayı tek başına belirlemesin) + kârlı pencere sayısı
        kar_pencere = sum(1 for d in (gun, hafta, ay, tum) if d.get("pnl", 0) > 0)
        # genç hesap: tüm zaman hacmi ≈ aylık hacim -> geçmişi bir aydan kısa; "tüm zaman" kanıt sayılmaz
        genc = tum.get("vlm", 0) <= ay.get("vlm", 0) * 1.2
        s["genc"] = genc
        s["skor0"] = (0.35 * min(ay.get("roi", 0), 1.0) + (0 if genc else 0.30 * min(tum.get("roi", 0), 3.0) / 3)
                      + 0.20 * min(hafta.get("roi", 0) * 4, 1.0) + 0.15 * kar_pencere / 4
                      + 0.01 * math.log10(max(10.0, tum.get("pnl", 0))))     # eşitlikte büyük kâr önde
        if genc:
            s["skor0"] *= 0.5                     # tek şanslı ay, uzun geçmişli tutarlı hesabın önüne geçmesin
        out.append(s)
    out.sort(key=lambda s: -s["skor0"])
    return out[:n]


if __name__ == "__main__":
    hedef = sys.argv[1]
    mh = float(sys.argv[2]) if len(sys.argv) > 2 else 5000
    sonuc = isle(mh)
    with open(hedef, "w", encoding="utf-8") as f:
        json.dump(sonuc, f)
    print(len(sonuc))
