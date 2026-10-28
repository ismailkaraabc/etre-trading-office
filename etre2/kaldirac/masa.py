"""KALDIRAÇ İŞLEM MASASI — ana defter: odadaki Hyperliquid trader'larının pozisyon açılışlarını kopyalar.

Olaylar: open/flip -> giriş (bant + tutar + kaldıraç tavanı) · increase -> aynı orana tamamla (bant içindeyse) ·
reduce -> aynı oranda azalt · close -> kapat. Ayrıca teminat kuralları (stop, ana para, zirve, süreli) ve
likidasyon fiyatı her fiyat turunda kontrol edilir; funding saat başlarında işlenir. Tutarlar USD (USDC); SOL karşılığı gösterilir.
Hyperliquid tek hesapta coin başına TEK net pozisyon tutar: aynı coinde ters yönde ikinci pozisyon açılmaz, aynı yöndeki
pozisyonlar aynı kaldıraçla açılır (sim de aynı kuralı uygular; yoksa sim gerçekte imkânsız işlemleri sayar).
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx

from .. import kurallar as KR
from ..hl.api import pozisyonlar
from ..kurallar import Durum
from ..sim import hl_likidasyon
from ..trader import KOPYALANIR, ad

log = logging.getLogger("kaldirac.masa")
HL_MIN_EMIR = 10.0      # Hyperliquid en küçük emir değeri ($); altı borsada reddedilir, sim de aynı kuralı uygular
YARIM_SN = 180          # bu kadar eski 'aciliyor' = yarım kalmış (çökme / yeniden başlatma)
KAPAT_TEKRAR_SN = 30    # dolmayan gerçek kapatma emrinin yeniden deneme aralığı


class KaldiracMasa:
    def __init__(self, m):
        self.m = m
        self.say = {"olay": 0, "acilan": 0, "atlanan": 0, "kapanan": 0}
        self._son_funding = 0
        self._son_coz = 0.0
        self.cikis_ts: dict[tuple, float] = {}
        self.son_acilis: dict[int, list[float]] = {}

    @property
    def gercek(self) -> bool:
        return self.m.ayar.get("genel.mod_kaldirac") == "gercek"

    def acik(self) -> list[dict]:
        """Açık ana defter pozisyonları (sim + gerçek; her biri açıldığı modla yönetilir)."""
        return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum='acik'")

    def _karar(self, sid: int | None, karar: str, neden: str | None = None):
        """22 Eki: kaldıraç kararları da sinyale yazılır (panel 'Son sinyaller' / 'Son 24 saat kararlar' boş kalıyordu)."""
        if sid:
            self.m.db.x("UPDATE sinyal SET karar=?, karar_neden=? WHERE id=?", (karar, neden, sid))

    def _atla(self, t, e, neden, ayrinti=""):
        self.say["atlanan"] += 1
        self._karar(e.get("_sid"), "atlandi", neden)
        self.m.db.olay("atla", f"{ad(t)} · {e['coin']} {e['yon']} · {neden} {ayrinti}".strip(), taraf="kaldirac",
                       kim=str(t["id"]), onem=0, veri={"neden": neden})

    async def olay(self, e: dict, t: dict, sid: int):
        self.say["olay"] += 1
        e["_sid"] = sid
        acik = [p for p in self.acik() if p["trader_id"] == t["id"] and p["varlik"] == e["coin"]]
        if e["eylem"] in ("close", "flip"):
            for p in acik:
                await self._kapat(p, 1.0, "trader_kapatti" if e["eylem"] == "close" else "yon_degisti")
            if acik:
                self._karar(sid, "ayna", "kapanis" if e["eylem"] == "close" else "yon_degisti")
            if e["eylem"] == "flip" and t["durum"] in KOPYALANIR:
                await self._giris(e, t, sid)
            return
        if e["eylem"] == "reduce":
            o = 1 - abs(e["sonra"]) / abs(e["once"]) if e["once"] else 1.0
            for p in acik:
                await self._azalt(p, o)
            if acik:
                self._karar(sid, "ayna", "azaltma")
            return
        if e["eylem"] == "increase":
            for p in acik:
                await self._ekle(p, e)
            if acik:
                self._karar(sid, "ayna", "ekleme")
            return
        if e["eylem"] == "open" and t["durum"] in KOPYALANIR:
            if acik:
                return self._atla(t, e, "acik_var")
            await self._giris(e, t, sid)

    def _bant(self, e: dict, px: float) -> tuple[bool, float]:
        ref = e.get("giris") or e.get("px")
        if not ref or not px:
            return True, 0.0
        fark = (px / ref - 1) * (1 if e["yon"] == "long" else -1)      # + = bizim için kötü
        k = self.m.ayar["kaldirac"]
        return (-k["bant_alt_pct"] / 100 <= fark <= k["bant_ust_pct"] / 100), fark

    async def _giris(self, e: dict, t: dict, sid: int):
        A = self.m.ayar
        k = A["kaldirac"]
        if A.get("genel.durdur_kaldirac"):
            return self._atla(t, e, "durduruldu")
        if (t.get("ara_bitis") or 0) > time.time():
            return self._atla(t, e, "trader_arada")
        if time.time() - self.cikis_ts.get((t["id"], e["coin"]), 0) < 300:
            return self._atla(t, e, "tekrar_giris")
        if time.time() - e["ts"] > k["maks_gecikme_sn"]:
            return self._atla(t, e, "gec_sinyal")
        # 24 Eki: HL hesabı coin başına tek net pozisyon -> ters yönde ikincisi gerçekte açılamaz (iki pozisyon birbirini
        # siler, kapatma emirleri boşa düşer). Önceden sim bunları açıyordu (48 sa'te açılışların ~%9'u).
        ayni = self.m.db.q("SELECT yon, kaldirac FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND varlik=?"
                           " AND durum IN ('acik','aciliyor','belirsiz') AND gercek=?", (e["coin"], 1 if self.gercek else 0))
        if any(p["yon"] != e["yon"] for p in ayni):
            return self._atla(t, e, "ters_yon_acik")
        if self._patlama(t):
            return self._atla(t, e, "patlama_freni")
        mid = await self.m.hl.mid(e["coin"])
        if not mid:
            return self._atla(t, e, "fiyat_yok")
        uygun, fark = self._bant(e, mid)
        if not uygun:
            return self._atla(t, e, "bant_ust" if fark > 0 else "bant_alt", f"({fark*100:+.2f}%)")
        # 27 Eki: trader başı açık pozisyon sınırı (bir trader aynı anda 4 coinde açınca kasa tek kişiye bağlanıyordu)
        tn = int(k.get("trader_maks_poz") or 0)
        if tn > 0:
            n = self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND trader_id=?"
                              " AND durum IN ('acik','aciliyor','belirsiz') AND gercek=?",
                              (t["id"], 1 if self.gercek else 0), 0) or 0
            if n >= tn:
                return self._atla(t, e, "trader_poz_siniri", f"({n} açık)")
        carpan = A.get("boyut.deneme_kat") if t["durum"] == "deneme" else 1.0
        marj, engel = self.m.kasa.tutar("kaldirac", carpan, deneme=t["durum"] == "deneme", trader_id=t["id"])
        if engel:
            return self._atla(t, e, engel)
        meta = self.m.hl_meta.get(e["coin"]) or {}
        maks_lev = int(meta.get("maks_kaldirac") or 20)
        lev = max(1.0, min(float(e.get("kaldirac") or 1), float(k["maks_kaldirac"]), float(maks_lev)))
        if ayni:
            lev = float(ayni[0]["kaldirac"] or lev)       # aynı coinde açık pozisyon: HL kaldıracı coin başına tektir
        notional = marj * lev
        if notional < k["min_notional_usd"]:
            marj = k["min_notional_usd"] / lev
            notional = k["min_notional_usd"]
        long = e["yon"] == "long"
        now = time.time()
        plan = {"lev": lev, "maks_lev": maks_lev, "fark": fark, "boy": notional / mid}
        pid = self.m.db.ekle("pozisyon", dict(taraf="kaldirac", defter="ana", trader_id=t["id"], varlik=e["coin"],
                                              sembol=e["coin"], yon=e["yon"], durum="aciliyor", acilis_ts=now,
                                              sinyal_id=sid, trader_fiyat=e.get("giris") or e.get("px"),
                                              gercek=1 if self.gercek else 0, deneme=1 if t["durum"] == "deneme" else 0,
                                              sol_usd_acilis=self.m.fiyat.sol_usd_hizli(), gecikme_sn=now - e["ts"],
                                              kaldirac=lev, birim="USD", maliyet=marj, durum_json=plan))
        belirsiz = False
        try:
            if self.gercek:
                await self.m.borsa.kaldirac_ayarla(e["coin"], int(lev))
                try:
                    r = await self.m.borsa.piyasa(e["coin"], long, notional / mid)
                except (httpx.HTTPError, asyncio.TimeoutError):
                    belirsiz = True                      # emir borsaya ulaşmış olabilir
                    raise
                if r["durum"] != "tamam" or not r.get("dolan_boy"):
                    raise RuntimeError(f"emir dolmadı: {str(r.get('ham'))[:80]}")
                px, boy = r["ort_fiyat"], r["dolan_boy"]
                marj = boy * px / lev                    # 24 Eki: kısmi IOC dolumunda teminat dolan boydan
                ucret = boy * px * self.m.dolum.kal.d["hl_taker_pct"] / 100
            else:
                d = self.m.dolum.hl_dolum(mid, long, notional, e["coin"], pid)
                px, ucret = d["fiyat"], d["ucret"]
                boy = notional / px
        except Exception as ex:  # noqa: BLE001
            if belirsiz:
                self.m.db.guncelle("pozisyon", pid, {"durum": "belirsiz"})
                self._karar(sid, "belirsiz", str(ex)[:80])
                self.m.db.olay("uyari", f"Kaldıraç gerçek emir sonucu belirsiz · {e['coin']} · hesapla eşleştirilecek",
                               taraf="kaldirac", onem=3)
                return
            self.m.db.guncelle("pozisyon", pid, {"durum": "iptal", "maliyet": None, "cikis_neden": str(ex)[:120]})
            self._karar(sid, "basarisiz", str(ex)[:80])
            log.warning("kaldıraç giriş hatası %s: %s", e["coin"], ex)
            return
        self._acilis_yaz(pid, t, e, sid, px, boy, marj, ucret, lev, maks_lev, fark, now)

    def _acilis_yaz(self, pid, t, e, sid, px, boy, marj, ucret, lev, maks_lev, fark, now, gercek=None):
        gercek = self.gercek if gercek is None else gercek
        liq = hl_likidasyon(px, lev, e["yon"] == "long", maks_lev)
        self.m.db.guncelle("pozisyon", pid, dict(durum="acik", giris_fiyat=px, miktar=boy, kalan=boy, maliyet=marj,
                                                 notional=boy * px, ucret=ucret, son_fiyat=px, son_fiyat_ts=now,
                                                 likidasyon=liq, kayma_pct=fark,
                                                 durum_json={"gr": 0.0, "z": 0.0, "a": 0, "maks_lev": maks_lev, "m0": marj,
                                                             "f_h": int(now // 3600)}))
        self.m.db.ekle("islem", dict(pozisyon_id=pid, ts=now, tur="acilis", miktar=boy, fiyat=px, tutar=marj, ucret=ucret,
                                     gercek=1 if gercek else 0, neden="kopya"))
        self.say["acilan"] += 1
        self._karar(sid, "acildi")
        su = self.m.fiyat.sol_usd_hizli()
        self.m.db.olay("acilis", f"{e['coin']} {e['yon']} açıldı", taraf="kaldirac", kim=str(t["id"]), onem=2, veri={
            "pozisyon": pid, "trader": ad(t), "sembol": e["coin"], "yon": e["yon"], "kaldirac": lev, "teminat": marj,
            "notional": boy * px, "fiyat": px, "trader_fiyat": e.get("giris") or e.get("px"), "bant_fark": fark,
            "likidasyon": liq, "gecikme": now - e["ts"], "deneme": t["durum"] == "deneme", "gercek": gercek,
            "ucret": ucret, "sol_karsilik": marj / su if su else None, "trader_kaldirac": e.get("kaldirac")})
        log.info("KALDIRAÇ AÇILDI %s %s %s %.1fx teminat %.2f$", ad(t), e["coin"], e["yon"], lev, marj)

    async def belirsiz_coz(self):
        """24 Eki: sonucu belirsiz (ağ hatası) ya da yarım kalmış (çökme) GERÇEK açılışlar kendi HL hesabımızla
        eşleştirilir: hesaptaki coin boyu defterdeki açık boydan fazlaysa fark bu pozisyon olarak açılır, değilse iptal.
        Önceden ağ hatası 'iptal' yazıyordu -> emir dolmuşsa pozisyon borsada sahipsiz kalırdı."""
        now = time.time()
        if now - self._son_coz < 60:
            return
        satir = self.m.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1 AND"
                            " (durum='belirsiz' OR (durum='aciliyor' AND acilis_ts<?))", (now - YARIM_SN,))
        ekle = [p for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                                       " AND durum='acik' AND durum_json LIKE '%ekle_bekle%'")
                if now - float((json.loads(p["durum_json"] or "{}").get("ekle_bekle") or {}).get("ts") or 0) >= 60]
        if not (satir or ekle) or not self.m.kal_cuzdan.adres:
            return
        self._son_coz = now
        try:
            st = pozisyonlar(await self.m.hl.durum(self.m.kal_cuzdan.adres))
        except Exception as ex:  # noqa: BLE001
            log.info("kaldıraç belirsiz çözümü: hesap okunamadı (%s)", ex)
            return
        for p in ekle:                                     # cevabı kaybolan ekleme emirleri
            coin, isaret = p["varlik"], (1 if p["yon"] == "long" else -1)
            if self._ucusta(coin, now):
                continue
            fazla = self._hesap_fazla(st, coin) * isaret
            b = json.loads(p["durum_json"] or "{}").get("ekle_bekle") or {}
            self._ekle_temizle(p["id"])
            if fazla > 1e-12:
                boy = min(fazla, float(b.get("boy") or fazla) * 1.05)
                px = await self.m.hl.mid(coin) or (st.get(coin) or {}).get("giris") or p["son_fiyat"]
                lev = p["kaldirac"] or 1
                self._ekle_isle(p, boy, px, boy * px / lev, boy * px * self.m.dolum.kal.d["hl_taker_pct"] / 100,
                                "trader_ekledi (hesapla eşleşti)")
                self.m.db.olay("sistem", f"Belirsiz kaldıraç eklemesi hesapta bulundu, deftere işlendi · {coin}",
                               "kaldirac", onem=2)
        for p in satir:
            coin, isaret = p["varlik"], (1 if p["yon"] == "long" else -1)
            if self._ucusta(coin, now):
                continue                                   # aynı coinde uçuşta emir var: fark ona ait olabilir
            fazla = self._hesap_fazla(st, coin)
            dj = json.loads(p["durum_json"] or "{}")
            t = self.m.kayit.get(p["trader_id"]) or {"id": p["trader_id"], "durum": "oda"}
            if fazla * isaret <= 1e-12:
                self.m.db.guncelle("pozisyon", p["id"], {"durum": "iptal", "maliyet": None,
                                                         "cikis_neden": "emir dolmamış (hesapla eşleştirildi)"})
                continue
            boy = min(abs(fazla), float(dj.get("boy") or abs(fazla)) * 1.05)
            px = (st.get(coin) or {}).get("giris") or await self.m.hl.mid(coin)
            lev = float(dj.get("lev") or p["kaldirac"] or 1)
            e = {"coin": coin, "yon": p["yon"], "ts": p["acilis_ts"], "giris": p["trader_fiyat"]}
            self._acilis_yaz(p["id"], t, e, p["sinyal_id"], px, boy, boy * px / lev,
                             boy * px * self.m.dolum.kal.d["hl_taker_pct"] / 100, lev, int(dj.get("maks_lev") or 20),
                             dj.get("fark"), now, gercek=True)
            self.m.db.olay("sistem", f"Belirsiz kaldıraç emri hesapta bulundu, pozisyon açıldı · {coin}", "kaldirac", onem=2)

    def _ucusta(self, coin: str, now: float) -> bool:
        return bool(self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND gercek=1"
                                  " AND varlik=? AND durum='aciliyor' AND acilis_ts>=?", (coin, now - YARIM_SN), 0))

    def _hesap_fazla(self, st: dict, coin: str) -> float:
        """Kendi HL hesabımızdaki coin boyu − defterdeki açık gerçek pozisyonların işaretli toplamı."""
        defter = sum((q["kalan"] or 0) * (1 if q["yon"] == "long" else -1) for q in self.acik()
                     if q["gercek"] and q["varlik"] == coin)
        return ((st.get(coin) or {}).get("szi") or 0.0) - defter

    def _patlama(self, t: dict) -> bool:
        k = self.m.ayar["kaldirac"]
        now = time.time()
        lst = [x for x in self.son_acilis.get(t["id"], []) if now - x < k["patlama_dk"] * 60] + [now]
        self.son_acilis[t["id"]] = lst
        if len(lst) >= k["patlama_n"]:
            self.m.kayit.ara(t["id"], now + k["patlama_ara_dk"] * 60, f"{k['patlama_dk']} dk'da {len(lst)} açılış")
            return True
        return False

    async def _azalt(self, p: dict, oran: float):
        """Trader azalttı: aynı oranda azalt. 10$'ın altındaki parçalar birikir (borsa reddeder); birikim 10$'ı
        geçince ya da kalan 10$'ın altına inecekse tek emirle uygulanır."""
        mid = await self.m.hl.mid(p["varlik"]) or p["son_fiyat"] or p["giris_fiyat"] or 0
        p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))   # bekleme sırasında izle yazmış olabilir
        if not p or p["durum"] != "acik":
            return
        dj = json.loads(p["durum_json"] or "{}")
        bek = float(dj.get("bek_az", 0.0))
        kalan_oran = (1 - bek) * (1 - oran)            # trader'ın oranına göre hedef kalan / şimdiki kalan
        hedef = 1 - kalan_oran
        deger = (p["kalan"] or 0) * mid
        if hedef < 0.999 and deger * hedef < HL_MIN_EMIR:
            dj["bek_az"] = hedef
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            return
        if deger * (1 - hedef) < HL_MIN_EMIR:
            hedef = 1.0                                 # kalan kırıntı ayrıca kapatılamaz: hepsini kapat
        dj["bek_az"] = 0.0
        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
        await self._kapat(p, hedef, "trader_azaltti")

    async def _ekle(self, p: dict, e: dict):
        if not e["once"]:
            return
        f = abs(e["sonra"]) / abs(e["once"]) - 1
        if f <= 0.02:
            return
        mid = await self.m.hl.mid(p["varlik"])
        uygun, _ = self._bant({**e, "giris": e.get("px")}, mid or 0)
        if not uygun or not mid:
            return
        p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        if not p or p["durum"] != "acik":
            return
        ek_boy = (p["kalan"] or 0) * f
        lev = p["kaldirac"] or 1
        ek_marj = ek_boy * mid / lev
        o = self.m.kasa.ozet("kaldirac")
        # tavan: giriş teminatı × ekleme_kat ve kasanın poz_maks_kasa_pct'i (trader'ın emri parça parça dolunca
        # her parça "ekleme" görünür; tavansız boyut trader'ın parça sayısına göre şişiyordu)
        k = self.m.ayar["kaldirac"]
        dj0 = json.loads(p["durum_json"] or "{}")
        m0 = float(dj0.get("m0") or self.m.db.val(
            "SELECT tutar FROM islem WHERE pozisyon_id=? AND tur='acilis' ORDER BY ts LIMIT 1", (p["id"],), 0) or 0)
        simdi = (p["maliyet"] or 0) * (p["kalan"] or 0) / (p["miktar"] or p["kalan"] or 1)
        tavan = min(m0 * float(k["ekleme_kat"]) if m0 else float("inf"),
                    o["toplam_usd"] * float(k["poz_maks_kasa_pct"]) / 100)
        tm = self.m.db.val("SELECT COALESCE(SUM(maliyet),0) FROM pozisyon WHERE taraf='kaldirac' AND defter='ana'"
                           " AND trader_id=? AND durum IN ('acik','aciliyor') AND gercek=?", (p["trader_id"], p["gercek"]), 0) or 0
        t_tavan = o["toplam_usd"] * float(self.m.ayar.get("boyut.trader_maks_oran") or 1)
        ek_marj = min(ek_marj, tavan - simdi, o["serbest"], t_tavan - tm,
                      o["toplam_usd"] * float(self.m.ayar.get("boyut.maks_acik_oran")) - o["acik_deger"])
        mo = float(k.get("maks_marj_oran") or 0)            # 27 Eki: eklemeler de toplam teminat tavanına uyar
        if mo > 0:
            ek_marj = min(ek_marj, o["toplam_usd"] * mo - self.m.kasa.kal_marj(p["gercek"]))
        if ek_marj * lev < HL_MIN_EMIR:
            return
        ek_boy = ek_marj * lev / mid
        long = p["yon"] == "long"
        if p["gercek"]:
            # 24 Eki: göndermeden önce iz: cevap kaybolursa (ağ, yeniden başlatma) borsadaki fazla boy sahipsiz kalmasın,
            # belirsiz_coz hesapla eşleştirip eklemeyi deftere işler
            dj = json.loads(p["durum_json"] or "{}")
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "ekle_bekle": {"boy": ek_boy, "ts": time.time()}}})
            try:
                r = await self.m.borsa.piyasa(p["varlik"], long, ek_boy)
            except (httpx.HTTPError, asyncio.TimeoutError) as ex:
                log.warning("kaldıraç ekleme sonucu belirsiz (hesapla eşleştirilecek): %s", ex)
                return
            except Exception as ex:  # noqa: BLE001
                self._ekle_temizle(p["id"])
                log.warning("kaldıraç ekleme hatası: %s", ex)
                return
            self._ekle_temizle(p["id"])
            if r["durum"] != "tamam" or not r.get("dolan_boy"):
                return
            px, ek_boy = r["ort_fiyat"], r["dolan_boy"]
            ek_marj = ek_boy * px / lev                  # kısmi dolum: teminat dolan boydan
            ucret = ek_boy * px * self.m.dolum.kal.d["hl_taker_pct"] / 100
        else:
            d = self.m.dolum.hl_dolum(mid, long, ek_boy * mid, p["varlik"], (p["id"], p["kalan"]))
            px, ucret = d["fiyat"], d["ucret"]
        self._ekle_isle(p, ek_boy, px, ek_marj, ucret)

    def _ekle_temizle(self, pid: int):
        q = self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (pid,))
        dj = json.loads((q or {}).get("durum_json") or "{}")
        if dj.pop("ekle_bekle", None) is not None:
            self.m.db.guncelle("pozisyon", pid, {"durum_json": dj})

    def _ekle_isle(self, p: dict, ek_boy: float, px: float, ek_marj: float, ucret: float, neden: str = "trader_ekledi"):
        """Ekleme dolumunu deftere yazar (ortalama giriş, likidasyon, teminat)."""
        p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        long = p["yon"] == "long"
        yeni_kalan = (p["kalan"] or 0) + ek_boy
        ort = ((p["giris_fiyat"] or px) * (p["kalan"] or 0) + px * ek_boy) / yeni_kalan
        dj = json.loads(p["durum_json"] or "{}")
        liq = hl_likidasyon(ort, p["kaldirac"] or 1, long, int(dj.get("maks_lev") or 20))
        self.m.db.guncelle("pozisyon", p["id"], dict(kalan=yeni_kalan, miktar=(p["miktar"] or 0) + ek_boy,
                                                     maliyet=(p["maliyet"] or 0) + ek_marj, giris_fiyat=ort,
                                                     ucret=(p["ucret"] or 0) + ucret, likidasyon=liq,
                                                     notional=yeni_kalan * px))
        self.m.db.ekle("islem", dict(pozisyon_id=p["id"], ts=time.time(), tur="ekleme", miktar=ek_boy, fiyat=px,
                                     tutar=ek_marj, ucret=ucret, gercek=p["gercek"], neden=neden))

    def _r(self, p: dict, mid: float) -> tuple[float, Durum, dict]:
        dj = json.loads(p["durum_json"] or "{}")
        long = p["yon"] == "long"
        acik_pnl = (mid - p["giris_fiyat"]) * (p["kalan"] or 0) * (1 if long else -1)
        m0 = p["maliyet"] or 1
        D = Durum(kalan=(p["kalan"] or 0) / (p["miktar"] or 1),
                  gelen=(dj.get("gr", 0.0) - (p["ucret"] or 0) - (p["funding"] or 0)) / m0,
                  ana=bool(dj.get("a")), zirve=float(dj.get("z", 0.0)))
        return acik_pnl / m0, D, dj

    async def karda_kapat(self) -> list[str]:
        """Kullanıcı komutu (meta kal_karda_kapat = 1): kapanış ücreti düşüldükten sonra kârda olan açık pozisyonları kapatır."""
        sonuc = []
        taker = self.m.dolum.kal.d["hl_taker_pct"] / 100
        for p in self.acik():
            mid = await self.m.hl.mid(p["varlik"])
            if not mid:
                sonuc.append(f"{p['varlik']} fiyat yok, bırakıldı")
                continue
            r_acik, D, _ = self._r(p, mid)
            net = (r_acik + D.gelen) * (p["maliyet"] or 0) - (p["kalan"] or 0) * mid * taker
            if net > 0:
                await self._kapat(p, 1.0, "elle_kar")
                sonuc.append(f"{p['varlik']} kapatıldı (+{net:.2f}$)")
            else:
                sonuc.append(f"{p['varlik']} zararda ({net:+.2f}$), açık bırakıldı")
        return sonuc

    async def izle(self):
        if self.m.db.meta("kal_karda_kapat"):
            self.m.db.meta_yaz("kal_karda_kapat", 0)
            sonuc = await self.karda_kapat()
            log.info("kârdakileri kapat komutu: %s", "; ".join(sonuc) or "açık pozisyon yok")
            self.m.db.olay("sistem", "Kaldıraç: kârdakileri kapat · " + ("; ".join(sonuc) or "açık pozisyon yok"),
                           taraf="kaldirac", onem=2)
        if self.m.db.meta("kal_hepsini_kapat"):
            # 28 Eki: kullanıcı komutu (meta kal_hepsini_kapat = 1, tek seferlik): bütün açık pozisyonlar o anki fiyatla kapanır
            self.m.db.meta_yaz("kal_hepsini_kapat", 0)
            n = 0
            for p in self.acik():
                await self._kapat(p, 1.0, "elle")
                n += 1
            log.info("hepsini kapat komutu: %d pozisyon kapatıldı", n)
            self.m.db.olay("sistem", f"Kaldıraç: kullanıcı komutuyla {n} açık pozisyon kapatıldı", taraf="kaldirac", onem=2)
        await self.belirsiz_coz()
        acik = self.acik()
        if not acik:
            return
        K = KR.kaldirac_kural(self.m.ayar)
        now = time.time()
        if int(now // 3600) != self._son_funding:
            self._funding(acik)
            self._son_funding = int(now // 3600)
            acik = self.acik()
        for p in acik:
            dj0 = json.loads(p["durum_json"] or "{}")
            if dj0.get("kapat_bekle"):
                # gerçek kapatma emri dolmamış / kısmen dolmuş: kural beklemeden yeniden denenir
                if now - float(dj0.get("kb_ts") or 0) >= KAPAT_TEKRAR_SN:
                    await self._kapat(p, 1.0, dj0["kapat_bekle"])
                continue
            mid = await self.m.hl.mid(p["varlik"])
            if not mid:
                continue
            p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if not p or p["durum"] != "acik":
                continue
            long = p["yon"] == "long"
            likide = p["likidasyon"] and ((long and mid <= p["likidasyon"]) or (not long and mid >= p["likidasyon"]))
            r_acik, D, dj = self._r(p, mid)
            eylem = KR.kaldirac_adim(D, r_acik, (now - p["acilis_ts"]) / 3600, K, likide=bool(likide))
            dj["z"] = max(float(dj.get("z", 0.0)), D.zirve)
            self.m.db.guncelle("pozisyon", p["id"], {"son_fiyat": mid, "son_fiyat_ts": now, "son_x": r_acik + D.gelen,
                                                     "durum_json": dj})
            for tur, oran, _ in eylem:
                q = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                if not q or q["durum"] != "acik":
                    break
                if tur == "ana_para":
                    dj2 = json.loads(q["durum_json"] or "{}")
                    dj2["a"] = 1
                    self.m.db.guncelle("pozisyon", q["id"], {"durum_json": dj2})
                    q["durum_json"] = json.dumps(dj2)
                await self._kapat(q, oran, tur, likide_px=p["likidasyon"] if tur == "likidasyon" else None)

    def _funding(self, acik: list[dict]):
        """Funding saat başlarında: oran × notional × geçen saat başı sayısı; long pozitif oranda öder, short alır.
        24 Eki: önceden 'son funding' bellekteydi -> her motor yeniden başlatmada bir saatlik funding fazladan yazılıyordu
        (21–24 Eki'de 83 saatin 23'ünde başlatma). Artık pozisyon başına son işlenen saat (durum_json f_h)."""
        simdi_h = int(time.time() // 3600)
        for p in acik:
            dj = json.loads(p["durum_json"] or "{}")
            if "f_h" not in dj:
                dj["f_h"] = simdi_h               # eski pozisyon: bu saate kadar eski yöntemle işlendi
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            n = simdi_h - int(dj["f_h"])
            if n <= 0:
                continue
            dj["f_h"] = simdi_h
            oran = float((self.m.hl_meta.get(p["varlik"]) or {}).get("funding") or 0)
            notional = (p["kalan"] or 0) * (p["son_fiyat"] or p["giris_fiyat"] or 0)
            odeme = oran * notional * n * (1 if p["yon"] == "long" else -1)
            self.m.db.guncelle("pozisyon", p["id"], {"funding": (p["funding"] or 0) + odeme, "durum_json": dj})

    def _kapat_bekle(self, p: dict, neden: str):
        dj = json.loads(p["durum_json"] or "{}")
        dj.update(kapat_bekle=neden, kb_ts=time.time())
        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})

    async def _kapat(self, p: dict, oran: float, neden: str, likide_px: float | None = None):
        p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
        if not p or p["durum"] != "acik" or (p["kalan"] or 0) <= 0:
            return
        oran = min(1.0, max(0.0, oran))
        boy = p["kalan"] if oran >= 0.999 else p["kalan"] * oran
        son = oran >= 0.999
        long = p["yon"] == "long"
        mid = await self.m.hl.mid(p["varlik"]) or p["son_fiyat"]
        borsada_yok = False
        try:
            if p["gercek"] and (likide_px or json.loads(p["durum_json"] or "{}").get("kapat_bekle")):
                # 24 Eki: (1) likidasyon fiyatı bizim yaklaşık hesabımız: borsa gerçekten kapatmamışsa piyasa emriyle
                # kapatılır (önceden defter kapanıyor, HL'de pozisyon açık kalıyordu); (2) kapatma yeniden denemesinde
                # borsada bu yönde pozisyon kalmadıysa emir gönderilmez, defter son fiyatla eşitlenir
                s = pozisyonlar(await self.m.hl.durum(self.m.kal_cuzdan.adres)).get(p["varlik"]) or {}
                var = (s.get("szi") or 0) * (1 if long else -1) > 0
                if likide_px and var:
                    likide_px = None
                elif not likide_px and not var:
                    borsada_yok = True
            if likide_px:
                px, ucret = likide_px, 0.0
            elif borsada_yok:
                px, ucret, son, boy = mid, 0.0, True, p["kalan"]
                log.warning("kaldıraç: %s borsada zaten kapalı, defter eşitlendi (#%d)", p["varlik"], p["id"])
            elif p["gercek"]:
                r = await self.m.borsa.piyasa(p["varlik"], not long, boy, azalt=True)
                if r["durum"] != "tamam" or not r.get("dolan_boy"):
                    if son:
                        self._kapat_bekle(p, neden)     # 24 Eki: önceden "tekrar denenecek" deniyor ama denenmiyordu
                    self.m.db.olay("uyari", f"Kaldıraç kapatma dolmadı · {p['varlik']} · tekrar denenecek",
                                   taraf="kaldirac", onem=3)
                    return
                px, dolan = r["ort_fiyat"], r["dolan_boy"]
                if dolan < boy * 0.999:
                    # kısmi dolum: kalan borsada açık -> defter de açık kalır, kapatma sürdürülür
                    if son:
                        self._kapat_bekle(p, neden)
                        p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                    son = False
                boy = dolan
                ucret = boy * px * self.m.dolum.kal.d["hl_taker_pct"] / 100
            else:
                d = self.m.dolum.hl_dolum(mid, not long, boy * mid, p["varlik"], (p["id"], "k", p["kalan"]))
                px, ucret = d["fiyat"], d["ucret"]
        except Exception as ex:  # noqa: BLE001
            log.warning("kaldıraç kapatma hatası %s: %s", p["varlik"], ex)
            if son and p["gercek"]:
                self._kapat_bekle(p, neden)
            return
        pnl = (px - p["giris_fiyat"]) * boy * (1 if long else -1)
        marj_pay = (p["maliyet"] or 0) * boy / (p["miktar"] or boy)
        if likide_px:
            pnl = -marj_pay
        # emir beklerken izle/funding durum_json'u değiştirmiş olabilir (f_h geri alınmasın): güncel hali okunur
        dj = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {})
                        .get("durum_json") or "{}")
        dj["gr"] = dj.get("gr", 0.0) + pnl
        if son:
            dj.pop("kapat_bekle", None)
            dj.pop("kb_ts", None)
        now = time.time()
        ek = {"kalan": 0.0 if son else p["kalan"] - boy, "gelen": (p["gelen"] or 0) + marj_pay + pnl,
              "ucret": (p["ucret"] or 0) + ucret, "durum_json": dj, "son_fiyat": px}
        self.m.db.ekle("islem", dict(pozisyon_id=p["id"], ts=now, tur="kapanis" if son else "azaltma", miktar=boy,
                                     fiyat=px, tutar=marj_pay + pnl, ucret=ucret, gercek=p["gercek"], neden=neden))
        t = self.m.kayit.get(p["trader_id"])
        su = self.m.fiyat.sol_usd_hizli()
        veri = {"pozisyon": p["id"], "trader": ad(t), "sembol": p["varlik"], "yon": p["yon"], "neden": neden,
                "oran": oran, "fiyat": px, "kaldirac": p["kaldirac"], "gercek": bool(p["gercek"]), "sure": now - p["acilis_ts"],
                "parca_pnl": pnl}
        if son:
            net = ek["gelen"] - (p["maliyet"] or 0) - ek["ucret"] - (p["funding"] or 0)
            ek.update(durum="kapali", kapanis_ts=now, pnl=net, sonuc_pct=net / (p["maliyet"] or 1), cikis_neden=neden,
                      sol_usd_kapanis=su)
            self.cikis_ts[(p["trader_id"], p["varlik"])] = now
            self.say["kapanan"] += 1
            veri.update(pnl_usd=net, sonuc=ek["sonuc_pct"], teminat=p["maliyet"], funding=p["funding"],
                        ucret_top=ek["ucret"], pnl_sol=net / su if su else None, giris=p["giris_fiyat"])
        self.m.db.guncelle("pozisyon", p["id"], ek)
        if son:
            self.m.db.olay("kapanis", f"{p['varlik']} kapandı", taraf="kaldirac", kim=str(p["trader_id"]), veri=veri, onem=2)
            self.m.kadro_sonuc("kaldirac", p["trader_id"], ek["sonuc_pct"])
        else:
            self.m.db.olay("kismi", f"{p['varlik']} azaltıldı", taraf="kaldirac", kim=str(p["trader_id"]), veri=veri, onem=2)
