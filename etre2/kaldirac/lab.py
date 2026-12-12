"""KALDIRAÇ LAB — gölge kopya: izlenen her Hyperliquid trader'ının (≤500) her yeni pozisyonu kâğıt üzerinde
ana defterle aynı kurallarla (kaldıraç tavanı dahil) yönetilir. Birim r = teminata göre getiri.

Maliyet: giriş+çıkış taker ücreti (× kaldıraç) + makas; funding saatlik gerçek oranla. Gecikme: tespit anı
(oda ~anında, aday ≤60 sn, lab ≤5 dk) — lab katmanındaki geç tespit kayıtta durur ve puanda düzeltilir.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import replace
import logging
import time

from .. import kurallar as KR
from ..kurallar import Durum

log = logging.getLogger("kaldirac.lab")


class KaldiracLab:
    def __init__(self, m):
        self.m = m
        self.say = {"acilan": 0, "kapanan": 0}
        # 8 Ara: izle() açık gölgeleri iş parçacığında okur; okuma sürerken olay()'ın dokunduğu satırlar o tur atlanır
        self._okuma = False
        self._kirli: set[int] = set()

    def _kollar(self) -> dict:
        return KR.kaldirac_kollar(KR.kaldirac_kural(self.m.ayar), float(self.m.ayar.get("kaldirac.secim_maks_saat") or 48))

    def _kural(self, k: str, kural, lev, maks_lev):
        """19 Kas: 'canli' kolu canlı masanın fiyat stopunu (secim_stop) kullanır; diğerleri teminat stopu + likidasyon kırpması."""
        if k.startswith("canli"):
            # 21 Kas (dış göz / Gemini): canlı masa 2x izole -> likidasyon fiyatta ~%45 uzakta, %10 fiyat stopu her zaman önce gelir.
            # Gölge trader kaldıracıyla (3–5x) tutulduğundan likidasyon kırpması (stop_kirp) 5x/maks 5 coinde stopu fiyatta ~%7'ye
            # çekiyordu -> canli kolunda kırpma yok (fiyat stopu = secim_stop_fiyat_pct, r cinsinden × gölge kaldıracı).
            pct = 15.0 if k == "canli15" else 10.0 if k == "canli10" else float(self.m.ayar.get("kaldirac.secim_stop_fiyat_pct") or 0)
            kural = KR.kaldirac_kilit(kural, k, lev)          # 28 Kas: kâr kilidi ölçüm kolları (canli_sk / canli_ss / canli_zv)
            return replace(kural, stop=pct / 100.0 * max(1.0, float(lev or 1)), lik_pay=0.0) if pct > 0 else kural
        return KR.kaldirac_stop_kirp(kural, lev, maks_lev)

    def acik(self) -> list[dict]:
        return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='lab' AND durum='acik'")

    def _maliyet(self, lev: float, coin: str) -> float:
        kal = self.m.dolum.kal.d
        # 28 Kas: makas masa / sim ile AYNI kaynaktan (kendi ölçümü olmayan altcoinde 4 bps taban). Önceden 'varsayilan' (0,69 bps,
        # BTC/ETH ağırlıklı) altcoine de uygulanıyordu: gölge, gerçek ikizine göre 5–8 bps iyimserdi (işlem başı beklenti ≈ 0 iken
        # işaret değiştirebilecek kadar).
        if hasattr(self.m.dolum, "hl_makas_bps"):
            bps = self.m.dolum.hl_makas_bps(coin)
        else:
            bps = float((kal.get("hl_makas_bps") or {}).get(coin, (kal.get("hl_makas_bps") or {}).get("varsayilan", 2.0)))
        return lev * (2 * kal["hl_taker_pct"] / 100 + bps / 1e4)

    async def olay(self, e: dict, t: dict, sid: int):
        K = self._kollar()
        if e["eylem"] in ("close", "flip", "reduce"):
            o = 1.0 if e["eylem"] != "reduce" else (1 - abs(e["sonra"]) / abs(e["once"]) if e["once"] else 1.0)
            # 28 Kas: fiyat ÖNCE beklenir, satırlar SONRA okunur ve döngüde bekleme yok. Önceden satırlar okunup her biri için
            # fiyat bekleniyordu: bekleme sürerken izle() aynı satırı yazarsa bu taraf bayat durum_json ile eziyor, kol ikinci kez
            # kapanıp INSERT OR REPLACE ile sonucu değiştirebiliyordu (spot lab'da 10 Kas'ta düzeltilen yarışın aynısı).
            mid_c = await self.m.hl.mid(e["coin"])
            # 3 Kas: tüm açık lab (~1000 satır) her HL olayında çekiliyordu (döngü 1+ sn takılıyordu) -> SQL'de süz
            acik = self.m.db.q("SELECT * FROM pozisyon WHERE trader_id=? AND taraf='kaldirac' AND defter='lab' AND durum='acik'"
                               " AND varlik=?", (t["id"], e["coin"]))
            if self._okuma:
                self._kirli.update(p["id"] for p in acik)
            for p in acik:
                mid = mid_c or p["son_fiyat"]
                dj = json.loads(p["durum_json"] or "{}")
                r_acik = self._r_acik(p, mid)
                for k in K:
                    if k not in dj["kollar"]:          # 26 Eki: gölge açıldıktan sonra eklenen kol bu gölgede yok
                        continue
                    D = Durum.yukle(dj["kollar"][k])
                    if D.bitti or not K[k].ayna:
                        continue
                    D.gelen += r_acik * o * D.kalan
                    D.kalan *= (1 - o)
                    if D.kalan <= 1e-6 or o >= 0.999:
                        D.kalan, D.bitti = 0.0, True
                        D.neden = "trader_kapatti" if e["eylem"] != "reduce" else "trader_azaltti"
                        D.sonuc = D.gelen
                    dj["kollar"][k] = D.js()
                self._kaydet(p, dj, mid)
        if e["eylem"] in ("open", "flip"):
            await self._ac(e, t, sid)

    async def _ac(self, e: dict, t: dict, sid: int):
        mid = await self.m.hl.mid(e["coin"])
        if not mid:
            return
        meta = self.m.hl_meta.get(e["coin"]) or {}
        lev = max(1.0, min(float(e.get("kaldirac") or 1), float(self.m.ayar.get("kaldirac.maks_kaldirac")),
                           float(meta.get("maks_kaldirac") or 20)))
        ref = e.get("giris") or e.get("px")
        fark = ((mid / ref - 1) * (1 if e["yon"] == "long" else -1)) if ref else None
        k = self.m.ayar["kaldirac"]
        bant = None if fark is None else int(-k["bant_alt_pct"] / 100 <= fark <= k["bant_ust_pct"] / 100)
        now = time.time()
        kollar = {kk: Durum(zirve=0.0).js() for kk in self._kollar() if kk in KR.KAL_AKTIF_KOLLAR}
        self.m.db.ekle("pozisyon", dict(
            taraf="kaldirac", defter="lab", trader_id=t["id"], varlik=e["coin"], sembol=e["coin"], yon=e["yon"],
            durum="acik", acilis_ts=now, sinyal_id=sid, giris_fiyat=mid, trader_fiyat=ref, miktar=1.0, kalan=1.0,
            maliyet=1.0, kaldirac=lev, son_fiyat=mid, son_fiyat_ts=now,
            gecikme_sn=(now - e["ts"]) + float(e.get("gec_ust") or 0),   # 21 Kas: masa gibi görme gecikmesi dahil (önceden hep ~0)
            kayma_pct=fark,
            durum_json={"kollar": kollar, "bant": bant, "fnd": 0.0, "f_h": int(now // 3600), "katman": e.get("katman"),
                        # 23 Kas (Neon S20): açılış ANINDA seçili mi (canli10 ↔ canli15 yalnız kopyalanan evrende kıyaslansın)
                        "secili": int(bool(getattr(self.m, "kal_secim", None) and self.m.kal_secim.uygun(t, e["coin"]))),
                        # 28 Kas: açılış ANINDA bant cebinde mi (eşiğin hemen altındaki trader; kaldirac/cep.py göstergesi)
                        "sb": int(bool(getattr(self.m, "kal_secim", None) and hasattr(self.m.kal_secim, "uygun_bant")
                                       and self.m.kal_secim.uygun_bant(t, e["coin"]))),
                        # 3 Ara: elle izleme listesindeki cüzdan mı (liste cebi ölçümü; cep kapalıyken de etiketlenir)
                        "liste": int(bool(getattr(self.m, "kal_cep", None) and hasattr(self.m.kal_cep, "liste_kimlik")
                                          and str(t.get("kimlik") or "").lower() in self.m.kal_cep.liste_kimlik())),
                        # 24 Eki: yalnız ETİKET (fikir 5 ileri ölçümü: giriş funding/OI, BTC) — kararı/sonucu etkilemez
                        "rejim": {"fnd": meta.get("funding"), "oi": meta.get("oi"),
                                  "btc": (self.m.hl_meta.get("BTC") or {}).get("mark"),
                                  "btc4": self.m.btc_degisim(now) if hasattr(self.m, "btc_degisim") else None}},
            birim="R"))
        self.say["acilan"] += 1

    def _r_acik(self, p: dict, mid: float) -> float:
        yon = 1 if p["yon"] == "long" else -1
        return (mid / (p["giris_fiyat"] or mid) - 1) * yon * (p["kaldirac"] or 1)

    def _kaydet(self, p: dict, dj: dict, mid: float | None):
        now = time.time()
        maliyet = self._maliyet(p["kaldirac"] or 1, p["varlik"]) + dj.get("fnd", 0.0)
        for k, d in dj["kollar"].items():
            if d.get("b") and not d.get("yazildi"):
                d["yazildi"] = 1
                self.m.db.x("INSERT OR REPLACE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,"
                            "neden,bant) VALUES (?,?,?,?,?,?,?,?,?)",
                            (p["id"], "kaldirac", p["trader_id"], k, (d.get("s") or 0) - maliyet, p["acilis_ts"], now,
                             d.get("n"), dj.get("bant")))
                if k == "ana":
                    self.say["kapanan"] += 1
                    self.m.kadro_lab_sonuc("kaldirac", p["trader_id"])
        ek = {"durum_json": dj}
        if mid:
            ek.update(son_fiyat=mid, son_fiyat_ts=now)
        if all(d.get("b") for d in dj["kollar"].values()):
            ana = dj["kollar"].get("ana") or {}
            ek.update(durum="kapali", kapanis_ts=now, sonuc_pct=(ana.get("s") or 0) - maliyet, cikis_neden=ana.get("n"))
        self.m.db.guncelle("pozisyon", p["id"], ek)

    async def izle(self):
        if not self.m.hl.mids or time.time() - self.m.hl.mids_ts > 30:
            try:
                await self.m.hl.tum_mid()
            except Exception:  # noqa: BLE001
                return
        # 28 Kas: satırlar fiyat beklemesinden SONRA okunur (bekleme sürerken gelen trader kapanışı bayat satırla ezilmesin)
        # 8 Ara: ~1.650 açık gölge (2 MB durum_json) olay döngüsünde okunurken döngü her 30 sn'de 0,9–2,6 sn kilitleniyordu
        # (günde onlarca 'olay döngüsü kilitli' uyarısının çoğu). Okuma iş parçacığında (kendi bağlantısı); okuma sürerken
        # olay() trader kapanışıyla bir satıra dokunursa o satır bu tur atlanır (bayat kopyayla ezilmesin; 30 sn sonra işlenir).
        self._kirli.clear()
        self._okuma = True
        try:
            acik = await asyncio.to_thread(self.acik)
        finally:
            self._okuma = False
        if self._kirli:
            acik = [p for p in acik if p["id"] not in self._kirli]
            self._kirli.clear()
        if not acik:
            return
        K = self._kollar()
        now = time.time()
        simdi_h = int(now // 3600)
        # 27 Kas (Neon S13): tur tek veritabanı işleminde (yüzlerce tekil commit olay döngüsünü kilitliyordu); döngüde await yok
        with self.m.db.tx():
            for p in acik:
                # 28 Kas: satır başı hata yalıtımı — tek bozuk gölge (ör. durum_json'da 'kollar' yok) bütün turu geri alıp her 30
                # sn'de yineleyerek lab'ın TAMAMINI donduruyordu; artık o satır atlanır, uyarı yazılır, diğerleri işlenir.
                try:
                    self._satir(p, K, now, simdi_h)
                except Exception:  # noqa: BLE001
                    self._satir_hata(p)

    def _satir_hata(self, p: dict):
        self.say["satir_hata"] = self.say.get("satir_hata", 0) + 1
        gor = self.__dict__.setdefault("_hata_gor", {})
        if time.time() - gor.get(p["id"], 0) > 3600:
            if len(gor) > 500:
                gor.clear()
            gor[p["id"]] = time.time()
            log.warning("kaldıraç lab: gölge #%s (%s) işlenemedi, atlandı", p["id"], p.get("varlik"), exc_info=True)

    def _satir(self, p: dict, K: dict, now: float, simdi_h: int):
        mid = self.m.hl.mids.get(p["varlik"])
        if not mid:
            if now - (p["son_fiyat_ts"] or now) > 6 * 3600:
                dj = json.loads(p["durum_json"] or "{}")
                for k in K:
                    if k not in dj["kollar"]:
                        continue
                    D = Durum.yukle(dj["kollar"][k])
                    if not D.bitti:
                        D.kalan, D.bitti, D.neden, D.sonuc = 0.0, True, "fiyat_yok", D.gelen
                        dj["kollar"][k] = D.js()
                self._kaydet(p, dj, None)
            return
        dj = json.loads(p["durum_json"] or "{}")
        onceki = json.dumps(dj, sort_keys=True)
        # 24 Eki: funding saat başlarında, pozisyon başı son işlenen saat (f_h) — önceden 'son funding' bellekteydi,
        # her motor yeniden başlatmada bir saatlik funding fazladan yazılıyordu (ana masadaki hatanın aynısı)
        if "f_h" not in dj:
            dj["f_h"] = simdi_h                       # eski gölge: bu saate kadar eski yöntemle işlendi
        elif simdi_h > int(dj["f_h"]):
            oran = float((self.m.hl_meta.get(p["varlik"]) or {}).get("funding") or 0)
            dj["fnd"] = dj.get("fnd", 0.0) + oran * (simdi_h - int(dj["f_h"])) * (p["kaldirac"] or 1) * (1 if p["yon"] == "long" else -1)
            dj["f_h"] = simdi_h
        r_acik = self._r_acik(p, mid)
        maks_lev = float((self.m.hl_meta.get(p["varlik"]) or {}).get("maks_kaldirac") or 20)
        mm = 1.0 / (2.0 * maks_lev)
        likide = r_acik <= -(1 - mm * (p["kaldirac"] or 1))
        yas = (now - p["acilis_ts"]) / 3600
        for k, kural in K.items():
            if k not in dj["kollar"]:              # 26 Eki: sonradan eklenen kol eski gölgede varsayılan durumla
                continue                           # (zirve 1,0) başlayıp hemen 'zirve' ile kapanıyordu
            D = Durum.yukle(dj["kollar"][k])
            if not D.bitti:
                KR.kaldirac_adim(D, r_acik * D.kalan, yas, self._kural(k, kural, p["kaldirac"], maks_lev),
                                 likide=likide and not k.startswith("canli"))       # 21 Kas: 2x masa gölgenin likidasyonunu yaşamaz
                dj["kollar"][k] = D.js()
        # 23 Kas (dış göz / Gemini): hiçbir kol değişmediyse satır her 30 sn'de yeniden yazılmaz (yalnız son_fiyat tazelemesi
        # 5 dk'da bir) — ~1000 açık gölge × tek tek UPDATE olay döngüsünü kilitliyordu (32× kilit, yavaş DB uyarıları).
        if json.dumps(dj, sort_keys=True) != onceki or now - (p["son_fiyat_ts"] or 0) > 300:
            self._kaydet(p, dj, mid)

    def sonuclar(self, tid: int, gun: float = 14, kol: str = "ana", bas_ts: float | None = None,
                 canli: bool = False) -> list[dict]:
        """canli=True: geçmiş doldurma (kaynak='gecmis') hariç — oda testi yalnız canlı gölgeyle geçilir."""
        return self.m.db.q("SELECT sonuc, acilis_ts, cikis_ts, neden, bant FROM lab_sonuc WHERE taraf='kaldirac' AND"
                           " trader_id=? AND kol=? AND cikis_ts>=?" + (" AND kaynak<>'gecmis'" if canli else "") +
                           " ORDER BY cikis_ts",
                           (tid, kol, bas_ts if bas_ts is not None else time.time() - gun * 86400))
