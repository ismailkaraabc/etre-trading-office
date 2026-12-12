"""Kadro yöneticisi (iki taraf): parametreleri topla -> puanla -> aday / oda / deneme / elendi geçişleri.

Kurallar (kural kitabında da yazar):
  * Elendi: bot (günde ≥ bot_gunluk yeni token, ya da makine izi), scalper (medyan tutma < scalper_dk), kaldıraçta HFT.
  * Aday kadro (≤ aday_max): puan ≥ eşik (eşik doluluğa göre kendini ayarlar; düşen 5 puan tolerans).
  * Ana oda (en çok oda_max): aday + lab'a girdikten sonraki son test_n canlı gölge: kırpık (+%30) toplam > 0,
    kazanma ≥ test_kazanma_oran, en iyi hariç > 0 (puan.oda_testi; 22 Eki: 'son 5 toplam > 0' şans seçiyordu).
    Kaldıraç geçmiş doldurma sonuçları (kaynak='gecmis') ne puana ne teste girer (canlıyla ters ilişkili). Oda tavanı
    aşılırsa (tavan düşürüldüğünde) en düşük puanlılar adaya döner; açık işlemleri kurallarla kapanır.
    Oda doluysa ve daha iyi biri gelirse en kötü (puan) aday kadroya döner.
  * Oda < oda_min ise boş koltuklar en iyi adaylarla 'deneme' (yarım tutar) doldurulur; oda_min 0 = deneme kapalı
    (20 Ekim kullanıcı kararı: oda 0–10, yalnız kanıtlanmış trader).
  * Odadaki trader'ın ana defterde kapanan son art_arda_zarar işlemi zararsa aday kadroya döner (yeni test penceresi).
  * İzleme (≤ izle_max): dolarsa en zayıf / en hareketsiz 'izleniyor' çıkarılır.
Odadan çıkan trader'ın açık işlemleri hemen kapatılmaz; normal kurallarla kapanır.
"""
from __future__ import annotations

import json
import logging
import statistics as st
import time
from collections import defaultdict

from . import puan as P
from .trader import KOPYALANIR

log = logging.getLogger("kadro")
ODA_DEGIS_FARK = 0.10     # oda doluyken yer değiştirme: yeni gelenin kırpık toplamı en zayıf üyeninkinden en az bu kadar iyi


TEMIZ_VERI = {"spot": "2026-10-23 19:00", "kaldirac": "2026-10-19 23:00"}   # fiyat düzeltmesi sonrası lab verisi
_KOLTUK_NEDENLERI = ("deneme koltuğu gerçek üyeye verildi", "deneme koltuğu kapalı", "deneme koltuğu gerekmiyor",
                     "saattir alım yok", "oda tavanı", "oda dolu, daha iyisi geldi")


def _koltuk_nedeni(neden: str | None) -> bool:
    """Koltuk kaybı sonuçtan değil yer darlığından / hareketsizlikten mi (test penceresi korunur)."""
    n = neden or ""
    return any(k in n for k in _KOLTUK_NEDENLERI) or (n.startswith("deneme koltuğu ") and "indi" in n)


def _skor(ts: dict) -> tuple:
    """Oda sıralaması: gölge testinin kırpık toplamı, eşitlikte gölge sayısı (puan değil)."""
    return (float(ts.get("kirpik") or 0.0), int(ts.get("n") or 0))


