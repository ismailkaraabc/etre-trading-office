"""10 Kas genel elden geçirme: sinyal anı özellikleri + giriş süzgeçleri (trader puanı, 12 sa trend), bekçi süzgeç/seçim
karnesi, kaldıraç görme gecikmesi üst sınırı, borsa belirsiz yanıt, altcoin makas tabanı."""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from etre2 import bekci as BK  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.fiyat import Fiyat, _degisim  # noqa: E402
from etre2.hl.borsa import BelirsizYanit, Borsa  # noqa: E402
from etre2.hl.izle import KaldiracIzleyici  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import ALT_MAKAS_BPS, Dolum  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

SOL = 100.0
GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteJup:
    def __init__(self, px):
        self.px = px

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if cikis in self.px:                               # alım: SOL -> token
            return {"outAmount": str(int(ham / 1e9 * SOL / self.px[cikis] * 1e6)), "priceImpactPct": "0.001"}
        return {"outAmount": str(int(ham / 1e6 * self.px[giris] / SOL * 1e9)), "priceImpactPct": "0.001"}

    async def fiyatlar(self, mintler, dusuk=False):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def sol_usd(self):
        return SOL


class MasaFiyat(Fiyat):
    """Gerçek Fiyat (trend/ozellik gerçek kodla) — ağ çağrıları sahte."""

    def __init__(self, db, px):
        super().__init__(db, SahteJup(px), None)
        self.px = px
        self._sol = (time.time(), SOL)

    async def sol_usd(self):
        return SOL

    async def dex(self, mintler):
        now = time.time()
        out = {k: {"fiyat": self.px[k], "likidite": 50000.0, "d6": -0.2, "d24": 0.5, "v24": 123456.0} for k in mintler if k in self.px}
        for k, b in out.items():
            self.bilgi[k] = {**b, "ts": now}
        return out

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return []

    def token(self, mint):
        return {}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.px = {}
        self.fiyat = MasaFiyat(self.db, self.px)
        self.jup = self.fiyat.jup
        self.dolum = Dolum()
        self.dolum.kal.d["alim_basarisiz"] = 0.0
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.spot_masa = SpotMasa(self)

    def kadro_sonuc(self, *a):
        pass


