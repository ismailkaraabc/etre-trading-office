"""Süreç yönetimi testleri (24 Eki tarama 9): gözetmen önce düzgün kapanış isteği yazar, motor kapanmazsa sonlandırır;
çok dosyalı düzenlemede sakinleşme beklenir; kapanışta bitmemiş dakika mumları da yazılır.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_surec.py"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

import logging  # noqa: E402

logging.getLogger().addHandler(logging.NullHandler())   # gerçek gozetmen.log kirlenmesin
import calistir as C  # noqa: E402

C.log.disabled = True                     # testin uyarıları gerçek gözetmen kaydına yazılmasın
from etre2.db import DB, SEMA  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class SahteSurec:
    def __init__(self, istege_uyar: bool):
        self.uyar, self.sonlandi, self.kod = istege_uyar, False, None

    def poll(self):
        return self.kod

    def wait(self, sn=None):
        if self.sonlandi or (self.uyar and C.KAPAT_ISTEK.exists()):
            self.kod = 0
            return 0
        raise subprocess.TimeoutExpired("motor", sn)

    def terminate(self):
        self.sonlandi = True

    def kill(self):
        self.sonlandi = True


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
    C.KAPAT_ISTEK = Path(td) / "motor_kapat.istek"
    C.KALP = Path(td) / "kalp.json"          # 11 Kas: gerçek kalp dosyası (canlı motorun pid'i) asla okunmasın
    C.agac_oldur = lambda pid: None          # testte hiçbir süreç öldürülmez
    p = SahteSurec(True)
    C.durdur(p)
    ok(p.kod == 0 and not p.sonlandi and not C.KAPAT_ISTEK.exists(), "istek dinleyen motor düzgün kapandı, istek silindi")
    p2 = SahteSurec(False)
    eski_wait = p2.wait
    C.durdur(p2)
    ok(p2.sonlandi and not C.KAPAT_ISTEK.exists(), "isteğe uymayan motor sonlandırıldı")

    # sakinleşme: imza iki kez değişip sonra sabit kalınca döner
    seri = iter([{"a": 1}, {"a": 2}, {"a": 2}])
    C.imza = lambda: next(seri)
    C.SESSIZ_SN = 0.01
    ok(C.sakinlesmesini_bekle({"a": 0}) == {"a": 2}, "çok dosyalı düzenleme bitene dek beklendi")

    # sahipsiz motor: port doluyken istek yazılır, motor kapanınca (port boşalınca) istek silinir, sonra başlatılır
    dolu = {"v": True}

    def port():
        if C.KAPAT_ISTEK.exists():
            dolu["v"] = False                       # sahipsiz motor isteği görüp kapandı
        return dolu["v"]
    eski_port, eski_popen = C.motor_portu_dolu, C.subprocess.Popen
    baslayan = []
    C.motor_portu_dolu = port
    C.subprocess.Popen = lambda *a, **k: baslayan.append(a) or SahteSurec(True)
    C.VERI = Path(td)
    (Path(td) / "kayit").mkdir(exist_ok=True)
    try:
        p3 = C.baslat()
        ok(p3 is not None and len(baslayan) == 1 and not C.KAPAT_ISTEK.exists(),
           "sahipsiz motor düzgün kapatıldı, istek silindi, yeni motor başladı")
        dolu["v"] = True
        C.motor_portu_dolu = lambda: True           # kapanmayan sahipsiz motor
        p4 = C.sahipsiz_motoru_kapat(bekle=0.2)
        ok(p4 is False and C.baslat() is None and len(baslayan) == 1, "kapanmayan sahipsiz motor varken ikinci motor yok")
    finally:
        C.motor_portu_dolu, C.subprocess.Popen = eski_port, eski_popen

    # kapanışta bitmemiş dakika
    db = DB(Path(td) / "t.db", SEMA)
    fy = Fiyat(db, jup=None, rpc=None)
    fy._isle("M", time.time(), 1.0)
    ok(fy.mum_yaz() == 0 and fy.mum_yaz(hepsi=True) == 1 and db.val("SELECT COUNT(*) FROM mum", (), 0) == 1,
       "bitmemiş dakika yalnız kapanışta yazıldı")
    db.kapat()

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
