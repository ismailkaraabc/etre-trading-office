"""Telegram komutlarını canlı veritabanıyla çalıştırır, GÖNDERMEZ (yan etkili /ayar /dur /devam /cek hariç)."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ajanlar import Ofis  # noqa: E402
from etre2.motor import Motor  # noqa: E402
from etre2.telegram.bot import Haberci  # noqa: E402


async def main():
    m = Motor()
    m.ajanlar = Ofis(m)
    h = Haberci(m)
    hata = 0
    oda = m.kayit.liste("spot", ("oda",))
    from etre2.telegram.bot import KOMUTLAR
    yan_etkili = {"cek", "ayar", "dur", "devam"}                      # bunlar yalnız argümansız (kullanım/ret) denenir
    ornek = {"oda": ["spot"], "aday": ["kaldirac"], "trader": [oda[0]["ad"]] if oda else ["x"], "ofis": ["spot_masa"]}
    denenecek = [(k, ornek.get(k, [])) for k, _ in KOMUTLAR if k not in yan_etkili] + [("ofis", []), ("trader", []),
                 ("cek", []), ("ayar", []), ("oda", ["kaldirac"])]
    for k, arg in denenecek:
        try:
            c = await h.cevap(k, arg)
            if c is None and k in ("trader", "ayar"):
                print(f"/{k} (argümansız): kullanım mesajı döner")
                continue
            if isinstance(c, tuple):
                print(f"/{k}: görsel {len(c[1]) // 1024} KB")
            else:
                print(f"/{k}: {len(c or '')} karakter | {(c or '').splitlines()[0][:90] if c else 'BOŞ'}")
                if not c:
                    hata += 1
        except Exception as e:  # noqa: BLE001
            hata += 1
            print(f"/{k}: HATA {e!r}")
    from etre2.sozler import KARAKTER, soz
    for kod in KARAKTER:
        print("söz", kod, "->", soz(kod, m))
    from etre2.gorsel.ofis import oda_resmi
    png = oda_resmi(m, "spot_oda", "gozcu")
    print("oda resmi", len(png) // 1024, "KB")
    await h.api.kapat()
    await m.kapat()
    sys.exit(1 if hata else 0)


asyncio.run(main())
