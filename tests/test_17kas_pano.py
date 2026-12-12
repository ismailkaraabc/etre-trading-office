"""17 Kas: yatay pano kartı (6 hücreli özet + iki sütun) ve Tailscale ile salt okunur uzaktan panel. Ağ yok.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_17kas_pano.py"""
from __future__ import annotations

import asyncio
import io
import sys
import time
from pathlib import Path
from types import SimpleNamespace

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK))

from PIL import Image  # noqa: E402

from etre2 import sunucu as SV  # noqa: E402
from etre2.gorsel.kart import ciz_kart  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def taraf(t, acik, kapali):
    return {"taraf": t, "mod": "gercek", "durdur": False, "sol_usd": 80.0,
            "kasa": {"toplam_usd": 230.0 if t == "spot" else 246.0, "toplam": 3.0, "kar_zarar_pct": 0.01, "nakit": 2.9,
                     "acik_deger": 0.2, "birim": "SOL" if t == "spot" else "USD"},
            "ayrim": {"net_yatirilan_usd": 226.0, "net_yatirilan_sol": 3.16, "islem_kari_usd": 3.0, "islem_kari_sol": 0.04,
                      "sol_etkisi_usd": 1.0, "sol_usd_bas": 71.4},
            "bugun": {"n": 2, "kazanan": 1, "pnl": 0.01, "acilan": 1}, "acik": acik, "kapali": kapali,
            "kural": {"giris": [], "cikis": []}, "seri_tum": [[0, 3.1], [1, 3.2]]}


def genel():
    d = {"n": 3, "kazanan": 2, "kz_usd": 1.2, "spot": 1.0, "kaldirac": 0.2}
    return {"toplam_usd": 478.0, "yatirilan_usd": 472.9, "degisim_usd": 5.1, "degisim_pct": 0.0108,
            "acik": {"spot": {"n": 2, "deger_usd": 20.8, "maliyet_usd": 18.4, "kz_usd": 2.4},
                     "kaldirac": {"n": 6, "teminat_usd": 40.2, "buyukluk_usd": 80.0, "kz_usd": -0.6}, "kz_usd": 1.8},
            "kapanan": {"spot": {"n": 11, "kazanan": 6, "kz_usd": 1.65}, "kaldirac": {"n": 20, "kazanan": 12, "kz_usd": 0.16},
                        "kz_usd": 1.81, "n": 31, "kazanan": 18},
            "sol": {"etki_usd": 1.45, "bas": 71.43, "simdi": 71.84, "birim": "SOL"}, "bugun": d, "hafta": d}


def kart_testleri():
    a = {"id": 1, "sembol": "CATE", "yon": "long", "pnl_usd": 1.5, "sonuc": 0.17, "yas": 3600,
         "h": {"yatirilan_usd": 9.2, "ic_usd": 10.7, "geri_usd": 0}}
    c = {"id": 2, "sembol": "JUP", "yon": "short", "pnl_usd": -0.2, "sonuc": -0.02, "sure": 5400, "neden": "trader kapattı",
         "h": {"yatirilan_usd": 11.0, "geri_usd": 10.8}}
    veri = {"ts": time.time(), "sol_usd": 71.8, "spot": taraf("spot", [a] * 2, [c] * 3),
            "kaldirac": taraf("kaldirac", [a] * 6, [c] * 3), "genel": genel()}
    im = Image.open(io.BytesIO(ciz_kart(veri)))
    w, h = im.size
    ok(w == 2560, f"pano yatay: 1280 px (2x 2560) genişlik ({w})")
    ok(w > h, f"pano enine (en {w} > boy {h})")
    eski = dict(veri)
    eski.pop("genel")
    im2 = Image.open(io.BytesIO(ciz_kart(eski)))
    ok(im2.size[0] == 1280, f"genel yoksa eski dikey kart ({im2.size})")


class Istek(SimpleNamespace):
    pass


def istek(host, method="GET", path="/api/durum", headers=None):
    return Istek(host=host, url=SimpleNamespace(port=8800), method=method, path=path, headers=headers or {})


async def ara(req):
    async def handler(_):
        return SimpleNamespace(status=200)
    return await SV._guvenlik(req, handler)


def uzak_testleri():
    ok(SV._uzak_host(istek("etre-pc.tail1234.ts.net")), "ts.net uzak sayılır")
    ok(not SV._uzak_host(istek("127.0.0.1:8800")), "yerel uzak değil")
    ok(not SV._uzak_host(istek("ts.net.kotu-site.com")), "sahte ts.net reddedilir")
    r = asyncio.run(ara(istek("etre-pc.tail1234.ts.net")))
    ok(r.status == 200, "uzaktan GET /api/durum açık")
    r = asyncio.run(ara(istek("etre-pc.tail1234.ts.net", "POST", "/api/cek", {SV.PANEL_BASLIK: "1"})))
    ok(r.status == 403, "uzaktan POST (para çekme) kapalı — panel başlığı olsa da")
    r = asyncio.run(ara(istek("etre-pc.tail1234.ts.net", "POST", "/api/ayar", {SV.PANEL_BASLIK: "1",
                                                                             "Origin": "https://etre-pc.tail1234.ts.net"})))
    ok(r.status == 403, "uzaktan ayar değişikliği kapalı")
    r = asyncio.run(ara(istek("kotu-site.com")))
    ok(r.status == 403, "yabancı host yine reddedilir")
    r = asyncio.run(ara(istek("127.0.0.1:8800", "POST", "/api/ayar", {SV.PANEL_BASLIK: "1"})))
    ok(r.status == 200, "yerel panel POST eskisi gibi çalışır")


def zincir_farki_testi():
    """Gerçek modda zincir nakdi defterden fazlaysa (kira iadesi) fark SOL etkisine değil 'zincir farkı'na yazılır."""
    import tempfile
    import test_v3_usdc_risk as T
    from etre2 import muhasebe as MH
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = T.M(td, {"genel.mod_spot": "gercek"})
        m.fiyat.sol = 100.0
        m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=3.0, usd=300.0, mod="gercek", notlar="t"))
        m.kasa.zincir_bakiye["spot"] = 3.0143            # 0,0143 SOL kira iadesi zincirde, defterde yok
        ay = MH.kasa_ayrimi(m, "spot")
        ok(abs(ay["zincir_farki_sol"] - 0.0143) < 1e-9, f"zincir farkı 0,0143 SOL ({ay.get('zincir_farki_sol')})")
        ok(abs(ay["sol_etkisi_usd"]) < 1e-6, f"SOL fiyatı değişmedi: SOL etkisi 0 ({ay['sol_etkisi_usd']:.4f})")
        ok(abs(ay["degisim_usd"] - (ay["islem_kari_usd"] + ay["sol_etkisi_usd"] + ay["zincir_farki_usd"])) < 1e-6,
           "değişim = işlem + SOL etkisi + zincir farkı")


def main():
    zincir_farki_testi()
    kart_testleri()
    uzak_testleri()
    print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
    return 1 if KALAN else 0


if __name__ == "__main__":
    sys.exit(main())
