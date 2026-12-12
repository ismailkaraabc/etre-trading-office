"""GERÇEĞE GEÇİŞ sihirbazı (tek tuş, her taraf ayrı): kontrol -> deneme alım-satımı -> geçiş. Kullanıcı başlatır.

Spot:    cüzdan çözülebiliyor mu · bakiye ≥ başlangıç (2 SOL) · RPC/Jupiter anahtarı · 0,01 SOL deneme (JUP al-sat, boş
         hesap kapat) başarılı -> mod 'gercek'; kasa bu andaki zincir bakiyesiyle başlar (yatırım kaydı).
Kaldıraç: EVM cüzdanı · Hyperliquid hesabında ≥ 2 SOL karşılığı USDC · ~11 $ BTC aç-kapat denemesi -> mod 'gercek'.
Her adım olay ve konsey kaydı üretir. Geri dönüş: 'sim_don' (açık gerçek işlemler kurallarla kapanmaya devam eder).
"""
from __future__ import annotations

import time

ONAY = "ONAYLIYORUM"
KOK = __import__("pathlib").Path(__file__).resolve().parent.parent


def spot_on_kayit_sonu() -> float:
    """11 Kas: spot ön kaydı (araclar/ileri_test_spot_suzgec_v1.json) ana masa K/Z'sini de ölçer (K5); pencere bitmeden spot
    gerçeğe geçerse tutar ve dolum değişir, ölçüm bozulur. Pencere sonu (epoch) ya da 0 (dosya yok / okunamadı)."""
    import json
    try:
        return float(json.loads((KOK / "araclar" / "ileri_test_spot_suzgec_v1.json").read_text(encoding="utf-8"))["pencere"]["son_ts"])
    except Exception:  # noqa: BLE001
        return 0.0
DENEME_PAYI = 0.02      # deneme alım-satımı ücretleri için bakiye toleransı (SOL)


