"""30 Eki: spot.kopya_kaynak='havuz' — izlenen her trader'ın büyük alımı (≥kopya_min_usd, likidite ≥kopya_min_lik)
ana masada kopyalanır; küçük alım ve düşük likidite atlanır; 'oda' modunda eski davranış (yalnız oda/deneme)."""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

SOL = 100.0


class SahteFiyat:
    def __init__(self):
        self.px, self.bilgi, self.lik = {}, {}, {}

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def dex(self, mintler):
        return {k: {"fiyat": self.px[k], "likidite": self.lik[k], "ts": time.time()} for k in mintler if k in self.lik}

    def ozellik(self, mint, saat=12.0, simdi=None):
        return {}            # 27 Kas: masa özellik okuma hatasında artık girmiyor (fail-closed); sahte fiyat özellik bilmez

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return list(getattr(self, "risk", {}).get(mint, []))

    def token(self, mint):
        return {}


class SahteJup:
    def __init__(self, f):
        self.f = f

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if cikis not in self.f.px and giris in self.f.px:      # geri satış teklifi (token -> SOL): 12 Kas'tan beri sim de ister
            return {"outAmount": str(int(ham / 1e6 * self.f.px[giris] / SOL * 1e9)), "priceImpactPct": "0.001"}
        tok = ham / 1e9 * SOL / self.f.px[cikis]
        return {"outAmount": str(int(tok * 1e6)), "priceImpactPct": "0.001"}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.spot_masa = SpotMasa(self)
        self.sonuclar = []

    def kadro_sonuc(self, taraf, tid, s):
        self.sonuclar.append((taraf, tid, s))

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def sinyal(m, t, mint, uid, usd):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon="buy", varlik=mint, sembol=mint,
             usd=usd, fiyat_usd=0.001, oran=None, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


