"""6 Kas: kaldıraç seçimli kopya modu (etre2/kaldirac/secim.py); imzadan doğrulanan cüzdan çözülmez, çözülen cüzdan profilden geri bağlanmaz."""
from pathlib import Path
K = Path(__file__).resolve().parents[1]
def deg(y, a, b):
    t = (K / y).read_text(encoding="utf-8")
    assert t.count(a) == 1, a
    (K / y).write_text(t.replace(a, b), encoding="utf-8")
deg("etre2/ayar.py", '''        "trader_kopya": True,''', '''        # 6 Kas: seçimli kopya (kaldirac/secim.py): son secim_gun gün iyi trader'ın altcoin açılışı; yalnız trader kapatınca çıkılır
        "secim_ana": False, "secim_gun": 14, "secim_min_islem": 5, "secim_min_hold_sa": 0.25, "secim_min_ort": 0.005,
        "secim_haric": ["BTC", "ETH", "SOL", "HYPE", "BNB", "XRP"], "secim_coin_n": 60, "secim_maks_poz": 10, "secim_net": 4,
        "secim_kaldirac": 2.0, "secim_gecikme_sn": 600,
        "trader_kopya": True,''')
deg("etre2/ayar.py", '''    "kaldirac.trend_ana":''', '''    "kaldirac.secim_ana": "Seçimli kopya: son {secim_gun} günde kopyalanan işlemleri ortalama %0,5+ getiren trader'ların hacimli altcoin açılışları kopyalanır, trader kapatınca kapanır; en çok {secim_maks_poz} işlem, long-short farkı en çok {secim_net}, en çok {secim_kaldirac}x.",
    "kaldirac.trend_ana":''')
deg("etre2/kurallar.py", '''def kaldirac_trend(K: KaldiracKural) -> KaldiracKural:
    """5 Kas: trend pozisyonunda çıkış yalnız yön değişimi (kaldirac/trend.py) ve likidasyon."""
    sonsuz = float("inf")
    return replace(K, stop=sonsuz, ana_r=sonsuz, zirve_kur=sonsuz, sureli_stop=(), sureli_kar=(), maks_saat=sonsuz, ayna=False)
''', '''def kaldirac_trend(K: KaldiracKural, maks_saat: float = float("inf")) -> KaldiracKural:
    """5 Kas: trend pozisyonunda çıkış yalnız yön değişimi (kaldirac/trend.py) ve likidasyon.
    6 Kas: seçimli kopya aynı kural + maks_saat; kapanışı trader verir (masa.olay)."""
    sonsuz = float("inf")
    return replace(K, stop=sonsuz, ana_r=sonsuz, zirve_kur=sonsuz, sureli_stop=(), sureli_kar=(), maks_saat=maks_saat, ayna=False)
''')
M = "etre2/kaldirac/masa.py"
deg(M, '''        if e["eylem"] == "increase":
            for p in acik:
                await self._ekle(p, e)
''', '''        if e["eylem"] == "increase":
            for p in acik:
                if not json.loads(p["durum_json"] or "{}").get("secim"):      # 6 Kas: seçimli kopyada boy sabit
                    await self._ekle(p, e)
''')
deg(M, '''        if e["eylem"] == "open" and t["durum"] in KOPYALANIR and self.trader_kopya:
            if acik:
                return self._atla(t, e, "acik_var")
            await self._giris(e, t, sid)
''', '''        if e["eylem"] == "open" and self.m.ayar.get("kaldirac.secim_ana"):
            if self.m.kal_secim.uygun(t, e["coin"]):
                await self._secim_giris(e, t, sid)
            return
        if e["eylem"] == "open" and t["durum"] in KOPYALANIR and self.trader_kopya:
            if acik:
                return self._atla(t, e, "acik_var")
            await self._giris(e, t, sid)

    async def _secim_giris(self, e: dict, t: dict, sid: int):
        """6 Kas: coin başına tek işlem, en çok secim_maks_poz, long-short farkı en çok secim_net (kasa tek yöne yığılmasın:
        trend ve bireysel kopya piyasa dönünce birlikte zarar ediyordu). Büyüklük kasa / secim_maks_poz."""
        k = self.m.ayar["kaldirac"]
        hepsi = self.acik()
        if any(p["varlik"] == e["coin"] for p in hepsi):
            return self._atla(t, e, "acik_var")
        S = [p for p in hepsi if json.loads(p["durum_json"] or "{}").get("secim")]
        n = int(k["secim_maks_poz"])
        if len(S) >= n:
            return self._atla(t, e, "secim_siniri", f"({len(S)} açık)")
        net = sum(1 if p["yon"] == "long" else -1 for p in S)
        yeni = net + (1 if e["yon"] == "long" else -1)
        if abs(yeni) > int(k["secim_net"]) and abs(yeni) > abs(net):
            return self._atla(t, e, "net_siniri", f"(net {net:+d})")
        lev = min(float(e.get("kaldirac") or k["secim_kaldirac"]), float(k["secim_kaldirac"]))
        e.update(secim=1, kaldirac=lev, oran=1.0 / (n * lev))
        await self._giris(e, {**t, "durum": "oda"}, sid)
''')
deg(M, '''        if time.time() - e["ts"] > k["maks_gecikme_sn"]:
            return self._atla(t, e, "gec_sinyal")
''', '''        # 6 Kas: seçimli kopyada yoklama gecikmesi medyan 106 sn, fiyat farkı +%0,01; fiyat kaçtıysa bant eler
        if time.time() - e["ts"] > (k["secim_gecikme_sn"] if e.get("secim") else k["maks_gecikme_sn"]):
            return self._atla(t, e, "gec_sinyal")
''')
deg(M, '''trader_id=t["id"] if t["id"] != 0 else None, marj_tavani=t["id"] != 0,
                                        oran=1.0 / (e["trend"] * float(e["kaldirac"])) if e.get("trend") else None)
''', '''trader_id=t["id"] if t["id"] != 0 else None,
                                        marj_tavani=t["id"] != 0 and not e.get("secim"),
                                        oran=e.get("oran") or (1.0 / (e["trend"] * float(e["kaldirac"])) if e.get("trend") else None))
''')
deg(M, '''                                                             **({"trend": 1} if e.get("trend") else {})}))
''', '''                                                             **({"trend": 1} if e.get("trend") else {}),
                                                             **({"secim": 1} if e.get("secim") else {})}))
''')
deg(M, '''            Kp = KR.kaldirac_trend(K) if trend else KR.kaldirac_stop_kirp(''', '''            secim = bool(json.loads(p["durum_json"] or "{}").get("secim"))
            Kp = KR.kaldirac_trend(K) if trend else KR.kaldirac_trend(K, K.maks_saat) if secim else KR.kaldirac_stop_kirp(''')
