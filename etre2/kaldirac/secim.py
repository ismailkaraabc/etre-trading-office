"""KALDIRAÇ SEÇİMLİ KOPYA (6 Kas, kullanıcı: "insanların işlemlerini kopyalayacak, kapatacak, kâr ettirecek yeni yön") — son 14 günde
kapattığı işlemleri kopya fiyatıyla ortalama >%0,5 getiren, ≥5 işlemli, medyan tutuşu ≥15 dk trader'ların hacmi yüksek altcoin
açılışları kopyalanır; yalnız trader kapatınca çıkılır (stop yok, her stop seviyesi sonucu düşürdü), en çok 7 gün.

Kanıt (34 gün, 2,1 M dolum): piyasa −%26 düştü; piyasa etkisi çıkınca büyük coinler −%0,17 (t −3,5), altcoin + bu seçim +%0,26 n1456
(iki yarıda artı). Gerçek gecikmeli lab ile eşleşmiş 664 işlem: ham +%0,30, piyasasız +%0,10. Kapanış gecikmesi kâr yemiyor (lab +%0,19,
trader +%0,20); yıkıcı olan likidasyon (5x'te 313 adet) -> kaldıraç en çok 2x. Long −%1,0 / short +%1,5: bu dönem düşüş olduğu için,
net yön sınırı (secim_net) kasanın tek yöne yığılmasını engeller. Kanıt zayıf (t≈1): 7 gün / 60 kapanışta toplam ≤ 0 ise kapatılır."""
from __future__ import annotations

import logging
import statistics as st
import time

from ..trader import IZLENIR

log = logging.getLogger("kaldirac.secim")

MALIYET = 0.0011             # 2× taker + makas
FUNDING_SA = 0.0000125       # taban funding: long öder
YONLER = ("Open Long", "Open Short", "Close Long", "Close Short", "Long > Short", "Short > Long")


def turlar(satirlar: list[tuple]) -> list[dict]:
    """Tek cüzdanın dolumları (ts_ms, tid, coin, px, sz, yon, start_pos) -> kapanmış işlem turları. Pozisyon durumu dolumun kendi
    start_pos'undan okunur: arşivde eksik dolum olsa da tur sınırı kaymaz; ortasından yakalanan tur sayılmaz."""
    coin: dict[str, list] = {}
    for r in satirlar:
        coin.setdefault(r[2], []).append(r)
    out = []
    for c, L in coin.items():
        L.sort(key=lambda r: (r[0], int(r[1])))
        tur = None
        for ts, _, _, px, sz, yon, sp in L:
            sz = sz if yon == "B" else -sz
            sp = sp or 0.0
            if abs(sp) < 1e-9 or abs(sp) <= 1e-4 * abs(sz):
                tur = {"c": c, "t0": ts, "d": 1 if sz > 0 else -1, "p0": px, "xn": 0.0, "xs": 0.0}
                continue
            if tur is None:
                continue
            if sp * tur["d"] < 0:
                tur = None
                continue
            if sz * tur["d"] < 0:
                k = min(abs(sz), abs(sp))
                tur["xn"] += k * px
                tur["xs"] += k
                son = sp + sz
                if abs(son) <= 1e-5 * abs(sp) or son * tur["d"] < 0:
                    h = (ts - tur["t0"]) / 3_600_000
                    r = tur["d"] * (tur["xn"] / tur["xs"] / tur["p0"] - 1) - MALIYET - tur["d"] * FUNDING_SA * h
                    out.append({"c": c, "t1": ts, "h": h, "r": r})
                    tur = None
    return out


def uygun_trader(T: list[dict], n: int, hold_sa: float, ort: float) -> bool:
    if len(T) < n:
        return False
    return (st.median(x["h"] for x in T) >= hold_sa
            and st.fmean(max(-0.1, min(0.1, x["r"])) for x in T) > ort)


class Secim:
    def __init__(self, m):
        self.m = m
        self.secilen: set[str] = set()
        self.coinler: set[str] = set()
        self.ts = 0.0

    def uygun(self, t: dict, coin: str) -> bool:
        return (t.get("kimlik") or "").lower() in self.secilen and coin in self.coinler

    def hesapla(self) -> tuple[set, int]:
        k = self.m.ayar["kaldirac"]
        bas = int((time.time() - float(k["secim_gun"]) * 86400) * 1000)
        adres = [t["kimlik"].lower() for t in self.m.kayit.liste("kaldirac", IZLENIR) if t.get("kimlik")]
        c = self.m.arsiv.thread(ro=True)
        sec = set()
        try:
            yer = ",".join("?" * len(YONLER))
            for a in adres:
                r = c.execute(f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND dir IN ({yer})"
                              " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%'", (a, bas, *YONLER)).fetchall()
                if uygun_trader(turlar([tuple(x) for x in r]), int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]),
                                float(k["secim_min_ort"])):
                    sec.add(a)
        finally:
            c.close()
        return sec, len(adres)

    def coin_guncelle(self):
        k = self.m.ayar["kaldirac"]
        sira = sorted(((float(d.get("hacim") or 0), c) for c, d in (self.m.hl_meta or {}).items() if ":" not in c), reverse=True)
        haric = set(k["secim_haric"])
        self.coinler = {c for _, c in sira[: int(k["secim_coin_n"])]} - haric

    async def tur(self):
        import asyncio
        if not self.m.ayar.get("kaldirac.secim_ana"):
            return
        self.secilen, n = await asyncio.to_thread(self.hesapla)
        self.coin_guncelle()
        self.ts = time.time()
        log.info("seçimli kopya: %d/%d trader, %d coin", len(self.secilen), n, len(self.coinler))
