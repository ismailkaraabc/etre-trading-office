"""22 Eki: havuz genişletme.
1) Zincir izleme seçimi genişler: aday izleyici (Chainstack WS) 250 cüzdana kadar. Ölçüm (22 Eki 01:30): yavaş
   abonelikle (≈2/sn) 250/250 başarılı; hızlı paket (20'li) RPS sınırına takılıyordu. Öncelik: kohort > aday >
   FOMO akışında görünmeyen (Kolscan/GT; başka ölçüm yolu yok) > FOMO trader'ları (zincir satış oranı + hız).
2) Aday izleyicinin denetimi getSignaturesForAddress'i Chainstack'e yolluyordu (ücretsiz plan 403) -> sessizce boştu.
   Artık imza sorgusu Helius'a (ana), işlem çözümü Chainstack'e gider; denetim 3 saatte bir, en çok 60 cüzdan.
3) Kolscan kaynağı (kesif.kolscan, 12 saatte bir): kolscan.io/leaderboard sayfasındaki KOL dizini + 1/7/30 gün
   liderlik; yeni cüzdanlar zincir izlemeli 'izleniyor' olarak eklenir (turda en çok kolscan.tur_ekle). Ad çakışması
   (FOMO handle'ı ile aynı ad başka kişi olabilir) önlemek için ad 'isim·ks'.
4) FOMO akışı gerçek zamanlı anahtarı seçer: ücretsiz anahtar 7 gün gerçek zamanlı, sonra 15 sn gecikmeli. Gecikmeli
   bağlanırsa sıradaki anahtar denenir (6 saatte bir yeniden sınanır).
5) Alarmda txHash varsa (Solana) cüzdan doğrudan imzacıdan bağlanır (tek kanıt yeterli: işlem trader'ın kendi takası)."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


# ---------------------------------------------------------------- ayarlar
yama("ayar.py", [
    ('"zincir_aday_max": 100, "zincir_lab_max": 50,', '"zincir_aday_max": 100, "zincir_lab_max": 150,'),
    ('''    "eslesme": {   # zincirden cüzdan eşleştirme (etre2/zincir/eslesme.py)''',
     '''    "kolscan": {   # kolscan.io KOL dizini + liderlik (etre2/kesif.py kolscan)
        "acik": True, "saat": 12, "tur_ekle": 60,
    },
    "eslesme": {   # zincirden cüzdan eşleştirme (etre2/zincir/eslesme.py)'''),
])

# ---------------------------------------------------------------- motor: seçim + aday izleyici yolu
yama("motor.py", [
    ('''                                      Bolusum(self.rpc2, None, self.genel), self.fiyat.sol_usd, self._zincir,
                                      denetim_sn=3600, abone_paket=5, abone_ara=0.6)''',
     '''                                      _AdayRpc(self.helius, self.rpc2), self.fiyat.sol_usd, self._zincir,
                                      denetim_sn=10800, abone_paket=1, abone_ara=0.45, denetim_maks=60)'''),
    ('''            elif t["durum"] == "izleniyor" and not (t.get("kimlik") or "").startswith("fomo:") and t.get("ad") is None:
                lab[t["cuzdan"]] = t["cuzdan"][:6]          # FOMO dışı (akışta görünmeyen) lab cüzdanları''',
     '''            elif t["durum"] == "izleniyor":
                lab[t["cuzdan"]] = t.get("ad") or t["cuzdan"][:6]'''),
    ('''        lab_lst = sorted(lab.items(), key=lambda x: x[0] not in kohort)[: int(A.get("lab_spot.zincir_lab_max"))]''',
     '''        # lab: kohort > FOMO akışında görünmeyen (başka ölçüm yolu yok: Kolscan/GT) > FOMO trader'ı (puana göre)
        akista = {t["cuzdan"]: t for t in self.kayit.liste("spot", ("izleniyor",)) if t.get("cuzdan")}
        lab_lst = sorted(lab.items(), key=lambda x: (x[0] not in kohort,
                                                     str((akista.get(x[0]) or {}).get("kaynak") or "").startswith("fomo"),
                                                     -float((akista.get(x[0]) or {}).get("puan") or 0)))
        lab_lst = lab_lst[: int(A.get("lab_spot.zincir_lab_max"))]'''),
    ('''    async def kal_mutabakat(self):''',
     '''    async def kolscan_tur(self):
        if self.ayar.get("kolscan.acik"):
            await self.kesif.kolscan()

    async def kal_mutabakat(self):'''),
    ('''        g(dongu("kal_mutabakat", self.kal_mutabakat, 300, ilk=420), "kal_mutabakat")''',
     '''        g(dongu("kal_mutabakat", self.kal_mutabakat, 300, ilk=420), "kal_mutabakat")
        g(dongu("kolscan", self.kolscan_tur, lambda: A.get("kolscan.saat") * 3600, ilk=200), "kolscan")'''),
    ('''class Motor''', '''class _AdayRpc:
    """Aday izleyici: imza sorgusu Helius'a (Chainstack ücretsiz plan getSignaturesForAddress'i reddeder),
    işlem çözümü Chainstack'e."""

    def __init__(self, helius, rpc2):
        self.helius, self.rpc2 = helius, rpc2

    async def call(self, method: str, params: list | None = None, tries: int = 3):
        r = self.helius if method == "getSignaturesForAddress" or not self.rpc2.url_fn() else self.rpc2
        return await r.call(method, params, tries)

    async def tx(self, imza: str, tries: int = 5):
        return await (self.rpc2 if self.rpc2.url_fn() else self.helius).tx(imza, tries)


