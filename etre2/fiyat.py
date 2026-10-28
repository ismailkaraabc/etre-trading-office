"""Fiyat servisi: SOL/USD, token fiyatları, token bilgisi, kendi 1 dk mumlarımız.

Kaynaklar ve öncelik:
  * Ana defter (para): Jupiter Price v3 (öncelikli) -> DexScreener yedek.
  * Lab (500 trader'ın gölge işlemleri): DexScreener (30 token/istek, 300 istek/dk) -> Jupiter düşük öncelik yedek.
  * SOL/USD: Jupiter -> Hyperliquid orta fiyatı (SOL) yedek.
Her fiyat örneği `mum` tablosunda 1 dakikalık OHLC'ye işlenir (kendi mum arşivimiz; boşluklar GeckoTerminal ile dolar).
"""
from __future__ import annotations

import asyncio
import logging
import time

import httpx

from .zincir import WSOL

log = logging.getLogger("fiyat")
DEXS = "https://api.dexscreener.com/tokens/v1/solana/"
GT = "https://api.geckoterminal.com/api/v2/networks/solana"


class Fiyat:
    # Sıçrama koruması: son kabul edilen fiyata göre SICRAMA_KAT katından büyük değişim tek okumayla kabul edilmez,
    # bekletilir; en az DOGRULA_MIN_SN sonra gelen bir okuma (bekleyenin 2 katı içinde) doğrularsa kabul edilir.
    # Neden: 22 Eki CHOO'ya tek okumada 1635,65$ yazıldı (gerçek ~0,0007$). Gerçek rug/pump bir okuma gecikir.
    SICRAMA_KAT = 20.0
    SICRAMA_PENCERE_SN = 600.0
    DOGRULA_MIN_SN = 3.0

    def __init__(self, db, jup, rpc, hl_mid=None):
        self.db, self.jup, self.rpc, self.hl_mid = db, jup, rpc, hl_mid
        self.c = httpx.AsyncClient(timeout=15, headers={"accept": "application/json"})
        self.son: dict[str, tuple[float, float]] = {}      # mint -> (ts, usd)
        self.bilgi: dict[str, dict] = {}                     # mint -> dexscreener özet
        self._mum: dict[tuple[str, int], list] = {}          # (mint, dakika) -> [o,h,l,c,n]
        self._sol = (0.0, 0.0)
        self._dex_son: list[float] = []
        self._gt_son = 0.0
        self.say = {"dex": 0, "dex_hata": 0, "jup": 0, "gt": 0, "gt_hata": 0, "sicrama": 0, "sicrama_dogru": 0}
        self._ondalik: dict[str, tuple[int, str]] = {}
        self._ref: dict[str, tuple[float, float]] = {}       # mint -> (ts, son kabul edilen fiyat)
        self._supheli: dict[str, tuple[float, float]] = {}   # mint -> (ts, bekleyen sıçrama fiyatı)

    def _makul(self, mint: str, p: float, now: float) -> bool:
        """Fiyat kabul edilebilir mi? Kabul edilirse referans güncellenir."""
        ref = self._ref.get(mint)
        if ref and now - ref[0] < self.SICRAMA_PENCERE_SN and ref[1] > 0:
            oran = p / ref[1]
            if not (1 / self.SICRAMA_KAT <= oran <= self.SICRAMA_KAT):
                bek = self._supheli.get(mint)
                if bek and now - bek[0] < self.SICRAMA_PENCERE_SN and 0.5 <= p / bek[1] <= 2.0:
                    if now - bek[0] < self.DOGRULA_MIN_SN:
                        return False                     # aynı (önbellekli) yanıt doğrulama sayılmaz
                    self.say["sicrama_dogru"] += 1
                    log.info("fiyat sıçraması doğrulandı %s: %.6g -> %.6g", mint[:8], ref[1], p)
                else:
                    self._supheli[mint] = (now, p)
                    self.say["sicrama"] += 1
                    log.warning("şüpheli fiyat sıçraması bekletildi %s: %.6g -> %.6g (x%.1f)", mint[:8], ref[1], p, oran)
                    return False
        self._supheli.pop(mint, None)
        self._ref[mint] = (now, p)
        return True

    # ------------------------------------------------------------------ SOL
    async def sol_usd(self) -> float:
        t, p = self._sol
        if p and time.time() - t < 20:
            return p
        g = None
        try:
            g = await self.jup.sol_usd()
        except Exception:  # noqa: BLE001
            g = None
        if not g and self.hl_mid:
            try:
                g = await self.hl_mid("SOL")
            except Exception:  # noqa: BLE001
                g = None
        if g:
            self._sol = (time.time(), g)
            return g
        return p or float(self.db.meta("son_sol_usd", 0) or 0) or 150.0

    def sol_usd_hizli(self) -> float:
        return self._sol[1] or float(self.db.meta("son_sol_usd", 0) or 0) or 150.0

    # ------------------------------------------------------------------ token fiyatları
    async def _dex_hiz(self):
        while True:
            now = time.monotonic()
            self._dex_son = [t for t in self._dex_son if now - t < 60]
            if len(self._dex_son) < 250:
                self._dex_son.append(now)
                return
            await asyncio.sleep(0.3)

    async def dex(self, mintler: list[str]) -> dict[str, dict]:
        out = {}
        tek = list(dict.fromkeys(m for m in mintler if m and m != WSOL))
        for i in range(0, len(tek), 30):
            parca = tek[i:i + 30]
            await self._dex_hiz()
            try:
                r = await self.c.get(DEXS + ",".join(parca))
                self.say["dex"] += 1
                if r.status_code != 200:
                    self.say["dex_hata"] += 1
                    continue
                for p in r.json() or []:
                    m = ((p.get("baseToken") or {}).get("address"))
                    if m not in parca:
                        continue
                    liq = float(((p.get("liquidity") or {}).get("usd")) or 0)
                    if m in out and out[m]["likidite"] >= liq:
                        continue
                    try:
                        px = float(p.get("priceUsd") or 0)
                    except (TypeError, ValueError):
                        px = 0.0
                    if px <= 0:
                        continue
                    tx5 = (p.get("txns") or {}).get("m5") or {}
                    out[m] = {"fiyat": px, "likidite": liq, "mcap": float(p.get("marketCap") or p.get("fdv") or 0),
                              "havuz": p.get("pairAddress"), "dex": p.get("dexId"),
                              "olusma": (p.get("pairCreatedAt") or 0) / 1000, "sembol": (p.get("baseToken") or {}).get("symbol"),
                              "al5": int(tx5.get("buys") or 0), "sat5": int(tx5.get("sells") or 0)}
            except (httpx.HTTPError, ValueError):
                self.say["dex_hata"] += 1
        now = time.time()
        out = {m: b for m, b in out.items() if self._makul(m, b["fiyat"], now)}
        for m, b in out.items():
            self.bilgi[m] = {**b, "ts": now}
            self._isle(m, now, b["fiyat"])
        return out

    async def fiyatlar(self, mintler: list[str], oncelik: str = "lab") -> dict[str, float]:
        """oncelik: 'ana' (para) ya da 'lab'. Döner: mint -> USD fiyat (bulunamayan yok)."""
        mintler = [m for m in dict.fromkeys(mintler) if m]
        out: dict[str, float] = {}
        dexten: dict[str, float] = {}           # dex() kendi içinde doğrulayıp mumlar; ikinci kez sayılmaz
        if oncelik == "ana":
            try:
                out = await self.jup.fiyatlar(mintler, dusuk=False)
                self.say["jup"] += 1
            except Exception:  # noqa: BLE001
                out = {}
            eksik = [m for m in mintler if m not in out]
            if eksik:
                dexten = {m: b["fiyat"] for m, b in (await self.dex(eksik)).items()}
        else:
            dexten = {m: b["fiyat"] for m, b in (await self.dex(mintler)).items()}
            eksik = [m for m in mintler if m not in dexten]
            if eksik:
                try:
                    out = await self.jup.fiyatlar(eksik, dusuk=True)
                except Exception:  # noqa: BLE001
                    out = {}
        now = time.time()
        out = {m: p for m, p in out.items() if m not in dexten and p and p > 0 and self._makul(m, p, now)}
        for m, p in out.items():
            self._isle(m, now, p)
        out.update(dexten)
        for m, p in out.items():
            self.son[m] = (now, p)
        return out

    def buda(self, saat: float = 24):
        """24 Eki: token başı sözlükler (son fiyat, bilgi, sıçrama referansı, ondalık) sınırsız büyüyordu (lab günde
        binlerce token); saatte bir, son `saat` içinde görülmeyenler atılır."""
        sinir = time.time() - saat * 3600
        eski = {m for m, (ts, _) in self.son.items() if ts < sinir}
        eski |= {m for m, b in self.bilgi.items() if (b.get("ts") or 0) < sinir and m not in self.son}
        for m in eski:
            self.son.pop(m, None)
            self.bilgi.pop(m, None)
            self._ondalik.pop(m, None)
        self._ref = {m: v for m, v in self._ref.items() if v[0] >= sinir}
        self._supheli = {m: v for m, v in self._supheli.items() if v[0] >= sinir}
        return len(eski)

    # ------------------------------------------------------------------ mumlar (kendi örneklerimizden)
    def _isle(self, mint: str, ts: float, p: float):
        dk = int(ts // 60 * 60)
        k = (mint, dk)
        c = self._mum.get(k)
        if c is None:
            self._mum[k] = [p, p, p, p, 1]
        else:
            c[1] = max(c[1], p); c[2] = min(c[2], p); c[3] = p; c[4] += 1

    def mum_yaz(self, hepsi: bool = False):
        """Biten dakikaları veritabanına yazar (motor her 30 sn çağırır; kapanışta hepsi=True: bitmemiş dakika da)."""
        simdi = float("inf") if hepsi else int(time.time() // 60 * 60)
        hazir = [(k, v) for k, v in self._mum.items() if k[1] < simdi]
        if not hazir:
            return 0
        rows = [(k[0], k[1], v[0], v[1], v[2], v[3], v[4]) for k, v in hazir]
        self.db.xmany("INSERT INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?) ON CONFLICT(varlik,ts) DO UPDATE SET"
                      " h=MAX(h,excluded.h), l=MIN(l,excluded.l), c=excluded.c, v=v+excluded.v", rows)
        for k, _ in hazir:
            self._mum.pop(k, None)
        return len(rows)

    def mumlar(self, mint: str, bas: float, son: float | None = None) -> list[dict]:
        return self.db.q("SELECT ts,o,h,l,c FROM mum WHERE varlik=? AND ts>=? AND ts<=? ORDER BY ts",
                         (mint, int(bas // 60 * 60), int(son or time.time())))

    async def gt_doldur(self, mint: str, havuz: str | None, bas: float, son: float) -> int:
        """GeckoTerminal 1 dk mumlarıyla boşluk doldurma (ücretsiz ~30 istek/dk; 2,5 sn aralık)."""
        if not havuz:
            b = self.bilgi.get(mint) or (await self.dex([mint])).get(mint) or {}
            havuz = b.get("havuz")
        if not havuz:
            return 0
        bek = 2.5 - (time.monotonic() - self._gt_son)
        if bek > 0:
            await asyncio.sleep(bek)
        self._gt_son = time.monotonic()
        try:
            # 24 Eki: token=mint şart — yoksa GT havuzun BASE tokenının fiyatını verir; havuz ORE/MINECAT gibi ters
            # sıralıysa ORE'nin 150$'lık fiyatı MINECAT mumu olarak yazılıyor, lab boşluk oynatması x120 000 kâr sayıyordu
            r = await self.c.get(f"{GT}/pools/{havuz}/ohlcv/minute", params={
                "aggregate": 1, "before_timestamp": int(son) + 60, "limit": 1000, "currency": "usd", "token": mint})
            self.say["gt"] += 1
            if r.status_code != 200:
                self.say["gt_hata"] += 1
                return 0
            j = r.json() or {}
            lst = ((j.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
            baz = ((j.get("meta") or {}).get("base") or {}).get("address")
            if baz and baz != mint:
                self.say["gt_hata"] += 1
                log.warning("GT mumu başka tokenın (%s) fiyatı, atlandı: %s", baz[:8], mint[:8])
                return 0
        except (httpx.HTTPError, ValueError):
            self.say["gt_hata"] += 1
            return 0
        ref = self._gt_ref(mint, bas)
        rows = [(mint, int(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5] or 0))
                for x in lst if bas - 60 <= x[0] <= son + 60]
        if ref:
            # ikinci emniyet: kendi ölçümümüze göre SICRAMA_KAT'tan uzak dış mum yazılmaz (yalnız kendi örneklerimiz doğrular)
            iyi = [x for x in rows if ref / self.SICRAMA_KAT <= x[5] <= ref * self.SICRAMA_KAT
                   and x[3] <= ref * self.SICRAMA_KAT and x[4] >= ref / self.SICRAMA_KAT]
            if len(iyi) < len(rows):
                self.say["gt_hata"] += 1
                log.warning("GT mumlarından %d/%d kendi fiyatımızdan %gx uzak, atıldı: %s", len(rows) - len(iyi), len(rows),
                            self.SICRAMA_KAT, mint[:8])
            rows = iyi
        self.db.xmany("INSERT OR IGNORE INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)", rows)
        return len(rows)

    def _gt_ref(self, mint: str, ts: float) -> float | None:
        """Dış mum doğrulaması için referans: ts'ye en yakın KENDİ örneğimiz (tam sayı v), yoksa son kabul edilen fiyat."""
        r = self.db.one("SELECT c FROM mum WHERE varlik=? AND v=CAST(v AS INTEGER) ORDER BY ABS(ts-?) LIMIT 1",
                        (mint, ts))
        if r and r["c"]:
            return float(r["c"])
        ref = self._ref.get(mint)
        return ref[1] if ref else None

    # ------------------------------------------------------------------ token bilgisi
    async def ondalik(self, mint: str) -> tuple[int, str]:
        """(ondalık, token programı). Önce bellek, sonra veritabanı, sonra zincir."""
        if mint in self._ondalik:
            return self._ondalik[mint]
        r = self.db.one("SELECT ondalik, program FROM token WHERE mint=?", (mint,))
        if r and r["ondalik"] is not None:
            self._ondalik[mint] = (int(r["ondalik"]), r["program"] or "")
            return self._ondalik[mint]
        acc = await self.rpc.call("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
        v = (acc or {}).get("value") or {}
        info = ((v.get("data") or {}).get("parsed") or {}).get("info") or {}
        if info.get("decimals") is None:
            # 24 Eki: önceden 6 varsayılıp KALICI yazılıyordu; 9 ondalıklı tokende miktar/fiyat 1000x yanlış olurdu
            raise ValueError(f"token ondalığı okunamadı: {mint[:8]}")
        d = int(info["decimals"])
        prog = v.get("owner") or ""
        donduran = 1 if info.get("freezeAuthority") else 0
        vergi = 0
        for e in info.get("extensions") or []:
            if isinstance(e, dict) and e.get("extension") == "transferFeeConfig":
                try:
                    vergi = int(((e.get("state") or {}).get("newerTransferFee") or {}).get("transferFeeBasisPoints") or 0)
                except (TypeError, ValueError):
                    vergi = 0
        self.db.x("INSERT INTO token(mint, ondalik, program, dondurulabilir, vergi_bps, ts) VALUES (?,?,?,?,?,?)"
                  " ON CONFLICT(mint) DO UPDATE SET ondalik=excluded.ondalik, program=excluded.program,"
                  " dondurulabilir=excluded.dondurulabilir, vergi_bps=excluded.vergi_bps",
                  (mint, d, prog, donduran, vergi, time.time()))
        self._ondalik[mint] = (d, prog)
        return d, prog

    def token(self, mint: str) -> dict:
        return self.db.one("SELECT * FROM token WHERE mint=?", (mint,)) or {}

    def bilgi_kaydet(self, mint: str):
        b = self.bilgi.get(mint)
        if b:
            self.db.x("INSERT INTO token(mint, sembol, likidite, havuz, dex, mcap, olusma, ts) VALUES (?,?,?,?,?,?,?,?)"
                      " ON CONFLICT(mint) DO UPDATE SET sembol=COALESCE(excluded.sembol, sembol),"
                      " likidite=excluded.likidite, havuz=excluded.havuz, dex=excluded.dex, mcap=excluded.mcap,"
                      " olusma=COALESCE(olusma, excluded.olusma), ts=excluded.ts",
                      (mint, b.get("sembol"), b.get("likidite"), b.get("havuz"), b.get("dex"), b.get("mcap"),
                       b.get("olusma"), time.time()))

    def durum(self) -> dict:
        return {**self.say, "izlenen": len(self.son), "sol_usd": round(self._sol[1], 2)}

    async def kapat(self):
        await self.c.aclose()
