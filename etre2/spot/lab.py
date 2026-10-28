"""SPOT LAB — gölge kopya: izlenen her trader'ın (≤500) her İLK alımı kâğıt üzerinde ana defterle AYNI kurallarla
açılır ve yönetilir. Sonuçlar (lab_sonuc, kol='ana') trader puanının ana bileşeni ve "lab'a girdikten sonraki ilk 5
işlem kârlı mı" testinin kaynağıdır. Aynı fiyat yolunda kural varyantları (kurallar.spot_kollar) paralel ölçülür.

Gerçekçilik: giriş = gördüğümüz andaki fiyat (akışta 15 sn gecikme dahil) · maliyet = likiditeye göre iki yön
(v1 teklif/orta ölçümü) + ücret payı · fiyat 30 sn'de bir (DexScreener) · bant testi (girebilir miydik) kaydedilir.
Fiyat boşluğu > 10 dk ise GeckoTerminal mumlarıyla yeniden oynatılır (v1 dersi: boşluğu silmek kazananları siler).
"""
from __future__ import annotations

import json
import logging
import time

from .. import kurallar as KR
from ..kurallar import Durum

log = logging.getLogger("spot.lab")
BOSLUK_SN = 600


class SpotLab:
    def __init__(self, m):
        self.m = m
        self.say = {"acilan": 0, "kapanan": 0, "bosluk": 0, "fiyatsiz": 0, "gec": 0}
        self._bosluk_kuyruk: list[int] = []
        self._gec_temizle()

    def _gec_temizle(self):
        """Bir kez (20 Ekim): sınırdan geç açılmış gölgeler (motor yeniden açılınca akışın biriken eski alımları) puan ve
        lab testinden çıkarılır; veri silinmez — sonuçların kolu ':gec' ekiyle işaretlenir, açık olanlar kapatılır."""
        if self.m.db.meta("lab_gec_temizlik_v1"):
            return
        lim = float(self.m.ayar.get("lab_spot.maks_gecikme_sn"))
        ids = [r["id"] for r in self.m.db.q("SELECT id FROM pozisyon WHERE taraf='spot' AND defter='lab' AND gecikme_sn>?", (lim,))]
        if ids:
            q = ",".join("?" * len(ids))
            self.m.db.x(f"UPDATE lab_sonuc SET kol=kol||':gec' WHERE pozisyon_id IN ({q}) AND kol NOT LIKE '%:gec'", ids)
            self.m.db.x(f"UPDATE pozisyon SET durum='iptal', cikis_neden='gec_sinyal' WHERE id IN ({q}) AND durum='acik'", ids)
        self.m.db.meta_yaz("lab_gec_temizlik_v1", len(ids))
        log.info("spot lab: %d geç gölge işaretlendi (puan ve lab testinden çıktı)", len(ids))

    def acik(self) -> list[dict]:
        return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='lab' AND durum='acik'")

    async def sinyal(self, s: dict, t: dict, ilk: bool):
        if s["yon"] == "buy":
            if ilk:
                await self._ac(s, t)
        else:
            self._ayna(s, t)

    async def _ac(self, s: dict, t: dict):
        mint = s["varlik"]
        if self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='spot' AND defter='lab' AND durum='acik'"
                         " AND trader_id=? AND varlik=?", (t["id"], mint), 0):
            return
        if (s.get("usd") or 0) < self.m.ayar.get("spot.min_trader_usd"):
            return
        # 25 Eki: akış kaynakları (pump akışı, FOMO akışı) için ayrı, kısa sınır: scalper medyan 31 sn tutuyor, 60 sn sonra
        # açılan gölge "kopyalanabilir" değil teorik sonuç ölçüyordu. Cüzdan başı zincir izleyicisi (zincir-ws) kesin ve hızlı.
        akis = s.get("kaynak") in ("zincir-pump", "akis")
        lim = float(self.m.ayar.get("lab_spot.akis_maks_gecikme_sn" if akis else "lab_spot.maks_gecikme_sn"))
        if time.time() - (s.get("ts") or time.time()) > lim:
            self.say["gec"] += 1                        # akışın eski alımı (ör. yeniden bağlanınca gelen birikim)
            return
        # 23 Eki: giriş fiyatı TAZE okunur (30 sn önbellek pump'ta eski/düşük fiyat veriyordu) ve trader'ın fiyatının altına
        # inmez: 3 günde gölgelerin %33'ü trader'dan medyan %15 (p10 %54) ucuza "girmişti" -> sahte kâr (+%20 medyan, %72
        # kazanma), oda testi ve gölge puanı bunlarla şişiyordu. Ana masa zaten taze Jupiter teklifiyle girer.
        b = self.m.fiyat.bilgi.get(mint)                # 24 Eki: 3 sn'den taze ise yeniden isteme (toplu alımlar)
        if not b or time.time() - b.get("ts", 0) > 3:
            b = (await self.m.fiyat.dex([mint])).get(mint)
        if not b:
            b = self.m.fiyat.bilgi.get(mint)
            if b and time.time() - b.get("ts", 0) > 30:
                b = None
        if not b:
            px = s.get("fiyat_usd")
            lik = None
        else:
            px, lik = b["fiyat"], b.get("likidite")
            self.m.fiyat.bilgi_kaydet(mint)
        if not px:
            self.say["fiyatsiz"] += 1
            return
        tf = s.get("fiyat_usd")
        sp = self.m.ayar["spot"]
        bant = None
        taban = False
        if tf:
            if px < tf:
                px, taban = tf, True
                self.say["taban"] = self.say.get("taban", 0) + 1
            fark = px / tf - 1
            bant = 1 if (-sp["bant_alt_pct"] / 100 <= fark <= sp["bant_ust_pct"] / 100) else 0
        kollar = {k: Durum().js() for k in KR.spot_kollar(KR.spot_kural(self.m.ayar))}
        now = time.time()
        self.m.db.ekle("pozisyon", dict(
            taraf="spot", defter="lab", trader_id=t["id"], varlik=mint, sembol=s.get("sembol") or (b or {}).get("sembol"),
            durum="acik", acilis_ts=now, sinyal_id=s["id"], giris_fiyat=px, trader_fiyat=tf, miktar=1.0, kalan=1.0,
            maliyet=1.0, son_fiyat=px, son_fiyat_ts=now, sol_usd_acilis=self.m.fiyat.sol_usd_hizli(),
            gecikme_sn=now - (s.get("ts") or now), kayma_pct=(px / tf - 1) if tf else None,
            durum_json={"kollar": kollar, "lik": lik, "bant": bant, "satis_n": 0, "taban": taban}, birim="ORAN"))
        self.say["acilan"] += 1

    def _ayna(self, s: dict, t: dict):
        K = KR.spot_kollar(KR.spot_kural(self.m.ayar))
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='lab' AND durum='acik'"
                             " AND trader_id=? AND varlik=?", (t["id"], s["varlik"])):
            dj = json.loads(p["durum_json"] or "{}")
            oran = s.get("oran")
            if oran is None:                          # akıştan gelen satışta oran yok: 1. satış yarım, sonrası tamamı
                oran = 1.0 if dj.get("satis_n", 0) >= 1 else 0.5
            dj["satis_n"] = dj.get("satis_n", 0) + 1
            if s.get("kayip"):                        # 25 Eki: bakiye mutabakatı (satış kaçtı) -> bu turda yazılan kollar hariç
                dj["kayip"] = 1
                self.say["kayip"] = self.say.get("kayip", 0) + 1
            x = self._x(p, s.get("fiyat_usd") or p["son_fiyat"])
            for k, kural in K.items():
                if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                    continue
                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_ayna(D, oran, x, kural)
                    dj["kollar"][k] = D.js()
            self._kaydet(p, dj, x, s.get("fiyat_usd"))

    def _x(self, p: dict, px: float) -> float:
        return (px or 0) / (p["giris_fiyat"] or 1)

    def _kaydet(self, p: dict, dj: dict, x: float, px: float | None, bosluk: bool = False):
        now = time.time()
        maliyet = self.m.dolum.lab_maliyet(dj.get("lik"))
        for k, d in dj["kollar"].items():
            if d.get("b") and not d.get("yazildi"):
                d["yazildi"] = 1
                # 23 Eki öncesi eski fiyatla (trader'dan >%5 ucuz) açılmış gölge: sonuç hariç tutulur (':gec' her yerde dışarıda)
                # 24 Eki: yanlış GeckoTerminal mumuyla (başka tokenın fiyatı) oynatılmış gölge: aynı şekilde hariç
                # 25 Eki: satışı kaçmış, bakiye mutabakatıyla kapanan gölge: sonuç o anki fiyatla tahmin -> ':kayip:gec'
                kol = (k + ":bayat:gec" if dj.get("bayat") else k + ":gtbozuk:gec" if dj.get("gt_bozuk")
                       else k + ":kayip:gec" if dj.get("kayip") else k)
                self.m.db.x("INSERT OR REPLACE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,"
                            "neden,bant,bosluk) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (p["id"], "spot", p["trader_id"], kol, (d.get("s") or 0) - maliyet, p["acilis_ts"], now,
                             d.get("n"), dj.get("bant"), 1 if bosluk else 0))
                if kol == "ana":
                    self.say["kapanan"] += 1
                    self.m.kadro_lab_sonuc("spot", p["trader_id"])
        hepsi = all(d.get("b") for d in dj["kollar"].values())
        ana = dj["kollar"].get("ana") or {}
        ek = {"durum_json": dj, "son_x": x}
        if px:
            ek.update(son_fiyat=px, son_fiyat_ts=now)
        if hepsi:
            ek.update(durum="kapali", kapanis_ts=now, sonuc_pct=(ana.get("s") or 0) - maliyet, cikis_neden=ana.get("n"))
        self.m.db.guncelle("pozisyon", p["id"], ek)

    async def izle(self):
        acik = self.acik()
        if not acik:
            return
        fy = await self.m.fiyat.fiyatlar([p["varlik"] for p in acik], oncelik="lab")
        K = KR.spot_kollar(KR.spot_kural(self.m.ayar))
        now = time.time()
        for p in acik:
            px = fy.get(p["varlik"])
            dj = json.loads(p["durum_json"] or "{}")
            if not px:
                # 3 sa fiyat yok: değersiz say. 24 Eki: bu turda HİÇBİR tokenın fiyatı gelmediyse (kaynak kesintisi) ölü
                # sayılmaz — yoksa uzun bir DexScreener/Jupiter kesintisi tüm açık gölgeleri −%100 kapatırdı
                if fy and now - (p["son_fiyat_ts"] or p["acilis_ts"]) > 3 * 3600:
                    for k, kural in K.items():
                        if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                            continue
                        D = Durum.yukle(dj["kollar"].get(k) or {})
                        if not D.bitti:
                            D.gelen += D.kalan * 0.0
                            D.kalan, D.bitti, D.neden, D.sonuc = 0.0, True, "fiyat_yok", D.gelen - 1.0
                            dj["kollar"][k] = D.js()
                    self._kaydet(p, dj, 0.0, None)
                continue
            bosluk = now - (p["son_fiyat_ts"] or now) > BOSLUK_SN
            if bosluk:
                self.say["bosluk"] += 1
                await self._bosluk_oynat(p, dj, K, p["son_fiyat_ts"], now)
            x = self._x(p, px)
            yas = (now - p["acilis_ts"]) / 3600
            for k, kural in K.items():
                if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                    continue
                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_adim(D, x, yas, kural)
                    dj["kollar"][k] = D.js()
            self._kaydet(p, dj, x, px, bosluk)

    async def _bosluk_oynat(self, p, dj, K, bas, son):
        """Boşluk dakikalarını mumlarla oynat: her dakika önce dip (stop önce), sonra tepe."""
        mumlar = self.m.fiyat.mumlar(p["varlik"], bas, son)
        if len(mumlar) < max(2, (son - bas) / 60 * 0.3):
            try:
                await self.m.fiyat.gt_doldur(p["varlik"], None, bas, son)
            except Exception:  # noqa: BLE001
                pass
            mumlar = self.m.fiyat.mumlar(p["varlik"], bas, son)
        for c in mumlar:
            yas = (c["ts"] + 60 - p["acilis_ts"]) / 3600
            for fiyat in (c["l"], c["h"], c["c"]):
                x = self._x(p, fiyat)
                for k, kural in K.items():
                    if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                        continue
                    D = Durum.yukle(dj["kollar"].get(k) or {})
                    if not D.bitti:
                        KR.spot_adim(D, x, yas, kural)
                        dj["kollar"][k] = D.js()

    # ------------------------------------------------------------------ özetler
    def sonuclar(self, tid: int, gun: float = 14, kol: str = "ana", bas_ts: float | None = None,
                 canli: bool = False) -> list[dict]:
        """canli=True: geçmiş doldurma (kaynak='gecmis') hariç — oda testi yalnız canlı gölgeyle geçilir."""
        return self.m.db.q("SELECT sonuc, acilis_ts, cikis_ts, neden, bant FROM lab_sonuc WHERE taraf='spot' AND"
                           " trader_id=? AND kol=? AND cikis_ts>=?" + (" AND kaynak<>'gecmis'" if canli else "") +
                           " ORDER BY cikis_ts",
                           (tid, kol, bas_ts if bas_ts is not None else time.time() - gun * 86400))

    def kol_ozet(self, gun: float = 7) -> dict:
        r = self.m.db.q("SELECT kol, COUNT(*) n, AVG(MAX(-1.0, MIN(3.0, sonuc))) ort FROM lab_sonuc WHERE taraf='spot' AND kol NOT LIKE '%:gec' AND cikis_ts>=?"
                        " GROUP BY kol", (time.time() - gun * 86400,))
        return {x["kol"]: {"n": x["n"], "ort": x["ort"]} for x in r}
