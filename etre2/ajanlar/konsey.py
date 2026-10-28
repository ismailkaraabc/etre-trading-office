"""Konsey: her değişiklikte bütün ajanlar kendi verisine bakıp oy verir; karar ve gerekçeler Sekreter defterine yazılır.

Kaynaklar:
  kullanici   — patronun (kullanıcının) komutu (Telegram /ayar, panel): ajanlar görüş bildirir, KARAR UYGULANIR;
                çoğunluk karşıysa uyarı notu düşülür.
  gelistirme  — settings.json dışarıdan değişti (geliştirme / Claude): zaten yürürlükte; ajanların görüşü kayda geçer.
  ajan        — bir ajanın kanıta dayalı önerisi: yalnız SINIR içindeki anahtarlar; ağırlıklı evet ≥ %60 ve
                Finans/Risk/Denetçi vetosu yoksa uygulanır.
"""
from __future__ import annotations

import json
import logging
import time

log = logging.getLogger("konsey")
VETO = {"finans", "risk", "denetci"}
SINIR = {
    "spot.zirve_dusus_pct": (0, 60), "spot.zirve_ana_para_sonra": None, "spot.sureli_kar": None, "spot.sureli_stop": None,
    "spot.stop_pct": (20, 50), "spot.ana_para_x": (1.3, 2.5), "spot.ana_para_oran": (0.4, 0.8), "spot.merdiven": None,
    "kaldirac.stop_marj_pct": (20, 90), "kaldirac.zirve_kur_marj_pct": (20, 9900), "kaldirac.ana_para_marj_pct": (50, 9900),
    "kaldirac.sureli_stop": None, "kaldirac.sureli_kar": None,
    "lab_spot.aday_esik": (45, 85), "lab_kaldirac.aday_esik": (45, 85),
}


class Konsey:
    def __init__(self, ofis):
        self.ofis = ofis
        self.m = ofis.m
        self.uyguluyor = False
        self.m.ayar.abone.append(self._ayar_degisti)

    def _ayar_degisti(self, yollar: set[str]):
        if self.uyguluyor:
            return
        yollar = {y for y in yollar if not y.startswith("anahtar")}
        if not yollar:
            return
        deg = {y: self.m.ayar.get(y) for y in sorted(yollar)}
        try:
            self.ac("sekreter", "Ayar değişikliği (geliştirme)", "settings.json dışarıdan güncellendi", deg, "gelistirme")
        except Exception:  # noqa: BLE001
            log.exception("geliştirme kaydı")

    def ac(self, ajan: str, baslik: str, metin: str, degisiklik: dict, kaynak: str = "ajan", veri=None) -> int:
        son = self.m.db.one("SELECT id FROM oneri WHERE baslik=? AND durum IN ('oylamada','reddedildi') AND ts>?",
                            (baslik, time.time() - 3 * 86400))
        if son and kaynak == "ajan":
            return son["id"]
        oid = self.m.db.ekle("oneri", dict(ts=time.time(), ajan=ajan, baslik=baslik, metin=metin, degisiklik=degisiklik,
                                           kaynak=kaynak, durum="oylamada"))
        self.oyla(oid, veri)
        return oid

    def oyla(self, oid: int, veri=None):
        o = self.m.db.one("SELECT * FROM oneri WHERE id=?", (oid,))
        oylar = {}
        for a in self.ofis.ajanlar:
            try:
                oy, gerekce = a.gorus(o)
            except Exception as e:  # noqa: BLE001
                oy, gerekce = 0, f"görüş hatası: {e}"
            oylar[a.kod] = {"oy": oy, "gerekce": gerekce, "ad": a.ad}
        deg = json.loads(o["degisiklik"] or "{}")
        evet = sum(1 for v in oylar.values() if v["oy"] > 0)
        hayir = sum(1 for v in oylar.values() if v["oy"] < 0)
        veto = [k for k, v in oylar.items() if v["oy"] < 0 and k in VETO]
        kaynak = o["kaynak"]
        if kaynak == "kullanici":
            durum = "uygulandi"
            notu = "patron emri" + (f" · çoğunluk karşı ({hayir} hayır): " + "; ".join(
                f"{v['ad']}: {v['gerekce']}" for v in oylar.values() if v["oy"] < 0) if hayir > evet else "")
            self._uygula(deg, oid)
        elif kaynak == "gelistirme":
            durum = "kayit"
            notu = f"{evet} destek, {hayir} itiraz"
        else:
            sinir_disi = [k for k, v in deg.items() if k not in SINIR or (
                SINIR[k] and isinstance(v, (int, float)) and not (SINIR[k][0] <= float(v) <= SINIR[k][1]))]
            oran = evet / max(1, evet + hayir)
            if sinir_disi:
                durum, notu = "reddedildi", f"sınır dışı: {', '.join(sinir_disi)}"
            elif veto:
                durum, notu = "reddedildi", f"veto: {', '.join(veto)}"
            elif evet >= 2 and oran >= 0.6:
                durum, notu = "uygulandi", f"{evet} evet / {hayir} hayır"
                self._uygula(deg, oid)
            else:
                durum, notu = "reddedildi", f"yeterli destek yok ({evet} evet / {hayir} hayır)"
        self.m.db.x("UPDATE oneri SET oylar=?, durum=?, karar_ts=?, karar_notu=? WHERE id=?",
                    (json.dumps(oylar, ensure_ascii=False), durum, time.time(), notu, oid))
        if kaynak != "gelistirme" or hayir:
            self.m.db.olay("karar", f"Konsey #{oid} {o['baslik']}: {durum} ({notu})", onem=3 if durum == "uygulandi" else 1,
                           veri={"oneri": oid, "durum": durum, "degisiklik": deg, "veri": veri})
        return durum

    def _uygula(self, deg: dict, oid: int):
        self.uyguluyor = True
        try:
            self.m.ayar.ayarla(deg, kim=f"konsey #{oid}")
        finally:
            self.uyguluyor = False

    def kullanici_komutu(self, degisiklik: dict, baslik: str = "Patron komutu") -> dict:
        oid = self.ac("patron", baslik, "kullanıcı komutu", degisiklik, "kullanici")
        return self.m.db.one("SELECT * FROM oneri WHERE id=?", (oid,))
