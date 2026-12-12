"""17 Kas: gerçek kaldıraç çekimi (Hyperliquid -> Arbitrum USDC). Ağ yok; sahte borsa / HL.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_17kas_kal_cekim.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import kal_cekim as KC  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.hl.borsa import BelirsizYanit  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402

GECEN, KALAN = 0, []
EVM = "0x" + "ab" * 20
BOT = "0x" + "cd" * 20


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Fiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class Borsa:
    def __init__(self):
        self.giden, self.hata = [], None

    async def cek(self, hedef, usd):
        if self.hata:
            raise self.hata
        self.giden.append((hedef, usd))
        return {"status": "ok"}


class HL:
    def __init__(self):
        self.cekilebilir = 10500.0

    async def durum(self, adres):
        return {"withdrawable": str(self.cekilebilir)}


class Cuzdan:
    adres = BOT


class M:
    def __init__(self, td, toplam):
        self.ayar = Ayar(Path(td) / "s.json")
        self.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "test")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kasa = Kasa(self.ayar, self.db, Fiyat())
        self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=toplam / 100, usd=toplam,
                                          mod="gercek", notlar="t"))
        self.kasa.zincir_bakiye["kaldirac"] = toplam
        self.borsa, self.hl, self.kal_cuzdan = Borsa(), HL(), Cuzdan()


def talep(m, cid):
    return dict(m.db.one("SELECT * FROM cekim WHERE id=?", (cid,)))


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td, 10600.0)
        try:
            m.kasa.cekim_iste("kaldirac", None, "x", hepsi_fazla=True)
            ok(False, "adres yokken talep reddedilmeli")
        except ValueError as e:
            ok("Arbitrum" in str(e), "adres yokken anlaşılır ret")
        m.ayar.ayarla({"anahtar.ana_cuzdan_evm": EVM}, "test")
        ok(KC.gecerli_evm(EVM) and not KC.gecerli_evm("0x12") and not KC.gecerli_evm("Abcd12345"), "EVM adres denetimi")
        cid = m.kasa.cekim_iste("kaldirac", None, "x", hepsi_fazla=True)
        c = talep(m, cid)
        ok(abs(c["istenen_sol"] - 600.0) < 1e-6 and c["hedef"] == EVM, f"fazla para = 10.600 − 10.000 = 600 $ ({c['istenen_sol']})")

        # 12 sa adres beklemesi
        m.db.meta_yaz("ana_cuzdan_evm_degisti", time.time() - 3600)
        r = asyncio.run(KC.isle(m, talep(m, cid)))
        ok(r == "bekliyor" and not m.borsa.giden, "adres yeni değişti: 12 sa beklenir, gönderilmez")
        m.db.meta_yaz("ana_cuzdan_evm_degisti", 0)

        # uçuşta kaldıraç emri varken gönderilmez
        pid = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=1, varlik="X", sembol="X", yon="long",
                                        durum="aciliyor", acilis_ts=time.time(), gercek=1))
        ok(asyncio.run(KC.isle(m, talep(m, cid))) == "bekliyor" and not m.borsa.giden, "uçuşta emir varken çekim yok")
        m.db.guncelle("pozisyon", pid, {"durum": "iptal"})

        # gönderim: fazla (600) ve çekilebilir − tampon sınırında; kasa hareketi YAZILMAZ (HL defteri yazar)
        hareket0 = m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE tur='cekim'", (), 0)
        r = asyncio.run(KC.isle(m, talep(m, cid)))
        c = talep(m, cid)
        ok(r == "gonderildi" and m.borsa.giden == [(EVM, 600.0)], f"600 $ Arbitrum adresine gönderildi ({m.borsa.giden})")
        ok(c["durum"] == "tamam" and abs(c["gonderilen_sol"] - 600) < 1e-6, "talep tamam")
        ok(m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE tur='cekim'", (), 0) == hareket0,
           "kasa hareketi burada yazılmaz (çift sayım yok)")

        # çekilebilir az: tampon kadar bırakılır
        m.borsa.giden.clear()
        cid2 = m.kasa.cekim_iste("kaldirac", None, "x", hepsi_fazla=True)
        m.hl.cekilebilir = 300.0                      # tampon = 2 × 10.000 × 0,5 / 10 = 1.000 $ > 300 -> gönderilmez
        ok(asyncio.run(KC.isle(m, talep(m, cid2))) == "bekliyor" and not m.borsa.giden, "teminat tamponu korunur")

        # elle tutar (fazla değil): tampon yok, çekilebilir kadar
        cid3 = m.kasa.cekim_iste("kaldirac", 50.0, "x")
        ok(asyncio.run(KC.isle(m, talep(m, cid3))) == "gonderildi" and m.borsa.giden[-1] == (EVM, 50.0), "elle 50 $ çekim")

        # kesin ret: not, yeniden denenebilir (durum değişmez)
        cid4 = m.kasa.cekim_iste("kaldirac", 20.0, "x")
        m.borsa.hata = RuntimeError("HL borsa: yetersiz bakiye")
        r = asyncio.run(KC.isle(m, talep(m, cid4)))
        ok(r == "hata" and talep(m, cid4)["durum"] == "bekliyor" and "reddetti" in talep(m, cid4)["notlar"], "kesin ret notlanır")

        # belirsiz yanıt: talep 'belirsiz', bekleyenlerden çıkar -> ASLA yeniden gönderilmez
        m.borsa.hata = BelirsizYanit("HL borsa HTTP 502")
        r = asyncio.run(KC.isle(m, talep(m, cid4)))
        ok(r == "belirsiz" and talep(m, cid4)["durum"] == "belirsiz", "belirsiz yanıt -> talep belirsiz")
        ok(cid4 not in [x["id"] for x in m.kasa.bekleyen_cekimler()], "belirsiz talep yeniden işlenmez")

        try:
            m.kasa.cekim_iste("kaldirac", 2.0, "x")
            ok(False, "5 $ altı reddedilmeli")
        except ValueError:
            ok(True, "5 $ altı çekim reddedilir")
        m.db.kapat()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td, 9000.0)
        m.ayar.ayarla({"anahtar.ana_cuzdan_evm": EVM}, "test")
        try:
            m.kasa.cekim_iste("kaldirac", None, "x", hepsi_fazla=True)
            ok(False, "tavan altında fazla yok")
        except ValueError as e:
            ok("tavan" in str(e), "kasa 10.000 $ altındaysa fazla para talebi reddedilir")
        m.db.kapat()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
