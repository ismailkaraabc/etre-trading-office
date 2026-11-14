"""Ortak yardımcılar: Türkçe sayı/para/süre biçimleri, zaman, kayıt kurulumu, güvenli görev başlatma."""
from __future__ import annotations

import asyncio
import logging
import logging.handlers
import time
from datetime import datetime

from . import VERI

log = logging.getLogger("yardim")


def kayit_kur(ad: str = "motor", seviye=logging.INFO):
    VERI.joinpath("kayit").mkdir(exist_ok=True)
    kok = logging.getLogger()
    if any(getattr(h, "_etre", False) for h in kok.handlers):
        return
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    h = logging.handlers.RotatingFileHandler(VERI / "kayit" / f"{ad}.log", maxBytes=8_000_000, backupCount=4,
                                             encoding="utf-8")
    h.setFormatter(fmt)
    h._etre = True
    kok.addHandler(h)
    kok.setLevel(seviye)
    for gurultu in ("httpx", "httpcore", "websockets", "aiohttp.access", "asyncio", "PIL"):
        logging.getLogger(gurultu).setLevel(logging.WARNING)


def sayi(x, ondalik: int = 2, isaret: bool = False) -> str:
    """1234.5 -> '1.234,50' (Türkçe)."""
    if x is None:
        return "—"
    s = f"{abs(x):,.{ondalik}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if x < 0:
        return "−" + s
    return ("+" + s) if isaret and x > 0 else s


def usd(x, isaret: bool = False, ondalik: int | None = None) -> str:
    if x is None:
        return "—"
    if ondalik is None:
        ondalik = 2 if abs(x) < 1000 else 0
    s = sayi(abs(x), ondalik)
    if x < 0:
        return f"−${s}"
    return f"+${s}" if isaret and x > 0 else f"${s}"


def sol(x, isaret: bool = False) -> str:
    if x is None:
        return "—"
    return sayi(x, 4 if abs(x) < 10 else 2, isaret) + " SOL"


def yuzde(x, ondalik: int = 1, isaret: bool = True) -> str:
    """x = 0.123 -> '+%12,3'."""
    if x is None:
        return "—"
    v = x * 100
    s = sayi(abs(v), ondalik)
    if v < 0:
        return f"−%{s}"
    return f"+%{s}" if isaret and v > 0 else f"%{s}"


def sure(sn) -> str:
    if sn is None:
        return "—"
    sn = max(0, int(sn))
    if sn < 60:
        return f"{sn} sn"
    if sn < 3600:
        return f"{sn // 60} dk"
    if sn < 86400:
        return f"{sn // 3600} sa {sn % 3600 // 60:02d} dk"
    return f"{sn // 86400} g {sn % 86400 // 3600} sa"


def saat(ts=None, fmt: str = "%H:%M") -> str:
    return datetime.fromtimestamp(ts or time.time()).strftime(fmt)


def kisa(adres: str | None, n: int = 4) -> str:
    if not adres:
        return "?"
    return adres if len(adres) <= 2 * n + 1 else f"{adres[:n]}…{adres[-n:]}"


def gun_basi(ts=None) -> float:
    d = datetime.fromtimestamp(ts or time.time())
    return datetime(d.year, d.month, d.day).timestamp()


class Gorevler:
    """Arka plan görevlerine referans tutar (GC'ye karşı) ve çöken görevi kaydeder."""

    def __init__(self):
        self.set: set[asyncio.Task] = set()
        self.coken: dict[str, float] = {}      # 10 Kas: çöken görev adı -> zaman (kalite bekçisi uyarır; önceden yalnız günlükte)

    def baslat(self, coro, ad: str = "görev") -> asyncio.Task:
        t = asyncio.create_task(coro, name=ad)
        self.set.add(t)

        def bitti(tt: asyncio.Task):
            self.set.discard(tt)
            if not tt.cancelled() and tt.exception():
                self.coken[ad] = time.time()
                log.error("görev çöktü: %s", ad, exc_info=tt.exception())
        t.add_done_callback(bitti)
        return t


async def dongu(ad: str, fn, aralik: float, ilk: float = 0.0):
    """Sonsuz döngü: fn() hata verirse kaydeder ve sürer (motor asla bir döngü hatasıyla durmaz)."""
    if ilk:
        await asyncio.sleep(ilk)
    lg = logging.getLogger(ad)
    hata_say = 0
    while True:
        t0 = time.monotonic()
        try:
            r = fn()
            if asyncio.iscoroutine(r):
                await r
            hata_say = 0
            gec = time.monotonic() - t0
            if gec > 5:                                 # 24 Eki: yavaş periyodik işler görünür olsun
                lg.info("%s döngüsü %.1f sn sürdü", ad, gec)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            hata_say += 1
            if hata_say <= 3 or hata_say % 20 == 0:
                lg.exception("%s döngüsü hata verdi (%d)", ad, hata_say)
        try:                                            # 10 Kas: aralık işlevi hata verirse döngü ölmesin
            a = float(aralik() if callable(aralik) else aralik)
        except Exception:  # noqa: BLE001
            a = 60.0
        await asyncio.sleep(max(0.05, a - (time.monotonic() - t0)))
