"""ANALİST KURULU: her laboratuvarda 20 analist = 20 veri sistemi. Her sistem trader başına bir değer üretir; kurul bu
değerleri yüzdelik sıraya çevirip ağırlıklarla birleştirir (puan 0-100), uyarlanır eşikle aday / izle / çıkar der,
kapsama (sağlık) ölçer ve toplantıda her sistemin "işe yarayıp yaramadığını" ileriye dönük sonuçla (sıra korelasyonu) sınar.

Kalibrasyon: hedef kadro bandı (hedef_min..hedef_max). Aday sayısı bandın üstündeyse eşik yükselir (en iyi hedef_max),
altındaysa (ve yeterli veri varsa) düşer; hiç trader seçilmeyecek kadar sert ya da herkesi alacak kadar yumuşak olmaz.
Değerlendirme: lab_sistem tablosunda günlük anlık görüntü (ts, lab, kod, trader, değer); 7 gün önceki değer ile sonraki
7 günün gerçekleşen sonucu (ileriye dönük) karşılaştırılır -> rho; |rho| ≥ 0.15 ve n ≥ 12 ise 'işe yarıyor' (yön doğruysa)
ya da 'ters' (yön yanlışsa; ağırlığı sıfırlanması önerilir), aksi 'belirsiz'.
"""
from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from typing import Callable

SCHEMA = """
CREATE TABLE IF NOT EXISTS lab_sistem (ts REAL, lab TEXT, kod TEXT, trader TEXT, deger REAL);
CREATE INDEX IF NOT EXISTS idx_lab_sistem ON lab_sistem(lab, kod, ts);
CREATE TABLE IF NOT EXISTS lab_sonuc (ts REAL, lab TEXT, trader TEXT, sonuc REAL);
CREATE INDEX IF NOT EXISTS idx_lab_sonuc ON lab_sonuc(lab, ts);
"""


@dataclass
class Sistem:
    kod: str
    ad: str
    aciklama: str
    yon: int = 1                  # +1 büyük iyi, -1 küçük iyi, 0 bilgi (puana girmez)
    agirlik: float = 1.0
    cekirdek: bool = False        # çekirdek sistemlerden en az biri yoksa "veri yok"
    orta_iyi: bool = False        # orta değer iyi (uçlar kötü): |yüzdelik - 0.5| cezası
    degerler: dict = field(default_factory=dict)      # trader -> değer (son hesap)


def yuzdelik(vals: dict) -> dict:
    """trader -> [0,1] yüzdelik sıra (eşitler ortalama)."""
    items = [(k, v) for k, v in vals.items() if v is not None and not (isinstance(v, float) and math.isnan(v))]
    n = len(items)
    if n == 0:
        return {}
    if n == 1:
        return {items[0][0]: 0.5}
    items.sort(key=lambda kv: kv[1])
    out = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][1] == items[i][1]:
            j += 1
        r = (i + j) / 2
        for k in range(i, j + 1):
            out[items[k][0]] = r / (n - 1)
        i = j + 1
    return out


