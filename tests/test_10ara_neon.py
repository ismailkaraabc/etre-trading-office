r"""10 Ara: Neon denetiminden doğrulanan düzeltmeler. Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_10ara_neon.py
 1. yardim.maskele: Telegram bot tokeni, 64 haneli özel anahtar, api-key= / token= değerleri maskelenir; cloid / adres korunur.
 2. SOL koruması: RPC park USDC'yi boş döndürünce kayıt hemen silinmez; 3. boş okumada eski davranış (SOL'e döner).
 3. Günlük biçimleyici maskeli yazar.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from etre2.spot import koruma as K  # noqa: E402
from etre2.yardim import _MaskeliBicim, maskele  # noqa: E402
# yardımcı sahne (sahte DB / yürütücü) 7 Ara testinden: yalnız testlerden önceki tanımlar çalıştırılır
_kaynak = (Path(__file__).resolve().parent / "test_7ara_sol_koruma.py").read_text(encoding="utf-8")
_g: dict = {"__name__": "t7_sahne", "__file__": __file__}
exec(compile(_kaynak.split("# 1. short -> USDC")[0], "test_7ara_sol_koruma.py", "exec"), _g)
kur = _g["kur"]

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# 1. maskeleme
tok = "bot" + "1234567890" + ":" + "AA" + "H9xYzAbCdEfGhIjKlMnOpQrStUvWxYz12"   # sahte; parçalı yazılır (GitHub gizli tarayıcısı yanlış alarm veriyordu)
ok("AAH9" not in maskele(f"POST https://api.telegram.org/{tok}/sendMessage"), "bot tokeni maskelenir")
ok("0x***" in maskele("anahtar 0x" + "ab" * 32), "64 haneli özel anahtar maskelenir")
m_ = maskele("https://x.io/?api-key=GIZLI123&a=1 token=abc")
ok("GIZLI123" not in m_ and "abc" not in m_ and "api-key=***" in m_ and "&a=1" in m_, f"sorgu değerleri ({m_})")
ok(maskele("cloid 0xe7e20000 adres 0x" + "1" * 40) == "cloid 0xe7e20000 adres 0x" + "1" * 40, "cloid / adres korunur")

# 3. biçimleyici
r = logging.LogRecord("x", logging.WARNING, __file__, 1, "hata %s", (f"https://api.telegram.org/{tok}/getUpdates",), None)
ok("AAH9" not in _MaskeliBicim("%(message)s").format(r), "günlük satırı maskeli")

# 2. park kaydı boş okumada silinmez
m, k = kur("short")
asyncio.run(k.tur())
d = json.loads(m.db.m[K.META])
ok(d["durum"] == "usdc" and d["u"] > 1, "park kuruldu")
m.yurutucu.usdc = 0.0                       # gecikmeli düğüm: boş bakiye
for i in range(2):
    d = json.loads(m.db.m[K.META])
    asyncio.run(k._sole(d, "deneme"))
    d = json.loads(m.db.m[K.META])
    ok(d["durum"] == "usdc" and d.get("bos_say") == i + 1 and d["u"] > 1, f"{i + 1}. boş okuma: park korunur ({d})")
asyncio.run(k._sole(d, "deneme"))
d = json.loads(m.db.m[K.META])
ok(d["durum"] == "sol", f"3. boş okuma: eski davranış, SOL'e döner ({d})")

print(f"test_10ara_neon: {GECEN} geçti, {len(KALAN)} kaldı")
sys.exit(1 if KALAN else 0)
