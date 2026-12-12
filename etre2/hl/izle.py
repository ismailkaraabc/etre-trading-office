"""Kaldıraç izleyicisi: izlenen Hyperliquid trader'larının pozisyon değişimlerini olaya çevirir.

Katmanlar: oda -> her oda_poll_sn (+ ilk 10'u WS userFills ile anında tetiklenir) · aday -> aday_poll_sn · lab -> lab_poll_sn.
13 Kas: 'hızlı' adresler (seçimli kopya trader'ları, oda, açık pozisyonu olanlar) ayrıca herkese açık 'trades' akışında
izlenir; bir işlemde adresleri görülünce hemen okunur (kaynak hl-tws, görme gecikmesi ~1 sn).
Olay: {adres, coin, eylem: open|increase|reduce|close|flip, yon, once, sonra, px, kaldirac, ts, kaynak}
İlk görülen pozisyonlar olay üretmez (o an açılmamış; kopyalanmaz), yalnız kayda geçer.
"""
from __future__ import annotations

import asyncio
import logging
import time

from .api import HLIslemWs, HLWs, durum_gecerli, hesap_degeri, pozisyonlar

log = logging.getLogger("hl.izle")


class KaldiracIzleyici:
    def __init__(self, ayar, hl, emit, dolum_arsiv=None):
        self.ayar, self.hl, self.emit = ayar, hl, emit
        self.dolum_arsiv = dolum_arsiv
        self.katman: dict[str, str] = {}               # adres -> oda|aday|lab
        self.durum: dict[str, dict] = {}               # adres -> {coin: pozisyon}
        self.hesap: dict[str, float] = {}
        self.son: dict[str, float] = {}                # adres -> son okuma DENEMESİ (zamanlama)
        self.ok: dict[str, float] = {}                 # 10 Kas: adres -> son BAŞARILI okuma (gerçek görme gecikmesinin üst sınırı)
        self.ws = HLWs(self._ws_dolum, self._ws_mid)
        self.iws = HLIslemWs(self._islem_tetik)          # 13 Kas: trades akışı tetiği
        self._son_tetik: dict[str, float] = {}         # adres -> son trades tetiği (art arda dolumlarda okuma seli olmasın)
        self.say = {"poll": 0, "olay": 0, "hata": 0}
        self._tetik: asyncio.Queue = asyncio.Queue()
        self._tetikte: set[str] = set()                # 12 Kas: kuyrukta bekleyen adresler (aynı adres bir kez)
        self._oku_kilit: dict[str, asyncio.Lock] = {}  # 12 Kas: adres başı okuma sırası
        self.mid_cb = None

    def ayarla(self, katman: dict[str, str], oncelik: list[str] | None = None, hizli: set[str] | None = None,
               coinler: list[str] | None = None, tetik_coin: set[str] | None = None):
        """oncelik (10 Kas): ana masada açık pozisyonu olan trader'lar — WS userFills yuvalarını (ws_kisi) önce onlar alır.
        hizli / coinler (13 Kas): trades akışında izlenecek adresler ve abone olunacak perp'ler."""
        self.katman = {a.lower(): k for a, k in katman.items()}
        once = [a.lower() for a in (oncelik or []) if a.lower() in self.katman]
        oda = list(dict.fromkeys(once + [a for a, k in self.katman.items() if k == "oda"]))
        n = int(self.ayar.get("lab_kaldirac.ws_kisi", 10))
        self.ws.ayarla(oda[:n])
        if hizli is not None:
            self.iws.ayarla(izlenen={a.lower() for a in hizli if a.lower() in self.katman} | set(oda))
        if coinler is not None:
            self.iws.ayarla(coinler=coinler if self.ayar.get("lab_kaldirac.islem_ws", True) else [], tetik_coin=tetik_coin)
        for a in [a for a in self.ok if a not in self.katman]:      # izlemeden çıkanın bayat durumu yeniden eklenince olay üretmesin
            self.ok.pop(a, None)
            self.durum.pop(a, None)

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
            try:                                        # 12 Kas: arşiv yazım hatası WS bağlantısını düşürüp tetiği kaybettirmesin
                self.dolum_arsiv(kullanici, dolumlar)
            except Exception:  # noqa: BLE001
                log.warning("kaldıraç dolum arşivi yazılamadı (%s)", kullanici[:10])
        if kullanici in self.katman and kullanici not in self._tetikte:
            # 12 Kas: çok işlem yapan bir trader'ın her dolum mesajı ayrı okuma kuyruğa ekliyordu (birikme, diğerleri bayatlıyor)
            self._tetikte.add(kullanici)
            await self._tetik.put((kullanici, "ws", None))

    async def _islem_tetik(self, a: str, zaman_ms: float | None = None):
        """13 Kas: trades akışında izlenen adres görüldü. Adres başı en çok her tetik_ara_sn'de bir okuma (TWAP/çok parçalı
        dolumlar HL ağırlık bütçesini yemesin); HL dakikalık ağırlığı bütçenin tetik_butce_oran'ını aşmışsa tetik atlanır
        (bütçe dolunca _sira bekler, yedek yoklamalar ve çıkış takibi de yavaşlardı). Kaçanı katman yoklaması yakalar."""
        if a not in self.katman or a in self._tetikte:
            return
        now = time.time()
        if now - self._son_tetik.get(a, 0.0) < float(self.ayar.get("lab_kaldirac.tetik_ara_sn", 3) or 0):
            return
        butce = float(getattr(self.hl, "butce", 0) or 0) + float(self.ayar.get("lab_kaldirac.tetik_ek_agirlik", 150) or 0)
        if butce and self.hl.dk_agirlik > butce * float(self.ayar.get("lab_kaldirac.tetik_butce_oran", 0.95) or 0.95):
            self.say["tetik_atlanan"] = self.say.get("tetik_atlanan", 0) + 1
            return
        self._son_tetik[a] = now
        self._tetikte.add(a)
        await self._tetik.put((a, "tws", zaman_ms))

    def _aralik(self, k: str) -> float:
        L = self.ayar["lab_kaldirac"]
        return {"oda": L["oda_poll_sn"], "aday": L["aday_poll_sn"]}.get(k, L["lab_poll_sn"])

    async def calis(self):
        asyncio.create_task(self.ws.calis())
        asyncio.create_task(self.iws.calis())
        for _ in range(max(1, int(self.ayar.get("lab_kaldirac.poll_eszamanli", 3) or 1))):
            asyncio.create_task(self._tetik_dongu())     # 13 Kas: birkaç tetik okuyucu (trades tetiği WS'ten çok daha sık)
        async def bir(a: str, sem: asyncio.Semaphore):
            async with sem:
                try:                                    # 10 Kas: oku -> emit -> DB hatası bütün görevi öldürüyordu (9 Kas 20:14
                    await self.oku(a, "poll")           # "görev çöktü: kaldirac_izle"; yeniden başlatma olmasa kaldıraç sinyali dururdu)
                except Exception:  # noqa: BLE001
                    self.say["hata"] += 1
                    log.exception("kaldıraç izleme: %s okunurken hata", a[:10])

        while True:
            now = time.time()
            sira = sorted(((self.son.get(a, 0) + self._aralik(k), a) for a, k in self.katman.items()))
            vadesi = [a for zaman, a in sira if zaman <= now][:40]
            if vadesi:
                # 12 Kas: okumalar tek tek bekleniyordu (~0,33 sn/istek = 3 okuma/sn); 806 trader için gereken ~7/sn olduğundan
                # bütün katmanlar ~2,4 kat geç yoklanıyordu (aday 60 -> ~145 sn, lab 300 -> ~720 sn; seçimli kopya girişlerinin
                # görme gecikmesi 140–150 sn). Birkaç okuma aynı anda; toplam hız yine HL ağırlık bütçesiyle (hl._sira) sınırlı,
                # adres başı kilit sırayı korur.
                sem = asyncio.Semaphore(max(1, int(self.ayar.get("lab_kaldirac.poll_eszamanli", 3) or 1)))
                await asyncio.gather(*(bir(a, sem) for a in vadesi))
            await asyncio.sleep(0.5 if vadesi else 2.0)

    async def _tetik_dongu(self):
        while True:
            a, kaynak, zaman_ms = await self._tetik.get()
            await asyncio.sleep(0.3)
            self._tetikte.discard(a)                    # okumadan önce: bu arada gelen yeni dolum yeniden kuyruğa girebilir
            try:
                await self.oku(a, kaynak, zaman_ms)
            except Exception:  # noqa: BLE001
                self.say["hata"] += 1
                log.exception("kaldıraç izleme (ws): %s okunurken hata", a[:10])

    async def oku(self, a: str, kaynak: str, zaman_ms: float | None = None):
        """12 Kas: aynı adres için yoklama ve WS tetiği aynı anda okuyabiliyordu; eski (işlem öncesi) yanıt sonra dönerse
        durum geri yazılıp sahte 'close' ve ardından yeniden 'open' üretiyordu (kopyalanan gerçek pozisyon kapanıp açılırdı).
        Artık adres başı kilit: okuma + karşılaştırma sıralı."""
        k = self._oku_kilit.get(a)
        if k is None:
            k = self._oku_kilit[a] = asyncio.Lock()
        async with k:
            await self._oku(a, kaynak, zaman_ms)

    async def _oku(self, a: str, kaynak: str, zaman_ms: float | None = None):
        self.son[a] = time.time()
        try:
            # 13 Kas: WS/trades tetikli okuma bütçenin tetik_ek_agirlik üstüne çıkabilir (yoklama kuyruğunda beklemesin)
            ek = int(self.ayar.get("lab_kaldirac.tetik_ek_agirlik", 150) or 0) if kaynak in ("ws", "tws") else 0
            st = await (self.hl.durum(a, ek=ek) if ek else self.hl.durum(a))
        except Exception:  # noqa: BLE001
            self.say["hata"] += 1
            return
        if not durum_gecerli(st):                       # 3 Ara: bozuk yanıt "hepsini kapattı" sayılmaz (eski durum korunur)
            self.say["hata"] += 1
            self.say["bozuk"] = self.say.get("bozuk", 0) + 1
            return
        self.say["poll"] += 1
        yeni = pozisyonlar(st)
        self.hesap[a] = hesap_degeri(st)
        eski = self.durum.get(a)
        self.durum[a] = yeni
        ts = time.time()
        onceki_ok, self.ok[a] = self.ok.get(a), ts      # değişiklik (onceki_ok, ts] aralığında oldu
        if eski is None:
            return                                      # ilk görüş: olay yok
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
                             "hesap": self.hesap.get(a), "ts": ts, "kaynak": f"hl-{kaynak}", "katman": self.katman.get(a),
                             # 10 Kas: ts = BİZİM gördüğümüz an; trader'ın işlemi en erken bir önceki başarılı okumadan sonra.
                             # gec_ust = görme gecikmesinin üst sınırı (WS tetikli okumada ~0,3 sn; yoklamada katman aralığı)
                                                          # 13 Kas: trades tetiğinde tetikleyen işlemin borsa zamanından (kuyruk + okuma beklemesi dahil)
                             "gec_ust": (max(0.0, ts - zaman_ms / 1000) if (kaynak == "tws" and zaman_ms)
                                         else {"ws": 0.3, "tws": 1.0}.get(kaynak) if kaynak in ("ws", "tws")
                                         else (ts - onceki_ok) if onceki_ok else None)})

    def durum_ozet(self) -> dict:
        from collections import Counter
        return {"izlenen": len(self.katman), "katman": dict(Counter(self.katman.values())), "ws_bagli": self.ws.bagli,
                "ws_kisi": len(self.ws.kullanicilar), "agirlik_dk": self.hl.dk_agirlik, **self.say,
                "islem_ws": {"bagli": self.iws.bagli, "coin": len(self.iws.coinler), "izlenen": len(self.iws.izlenen),
                             **self.iws.say}}
