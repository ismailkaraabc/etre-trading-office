"""25 Eki: Helius aylık kotası 24 Eki 22:33'te doldu ("max usage reached"); ana oda zincir izleyicisi 2 saat boyunca
her 30 sn'de HTTP 429 ile reddedildi (oda trader'larının alımları zincirden yakalanmadı), hiçbir uyarı yoktu.
Düzeltme: kota dolunca (HTTP 429 + 'max usage' / WS 'usage cap') Helius 1 saat 'kota dolu' sayılır:
  * HTTP istekleri doğrudan yedeğe (genel RPC) gider, Bolusum ikinci sağlayıcıya (Chainstack) yönlendirir,
  * ana oda WS izleyicisi ikinci sağlayıcının WS adresine geçer,
  * olay günlüğüne (Telegram) uyarı yazılır (saatte en çok bir)."""
import io
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]


def yama(ad, pairs):
    p = KOK / ad
    s = io.open(p, encoding="utf-8").read()
    for a, b in pairs:
        assert s.count(a) == 1, (ad, a[:70], s.count(a))
        s = s.replace(a, b)
    io.open(p, "w", encoding="utf-8").write(s)


yama("etre2/zincir/rpc.py", [
    ('''        self.hata = Counter()
        self._id = 0
''',
     '''        self.hata = Counter()
        self._id = 0
        self.kota_ts = 0.0                   # 25 Eki: aylık kota doldu ('max usage') -> KOTA_SN boyunca kullanılmaz
        self.kota_bildir = None              # kota ilk dolduğunda çağrılır (motor: olay/Telegram uyarısı)

    KOTA_SN = 3600.0

    def kota_dolu(self) -> bool:
        return time.time() - self.kota_ts < self.KOTA_SN

    def kota_isaretle(self, neden: str):
        yeni = not self.kota_dolu()
        self.kota_ts = time.time()
        if yeni:
            log.warning("%s kotası dolu (%s): %d dk yedek sağlayıcı kullanılacak", self.ad, neden, self.KOTA_SN // 60)
            if self.kota_bildir:
                try:
                    self.kota_bildir(neden)
                except Exception:  # noqa: BLE001
                    log.exception("kota bildirimi")
'''),
    ('''        url = self.url_fn() or self.yedek
        if not url:''',
     '''        url = self.url_fn() or self.yedek
        if self.kota_dolu() and self.yedek:
            url = self.yedek
        if not url:'''),
    ('''                if r.status_code == 429:
                    ra = float(r.headers.get("retry-after") or 0) or (1.0 + i)''',
     '''                if r.status_code == 429:
                    if "max usage" in r.text[:200].lower():
                        self.kota_isaretle("HTTP 429 max usage")
                        if self.yedek:
                            url = self.yedek
                    ra = float(r.headers.get("retry-after") or 0) or (1.0 + i)'''),
    ('''    def _sec(self, method: str, arka: bool) -> Rpc:
        if self.ikinci and self.ikinci.url_fn() and method in IKINCIYE:
            return self.ikinci''',
     '''    def _sec(self, method: str, arka: bool) -> Rpc:
        if self.ikinci and self.ikinci.url_fn() and method in IKINCIYE:
            return self.ikinci
        if self.ana.kota_dolu() and self.ikinci and self.ikinci.url_fn() and method != "getSignaturesForAddress":
            return self.ikinci                 # ana sağlayıcının kotası dolu: her şey ikinciye (Chainstack imza sorgusunu reddeder)'''),
])

yama("etre2/zincir/izleyici.py", [
    ('''                 abone_paket: int = 20, abone_ara: float = 0.3, denetim_maks: int = 0, db=None):
        self.ad, self.ws_fn, self.rpc, self.sol_usd_fn, self.emit = ad, ws_fn, rpc, sol_usd_fn, emit''',
     '''                 abone_paket: int = 20, abone_ara: float = 0.3, denetim_maks: int = 0, db=None, kota_fn=None):
        self.ad, self.ws_fn, self.rpc, self.sol_usd_fn, self.emit = ad, ws_fn, rpc, sol_usd_fn, emit
        self.kota_fn = kota_fn                       # 25 Eki: sağlayıcı kotası dolunca (usage cap / 429) çağrılır'''),
    ('''                    log.warning("%s izleyici koptu (%s: %s), %d sn sonra yeniden", self.ad, type(e).__name__,
                                str(e)[:100], bekle)''',
     '''                    log.warning("%s izleyici koptu (%s: %s), %d sn sonra yeniden", self.ad, type(e).__name__,
                                str(e)[:100], bekle)
                    if self.kota_fn and ("usage cap" in str(e) or "HTTP 429" in str(e)):
                        self.kota_fn(str(e)[:60])
                        bekle = 1                    # ws_fn artık yedek sağlayıcıyı verir: hemen dene'''),
])

yama("etre2/motor.py", [
    ('''        self.izleyici_oda = Izleyici("oda", lambda: ws_adresi(A.get("anahtar.helius_rpc")), self.rpc,
                                     self.fiyat.sol_usd, self._zincir, denetim_sn=600, oncelik_fn=self._oncelikli, db=self.db)''',
     '''        # 25 Eki: Helius kotası dolunca ana oda izleyicisi ikinci sağlayıcının WS'ine geçer (24 Eki 22:33'ten 2 saat ölüydü)
        self.helius.kota_bildir = lambda neden: self.db.olay(
            "uyari", f"Helius kotası doldu ({neden}): ana oda izleme ve RPC 1 saat yedek sağlayıcıda", onem=3)

        def oda_ws():
            if self.helius.kota_dolu() and (A.get("anahtar.rpc2_ws") or A.get("anahtar.rpc2_http")):
                return A.get("anahtar.rpc2_ws") or ws_adresi(A.get("anahtar.rpc2_http"))
            return ws_adresi(A.get("anahtar.helius_rpc"))
        self.izleyici_oda = Izleyici("oda", oda_ws, self.rpc,
                                     self.fiyat.sol_usd, self._zincir, denetim_sn=600, oncelik_fn=self._oncelikli, db=self.db,
                                     kota_fn=lambda n: self.helius.kota_isaretle(f"oda WS: {n}"))'''),
])
print("tamam")
