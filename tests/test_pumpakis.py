"""pump.fun akışı testleri (25 Eki): olay çözümü (canlı doğrulanan düzen), izlenen cüzdan süzme, cüzdan başı izleyicideki
cüzdanın atlanması, satış oranı (PumpSwap: işlem öncesi bakiye; pump.fun: akıştan görülen alım), keşif (gerçek tutar,
çok token, bot eleme, saatlik sınır).
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_pumpakis.py"""
from __future__ import annotations

import asyncio
import hashlib
import struct
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir import pumpakis as P  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def disc(n):
    return hashlib.sha256(f"event:{n}".encode()).digest()[:8]


def pk(i: int) -> bytes:
    return bytes([i]) * 32


def trade(mint, user, lamport, token, alim, ts=1_700_000_000):
    return disc("TradeEvent") + pk(mint) + struct.pack("<QQ?", lamport, token, alim) + pk(user) + struct.pack("<q", ts) + b"\0" * 300


def amm(ad, pool, user, base, once, quote, ts=1_700_000_000):
    f = [ts, base, 0, once, 0, 0, 0, quote, 0, 0, 0, 0, 0, 0]
    return disc(ad) + struct.pack("<q13Q", *f) + pk(pool) + pk(user) + b"\0" * 200


o = P.olay_coz(trade(1, 2, 2_500_000_000, 1_000_000_000, True))
ok(o and o["tur"] == "pump" and o["mint"] == P.b58(pk(1)) and o["user"] == P.b58(pk(2)) and o["alim"]
   and o["lamport"] == 2_500_000_000, f"pump.fun TradeEvent çözüldü ({o})")
o = P.olay_coz(amm("SellEvent", 3, 4, 250, 1000, 7_000_000))
ok(o and o["tur"] == "amm" and not o["alim"] and o["once_bakiye"] == 1000 and o["pool"] == P.b58(pk(3))
   and o["user"] == P.b58(pk(4)), f"PumpSwap SellEvent çözüldü ({o})")
ok(P.olay_coz(b"\1" * 200) is None, "bilinmeyen olay atlandı")


class Ayar:
    def __init__(self):
        self.d = {"lab_spot.izle_max": 5000, "pump_akis.kesif_saatlik": 2}

    def get(self, k, v=None):
        return self.d.get(k, v)


class Kayit:
    def __init__(self):
        self.t = {}
        self.eklenen = []

    def cuzdanla(self, w):
        return self.t.get(w)

    def liste(self, *a):
        return list(self.t.values())

    def ekle(self, taraf, kimlik, ad, cuzdan, kaynak, takip=None):
        r = {"id": len(self.t) + 1, "cuzdan": cuzdan, "kaynak": kaynak, "durum": "izleniyor"}
        self.t[cuzdan] = r
        self.eklenen.append(cuzdan)
        return r

    def param_guncelle(self, tid, d):
        pass


class Iz:
    def __init__(self):
        self.cuzdanlar = {}


class Fiyat:
    def sol_usd_hizli(self):
        return 100.0


class Rpc:
    async def call(self, method, params):
        import base64
        if params[0] == P.b58(pk(3)):          # havuz: base = pk(9), quote = WSOL
            from etre2.zincir.pumpakis import WSOL
            n = 0
            for ch in WSOL:
                n = n * 58 + P._B58.index(ch)
            d = b"\0" * 43 + pk(9) + n.to_bytes(32, "big") + b"\0" * 200
        else:                                    # mint hesabı: ondalık 44. bayt
            d = b"\0" * 44 + bytes([6]) + b"\0" * 40
        return {"value": {"data": [base64.b64encode(d).decode()]}}


class M:
    def __init__(self):
        self.ayar, self.kayit, self.fiyat, self.rpc = Ayar(), Kayit(), Fiyat(), Rpc()
        self.izleyici_oda, self.izleyici_aday = Iz(), Iz()
        self.sinyal = []

    def _izlenir(self, t, cikis):
        return t["durum"] in ("izleniyor", "aday", "oda", "deneme")

    async def _zincir(self, ev):
        self.sinyal.append(ev)


