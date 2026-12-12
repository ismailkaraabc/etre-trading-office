"""5 Kas: kaldıraç ana masa trend modu (etre2/kaldirac/trend.py); panel/Telegram etiketleri."""
from pathlib import Path
K = Path(__file__).resolve().parents[1]
def deg(y, a, b, n=1):
    t = (K / y).read_text(encoding="utf-8")
    assert t.count(a) == n, a
    (K / y).write_text(t.replace(a, b), encoding="utf-8")
deg("etre2/ayar.py", '''        "trader_kopya": True,''', '''        # 5 Kas: trend modu (kaldirac/trend.py): trend_coinler'de 7/14/30 gün yön çoğunluğu, brüt maruziyet = kasa, kaldıraç yalnız teminat için
        "trend_ana": False, "trend_coinler": ["BTC", "ETH", "SOL", "HYPE"], "trend_gunler": [7, 14, 30], "trend_kaldirac": 2.0,
        "trader_kopya": True,''')
deg("etre2/ayar.py", '''    "spot.taze_saat":''', '''    "kaldirac.trend_ana": "Trend modu: {trend_coinler} için fiyat {trend_gunler} gün öncesine göre çoğunluk yönünde pozisyon; yön değişince çevrilir, stop yok, toplam büyüklük kasa kadar.",
    "spot.taze_saat":''')
deg("etre2/kurallar.py", '''NEDEN_TR = {"uzlasi_sure": "uzlaşı süresi doldu", ''', '''NEDEN_TR = {"uzlasi_sure": "uzlaşı süresi doldu", "trend_don": "trend yönü değişti",''')
deg("etre2/kurallar.py", '''def kaldirac_stop_kirp(K''', '''def kaldirac_trend(K: KaldiracKural) -> KaldiracKural:
    """5 Kas: trend pozisyonunda çıkış yalnız yön değişimi (kaldirac/trend.py) ve likidasyon."""
    sonsuz = float("inf")
    return replace(K, stop=sonsuz, ana_r=sonsuz, zirve_kur=sonsuz, sureli_stop=(), sureli_kar=(), maks_saat=sonsuz, ayna=False)


def kaldirac_stop_kirp(K''')
M = "etre2/kaldirac/masa.py"
deg(M, '''UZLASI = {"id": 0, "durum": "oda", "ad": "UZLAŞI", "kimlik": "uzlasi"}   # 2 Kas: uzlaşı girişlerinin sanal trader'ı
''', '''UZLASI = {"id": 0, "durum": "oda", "ad": "UZLAŞI", "kimlik": "uzlasi"}   # 2 Kas: uzlaşı girişlerinin sanal trader'ı
TREND = {"id": 0, "durum": "oda", "ad": "TREND", "kimlik": "trend"}      # 5 Kas: trend girişleri; durum_json trend=1 ile uzlaşıdan ayrılır
''')
deg(M, '''    def _bant(self, e: dict, px: float)''', '''    async def trend_ac(self, coin: str, yon: str, n: int):
        """5 Kas: trend pozisyonu; teminat = kasa / (coin sayısı × kaldıraç), yani brüt maruziyet toplamda kasa kadar."""
        mid = await self.m.hl.mid(coin)
        if mid:
            await self._giris({"eylem": "open", "coin": coin, "yon": yon, "ts": time.time(), "giris": mid, "px": mid, "trend": n,
                               "kaldirac": float(self.m.ayar.get("kaldirac.trend_kaldirac") or 2)}, TREND, None)

    def _bant(self, e: dict, px: float)''')
deg(M, '''        if self._patlama(t):
            return self._atla(t, e, "patlama_freni")
        mid = await self.m.hl.mid(e["coin"])''', '''        if not e.get("trend") and self._patlama(t):
            return self._atla(t, e, "patlama_freni")
        mid = await self.m.hl.mid(e["coin"])''')
deg(M, '''                                        trader_id=t["id"] if t["id"] != 0 else None, marj_tavani=t["id"] != 0)
''', '''                                        trader_id=t["id"] if t["id"] != 0 else None, marj_tavani=t["id"] != 0,
                                        oran=1.0 / (e["trend"] * float(e["kaldirac"])) if e.get("trend") else None)
''')
deg(M, '''                                                             **({"uzlasi_n": e["uzlasi_n"]} if e.get("uzlasi_n") else {})}))
''', '''                                                             **({"uzlasi_n": e["uzlasi_n"]} if e.get("uzlasi_n") else {}),
                                                             **({"trend": 1} if e.get("trend") else {})}))
''')
deg(M, '''            if p["trader_id"] == 0 and (now - p["acilis_ts"]) / 3600 >= float(self.m.ayar.get("kaldirac.uzlasi_saat") or 12):
''', '''            trend = bool(json.loads(p["durum_json"] or "{}").get("trend"))
            if p["trader_id"] == 0 and not trend and (now - p["acilis_ts"]) / 3600 >= float(self.m.ayar.get("kaldirac.uzlasi_saat") or 12):
''')
deg(M, '''            Kp = KR.kaldirac_stop_kirp(K, p["kaldirac"], json.loads(p["durum_json"] or "{}").get("maks_lev"))
''', '''            Kp = KR.kaldirac_trend(K) if trend else KR.kaldirac_stop_kirp(K, p["kaldirac"], json.loads(p["durum_json"] or "{}").get("maks_lev"))
''')
deg("etre2/durum.py", '''            n = json.loads(p.get("durum_json") or "{}").get("uzlasi_n")
        except (TypeError, ValueError):
            n = None
''', '''            dj = json.loads(p.get("durum_json") or "{}")
            n = dj.get("uzlasi_n")
        except (TypeError, ValueError):
            n, dj = None, {}
        if dj.get("trend"):
            return "TREND"
''')
Mo = "etre2/motor.py"
deg(Mo, '''from .kaldirac.uzlasi import Uzlasi
''', '''from .kaldirac.trend import Trend
from .kaldirac.uzlasi import Uzlasi
''')
deg(Mo, '''        self.kal_uzlasi = Uzlasi(self)''', '''        self.kal_trend = Trend(self)            # 5 Kas: ana masa trend modu (kaldirac.trend_ana)
        self.kal_uzlasi = Uzlasi(self)''')
deg(Mo, '''        g(dongu("kal_uzlasi", self.kal_uzlasi.izle, 60, ilk=11), "kal_uzlasi")
''', '''        g(dongu("kal_uzlasi", self.kal_uzlasi.izle, 60, ilk=11), "kal_uzlasi")
        g(dongu("kal_trend", self.kal_trend.tur, 300, ilk=30), "kal_trend")
''')
