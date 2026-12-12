"""KALDIRAÇ UZLAŞI LAB (30 Eki) — bireysel kopya yerine toplu pozisyonlanma: izlenen trader'lardan son PENCERE_SA
saatte en az N farklısı aynı coinde aynı yönde pozisyon açınca o yönde kâğıt üzerinde girilir, sabit süre (4/12/24 sa)
sonra çıkılır. Kaldıraçsız; sonuç = yönlü fiyat getirisi − ücret − funding. Ön kayıt: araclar/ileri_test_uzlasi_v1.json.

4 Kas (kullanıcı: "hepsini ve daha fazlasını lab için ekle"): tetik varyantları (VARYANT: N, pencere, yön duyarlı bekleme,
kısa bekleme) ve fiyat yoluna bağlı çıkış kolları (YOL: kâr al, stop, zirveden iz, zamanlı stop) eklendi. n4/n6/n8 × h4/h12/h24
tanımı DEĞİŞMEDİ (uzlasi_v1 ön kaydı sürüyor); yeni kollar aynı pozisyon satırına ek sonuç yazar.

Ana masa ve trader lab'ından ayrı: pozisyon defter='uzlasi', trader_id=0; sonuç lab_sonuc taraf='kaldirac_uzlasi'
(kadro, puan ve oda testi bu tarafı okumaz)."""
from __future__ import annotations

import json
import logging
import time
from collections import defaultdict, deque

log = logging.getLogger("kaldirac.uzlasi")

PENCERE_SA = 6
BEKLEME_SA = 24                     # aynı varyant + coin için iki tetik arası
MAKS_PENCERE_SA = 12                # bellekte tutulan açılış penceresi (en geniş varyant)
UCRET = 0.0011                      # 2× taker %0,045 + makas
TARAF = "kaldirac_uzlasi"

# tetik varyantları: n = farklı trader sayısı; pencere (sa, varsayılan PENCERE_SA); yon=True -> bekleme coin+yön başına
# (ters yön hemen girilebilir: 3 Kas HYPE 12 trader short, yönsüz bekleme yüzünden alınmadı); bekleme (sa, varsayılan 24)
VARYANT: dict[str, dict] = {
    "n4": {"n": 4}, "n6": {"n": 6}, "n8": {"n": 8},            # 30 Eki (ön kayıt)
    "n5": {"n": 5},                                            # 4 Kas
    "n6y": {"n": 6, "yon": True},                              # 4 Kas: yön duyarlı bekleme
    "n6w3": {"n": 6, "pencere": 3}, "n6w12": {"n": 6, "pencere": 12},   # 4 Kas: dar / geniş pencere
    "n6b6": {"n": 6, "bekleme": 6},                            # 4 Kas: aynı coine 6 sa sonra yeniden
}
SURELER = (4, 12, 24)               # saat: sabit süre kolları h4/h12/h24 (ön kayıt)
# fiyat yolu kolları (4 Kas): tp = kâr al (yönlü getiri ≥), sl = stop (≤ −), iz = zirveden düşüş (zirve − getiri ≥),
# ts = zamanlı stop (o saatte getiri < 0 ise çık); h = en çok tutma (sa). Çıkış o dakikadaki orta fiyatla.
YOL: dict[str, dict] = {
    "tp2_h12": {"tp": 0.02, "h": 12}, "tp4_h24": {"tp": 0.04, "h": 24},
    "sl2_h12": {"sl": 0.02, "h": 12}, "sl3_h24": {"sl": 0.03, "h": 24},
    "sl2_tp4_h24": {"sl": 0.02, "tp": 0.04, "h": 24},
    "iz2_h24": {"iz": 0.02, "h": 24}, "iz3_h24": {"iz": 0.03, "h": 24},
    "ts4_h12": {"ts": 4, "h": 12}, "ts4_h24": {"ts": 4, "h": 24}, "ts6_h24": {"ts": 6, "h": 24},
}
KOLLAR = tuple(f"h{h}" for h in SURELER) + tuple(YOL)
SURE_KOLLARI = tuple(f"h{h}" for h in SURELER)


def _var(kollar: dict, v: str, k: str) -> bool:
    """Kol yazıldı mı. 4 Kas öncesi pozisyonlar kolu 'n6_h4' (varyant önekli) anahtarıyla tutar; yeni kod 'h4'.
    İkisi de sayılır (01:35 yeniden başlatmasında eski anahtar tanınmayınca h4/h12 sonuçları şimdiki fiyatla yeniden
    yazılmıştı; araclar/arsiv/tek_seferlik/uzlasi_onar_4kas.py ile geri yüklendi)."""
    return k in kollar or f"{v}_{k}" in kollar


