"""Ajan temel sınıfı.

Her ajan:
  * gorev()   — dakikalık hafif işler (kendi alanındaki olayları okur, not düşer)
  * saatlik() — saat başı özet notu
  * ogren()   — gece (ml.egit_saat) kendi alanında model eğitir / ölçer; bulguları not eder, gerekirse öneri açar
  * gorus(o)  — konseyde bir öneriye kendi verisiyle oy verir: (+1 / 0 / −1, gerekçe)
Notlar `ajan_not` tablosunda (ajanın kendi arşivi); Arşivci her gece hepsini düzenleyip genel arşive (gunluk) aktarır.
"""
from __future__ import annotations

import json
import logging
import time


class Ajan:
    kod = "ajan"
    ad = "Ajan"
    unvan = ""
    oda = ""
    gorevler: list[str] = []
    alan: tuple[str, ...] = ()          # oy verirken "benim alanım" sayılan ayar önekleri

    def __init__(self, ofis):
        self.ofis = ofis
        self.m = ofis.m
        self.log = logging.getLogger(f"ajan.{self.kod}")
        self.son_olay_id = int(self.m.db.val("SELECT COALESCE(MAX(id),0) FROM olay", (), 0))

    # --- arşiv
    def not_(self, metin: str, tur: str = "not", veri=None, onem: int = 1):
        self.m.db.ekle("ajan_not", dict(ts=time.time(), ajan=self.kod, tur=tur, metin=metin, veri=veri, onem=onem))

    def hafiza(self, k: str, vars=None):
        v = self.m.db.val("SELECT v FROM ajan_hafiza WHERE ajan=? AND k=?", (self.kod, k))
        if v is None:
            return vars
        try:
            return json.loads(v)
        except (TypeError, ValueError):
            return v

    def hatirla(self, k: str, v):
        self.m.db.x("INSERT OR REPLACE INTO ajan_hafiza(ajan,k,v,ts) VALUES (?,?,?,?)", (self.kod, k, json.dumps(v), time.time()))

    def yeni_olaylar(self, turler: tuple[str, ...] | None = None) -> list[dict]:
        rows = self.m.db.q("SELECT * FROM olay WHERE id>? ORDER BY id LIMIT 500", (self.son_olay_id,))
        if rows:
            self.son_olay_id = rows[-1]["id"]
        return [r for r in rows if not turler or r["tur"] in turler]

    # --- kancalar
    def gorev(self):
        pass

    def saatlik(self):
        pass

    def ogren(self):
        pass

    def gorus(self, oneri: dict) -> tuple[int, str]:
        deg = json.loads(oneri.get("degisiklik") or "{}")
        if any(k.startswith(self.alan) for k in deg) if self.alan else False:
            return 0, "alanımda; verim nötr"
        return 0, "alanım dışında"

    def kart(self) -> dict:
        """Panel ve görseller için ajan kartı."""
        son = self.m.db.q("SELECT ts, metin FROM ajan_not WHERE ajan=? ORDER BY id DESC LIMIT 6", (self.kod,))
        return {"kod": self.kod, "ad": self.ad, "unvan": self.unvan, "oda": self.oda, "gorevler": self.gorevler,
                "notlar": son}
