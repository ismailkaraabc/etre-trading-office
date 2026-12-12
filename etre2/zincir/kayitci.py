"""PİYASA AKIŞI KAYDI (2 Ara 2026, kullanıcı: "spotta bambaşka yollar dahil her şeyi düşünelim"; Neon sorusu "önemli eksik").

Pump akışının (zincir/pumpakis.py) gördüğü HER pump.fun eğrisi ve PumpSwap olayı günlük sıkıştırılmış CSV'ye yazılır:
`veri/akis_kayit/YYYYMMDD.csv.gz`. Kopya dışı stratejiler (mikro yapı, mezuniyet, büyük satış sonrası dönüş, erken alıcı) ancak tüm
piyasanın işlem kaydıyla geriye dönük sınanabilir; akış önceden yalnız 15 dk bellekte tutuluyordu.

Alanlar: ts (zincir saniyesi), alinan (bizim aldığımız an), tur (pump|amm), mint (eğri) / pool (PumpSwap), user, alim (1/0),
lamport, token (ham), imza. Dakikada ~1.600 olay; gzip ile günde birkaç on MB. Olay döngüsü yalnız listeye ekler; yazma
`yaz_sn`'de bir iş parçacığında yapılır (gzip ekleme: çok üyeli gzip, `gzip.open` ile tek dosya gibi okunur).
Ayar: `pump_akis.kayit` (açık/kapalı), `pump_akis.kayit_gun` (bu günden eski dosyalar silinmez; yalnız uyarı için)."""
from __future__ import annotations

import asyncio
import csv
import gzip
import io
import logging
import time
from datetime import datetime
from pathlib import Path

log = logging.getLogger("kayitci")
# v2 (2 Ara, Neon S2): imza çıkarıldı (dosyanın ~%40'ı, analizde gereksiz); eğri sanal/gerçek rezervleri (vsol, vtok, rsol) ve
# PumpSwap havuz rezervleri (hb taban, hq karşı) eklendi; amm satırında mint önbellekte biliniyorsa yazılır. Dosya: YYYYMMDD_v2.csv.gz
ALANLAR = ("ts", "alinan", "tur", "mint", "pool", "user", "alim", "lamport", "token", "vsol", "vtok", "rsol", "hb", "hq")


class AkisKayit:
    def __init__(self, klasor: Path, yaz_sn: float = 30.0, maks_tampon: int = 200_000):
        self.klasor = Path(klasor)
        self.klasor.mkdir(parents=True, exist_ok=True)
        self.yaz_sn, self.maks = yaz_sn, maks_tampon
        self._tampon: list[tuple] = []
        self._son = time.time()
        self._yaziyor = False
        self.say = {"olay": 0, "yazilan": 0, "dusen": 0, "hata": 0}

    def ekle(self, o: dict, imza: str | None = None, mint: str | None = None):
        """Olay döngüsünden çağrılır: yalnız tampona ekler (ucuz)."""
        if len(self._tampon) >= self.maks:
            self.say["dusen"] += 1
            return
        self.say["olay"] += 1
        self._tampon.append((int(o.get("ts") or 0), round(time.time(), 2), o.get("tur"), o.get("mint") or mint or "",
                             o.get("pool") or "", o.get("user") or "", 1 if o.get("alim") else 0, int(o.get("lamport") or 0),
                             int(o.get("token") or 0), o.get("vsol") or "", o.get("vtok") or "", o.get("rsol") or "",
                             o.get("hb") or "", o.get("hq") or ""))
        if time.time() - self._son >= self.yaz_sn and not self._yaziyor:
            self._son = time.time()
            satirlar, self._tampon = self._tampon, []
            self._yaziyor = True
            try:
                asyncio.get_running_loop().run_in_executor(None, self._yaz, satirlar)
            except RuntimeError:                   # döngü yok (test): doğrudan yaz
                self._yaz(satirlar)

    def _yaz(self, satirlar: list[tuple]):
        try:
            gunler: dict[str, list] = {}
            for r in satirlar:
                g = datetime.fromtimestamp(r[1]).strftime("%Y%m%d")
                gunler.setdefault(g, []).append(r)
            for g, L in gunler.items():
                yol = self.klasor / f"{g}_v2.csv.gz"
                yeni = not yol.exists()
                buf = io.StringIO()
                w = csv.writer(buf)
                if yeni:
                    w.writerow(ALANLAR)
                w.writerows(L)
                with gzip.open(yol, "ab", compresslevel=6) as f:
                    f.write(buf.getvalue().encode("utf-8"))
                self.say["yazilan"] += len(L)
        except Exception:  # noqa: BLE001
            self.say["hata"] += 1
            log.exception("akış kaydı yazılamadı")
        finally:
            self._yaziyor = False

    def durum(self) -> dict:
        return {**self.say, "tampon": len(self._tampon)}


HL_ALANLAR = ("ts", "coin", "mark", "oracle", "mid", "funding", "premium", "oi", "hacim", "impact_al", "impact_sat")


def hl_piyasa_yaz(klasor: Path, satirlar: list[tuple]):
    """2 Ara (Neon kaldıraç S4/S8: OI ve mark–oracle geçmişi API'de yok, motor 5 dk'da bir çekip üzerine yazıyordu): bütün HL
    perp'lerinin anlık görüntüsü günlük CSV.gz'ye (veri/hl_piyasa/YYYYMMDD.csv.gz). İş parçacığında çağrılır."""
    if not satirlar:
        return
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / f"{datetime.fromtimestamp(satirlar[0][0]).strftime('%Y%m%d')}.csv.gz"
    yeni = not yol.exists()
    buf = io.StringIO()
    w = csv.writer(buf)
    if yeni:
        w.writerow(HL_ALANLAR)
    w.writerows(satirlar)
    with gzip.open(yol, "ab", compresslevel=6) as f:
        f.write(buf.getvalue().encode("utf-8"))
