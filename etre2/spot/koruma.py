"""SPOT SOL KORUMASI (7 Ara, kullanıcı: "A yolunu yap") — spot kasasının boşta duran SOL'ü, SOL'ün trendi aşağıyken USDC'de bekler.

Neden: 15 Kas–7 Ara spot dolar kaybı −50,9 $'ın 30,3 $'ı işlemlerden değil SOL fiyatından (71 -> 60 $); kasanın çoğu işlem beklerken
SOL olarak duruyor. Kural kaldıraç trendiyle aynı (kaldirac/trend.yon_hesapla, kaldirac.trend_gunler, trend_aralik_saat): SOL fiyatı
9 dönemin (6–40 g) çoğunluğunda aşağıdaysa 'short' -> USDC, aksi halde SOL. Ölçüm (DURUM 7 Ara 22:40, dolar cinsinden, geçiş başı
%0,2): 10 Haz -> 7 Ara +%35,4 ↔ hep SOL −%8,0; saat kayması +28..+38; 8 büyük coinin 6'sında hep tutmaktan iyi.

Muhasebe (defter SOL biriminde kalır):
  - Park (SOL -> USDC): cüzdandan s_out SOL çıkar, u USDC girer. Kasa nakdi (yurutucu.kasa_bakiye) SOL + u / SOL fiyatı: kasa
    düşmez, SOL fiyatı düşerse SOL cinsinden kasa büyür (amaç bu). Defter henüz yazılmaz (açık koruma).
  - Dönüş (USDC -> SOL): s_in SOL gelir; gerçekleşen = s_in − s_out SOL, kasa_hareket'e tur='koruma' yazılır (yatırma / çekim
    değildir: risk akış hesabına girmez, kâr / zarardır). Defter nakdi böylece zincirle yeniden eşitlenir.
  - Cüzdanda koruma_birak_sol SOL kalır (alımlar SOL ile yapılır; 14 g'de aynı anda bağlı en çok 0,735 SOL).
Yalnız gerçek mod, SOL birimi. Durum meta 'spot_koruma' (JSON)."""
from __future__ import annotations

import json
import logging
import time

from ..kaldirac.trend import SAAT_MS, yon_hesapla, yon_oku

log = logging.getLogger("spot.koruma")

META = "spot_koruma"
# 8 Ara: yurutucu.kasa_bakiye'nin zincir nakdine eklediği park SOL karşılığı (o anki SOL fiyatıyla). kasa.ozet serbest nakdi ve
# muhasebe zincir farkını AYNI değerle hesaplar (şimdiki fiyatla çevirmek, okuma ile gösterim arası fiyat oynayınca kayma yapıyordu).
SON = {"park_sol": None}


def koruma_durum(db) -> dict:
    try:
        v = db.meta(META)
        v = json.loads(v) if isinstance(v, str) else v
        return dict(v or {})
    except (TypeError, ValueError):
        return {}


def park_usdc(db) -> float:
    """Korumada bekleyen USDC (kasa nakdine SOL karşılığıyla eklenir). Park yoksa 0."""
    d = koruma_durum(db)
    return float(d.get("u") or 0) if d.get("durum") == "usdc" else 0.0


