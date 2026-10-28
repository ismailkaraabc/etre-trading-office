"""KALDIRAÇ GEÇMİŞ DOLDURMA — lab'daki Hyperliquid trader'larının son ~14 günlük dolumlarından kapanmış
gidiş-dönüşleri çıkarır ve canlı gölgeyle AYNI kurallarla (kurallar.kaldirac_adim, 5x tavan, ücret+makas, funding)
15 dk mumlar üzerinde yeniden oynatır. Sonuç lab_sonuc'a kaynak='gecmis' ile yazılır.

Neden: kaldıraç trader'ları pozisyonu günlerce tutar; 5 dk yoklama günde ~15 değişim görür, canlı gölge yıllar
sürerdi. Geçmiş sonuçlar YALNIZ PUANA girer (gölge, kazanma, tutarlı); ana oda testi (son 5 gölge) yalnız canlı
gölgeyle geçilir (kadro.test -> sonuclar(canli=True) 'gecmis'i dışlar).

Yaklaşımlar (iyimserlik/kötümserlik kayıtta):
  * Giriş: trader'ın dolumu + gecikme_sn (lab yoklaması gibi) anındaki 15 dk mum içi fiyat (açılış->kapanış ara
    değer). Trader'ın azaltma/kapama dolumları da aynı gecikmeyle aynalanır.
  * Fiyat yolu: her tam mumda önce ters uç (long: düşük), sonra lehte uç, sonra kapanış -> stop önce tetiklenir;
    her hareket ~0,02 r'lik adımlarla yürünür (çıkış eşiğin yakınında, mum ucunda değil — canlı 30 sn yoklama gibi).
    Trader olayı içeren mumun uçları atlanır (sıra bilinmez), yalnız kapanışı işlenir.
  * Kaldıraç: dolumda yok -> açık pozisyonun kaldıracı, yoksa trader'ın ortalaması, yoksa tavan; tavan ve
    varlık sınırı canlıdaki gibi uygulanır. Funding: şimdiki saatlik oran × tutulan tam saat (yaklaşık).
  * Yalnız ana borsa (hl_meta'daki) coinler: canlı lab HIP-3 (xyz:...) pozisyonlarını görmez.
  * Canlı lab / v1 gölgesinin zaten ölçtüğü işlemler atlanır; aynı işlem iki kez yazılmaz (sabit negatif id).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import time

from .. import kurallar as KR
from ..kurallar import Durum

log = logging.getLogger("kaldirac.gecmis")
KAYNAK = "gecmis"
MUM_MS = 15 * 60 * 1000
ADIM_R = 0.02                  # oynatmada fiyat adımı (r cinsinden)
SAYFA = 2000                   # userFillsByTime yanıt başına en çok dolum
DURUM_META = "kal_gecmis"      # trader_id -> {ts, n, tur}: trader.param'da değil (kadro.tur param'ı ezer)


class Dolu(RuntimeError):
    """HL ağırlık bütçesi canlı yoklamayla dolu: tur burada biter, trader sonraki turda yeniden denenir."""


def _f(x, v=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return v


def turlar(dolumlar: list[dict]) -> list[dict]:
    """Dolumlar -> gidiş-dönüşler. Pozisyon startPosition ± sz ile izlenir (dir metni değil).
    Tur: {coin, yon, t0, px0, tid0, olaylar: [(ts_ms, px, oran, tur)], bitis: ts_ms | None}.
    Pencerenin ilk dolumu açık pozisyonun ortasındaysa (giriş bilinmiyor) o coin düzleşene kadar atlanır.
    Artırmalar yok sayılır (canlı lab gibi); azaltma oranı = 1 − |sonra|/|önce|; yön değişimi = kapat + yeni aç."""
    out, acik = [], {}
    for f in sorted(dolumlar or [], key=lambda f: (int(f.get("time") or 0), str(f.get("tid") or ""))):
        coin = f.get("coin")
        sz, px = _f(f.get("sz")), _f(f.get("px"))
        if not coin or sz <= 0 or px <= 0:
            continue
        once = _f(f.get("startPosition"))
        sonra = once + sz * (1 if f.get("side") == "B" else -1)
        eps = 1e-9 * max(abs(once), abs(sonra), sz)
        ts = int(f.get("time") or 0)
        tr = acik.get(coin)
        if abs(once) <= eps:
            if abs(sonra) > eps:
                acik[coin] = {"coin": coin, "yon": "long" if sonra > 0 else "short", "t0": ts, "px0": px,
                              "tid0": str(f.get("tid") or ts), "olaylar": [], "bitis": None}
            continue
        if tr is None:
            continue                                   # pencere öncesinden açık: giriş bilinmiyor
        if abs(sonra) <= eps or (once > 0) != (sonra > 0):
            tr["olaylar"].append((ts, px, 1.0, "trader_kapatti"))
            tr["bitis"] = ts
            out.append(acik.pop(coin))
            if abs(sonra) > eps:                       # yön değişti: aynı dolumda yeni tur
                acik[coin] = {"coin": coin, "yon": "long" if sonra > 0 else "short", "t0": ts, "px0": px,
                              "tid0": str(f.get("tid") or ts) + "f", "olaylar": [], "bitis": None}
        elif abs(sonra) < abs(once):
            tr["olaylar"].append((ts, px, 1 - abs(sonra) / abs(once), "trader_azaltti"))
    out.extend(acik.values())
    return sorted(out, key=lambda t: t["t0"])


def fiyat_at(mumlar: list[tuple], ts_ms: float) -> float | None:
    """mumlar: [(t_ms, o, h, l, c)] artan. Mum içi fiyat = açılış->kapanış doğrusal ara değer; boşlukta ≤1 sa
    önceki kapanış."""
    onceki = None
    for t, o, h, l, c in mumlar:
        if t <= ts_ms < t + MUM_MS:
            return o + (c - o) * (ts_ms - t) / MUM_MS
        if t + MUM_MS <= ts_ms:
            onceki = (t + MUM_MS, c)
        else:
            break
    if onceki and ts_ms - onceki[0] <= 3600 * 1000:
        return onceki[1]
    return None


def oynat(tr: dict, mumlar: list[tuple], K: KR.KaldiracKural, lev: float, mm: float, maliyet: float,
          fnd_saatlik: float, gecikme_ms: float, son_ms: float) -> dict | None:
    """Bir turu kural motorunda oynatır. Kapanmazsa (hâlâ açık) None. sonuc = r − maliyet − funding."""
    yon = 1 if tr["yon"] == "long" else -1
    t_gir = tr["t0"] + gecikme_ms
    if t_gir >= son_ms:
        return None
    giris = fiyat_at(mumlar, t_gir)
    if not giris:
        return None
    D = Durum(zirve=0.0)
    lik = -(1 - mm * lev)
    cikis = None
    son_px = giris

    def r_at(px):
        return (px / giris - 1) * yon * lev

    def nokta(px, ts):
        nonlocal cikis
        r = r_at(px)
        KR.kaldirac_adim(D, r * D.kalan, (ts - t_gir) / 3.6e6, K, likide=r <= lik)
        if D.bitti:
            cikis = ts

    def yuru(hedef, ts):
        """Son fiyattan hedefe ~0,02 r'lik adımlarla: canlı lab 30 sn'de bir baktığı için çıkış eşiğin yakınında
        olur; mumun ucuna tek adımda atlamak kârı şişirir, stop'u derinleştirirdi."""
        nonlocal son_px
        n = max(1, math.ceil(abs(hedef / son_px - 1) * lev / ADIM_R))
        for k in range(1, n + 1):
            nokta(son_px + (hedef - son_px) * k / n, ts)
            if D.bitti:
                break
        son_px = hedef

    def ayna(px, o, neden, ts):
        nonlocal cikis, son_px
        son_px = px
        if not K.ayna:
            return
        D.gelen += r_at(px) * o * D.kalan
        D.kalan *= (1 - o)
        if D.kalan <= 1e-6 or o >= 0.999:
            D.kalan, D.bitti, D.neden, D.sonuc = 0.0, True, neden, D.gelen
            cikis = ts

    olaylar = []
    for ts, px, o, neden in tr["olaylar"]:
        t = ts + gecikme_ms
        olaylar.append((t, fiyat_at(mumlar, t) or px, o, neden))
    i = 0
    for t, o, h, l, c in mumlar:
        T = t + MUM_MS
        if T <= t_gir:
            continue
        if T > son_ms:
            break
        ic = False
        while i < len(olaylar) and olaylar[i][0] < T and not D.bitti:
            ts, px, oo, neden = olaylar[i]
            i += 1
            ic = True
            ayna(px, oo, neden, ts)
        if D.bitti:
            break
        if not ic and t >= t_gir:                    # tam mum: önce ters uç (stop önce), sonra lehte uç
            for px in ((l, h) if yon == 1 else (h, l)):
                yuru(px, T)
                if D.bitti:
                    break
        if not D.bitti:
            yuru(c, T)
        if D.bitti:
            break
    while not D.bitti and i < len(olaylar) and olaylar[i][0] <= son_ms:
        ts, px, oo, neden = olaylar[i]
        i += 1
        ayna(px, oo, neden, ts)
    if not D.bitti or cikis is None:
        return None
    saat = int(max(0.0, cikis - t_gir) // 3.6e6)
    fnd = fnd_saatlik * lev * yon * saat
    return {"sonuc": (D.sonuc or 0.0) - maliyet - fnd, "acilis_ts": t_gir / 1000, "cikis_ts": cikis / 1000,
            "neden": D.neden, "kaldirac": lev, "fnd": fnd}


def poz_id(tid: int, coin: str, tid0: str) -> int:
    """Sabit negatif id (v1 aktarımı -1e6/-2e6 bandında; bu bant −1e12 altı): tekrar çalışınca INSERT OR IGNORE."""
    h = int(hashlib.sha1(f"{tid}|{coin}|{tid0}".encode()).hexdigest()[:13], 16)
    return -(10 ** 12 + h)


class GecmisDoldurma:
    def __init__(self, m):
        self.m = m
        self.say = {"trader": 0, "tur": 0, "yazilan": 0, "atlanan_canli": 0, "acik": 0, "mum_yok": 0, "hata": 0}
        self._mum_cek: dict[str, float] = {}

    def L(self, k: str):
        return self.m.ayar.get(f"lab_kaldirac.{k}")

    def _kullanilan(self) -> int:
        hl = self.m.hl
        g = getattr(hl, "_gonderilen", None)
        if g is None:
            return 0
        now = time.monotonic()
        return sum(w for ts, w in list(g) if ts > now - 60)

    async def _bekle(self, w: int = 0) -> bool:
        """Her istekten önce: dakikalık kullanım + bu istek tavanın (bütçe × gecmis_agirlik_oran) altına inene dek
        bekle (en çok 90 sn). Canlı yoklama (~450–550/dk) hiç aç kalmasın diye doldurma yalnız artan payı kullanır."""
        tavan = getattr(self.m.hl, "butce", 900) * float(self.L("gecmis_agirlik_oran"))
        for _ in range(18):
            if self._kullanilan() + w <= tavan:
                return True
            await asyncio.sleep(5)
        return False

    async def _harca(self, w: int):
        """Sınırlayıcı istek öncesi 'beklenen' ağırlığı alır; gerçek yanıt büyükse farkı da bütçeden düş."""
        sira = getattr(self.m.hl, "_sira", None)
        if w > 0 and sira:
            await sira(w)

    async def dolumlar(self, adres: str, bas_ms: int) -> list[dict]:
        out, bas = [], bas_ms
        for _ in range(int(self.L("gecmis_sayfa") or 5)):
            beklenen = 400
            if not await self._bekle(40):
                raise Dolu("HL ağırlık bütçesi dolu")
            sayfa = await self.m.hl.info({"type": "userFillsByTime", "user": adres, "startTime": int(bas)}, beklenen) or []
            await self._harca(len(sayfa) // 20 - beklenen // 20)
            out.extend(sayfa)
            if len(sayfa) < SAYFA:
                break
            bas = max(int(f.get("time") or 0) for f in sayfa) + 1
        return out

    async def mumlar(self, coin: str, bas_ms: int, son_ms: int) -> list[tuple]:
        A = self.m.arsiv
        son_kayit = A.val("SELECT MAX(ts) FROM hl_mum WHERE coin=?", (coin,)) or 0
        ilk_kayit = A.val("SELECT MIN(ts) FROM hl_mum WHERE coin=?", (coin,)) or 0
        eksik = (son_kayit + 2 * MUM_MS < son_ms) or not ilk_kayit or ilk_kayit > bas_ms + MUM_MS
        if eksik and time.time() - self._mum_cek.get(coin, 0) > 600:
            cek_bas = bas_ms if (not ilk_kayit or ilk_kayit > bas_ms + MUM_MS) else son_kayit
            n = int((son_ms - cek_bas) / MUM_MS) + 1
            if not await self._bekle(20 + n // 60):
                raise Dolu("HL ağırlık bütçesi dolu")
            self._mum_cek[coin] = time.time()
            try:
                ham = await self.m.hl.info({"type": "candleSnapshot", "req": {
                    "coin": coin, "interval": "15m", "startTime": int(cek_bas), "endTime": int(son_ms)}}, n) or []
            except Exception:  # noqa: BLE001
                ham = []
            rows = []
            for b in ham:
                try:
                    if int(b["T"]) + 1 > son_ms:          # bitmemiş mum saklanmaz
                        continue
                    rows.append((coin, int(b["t"]), float(b["o"]), float(b["h"]), float(b["l"]), float(b["c"]),
                                 float(b.get("v") or 0)))
                except (KeyError, TypeError, ValueError):
                    continue
            if rows:
                A.xmany("INSERT OR REPLACE INTO hl_mum VALUES (?,?,?,?,?,?,?)", rows)
        return [(r["ts"], r["o"], r["h"], r["l"], r["c"]) for r in
                A.q("SELECT ts, o, h, l, c FROM hl_mum WHERE coin=? AND ts>=? AND ts<? ORDER BY ts",
                    (coin, bas_ms - MUM_MS, son_ms))]

    def _canli_var(self, tid: int, coin: str, t0_s: float, bitis_s: float | None) -> bool:
        """Canlı lab (ya da v1 gölgesi) bu işlemi zaten ölçtü mü? Lab pozisyonu: aynı coin, ömür kesişiyor.
        v1 satırlarında coin yok: açılış ±15 dk."""
        son = bitis_s or time.time()
        if self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='lab' AND trader_id=? AND"
                         " varlik=? AND acilis_ts<=? AND COALESCE(kapanis_ts, ?)>=?",
                         (tid, coin, son + 900, time.time(), t0_s - 60), 0):
            return True
        return bool(self.m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE taraf='kaldirac' AND kol='ana' AND trader_id=?"
                                  " AND kaynak LIKE 'v1%' AND acilis_ts BETWEEN ? AND ?",
                                  (tid, t0_s - 900, t0_s + 900), 0))

    async def doldur(self, t: dict) -> dict:
        now = time.time()
        son_ms = int(now * 1000)
        bas_ms = int((now - float(self.L("gecmis_gun")) * 86400) * 1000)
        adres = t["kimlik"]
        dl = await self.dolumlar(adres, bas_ms)
        try:
            self.m.arsiv_hl_dolum(adres.lower(), dl)
        except Exception:  # noqa: BLE001
            pass
        meta = self.m.hl_meta
        trs = [x for x in turlar(dl) if x["coin"] in meta]
        K = KR.kaldirac_kural(self.m.ayar)
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        acik_poz = (getattr(getattr(self.m, "kal_izle", None), "durum", {}) or {}).get(adres.lower(), {}) or {}
        tavan = float(self.m.ayar.get("kaldirac.maks_kaldirac"))
        gecikme = float(self.L("gecmis_gecikme_sn")) * 1000
        mum_onbellek: dict[str, list] = {}
        rows, ozet = [], {"tur": len(trs), "yazilan": 0, "acik": 0, "canli": 0, "mum_yok": 0}
        for tr in trs:
            coin = tr["coin"]
            t0_s = tr["t0"] / 1000
            if self._canli_var(t["id"], coin, t0_s, tr["bitis"] / 1000 if tr["bitis"] else None):
                ozet["canli"] += 1
                continue
            if coin not in mum_onbellek:
                mum_onbellek[coin] = await self.mumlar(coin, bas_ms, son_ms)
            mm_list = mum_onbellek[coin]
            if not mm_list:
                ozet["mum_yok"] += 1
                continue
            vm = meta.get(coin) or {}
            ham_lev = (acik_poz.get(coin) or {}).get("kaldirac") or prm.get("ort_kaldirac") or tavan
            lev = max(1.0, min(float(ham_lev), tavan, float(vm.get("maks_kaldirac") or 20)))
            mm = 1.0 / (2.0 * float(vm.get("maks_kaldirac") or 20))
            r = oynat(tr, mm_list, K, lev, mm, self.m.kal_lab._maliyet(lev, coin), float(vm.get("funding") or 0),
                      gecikme, son_ms)
            if not r:
                ozet["acik"] += 1
                continue
            rows.append((poz_id(t["id"], coin, tr["tid0"]), "kaldirac", t["id"], "ana", r["sonuc"], r["acilis_ts"],
                         r["cikis_ts"], r["neden"], None, 0, KAYNAK))
        if rows:
            self.m.db.xmany("INSERT OR IGNORE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,"
                            "neden,bant,bosluk,kaynak) VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
        ozet["yazilan"] = len(rows)
        return ozet

    def sira(self) -> list[dict]:
        now = time.time()
        kayit = self.m.db.meta(DURUM_META, {}) or {}
        yenile = float(self.L("gecmis_yenile_saat")) * 3600
        izl = self.m.kayit.liste("kaldirac", ("oda", "deneme", "aday", "izleniyor"))
        s = [t for t in izl if now - (kayit.get(str(t["id"])) or {}).get("ts", 0) > yenile]
        s.sort(key=lambda t: ({"oda": 0, "deneme": 0, "aday": 1}.get(t["durum"], 2),
                              str(t["id"]) in kayit, -(t.get("eklenme_ts") or 0)))
        return s

    async def tur(self):
        if not self.L("gecmis_aktif"):
            return
        for t in self.sira()[: int(self.L("gecmis_tur_n"))]:
            if not await self._bekle(100):           # canlı yoklamaya yer bırak; dolu kalırsa sonraki tura
                return
            kayit = self.m.db.meta(DURUM_META, {}) or {}
            try:
                oz = await self.doldur(t)
            except asyncio.CancelledError:
                raise
            except Dolu:
                return                                # bütçe dolu: trader işaretlenmez, sonraki turda yeniden
            except Exception as e:  # noqa: BLE001
                self.say["hata"] += 1
                log.warning("geçmiş doldurma %s: %s", t["kimlik"][:10], e)
                yenile = float(self.L("gecmis_yenile_saat")) * 3600
                kayit[str(t["id"])] = {"ts": time.time() - yenile + 3600, "hata": str(e)[:120]}  # 1 sa sonra yeniden
                self.m.db.meta_yaz(DURUM_META, kayit)
                continue
            kayit[str(t["id"])] = {"ts": time.time(), "n": oz["yazilan"], "tur": oz["tur"]}
            self.m.db.meta_yaz(DURUM_META, kayit)
            self.say["trader"] += 1
            self.say["tur"] += oz["tur"]
            self.say["yazilan"] += oz["yazilan"]
            self.say["atlanan_canli"] += oz["canli"]
            self.say["acik"] += oz["acik"]
            self.say["mum_yok"] += oz["mum_yok"]
            await asyncio.sleep(2)

    def durum_ozet(self) -> dict:
        kayit = self.m.db.meta(DURUM_META, {}) or {}
        return {"islenen": len(kayit), **self.say}
