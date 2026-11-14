"""RİSK — kanıta bağlı boyutlama (v3, 14 Kas 2026).

Neden: 13 Kas itibarıyla iki masanın kopya işlemlerinde kanıtlanmış kâr yok (spot n56, beklenti +%2,1 ama %95 GA
−4,9..+12,5 ve en iyi 3 işlem hariç eksi; kaldıraç n115, beklenti −%0,1). Bağımsız doğrulama (4,8 M Hyperliquid dolumundan
12.053 ileri dönük pozisyon; 14.267 gerçek teklifli spot gölge): toplu kopyanın getirisi sıfır ya da eksi. Kanıt yokken tam
boy işlem yapmak yalnız oynaklık satın alır. Bu katman işlem boyutunu ana defterin KENDİ sonuçlarına bağlar: kanıt oluştukça
boy kendiliğinden büyür, kanıt yoksa küçük kalır. İşlemi hiçbir zaman durdurmaz (zarar freni değildir; 11 Kas kullanıcı kararı).

Düzeyler (her masa ayrı, yalnız o anki modun ve kasa döneminin kopya işlemleri; elle açılanlar sayılmaz):
  pilot  : işlem sayısı < risk.min_n                                   -> risk.pilot_carpan
  zayif  : n ≥ min_n ve ortalama sonucun %95 güven aralığının ÜSTÜ < 0   -> risk.zayif_carpan
  aday   : n ≥ min_n, ortalama > 0 ve en iyi 3 işlem hariç toplam > 0    -> risk.aday_carpan
  kanit  : n ≥ risk.kanit_n, %95 GA altı > 0, en iyi 3 hariç > 0,
           tek işlemin toplamdaki payı ≤ %50                             -> 1,0
  (hiçbiri değilse pilot)
Düşüş: kasa, dönem zirvesinden risk.dusus_pct ve fazlası gerideyse çarpan ayrıca risk.dusus_carpan ile çarpılır.

Çarpan temel boyu (spot.kasa_pct, kaldirac.secim_marj_oran / secim_maks_poz) ölçekler; risk.aktif kapalıysa 1,0.
"""
from __future__ import annotations

import logging
import random
import time

log = logging.getLogger("risk")
TARAFLAR = ("spot", "kaldirac")
DUZEY_TR = {"pilot": "pilot (kanıt toplanıyor)", "zayif": "zayıf (zararda)", "aday": "aday", "kanit": "kanıtlı"}


def kanit(sonuc: list[float], pnl: list[float], min_n: int = 30, kanit_n: int = 60, tekrar: int = 1000) -> dict:
    """Saf işlev: işlem sonuçlarından (oran; ör. +0,05 = +%5) ve K/Z tutarlarından kanıt düzeyi.
    Bootstrap tohumu sabit: aynı veri aynı sonucu verir."""
    n = len(sonuc)
    out = {"n": n, "duzey": "pilot", "ort": None, "ga": None, "en_iyi3_haric": None, "tek_pay": None,
           "kazanma": None, "toplam": sum(pnl) if pnl else 0.0}
    if not n:
        return out
    ort = sum(sonuc) / n
    out["ort"] = ort
    out["kazanma"] = sum(1 for x in sonuc if x > 0) / n
    sirali = sorted(pnl, reverse=True)
    out["en_iyi3_haric"] = sum(sirali[3:]) if n > 3 else 0.0
    top = sum(pnl)
    out["tek_pay"] = (sirali[0] / top) if top > 0 and sirali else None
    if n < min_n:
        return out
    r = random.Random(20261114)
    ortlar = []
    for _ in range(tekrar):
        ortlar.append(sum(sonuc[r.randrange(n)] for _ in range(n)) / n)
    ortlar.sort()
    alt, ust = ortlar[int(0.025 * tekrar)], ortlar[min(tekrar - 1, int(0.975 * tekrar))]
    out["ga"] = (alt, ust)
    if ust < 0:
        out["duzey"] = "zayif"
    elif n >= kanit_n and alt > 0 and out["en_iyi3_haric"] > 0 and (out["tek_pay"] is not None and out["tek_pay"] <= 0.5):
        out["duzey"] = "kanit"
    elif ort > 0 and out["en_iyi3_haric"] > 0:
        out["duzey"] = "aday"
    return out


