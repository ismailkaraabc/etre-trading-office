"""Söz havuzları: boyutlar, tekrarsız seçim, saatlik rastgele dakika mantığı."""
import time

from _ortak import check, bitir
from etre import sozler

check("patron 100 söz", len(sozler.PATRON) >= 100 and len(set(sozler.PATRON)) == len(sozler.PATRON))
check("teyze 100 söz", len(sozler.TEYZE) >= 100 and len(set(sozler.TEYZE)) == len(sozler.TEYZE))
check("denetçi 100 söz", len(sozler.DENETCI) >= 100 and len(set(sozler.DENETCI)) == len(sozler.DENETCI))
check("trader giriş/çıkış 20+20", len(sozler.TRADER_GIRIS) == 20 and len(sozler.TRADER_CIKIS) == 20)
check("finans ruh hali sözleri", all(len(v) >= 4 for v in sozler.FINANS.values()) and set(sozler.FINANS) == {"g", "y", "r"})
check("hiç söz boş değil", all(s.strip() for s in sozler.PATRON + sozler.TEYZE + sozler.DENETCI + sozler.TRADER_GIRIS + sozler.TRADER_CIKIS))
sec = sozler.Secici(sozler.PATRON, 40, tohum=1)
gorulen = [sec.sec() for _ in range(40)]
check("40 ardışık seçimde tekrar yok", len(set(gorulen)) == 40)
s5 = sozler.Secici(["a", "b", "c"], 10)
out = [s5.sec() for _ in range(9)]
check("küçük havuz: hafıza havuzdan küçük tutulur, hata yok", len(out) == 9 and set(out) == {"a", "b", "c"})
h0 = (int(time.time() // 3600)) * 3600
dk = sozler.saatlik_dakika(h0 + 10, "patron")
check("saatlik dakika 2-57 arası ve deterministik", 2 <= dk <= 57 and dk == sozler.saatlik_dakika(h0 + 3000, "patron"))
check("dakika gelmeden söz yok", not sozler.sira_geldi_mi(h0 + dk * 60 - 30, "patron", 0))
check("dakika geçince söz var", sozler.sira_geldi_mi(h0 + dk * 60 + 5, "patron", 0))
check("aynı saatte ikinci söz yok", not sozler.sira_geldi_mi(h0 + dk * 60 + 600, "patron", h0 + dk * 60 + 5))
check("sonraki saatte yeniden", sozler.sira_geldi_mi(h0 + 3600 + sozler.saatlik_dakika(h0 + 3600, "patron") * 60 + 1, "patron", h0 + dk * 60 + 5))
bitir()
