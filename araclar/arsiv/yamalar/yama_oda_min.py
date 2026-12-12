"""Bir kerelik yama: oda en az oda_min kişi — aday yetmezse en yüksek puanlı izlenenlerle deneme koltuğu."""
from pathlib import Path

p = Path(__file__).resolve().parent.parent / "etre2" / "kadro.py"
s = p.read_text(encoding="utf-8")
eski = '''        aday_sira = [t for t in sorted(K.liste(self.taraf, ("aday",)), key=lambda t: -puanlar.get(t["id"], 0))
                     if self.taraf != "spot" or t.get("cuzdan")]'''
yeni = '''        aday_sira = [t for t in sorted(K.liste(self.taraf, ("aday",)), key=lambda t: -puanlar.get(t["id"], 0))
                     if self.taraf != "spot" or t.get("cuzdan")]
        if len(aday_sira) < bos - len(deneme):
            # aday yetmiyor: en yüksek puanlı izlenenler (verisi olan, elenmemiş, spot'ta cüzdanı bilinen)
            ek = []
            for t in sorted(K.liste(self.taraf, ("izleniyor",)), key=lambda t: -puanlar.get(t["id"], 0)):
                prm = json.loads(t.get("param") or "{}")
                if prm.get("bayrak") or (self.taraf == "spot" and not t.get("cuzdan")):
                    continue
                if self.taraf == "kaldirac" and not (prm.get("lider_ts") or prm.get("dogrula_ts")):
                    continue
                if not (prm.get("_n") or prm.get("ay_roi") is not None):
                    continue
                ek.append(t)
            aday_sira += ek'''
assert eski in s
s = s.replace(eski, yeni)
p.write_text(s, encoding="utf-8")
print("tamam")
