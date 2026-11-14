r"""11 Kas: Jupiter Swap V2 (/swap/v2/build) gerçek takas yolu — işlem kurulumu (CU sınırı simülasyondan, öncelik fiyatı
tavanı, Sender bahşişi, adres tabloları), bant aşımında gönderim yok, her başka hatada v1 yoluna düşüş. Ağ yok, gerçek anahtar yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_11kas_v2.py"""
from __future__ import annotations

import asyncio
import base64
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from solders.keypair import Keypair  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.zincir import WSOL  # noqa: E402
from etre2.zincir.yurutucu import SENDER_BAHSIS, Yurutucu, YurutmeHata  # noqa: E402

GECEN, KALAN = 0, []
CB = "ComputeBudget111111111111111111111111111111"
PROG = str(Pubkey.new_unique())
ALT = str(Pubkey.new_unique())
ALT_ADR = [str(Pubkey.new_unique()) for _ in range(3)]


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def ix(prog, data: bytes, hesaplar=()):
    return {"programId": prog, "data": base64.b64encode(data).decode(),
            "accounts": [{"pubkey": a, "isSigner": False, "isWritable": True} for a in hesaplar]}


class Yanit:
    def __init__(self, kod, govde):
        self.status_code, self._g, self.text = kod, govde, str(govde)

    def json(self):
        return self._g


class Jup:
    def __init__(self):
        self.mod, self.cagri, self.out = "ok", [], 5_000_000

    async def istek(self, method, yol, dusuk=False, **kw):
        self.cagri.append((method, yol, kw.get("params")))
        if self.mod == "http":
            return Yanit(500, {"error": "x"})
        fiyat = bytes([3]) + (500_000).to_bytes(8, "little")          # SetComputeUnitPrice 500k µlamport
        return Yanit(200, {
            "outAmount": str(self.out), "priceImpactPct": "0.001", "transactionVersion": 0,
            "computeBudgetInstructions": [ix(CB, fiyat)],
            "setupInstructions": [ix(PROG, b"\x01", ALT_ADR[:1])],
            "swapInstruction": ix(PROG, b"\x02", ALT_ADR),
            "cleanupInstruction": None, "otherInstructions": [],
            "addressesByLookupTableAddress": {ALT: ALT_ADR},
            "blockhashWithMetadata": {"blockhash": list(bytes(32)), "lastValidBlockHeight": 777}})

    async def teklif(self, giris, cikis, ham, bps=800, dusuk=False):
        self.cagri.append(("GET", "/swap/v1/quote", None))
        return {"outAmount": str(self.out), "priceImpactPct": "0.001"}


class Rpc:
    def __init__(self):
        self.sim, self.sim_hata, self.units = [], None, 200_000

    async def call(self, method, params=None, tries=3):
        if method == "getLatestBlockhash":
            return {"value": {"blockhash": "11111111111111111111111111111111", "lastValidBlockHeight": 999}}
        if method == "simulateTransaction":
            self.sim.append(params)
            return {"value": {"err": self.sim_hata, "unitsConsumed": self.units, "logs": []}}
        return None


class Cuzdan:
    def __init__(self):
        self.kp = Keypair()
        self.adres = str(self.kp.pubkey())


def cb_degerleri(tx):
    m = tx.message
    keys = list(m.account_keys)
    lim = fiyat = None
    for c in m.instructions:
        if str(keys[c.program_id_index]) == CB:
            d = bytes(c.data)
            if d[0] == 2:
                lim = int.from_bytes(d[1:5], "little")
            if d[0] == 3:
                fiyat = int.from_bytes(d[1:9], "little")
    return lim, fiyat, keys


