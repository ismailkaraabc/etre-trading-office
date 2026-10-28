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
from .db import ARSIV, ARSIV_SEMA, DB
from .fiyat import Fiyat
from .fomo import FomoAkis, FomoApi
from .hl.api import HL, pozisyonlar
from .hl.borsa import Borsa
from .hl.izle import KaldiracIzleyici
from .kadro import Kadro
from .kaldirac.gecmis import GecmisDoldurma
from .kaldirac.lab import KaldiracLab
from .kaldirac.masa import KaldiracMasa
from .kasa import TARAFLAR, Kasa
from .kesif import Kesif
from .sim import Dolum
from .spot.lab import SpotLab
from .spot.masa import SpotMasa
from .trader import IZLENIR, KOPYALANIR, Kayit
from .yardim import Gorevler, dongu, kayit_kur
from .zincir import WSOL as WSOL_MINT
from .zincir.cuzdan import EvmCuzdan, SolanaCuzdan
from .zincir.izleyici import Izleyici
from .zincir.pumpakis import PumpAkis
from .kalite import Kalite
from .zincir.jupiter import Jupiter
from .zincir.rpc import GENEL, Bolusum, Rpc, ws_adresi
from .zincir.yurutucu import Yurutucu

log = logging.getLogger("motor")


class _AdayRpc:
    """Aday izleyici: imza sorgusu Helius'a (Chainstack ücretsiz plan getSignaturesForAddress'i reddeder),
    işlem çözümü Chainstack'e."""

    def __init__(self, helius, rpc2):
        self.helius, self.rpc2 = helius, rpc2

    async def call(self, method: str, params: list | None = None, tries: int = 3):
        r = self.helius if method == "getSignaturesForAddress" or not self.rpc2.url_fn() else self.rpc2
        return await r.call(method, params, tries)

    async def tx(self, imza: str, tries: int = 5):
        return await (self.rpc2 if self.rpc2.url_fn() else self.helius).tx(imza, tries)


