"""Analist kurulu: yüzdelik sıra, ağırlıklı puan, uyarlanır eşik, kapsama/sağlık, ileriye dönük değerlendirme, öneriler."""
import tempfile
import time
from pathlib import Path

from _ortak import check, bitir
from etre import analist
from etre.arsiv import Arsiv

d = tempfile.mkdtemp()
ar = Arsiv(Path(d) / "a.db")

pr = analist.yuzdelik({"a": 1, "b": 2, "c": 3, "d": 3})
check("yüzdelik: sıra [0,1], eşitler ortalama", pr["a"] == 0 and 0.3 < pr["b"] < 0.4 and abs(pr["c"] - pr["d"]) < 1e-9 and pr["c"] > 0.8)
check("yüzdelik: tek eleman 0.5 / boş {}", analist.yuzdelik({"x": 5}) == {"x": 0.5} and analist.yuzdelik({}) == {})
rho = analist.spearman([1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 5])
check("spearman pozitif, < 1", rho is not None and 0.5 < rho < 1)
check("spearman n<5 None", analist.spearman([1, 2], [1, 2]) is None)

sis = [analist.Sistem("S01", "a", "", 1, 3.0, True), analist.Sistem("S02", "b", "", -1, 1.0), analist.Sistem("S03", "bilgi", "", 0, 0.0),
       analist.Sistem("S04", "orta", "", 1, 1.0, orta_iyi=True)]
k = analist.Kurul("test", sis, ar, hedef_min=2, hedef_max=3, esik0=62, min_esik=55)
traders = [f"t{i}" for i in range(10)]
hes = {"S01": lambda: {t: i for i, t in enumerate(traders)},            # t9 en iyi
       "S02": lambda: {t: i for i, t in enumerate(traders)},            # küçük iyi -> t0 en iyi (zıt)
       "S03": lambda: {t: 1 for t in traders},
       "S04": lambda: {t: i for i, t in enumerate(traders)}}
res = k.hesapla(traders, hes)
check("her trader puan + karar", all("puan" in v and v["karar"] in ("aday", "izle", "çıkar", "veri yok") for v in res.values()))
check("S01 ağır: t9 > t0", res["t9"]["puan"] > res["t0"]["puan"])
check("bilgi sistemi puana girmez", "S03" not in res["t5"]["bilesenler"])
check("aday sayısı hedef_max'ı aşmaz", sum(1 for v in res.values() if v["karar"] == "aday") <= 3)
check("eşik yükseldi (çok iyi aday)", k.esik >= 62)
sag = k.saglik
check("sağlık: kapsama 1.0", all(v["kapsama"] == 1.0 for kk, v in sag.items()))
# eksik veri
hes2 = dict(hes)
hes2["S01"] = lambda: {t: (i if i < 5 else None) for i, t in enumerate(traders)}
res2 = k.hesapla(traders, hes2)
check("çekirdek yoksa 'veri yok'", res2["t9"]["karar"] == "veri yok" and res2["t4"]["karar"] != "veri yok")
check("kapsama 0.5 ölçüldü", abs(k.saglik["S01"]["kapsama"] - 0.5) < 1e-9)
# değerlendirme: 7 gün önceki anlık görüntüyü taklit et
now = time.time()
ar.xmany("INSERT INTO lab_sistem(ts, lab, kod, trader, deger) VALUES (?,?,?,?,?)", [(now - 7.2 * 86400, "test", "S01", t, i) for i, t in enumerate(traders)] +
         [(now - 7.2 * 86400, "test", "S02", t, i) for i, t in enumerate(traders)] + [(now - 7.2 * 86400, "test", "S04", t, (i - 5) ** 2) for i, t in enumerate(traders)])
k2 = analist.Kurul("test", sis, ar, hedef_min=2, hedef_max=3)
deg = k2.degerlendir(lambda t0, t1: {t: i * 0.01 for i, t in enumerate(traders)} | {"t0": 0.0})
by = {x["kod"]: x for x in deg}
check("S01 işe yarıyor (doğru yön)", by["S01"]["durum"] == "belirsiz" or by["S01"]["durum"] == "işe yarıyor")
on = k2.oneriler("test.sistem_agirlik")
check("öneriler listesi (ters/iyi) üretilebilir", isinstance(on, list))
# n < 12 -> belirsiz
k3 = analist.Kurul("test", sis, ar)
deg3 = k3.degerlendir(lambda t0, t1: {"t0": 0.1, "t1": 0.2, "t2": 0.3, "t3": 0.4, "t4": 0.5})
check("az örnek -> belirsiz", all(x["durum"] == "belirsiz" for x in deg3))
check("analist durumları 4 satır", len(k.analist_durumlari()) == 4 and k.analist_durumlari()[0]["kod"] == "S01")
oz = k.ozet()
check("özet alanları", {"esik", "aday", "izle", "cikar", "veri_yok", "ise_yarayan", "ters", "zayif_kapsama", "n"} <= set(oz))
check("Lab1 20 sistem / Lab2 20 sistem", len(analist.LAB1_SISTEMLER) == 20 and len(analist.LAB2_SISTEMLER) == 20)
check("kodlar benzersiz", len({s.kod for s in analist.LAB1_SISTEMLER}) == 20 and len({s.kod for s in analist.LAB2_SISTEMLER}) == 20)
ar.close()
# ---- gerçek zarar freni (16 Ekim)
check("fren: 5 işlem ort -21% toplam eksi -> fren", analist.gercek_fren(5, -0.055, -0.21, 2) is not None)
check("fren: 2 işlem hiç kazanan yok -27% -> fren", analist.gercek_fren(2, -0.03, -0.27, 0) is not None)
check("fren: 2 işlem, 1 kazanan, -20% -> fren yok (n<3)", analist.gercek_fren(2, -0.02, -0.20, 1) is None)
check("fren: 7 işlem ort -5% -> fren yok (eşik -10)", analist.gercek_fren(7, -0.032, -0.053, 2) is None)
check("fren: 6 işlem ort +3% toplam eksi -> fren yok", analist.gercek_fren(6, -0.015, 0.032, 2) is None)
check("fren: veri yok -> None", analist.gercek_fren(0, 0.0, None, 0) is None)
check("fren: eşikler ayarlanabilir", analist.gercek_fren(7, -0.032, -0.053, 2, ort_esik=-0.05) is not None)


class _DB:
    def __init__(self, rows):
        self.rows = rows

    def q(self, sql, args=()):
        return self.rows


_rows = [{"ra": 0.02 + (i % 3) * 0.01, "rb": 0.0, "d": 20000 + i % 3} for i in range(60)]
kc = analist.kol_karsilastir(_DB(_rows), "cl2", "cl_split", 14)
check("kol karşılaştırma: n, fark > 0, 3 gün artı", kc and kc["n"] == 60 and kc["fark"] > 0.02 and kc["gun_n"] == 3 and kc["gun_pos"] == 3)
check("kol karşılaştırma: az veri -> None", analist.kol_karsilastir(_DB(_rows[:10]), "cl2", "cl_split") is None)
# 16 Ekim: büzülme - tek işlemlik +%100 havuza çekilir, 300 işlemlik değer neredeyse aynı kalır
check("büzülme n=1", abs(analist.buzul(1, 1.0, 0.0, 10) - 1 / 11) < 1e-9)
check("büzülme n=300", abs(analist.buzul(300, 0.05, 0.0, 10) - 0.05 * 300 / 310) < 1e-9)
check("büzülme veri yok", analist.buzul(0, 0.5, 0.0, 10) is None)
bitir()
