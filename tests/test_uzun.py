r"""Uzun dönem keşif: swap çözümleme, tur kurma, haftalık ölçüt, kaldıraç haftalık getiri, değerlendirme (ağ yok).
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_uzun.py"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etre2 import uzun as U  # noqa: E402
from etre2.db import DB  # noqa: E402

GECEN, KALAN = 0, []
W = "Cuzdan1111111111111111111111111111111111111"


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def tx(mint, tok, sol, ts, usdc=0.0):
    tb = [{"userAccount": W, "mint": mint, "rawTokenAmount": {"tokenAmount": str(int(tok * 1e6)), "decimals": 6}}]
    if usdc:
        tb.append({"userAccount": W, "mint": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
                   "rawTokenAmount": {"tokenAmount": str(int(usdc * 1e6)), "decimals": 6}})
    return {"timestamp": ts, "accountData": [{"account": W, "nativeBalanceChange": int(sol * 1e9), "tokenBalanceChanges": []},
                                             {"account": "ata", "nativeBalanceChange": 0, "tokenBalanceChanges": tb}]}


# çözümleme
h = U.tx_hareket(tx("M1", 1000, -1.0, 100), W, 100)
ok(h and h[0] == "M1" and h[1] == 1000 and abs(h[2] + 1.0) < 1e-9, "alım çözümlendi")
h = U.tx_hareket(tx("M1", -1000, 0, 100, usdc=150), W, 100)
ok(h and abs(h[2] - 1.5) < 1e-9, "USDC kotasyonu SOL'a çevrildi")
ok(U.tx_hareket(tx("M1", 1000, 1.0, 100), W, 100) is None, "aynı yönlü değişim swap sayılmaz")
# tur: iki alım, iki satış; önceden tutulan fazla satış sayılmaz
har = [("M1", 1000, -1.0, 1), ("M1", 1000, -1.0, 2), ("M1", -1500, 2.4, 3), ("M1", -1000, 1.0, 400),
       ("M2", -5000, 3.0, 5)]
tl = U.turlar(har)
ok(len(tl) == 1 and abs(tl[0]["maliyet"] - 2.0) < 1e-9, "tur maliyeti iki alım")
ok(abs(tl[0]["gelen"] - (2.4 + 0.5)) < 1e-9, "fazla satış yalnız eldeki kadar (hayalet kâr yok)")
ok(abs(tl[0]["bit"] - 400) < 1e-9, "tur son satışta kapandı")
# haftalık ölçüt
def hafta(roi, n=5, tg=10):
    return {"turlar": [{"maliyet": 1.0, "gelen": 1 + roi + (0.01 * i), "sonuc": roi, "bas": 0, "bit": 600}
                       for i in range(n)], "token_gun": tg}
m = U.spot_metrik([hafta(0.1), hafta(0.05), hafta(0.2), hafta(-0.05), hafta(0.1)])
ok(m["gecti"] and m["hafta_n"] == 5 and abs(m["pozitif_oran"] - 0.8) < 1e-9, "5 haftanın 4'ü kârlı -> tutarlı")
m = U.spot_metrik([hafta(0.1), hafta(-0.05), hafta(0.2), hafta(-0.05), hafta(0.1)])
ok(not m["gecti"] and "kârlı hafta" in m["neden"], "%60 kârlı hafta -> geçmez")
m = U.spot_metrik([hafta(0.1), hafta(0.1), hafta(0.1)])
ok(not m["gecti"] and "ölçülebilir hafta" in m["neden"], "3 hafta yetmez")
m = U.spot_metrik([hafta(0.1, tg=90)] * 5)
ok(not m["gecti"] and "bot" in m["neden"], "günde 90 token -> bot")
# kaldıraç: haftalık pnl noktaları
now = time.time()
pts = [now - (12 - i) * U.HAFTA for i in range(13)]
pnl = [[int(t * 1000), str(1000 * i - (0 if i != 5 else 3000))] for i, t in enumerate(pts)]
av = [[int(t * 1000), "100000"] for t in pts]
km = U.kal_metrik({"allTime": {"pnlHistory": pnl, "accountValueHistory": av}}, son_ts=now)
ok(km["hafta_n"] >= 11 and km["pozitif_oran"] >= 0.8 and km["gecti"], f"kaldıraç tutarlı ({km['neden']})")
pnl2 = [[int(t * 1000), str(-500 * i)] for i, t in enumerate(pts)]
km = U.kal_metrik({"allTime": {"pnlHistory": pnl2, "accountValueHistory": av}}, son_ts=now)
ok(not km["gecti"], "sürekli zarar eden kaldıraç trader'ı geçmez")
# değerlendirme: kohort etiketinden ÖNCEKİ gölgeler sayılmaz
d = DB(Path(tempfile.mkdtemp()) / "t.db")
d.meta_yaz("uzun_kayit", {"ts": now - 10 * 86400})
import json as _j
a = d.ekle("trader", dict(taraf="spot", kimlik="A", ad="a", kaynak="t", eklenme_ts=now, durum="izleniyor",
                          param=_j.dumps({"kohort": "uzun", "kohort_ts": now - 5 * 86400})))
b = d.ekle("trader", dict(taraf="spot", kimlik="B", ad="b", kaynak="t", eklenme_ts=now, durum="izleniyor", param="{}"))
for i in range(10):
    d.ekle("lab_sonuc", dict(pozisyon_id=1000 + i, taraf="spot", trader_id=a, kol="ana", sonuc=-0.5,
                             acilis_ts=now - 8 * 86400, cikis_ts=now, kaynak="v2"))
    d.ekle("lab_sonuc", dict(pozisyon_id=2000 + i, taraf="spot", trader_id=a, kol="ana", sonuc=0.1 + i * 0.001,
                             acilis_ts=now - 3 * 86400, cikis_ts=now, kaynak="v2"))
    d.ekle("lab_sonuc", dict(pozisyon_id=3000 + i, taraf="spot", trader_id=b, kol="ana", sonuc=-0.1 + i * 0.001,
                             acilis_ts=now - 3 * 86400, cikis_ts=now, kaynak="v2"))
r = U.degerlendir(d, "spot")
ok(r["grup"]["uzun"]["n"] == 10 and r["grup"]["uzun"]["ort"] > 0, "etiketten önceki gölgeler kohorta sayılmadı")
ok(r["fark"] and r["fark"]["alt"] > 0 and not r["gecti"] and not r["yeterli"], "az veride karar 'yetersiz'")
ok("KARAR" in U.rapor_metni(d), "rapor metni")
# ---- uzun-v2 (27 Kas): turlar bütün pencereden, az işlemli uzun tutucu geçebilir, küçük alım / hızlı çevirici geçemez
SON = 100 * U.HAFTA


def har_tur(mint, hafta_al, hafta_sat, sol=8.0, kar=0.2, tut_dk=None):
    """Bir tur: alım hafta_al'ın ortasında, satış hafta_sat'ın ortasında (ya da tut_dk sonra)."""
    t0 = SON - (hafta_al + 0.5) * U.HAFTA
    t1 = t0 + tut_dk * 60 if tut_dk is not None else SON - (hafta_sat + 0.5) * U.HAFTA
    return [(mint, 1000.0, -sol, t0), (mint, -1000.0, sol * (1 + kar), t1)]


def haftala(har):
    """spot_analiz'in ürettiği biçim: hareketler haftalara bölünür (hafta içi tur + ham hareket)."""
    out = []
    for k in range(6):
        hh = [h for h in har if SON - (k + 1) * U.HAFTA <= h[3] < SON - k * U.HAFTA]
        out.append({"hafta": k, "turlar": U.turlar(hh), "token_gun": 2.0, "har": hh})
    return out


