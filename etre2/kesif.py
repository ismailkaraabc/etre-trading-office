"""Keşif: yeni trader bulma ve lab'a girişte geçmiş çekme (iki taraf).

Spot kaynaklar: FOMO akışı (işlem yapan her FOMO trader'ı aday havuza girer; kapasite kadro yöneticisinde),
FOMO liderlik tablosu (7g/30g; cüzdan adresleri), v1 havuzu (göçte). Geçmiş: Helius işlem geçmişi (SWAP, 1 sayfa)
-> kapanmış token turlarının getirisi (P3). Kredi bütçesi için tur başına sınırlı.
Kaldıraç kaynaklar: Hyperliquid liderlik tablosu (ayrı süreçte işlenir) -> portföy (azami düşüş) + 7 günlük dolumlar
(işlem sıklığı, tutma süresi, kaldıraç, kazanma oranı).
"""
from __future__ import annotations

import asyncio
import json
import logging
import statistics as st
import subprocess
import sys
import time
from collections import defaultdict

import httpx

from . import KOK, VERI
from .hl.api import dolum_turu, portfoy_dusus

log = logging.getLogger("kesif")


FG_HARIC = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}


def fomo_gecmis_ozet(islemler: list[dict]) -> dict:
    """FOMO /positions 'trades' -> geçmiş özeti (kapanmış, Solana, gerçek alımlı token işlemleri)."""
    from datetime import datetime
    import statistics as st

    def zaman(s):
        try:
            return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            return None
    sonuc, tutma, kar, maliyet = [], [], [], []
    for p in islemler or []:
        tok = p.get("token") or {}
        if p.get("status") != "closed" or str(p.get("chain") or "").lower() != "solana" or tok.get("address") in FG_HARIC:
            continue
        m, k = float(p.get("costBasisUsd") or 0), p.get("realizedPnlUsd")
        if m < 20 or k is None or not float(p.get("boughtAmount") or 0) or p.get("avgEntryPrice") is None:
            continue
        sonuc.append(float(k) / m)
        kar.append(float(k))
        maliyet.append(m)
        a, b = zaman(p.get("createdAt")), zaman(p.get("closedAt"))
        if a and b and b >= a:
            tutma.append((b - a) / 60)
    n = len(sonuc)
    if n < 3:
        return {"fg_n": n}
    eniyi = max(range(n), key=lambda i: kar[i])
    kirpik_m = sum(maliyet) - maliyet[eniyi]
    return {"fg_n": n, "fg_roi": sum(kar) / sum(maliyet),
            "fg_roi_kirpik": (sum(kar) - kar[eniyi]) / kirpik_m if kirpik_m > 0 else None,
            "fg_kazanma": sum(1 for x in sonuc if x > 0) / n, "fg_medyan": st.median(sonuc),
            "fg_tutma_dk": st.median(tutma) if len(tutma) >= 3 else None}


def kolscan_ayristir(html: str) -> list[dict]:
    """Kolscan sayfasına gömülü (Next.js) {"wallet_address": ...} nesneleri."""
    t = html.replace('\\"', '"')
    dec, out, i = json.JSONDecoder(), [], 0
    while (i := t.find('{"wallet_address"', i)) >= 0:
        try:
            o, i = dec.raw_decode(t, i)
        except ValueError:
            i += 17
            continue
        w = str(o.get("wallet_address") or "")
        if 32 <= len(w) <= 44:
            out.append(o)
    return out


IMLEC_META = "hl_dolum_imlec2"      # adres -> REST ile kesintisiz çekilen son an (ms)
IMLEC_PAY_MS = 10 * 60 * 1000


