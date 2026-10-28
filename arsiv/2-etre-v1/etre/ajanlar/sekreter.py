"""SEKRETER: sekreterlik odası - karar defteri ve toplantı tutanakları. Başka görevi yok; süs ve kayıt."""
from __future__ import annotations

import time

from ..ajan import Ajan, kural_defteri_olustur
from .. import sozler

KURAL = """
Sekreterlik kuralları:
- Her toplantının tutanağı (rapor tablosu, tür 'toplanti') ve her kararın kaydı (karar tablosu) burada görünür.
- Onaylanan / reddedilen öneriler kaşeyle işaretlenir; tutanaklar data/toplanti/ klasörüne de dosya olarak yazılır.
- Patron gelince / gidince kısa bir söz söyler; başka iş yapmaz.
"""


class Sekreter(Ajan):
    ad, unvan, oda, aralik = "sekreter", "Sekreter", "sekreter", 120.0

    def __init__(self, core):
        super().__init__(core)
        kural_defteri_olustur(self.ad, "Sekreter", KURAL)
        self.sec = sozler.Secici(sozler.SEKRETER, 6)
        self._son_karar_n = -1
        self.bubble_bitis = 0.0

    async def tick(self):
        now = time.time()
        kr = self.ar.kararlar(500)
        if self._son_karar_n >= 0 and len(kr) > self._son_karar_n:
            yeni = kr[: len(kr) - self._son_karar_n]
            for k in yeni:
                self.not_yaz("karar", f"{'Onaylandı' if k['karar'] == 'onaylandi' else 'Reddedildi'}: #{k['oneri_id']} {k.get('baslik') or ''}", onem=1)
            self.bubble, self.bubble_bitis = "Kararları defterime yazdım, patron.", now + 20
        self._son_karar_n = len(kr)
        if self.bubble and now > self.bubble_bitis:
            self.bubble = None
        self.state = "work"
        self.status = f"{len(kr)} karar defterde"
        self.mood = "g"

    def tutanaklar(self, n: int = 10) -> list[dict]:
        out = []
        for r in self.ar.raporlar("toplanti", n):
            m = r.get("metin") or ""
            out.append({"ts": r["ts"], "id": r["id"], "ozet": m.split("\n")[0][:200], "satir": len(m.split("\n"))})
        return out

    def rapor(self, since: float) -> dict:
        r = super().rapor(since)
        kr = [k for k in self.ar.kararlar(200) if k["ts"] >= since]
        r["ozet"] = [f"Dönemde {len(kr)} karar yazıldı; defterde toplam {len(self.ar.kararlar(5000))}"]
        return r
