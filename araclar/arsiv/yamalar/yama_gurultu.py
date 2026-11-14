"""22 Eki: aday izleyici 176 cüzdana çıkınca 15 sn'de ~100 bin bildirim geldi (birkaç aşırı aktif cüzdan: bot/yoğun
hesap). Gürültü koruması: dakikada GURULTU_DK'dan fazla bildirim üreten cüzdan 6 saat aboneliklerden çıkarılır."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "etre2" / "zincir" / "izleyici.py"
s = p.read_text(encoding="utf-8")


def d(eski, yeni):
    global s
    assert s.count(eski) == 1, eski[:60]
    s = s.replace(eski, yeni, 1)


d('''    DENETIM_YENIDEN_SN = 600.0
''', '''    DENETIM_YENIDEN_SN = 600.0
    GURULTU_DK = 300              # dakikada bundan çok bildirim üreten cüzdan (bot/aşırı aktif) 6 saat dışarıda
''')
d('''        self._son_yeniden_denetim = 0.0
''', '''        self._son_yeniden_denetim = 0.0
        self._adres_say: dict[str, int] = {}
        self._say_ts = time.time()
        self.gurultu: dict[str, float] = {}         # cüzdan -> dışarı alındığı an
''')
d('''    def ayarla(self, cuzdanlar: dict[str, str]):
''', '''    def ayarla(self, cuzdanlar: dict[str, str]):
        now = time.time()
        self.gurultu = {a: t for a, t in self.gurultu.items() if now - t < 6 * 3600}
        cuzdanlar = {a: v for a, v in cuzdanlar.items() if a not in self.gurultu}
''')
d('''                                self.bildirim += 1
''', '''                                self.bildirim += 1
                                if a:
                                    self._adres_say[a] = self._adres_say.get(a, 0) + 1
                                    if time.time() - self._say_ts >= 60:
                                        self._gurultu_denetle()
''')
d('''    def durum(self) -> dict:''', '''    def _gurultu_denetle(self):
        dk = max(1.0, (time.time() - self._say_ts) / 60)
        for a, n in self._adres_say.items():
            if n / dk > self.GURULTU_DK and a in self.cuzdanlar:
                self.gurultu[a] = time.time()
                self.cuzdanlar.pop(a, None)
                self._yeniden.set()
                log.warning("%s izleyici: %s… dakikada %.0f bildirim (bot/aşırı aktif) -> 6 saat izleme dışı",
                            self.ad, a[:6], n / dk)
        self._adres_say, self._say_ts = {}, time.time()

    def durum(self) -> dict:''')
d('''                "son_denetim": self.son_denetim}''', '''                "son_denetim": self.son_denetim, "gurultu": len(self.gurultu)}''')
p.write_text(s, encoding="utf-8")
print("gürültü koruması tamam")
