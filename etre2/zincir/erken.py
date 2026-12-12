"""ERKEN ALICI KEŞFİ (1 Ara 2026, kullanıcı: "trader ve işlem sayısını kârlı şekilde artır" -> "Evet, kur").

Ölçüm (DURUM 1 Ara 19:40): mevcut trader / sinyal evreninde işlem sayısını kârı koruyarak artıran yol yok; kenar puanı 70+ trader'ın
sinyalinde fiyat onayı ile geliyor, puan arttıkça kenar artıyor. Sayıyı artırmanın yolu yeni, nitelikli trader kaynağı. Neon önerisi
(veri/dis_goz/derin_20261201_1755 S4): kazanan tokenları ilk saniyelerde (sniper) değil, YÜKSELİŞTEN ÖNCE alan cüzdanlar; biz 2–20 sn
gecikmeyle kopyalarız, yükseliş dakikalar sonra geliyorsa kenar bize de kalır.

Kaynak: pump akışının (zincir/pumpakis.py) zaten gördüğü pump.fun TradeEvent'leri — ücretsiz, RPC harcamaz. Her olayda fiyat
(lamport / token, aynı token içinde tutarlı) ve alıcı kaydedilir; bellek `pencere_saat` saat.

KAZANAN ALIM (her `tur_sn` saniyede değerlendirilir) — hepsi:
  * alım ≥ `min_sol` SOL; token ilk görüldükten en az `min_dk` dk sonra (sniper değil)
  * alımdan en az `tepe_dk` dk SONRA fiyat alım fiyatının ≥ `kat` katı (yükseliş kopyalayana da kalacak kadar geç)
  * cüzdan fiyat alım fiyatının 2 katına ulaşmadan satmadı (çıkış likiditesi olan / erken kaçan değil)
CÜZDAN EKLENİR — hepsi: ≥ `min_isabet` farklı tokende kazanan alım; isabet / alım yaptığı farklı token ≥ `min_oran`; bot değil (saatte
≤ `bot_saat` işlem); saatte en çok `saatlik`, günde en çok `gunluk` ekleme (14 g budamadan korunurlar); izleme kapasitesi doluysa eklenmez. Kaynak 'erken-alici', takip zincir.
Değerlendirme lab / puan / onay cebiyle (kanıtsız gerçek giriş yok). Bellek yeniden başlatmada sıfırlanır (pencere kısa).
"""
from __future__ import annotations

import bisect
import logging
import time

log = logging.getLogger("erken")

KAYNAK = "erken-alici"
KOVA_SN = 15                     # fiyat örnekleri 15 sn'lik kovalarda (kova başına en yüksek fiyat)


