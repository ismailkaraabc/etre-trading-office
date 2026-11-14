"""21 Eki denetim: tek trader kasayı tıkıyordu (kaldıraç 0x8d7d 6 eşzamanlı pozisyon, başka oda üyeleri 'maruziyet'
ile atlandı). boyut.trader_maks_oran 0.25: bir trader'ın açık ana işlemleri toplam maliyeti kasanın %25'ini geçemez."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


yama("ayar.py", [
    ('"deneme_maks_oran": 0.25,', '"deneme_maks_oran": 0.25, "trader_maks_oran": 0.25,'),
    ('kasanın {deneme_maks_oran} katını geçemez.",',
     'kasanın {deneme_maks_oran} katını geçemez. Tek bir trader\'ın açık işlemleri kasanın {trader_maks_oran} katını geçemez (biri kasayı tıkamasın).",'),
])
yama("kasa.py", [
    ('    def tutar(self, taraf: str, carpan: float = 1.0, deneme: bool = False) -> tuple[float, str | None]:',
     '    def tutar(self, taraf: str, carpan: float = 1.0, deneme: bool = False,\n'
     '              trader_id: int | None = None) -> tuple[float, str | None]:'),
    ('        else:\n            dm, tavan = 0.0, float("inf")\n',
     '        else:\n            dm, tavan = 0.0, float("inf")\n'
     '        kasa_top = o["toplam"] if taraf == "spot" else o["toplam_usd"]\n'
     '        tm = (self.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf=? AND defter=\'ana\' AND trader_id=?"\n'
     '                          " AND durum IN (\'acik\',\'aciliyor\') AND gercek=?", (taraf, trader_id, 1 if o["mod"] == "gercek" else 0), 0)\n'
     '              or 0) if trader_id is not None else 0.0\n'
     '        t_tavan = kasa_top * float(self.ayar.get("boyut.trader_maks_oran") or 1)\n'),
    ('            if dm + s > tavan:\n                return s, "deneme_tavani"\n',
     '            if dm + s > tavan:\n                return s, "deneme_tavani"\n'
     '            if trader_id is not None and tm + s > t_tavan:\n                return s, "trader_tavani"\n'),
    ('        if dm + marj > tavan:\n            return marj, "deneme_tavani"\n',
     '        if dm + marj > tavan:\n            return marj, "deneme_tavani"\n'
     '        if trader_id is not None and tm + marj > t_tavan:\n            return marj, "trader_tavani"\n'),
])
yama("spot/masa.py", [('self.m.kasa.tutar("spot", carpan, deneme=t["durum"] == "deneme")',
                       'self.m.kasa.tutar("spot", carpan, deneme=t["durum"] == "deneme", trader_id=t["id"])')])
yama("kaldirac/masa.py", [('self.m.kasa.tutar("kaldirac", carpan, deneme=t["durum"] == "deneme")',
                           'self.m.kasa.tutar("kaldirac", carpan, deneme=t["durum"] == "deneme", trader_id=t["id"])')])
yama("web/canli.js", [('deneme_tavani: "deneme tavanı dolu",', 'deneme_tavani: "deneme tavanı dolu", trader_tavani: "trader payı dolu",')])
print("trader tavanı yaması tamam")
