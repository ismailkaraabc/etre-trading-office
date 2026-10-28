"""Bölüm ajanları. Her biri kendi işini yapar, kendi notunu tutar, gece kendi alanında öğrenir, konseyde oy verir."""
from __future__ import annotations

import json
import random
import re
import statistics as st
import time
from collections import Counter

from .. import VERI
from .. import ogrenme as ML
from ..ogrenme import Ewma
from .temel import Ajan

# lab kolu -> ayar değişikliği (ajanlar kanıt bulunca bunu önerir)
SPOT_KOL_AYAR = {
    "zirve30": {"spot.zirve_dusus_pct": 30.0, "spot.zirve_ana_para_sonra": True},
    "zirve50": {"spot.zirve_dusus_pct": 50.0, "spot.zirve_ana_para_sonra": False},
    "tp_erken": {"spot.sureli_kar": [[3, 10], [6, 5], [12, 1]]},
    "stop40": {"spot.stop_pct": 40.0},
    "ana2x": {"spot.ana_para_x": 2.0, "spot.ana_para_oran": 0.5, "spot.merdiven": [[4, 0.5], [8, 0.5], [16, 1.0]]},
    "sure_yok": {"spot.sureli_stop": [], "spot.sureli_kar": []},
}
KAL_KOL_AYAR = {
    "stop30": {"kaldirac.stop_marj_pct": 30.0},
    "zirve_yok": {"kaldirac.zirve_kur_marj_pct": 9900.0},
    "ayna_saf": {"kaldirac.stop_marj_pct": 90.0, "kaldirac.ana_para_marj_pct": 9900.0,
                 "kaldirac.zirve_kur_marj_pct": 9900.0, "kaldirac.sureli_stop": [], "kaldirac.sureli_kar": []},
}


def _deg(o: dict) -> dict:
    return json.loads(o.get("degisiklik") or "{}")


class Patron(Ajan):
    kod, ad, unvan, oda = "patron", "Etre", "Patron", "makam"
    gorevler = ["Konseyin son sözü: kullanıcı komutu her zaman uygulanır", "Ajan önerilerini çoğunluk + veto + sınır ile onaylar",
                "Saat başı iki kasanın özetini okur"]

    def gorus(self, o):
        if o.get("kaynak") == "kullanici":
            return 1, "patron emri"
        return 0, "konseyin kararına uyarım"

    def saatlik(self):
        s, k = self.m.kasa.ozet("spot"), self.m.kasa.ozet("kaldirac")
        self.not_(f"Spot {s['toplam_usd']:.0f}$ ({s['kar_zarar_pct']*100:+.1f}%) · Kaldıraç {k['toplam_usd']:.0f}$ "
                  f"({k['kar_zarar_pct']*100:+.1f}%) · açık {s['acik_n']}+{k['acik_n']}", "ozet")


class Sekreter(Ajan):
    kod, ad, unvan, oda = "sekreter", "Selin", "Sekreter", "sekreterlik"
    gorevler = ["Kural kitabını canlı ayarlardan tutar (Sekreterlik dosyası)", "Karar defteri: her öneri, oy, sonuç",
                "Kural değişince sürüm notu düşer"]

    def gorev(self):
        import hashlib
        h = hashlib.sha1(json.dumps(self.m.ayar.kurallar(), sort_keys=True, default=str).encode()).hexdigest()[:10]
        if h != self.hafiza("kural_hash"):
            if self.hafiza("kural_hash"):
                self.not_(f"Kural kitabı güncellendi (sürüm {h})", "kural", onem=2)
            self.hatirla("kural_hash", h)


