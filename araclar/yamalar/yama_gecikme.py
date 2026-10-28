"""22 Eki: geç sinyal düzeltmeleri (kullanıcı onayı) — tek seferde uygulanır.
1) spot: trader fiyatı biliniyorsa zaman sınırı 120 sn, kararı fiyat bandı verir.
2) akıştan gelen fiyatsız alım: akis_maks_gecikme_sn (15) içindeyse bant olmadan girilir (diğer kurallar geçerli).
3) cüzdanlı trader'ın akış yedeği: alımda ts+akis_yedek_sn (8) sonra zincir görmediyse işlenir; satış 30 sn
   (zincir satışı oranlı gelir, erken akış satışıyla çift satış olmasın); cüzdan doğrulaması yine 30 sn'de.
4) FOMO: gecikmeli (ücretsiz plan, 15 sn) anahtar bilgisi diske yazılır; yeniden başlatmada önce gerçek zamanlı anahtar."""
from pathlib import Path

KOK = Path(__file__).resolve().parents[1] / "etre2"


def yama(yol, degisim):
    p = KOK / yol
    s = p.read_text(encoding="utf-8")
    for eski, yeni in degisim:
        assert s.count(eski) == 1, (yol, eski[:90])
        s = s.replace(eski, yeni)
    return p, s


