"""Hyperliquid veri istemcisi (anahtarsız): info uç noktası (ağırlık bütçeli) + WebSocket (allMids, userFills).

Resmi sınırlar (docs, 19 Ekim 2026 doğrulandı): IP başına 1200 ağırlık/dk; clearinghouseState/allMids/l2Book 2,
diğer info 20 (+ liste uzunluğuna göre ek); WS: 10 bağlantı, 1000 abonelik, en çok 10 benzersiz kullanıcı.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque

import httpx

from . import INFO, WS

log = logging.getLogger("hl")
MID_BAYAT_SN = 120      # orta fiyatlar bu kadar eskiyse mid() None döner (karar verilmez)
AGIRLIK = {"l2Book": 2, "allMids": 2, "clearinghouseState": 2, "orderStatus": 2, "spotClearinghouseState": 2}
ONCELIK_EK = 250        # 12 Ara: gerçek para okumaları (kendi hesabımız, trend mumları) gölge yoklamalarının doldurduğu bütçeyi aşabilir
LISTE = {"userFills": 20, "userFillsByTime": 20, "fundingHistory": 20, "userFunding": 20, "candleSnapshot": 60}


def agirlik(govde: dict, beklenen: int = 0) -> int:
    t = govde.get("type")
    w = AGIRLIK.get(t, 20)
    if t in LISTE:
        w += beklenen // LISTE[t]
    return w


class HL:
    def __init__(self, butce_dk: int = 900):
        self.butce = butce_dk
        self.c = httpx.AsyncClient(timeout=30, headers={"Content-Type": "application/json"})
        self._gonderilen: deque = deque()
        self._kilit = asyncio.Lock()
        self.say = {"istek": 0, "hata": 0, "429": 0}
        self.dk_agirlik = 0
        self.mids: dict[str, float] = {}
        self.mids_ts = 0.0
        # 12 Ara: kendi (gerçek para) adreslerimiz -> bu adresle yapılan her info çağrısı ONCELIK_EK ile öne geçer. Önceden
        # açık emir / hesap okumaları trader yoklamalarıyla aynı 900/dk kuyruğunda bekliyordu (yedek stop turu 25–37 sn, 48× 429).
        self.oncelik = lambda: ()
        self.say["oncelik"] = 0

    async def _sira(self, w: int, ek: int = 0):
        """ek (13 Kas): öncelikli okumalar (WS/trades tetiği) bütçenin bu kadar üstüne çıkabilir (HL sınırı 1200/dk; yoklamalar
        900'ü sık doldurduğundan tetik okumaları sıraya giriyor ya da atlanıyordu)."""
        while True:
            async with self._kilit:
                now = time.monotonic()
                while self._gonderilen and self._gonderilen[0][0] <= now - 60:
                    self._gonderilen.popleft()
                kul = sum(x[1] for x in self._gonderilen)
                if kul + w <= self.butce + ek:
                    self._gonderilen.append((now, w))
                    self.dk_agirlik = kul + w
                    return
                bek = max(0.2, (self._gonderilen[0][0] if self._gonderilen else now) + 60 - now)
            await asyncio.sleep(min(bek, 3.0))

    async def info(self, govde: dict, beklenen: int = 0, tries: int = 3, ek: int = 0):
        if not ek:
            try:
                if str(govde.get("user") or "").lower() in self.oncelik():
                    ek = ONCELIK_EK
            except Exception:  # noqa: BLE001
                pass
        if ek:
            self.say["oncelik"] += 1
        await self._sira(agirlik(govde, beklenen), ek)
        son = None
        for i in range(tries):
            self.say["istek"] += 1
            try:
                r = await self.c.post(INFO, content=json.dumps(govde))
            except httpx.HTTPError as e:
                son = type(e).__name__
                await asyncio.sleep(1 + i)
                continue
            if r.status_code == 429:
                self.say["429"] += 1
                await asyncio.sleep(3 + 3 * i)
                continue
            if r.status_code != 200:
                son = f"HTTP {r.status_code}"
                await asyncio.sleep(1 + i)
                continue
            try:
                return r.json()
            except ValueError:
                son = "json"
        self.say["hata"] += 1
        raise RuntimeError(f"HL {govde.get('type')}: {son}")

    async def meta(self, dex: str | None = None):
        m = await self.info({"type": "metaAndAssetCtxs", "dex": dex} if dex else {"type": "metaAndAssetCtxs"})
        return m[0]["universe"], m[1]

    async def tum_mid(self) -> dict[str, float]:
        m = await self.info({"type": "allMids"})
        out = {}
        for k, v in (m or {}).items():
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                pass
        if out:
            self.mids, self.mids_ts = out, time.time()
        return out

    async def mid(self, coin: str) -> float | None:
        if time.time() - self.mids_ts > 30:
            try:
                await self.tum_mid()
            except Exception:  # noqa: BLE001
                pass
        if time.time() - self.mids_ts > MID_BAYAT_SN:
            return None          # 24 Eki: WS ve REST ikisi de düşükken dakikalarca eski fiyatla stop/giriş kararı verilmesin
        return self.mids.get(coin)

    async def l2(self, coin: str) -> dict:
        return await self.info({"type": "l2Book", "coin": coin})

    async def durum(self, kullanici: str, dex: str | None = None, ek: int = 0) -> dict:
        g = {"type": "clearinghouseState", "user": kullanici}
        if dex:
            g["dex"] = dex
        return await self.info(g, ek=ek)

    async def dolumlar(self, kullanici: str, bas_ms: int, son_ms: int | None = None) -> list[dict]:
        g = {"type": "userFillsByTime", "user": kullanici, "startTime": int(bas_ms)}
        if son_ms:
            g["endTime"] = int(son_ms)
        return await self.info(g, 200) or []

    async def portfoy(self, kullanici: str) -> dict:
        p = await self.info({"type": "portfolio", "user": kullanici})
        return dict(p) if isinstance(p, list) else (p or {})

    async def mumlar(self, coin: str, aralik: str, bas_ms: int, son_ms: int | None = None, ek: int = 0) -> list[dict]:
        return await self.info({"type": "candleSnapshot", "req": {
            "coin": coin, "interval": aralik, "startTime": int(bas_ms),
            "endTime": int(son_ms or time.time() * 1000)}}, 300, ek=ek) or []

    async def kapat(self):
        await self.c.aclose()


def durum_gecerli(durum) -> bool:
    """3 Ara: clearinghouseState yanıtı gerçekten bir hesap durumu mu. HTTP 200 ile boş / bozuk gövde ({} , null, hata metni)
    gelirse pozisyonlar() boş sözlük döndürür: izleyici bunu "trader her şeyi kapattı" diye okuyup bütün kopyaları kapatır,
    sonraki sağlam okumada da duran pozisyonların hepsini yeni açılış sanırdı. Kendi hesabımızın okumalarında bu denetim
    11–12 Kas'tan beri var (kaldirac/masa.py); trader okumalarında yoktu."""
    return isinstance(durum, dict) and isinstance(durum.get("assetPositions"), list)


def pozisyonlar(durum: dict) -> dict[str, dict]:
    """clearinghouseState -> {coin: {szi, giris, kaldirac, deger, likidasyon, upnl, marj}} + '_hesap' değeri."""
    out = {}
    for ap in (durum or {}).get("assetPositions") or []:
        p = ap.get("position") or {}
        try:
            szi = float(p.get("szi") or 0)
        except (TypeError, ValueError):
            continue
        if not szi:
            continue
        lev = p.get("leverage") or {}
        out[p.get("coin")] = {
            "szi": szi, "giris": float(p.get("entryPx") or 0), "kaldirac": float(lev.get("value") or 1),
            "deger": abs(float(p.get("positionValue") or 0)), "likidasyon": float(p.get("liquidationPx") or 0) or None,
            "upnl": float(p.get("unrealizedPnl") or 0), "marj": float(p.get("marginUsed") or 0)}
    return out


def hesap_degeri(durum: dict) -> float:
    try:
        return float(((durum or {}).get("marginSummary") or {}).get("accountValue") or 0)
    except (TypeError, ValueError):
        return 0.0


def dolum_turu(f: dict) -> tuple[str, str]:
    """dir -> (eylem: open|close|flip, yön long|short). 'Open Long', 'Close Short', 'Long > Short'."""
    d = str(f.get("dir") or "")
    if ">" in d:
        return "flip", d.split(">")[1].strip().lower()
    p = d.lower().split()
    if len(p) >= 2:
        return ("open" if p[0] == "open" else "close"), p[1]
    return "open", "long" if f.get("side") == "B" else "short"


def portfoy_dusus(pf: dict, pencere: str = "month") -> float | None:
    hist = ((pf or {}).get(pencere) or {}).get("accountValueHistory") or []
    tepe, dd = 0.0, 0.0
    for _, v in hist:
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        tepe = max(tepe, v)
        if tepe > 0:
            dd = max(dd, 1 - v / tepe)
    return dd if hist else None


class HLWs:
    """allMids + en çok 10 kullanıcının userFills akışı."""

    def __init__(self, dolum_cb, mid_cb=None):
        self.dolum_cb, self.mid_cb = dolum_cb, mid_cb
        self.kullanicilar: list[str] = []
        self.bagli = False
        self.mesaj = 0
        self.kopma = 0
        self._yeniden = asyncio.Event()

    def ayarla(self, kullanicilar: list[str]):
        yeni = [u.lower() for u in kullanicilar][:10]
        if yeni != self.kullanicilar:
            self.kullanicilar = yeni
            self._yeniden.set()

    async def calis(self):
        import websockets
        bekle = 2
        while True:
            try:
                async with websockets.connect(WS, ping_interval=20, ping_timeout=30, max_size=None) as ws:
                    self.bagli = True
                    abone: set = set()

                    async def esitle():
                        if not abone:
                            await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "allMids"}}))
                        # 23 Kas (Neon denetimi, doğrulandı): önce bırak, sonra abone ol — HL bağlantı başına 10 kullanıcı sınırında
                        # yeni abonelik eskisi bırakılmadan gönderilince reddediliyordu.
                        for u in list(abone):
                            if u not in self.kullanicilar and u != "_":
                                await ws.send(json.dumps({"method": "unsubscribe",
                                                          "subscription": {"type": "userFills", "user": u}}))
                                abone.discard(u)
                        for u in self.kullanicilar:
                            if u not in abone:
                                await ws.send(json.dumps({"method": "subscribe",
                                                          "subscription": {"type": "userFills", "user": u}}))
                                abone.add(u)
                                await asyncio.sleep(0.1)
                        abone.add("_")
                    await esitle()
                    self._yeniden.clear()
                    acilis = time.time()
                    while True:
                        if bekle > 2 and time.time() - acilis > 60:
                            bekle = 2                   # 12 Kas: bekleme ancak bağlantı 60 sn ayakta kalınca sıfırlanır
                        if self._yeniden.is_set():
                            self._yeniden.clear()
                            await esitle()
                        try:
                            ham = await asyncio.wait_for(ws.recv(), timeout=2)
                        except asyncio.TimeoutError:
                            continue
                        self.mesaj += 1
                        try:
                            m = json.loads(ham)
                        except ValueError:
                            continue
                        ch = m.get("channel")
                        if ch == "userFills":
                            d = m.get("data") or {}
                            if not d.get("isSnapshot"):
                                await self.dolum_cb(str(d.get("user") or "").lower(), d.get("fills") or [])
                        elif ch == "allMids" and self.mid_cb:
                            await self.mid_cb(((m.get("data") or {}).get("mids")) or {})
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                self.bagli = False
                self.kopma += 1
                log.warning("HL WebSocket koptu (%s), %d sn sonra yeniden", type(e).__name__, bekle)
                await asyncio.sleep(bekle)
                bekle = min(bekle * 2, 60)