async def ana():
    m = M()
    pa = P.PumpAkis(m)
    # 27 Eki: göreli yenileme — hepsi eşit yavaşsa kimse yenilenmez; yalnız diğerlerinden 15+ sn (3 Kas: 5 -> 15) geride olan
    from collections import deque
    pa._ham_akis = {"pump1": deque([16.0] * 30), "pump2": deque([17.0] * 30), "amm1": deque([16.5] * 30)}
    ok(not any(pa._geride(a) for a in pa._ham_akis), "hepsi 16-17 sn: yenileme yok (kaynak yavaş)")
    pa._ham_akis["amm2"] = deque([25.0] * 30)
    ok(not pa._geride("amm2"), "tek bacak 25 sn (diğerlerinden 8-9 sn geride): gürültü sayılır, yenilenmez")
    pa._ham_akis["amm2"] = deque([35.0] * 30)
    ok(pa._geride("amm2") and not pa._geride("pump1"), "tek bacak 35 sn: yalnız o yenilenir")
    ok(not pa._geride("amm2"), "aynı bacak 5 dk dolmadan yeniden yenilenmez")
    pa._son_yenile = {}
    pa._ham_akis["amm2"] = deque()                 # amm2 yenilendi: ölçümü sıfır ama son medyanı saklı
    ok(not pa._geride("pump2"), "yenilenen bacağın ölçümü yokken de kıyas son medyanlarla (döngü yok)")
    pa._ham_akis, pa._son_med = {"pump1": deque([4.0] * 30), "pump2": deque([22.0] * 30),
                                 "amm1": deque([25.0] * 30), "amm2": deque([24.0] * 30)}, {}
    for a in list(pa._ham_akis):
        pa._geride(a)
    pa._son_yenile = {}
    ok(pa._geride("pump2") and not pa._geride("amm1"), "kıyas aynı aboneliğin eşiyle (pump2 eşinden geride; amm ikisi de yavaş)")
    pa._ham_akis, pa._son_med = {"pump1": deque([20.0] * 30)}, {}
    ok(pa._geride("pump1"), "karşılaştırılacak bacak yoksa mutlak eşik")
    # 12 Kas: FOMO aktarıcı bacağı (küçük, hızlı) tek bacaklı amm'nin kıyasına girmez; kendisi tüm bacaklarla kıyaslanır
    pa._son_yenile = {}
    pa._ham_akis, pa._son_med = {"pump1": deque([20.0] * 30), "pump2": deque([21.0] * 30), "amm1": deque([22.0] * 30),
                                 "fomo1": deque([2.0] * 30)}, {}
    for a in list(pa._ham_akis):
        pa._geride(a)
    pa._son_yenile = {}
    ok(not pa._geride("amm1") and not pa._geride("pump1"), "hızlı FOMO bacağı yüzünden pump/amm bacakları yenilenmez")
    pa._ham_akis["fomo1"] = deque([40.0] * 30)
    ok(pa._geride("fomo1"), "FOMO bacağı diğerlerinden çok gerideyse yenilenir")
    pa._ham_akis, pa._son_med, pa._son_yenile = {}, {}, {}
    # 3 Kas: eşleştirme penceresi — bilinmeyen cüzdanların işlemleri de saniyeye göre saklanır, mint + yön + ±pay süzülür
    pa.bagli = True
    T = 1_700_000_500
    for u, mint, lam, alim, dt in ((70, 80, 2_000_000_000, True, 0), (71, 80, 1_000_000_000, True, 3),
                                   (72, 80, 1_000_000_000, True, 9), (73, 81, 1_000_000_000, True, 1),
                                   (74, 80, 1_000_000_000, False, 1), (75, 80, 10_000_000, True, 0)):
        pa._dagit(P.olay_coz(trade(mint, u, lam, 1_000_000, alim, ts=T + dt)), f"W{u}")
    pen = await pa.pencere(P.b58(pk(80)), True, T, 4.0)
    ok(pen == {P.b58(pk(70)): -2.0, P.b58(pk(71)): -1.0},
       f"pencere: aynı mint + alım + ±4 sn, toz (<0,05 SOL) yok ({pen})")
    ok(await pa.pencere(P.b58(pk(80)), True, T - 5000, 4.0) is None, "saklanan aralık dışı -> None")
    pa._havuz[P.b58(pk(90))] = (P.b58(pk(80)), 6)
    pa._dagit(P.olay_coz(amm("BuyEvent", 90, 76, 1000, 0, 1_000_000_000, ts=T + 2)), "W76")
    pa._dagit(P.olay_coz(amm("BuyEvent", 90, 77, 1000, 0, 3_000_000_000, ts=T + 2)), "W77")
    pen = await pa.pencere(P.b58(pk(80)), True, T, 4.0, usd=100.0, sol_usd=100.0)
    ok(P.b58(pk(76)) in pen and P.b58(pk(77)) not in pen, f"PumpSwap: yalnız tutarı alarma yakın olanın havuzu çözülür ({pen})")
    pa._saniye, pa.bagli = {}, False
    w = P.b58(pk(2))
    m.kayit.t[w] = {"id": 1, "cuzdan": w, "durum": "izleniyor"}
    await pa._olay(P.olay_coz(trade(1, 2, 1_000_000_000, 4_000_000, True)), "IMZA1")
    ok(len(m.sinyal) == 1 and m.sinyal[0]["yon"] == "buy" and abs(m.sinyal[0]["usd"] - 100) < 1e-6
       and m.sinyal[0]["miktar"] == 4.0 and m.sinyal[0]["uid"] == f"sol:IMZA1:{P.b58(pk(1))}", f"izlenen alım sinyali ({m.sinyal})")
    await pa._olay(P.olay_coz(trade(1, 2, 500_000_000, 1_000_000, False)), "IMZA2")
    ok(abs(m.sinyal[-1]["oran"] - 0.25) < 1e-9 and abs(m.sinyal[-1]["kalan"] - 3.0) < 1e-9, "pump.fun satış oranı akıştaki alımdan")
    await pa._olay(P.olay_coz(trade(5, 2, 500_000_000, 1_000_000, False)), "IMZA3")
    ok(m.sinyal[-1]["oran"] is None, "alımı görülmemiş satışta oran yok (lab varsayılanı)")
    m.izleyici_aday.cuzdanlar[w] = "x"
    n = len(m.sinyal)
    await pa._olay(P.olay_coz(trade(1, 2, 1_000_000_000, 1_000_000, True)), "IMZA4")
    ok(len(m.sinyal) == n and pa.say["atla_izleyici"] == 1, "cüzdan başı izleyicideki cüzdan atlandı")
    m.izleyici_aday.cuzdanlar.clear()
    await pa._olay(P.olay_coz(amm("SellEvent", 3, 2, 250_000_000, 1_000_000_000, 2_000_000_000)), "IMZA5")
    s = m.sinyal[-1]
    ok(s["mint"] == P.b58(pk(9)) and abs(s["oran"] - 0.25) < 1e-9 and abs(s["miktar"] - 250) < 1e-9
       and abs(s["kalan"] - 750) < 1e-9, f"PumpSwap satış: havuzdan mint, oran işlem öncesi bakiyeden ({s})")
    # keşif: yalnız gerçek tutarlı alım, 3 farklı token + en az bir satış
    for i, mint in enumerate((11, 12, 13)):
        await pa._olay(P.olay_coz(trade(mint, 20, 600_000_000, 1_000_000, True)), f"K{i}")
    ok(P.b58(pk(20)) not in m.kayit.eklenen, "satışı olmayan cüzdan henüz eklenmedi")
    await pa._olay(P.olay_coz(trade(11, 20, 700_000_000, 1_000_000, False)), "K9")
    ok(P.b58(pk(20)) not in m.kayit.eklenen, "30 dk gözlenmeden eklenmedi (bot oranı ölçülemez)")
    pa._aday[P.b58(pk(20))]["ilk"] -= 3600
    await pa._olay(P.olay_coz(trade(12, 20, 700_000_000, 1_000_000, False)), "K10")
    ok(P.b58(pk(20)) in m.kayit.eklenen and m.kayit.t[P.b58(pk(20))]["kaynak"] == "pump-akis", "aktif gerçek trader eklendi")
    for i, mint in enumerate((11, 12, 13)):
        await pa._olay(P.olay_coz(trade(mint, 21, 100_000_000, 1_000_000, True)), f"T{i}")
    pa._aday.get(P.b58(pk(21)), {}).update(ilk=0)
    await pa._olay(P.olay_coz(trade(11, 21, 100_000_000, 1_000_000, False)), "T9")
    ok(P.b58(pk(21)) not in m.kayit.eklenen, "küçük tutarlı (toz) cüzdan eklenmedi")
    for i in range(40):                                    # bot: saatte 30'dan çok işlem
        await pa._olay(P.olay_coz(trade(30 + i % 5, 22, 900_000_000, 1_000_000, i % 2 == 0)), f"B{i}")
    pa._aday[P.b58(pk(22))]["ilk"] -= 1800                 # 40 işlem yarım saatte -> saatte 80
    await pa._olay(P.olay_coz(trade(30, 22, 900_000_000, 1_000_000, False)), "B99")
    ok(P.b58(pk(22)) not in m.kayit.eklenen and pa._aday[P.b58(pk(22))].get("bot"), "bot cüzdan eklenmedi")
    for u in (23, 24):
        for i, mint in enumerate((11, 12, 13)):
            await pa._olay(P.olay_coz(trade(mint, u, 600_000_000, 1_000_000, True)), f"S{u}{i}")
        pa._aday[P.b58(pk(u))]["ilk"] -= 3600
        await pa._olay(P.olay_coz(trade(11, u, 600_000_000, 1_000_000, False)), f"S{u}9")
    ok(P.b58(pk(23)) in m.kayit.eklenen and P.b58(pk(24)) not in m.kayit.eklenen, "saatlik keşif sınırı (2) uygulandı")
    # izlenen bot: dakikada 6'dan çok işlem -> dışarıda; izleyicinin gürültü listesindeki cüzdan da atlanır
    b = P.b58(pk(40))
    m.kayit.t[b] = {"id": 99, "cuzdan": b, "durum": "izleniyor"}
    n = len(m.sinyal)
    for i in range(12):
        await pa._olay(P.olay_coz(trade(50 + i, 40, 1_000_000_000, 1_000_000, True)), f"G{i}")
    ok(len(m.sinyal) - n == 6 and b in pa.gurultu, f"izlenen bot dakikada 6 işlemden sonra kesildi ({len(m.sinyal) - n})")
    c = P.b58(pk(41))
    m.kayit.t[c] = {"id": 100, "cuzdan": c, "durum": "izleniyor"}
    m.izleyici_aday.gurultu = {c: __import__("time").time()}
    m.izleyici_aday.gurultu_suresi = lambda a: 3600
    n = len(m.sinyal)
    await pa._olay(P.olay_coz(trade(60, 41, 1_000_000_000, 1_000_000, True)), "H1")
    ok(len(m.sinyal) == n, "izleyicinin dışladığı bot akıştan da alınmadı")


asyncio.run(ana())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
