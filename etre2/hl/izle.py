"""Kaldıraç izleyicisi: izlenen Hyperliquid trader'larının pozisyon değişimlerini olaya çevirir.

Katmanlar: oda -> her oda_poll_sn (+ ilk 10'u WS userFills ile anında tetiklenir) · aday -> aday_poll_sn · lab -> lab_poll_sn.
Olay: {adres, coin, eylem: open|increase|reduce|close|flip, yon, once, sonra, px, kaldirac, ts, kaynak}
İlk görülen pozisyonlar olay üretmez (o an açılmamış; kopyalanmaz), yalnız kayda geçer.
"""
from __future__ import annotations

import asyncio
import logging
import time

from .api import HLWs, hesap_degeri, pozisyonlar

log = logging.getLogger("hl.izle")


class KaldiracIzleyici:
    def __init__(self, ayar, hl, emit, dolum_arsiv=None):
        self.ayar, self.hl, self.emit = ayar, hl, emit
        self.dolum_arsiv = dolum_arsiv
        self.katman: dict[str, str] = {}               # adres -> oda|aday|lab
        self.durum: dict[str, dict] = {}               # adres -> {coin: pozisyon}
        self.hesap: dict[str, float] = {}
        self.son: dict[str, float] = {}
        self.ws = HLWs(self._ws_dolum, self._ws_mid)
        self.say = {"poll": 0, "olay": 0, "hata": 0}
        self._tetik: asyncio.Queue = asyncio.Queue()
        self.mid_cb = None

    def ayarla(self, katman: dict[str, str]):
        self.katman = {a.lower(): k for a, k in katman.items()}
        oda = [a for a, k in self.katman.items() if k == "oda"]
        n = int(self.ayar.get("lab_kaldirac.ws_kisi", 10))
        self.ws.ayarla(oda[:n])

    async def _ws_mid(self, mids: dict):
        out = {}
        for k, v in mids.items():
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                pass
        if out:
            self.hl.mids, self.hl.mids_ts = out, time.time()
            if self.mid_cb:
                await self.mid_cb(out)

    async def _ws_dolum(self, kullanici: str, dolumlar: list):
        if self.dolum_arsiv:
            self.dolum_arsiv(kullanici, dolumlar)
        if kullanici in self.katman:
            await self._tetik.put(kullanici)

    def _aralik(self, k: str) -> float:
        L = self.ayar["lab_kaldirac"]
        return {"oda": L["oda_poll_sn"], "aday": L["aday_poll_sn"]}.get(k, L["lab_poll_sn"])

    async def calis(self):
        asyncio.create_task(self.ws.calis())
        asyncio.create_task(self._tetik_dongu())
        while True:
            now = time.time()
            sira = sorted(((self.son.get(a, 0) + self._aralik(k), a) for a, k in self.katman.items()))
            yapildi = 0
            for zaman, a in sira:
                if zaman > now:
                    break
                await self.oku(a, "poll")
                yapildi += 1
                if yapildi >= 40:
                    break
            await asyncio.sleep(0.5 if yapildi else 2.0)

    async def _tetik_dongu(self):
        while True:
            a = await self._tetik.get()
            await asyncio.sleep(0.3)
            await self.oku(a, "ws")

    async def oku(self, a: str, kaynak: str):
        self.son[a] = time.time()
        try:
            st = await self.hl.durum(a)
        except Exception:  # noqa: BLE001
            self.say["hata"] += 1
            return
        self.say["poll"] += 1
        yeni = pozisyonlar(st)
        self.hesap[a] = hesap_degeri(st)
        eski = self.durum.get(a)
        self.durum[a] = yeni
        if eski is None:
            return                                      # ilk görüş: olay yok
        ts = time.time()
        for coin in set(eski) | set(yeni):
            o, s = eski.get(coin), yeni.get(coin)
            o_sz = o["szi"] if o else 0.0
            s_sz = s["szi"] if s else 0.0
            if abs(o_sz - s_sz) <= 1e-12:
                continue
            px = self.hl.mids.get(coin) or (s or o or {}).get("giris")
            if o_sz == 0:
                eylem = "open"
            elif s_sz == 0:
                eylem = "close"
            elif (o_sz > 0) != (s_sz > 0):
                eylem = "flip"
            elif abs(s_sz) > abs(o_sz):
                eylem = "increase"
            else:
                eylem = "reduce"
            yon = "long" if (s_sz if s_sz else o_sz) > 0 else "short"
            if eylem == "flip":
                yon = "long" if s_sz > 0 else "short"
            self.say["olay"] += 1
            await self.emit({"adres": a, "coin": coin, "eylem": eylem, "yon": yon, "once": o_sz, "sonra": s_sz,
                             "px": px, "giris": (s or {}).get("giris"), "kaldirac": (s or o or {}).get("kaldirac") or 1,
                             "hesap": self.hesap.get(a), "ts": ts, "kaynak": f"hl-{kaynak}", "katman": self.katman.get(a)})

    def durum_ozet(self) -> dict:
        from collections import Counter
        return {"izlenen": len(self.katman), "katman": dict(Counter(self.katman.values())), "ws_bagli": self.ws.bagli,
                "ws_kisi": len(self.ws.kullanicilar), "agirlik_dk": self.hl.dk_agirlik, **self.say}
