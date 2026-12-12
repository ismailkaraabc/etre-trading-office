"""3 Ara: kopya yasağı (etre2/yasak.py). Elle liste (genel.trader_yasak) turu beklemeden engeller; gerçek dönemde neti
−yasak.<taraf>_zarar altına inen trader kendiliğinden engellenir (en az min_islem); engelli trader'ın kadro durumu DEĞİŞMEZ
(izleme / gölge sürer), eski 'yasakli' kaydı izlemeye geri alınır; son geri_n gölge üst üste kârlıysa 'hazir' işaretlenir ve
olay yazılır (geri alma kendiliğinden değil); af listesi engeli kaldırır; spot ve kaldıraç masası yeni girişi reddeder.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_3ara_trader_yasak.py"""
from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kaldirac.masa import KaldiracMasa  # noqa: E402
from etre2.spot.masa import SpotMasa  # noqa: E402
from etre2.trader import Kayit, yasak_kume, yasakli_mi  # noqa: E402
from etre2.yasak import META, KopyaYasak  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Lab:
    def __init__(self):
        self.s: dict = {}

    def sonuclar(self, tid, gun=14, kol="ana", bas_ts=None, canli=False):
        return [r for r in self.s.get(tid, []) if r["cikis_ts"] >= (bas_ts or 0)]


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)
        self.spot_lab, self.kal_lab = Lab(), Lab()
        self.yasak = KopyaYasak(self)


SOL1, SOL2 = "4BexxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxA7t", "9G7VxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxbxM"
HL1, HL2, HL3 = ("0x" + c * 40 for c in "abc")


