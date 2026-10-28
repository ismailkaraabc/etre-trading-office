"""SPOT İŞLEM MASASI — ana defter: odadaki trader'ların ilk alımlarını kopyalar, kurallarla yönetir, satar.

Giriş kontrolleri (sırayla, ilk tutan neden yazılır):
  ilk_alim değil (son 24 sa'te aynı trader aynı token aldı) · zaten açık · tekrar giriş beklemesi · toz alım ·
  geç sinyal · trader arada (aşırı uç fren) · dondurulabilir / vergili token · tutar/nakit/maruziyet ·
  fiyat bandı (+%1 / −%2, kendi tutarımızla alınmış GERÇEK teklif) · fiyat etkisi
Sim modu gerçek moddan yalnız son adımda ayrılır: teklif aynı, emir yerine dolum modeli.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time

from .. import kurallar as KR
from ..kurallar import Durum
from ..trader import KOPYALANIR, ad
from ..yardim import kisa
from ..zincir import WSOL

log = logging.getLogger("spot.masa")
YARIM_SN = 180          # bu kadar eski 'aciliyor' / numarasız bekleyen satış = yarım kalmış (çökme, yeniden başlatma)


def _gercek_alim(d: dict, sol: float) -> tuple[float, float, float, float]:
    """Zincirden okunan alım dolumu -> (token, maliyet, ücret, kira). d['sol'] cüzdanın net SOL değişimi (ücret, bahşiş
    ve ATA kirası dahil); ücret = ağ ücreti + bahşiş (yürütücü ekler), kira = kalan fark (en çok bir ATA)."""
    harcanan = max(0.0, -(d.get("sol") or 0))
    ucret = d.get("ucret") or 0
    kira = min(0.0021, max(0.0, harcanan - sol - ucret))
    return d["miktar"], harcanan - kira - ucret, ucret, kira


def _gercek_satis(d: dict) -> tuple[float, float]:
    """Satış dolumu -> (gelen, ücret). 24 Eki: d['sol'] ücret düşülmüş net gelirdi ve kapanışta ücret bir kez daha
    düşülüyordu (gerçek modda satış ücreti iki kez sayılıyordu); sim gibi brüt gelen + ayrı ücret."""
    ucret = d.get("ucret") or 0
    return max(0.0, (d.get("sol") or 0) + ucret), ucret


def _rota_yok(e: Exception) -> bool:
    """Jupiter teklif hatası kalıcı mı (rota yok / 400: token satılamıyor) yoksa geçici mi (sınır, ağ, 5xx)."""
    m = str(e)
    return "rota yok" in m or "HTTP 400" in m or "COULD_NOT_FIND" in m.upper()


class SpotMasa:
    def __init__(self, m):
        self.m = m                      # Motor: ayar, db, fiyat, jup, kasa, kayit, dolum, yurutucu
        self.kilit: dict[str, asyncio.Lock] = {}
        self.cikis_ts: dict[str, float] = {}
        self.son_alimlar: dict[int, list[float]] = {}
        self.say = {"sinyal": 0, "acilan": 0, "atlanan": 0, "kapanan": 0}
        self._hizli: set[int] = set()
        self._ayri: dict[int, tuple[float, int, bool]] = {}   # sinyal id -> (SOL, trader, deneme): tutarı ayrılmış girişler

    @property
    def gercek(self) -> bool:
        return self.m.ayar.get("genel.mod_spot") == "gercek"

    def _kilit(self, mint: str) -> asyncio.Lock:
        k = self.kilit.get(mint)
        if k is None:
            k = self.kilit[mint] = asyncio.Lock()
        return k

    def acik(self, mod: bool | None = None) -> list[dict]:
        """Açık ana defter pozisyonları. mod=None: hepsi (sim + gerçek; her biri kendi moduyla yönetilir)."""
        if mod is None:
            return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'")
        return self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik' AND gercek=?",
                           (1 if mod else 0,))

    # ------------------------------------------------------------------ sinyal
    async def sinyal(self, s: dict, t: dict, ilk: bool):
        """s: sinyal satırı (id, yon, varlik, usd, fiyat_usd, ts, oran, kaynak). t: trader."""
        if t["durum"] not in KOPYALANIR and s["yon"] == "buy":
            return
        self.say["sinyal"] += 1
        if s["yon"] == "buy":
            await self._giris(s, t, ilk)
        else:
            await self._ayna(s, t)

    def _karar(self, sid: int, karar: str, neden: str | None = None):
        self.m.db.x("UPDATE sinyal SET karar=?, karar_neden=? WHERE id=?", (karar, neden, sid))

    def _atla(self, s: dict, t: dict, neden: str, ayrinti: str = ""):
        self.say["atlanan"] += 1
        self._karar(s["id"], "atlandi", neden)
        if neden not in ("ilk_alim_degil", "acik_var"):
            self.m.db.olay("atla", f"{ad(t)} · {s.get('sembol') or kisa(s['varlik'])} · {neden} {ayrinti}".strip(),
                           taraf="spot", kim=str(t["id"]), veri={"sinyal": s["id"], "neden": neden}, onem=0)

    async def _giris(self, s: dict, t: dict, ilk: bool):
        A, mint = self.m.ayar, s["varlik"]
        sp = A["spot"]
        if not ilk:
            return self._atla(s, t, "ilk_alim_degil")
        if A.get("genel.durdur_spot"):
            return self._atla(s, t, "durduruldu")
        async with self._kilit(mint):
            # 24 Eki: uçuştaki / sonucu belirsiz gerçek alım da "açık" sayılır (yoksa ikinci trader aynı tokeni ikinci kez alıyordu)
            if self.m.db.val("SELECT COUNT(*) FROM pozisyon WHERE taraf='spot' AND defter='ana'"
                             " AND durum IN ('acik','aciliyor','belirsiz') AND varlik=? AND gercek=?",
                             (mint, 1 if self.gercek else 0), 0):
                return self._atla(s, t, "acik_var")
            if time.time() - self.cikis_ts.get(mint, 0) < sp["tekrar_giris_dk"] * 60:
                return self._atla(s, t, "tekrar_giris")
            if (s.get("usd") or 0) < sp["min_trader_usd"]:
                return self._atla(s, t, "toz_alim", f"({(s.get('usd') or 0):.0f}$)")
            gec = time.time() - (s.get("ts") or time.time())
            # 22 Eki: fiyatı bilinen sinyalde sınır geniş (bant karar verir); fiyatsız akış alımında bant yok -> kısa sınır
            fiyatsiz = not s.get("fiyat_usd") and s.get("kaynak") == "akis"
            if gec > sp["akis_maks_gecikme_sn" if fiyatsiz else "maks_gecikme_sn"]:
                return self._atla(s, t, "gec_sinyal", f"({gec:.0f} sn)")
            if (t.get("ara_bitis") or 0) > time.time():
                return self._atla(s, t, "trader_arada")
            if self._patlama(t):
                return self._atla(s, t, "patlama_freni")
            # 26 Eki: kalabalık token — son uzlasi_dk içinde başka izlenen trader'lar da aldıysa geç kalmışız
            # (lab iki yarıda + taze fiyatlı alt küme + ana defter aynı yönde: 4+ kişi ana defterde −%14 vs −%5)
            if sp["maks_uzlasi"] > 0:
                sts = s.get("ts") or time.time()
                n = self.m.db.val("SELECT COUNT(DISTINCT trader_id) FROM sinyal WHERE taraf='spot' AND yon='buy' AND varlik=?"
                                  " AND ts>=? AND ts<? AND trader_id!=?",
                                  (mint, sts - sp["uzlasi_dk"] * 60, sts, t["id"]), 0) or 0
                if n >= sp["maks_uzlasi"]:
                    return self._atla(s, t, "kalabalik", f"({n} trader / {sp['uzlasi_dk']:g} dk)")
            try:
                ond, prog = await self.m.fiyat.ondalik(mint)
            except Exception:  # noqa: BLE001
                return self._atla(s, t, "token_okunamadi")
            tk = self.m.fiyat.token(mint)
            if tk.get("dondurulabilir"):
                return self._atla(s, t, "dondurulabilir")
            if (tk.get("vergi_bps") or 0) > 100:
                return self._atla(s, t, "vergili_token")
            deneme = t["durum"] == "deneme"
            # 26 Eki: oda üyesi spot.oda_kat ile (terfi sonrası sonuç terfi öncesini öngörmüyor; oda = deneme tutarı)
            carpan = self._ikna(s.get("usd") or 0) * (A.get("boyut.deneme_kat") if deneme else A.get("spot.oda_kat"))
            sol, engel = self.m.kasa.tutar("spot", carpan, deneme=deneme, trader_id=t["id"],
                                           bekleyen=self._bekleyen(t["id"]))
            if engel:
                return self._atla(s, t, engel, f"({sol:.3f} SOL)")
            # tutar ayrıldı: teklif/alım sürerken başka token sinyali aynı nakdi kullanamaz (pozisyon satırı yazılınca bırakılır)
            self._ayri[s["id"]] = (sol, t["id"], deneme)
            try:
                await self._fiyatla_ac(s, t, mint, sol, ond, fiyatsiz)
            finally:
                self._ayri.pop(s["id"], None)

    def _bekleyen(self, tid: int) -> dict:
        v = list(self._ayri.values())
        return {"top": sum(x[0] for x in v), "trader": sum(x[0] for x in v if x[1] == tid),
                "deneme": sum(x[0] for x in v if x[2])}

    async def _fiyatla_ac(self, s, t, mint, sol, ond, fiyatsiz):
        sp = self.m.ayar["spot"]
        # fiyat bandı: KENDİ tutarımızla gerçek teklif
        try:
            q = await self.m.jup.teklif(WSOL, mint, int(sol * 1e9), int(sp["alim_kayma_bps"]))
        except Exception as e:  # noqa: BLE001
            return self._atla(s, t, "teklif_yok", str(e)[:60])
        su = await self.m.fiyat.sol_usd()
        token_q = int(q["outAmount"]) / 10 ** ond
        bizim = sol * su / token_q if token_q else None
        tf = s.get("fiyat_usd")
        if not bizim:
            return self._atla(s, t, "teklif_yok")
        if tf:
            fark = bizim / tf - 1
            if fark > sp["bant_ust_pct"] / 100:
                return self._atla(s, t, "bant_ust", f"(+%{fark*100:.1f})")
            if fark < -sp["bant_alt_pct"] / 100:
                return self._atla(s, t, "bant_alt", f"(−%{abs(fark)*100:.1f})")
        elif fiyatsiz:
            fark = None                    # akış: trader fiyatı yok, tazelik akis_maks_gecikme_sn ile sağlandı
        else:
            return self._atla(s, t, "bant_bilinmiyor", "(trader fiyatı yok)")
        etki = abs(float(q.get("priceImpactPct") or 0)) * 100
        if etki > sp["maks_fiyat_etkisi_pct"]:
            return self._atla(s, t, "fiyat_etkisi", f"(%{etki:.1f})")
        await self._ac(s, t, mint, sol, q, token_q, su, fark, ond)

    def budama(self):
        """24 Eki: token başı çıkış zamanı ve trader başı son alımlar sözlükleri sınırsız büyüyordu (saatte bir budanır)."""
        now = time.time()
        sp = self.m.ayar["spot"]
        self.cikis_ts = {k: v for k, v in self.cikis_ts.items() if now - v < sp["tekrar_giris_dk"] * 60 * 2}
        self.son_alimlar = {k: [x for x in v if now - x < sp["patlama_dk"] * 60] for k, v in self.son_alimlar.items()}
        self.son_alimlar = {k: v for k, v in self.son_alimlar.items() if v}

    def _ikna(self, usd: float) -> float:
        c = 1.0
        for esik, kat in self.m.ayar.get("boyut.ikna") or []:
            if usd >= esik:
                c = float(kat)
        return c

    def _patlama(self, t: dict) -> bool:
        """Aşırı uç fren: patlama_dk içinde patlama_n+ ilk alım ya da açık işlemlerin çok büyük payı tek trader'da."""
        sp = self.m.ayar["spot"]
        now = time.time()
        lst = [x for x in self.son_alimlar.get(t["id"], []) if now - x < sp["patlama_dk"] * 60]
        lst.append(now)
        self.son_alimlar[t["id"]] = lst
        neden = None
        if len(lst) >= sp["patlama_n"]:
            neden = f"{sp['patlama_dk']} dk'da {len(lst)} yeni token"
        else:
            acik = self.acik(self.gercek)
            if len(acik) >= 5:
                pay = sum(1 for p in acik if p["trader_id"] == t["id"]) / len(acik)
                if pay > sp["tek_trader_oran"]:
                    neden = f"açık işlemlerin %{pay*100:.0f}'i bu trader'da"
        if neden:
            self.m.kayit.ara(t["id"], now + sp["patlama_ara_dk"] * 60, f"{sp['patlama_ara_dk']} dk ara: {neden}")
            return True
        return False

    async def _ac(self, s, t, mint, sol, q, token_q, su, fark, ond):
        now = time.time()
        sembol = s.get("sembol") or (self.m.fiyat.bilgi.get(mint) or {}).get("sembol") or kisa(mint)
        # 24 Eki: planlanan tutar satırda (maliyet) ve durum_json'da: kasa ayrımı sürer, çökme sonrası belirsiz_coz kurtarır
        plan = {"sol": sol, "su": su, "fark": fark, "teklif": token_q}
        pid = self.m.db.ekle("pozisyon", dict(
            taraf="spot", defter="ana", trader_id=t["id"], varlik=mint, sembol=sembol, durum="aciliyor", acilis_ts=now,
            sinyal_id=s["id"], trader_fiyat=s.get("fiyat_usd"), gercek=1 if self.gercek else 0,
            deneme=1 if t["durum"] == "deneme" else 0, sol_usd_acilis=su, gecikme_sn=now - (s.get("ts") or now),
            birim="SOL", maliyet=sol, durum_json=plan))
        self._ayri.pop(s["id"], None)              # ayrım artık satırda (çift sayılmasın)
        try:
            if self.gercek:
                r = await self.m.yurutucu.alim(mint, sol, pid)
                if r["durum"] == "belirsiz":
                    self.m.db.guncelle("pozisyon", pid, {"durum": "belirsiz", "durum_json": {"tx": r.get("islem_id"), **plan}})
                    self._karar(s["id"], "belirsiz", "onay bekleniyor")
                    self.m.db.olay("uyari", f"Gerçek alım sonucu belirsiz · {sembol} · mutabakat bekleniyor", taraf="spot",
                                   onem=3)
                    return
                if r["durum"] != "tamam":
                    self.m.db.guncelle("pozisyon", pid, {"durum": "iptal", "maliyet": None,
                                                         "cikis_neden": f"alım {r['durum']}"})
                    self._karar(s["id"], "basarisiz", r["durum"])
                    self.m.db.olay("uyari", f"Gerçek alım başarısız · {sembol} · {r['durum']}", taraf="spot", onem=3)
                    return
                d = r["sonuc"]
                token, maliyet, ucret, kira = _gercek_alim(d, sol)
                imza = d.get("imza")
            else:
                d = self.m.dolum.spot_alim(sol, token_q, pid)
                token, maliyet, ucret, kira = d["token"], sol, d["ucret"], d["kira"]
                imza = None
        except Exception as e:  # noqa: BLE001
            tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_alim' ORDER BY id DESC LIMIT 1",
                               (pid,)) if self.gercek else None
            if tx:
                # gönderimden sonra hata: token cüzdana gelmiş olabilir -> iptal değil belirsiz (sahipsiz token kalmasın)
                self.m.db.guncelle("pozisyon", pid, {"durum": "belirsiz", "durum_json": {"tx": tx["id"], **plan}})
                self._karar(s["id"], "belirsiz", str(e)[:80])
                log.warning("spot gerçek alım gönderildikten sonra hata %s: %s (mutabakat bekleniyor)", sembol, e)
                return
            self.m.db.guncelle("pozisyon", pid, {"durum": "iptal", "maliyet": None, "cikis_neden": str(e)[:120]})
            self._karar(s["id"], "basarisiz", str(e)[:80])
            log.warning("spot alım hatası %s: %s", sembol, e)
            return
        self._acilis_yaz(pid, s, t, mint, sembol, token, maliyet, ucret, kira, imza, su, fark, token_q, now)
        if self.gercek:
            await self._bakiye_tazele()

    async def _bakiye_tazele(self):
        """Gerçek dolumdan hemen sonra zincir bakiyesi: yoksa kasa 60 sn'ye kadar harcanan SOL'u hem nakitte hem
        pozisyonda sayar (toplam şişer, sonraki işlemin tutarı ve maruziyet tavanı yanlış hesaplanır)."""
        try:
            self.m.kasa.zincir_bakiye["spot"] = await self.m.yurutucu.bakiye()
        except Exception as e:  # noqa: BLE001
            log.info("işlem sonrası bakiye okunamadı: %s", e)

    def _acilis_yaz(self, pid, s, t, mint, sembol, token, maliyet, ucret, kira, imza, su, fark, token_q, now, gercek=None):
        gercek = self.gercek if gercek is None else gercek
        giris = maliyet * su / token
        kayma = (giris / s["fiyat_usd"] - 1) if s.get("fiyat_usd") else None
        self.m.db.guncelle("pozisyon", pid, dict(durum="acik", giris_fiyat=giris, miktar=token, kalan=token,
                                                 maliyet=maliyet, ucret=ucret, kira=kira, son_fiyat=giris,
                                                 son_fiyat_ts=now, kayma_pct=kayma, durum_json={}))
        self.m.db.ekle("islem", dict(pozisyon_id=pid, ts=now, tur="alim", miktar=token, fiyat=giris, tutar=maliyet,
                                     ucret=ucret, gercek=1 if gercek else 0, imza=imza, neden="kopya",
                                     ham={"teklif_token": token_q, "bant_fark": fark}))
        self._karar(s["id"], "acildi")
        self.say["acilan"] += 1
        self.m.db.olay("acilis", f"{sembol} alındı", taraf="spot", kim=str(t["id"]), onem=2, veri={
            "pozisyon": pid, "trader": ad(t), "sembol": sembol, "mint": mint, "sol": maliyet, "usd": maliyet * su,
            "fiyat": giris, "trader_fiyat": s.get("fiyat_usd"), "bant_fark": fark, "kayma": kayma,
            "gecikme": now - (s.get("ts") or now), "trader_usd": s.get("usd"), "deneme": t["durum"] == "deneme",
            "kaynak": s.get("kaynak"), "gercek": gercek, "ucret": ucret, "kira": kira})
        log.info("SPOT AÇILDI %s %s %.4f SOL @ %.3g$ (bant %s)", ad(t), sembol, maliyet, giris,
                 f"{fark*100:+.2f}%" if fark is not None else "?")

    # ------------------------------------------------------------------ çıkışlar
    def _durum(self, p: dict) -> Durum:
        return Durum(kalan=(p["kalan"] or 0) / (p["miktar"] or 1), gelen=(p["gelen"] or 0) / (p["maliyet"] or 1),
                     ana=bool(p["ana_para"]), mer=int(p["merdiven"] or 0), zirve=p["zirve"] or 1.0)

    def _x(self, p: dict, fiyat_usd: float, su: float) -> float:
        return (fiyat_usd / su) / ((p["giris_fiyat"] or fiyat_usd) / (p["sol_usd_acilis"] or su))

    async def izle(self):
        """Fiyat turu (fiyat_dk_sn): açık pozisyonları kurallarla değerlendirir."""
        acik = self.acik()
        if not acik:
            return
        su = await self.m.fiyat.sol_usd()
        fiyatlar = await self.m.fiyat.fiyatlar([p["varlik"] for p in acik], oncelik="ana")
        K = KR.spot_kural(self.m.ayar)
        now = time.time()
        for p in acik:
            px = fiyatlar.get(p["varlik"])
            if not px:
                if now - (p["son_fiyat_ts"] or p["acilis_ts"]) > 6 * 3600:
                    await self._sat(p, 1.0, "fiyat_yok", 0.0, su)
                continue
            x = self._x(p, px, su)
            D = self._durum(p)
            zirve0 = D.zirve
            eylem = KR.spot_adim(D, x, (now - p["acilis_ts"]) / 3600, K)
            ek = {"son_fiyat": px, "son_fiyat_ts": now, "son_x": x, "zirve": max(zirve0, x),
                  "dip": min(p["dip"] or 1.0, x)}
            self.m.db.guncelle("pozisyon", p["id"], ek)
            p.update(ek)
            if x <= self.m.ayar.get("spot.hizli_esik"):
                self._hizli.add(p["id"])
            else:
                self._hizli.discard(p["id"])
            if eylem:
                # 24 Eki: karar tek fiyat okumasına dayanıyordu; ince tokenlarda Jupiter/DexScreener okumaları dakika içinde
                # ±%5–15 oynuyor (CARDS: tek düşük okuma 0,3004 $, o dakikanın geri kalanı ~0,313 $) -> 4 sa süreli stop
                # x 0,936'da tetiklendi, satış 0,3178 $'dan doldu (gerçek x ~0,99, kural tetiklenmemeliydi). Artık kural
                # tetiklenince satılabilir fiyat (Jupiter satış teklifi) ile yeniden değerlendirilir; teklif yoksa okuma geçerli.
                xq = await self._teklif_x(p)
                if xq is not None:
                    eylem = KR.spot_adim(self._durum(p), xq, (now - p["acilis_ts"]) / 3600, K)
                    if not eylem:
                        log.info("spot %s: kural okuma x%.3f ile tetiklendi, satış teklifi x%.3f ile tetiklenmedi -> satış yok",
                                 p["sembol"], x, xq)
            for tur, oran, _ in eylem:
                p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                if not p or p["durum"] != "acik":
                    break
                await self._sat(p, oran, tur, px, su)

    async def _teklif_x(self, p: dict) -> float | None:
        """Pozisyonun kalanının satış teklifinden x (SOL bazında, giriş fiyatına göre; fiyat etkisi dahil). Olmazsa None."""
        try:
            kalan = p["kalan"] or 0
            if kalan <= 0 or not p["giris_fiyat"]:
                return None
            ond, _ = await self.m.fiyat.ondalik(p["varlik"])
            q = await self.m.jup.teklif(p["varlik"], WSOL, int(kalan * 10 ** ond), int(self.m.ayar.get("spot.satis_kayma_bps")))
            sol = int(q["outAmount"]) / 1e9
            return (sol / kalan) / (p["giris_fiyat"] / (p["sol_usd_acilis"] or self.m.fiyat.sol_usd_hizli()))
        except Exception as e:  # noqa: BLE001
            log.info("çıkış teyit teklifi alınamadı %s: %s", p.get("sembol"), str(e)[:80])
            return None

    async def hizli(self):
        """Stopa yakın pozisyonlar için sık kontrol — hepsi TEK toplu fiyat isteğiyle (Jupiter sınırı)."""
        if not self._hizli:
            return
        ps = [p for pid in list(self._hizli)
              if (p := self.m.db.one("SELECT * FROM pozisyon WHERE id=? AND durum='acik'", (pid,)))]
        self._hizli = {p["id"] for p in ps}
        if not ps:
            return
        fy = await self.m.fiyat.fiyatlar(list({p["varlik"] for p in ps}), oncelik="ana")
        su = self.m.fiyat.sol_usd_hizli()
        esik = 1 - self.m.ayar.get("spot.stop_pct") / 100
        for p in ps:
            px = fy.get(p["varlik"])
            if px and self._x(p, px, su) <= esik:
                xq = await self._teklif_x(p)              # tek okuma sıçraması stop'u tetiklemesin (izle ile aynı teyit)
                if xq is not None and xq > esik:
                    log.info("spot %s: stop okumayla tetiklendi, satış teklifi x%.3f -> satış yok", p["sembol"], xq)
                    continue
                await self._sat(p, 1.0, "stop", px, su)

    async def belirsiz_coz(self):
        """Sonucu belirsiz kalan gerçek alım/satımları, mutabakatın zincirden okuduğu sonuçla uygular.
        24 Eki: çökme/yeniden başlatma sırasında yarım kalanlar da: 'aciliyor' satır (alım gönderildiyse belirsiz'e,
        hiç gönderilmediyse iptal'e) ve işlem numarası yazılamamış bekleyen satış (pozisyonun son tx_satim kaydı)."""
        now = time.time()
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND"
                             " ((durum='aciliyor' AND acilis_ts<?) OR (gercek=1 AND (durum='belirsiz' OR"
                             " (durum='acik' AND durum_json LIKE '%bekleyen_satis%'))))", (now - YARIM_SN,)):
            dj = json.loads(p["durum_json"] or "{}")
            if p["durum"] == "aciliyor":
                tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_alim' ORDER BY id DESC LIMIT 1",
                                   (p["id"],)) if p["gercek"] else None
                if tx and tx["id"] in self.m.yurutucu.ucusta:
                    continue
                if tx:
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "belirsiz", "durum_json": {**dj, "tx": tx["id"]}})
                    log.warning("yarım kalmış gerçek alım belirsiz'e alındı (#%d %s)", p["id"], p["sembol"])
                else:
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "iptal", "maliyet": None,
                                                             "cikis_neden": "yarım kaldı (gönderilmedi)"})
                continue
            if p["durum"] == "belirsiz":
                tx = self.m.db.one("SELECT * FROM islem WHERE id=?", (dj.get("tx"),))
                if not tx or tx["durum"] in ("gonderiliyor", "belirsiz"):
                    continue
                if tx["durum"] != "tamam":
                    self.m.db.guncelle("pozisyon", p["id"], {"durum": "iptal", "maliyet": None,
                                                             "cikis_neden": f"alım {tx['durum']}"})
                    continue
                d = json.loads(tx["ham"] or "{}").get("sonuc") or {}
                if not d.get("miktar"):
                    self._dolum_uyar(p, dj)
                    continue
                token, maliyet, ucret, kira = _gercek_alim(d, dj.get("sol") or 0)
                s = self.m.db.one("SELECT * FROM sinyal WHERE id=?", (p["sinyal_id"],)) or {}
                t = self.m.kayit.get(p["trader_id"]) or {"id": p["trader_id"], "durum": "oda"}
                self._acilis_yaz(p["id"], s, t, p["varlik"], p["sembol"], token, maliyet, ucret, kira, tx["imza"],
                                 dj.get("su") or self.m.fiyat.sol_usd_hizli(), dj.get("fark"), dj.get("teklif"), now,
                                 gercek=True)
                self.m.db.olay("sistem", f"Belirsiz alım onaylandı, pozisyon açıldı · {p['sembol']}", "spot", onem=2)
                await self._bakiye_tazele()
                continue
            b = dj.get("bekleyen_satis") or {}
            if not b.get("tx"):
                if now - float(b.get("ts") or 0) < YARIM_SN or self._kilit(p["varlik"]).locked():
                    continue                       # satış şu an sürüyor
                tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_satim' AND ts>=?"
                                   " ORDER BY id DESC LIMIT 1", (p["id"], float(b.get("ts") or 0) - 1))
                if tx:
                    b["tx"] = tx["id"]
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "bekleyen_satis": b}})
                else:                              # satış hiç gönderilmemiş: kurallar yeniden denesin
                    dj.pop("bekleyen_satis", None)
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                    continue
            tx = self.m.db.one("SELECT * FROM islem WHERE id=?", (b.get("tx"),))
            if not tx or tx["durum"] in ("gonderiliyor", "belirsiz") or tx["id"] in self.m.yurutucu.ucusta:
                continue
            d = json.loads(tx["ham"] or "{}").get("sonuc") or {}
            if tx["durum"] == "tamam" and not d.get("miktar"):
                self._dolum_uyar(p, dj)            # dolum okunamadı: sıfır gelirle kapatma, elle bakılmalı
                continue
            dj.pop("bekleyen_satis", None)
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            if tx["durum"] == "tamam":
                p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
                gelen, ucret = _gercek_satis(d)
                self._satis_yaz(p, d["miktar"], gelen, ucret, b.get("neden"), self.m.fiyat.sol_usd_hizli(), tx["imza"],
                                b.get("sinyal"), bool(b.get("son")) or (d.get("kalan") or 0) <= 0, p["son_fiyat"], True)
                await self._bakiye_tazele()

    def _dolum_uyar(self, p: dict, dj: dict):
        """Onaylı işlemin dolumu okunamadı: pozisyon kendiliğinden çözülmez -> bir kez önemli uyarı."""
        if dj.get("dolum_uyari"):
            return
        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "dolum_uyari": time.time()}})
        self.m.db.olay("uyari", f"{p['sembol']}: gerçek işlem onaylandı ama dolumu okunamadı, pozisyon bekletiliyor "
                                "(cüzdan elle kontrol edilmeli)", taraf="spot", onem=3)

    async def _ayna(self, s: dict, t: dict):
        """Trader sattı -> aynı trader'dan açtığımız açık pozisyonlarda aynı oranda sat."""
        K = KR.spot_kural(self.m.ayar)
        if not K.ayna:
            return
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter='ana' AND durum='acik'"
                             " AND trader_id=? AND varlik=?", (t["id"], s["varlik"])):
            oran = s.get("oran")
            if oran is None:
                oran = 1.0 if (json.loads(p["durum_json"] or "{}").get("akis_satis", 0) >= 1) else 0.5
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {
                    **json.loads(p["durum_json"] or "{}"), "akis_satis": 1}})
            o = 1.0 if oran >= K.tam_satis else oran
            su = await self.m.fiyat.sol_usd()
            await self._sat(p, o, "trader_satti" if o >= 0.999 else "ayna", s.get("fiyat_usd") or p["son_fiyat"], su,
                            sinyal_id=s["id"])

    async def _trader_bakiyeler(self, ciftler: list[tuple[str, str]]) -> dict[tuple[str, str], float]:
        """[(cüzdan, mint)] -> {(cüzdan, mint): bakiye}. Trader'ın iki token programındaki ATA'sı getMultipleAccounts ile
        (rpc2'ye gider, 100'lük toplu) okunur; hesap yoksa 0. Okunamayan çift sonuçta yer almaz."""
        from ..zincir import TOKEN, TOKEN_2022
        from ..zincir.ayristir import ata_adresi
        adres = []
        for w, mint in ciftler:
            try:
                adres += [((w, mint), ata_adresi(w, mint, TOKEN)), ((w, mint), ata_adresi(w, mint, TOKEN_2022))]
            except Exception:  # noqa: BLE001
                continue
        out: dict = {}
        for i in range(0, len(adres), 100):
            parca = adres[i:i + 100]
            try:
                r = await self.m.rpc.call("getMultipleAccounts", [[x[1] for x in parca], {"encoding": "jsonParsed"}])
            except Exception:  # noqa: BLE001
                continue
            vals = (r or {}).get("value") if isinstance(r, dict) else None
            if not isinstance(vals, list) or len(vals) != len(parca):
                continue
            for (k, _), v in zip(parca, vals):
                miktar = 0.0
                if v:
                    try:
                        miktar = float(v["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0)
                    except (KeyError, TypeError, ValueError):
                        miktar = 0.0
                out[k] = out.get(k, 0.0) + miktar
        return out

    async def bakiye_mutabakat(self):
        """Güvenlik ağı: açık pozisyonun (ana her turda, lab 30 dk'da bir) trader'ı o tokeni artık tutmuyorsa
        (art arda 2 okuma, pozisyon 5 dk+) satışı kaçırmışız demektir -> ayna tam satış."""
        now = time.time()
        bak = []
        for p in self.m.db.q("SELECT * FROM pozisyon WHERE taraf='spot' AND defter IN ('ana','lab') AND durum='acik'"
                             " AND acilis_ts<? ORDER BY defter", (now - 300,)):
            t = self.m.kayit.get(p["trader_id"])
            if not t or not t.get("cuzdan"):
                continue
            dj = json.loads(p["durum_json"] or "{}")
            if p["defter"] == "lab" and now - float(dj.get("bk_ts") or 0) < 1800 and not dj.get("bakiye0"):
                continue
            bak.append((p, t))
        if not bak:
            return
        bakiye = await self._trader_bakiyeler(list({(t["cuzdan"], p["varlik"]) for p, t in bak}))
        for p, t in bak:
            miktar = bakiye.get((t["cuzdan"], p["varlik"]))
            if miktar is None:
                continue
            dj = json.loads((self.m.db.one("SELECT durum_json FROM pozisyon WHERE id=?", (p["id"],)) or {})
                            .get("durum_json") or "{}")
            dj["bk_ts"] = now
            if miktar > 0:
                dj.pop("bakiye0", None)
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            if not dj.get("bakiye0"):
                dj["bakiye0"] = now
                self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                continue
            self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
            log.info("bakiye mutabakatı (%s): %s %s tokenı artık tutmuyor -> ayna satış (#%d)", p["defter"], ad(t),
                     kisa(p["varlik"]), p["id"])
            if p["defter"] == "lab":
                # 25 Eki: kaçan satışın yerine geçen bu kapanış ölçüm değil tahmindir (15-30 dk sonra, o anki fiyat) ->
                # lab sonucu ':kayip:gec' ile puan/oda testinden çıkar (bugün 616 gölge ort +%10,8 vs canlı −%2,2)
                self.m.spot_lab._ayna({"varlik": p["varlik"], "oran": 1.0, "fiyat_usd": None, "kayip": True}, t)
                continue
            self.m.db.olay("uyari", f"{ad(t)} · {p['sembol'] or kisa(p['varlik'])}: trader'ın satışı kaçmış (bakiyesi 0), "
                                    "pozisyon trader'la eşitlendi", taraf="spot", kim=str(t["id"]), onem=1)
            su = await self.m.fiyat.sol_usd()
            await self._sat(p, 1.0, "trader_satti", p["son_fiyat"], su)

    async def _sat(self, p: dict, oran: float, neden: str, px_usd: float, su: float, sinyal_id: int | None = None):
        async with self._kilit(p["varlik"]):
            p = self.m.db.one("SELECT * FROM pozisyon WHERE id=?", (p["id"],))
            if not p or p["durum"] != "acik" or (p["kalan"] or 0) <= 0:
                return
            dj = json.loads(p["durum_json"] or "{}")
            if dj.get("bekleyen_satis"):
                # 24 Eki: sonucu belirsiz satış varken yeniden satılmaz (ilk satış zincire girdiyse ikincisi token_yok ->
                # pozisyon 0 gelirle 'cuzdanda_yok' kapanıyor, trader'a sahte −%100 yazılıyordu); belirsiz_coz çözer
                return
            oran = min(1.0, max(0.0, oran))
            miktar = p["kalan"] if oran >= 0.999 else p["kalan"] * oran
            son = oran >= 0.999 or (p["kalan"] - miktar) <= p["miktar"] * 1e-6
            ond, _ = await self.m.fiyat.ondalik(p["varlik"])
            imza = None
            gercek = bool(p["gercek"])
            try:
                if gercek:
                    # gönderimden ÖNCE iz bırakılır: süreç ortada ölürse belirsiz_coz bu satışın tx'ini bulup uygular
                    b = {"tx": None, "ts": time.time(), "neden": neden, "son": son, "sinyal": sinyal_id}
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {**dj, "bekleyen_satis": b}})
                    try:
                        r = await self.m.yurutucu.satim(p["varlik"], None if son else miktar,
                                                        miktar * (px_usd or 0) / (su or 1), p["id"],
                                                        kat=2.0 if neden in ("stop", "trader_satti") else 1.0)
                    except BaseException:
                        # iptal (yeniden başlatma) ya da gönderim sonrası hata: tx zincire gitmiş olabilir -> iz korunur,
                        # belirsiz_coz sonucu uygular; hiç gönderilmediyse iz silinir
                        tx = self.m.db.one("SELECT id FROM islem WHERE pozisyon_id=? AND tur='tx_satim' AND ts>=?"
                                           " ORDER BY id DESC LIMIT 1", (p["id"], b["ts"] - 1))
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {
                            **dj, "bekleyen_satis": {**b, "tx": tx["id"]}} if tx else dj})
                        raise
                    if r["durum"] == "belirsiz":
                        self.m.db.guncelle("pozisyon", p["id"], {"durum_json": {
                            **dj, "bekleyen_satis": {**b, "tx": r.get("islem_id")}}})
                        self.m.db.olay("uyari", f"Gerçek satış sonucu belirsiz · {p['sembol']} · mutabakat bekleniyor",
                                       taraf="spot", onem=3)
                        return
                    self.m.db.guncelle("pozisyon", p["id"], {"durum_json": dj})
                    if r["durum"] != "tamam":
                        self.m.db.olay("uyari", f"Gerçek satış {r['durum']} · {p['sembol']} · tekrar denenecek",
                                       taraf="spot", onem=3)
                        return
                    d = r["sonuc"]
                    (gelen, ucret), miktar = _gercek_satis(d), d["miktar"]
                    imza = d.get("imza")
                else:
                    try:
                        q = await self.m.jup.teklif(p["varlik"], WSOL, int(miktar * 10 ** ond),
                                                    int(self.m.ayar.get("spot.satis_kayma_bps")))
                        d = self.m.dolum.spot_satim(int(q["outAmount"]) / 1e9, (p["id"], p["kalan"]), son, neden)
                    except Exception as e:  # noqa: BLE001
                        if not px_usd:
                            # 24 Eki: yalnız rota gerçekten yoksa (ölü token) sıfır gelir; istek sınırı / ağ hatası
                            # geçicidir -> bu tur satılmaz, sonraki tur yeniden denenir (önceden −%100 yazılıyordu)
                            if not _rota_yok(e):
                                log.info("sim satış teklifi alınamadı (%s), sonra denenecek: %s", p["sembol"], e)
                                return
                            d = {"sol": 0.0, "ucret": 0.0}
                        else:
                            lik = (self.m.fiyat.bilgi.get(p["varlik"]) or {}).get("likidite")
                            d = self.m.dolum.spot_orta_satim(miktar, px_usd, su, lik, (p["id"], p["kalan"]), son)
                    gelen, ucret = d["sol"], d["ucret"]
            except Exception as e:  # noqa: BLE001
                if getattr(e, "kod", None) == "token_yok" and gercek:
                    self._satis_yaz(p, p["kalan"], 0.0, 0.0, "cuzdanda_yok", su, None, sinyal_id, True, px_usd, gercek)
                    self.m.db.olay("uyari", f"{p['sembol']}: cüzdanda token kalmamış, pozisyon kapatıldı", taraf="spot",
                                   onem=3)
                    return
                log.warning("spot satış hatası %s: %s", p["sembol"], e)
                return
            self._satis_yaz(p, miktar, gelen, ucret, neden, su, imza, sinyal_id, son, px_usd, gercek, oran)
            if gercek:
                await self._bakiye_tazele()

    def _satis_yaz(self, p, miktar, gelen, ucret, neden, su, imza, sinyal_id, son, px_usd, gercek, oran=1.0):
        """Satışı defterlere işler (sim dolumu, gerçek dolum ya da mutabakatla sonradan onaylanan dolum)."""
        neden = neden or "satis"
        if p:
            now = time.time()
            kalan = 0.0 if son else p["kalan"] - miktar
            ek = {"kalan": kalan, "gelen": (p["gelen"] or 0) + gelen, "ucret": (p["ucret"] or 0) + ucret}
            if neden == "ana_para":
                ek["ana_para"] = 1
            if neden.startswith("kar_"):
                ek["merdiven"] = (p["merdiven"] or 0) + 1
            fiyat = gelen * su / miktar if miktar else px_usd
            self.m.db.ekle("islem", dict(pozisyon_id=p["id"], ts=now, tur="satim", miktar=miktar, fiyat=fiyat,
                                         tutar=gelen, ucret=ucret, gercek=1 if gercek else 0, imza=imza,
                                         neden=neden, ham={"sinyal": sinyal_id}))
            if son:
                net = ek["gelen"] - (p["maliyet"] or 0) - ek["ucret"]
                ek.update(durum="kapali", kapanis_ts=now, pnl=net, sonuc_pct=net / (p["maliyet"] or 1),
                          cikis_neden=neden, sol_usd_kapanis=su)
                self.cikis_ts[p["varlik"]] = now
                self._hizli.discard(p["id"])
                self.say["kapanan"] += 1
            self.m.db.guncelle("pozisyon", p["id"], ek)
            t = self.m.kayit.get(p["trader_id"])
            veri = {"pozisyon": p["id"], "trader": ad(t), "sembol": p["sembol"], "mint": p["varlik"], "neden": neden,
                    "oran": oran, "gelen_sol": gelen, "gelen_usd": gelen * su, "fiyat": fiyat, "x": p.get("son_x"),
                    "gercek": gercek, "sure": now - p["acilis_ts"]}
            if son:
                veri.update(pnl_sol=ek["pnl"], pnl_usd=ek["pnl"] * su, sonuc=ek["sonuc_pct"],
                            maliyet_sol=p["maliyet"], toplam_gelen=ek["gelen"], kira=p["kira"])
                self.m.db.olay("kapanis", f"{p['sembol']} kapandı", taraf="spot", kim=str(p["trader_id"]), veri=veri, onem=2)
                self.m.kadro_sonuc("spot", p["trader_id"], ek["sonuc_pct"])
            else:
                self.m.db.olay("kismi", f"{p['sembol']} kısmi satış", taraf="spot", kim=str(p["trader_id"]), veri=veri,
                               onem=2)
            log.info("SPOT %s %s %s oran %.2f -> %.4f SOL", "KAPANDI" if son else "KISMİ", p["sembol"], neden, oran, gelen)