class Finans(Ajan):
    kod, ad, unvan, oda = "finans", "Meltem Hanım", "Finans Müdürü", "finans"
    gorevler = ["İki kasa: nakit, açık değer, toplam, kâr/zarar (SOL ve $)", "İşlem tutarı eğrisi ve 10.000$ tavanı",
                "Para çekme taleplerini en yakın güvenli anda gönderir", "Kira iadesi ve fazla para raporu",
                "Gece: dalgalanma, azami düşüş, iflas riski simülasyonu"]
    alan = ("boyut.",)

    def _dusus(self, taraf: str) -> float:
        seri = self.m.kasa.seri(taraf, 24 * 14)
        tepe, dd = 0.0, 0.0
        for r in seri:
            v = r["deger_usd"] or 0
            tepe = max(tepe, v)
            if tepe > 0:
                dd = max(dd, 1 - v / tepe)
        son = seri[-1]["deger_usd"] if seri else 0
        return (1 - son / tepe) if tepe else 0.0

    def gorus(self, o):
        d = _deg(o)
        if not any(k.startswith("boyut.") for k in d):
            return 0, "alanım dışında"
        buyutur = any((k in ("boyut.ref_islem_usd", "boyut.us", "boyut.maks_acik_oran") and
                       float(v) > float(self.m.ayar.get(k) or 0)) for k, v in d.items() if isinstance(v, (int, float)))
        dd = max(self._dusus("spot"), self._dusus("kaldirac"))
        if buyutur and dd > 0.25:
            return -1, f"kasa zirveden %{dd*100:.0f} aşağıda; tutar büyütmenin zamanı değil"
        return 1 if buyutur else 0, f"zirveden düşüş %{dd*100:.0f}"

    def saatlik(self):
        for t in ("spot", "kaldirac"):
            o = self.m.kasa.ozet(t)
            if o["fazla_usd"] > 0:
                self.not_(f"{t}: {o['fazla_usd']:.0f}$ fazla para (10.000$ tavanı üstü) çekilebilir", "fazla", onem=2)

    def ogren(self):
        for t in ("spot", "kaldirac"):
            r = self.m.db.q("SELECT sonuc_pct FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND"
                            " kapanis_ts>=?", (t, time.time() - 14 * 86400))
            xs = [x["sonuc_pct"] for x in r if x["sonuc_pct"] is not None]
            if len(xs) < 20:
                self.not_(f"{t}: risk simülasyonu için işlem az ({len(xs)})", "risk")
                continue
            o = self.m.kasa.ozet(t)
            pay = o["islem_usd"] / max(1.0, o["toplam_usd"])
            rnd = random.Random(11)
            batis = 0
            for _ in range(500):
                k = 1.0
                for _ in range(300):
                    k *= 1 + pay * rnd.choice(xs)
                if k < 0.5:
                    batis += 1
            self.not_(f"{t}: işlem başı ort %{st.mean(xs)*100:+.2f}, medyan %{st.median(xs)*100:+.2f}; bu dağılımla "
                      f"300 işlemde kasanın yarıya inme olasılığı %{batis/5:.0f} (tutar kasanın %{pay*100:.1f}'i)",
                      "risk", onem=2)


class Risk(Ajan):
    kod, ad, unvan, oda = "risk", "Vildan", "Risk Müdürü", "finans"
    gorevler = ["Açık işlemlerin trader / token yoğunlaşması", "Aşırı uç frenleri (patlama) ve arası verilen trader'lar",
                "Stop/çıkış kurallarını gevşeten değişikliklere karşı veto hakkı"]
    alan = ("spot.stop", "kaldirac.stop", "boyut.maks_acik", "spot.patlama", "kaldirac.patlama")

    def gorev(self):
        for t in ("spot", "kaldirac"):
            o = self.m.kasa.ozet(t)
            oran = o["acik_deger"] / max(1e-9, o["toplam"] if t == "spot" else o["toplam_usd"])
            son = self.hafiza(f"uyari_{t}", 0)
            if oran > 0.8 and time.time() - son > 3600:
                self.not_(f"{t}: kasanın %{oran*100:.0f}'i açık işlemlerde", "maruziyet", onem=2)
                self.hatirla(f"uyari_{t}", time.time())

    def gorus(self, o):
        d = _deg(o)
        for k, v in d.items():
            if k in ("spot.stop_pct", "kaldirac.stop_marj_pct") and isinstance(v, (int, float)):
                if float(v) > float(self.m.ayar.get(k)) + 15:
                    return -1, "stop çok gevşiyor (veto)"
            if k == "boyut.maks_acik_oran" and float(v) > 0.95:
                return -1, "kasanın tamamı açık işleme bağlanmamalı (veto)"
        return 0, "risk açısından sorun yok"


