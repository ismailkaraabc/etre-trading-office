"""GERÇEĞE GEÇİŞ sihirbazı (tek tuş, her taraf ayrı): kontrol -> deneme alım-satımı -> geçiş. Kullanıcı başlatır.

Spot:    cüzdan çözülebiliyor mu · bakiye ≥ başlangıç (2 SOL) · RPC/Jupiter anahtarı · 0,01 SOL deneme (JUP al-sat, boş
         hesap kapat) başarılı -> mod 'gercek'; kasa bu andaki zincir bakiyesiyle başlar (yatırım kaydı).
Kaldıraç: EVM cüzdanı · Hyperliquid hesabında ≥ 2 SOL karşılığı USDC · ~11 $ BTC aç-kapat denemesi -> mod 'gercek'.
Her adım olay ve konsey kaydı üretir. Geri dönüş: 'sim_don' (açık gerçek işlemler kurallarla kapanmaya devam eder).
"""
from __future__ import annotations

import time

ONAY = "ONAYLIYORUM"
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
        hedef = float(m.ayar.get("genel.baslangic_sol"))
        su = m.fiyat.sol_usd_hizli()
        spot = {"mod": m.ayar.get("genel.mod_spot"), "cuzdan": m.spot_cuzdan.adres, "kontroller": []}
        K = spot["kontroller"]
        K.append({"ad": "Cüzdan anahtarı çözülüyor (DPAPI)", "ok": bool(m.spot_cuzdan.adres)})
        bal = None
        try:
            bal = await m.yurutucu.bakiye()
        except Exception:  # noqa: BLE001
            pass
        # 24 Eki: 0,01 SOL deneme alım-satımının ücreti bakiyeyi biraz düşürür; tam 2 SOL yatıran kullanıcı denemeden
        # sonra bu kontrolü geçemiyordu (kasa zaten gerçek zincir bakiyesiyle başlar)
        K.append({"ad": f"Bakiye ≥ {hedef:g} SOL", "ok": (bal or 0) >= hedef - DENEME_PAYI, "deger": bal})
        K.append({"ad": "Helius RPC anahtarı", "ok": bool(m.ayar.get("anahtar.helius_rpc"))})
        K.append({"ad": "Jupiter anahtarı", "ok": bool(m.ayar.get("anahtar.jupiter_api_key"))})
        d = m.db.meta("spot_deneme")
        K.append({"ad": "0,01 SOL deneme alım-satımı", "ok": bool(d and d.get("ok")), "deger": d})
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
        K2.append({"ad": f"Hesapta ≥ {hedef * su:,.0f}$ USDC ({hedef:g} SOL karşılığı)", "ok": (usd or 0) >= hedef * su * 0.98,
                   "deger": usd})
        d2 = m.db.meta("kaldirac_deneme")
        K2.append({"ad": "~11 $ BTC aç-kapat denemesi", "ok": bool(d2 and d2.get("ok")), "deger": d2})
        kal["hazir"] = all(k["ok"] for k in K2)
        kal["yatirma_notu"] = ("Hyperliquid teminatı USDC'dir. SOL'u Relay ya da Garden ile doğrudan Hyperliquid perps "
                               f"hesabına (adres: {m.kal_cuzdan.adres}) USDC olarak gönderin; birkaç dakikada görünür.")
        return {"ok": True, "spot": spot, "kaldirac": kal}

    def _onay(self, g):
        if (g.get("onay") or "").strip().upper() != ONAY:
            raise ValueError(f"Gerçek para işlemi için onay metni gerekli: {ONAY}")

    async def _spot_deneme(self, g):
        self._onay(g)
        r = await self.m.yurutucu.deneme(0.01)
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
        bal = await m.yurutucu.bakiye()
        su = await m.fiyat.sol_usd()
        if not m.db.val("SELECT COUNT(*) FROM kasa_hareket WHERE taraf='spot' AND mod='gercek'", (), 0):
            m.db.ekle("kasa_hareket", dict(ts=time.time(), taraf="spot", tur="yatirma", sol=bal, usd=bal * su, mod="gercek",
                                           notlar="gerçeğe geçiş: zincir bakiyesi"))
        m.kasa.zincir_bakiye["spot"] = bal
        m.ayar.ayarla({"genel.mod_spot": "gercek"}, "gerçeğe geçiş")
        m.db.olay("sistem", f"SPOT GERÇEK MODA GEÇTİ · kasa {bal:.4f} SOL", "spot", onem=3)
        return {"ok": True, "bakiye": bal}

    async def _kaldirac_deneme(self, g):
        self._onay(g)
        r = await self.m.borsa.deneme()
        r["ts"] = time.time()
        self.m.db.meta_yaz("kaldirac_deneme", r)
        self.m.db.olay("sistem", f"Kaldıraç gerçek deneme: {'başarılı' if r.get('ok') else 'başarısız'} {r}", "kaldirac",
                       onem=3)
        return r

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
        m.ayar.ayarla({"genel.mod_kaldirac": "gercek"}, "gerçeğe geçiş")
        m.db.olay("sistem", f"KALDIRAÇ GERÇEK MODA GEÇTİ · kasa {usd:,.2f}$", "kaldirac", onem=3)
        return {"ok": True, "usd": usd}

    async def _sim_don(self, g):
        taraf = "kaldirac" if g.get("taraf") == "kaldirac" else "spot"
        self.m.ayar.ayarla({f"genel.mod_{taraf}": "sim"}, "simülasyona dönüş")
        self.m.kasa.baslat(taraf, "sim")
        self.m.db.olay("sistem", f"{taraf} simülasyona döndü (açık gerçek işlemler kurallarla kapanacak)", taraf, onem=3)
        return {"ok": True}
