"""2 Kas genel kontrol: 6 sa'te 41 büyük alım (≥3000$) 'gec_sinyal' ile kaçtı — hepsi FOMO akışından, ort. 69 sn geç; 89 akış
büyük alıcısının 61'inin cüzdanı yok (zincirden 1–3 sn'de yakalanamıyor). Cüzdan eşleştirme bütçesi (Helius, saatte 4)
büyük alıcılara öncelikli: son 7 günde ≥kopya_min_usd alan cüzdansız trader puandan bağımsız uygun, geriye taramada önde."""
from pathlib import Path

p = Path("etre2/zincir/eslesme.py")
s = p.read_text(encoding="utf-8")


def yama(eski, yeni):
    global s
    assert s.count(eski) == 1, eski[:60]
    s = s.replace(eski, yeni)


yama('''    def uygun(self, t: dict | None) -> bool:''', '''    def buyuk(self) -> set:
        """Son 7 günde ≥spot.kopya_min_usd alım yapmış trader kimlikleri (kadro önbelleği; 10 dk)."""
        now = time.time()
        o = getattr(self, "_buyuk", None)
        if o and now - o[0] < 600:
            return o[1]
        try:
            ids = set(self.m.kadro["spot"]._buyuk_alicilar(now, doldur=False))
        except Exception:  # noqa: BLE001
            ids = set()
        self._buyuk = (now, ids)
        return ids

    def uygun(self, t: dict | None) -> bool:''')
yama('''        if t["durum"] != "izleniyor":
            return False
        if (t.get("puan") or 0) >= float(self.ayar("min_puan", 45)):''', '''        if t["durum"] != "izleniyor":
            return False
        if t["id"] in self.buyuk():                    # 2 Kas: büyük alıcı (havuz kopyasının kaynağı) her zaman
            return True
        if (t.get("puan") or 0) >= float(self.ayar("min_puan", 45)):''')
yama('''            adaylar.append((t["durum"] != "aday", -kalite, -(t.get("puan") or 0), t["id"]))''',
     '''            adaylar.append((t["id"] not in self.buyuk(), t["durum"] != "aday", -kalite, -(t.get("puan") or 0), t["id"]))''')
yama('''        for _, _, _, tid in adaylar[: int(self.ayar("geriye_tur", 6))]:''',
     '''        for *_, tid in adaylar[: int(self.ayar("geriye_tur", 6))]:''')
p.write_text(s, encoding="utf-8")
print("ok")
