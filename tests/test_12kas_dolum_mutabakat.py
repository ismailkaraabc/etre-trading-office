r"""12 Kas: kaldıraç dolum mutabakatı — kesinti sırasında kaçırılan tam kapanış (kapatıp yeniden açma) ve kısmi azaltma.
Ağ yok, sahte HL/masa. Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_12kas_dolum_mutabakat.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2 import motor as MT  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


B = MT.Motor.kal_beklenen_oran
T0 = 1_000_000


def f(t, d, sz, sp):
    return {"time": T0 + t, "dir": d, "sz": str(sz), "startPosition": str(sp), "coin": "X"}


ok(B([], "long", T0, T0 + 10**9) == 1.0, "dolum yoksa oran 1")
ok(abs(B([f(10, "Close Long", 50, 100)], "long", T0, T0 + 10**9) - 0.5) < 1e-9, "yarı kapatma 0,5")
ok(abs(B([f(10, "Close Long", 50, 100), f(20, "Open Long", 100, 50), f(30, "Close Long", 75, 150)], "long", T0, T0 + 10**9)
       - 0.25) < 1e-9, "ekleme arası iki azaltma çarpılır (0,5 × 0,5)")
ok(B([f(10, "Close Long", 100, 100), f(20, "Open Long", 500, 0)], "long", T0, T0 + 10**9) == 0.0,
   "tam kapatıp yeniden açma -> 0 (AERO)")
ok(B([f(10, "Long > Short", 150, 100)], "long", T0, T0 + 10**9) == 0.0, "yön değişimi -> 0")
ok(B([f(10, "Close Short", 50, -100)], "long", T0, T0 + 10**9) == 1.0, "ters yön dolumu long'u etkilemez")
ok(abs(B([f(10, "Close Short", 25, -100)], "short", T0, T0 + 10**9) - 0.75) < 1e-9, "short azaltma")
ok(B([f(-5, "Close Long", 100, 100)], "long", T0, T0 + 10**9) == 1.0, "açılışımızdan önceki dolum sayılmaz")
ok(B([f(10, "Close Long", 100, 100)], "long", T0, T0 + 5) == 1.0, "son 15 dk (son_ms sonrası) dolumu sayılmaz")


# ---- uçtan uca: sahte motor
class HL:
    def __init__(self, dol):
        self.dol = dol

    async def dolumlar(self, k, bas, son=None):
        return [x for x in self.dol.get(k, []) if bas <= x["time"] <= (son or 10**15)]


class Masa:
    def __init__(self, db):
        self.db, self.kapat, self.azalt = db, [], []

    async def _kapat(self, p, oran, neden):
        self.kapat.append((p["id"], oran, neden))

    async def _azalt(self, p, oran):
        self.azalt.append((p["id"], round(oran, 4)))


class Kayit:
    def __init__(self, m):
        self.m = m

    def get(self, tid):
        return self.m.get(tid)


class SM:
    KAL_DOLUM_GEC_SN = MT.Motor.KAL_DOLUM_GEC_SN
    kal_beklenen_oran = staticmethod(MT.Motor.kal_beklenen_oran)
    kal_dolum_mutabakat = MT.Motor.kal_dolum_mutabakat


db = DB(Path(tempfile.mkdtemp()) / "t.db", SEMA)
now = time.time()
ac = now - 8 * 3600
ms = lambda t: int(t * 1000)  # noqa: E731


def poz(tid, coin, yon, kalan, miktar=100.0, dj=None):
    return db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=tid, varlik=coin, yon=yon, durum="acik",
                                    acilis_ts=ac, miktar=miktar, kalan=kalan,
                                    durum_json=json.dumps(dj if dj is not None else {"secim": 1})))


p_aero = poz(1, "AERO", "long", 100)                       # trader tam kapattı + yeniden açtı -> kapat
p_spx = poz(2, "SPX", "long", 100)                         # trader %71 azalttı -> azalt
p_grass = poz(3, "GRASS", "long", 49.5, dj={"secim": 1, "bek_az": 0.52})   # canlıda işlenmiş -> dokunma
p_taze = poz(4, "INJ", "short", 100)                       # azaltma son 15 dk içinde -> dokunma (canlı yol işler)
p_eski = poz(5, "ZEC", "long", 100, dj={})                 # seçimli değil -> dokunma
dol = {
    "a1": [f(0, "Close Long", 10, 10) | {"time": ms(now - 6 * 3600), "coin": "AERO"},
           f(0, "Open Long", 50, 0) | {"time": ms(now - 5 * 3600), "coin": "AERO"}],
    "a2": [f(0, "Close Long", 71, 100) | {"time": ms(now - 4 * 3600), "coin": "SPX"}],
    "a3": [f(0, "Close Long", 50, 100) | {"time": ms(now - 7 * 3600), "coin": "GRASS"},
           f(0, "Close Long", 26, 50) | {"time": ms(now - 6 * 3600), "coin": "GRASS"}],
    "a4": [f(0, "Close Short", 50, -100) | {"time": ms(now - 300), "coin": "INJ"}],
    "a5": [f(0, "Close Long", 100, 100) | {"time": ms(now - 3 * 3600), "coin": "ZEC"}],
}
sm = SM()
sm.db, sm.hl, sm.kal_masa = db, HL(dol), Masa(db)
sm.kayit = Kayit({i: {"id": i, "kimlik": f"a{i}", "ad": f"t{i}"} for i in range(1, 6)})
asyncio.run(sm.kal_dolum_mutabakat())
ok(sm.kal_masa.kapat == [(p_aero, 1.0, "trader_kapatti")], f"AERO kapatıldı {sm.kal_masa.kapat}")
az = dict(sm.kal_masa.azalt)
ok(p_spx in az and abs(az[p_spx] - 0.71) < 1e-3, f"SPX %71 azaltıldı {sm.kal_masa.azalt}")
# 12 Kas akşam: bekleyen azaltması yarıyı geçen pozisyon (GRASS bek_az 0,52) oran 0 ile yeniden değerlendirilir —
# _azalt kırıntı 10$ altındaysa tamamını kapatır, değilse beklemeye devam eder; mutabakatın kendisi fark uygulamaz
ok(az.get(p_grass) == 0.0 and len(az) == 2, f"GRASS yalnız yeniden değerlendirildi (oran 0) {sm.kal_masa.azalt}")
ok(all(x[0] not in (p_grass, p_taze, p_eski) for x in sm.kal_masa.kapat) and p_taze not in az and p_eski not in az,
   "taze/seçimsiz pozisyonlara dokunulmadı, GRASS kapatılmadı")
ok(db.val("SELECT COUNT(*) FROM olay WHERE metin LIKE 'Kaçırılan%'") == 2, "iki düzeltme olayı (Telegram) yazıldı")

print(f"{GECEN} test geçti" if not KALAN else f"{GECEN} geçti, {len(KALAN)} BAŞARISIZ")
sys.exit(1 if KALAN else 0)
