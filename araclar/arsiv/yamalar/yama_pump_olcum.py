"""25 Eki: pump akışı gecikme ölçümü — alınış anındaki ham gecikme (zincir ts -> soket), kuyrukta bekleme ve görev sayısı."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
P = KOK / "etre2/zincir/pumpakis.py"


def degistir(eski: str, yeni: str):
    m = P.read_text(encoding="utf-8")
    if m.count(eski) != 1:
        sys.exit(f"beklenen metin 1 kez bulunmalıydı, {m.count(eski)}:\n{eski[:160]}")
    P.write_text(m.replace(eski, yeni), encoding="utf-8")


degistir('        self._gecikme: deque = deque(maxlen=300)           # izlenen olay: işleme anı − zincir zamanı (sn)\n',
         '        self._gecikme: deque = deque(maxlen=300)           # izlenen olay: işleme anı − zincir zamanı (sn)\n'
         '        self._ham: deque = deque(maxlen=500)               # her olay: soketten alınış − zincir zamanı (sn)\n'
         '        self._bekleme: deque = deque(maxlen=500)           # her mesaj: işleme − alınış (kuyrukta bekleme, sn)\n')
degistir('            self._kuyruk.put_nowait(m)\n',
         '            self._kuyruk.put_nowait((time.time(), m))\n')
degistir('            m = await self._kuyruk.get()\n'
         '            try:\n'
         '                await self._mesaj(m)\n',
         '            t_al, m = await self._kuyruk.get()\n'
         '            self._bekleme.append(time.time() - t_al)\n'
         '            try:\n'
         '                await self._mesaj(m, t_al)\n')
degistir('    async def _mesaj(self, m):\n'
         '        v = json.loads(m)["params"]["result"]["value"]\n',
         '    async def _mesaj(self, m, t_al: float | None = None):\n'
         '        v = json.loads(m)["params"]["result"]["value"]\n')
degistir('            if o:\n'
         '                self.say["olay"] += 1\n'
         '                self._dagit(o, imza)\n',
         '            if o:\n'
         '                self.say["olay"] += 1\n'
         '                if o.get("ts") and t_al:\n'
         '                    self._ham.append(t_al - float(o["ts"]))\n'
         '                self._dagit(o, imza)\n')
degistir('        g = sorted(self._gecikme)\n',
         '        g = sorted(self._gecikme)\n'
         '        h = sorted(self._ham)\n'
         '        b = sorted(self._bekleme)\n'
         '        gorev = getattr(self.m, "gorev", None)\n')
degistir('                "gecikme_p90": round(g[int(len(g) * 0.9)], 1) if g else None, **self.say}\n',
         '                "gecikme_p90": round(g[int(len(g) * 0.9)], 1) if g else None,\n'
         '                "ham_medyan": round(h[len(h) // 2], 1) if h else None, "ham_p90": round(h[int(len(h) * 0.9)], 1) if h else None,\n'
         '                "bekleme_medyan": round(b[len(b) // 2], 2) if b else None, "bekleme_maks": round(b[-1], 2) if b else None,\n'
         '                "toplam_gorev": len(gorev.set) if gorev is not None else None, **self.say}\n')
print("ölçüm yaması tamam")
