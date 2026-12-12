r"""13 Kas: trades akışıyla hızlı görme + ana masa kaldıraç tavanı yardımcıları. Seçimli kopya trader'ları önce 60 sn'lik
yoklamayla görülüyordu (girişlerin görme gecikmesi ~61 sn). Herkese açık 'trades' akışı her işlemde iki tarafın adresini
taşır; izlenen adres görülünce izleyici o trader'ı hemen okur (kaynak hl-tws). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_13kas_hiz.py"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import kurallar as KR  # noqa: E402
from etre2.hl.api import HLIslemWs  # noqa: E402
from etre2.hl.izle import KaldiracIzleyici  # noqa: E402

S = {"ok": 0, "hata": 0}


def ok(k, ad):
    if k:
        S["ok"] += 1
    else:
        S["hata"] += 1
        print("BAŞARISIZ:", ad)


class A(dict):
    def __init__(self, **kw):
        super().__init__(lab_kaldirac={}, **kw)
        self.d = {}

    def get(self, k, v=None):
        return self.d.get(k, v)


class Hl:
    dk_agirlik = 0
    mids = {}

    def __init__(self):
        self.n = 0
        self.poz = {}

    async def durum(self, a, ek=0):
        self.n += 1
        return {"assetPositions": [{"position": {"coin": c, "szi": str(s), "entryPx": "1", "leverage": {"value": 3}}}
                                   for c, s in self.poz.items()], "marginSummary": {"accountValue": "1000"}}


async def main():
    # --- trades mesajı ayrıştırma
    w = HLIslemWs(None)
    w.ayarla(izlenen={"0xAA", "0xbb"})
    simdi = time.time() * 1000
    veri = [{"time": simdi - 500, "users": ["0xaa", "0xcc"]},
            {"time": simdi - 400, "users": ["0xdd", "0xAA"]},           # aynı adres bir kez
            {"time": simdi - 300, "users": ["0xee", "0xbb"]},
            {"time": simdi - 60_000, "users": ["0xbb", "0xff"]}]        # abonelik anındaki eski işlem: yok sayılır
    ok([u for u, _ in w._isle(veri, simdi)] == ["0xaa", "0xbb"], f"izlenen adresler tekrarsız ({w._isle(veri, simdi)})")
    ok(w._isle(veri, simdi)[0][1] == simdi - 500, "ilk işlemin borsa zamanı taşınır")
    w.ayarla(tetik_coin={"SOPH"})
    ok(w._isle([{"coin": "BTC", "time": simdi, "users": ["0xaa", "0x1"]},
                {"coin": "SOPH", "time": simdi, "users": ["0xbb", "0x1"]}], simdi) == [("0xbb", simdi)],
       "tetik_coin dışındaki coin (BTC) tetiklemez")
    w.ayarla(tetik_coin=set())
    ok(w._isle([{"time": simdi - 60_000, "users": ["0xaa", "0x1"]}], simdi) == [], "15 sn'den eski işlem tetiklemez")
    w.ayarla(coinler=["B", "A", "A"])
    ok(w.coinler == ["A", "B"], "coin listesi tekrarsız/sıralı")

    # --- izleyici: tetik, soğuma, kaynak ve gecikme üst sınırı
    olay = []

    async def emit(e):
        olay.append(e)

    ayar = A()
    ayar.d["lab_kaldirac.tetik_ara_sn"] = 3
    hl = Hl()
    iz = KaldiracIzleyici(ayar, hl, emit)
    iz.ayarla({"0xaa": "aday", "0xbb": "lab"}, [], hizli={"0xAA", "0xzz"}, coinler=["SOPH", "BTC"])
    ok(iz.iws.izlenen == {"0xaa"}, f"yalnız izlenen katmandaki hızlı adresler ({iz.iws.izlenen})")
    ok(iz.iws.coinler == ["BTC", "SOPH"], "coinler trades akışına verildi")
    await iz._islem_tetik("0xaa")
    await iz._islem_tetik("0xaa")
    ok(iz._tetik.qsize() == 1, "kuyruktaki adres bir kez")
    await iz._islem_tetik("0xbb")
    ok(iz._tetik.qsize() == 2, "katmandaki her adres tetiklenebilir")
    await iz._islem_tetik("0xyy")
    ok(iz._tetik.qsize() == 2, "izlenmeyen adres tetiklemez")
    a, k, z = await iz._tetik.get()
    ok((a, k) == ("0xaa", "tws"), f"kuyruk (adres, kaynak, zaman) ({a}, {k}, {z})")
    iz._tetikte.discard("0xaa")
    await iz._islem_tetik("0xaa")
    ok(iz._tetik.qsize() == 1, "soğuma (3 sn) içinde yeniden tetiklenmez")
    iz._son_tetik["0xaa"] -= 5
    await iz._islem_tetik("0xaa")
    ok(iz._tetik.qsize() == 2, "soğuma bitince tetiklenir")

    hl.butce, hl.dk_agirlik = 900, 1000
    iz._tetikte.clear(); iz._son_tetik.clear()
    n0 = iz._tetik.qsize()
    await iz._islem_tetik("0xbb")
    ok(iz._tetik.qsize() == n0 and iz.say.get("tetik_atlanan") == 1, "HL ağırlığı (bütçe + ek pay) %95 dolunca tetik atlanır")
    hl.dk_agirlik = 0
    await iz.oku("0xaa", "poll")                           # ilk görüş
    hl.poz = {"SOPH": -1000.0}
    await iz.oku("0xaa", "tws", (time.time() - 4.0) * 1000)
    g = olay[0]["gec_ust"] if olay else None
    ok(len(olay) == 1 and olay[0]["kaynak"] == "hl-tws" and g is not None and 3.9 < g < 5.0,
       f"trades tetiği: kaynak hl-tws, gecikme işlemin borsa zamanından ({g})")
    ayar.d["lab_kaldirac.islem_ws"] = False
    iz.ayarla({"0xaa": "aday"}, [], hizli={"0xaa"}, coinler=["SOPH"])
    ok(iz.iws.coinler == [], "islem_ws kapalıysa abonelik yok")
    ozet = iz.durum_ozet()
    ok("islem_ws" in ozet and ozet["islem_ws"]["izlenen"] == 1, "durum özetinde trades akışı")

    # --- kaldıraç tavanı
    ok(KR.kaldirac_tavan(3, 2, 3, 1) == 2, "secim 2x, maks 3 -> 2x")
    ok(KR.kaldirac_tavan(10, 5, 5, 1) == 4, "maks 5 -> 4x")
    ok(KR.kaldirac_tavan(None, 5, 20, 1) == 1, "trader kaldıracı yok -> 1x")
    ok(KR.kaldirac_tavan(3, 5, 3, 0) == 3, "maks_alti 0 = eski")
    print(f"{S['ok']} geçti, {S['hata']} başarısız")
    return S["hata"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(asyncio.run(main()))
