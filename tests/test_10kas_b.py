"""10 Kas (2. bölüm): inceleme bulgularının düzeltmeleri — ayna satış yeniden deneme / yaş denetimi / toz, lab 'ek' gölgesi ve
kopya maliyeti, DexScreener çift seçimi, ayar dosyası koruması, tek satır önbellek tazeleme, sim satış sapması,
gözetmen içe aktarma testi kapsamı."""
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
from etre2.db import DB, SEMA  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import WSOL  # noqa: E402

SOL = 100.0
GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class TeklifHata(Exception):
    pass


class SahteFiyat:
    def __init__(self):
        self.px, self.bilgi, self.son = {}, {}, {}

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def dex(self, mintler):
        now = time.time()
        out = {k: {"fiyat": self.px[k], "likidite": 50000.0, "ts": now} for k in mintler if k in self.px}
        self.bilgi.update(out)
        return out

    def bilgi_kaydet(self, mint):
        pass

    def ozellik(self, mint, saat=12.0, simdi=None):
        return {}

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return []

    def token(self, mint):
        return {}

    def mumlar(self, *a):
        return []


class SahteJup:
    def __init__(self, f):
        self.f, self.hata = f, None

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if self.hata:
            raise self.hata
        if giris == WSOL:
            return {"outAmount": str(int(ham / 1e9 * SOL / self.f.px[cikis] * 1e6)), "priceImpactPct": "0.001"}
        return {"outAmount": str(int(ham / 1e6 * self.f.px[giris] / SOL * 1e9)), "priceImpactPct": "0.001"}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.dolum.kal.d["alim_basarisiz"] = 0.0
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.spot_masa = SpotMasa(self)
        self.spot_lab = SpotLab(self)
        self.gorev = None

    def kadro_sonuc(self, *a):
        pass

    def kadro_lab_sonuc(self, *a):
        pass


def sinyal(m, t, mint, uid, usd, yon="buy", ts=None, oran=None):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=ts or now, alinan_ts=now, yon=yon, varlik=mint, sembol=mint,
             usd=usd, fiyat_usd=m.fiyat.px[mint], oran=oran, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


def poz(m, mint, defter="ana"):
    return m.db.one("SELECT * FROM pozisyon WHERE varlik=? AND defter=? ORDER BY id DESC LIMIT 1", (mint, defter))


