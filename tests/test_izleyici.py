"""Zincir izleyici testleri (ağ yok, 24 Eki tarama 4): aynı cüzdanın işlemleri geliş sırasıyla işlenir; açılışta
açık pozisyonlu trader'lar hemen denetlenir (yeniden başlatma sırasındaki satış kaçmaz).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_izleyici.py"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.ayristir import trader_takas  # noqa: E402
from etre2.zincir.izleyici import Izleyici  # noqa: E402

GECEN, KALAN = 0, []
W, MINT = "TRADER1", "MINTX"


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def tx(alim: bool, ts: float):
    """W cüzdanının MINT alımı (SOL azalır, token artar) ya da tamamını satışı."""
    tok_once, tok_sonra = (0.0, 1000.0) if alim else (1000.0, 0.0)
    sol_once, sol_sonra = (10_000_000_000, 9_000_000_000) if alim else (9_000_000_000, 10_000_000_000)
    def bak(v):
        return [{"owner": W, "mint": MINT, "uiTokenAmount": {"uiAmountString": str(v)}}] if v else []
    return {"blockTime": ts, "meta": {"err": None, "fee": 5000, "preBalances": [sol_once], "postBalances": [sol_sonra],
                                      "preTokenBalances": bak(tok_once), "postTokenBalances": bak(tok_sonra)},
            "transaction": {"message": {"accountKeys": [{"pubkey": W}]}}}


class Rpc:
    def __init__(self):
        self.txler, self.gecikme, self.imzalar = {}, {}, []

    async def tx(self, imza):
        await asyncio.sleep(self.gecikme.get(imza, 0))
        return self.txler.get(imza)

    async def call(self, yontem, params):
        return self.imzalar


async def main():
    ok(trader_takas(tx(True, 1), W)["yon"] == "buy" and trader_takas(tx(False, 2), W)["yon"] == "sell", "örnek işlemler")
    rpc = Rpc()
    sira = []

    async def emit(e):
        sira.append(e["yon"])

    async def su():
        return 100.0
    iz = Izleyici("test", lambda: None, rpc, su, emit, oncelik_fn=lambda: {W})
    iz.cuzdanlar = {W: "oda"}
    now = time.time()
    rpc.txler = {"A": tx(True, now - 2), "S": tx(False, now - 1)}
    rpc.gecikme = {"A": 0.3}                       # alımın getTransaction'ı geç dönüyor
    await asyncio.gather(asyncio.create_task(iz._isle("A", W, "ws")), asyncio.create_task(iz._isle("S", W, "ws")))
    ok(sira == ["buy", "sell"], f"aynı cüzdanda geliş sırası korundu ({sira})")

    # açılış (kopma=0): açık pozisyonlu trader hemen denetlenir; 3 dk'dan yeni satış işlenir
    sira.clear()
    rpc.gecikme = {}
    rpc.txler = {"S2": tx(False, now - 20)}
    rpc.imzalar = [{"signature": "S2", "blockTime": now - 20}, {"signature": "ESKI", "blockTime": now - 3600}]
    iz2 = Izleyici("test2", lambda: None, rpc, su, emit, oncelik_fn=lambda: {W})
    iz2.cuzdanlar = {W: "oda"}
    gorevler = iz2._baglanti_sonrasi(time.time())
    await asyncio.gather(*gorevler)
    ok(sira == ["sell"] and "ESKI" in iz2.gorulen, f"açılışta öncelikli denetim satışı yakaladı ({sira})")
    ok(len(gorevler) == 1, "açılışta tam denetim yok (bütçe)")


asyncio.run(main())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
