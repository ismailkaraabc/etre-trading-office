"""21 Eki denetim 2: lab gölgeleri de yetim kalıyordu (spot lab cüzdanlı 77 açık gölgenin 27'sinde trader çoktan
çıkmış; kaldıraç lab 180'in 14'ünde trader pozisyonu kapatmış). Nedenler: yeniden başlatmada kaçan satışlar (zincir
izleyici ilk taramada eski işlemleri 'görüldü' sayar; HL izleyici ilk okumayı taban alır, olay üretmez), akıştan
gelen oransız satış (gölge yarım satılır, kalan yarı yetim). Bu gölgeler stop/süreyle kapanıp oda testine giriyordu.
- spot: bakiye_mutabakat ana + lab (cüzdanı bilinen trader); lab pozisyonu 30 dk'da bir okunur; art arda 2 sıfır ->
  ayna tam satış. Okuma rpc2'den (Chainstack; Helius kredisi harcamaz), yoksa Helius.
- kaldıraç: motor.kal_mutabakat (5 dk): açık ana/lab pozisyonun trader'ında coin yok ya da yön ters (art arda 2
  okuma, ≥4 dk arayla) -> sentetik 'close' olayı (_kal_olay -> lab + masa). İzleyicinin taze durumu kullanılır,
  yoksa clearinghouseState okunur (HIP-3 coin'de dex ile).
- kaldıraç _ekle: trader tavanı (boyut.trader_maks_oran) eklemede de uygulanır.
- sağlık: eslesme sayaçları (/api/saglik)."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, ciftler):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in ciftler:
        assert s.count(eski) == 1, f"{yol}: {s.count(eski)} eşleşme: {eski[:70]}"
        s = s.replace(eski, yeni, 1)
    p.write_text(s, encoding="utf-8")


# ---------------------------------------------------------------- spot: ana + lab bakiye mutabakatı
p = KOK / "spot" / "masa.py"
s = p.read_text(encoding="utf-8")
a = s.index("    async def bakiye_mutabakat(self):")
b = s.index("    async def _sat(self, p: dict, oran: float, neden: str")
s = s[:a] + '''    async def _trader_bakiye(self, cuzdan: str, mint: str) -> float | None:
        rpc = self.m.rpc2 if getattr(self.m, "rpc2", None) and self.m.rpc2.url_fn() else self.m.helius
        try:
            r = await rpc.call("getTokenAccountsByOwner", [cuzdan, {"mint": mint}, {"encoding": "jsonParsed"}])
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(r, dict) or "value" not in r:
            return None
        return sum(float(((a.get("account") or {}).get("data") or {}).get("parsed", {}).get("info", {})
                         .get("tokenAmount", {}).get("uiAmount") or 0) for a in r["value"])

    async def bakiye_mutabakat(self):
        """Güvenlik ağı: açık pozisyonun (ana her turda, lab 30 dk'da bir) trader'ı o tokeni artık tutmuyorsa
        (art arda 2 okuma, pozisyon 5 dk+) satışı kaçırmışız demektir -> ayna tam satış."""
        now = time.time()
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','lab') AND durum='acik'"
                             " AND acilis_ts<? ORDER BY defter", (now - 300,)):
            t = self.m.kayit.get(p["trader_id"])
            if not t or not t.get("cuzdan"):
                continue
            dj = json.loads(p["durum_json"] or "{}")
            if p["defter"] == "lab" and now - float(dj.get("bk_ts") or 0) < 1800 and not dj.get("bakiye0"):
                continue
            miktar = await self._trader_bakiye(t["cuzdan"], p["varlik"])
            if miktar is None:
                continue
            dj = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {})
                            .get("durum_json") or "{}")
            dj["bk_ts"] = now
            if miktar > 0:
                dj.pop("bakiye0", None)
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("bakiye0"):
                dj["bakiye0"] = now
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            log.info("bakiye mutabakatı (%s): %s %s tokenı artık tutmuyor -> ayna satış (#%d)", p["defter"], ad(t),
                     kisa(p["varlik"]), p["id"])
            if p["defter"] == "lab":
                self.m.spot_lab._ayna({"varlik": p["varlik"], "oran": 1.0, "fiyat_usd": None}, t)
                continue
            self.m.db.olay("uyari", f"{ad(t)} · {p['sembol'] or kisa(p['varlik'])}: trader'ın satışı kaçmış (bakiyesi 0), "
                                    "pozisyon trader'la eşitlendi", taraf="spot", kim=str(t["id"]), onem=1)
            su = await self.m.fiyat.sol_usd()
            await self._sat(p, 1.0, "trader_satti", p["son_fiyat"], su)

''' + s[b:]
p.write_text(s, encoding="utf-8")

# ---------------------------------------------------------------- kaldıraç: HL pozisyon mutabakatı
yama("motor.py", [
    ('''from .hl.api import HL
''', '''from .hl.api import HL, pozisyonlar
'''),
    ('''    def arsiv_hl_dolum(self, adres: str, dolumlar: list):''',
     '''    async def kal_mutabakat(self):
        """Güvenlik ağı: açık kaldıraç pozisyonunun (ana + lab) trader'ında o coin artık yoksa ya da yön tersse
        (art arda 2 okuma, ≥4 dk arayla) kapanışı kaçırmışız demektir (ör. yeniden başlatma sırasında kapattı:
        izleyici ilk okumayı taban alır, olay üretmez) -> sentetik close olayı (lab + masa birlikte kapanır)."""
        import json as _json
        iz, now, yapilan = self.kal_izle, time.time(), set()
        for p in self.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter IN ('ana','lab') AND durum='acik'"
                           " AND acilis_ts<?", (now - 600,)):
            t = self.kayit.get(p["trader_id"])
            if not t:
                continue
            a, coin = t["kimlik"].lower(), p["varlik"]
            if (a, coin) in yapilan:
                continue
            st = iz.durum.get(a) if ":" not in coin and now - iz.son.get(a, 0) < 900 else None
            if st is None:
                try:
                    st = pozisyonlar(await self.hl.durum(a, coin.split(":")[0] if ":" in coin else None))
                except Exception:  # noqa: BLE001
                    continue
            s = st.get(coin)
            dj = _json.loads(p["durum_json"] or "{}")
            if s and abs(s.get("szi") or 0) > 0 and ((s["szi"] > 0) == (p["yon"] == "long")):
                if dj.pop("hl_yok", None):
                    self.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("hl_yok"):
                dj["hl_yok"] = now
                self.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if now - float(dj["hl_yok"]) < 240:
                continue
            yapilan.add((a, coin))
            once = (p["kalan"] or p["miktar"] or 1.0) * (1 if p["yon"] == "long" else -1)
            log.info("kaldıraç mutabakatı (%s): %s %s trader'da yok -> kapanış (#%d)", p["defter"], a[:10], coin, p["id"])
            await self._kal_olay(dict(adres=a, coin=coin, eylem="close", yon=p["yon"], once=once, sonra=0.0,
                                      px=await self.hl.mid(coin) or p["son_fiyat"], kaldirac=p["kaldirac"], ts=now,
                                      kaynak="mutabakat"))

    def arsiv_hl_dolum(self, adres: str, dolumlar: list):'''),
    ('''        g(dongu("bakiye_mutabakat", self.spot_masa.bakiye_mutabakat, 600, ilk=180), "bakiye_mutabakat")''',
     '''        g(dongu("bakiye_mutabakat", self.spot_masa.bakiye_mutabakat, 600, ilk=180), "bakiye_mutabakat")
        g(dongu("kal_mutabakat", self.kal_mutabakat, 300, ilk=420), "kal_mutabakat")'''),
])

# ---------------------------------------------------------------- kaldıraç _ekle: trader tavanı
yama("kaldirac/masa.py", [
    ('''        ek_marj = min(ek_marj, tavan - simdi, o["serbest"],
                      o["toplam_usd"] * float(self.m.ayar.get("boyut.maks_acik_oran")) - o["acik_deger"])''',
     '''        tm = self.m.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                           " AND trader_id=? AND durum IN ('acik','aciliyor') AND gercek=?", (p["trader_id"], p["gercek"]), 0) or 0
        t_tavan = o["toplam_usd"] * float(self.m.ayar.get("boyut.trader_maks_oran") or 1)
        ek_marj = min(ek_marj, tavan - simdi, o["serbest"], t_tavan - tm,
                      o["toplam_usd"] * float(self.m.ayar.get("boyut.maks_acik_oran")) - o["acik_deger"])'''),
])

# ---------------------------------------------------------------- sağlık: eşleştirici sayaçları
yama("ajanlar/bolumler.py", [
    ('''                "hl_agirlik": self.m.hl.dk_agirlik, "fiyat": self.m.fiyat.durum()}''',
     '''                "hl_agirlik": self.m.hl.dk_agirlik, "fiyat": self.m.fiyat.durum(),
                "eslesme": {**getattr(getattr(self.m, "eslesme", None), "say", {}),
                            "calisan": getattr(getattr(self.m, "eslesme", None), "_calisan", 0)}}'''),
])
print("mutabakat 2 yaması tamam")
