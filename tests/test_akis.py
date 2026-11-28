"""Uçtan uca akış testi (ağ yok): gerçek masa/lab/kasa/kadro/metin kodu + sahte fiyat, Jupiter ve Hyperliquid.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_akis.py  (çıkış 0 = geçti)"""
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
from etre2.kadro import Kadro  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.spot.lab import SpotLab  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.telegram import metin as MT  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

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
        self.px = {}
        self.bilgi = {}
        self._sol = (time.time(), SOL)

    async def sol_usd(self):
        return SOL

    def sol_usd_hizli(self):
        return SOL

    async def fiyatlar(self, mintler, oncelik="lab"):
        return {m: self.px[m] for m in mintler if m in self.px}

    async def dex(self, mintler):
        return {m: {"fiyat": self.px[m], "likidite": 50000, "sembol": "TST", "ts": time.time()} for m in mintler
                if m in self.px}

    async def ondalik(self, mint):
        return 6, "Tokenkeg"

    async def guvenlik(self, mint):
        return list(getattr(self, "risk", {}).get(mint, []))

    def token(self, mint):
        return {}

    def bilgi_kaydet(self, mint):
        pass

    def mumlar(self, *a, **k):
        return []

    async def gt_doldur(self, *a, **k):
        return 0


class SahteJup:
    def __init__(self, f):
        self.f = f

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        if giris.startswith("So1"):          # SOL -> token: fiyat = px$, 6 ondalık
            tok = ham / 1e9 * SOL / self.f.px[cikis]
            return {"outAmount": str(int(tok * 1e6)), "priceImpactPct": "0.001"}
        sol = ham / 1e6 * self.f.px[giris] / SOL
        return {"outAmount": str(int(sol * 1e9)), "priceImpactPct": "0.001"}


class SahteHL:
    def __init__(self):
        self.mids = {"BTC": 100.0}
        self.mids_ts = time.time()

    async def mid(self, coin):
        return self.mids.get(coin)

    async def tum_mid(self):
        return self.mids


def yeni(s, **k):
    d = {a: b for a, b in s.items() if a != 'id'}
    d.update(k)
    return d


