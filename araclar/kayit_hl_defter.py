r"""Hyperliquid en iyi alış/satış + gerçekleşen işlem akışı kaydı (3 Ara; DURUM 3 Ara "emilim" deneyi). YALNIZ KAYIT: emir yok, anahtar yok.

Motordan BAĞIMSIZ ayrı süreçtir (motorun para yoluna ve yeniden başlatmasına dokunmaz); halka açık WebSocket'e kendi bağlantısıyla
bağlanır. Her coin için saniyede bir satır: en iyi alış / satış fiyatı ve miktarı (o saniyenin son görüntüsü) + o saniyede
gerçekleşen alıcı ve satıcı (saldıran taraf) hacmi. Çıktı: veri/hl_defter/YYYYMMDD.csv.gz (~25 MB/gün).

    başlat : .venv\Scripts\pythonw.exe -X utf8 araclar\kayit_hl_defter.py        (tek kopya çalışır; PID veri/hl_defter/pid.txt)
    durdur : veri/hl_defter/dur.txt dosyasını oluştur (süreç 5 sn içinde çıkar ve dosyayı siler)

Bilgisayar yeniden başlarsa kendiliğinden BAŞLAMAZ (gözetmene bağlı değil); kayıtta boşluk olur, ölçüm aracı boşluğu atlar.
"""
from __future__ import annotations

import asyncio
import gzip
import json
import os
import sys
import time
from pathlib import Path

import websockets

KOK = Path(__file__).resolve().parent.parent
CIK = KOK / "veri" / "hl_defter"
WS = "wss://api.hyperliquid.xyz/ws"
# 2 Ara gününün işlem hacmine göre en likit 20 sözleşme (deney boyunca SABİT; değiştirilirse DURUM'a yazılır)
COINLER = ["BTC", "ETH", "HYPE", "ZEC", "SOL", "NEAR", "TRUMP", "XMR", "XRP", "MEME", "LIT", "MON", "APE", "PUMP", "WLFI", "ENA",
           "kPEPE", "VVV", "DOGE", "LINK"]
BASLIK = "ts,coin,alis,alis_mik,satis,satis_mik,satici_usd,alici_usd,islem_n,son_fiyat,bbo_yas_sn\n"


def tek_kopya() -> bool:
    CIK.mkdir(parents=True, exist_ok=True)
    p = CIK / "pid.txt"
    try:
        eski = int(p.read_text().strip())
        if eski != os.getpid():
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, eski)       # PROCESS_QUERY_LIMITED_INFORMATION
            if h:
                kod = ctypes.c_ulong()
                ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(kod))
                ctypes.windll.kernel32.CloseHandle(h)
                if kod.value == 259:                                          # STILL_ACTIVE
                    return False
    except (OSError, ValueError, AttributeError):
        pass
    p.write_text(str(os.getpid()))
    return True


class Kayit:
    def __init__(self):
        self.bbo: dict[str, tuple] = {}          # coin -> (alis, alis_mik, satis, satis_mik, yerel_ts)
        self.akis: dict[str, list] = {c: [0.0, 0.0, 0, 0.0] for c in COINLER}   # satici_usd, alici_usd, n, son_fiyat
        self.say = {"satir": 0, "kopma": 0, "mesaj": 0}

    def isle(self, m: dict):
        k, d = m.get("channel"), m.get("data")
        if k == "bbo" and isinstance(d, dict):
            b = d.get("bbo") or [None, None]
            if b[0] and b[1]:
                self.bbo[d["coin"]] = (float(b[0]["px"]), float(b[0]["sz"]), float(b[1]["px"]), float(b[1]["sz"]), time.time())
        elif k == "trades" and isinstance(d, list):
            for t in d:
                a = self.akis.get(t.get("coin"))
                if a is None:
                    continue
                px, sz = float(t["px"]), float(t["sz"])
                a[0 if t.get("side") == "A" else 1] += px * sz               # 'A' = satıcı saldırdı (alışa vurdu), 'B' = alıcı
                a[2] += 1
                a[3] = px

    async def dinle(self):
        while True:
            try:
                async with websockets.connect(WS, ping_interval=20, ping_timeout=30, max_size=None) as ws:
                    for c in COINLER:
                        for tur in ("bbo", "trades"):
                            await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": tur, "coin": c}}))
                    async for ham in ws:
                        self.say["mesaj"] += 1
                        try:
                            self.isle(json.loads(ham))
                        except (ValueError, KeyError, TypeError):
                            continue
            except Exception:  # noqa: BLE001 — bağlantı koptu: bekle, yeniden bağlan (kayıtta boşluk kalır)
                self.say["kopma"] += 1
                await asyncio.sleep(3)

    async def yaz(self):
        dosya, gun = None, None
        dur = CIK / "dur.txt"
        try:
            while True:
                now = time.time()
                await asyncio.sleep(1.0 - (now % 1.0))
                ts = int(time.time())
                if ts % 5 == 0 and dur.exists():
                    dur.unlink(missing_ok=True)
                    return
                g = time.strftime("%Y%m%d", time.localtime(ts))
                if g != gun:
                    if dosya:
                        dosya.close()
                    yol = CIK / f"{g}.csv.gz"
                    yeni = not yol.exists()
                    dosya, gun = gzip.open(yol, "at", encoding="utf-8", compresslevel=6), g
                    if yeni:
                        dosya.write(BASLIK)
                for c in COINLER:
                    b, a = self.bbo.get(c), self.akis[c]
                    if not b:
                        continue
                    dosya.write(f"{ts},{c},{b[0]:g},{b[1]:g},{b[2]:g},{b[3]:g},{a[0]:.2f},{a[1]:.2f},{a[2]},{a[3]:g},{ts - b[4]:.1f}\n")
                    self.akis[c] = [0.0, 0.0, 0, a[3]]
                    self.say["satir"] += 1
                if ts % 30 == 0:
                    dosya.flush()
                    (CIK / "kalp.json").write_text(json.dumps({"ts": ts, "pid": os.getpid(), **self.say}))
        finally:
            if dosya:
                dosya.close()


async def ana():
    k = Kayit()
    d = asyncio.create_task(k.dinle())
    await k.yaz()
    d.cancel()


if __name__ == "__main__":
    if not tek_kopya():
        sys.exit(0)
    asyncio.run(ana())