class Kesif:
    def __init__(self, m):
        self.m = m
        self.c = httpx.AsyncClient(timeout=30)
        self._akis_eklenen: list[float] = []
        self.say = {"akis_ekle": 0, "lider_ekle": 0, "gecmis": 0, "hl_ekle": 0, "hl_dogrula": 0}
        # 27 Kas: FOMO liderlik keşfi 17 Kas'tan beri (25 Kas'ta tek tur dışında) SESSİZCE çalışmıyordu — kredi eşiğinin altında
        # ya da boş yanıtta hiçbir iz bırakmadan dönüyordu. Artık son durum saklanır (/api/saglik -> fomo.lider) ve uyarı yazılır.
        self.lider_durum: dict = {"son_ok": None, "pencere": None, "satir": None, "atla": 0, "neden": None, "ts": None}
        self._lider_uyari_ts = 0.0

    # ------------------------------------------------------------------ spot
    def akis_trader(self, a: dict) -> dict | None:
        """FOMO alarmı -> trader (yoksa kapasite ve tutar uygunsa ekler)."""
        K = self.m.kayit
        handle = a.get("trader") or ""
        if not handle:
            return None
        t = K.adla("spot", handle)
        if t and t["durum"] != "cikarildi":
            return t
        if a.get("alertType") != "buy":
            return t
        try:
            usd = float(a.get("positionValueUsd") or a.get("usdValue") or 0)
        except (TypeError, ValueError):
            usd = 0
        if usd < 100:
            return t
        L = self.m.ayar["lab_spot"]
        n = len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        if n >= L["izle_max"] + 20:
            return t
        now = time.time()
        self._akis_eklenen = [x for x in self._akis_eklenen if now - x < L["kesif_saat"] * 3600]
        if len(self._akis_eklenen) >= L["ekle_tur"]:
            return t
        if t:
            # 24 Eki: çıkarılmış trader bulunup sessizce atlanıyordu -> büyük alım yapmaya devam ediyorsa (bekleme kuralıyla) geri
            if not K.geri_al(t, f"FOMO akışında {usd:,.0f}$ alım: yeniden izlemeye alındı"):
                return t
            self._akis_eklenen.append(now)
            self.say["akis_geri"] = self.say.get("akis_geri", 0) + 1
            return K.get(t["id"])
        self._akis_eklenen.append(now)
        self.say["akis_ekle"] += 1
        return K.ekle("spot", f"fomo:{handle.lower()}", handle, None, "fomo-akis", takip="akis")

    def _lider_atla(self, neden: str):
        """Liderlik turu yapılamadı: durum saklanır, 6 saatte bir uyarı + olay (sessiz kalmasın)."""
        now = time.time()
        d = self.lider_durum
        d.update(atla=int(d.get("atla") or 0) + 1, neden=neden, ts=now)
        if now - self._lider_uyari_ts >= 6 * 3600:
            self._lider_uyari_ts = now
            son = d.get("son_ok") or float(self.m.db.meta("kesif_fomo_son_ok", 0) or 0)
            gun = f"{(now - son) / 86400:.1f} gündür" if son else "bilinmeyen süredir"
            log.warning("FOMO liderlik keşfi yapılamıyor (%s): %s", gun, neden)
            try:
                self.m.db.olay("uyari", f"FOMO liderlik keşfi yapılamıyor ({gun}): {neden}", taraf="spot", onem=1)
            except Exception:  # noqa: BLE001
                log.debug("lider uyarı olayı yazılamadı", exc_info=True)

    async def lider(self):
        api = self.m.fomo_api
        if not self.m.ayar.get("anahtar.fomo_api_key"):
            self._lider_atla("FOMO API anahtarı yok")
            return
        esik = int(self.m.ayar.get("lab_spot.lider_min_kredi") or 0)
        if api.kredi is not None and api.kredi < esik:
            self._lider_atla(f"FOMO API kredisi {api.kredi} < {esik}")
            return
        pencere = self.m.db.meta("kesif_fomo_pencere", "7d")
        try:
            rows = await api.liderlik(pencere, 150)
        except Exception as e:  # noqa: BLE001
            self._lider_atla(f"istek hatası: {str(e)[:120]}")
            return
        if not rows:
            self._lider_atla(f"{pencere} liderliği boş döndü (biçim değişmiş olabilir)")
            return
        if not any((r.get("handle") or r.get("username") or r.get("name")) for r in rows):
            self._lider_atla(f"{pencere} liderliğinde {len(rows)} satır var ama hiçbirinde kullanıcı adı yok (alan adı değişmiş olabilir)")
            return
        self.lider_durum.update(son_ok=time.time(), pencere=pencere, satir=len(rows), neden=None, ts=time.time())
        self.m.db.meta_yaz("kesif_fomo_son_ok", time.time())
        self.m.db.meta_yaz("kesif_fomo_pencere", "30d" if pencere == "7d" else "7d")
        K = self.m.kayit
        eklenen = geri = 0
        now = time.time()
        sinir = int(self.m.ayar.get("lab_spot.lider_tur_ekle") or 60)
        for i, r in enumerate(rows):
            handle = r.get("handle") or r.get("username") or r.get("name")
            w = ((r.get("wallet") or {}).get("solana") if isinstance(r.get("wallet"), dict) else None) or \
                ((r.get("wallets") or {}).get("solana") if isinstance(r.get("wallets"), dict) else None)
            if not handle:
                continue
            # 24 Eki: liderlik bilgisi saklanır (sıra/kâr/hacim/işlem) — kapasite tahliyesinden korur, sonra analiz edilir
            bilgi = {"sira": r.get("rank") or i + 1, "pnl": r.get("pnlUsd"), "hacim": r.get("volumeUsd"),
                     "islem": r.get("trades"), "ts": now}
            t = K.adla("spot", handle)
            if t:
                if w and not t.get("cuzdan"):
                    self._cuzdan_bagla(t, w)
                    t = K.get(t["id"]) or t
                lid = dict((json.loads(t.get("param") or "{}") or {}).get("lider") or {})
                lid[pencere] = bilgi
                K.param_guncelle(t["id"], {"lider": lid})        # yarışsız birleştirme (kadro turu ayrı iş parçacığında)
                # 24 Eki hata: çıkarılmış trader burada bulunup atlanıyordu -> liderlikte kalsa da hiç geri gelmiyordu
                if t["durum"] == "cikarildi" and eklenen + geri < sinir:
                    K.durum(t["id"], "izleniyor", f"FOMO liderliğinde ({pencere} #{bilgi['sira']}): yeniden izlemeye alındı")
                    geri += 1
                continue
            if eklenen + geri >= sinir:
                continue
            t = K.ekle("spot", w or f"fomo:{handle.lower()}", handle, w, f"fomo-lider-{pencere}",
                       takip="zincir" if w else "akis")
            # ekle() kimlikle var olanı döndürebilir: param ezilmez, birleştirilir
            K.param_guncelle(t["id"], {"lider": {**((json.loads(t.get("param") or "{}") or {}).get("lider") or {}),
                                                 pencere: bilgi}})
            eklenen += 1
        self.say["lider_ekle"] += eklenen
        if eklenen or geri:
            log.info("FOMO liderlik (%s): %d yeni, %d yeniden izlemeye alındı", pencere, eklenen, geri)

    async def kolscan(self):
        """kolscan.io/leaderboard: KOL dizini + 1/7/30 gün liderlik (sayfaya gömülü JSON). Yeni cüzdanlar zincir
        izlemeli 'izleniyor' olarak eklenir; ölçümü lab yapar (KOL'lar kalabalık kopyalanır: kanıtsız odaya giremez)."""
        K, A = self.m.kayit, self.m.ayar
        try:
            r = await self.c.get("https://kolscan.io/leaderboard", headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0;"
                                 " Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}, timeout=30)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            log.warning("Kolscan: %s", e)
            return
        satirlar = kolscan_ayristir(r.text)
        if not satirlar:
            log.warning("Kolscan: sayfada cüzdan bulunamadı (biçim değişmiş olabilir)")
            return
        # öncelik: liderlikte kârlı olanlar (kâr toplamı), sonra dizin
        kar: dict[str, float] = {}
        for s in satirlar:
            if s.get("timeframe") and float(s.get("profit") or 0) > 0:
                kar[s["wallet_address"]] = kar.get(s["wallet_address"], 0) + float(s["profit"])
        ad = {s["wallet_address"]: s.get("name") for s in satirlar}
        sira = sorted(ad, key=lambda w: -kar.get(w, 0))
        n = len(K.liste("spot", ("izleniyor", "aday", "oda", "deneme", "elendi")))
        bos = max(0, int(A.get("lab_spot.izle_max")) + 20 - n)
        eklenen = 0
        for w in sira:
            if eklenen >= min(bos, int(A.get("kolscan.tur_ekle"))):
                break
            var = K.cuzdanla(w)
            if var:
                # 24 Eki: çıkarılmış ama Kolscan liderliğinde kârlı -> (bekleme kuralıyla) yeniden izlemeye
                if kar.get(w, 0) > 0 and K.geri_al(var, f"Kolscan liderliğinde kârlı ({kar[w]:,.0f}$): yeniden izlemeye alındı"):
                    eklenen += 1
                continue
            isim = (ad.get(w) or w[:6]).strip()[:40]
            K.ekle("spot", w, f"{isim}·ks", w, "kolscan", takip="zincir")
            eklenen += 1
        self.say["kolscan_ekle"] = self.say.get("kolscan_ekle", 0) + eklenen
        log.info("Kolscan: %d cüzdan (%d liderlikte kârlı), %d yeni izleme", len(ad), len(kar), eklenen)

    async def fomo_gecmis(self):
        """FOMO handle'ı olan spot trader'ların kapanmış işlem geçmişi (250 kredi) -> puan bileşenleri (yalnız puan)."""
        A, api, K = self.m.ayar, self.m.fomo_api, self.m.kayit
        if not A.get("fomo_gecmis.acik") or not api.anahtarlar():
            return
        if api.kredi is not None and api.kredi < float(A.get("fomo_gecmis.min_kredi")):
            return
        now, taze = time.time(), float(A.get("fomo_gecmis.tazele_gun")) * 86400
        lst = []
        for t in K.liste("spot", ("aday", "oda", "deneme", "izleniyor")):
            ad = t.get("ad") or ""
            if not ad or ad.endswith("·ks") or "…" in ad or not (str(t.get("kaynak") or "").startswith(("fomo", "v1"))
                                                     or str(t.get("kimlik") or "").startswith("fomo:")):
                continue
            prm = json.loads(t.get("param") or "{}")
            if now - float(prm.get("fg_ts") or 0) < taze:
                continue
            lst.append(t)
        lst.sort(key=lambda t: ({"aday": 0, "oda": 1, "deneme": 1}.get(t["durum"], 2), -(t.get("puan") or 0)))
        for t in lst[: int(A.get("fomo_gecmis.tur"))]:
            if api.kredi is not None and api.kredi < float(A.get("fomo_gecmis.min_kredi")):
                break              # 28 Kas: kredi tur içinde eşiğin altına indiyse kalan istekler atılmaz
            try:
                j = await api.get(f"/v2/users/{t['ad']}/positions")
            except Exception as e:  # noqa: BLE001
                log.info("FOMO geçmiş %s: %s", t["ad"], str(e)[:80])
                if "404" in str(e):
                    K.param_guncelle(t["id"], {"fg_ts": now})
                if "'402 " in str(e) or "'401 " in str(e):
                    break          # 27 Kas: kredi bitti / anahtar geçersiz (FomoApi uyarıyı yazar); kalan trader'lar boşa denenmez
                if any(k in str(e) for k in ("502", "503", "504")):
                    # 4 Kas: FOMO /users geçmişi 3 Kas 16:00'dan beri 503; tur 20 isteği 3,5 sn arayla boşa deniyordu
                    # (günde 563 hata, 71 tur × ~96 sn). Servis yoksa tur biter, 20 dk sonra yeniden denenir.
                    log.info("FOMO geçmiş: servis yanıt vermiyor (%s), tur bitirildi", str(e)[:40])
                    break
                continue
            oz = fomo_gecmis_ozet((j or {}).get("trades") or [])
            K.param_guncelle(t["id"], {**oz, "fg_ts": now})     # 24 Eki: yalnız fg_* alanları (puan/param ezilmez)
            self.say["fomo_gecmis"] = self.say.get("fomo_gecmis", 0) + 1
            await asyncio.sleep(3.5)                       # ücretsiz anahtar: dakikada 20 istek

    async def cuzdan_coz(self, n: int = 2):
        """Cüzdanı bilinmeyen en iyi spot adayları için FOMO kullanıcı sorgusu (2.500 kredi; turda en çok n)."""
        api = self.m.fomo_api
        if not self.m.ayar.get("anahtar.fomo_api_key") or (api.kredi is not None and api.kredi < 60000):
            return
        lst = [t for t in self.m.kayit.liste("spot", ("aday", "izleniyor")) if not t.get("cuzdan") and t.get("ad")
               and not json.loads(t.get("param") or "{}").get("cuzdan_yok")]
        lst.sort(key=lambda t: -(t.get("puan") or 0))
        for t in lst[:n]:
            if (t.get("puan") or 0) < float(self.m.ayar.get("lab_spot.esik_min")):
                break
            if api.kredi is not None and api.kredi < 60000:
                break              # 28 Kas: ilk istek krediyi öğretti ve eşiğin altında -> ikinci 2.500 kredi harcanmaz
            try:
                u = await api.kullanici(t["ad"])
                w = ((u or {}).get("wallets") or {}).get("solana") or ""
            except Exception as e:  # noqa: BLE001
                log.info("FOMO kullanıcı sorgusu %s: %s", t["ad"], e)
                continue
            if w and len(w) >= 32 and not w.startswith("0x") and self._cuzdan_bagla(t, w):
                log.info("cüzdan bulundu: %s -> %s…", t["ad"], w[:6])
            else:
                # 27 Kas (denetim): daha önce yanlış diye çözülmüş cüzdan yine dönünce bağlama sessizce reddediliyor, 'cuzdan_yok'
                # yazılmadığı için aynı trader her tur 2.500 kredi yakıp kuyruğun başını tutuyordu
                self.m.kayit.param_guncelle(t["id"], {"cuzdan_yok": time.time()})

    def _cuzdan_bagla(self, t: dict, w: str, kanit: bool = False):
        # 6 Kas: yanlış diye çözülmüş cüzdan FOMO profilinden 6 saatte bir geri geliyordu (CT003 3 kez); yalnız imza kanıtı geri bağlar
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        if not kanit and any(g.get("cuzdan") == w for g in prm.get("cuzdan_coz_gecmis") or []):
            return False
        try:
            # 24 Eki: çağıranın elindeki (eski olabilecek) param kopyası yazılmaz; yalnız cuzdan_ts birleştirilir
            self.m.kayit.param_guncelle(t["id"], {"cuzdan_ts": time.time()})
        except Exception:  # noqa: BLE001
            pass
        try:
            self.m.db.x("UPDATE trader SET cuzdan=?, kimlik=? WHERE id=?", (w, w, t["id"]))
        except Exception:  # noqa: BLE001  (kimlik çakışırsa yalnız cüzdan)
            self.m.db.x("UPDATE trader SET cuzdan=? WHERE id=?", (w, t["id"]))
        self.m.kayit.yenile_tek(t["id"])
        return True

    async def gecmisler(self, n: int = 4):
        """Geçmişi çekilmemiş, cüzdanı bilinen spot trader'lar (önce aday/oda) -> P3 gecmis_roi."""
        key = _helius_key(self.m.ayar.get("anahtar.helius_rpc") or "")
        if not key:
            return
        # 28 Eki: yalnız aday/oda/deneme (izlenen binlerce cüzdan Helius kotasını yiyordu; puan zaten sonucu öngörmüyor)
        hata_ts = self._gecmis_hata = getattr(self, "_gecmis_hata", {})
        simdi = time.time()
        ts = [t for t in self.m.kayit.liste("spot", ("aday", "oda", "deneme"))
              if t.get("cuzdan") and "gecmis_ts" not in json.loads(t.get("param") or "{}")
              and simdi - hata_ts.get(t["id"], 0) > 6 * 3600]
        ts.sort(key=lambda t: {"oda": 0, "deneme": 0, "aday": 1}.get(t["durum"], 2))
        for t in ts[:n]:
            roi, adet = await self._helius_gecmis(t["cuzdan"], key)
            if adet < 0:            # 27 Kas (denetim): HTTP hatası "çekildi" diye damgalanıp bir daha denenmiyordu
                self.say["gecmis_hata"] = self.say.get("gecmis_hata", 0) + 1
                hata_ts[t["id"]] = simdi      # 28 Kas: 6 saat sonra yeniden (kalıcı hata veren cüzdan sıranın başını tutmasın)
                continue
            self.m.kayit.param_guncelle(t["id"], {"gecmis_roi": roi, "gecmis_n": adet, "gecmis_ts": time.time()})
            self.say["gecmis"] += 1
            await asyncio.sleep(1.0)

    async def _helius_gecmis(self, w: str, key: str) -> tuple[float | None, int]:
        try:
            helius_say(self.m.db, "gecmis")
            r = await self.c.get(f"https://api.helius.xyz/v0/addresses/{w}/transactions",
                                 params={"api-key": key, "type": "SWAP", "limit": 100})
            if r.status_code != 200:
                return None, -1
            txs = r.json() or []
        except (httpx.HTTPError, ValueError):
            return None, -1
        giren, cikan = defaultdict(float), defaultdict(float)
        for tx in txs:
            sw = ((tx.get("events") or {}).get("swap")) or {}
            ni = (sw.get("nativeInput") or {})
            no = (sw.get("nativeOutput") or {})
            for o in sw.get("tokenOutputs") or []:
                if ni.get("account") == w and o.get("mint"):
                    giren[o["mint"]] += int(ni.get("amount") or 0) / 1e9
            for i in sw.get("tokenInputs") or []:
                if no.get("account") == w and i.get("mint"):
                    cikan[i["mint"]] += int(no.get("amount") or 0) / 1e9
        turlar = [(giren[m], cikan[m]) for m in giren if m in cikan and giren[m] > 0]
        if len(turlar) < 3:
            return None, len(turlar)
        top_in = sum(a for a, _ in turlar)
        return (sum(b for _, b in turlar) - top_in) / top_in, len(turlar)

    # ------------------------------------------------------------------ kaldıraç
    async def hl_lider(self):
        cikti = VERI / "hl_lider.json"
        py = sys.executable
        mh = float(self.m.ayar.get("lab_kaldirac.min_hesap_usd"))

        def calistir():
            return subprocess.run([py, "-X", "utf8", "-m", "etre2.hl.lider", str(cikti), str(mh)], cwd=str(KOK),
                                  capture_output=True, text=True, timeout=300,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            r = await asyncio.to_thread(calistir)
        except Exception as e:  # noqa: BLE001
            log.warning("HL liderlik süreci: %s", e)
            return
        if r.returncode != 0 or not cikti.exists():
            son = [x for x in (r.stderr or "").strip().splitlines() if x.strip()]
            log.warning("HL liderlik süreci hata (3 denemede): %s", son[-1][:200] if son else f"çıkış kodu {r.returncode}")
            return
        rows = json.loads(cikti.read_text(encoding="utf-8"))
        if len(rows) < 100:          # 27 Kas (denetim): API biçimi değişirse süreç [] yazıp 0 ile çıkıyor, iz INFO'da kalıyordu
            log.warning("HL liderlik: yalnız %d satır geldi (beklenen ~1500; biçim değişmiş olabilir)", len(rows))
        K = self.m.kayit
        # 24 Eki: kimlik eşlemesi TÜM durumlar üzerinden (önceki liste yalnız aktifleri içeriyordu: çıkarılmış trader hiç
        # bulunmuyor, ekle() bekleme no-op'u "yeni" sayılıp 60'lık kota boşa gidiyordu; günlükte hep "0 yeniden")
        hepsi = {x["kimlik"]: x for x in K.liste("kaldirac")}
        aktif = sum(1 for x in hepsi.values() if x["durum"] in ("izleniyor", "aday", "oda", "deneme", "elendi"))
        bos = int(self.m.ayar.get("lab_kaldirac.izle_max")) + 20 - aktif
        eklenen = geri = 0
        for sira, s in enumerate(rows):
            t = hepsi.get(s["adres"]) or K.adla("kaldirac", s["adres"])
            prm_ek = {"ay_roi": (s.get("month") or {}).get("roi"), "hafta_roi": (s.get("week") or {}).get("roi"),
                      "hesap": s.get("hesap"), "devir": s.get("devir"), "lider_ts": time.time(), "lider_sira": sira + 1}
            if t:
                K.param_guncelle(t["id"], prm_ek)
                # ilk 150'deki çıkarılmış trader yeniden izlemeye (kapasite çıkarmasında 3 gün bekleme kuralıyla)
                if (t["durum"] == "cikarildi" and sira < 150 and geri < 30 and
                        K.geri_al(t, f"HL liderliğinde (#{sira + 1}): yeniden izlemeye alındı")):
                    geri += 1
                continue
            if eklenen >= max(0, min(bos, 60)):
                continue
            t = K.ekle("kaldirac", s["adres"], s.get("ad") or s["adres"][:10], s["adres"], "hl-lider", takip="hl")
            K.param_guncelle(t["id"], prm_ek)
            eklenen += 1
        self.say["hl_ekle"] += eklenen
        log.info("HL liderlik: %d satır, %d yeni izleme, %d yeniden", len(rows), eklenen, geri)

    async def hl_dogrula(self, n: int = 15):
        """Doğrulanmamış (ya da 24 sa eski) kaldıraç trader'larının portföy + 7 günlük dolum özeti."""
        hl = self.m.hl
        izl = self.m.kayit.liste("kaldirac", ("izleniyor", "aday", "oda", "deneme"))
        now = time.time()
        sira = [t for t in izl if now - json.loads(t.get("param") or "{}").get("dogrula_ts", 0) > 86400]
        sira.sort(key=lambda t: {"oda": 0, "deneme": 0, "aday": 1}.get(t["durum"], 2))
        hata = 0
        for t in sira[:n]:
            a = t["kimlik"]
            prm = json.loads(t.get("param") or "{}")
            once = dict(prm)
            try:
                pf = await hl.portfoy(a)
                dl = await hl.dolumlar(a, int((now - 7 * 86400) * 1000))
            except Exception as e:  # noqa: BLE001
                # 27 Kas (denetim): hata iz bırakmıyordu; başarısız trader sıranın başında kalıp turu sürekli boşa çevirebilir
                hata += 1
                self.say["hl_dogrula_hata"] = self.say.get("hl_dogrula_hata", 0) + 1
                if hata == len(sira[:n]):
                    log.warning("HL doğrulama: turdaki %d trader'ın hepsi hata verdi (son: %s)", hata, str(e)[:120])
                continue
            prm["dusus"] = portfoy_dusus(pf, "month")
            try:                                   # uzun dönem: haftadan haftaya tutarlılık (aynı portföy, ek istek yok)
                self.m.uzun.kal_isle(t, pf, prm)
            except Exception:  # noqa: BLE001
                log.debug("uzun kal_isle", exc_info=True)
            kap = [float(f.get("closedPnl") or 0) for f in dl if dolum_turu(f)[0] == "close"]
            prm["kazanma"] = (sum(1 for x in kap if x > 0) / len(kap)) if len(kap) >= 5 else None
            acilis = [f for f in dl if dolum_turu(f)[0] in ("open", "flip")]
            prm["islem_gunluk"] = len({(f.get("coin"), int(f.get("time", 0)) // 60000) for f in acilis}) / 7.0
            prm["tutma_dk"] = _tutma(dl)
            try:
                st_ = await hl.durum(a)
                from .hl.api import hesap_degeri, pozisyonlar
                poz = pozisyonlar(st_)
                hv = hesap_degeri(st_)
                try:                           # birleşik hesap: teminat USDC spot tarafında durabilir
                    sp = await hl.info({"type": "spotClearinghouseState", "user": a})
                    hv += sum(float(b.get("total") or 0) for b in (sp or {}).get("balances") or []
                              if b.get("coin") in ("USDC", "USDT0", "USDH"))
                except Exception:  # noqa: BLE001
                    pass
                if hv > max(10.0, float(prm.get("hesap") or 0) * 0.05):
                    prm["hesap"] = hv
                if poz:
                    prm["ort_kaldirac"] = st.mean(p["kaldirac"] for p in poz.values())
            except Exception:  # noqa: BLE001
                pass
            prm["dogrula_ts"] = now
            self.m.kayit.param_fark_yaz(t["id"], once, prm)     # 24 Eki: yalnız değişenler (bekleme boyunca kadro yazmış olabilir)
            self.say["hl_dogrula"] += 1
            self.m.arsiv_hl_dolum(a, dl)        # 10 Kas: hepsi (önceden yalnız son 200 dolum: seçim puanı delikli veriden)

    async def hl_dolum_guncelle(self, n: int = 3, sayfa: int = 3):
        """10 Kas: seçimli kopya (kaldirac/secim.py) trader'ı arşivdeki dolumlardan puanlıyor; canlı beslemesi günde bir, tek
        sayfa, son 200 dolumdu (800 trader'ın 132'sinde 14 günde sıfır dolum, medyan bayatlık 25 sa). Her turda en bayat n
        trader'ın dolumları SON ARŞİVLENEN dolumdan itibaren (yoksa secim_gun önce) sayfalanır ve hepsi yazılır.
        Öncelik: ana masada açık pozisyonu olan + o an seçili trader'lar (1 saatte bir), sonra en uzun süredir güncellenmeyen."""
        if not self.m.ayar.get("kaldirac.secim_ana"):
            return
        now = time.time()
        if not hasattr(self, "_dolum_son"):
            # 27 Kas (denetim): sıra yalnız bellekteydi; her yeniden başlatmada sıfırlanıp hep listenin başındakiler güncelleniyordu.
            # Açılışta kayıtlı REST imlecinden tohumlanır (en uzun süredir çekilmeyen önce).
            self._dolum_son = {a: float(v) / 1000 for a, v in (self.m.db.meta(IMLEC_META, {}) or {}).items()}
        son = self._dolum_son
        izl = [t["kimlik"].lower() for t in self.m.kayit.liste("kaldirac", ("izleniyor", "aday", "oda", "deneme")) if t.get("kimlik")]
        if not izl:
            return
        onc = set(getattr(self.m.kal_secim, "secilen", ()) or ())
        for p in self.m.db.q("SELECT DISTINCT trader_id FROM pozisyon WHERE taraf='kaldirac' AND defter='ana' AND durum='acik'"
                             " AND trader_id<>0"):
            t = self.m.kayit.get(p["trader_id"])
            if t and t.get("kimlik"):
                onc.add(t["kimlik"].lower())
        acil = sorted((a for a in izl if a in onc and now - son.get(a, 0) > 3600), key=lambda a: son.get(a, 0))
        sira = acil + sorted((a for a in izl if a not in acil), key=lambda a: son.get(a, 0))
        gun = float(self.m.ayar.get("kaldirac.secim_gun") or 14)
        taban = int((now - gun * 86400) * 1000)
        # 27 Kas (denetim): başlangıç noktası arşivdeki MAX(ts_ms) idi. Arşive başka yollar da yazıyor (canlı WS dolumları, hl_dogrula'nın
        # son 7 günü) -> MAX ileri sıçrayınca aradaki dolumlar (yeni trader'da 14–7 gün arası; WS'e alınmadan önceki açılış dolumu) bir
        # daha istenmiyordu; delikteki açılış yüzünden tur "ortasından yakalanmış" sayılıp düşüyordu (786 trader'ın 258'inde arşiv < 14 g).
        # Artık adres başına REST İMLECİ tutulur (meta 'hl_dolum_imlec': bu yolla KESİNTİSİZ çekilen son an). İmleci olmayan trader
        # pencerenin başından yeniden çekilir (INSERT OR IGNORE: yinelenen dolum yazılmaz).
        # 28 Kas (bağımsız denetim): (1) seçim açılışı GERI_GUN gün geriye arıyor ama imleçsiz trader yalnız pencere başından çekiliyordu
        # (799 trader'ın 295'inde arşiv ≤ 15 gün) -> taban = pencere + GERI_GUN; anahtar 'hl_dolum_imlec2' (eski imleçler 14 günle
        # kurulmuştu, herkes bir kez daha geriden çekilir). (2) imleç IMLEC_PAY_MS geride tutulur: arşiv yazımı arka kuyrukta (kilitte
        # düşebilir), yerel saat / HL dizin gecikmesi -> örtüşen dilim yeniden istenir (INSERT OR IGNORE, bedava).
        from .kaldirac.secim import GERI_GUN
        taban = int((now - (gun + GERI_GUN) * 86400) * 1000)
        imlec = self._dolum_imlec = getattr(self, "_dolum_imlec", None) or dict(self.m.db.meta(IMLEC_META, {}) or {})
        hata, son_hata = 0, ""
        for a in sira[:n]:
            son[a] = now
            try:
                bas = max(taban, int(imlec.get(a) or 0) + 1)
                istek_ms = int(time.time() * 1000) - IMLEC_PAY_MS
                tam = False
                for _ in range(sayfa):
                    dl = await self.m.hl.dolumlar(a, bas)
                    if not dl:
                        tam = True
                        break
                    self.m.arsiv_hl_dolum(a, dl)
                    self.say["hl_dolum"] = self.say.get("hl_dolum", 0) + len(dl)
                    en_son = max(int(f.get("time") or 0) for f in dl)
                    if len(dl) < 2000:
                        tam = True
                        break
                    # sayfa doldu: aynı milisaniyedeki kalan dolumlar atlanmasın diye imleç en son ANIN bir öncesinde kalır
                    bas = en_son
                    imlec[a] = en_son - 1
                if tam:
                    imlec[a] = istek_ms          # bu ana kadar kesintisiz
            except Exception as e:  # noqa: BLE001
                hata += 1
                son_hata = str(e)[:120]
                self.say["hl_dolum_hata"] = self.say.get("hl_dolum_hata", 0) + 1
                log.debug("hl_dolum_guncelle %s", a[:10], exc_info=True)
        if hata and hata == len(sira[:n]):
            log.warning("HL dolum güncelleme: turdaki %d trader'ın hepsi hata verdi (son: %s)", hata, son_hata)
        izl_set = set(izl)
        for a in [x for x in imlec if x not in izl_set]:      # izlenmeyen adresin imleci tutulmaz (geri gelirse baştan çekilir)
            del imlec[a]
        self.m.db.meta_yaz(IMLEC_META, imlec)

    async def kapat(self):
        await self.c.aclose()


def _tutma(dl: list[dict]) -> float | None:
    """Coin bazında açılış -> tam kapanış süreleri (dk) medyanı."""
    acik: dict[str, float] = {}
    sureler = []
    for f in sorted(dl, key=lambda f: f.get("time", 0)):
        e, _ = dolum_turu(f)
        c = f.get("coin")
        try:
            sonra = float(f.get("startPosition") or 0) + (float(f.get("sz") or 0) * (1 if f.get("side") == "B" else -1))
        except (TypeError, ValueError):
            continue
        if e in ("open", "flip") and c not in acik:
            acik[c] = f.get("time", 0)
        elif e == "close" and c in acik and abs(sonra) < 1e-9:
            sureler.append((f.get("time", 0) - acik.pop(c)) / 60000)
    return st.median(sureler) if len(sureler) >= 3 else None


def helius_say(db, modul: str, n: int = 1):
    """28 Eki: Helius gelişmiş API (ayrıştırılmış işlem; çağrı başı ~100 kredi) kullanımı, gün ve modül başı
    (meta helius_say:YYYY-MM-DD -> {modül: çağrı}). Ücretsiz kota birkaç günde bitiyordu; hangi modülün yediği görünsün."""
    if not n:
        return
    try:
        k = "helius_say:" + time.strftime("%Y-%m-%d")
        d = db.meta(k) or {}
        d[modul] = int(d.get(modul, 0)) + int(n)
        db.meta_yaz(k, d)
    except Exception:  # noqa: BLE001
        log.debug("helius sayaç", exc_info=True)


def _helius_key(url: str) -> str | None:
    from urllib.parse import parse_qs, urlparse
    try:
        return (parse_qs(urlparse(url).query).get("api-key") or [None])[0]
    except Exception:  # noqa: BLE001
        return None
