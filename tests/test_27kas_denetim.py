r"""27 Kas denetim düzeltmeleri: kaldıraç seçiminde pencere kenarı (pencereden önce açılıp içinde kapanan tur sayılır), HL dolum
arşivinde REST imleci (başka yoldan yazılan dolum deliği kapatmayı engellemez), sessiz atlamaların uyarıya dönmesi.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_27kas_denetim.py"""
from __future__ import annotations

import asyncio
import logging
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2.db import DB  # noqa: E402
from etre2.kaldirac import secim as S  # noqa: E402
from etre2.kesif import Kesif  # noqa: E402

GECEN, KALAN = 0, []
GUN = 86_400_000


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# ---------------------------------------------------------------- seçim: pencere kenarı
c = sqlite3.connect(":memory:")
c.execute("CREATE TABLE hl_dolum (tid TEXT, adres TEXT, ts_ms INTEGER, coin TEXT, px REAL, sz REAL, yon TEXT, dir TEXT,"
          " kapanan_pnl REAL, ucret REAL, start_pos REAL)")
SIMDI = 1_800_000_000_000
BAS = SIMDI - 14 * GUN
n = 0


def dolum(adres, ts, coin, px, sz, yon, yon_adi, sp):
    global n
    n += 1
    c.execute("INSERT INTO hl_dolum VALUES (?,?,?,?,?,?,?,?,0,0,?)", (str(n), adres, ts, coin, px, sz, yon, yon_adi, sp))


# A: pencereden 5 gün ÖNCE açılmış, pencere içinde kârla kapanmış uzun tur
dolum("a", BAS - 5 * GUN, "SOL", 100.0, 10, "B", "Open Long", 0.0)
dolum("a", BAS + 2 * GUN, "SOL", 120.0, 10, "A", "Close Long", 10.0)
# A: tamamı pencere içinde kısa bir tur
dolum("a", BAS + 3 * GUN, "ETH", 2000.0, 1, "B", "Open Long", 0.0)
dolum("a", BAS + 3 * GUN + 3_600_000, "ETH", 2020.0, 1, "A", "Close Long", 1.0)
# A: pencereden önce açılıp pencereden ÖNCE kapanmış tur (sayılmaz)
dolum("a", BAS - 9 * GUN, "BTC", 50000.0, 1, "B", "Open Long", 0.0)
dolum("a", BAS - 8 * GUN, "BTC", 60000.0, 1, "A", "Close Long", 1.0)
# A: GERI_GUN'den de önce açılmış tur (açılışı okunmaz -> sayılmaz)
dolum("a", BAS - (S.GERI_GUN + 5) * GUN, "XRP", 1.0, 100, "B", "Open Long", 0.0)
dolum("a", BAS + 1 * GUN, "XRP", 2.0, 100, "A", "Close Long", 100.0)
# A: dışlanan coinler
dolum("a", BAS + GUN, "#TAHMIN", 0.5, 10, "B", "Open Long", 0.0)
dolum("a", BAS + 2 * GUN, "#TAHMIN", 0.9, 10, "A", "Close Long", 10.0)
T = S.pencere_turlari(c, "a", BAS)
coinler = sorted(x["c"] for x in T)
ok(coinler == ["ETH", "SOL"], f"pencerede kapanan turlar: pencereden önce açılan dahil, önce kapanan / çok eski / # hariç ({coinler})")
sol = next(x for x in T if x["c"] == "SOL")
ok(abs(sol["h"] - 7 * 24) < 1e-6 and sol["r"] > 0.19, "pencereden önce açılan turun tutma süresi ve getirisi gerçek açılıştan")
# eski davranış (SQL'de pencere kesimi) bu turu atıyordu
eski = S.turlar([tuple(r) for r in c.execute(
    "SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres='a' AND ts_ms>=? AND coin NOT LIKE '#%'", (BAS,))])
ok(sorted(x["c"] for x in eski) == ["ETH"], "eski kesim: pencereden önce açılan kazanan tur görünmüyordu")
ok(S.pencere_turlari(c, "yok", BAS) == [], "dolumu olmayan adres: boş")

