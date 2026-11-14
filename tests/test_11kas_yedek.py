r"""11 Kas: anahtar yedeği (göster -> 3 parça doğrula), yedek ve ön kayıt kilidi gerçeğe geçiş kontrollerinde, seçim bekçisi
gerçek/sim ayrımı. Sahte cüzdan; gerçek anahtar kullanılmaz, ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_11kas_yedek.py"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import bekci as BK  # noqa: E402
from etre2 import gercek as GR  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.yedek import Yedek, parcala  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Cuzdan:
    def __init__(self, adres, anahtar):
        self.adres, self._a = adres, anahtar

    def var(self):
        return True

    def disa_aktar(self):
        return self._a


ANAHTAR = "5Kd3ABCDefgh1234WXYZpqrs9876mnopQRST"
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    db = DB(Path(td) / "t.db", SEMA)
    m = type("M", (), {})()
    m.db, m.spot_cuzdan, m.kal_cuzdan = db, Cuzdan("SpotAdres111", ANAHTAR), Cuzdan("0xabc", "0x" + "ab12" * 16)
    y = Yedek(m)
    ok(parcala("0x" + "ab12" * 16) == ["ab12"] * 16 and parcala(ANAHTAR)[0] == "5Kd3", "parçalama (0x öneki atılır)")
    ok(not y.durum()["spot"]["ok"], "başta yedek doğrulanmamış")
    v = y.goster("spot")
    ok(len(v["sorular"]) == 3 and len(set(v["sorular"])) == 3 and "".join(v["parcalar"]) == ANAHTAR, "göster: parçalar ve 3 farklı soru")
    yanlis = y.dogrula("spot", v["jeton"], ["xxxx", "yyyy", "zzzz"])
    ok(not yanlis["ok"] and not y.durum()["spot"]["ok"], "yanlış parçalar reddedildi")
    try:
        y.dogrula("spot", v["jeton"], [])
        ok(False, "jeton tek kullanımlık")
    except ValueError:
        ok(True, "jeton tek kullanımlık")
    v = y.goster("spot")
    P = parcala(ANAHTAR)
    r = y.dogrula("spot", v["jeton"], [P[i - 1] for i in v["sorular"]])
    ok(r["ok"] and y.durum()["spot"]["ok"], "doğru parçalarla yedek doğrulandı")
    ok(ANAHTAR not in json.dumps(db.q("SELECT * FROM olay")) and ANAHTAR not in json.dumps(db.q("SELECT * FROM meta")),
       "anahtar veritabanına yazılmadı")
    m.spot_cuzdan.adres = "BaskaAdres"
    ok(not y.durum()["spot"]["ok"], "cüzdan değişince yedek yeniden istenir")
    v = y.goster("kaldirac")
    try:
        v["jeton"] = "sahte"
        y.dogrula("kaldirac", "sahte", ["ab12"] * 3)
        ok(False, "sahte jeton reddedilir")
    except ValueError:
        ok(True, "sahte jeton reddedilir")

    # seçim bekçisi: yalnız o anki modun işlemleri
    now = time.time()
    for gercek, pnl in ((0, 5.0), (1, -2.0)):
        db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", varlik="ETH", yon="long", durum="kapali", acilis_ts=now - 7200,
                                 kapanis_ts=now - 3600, pnl=pnl, maliyet=10, kaldirac=2, notional=20, gercek=gercek,
                                 durum_json=json.dumps({"secim": 1})))
    s0 = BK.secim_karnesi(db.yol, now, btc_mum=[], gercek=0)
    s1 = BK.secim_karnesi(db.yol, now, btc_mum=[], gercek=1)
    ok(s0["n"] == 1 and abs(s0["pnl_usd"] - 5) < 1e-9 and s1["n"] == 1 and abs(s1["pnl_usd"] + 2) < 1e-9, "seçim bekçisi gerçek/sim ayrı")
    db.kapat()

son = GR.spot_on_kayit_sonu()
ok(son > 1.79e9, f"spot ön kayıt pencere sonu okunuyor ({son})")
import inspect  # noqa: E402
ok("ön kayıt penceresi bitti" not in inspect.getsource(GR.Gecis), "11 Kas: ön kayıt kilidi gerçeğe geçişi engellemiyor (kullanıcı kararı)")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
