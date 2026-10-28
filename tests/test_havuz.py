"""22 Eki havuz genişletme: HL tutarlılık sırası, Kolscan ayrıştırma, FOMO çoklu anahtar, aday izleyici RPC yolu."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2.fomo import FomoAkis, FomoApi  # noqa: E402
from etre2.hl import lider  # noqa: E402
from etre2.kesif import kolscan_ayristir  # noqa: E402
from etre2.motor import _AdayRpc  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# ---------------- HL tutarlılık sırası
def satir(adr, hesap, gun, hafta, ay, tum, ay_vlm=1e6, tum_vlm=5e6):
    w = lambda pnl, roi, vlm: {"pnl": str(pnl), "roi": str(roi), "vlm": str(vlm)}  # noqa: E731
    return {"ethAddress": adr, "accountValue": str(hesap), "windowPerformances": [
        ["day", w(gun * hesap, gun, 1e4)], ["week", w(hafta * hesap, hafta, 1e5)],
        ["month", w(ay * hesap, ay, ay_vlm)], ["allTime", w(tum * hesap, tum, tum_vlm)]]}


lider._indir = lambda: {"leaderboardRows": [
    satir("0xpatlama", 6000, 0, 3.0, 3.0, 3.0, ay_vlm=1e6, tum_vlm=1e6),      # genç: tek şanslı ay
    satir("0xtutarli", 50000, 0.01, 0.05, 0.3, 2.0),                          # her pencerede kârlı, uzun geçmiş
    satir("0xtumzarar", 50000, 0.01, 0.1, 0.5, -0.2),                         # ay kârlı ama tüm zaman zararda
    satir("0xhaftazarar", 50000, 0.0, -0.05, 0.4, 1.0),                       # hafta zararda
    satir("0xkucuk", 1000, 0.1, 0.1, 0.5, 2.0),                               # hesap küçük
]}
r = lider.isle(5000)
adr = [x["adres"] for x in r]
ok("0xtumzarar" not in adr and "0xhaftazarar" not in adr and "0xkucuk" not in adr, f"tutarsız/küçük elendi ({adr})")
ok(adr and adr[0] == "0xtutarli", f"uzun geçmişli tutarlı hesap genç patlamanın önünde ({adr})")
ok(any(x["adres"] == "0xpatlama" and x["genc"] for x in r), "genç hesap işaretlendi")

# ---------------- Kolscan ayrıştırma (Next.js gömülü JSON, kaçışlı tırnak)
W1, W2 = "J23qr98GjGJJqKq9CBEnyRhHbmkaVxtTJNNxKu597wsA", "3LUfv2u5yzsDtUzPdsSJ7ygPBuqwfycMkjpNreRR2YwX"
ham = ('self.__next_f.push([1,"5:[\\"$\\",\\"div\\",null,{\\"initLeaderboard\\":[{\\"wallet_address\\":\\"' + W1 +
       '\\",\\"name\\":\\"gr3g\\",\\"profit\\":228.6,\\"wins\\":12,\\"losses\\":7,\\"timeframe\\":1},'
       '{\\"wallet_address\\":\\"' + W2 + '\\",\\"name\\":\\"x\\",\\"twitter\\":null,\\"transactions\\":[]},'
       '{\\"wallet_address\\":\\"kisa\\",\\"name\\":\\"y\\"}]}]"])')
k = kolscan_ayristir(ham)
ok([x["wallet_address"] for x in k] == [W1, W2], f"Kolscan cüzdanları ayrıştırıldı, geçersiz atlandı ({k})")
ok(k[0]["timeframe"] == 1 and k[0]["profit"] == 228.6, "liderlik alanları okundu")


# ---------------- FOMO çoklu anahtar
class A:
    def __init__(self, d):
        self.d = d

    def get(self, k, v=None):
        return self.d.get(k, v)


class Yanit:
    def __init__(self, kod, kredi, govde=None):
        self.status_code, self.headers, self._g = kod, {"x-credits-remaining": str(kredi)}, govde or {"traders": []}

    def json(self):
        return self._g

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


async def fomo_test():
    api = FomoApi(A({"anahtar.fomo_api_key": "ANA", "anahtar.fomo_api_ek": "EK1, EK2,ANA"}))
    ok(api.anahtarlar() == ["ANA", "EK1", "EK2"], "anahtarlar sırası, tekrar yok")
    kredi = {"ANA": 40000, "EK1": 0, "EK2": 249000}
    kullanilan = []

    async def get(url, params=None, headers=None):
        k = headers["Authorization"].split()[-1]
        kullanilan.append(k)
        return Yanit(402 if kredi[k] == 0 else 200, kredi[k])
    api.c.get = get
    ok(api.kredi is None, "kredisi bilinmeyen anahtar varken eşik engellemez")
    for _ in range(3):
        await api.liderlik("7d", 1)
    ok(api.kredi == 249000 and api.toplam_kredi() == 289000, f"krediler öğrenildi ({api.kredi}, {api.toplam_kredi()})")
    kullanilan.clear()
    await api.liderlik("7d", 1)
    ok(kullanilan == ["EK2"], f"en çok kredisi olan anahtar kullanılır ({kullanilan})")
    await api.kapat()
    ak = FomoAkis(A({"anahtar.fomo_api_key": "ANA", "anahtar.fomo_api_ek": "EK1"}), None)
    ok(ak._anahtar() == "ANA", "akış önce ana anahtar")
    import time
    ak._gecikmeli["ANA"] = time.time()
    ok(ak._anahtar() == "EK1", "gecikmeli anahtardan sonra gerçek zamanlı olan denenir")


asyncio.run(fomo_test())


# ---------------- aday izleyici RPC yolu
class R:
    def __init__(self, ad, url="x"):
        self.ad, self.url = ad, url
        self.cagri = []

    def url_fn(self):
        return self.url

    async def call(self, m, p=None, tries=3):
        self.cagri.append(m)
        return self.ad

    async def tx(self, imza, tries=5):
        return self.ad


async def rpc_test():
    h, c = R("helius"), R("chainstack")
    y = _AdayRpc(h, c)
    ok(await y.call("getSignaturesForAddress", []) == "helius", "imza sorgusu Helius'a")
    ok(await y.call("getTransaction", []) == "chainstack" and await y.tx("s") == "chainstack", "işlem çözümü Chainstack'e")
    y2 = _AdayRpc(h, R("cs", url=""))
    ok(await y2.tx("s") == "helius", "Chainstack yoksa Helius")


asyncio.run(rpc_test())

# ---------------- FOMO /positions geçmiş özeti
from etre2.kesif import fomo_gecmis_ozet  # noqa: E402


def fp(kar, mal, st="closed", ch="solana", adr="TOK", bought=1.0, entry=1.0, a="2026-10-21T10:00:00Z", b="2026-10-21T11:00:00Z"):
    return {"status": st, "chain": ch, "token": {"address": adr}, "realizedPnlUsd": kar, "costBasisUsd": mal,
            "boughtAmount": bought, "avgEntryPrice": entry, "createdAt": a, "closedAt": b}


oz = fomo_gecmis_ozet([fp(100, 100), fp(-20, 100), fp(-30, 100), fp(5, 100),
                       fp(999, 100, adr="So11111111111111111111111111111111111111112"),   # SOL: hariç
                       fp(50, 100, ch="bsc"), fp(50, 100, st="open"), fp(50, 100, bought=0),  # zincir/açık/transfer
                       fp(50, 5)])                                                             # toz: hariç
ok(oz["fg_n"] == 4, f"yalnız geçerli Solana işlemleri sayıldı ({oz})")
ok(abs(oz["fg_roi"] - 55 / 400) < 1e-9 and abs(oz["fg_roi_kirpik"] - (-45 / 300)) < 1e-9, "ROI ve en iyi hariç ROI")
ok(oz["fg_kazanma"] == 0.5 and abs(oz["fg_tutma_dk"] - 60) < 1e-9, "kazanma oranı ve medyan tutma")
ok(fomo_gecmis_ozet([fp(1, 100)]) == {"fg_n": 1}, "3 işlemden azsa yalnız sayı")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