def mum(db, mint, ts, c):
    db.x("INSERT OR REPLACE INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,1)", (mint, int(ts // 60 * 60), c, c, c, c))


def sinyal(m, t, mint, uid, usd):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon="buy", varlik=mint, sembol=mint,
             usd=usd, fiyat_usd=m.px[mint], oran=None, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


def neden(m, s):
    r = m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)) or {}
    return "acildi" if r.get("karar") == "acildi" else r.get("karar_neden")


async def spot():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("spot")
        now = time.time()
        for k in ("YUK", "DUS", "YOK", "PU"):
            m.px[k] = 0.001
        # ---- Fiyat.trend / ozellik
        mum(m.db, "YUK", now - 12 * 3600, 0.0008)          # 12 sa önce 0,0008 -> şimdi 0,001: +%25
        mum(m.db, "YUK", now - 120, 0.001)
        mum(m.db, "DUS", now - 12 * 3600 + 600, 0.002)     # 10 dk toleransla bulunur; 0,002 -> 0,001: −%50
        mum(m.db, "DUS", now - 120, 0.001)
        tr = m.fiyat.trend("YUK")
        ok(tr is not None and abs(tr - 0.25) < 1e-6, f"trend yukarı +%25 ({tr})")
        tr = m.fiyat.trend("DUS")
        ok(tr is not None and abs(tr + 0.5) < 1e-6, f"trend aşağı −%50 ({tr})")
        ok(m.fiyat.trend("YOK") is None, "12 sa önce mum yok -> None")
        mum(m.db, "PU", now - 12 * 3600 + 4 * 3600, 0.002)   # tolerans (%20 = 2,4 sa) dışında: sayılmaz
        ok(m.fiyat.trend("PU") is None, "tolerans dışındaki eski mum sayılmaz")
        # şimdiki fiyat: son 6 dk'da mum yoksa en son okunan fiyat
        m.db.x("DELETE FROM mum WHERE varlik='YUK' AND ts>?", (int(now - 3600),))
        m.fiyat.son["YUK"] = (now, 0.0012)
        tr = m.fiyat.trend("YUK")
        ok(tr is not None and abs(tr - 0.5) < 1e-6, f"taze mum yoksa son okunan fiyat ({tr})")
        m.fiyat.son.pop("YUK")
        mum(m.db, "YUK", now - 120, 0.001)
        await m.fiyat.dex(["YUK"])
        oz = m.fiyat.ozellik("YUK")
        ok(abs(oz.get("m", 0) - 0.25) < 1e-3 and oz.get("d6") == -0.2 and oz.get("v24") == 123456, f"ozellik alanları ({oz})")
        ok(_degisim({"priceChange": {"m5": -0.16, "h6": 5.82}, "volume": {"h24": 10.5}}) == {"d5": -0.0016, "d6": 0.0582, "v24": 10.5},
           "DexScreener değişim alanları orana çevrilir")
        ok(_degisim({}) == {} and _degisim({"priceChange": {"h1": "x"}}) == {}, "eksik/bozuk alan yazılmaz")

        # ---- masa süzgeçleri
        m.ayar.ayarla({"spot.kopya_kaynak": "havuz", "spot.kasa_pct": 8.0, "spot.maks_gidis_donus_pct": 0.0}, "test")
        iyi = m.kayit.ekle("spot", "W1", "iyi", "W1", "test", durum="izleniyor", takip="zincir")
        kotu = m.kayit.ekle("spot", "W2", "kotu", "W2", "test", durum="izleniyor", takip="zincir")
        yeni = m.kayit.ekle("spot", "W3", "yeni", "W3", "test", durum="izleniyor", takip="zincir")
        m.db.x("UPDATE trader SET puan=70 WHERE id=?", (iyi["id"],))
        m.db.x("UPDATE trader SET puan=30 WHERE id=?", (kotu["id"],))
        m.kayit = Kayit(m.db)
        iyi, kotu, yeni = (m.kayit.get(t["id"]) for t in (iyi, kotu, yeni))
        ok(kotu.get("puan") == 30 and yeni.get("puan") is None, "test kurulumu: puanlar")
        # süzgeçler kapalı (kod varsayılanı): düşük puan ve düşen token da açılır
        s = sinyal(m, kotu, "DUS", "k0", 5000.0)
        await m.spot_masa.sinyal(s, kotu, True)
        ok(neden(m, s) == "acildi", f"süzgeç kapalıyken düşük puan + düşen token açılır ({neden(m, s)})")
        p = m.db.one("SELECT * FROM pozisyon WHERE sinyal_id=?", (s["id"],))
        oz = json.loads(p["durum_json"] or "{}").get("oz") or {}
        ok(oz.get("puan") == 30 and abs(oz.get("m", 0) + 0.5) < 1e-3, f"açılan pozisyonda sinyal anı özellikleri saklanır ({oz})")
        await m.spot_masa._sat(p, 1.0, "elle", 0.001, SOL)
        m.spot_masa.cikis_ts.clear()
        m.ayar.ayarla({"spot.kopya_min_puan": 45.0, "spot.trend_suzgec": True}, "test")
        s = sinyal(m, kotu, "YUK", "k1", 5000.0)
        await m.spot_masa.sinyal(s, kotu, True)
        ok(neden(m, s) == "dusuk_puan", f"puan 30 < 45 -> dusuk_puan ({neden(m, s)})")
        s = sinyal(m, iyi, "DUS", "k2", 5000.0)
        await m.spot_masa.sinyal(s, iyi, True)
        ok(neden(m, s) == "dusen_trend", f"12 sa −%50 -> dusen_trend ({neden(m, s)})")
        s = sinyal(m, iyi, "YUK", "k3", 5000.0)
        await m.spot_masa.sinyal(s, iyi, True)
        ok(neden(m, s) == "acildi", f"puan 70 + yükselen token açılır ({neden(m, s)})")
        s = sinyal(m, yeni, "YOK", "k4", 5000.0)
        await m.spot_masa.sinyal(s, yeni, True)
        ok(neden(m, s) == "acildi", f"puanı ve trend ölçümü olmayan geçer ({neden(m, s)})")
        s = sinyal(m, iyi, "PU", "k5", 1000.0)
        await m.spot_masa.sinyal(s, iyi, True)
        ok(neden(m, s) == "kucuk_alim", f"süzgeç kuralın yerine geçmez: küçük alım yine atlanır ({neden(m, s)})")
        ok(not m.spot_masa._oz and not m.spot_masa._kural, "geçici sözlükler boşaltıldı")

        # ---- bekçi süzgeç işlevi
        f = BK.suzgec_fn({"kopya_min_puan": 45.0, "trend_min_pct": 0.0})
        ok(f({}) is None, "özellik kaydı yok -> None")
        ok(f({"oz": {}}) is True and f({"oz": {"puan": 50, "m": 0.1}}) is True, "bilinmeyen / iyi -> geçer")
        ok(f({"oz": {"puan": 44.9}}) is False and f({"oz": {"puan": 80, "m": 0.0}}) is False and f({"oz": {"m": -0.2}}) is False,
           "düşük puan ya da düşen trend -> elenir")
        ok(BK.suzgec_fn({})({"oz": {"puan": 40}}) is False, "ayar kapalıyken aday eşik 45 ile ölçülür")


def karne():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        now = time.time()

        def poz(yon, durum, acilis, kapanis, pnl, giris=10.0, son=10.0, boy=2.0, ucret=0.02):
            db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=1, varlik="XYZ", sembol="XYZ", yon=yon, durum=durum,
                                     acilis_ts=acilis, kapanis_ts=kapanis, pnl=pnl, maliyet=10.0, kaldirac=2.0, notional=20.0,
                                     giris_fiyat=giris, son_fiyat=son, miktar=boy, kalan=boy if durum == "acik" else 0.0,
                                     gelen=0.0, ucret=ucret, funding=0.0, durum_json={"secim": 1}, birim="USD"))
        poz("long", "kapali", now - 3600 * 5, now - 3600 * 4, 0.40)        # +%2 büyüklüğe göre
        poz("short", "kapali", now - 3600 * 3, now - 3600 * 2, -0.20)      # −%1
        poz("long", "acik", now - 3600, None, None, giris=10.0, son=9.0)   # açık: (9−10)×2 − 0,02 = −2,02
        btc = [(now - 3600 * 6 + i * 900, 100.0 + i, 101.0 + i) for i in range(30)]   # her 15 dk +1
        s = BK.secim_karnesi(db.yol, now, btc_mum=btc)
        ok(s["n"] == 2 and s["long"] == 1 and s["short"] == 1, f"kapanış sayıları ({s['n']})")
        ok(abs(s["pnl_usd"] - 0.20) < 1e-9 and abs(s["ham_ort"] - 0.005) < 1e-9, f"defterden net getiri ({s.get('ham_ort')})")
        ok(s["acik"]["n"] == 1 and abs(s["acik"]["pnl_usd"] + 2.02) < 1e-6, f"açık pozisyon piyasa değeriyle ({s['acik']})")
        ok(abs(s["toplam_usd"] - (0.20 - 2.02)) < 1e-6, "toplam = kapanan + açık")
        ok(s["yon"]["long"]["n"] == 1 and abs(s["yon"]["short"]["ort"] + 0.01) < 1e-9, "long / short ayrı")
        ok(s["olculen"] == 2 and s.get("arin_ort") is not None, "BTC'den arındırma ölçüldü")
        ok(not s["bitis"]["dolu"] and not s["bitis"]["kapat"], "bitiş ölçütü dolmadı")
        db.x("UPDATE pozisyon SET acilis_ts=acilis_ts-?", (8 * 86400,))
        db.x("UPDATE pozisyon SET kapanis_ts=kapanis_ts-? WHERE kapanis_ts IS NOT NULL", (8 * 86400,))
        s = BK.secim_karnesi(db.yol, now, btc_mum=[])
        ok(s["bitis"]["dolu"] and s["bitis"]["kapat"], "7 gün doldu ve toplam ≤ 0 -> kapat")
        ok("BİTİŞ ÖLÇÜTÜ" in BK.karne_metni(None, s), "karne metninde bitiş ölçütü")
        ok(abs(BK._mum_fiyat([(0.0, 100.0, 110.0)], 450.0) - 105.0) < 1e-9, "mum içi doğrusal fiyat")
        ok(BK._mum_fiyat([(1000.0, 1.0, 2.0)], 10.0) is None, "mumdan önceki an: fiyat yok")
        db.kapat()


