"""25 Eki yaması: yetim lab gölgesi (kaçan satış -> bakiye mutabakatı kapanışı) sonuçları ':kayip:gec' ile puan/oda
testinden çıkar; pump akışında alıcı ile işleyiciyi ayır (kuyruk + cüzdan başı sıralı görev).
Tek seferlik; dosyaları yerinde değiştirir, her değişikliği doğrular."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent


def degistir(yol: Path, eski: str, yeni: str, n: int = 1):
    m = yol.read_text(encoding="utf-8")
    if m.count(eski) != n:
        sys.exit(f"{yol.name}: beklenen metin {n} kez bulunmalıydı, {m.count(eski)} bulundu:\n{eski[:200]}")
    yol.write_text(m.replace(eski, yeni), encoding="utf-8")
    print("tamam:", yol.name)


# ---------------------------------------------------------------- spot/masa.py: mutabakat kapanışını işaretle
degistir(KOK / "etre2/spot/masa.py",
         '                self.m.spot_lab._ayna({"varlik": p["varlik"], "oran": 1.0, "fiyat_usd": None}, t)\n',
         '                # 25 Eki: kaçan satışın yerine geçen bu kapanış ölçüm değil tahmindir (15-30 dk sonra, o anki fiyat) ->\n'
         '                # lab sonucu \':kayip:gec\' ile puan/oda testinden çıkar (bugün 616 gölge ort +%10,8 vs canlı −%2,2)\n'
         '                self.m.spot_lab._ayna({"varlik": p["varlik"], "oran": 1.0, "fiyat_usd": None, "kayip": True}, t)\n')

# ---------------------------------------------------------------- spot/lab.py: kayıp işareti kol ekine
degistir(KOK / "etre2/spot/lab.py",
         '            dj["satis_n"] = dj.get("satis_n", 0) + 1\n'
         '            x = self._x(p, s.get("fiyat_usd") or p["son_fiyat"])\n',
         '            dj["satis_n"] = dj.get("satis_n", 0) + 1\n'
         '            if s.get("kayip"):                        # 25 Eki: bakiye mutabakatı (satış kaçtı) -> bu turda yazılan kollar hariç\n'
         '                dj["kayip"] = 1\n'
         '                self.say["kayip"] = self.say.get("kayip", 0) + 1\n'
         '            x = self._x(p, s.get("fiyat_usd") or p["son_fiyat"])\n')
degistir(KOK / "etre2/spot/lab.py",
         '                kol = k + ":bayat:gec" if dj.get("bayat") else (k + ":gtbozuk:gec" if dj.get("gt_bozuk") else k)\n',
         '                # 25 Eki: satışı kaçmış, bakiye mutabakatıyla kapanan gölge: sonuç o anki fiyatla tahmin -> \':kayip:gec\'\n'
         '                kol = (k + ":bayat:gec" if dj.get("bayat") else k + ":gtbozuk:gec" if dj.get("gt_bozuk")\n'
         '                       else k + ":kayip:gec" if dj.get("kayip") else k)\n')

# ---------------------------------------------------------------- zincir/pumpakis.py: alıcı / işleyici ayrımı
P = KOK / "etre2/zincir/pumpakis.py"
degistir(P,
         '    GURULTU_SN = 6 * 3600\n',
         '    GURULTU_SN = 6 * 3600\n'
         '    KUYRUK_MAKS = 50_000         # alıcı kuyruğu (mesaj); dolarsa en yeni mesaj düşer, sayılır\n')
degistir(P,
         '        self.gurultu: dict[str, float] = {}                # cüzdan -> dışarı alındığı an\n',
         '        self.gurultu: dict[str, float] = {}                # cüzdan -> dışarı alındığı an\n'
         '        self._kuyruk: asyncio.Queue | None = None           # alıcı -> işçi (ham mesaj)\n'
         '        self._kilit: dict[str, asyncio.Lock] = {}          # cüzdan başı sıra (alım satıştan önce işlenir)\n'
         '        self._gecikme: deque = deque(maxlen=300)           # izlenen olay: işleme anı − zincir zamanı (sn)\n')
degistir(P,
         '    async def calis(self):\n'
         '        import websockets\n'
         '        bekle = 1.0\n'
         '        while True:\n',
         '    async def calis(self):\n'
         '        """Alıcı yalnız okur ve kuyruğa atar; ayrıştırma ve işleme ayrı işçide, izlenen cüzdanın olayı cüzdan başı sıralı\n'
         '        görevde. 25 Eki: her şey alıcı döngüsündeyken (JSON + fiyat/DB işleri) yoğun saatte sinyal 5-9 sn medyan, p90 30-40 sn\n'
         '        gecikiyordu ve kopmada sunucu tarafında bekleyen mesajlar kayboluyordu -> scalper satışları (medyan 31 sn tutma)\n'
         '        kaçtı, 616 lab gölgesi yetim kaldı (bakiye mutabakatı sahte +%10,8 ile kapattı)."""\n'
         '        import websockets\n'
         '        self._kuyruk = asyncio.Queue(maxsize=self.KUYRUK_MAKS)\n'
         '        isci = asyncio.ensure_future(self._isci())\n'
         '        try:\n'
         '            await self._alici(websockets)\n'
         '        finally:\n'
         '            isci.cancel()\n'
         '\n'
         '    async def _alici(self, websockets):\n'
         '        bekle = 1.0\n'
         '        while True:\n')
