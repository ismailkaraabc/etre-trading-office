r"""27 Kas: FOMO liderlik keşfi sessizce atlanmaz (kredi düşük / boş yanıt / hata -> durum + uyarı + olay); başarıda durum yazılır.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_27kas_lider_gorunur.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.db import DB  # noqa: E402
from etre2.kesif import Kesif  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Ayar:
    def __init__(self, d):
        self.d = d

    def get(self, k, v=None):
        return self.d.get(k, v)


class Api:
    def __init__(self, kredi, rows=None, hata=None):
        self.kredi, self.rows, self.hata, self.cagri = kredi, rows or [], hata, 0

    async def liderlik(self, pencere, n):
        self.cagri += 1
        if self.hata:
            raise RuntimeError(self.hata)
        return self.rows


class Kayit:
    def __init__(self):
        self.eklenen = []

    def adla(self, taraf, ad):
        return None

    def ekle(self, taraf, kimlik, ad, cuzdan, kaynak, takip=None):
        self.eklenen.append((kimlik, kaynak))
        return {"id": len(self.eklenen), "param": "{}"}

    def param_guncelle(self, tid, d):
        pass


class M:
    def __init__(self, api, anahtar="x", esik=30000):
        self.db = DB(Path(tempfile.mkdtemp()) / "t.db")
        self.ayar = Ayar({"anahtar.fomo_api_key": anahtar, "lab_spot.lider_min_kredi": esik, "lab_spot.lider_tur_ekle": 60})
        self.fomo_api, self.kayit = api, Kayit()


def olaylar(m):
    return [r["metin"] for r in m.db.q("SELECT metin FROM olay WHERE tur='uyari'")]


# kredi eşiğin altında: istek atılmaz, durum + olay yazılır, pencere değişmez
m = M(Api(12000))
k = Kesif(m)
asyncio.run(k.lider())
ok(m.fomo_api.cagri == 0 and k.lider_durum["atla"] == 1 and "12000" in k.lider_durum["neden"], "düşük kredi: atlandı ve neden yazıldı")
ok(len(olaylar(m)) == 1 and "kredisi 12000 < 30000" in olaylar(m)[0], "düşük kredi: uyarı olayı")
asyncio.run(k.lider())
ok(k.lider_durum["atla"] == 2 and len(olaylar(m)) == 1, "ikinci atlamada olay yinelenmez (6 saatte bir)")
ok(m.db.meta("kesif_fomo_pencere", "7d") == "7d", "atlanan turda pencere sırası değişmez")
# anahtar yok
m = M(Api(None), anahtar="")
k = Kesif(m)
asyncio.run(k.lider())
ok("anahtarı yok" in (k.lider_durum["neden"] or ""), "anahtar yok: neden yazıldı")
# boş yanıt
m = M(Api(90000, rows=[]))
k = Kesif(m)
asyncio.run(k.lider())
ok(m.fomo_api.cagri == 1 and "boş döndü" in k.lider_durum["neden"] and len(olaylar(m)) == 1, "boş liderlik: uyarı")
ok(m.db.meta("kesif_fomo_pencere", "7d") == "7d", "boş yanıtta pencere sırası değişmez (aynı pencere yeniden denenir)")
# istek hatası
m = M(Api(90000, hata="503 Service Unavailable"))
k = Kesif(m)
asyncio.run(k.lider())
ok("istek hatası" in k.lider_durum["neden"] and "503" in k.lider_durum["neden"], "istek hatası: neden yazıldı")
# başarı: trader eklenir, durum temizlenir, pencere 30d'ye döner
m = M(Api(90000, rows=[{"handle": "ali", "wallet": {"solana": "W" * 40}, "rank": 1}, {"handle": "veli", "rank": 2}]))
k = Kesif(m)
asyncio.run(k.lider())
d = k.lider_durum
ok(d["son_ok"] and d["pencere"] == "7d" and d["satir"] == 2 and d["neden"] is None, "başarı: durum yazıldı")
ok(len(m.kayit.eklenen) == 2 and m.kayit.eklenen[0][1] == "fomo-lider-7d", "başarı: liderlik trader'ları eklendi")
ok(m.db.meta("kesif_fomo_pencere", "7d") == "30d" and float(m.db.meta("kesif_fomo_son_ok", 0)) > 0, "başarı: pencere 30d, son başarı kaydı")
ok(not olaylar(m), "başarıda uyarı olayı yok")
# kredi bilinmiyorsa (None) engellemez
m = M(Api(None, rows=[{"handle": "x", "rank": 1}]))
k = Kesif(m)
asyncio.run(k.lider())
ok(m.fomo_api.cagri == 1 and k.lider_durum["son_ok"], "kredi bilinmiyorsa istek atılır")
# ---- FomoApi: kredi bilgisi eskiyince "bilinmiyor" olur (yenilenen kredi yeniden denenir); hepsi 402 ise uyarı
import logging  # noqa: E402

import httpx  # noqa: E402

from etre2.fomo import FomoApi  # noqa: E402


class Yanit:
    def __init__(self, kod, kalan=None, govde=None):
        self.status_code, self.headers, self._g = kod, ({"x-credits-remaining": str(kalan)} if kalan is not None else {}), govde or {}

    def json(self):
        return self._g

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(f"{self.status_code}", request=None, response=None)


class Istemci:
    def __init__(self, yanitlar):
        self.yanitlar, self.n = list(yanitlar), 0

    async def get(self, url, params=None, headers=None):
        self.n += 1
        return self.yanitlar.pop(0)


class Kayitci(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.iletiler = []

    def emit(self, r):
        self.iletiler.append(r.getMessage())


kc = Kayitci()
logging.getLogger("fomo").addHandler(kc)
api = FomoApi(Ayar({"anahtar.fomo_api_key": "k1", "anahtar.fomo_api_ek": "k2"}))
ok(api.kredi is None, "başlangıçta kredi bilinmiyor")
api.c = Istemci([Yanit(402), Yanit(402)])
try:
    asyncio.run(api.get("/v2/leaderboard/7d"))
    ok(False, "402'de hata fırlatılmalıydı")
except httpx.HTTPStatusError:
    ok(True, "bütün anahtarlar 402 -> hata fırlatıldı")
ok(api.kredi == 0 and api.tukendi_ts > 0, "402 sonrası kredi 0 ve tükenme zamanı yazıldı")
ok(len(kc.iletiler) == 1 and "402" in kc.iletiler[0] and "liderlik" in kc.iletiler[0], "tükenme uyarısı WARNING olarak yazıldı")
api.c = Istemci([Yanit(402), Yanit(402)])
try:
    asyncio.run(api.get("/x"))
except httpx.HTTPStatusError:
    pass
ok(len(kc.iletiler) == 1, "tükenme uyarısı 6 saat içinde yinelenmez")
# bilgi eskiyince kredi 'bilinmiyor' -> tüketiciler yeniden dener (yenilenen kredi görülür)
for kk in api._kredi_ts:
    api._kredi_ts[kk] -= FomoApi.KREDI_TAZE_SN + 10
ok(api.kredi is None, "6 saatten eski kredi bilgisi 'bilinmiyor' sayılır")
api.c = Istemci([Yanit(200, kalan=250000, govde={"traders": [{"handle": "a"}]})])
j = asyncio.run(api.get("/v2/leaderboard/7d"))
ok(j["traders"] and api._kredi["k1"] == 250000, "yenilenen kredi yanıt başlığından öğrenildi")
# tek anahtar tazeyse diğeri eskiyse yine 'bilinmiyor' (eski anahtar denensin)
ok(api.kredi is None, "bir anahtarın bilgisi eskiyse kredi 'bilinmiyor'")


# 28 Kas (bağımsız denetim): bilgisi BAYAT anahtar bir sonraki istekte ÖNCE denenir (yoksa hiç tazelenmez, kredi kalıcı None kalır)
class SiraIstemci(Istemci):
    def __init__(self, yanitlar):
        super().__init__(yanitlar)
        self.anahtarlar = []

    async def get(self, url, params=None, headers=None):
        self.anahtarlar.append(headers["Authorization"].split()[-1])
        return await super().get(url, params, headers)


api.c = SiraIstemci([Yanit(402), Yanit(200, kalan=249000, govde={})])
asyncio.run(api.get("/x"))
ok(api.c.anahtarlar == ["k2", "k1"], f"bayat anahtar önce denendi ({api.c.anahtarlar})")
ok(api.kredi == 249000 and api._kredi["k2"] == 0, "istekten sonra iki anahtar da taze: kredi yeniden biliniyor (eşikler çalışır)")
ok(api.kredi == 249000, "ikisi de tazeyse en yüksek kredi döner")
# uçtan uca: kredi 0 bilinirken liderlik atlanır; bilgi eskiyince istek gider
m = M(api)
k = Kesif(m)
api._kredi_yaz("k1", 0)
api._kredi_yaz("k2", 0)
api.c = Istemci([])
asyncio.run(k.lider())
ok(api.c.n == 0 and "kredisi 0" in k.lider_durum["neden"], "kredi 0 (taze): liderlik isteği atılmaz")
for kk in api._kredi_ts:
    api._kredi_ts[kk] -= FomoApi.KREDI_TAZE_SN + 10
api.c = Istemci([Yanit(200, kalan=180000, govde={"traders": [{"handle": "yeni", "rank": 1}]})])
asyncio.run(k.lider())
ok(api.c.n == 1 and k.lider_durum["son_ok"] and k.lider_durum["satir"] == 1, "kredi bilgisi eskiyince liderlik yeniden denenir ve çalışır")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