class _Masa(Ajan):
    taraf = "spot"
    kol_ayar: dict = {}

    def gorev(self):
        for e in self.yeni_olaylar(("atla", "acilis", "kapanis")):
            if e["taraf"] != self.taraf:
                continue
            c = self.hafiza("sayac", {})
            v = json.loads(e["veri"] or "{}")
            k = e["tur"] + (":" + v.get("neden", "") if e["tur"] == "atla" else "")
            c[k] = c.get(k, 0) + 1
            self.hatirla("sayac", c)

    def saatlik(self):
        c = self.hafiza("sayac", {})
        if c:
            en = Counter({k: v for k, v in c.items() if k.startswith("atla:")}).most_common(3)
            self.not_(f"Son saat: {c.get('acilis', 0)} açılış, {c.get('kapanis', 0)} kapanış; en çok atlama: "
                      + ", ".join(f"{k[5:]} {v}" for k, v in en), "saatlik")
            self.hatirla("sayac", {})

    def ogren(self):
        r = ML.kol_karsilastir(self.m.db, self.taraf)
        iyi = {k: v for k, v in r.items() if v.get("kanit")}
        self.not_("Kol karşılaştırması (7 gün, eşleştirilmiş): " + "; ".join(
            f"{k} {v.get('fark', 0):+.2f} puan n{v['n']}" for k, v in r.items() if v.get("n", 0) >= 30) or "veri az", "kollar")
        for k, v in iyi.items():
            if k in self.kol_ayar:
                self.ofis.konsey.ac(self.kod, f"{self.taraf}: '{k}' kuralına geç",
                                    f"Lab'da 7 günde {v['n']} eşleşmiş işlemde '{k}' kolu ana kuraldan işlem başına "
                                    f"{v['fark']:+.2f} puan iyi (GA {v['ga'][0]:+.2f}..{v['ga'][1]:+.2f}, "
                                    f"{v['gun_pozitif']}/{v['gun']} gün pozitif).", self.kol_ayar[k], "ajan",
                                    veri={"kol": k, **v})
        if self.taraf == "spot":
            g = ML.giris_ogren(self.m.db)
            self.not_(f"Giriş modeli: {g}", "model")

    def gorus(self, o):
        d = _deg(o)
        if not any(k.startswith(self.taraf + ".") for k in d):
            return 0, "alanım dışında"
        m = self.m.db.one("SELECT metrik FROM model WHERE ajan=? AND ad='kollar'", (f"{self.taraf}_masa",))
        kollar = json.loads((m or {}).get("metrik") or "{}")
        for kol, deg in self.kol_ayar.items():
            if all(d.get(k) == v for k, v in deg.items()):
                v = kollar.get(kol) or {}
                if v.get("kanit"):
                    return 1, f"lab kanıtı var ({kol} {v.get('fark', 0):+.2f} puan)"
                if v.get("ga") and v["ga"][1] < 0:
                    return -1, f"lab bu kolu zararlı ölçüyor ({kol} {v.get('fark', 0):+.2f} puan)"
                return 0, f"lab kanıtı henüz yok ({kol} n{v.get('n', 0)})"
        return 0, "bu değişikliğin lab karşılığı yok; nötr"


class SpotMasa(_Masa):
    kod, ad, unvan, oda, taraf = "spot_masa", "Nurcan", "Spot İşlem Şefi", "spot_masa", "spot"
    gorevler = ["Odadaki trader'ların ilk alımlarını kopyalar (fiyat bandı +%1/−%2)", "Ana para, kademeli kâr, stop, süreli kurallar",
                "Ayna satış: trader ne kadar satarsa o kadar", "Gece: kural kollarını karşılaştırır, giriş modelini eğitir"]
    kol_ayar = SPOT_KOL_AYAR


