"""KALDIRAÇ CEPLERİ (28 Kas 2026) — spot/cep.py'nin kaldıraç karşılığı (kullanıcı: "aynısını kaldıraç için de yap").

Kaldıraçta durum spottan farklı, tasarım da:
  * İşlem boyu zaten borsanın en küçük emrinde (≈ 11 $; kasa 258 $ × %2,5 × 2x ≈ 13 $): "kanıt yokken yarım boy" MÜMKÜN DEĞİL.
    Maruziyeti kısmanın yolu pozisyon SAYISI ve tek yöne yığılma (net yön) sınırıdır.
  * Kâr / zararın büyük kısmı piyasa yönünden geliyor (15–28 Kas gerçek: short +17,7 $, long −6,2 $). Dönem göstergesi ham ortalamaya
    bakarsa piyasayı ölçer; bu yüzden YÖN DENGELİ ortalama (long ortalaması ile short ortalamasının ortalaması) kullanılır.
  * Kanıt düzeyi 'pilot' (166 işlem +11,4 $ ama stoplar tek başına −22,5 $; en iyi 3 hariç eksi).

CEPLER
  cekirdek : seçimli kopya (kaldirac/secim.py; trader 14 g ortalaması > secim_min_ort). Dönem anahtarı kapalıyken eşzamanlı pozisyon
             sınırı secim_maks_poz × cekirdek_poz_kat_kapali, net yön sınırı cekirdek_net_kapali; açıkken ayardaki değerler.
             Boy değişmez (pozisyon başı teminat hep kasa × secim_marj_oran / secim_maks_poz).
  bant     : 28 Kas'ta %1 eşiğinin elediği trader'lar (ortalama bant_alt .. secim_min_ort arası). Gölgede 'sb' etiketiyle ölçülür;
             gerçek giriş YALNIZ bandın kendi anahtarı açıkken, en çok bant_maks_poz pozisyon, net zarar −bant_butce $'da durur.
             (28 Kas 00:20 kaydındaki "geri alma ölçütü"nün kendiliğinden işleyen hali.)

DÖNEM ANAHTARI (gosterge_hesapla): gölgenin KOL kolu (masanın ikizi; 1 Ara: 'canli' -> 'ana', aktif çıkış 28 Kas'tan beri canlıda), fiyat getirisi (sonuc / kaldirac), son `gun` gün; hâlâ açık
kollar anlık değerle. Açılma: yeterli gölge / coin, iki yönde de yeterli gölge, yön dengeli ortalama > 0 VE en çok kazandıran 3 coin
çıkınca da > 0. Açıkken yön dengeli ortalama ≤ 0 olunca kapanır. `kal_cep.aktif` False -> masa 28 Kas öncesi gibi.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import statistics as st
import time
from pathlib import Path

log = logging.getLogger("kaldirac.cep")
META = "kal_cep_gosterge"
BANT = "bant"
LISTE = "liste"
ETIKET = f'"cep": "{BANT}"'
# 1 Ara (dış göz / Neon, doğrulandı): 28 Kas 17:25'te canlı masa aktif çıkışa geçti; ikizi 'ana' kolu. 'canli' kolu eski kuralı
# (yalnız ayna + %15 stop) ölçmeye devam ediyordu ve dönem anahtarı / net yön sınırı yanlış ikize göre veriliyordu.
KOL = "ana"


def _ozet(rows: list[tuple[float, str, str]], C: dict, ad: str, onceki_acik: bool) -> dict:
    """rows: (fiyat getirisi, coin, yön). Döner: n, coin, ort, dengeli, haric3, acik."""
    n = len(rows)
    ck: dict[str, list[float]] = {}
    for y, coin, _ in rows:
        ck.setdefault(coin, []).append(y)
    L = [y for y, _, yon in rows if yon == "long"]
    S = [y for y, _, yon in rows if yon != "long"]
    ort = st.fmean(y for y, _, _ in rows) if rows else None
    az = min(len(L), len(S))
    dengeli = (st.fmean(L) + st.fmean(S)) / 2 if L and S else None
    en = sorted(ck, key=lambda c: -sum(ck[c]))[:3]
    kalan = [y for y, coin, _ in rows if coin not in en]
    haric3 = st.fmean(kalan) if kalan else None
    min_n, min_coin = int(C[f"{ad}_min_n"]), int(C[f"{ad}_min_coin"])
    yeter = n >= min_n and len(ck) >= min_coin and az >= float(C["min_yon_pay"]) * n
    if onceki_acik:
        acik = bool(n >= min_n // 2 and dengeli is not None and dengeli > 0)
    else:
        acik = bool(yeter and dengeli is not None and dengeli > 0 and haric3 is not None and haric3 > 0)
    return {"n": n, "coin": len(ck), "long": len(L), "short": len(S), "ort": ort, "dengeli": dengeli, "haric3": haric3,
            "yeter": yeter, "acik": acik}


IKIZ_DUZELTME_TS = time.mktime((2026, 12, 2, 13, 12, 0, 0, 0, -1))   # motor.py: masaya olayın kopyası verilmeye başlandı


def _ikiz_bozuk(acilis_ts, lab_kaldirac, ekstra) -> bool:
    """2 Ara 13:12 öncesi, masanın işlediği sinyalin gölgesi trader kaldıracı yerine secim_kaldirac (2x) ile açıldıysa True."""
    try:
        if not acilis_ts or float(acilis_ts) >= IKIZ_DUZELTME_TS or not ekstra:
            return False
        tk = float((json.loads(ekstra) or {}).get("kaldirac") or 0)
        lk = float(lab_kaldirac or 1)
        return tk > 0 and abs(lk - 2.0) < 0.01 and lk < min(tk, 5.0) - 0.01
    except (ValueError, TypeError):
        return False


def gosterge_hesapla(yol: Path, C: dict, onceki: dict | None = None, simdi: float | None = None) -> dict:
    """Dönem göstergesi (salt okunur; iş parçacığında). Gölge açılışındaki etiketler: durum_json.secili (çekirdek), .sb (bant)."""
    from ..sim import Dolum
    now = simdi or time.time()
    bas = now - float(C["gun"]) * 86400
    dolum = Dolum()
    taker = float(dolum.kal.d["hl_taker_pct"]) / 100
    R: dict[str, list[tuple[float, str, str]]] = {"cekirdek": [], BANT: []}
    # 5 Ara: YÖN ANAHTARI — kopyalanan kümenin (seçili + bant) son yon_gun günlük gölgeleri, yön başına
    yon_gun = max(0.5, min(float(C.get("yon_gun") or 5.0), float(C["gun"])))
    yon_bas = now - yon_gun * 86400
    Y: dict[str, list[float]] = {"long": [], "short": []}

    def ekle(dj: dict, fiyat_getiri: float, coin: str, yon: str, ts: float = 0.0):
        if str(coin).startswith(("#", "@")) or ":" in str(coin):
            return
        y = max(-0.5, min(0.5, fiyat_getiri))
        if (dj.get("secili") or dj.get("sb")) and float(ts or 0) >= yon_bas:
            Y["long" if yon == "long" else "short"].append(y)
        if dj.get("secili"):
            R["cekirdek"].append((y, coin, yon))
        elif dj.get("sb"):
            R[BANT].append((y, coin, yon))

    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30)
    try:
        c.row_factory = sqlite3.Row
        gor = set()
        for r in c.execute(
                """SELECT l.pozisyon_id pid, l.sonuc, l.acilis_ts, p.varlik, p.yon, p.kaldirac, p.durum_json, p.sinyal_id, s.ekstra FROM lab_sonuc l
                   JOIN pozisyon p ON p.id=l.pozisyon_id LEFT JOIN sinyal s ON s.id=p.sinyal_id
                   WHERE l.taraf='kaldirac' AND l.kol=? AND l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL AND l.acilis_ts>=?
                     AND l.acilis_ts<=?""", (KOL, bas, now)):
            gor.add(r["pid"])
            try:
                if _ikiz_bozuk(r["acilis_ts"], r["kaldirac"], r["ekstra"]):
                    # 3 Ara: kopyalanan sinyalin 2 Ara 13:12 öncesi ikizi yanlış kaldıraçla (2x) açılmış -> stopu gevşek, sonucu şişkin
                    # (n140 +%1,48; temiz küme −%0,01). Yerine GERÇEK işlemin sonucu (net, ücret dahil) konur; gerçek yoksa satır atlanır.
                    g = c.execute("SELECT pnl, notional FROM pozisyon WHERE sinyal_id=? AND taraf='kaldirac' AND defter='ana' AND gercek=1"
                                  " AND durum='kapali' AND notional<>0", (r["sinyal_id"],)).fetchone()
                    if g and g["pnl"] is not None:
                        ekle(json.loads(r["durum_json"] or "{}"), float(g["pnl"]) / abs(float(g["notional"])), r["varlik"], r["yon"], r["acilis_ts"])
                    continue
                ekle(json.loads(r["durum_json"] or "{}"), float(r["sonuc"]) / float(r["kaldirac"] or 1), r["varlik"], r["yon"], r["acilis_ts"])
            except (ValueError, TypeError):
                continue
        for r in c.execute(
                """SELECT p.id pid, p.varlik, p.yon, p.kaldirac, p.giris_fiyat, p.son_fiyat, p.durum_json, p.acilis_ts, s.ekstra FROM pozisyon p
                   LEFT JOIN sinyal s ON s.id=p.sinyal_id
                   WHERE p.taraf='kaldirac' AND p.defter='lab' AND p.durum='acik' AND p.acilis_ts>=? AND p.acilis_ts<=?""", (bas, now)):
            if r["pid"] in gor or not r["giris_fiyat"] or not r["son_fiyat"] or _ikiz_bozuk(r["acilis_ts"], r["kaldirac"], r["ekstra"]):
                continue
            try:
                dj = json.loads(r["durum_json"] or "{}")
                d = (dj.get("kollar") or {}).get(KOL)
                if not d or d.get("b") or not (dj.get("secili") or dj.get("sb")):
                    continue
                lev = float(r["kaldirac"] or 1)
                yon = 1 if r["yon"] == "long" else -1
                r_acik = (float(r["son_fiyat"]) / float(r["giris_fiyat"]) - 1) * yon * lev
                maliyet = lev * (2 * taker + dolum.hl_makas_bps(r["varlik"]) / 1e4) + float(dj.get("fnd") or 0)
                deger = float(d.get("g") or 0) + float(d.get("k", 1.0)) * r_acik - maliyet
                ekle(dj, deger / lev, r["varlik"], r["yon"], r["acilis_ts"])
            except (ValueError, TypeError):
                continue
    finally:
        c.close()
    onceki = onceki or {}
    min_n = int(C.get("yon_min_n") or 30)
    yon = {"gun": yon_gun}
    for ad in ("long", "short"):
        L = Y[ad]
        ort = st.fmean(L) if L else None
        # yeterli gölge yokken anahtar AÇIK sayılır (kanıt yokken kısıtlama yok); varken ortalama > 0 ise açık
        yon[ad] = {"n": len(L), "ort": ort, "acik": bool(len(L) < min_n or (ort is not None and ort > 0))}
    return {"ts": now, "gun": float(C["gun"]), "yon": yon,
            **{ad: _ozet(R[ad], C, ad, bool((onceki.get(ad) or {}).get("acik"))) for ad in ("cekirdek", BANT)}}


class KalCep:
    def __init__(self, m):
        self.m = m
        d = m.db.meta(META) or {}
        self.durum: dict = d if isinstance(d, dict) else {}
        self.say: dict[str, int] = {}

    @property
    def C(self) -> dict:
        return self.m.ayar["kal_cep"]

    def aktif(self) -> bool:
        return bool(self.C.get("aktif"))

    def anahtar(self, ad: str) -> bool:
        d = self.durum.get(ad) or {}
        taze = time.time() - float(self.durum.get("ts") or 0) < max(7200.0, 4 * float(self.C.get("yenile_sn") or 1800))
        return bool(d.get("acik")) and taze

    # ---- çekirdek: sayı ve net yön sınırları
    def poz_siniri(self, ayar_n: int) -> int:
        if not self.aktif() or self.anahtar("cekirdek"):
            return int(ayar_n)
        return max(1, int(round(int(ayar_n) * float(self.C.get("cekirdek_poz_kat_kapali") or 1.0))))

    def net_siniri(self, ayar_net: int) -> int:
        if not self.aktif() or self.anahtar("cekirdek"):
            return int(ayar_net)
        return max(1, min(int(ayar_net), int(self.C.get("cekirdek_net_kapali") or ayar_net)))

    # ---- yön anahtarı (5 Ara)
    def yon_kat(self, yon: str) -> float:
        """Bu yöndeki yeni seçimli kopyanın boy çarpanı. Yön anahtarı kapalıysa (son yon_gun günde kopyalanan kümenin o yöndeki gölge
        ortalaması ≤ 0) yon_kapali_kat; açıksa, gösterge bayatsa ya da özellik kapalıysa 1,0."""
        if not self.aktif() or not self.C.get("yon_aktif"):
            return 1.0
        d = (self.durum.get("yon") or {}).get("long" if yon == "long" else "short") or {}
        taze = time.time() - float(self.durum.get("ts") or 0) < max(7200.0, 4 * float(self.C.get("yenile_sn") or 1800))
        if not taze or d.get("acik") is not False:
            return 1.0
        return max(0.05, min(1.0, float(self.C.get("yon_kapali_kat") or 1.0)))

    # ---- bant cebi
    def bant_aktif(self) -> bool:
        return self.aktif() and bool(self.C.get("bant_aktif"))

    def _satirlar(self) -> list[dict]:
        bas = float(self.C.get("bant_bas_ts") or 0)
        if not bas:
            bas = float(self.m.db.meta("kal_cep_bant_bas") or 0)
            if not bas:
                bas = time.time()
                self.m.db.meta_yaz("kal_cep_bant_bas", bas)
        gm = 1 if self.m.ayar.get("genel.mod_kaldirac") == "gercek" else 0
        return self.m.db.q("SELECT durum, pnl, yon, giris_fiyat, son_fiyat, kalan FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                           " AND gercek=? AND acilis_ts>=? AND durum IN ('acik','aciliyor','belirsiz','kapali') AND durum_json LIKE ?",
                           (gm, bas - 1, f"%{ETIKET}%"))

    def butce(self) -> dict:
        P = self._satirlar()
        return {"kapanan": sum(1 for p in P if p["durum"] == "kapali"),
                "net": sum(float(p["pnl"] or 0) for p in P if p["durum"] == "kapali"),
                "acik": sum(1 for p in P if p["durum"] != "kapali"),
                # 6 Ara (Neon, doğrulandı): bant bütçesi açık pozisyonların zararını saymıyordu (liste cebi sayıyor)
                "acik_zarar": sum(self._acik_zarar(p) for p in P if p["durum"] != "kapali")}

    def bant(self) -> str | None:
        """Bant cebinden yeni giriş yapılabilir mi. Döner: None = evet; aksi halde atlama nedeni."""
        C = self.C
        if not self.bant_aktif():
            return "secim_disi"
        if not self.anahtar(BANT):
            return "bant_kapali"
        b = self.butce()
        if b["net"] + b.get("acik_zarar", 0.0) <= -float(C["bant_butce"]):
            if b["net"] <= -float(C["bant_butce"]) and not self.m.db.meta("kal_cep_bant_durdu"):
                self.m.db.meta_yaz("kal_cep_bant_durdu", time.time())
                self.m.db.olay("uyari", f"Kaldıraç bant cebi durdu: {b['kapanan']} işlem, net {b['net']:+.2f} $ (bütçe −{float(C['bant_butce']):g} $). "
                                        "Yeniden başlatmak için kal_cep.bant_bas_ts bugüne çekilir.", taraf="kaldirac", onem=3)
            return "bant_butce"
        if b["acik"] >= int(C["bant_maks_poz"]):
            return "bant_dolu"
        return None

    # ---- liste cebi (3 Ara): elle izleme listesindeki cüzdanların basit kopyası
    def liste_aktif(self) -> bool:
        return bool(self.C.get("liste_aktif"))

    def liste_kimlik(self) -> set:
        return {str(a).strip().lower() for a in (self.m.ayar.get("lab_kaldirac.elle_izle") or ())
                if str(a).strip().lower().startswith("0x")}

    def liste_uye(self, t: dict) -> bool:
        return (self.liste_aktif() and t.get("durum") in ("izleniyor", "aday", "oda", "deneme")
                and str(t.get("kimlik") or "").lower() in self.liste_kimlik())

    def _liste_satirlar(self) -> list[dict]:
        bas = float(self.C.get("liste_bas_ts") or 0)
        if not bas:
            bas = float(self.m.db.meta("kal_cep_liste_bas") or 0)
            if not bas:
                bas = time.time()
                self.m.db.meta_yaz("kal_cep_liste_bas", bas)
        gm = 1 if self.m.ayar.get("genel.mod_kaldirac") == "gercek" else 0
        return self.m.db.q("SELECT durum, pnl, yon, trader_id, varlik, giris_fiyat, son_fiyat, kalan FROM pozisyon WHERE taraf='kaldirac'"
                           " AND defter='ana' AND gercek=? AND acilis_ts>=? AND durum IN ('acik','aciliyor','belirsiz','kapali')"
                           " AND durum_json LIKE ?", (gm, bas - 1, f'%"cep": "{LISTE}"%'))

    @staticmethod
    def _acik_zarar(p: dict) -> float:
        """Açık pozisyonun gerçekleşmemiş ZARARI ($, ≤ 0); kârdaki açık pozisyon bütçeyi rahatlatmaz."""
        try:
            g, s, k = float(p["giris_fiyat"] or 0), float(p["son_fiyat"] or 0), float(p["kalan"] or 0)
            if p["durum"] != "acik" or g <= 0 or s <= 0:
                return 0.0
            return min(0.0, (s - g) * k * (1 if p["yon"] == "long" else -1))
        except (TypeError, ValueError):
            return 0.0

    def liste_butce(self, P: list[dict] | None = None, trader_id: int | None = None) -> dict:
        P = self._liste_satirlar() if P is None else P
        if trader_id is not None:
            P = [p for p in P if p["trader_id"] == trader_id]
        ac = [p for p in P if p["durum"] != "kapali"]
        return {"kapanan": sum(1 for p in P if p["durum"] == "kapali"),
                "net": sum(float(p["pnl"] or 0) for p in P if p["durum"] == "kapali"),
                "acik": len(ac), "acik_zarar": sum(self._acik_zarar(p) for p in ac),
                "long": sum(1 for p in ac if p["yon"] == "long"), "short": sum(1 for p in ac if p["yon"] != "long")}

    def liste(self, t: dict) -> str | None:
        """Liste cebinden bu trader için yeni giriş yapılabilir mi. Döner: None = evet; aksi halde atlama nedeni."""
        C = self.C
        P = self._liste_satirlar()
        b = self.liste_butce(P)
        if b["net"] + b["acik_zarar"] <= -float(C["liste_butce"]):
            if b["net"] <= -float(C["liste_butce"]) and not self.m.db.meta("kal_cep_liste_durdu"):
                self.m.db.meta_yaz("kal_cep_liste_durdu", time.time())
                self.m.db.olay("uyari", f"Kaldıraç liste cebi durdu: {b['kapanan']} işlem, net {b['net']:+.2f} $ (bütçe −{float(C['liste_butce']):g} $). "
                                        "Yeniden başlatmak için kal_cep.liste_bas_ts bugüne çekilir.", taraf="kaldirac", onem=3)
            return "liste_butce"
        if b["acik"] >= int(C["liste_maks_poz"]):
            return "liste_dolu"
        bt = self.liste_butce(P, t["id"])
        if bt["net"] + bt["acik_zarar"] <= -float(C["liste_trader_butce"]):
            return "liste_trader_butce"
        if bt["acik"] >= int(C["liste_trader_maks"]):
            return "liste_trader_dolu"
        return None

    # ---- dönem göstergesi
    async def guncelle(self):
        if not self.aktif():
            return
        onceki = self.durum
        yeni = await asyncio.to_thread(gosterge_hesapla, self.m.db.yol, dict(self.C), onceki)
        for ad, etiket in (("cekirdek", "Kaldıraç çekirdek cep"), (BANT, "Kaldıraç bant cebi")):
            a, b = bool((onceki.get(ad) or {}).get("acik")), bool(yeni[ad]["acik"])
            if a != b:
                d = yeni[ad]
                self.m.db.olay("karar", f"{etiket}: dönem anahtarı {'AÇILDI' if b else 'KAPANDI'} · son {yeni['gun']:g} gün gölge n{d['n']} / "
                                        f"{d['coin']} coin, yön dengeli ort {(d['dengeli'] or 0) * 100:+.2f}%, en iyi 3 coin hariç "
                                        f"{(d['haric3'] or 0) * 100:+.2f}%", taraf="kaldirac", onem=2)
                log.info("kaldıraç cep %s: anahtar %s (n%d dengeli %s)", ad, "açıldı" if b else "kapandı", d["n"], d["dengeli"])
        if self.C.get("yon_aktif"):
            for ad in ("long", "short"):
                eski_d, yeni_d = (onceki.get("yon") or {}).get(ad) or {}, (yeni.get("yon") or {}).get(ad) or {}
                a, b = eski_d.get("acik", True) is not False, yeni_d.get("acik", True) is not False
                if a != b:
                    self.m.db.olay("karar", f"Kaldıraç yön anahtarı: {ad} {'AÇILDI (tam boy)' if b else 'KAPANDI (en küçük boy)'} · son "
                                            f"{yeni['yon']['gun']:g} gün gölge n{yeni_d.get('n')}, ort {(yeni_d.get('ort') or 0) * 100:+.2f}%",
                                   taraf="kaldirac", onem=2)
                    log.info("kaldıraç yön anahtarı %s: %s (n%s ort %s)", ad, "açıldı" if b else "kapandı", yeni_d.get("n"), yeni_d.get("ort"))
        self.durum = yeni
        self.m.db.meta_yaz(META, yeni)

    def ozet(self) -> dict:
        out = {"aktif": self.aktif(), "ts": self.durum.get("ts"), "say": dict(self.say)}
        for ad in ("cekirdek", BANT):
            d = self.durum.get(ad) or {}
            out[ad] = {"anahtar": self.anahtar(ad), **{k: d.get(k) for k in ("n", "coin", "long", "short", "ort", "dengeli", "haric3")}}
        y = self.durum.get("yon") or {}
        out["yon"] = {"aktif": bool(self.C.get("yon_aktif")), "gun": y.get("gun"),
                      **{ad: {**{k: (y.get(ad) or {}).get(k) for k in ("n", "ort", "acik")}, "kat": self.yon_kat(ad)} for ad in ("long", "short")}}
        if self.aktif():
            k = self.m.ayar["kaldirac"]
            out["cekirdek"]["poz_siniri"] = self.poz_siniri(int(k["secim_maks_poz"]))
            out["cekirdek"]["net_siniri"] = self.net_siniri(int(k["secim_net"]))
            try:
                out[BANT]["butce"] = self.butce()
            except Exception:  # noqa: BLE001
                pass
        out[LISTE] = {"aktif": self.liste_aktif(), "cuzdan": len(self.liste_kimlik()), "boy_pct": self.C.get("liste_boy_pct")}
        if self.liste_aktif():
            try:
                out[LISTE]["butce"] = self.liste_butce()
            except Exception:  # noqa: BLE001
                pass
        return out
