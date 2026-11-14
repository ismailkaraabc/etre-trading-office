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
from ..zincir import WSOL

log = logging.getLogger("spot.lab")
BOSLUK_SN = 600
SONRADAN = ("kopya", "dip3")   # 29 Eki: teklif gelince eklenen kollar · 9 Kas: dip3 geri çekilmede eklenir
DIP_X, DIP_SN = 0.97, 300     # 9 Kas: dip girişi — gölge açıldıktan sonra 5 dk içinde giriş fiyatının %3 altı görülürse
TEK_OKUMA_ALT, TEK_OKUMA_UST = 0.75, 2.0   # 10 Kas: tek okumada bu oranların dışına çıkan fiyat bir sonraki turda teyit ister
FIYAT_BOZUK_S = 10.0          # 10 Kas: kol sonucu bunun üstündeyse (x11+) bozuk fiyat okumasıdır (ana merdiven en çok +2, ana2x +4 verir)


def _kx(dj: dict, k: str, x: float) -> float:
    """Kolun x'i: 'kopya' kendi giriş fiyatına göre (jx = lab giriş / teklif giriş); 'dip3' geri çekilmedeki girişine göre (dx)."""
    if k == "kopya":
        return x * float(dj.get("jx") or 1.0)
    if k == "dip3":
        return x / float(dj.get("dx") or 1.0)
    return x


def dip_karar(dj: dict, x: float, yas_sn: float) -> None:
    """9 Kas: 'dip3' kolu — gölge açıldıktan sonra DIP_SN içinde x <= DIP_X görülürse o fiyattan girer (dx); trader önce
    satarsa ya da süre dolarsa girmez (dipn). Soru: acele etmeyip geri çekilmeyi beklemek daha iyi mi?"""
    if "dip3" in dj["kollar"] or "dipn" in dj:
        return
    if dj.get("satis_n"):
        dj["dipn"] = "satis_once"
    elif x <= DIP_X and yas_sn <= DIP_SN:
        dj["dx"] = round(x, 6)
        dj["kollar"]["dip3"] = Durum().js()
    elif yas_sn > DIP_SN:
        dj["dipn"] = "girmedi"


def _fiyatsiz(dj: dict) -> bool:
    """Gölge trader'ın fiyatından (gerçek fiyat görmeden) açıldı mı. 29 Eki öncesi gölgelerde 'fk' yok: lik NULL = fiyatsız."""
    fk = dj.get("fk")
    return fk == "yok" if fk else ("lik" in dj and dj["lik"] is None)


