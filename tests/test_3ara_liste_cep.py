"""3 Ara: KALDIRAÇ LİSTE CEBİ (etre2/kaldirac/cep.py, masa._liste_giris) — elle izleme listesindeki cüzdanların basit kopyası. Ağ yok.

 1. Cep kapalıyken liste trader'ı eski yollardan geçer (seçimde değilse kopyalanmaz).
 2. Cep açık: açılış kopyalanır (majör coin dahil, seçim süzgeçleri yok), sabit boy ve liste_kaldirac, pozisyon işaretlenir.
 3. Sınırlar: coin başına tek pozisyon, trader başı açık sayısı, cep doluluğu, trader ve cep zarar bütçesi (açık zarar dahil).
 4. Eklemede giriş: fiyat trader ortalamasına yakınsa girilir, uzaksa / yakın zamanda taşındıysa girilmez; retler sessiz.
 5. Çıkış: trader kapatınca kapanır; yakın stop / süre yok, uzak fiyat stopu çalışır; trader eklemesi boyu büyütmez.
 6. Liste dışı trader ve piyasa dışı coin etkilenmez; gölge 'liste' etiketi alır.
"""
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
from etre2.kaldirac.cep import KalCep  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.kaldirac.secim import Secim  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.sim import Dolum  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class HL:
    def __init__(self):
        self.px, self.mids, self.mids_ts = {}, {}, time.time()

    async def mid(self, coin):
        return self.px.get(coin, 100.0)

    async def tum_mid(self):
        return self.mids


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
        self.hl_meta = {c: {"maks_kaldirac": 20, "sz_ondalik": 4, "funding": 0.0} for c in
                        ["BTC", "ETH", "SOL", "ZEC"] + [f"C{i}" for i in range(20)]}
        self.kayit = Kayit(self.db)
        self.kasa = Kasa(self.ayar, self.db, self.fiyat)
        self.dolum = Dolum()
        self.kal_masa = KaldiracMasa(self)
        self.kal_secim = Secim(self)
        self.kal_cep = KalCep(self)

    def kadro_sonuc(self, *a):
        pass

    def kadro_lab_sonuc(self, *a):
        pass


def olay(coin, yon, eylem="open", once=0.0, sonra=None, giris=100.0):
    s = (5.0 if yon == "long" else -5.0) if sonra is None else sonra
    return {"eylem": eylem, "coin": coin, "yon": yon, "ts": time.time(), "giris": giris, "px": 100.0, "kaldirac": 10,
            "once": once, "sonra": s, "hesap": 50000.0}