async def masa():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("spot")
        m.ayar.ayarla({"spot.kopya_kaynak": "havuz", "spot.kasa_pct": 8.0, "spot.maks_gidis_donus_pct": 0.0}, "test")
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        for k in "ABCD":
            m.fiyat.px[k] = 0.001

        # ---- alımdan ÖNCE yapılmış, geç gelen satış pozisyonu kapatmaz
        s = sinyal(m, t, "A", "a1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        p = poz(m, "A")
        ok(p and p["durum"] == "acik", "A açıldı")
        eski = sinyal(m, t, "A", "a-eski", 100.0, yon="sell", ts=p["acilis_ts"] - 120, oran=1.0)
        await m.spot_masa.sinyal(eski, t, False)
        ok(poz(m, "A")["durum"] == "acik", "alımdan 2 dk önceki satış yok sayıldı")

        # ---- ayna satış gerçekleşmezse iz kalır, izle() yeniden dener
        m.jup.hata = TeklifHata("istek sınırı")
        sat = sinyal(m, t, "A", "a-sat", 100.0, yon="sell", oran=1.0)
        await m.spot_masa.sinyal(sat, t, False)
        p = poz(m, "A")
        ab = json.loads(p["durum_json"] or "{}").get("ayna_bekleyen")
        ok(p["durum"] == "acik" and ab and ab["neden"] == "trader_satti", "teklif alınamadı: ayna satış izi bırakıldı")
        await m.spot_masa.izle()
        ok(poz(m, "A")["durum"] == "acik", "teklif hâlâ yok: pozisyon açık, iz duruyor")
        m.jup.hata = None
        await m.spot_masa.izle()
        p = poz(m, "A")
        ok(p["durum"] == "kapali" and p["cikis_neden"] == "trader_satti", f"teklif gelince ayna satış tamamlandı ({p['cikis_neden']})")

        # ---- toz kısmi ayna satışı atlanır, tam çıkış her zaman satılır
        m.spot_masa.cikis_ts.clear()
        s = sinyal(m, t, "B", "b1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        p0 = poz(m, "B")
        toz = sinyal(m, t, "B", "b-toz", 1.0, yon="sell", oran=0.005)          # ~0,0008 SOL < 0,002
        await m.spot_masa.sinyal(toz, t, False)
        p = poz(m, "B")
        ok(abs(p["kalan"] - p0["kalan"]) < 1e-9 and "ayna_bekleyen" not in (p["durum_json"] or ""), "toz kısmi ayna satışı yapılmadı")
        kis = sinyal(m, t, "B", "b-kis", 50.0, yon="sell", oran=0.5)
        await m.spot_masa.sinyal(kis, t, False)
        ok(abs(poz(m, "B")["kalan"] - p0["kalan"] * 0.5) < p0["kalan"] * 1e-6, "normal kısmi ayna satışı yapıldı")
        tam = sinyal(m, t, "B", "b-tam", 50.0, yon="sell", oran=1.0)
        await m.spot_masa.sinyal(tam, t, False)
        ok(poz(m, "B")["durum"] == "kapali", "tam çıkış satıldı")

        # ---- çıkış beklemesi yeniden başlatmada korunur
        m2 = SpotMasa(m)
        ok("A" in m2.cikis_ts and "B" in m2.cikis_ts, "tekrar giriş beklemesi veritabanından yüklendi")

        # ---- erken kâr bayrağı saklanır (her turda yeniden satılmaz)
        m.spot_masa.cikis_ts.clear()
        m.ayar.ayarla({"spot.erken_kar_x": 1.2}, "test")
        s = sinyal(m, t, "C", "c1", 5000.0)
        await m.spot_masa.sinyal(s, t, True)
        k0 = poz(m, "C")["kalan"]
        m.fiyat.px["C"] = 0.00135
        await m.spot_masa.izle()
        k1 = poz(m, "C")["kalan"]
        await m.spot_masa.izle()
        await m.spot_masa.izle()
        k2 = poz(m, "C")["kalan"]
        ok(k1 < k0 * 0.75 and abs(k2 - k1) < k0 * 1e-9, f"erken kâr bir kez satıldı ({k1 / k0:.3f} -> {k2 / k0:.3f})")
        ok(m.spot_masa._durum(poz(m, "C")).erken, "erken bayrağı pozisyondan okunuyor")


async def lab():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.ayar.ayarla({"lab_spot.kopya_acik": False}, "test")
        t = m.kayit.ekle("spot", "W1", "tr", "W1", "test", durum="izleniyor", takip="zincir")
        m.fiyat.px.update({"E": 0.001, "F": 0.001})
        # ---- 'ek' gölgesi: ilk alım küçük, sonraki ilk BÜYÜK alım ayrı ölçülür
        s1 = sinyal(m, t, "E", "e1", 200.0)
        await m.spot_lab.sinyal(s1, t, True)
        s2 = sinyal(m, t, "E", "e2", 4000.0)
        await m.spot_lab.sinyal(s2, t, False)
        s3 = sinyal(m, t, "E", "e3", 5000.0)
        await m.spot_lab.sinyal(s3, t, False)                 # önceden ≥3000$ alım var: yeni 'ek' gölgesi açılmaz
        acik = m.db.q("SELECT * FROM pozisyon WHERE defter='lab' AND varlik='E' ORDER BY id")
        ok(len(acik) == 2 and json.loads(acik[1]["durum_json"]).get("ek") == 1 and not json.loads(acik[0]["durum_json"]).get("ek"),
           f"ilk büyük alım 'ek' gölgesiyle ölçülüyor ({len(acik)} gölge)")
        sat = sinyal(m, t, "E", "e-sat", 100.0, yon="sell", oran=1.0)
        await m.spot_lab.sinyal(sat, t, False)
        kollar = {r["kol"] for r in m.db.q("SELECT kol FROM lab_sonuc")}
        ok("ana" in kollar and "ana:ek:gec" in kollar, "ek gölgesinin kolları ':ek:gec' (karne ve puan dışı)")

        # ---- kopya kolu tek yön likidite maliyeti öder
        d = Dolum()
        ok(abs(d.lab_maliyet(50000) - (2 * 0.0075 + 0.004)) < 1e-9 and abs(d.lab_maliyet_kopya(50000) - (0.0075 + 0.004)) < 1e-9,
           "lab maliyeti: ana iki yön, kopya tek yön")

        # ---- bozuk fiyat okuması: sonuç işaretlenir
        s = sinyal(m, t, "F", "f1", 100.0)
        await m.spot_lab.sinyal(s, t, True)
        m.fiyat.px["F"] = 5.0                                 # x5000
        await m.spot_lab.izle()
        ok(not m.db.val("SELECT COUNT(*) FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id WHERE p.varlik='F'"), "x5000 tek okuma işlenmedi")
        await m.spot_lab.izle()
        kf = {r["kol"] for r in m.db.q("SELECT l.kol FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id WHERE p.varlik='F'")}
        ok(kf and all(k.endswith(":fiyatbozuk:gec") for k in kf), f"ikinci okumada da sürerse sonuç ':fiyatbozuk:gec' ({sorted(kf)[:2]})")


def cesitli():
    # ---- DexScreener çift seçimi
    fy = Fiyat(db=None, jup=None, rpc=None)

    def cift(px, lik, kote=WSOL, m="TKN"):
        return {"baseToken": {"address": m}, "quoteToken": {"address": kote}, "priceUsd": str(px), "liquidity": {"usd": lik}}
    sec = fy._cift_sec([cift(1.0, 50000), cift(4000.0, 900000, kote="BASKA"), cift(1.02, 20000)], ["TKN"])
    ok(len(sec) == 2 and all(float(p["priceUsd"]) < 2 for p in sec), "egzotik (SOL/USDC/USDT dışı) yüksek likiditeli çift seçilmez")
    sec = fy._cift_sec([cift(1.0, 50000), cift(1.01, 30000), cift(4000.0, 10000)], ["TKN"])
    ok(len(sec) == 2, "medyandan 3 kattan fazla sapan çift atılır")
    sec = fy._cift_sec([cift(7.0, 100, kote="BASKA")], ["TKN"])
    ok(len(sec) == 1, "tek çift varsa (karşı tarafı ne olursa olsun) kullanılır")
    ok(fy._cift_sec([cift(1.0, 5, m="YABANCI"), "bozuk", cift("x", 5)], ["TKN"]) == [], "istenmeyen / bozuk kayıtlar atlanır")

    # ---- ayarla: okunamayan dosya ezilmez, .bak tutulur
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        yol = Path(td) / "s.json"
        yol.write_text(json.dumps({"anahtar": {"telegram_token": "GIZLI"}, "spot": {"stop_pct": 30}}), encoding="utf-8")
        a = Ayar(yol)
        a.ayarla({"spot.stop_pct": 35}, "test")
        ok(json.loads(yol.read_text(encoding="utf-8"))["anahtar"]["telegram_token"] == "GIZLI", "yazım diğer anahtarları korur")
        ok(json.loads(yol.with_suffix(".json.bak").read_text(encoding="utf-8"))["spot"]["stop_pct"] == 30, "önceki hal .bak'ta")
        bozuk = '{"anahtar": {"telegram_token": "GIZLI"}, "spot": {'
        yol.write_text(bozuk, encoding="utf-8")
        try:
            a.ayarla({"spot.stop_pct": 40}, "test")
            ok(False, "bozuk dosyada yazım reddedilmeliydi")
        except RuntimeError:
            ok(yol.read_text(encoding="utf-8") == bozuk, "okunamayan settings.json'ın üstüne yazılmadı (anahtarlar silinmedi)")

    # ---- Kayit.yenile_tek
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = DB(Path(td) / "t.db", SEMA)
        K = Kayit(db)
        t = K.ekle("spot", "fomo:ali", "ali", None, "test", durum="izleniyor")
        db.x("UPDATE trader SET cuzdan='WALLET1' WHERE id=?", (t["id"],))
        K.yenile_tek(t["id"])
        ok((K.cuzdanla("WALLET1") or {}).get("id") == t["id"], "tek satır tazeleme: yeni cüzdan eşlendi")
        db.x("UPDATE trader SET cuzdan=NULL WHERE id=?", (t["id"],))
        K.yenile_tek(t["id"])
        ok(K.cuzdanla("WALLET1") is None and K.get(t["id"])["cuzdan"] is None, "tek satır tazeleme: çözülen cüzdan eşlemeden çıktı")
        db.kapat()

    # ---- sim satış sapması teklifin üstüne çıkamaz
    d = Dolum()
    d.kal.d["satis_sapma"] = [5.0, 3.0, -2.0, 1.0]
    v = [d.spot_satim(1.0, i, True)["sol"] for i in range(200)]
    ok(max(v) <= 1.0 + 1e-12 and min(v) < 1.0, "sim satışı teklif tutarını aşmaz (yalnız eksi sapma)")

    # ---- gözetmen testi bütün modülleri kapsar; kural çeviri tablosu
    import calistir
    ok("walk_packages" in calistir.TEST and calistir.KAPANIS_SN >= 30, "gözetmen: etre2 altındaki her modül içe aktarılır")
    ok(KR.neden_tr("satilamaz") != "satilamaz", "yeni çıkış nedeninin Türkçesi var")


def main():
    asyncio.run(masa())
    asyncio.run(lab())
    cesitli()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
