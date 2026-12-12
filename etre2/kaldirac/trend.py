"""KALDIRAÇ TREND (5 Kas, kullanıcı: "kâr edeceğini düşündüğün sistemi kur") — trader takibi yerine büyük coinlerde günlük yön:
fiyat 7/14/30 gün öncesine göre çoğunluk hangi yöndeyse o yönde pozisyon tutulur, yön değişince çevrilir. Toplam brüt maruziyet
kasa kadar (coin başına kasa/n), stop yok (likidasyon dışında), hedef günde bir hesaplanır.

Kanıt (araclar/trend_geriye.py, HL 1 sa mum + funding, 176 gün, ücret %0,055/yön): +%22 Sharpe 1,25 en kötü düşüş −%23, 7/14/30 gün
ayrı ayrı da artı (+%29 / +%15 / +%18). Zayıf yan: kârın çoğu Ağustos'tan (+%25), son üçte bir yatay; yeniden dengeleme saati
sonucu −%6..+%31 oynatıyor. Uzlaşı aynı dönemde 30 gün dolumla sınandı (n173, işlem başına +%0,1) -> yalnız lab'da kaldı."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from ..hl.api import ONCELIK_EK

log = logging.getLogger("kaldirac.trend")

SAAT_MS = 3_600_000
GUN_MS = 24 * SAAT_MS


BELIRSIZ = "belirsiz"


def yon_hesapla(mumlar: list[dict], son_fiyat: float, gunler: list[int], simdi_ms: int, min_oy: int = 0) -> str | None:
    """Saatlik mumlardan yön: şimdiki fiyat her gün sayısı için o kadar gün önceki kapanışla kıyaslanır, çoğunluk (eşitlikte yok).
    7 Ara: |oy| < min_oy ise BELIRSIZ (pozisyon tutulmaz). None = geçmiş eksik (karar verilmez, eski hedef korunur)."""
    ok = yon_oku(mumlar, son_fiyat, gunler, simdi_ms)
    if ok is None:
        return None                          # geçmiş eksik: bu coin için karar verilmez
    oy = sum(ok)
    if min_oy and abs(oy) < min_oy:
        return BELIRSIZ
    return "long" if oy > 0 else "short" if oy < 0 else None


def yon_oku(mumlar: list[dict], son_fiyat: float, gunler: list[int], simdi_ms: int) -> list[int] | None:
    """8 Ara (kullanıcı: "dönemlere göre okumalar short mu long mu görünsün"): her gün sayısı için +1 (fiyat o günden yukarıda,
    long oyu) / −1 (aşağıda, short oyu) / 0. gunler sırasıyla. None = geçmiş eksik."""
    return oku_kapanis(sorted((int(x["t"]), float(x["c"])) for x in mumlar), son_fiyat, gunler, simdi_ms)


def oku_kapanis(kapanis: list[tuple[int, float]], son_fiyat: float, gunler: list[int], simdi_ms: int) -> list[int] | None:
    """yon_oku'nun sıralı (t, kapanış) listesiyle çalışan hali (11 Ara: anlık okuma her panel isteğinde, bisect ile hızlı)."""
    import bisect
    out = []
    for g in gunler:
        i = bisect.bisect_right(kapanis, (simdi_ms - int(g) * 24 * SAAT_MS, float("inf")))
        if i == 0:
            return None
        ref = kapanis[i - 1][1]
        out.append(1 if son_fiyat > ref else -1 if son_fiyat < ref else 0)
    return out


def oynaklik(mumlar: list[dict], son_fiyat: float, simdi_ms: int, gun: int = 30) -> float | None:
    """9 Ara: son `gun` günün günlük getirilerinin standart sapması (şimdiden geriye 24 sa adımlı kapanışlar; şimdi = son_fiyat).
    araclar/olcum_trend_karsi_olgu.py oynaklik() ile aynı. Yeterli geçmiş yoksa (11 getiriden az) None."""
    import statistics
    kapanis = sorted((int(x["t"]), float(x["c"])) for x in mumlar)
    if not kapanis or not son_fiyat:
        return None
    seri = [float(son_fiyat)]
    for k in range(1, gun + 1):
        eski = [c for t, c in kapanis if t + SAAT_MS <= simdi_ms - k * GUN_MS]
        if not eski:
            break
        seri.append(eski[-1])
    r = [seri[i] / seri[i + 1] - 1 for i in range(len(seri) - 1) if seri[i + 1] > 0]
    return statistics.pstdev(r) if len(r) > 10 else None