class SpotLab:
    def __init__(self, m):
        self.m = m
        self.say = {"acilan": 0, "kapanan": 0, "bosluk": 0, "fiyatsiz": 0, "gec": 0}
        self._bosluk_kuyruk: list[int] = []
        self._kopya_bekleyen: dict[int, dict] = {}   # 29 Eki: pozisyon_id -> Jupiter teklifi sonucu (_kaydet'te birleşir)
        self._teklif_bekleyen: dict[tuple, bool] = {}  # 29 Eki: (trader, mint) fiyatsız açılış teklif bekliyor -> arada sattı mı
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
            elif self._ek_aday(s, t):
                s["_ek"] = True
                await self._ac(s, t)
        else:
            self._ayna(s, t)

    def _ek_aday(self, s: dict, t: dict) -> bool:
        """10 Kas ÖLÇÜM: kural "trader'ın 24 sa içindeki İLK alımı ≥ eşik" diye uygulanıyor; önce küçük alıp sonra büyüyen
        trader'ın ilk BÜYÜK alımı ne masaya ne lab'a giriyordu (7 günde 59 alım; masa aynı hafta 52 işlem açtı). Bu alımlar
        ayrı gölgeyle ölçülür, kolları ':ek:gec' (puan, oda testi, karne dışı). Kârlı çıkarsa kural anlamı genişletilebilir."""
        esik = float(self.m.ayar.get("spot.kopya_min_usd") or 3000)
        if round(s.get("usd") or 0, 2) < esik or not s.get("id"):
            return False
        ts = s.get("ts") or time.time()
        return not self.m.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND varlik=? AND yon='buy' AND id<>?"
                                 " AND ts>=? AND ts<=? AND usd>=?", (t["id"], s["varlik"], s["id"], ts - 86400, ts + 1, esik), 0)

    async def _ac(self, s: dict, t: dict):
        mint = s["varlik"]
        acik = self.m.db.q("SELECT durum_json FROM pozisyon WHERE taraf='spot' AND defter='lab' AND durum='acik'"
                           " AND trader_id=? AND varlik=?", (t["id"], mint))
        if s.get("_ek"):
            if any(json.loads(r["durum_json"] or "{}").get("ek") for r in acik):
                return
        elif acik:
            return
        if (s.get("usd") or 0) < self.m.ayar.get("spot.min_trader_usd"):
            return
        # 25 Eki: akış kaynakları (pump akışı, FOMO akışı) için ayrı, kısa sınır: scalper medyan 31 sn tutuyor, 60 sn sonra
        # açılan gölge "kopyalanabilir" değil teorik sonuç ölçüyordu. Cüzdan başı zincir izleyicisi (zincir-ws) kesin ve hızlı.
        akis = s.get("kaynak") in ("zincir-pump", "akis")
        lim = float(self.m.ayar.get("lab_spot.akis_maks_gecikme_sn" if akis else "lab_spot.maks_gecikme_sn"))
        gec = time.time() - (s.get("ts") or time.time())
        if gec > lim:
            # 4 Kas: ÖLÇÜM — FOMO akışı ~40 sn geride; kural adayı (≥ lab_spot.gec_olcum_usd) geç alım yine gölgeye alınır
            # ama bütün kolları ':akisgec:gec' ile işaretlenir (puan, oda testi, kural sınavı, öğrenme, yetim ölçümü dışı).
            # Soru: 20–90 sn geç giriş kârlı mı? 3 Kas: lab'da bu gecikmede hiç veri yoktu, ana masa eşiği kanıtsız kalıyordu.
            if (s.get("kaynak") == "akis" and gec <= float(self.m.ayar.get("lab_spot.gec_olcum_sn") or 90)
                    and (s.get("usd") or 0) >= float(self.m.ayar.get("lab_spot.gec_olcum_usd") or 1000)):
                s["_gec_akis"] = True
                self.say["gec_olcum"] = self.say.get("gec_olcum", 0) + 1
            else:
                self.say["gec"] += 1                    # akışın eski alımı (ör. yeniden bağlanınca gelen birikim)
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
        # 29 Eki: DEX fiyatı yoksa (çok yeni pump tokenları, gölgelerin ~%41'i) eskiden trader'ın fiyatından ~5 sn gecikmeye
        # rağmen sıfır kaymayla açılıyordu -> snipe kârı kopyalanmış sayılıyordu (fiyatsız ort −%2,4 vs taze −%11,7).
        # Artık ana masa gibi Jupiter teklifiyle fiyatlanır (aynı teklif 'kopya' koluna da yazılır, ikinci istek yok);
        # teklif de yoksa gölge açılır ama sonuçları ':fiyatsiz:gec' (puan, oda testi, ileri test dışı).
        # Teklif ayrı görevde beklenir: motor lab'ı ana masadan önce bekliyor, sıra beklemesi (≤8 sn) gerçek alımı geciktirmesin.
        if not b and getattr(self.m, "gorev", None):
            k = (t["id"], mint)
            if k not in self._teklif_bekleyen:
                self._teklif_bekleyen[k] = False
                self.m.gorev.baslat(self._ac_teklifle(s, t, k), "lab_teklif")
            return
        await self._ac_yaz(s, t, b, await self._teklif(mint) if not b else None)

    async def _ac_teklifle(self, s: dict, t: dict, k: tuple):
        try:
            teklif = await self._teklif(s["varlik"])
        finally:
            satti = self._teklif_bekleyen.pop(k, False)
        if satti:                                   # trader biz fiyat alamadan sattı: ölçülemez (masa da geç kalırdı)
            self.say["teklif_once_satis"] = self.say.get("teklif_once_satis", 0) + 1
            return
        await self._ac_yaz(s, t, None, teklif)

    async def _ac_yaz(self, s: dict, t: dict, b: dict | None, teklif: tuple | None):
        mint = s["varlik"]
        fk = "dex"
        if not b:
            if teklif:
                px, lik, fk = teklif[0], None, "jup"
            else:
                px, lik, fk = s.get("fiyat_usd"), None, "yok"
                self.say["fiyatsiz"] += 1
        else:
            px, lik = b["fiyat"], b.get("likidite")
            self.m.fiyat.bilgi_kaydet(mint)
        if not px:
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
        kollar = {k: Durum().js() for k in KR.spot_kollar(KR.spot_kural(self.m.ayar)) if k not in SONRADAN}
        now = time.time()
        # 10 Kas: sinyal anı özellikleri gölgeyle birlikte saklanır (12 sa trend, DexScreener değişim/hacim, trader'ın o anki
        # puanı). Önceden hiçbiri kaydedilmiyordu: süzgeç araştırması token tablosunun BUGÜNKÜ değerlerine bakınca sızıntı
        # veriyordu (30 Eki dersi). Masanın giriş süzgeçleri (dusuk_puan / dusen_trend) bu alanlarla ileriye dönük ölçülür.
        try:
            oz = self.m.fiyat.ozellik(mint, float(sp.get("trend_saat") or 12), now)
        except Exception:  # noqa: BLE001
            oz = {}
        if t.get("puan") is not None:
            oz["puan"] = round(float(t["puan"]), 1)
        pid = self.m.db.ekle("pozisyon", dict(
            taraf="spot", defter="lab", trader_id=t["id"], varlik=mint, sembol=s.get("sembol") or (b or {}).get("sembol"),
            durum="acik", acilis_ts=now, sinyal_id=s["id"], giris_fiyat=px, trader_fiyat=tf, miktar=1.0, kalan=1.0,
            maliyet=1.0, son_fiyat=px, son_fiyat_ts=now, sol_usd_acilis=self.m.fiyat.sol_usd_hizli(),
            gecikme_sn=now - (s.get("ts") or now), kayma_pct=(px / tf - 1) if tf else None,
            durum_json={"kollar": kollar, "lik": lik, "bant": bant, "satis_n": 0, "taban": taban, "fk": fk,
                        "oz": oz, **({"ek": 1} if s.get("_ek") else {}),
                        **({"gec_akis": True} if s.get("_gec_akis") else {})}, birim="ORAN"))
        self.say["acilan"] += 1
        la = self.m.ayar["lab_spot"]
        if la.get("kopya_acik") and tf and t.get("durum") in (la.get("kopya_durum") or ()):
            if teklif:
                self._kopya_karar(pid, tf, s.get("ts") or now, *teklif)
            elif fk == "dex" and getattr(self.m, "gorev", None):
                self.m.gorev.baslat(self._kopya(pid, mint, tf, s.get("ts") or now), "lab_kopya")

    async def _teklif(self, mint: str) -> tuple[float, float] | None:
        """Kendi tutarımızla Jupiter teklifi (düşük öncelik) -> (bizim usd fiyatımız, fiyat etkisi %) ya da None."""
        la, sp = self.m.ayar["lab_spot"], self.m.ayar["spot"]
        sol = float(la.get("kopya_sol") or 0.05)
        try:
            ond, _ = await self.m.fiyat.ondalik(mint)
            q = await self.m.jup.teklif(WSOL, mint, int(sol * 1e9), int(sp["alim_kayma_bps"]), dusuk=True)
            su = await self.m.fiyat.sol_usd()
        except Exception:  # noqa: BLE001
            return None
        token_q = int(q.get("outAmount") or 0) / 10 ** int(ond or 0)
        if not token_q or not su:
            return None
        return sol * su / token_q, abs(float(q.get("priceImpactPct") or 0)) * 100

    async def _kopya(self, pid: int, mint: str, tf: float, t0: float):
        """29 Eki: ana masanın yaptığı gibi kendi tutarımızla Jupiter teklifi al (düşük öncelik); bant ve fiyat etkisi
        süzgecinden geçerse 'kopya' kolu teklif fiyatıyla başlar. Kol _kaydet'te birleşir (izle döngüsü durum_json'u
        aynı anda yazabilir; ayrı yazım ezilirdi)."""
        teklif = await self._teklif(mint)
        if not teklif:
            self.say["kopya_yok"] = self.say.get("kopya_yok", 0) + 1
            return
        self._kopya_karar(pid, tf, t0, *teklif)

    def _kopya_karar(self, pid: int, tf: float, t0: float, bizim: float, etki: float):
        la, sp = self.m.ayar["lab_spot"], self.m.ayar["spot"]
        fark = bizim / tf - 1
        if time.time() - t0 > float(la.get("kopya_maks_sn") or 20):
            neden = "gec"
        elif fark > sp["bant_ust_pct"] / 100:
            neden = "bant_ust"
        elif fark < -sp["bant_alt_pct"] / 100:
            neden = "bant_alt"
        elif etki > sp["maks_fiyat_etkisi_pct"]:
            neden = "fiyat_etkisi"
        else:
            neden = None
        self.say["kopya_" + (neden or "acildi")] = self.say.get("kopya_" + (neden or "acildi"), 0) + 1
        if len(self._kopya_bekleyen) > 5000:       # kapanmış gölgelerin birleşmeyen kayıtları birikmesin
            self._kopya_bekleyen.clear()
        self._kopya_bekleyen[pid] = {"bizim": bizim, "kx": round(fark, 5), "kn": neden}

    def _kopya_birlestir(self, p: dict, dj: dict):
        ek = getattr(self, "_kopya_bekleyen", {}).pop(p["id"], None)
        if not ek or "kopya" in dj["kollar"] or "kn" in dj:
            return
        dj["kx"], dj["kn"] = ek["kx"], ek["kn"]
        if ek["kn"] is None:
            if dj.get("satis_n", 0):           # trader biz teklif alamadan sattı: masa da kaçırırdı -> ölçülmez
                dj["kn"] = "satis_once"
                return
            dj["jx"] = (p["giris_fiyat"] or ek["bizim"]) / ek["bizim"]
            dj["kollar"]["kopya"] = Durum().js()

    def _ayna(self, s: dict, t: dict):
        K = KR.spot_kollar(KR.spot_kural(self.m.ayar))
        if (t["id"], s["varlik"]) in self._teklif_bekleyen:
            self._teklif_bekleyen[(t["id"], s["varlik"])] = True
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='lab' AND durum='acik'"
                             " AND trader_id=? AND varlik=?", (t["id"], s["varlik"])):
            # 10 Kas: geç teslim edilen (zincir denetimi 3 saate kadar geriden getirir) ve gölgenin alımından ÖNCE yapılmış satış
            # bu gölgenin satışı değildir (masa #174032: alımdan 113 sn önceki satışla 'trader sattı' kapanmıştı)
            if s.get("ts") and s["ts"] < p["acilis_ts"] - (p["gecikme_sn"] or 0) - 1:
                continue
            dj = json.loads(p["durum_json"] or "{}")
            self._kopya_birlestir(p, dj)              # 29 Eki: teklif satıştan önce geldiyse kopya kolu bu satışı da görür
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
                    KR.spot_ayna(D, oran, _kx(dj, k, x), kural)
                    dj["kollar"][k] = D.js()
            self._kaydet(p, dj, x, s.get("fiyat_usd"))

    def _x(self, p: dict, px: float) -> float:
        return (px or 0) / (p["giris_fiyat"] or 1)

    def _kaydet(self, p: dict, dj: dict, x: float, px: float | None, bosluk: bool = False):
        now = time.time()
        self._kopya_birlestir(p, dj)
        maliyet = self.m.dolum.lab_maliyet(dj.get("lik"))
        # 10 Kas: 'kopya' kolu Jupiter teklifiyle girer; teklif fiyatı havuz ücretini ve fiyat etkisini zaten içerir. Önceden bu kola da
        # iki yön likidite maliyeti yazılıyordu (giriş iki kez): tek yön (çıkış) + ücret payı. Kol sonucu ~0,5–0,75 puan düzelir.
        maliyet_kopya = self.m.dolum.lab_maliyet_kopya(dj.get("lik"))
        for k, d in dj["kollar"].items():
            if d.get("b") and not d.get("yazildi"):
                d["yazildi"] = 1
                if (d.get("s") or 0) > FIYAT_BOZUK_S:      # kural merdiveninin verebileceğinden büyük sonuç = bozuk fiyat okuması
                    dj["fiyat_bozuk"] = 1
                # 23 Eki öncesi eski fiyatla (trader'dan >%5 ucuz) açılmış gölge: sonuç hariç tutulur (':gec' her yerde dışarıda)
                # 24 Eki: yanlış GeckoTerminal mumuyla (başka tokenın fiyatı) oynatılmış gölge: aynı şekilde hariç
                # 25 Eki: satışı kaçmış, bakiye mutabakatıyla kapanan gölge: sonuç o anki fiyatla tahmin -> ':kayip:gec'
                # 29 Eki: fiyatsız açılış (teklif de yok; eski gölgelerde 'fk' yok ve lik NULL) -> ':fiyatsiz:gec'
                # 4 Kas: geç akış ölçüm gölgesi (lab_spot.gec_olcum_sn) -> ':akisgec:gec' (her yerde dışarıda, yalnız analiz)
                # 10 Kas: bozuk fiyat okumasıyla kapanan kol -> ':fiyatbozuk:gec' · ilk BÜYÜK alım ölçüm gölgesi -> ':ek:gec'
                kol = (k + ":fiyatbozuk:gec" if dj.get("fiyat_bozuk") else k + ":akisgec:gec" if dj.get("gec_akis")
                       else k + ":ek:gec" if dj.get("ek") else k + ":bayat:gec" if dj.get("bayat")
                       else k + ":gtbozuk:gec" if dj.get("gt_bozuk")
                       else k + ":kayip:gec" if dj.get("kayip") else k + ":fiyatsiz:gec" if _fiyatsiz(dj) else k)
                self.m.db.x("INSERT OR REPLACE INTO lab_sonuc(pozisyon_id,taraf,trader_id,kol,sonuc,acilis_ts,cikis_ts,"
                            "neden,bant,bosluk) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (p["id"], "spot", p["trader_id"], kol, (d.get("s") or 0) - (maliyet_kopya if k == "kopya" else maliyet),
                             p["acilis_ts"], now, d.get("n"), dj.get("bant"), 1 if bosluk else 0))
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
        # 10 Kas: boşluk mumları (ağ) önce tamamlanır, SONRA satırlar yeniden okunur ve döngüde hiç bekleme olmaz. Önceden satırlar
        # fiyat isteğinden önce okunuyordu: istek sürerken gelen trader satışı (_ayna, eşzamanlı) bayat durum_json ile eziliyordu
        # (satış sinyali almış 985 gölgenin 70'inde satış sayısı eksik; kısmi satış siliniyor, ayna sonucu kural çıkışıyla değişiyordu).
        for p in acik:
            if fy.get(p["varlik"]) and now - (p["son_fiyat_ts"] or now) > BOSLUK_SN:
                await self._bosluk_mum(p["varlik"], p["son_fiyat_ts"], now)
        for p in self.acik():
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
                self._bosluk_oynat(p, dj, K, p["son_fiyat_ts"], now)
            x = self._x(p, px)
            # 10 Kas: tek okuma teyidi — bir önceki okumaya göre −%25'ten büyük düşüş ya da 2 kattan büyük sıçrama tek okumayla
            # işlenmez; sonraki turda (30 sn) fiyat hâlâ oradaysa işlenir. Ana masa her çıkışı satış teklifiyle teyit ediyor,
            # lab etmiyordu: Macca 6 Kas tek okumada x0,21 -> lab stop −%81, masa −%2,1; kural kümesindeki 122 lab stop'unun
            # 18'inde sonraki 5 dk medyan fiyat dolumdan 10+ puan yukarıdaydı (ana kol ortalamasına ~−0,9 puan).
            onceki = p["son_x"] or 1.0
            yon = -1 if x < onceki * TEK_OKUMA_ALT else 1 if x > onceki * TEK_OKUMA_UST else 0
            if yon and not bosluk and dj.get("sup") != yon:
                # ilk aşırı okuma: bekle (son_x güncellenmez; sonraki tur aynı yönde hâlâ aşırıysa teyit sayılır ve işlenir —
                # sürekli çöken token en çok bir tur gecikir)
                dj["sup"] = yon
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                self.say["tek_okuma"] = self.say.get("tek_okuma", 0) + 1
                continue
            dj.pop("sup", None)
            yas = (now - p["acilis_ts"]) / 3600
            dip_karar(dj, x, now - p["acilis_ts"])
            for k, kural in K.items():
                if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                    continue
                D = Durum.yukle(dj["kollar"].get(k) or {})
                if not D.bitti:
                    KR.spot_adim(D, _kx(dj, k, x), yas, kural)
                    dj["kollar"][k] = D.js()
            self._kaydet(p, dj, x, px, bosluk)

    async def _bosluk_mum(self, mint: str, bas: float, son: float):
        """Boşluk için mum eksikse GeckoTerminal'den doldurur (ağ beklemesi burada; oynatma eşzamanlı)."""
        if len(self.m.fiyat.mumlar(mint, bas, son)) < max(2, (son - bas) / 60 * 0.3):
            try:
                await self.m.fiyat.gt_doldur(mint, None, bas, son)
            except Exception:  # noqa: BLE001
                pass

    def _bosluk_oynat(self, p, dj, K, bas, son):
        """Boşluk dakikalarını mumlarla oynat: her dakika önce dip (stop önce), sonra tepe."""
        mumlar = self.m.fiyat.mumlar(p["varlik"], bas, son)
        for c in mumlar:
            yas = (c["ts"] + 60 - p["acilis_ts"]) / 3600
            for fiyat in (c["l"], c["h"], c["c"]):
                x = self._x(p, fiyat)
                dip_karar(dj, x, c["ts"] + 60 - p["acilis_ts"])
                for k, kural in K.items():
                    if k not in dj["kollar"]:          # sonradan eklenen kol yalnız yeni gölgelerde ölçülür
                        continue
                    D = Durum.yukle(dj["kollar"].get(k) or {})
                    if not D.bitti:
                        KR.spot_adim(D, _kx(dj, k, x), yas, kural)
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
        # 29 Eki: 7 günlük toplam (~1 sn) Lab odası her yenilendiğinde hesaplanıyordu -> 2 dk önbellek
        on = getattr(self, "_kol_on", None)
        if on and on[0] == gun and time.time() - on[1] < 120:
            return on[2]
        r = self.m.db.q("SELECT kol, COUNT(*) n, AVG(MAX(-1.0, MIN(3.0, sonuc))) ort FROM lab_sonuc WHERE taraf='spot' AND kol NOT LIKE '%:gec' AND cikis_ts>=?"
                        " GROUP BY kol", (time.time() - gun * 86400,))
        out = {x["kol"]: {"n": x["n"], "ort": x["ort"]} for x in r}
        self._kol_on = (gun, time.time(), out)
        return out
