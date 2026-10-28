"""Cüzdan izleyici: logsSubscribe (WebSocket) ile anlık alım/satım yakalama + periyodik denetim.

Katmanlar (bütçe): ana oda -> Helius WS (en hızlı), aday + bir kısım lab -> ikinci sağlayıcı WS.
Her izleyici aynı bağlantıda abonelik ekler/çıkarır (liste değişince yeniden bağlanmaz: v1 dersi).
Kopma sonrası: önce öncelikli cüzdanlar (açık pozisyonu olan trader'lar) hemen denetlenir.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import OrderedDict

from .ayristir import kesin_takas_degil, satis_orani, takas_usd, trader_takas

log = logging.getLogger("izleyici")


class Izleyici:
    STABIL_SN = 60.0
    DENETIM_YENIDEN_SN = 600.0
    GURULTU_DK = 30               # dakikada bundan çok bildirim üreten cüzdan (bot/aşırı aktif) 6 saat dışarıda

    def __init__(self, ad: str, ws_fn, rpc, sol_usd_fn, emit, denetim_sn: float = 900, oncelik_fn=None,
                 abone_paket: int = 20, abone_ara: float = 0.3, denetim_maks: int = 0, db=None, kota_fn=None):
        self.ad, self.ws_fn, self.rpc, self.sol_usd_fn, self.emit = ad, ws_fn, rpc, sol_usd_fn, emit
        self.kota_fn = kota_fn                       # 25 Eki: sağlayıcı kotası dolunca (usage cap / 429) çağrılır
        self.denetim_sn = denetim_sn
        self.denetim_maks = denetim_maks             # 0 = hepsi; >0: periyodik denetimde en çok bu kadar cüzdan
        self.oncelik_fn = oncelik_fn or (lambda: set())
        self.abone_paket, self.abone_ara = abone_paket, abone_ara
        self.cuzdanlar: dict[str, str] = {}
        self.gorulen: OrderedDict = OrderedDict()
        self._yeniden = asyncio.Event()
        self._tekrar: dict[str, int] = {}
        self.bagli = False
        self.abone = 0
        self.kopma = 0
        self.bildirim = 0
        self.takas = {"ws": 0, "denetim": 0}
        self.atlanan = 0
        self.son_denetim = 0.0
        self._denetimde = False
        self._ilk_tarama: set[str] = set()
        self._son_yeniden_denetim = 0.0
        self._adres_say: dict[str, int] = {}
        self._say_ts = time.time()
        self.gurultu: dict[str, float] = {}         # cüzdan -> dışarı alındığı an
        self.gurultu_say: dict[str, int] = {}       # cüzdan -> kaçıncı kez (süre 6 sa × 4^(k−1), en çok 7 gün)
        self.db = db                                 # verilirse liste meta'da kalıcı (yeniden başlatma sıfırlamaz)
        self._gurultu_yukle()
        self._kopar = False                          # gürültülü cüzdan çıktı: bağlantıyı yenile (sunucuda abonelik kalmasın)
        self.sahipsiz = 0                            # eşlemesi olmayan abonelikten gelen bildirim
        self._sira_kilit: dict[str, asyncio.Lock] = {}   # cüzdan -> işlem sırası kilidi

    def gurultu_suresi(self, a: str) -> float:
        return min(7 * 86400, 6 * 3600 * 4 ** max(0, self.gurultu_say.get(a, 1) - 1))

    def _gurultu_yukle(self):
        if not self.db:
            return
        try:
            v = self.db.meta(f"gurultu_{self.ad}") or {}
            self.gurultu = {a: float(x[0]) for a, x in v.items()}
            self.gurultu_say = {a: int(x[1]) for a, x in v.items()}
        except Exception:  # noqa: BLE001
            log.exception("%s gürültü listesi okunamadı", self.ad)

    def _gurultu_kaydet(self):
        if self.db:
            try:
                self.db.meta_yaz(f"gurultu_{self.ad}", {a: [t, self.gurultu_say.get(a, 1)] for a, t in self.gurultu.items()})
            except Exception:  # noqa: BLE001
                log.exception("%s gürültü listesi yazılamadı", self.ad)

    def ayarla(self, cuzdanlar: dict[str, str]):
        now = time.time()
        self.gurultu = {a: t for a, t in self.gurultu.items() if now - t < self.gurultu_suresi(a)}
        cuzdanlar = {a: v for a, v in cuzdanlar.items() if a not in self.gurultu}
        if set(cuzdanlar) != set(self.cuzdanlar):
            self.cuzdanlar = dict(cuzdanlar)
            self._yeniden.set()
        else:
            self.cuzdanlar = dict(cuzdanlar)

    def _isaretle(self, imza: str) -> bool:
        if imza in self.gorulen:
            return False
        self.gorulen[imza] = None
        while len(self.gorulen) > 20000:
            self.gorulen.popitem(last=False)
        return True

    async def calis(self):
        import websockets
        denetim = asyncio.create_task(self._denetim_dongu())
        bekle = 1
        try:
            while True:
                url = self.ws_fn()
                if not url or not self.cuzdanlar:
                    await asyncio.sleep(5)
                    continue
                acilis = None
                try:
                    async with websockets.connect(url, ping_interval=20, ping_timeout=30, max_size=None, max_queue=None,
                                                  open_timeout=15) as ws:
                        bekleyen, abonelik, adres_abone, nid = {}, {}, {}, [0]

                        async def abone_ol(adresler):
                            for k, a in enumerate(adresler, 1):
                                nid[0] += 1
                                bekleyen[nid[0]] = ("ab", a)
                                await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsSubscribe",
                                                          "params": [{"mentions": [a]}, {"commitment": "confirmed"}]}))
                                if k % self.abone_paket == 0:
                                    await asyncio.sleep(self.abone_ara)

                        async def birak(adresler):
                            for a in adresler:
                                sid = adres_abone.pop(a, None)
                                if sid is None:
                                    continue
                                abonelik.pop(sid, None)
                                nid[0] += 1
                                bekleyen[nid[0]] = ("bi", a)
                                await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsUnsubscribe",
                                                          "params": [sid]}))
                            self.abone = len(abonelik)

                        self._yeniden.clear()
                        await abone_ol(list(self.cuzdanlar))
                        self.bagli, acilis = True, time.time()
                        self._baglanti_sonrasi(acilis)
                        while True:
                            if self._kopar:
                                self._kopar = False
                                self.bagli, self.abone = False, 0
                                break                     # yeni bağlantı yalnız kalan cüzdanlara abone olur
                            if self._yeniden.is_set():
                                self._yeniden.clear()
                                istenen = set(self.cuzdanlar)
                                var = set(adres_abone) | {a for k, a in bekleyen.values() if k == "ab"}
                                await birak([a for a in list(adres_abone) if a not in istenen])
                                await abone_ol([a for a in self.cuzdanlar if a not in var])
                                continue
                            try:
                                ham = await asyncio.wait_for(ws.recv(), timeout=2)
                            except asyncio.TimeoutError:
                                continue
                            m = json.loads(ham)
                            if m.get("id") in bekleyen:
                                tur, a = bekleyen.pop(m["id"])
                                if tur != "ab":
                                    continue
                                if "result" in m:
                                    abonelik[m["result"]], adres_abone[a] = a, m["result"]
                                    if a not in self.cuzdanlar:
                                        await birak([a])
                                    self.abone = len(abonelik)
                                else:
                                    e = m.get("error") or {}
                                    if isinstance(e, dict) and e.get("code") in (-32005, 429, -32429):
                                        asyncio.get_running_loop().call_later(3.0, self._yeniden.set)
                                    else:
                                        log.warning("%s abonelik hatası: %s", self.ad, str(e)[:120])
                            elif m.get("method") == "logsNotification":
                                p = m.get("params") or {}
                                a = abonelik.get(p.get("subscription"))
                                v = ((p.get("result") or {}).get("value")) or {}
                                imza = v.get("signature")
                                self.bildirim += 1
                                if not a:
                                    self.sahipsiz += 1
                                if a:
                                    self._adres_say[a] = self._adres_say.get(a, 0) + 1
                                    if time.time() - self._say_ts >= 60:
                                        self._gurultu_denetle()
                                if a and a in self.cuzdanlar and imza and not v.get("err") and self._isaretle(imza):
                                    if kesin_takas_degil(v.get("logs")):
                                        self.atlanan += 1
                                    else:
                                        asyncio.create_task(self._isle(imza, a, "ws"))
                except asyncio.CancelledError:
                    raise
                except Exception as e:  # noqa: BLE001
                    self.bagli, self.abone = False, 0
                    self.kopma += 1
                    if acilis and time.time() - acilis >= self.STABIL_SN:
                        bekle = 1
                    log.warning("%s izleyici koptu (%s: %s), %d sn sonra yeniden", self.ad, type(e).__name__,
                                str(e)[:100], bekle)
                    if self.kota_fn and ("usage cap" in str(e) or "HTTP 429" in str(e)):
                        self.kota_fn(str(e)[:60])
                        bekle = 1                    # ws_fn artık yedek sağlayıcıyı verir: hemen dene
                    await asyncio.sleep(bekle)
                    bekle = min(bekle * 2, 30)
        finally:
            denetim.cancel()

    def _baglanti_sonrasi(self, acilis: float) -> list:
        """Bağlantı kurulunca kaçırılmış olabilecek işlemler için denetim görevleri.
        24 Eki: motor açılışında (kopma=0) hiç denetim yoktu; ilk periyodik denetim 10–180 dk sonra geliyor ve ilk
        taramada 3 dk'dan eski işlemleri 'görüldü' sayıyordu -> yeniden başlatma sırasındaki satışlar kalıcı kaçıyordu
        (motor günde 40–80 kez yeniden başlıyor). Açılışta da açık pozisyonu olan trader'lar hemen denetlenir."""
        gorevler = [asyncio.create_task(self.oncelikli_denetim("yeniden bağlanma" if self.kopma else "açılış"))]
        if self.kopma and acilis - self._son_yeniden_denetim > self.DENETIM_YENIDEN_SN:
            self._son_yeniden_denetim = acilis
            gorevler.append(asyncio.create_task(self.denetle("yeniden bağlanma")))
        return gorevler

    async def _denetim_dongu(self):
        son = time.time()
        while True:
            await asyncio.sleep(15)
            sn = self.denetim_sn if self.bagli else min(self.denetim_sn, 300)
            if time.time() - son >= sn:
                son = time.time()
                await self.denetle("periyodik" if self.bagli else "bağlantı yok")

    async def denetle(self, neden: str, adresler: list | None = None):
        if adresler is None:
            if self._denetimde:
                return
            self._denetimde = True
        try:
            bulunan = 0
            onc = set(self.oncelik_fn() or ())
            liste = adresler if adresler is not None else sorted(self.cuzdanlar, key=lambda w: w not in onc)
            if adresler is None and self.denetim_maks:
                liste = liste[: self.denetim_maks]
            for a in list(liste):
                try:
                    imzalar = await self.rpc.call("getSignaturesForAddress", [a, {"limit": 12}]) or []
                except Exception:  # noqa: BLE001
                    continue
                ilk = a not in self._ilk_tarama
                self._ilk_tarama.add(a)
                for s in reversed(imzalar):
                    yas = time.time() - (s.get("blockTime") or 0)
                    if ilk and yas >= 180:          # ilk taramada eski işlemleri "görüldü" say
                        self.gorulen[s["signature"]] = None
                        continue
                    if s.get("err") or yas > 3 * 3600 or not self._isaretle(s["signature"]):
                        continue
                    if await self._isle(s["signature"], a, "denetim"):
                        bulunan += 1
                await asyncio.sleep(0.12)
            self.son_denetim = time.time()
            if bulunan:
                log.info("%s denetim (%s): WebSocket'in kaçırdığı %d işlem işlendi", self.ad, neden, bulunan)
        finally:
            if adresler is None:
                self._denetimde = False

    async def oncelikli_denetim(self, neden: str):
        onc = [w for w in (self.oncelik_fn() or ()) if w in self.cuzdanlar]
        if onc:
            await self.denetle(f"{neden}, öncelikli", onc)

    async def _isle(self, imza: str, adres: str, yol: str) -> bool:
        """24 Eki: aynı cüzdanın işlemleri GELİŞ SIRASIYLA işlenir (cüzdan başı kilit, asyncio kilidi sıralıdır).
        Önceden her bildirim ayrı görevdi; alımın getTransaction'ı geç dönünce satış önce işleniyor, sonra gelen alım
        trader çoktan çıkmışken pozisyon açtırabiliyordu (3 günde 23 kez)."""
        k = self._sira_kilit.get(adres)
        if k is None:
            k = self._sira_kilit[adres] = asyncio.Lock()
        async with k:
            return await self._isle_sirali(imza, adres, yol)

    async def _isle_sirali(self, imza: str, adres: str, yol: str) -> bool:
        try:
            tx = await self.rpc.tx(imza)
            if tx is None:
                n = self._tekrar.get(imza, 0) + 1
                if n <= 3:
                    self._tekrar[imza] = n
                    self.gorulen.pop(imza, None)
                if len(self._tekrar) > 3000:
                    self._tekrar.clear()
                return False
            p = trader_takas(tx, adres)
            if not p:
                return False
            su = await self.sol_usd_fn()
            usd = takas_usd(p, su)
            self.takas[yol] += 1
            await self.emit({
                "uid": f"sol:{imza}:{p['mint']}", "cuzdan": adres, "yon": p["yon"], "mint": p["mint"],
                "miktar": p["miktar"], "usd": usd, "fiyat_usd": (usd / p["miktar"]) if usd and p["miktar"] else None,
                "ts": p["ts"] or time.time(), "kaynak": f"zincir-{yol}", "imza": imza,
                "oran": satis_orani(p["miktar"], p["kalan"]) if p["yon"] == "sell" else None,
                "kalan": p["kalan"]})
            return True
        except Exception:  # noqa: BLE001
            log.exception("%s işlem işlenemedi %s", self.ad, imza[:8])
            return False

    def _gurultu_denetle(self):
        dk = max(1.0, (time.time() - self._say_ts) / 60)
        for a, n in self._adres_say.items():
            if n / dk > self.GURULTU_DK and a in self.cuzdanlar:
                self.gurultu_say[a] = self.gurultu_say.get(a, 0) + 1
                self.gurultu[a] = time.time()
                self.cuzdanlar.pop(a, None)
                self._kopar = True
                log.warning("%s izleyici: %s… dakikada %.0f bildirim (bot/aşırı aktif) -> %.0f saat izleme dışı (%d. kez)",
                            self.ad, a[:6], n / dk, self.gurultu_suresi(a) / 3600, self.gurultu_say[a])
                self._gurultu_kaydet()
        self._adres_say, self._say_ts = {}, time.time()

    def durum(self) -> dict:
        return {"ad": self.ad, "bagli": self.bagli, "abone": self.abone, "cuzdan": len(self.cuzdanlar),
                "kopma": self.kopma, "bildirim": self.bildirim, "takas": dict(self.takas), "atlanan": self.atlanan,
                "son_denetim": self.son_denetim, "gurultu": len(self.gurultu), "sahipsiz": self.sahipsiz}