class M:
    """Motor yerine geçen ince bağlam (gerçek bileşenler + sahte dış dünya)."""

    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.fiyat = SahteFiyat()
        self.jup = SahteJup(self.fiyat)
        self.hl = SahteHL()
        self.hl_meta = {"BTC": {"maks_kaldirac": 50, "funding": 0.0000125}}
        self.dolum = Dolum()
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.spot_masa = SpotMasa(self)
        self.spot_lab = SpotLab(self)
        self.kal_masa = KaldiracMasa(self)
        self.kal_lab = KaldiracLab(self)
        self.kadro = {"spot": Kadro(self, "spot"), "kaldirac": Kadro(self, "kaldirac")}
        self.sonuclar = []

    def kadro_sonuc(self, taraf, tid, s):
        self.sonuclar.append((taraf, tid, s))
        self.kadro[taraf].ana_sonuc(tid, s)

    def kadro_lab_sonuc(self, taraf, tid):
        pass


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.kasa.baslat("spot")
        m.kasa.baslat("kaldirac")
        t = m.kayit.ekle("spot", "W1", "deneme_trader", "W1", "test", durum="oda", takip="zincir")
        now = time.time()
        # ---------------- spot giriş
        m.fiyat.px["MINT"] = 0.001
        s = dict(uid="u1", taraf="spot", trader_id=t["id"], ts=now, alinan_ts=now, yon="buy", varlik="MINT",
                 sembol="TST", usd=300.0, fiyat_usd=0.001, oran=None, kaynak="zincir-ws")
        s["id"] = m.db.ekle("sinyal", s)
        await m.spot_masa.sinyal(s, t, True)
        p = m.db.one("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana'")
        ok(p and p["durum"] == "acik", "spot pozisyon açıldı")
        ok(0.04 < (p["maliyet"] or 0) < 0.08, f"spot tutar makul ({p and p['maliyet']})")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE tur='acilis'") == 1, "açılış olayı")
        # bant dışı ikinci sinyal (başka token, fiyat %3 yukarıda)
        m.fiyat.px["MINT2"] = 0.00103
        s2 = yeni(s, uid="u2", varlik="MINT2", fiyat_usd=0.001)
        s2["id"] = m.db.ekle("sinyal", s2)
        await m.spot_masa.sinyal(s2, t, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (s2["id"],)) == "bant_ust", "bant üstü atlandı")
        s3 = yeni(s, uid="u3", varlik="MINT2", fiyat_usd=None)
        s3["id"] = m.db.ekle("sinyal", s3)
        await m.spot_masa.sinyal(s3, t, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (s3["id"],)) == "bant_bilinmiyor", "fiyatsız sinyal atlandı")
        # ---------------- fiyat 1,6x -> ana para
        m.fiyat.px["MINT"] = 0.0016
        await m.spot_masa.izle()
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(p["ana_para"] == 1 and p["durum"] == "acik" and abs(p["kalan"] / p["miktar"] - 1 / 3) < 0.01, "ana para alındı (2/3)")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE tur='kismi'") == 1, "kısmi satış olayı")
        # ---------------- trader tamamını sattı -> ayna kapanış
        s4 = yeni(s, uid="u4", yon="sell", oran=1.0, fiyat_usd=0.0015)
        s4["id"] = m.db.ekle("sinyal", s4)
        await m.spot_masa.sinyal(s4, t, False)
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(p["durum"] == "kapali" and p["cikis_neden"] == "trader_satti" and (p["pnl"] or 0) > 0, "ayna ile kapandı, kârda")
        o = m.kasa.ozet("spot")
        ok(abs(o["toplam"] - (2.0 + p["pnl"])) < 1e-6, f"kasa = başlangıç + kâr ({o['toplam']:.6f})")
        # ---------------- stop
        m.fiyat.px["MINT3"] = 0.002
        s5 = yeni(s, uid="u5", varlik="MINT3", fiyat_usd=0.002)
        s5["id"] = m.db.ekle("sinyal", s5)
        await m.spot_masa.sinyal(s5, t, True)
        m.fiyat.px["MINT3"] = 0.0012
        await m.spot_masa.izle()
        p3 = m.db.one("SELECT * FROM pozisyon WHERE varlik='MINT3' AND defter='ana'")
        ok(p3["durum"] == "kapali" and p3["cikis_neden"] == "stop" and p3["pnl"] < 0, "stop ile kapandı")
        ok(len(m.sonuclar) == 2, "kadroya iki ana defter sonucu bildirildi")
        # ---------------- metinler
        for oo in m.db.q("SELECT * FROM olay WHERE tur IN ('acilis','kapanis','kismi')"):
            ok(bool(MT.olay_metni(oo, m.kayit)), f"telegram metni {oo['tur']}")
        # ---------------- lab gölge
        m.fiyat.px["LABM"] = 0.01
        s6 = yeni(s, uid="u6", varlik="LABM", fiyat_usd=0.01)
        s6["id"] = m.db.ekle("sinyal", s6)
        await m.spot_lab.sinyal(s6, t, True)
        m.fiyat.px["LABM"] = 0.0065
        await m.spot_lab.izle()
        ok(not m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE kol='ana'"), "lab: tek okumalık −%35 hemen işlenmez (10 Kas teyit)")
        await m.spot_lab.izle()                          # ikinci okuma aynı yönde: teyit, stop işlenir
        ok(m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE kol='ana'") == 1, "lab gölge stop sonucu yazıldı")
        # 19 Kas: yeni gölgede yalnız aktif kollar (kurallar.SPOT_AKTIF_KOLLAR) açılır
        kl = {r["kol"] for r in m.db.q("SELECT DISTINCT kol FROM lab_sonuc")}
        ok({"ana", "stop30"} <= kl and not kl & {"stop20", "zirve50", "erken35"}, f"lab kolları sonuçlandı ({sorted(kl)})")
        m.fiyat.px["LABESKI"] = 0.01                     # 5 dk önceki alım (akış birikimi) gölgeye alınmaz
        s6b = yeni(s, uid="u6b", varlik="LABESKI", fiyat_usd=0.01, ts=time.time() - 300)
        s6b["id"] = m.db.ekle("sinyal", s6b)
        await m.spot_lab.sinyal(s6b, t, True)
        ok(not m.db.val("SELECT COUNT(*) FROM pozisyon WHERE defter='lab' AND varlik='LABESKI'"), "lab: geç sinyal gölgeye alınmadı")
        # 23 Eki: eski/düşük fiyatla trader'ın altından girilmez (sahte kâr) -> giriş = trader fiyatı, bant içi
        m.fiyat.px["LABTAB"] = 0.006
        m.fiyat.bilgi["LABTAB"] = {"fiyat": 0.001, "ts": time.time()}       # önbellekteki eski fiyat kullanılmamalı
        s6c = yeni(s, uid="u6c", varlik="LABTAB", fiyat_usd=0.01)
        s6c["id"] = m.db.ekle("sinyal", s6c)
        await m.spot_lab.sinyal(s6c, t, True)
        pt = m.db.one("SELECT giris_fiyat, durum_json FROM pozisyon WHERE defter='lab' AND varlik='LABTAB'")
        djt = json.loads(pt["durum_json"])
        ok(abs(pt["giris_fiyat"] - 0.01) < 1e-12 and djt["taban"] and djt["bant"] == 1, f"lab: trader fiyatı taban ({pt['giris_fiyat']})")
        m.db.x("UPDATE pozisyon SET durum_json=? WHERE defter='lab' AND varlik='LABTAB'", (json.dumps({**djt, "bayat": 1}),))
        m.fiyat.px["LABTAB"] = 0.005
        await m.spot_lab.izle()
        await m.spot_lab.izle()                          # 10 Kas: tek okuma teyidi (ikinci tur)
        ok(m.db.val("SELECT COUNT(*) FROM lab_sonuc l JOIN pozisyon p ON p.id=l.pozisyon_id WHERE p.varlik='LABTAB'"
                    " AND l.kol='ana:bayat:gec'") == 1, "lab: bayat gölge ':bayat:gec' koluyla yazılır")
        # ---------------- art arda iki zarar -> aday (MINT3 stop + MINT4 zarar)
        ok(m.kayit.get(t["id"])["durum"] == "oda", "tek zarar (kâr + stop): odada kalır")
        m.fiyat.px["MINT4"] = 0.002
        s7 = yeni(s, uid="u7", varlik="MINT4", fiyat_usd=0.002)
        s7["id"] = m.db.ekle("sinyal", s7)
        m.spot_masa.son_alimlar.clear()
        await m.spot_masa.sinyal(s7, m.kayit.get(t["id"]), True)
        m.fiyat.px["MINT4"] = 0.0011
        await m.spot_masa.izle()
        ok(m.kayit.get(t["id"])["durum"] == "aday", "üst üste 2 zarar -> aday kadro")
        m.fiyat.px["MINT5"] = 0.002
        s8 = yeni(s, uid="u8", varlik="MINT5", fiyat_usd=0.002)
        s8["id"] = m.db.ekle("sinyal", s8)
        await m.spot_masa.sinyal(s8, m.kayit.get(t["id"]), True)
        ok(m.db.val("SELECT COUNT(*) FROM pozisyon WHERE varlik='MINT5' AND defter='ana'") == 0,
           "aday kadrodaki trader kopyalanmaz")
        # 22 Eki: fiyatsız AKIŞ alımı 15 sn içinde bantsız girer; daha geçse atlanır; fiyatlı zincir sinyali 60 sn geç
        # gelse de bant içindeyse girer (sınır 120 sn). ayrı trader (trader tavanı etkilenmesin)
        t9 = m.kayit.ekle("spot", "W9", "gecikme_trader", "W9", "test", durum="oda", takip="zincir")
        m.fiyat.px["AK1"] = m.fiyat.px["AK2"] = m.fiyat.px["ZG1"] = 0.001
        sa = yeni(s, uid="ak1", trader_id=t9["id"], varlik="AK1", fiyat_usd=None, kaynak="akis", ts=time.time() - 5)
        sa["id"] = m.db.ekle("sinyal", sa)
        await m.spot_masa.sinyal(sa, t9, True)
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (sa["id"],)) == "acildi", "akış fiyatsız 5 sn: açıldı")
        sb = yeni(s, uid="ak2", trader_id=t9["id"], varlik="AK2", fiyat_usd=None, kaynak="akis", ts=time.time() - 20)
        sb["id"] = m.db.ekle("sinyal", sb)
        await m.spot_masa.sinyal(sb, t9, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sb["id"],)) == "gec_sinyal", "akış fiyatsız 20 sn: geç")
        sz = yeni(s, uid="zg1", trader_id=t9["id"], varlik="ZG1", fiyat_usd=0.001, ts=time.time() - 60)
        sz["id"] = m.db.ekle("sinyal", sz)
        await m.spot_masa.sinyal(sz, t9, True)
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (sz["id"],)) == "acildi", "fiyatlı 60 sn geç ama bant içinde: açıldı")
        # 26 Eki: kalabalık token — son 10 dk'da 2+ başka trader aldıysa girilmez (kendi önceki alımı sayılmaz)
        m.ayar.ayarla({"spot.maks_uzlasi": 2}, kim="test")
        m.fiyat.px["KL1"] = m.fiyat.px["KL2"] = 0.001
        for i, (tid, var, dt) in enumerate([(t["id"], "KL1", 120), (t9["id"], "KL1", 1200), (t["id"], "KL2", 60)]):
            m.db.ekle("sinyal", yeni(s, uid=f"kl_on{i}", trader_id=tid, varlik=var, ts=time.time() - dt))
        tk = m.kayit.ekle("spot", "WK", "kalabalik_trader", "WK", "test", durum="oda", takip="zincir")
        sk = yeni(s, uid="kl1", trader_id=tk["id"], varlik="KL1", ts=time.time())
        sk["id"] = m.db.ekle("sinyal", sk)
        await m.spot_masa.sinyal(sk, tk, True)
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (sk["id"],)) == "acildi", "kalabalık: 10 dk içinde 1 trader -> açıldı")
        m.db.ekle("sinyal", yeni(s, uid="kl_on3", trader_id=t9["id"], varlik="KL2", ts=time.time() - 30))
        sk2 = yeni(s, uid="kl2", trader_id=tk["id"], varlik="KL2", ts=time.time())
        sk2["id"] = m.db.ekle("sinyal", sk2)
        await m.spot_masa.sinyal(sk2, tk, True)
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sk2["id"],)) == "kalabalik", "kalabalık: 2 trader -> atlandı")
        m.ayar.ayarla({"spot.maks_uzlasi": 0}, kim="test")
        m.kayit.durum(tk["id"], "elendi", "test")
        m.kayit.durum(t9["id"], "elendi", "test")
        # ---------------- kaldıraç
        k = m.kayit.ekle("kaldirac", "0xabc", "hl_trader", "0xabc", "test", durum="oda", takip="hl")
        e = {"adres": "0xabc", "coin": "BTC", "eylem": "open", "yon": "long", "once": 0.0, "sonra": 2.0, "px": 100.0,
             "giris": 100.0, "kaldirac": 10, "ts": time.time(), "kaynak": "hl-ws", "katman": "oda"}
        sid = m.db.ekle("sinyal", dict(uid="h1", taraf="kaldirac", trader_id=k["id"], ts=e["ts"], yon="open", varlik="BTC"))
        await m.kal_masa.olay(e, k, sid)
        await m.kal_lab.olay(e, k, sid)
        kp = m.db.one("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'")
        ok(kp and kp["durum"] == "acik" and kp["kaldirac"] == 5.0, "kaldıraç açıldı, tavan 5x")
        ok(m.db.val("SELECT karar FROM sinyal WHERE id=?", (sid,)) == "acildi", "kaldıraç kararı sinyale yazıldı")
        ok(kp["likidasyon"] and 80 < kp["likidasyon"] < 82, "likidasyon fiyatı ~%19 aşağıda")
        m.hl.mids["BTC"] = 102.0
        await m.kal_masa.izle()
        e2 = dict(e, eylem="reduce", once=2.0, sonra=1.0)
        await m.kal_masa.olay(e2, k, sid)
        kp = m.db.one("SELECT * FROM pozisyon WHERE id=?", (kp["id"],))
        ok(kp["durum"] == "acik" and abs(kp["kalan"] / kp["miktar"] - 0.5) < 0.01, "trader yarıya indirdi -> biz de")
        ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sid,)) == "azaltma", "azaltma kararı sinyale yazıldı")
        e3 = dict(e, eylem="close", once=1.0, sonra=0.0)
        await m.kal_masa.olay(e3, k, sid)
        await m.kal_lab.olay(e3, k, sid)
        kp = m.db.one("SELECT * FROM pozisyon WHERE id=?", (kp["id"],))
        ok(kp["durum"] == "kapali" and kp["cikis_neden"] == "trader_kapatti" and kp["pnl"] > 0, "kaldıraç kapandı, kârda")
        ok(abs(m.kasa.ozet("kaldirac")["toplam_usd"] - (200.0 + kp["pnl"])) < 1e-6, "kaldıraç kasası tutarlı")
        ok(m.db.val("SELECT COUNT(*) FROM lab_sonuc WHERE taraf='kaldirac' AND kol='ana'") == 1, "kaldıraç gölge sonucu")
        # likidasyon
        e4 = dict(e, ts=time.time() + 400)
        m.kal_masa.cikis_ts.clear()
        m.hl.mids["BTC"] = 100.0
        await m.kal_masa.olay(e4, k, sid)
        m.hl.mids["BTC"] = 70.0
        await m.kal_masa.izle()
        kl = m.db.one("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' ORDER BY id DESC LIMIT 1")
        ok(kl["durum"] == "kapali" and kl["cikis_neden"] in ("likidasyon", "stop"), f"büyük düşüşte kapandı ({kl['cikis_neden']})")
        # parça parça dolan emir: 1 -> 10 -> 30 -> 60 (21 Ekim PUMP/NEAR hatası) — teminat giriş × ekleme_kat'ta durur
        m.kal_masa.cikis_ts.clear()
        m.hl.mids["ETH"] = 50.0
        m.hl_meta["ETH"] = {"maks_kaldirac": 20, "funding": 0.0}
        ep = dict(e, coin="ETH", px=50.0, giris=50.0, once=0.0, sonra=1.0, ts=time.time())
        await m.kal_masa.olay(ep, k, sid)
        pe = m.db.one("SELECT * FROM pozisyon WHERE varlik='ETH' AND defter='ana' AND durum='acik'")
        m0 = pe["maliyet"]
        for a, b in ((1.0, 10.0), (10.0, 30.0), (30.0, 60.0)):
            await m.kal_masa.olay(dict(ep, eylem="increase", once=a, sonra=b), k, sid)
        pe = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pe["id"],))
        ok(pe["maliyet"] <= m0 * 2 + 1e-6 and pe["maliyet"] > m0 * 1.5,
           f"ekleme tavanı 2x ({m0:.2f}$ -> {pe['maliyet']:.2f}$)")
        ok(pe["maliyet"] <= m.kasa.ozet("kaldirac")["toplam_usd"] * 0.10 + 1e-6, "tek pozisyon kasanın %10'unu geçmez")
        m.hl.mids["ETH"] = 49.0
        m.db.meta_yaz("kal_karda_kapat", 1)
        await m.kal_masa.izle()
        pe = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pe["id"],))
        ok(pe["durum"] == "acik" and not m.db.meta("kal_karda_kapat"), "kârdakileri kapat: zarardaki açık kalır")
        m.hl.mids["ETH"] = 52.0
        m.db.meta_yaz("kal_karda_kapat", 1)
        await m.kal_masa.izle()
        pe = m.db.one("SELECT * FROM pozisyon WHERE id=?", (pe["id"],))
        ok(pe["durum"] == "kapali" and pe["cikis_neden"] == "elle_kar" and pe["pnl"] > 0, "kârdakileri kapat: kârdaki kapandı")
        # 10$ altı azaltmalar birikir (Hyperliquid en küçük emir 10$), 10$'ı geçince tek emirle uygulanır
        m.kal_masa.cikis_ts.clear()
        m.hl.mids["SOLX"] = 10.0
        m.hl_meta["SOLX"] = {"maks_kaldirac": 20, "funding": 0.0}
        es = dict(e, coin="SOLX", px=10.0, giris=10.0, once=0.0, sonra=100.0, ts=time.time())
        await m.kal_masa.olay(es, k, sid)
        ps = m.db.one("SELECT * FROM pozisyon WHERE varlik='SOLX' AND defter='ana' AND durum='acik'")
        deger0, b0 = ps["kalan"] * 10.0, ps["kalan"]
        boy = 100.0
        await m.kal_masa.olay(dict(es, eylem="reduce", once=boy, sonra=boy * 0.9), k, sid)
        boy *= 0.9
        ps = m.db.one("SELECT * FROM pozisyon WHERE id=?", (ps["id"],))
        ok(abs(ps["kalan"] - b0) < 1e-9, f"küçük azaltma bekler ({deger0 * 0.1:.1f}$ < 10$)")
        for _ in range(8):
            await m.kal_masa.olay(dict(es, eylem="reduce", once=boy, sonra=boy * 0.9), k, sid)
            boy *= 0.9
        ps = m.db.one("SELECT * FROM pozisyon WHERE id=?", (ps["id"],))
        ok(ps["durum"] == "kapali" or ps["kalan"] < b0 * 0.75, "biriken azaltma uygulandı")
        az = m.db.q("SELECT miktar*fiyat v FROM islem WHERE pozisyon_id=? AND tur IN ('azaltma','kapanis')", (ps["id"],))
        ok(az and all(x["v"] >= 10.0 - 1e-6 for x in az), "her azaltma emri ≥10$")
        for oo in m.db.q("SELECT * FROM olay WHERE taraf='kaldirac' AND tur IN ('acilis','kapanis','kismi')"):
            ok(bool(MT.olay_metni(oo, m.kayit)), f"kaldıraç metni {oo['tur']}")
        # ---------------- oda 10–20 (21 Ekim): tavan 20; oda < 10 iken boşluk yalnız sıkı deneme şartıyla dolar
        import time as _t
        puan = {t["id"]: 90}
        for i in range(22):
            tt = m.kayit.ekle("spot", f"OW{i}", f"oda_{i}", f"OW{i}", "test", durum="oda", takip="zincir")
            puan[tt["id"]] = 50 + i
        dn = m.kayit.ekle("spot", "DN1", "deneme_1", "DN1", "test", durum="deneme", takip="zincir")
        puan[dn["id"]] = 99
        once = [x["id"] for x in m.kayit.liste("spot", ("oda",))]
        m.kadro["spot"]._oda(puan)
        odadakiler = {x["id"] for x in m.kayit.liste("spot", ("oda",))}
        ok(len(odadakiler) == 20, f"oda tavanı 20 ({len(odadakiler)})")
        dusuk = sorted(once, key=lambda i: puan.get(i, 0))[:len(once) - 20]
        ok(not (set(dusuk) & odadakiler) and all(m.kayit.get(i)["durum"] == "aday" for i in dusuk), f"en düşük {len(dusuk)} puanlı adaya döndü")
        ok(m.kayit.get(dn["id"])["durum"] == "aday" and not m.kayit.liste("spot", ("deneme",)), "oda doluyken deneme yok")
        # odayı 6 kişiye indir; adaylar: iyi (3 gölge 3 kârlı), uç kazanç (−40,−40,+200), testsiz, cüzdansız
        for x in sorted(m.kayit.liste("spot", ("oda",)), key=lambda x: puan.get(x["id"], 0))[:14]:
            m.kayit.durum(x["id"], "elendi", "test")
        for x in m.kayit.liste("spot", ("aday",)):
            m.kayit.durum(x["id"], "elendi", "test")
        now = _t.time()

        def aday_kur(kod, sonuclar, cuzdan=True, p=80):
            a = m.kayit.ekle("spot", kod, kod, kod if cuzdan else None, "test", durum="aday", takip="zincir")
            m.db.x("UPDATE trader SET lab_giris_ts=? WHERE id=?", (now - 3600, a["id"]))
            for j, r in enumerate(sonuclar):
                m.db.x("INSERT INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,kaynak) VALUES (?,?,?,?,?,?,?,?)",
                       (900000 + a["id"] * 10 + j, "spot", a["id"], "ana", r, now - 3000 + j, now - 2000 + j, "v2"))
            m.db.ekle("sinyal", dict(uid=f"dn_{kod}", taraf="spot", trader_id=a["id"], ts=now - 600, yon="buy", varlik="X"))
            puan[a["id"]] = p
            return a["id"]
        iyi = aday_kur("DIYI", [0.10, 0.05, 0.20], p=85)
        uc = aday_kur("DUC", [-0.40, -0.40, 2.00], p=95)
        testsiz = aday_kur("DTS", [], p=97)
        cuzsuz = aday_kur("DCZ", [0.1, 0.1, 0.1], cuzdan=False, p=96)
        m.kayit.yenile()
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(iyi)["durum"] == "deneme", "sıkı şartı geçen aday deneme koltuğunda")
        ok(m.kayit.get(uc)["durum"] == "aday", "tek uç kazançla şart geçilmez")
        ok(m.kayit.get(testsiz)["durum"] == "aday" and m.kayit.get(cuzsuz)["durum"] == "aday", "testsiz/cüzdansız dolgu yok")
        ok(len(m.kayit.liste("spot", ("deneme",))) == 1, "yetmeyen koltuk boş kalır")
        # 22 Eki: cüzdansız aday TAM oda testini geçerse (6 gölge) akışla deneme koltuğuna girer; cüzdan gelince odaya
        czd = aday_kur("DCZ6", [0.14, 0.15, 0.03, 0.30, 0.70, 0.07], cuzdan=False, p=60)
        m.kayit.yenile()
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(czd)["durum"] == "deneme" and "cüzdansız" in (m.kayit.get(czd)["durum_neden"] or ""),
           "cüzdansız ama oda testini geçen deneme koltuğunda (akışla)")
        ok(m.kayit.get(cuzsuz)["durum"] == "aday", "cüzdansız + yalnız deneme şartı (3 gölge) yetmez")
        m.db.x("UPDATE trader SET cuzdan=? WHERE id=?", ("DCZ6W", czd))
        m.kayit.yenile()
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(czd)["durum"] == "oda", "cüzdan bulununca deneme -> normal oda üyesi")
        m.kayit.durum(czd, "elendi", "test")
        czd2 = aday_kur("DCZ7", [0.14, 0.15, 0.03, 0.30, 0.70, 0.07], cuzdan=False, p=59)
        m.kayit.yenile()
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(czd2)["durum"] == "deneme", "ikinci cüzdansız deneme")
        m.ayar.data["lab_spot"]["cuzdansiz_deneme"] = False
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(czd2)["durum"] == "aday", "ayar kapalı: cüzdansız deneme koltuğu bırakır")
        m.ayar.data["lab_spot"]["cuzdansiz_deneme"] = True
        m.kayit.durum(czd2, "elendi", "test")
        # 22 Eki (sim): deneme_izlenen + deneme_n 2 + deneme_kazanma 0 -> eşik altı izlenen, 2 gölge toplam artıyla deneme
        izl = aday_kur("DIZ2", [0.20, -0.05], p=30)
        m.db.x("UPDATE trader SET durum='izleniyor' WHERE id=?", (izl,))
        m.kayit.yenile()
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(izl)["durum"] == "izleniyor", "varsayılan: izlenen deneme almaz")
        m.ayar.data["lab_spot"].update(deneme_izlenen=True, deneme_n=2, deneme_kazanma=0.0)
        m.kadro["spot"]._oda(puan)
        ok(m.kayit.get(izl)["durum"] == "deneme", "gevşek ayar: izlenen 2 gölge toplam artı -> deneme")
        m.ayar.data["lab_spot"].update(deneme_izlenen=False, deneme_n=3, deneme_kazanma=0.667)
        m.kayit.durum(izl, "elendi", "test")
        # 24 Eki: kullanıcı komutu (meta spot_oda_yeniden_sec): oda testini geçmeyen oda üyesi adaya, geçen kalır, tek seferlik
        for x in m.kayit.liste("spot", ("oda",)):
            m.kayit.durum(x["id"], "elendi", "test")
        gecen = aday_kur("YSG", [0.14, 0.15, 0.03, 0.30, 0.70, 0.07])
        kalmaz = aday_kur("YSK", [0.50, -0.30, -0.20, -0.25, 0.10, -0.15])
        m.db.x("UPDATE trader SET durum='oda' WHERE id IN (?,?)", (gecen, kalmaz))
        m.kayit.yenile()
        ok(m.kadro["spot"]._yeniden_sec() == [], "yeniden seçim: komut yokken bir şey yapmaz")
        m.db.meta_yaz("spot_oda_yeniden_sec", 1)
        dusen = m.kadro["spot"]._yeniden_sec()
        ok(dusen == [kalmaz] and m.kayit.get(kalmaz)["durum"] == "aday" and m.kayit.get(gecen)["durum"] == "oda",
           f"yeniden seçim: testi geçmeyen adaya, geçen odada ({dusen})")
        ok(not m.db.meta("spot_oda_yeniden_sec"), "yeniden seçim komutu tek seferlik")
        for x in (gecen, kalmaz):
            m.kayit.durum(x, "elendi", "test")
        # 24 Eki: koltuk_engeli — adayın neden koltukta olmadığı (panel), koltuk kuralıyla aynı şartlar
        az = aday_kur("KE1", [0.2])
        tam = aday_kur("KE2", [0.14, 0.15, 0.03, 0.30, 0.70, 0.07])
        bos_kal = aday_kur("KE3", [0.2, 0.2, 0.2])
        m.db.x("UPDATE sinyal SET ts=? WHERE trader_id=?", (now - 3 * 86400, bos_kal))
        m.kayit.yenile()
        e1, e2, e3 = (m.kadro["spot"].koltuk_engeli(m.kayit.get(x)) for x in (az, tam, bos_kal))
        ok("girişten beri 1 gölge" in e1, f"koltuk engeli: az gölge ({e1})")
        ok("oda testini geçti" in e2, f"koltuk engeli: tam test geçen ({e2})")
        ok("alım yok" in e3, f"koltuk engeli: boşta ({e3})")
        for x in (az, tam, bos_kal):
            m.kayit.durum(x, "elendi", "test")
        # 24 Eki: son 3 günde FOMO liderliğinde (ya da HL ilk 150'de) görünen trader kapasite tahliyesinden korunur
        Kd = m.kadro["spot"]
        ok(Kd._liderde({"param": json.dumps({"lider": {"7d": {"sira": 40, "ts": now - 3600}}})}, now), "liderlik: FOMO 7g son 3 gün korunur")
        ok(not Kd._liderde({"param": json.dumps({"lider": {"30d": {"sira": 40, "ts": now - 5 * 86400}}})}, now), "liderlik: 5 gün önce görülen korunmaz")
        ok(Kd._liderde({"param": json.dumps({"lider_sira": 120, "lider_ts": now - 3600})}, now), "liderlik: HL ilk 150 korunur")
        ok(not Kd._liderde({"param": json.dumps({"lider_sira": 900, "lider_ts": now - 3600})}, now), "liderlik: HL 900. korunmaz")
        ok(not Kd._liderde({"param": None}, now), "liderlik: bilgi yoksa korunmaz")
        izl_say = len(m.kayit.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        lid = m.kayit.ekle("spot", "LID1", "lider1", None, "test")
        sira = m.kayit.ekle("spot", "LID2", "siradan", None, "test")
        m.db.x("UPDATE trader SET eklenme_ts=? WHERE id IN (?,?)", (now - 5 * 86400, lid["id"], sira["id"]))
        m.kayit.param_yaz(lid["id"], 1, {"lider": {"7d": {"sira": 3, "ts": now}}})
        m.kayit.yenile()
        eski_max = m.ayar.data["lab_spot"].get("izle_max")
        m.ayar.data["lab_spot"]["izle_max"] = izl_say + 1
        Kd._kapasite({lid["id"]: 1, sira["id"]: 2}, {})
        ok(m.kayit.get(lid["id"])["durum"] == "izleniyor" and m.kayit.get(sira["id"])["durum"] == "cikarildi",
           "kapasite: liderlikteki kalır, sıradan (daha yüksek puanlı) çıkarılır")
        m.ayar.data["lab_spot"]["izle_max"] = eski_max
        m.kayit.durum(lid["id"], "elendi", "test")
        # deneme üye zarar ederse lab sonucuyla hemen adaya döner
        for j, r in enumerate([-0.30, -0.25]):
            m.db.x("INSERT INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,kaynak) VALUES (?,?,?,?,?,?,?,?)",
                   (990000 + j, "spot", iyi, "ana", r, now - 500 + j, now - 100 + j, "v2"))
        m.kadro["spot"].hafif(iyi)
        ok(m.kayit.get(iyi)["durum"] == "aday", "şartı bozulan deneme hemen adaya döndü")
        # deneme maruziyet tavanı (kasanın %25'i)
        o = m.kasa.ozet("spot")
        m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=iyi, durum="acik", deneme=1, gercek=0,
                                   maliyet=o["toplam"] * 0.26, kalan=0, giris_fiyat=1))
        ok(m.kasa.tutar("spot", 0.5, deneme=True)[1] == "deneme_tavani", "deneme tavanı dolu")
        ok(m.kasa.tutar("spot", 0.5)[1] != "deneme_tavani", "tam üye deneme tavanına takılmaz")
        # ---------------- 21 Eki denetim: yetim pozisyon, trader tavanı, bakiye mutabakatı
        from etre2.motor import Motor
        yt = m.kayit.ekle("spot", "YET1", "yetim", "HrDgDq3SW1ddBcAuGRGUEaHARazX8mLhy6kEXX9n6Jo4", "test", durum="oda", takip="zincir")
        mint_y = "33jENUQnjoitkMFpvNJcSHyLAHFWJuHwT6E3E8CNpump"
        m.fiyat.px[mint_y] = 0.001
        pid_y = m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=yt["id"], varlik=mint_y, sembol="YET",
                                           durum="acik", acilis_ts=now - 900, giris_fiyat=0.001, son_fiyat=0.001,
                                           miktar=50.0, kalan=50.0, maliyet=0.05, gercek=0, birim="SOL"))
        m.kayit.durum(yt["id"], "cikarildi", "test", olay=False)
        yt = m.kayit.get(yt["id"])
        ok(Motor._izlenir(m, yt, True), "izlemeden çıkan trader'ın açık pozisyonu varken satışı işlenir")
        ok(not Motor._izlenir(m, yt, False), "izlemeden çıkan trader'ın alımı işlenmez")
        o = m.kasa.ozet("spot")
        tav = m.db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=yt["id"], varlik="TAVAN", durum="acik",
                                         maliyet=o["toplam"] * 0.26, kalan=0, giris_fiyat=1, gercek=0))
        ok(m.kasa.tutar("spot", 1.0, trader_id=yt["id"])[1] == "trader_tavani", "tek trader kasanın %25'ini geçemez")
        ok(m.kasa.tutar("spot", 1.0, trader_id=t["id"])[1] != "trader_tavani", "başka trader tavana takılmaz")
        m.db.x("DELETE FROM pozisyon WHERE id=?", (tav,))

        class SahteRpc:                                   # trader'ın ATA hesapları yok -> bakiye 0
            async def call(self, yontem, p):
                return {"value": [None] * len(p[0])} if yontem == "getMultipleAccounts" else None
        m.rpc = SahteRpc()
        await m.spot_masa.bakiye_mutabakat()
        ok(m.db.one("SELECT durum FROM pozisyon WHERE id=?", (pid_y,))["durum"] == "acik", "ilk 0 bakiye okumasında satılmaz")
        await m.spot_masa.bakiye_mutabakat()
        py = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (pid_y,))
        ok(py["durum"] == "kapali" and py["cikis_neden"] == "trader_satti", f"art arda 2 sıfır bakiye -> ayna satış ({py['durum']})")
        # spot lab gölgesi: art arda 2 sıfır bakiye -> lab ayna (30 dk aralık bakiye0 varken atlanmaz)
        yt2 = m.kayit.ekle("spot", "YET2", "yetim2", "7Ukwf4w7iNT5nR6FaL9UZYaXp7ifzwsWBifg9AhNbcFb", "test", durum="aday", takip="zincir")
        pid_l = m.db.ekle("pozisyon", dict(taraf="spot", defter="lab", trader_id=yt2["id"], varlik=mint_y, durum="acik",
                                           acilis_ts=now - 900, giris_fiyat=0.001, son_fiyat=0.001, kalan=1, maliyet=0.01))
        cagri = []
        eski_ayna = m.spot_lab._ayna
        m.spot_lab._ayna = lambda s, t: cagri.append((s["varlik"], s["oran"], t["id"]))
        await m.spot_masa.bakiye_mutabakat()
        ok(not cagri, "lab: ilk sıfır okumada satılmaz")
        await m.spot_masa.bakiye_mutabakat()
        ok(cagri == [(mint_y, 1.0, yt2["id"])], f"lab: 2. sıfır okumada ayna tam satış ({cagri})")
        m.spot_lab._ayna = eski_ayna
        m.db.x("UPDATE pozisyon SET durum='kapali' WHERE id=?", (pid_l,))
        # kaldıraç: trader'da coin yok (art arda 2 okuma, ≥4 dk) -> sentetik close
        kt = m.kayit.ekle("kaldirac", "0xabc", "0xabc", None, "test", durum="aday")
        pid_k = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="lab", trader_id=kt["id"], varlik="ETH", yon="long",
                                           durum="acik", acilis_ts=now - 3600, kalan=1.0, miktar=1.0, kaldirac=3,
                                           son_fiyat=2000.0, durum_json="{}"))

        class Iz:
            durum = {"0xabc": {"BTC": {"szi": 1.0}}}
            son = {"0xabc": now}
        m.kal_izle = Iz()
        olaylar = []

        async def kal_olay(e):
            olaylar.append(e)
        m._kal_olay = kal_olay
        await Motor.kal_mutabakat(m)
        ok(not olaylar, "kaldıraç: ilk eksik okumada kapanmaz")
        dj = json.loads(m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pid_k,))["durum_json"])
        m.db.guncelle("pozisyon", pid_k, {"durum_json": {**dj, "hl_yok": now - 300}})
        await Motor.kal_mutabakat(m)
        ok(len(olaylar) == 1 and olaylar[0]["eylem"] == "close" and olaylar[0]["coin"] == "ETH", f"kaldıraç: 2. okumada close ({olaylar})")
        Iz.durum = {"0xabc": {"ETH": {"szi": 2.0}}}
        olaylar.clear()
        m.db.guncelle("pozisyon", pid_k, {"durum_json": {"hl_yok": now - 300}})
        await Motor.kal_mutabakat(m)
        ok(not olaylar and "hl_yok" not in m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pid_k,))["durum_json"],
           "kaldıraç: trader'da varsa işaret temizlenir")
        # ---------------- 22 Eki: ilk alım = son TAM çıkıştan sonraki ilk alım; toz alım sayılmaz
        IT = m.kayit.ekle("spot", "ILK1", "ilk", None, "test", durum="oda")
        def sg(uid, yon, ts, usd=100.0, oran=None):
            return m.db.ekle("sinyal", dict(uid=uid, taraf="spot", trader_id=IT["id"], ts=ts, yon=yon, varlik="IMINT",
                                            usd=usd, oran=oran, kaynak="zincir-ws"))
        ilk_mi = lambda sid, ts: Motor._ilk_mi(m, IT["id"], "IMINT", ts, sid)
        a1 = sg("i1", "buy", now - 5000)
        ok(ilk_mi(a1, now - 5000), "ilk alım ilk sayılır")
        a2 = sg("i2", "buy", now - 4000)
        ok(not ilk_mi(a2, now - 4000), "çıkışsız ikinci alım ilk değil (ek alım)")
        sg("i3", "sell", now - 3500, oran=0.5)
        a4 = sg("i4", "buy", now - 3000)
        ok(not ilk_mi(a4, now - 3000), "kısmi satıştan sonraki alım ilk değil")
        sg("i5", "sell", now - 2500, oran=1.0)
        a6 = sg("i6", "buy", now - 2000)
        ok(ilk_mi(a6, now - 2000), "tam çıkıştan sonraki alım yeni ilk alım")
        a7 = sg("i7", "buy", now - 1900)
        ok(not ilk_mi(a7, now - 1900), "yeni işlemin ikinci alımı ilk değil")
        IT2 = m.kayit.ekle("spot", "ILK2", "ilk2", None, "test", durum="oda")
        t1 = m.db.ekle("sinyal", dict(uid="j1", taraf="spot", trader_id=IT2["id"], ts=now - 900, yon="buy", varlik="JM", usd=3.0, kaynak="zincir-ws"))
        t2 = m.db.ekle("sinyal", dict(uid="j2", taraf="spot", trader_id=IT2["id"], ts=now - 800, yon="buy", varlik="JM", usd=400.0, kaynak="zincir-ws"))
        ok(Motor._ilk_mi(m, IT2["id"], "JM", now - 800, t2), "toz alımdan sonraki asıl alım ilk sayılır")
        # ---------------- 23 Eki: akış-yalnız trader -> FOMO tradeId ile işlem sınırı (akış satışında oran yok)
        IT3 = m.kayit.ekle("spot", "ILK3", "ilk3", None, "test", durum="deneme")
        def ak(uid, yon, ts, trade):
            return m.db.ekle("sinyal", dict(uid=uid, taraf="spot", trader_id=IT3["id"], ts=ts, yon=yon, varlik="KM",
                                            usd=500.0, kaynak="akis", ekstra=json.dumps({"trade": trade})))
        ilk3 = lambda sid, ts, tr: Motor._ilk_mi(m, IT3["id"], "KM", ts, sid, tr)
        k1 = ak("k1", "buy", now - 7000, "T1")
        ok(ilk3(k1, now - 7000, "T1"), "akış: ilk alım ilk")
        k2 = ak("k2", "buy", now - 6900, "T1")
        ok(not ilk3(k2, now - 6900, "T1"), "akış: aynı tradeId ek alım ilk değil")
        ak("k3", "sell", now - 6000, "T1")
        k4 = ak("k4", "buy", now - 5900, "T1")
        ok(not ilk3(k4, now - 5900, "T1"), "akış: kısmi satış sonrası aynı tradeId alım ilk değil")
        ak("k5", "sell", now - 5000, "T1")
        k6 = ak("k6", "buy", now - 4000, "T2")
        ok(ilk3(k6, now - 4000, "T2"), "akış: tam çıkış sonrası yeni tradeId alım yeni ilk alım")
        k7 = ak("k7", "buy", now - 3900, "T2")
        ok(not ilk3(k7, now - 3900, "T2"), "akış: yeni işlemin ek alımı ilk değil")
        k8 = ak("k8", "buy", now - 3800, None)
        ok(not ilk3(k8, now - 3800, None), "akış: tradeId yoksa eski kural (çıkışsız ikinci alım ilk değil)")
        # ---------------- 24 Eki taraması: FOMO birikimli alanlar -> artış; param birleştirme; çıkarılmışı geri alma
        def aks(uid, yon, ts, trade, **e):
            return m.db.ekle("sinyal", dict(uid=uid, taraf="spot", trader_id=IT3["id"], ts=ts, yon=yon, varlik="PNLM",
                                            kaynak="akis", ekstra=json.dumps({"trade": trade, **e})))
        type(m)._akis_birikimli = Motor._akis_birikimli
        aks("p1", "sell", now - 300, "TP", pnl=2072.0, pnl_top=2072.0)
        pn = Motor._akis_pnl(m, IT3["id"], "PNLM", "TP", 4883.0)
        ok(abs(pn["pnl"] - 2811.0) < 1e-6 and pn["pnl_top"] == 4883.0, f"akış satış kârı: birikimliden bu satışın payı ({pn})")
        ok(Motor._akis_pnl(m, IT3["id"], "PNLM", "YENI", 500.0)["pnl"] == 500.0, "akış satış kârı: yeni işlemde tamamı")
        aks("b1", "buy", now - 400, "TB", poz_usd=20000.0)
        ok(Motor._akis_birikimli(m, IT3["id"], "PNLM", "TB", "buy", "poz_usd") == 20000.0, "akış alım: önceki toplam pozisyon okunur")
        ok(Motor._akis_birikimli(m, IT3["id"], "PNLM", None, "buy", "poz_usd") is None, "akış alım: tradeId yoksa önceki yok")
        PG = m.kayit.ekle("spot", "PG1", "pg", None, "test")
        m.kayit.param_yaz(PG["id"], 1, {"lider": {"7d": {"sira": 2}}, "p": {"eski": 1}})
        m.kayit.param_guncelle(PG["id"], {"p": {"yeni": 2}, "bayrak": None}, 55, puan_yaz=True)
        pg = json.loads(m.kayit.get(PG["id"])["param"])
        ok(pg.get("lider") == {"7d": {"sira": 2}} and pg["p"] == {"yeni": 2} and m.kayit.get(PG["id"])["puan"] == 55,
           "param_guncelle: başkasının alanı (lider) korunur, kendi alanı yenilenir")
        m.kayit.durum(PG["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz")
        ok(not m.kayit.geri_al(m.kayit.get(PG["id"]), "test"), "geri_al: kapasite ile çıkarılan 3 gün beklenir")
        m.db.x("UPDATE trader SET durum_ts=? WHERE id=?", (now - 4 * 86400, PG["id"]))
        m.kayit.yenile()
        ok(m.kayit.geri_al(m.kayit.get(PG["id"]), "test") and m.kayit.get(PG["id"])["durum"] == "izleniyor",
           "geri_al: bekleme bitince yeniden izlemeye")
        m.kayit.durum(PG["id"], "elendi", "test")
        # 24 Eki: FOMO akışı çıkarılmış trader'ı büyük alımda (bekleme bittiyse) geri alır; küçük alımda almaz
        from etre2.kesif import Kesif
        ks = Kesif.__new__(Kesif)
        ks.m, ks._akis_eklenen, ks.say = m, [], {"akis_ekle": 0}
        AK = m.kayit.ekle("spot", "fomo:akisgeri", "akisgeri", None, "fomo-akis")
        m.kayit.durum(AK["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz")
        m.db.x("UPDATE trader SET durum_ts=? WHERE id=?", (now - 4 * 86400, AK["id"]))
        m.kayit.yenile()
        r1 = ks.akis_trader({"trader": "akisgeri", "alertType": "buy", "positionValueUsd": 50})
        ok(r1 and r1["durum"] == "cikarildi", "akış: küçük alım çıkarılmışı geri almaz")
        r2 = ks.akis_trader({"trader": "akisgeri", "alertType": "buy", "positionValueUsd": 5000})
        ok(r2 and r2["durum"] == "izleniyor", f"akış: büyük alımla çıkarılmış geri alınır ({r2 and r2['durum']})")
        m.kayit.durum(AK["id"], "elendi", "test")
        # 24 Eki: HL liderlik çıkarılmış trader'ı kimliğinden bulur ve geri alır; bekleme no-op'u "yeni" sayılmaz
        import subprocess as _sp
        import etre2.kesif as KM
        HG = m.kayit.ekle("kaldirac", "0xgeri", "hlgeri", "0xgeri", "hl-lider", takip="hl")
        HB = m.kayit.ekle("kaldirac", "0xbekle", "hlbekle", "0xbekle", "hl-lider", takip="hl")
        m.kayit.durum(HG["id"], "cikarildi", "hareketsiz")
        m.kayit.durum(HB["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz")
        (Path(td) / "hl_lider.json").write_text(json.dumps([{"adres": "0xgeri"}, {"adres": "0xbekle"}]), encoding="utf-8")
        eski_veri, eski_run = KM.VERI, KM.subprocess.run
        KM.VERI = Path(td)
        KM.subprocess.run = lambda *a, **k: _sp.CompletedProcess(a, 0, "", "")
        ks.say = {"hl_ekle": 0}
        try:
            await ks.hl_lider()
        finally:
            KM.VERI, KM.subprocess.run = eski_veri, eski_run
        ok(m.kayit.get(HG["id"])["durum"] == "izleniyor" and json.loads(m.kayit.get(HG["id"])["param"]).get("lider_sira") == 1,
           "HL liderlik: çıkarılmış trader kimlikten bulunup geri alınır")
        ok(m.kayit.get(HB["id"])["durum"] == "cikarildi" and ks.say["hl_ekle"] == 0,
           "HL liderlik: kapasite beklemesi korunur, kota boşa sayılmaz")
        m.db.kapat()


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
