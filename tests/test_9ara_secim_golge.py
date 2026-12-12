"""9 Ara: seçimli kopya kapalıyken (trend modu) seçim gölge ölçümü için sürer (kaldirac.secim_golge); gerçek giriş yine secim_ana'ya bağlı."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.kaldirac.secim import Secim  # noqa: E402

GECEN, KALAN = 0, []


def ok(kosul, ad):
    global GECEN
    if kosul:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Ayar(dict):
    def get(self, a, v=None):
        if "." in a:
            b, c = a.split(".", 1)
            return self[b].get(c, v)
        return super().get(a, v)


class Db:
    def __init__(self):
        self.yaz = {}

    def meta(self, k, v=None):
        return v

    def meta_yaz(self, k, v):
        self.yaz[k] = v


class M:
    def __init__(self, k):
        self.ayar = Ayar({"kaldirac": {"secim_coin_n": 5, "secim_haric": [], **k}})
        self.db = Db()
        self.hl_meta = {"BTC": {"hacim": 10}, "ETH": {"hacim": 5}}


def kos(k):
    m = M(k)
    s = Secim(m)
    s.hesapla = lambda: ({"0xabc"}, 7)
    asyncio.run(s.tur())
    return s, m


s, m = kos({"secim_ana": False})                      # varsayılan secim_golge yok -> True
ok(s.secilen == {"0xabc"} and "kal_secim_son" in m.db.yaz, "trend modunda seçim gölge için hesaplanır")
s, m = kos({"secim_ana": False, "secim_golge": False})
ok(s.secilen == set() and not m.db.yaz, "secim_golge kapalı: hesap yok")
s, m = kos({"secim_ana": True, "secim_golge": False})
ok(s.secilen == {"0xabc"}, "secim_ana açık: her zaman hesap")
ok(s.uygun({"kimlik": "0xABC"}, "BTC") is True, "uygun() gölge etiketi için çalışır")

src = (Path(__file__).resolve().parent.parent / "etre2" / "kaldirac" / "masa.py").read_text(encoding="utf-8")
ok('if e["eylem"] == "open" and self.m.ayar.get("kaldirac.secim_ana"):\n            if self.m.kal_secim.uygun' in src.replace("\r\n", "\n"),
   "gerçek seçim girişi yine secim_ana kapısında")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
