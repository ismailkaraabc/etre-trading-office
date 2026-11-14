"""28 Eki: kaldıraç stop'u likidasyon mesafesinin içine kırpılır (INIT 3x/maks 3x likidasyonu)."""
from pathlib import Path
K = Path(__file__).resolve().parents[1] / "etre2"

def yama(yol, eski, yeni):
    p = K / yol
    s = p.read_text(encoding="utf-8")
    assert s.count(eski) == 1, (yol, eski[:60])
    p.write_text(s.replace(eski, yeni), encoding="utf-8")

yama("kurallar.py", """    ayna: bool = True
    maks_kaldirac: float = 5.0
""", """    ayna: bool = True
    maks_kaldirac: float = 5.0
    lik_pay: float = 0.70           # 28 Eki: stop en çok likidasyon mesafesinin bu payı (0 = kırpma yok)
""")
yama("kurallar.py", """                         maks_saat=k["maks_saat"], ayna=k["ayna_satis"], maks_kaldirac=k["maks_kaldirac"])
""", """                         maks_saat=k["maks_saat"], ayna=k["ayna_satis"], maks_kaldirac=k["maks_kaldirac"],
                         lik_pay=k["stop_lik_pct"] / 100)


def kaldirac_stop_kirp(K: KaldiracKural, kaldirac: float | None, maks_kaldirac: float | None) -> KaldiracKural:
    \"\"\"28 Eki: coin'in en yüksek kaldıracıyla açılan pozisyonda likidasyon teminatın ~%50 zararında (HL bakım
    teminatı = 1/(2·maks)) -> stop %50 hiç tetiklenmiyordu (INIT 3x/maks 3x: −%100, stop30 kolu −%33). Stop,
    likidasyon mesafesinin (r cinsinden 1 − bakım·kaldıraç) lik_pay katını geçemez.\"\"\"
    if K.lik_pay <= 0:
        return K
    mm = 1.0 / (2.0 * max(1.0, float(maks_kaldirac or 20)))
    tavan = K.lik_pay * (1.0 - mm * max(1.0, float(kaldirac or 1)))
    return replace(K, stop=tavan) if K.stop > tavan else K
""")
yama("kurallar.py", """        "ayna_saf": replace(K, stop=0.9, ana_r=99, zirve_kur=99, sureli_stop=(), sureli_kar=()),""",
     """        "ayna_saf": replace(K, stop=0.9, ana_r=99, zirve_kur=99, sureli_stop=(), sureli_kar=(), lik_pay=0.0),""")
yama("ayar.py", """        "stop_marj_pct": 50.0,
""", """        "stop_marj_pct": 50.0, "stop_lik_pct": 70.0,   # 28 Eki: stop likidasyon mesafesinin en çok %70'i
""")
yama("ayar.py", """    "kaldirac.stop_marj_pct": "Kaldıraç stop: pozisyon zararı teminatın %{stop_marj_pct}'ine ulaşırsa kapatılır.",""",
     """    "kaldirac.stop_marj_pct": "Kaldıraç stop: pozisyon zararı teminatın %{stop_marj_pct}'ine ulaşırsa kapatılır; likidasyona yakın pozisyonda (coin'in en yüksek kaldıracı) stop likidasyon mesafesinin %{stop_lik_pct}'inde tetiklenir.",""")
yama("kaldirac/masa.py", """            eylem = KR.kaldirac_adim(D, r_acik, (now - p["acilis_ts"]) / 3600, K, likide=bool(likide))""",
     """            Kp = KR.kaldirac_stop_kirp(K, p["kaldirac"], json.loads(p["durum_json"] or "{}").get("maks_lev"))
            eylem = KR.kaldirac_adim(D, r_acik, (now - p["acilis_ts"]) / 3600, Kp, likide=bool(likide))""")
yama("kaldirac/lab.py", """            mm = 1.0 / (2.0 * float((self.m.hl_meta.get(p["varlik"]) or {}).get("maks_kaldirac") or 20))""",
     """            maks_lev = float((self.m.hl_meta.get(p["varlik"]) or {}).get("maks_kaldirac") or 20)
            mm = 1.0 / (2.0 * maks_lev)""")
yama("kaldirac/lab.py", """                    KR.kaldirac_adim(D, r_acik * D.kalan, yas, kural, likide=likide)""",
     """                    KR.kaldirac_adim(D, r_acik * D.kalan, yas, KR.kaldirac_stop_kirp(kural, p["kaldirac"], maks_lev),
                                     likide=likide)""")
print("tamam")
