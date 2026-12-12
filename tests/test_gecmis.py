"""Kaldıraç geçmiş doldurma testi (ağ yok): sahte Hyperliquid dolumları + 15 dk mumlar -> tur çıkarma, kural oynatma,
lab_sonuc (kaynak='gecmis') yazımı, tekrar çalıştırmada çift kayıt yok, canlı gölgeyle çakışma atlanır,
geçmiş sonuçlar ne puana ne oda testine girer (yalnız karne/panel).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_gecmis.py  (çıkış 0 = geçti)"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import kurallar as KR  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import ARSIV_SEMA, DB, SEMA  # noqa: E402
from etre2.kadro import Kadro  # noqa: E402
from etre2.kaldirac.gecmis import MUM_MS, GecmisDoldurma, oynat, turlar  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []
SA = 3600 * 1000


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def dolum(ts, coin, side, sz, px, start, tid):
    return {"time": ts, "coin": coin, "side": side, "sz": str(sz), "px": str(px), "startPosition": str(start),
            "tid": tid, "dir": "", "closedPnl": "0", "fee": "0"}


class SahteHL:
    """info(): userFillsByTime (2000'lik sayfa) ve candleSnapshot; çağrılar sayılır."""

    def __init__(self, dolumlar: dict, mum_fn):
        self.dolumlar, self.mum_fn = dolumlar, mum_fn
        self.cagri = {"userFillsByTime": 0, "candleSnapshot": 0}
        self.mids, self.mids_ts, self.butce = {}, time.time(), 900

    async def info(self, g, beklenen=0, tries=3):
        self.cagri[g["type"]] += 1
        if g["type"] == "userFillsByTime":
            return [f for f in self.dolumlar.get(g["user"], []) if f["time"] >= g["startTime"]][:2000]
        r = g["req"]
        return self.mum_fn(r["coin"], r["startTime"], r["endTime"])


class M:
    def __init__(self, td, hl):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.arsiv = DB(Path(td) / "a.db", ARSIV_SEMA)
        self.hl = hl
        self.hl_meta = {c: {"maks_kaldirac": 50, "funding": 0.0} for c in ("BTC", "ETH", "SOL")}
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kal_lab = KaldiracLab(self)
        self.spot_lab = SpotLab(self)
        self.kadro = {"kaldirac": Kadro(self, "kaldirac")}

    def kadro_lab_sonuc(self, taraf, tid):
        pass


def saf_testler():
    # --- tur çıkarma: aç -> azalt -> artır (yok sayılır) -> kapat; yön değişimi; pencere öncesi pozisyon; HIP-3
    d = [dolum(1000, "BTC", "B", 2, 100, 0, 1), dolum(2000, "BTC", "A", 1, 101, 2, 2), dolum(2500, "BTC", "B", 3, 99, 1, 3),
         dolum(3000, "BTC", "A", 4, 102, 4, 4),
         dolum(1000, "ETH", "B", 1, 50, 0, 5), dolum(4000, "ETH", "A", 2, 55, 1, 6),
         dolum(1000, "SOL", "A", 1, 10, 3, 7), dolum(1500, "SOL", "A", 2, 11, 2, 8), dolum(1600, "SOL", "B", 1, 11, 0, 9)]
    trs = turlar(d)
    btc = [t for t in trs if t["coin"] == "BTC"]
    ok(len(btc) == 1 and btc[0]["yon"] == "long" and btc[0]["bitis"] == 3000, "tur: BTC tek gidiş-dönüş")
    ok([round(o[2], 3) for o in btc[0]["olaylar"]] == [0.5, 1.0], "tur: azaltma oranı 0,5, artırma yok sayıldı, kapanış 1")
    eth = [t for t in trs if t["coin"] == "ETH"]
    ok(len(eth) == 2 and eth[0]["bitis"] == 4000 and eth[1]["yon"] == "short" and eth[1]["bitis"] is None,
       "tur: yön değişimi = kapat + yeni (açık) short")
    sol = [t for t in trs if t["coin"] == "SOL"]
    ok(len(sol) == 1 and sol[0]["t0"] == 1600, "tur: pencere öncesi pozisyon atlandı, düzleştikten sonraki tur alındı")
    # --- oynatma: alt fitil stop'u (ters uç önce)
    K = KR.KaldiracKural()
    mum = [(i * MUM_MS, 100.0, 100.0, 100.0, 100.0) for i in range(20)]
    mum[6] = (6 * MUM_MS, 100.0, 101.0, 88.0, 100.0)            # %12 fitil × 5x = −0,6 r
    tr = {"coin": "X", "yon": "long", "t0": 0, "px0": 100.0, "tid0": "a", "olaylar": [(15 * MUM_MS, 100.0, 1.0, "trader_kapatti")],
          "bitis": 15 * MUM_MS}
    r = oynat(tr, mum, K, 5.0, 0.01, 0.0, 0.0, 150_000, 20 * MUM_MS)
    ok(r and r["neden"] == "stop" and -0.521 <= r["sonuc"] <= -0.5 and r["cikis_ts"] == 7 * MUM_MS / 1000,
       f"oynat: fitil stop eşiğin yakınında (fitil ucu −0,6 değil) ({r})")
    mum5 = [(i * MUM_MS, 100.0, 100.0, 100.0, 100.0) for i in range(110)]
    mum5[100] = (100 * MUM_MS, 100.0, 110.0, 100.0, 100.0)    # 25 sa sonra +%10 × 5x = +0,5 r fitil
    r5 = oynat(dict(tr, olaylar=[], bitis=None), mum5, K, 5.0, 0.01, 0.0, 0.0, 0, 110 * MUM_MS)
    ok(r5 and r5["neden"] == "sureli_kar" and 0.10 <= r5["sonuc"] <= 0.12, f"oynat: süreli kâr eşikte (+0,5 değil) ({r5})")
    tr2 = dict(tr, yon="short")
    r2 = oynat(tr2, mum, K, 5.0, 0.01, 0.01, 0.0, 150_000, 20 * MUM_MS)
    ok(r2 and r2["neden"] == "zirve" and 0.3 < r2["sonuc"] < 0.34,
       f"oynat: short'ta fitil kâr zirvesi (+0,6), geri dönüşte zirveden düşüş kuralı ~+0,32 − maliyet ({r2})")
    tr3 = dict(tr, olaylar=[], bitis=None)
    mum3 = [(i * MUM_MS, 100.0, 100.0, 100.0, 100.0) for i in range(20)]
    ok(oynat(tr3, mum3, K, 5.0, 0.01, 0.0, 0.0, 150_000, 20 * MUM_MS) is None, "oynat: hâlâ açık tur sonuç vermez")
    r4 = oynat(dict(tr3), mum3, K, 5.0, 0.01, 0.0, 0.0001, 150_000, 20 * MUM_MS)
    ok(r4 is None, "oynat: funding açık turu kapatmaz")


async def akis_testi():
    now = time.time()
    son = int(now * 1000)
    base = (son - 3 * 86400 * 1000) // MUM_MS * MUM_MS

    def mum_fn(coin, bas, bit):
        out = []
        t = bas // MUM_MS * MUM_MS
        while t + MUM_MS <= bit:
            px = 100.0
            if coin == "BTC" and t >= base + 10 * SA:
                px = 104.0
            h = l = px
            if coin == "ETH" and t == base + 4 * SA:
                l = 88.0
            out.append({"t": t, "T": t + MUM_MS - 1, "o": str(px), "h": str(h), "l": str(l), "c": str(px), "v": "1"})
            t += MUM_MS
        return out

    fills = [dolum(base + 1 * SA, "BTC", "B", 1, 100, 0, 11), dolum(base + 10 * SA + 60000, "BTC", "A", 1, 104, 1, 12),
             dolum(base + 2 * SA, "ETH", "B", 1, 100, 0, 13), dolum(base + 20 * SA, "ETH", "A", 1, 100, 1, 14),
             dolum(base + 1 * SA, "SOL", "A", 1, 100, 2, 15), dolum(base + 5 * SA, "SOL", "A", 2, 100, 1, 16),
             dolum(base + 1 * SA, "xyz:ABC", "B", 1, 10, 0, 17), dolum(base + 3 * SA, "xyz:ABC", "A", 1, 12, 1, 18),
             dolum(base + 30 * SA, "BTC", "B", 1, 104, 0, 19)]
    hl = SahteHL({"0xaaa": fills, "0xbbb": fills}, mum_fn)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td, hl)
        a = m.kayit.ekle("kaldirac", "0xaaa", "hl_a", "0xaaa", "test", durum="aday", takip="hl")
        m.db.x("UPDATE trader SET lab_giris_ts=0 WHERE id=?", (a["id"],))
        m.kayit.param_yaz(a["id"], 70, {"ort_kaldirac": 10})
        g = GecmisDoldurma(m)
        oz = await g.doldur(m.kayit.get(a["id"]))
        rows = m.db.q("SELECT * FROM lab_sonuc WHERE trader_id=? ORDER BY acilis_ts", (a["id"],))
        ok(oz["tur"] == 3 and len(rows) == 2, f"doldur: 3 tur (HIP-3 ve pencere öncesi hariç), 2 kapanmış ({oz})")
        ok(all(r["kaynak"] == "gecmis" and r["kol"] == "ana" and r["taraf"] == "kaldirac" and r["pozisyon_id"] < -10 ** 12
               for r in rows), "doldur: kaynak gecmis, ana kol, negatif sabit id")
        btc = next((r for r in rows if r["neden"] == "trader_kapatti"), None)
        ok(btc and 0.18 < btc["sonuc"] < 0.2, f"BTC: trader kapattı, 5x tavanla ~+%20 − maliyet ({btc and btc['sonuc']})")
        eth = next((r for r in rows if r["neden"] == "stop"), None)
        ok(eth and -0.55 < eth["sonuc"] < -0.5, f"ETH: fitilde stop eşikte, maliyet dahil ({eth and eth['sonuc']})")
        ok(all(r["cikis_ts"] < now - 86400 for r in rows), "çıkış zamanı geçmişteki gerçek an (şimdi değil)")
        ok(oz["acik"] == 1, "açık BTC turu yazılmadı")
        mum_cagri = hl.cagri["candleSnapshot"]
        await g.doldur(m.kayit.get(a["id"]))
        ok(m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE trader_id=?", (a["id"],)) == 2, "ikinci çalıştırma çift yazmaz")
        ok(hl.cagri["candleSnapshot"] == mum_cagri, "mumlar arşivden (hl_mum) geldi, yeniden çekilmedi")
        # ---- ne puan ne oda testi görür (22 Eki: geçmiş oynatma canlı gölgeyle ters ilişkili); panel görür
        K = m.kadro["kaldirac"]
        ok(K.test(m.kayit.get(a["id"]))["n"] == 0, "oda testi geçmiş sonuçları saymaz")
        ham, _ = K._kal_ham(m.kayit.liste("kaldirac", ("aday",)))
        ok(ham[a["id"]]["_n"] == 0 and ham[a["id"]]["golge"] is None, "puan (gölge) geçmiş sonuçları saymaz")
        ok(len(m.kal_lab.sonuclar(a["id"], 30)) == 2, "lab.sonuclar varsayılanı geçmişi gösterir (panel)")
        # ---- canlı lab aynı işlemi ölçtüyse atlanır
        b = m.kayit.ekle("kaldirac", "0xbbb", "hl_b", "0xbbb", "test", durum="izleniyor", takip="hl")
        m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="lab", trader_id=b["id"], varlik="BTC", sembol="BTC", yon="long",
                                   durum="kapali", acilis_ts=(base + 1 * SA) / 1000 + 120, kapanis_ts=(base + 10 * SA) / 1000 + 200,
                                   giris_fiyat=100.0, miktar=1.0, kalan=0.0, maliyet=1.0, kaldirac=5.0, birim="R"))
        # ---- tur(): sıra, kayıt (meta), ikinci turda tekrar işlenmez
        await g.tur()
        rb = m.db.q("SELECT neden FROM lab_sonuc WHERE trader_id=?", (b["id"],))
        ok([r["neden"] for r in rb] == ["stop"], f"canlı gölgesi olan BTC işlemi atlandı ({rb})")
        kayit = m.db.meta("kal_gecmis", {})
        ok(str(b["id"]) in kayit and str(a["id"]) in kayit, "tur: işlenenler meta'ya yazıldı")
        once = hl.cagri["userFillsByTime"]
        await g.tur()
        ok(hl.cagri["userFillsByTime"] == once, "tur: yenileme süresi dolmadan tekrar çekilmez")
        ok(json.loads(m.kayit.get(a["id"])["param"]).get("ort_kaldirac") == 10, "trader param'ı bozulmadı")
        # ---- HL bütçesi doluysa: istek atılmaz, trader işaretlenmez (sonraki turda yeniden)
        c = m.kayit.ekle("kaldirac", "0xccc", "hl_c", "0xccc", "test", durum="izleniyor", takip="hl")

        async def dolu(w=0):
            return False
        g._bekle = dolu
        once = dict(hl.cagri)
        await g.tur()
        ok(hl.cagri == once and str(c["id"]) not in m.db.meta("kal_gecmis", {}), "bütçe dolu: istek yok, trader beklemede")


saf_testler()
asyncio.run(akis_testi())
print(f"{GECEN} geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
