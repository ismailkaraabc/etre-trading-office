"""Spot masası para yolu testleri (ağ yok): eşzamanlı girişte nakit ayırma, gerçek modda belirsiz satış / yarım kalmış
işlem kurtarma, mutabakatın okunamayan dolumu, sim'de geçici teklif hatası, gerçek ücret muhasebesi (24 Eki tarama 1).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_spot_gercek.py  (çıkış 0 = geçti)"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot import masa as MS  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir.jupiter import TeklifHata  # noqa: E402
from etre2.zincir.yurutucu import Yurutucu  # noqa: E402

GECEN, KALAN = 0, []
SOL = 100.0


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteFiyat:
    def __init__(self):
        self.px, self.bilgi = {}, {}

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return list(getattr(self, "risk", {}).get(mint, []))

    def token(self, mint):
        return {}


class SahteJup:
    def __init__(self, f):
        self.f, self.bekle, self.hata = f, 0.0, None
        self.satis_px: dict = {}                        # satış teklifinin fiyatı (okumadan farklı olabilir)

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if self.bekle:
            await asyncio.sleep(self.bekle)
        if self.hata:
            raise self.hata
        if giris.startswith("So1"):
            tok = ham / 1e9 * SOL / self.f.px[cikis]
            return {"outAmount": str(int(tok * 1e6)), "priceImpactPct": "0.001"}
        px = self.satis_px.get(giris, self.f.px[giris])
        return {"outAmount": str(int(ham / 1e6 * px / SOL * 1e9)), "priceImpactPct": "0.001"}


class SahteYurutucu:
    """Gerçek yürütücünün defter davranışı: islem satırı yazar, senaryoya göre sonuç döner."""

    def __init__(self, db):
        self.db, self.ucusta, self.satis = db, set(), []
        self.alim_sonuc = "tamam"
        self.satim_sonuc = "tamam"
        self.bal = 2.0

    async def bakiye(self):
        return self.bal

    def _tx(self, tur, pid, durum, sonuc=None):
        ham = {"mint": "M"}
        if sonuc:
            ham["sonuc"] = sonuc
        return self.db.ekle("islem", dict(pozisyon_id=pid, ts=time.time(), tur=tur, gercek=1, imza=f"imza{pid}{tur}",
                                          durum=durum, ham=ham))

    async def alim(self, mint, sol, pid=None, min_cikis=None):
        self.min_cikis = min_cikis
        if self.alim_sonuc == "hata":                     # gönderildi, sonra okuma hatası
            self._tx("tx_alim", pid, "gonderiliyor")
            raise RuntimeError("rpc tx okunamadı")
        if self.alim_sonuc == "tamam":
            d = {"miktar": 1000.0, "sol": -(sol + 0.00204 + 0.0001), "ucret": 0.0001, "kalan": 1000.0, "imza": "a"}
            return {"durum": "tamam", "islem_id": self._tx("tx_alim", pid, "tamam", d), "sonuc": d}
        return {"durum": "belirsiz", "islem_id": self._tx("tx_alim", pid, "belirsiz")}

    async def satim(self, mint, miktar, sol_tahmin, pid=None, kat=1.0, kayma_bps=None, birim=None):
        self.satis.append(pid)
        if self.satim_sonuc == "iptal":                   # gönderildi, sonra motor yeniden başlatıldı
            self._tx("tx_satim", pid, "gonderiliyor")
            raise asyncio.CancelledError()
        if self.satim_sonuc == "hata":                    # 11 Kas: gönderildi, sonra sıradan hata (RPC okuma)
            self._tx("tx_satim", pid, "gonderiliyor")
            raise RuntimeError("rpc okunamadı")
        if self.satim_sonuc == "tamam":
            d = {"miktar": 1000.0, "sol": 0.05 - 0.0001, "ucret": 0.0001, "kalan": 0.0, "imza": "s"}
            return {"durum": "tamam", "islem_id": self._tx("tx_satim", pid, "tamam", d), "sonuc": d}
        return {"durum": "belirsiz", "islem_id": self._tx("tx_satim", pid, "belirsiz")}


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.yurutucu = SahteYurutucu(self.db)
        self.spot_masa = SpotMasa(self)
        self.sonuclar = []

    def kadro_sonuc(self, taraf, tid, s):
        self.sonuclar.append((taraf, tid, s))


def sinyal(m, t, mint, uid, yon="buy", oran=None, fiyat=0.001):
    now = time.time()
    s = dict(uid=uid, taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon=yon, varlik=mint, sembol=mint,
             usd=100.0, fiyat_usd=fiyat, oran=oran, kaynak="zincir-ws")
    s["id"] = m.db.ekle("sinyal", s)
    return s


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("spot")
        t = m.kayit.ekle("spot", "W1", "tr1", "W1", "test", durum="oda", takip="zincir")
        t2 = m.kayit.ekle("spot", "W2", "tr2", "W2", "test", durum="oda", takip="zincir")
        for k in ("A", "B", "C", "D"):
            m.fiyat.px[k] = 0.001

        # ---------------- 1) eşzamanlı iki giriş, nakit yalnız birine yeter (sim)
        m.ayar.ayarla({"boyut.rezerv_sol": 1.92}, "test")          # serbest ≈ 0,08 SOL; işlem ≈ 0,052 SOL
        m.jup.bekle = 0.05
        sa, sb = sinyal(m, t, "A", "a1"), sinyal(m, t2, "B", "b1")
        await asyncio.gather(m.spot_masa.sinyal(sa, t, True), m.spot_masa.sinyal(sb, t2, True))
        kararlar = sorted(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (x["id"],)) or "acildi" for x in (sa, sb))
        ok(kararlar == ["acildi", "nakit_yok"], f"eşzamanlı girişte nakit ayrıldı ({kararlar})")
        ok(not m.spot_masa._ayri, "ayrımlar bırakıldı")
        m.jup.bekle = 0.0
        m.ayar.ayarla({"boyut.rezerv_sol": 0.03}, "test")

        # ---------------- 2) sim: geçici teklif hatası fiyatsız satışta −%100 yazmaz; rota yoksa sıfır gelir
        p = m.db.one("SELECT * FROM pozisyon WHERE durum='acik' LIMIT 1")
        m.jup.hata = TeklifHata("istek sınırı")
        await m.spot_masa._sat(p, 1.0, "fiyat_yok", 0.0, SOL)
        ok(m.db.one("SELECT durum FROM pozisyon WHERE id=?", (p["id"],))["durum"] == "acik", "geçici hata: pozisyon açık kaldı")
        m.jup.hata = TeklifHata("rota yok")
        await m.spot_masa._sat(p, 1.0, "stop", 0.001, SOL)          # 10 Kas: fiyat bilinse de teklifsiz "orta fiyattan satış" yok
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        dj = json.loads(q["durum_json"] or "{}")
        ok(q["durum"] == "acik" and dj.get("rota_yok_ts"), "rota yok: hemen sıfırlanmaz, sayaç başlar")
        dj["rota_yok_ts"] -= 1801
        m.db.guncelle("pozisyon", q["id"], {"durum_json": dj})
        await m.spot_masa._sat(q, 1.0, "fiyat_yok", 0.0, SOL)
        q = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(q["durum"] == "kapali" and (q["gelen"] or 0) == 0 and q["cikis_neden"] == "satilamaz", "rota 30 dk yok: sıfır gelirle 'satilamaz' kapandı")
        m.jup.hata = None

        # ---------------- 3) gerçek mod: belirsiz satış varken ikinci satış gönderilmez, mutabakatla uygulanır
        m.ayar.ayarla({"genel.mod_spot": "gercek"}, "test")
        m.kasa.zincir_bakiye["spot"] = 2.0
        sc = sinyal(m, t, "C", "c1")
        await m.spot_masa.sinyal(sc, t, True)
        pc = m.db.one("SELECT * FROM pozisyon WHERE varlik='C' AND gercek=1")
        ok(pc and pc["durum"] == "acik", "gerçek alım açıldı")
        ok(abs((pc["kira"] or 0) - 0.00204) < 1e-6 and abs((pc["ucret"] or 0) - 0.0001) < 1e-9, "gerçek alım: kira ve ücret ayrıldı")
        m.yurutucu.satim_sonuc = "belirsiz"
        await m.spot_masa._sat(pc, 1.0, "stop", 0.0007, SOL)
        await m.spot_masa._sat(pc, 1.0, "stop", 0.0007, SOL)
        ok(len(m.yurutucu.satis) == 1, f"bekleyen satış varken yeniden satılmadı ({len(m.yurutucu.satis)})")
        dj = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pc["id"],))["durum_json"])
        tx = dj["bekleyen_satis"]["tx"]
        ok(tx, "bekleyen satış tx numarasıyla yazıldı")
        d = {"miktar": 1000.0, "sol": 0.05 - 0.0001, "ucret": 0.0001, "kalan": 0.0, "imza": "s"}
        m.db.x("UPDATE islem SET durum='tamam', ham=? WHERE id=?", (json.dumps({"mint": "C", "sonuc": d}), tx))
        await m.spot_masa.belirsiz_coz()
        pc = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pc["id"],))
        ok(pc["durum"] == "kapali" and abs(pc["gelen"] - 0.05) < 1e-9, f"mutabakatla kapandı, brüt gelen ({pc['gelen']})")
        beklenen = 0.05 - pc["maliyet"] - pc["ucret"]
        ok(abs(pc["pnl"] - beklenen) < 1e-9 and abs(pc["ucret"] - 0.0002) < 1e-9, "satış ücreti bir kez sayıldı")

        # ---------------- 3b) 11 Kas: gönderim sonrası sıradan hata -> bekleyen satış izi korunur, sayaç artar, ikinci satış yok
        m.fiyat.px["H"] = 0.001
        await m.spot_masa.sinyal(sinyal(m, t, "H", "h1"), t, True)
        ph = m.db.one("SELECT * FROM pozisyon WHERE varlik='H' AND gercek=1")
        n0 = len(m.yurutucu.satis)
        m.yurutucu.satim_sonuc = "hata"
        await m.spot_masa._sat(ph, 1.0, "stop", 0.0007, SOL)
        djh = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (ph["id"],))["durum_json"])
        ok((djh.get("bekleyen_satis") or {}).get("tx") and djh.get("satis_hata_n") == 1,
           f"hata sonrası iz korundu ve sayaç 1 ({sorted(djh)})")
        djh["satis_hata_ts"] = 0                                  # bekleme dolmuş olsun
        m.db.guncelle("pozisyon", ph["id"], {"durum_json": djh})
        await m.spot_masa._sat(ph, 1.0, "stop", 0.0007, SOL)
        ok(len(m.yurutucu.satis) == n0 + 1, "iz varken ikinci satış gönderilmedi")
        m.yurutucu.satim_sonuc = "belirsiz"

        # ---------------- 4) çökme: gönderilmiş ama sonuçlanmamış alım ('aciliyor') kurtarılır; gönderilmemiş iptal
        eski = time.time() - MS.YARIM_SN - 5
        p1 = m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=t["id"], varlik="D", sembol="D",
                                        durum="aciliyor", acilis_ts=eski, gercek=1, maliyet=0.05, sinyal_id=sc["id"],
                                        durum_json={"sol": 0.05, "su": SOL, "fark": 0.0, "teklif": 1000.0}))
        p2 = m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=t["id"], varlik="E", sembol="E",
                                        durum="aciliyor", acilis_ts=eski, gercek=1, maliyet=0.05))
        ok(m.kasa.tutar("spot", trader_id=t2["id"])[1] is None, "kasa çalışıyor")
        txa = m.yurutucu._tx("tx_alim", p1, "belirsiz")
        await m.spot_masa.belirsiz_coz()
        r1 = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p1,))
        r2 = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p2,))
        ok(r1["durum"] == "belirsiz" and json.loads(r1["durum_json"])["tx"] == txa, "yarım alım belirsiz'e alındı")
        ok(r2["durum"] == "iptal" and r2["maliyet"] is None, "gönderilmemiş alım iptal, ayrım bırakıldı")
        d = {"miktar": 500.0, "sol": -(0.05 + 0.00204 + 0.0001), "ucret": 0.0001, "kalan": 500.0, "imza": "x"}
        m.db.x("UPDATE islem SET durum='tamam', ham=? WHERE id=?", (json.dumps({"mint": "D", "sonuc": d}), txa))
        await m.spot_masa.belirsiz_coz()
        r1 = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p1,))
        ok(r1["durum"] == "acik" and r1["kalan"] == 500.0 and abs(r1["maliyet"] - 0.05) < 1e-9, "kurtarılan alım açıldı")

        # ---------------- 5) belirsiz alım nakit/tavan hesabında ayrılmış sayılır, aynı token yeniden alınmaz
        m.db.guncelle("pozisyon", p1, {"durum": "belirsiz"})
        sd = sinyal(m, t2, "D", "d2")
        await m.spot_masa.sinyal(sd, t2, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sd["id"],)) == "acik_var", "belirsiz alımın tokeni yeniden alınmadı")
        m.kasa.zincir_bakiye["spot"] = 0.10                         # serbest 0,07; belirsiz 0,05 + işlem 0,0225 sığmaz
        sol, engel = m.kasa.tutar("spot")
        ok(engel == "nakit_yok", f"belirsiz alım nakitten düşüldü ({engel})")

        # ---------------- 6) numarası yazılamamış bekleyen satış (çökme) son tx_satim ile eşleşir
        m.kasa.zincir_bakiye["spot"] = 2.0
        m.db.guncelle("pozisyon", p1, {"durum": "acik", "durum_json": {"bekleyen_satis": {
            "tx": None, "ts": eski, "neden": "stop", "son": True, "sinyal": None}}})
        txs = m.yurutucu._tx("tx_satim", p1, "belirsiz")
        m.db.x("UPDATE islem SET ts=? WHERE id=?", (eski + 1, txs))
        await m.spot_masa.belirsiz_coz()
        b = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p1,))["durum_json"])["bekleyen_satis"]
        ok(b["tx"] == txs, "yarım satış tx'i bulundu")

        # ---------------- 7) yürütücü mutabakatı: onaylı ama okunamayan takas 'tamam' yazılmaz
        class Rpc:
            async def call(self, yontem, params, tries=None):
                return {"value": [{"confirmationStatus": "confirmed", "err": None}]}

            async def tx(self, imza, tries=None):
                return None

        class Cuz:
            adres = "BOT"

        y = Yurutucu(m.ayar, m.db, Rpc(), None, Cuz(), m.fiyat)
        i1 = m.db.ekle("islem", dict(ts=time.time() - 400, tur="tx_satim", gercek=1, imza="zz", durum="belirsiz",
                                     ham={"mint": "Q"}))
        await y.mutabakat()
        ok(m.db.one("SELECT durum FROM islem WHERE id=?", (i1,))["durum"] == "belirsiz", "okunamayan dolum belirsiz kaldı")
        await y.kapat()

        # ---------------- 7b) gönderimden sonra iptal / hata: iz korunur, token sahipsiz kalmaz
        for k in ("F", "G"):
            m.fiyat.px[k] = 0.001
        m.yurutucu.alim_sonuc = "tamam"
        sf = sinyal(m, t2, "F", "f1")
        await m.spot_masa.sinyal(sf, t2, True)
        pf = m.db.one("SELECT * FROM pozisyon WHERE varlik='F' AND gercek=1")
        m.yurutucu.satim_sonuc = "iptal"
        try:
            await m.spot_masa._sat(pf, 1.0, "stop", 0.0007, SOL)
            iptal = False
        except asyncio.CancelledError:
            iptal = True
        b = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pf["id"],))["durum_json"]).get("bekleyen_satis")
        ok(iptal and b and b.get("tx"), f"iptalde gönderilmiş satışın izi korundu ({b})")
        m.yurutucu.alim_sonuc = "hata"
        sg = sinyal(m, t2, "G", "g1")
        await m.spot_masa.sinyal(sg, t2, True)
        pg = m.db.one("SELECT * FROM pozisyon WHERE varlik='G' AND gercek=1")
        ok(pg["durum"] == "belirsiz" and json.loads(pg["durum_json"]).get("tx"), f"gönderim sonrası alım hatası belirsiz ({pg['durum']})")

        # ---------------- 7c) çıkış kuralı tek okuma sıçramasıyla değil, satış teklifiyle teyit edilir (CARDS, 24 Eki)
        m.ayar.ayarla({"genel.mod_spot": "sim"}, "test")
        m.fiyat.px["T"] = 0.001
        st_ = sinyal(m, t2, "T", "t1")
        await m.spot_masa.sinyal(st_, t2, True)
        pt = m.db.one("SELECT * FROM pozisyon WHERE varlik='T' AND gercek=0")
        ok(pt and pt["durum"] == "acik", "teyit testi pozisyonu açıldı")
        m.fiyat.px["T"] = 0.0006                       # tek düşük okuma: x 0,6 (stop eşiği 0,7)
        m.jup.satis_px["T"] = 0.00098        # satılabilir fiyat normal
        await m.spot_masa.izle()
        await m.spot_masa.hizli()
        ok(m.db.one("SELECT durum FROM pozisyon WHERE id=?", (pt["id"],))["durum"] == "acik", "sahte düşük okuma stop'u tetiklemedi")
        m.jup.satis_px.pop("T")              # teklif de düşük: gerçek düşüş
        await m.spot_masa.izle()
        q = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (pt["id"],))
        ok(q["durum"] == "kapali" and q["cikis_neden"] == "stop", "teklif de düşükse stop çalıştı")

        # ---------------- 7d) rug koruması: riskli token ve geri satılamayan token alınmaz (2 Kas)
        for k in ("R1", "R2", "R3"):
            m.fiyat.px[k] = 0.001
        m.fiyat.risk = {"R1": ["kalici_temsilci", "mint_yetkisi"], "R3": ["mint_yetkisi"]}
        s1 = sinyal(m, t2, "R1", "r1")
        await m.spot_masa.sinyal(s1, t2, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (s1["id"],)) == "riskli_token", "kalıcı temsilcili token atlandı")
        m.jup.satis_px["R2"] = 0.0005                  # geri satış yarı fiyatına: gidiş-dönüş −%50
        s2 = sinyal(m, t2, "R2", "r2")
        await m.spot_masa.sinyal(s2, t2, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (s2["id"],)) == "satilamaz", "geri satılamayan token atlandı")
        m.jup.satis_px["R3"] = 0.00099                 # normal havuz
        s3 = sinyal(m, t2, "R3", "r3")
        await m.spot_masa.sinyal(s3, t2, True)
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (s3["id"],)) == "acildi", "yalnız mint yetkili (etiket) token açıldı")
        from etre2.fiyat import risk_bayraklari
        ok(risk_bayraklari({"mintAuthority": "X", "extensions": [{"extension": "permanentDelegate", "state": {"delegate": "D"}},
                            {"extension": "transferHook", "state": {"programId": None}}]}) == ["mint_yetkisi", "kalici_temsilci"],
           "bayrak ayrıştırma (boş kanca bayrak değil)")

        # ---------------- 8) yardımcılar
        g, u = MS._gercek_satis({"sol": 0.0499, "ucret": 0.0001})
        ok(abs(g - 0.05) < 1e-12 and u == 0.0001, "gerçek satış brüt gelen")
        ok(MS._rota_yok(TeklifHata("rota yok")) and not MS._rota_yok(TeklifHata("istek sınırı")), "rota yok ayrımı")
        m.db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