Mo = "etre2/motor.py"
deg(Mo, '''from .kaldirac.trend import Trend
''', '''from .kaldirac.secim import Secim
from .kaldirac.trend import Trend
''')
deg(Mo, '''        self.kal_trend = Trend(self)''', '''        self.kal_secim = Secim(self)            # 6 Kas: seçimli kopya (kaldirac.secim_ana)
        self.kal_trend = Trend(self)''')
deg(Mo, '''        g(dongu("kal_trend", self.kal_trend.tur, 300, ilk=30), "kal_trend")
''', '''        g(dongu("kal_trend", self.kal_trend.tur, 300, ilk=30), "kal_trend")
        g(dongu("kal_secim", self.kal_secim.tur, 1800, ilk=310), "kal_secim")
''')
E = "etre2/zincir/eslesme.py"
deg(E, '''        d = prm.get("cuzdan_dogrula") or {}
        if int(d.get("gordu") or 0) >= 1:
            return True
''', '''        d = prm.get("cuzdan_dogrula") or {}
        # 6 Kas: alarm imzasının imzacısı zincir kanıtı; "son 100 işlem" denetimi yoğun cüzdanda tokenı kaçırıp yanlış çözüyordu
        if int(d.get("gordu") or 0) >= 1 or (prm.get("cuzdan_kaynak") or {}).get("yontem") == "fomo-txhash":
            return True
''')
deg(E, '''            self.m.kesif._cuzdan_bagla(t, imzaci)
            self.say["bulunan"] += 1
            log.info("cüzdan txHash'ten''', '''            self.m.kesif._cuzdan_bagla(t, imzaci, kanit=True)
            self.say["bulunan"] += 1
            log.info("cüzdan txHash'ten''')
deg("etre2/kesif.py", '''    def _cuzdan_bagla(self, t: dict, w: str):
        try:
''', '''    def _cuzdan_bagla(self, t: dict, w: str, kanit: bool = False):
        # 6 Kas: yanlış diye çözülmüş cüzdan FOMO profilinden 6 saatte bir geri geliyordu (CT003 3 kez); yalnız imza kanıtı geri bağlar
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        if not kanit and any(g.get("cuzdan") == w for g in prm.get("cuzdan_coz_gecmis") or []):
            return
        try:
''')
deg("tests/test_txhash.py", '''    def _cuzdan_bagla(self, t, w):
''', '''    def _cuzdan_bagla(self, t, w, kanit=False):
''')
