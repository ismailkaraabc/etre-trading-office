"""Arka plan görevleri (10 Kas: ofis ve ajan karakterleri kaldırıldı; işlevleri burada isimsiz olarak sürer).

  * dakikalık : izleyici / pump akışı kopukluk uyarısı · motor.log hata sayımı ve uyarısı · kasa maruziyeti uyarısı
  * saatlik   : eski mumları genel arşive taşır (ana veritabanı hafif kalır)
  * gece      : (ml.egit_saat, ml.aktif) kural kolu karşılaştırması, giriş modeli, trader puan ağırlığı öğrenimi
                (kadro.py bu ağırlıkları puana harmanlar — anahtarlar eski ajan kodlarıyla aynı: spot_masa, lab_spot …),
                dünün günlüğü + gece rafı (günün tabloları sıkıştırılmış dosyaya)
  * ayar      : panel / Telegram ayar komutu (karar defteri `oneri` tablosuna yazılır, olay 'karar'); settings.json
                dışarıdan değişince 'gelistirme' kaydı. Stopu gevşeten / kasanın tamamını açığa bağlayan komut uygulanır
                ama karar notuna uyarı düşer (eski Risk ajanı görüşü).

Kaldırılanlar (bilerek): ajan notları (ajan_not tablosu durur, yeni not yazılmaz), konsey oylaması, ajanların otomatik kural
önerileri (sınır + oy ile kendiliğinden ayar değiştirebiliyordu; 6 önerinin hiçbiri geçmemişti, ön kayıt penceresinde
kuralın kendiliğinden değişmesi de istenmez), gece risk simülasyonu notu, gecikme anomalisi notu.
"""
from __future__ import annotations

import asyncio
import gzip
import json
import logging
import re
import time

from . import VERI
from . import ogrenme as ML

log = logging.getLogger("arkaplan")