async def ana():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        ayar = Ayar(Path(td) / "s.json")
        db = DB(Path(td) / "t.db", SEMA)
        jup, rpc = Jup(), Rpc()
        y = Yurutucu(ayar, db, rpc, jup, Cuzdan(), None)
        await y.c.aclose()

        q, (tx, son) = await y._kur_v2(WSOL, "M", 100_000_000, 400, 0.1, 1.0, True, None)
        p = jup.cagri[-1][2]
        ok(jup.cagri[-1][1] == "/swap/v2/build" and p["taker"] == y.cuzdan.adres and p["slippageBps"] == "400",
           "v2 build: taker + kayma parametreleri")
        ok(int(p["maxBytes"]) < 1232, "bahşiş/CU talimatlarına yer bırakılıyor (maxBytes)")
        ok(son == 999, "kendi blok özetimiz ve geçerlilik bloğu kullanıldı")
        ok(len(rpc.sim) == 1, "gönderimden önce bir simülasyon")
        lim, fiyat, keys = cb_degerleri(tx)
        ok(lim == int(200_000 * 1.15) + 3000, f"CU sınırı simülasyondan ({lim})")
        tavan = int(y._oncelik(0.1, 1.0) * 1_000_000 / lim)
        ok(fiyat == min(500_000, tavan), f"öncelik fiyatı bütçeyle sınırlı ({fiyat} µlamport, tavan {tavan})")
        ok(any(str(k) in SENDER_BAHSIS for k in keys), "Sender bahşişi eklendi")
        ok(len(tx.message.address_table_lookups) == 1, "Jupiter'in adres tablosu kullanıldı (RPC'siz)")
        ok(tx.signatures[0] != tx.signatures[0].default(), "imzalı")

        q, (tx, son) = await y._kur_v2(WSOL, "M", 100_000_000, 400, 0.1, 1.0, False, None)
        lim, fiyat, keys = cb_degerleri(tx)
        ok(not any(str(k) in SENDER_BAHSIS for k in keys), "Sender kapalıyken bahşiş yok")

        # bant: gönderilecek teklif alt sınırın altında -> 'bant' (v1'e düşmez), simülasyon bile yok
        n = len(rpc.sim)
        try:
            await y._takas("alim", WSOL, "M", 100_000_000, "M", 0.1, None, min_cikis=jup.out + 1)
            ok(False, "bant hatası bekleniyordu")
        except YurutmeHata as e:
            ok(e.kod == "bant", "v2 bant aşımı")
        ok(len(rpc.sim) == n and not db.val("SELECT COUNT(*) FROM islem"), "bant aşımında işlem kurulmadı/kaydedilmedi")
        ok(not any(c[1] == "/swap/v1/quote" for c in jup.cagri), "bant aşımında v1'e düşülmedi")

        # simülasyon hatası -> v1 yoluna düşer (v1 kendi kurulumunu yapar)
        rpc.sim_hata = {"InstructionError": [3, {"Custom": 1}]}
        try:
            await y._kur_v2(WSOL, "M", 100_000_000, 400, 0.1, 1.0, True, None)
            ok(False, "simülasyon hatası bekleniyordu")
        except YurutmeHata as e:
            ok(e.kod == "simulasyon", "v2 simülasyon hatası işaretli")

        dustu = []

        async def v1_kur(q, sol, kat):
            dustu.append(q)
            raise YurutmeHata("v1 sahte durdu")
        y._kur_sender = v1_kur
        y._kur_swap = v1_kur
        try:
            await y._takas("satim", "M", WSOL, 1000, "M", 0.1, None)
        except YurutmeHata as e:
            ok("v1 sahte" in str(e), "v2 simülasyon hatasında v1 yoluna düşüldü")
        ok(y.say.get("v2_hata", 0) >= 1, "v2 hatası sayıldı")
        jup.mod = "http"
        rpc.sim_hata = None
        try:
            await y._takas("satim", "M", WSOL, 1000, "M", 0.1, None)
        except YurutmeHata:
            pass
        ok(len(dustu) == 2, "v2 HTTP hatasında v1 yoluna düşüldü")
        ayar.ayarla({"spot.jup_v2": False}, "test")
        jup.mod, n = "ok", len(rpc.sim)
        try:
            await y._takas("satim", "M", WSOL, 1000, "M", 0.1, None)
        except YurutmeHata:
            pass
        ok(len(rpc.sim) == n and len(dustu) == 3, "spot.jup_v2 kapalıyken doğrudan v1")


asyncio.run(ana())

# 11 Kas: motorun __init__'i bir METODU öznitelikle ezmemeli (self.yedek = Yedek(...) günlük DB yedeğini 'not callable' ile bozmuştu)
import inspect  # noqa: E402
import re  # noqa: E402

from etre2.motor import Motor  # noqa: E402
metotlar = {ad for ad, v in vars(Motor).items() if callable(v)}
atanan = set(re.findall(r"self\.(\w+)\s*=(?!=)", inspect.getsource(Motor)))
ok(not (metotlar & atanan), f"Motor özniteliği metodu ezmiyor ({sorted(metotlar & atanan)})")
# 11 Kas: seçim karnesi piyasasız ölçü
from etre2.bekci import piyasasiz  # noqa: E402
Y = {"long": {"n": 30, "ort": -0.01}, "short": {"n": 40, "ort": 0.012}}
z = piyasasiz(Y, 70, 0.004, 0.002)
ok(abs(z["denge"] - 0.001) < 1e-12 and z["gecti"], "yön dengeli artı + BTC'den arındırılmış 1 std. hata üstünde: geçti")
z = piyasasiz({"long": {"n": 30, "ort": -0.02}, "short": {"n": 40, "ort": 0.012}}, 70, 0.004, 0.002)
ok(not z["gecti"] and any("yön dengeli" in s for s in z["sorun"]), "kâr yalnız tek yönden (düşen piyasada short): geçmedi")
ok(not piyasasiz(Y, 70, 0.002, 0.0025)["gecti"], "standart hata içinde: geçmedi")
ok(not piyasasiz({"long": {"n": 5, "ort": 0.01}, "short": {"n": 70, "ort": 0.01}}, 75, 0.01, 0.001)["gecti"], "tek yönde az kapanış: geçmedi")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