def risk_kaldirac(sig: float, k: float, coin_maks: float, ust: float, maks_alti: float, stop_pay: float = 0.8) -> int:
    """9 Ara: yedek stop (likidasyon mesafesinin stop_pay'ı) ≈ k × σ olacak kaldıraç. Likidasyon mesafesi 1/lev − 1/(2·maks)
    (kurallar.kaldirac_tavan). Tamsayı, AŞAĞI yuvarlanır (borsa tamsayı kaldıraç; stop en az k σ uzakta), en az 1, en çok
    min(ust, coin_maks − maks_alti)."""
    m = float(coin_maks or 20)
    istek = 1.0 / (k * sig / stop_pay + 1.0 / (2.0 * m))
    tavan = min(float(ust), m - float(maks_alti or 0))
    return max(1, int(min(istek, tavan)))


def risk_paylari(sig: dict, yon: dict, n: float) -> dict:
    """9 Ara: coin -> kasa × trend_kat'ın payı, ∝ 1/σ. Listedeki (yon) σ'sı bilinen coinler üzerinden; toplam = σ'lı coin / n
    (eşit boyla aynı toplam). Belirsiz coinin payı nakitte kalır (eşit boydaki gibi)."""
    v = {c: float(s) for c, s in (sig or {}).items() if c in yon and s and float(s) > 0}
    if not v or n <= 0:
        return {}
    S = sum(1 / s for s in v.values())
    return {c: (1 / s) / S * len(v) / n for c, s in v.items()}


