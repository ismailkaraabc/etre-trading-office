"""PATRON (Etre): makam. Mesai 08:00-17:00 (geldi / gitti bildirimi, makam görseli), saatte bir rastgele dakikada bir söz
(balon + Telegram'a yalnız makam görseli), günde birkaç kez para sayar (nakit yığını masada, görsel). Öneriler ve kararlar
patrona sunulur; toplantıyı patron adına Claude yönetir (etre/toplanti.py)."""
from __future__ import annotations

import time

from ..ajan import Ajan, kural_defteri_olustur
from .. import gorsel, sozler

KURAL = """
Makam kuralları:
- Patron 08:00'de gelir, 17:00'de çıkar (notify.patron_mesai). Geliş / gidiş: makam görseli + kısa söz (sessiz).
- Her saat içinde rastgele bir dakikada bir cümle söyler (sozler.PATRON, 100 söz, tekrarsız); yalnız mesaide. Telegram'a o
  anki makam görseli + söz gider (sessiz; notify.patron_sozleri=false ile kapatılır).
- Günde 2-3 kez para sayar (90 sn): masada nakit yığını; Telegram'a makam görseli + kasa özeti (sessiz).
- Hiçbir öneri patron onaylamadan uygulanmaz (Telegram düğmesi, /onayla N, Claude toplantısı). Kararlar Sekreterlik'te.
"""


class Patron(Ajan):
    ad, unvan, oda, aralik = "patron", "Patron (Etre)", "makam", 20.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Patron (Etre)", KURAL)
        self.sec = sozler.Secici(sozler.PATRON, 40)
        self.mesaide = bool(int(float(self.ar.get_meta("patron_mesaide") or 0)))
        self.son_soz_ts = float(self.ar.get_meta("patron_son_soz") or 0)
        self.son_soz = self.ar.get_meta("patron_son_soz_metin") or ""
        self.sayim_ts = float(self.ar.get_meta("patron_son_sayim") or 0)
        self.sayim_bitis = 0.0
        self.bubble_bitis = 0.0
        self.bekleyen = 0
        self.sozler: list[dict] = []
        self._gun = ""

    def _mesai(self) -> tuple[int, int]:
        m = self.cfg.notify.patron_mesai if hasattr(self.cfg.notify, "patron_mesai") else [8, 17]
        try:
            return int(m[0]), int(m[1])
        except Exception:  # noqa: BLE001
            return 8, 17

    def mesai_mi(self, now: float | None = None) -> bool:
        a, b = self._mesai()
        return a <= time.localtime(now or time.time()).tm_hour < b

    def _gun_sifirla(self):
        gun = time.strftime("%Y-%m-%d")
        if gun != self._gun:
            self._gun = gun
            self.sozler = [s for s in self.sozler if time.strftime("%Y-%m-%d", time.localtime(s["ts"])) == gun]

    @property
    def sayim_n(self) -> int:
        gun = time.strftime("%Y-%m-%d")
        r = self.ar.one("SELECT COUNT(*) n FROM ajan_not WHERE ajan=? AND tur='sayim' AND ts>=?",
                        (self.ad, time.mktime(time.strptime(gun, "%Y-%m-%d"))))
        return int((r or {}).get("n") or 0)

    async def tick(self):
        now = time.time()
        self._gun_sifirla()
        mesai = self.mesai_mi(now)
        if mesai != self.mesaide:
            self.mesaide = mesai
            self.ar.set_meta("patron_mesaide", 1 if mesai else 0)
            soz = sozler.Secici(sozler.PATRON_GELDI if mesai else sozler.PATRON_GITTI, 2).sec()
            self.bubble, self.bubble_bitis = soz, now + 30
            self.not_yaz("mesai", "Patron geldi" if mesai else "Patron gitti", onem=1)
            self.core.haber("makam", "mesai", ("Patron geldi: " if mesai else "Patron gitti: ") + soz, 1)
            k = self.core.kasa_ozet()
            cap = (f"<b>Patron {'geldi' if mesai else 'çıktı'}</b> · {soz}\n"
                   f"kasa {k['nav_txt']} · bugün {k['day_txt']} · açık {k['open_n']}")
            self.core.oda_foto("makam", cap, True, {"patron": soz}, bekle=2.0)
        self.state = "away" if not mesai else ("count" if now < self.sayim_bitis else "smoke" if (now % 600) < 120 else "work")
        if mesai:
            # saatlik söz
            if getattr(self.cfg.notify, "patron_sozleri", True) and sozler.sira_geldi_mi(now, "patron", self.son_soz_ts):
                soz = self.sec.sec()
                self.son_soz, self.son_soz_ts = soz, now
                self.ar.set_meta("patron_son_soz", now)
                self.ar.set_meta("patron_son_soz_metin", soz)
                self.sozler.append({"ts": now, "metin": soz})
                self.bubble, self.bubble_bitis = soz, now + 25
                self.not_yaz("soz", soz, onem=1)
                self.core.oda_foto("makam", f"<b>Patron:</b> {soz}", True, {"patron": soz}, bekle=1.0)
            # para sayma: günde ~3 kez (10, 13, 16 saatlerinde rastgele dakikada)
            lt = time.localtime(now)
            if lt.tm_hour in (10, 13, 16) and sozler.sira_geldi_mi(now, "sayim", self.sayim_ts) and now >= self.sayim_bitis:
                self.sayim_ts = now
                self.sayim_bitis = now + 90
                self.ar.set_meta("patron_son_sayim", now)
                k = self.core.kasa_ozet()
                self.not_yaz("sayim", f"Para sayıldı: {k['nav_txt']}", onem=1)
                self.bubble, self.bubble_bitis = "Bir, iki, üç... hepsi benim.", now + 30
                self.core.haber("makam", "sayim", f"Patron para saydı: {k['nav_txt']}", 1)
                self.core.oda_foto("makam", f"<b>Patron para sayıyor</b>\nkasa {k['nav_txt']} · nakit {k['cash_txt']} · açık {k['open_n']} "
                                            f"({k['open_pnl_txt']}) · gerçekleşen {k['closed_txt']}", True, {"patron": "Bir, iki, üç... hepsi benim."}, bekle=2.0)
        if self.bubble and now > self.bubble_bitis:
            self.bubble = None
        bk = self.ar.oneriler("bekliyor")
        self.bekleyen = len(bk)
        self.status = ("mesaide" if mesai else "mesai dışı") + (f" · {self.bekleyen} öneri bekliyor" if bk else "")
        self.mood = "y" if bk else "g"
        for m in self.gelen():
            self.not_yaz("mesaj", f"{m['kimden']}: {m['konu']} - {m['metin']}", onem=1)

    def scene_state(self) -> dict:
        d = super().scene_state()
        d["state"] = self.state
        return d

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        kr = [k for k in self.ar.kararlar(100) if k["ts"] >= since]
        r["ozet"] = [f"Kararlar (dönem): {sum(1 for k in kr if k['karar'] == 'onaylandi')} onay, "
                     f"{sum(1 for k in kr if k['karar'] == 'reddedildi')} ret · {self.bekleyen} bekliyor · "
                     f"bugün {self.sayim_n} kez para sayıldı"]
        k = self.core.kasa_ozet()
        r["ozet"].append(f"Kasa {k['nav_txt']} · {gorsel.pct(k.get('profit_pct') or 0)} başlangıçtan · bugün {k['day_txt']}")
        return r
