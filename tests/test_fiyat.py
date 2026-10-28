"""22 Eki fiyat sıçrama koruması: tek okumalık uç fiyat bekletilir, doğrulanan gerçek rug/pump kabul edilir."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etre2 import fiyat as F  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


class Saat:
    t = 1_000_000.0

    def time(self):
        return self.t

    def monotonic(self):
        return self.t


class Jup:
    def __init__(self):
        self.px = {}

    async def fiyatlar(self, mintler, dusuk=False):
        return {m: self.px[m] for m in mintler if m in self.px}


saat = Saat()
F.time = saat
jup = Jup()
fy = F.Fiyat(db=None, jup=jup, rpc=None)


async def oku(px):
    jup.px["M"] = px
    return (await fy.fiyatlar(["M"], oncelik="ana")).get("M")


async def senaryo():
    ok(await oku(0.0007) == 0.0007, "ilk fiyat kabul (referans yok)")
    saat.t += 5
    ok(await oku(0.0009) == 0.0009, "normal hareket (+%29) kabul")
    saat.t += 5
    ok(await oku(1635.65) is None, "CHOO tipi tek okumalık sıçrama bekletildi")
    ok(fy.son["M"][1] == 0.0009, "bekletilen fiyat son fiyata yazılmadı")
    ok(fy._mum and all(v[1] < 1 for v in fy._mum.values()), "bekletilen fiyat muma işlenmedi")
    saat.t += 5
    ok(await oku(0.00091) == 0.00091, "sonraki normal okuma kabul, şüphe silindi")
    ok("M" not in fy._supheli, "şüpheli kayıt temizlendi")

    # gerçek rug: −%97, ikinci okumada doğrulanır
    saat.t += 5
    ok(await oku(0.000027) is None, "rug ilk okumada bekletildi")
    saat.t += 1
    ok(await oku(0.000027) is None, "3 sn içindeki aynı yanıt doğrulama sayılmadı")
    saat.t += 5
    ok(await oku(0.000026) == 0.000026, "rug ikinci okumada doğrulandı")
    ok(fy.say["sicrama_dogru"] == 1 and fy.say["sicrama"] == 2, f"sayaçlar ({fy.say})")
    saat.t += 5
    ok(await oku(0.000025) == 0.000025, "rug sonrası yeni referansla normal akış")

    # uzun aradan sonra (pencere dışı) büyük fark denetlenmez
    saat.t += F.Fiyat.SICRAMA_PENCERE_SN + 1
    ok(await oku(0.01) == 0.01, "eski referansla karşılaştırma yapılmaz")

    # 20x sınırı: x19 geçer
    saat.t += 5
    ok(await oku(0.19) == 0.19, "x19 tek okumada kabul")


asyncio.run(senaryo())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