degistir(P,
         '                    async for m in ws:\n'
         '                        self.son_mesaj = time.time()\n'
         '                        try:\n'
         '                            await self._mesaj(m)\n'
         '                        except Exception:  # noqa: BLE001\n'
         '                            log.exception("pump akış mesajı")\n',
         '                    async for m in ws:\n'
         '                        self.son_mesaj = time.time()\n'
         '                        self._al(m)\n')
degistir(P,
         '    async def _mesaj(self, m):\n'
         '        if \'"logsNotification"\' not in m[:120]:\n'
         '            return\n'
         '        self.say["bildirim"] += 1\n'
         '        v = json.loads(m)["params"]["result"]["value"]\n',
         '    def _al(self, m):\n'
         '        """Alıcı: ucuz süzgeç (bildirim mi, olay verisi var mı) + kuyruk. Hiç beklemez."""\n'
         '        if \'"logsNotification"\' not in m[:120] or "Program data: " not in m:\n'
         '            return\n'
         '        self.say["bildirim"] += 1\n'
         '        try:\n'
         '            self._kuyruk.put_nowait(m)\n'
         '        except asyncio.QueueFull:\n'
         '            self.say["dusen"] = self.say.get("dusen", 0) + 1\n'
         '        n = self._kuyruk.qsize()\n'
         '        if n > self.say.get("kuyruk_maks", 0):\n'
         '            self.say["kuyruk_maks"] = n\n'
         '\n'
         '    async def _isci(self):\n'
         '        while True:\n'
         '            m = await self._kuyruk.get()\n'
         '            try:\n'
         '                await self._mesaj(m)\n'
         '            except asyncio.CancelledError:\n'
         '                raise\n'
         '            except Exception:  # noqa: BLE001\n'
         '                log.exception("pump akış mesajı")\n'
         '\n'
         '    async def _mesaj(self, m):\n'
         '        v = json.loads(m)["params"]["result"]["value"]\n')
degistir(P,
         '            if o:\n'
         '                self.say["olay"] += 1\n'
         '                await self._olay(o, imza)\n',
         '            if o:\n'
         '                self.say["olay"] += 1\n'
         '                self._dagit(o, imza)\n'
         '\n'
         '    def _dagit(self, o: dict, imza: str):\n'
         '        """Bilinmeyen cüzdan: keşif istatistiği hemen (beklemesiz). İzlenen cüzdan: cüzdan başı sıralı görev (fiyat/DB\n'
         '        beklemeleri işçiyi ve diğer cüzdanları tutmaz; aynı cüzdanın alımı satışından önce işlenir)."""\n'
         '        w = o["user"]\n'
         '        if self.m.kayit.cuzdanla(w) is None:\n'
         '            if o["tur"] == "pump" and self.ayar("kesif", True):\n'
         '                self._kesif(o)\n'
         '            return\n'
         '        g = getattr(self.m, "gorev", None)\n'
         '        coro = self._sirali(w, o, imza)\n'
         '        if g is not None:\n'
         '            g.baslat(coro, "pump_olay")\n'
         '        else:\n'
         '            asyncio.ensure_future(coro)\n'
         '\n'
         '    async def _sirali(self, w: str, o: dict, imza: str):\n'
         '        kilit = self._kilit.get(w)\n'
         '        if kilit is None:\n'
         '            kilit = self._kilit[w] = asyncio.Lock()\n'
         '        async with kilit:\n'
         '            try:\n'
         '                await self._olay(o, imza)\n'
         '            except asyncio.CancelledError:\n'
         '                raise\n'
         '            except Exception:  # noqa: BLE001\n'
         '                log.exception("pump akış olayı")\n'
         '        if len(self._kilit) > 5000:                        # yalnız boşta kilitler atılır; bekleyeni olan kalır\n'
         '            self._kilit = {k: v for k, v in self._kilit.items() if v.locked()}\n')
degistir(P,
         '        su = self.m.fiyat.sol_usd_hizli() or 0\n'
         '        usd = o["lamport"] / 1e9 * su if su else None\n'
         '        self.say["izlenen"] += 1\n',
         '        su = self.m.fiyat.sol_usd_hizli() or 0\n'
         '        usd = o["lamport"] / 1e9 * su if su else None\n'
         '        self.say["izlenen"] += 1\n'
         '        if o.get("ts"):\n'
         '            self._gecikme.append(time.time() - float(o["ts"]))\n')
degistir(P,
         '        return {"ad": "pump", "bagli": self.bagli, "kopma": self.kopma, "son_mesaj": self.son_mesaj,\n'
         '                "aday_bellek": len(self._aday), **self.say}\n',
         '        g = sorted(self._gecikme)\n'
         '        return {"ad": "pump", "bagli": self.bagli, "kopma": self.kopma, "son_mesaj": self.son_mesaj,\n'
         '                "aday_bellek": len(self._aday), "kuyruk": self._kuyruk.qsize() if self._kuyruk else 0,\n'
         '                "gorev": sum(1 for k in self._kilit.values() if k.locked()),\n'
         '                "gecikme_medyan": round(g[len(g) // 2], 1) if g else None,\n'
         '                "gecikme_p90": round(g[int(len(g) * 0.9)], 1) if g else None, **self.say}\n')
print("yama bitti")