Y = []
Y.append(yama("ayar.py", [
    ('        "maks_gecikme_sn": 20,\n',
     '        "maks_gecikme_sn": 120, "akis_maks_gecikme_sn": 15, "akis_yedek_sn": 8,\n'),
    ('    "spot.maks_gecikme_sn": "Trader\'ın alımından {maks_gecikme_sn} sn sonra gelen sinyal kopyalanmaz (geç kaldık).",\n',
     '    "spot.maks_gecikme_sn": "Trader\'ın fiyatı bilinen (zincir) alımı {maks_gecikme_sn} sn içinde gelirse fiyat bandı karar '
     'verir (fiyat kaçmadıysa geç de olsa girilir). Fiyatı bilinmeyen akış alımı yalnız {akis_maks_gecikme_sn} sn içinde '
     'kopyalanır (bant yok). Cüzdanı zincirde izlenen trader\'ın akış alımı yalnız yedektir: alımdan {akis_yedek_sn} sn sonra '
     'zincir görmediyse işlenir.",\n'),
]))
Y.append(yama("spot/masa.py", [
    ('            gec = time.time() - (s.get("ts") or time.time())\n'
     '            if gec > sp["maks_gecikme_sn"]:\n',
     '            gec = time.time() - (s.get("ts") or time.time())\n'
     '            # 22 Eki: fiyatı bilinen sinyalde sınır geniş (bant karar verir); fiyatsız akış alımında bant yok -> kısa sınır\n'
     '            fiyatsiz = not s.get("fiyat_usd") and s.get("kaynak") == "akis"\n'
     '            if gec > sp["akis_maks_gecikme_sn" if fiyatsiz else "maks_gecikme_sn"]:\n'),
    ('            else:\n'
     '                return self._atla(s, t, "bant_bilinmiyor", "(trader fiyatı yok)")\n',
     '            elif fiyatsiz:\n'
     '                fark = None                    # akış: trader fiyatı yok, tazelik akis_maks_gecikme_sn ile sağlandı\n'
     '            else:\n'
     '                return self._atla(s, t, "bant_bilinmiyor", "(trader fiyatı yok)")\n'),
]))
Y.append(yama("motor.py", [
    ('    async def _akis_yedek(self, a, t, yon, ts, mint):\n'
     '        await asyncio.sleep(30)\n'
     '        gordu = bool(self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon=? AND ts>=?"\n'
     '                                 " AND kaynak LIKE \'zincir%\'", (t["id"], mint, yon, ts - 120), 0))\n'
     '        try:\n'
     '            self.eslesme.dogrula(self.kayit.get(t["id"]), gordu)   # zincirden eşleşmiş cüzdan: akış ↔ zincir tutarlı mı\n'
     '        except Exception:  # noqa: BLE001\n'
     '            log.exception("cüzdan doğrulama")\n'
     '        if gordu:\n'
     '            return\n'
     '        await self._akis_isle(a, t, yon, ts, mint)\n',
     '    async def _akis_yedek(self, a, t, yon, ts, mint):\n'
     '        """Zincirde izlenen trader\'ın akış alarmı yedektir. Alım: ts + spot.akis_yedek_sn (8; zincir sinyali p90 ~8 sn)\n'
     '        içinde zincir görmediyse akış işlenir (22 Eki: 30 sn bekleme 20 sn sınırına hep takılıyordu). Satış: 30 sn\n'
     '        (zincir satışı oranlı; erken akış satışı + geç zincir satışı çift satış olmasın). Cüzdan doğrulaması 30 sn\'de."""\n'
     '        def gordu() -> bool:\n'
     '            return bool(self.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon=? AND ts>=?"\n'
     '                                    " AND kaynak LIKE \'zincir%\'", (t["id"], mint, yon, ts - 120), 0))\n'
     '        bekle = float(self.ayar.get("spot.akis_yedek_sn") or 8) if yon == "buy" else 30.0\n'
     '        await asyncio.sleep(max(2.0, ts + bekle - time.time()))\n'
     '        erken = gordu()\n'
     '        if not erken:\n'
     '            await self._akis_isle(a, t, yon, ts, mint)\n'
     '        await asyncio.sleep(max(0.0, ts + 30 - time.time()))\n'
     '        try:\n'
     '            self.eslesme.dogrula(self.kayit.get(t["id"]), erken or gordu())   # akış ↔ zincir tutarlı mı\n'
     '        except Exception:  # noqa: BLE001\n'
     '            log.exception("cüzdan doğrulama")\n'),
]))
Y.append(yama("fomo.py", [
    ('        self._gecikmeli: dict[str, float] = {}       # anahtar -> gecikmeli görüldüğü an (6 saat sonra yeniden sınanır)\n',
     '        self._gecikmeli: dict[str, float] = {}       # anahtar -> gecikmeli görüldüğü an (6 saat sonra yeniden sınanır)\n'
     '        try:                                          # 22 Eki: diskte; yeniden başlatmada gecikmeli anahtar önce denenmesin\n'
     '            self._gecikmeli = {k: float(v) for k, v in json.loads(GECIKMELI.read_text(encoding="utf-8")).items()}\n'
     '        except (OSError, ValueError, AttributeError):\n'
     '            pass\n'),
    ('                            if (self.gecikme or 0) > 0:\n'
     '                                self._gecikmeli[k] = time.time()\n',
     '                            if (self.gecikme or 0) > 0:\n'
     '                                self._gecikmeli[k] = time.time()\n'
     '                                self._gecikmeli_yaz()\n'),
    ('    def _anahtar(self) -> str:\n',
     '    def _gecikmeli_yaz(self):\n'
     '        try:\n'
     '            gec = GECIKMELI.with_suffix(".tmp")\n'
     '            gec.write_text(json.dumps(self._gecikmeli), encoding="utf-8")\n'
     '            gec.replace(GECIKMELI)\n'
     '        except OSError:\n'
     '            log.warning("FOMO gecikmeli anahtar listesi yazılamadı")\n'
     '\n'
     '    def _anahtar(self) -> str:\n'),
    ('WS = "wss://api.fomoapi.io/ws/alerts"\n',
     'WS = "wss://api.fomoapi.io/ws/alerts"\n'
     'GECIKMELI = VERI / "fomo_gecikmeli.json"          # ücretsiz plan anahtarları: 15 sn gecikmeli\n'),
    ('import httpx\n', 'import httpx\n\nfrom . import VERI\n'),
]))

for p, s in Y:
    p.with_suffix(p.suffix + ".yama.tmp").write_text(s, encoding="utf-8")
for p, _ in Y:
    p.with_suffix(p.suffix + ".yama.tmp").replace(p)
print("tamam:", ", ".join(p.name for p, _ in Y))
