"""Çekirdek mantık testleri (bağımsız betik: `.venv\\Scripts\\python.exe -X utf8 tests\\test_cekirdek.py`, çıkış 0 = geçti).
Ağ kullanmaz; geçici veritabanıyla çalışır."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

GECEN, KALAN = 0, []


def ok(kosul, ad):
    global GECEN
    if kosul:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def yakin(a, b, tol=1e-6):
    return abs(a - b) <= tol


# ------------------------------------------------------------------ kurallar
from etre2 import kurallar as KR  # noqa: E402
from etre2.kurallar import Durum  # noqa: E402

K = KR.SpotKural()
D = Durum()
e = KR.spot_adim(D, 0.69, 0.1, K)
ok(e and e[0][0] == "stop" and D.bitti and yakin(D.sonuc, -0.31), "spot stop")
D = Durum()
e = KR.spot_adim(D, 1.6, 0.2, K)
ok(e[0][0] == "ana_para" and D.ana and yakin(D.kalan, 1 / 3, 1e-4), "ana para 1,5x -> 2/3 satış")
e = KR.spot_adim(D, 3.2, 0.5, K)
ok(e and e[0][0] == "kar_3x" and yakin(D.kalan, 1 / 6, 1e-4), "merdiven 3x yarısı")
e = KR.spot_adim(D, 12.5, 1.0, K)
ok(D.bitti and D.mer == 3, "merdiven 6x ve 12x tamamı")
D = Durum()
KR.spot_adim(D, 0.79, 1.2, K)
ok(not D.bitti, "süreli stop: 1 saatte −%21 artık satmaz (ilk basamak 6 sa)")
D = Durum()
KR.spot_adim(D, 0.74, 6.5, K)
ok(D.bitti and D.neden == "sureli_stop", "süreli stop: 6 saatte −%26")
D = Durum()
KR.spot_adim(D, 0.88, 13, K)
ok(not D.bitti, "süreli stop: 13 saatte −%12 satmaz (eşik −%20)")
D = Durum()
KR.spot_adim(D, 0.89, 24.5, K)
ok(D.bitti and D.neden == "sureli_stop", "süreli stop: 24 saatte −%11")
D = Durum()
KR.spot_adim(D, 1.11, 6.5, K)
ok(not D.bitti, "süreli kâr: 6 saatte +%11 satmaz (ilk basamak 12 sa)")
D = Durum()
KR.spot_adim(D, 1.11, 12.5, K)
ok(D.bitti and D.neden == "sureli_kar", "süreli kâr: 12 saatte +%11")
D = Durum()
KR.spot_adim(D, 1.05, 3.0, K)
ok(not D.bitti, "3 saatte +%5: kural yok, tut")
D = Durum()
KR.spot_adim(D, 1.0, 49, K)
ok(D.bitti and D.neden == "maks_sure", "48 saat sınırı")
D = Durum()
KR.spot_ayna(D, 0.3, 1.2, K)
ok(yakin(D.kalan, 0.7) and not D.bitti, "ayna %30")
KR.spot_ayna(D, 0.95, 1.1, K)
ok(D.bitti and D.neden == "trader_satti", "ayna ≥%90 -> hepsi")
Z = KR.SpotKural(zirve_dusus=0.30, zirve_kur=1.2, zirve_ana_sonra=False)
D = Durum()
KR.spot_adim(D, 1.45, 0.2, Z)
KR.spot_adim(D, 1.01, 0.3, Z)
ok(D.bitti and D.neden == "zirve", "zirveden %30 düşüş (kârdayken)")
# kaldıraç
KK = KR.KaldiracKural()
D = Durum(zirve=0.0)
KR.kaldirac_adim(D, -0.55, 1, KK)
ok(D.bitti and D.neden == "stop", "kaldıraç teminat stopu")
D = Durum(zirve=0.0)
KR.kaldirac_adim(D, 1.1, 1, KK)
ok(D.ana and yakin(D.kalan, 0.5) and yakin(D.gelen, 0.55), "kaldıraç ana para 2x -> yarısı")
D = Durum(zirve=0.0)
KR.kaldirac_adim(D, 0.6, 1, KK)
KR.kaldirac_adim(D, 0.3, 2, KK)
ok(D.bitti and D.neden == "zirve", "kaldıraç zirve: kârın %45+'si geri")
D = Durum(zirve=0.0)
KR.kaldirac_adim(D, 0.1, 1, KK, likide=True)
ok(D.bitti and D.neden == "likidasyon" and yakin(D.sonuc, -1.0), "likidasyon tüm teminat")

# ------------------------------------------------------------------ dolum modeli
from etre2.sim import Dolum, hl_likidasyon  # noqa: E402

d = Dolum()
a1, a2 = d.spot_alim(0.05, 1000, 7), d.spot_alim(0.05, 1000, 7)
ok(a1 == a2, "dolum tohumlu: aynı pozisyon aynı sonuç")
ok(a1["kira"] > 0.002 and a1["ucret"] > 0, "kira ve ücret var")
ok(d.kal.lik_maliyet(5000) > d.kal.lik_maliyet(2_000_000), "sığ havuz daha pahalı")
lq = hl_likidasyon(100, 5, True, 50)
ok(78 < lq < 82, f"5x long likidasyon ~%19 aşağıda ({lq:.1f})")
lq = hl_likidasyon(100, 5, False, 50)
ok(118 < lq < 122, "5x short likidasyon ~%19 yukarıda")

# ------------------------------------------------------------------ ayar
from etre2 import ayar as AY  # noqa: E402

birlesik = AY._merge(AY.DEFAULTS, {"spot": {"stop_pct": "abc", "bant_ust_pct": 2}, "yok": 1})
ok(birlesik["spot"]["stop_pct"] == 30.0 and birlesik["spot"]["bant_ust_pct"] == 2.0, "ayar tip koruması")
with tempfile.TemporaryDirectory() as td:
    f = Path(td) / "settings.json"
    a = AY.Ayar(f)
    a.ayarla({"spot.stop_pct": 35}, "test")
    ok(a.get("spot.stop_pct") == 35.0 and json.loads(f.read_text(encoding="utf-8"))["spot"]["stop_pct"] == 35.0,
       "ayar yazma + anında uygulama")
    try:
        a.ayarla({"yok.boyle": 1}, "test")
        ok(False, "bilinmeyen ayar reddi")
    except KeyError:
        ok(True, "bilinmeyen ayar reddi")
    ok(len(a.kurallar()) >= 30 and all(r["metin"] for r in a.kurallar()), "kural kitabı üretimi")

# ------------------------------------------------------------------ kasa + tutar eğrisi (geçici DB)
os.environ.setdefault("ETRE_TEST", "1")
with tempfile.TemporaryDirectory() as td:
    from etre2.db import DB, SEMA  # noqa: E402
    from etre2.kasa import Kasa  # noqa: E402
    db = DB(Path(td) / "t.db", SEMA)

    class F:
        def sol_usd_hizli(self):
            return 100.0
    a = AY.Ayar(Path(td) / "s.json")
    k = Kasa(a, db, F())
    k.baslat("spot")
    k.baslat("kaldirac")
    o = k.ozet("spot")
    ok(yakin(o["toplam"], 2.0) and yakin(o["toplam_usd"], 200.0), "spot kasa 2 SOL başlangıç")
    ok(yakin(k.islem_usd(200), 5.2) and 19 < k.islem_usd(1000) < 22 and yakin(k.islem_usd(20000), k.islem_usd(10000)),
       "tutar eğrisi: 200$->5,2$, 1000$->~20$, 10k sonrası sabit")
    # spot açık pozisyon: 0,05 SOL maliyet, fiyat 2 katı
    now = time.time()
    db.ekle("pozisyon", dict(taraf="spot", defter="ana", trader_id=1, varlik="M", durum="acik", acilis_ts=now,
                             giris_fiyat=1.0, miktar=5.0, kalan=5.0, maliyet=0.05, ucret=0.0001, kira=0.002, son_fiyat=2.0,
                             sol_usd_acilis=100.0, gercek=0))
    o = k.ozet("spot")
    ok(yakin(o["nakit"], 2.0 - 0.05 - 0.0001 - 0.002) and yakin(o["acik_deger"], 0.1) and
       yakin(o["toplam"], 2.0 - 0.05 - 0.0001 + 0.1), "spot muhasebe: nakit, açık değer, kilitli kira")
    # kaldıraç: teminat 10$, 5x, 50$ notional long, fiyat +%10
    db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=2, varlik="BTC", yon="long", durum="acik",
                             acilis_ts=now, giris_fiyat=100.0, miktar=0.5, kalan=0.5, maliyet=10.0, ucret=0.02,
                             son_fiyat=110.0, kaldirac=5, gercek=0))
    o = k.ozet("kaldirac")
    ok(yakin(o["toplam_usd"], 200.0 - 0.02 + 5.0, 1e-6), "kaldıraç muhasebe: açık kâr dahil")
    sol, engel = k.tutar("spot")
    ok(engel is None and 0.04 < sol < 0.07, "tutar ve engel kontrolü")
    cid = k.cekim_iste("spot", 0.5, "HEDEF")
    c = db.one("SELECT * FROM cekim WHERE id=?", (cid,))
    ok(k.cekim_kaydet(c, 0.2, "x") == "kismi", "kısmi çekim")
    c = db.one("SELECT * FROM cekim WHERE id=?", (cid,))
    ok(k.cekim_kaydet(c, 0.3, "y") == "tamam", "çekim tamamlandı")
    ok(yakin(k.ozet("spot")["yatirilan"] - k.ozet("spot")["cekilen"], 1.5), "çekim kasaya yansıdı")
    db.kapat()

# ------------------------------------------------------------------ puan
from etre2 import puan as PU  # noqa: E402

ok(yakin(PU.buzul(0.5, 2), 0.1), "büzülme: az veri sıfıra çekilir")
s = PU.yuzdelik({1: 0.1, 2: 0.5, 3: None})
ok(s[2] > s[1] and s[3] == 35.0, "yüzdelik + bilinmeyen 35")
ok(PU.siklik_puan(70, 60) == 0.0 and PU.siklik_puan(2, 60) == 1.0 and PU.siklik_puan(25, 60) == 0.0
   and 0.4 < PU.siklik_puan(8, 60) < 0.8 and PU.siklik_puan(0.5, 60) == 0.5, "sıklık puanı: 1–3/gün 1, 8/gün ~yarı, 20+ 0, bot 0")
ok(PU.tutma_puan(1) == 0.0 and PU.tutma_puan(10) == 1.0 and PU.tutma_puan(30) == 1.0 and 0.55 < PU.tutma_puan(120) < 0.8
   and abs(PU.tutma_puan(240) - 0.4) < 1e-9 and PU.tutma_puan(None) is None, "tutma puanı: scalper 0, 5–30 dk 1, uzun azalır")
t = PU.oda_testi([0.1, 0.05, -0.02, 0.08, -0.03, 0.04, 0.02, -0.01], 8)
ok(t["gecti"] and t["n"] == 8 and t["neden"] is None, "oda testi: 5/8 kârlı, kırpık +, en iyi hariç + -> geçti")
t = PU.oda_testi([2.0, -0.2, -0.2, -0.2, -0.2, -0.2, -0.2, -0.2], 8)
ok(not t["gecti"] and t["toplam"] > 0 and "kırpık" in t["neden"], "oda testi: tek 200% vuruş zararları örtmez")
t = PU.oda_testi([0.5, 0.4, -0.08, -0.08, -0.08, -0.08, -0.08, -0.08], 8)
ok(not t["gecti"] and "kazanma" in t["neden"], "oda testi: 2/8 kazanma geçmez")
t = PU.oda_testi([0.29, -0.05, -0.05, -0.05, -0.05, 0.01, 0.01, 0.01], 8)
ok(not t["gecti"] and "en iyi" in t["neden"], "oda testi: en iyi hariç eksi geçmez")
ok(not PU.oda_testi([0.1, 0.1, 0.1], 8)["gecti"] and PU.oda_testi([0.1, 0.1, 0.1], 8)["neden"] == "gölge yetersiz",
   "oda testi: 3 gölge yetmez")

# ------------------------------------------------------------------ konsey sınırları
from etre2.ajanlar.konsey import SINIR  # noqa: E402

ok("spot.stop_pct" in SINIR and SINIR["spot.stop_pct"] == (20, 50) and "genel.mod_spot" not in SINIR,
   "konsey: mod anahtarları ajan değiştiremez")

# ------------------------------------------------------------------ mesaj metinleri
from etre2.telegram import metin as MT  # noqa: E402

m = MT.spot_acilis({"sembol": "BONK", "usd": 5.2, "sol": 0.05, "trader": "x<y", "fiyat": 0.0000123, "trader_fiyat": 0.0000122,
                    "bant_fark": 0.008, "kayma": 0.003, "gecikme": 1.2, "ucret": 0.00004, "kira": 0.002, "mint": "M"})
ok("SPOT · ALIM" in m and "x&lt;y" in m and "+%0,80" in m, "alım metni (HTML kaçış, Türkçe sayı)")
m = MT.kal_kapanis({"sembol": "BTC", "yon": "long", "pnl_usd": -1.5, "sonuc": -0.15, "neden": "stop", "sure": 3600,
                    "trader": "t", "giris": 100, "fiyat": 97, "ucret_top": 0.04, "funding": 0.01})
ok("KALDIRAÇ · KAPANIŞ" in m and "−$1,50" in m, "kaldıraç kapanış metni")

# ------------------------------------------------------------------ ayrıştırma
from etre2.zincir.ayristir import kesin_takas_degil, satis_orani, trader_takas  # noqa: E402

W = "Cuzdan111"
tx = {"blockTime": 1, "meta": {"err": None, "preBalances": [5_000_000_000], "postBalances": [4_000_000_000],
                               "preTokenBalances": [], "postTokenBalances": [
                                   {"owner": W, "mint": "MINT", "uiTokenAmount": {"uiAmountString": "1000"}}]},
      "transaction": {"message": {"accountKeys": [{"pubkey": W}]}}}
p = trader_takas(tx, W)
ok(p and p["yon"] == "buy" and p["mint"] == "MINT" and yakin(p["sol"], -1.0), "trader alımı ayrıştırma")
ok(satis_orani(30, 70) == 0.3, "satış oranı")
ok(kesin_takas_degil(["Program 11111111111111111111111111111111 invoke [1]"]) and
   not kesin_takas_degil(["Program JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4 invoke [1]"]), "takas dışı süzgeç")

# ------------------------------------------------------------------ söz havuzları
import importlib  # noqa: E402

from etre2.sozler import KARAKTER, soz  # noqa: E402

for kod in KARAKTER:
    lst = importlib.import_module(f"etre2.sozler.{kod}").SOZ
    ok(len(set(lst)) >= 250, f"{kod} en az 250 söz")
ok(soz("patron", None) is not None, "söz üretimi (veri yokken yer tutuculu sözler atlanır)")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
