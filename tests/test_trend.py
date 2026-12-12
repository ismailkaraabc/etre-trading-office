"""5 Kas: kaldıraç trend modu — yön hesabı, hedefe eşitleme, teminat boyu, stop/süre kurallarından muafiyet."""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kaldirac.trend import SAAT_MS, Trend, yon_hesapla  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.kurallar import Durum  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

S = {"ok": 0, "hata": 0}


def ok(k, ad):
    S["ok" if k else "hata"] += 1
    if not k:
        print("BAŞARISIZ:", ad)


SIMDI = 40 * 24 * SAAT_MS


def mum(gun_once, c):
    return {"t": SIMDI - gun_once * 24 * SAAT_MS, "c": c}


class HL:
    def __init__(self):
        self.px = {"BTC": 100.0, "ETH": 100.0}
        self.mum = {}

    async def mid(self, coin):
        return self.px.get(coin)

    async def mumlar(self, coin, aralik, bas, son, ek=0):
        now = int(time.time() * 1000)
        return [{"t": now - g * 24 * SAAT_MS, "c": c} for g, c in self.mum[coin]]


class Fiyat:
    def sol_usd_hizli(self):
        return 100.0

    async def sol_usd(self):
        return 100.0


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "settings.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = Fiyat()
        self.hl = HL()
        self.hl_meta = {}
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.dolum = Dolum()
        self.kal_masa = KaldiracMasa(self)

    def kadro_sonuc(self, *a):
        pass


async def main():
    ok(yon_hesapla([mum(31, 90), mum(30, 90), mum(14, 90), mum(7, 90)], 100, [7, 14, 30], SIMDI) == "long", "hepsinden yukarı -> long")
    ok(yon_hesapla([mum(30, 90), mum(14, 110), mum(7, 110)], 100, [7, 14, 30], SIMDI) == "short", "2/3 aşağı -> short")
    ok(yon_hesapla([mum(14, 90), mum(7, 90)], 100, [7, 14, 30], SIMDI) is None, "30 gün geçmiş yoksa karar yok")
    K = KR.kaldirac_trend(KR.KaldiracKural(stop=0.3))
    D = Durum(zirve=0.0)
    ok(KR.kaldirac_adim(D, -0.9, 5000, K) == [], "trend: stop / süre kuralı yok")
    ok(KR.kaldirac_adim(Durum(zirve=0.0), 2.0, 5000, K) == [], "trend: ana para / zirve kuralı yok")
    ok(KR.kaldirac_adim(Durum(zirve=0.0), -1.0, 1, K, likide=True)[0][0] == "likidasyon", "trend: likidasyon geçerli")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2.0, usd=200.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.trend_ana": True, "kaldirac.trend_coinler": ["BTC", "ETH"]}, "test")
        t = Trend(m)
        m.hl.mum = {"BTC": [(31, 90), (30, 90), (14, 90), (7, 90)], "ETH": [(31, 120), (30, 120), (14, 120), (7, 120)]}
        await t.tur()
        a = {p["varlik"]: p for p in m.kal_masa.acik()}
        ok(a.get("BTC", {}).get("yon") == "long" and a.get("ETH", {}).get("yon") == "short", f"hedef açıldı ({list(a)})")
        ok(all(json.loads(p["durum_json"]).get("trend") == 1 for p in a.values()), "durum_json trend")
        ok(all(abs(p["maliyet"] - 50.0) < 2 and abs(p["notional"] - 100.0) < 4 and p["trader_id"] == 0 for p in a.values()),
           f"200$ kasa, 2 coin, 2x: 50$ teminat, 100$ büyüklük ({[(p['maliyet'], p['notional']) for p in a.values()]})")
        await t.tur()
        ok(len(m.kal_masa.acik()) == 2, "ikinci tur: yeni pozisyon yok")
        await m.kal_masa.izle()
        ok(len(m.kal_masa.acik()) == 2, "izle: trend pozisyonu uzlaşı süresiyle kapanmaz")
        m.db.x("UPDATE pozisyon SET acilis_ts=acilis_ts-999999")
        await m.kal_masa.izle()
        ok(len(m.kal_masa.acik()) == 2, "izle: 11 gün sonra da açık")
        m.db.meta_yaz("trend_hedef", json.dumps({"gun": "1999-01-01", "yon": {"BTC": "long", "ETH": "short"}}))
        m.hl.mum["BTC"] = [(31, 120), (30, 120), (14, 120), (7, 120)]
        await t.tur()
        a = {p["varlik"]: p for p in m.kal_masa.acik()}
        ok(a["BTC"]["yon"] == "short" and a["ETH"]["yon"] == "short" and len(a) == 2, "yön değişince çevrilir")
        ok(m.db.val("SELECT cikis_neden FROM pozisyon WHERE varlik='BTC' AND durum='kapali'") == "trend_don", "kapanış nedeni")
        m.db.meta_yaz("trend_hedef", json.dumps({"gun": "1999-01-01", "yon": {"BTC": "short", "ETH": "short"}}))
        m.hl.mum["BTC"] = []                    # mum okunamadı: eski hedef korunur
        await t.tur()
        ok({p["varlik"]: p["yon"] for p in m.kal_masa.acik()} == {"BTC": "short", "ETH": "short"}, "mum yoksa eski hedef")
        m.db.kapat() if hasattr(m.db, "kapat") else None
    print(f"{S['ok']} geçti, {S['hata']} başarısız")
    return S["hata"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(asyncio.run(main()))