class Arkaplan:
    def __init__(self, m):
        self.m = m
        self.hata_sayi = 0
        self.uyguluyor = False
        self._son_saat = int(time.time() // 3600)
        self._son_egitim = m.db.meta("son_egitim_gun", "")
        # açılışta dosyanın SONUNDAN başla: yeniden başlatmada eski hatalar tekrar sayılmasın
        try:
            self._log_konum = (VERI / "kayit" / "motor.log").stat().st_size
        except OSError:
            self._log_konum = 0
        m.ayar.abone.append(self._ayar_degisti)

    # ------------------------------------------------------------------ kalıcı küçük bellek (ajan_hafiza tablosu)
    def hafiza(self, ad: str, k: str, vars=None):
        v = self.m.db.val("SELECT v FROM ajan_hafiza WHERE ajan=? AND k=?", (ad, k))
        if v is None:
            return vars
        try:
            return json.loads(v)
        except (TypeError, ValueError):
            return v

    def hatirla(self, ad: str, k: str, v):
        self.m.db.x("INSERT OR REPLACE INTO ajan_hafiza(ajan,k,v,ts) VALUES (?,?,?,?)", (ad, k, json.dumps(v), time.time()))

    # ------------------------------------------------------------------ döngü
    async def calis(self):
        await asyncio.sleep(20)
        while True:
            t0 = time.time()
            for fn in (self.baglanti_denetimi, self.hata_denetimi, self.maruziyet_denetimi):
                try:
                    fn()
                except Exception:  # noqa: BLE001
                    log.exception("%s", fn.__name__)
            saat = int(time.time() // 3600)
            if saat != self._son_saat:
                self._son_saat = saat
                try:                                    # iş parçacığında (mum taşıma saat başı döngüyü kilitliyordu)
                    await asyncio.to_thread(self.mum_arsivle)
                except Exception:  # noqa: BLE001
                    log.exception("mum arşivi")
            gun = time.strftime("%Y-%m-%d")
            try:                                        # 12 Kas: buradaki bir hata bütün görevi (bağlantı/hata/maruziyet uyarıları) öldürüyordu
                if time.localtime().tm_hour == int(self.m.ayar.get("ml.egit_saat")) and gun != self._son_egitim:
                    self._son_egitim = gun
                    self.m.db.meta_yaz("son_egitim_gun", gun)
                    await self.egit()
            except Exception:  # noqa: BLE001
                log.exception("eğitim adımı")
            await asyncio.sleep(max(5.0, 60 - (time.time() - t0)))

    # ------------------------------------------------------------------ dakikalık denetimler
    def baglanti_denetimi(self):
        m = self.m
        for ad, iz in (("oda", m.izleyici_oda), ("aday", m.izleyici_aday)):
            if iz.cuzdanlar and not iz.bagli:
                k = f"kopuk_{ad}"
                bas = self.hafiza("gozcu", k) or time.time()
                self.hatirla("gozcu", k, bas)
                if time.time() - bas > 180 and not self.hafiza("gozcu", f"{k}_bildirildi"):
                    m.db.olay("uyari", f"{ad} izleyicisi {int((time.time()-bas)/60)} dk'dır kopuk (denetimle telafi ediliyor)",
                              onem=3)
                    self.hatirla("gozcu", f"{k}_bildirildi", 1)
            else:
                self.hatirla("gozcu", f"kopuk_{ad}", None)
                self.hatirla("gozcu", f"kopuk_{ad}_bildirildi", 0)
        # 25 Eki: pump.fun akışı (herkese açık RPC) 5 dk veri getirmezse bir kez uyar; gelince sıfırla
        pa = getattr(m, "pump_akis", None)
        if pa and m.ayar.get("pump_akis.acik") and time.time() - (pa.son_mesaj or pa.bas) > 300:
            if not self.hafiza("gozcu", "pump_bildirildi"):
                m.db.olay("uyari", "pump.fun akışı 5 dk'dır veri getirmiyor (herkese açık RPC engeli olabilir)", onem=3)
                self.hatirla("gozcu", "pump_bildirildi", 1)
        else:
            self.hatirla("gozcu", "pump_bildirildi", 0)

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

    def hata_denetimi(self):
        n = self._hatalar()
        saat = self.hafiza("denetci", "hata_saat", [])
        now = time.time()
        saat = [x for x in saat if now - x < 3600] + [now] * n
        self.hatirla("denetci", "hata_saat", saat[-500:])
        self.hata_sayi = len(saat)
        if len(saat) >= 20 and now - (self.hafiza("denetci", "son_uyari") or 0) > 1800:
            self.m.db.olay("uyari", f"Son 1 saatte {len(saat)} hata kaydı", onem=3)
            self.hatirla("denetci", "son_uyari", now)
        try:
            self.kota_sayaci()
        except Exception:  # noqa: BLE001
            log.exception("kota sayacı")
        r = self.m.rpc.durum()
        lim = float(self.m.ayar.get("rpc.helius_saat"))
        if r["ana"] > lim and now - (self.hafiza("denetci", "rpc_uyari") or 0) > 3 * 3600:
            log.warning("Helius saatlik %s > bütçe %.0f: %s", r["ana"], lim, r.get("ana_yontem"))
            self.hatirla("denetci", "rpc_uyari", now)

    def kota_sayaci(self):
        """12 Kas: ikinci sağlayıcının (Chainstack) etkin ucunda bu ay harcanan istek hakkı = HTTP istekleri + aday izleyici
        WS bildirimleri (her bildirim kotadan düşer). meta 'rpc2_kullanim:<uç özeti>:<YYYY-AA>'; %80'inde günde bir uyarı."""
        from .zincir.rpc import UcSecici
        m = self.m
        uc = m.rpc2_uc.url()
        if not uc:
            return
        simdi = (m.rpc2.toplam, m.izleyici_aday.bildirim)
        once = getattr(self, "_kota_son", None) or simdi
        self._kota_son = simdi
        d = max(0, simdi[0] - once[0]) + max(0, simdi[1] - once[1])
        k = f"rpc2_kullanim:{UcSecici.ozet(uc)}:{time.strftime('%Y-%m')}"
        ay = int(m.db.meta(k, 0) or 0) + d
        if d:
            m.db.meta_yaz(k, ay)
        hak = float(m.ayar.get("rpc.rpc2_ay_kota") or 0)
        self.kota_durum = {"ay": ay, "hak": int(hak), "oran": round(ay / hak, 3) if hak else None,
                           "aday_bildirim_gunluk": round(m.izleyici_aday.bildirim_gunluk)}
        if hak and ay > 0.8 * hak and time.time() - (self.hafiza("denetci", "kota_uyari") or 0) > 86400:
            m.db.olay("uyari", f"İkinci RPC (Chainstack) etkin ucunda bu ay {ay:,} / {int(hak):,} istek hakkı harcandı (%{ay / hak * 100:.0f})",
                      onem=2)
            self.hatirla("denetci", "kota_uyari", time.time())

    def maruziyet_denetimi(self):
        """Kasanın %80'inden fazlası açık işlemdeyse saatte en çok bir uyarı (önceden yalnız Risk ajanının notuydu)."""
        for t in ("spot", "kaldirac"):
            o = self.m.kasa.ozet(t)
            oran = o["acik_deger"] / max(1e-9, o["toplam"] if t == "spot" else o["toplam_usd"])
            son = self.hafiza("risk", f"uyari_{t}", 0)
            if oran > 0.8 and time.time() - son > 3600:
                self.m.db.olay("uyari", f"{t}: kasanın %{oran*100:.0f}'i açık işlemlerde", taraf=t, onem=2)
                self.hatirla("risk", f"uyari_{t}", time.time())

    def saglik(self) -> dict:
        m = self.m
        return {"hata_saat": self.hata_sayi, "rpc": m.rpc.durum(), "rpc2_kota": getattr(self, "kota_durum", None),
                "jupiter": m.jup.durum(), "hl": m.hl.say,
                "hl_agirlik": m.hl.dk_agirlik, "fiyat": m.fiyat.durum(),
                "eslesme": {**getattr(getattr(m, "eslesme", None), "say", {}),
                            "calisan": getattr(getattr(m, "eslesme", None), "_calisan", 0)}}

    # ------------------------------------------------------------------ saatlik / gece
    def mum_arsivle(self):
        db, ar = self.m.db, self.m.arsiv
        sinir = int(time.time() - 3 * 86400)
        toplam = 0
        while toplam < 100000:
            rows = db.q("SELECT varlik, ts, o, h, l, c, v FROM mum WHERE ts < ? LIMIT 5000", (sinir,))   # kısa yazma kilidi
            if not rows:
                break
            ar.xmany("INSERT OR IGNORE INTO mum(varlik,ts,o,h,l,c,v) VALUES (?,?,?,?,?,?,?)", [tuple(r.values()) for r in rows])
            db.xmany("DELETE FROM mum WHERE varlik=? AND ts=?", [(r["varlik"], r["ts"]) for r in rows])
            toplam += len(rows)
        if toplam:
            log.info("%d mum arşive taşındı", toplam)
        return toplam

    async def egit(self):
        """Gece eğitimi. Sıra ve anahtarlar eski ajanlarla aynı (spot_masa / kaldirac_masa / lab_spot / lab_kaldirac)."""
        if not self.m.ayar.get("ml.aktif"):
            return
        db = self.m.db
        min_ornek = int(self.m.ayar.get("ml.min_ornek"))
        isler = [("spot kol karşılaştırması", lambda: ML.kol_karsilastir(db, "spot")),
                 ("kaldıraç kol karşılaştırması", lambda: ML.kol_karsilastir(db, "kaldirac"))]
        # 24 Kas (Neon denetimi S35): ağırlık harmanı kapalıyken (ml.harman_max 0, 23 Kas) puan ağırlığı eğitimi ve hiçbir yerde
        # okunmayan giriş modeli her gece 175 bin satır tarıyordu -> yalnız harman açıksa çalışır.
        if float(self.m.ayar.get("ml.harman_max") or 0) > 0:
            isler += [("spot giriş modeli", lambda: ML.giris_ogren(db)),
                      ("spot puan ağırlığı", lambda: ML.agirlik_ogren(db, "spot", min_ornek=min_ornek)),
                      ("kaldıraç puan ağırlığı", lambda: ML.agirlik_ogren(db, "kaldirac", min_ornek=min_ornek))]
        isler.append(("günlük + raf", self.gunluk_raf))
        for ad, fn in isler:
            try:
                await asyncio.to_thread(fn)
            except Exception:  # noqa: BLE001
                log.exception("gece eğitimi: %s", ad)
        db.olay("sistem", "Gece eğitimi tamamlandı", onem=1)

    def gunluk_raf(self):
        dun = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        bas = time.mktime(time.strptime(dun, "%Y-%m-%d"))
        # 24 Kas (Neon denetimi S35): kasa.bugun() BUGÜNÜN (gece 03:00'te 3 saatlik) özetini dünün tarihine yazıyordu
        ozet = {}
        for t in ("spot", "kaldirac"):
            g = 1 if self.m.kasa.mod(t) == "gercek" else 0
            r = self.m.db.one("SELECT COUNT(*) n, COALESCE(SUM(pnl),0) pnl, COALESCE(SUM(pnl > 0),0) kazanan,"
                              " COALESCE(SUM(maliyet),0) yatirilan FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali'"
                              " AND gercek=? AND kapanis_ts>=? AND kapanis_ts<?", (t, g, bas, bas + 86400)) or {}
            ozet[t] = {**r, "acilan": self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf=? AND defter='ana' AND gercek=?"
                                                    " AND acilis_ts>=? AND acilis_ts<?", (t, g, bas, bas + 86400), 0)}
        self.m.arsiv.x("INSERT OR REPLACE INTO gunluk(gun, tur, metin, veri) VALUES (?,?,?,?)",
                       (dun, "ozet", "", json.dumps(ozet)))
        klasor = VERI / "raf" / dun[:7]
        klasor.mkdir(parents=True, exist_ok=True)
        for tablo, kol in (("pozisyon", "acilis_ts"), ("sinyal", "ts"), ("olay", "ts"), ("lab_sonuc", "cikis_ts")):
            rows = self.m.db.q(f"SELECT * FROM {tablo} WHERE {kol}>=? AND {kol}<?", (bas, bas + 86400))
            if not rows:
                continue
            yol = klasor / f"{dun}_{tablo}.jsonl.gz"
            with gzip.open(yol, "wt", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            self.m.arsiv.x("INSERT OR REPLACE INTO raf(gun, tablo, dosya, satir, ts) VALUES (?,?,?,?,?)",
                           (dun, tablo, str(yol), len(rows), time.time()))

    # ------------------------------------------------------------------ ayar komutları ve karar defteri
    def _uyari(self, deg: dict) -> list[str]:
        out = []
        for k, v in deg.items():
            if k in ("spot.stop_pct", "kaldirac.stop_marj_pct", "kaldirac.secim_stop_fiyat_pct") and isinstance(v, (int, float)):
                try:
                    if float(v) > float(self.m.ayar.get(k)) + 15:
                        out.append(f"{k}: stop çok gevşiyor")
                except (TypeError, ValueError):
                    pass
            if k == "boyut.maks_acik_oran" and isinstance(v, (int, float)) and float(v) > 0.95:
                out.append("kasanın tamamı açık işleme bağlanmamalı")
        return out

    def ayar_komutu(self, degisiklik: dict, baslik: str = "Kullanıcı komutu") -> dict:
        """Kullanıcı komutu HER ZAMAN uygulanır; riskli ise karar notuna uyarı düşer."""
        uyari = self._uyari(degisiklik)
        oid = self.m.db.ekle("oneri", dict(ts=time.time(), ajan="kullanici", baslik=baslik, metin="kullanıcı komutu",
                                           degisiklik=degisiklik, kaynak="kullanici", durum="uygulandi"))
        self.uyguluyor = True
        try:
            self.m.ayar.ayarla(degisiklik, kim=f"komut #{oid}")
        finally:
            self.uyguluyor = False
        notu = "kullanıcı komutu" + (" · uyarı: " + "; ".join(uyari) if uyari else "")
        self.m.db.x("UPDATE oneri SET durum='uygulandi', karar_ts=?, karar_notu=? WHERE id=?", (time.time(), notu, oid))
        self.m.db.olay("karar", f"Ayar #{oid} {baslik}: uygulandı ({notu})", onem=3,
                       veri={"oneri": oid, "durum": "uygulandi", "degisiklik": degisiklik})
        return self.m.db.one("SELECT * FROM oneri WHERE id=?", (oid,))

    def _ayar_degisti(self, yollar: set[str]):
        if self.uyguluyor:
            return
        yollar = {y for y in yollar if not y.startswith("anahtar")}
        if not yollar:
            return
        try:
            deg = {y: self.m.ayar.get(y) for y in sorted(yollar)}
            self.m.db.ekle("oneri", dict(ts=time.time(), ajan="gelistirme", baslik="Ayar değişikliği (geliştirme)",
                                         metin="settings.json dışarıdan güncellendi", degisiklik=deg, kaynak="gelistirme",
                                         durum="kayit", karar_ts=time.time(), karar_notu="kayıt"))
        except Exception:  # noqa: BLE001
            log.exception("geliştirme kaydı")