class SolKoruma:
    def __init__(self, m):
        self.m = m
        self._mesgul = False
        self.son_oku: list[int] | None = None    # 8 Ara: SOL'ün dönem okumaları (kaldirac.trend_gunler sırasıyla ±1)
        self._oku_denendi = False

    def _yaz(self, d: dict):
        self.m.db.meta_yaz(META, json.dumps(d))

    def _donem(self) -> str:
        ar = int(self.m.ayar.get("kaldirac.trend_aralik_saat") or 24)
        g = time.strftime("%Y-%m-%d", time.gmtime())
        return g + (f"-{time.gmtime().tm_hour // ar}" if 0 < ar < 24 else "")

    def _gunler(self) -> list[int]:
        return [int(g) for g in self.m.ayar.get("kaldirac.trend_gunler") or [7, 14, 30]]

    def acik(self) -> bool:
        A = self.m.ayar
        return bool(A.get("spot.koruma_aktif")) and A.get("genel.mod_spot") == "gercek" and self.m.kasa.birim("spot") == "SOL" \
            and self.m.spot_cuzdan.var()

    async def yon(self) -> str | None:
        gunler = [int(g) for g in self.m.ayar.get("kaldirac.trend_gunler") or [7, 14, 30]]
        now_ms = int(time.time() * 1000)
        mid = await self.m.hl.mid("SOL")
        ham = await self.m.hl.mumlar("SOL", "1h", now_ms - (max(gunler) + 2) * 24 * SAAT_MS, now_ms)
        self.son_oku = yon_oku(ham, mid, gunler, now_ms) if mid else None
        return yon_hesapla(ham, mid, gunler, now_ms) if mid else None

    async def tur(self):
        """5 dk'da bir: dönem değiştiyse SOL yönü hesaplanır; hedef (short -> usdc, değilse sol) şimdiki durumdan farklıysa geçilir.
        Belirsiz kalmış takas önce sonuçlandırılır. Kapatılınca (koruma_aktif false) park varsa SOL'e döner."""
        if self._mesgul:
            return
        A = self.m.ayar
        d = koruma_durum(self.m.db)
        if not self.acik():
            if d.get("durum") == "usdc" and A.get("genel.mod_spot") == "gercek" and self.m.spot_cuzdan.var():
                await self._calis(self._sole, d, "koruma kapatıldı")
            return
        if d.get("bekleyen"):
            await self._calis(self._bekleyen, d)
            return
        donem = self._donem()
        if d.get("donem") != donem:
            try:
                y = await self.yon()
            except Exception as ex:  # noqa: BLE001
                log.info("SOL koruma: yön okunamadı (%r), sonraki tura", ex)
                return
            if y is None:
                return
            if y != d.get("yon"):
                log.info("SOL koruma: SOL yönü %s (%s)", y, donem)
            d.update(donem=donem, yon=y, oku=self.son_oku, gunler=self._gunler())
            self._yaz(d)
        elif "oku" not in d and not self._oku_denendi:
            # 8 Ara: okumalar eklenmeden önce yazılmış durum -> yalnız okumalar doldurulur (yön bu dönem değişmez)
            self._oku_denendi = True
            try:
                await self.yon()
                if self.son_oku is not None:
                    d.update(oku=self.son_oku, gunler=self._gunler())
                    self._yaz(d)
            except Exception as ex:  # noqa: BLE001
                log.info("SOL koruma: okumalar doldurulamadı (%r)", ex)
        hedef = "usdc" if d.get("yon") == "short" else "sol"
        simdi = d.get("durum") or "sol"
        if time.time() - float(d.get("hata_ts") or 0) < 600:
            return
        if hedef == simdi:
            if simdi == "usdc":
                await self._calis(self._tamamla, d)
            return
        await self._calis(self._usdcye if hedef == "usdc" else self._sole, d, f"SOL trendi {d.get('yon')}")

    async def _calis(self, fn, d, *a):
        self._mesgul = True
        try:
            await fn(d, *a)
        except Exception as ex:  # noqa: BLE001
            d["hata_ts"] = time.time()
            self._yaz(d)
            log.warning("SOL koruma takası gönderilemedi: %r", ex)
        finally:
            self._mesgul = False

    async def _usdcye(self, d: dict, neden: str):
        bal = await self.m.yurutucu.bakiye()
        birak = float(self.m.ayar.get("spot.koruma_birak_sol") or 0.8)
        miktar = (bal or 0) - birak
        if miktar < 0.05:
            d.update(durum="sol", hata_ts=time.time())        # çevrilecek kadar serbest SOL yok; 10 dk sonra yeniden bakılır
            self._yaz(d)
            return
        r = await self.m.yurutucu.koruma_takas("usdc", int(miktar * 1e9))
        self._sonuc(d, "usdc", r, neden)

    async def _sole(self, d: dict, neden: str):
        ub = await self.m.yurutucu.kote_bakiye()
        u = min(float(d.get("u") or 0), float(ub or 0))
        if u < 1.0:
            if float(d.get("u") or 0) >= 1.0 and not ub and int(d.get("bos_say") or 0) < 2:
                # 10 Ara (Neon): RPC boş bakiye döndürdü (gecikmeli düğüm) -> park kaydı hemen silinmez; 10 dk arayla 3 kez boş
                # okunursa (gerçekten elle çekilmiş) eski davranış: kayıt silinir, durum SOL'e döner
                d.update(hata_ts=time.time(), bos_say=int(d.get("bos_say") or 0) + 1)
                self._yaz(d)
                return
            self._donus_yaz(d, 0.0, None, neden)               # park USDC yok (elle çekilmiş / okunamadı): durum SOL'e döner
            return
        d.pop("bos_say", None)
        r = await self.m.yurutucu.koruma_takas("sol", int(u * 1e6))
        self._sonuc(d, "sol", r, neden)

    async def _tamamla(self, d: dict):
        """8 Ara: park sürerken cüzdan SOL'ü koruma_birak_sol'ün yarısının altına inerse (alımlar SOL'ü tüketti), USDC'nin bir kısmı
        cüzdanı yeniden koruma_birak_sol'e getirecek kadar SOL'e çevrilir. Gerçekleşen pay kasa_hareket 'koruma'ya oranla yazılır."""
        birak = float(self.m.ayar.get("spot.koruma_birak_sol") or 0.8)
        bal = await self.m.yurutucu.bakiye()
        if bal is None or bal >= birak * 0.5:
            return
        su = self.m.fiyat.sol_usd_hizli() or 0
        u = float(d.get("u") or 0)
        x = min(u, (birak - bal) * su * 1.01) if su else 0.0
        if x < 1.0:
            return
        if u - x < 1.0:                                   # artakalan küçük: hepsi döner
            await self._sole(d, "cüzdan SOL'ü azaldı")
            return
        r = await self.m.yurutucu.koruma_takas("sol", int(x * 1e6))
        self._sonuc(d, "kismi", r, f"cüzdan SOL'ü {bal:.3f}'e indi", x=x)

    def _kismi_yaz(self, d: dict, x: float, s_in: float, imza, neden: str):
        u, s_out = float(d.get("u") or 0), float(d.get("s_out") or 0)
        f = min(1.0, x / u) if u else 1.0
        s_pay = s_out * f
        gercek = s_in - s_pay
        su = self.m.fiyat.sol_usd_hizli() or 0
        self.m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="koruma", sol=gercek, usd=gercek * su, mod="gercek",
                                            notlar=f"SOL koruması kısmi dönüş: {x:.2f} USDC -> {s_in:.4f} SOL (çıkan payı {s_pay:.4f} SOL)",
                                            imza=imza))
        d.update(u=u - x, s_out=s_out - s_pay)
        d.pop("hata_ts", None)
        self._yaz(d)
        self.m.db.olay("sistem", f"SOL koruması kısmi dönüş: {x:.2f} USDC -> {s_in:.3f} SOL ({neden}); sonuç {gercek:+.4f} SOL",
                       taraf="spot", onem=2, veri={"x": x, "s_in": s_in, "sonuc_sol": gercek, "imza": imza})
        log.warning("SOL koruma kısmi dönüş: %.2f USDC -> %.4f SOL, sonuç %+.4f SOL", x, s_in, gercek)

    def _sonuc(self, d: dict, hedef: str, r: dict, neden: str, x: float = 0.0):
        if r.get("durum") == "tamam":
            self._bitir(d, hedef, r["sonuc"], neden, x)
        elif r.get("durum") == "belirsiz":
            d.update(bekleyen={"hedef": hedef, "islem_id": r.get("islem_id"), "neden": neden, "ts": time.time(), "x": x})
            self._yaz(d)
            log.warning("SOL koruma takası belirsiz (#%s), mutabakat bekleniyor", r.get("islem_id"))
        else:
            d["hata_ts"] = time.time()
            self._yaz(d)
            log.warning("SOL koruma takası olmadı: %s", r.get("durum"))

    async def _bekleyen(self, d: dict):
        b = d["bekleyen"]
        row = self.m.db.one("SELECT durum, ham FROM islem WHERE id=?", (b.get("islem_id"),)) or {}
        if row.get("durum") == "tamam":
            sonuc = (json.loads(row.get("ham") or "{}") or {}).get("sonuc") or {}
            d.pop("bekleyen", None)
            self._bitir(d, b["hedef"], sonuc, b.get("neden") or "", float(b.get("x") or 0))
        elif row.get("durum") in ("basarisiz", "suresi_doldu") or not row:
            d.pop("bekleyen", None)
            d["hata_ts"] = time.time()
            self._yaz(d)

    def _bitir(self, d: dict, hedef: str, sonuc: dict, neden: str, x: float = 0.0):
        su = self.m.fiyat.sol_usd_hizli() or 0
        if hedef == "kismi":
            self._kismi_yaz(d, x, float(sonuc.get("sol") or 0), sonuc.get("imza"), neden)
        elif hedef == "usdc":
            s_out, u = -float(sonuc.get("sol") or 0), float(sonuc.get("miktar") or 0)
            d.update(durum="usdc", s_out=s_out, u=u, ts=time.time(), su=(u / s_out if s_out else su), imza=sonuc.get("imza"))
            d.pop("hata_ts", None)
            self._yaz(d)
            self.m.db.olay("sistem", f"SOL koruması: {s_out:.3f} SOL -> {u:.2f} USDC ({neden}; SOL {d['su']:.2f} $)", taraf="spot",
                           onem=2, veri={"s_out": s_out, "u": u, "imza": sonuc.get("imza")})
            log.warning("SOL koruma: %.4f SOL -> %.2f USDC", s_out, u)
        else:
            self._donus_yaz(d, float(sonuc.get("sol") or 0), sonuc.get("imza"), neden)
        self.m.kasa.zincir_bakiye["spot"] = None        # bir sonraki bakiye turunda yeniden okunur (eski değerle karışmasın)

    def _donus_yaz(self, d: dict, s_in: float, imza, neden: str):
        su = self.m.fiyat.sol_usd_hizli() or 0
        s_out = float(d.get("s_out") or 0)
        gercek = s_in - s_out if s_in else 0.0
        if s_in:
            self.m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="koruma", sol=gercek, usd=gercek * su, mod="gercek",
                                                notlar=f"SOL koruması: {float(d.get('u') or 0):.2f} USDC -> {s_in:.4f} SOL "
                                                       f"(çıkan {s_out:.4f} SOL)", imza=imza))
            self.m.db.olay("sistem", f"SOL koruması bitti: {float(d.get('u') or 0):.2f} USDC -> {s_in:.3f} SOL ({neden}); "
                           f"sonuç {gercek:+.4f} SOL ({gercek * su:+.2f} $)", taraf="spot", onem=2,
                           veri={"s_in": s_in, "s_out": s_out, "sonuc_sol": gercek, "imza": imza})
            log.warning("SOL koruma: USDC -> %.4f SOL, sonuç %+.4f SOL", s_in, gercek)
        for k in ("s_out", "u", "su", "imza", "hata_ts"):
            d.pop(k, None)
        d.update(durum="sol", ts=time.time())
        self._yaz(d)