def poz(m, taraf, tid, pnl, gercek=1, durum="kapali", defter="ana"):
    now = time.time()
    m.db.ekle("pozisyon", dict(taraf=taraf, defter=defter, trader_id=tid, varlik="X", yon="long", durum=durum, gercek=gercek,
                               acilis_ts=now - 100, kapanis_ts=now - 50, maliyet=8.0, pnl=pnl))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    m = M(td)
    K, Y = m.kayit, m.yasak
    now = time.time()
    for taraf in ("spot", "kaldirac"):
        m.db.ekle("kasa_hareket", dict(ts=now - 86400, taraf=taraf, mod="gercek", tur="baslangic", sol=1.0))
    a = K.ekle("spot", SOL1, "Mitch", SOL1, "kolscan", durum="aday")
    b = K.ekle("spot", SOL2, "Temiz", SOL2, "kolscan", durum="aday")
    h1 = K.ekle("kaldirac", HL1, "zarar", HL1, "lider", takip="hl")
    h2 = K.ekle("kaldirac", HL2, "iyi", HL2, "lider", takip="hl")
    h3 = K.ekle("kaldirac", HL3, "tek", HL3, "lider", takip="hl")

    # --- boş liste, veri yok
    Y.tur_es()
    ok(Y.durum == {} and not Y.engelli(a), "liste boş + işlem yok: kimse engelli değil")

    # --- elle liste: turu beklemeden
    m.ayar.data["genel"]["trader_yasak"] = [SOL1, "  "]
    ok(len(yasak_kume(m.ayar)) == 1, "boş girdi sayılmaz")
    ok(Y.engelli(K.get(a["id"])) and not Y.engelli(K.get(b["id"])), "elle liste turdan önce engeller, ötekine dokunmaz")
    ok(not yasakli_mi(yasak_kume(m.ayar), {"kimlik": SOL1.lower(), "cuzdan": None}), "Solana adresi harf duyarlı")
    ok(yasakli_mi({HL1}, {"kimlik": HL1.upper().replace("0X", "0x"), "cuzdan": None}), "HL adresi harf duyarsız")
    K.durum(a["id"], "yasakli", "kullanıcı engelledi (genel.trader_yasak)", olay=False)      # 19:46 sürümünün bıraktığı kayıt
    Y.tur_es()
    ok(K.get(a["id"])["durum"] == "izleniyor", "eski 'yasakli' kaydı izlemeye geri alındı")
    ok(str(a["id"]) in Y.durum and Y.durum[str(a["id"])]["neden"] == "elle", "elle engel duruma yazıldı")
    ok(m.db.meta(META).get(str(a["id"])) is not None, "durum meta'ya yazıldı")

    # --- kendiliğinden: kaldıraç net ≤ −2 $ ve en az 2 işlem
    poz(m, "kaldirac", h1["id"], -1.2)
    poz(m, "kaldirac", h1["id"], -1.1)
    poz(m, "kaldirac", h2["id"], +3.0)
    poz(m, "kaldirac", h2["id"], -1.0)
    poz(m, "kaldirac", h3["id"], -5.0)                       # tek işlem: min_islem 2
    poz(m, "kaldirac", h2["id"], -9.0, gercek=0)             # sim sayılmaz
    poz(m, "kaldirac", h2["id"], -9.0, defter="lab")         # gölge sayılmaz
    poz(m, "spot", b["id"], -0.02)
    poz(m, "spot", b["id"], -0.005)                          # −0,025 > −0,03
    Y.tur_es()
    ok(Y.engelli(K.get(h1["id"])) and Y.durum[str(h1["id"])]["neden"] == "zarar", "büyük zarar eden kendiliğinden engellendi")
    ok(abs(Y.durum[str(h1["id"])]["net"] + 2.3) < 1e-6 and Y.durum[str(h1["id"])]["n"] == 2, "net ve işlem sayısı kayıtlı")
    ok(not Y.engelli(K.get(h2["id"])), "net artıda olan (sim / gölge zararı sayılmadan) engellenmez")
    ok(not Y.engelli(K.get(h3["id"])), "tek işlemle engellenmez")
    ok(not Y.engelli(K.get(b["id"])), "spot: eşiğin üstünde engellenmez")
    ok(K.get(h1["id"])["durum"] == "izleniyor", "engelli trader'ın kadro durumu değişmez (gölge sürer)")
    poz(m, "spot", b["id"], -0.01)
    Y.tur_es()
    ok(Y.engelli(K.get(b["id"])), "spot: eşik aşılınca engellenir")
    n_olay = m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%kopya engellendi%'")
    Y.tur_es()
    ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%kopya engellendi%'") == n_olay, "aynı trader için olay yinelenmez")

    # --- 5 Ara: eşik yükselince engel anındaki neti yeni eşiğin içinde kalan engel kalkar; eşik aynıyken sonradan gelen kâr kaldırmaz
    poz(m, "kaldirac", h1["id"], +1.0)                       # şimdiki net −1,3 ama engel anındaki net −2,3
    Y.tur_es()
    ok(Y.engelli(K.get(h1["id"])), "eşik aynı: sonradan kapanan kârlı pozisyon engeli kaldırmaz")
    m.ayar.data["yasak"]["kaldirac_zarar"] = 6.0
    Y.tur_es()
    ok(not Y.engelli(K.get(h1["id"])) and Y.engelli(K.get(b["id"])), "eşik 6 $: −2,3 $'lık engel kalktı, spot engeli durdu")
    ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%kopya engeli kalktı%'") == 1, "engelin kalktığı olaya yazıldı")
    m.ayar.data["yasak"]["kaldirac_zarar"] = 1.0
    Y.tur_es()
    ok(Y.engelli(K.get(h1["id"])), "eşik yeniden daralınca şimdiki netle (−1,3 ≤ −1) yeniden engellenir")
    m.ayar.data["yasak"]["kaldirac_zarar"] = 2.0
    poz(m, "kaldirac", h1["id"], -1.0)                       # net −2,3: aşağıdaki bölümler engelli bekler
    Y.durum[str(h1["id"])]["net"] = -2.3

    # --- masalar
    sm = SpotMasa.__new__(SpotMasa)
    sm.m, sm.say = m, {"sinyal": 0, "atlanan": 0}
    m.ayar.data["spot"]["kopya_kaynak"] = "havuz"
    sid = m.db.ekle("sinyal", dict(ts=now, taraf="spot", trader_id=a["id"], varlik="MINT", yon="buy"))
    asyncio.run(sm.sinyal({"id": sid, "yon": "buy", "varlik": "MINT"}, K.get(a["id"]), True))
    ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sid,)) == "trader_engelli", "spot masa: alım 'trader_engelli' ile atlandı")
    ok(sm.kopyalar(K.get(a["id"])) is True, "spot: kopyalar() değişmedi (lab gölgesi açılmaya devam eder)")

    km = KaldiracMasa.__new__(KaldiracMasa)
    km.m, km.say = m, {"olay": 0, "atlanan": 0}
    km.acik = lambda: []
    sid2 = m.db.ekle("sinyal", dict(ts=now, taraf="kaldirac", trader_id=h1["id"], varlik="BTC", yon="open"))
    asyncio.run(km.olay({"eylem": "open", "coin": "BTC", "yon": "long"}, K.get(h1["id"]), sid2))
    ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sid2,)) == "trader_engelli", "kaldıraç masa: açılış 'trader_engelli' ile atlandı")
    sid3 = m.db.ekle("sinyal", dict(ts=now, taraf="kaldirac", trader_id=h1["id"], varlik="BTC", yon="flip"))
    asyncio.run(km.olay({"eylem": "flip", "coin": "BTC", "yon": "short"}, K.get(h1["id"]), sid3))
    ok(m.db.val("SELECT karar_neden FROM sinyal WHERE id=?", (sid3,)) == "trader_engelli", "kaldıraç masa: yön değişiminde yeni giriş yok")

    # --- geri alma adayı: son 3 gölge üst üste kârlı
    k1 = str(h1["id"])
    t0 = Y.durum[k1]["ts"]
    m.kal_lab.s[h1["id"]] = [{"sonuc": 0.5, "cikis_ts": t0 - 10}, {"sonuc": 0.02, "cikis_ts": t0 + 1}, {"sonuc": -0.01, "cikis_ts": t0 + 2},
                             {"sonuc": 0.03, "cikis_ts": t0 + 3}]
    Y.tur_es()
    ok(Y.durum[k1]["golge_n"] == 3 and not Y.durum[k1]["hazir"], "engelden önceki gölge sayılmaz; arada zarar varken hazır değil")
    m.kal_lab.s[h1["id"]] += [{"sonuc": 0.04, "cikis_ts": t0 + 4}, {"sonuc": 0.01, "cikis_ts": t0 + 5}]
    Y.tur_es()
    ok(bool(Y.durum[k1]["hazir"]), "son 3 gölge üst üste kârlı: hazır")
    ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%geri almayı düşün%'") == 1, "geri alma önerisi olayı yazıldı")
    ok(Y.engelli(K.get(h1["id"])), "hazır olsa da engel kendiliğinden kalkmaz")
    Y.tur_es()
    ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE '%geri almayı düşün%'") == 1, "öneri yinelenmez")
    ok(Y.ozet()["n"] == 3 and Y.ozet()["hazir"] == 1, "özet")

    # --- af listesi
    m.ayar.data["genel"]["trader_yasak_af"] = [HL1, SOL1]
    ok(not Y.engelli(K.get(h1["id"])) and not Y.engelli(K.get(a["id"])), "af listesi turdan önce de engeli kaldırır (elle ve zarar)")
    Y.tur_es()
    ok(k1 not in Y.durum and str(a["id"]) not in Y.durum, "af: durumdan silindi, zarar kuralı yeniden eklemedi")
    ok(Y.engelli(K.get(b["id"])), "af listesinde olmayan engelli kalır")

    # --- kapalı anahtar
    m.ayar.data["genel"]["trader_yasak_af"] = []
    m.ayar.data["genel"]["trader_yasak"] = []
    m.ayar.data["yasak"]["aktif"] = False
    Y.tur_es()
    ok(k1 not in Y.durum, "yasak.aktif False: yeni kendiliğinden engel yok")
    ok(KopyaYasak(m).durum.keys() == Y.durum.keys(), "durum yeniden başlatmada meta'dan yüklenir")

print(f"{GECEN} geçti, {len(KALAN)} kaldı")
sys.exit(1 if KALAN else 0)
