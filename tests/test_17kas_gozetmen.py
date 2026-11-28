"""17 Kas: gözetmen kilit denetimi (iki gözetmen birbirinin motorunu her dakika kapatıyordu). Ağ yok; boş bir yerel port.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_17kas_gozetmen.py"""
from __future__ import annotations

import logging
import socket
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
logging.getLogger().addHandler(logging.NullHandler())
import calistir as C  # noqa: E402

C.log.disabled = True
GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def bos_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ariza_testi():
    """Seyreltilmiş çöküş uyarısı: dönem başı (3. çöküş) bir mesaj, 2 sa içinde tekrar yok, nedeni yazar, düzelince tek mesaj."""
    giden = []
    a = C.ArizaUyari(gonder=lambda m: giden.append(m) or True)
    t0 = 1_000_000.0
    a.cokme(1, t0)
    a.cokme(2, t0 + 60)
    ok(not giden, "ilk iki çöküşte mesaj yok")
    C.SAHIPSIZ_SAY += 5                          # her başlatmada sahipsiz motor -> iki gözetmen teşhisi
    a.cokme(3, t0 + 120)
    ok(len(giden) == 1 and "iki gözetmen" in giden[0], "3. çöküşte tek mesaj + olası neden")
    for i in range(4, 100):
        a.cokme(i, t0 + 60 * i)                  # ~1,6 sa boyunca her dakika
    ok(len(giden) == 1, f"2 saat dolmadan tekrar mesaj yok ({len(giden)})")
    a.cokme(130, t0 + 120 + 7200)
    ok(len(giden) == 2, "2 saat sonra tek hatırlatma")
    ok(not a.calisiyor(300, t0 + 8000), "motor 5 dk çalışınca henüz 'düzeldi' yok")
    ok(a.calisiyor(900, t0 + 8600) and "düzeldi" in giden[-1] and len(giden) == 3, "15 dk kesintisiz -> tek 'düzeldi'")
    ok(not a.calisiyor(2000, t0 + 9700) and len(giden) == 3, "'düzeldi' bir kez")
    b = C.ArizaUyari(gonder=lambda m: giden.append(m) or True)
    b.cokme(1, t0)
    ok(not b.calisiyor(900, t0 + 1000) and len(giden) == 3, "uyarı gitmemiş tek çöküşte 'düzeldi' mesajı yok")


def kalp_testi():
    """19 Kas: kalp dosyasının anlık okuma hatası 'kalp yok' sayılmaz (yeniden denenir); donma için 3 teyit gerekir."""
    import json

    class Gecici:
        def __init__(self, hata_n):
            self.hata_n, self.cagri = hata_n, 0

        def read_text(self, encoding="utf-8"):
            self.cagri += 1
            if self.cagri <= self.hata_n:
                raise PermissionError("dosya kullanımda")
            return json.dumps({"ts": 123.0, "pid": 1})

    eski = C.KALP
    try:
        C.KALP = Gecici(2)
        k = C.kalp_oku()
        ok(k and k["ts"] == 123.0, "iki anlık okuma hatasından sonra kalp okunur")
        C.KALP = Gecici(10)
        ok(C.kalp_oku() is None, "sürekli okunamazsa None")
    finally:
        C.KALP = eski
    ok(C.DONMA_TEYIT >= 3 and C.DONMA_ARA_SN >= 10, "donma kararı en az 3 teyit / 10 sn aralık")
    src = (KOK / "calistir.py").read_text(encoding="utf-8")
    ok("len(donma_gozlem) >= DONMA_TEYIT" in src, "donma yolu teyit sayacına bağlı")


def main():
    kalp_testi()
    with tempfile.TemporaryDirectory() as td:
        sahip = Path(td) / "pid.txt"
        port = bos_port()
        k = C.kilit(port)
        ok(k is not None, "kilit alındı")
        k2, devam = C.kilit_denetle(k, port, pid=111, sahip=sahip)
        ok(devam and k2 is k and sahip.read_text() == "111", "kilit bizde: devam, sahip dosyası yazılır")
        ok(C.kilit(port) is None, "kilit tutulurken ikinci gözetmen alamaz")
        # kilit kaybolur (soket kapanır) -> yeniden alınır
        k.close()
        k3, devam = C.kilit_denetle(k, port, pid=111, sahip=sahip)
        ok(devam and k3 is not None and k3 is not k, "kaybolan kilit yeniden alındı")
        ok(C.kilit(port) is None, "yeniden alınan kilit gerçekten tutuluyor")
        # başka gözetmen kilidi aldı (sahip dosyasında başka pid) -> çekil
        sahip.write_text("222")
        _, devam = C.kilit_denetle(k3, port, pid=111, sahip=sahip)
        ok(not devam, "sahip dosyasında başka pid: bu gözetmen çekilir")
        k3.close()
    ariza_testi()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
