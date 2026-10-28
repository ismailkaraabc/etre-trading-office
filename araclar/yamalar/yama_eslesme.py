"""21 Eki: zincirden cüzdan eşleştirme (etre2/zincir/eslesme.py) motora ve ayarlara bağlanır."""
from pathlib import Path

K = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = K / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert eski in s, f"{yol}: bulunamadı: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("motor.py", [
    ('''        self.uzun = Uzun(self)''', '''        self.uzun = Uzun(self)
        from .zincir.eslesme import CuzdanEslesme
        self.eslesme = CuzdanEslesme(self)'''),
    ('''    async def _akis(self, a: dict):
        t = self.kesif.akis_trader(a)
        if not t or t["durum"] not in IZLENIR:
            return''', '''    async def _akis(self, a: dict):
        t = self.kesif.akis_trader(a)
        if not t or t["durum"] not in IZLENIR:
            return
        self.eslesme.akis(a, t)                 # cüzdanı bilinmiyorsa zincirden eşleştir (FOMO kredisi harcamaz)'''),
])
yama("ayar.py", [('''    "uzun": {   # uzun dönem keşif''', '''    "eslesme": {   # zincirden cüzdan eşleştirme (etre2/zincir/eslesme.py)
        "acik": True, "saatlik": 120, "min_puan": 50,
    },
    "uzun": {   # uzun dönem keşif''')])
print("bağlandı")
