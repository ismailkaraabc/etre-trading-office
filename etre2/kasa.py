"""Kasa: iki taraf (spot SOL, kaldıraç USD/USDC) için nakit, açık değer, toplam, işlem tutarı eğrisi, para çekme.

Muhasebe (her taraf, her mod ayrı: sim | gercek):
  spot   (SOL): nakit = hareketler + Σ(gelen − maliyet − ücret) − açık pozisyonların kilitli kirası
                kasa  = nakit + açık değer (kalan token × son fiyat) + kilitli kira (kapanınca geri gelir)
  kaldıraç (USD): kasa = hareketler + Σ gerçekleşen kâr/zarar (ücret ve funding dahil) + açık pozisyonların anlık kârı
                serbest = kasa − açık teminatlar
Gerçek modda spot nakdi zincirdeki bakiyedir (doğruluk kaynağı); sim aynı formülü kâğıt üzerinde işletir.

İşlem tutarı: tutar_$ = ref_islem × (min(kasa, tavan) / ref_kasa) ^ us   (us < 1: kasa büyüdükçe azalan oranla büyür)
  örn. ref 200$ -> 5,2$ ; 1.000$ -> ~20,6$ ; 10.000$ -> ~151$ ; sonrası sabit (fazlası "fazla para").
"""
from __future__ import annotations

import logging
import time

from .yardim import gun_basi

log = logging.getLogger("kasa")
TARAFLAR = ("spot", "kaldirac")