class KaldiracMasa(_Masa):
    kod, ad, unvan, oda, taraf = "kaldirac_masa", "Deniz", "Kaldıraç İşlem Şefi", "kaldirac_masa", "kaldirac"
    gorevler = ["Odadaki Hyperliquid trader'larının pozisyonlarını kopyalar (en çok 5x)", "Teminat kuralları, likidasyon, funding",
                "Trader azaltırsa azaltır, kapatırsa kapatır", "Gece: kural kollarını karşılaştırır"]
    kol_ayar = KAL_KOL_AYAR


class _Lab(Ajan):
    taraf = "spot"

    def saatlik(self):
        o = self.m.kadro[self.taraf].son_ozet
        if o:
            self.not_(f"İzlenen {o.get('izlenen')} · aday {o.get('aday')} · oda {o.get('oda')} (+{o.get('deneme')} deneme)"
                      f" · elenen {o.get('elendi')} · eşik {o.get('esik', 0):.0f}", "kadro")

    def ogren(self):
        r = ML.agirlik_ogren(self.m.db, self.taraf, min_ornek=int(self.m.ayar.get("ml.min_ornek")))
        self.not_(f"Puan ağırlığı öğrenimi: {r.get('durum')} (n {r.get('n')}, ileri ρ {r.get('ileri_rho')})", "model", onem=2)

    def gorus(self, o):
        d = _deg(o)
        k = f"lab_{self.taraf}.test_n"
        if k in d and int(d[k]) < 3:
            return -1, "3'ten az işlemle oda testi şansa kalır"
        return 0, "alanım dışında" if not any(x.startswith(f"lab_{self.taraf}") for x in d) else "nötr"


class SpotLab(_Lab):
    kod, ad, unvan, oda, taraf = "lab_spot", "Dr. Aylin", "Spot Lab Müdürü", "lab_spot", "spot"
    gorevler = ["500 trader'ı izler, her ilk alımı gölgede kopyalar", "10 parametre -> puan -> 100 aday",
                "Lab testi (ilk 5 işlem) -> ana oda; art arda 2 zarar -> aday", "Bot / scalper tespiti",
                "Gece: hangi parametrenin geleceği öngördüğünü öğrenir (ağırlık)"]


class KaldiracLab(_Lab):
    kod, ad, unvan, oda, taraf = "lab_kaldirac", "Dr. Emine", "Kaldıraç Lab Müdürü", "lab_kaldirac", "kaldirac"
    gorevler = ["Hyperliquid'de 500 trader'ı izler, pozisyonlarını gölgede kopyalar", "10 parametre -> puan -> 100 aday",
                "HFT / piyasa yapıcı ve küçük hesap eleme", "Gece: ağırlık öğrenimi"]


class Gozcu(Ajan):
    kod, ad, unvan, oda = "gozcu", "Nuriye Teyze", "Gözcü", "koridor"
    gorevler = ["Trader odalarının kapısında: kim girdi, kim çıktı, neden", "Zincir ve akış bağlantılarını gözetler"]

    def gorev(self):
        m = self.m
        for ad, iz in (("oda", m.izleyici_oda), ("aday", m.izleyici_aday)):
            if iz.cuzdanlar and not iz.bagli:
                k = f"kopuk_{ad}"
                bas = self.hafiza(k) or time.time()
                self.hatirla(k, bas)
                if time.time() - bas > 180 and not self.hafiza(f"{k}_bildirildi"):
                    m.db.olay("uyari", f"{ad} izleyicisi {int((time.time()-bas)/60)} dk'dır kopuk (denetimle telafi ediliyor)",
                              onem=3)
                    self.hatirla(f"{k}_bildirildi", 1)
            else:
                self.hatirla(f"kopuk_{ad}", None)
                self.hatirla(f"kopuk_{ad}_bildirildi", 0)
        # 25 Eki: pump.fun akışı (herkese açık RPC) 5 dk veri getirmezse bir kez uyar; gelince sıfırla
        pa = getattr(m, "pump_akis", None)
        if pa and m.ayar.get("pump_akis.acik") and time.time() - (pa.son_mesaj or pa.bas) > 300:
            if not self.hafiza("pump_bildirildi"):
                m.db.olay("uyari", "pump.fun akışı 5 dk'dır veri getirmiyor (herkese açık RPC engeli olabilir)", onem=3)
                self.hatirla("pump_bildirildi", 1)
        else:
            self.hatirla("pump_bildirildi", 0)


