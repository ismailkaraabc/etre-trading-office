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
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
