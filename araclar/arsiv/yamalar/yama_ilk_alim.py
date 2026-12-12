"""22 Eki: 'ilk_alim_degil' yanlış atlıyordu. Kural "son 24 saatte bu tokendan önceki alım yok" idi; trader tokendan
TAM çıkıp yeniden girdiğinde (yeni işlem) eski alım yüzünden atlanıyordu. 48 saatte 193 atlamanın 82'si tam çıkış
sonrası yeni ilk alım, 73'ü o yeni işlemin sonraki alımları, yalnız 38'i gerçek ek alım/önceki deneme.
Yeni kural (lab + ana ortak, motor._ilk_mi): pencere = max(24 saat önce, trader'ın bu tokendan son TAM çıkışı
[zincir satışı, oran ≥ 0.98]); toz alımlar (spot.min_trader_usd altı) önceki alım sayılmaz.
Akıştan gelen satışta oran bilinmez -> cüzdanı bilinmeyen trader'da davranış değişmez."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "etre2" / "motor.py"
s = p.read_text(encoding="utf-8")
eski = '''    def _ilk_mi(self, tid: int, mint: str, ts: float, sid: int) -> bool:
        return not self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='buy' AND id<>?"
                               " AND ts>=? AND ts<=?", (tid, mint, sid, ts - 86400, ts + 1), 0)'''
yeni = '''    def _ilk_mi(self, tid: int, mint: str, ts: float, sid: int) -> bool:
        """Yeni bir işlemin ilk alımı mı: trader'ın bu tokendan son TAM çıkışından (zincir satışı, oran ≥ 0.98) ya da
        24 saat öncesinden (hangisi yeniyse) beri önceki alımı yok. Toz alımlar (spot.min_trader_usd altı) sayılmaz:
        küçük deneme alımından sonraki asıl alım ilk sayılır."""
        cikis = self.db.val("SELECT MAX(ts) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='sell' AND oran>=0.98"
                            " AND ts<=?", (tid, mint, ts), 0) or 0
        toz = float(self.ayar.get("spot.min_trader_usd") or 0)
        return not self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='buy' AND id<>?"
                               " AND ts>=? AND ts>? AND ts<=? AND COALESCE(usd, 1e18)>=?",
                               (tid, mint, sid, ts - 86400, cikis, ts + 1, toz), 0)'''
assert s.count(eski) == 1
p.write_text(s.replace(eski, yeni), encoding="utf-8")
print("ilk alım yaması tamam")
