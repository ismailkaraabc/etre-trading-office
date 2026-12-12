"""25 Eki: PumpSwap akışı yedekli — aynı aboneliğe 2 bağlantı, imzayla tekilleştirme; akış başına ham gecikme ölçümü.
Deney (araclar dışı sonda): herkese açık RPC bir bağlantıya ~0,6 MB/sn veriyor; PumpSwap akışı yoğun saatte bunu aşıyor ->
birikme 10-40 sn, ~70-90 sn'de sunucu kesiyor (birikenler kaybolur). İki bağımsız bağlantının kesilme anları çakışmıyor:
birleşimi daha çok olayı daha erken getirir; geç gelen kopya imzayla atılır. pump.fun akışı (0,2 MB/sn) tek bağlantıda rahat."""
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


degistir('    KUYRUK_MAKS = 50_000         # alıcı kuyruğu (mesaj); dolarsa en yeni mesaj düşer, sayılır\n',
         '    KUYRUK_MAKS = 50_000         # alıcı kuyruğu (mesaj); dolarsa en yeni mesaj düşer, sayılır\n'
         '    BAGLANTI = {"pump": 1, "amm": 2}   # abonelik başına bağlantı; amm yedekli (ayar pump_akis.amm_baglanti)\n'
         '    IMZA_BELLEK = 60_000         # tekilleştirme: son görülen işlem imzaları\n')
degistir('        self._bagli: dict[str, bool] = {"pump": False, "amm": False}\n',
         '        self._bagli: dict[str, bool] = {}\n'
         '        self._imza: OrderedDict = OrderedDict()             # imza -> 1 (yedekli bağlantıdan gelen kopya atılır)\n'
         '        self._ham_akis: dict[str, deque] = {}               # akış adı -> alınış − zincir zamanı (sn)\n')
# calis: bağlantı listesi
degistir('            await asyncio.gather(self._alici(websockets, PUMP, "pump"), self._alici(websockets, AMM, "amm"))\n',
         '            n_amm = int(self.ayar("amm_baglanti", self.BAGLANTI["amm"]) or 1)\n'
         '            alicilar = [self._alici(websockets, PUMP, "pump")]\n'
         '            alicilar += [self._alici(websockets, AMM, f"amm{i + 1}") for i in range(n_amm)]\n'
         '            await asyncio.gather(*alicilar)\n')
degistir('                    async for m in ws:\n'
         '                        self.son_mesaj = time.time()\n'
         '                        self._al(m)\n',
         '                    async for m in ws:\n'
         '                        self.son_mesaj = time.time()\n'
         '                        self._al(m, ad)\n')
# _al: imza tekilleştirme + akış adı
degistir('    def _al(self, m):\n'
         '        """Alıcı: ucuz süzgeç (bildirim mi, olay verisi var mı) + kuyruk. Hiç beklemez."""\n'
         '        if \'"logsNotification"\' not in m[:120] or "Program data: " not in m:\n'
         '            return\n'
         '        self.say["bildirim"] += 1\n'
         '        try:\n'
         '            self._kuyruk.put_nowait((time.time(), m))\n',
         '    def _al(self, m, ad: str = "?"):\n'
         '        """Alıcı: ucuz süzgeç (bildirim mi, olay verisi var mı), imzayla tekilleştirme, kuyruk. Hiç beklemez."""\n'
         '        if \'"logsNotification"\' not in m[:120] or "Program data: " not in m:\n'
         '            return\n'
         '        self.say["bildirim"] += 1\n'
         '        i = m.find(\'"signature":"\')\n'
         '        if i > 0:\n'
         '            imza = m[i + 13:i + 101].split(\'"\', 1)[0]\n'
         '            if imza in self._imza:\n'
         '                self.say["cift"] = self.say.get("cift", 0) + 1\n'
         '                return\n'
         '            self._imza[imza] = 1\n'
         '            if len(self._imza) > self.IMZA_BELLEK:\n'
         '                self._imza.popitem(last=False)\n'
         '        try:\n'
         '            self._kuyruk.put_nowait((time.time(), m, ad))\n')
degistir('            t_al, m = await self._kuyruk.get()\n'
         '            self._bekleme.append(time.time() - t_al)\n'
         '            try:\n'
         '                await self._mesaj(m, t_al)\n',
         '            t_al, m, ad = await self._kuyruk.get()\n'
         '            self._bekleme.append(time.time() - t_al)\n'
         '            try:\n'
         '                await self._mesaj(m, t_al, ad)\n')
degistir('    async def _mesaj(self, m, t_al: float | None = None):\n',
         '    async def _mesaj(self, m, t_al: float | None = None, ad: str = "?"):\n')
degistir('                if o.get("ts") and t_al:\n'
         '                    self._ham.append(t_al - float(o["ts"]))\n',
         '                if o.get("ts") and t_al:\n'
         '                    self._ham.append(t_al - float(o["ts"]))\n'
         '                    self._ham_akis.setdefault(ad, deque(maxlen=300)).append(t_al - float(o["ts"]))\n')
degistir('                "ham_medyan": round(h[len(h) // 2], 1) if h else None, "ham_p90": round(h[int(len(h) * 0.9)], 1) if h else None,\n',
         '                "ham_medyan": round(h[len(h) // 2], 1) if h else None, "ham_p90": round(h[int(len(h) * 0.9)], 1) if h else None,\n'
         '                "ham_akis": {a: round(sorted(d)[len(d) // 2], 1) for a, d in self._ham_akis.items() if d},\n')
P.write_text(m, encoding="utf-8")
print("yedekli akış yaması tamam")