class Kasa:
    def __init__(self, ayar, db, fiyat):
        self.ayar, self.db, self.fiyat = ayar, db, fiyat
        self.zincir_bakiye: dict[str, float | None] = {"spot": None, "kaldirac": None}

    def mod(self, taraf: str) -> str:
        return self.ayar.get(f"genel.mod_{taraf}", "sim")

    def birim(self, taraf: str) -> str:
        return "SOL" if taraf == "spot" else "USD"

    # ------------------------------------------------------------------ başlangıç
    def baslat(self, taraf: str, mod: str | None = None):
        """Bu taraf+mod için hiç hareket yoksa başlangıç yatırımını yazar (sim: 2 SOL karşılığı)."""
        mod = mod or self.mod(taraf)
        if self.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf=? AND mod=?", (taraf, mod), 0):
            return
        if mod != "sim":
            return
        sol = float(self.ayar.get("genel.baslangic_sol", 2.0))
        su = self.fiyat.sol_usd_hizli()
        self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf=taraf, tur="yatirma", sol=sol, usd=sol * su, mod=mod,
                                          notlar=f"başlangıç {sol:g} SOL (SOL {su:.2f}$)"))
        log.info("%s kasası başlatıldı: %s SOL (%s)", taraf, sol, mod)

    # ------------------------------------------------------------------ durum
    def ozet(self, taraf: str, mod: str | None = None) -> dict:
        mod = mod or self.mod(taraf)
        gercek = 1 if mod == "gercek" else 0
        su = self.fiyat.sol_usd_hizli()
        har = self.db.one("SELECT COALESCE(SUM(sol),0) s, COALESCE(SUM(usd),0) u FROM kasa_hareket WHERE taraf=? AND mod=?",
                          (taraf, mod)) or {"s": 0, "u": 0}
        yatirilan = self.db.one("SELECT COALESCE(SUM(sol),0) s, COALESCE(SUM(usd),0) u FROM kasa_hareket"
                                " WHERE taraf=? AND mod=? AND tur='yatirma'", (taraf, mod)) or {"s": 0, "u": 0}
        cekilen = self.db.one("SELECT COALESCE(-SUM(sol),0) s, COALESCE(-SUM(usd),0) u FROM kasa_hareket"
                              " WHERE taraf=? AND mod=? AND tur='cekim'", (taraf, mod)) or {"s": 0, "u": 0}
        acik = self.db.q("SELECT * FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='acik' AND gercek=?",
                         (taraf, gercek))
        kap = self.db.one("SELECT COALESCE(SUM(gelen - maliyet - ucret - funding),0) net, COUNT(*) n FROM pozisyon"
                          " WHERE taraf=? AND defter='ana' AND durum='kapali' AND gercek=?", (taraf, gercek))
        if taraf == "spot":
            acik_akis = sum((p["gelen"] or 0) - (p["maliyet"] or 0) - (p["ucret"] or 0) for p in acik)
            kilit_kira = sum(p["kira"] or 0 for p in acik)
            nakit = har["s"] + (kap["net"] or 0) + acik_akis - kilit_kira
            acik_deger = sum((p["kalan"] or 0) * (p["son_fiyat"] or p["giris_fiyat"] or 0) / su for p in acik) if su else 0
            if gercek and self.zincir_bakiye["spot"] is not None:
                nakit = self.zincir_bakiye["spot"]
            toplam = nakit + acik_deger + kilit_kira
            toplam_usd = toplam * su
            serbest = nakit - float(self.ayar.get("boyut.rezerv_sol"))
            yat, cek = yatirilan["s"], cekilen["s"]
        else:
            # kaldıraç: maliyet = teminat, gelen = kapanan kısımdan geri dönen teminat + gerçekleşen kâr
            acik_pnl = sum(_hl_acik_pnl(p) for p in acik)
            teminat = sum((p["maliyet"] or 0) * _kalan_oran(p) for p in acik)
            acik_akis = sum((p["gelen"] or 0) - (p["maliyet"] or 0) * (1 - _kalan_oran(p)) - (p["ucret"] or 0)
                            - (p["funding"] or 0) for p in acik)
            toplam_usd = har["u"] + (kap["net"] or 0) + acik_akis + acik_pnl
            toplam = toplam_usd / su if su else 0
            nakit = toplam_usd - teminat - acik_pnl
            acik_deger = teminat + acik_pnl
            kilit_kira = 0.0
            serbest = nakit
            yat, cek = yatirilan["u"], cekilen["u"]
        tavan = float(self.ayar.get("boyut.tavan_kasa_usd"))
        fazla_usd = max(0.0, toplam_usd - tavan)
        net_yat = (yat - cek)
        kz = (toplam if taraf == "spot" else toplam_usd) - net_yat
        return {"taraf": taraf, "mod": mod, "birim": self.birim(taraf), "sol_usd": su,
                "toplam": toplam, "toplam_usd": toplam_usd, "nakit": nakit, "acik_deger": acik_deger,
                "kilit_kira": kilit_kira, "serbest": serbest, "acik_n": len(acik), "kapali_n": kap["n"] or 0,
                "yatirilan": yat, "cekilen": cek, "kar_zarar": kz,
                "kar_zarar_pct": kz / net_yat if net_yat > 0 else 0.0, "fazla_usd": fazla_usd,
                "islem_usd": self.islem_usd(toplam_usd)}

    def islem_usd(self, kasa_usd: float) -> float:
        b = self.ayar["boyut"]
        e = max(1.0, min(kasa_usd, float(b["tavan_kasa_usd"])))
        return float(b["ref_islem_usd"]) * (e / float(b["ref_kasa_usd"])) ** float(b["us"])

    def tutar(self, taraf: str, carpan: float = 1.0, deneme: bool = False,
              trader_id: int | None = None, bekleyen: dict | None = None) -> tuple[float, str | None]:
        """Yeni işlem tutarı (spot: SOL, kaldıraç: teminat USD) ve engel nedeni (None = uygun).
        deneme=True: deneme koltuğu işlemleri toplamı kasanın boyut.deneme_maks_oran katını geçemez.
        bekleyen (yalnız spot): masanın henüz pozisyona dönüşmemiş ayrılmış tutarları {"top", "deneme", "trader"};
        24 Eki: aynı anda gelen farklı token sinyalleri ve uçuştaki/belirsiz gerçek alımlar nakit ve tavanları
        birlikte aşabiliyordu (ayrılan tutar hiç sayılmıyordu)."""
        o = self.ozet(taraf)
        gm = 1 if o["mod"] == "gercek" else 0
        bk = bekleyen or {}
        if deneme:
            dm = self.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf=? AND defter='ana' AND deneme=1"
                             " AND durum IN ('acik','aciliyor','belirsiz') AND gercek=?", (taraf, gm), 0) or 0
            dm += bk.get("deneme", 0.0)
            tavan = (o["toplam"] if taraf == "spot" else o["toplam_usd"]) * float(self.ayar.get("boyut.deneme_maks_oran"))
        else:
            dm, tavan = 0.0, float("inf")
        kasa_top = o["toplam"] if taraf == "spot" else o["toplam_usd"]
        tm = (self.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf=? AND defter='ana' AND trader_id=?"
                          " AND durum IN ('acik','aciliyor','belirsiz') AND gercek=?", (taraf, trader_id, gm), 0)
              or 0) + bk.get("trader", 0.0) if trader_id is not None else 0.0
        t_tavan = kasa_top * float(self.ayar.get("boyut.trader_maks_oran") or 1)
        su = o["sol_usd"] or 1
        usd = self.islem_usd(o["toplam_usd"]) * carpan
        b = self.ayar["boyut"]
        # sonucu belirsiz / uçuştaki gerçek işlemler (zincir/borsa harcamayı göstermiş olabilir: ihtiyatlı) + masa ayrımları
        askida = (self.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf=? AND defter='ana'"
                              " AND durum IN ('aciliyor','belirsiz') AND gercek=?", (taraf, gm), 0) or 0) + bk.get("top", 0.0)
        if taraf == "spot":
            s = max(float(b["min_sol"]), usd / su)
            gerek = s + 0.0025
            if o["serbest"] - askida < gerek:
                return s, "nakit_yok"
            acik_maliyet = o["acik_deger"] + askida
            if acik_maliyet + s > o["toplam"] * float(b["maks_acik_oran"]):
                return s, "maruziyet"
            if dm + s > tavan:
                return s, "deneme_tavani"
            if trader_id is not None and tm + s > t_tavan:
                return s, "trader_tavani"
            return s, None
        marj = max(usd, float(self.ayar.get("kaldirac.min_notional_usd")) / max(1.0, float(self.ayar.get("kaldirac.maks_kaldirac"))))
        if o["serbest"] - askida < marj:
            return marj, "nakit_yok"
        if o["acik_deger"] + askida + marj > o["toplam_usd"] * float(b["maks_acik_oran"]):
            return marj, "maruziyet"
        mo = float(self.ayar.get("kaldirac.maks_marj_oran") or 0)     # 27 Eki: kaldıraç toplam teminat tavanı (0 = kapalı)
        if mo > 0 and self.kal_marj(gm) + askida + marj > o["toplam_usd"] * mo:
            return marj, "marj_tavani"
        if dm + marj > tavan:
            return marj, "deneme_tavani"
        if trader_id is not None and tm + marj > t_tavan:
            return marj, "trader_tavani"
        return marj, None

    def kal_marj(self, gm: int) -> float:
        """Kaldıraç ana defterde açık / uçuştaki pozisyonların toplam teminatı (kısmi kapanış oranıyla)."""
        return float(self.db.val("SELECT COALESCE(SUM(maliyet * kalan / COALESCE(NULLIF(miktar, 0), kalan, 1)), 0) FROM pozisyon"
                                 " WHERE taraf='kaldirac' AND defter='ana' AND durum IN ('acik','aciliyor','belirsiz')"
                                 " AND gercek=?", (gm,), 0) or 0)

    # ------------------------------------------------------------------ seri / bugün
    def seri_yaz(self):
        for t in TARAFLAR:
            o = self.ozet(t)
            self.db.x("INSERT INTO kasa_seri(ts,taraf,mod,deger,deger_usd,nakit,acik,sol_usd) VALUES (?,?,?,?,?,?,?,?)",
                      (time.time(), t, o["mod"], o["toplam"], o["toplam_usd"], o["nakit"], o["acik_deger"], o["sol_usd"]))
        self.db.meta_yaz("son_sol_usd", self.fiyat.sol_usd_hizli())

    def seri(self, taraf: str, saat: float = 168) -> list[dict]:
        return self.db.q("SELECT ts, deger, deger_usd FROM kasa_seri WHERE taraf=? AND mod=? AND ts>=? ORDER BY ts",
                         (taraf, self.mod(taraf), time.time() - saat * 3600))

    def bugun(self, taraf: str) -> dict:
        gercek = 1 if self.mod(taraf) == "gercek" else 0
        bas = gun_basi()
        r = self.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl),0) pnl, COALESCE(SUM(pnl > 0),0) kazanan,"
                        " COALESCE(SUM(maliyet),0) yatirilan FROM pozisyon WHERE taraf=? AND defter='ana' AND"
                        " durum='kapali' AND gercek=? AND kapanis_ts>=?", (taraf, gercek, bas))
        acilan = self.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=? AND acilis_ts>=?",
                             (taraf, gercek, bas), 0)
        return {**(r or {}), "acilan": acilan}

    # ------------------------------------------------------------------ para çekme
    def cekim_iste(self, taraf: str, sol: float | None, hedef: str, hepsi_fazla: bool = False) -> int:
        o = self.ozet(taraf)
        if hepsi_fazla:
            sol = o["fazla_usd"] / (o["sol_usd"] or 1)
        if not sol or sol <= 0:
            raise ValueError("çekilecek tutar yok")
        return self.db.ekle("cekim", dict(ts=time.time(), taraf=taraf, istenen_sol=float(sol), hedef=hedef,
                                          mod=self.mod(taraf), notlar="fazla para" if hepsi_fazla else None))

    def bekleyen_cekimler(self) -> list[dict]:
        return self.db.q("SELECT * FROM cekim WHERE durum IN ('bekliyor','kismi') ORDER BY ts")

    def cekim_kaydet(self, c: dict, gonderilen_sol: float, imza: str | None = None):
        """Gönderilen kısmı hareket olarak yazar; tamamlandıysa kapatır."""
        su = self.fiyat.sol_usd_hizli()
        self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf=c["taraf"], tur="cekim", sol=-gonderilen_sol,
                                          usd=-gonderilen_sol * su, mod=c["mod"], notlar=f"ana cüzdana #{c['id']}",
                                          imza=imza))
        top = (c["gonderilen_sol"] or 0) + gonderilen_sol
        import json
        imzalar = json.loads(c.get("imzalar") or "[]") + ([imza] if imza else [])
        durum = "tamam" if top >= c["istenen_sol"] - 1e-6 else "kismi"
        self.db.x("UPDATE cekim SET gonderilen_sol=?, durum=?, son_ts=?, imzalar=? WHERE id=?",
                  (top, durum, time.time(), json.dumps(imzalar), c["id"]))
        return durum

    def kira_geliri(self, taraf: str = "spot") -> float:
        return float(self.db.val("SELECT COALESCE(SUM(kira),0) FROM pozisyon WHERE taraf=? AND defter='ana'"
                                 " AND durum='kapali' AND gercek=?", (taraf, 1 if self.mod(taraf) == "gercek" else 0), 0))


def _kalan_oran(p: dict) -> float:
    m = p.get("miktar") or 0
    return (p.get("kalan") or 0) / m if m else 0.0


def _hl_acik_pnl(p: dict) -> float:
    """Açık kaldıraç pozisyonunun anlık kârı (USD): kalan boy × fiyat farkı × yön."""
    g, s, k = p.get("giris_fiyat") or 0, p.get("son_fiyat") or p.get("giris_fiyat") or 0, p.get("kalan") or 0
    yon = 1 if (p.get("yon") or "long") == "long" else -1
    return (s - g) * k * yon
