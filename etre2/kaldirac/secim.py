"""KALDIRAÇ SEÇİMLİ KOPYA (6 Kas, kullanıcı: "insanların işlemlerini kopyalayacak, kapatacak, kâr ettirecek yeni yön") — son 14 günde
kapattığı işlemleri kopya fiyatıyla ortalama >%0,5 getiren, ≥5 işlemli, medyan tutuşu ≥15 dk trader'ların hacmi yüksek altcoin
açılışları kopyalanır; yalnız trader kapatınca çıkılır (stop yok, her stop seviyesi sonucu düşürdü), en çok 7 gün.

Kanıt (34 gün, 2,1 M dolum): piyasa −%26 düştü; piyasa etkisi çıkınca büyük coinler −%0,17 (t −3,5), altcoin + bu seçim +%0,26 n1456
(iki yarıda artı). Gerçek gecikmeli lab ile eşleşmiş 664 işlem: ham +%0,30, piyasasız +%0,10. Kapanış gecikmesi kâr yemiyor (lab +%0,19,
trader +%0,20); yıkıcı olan likidasyon (5x'te 313 adet) -> kaldıraç en çok 2x. Long −%1,0 / short +%1,5: bu dönem düşüş olduğu için,
net yön sınırı (secim_net) kasanın tek yöne yığılmasını engeller. Kanıt zayıf (t≈1): 7 gün / 60 kapanışta toplam ≤ 0 ise kapatılır."""
from __future__ import annotations

import logging
import statistics as st
import time

from ..trader import IZLENIR

log = logging.getLogger("kaldirac.secim")

MALIYET = 0.0011             # 2× taker + makas
FUNDING_SA = 0.0000125       # taban funding: long öder
YONLER = ("Open Long", "Open Short", "Close Long", "Close Short", "Long > Short", "Short > Long")


