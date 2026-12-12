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


# 2 Kas: tokenı elimizden alabilen / satışı kilitleyebilen bayraklar -> giriş engellenir (spot.guvenlik). Diğerleri
# (mint_yetkisi, transfer_kancasi) yalnız etiket: havuz döneminde mint yetkili 2 işlem de kârlıydı, ölçülerek karar verilir.
ENGEL_BAYRAK = {"kalici_temsilci", "devredilemez", "durdurulabilir", "varsayilan_donuk"}


def risk_bayraklari(info: dict) -> list[str]:
    """jsonParsed mint bilgisinden güvenlik bayrakları (dondurma yetkisi ayrı: token.dondurulabilir)."""
    risk = []
    if info.get("mintAuthority"):
        risk.append("mint_yetkisi")
    for e in info.get("extensions") or []:
        if not isinstance(e, dict):
            continue
        ad, st = e.get("extension"), e.get("state") or {}
        if ad == "permanentDelegate" and st.get("delegate"):
            risk.append("kalici_temsilci")
        elif ad == "transferHook" and st.get("programId"):
            risk.append("transfer_kancasi")
        elif ad == "nonTransferable":
            risk.append("devredilemez")
        elif ad in ("pausableConfig", "pausable"):
            risk.append("durdurulabilir")
        elif ad == "defaultAccountState" and str(st.get("accountState", "")).lower() == "frozen":
            risk.append("varsayilan_donuk")
    return risk


def _degisim(p: dict) -> dict:
    """DexScreener çiftinden fiyat değişimi (d5/d1/d6/d24, oran: 0.05 = +%5) ve hacim (v1/v24, $). Eksik alan yazılmaz."""
    out = {}
    pc, vol = p.get("priceChange") or {}, p.get("volume") or {}
    for k, a in (("m5", "d5"), ("h1", "d1"), ("h6", "d6"), ("h24", "d24")):
        try:
            if pc.get(k) is not None:
                out[a] = float(pc[k]) / 100
        except (TypeError, ValueError):
            pass
    for k, a in (("h1", "v1"), ("h24", "v24")):
        try:
            if vol.get(k) is not None:
                out[a] = float(vol[k])
        except (TypeError, ValueError):
            pass
    return out


