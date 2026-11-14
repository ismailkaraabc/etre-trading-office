"""KALDIRAÇ TREND (5 Kas, kullanıcı: "kâr edeceğini düşündüğün sistemi kur") — trader takibi yerine büyük coinlerde günlük yön:
fiyat 7/14/30 gün öncesine göre çoğunluk hangi yöndeyse o yönde pozisyon tutulur, yön değişince çevrilir. Toplam brüt maruziyet
kasa kadar (coin başına kasa/n), stop yok (likidasyon dışında), hedef günde bir hesaplanır.

Kanıt (araclar/trend_geriye.py, HL 1 sa mum + funding, 176 gün, ücret %0,055/yön): +%22 Sharpe 1,25 en kötü düşüş −%23, 7/14/30 gün
ayrı ayrı da artı (+%29 / +%15 / +%18). Zayıf yan: kârın çoğu Ağustos'tan (+%25), son üçte bir yatay; yeniden dengeleme saati
sonucu −%6..+%31 oynatıyor. Uzlaşı aynı dönemde 30 gün dolumla sınandı (n173, işlem başına +%0,1) -> yalnız lab'da kaldı."""
from __future__ import annotations

import json
import logging
import time

log = logging.getLogger("kaldirac.trend")

SAAT_MS = 3_600_000


def yon_hesapla(mumlar: list[dict], son_fiyat: float, gunler: list[int], simdi_ms: int) -> str | None:
    """Saatlik mumlardan yön: şimdiki fiyat her gün sayısı için o kadar gün önceki kapanışla kıyaslanır, çoğunluk (eşitlikte yok)."""
    kapanis = sorted((int(x["t"]), float(x["c"])) for x in mumlar)
    oy = 0
    for g in gunler:
        hedef = simdi_ms - int(g) * 24 * SAAT_MS
        eski = [c for t, c in kapanis if t <= hedef]
        if not eski:
            return None                      # geçmiş eksik: bu coin için karar verilmez
        oy += 1 if son_fiyat > eski[-1] else -1 if son_fiyat < eski[-1] else 0
    return "long" if oy > 0 else "short" if oy < 0 else None


class Trend:
    def __init__(self, m):
        self.m = m

    def _hedef(self) -> dict:
        try:
            return json.loads(self.m.db.meta("trend_hedef") or "{}")
        except (TypeError, ValueError):
            return {}

    async def hesapla(self) -> dict:
        """Coin -> yön. Mum okunamayan coin o gün atlanır: eski hedefi korunur."""
        k = self.m.ayar["kaldirac"]
        now_ms = int(time.time() * 1000)
        gunler = [int(g) for g in k["trend_gunler"]]
        eski = self._hedef().get("yon") or {}
        yon = {}
        for coin in k["trend_coinler"]:
            mid = await self.m.hl.mid(coin)
            ham = await self.m.hl.mumlar(coin, "1h", now_ms - (max(gunler) + 2) * 24 * SAAT_MS, now_ms)
            y = yon_hesapla(ham, mid, gunler, now_ms) if mid else None
            if y or coin in eski:
                yon[coin] = y or eski[coin]
        return yon

    async def tur(self):
        """5 dk'da bir: yeni günse hedefi hesaplar, her turda açık pozisyonları hedefe eşitler (yeniden başlatmaya dayanıklı)."""
        k = self.m.ayar["kaldirac"]
        if not k.get("trend_ana") or self.m.ayar.get("genel.durdur_kaldirac"):
            return
        h = self._hedef()
        gun = time.strftime("%Y-%m-%d", time.gmtime())
        if h.get("gun") != gun:
            yon = await self.hesapla()
            if not yon:
                return
            degisen = {c: y for c, y in yon.items() if (h.get("yon") or {}).get(c) != y}
            h = {"gun": gun, "yon": yon}
            self.m.db.meta_yaz("trend_hedef", json.dumps(h))
            log.info("trend hedefi %s: %s", gun, yon)
            if degisen:
                self.m.db.olay("sistem", "Trend yönü: " + " · ".join(f"{c} {y}" for c, y in degisen.items()), taraf="kaldirac", onem=2)
        await self.esitle(h.get("yon") or {})

    def _acik(self) -> dict:
        return {p["varlik"]: p for p in self.m.kal_masa.acik() if json.loads(p["durum_json"] or "{}").get("trend")}

    async def esitle(self, yon: dict):
        masa = self.m.kal_masa
        for coin, p in self._acik().items():
            if yon.get(coin) != p["yon"]:
                await masa._kapat(p, 1.0, "trend_don")
                masa.cikis_ts.pop((0, coin), None)   # yön çevirme: 5 dk tekrar giriş beklemesi burada anlamsız
        kalan = self._acik()
        for coin, y in yon.items():
            if coin not in kalan:
                await masa.trend_ac(coin, y, len(yon))
