"""ETRE v2 MOTOR — tek süreç, tek olay döngüsü. Bütün bileşenleri kurar, sinyalleri yönlendirir, döngüleri çalıştırır.

Akış:
  zincir (oda: Helius WS, aday: ikinci sağlayıcı WS) ─┐
  FOMO akışı (tüm FOMO trader'ları, 15 sn gecikme)  ─┼─> sinyal tablosu -> spot lab (gölge, herkes)
                                                       └─> spot masa (yalnız oda/deneme)
  Hyperliquid (WS ilk 10 oda + katmanlı yoklama)    ───> sinyal tablosu -> kaldıraç lab + kaldıraç masa
Ayar değişikliği motoru durdurmaz (2 sn'de uygulanır). Kod değişikliğinde gözetmen (calistir.py) içe aktarma testinden
sonra motoru yeniden başlatır; durum veritabanında olduğu için kayıp olmaz, fiyat boşlukları mumlarla oynatılır.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import sys
import threading
import time
import traceback
from collections import deque

from . import SURUM, VERI
from .ayar import Ayar
from .db import ANA_BEKLE_MS, ARSIV, ARSIV_SEMA, DB
from .fiyat import Fiyat
from .fomo import FomoAkis, FomoApi
from .hl.api import HL, durum_gecerli, pozisyonlar
from .hl.borsa import Borsa
from .hl.izle import KaldiracIzleyici
from .kadro import Kadro
from .kaldirac.gecmis import GecmisDoldurma
from .kaldirac.cep import KalCep
from .kaldirac.liste_secim import ListeSecim
from .kaldirac.lab import KaldiracLab
from .kaldirac.korunma_lab import KorunmaLab
from .kaldirac.secim import Secim
from .kaldirac.trend import Trend
from .kaldirac.uzlasi import Uzlasi
from .kaldirac.masa import KaldiracMasa
from .kasa import TARAFLAR, Kasa
from .risk import Risk
from .kesif import Kesif
from .sim import Dolum
from .spot.cep import SpotCep
from .spot.lab import SpotLab
from .spot.koruma import SolKoruma
from .spot.masa import SpotMasa
from .trader import IZLENIR, KOPYALANIR, Kayit
from .yasak import KopyaYasak
from .yardim import Gorevler, dongu, kayit_kur
from .zincir import USDC as USDC_MINT
from .zincir import WSOL as WSOL_MINT
from .zincir.cuzdan import EvmCuzdan, SolanaCuzdan
from .zincir.izleyici import Izleyici
from .zincir.pumpakis import PumpAkis
from .kalite import Kalite
from .zincir.jupiter import Jupiter
from .zincir.rpc import GENEL, GENEL_WS, GENEL_WS_PARCA, Bolusum, Rpc, UcSecici, ws_adresi
from .zincir.yurutucu import Yurutucu

log = logging.getLogger("motor")


def dogrudan_telegram(ayar, metin: str) -> bool:
    """12 Kas: veritabanından ve haberciden BAĞIMSIZ tek Telegram mesajı (veritabanı bozukken uyarı ancak böyle gider).
    Hata yutulur."""
    try:
        import urllib.parse
        import urllib.request
        jeton = (ayar.get("anahtar.telegram_token") or "").strip()
        sohbet = str(ayar.get("anahtar.telegram_chat_id") or "").strip()
        if not jeton or not sohbet:
            return False
        veri = urllib.parse.urlencode({"chat_id": sohbet, "text": metin[:900]}).encode()
        with urllib.request.urlopen(f"https://api.telegram.org/bot{jeton}/sendMessage", data=veri, timeout=10) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        log.warning("doğrudan Telegram uyarısı gönderilemedi")
        return False


KAPANIS_BEKLE_SN = 25        # kapanışta uçuştaki gerçek emirlerin bitmesi için en uzun bekleme


class _AdayRpc:
    """Aday izleyici: imza sorgusu Helius'a (Chainstack ücretsiz plan getSignaturesForAddress'i reddeder),
    işlem çözümü Chainstack'e. 11 Kas: yan yol (rpc3, ör. Alchemy ücretsiz) tanımlıysa ve kotası dolu değilse işlem çözümü
    önce oraya; hata verirse eski yola düşer. Chainstack kotası aday WS bildirimiyle değil bu çağrılarla bitiyordu."""

    def __init__(self, helius, rpc2, rpc3=None):
        self.helius, self.rpc2, self.rpc3 = helius, rpc2, rpc3

    def _yan(self):
        return self.rpc3 if (self.rpc3 is not None and self.rpc3.url_fn() and not self.rpc3.kota_dolu()) else None

    async def call(self, method: str, params: list | None = None, tries: int = 3):
        y = self._yan()
        if y is not None and method != "getSignaturesForAddress":
            try:
                return await y.call(method, params, tries)
            except Exception:  # noqa: BLE001
                pass
        r = self.helius if method == "getSignaturesForAddress" or not self.rpc2.url_fn() else self.rpc2
        return await r.call(method, params, tries)

    async def tx(self, imza: str, tries: int = 5):
        y = self._yan()
        if y is not None:
            try:
                r = await y.tx(imza, tries)
                if r:
                    return r
            except Exception:  # noqa: BLE001
                pass
        return await (self.rpc2 if self.rpc2.url_fn() else self.helius).tx(imza, tries)


class Motor:
    def __init__(self):
        self.ayar = Ayar()
        self.db = DB()
        self.arsiv = DB(ARSIV, ARSIV_SEMA)
        self.dolum = Dolum()
        A = self.ayar
        self.helius = Rpc(lambda: A.get("anahtar.helius_rpc"), "helius", rps=8)
        # 12 Kas: ikinci sağlayıcının yedek uçları (anahtar.rpc2_ek, virgülle): etkin ucun aylık kotası dolunca sıradakine geçilir
        self.rpc2_uc = UcSecici(lambda: [A.get("anahtar.rpc2_http") or ""] + str(A.get("anahtar.rpc2_ek") or "").split(","),
                                Rpc.AYLIK_KOTA_SN)
        self.rpc2 = Rpc(self.rpc2_uc.url, "rpc2", rps=12)
        self.genel = Rpc(lambda: GENEL, "genel", rps=2, yedek=None)
        # 11 Kas: yan yol (anahtar.rpc3_http, ör. Alchemy ücretsiz): yalnız aday izleyici (WS + işlem çözümü); genel trafik yok
        self.rpc3 = Rpc(lambda: A.get("anahtar.rpc3_http"), "rpc3", rps=6, yedek=None)   # ücretsiz 300 CU/sn; getTransaction 40 CU
        self.rpc = Bolusum(self.helius, self.rpc2, self.genel)
        self.jup = Jupiter(A)
        self.hl = HL()
        self.fiyat = Fiyat(self.db, self.jup, self.rpc, hl_mid=self.hl.mid)
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(A, self.db, self.fiyat)
        self.risk = Risk(self)                       # v3: kanıta bağlı boyutlama (risk.aktif)
        self.spot_cuzdan = SolanaCuzdan()
        self.kal_cuzdan = EvmCuzdan()
        self.hl.oncelik = lambda: {(self.kal_cuzdan.adres or '').lower()} - {''}   # 12 Ara: gerçek hesabın HL okumaları öne geçer
        self.rpc_islem = Bolusum(self.helius, self.rpc2, self.genel, oncelikli=True)   # 11 Kas: gerçek işlem yolu
        self.yurutucu = Yurutucu(A, self.db, self.rpc_islem, self.jup, self.spot_cuzdan, self.fiyat)
        self.borsa = Borsa(self.kal_cuzdan, self.hl)
        self.fomo_api = FomoApi(A)
        self.fomo = FomoAkis(A, self._akis)
        # 25 Eki: Helius kotası dolunca ana oda izleyicisi ikinci sağlayıcının WS'ine geçer (24 Eki 22:33'ten 2 saat ölüydü)
        def kota_bildir(neden):
            now = time.time()
            self.db.meta_yaz("helius_kota_ts", now)
            if now - float(self.db.meta("helius_kota_uyari") or 0) >= 86400:   # kota ay sonuna dek dolu kalır: günde bir
                self.db.meta_yaz("helius_kota_uyari", now)
                self.db.olay("uyari", f"Helius kotası doldu ({neden}): ana oda izleme ve RPC yedek sağlayıcıda", onem=3)
        self.helius.kota_bildir = kota_bildir
        self.helius.kota_ts = float(self.db.meta("helius_kota_ts") or 0)

        # 10 Kas: Chainstack aylık kotası doldu (HTTP 403 'monthly quota'): aday izleyici 11:33'ten beri bağlanamıyordu.
        # İkinci sağlayıcının kotası dolunca da herkese açık WS'ye geçilir (bağlantı başına ≤100 abonelik -> parçalı).
        def rpc2_kota_bildir(neden):
            now = time.time()
            # 7 Ara: hangi uca ait olduğu bilinmeyen kota yanıtı (aday WS reddi: url yok) uç değiştikten hemen sonra gelirse ESKİ
            # ucun geç yanıtıdır. Önceden 'etkin uç' (az önce geçilen sağlam yedek) dolu işaretleniyordu -> iki uç birden dolu,
            # aday izleyici 6 saat kapalı (4, 6, 7 Ara; ilk uç aylık RU kotasında, ikincisi sağlam). Yok sayılır.
            if self.rpc2.kota_url is None and now - float(getattr(self, "_rpc2_gecis_ts", 0.0)) < 180:
                self.rpc2.kota_ts = 0.0
                log.info("rpc2: uç değişiminden hemen sonra gelen uçsuz kota yanıtı (%s) eski uca sayıldı", neden)
                return
            # 12 Kas: başka uç varsa (rpc2_ek) ona geçilir, sağlayıcı kullanımda kalır; hepsi doluysa eski davranış
            onceki = self.rpc2_uc.aktif
            baska = self.rpc2_uc.doldu(self.rpc2.kota_url)
            self.db.meta_yaz("rpc2_kota_url", self.rpc2_uc.dolu)
            if baska:
                self.rpc2.kota_ts = 0.0
                if self.rpc2_uc.aktif != onceki:       # eski uca ait geç gelen kota yanıtı yeniden olay üretmesin
                    self._rpc2_gecis_ts = now
                    log.warning("rpc2: ucun kotası doldu (%s) -> sıradaki uca geçildi", neden)
                    # 7 Ara: dolu uç 6 sa'te bir yeniden denenir (aylık kota ay boyu dolu) -> Telegram'a günde en çok bir kez
                    if now - float(self.db.meta("rpc2_gecis_uyari") or 0) >= 86400:
                        self.db.meta_yaz("rpc2_gecis_uyari", now)
                        self.db.olay("uyari", "İkinci RPC (Chainstack): bir ucun kotası doldu, sıradaki uca geçildi", onem=2)
                return
            self.db.meta_yaz("rpc2_kota_ts", now)
            if now - float(self.db.meta("rpc2_kota_uyari") or 0) >= 86400:
                self.db.meta_yaz("rpc2_kota_uyari", now)
                self.db.olay("uyari", f"İkinci RPC (Chainstack) kotası doldu ({neden}): aday izleme ve işlem okuma "
                                      f"herkese açık Solana RPC'de", onem=3)
        self.rpc2.kota_bildir = rpc2_kota_bildir
        self.rpc2.kota_ts, self.rpc2.kota_sure = float(self.db.meta("rpc2_kota_ts") or 0), Rpc.AYLIK_KOTA_SN
        try:
            kayitli = self.db.meta("rpc2_kota_url")
            if isinstance(kayitli, str):
                kayitli = json.loads(kayitli)
            if isinstance(kayitli, dict):
                self.rpc2_uc.dolu = {str(k_): float(v) for k_, v in kayitli.items()}
                # 7 Ara: iki uç 60 sn içinde dolu işaretlendiyse ikincisi yukarıdaki yarışın izi (eski ucun geç WS reddi) -> silinir
                sira = sorted(self.rpc2_uc.dolu.items(), key=lambda x: x[1])
                for (_, t0), (k1, t1) in zip(sira, sira[1:]):
                    if t1 - t0 < 60:
                        self.rpc2_uc.dolu.pop(k1, None)
                        log.warning("rpc2: yarışla dolu işaretlenen uç geri açıldı")
                if len(self.rpc2_uc.dolu) < len(kayitli):
                    self.db.meta_yaz("rpc2_kota_url", self.rpc2_uc.dolu)
            elif self.rpc2.kota_dolu() and A.get("anahtar.rpc2_http"):     # eski kayıt: dolu olan birincil uçtu
                self.rpc2_uc.dolu[UcSecici.ozet(A.get("anahtar.rpc2_http"))] = self.rpc2.kota_ts
            u0 = self.rpc2_uc.url()
            if u0 and self.rpc2_uc.bos(u0):
                self.rpc2.kota_ts = 0.0                # kotası dolmamış uç var: sağlayıcı kullanılabilir
        except Exception:  # noqa: BLE001
            log.exception("rpc2 uç kaydı okunamadı")

        def rpc3_kota_bildir(neden):
            now = time.time()
            self.db.meta_yaz("rpc3_kota_ts", now)
            if now - float(self.db.meta("rpc3_kota_uyari") or 0) >= 86400:
                self.db.meta_yaz("rpc3_kota_uyari", now)
                self.db.olay("uyari", f"Yan RPC (rpc3) kotası doldu ({neden}): aday izleme Chainstack / Helius yoluna döndü", onem=3)
        self.rpc3.kota_bildir = rpc3_kota_bildir
        self.rpc3.kota_ts, self.rpc3.kota_sure = float(self.db.meta("rpc3_kota_ts") or 0), Rpc.AYLIK_KOTA_SN

        def rpc2_ws():
            # Kota doluyken herkese açık WS yalnız ayar açıksa (rpc.aday_genel_ws): pump akışı da o ucu kullanıyor ve IP payı
            # paylaşılıyor (10 Kas 21:34 denemesi: aday 5 parça bağlanınca pump'ın 4 bağlantısı 429). Kapalıyken aday yalnız
            # Helius denetimiyle (5 dk'da bir, en çok 60 cüzdan) izlenir — 11:33'ten beri olduğu gibi, ama 30 sn'lik 403 döngüsü yok.
            genel = GENEL_WS if A.get("rpc.aday_genel_ws") else ""
            if self.rpc2.kota_dolu():
                return genel
            u = self.rpc2_uc.url()
            if u and u != str(A.get("anahtar.rpc2_http") or "").strip():
                return ws_adresi(u) or genel            # yedek uç etkin: WS adresi aynı uçtan türetilir
            return A.get("anahtar.rpc2_ws") or ws_adresi(A.get("anahtar.rpc2_http")) or genel

        def rpc3_ws():
            if not A.get("anahtar.rpc3_http") or self.rpc3.kota_dolu():
                return ""
            # 11 Kas canlı deneme: Alchemy ücretsiz planı Solana WS aboneliği vermiyor (logsSubscribe 'not found', streaming ucu 403)
            # -> WS yalnız anahtar.rpc3_ws AÇIKÇA verilirse; yoksa rpc3 yalnız HTTP (aday işlem çözümü)
            return A.get("anahtar.rpc3_ws") or ""

        def aday_ws():
            return rpc3_ws() or rpc2_ws()

        def aday_kota(n):
            url = aday_ws()
            if url == GENEL_WS or not url:
                return None
            if url == rpc3_ws():
                return self.rpc3.kota_isaretle(f"aday WS: {n}", Rpc.AYLIK_KOTA_SN)
            return self.rpc2.kota_isaretle(f"aday WS: {n}", Rpc.AYLIK_KOTA_SN)

        def oda_ws():
            if self.helius.kota_dolu() and (A.get("anahtar.rpc2_ws") or A.get("anahtar.rpc2_http")):
                return rpc2_ws()
            return ws_adresi(A.get("anahtar.helius_rpc"))

        def parca(url):
            return GENEL_WS_PARCA if url == GENEL_WS else 0

        def oda_kota(neden):
            """Reddeden sağlayıcıyı işaretle: o an Helius'a bağlanılıyorsa Helius (eski davranış), değilse ikinci."""
            url = oda_ws()
            if url == GENEL_WS:
                return                                 # herkese açık uçta kota yok (hız sınırı bekle-yeniden ile çözülür)
            if url == ws_adresi(A.get("anahtar.helius_rpc")):
                self.helius.kota_isaretle(f"oda WS: {neden}")
            else:
                self.rpc2.kota_isaretle(f"oda WS: {neden}", Rpc.AYLIK_KOTA_SN)
        self.izleyici_oda = Izleyici("oda", oda_ws, self.rpc,
                                     self.fiyat.sol_usd, self._zincir, denetim_sn=600, oncelik_fn=self._oncelikli, db=self.db,
                                     kota_fn=oda_kota, parca_fn=parca)
        self.pump_akis = PumpAkis(self)               # 25 Eki: pump.fun + PumpSwap tek abonelik (ücretsiz, sınırsız cüzdan)
        self.kalite = Kalite(self)                    # 25 Eki: veri kalitesi bekçisi (5 dk; uyarı -> olay/Telegram, /api/saglik)
        from .bekci import Bekci
        self.bekci = Bekci(self)                      # 9 Kas: kural / değişiklik bekçisi, giriş kaybı, sinyal arşivi
        self.izleyici_aday = Izleyici("aday", aday_ws,
                                      _AdayRpc(self.helius, self.rpc2, self.rpc3), self.fiyat.sol_usd, self._zincir,
                                      denetim_sn=10800, abone_paket=1, abone_ara=0.45, denetim_maks=60, db=self.db,
                                      kota_fn=aday_kota, parca_fn=parca, oncelik_fn=self._oncelikli,
                                      # 12 Kas: kotalı sağlayıcıda her bildirim kotadan düşer -> günlük bildirim bütçesi
                                      butce_fn=lambda: A.get("rpc.aday_bildirim_gun"), gurultu_dk=12)
        self.kal_izle = KaldiracIzleyici(A, self.hl, self._kal_olay, self.arsiv_hl_dolum)
        self.yasak = KopyaYasak(self)           # 3 Ara: engelli trader'lar (elle + büyük zarar); gerçek giriş yok, gölge sürer
        self.spot_masa = SpotMasa(self)
        self.spot_lab = SpotLab(self)
        self.spot_cep = SpotCep(self)                 # 28 Kas: spot cepleri (çekirdek + koşucu) ve dönem anahtarı
        self.kal_masa = KaldiracMasa(self)
        self.kal_lab = KaldiracLab(self)
        self.kal_korunma = KorunmaLab(self)     # 24 Kas: net yön dengeleme lab kolu (kâğıt; gerçek emir yok)
        self.kal_secim = Secim(self)            # 6 Kas: seçimli kopya (kaldirac.secim_ana)
        self.kal_cep = KalCep(self)             # 28 Kas: kaldıraç cepleri (çekirdek + bant) ve dönem anahtarı
        self.kal_liste = ListeSecim(self)       # 3 Ara: liste cebinin cüzdan listesi (tarama / gözlem / çıkarma)
        self.spot_koruma = SolKoruma(self)      # 7 Ara: spot SOL koruması (spot.koruma_aktif)
        self.kal_trend = Trend(self)            # 5 Kas: ana masa trend modu (kaldirac.trend_ana)
        self.kal_uzlasi = Uzlasi(self)          # 30 Eki: toplu pozisyonlanma lab'ı (ön kayıt uzlasi_v1)
        self.kal_gecmis = GecmisDoldurma(self)
        self.kadro = {"spot": Kadro(self, "spot"), "kaldirac": Kadro(self, "kaldirac")}
        self.kesif = Kesif(self)
        from .uzun import Uzun
        self.uzun = Uzun(self)
        from .zincir.eslesme import CuzdanEslesme
        self.eslesme = CuzdanEslesme(self)
        self.hl_meta: dict[str, dict] = {}
        self.gorev = Gorevler()
        self.basladi = time.time()
        self.arkaplan = None
        from .yedek import Yedek
        # 11 Kas: anahtar yedeği (panel). 'self.yedek' DB yedek METODUNU ezip günlük veritabanı yedeğini bozuyordu -> ayrı ad
        self.anahtar_yedek = Yedek(self)
        self.haberci = None
        self.sunucu = None
        self.say = {"sinyal_zincir": 0, "sinyal_akis": 0, "sinyal_hl": 0, "mukerrer": 0}

    # ------------------------------------------------------------------ sinyal alımı
    def _sinyal_yaz(self, s: dict) -> int | None:
        try:
            return self.db.ekle("sinyal", s)
        except Exception as e:  # noqa: BLE001  (uid UNIQUE: aynı sinyal ikinci kez)
            if "UNIQUE" in str(e):
                self.say["mukerrer"] += 1
                return None
            raise

    async def _sinyal_yaz_bekle(self, s: dict, deneme: int = 40) -> int | None:
        """10 Kas: veritabanı yazma kilidi başka bir yazıcıdaysa (iş parçacığı, dış araç) sinyal KAYBOLMAZ: döngüyü
        bloklamadan 0,5 sn arayla yeniden denenir. Önceden "database is locked" sinyali düşürüyordu (9 Kas: 40 sinyal).
        12 Kas: her denemede SQLite'ın kendi meşgul beklemesi 0,25 sn (önceden 10 sn: 8 deneme döngüyü ~80 sn dondurabilirdi);
        bekleme asyncio.sleep ile, toplam ~20 sn."""
        for i in range(deneme):
            try:
                try:
                    self.db.c.execute("PRAGMA busy_timeout=250")
                    return self._sinyal_yaz(s)
                finally:
                    self.db.c.execute(f"PRAGMA busy_timeout={ANA_BEKLE_MS}")
            except Exception as e:  # noqa: BLE001
                if "locked" not in str(e).lower() and "busy" not in str(e).lower():
                    raise
                self.say["kilitli"] = self.say.get("kilitli", 0) + 1
                if i == deneme - 1:
                    log.error("sinyal yazılamadı (veritabanı %d denemede kilitli): %s", deneme, s.get("uid"))
                    raise
                await asyncio.sleep(0.5)
        return None

    def _izlenir(self, t: dict | None, cikis: bool) -> bool:
        """IZLENIR durumdaki trader'ın her sinyali; izlemeden çıkmış ama açık pozisyonu kalmış trader'ın
        yalnız çıkış sinyali (satış/kapatma) işlenir: pozisyon trader'la birlikte kapanır, yetim kalmaz."""
        if not t:
            return False
        if t["durum"] in IZLENIR:
            return True
        # 10 Kas: taraf koşulu -> ix_poz_acik_trader kullanılır (önceden trader'ın bütün pozisyonları taranıyordu: 170 yavaş çağrı)
        return cikis and bool(self.db.val("SELECT 1 FROM pozisyon WHERE taraf=? AND trader_id=? AND durum IN ('acik','aciliyor')"
                                          " LIMIT 1", (t["taraf"], t["id"]), 0))

    def _ilk_mi(self, tid: int, mint: str, ts: float, sid: int, trade: str | None = None, kaynak: str | None = None) -> bool:
        """Yeni bir işlemin ilk alımı mı: trader'ın bu tokendan son TAM çıkışından (zincir satışı, oran ≥ 0.98) ya da
        24 saat öncesinden (hangisi yeniyse) beri önceki alımı yok. Toz alımlar (spot.min_trader_usd altı) sayılmaz:
        küçük deneme alımından sonraki asıl alım ilk sayılır.
        23 Eki: akış satışında oran yok -> akış-yalnız trader'ın tam çıkışı hiç görülmüyordu, yeniden giriş hep atlanıyordu.
        Akış alımının tradeId'si (trade) önceki sinyallerinkinden farklıysa önceki işlem kapanmıştır: çıkış = o işlemin
        son sinyali (25 dk ölçüm: ek alım 32/33 aynı numara, tam çıkış sonrası giriş yeni numara)."""
        cikis = self.db.val("SELECT MAX(ts) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='sell' AND oran>=0.98"
                            " AND ts<=?", (tid, mint, ts), 0) or 0
        if trade:
            onceki = self.db.val("SELECT MAX(ts) FROM sinyal WHERE trader_id=? AND varlik=? AND id<>? AND ts<=?"
                                 " AND json_extract(ekstra,'$.trade') IS NOT NULL AND json_extract(ekstra,'$.trade')<>?",
                                 (tid, mint, sid, ts, trade), 0) or 0
            cikis = max(cikis, onceki)
        toz = float(self.ayar.get("spot.min_trader_usd") or 0)
        # 10 Kas: zincir sinyali için AYNI alımın akış (FOMO) kopyası "önceki alım" sayılmaz. Akış yedeği zinciri 8 sn bekleyip
        # işleniyor; zincir sinyali daha geç gelirse (denetim) kendi alımının akış kopyası yüzünden 'ilk alım değil' diye
        # atlanıyordu (7 günde ≥3000$ 19 alım). Akış alımı gerçek alımdan en çok ~90 sn sonra bildirilir.
        ayni = " AND NOT (kaynak='akis' AND ts>=?)" if (kaynak or "").startswith("zincir") else ""
        return not self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='buy' AND id<>?"
                               " AND ts>=? AND ts>? AND ts<=? AND COALESCE(usd, 1e18)>=?" + ayni,
                               (tid, mint, sid, ts - 86400, cikis, ts + 1, toz) + ((ts - 90,) if ayni else ()), 0)

    async def _spot_isle(self, s: dict, t: dict):
        sid = await self._sinyal_yaz_bekle(s)
        if not sid:
            return
        s["id"] = sid
        self.kayit.son_islem(t["id"], s["ts"])
        ilk = s["yon"] == "buy" and self._ilk_mi(t["id"], s["varlik"], s["ts"], sid, (s.get("ekstra") or {}).get("trade"),
                                                    kaynak=s.get("kaynak"))
        # v3: önce ana masa (para yolu), sonra lab (ölçüm). Önceden masa lab gölgesinin yazılmasını bekliyordu.
        async def _lab():
            try:
                await self.spot_lab.sinyal(s, t, ilk)
            except Exception:  # noqa: BLE001
                log.exception("spot lab sinyal hatası")
        # 23 Kas (dış göz / Gemini, doğrulandı): alımda lab ölçümü masayla EŞZAMANLI başlar. Önceden lab, masanın gerçek alımının
        # (zincir onayı 5–25 sn) bitmesini bekliyor, gölge / gerçek teklif ikizi 'gec' sınırına takılıyordu (son 14 gerçek spot
        # işleminin 5'inde ikiz var). Masa lab'ı beklemez (para yolu aynı); satışta sıra eskisi gibi: önce masa.
        lab_gorev = self.gorev.baslat(_lab(), "spot_lab_sinyal") if (s["yon"] == "buy" and self.spot_masa.kopyalar(t)) else None
        if s["yon"] == "buy" and t.get("durum") == "elendi" and not self.spot_masa.kopyalar(t) and self.spot_masa.havuz():
            # 27 Kas: elenmiş trader'ın alımı kopyalanmıyor (spot.kopya_elendi) -> karar boş kalmasın, huni ölçümünde görünsün
            self.spot_masa._karar(sid, "atlandi", "elendi")
        if self.spot_masa.kopyalar(t) or s["yon"] == "sell":
            try:
                await self.spot_masa.sinyal(s, t, ilk)
            except Exception:  # noqa: BLE001
                log.exception("spot masa sinyal hatası")
        if lab_gorev is None:
            await _lab()

    async def _zincir(self, ev: dict):
        t = self.kayit.cuzdanla(ev["cuzdan"])
        if not self._izlenir(t, ev["yon"] == "sell"):
            return
        self.say["sinyal_zincir"] += 1
        sembol = (self.fiyat.bilgi.get(ev["mint"]) or {}).get("sembol")
        await self._spot_isle(dict(uid=ev["uid"], taraf="spot", trader_id=t["id"], ts=ev["ts"], alinan_ts=time.time(),
                                   yon=ev["yon"], varlik=ev["mint"], sembol=sembol, usd=ev.get("usd"),
                                   fiyat_usd=ev.get("fiyat_usd"), oran=ev.get("oran"), kaynak=ev["kaynak"],
                                   ekstra={"imza": ev.get("imza"), "kalan": ev.get("kalan"),
                                           **({"hizli": 1} if ev.get("hizli") else {})}), t)

    async def _akis(self, a: dict):
        t = self.kesif.akis_trader(a)
        if not self._izlenir(t, a.get("alertType") == "sell"):
            return
        if t["durum"] in IZLENIR:
            # cüzdanı bilinmiyorsa zincirden eşleştir (FOMO kredisi harcamaz). 24 Eki: tutar = BU alımın tutarı (ek alımda
            # positionValueUsd birikimli toplamdı -> zincir kotasyonuyla tutmuyor, doğru cüzdan eleniyordu)
            self.eslesme.akis(a, t, self._akis_alim_usd(a, t["id"], a.get("tokenAddress"))[0] if a.get("alertType") == "buy" else None)
        self.say["sinyal_akis"] += 1
        yon = a["alertType"]
        ts = (a.get("ts") or time.time() * 1000) / 1000
        mint = a["tokenAddress"]
        zincirde = t.get("cuzdan") and (t["cuzdan"] in self.izleyici_oda.cuzdanlar or
                                        t["cuzdan"] in self.izleyici_aday.cuzdanlar)
        if zincirde:
            # zincir izlemesi var: akış yalnız yedek -> 30 sn sonra, zincir yakalamadıysa işlenir (akışı bekletmeden)
            self.gorev.baslat(self._akis_yedek(a, t, yon, ts, mint), "akis_yedek")
            return
        # 24 Kas (Neon denetimi, doğrulandı): FOMO soketinin okuma döngüsü bu çağrıyı BEKLİYORDU; tek bir gerçek alım / yavaş RPC
        # (90 sn'ye kadar) bütün diğer trader'ların alarmlarını ve ayna satışlarını bekletiyordu. Artık trader başı sıralı görev:
        # aynı trader'ın alarmları sırayla (alım satıştan önce), farklı trader'lar birbirini beklemeden.
        kilitler = self.__dict__.setdefault("_akis_kilit", {})
        kilit = kilitler.setdefault(t["id"], asyncio.Lock())

        async def _sirali():
            async with kilit:
                try:
                    await self._akis_isle(a, t, yon, ts, mint)
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001  (eskiden fomo.py'deki try/except yakalıyordu)
                    log.exception("akış alarmı işlenemedi")
        self.gorev.baslat(_sirali(), "akis_isle")

    async def _akis_yedek(self, a, t, yon, ts, mint):
        """Zincirde izlenen trader'ın akış alarmı yedektir. Alım: ts + spot.akis_yedek_sn (8; zincir sinyali p90 ~8 sn)
        içinde zincir görmediyse akış işlenir (22 Eki: 30 sn bekleme 20 sn sınırına hep takılıyordu). Satış: 30 sn
        (zincir satışı oranlı; erken akış satışı + geç zincir satışı çift satış olmasın). Cüzdan doğrulaması 30 sn'de."""
        def gordu() -> bool:
            return bool(self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon=? AND ts>=?"
                                    " AND kaynak LIKE 'zincir%'", (t["id"], mint, yon, ts - 120), 0))
        bekle = float(self.ayar.get("spot.akis_yedek_sn") or 8) if yon == "buy" else 30.0
        await asyncio.sleep(max(2.0, ts + bekle - time.time()))
        erken = gordu()
        if not erken:
            await self._akis_isle(a, t, yon, ts, mint)
        elif yon == "sell" and a.get("realizedPnlUsd") is not None:
            # 23 Eki: satışı zincir yakaladı, akış işlenmiyor; trader'ın kendi kârı (P2 kendi) yalnız akışta var -> zincir satışına yaz
            # 24 Eki: birikimli değerin bu satışa düşen payı (pnl) + birikimli (pnl_top) ve tradeId (sonraki satışlar için)
            try:
                pn = self._akis_pnl(t["id"], mint, a.get("tradeId"), float(a["realizedPnlUsd"]))
                self.db.x("UPDATE sinyal SET ekstra=json_set(json_set(json_set(COALESCE(ekstra,'{}'),'$.pnl',?),'$.pnl_top',?),"
                          "'$.trade',?) WHERE id=(SELECT id FROM sinyal"
                          " WHERE trader_id=? AND varlik=? AND yon='sell' AND ts>=? AND kaynak LIKE 'zincir%'"
                          " AND json_extract(COALESCE(ekstra,'{}'),'$.pnl') IS NULL ORDER BY ABS(ts-?) LIMIT 1)",
                          (pn["pnl"], pn["pnl_top"], a.get("tradeId"), t["id"], mint, ts - 120, ts))
            except (TypeError, ValueError):
                pass
        await asyncio.sleep(max(0.0, ts + 30 - time.time()))
        try:
            self.eslesme.dogrula(self.kayit.get(t["id"]), erken or gordu())   # akış ↔ zincir tutarlı mı
        except Exception:  # noqa: BLE001
            log.exception("cüzdan doğrulama")

    async def _akis_isle(self, a, t, yon, ts, mint):
        usd = None
        # tradeId = FOMO'nun pozisyon ömrü numarası (ek alım/kısmi satış aynı; tam çıkış sonrası yeni giriş yeni numara) -> _ilk_mi
        trade = a.get("tradeId")
        ekstra = {"metin": a.get("text"), "trade": trade}
        try:
            if yon == "buy":
                usd, ekstra["poz_usd"] = self._akis_alim_usd(a, t["id"], mint)
            elif a.get("realizedPnlUsd") is not None:
                ekstra.update(self._akis_pnl(t["id"], mint, trade, float(a["realizedPnlUsd"])))
        except (TypeError, ValueError):
            pass
        fiyat_usd = None
        if yon == "buy" and a.get("txHash"):
            # 12 Kas (kullanıcı: "15 sn geç gelse bile satmamış ve hâlâ aldığı yerdeyse girelim"): FOMO 1 Kas'tan beri
            # bütün anahtarlara 15 sn gecikmeli -> fiyatsız akış alımı 15 sn sınırına hep takılıyordu. Alarmın işlemi
            # zincirden okunur: trader'ın gerçek alış fiyatı (sinyal fiyatlı olur, masa bandı karar verir: gecikmede
            # en çok +%2,5) ve şu anki bakiyesi (yarıdan fazlasını sattıysa girilmez). Lab'ın 15 sn kuralı değişmez.
            try:
                z = await asyncio.wait_for(self._akis_zincir(a, t, mint), timeout=8)
            except Exception:  # noqa: BLE001
                z = None
            if z:
                fiyat_usd = z.pop("fiyat_usd")
                ekstra.update(z)
        await self._spot_isle(dict(uid=f"akis:{a.get('eventId') or a.get('id')}", taraf="spot", trader_id=t["id"], ts=ts,
                                   alinan_ts=time.time(), yon=yon, varlik=mint, sembol=a.get("token"), usd=usd,
                                   fiyat_usd=fiyat_usd, oran=None, kaynak="akis", ekstra=ekstra), t)

    async def _akis_zincir(self, a: dict, t: dict, mint: str) -> dict | None:
        """Akış alımının zincirdeki işlemi: {fiyat_usd, akis_zincir: True, trader_satti_gec: bool} ya da None."""
        from .zincir import FOMO_ROLE
        from .zincir.ayristir import takas_usd, trader_takas
        rpc = self.izleyici_aday.rpc                    # yan yol (Alchemy) önce, sonra Chainstack / Helius
        tx = await rpc.tx(a["txHash"], 3)
        if not tx:
            return None
        cuzdan = t.get("cuzdan")
        if not cuzdan:
            keys = ((tx.get("transaction") or {}).get("message") or {}).get("accountKeys") or []
            cuzdan = next((k["pubkey"] for k in keys if isinstance(k, dict) and k.get("signer")
                           and k.get("pubkey") != FOMO_ROLE), None)
        p = trader_takas(tx, cuzdan) if cuzdan else None
        if not p or p["yon"] != "buy" or p["mint"] != mint or not p["miktar"]:
            return None
        usd = takas_usd(p, await self.fiyat.sol_usd())
        if not usd:
            return None
        out = {"fiyat_usd": usd / p["miktar"], "akis_zincir": True, "trader_satti_gec": False, "alinan": p["miktar"]}
        try:
            r = await rpc.call("getTokenAccountsByOwner", [cuzdan, {"mint": mint},
                                                          {"encoding": "jsonParsed", "commitment": "confirmed"}])
            bakiye = sum(float((((v.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info", {})
                               .get("tokenAmount", {}).get("uiAmount") or 0) for v in (r or {}).get("value") or [])
            if p.get("kalan") and bakiye < p["kalan"] * 0.5:
                out["trader_satti_gec"] = True
            out["trader_bakiye"] = bakiye
        except Exception:  # noqa: BLE001
            pass                                         # bakiye okunamadı: bant yine korur
        return out

    def _akis_alim_usd(self, a: dict, tid: int, mint: str):
        """Akış alımının tutarı: positionValueUsd o anki TOPLAM pozisyon -> aynı işlemdeki (tradeId) önceki değerden farkı.
        Döner (alım tutarı, toplam pozisyon)."""
        try:
            poz = float(a.get("positionValueUsd") or a.get("usdValue") or 0) or None
        except (TypeError, ValueError):
            return None, None
        onceki = self._akis_birikimli(tid, mint, a.get("tradeId"), "buy", "poz_usd")
        return ((poz - onceki) if poz and onceki is not None and poz > onceki else poz), poz

    def _akis_birikimli(self, tid: int, mint: str, trade, yon: str, alan: str):
        """Aynı FOMO işlemindeki (tradeId) önceki akış sinyalinin birikimli alanı (yoksa None)."""
        if not trade:
            return None
        v = self.db.val(f"SELECT json_extract(ekstra,'$.{alan}') FROM sinyal WHERE trader_id=? AND varlik=? AND yon=?"
                        " AND json_extract(ekstra,'$.trade')=? ORDER BY ts DESC, id DESC LIMIT 1", (tid, mint, yon, trade))
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    def _akis_pnl(self, tid: int, mint: str, trade, birikimli: float) -> dict:
        """24 Eki: realizedPnlUsd aynı işlemde BİRİKİMLİ (2072 -> 4883 -> 7441); 'pnl' = bu satışın payı, 'pnl_top' = birikimli."""
        onceki = self._akis_birikimli(tid, mint, trade, "sell", "pnl_top")
        return {"pnl": birikimli - (onceki or 0.0), "pnl_top": birikimli}

    async def _kal_olay(self, e: dict):
        t = self.kayit.adla("kaldirac", e["adres"]) or self.kayit.kimlikle("kaldirac", e["adres"])   # 3 Ara: dizinden (tarama yok)
        if not self._izlenir(t, e["eylem"] in ("close", "reduce", "flip")):
            return
        self.say["sinyal_hl"] += 1
        sid = await self._sinyal_yaz_bekle(dict(uid=f"hl:{e['adres']}:{e['coin']}:{int(e['ts']*1000)}", taraf="kaldirac",
                                    trader_id=t["id"], ts=e["ts"], alinan_ts=time.time(), yon=e["eylem"],
                                    varlik=e["coin"], sembol=e["coin"], usd=abs(e["sonra"] - e["once"]) * (e["px"] or 0),
                                    fiyat_usd=e.get("giris") or e.get("px"), oran=(e["sonra"] / e["once"]) if e["once"] else None,
                                    kaynak=e["kaynak"], ekstra={"yon": e["yon"], "kaldirac": e.get("kaldirac"),
                                                                "once": e["once"], "sonra": e["sonra"],
                                                                "hesap": e.get("hesap"),
                                                                # 13 Kas: görme gecikmesi üst sınırı (hl-tws: işlemin borsa zamanından)
                                                                "gec_ust": e.get("gec_ust")}))
        if not sid:
            return
        self.kayit.son_islem(t["id"], e["ts"])
        try:                                          # v3: önce ana masa (para yolu), sonra lab (ölçüm)
            # 2 Ara (kontrol): masa olayı yerinde değiştiriyor (masa.py e.update(kaldirac=secim_kaldirac, ...)); aynı sözlük
            # sonra lab'a gidince kopyalanan işlemin gölgesi trader kaldıracı yerine 2x açılıyordu -> 'ana' ikizinin stopu fiyatta
            # %6 yerine %15 (gerçek doğru kuralla %6'da stop olurken ikiz '+%38' gösteriyordu). Masaya kopya verilir.
            await self.kal_masa.olay(dict(e), t, sid)
        except Exception:  # noqa: BLE001
            log.exception("kaldıraç masa olay hatası")
        try:
            await self.kal_lab.olay(e, t, sid)
        except Exception:  # noqa: BLE001
            log.exception("kaldıraç lab olay hatası")
        try:
            await self.kal_uzlasi.olay(e, t)
        except Exception:  # noqa: BLE001
            log.exception("kaldıraç uzlaşı olay hatası")

    async def kolscan_tur(self):
        if self.ayar.get("kolscan.acik"):
            await self.kesif.kolscan()

    async def kal_mutabakat(self):
        """Güvenlik ağı: açık kaldıraç pozisyonunun (ana + lab) trader'ında o coin artık yoksa ya da yön tersse
        (art arda 2 okuma, ≥4 dk arayla) kapanışı kaçırmışız demektir (ör. yeniden başlatma sırasında kapattı:
        izleyici ilk okumayı taban alır, olay üretmez) -> sentetik close olayı (lab + masa birlikte kapanır)."""
        import json as _json
        iz, now, yapilan = self.kal_izle, time.time(), set()
        for p in self.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter IN ('ana','lab') AND durum='acik'"
                           " AND acilis_ts<?", (now - 600,)):
            t = self.kayit.get(p["trader_id"])
            if not t:
                continue
            a, coin = t["kimlik"].lower(), p["varlik"]
            if (a, coin) in yapilan:
                continue
            st = iz.durum.get(a) if ":" not in coin and now - iz.son.get(a, 0) < 900 else None
            if st is None:
                try:
                    ham = await self.hl.durum(a, coin.split(":")[0] if ":" in coin else None)
                except Exception:  # noqa: BLE001
                    continue
                if not durum_gecerli(ham):               # 3 Ara: bozuk yanıt "trader'da yok" sayılmaz
                    continue
                st = pozisyonlar(ham)
            s = st.get(coin)
            dj = _json.loads(p["durum_json"] or "{}")
            if s and abs(s.get("szi") or 0) > 0 and ((s["szi"] > 0) == (p["yon"] == "long")):
                if dj.pop("hl_yok", None):
                    self.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("hl_yok"):
                dj["hl_yok"] = now
                self.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if now - float(dj["hl_yok"]) < 240:
                continue
            yapilan.add((a, coin))
            once = (p["kalan"] or p["miktar"] or 1.0) * (1 if p["yon"] == "long" else -1)
            log.info("kaldıraç mutabakatı (%s): %s %s trader'da yok -> kapanış (#%d)", p["defter"], a[:10], coin, p["id"])
            await self._kal_olay(dict(adres=a, coin=coin, eylem="close", yon=p["yon"], once=once, sonra=0.0,
                                      px=await self.hl.mid(coin) or p["son_fiyat"], kaldirac=p["kaldirac"], ts=now,
                                      kaynak="mutabakat"))
        try:
            await self.kal_dolum_mutabakat()
        except Exception:  # noqa: BLE001
            log.exception("kaldıraç dolum mutabakatı hatası")

    KAL_DOLUM_GEC_SN = 900      # 12 Kas: canlı izleyicinin işleyeceği taze dolumlara dokunma (çift uygulama olmasın)

    @staticmethod
    def kal_beklenen_oran(dolumlar: list, yon: str, bas_ms: int, son_ms: int) -> float:
        """Seçimli kopyada (boy sabit, azaltma oranla aynalanır) trader'ın dolumlarından bizde kalması gereken oran.
        Yalnız bizim yönümüzü kapatan dolumlar: 'Close Long/Short' kalan oranı (1 - sz/|başlangıç|) ile çarpar;
        tam kapama ya da yön değişimi 0 yapar (sonraki yeniden açılış eski pozisyonu geri getirmez)."""
        kapat, ters = ("Close Long", "Long > Short") if yon == "long" else ("Close Short", "Short > Long")
        fr = 1.0
        for x in sorted(dolumlar or [], key=lambda x: x.get("time") or 0):
            t = int(x.get("time") or 0)
            if t <= bas_ms or t > son_ms:
                continue
            d = x.get("dir") or ""
            if d == ters:
                return 0.0
            if d != kapat:
                continue
            try:
                sp, sz = abs(float(x.get("startPosition") or 0)), float(x.get("sz") or 0)
            except (TypeError, ValueError):
                continue
            if sp <= 0:
                continue
            fr *= max(0.0, 1 - sz / sp)
            if fr <= 1e-6:
                return 0.0
        return fr

    async def kal_dolum_mutabakat(self):
        """12 Kas: anlık pozisyon karşılaştırması (kal_mutabakat) trader'ın KAPATIP YENİDEN AÇTIĞINI ve kaçırılan kısmi
        azaltmaları göremiyordu (12 Kas 00:26–08:17 veritabanı takılmasında AERO 02:18'de tamamen kapandı, sonra yeniden
        açıldı; SPX 03:47'de %71 azaltıldı; bizde ikisi de %100 açık kaldı). Ana defterdeki seçimli kopya pozisyonları
        için trader'ın açılışımızdan bu yana (son 15 dk hariç) dolumlarından beklenen kalan oran hesaplanır; bizdeki
        etkin oran belirgin fazlaysa fark uygulanır. Yalnız fazlayı düzeltir (kendi çıkış kurallarımızın azalttığına dokunmaz)."""
        import json as _json
        now = time.time()
        son_ms = int((now - self.KAL_DOLUM_GEC_SN) * 1000)
        for p in self.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum='acik' AND acilis_ts<?",
                           (now - self.KAL_DOLUM_GEC_SN,)):
            dj = _json.loads(p["durum_json"] or "{}")
            # 6 Ara (Neon, doğrulandı): liste cebi dışarıda kalmıştı — trader'ın kaçırılan azaltması liste pozisyonunda düzeltilmiyordu
            if not (dj.get("secim") or dj.get("cep") == "liste") or ":" in (p["varlik"] or "") or not p["miktar"]:
                continue
            t = self.kayit.get(p["trader_id"])
            if not t:
                continue
            try:
                dol = [x for x in await self.hl.dolumlar(t["kimlik"], int(p["acilis_ts"] * 1000) + 1, son_ms)
                       if x.get("coin") == p["varlik"]]
            except Exception:  # noqa: BLE001
                continue
            beklenen = self.kal_beklenen_oran(dol, p["yon"], int(p["acilis_ts"] * 1000), son_ms)
            p = self.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if not p or p["durum"] != "acik":
                continue
            dj = _json.loads(p["durum_json"] or "{}")
            etkin = (p["kalan"] or 0) / p["miktar"] * (1 - float(dj.get("bek_az", 0.0)))
            if etkin - beklenen <= 0.05:
                # 12 Kas: bekleyen azaltması yarıyı geçmiş 10$ altı kırıntı yeni olay gelmeden de kapansın (_azalt kuralı)
                if float(dj.get("bek_az", 0.0)) >= 0.5:
                    await self.kal_masa._azalt(p, 0.0)
                continue
            ad_ = t.get("ad") or t["kimlik"][:10]
            if beklenen <= 0.02:
                log.warning("dolum mutabakatı: %s %s trader kapatmış (kaçırılmış) -> kapanış (#%d)", ad_, p["varlik"], p["id"])
                self.db.olay("sistem", f"Kaçırılan kapanış düzeltildi: {ad_} · {p['varlik']} {p['yon']} — trader pozisyonu "
                             f"kapatmıştı, bizimki açık kalmıştı.", "kaldirac", onem=2)
                await self.kal_masa._kapat(p, 1.0, "trader_kapatti")
            else:
                oran = 1 - beklenen / etkin
                log.warning("dolum mutabakatı: %s %s kaçırılan azaltma, kalan %.0f%% -> %.0f%% (#%d)", ad_, p["varlik"],
                            etkin * 100, beklenen * 100, p["id"])
                self.db.olay("sistem", f"Kaçırılan azaltma düzeltildi: {ad_} · {p['varlik']} — trader azaltmıştı, kalan "
                             f"%{etkin * 100:.0f} -> %{beklenen * 100:.0f}.", "kaldirac", onem=2)
                await self.kal_masa._azalt(p, oran)

    def arsiv_hl_dolum(self, adres: str, dolumlar: list):
        rows = []
        for f in dolumlar or []:
            try:
                rows.append((str(f.get("tid")), adres, int(f.get("time") or 0), f.get("coin"), float(f.get("px") or 0),
                             float(f.get("sz") or 0), f.get("side"), f.get("dir"), float(f.get("closedPnl") or 0),
                             float(f.get("fee") or 0), float(f.get("startPosition") or 0)))
            except (TypeError, ValueError):
                continue
        # 14 Kas (v3): arşiv yazımı arka planda (olay döngüsünü 0,5–1 sn kilitliyordu; sonucu beklenmez, seçim iş parçacığı okur)
        self.arsiv.xmany_arka("INSERT OR IGNORE INTO hl_dolum VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)

    # ------------------------------------------------------------------ kadro geri çağrıları
    def kadro_sonuc(self, taraf: str, tid: int, sonuc: float):
        self.risk.gecersiz(taraf)                     # v3: işlem kapandı -> kanıt karnesi yeniden hesaplanır
        try:
            self.kadro[taraf].ana_sonuc(tid, sonuc)
        except Exception:  # noqa: BLE001
            log.exception("kadro ana sonuç")

    def kadro_lab_sonuc(self, taraf: str, tid: int):
        try:
            self.kadro[taraf].hafif(tid)
        except Exception:  # noqa: BLE001
            log.exception("kadro lab sonuç")

    def _oncelikli(self) -> set:
        ids = {r["trader_id"] for r in self.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf='spot' AND"
                                                  " defter='ana' AND durum='acik'")}
        return {self.kayit.get(i)["cuzdan"] for i in ids if self.kayit.get(i) and self.kayit.get(i).get("cuzdan")}

    # ------------------------------------------------------------------ izleme setleri
    def izleme_esitle(self):
        A = self.ayar
        # 2 Ara: cüzdan aboneliği seviyesi + pump.fun hızlı yolu (sıcak ayar; seviye yeni bağlantıda geçerli)
        for iz in (getattr(self, "izleyici_oda", None), getattr(self, "izleyici_aday", None)):
            if iz is not None:
                iz.commitment = str(A.get("rpc.izleyici_commitment") or "confirmed")
                iz.hizli_acik = bool(A.get("rpc.izleyici_pump_hizli"))
                pa = getattr(self, "pump_akis", None)
                iz.havuz_fn = getattr(pa, "_havuz_bilgi", None)
        oda, aday, lab = {}, {}, {}
        # 30 Eki: havuz kopyada büyük alıcılar zincir slotlarında önce gelir (FOMO akışı 27 Eki'den beri ~45 sn geç:
        # cüzdanı bilinen büyük alıcının alımı zincirden ~2 sn'de yakalanır); elenmiş büyük alıcı da lab slotuna girer
        try:
            buyuk_id = self.kadro["spot"]._buyuk_alicilar(time.time(), doldur=False)
        except Exception:  # noqa: BLE001
            buyuk_id = set()
        buyuk = {}                      # cüzdan -> son büyük alım ts (5 Kas: slot yetmeyince en yakın zamanda alan öne)
        son_buyuk = getattr(self.kadro["spot"], "_buyuk", None) or {}
        for t in self.kayit.liste("spot", IZLENIR):
            if not t.get("cuzdan"):
                continue
            if t["id"] in buyuk_id and (t["durum"] != "elendi" or A.get("spot.kopya_elendi")):
                # 27 Kas (Neon denetimi): kopyalanmayan elenmiş trader büyük alıcı önceliğiyle WS slotu tutmasın
                buyuk[t["cuzdan"]] = son_buyuk.get(t["id"], 0.0)
            if t["durum"] in KOPYALANIR:
                oda[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]
            elif t["durum"] == "aday":
                aday[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]
            elif t["durum"] == "izleniyor" or (t["durum"] == "elendi" and t["id"] in buyuk_id and A.get("spot.kopya_elendi")):
                lab[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]
        for w in self._oncelikli():
            oda.setdefault(w, w[:6])
        # uzun dönem keşif kohortu (ve kontrol grubu) zincir izleme slotlarına önce girer: lab ölçümü onlara bağlı
        # 27 Kas: korunan keşif kaynakları (lab_spot.koru_kaynak: Kolscan, uzun-gt) da kohortla aynı öncelikte (puan 35'te
        # takılıp slot dışında kalıyor, gölge biriktiremiyordu)
        koru_k = set(A.get("lab_spot.koru_kaynak") or ())
        kohort = {t["cuzdan"] for t in self.kayit.liste("spot", IZLENIR) if t.get("cuzdan")
                  and ('"kohort": "uzun' in (t.get("param") or "") or t.get("kaynak") in koru_k)}
        aday_lst = sorted(aday.items(), key=lambda x: (x[0] not in buyuk, -buyuk.get(x[0], 0.0), x[0] not in kohort))[: int(A.get("lab_spot.zincir_aday_max"))]
        # lab: kohort > FOMO akışında görünmeyen (başka ölçüm yolu yok: Kolscan/GT) > FOMO trader'ı (puana göre)
        akista = {t["cuzdan"]: t for t in self.kayit.liste("spot", ("izleniyor",)) if t.get("cuzdan")}
        # 12 Kas: kopyalanabilir (puan ≥ spot.kopya_min_puan) trader'lar önce — havuz kopyasının sinyali pump akışında 17–40 sn,
        # FOMO'da 15+ sn geç geliyordu; cüzdan başı WS aboneliğinde ~1–2 sn
        mp = float(A.get("spot.kopya_min_puan") or 0)

        def kopyalanir(w):
            pu = (akista.get(w) or {}).get("puan")
            return pu is not None and float(pu) >= mp
        # 27 Kas (Neon S7, doğrulandı): yorum "kohort önce" derken anahtarda kopyalanabilirlik kohorttan önceydi -> ilk kadro turunda 35
        # puan alan uzun kohort trader'ları yüzlerce puan ≥45 FOMO trader'ının arkasına düşüp slot dışında kalabiliyordu.
        lab_lst = sorted(lab.items(), key=lambda x: (x[0] not in buyuk, -buyuk.get(x[0], 0.0), x[0] not in kohort,
                                                     not kopyalanir(x[0]),
                                                     str((akista.get(x[0]) or {}).get("kaynak") or "").startswith("fomo"),
                                                     -float((akista.get(x[0]) or {}).get("puan") or 0)))
        lab_lst = lab_lst[: int(A.get("lab_spot.zincir_lab_max"))]
        if A.get("anahtar.rpc2_http") or A.get("anahtar.rpc3_http"):
            self.izleyici_oda.ayarla(oda)
            self.izleyici_aday.ayarla(dict(aday_lst + lab_lst))
        else:
            self.izleyici_oda.ayarla({**oda, **dict(aday_lst[:30])})
            self.izleyici_aday.ayarla({})
        kat = {}
        # 12 Kas: bireysel oda kopyası kapalıyken (kaldirac.trader_kopya false) 'oda' durumundaki trader kopyalanmıyor; 15 sn'lik
        # yoklamaları HL okuma kapasitesinin ~üçte birini yiyip asıl kopyalanan seçimli trader'ları geciktiriyordu -> aday hızı
        # (pozisyonumuz açık olan trader aşağıda yine en hızlı katmana alınır)
        oda_hizli = bool(A.get("kaldirac.trader_kopya"))
        for t in self.kayit.liste("kaldirac", ("izleniyor", "aday", "oda", "deneme")):
            kat[t["kimlik"]] = (("oda" if oda_hizli else "aday") if t["durum"] in KOPYALANIR
                                else ("aday" if t["durum"] == "aday" else "lab"))
        for p in self.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf='kaldirac' AND durum='acik'"):
            t = self.kayit.get(p["trader_id"])
            if t:
                kat[t["kimlik"]] = ("oda" if (t["durum"] in KOPYALANIR and oda_hizli) or t["kimlik"] not in kat
                                    else kat[t["kimlik"]])
        # 10 Kas akşam: seçimli kopyaya giren trader'lar (~95) 300 sn'lik lab katmanındaydı -> girişlerin görme gecikmesi
        # üst sınırı 128–384 sn. 60 sn'lik aday katmanına alınırlar (ağırlık ~+150/dk; ölçülen 454, sınır 1200).
        if A.get("kaldirac.secim_ana"):
            secilen = self.kal_secim.secilen
            for kim, k in list(kat.items()):
                if k == "lab" and kim.lower() in secilen:
                    kat[kim] = "aday"
        # 10 Kas: ANA MASADA açık pozisyonu olan trader en hızlı katmanda (15 sn + WS) izlenir. Önceden 'izleniyor' durumundaki
        # trader pozisyonumuz açıkken de 300 sn'lik lab katmanında kalıyordu: seçimli kopyanın 46 işleminde hiçbiri WS'ten
        # gelmedi, kapanışı görme gecikmesi medyan 71 sn, en kötü 620 sn (2x altcoin, stop yok).
        oncelik = []
        for p in self.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                           " AND durum IN ('acik','aciliyor','belirsiz') AND trader_id<>0"):
            t = self.kayit.get(p["trader_id"])
            if t and t.get("kimlik"):
                kat[t["kimlik"]] = "oda"
                oncelik.append(t["kimlik"])
        # 13 Kas: seçimli kopya trader'ları + açık pozisyonu olanlar trades akışında da izlenir (görme ~1 sn; önce aday 60 sn)
        hizli = set(oncelik) | {k for k, v in kat.items() if v == "oda"}
        if A.get("kaldirac.secim_ana"):
            hizli |= {k for k in kat if k.lower() in self.kal_secim.secilen}
        # 3 Ara: liste cebi cüzdanları (elle izleme listesi) 300 sn'lik lab katmanından 60 sn'lik aday katmanına + trades akışına
        kc_ = getattr(self, "kal_cep", None)
        if kc_ is not None and kc_.liste_aktif():
            lk_ = kc_.liste_kimlik()
            for kim, k in list(kat.items()):
                if kim.lower() in lk_:
                    if k == "lab":
                        kat[kim] = "aday"
                    hizli.add(kim)
        # tetik yalnız seçim coinlerinde ve açık pozisyon coinlerinde (BTC/ETH scalper dolumları HL okuma bütçesini yemesin)
        tetik_coin = set(getattr(self.kal_secim, "coinler", ()) or ()) | {
            p["varlik"] for p in self.db.q("SELECT DISTINCT varlik FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                                           " AND durum IN ('acik','aciliyor','belirsiz')")}
        self.kal_izle.ayarla(kat, oncelik, hizli=hizli, coinler=list(self.hl_meta), tetik_coin=tetik_coin)

    # ------------------------------------------------------------------ periyodik işler
    def hl_meta_dbden(self):
        """9 Ara: başlangıçta HL meta okunamazsa son kayıt (hl_varlik). Önce boş kalıyordu: 12:23 yeniden başlatmasında meta 5 dk
        yoktu, trend bacakları coin tavanı 20x varsayılarak açıldı (VVV tavanı 3x -> defter 4x, likidasyon ve yedek stop yanlış)."""
        n = 0
        for r in self.db.q("SELECT coin, maks_kaldirac, sz_ondalik, mark, mid, funding, oi, hacim FROM hl_varlik"):
            try:
                self.hl_meta[r["coin"]] = {"maks_kaldirac": int(r["maks_kaldirac"] or 1), "sz_ondalik": int(r["sz_ondalik"] or 0),
                                           "mark": float(r["mark"] or 0), "mid": r["mid"], "funding": float(r["funding"] or 0),
                                           "oi": float(r["oi"] or 0), "hacim": float(r["hacim"] or 0)}
                n += 1
            except (TypeError, ValueError):
                continue
        log.warning("HL meta okunamadı: son kayıttan %d coin yüklendi (hl_varlik)", n)

    async def hl_meta_yenile(self):
        uni, ctx = await self.hl.meta()
        rows, seri = [], []
        now_ = round(time.time())
        for u, c in zip(uni, ctx):
            if u.get("isDelisted"):
                continue
            try:
                d = {"maks_kaldirac": int(u.get("maxLeverage") or 1), "sz_ondalik": int(u.get("szDecimals") or 0),
                     "mark": float(c.get("markPx") or 0), "mid": float(c.get("midPx") or 0) if c.get("midPx") else None,
                     "funding": float(c.get("funding") or 0), "oi": float(c.get("openInterest") or 0),
                     "hacim": float(c.get("dayNtlVlm") or 0)}
            except (TypeError, ValueError):
                continue
            self.hl_meta[u["name"]] = d
            rows.append((u["name"], d["maks_kaldirac"], d["sz_ondalik"], d["mark"], d["mid"], d["funding"], d["oi"],
                         d["hacim"], time.time()))
            ip = c.get("impactPxs") or [None, None]
            seri.append((now_, u["name"], c.get("markPx"), c.get("oraclePx"), c.get("midPx"), c.get("funding"), c.get("premium"),
                         c.get("openInterest"), c.get("dayNtlVlm"), ip[0] if len(ip) > 0 else None, ip[1] if len(ip) > 1 else None))
        self.db.xmany("INSERT OR REPLACE INTO hl_varlik VALUES (?,?,?,?,?,?,?,?,?)", rows)
        if self.ayar.get("genel.hl_piyasa_kayit", True):   # 2 Ara: OI / oracle / premium zaman serisi (zincir/kayitci.hl_piyasa_yaz)
            from .zincir.kayitci import hl_piyasa_yaz
            try:
                await asyncio.to_thread(hl_piyasa_yaz, VERI / "hl_piyasa", seri)
            except Exception:  # noqa: BLE001
                log.exception("HL piyasa kaydı yazılamadı")
        btc = (self.hl_meta.get("BTC") or {}).get("mark")
        if btc:                                       # 24 Eki: BTC fiyat serisi (fikirler_v1 H1: girişte BTC 4 sa değişimi)
            self.btc_seri_ekle(time.time(), btc)

    def btc_seri_ekle(self, ts: float, fiyat: float):
        """BTC mark fiyatı, 5 dk'da bir örnek, son 8 saat — meta'da kalıcı (yeniden başlatmada geçmiş kaybolmaz).
        arsiv hl_mum canlıda güncellenmiyordu (yalnız geçmiş doldurma) -> H1 ölçümü boş kalıyordu."""
        seri = self.db.meta("btc_seri", []) or []
        if seri and ts - seri[-1][0] < 290:            # 290: saklanan zaman yuvarlı; 300 her ikinci örneği atlıyordu
            return
        seri = [x for x in seri if ts - x[0] <= 8 * 3600] + [[round(ts), float(fiyat)]]
        self.db.meta_yaz("btc_seri", seri)

    def btc_degisim(self, ts: float, sure: float = 4 * 3600, tolerans: float = 1800):
        """BTC'nin son `sure` içindeki oransal değişimi (seri yetersizse None)."""
        seri = self.db.meta("btc_seri", []) or []
        if not seri:
            return None
        hedef = ts - sure
        eski = min(seri, key=lambda x: abs(x[0] - hedef))
        simdi = (self.hl_meta.get("BTC") or {}).get("mark") or seri[-1][1]
        if abs(eski[0] - hedef) > tolerans or not eski[1]:
            return None
        return simdi / eski[1] - 1

    def _cekim_aktarimlari(self, cid: int) -> list[dict]:
        """Bu çekim talebi için gönderilmiş spot aktarımları (islem.ham.cekim_id)."""
        out = []
        for r in self.db.q("SELECT id, imza, durum, ham FROM islem WHERE gercek=1 AND tur='tx_aktarim'"
                           " AND json_extract(ham, '$.cekim_id') = ?", (int(cid),)):
            try:
                ham = json.loads(r["ham"] or "{}")
            except ValueError:
                continue
            if int(ham.get("cekim_id") or -1) == int(cid):
                out.append({**r, "ham": ham})
        return out

    async def cekim_isle(self):
        """Bekleyen çekimler: en yakın güvenli anda (uçuşta işlem yok, serbest nakit var) parça parça gönder.
        11 Kas: (1) sonucu belirsiz kalan aktarım varken aynı talep için YENİ aktarım gönderilmez (önceden 60 sn onay
        görülmezse 30 sn sonra yeni blockhash'le ikinci kez gönderiliyordu -> çift çekim riski); (2) sonradan 'tamam'
        olan aktarım imzasıyla kayda geçer (para çıkmış ama kasa hareketi yok -> sahte zarar olmuyor); (3) hedef her
        seferinde güncel ana cüzdan; (4) 'fazla para' talebi her parçada yeniden hesaplanır ve kasada 2 işlemlik nakit
        bırakılır (yoksa bot nakitsiz kalıp durur); (5) hatalar olay olarak bir kez bildirilir."""
        for c in self.kasa.bekleyen_cekimler():
            taraf = c["taraf"]
            if taraf == "kaldirac" and c["mod"] != "sim":
                # 17 Kas: gerçek kaldıraç çekimi -> Arbitrum USDC (kendi güvenlik kuralları; kasa hareketini HL defteri yazar)
                from . import kal_cekim
                try:
                    await kal_cekim.isle(self, dict(c))
                except Exception:  # noqa: BLE001
                    log.exception("kaldıraç çekimi #%s", c["id"])
                continue
            o = self.kasa.ozet(taraf)
            kalan = c["istenen_sol"] - (c["gonderilen_sol"] or 0)
            if c["mod"] != "sim" and taraf == "spot":
                akt = self._cekim_aktarimlari(c["id"])
                kayitli = {r["imza"] for r in self.db.q("SELECT imza FROM kasa_hareket WHERE taraf='spot' AND tur='cekim'"
                                                         " AND imza IS NOT NULL")}
                yeni_kayit = False
                for a in akt:
                    if a["durum"] == "tamam" and a["imza"] and a["imza"] not in kayitli:
                        sol_a = int(a["ham"].get("lamport") or 0) / 1e9
                        c = {**c, **(self.db.one("SELECT * FROM cekim WHERE id=?", (c["id"],)) or {})}
                        self.kasa.cekim_kaydet(c, sol_a, imza=a["imza"])
                        self.db.olay("cekim", f"spot: ana cüzdana {sol_a:.4f} SOL gönderildi (onay sonradan geldi)",
                                     taraf="spot", onem=3, veri={"sol": sol_a, "imza": a["imza"]})
                        yeni_kayit = True
                if yeni_kayit:
                    continue                      # talep durumu değişti; sonraki turda yeniden değerlendirilir
                if any(a["durum"] in ("gonderiliyor", "belirsiz") for a in akt):
                    continue                      # mutabakat sonuçlandırana kadar bekle
            if taraf == "spot" and (c.get("notlar") or "").startswith("fazla para"):
                fz = self.kasa.fazla_sol("spot")
                if fz < 0.001:
                    self.db.x("UPDATE cekim SET durum='tamam', son_ts=?, notlar=? WHERE id=?",
                              (time.time(), "fazla para: kasa tavanın altına indi, kalan kısım çekilmedi", c["id"]))
                    continue
                kalan = min(kalan, fz)
            if taraf == "spot":
                tampon = self.kasa.solden(0.005)          # v3: talep tutarı hesap birimindedir (USDC kasada USDC)
                if (c.get("notlar") or "").startswith("fazla para"):
                    tampon += 2 * self.kasa.spot_islem_sol()
                serbest = max(0.0, o["serbest"] - tampon)
            else:
                serbest = max(0.0, o["serbest"] / (o["sol_usd"] or 1))
            parca = min(kalan, serbest)
            if parca < 0.001:
                continue
            if c["mod"] == "sim":
                self.kasa.cekim_kaydet(c, parca, imza="sim")
                self.db.olay("cekim", f"{taraf}: ana cüzdana {parca:.4f} {self.kasa.birim(taraf) if taraf == 'spot' else 'SOL'}"
                                      " gönderildi (sim)", taraf=taraf, onem=2,
                             veri={"sol": parca, "talep": c["id"], "kalan": kalan - parca})
                continue
            if time.time() - float(self.db.meta("ana_cuzdan_degisti") or 0) < 12 * 3600:
                continue                          # 12 Kas güvenlik: çekim adresi yeni değişti -> gerçek çekim 12 sa bekler
            if taraf == "spot":
                if self.yurutucu.ucusta:
                    continue
                hedef = self.ayar.get("anahtar.ana_cuzdan") or ""
                if not hedef:
                    self._cekim_hata(c, "ana cüzdan adresi tanımlı değil")
                    continue
                try:
                    r = await self.yurutucu.aktar(hedef, parca, ek={"cekim_id": c["id"]})
                except Exception as e:  # noqa: BLE001
                    self._cekim_hata(c, str(e)[:200])
                    continue
                if r["durum"] == "tamam":
                    self.kasa.cekim_kaydet(c, parca, imza=r.get("imza"))
                    self.db.olay("cekim", f"spot: ana cüzdana {parca:.4f} SOL gönderildi", taraf="spot", onem=3,
                                 veri={"sol": parca, "imza": r.get("imza")})
                    try:
                        bal = await self.yurutucu.bakiye()
                        if bal is not None:
                            self.kasa.zincir_bakiye["spot"] = bal
                    except Exception:  # noqa: BLE001
                        pass
                elif r["durum"] == "belirsiz":
                    self.db.olay("cekim", f"spot: {parca:.4f} SOL aktarımının onayı gecikti; zincirde sonuçlanınca kayda "
                                 "geçecek (yeniden gönderilmez)", taraf="spot", onem=2, veri={"imza": r.get("imza")})
            else:
                # 11 Kas: eski sürümden kalmış gerçek kaldıraç talebi -> kapat, yol tarifi
                from .kasa import KAL_CEKIM_YOL
                self.db.x("UPDATE cekim SET durum='iptal', notlar=?, son_ts=? WHERE id=?",
                          (KAL_CEKIM_YOL[:200], time.time(), c["id"]))

    def _cekim_hata(self, c: dict, hata: str):
        """Çekim gönderilemedi: not yazılır, aynı hata için yalnız bir kez olay (Telegram) çıkar."""
        eski = c.get("notlar") or ""
        yeni = ("fazla para · " + hata) if eski.startswith("fazla para") else hata     # fazla işareti korunur
        if eski != yeni:
            self.db.olay("cekim", f"Çekim #{c['id']} gönderilemedi: {hata}", taraf=c["taraf"], onem=3)
        self.db.x("UPDATE cekim SET notlar=?, son_ts=? WHERE id=?", (yeni, time.time(), c["id"]))

    def _kal_acik_gercek_say(self) -> int:
        """Defterde açık / açılan / belirsiz gerçek kaldıraç pozisyonu sayısı (iş parçacığında çağrılır)."""
        return int(self.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND gercek=1 "
                               "AND durum IN ('acik','aciliyor','belirsiz')", (), 0) or 0)

    async def bakiye_guncelle(self):
        if self.ayar.get("genel.mod_spot") == "gercek" and self.spot_cuzdan.var():
            try:
                self.kasa.zincir_bakiye["spot"] = await self.yurutucu.kasa_bakiye()     # v3: hesap biriminde (USDC / SOL)
                self._bakiye_hata = 0
                if self.kasa.birim("spot") == "USDC":
                    # USDC kasada SOL yalnız gaz: biterse satış da gönderilemez -> 6 saatte bir uyarı
                    gaz = await self.yurutucu.bakiye()
                    esik = float(self.ayar.get("spot.gaz_uyari_sol") or 0.05)
                    if gaz is not None and gaz < esik and time.time() - getattr(self, "_gaz_uyari_ts", 0.0) > 6 * 3600:
                        self._gaz_uyari_ts = time.time()
                        self.db.olay("uyari", f"Spot cüzdanında gaz için SOL azaldı: {gaz:.4f} SOL (< {esik:g}). Bitince alım "
                                              "ve SATIŞ gönderilemez; cüzdana SOL ekleyin.", taraf="spot", onem=3)
            except Exception as e:  # noqa: BLE001
                # 24 Eki: gerçek modda kasa eski bakiyeyle hesaplanırken sessiz kalınmaz (10 dk'da bir uyarı)
                self._bakiye_hata = getattr(self, "_bakiye_hata", 0) + 1
                if self._bakiye_hata % 10 == 1:
                    log.warning("spot zincir bakiyesi okunamadı (%d. kez, kasa son bilinen bakiyeyle): %s", self._bakiye_hata, e)
        # 10 Kas: kaldıraç gerçek kasası da hesaptan okunur (Hyperliquid hesap değeri = teminatlar + açık K/Z + serbest USDC).
        # Önceden hiç okunmuyordu: kasa "geçişteki değer + defter K/Z" idi (kasa.ozet notu).
        if self.ayar.get("genel.mod_kaldirac") == "gercek" and self.kal_cuzdan.adres:
            try:
                from .hl.api import hesap_degeri
                hd = await self.hl.durum(self.kal_cuzdan.adres)
                v = hesap_degeri(hd)
                onceki = self.kasa.zincir_bakiye.get("kaldirac")
                # 0 = yanıt ayrıştırılamadı sayılır; bilinen son değer korunur. 11 Kas: yanıt geçerli (marginSummary var) ve
                # defterde açık gerçek pozisyon yoksa 0 gerçektir (hesap tümüyle çekildi) -> önceden kasa eski değerde kalıyordu
                # 9 Ara: sayım yalnız hesap 0 okunduğunda gerekir ve iş parçacığında koşar (her turda olay döngüsünü 0,7-3 sn
                # kilitliyordu; v > 0 iken sonuç zaten kullanılmıyordu: aşağıdaki iki koşul da v > 0'da bos_hesap'a bakmaz)
                bos_hesap = (v <= 0 and isinstance(hd, dict) and isinstance(hd.get("marginSummary"), dict)
                             and not await asyncio.to_thread(self._kal_acik_gercek_say))
                if bos_hesap and v <= 0:            # tek okumaya güvenilmez: 5 dk boyunca sürmeli
                    ilk0 = getattr(self, "_kal_sifir_ts", 0.0) or time.time()
                    self._kal_sifir_ts = ilk0
                    bos_hesap = time.time() - ilk0 >= 300
                else:
                    self._kal_sifir_ts = 0.0
                if v > 0 or not onceki or bos_hesap:
                    self.kasa.zincir_bakiye["kaldirac"] = v
                self._kal_bakiye_hata = 0
            except Exception as e:  # noqa: BLE001
                self._kal_bakiye_hata = getattr(self, "_kal_bakiye_hata", 0) + 1
                if self._kal_bakiye_hata % 10 == 1:
                    log.warning("Hyperliquid hesap değeri okunamadı (%d. kez, kasa son bilinen değerle): %s", self._kal_bakiye_hata, e)

    async def kal_yatirma_tara(self):
        """10 Kas: GERÇEK modda Hyperliquid hesabına dışarıdan giren/çıkan USDC kasa hareketi olarak yazılır (kâr/zarar sanılmaz).
        Kaynak: userNonFundingLedgerUpdates. Tanınan türler: deposit, withdraw (+ücret), accountClassTransfer (spot <-> perp),
        send / internalTransfer (USDC; perp hesabımıza gelen +, perp hesabımızdan giden −). Diğer türler (staking, ödül, spot
        token transferi) perp teminatını değiştirmez ya da nadirdir: kayda yazılır, hesap ↔ defter farkı uyarısı ağ görevi görür."""
        if self.ayar.get("genel.mod_kaldirac") != "gercek" or not self.kal_cuzdan.adres:
            return
        ben = self.kal_cuzdan.adres.lower()
        son = int(self.db.meta("kal_yatirma_son") or 0)
        if not son:                                     # ilk çalışma: geçmiş alınmaz (geçiş anındaki hesap değeri zaten yatırım)
            self.db.meta_yaz("kal_yatirma_son", int(time.time() * 1000))
            return
        try:
            L = await self.hl.info({"type": "userNonFundingLedgerUpdates", "user": ben, "startTime": son + 1}) or []
        except Exception:  # noqa: BLE001
            return
        su = await self.fiyat.sol_usd()
        en_son = son
        for x in sorted((x for x in L if isinstance(x, dict)), key=lambda x: x.get("time") or 0):
            ts_ms = int(x.get("time") or 0)
            if ts_ms <= son:
                continue
            en_son = max(en_son, ts_ms)
            d = x.get("delta") or {}
            usd = kal_defter_usd(d, ben)
            if usd is None:
                log.info("Hyperliquid defter kaydı (kasa hareketi sayılmadı): %s", str(d)[:160])
                continue
            if abs(usd) < 0.01:
                continue
            tur = "yatirma" if usd > 0 else "cekim"
            # 17 Kas: botun kendi çekim talebi (kal_cekim) de buradan kasaya yazılır; bildirim tekrarlanmaz
            botun = usd < 0 and ts_ms / 1000 - float(self.db.meta("kal_cekim_son_ts") or 0) < 3600
            self.db.ekle("kasa_hareket", dict(ts=ts_ms / 1000, taraf="kaldirac", tur=tur, sol=usd / su if su else 0, usd=usd,
                                              mod="gercek", notlar=f"Hyperliquid {d.get('type')}" + (" (bot çekim talebi)" if botun else ""),
                                              imza=x.get("hash")))
            if not botun:
                self.db.olay("cekim" if usd < 0 else "sistem", f"Hyperliquid hesabına dışarıdan {'yatırma' if usd > 0 else 'çekim'}: "
                             f"{abs(usd):,.2f} $", "kaldirac", onem=3)
        if en_son > son:
            self.db.meta_yaz("kal_yatirma_son", en_son)

    async def kal_liq_esitle(self, st: dict, askida: set):
        """9 Ara: defterdeki likidasyon / kaldıraç açılışta coin tavanından HESAPLANIR; tavan yanlışsa (meta yok -> 20x varsayımı) yedek
        stop gerçek likidasyonun ÖTESİNE konuyordu (VVV short: stop %18, HL likidasyon %14,3). Coinde tek açık gerçek pozisyon varsa
        HL'nin likidasyon fiyatı ve kaldıracı deftere yazılır; likidasyon %0,5'ten fazla değiştiyse yedek stop iptal edilir, masanın
        stop turu yeni likidasyondan yeniden koyar."""
        ps: dict = {}
        for p in self.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND durum='acik'"):
            ps.setdefault(p["varlik"], []).append(p)
        for coin, L in ps.items():
            h = st.get(coin) or {}
            if len(L) != 1 or coin in askida or not h.get("likidasyon") or not h.get("szi"):
                continue
            p = L[0]
            if (h["szi"] > 0) != (p["yon"] == "long"):
                continue
            eski, yeni = float(p["likidasyon"] or 0), float(h["likidasyon"])
            g = float(p["giris_fiyat"] or 0) or float(h.get("giris") or 0)
            if not g or (eski and abs(yeni - eski) / g < 0.005):
                continue
            guncel = {"likidasyon": yeni}
            if h.get("kaldirac") and int(h["kaldirac"]) != int(float(p["kaldirac"] or 0)):
                guncel["kaldirac"] = float(h["kaldirac"])
            self.db.guncelle("pozisyon", p["id"], guncel)
            dj = json.loads(p["durum_json"] or "{}")
            if dj.get("bs_oid") and await self.kal_masa._bs_iptal(coin, dj["bs_oid"]):
                self.kal_masa._dj_yaz(p["id"], bs_oid=None, bs_px=None, bs_boy=None)
                self.kal_masa._bs_son = 0.0                      # stop turu hemen yeni likidasyonla koysun
            log.warning("kaldıraç %s (#%d): likidasyon defter %s -> HL %s%s; yedek stop yenilenecek", coin, p["id"], eski or "-", yeni,
                        f" · kaldıraç {p['kaldirac']}x -> {h['kaldirac']:g}x" if "kaldirac" in guncel else "")
            self.db.olay("uyari", f"Kaldıraç {coin}: likidasyon Hyperliquid'den eşitlendi ({eski or '-'} -> {yeni:g}"
                         + (f", kaldıraç {float(p['kaldirac']):g}x -> {h['kaldirac']:g}x" if "kaldirac" in guncel else "")
                         + "); yedek stop yeniden konuyor", taraf="kaldirac", onem=2)

    async def hesap_mutabakat(self):
        """24 Eki: GERÇEK modda kendi hesaplarımız ↔ defter (yalnız uyarı, kendiliğinden işlem yapmaz; aynı sorun 6 sa'te bir).
        Kaldıraç: HL hesabındaki coin boyu, açık gerçek pozisyonların toplamından %2+ farklıysa. Spot: cüzdanda açık
        pozisyonu olmayan token (sahipsiz, kimse satmaz) ya da açık pozisyonun tokenı cüzdanda yoksa. Uçuşta/belirsiz
        işlem varken o varlık atlanır."""
        sorunlar = []
        if self.ayar.get("genel.mod_kaldirac") == "gercek" and self.kal_cuzdan.adres:
            from .hl.api import pozisyonlar
            hd = await self.hl.durum(self.kal_cuzdan.adres)
            gecerli = isinstance(hd, dict) and isinstance(hd.get("assetPositions", hd.get("marginSummary")), (list, dict))
            st = pozisyonlar(hd)
            defter: dict[str, float] = {}
            askida = {r["varlik"] for r in self.db.q(
                "SELECT varlik FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND (durum IN"
                " ('aciliyor','belirsiz') OR durum_json LIKE '%kapat_bekle%' OR durum_json LIKE '%ekle_bekle%')")}
            for p in self.db.q("SELECT varlik, yon, kalan FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                               " AND gercek=1 AND durum='acik'"):
                defter[p["varlik"]] = defter.get(p["varlik"], 0.0) + (p["kalan"] or 0) * (1 if p["yon"] == "long" else -1)
            yok = dict(self.db.meta("kal_borsa_yok", {}) or {})
            yok_yeni = {}
            for coin in (set(defter) | set(st)) - askida:
                h, d = (st.get(coin) or {}).get("szi") or 0.0, defter.get(coin, 0.0)
                if abs(h) < 1e-12 and abs(d) > 0 and gecerli:
                    # 11 Kas: defterde açık, borsada hiç yok (borsa likidasyonu / ADL / elle kapatma). Önceden yalnız uyarı:
                    # pozisyon 48 sa'e dek 'açık' görünüyor, seçim karnesi yanlış veriyle çalışıyordu. İki okuma (≥4 dk) sonra
                    # kapatma sırasına alınır; masa borsada olmadığını görüp kapanışı borsa dolumlarından yazar.
                    ilk = float(yok.get(coin) or time.time())
                    yok_yeni[coin] = ilk
                    if time.time() - ilk >= 240:
                        # yalnız borsada gerçek kapanış dolumu varsa (yanlış/eksik yanıtla açık pozisyon defterden düşmesin)
                        ps = self.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                                       " AND durum='acik' AND varlik=?", (coin,))
                        if ps and await self.kal_masa._borsa_kapanis(ps[0]):
                            for p in ps:
                                self.kal_masa._kapat_bekle(p, "borsada_yok")
                            self.db.olay("uyari", f"Kaldıraç: {coin} Hyperliquid hesabında yok (borsa kapatmış: likidasyon / ADL / "
                                         "elle); defter borsa dolumlarıyla kapatılıyor", taraf="kaldirac", onem=3)
                            yok_yeni.pop(coin, None)
                            continue
                        sorunlar.append(("kaldirac", coin, f"{coin} defterde açık, Hyperliquid hesabında yok ve kapanış dolumu "
                                                           "bulunamadı (elle bakılmalı)"))
                    continue
                if abs(h - d) > 0.02 * max(abs(h), abs(d), 1e-12):
                    sorunlar.append(("kaldirac", coin, f"Hyperliquid hesabında {coin} {h:+.6g}, defterde {d:+.6g}"))
            if yok or yok_yeni:
                self.db.meta_yaz("kal_borsa_yok", yok_yeni)
            if gecerli:
                await self.kal_liq_esitle(st, askida)
            # 10 Kas: kasa mutabakatı — hesap değeri ile defterden hesaplanan kasa %2'den (en az 2 $) farklıysa uyarı
            # (kayıtsız yatırma/çekme, fonlama tahmini sapması, defter dışı işlem)
            kasa = getattr(self, "kasa", None)
            hesap = kasa.zincir_bakiye.get("kaldirac") if kasa else None
            defter_usd = kasa.ozet("kaldirac").get("defter_usd") if hesap is not None else None
            if hesap is not None and defter_usd is not None and not askida and abs(hesap - defter_usd) > max(2.0, 0.02 * abs(hesap)):
                sorunlar.append(("kaldirac", "kasa", f"Hyperliquid hesap değeri {hesap:,.2f} $, defter kasası {defter_usd:,.2f} $ "
                                                     f"(fark {hesap - defter_usd:+,.2f} $); işlem tutarı hesap değerine göre"))
        if self.ayar.get("genel.mod_spot") == "gercek" and self.spot_cuzdan.var() and not self.yurutucu.ucusta:
            acik = {r["varlik"] for r in self.db.q("SELECT varlik FROM pozisyon WHERE taraf='spot' AND defter='ana'"
                                                   " AND gercek=1 AND durum IN ('acik','aciliyor','belirsiz')")}
            tok = {t["mint"]: t for t in await self.yurutucu.tokenlar() if t["ham"] > 0}
            cuzdan = set(tok) - {WSOL_MINT, USDC_MINT}
            bizim = {r["varlik"] for r in self.db.q("SELECT DISTINCT varlik FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1")}   # 21 Kas: indeks (lab taranmasın)
            for mint in (cuzdan - acik) & bizim:            # gönderilen spam/airdrop tokenları sayılmaz
                # 12 Ara: satılamaz kapanan / sahipsiz kalan token için o anki satış teklifi de yazılır (rota sonradan açılırsa
                # elle satılabileceği görünsün; önceden yalnız "sahipsiz" deniyordu, değeri bilinmiyordu).
                ek = ""
                try:
                    q = await self.jup.teklif(mint, WSOL_MINT, int(tok[mint]["ham"]), 1500)
                    ek = f"; şu an satılabilir, teklif ~{int(q['outAmount']) / 1e9:.4f} SOL"
                except Exception as e:  # noqa: BLE001
                    ek = "; satış rotası yok" if "rota yok" in str(e) or "HTTP 400" in str(e) else ""
                sorunlar.append(("spot", mint, f"cüzdanda {mint[:6]}… tokenı var ama açık pozisyon yok (sahipsiz){ek}"))
            bekleyen = {r["varlik"] for r in self.db.q("SELECT varlik FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1"
                                                       " AND durum='acik' AND durum_json LIKE '%bekleyen_satis%'")}
            for mint in acik - cuzdan - bekleyen:
                if self.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1"
                               " AND durum='acik' AND varlik=?", (mint,), 0):
                    sorunlar.append(("spot", mint, f"açık pozisyonun tokenı ({mint[:6]}…) cüzdanda yok"))
        son = dict(self.db.meta("hesap_mutabakat_son", {}) or {})
        now = time.time()
        for taraf, varlik, metin in sorunlar:
            k = f"{taraf}:{varlik}"
            if now - float(son.get(k) or 0) >= 6 * 3600:
                son[k] = now
                self.db.olay("uyari", f"Hesap ↔ defter uyuşmuyor: {metin}", taraf=taraf, onem=3)
                log.warning("hesap mutabakatı: %s", metin)
        if sorunlar:
            self.db.meta_yaz("hesap_mutabakat_son", {k: v for k, v in son.items() if now - v < 7 * 86400})
        return sorunlar

    async def kira_iade(self):
        """Gerçek modda boş token hesaplarını kapatıp ATA kirasını (~0,00204 SOL / token) geri alır.
        24 Eki: bu hiç zamanlanmamıştı (yalnız deneme alım-satımı çağırıyordu); sim kirayı kapanışta geri gelmiş sayar,
        gerçek cüzdanda ise kira hesapta kalıyordu (~0,04 SOL'luk işlemde ~%5 sim/gerçek farkı)."""
        if self.ayar.get("genel.mod_spot") != "gercek" or not self.spot_cuzdan.var() or self.yurutucu.ucusta:
            return
        haric = {r["varlik"] for r in self.db.q(
            "SELECT DISTINCT varlik FROM pozisyon WHERE taraf='spot' AND defter='ana' AND gercek=1 AND"
            " (durum IN ('acik','aciliyor','belirsiz') OR durum_json LIKE '%bekleyen_satis%')")}
        haric |= {r["mint"] for r in self.db.q("SELECT json_extract(ham,'$.mint') mint FROM islem WHERE gercek=1"
                                               " AND durum IN ('gonderiliyor','belirsiz')")}
        geri = await self.yurutucu.bos_hesaplari_kapat({m for m in haric if m})
        if geri > 0:
            self.db.olay("sistem", f"spot: boş token hesapları kapatıldı, ~{geri:.4f} SOL kira geri alındı", taraf="spot",
                         onem=1, veri={"sol": geri})
            self.kasa.zincir_bakiye["spot"] = await self.yurutucu.kasa_bakiye()

    async def yatirma_tara(self):
        """Gerçek modda spot cüzdanına DIŞARIDAN gelen/giden SOL: yatırma/çekim olarak kaydedilir (kâr sanılmaz).
        Kendi işlemlerimiz (islem tablosundaki imzalar) hariç; token hareketi olan işlemler takas sayılır, atlanır."""
        if self.ayar.get("genel.mod_spot") != "gercek" or not self.spot_cuzdan.adres:
            return
        w = self.spot_cuzdan.adres
        usdc = self.kasa.birim("spot") == "USDC"
        if usdc:
            # v3: dışarıdan USDC aktarımı cüzdan adresinin değil USDC token hesabının imza geçmişinde görünür
            from .zincir.ayristir import ata_adresi
            tara, anahtar = ata_adresi(w, USDC_MINT), "yatirma_son_imza:usdc"
        else:
            tara, anahtar = w, "yatirma_son_imza"
        son = self.db.meta(anahtar)
        # 11 Kas: yalnız son 15 imza okunuyordu (yoğun dönemde yatırma pencere dışında kalıp kâr sanılırdı) -> 'until' ile
        # son işlenen imzaya kadar sayfalanır (en çok 5 × 100)
        yeniler, once = [], None
        try:
            for _ in range(5):
                opt = {"limit": 100, **({"until": son} if son else {}), **({"before": once} if once else {})}
                sayfa = await self.rpc.call("getSignaturesForAddress", [tara, opt]) or []
                yeniler += sayfa
                if len(sayfa) < 100 or not son:
                    break
                once = sayfa[-1]["signature"]
        except Exception:  # noqa: BLE001
            return
        yeniler = [x for x in yeniler if x["signature"] != son]
        if not yeniler:
            return
        bizim = {r["imza"] for r in self.db.q("SELECT imza FROM islem WHERE gercek=1 AND imza IS NOT NULL AND ts>=?",
                                              (time.time() - 3 * 86400,))}
        islenen = son
        for x in reversed(yeniler):
            if x.get("err") or x["signature"] in bizim or not son:
                islenen = x["signature"]
                continue
            tx = await self.rpc.tx(x["signature"])
            if not tx:
                # 11 Kas: okunamayan imza atlanmaz; işaretçi burada kalır, sonraki turda yeniden. 20 turda da okunamazsa
                # (yedek RPC hiç göstermiyor) bir kez uyarılıp geçilir — yoksa sonraki tüm yatırmalar sonsuza dek beklerdi
                tk = dict(self.db.meta("yatirma_takili", {}) or {})
                n = int(tk.get(x["signature"]) or 0) + 1
                if n < 20:
                    self.db.meta_yaz("yatirma_takili", {x["signature"]: n})
                    break
                self.db.olay("uyari", f"Spot cüzdan işlemi {x['signature'][:8]}… okunamadı; dışarıdan yatırma/çekme ise kasaya "
                             "elle bakılmalı", "spot", onem=3)
                self.db.meta_yaz("yatirma_takili", {})
                islenen = x["signature"]
                continue
            islenen = x["signature"]
            meta = tx.get("meta") or {}
            if usdc:
                bals = [(-1, b) for b in meta.get("preTokenBalances") or []] + [(1, b) for b in meta.get("postTokenBalances") or []]
                bizimki = [(i, b) for i, b in bals if b.get("owner") == w]
                if any(b.get("mint") != USDC_MINT for _, b in bizimki):
                    continue                              # başka token da oynadı: takas (kayıt dışı elle takas dahil), aktarım değil
                from .zincir.ayristir import miktar as _miktar
                d = sum(i * _miktar(b) for i, b in bizimki)
                if abs(d) < 0.01:
                    continue
                tur = "yatirma" if d > 0 else "cekim"
                self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur=tur, sol=d, usd=d, mod="gercek",
                                                  notlar="dışarıdan " + ("gelen" if d > 0 else "giden") + " USDC", imza=x["signature"]))
                self.db.olay("cekim" if d < 0 else "sistem", f"Spot cüzdanına dışarıdan {'yatırma' if d > 0 else 'çekim'}: "
                             f"{abs(d):.2f} USDC", "spot", onem=3)
                continue
            if any(b.get("owner") == w for b in (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or [])):
                continue
            from .zincir.ayristir import _sol_degisim
            d = _sol_degisim(tx, w)
            if abs(d) < 0.001:
                continue
            su = await self.fiyat.sol_usd()
            tur = "yatirma" if d > 0 else "cekim"
            self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur=tur, sol=d, usd=d * su, mod="gercek",
                                              notlar="dışarıdan " + ("gelen" if d > 0 else "giden"), imza=x["signature"]))
            self.db.olay("cekim" if d < 0 else "sistem", f"Spot cüzdanına dışarıdan {'yatırma' if d > 0 else 'çekim'}: "
                         f"{abs(d):.4f} SOL", "spot", onem=3)
        if islenen and islenen != son:
            self.db.meta_yaz(anahtar, islenen)

    def nabiz(self):
        # 11 Kas: gözetmen için kalp dosyası (olay döngüsünden yazılır: döngü donarsa güncellenmez). Gözetmen 10 dk'dan eski
        # görürse motoru süreç ağacıyla öldürüp yeniden başlatır ve Telegram'a yazar (önceden donmuş motoru kimse fark etmiyordu).
        try:
            import json as _js
            yol = VERI / "kalp.json"
            gecici = yol.with_suffix(".tmp")
            gecici.write_text(_js.dumps({"ts": time.time(), "pid": os.getpid()}), encoding="utf-8")
            os.replace(gecici, yol)
        except OSError:
            pass
        self.db_saglik()
        self.db.meta_yaz("nabiz", {"ts": time.time(), "surum": SURUM, "pid": os.getpid(),
                                   "baslangic": self.basladi})

    DB_KURTAR_SN = 180      # 12 Kas: ana bağlantı bu kadar süredir yazamıyorsa açık işlem zorla geri alınır
    DB_CIKIS_SN = 600       # hâlâ yazamıyorsa doğrudan Telegram + çıkış (gözetmen yeniden başlatır)

    def db_saglik(self):
        """12 Kas: kalp dosyası olay döngüsü canlıyken yazılıyordu; ana veritabanı bağlantısı 8 saat hiç yazamadığı halde
        (sızmış işlem, eski anlık görüntü) gözetmen motoru sağlam sandı ve tüm uyarılar (Telegram dahil) aynı bozuk
        veritabanından geçtiği için kimse haber alamadı. Bu bekçi veritabanına güvenmez: meta 'nabiz' her 20 sn yazıldığından
        sağlıklı motorda son başarılı yazım en çok ~20 sn önce olur."""
        if not self.db.yazma_hata:
            return
        sure = time.time() - self.db.son_yazma_ok
        if sure > self.DB_CIKIS_SN:
            metin = (f"etre motoru: ana veritabanına {sure / 60:.0f} dk'dır yazamıyor ({self.db.yazma_hata} başarısız yazım; "
                     f"sinyal/işlem/Telegram durmuştu). Motor yeniden başlatılıyor.")
            log.error(metin)
            dogrudan_telegram(self.ayar, metin)
            try:
                (VERI / "motor_db_takildi.txt").write_text(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {metin}\n", encoding="utf-8")
            except OSError:
                pass
            logging.shutdown()
            os._exit(3)
        if sure > self.DB_KURTAR_SN:
            log.error("ana veritabanı %.0f sn'dir yazılamıyor (%d hata): açık işlem geri alınıyor", sure, self.db.yazma_hata)
            self.db.kurtar()

    async def dis_nabiz(self):
        """11 Kas: genel.nabiz_url tanımlıysa dış izleme servisine ping (yalnız adres çağrılır, veri gönderilmez)."""
        url = (self.ayar.get("genel.nabiz_url") or "").strip()
        if not url.startswith("https://"):
            return
        # 12 Kas: nabız yalnız motor GERÇEKTEN çalışıyorsa: ana veritabanı yazabiliyor ve son 20 dk'da sinyal kaydedilmiş.
        # Önceden süreç canlı olduğu sürece ping gidiyordu; 8 saatlik veritabanı takılmasında dış izleme de sessiz kaldı.
        if self.db.yazma_hata and time.time() - self.db.son_yazma_ok > 120:
            log.warning("dış nabız atlandı: ana veritabanı %d sn'dir yazamıyor", time.time() - self.db.son_yazma_ok)
            return
        son_sinyal = self.db.val("SELECT MAX(alinan_ts) FROM sinyal", vars=0) or 0
        if time.time() - self.basladi > 1200 and time.time() - son_sinyal > 1200:
            log.warning("dış nabız atlandı: %.0f dk'dır sinyal kaydedilmedi", (time.time() - son_sinyal) / 60)
            return
        try:
            # 12 Kas: her 2 dk'da yeni istemci = yeni SSL bağlamı (0,15–1,4 sn, döngü üzerinde) -> tek kalıcı istemci
            c = getattr(self, "_nabiz_c", None)
            if c is None:
                import httpx
                c = self._nabiz_c = httpx.AsyncClient(timeout=10)
            await c.get(url)
        except Exception as e:  # noqa: BLE001
            log.info("dış nabız gönderilemedi: %s", str(e)[:80])

    # ------------------------------------------------------------------ çalıştırma
    # ------------------------------------------------------------------ 24 Eki: bekçi, kalıcı zamanlama, bakım
    def _bekci_baslat(self):
        """Olay döngüsü bekçisi: döngü 250 ms'de bir kalp atar; ayrı iş parçacığı 1 sn'den uzun susmayı görürse ana iş
        parçacığının o anki yığınını günlüğe yazar (30 sn'de en çok bir kez). 2–3 sn takılmaların kaynağını bulmak için."""
        durum = {"ts": time.monotonic(), "son_log": 0.0}
        ana = threading.main_thread().ident
        self.say_bekci = {"takilma": 0, "en_uzun": 0.0, "son": deque(maxlen=200)}   # son: (bitiş ts, süre) — 28 Eki

        # 4 Ara: 3 Ara'da buraya eklenen faulthandler.dump_traceback_later dökümü KALDIRILDI. GIL'siz döküm öteki iş
        # parçacıklarının karelerini onlar çalışırken okur; 3 Ara 23:32'de motoru erişim ihlaliyle (0xC0000005, python312.dll
        # yığın dökme kodu) çökertti. Canlı süreçte GIL'siz yığın dökümü KULLANMA; aşağıdaki izleyici (GIL'li) güvenlidir.
        async def kalp():
            while True:
                durum["ts"] = time.monotonic()
                await asyncio.sleep(0.25)

        def izle():
            yazildi = False
            epi = 0.0                                    # bu takılmanın en uzun süresi
            while True:
                time.sleep(0.5)
                gec = time.monotonic() - durum["ts"]
                if gec > 1.0:
                    epi = max(epi, gec)
                elif epi:
                    self.say_bekci["son"].append((time.time(), round(epi, 1)))
                    epi = 0.0
                if gec > 1.0 and not yazildi:
                    yazildi = True
                    self.say_bekci["takilma"] += 1
                    if time.monotonic() - durum["son_log"] > 30:
                        durum["son_log"] = time.monotonic()
                        cerler = sys._current_frames()
                        cer = cerler.get(ana)
                        yigin = "".join(x for x in traceback.format_stack(cer)[-14:] if "importlib" not in x) if cer else "?"
                        # 3 Ara: öteki iş parçacıkları da yazılır. Ana yığın çoğu kez masum bir satırı gösteriyor (ssl okuma,
                        # sözlük taraması): asıl tutan GIL'i bırakmayan arka plan işi olabilir (kadro / seçim / arşiv turu).
                        ben = threading.get_ident()
                        adlar = {t.ident: t.name for t in threading.enumerate()}
                        diger = []
                        for kim, c in cerler.items():
                            if kim in (ana, ben):
                                continue
                            son = traceback.extract_stack(c)[-3:]
                            if son and any("etre2" in (f.filename or "") for f in traceback.extract_stack(c)[-8:]):
                                diger.append(f"  [{adlar.get(kim, kim)}] " + " < ".join(
                                    f"{f.filename.replace(chr(92), '/').rsplit('/', 1)[-1]}:{f.lineno} {f.name}" for f in reversed(son)))
                        log.warning("olay döngüsü %.1f sn kilitli; şu an çalışan:\n%s%s", gec, yigin,
                                    ("öteki iş parçacıkları:\n" + "\n".join(diger[:8])) if diger else "")
                elif gec <= 1.0 and yazildi:
                    yazildi = False
                if gec > self.say_bekci["en_uzun"] and gec > 1.0:
                    self.say_bekci["en_uzun"] = round(gec, 1)
        self.gorev.baslat(kalp(), "bekci_kalp")
        threading.Thread(target=izle, name="bekci", daemon=True).start()

    def _kalici(self, ad: str, fn, aralik, ilk: float):
        """Uzun aralıklı iş: son çalışma meta'da (dongu_son:ad) — yeniden başlatmada aralık dolmadıysa beklenir."""
        a = aralik() if callable(aralik) else aralik
        son = float(self.db.meta(f"dongu_son:{ad}") or 0)
        if not son:
            # 24 Eki: hiç çalışmamış iş için plan da kalıcı (yoksa her yeniden başlatma 'ilk' sayacını sıfırlıyordu:
            # 15 dk'dan sık başlatmada bakım hiç çalışmadı)
            son = time.time() - a + ilk
            self.db.meta_yaz(f"dongu_son:{ad}", son)
        # vadesi geçmişse açılışta ilk/4 beklenir (işler kademeli kalır; eski max(ilk, ...) sık başlatmada işi sürekli erteliyordu)
        bekle = max(ilk / 4, a - (time.time() - son))

        async def sar():
            r = fn()
            if asyncio.iscoroutine(r):
                await r
            self.db.meta_yaz(f"dongu_son:{ad}", time.time())
        return dongu(ad, sar, aralik, ilk=bekle)

    def bakim(self):
        """Günlük: eski mumlar (14 g) ve puan anlık görüntüleri (45 g) silinir, PRAGMA optimize (iş parçacığında çalışır)."""
        now = time.time()
        n1 = n2 = 0
        while True:                                     # küçük parçalarla: yazma kilidi uzun tutulmasın
            k = self.db.sil("DELETE FROM mum WHERE (varlik, ts) IN (SELECT varlik, ts FROM mum WHERE ts < ? LIMIT 5000)",
                            (now - 14 * 86400,))         # mum WITHOUT ROWID: birincil anahtarla
            n1 += k
            if not k:
                break
        n2 = self.db.sil("DELETE FROM param_gecmis WHERE ts < ?", (now - 45 * 86400,))
        self.db.c.execute("PRAGMA optimize")
        log.info("bakım: %d eski mum, %d eski puan anlık görüntüsü silindi; PRAGMA optimize", n1, n2)

    def yedek(self):
        """Günlük veritabanı yedeği (veri/yedek, son 3 gün) + bütünlük denetimi (iş parçacığında çalışır)."""
        t0 = time.time()
        dosya, kontrol = self.db.yedekle(VERI / "yedek", tut=3)
        log.info("yedek: %s (%s, %.0f sn)", dosya.name if dosya else "-", kontrol, time.time() - t0)
        if kontrol not in ("ok", "zaten var"):
            self.db.olay("uyari", f"Veritabanı bütünlük denetimi sorun buldu: {str(kontrol)[:200]}", onem=3)
        # 10 Kas: arsiv.db hiç yedeklenmiyordu; artık 14 günden eski sinyaller (bekçi taşıyor), HL dolumları ve eski mumlar
        # yalnız orada. Haftada bir, tek kopya (2,3 GB).
        try:
            klasor = VERI / "yedek"
            eski = sorted(klasor.glob(f"{self.arsiv.yol.stem}_*.db"))
            if not eski or time.time() - eski[-1].stat().st_mtime > 6.5 * 86400:
                t1 = time.time()
                d2, k2 = self.arsiv.yedekle(klasor, tut=1)
                log.info("arşiv yedeği: %s (%s, %.0f sn)", d2.name if d2 else "-", k2, time.time() - t1)
                if k2 not in ("ok", "zaten var"):
                    self.db.olay("uyari", f"Arşiv veritabanı bütünlük denetimi sorun buldu: {str(k2)[:200]}", onem=3)
        except Exception:  # noqa: BLE001
            log.exception("arşiv yedeği alınamadı")

    async def calis(self):
        A = self.ayar
        self.db.arka_yazim = self.arsiv.arka_yazim = True      # v3: toplu arşiv / mum yazımları olay döngüsü dışında
        try:
            await self.fiyat.sol_usd()
        except Exception:  # noqa: BLE001
            pass
        if self.fiyat._sol[1]:                       # başlangıç yatırımı gerçek SOL fiyatıyla yazılsın
            for t in TARAFLAR:
                self.kasa.baslat(t)
        else:
            log.warning("SOL fiyatı alınamadı; kasa başlangıcı fiyat gelince yazılacak")
        try:
            await self.hl_meta_yenile()
        except Exception as e:  # noqa: BLE001
            log.warning("HL meta: %s", e)
        if not self.hl_meta:
            self.hl_meta_dbden()
        self.izleme_esitle()
        g = self.gorev.baslat
        g(self.fomo.calis(), "fomo")
        g(self.izleyici_oda.calis(), "izleyici_oda")
        g(self.izleyici_aday.calis(), "izleyici_aday")
        g(self.pump_akis.calis(), "pump_akis")
        g(self.kal_izle.calis(), "kaldirac_izle")
        g(dongu("ayar", A.kontrol, 2), "ayar")
        g(dongu("spot_masa", self.spot_masa.izle, lambda: A.get("spot.fiyat_dk_sn")), "spot_masa")
        g(dongu("spot_hizli", self.spot_masa.hizli, lambda: A.get("spot.hizli_sn")), "spot_hizli")
        g(dongu("spot_lab", self.spot_lab.izle, 30, ilk=5), "spot_lab")
        g(dongu("spot_cep", self.spot_cep.guncelle, lambda: A.get("cep.yenile_sn") or 1800, ilk=25), "spot_cep")
        g(dongu("kal_cep", self.kal_cep.guncelle, lambda: A.get("kal_cep.yenile_sn") or 1800, ilk=45), "kal_cep")
        g(dongu("kal_liste", self.kal_liste.tur, 1800, ilk=420), "kal_liste")
        g(dongu("yasak", self.yasak.tur, 300, ilk=30), "yasak")
        g(dongu("kal_masa", self.kal_masa.izle, 5), "kal_masa")
        g(dongu("kal_lab", self.kal_lab.izle, 30, ilk=7), "kal_lab")
        g(dongu("kal_korunma", self.kal_korunma.tur, 60, ilk=40), "kal_korunma")
        g(dongu("kal_uzlasi", self.kal_uzlasi.izle, 60, ilk=11), "kal_uzlasi")
        g(dongu("kal_trend", self.kal_trend.tur, 300, ilk=30), "kal_trend")
        g(dongu("spot_koruma", self.spot_koruma.tur, 300, ilk=90), "spot_koruma")
        g(dongu("kal_secim", self.kal_secim.tur, 1800, ilk=310), "kal_secim")
        g(dongu("kal_gecmis", self.kal_gecmis.tur, lambda: A.get("lab_kaldirac.gecmis_dk") * 60, ilk=150), "kal_gecmis")
        g(dongu("mum", self.fiyat.mum_yaz, 30), "mum")
        g(dongu("kasa", self._kasa_tur, 300, ilk=20), "kasa")
        g(dongu("bakiye", self.bakiye_guncelle, 60), "bakiye")
        g(dongu("kadro_spot", lambda: asyncio.to_thread(self.kadro["spot"].tur), lambda: A.get("lab_spot.yenile_dk") * 60, ilk=40), "kadro_spot")
        g(dongu("kadro_kal", lambda: asyncio.to_thread(self.kadro["kaldirac"].tur), lambda: A.get("lab_kaldirac.yenile_dk") * 60, ilk=60), "kadro_kal")
        g(dongu("izleme", self.izleme_esitle, 60, ilk=90), "izleme")
        g(dongu("hl_meta", self.hl_meta_yenile, 300, ilk=300), "hl_meta")
        g(self._kalici("kesif_spot", self.kesif.lider, lambda: A.get("lab_spot.kesif_saat") * 3600, ilk=120), "kesif_spot")
        g(dongu("gecmis", self.kesif.gecmisler, 1200, ilk=300), "gecmis")
        g(self._kalici("hl_lider", self.kesif.hl_lider, lambda: A.get("lab_kaldirac.kesif_saat") * 3600, ilk=180), "hl_lider")
        g(dongu("hl_dogrula", self.kesif.hl_dogrula, 600, ilk=240), "hl_dogrula")
        # 10 Kas: seçimli kopyanın puanladığı dolum arşivi artımlı güncellenir (dakikada 3 trader ≈ 60 ağırlık/dk)
        g(dongu("hl_dolum", self.kesif.hl_dolum_guncelle, 60, ilk=200), "hl_dolum")
        g(dongu("cekim", self.cekim_isle, 30, ilk=30), "cekim")
        g(dongu("mutabakat", self.yurutucu.mutabakat, 20, ilk=15), "mutabakat")
        g(dongu("nabiz", self.nabiz, 20), "nabiz")
        g(dongu("dis_nabiz", self.dis_nabiz, 120, ilk=60), "dis_nabiz")
        g(dongu("hizli_kadro", self._hizli_kadro, 20, ilk=30), "hizli_kadro")
        g(self._kalici("cuzdan_coz", self.kesif.cuzdan_coz, 7200, ilk=900), "cuzdan_coz")
        g(self._kalici("eslesme_geriye", self.eslesme.geriye, 7200, ilk=240), "eslesme_geriye")
        g(self._kalici("cuzdan_dogrula", self.eslesme.toplu_dogrula, 6 * 3600, ilk=90), "cuzdan_dogrula")
        g(dongu("uzun_spot", self.uzun.spot_tur, 1800, ilk=300), "uzun_spot")
        g(self._kalici("uzun_gt", self.uzun.gt_tur, lambda: A.get("uzun.gt_saat") * 3600, ilk=420), "uzun_gt")
        g(dongu("uyanik", uyanik_tut, 300), "uyanik")
        g(dongu("belirsiz", self.spot_masa.belirsiz_coz, 30, ilk=20), "belirsiz")
        g(dongu("bakiye_mutabakat", self.spot_masa.bakiye_mutabakat, 600, ilk=180), "bakiye_mutabakat")
        # 24 Eki: kalıcı plan — ilk=420 iken 7 dk'dan sık yeniden başlatmada (24 Eki'de 81 başlatma) hiç çalışmıyordu
        g(self._kalici("kal_mutabakat", self.kal_mutabakat, 300, ilk=150), "kal_mutabakat")   # 11 Kas: açılışta daha erken
        g(self._kalici("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")
        g(self._kalici("bakim", lambda: asyncio.to_thread(self.bakim), 86400, ilk=900), "bakim")
        g(self._kalici("yedek", lambda: asyncio.to_thread(self.yedek), 86400, ilk=600), "yedek")
        g(dongu("budama", self.spot_masa.budama, 3600, ilk=600), "budama")
        g(dongu("fiyat_buda", self.fiyat.buda, 3600, ilk=1200), "fiyat_buda")
        self._bekci_baslat()
        g(dongu("fomo_gecmis", self.kesif.fomo_gecmis, 1200, ilk=500), "fomo_gecmis")
        g(dongu("yatirma", self.yatirma_tara, 120, ilk=60), "yatirma")
        g(dongu("kal_yatirma", self.kal_yatirma_tara, 300, ilk=75), "kal_yatirma")
        g(self._kalici("kira_iade", self.kira_iade, 1800, ilk=900), "kira_iade")
        g(dongu("hesap_mutabakat", self.hesap_mutabakat, 600, ilk=300), "hesap_mutabakat")
        g(dongu("kalite", self.kalite.tur, 300, ilk=120), "kalite")
        # 9 Kas: bekçiler (etre2/bekci.py) — saatte bir sinyal arşivi + gece 04:00 kural karnesi; 10 dk'da bir değişiklik bekçisi
        g(dongu("bekci", self.bekci.saatlik, 3600, ilk=900), "bekci")
        g(dongu("bekci_degisiklik", self.bekci.degisiklik, 600, ilk=60), "bekci_degisiklik")
        # 3 Kas: WAL checkpoint ana bağlantıda kapalı (db.py) -> 30 sn'de bir iş parçacığında (olay döngüsünü kilitlemez)
        g(dongu("wal", lambda: asyncio.to_thread(lambda: (self.db.checkpoint(), self.arsiv.checkpoint())), 30, ilk=45), "wal")
        for kur in (self._arkaplan_kur, self._haberci_kur, self._sunucu_kur):
            try:
                await kur()
            except Exception:  # noqa: BLE001
                log.exception("bileşen kurulamadı: %s", kur.__name__)
        oncelik_ver()
        log.info("ETRE v2 motoru çalışıyor (spot %s · kaldıraç %s)", A.get("genel.mod_spot"), A.get("genel.mod_kaldirac"))
        self.db.olay("sistem", f"Motor başladı (v{SURUM})", onem=1)
        while True:
            await asyncio.sleep(3600)

    async def _kasa_tur(self):
        if self.fiyat._sol[1]:
            for t in TARAFLAR:
                self.kasa.baslat(t)
            self.kasa.seri_yaz()

    async def _hizli_kadro(self):
        for t, k in self.kadro.items():
            if k.son_tur == 0:
                await asyncio.to_thread(k.tur)

    async def _arkaplan_kur(self):
        from .arkaplan import Arkaplan
        self.arkaplan = Arkaplan(self)
        self.gorev.baslat(self.arkaplan.calis(), "arkaplan")

    def saglik(self) -> dict:
        s = self.arkaplan.saglik() if self.arkaplan else {}
        s["db_arka"] = {"ana": dict(self.db.arka_say, kuyruk=self.db._arka_q.qsize()),
                        "arsiv": dict(self.arsiv.arka_say, kuyruk=self.arsiv._arka_q.qsize())}
        try:
            s["risk"] = self.risk.ozet()               # v3: kanıt düzeyi ve boy çarpanı (/api/saglik)
        except Exception:  # noqa: BLE001
            log.debug("risk özeti alınamadı", exc_info=True)
        return s

    def ayar_komutu(self, degisiklik: dict, baslik: str = "Kullanıcı komutu") -> dict | None:
        """Panel / Telegram ayar komutu: karar defterine yazılarak uygulanır (arka plan henüz kurulmadıysa doğrudan)."""
        if self.arkaplan:
            return self.arkaplan.ayar_komutu(degisiklik, baslik)
        self.ayar.ayarla(degisiklik, kim=baslik)
        return None

    async def _haberci_kur(self):
        from .telegram.bot import Haberci
        self.haberci = Haberci(self)
        self.gorev.baslat(self.haberci.calis(), "haberci")

    async def _sunucu_kur(self):
        from .sunucu import Sunucu
        self.sunucu = Sunucu(self)
        await self.sunucu.baslat()

    async def kapat(self):
        gorevler = list(self.gorev.set)
        for t in gorevler:
            t.cancel()
        # 12 Kas: iptal edilen görevlerin (gönderim sonrası iz yazımı gibi) temizlik kodu DB/istemciler kapanmadan çalışsın
        if gorevler:
            try:
                await asyncio.wait(gorevler, timeout=5)
            except Exception:  # noqa: BLE001
                pass
        if getattr(self, "_nabiz_c", None) is not None:
            try:
                await self._nabiz_c.aclose()
            except Exception:  # noqa: BLE001
                pass
        try:
            self.pump_akis.bellek_kaydet()            # 25 Eki: akış belleği (eldeki miktar, gürültü) yeniden başlatmada kaybolmasın
        except Exception:  # noqa: BLE001
            log.exception("kapanışta pump akış belleği yazılamadı")
        try:
            self.fiyat.mum_yaz(hepsi=True)            # 24 Eki: bitmemiş dakikanın mumları da (yoksa her başlatmada kayıp)
        except Exception:  # noqa: BLE001
            log.exception("kapanışta mum yazılamadı")
        for x in (self.jup, self.hl, self.fiyat, self.fomo_api, self.yurutucu, self.borsa, self.kesif):
            try:
                await x.kapat()
            except Exception:  # noqa: BLE001
                pass
        await self.rpc.kapat()
        self.db.kapat()
        self.arsiv.kapat()


def kal_defter_usd(d: dict, ben: str) -> float | None:
    """Hyperliquid defter kaydının (userNonFundingLedgerUpdates delta) PERP hesabımıza USDC etkisi: + giren, − çıkan,
    0 = etkisiz, None = tanınmayan tür. Biçim 10 Kas'ta canlı yanıtla doğrulandı (send, withdraw, spotTransfer, ...)."""
    def f(k):
        try:
            return float(d.get(k) or 0)
        except (TypeError, ValueError):
            return 0.0
    tur = d.get("type")
    ben = (ben or "").lower()
    if tur == "deposit":
        return f("usdc")
    if tur == "withdraw":
        return -(f("usdc") + f("fee"))
    if tur == "accountClassTransfer":                   # spot <-> perp, aynı hesap
        return f("usdc") if d.get("toPerp") else -f("usdc")
    if tur in ("send", "internalTransfer"):
        if tur == "send" and str(d.get("token") or "USDC").upper() != "USDC":
            return 0.0
        tutar = f("usdc") or f("usdcValue") or f("amount")
        giren = str(d.get("destination") or "").lower() == ben and (tur == "internalTransfer" or d.get("destinationDex", "") == "")
        cikan = str(d.get("user") or "").lower() == ben and (tur == "internalTransfer" or d.get("sourceDex", "") == "")
        return (tutar if giren else 0.0) - ((tutar + f("fee")) if cikan else 0.0)
    if tur in ("spotTransfer", "cStakingTransfer", "borrowLend", "spotGenesis", "vaultCreate"):
        return 0.0                                      # perp teminatına dokunmaz
    return None


def oncelik_ver():
    """25 Eki (öneri 5): bot video render/yükleme yapan iş istasyonunda çalışıyor; akış soketini zamanında okumak için
    süreç önceliği NORMAL ÜSTÜ (ABOVE_NORMAL_PRIORITY_CLASS). Yüksek değil: makinenin kalanını boğmasın."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        if k.SetPriorityClass(k.GetCurrentProcess(), 0x00008000):
            log.info("süreç önceliği: normal üstü")
        else:
            log.warning("süreç önceliği verilemedi (hata %d)", ctypes.get_last_error() or k.GetLastError())
    except Exception:  # noqa: BLE001
        pass


def uyanik_tut():
    """Windows Modern Standby: ekran kapanınca masaüstü uygulamaları askıya alınır (v1'de gece duruyordu).
    ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED (5 dk'da bir tazelenir)."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)
    except Exception:  # noqa: BLE001
        pass


KAPAT_ISTEK = VERI / "motor_kapat.istek"


def _tek_motor():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 8803))
        s.listen(1)
        return s
    except OSError:
        return None


def ana():
    kayit_kur("motor")
    VERI.mkdir(exist_ok=True)
    kilit = _tek_motor()
    if kilit is None:
        log.error("başka bir ETRE v2 motoru zaten çalışıyor (8803 kilidi) — bu süreç çıkıyor")
        return
    m = Motor()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    def istisna(lp, ctx):
        # 29 Eki: Windows proactor, karşı taraf (panel zaman aşımı, WS kopması) bağlantıyı kesince kapanışta
        # ConnectionResetError basıyor (CPython bilinen hatası, zararsız) — kayıtta yüzlerce sahte ERROR üretiyordu.
        if isinstance(ctx.get("exception"), ConnectionResetError) and "_call_connection_lost" in str(ctx.get("handle", "")):
            return
        lp.default_exception_handler(ctx)
    loop.set_exception_handler(istisna)

    def dur(*_):
        for t in asyncio.all_tasks(loop):
            t.cancel()
    try:
        signal.signal(signal.SIGTERM, dur)
    except (ValueError, AttributeError):
        pass

    async def kapat_izle():
        # 24 Eki: Windows'ta Popen.terminate() = TerminateProcess (SIGTERM işleyicisi hiç çalışmaz): gözetmen motoru her
        # kod değişikliğinde sert öldürüyordu. Gözetmen önce bu dosyayı yazar; motor görevleri iptal edip kapat()'ı çalıştırır.
        while True:
            await asyncio.sleep(1)
            if KAPAT_ISTEK.exists():
                try:
                    KAPAT_ISTEK.unlink()
                except OSError:
                    pass
                log.info("gözetmen kapatma isteği: düzgün kapanış")
                # 24 Kas (Neon denetimi, doğrulandı): görevler hemen iptal ediliyordu; uçuştaki gerçek emir (HL isteği / Solana
                # işlemi) yarıda kesilince pozisyon 'aciliyor' / çekim 'gonderiliyor' kalabiliyordu. Önce uçuştakilerin bitmesi
                # beklenir (en çok KAPANIS_BEKLE_SN; gözetmen 40 sn sonra sert sonlandırır), sonra iptal.
                t0, sakin = time.time(), 0
                while time.time() - t0 < KAPANIS_BEKLE_SN and sakin < 2:
                    mesgul = bool(getattr(getattr(m, "yurutucu", None), "ucusta", None)) or \
                        getattr(getattr(m, "borsa", None), "ucusta", 0) > 0
                    sakin = 0 if mesgul else sakin + 1
                    await asyncio.sleep(0.5)
                if sakin < 2:
                    log.warning("kapanış: uçuştaki gerçek işlem %d sn'de bitmedi, yine de kapatılıyor", KAPANIS_BEKLE_SN)
                dur()
                return

    try:
        if KAPAT_ISTEK.exists():
            KAPAT_ISTEK.unlink()                      # önceki oturumdan kalmış istek yeni motoru kapatmasın
        loop.create_task(kapat_izle())
        loop.run_until_complete(m.calis())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        try:
            loop.run_until_complete(m.kapat())
        except Exception:  # noqa: BLE001
            pass
        # iptal edilen görevlere bitme fırsatı (yoksa "Task was destroyed but it is pending" ve kapanmamış bağlantılar)
        kalan = [t for t in asyncio.all_tasks(loop) if not t.done()]
        for t in kalan:
            t.cancel()
        if kalan:
            try:
                loop.run_until_complete(asyncio.wait(kalan, timeout=5))
            except Exception:  # noqa: BLE001
                pass
        loop.close()


if __name__ == "__main__":
    ana()