# ---- süreklilik (28 Kas): arşivde delik olan tur atılır; aynı milisaniyedeki dolumlar pozisyon zincirine göre dizilir
T0 = BAS + 5 * GUN
temiz = [(T0, "9", "SOL", 100.0, 10, "B", 0.0), (T0 + 1000, "3", "SOL", 101.0, 5, "B", 10.0),
         (T0 + 9000, "7", "SOL", 110.0, 15, "A", 15.0)]
r = S.turlar(temiz)
ok(len(r) == 1 and abs(r[0]["r"] - (110 / 100 - 1 - S.MALIYET - S.FUNDING_SA * 9000 / 3_600_000)) < 1e-9, "kesintisiz tur sayılır")
# ekleme dolumu arşivde yok: 10 -> (eksik +5) -> kapanış start_pos 15 ile geliyor
delik = [(T0, "1", "SOL", 100.0, 10, "B", 0.0), (T0 + 9000, "2", "SOL", 110.0, 15, "A", 15.0)]
ok(S.turlar(delik) == [], "aradaki dolumu eksik (start_pos zinciri kopuk) tur atılır")
# açılışı eksik, ortadan başlayan dolumlar: tur kurulmaz; SONRAKİ temiz tur sayılır
karisik = [(T0, "1", "ETH", 50.0, 4, "A", 8.0), (T0 + 10, "2", "ETH", 50.0, 4, "A", 4.0),
           (T0 + 5000, "3", "ETH", 40.0, 2, "B", 0.0), (T0 + 8000, "4", "ETH", 44.0, 2, "A", 2.0)]
r = S.turlar(karisik)
ok(len(r) == 1 and r[0]["t1"] == T0 + 8000, "delikten sonra sıfırdan açılan tur sayılır")
# aynı milisaniyede iki parça, tid ters sırada: zincire göre dizilmezse 'kopuk' görünürdü
ayni = [(T0, "5", "SOL", 100.0, 10, "B", 0.0), (T0 + 500, "88", "SOL", 105.0, 4, "A", 6.0), (T0 + 500, "12", "SOL", 105.0, 4, "A", 10.0),
        (T0 + 900, "90", "SOL", 106.0, 2, "A", 2.0)]
r = S.turlar(ayni)
ok(len(r) == 1 and r[0]["t1"] == T0 + 900, f"aynı milisaniyedeki parçalar pozisyon zincirine göre dizilir ({len(r)})")
sira = [x[1] for x in S.zincir_sirala(ayni)]
ok(sira == ["5", "12", "88", "90"], f"zincir sırası tid'e değil start_pos'a göre ({sira})")


# ---------------------------------------------------------------- hl_dolum_guncelle: REST imleci
class Ayar:
    def __init__(self, d):
        self.d = d

    def get(self, k, v=None):
        return self.d.get(k, v)


class Kayit:
    def __init__(self, adresler):
        self.t = [{"id": i + 1, "kimlik": a, "durum": "izleniyor"} for i, a in enumerate(adresler)]

    def liste(self, taraf, durumlar=None):
        return list(self.t)

    def get(self, tid):
        return None


class HL:
    def __init__(self):
        self.istek, self.yanit, self.hata = [], {}, set()

    async def dolumlar(self, a, bas, son=None):
        self.istek.append((a, bas))
        if a in self.hata:
            raise RuntimeError("429 Too Many Requests")
        return [f for f in self.yanit.get(a, []) if f["time"] >= bas][:2000]


class Secim:
    secilen: set = set()


class M:
    def __init__(self, adresler):
        self.db = DB(Path(tempfile.mkdtemp()) / "t.db")
        self.ayar = Ayar({"kaldirac.secim_ana": True, "kaldirac.secim_gun": 14})
        self.kayit, self.hl, self.kal_secim = Kayit(adresler), HL(), Secim()
        self.yazilan = []

    def arsiv_hl_dolum(self, a, dl):
        self.yazilan.append((a, len(dl)))