class Motor'''),
])

# ---------------------------------------------------------------- izleyici: denetimde en çok N cüzdan (öncelikliler önce)
yama("zincir/izleyici.py", [
    ('''    def __init__(self, ad: str, ws_fn, rpc, sol_usd_fn, emit, denetim_sn: float = 900, oncelik_fn=None,
                 abone_paket: int = 20, abone_ara: float = 0.3):''',
     '''    def __init__(self, ad: str, ws_fn, rpc, sol_usd_fn, emit, denetim_sn: float = 900, oncelik_fn=None,
                 abone_paket: int = 20, abone_ara: float = 0.3, denetim_maks: int = 0):'''),
    ('''        self.denetim_sn = denetim_sn
''', '''        self.denetim_sn = denetim_sn
        self.denetim_maks = denetim_maks             # 0 = hepsi; >0: periyodik denetimde en çok bu kadar cüzdan
'''),
    ('''            liste = adresler if adresler is not None else sorted(self.cuzdanlar, key=lambda w: w not in onc)''',
     '''            liste = adresler if adresler is not None else sorted(self.cuzdanlar, key=lambda w: w not in onc)
            if adresler is None and self.denetim_maks:
                liste = liste[: self.denetim_maks]'''),
])

# ---------------------------------------------------------------- Kolscan kaynağı
yama("kesif.py", [
    ('''    async def cuzdan_coz(self, n: int = 2):''',
     '''    async def kolscan(self):
        """kolscan.io/leaderboard: KOL dizini + 1/7/30 gün liderlik (sayfaya gömülü JSON). Yeni cüzdanlar zincir
        izlemeli 'izleniyor' olarak eklenir; ölçümü lab yapar (KOL'lar kalabalık kopyalanır: kanıtsız odaya giremez)."""
        K, A = self.m.kayit, self.m.ayar
        try:
            r = await self.c.get("https://kolscan.io/leaderboard", headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0;"
                                 " Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}, timeout=30)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            log.warning("Kolscan: %s", e)
            return
        satirlar = kolscan_ayristir(r.text)
        if not satirlar:
            log.warning("Kolscan: sayfada cüzdan bulunamadı (biçim değişmiş olabilir)")
            return
        # öncelik: liderlikte kârlı olanlar (kâr toplamı), sonra dizin
        kar: dict[str, float] = {}
        for s in satirlar:
            if s.get("timeframe") and float(s.get("profit") or 0) > 0:
                kar[s["wallet_address"]] = kar.get(s["wallet_address"], 0) + float(s["profit"])
        ad = {s["wallet_address"]: s.get("name") for s in satirlar}
        sira = sorted(ad, key=lambda w: -kar.get(w, 0))
        n = len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        bos = max(0, int(A.get("lab_spot.izle_max")) + 20 - n)
        eklenen = 0
        for w in sira:
            if eklenen >= min(bos, int(A.get("kolscan.tur_ekle"))):
                break
            if K.cuzdanla(w):
                continue
            isim = (ad.get(w) or w[:6]).strip()[:40]
            K.ekle("spot", w, f"{isim}·ks", w, "kolscan", takip="zincir")
            eklenen += 1
        self.say["kolscan_ekle"] = self.say.get("kolscan_ekle", 0) + eklenen
        log.info("Kolscan: %d cüzdan (%d liderlikte kârlı), %d yeni izleme", len(ad), len(kar), eklenen)

    async def cuzdan_coz(self, n: int = 2):'''),
    ('''class Kesif:''', '''def kolscan_ayristir(html: str) -> list[dict]:
    """Kolscan sayfasına gömülü (Next.js) {"wallet_address": ...} nesneleri."""
    t = html.replace('\\\\"', '"')
    dec, out, i = json.JSONDecoder(), [], 0
    while (i := t.find('{"wallet_address"', i)) >= 0:
        try:
            o, i = dec.raw_decode(t, i)
        except ValueError:
            i += 17
            continue
        w = str(o.get("wallet_address") or "")
        if 32 <= len(w) <= 44:
            out.append(o)
    return out


class Kesif:'''),
])

# ---------------------------------------------------------------- FOMO akışı: gerçek zamanlı anahtar
yama("fomo.py", [
    ('''        self.kopma = 0

    async def calis(self):
        import websockets
        bekle = 1
        while True:
            k = self.ayar.get("anahtar.fomo_api_key")
            if not k:
                await asyncio.sleep(30)
                continue''', '''        self.kopma = 0
        self._gecikmeli: dict[str, float] = {}       # anahtar -> gecikmeli görüldüğü an (6 saat sonra yeniden sınanır)

    def _anahtar(self) -> str:
        ana = self.ayar.get("anahtar.fomo_api_key") or ""
        ek = [x.strip() for x in str(self.ayar.get("anahtar.fomo_api_ek") or "").split(",") if x.strip()]
        ks = list(dict.fromkeys(k for k in [ana, *ek] if k))
        now = time.time()
        uygun = [k for k in ks if now - self._gecikmeli.get(k, 0) > 6 * 3600]
        return (uygun or ks or [""])[0]

    async def calis(self):
        import websockets
        bekle = 1
        while True:
            k = self._anahtar()
            if not k:
                await asyncio.sleep(30)
                continue'''),
    ('''                            self.gecikme = a.get("delaySeconds")
                            log.info("FOMO akışı bağlandı (gecikme %s sn)", self.gecikme or 0)
                            continue''', '''                            self.gecikme = a.get("delaySeconds")
                            log.info("FOMO akışı bağlandı (gecikme %s sn)", self.gecikme or 0)
                            if (self.gecikme or 0) > 0:
                                self._gecikmeli[k] = time.time()
                                if self._anahtar() != k:
                                    break                  # gecikmeli anahtar: gerçek zamanlı olanı dene
                            continue'''),
])

# ---------------------------------------------------------------- txHash ile doğrudan cüzdan
yama("zincir/eslesme.py", [
    ('''        if t["durum"] == "izleniyor" and (t.get("puan") or 0) < float(self.ayar("min_puan", 50)):
            return''', '''        if a.get("txHash") and str(a.get("chain")).lower() == "solana":
            asyncio.get_running_loop().create_task(self._imzadan(t["id"], a["txHash"], a["tokenAddress"]))
            return
        if t["durum"] == "izleniyor" and (t.get("puan") or 0) < float(self.ayar("min_puan", 50)):
            return'''),
    ('''    async def pencere(self, mint: str, yon: str, ts: float)''', '''    async def _imzadan(self, tid: int, imza: str, mint: str):
        """Alarm txHash taşıyorsa: işlemin imzacısı o mint'i takas ettiyse cüzdan odur (tek kanıt yeterli)."""
        from .ayristir import trader_takas
        try:
            tx = await self.m.rpc.tx(imza)
            keys = ((tx or {}).get("transaction") or {}).get("message", {}).get("accountKeys") or []
            imzaci = keys[0] if keys and isinstance(keys[0], str) else (keys[0] or {}).get("pubkey") if keys else None
            if not imzaci:
                return
            p = trader_takas(tx, imzaci)
            if not p or p.get("mint") != mint:
                return
            t = self.m.kayit.get(tid)
            if not t or t.get("cuzdan") or self.m.kayit.cuzdanla(imzaci):
                return
            prm = json.loads(t.get("param") or "{}")
            prm["cuzdan_kaynak"] = {"yontem": "fomo-txhash", "ts": time.time(), "imza": imza}
            self.m.kayit.param_yaz(tid, t.get("puan"), prm)
            self.m.kesif._cuzdan_bagla(t, imzaci)
            self.say["bulunan"] += 1
            log.info("cüzdan txHash'ten: %s -> %s…", t.get("ad"), imzaci[:6])
        except Exception as e:  # noqa: BLE001
            log.info("txHash eşleştirme %s: %s", imza[:8], e)

    async def pencere(self, mint: str, yon: str, ts: float)'''),
])
print("havuz yaması tamam")
