"""v3 (14 Kas) gösterim katmanı: spot kasası USDC tutulurken kart, bülten ve Telegram metinleri " SOL" yazmaz, SOL fiyat
etkisi hücresi / satırı çıkmaz; SOL kasada eski çıktı aynen kalır. Ayrıca: kaldıraç açılışında sabit "tavan 5x" yok,
duyuru başlangıç tutarını ayardan alır, komut döngüsü görevinin referansı tutulur, /kasa sonuna m.risk satırları eklenir.
Çalıştırma: .venv\\Scripts\\python.exe -X utf8 tests\\test_v3_birim_gosterim.py"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.gorsel import kart as KART  # noqa: E402
from etre2.gorsel.bilanco import Kagit  # noqa: E402
from etre2.gorsel.bulten import _satirlar, ciz_bulten  # noqa: E402
from etre2.kasa import Kasa  # noqa: E402
from etre2.telegram import bot as BOT  # noqa: E402
from etre2.telegram import metin as MT  # noqa: E402
from etre2.trader import Kayit  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def png(b):
    return isinstance(b, (bytes, bytearray)) and b[:4] == b"\x89PNG"


# ---------------------------------------------------------------- kart: çizilen bütün yazılar yakalanır
YAZILAN: list[str] = []
_yazi = Kagit.yazi


def _yakala(self, x, y, metin, *a, **k):
    YAZILAN.append(str(metin))
    return _yazi(self, x, y, metin, *a, **k)


Kagit.yazi = _yakala


def taraf(t, birim, acik, kapali):
    usdc = birim == "USDC"
    kasa = {"toplam_usd": 204.0, "toplam": 204.0, "kar_zarar_pct": 0.02, "nakit": 150.0, "acik_deger": 54.0, "birim": birim,
            "sol_usd": 1.0, "sol_fiyat": 80.0} if (usdc or t != "spot") else \
        {"toplam_usd": 160.0, "toplam": 2.0, "kar_zarar_pct": -0.01, "nakit": 1.5, "acik_deger": 0.5, "birim": "SOL",
         "sol_usd": 80.0, "sol_fiyat": 80.0}
    ayrim = {"birim": birim, "net_yatirilan_usd": 200.0, "net_yatirilan_sol": 200.0, "islem_kari_usd": 4.0, "islem_kari_sol": 4.0,
             "sol_etkisi_usd": 0.0, "sol_usd_bas": 1.0} if (usdc or t != "spot") else \
        {"birim": "SOL", "net_yatirilan_usd": 190.0, "net_yatirilan_sol": 2.0, "islem_kari_usd": -3.0, "islem_kari_sol": -0.03,
         "sol_etkisi_usd": -27.0, "sol_usd_bas": 95.0}
    return {"taraf": t, "mod": "sim", "durdur": False, "sol_usd": kasa["sol_usd"], "kasa": kasa, "ayrim": ayrim,
            "bugun": {"n": 2, "kazanan": 1, "pnl": 1.5 if usdc else 0.01, "acilan": 1}, "acik": acik, "kapali": kapali,
            "kural": {"giris": [], "cikis": []}, "seri_tum": [[0, kasa["toplam"] * 0.98], [1, kasa["toplam"]]]}


a = {"id": 1, "sembol": "BONK", "yon": "long", "pnl_usd": 0.4, "sonuc": 0.03, "yas": 3600, "x": 1.03,
     "h": {"yatirilan_usd": 13.0, "ic_usd": 13.4, "geri_usd": 0, "birim": "USDC"}}
c = {"id": 2, "sembol": "WIF", "yon": "short", "pnl_usd": -0.8, "sonuc": -0.06, "sure": 5400, "neden": "trader sattı",
     "h": {"yatirilan_usd": 13.0, "geri_usd": 12.2, "birim": "USDC"}}


def veri(birim):
    return {"ts": time.time(), "sol_usd": 80.0, "spot": taraf("spot", birim, [a], [c]), "kaldirac": taraf("kaldirac", "USD", [a], [c])}


gun = {"spot": {"n": 1, "kazanan": 0, "pnl_usd": -0.8, "en_iyi": [c], "en_kotu": []},
       "kaldirac": {"n": 0, "kazanan": 0, "pnl_usd": 0, "en_iyi": [], "en_kotu": []}}
YAZILAN.clear()
ok(png(KART.ciz_kart(veri("USDC"))) and png(KART.ciz_kart(veri("USDC"), "gün sonu özeti", gun)), "USDC: durum ve gün sonu kartı PNG")
ok(not any("SOL" in s for s in YAZILAN), f"USDC kartında SOL yazısı yok ({[s for s in YAZILAN if 'SOL' in s][:3]})")
ok("Nakit" in YAZILAN and "SOL etkisi" not in YAZILAN, "USDC kartında 4. hücre nakit (SOL etkisi hücresi yok)")
# bugün: 1,5 USDC + 0,01 $ = +1,51 $ (SOL fiyatıyla çarpılsaydı +120,01 olurdu)
ok("+1,51" in YAZILAN and "+120,01" not in YAZILAN, "USDC kartında bugünkü K/Z SOL fiyatıyla çarpılmaz")
YAZILAN.clear()
ok(png(KART.ciz_kart(veri("SOL"))), "SOL: durum kartı PNG")
ok("SOL etkisi" in YAZILAN and any(s.endswith(" SOL") for s in YAZILAN) and any("· SOL 80,00 ·" in s for s in YAZILAN),
   "SOL kartı eskisi gibi (SOL etkisi hücresi, SOL etiketleri, başlıkta SOL fiyatı)")
eski = veri("SOL")
for t in ("spot", "kaldirac"):                      # birim anahtarı hiç olmayan eski veri -> SOL sayılır
    eski[t]["kasa"].pop("birim"), eski[t]["ayrim"].pop("birim")
YAZILAN.clear()
ok(png(KART.ciz_kart(eski)) and "SOL etkisi" in YAZILAN, "birim anahtarı yoksa SOL sayılır")
Kagit.yazi = _yazi

# ---------------------------------------------------------------- bülten
H = {"yatirilan_usd": 13.0, "geri_usd": 14.2, "kz_usd": 1.2, "kz_sol": 1.2, "ucret_sol": 0.08, "kira_sol": 0.16}


def olay(tur, birim, **ek):
    v = {"sembol": "bonk", "usd": 13.0, "sol": 13.0, "fiyat": 1.0, "kasa_pct": 8, "ucret": 0.08, "kira": 0.16, "pnl_usd": 1.2,
         "pnl_sol": 1.2, "sonuc": 0.09, "neden": "stop", "oran": 0.5, "gelen_usd": 7.0, "gelen_sol": 7.0, "x": 1.5, "trader": "ali",
         "mint": "M" * 44, "h": dict(H, birim=birim or "SOL"), **ek}
    if birim:
        v["birim"] = birim
    return {"tur": tur, "taraf": "spot", "veri": json.dumps(v), "_kural": {"stop": 0.3, "ana_x": 1.5, "merdiven": [3, 6], "spot_saat": 48}}


def alan_metni(k):
    return " | ".join(f"{e}: {d}" for e, d, _ in k["alanlar"]) + " | " + k["aciklama"] + " | " + k["sag"]


for tur in ("acilis", "kapanis", "kismi"):
    u, s = _satirlar(olay(tur, "USDC"), None), _satirlar(olay(tur, "SOL"), None)
    ok("SOL" not in alan_metni(u), f"USDC bülten {tur}: SOL yazısı yok ({alan_metni(u)[:80]})")
    if tur != "kismi":
        ok(" SOL" in alan_metni(s), f"SOL bülten {tur}: SOL etiketleri duruyor")
u = dict(_satirlar(olay("acilis", "USDC"), None)["alanlar"] and [(e, d) for e, d, _ in _satirlar(olay("acilis", "USDC"), None)["alanlar"]])
ok(u["Yatırılan"] == "$13,00" and u["Ücret"] == "$0,080" and u["Kira"] == "$0,160 · iade", f"USDC alım: tutar, ücret ve kira $ ({u})")
s = dict((e, d) for e, d, _ in _satirlar(olay("acilis", None), None)["alanlar"])
ok(s["Yatırılan"] == "$13,00 · 13,0000 SOL" and s["Ücret"] == "0,08000 SOL", "birimsiz eski olay SOL sayılır, eski biçim aynen")
ok(png(ciz_bulten([olay("acilis", "USDC"), olay("kapanis", "USDC"), olay("kismi", "USDC")], None, "3 olay")), "USDC bülteni PNG")

# ---------------------------------------------------------------- Telegram metinleri
for tur in ("acilis", "kapanis", "kismi"):
    mt = MT.olay_metni(olay(tur, "USDC"), None)
    ok(mt and "SOL" not in mt, f"USDC metin {tur}: SOL yazısı yok")
ok("(13,0000 SOL)" in MT.olay_metni(olay("acilis", "SOL"), None) and "SOL" in MT.olay_metni(olay("kapanis", None), None),
   "SOL metinleri eskisi gibi")
vk = json.loads(olay("kapanis", "USDC")["veri"])
vk.pop("h")
vk.update(maliyet_sol=13.0, toplam_gelen=14.2)
ok("SOL" not in MT.spot_kapanis(vk) and "$13,00" in MT.spot_kapanis(vk), "USDC kapanış (h'siz eski yol) $ yazar")
kal = {"sembol": "ETH", "yon": "long", "kaldirac": 2, "teminat": 20, "trader": "veli", "trader_kaldirac": 10, "fiyat": 2000,
       "trader_fiyat": 2001, "bant_fark": 0.001, "notional": 40, "likidasyon": 1100, "ucret": 0.02}
ok("tavan" not in MT.kal_acilis(kal) and "kendi kaldıracı 10x)" in MT.kal_acilis(kal), "kaldıraç açılışında sabit tavan yok")
ok("tavan 4x" in MT.kal_acilis(dict(kal, kaldirac_tavan=4)), "tavan yalnız olay verisinde varsa yazılır")

# ---------------------------------------------------------------- bot: /kasa, duyuru, görev referansı, risk satırları
ok("2 SOL" not in BOT.DUYURU and "oda" not in BOT.DUYURU and "v1" not in BOT.DUYURU, "duyuruda eski sabit metin yok")
ok(not any("SOL fiyat etkisi" in a_ for _, a_ in BOT.KOMUTLAR), "/kasa açıklaması SOL etkisine atıf yapmıyor")


class F:
    def sol_usd_hizli(self):
        return 80.0


class Risk:
    def __init__(self, hata=False):
        self.hata = hata

    def ozet_satirlari(self):
        if self.hata:
            raise RuntimeError("bozuk")
        return ["<b>Kanıt</b> · spot n=12 güven aralığı [−%1; +%4]", "Fren: açık"]


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        for birim in ("USDC", "SOL"):
            A = Ayar(Path(td) / f"s_{birim}.json")
            A.ayarla({"spot.birim": birim, "genel.baslangic_usd": 200.0}, "test")
            db = DB(Path(td) / f"t_{birim}.db", SEMA)
            ks = Kasa(A, db, F())
            for t in ("spot", "kaldirac"):
                ks.baslat(t)
            m = type("M", (), {"ayar": A, "db": db, "kasa": ks, "kayit": Kayit(db)})()
            h = BOT.Haberci.__new__(BOT.Haberci)
            h.m = m
            km = h._kasa_metni()
            if birim == "USDC":
                ok("SOL" not in km and "Spot</b> (sim, USDC): $200,00" in km, f"USDC /kasa: SOL yok, spot $ ({km!r})")
                ok("SOL" not in h._taraf_metni("spot") and "Spot · USDC" in h._taraf_metni("spot"), "USDC /spot: SOL yok")
                ok("her masa $200 ile" in h.duyuru_metni() and "spot USDC" in h.duyuru_metni(), "duyuru başlangıcı ayardan")
            else:
                ok("(2,5000 SOL)" in km and "SOL fiyatı" in km and km.rstrip().endswith("SOL"), f"SOL /kasa eskisi gibi ({km!r})")
                ok("(2,500 SOL)" in h._taraf_metni("spot"), "SOL /spot eskisi gibi")
                ok(h._risk_satirlari() == [] and "Kanıt" not in km, "m.risk yoksa risk satırı yok")
                m.risk = Risk()
                ok(h._kasa_metni().endswith("Fren: açık") and "<b>Kanıt</b>" in h._kasa_metni(), "/kasa sonunda risk satırları")
                m.risk = Risk(hata=True)
                logging.disable(logging.CRITICAL)           # beklenen hata kaydı çıktıyı kirletmesin
                ok(h._kasa_metni() == km, "risk özeti hata verirse /kasa yine çalışır (satır eklenmez)")
                logging.disable(logging.NOTSET)

                # komut döngüsü görevi: referans kümede, bitince düşer
                async def kisa():
                    await asyncio.sleep(0)
                g = h._gorev(kisa())
                ok(g in h._gorevler, "görev referansı kümede tutulur")
                await g
                await asyncio.sleep(0)
                ok(g not in h._gorevler, "biten görev kümeden düşer")
            db.kapat()


asyncio.run(main())
src = (KOK / "etre2" / "telegram" / "bot.py").read_text(encoding="utf-8")
ok("asyncio.create_task(self._komut_dongu())" not in src and "self._gorev(self._komut_dongu())" in src, "komut döngüsü referanslı başlatılır")

# ---------------------------------------------------------------- panel betikleri: birim veriden, sözdizimi
web = KOK / "etre2" / "web"
js = {n: (web / n).read_text(encoding="utf-8") for n in ("canli.js", "terminal.js", "odalar.js", "ortak.js")}
ok("k.birim" in js["canli.js"] and "S.kasa.birim" in js["terminal.js"] and "h.birim" in js["terminal.js"]
   and ".birim" in js["odalar.js"], "panel betikleri birimi veriden alır")
ok("spot kasası ${E(S.kasa.birim)} tutulur" in js["terminal.js"], "terminal dip notu birime göre")
node = shutil.which("node")
if node:
    for n in js:
        r = subprocess.run([node, "--check", str(web / n)], capture_output=True, text=True)
        ok(r.returncode == 0, f"{n} sözdizimi ({r.stderr.strip()[:120]})")

print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