class HLIslemWs:
    """13 Kas: bütün perp'lerin herkese açık 'trades' akışı. Her işlem iki tarafın adresini taşır ('users'); izlenen bir adres
    görülünce cb(adres) çağrılır -> izleyici o trader'ı hemen okur. userFills'in 10 kullanıcı sınırı yok; seçimli kopya
    trader'ları (~100) 60 sn'lik yoklama yerine ~1 sn'de görülür. Ölçüm (13 Kas 19:30): 179 perp, ~17 mesaj/sn, ~200 işlem/sn,
    ~55 KB/sn. Abonelik anında gelen eski işlemler (yas_sn'den eski) yok sayılır."""

    def __init__(self, cb, yas_sn: float = 15.0):
        self.cb = cb
        self.yas_sn = yas_sn
        self.coinler: list[str] = []
        self.izlenen: set[str] = set()
        self.tetik_coin: set[str] = set()           # boş değilse yalnız bu coinlerdeki işlemler tetikler
        self.bagli = False
        self.say = {"mesaj": 0, "islem": 0, "eslesen": 0, "kopma": 0}
        self._yeniden = asyncio.Event()

    def ayarla(self, coinler: list[str] | None = None, izlenen: set[str] | None = None, tetik_coin: set[str] | None = None):
        if tetik_coin is not None:
            self.tetik_coin = set(tetik_coin)
        if izlenen is not None:
            self.izlenen = {a.lower() for a in izlenen}
        if coinler is not None:
            yeni = sorted(set(coinler))[:900]               # IP başına 1000 abonelik (userFills/allMids için pay)
            if yeni != self.coinler:
                self.coinler = yeni
                self._yeniden.set()

    def _isle(self, veri: list, simdi_ms: float) -> list[tuple[str, float]]:
        """Bir 'trades' mesajındaki izlenen adresler (sırayla, tekrarsız) ve ilk işlemlerinin zamanı (ms).
        tetik_coin doluysa yalnız o coinler (BTC/ETH gibi hacimli ve seçim dışı coinlerdeki scalper dolumları okuma yakmasın)."""
        out: dict[str, float] = {}
        iz, tc = self.izlenen, self.tetik_coin
        for t in veri:
            self.say["islem"] += 1
            if tc and t.get("coin") not in tc:
                continue
            zaman = float(t.get("time") or 0)
            if simdi_ms - zaman > self.yas_sn * 1000:
                continue
            for u in t.get("users") or ():
                u = str(u).lower()
                if u in iz and u not in out:
                    out[u] = zaman
        return list(out.items())

    async def calis(self):
        import websockets
        bekle = 2
        while True:
            if not self.coinler or not self.izlenen:
                await asyncio.sleep(5)
                continue
            try:
                async with websockets.connect(WS, ping_interval=20, ping_timeout=30, max_size=None) as ws:
                    self.bagli = True
                    abone: set = set()

                    async def esitle():
                        for c in self.coinler:
                            if c not in abone:
                                await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": c}}))
                                abone.add(c)
                        for c in [c for c in abone if c not in self.coinler]:
                            await ws.send(json.dumps({"method": "unsubscribe", "subscription": {"type": "trades", "coin": c}}))
                            abone.discard(c)
                    await esitle()
                    self._yeniden.clear()
                    acilis = time.time()
                    while True:
                        if bekle > 2 and time.time() - acilis > 60:
                            bekle = 2
                        if self._yeniden.is_set():
                            self._yeniden.clear()
                            await esitle()
                        try:
                            ham = await asyncio.wait_for(ws.recv(), timeout=30)
                        except asyncio.TimeoutError:
                            raise ConnectionError("30 sn işlem mesajı yok")
                        self.say["mesaj"] += 1
                        if '"trades"' not in ham[:40]:
                            continue
                        try:
                            m = json.loads(ham)
                        except ValueError:
                            continue
                        if m.get("channel") != "trades":
                            continue
                        for u, zaman in self._isle(m.get("data") or [], time.time() * 1000):
                            self.say["eslesen"] += 1
                            await self.cb(u, zaman)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                self.bagli = False
                self.say["kopma"] += 1
                log.warning("HL işlem akışı koptu (%s), %d sn sonra yeniden", type(e).__name__, bekle)
                await asyncio.sleep(bekle)
                bekle = min(bekle * 2, 60)