class Gecis:
    def __init__(self, m):
        self.m = m

    async def adim(self, adim: str, g: dict) -> dict:
        f = getattr(self, f"_{adim}", None)
        if not f:
            raise ValueError("bilinmeyen adım")
        return await f(g)

    async def _durum(self, g):
        m = self.m
        su = m.fiyat.sol_usd_hizli()
        # 10 Kas: eşik sim başlangıç kasasına (2 SOL) bağlıydı; kullanıcı ~200 $ ile başlayacak ve SOL 110 $ olunca 200 $ = 1,8 SOL
        # kontrolü geçemezdi. Artık dolar cinsinden ayrı ayar (genel.gercek_min_usd).
        min_usd = float(m.ayar.get("genel.gercek_min_usd") or 0)
        hedef = min_usd / su if su else float(m.ayar.get("genel.baslangic_sol"))
        spot = {"mod": m.ayar.get("genel.mod_spot"), "cuzdan": m.spot_cuzdan.adres, "kontroller": []}
        K = spot["kontroller"]
        K.append({"ad": "Cüzdan anahtarı çözülüyor (DPAPI)", "ok": bool(m.spot_cuzdan.adres)})
        usdc = m.kasa.birim("spot") == "USDC"
        bal = ubal = None
        try:
            bal = await m.yurutucu.bakiye()
            if usdc:
                ubal = await m.yurutucu.kote_bakiye()
        except Exception:  # noqa: BLE001
            pass
        # 24 Eki: 0,01 SOL deneme alım-satımının ücreti bakiyeyi biraz düşürür; tam 2 SOL yatıran kullanıcı denemeden
        # sonra bu kontrolü geçemiyordu (kasa zaten gerçek zincir bakiyesiyle başlar)
        if usdc:
            # v3: kasa USDC; SOL yalnız gaz (ağ ücreti, bahşiş, token hesabı kirası). 1 USDC'lik denemenin payı düşülür.
            gaz = float(m.ayar.get("spot.gaz_uyari_sol") or 0.05)
            K.append({"ad": f"Bakiye ≥ {min_usd:,.0f} USDC", "ok": (ubal or 0) >= min_usd - 1.0, "deger": ubal})
            K.append({"ad": f"Gaz için ≥ {gaz:g} SOL", "ok": (bal or 0) >= gaz, "deger": bal})
        else:
            K.append({"ad": f"Bakiye ≥ {min_usd:,.0f} $ ({hedef:.2f} SOL)", "ok": (bal or 0) >= hedef - DENEME_PAYI, "deger": bal})
        K.append({"ad": "Helius RPC anahtarı", "ok": bool(m.ayar.get("anahtar.helius_rpc"))})
        K.append({"ad": "Jupiter anahtarı", "ok": bool(m.ayar.get("anahtar.jupiter_api_key"))})
        d = m.db.meta("spot_deneme")
        if usdc:
            # deneme USDC yoluyla yapılmış olmalı (eski SOL denemesi USDC alım/satım/dolum okumasını kanıtlamaz)
            K.append({"ad": "1 USDC deneme alım-satımı", "ok": bool(d and d.get("ok") and d.get("birim") == "USDC"), "deger": d})
        else:
            K.append({"ad": "0,01 SOL deneme alım-satımı", "ok": bool(d and d.get("ok")), "deger": d})
        # 11 Kas 20:00 kullanıcı: "Kilidi kaldır" -> ön kayıt penceresi (24.11) artık gerçeğe geçişi ENGELLEMEZ. Pencere içinde
        # spot gerçeğe geçerse spot_suzgec_v1'in ana masa ölçümü (K5) gerçek tutar/dolumla karışır (lab ölçümleri etkilenmez).
        yd = m.anahtar_yedek.durum() if getattr(m, "anahtar_yedek", None) else {}
        K.append({"ad": "Anahtar yedeği doğrulandı", "ok": bool((yd.get("spot") or {}).get("ok")), "yedek": "spot"})
        spot["hazir"] = all(k["ok"] for k in K)
        kal = {"mod": m.ayar.get("genel.mod_kaldirac"), "cuzdan": m.kal_cuzdan.adres, "kontroller": []}
        K2 = kal["kontroller"]
        K2.append({"ad": "Hyperliquid (EVM) cüzdanı", "ok": bool(m.kal_cuzdan.adres)})
        usd = None
        try:
            from .hl.api import hesap_degeri
            usd = hesap_degeri(await m.hl.durum(m.kal_cuzdan.adres)) if m.kal_cuzdan.adres else None
        except Exception:  # noqa: BLE001
            pass
        K2.append({"ad": f"Hesapta ≥ {min_usd:,.0f} $ USDC (vadeli)", "ok": (usd or 0) >= min_usd * 0.98, "deger": usd})
        # 15 Kas: Hyperliquid içi gönderimle gelen USDC SPOT bakiyesine düşer; bot vadeli bakiyeyi kullanır -> görünür kılınır,
        # "Spot USDC'yi vadeliye aktar" adımıyla (kaldirac_aktar) taşınır.
        kal["spot_usdc"] = 0.0
        try:
            if m.kal_cuzdan.adres:
                sp = await m.hl.info({"type": "spotClearinghouseState", "user": m.kal_cuzdan.adres})
                kal["spot_usdc"] = sum(float(b.get("total") or 0) - float(b.get("hold") or 0)
                                       for b in (sp or {}).get("balances", []) if b.get("coin") == "USDC")
        except Exception:  # noqa: BLE001
            pass
        d2 = m.db.meta("kaldirac_deneme")
        K2.append({"ad": "~11 $ BTC aç-kapat denemesi", "ok": bool(d2 and d2.get("ok")), "deger": d2})
        K2.append({"ad": "Anahtar yedeği doğrulandı", "ok": bool((yd.get("kaldirac") or {}).get("ok")), "yedek": "kaldirac"})
        # 15 Kas (kullanıcı: "kaldıraçta gerçeğe geçmek için seçim karnesi gibi bir şey var onu kaldır"): 11 Kas'ta eklenen
        # "Seçim karnesi piyasadan arındırılmış artıda" kapısı KALDIRILDI. Piyasasız karne Bekçi sayfasında ölçüm olarak sürer;
        # gerçeğe geçişi artık engellemez. Kalan kapılar teknik: cüzdan, bakiye, deneme işlemi, anahtar yedeği.
        kal["hazir"] = all(k["ok"] for k in K2)
        kal["yatirma_notu"] = ("Hyperliquid teminatı USDC'dir (vadeli hesap). Kendi Hyperliquid hesabınızdan bu adrese "
                               f"({m.kal_cuzdan.adres}) USDC gönderin. Spot bakiyesine düşen USDC 'Spot USDC'yi vadeliye aktar' "
                               "ile vadeliye taşınır (ücretsiz). Doğrudan Arbitrum'a ya da köprü sözleşmesine borsadan göndermeyin.")
        if kal["spot_usdc"] >= 0.01:
            kal["yatirma_notu"] += f" Spot'ta bekleyen: {kal['spot_usdc']:.2f} USDC."
        return {"ok": True, "spot": spot, "kaldirac": kal}

    def _onay(self, g):
        if (g.get("onay") or "").strip().upper() != ONAY:
            raise ValueError(f"Gerçek para işlemi için onay metni gerekli: {ONAY}")

    async def _spot_deneme(self, g):
        self._onay(g)
        r = await self.m.yurutucu.deneme(1.0 if self.m.kasa.birim("spot") == "USDC" else 0.01)
        r["ts"] = time.time()
        self.m.db.meta_yaz("spot_deneme", r)
        self.m.db.olay("sistem", f"Spot gerçek deneme alım-satımı: {'başarılı' if r.get('ok') else 'başarısız'} {r}", "spot",
                       onem=3)
        return r

    async def _spot_gec(self, g):
        self._onay(g)
        d = (await self._durum({}))["spot"]
        if not d["hazir"]:
            raise ValueError("Kontroller tamamlanmadı: " + ", ".join(k["ad"] for k in d["kontroller"] if not k["ok"]))
        m = self.m
        # 12 Kas: son imza HER YAZIMDAN ÖNCE okunur; okunamazsa hiçbir şey yazılmadan geçiş durur (önceden yutuluyordu;
        # ilk tarama aradaki yatırmayı işlem kârı sayabiliyordu)
        usdc = m.kasa.birim("spot") == "USDC"
        if usdc:
            from .zincir import USDC
            from .zincir.ayristir import ata_adresi
            tara, anahtar = ata_adresi(m.spot_cuzdan.adres, USDC), "yatirma_son_imza:usdc"
        else:
            tara, anahtar = m.spot_cuzdan.adres, "yatirma_son_imza"
        try:
            sg = await m.rpc.call("getSignaturesForAddress", [tara, {"limit": 1}]) or []
        except Exception as e:  # noqa: BLE001
            raise ValueError(f"Cüzdan geçmişi okunamadı, birazdan yeniden deneyin ({type(e).__name__})") from e
        if usdc and not sg:
            raise ValueError("USDC hesabının işlem geçmişi boş görünüyor; yatırma taraması başlatılamaz, birazdan yeniden deneyin")
        bal = await m.yurutucu.kasa_bakiye()                 # hesap biriminde (USDC kasada USDC)
        su = 1.0 if usdc else await m.fiyat.sol_usd()
        if not m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf='spot' AND mod='gercek'", (), 0):
            m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=bal, usd=bal * su, mod="gercek",
                                           notlar="gerçeğe geçiş: zincir bakiyesi"))
        m.kasa.zincir_bakiye["spot"] = bal
        # 11 Kas: dışarıdan yatırma taraması geçiş anındaki son imzadan başlar (önceden ilk tarama işaretçisiz kalıyor,
        # ondan önceki/aradaki gerçek yatırmalar atlanabiliyordu)
        if sg:
            m.db.meta_yaz(anahtar, sg[0]["signature"])
        m.ayar.ayarla({"genel.mod_spot": "gercek"}, "gerçeğe geçiş")
        m.db.olay("sistem", f"Spot gerçek moda geçti · kasa {bal:.2f} USDC" if usdc else f"Spot gerçek moda geçti · kasa {bal:.4f} SOL",
                  "spot", onem=3)
        return {"ok": True, "bakiye": bal}

    async def _kaldirac_deneme(self, g):
        self._onay(g)
        r = await self.m.borsa.deneme()
        r["ts"] = time.time()
        self.m.db.meta_yaz("kaldirac_deneme", r)
        self.m.db.olay("sistem", f"Kaldıraç gerçek deneme: {'başarılı' if r.get('ok') else 'başarısız'} {r}", "kaldirac",
                       onem=3)
        return r

    async def _kaldirac_aktar(self, g):
        """15 Kas: kaldıraç hesabının SPOT USDC'sinin tamamını vadeli hesaba aktarır (aynı hesap içinde, ücretsiz)."""
        self._onay(g)
        m = self.m
        sp = await m.hl.info({"type": "spotClearinghouseState", "user": m.kal_cuzdan.adres})
        usdc = sum(float(b.get("total") or 0) - float(b.get("hold") or 0) for b in (sp or {}).get("balances", [])
                   if b.get("coin") == "USDC")
        tutar = int(usdc * 100) / 100                       # aşağı yuvarla: bakiyeden fazlası istenmesin
        if tutar < 0.01:
            raise ValueError("Spot hesapta aktarılacak USDC yok")
        r = await m.borsa.sinif_aktar(tutar, vadeliye=True)
        m.db.olay("sistem", f"Kaldıraç: spot → vadeli {tutar:.2f} USDC aktarıldı ({str(r.get('response'))[:80]})", "kaldirac", onem=3)
        return {"ok": True, "tutar": tutar}

    async def _kaldirac_gec(self, g):
        self._onay(g)
        d = (await self._durum({}))["kaldirac"]
        if not d["hazir"]:
            raise ValueError("Kontroller tamamlanmadı: " + ", ".join(k["ad"] for k in d["kontroller"] if not k["ok"]))
        m = self.m
        from .hl.api import hesap_degeri
        usd = hesap_degeri(await m.hl.durum(m.kal_cuzdan.adres))
        su = await m.fiyat.sol_usd()
        if not m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf='kaldirac' AND mod='gercek'", (), 0):
            m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="kaldirac", tur="yatirma", sol=usd / su, usd=usd,
                                           mod="gercek", notlar="gerçeğe geçiş: Hyperliquid hesap değeri"))
        m.kasa.zincir_bakiye["kaldirac"] = usd                      # 10 Kas: kasa hesap değerinden (motor.bakiye_guncelle sürdürür)
        m.db.meta_yaz("kal_yatirma_son", int(time.time() * 1000))    # bundan sonraki yatırma/çekmeler kasa hareketi olur
        m.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "gerçeğe geçiş")
        m.db.olay("sistem", f"Kaldıraç gerçek moda geçti · kasa {usd:,.2f}$", "kaldirac", onem=3)
        return {"ok": True, "usd": usd}

    async def _sim_don(self, g):
        taraf = "kaldirac" if g.get("taraf") == "kaldirac" else "spot"
        self.m.ayar.ayarla({f"genel.mod_{taraf}": "sim"}, "simülasyona dönüş")
        self.m.kasa.baslat(taraf, "sim")
        self.m.db.olay("sistem", f"{taraf} simülasyona döndü (açık gerçek işlemler kurallarla kapanacak)", taraf, onem=3)
        return {"ok": True}
