"""Cüzdan izleyici: logsSubscribe (WebSocket) ile anlık alım/satım yakalama + periyodik denetim.

Katmanlar (bütçe): ana oda -> Helius WS (en hızlı), aday + bir kısım lab -> ikinci sağlayıcı WS.
Her izleyici aynı bağlantıda abonelik ekler/çıkarır (liste değişince yeniden bağlanmaz: v1 dersi).
Kopma sonrası: önce öncelikli cüzdanlar (açık pozisyonu olan trader'lar) hemen denetlenir.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import random
import time
from collections import OrderedDict

from .ayristir import kesin_takas_degil, satis_orani, takas_usd, trader_takas

log = logging.getLogger("izleyici")
PUMP_PROG = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
AMM_PROG = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
PUMP_ONDALIK = 6


def pump_hizli(loglar, adres: str) -> dict | None:
    """2 Ara (GitHub incelemesi / Chainstack pumpfun_listen_wallet_trades; Neon S6): bildirimin kendi loglarından pump.fun
    bağlanma eğrisi ya da PumpSwap havuzu ALIMI. getTransaction beklenmez (0,5–2,5 sn). Yalnız kesin durumda döner: log kesik değil,
    cüzdanın (user == adres) tek token / tek havuzda alımı var, aynı işlemde cüzdanın satışı yok. Aksi None (eski yol).
    Eğri: {'mint', 'miktar'}; havuz: {'pool', 'token_ham'} (mint ve ondalık çağıranın havuz önbelleğiyle çözülür)."""
    if not loglar or any("Log truncated" in x for x in loglar) or not any(PUMP_PROG in x or AMM_PROG in x for x in loglar):
        return None
    from .pumpakis import olay_coz
    alim: dict[tuple, list] = {}
    # 2 Ara (güvenlik incelemesi): "Program data" satırını herhangi bir program yazabilir (sahte TradeEvent + izlenen cüzdanı
    # imzacı olmayan hesap olarak ekleyen işlem -> saldırganın seçtiği tokeni alırdık). Çağrı yığını izlenir; satır yalnız o an
    # çalışan program pump.fun / PumpSwap ise kabul edilir. Gerçek programda alım yapan 'user' imzacı olmak zorunda.
    yigin: list[str] = []
    for x in loglar:
        if x.startswith("Program ") and " invoke [" in x:
            yigin.append(x.split()[1])
            continue
        if x.startswith("Program ") and (x.endswith(" success") or " failed" in x):
            if yigin:
                yigin.pop()
            continue
        if not x.startswith("Program data: "):
            continue
        if not yigin or yigin[-1] not in (PUMP_PROG, AMM_PROG):
            continue
        try:
            o = olay_coz(base64.b64decode(x[14:]))
        except (binascii.Error, ValueError):
            continue
        if not o or o.get("user") != adres:
            continue
        if not o["alim"]:
            return None                                   # aynı işlemde satış: eski yol (kalan bakiye gerekir)
        k = ("pump", o["mint"]) if o["tur"] == "pump" else ("amm", o["pool"])
        alim.setdefault(k, []).append(o)
    if len(alim) != 1:
        return None
    (tur, anahtar), L = next(iter(alim.items()))
    lam, tok = sum(o["lamport"] for o in L), sum(o["token"] for o in L)
    if lam <= 0 or tok <= 0:
        return None
    ts = float(L[-1]["ts"] or 0) or None
    if tur == "pump":
        return {"yon": "buy", "mint": anahtar, "miktar": tok / 10 ** PUMP_ONDALIK, "sol": lam / 1e9, "ts": ts}
    return {"yon": "buy", "pool": anahtar, "token_ham": tok, "sol": lam / 1e9, "ts": ts}


class Izleyici:
    STABIL_SN = 60.0
    DENETIM_YENIDEN_SN = 600.0
    GURULTU_DK = 30               # dakikada bundan çok bildirim üreten cüzdan (bot/aşırı aktif) 6 saat dışarıda
    BUTCE_PENCERE_SN = 900.0      # 12 Kas: bildirim bütçesi bu pencerenin hızıyla denetlenir
    SAHIPSIZ_TEKRAR = 15          # 14 Kas: bırakılmış abonelikten bu kadar bildirim gelirse bırakma isteği bir kez yinelenir
    SAHIPSIZ_KOPAR = 60           # ... bu kadar gelirse bağlantı yenilenir (sunucuda yetim abonelik kalmasın)
    # 28 Kas: her motor başlatmasında aday bağlantısında ~60.000 sahipsiz bildirim geliyordu (11 dk'da 60.393 bildirimin 60.302'si;
    # aylık kotanın ~%2'si, gece 5 başlatma = +366 bin) ve hiçbir eşik tetiklenmiyordu: abonelik başına sayaç, bırakma sonrası
    # TOLERANS süresindeki bildirimleri saymaz; çok yoğun tek bir abonelik o sürede on binlerce bildirim gönderebilir. Bağlantı
    # başına TOPLAM sahipsiz tavanı: aşılınca en çok gönderen abonelik günlüğe yazılır, cüzdanı biliniyorsa izleme dışına alınır ve
    # bağlantı yenilenir. Saatte en çok SAHIPSIZ_TOPLAM_SAAT kez (yenileme döngüsüne girmesin).
    SAHIPSIZ_TOPLAM = 10000
    SAHIPSIZ_TOPLAM_SAAT = 3
    ESITLE_SN = 10.0              # 15 Kas: açık bağlantıda liste eşitlemesi en sık bu aralıkla (arada sunucu mesajları okunur)
    SAHIPSIZ_TOLERANS_SN = 120.0  # 15 Kas: bırakma ONAYLANMADAN önce, bırakmadan sonraki bu süre içinde gelen bildirim sahipsiz
                                  # eşiğine sayılmaz (yanıt / bildirimler eşitleme sırasında okunmayan kuyrukta bekliyor olabilir)

    def __init__(self, ad: str, ws_fn, rpc, sol_usd_fn, emit, denetim_sn: float = 900, oncelik_fn=None,
                 abone_paket: int = 20, abone_ara: float = 0.3, denetim_maks: int = 0, db=None, kota_fn=None, parca_fn=None,
                 butce_fn=None, gurultu_dk: float | None = None):
        self.ad, self.ws_fn, self.rpc, self.sol_usd_fn, self.emit = ad, ws_fn, rpc, sol_usd_fn, emit
        self.butce_fn = butce_fn                     # 12 Kas: günlük bildirim bütçesi (0/None = sınırsız)
        self.gurultu_dk = float(gurultu_dk or self.GURULTU_DK)
        self._butce_say: dict[str, int] = {}
        self._butce_ts = time.time()
        self.bildirim_gunluk = 0.0                   # son pencerenin günlüğe çevrilmiş bildirim hızı
        self._son_bagli = time.time()                # 12 Kas: son bağlı an (açılışta şimdi) -> kopuk_sn; kalite uyarısı buna bakar
        self.kota_fn = kota_fn                       # 25 Eki: sağlayıcı kotası dolunca (usage cap / 429) çağrılır
        self.denetim_sn = denetim_sn
        self.denetim_maks = denetim_maks             # 0 = hepsi; >0: periyodik denetimde en çok bu kadar cüzdan
        self.oncelik_fn = oncelik_fn or (lambda: set())
        self.abone_paket, self.abone_ara = abone_paket, abone_ara
        self.cuzdanlar: dict[str, str] = {}
        self.gorulen: OrderedDict = OrderedDict()
        self.commitment = "confirmed"                # 2 Ara: motor rpc.izleyici_commitment ile ayarlar (bağlantıda okunur)
        self.hizli_acik = True                       # 2 Ara: pump.fun alımı loglardan (motor rpc.izleyici_pump_hizli)
        self.hizli_say = 0
        self.havuz_fn = None                         # 2 Ara: async pool -> (mint, ondalık) | None (motor: pump_akis._havuz_bilgi)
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
        self._kopar_p: set[int] = set()              # gürültülü cüzdan çıktı: o parçanın bağlantısını yenile (sunucuda abonelik kalmasın)
        self.parca_fn = parca_fn or (lambda url: 0)  # ws adresi -> bağlantı başına en çok abonelik (0 = sınırsız, tek bağlantı)
        self._parca_son: int | None = None
        self._atama: dict[str, int] = {}             # cüzdan -> parça (bağlantı) numarası
        self._gorev: dict[int, asyncio.Task] = {}
        self._yeniden_p: dict[int, asyncio.Event] = {}
        self._p_bagli: dict[int, bool] = {}
        self._p_abone: dict[int, int] = {}
        self._liste_degisti = False
        self.sahipsiz = 0                            # eşlemesi olmayan abonelikten gelen bildirim
        self.sahipsiz_kopma = 0                      # 14 Kas: sahipsiz bildirim seli yüzünden yenilenen bağlantı sayısı
        self.abone_red = 0                           # 15 Kas: sunucunun reddettiği abonelik isteği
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
            self._liste_degisti = True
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

    # ---- 10 Kas: parçalı bağlantı. Herkese açık Solana WS bağlantı başına 100 abonelik denemesinden sonra 1013 ile kesiyor
    # (ölçüldü: 100 kabul, 101. denemede kopma). Ücretli sağlayıcı kotası dolunca aday listesi (~350 cüzdan) oraya düşer ->
    # cüzdanlar bağlantı başına en çok `parca` olacak şekilde dağıtılır; parca 0 = tek bağlantı (eski davranış).

    def _parca_ata(self, parca: int) -> int:
        """Cüzdanları parçalara dağıtır (kalıcı atama: yeni cüzdan en boş parçaya). Parça sayısını döndürür."""
        if parca != self._parca_son:                      # sağlayıcı değişti: hepsini yeniden dağıt, tüm bağlantılar yenilensin
            self._parca_son = parca
            self._atama = {}
            self._kopar_p.update(self._gorev)
        istenen = self.cuzdanlar
        for a in [a for a in self._atama if a not in istenen]:
            del self._atama[a]
        if not parca:
            for a in istenen:
                self._atama[a] = 0
            return 1
        say: dict[int, int] = {}
        for k in self._atama.values():
            say[k] = say.get(k, 0) + 1
        for a in istenen:
            if a in self._atama:
                continue
            k = next((k for k in range(len(say) + 1) if say.get(k, 0) < parca), len(say))
            self._atama[a] = k
            say[k] = say.get(k, 0) + 1
        return max(say) + 1 if say else 1

    def _durum_topla(self):
        self.bagli = bool(self._p_bagli) and all(self._p_bagli.get(k) for k in self._gorev if self._p_cuzdan(k))
        if self.bagli:
            self._son_bagli = time.time()
        self.abone = sum(self._p_abone.values())

    def _p_cuzdan(self, k: int) -> list:
        return [a for a in self.cuzdanlar if self._atama.get(a) == k]

    async def calis(self):
        denetim = asyncio.create_task(self._denetim_dongu())
        try:
            while True:
                url = self.ws_fn()
                n = self._parca_ata(int(self.parca_fn(url) or 0) if url else 0)
                for k in range(n):
                    g = self._gorev.get(k)
                    if g is None or g.done():
                        self._yeniden_p.setdefault(k, asyncio.Event())
                        self._gorev[k] = asyncio.create_task(self._baglanti(k))
                if self._liste_degisti:                    # liste değişti: her parça kendi farkına abone olsun / bıraksın
                    self._liste_degisti = False
                    for ev in self._yeniden_p.values():
                        ev.set()
                self._durum_topla()
                try:
                    await asyncio.wait_for(self._yeniden.wait(), timeout=5)
                except asyncio.TimeoutError:
                    pass
                self._yeniden.clear()
        finally:
            denetim.cancel()
            for g in self._gorev.values():
                g.cancel()

    async def _baglanti(self, pk: int):
        import websockets
        bekle = 1
        olay = self._yeniden_p[pk]
        while True:
            url = self.ws_fn()
            benim = self._p_cuzdan(pk)
            if not url or not benim:
                self._p_bagli[pk], self._p_abone[pk] = False, 0
                # 10 Kas 21:44 DERSİ: kurulu olayda wait() askıya almadan döner; temizlenmezse bu döngü olay döngüsünü
                # hiç bırakmadan sonsuza dek döner (motor 4 dk dondu). Önce temizle, en az bir kez gerçekten bekle.
                try:
                    await asyncio.wait_for(olay.wait(), timeout=5)
                except asyncio.TimeoutError:
                    pass
                olay.clear()
                await asyncio.sleep(0.5)
                continue
            acilis = None
            self._kopar_p.discard(pk)
            try:
                async with websockets.connect(url, ping_interval=20, ping_timeout=30, max_size=None, max_queue=None,
                                              open_timeout=15) as ws:
                    bekleyen, abonelik, adres_abone, nid = {}, {}, {}, [0]
                    # 14 Kas: SAHİPSİZ ABONELİK KAÇAĞI. Bırakılan aboneliğin eşlemesi hemen silinir; sunucu logsUnsubscribe'ı
                    # uygulamazsa (yanıt hatası / yok sayma) o abonelik bu bağlantı boyunca bildirim göndermeye devam eder:
                    # hiçbir cüzdana yazılamadığı için gürültü süzgeci ve bildirim bütçesi onu göremez, her bildirim kotadan
                    # düşer (14 Kas: 5 saatte 41 bin bildirimin 36 bini sahipsizdi = o günkü kota harcamasının çoğu).
                    # Artık: abonelik başına sahipsiz bildirim sayılır; SAHIPSIZ_TEKRAR'da bırakma isteği yinelenir,
                    # SAHIPSIZ_KOPAR'da bağlantı yenilenir (temiz bağlantıda yalnız istenen cüzdanlar vardır).
                    birakilan: dict = {}              # abonelik no -> (cüzdan, bırakma anı)
                    sahipsiz_say: dict = {}           # abonelik no -> bırakıldıktan sonra gelen bildirim sayısı
                    yetim_sid: dict = {}              # abonelik no -> bu bağlantıdaki TÜM sahipsiz bildirim (tolerans dahil)
                    yetim_top = [0]
                    deneme = [0]                      # bu bağlantıdaki abonelik denemesi (herkese açık uç bunu sayar)
                    tavan = int((self._parca_son or 0) * 1.2)      # 80 -> 96 (< 100)

                    async def abone_ol(adresler):
                        for k, a in enumerate(adresler, 1):
                            deneme[0] += 1
                            nid[0] += 1
                            bekleyen[nid[0]] = ("ab", a)
                            await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsSubscribe",
                                                      "params": [{"mentions": [a]}, {"commitment": self.commitment}]}))
                            if k % self.abone_paket == 0:
                                await asyncio.sleep(self.abone_ara)

                    # 15 Kas: bırakmalar da abonelik gibi aralıklı gönderilir. Önceden hepsi bir anda gidiyordu: kadro değişince
                    # aday ucuna (Chainstack ücretsiz, ~2 istek/sn) onlarca logsUnsubscribe birden düşüyor, -32005 "RPS limit" ile
                    # reddediliyor, abonelikler yaşamaya devam edip sahipsiz bildirim seliyle bağlantıyı koparıyordu (günde yüzlerce).
                    # Sınır yüzünden reddedilen bırakma birkaç kez, artan beklemeyle yinelenir.
                    bi_sid: dict = {}                 # istek no -> (abonelik no, cüzdan, deneme)
                    bekleyen_red = [0]                # bu bağlantıda istek sınırıyla reddedilen abonelik (günlüğe bir kez)
                    birak_onay: dict = {}             # abonelik no -> sunucunun bırakmayı onayladığı an

                    async def birak_gonder(sid, a, deneme_n=0):
                        nid[0] += 1
                        bekleyen[nid[0]] = ("bi", a)
                        bi_sid[nid[0]] = (sid, a, deneme_n)
                        await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsUnsubscribe", "params": [sid]}))

                    async def birak_yinele(sid, a, deneme_n):
                        try:
                            await asyncio.sleep(1.5 * deneme_n + random.random())
                            await birak_gonder(sid, a, deneme_n)
                        except Exception:  # noqa: BLE001 — bağlantı kapandıysa yeni bağlantı zaten temizdir
                            pass

                    async def birak(adresler):
                        k = 0
                        for a in adresler:
                            sid = adres_abone.pop(a, None)
                            if sid is None:
                                continue
                            abonelik.pop(sid, None)
                            birakilan[sid] = (a, time.time())
                            await birak_gonder(sid, a)
                            k += 1
                            if k % self.abone_paket == 0:
                                await asyncio.sleep(self.abone_ara)
                        self._p_abone[pk] = len(abonelik)
                        self.abone = sum(self._p_abone.values())    # 15 Kas: bırakmadan sonra toplam sayı eski kalıyordu

                    olay.clear()
                    await abone_ol(benim)
                    self._p_bagli[pk], acilis = True, time.time()
                    self._durum_topla()
                    self._baglanti_sonrasi(acilis, set(benim))
                    son_esit = 0.0                    # ilk eşitleme beklemeden; sonrakiler ESITLE_SN aralıklı
                    while True:
                        if pk in self._kopar_p or self.ws_fn() != url:
                            self._kopar_p.discard(pk)
                            break                     # yeni bağlantı yalnız kalan cüzdanlara abone olur
                        # 15 Kas: liste eşitlemesi en sık ESITLE_SN'de bir. Aday listesi (lab sırası) birkaç saniyede bir değişiyor;
                        # önceden her değişiklikte hemen abone ol / bırak yapılıp `continue` ediliyordu ve abone_ara (0,45 sn)
                        # beklemeleri arasında sunucudan gelen YANITLAR HİÇ OKUNMUYORDU: abonelik eşlemesi boş kalıyor
                        # (sağlıkta abone 0, dakikalarca bildirim 0), sonra birikmiş bildirimler "sahipsiz" sayılıp bağlantı
                        # koparılıyordu. Artık arada gelen mesajlar okunur.
                        if olay.is_set() and time.time() - son_esit >= self.ESITLE_SN:
                            son_esit = time.time()
                            olay.clear()
                            istenen = set(self._p_cuzdan(pk))
                            var = set(adres_abone) | {a for k, a in bekleyen.values() if k == "ab"}
                            yeni = [a for a in istenen if a not in var]
                            if tavan and deneme[0] + len(yeni) > tavan:
                                break                 # sınır aşılacak: temiz bağlantı (sunucu 1013 ile kesmeden)
                            await birak([a for a in list(adres_abone) if a not in istenen])
                            await abone_ol(yeni)
                            continue
                        try:
                            ham = await asyncio.wait_for(ws.recv(), timeout=2)
                        except asyncio.TimeoutError:
                            continue
                        m = json.loads(ham)
                        if m.get("id") in bekleyen:
                            tur, a = bekleyen.pop(m["id"])
                            if tur != "ab":
                                # bırakma yanıtı: sunucu reddettiyse kayda geçer; abonelik gerçekten yaşıyorsa aşağıdaki
                                # sahipsiz sayacı bağlantıyı yeniler (yanıta göre hemen koparmak gereksiz yeniden abonelik olurdu)
                                bs = bi_sid.pop(m["id"], None)
                                if m.get("result") is True and bs:
                                    birak_onay[bs[0]] = time.time()
                                if m.get("result") is not True:
                                    e = m.get("error") or {}
                                    if bs and isinstance(e, dict) and e.get("code") in (-32005, 429, -32429) and bs[2] < 4:
                                        asyncio.create_task(birak_yinele(bs[0], bs[1], bs[2] + 1))   # istek sınırı: sonra yinele
                                    else:
                                        log.info("%s izleyici: %s… aboneliği bırakma yanıtı olumsuz: %s", self.ad, str(a)[:6],
                                                 str(e or m.get("result"))[:80])
                                continue
                            if "result" in m:
                                abonelik[m["result"]], adres_abone[a] = a, m["result"]
                                if self._atama.get(a) != pk:
                                    await birak([a])
                                self._p_abone[pk] = len(abonelik)
                                self.abone = sum(self._p_abone.values())
                            else:
                                e = m.get("error") or {}
                                self.abone_red += 1          # 15 Kas: reddedilen abonelik sayısı (sağlıkta; önceden hiç görünmüyordu)
                                if isinstance(e, dict) and e.get("code") in (-32005, 429, -32429):
                                    if not bekleyen_red[0]:
                                        log.info("%s izleyici: abonelik istek sınırına takıldı (%s); 3 sn sonra kalanlar yeniden",
                                                 self.ad, str(e.get("message"))[:60])
                                    bekleyen_red[0] += 1
                                    asyncio.get_running_loop().call_later(3.0, olay.set)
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
                                sid = p.get("subscription")
                                yetim_top[0] += 1
                                yetim_sid[sid] = yetim_sid.get(sid, 0) + 1
                                if yetim_top[0] >= self.SAHIPSIZ_TOPLAM:
                                    simdi = time.time()
                                    self._toplam_kopma = [t for t in getattr(self, "_toplam_kopma", []) if simdi - t < 3600]
                                    en = max(yetim_sid, key=lambda x: yetim_sid[x])
                                    adr = (birakilan.get(en) or (None,))[0]
                                    if len(self._toplam_kopma) < self.SAHIPSIZ_TOPLAM_SAAT:
                                        self._toplam_kopma.append(simdi)
                                        log.warning("%s izleyici: bağlantıda %d sahipsiz bildirim (%d abonelikten; en çok %s: %d) -> "
                                                    "bağlantı yenileniyor", self.ad, yetim_top[0], len(yetim_sid),
                                                    (str(adr)[:6] + "…") if adr else "bilinmeyen abonelik", yetim_sid[en])
                                        if adr and yetim_sid[en] >= 0.5 * yetim_top[0]:
                                            self._disari_al(adr, f"bırakıldıktan sonra {yetim_sid[en]} bildirim (sel)")
                                        self.sahipsiz_kopma += 1
                                        break
                                    if yetim_top[0] == self.SAHIPSIZ_TOPLAM:
                                        log.warning("%s izleyici: bağlantıda %d sahipsiz bildirim ama saatlik yenileme sınırı (%d) doldu; "
                                                    "en çok %s: %d", self.ad, yetim_top[0], self.SAHIPSIZ_TOPLAM_SAAT,
                                                    (str(adr)[:6] + "…") if adr else "bilinmeyen abonelik", yetim_sid[en])
                                # 15 Kas: bırakmadan hemen sonra gelenler yolda / tamponda olan bildirimlerdir (bırakma henüz işlenmedi):
                                # sayılırsa yoğun bir cüzdan bağlantıyı boşuna koparıyordu (19:02 DYmkXj). Tolerans sonrası sayılır.
                                # Sunucu bırakmayı ONAYLADIYSA (result true) bundan sonra gelen her bildirim gerçek sızıntıdır (mesajlar
                                # sıralı gelir); onay yoksa yanıt kuyrukta olabilir: tolerans dolana kadar sayılmaz.
                                bt = (birakilan.get(sid) or (None, 0.0))[1]
                                n = 0 if (sid not in birak_onay and bt and time.time() - bt < self.SAHIPSIZ_TOLERANS_SN) else \
                                    sahipsiz_say.setdefault(sid, 0) + 1
                                if n:
                                    sahipsiz_say[sid] = n
                                if n == self.SAHIPSIZ_TEKRAR:            # bırakma isteği kaybolmuş olabilir: bir kez yinele
                                    nid[0] += 1
                                    bekleyen[nid[0]] = ("bi", (birakilan.get(sid) or ("?",))[0])
                                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": nid[0], "method": "logsUnsubscribe",
                                                              "params": [sid]}))
                                elif n >= self.SAHIPSIZ_KOPAR:
                                    log.warning("%s izleyici: bırakılan abonelik (%s…) hâlâ bildirim gönderiyor (%d): bağlantı "
                                                "yenileniyor", self.ad, str((birakilan.get(sid) or ("?",))[0])[:6], n)
                                    self.sahipsiz_kopma += 1
                                    break
                            if a:
                                self._adres_say[a] = self._adres_say.get(a, 0) + 1
                                if time.time() - self._say_ts >= 60:
                                    self._gurultu_denetle()
                            if a and a in self.cuzdanlar and imza and not v.get("err") and self._isaretle(imza):
                                if kesin_takas_degil(v.get("logs")):
                                    self.atlanan += 1
                                else:
                                    hz = pump_hizli(v.get("logs"), a) if self.hizli_acik else None
                                    asyncio.create_task(self._isle(imza, a, "ws", hz))
                self._p_bagli[pk], self._p_abone[pk] = False, 0
                self._durum_topla()
            except asyncio.CancelledError:
                self._p_bagli[pk], self._p_abone[pk] = False, 0
                raise
            except Exception as e:  # noqa: BLE001
                self._p_bagli[pk], self._p_abone[pk] = False, 0
                self._durum_topla()
                self.kopma += 1
                if acilis and time.time() - acilis >= self.STABIL_SN:
                    bekle = 1
                log.warning("%s izleyici koptu%s (%s: %s), %d sn sonra yeniden", self.ad, f" [parça {pk}]" if pk else "",
                            type(e).__name__, str(e)[:100], bekle)
                if self.kota_fn and any(k in str(e) for k in ("usage cap", "HTTP 429", "HTTP 403", "HTTP 402")):
                    self.kota_fn(str(e)[:60])
                    bekle = 1                    # ws_fn artık yedek sağlayıcıyı verir: hemen dene
                    self._yeniden.set()          # gözetici parçaları yeni sağlayıcıya göre yeniden dağıtsın
                await asyncio.sleep(bekle)
                bekle = min(bekle * 2, 30)

    def _baglanti_sonrasi(self, acilis: float, kume: set | None = None) -> list:
        """Bağlantı kurulunca kaçırılmış olabilecek işlemler için denetim görevleri.
        24 Eki: motor açılışında (kopma=0) hiç denetim yoktu; ilk periyodik denetim 10–180 dk sonra geliyor ve ilk
        taramada 3 dk'dan eski işlemleri 'görüldü' sayıyordu -> yeniden başlatma sırasındaki satışlar kalıcı kaçıyordu
        (motor günde 40–80 kez yeniden başlıyor). Açılışta da açık pozisyonu olan trader'lar hemen denetlenir."""
        gorevler = [asyncio.create_task(self.oncelikli_denetim("yeniden bağlanma" if self.kopma else "açılış", kume))]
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

    async def oncelikli_denetim(self, neden: str, kume: set | None = None):
        onc = [w for w in (self.oncelik_fn() or ()) if w in self.cuzdanlar and (kume is None or w in kume)]
        if onc:
            await self.denetle(f"{neden}, öncelikli", onc)

    async def _isle(self, imza: str, adres: str, yol: str, hizli: dict | None = None) -> bool:
        """24 Eki: aynı cüzdanın işlemleri GELİŞ SIRASIYLA işlenir (cüzdan başı kilit, asyncio kilidi sıralıdır).
        Önceden her bildirim ayrı görevdi; alımın getTransaction'ı geç dönünce satış önce işleniyor, sonra gelen alım
        trader çoktan çıkmışken pozisyon açtırabiliyordu (3 günde 23 kez)."""
        k = self._sira_kilit.get(adres)
        if k is None:
            k = self._sira_kilit[adres] = asyncio.Lock()
        async with k:
            if hizli and hizli.get("pool"):
                hv = None
                try:
                    hv = await self.havuz_fn(hizli["pool"]) if self.havuz_fn else None
                except Exception:  # noqa: BLE001
                    hv = None
                hizli = {**hizli, "mint": hv[0], "miktar": hizli["token_ham"] / 10 ** int(hv[1])} if hv else None
            if hizli:
                try:
                    su = await self.sol_usd_fn()
                    usd = hizli["sol"] * su if su else None
                    self.takas[yol] += 1
                    self.hizli_say += 1
                    await self.emit({
                        "uid": f"sol:{imza}:{hizli['mint']}", "cuzdan": adres, "yon": "buy", "mint": hizli["mint"],
                        "miktar": hizli["miktar"], "usd": usd, "fiyat_usd": (usd / hizli["miktar"]) if usd else None,
                        "ts": hizli["ts"] or time.time(), "kaynak": f"zincir-{yol}", "imza": imza, "oran": None,
                        "kalan": None, "hizli": 1})
                    return True
                except Exception:  # noqa: BLE001
                    log.exception("%s hızlı pump yolu %s -> eski yol", self.ad, imza[:8])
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
            # 12 Kas: imza 'görüldü' işaretli kalıyordu -> denetim bir daha denemiyor, satış kalıcı kaçıyordu.
            # En çok 3 yeniden deneme (uid tekil: yeniden işlemek yinelenmez).
            n = self._tekrar.get(imza, 0) + 1
            if n <= 3:
                self._tekrar[imza] = n
                self.gorulen.pop(imza, None)
            return False

    def _disari_al(self, a: str, neden: str):
        self.gurultu_say[a] = self.gurultu_say.get(a, 0) + 1
        self.gurultu[a] = time.time()
        self.cuzdanlar.pop(a, None)
        self._kopar_p.add(self._atama.get(a, 0))
        self._yeniden.set()
        log.warning("%s izleyici: %s… %s -> %.0f saat izleme dışı (%d. kez)", self.ad, a[:6], neden,
                    self.gurultu_suresi(a) / 3600, self.gurultu_say[a])

    def _gurultu_denetle(self):
        now = time.time()
        dk = max(1.0, (now - self._say_ts) / 60)
        degisti = False
        for a, n in self._adres_say.items():
            self._butce_say[a] = self._butce_say.get(a, 0) + n
            if n / dk > self.gurultu_dk and a in self.cuzdanlar:
                self._disari_al(a, f"dakikada {n / dk:.0f} bildirim (bot/aşırı aktif)")
                self._butce_say.pop(a, None)
                degisti = True
        self._adres_say, self._say_ts = {}, now
        # 12 Kas: BİLDİRİM BÜTÇESİ. Ücretli/kotalı sağlayıcıda her WS bildirimi kotadan düşer; dakikada 30'un altındaki
        # "orta gürültülü" cüzdanlar hiç elenmiyordu (20/dk'lık tek cüzdan = ayda ~860 bin bildirim; Chainstack'in aylık
        # 3 milyonluk kotası ~10 günde bitti). Her BUTCE_PENCERE_SN'de son pencerenin hızı günlüğe çevrilir; bütçeyi aşıyorsa
        # en çok bildirim üreten cüzdanlar, hız bütçeye inene dek izleme dışına alınır (akış ve denetim onları yine görür).
        gecen = now - self._butce_ts
        if gecen >= self.BUTCE_PENCERE_SN:
            butce = float(self.butce_fn() or 0) if self.butce_fn else 0.0
            toplam = sum(self._butce_say.values())
            gunluk = toplam / gecen * 86400
            self.bildirim_gunluk = gunluk
            if butce > 0 and gunluk > butce:
                fazla = (gunluk - butce) / 86400 * gecen           # penceredeki fazla bildirim
                try:
                    koru = set(self.oncelik_fn() or ())            # açık pozisyonumuz olan trader'lar elenmez
                except Exception:  # noqa: BLE001
                    koru = set()
                for a, n in sorted(self._butce_say.items(), key=lambda x: -x[1])[:15]:
                    if fazla <= 0 or n < 3:
                        break
                    if a in self.cuzdanlar and a not in koru:
                        self._disari_al(a, f"bildirim bütçesi (günde ~{n / gecen * 86400:,.0f}; toplam {gunluk:,.0f} > {butce:,.0f})")
                        fazla -= n
                        degisti = True
            self._butce_say, self._butce_ts = {}, now
        if degisti:
            self._gurultu_kaydet()

    def durum(self) -> dict:
        return {"ad": self.ad, "bagli": self.bagli, "abone": self.abone, "cuzdan": len(self.cuzdanlar),
                "kopma": self.kopma, "bildirim": self.bildirim, "takas": dict(self.takas), "atlanan": self.atlanan,
                "son_denetim": self.son_denetim, "gurultu": len(self.gurultu), "sahipsiz": self.sahipsiz,
                "sahipsiz_kopma": self.sahipsiz_kopma, "abone_red": self.abone_red, "hizli": self.hizli_say,
                "bildirim_gunluk": round(self.bildirim_gunluk),
                "kopuk_sn": 0 if self.bagli else round(time.time() - self._son_bagli),
                "parca": sum(1 for k in self._gorev if self._p_cuzdan(k)) or (1 if self.cuzdanlar else 0),
                "parca_bagli": sum(1 for v in self._p_bagli.values() if v)}