class Kadro:
    def __init__(self, m, taraf: str):
        self.m, self.taraf = m, taraf
        self.L = f"lab_{taraf}"
        self.son_tur = 0.0
        self.esik = None
        self.son_ozet: dict = {}
        import threading
        self._tur_kilit = threading.Lock()
        self._buyuk_kilit = threading.Lock()       # 30 Eki: büyük alıcı önbelleği (kadro iş parçacığı + ana döngü)
        self._buyuk_son_id = None

    def ayar(self, k: str):
        return self.m.ayar.get(f"{self.L}.{k}")

    def agirlik(self) -> dict:
        w = dict(P.ONSEL[self.taraf])
        ogren = self.m.db.one("SELECT agirlik FROM model WHERE ajan=? AND ad='puan_agirlik'",
                              (f"lab_{self.taraf}",))
        if ogren and ogren.get("agirlik"):
            try:
                ml = json.loads(ogren["agirlik"])
                h = float(self.m.ayar.get("ml.harman_max"))
                for k in w:
                    if k in ml:
                        w[k] = (1 - h) * w[k] + h * float(ml[k])
            except (ValueError, TypeError):
                pass
        return w

    # ------------------------------------------------------------------ ham parametreler
    def _spot_ham(self, izlenen: list[dict]) -> tuple[dict, dict]:
        now = time.time()
        gun = float(self.ayar("karne_gun"))
        bas = now - gun * 86400
        ids = [t["id"] for t in izlenen]
        if not ids:
            return {}, {}
        q = ",".join("?" * len(ids))
        sonuc = defaultdict(list)
        for r in self.m.db.q(f"SELECT trader_id, sonuc, cikis_ts, bant FROM lab_sonuc WHERE taraf='spot' AND kol='ana'"
                             f" AND cikis_ts>=? AND trader_id IN ({q})", [bas] + ids):
            sonuc[r["trader_id"]].append(r)
        alim = defaultdict(list)
        ilk_alim: dict = {}
        ilk_satis: dict = {}
        kendi = defaultdict(lambda: [0.0, 0.0, 0])                  # pnl, alım hacmi, pnl'li satış sayısı
        boylar = defaultdict(list)
        for r in self.m.db.q(f"SELECT trader_id, ts, yon, varlik, usd, ekstra FROM sinyal WHERE taraf='spot' AND ts>=?"
                             f" AND trader_id IN ({q}) ORDER BY ts", [bas] + ids):
            k = (r["trader_id"], r["varlik"])
            if r["yon"] == "buy":
                if k not in ilk_alim:
                    ilk_alim[k] = r["ts"]
                    alim[r["trader_id"]].append(r["ts"])
                    boylar[r["trader_id"]].append(round(r["usd"] or 0, 0))
                kendi[r["trader_id"]][1] += r["usd"] or 0
            else:
                if k in ilk_alim and k not in ilk_satis:
                    ilk_satis[k] = r["ts"]
                try:
                    e = json.loads(r["ekstra"] or "{}")
                    if e.get("pnl") is not None:
                        kendi[r["trader_id"]][0] += float(e["pnl"])
                        kendi[r["trader_id"]][2] += 1
                except (ValueError, TypeError):
                    pass
        tutma = defaultdict(list)
        for k, b in ilk_alim.items():
            if k in ilk_satis:
                tutma[k[0]].append((ilk_satis[k] - b) / 60)
        ham, bayrak = {}, {}
        bot_g = float(self.ayar("bot_gunluk"))
        for t in izlenen:
            tid = t["id"]
            g = P.golge_ozet(sonuc.get(tid, []))
            ts_list = alim.get(tid, [])
            gozlem_gun = max(1.0, min(gun, (now - max(bas, t.get("eklenme_ts") or bas)) / 86400))
            gunluk = len(ts_list) / gozlem_gun if ts_list else 0.0
            med_tut = st.median(tutma[tid]) if len(tutma.get(tid, [])) >= 3 else None
            pnl, hacim, pnl_n = kendi[tid]
            prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
            ham[tid] = {
                "golge": g.get("buz") if g.get("n") else None,
                # 23 Eki: pnl yalnız akış satışında var; zincirden izlenen trader'da pnl yoksa 0 değil bilinmiyor (198 trader 0'dı)
                "kendi": (pnl / hacim) if hacim > 200 and pnl_n else None,
                "gecmis": prm.get("gecmis_roi") if prm.get("gecmis_roi") is not None else prm.get("fg_roi_kirpik"),
                "kazanma": g.get("kazanma") if g.get("n", 0) >= 3 else prm.get("fg_kazanma"),
                "siklik": P.siklik_puan(gunluk, bot_g) if ts_list else None,
                "tutma": P.tutma_puan(med_tut if med_tut is not None else prm.get("fg_tutma_dk")),
                "yakala": g.get("yakala"),
                "tutarli": g.get("poz_gun") if g.get("gun_n", 0) >= 2 else None,
                "bagimsiz": g.get("ex") if g.get("n", 0) >= 3 else None,
                "ivme": g.get("ivme") if g.get("n", 0) >= 5 else None,
                "_n": g.get("n", 0), "_ort": g.get("ort"), "_gunluk": round(gunluk, 2), "_tutma_dk": med_tut,
            }
            bayrak[tid] = self._bot_mu(ts_list, boylar.get(tid, []), gunluk, med_tut, len(tutma.get(tid, [])))
        return ham, bayrak

    def _bot_mu(self, ts_list, boylar, gunluk, med_tut, n_tut) -> str | None:
        if gunluk >= float(self.ayar("bot_gunluk")):
            return f"bot: günde {gunluk:.0f} yeni token"
        if len(ts_list) >= 30:
            ara = [b - a for a, b in zip(ts_list, ts_list[1:]) if b > a]
            if ara and st.mean(ara) > 0:
                cv = st.pstdev(ara) / st.mean(ara)
                ayni = max((boylar.count(b) for b in set(boylar)), default=0) / len(boylar) if boylar else 0
                if cv < 0.25 and ayni > 0.8:
                    return f"bot: makine izi (düzenli aralık, %{ayni*100:.0f} aynı tutar)"
        if med_tut is not None and n_tut >= 5:
            if med_tut < 0.5:
                return f"bot: medyan tutma {med_tut*60:.0f} sn"
            if med_tut < float(self.ayar("scalper_dk")):
                return f"scalper: medyan tutma {med_tut:.1f} dk"
        return None

    def _kal_ham(self, izlenen: list[dict]) -> tuple[dict, dict]:
        now = time.time()
        gun = float(self.ayar("karne_gun"))
        bas = now - gun * 86400
        ids = [t["id"] for t in izlenen]
        if not ids:
            return {}, {}
        q = ",".join("?" * len(ids))
        sonuc = defaultdict(list)
        # 22 Eki: geçmiş oynatma (kaynak='gecmis') puana da girmez — canlı gölgeyle TERS ilişkili çıktı (rho −0.44, n=42)
        for r in self.m.db.q(f"SELECT trader_id, sonuc, cikis_ts, bant FROM lab_sonuc WHERE taraf='kaldirac' AND"
                             f" kol='ana' AND kaynak<>'gecmis' AND cikis_ts>=? AND trader_id IN ({q})", [bas] + ids):
            sonuc[r["trader_id"]].append(r)
        ham, bayrak = {}, {}
        for t in izlenen:
            prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
            g = P.golge_ozet(sonuc.get(t["id"], []))
            taze_d = (prm.get("dogrula_ts") or 0) > now - 3 * 86400       # kendi 7 günlük dolum analizimiz
            taze_l = (prm.get("lider_ts") or 0) > now - 3 * 86400         # güncel liderlik tablosu
            gunluk = prm.get("islem_gunluk") if taze_d else None          # v1'in 'dolum sayısı' işlem değildir
            hesap = prm.get("hesap") if (taze_d or taze_l) else None
            ham[t["id"]] = {
                "golge": g.get("buz") if g.get("n") else None,
                "ay_roi": prm.get("ay_roi"), "hafta_roi": prm.get("hafta_roi"),
                "hesap": (None if not hesap else min(1.0, max(0.0, (hesap - 5000) / 500000)) ** 0.5),
                "dusus": prm.get("dusus"),
                "kazanma": g.get("kazanma") if g.get("n", 0) >= 3 else prm.get("kazanma"),
                "siklik": P.siklik_puan(gunluk, float(self.ayar("hft_gunluk"))) if gunluk is not None else None,
                "tutma": P.tutma_puan(prm.get("tutma_dk")),
                "kaldirac": (None if prm.get("ort_kaldirac") is None else max(0.0, 1 - abs(prm["ort_kaldirac"] - 4) / 20)),
                "tutarli": g.get("poz_gun") if g.get("gun_n", 0) >= 2 else prm.get("tutarli"),
                "_n": g.get("n", 0), "_ort": g.get("ort"), "_gunluk": gunluk,
            }
            b = None
            if gunluk is not None and gunluk >= float(self.ayar("hft_gunluk")):
                b = f"HFT: günde {gunluk:.0f} işlem"
            elif prm.get("tutma_dk") is not None and prm["tutma_dk"] < float(self.ayar("scalper_dk")):
                b = f"scalper: medyan tutma {prm['tutma_dk']:.1f} dk"
            elif hesap is not None and hesap < float(self.ayar("min_hesap_usd")):
                b = f"hesap küçük ({hesap:,.0f}$)"
            bayrak[t["id"]] = b
        return ham, bayrak

    # ------------------------------------------------------------------ test penceresi
    def test(self, t: dict) -> dict:
        """Ana oda testi (puan.oda_testi): son test_n canlı gölge — kırpık toplam > 0, kazanma ≥ test_kazanma_oran,
        en iyi hariç > 0. Geçmiş doldurma (kaynak='gecmis') sayılmaz."""
        n = int(self.ayar("test_n"))
        lab = self.m.spot_lab if self.taraf == "spot" else self.m.kal_lab
        rs = lab.sonuclar(t["id"], bas_ts=t.get("lab_giris_ts") or 0, canli=True)
        return P.oda_testi([max(-1.0, min(3.0, r["sonuc"])) for r in rs], n,
                           float(self.ayar("test_kazanma_oran") or 0.5), float(self.ayar("test_kirp_pct") or 30) / 100)

    def deneme_test(self, t: dict) -> dict:
        """Deneme koltuğu şartı (tam testten önce, sıkı): en az deneme_n canlı gölge; her sonuç +30%'la
        sınırlanınca toplam > 0 (tek bir uç kazanç zararları örtmesin); sonuçların en az deneme_kazanma'sı (2/3) kârlı."""
        n, dn = int(self.ayar("test_n")), int(self.ayar("deneme_n") or 3)
        oran = self.ayar("deneme_kazanma")
        oran = 2 / 3 if oran is None else float(oran)
        lab = self.m.spot_lab if self.taraf == "spot" else self.m.kal_lab
        son = [r["sonuc"] for r in lab.sonuclar(t["id"], bas_ts=t.get("lab_giris_ts") or 0, canli=True)][-n:]
        sinirli = sum(min(r, 0.30) for r in son)
        kaz = sum(1 for r in son if r > 0)
        return {"n": len(son), "gerek": dn, "toplam": sum(son), "sinirli": sinirli, "kar": kaz,
                "gecti": len(son) >= dn and sinirli > 0 and kaz >= oran * len(son) - 1e-9}

    # ------------------------------------------------------------------ tur
    def tur(self):
        """Tam kadro turu (yenile_dk'da bir; ayrıca lab sonucu geldikçe hafif kontrol). 24 Eki: iki ayrı döngü (zamanlı tur
        ve hizli_kadro) aynı anda iki iş parçacığında tur çalıştırabiliyordu (aynı boş koltuğu ikisi birden doldurur);
        tur sürerken gelen ikinci çağrı atlanır."""
        if not self._tur_kilit.acquire(blocking=False):
            return
        try:
            self._elle_izle()
            self._tur()
        finally:
            self._tur_kilit.release()

    def _elle_kimlik(self) -> set:
        if self.taraf != "kaldirac":
            return set()
        elle = {str(a).strip().lower() for a in (self.ayar("elle_izle") or ()) if str(a).strip().lower().startswith("0x")}
        ls = getattr(self.m, "kal_liste", None)           # 3 Ara: liste adayları da gözlem süresince izlemede tutulur
        return elle | (ls.aday_kimlik() if ls is not None else set())

    def _elle_izle(self):
        """3 Ara: lab_kaldirac.elle_izle listesindeki cüzdanlar izlemede tutulur: kayıtlı değilse eklenir, çıkarılmışsa (kapasite
        beklemesi dahil) geri alınır. Elenmiş (HFT / scalper) ve yasaklıya dokunulmaz; kadro kuralları aynen işler."""
        liste = self._elle_kimlik()
        if not liste:
            return
        K = self.m.kayit
        var = {str(t["kimlik"]).lower(): t for t in K.liste(self.taraf)}
        for a in sorted(liste):
            t = var.get(a)
            try:
                if not t:
                    K.ekle(self.taraf, a, a[:10], a, "elle", takip="hl")
                    log.info("elle izleme: %s eklendi", a[:10])
                elif t["durum"] == "cikarildi":
                    K.durum(t["id"], "izleniyor", "elle izleme listesinde: yeniden izlemeye alındı", olay=False)
            except Exception as e:  # noqa: BLE001
                log.warning("elle izleme %s: %r", a[:10], e)

    def _pencere_onar(self):
        """26 Eki, tek seferlik: koltuktan sonuç dışı nedenle (yer darlığı, boşta, tavan, yer değiştirme) düşüp test
        penceresi sıfırlanmış aday/izlenenlerin penceresi trader_log'dan yeniden kurulur: başlangıç = son SONUÇLA düşüş
        (ya da eklenme), en erken temiz veri başlangıcı (fiyat düzeltmesi öncesi gölgeler geri gelmez)."""
        komut = f"kadro_pencere_onar_v1_{self.taraf}"
        if self.m.db.meta(komut) or not self.ayar("koltuk_pencere_koru"):
            return
        temiz = time.mktime(time.strptime(TEMIZ_VERI[self.taraf], "%Y-%m-%d %H:%M"))
        onarilan = 0
        for t in self.m.kayit.liste(self.taraf, ("aday", "izleniyor")):
            bas = float(t.get("eklenme_ts") or 0)
            for r in self.m.db.q("SELECT ts, eski, yeni, neden FROM trader_log WHERE trader_id=? ORDER BY ts, id", (t["id"],)):
                if r["eski"] in KOPYALANIR and r["yeni"] in ("aday", "izleniyor") and not _koltuk_nedeni(r["neden"]):
                    bas = r["ts"]
            yeni = max(bas, temiz)
            if yeni < (t.get("lab_giris_ts") or 0) - 1:
                self.m.db.guncelle("trader", t["id"], {"lab_giris_ts": yeni})
                onarilan += 1
        if onarilan:
            self.m.kayit.yenile()
        self.m.db.meta_yaz(komut, onarilan or -1)
        log.info("kadro %s: %d trader'ın test penceresi geri yüklendi (koltuk kaybında sıfırlanmıştı)", self.taraf, onarilan)

    def _tur(self):
        self.son_tur = time.time()
        K = self.m.kayit
        self._pencere_onar()
        izlenen = K.liste(self.taraf, ("izleniyor", "aday", "oda", "deneme", "elendi"))
        ham, bayrak = self._spot_ham(izlenen) if self.taraf == "spot" else self._kal_ham(izlenen)
        if not ham:
            return
        saf = {k: {p: v for p, v in h.items() if not p.startswith("_")} for k, h in ham.items()}
        sira = P.siralar(self.taraf, saf)
        puanlar = P.puanla(self.taraf, saf, self.agirlik(), sira)
        for t in izlenen:
            tid = t["id"]
            # 24 Eki: yalnız kadronun kendi alanları en güncel kayda birleştirilir (eski kopyayla ezme yok)
            deg = {"p": saf[tid],                                                      # puan bileşenleri (ham: 0–1 / oran)
                   # 23 Eki: panelin gösterdiği yüzdelik sıra (0–100); değeri olmayan parametre yazılmaz (puanda 35 sayılır)
                   "s": {p: round(sira[p][tid], 1) for p, v in saf[tid].items() if v is not None and p in sira},
                   "bayrak": bayrak.get(tid)}
            deg.update({k: v for k, v in ham[tid].items() if k.startswith("_")})      # özet istatistikler
            K.param_guncelle(tid, deg, round(puanlar.get(tid, 0), 2), puan_yaz=True)
        # 24 Eki: kayan eşik kalıcı (meta) — bellekte iken her motor yeniden başlatmada aday_esik'e (60) dönüyor, 51–52'ye
        # inmiş eşikle aday olanlar ilk turda düşüyordu (Robot_guy 24 Eki'de 3 kez aday->izleniyor, günde 40–80 başlatma)
        if self.esik is None:
            kayitli = self.m.db.meta(f"kadro_esik_{self.taraf}")
            self.esik = float(kayitli) if kayitli is not None else None
        esik = self.esik if self.esik is not None else float(self.ayar("aday_esik"))
        uygun = {tid: p for tid, p in puanlar.items() if not bayrak.get(tid)}
        self.esik = P.esik_ayarla(list(uygun.values()), int(self.ayar("aday_max")), esik,
                                  float(self.ayar("esik_min")), float(self.ayar("esik_max")))
        self.m.db.meta_yaz(f"kadro_esik_{self.taraf}", self.esik)
        esik = self.esik
        guncel = {t["id"]: K.get(t["id"]) for t in izlenen}
        # 1) elenenler
        for tid, b in bayrak.items():
            t = guncel[tid]
            if b and t["durum"] != "elendi":
                K.durum(tid, "elendi", b)
            elif not b and t["durum"] == "elendi":
                K.durum(tid, "izleniyor", "eleme nedeni kalktı")
        # 2) aday kadro
        aday_max = int(self.ayar("aday_max"))
        sirali = sorted(uygun.items(), key=lambda kv: -kv[1])
        hedef_aday = {tid for tid, p in sirali if p >= esik}
        tolerans = {tid for tid, p in sirali if p >= esik - 5}
        kadro_ust = {t["id"] for t in K.liste(self.taraf, ("aday", "oda", "deneme"))}
        secilen = [tid for tid, _ in sirali if tid in hedef_aday or (tid in kadro_ust and tid in tolerans)][:aday_max]
        secilen_set = set(secilen)
        for tid in secilen:
            t = K.get(tid)
            if t["durum"] == "izleniyor":
                K.durum(tid, "aday", f"puan {puanlar[tid]:.0f} ≥ eşik {esik:.0f}", olay=True)
        for t in K.liste(self.taraf, ("aday",)):
            if t["id"] not in secilen_set and not bayrak.get(t["id"]):
                K.durum(t["id"], "izleniyor", f"puan {puanlar.get(t['id'], 0):.0f} eşiğin ({esik:.0f}) altına düştü")
        # 24 Eki (kullanıcı kararı): odadan çıkış artık puana değil gölge testine bağlı (_oda içinde). Puan sonraki sonucu
        # öngörmüyordu (rho ~0); puan yalnız aday havuzu ve izleme kapasitesi için kullanılır.
        # kullanıcı komutu (meta {taraf}_oda_yeniden_sec = 1, tek seferlik): oda testini (temiz veriyle) geçmeyen oda
        # üyeleri adaya döner; boşluklar aşağıda mevcut kurallarla dolar. 24 Eki: spot lab eski fiyat hatası temizlenince
        # oda üyelerinin hiçbiri testi geçmiyordu ama oda testi bozulması tek başına odadan çıkarmaz.
        self._yeniden_sec()
        # 3) ana oda
        self._oda(puanlar)
        # 4) izleme kapasitesi
        self._buyuk_alici_geri_al()
        self._kapasite(puanlar, ham)
        try:
            from .ogrenme import param_anlik
            param_anlik(self.m.db, self.taraf)
        except Exception:  # noqa: BLE001
            log.exception("parametre anlık görüntüsü")
        self.son_ozet = {"esik": esik, "izlenen": len(izlenen), "aday": len(K.liste(self.taraf, ("aday",))),
                         "oda": len(K.liste(self.taraf, ("oda",))), "deneme": len(K.liste(self.taraf, ("deneme",))),
                         "elendi": len(K.liste(self.taraf, ("elendi",))), "ts": time.time()}

    def _yeniden_sec(self) -> list[int]:
        """meta {taraf}_oda_yeniden_sec = 1 ise (tek seferlik) oda testini geçmeyen oda üyelerini adaya döndürür."""
        komut = f"{self.taraf}_oda_yeniden_sec"
        if not self.m.db.meta(komut):
            return []
        self.m.db.meta_yaz(komut, 0)
        dusen = []
        for t in self.m.kayit.liste(self.taraf, ("oda",)):
            ts = self.test(t)
            if not ts["gecti"]:
                self.m.kayit.durum(t["id"], "aday", f"temiz veriyle yeniden seçim (kullanıcı): oda testi geçmiyor — "
                                                    f"{ts['neden']} (son {ts['n']} gölge, toplam {ts['toplam']*100:+.0f}%)")
                dusen.append(t["id"])
        log.info("kadro %s: yeniden seçim komutu, %d oda üyesi adaya döndü", self.taraf, len(dusen))
        return dusen

    def _oda(self, puanlar: dict):
        K = self.m.kayit
        mx, mn = int(self.ayar("oda_max")), int(self.ayar("oda_min"))
        koru = bool(self.ayar("koltuk_pencere_koru"))   # 26 Eki: sonuç dışı koltuk kaybında gölge sayacı sıfırlanmaz
        # boş koltuk: odaya gireli ve son alımından beri oda_bosta_saat geçen üye adaya döner (21 Eki: 10 koltuğun 4'ü
        # 2 gün hiç işlem yapmadı); geri dönmek için yeniden test geçmesi gerekmez, puanı yeterse ilk turda döner
        bosta = float(self.ayar("oda_bosta_saat") or 0)
        now = time.time()
        yon = "AND yon='buy'" if self.taraf == "spot" else ""

        def bos_mu(t) -> bool:
            son = self.m.db.val(f"SELECT MAX(ts) FROM sinyal WHERE trader_id=? {yon}", (t["id"],), 0) or 0
            return bosta > 0 and now - son >= bosta * 3600

        def koltukta_bos(t) -> bool:
            """Koltuktaki üye: boşta sayacı son alımdan; hiç alımı görülmemişse (yalnız akıştan / yeni) koltuğa girişten."""
            son = self.m.db.val(f"SELECT MAX(ts) FROM sinyal WHERE trader_id=? {yon}", (t["id"],), 0) or 0
            ref = son if son else (t.get("durum_ts") or now)
            return bosta > 0 and now - ref >= bosta * 3600

        # 24 Eki (kullanıcı kararı): oda GÖLGE TESTİNE dayanır, puana değil.
        #   giriş: aday/deneme/izlenen + oda testi geçer (kırpık toplam > 0, kazanma, en iyi hariç > 0) + aktif (+ spot cüzdan)
        #   çıkış: güncel test penceresinde kırpık toplam ≤ 0 (girişin üç şartından yalnız temeli: aradaki fark histerezis;
        #          çıkınca lab_giris_ts sıfırlanır, yeniden giriş için test_n YENİ gölge gerekir -> gir-çık döngüsü yok)
        #   sıralama / yer değiştirme / tavan: kırpık toplam (eşitlikte gölge sayısı); yer değiştirme için açık fark gerekir
        for t in K.liste(self.taraf, ("oda",)):
            # 24 Eki: boşta sayacı son ALIMDAN (koltuğa girişten değil): giriş zaten aktiflik ister; 16:05'te 72 sa
            # kuralıyla 26–65 sa işlemsiz girenler, 24 sa kuralına geçince giriş anından 24 sa daha korunuyordu
            if koltukta_bos(t):
                K.durum(t["id"], "aday", f"{bosta:.0f} saattir alım yok: koltuk aktif bir trader'a", pencere_koru=koru)
                continue
            ts = self.test(t)
            if ts["n"] >= ts["gerek"] and ts["kirpik"] <= 0:
                K.durum(t["id"], "aday", f"oda testi bozuldu: son {ts['n']} gölge kırpık toplam {ts['kirpik']*100:+.1f}%",
                        veri={"test": ts})
        oda = K.liste(self.taraf, ("oda",))
        skor = {t["id"]: _skor(self.test(t)) for t in oda}
        gecenler = []
        for t in K.liste(self.taraf, ("aday", "deneme", "izleniyor")):
            if json.loads(t.get("param") or "{}").get("bayrak"):
                continue
            ts = self.test(t)
            if not ts["gecti"]:
                continue
            if self.taraf == "spot" and not self._cuzdan_hazir(t):
                continue                       # zincirden izlenemeyen / doğrulanmamış cüzdan kopyalanamaz
            if not bos_mu(t):
                gecenler.append((t, ts))
        gecenler.sort(key=lambda x: _skor(x[1]), reverse=True)
        for t, ts in gecenler:
            oda = K.liste(self.taraf, ("oda",))
            neden = (f"{t['durum']} + oda testi geçti (son {ts['n']} gölge: kırpık toplam {ts['kirpik']*100:+.1f}%, "
                     f"kazanma %{ts['kazanma']*100:.0f})")
            if len(oda) < mx:
                K.durum(t["id"], "oda", neden, veri={"test": ts, "puan": puanlar.get(t["id"])})
                skor[t["id"]] = _skor(ts)
                continue
            en_kotu = min(oda, key=lambda x: skor.get(x["id"], (0.0, 0)))
            k_eski = skor.get(en_kotu["id"], (0.0, 0))[0]
            if ts["kirpik"] >= k_eski + ODA_DEGIS_FARK:
                K.durum(en_kotu["id"], "aday", f"oda dolu, daha iyisi geldi ({t.get('ad') or t['id']} kırpık toplam "
                                               f"{ts['kirpik']*100:+.0f}% > {k_eski*100:+.0f}%)", pencere_koru=koru)
                K.durum(t["id"], "oda", neden + " · en zayıfın yerine", veri={"test": ts, "puan": puanlar.get(t["id"])})
                skor.pop(en_kotu["id"], None)
                skor[t["id"]] = _skor(ts)
        # tavan: oda_max düşürüldüyse fazlalar (en düşük kırpık toplam) adaya döner
        oda = K.liste(self.taraf, ("oda",))
        if len(oda) > mx:
            for t in sorted(oda, key=lambda x: skor.get(x["id"], (0.0, 0)))[:len(oda) - mx]:
                K.durum(t["id"], "aday", f"oda tavanı {mx}: gölge testi en zayıflardan (kırpık toplam "
                                         f"{skor.get(t['id'], (0.0, 0))[0]*100:+.0f}%), açık işlemleri kurallarla kapanır",
                        pencere_koru=koru)
        # deneme: oda < mn -> boşluk yalnız sıkı deneme şartını geçen aktif adaylarla dolar (yarım tutar)
        oda = K.liste(self.taraf, ("oda",))
        for t in K.liste(self.taraf, ("deneme",)):
            dt = self.deneme_test(t)
            if not dt["gecti"]:
                K.durum(t["id"], "aday", f"deneme şartı bozuldu (son {dt['n']} gölge: {dt['kar']} kârlı, sınırlı toplam "
                                         f"{dt['sinirli']*100:+.1f}%)")
            elif self._cuzdansiz_dustu(t):
                K.durum(t["id"], "aday", "cüzdansız deneme: oda testi artık geçmiyor")
            elif koltukta_bos(t):
                K.durum(t["id"], "aday", f"{bosta:.0f} saattir alım yok: deneme koltuğu aktif bir trader'a", pencere_koru=koru)
        deneme = K.liste(self.taraf, ("deneme",))
        # 26 Eki (kullanıcı): deneme_koltuk > 0 -> deneme koltukları odadan bağımsız sabit sayı; oda büyüyünce iyi giden
        # deneme üyesi atılmaz, yalnız sonuçla (deneme şartı / art arda zarar) ya da boşta kalınca düşer
        dk = int(self.ayar("deneme_koltuk") or 0)
        bos = dk if dk > 0 else mn - len(oda)
        if bos <= 0:
            for t in deneme:
                K.durum(t["id"], "aday", "deneme koltuğu kapalı (oda yalnız kanıtlanmış trader'larla)" if mn <= 0
                        else f"oda {len(oda)} kişi, deneme koltuğu gerekmiyor", pencere_koru=koru)
            return
        if len(deneme) > bos:
            for t in sorted(deneme, key=lambda x: self.deneme_test(x)["sinirli"])[:len(deneme) - bos]:
                K.durum(t["id"], "aday", "deneme koltuğu gerçek üyeye verildi" if dk <= 0
                        else f"deneme koltuğu {dk}'e indi: en zayıf gölgeler", pencere_koru=koru)
            return
        # testsiz aday / izlenen ile dolgu YOK: şartı geçen yetmezse koltuk boş kalır
        # 22 Eki (kullanıcı kararı): cüzdanı bulunamayan spot aday TAM oda testini geçtiyse FOMO akışıyla (≈18 sn gecikme,
        # satış oranı bilinmez: ilk satış yarım) deneme koltuğuna girebilir; lab gölgeleri zaten akış gecikmesiyle ölçüldü.
        # Cüzdan doğrulanınca oda turunda normal üyeliğe geçer (adaylar listesi deneme'yi de kapsar).
        cuzdansiz_ok = self.taraf == "spot" and bool(self.ayar("cuzdansiz_deneme"))
        uygun = []
        # deneme_izlenen (22 Eki, sim): aday eşiğinin altındaki izlenenler de lab gölgeleriyle deneme alabilir
        # (puan geleceği tahmin etmiyordu; adayların yarısının hiç gölgesi yoktu, izlenenlerde 2+ kârlı gölgeli 17 kişi)
        havuz = ("aday", "izleniyor") if self.ayar("deneme_izlenen") else ("aday",)
        for t in K.liste(self.taraf, havuz):
            if json.loads(t.get("param") or "{}").get("bayrak"):
                continue
            dt = self.deneme_test(t)                   # 24 Eki: sıra puana göre değil, gölge sonucuna (sınırlı toplam) göre
            if not dt["gecti"]:
                continue
            cuzdansiz = self.taraf == "spot" and not self._cuzdan_hazir(t)
            if cuzdansiz and (not cuzdansiz_ok or not self.test(t)["gecti"]):
                continue
            if not bos_mu(t):
                uygun.append((t, dt, cuzdansiz))
        uygun.sort(key=lambda x: (x[1]["sinirli"], x[1]["n"]), reverse=True)
        for t, dt, cuzdansiz in uygun[:max(0, bos - len(deneme))]:
            K.durum(t["id"], "deneme", (f"boş deneme koltuğu ({len(deneme)}/{dk} dolu)" if dk > 0 else
                                        f"oda {len(oda)} kişi (< {mn}): deneme koltuğu") + ", yarım tutar · puan "
                                       f"{puanlar.get(t['id'], 0):.0f} · son {dt['n']} gölge {dt['kar']} kârlı, toplam "
                                       f"{dt['toplam']*100:+.1f}% (sınırlı {dt['sinirli']*100:+.1f}%)"
                                       + (" · cüzdansız: oda testi geçti, FOMO akışıyla kopyalanır" if cuzdansiz else ""))

    def _cuzdansiz_dustu(self, t: dict) -> bool:
        """Cüzdansız (akışla kopyalanan) deneme üyesi koltukta kalmak için tam oda testini geçmeye devam etmeli;
        ayar kapatıldıysa koltuğu bırakır."""
        if self.taraf != "spot" or self._cuzdan_hazir(t):
            return False
        return not self.ayar("cuzdansiz_deneme") or not self.test(t)["gecti"]

    def _cuzdan_hazir(self, t: dict) -> bool:
        """Spot: cüzdan bilinmeli VE zincirde doğrulanmış olmalı (kaynağı ne olursa olsun: FOMO, v1, Kolscan, eşleşme):
        akışın bildirdiği bir işlem o cüzdanda görüldü ya da cüzdandan zincir sinyali yakalandı. Yanlış cüzdan para görmez
        (22 Eki: FOMO'nun verdiği cüzdanların bir kısmı işlem cüzdanı değil)."""
        if not t.get("cuzdan"):
            return False
        try:
            return self.m.eslesme.dogrulanmis(t)
        except AttributeError:                            # testlerde eşleştirici yoksa eski kural
            return True

    def koltuk_engeli(self, t: dict) -> str:
        """Aday neden oda/deneme koltuğunda değil — _oda ile aynı şartlar, aynı sırayla (panel; 24 Eki: 75 puanlı aday
        beklerken 35 puanlı deneme üyesi görünüyordu, kullanıcı nedenini göremiyordu). Puan yalnız sıralamadır."""
        K = self.m.kayit
        now = time.time()
        yon = "AND yon='buy'" if self.taraf == "spot" else ""
        bosta = float(self.ayar("oda_bosta_saat") or 0)
        son = self.m.db.val(f"SELECT MAX(ts) FROM sinyal WHERE trader_id=? {yon}", (t["id"],), 0) or 0
        if json.loads(t.get("param") or "{}").get("bayrak"):
            return "elenme bayrağı: " + json.loads(t["param"])["bayrak"]
        if bosta > 0 and now - son >= bosta * 3600:
            return ("hiç alımı görülmedi" if not son else f"{(now - son) / 3600:.0f} sa'tir alım yok") + f" (koltuk için son {bosta:.0f} sa'te alım)"
        ts = self.test(t)
        cuzdansiz = self.taraf == "spot" and not self._cuzdan_hazir(t)
        if cuzdansiz and not (self.ayar("cuzdansiz_deneme") and ts["gecti"]):
            return "cüzdan zincirde doğrulanmadı" + (" (cüzdansız deneme için tam oda testi gerekir)" if self.ayar("cuzdansiz_deneme") else "")
        if ts["gecti"] and not cuzdansiz:
            return (f"oda testini geçti (kırpık toplam {ts['kirpik']*100:+.0f}%): bir sonraki turda odaya girer (oda doluysa "
                    f"en zayıf üyeden en az {ODA_DEGIS_FARK*100:.0f} puan iyiyse yer değişir)")
        dt = self.deneme_test(t)
        if dt["n"] < dt["gerek"]:
            return f"lab'a girişten beri {dt['n']} gölge (deneme için en az {dt['gerek']}, oda için {ts['gerek']})"
        if not dt["gecti"]:
            return f"son {dt['n']} gölge sınırlı toplam {dt['sinirli']*100:+.0f}% (deneme için artı olmalı)"
        oda, deneme = K.liste(self.taraf, ("oda",)), K.liste(self.taraf, ("deneme",))
        dk = int(self.ayar("deneme_koltuk") or 0)
        if (len(deneme) >= dk) if dk > 0 else (len(oda) + len(deneme) >= int(self.ayar("oda_min"))):
            return (f"deneme şartını geçiyor ama boş koltuk yok ({len(oda)} oda + {len(deneme)} deneme); deneme üyesi"
                    " şartı bozulunca ya da boşta kalınca yer açılır")
        return "deneme şartını geçiyor: bir sonraki turda boş deneme koltuğuna girer"

    @staticmethod
    def _liderde(t: dict, now: float, gun: float = 3) -> bool:
        """Son `gun` günde FOMO 7g/30g liderliğinde ya da HL liderlik sırasında ilk 150'de görüldü mü (tahliyeden korunur;
        24 Eki: liderlik trader'ları gölgesi birikmeden 'zayıf' sayılıp atılıyordu)."""
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        if any(now - float((v or {}).get("ts") or 0) < gun * 86400 for v in (prm.get("lider") or {}).values()):
            return True
        return int(prm.get("lider_sira") or 10 ** 9) <= 150 and now - float(prm.get("lider_ts") or 0) < gun * 86400

    def _buyuk_alicilar(self, now: float, doldur: bool = True) -> set:
        """30 Eki: spot havuz kopyada son 7 günde ≥spot.kopya_min_usd alım yapmış trader'lar (A kuralının kaynağı).
        Havuz kapalıysa ya da kaldıraçta boş küme. 7 günlük tarama ~7 sn sürüyor -> önbellek {trader: son büyük alım ts}
        ilk seferde doldurulur (doldur=True: kadro iş parçacığı), sonra yalnız yeni sinyal satırları (id) okunur.
        doldur=False (ana döngü, izleme_esitle): önbellek henüz yoksa beklemeden boş küme."""
        A = self.m.ayar
        if self.taraf != "spot" or A.get("spot.kopya_kaynak") != "havuz":
            return set()
        # 5 Kas: en küçük kural tutarı (ek bantlar dahil), 1000$ alan da kopya kaynağı
        esik = min([float(A.get("spot.kopya_min_usd"))] + [float(b[0]) for b in A.get("spot.ek_bantlar") or []])
        if not self._buyuk_kilit.acquire(blocking=doldur):      # ana döngü kadro dolumunu beklemez: son bilinen küme
            return set(getattr(self, "_buyuk", None) or {})
        try:
            if self._buyuk_son_id is None:
                if not doldur:
                    return set()
                bas = self.m.db.val("SELECT id FROM sinyal WHERE ts>=? ORDER BY ts LIMIT 1", (now - 7 * 86400,))
                self._buyuk_son_id = (bas or 1) - 1
                self._buyuk: dict[int, float] = {}
            for r in self.m.db.q("SELECT id, trader_id, ts FROM sinyal WHERE id>? AND taraf='spot' AND yon='buy'"
                                 " AND usd>=? ORDER BY id", (self._buyuk_son_id, esik)):
                self._buyuk[r["trader_id"]] = max(self._buyuk.get(r["trader_id"], 0.0), r["ts"])
            self._buyuk_son_id = self.m.db.val("SELECT MAX(id) FROM sinyal", (), self._buyuk_son_id)
            self._buyuk = {k: v for k, v in self._buyuk.items() if v >= now - 7 * 86400}
            return set(self._buyuk)
        finally:
            self._buyuk_kilit.release()

    def _buyuk_alici_geri_al(self, tur_max: int = 100):
        """30 Eki: kapasite yüzünden çıkarılmış büyük alıcılar izlemeye geri alınır (son 7 günde 518'i çıkarılmıştı,
        izlenen 308); yer, aşağıda _kapasite'nin küçük alıcıları çıkarmasıyla açılır."""
        K = self.m.kayit
        buyuk = self._buyuk_alicilar(time.time())
        if not buyuk:
            return
        n = 0
        for t in K.liste(self.taraf, ("cikarildi",)):
            if n >= tur_max:
                break
            if t["id"] in buyuk and str(t.get("durum_neden") or "").startswith("izleme kapasitesi"):
                K.durum(t["id"], "izleniyor", "büyük alıcı (son 7 günde ≥3000$ alım): izlemeye geri alındı", olay=False)
                n += 1

    def _kapasite(self, puanlar: dict, ham: dict):
        K = self.m.kayit
        izl = K.liste(self.taraf, ("izleniyor", "aday", "oda", "deneme", "elendi"))
        fazla = len(izl) - int(self.ayar("izle_max"))
        if fazla <= 0:
            return
        now = time.time()
        buyuk = self._buyuk_alicilar(now)              # 30 Eki: büyük alıcı kapasiteden çıkarılmaz
        # açık (ana/lab) pozisyonu olan çıkarılmaz: çıkış sinyali izlenmeli, pozisyon yetim kalmasın
        acik = {r["trader_id"] for r in self.m.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf=? AND"
                                                     " durum IN ('acik','aciliyor','belirsiz')", (self.taraf,))}
        # uzun dönem keşif kohortu/kontrolü ölçüm süresince (14 gün) çıkarılmaz: önceden kayıtlı deney bozulmasın
        koru_k = set(self.ayar("koru_kaynak") or ())
        koru_sn = float(self.ayar("koru_gun") or 0) * 86400
        elle = self._elle_kimlik()                      # 3 Ara: elle izleme listesindeki cüzdan kapasiteden çıkarılmaz

        def korunur(t):
            # 27 Kas: Kolscan / uzun keşif trader'ı izlemeye alındıktan (ya da geri alındıktan) sonra koru_gun gün çıkarılmaz
            return (t.get("kaynak") in koru_k and t["durum"] == "izleniyor"
                    and now - max(float(t.get("eklenme_ts") or 0), float(t.get("durum_ts") or 0)) < koru_sn)
        aday_olmayan = [t for t in izl if t["durum"] in ("izleniyor", "elendi") and t["id"] not in acik
                        and not korunur(t)
                        and str(t.get("kimlik") or "").lower() not in elle
                        and t["id"] not in buyuk
                        # 27 Kas (denetim): koruma yalnız İLK eklenmeye bakıyordu -> geri alınan (cikarildi -> izleniyor) trader ilk turda
                        # yine atılıp 3 günlük beklemeye giriyordu (21 g: Kolscan geri almalarının 328/411'i < 1 sa'te; FOMO akışı 265/790'ı
                        # 24 sa içinde). Yalnız GERİ ALMA sayılır (durum_neden "yeniden …"); eleme / kadrodan düşme korumayı yenilemez.
                        and now - max(float(t.get("eklenme_ts") or now),
                                      float(t.get("durum_ts") or 0) if (t["durum"] == "izleniyor" and "yeniden" in
                                                                        str(t.get("durum_neden") or "")) else 0.0) > 2 * 86400
                        and not self._liderde(t, now)
                        and not ('"kohort": "uzun' in (t.get("param") or "") and
                                 now - float(json.loads(t.get("param") or "{}").get("kohort_ts") or 0) < 14 * 86400)]
        aday_olmayan.sort(key=lambda t: (t["durum"] != "elendi", (t.get("son_islem_ts") or 0) > now - 3 * 86400,
                                         puanlar.get(t["id"], 0)))
        for t in aday_olmayan[:fazla]:
            K.durum(t["id"], "cikarildi", "izleme kapasitesi doldu: en zayıf/hareketsiz", olay=False)

    # ------------------------------------------------------------------ ana defter sonucu
    def ana_sonuc(self, tid: int, sonuc: float):
        """Ana defterde kapanan işlem: art arda zarar kuralı."""
        t = self.m.kayit.get(tid)
        if not t or t["durum"] not in KOPYALANIR:
            return
        n = int(self.ayar("art_arda_zarar"))
        son = self.m.db.q("SELECT sonuc_pct FROM pozisyon WHERE taraf=? AND defter='ana' AND durum='kapali' AND"
                          " trader_id=? AND kapanis_ts>=? ORDER BY kapanis_ts DESC, id DESC LIMIT ?",
                          (self.taraf, tid, t.get("durum_ts") or 0, n))
        esik = -float(self.ayar("art_arda_zarar_pct") or 0) / 100      # 22 Eki: −%0 (ücret) zarar sayılıyordu, 0x8d7d 2 günde 10 kez oda↔aday
        if len(son) >= n and all((r["sonuc_pct"] or 0) < esik for r in son):
            self.m.kayit.durum(tid, "aday", f"üst üste {n} işlem %{-esik*100:.0f}'ten fazla zarar ({', '.join(f'{r['sonuc_pct']*100:+.0f}%' for r in son)})"
                                            " -> aday kadroya döndü, yeniden test edilecek")

    def hafif(self, tid: int):
        """Lab sonucu geldi: yalnız bu trader için oda testi (tam tur beklemeden)."""
        t = self.m.kayit.get(tid)
        if not t or t["durum"] not in ("aday", "deneme"):
            return
        if t["durum"] == "deneme" and not self.test(t)["gecti"]:
            dt = self.deneme_test(t)
            if self._cuzdansiz_dustu(t):
                self.m.kayit.durum(tid, "aday", "cüzdansız deneme: oda testi artık geçmiyor")
                return
            if not dt["gecti"]:
                self.m.kayit.durum(tid, "aday", f"deneme şartı bozuldu (son {dt['n']} gölge: {dt['kar']} kârlı, sınırlı "
                                                f"toplam {dt['sinirli']*100:+.1f}%)")
                return
        if self.test(t)["gecti"] and time.time() - self.son_tur > 60:
            self.son_tur = 0                       # bir sonraki döngüde tam tur
