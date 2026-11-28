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

DÖNEM ANAHTARI (gosterge_hesapla): gölgenin 'canli' kolu (masanın ikizi), fiyat getirisi (sonuc / kaldirac), son `gun` gün; hâlâ açık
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
ETIKET = f'"cep": "{BANT}"'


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


def gosterge_hesapla(yol: Path, C: dict, onceki: dict | None = None, simdi: float | None = None) -> dict:
    """Dönem göstergesi (salt okunur; iş parçacığında). Gölge açılışındaki etiketler: durum_json.secili (çekirdek), .sb (bant)."""
    from ..sim import Dolum
    now = simdi or time.time()
    bas = now - float(C["gun"]) * 86400
    dolum = Dolum()
    taker = float(dolum.kal.d["hl_taker_pct"]) / 100
    R: dict[str, list[tuple[float, str, str]]] = {"cekirdek": [], BANT: []}

    def ekle(dj: dict, fiyat_getiri: float, coin: str, yon: str):
        if str(coin).startswith(("#", "@")) or ":" in str(coin):
            return
        y = max(-0.5, min(0.5, fiyat_getiri))
        if dj.get("secili"):
            R["cekirdek"].append((y, coin, yon))
        elif dj.get("sb"):
            R[BANT].append((y, coin, yon))

    c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30)
    try:
        c.row_factory = sqlite3.Row
        gor = set()
        for r in c.execute(
                """SELECT l.pozisyon_id pid, l.sonuc, p.varlik, p.yon, p.kaldirac, p.durum_json FROM lab_sonuc l
                   JOIN pozisyon p ON p.id=l.pozisyon_id
                   WHERE l.taraf='kaldirac' AND l.kol='canli' AND l.kaynak<>'gecmis' AND l.sonuc IS NOT NULL AND l.acilis_ts>=?
                     AND l.acilis_ts<=?""", (bas, now)):
            gor.add(r["pid"])
            try:
                ekle(json.loads(r["durum_json"] or "{}"), float(r["sonuc"]) / float(r["kaldirac"] or 1), r["varlik"], r["yon"])
            except (ValueError, TypeError):
                continue
        for r in c.execute(
                """SELECT id pid, varlik, yon, kaldirac, giris_fiyat, son_fiyat, durum_json FROM pozisyon
                   WHERE taraf='kaldirac' AND defter='lab' AND durum='acik' AND acilis_ts>=? AND acilis_ts<=?""", (bas, now)):
            if r["pid"] in gor or not r["giris_fiyat"] or not r["son_fiyat"]:
                continue
            try:
                dj = json.loads(r["durum_json"] or "{}")
                d = (dj.get("kollar") or {}).get("canli")
                if not d or d.get("b") or not (dj.get("secili") or dj.get("sb")):
                    continue
                lev = float(r["kaldirac"] or 1)
                yon = 1 if r["yon"] == "long" else -1
                r_acik = (float(r["son_fiyat"]) / float(r["giris_fiyat"]) - 1) * yon * lev
                maliyet = lev * (2 * taker + dolum.hl_makas_bps(r["varlik"]) / 1e4) + float(dj.get("fnd") or 0)
                deger = float(d.get("g") or 0) + float(d.get("k", 1.0)) * r_acik - maliyet
                ekle(dj, deger / lev, r["varlik"], r["yon"])
            except (ValueError, TypeError):
                continue
    finally:
        c.close()
    onceki = onceki or {}
    return {"ts": now, "gun": float(C["gun"]),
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
        return self.m.db.q("SELECT durum, pnl FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=? AND acilis_ts>=?"
                           " AND durum IN ('acik','aciliyor','belirsiz','kapali') AND durum_json LIKE ?", (gm, bas - 1, f"%{ETIKET}%"))

    def butce(self) -> dict:
        P = self._satirlar()
        return {"kapanan": sum(1 for p in P if p["durum"] == "kapali"),
                "net": sum(float(p["pnl"] or 0) for p in P if p["durum"] == "kapali"),
                "acik": sum(1 for p in P if p["durum"] != "kapali")}

    def bant(self) -> str | None:
        """Bant cebinden yeni giriş yapılabilir mi. Döner: None = evet; aksi halde atlama nedeni."""
        C = self.C
        if not self.bant_aktif():
            return "secim_disi"
        if not self.anahtar(BANT):
            return "bant_kapali"
        b = self.butce()
        if b["net"] <= -float(C["bant_butce"]):
            if not self.m.db.meta("kal_cep_bant_durdu"):
                self.m.db.meta_yaz("kal_cep_bant_durdu", time.time())
                self.m.db.olay("uyari", f"Kaldıraç bant cebi durdu: {b['kapanan']} işlem, net {b['net']:+.2f} $ (bütçe −{float(C['bant_butce']):g} $). "
                                        "Yeniden başlatmak için kal_cep.bant_bas_ts bugüne çekilir.", taraf="kaldirac", onem=3)
            return "bant_butce"
        if b["acik"] >= int(C["bant_maks_poz"]):
            return "bant_dolu"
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
        self.durum = yeni
        self.m.db.meta_yaz(META, yeni)

    def ozet(self) -> dict:
        out = {"aktif": self.aktif(), "ts": self.durum.get("ts"), "say": dict(self.say)}
        for ad in ("cekirdek", BANT):
            d = self.durum.get(ad) or {}
            out[ad] = {"anahtar": self.anahtar(ad), **{k: d.get(k) for k in ("n", "coin", "long", "short", "ort", "dengeli", "haric3")}}
        if self.aktif():
            k = self.m.ayar["kaldirac"]
            out["cekirdek"]["poz_siniri"] = self.poz_siniri(int(k["secim_maks_poz"]))
            out["cekirdek"]["net_siniri"] = self.net_siniri(int(k["secim_net"]))
            try:
                out[BANT]["butce"] = self.butce()
            except Exception:  # noqa: BLE001
                pass
        return out