class ErkenKesif:
    def __init__(self, m):
        self.m = m
        self.mint: dict[str, dict] = {}          # mint -> {ilk, son, kova: {k: maks fiyat}, alim: [(w, ts, fiyat)], satis: {w: ilk satış ts}}
        self.cuzdan: dict[str, dict] = {}        # w -> {ilk, n, mint: set, isabet: set}
        self.eklenen: list[float] = []
        self.son_tur = time.time()
        self.say = {"olay": 0, "kazanan_alim": 0, "ekle": 0, "kapasite": 0, "bot": 0}

    def ayar(self, k, v=None):
        x = self.m.ayar.get(f"erken_kesif.{k}")
        return v if x is None else x

    # ------------------------------------------------------------------ kayıt (her pump.fun olayı; ucuz)
    def kaydet(self, o: dict, now: float | None = None):
        if o.get("tur") != "pump" or not o.get("token") or not o.get("lamport"):
            return
        now = now or time.time()
        ts = float(o.get("ts") or now)
        px = o["lamport"] / o["token"]
        mt = o["mint"]
        d = self.mint.get(mt)
        if d is None:
            if len(self.mint) > int(self.ayar("maks_token", 60_000)):
                return
            d = self.mint[mt] = {"ilk": ts, "son": ts, "kova": {}, "alim": [], "satis": {}}
        d["son"] = ts
        k = int(ts // KOVA_SN)
        if px > d["kova"].get(k, 0.0):
            d["kova"][k] = px
        w = o["user"]
        self.say["olay"] += 1
        c = self.cuzdan.get(w)
        buyuk = o["alim"] and o["lamport"] >= float(self.ayar("min_sol", 0.3)) * 1e9
        if c is None and buyuk:                         # bellek: yalnız eşik üstü alım yapan cüzdan tutulur
            if len(self.cuzdan) > int(self.ayar("maks_cuzdan", 300_000)):
                return
            c = self.cuzdan[w] = {"ilk": ts, "n": 0, "mint": set(), "isabet": set()}
        if c is not None:
            c["n"] += 1                                 # bot ölçüsü: izlenmeye başladıktan sonraki bütün işlemleri
        if buyuk and c is not None:
            d["alim"].append((w, ts, px))
            c["mint"].add(mt)
            d.setdefault("alici", set()).add(w)
        elif not o["alim"] and w in d.get("alici", ()) and w not in d["satis"]:
            d["satis"][w] = ts
        if now - self.son_tur >= float(self.ayar("tur_sn", 300)):
            self.son_tur = now
            try:
                self.tur(now)
            except Exception:  # noqa: BLE001
                log.exception("erken alıcı turu")

    # ------------------------------------------------------------------ değerlendirme
    def tur(self, now: float | None = None):
        now = now or time.time()
        pencere = float(self.ayar("pencere_saat", 6)) * 3600
        kat, tepe = float(self.ayar("kat", 3.0)), float(self.ayar("tepe_dk", 5)) * 60
        min_dk = float(self.ayar("min_dk", 5)) * 60
        yeni: set[str] = set()
        for mt in list(self.mint):
            d = self.mint[mt]
            if now - d["son"] > pencere:
                del self.mint[mt]
                continue
            sinir = now - pencere
            d["alim"] = [a for a in d["alim"] if a[1] >= sinir]
            if not d["alim"]:
                continue
            ornek = sorted(d["kova"].items())          # [(kova, maks fiyat)]
            ks = [k for k, _ in ornek]
            smax = [0.0] * len(ornek)                   # sondan maksimum: smax[i] = max(fiyat[i:])
            m_ = 0.0
            for i in range(len(ornek) - 1, -1, -1):
                m_ = max(m_, ornek[i][1])
                smax[i] = m_
            kalan = []
            for w, ts, px in d["alim"]:
                if ts - d["ilk"] < min_dk:
                    continue                            # sniper (token ilk görüldükten hemen sonra)
                c = self.cuzdan.get(w)
                if c is None or mt in c["isabet"]:
                    continue
                i = bisect.bisect_left(ks, int((ts + tepe) // KOVA_SN))
                if i >= len(ks) or smax[i] < kat * px:
                    kalan.append((w, ts, px))           # henüz kazanmadı: pencere içinde yeniden bakılır
                    continue
                st = d["satis"].get(w)
                if st is not None:                      # 2x olmadan sattıysa sayılmaz (yalnız kazananlarda doğrusal arama)
                    j = bisect.bisect_left(ks, int(ts // KOVA_SN))
                    k_iki = next((k for k, p in ornek[j:] if p >= 2 * px), None)
                    if k_iki is None or st < k_iki * KOVA_SN:
                        continue
                c["isabet"].add(mt)
                self.say["kazanan_alim"] += 1
                yeni.add(w)
            d["alim"] = kalan
            if len(d["kova"]) > 2000:                   # çok uzun yaşayan token: eski kovalar atılır
                for k in sorted(d["kova"])[:-2000]:
                    del d["kova"][k]
        for w in list(self.cuzdan):
            c = self.cuzdan[w]
            if now - c["ilk"] > pencere and not c["isabet"] and w not in yeni:
                del self.cuzdan[w]
        for w in yeni:
            self._degerlendir(w, now)

    def _degerlendir(self, w: str, now: float):
        c = self.cuzdan.get(w) or {}
        isabet, alinan = len(c.get("isabet") or ()), len(c.get("mint") or ())
        if isabet < int(self.ayar("min_isabet", 2)) or not alinan or isabet / alinan < float(self.ayar("min_oran", 0.25)):
            return
        sure = max(0.5, (now - c["ilk"]) / 3600)
        if c["n"] / sure > float(self.ayar("bot_saat", 30)):
            self.say["bot"] += 1
            return
        K, A = self.m.kayit, self.m.ayar
        if K.cuzdanla(w) is not None:
            return
        self.eklenen = [x for x in self.eklenen if now - x < 86400]
        if (sum(1 for x in self.eklenen if now - x < 3600) >= int(self.ayar("saatlik", 5))
                or len(self.eklenen) >= int(self.ayar("gunluk", 40))):
            return                                      # 14 g korunduklarından kapasiteyi doldurup başkalarını itmesinler
        if len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi"))) >= int(A.get("lab_spot.izle_max")) + 20:
            self.say["kapasite"] += 1
            return
        self.eklenen.append(now)
        t = K.ekle("spot", w, f"{w[:4]}…{w[-4:]}·ea", w, KAYNAK, takip="zincir")
        if t and t.get("kaynak") == KAYNAK:
            K.param_guncelle(t["id"], {"erken": {"isabet": isabet, "token": alinan, "oran": round(isabet / alinan, 2), "ts": now}})
            self.say["ekle"] += 1
            log.info("ERKEN ALICI eklendi %s: %d/%d token kazanan alım", w[:8], isabet, alinan)

    def durum(self) -> dict:
        return {"token": len(self.mint), "cuzdan": len(self.cuzdan),
                "isabetli": sum(1 for c in self.cuzdan.values() if c["isabet"]), **self.say}