def neden(m, s):
    r = m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (s["id"],)) or {}
    return "acildi" if r.get("karar") == "acildi" or not r.get("karar_neden") else r["karar_neden"]


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)

        m.kasa.baslat("spot")
        izl = m.kayit.ekle("spot", "W1", "tr1", "W1", "test", durum="izleniyor", takip="zincir")
        oda = m.kayit.ekle("spot", "W2", "tr2", "W2", "test", durum="oda", takip="zincir")
        den = m.kayit.ekle("spot", "W3", "tr3", "W3", "test", durum="deneme", takip="zincir")
        cik = m.kayit.ekle("spot", "W4", "tr4", "W4", "test", durum="cikarildi", takip="zincir")
        for k in "ABCDEFGH":
            m.fiyat.px[k] = 0.001
            m.fiyat.lik[k] = 50000.0

        # varsayılan 'oda': izlenen trader'ın büyük alımı bile gelmez
        ok(m.ayar.get("spot.kopya_kaynak") == "oda", "kod varsayılanı oda")
        ok(not m.spot_masa.kopyalar(izl) and m.spot_masa.kopyalar(oda), "oda modu: yalnız oda/deneme")

        m.ayar.ayarla({"spot.kopya_kaynak": "havuz"}, "test")
        ok(m.spot_masa.kopyalar(izl) and not m.spot_masa.kopyalar(cik), "havuz: izlenen evet, çıkarılmış hayır")

        s = sinyal(m, izl, "A", "a", 5000.0)
        await m.spot_masa.sinyal(s, izl, True)
        ok(neden(m, s) == "acildi", f"izlenen trader 5000$ alım kopyalandı ({neden(m, s)})")

        s = sinyal(m, oda, "B", "b", 2999.0)
        await m.spot_masa.sinyal(s, oda, True)
        ok(neden(m, s) == "kucuk_alim", f"oda trader'ı bile 2999$ -> küçük alım ({neden(m, s)})")

        m.fiyat.lik["C"] = 29000.0
        s = sinyal(m, izl, "C", "c", 10000.0)
        await m.spot_masa.sinyal(s, izl, True)
        ok(neden(m, s) == "dusuk_likidite", f"likidite 29k -> atlandı ({neden(m, s)})")

        del m.fiyat.lik["D"]                                    # DEX yok, token tablosu da yok -> likidite bilinmiyor
        s = sinyal(m, izl, "D", "d", 10000.0)
        await m.spot_masa.sinyal(s, izl, True)
        ok(neden(m, s) == "dusuk_likidite", "likidite bilinmiyor -> atlandı (lab A ile aynı: 0 sayılır)")
        m.db.x("INSERT INTO token(mint, likidite, ts) VALUES ('D', 40000, ?)", (time.time(),))
        s = sinyal(m, izl, "D", "d2", 10000.0)
        await m.spot_masa.sinyal(s, izl, True)
        ok(neden(m, s) == "acildi", f"DEX yoksa token tablosu likiditesi kullanıldı ({neden(m, s)})")

        s = sinyal(m, den, "E", "e", 4000.0)
        await m.spot_masa.sinyal(s, den, True)
        p = m.db.one("SELECT * FROM pozisyon WHERE varlik='E'")
        ok(p and not p["deneme"], f"({neden(m, s)}) havuzda deneme trader'ı deneme tutarıyla değil, normal açılır")

        s = sinyal(m, izl, "F", "f", 8000.0)
        await m.spot_masa.sinyal(s, izl, False)
        ok(neden(m, s) == "ilk_alim_degil", "ilk alım değilse yine atlanır")

        # 2 Kas: ORAN kuralı (alım ≥1000$, likidite ≥10k, alım/likidite ≥%10) — açılış kuralı karar_neden'e yazılır
        m.ayar.ayarla({"spot.oran_kural": True}, "test")
        for k, lik_ in (("OG", 15000.0), ("OH", 50000.0), ("OI", 50000.0)):
            m.fiyat.px[k], m.fiyat.lik[k] = 0.001, lik_
        sg = sinyal(m, izl, "OG", "og", 2000.0)
        await m.spot_masa.sinyal(sg, izl, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sg["id"],)) == "kural_oran", "oran kuralı: 2000$ / 15k likidite açıldı")
        sh = sinyal(m, izl, "OH", "oh", 2000.0)
        await m.spot_masa.sinyal(sh, izl, True)
        ok(neden(m, sh) == "dusuk_likidite", f"oran kuralı: 2000$ / 50k likidite (%4) açılmadı ({neden(m, sh)})")
        sk = sinyal(m, izl, "OI", "oi", 900.0)
        await m.spot_masa.sinyal(sk, izl, True)
        ok(neden(m, sk) == "kucuk_alim", "oran kuralı: 1000$ altı küçük alım")
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (s["id"],)) != "kural_oran", "büyük alım kuralı ayrı etiket")
        m.ayar.ayarla({"spot.oran_kural": False}, "test")
        # 2 Kas: ek alım bandı 1000–2000$ (likidite ≥30k) -> kural_bant; 2000–3000$ hâlâ küçük alım
        m.ayar.ayarla({"spot.ek_bantlar": [[1000, 2000, 30000]]}, "test")
        for k, lik_ in (("BA", 50000.0), ("BB", 50000.0), ("BC", 20000.0)):
            m.fiyat.px[k], m.fiyat.lik[k] = 0.001, lik_
        r = []
        for k, usd_ in (("BA", 1500.0), ("BB", 2500.0), ("BC", 1500.0)):
            sx = sinyal(m, izl, k, k.lower(), usd_)
            await m.spot_masa.sinyal(sx, izl, True)
            r.append(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sx["id"],)))
        ok(r == ["kural_bant", "dusuk_likidite", "dusuk_likidite"], f"ek bant: 1500$/50k açıldı, 2500$ ve 20k likidite açılmadı ({r})")
        m.ayar.ayarla({"spot.ek_bantlar": []}, "test")
        # 5 Kas: 2999,999999$ kayan nokta artığı 3000$ sayılır
        m.fiyat.px["YV"], m.fiyat.lik["YV"] = 0.001, 50000.0
        syv = sinyal(m, izl, "YV", "yv", 2999.999999)
        await m.spot_masa.sinyal(syv, izl, True)
        ok(neden(m, syv) not in ("kucuk_alim", "dusuk_likidite"), f"2999,999999$ büyük alım sayılır ({neden(m, syv)})")
        # 5 Kas: taze büyük alım — tokende son 24 sa içinde ≥1000$ alım varsa girilmez; küçük alım ve eski alım tazeliği bozmaz
        m.ayar.ayarla({"spot.taze_saat": 24.0}, "test")
        for k in ("TA", "TB", "TC"):
            m.fiyat.px[k], m.fiyat.lik[k] = 0.001, 50000.0
        eski = sinyal(m, izl, "TA", "taeski", 2000.0)
        m.db.x("UPDATE sinyal SET ts=ts-7200, karar='atlandi' WHERE id=?", (eski["id"],))
        kucuk = sinyal(m, izl, "TB", "tbkucuk", 900.0)
        m.db.x("UPDATE sinyal SET ts=ts-7200, karar='atlandi' WHERE id=?", (kucuk["id"],))
        cokeski = sinyal(m, izl, "TC", "tceski", 5000.0)
        m.db.x("UPDATE sinyal SET ts=ts-90000, karar='atlandi' WHERE id=?", (cokeski["id"],))
        sta, stb, stc = (sinyal(m, izl, k, k.lower() + "yeni", 4000.0) for k in ("TA", "TB", "TC"))
        for x in (sta, stb, stc):
            await m.spot_masa.sinyal(x, izl, True)
        ok(neden(m, sta) == "taze_degil", f"taze: 2 sa önce 2000$ alım varken girilmez ({neden(m, sta)})")
        ok(neden(m, stb) not in ("taze_degil",), f"taze: 900$ önceki alım tazeliği bozmaz ({neden(m, stb)})")
        ok(neden(m, stc) not in ("taze_degil",), f"taze: 25 sa önceki alım tazeliği bozmaz ({neden(m, stc)})")
        m.ayar.ayarla({"spot.taze_saat": 0.0}, "test")

        n = m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%kucuk_alim%' OR metin LIKE '%dusuk_likidite%'", (), 0)
        ok(n == 0, "küçük alım / düşük likidite olay günlüğünü doldurmaz")

        # 2 Kas: sabit kasa yüzdesi — her işlem kasanın %8'i, trader'ın alımı / koltuğu / oda_kat tutarı etkilemez
        m.ayar.ayarla({"spot.kasa_pct": 8.0, "spot.oda_kat": 2.0}, "test")
        for i, (mint, usd) in enumerate((("G", 3000.0), ("H", 25000.0), ("I", 6000.0))):
            m.fiyat.px[mint], m.fiyat.lik[mint] = 0.001, 50000.0
            tr = m.kayit.ekle("spot", f"O{i}", f"or{i}", f"O{i}", "test", durum="izleniyor", takip="zincir")
            kasa_usd = m.kasa.ozet("spot")["toplam_usd"]
            s = sinyal(m, tr, mint, f"o{i}", usd)
            await m.spot_masa.sinyal(s, tr, True)
            p = m.db.one("SELECT maliyet FROM pozisyon WHERE varlik=? AND defter='ana'", (mint,))
            bek = kasa_usd * 0.08 / SOL
            ok(p and abs(p["maliyet"] - bek) / bek < 0.02, f"%8 ({usd:.0f}$ alım): {p and p['maliyet']:.4f} SOL ~ {bek:.4f}")
        ok(m.spot_masa._oran() == 0.08, "oran sabit %8")
        s = sinyal(m, izl, "J", "j", 2500.0)
        m.fiyat.px["J"], m.fiyat.lik["J"] = 0.001, 50000.0
        await m.spot_masa.sinyal(s, izl, True)
        ok(neden(m, s) == "kucuk_alim", "3000$ eşiği aynı")
        m.ayar.ayarla({"spot.kasa_pct": 0}, "test")
        ok(m.spot_masa._oran() is None, "kasa_pct 0 -> eski boyut")

    print(f"{GECEN} geçti, {len(KALAN)} başarısız")
    sys.exit(1 if KALAN else 0)


if __name__ == "__main__":
    asyncio.run(main())