def _yakin(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


def zincir_sirala(L: list[tuple]) -> list[tuple]:
    """Tek coinin dolumları zaman sırasına; AYNI milisaniyedekiler pozisyon zincirine göre (her dolumun start_pos'u bir öncekinin
    start_pos + işaretli büyüklüğü). HL 'tid' sıralı değildir: tid'e göre dizmek aynı emrin parçalarını yanlış sıraya koyabiliyordu."""
    L = sorted(L, key=lambda r: (r[0], int(r[1])))
    out: list[tuple] = []
    bek = None
    i = 0
    while i < len(L):
        j = i
        while j < len(L) and L[j][0] == L[i][0]:
            j += 1
        kalan = L[i:j]
        while kalan:
            k = 0
            if bek is not None and len(kalan) > 1:
                k = next((n for n, r in enumerate(kalan) if _yakin(r[6] or 0.0, bek)), 0)
            r = kalan.pop(k)
            out.append(r)
            bek = (r[6] or 0.0) + (r[4] if r[5] == "B" else -r[4])
        i = j
    return out


def turlar(satirlar: list[tuple]) -> list[dict]:
    """Tek cüzdanın dolumları (ts_ms, tid, coin, px, sz, yon, start_pos) -> kapanmış işlem turları. Pozisyon durumu dolumun kendi
    start_pos'undan okunur; ortasından yakalanan tur sayılmaz.
    28 Kas (bağımsız denetim): SÜREKLİLİK denetimi — tur içindeki her dolumun start_pos'u bir önceki dolumdan beklenen pozisyona
    eşit olmalı. Arşivde delik varsa (aradaki dolum hiç çekilmemiş) tur eski giriş fiyatıyla ya da eksik kapanışlarla hesaplanıyordu
    (14 g: 9651 turun 1013'ü kopuk, ort +%0,79 ↔ temiz +%0,27; %1 eşiğinde 25 trader'ın seçimini değiştiriyordu). Kopuk tur atılır."""
    coin: dict[str, list] = {}
    for r in satirlar:
        coin.setdefault(r[2], []).append(r)
    out = []
    for c, L in coin.items():
        tur = None
        bek = None                      # bir önceki dolumdan sonra beklenen pozisyon
        for ts, _, _, px, sz, yon, sp in zincir_sirala(L):
            sz = sz if yon == "B" else -sz
            sp = sp or 0.0
            kopuk = bek is not None and not _yakin(sp, bek)
            bek = sp + sz
            if abs(sp) < 1e-9 or abs(sp) <= 1e-4 * abs(sz):
                tur = {"c": c, "t0": ts, "d": 1 if sz > 0 else -1, "p0": px, "xn": 0.0, "xs": 0.0}
                continue
            if kopuk:
                tur = None              # aradaki dolum(lar) arşivde yok: bu tur güvenilmez
            if tur is None:
                continue
            if sp * tur["d"] < 0:
                tur = None
                continue
            if sz * tur["d"] < 0:
                k = min(abs(sz), abs(sp))
                tur["xn"] += k * px
                tur["xs"] += k
                son = sp + sz
                if abs(son) <= 1e-5 * abs(sp) or son * tur["d"] < 0:
                    h = (ts - tur["t0"]) / 3_600_000
                    r = tur["d"] * (tur["xn"] / tur["xs"] / tur["p0"] - 1) - MALIYET - tur["d"] * FUNDING_SA * h
                    out.append({"c": c, "t1": ts, "h": h, "r": r})
                    tur = None
    return out


# 27 Kas (denetim): seçim "son secim_gun günde KAPANAN turlar" diyor ama dolumlar SQL'de pencereyle kesiliyordu -> pencereden ÖNCE açılıp
# içinde kapanan turun açılış dolumu okunmuyor, turlar() onu "ortasından yakalanmış" sayıp atıyordu. Atılanlar uzun tutulan kazananlardı
# (14 g, 802 trader: sayılan 9182 tur ort +%0,24 / medyan tutma 3 sa ↔ atılan 528 tur ort +%1,95 / 131 sa; 23 trader haksız dışarıda).
# İleri test araçları (olcum_secim_*.py) turu tam arşivden kurup kapanışa göre süzüyordu: canlı ile ölçüm farklı seçimdi.
# Artık dolumlar pencereden GERI_GUN gün öncesinden okunur, tur KAPANIŞ anına göre pencereye alınır.
GERI_GUN = 30
GERI_MAKS_DOLUM = 20_000     # pencerede bundan çok dolumu olan cüzdan (bot / piyasa yapıcı; medyan tutma şartını zaten geçemez) geriye taranmaz


def pencere_turlari(c, adres: str, bas_ms: int) -> list[dict]:
    """Tek cüzdanın bas_ms'den sonra KAPANAN turları (açılışı GERI_GUN gün öncesine kadar aranır). c: arşiv bağlantısı."""
    yer = ",".join("?" * len(YONLER))
    sql = (f"SELECT ts_ms, tid, coin, px, sz, yon, start_pos FROM hl_dolum WHERE adres=? AND ts_ms>=? AND ts_ms<? AND dir IN ({yer})"
           " AND coin NOT LIKE '%:%' AND coin NOT LIKE '@%' AND coin NOT LIKE '#%'")
    r = c.execute(sql, (adres, bas_ms, 1 << 62, *YONLER)).fetchall()
    if 0 < len(r) <= GERI_MAKS_DOLUM:
        r = c.execute(sql, (adres, bas_ms - GERI_GUN * 86_400_000, bas_ms, *YONLER)).fetchall() + r
    return [x for x in turlar([tuple(y) for y in r]) if x["t1"] >= bas_ms]


def uygun_trader(T: list[dict], n: int, hold_sa: float, ort: float) -> bool:
    if len(T) < n:
        return False
    return (st.median(x["h"] for x in T) >= hold_sa
            and st.fmean(max(-0.1, min(0.1, x["r"])) for x in T) > ort)


def acik_getiriler(poz: dict | None) -> list[float]:
    """24 Kas (kullanıcı; düzeltilmiş olcum_secim_pencere): trader'ın AÇIK pozisyonlarının o anki kaldıraçsız fiyat getirisi
    (gerçekleşmemiş K/Z ÷ giriş büyüklüğü), ±%10 kırpık. Yalnız kapananlara bakmak küçük kârını kapatıp zarardakini taşıyanı
    'iyi' gösteriyordu; ileri testte açıkları ortalamaya katmak toplamı +204 -> +482 puan (14 g / 5) ve +292 -> +600 (14 g / 10)
    yaptı, üç varyantta ve iki yarıda da."""
    out = []
    for coin, p in (poz or {}).items():
        if ":" in str(coin) or str(coin).startswith(("@", "#")):
            continue
        try:
            buyukluk = abs(float(p.get("szi") or 0)) * float(p.get("giris") or 0)
            if buyukluk > 0:
                out.append(max(-0.1, min(0.1, float(p.get("upnl") or 0) / buyukluk)))
        except (TypeError, ValueError):
            continue
    return out


def secim_ort(T: list[dict], n: int, hold_sa: float, acik: list[float] | None = None) -> float | None:
    """Seçim ortalaması: en az n KAPANMIŞ tur ve medyan tutma şartı sağlanıyorsa kapanan turlar (+ açık pozisyonlar) ortalaması."""
    if len(T) < n or st.median(x["h"] for x in T) < hold_sa:
        return None
    return st.fmean([max(-0.1, min(0.1, x["r"])) for x in T] + list(acik or []))


class Secim:
    def __init__(self, m):
        self.m = m
        self.secilen: set[str] = set()
        self.coinler: set[str] = set()
        self.ts = 0.0
        # 23 Kas (kullanıcı; olcum_secim_pencere): seçilenlerin geçmiş ortalamasına göre ALT üçte biri ileri testte belirgin zayıf
        # (+%0,49; orta +%0,93, üst +%1,39; iki yarıda da alt en düşük) -> üst iki üçte bir 'güçlü': boyu secim_guclu_kat ile çarpılır.
        self.guclu: set[str] = set()
        self._ort: dict[str, float] = {}
        # 28 Kas: BANT — eşiğin hemen altındaki trader'lar (kal_cep.bant_alt < ortalama ≤ secim_min_ort). Gölgede 'sb' etiketiyle
        # ölçülür; gerçek giriş yalnız kaldıraç bant cebinin dönem anahtarı açıkken (kaldirac/cep.py).
        self.bant: set[str] = set()
        # 20 Kas: ilk hesap açılıştan ~5 dk sonra (ilk=310); o arada liste boştu ve her yeniden başlatmada gelen seçimli
        # açılışlar sessizce kaçıyordu -> son liste kaydedilir, 2 saatten tazeyse açılışta yüklenir.
        try:
            k = m.db.meta("kal_secim_son") or {}
            if time.time() - float(k.get("ts") or 0) < 7200:
                self.secilen, self.coinler, self.ts = set(k.get("secilen") or []), set(k.get("coinler") or []), float(k["ts"])
                self.guclu = set(k.get("guclu") or [])
                self.bant = set(k.get("bant") or [])
        except Exception:  # noqa: BLE001
            pass

    def uygun(self, t: dict, coin: str) -> bool:
        return (t.get("kimlik") or "").lower() in self.secilen and coin in self.coinler

    def uygun_bant(self, t: dict, coin: str) -> bool:
        return (t.get("kimlik") or "").lower() in self.bant and coin in self.coinler

    def hesapla(self) -> tuple[set, int]:
        k = self.m.ayar["kaldirac"]
        bas = int((time.time() - float(k["secim_gun"]) * 86400) * 1000)
        # 27 Kas (Neon S12): 'elendi' trader'ların dolumları artık güncellenmiyor (izlenmiyor) -> bayat geçmişle seçilmesin
        adres = [t["kimlik"].lower() for t in self.m.kayit.liste("kaldirac", tuple(d for d in IZLENIR if d != "elendi"))
                 if t.get("kimlik")]
        c = self.m.arsiv.thread(ro=True)
        sec = set()
        bant = set()
        bant_alt = float(self.m.ayar.get("kal_cep.bant_alt") or 0) if self.m.ayar.get("kal_cep.aktif") else None
        ort: dict[str, float] = {}
        iz = getattr(self.m, "kal_izle", None)
        acik_durum = dict(getattr(iz, "durum", None) or {}) if k.get("secim_acik_dahil", True) else {}
        acik_durum = {str(a).lower(): p for a, p in acik_durum.items()}
        try:
            for a in adres:
                T = pencere_turlari(c, a, bas)
                o = secim_ort(T, int(k["secim_min_islem"]), float(k["secim_min_hold_sa"]), acik_getiriler(acik_durum.get(a)))
                if o is not None and o > float(k["secim_min_ort"]):
                    sec.add(a)
                    ort[a] = o
                elif o is not None and bant_alt is not None and o > bant_alt:
                    bant.add(a)
        finally:
            c.close()
        self._ort = ort
        self._bant_yeni = bant
        return sec, len(adres)

    def ozet(self, adres: str) -> dict:
        """19 Kas (kullanıcı: trader kartı kararı neyin verdiğini göstersin): tek trader'ın seçim ölçütleri — hesapla() ile aynı
        veri ve kurallar (son secim_gun gün, kapanmış turlar). Kendi bağlantısını açar (asyncio.to_thread içinde çağrılır)."""
        k = self.m.ayar["kaldirac"]
        bas = int((time.time() - float(k["secim_gun"]) * 86400) * 1000)
        c = self.m.arsiv.thread(ro=True)
        try:
            T = pencere_turlari(c, (adres or "").lower(), bas)
        finally:
            c.close()
        kir = [max(-0.1, min(0.1, x["r"])) for x in T]
        iz = getattr(self.m, "kal_izle", None)
        ac = []
        if k.get("secim_acik_dahil", True):
            for a_, p_ in list((getattr(iz, "durum", None) or {}).items()):
                if str(a_).lower() == (adres or "").lower():
                    ac = acik_getiriler(p_)
        return {"gun": float(k["secim_gun"]), "n": len(T), "min_n": int(k["secim_min_islem"]),
                "ort": st.fmean(kir + ac) if (kir or ac) else None, "min_ort": float(k["secim_min_ort"]),
                "ort_kapanan": st.fmean(kir) if kir else None, "acik_n": len(ac), "acik_ort": st.fmean(ac) if ac else None,
                "kazanma": (sum(1 for x in T if x["r"] > 0) / len(T)) if T else None,
                "tutma_sa": st.median(x["h"] for x in T) if T else None, "min_tutma_sa": float(k["secim_min_hold_sa"]),
                "secili": (adres or "").lower() in self.secilen, "guclu": (adres or "").lower() in self.guclu,
                "son": [{"c": x["c"], "r": x["r"], "t": x["t1"] / 1000} for x in sorted(T, key=lambda x: x["t1"])[-12:]][::-1]}

    def coin_guncelle(self):
        k = self.m.ayar["kaldirac"]
        # 27 Kas (Neon S12): spot (@) ve tahmin piyasası (#) coinleri seçim evrenine hiç girmesin (savunma)
        sira = sorted(((float(d.get("hacim") or 0), c) for c, d in (self.m.hl_meta or {}).items()
                       if ":" not in c and not c.startswith(("@", "#"))), reverse=True)
        haric = set(k["secim_haric"])
        self.coinler = {c for _, c in sira[: int(k["secim_coin_n"])]} - haric

    async def tur(self):
        import asyncio
        # 9 Ara (kullanıcı: "kaldıraç ilk günlerde kazandırıyordu, o sistem artık çalışmaz mı, emin miyiz"): trend moduna geçince
        # secim_ana kapandı, seçim hiç hesaplanmadı -> 8 Ara'dan beri gölgede 'secili' etiketi 0, kopyanın bugün ne yapacağı
        # ölçülmüyordu. secim_golge açıkken seçim yalnız ÖLÇÜM için sürer; gerçek giriş yine yalnız secim_ana ile (masa.sinyal).
        if not (self.m.ayar.get("kaldirac.secim_ana") or self.m.ayar.get("kaldirac.secim_golge", True)):
            return
        self.secilen, n = await asyncio.to_thread(self.hesapla)
        sirali = sorted(self._ort, key=lambda a: self._ort[a])
        self.guclu = set(sirali[len(sirali) // 3:]) & self.secilen if len(sirali) >= 6 else set()
        self.bant = set(getattr(self, "_bant_yeni", None) or ()) - self.secilen
        self.coin_guncelle()
        self.ts = time.time()
        if self.secilen and self.coinler:
            self.m.db.meta_yaz("kal_secim_son", {"ts": self.ts, "secilen": sorted(self.secilen), "coinler": sorted(self.coinler), "guclu": sorted(self.guclu),
                                                "bant": sorted(self.bant)})
        log.info("seçimli kopya: %d/%d trader (+%d bant), %d coin", len(self.secilen), n, len(self.bant), len(self.coinler))
