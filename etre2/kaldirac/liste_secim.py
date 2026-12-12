"""KALDIRAÇ LİSTE SEÇİMİ (3 Ara 2026) — liste cebinin (kaldirac/cep.py) cüzdan listesini kendiliğinden yönetir.

Kullanıcı: "arkadaş o cüzdanları puan verip takip ediyor ve seçiyor, sadece o 18 cüzdanı takip etmiyor, ekliyor çıkarıyor."
Kurallar arkadaşın botunun belgesindeki (perp_bot_calisma_mantigi.md §9) seçimin bizdeki karşılığıdır; yalnız Hyperliquid'in herkese
açık verisi kullanılır (liderlik tablosu, dolumlar, portföy geçmişi). Ücretli servis yok.

  TARAMA (günde bir)  : liderlik tablosu -> hesap aralığı, ay ve tüm zaman kârda, aylık getiri (para yatırmayla şişmesin diye
                        aylık kâr / bugünkü hesap ile sınırlı), haftalık zarar aylık kârın küçük bir payı, hacim / hesap aralığı.
                        En iyi `tara_n` aday için son `gun` günün KAPANIŞLARI (arşivdeki dolumlar): sayı aralığı, son işlem tazeliği,
                        kazanma, kâr faktörü, en iyi işlemin payı ve o çıkınca da kâr; ay içi düşüş aylık kârın sınırlı payı.
                        Geçen -> ADAY (keşif anı ve o andaki birikimli K/Z kaydedilir; izlemeye alınır, gölgesi birikir).
  GÖZLEM (6 saatte)   : yalnız KEŞİFTEN SONRAKİ sonuç. ≥ `gozlem_gun` gün, ≥ `gozlem_min_n` kapanış, kâr faktörü ≥ `gozlem_pf` ve
                        açık zarar DAHİL sonuç artıda -> listeye girer (liste `oto_maks` kişiye ulaşınca otomatik ekleme durur).
                        `bosta_gun` gün işlemsiz ya da açık zarar dahil hesabının `aday_zarar` kadarını kaybeden aday elenir.
  ÇIKARMA (6 saatte)  : listedeki cüzdanın son `cikar_gun` gündeki açık zarar dahil sonucu hesabının `cikar_zarar` kadarı ya da
                        daha fazla zarardaysa çıkarılır (kazanma oranı ≥ `yuksek_kazanma` olanda sınır `cikar_zarar_yuksek`);
                        hesabını boşaltan da çıkar. `koru` listesindekiler otomatik çıkarılmaz. Çıkarılan `yasak_gun` gün geri
                        eklenmez; liste cebindeki açık kopyaları kapatılır.

Açık zarar dahil sonuç = portföy isteğindeki PERP birikimli K/Z geçmişinin (pnlHistory) farkı. Yalnız kapanan işlemlere bakmak
zararını kapatmayan trader'ı iyi gösterir.

KAPANIŞ tanımı: bir coinde aynı dakikadaki kapatan dolumlar (Close … / yön değiştirme) tek kapanıştır; sonucu kapanan K/Z − ücret.
(Tam tur şartı aranmaz: günlerce tutup parça parça kapatan trader'ın 30 günde tam turu çok az olur.)
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

log = logging.getLogger("kaldirac.liste_secim")
META = "kal_liste_secim"
DAKIKA_MS = 60_000


def kapanislar(c, adres: str, bas_ms: int) -> list[dict]:
    """Arşiv bağlantısı c -> cüzdanın bas_ms'den sonraki kapanışları [{"t": saniye, "c": coin, "pnl": $}] (zaman sırasıyla)."""
    grup: dict[tuple, dict] = {}
    for ts, coin, pnl, ucret in c.execute(
            "SELECT ts_ms, coin, kapanan_pnl, ucret FROM hl_dolum WHERE adres=? AND ts_ms>=? AND (dir LIKE 'Close%' OR dir LIKE '%>%')"
            " AND coin NOT LIKE '@%' AND coin NOT LIKE '#%' ORDER BY ts_ms", (adres.lower(), int(bas_ms))):
        g = grup.setdefault((coin, int(ts) // DAKIKA_MS), {"t": ts / 1000.0, "c": coin, "pnl": 0.0})
        g["pnl"] += float(pnl or 0) - float(ucret or 0)
    return sorted(grup.values(), key=lambda x: x["t"])


def olcut(K: list[dict]) -> dict:
    """Kapanış listesi -> sayı, kazanma, kâr faktörü, en iyi işlemin kazançtaki payı, en iyi hariç toplam, son kapanış anı."""
    kar = [x["pnl"] for x in K if x["pnl"] > 0]
    zarar = [-x["pnl"] for x in K if x["pnl"] < 0]
    top_kar, top_zarar = sum(kar), sum(zarar)
    en_iyi = max(kar) if kar else 0.0
    return {"n": len(K), "kazanma": (len(kar) / len(K)) if K else None,
            "pf": (top_kar / top_zarar) if top_zarar > 0 else (float("inf") if top_kar > 0 else None),
            "toplam": top_kar - top_zarar, "en_iyi_pay": (en_iyi / top_kar) if top_kar > 0 else None,
            "en_iyi_haric": top_kar - top_zarar - en_iyi, "son_ts": K[-1]["t"] if K else None}


def lider_suz(rows: list[dict], C: dict) -> list[dict]:
    """Liderlik satırları -> tarama ön süzgecini geçenler, sınırlı aylık getiriye göre büyükten küçüğe."""
    out = []
    for s in rows or []:
        try:
            hesap = float(s.get("hesap") or 0)
            ay, hafta, tum = s.get("month") or {}, s.get("week") or {}, s.get("allTime") or {}
            ay_pnl, ay_vlm = float(ay.get("pnl") or 0), float(ay.get("vlm") or 0)
        except (TypeError, ValueError):
            continue
        if not (float(C["min_hesap"]) <= hesap <= float(C["maks_hesap"])) or ay_pnl <= 0 or float(tum.get("pnl") or 0) <= 0:
            continue
        getiri = min(float(ay.get("roi") or 0), ay_pnl / hesap)        # para yatırma / çekme oranı şişirir: bugünkü hesapla sınırla
        if getiri < float(C["min_ay_getiri"]):
            continue
        if float(hafta.get("pnl") or 0) < -float(C["hafta_zarar_pay"]) * ay_pnl:
            continue
        if not (float(C["min_devir"]) <= ay_vlm / hesap <= float(C["maks_devir"])):
            continue
        out.append({**s, "ay_getiri": getiri})
    out.sort(key=lambda s: -s["ay_getiri"])
    return out


def tarama_ret(o: dict, C: dict, now: float) -> str | None:
    """Kapanış ölçütleri tarama eşiklerini geçiyor mu. None = geçer; aksi halde ret nedeni."""
    if o["n"] < int(C["min_kapanis"]):
        return "az_kapanis"
    if o["n"] > int(C["maks_kapanis"]):
        return "cok_kapanis"
    if o["son_ts"] is None or now - o["son_ts"] > float(C["taze_gun"]) * 86400:
        return "bayat"
    if o["kazanma"] is None or o["kazanma"] < float(C["min_kazanma"]):
        return "kazanma"
    if o["pf"] is None or o["pf"] < float(C["min_pf"]):
        return "kar_faktoru"
    if o["en_iyi_pay"] is None or o["en_iyi_pay"] > float(C["en_iyi_pay"]) or o["en_iyi_haric"] <= 0:
        return "tek_islem"
    return None


def pnl_gecmis(pf: dict, pencere: str) -> list[tuple[float, float]]:
    """Portföy yanıtı -> [(saniye, birikimli K/Z)] (açık pozisyonların gerçekleşmemiş sonucu dahil)."""
    out = []
    for t, v in ((pf or {}).get(pencere) or {}).get("pnlHistory") or []:
        try:
            out.append((float(t) / 1000.0, float(v)))
        except (TypeError, ValueError):
            continue
    return out


def pnl_fark(hist: list[tuple[float, float]], bas_ts: float) -> float | None:
    """Geçmişin son değeri − bas_ts anındaki (ondan önceki son nokta) değer. Geçmiş bas_ts'yi kapsamıyorsa None."""
    if len(hist) < 2 or hist[0][0] > bas_ts + 86400:
        return None
    once = [v for t, v in hist if t <= bas_ts]
    return hist[-1][1] - (once[-1] if once else hist[0][1])


def pnl_dusus(hist: list[tuple[float, float]]) -> float:
    """Birikimli K/Z eğrisinin tepeden en büyük düşüşü ($)."""
    tepe, dd = None, 0.0
    for _, v in hist:
        tepe = v if tepe is None else max(tepe, v)
        dd = max(dd, tepe - v)
    return dd


def hesap_son(pf: dict) -> float | None:
    """Trader'ın hesap değeri: perp hesabı ile TOPLAM (perp + spot) hesabın büyüğü. Yalnız perp'e bakmak, parası spot / birleşik
    hesapta duran cüzdanı 'boş' gösterir (kuru koşuda 18 cüzdanın 3'ü perp 0 $ göründü)."""
    en = None
    for pencere in ("perpMonth", "month"):
        h = ((pf or {}).get(pencere) or {}).get("accountValueHistory") or []
        try:
            v = float(h[-1][1]) if h else None
        except (TypeError, ValueError, IndexError):
            v = None
        if v is not None:
            en = v if en is None else max(en, v)
    return en


class ListeSecim:
    def __init__(self, m):
        self.m = m
        d = m.db.meta(META) or {}
        self.d: dict = d if isinstance(d, dict) else {}
        self.d.setdefault("aday", {})
        self.d.setdefault("yasak", {})
        self._kilit = asyncio.Lock()

    @property
    def C(self) -> dict:
        return self.m.ayar["liste_secim"]

    def aktif(self) -> bool:
        return bool(self.C.get("aktif"))

    def liste(self) -> list[str]:
        return [str(a).strip().lower() for a in (self.m.ayar.get("lab_kaldirac.elle_izle") or ()) if str(a).strip().lower().startswith("0x")]

    def aday_kimlik(self) -> set:
        try:                                   # kadro turu ayrı iş parçacığında okur
            return set(list(self.d.get("aday") or {}))
        except RuntimeError:
            return set()

    def _yaz(self):
        self.m.db.meta_yaz(META, self.d)

    def _liste_yaz(self, yeni: list[str], neden: str):
        self.m.ayar.ayarla({"lab_kaldirac.elle_izle": yeni}, f"liste seçimi: {neden}")

    def _arsiv(self, adres: str, bas_ts: float) -> list[dict]:
        c = self.m.arsiv.thread(ro=True)
        try:
            return kapanislar(c, adres, int(bas_ts * 1000))
        finally:
            c.close()

    # ------------------------------------------------------------------ döngü
    async def tur(self):
        if not self.aktif() or self._kilit.locked():
            return
        async with self._kilit:
            now = time.time()
            if now - float(self.d.get("gozlem_ts") or 0) >= float(self.C["gozlem_saat"]) * 3600:
                await self.cikar()
                await self.gozlem()
                self.d["gozlem_ts"] = time.time()
                self._yaz()
            if now - float(self.d.get("tara_ts") or 0) >= float(self.C["tara_saat"]) * 3600:
                await self.tara()
                self.d["tara_ts"] = time.time()
                self._yaz()

    # ------------------------------------------------------------------ tarama
    async def tara(self):
        C = self.C
        yol = Path(self.m.db.yol).parent / "hl_lider.json"
        try:
            rows = json.loads(await asyncio.to_thread(yol.read_text, encoding="utf-8"))
        except (OSError, ValueError) as e:
            log.warning("liste seçimi: liderlik dosyası okunamadı (%s)", e)
            return
        now = time.time()
        self.d["yasak"] = {a: t for a, t in (self.d.get("yasak") or {}).items() if float(t) > now}
        haric = set(self.liste()) | set(self.d["aday"]) | set(self.d["yasak"])
        adaylar = [s for s in lider_suz(rows, C) if s.get("adres") and s["adres"] not in haric][: int(C["tara_n"])]
        say = {"aday": 0}
        K = self.m.kayit
        for s in adaylar:
            a = s["adres"]
            try:
                kap = await asyncio.to_thread(self._arsiv, a, now - float(C["gun"]) * 86400)
                ret = tarama_ret(olcut(kap), C, now)
                if ret == "az_kapanis":
                    # arşivde henüz dolumu yok olabilir: izlemeye alınır (dolum arşivi dolunca sonraki taramada yeniden bakılır)
                    t = next((x for x in K.liste("kaldirac") if str(x["kimlik"]).lower() == a), None)
                    if not t:
                        K.ekle("kaldirac", a, s.get("ad") or a[:10], a, "liste-aday", takip="hl")
                if ret:
                    say[ret] = say.get(ret, 0) + 1
                    continue
                pf = await self.m.hl.portfoy(a)
                ay = pnl_gecmis(pf, "perpMonth")
                tum = pnl_gecmis(pf, "perpAllTime")
                if len(ay) < 2 or not tum:
                    say["portfoy_yok"] = say.get("portfoy_yok", 0) + 1
                    continue
                ay_kar = ay[-1][1] - ay[0][1]
                if ay_kar <= 0 or pnl_dusus(ay) > float(C["dusus_pay"]) * ay_kar:
                    say["dusus"] = say.get("dusus", 0) + 1
                    continue
                t = next((x for x in K.liste("kaldirac") if str(x["kimlik"]).lower() == a), None)
                if not t:
                    K.ekle("kaldirac", a, s.get("ad") or a[:10], a, "liste-aday", takip="hl")
                elif t["durum"] == "cikarildi":
                    K.durum(t["id"], "izleniyor", "liste adayı: yeniden izlemeye alındı", olay=False)
                self.d["aday"][a] = {"ts": now, "pnl0": tum[-1][1], "hesap": float(s.get("hesap") or 0), "ad": s.get("ad")}
                say["aday"] += 1
                await asyncio.sleep(1.0)
            except Exception as e:  # noqa: BLE001
                say["hata"] = say.get("hata", 0) + 1
                log.info("liste seçimi tarama %s: %r", a[:10], e)
        self.d["son_tarama"] = {"ts": now, "liderlik": len(rows), "on_suzgec": len(adaylar), **say}
        log.info("liste seçimi tarama: %s", self.d["son_tarama"])

    # ------------------------------------------------------------------ gözlem (adaylar)
    async def gozlem(self):
        C = self.C
        now = time.time()
        for a, d in list(self.d["aday"].items()):
            try:
                pf = await self.m.hl.portfoy(a)
                tum = pnl_gecmis(pf, "perpAllTime")
                if not tum:
                    continue
                fark = tum[-1][1] - float(d["pnl0"])
                kap = await asyncio.to_thread(self._arsiv, a, float(d["ts"]))
                o = olcut(kap)
                gun = (now - float(d["ts"])) / 86400
                d.update(fark=fark, n=o["n"], pf=o["pf"], gun=gun)
                hesap = hesap_son(pf) or float(d.get("hesap") or 0)
                son = o["son_ts"] or float(d["ts"])
                if (now - son) / 86400 >= float(C["bosta_gun"]) or (hesap > 0 and fark <= -float(C["aday_zarar"]) * hesap):
                    del self.d["aday"][a]
                    self.m.db.olay("kadro", f"Liste adayı elendi · {d.get('ad') or a[:10]} · {gun:.0f} gün, sonuç {fark:+.0f} $",
                                   taraf="kaldirac", onem=1)
                    continue
                if (gun >= float(C["gozlem_gun"]) and o["n"] >= int(C["gozlem_min_n"]) and o["pf"] is not None
                        and o["pf"] >= float(C["gozlem_pf"]) and fark > 0):
                    L = self.liste()
                    if a in L or len(L) >= int(C["oto_maks"]):
                        continue
                    self._liste_yaz(L + [a], f"{a[:10]} eklendi")
                    del self.d["aday"][a]
                    self.m.db.olay("karar", f"Kaldıraç liste cebine cüzdan EKLENDİ · {d.get('ad') or a[:10]} · {gun:.0f} gün gözlem, "
                                            f"{o['n']} kapanış, kâr faktörü {o['pf']:.1f}, açık zarar dahil {fark:+.0f} $",
                                   taraf="kaldirac", onem=3)
                await asyncio.sleep(1.0)
            except Exception as e:  # noqa: BLE001
                log.info("liste seçimi gözlem %s: %r", a[:10], e)

    # ------------------------------------------------------------------ çıkarma (listedekiler)
    async def cikar(self):
        C = self.C
        now = time.time()
        koru = {str(a).strip().lower() for a in (C.get("koru") or ())}
        karne = self.d.setdefault("karne", {})
        for a in self.liste():
            try:
                pf = await self.m.hl.portfoy(a)
                ay = pnl_gecmis(pf, "perpMonth")
                fark = pnl_fark(ay, now - float(C["cikar_gun"]) * 86400)
                hesap = hesap_son(pf)
                kap = await asyncio.to_thread(self._arsiv, a, now - float(C["gun"]) * 86400)
                o = olcut(kap)
                karne[a] = {"ts": now, "fark": fark, "hesap": hesap, "n": o["n"], "kazanma": o["kazanma"], "pf": o["pf"]}
                await asyncio.sleep(1.0)
                if a in koru or fark is None or hesap is None:
                    continue
                esik = float(C["cikar_zarar_yuksek"]) if (o["kazanma"] is not None and o["kazanma"] >= float(C["yuksek_kazanma"])) \
                    else float(C["cikar_zarar"])
                bos = hesap < float(C["bos_hesap"])
                if not bos and not (hesap > 0 and fark <= -esik * hesap):
                    continue
                neden = "hesap boşaldı" if bos else f"son {float(C['cikar_gun']):g} gün açık zarar dahil {fark:+.0f} $ (hesabın %{-fark / hesap * 100:.0f}'i)"
                self._liste_yaz([x for x in self.liste() if x != a], f"{a[:10]} çıkarıldı")
                self.d["yasak"][a] = now + float(C["yasak_gun"]) * 86400
                karne.pop(a, None)
                self.m.db.olay("karar", f"Kaldıraç liste cebinden cüzdan ÇIKARILDI · {a[:10]} · {neden}", taraf="kaldirac", onem=3)
                t = next((x for x in self.m.kayit.liste("kaldirac") if str(x["kimlik"]).lower() == a), None)
                if t:
                    for p in self.m.kal_masa.acik():
                        if p["trader_id"] == t["id"] and '"cep": "liste"' in (p["durum_json"] or ""):
                            await self.m.kal_masa._kapat(p, 1.0, "liste_cikti")
            except Exception as e:  # noqa: BLE001
                log.info("liste seçimi çıkarma %s: %r", a[:10], e)
        for a in list(karne):
            if a not in set(self.liste()):
                karne.pop(a, None)

    def ozet(self) -> dict:
        return {"aktif": self.aktif(), "liste": len(self.liste()), "aday": len(self.d.get("aday") or {}),
                "yasak": len(self.d.get("yasak") or {}), "son_tarama": self.d.get("son_tarama"),
                "tara_ts": self.d.get("tara_ts"), "gozlem_ts": self.d.get("gozlem_ts")}
