"""Sim kasa dönemini sıfırla (27 Eki, kullanıcı): spot 2 SOL, kaldıraç 200$ ile "bugünden başlamış" gibi.

Silme YOK, arşiv: ana defterin KAPANMIŞ sim işlemleri defter='ana_arsiv' olur (kasa, panel, görsel ve kadro yalnız
defter='ana' okur; ileri test değerlendiricisi karar_v1 ikisini birden okur). Eski sim kasa hareketleri ve kasa serisi
mod='sim_arsiv' olur. Açık pozisyonlar yerinde kalır (yönetilmeye devam eder); kasa başlangıcı onları da kapsar:
yeni 'yatirma' (hedef tutar) + 'duzeltme' (açık pozisyonların o anki değerini dengeleyen) -> toplam = hedef, kâr/zarar 0.

Kullanım:  python araclar/kasa_sifirla.py            (kuru çalıştırma: yalnız gösterir)
           python araclar/kasa_sifirla.py --uygula   (önce veri/yedek/ altına tam yedek alır)
           --taraf kaldirac | spot                   (28 Eki: yalnız bir taraf; varsayılan ikisi)"""
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402

HEDEF = {"spot": 2.0, "kaldirac": 200.0}        # spot SOL, kaldıraç USD


class Fiyat:
    def __init__(self, su):
        self.su = su

    def sol_usd_hizli(self):
        return self.su


def main(uygula: bool, taraflar=("spot", "kaldirac")):
    db = DB(KOK / "veri" / "etre2.db", SEMA)
    su = float(db.meta("son_sol_usd") or 0)
    assert su > 0, "son_sol_usd yok"
    kasa = Kasa(Ayar(KOK / "settings.json"), db, Fiyat(su))
    for t in taraflar:
        assert kasa.mod(t) == "sim", f"{t} sim değil: sıfırlama yalnız sim için"
        o = kasa.ozet(t)
        n = db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND durum NOT IN ('acik','aciliyor','belirsiz')"
                   " AND gercek=0", (t,), 0)
        a = db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND durum IN ('acik','aciliyor','belirsiz')"
                   " AND gercek=0", (t,), 0)
        print(f"{t}: şimdi {o['toplam']:.4f} SOL / {o['toplam_usd']:.2f}$ (k/z {o['kar_zarar']:+.4f}) · arşive {n} kapanmış"
              f" işlem · açık kalan {a} · hedef {HEDEF[t]:g} {'SOL' if t == 'spot' else '$'}")
    if not uygula:
        print("kuru çalıştırma — uygulamak için --uygula")
        return
    yedek = KOK / "veri" / "yedek" / f"etre2_{time.strftime('%Y%m%d_%H%M')}_kasa_sifirlama_oncesi.db"
    kaynak = sqlite3.connect(str(KOK / "veri" / "etre2.db"), timeout=60)
    hedef_db = sqlite3.connect(str(yedek))
    kaynak.backup(hedef_db)
    hedef_db.close()
    kaynak.close()
    print("yedek:", yedek)
    now = time.time()
    with db._kilit if hasattr(db, "_kilit") else _bos():
        for t in taraflar:
            db.x("UPDATE pozisyon SET defter='ana_arsiv' WHERE taraf=? AND defter='ana' AND gercek=0"
                 " AND durum NOT IN ('acik','aciliyor','belirsiz')", (t,))
            db.x("UPDATE kasa_hareket SET mod='sim_arsiv' WHERE taraf=? AND mod='sim'", (t,))
            db.x("UPDATE kasa_seri SET mod='sim_arsiv' WHERE taraf=? AND mod='sim'", (t,))
            h = HEDEF[t]
            sol, usd = (h, h * su) if t == "spot" else (h / su, h)
            db.ekle("kasa_hareket", dict(ts=now, taraf=t, tur="yatirma", sol=sol, usd=usd, mod="sim",
                                         notlar=f"27 Eki dönem başı: {h:g} {'SOL' if t == 'spot' else '$'} (SOL {su:.2f}$)"))
            o = kasa.ozet(t)
            fark = h - (o["toplam"] if t == "spot" else o["toplam_usd"])
            dsol, dusd = (fark, fark * su) if t == "spot" else (fark / su, fark)
            db.ekle("kasa_hareket", dict(ts=now, taraf=t, tur="duzeltme", sol=dsol, usd=dusd, mod="sim",
                                         notlar="27 Eki dönem başı: açık pozisyonların değeri dengelendi"))
            o = kasa.ozet(t)
            print(f"{t}: yeni kasa {o['toplam']:.4f} SOL / {o['toplam_usd']:.2f}$ · k/z {o['kar_zarar']:+.6f}")
        db.meta_yaz("kasa_donem_ts", now)
        for t in taraflar:
            db.meta_yaz(f"kasa_donem_ts:{t}", now)
    print("tamam")


class _bos:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    tr = sys.argv[sys.argv.index("--taraf") + 1] if "--taraf" in sys.argv else None
    main("--uygula" in sys.argv, (tr,) if tr else ("spot", "kaldirac"))
