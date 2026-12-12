"""8 Ara: kasa eğrisi yalnız kapanan işlemlerden, $ cinsinden; spotta SOL fiyatı ve SOL koruması (park USDC) dahil. Ağ yok.

1. Kaldıraç: yatırma + kapanan neti kapanış anında; açık pozisyon eğriyi değiştirmez.
2. Spot: SOL defteri o anın SOL fiyatıyla $; fiyat düşünce eğri düşer.
3. SOL koruması: parktayken SOL fiyatı düşse de park payı sabit $; dönüş sonucu kasa_hareket ile deftere girer, çift sayım yok.
4. Kısmi / deneme takası (al-sat) parkı sıfırlar.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2 import kapanan_seri as KS  # noqa: E402
from etre2.db import DB  # noqa: E402

GECEN = 0
KALAN: list[str] = []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def yakin(a, b, e=1e-6):
    return abs(a - b) < e


def poz(db, taraf, acilis, kapanis, maliyet, gelen, durum="kapali", ucret=0.0, funding=0.0):
    db.ekle("pozisyon", dict(taraf=taraf, defter="ana", varlik="X", yon="long", durum=durum, acilis_ts=acilis, kapanis_ts=kapanis,
                             maliyet=maliyet, gelen=gelen, ucret=ucret, funding=funding, gercek=1, birim="SOL" if taraf == "spot" else None))


def takas(db, ts, yon, miktar, sol):
    db.ekle("islem", dict(ts=ts, tur="tx_koruma", gercek=1, durum="tamam",
                          ham=json.dumps({"sonuc": {"yon": yon, "miktar": miktar, "sol": sol}})))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    db = DB(Path(d) / "t.db")
    # ---- kaldıraç
    db.ekle("kasa_hareket", dict(ts=100, taraf="kaldirac", tur="yatirma", sol=0, usd=200.0, mod="gercek"))
    poz(db, "kaldirac", 110, 150, 50.0, 40.0, ucret=0.5, funding=0.5)      # net −11
    poz(db, "kaldirac", 120, None, 50.0, 0.0, durum="acik")                 # açık: eğriye girmez
    orn = [(105, 0), (149, 0), (151, 0), (300, 0)]
    K = KS.masa(db, "kaldirac", "gercek", orn)
    ok(yakin(K[0][1], 200) and yakin(K[1][1], 200), "kaldıraç: kapanmadan önce yatırılan")
    ok(yakin(K[2][1], 189) and yakin(K[3][1], 189), "kaldıraç: kapanınca net −11, açık pozisyon yok sayılır")

    # ---- spot
    db.ekle("kasa_hareket", dict(ts=100, taraf="spot", tur="yatirma", sol=3.0, usd=300.0, mod="gercek"))
    poz(db, "spot", 110, 120, 1.0, 1.2, ucret=0.0)                            # +0,2 SOL
    S = KS.masa(db, "spot", "gercek", [(105, 100.0), (121, 100.0), (130, 50.0)])
    ok(yakin(S[0][1], 300) and yakin(S[1][1], 320), "spot: kapanan +0,2 SOL × 100 $")
    ok(yakin(S[2][1], 160), "spot: SOL fiyatı yarıya inince eğri yarıya (SOL etkisi dahil)")

    # ---- SOL koruması: 140'ta 2 SOL -> 100 USDC (SOL 50 $), 200'de 100 USDC -> 4 SOL (SOL 25 $)
    takas(db, 140, "buy", 100.0, -2.0)
    S = KS.masa(db, "spot", "gercek", [(150, 50.0), (180, 25.0)])
    ok(yakin(S[0][1], (3.2 - 2) * 50 + 100), "koruma: park anında kasa değişmez (160 $)")
    ok(yakin(S[1][1], (3.2 - 2) * 25 + 100), "koruma: SOL düşerken park payı sabit 100 $")
    takas(db, 200, "sell", 100.0, 4.0)
    db.ekle("kasa_hareket", dict(ts=200, taraf="spot", tur="koruma", sol=2.0, usd=50.0, mod="gercek"))   # 4 − 2
    S = KS.masa(db, "spot", "gercek", [(199, 25.0), (201, 25.0)])
    ok(yakin(S[0][1], 1.2 * 25 + 100), "koruma: dönüşten hemen önce")
    ok(yakin(S[1][1], 5.2 * 25), "koruma: dönüşte sonuç deftere girer, çift sayım yok (130 $)")

    # ---- deneme al-sat parkı sıfırlar
    takas(db, 300, "buy", 4.0, -0.07)
    takas(db, 301, "sell", 4.0, 0.0699)
    P = KS._park(db, 1)
    ok(P[-1][1] == 0 and P[-1][2] == 0, "deneme takası sonrası park boş")
    ok(KS._park(db, 0) == [], "sim modunda koruma yok")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
