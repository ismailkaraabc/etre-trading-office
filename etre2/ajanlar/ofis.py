"""Ofis: ajanların döngüsü (dakikalık görev, saatlik not, gecelik eğitim) ve konsey."""
from __future__ import annotations

import asyncio
import logging
import time

from .bolumler import TUM
from .konsey import Konsey

log = logging.getLogger("ofis")


class Ofis:
    def __init__(self, m):
        self.m = m
        self.ajanlar = [A(self) for A in TUM]
        self.kod = {a.kod: a for a in self.ajanlar}
        self.konsey = Konsey(self)
        self._son_saat = int(time.time() // 3600)
        self._son_egitim = m.db.meta("son_egitim_gun", "")

    async def calis(self):
        await asyncio.sleep(20)
        while True:
            t0 = time.time()
            for a in self.ajanlar:
                try:
                    a.gorev()
                except Exception:  # noqa: BLE001
                    log.exception("%s görev", a.kod)
            saat = int(time.time() // 3600)
            if saat != self._son_saat:
                self._son_saat = saat
                for a in self.ajanlar:
                    try:
                        a.saatlik()
                    except Exception:  # noqa: BLE001
                        log.exception("%s saatlik", a.kod)
            gun = time.strftime("%Y-%m-%d")
            if time.localtime().tm_hour == int(self.m.ayar.get("ml.egit_saat")) and gun != self._son_egitim:
                self._son_egitim = gun
                self.m.db.meta_yaz("son_egitim_gun", gun)
                await self.egit()
            await asyncio.sleep(max(5.0, 60 - (time.time() - t0)))

    async def egit(self):
        """Gece eğitimi: her ajan kendi alanında. Ağır hesaplar iş parçacığında (kendi DB bağlantısıyla)."""
        if not self.m.ayar.get("ml.aktif"):
            return
        for a in self.ajanlar:
            try:
                await asyncio.to_thread(a.ogren)
            except Exception:  # noqa: BLE001
                log.exception("%s öğrenme", a.kod)
        self.m.db.olay("sistem", "Gece eğitimi tamamlandı (ajanlar kendi alanlarında öğrendi)", onem=1)

    def kartlar(self) -> list[dict]:
        return [a.kart() for a in self.ajanlar]
