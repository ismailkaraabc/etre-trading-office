"""12 Kas akşam: 10$ altı kırıntı pozisyonda trader azaltması sonsuza dek bekliyordu (AERO: trader %97 azaltmış, bizde açık).
Yeni kural: kalanın tamamı 10$ altındaysa ve biriken azaltma ≥ %50 ise pozisyon tamamen kapanır; azı birikir; 10$ üstü
pozisyonda eski davranış (parça 10$'a ulaşana dek birikir) değişmedi. Ayrıca yoklama döngüsünün eşzamanlı okuması.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_12kas_kirinti.py"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

# test_kaldirac'ın sahte ortamı (M, olay, poz, ok) — dosya içe aktarılınca kendi testlerini koştuğu için yalnız üst kısmı alınır
_on = (Path(__file__).parent / "test_kaldirac.py").read_text(encoding="utf-8").split("\nasync def main():")[0]
exec(compile(_on, "test_kaldirac_on", "exec"), globals())

from etre2.hl.izle import KaldiracIzleyici  # noqa: E402


async def kirinti():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)  # noqa: F821
        m.kasa.baslat("kaldirac")
        K = m.kal_masa
        tr = [m.kayit.ekle("kaldirac", f"0x{i}", f"t{i}", f"0x{i}", "test", durum="oda", takip="hl") for i in range(2)]
        e, sid = olay(m, tr[0], lev=2)  # noqa: F821
        await K.olay(e, tr[0], sid)
        p = poz(m, tr[0]["id"])  # noqa: F821
        ok(p and p["durum"] == "acik", "pozisyon açıldı")  # noqa: F821

        # 10$ üstü pozisyon (30$): %20 azaltma 6$ eder -> birikir, pozisyon açık kalır (eski davranış)
        m.db.guncelle("pozisyon", p["id"], {"kalan": 0.30, "miktar": 0.30})
        await K._azalt(m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],)), 0.2)
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(p["durum"] == "acik" and abs(json.loads(p["durum_json"]).get("bek_az", 0) - 0.2) < 1e-9, "30$ pozisyonda %20 azaltma birikti")

        # kırıntı (9$): %30 azaltma -> birikir (yarının altı)
        m.db.guncelle("pozisyon", p["id"], {"kalan": 0.09, "durum_json": {**json.loads(p["durum_json"]), "bek_az": 0.0}})
        await K._azalt(m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],)), 0.3)
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(p["durum"] == "acik" and abs(json.loads(p["durum_json"]).get("bek_az", 0) - 0.3) < 1e-9, "kırıntıda %30 azaltma birikti")

        # kırıntı: trader bir %50 daha azalttı -> biriken %65 ≥ %50 -> tamamı kapanır
        await K._azalt(p, 0.5)
        p = m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        ok(p["durum"] == "kapali" and p["cikis_neden"] == "trader_azaltti" and (p["kalan"] or 0) < 1e-9,
           f"kırıntı tamamen kapandı ({p['durum']}, {p['cikis_neden']}, kalan {p['kalan']})")


async def yoklama():
    """Eşzamanlı yoklama: 30 adres, her okuma 0,05 sn -> sırayla ≥1,5 sn; 3 eşzamanlı ~0,5 sn. Adres başına tek okuma."""
    class Hl:
        mids: dict = {}
        ayni_anda = en_cok = 0

        def __init__(self):
            self.n: dict = {}

        async def durum(self, a, dex=None, ek=0):
            Hl.ayni_anda += 1
            Hl.en_cok = max(Hl.en_cok, Hl.ayni_anda)
            await asyncio.sleep(0.05)
            Hl.ayni_anda -= 1
            self.n[a] = self.n.get(a, 0) + 1
            return {"assetPositions": [], "marginSummary": {"accountValue": "1"}}

    class A(dict):
        def get(self, k, v=None):
            d = self
            for p in k.split("."):
                if not isinstance(d, dict) or p not in d:
                    return v
                d = d[p]
            return d

    async def emit(e):
        pass

    hl = Hl()
    iz = KaldiracIzleyici(A(lab_kaldirac={"oda_poll_sn": 600, "aday_poll_sn": 600, "lab_poll_sn": 600, "ws_kisi": 0,
                                         "poll_eszamanli": 3}), hl, emit)

    async def ws_yok():
        await asyncio.sleep(3600)
    iz.ws.calis = ws_yok
    iz.ayarla({f"0x{i:02d}": "lab" for i in range(30)})
    t0 = time.time()
    g = asyncio.create_task(iz.calis())
    while len(hl.n) < 30 and time.time() - t0 < 5:
        await asyncio.sleep(0.02)
    sure = time.time() - t0
    g.cancel()
    ok(len(hl.n) == 30 and all(v == 1 for v in hl.n.values()), f"30 adres birer kez okundu ({len(hl.n)})")  # noqa: F821
    ok(Hl.en_cok == 3, f"en çok 3 eşzamanlı okuma ({Hl.en_cok})")  # noqa: F821
    ok(sure < 1.2, f"eşzamanlı yoklama hızlandı ({sure:.2f} sn; sırayla ≥1,5)")  # noqa: F821


asyncio.run(kirinti())
asyncio.run(yoklama())
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")  # noqa: F821
sys.exit(1 if KALAN else 0)  # noqa: F821
