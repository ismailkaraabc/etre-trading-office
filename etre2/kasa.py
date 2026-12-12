"""Kasa: iki taraf (spot SOL ya da USDC — spot.birim; kaldıraç USD/USDC) için nakit, açık değer, toplam, işlem tutarı eğrisi, para çekme.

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


KAL_CEKIM_YOL = ("Hyperliquid çekimi elle yapılır: app.hyperliquid.xyz › Withdraw › Arbitrum USDC (ücret 1 $, ~5 dk). "
                 "Çekilebilir tutar hesaptaki serbest USDC'dir; açık pozisyonların teminatı çekilemez. Bot çekimi kendisi görür ve "
                 "kasaya çekim olarak yazar (zarar sayılmaz).")

SPOT_USDC_CEKIM_YOL = ("Spot kasası USDC: çekim elle yapılır (spot cüzdanını Phantom / Solflare'e ekleyip USDC'yi ana cüzdana "
                       "gönderin). Bot çekimi kendisi görür ve kasaya çekim olarak yazar (zarar sayılmaz). Cüzdanda gaz için "
                       "bir miktar SOL bırakın.")


class Kasa:
    def __init__(self, ayar, db, fiyat):
        self.ayar, self.db, self.fiyat = ayar, db, fiyat
        self.zincir_bakiye: dict[str, float | None] = {"spot": None, "kaldirac": None}

    def mod(self, taraf: str) -> str:
        return self.ayar.get(f"genel.mod_{taraf}", "sim")

    def birim(self, taraf: str) -> str:
        """Hesap birimi. 14 Kas (v3): spot kasası spot.birim ile SOL ya da USDC tutar (canlıda USDC: 19 Eki–13 Kas arasında
        spot kasa SOL cinsinden +%9,5 iken SOL 104 -> 80 $ düştüğü için dolar cinsinden −%16 oldu)."""
        if taraf != "spot":
            return "USD"
        return "USDC" if str(self.ayar.get("spot.birim") or "SOL").upper() == "USDC" else "SOL"

    def bu(self, taraf: str = "spot") -> float:
        """Hesap biriminin $ fiyatı: USDC / USD 1,0; SOL ise SOL fiyatı. Spot defterindeki bütün tutarlar (maliyet, gelen,
        ücret, kira, kasa_hareket.sol) hesap birimindedir; $ karşılığı = tutar × bu."""
        return self.fiyat.sol_usd_hizli() if self.birim(taraf) == "SOL" else 1.0

    def solden(self, sol: float, taraf: str = "spot") -> float:
        """SOL cinsinden bir tutarın (ağ ücreti, kira, tampon) hesap birimindeki karşılığı."""
        b = self.bu(taraf)
        return sol * self.fiyat.sol_usd_hizli() / b if b else sol

    # ------------------------------------------------------------------ başlangıç
    def baslat(self, taraf: str, mod: str | None = None):
        """Bu taraf+mod için hiç hareket yoksa başlangıç yatırımını yazar (sim: 2 SOL karşılığı)."""
        mod = mod or self.mod(taraf)
        if self.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf=? AND mod=?", (taraf, mod), 0):
            return
        if mod != "sim":
            return
        su = self.fiyat.sol_usd_hizli()
        bas_usd = float(self.ayar.get("genel.baslangic_usd") or 0)
        if bas_usd > 0:
            # v3: başlangıç $ olarak verilir; 'sol' sütunu hesap birimi tutarıdır (USDC'de $ ile aynı)
            b = self.bu(taraf) if taraf == "spot" else su
            self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf=taraf, tur="yatirma", sol=bas_usd / b if b else 0.0,
                                              usd=bas_usd, mod=mod, notlar=f"başlangıç {bas_usd:g} $ ({self.birim(taraf)})"))
            log.info("%s kasası başlatıldı: %s $ (%s)", taraf, bas_usd, mod)
            return
        sol = float(self.ayar.get("genel.baslangic_sol", 2.0))
        self.db.ekle("kasa_hareket", dict(ts=time.time(), taraf=taraf, tur="yatirma", sol=sol, usd=sol * su, mod=mod,
                                          notlar=f"başlangıç {sol:g} SOL (SOL {su:.2f}$)"))
        log.info("%s kasası başlatıldı: %s SOL (%s)", taraf, sol, mod)

    # ------------------------------------------------------------------ durum
    def ozet(self, taraf: str, mod: str | None = None) -> dict:
        mod = mod or self.mod(taraf)
        gercek = 1 if mod == "gercek" else 0
        sol_fiyat = self.fiyat.sol_usd_hizli()
        su = self.bu(taraf) if taraf == "spot" else sol_fiyat     # spot: hesap biriminin $ fiyatı (USDC'de 1,0)
        usdc = taraf == "spot" and self.birim("spot") == "USDC"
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
            # USDC kasada ağ ücreti / kira ayrı SOL gaz bakiyesinden ödenir: nakitten SOL rezervi ayrılmaz
            serbest = nakit - (0.0 if usdc else float(self.ayar.get("boyut.rezerv_sol")))
            # 8 Ara (Neon bulgusu, doğrulandı): SOL koruması USDC'deyken nakit = cüzdan SOL + park USDC'nin SOL karşılığı
            # (yurutucu.kasa_bakiye). Toplam doğru, ama park USDC ile alım / çekim yapılamaz: serbest yalnız harcanabilir SOL'dür
            # (önce 0,80 SOL cüzdanda 2,88 SOL serbest görünüyordu -> nakit_yok, çekim ve gaz alarmı yanlış rakama bakıyordu).
            park_sol = 0.0
            if not usdc:
                from .spot import koruma as KR
                if gercek and self.zincir_bakiye["spot"] is not None and KR.SON["park_sol"] is not None:
                    park_sol = KR.SON["park_sol"]          # zincir nakdine eklenen değerin kendisi
                else:
                    park_sol = KR.park_usdc(self.db) / su if su else 0.0
                serbest -= park_sol
            yat, cek = yatirilan["s"], cekilen["s"]
        else:
            # kaldıraç: maliyet = teminat, gelen = kapanan kısımdan geri dönen teminat + gerçekleşen kâr
            acik_pnl = sum(_hl_acik_pnl(p) for p in acik)
            park_sol = 0.0
            teminat = sum((p["maliyet"] or 0) * _kalan_oran(p) for p in acik)
            acik_akis = sum((p["gelen"] or 0) - (p["maliyet"] or 0) * (1 - _kalan_oran(p)) - (p["ucret"] or 0)
                            - (p["funding"] or 0) for p in acik)
            toplam_usd = har["u"] + (kap["net"] or 0) + acik_akis + acik_pnl
            defter_usd = toplam_usd
            # 10 Kas: gerçek modda doğruluk kaynağı Hyperliquid hesap değeridir (spotta zincir bakiyesi gibi). Önceden gerçek
            # kasa "geçişteki değer + defter K/Z" idi: fonlama bizim tahminimiz, yatırma/çekme kayıtsız -> işlem tutarı gerçek
            # hesaptan sürüklenirdi. Fark hesap_mutabakat'ta uyarılır.
            if gercek and self.zincir_bakiye.get("kaldirac") is not None:
                toplam_usd = float(self.zincir_bakiye["kaldirac"])
            toplam = toplam_usd / su if su else 0
            nakit = toplam_usd - teminat - acik_pnl
            acik_deger = teminat + acik_pnl
            kilit_kira = 0.0
            serbest = nakit
            yat, cek = yatirilan["u"], cekilen["u"]
        fazla_usd = max(0.0, toplam_usd - self.tavan_usd())
        net_yat = (yat - cek)
        kz = (toplam if taraf == "spot" else toplam_usd) - net_yat
        return {"taraf": taraf, "mod": mod, "birim": self.birim(taraf), "sol_usd": su, "sol_fiyat": sol_fiyat, "park_sol": park_sol,
                "toplam": toplam, "toplam_usd": toplam_usd, "nakit": nakit, "acik_deger": acik_deger,
                "kilit_kira": kilit_kira, "serbest": serbest, "acik_n": len(acik), "kapali_n": kap["n"] or 0,
                "yatirilan": yat, "cekilen": cek, "kar_zarar": kz,
                "kar_zarar_pct": kz / net_yat if net_yat > 0 else 0.0, "fazla_usd": fazla_usd,
                "islem_usd": self.islem_usd(toplam_usd),
                # kaldıraç: defterden hesaplanan kasa (gerçek modda hesap değeriyle karşılaştırmak için)
                "defter_usd": defter_usd if taraf != "spot" else None}

    def tavan_usd(self) -> float:
        """Boy hesabında sayılan en büyük kasa. 9 Ara (kullanıcı: "10.000 $ sınırını kaldır, orada da büyümeye devam etsin"):
        boyut.tavan_kasa_usd 0 = sınırsız (kasa büyüdükçe işlem boyu da büyür; 'fazla para' oluşmaz)."""
        v = float(self.ayar.get("boyut.tavan_kasa_usd") or 0)
        return v if v > 0 else float("inf")

    def islem_usd(self, kasa_usd: float) -> float:
        b = self.ayar["boyut"]
        e = max(1.0, min(kasa_usd, self.tavan_usd()))
        return float(b["ref_islem_usd"]) * (e / float(b["ref_kasa_usd"])) ** float(b["us"])

    def tutar(self, taraf: str, carpan: float = 1.0, deneme: bool = False,
              trader_id: int | None = None, bekleyen: dict | None = None,
              oran: float | None = None, marj_tavani: bool = True, lik_usd: float = 0.0,
              lev: float | None = None, maruziyet: bool = True) -> tuple[float, str | None]:
        """Yeni işlem tutarı (spot: SOL, kaldıraç: teminat USD) ve engel nedeni (None = uygun).
        deneme=True: deneme koltuğu işlemleri toplamı kasanın boyut.deneme_maks_oran katını geçemez.
        bekleyen (yalnız spot): masanın henüz pozisyona dönüşmemiş ayrılmış tutarları {"top", "deneme", "trader"};
        24 Eki: aynı anda gelen farklı token sinyalleri ve uçuştaki/belirsiz gerçek alımlar nakit ve tavanları
        birlikte aşabiliyordu (ayrılan tutar hiç sayılmıyordu).
        oran (2 Kas, spot.kasa_pct): tutar = kasa (en çok boyut.tavan_kasa_usd) × oran; çarpan ve kasa üssü kullanılmaz.
        11 Kas (büyük kasa): spot tutarı en çok spot.maks_islem_usd ve token likiditesinin (lik_usd) spot.maks_lik_pct'i.
        10.000 $ kasada %8 = 800 $ -> 30k$ havuzun ~%2,7'si; giriş ve çıkış fiyatı kendi işlemimizle bozulurdu."""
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
        b = self.ayar["boyut"]
        if oran is not None:
            usd = min(o["toplam_usd"], self.tavan_usd()) * oran
        else:
            usd = self.islem_usd(o["toplam_usd"]) * carpan
        # sonucu belirsiz / uçuştaki gerçek işlemler (zincir/borsa harcamayı göstermiş olabilir: ihtiyatlı) + masa ayrımları
        askida = (self.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf=? AND defter='ana'"
                              " AND durum IN ('aciliyor','belirsiz') AND gercek=?", (taraf, gm), 0) or 0) + bk.get("top", 0.0)
        if taraf == "spot":
            mx = float(self.ayar.get("spot.maks_islem_usd") or 0)
            if mx > 0:
                usd = min(usd, mx)
            lp = float(self.ayar.get("spot.maks_lik_pct") or 0)
            if lp > 0 and lik_usd > 0:
                usd = min(usd, lik_usd * lp / 100)
            s = max(self.solden(float(b["min_sol"])), usd / su)
            # 12 Kas: gerçek alım (yurutucu.alim) bal − sol − 0,004 ≥ rezerv ister; boyutlama 0,0025 ile geçirip alımda
            # 'yetersiz bakiye' iptali oluyordu. 12 Kas akşam: sim de aynı tampon (sim/gerçek ayrımı kaldırıldı).
            gerek = s + self.solden(0.004)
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
        # 12 Kas akşam: en küçük emir tabanı işlemin GERÇEK kaldıracıyla (lev) hesaplanır; önceden maks_kaldirac ile bölünüp
        # masa sonradan teminatı büyütüyordu (küçük kasada tavanlar olduğundan az ölçülüyordu)
        marj = max(usd, float(self.ayar.get("kaldirac.min_notional_usd")) / max(1.0, float(lev or self.ayar.get("kaldirac.maks_kaldirac"))))
        if o["serbest"] - askida < marj:
            return marj, "nakit_yok"
        # 6 Ara (Neon, doğrulandı): trend bacakları kasa × trend_kat ile bilerek boyutlanır (teminat ~%70); genel %80 maruziyet tavanı
        # yön dönüşünde / yedek stop sonrası yeni bacağı sessizce reddediyordu. Trend için yalnız serbest teminat (nakit_yok) denetlenir.
        if maruziyet and o["acik_deger"] + askida + marj > o["toplam_usd"] * float(b["maks_acik_oran"]):
            return marj, "maruziyet"
        mo = float(self.ayar.get("kaldirac.maks_marj_oran") or 0)     # 27 Eki: kaldıraç toplam teminat tavanı (0 = kapalı)
        if marj_tavani and mo > 0 and self.kal_marj(gm) + askida + marj > o["toplam_usd"] * mo:   # 2 Kas: uzlaşı muaf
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
        if taraf == "kaldirac" and o["mod"] == "gercek":
            # 17 Kas (kullanıcı): Hyperliquid -> kayıtlı Arbitrum adresine USDC çekimi (etre2/kal_cekim.py). Tutar USD
            # (cekim.istenen_sol sütununda). Adres yoksa eski yol tarifi. Kasa hareketini HL defteri (kal_yatirma_tara) yazar.
            from .kal_cekim import MIN_USD, gecerli_evm
            evm = (self.ayar.get("anahtar.ana_cuzdan_evm") or "").strip()
            if not gecerli_evm(evm):
                raise ValueError("Kaldıraç çekimi için önce panelde (Finans) Arbitrum USDC adresinizi (0x…) girin. "
                                 + KAL_CEKIM_YOL)
            usd = o["fazla_usd"] if hepsi_fazla else float(sol or 0)
            if usd < MIN_USD:
                raise ValueError(f"çekilecek tutar yok ya da {MIN_USD:.0f} $'dan az (Hyperliquid ücreti ~1 $)"
                                 + (" — kasa 10.000 $ tavanını geçmemiş" if hepsi_fazla else ""))
            return self.db.ekle("cekim", dict(ts=time.time(), taraf=taraf, istenen_sol=float(usd), hedef=evm,
                                              mod=self.mod(taraf), notlar="fazla para" if hepsi_fazla else "USD"))
        if taraf == "spot" and o["mod"] == "gercek" and self.birim("spot") == "USDC":
            # v3: USDC çekimini bot yapmaz (SPL aktarımı yazılmadı). Elle çekimi yatirma_tara görür, 'cekim' olarak yazar.
            raise ValueError(SPOT_USDC_CEKIM_YOL)
        if hepsi_fazla:
            sol = o["fazla_usd"] / (o["sol_usd"] or 1)
        if not sol or sol <= 0:
            raise ValueError("çekilecek tutar yok")
        return self.db.ekle("cekim", dict(ts=time.time(), taraf=taraf, istenen_sol=float(sol), hedef=hedef,
                                          mod=self.mod(taraf), notlar="fazla para" if hepsi_fazla else None))

    def fazla_sol(self, taraf: str = "spot") -> float:
        """O anki fazla para (SOL). 11 Kas: 'fazla para' talebi her parçada yeniden hesaplanır (talep anında
        sabitlenen tutar kasa tavanın altına inse de çekilmeye devam ediyordu)."""
        o = self.ozet(taraf)
        return o["fazla_usd"] / (o["sol_usd"] or 1)

    def spot_islem_sol(self) -> float:
        """Şu anki kasayla bir standart spot işlemin tutarı (SOL; spot.kasa_pct, yoksa boyut eğrisi; tavanlar dahil)."""
        o = self.ozet("spot")
        su = o["sol_usd"] or 1
        pct = float(self.ayar.get("spot.kasa_pct") or 0)
        usd = min(o["toplam_usd"], self.tavan_usd()) * pct / 100 if pct > 0 \
            else self.islem_usd(o["toplam_usd"])
        mx = float(self.ayar.get("spot.maks_islem_usd") or 0)
        if mx > 0:
            usd = min(usd, mx)
        return max(self.solden(float(self.ayar.get("boyut.min_sol"))), usd / su)

    def bekleyen_cekimler(self) -> list[dict]:
        return self.db.q("SELECT * FROM cekim WHERE durum IN ('bekliyor','kismi') ORDER BY ts")

    def cekim_kaydet(self, c: dict, gonderilen_sol: float, imza: str | None = None):
        """Gönderilen kısmı hareket olarak yazar; tamamlandıysa kapatır."""
        su = self.bu(c["taraf"]) if c["taraf"] == "spot" else self.fiyat.sol_usd_hizli()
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
