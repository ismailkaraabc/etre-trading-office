"""21 Kas: dış göz (Gemini) incelemesinden doğrulanan düzeltmeler + dis_goz paketi güvenliği. Ağ yok.
Çalıştırma: .venv/Scripts/python.exe -X utf8 tests/test_21kas_dis_goz.py"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as N

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

from etre2.risk import Risk  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


# risk düşüşü: spot hesap birimiyle (SOL), kaldıraç $
sorgu = []


def val(q, a=()):
    sorgu.append(q)
    return 3.2 if "MAX(deger)" in q else 240.0


ozet = {"spot": {"toplam": 3.1, "toplam_usd": 200.0}, "kaldirac": {"toplam": 250.0, "toplam_usd": 250.0}}
m = N(kasa=N(mod=lambda t: "gercek", ozet=lambda t: ozet[t]), db=N(meta=lambda k, v=None: 0, val=val, q=lambda q, a=(): []))   # 28 Kas: düşüş kasa akışlarını da okur (burada akış yok)
r = N(m=m)
d = Risk._dusus(r, "spot")
ok(abs(d - (1 - 3.1 / 3.2)) < 1e-9 and "MAX(deger)" in sorgu[-1], f"spot düşüşü SOL ile (%{d * 100:.1f}, $ ile %16,7 olurdu)")
d = Risk._dusus(r, "kaldirac")
ok("MAX(deger_usd)" in sorgu[-1] and d == 0.0, "kaldıraç düşüşü $ ile")

bk = (KOK / "etre2" / "bekci.py").read_text(encoding="utf-8")
ok('ayarla({"kaldirac.secim_ana": False}' not in bk, "bekçi seçimli kopyayı hiçbir zaman kapatmaz")
ok("kalabalık &lt;" in bk and "_h(x) for x in k[\"sorun\"]" in bk, "bekçi Telegram metninde ham '<' yok")

import deney  # noqa: E402
D = {d["ad"]: d for d in deney.DENEYLER}
ok(D["bant_ust_3_10"].get("pasif") and D["kal_net_siniri"]["kol"] == "canli", "deney: bant_ust pasif, kal_net_siniri canlı kol")
ok(all(x["durum"] == "PASİF" for x in deney.degerlendir() if x["ad"] == "bant_ust_3_10") if (KOK / "veri" / "etre2.db").exists() else True,
   "deney değerlendirmesi PASİF yazar")

import dis_goz  # noqa: E402
ok(dis_goz.KOD_KLASOR == ("etre2", "araclar", "tests"), "Gemini çalışma alanı yalnız kod klasörleri")
src = (KOK / "araclar" / "dis_goz.py").read_text(encoding="utf-8")
ok('"--sandbox"' in src and "--dangerously-skip-permissions" not in src.split('"""', 2)[2], "agy sandbox, izin atlama yok")
ok(not any((KOK / k / "settings.json").exists() for k in dis_goz.KOD_KLASOR), "kod klasörlerinde settings.json yok")
ok("</?(b|i|u|s|code|pre)>" in src and "html.unescape" in src, "paket metni yalnız bilinen etiketleri siler")

# canli kolu: 5x gölge / coin maks 5x -> fiyat stopu %10 (likidasyon kırpması yok); ana kol kırpılır
from etre2 import kurallar as KR  # noqa: E402
from etre2.kaldirac.lab import KaldiracLab  # noqa: E402
kal = N(m=N(ayar=N(get=lambda k: 10.0 if k == "kaldirac.secim_stop_fiyat_pct" else 48)))
kol = KR.kaldirac_kollar(KR.KaldiracKural(), 48)
kc = KaldiracLab._kural(kal, "canli", kol["canli"], 5, 5)
ok(abs(kc.stop - 0.5) < 1e-9 and kc.lik_pay == 0.0, f"canli: 5x/maks5 stop r 0,5 = fiyat %10 ({kc.stop})")
D = KR.Durum(zirve=0.0)
KR.kaldirac_adim(D, -0.40, 1, kc)
ok(not D.bitti, "canli: fiyat −%8 açık kalır (önce ~%7'de stop oluyordu)")
KR.kaldirac_adim(D, -0.55, 2, kc)
ok(D.bitti and D.neden == "stop", "canli: fiyat −%11 stop")
src = (KOK / "etre2" / "kaldirac" / "lab.py").read_text(encoding="utf-8")
ok('likide=likide and not k.startswith("canli")' in src and 'float(e.get("gec_ust") or 0)' in src, "canli likidasyon dışı + gecikmede gec_ust")
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