def _yol_cikis(spec: dict, r: float, zirve: float, yas: float) -> bool:
    """Yol kolu bu dakikada çıkar mı (r: yönlü ham getiri, zirve: şimdiye kadarki en yüksek r)."""
    if yas >= spec["h"]:
        return True
    if "tp" in spec and r >= spec["tp"]:
        return True
    if "sl" in spec and r <= -spec["sl"]:
        return True
    if "iz" in spec and zirve > 0 and zirve - r >= spec["iz"]:
        return True
    if "ts" in spec and yas >= spec["ts"] and r < 0:
        return True
    return False


class Uzlasi:
    def __init__(self, m):
        self.m = m
        self.son: dict[tuple, deque] = defaultdict(deque)      # (coin, yön) -> (ts, trader)
        self.son_tetik: dict[tuple, float] = {}                # (varyant, coin[, yön]) -> ts
        self.yuklendi = False
        self.say = {"olay": 0, "tetik": 0, "kapanan": 0}

    @staticmethod
    def _anahtar(v: str, coin: str, yon: str) -> tuple:
        return (v, coin, yon) if VARYANT.get(v, {}).get("yon") else (v, coin)

    def _yukle(self):
        """Yeniden başlatmada pencere ve bekleme durumu veritabanından kurulur (bellekte kalırsa her başlatma sıfırlardı)."""
        now = time.time()
        for r in self.m.db.q(
                "SELECT ts, trader_id, varlik, ekstra FROM sinyal WHERE taraf='kaldirac' AND yon IN ('open','flip')"
                " AND ts>=? ORDER BY ts", (now - MAKS_PENCERE_SA * 3600,)):
            yon = json.loads(r["ekstra"] or "{}").get("yon")
            if yon in ("long", "short"):
                self.son[(r["varlik"], yon)].append((r["ts"], r["trader_id"]))
        for p in self.m.db.q("SELECT varlik, yon, acilis_ts, durum_json FROM pozisyon WHERE taraf='kaldirac' AND defter='uzlasi'"
                             " AND acilis_ts>=?", (now - BEKLEME_SA * 3600,)):
            v = json.loads(p["durum_json"] or "{}").get("v")
            if v:
                k = self._anahtar(v, p["varlik"], p["yon"])
                self.son_tetik[k] = max(self.son_tetik.get(k, 0), p["acilis_ts"])
        self.yuklendi = True

    async def olay(self, e: dict, t: dict):
        if e.get("eylem") not in ("open", "flip") or e.get("yon") not in ("long", "short"):
            return
        if not self.m.ayar.get("kaldirac.uzlasi_lab"):
            return            # 12 Ara: uzlaşı ölçümü kapatıldı (günde ~100 gölge pozisyon, hiçbir canlı karar kullanmıyor); açıklar izle()'de biter
        if not self.yuklendi:
            self._yukle()
        self.say["olay"] += 1
        ts, coin, yon = float(e["ts"]), e["coin"], e["yon"]
        L = self.son[(coin, yon)]
        L.append((ts, t["id"]))
        while L and L[0][0] < ts - MAKS_PENCERE_SA * 3600:
            L.popleft()
        for v, spec in VARYANT.items():
            pencere = float(spec.get("pencere", PENCERE_SA)) * 3600
            kume = {tid for x, tid in L if x >= ts - pencere}
            k = self._anahtar(v, coin, yon)
            if len(kume) >= spec["n"] and ts - self.son_tetik.get(k, 0) >= float(spec.get("bekleme", BEKLEME_SA)) * 3600:
                self.son_tetik[k] = ts
                await self._ac(v, coin, yon, len(kume), sorted(kume))

    async def _ac(self, v: str, coin: str, yon: str, n: int, traderlar: list):
        mid = await self.m.hl.mid(coin)
        if not mid:
            return
        now = time.time()
        self.m.db.ekle("pozisyon", dict(
            taraf="kaldirac", defter="uzlasi", trader_id=0, varlik=coin, sembol=coin, yon=yon, durum="acik",
            acilis_ts=now, giris_fiyat=mid, miktar=1.0, kalan=1.0, maliyet=1.0, kaldirac=1.0, son_fiyat=mid,
            son_fiyat_ts=now, birim="ORAN",
            durum_json={"v": v, "n": n, "traderlar": traderlar[:50], "fnd": 0.0, "f_h": int(now // 3600), "kollar": {},
                        "zirve": 0.0, "dip": 0.0, "yol": 1}))     # yol=1: fiyat yolu kolları açılıştan izlenir
        self.say["tetik"] += 1
        log.info("uzlaşı %s: %s %s (%d trader)", v, coin, yon, n)
        if v == "n6":                                      # 2 Kas: birincil kol ana masaya da girer (kaldirac.uzlasi_ana)
            try:
                if getattr(self.m, "kal_masa", None):
                    await self.m.kal_masa.uzlasi_ac(coin, yon, n)
            except Exception:  # noqa: BLE001
                log.exception("uzlaşı ana masa girişi")

    def _yaz(self, p: dict, kol: str, sonuc: float | None, neden: str, now: float):
        self.m.db.x("INSERT OR REPLACE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,neden,"
                    "kaynak) VALUES (?,?,?,?,?,?,?,?,?)", (p["id"], TARAF, 0, kol, sonuc, p["acilis_ts"], now, neden, "v2"))

    async def izle(self):
        acik = self.m.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='uzlasi' AND durum='acik'")
        if not acik:
            return
        if not self.m.hl.mids or time.time() - self.m.hl.mids_ts > 30:
            try:
                await self.m.hl.tum_mid()
            except Exception:  # noqa: BLE001
                return
        now = time.time()
        simdi_h = int(now // 3600)
        for p in acik:
            dj = json.loads(p["durum_json"] or "{}")
            yon = 1 if p["yon"] == "long" else -1
            mid = self.m.hl.mids.get(p["varlik"])
            if simdi_h > int(dj.get("f_h", simdi_h)):
                oran = float((self.m.hl_meta.get(p["varlik"]) or {}).get("funding") or 0)
                dj["fnd"] = dj.get("fnd", 0.0) + oran * (simdi_h - int(dj["f_h"])) * yon
                dj["f_h"] = simdi_h
            yas = (now - p["acilis_ts"]) / 3600
            kollar = dj.setdefault("kollar", {})
            fiyatsiz = not mid and now - (p["son_fiyat_ts"] or now) > 6 * 3600
            r_ham = (mid / p["giris_fiyat"] - 1) * yon if mid else None
            if r_ham is not None:
                dj["zirve"] = max(float(dj.get("zirve", 0.0)), r_ham)
                dj["dip"] = min(float(dj.get("dip", 0.0)), r_ham)
            s = (r_ham - UCRET - dj.get("fnd", 0.0)) if r_ham is not None else None
            v = dj["v"]
            for h in SURELER:
                kol = f"{v}_h{h}"
                if _var(kollar, v, f"h{h}"):
                    continue
                if mid and yas >= h:
                    kollar[f"h{h}"] = round(s, 6)
                    self._yaz(p, kol, s, "sure", now)
                elif fiyatsiz:
                    kollar[f"h{h}"] = None                     # fiyat yok: ölçülemedi, karara girmez
                    self._yaz(p, kol + ":fiyatsiz:gec", None, "fiyat_yok", now)
            # yol kolları yalnız açılıştan beri izlenen (yol=1) pozisyonlarda: eski pozisyonda zirve/stop geçmişi bilinmez
            for ad, spec in (YOL.items() if dj.get("yol") else ()):
                kol = f"{v}_{ad}"
                if ad in kollar:
                    continue
                if mid and _yol_cikis(spec, r_ham, float(dj.get("zirve", 0.0)), yas):
                    kollar[ad] = round(s, 6)
                    self._yaz(p, kol, s, "sure" if yas >= spec["h"] else "yol", now)
                elif fiyatsiz:
                    kollar[ad] = None
                    self._yaz(p, kol + ":fiyatsiz:gec", None, "fiyat_yok", now)
            ek = {"durum_json": dj}
            if mid:
                ek.update(son_fiyat=mid, son_fiyat_ts=now)
            if all(_var(kollar, v, k) for k in (KOLLAR if dj.get("yol") else SURE_KOLLARI)):
                ana = kollar.get("h12", kollar.get(f"{v}_h12"))
                ek.update(durum="kapali", kapanis_ts=now, sonuc_pct=ana, cikis_neden="sure")
                self.say["kapanan"] += 1
            self.m.db.guncelle("pozisyon", p["id"], ek)