class Kayitci(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.iletiler = []

    def emit(self, r):
        self.iletiler.append(r.getMessage())


kc = Kayitci()
logging.getLogger("kesif").addHandler(kc)
simdi_ms = int(time.time() * 1000)
taban = simdi_ms - (14 + S.GERI_GUN) * GUN        # 28 Kas: seçim açılışı GERI_GUN geriye arıyor -> ilk çekim de o kadar geriden
PAY = 10 * 60 * 1000                              # imleç payı (kesif.IMLEC_PAY_MS)
m = M(["0xa"])
k = Kesif(m)
m.hl.yanit["0xa"] = [{"time": simdi_ms - 3 * GUN, "coin": "SOL"}]
asyncio.run(k.hl_dolum_guncelle(n=1))
a0, b0 = m.hl.istek[0]
ok(abs(b0 - taban) < 5000, "imleci olmayan trader pencerenin BAŞINDAN çekilir (arşivdeki son doluma bakılmaz)")
iml = m.db.meta("hl_dolum_imlec2", {})
ok(abs(iml["0xa"] - (simdi_ms - PAY)) < 5000 and m.yazilan == [("0xa", 1)], "tur tamamlanınca imleç istek anının 10 dk gerisine çekilir")
# ikinci tur: imleçten devam
m.hl.istek.clear()
k._dolum_son["0xa"] = 0
asyncio.run(k.hl_dolum_guncelle(n=1))
ok(m.hl.istek[0][1] == iml["0xa"] + 1, "sonraki tur imleçten devam eder")
# yeniden başlatma: imleç ve sıra kalıcı
k2 = Kesif(m)
m.hl.istek.clear()
asyncio.run(k2.hl_dolum_guncelle(n=1))
ok(m.hl.istek and m.hl.istek[0][1] > taban + GUN, "yeniden başlatmada imleç meta'dan yüklenir (baştan çekilmez)")
# dolu sayfa: imleç en son anın bir öncesinde kalır (aynı milisaniyedeki dolumlar atlanmaz), sonraki sayfa o andan ister
m = M(["0xb"])
k = Kesif(m)
t0 = simdi_ms - 2 * GUN
m.hl.yanit["0xb"] = [{"time": t0 + i} for i in range(1999)] + [{"time": t0 + 1998}] * 3 + [{"time": t0 + 5000}]
asyncio.run(k.hl_dolum_guncelle(n=1, sayfa=3))
ist = [b for _, b in m.hl.istek]
ok(len(ist) == 2 and ist[1] == t0 + 1998, f"dolu sayfadan sonra aynı milisaniyeden yeniden istenir ({ist[1] - t0})")
ok(abs(m.db.meta("hl_dolum_imlec2", {})["0xb"] - (simdi_ms - PAY)) < 5000, "son sayfa kısa geldi: imleç istek anının 10 dk gerisinde")
# sayfa sınırına takılan (hep dolu) trader: imleç ilerler ama 'şimdi'ye çekilmez
m = M(["0xc"])
k = Kesif(m)
m.hl.yanit["0xc"] = [{"time": t0 + i} for i in range(9000)]
asyncio.run(k.hl_dolum_guncelle(n=1, sayfa=2))
ic = m.db.meta("hl_dolum_imlec2", {})["0xc"]
ok(t0 + 1998 <= ic < t0 + 9000, "sayfa sınırı dolan trader'da imleç okunan yere kadar ilerler (sonraki tur oradan sürer)")
# hata: imleç değişmez, hepsi hata verirse WARNING
m = M(["0xd", "0xe"])
k = Kesif(m)
m.hl.hata = {"0xd", "0xe"}
asyncio.run(k.hl_dolum_guncelle(n=2))
ok(not m.db.meta("hl_dolum_imlec2", {}) and any("HL dolum güncelleme" in x and "429" in x for x in kc.iletiler),
   "bütün tur hata verirse imleç yazılmaz ve WARNING düşer")
kc.iletiler.clear()
m.hl.hata = {"0xd"}
k._dolum_son.clear()
asyncio.run(k.hl_dolum_guncelle(n=2))
ok("0xe" in m.db.meta("hl_dolum_imlec2", {}) and "0xd" not in m.db.meta("hl_dolum_imlec2", {}) and not kc.iletiler,
   "tek trader hatasında diğeri ilerler, uyarı yok")
# izlenmeyen adresin imleci temizlenir
m.kayit.t = [x for x in m.kayit.t if x["kimlik"] == "0xd"]
m.hl.hata = set()
k._dolum_son.clear()
asyncio.run(k.hl_dolum_guncelle(n=2))
ok(set(m.db.meta("hl_dolum_imlec2", {})) == {"0xd"}, "izlemeden çıkan adresin imleci silinir")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
