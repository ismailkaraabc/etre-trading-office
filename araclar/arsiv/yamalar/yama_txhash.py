"""5 Kas gece: FOMO alarm txHash'inden cüzdan bağlama hiç çalışmıyordu (keys[0] = FOMO aktarıcısı). Düzeltme + zincir slotlarında
son büyük alımı en yeni olan öne; büyük alıcı eşiği en küçük kural tutarı."""
from pathlib import Path
K = Path(__file__).resolve().parents[1]
def deg(y, a, b):
    t = (K / y).read_text(encoding="utf-8")
    assert t.count(a) == 1, a
    (K / y).write_text(t.replace(a, b), encoding="utf-8")
E = "etre2/zincir/eslesme.py"
deg(E, '''        if a.get("txHash") and str(a.get("chain")).lower() == "solana":
            asyncio.get_running_loop().create_task(self._imzadan(t["id"], a["txHash"], a["tokenAddress"]))
            return
''', '''        if a.get("txHash") and str(a.get("chain")).lower() == "solana":
            # 5 Kas: alarm başına değil trader başına 10 dk'da bir (bağlanınca akışın yeniden gönderdiği 10 bin alarm RPC'yi boğmasın)
            if time.time() - self._imza_son.get(t["id"], 0) >= 600:
                self._imza_son[t["id"]] = time.time()
                asyncio.get_running_loop().create_task(self._imzadan(t["id"], a["txHash"], a["tokenAddress"]))
            return
''')
deg(E, '''        self.say = {"alarm": 0,''', '''        self._imza_son: dict[int, float] = {}
        self.say = {"alarm": 0,''')
deg(E, '''            keys = ((tx or {}).get("transaction") or {}).get("message", {}).get("accountKeys") or []
            imzaci = keys[0] if keys and isinstance(keys[0], str) else (keys[0] or {}).get("pubkey") if keys else None
            if not imzaci:
                return
''', '''            keys = ((tx or {}).get("transaction") or {}).get("message", {}).get("accountKeys") or []
            # 5 Kas: ilk imzacı FOMO aktarıcısı (ücreti o öder), trader ikincisi; önceden keys[0] alındığı için hiç bağlanmıyordu
            imzaci = next((k["pubkey"] for k in keys if isinstance(k, dict) and k.get("signer") and k.get("pubkey") != FOMO_ROLE), None)
            if not imzaci:
                return
''')
deg(E, '''from collections import defaultdict
''', '''from collections import defaultdict

from . import FOMO_ROLE
''')
deg("etre2/kadro.py", '''        esik = float(A.get("spot.kopya_min_usd"))
        if not self._buyuk_kilit''', '''        # 5 Kas: en küçük kural tutarı (ek bantlar dahil), 1000$ alan da kopya kaynağı
        esik = min([float(A.get("spot.kopya_min_usd"))] + [float(b[0]) for b in A.get("spot.ek_bantlar") or []])
        if not self._buyuk_kilit''')
Mo = "etre2/motor.py"
deg(Mo, '''        buyuk = set()
        for t in self.kayit.liste("spot", IZLENIR):
            if not t.get("cuzdan"):
                continue
            if t["id"] in buyuk_id:
                buyuk.add(t["cuzdan"])
''', '''        buyuk = {}                      # cüzdan -> son büyük alım ts (5 Kas: slot yetmeyince en yakın zamanda alan öne)
        son_buyuk = getattr(self.kadro["spot"], "_buyuk", None) or {}
        for t in self.kayit.liste("spot", IZLENIR):
            if not t.get("cuzdan"):
                continue
            if t["id"] in buyuk_id:
                buyuk[t["cuzdan"]] = son_buyuk.get(t["id"], 0.0)
''')
deg(Mo, '''        aday_lst = sorted(aday.items(), key=lambda x: (x[0] not in buyuk, x[0] not in kohort))[: int(A.get("lab_spot.zincir_aday_max"))]
''', '''        aday_lst = sorted(aday.items(), key=lambda x: (x[0] not in buyuk, -buyuk.get(x[0], 0.0), x[0] not in kohort))[: int(A.get("lab_spot.zincir_aday_max"))]
''')
deg(Mo, '''        lab_lst = sorted(lab.items(), key=lambda x: (x[0] not in buyuk, x[0] not in kohort,
''', '''        lab_lst = sorted(lab.items(), key=lambda x: (x[0] not in buyuk, -buyuk.get(x[0], 0.0), x[0] not in kohort,
''')