class Denetci(Ajan):
    kod, ad, unvan, oda = "denetci", "Hande Hanım", "Denetçi", "denetim"
    gorevler = ["Hata kayıtları, API bütçeleri (Helius, ikinci RPC, Jupiter, Hyperliquid)", "Gecikme anomalileri",
                "Sistem sağlıksızken yük artıran değişikliklere karşı oy"]
    alan = ("lab_spot.zincir", "lab_spot.izle_max", "lab_kaldirac.izle_max", "rpc.")

    def __init__(self, ofis):
        super().__init__(ofis)
        self.ew = Ewma()
        self.hata_sayi = 0
        # açılışta dosyanın SONUNDAN başla: yeniden başlatmada eski hatalar tekrar sayılmasın (20 hata x 5 açılış = '100 hata')
        try:
            self._log_konum = (VERI / "kayit" / "motor.log").stat().st_size
        except OSError:
            self._log_konum = 0

    def _hatalar(self) -> int:
        yol = VERI / "kayit" / "motor.log"
        try:
            boy = yol.stat().st_size
            if boy < self._log_konum:
                self._log_konum = 0
            with yol.open("rb") as f:
                f.seek(self._log_konum)
                parca = f.read()
                self._log_konum = f.tell()
            return len(re.findall(rb" ERROR ", parca))
        except OSError:
            return 0

    def gorev(self):
        n = self._hatalar()
        saat = self.hafiza("hata_saat", [])
        now = time.time()
        saat = [x for x in saat if now - x < 3600] + [now] * n
        self.hatirla("hata_saat", saat[-500:])
        self.hata_sayi = len(saat)
        if len(saat) >= 20 and now - (self.hafiza("son_uyari") or 0) > 1800:
            self.m.db.olay("uyari", f"Son 1 saatte {len(saat)} hata kaydı", onem=3)
            self.hatirla("son_uyari", now)
        r = self.m.rpc.durum()
        lim = float(self.m.ayar.get("rpc.helius_saat"))
        if r["ana"] > lim and now - (self.hafiza("rpc_uyari") or 0) > 3 * 3600:
            self.not_(f"Helius saatlik {r['ana']} > bütçe {lim:.0f}: {r.get('ana_yontem')}", "butce", onem=2)
            self.hatirla("rpc_uyari", now)
        for e in self.yeni_olaylar(("acilis",)):
            v = json.loads(e["veri"] or "{}")
            if v.get("gecikme") is not None:
                z = self.ew.ekle(float(v["gecikme"]))
                if z > 3:
                    self.not_(f"Gecikme anomalisi: {v.get('sembol')} {v['gecikme']:.1f} sn (z {z:.1f})", "gecikme", onem=2)

    def saglik(self) -> dict:
        r = self.m.rpc.durum()
        return {"hata_saat": self.hata_sayi, "rpc": r, "jupiter": self.m.jup.durum(), "hl": self.m.hl.say,
                "hl_agirlik": self.m.hl.dk_agirlik, "fiyat": self.m.fiyat.durum(),
                "eslesme": {**getattr(getattr(self.m, "eslesme", None), "say", {}),
                            "calisan": getattr(getattr(self.m, "eslesme", None), "_calisan", 0)}}

    def gorus(self, o):
        d = _deg(o)
        yuk = any(k.startswith(self.alan) and isinstance(v, (int, float)) and float(v) > float(self.m.ayar.get(k) or 0)
                  for k, v in d.items())
        if yuk and (self.hata_sayi >= 20 or self.m.rpc.durum()["ana"] > float(self.m.ayar.get("rpc.helius_saat"))):
            return -1, "sistem şu an yük altında; yük artırma ertelensin"
        return 0, "sağlık normal"


