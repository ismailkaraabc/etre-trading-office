"""pump.fun + PumpSwap işlem akışı (25 Eki, kullanıcı): ÜCRETSİZ, sınırsız cüzdan.

Neden: zincirden cüzdan başına abonelikle en çok ~255 cüzdan izlenebiliyordu (Helius/Chainstack ücretsiz kotaları); havuzdaki
~1.180 spot trader'ın çoğunun hiç gölge işlemi yoktu. Burada iki programın loglarına TEK abonelik (logsSubscribe mentions)
açılır; her işlem olayından (Anchor 'Program data') trader cüzdanı, token, SOL tutarı ve yön çözülür, bizim izlediğimiz
cüzdanlar yerelde süzülür. Program başına ayrı bağlantı (25 Eki: tek bağlantıda iki abonelik sunucuda yavaşlıyor,
gecikme 30+ sn ve ~40-90 sn'de kopma; tek abonelik 1-2 sn, kopmasız). Kopunca hemen yeniden bağlanılır.

Olay düzenleri (25 Eki canlı doğrulandı):
  pump.fun TradeEvent : mint[8:40] sol_amount u64 token_amount u64 is_buy u8 user[57:89] timestamp i64 ...
  PumpSwap Buy/SellEvent: timestamp, base_amount, (max/min) quote, user_base_reserves (işlem ÖNCESİ trader bakiyesi),
                          user_quote_reserves, pool_base, pool_quote, quote_amount, ... (14 alan) pool[120:152] user[152:184]
Kapsam: yalnız bu iki program (Raydium/Meteora vb. cüzdan başı izleyicide). Kesin sonuç gereken cüzdanlar (oda/aday/lab
zincir izleyicisinde olanlar) burada ATLANIR: o yol işlemi getTransaction ile kesin çözer.

Keşif: bot olmayan, gerçek tutarla birden çok tokena giren cüzdanlar havuza 'pump-akis' kaynağıyla eklenir; iyileri lab seçer.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import struct
import time
from collections import OrderedDict, deque

log = logging.getLogger("pumpakis")

PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
WSOL = "So11111111111111111111111111111111111111112"
_DISC = {hashlib.sha256(f"event:{n}".encode()).digest()[:8]: n for n in ("TradeEvent", "BuyEvent", "SellEvent")}
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = _B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def olay_coz(veri: bytes) -> dict | None:
    """'Program data' yükü -> işlem olayı (bilinmeyen olay None). Tutarlar ham (lamport / en küçük birim)."""
    ad = _DISC.get(veri[:8])
    if ad == "TradeEvent" and len(veri) >= 97:
        sol, tok = struct.unpack_from("<QQ", veri, 40)
        o = {"tur": "pump", "mint": b58(veri[8:40]), "lamport": sol, "token": tok, "alim": veri[56] == 1,
             "user": b58(veri[57:89]), "ts": struct.unpack_from("<q", veri, 89)[0]}
        if len(veri) >= 121:                       # 2 Ara (Neon S2, canlı doğrulandı): işlem SONRASI sanal / gerçek eğri rezervleri
            o["vsol"], o["vtok"], o["rsol"] = struct.unpack_from("<QQQ", veri, 97)
        return o
    if ad in ("BuyEvent", "SellEvent") and len(veri) >= 184:
        f = struct.unpack_from("<q13Q", veri, 8)
        return {"tur": "amm", "pool": b58(veri[120:152]), "user": b58(veri[152:184]), "alim": ad == "BuyEvent",
                "token": f[1], "lamport": f[7], "once_bakiye": f[3], "ts": f[0],
                "hb": f[5], "hq": f[6]}                # 2 Ara (Neon S2, canlı doğrulandı): havuz taban / karşı rezervleri
    return None


class PumpAkis:
    GURULTU_SAAT = 30            # saatte bundan çok işlem yapan cüzdan bot sayılır (keşfe alınmaz)
    GURULTU_DK = 6               # izlenen cüzdan dakikada bundan çok işlem yaparsa GURULTU_SN dışarıda (bot)
    GURULTU_SN = 6 * 3600
    KUYRUK_MAKS = 50_000         # alıcı kuyruğu (mesaj); dolarsa en yeni mesaj düşer, sayılır
    BAGLANTI = {"pump": 2, "amm": 2}   # abonelik başına bağlantı (ayar pump_akis.pump_baglanti / amm_baglanti)
    YENILE_SN = 15.0             # bacağın ham gecikme medyanı (son 30 olay) bunu aşarsa bağlantı yenilenir
    GERIDE_FARK_SN = 15.0        # 27 Eki: ...ve en iyi diğer bacaktan bu kadar gerideyse (hepsi yavaşsa kaynak yavaştır)
    #   3 Kas: 5 -> 15. Dört bacak da ücretsiz RPC'de 20-35 sn geride; 30 olaylık medyanın gürültüsü 5 sn'yi hep aşıyordu
    #   (saatte ~260 yenileme, gecikme hiç düşmedi, yenileme anlarında olay kaçıp yetim gölge %11'e çıktı)
    YENILE_ARA_SN = 300.0        # 3 Kas: aynı bacak en çok 5 dk'da bir yenilenir
    IMZA_BELLEK = 60_000         # tekilleştirme: son görülen işlem imzaları
    PENCERE_SAKLA_SN = 900       # 3 Kas: tüm cüzdanların son 15 dk işlemleri (FOMO cüzdan eşleştirmesi, Helius'suz)
    PENCERE_MIN_SOL = 0.05       # bundan küçük işlem saklanmaz (eşleştirme ≥20$ alarmla çalışır)

    def __init__(self, m):
        self.m = m
        self.bagli = False
        self.kopma = 0
        self.say = {"bildirim": 0, "olay": 0, "izlenen": 0, "atla_izleyici": 0, "kesif_ekle": 0, "havuz_yok": 0}
        self.son_mesaj = 0.0
        self.bas = time.time()
        self._havuz: OrderedDict = OrderedDict()            # pool -> (mint, ondalık) | None (SOL eşli değil)
        self._eldeki: OrderedDict = OrderedDict()           # (cüzdan, mint) -> akıştan görülen alım miktarı (pump.fun)
        self._aday: dict[str, dict] = {}                    # keşif istatistiği (son kesif_saat)
        self._eklenen: deque = deque()
        self._son_temiz = time.time()
        self._dk: dict[str, deque] = {}                    # izlenen cüzdan -> son 60 sn işlem anları
        self.gurultu: dict[str, float] = {}                # cüzdan -> dışarı alındığı an
        self._kuyruk: asyncio.Queue | None = None           # alıcı -> işçi (ham mesaj)
        self._bagli: dict[str, bool] = {}
        self._imza: OrderedDict = OrderedDict()             # imza -> 1 (yedekli bağlantıdan gelen kopya atılır)
        self._ham_akis: dict[str, deque] = {}               # akış adı -> alınış − zincir zamanı (sn)
        # 24 Kas (dış göz / Gemini, doğrulandı): geride kalan bacağın mesajları imza tekilleştirmesinde atıldığı için gecikmesi hiç
        # ölçülmüyordu (ölçüm yalnız İLK gelen mesajdan) -> bacak hiç yenilenmiyordu. Göreli gecikme: aynı imzayı ilk getiren bacağa
        # göre kaç sn geç (ilk gelen 0).
        self._goreli: dict[str, deque] = {}
        self._son_med: dict[str, tuple] = {}                # 27 Eki: akış adı -> (son ham gecikme medyanı, ts)
        self._son_yenile: dict[str, float] = {}             # 3 Kas: akış adı -> son yenileme ts
        self._kilit: dict[str, asyncio.Lock] = {}          # cüzdan başı sıra (alım satıştan önce işlenir)
        self._gecikme: deque = deque(maxlen=300)           # izlenen olay: işleme anı − zincir zamanı (sn)
        self._ham: deque = deque(maxlen=500)               # her olay: soketten alınış − zincir zamanı (sn)
        self._bekleme: deque = deque(maxlen=500)           # her mesaj: işleme − alınış (kuyrukta bekleme, sn)
        self._saniye: dict[int, list] = {}                 # 3 Kas: zincir saniyesi -> [(cüzdan, alım, lamport, mint|None, pool|None)]

    def ayar(self, k, vars=None):
        v = self.m.ayar.get(f"pump_akis.{k}")
        return vars if v is None else v

    # ------------------------------------------------------------------ bağlantı
    async def calis(self):
        """Alıcı yalnız okur ve kuyruğa atar; ayrıştırma ve işleme ayrı işçide, izlenen cüzdanın olayı cüzdan başı sıralı
        görevde. 25 Eki: her şey alıcı döngüsündeyken (JSON + fiyat/DB işleri) yoğun saatte sinyal 5-9 sn medyan, p90 30-40 sn
        gecikiyordu ve kopmada sunucu tarafında bekleyen mesajlar kayboluyordu -> scalper satışları (medyan 31 sn tutma)
        kaçtı, 616 lab gölgesi yetim kaldı (bakiye mutabakatı sahte +%10,8 ile kapattı)."""
        import websockets
        self._kuyruk = asyncio.Queue(maxsize=self.KUYRUK_MAKS)
        self.bellek_yukle()
        isci = asyncio.ensure_future(self._isci())
        bellek = asyncio.ensure_future(self._bellek_dongu())
        try:
            n_pump = int(self.ayar("pump_baglanti", self.BAGLANTI["pump"]) or 1)
            n_amm = int(self.ayar("amm_baglanti", self.BAGLANTI["amm"]) or 1)
            alicilar = [self._alici(websockets, PUMP, f"pump{i + 1}") for i in range(n_pump)]
            alicilar += [self._alici(websockets, AMM, f"amm{i + 1}") for i in range(n_amm)]
            # 12 Kas: FOMO aktarıcısı (her FOMO uygulaması işleminin ücretini öder) -> FOMO trader'larının pump.fun / PumpSwap
            # işlemleri ~10 işlem/sn'lik küçük bir akışta, medyan ~2,4 sn (FOMO API akışı 1 Kas'tan beri 15 sn gecikmeli;
            # tüm pump.fun bacağı herkese açık uçta 17-40 sn geride). Olay biçimi aynı; imza tekilleştirmesi yinelenenleri eler.
            from . import FOMO_ROLE
            n_fomo = int(self.ayar("fomo_baglanti", 1) or 0)
            alicilar += [self._alici(websockets, FOMO_ROLE, f"fomo{i + 1}") for i in range(n_fomo)]
            await asyncio.gather(*alicilar)
        finally:
            isci.cancel()
            bellek.cancel()
            self.bellek_kaydet()

    # ------------------------------------------------------------------ bellek (25 Eki, öneri 4)
    BELLEK_K = "pump_akis_bellek"

    def bellek_kaydet(self):
        """Yeniden başlatmada kaybolan sıcak durum meta'ya: akıştan görülen alım miktarları (satış oranı için) ve bot
        gürültü işaretleri. 25 Eki'de 5 yeniden başlatma her seferinde bunları sıfırladı."""
        now = time.time()
        try:
            eldeki = [[w, mint, round(v, 6)] for (w, mint), v in list(self._eldeki.items())[-5000:] if v > 0]
            gurultu = {w: t for w, t in self.gurultu.items() if now - t < self.GURULTU_SN}
            self.m.db.meta_yaz(self.BELLEK_K, {"ts": now, "eldeki": eldeki, "gurultu": gurultu})
        except Exception as e:  # noqa: BLE001
            log.warning("pump akış belleği yazılamadı: %s", str(e)[:80])

    def bellek_yukle(self):
        try:
            b = self.m.db.meta(self.BELLEK_K) or {}
        except Exception:  # noqa: BLE001
            return
        if not b or time.time() - float(b.get("ts") or 0) > 24 * 3600:
            return
        now = time.time()
        for w, mint, v in b.get("eldeki") or []:
            self._eldeki[(w, mint)] = float(v)
        for w, t in (b.get("gurultu") or {}).items():
            if now - float(t) < self.GURULTU_SN:
                self.gurultu[w] = float(t)
        log.info("pump akış belleği yüklendi: %d alım, %d gürültü işareti (%.0f dk önce yazılmış)",
                 len(self._eldeki), len(self.gurultu), (now - float(b.get("ts") or now)) / 60)

    async def _bellek_dongu(self):
        while True:
            await asyncio.sleep(60)
            self.bellek_kaydet()

    async def _alici(self, websockets, prog: str, ad: str):
        """Program başına bir bağlantı, tek abonelik. 25 Eki: aynı bağlantıda iki abonelik sunucu tarafında yavaşlatılıyordu
        (ham gecikme 30+ sn, ~40-90 sn'de kopma); tek abonelik 1-2 sn'de sabit."""
        bekle = 1.0
        while True:
            if not self.ayar("acik", True):
                self._bagli[ad] = False
                self.bagli = False
                await asyncio.sleep(10)
                continue
            acilis = time.time()
            try:
                async with websockets.connect(self.ayar("ws", "wss://api.mainnet-beta.solana.com"), max_size=None,
                                              max_queue=4096, ping_interval=20, ping_timeout=20, open_timeout=15) as ws:
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                                              "params": [{"mentions": [prog]}, {"commitment": "confirmed"}]}))
                    self._bagli[ad] = True
                    self.bagli = True
                    self._ham_akis[ad] = deque(maxlen=30)       # yeni bağlantının ölçümü sıfırdan
                    self._goreli[ad] = deque(maxlen=60)
                    son_kontrol = time.time()
                    async for m in ws:
                        self.son_mesaj = time.time()
                        self._al(m, ad)
                        if self.son_mesaj - son_kontrol >= 5:
                            son_kontrol = self.son_mesaj
                            if self.son_mesaj - acilis >= 20 and self._geride(ad):
                                self.say[f"yenileme_{ad}"] = self.say.get(f"yenileme_{ad}", 0) + 1
                                hd, gd = sorted(self._ham_akis.get(ad) or [0.0]), sorted(self._goreli.get(ad) or [0.0])
                                log.info("pump akış (%s) geride (ham gecikme medyan %.0f sn, eşine göre %.1f sn): bağlantı yenileniyor",
                                         ad, hd[len(hd) // 2], gd[len(gd) // 2])
                                break
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                hata = f"{type(e).__name__}: {str(e)[:80]}"
            else:
                hata = "bağlantı kapandı"
            self._bagli[ad] = False
            self.bagli = any(self._bagli.values())
            self.kopma += 1
            self.say[f"kopma_{ad}"] = self.say.get(f"kopma_{ad}", 0) + 1
            # kısa sürede kopuyorsa (429 vb.) artan bekleme; olağan kopma -> hemen
            bekle = 1.0 if time.time() - acilis >= 20 else min(bekle * 2, 60.0)
            if bekle > 4 or self.kopma % 50 == 1:
                log.info("pump akış (%s) koptu (%s), %d. kez; %.0f sn sonra yeniden", ad, hata, self.kopma, bekle)
            await asyncio.sleep(bekle)

    def _geride(self, ad: str) -> bool:
        """27 Eki: göreli — bacak hem mutlak eşiği (yenile_sn) aşmalı hem de en iyi diğer bacaktan GERIDE_FARK_SN geride
        olmalı. Ücretsiz RPC'de dört bacak da 15-18 sn gerideydi; mutlak kural her bacağı dakikada bir koparıyordu (saatte
        200-550 yenileme, 25 Eki'den beri) ve yenileme anlarında olay kaçıyordu. Takılan tek bacak yine yakalanır."""
        now = time.time()
        gr = self._goreli.get(ad)
        if gr and len(gr) >= 30:                   # 24 Kas: aynı işlemi eşinden sürekli geç getiren bacak (medyan göreli gecikme)
            if (sorted(gr)[len(gr) // 2] > float(self.ayar("geride_fark_sn", self.GERIDE_FARK_SN))
                    and now - self._son_yenile.get(ad, 0) >= float(self.ayar("yenile_ara_sn", self.YENILE_ARA_SN))):
                self._son_yenile[ad] = now
                return True
        d = self._ham_akis.get(ad)
        if not d or len(d) < 20:
            return False
        med = sorted(d)[len(d) // 2]
        now = time.time()
        self._son_med[ad] = (med, now)            # yenilemede sıfırlanmaz: diğer bacaklar ölçüm biriktirirken de kıyas var
        if med <= float(self.ayar("yenile_sn", self.YENILE_SN)):
            return False
        if now - self._son_yenile.get(ad, 0) < float(self.ayar("yenile_ara_sn", self.YENILE_ARA_SN)):
            return False
        # önce aynı aboneliğin eşi (pump1 <-> pump2): olayı ikisinden hızlı olan taşır; eşi yoksa tüm bacaklar
        aile = ad.rstrip("0123456789")
        taze = {a: m for a, (m, ts) in self._son_med.items() if a != ad and now - ts < 600
                and (a.rstrip("0123456789") != "fomo" or aile == "fomo")}
        diger = [m for a, m in taze.items() if a.rstrip("0123456789") == aile] or list(taze.values())
        if not diger:                             # diğer bacaklar henüz ölçülmedi: bekle; tek bacak varsa mutlak eşik
            if len(self._ham_akis) <= 1:
                self._son_yenile[ad] = now
                return True
            return False
        if med > min(diger) + float(self.ayar("geride_fark_sn", self.GERIDE_FARK_SN)):
            self._son_yenile[ad] = now
            return True
        return False

    def _al(self, m, ad: str = "?"):
        """Alıcı: ucuz süzgeç (bildirim mi, olay verisi var mı), imzayla tekilleştirme, kuyruk. Hiç beklemez."""
        if '"logsNotification"' not in m[:120] or "Program data: " not in m:
            return
        self.say["bildirim"] += 1
        i = m.find('"signature":"')
        if i > 0:
            imza = m[i + 13:i + 101].split('"', 1)[0]
            ilk = self._imza.get(imza)
            aile = ad.rstrip("0123456789")
            if ilk is not None:
                self.say["cift"] = self.say.get("cift", 0) + 1
                if ilk[1] == aile:                # yalnız aynı aboneliğin eşi (pump1 <-> pump2): fomo / amm ile kıyas anlamsız
                    self._goreli.setdefault(ad, deque(maxlen=60)).append(time.time() - ilk[0])
                return
            self._imza[imza] = (time.time(), aile)
            self._goreli.setdefault(ad, deque(maxlen=60)).append(0.0)
            if len(self._imza) > self.IMZA_BELLEK:
                self._imza.popitem(last=False)
        try:
            self._kuyruk.put_nowait((time.time(), m, ad))
        except asyncio.QueueFull:
            self.say["dusen"] = self.say.get("dusen", 0) + 1
        n = self._kuyruk.qsize()
        if n > self.say.get("kuyruk_maks", 0):
            self.say["kuyruk_maks"] = n

    async def _isci(self):
        while True:
            t_al, m, ad = await self._kuyruk.get()
            self._bekleme.append(time.time() - t_al)
            try:
                await self._mesaj(m, t_al, ad)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("pump akış mesajı")

    async def _mesaj(self, m, t_al: float | None = None, ad: str = "?"):
        v = json.loads(m)["params"]["result"]["value"]
        if v.get("err"):
            return
        imza = v.get("signature")
        for s in v.get("logs") or ():
            if not s.startswith("Program data: "):
                continue
            try:
                o = olay_coz(base64.b64decode(s[14:]))
            except (ValueError, struct.error):
                o = None
            if o:
                self.say["olay"] += 1
                self.say[f"olay_{ad}"] = self.say.get(f"olay_{ad}", 0) + 1
                if o.get("ts") and t_al:
                    self._ham.append(t_al - float(o["ts"]))
                    self._ham_akis.setdefault(ad, deque(maxlen=30)).append(t_al - float(o["ts"]))
                self._dagit(o, imza)

    def _dagit(self, o: dict, imza: str):
        """Bilinmeyen cüzdan: keşif istatistiği hemen (beklemesiz). İzlenen cüzdan: cüzdan başı sıralı görev (fiyat/DB
        beklemeleri işçiyi ve diğer cüzdanları tutmaz; aynı cüzdanın alımı satışından önce işlenir)."""
        w = o["user"]
        self._sakla(o)
        if self.m.ayar.get("pump_akis.kayit"):
            kc = getattr(self, "kayitci", None)
            if kc is None:
                from .. import VERI
                from .kayitci import AkisKayit
                kc = self.kayitci = AkisKayit(VERI / "akis_kayit")
            hv = self._havuz.get(o.get("pool")) if o["tur"] == "amm" else None
            kc.ekle(o, imza, hv[0] if hv else None)        # 2 Ara: tüm piyasa akışı günlük CSV.gz (zincir/kayitci.py)
        if o["tur"] == "pump" and self.m.ayar.get("erken_kesif.acik"):
            ek = getattr(self, "erken", None)
            if ek is None:
                from .erken import ErkenKesif
                ek = self.erken = ErkenKesif(self.m)
            ek.kaydet(o)                                   # 1 Ara: erken alıcı keşfi (zincir/erken.py)
        if self.m.kayit.cuzdanla(w) is None:
            if o["tur"] == "pump" and self.ayar("kesif", True):
                self._kesif(o)
            self._kontrol_aday(o)                          # 14 Kas: listemizde olmayan büyük alıcı -> kontrol grubu ölçümü
            return
        g = getattr(self.m, "gorev", None)
        coro = self._sirali(w, o, imza)
        if g is not None:
            g.baslat(coro, "pump_olay")
        else:
            asyncio.ensure_future(coro)

    async def _sirali(self, w: str, o: dict, imza: str):
        kilit = self._kilit.get(w)
        if kilit is None:
            kilit = self._kilit[w] = asyncio.Lock()
        async with kilit:
            try:
                await self._olay(o, imza)
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                log.exception("pump akış olayı")
        if len(self._kilit) > 5000:                        # yalnız boşta kilitler atılır; bekleyeni olan kalır
            self._kilit = {k: v for k, v in self._kilit.items() if v.locked()}

    # ------------------------------------------------------------------ işlem olayı
    async def _olay(self, o: dict, imza: str):
        w = o["user"]
        t = self.m.kayit.cuzdanla(w)
        if t is None:
            if o["tur"] == "pump" and self.ayar("kesif", True):
                self._kesif(o)
            return
        if not self.m._izlenir(t, not o["alim"]):
            return
        if w in self.m.izleyici_oda.cuzdanlar or w in self.m.izleyici_aday.cuzdanlar:
            self.say["atla_izleyici"] += 1                 # cüzdan başı izleyici kesin çözer (çift sinyal olmasın)
            return
        if self._gurultulu(w):
            self.say["gurultu"] = self.say.get("gurultu", 0) + 1
            return
        if o["tur"] == "amm":
            hv = await self._havuz_bilgi(o["pool"])
            if not hv:
                return
            mint, ondalik = hv
            miktar = o["token"] / 10 ** ondalik
            oran = None
            if not o["alim"] and o["once_bakiye"]:
                oran = min(1.0, o["token"] / o["once_bakiye"])
                kalan = max(0.0, (o["once_bakiye"] - o["token"]) / 10 ** ondalik)
            else:
                kalan = (o["once_bakiye"] + o["token"]) / 10 ** ondalik
        else:
            mint, miktar = o["mint"], o["token"] / 1e6       # pump.fun tokenları 6 ondalık
            k = (w, mint)
            elde = self._eldeki.get(k, 0.0)
            if o["alim"]:
                self._eldeki[k] = elde + miktar
                self._eldeki.move_to_end(k)
                while len(self._eldeki) > 200_000:
                    self._eldeki.popitem(last=False)
                oran, kalan = None, elde + miktar
            else:
                # akıştan görülen alım yoksa oran bilinmez (lab: ilk satış yarım, sonrası tamamı)
                oran = min(1.0, miktar / elde) if elde > 0 else None
                kalan = max(0.0, elde - miktar) if elde > 0 else None
                if elde > 0:
                    self._eldeki[k] = kalan
        su = self.m.fiyat.sol_usd_hizli() or 0
        usd = o["lamport"] / 1e9 * su if su else None
        self.say["izlenen"] += 1
        if o.get("ts"):
            self._gecikme.append(time.time() - float(o["ts"]))
        await self.m._zincir({"uid": f"sol:{imza}:{mint}", "cuzdan": w, "yon": "buy" if o["alim"] else "sell",
                              "mint": mint, "miktar": miktar, "usd": usd,
                              "fiyat_usd": (usd / miktar) if usd and miktar else None,
                              "ts": float(o["ts"] or time.time()), "kaynak": "zincir-pump", "imza": imza,
                              "oran": oran, "kalan": kalan})

    # ------------------------------------------------------------------ kontrol grubu (14 Kas, v3)
    def _kontrol_aday(self, o: dict):
        """Listemizde olmayan cüzdanın kural büyüklüğündeki ALIMI: saatlik sınır içindeyse lab'da kontrol gölgesi açılır.
        Eşzamanlı ve ucuz ön süzgeç (akışta saniyede yüzlerce olay var); ağ gerektiren kısım ayrı görevde."""
        if not o.get("alim") or not self.ayar("kontrol", True) or not getattr(self.m, "spot_lab", None):
            return
        try:
            su = float(self.m.fiyat.sol_usd_hizli() or 0)
            esik = float(self.m.ayar.get("spot.kopya_min_usd") or 3000)
        except Exception:  # noqa: BLE001
            return
        usd = o["lamport"] / 1e9 * su
        if not su or usd < esik:
            return
        a = self._aday.get(o["user"])
        if a and a.get("bot"):                               # keşfin bot saydığı cüzdan kontrol grubuna girmez
            return
        now = time.time()
        if not hasattr(self, "_kontrol_ts"):
            self._kontrol_ts, self._kontrol_mint = deque(), {}
        while self._kontrol_ts and now - self._kontrol_ts[0] > 3600:
            self._kontrol_ts.popleft()
        if len(self._kontrol_ts) >= int(self.ayar("kontrol_saatlik", 8)):
            self.say["kontrol_sinir"] = self.say.get("kontrol_sinir", 0) + 1
            return
        self._kontrol_ts.append(now)                         # yer ayrılır; gölge açılamazsa _kontrol geri bırakır
        g = getattr(self.m, "gorev", None)
        coro = self._kontrol(o, usd, now)
        if g is not None:
            g.baslat(coro, "pump_kontrol")
        else:
            asyncio.ensure_future(coro)

    async def _kontrol(self, o: dict, usd: float, yer: float):
        acildi = False
        try:
            if o["tur"] == "amm":
                hv = await self._havuz_bilgi(o["pool"])
                if not hv:
                    return
                mint, ondalik = hv
                miktar = o["token"] / 10 ** ondalik
            else:
                mint, miktar = o["mint"], o["token"] / 1e6
            now = time.time()
            if now - self._kontrol_mint.get(mint, 0) < float(self.ayar("kontrol_token_dk", 120)) * 60:
                return
            if not miktar:
                return
            acildi = bool(await self.m.spot_lab.kontrol_ac(mint, usd, usd / miktar, float(o.get("ts") or now), o["user"]))
            if acildi:
                self._kontrol_mint[mint] = now
                self.say["kontrol"] = self.say.get("kontrol", 0) + 1
                if len(self._kontrol_mint) > 5000:
                    self._kontrol_mint = {k: v for k, v in self._kontrol_mint.items() if now - v < 86400}
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("kontrol grubu gölgesi")
        finally:
            if not acildi:
                try:
                    self._kontrol_ts.remove(yer)             # açılmadı: saatlik yer geri bırakılır
                except ValueError:
                    pass

    def _gurultulu(self, w: str) -> bool:
        now = time.time()
        g = self.gurultu.get(w)
        if g and now - g < self.GURULTU_SN:
            return True
        for iz in (self.m.izleyici_oda, self.m.izleyici_aday):          # izleyicinin dışladığı bot burada da dışarıda
            t = getattr(iz, "gurultu", {}).get(w)
            if t and now - t < iz.gurultu_suresi(w):
                return True
        q = self._dk.setdefault(w, deque())
        q.append(now)
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) > self.GURULTU_DK:
            self.gurultu[w] = now
            self._dk.pop(w, None)
            log.info("pump akış: %s… dakikada %d+ işlem (bot) -> 6 saat dışarıda", w[:6], self.GURULTU_DK)
            return True
        if len(self._dk) > 20_000:
            self._dk = {a: d for a, d in self._dk.items() if d and now - d[-1] < 60}
        return False

    async def _havuz_bilgi(self, pool: str):
        if pool in self._havuz:
            self._havuz.move_to_end(pool)
            return self._havuz[pool]
        bilgi = None
        try:
            r = await self.m.rpc.call("getAccountInfo", [pool, {"encoding": "base64"}])
            d = base64.b64decode(((r or {}).get("value") or {}).get("data", [""])[0])
            taban, karsi = b58(d[43:75]), b58(d[75:107])      # PumpSwap Pool: disc 8, bump 1, index 2, creator 32
            if karsi == WSOL and len(d) >= 107:
                m = await self.m.rpc.call("getAccountInfo", [taban, {"encoding": "base64"}])
                md = base64.b64decode(((m or {}).get("value") or {}).get("data", [""])[0])
                bilgi = (taban, md[44] if len(md) > 44 else 6)
        except Exception as e:  # noqa: BLE001
            log.info("PumpSwap havuz %s… okunamadı: %s", pool[:6], str(e)[:80])
            return None                                     # önbelleğe yazılmaz: sonra yeniden denenir
        if bilgi is None:
            self.say["havuz_yok"] += 1
        self._havuz[pool] = bilgi
        while len(self._havuz) > 20_000:
            self._havuz.popitem(last=False)
        return bilgi

    # ------------------------------------------------------------------ eşleştirme penceresi (3 Kas)
    def _sakla(self, o: dict):
        """Her işlemi (cüzdan kim olursa olsun) zincir saniyesine göre kısa süre saklar: FOMO alarmı ~40 sn geç gelince
        o saniyelerde o tokeni alan cüzdanlar Helius kotası harcamadan buradan bulunur."""
        if not o.get("ts") or o["lamport"] < self.PENCERE_MIN_SOL * 1e9:
            return
        sn = int(o["ts"])
        b = self._saniye.get(sn)
        if b is None:
            b = self._saniye[sn] = []
            if len(self._saniye) > self.PENCERE_SAKLA_SN + 120:
                sinir = sn - self.PENCERE_SAKLA_SN
                for k in [k for k in self._saniye if k < sinir]:
                    del self._saniye[k]
        b.append((o["user"], o["alim"], o["lamport"], o.get("mint"), o.get("pool")))

    async def pencere(self, mint: str, alim: bool, ts: float, pay: float, usd: float | None = None,
                      sol_usd: float = 0.0) -> dict[str, float] | None:
        """mint'te ts ± pay sn içinde alim yönünde işlem yapan cüzdanlar -> {cüzdan: kotasyon değişimi (SOL)}
        (eslesme.islemciler ile aynı işaret: alımda −). PumpSwap olayında mint yok: yalnız tutarı alarma yakın olanların
        havuzu çözülür (tek getAccountInfo, önbellekli). None: pencere saklanan aralıkta değil / akış kapalı."""
        if not self.bagli or not self._saniye:
            return None
        if ts < min(self._saniye) or ts > max(self._saniye):
            return None
        out: dict[str, float] = {}
        for sn in range(int(ts - pay), int(ts + pay) + 1):
            for w, a, lam, mt, pool in self._saniye.get(sn, ()):
                if a != alim:
                    continue
                sol = lam / 1e9
                if mt is None:
                    if not usd or not sol_usd or abs(sol * sol_usd - usd) / usd > 0.25:
                        continue
                    hv = await self._havuz_bilgi(pool)
                    if not hv:
                        continue
                    mt = hv[0]
                if mt == mint:
                    out[w] = out.get(w, 0.0) + (-sol if alim else sol)
        return out

    # ------------------------------------------------------------------ keşif
    def _kesif(self, o: dict):
        """Bilinmeyen cüzdan istatistiği; gerçek tutarla birden çok tokena giren, bot olmayan cüzdan havuza eklenir."""
        now = time.time()
        if now - self._son_temiz > 600:
            self._son_temiz = now
            self._aday_temizle(now)
        w = o["user"]
        a = self._aday.get(w)
        if a is None:
            if not o["alim"] or o["lamport"] < float(self.ayar("kesif_min_sol", 0.5)) * 1e9:
                return                                       # yalnız gerçek tutarlı alımla izlenmeye başlar
            if len(self._aday) > 50_000:
                self._aday_temizle(now)
            a = self._aday[w] = {"ilk": now, "n": 0, "alim": 0, "satis": 0, "mint": set(), "sol": 0.0}
        a["n"] += 1
        if o["alim"]:
            if o["lamport"] >= float(self.ayar("kesif_min_sol", 0.5)) * 1e9:
                a["alim"] += 1
                a["mint"].add(o["mint"])
                a["sol"] += o["lamport"] / 1e9
            # 30 Eki: spot havuz kopyanın A kuralı büyük alıma bakıyor -> tek ≥kopya_min_usd alım yapan cüzdan 3 token
            # şartını beklemez (bot / gözlem süresi / satış şartı aynı); eklenince param pump_kesif.buyuk=True
            try:
                su = float(self.m.fiyat.sol_usd_hizli() or 0)
            except Exception:  # noqa: BLE001
                su = 0.0
            if su and o["lamport"] / 1e9 * su >= float(self.m.ayar.get("spot.kopya_min_usd") or 1e18):
                a["buyuk"] = True
        else:
            a["satis"] += 1
        sure = max(0.5, (now - a["ilk"]) / 3600)
        if a.get("bot") or a["n"] / sure > self.GURULTU_SAAT:
            a["bot"] = True
            return
        # en az kesif_min_dk gözlenmeli: bot oranı ancak o zaman anlamlı (dakikada 10 işlem yapan bot 3 tokena çabuk girer)
        if ((len(a["mint"]) >= int(self.ayar("kesif_min_token", 3)) or a.get("buyuk")) and a["satis"] >= 1 and not a.get("eklendi")
                and now - a["ilk"] >= float(self.ayar("kesif_min_dk", 30)) * 60):
            self._ekle(w, a, now)

    def _ekle(self, w: str, a: dict, now: float):
        K, A = self.m.kayit, self.m.ayar
        while self._eklenen and now - self._eklenen[0] > 3600:
            self._eklenen.popleft()
        if len(self._eklenen) >= int(self.ayar("kesif_saatlik", 40)):
            return
        n = len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        if n >= int(A.get("lab_spot.izle_max")) + 20:
            return
        a["eklendi"] = True
        self._eklenen.append(now)
        t = K.ekle("spot", w, f"{w[:4]}…{w[-4:]}·pf", w, "pump-akis", takip="zincir")
        if t and t.get("kaynak") == "pump-akis":
            K.param_guncelle(t["id"], {"pump_kesif": {"alim": a["alim"], "token": len(a["mint"]), "sol": round(a["sol"], 2),
                                                      "satis": a["satis"], "ts": now, "buyuk": bool(a.get("buyuk"))}})
            self.say["kesif_ekle"] += 1

    def _aday_temizle(self, now: float):
        saat = float(self.ayar("kesif_saat", 6)) * 3600
        for w in [w for w, a in self._aday.items() if now - a["ilk"] > saat]:
            del self._aday[w]

    def durum(self) -> dict:
        g = sorted(self._gecikme)
        h = sorted(self._ham)
        b = sorted(self._bekleme)
        gorev = getattr(self.m, "gorev", None)
        return {"ad": "pump", "bagli": self.bagli, "baglanti": dict(self._bagli), "kopma": self.kopma, "son_mesaj": self.son_mesaj,
                "aday_bellek": len(self._aday), "kuyruk": self._kuyruk.qsize() if self._kuyruk else 0,
                "gorev": sum(1 for k in self._kilit.values() if k.locked()),
                "gecikme_medyan": round(g[len(g) // 2], 1) if g else None,
                "gecikme_p90": round(g[int(len(g) * 0.9)], 1) if g else None,
                "ham_medyan": round(h[len(h) // 2], 1) if h else None, "ham_p90": round(h[int(len(h) * 0.9)], 1) if h else None,
                "ham_akis": {a: round(sorted(d)[len(d) // 2], 1) for a, d in self._ham_akis.items() if d},
                "bekleme_medyan": round(b[len(b) // 2], 2) if b else None, "bekleme_maks": round(b[-1], 2) if b else None,
                "toplam_gorev": len(gorev.set) if gorev is not None else None,
                "erken": self.erken.durum() if getattr(self, "erken", None) is not None else None,
                "kayit": self.kayitci.durum() if getattr(self, "kayitci", None) is not None else None, **self.say}