# haftayı aşan 12 tur (alım bir hafta, satış sonraki hafta): v1 hiçbirini görmez, v2 hepsini sayar
har = []
for i in range(12):
    har += har_tur(f"X{i}", 1 + i % 4, i % 4, kar=0.15)
hf = haftala(har)
ok(sum(len(h["turlar"]) for h in hf) == 0, "v1: haftayı aşan tur hafta içinde kurulamıyor")
m1 = U.spot_metrik(hf)
ok(not m1["gecti"] and "ölçülebilir hafta" in m1["neden"], "v1: uzun tutucu 'ölçülebilir hafta' ile reddedilir")
m2 = U.spot_metrik_v2(hf, SON)
ok(m2["tur"] == 12 and m2["hafta_n"] == 4 and m2["gecti"] and m2["surum"] == U.SURUM_V2, f"v2: uzun tutucu geçer ({m2['neden']})")
ok(abs(m2["medyan_sol"] - 8.0) < 1e-9 and m2["tutma_dk"] > 60 * 24, "v2: medyan alım ve tutma süresi")
# 28 Kas: okuma sınırını dolduran (kuyruğu örneklenmiş) hafta varsa cüzdan "örnekleme yetersiz" ile reddedilir
hf_d = haftala(har)
hf_d[2]["doygun"] = True
md = U.spot_metrik_v2(hf_d, SON)
ok(not md["gecti"] and "örnekleme yetersiz" in md["neden"] and md["doygun_hafta"] == 1, "doygun hafta -> örnekleme yetersiz")
ok(m2["doygun_hafta"] == 0, "doygun hafta yoksa etkilenmez")
# küçük alım (1 SOL) geçmez
m = U.spot_metrik_v2(haftala([h for i in range(12) for h in har_tur(f"K{i}", 1 + i % 4, i % 4, sol=1.0)]), SON)
ok(not m["gecti"] and "küçük" in m["neden"], "v2: medyan alım 1 SOL -> küçük")
# hızlı çevirici (5 dk tutma) geçmez
m = U.spot_metrik_v2(haftala([h for i in range(12) for h in har_tur(f"H{i}", i % 4, 0, tut_dk=5)]), SON)
ok(not m["gecti"] and "kopyalanamaz" in m["neden"], "v2: medyan tutma 5 dk -> kopyalanamaz")
# az tur geçmez; kâr tek işlemdeyse geçmez; haftaların çoğu zarardaysa geçmez
m = U.spot_metrik_v2(haftala([h for i in range(6) for h in har_tur(f"A{i}", 1 + i % 4, i % 4)]), SON)
ok(not m["gecti"] and "kapanmış tur 6" in m["neden"], "v2: 6 tur yetmez")
tek = [h for i in range(11) for h in har_tur(f"T{i}", 1 + i % 4, i % 4, kar=-0.05)] + har_tur("TB", 2, 1, kar=5.0)
m = U.spot_metrik_v2(haftala(tek), SON)
ok(not m["gecti"] and "en iyi işlem hariç" in m["neden"], "v2: kâr tek işlemde -> geçmez")
kotu = [h for i in range(12) for h in har_tur(f"Z{i}", 1 + i % 4, i % 4, kar=(0.9 if i % 4 == 0 else -0.1))]
m = U.spot_metrik_v2(haftala(kotu), SON)
ok(not m["gecti"] and "kârlı hafta" in m["neden"], "v2: 4 haftanın 1'i kârlı -> geçmez")
# iki haftaya sıkışmış tur: etkin hafta yetmez
m = U.spot_metrik_v2(haftala([h for i in range(12) for h in har_tur(f"S{i}", 1 + i % 2, i % 2)]), SON)
ok(not m["gecti"] and "etkin hafta 2" in m["neden"], "v2: 2 etkin hafta yetmez")
# kuyruk: olgun havuz alıcısı başa; v1 ile reddedilen beklemeden yeniden aday; v2 ile reddedilen 14 gün bekler
W1, W2, W3, W4, W5 = ("A" * 40, "B" * 40, "C" * 40, "D" * 40, "E" * 40)
alici = {W1: [1, 200.0], W2: [2, 5000.0], W3: [1, 3000.0], W4: [1, 900.0], W5: [1, 100.0], "kisa": [3, 1.0]}
red = {W3: {"ts": 1000.0, "neden": "x"}, W4: {"ts": 1000.0, "neden": "x", "surum": U.SURUM_V2}}
q = U.Uzun.kuyruk_birlestir(["ESKI" * 10], alici, {W2, W3}, {W5}, red, 30, now=2000.0)
ok(q[:2] == [W2, W3] and q[2] == "ESKI" * 10 and q[3:] == [W1], f"kuyruk: olgun başa, v1 reddi yeniden aday, v2 reddi bekler ({q})")
q = U.Uzun.kuyruk_birlestir([], alici, {W2}, set(), red, 30, now=1000.0 + 15 * 86400)
ok(W4 in q, "v2 reddi 14 gün sonra yeniden aday")
ok(len(U.Uzun.kuyruk_birlestir([f"{i:040d}" for i in range(299)], alici, {W2}, set(), {}, 30, now=2000.0)) == 300, "kuyruk 300 ile sınırlı")
ok(U.Uzun.kuyruk_birlestir([f"{i:040d}" for i in range(299)], alici, {W2}, set(), {}, 30, now=2000.0)[0] == W2, "dolu kuyrukta da olgun aday başta")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
