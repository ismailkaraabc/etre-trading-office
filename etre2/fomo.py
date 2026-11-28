"""fomoapi.io: canlı alarm akışı (ücretsiz planda 15 sn gecikmeli; tüm FOMO trader'ları) + REST (liderlik, kullanıcı).

Akış = spot lab'ın ana gözü: 500 trader'ı zincirde tek tek izlemek ücretsiz bütçeye sığmaz; FOMO kullanıcılarının
alım/satımları buradan bedavaya gelir. Satış alarmında `realizedPnlUsd` (trader'ın kendi gerçekleşen kârı) vardır.
Ana oda trader'ları ayrıca zincirden anlık izlenir; akış onlar için yedek ve doğrulamadır.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx

from . import VERI

log = logging.getLogger("fomo")
API = "https://api.fomoapi.io"
WS = "wss://api.fomoapi.io/ws/alerts"
GECIKMELI = VERI / "fomo_gecikmeli.json"          # ücretsiz plan anahtarları: 15 sn gecikmeli


class FomoApi:
    # 27 Kas: kredi bilgisi yalnız istek yanıtından öğreniliyor, bütün tüketiciler de "kredi < eşik ise istek atma" diyordu ->
    # kredi bir kez 0 görülünce (402) yenilense bile motor yeniden başlayana dek HİÇBİR istek atılmıyor, liderlik keşfi /
    # geçmiş puanı / cüzdan çözme sessizce ölü kalıyordu. Artık bilgi KREDI_TAZE_SN'den eskiyse "bilinmiyor" sayılır
    # (tek deneme isteği gider; kredi yoksa 402 döner, harcama olmaz).
    KREDI_TAZE_SN = 6 * 3600

    def __init__(self, ayar):
        self.ayar = ayar
        self.c = httpx.AsyncClient(timeout=45)
        self._kredi: dict[str, int] = {}          # anahtar -> son bilinen kalan kredi
        self._kredi_ts: dict[str, float] = {}     # anahtar -> o bilginin zamanı
        self.tukendi_ts = 0.0                     # bütün anahtarlar son kez ne zaman 401/402 döndü
        self._tukendi_uyari_ts = 0.0

    def _kredi_yaz(self, k: str, v: int):
        self._kredi[k] = v
        self._kredi_ts[k] = time.time()

    def anahtarlar(self) -> list[str]:
        ana = self.ayar.get("anahtar.fomo_api_key") or ""
        ek = [x.strip() for x in str(self.ayar.get("anahtar.fomo_api_ek") or "").split(",") if x.strip()]
        return list(dict.fromkeys(k for k in [ana, *ek] if k))

    @property
    def kredi(self) -> int | None:
        """Anahtarların en yüksek kalan kredisi (keşif eşikleri buna bakar). Kredisi henüz bilinmeyen anahtar varsa
        None (eşik engellemez; ilk istek o anahtarla gider ve kredisi öğrenilir)."""
        ks = self.anahtarlar()
        now = time.time()
        if any(k not in self._kredi or now - self._kredi_ts.get(k, 0.0) > self.KREDI_TAZE_SN for k in ks):
            return None
        v = [self._kredi[k] for k in ks]
        return max(v) if v else None

    @kredi.setter
    def kredi(self, v):
        pass

    def toplam_kredi(self) -> int:
        return sum(self._kredi.get(k, 0) for k in self.anahtarlar())

    async def get(self, yol: str, **p):
        ks = self.anahtarlar()
        if not ks:
            raise RuntimeError("fomoapi anahtarı yok")
        # bilinmeyen / bilgisi BAYAT anahtar önce (kredisi öğrenilsin), sonra en çok kalan. 28 Kas (bağımsız denetim): bayat anahtar
        # sıralamada eski değeriyle duruyordu -> istek hep en dolu anahtara gidiyor, öteki hiç tazelenmiyor, `kredi` kalıcı None olup
        # bütün kredi eşikleri devre dışı kalıyordu.
        now = time.time()
        ks.sort(key=lambda k: -(10 ** 9 if (k not in self._kredi or now - self._kredi_ts.get(k, 0.0) > self.KREDI_TAZE_SN)
                                else self._kredi[k]))
        son = None
        for k in ks:
            for i in range(3):
                r = await self.c.get(f"{API}{yol}", params=p or None, headers={"Authorization": f"Bearer {k}"})
                kalan = r.headers.get("x-credits-remaining")
                if kalan and kalan.isdigit():
                    self._kredi_yaz(k, int(kalan))
                if r.status_code == 503 and i < 2:
                    await asyncio.sleep(3 * (i + 1))
                    continue
                break
            if r.status_code in (401, 402, 403, 429):
                if r.status_code in (401, 402):
                    self._kredi_yaz(k, 0)
                son = r
                continue                                   # bu anahtar tükendi/geçersiz: sıradakine
            r.raise_for_status()
            return r.json()
        if son.status_code in (401, 402):
            now = time.time()
            self.tukendi_ts = now
            if now - self._tukendi_uyari_ts >= self.KREDI_TAZE_SN:
                self._tukendi_uyari_ts = now
                log.warning("FOMO API: %d anahtarın hepsi %s döndü (kredi bitti / anahtar geçersiz) — liderlik keşfi, geçmiş puanı "
                            "ve cüzdan çözme çalışmıyor; %d saat sonra yeniden denenecek", len(ks), son.status_code,
                            self.KREDI_TAZE_SN // 3600)
        son.raise_for_status()

    async def liderlik(self, pencere: str = "7d", n: int = 150) -> list[dict]:
        j = await self.get(f"/v2/leaderboard/{pencere}", limit=n)
        return j.get("traders") or []

    async def kullanici(self, ad: str) -> dict:
        return await self.get(f"/v2/users/{ad}")

    async def tutanlar(self, mint: str) -> list[dict]:
        j = await self.get(f"/token/{mint}/holders")
        return (j or {}).get("holders") or [] if isinstance(j, dict) else []

    async def kapat(self):
        await self.c.aclose()


class FomoAkis:
    SESSIZ_SN = 600

    def __init__(self, ayar, cb):
        self.ayar, self.cb = ayar, cb
        self.sessiz = 0
        self.bagli = False
        self.gecikme: int | None = None
        self.alarm = 0
        self.son_alarm = 0.0
        self.kopma = 0
        self._gecikmeli: dict[str, float] = {}       # anahtar -> gecikmeli görüldüğü an (6 saat sonra yeniden sınanır)
        try:                                          # 22 Eki: diskte; yeniden başlatmada gecikmeli anahtar önce denenmesin
            self._gecikmeli = {k: float(v) for k, v in json.loads(GECIKMELI.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError, AttributeError):
            pass

    def _gecikmeli_yaz(self):
        try:
            gec = GECIKMELI.with_suffix(".tmp")
            gec.write_text(json.dumps(self._gecikmeli), encoding="utf-8")
            gec.replace(GECIKMELI)
        except OSError:
            log.warning("FOMO gecikmeli anahtar listesi yazılamadı")

    def _anahtar(self) -> str:
        ana = self.ayar.get("anahtar.fomo_api_key") or ""
        ek = [x.strip() for x in str(self.ayar.get("anahtar.fomo_api_ek") or "").split(",") if x.strip()]
        ks = list(dict.fromkeys(k for k in [ana, *ek] if k))
        now = time.time()
        uygun = [k for k in ks if now - self._gecikmeli.get(k, 0) > 6 * 3600]
        return (uygun or ks or [""])[0]

    async def calis(self):
        import websockets
        bekle = 1
        while True:
            k = self._anahtar()
            if not k:
                await asyncio.sleep(30)
                continue
            try:
                async with websockets.connect(f"{WS}?key={k}", ping_interval=20, ping_timeout=30, max_size=None) as ws:
                    self.bagli, bekle = True, 1
                    son_gecerli = time.time()
                    while True:
                        # 24 Eki: bağlantı açık ama alarm gelmiyorsa (sunucu tarafı takılma) sessizce beklenmez.
                        # 15 Kas: ölçüt "hiç mesaj yok" değil "GEÇERLİ Solana alım/satım alarmı yok": sunucu başka zincir /
                        # başka tür mesaj göndermeyi sürdürünce zamanlayıcı sıfırlanıyor, Solana alarmları 20+ dk kesik kalıyordu
                        # (20:02–20:20; kalite uyarısı fomo_sessiz). Normal hız ~1 alarm/dk.
                        kalan = self.SESSIZ_SN - (time.time() - son_gecerli)
                        ham = None
                        if kalan > 0:
                            try:
                                ham = await asyncio.wait_for(ws.recv(), timeout=kalan)
                            except asyncio.TimeoutError:
                                ham = None
                        if ham is None:
                            self.sessiz += 1
                            log.warning("FOMO akışı %d sn'dir Solana alarmı göndermiyor, yeniden bağlanılıyor", self.SESSIZ_SN)
                            break
                        try:
                            a = json.loads(ham)
                        except json.JSONDecodeError:
                            continue
                        if a.get("type") == "welcome":
                            self.gecikme = a.get("delaySeconds")
                            log.info("FOMO akışı bağlandı (gecikme %s sn)", self.gecikme or 0)
                            if (self.gecikme or 0) > 0:
                                self._gecikmeli[k] = time.time()
                                self._gecikmeli_yaz()
                                if self._anahtar() != k:
                                    break                  # gecikmeli anahtar: gerçek zamanlı olanı dene
                            continue
                        if a.get("type") != "alert" or a.get("alertType") not in ("buy", "sell"):
                            continue
                        if str(a.get("chain")).lower() != "solana" or not a.get("tokenAddress"):
                            continue
                        self.alarm += 1
                        self.son_alarm = son_gecerli = time.time()
                        try:
                            await self.cb(a)
                        except Exception:  # noqa: BLE001
                            log.exception("akış alarmı işlenemedi")
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                self.bagli = False
                self.kopma += 1
                log.warning("FOMO akışı koptu (%s), %d sn sonra yeniden", type(e).__name__, bekle)
                await asyncio.sleep(bekle)
                bekle = min(bekle * 2, 60)

    def durum(self) -> dict:
        return {"bagli": self.bagli, "gecikme": self.gecikme, "alarm": self.alarm, "son": self.son_alarm,
                "kopma": self.kopma, "sessiz": self.sessiz}
