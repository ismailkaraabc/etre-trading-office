"""3 Ara: KALDIRAÇ LİSTE SEÇİMİ (etre2/kaldirac/liste_secim.py) — tarama / gözlem / çıkarma. Ağ yok.

 1. Kapanış kümeleme ve ölçütler; liderlik ön süzgeci; tarama eşikleri; birikimli K/Z farkı ve düşüşü; hesap değeri.
 2. Tarama: geçen cüzdan aday olur (keşif anı + o andaki K/Z), izlemeye alınır; listedeki / yasaklı / zaten aday olan atlanır.
 3. Gözlem: süre + kapanış + kâr faktörü + açık zarar dahil artı -> listeye girer; zarardaki / boştaki aday elenir; tavan.
 4. Çıkarma: açık zarar dahil zarar eşiği (yüksek kazanmada gevşek), korunan cüzdan, yasak süresi, açık liste pozisyonu kapanır.
 5. Kapalıyken hiçbir şey yapmaz; adaylar kadro kapasite korumasına girer.
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kadro import Kadro  # noqa: E402
from etre2.kaldirac import liste_secim as LS  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []
NOW = time.time()
GUN = 86400


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Arsiv:
    def __init__(self, yol):
        self.yol = yol
        c = sqlite3.connect(yol)
        c.execute("CREATE TABLE hl_dolum (tid, adres, ts_ms, coin, px, sz, yon, dir, kapanan_pnl, ucret, start_pos)")
        c.commit()
        c.close()
        self.n = 0

    def thread(self, ro=True):
        return sqlite3.connect(self.yol)

    def yaz(self, adres, gun_once, coin, pnl, dir_="Close Long", ucret=0.0, dk=0):
        self.n += 1
        c = sqlite3.connect(self.yol)
        c.execute("INSERT INTO hl_dolum VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (self.n, adres, int((NOW - gun_once * GUN + dk * 60) * 1000), coin, 1.0, 1.0, "A", dir_, pnl, ucret, 1.0))
        c.commit()
        c.close()


class HL:
    def __init__(self):
        self.pf: dict[str, dict] = {}

    async def portfoy(self, a):
        return self.pf.get(a, {})


class Masa:
    def __init__(self, m):
        self.m, self.kapatilan = m, []

    def acik(self):
        return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum='acik'")

    async def _kapat(self, p, oran, neden):
        self.kapatilan.append((p["id"], neden))
        self.m.db.x("UPDATE pozisyon SET durum='kapali', cikis_neden=? WHERE id=?", (neden, p["id"]))


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "settings.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)
        self.arsiv = Arsiv(str(Path(td) / "arsiv.db"))
        self.hl = HL()
        self.kal_masa = Masa(self)
        self.kal_liste = LS.ListeSecim(self)


def pf(pnl_noktalar, hesap=50000.0, perp_hesap=None):
    """pnl_noktalar: [(gün önce, birikimli K/Z)]"""
    h = [[int((NOW - g * GUN) * 1000), str(v)] for g, v in pnl_noktalar]
    av = [[int(NOW * 1000), str(hesap)]]
    return {"perpMonth": {"pnlHistory": h, "accountValueHistory": [[int(NOW * 1000), str(hesap if perp_hesap is None else perp_hesap)]]},
            "perpAllTime": {"pnlHistory": h}, "month": {"accountValueHistory": av}}


def lider(adres, hesap=50000.0, ay_pnl=20000.0, ay_roi=0.5, hafta=1000.0, vlm=500000.0, tum=50000.0):
    return {"adres": adres, "ad": None, "hesap": hesap, "month": {"pnl": ay_pnl, "roi": ay_roi, "vlm": vlm},
            "week": {"pnl": hafta, "roi": 0.0, "vlm": 0.0}, "allTime": {"pnl": tum, "roi": 1.0, "vlm": vlm * 5}}


async def calis():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        C = m.ayar["liste_secim"]
        S = m.kal_liste
        A = m.arsiv

        # ---- 1. saf işlevler
        ok(C["aktif"] is False and C["min_pf"] == 1.8 and C["cikar_zarar"] == 0.05, "varsayılan ayarlar")
        A.yaz("0xk", 5, "BTC", 10.0, ucret=1.0)
        A.yaz("0xk", 5, "BTC", 5.0, dk=0)                 # aynı dakika, aynı coin: tek kapanış
        A.yaz("0xk", 5, "ETH", -4.0)                      # aynı dakika, başka coin: ayrı
        A.yaz("0xk", 4, "BTC", 3.0, dir_="Long > Short")  # yön değiştirme de kapanış
        A.yaz("0xk", 4, "BTC", 99.0, dir_="Open Long")    # açılış sayılmaz
        A.yaz("0xk", 3, "@12", 50.0)                      # spot sayılmaz
        A.yaz("0xk", 40, "BTC", 7.0)                      # pencere dışı
        K = LS.kapanislar(A.thread(), "0xK", int((NOW - 30 * GUN) * 1000))
        o = LS.olcut(K)
        ok(len(K) == 3 and abs(sorted(x["pnl"] for x in K)[-1] - 14.0) < 1e-9, f"kapanış kümeleme: aynı coin + dakika birleşir, ücret düşülür ({K})")
        ok(o["n"] == 3 and abs(o["kazanma"] - 2 / 3) < 1e-9 and abs(o["pf"] - 17 / 4) < 1e-9 and abs(o["en_iyi_pay"] - 14 / 17) < 1e-9
           and abs(o["en_iyi_haric"] - (-1.0)) < 1e-9, f"ölçütler ({o})")
        ok(LS.olcut([])["pf"] is None and LS.olcut([{"t": 1, "c": "X", "pnl": 2.0}])["pf"] == float("inf"), "kâr faktörü: boş / zararsız")
        rows = [lider("0x1"), lider("0x2", hesap=1000), lider("0x3", hesap=400000), lider("0x4", ay_pnl=-5), lider("0x5", tum=-1),
                lider("0x6", ay_pnl=5000, ay_roi=0.9),            # roi şişkin: 5000 / 50000 = %10 < %20
                lider("0x7", hafta=-7000), lider("0x8", vlm=10_000_000), lider("0x9", vlm=1000), lider("0xa", ay_pnl=40000, ay_roi=0.9)]
        sz = LS.lider_suz(rows, C)
        ok([s["adres"] for s in sz] == ["0xa", "0x1"], f"liderlik ön süzgeci ve sıra ({[s['adres'] for s in sz]})")
        ok(abs(sz[0]["ay_getiri"] - 0.8) < 1e-9, "aylık getiri kâr / bugünkü hesap ile sınırlanır")
        iyi = {"n": 20, "kazanma": 0.6, "pf": 2.5, "en_iyi_pay": 0.3, "en_iyi_haric": 50.0, "son_ts": NOW - GUN}
        ok(LS.tarama_ret(iyi, C, NOW) is None, "tarama: iyi cüzdan geçer")
        for alan, deger, neden in (("n", 5, "az_kapanis"), ("n", 500, "cok_kapanis"), ("son_ts", NOW - 9 * GUN, "bayat"), ("kazanma", 0.4, "kazanma"),
                                   ("pf", 1.5, "kar_faktoru"), ("en_iyi_pay", 0.7, "tek_islem"), ("en_iyi_haric", -1.0, "tek_islem")):
            ok(LS.tarama_ret({**iyi, alan: deger}, C, NOW) == neden, f"tarama reddi: {neden}")
        hist = [(NOW - 20 * GUN, 100.0), (NOW - 15 * GUN, 300.0), (NOW - 10 * GUN, 150.0), (NOW, 250.0)]
        ok(LS.pnl_fark(hist, NOW - 14 * GUN) == -50.0 and LS.pnl_fark(hist, NOW - 40 * GUN) is None, "birikimli K/Z farkı (başlangıçtan önceki son nokta; kapsamıyorsa yok)")
        ok(LS.pnl_fark(hist[2:], NOW - 14 * GUN) is None, "geçmiş pencereyi kapsamıyorsa fark yok")
        ok(LS.pnl_dusus(hist) == 150.0, "tepeden en büyük düşüş")
        ok(LS.hesap_son(pf([(1, 0)], hesap=40000.0, perp_hesap=0.0)) == 40000.0, "hesap değeri: perp 0 iken toplam hesap kullanılır")

        # ---- 5a. kapalıyken hiçbir şey yapmaz
        (Path(td) / "hl_lider.json").write_text(json.dumps([lider("0xyeni"), lider("0xkotu"), lider("0xliste"), lider("0xdusus")]), encoding="utf-8")
        await S.tur()
        ok(not S.d["aday"] and "tara_ts" not in S.d, "kapalıyken tarama yapılmaz")

        # ---- 2. tarama
        for a in ("0xyeni", "0xliste", "0xdusus"):
            for i in range(10):
                A.yaz(a, 1 + i, "BTC", 100.0 if i % 3 else -40.0)          # 10 kapanış, kazanma %60, pf 4,5… en iyi pay düşük
        for i in range(10):
            A.yaz("0xkotu", 1 + i, "BTC", 10.0 if i % 2 else -10.0)        # pf 1
        m.hl.pf["0xyeni"] = pf([(30, 1000.0), (15, 1500.0), (0, 3000.0)])
        m.hl.pf["0xliste"] = pf([(30, 0.0), (0, 500.0)])
        m.hl.pf["0xdusus"] = pf([(30, 0.0), (20, 5000.0), (10, 500.0), (0, 1000.0)])     # ay kârı 1000, düşüş 4500
        m.ayar.ayarla({"liste_secim.aktif": True, "lab_kaldirac.elle_izle": ["0xLISTE"], "kal_cep.liste_aktif": True}, "test")
        await S.tara()
        ok(set(S.d["aday"]) == {"0xyeni"}, f"tarama: yalnız geçen cüzdan aday ({set(S.d['aday'])}, {S.d.get('son_tarama')})")
        ok(abs(S.d["aday"]["0xyeni"]["pnl0"] - 3000.0) < 1e-9 and abs(S.d["aday"]["0xyeni"]["ts"] - time.time()) < 60, "aday: keşif anı ve o andaki K/Z")
        st = S.d["son_tarama"]
        ok(st.get("kar_faktoru") == 1 and st.get("dusus") == 1 and st["aday"] == 1 and st["on_suzgec"] == 3, f"tarama sayaçları ({st})")
        ty = next((t for t in m.kayit.liste("kaldirac") if t["kimlik"] == "0xyeni"), None)
        ok(ty is not None and ty["durum"] == "izleniyor" and ty["kaynak"] == "liste-aday", "aday izlemeye alınır")
        await S.tara()
        ok(len(S.d["aday"]) == 1 and S.d["son_tarama"]["on_suzgec"] == 2, "ikinci tarama: zaten aday olan yeniden değerlendirilmez")
        ok("0xyeni" in Kadro(m, "kaldirac")._elle_kimlik() and "0xliste" in Kadro(m, "kaldirac")._elle_kimlik(),
           "adaylar ve listedekiler kadro kapasite korumasında")
        ok(Kadro(m, "spot")._elle_kimlik() == set(), "spot kadrosu etkilenmez")

        # ---- 3. gözlem
        await S.gozlem()
        ok("0xyeni" in S.d["aday"] and S.liste() == ["0xliste"], "gözlem süresi dolmadan listeye girmez")
        S.d["aday"]["0xyeni"]["ts"] = NOW - 15 * GUN              # 15 gün önce keşfedilmiş say (arşivde sonrası: 10 kapanış, pf 4,5)
        S.d["aday"]["0xyeni"]["pnl0"] = 3500.0                     # açık zarar dahil sonuç −500
        await S.gozlem()
        ok("0xyeni" in S.d["aday"] and S.liste() == ["0xliste"], "açık zarar dahil sonuç ekside: listeye girmez (aday kalır)")
        S.d["aday"]["0xyeni"]["pnl0"] = 2000.0
        m.ayar.ayarla({"liste_secim.oto_maks": 1}, "test")
        await S.gozlem()
        ok(S.liste() == ["0xliste"], "liste tavanı doluyken otomatik ekleme durur")
        m.ayar.ayarla({"liste_secim.oto_maks": 20}, "test")
        await S.gozlem()
        ok(S.liste() == ["0xliste", "0xyeni"] and "0xyeni" not in S.d["aday"], f"koşullar tamam: listeye girer ({S.liste()})")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Kaldıraç liste cebine cüzdan EKLENDİ%'", (), 0) == 1, "ekleme olayı yazılır")
        S.d["aday"]["0xzarar"] = {"ts": NOW - 3 * GUN, "pnl0": 10000.0, "hesap": 50000.0}
        m.hl.pf["0xzarar"] = pf([(30, 0.0), (0, 4000.0)])          # −6000 = hesabın %12'si
        S.d["aday"]["0xbos"] = {"ts": NOW - 25 * GUN, "pnl0": 0.0, "hesap": 50000.0}
        m.hl.pf["0xbos"] = pf([(30, 0.0), (0, 10.0)])              # 25 gündür kapanış yok
        await S.gozlem()
        ok("0xzarar" not in S.d["aday"] and "0xbos" not in S.d["aday"], "zarardaki ve boştaki aday elenir")

        # ---- 4. çıkarma
        m.hl.pf["0xliste"] = pf([(30, 0.0), (15, 5000.0), (0, 2000.0)])         # 14 g: −3000 = hesabın %6'sı
        m.hl.pf["0xyeni"] = pf([(30, 0.0), (15, 100.0), (0, 2000.0)])
        tl = next(t for t in m.kayit.liste("kaldirac") if t["kimlik"] == "0xliste") if any(
            t["kimlik"] == "0xliste" for t in m.kayit.liste("kaldirac")) else m.kayit.ekle("kaldirac", "0xliste", "l", None, "hl")
        pid = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=tl["id"], varlik="BTC", sembol="BTC", yon="long",
                                         durum="acik", acilis_ts=NOW, gercek=0, durum_json={"cep": "liste"}))
        pid2 = m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=tl["id"], varlik="ETH", sembol="ETH", yon="long",
                                          durum="acik", acilis_ts=NOW, gercek=0, durum_json={"secim": 1}))
        m.ayar.ayarla({"liste_secim.koru": ["0xLISTE"]}, "test")
        await S.cikar()
        ok("0xliste" in S.liste() and S.d["karne"]["0xliste"]["fark"] == -3000.0, "korunan cüzdan çıkarılmaz (karnesi tutulur)")
        m.ayar.ayarla({"liste_secim.koru": []}, "test")
        await S.cikar()
        ok(S.liste() == ["0xyeni"] and S.d["yasak"].get("0xliste", 0) > time.time() + 29 * GUN, f"zarar eşiği aşıldı: çıkarılır, 30 gün yasak ({S.liste()})")
        ok(m.kal_masa.kapatilan == [(pid, "liste_cikti")], f"yalnız liste cebindeki açık kopyası kapatılır ({m.kal_masa.kapatilan}, {pid2})")
        ok(m.db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Kaldıraç liste cebinden cüzdan ÇIKARILDI%'", (), 0) == 1, "çıkarma olayı yazılır")
        await S.tara()
        ok("0xliste" not in S.d["aday"], "yasaklı cüzdan yeniden aday olmaz")
        # yüksek kazanma: eşik %20
        for i in range(40):
            A.yaz("0xyeni", 0.5 + i * 0.01, f"K{i}", 5.0)                     # kazanma ≥ %90'a çıkar
        m.hl.pf["0xyeni"] = pf([(30, 0.0), (15, 9000.0), (0, 3000.0)])          # −6000 = %12: %5'i aşar, %20'yi aşmaz
        o2 = LS.olcut(LS.kapanislar(A.thread(), "0xyeni", int((NOW - 30 * GUN) * 1000)))
        if o2["kazanma"] is not None and o2["kazanma"] >= 0.9:
            await S.cikar()
            ok("0xyeni" in S.liste(), "kazanma ≥ %90: çıkarma eşiği %20")
        else:
            ok(False, f"test kurgusu: kazanma {o2['kazanma']}")
        m.hl.pf["0xyeni"] = pf([(30, 0.0), (0, 100.0)], hesap=50.0)
        await S.cikar()
        ok(S.liste() == [], "hesabını boşaltan çıkarılır")
        oz = S.ozet()
        ok(oz["aktif"] and oz["liste"] == 0 and oz["yasak"] == 2, f"özet ({oz})")
        m.db.kapat()


asyncio.run(calis())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
