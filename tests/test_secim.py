"""6 Kas: kaldıraç seçimli kopya — tur çıkarma, trader seçimi, giriş sınırları, ayna kapanış, stop muafiyeti."""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kaldirac.secim import Secim, turlar, uygun_trader  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

S = {"ok": 0, "hata": 0}
H = 3_600_000


def ok(k, ad):
    S["ok" if k else "hata"] += 1
    if not k:
        print("BAŞARISIZ:", ad)


class HL:
    def __init__(self):
        self.px = {}

    async def mid(self, coin):
        return self.px.get(coin, 100.0)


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
        self.kal_secim = Secim(self)

    def kadro_sonuc(self, *a):
        pass


def olay(coin, yon, eylem="open", kaldirac=10, once=0.0, sonra=1.0):
    return {"eylem": eylem, "coin": coin, "yon": yon, "ts": time.time(), "giris": 100.0, "px": 100.0, "kaldirac": kaldirac,
            "once": once, "sonra": sonra}


async def main():
    d = [(1 * H, 1, "ARB", 100.0, 2.0, "B", 0.0), (2 * H, 2, "ARB", 104.0, 1.0, "A", 2.0), (3 * H, 3, "ARB", 106.0, 1.0, "A", 1.0),
         (4 * H, 4, "OP", 50.0, 1.0, "A", 3.0),                                      # ortasından yakalanan tur sayılmaz
         (5 * H, 5, "OP", 50.0, 1.0, "A", 0.0), (6 * H, 6, "OP", 45.0, 1.0, "B", -1.0)]
    T = turlar(d)
    ok(len(T) == 2, f"iki tur ({len(T)})")
    a = next(x for x in T if x["c"] == "ARB")
    ok(abs(a["r"] - (0.05 - 0.0011 - 0.0000125 * 2)) < 1e-6 and a["h"] == 2, f"ağırlıklı çıkış ({a})")
    o = next(x for x in T if x["c"] == "OP")
    ok(o["r"] > 0.08, f"short kâr ({o})")
    iyi = [{"h": 3, "r": 0.02}] * 5
    ok(uygun_trader(iyi, 5, 0.25, 0.005), "iyi trader")
    ok(not uygun_trader(iyi[:4], 5, 0.25, 0.005), "az işlem")
    ok(not uygun_trader([{"h": 0.1, "r": 0.02}] * 5, 5, 0.25, 0.005), "scalper")
    ok(not uygun_trader([{"h": 3, "r": 0.001}] * 5, 5, 0.25, 0.005), "getiri düşük")
    ok(not uygun_trader([{"h": 3, "r": 1.0}] + [{"h": 3, "r": -0.03}] * 4, 5, 0.25, 0.005), "tek uç işlem seçtirmez")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2.0, usd=200.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.secim_ana": True, "kaldirac.trader_kopya": False, "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99, "boyut.trader_maks_oran": 1.0}, "test")
        m.kayit.ekle("kaldirac", "0xaaa", "a", None, "hl")
        t = m.kayit.liste("kaldirac")[0]
        kotu = {**t, "id": t["id"], "kimlik": "0xbbb"}
        coinler = [f"C{i}" for i in range(14)]
        m.kal_secim.secilen, m.kal_secim.coinler = {"0xaaa"}, set(coinler) - {"C13"}
        await m.kal_masa.olay(olay("C0", "long"), kotu, 0)
        ok(not m.kal_masa.acik(), "seçilmemiş trader kopyalanmaz")
        await m.kal_masa.olay(olay("C13", "long"), t, 0)
        ok(not m.kal_masa.acik(), "liste dışı coin kopyalanmaz")
        # 11 Kas: küçük trader işlemi / küçük hesap kopyalanmaz (varsayılan 250 $ / 1.000 $)
        await m.kal_masa.olay(olay("C0", "long"), t, 0)                      # 1 × 100 $ = 100 $ < 250 $
        ok(not m.kal_masa.acik(), "küçük trader işlemi (100 $) kopyalanmaz")
        await m.kal_masa.olay({**olay("C0", "long", sonra=5.0), "hesap": 58.0}, t, 0)
        ok(not m.kal_masa.acik(), "küçük hesaplı trader (58 $) kopyalanmaz")
        # 12 Kas: aşırı yüklenmiş açılış (pozisyon ≥ hesabın 1,5 katı) kopyalanmaz; altı ve hesabı bilinmeyen kopyalanır
        await m.kal_masa.olay({**olay("C0", "long", sonra=30.0), "hesap": 2000.0}, t, 0)      # 3.000 $ / 2.000 $ = 1,5x
        ok(not m.kal_masa.acik(), "aşırı inanç (1,5x) kopyalanmaz")
        ok(m.ayar.get("kaldirac.secim_maks_inanc") == 1.5, "secim_maks_inanc varsayılanı 1,5")
        await m.kal_masa.olay({**olay("C12", "short", sonra=-29.0), "hesap": 2000.0}, t, 0)   # 2.900 $ / 2.000 $ = 1,45x
        ok(len(m.kal_masa.acik()) == 1, "inanç 1,45x kopyalanır")
        await m.kal_masa.olay(olay("C12", "short", eylem="close", once=-29.0, sonra=0.0), t, 0)
        ok(not m.kal_masa.acik(), "deneme pozisyonu kapandı")
        m.kal_masa.cikis_ts.clear()
        m.ayar.ayarla({"kaldirac.secim_min_trader_usd": 0.0, "kaldirac.secim_min_hesap_usd": 0.0}, "test")
        await m.kal_masa.olay(olay("C0", "long", kaldirac=10), t, 0)
        p = m.kal_masa.acik()[0]
        ok(p["kaldirac"] == 2 and abs(p["notional"] - 20) < 1 and abs(p["maliyet"] - 10) < 1, f"kasa/10 büyüklük, 2x ({p['notional']}, {p['kaldirac']})")
        await m.kal_masa.olay(olay("C0", "long"), t, 0)
        ok(len(m.kal_masa.acik()) == 1, "coin başına tek işlem")
        # 12 Kas: kaldıraç 5x olunca teminat aynı kalır (kasa/20), pozisyon değeri teminat × kaldıraç olur; trader 3x ise 3x
        m.ayar.ayarla({"kaldirac.secim_kaldirac": 5.0}, "test")
        await m.kal_masa.olay(olay("C12", "short", kaldirac=10, sonra=-1.0), t, 0)
        p5 = next(x for x in m.kal_masa.acik() if x["varlik"] == "C12")
        ok(p5["kaldirac"] == 5 and abs(p5["maliyet"] - 10) < 1 and abs(p5["notional"] - 50) < 3, f"5x: teminat ~10, pozisyon ~50 ({p5['maliyet']:.1f}, {p5['notional']:.1f})")
        await m.kal_masa.olay(olay("C12", "short", eylem="close", once=-1.0, sonra=0.0), t, 0)
        m.kal_masa.cikis_ts.clear()
        await m.kal_masa.olay(olay("C12", "short", kaldirac=3, sonra=-1.0), t, 0)
        p3 = next(x for x in m.kal_masa.acik() if x["varlik"] == "C12")
        ok(p3["kaldirac"] == 3 and abs(p3["notional"] - 30) < 2, f"trader 3x ise 3x kopyalanır ({p3['kaldirac']}, {p3['notional']:.1f})")
        await m.kal_masa.olay(olay("C12", "short", eylem="close", once=-1.0, sonra=0.0), t, 0)
        m.kal_masa.cikis_ts.clear()
        # 13 Kas: kaldıraç coin'in HL en yüksek kaldıracının 1 altında (SOPH 3x/maks 3 likidasyonu) -> maks 3: 2x, maks 5: 4x
        ok(m.ayar.get("kaldirac.maks_alti") == 1.0, "maks_alti varsayılanı 1")
        for maks, bek in ((3, 2), (5, 4), (1, 1)):
            m.hl_meta["C12"] = {"maks_kaldirac": maks}
            await m.kal_masa.olay(olay("C12", "short", kaldirac=10, sonra=-1.0), t, 0)
            pm = next(x for x in m.kal_masa.acik() if x["varlik"] == "C12")
            liq_mesafe = abs(pm["likidasyon"] / pm["giris_fiyat"] - 1)
            ok(pm["kaldirac"] == bek and abs(pm["maliyet"] - 10) < 1.5, f"coin maks {maks}x -> {bek}x, teminat aynı ({pm['kaldirac']}, {pm['maliyet']:.1f}, lik %{liq_mesafe*100:.0f})")
            await m.kal_masa.olay(olay("C12", "short", eylem="close", once=-1.0, sonra=0.0), t, 0)
            m.kal_masa.cikis_ts.clear()
        m.ayar.ayarla({"kaldirac.maks_alti": 0.0}, "test")
        m.hl_meta["C12"] = {"maks_kaldirac": 3}
        await m.kal_masa.olay(olay("C12", "short", kaldirac=10, sonra=-1.0), t, 0)
        ok(next(x for x in m.kal_masa.acik() if x["varlik"] == "C12")["kaldirac"] == 3, "maks_alti 0 = eski davranış (3x/maks 3)")
        await m.kal_masa.olay(olay("C12", "short", eylem="close", once=-1.0, sonra=0.0), t, 0)
        m.kal_masa.cikis_ts.clear()
        m.ayar.ayarla({"kaldirac.maks_alti": 1.0}, "test")
        m.hl_meta.pop("C12")
        # 12 Kas 22:10: teminat payı ayarlanır (kasanın %75'i teminatta, %25'i boşta) -> pozisyon başı teminat kasa × 0,75 / 10
        m.ayar.ayarla({"kaldirac.secim_marj_oran": 0.75}, "test")
        await m.kal_masa.olay(olay("C12", "short", kaldirac=10, sonra=-1.0), t, 0)
        p75 = next(x for x in m.kal_masa.acik() if x["varlik"] == "C12")
        ok(abs(p75["maliyet"] - 15) < 1.5 and abs(p75["notional"] - 75) < 6, f"%75 teminat payı: teminat ~15, pozisyon ~75 ({p75['maliyet']:.1f}, {p75['notional']:.1f})")
        await m.kal_masa.olay(olay("C12", "short", eylem="close", once=-1.0, sonra=0.0), t, 0)
        m.kal_masa.cikis_ts.clear()
        m.ayar.ayarla({"kaldirac.secim_kaldirac": 2.0, "kaldirac.secim_marj_oran": 0.5}, "test")
        for c in coinler[1:5]:
            await m.kal_masa.olay(olay(c, "long"), t, 0)
        ok(len(m.kal_masa.acik()) == 4, f"net sınır: 5. long açılmaz ({len(m.kal_masa.acik())})")
        for c in coinler[5:12]:
            await m.kal_masa.olay(olay(c, "short"), t, 0)
        ok(len(m.kal_masa.acik()) == 10, f"en çok 10 işlem ({len(m.kal_masa.acik())})")
        m.db.x("UPDATE pozisyon SET son_fiyat=?, acilis_ts=acilis_ts-3600", (1.0,))
        # 13 Kas: seçimli kopyada fiyat bazlı stop (secim_stop_fiyat_pct 10): %8 aleyhe kalır, %20 aleyhe 'stop' ile kapanır
        m.hl.px["C0"] = 92.0
        await m.kal_masa.izle()
        ok(len(m.kal_masa.acik()) == 10, "fiyat %8 aleyhe: stop yok")
        m.ayar.ayarla({"kaldirac.secim_stop_fiyat_pct": 0.0}, "test")
        m.hl.px["C0"] = 80.0
        await m.kal_masa.izle()
        ok(len(m.kal_masa.acik()) == 10, "secim_stop_fiyat_pct 0: −%40 teminat zararında stop yok (eski davranış)")
        m.ayar.ayarla({"kaldirac.secim_stop_fiyat_pct": 10.0}, "test")
        await m.kal_masa.izle()
        ok(m.db.val("SELECT cikis_neden FROM pozisyon WHERE varlik='C0' AND durum='kapali' ORDER BY id DESC") == "stop"
           and len(m.kal_masa.acik()) == 9, "fiyat %20 aleyhe: stop ile kapanır")
        m.hl.px["C0"] = 100.0
        m.kal_masa.cikis_ts.clear()
        await m.kal_masa.olay(olay("C0", "long"), t, 0)
        ok(len(m.kal_masa.acik()) == 10, "stop sonrası yeni açılış")
        boy = m.db.val("SELECT kalan FROM pozisyon WHERE varlik='C0' AND durum='acik'")
        await m.kal_masa.olay(olay("C0", "long", eylem="increase", once=1.0, sonra=2.0), t, 0)
        ok(m.db.val("SELECT kalan FROM pozisyon WHERE varlik='C0' AND durum='acik'") == boy, "ekleme kopyalanmaz")
        await m.kal_masa.olay(olay("C0", "long", eylem="close", once=1.0, sonra=0.0), t, 0)
        ok(m.db.val("SELECT cikis_neden FROM pozisyon WHERE varlik='C0' ORDER BY id DESC") == "trader_kapatti" and len(m.kal_masa.acik()) == 9, "trader kapatınca kapanır")
        m.db.x("UPDATE pozisyon SET acilis_ts=acilis_ts-170*3600 WHERE varlik='C1'")
        await m.kal_masa.izle()
        ok(m.db.val("SELECT cikis_neden FROM pozisyon WHERE varlik='C1'") == "maks_sure", "7 gün sınırı")
    print(f"{S['ok']} geçti, {S['hata']} başarısız")
    return S["hata"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(asyncio.run(main()))