class Motor:
    def __init__(self):
        self.ayar = Ayar()
        self.db = DB()
        self.arsiv = DB(ARSIV, ARSIV_SEMA)
        self.dolum = Dolum()
        A = self.ayar
        self.helius = Rpc(lambda: A.get("anahtar.helius_rpc"), "helius", rps=8)
        self.rpc2 = Rpc(lambda: A.get("anahtar.rpc2_http"), "rpc2", rps=12)
        self.genel = Rpc(lambda: GENEL, "genel", rps=2, yedek=None)
        self.rpc = Bolusum(self.helius, self.rpc2, self.genel)
        self.jup = Jupiter(A)
        self.hl = HL()
        self.fiyat = Fiyat(self.db, self.jup, self.rpc, hl_mid=self.hl.mid)
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(A, self.db, self.fiyat)
        self.spot_cuzdan = SolanaCuzdan()
        self.kal_cuzdan = EvmCuzdan()
        self.yurutucu = Yurutucu(A, self.db, self.rpc, self.jup, self.spot_cuzdan, self.fiyat)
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

        def oda_ws():
            if self.helius.kota_dolu() and (A.get("anahtar.rpc2_ws") or A.get("anahtar.rpc2_http")):
                return A.get("anahtar.rpc2_ws") or ws_adresi(A.get("anahtar.rpc2_http"))
            return ws_adresi(A.get("anahtar.helius_rpc"))
        self.izleyici_oda = Izleyici("oda", oda_ws, self.rpc,
                                     self.fiyat.sol_usd, self._zincir, denetim_sn=600, oncelik_fn=self._oncelikli, db=self.db,
                                     kota_fn=lambda n: self.helius.kota_isaretle(f"oda WS: {n}"))
        self.pump_akis = PumpAkis(self)               # 25 Eki: pump.fun + PumpSwap tek abonelik (ücretsiz, sınırsız cüzdan)
        self.kalite = Kalite(self)                    # 25 Eki: veri kalitesi bekçisi (5 dk; uyarı -> olay/Telegram, /api/saglik)
        self.izleyici_aday = Izleyici("aday", lambda: A.get("anahtar.rpc2_ws") or ws_adresi(A.get("anahtar.rpc2_http")),
                                      _AdayRpc(self.helius, self.rpc2), self.fiyat.sol_usd, self._zincir,
                                      denetim_sn=10800, abone_paket=1, abone_ara=0.45, denetim_maks=60, db=self.db)
        self.kal_izle = KaldiracIzleyici(A, self.hl, self._kal_olay, self.arsiv_hl_dolum)
        self.spot_masa = SpotMasa(self)
        self.spot_lab = SpotLab(self)
        self.kal_masa = KaldiracMasa(self)
        self.kal_lab = KaldiracLab(self)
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
        self.ajanlar = None
        self.haberci = None
        self.sunucu = None
        self._akis_bekleyen: dict[str, float] = {}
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

    def _izlenir(self, t: dict | None, cikis: bool) -> bool:
        """IZLENIR durumdaki trader'ın her sinyali; izlemeden çıkmış ama açık pozisyonu kalmış trader'ın
        yalnız çıkış sinyali (satış/kapatma) işlenir: pozisyon trader'la birlikte kapanır, yetim kalmaz."""
        if not t:
            return False
        if t["durum"] in IZLENIR:
            return True
        return cikis and bool(self.db.val("SELECT 1 FROM pozisyon WHERE trader_id=? AND durum IN ('acik','aciliyor')"
                                          " LIMIT 1", (t["id"],), 0))

    def _ilk_mi(self, tid: int, mint: str, ts: float, sid: int, trade: str | None = None) -> bool:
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
        return not self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='buy' AND id<>?"
                               " AND ts>=? AND ts>? AND ts<=? AND COALESCE(usd, 1e18)>=?",
                               (tid, mint, sid, ts - 86400, cikis, ts + 1, toz), 0)

    async def _spot_isle(self, s: dict, t: dict):
        sid = self._sinyal_yaz(s)
        if not sid:
            return
        s["id"] = sid
        self.kayit.son_islem(t["id"], s["ts"])
        ilk = s["yon"] == "buy" and self._ilk_mi(t["id"], s["varlik"], s["ts"], sid, (s.get("ekstra") or {}).get("trade"))
        try:
            await self.spot_lab.sinyal(s, t, ilk)
        except Exception:  # noqa: BLE001
            log.exception("spot lab sinyal hatası")
        if t["durum"] in KOPYALANIR or (s["yon"] == "sell"):
            try:
                await self.spot_masa.sinyal(s, t, ilk)
            except Exception:  # noqa: BLE001
                log.exception("spot masa sinyal hatası")

    async def _zincir(self, ev: dict):
        t = self.kayit.cuzdanla(ev["cuzdan"])
        if not self._izlenir(t, ev["yon"] == "sell"):
            return
        self.say["sinyal_zincir"] += 1
        sembol = (self.fiyat.bilgi.get(ev["mint"]) or {}).get("sembol")
        await self._spot_isle(dict(uid=ev["uid"], taraf="spot", trader_id=t["id"], ts=ev["ts"], alinan_ts=time.time(),
                                   yon=ev["yon"], varlik=ev["mint"], sembol=sembol, usd=ev.get("usd"),
                                   fiyat_usd=ev.get("fiyat_usd"), oran=ev.get("oran"), kaynak=ev["kaynak"],
                                   ekstra={"imza": ev.get("imza"), "kalan": ev.get("kalan")}), t)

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
        await self._akis_isle(a, t, yon, ts, mint)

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
        await self._spot_isle(dict(uid=f"akis:{a.get('eventId') or a.get('id')}", taraf="spot", trader_id=t["id"], ts=ts,
                                   alinan_ts=time.time(), yon=yon, varlik=mint, sembol=a.get("token"), usd=usd,
                                   fiyat_usd=None, oran=None, kaynak="akis", ekstra=ekstra), t)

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
        t = self.kayit.adla("kaldirac", e["adres"]) or next(
            (x for x in self.kayit.liste("kaldirac") if x["kimlik"] == e["adres"]), None)
        if not self._izlenir(t, e["eylem"] in ("close", "reduce", "flip")):
            return
        self.say["sinyal_hl"] += 1
        sid = self._sinyal_yaz(dict(uid=f"hl:{e['adres']}:{e['coin']}:{int(e['ts']*1000)}", taraf="kaldirac",
                                    trader_id=t["id"], ts=e["ts"], alinan_ts=time.time(), yon=e["eylem"],
                                    varlik=e["coin"], sembol=e["coin"], usd=abs(e["sonra"] - e["once"]) * (e["px"] or 0),
                                    fiyat_usd=e.get("giris") or e.get("px"), oran=(e["sonra"] / e["once"]) if e["once"] else None,
                                    kaynak=e["kaynak"], ekstra={"yon": e["yon"], "kaldirac": e.get("kaldirac"),
                                                                "once": e["once"], "sonra": e["sonra"],
                                                                "hesap": e.get("hesap")}))
        if not sid:
            return
        self.kayit.son_islem(t["id"], e["ts"])
        try:
            await self.kal_lab.olay(e, t, sid)
        except Exception:  # noqa: BLE001
            log.exception("kaldıraç lab olay hatası")
        try:
            await self.kal_masa.olay(e, t, sid)
        except Exception:  # noqa: BLE001
            log.exception("kaldıraç masa olay hatası")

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
                    st = pozisyonlar(await self.hl.durum(a, coin.split(":")[0] if ":" in coin else None))
                except Exception:  # noqa: BLE001
                    continue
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

    def arsiv_hl_dolum(self, adres: str, dolumlar: list):
        rows = []
        for f in dolumlar or []:
            try:
                rows.append((str(f.get("tid")), adres, int(f.get("time") or 0), f.get("coin"), float(f.get("px") or 0),
                             float(f.get("sz") or 0), f.get("side"), f.get("dir"), float(f.get("closedPnl") or 0),
                             float(f.get("fee") or 0), float(f.get("startPosition") or 0)))
            except (TypeError, ValueError):
                continue
        self.arsiv.xmany("INSERT OR IGNORE INTO hl_dolum VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)

    # ------------------------------------------------------------------ kadro geri çağrıları
    def kadro_sonuc(self, taraf: str, tid: int, sonuc: float):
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
        oda, aday, lab = {}, {}, {}
        for t in self.kayit.liste("spot", IZLENIR):
            if not t.get("cuzdan"):
                continue
            if t["durum"] in KOPYALANIR:
                oda[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]
            elif t["durum"] == "aday":
                aday[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]
            elif t["durum"] == "izleniyor":
                lab[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]
        for w in self._oncelikli():
            oda.setdefault(w, w[:6])
        # uzun dönem keşif kohortu (ve kontrol grubu) zincir izleme slotlarına önce girer: lab ölçümü onlara bağlı
        kohort = {t["cuzdan"] for t in self.kayit.liste("spot", IZLENIR) if t.get("cuzdan")
                  and '"kohort": "uzun' in (t.get("param") or "")}
        aday_lst = sorted(aday.items(), key=lambda x: x[0] not in kohort)[: int(A.get("lab_spot.zincir_aday_max"))]
        # lab: kohort > FOMO akışında görünmeyen (başka ölçüm yolu yok: Kolscan/GT) > FOMO trader'ı (puana göre)
        akista = {t["cuzdan"]: t for t in self.kayit.liste("spot", ("izleniyor",)) if t.get("cuzdan")}
        lab_lst = sorted(lab.items(), key=lambda x: (x[0] not in kohort,
                                                     str((akista.get(x[0]) or {}).get("kaynak") or "").startswith("fomo"),
                                                     -float((akista.get(x[0]) or {}).get("puan") or 0)))
        lab_lst = lab_lst[: int(A.get("lab_spot.zincir_lab_max"))]
        if A.get("anahtar.rpc2_http"):
            self.izleyici_oda.ayarla(oda)
            self.izleyici_aday.ayarla(dict(aday_lst + lab_lst))
        else:
            self.izleyici_oda.ayarla({**oda, **dict(aday_lst[:30])})
            self.izleyici_aday.ayarla({})
        kat = {}
        for t in self.kayit.liste("kaldirac", ("izleniyor", "aday", "oda", "deneme")):
            kat[t["kimlik"]] = "oda" if t["durum"] in KOPYALANIR else ("aday" if t["durum"] == "aday" else "lab")
        for p in self.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf='kaldirac' AND durum='acik'"):
            t = self.kayit.get(p["trader_id"])
            if t:
                kat[t["kimlik"]] = "oda" if t["durum"] in KOPYALANIR or t["kimlik"] not in kat else kat[t["kimlik"]]
        self.kal_izle.ayarla(kat)

    # ------------------------------------------------------------------ periyodik işler
    async def hl_meta_yenile(self):
        uni, ctx = await self.hl.meta()
        rows = []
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
        self.db.xmany("INSERT OR REPLACE INTO hl_varlik VALUES (?,?,?,?,?,?,?,?,?)", rows)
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

    async def cekim_isle(self):
        """Bekleyen çekimler: en yakın güvenli anda (uçuşta işlem yok, serbest nakit var) parça parça gönder."""
        for c in self.kasa.bekleyen_cekimler():
            taraf = c["taraf"]
            o = self.kasa.ozet(taraf)
            kalan = c["istenen_sol"] - (c["gonderilen_sol"] or 0)
            if taraf == "spot":
                serbest = max(0.0, o["serbest"] - 0.005)
            else:
                serbest = max(0.0, o["serbest"] / (o["sol_usd"] or 1))
            parca = min(kalan, serbest)
            if parca < 0.001:
                continue
            if c["mod"] == "sim":
                self.kasa.cekim_kaydet(c, parca, imza="sim")
                self.db.olay("cekim", f"{taraf}: ana cüzdana {parca:.4f} SOL gönderildi (sim)", taraf=taraf, onem=2,
                             veri={"sol": parca, "talep": c["id"], "kalan": kalan - parca})
                continue
            if taraf == "spot":
                if self.yurutucu.ucusta:
                    continue
                try:
                    r = await self.yurutucu.aktar(c["hedef"], parca)
                except Exception as e:  # noqa: BLE001
                    self.db.x("UPDATE cekim SET notlar=?, son_ts=? WHERE id=?", (str(e)[:200], time.time(), c["id"]))
                    continue
                if r["durum"] == "tamam":
                    self.kasa.cekim_kaydet(c, parca, imza=r.get("imza"))
                    self.db.olay("cekim", f"spot: ana cüzdana {parca:.4f} SOL gönderildi", taraf="spot", onem=3,
                                 veri={"sol": parca, "imza": r.get("imza")})
            else:
                self.db.x("UPDATE cekim SET notlar=? WHERE id=?",
                          ("kaldıraç çekimi: Hyperliquid -> Arbitrum USDC -> köprü (Finans odasında adım adım)", c["id"]))

    async def bakiye_guncelle(self):
        if self.ayar.get("genel.mod_spot") == "gercek" and self.spot_cuzdan.var():
            try:
                self.kasa.zincir_bakiye["spot"] = await self.yurutucu.bakiye()
                self._bakiye_hata = 0
            except Exception as e:  # noqa: BLE001
                # 24 Eki: gerçek modda kasa eski bakiyeyle hesaplanırken sessiz kalınmaz (10 dk'da bir uyarı)
                self._bakiye_hata = getattr(self, "_bakiye_hata", 0) + 1
                if self._bakiye_hata % 10 == 1:
                    log.warning("spot zincir bakiyesi okunamadı (%d. kez, kasa son bilinen bakiyeyle): %s", self._bakiye_hata, e)

    async def hesap_mutabakat(self):
        """24 Eki: GERÇEK modda kendi hesaplarımız ↔ defter (yalnız uyarı, kendiliğinden işlem yapmaz; aynı sorun 6 sa'te bir).
        Kaldıraç: HL hesabındaki coin boyu, açık gerçek pozisyonların toplamından %2+ farklıysa. Spot: cüzdanda açık
        pozisyonu olmayan token (sahipsiz, kimse satmaz) ya da açık pozisyonun tokenı cüzdanda yoksa. Uçuşta/belirsiz
        işlem varken o varlık atlanır."""
        sorunlar = []
        if self.ayar.get("genel.mod_kaldirac") == "gercek" and self.kal_cuzdan.adres:
            from .hl.api import pozisyonlar
            st = pozisyonlar(await self.hl.durum(self.kal_cuzdan.adres))
            defter: dict[str, float] = {}
            askida = {r["varlik"] for r in self.db.q(
                "SELECT varlik FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND (durum IN"
                " ('aciliyor','belirsiz') OR durum_json LIKE '%kapat_bekle%' OR durum_json LIKE '%ekle_bekle%')")}
            for p in self.db.q("SELECT varlik, yon, kalan FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                               " AND gercek=1 AND durum='acik'"):
                defter[p["varlik"]] = defter.get(p["varlik"], 0.0) + (p["kalan"] or 0) * (1 if p["yon"] == "long" else -1)
            for coin in (set(defter) | set(st)) - askida:
                h, d = (st.get(coin) or {}).get("szi") or 0.0, defter.get(coin, 0.0)
                if abs(h - d) > 0.02 * max(abs(h), abs(d), 1e-12):
                    sorunlar.append(("kaldirac", coin, f"Hyperliquid hesabında {coin} {h:+.6g}, defterde {d:+.6g}"))
        if self.ayar.get("genel.mod_spot") == "gercek" and self.spot_cuzdan.var() and not self.yurutucu.ucusta:
            acik = {r["varlik"] for r in self.db.q("SELECT varlik FROM pozisyon WHERE taraf='spot' AND defter='ana'"
                                                   " AND gercek=1 AND durum IN ('acik','aciliyor','belirsiz')")}
            cuzdan = {t["mint"] for t in await self.yurutucu.tokenlar() if t["ham"] > 0} - {WSOL_MINT}
            bizim = {r["varlik"] for r in self.db.q("SELECT DISTINCT varlik FROM pozisyon WHERE taraf='spot' AND gercek=1")}
            for mint in (cuzdan - acik) & bizim:            # gönderilen spam/airdrop tokenları sayılmaz
                sorunlar.append(("spot", mint, f"cüzdanda {mint[:6]}… tokenı var ama açık pozisyon yok (sahipsiz)"))
            bekleyen = {r["varlik"] for r in self.db.q("SELECT varlik FROM pozisyon WHERE taraf='spot' AND gercek=1"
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
            "SELECT DISTINCT varlik FROM pozisyon WHERE taraf='spot' AND gercek=1 AND"
            " (durum IN ('acik','aciliyor','belirsiz') OR durum_json LIKE '%bekleyen_satis%')")}
        haric |= {r["mint"] for r in self.db.q("SELECT json_extract(ham,'$.mint') mint FROM islem WHERE gercek=1"
                                               " AND durum IN ('gonderiliyor','belirsiz')")}
        geri = await self.yurutucu.bos_hesaplari_kapat({m for m in haric if m})
        if geri > 0:
            self.db.olay("sistem", f"spot: boş token hesapları kapatıldı, ~{geri:.4f} SOL kira geri alındı", taraf="spot",
                         onem=1, veri={"sol": geri})
            self.kasa.zincir_bakiye["spot"] = await self.yurutucu.bakiye()

    async def yatirma_tara(self):
        """Gerçek modda spot cüzdanına DIŞARIDAN gelen/giden SOL: yatırma/çekim olarak kaydedilir (kâr sanılmaz).
        Kendi işlemlerimiz (islem tablosundaki imzalar) hariç; token hareketi olan işlemler takas sayılır, atlanır."""
        if self.ayar.get("genel.mod_spot") != "gercek" or not self.spot_cuzdan.adres:
            return
        w = self.spot_cuzdan.adres
        try:
            imzalar = await self.rpc.call("getSignaturesForAddress", [w, {"limit": 15}]) or []
        except Exception:  # noqa: BLE001
            return
        son = self.db.meta("yatirma_son_imza")
        yeniler = []
        for x in imzalar:
            if x["signature"] == son:
                break
            yeniler.append(x)
        if not yeniler:
            return
        bizim = {r["imza"] for r in self.db.q("SELECT imza FROM islem WHERE gercek=1 AND imza IS NOT NULL AND ts>=?",
                                              (time.time() - 3 * 86400,))}
        for x in reversed(yeniler):
            if x.get("err") or x["signature"] in bizim or not son:
                continue
            tx = await self.rpc.tx(x["signature"])
            if not tx:
                continue
            meta = tx.get("meta") or {}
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
        self.db.meta_yaz("yatirma_son_imza", imzalar[0]["signature"])

    def nabiz(self):
        self.db.meta_yaz("nabiz", {"ts": time.time(), "surum": SURUM, "pid": os.getpid(),
                                   "baslangic": self.basladi})

    # ------------------------------------------------------------------ çalıştırma
    # ------------------------------------------------------------------ 24 Eki: bekçi, kalıcı zamanlama, bakım
    def _bekci_baslat(self):
        """Olay döngüsü bekçisi: döngü 250 ms'de bir kalp atar; ayrı iş parçacığı 1 sn'den uzun susmayı görürse ana iş
        parçacığının o anki yığınını günlüğe yazar (30 sn'de en çok bir kez). 2–3 sn takılmaların kaynağını bulmak için."""
        durum = {"ts": time.monotonic(), "son_log": 0.0}
        ana = threading.main_thread().ident
        self.say_bekci = {"takilma": 0, "en_uzun": 0.0, "son": deque(maxlen=200)}   # son: (bitiş ts, süre) — 28 Eki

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
                        cer = sys._current_frames().get(ana)
                        yigin = "".join(x for x in traceback.format_stack(cer)[-14:] if "importlib" not in x) if cer else "?"
                        log.warning("olay döngüsü %.1f sn kilitli; şu an çalışan:\n%s", gec, yigin)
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

    async def calis(self):
        A = self.ayar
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
        g(dongu("kal_masa", self.kal_masa.izle, 5), "kal_masa")
        g(dongu("kal_lab", self.kal_lab.izle, 30, ilk=7), "kal_lab")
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
        g(dongu("cekim", self.cekim_isle, 30, ilk=30), "cekim")
        g(dongu("mutabakat", self.yurutucu.mutabakat, 20, ilk=15), "mutabakat")
        g(dongu("nabiz", self.nabiz, 20), "nabiz")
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
        g(self._kalici("kal_mutabakat", self.kal_mutabakat, 300, ilk=420), "kal_mutabakat")
        g(self._kalici("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")
        g(self._kalici("bakim", lambda: asyncio.to_thread(self.bakim), 86400, ilk=900), "bakim")
        g(self._kalici("yedek", lambda: asyncio.to_thread(self.yedek), 86400, ilk=600), "yedek")
        g(dongu("budama", self.spot_masa.budama, 3600, ilk=600), "budama")
        g(dongu("fiyat_buda", self.fiyat.buda, 3600, ilk=1200), "fiyat_buda")
        self._bekci_baslat()
        g(dongu("fomo_gecmis", self.kesif.fomo_gecmis, 1200, ilk=500), "fomo_gecmis")
        g(dongu("yatirma", self.yatirma_tara, 120, ilk=60), "yatirma")
        g(self._kalici("kira_iade", self.kira_iade, 1800, ilk=900), "kira_iade")
        g(dongu("hesap_mutabakat", self.hesap_mutabakat, 600, ilk=300), "hesap_mutabakat")
        g(dongu("kalite", self.kalite.tur, 300, ilk=120), "kalite")
        for kur in (self._ajanlar_kur, self._haberci_kur, self._sunucu_kur):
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

    async def _ajanlar_kur(self):
        from .ajanlar import Ofis
        self.ajanlar = Ofis(self)
        self.gorev.baslat(self.ajanlar.calis(), "ajanlar")

    async def _haberci_kur(self):
        from .telegram.bot import Haberci
        self.haberci = Haberci(self)
        self.gorev.baslat(self.haberci.calis(), "haberci")

    async def _sunucu_kur(self):
        from .sunucu import Sunucu
        self.sunucu = Sunucu(self)
        await self.sunucu.baslat()

    async def kapat(self):
        for t in list(self.gorev.set):
            t.cancel()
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
