"""3 Ara: Kayit.liste() taraf+durum kovalarından okur, kimlikle() dizinden bulur (önceden her çağrı 33 bin satırlık önbelleği
tarıyordu). Sonuç eski taramayla AYNI olmalı: içerik, id sırası, durum değişince kova değişimi, yenile() / yenile_tek().
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_3ara_kayit_dizin.py"""
from __future__ import annotations

import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.db import DB, SEMA  # noqa: E402
from etre2.trader import IZLENIR, Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def eski(K, taraf, durumlar=None):
    out = [r for (t, _), r in list(K._onbellek.items()) if t == taraf]
    if durumlar:
        out = [r for r in out if r["durum"] in durumlar]
    return out


def ayni(K, ad):
    for taraf in ("spot", "kaldirac"):
        for d in (None, ("oda",), ("oda", "deneme"), IZLENIR, ("cikarildi",), ("yok",)):
            a, b = K.liste(taraf, d), sorted(eski(K, taraf, d), key=lambda r: r["id"])
            if [r["id"] for r in a] != [r["id"] for r in b] or any(x is not y for x, y in zip(a, b)):
                ok(False, f"{ad}: {taraf} {d}")
                return
    ok(True, ad)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    db = DB(Path(td) / "t.db", SEMA)
    K = Kayit(db)
    ok(K.liste("spot") == [] and K.kimlikle("kaldirac", "0xa") is None, "boş kayıt")
    rnd = random.Random(3)
    ts = []
    for i in range(120):
        taraf = "spot" if i % 3 else "kaldirac"
        ts.append(K.ekle(taraf, f"k{i}", f"ad{i}" if i % 2 else None, None, "test"))
    ayni(K, "ekleme sonrası liste eski taramayla aynı")
    ok(eski(K, "spot") == K.liste("spot"), "süzgeçsiz liste: sıra da aynı (id sırası)")
    for _ in range(300):
        t = rnd.choice(ts)
        K.durum(t["id"], rnd.choice(("izleniyor", "aday", "oda", "deneme", "elendi", "cikarildi")), "test", olay=False)
    ayni(K, "300 durum değişiminden sonra aynı")
    ok(sum(len(v) for v in K._kova.values()) == len(K._onbellek) == 120, "her trader tam bir kovada")
    t = ts[0]
    ok(K.kimlikle("kaldirac", "k0")["id"] == t["id"] and K.kimlikle("spot", "k0") is None, "kimlikle: taraf ayrımı")
    ok(K.kimlikle("kaldirac", "K0") is None, "kimlikle: tam eşleşme (eski taramadaki == ile aynı)")
    db.x("UPDATE trader SET durum='yasakli' WHERE id=?", (t["id"],))
    K.yenile_tek(t["id"])
    ok([r["id"] for r in K.liste("kaldirac", ("yasakli",))] == [t["id"]], "yenile_tek: kova güncellendi")
    ayni(K, "yenile_tek sonrası aynı")
    db.x("UPDATE trader SET durum='oda' WHERE id=?", (ts[5]["id"],))
    K.yenile()
    ok(K.get(ts[5]["id"])["durum"] == "oda" and ts[5]["id"] in [r["id"] for r in K.liste(ts[5]["taraf"], ("oda",))], "yenile: kovalar baştan")
    ayni(K, "yenile sonrası aynı")
    yeni = K.ekle("spot", "k5", None, "CUZ", "test")          # var olan kayıt: çift satır olmaz
    ok(len(K.liste("spot")) + len(K.liste("kaldirac")) == 120 and yeni["id"] == ts[5]["id"], "var olanı eklemek kovayı çoğaltmaz")

# --- 3 Ara: bozuk clearinghouseState yanıtı "trader her şeyi kapattı" sayılmaz
import asyncio  # noqa: E402

from etre2.hl.api import durum_gecerli  # noqa: E402
from etre2.hl.izle import KaldiracIzleyici  # noqa: E402

ok(durum_gecerli({"assetPositions": [], "marginSummary": {}}), "boş ama sağlam hesap durumu geçerli")
ok(not any(durum_gecerli(x) for x in (None, {}, [], "hata", {"assetPositions": None}, {"marginSummary": {}})), "bozuk yanıtlar geçersiz")


class _HL:
    def __init__(self):
        self.y = None
        self.mids = {}

    async def durum(self, a, ek=0):
        return self.y


class _A:
    def get(self, k, v=None):
        return v


olaylar = []


async def _emit(e):
    olaylar.append(e)


async def _dene():
    hl = _HL()
    iz = KaldiracIzleyici(_A(), hl, _emit)
    dolu = {"assetPositions": [{"position": {"coin": "BTC", "szi": "1", "entryPx": "100", "positionValue": "100",
                                              "leverage": {"value": 2}}}], "marginSummary": {"accountValue": "1000"}}
    hl.y = dolu
    await iz._oku("0xa", "poll")
    hl.y = {}
    await iz._oku("0xa", "poll")
    ok("BTC" in iz.durum["0xa"] and not olaylar, "bozuk yanıt: eski durum korundu, kapanış olayı üretilmedi")
    hl.y = dolu
    await iz._oku("0xa", "poll")
    ok(not olaylar, "sonraki sağlam okuma: duran pozisyon yeni açılış sayılmadı")
    hl.y = {"assetPositions": [], "marginSummary": {"accountValue": "1000"}}
    await iz._oku("0xa", "poll")
    ok(len(olaylar) == 1 and olaylar[0]["eylem"] == "close", "gerçek boş hesap: kapanış olayı üretildi")

asyncio.run(_dene())

print(f"{GECEN} geçti, {len(KALAN)} kaldı")
sys.exit(1 if KALAN else 0)