def sonraki_okuma_ts(aralik_saat: int, simdi: float | None = None) -> float:
    """Bir sonraki dönem sınırı (UTC; 12 sa -> 00:00 / 12:00). Yön bu andan sonraki ilk turda (5 dk'da bir) hesaplanır."""
    simdi = time.time() if simdi is None else simdi
    ar = int(aralik_saat or 24)
    adim = (ar if 0 < ar < 24 else 24) * 3600
    return (int(simdi) // adim + 1) * adim


def hacim_sirala(gunluk: dict[str, list[dict]], simdi_ms: int, n: int, hacim_gun: int, gecmis_gun: int) -> tuple[list[str], dict]:
    """7 Ara: coin -> günlük mumlar ({t, v, c}). Puan = son hacim_gun günün USD hacmi (v × kapanış). En eski mumu gecmis_gun'den
    yeni olan (yön hesabına yetecek geçmişi yok) elenir. Döner: (ilk n coin, puanlar). araclar/olcum_trend_karsi_olgu --evren ile aynı."""
    puan = {}
    for c, ham in gunluk.items():
        try:
            ts = [(int(x["t"]), float(x["v"]) * float(x["c"])) for x in ham or []]
        except (KeyError, TypeError, ValueError):
            continue
        if not ts or min(t for t, _ in ts) > simdi_ms - gecmis_gun * GUN_MS:
            continue
        puan[c] = sum(v for t, v in ts if simdi_ms - hacim_gun * GUN_MS <= t < simdi_ms)
    return sorted(puan, key=lambda c: puan[c], reverse=True)[:n], puan


class Trend:
    def __init__(self, m):
        self.m = m
        self._evren_gorev: asyncio.Task | None = None
        self.oku: dict[str, list[int]] = {}      # 8 Ara: son hesabın dönem okumaları (coin -> gunler sırasıyla ±1)
        self.sig: dict[str, float] = {}          # 9 Ara: son hesabın 30 g günlük oynaklıkları (trend_risk_k)
        # 11 Ara (kullanıcı: "şimdi okunsaydı kaç long kaç short oy çıkardı"): son okumanın saatlik kapanışları (coin -> sıralı
        # (t, c)). Kıyas noktaları (şimdi − g gün, g ≥ 6) son okumadan eski olduğundan anlık oy = bu kapanışlar + anlık fiyat.
        self.kapanis: dict[str, list[tuple[int, float]]] = {}
        self._kapanis_gorev: asyncio.Task | None = None
        self._kapanis_dene: dict[str, float] = {}
        self._eksik_uyari = ""                  # 12 Ara: eksik okuma uyarısı dönem başına bir kez

    def evren_tur(self):
        """7 Ara (kullanıcı: "canlıya al"): kaldirac.trend_evren > 0 ise coin listesi trend_evren_yenile_gun'de bir, HL'de son
        trend_evren_gun günün hacmine göre en büyük N coin olur. Ölçüm (DURUM 7 Ara 19:00, 10 Haz–7 Ara, ×3): hacim 1–20. sıra +%312
        (DD −31) · 21–40 +%132 · 41–60 +%31 · elle liste +%306 (DD −39). Ağır okuma (coin başı 1 candleSnapshot) ayrı görevde, yavaş."""
        k = self.m.ayar["kaldirac"]
        if int(k.get("trend_evren") or 0) <= 0:
            return
        if self._evren_gorev and not self._evren_gorev.done():
            return
        son = float(self.m.db.meta("trend_evren_ts") or 0)
        if time.time() - son < float(k.get("trend_evren_yenile_gun") or 30) * 86400:
            return
        self._evren_gorev = asyncio.create_task(self._evren_hesapla())

    async def _evren_hesapla(self, bekle_sn: float = 8.0):
        k = self.m.ayar["kaldirac"]
        n = int(k.get("trend_evren") or 0)
        hacim_gun = int(k.get("trend_evren_gun") or 30)
        gecmis = max(int(g) for g in k["trend_gunler"]) + 2
        meta = dict(self.m.hl_meta)
        if len(meta) < n * 2:
            log.info("trend evreni: HL meta henüz yok (%d coin), sonraki tura", len(meta))
            return
        # 24 sa hacmin ilk 3N'i + şimdiki liste: 30 g sıralamada ilk N'e bunların dışından girmek pratikte olanaksız, okuma 200 -> ~65
        aday = sorted((c for c in meta if not c.startswith("#")), key=lambda c: -float(meta[c].get("hacim") or 0))[:3 * n]
        aday = list(dict.fromkeys(aday + [c for c in k["trend_coinler"] if c in meta]))
        now_ms = int(time.time() * 1000)
        gunluk = {}
        try:
            for c in aday:
                gunluk[c] = await self.m.hl.mumlar(c, "1d", now_ms - (max(hacim_gun, gecmis) + 3) * GUN_MS, now_ms)
                await asyncio.sleep(bekle_sn)          # HL ağırlık bütçesini yoklamalarla paylaşmak için yavaş
        except Exception as ex:  # noqa: BLE001
            log.warning("trend evreni okunamadı (%d/%d coin): %r — sonraki tura", len(gunluk), len(aday), ex)
            return
        liste, puan = hacim_sirala(gunluk, now_ms, n, hacim_gun, gecmis)
        if len(liste) < n:
            log.warning("trend evreni: yalnız %d coin uygun (%d istendi), liste değiştirilmedi", len(liste), n)
            return
        eski = list(k["trend_coinler"])
        self.m.db.meta_yaz("trend_evren_ts", time.time())
        self.m.db.meta_yaz("trend_evren", json.dumps({"ts": time.time(), "liste": liste,
                                                      "puan": {c: round(puan[c]) for c in liste}}))
        if set(liste) == set(eski):
            log.info("trend evreni: liste aynı kaldı (%s)", ",".join(liste))
            return
        cik = [c for c in eski if c not in liste]
        gir = [c for c in liste if c not in eski]
        self.m.ayar.ayarla({"kaldirac.trend_coinler": liste}, kim="trend evreni (aylık hacim)")
        h = self._hedef()
        h["gun"] = ""                                  # yeni liste için yön hemen hesaplansın; çıkanlar esitle'de kapanır
        self.m.db.meta_yaz("trend_hedef", json.dumps(h))
        self.m.db.olay("sistem", f"Trend coin listesi yenilendi (30 gün hacim): çıkan {', '.join(cik) or '-'} · giren {', '.join(gir) or '-'}",
                       taraf="kaldirac", onem=2)
        log.warning("trend evreni değişti: çıkan %s · giren %s", cik, gir)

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
        min_oy = int(k.get("trend_min_oy") or 0)
        eski = self._hedef().get("yon") or {}
        yon, self.oku, self.sig = {}, {}, {}
        for coin in k["trend_coinler"]:
            mid = await self.m.hl.mid(coin)
            try:
                ham = await self.m.hl.mumlar(coin, "1h", now_ms - (max(max(gunler), 31) + 2) * 24 * SAAT_MS, now_ms, ek=ONCELIK_EK)
            except Exception as ex:  # noqa: BLE001 — 10 Ara (Neon, canlıda 9 Ara 2 kez): tek coinin mum hatası bütün turu düşürüyordu
                log.warning("trend: %s mumları okunamadı (%s), eski yön korunur", coin, str(ex)[:120])
                ham = []
            if ham:
                self._kapanis_sakla(coin, ham)
            s_ = oynaklik(ham, mid, now_ms) if mid else None
            if s_:
                self.sig[coin] = round(s_, 5)
            y = yon_hesapla(ham, mid, gunler, now_ms, min_oy) if mid else None
            ok = yon_oku(ham, mid, gunler, now_ms) if mid else None
            if ok is not None:
                self.oku[coin] = ok
            if y or coin in eski:
                yon[coin] = y or eski[coin]
        return yon

    def _kapanis_sakla(self, coin: str, ham: list[dict]):
        try:
            self.kapanis[coin] = sorted((int(x["t"]), float(x["c"])) for x in ham)
        except (KeyError, TypeError, ValueError):
            pass

    def anlik(self) -> dict:
        """11 Ara: coin -> {"oku": [±1 …], "yon": long|short|belirsiz|None} — şimdi okunsaydı. Ağ çağrısı yok: bellekteki kapanışlar
        + önbellekteki orta fiyatlar (MID_BAYAT_SN'den eskiyse boş döner). Yön kuralı yon_hesapla ile aynı (min_oy dahil)."""
        from ..hl.api import MID_BAYAT_SN
        k = self.m.ayar["kaldirac"]
        hl = self.m.hl
        if not self.kapanis or time.time() - float(getattr(hl, "mids_ts", 0) or 0) > MID_BAYAT_SN:
            return {}
        gunler = [int(g) for g in k["trend_gunler"]]
        min_oy = int(k.get("trend_min_oy") or 0)
        now_ms = int(time.time() * 1000)
        out = {}
        for coin in k["trend_coinler"]:
            mid, kap = (hl.mids or {}).get(coin), self.kapanis.get(coin)
            if not mid or not kap:
                continue
            ok = oku_kapanis(kap, float(mid), gunler, now_ms)
            if ok is None:
                continue
            oy = sum(ok)
            y = BELIRSIZ if min_oy and abs(oy) < min_oy else "long" if oy > 0 else "short" if oy < 0 else None
            out[coin] = {"oku": ok, "yon": y}
        return out

    def kapanis_tur(self):
        """Yeniden başlatmadan sonra (ya da listeye yeni coin girince) eksik kapanışları ayrı görevde, yavaş doldurur."""
        if self._kapanis_gorev and not self._kapanis_gorev.done():
            return
        eksik = [c for c in self.m.ayar["kaldirac"]["trend_coinler"]
                 if c not in self.kapanis and time.time() - self._kapanis_dene.get(c, 0) > 600]
        if eksik:
            self._kapanis_gorev = asyncio.create_task(self._kapanis_doldur(eksik))

    async def _kapanis_doldur(self, coinler: list[str], bekle_sn: float = 3.0):
        k = self.m.ayar["kaldirac"]
        gun = max(max(int(g) for g in k["trend_gunler"]), 31) + 2
        for c in coinler:
            self._kapanis_dene[c] = time.time()
            now_ms = int(time.time() * 1000)
            try:
                ham = await self.m.hl.mumlar(c, "1h", now_ms - gun * GUN_MS, now_ms, ek=ONCELIK_EK)
            except Exception as ex:  # noqa: BLE001 — yalnız gösterim; 10 dk sonra yeniden denenir
                log.info("trend anlık okuma: %s mumları okunamadı (%s)", c, str(ex)[:120])
                ham = []
            if ham:
                self._kapanis_sakla(c, ham)
            await asyncio.sleep(bekle_sn)        # HL ağırlık bütçesini yoklamalarla paylaşmak için yavaş

    async def tur(self):
        """5 dk'da bir: yeni günse hedefi hesaplar, her turda açık pozisyonları hedefe eşitler (yeniden başlatmaya dayanıklı)."""
        k = self.m.ayar["kaldirac"]
        if not k.get("trend_ana") or self.m.ayar.get("genel.durdur_kaldirac"):
            return
        self.evren_tur()
        self.kapanis_tur()
        h = self._hedef()
        gun = time.strftime("%Y-%m-%d", time.gmtime())
        # 7 Ara: yön trend_aralik_saat'te bir hesaplanır (24 = günde bir, UTC 00:00). 180 g ölçümü: 12 sa'te bir +%306 ↔ günlük +%239
        # (20 coin), 4 coin +%92 ↔ +%31; DD benzer (DURUM 7 Ara).
        ar = int(k.get("trend_aralik_saat") or 24)
        if 0 < ar < 24:
            gun += f"-{time.gmtime().tm_hour // ar}"
        gunler_ = [int(g) for g in k["trend_gunler"]]
        if h.get("gun") == gun and "oku" not in h and h.get("yon"):
            # 8 Ara: okumalar eklenmeden önce yazılmış hedef -> yalnız okumalar doldurulur, yön bu dönem değişmez
            await self.hesapla()
            h.update(oku=self.oku, gunler=gunler_, sig=self.sig)
            self.m.db.meta_yaz("trend_hedef", json.dumps(h))
        if h.get("gun") == gun and "sig" not in h and h.get("yon") and float(k.get("trend_risk_k") or 0) > 0:
            await self.hesapla()                       # 9 Ara: oynaklıksız eski hedef -> yalnız σ doldurulur, yön değişmez
            h["sig"] = self.sig
            self.m.db.meta_yaz("trend_hedef", json.dumps(h))
        if h.get("gun") != gun:
            yon = await self.hesapla()
            if not yon:
                return
            # 12 Ara (kod denetimi): HL okuma anında düşükse hesapla() eski yönleri döndürüyor ve yeni dönem YİNE de yazılıyordu ->
            # dönem 12 sa boyunca yeniden okunmuyor, σ boş kaydedildiği için risk_plan {} dönüp o dönemde açılan her bacak eşit
            # boyla açılıyordu. Artık coinlerin en az %80'i taze okunmadıkça dönem yazılmaz (5 dk sonra yeniden denenir);
            # okunamayan coinin σ ve okuması eski hedeften korunur.
            top = len(k["trend_coinler"])
            if top and len(self.oku) < max(1, int(top * 0.8)):
                if self._eksik_uyari != gun:
                    self._eksik_uyari = gun
                    log.warning("trend: %s okuması eksik (%d/%d coin taze), dönem yazılmadı; 5 dk sonra yeniden", gun, len(self.oku), top)
                    self.m.db.olay("uyari", f"Trend okuması eksik ({len(self.oku)}/{top} coin okunabildi): eski yönler sürüyor, "
                                   "birkaç dakikada bir yeniden deneniyor", taraf="kaldirac", onem=2)
                await self.esitle(h.get("yon") or {}, h.get("sig") or {})
                return
            degisen = {c: y for c, y in yon.items() if (h.get("yon") or {}).get(c) != y}
            sig_ = {**{c: v for c, v in (h.get("sig") or {}).items() if c in yon}, **self.sig}
            oku_ = {**{c: v for c, v in (h.get("oku") or {}).items() if c in yon}, **self.oku}
            h = {"gun": gun, "yon": yon, "oku": oku_, "gunler": gunler_, "sig": sig_, "ts": time.time()}
            self.m.db.meta_yaz("trend_hedef", json.dumps(h))
            log.info("trend hedefi %s: %s", gun, yon)
            if degisen:
                self.m.db.olay("sistem", "Trend yönü: " + " · ".join(f"{c} {y}" for c, y in degisen.items()), taraf="kaldirac", onem=2)
        elif await self._sok(h, k):
            yon = await self.hesapla()
            if yon:
                degisen = {c: y for c, y in yon.items() if (h.get("yon") or {}).get(c) != y}
                h.update(yon=yon, oku=self.oku, gunler=gunler_, sig=self.sig, ts=time.time())
                self.m.db.meta_yaz("trend_hedef", json.dumps(h))
                log.warning("trend şok okuması (%s): %s", h["sok"]["metin"], yon)
                self.m.db.olay("sistem", f"Trend erken okuma — {h['sok']['metin']}: "
                               + (" · ".join(f"{c} {y}" for c, y in degisen.items()) if degisen else "yön değişen coin yok"),
                               taraf="kaldirac", onem=2)
        await self.esitle(h.get("yon") or {}, h.get("sig") or {})

    async def _sok(self, h: dict, k: dict) -> bool:
        """9 Ara (kullanıcı: "bitcoin birden yükselirse trend dönüşü okunana kadar işlemler patlamasın"): BTC son trend_sok_saat
        saatte en az trend_sok_pct oynadıysa ve bu dönemde henüz şok okuması yapılmadıysa True; h'ye 'sok' kaydı yazılır.
        Saatlik mumun kapanışı (açılışı ≤ şimdi − S saat − 1 sa olan son mum) ile anlık fiyat kıyaslanır."""
        pct = float(k.get("trend_sok_pct") or 0)
        if pct <= 0 or h.get("sok") or not h.get("yon"):
            return False
        s = max(1, int(k.get("trend_sok_saat") or 2))
        mid = await self.m.hl.mid("BTC")
        if not mid:
            return False
        now_ms = int(time.time() * 1000)
        try:
            ham = await self.m.hl.mumlar("BTC", "1h", now_ms - (s + 3) * SAAT_MS, now_ms, ek=ONCELIK_EK)
        except Exception as ex:  # noqa: BLE001 — 10 Ara: şok denetimi okuyamazsa tur düşmez, şok yok sayılır
            log.warning("trend şok: BTC mumları okunamadı (%s)", str(ex)[:120])
            return False
        try:
            eski = [float(x["c"]) for x in sorted(ham or [], key=lambda x: int(x["t"])) if int(x["t"]) + SAAT_MS <= now_ms - s * SAAT_MS]
        except (KeyError, TypeError, ValueError):
            return False
        if not eski or eski[-1] <= 0:
            return False
        deg = float(mid) / eski[-1] - 1
        if abs(deg) < pct:
            return False
        h["sok"] = {"ts": time.time(), "btc_deg": round(deg, 4),
                    "metin": f"BTC {s} saatte {'+' if deg > 0 else '−'}%{abs(deg) * 100:.1f}"}
        return True

    def _acik(self) -> dict:
        return {p["varlik"]: p for p in self.m.kal_masa.acik() if json.loads(p["durum_json"] or "{}").get("trend")}

    def boy_n(self, yon: dict) -> float:
        """7 Ara: coin başı pay = kasa × trend_kat / boy_n. Belirsiz coinlerin payı trend_dagit > 0 ise yönü net coinlere dağıtılır
        (coin başı en çok × trend_dagit), 0 ise nakitte kalır. Ölçüm (DURUM 7 Ara 17:40): min_oy 3 + dağıt 1,5, 180 g dört zamanlamada
        canlıdan üstün (+351..+385% ↔ +234..+302%), DD 3–5 puan derin."""
        k = self.m.ayar["kaldirac"]
        net = sum(1 for y in yon.values() if y in ("long", "short"))
        top = len(yon) or net
        d = float(k.get("trend_dagit") or 0)
        return max(net, top / d) if d > 0 else top

    def risk_plan(self, yon: dict, sig: dict) -> dict:
        """9 Ara: trend_risk_k > 0 ise coin -> (oran, kaldıraç) — oran kasa.tutar'a giden teminat payı (= trend_kat × pay / kaldıraç).
        Boş = eşit boy (eski kural)."""
        k = self.m.ayar["kaldirac"]
        K = float(k.get("trend_risk_k") or 0)
        if K <= 0 or not sig:
            return {}
        pay = risk_paylari(sig, yon, self.boy_n(yon))
        out = {}
        for c, w in pay.items():
            meta = self.m.hl_meta.get(c) or {}
            lev = risk_kaldirac(float(sig[c]), K, float(meta.get("maks_kaldirac") or 20), float(k["maks_kaldirac"]),
                                float(k.get("maks_alti") or 0))
            out[c] = (float(k.get("trend_kat") or 1.0) * w / lev, lev)
        return out

    async def esitle(self, yon: dict, sig: dict | None = None):
        masa = self.m.kal_masa
        if self.m.ayar.get("kaldirac.trend_kopya_kapat"):
            # 6 Ara (kullanıcı: "trend moduna çevirelim"): eski kopya pozisyonları teminatı ve coin'i (HL coin başına tek net
            # pozisyon) tutuyor, trend bacaklarını engelliyordu -> trend açıkken trader pozisyonları kapatılır.
            for p in masa.acik():
                if p["trader_id"] and not json.loads(p["durum_json"] or "{}").get("trend"):
                    await masa._kapat(p, 1.0, "trend_gecis")
        for coin, p in self._acik().items():
            if yon.get(coin) != p["yon"]:
                await masa._kapat(p, 1.0, "trend_belirsiz" if yon.get(coin) == BELIRSIZ else "trend_liste" if coin not in yon
                                  else "trend_don")
                masa.cikis_ts.pop((0, coin), None)   # yön çevirme: 5 dk tekrar giriş beklemesi burada anlamsız
        n = self.boy_n(yon)
        plan = self.risk_plan(yon, sig or {})
        if self.m.ayar.get("kaldirac.trend_risk_tasi"):
            # 9 Ara: tek seferlik — eski eşit boyla açılmış bacak (kaldıracı plandan farklı) kapatılır, aşağıda yeni kuralla açılır
            tasinan = []
            for coin, p in self._acik().items():
                if coin in plan and int(float(p["kaldirac"] or 0)) != int(plan[coin][1]) and yon.get(coin) == p["yon"]:
                    await masa._kapat(p, 1.0, "trend_risk")
                    masa.cikis_ts.pop((0, coin), None)
                    tasinan.append(f"{coin} {int(float(p['kaldirac'] or 0))}x->{int(plan[coin][1])}x")
            self.m.ayar.ayarla({"kaldirac.trend_risk_tasi": False}, kim="trend risk taşıma (tek sefer)")
            log.warning("trend risk taşıma: %s", tasinan or "taşınacak bacak yok")
            self.m.db.olay("sistem", "Trend risk eşitlemeye taşındı (kapat + aynı yönde yeniden aç): " + (" · ".join(tasinan) or "bacak yok"),
                           taraf="kaldirac", onem=2)
        kalan = self._acik()
        for coin, y in yon.items():
            if coin not in kalan and y in ("long", "short"):
                if coin in plan:
                    await masa.trend_ac(coin, y, n, oran=plan[coin][0], lev=plan[coin][1])
                else:
                    await masa.trend_ac(coin, y, n)
