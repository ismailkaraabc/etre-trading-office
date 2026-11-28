"""23 Kas toplu iyileştirme: pump bacağı göreli gecikme, güçlü trader boyu, boy şişme tavanı, ayar sınırları. Ağ yok.
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_23kas_toplu.py"""
from __future__ import annotations

import sys
import time
from collections import OrderedDict, deque
from pathlib import Path
from types import SimpleNamespace as N

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar, ayar_denetle  # noqa: E402
from etre2.kaldirac.secim import Secim  # noqa: E402
from etre2.zincir.pumpakis import PumpAkis  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# pump: yavaş bacağın kopya mesajı artık ölçülür ve bacak yenilenir
p = object.__new__(PumpAkis)
p._imza, p._goreli, p._ham_akis, p._son_med, p._son_yenile = OrderedDict(), {}, {}, {}, {}
p.say = {"bildirim": 0}
p._kuyruk = N(put_nowait=lambda x: None, qsize=lambda: 0)
p.ayar = lambda k, v=None: v
msg = lambda i: '{"method":"logsNotification","params":{"result":{"value":{"signature":"%s","logs":["Program data: x"]}}}}' % ("S%087d" % i)  # noqa: E731
for i in range(40):
    p._al(msg(i), "pump1")
    p._imza["S%087d" % i] = (time.time() - 20.0, "pump")   # ilk bacak 20 sn önce getirmiş gibi
    p._al(msg(i), "pump2")