class _Ws:
    def __init__(self):
        self.liste = []

    def ayarla(self, liste):
        self.liste = list(liste)


async def kaldirac():
    olaylar = []

    class HL:
        mids = {"ABC": 1.0}

        def __init__(self):
            self.cevap = {}

        async def durum(self, a, ek=0):
            if self.cevap.get(a) is None:
                raise RuntimeError("yok")
            return self.cevap[a]

    async def emit(e):
        olaylar.append(e)
    hl = HL()
    iz = KaldiracIzleyici({"lab_kaldirac": {"oda_poll_sn": 15, "aday_poll_sn": 60, "lab_poll_sn": 300, "ws_kisi": 2}}, hl, emit)
    iz.ayar = type("A", (), {"get": lambda self, k, v=None: 2, "__getitem__": lambda self, k: {"oda_poll_sn": 15, "aday_poll_sn": 60, "lab_poll_sn": 300}})()
    iz.ws = _Ws()
    iz.ayarla({"0xA": "oda", "0xB": "oda", "0xC": "lab", "0xD": "oda"}, ["0xD", "0xC"])
    ok(iz.ws.liste == ["0xd", "0xc"], f"WS yuvaları önce ana masada pozisyonu olan trader'lara ({iz.ws.liste})")

    def st(szi):
        return {"assetPositions": ([{"position": {"coin": "ABC", "szi": str(szi), "entryPx": "1.0", "leverage": {"value": 2}}}] if szi else []),
                "marginSummary": {"accountValue": "1000"}}
    hl.cevap["0xa"] = st(0)
    await iz.oku("0xa", "poll")
    ok(not olaylar and "0xa" in iz.ok, "ilk okuma: olay yok, başarılı okuma zamanı yazıldı")
    iz.ok["0xa"] -= 200                                     # önceki başarılı okuma 200 sn önce
    hl.cevap["0xa"] = None
    await iz.oku("0xa", "poll")                             # başarısız okuma: ok değişmez
    hl.cevap["0xa"] = st(5)
    await iz.oku("0xa", "poll")
    ok(len(olaylar) == 1 and olaylar[0]["eylem"] == "open" and 199 < olaylar[0]["gec_ust"] < 205,
       f"gec_ust = son BAŞARILI okumadan beri geçen süre ({olaylar and olaylar[0].get('gec_ust')})")
    hl.cevap["0xa"] = st(0)
    await iz.oku("0xa", "ws")
    ok(olaylar[-1]["eylem"] == "close" and olaylar[-1]["gec_ust"] == 0.3, "WS tetikli okumada gecikme ~0")
    iz.ayarla({"0xB": "oda"})
    ok("0xa" not in iz.durum and "0xa" not in iz.ok, "izlemeden çıkan adresin bayat durumu silinir")

    # borsa: 5xx / JSON olmayan yanıt belirsizdir (httpx.HTTPError), ayrıştırılmış 'err' kesin ret
    class Yanit:
        def __init__(self, kod, govde):
            self.status_code, self._g, self.text = kod, govde, str(govde)

        def json(self):
            if isinstance(self._g, str):
                raise ValueError("json değil")
            return self._g

    class C:
        def __init__(self, y):
            self.y = y

        async def post(self, *a, **k):
            return self.y
    b = Borsa(None, None)
    await b.c.aclose()
    for y, belirsiz in ((Yanit(502, "Bad Gateway"), True), (Yanit(200, "<html>"), True), (Yanit(200, [1]), True),
                        (Yanit(200, {"status": "err", "response": "Insufficient margin"}), False)):
        b.c = C(y)
        try:
            await b._gonder({}, {}, 1)
            ok(False, "hata bekleniyordu")
        except BelirsizYanit:
            ok(belirsiz, f"belirsiz yanıt: {y.status_code} {y.text[:12]}")
        except RuntimeError:
            ok(not belirsiz, f"kesin ret: {y.text[:30]}")
    ok(issubclass(BelirsizYanit, httpx.HTTPError), "BelirsizYanit masa tarafında 'belirsiz' yoluna düşer")
    b.c = C(Yanit(200, {"status": "ok", "response": {}}))
    ok((await b._gonder({}, {}, 1))["status"] == "ok", "başarılı yanıt")

    # sim: kendi makas ölçümü olmayan altcoin tabanı
    d = Dolum()
    d.kal.d["hl_makas_bps"] = {"varsayilan": 0.69, "PUMP": 2.42}
    k = lambda coin: sum(d.hl_dolum(100.0, True, 20.0, coin, i)["kayma"] for i in range(400)) / 400   # noqa: E731
    ok(k("ZEC") > k("BTC") + (ALT_MAKAS_BPS - 0.69) / 2 / 1e4 * 0.9, "ölçümsüz altcoin: taban makas")
    ok(abs(k("PUMP") - k("BTC") - (2.42 - 0.69) / 2 / 1e4) < 2e-5, "ölçümü olan coin kendi değeriyle")


def main():
    asyncio.run(spot())
    karne()
    asyncio.run(kaldirac())
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