class Risk:
    def __init__(self, m):
        self.m = m
        self._karne: dict[str, tuple[float, dict]] = {}

    def _ayar(self, ad: str, varsayilan):
        v = self.m.ayar.get(f"risk.{ad}")
        return varsayilan if v is None else v

    def gecersiz(self, taraf: str | None = None):
        """İşlem kapanınca çağrılır: karne bir sonraki soruda yeniden hesaplanır."""
        if taraf:
            self._karne.pop(taraf, None)
        else:
            self._karne.clear()

    def karne(self, taraf: str) -> dict:
        now = time.time()
        k = self._karne.get(taraf)
        if k and now - k[0] < float(self._ayar("onbellek_sn", 300)):
            return k[1]
        gercek = 1 if self.m.kasa.mod(taraf) == "gercek" else 0
        donem = float(self.m.db.meta(f"kasa_donem_ts:{taraf}") or 0)
        rows = self.m.db.q(
            "SELECT pnl, sonuc_pct FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND gercek=?"
            " AND COALESCE(trader_id, 0) != 0 AND COALESCE(cikis_neden, '') != 'elle' AND pnl IS NOT NULL"
            " AND sonuc_pct IS NOT NULL AND acilis_ts>=? ORDER BY kapanis_ts", (taraf, gercek, donem))
        d = kanit([float(x["sonuc_pct"]) for x in rows], [float(x["pnl"]) for x in rows],
                  int(self._ayar("min_n", 30)), int(self._ayar("kanit_n", 60)))
        carpan = {"pilot": float(self._ayar("pilot_carpan", 0.5)), "zayif": float(self._ayar("zayif_carpan", 0.25)),
                  "aday": float(self._ayar("aday_carpan", 0.75)), "kanit": 1.0}[d["duzey"]]
        dusus = self._dusus(taraf)
        d["dusus"] = dusus
        if dusus is not None and dusus >= float(self._ayar("dusus_pct", 10.0)) / 100:
            carpan *= float(self._ayar("dusus_carpan", 0.5))
            d["dusus_etkin"] = True
        d["carpan"] = max(0.05, min(1.0, carpan))
        d["taraf"] = taraf
        self._karne[taraf] = (now, d)
        return d

    def _dusus(self, taraf: str) -> float | None:
        """Kasanın dönem zirvesinden geriliği (oran, $ değeriyle)."""
        try:
            mod = self.m.kasa.mod(taraf)
            donem = float(self.m.db.meta(f"kasa_donem_ts:{taraf}") or 0)
            zirve = self.m.db.val("SELECT MAX(deger_usd) FROM kasa_seri WHERE taraf=? AND mod=? AND ts>=?", (taraf, mod, donem))
            simdi = self.m.kasa.ozet(taraf)["toplam_usd"]
            if not zirve or zirve <= 0:
                return None
            return max(0.0, 1 - simdi / max(zirve, simdi))
        except Exception:  # noqa: BLE001
            log.debug("düşüş hesaplanamadı", exc_info=True)
            return None

    def carpan(self, taraf: str) -> float:
        """Temel işlem boyunun çarpanı (0,05–1,0). risk.aktif kapalıysa 1,0; hesap hatasında pilot çarpanı."""
        if not self._ayar("aktif", False):
            return 1.0
        try:
            return float(self.karne(taraf)["carpan"])
        except Exception:  # noqa: BLE001
            log.exception("risk karnesi hesaplanamadı (%s): pilot çarpanı kullanılıyor", taraf)
            return float(self._ayar("pilot_carpan", 0.5))

    def ozet(self) -> dict:
        return {"aktif": bool(self._ayar("aktif", False)), **{t: self.karne(t) for t in TARAFLAR}}

    def ozet_satirlari(self) -> list[str]:
        """Telegram / panel için kısa satırlar."""
        if not self._ayar("aktif", False):
            return []
        out = []
        for t in TARAFLAR:
            d = self.karne(t)
            ad = "Spot" if t == "spot" else "Kaldıraç"
            s = f"{ad}: {DUZEY_TR[d['duzey']]} · boy ×{d['carpan']:.2f}".replace(".", ",") + f" · {d['n']} işlem"
            if d["ort"] is not None:
                s += f" · ort {d['ort'] * 100:+.1f}%".replace(".", ",")
            if d["ga"]:
                s += f" (GA {d['ga'][0] * 100:+.1f} .. {d['ga'][1] * 100:+.1f})".replace(".", ",")
            if d.get("dusus_etkin"):
                s += f" · zirveden −%{(d['dusus'] or 0) * 100:.0f}"
            out.append(s)
        return out