async def calis():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=2.5, usd=250.0, mod="sim"))
        m.ayar.ayarla({"kaldirac.secim_ana": True, "kaldirac.trader_kopya": False, "kaldirac.trader_maks_poz": 0, "kaldirac.patlama_n": 99,
                       "boyut.trader_maks_oran": 1.0, "kaldirac.maks_marj_oran": 0.0, "kal_cep.aktif": True,
                       "lab_kaldirac.elle_izle": ["0xAAA", "0xbbb"]}, "test")
        for a in ("0xaaa", "0xbbb", "0xccc"):
            m.kayit.ekle("kaldirac", a, a[-3:], None, "hl")
        ta, tb, tc = sorted(m.kayit.liste("kaldirac"), key=lambda t: t["kimlik"])
        S = m.kal_secim
        S.secilen, S.coinler = {"0xccc"}, {f"C{i}" for i in range(20)}        # majörler seçim evreninde değil
        kc, A = m.kal_cep, m.kal_masa
        sayac = [0]

        def sinyal(t=ta):
            sayac[0] += 1
            return m.db.ekle("sinyal", dict(uid=f"k{sayac[0]}", taraf="kaldirac", trader_id=t["id"], ts=time.time(),
                                            alinan_ts=time.time(), yon="open", varlik="X", sembol="X", usd=1.0))

        def neden(sid):
            return (m.db.one("SELECT karar, karar_neden FROM sinyal WHERE id=?", (sid,)) or {}).get("karar_neden")

        def poz(coin):
            return next((p for p in A.acik() if p["varlik"] == coin), None)

        # ---- 1. cep kapalı
        ok(m.ayar.get("kal_cep.liste_aktif") is False and not kc.liste_uye(ta), "varsayılan: liste cebi kapalı")
        await A.olay(olay("BTC", "short"), ta, sinyal())
        ok(not A.acik(), "cep kapalı: liste trader'ı (seçimde değil) kopyalanmaz")

        # ---- 2. cep açık
        m.ayar.ayarla({"kal_cep.liste_aktif": True}, "test")
        ok(kc.liste_uye(ta) and kc.liste_uye(tb) and not kc.liste_uye(tc), "liste üyeliği: büyük/küçük harf duyarsız, liste dışı değil")
        await A.olay(olay("BTC", "short"), ta, sinyal())
        p = poz("BTC")
        dj = json.loads(p["durum_json"]) if p else {}
        ok(p is not None and dj.get("cep") == "liste" and not dj.get("secim"), "cep açık: majör coin açılışı kopyalanır, 'liste' işaretli")
        ok(p is not None and abs(p["kaldirac"] - 2.0) < 1e-9, f"kaldıraç liste_kaldirac (2x), trader'ın 10x'i değil ({p and p['kaldirac']})")
        ok(p is not None and 5.4 <= p["maliyet"] <= 5.6, f"boy: en küçük emir tabanı (11 $ / 2x = 5,5 $ teminat) ({p and p['maliyet']})")
        m.kayit.durum(tb["id"], "elendi", "test")
        ok(not kc.liste_uye(m.kayit.get(tb["id"])), "elenmiş trader liste cebinden kopyalanmaz")
        m.kayit.durum(tb["id"], "izleniyor", "test")
        tb = m.kayit.get(tb["id"])

        # ---- 3. sınırlar
        sid = sinyal(tb)
        await A.olay(olay("BTC", "short"), tb, sid)
        ok(neden(sid) == "acik_var", f"aynı coinde ikinci pozisyon açılmaz ({neden(sid)})")
        await A.olay(olay("ETH", "short"), ta, sinyal())
        sid = sinyal()
        await A.olay(olay("SOL", "short"), ta, sid)
        ok(neden(sid) == "liste_trader_dolu" and len(A.acik()) == 2, f"trader başı en çok 2 açık ({neden(sid)})")
        sid = sinyal()
        await A.olay(olay("xyz:NVDA", "long"), ta, sid)
        ok(neden(sid) == "liste_piyasa_disi", f"hisse (xyz) piyasası kopyalanmaz ({neden(sid)})")
        m.ayar.ayarla({"kal_cep.liste_maks_poz": 2}, "test")
        sid = sinyal(tb)
        await A.olay(olay("SOL", "short"), tb, sid)
        ok(neden(sid) == "liste_dolu", f"cep doluluğu ({neden(sid)})")
        m.ayar.ayarla({"kal_cep.liste_maks_poz": 8}, "test")
        # 4 Ara: secim_maks_poz bütün ceplerin toplam tavanı (2 açık varken tavan 2 -> liste girişi de durur)
        eski_n = m.ayar.get("kaldirac.secim_maks_poz")
        m.ayar.ayarla({"kaldirac.secim_maks_poz": 2}, "test")
        sid = sinyal(tb)
        await A.olay(olay("SOL", "short"), tb, sid)
        ok(neden(sid) == "toplam_siniri" and len(A.acik()) == 2, f"toplam pozisyon tavanı liste cebini de kapsar ({neden(sid)})")
        m.ayar.ayarla({"kaldirac.secim_maks_poz": eski_n}, "test")
        # trader bütçesi: ta'nın açık zararı −3 $'ı geçince ta'dan yeni giriş yok, tb girebilir
        pe = poz("ETH")
        m.db.x("UPDATE pozisyon SET durum='kapali', pnl=-1.0, kapanis_ts=? WHERE id=?", (time.time(), pe["id"]))
        pb = poz("BTC")
        m.db.x("UPDATE pozisyon SET son_fiyat=? WHERE id=?", (pb["giris_fiyat"] * 1.25, pb["id"]))       # short: +%25 = açık zarar
        b = kc.liste_butce()
        ok(b["kapanan"] == 1 and abs(b["net"] + 1.0) < 1e-9 and b["acik"] == 1 and b["acik_zarar"] < -2.0 and b["short"] == 1,
           f"bütçe özeti: kapanan net + açık zarar ({b})")
        sid = sinyal()
        await A.olay(olay("SOL", "short"), ta, sid)
        ok(neden(sid) == "liste_trader_butce", f"trader zarar bütçesi (−3 $, açık zarar dahil) ({neden(sid)})")
        await A.olay(olay("SOL", "short"), tb, sinyal(tb))
        ok(poz("SOL") is not None, "başka liste trader'ı girmeye devam eder")
        m.db.x("UPDATE pozisyon SET son_fiyat=? WHERE id=?", (pb["giris_fiyat"] * 0.9, pb["id"]))        # açık KÂR bütçeyi rahatlatmaz ama zarar da yazmaz
        ok(kc.liste_butce()["acik_zarar"] > -0.6, "kârdaki açık pozisyon zarar sayılmaz")
        m.db.x("UPDATE pozisyon SET durum='kapali', pnl=-10.0, kapanis_ts=? WHERE id=?", (time.time(), pb["id"]))
        sid = sinyal(tb)
        await A.olay(olay("ZEC", "long"), tb, sid)
        ok(neden(sid) == "liste_butce", f"cep zarar bütçesi (−10 $) ({neden(sid)})")
        await A.olay(olay("ZEC", "long"), tb, sinyal(tb))
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Kaldıraç liste cebi durdu%'", (), 0) == 1, "durma olayı bir kez")
        m.db.x("UPDATE pozisyon SET durum='kapali', pnl=0.1, kapanis_ts=? WHERE durum='acik'", (time.time(),))
        m.db.x("UPDATE pozisyon SET acilis_ts=acilis_ts-100 WHERE defter='ana'")
        m.ayar.ayarla({"kal_cep.liste_bas_ts": time.time() - 1}, "test")                              # yeniden başlat
        ok(kc.liste_butce()["kapanan"] == 0, "liste_bas_ts ile bütçe sıfırlanır")
        A.cikis_ts.clear()

        # ---- 4. eklemede giriş
        n0 = m.db.val("SELECT COUNT(*) FROM olay WHERE tur='atla'", (), 0)
        await A.olay(olay("C1", "long", "increase", once=5.0, sonra=6.0, giris=90.0), ta, sinyal())      # fiyat 100, trader ort 90: +%11 kötü
        ok(poz("C1") is None and kc.say.get("liste_ek_fiyat_uzak") == 1, "ekleme: trader ortalamasından uzak fiyat -> girilmez")
        await A.olay(olay("C1", "long", "increase", once=5.0, sonra=6.0, giris=110.0), ta, sinyal())     # trader %9 zararda
        ok(poz("C1") is None and kc.say.get("liste_ek_fiyat_uzak") == 2, "ekleme: trader derin zarardayken eklemesine girilmez")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE tur='atla'", (), 0) == n0, "ekleme retleri sessiz (olay yazılmaz)")
        await A.olay(olay("C1", "long", "increase", once=5.0, sonra=6.0, giris=102.0), ta, sinyal())     # trader %2 zararda: yakın
        p1 = poz("C1")
        ok(p1 is not None and json.loads(p1["durum_json"]).get("liste_ek") == 1 and json.loads(p1["durum_json"]).get("cep") == "liste",
           "ekleme: fiyat yakın -> girilir, 'liste_ek' işaretli")
        m0 = p1["maliyet"]
        await A.olay(olay("C1", "long", "increase", once=6.0, sonra=12.0, giris=101.0), ta, sinyal())
        ok(abs(poz("C1")["maliyet"] - m0) < 1e-9, "trader ekleyince liste pozisyonu büyümez (boy sabit)")
        m.ayar.ayarla({"kal_cep.liste_eklemede_gir": False}, "test")
        await A.olay(olay("C2", "long", "increase", once=5.0, sonra=6.0, giris=100.0), ta, sinyal())
        ok(poz("C2") is None, "liste_eklemede_gir kapalı: eklemeye girilmez")
        m.ayar.ayarla({"kal_cep.liste_eklemede_gir": True}, "test")

        # ---- 5. çıkış
        m.hl.px["C1"] = 88.0                                    # long −%12: seçim stopu (%10) olsa kapanırdı; liste stopu %25
        await A.izle()
        ok(poz("C1") is not None, "yakın stop yok: −%12'de açık kalır")
        m.db.x("UPDATE pozisyon SET acilis_ts=? WHERE id=?", (time.time() - 100 * 3600, p1["id"]))
        await A.izle()
        ok(poz("C1") is not None, "süre sınırı yok: 100 saatte açık kalır")
        m.hl.px["C1"] = 74.0
        await A.izle()
        k1 = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (p1["id"],))
        ok(k1["durum"] == "kapali" and k1["cikis_neden"] == "stop", f"uzak fiyat stopu (−%25) çalışır ({dict(k1)})")
        A.cikis_ts.clear()
        m.hl.px["C1"] = 100.0
        await A.olay(olay("C1", "long", "increase", once=12.0, sonra=13.0, giris=100.0), ta, sinyal())
        ok(poz("C1") is None and kc.say.get("liste_ek_tekrar") == 1, "stoplanan pozisyona trader ekleyince 24 sa yeniden girilmez")
        await A.olay(olay("C3", "short"), ta, sinyal())
        p3 = poz("C3")
        await A.olay(olay("C3", "short", "close", once=-5.0, sonra=0.0), ta, sinyal())
        k3 = m.db.one("SELECT durum, cikis_neden FROM pozisyon WHERE id=?", (p3["id"],))
        ok(k3["durum"] == "kapali" and k3["cikis_neden"] == "trader_kapatti", f"trader kapatınca kapanır ({dict(k3)})")
        A.cikis_ts.clear()
        await A.olay(olay("C4", "long", "flip", once=-5.0, sonra=5.0), ta, sinyal())
        ok(poz("C4") is not None and json.loads(poz("C4")["durum_json"]).get("cep") == "liste", "yön değiştirme (flip) yeni yönde liste girişi açar")

        # ---- 6. liste dışı trader ve gölge etiketi
        await A.olay(olay("C5", "long"), tc, sinyal(tc))
        p5 = poz("C5")
        ok(p5 is not None and json.loads(p5["durum_json"]).get("secim") == 1 and json.loads(p5["durum_json"]).get("cep") is None,
           "liste dışı seçili trader eski yoldan (seçimli kopya) girer")
        await A.olay(olay("BTC", "long"), tc, sinyal(tc))
        ok(poz("BTC") is None, "liste dışı trader'ın majör açılışı kopyalanmaz")
        lab = KaldiracLab(m)
        await lab.olay(olay("C9", "long"), ta, sinyal())
        await lab.olay(olay("C9", "long"), tc, sinyal(tc))
        et = {r["trader_id"]: json.loads(r["durum_json"]).get("liste") for r in
              m.db.q("SELECT trader_id, durum_json FROM pozisyon WHERE defter='lab' AND varlik='C9'")}
        ok(et.get(ta["id"]) == 1 and et.get(tc["id"]) == 0, f"gölge 'liste' etiketi ({et})")
        oz = kc.ozet()
        ok(oz["liste"]["aktif"] is True and oz["liste"]["cuzdan"] == 2 and "butce" in oz["liste"], f"sağlık özeti liste cebini gösterir ({oz['liste']})")
        m.db.kapat()


asyncio.run(calis())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
