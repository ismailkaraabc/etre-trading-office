"""Spot lab fiyatsız açılış (29 Eki): DEX fiyatı yoksa Jupiter teklifiyle girilir; teklif de yoksa ':fiyatsiz:gec'.
Eskiden trader'ın fiyatından sıfır kaymayla açılıyordu (snipe kârı kopyalanmış sayılıyordu)."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.spot import lab as LAB  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402

KALAN = []
GECEN = 0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# eski gölgeler ('fk' yok): lik NULL = fiyatsız; lik 0/sayı = DEX fiyatı vardı
ok(LAB._fiyatsiz({"lik": None}), "eski: lik NULL fiyatsız")
ok(not LAB._fiyatsiz({"lik": 0.0}) and not LAB._fiyatsiz({"lik": 25000.0}), "eski: lik sayı -> fiyatlı")
ok(not LAB._fiyatsiz({}), "lik anahtarı hiç yok -> dokunma")
ok(LAB._fiyatsiz({"fk": "yok", "lik": None}) and not LAB._fiyatsiz({"fk": "jup", "lik": None}), "yeni: fk karar verir")


class DB:
    def __init__(self):
        self.ekli = []
        self.lab = []

    def val(self, *a, **k):
        return 0

    def ekle(self, tablo, d):
        self.ekli.append(d)
        return len(self.ekli)

    def x(self, sql, p=()):
        if sql.startswith("INSERT OR REPLACE INTO lab_sonuc"):
            self.lab.append(p)

    def q(self, *a, **k):
        return []

    def guncelle(self, *a, **k):
        pass


class Fiyat:
    bilgi = {}

    async def dex(self, mintler):
        return {}

    def sol_usd_hizli(self):
        return 200.0


class Dolum:
    def lab_maliyet(self, lik):
        return 0.0

    def lab_maliyet_kopya(self, lik):
        return 0.0


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB()
        self.fiyat = Fiyat()
        self.dolum = Dolum()
        self.gorev = None

    def kadro_lab_sonuc(self, *a):
        pass


def yeni_lab(m, teklif):
    lab = SpotLab.__new__(SpotLab)
    lab.m = m
    lab.say = {"acilan": 0, "kapanan": 0, "bosluk": 0, "fiyatsiz": 0, "gec": 0}
    lab._kopya_bekleyen = {}
    lab._teklif_bekleyen = {}

    async def _teklif(mint):
        return teklif
    lab._teklif = _teklif
    return lab


import time  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    s = {"id": 7, "varlik": "MINT", "usd": 500.0, "fiyat_usd": 1.0, "ts": time.time() - 3, "kaynak": "zincir-ws"}
    t = {"id": 1, "durum": "izleniyor"}

    # teklif var: trader'dan %6 pahalı -> giriş teklif fiyatı, fk jup, kopya kolu aynı tekliften
    m = M(td)
    lab = yeni_lab(m, (1.06, 0.5))
    asyncio.run(lab._ac(s, t))
    p = m.db.ekli[-1]
    ok(abs(p["giris_fiyat"] - 1.06) < 1e-12 and p["durum_json"]["fk"] == "jup", "teklifle fiyatlandı (sıfır kayma değil)")
    ok(abs(p["kayma_pct"] - 0.06) < 1e-9 and p["durum_json"]["bant"] == 0, "kayma ve bant teklife göre")
    ok(1 in lab._kopya_bekleyen and lab._kopya_bekleyen[1]["kn"] == "bant_ust", "kopya kolu aynı teklifi kullandı")

    # teklif yok: trader fiyatıyla açılır ama fk 'yok' -> sonuç ':fiyatsiz:gec'
    m = M(td)
    lab = yeni_lab(m, None)
    asyncio.run(lab._ac(s, t))
    p = m.db.ekli[-1]
    ok(p["durum_json"]["fk"] == "yok" and lab.say["fiyatsiz"] == 1, "teklif yok -> fiyatsız işaretli")
    dj = p["durum_json"]
    for k in dj["kollar"]:
        D = KR.Durum()
        D.bitti, D.sonuc, D.kalan = True, 0.5, 0.0
        dj["kollar"][k] = D.js()
    lab._kaydet({"id": 1, "acilis_ts": time.time(), "trader_id": 1, "giris_fiyat": 1.0}, dj, 1.5, 1.5)
    ok(m.db.lab and all(r[3].endswith(":fiyatsiz:gec") for r in m.db.lab), "fiyatsız gölgenin bütün kolları ':fiyatsiz:gec'")

    # görevli yol: teklif beklerken trader satarsa gölge açılmaz
    m = M(td)
    lab = yeni_lab(m, (1.0, 0.1))
    gorevler = []

    class G:
        def baslat(self, coro, ad=""):
            gorevler.append(coro)
    m.gorev = G()
    asyncio.run(lab._ac(s, t))
    ok(not m.db.ekli and (1, "MINT") in lab._teklif_bekleyen, "teklif ayrı görevde: sinyal işleyici beklemez")
    lab._ayna({"varlik": "MINT", "yon": "sell"}, t)
    asyncio.run(gorevler[0])
    ok(not m.db.ekli and not lab._teklif_bekleyen and lab.say.get("teklif_once_satis") == 1, "teklif öncesi satış: açılmaz")

    # görevli yol, satış yok: açılır
    m = M(td)
    lab = yeni_lab(m, (1.01, 0.1))
    gorevler.clear()
    m.gorev = G()
    asyncio.run(lab._ac(s, t))
    asyncio.run(gorevler[0])
    ok(len(m.db.ekli) == 1 and m.db.ekli[0]["durum_json"]["fk"] == "jup", "görevli yol: teklif sonrası açıldı")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
