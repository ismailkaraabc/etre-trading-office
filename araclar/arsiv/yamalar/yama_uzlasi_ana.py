"""2 Kas (kullanıcı: "uzlaşı lab'ında umut varsa direkt kullanalım"): kaldıraç ana masasına UZLAŞI girişi.
Ara bakış n6_h12: n11 ort +%1,67 (kaldıraçsız) GA90 [+0,86, +2,64], 3/3 gün. Ana masa: ≥6 trader / 6 sa aynı coin+yön ->
kaldirac.uzlasi_kaldirac (2x) ile, teminat × uzlasi_kat; uzlasi_saat (12) sonra kapanır; stop kuralları geçerli.
trader_id 0 = sanal "UZLAŞI" (kadro/oda testi okumaz). Bireysel trader kopyası değişmedi. Lab ölçümü (defter uzlasi) sürer."""
from pathlib import Path


def yama(yol, eski, yeni):
    p = Path(yol)
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == 1, (yol, eski[:70], s.count(eski))
    p.write_text(s.replace(eski, yeni), encoding="utf-8")


M = "etre2/kaldirac/masa.py"
yama(M, '''class KaldiracMasa:
    def __init__(self, m):''', '''UZLASI = {"id": 0, "durum": "oda", "ad": "UZLAŞI", "kimlik": "uzlasi"}   # 2 Kas: uzlaşı girişlerinin sanal trader'ı


class KaldiracMasa:
    def __init__(self, m):''')
yama(M, '''    def _bant(self, e: dict, px: float) -> tuple[bool, float]:''', '''    async def uzlasi_ac(self, coin: str, yon: str, n: int):
        """2 Kas: uzlaşı tetiği (≥6 izlenen trader / 6 sa aynı coin ve yön) -> ana masada o yönde giriş."""
        k = self.m.ayar["kaldirac"]
        if not k.get("uzlasi_ana"):
            return
        mid = await self.m.hl.mid(coin)
        if not mid:
            return
        acik_n = self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND trader_id=0"
                               " AND durum IN ('acik','aciliyor','belirsiz') AND gercek=?", (1 if self.gercek else 0,), 0) or 0
        e = {"eylem": "open", "coin": coin, "yon": yon, "ts": time.time(), "giris": mid, "px": mid,
             "kaldirac": float(k.get("uzlasi_kaldirac") or 2), "uzlasi_n": n}
        if acik_n >= int(k.get("uzlasi_maks_poz") or 0):
            return self._atla(UZLASI, e, "uzlasi_siniri", f"({acik_n} açık)")
        if any(p["trader_id"] == 0 and p["varlik"] == coin for p in self.acik()):
            return self._atla(UZLASI, e, "acik_var")
        await self._giris(e, UZLASI, None)

    def _bant(self, e: dict, px: float) -> tuple[bool, float]:''')
yama(M, '''        tn = int(k.get("trader_maks_poz") or 0)
        if tn > 0:''', '''        tn = int(k.get("trader_maks_poz") or 0)
        if tn > 0 and t["id"] != 0:                   # uzlaşı (sanal trader 0) kendi sınırıyla: uzlasi_maks_poz''')
yama(M, '''        carpan = A.get("boyut.deneme_kat") if t["durum"] == "deneme" else 1.0
        marj, engel = self.m.kasa.tutar("kaldirac", carpan, deneme=t["durum"] == "deneme", trader_id=t["id"])''',
     '''        carpan = A.get("boyut.deneme_kat") if t["durum"] == "deneme" else (float(k.get("uzlasi_kat") or 1) if t["id"] == 0 else 1.0)
        marj, engel = self.m.kasa.tutar("kaldirac", carpan, deneme=t["durum"] == "deneme",
                                        trader_id=t["id"] if t["id"] != 0 else None)''')
yama(M, '''            r_acik, D, dj = self._r(p, mid)''', '''            if p["trader_id"] == 0 and (now - p["acilis_ts"]) / 3600 >= float(self.m.ayar.get("kaldirac.uzlasi_saat") or 12):
                await self._kapat(p, 1.0, "uzlasi_sure")      # 2 Kas: uzlaşı pozisyonu sabit süre sonra kapanır (lab n6_h12)
                continue
            r_acik, D, dj = self._r(p, mid)''')
yama(M, '''            "ucret": ucret, "sol_karsilik": marj / su if su else None, "trader_kaldirac": e.get("kaldirac")})''',
     '''            "ucret": ucret, "sol_karsilik": marj / su if su else None, "trader_kaldirac": e.get("kaldirac"),
            "uzlasi_n": e.get("uzlasi_n")})''')
U = "etre2/kaldirac/uzlasi.py"
yama(U, '''        self.say["tetik"] += 1
        log.info("uzlaşı %s: %s %s (%d trader)", v, coin, yon, n)''', '''        self.say["tetik"] += 1
        log.info("uzlaşı %s: %s %s (%d trader)", v, coin, yon, n)
        if v == "n6":                                      # 2 Kas: birincil kol ana masaya da girer (kaldirac.uzlasi_ana)
            try:
                await self.m.kal_masa.uzlasi_ac(coin, yon, n)
            except Exception:  # noqa: BLE001
                log.exception("uzlaşı ana masa girişi")''')
A = "etre2/ayar.py"
yama(A, '''        "maks_marj_oran": 0.0, "trader_maks_poz": 0,''', '''        # 2 Kas: uzlaşı girişi (≥6 trader / 6 sa aynı coin+yön) ana masada: kaldıraç, teminat çarpanı, tutma süresi, eşzamanlı sınır
        "uzlasi_ana": False, "uzlasi_kaldirac": 2.0, "uzlasi_kat": 2.0, "uzlasi_saat": 12.0, "uzlasi_maks_poz": 6,
        "maks_marj_oran": 0.0, "trader_maks_poz": 0,''')
K = "etre2/kurallar.py"
s = Path(K).read_text(encoding="utf-8")
i = s.index("NEDEN_TR = {") + len("NEDEN_TR = {")
s = s[:i] + '"uzlasi_sure": "uzlaşı süresi doldu (12 sa)", ' + s[i:]
Path(K).write_text(s, encoding="utf-8")
print("ok")
