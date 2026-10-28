"""Kadro testleri (24 Eki tarama 6): oda girişi çıkışla aynı puan tabanını ister (her turda gir-çık yok), kadro turu
aynı anda iki kez çalışmaz, durum değişimi kilitli, önbellek yenileme boşluk bırakmaz, gölge günleri kırpılır.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_kadro.py"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import puan as P  # noqa: E402
from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kadro import Kadro  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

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
        self.r: dict[int, list] = {}

    def sonuclar(self, tid, bas_ts=0, canli=True, **k):
        return [{"sonuc": x} for x in self.r.get(tid, [])]


class Eslesme:
    def dogrulanmis(self, t):
        return True


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "s.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)
        self.spot_lab = Lab()
        self.eslesme = Eslesme()


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    m = M(td)
    K = m.kayit
    kd = Kadro(m, "spot")
    m.ayar.ayarla({"lab_spot.oda_min": 0, "lab_spot.oda_bosta_saat": 0}, "test")
    # 24 Eki (kullanıcı kararı): oda gölge testine dayanır, puana değil
    taban = float(kd.ayar("esik_min"))
    a = K.ekle("spot", "W_A", "alt", "W_A", "test", durum="aday")
    b = K.ekle("spot", "W_B", "ust", "W_B", "test", durum="izleniyor")
    iyi = [0.2, 0.1, -0.05, 0.3, 0.15, 0.1]
    m.spot_lab.r = {a["id"]: iyi, b["id"]: iyi}
    puanlar = {a["id"]: taban - 20, b["id"]: 5}
    kd._oda(puanlar)
    ok(K.get(a["id"])["durum"] == "oda" and K.get(b["id"])["durum"] == "oda",
       "düşük puanlı ama testi geçen aday ve izlenen odaya girdi")
    ok("oda testini geçti" in kd.koltuk_engeli({**K.get(a["id"]), "durum": "aday"}), "panel nedeni gölge testini söylüyor")
    # çıkış: kırpık toplam ≤ 0 çıkarır; yalnız kazanma/en iyi hariç bozulması çıkarmaz (histerezis)
    m.spot_lab.r[a["id"]] = [-0.3] * 6
    m.spot_lab.r[b["id"]] = [0.5, -0.05, -0.05, -0.05, -0.05, -0.05]
    kd._oda(puanlar)
    ok(K.get(a["id"])["durum"] == "aday", "kırpık toplam ≤ 0 olan odadan çıktı")
    ok(K.get(b["id"])["durum"] == "oda", "yalnız kazanma şartı bozulan odada kaldı")
    n0 = m.db.val("SELECT COUNT(*) FROM trader_log", (), 0)
    kd._oda(puanlar)
    ok(m.db.val("SELECT COUNT(*) FROM trader_log", (), 0) == n0, "aynı pencereyle ikinci turda gir-çık yok")
    # yer değiştirme açık fark ister; tavan en düşük kırpık toplamı kırpar
    m.ayar.ayarla({"lab_spot.oda_max": 1}, "test")
    kd._oda(puanlar)
    ok([t["id"] for t in K.liste("spot", ("oda",))] == [b["id"]], "tavan: tek koltuk kaldı")
    m.spot_lab.r[b["id"]] = [0.1] * 6                              # kırpık +0.6
    c = K.ekle("spot", "W_C", "c", "W_C", "test", durum="aday")
    m.spot_lab.r[c["id"]] = [0.1, 0.1, 0.1, 0.1, 0.1, 0.15]        # +0.65: fark < 0.10
    kd._oda(puanlar)
    ok(K.get(b["id"])["durum"] == "oda" and K.get(c["id"])["durum"] == "aday", "küçük farkla yer değişmedi")
    m.spot_lab.r[c["id"]] = [0.2] * 6                              # +1.2: açık fark
    kd._oda(puanlar)
    ok(K.get(c["id"])["durum"] == "oda" and K.get(b["id"])["durum"] == "aday", "açık farkla yer değişti")
    m.ayar.ayarla({"lab_spot.oda_max": 20}, "test")
    for t in K.liste("spot", ("oda", "aday", "izleniyor")):
        K.durum(t["id"], "elendi", "test temizliği")

    # boşta: sayaç son alımdan — odaya yeni girmiş ama 30 sa'tir alımı olmayan üye ilk turda çıkar
    m.ayar.ayarla({"lab_spot.oda_bosta_saat": 24}, "test")
    d = K.ekle("spot", "W_D", "bosta", "W_D", "test", durum="oda")
    m.spot_lab.r[d["id"]] = [0.1] * 6
    m.db.ekle("sinyal", dict(uid="bosta1", taraf="spot", trader_id=d["id"], ts=time.time() - 30 * 3600, yon="buy",
                             varlik="X", kaynak="test"))
    kd._oda({})
    ok(K.get(d["id"])["durum"] == "aday", "odaya yeni girmiş ama 30 sa işlemsiz üye çıktı")
    m.ayar.ayarla({"lab_spot.oda_bosta_saat": 0}, "test")

    # 26 Eki: deneme koltukları odadan bağımsız (deneme_koltuk); yer darlığında düşenin test penceresi korunur
    for t in K.liste("spot", ("oda", "aday", "deneme")):
        K.durum(t["id"], "elendi", "test temizliği")
    m.ayar.ayarla({"lab_spot.oda_min": 1, "lab_spot.deneme_koltuk": 0}, "test")
    o = K.ekle("spot", "W_O", "odaci", "W_O", "test", durum="oda")
    e = K.ekle("spot", "W_E", "denemeci", "W_E", "test", durum="deneme")
    m.spot_lab.r[o["id"]] = [0.1] * 6
    m.spot_lab.r[e["id"]] = [0.2, 0.1, 0.1]
    m.db.guncelle("trader", e["id"], {"lab_giris_ts": 1000.0})
    K.yenile()
    kd._oda({})
    ok(K.get(e["id"])["durum"] == "aday" and K.get(e["id"])["lab_giris_ts"] == 1000.0,
       "eski kural: oda dolunca deneme düşer ama gölge penceresi korunur")
    m.ayar.ayarla({"lab_spot.deneme_koltuk": 2}, "test")
    kd._oda({})
    ok(K.get(e["id"])["durum"] == "deneme" and K.get(o["id"])["durum"] == "oda",
       "deneme_koltuk 2: oda doluyken de deneme koltuğu var")
    kd._oda({})
    ok(K.get(e["id"])["durum"] == "deneme", "iyi giden deneme üyesi koltukta kalır")
    m.spot_lab.r[e["id"]] = [0.2, -0.3, -0.3]
    kd._oda({})
    ok(K.get(e["id"])["durum"] == "aday" and K.get(e["id"])["lab_giris_ts"] > 1000.0,
       "kötü sonuçla düşen: yeni test penceresi")
    # tek seferlik onarım: koltuk kaybında sıfırlanmış pencere trader_log'dan geri kurulur (temiz veri sınırıyla)
    f = K.ekle("spot", "W_F", "onarilan", "W_F", "test", durum="aday")
    m.db.guncelle("trader", f["id"], {"eklenme_ts": 0.0, "lab_giris_ts": time.time()})
    m.db.ekle("trader_log", dict(ts=time.time(), trader_id=f["id"], eski="deneme", yeni="aday",
                                 neden="deneme koltuğu gerçek üyeye verildi"))
    K.yenile()
    kd._pencere_onar()
    temiz = time.mktime(time.strptime("2026-10-23 19:00", "%Y-%m-%d %H:%M"))
    ok(abs(K.get(f["id"])["lab_giris_ts"] - temiz) < 1, "onarım: pencere temiz veri başına döndü")
    kd._pencere_onar()
    ok(m.db.meta("kadro_pencere_onar_v1_spot"), "onarım tek seferlik (meta)")
    m.ayar.ayarla({"lab_spot.oda_min": 0, "lab_spot.deneme_koltuk": 0}, "test")
    for t in K.liste("spot", ("oda", "aday", "deneme")):
        K.durum(t["id"], "elendi", "test temizliği")

    # tur yeniden girişi: tur sürerken ikinci çağrı atlanır
    kd._tur_kilit.acquire()
    kd.son_tur = 123.0
    kd.tur()
    ok(kd.son_tur == 123.0, "tur sürerken ikinci tur atlandı")
    kd._tur_kilit.release()

    # önbellek yenileme: yeni sözlükler, veriler yerinde
    eski = K._onbellek
    K.yenile()
    ok(K._onbellek is not eski and K.get(b["id"])["durum"] == "elendi" and K.cuzdanla("W_B")["id"] == b["id"],
       "yenileme tek atamayla, veriler tam")
    ok(K._kilit.acquire(blocking=False), "kilit serbest")
    K._kilit.release()

    # kayan eşik yeniden başlatmada korunur
    m.db.meta_yaz("kadro_esik_spot", 52.0)
    kd2 = Kadro(m, "spot")                      # yeni motor
    kd2._spot_ham = lambda izl: ({t["id"]: {} for t in izl}, {})
    kd2._oda = lambda p: None
    kd2._kapasite = lambda p, h: None
    kd2._yeniden_sec = lambda: []
    kd2.tur()
    ok(kd2.esik is not None and abs(kd2.esik - 52.0) <= 2.0 and abs(float(m.db.meta("kadro_esik_spot")) - kd2.esik) < 1e-9,
       f"eşik meta'dan devam etti ({kd2.esik})")
    m.db.kapat()

# gölge günleri: tek uç (+%5000) gün pozitif gün oranını şişirmez (diğer ölçülerle aynı kırpma)
now = time.time()
g = P.golge_ozet([{"sonuc": 50.0, "cikis_ts": now - 3 * 86400}, {"sonuc": -0.5, "cikis_ts": now - 3 * 86400 + 60},
                  {"sonuc": -0.5, "cikis_ts": now - 3 * 86400 + 120}, {"sonuc": -0.5, "cikis_ts": now - 3 * 86400 + 180},
                  {"sonuc": -0.6, "cikis_ts": now - 3 * 86400 + 240}, {"sonuc": -0.6, "cikis_ts": now - 3 * 86400 + 300},
                  {"sonuc": -0.6, "cikis_ts": now - 3 * 86400 + 360}])
ok(g["poz_gun"] == 0.0, f"kırpılmış gün toplamı ({g['poz_gun']})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