class Fiyat:
    # Sıçrama koruması: son kabul edilen fiyata göre SICRAMA_KAT katından büyük değişim tek okumayla kabul edilmez,
    # bekletilir; en az DOGRULA_MIN_SN sonra gelen bir okuma (bekleyenin 2 katı içinde) doğrularsa kabul edilir.
    # Neden: 22 Eki CHOO'ya tek okumada 1635,65$ yazıldı (gerçek ~0,0007$). Gerçek rug/pump bir okuma gecikir.
    SICRAMA_KAT = 20.0
    SICRAMA_PENCERE_SN = 600.0
    DOGRULA_MIN_SN = 3.0
    DOGRULA_AYNI_SN = 90.0          # 10 Kas: aynı kaynak kendi sıçramasını ancak bu kadar sonra doğrulayabilir
    KOTE = {WSOL, "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}   # SOL, USDC, USDT

    def __init__(self, db, jup, rpc, hl_mid=None):
        self.db, self.jup, self.rpc, self.hl_mid = db, jup, rpc, hl_mid
        self._risk_ts: dict[str, float] = {}      # 2 Kas: bayraklı güvenlik sonucunun okunma zamanı (guvenlik)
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

    def referans(self, mint: str, p: float, now: float | None = None):
        """17 Kas: alım dolumundan gelen fiyatı sıçrama referansı yap. Önceden referansı olmayan tokenın İLK okuması koşulsuz
        kabul ediliyordu: 98sMhvDw (HYPE) iki kaynakta 70 $ / 342.466 $; alımdan 7 sn sonraki ilk okuma bozuk kaynaktan
        gelince pozisyon zirvesi x4905 yazıldı. Dolum fiyatı gerçek işlemden geldiği için güvenilir referanstır."""
        if mint and p and p > 0:
            self._supheli.pop(mint, None)
            self._ref[mint] = (now or time.time(), float(p))

    def _makul(self, mint: str, p: float, now: float, kaynak: str = "?") -> bool:
        """Fiyat kabul edilebilir mi? Kabul edilirse referans güncellenir.
        10 Kas: sıçramayı AYNI kaynağın 3 sn sonraki ikinci okuması doğruluyordu — DexScreener yanlış çifti iki kez üst üste
        verince (ZEC 1212 $ -> 5,77 M$, 9 Kas 01:32) lab bütün kolları 12x'ten sattı (+4515x, kırpılınca +%300 "kazanç").
        Artık doğrulama BAŞKA kaynaktan gelmeli ya da aynı kaynak en az DOGRULA_AYNI_SN sonra hâlâ aynı fiyatı vermeli."""
        ref = self._ref.get(mint)
        if ref and now - ref[0] < self.SICRAMA_PENCERE_SN and ref[1] > 0:
            oran = p / ref[1]
            if not (1 / self.SICRAMA_KAT <= oran <= self.SICRAMA_KAT):
                bek = self._supheli.get(mint)
                if bek and now - bek[0] < self.SICRAMA_PENCERE_SN and 0.5 <= p / bek[1] <= 2.0:
                    ayni = len(bek) < 3 or bek[2] == kaynak
                    if ayni and now - bek[0] < self.DOGRULA_AYNI_SN:
                        return False                     # aynı kaynağın yakın tekrarı doğrulama sayılmaz; başka kaynak hemen doğrular
                    self.say["sicrama_dogru"] += 1
                    log.info("fiyat sıçraması doğrulandı %s: %.6g -> %.6g (%s)", mint[:8], ref[1], p, kaynak)
                else:
                    self._supheli[mint] = (now, p, kaynak)
                    self.say["sicrama"] += 1
                    # 11 Kas: iki kaynak sürekli farklı fiyat verince (98sMhvDw: 72 / 357 bin) aynı uyarı günde yüzlerce kez yazılıyordu
                    uy = getattr(self, "_uyari_ts", None)
                    if uy is None:
                        uy = self._uyari_ts = {}
                    if now - uy.get(mint, 0.0) >= 600:
                        uy[mint] = now
                        if len(uy) > 2000:
                            uy.clear()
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

    def _dex_iz(self, mintler: list[str], ok: bool):
        """6 Ara (Neon, doğrulandı): DexScreener sorgusunun son sonucu (zaman, başarılı mı). 'Çift yok' (taze token) ile 'sorgu
        başarısız' ayrılır: onay / kaçan cepleri havuz yaşı bilinmeyeni taze sayıyor; geçici ağ hatasında olgun token de yaşsız görünüyordu."""
        d = self.__dict__.setdefault("dex_durum", {})
        if len(d) > 5000:
            d.clear()
        now = time.time()
        for m in mintler:
            d[m] = (now, ok)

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
                    self._dex_iz(parca, False)
                    continue
                ciftler = self._cift_sec(r.json() or [], parca)
                self._dex_iz(parca, True)           # 6 Ara: sorgu BAŞARILI (çift bulunsun ya da bulunmasın)
                for p in ciftler:
                    m = ((p.get("baseToken") or {}).get("address"))
                    liq = float(((p.get("liquidity") or {}).get("usd")) or 0)
                    if m in out and out[m]["likidite"] >= liq:
                        continue
                    px = float(p.get("priceUsd") or 0)
                    tx5 = (p.get("txns") or {}).get("m5") or {}
                    out[m] = {"fiyat": px, "likidite": liq, "mcap": float(p.get("marketCap") or p.get("fdv") or 0),
                              "havuz": p.get("pairAddress"), "dex": p.get("dexId"),
                              "olusma": (p.get("pairCreatedAt") or 0) / 1000, "sembol": (p.get("baseToken") or {}).get("symbol"),
                              "al5": int(tx5.get("buys") or 0), "sat5": int(tx5.get("sells") or 0),
                              # 10 Kas: sinyal anı özellikleri (fiyat değişimi %, hacim $) — süzgeç + ölçüm (ozellik)
                              **_degisim(p)}
            except (httpx.HTTPError, ValueError):
                self.say["dex_hata"] += 1
                self._dex_iz(parca, False)
        now = time.time()
        out = {m: b for m, b in out.items() if self._makul(m, b["fiyat"], now, "dex")}
        for m, b in out.items():
            self.bilgi[m] = {**b, "ts": now}
            self._isle(m, now, b["fiyat"])
        return out

    def _cift_sec(self, ciftler: list, parca: list[str]) -> list[dict]:
        """10 Kas: DexScreener çiftlerinden güvenilir olanlar. Önceden yalnız 'bildirilen likiditesi en yüksek' çift seçiliyordu;
        egzotik bir çift (başka tokenla eşleşmiş, yanlış fiyatlı) seçilince fiyat 4000 kat sıçrayabiliyordu.
        (1) karşı tarafı SOL/USDC/USDT olan çiftler tercih edilir (hiç yoksa hepsi kalır), (2) fiyatı tokenın çiftlerinin
        likidite ağırlıklı medyanından 3 kattan fazla sapan çift atılır."""
        grup: dict[str, list] = {}
        for p in ciftler:
            if not isinstance(p, dict):
                continue
            m = (p.get("baseToken") or {}).get("address")
            if m not in parca:
                continue
            try:
                px = float(p.get("priceUsd") or 0)
            except (TypeError, ValueError):
                px = 0.0
            if px > 0:
                grup.setdefault(m, []).append((px, float(((p.get("liquidity") or {}).get("usd")) or 0), p))
        out = []
        for m, L in grup.items():
            kote = [x for x in L if (x[2].get("quoteToken") or {}).get("address") in self.KOTE]
            L = kote or L
            if len(L) > 2:
                sirali = sorted(L, key=lambda x: x[0])
                top = sum(x[1] for x in sirali) or 0.0
                med, kum = sirali[len(sirali) // 2][0], 0.0
                if top > 0:
                    for x in sirali:
                        kum += x[1]
                        if kum >= top / 2:
                            med = x[0]
                            break
                L = [x for x in L if med / 3 <= x[0] <= med * 3] or L
            out += [x[2] for x in L]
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
        ham, out, supheli = out, {}, []
        for m, p in ham.items():
            if m in dexten or not p or p <= 0:
                continue
            if self._makul(m, p, now, "jup"):
                out[m] = p
            elif oncelik == "ana":
                supheli.append(m)
        if supheli:
            # 10 Kas: ana defterde bekletilen sıçrama hemen diğer kaynağa sorulur (gerçek rug/pump 90 sn beklemesin: DexScreener
            # aynı fiyatı veriyorsa dex() içindeki _makul doğrular; vermiyorsa Jupiter okuması bozuktu, eski fiyat sürer)
            try:
                dexten.update({m: b["fiyat"] for m, b in (await self.dex(supheli)).items()})
            except Exception:  # noqa: BLE001
                pass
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
        # 14 Kas (v3): 30 sn'lik düzenli yazım arka planda (300+ satır olay döngüsünü ~1 sn kilitliyordu); kapanışta eşzamanlı
        yaz = self.db.xmany if hepsi or not hasattr(self.db, "xmany_arka") else self.db.xmany_arka
        yaz("INSERT INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?) ON CONFLICT(varlik,ts) DO UPDATE SET"
            " h=MAX(h,excluded.h), l=MIN(l,excluded.l), c=excluded.c, v=v+excluded.v", rows)
        for k, _ in hazir:
            self._mum.pop(k, None)
        return len(rows)

    def mumlar(self, mint: str, bas: float, son: float | None = None) -> list[dict]:
        return self.db.q("SELECT ts,o,h,l,c FROM mum WHERE varlik=? AND ts>=? AND ts<=? ORDER BY ts",
                         (mint, int(bas // 60 * 60), int(son or time.time())))

    def trend(self, mint: str, saat: float = 12.0, simdi: float | None = None) -> float | None:
        """10 Kas: tokenın son `saat` saatteki fiyat değişimi (oran) KENDİ mumlarımızdan; ölçülemiyorsa None.
        Şimdiki fiyat = sinyalden ÖNCEKİ son tam dakikanın kapanışı (trader'ın kendi alımının etkisi karışmasın; son 5 dk
        içinde mum yoksa en son okunan fiyat), eski fiyat = `saat` saat önceki ilk mum (pencerenin %20'si kadar tolerans).
        Geriye dönük ölçüm (29 Eki–9 Kas, ≥3000$/lik≥30k ilk alımlar): 12 sa değişimi eksi olanlar gerçek teklif kolunda
        −%2,0 (n52), lab −%4,0 (n72); komşu 1000–3000$ kümesinde aynı yön (−%3,9 vs +%0,5). Kanıt zayıf: ileri testte."""
        now = simdi or time.time()
        hedef = now - saat * 3600
        eski = self.db.one("SELECT c FROM mum WHERE varlik=? AND ts>=? AND ts<=? ORDER BY ts LIMIT 1",
                           (mint, int(hedef - 60), int(hedef + max(180.0, saat * 3600 * 0.2))))
        if not eski or not eski["c"]:
            return None
        yeni = self.db.one("SELECT c FROM mum WHERE varlik=? AND ts>=? AND ts<? ORDER BY ts DESC LIMIT 1",
                           (mint, int(now - 360), int(now // 60 * 60)))
        p = float(yeni["c"]) if yeni and yeni["c"] else None
        if not p:
            s = self.son.get(mint)
            p = s[1] if s and now - s[0] < 120 else None
        if not p:
            b = self.bilgi.get(mint)
            p = b.get("fiyat") if b and now - (b.get("ts") or 0) < 120 else None
        return (p / float(eski["c"]) - 1) if p else None

    def ozellik(self, mint: str, saat: float = 12.0, simdi: float | None = None) -> dict:
        """10 Kas: sinyal anı özellikleri (gelecek bilgisi içermez) — giriş süzgeci ve lab ölçümü aynı sözlüğü kullanır.
        m = kendi mumlarımızdan `saat` saatlik değişim; d5/d1/d6/d24 = DexScreener fiyat değişimi; v1/v24 = hacim $;
        al5/sat5 = son 5 dk işlem sayısı; lik/mcap; yas = havuz yaşı (saat). Bilinmeyen alan yer almaz."""
        now = simdi or time.time()
        out: dict = {}
        try:
            m = self.trend(mint, saat, now)
        except Exception:  # noqa: BLE001
            m = None
        if m is not None:
            out["m"] = round(m, 4)
        b = self.bilgi.get(mint) or {}
        if b and now - (b.get("ts") or 0) <= 120:
            for k in ("d5", "d1", "d6", "d24"):
                if b.get(k) is not None:
                    out[k] = round(float(b[k]), 4)
            for k in ("v1", "v24", "mcap"):
                if b.get(k):
                    out[k] = round(float(b[k]))
            for k in ("al5", "sat5"):
                if b.get(k) is not None:
                    out[k] = int(b[k])
            if b.get("olusma"):
                out["yas"] = round((now - float(b["olusma"])) / 3600, 1)
        dz = self.__dict__.get("dex_durum", {}).get(mint)
        if dz and now - dz[0] <= 120:
            out["dex_ok"] = bool(dz[1])             # 6 Ara: son 2 dk'da DexScreener sorgusu başarılı mıydı (yoksa alan hiç yok)
        return out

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
        risk = ",".join(risk_bayraklari(info))
        self._risk_ts[mint] = time.time()
        self.db.x("INSERT INTO token(mint, ondalik, program, dondurulabilir, vergi_bps, risk, ts) VALUES (?,?,?,?,?,?,?)"
                  " ON CONFLICT(mint) DO UPDATE SET ondalik=excluded.ondalik, program=excluded.program,"
                  " dondurulabilir=excluded.dondurulabilir, vergi_bps=excluded.vergi_bps, risk=excluded.risk",
                  (mint, d, prog, donduran, vergi, risk, time.time()))
        self._ondalik[mint] = (d, prog)
        return d, prog

    def token(self, mint: str) -> dict:
        return self.db.one("SELECT * FROM token WHERE mint=?", (mint,)) or {}

    async def guvenlik(self, mint: str) -> list[str]:
        """2 Kas: rug koruması — mint hesabındaki yetki ve Token-2022 uzantı bayrakları (bkz. risk_bayraklari).
        Temiz sonuç kalıcıdır (bırakılan yetki geri gelmez); bayraklı sonuç 20 dk sonra yeniden okunur (mint yetkisi
        çoğu zaman çıkıştan dakikalar sonra bırakılır). ondalik() zincirden okurken bayrakları da yazar (tek çağrı)."""
        r = self.db.one("SELECT risk FROM token WHERE mint=?", (mint,))
        if r and r["risk"] is not None and (r["risk"] == "" or time.time() - self._risk_ts.get(mint, 0) < 1200):
            return [x for x in r["risk"].split(",") if x]
        acc = await self.rpc.call("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
        info = ((((acc or {}).get("value") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
        if info.get("decimals") is None:
            raise ValueError(f"mint okunamadı: {mint[:8]}")
        risk = risk_bayraklari(info)
        self._risk_ts[mint] = time.time()
        self.db.x("INSERT INTO token(mint, risk, ts) VALUES (?,?,?) ON CONFLICT(mint) DO UPDATE SET risk=excluded.risk",
                  (mint, ",".join(risk), time.time()))
        return risk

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

    async def en_buyuk_arz(self, mint: str) -> float | None:
        """Tokenın en büyük tekil hesap payı % (getTokenLargestAccounts / getTokenSupply). 9 Kas: payda önceden ilk 20 hesabın
        toplamıydı (payı şişiriyordu); artık toplam arz. Not: en büyük hesap çoğu zaman havuz / bağlanma eğrisi kasasıdır."""
        try:
            r = await self.rpc.call("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
            accounts = (r or {}).get("value") or []
            if not accounts:
                return None
            arz = await self.rpc.call("getTokenSupply", [mint, {"commitment": "confirmed"}])
            total = float(((arz or {}).get("value") or {}).get("uiAmount") or 0)
            if total <= 0:
                return None
            top_amount = float(accounts[0].get("uiAmount") or 0)
            return (top_amount / total) * 100.0
        except Exception:
            return None

    async def kapat(self):
        await self.c.aclose()