def spearman(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 5:
        return None

    def rank(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r

    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None


class Kurul:
    """Bir laboratuvarın analist kurulu."""

    def __init__(self, lab: str, sistemler: list[Sistem], arsiv, agirlik_cfg: dict | None = None,
                 hedef_min: int = 6, hedef_max: int = 16, esik0: float = 62.0, min_esik: float = 55.0):
        self.lab = lab
        self.sistemler = sistemler
        self.ar = arsiv
        self.ar.executescript(SCHEMA) if hasattr(self.ar, "executescript") else None
        for s in SCHEMA.strip().split(";"):
            if s.strip():
                try:
                    self.ar.x(s.strip())
                except Exception:  # noqa: BLE001
                    pass
        self.agirlik_cfg = dict(agirlik_cfg or {})
        self.hedef_min, self.hedef_max, self.esik0, self.min_esik = hedef_min, hedef_max, esik0, min_esik
        self.esik = esik0
        self.puanlar: dict = {}
        self.kararlar: dict = {}
        self.saglik: dict = {}
        self.degerlendirme: list[dict] = []
        self.son_hesap = 0.0
        self._son_gun_kayit = ""

    def agirlik(self, s: Sistem) -> float:
        return float(self.agirlik_cfg.get(s.kod, s.agirlik))

    # ---------------------------------------------------------------- hesap
    def hesapla(self, traders: list[str], hesaplayicilar: dict[str, Callable[[], dict]], odadakiler: set | None = None) -> dict:
        """hesaplayicilar: kod -> fn() -> {trader: değer}. Dönüş: {trader: {puan, karar, bilesenler, eksik}}."""
        now = time.time()
        odadakiler = odadakiler or set()
        for s in self.sistemler:
            fn = hesaplayicilar.get(s.kod)
            try:
                s.degerler = dict(fn()) if fn else {}
            except Exception as e:  # noqa: BLE001
                s.degerler = {}
                self.saglik[s.kod] = {"kapsama": 0.0, "n": 0, "hata": f"{type(e).__name__}: {str(e)[:80]}"}
        n_tr = max(1, len(traders))
        pr = {s.kod: yuzdelik({t: s.degerler.get(t) for t in traders}) for s in self.sistemler}
        for s in self.sistemler:
            n = sum(1 for t in traders if s.degerler.get(t) is not None)
            self.saglik[s.kod] = {"kapsama": n / n_tr, "n": n, "yon": s.yon, "agirlik": self.agirlik(s),
                                  "durum": next((d["durum"] for d in self.degerlendirme if d["kod"] == s.kod), "belirsiz"),
                                  "rho": next((d["rho"] for d in self.degerlendirme if d["kod"] == s.kod), None)}
        out = {}
        for t in traders:
            num, den, bil, eksik = 0.0, 0.0, {}, []
            cekirdek_var = False
            for s in self.sistemler:
                w = self.agirlik(s)
                if s.yon == 0 or w == 0:
                    continue
                p = pr[s.kod].get(t)
                if p is None:
                    eksik.append(s.kod)
                    den += w * 0.5         # eksik veri puanı 50'ye çeker (yarım ağırlık)
                    continue
                if s.cekirdek:
                    cekirdek_var = True
                z = (0.5 - abs(p - 0.5)) * 2 - 0.5 if s.orta_iyi else (p - 0.5) * 2
                z *= s.yon
                num += w * z
                den += w
                bil[s.kod] = round(p, 3)
            puan = 50.0 + 50.0 * (num / den if den else 0.0)
            puan = max(0.0, min(100.0, puan))
            out[t] = {"puan": round(puan, 1), "bilesenler": bil, "eksik": eksik, "cekirdek": cekirdek_var}
        # uyarlanır eşik (odada olmayanlar arasında aday sayısı banda otursun)
        gecerli = sorted((v["puan"] for t, v in out.items() if v["cekirdek"]), reverse=True)
        esik = self.esik0
        if len(gecerli) > self.hedef_max and gecerli[self.hedef_max - 1] > esik:
            esik = gecerli[self.hedef_max - 1]
        elif len(gecerli) >= self.hedef_min and gecerli[self.hedef_min - 1] < esik:
            esik = max(self.min_esik, gecerli[self.hedef_min - 1])
        self.esik = round(esik, 1)
        for t, v in out.items():
            if not v["cekirdek"]:
                v["karar"] = "veri yok"
            elif v["puan"] >= self.esik:
                v["karar"] = "aday"
            elif v["puan"] < 45:
                v["karar"] = "çıkar"
            else:
                v["karar"] = "izle"
        self.puanlar = {t: v["puan"] for t, v in out.items()}
        self.kararlar = {t: v["karar"] for t, v in out.items()}
        self.son_hesap = now
        gun = time.strftime("%Y-%m-%d")
        if gun != self._son_gun_kayit:
            self._son_gun_kayit = gun
            rows = [(now, self.lab, s.kod, str(t), float(v)) for s in self.sistemler for t, v in s.degerler.items() if v is not None]
            if rows:
                self.ar.xmany("INSERT INTO lab_sistem(ts, lab, kod, trader, deger) VALUES (?,?,?,?,?)", rows)
        return out

    # ---------------------------------------------------------------- değerlendirme (toplantı)
    def sonuc_kaydet(self, sonuclar: dict):
        """Gerçekleşen sonuç (trader -> ileriye dönük getiri) günlük kaydı."""
        now = time.time()
        rows = [(now, self.lab, str(t), float(v)) for t, v in sonuclar.items() if v is not None]
        if rows:
            self.ar.xmany("INSERT INTO lab_sonuc(ts, lab, trader, sonuc) VALUES (?,?,?,?)", rows)

    def degerlendir(self, sonuc_fn: Callable[[float, float], dict], pencere_gun: int = 7) -> list[dict]:
        """Her sistem: pencere_gun önceki değer vs o günden bugüne sonuç. sonuc_fn(t0, t1) -> {trader: sonuç}."""
        now = time.time()
        t0 = now - pencere_gun * 86400
        r = self.ar.one("SELECT ts FROM lab_sistem WHERE lab=? AND ts<=? ORDER BY ts DESC LIMIT 1", (self.lab, t0 + 43200))
        out = []
        if not r:
            self.degerlendirme = [{"kod": s.kod, "ad": s.ad, "durum": "belirsiz", "rho": None, "n": 0, "not": "geçmiş anlık görüntü yok (7 gün)"}
                                  for s in self.sistemler]
            return self.degerlendirme
        ts0 = float(r["ts"])
        sonuc = sonuc_fn(ts0, now) or {}
        for s in self.sistemler:
            rows = self.ar.q("SELECT trader, deger FROM lab_sistem WHERE lab=? AND kod=? AND ts=?", (self.lab, s.kod, ts0))
            xs, ys = [], []
            for row in rows:
                y = sonuc.get(row["trader"])
                if y is None:
                    continue
                xs.append(float(row["deger"]) * (s.yon if s.yon else 1))
                ys.append(float(y))
            rho = spearman(xs, ys)
            n = len(xs)
            if rho is None or n < 12:
                durum, nt = "belirsiz", f"n {n}"
            elif rho >= 0.15:
                durum, nt = "işe yarıyor", f"rho {rho:+.2f} n {n}"
            elif rho <= -0.15:
                durum, nt = "ters", f"rho {rho:+.2f} n {n} (yön yanlış)"
            else:
                durum, nt = "zayıf", f"rho {rho:+.2f} n {n}"
            out.append({"kod": s.kod, "ad": s.ad, "durum": durum, "rho": rho, "n": n, "not": nt, "agirlik": self.agirlik(s), "yon": s.yon})
        self.degerlendirme = out
        return out

    def oneriler(self, ayar_anahtari: str) -> list[dict]:
        """Toplantı önerileri: ters sistemin ağırlığı 0, işe yarayan güçlü sistemin ağırlığı artırılır (Etre ayarı)."""
        out = []
        for d in self.degerlendirme:
            if d["durum"] == "ters" and d["agirlik"] > 0 and d["yon"] != 0:
                out.append({"baslik": f"{self.lab}: {d['kod']} ağırlığı sıfırlansın", "metin":
                            f"{d['ad']}: ileriye dönük sonuçla ters korelasyon ({d['not']}). Ağırlık {d['agirlik']:g} → 0 (Etre ayarı; toplantıda karar).",
                            "uygula": {"tur": "etre_ayar", "patch": {ayar_anahtari: {d["kod"]: 0}}}})
            elif d["durum"] == "işe yarıyor" and (d["rho"] or 0) >= 0.3 and d["agirlik"] < 3 and d["yon"] != 0:
                out.append({"baslik": f"{self.lab}: {d['kod']} ağırlığı artırılsın", "metin":
                            f"{d['ad']}: güçlü ileriye dönük ilişki ({d['not']}). Ağırlık {d['agirlik']:g} → {min(3.0, d['agirlik'] + 1):g} (Etre ayarı).",
                            "uygula": {"tur": "etre_ayar", "patch": {ayar_anahtari: {d["kod"]: min(3.0, d["agirlik"] + 1)}}}})
        return out[:4]

    def ozet(self) -> dict:
        iyi = [d["kod"] for d in self.degerlendirme if d["durum"] == "işe yarıyor"]
        ters = [d["kod"] for d in self.degerlendirme if d["durum"] == "ters"]
        zayif = [k for k, v in self.saglik.items() if v.get("kapsama", 1) < 0.5]
        return {"esik": self.esik, "aday": sum(1 for k in self.kararlar.values() if k == "aday"), "izle": sum(1 for k in self.kararlar.values() if k == "izle"),
                "cikar": sum(1 for k in self.kararlar.values() if k == "çıkar"), "veri_yok": sum(1 for k in self.kararlar.values() if k == "veri yok"),
                "ise_yarayan": iyi, "ters": ters, "zayif_kapsama": zayif, "n": len(self.puanlar)}

    def analist_durumlari(self) -> list[dict]:
        """Panel / sahne: her analist (sistem) için etiket, kapsama, durum, nokta rengi."""
        out = []
        for i, s in enumerate(self.sistemler):
            h = self.saglik.get(s.kod) or {}
            kap = h.get("kapsama", 0)
            dur = h.get("durum", "belirsiz")
            dot = "g" if dur == "işe yarıyor" else "r" if dur == "ters" or kap < 0.3 else "y" if kap < 0.7 else None
            out.append({"i": i, "kod": s.kod, "ad": s.ad, "kapsama": round(kap, 2), "durum": dur, "rho": h.get("rho"), "agirlik": self.agirlik(s), "dot": dot,
                        "n": h.get("n", 0)})
        return out


def json_dict(v) -> dict:
    if isinstance(v, dict):
        return v
    try:
        return json.loads(v or "{}")
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------- LAB 1 sistemleri (Solana)
LAB1_SISTEMLER = [
    Sistem("S01", "İkiz ortalama", "canlı kuralın lab eşi: işlem başı ortalama getiri", 1, 3.0, True),
    Sistem("S02", "İkiz işlem sayısı", "ikiz kolunda sonuç sayısı (güven)", 1, 1.0),
    Sistem("S03", "İkiz en iyi hariç", "tek şanslı işlem çıkarınca ortalama", 1, 2.0, True),
    Sistem("S04", "İkiz kazanma oranı", "ikiz işlemlerinde kârlı oran", 1, 1.0),
    Sistem("S05", "Gerçek kopya sonucu", "bizim gerçek paramızla bu trader'dan kazanç (işlem başı)", 1, 2.0, True),
    Sistem("S06", "Gerçek işlem sayısı", "gerçek parada kaç işlem", 1, 0.5),
    Sistem("S07", "Kendi getirisi", "trader'ın kendi işlemleri: işlem başı getiri", 1, 1.5),
    Sistem("S08", "Kendi en iyi hariç", "kendi işlemleri, en iyisi hariç", 1, 1.0),
    Sistem("S09", "Kendi kazanma oranı", "kendi işlemlerinde kârlı oran", 1, 0.5),
    Sistem("S10", "Kendi $ kârı", "kendi işlemlerinden $ kâr (boyut etkisi)", 1, 0.5),
    Sistem("S11", "İlk satış süresi", "alımdan ilk satışa medyan süre (sn)", 0, 0.0),
    Sistem("S12", "Aktiflik", "günde alım sayısı (orta iyi)", 1, 0.5, orta_iyi=True),
    Sistem("S13", "Replay ortalama", "mumlarla canlı kural: ortalama", 1, 1.5),
    Sistem("S14", "Replay kapsama", "replay için mum bulunan giriş oranı", 1, 0.3),
    Sistem("S15", "Tutarlılık", "ikizde kârlı gün oranı", 1, 1.0),
    Sistem("S16", "Lab bacağı / gün", "laboratuvar kopya girişleri / gün", 1, 0.3, orta_iyi=True),
    Sistem("S17", "Kalabalık", "aynı token'ı alan diğer trader sayısı (az iyi)", -1, 0.5),
    Sistem("S18", "Kovalama", "bizim dolum / trader fiyatı farkı % (az iyi)", -1, 0.5),
    Sistem("S19", "Sinyal gecikmesi", "zincir -> bot gecikmesi sn (az iyi)", -1, 0.3),
    Sistem("S20", "İvme (48 sa)", "son 48 saatte ikiz sonucu", 1, 0.5),
]


def gercek_fren(n: int, toplam: float, ort: float | None, kazanan: int, n_min: int = 3, ort_esik: float = -0.10,
                n_min0: int = 2, ort_esik0: float = -0.15) -> str | None:
    """GERÇEK ZARAR FRENİ (16 Ekim 2026 toplantısı): bizim gerçek paramızla bu trader'dan kopyaladığımız işlemler
    (son fren_gun gün) zarardaysa kurul puanı ne olursa olsun odaya girmez / odada kalmaz.
    Kural 1: n ≥ n_min, toplam < 0 ve işlem başı ortalama ≤ ort_esik.  Kural 2: n ≥ n_min0, hiç kazanan yok, ort ≤ ort_esik0.
    Döner: açıklama (fren) ya da None. Gerekçe: 16.10 verisinde odadaki 27 kişiden 4'ü gerçek parada −%20 civarı ortalamayla
    puanla tutuluyordu; trader'ın kendi geçmişi (S07-S10) bizim kopya sonucumuzla ters korelasyonlu çıktı."""
    if ort is None or n <= 0:
        return None
    if n >= n_min and toplam < 0 and ort <= ort_esik:
        return f"gerçek {n} işlem, ort {ort * 100:+.0f}%, toplam {toplam:+.3f} SOL"
    if n >= n_min0 and kazanan == 0 and ort <= ort_esik0:
        return f"gerçek {n} işlem, hiç kazanan yok, ort {ort * 100:+.0f}%"
    return None


def kol_karsilastir(db, kol: str, ikiz: str, gun: float = 14) -> dict | None:
    """Canlı labın iki kolunu AYNI girişlerde karşılaştırır (eşleştirilmiş fark, ileriye dönük, gerçek fiyat teklifi):
    kol − ikiz işlem başı getiri farkı, 2 standart hata, gün gün tutarlılık. Toplantıda copy.* önerisi için kanıt."""
    try:
        rows = db.q("SELECT x.ret ra, y.ret rb, CAST(p.opened_ts/86400 AS INT) d FROM lab_arms x JOIN lab_arms y ON y.pid=x.pid AND y.arm=? "
                    "JOIN positions p ON p.id=x.pid WHERE x.arm=? AND x.done=1 AND y.done=1 AND x.ret IS NOT NULL AND y.ret IS NOT NULL "
                    "AND p.opened_ts>=?", (ikiz, kol, time.time() - gun * 86400))
    except Exception:  # noqa: BLE001
        return None
    d = [float(r["ra"]) - float(r["rb"]) for r in rows]
    if len(d) < 30:
        return None
    n = len(d)
    m = sum(d) / n
    var = sum((x - m) ** 2 for x in d) / n
    gunler: dict = {}
    for r, x in zip(rows, d):
        g = gunler.setdefault(int(r["d"]), [0.0, 0])
        g[0] += x
        g[1] += 1
    return {"kol": kol, "ikiz": ikiz, "n": n, "fark": m, "se": math.sqrt(var / n), "iyi": sum(1 for x in d if x > 1e-9),
            "kotu": sum(1 for x in d if x < -1e-9), "gun_n": len(gunler), "gun_pos": sum(1 for s, k in gunler.values() if s > 0)}


def buzul(n: int, deger: float | None, onsel: float, k: float) -> float | None:
    """Bayes büzülmesi: (n x değer + k x havuz) / (n + k). n küçükse değer havuz ortalamasına çekilir.
    16 Ekim walk-forward (cl_split, 6 sa pencere): ham ortalamayla en iyi 25 trader (n>=1) ileride -6,1 puan (hepsi -3,2);
    büzülmüş/tavanlı/medyan kurallar -0,7..-1,8 ve pencerelerin 4/5'inde havuzu geçti. Tek işlemlik +%100 'S01 %100' olmasın."""
    if deger is None or n <= 0:
        return None
    return (n * deger + k * onsel) / (n + k)


def lab1_hesaplayicilar(lab, karne_rows: list[dict], db) -> dict:
    """Lab 1 için kod -> fn: karne satırları + canlı DB sorguları (toplu)."""
    by = {str(r["trader_id"]): r for r in karne_rows}
    now = time.time()
    k = float(getattr(lab.cfg.lab1, "buzulme_k", 10) or 0)

    def havuz(alan: str, n_alan: str = "n") -> float:
        top = sum(float((r.get("twin") or {}).get(n_alan) or 0) for r in by.values()
                  if isinstance((r.get("twin") or {}).get(alan), (int, float)))
        if not top:
            return 0.0
        return sum(float(r["twin"][alan]) * float(r["twin"].get(n_alan) or 0) for r in by.values()
                   if isinstance((r.get("twin") or {}).get(alan), (int, float))) / top

    def twin_buzul(alan: str, eksik_bir: bool = False):
        def fn():
            on = havuz(alan)
            out = {}
            for t, r in by.items():
                tw = r.get("twin") or {}
                n = int(tw.get("n") or 0) - (1 if eksik_bir else 0)
                v = tw.get(alan)
                if v is None and alan == "cap":
                    v = tw.get("mean")          # eski önbellek satırı (tavan alanı yok)
                out[t] = buzul(n, float(v), on, k) if isinstance(v, (int, float)) else None
            return out
        return fn

    def gun_buzul():
        tp = sum(float((r.get("twin") or {}).get("days_pos") or 0) for r in by.values())
        td = sum(float((r.get("twin") or {}).get("days") or 0) for r in by.values())
        on = tp / td if td else 0.4
        out = {}
        for t, r in by.items():
            tw = r.get("twin") or {}
            d = int(tw.get("days") or 0)
            out[t] = buzul(d, tw["days_pos"] / d, on, 2.0) if d else None
        return out

    def g(path):
        def fn():
            out = {}
            for t, r in by.items():
                v = r
                for p in path:
                    v = (v or {}).get(p) if isinstance(v, dict) else None
                out[t] = float(v) if isinstance(v, (int, float)) else None
            return out
        return fn

    def sinyal_toplu():
        try:
            rows = db.q("SELECT trader_id, AVG(consensus) k, AVG(chase_pct) c, AVG(lag) l FROM signals WHERE ts>=? AND side='buy' GROUP BY trader_id",
                        (now - 7 * 86400,))
            return {str(r["trader_id"]): r for r in rows}
        except Exception:  # noqa: BLE001
            return {}

    st: dict = {}

    def sinyal(key):
        def fn():
            if not st:
                st.update(sinyal_toplu())
            return {t: (float(st[t][key]) if t in st and st[t].get(key) is not None else None) for t in by}
        return fn

    def ivme():
        try:
            rows = db.lab_results(str(lab.cfg.lab1.twin_arm), now - 48 * 3600)
        except Exception:  # noqa: BLE001
            return {}
        acc: dict = {}
        for r in rows:
            if r.get("done") and r.get("ret") is not None:
                acc.setdefault(str(r["trader_id"]), []).append(min(0.5, float(r["ret"])))
        allv = [x for v in acc.values() for x in v]
        on = sum(allv) / len(allv) if allv else 0.0
        return {t: buzul(len(v), sum(v) / len(v), on, k / 2) for t, v in acc.items() if v}

    def replay_kapsama():
        out = {}
        for t, r in by.items():
            rp = r.get("replay") or {}
            out[t] = (float(rp["cover"]) / float(rp["eps"])) if rp.get("eps") else None
        return out

    if k <= 0:      # büzülme kapalı: eski ham değerler
        s01, s03, s04, s15 = g(("twin", "mean")), g(("twin", "ex_best")), g(("twin", "win")), None
    else:
        s01, s03, s04, s15 = twin_buzul("cap"), twin_buzul("ex_best", eksik_bir=True), twin_buzul("win"), gun_buzul
    return {"S01": s01, "S02": g(("twin", "n")), "S03": s03, "S04": s04,
            "S05": g(("real", "mean")), "S06": g(("real", "n")), "S07": g(("own", "roi")), "S08": g(("own", "ex_best")),
            "S09": g(("own", "win")), "S10": g(("own", "usd")), "S11": g(("own", "fs_med")), "S12": g(("own", "buys_day")),
            "S13": g(("replay", "mean")), "S14": replay_kapsama,
            "S15": s15 or (lambda: {t: ((r["twin"]["days_pos"] / r["twin"]["days"]) if (r.get("twin") or {}).get("days") else None) for t, r in by.items()}),
            "S16": g(("legs_day",)), "S17": sinyal("k"), "S18": sinyal("c"), "S19": sinyal("l"), "S20": ivme}


def lab1_sonuc(lab, db):
    """Değerlendirme için ileriye dönük sonuç: t0..t1 aralığında ikiz kolu işlem başı ortalama (trader_id -> ort)."""
    def fn(t0: float, t1: float) -> dict:
        rows = db.lab_results(str(lab.cfg.lab1.twin_arm), t0)
        acc: dict = {}
        for r in rows:
            if float(r.get("opened_ts") or 0) <= t1 and r.get("done") and r.get("ret") is not None:
                acc.setdefault(str(r["trader_id"]), []).append(float(r["ret"]))
        return {t: sum(v) / len(v) for t, v in acc.items() if len(v) >= 2}
    return fn


# ---------------------------------------------------------------- LAB 2 sistemleri (Hyperliquid)
LAB2_SISTEMLER = [
    Sistem("S01", "Hafta getirisi", "liderlik tablosu: 7 gün ROI", 1, 2.0, True),
    Sistem("S02", "Ay getirisi", "30 gün ROI", 1, 2.0, True),
    Sistem("S03", "Hesap büyüklüğü", "hesap değeri $ (orta iyi)", 1, 0.5, orta_iyi=True),
    Sistem("S04", "Aylık azami düşüş", "portföy eğrisi düşüşü (az iyi)", -1, 1.5),
    Sistem("S05", "Dolum sayısı 7g", "işlem sıklığı (orta iyi)", 1, 0.5, orta_iyi=True),
    Sistem("S06", "Kazanma oranı", "kapanan dolumlarda kârlı oran (7 g)", 1, 1.0),
    Sistem("S07", "Ortalama kaldıraç", "açık pozisyonlarda ort. kaldıraç (az iyi)", -1, 1.0),
    Sistem("S08", "Tutma süresi", "medyan tutma (dk, orta iyi)", 1, 0.5, orta_iyi=True),
    Sistem("S09", "Coin çeşitliliği", "7 günde farklı coin sayısı", 1, 0.3),
    Sistem("S10", "Net yön dengesi", "long/short dengesi (|net| az iyi)", -1, 0.3),
    Sistem("S11", "Funding kazancı", "sim pozisyonlarında alınan/ödenen funding $", 1, 0.5),
    Sistem("S12", "Ücret oranı", "ücret / notional (az iyi)", -1, 0.5),
    Sistem("S13", "Sim getiri", "bizim sim kopyamız: gerçekleşen / marj", 1, 2.0, True),
    Sistem("S14", "Sim kazanma oranı", "sim kapanışlarında kârlı oran", 1, 1.0),
    Sistem("S15", "Sim işlem sayısı", "sim kapanış sayısı (güven)", 1, 0.5),
    Sistem("S16", "Kopya gecikmesi", "trader dolumu -> bizim görmemiz sn (az iyi)", -1, 0.5),
    Sistem("S17", "Likidasyon", "sim likidasyon sayısı (az iyi)", -1, 1.0),
    Sistem("S18", "Taker oranı", "piyasa emri oranı (az iyi: kayma)", -1, 0.3),
    Sistem("S19", "Gün içi dağılım", "dolumların saat çeşitliliği", 0, 0.0),
    Sistem("S20", "İvme (24 sa)", "son 24 sa kapanan kâr / hesap", 1, 1.0),
]


def lab2_hesaplayicilar(lab2, arsiv) -> dict:
    now = time.time()
    tr = {r["addr"]: r for r in arsiv.q("SELECT * FROM hl_traders WHERE state IN ('onayli','lab','izleniyor','aday')")}
    gst = lab2.golge.istatistik() if getattr(lab2, "golge", None) else {}
    gkn = lab2.golge.kanit() if getattr(lab2, "golge", None) else {}

    def golge_fn(key):
        def fn():
            if key == "buz":
                return {a: (gkn[a][1] if a in gkn else None) for a in tr}
            return {a: (float(gst[a][key]) if a in gst else None) for a in tr}
        return fn

    def col(name, prof=None):
        def fn():
            out = {}
            for a, r in tr.items():
                v = r.get(name)
                if v is None and prof:
                    v = json_dict(r.get("profile")).get(prof)
                out[a] = float(v) if isinstance(v, (int, float)) else None
            return out
        return fn

    def fills_stats():
        try:
            rows = arsiv.q("SELECT addr, COUNT(*) n, SUM(COALESCE(closed_pnl,0)>0) w, SUM(COALESCE(closed_pnl,0)<>0) c, COUNT(DISTINCT coin) coins, "
                           "AVG(CASE WHEN crossed=1 THEN 1.0 ELSE 0.0 END) taker, COUNT(DISTINCT (time_ms/3600000)%24) saat, "
                           "SUM(CASE WHEN time_ms>=? THEN COALESCE(closed_pnl,0) ELSE 0 END) p24, SUM(COALESCE(fee,0)) fee, SUM(COALESCE(px*sz,0)) ntl "
                           "FROM hl_fills WHERE time_ms>=? GROUP BY addr", (int((now - 86400) * 1000), int((now - 7 * 86400) * 1000)))
            return {r["addr"]: r for r in rows}
        except Exception:  # noqa: BLE001
            return {}

    fs: dict = {}

    def f(key, transform=None):
        def fn():
            if not fs:
                fs.update(fills_stats())
            out = {}
            for a in tr:
                r = fs.get(a)
                v = r.get(key) if r else None
                if v is not None and transform:
                    v = transform(r, v)
                out[a] = float(v) if isinstance(v, (int, float)) else None
            return out
        return fn

    def pos_stats():
        try:
            rows = arsiv.q("SELECT addr, AVG(lev) lev, SUM(szi*entry) net, SUM(ABS(szi*entry)) gross FROM hl_positions WHERE ts>=? GROUP BY addr",
                           (now - 6 * 3600,))
            return {r["addr"]: r for r in rows}
        except Exception:  # noqa: BLE001
            return {}

    ps: dict = {}

    def p(key, transform=None):
        def fn():
            if not ps:
                ps.update(pos_stats())
            out = {}
            for a in tr:
                r = ps.get(a)
                v = r.get(key) if r else None
                if v is not None and transform:
                    v = transform(r, v)
                out[a] = float(v) if isinstance(v, (int, float)) else None
            return out
        return fn

    def sim_stats():
        try:
            rows = arsiv.q("SELECT addr, COUNT(*) n, SUM(realized>0) w, SUM(COALESCE(realized,0)+COALESCE(funding,0)) pnl, SUM(COALESCE(margin,0)) marj, "
                           "SUM(COALESCE(funding,0)) fund, SUM(COALESCE(fees,0)) fees, SUM(COALESCE(ntl,0)) ntl, AVG(latency_s) lat, "
                           "SUM(reason='liquidation') liq FROM hl_sim_pos WHERE status='closed' AND closed_ts>=? GROUP BY addr", (now - 14 * 86400,))
            return {r["addr"]: r for r in rows}
        except Exception:  # noqa: BLE001
            return {}

    ss: dict = {}

    def s(key, transform=None):
        def fn():
            if not ss:
                ss.update(sim_stats())
            out = {}
            for a in tr:
                r = ss.get(a)
                v = r.get(key) if r else None
                if v is not None and transform:
                    v = transform(r, v)
                out[a] = float(v) if isinstance(v, (int, float)) else None
            return out
        return fn

    return {"S01": col("week_roi"), "S02": col("month_roi"), "S03": col("acct"), "S04": col("dd_month"), "S05": col("fills_7d"),
            "S06": f("w", lambda r, v: (v / r["c"]) if r.get("c") else None), "S07": p("lev"), "S08": col(None, "hold_med"),
            "S09": f("coins"), "S10": p("net", lambda r, v: abs(v) / r["gross"] if r.get("gross") else None),
            "S11": s("fund"), "S12": s("fees", lambda r, v: v / r["ntl"] if r.get("ntl") else None),
            # 16 Ekim: S13-S15 gölge kopyadan (kadro dışı lab üyeleri de ölçülür); S13 büzülmüş (k=10) tavanlı ortalama
            "S13": golge_fn("buz") if gst else s("pnl", lambda r, v: v / r["marj"] if r.get("marj") else None),
            "S14": golge_fn("kazanma") if gst else s("w", lambda r, v: v / r["n"] if r.get("n") else None),
            "S15": golge_fn("n") if gst else s("n"), "S16": s("lat"), "S17": s("liq"), "S18": f("taker"), "S19": f("saat"),
            "S20": f("p24", lambda r, v: v / float(tr.get(r["addr"], {}).get("acct") or 1) if tr.get(r["addr"], {}).get("acct") else None)}


def lab2_sonuc(arsiv):
    def fn(t0: float, t1: float) -> dict:
        rows = arsiv.q("SELECT addr, SUM(COALESCE(realized,0)+COALESCE(funding,0)) pnl, SUM(COALESCE(margin,0)) marj FROM hl_sim_pos "
                       "WHERE status='closed' AND closed_ts BETWEEN ? AND ? GROUP BY addr", (t0, t1))
        return {r["addr"]: (float(r["pnl"]) / float(r["marj"])) for r in rows if r.get("marj")}
    return fn