class Arsivci(Ajan):
    kod, ad, unvan, oda = "arsivci", "Kevser Abla", "Arşivci", "arsiv"
    gorevler = ["Eski mumları ve kapanmış lab kayıtlarını genel arşive taşır (ana veritabanı hafif kalır)",
                "Her gece ajanların notlarını düzenleyip günlük arşive yazar", "Gece rafı: günün tabloları sıkıştırılmış dosyaya"]

    def saatlik(self):
        db, ar = self.m.db, self.m.arsiv
        sinir = int(time.time() - 3 * 86400)
        rows = db.q("SELECT varlik, ts, o, h, l, c, v FROM mum WHERE ts < ? LIMIT 20000", (sinir,))
        if rows:
            ar.xmany("INSERT OR IGNORE INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)",
                     [tuple(r.values()) for r in rows])
            db.xmany("DELETE FROM mum WHERE varlik=? AND ts=?", [(r["varlik"], r["ts"]) for r in rows])
            self.not_(f"{len(rows)} mum arşive taşındı", "tasima")

    def ogren(self):
        dun = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        bas = time.mktime(time.strptime(dun, "%Y-%m-%d"))
        notlar = self.m.db.q("SELECT ajan, tur, metin FROM ajan_not WHERE ts>=? AND ts<?", (bas, bas + 86400))
        by = {}
        for n in notlar:
            by.setdefault(n["ajan"], []).append(f"[{n['tur']}] {n['metin']}")
        metin = "\n".join(f"## {a}\n" + "\n".join(v[-30:]) for a, v in sorted(by.items()))
        ozet = {t: self.m.kasa.bugun(t) for t in ("spot", "kaldirac")}
        self.m.arsiv.x("INSERT OR REPLACE INTO gunluk(gun, tur, metin, veri) VALUES (?,?,?,?)",
                       (dun, "ajanlar", metin, json.dumps(ozet)))
        self._raf(dun, bas)
        self.not_(f"{dun} günlüğü arşive yazıldı ({len(notlar)} not)", "gunluk")

    def _raf(self, gun: str, bas: float):
        import gzip
        klasor = VERI / "raf" / gun[:7]
        klasor.mkdir(parents=True, exist_ok=True)
        for tablo, kol in (("pozisyon", "acilis_ts"), ("sinyal", "ts"), ("olay", "ts"), ("lab_sonuc", "cikis_ts")):
            rows = self.m.db.q(f"SELECT * FROM {tablo} WHERE {kol}>=? AND {kol}<?", (bas, bas + 86400))
            if not rows:
                continue
            yol = klasor / f"{gun}_{tablo}.jsonl.gz"
            with gzip.open(yol, "wt", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            self.m.arsiv.x("INSERT OR REPLACE INTO raf(gun, tablo, dosya, satir, ts) VALUES (?,?,?,?,?)",
                           (gun, tablo, str(yol), len(rows), time.time()))


class Haberci(Ajan):
    kod, ad, unvan, oda = "haberci", "Ece", "Haber Şefi", "haberlesme"
    gorevler = ["Telegram: işlem açılış/kapanış metinleri, 5 dk durum görseli, gün sonu özeti (23:55)",
                "Oda giriş/çıkışlarını nedenleriyle duyurur", "Karakter sözlerini gün içine rastgele dağıtır (~35/gün)"]


class Cayci(Ajan):
    kod, ad, unvan, oda = "cayci", "Hatice Abla", "Çaycı", "cay_ocagi"
    gorevler = ["Odaları dolaşıp çay dağıtır (görsel)", "Ofisin dedikodu merkezi"]


TUM = [Patron, Sekreter, Finans, Risk, SpotMasa, KaldiracMasa, SpotLab, KaldiracLab, Gozcu, Denetci, Arsivci, Haberci, Cayci]
