"""19 Kas: dış inceleme P0 düzeltmeleri. Ağ yok (sahte HTTP / RPC / borsa).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_19kas_p0.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK))

from etre2 import kal_cekim as KC  # noqa: E402
from etre2 import sunucu as SV  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.zincir.rpc import GENEL, Rpc  # noqa: E402
from etre2.zincir.yurutucu import Yurutucu  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def kaynak(yol: str) -> str:
    return (KOK / yol).read_text(encoding="utf-8")


# ------------------------------------------------------------------ 1) RPC tek deneme birincil uca
class Yanit:
    status_code, text, headers = 200, "", {}

    def json(self):
        return {"jsonrpc": "2.0", "id": 1, "result": "imza"}


class Istemci:
    def __init__(self):
        self.giden = []

    async def post(self, url, json=None):
        self.giden.append(url)
        return Yanit()

    async def aclose(self):
        pass


async def rpc_testi():
    r = Rpc(lambda: "https://birincil.example", "helius", rps=1000)
    await r.c.aclose()
    r.c = Istemci()
    await r.call("sendTransaction", ["x"], tries=1)
    ok(r.c.giden == ["https://birincil.example"], f"tries=1 birincil uca gider ({r.c.giden})")
    ok(r.yedek == GENEL, "yedek hâlâ tanımlı (yalnız çok denemenin sonuncusunda)")


# ------------------------------------------------------------------ 2) mutabakat: zincirde bulunan basit işlem sonuçlanır
class SahteRpc:
    def __init__(self):
        self.yukseklik, self.bulunan = 10_000, None

    async def call(self, method, params=None, tries=3):
        if method == "getSignatureStatuses":
            return {"value": [None]}
        if method == "getBlockHeight":
            return self.yukseklik
        return None

    async def tx(self, imza, tries=5, hata=False):
        return self.bulunan


class Cuzdan:
    adres = "Cuzdan1111111111111111111111111111111111111"

    def var(self):
        return True


async def mutabakat_testi(td: Path):
    db = DB(td / "m.db", SEMA)
    rpc = SahteRpc()
    y = Yurutucu(Ayar(td / "m.json"), db, rpc, None, Cuzdan(), None)
    await y.c.aclose()

    def ekle():
        return db.ekle("islem", dict(ts=time.time() - 1000, tur="tx_aktarim", gercek=1, imza=f"i{time.time_ns()}",
                                     durum="belirsiz", ham={"son_gecerli": 100}))

    def durum(iid):
        return db.one("SELECT durum FROM islem WHERE id=?", (iid,))["durum"]

    i1 = ekle()
    rpc.bulunan = {"slot": 1, "meta": {"err": None}}
    await y.mutabakat()
    ok(durum(i1) == "tamam", "durum ucu None + işlem zincirde (meta hatasız) -> tamam (önce sonsuza dek belirsiz)")
    i2 = ekle()
    rpc.bulunan = {"slot": 1, "meta": {"err": {"InstructionError": [0, "x"]}}}
    await y.mutabakat()
    ok(durum(i2) == "basarisiz", "zincirde hatalı işlem -> başarısız")
    i3 = ekle()
    rpc.bulunan = {"slot": 1}                            # meta okunamadı: eski temkinli davranış
    await y.mutabakat()
    ok(durum(i3) == "belirsiz", "meta yoksa sonuçlandırılmaz")
    db.kapat()
    src = kaynak("etre2/zincir/yurutucu.py")
    ok("set_compute_unit_price(self.BASIT_CU_FIYAT)" in src and "self.ucusta.add(iid)          # 19 Kas" in src,
       "basit işlem öncelik ücreti + uçuşta kaydı")


# ------------------------------------------------------------------ 3) kaldıraç çekimi gönderim öncesi kilit
def kal_cekim_testi():
    import test_17kas_kal_cekim as T
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, 10600.0)
        m.ayar.ayarla({"anahtar.ana_cuzdan_evm": T.EVM}, "test")
        cid = m.kasa.cekim_iste("kaldirac", 50.0, "x")
        gorulen = {}

        class KilitBorsa(T.Borsa):
            async def cek(self, hedef, usd):
                gorulen["durum"] = m.db.one("SELECT durum FROM cekim WHERE id=?", (cid,))["durum"]
                return await super().cek(hedef, usd)

        m.borsa = KilitBorsa()
        r = asyncio.run(KC.isle(m, dict(m.db.one("SELECT * FROM cekim WHERE id=?", (cid,)))))
        ok(r == "gonderildi" and gorulen.get("durum") == "gonderiliyor", f"gönderim sırasında talep kilitli ({gorulen})")
        ok(cid not in [x["id"] for x in m.kasa.bekleyen_cekimler()], "gönderilen talep bekleyenlerde yok")
        # kesin ret: kilit geri alınır, talep yeniden denenebilir
        cid2 = m.kasa.cekim_iste("kaldirac", 20.0, "x")
        m.borsa.hata = RuntimeError("HL borsa: ret")
        asyncio.run(KC.isle(m, dict(m.db.one("SELECT * FROM cekim WHERE id=?", (cid2,)))))
        ok(m.db.one("SELECT durum FROM cekim WHERE id=?", (cid2,))["durum"] == "bekliyor", "kesin rette kilit geri alınır")
        # süreç gönderim anında kesildi (kilit 'gonderiliyor' kaldı) -> bekleyenlere girmez, yeniden gönderilmez
        m.db.x("UPDATE cekim SET durum='gonderiliyor' WHERE id=?", (cid2,))
        ok(cid2 not in [x["id"] for x in m.kasa.bekleyen_cekimler()], "kesintide kalan kilitli talep yeniden gönderilmez")
        m.db.kapat()


# ------------------------------------------------------------------ 4) panel ayar ucu
async def ayar_testi():
    yapilan = []
    s = object.__new__(SV.Sunucu)
    s.m = SimpleNamespace(ayar_komutu=lambda g, b: yapilan.append(g) or {"durum": "uygulandi"})

    async def govde(_):
        return s._g

    s._govde = govde
    for g, kod, ad in (({"telegram.yonetici": [1]}, 400, "telegram.* panelden değişmez"),
                       ({"genel.nabiz_url": "http://x"}, 400, "nabız adresi panelden değişmez"),
                       ({"spot.sender_bahsis_lamport": 5_000_000}, 400, "bahşiş üst sınırı"),
                       ({"spot.kasa_pct": "yazi"}, 400, "sayı olmayan değer"),
                       ({"spot.sender_bahsis_lamport": 15000}, 200, "sınır içi bahşiş kabul")):
        s._g = g
        r = await SV.Sunucu.ayar(s, None)
        ok(r.status == kod, f"{ad} ({r.status})")
    ok(yapilan == [{"spot.sender_bahsis_lamport": 15000}], "yalnız geçerli ayar uygulandı")


def kaynak_testleri():
    bot = kaynak("etre2/telegram/bot.py")
    ok("LIMIT {BULTEN_N}" in bot and "yedek_metin=False" in bot, "bülten en çok 10 olay + çift mesaj yok")
    sv = kaynak("etre2/sunucu.py")
    ok("_yedek_kodu" in sv and "compare_digest" in sv, "anahtar gösterimi Telegram koduyla")
    ok('eski or self.m.ayar.get("genel.mod_kaldirac") == "gercek"' in sv, "ilk EVM adresinde de 12 sa bekleme")
    js = kaynak("etre2/web/terminal.js")
    ok("spotOlcek()" in js and "v.giris * 0.7" not in js, "grafik stop seviyesi canlı kuraldan")
    ok("/api/durum?seri=" in js, "seri deltası gönderiliyor")
    ok("ix_olay_tg_tur" in kaynak("etre2/db.py"), "olay (tg, tur, id) indeksi")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        asyncio.run(rpc_testi())
        asyncio.run(mutabakat_testi(Path(td)))
    kal_cekim_testi()
    asyncio.run(ayar_testi())
    kaynak_testleri()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
