"""25 Eki: pump akışı — geride kalan bağlantı yenilenir; pump.fun de yedekli (2 bağlantı).
Gözlem: herkese açık RPC'de bağlantının hızı düğüme/ana göre değişiyor; yavaş düğüm biriktiriyor (pump.fun bacağı 48 sn geride,
sunucu kesmiyor çünkü tamponu dolmuyor). Kesilmeyen yavaş bacak kendiliğinden toparlamaz -> ham gecikme medyanı eşiği
(pump_akis.yenile_sn, 15) aşan ve 20 sn'den yaşlı bağlantı kapatılıp yeniden açılır (yeni düğüm); eş bacak o sırada akışı taşır."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
P = KOK / "etre2/zincir/pumpakis.py"
m = P.read_text(encoding="utf-8")


def degistir(eski: str, yeni: str):
    global m
    if m.count(eski) != 1:
        sys.exit(f"beklenen metin 1 kez bulunmalıydı, {m.count(eski)}:\n{eski[:160]}")
    m = m.replace(eski, yeni)


degistir('    BAGLANTI = {"pump": 1, "amm": 2}   # abonelik başına bağlantı; amm yedekli (ayar pump_akis.amm_baglanti)\n',
         '    BAGLANTI = {"pump": 2, "amm": 2}   # abonelik başına bağlantı (ayar pump_akis.pump_baglanti / amm_baglanti)\n'
         '    YENILE_SN = 15.0             # bacağın ham gecikme medyanı (son 30 olay) bunu aşarsa bağlantı yenilenir\n')
degistir('            n_amm = int(self.ayar("amm_baglanti", self.BAGLANTI["amm"]) or 1)\n'
         '            alicilar = [self._alici(websockets, PUMP, "pump")]\n'
         '            alicilar += [self._alici(websockets, AMM, f"amm{i + 1}") for i in range(n_amm)]\n',
         '            n_pump = int(self.ayar("pump_baglanti", self.BAGLANTI["pump"]) or 1)\n'
         '            n_amm = int(self.ayar("amm_baglanti", self.BAGLANTI["amm"]) or 1)\n'
         '            alicilar = [self._alici(websockets, PUMP, f"pump{i + 1}") for i in range(n_pump)]\n'
         '            alicilar += [self._alici(websockets, AMM, f"amm{i + 1}") for i in range(n_amm)]\n')
degistir('                    self._bagli[ad] = True\n'
         '                    self.bagli = True\n'
         '                    async for m in ws:\n'
         '                        self.son_mesaj = time.time()\n'
         '                        self._al(m, ad)\n',
         '                    self._bagli[ad] = True\n'
         '                    self.bagli = True\n'
         '                    self._ham_akis[ad] = deque(maxlen=30)       # yeni bağlantının ölçümü sıfırdan\n'
         '                    son_kontrol = time.time()\n'
         '                    async for m in ws:\n'
         '                        self.son_mesaj = time.time()\n'
         '                        self._al(m, ad)\n'
         '                        if self.son_mesaj - son_kontrol >= 5:\n'
         '                            son_kontrol = self.son_mesaj\n'
         '                            if self.son_mesaj - acilis >= 20 and self._geride(ad):\n'
         '                                self.say[f"yenileme_{ad}"] = self.say.get(f"yenileme_{ad}", 0) + 1\n'
         '                                log.info("pump akış (%s) geride (ham gecikme medyan %.0f sn): bağlantı yenileniyor",\n'
         '                                         ad, sorted(self._ham_akis[ad])[len(self._ham_akis[ad]) // 2])\n'
         '                                break\n')
degistir('    def _al(self, m, ad: str = "?"):\n',
         '    def _geride(self, ad: str) -> bool:\n'
         '        d = self._ham_akis.get(ad)\n'
         '        if not d or len(d) < 20:\n'
         '            return False\n'
         '        return sorted(d)[len(d) // 2] > float(self.ayar("yenile_sn", self.YENILE_SN))\n'
         '\n'
         '    def _al(self, m, ad: str = "?"):\n')
degistir('                    self._ham_akis.setdefault(ad, deque(maxlen=300)).append(t_al - float(o["ts"]))\n',
         '                    self._ham_akis.setdefault(ad, deque(maxlen=30)).append(t_al - float(o["ts"]))\n')
P.write_text(m, encoding="utf-8")

A = KOK / "etre2/ayar.py"
a = A.read_text(encoding="utf-8")
eski = ' "amm_baglanti": 2,   # PumpSwap yedekli bağlantı (25 Eki)\n'
if a.count(eski) != 1:
    sys.exit("ayar bulunamadı")
a = a.replace(eski, ' "pump_baglanti": 2, "amm_baglanti": 2, "yenile_sn": 15,   # yedekli bağlantı + geride kalanı yenile (25 Eki)\n')
A.write_text(a, encoding="utf-8")
print("yenileme yaması tamam")
