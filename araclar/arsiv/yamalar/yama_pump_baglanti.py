"""25 Eki: pump akışı — program başına AYRI bağlantı. Tek bağlantıda iki abonelik (pump.fun + PumpSwap) herkese açık RPC'de
sunucu tarafında yavaşlıyor: ham gecikme 2 sn'den 30+ sn'ye tırmanıp ~40-90 sn'de bağlantı kopuyordu (yalın deneyle
doğrulandı; tek abonelik 1-2 sn'de sabit, kopmasız)."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
P = KOK / "etre2/zincir/pumpakis.py"
m = P.read_text(encoding="utf-8")

bas = m.index("    async def _alici(self, websockets):\n")
son = m.index("    def _al(self, m):\n")
yeni = '''    async def _alici(self, websockets, prog: str, ad: str):
        """Program başına bir bağlantı, tek abonelik. 25 Eki: aynı bağlantıda iki abonelik sunucu tarafında yavaşlatılıyordu
        (ham gecikme 30+ sn, ~40-90 sn'de kopma); tek abonelik 1-2 sn'de sabit."""
        bekle = 1.0
        while True:
            if not self.ayar("acik", True):
                self._bagli[ad] = False
                self.bagli = False
                await asyncio.sleep(10)
                continue
            acilis = time.time()
            try:
                async with websockets.connect(self.ayar("ws", "wss://api.mainnet-beta.solana.com"), max_size=None,
                                              max_queue=4096, ping_interval=20, ping_timeout=20, open_timeout=15) as ws:
                    await ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "logsSubscribe",
                                              "params": [{"mentions": [prog]}, {"commitment": "confirmed"}]}))
                    self._bagli[ad] = True
                    self.bagli = True
                    async for m in ws:
                        self.son_mesaj = time.time()
                        self._al(m)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                hata = f"{type(e).__name__}: {str(e)[:80]}"
            else:
                hata = "bağlantı kapandı"
            self._bagli[ad] = False
            self.bagli = any(self._bagli.values())
            self.kopma += 1
            self.say[f"kopma_{ad}"] = self.say.get(f"kopma_{ad}", 0) + 1
            # kısa sürede kopuyorsa (429 vb.) artan bekleme; olağan kopma -> hemen
            bekle = 1.0 if time.time() - acilis >= 20 else min(bekle * 2, 60.0)
            if bekle > 4 or self.kopma % 50 == 1:
                log.info("pump akış (%s) koptu (%s), %d. kez; %.0f sn sonra yeniden", ad, hata, self.kopma, bekle)
            await asyncio.sleep(bekle)

'''
m = m[:bas] + yeni + m[son:]

eski = ('        try:\n'
        '            await self._alici(websockets)\n'
        '        finally:\n'
        '            isci.cancel()\n')
if m.count(eski) != 1:
    sys.exit("calis gövdesi bulunamadı")
m = m.replace(eski,
              '        try:\n'
              '            await asyncio.gather(self._alici(websockets, PUMP, "pump"), self._alici(websockets, AMM, "amm"))\n'
              '        finally:\n'
              '            isci.cancel()\n')

eski = '        self._kuyruk: asyncio.Queue | None = None           # alıcı -> işçi (ham mesaj)\n'
if m.count(eski) != 1:
    sys.exit("__init__ bulunamadı")
m = m.replace(eski, eski + '        self._bagli: dict[str, bool] = {"pump": False, "amm": False}\n')

eski = '        return {"ad": "pump", "bagli": self.bagli, "kopma": self.kopma, "son_mesaj": self.son_mesaj,\n'
if m.count(eski) != 1:
    sys.exit("durum bulunamadı")
m = m.replace(eski, '        return {"ad": "pump", "bagli": self.bagli, "baglanti": dict(self._bagli), "kopma": self.kopma, "son_mesaj": self.son_mesaj,\n')

# modül başlığı: eski "~40 sn'de bir kesiyor" notu düzeltilir
eski = "cüzdanlar yerelde süzülür. Herkese açık RPC (api.mainnet-beta) ~40 sn'de bir bağlantıyı kesiyor: hemen yeniden bağlanılır.\n"
if m.count(eski) == 1:
    m = m.replace(eski, "cüzdanlar yerelde süzülür. Program başına ayrı bağlantı (25 Eki: tek bağlantıda iki abonelik sunucuda yavaşlıyor,\n"
                        "gecikme 30+ sn ve ~40-90 sn'de kopma; tek abonelik 1-2 sn, kopmasız). Kopunca hemen yeniden bağlanılır.\n")
P.write_text(m, encoding="utf-8")
print("bağlantı yaması tamam")