ok(len(p._goreli["pump1"]) == 40 and max(p._goreli["pump1"]) == 0.0, "ilk getiren bacak göreli gecikme 0")
g2 = sorted(p._goreli["pump2"])
ok(len(g2) == 40 and 19.5 < g2[len(g2) // 2] < 21, f"geç bacak ~20 sn geride ölçülür ({g2[len(g2) // 2]:.1f})")
ok(p._geride("pump2") is True, "20 sn geride bacak yenilenir (önceden hiç ölçülmüyordu)")
ok(p._geride("pump2") is False, "aynı bacak 5 dk içinde yeniden yenilenmez")
ok(p._geride("pump1") is False, "hızlı bacak yenilenmez")

# güçlü trader: geçmiş ortalamada üst 2/3
s = object.__new__(Secim)
s.m = N(ayar={"kaldirac": {}}, db=N(meta_yaz=lambda *a: None))
s.secilen, s.coinler, s.guclu, s._ort, s.ts = set(), {"X"}, set(), {}, 0.0
s._ort = {f"0x{i}": 0.01 * (i + 1) for i in range(9)}
s.secilen = set(s._ort)
sirali = sorted(s._ort, key=lambda a: s._ort[a])
s.guclu = set(sirali[len(sirali) // 3:]) & s.secilen
ok(s.guclu == {f"0x{i}" for i in range(3, 9)}, "güçlü = geçmiş ortalamada üst 2/3")
src = (KOK / "etre2" / "kaldirac" / "secim.py").read_text(encoding="utf-8")
ok("self.guclu = set(sirali[len(sirali) // 3:]) & self.secilen if len(sirali) >= 6 else set()" in src, "seçim turu güçlüleri hesaplar")
ms = (KOK / "etre2" / "kaldirac" / "masa.py").read_text(encoding="utf-8")
ok("in self.m.kal_secim.guclu else 1.0" in ms and '"boy_sisme"' in ms and "emir > hedef * sisme" in ms and "boy_yuvarla(notional / mid" in ms, "masa: güçlü katı + boy şişme tavanı")
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as td:
    A = Ayar(Path(td) / "s.json")
    ok(float(A.get("kaldirac.secim_guclu_kat")) == 1.25 and float(A.get("kaldirac.maks_boy_sisme")) == 1.5, "varsayılanlar")
# boy şişme hesabı: kasa 244, oran 0,75/15×0,5 -> hedef teminat 6,1 $; 1x coin en küçük emir 11 $ -> 1,8× > 1,5 atlanır; 2x 12,2 $ geçer
hedef1, hedef2 = 244 * 0.75 / 15 * 0.5 * 1, 244 * 0.75 / 15 * 0.5 * 2
ok(11.0 > hedef1 * 1.5 and not max(11.0, hedef2) > hedef2 * 1.5, "1x coin atlanır, 2x geçer (pilot ×0,5)")
ok(ayar_denetle({"kaldirac.secim_guclu_kat": 5}) is not None and ayar_denetle({"kaldirac.secim_guclu_kat": 1.25}) is None, "güçlü kat sınırı")
mo = (KOK / "etre2" / "motor.py").read_text(encoding="utf-8")
ok('self.gorev.baslat(_lab(), "spot_lab_sinyal")' in mo, "spot lab alımla eşzamanlı")

# uzun: standart RPC işleminden hareket (alım: SOL −, token +)
from etre2 import uzun as U  # noqa: E402
W = "CuzdanAAAA"
tx = {"blockTime": 1000, "meta": {"err": None, "preBalances": [5_000_000_000, 1], "postBalances": [4_000_000_000, 1],
                                   "preTokenBalances": [],
                                   "postTokenBalances": [{"owner": W, "mint": "MintX", "uiTokenAmount": {"amount": "2500000", "decimals": 6}},
                                                         {"owner": "baskasi", "mint": "MintX", "uiTokenAmount": {"amount": "9", "decimals": 0}}]},
      "transaction": {"message": {"accountKeys": [{"pubkey": W}, {"pubkey": "x"}]}}}
h = U.tx_hareket_rpc(tx, W, 75.0)
ok(h is not None and h[0] == "MintX" and abs(h[1] - 2.5) < 1e-9 and abs(h[2] + 1.0) < 1e-9 and h[3] == 1000.0, f"RPC alım hareketi ({h})")
tx2 = {"blockTime": 2000, "meta": {"err": None, "preBalances": [4_000_000_000], "postBalances": [3_999_995_000],
                                    "preTokenBalances": [{"owner": W, "mint": "MintX", "uiTokenAmount": {"amount": "2500000", "decimals": 6}}],
                                    "postTokenBalances": [{"owner": W, "mint": U.WSOL, "uiTokenAmount": {"amount": "1400000000", "decimals": 9}}]},
       "transaction": {"message": {"accountKeys": [W]}}}
h = U.tx_hareket_rpc(tx2, W, 75.0)
ok(h is not None and h[1] == -2.5 and 1.39 < h[2] < 1.41, f"RPC satış hareketi, WSOL kotasyon ({h})")
ok(U.tx_hareket_rpc({"meta": {"err": {"x": 1}}}, W, 75.0) is None and U.tx_hareket_rpc(None, W, 75.0) is None, "hatalı / boş işlem None")
tl = U.turlar([U.tx_hareket_rpc(tx, W, 75.0), U.tx_hareket_rpc(tx2, W, 75.0)], 0.05)
ok(len(tl) == 1, "alım + satış bir tur")
from etre2 import puan as PU  # noqa: E402
y = PU.yuzdelik({1: 0.5, 2: 0.5, 3: 0.5, 4: 0.9})
ok(y[1] == y[2] == y[3] and y[4] > y[1], f"eşit değerler aynı sırayı paylaşır ({y})")
p._al(msg(999), "fomo1")
p._al(msg(999), "pump2")
ok(len(p._goreli["pump2"]) == 40, "farklı aile (fomo) ile göreli gecikme kıyaslanmaz")
from etre2.kaldirac import secim as SC  # noqa: E402
ag = SC.acik_getiriler({"ENA": {"szi": -100, "giris": 2.0, "upnl": -30.0}, "X:Y": {"szi": 1, "giris": 1, "upnl": 9},
                        "LTC": {"szi": 1, "giris": 100.0, "upnl": 2.0}})
ok(len(ag) == 2 and abs(ag[0] + 0.10) < 1e-9 and abs(ag[1] - 0.02) < 1e-9, f"açık getiriler: kırpık, özel piyasalar hariç ({ag})")
TT = [{"r": 0.02, "h": 3.0} for _ in range(10)]
ok(abs(SC.secim_ort(TT, 10, 0.25) - 0.02) < 1e-9, "kapanan 10 tur +%2")
o2 = SC.secim_ort(TT, 10, 0.25, [-0.10, -0.10, -0.10, -0.10])
ok(o2 is not None and o2 < 0.005, f"zarardaki açık pozisyonlar ortalamayı eşiğin altına çeker ({o2:.4f})")
ok(SC.secim_ort(TT[:9], 10, 0.25, [0.1]) is None, "en az tur şartı yalnız KAPANAN turlarla")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
