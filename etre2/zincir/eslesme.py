"""Cüzdan eşleştirme (FOMO kredisi harcamadan): FOMO akışı bir trader'ın alım/satımını bildirdiği anda, o tokenda
o saniyelerde zincirde aynı yönde işlem yapan cüzdanlar toplanır; farklı tokenlarda tekrar tekrar çıkan cüzdan
trader'ın cüzdanıdır.

Neden canlı: yoğun tokenlarda 1000 imza ~10 dakikayı kapsar; geçmiş alıma geri dönmek pahalı. Alarm gelir gelmez
(akış ~15–20 sn gecikmeli) imza listesinin ilk sayfası pencereyi içerir.
Ölçüm (21 Eki, cüzdanı bilinen trader'lar): zincirdeki işlem FOMO zamanından 1–3 sn uzakta → pencere ±PENCERE sn.

Karar: bir cüzdan en az KARAR_N farklı tokendaki alarmda görünmeli ve ikinci en sık adaydan açıkça fazla olmalı
(güven 'cift'); YA DA alarm tutarı (positionValueUsd) ile zincirdeki kotasyon tutarı TUTAR_PAY içinde tutan tek cüzdan
(güven 'tutar', tek alarm yeter). Başka trader'a bağlı cüzdan atlanır. Kanıt trader.param['cuzdan_aday'/'cuzdan_tutar'].
Doğrulama (22 Eki): bağlandıktan sonra akışın bildirdiği işlem zincirde (bağlı cüzdanda) görünmezse sayılır; art arda
DOGRULA_KACIRMA kez ve hiç doğrulanmamışsa cüzdan çözülür (yanlış cüzdan kopyalanmasın). Geriye dönük tarama (`geriye`)
az alarm üreten trader'ların son günlerdeki alarmlarını da inceler.
Maliyet: alarm başına 1–4 imza sorgusu + 1 Helius işlem çözümleme isteği; saatlik bütçe `eslesme.saatlik`."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict

from . import FOMO_ROLE

import httpx

log = logging.getLogger("eslesme")

WSOL = "So11111111111111111111111111111111111111112"
STABIL = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
PENCERE = 4.0          # sn: FOMO zamanı ± (ölçülen fark 1–3 sn)
KARAR_N = 2            # en az bu kadar farklı tokenda görünmeli
MAKS_TX = 100          # pencerede çözülecek en çok işlem (yoğun token)
TUTAR_PAY = 0.12       # alarm tutarı ile zincirdeki kotasyon tutarı bu paydan yakınsa "tutar eşleşti" (tek alarm yeter)
TUTAR_MIN_USD = 20.0   # bundan küçük alarm tutarıyla tutar eşleşmesi aranmaz (toz)
DOGRULA_KACIRMA = {"tutar": 3, "cift": 4, "diger": 4}   # akışın bildirdiği işlemi zincirde art arda bu kadar görmezsek cüzdan çözülür
HELIUS_TX = "https://api.helius.xyz/v0/addresses/{adres}/transactions"
ORTAK_TRADER = 3       # bu kadar başka trader'ın penceresinde de görünen cüzdan bağlanmaz (bot / ortak yönlendirici)
PUMP_BEKLE_SN = 75     # 3 Kas: pump akışı ~30 sn geride; alarm anından bu kadar sonra pencereye bakılır


def islemciler(txs: list[dict], mint: str, yon: str, sol_usd: float) -> dict[str, float]:
    """Çözülmüş işlemler -> {cüzdan: kotasyon değişimi (SOL)}; yon 'buy': token +, kotasyon −; 'sell' tersi."""
    out: dict[str, float] = {}
    for tx in txs:
        tok, q = defaultdict(float), defaultdict(float)
        for a in tx.get("accountData") or []:
            q[a.get("account")] += (a.get("nativeBalanceChange") or 0) / 1e9
            for b in a.get("tokenBalanceChanges") or []:
                u, ra = b.get("userAccount"), b.get("rawTokenAmount") or {}
                try:
                    v = int(ra.get("tokenAmount") or 0) / 10 ** int(ra.get("decimals") or 0)
                except (TypeError, ValueError):
                    continue
                if b.get("mint") == mint:
                    tok[u] += v
                elif b.get("mint") == WSOL:
                    q[u] += v
                elif b.get("mint") in STABIL:
                    q[u] += v / (sol_usd or 1)
        for u, v in tok.items():
            if not u or u == mint:
                continue
            if (yon == "buy" and v > 0 and q.get(u, 0) < -0.001) or (yon == "sell" and v < 0 and q.get(u, 0) > 0.001):
                out[u] = q[u]
    return out


def tutar_eslesen(ws: dict[str, float], usd: float | None, sol_usd: float, pay: float = TUTAR_PAY) -> list[str]:
    """Penceredeki cüzdanlardan kotasyon tutarı (|SOL| × SOL$) alarm tutarına pay içinde yakın olanlar."""
    if not usd or usd < TUTAR_MIN_USD or not sol_usd:
        return []
    return [w for w, q in ws.items() if abs(abs(q) * sol_usd - usd) / usd <= pay]


def helius_tokenlar(txs: list[dict]) -> set[str]:
    """Helius adres işlem listesinden dokunulan mint'ler (bakiye değişimi ya da transfer)."""
    out: set[str] = set()
    for tx in txs or []:
        for a in tx.get("accountData") or []:
            for b in a.get("tokenBalanceChanges") or []:
                if b.get("mint"):
                    out.add(b["mint"])
        for tt in tx.get("tokenTransfers") or []:
            if tt.get("mint"):
                out.add(tt["mint"])
    return out


def devredilebilir(x: dict) -> bool:
    """Cüzdanı bir FOMO trader'ına devredilebilecek kayıt: pump akışının otomatik eklediği ve kadroda olmayan."""
    return (x.get("kaynak") == "pump-akis") and x.get("durum") not in ("aday", "oda", "deneme")


def karar(kanit: dict, baska: set[str], tutar: dict | None = None) -> tuple[str, str] | None:
    """kanit: {cüzdan: [tokenlar]}, tutar: {cüzdan: tek-eşleşen alarm sayısı} -> (cüzdan, güven) ya da None.
    güven 'cift': en az KARAR_N farklı tokenda görüldü ve ikinciden açıkça fazla;
    güven 'tutar': yalnız bir cüzdan tutar eşleşmesi taşıyor (tek alarm yeter; sonra akışla doğrulanır)."""
    say = sorted(((len(set(t)), w) for w, t in kanit.items() if w not in baska), reverse=True)
    if say and say[0][0] >= KARAR_N and not (len(say) > 1 and say[1][0] >= say[0][0]):
        return say[0][1], "cift"
    tek = [w for w, n in (tutar or {}).items() if n >= 1 and w not in baska]
    if len(tek) == 1:
        return tek[0], "tutar"                            # iki farklı cüzdan tutar eşleştiyse çelişki: bekle
    return None


class CuzdanEslesme:
    def __init__(self, m):
        self.m = m
        self.c = httpx.AsyncClient(timeout=25)
        self._saat: list[float] = []
        self._calisan = 0
        self._imza_son: dict[int, float] = {}
        self.say = {"alarm": 0, "incelenen": 0, "bulunan": 0, "pencere_yok": 0, "butce": 0, "tutar": 0, "geriye": 0,
                    "cozuldu": 0, "pump_incelenen": 0, "pump_bos": 0}

    def ayar(self, k, v):
        return self.m.ayar.get(f"eslesme.{k}", v)

    def buyuk(self) -> set:
        """Son 7 günde ≥spot.kopya_min_usd alım yapmış trader kimlikleri (kadro önbelleği; 10 dk)."""
        now = time.time()
        o = getattr(self, "_buyuk", None)
        if o and now - o[0] < 600:
            return o[1]
        try:
            ids = set(self.m.kadro["spot"]._buyuk_alicilar(now, doldur=False))
        except Exception:  # noqa: BLE001
            ids = set()
        self._buyuk = (now, ids)
        return ids

    def uygun(self, t: dict | None) -> bool:
        """Eşleştirme aranacak trader: cüzdansız spot; aday/oda/deneme her zaman; izlenen ise puanı min_puan'ı
        geçen YA DA lab gölgesi iyi olan (≥2 gölge, ortalama > 0). 22 Eki: eski kural (yalnız puan ≥ 50) 285 cüzdansızın
        278'ini hiç incelemiyordu; lab iyi trader'ı buluyor ama cüzdansız odaya giremiyordu."""
        if not t or t.get("cuzdan") or not self.ayar("acik", True) or t["taraf"] != "spot":
            return False
        if t["durum"] in ("aday", "oda", "deneme"):
            return True
        if t["durum"] != "izleniyor":
            return False
        if t["id"] in self.buyuk():                    # 2 Kas: büyük alıcı (havuz kopyasının kaynağı) her zaman
            return True
        if (t.get("puan") or 0) >= float(self.ayar("min_puan", 45)):
            return True
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        return int(prm.get("_n") or 0) >= 2 and float(prm.get("_ort") or 0) > 0

    def _kural_adayi(self, t: dict | None, usd: float | None) -> bool:
        """4 Kas: alımın KENDİSİ ana masa kural adayıysa (≥ eslesme.kural_usd, varsayılan en küçük ek bant 1000$) trader'ın
        puanına bakılmaz. 3 Kas ölçümü: 24 saatte 174 kural adayı FOMO alımı 'geç sinyal' diye atlandı (153'ü cüzdansız
        119 trader'dan); 22:44–01:00 arasında 42 cüzdansız trader 58 büyük alım yaptı, puan medyanı 40 < 45 eşiği ->
        eşleştirici bakmadı. Cüzdan bağlanınca aynı alımlar zincirden 1–3 sn'de gelir.
        4 Kas akşam: kullanıcı 3 Kas sistemine döndü -> eslesme.kural_adayi false (bugün 2 giriş, net −0,059 SOL)."""
        if (not t or t.get("cuzdan") or not self.ayar("acik", True) or not self.ayar("kural_adayi", True)
                or t["taraf"] != "spot"):
            return False
        if t["durum"] not in ("izleniyor", "aday", "oda", "deneme"):
            return False
        return bool(usd) and float(usd) >= float(self.ayar("kural_usd", 1000))

    def _butce(self) -> bool:
        now = time.time()
        self._saat = [x for x in self._saat if now - x < 3600]
        if len(self._saat) >= int(self.ayar("saatlik", 240)) or self._calisan >= 4:
            self.say["butce"] += 1
            return False
        self._saat.append(now)
        return True

    def akis(self, a: dict, t: dict | None, usd: float | None = None):
        """motor._akis çağırır: cüzdanı bilinmeyen trader'ın alım/satımı -> canlı inceleme. usd: BU alımın tutarı (motor
        birikimli positionValueUsd'den artışı hesaplar); verilmezse alarmdaki değer."""
        if not self.uygun(t) and not self._kural_adayi(t, usd):
            return
        if a.get("txHash") and str(a.get("chain")).lower() == "solana":
            # 5 Kas: alarm başına değil trader başına 10 dk'da bir (bağlanınca akışın yeniden gönderdiği 10 bin alarm RPC'yi boğmasın)
            if time.time() - self._imza_son.get(t["id"], 0) >= 600:
                self._imza_son[t["id"]] = time.time()
                asyncio.get_running_loop().create_task(self._imzadan(t["id"], a["txHash"], a["tokenAddress"]))
            return
        ts = (a.get("ts") or time.time() * 1000) / 1000
        if usd is None and a.get("alertType") == "buy":
            try:
                usd = float(a.get("positionValueUsd") or a.get("usdValue") or 0) or None
            except (TypeError, ValueError):
                usd = None
        asyncio.get_running_loop().create_task(self._akis_incele(t["id"], a["tokenAddress"], a["alertType"], ts, usd))

    async def _akis_incele(self, tid: int, mint: str, yon: str, ts: float, usd: float | None):
        """3 Kas: önce pump akışının kendi penceresi (ücretsiz, kotasız: pump.fun + PumpSwap tokenları); orada kimse
        yoksa (başka DEX / pencere dışı) eski yol: Helius, saatlik bütçeyle (ücretsiz kota saatte ~4 alarm taşıyor)."""
        try:
            # 4 Kas: yalnız pump.fun / PumpSwap tokenı ('pump' sonekli mint; kural adayı alarmların %34'ü) pump penceresini
            # bekler. Diğerleri 75 sn boşuna bekliyor, sonra Helius yolunda imza sayfaları daha geriye inmek zorunda kalıyordu.
            if mint.endswith("pump") and await self._pump_incele(tid, mint, yon, ts, usd):
                return
        except Exception as e:  # noqa: BLE001
            log.info("pump eşleştirme %s: %s", mint[:6], e)
        if not self._butce():
            return
        self.say["alarm"] += 1
        if self.say["alarm"] % 25 == 0:
            log.info("eşleştirme sayaçları: %s", self.say)
        await self._incele(tid, mint, yon, ts, usd)

    async def _pump_incele(self, tid: int, mint: str, yon: str, ts: float, usd: float | None) -> bool:
        pa = getattr(self.m, "pump_akis", None)
        if pa is None or not self.ayar("pump_pencere", True):
            return False
        await asyncio.sleep(max(0.0, ts + PUMP_BEKLE_SN - time.time()))
        t = self.m.kayit.get(tid)
        if not t or t.get("cuzdan"):
            return True
        ws = await pa.pencere(mint, yon == "buy", ts, PENCERE, usd, self.m.fiyat.sol_usd_hizli() or 0.0)
        self.say["pump_incelenen"] += 1
        if not ws:
            self.say["pump_bos"] += 1
        if self.say["pump_incelenen"] % 10 == 1:           # boş pencereler de sayılır (yol çalışıyor mu görünsün)
            log.info("pump penceresiyle eşleştirme: %d alarm incelendi, %d boş (Helius'a düştü), toplam bulunan %d",
                     self.say["pump_incelenen"], self.say["pump_bos"], self.say["bulunan"])
        if not ws:
            return False
        self._kanit_yaz(tid, mint, ws, usd)
        return True

    async def _incele(self, tid: int, mint: str, yon: str, ts: float, usd: float | None = None) -> bool:
        """Bir alarmı zincirde inceler, kanıtı yazar. Döner: pencere bulundu mu."""
        self._calisan += 1
        try:
            await asyncio.sleep(max(0.0, ts + PENCERE + 6 - time.time()))   # pencere kapansın
            ws = await self.pencere(mint, yon, ts)
            if ws is None:
                self.say["pencere_yok"] += 1
                return False
            self.say["incelenen"] += 1
            self._kanit_yaz(tid, mint, ws, usd)
            return True
        except Exception as e:  # noqa: BLE001
            log.info("eşleştirme %s: %s", mint[:6], e)
            return False
        finally:
            self._calisan -= 1

    async def geriye(self):
        """Geriye dönük tarama (2 saatte bir): uygun cüzdansız trader'ların son `geriye_gun` günlük akış alarmları
        (en çok `geriye_alarm`) incelenir; günde 1–2 alarm üreten trader canlı yolda haftalarca beklerdi. Yoğun tokenda
        pencereye inilemezse (4 sayfa) atlanır. Turda `geriye_tur` trader; biri 48 saatte bir yeniden ele alınır."""
        if not self.ayar("acik", True):
            return
        K = self.m.kayit
        now = time.time()
        adaylar = []
        for t in K.liste("spot", ("aday", "izleniyor", "oda", "deneme")):
            if not self.uygun(t):
                continue
            prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
            if now - float(prm.get("eslesme_geriye_ts") or 0) < 48 * 3600:
                continue
            kalite = float(prm.get("_ort") or 0) * int(prm.get("_n") or 0)
            adaylar.append((t["id"] not in self.buyuk(), t["durum"] != "aday", -kalite, -(t.get("puan") or 0), t["id"]))
        adaylar.sort()
        for *_, tid in adaylar[: int(self.ayar("geriye_tur", 6))]:
            t = K.get(tid)
            if not t or t.get("cuzdan"):
                continue
            K.param_guncelle(tid, {"eslesme_geriye_ts": now})
            sinyaller = self.m.db.q("SELECT ts, yon, varlik, usd FROM sinyal WHERE trader_id=? AND taraf='spot' AND"
                                    " kaynak='akis' AND ts>=? ORDER BY ts DESC LIMIT ?",
                                    (tid, now - float(self.ayar("geriye_gun", 3)) * 86400, int(self.ayar("geriye_alarm", 8))))
            n_ok = 0
            for s in sinyaller:
                if not self._butce():
                    return
                self.say["geriye"] += 1
                if await self._incele(tid, s["varlik"], s["yon"], s["ts"], s["usd"] if s["yon"] == "buy" else None):
                    n_ok += 1
                t = K.get(tid)
                if not t or t.get("cuzdan"):
                    break
            log.info("geriye eşleştirme %s: %d alarm, %d pencere bulundu, cüzdan %s", t.get("ad") if t else tid,
                     len(sinyaller), n_ok, "BAĞLANDI" if t and t.get("cuzdan") else "yok")

    def dogrulanmis(self, t: dict) -> bool:
        """Cüzdan zincirde doğrulandı mı (kaynağı ne olursa olsun): cuzdan_dogrula.gordu ≥ 1, ya da trader'ın bu cüzdandan
        yakalanmış zincir sinyali var (v1 / Kolscan cüzdanları böyle doğrulanır; bulununca gordu yazılır)."""
        if not t or not t.get("cuzdan"):
            return False
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        d = prm.get("cuzdan_dogrula") or {}
        # 6 Kas: alarm imzasının imzacısı zincir kanıtı; "son 100 işlem" denetimi yoğun cüzdanda tokenı kaçırıp yanlış çözüyordu
        if int(d.get("gordu") or 0) >= 1 or (prm.get("cuzdan_kaynak") or {}).get("yontem") == "fomo-txhash":
            return True
        n = self.m.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND taraf='spot' AND kaynak LIKE 'zincir%'"
                          " AND ts>=?", (t["id"], float(prm.get("cuzdan_ts") or 0)), 0) or 0
        if n:
            self.m.kayit.param_guncelle(t["id"], {"cuzdan_dogrula": {"kacirma": 0, "gordu": int(n), "yol": "zincir-sinyal"}})
            return True
        return False

    def dogrula(self, t: dict | None, gordu: bool):
        """Her kaynaktan cüzdan için (22 Eki): akışın bildirdiği işlem izlenen cüzdanda göründü mü? Art arda
        DOGRULA_KACIRMA kez görünmez ve hiç doğrulanmamışsa cüzdan yanlıştır -> çözülür (trader cüzdansız kalır,
        kopyalanmaz, eşleştirme gerçek cüzdanı arar). FOMO'nun verdiği cüzdanların bir kısmı işlem cüzdanı değil
        (copypros: 7 günde 1 swap, alarm tokenlarının 0'ı)."""
        if not t or not t.get("cuzdan"):
            return
        prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
        kay = prm.get("cuzdan_kaynak") if isinstance(prm.get("cuzdan_kaynak"), dict) else {}
        d = prm.get("cuzdan_dogrula") or {"kacirma": 0, "gordu": 0}
        if gordu:
            d["gordu"] = int(d.get("gordu") or 0) + 1
            d["kacirma"] = 0
        else:
            d["kacirma"] = int(d.get("kacirma") or 0) + 1
        prm["cuzdan_dogrula"] = d
        esik = DOGRULA_KACIRMA.get(kay.get("guven") or "diger", 4)
        if d["kacirma"] >= esik and int(d.get("gordu") or 0) == 0 and not self.dogrulanmis({**t, "param": json.dumps(prm)}):
            self._coz(t, prm, f"akışın bildirdiği {d['kacirma']} işlem zincirde görünmedi, hiç doğrulanmadı")
            return
        self.m.kayit.param_guncelle(t["id"], {"cuzdan_dogrula": d})

    async def toplu_dogrula(self):
        """6 saatte bir (ilk açılışta 90 sn): cüzdanı bilinen ama hiç doğrulanmamış spot trader'lar için Helius adres
        işlem listesi (son 100): trader'ın son 7 gündeki alarm tokenlarından en az biri o cüzdanda görünüyorsa
        doğrulanır; hiçbiri görünmüyorsa (ve ≥3 alarm varsa) cüzdan çözülür. Turda en çok `toplu_n`; biri 3 günde bir."""
        if not self.ayar("acik", True):
            return
        from ..kesif import _helius_key
        key = _helius_key(self.m.ayar.get("anahtar.helius_rpc") or "")
        if not key:
            return
        K = self.m.kayit
        now = time.time()
        sira = {"oda": 0, "deneme": 0, "aday": 1, "izleniyor": 2}
        adaylar = []
        for t in K.liste("spot", ("oda", "deneme", "aday", "izleniyor")):
            if not t.get("cuzdan"):
                continue
            prm = json.loads(t.get("param") or "{}") if t.get("param") else {}
            if int((prm.get("cuzdan_dogrula") or {}).get("gordu") or 0) >= 1:
                continue
            if now - float(prm.get("cuzdan_helius_ts") or 0) < 3 * 86400:
                continue
            n_alarm = self.m.db.val("SELECT COUNT(*) FROM sinyal WHERE trader_id=? AND taraf='spot' AND kaynak='akis'"
                                    " AND ts>=?", (t["id"], now - 7 * 86400), 0) or 0
            if n_alarm < 3:
                continue                                  # akış kanıtı yok: karar verilemez
            adaylar.append((sira.get(t["durum"], 3), -(t.get("puan") or 0), t["id"]))
        adaylar.sort()
        say = {"bak": 0, "dogru": 0, "coz": 0, "hata": 0}
        for _, _, tid in adaylar[: int(self.ayar("toplu_n", 40))]:
            t = K.get(tid)
            if not t or not t.get("cuzdan"):
                continue
            if self.dogrulanmis(t):                      # zincir sinyali zaten var (v1/Kolscan)
                say["dogru"] += 1
                continue
            prm = json.loads(t.get("param") or "{}")
            prm["cuzdan_helius_ts"] = now
            try:
                from ..kesif import helius_say
                helius_say(self.m.db, "dogrula")
                r = await self.c.get(HELIUS_TX.format(adres=t["cuzdan"]), params={"api-key": key, "limit": 100})
                txs = r.json() if r.status_code == 200 else None
            except Exception as e:  # noqa: BLE001
                log.info("Helius adres işlemleri %s: %s", t.get("ad"), e)
                txs = None
            if not isinstance(txs, list):
                say["hata"] += 1
                K.param_guncelle(tid, {"cuzdan_helius_ts": now})
                continue
            say["bak"] += 1
            tokenlar = {r["varlik"] for r in self.m.db.q("SELECT DISTINCT varlik FROM sinyal WHERE trader_id=? AND"
                                                           " taraf='spot' AND ts>=?", (tid, now - 7 * 86400))}
            ortak = tokenlar & helius_tokenlar(txs)
            if ortak:
                K.param_guncelle(tid, {"cuzdan_helius_ts": now,
                                       "cuzdan_dogrula": {"kacirma": 0, "gordu": len(ortak), "yol": "helius"}})
                say["dogru"] += 1
            else:
                self._coz(t, prm, f"Helius: son {len(txs)} işlemde 7 günlük {len(tokenlar)} alarm tokenının hiçbiri yok")
                say["coz"] += 1
        if say["bak"] or say["dogru"]:
            log.info("toplu cüzdan doğrulama: %d bakıldı, %d doğrulandı, %d çözüldü, %d hata", say["bak"], say["dogru"],
                     say["coz"], say["hata"])
            self.m.db.olay("sistem", f"Cüzdan doğrulama turu: {say['bak']} cüzdana bakıldı, {say['dogru']} doğrulandı, "
                           f"{say['coz']} çözüldü", taraf="spot", onem=1)

    def _coz(self, t: dict, prm: dict, neden: str):
        K = self.m.kayit
        w = t["cuzdan"]
        gecmis = prm.get("cuzdan_coz_gecmis") or []
        gecmis.append({"cuzdan": w, "ts": time.time(), "neden": neden, "kaynak": prm.get("cuzdan_kaynak")})
        yeni_kimlik = f"fomo:{(t.get('ad') or '').lower()}" if t.get("ad") else t["kimlik"]
        try:
            self.m.db.x("UPDATE trader SET cuzdan=NULL, kimlik=? WHERE id=?", (yeni_kimlik, t["id"]))
        except Exception:  # noqa: BLE001  (kimlik çakışması)
            self.m.db.x("UPDATE trader SET cuzdan=NULL WHERE id=?", (t["id"],))
        K.yenile_tek(t["id"])
        # eşleştirme ve geriye tarama hemen yeniden başlasın (bu alanlar silinir); 24 Eki: param_yaz yerine yalnız
        # değişen alanlar — kadro turu (ayrı iş parçacığı) aynı anda puan/param yazıyorsa ezilmesin
        K.param_guncelle(t["id"], {"cuzdan_coz_gecmis": gecmis[-5:]},
                         sil=("cuzdan_kaynak", "cuzdan_dogrula", "cuzdan_aday", "cuzdan_tutar", "cuzdan_aday_n",
                              "cuzdan_yok", "cuzdan_helius_ts", "eslesme_geriye_ts"))
        if t["durum"] in ("oda", "deneme"):
            K.durum(t["id"], "aday", f"cüzdan eşleşmesi çözüldü ({neden}); cüzdansız kopyalanmaz")
        self.say["cozuldu"] += 1
        log.warning("cüzdan ÇÖZÜLDÜ: %s -x- %s… (%s)", t.get("ad"), w[:6], neden)
        self.m.db.olay("uyari", f"{t.get('ad')}: zincirden eşleşen cüzdan ({w[:6]}…) yanlış çıktı, çözüldü — {neden}",
                       taraf="spot", kim=str(t["id"]), onem=2)

    async def _imzadan(self, tid: int, imza: str, mint: str):
        """Alarm txHash taşıyorsa: işlemin imzacısı o mint'i takas ettiyse cüzdan odur (tek kanıt yeterli)."""
        from .ayristir import trader_takas
        try:
            tx = await self.m.rpc.tx(imza)
            keys = ((tx or {}).get("transaction") or {}).get("message", {}).get("accountKeys") or []
            # 5 Kas: ilk imzacı FOMO aktarıcısı (ücreti o öder), trader ikincisi; önceden keys[0] alındığı için hiç bağlanmıyordu
            imzaci = next((k["pubkey"] for k in keys if isinstance(k, dict) and k.get("signer") and k.get("pubkey") != FOMO_ROLE), None)
            if not imzaci:
                return
            p = trader_takas(tx, imzaci)
            if not p or p.get("mint") != mint:
                return
            t = self.m.kayit.get(tid)
            if not t or t.get("cuzdan") or not self._devret(imzaci, tid):
                return
            self.m.kayit.param_guncelle(tid, {"cuzdan_kaynak": {"yontem": "fomo-txhash", "ts": time.time(), "imza": imza}})
            self.m.kesif._cuzdan_bagla(t, imzaci, kanit=True)
            self.say["bulunan"] += 1
            log.info("cüzdan txHash'ten: %s -> %s…", t.get("ad"), imzaci[:6])
        except Exception as e:  # noqa: BLE001
            log.info("txHash eşleştirme %s: %s", imza[:8], e)

    async def pencere(self, mint: str, yon: str, ts: float) -> dict[str, float] | None:
        """mint'te ts ± PENCERE içinde yon yönünde işlem yapan cüzdanlar (None: pencere imza sayfasında yok)."""
        from ..kesif import _helius_key
        key = _helius_key(self.m.ayar.get("anahtar.helius_rpc") or "")
        sigs, once = [], None
        for _ in range(4):                                 # çok yoğun tokenda 1000 imza birkaç saniye eder: 4 sayfaya kadar
            p = {"limit": 1000}
            if once:
                p["before"] = once
            sayfa = await self.m.helius.call("getSignaturesForAddress", [mint, p]) or []
            if not sayfa:
                break
            sigs += sayfa
            once = sayfa[-1]["signature"]
            if (sayfa[-1].get("blockTime") or 0) <= ts - PENCERE or len(sayfa) < 1000:
                break
        if not sigs or ((sigs[-1].get("blockTime") or 0) > ts - PENCERE and len(sigs) % 1000 == 0):
            return None                                    # pencereye kadar inilemedi (aşırı yoğun / eski)
        sec = [x for x in sigs if not x.get("err") and abs((x.get("blockTime") or 0) - ts) <= PENCERE]
        sec.sort(key=lambda x: abs((x.get("blockTime") or 0) - ts))
        if not sec:
            return {}
        from ..kesif import helius_say
        helius_say(self.m.db, "eslesme")
        r = await self.c.post(f"https://api.helius.xyz/v0/transactions?api-key={key}",
                              json={"transactions": [x["signature"] for x in sec[:MAKS_TX]]})
        txs = r.json() if r.status_code == 200 else []
        return islemciler(txs if isinstance(txs, list) else [], mint, yon, self.m.fiyat.sol_usd_hizli() or 150.0)

    def _kanit_yaz(self, tid: int, mint: str, ws: dict[str, float], usd: float | None = None):
        K = self.m.kayit
        t = K.get(tid)
        if not t or t.get("cuzdan"):
            return
        prm = json.loads(t.get("param") or "{}")
        kanit = prm.get("cuzdan_aday") or {}
        for w in ws:
            lst = kanit.setdefault(w, [])
            if mint not in lst:
                lst.append(mint)
        if len(kanit) > 400:                               # tek görülenleri buda (yoğun tokenlarda kalabalık)
            kanit = {w: v for w, v in kanit.items() if len(v) > 1} or kanit
        prm["cuzdan_aday"] = kanit
        prm["cuzdan_aday_n"] = int(prm.get("cuzdan_aday_n") or 0) + 1
        tutar = prm.get("cuzdan_tutar") or {}
        es = tutar_eslesen(ws, usd, self.m.fiyat.sol_usd_hizli() or 0.0)
        if len(es) == 1:                                    # pencerede tutarı tutan tek cüzdan
            tutar[es[0]] = int(tutar.get(es[0]) or 0) + 1
            self.say["tutar"] += 1
        prm["cuzdan_tutar"] = tutar
        # 24 Kas (Neon denetimi, doğrulandı): pump akışının kendiliğinden eklediği (çoğu çıkarılmış ~17 bin) cüzdan kayıtları da
        # 'başkasının cüzdanı' sayılıp FOMO trader'ına bağlanmayı kalıcı engelliyordu. Devredilebilir kayıtlar engel değildir.
        baska = {x.get("cuzdan") for x in K.liste("spot") if x.get("cuzdan") and x["id"] != tid and not devredilebilir(x)}
        baska |= {g.get("cuzdan") for g in (prm.get("cuzdan_coz_gecmis") or []) if g.get("cuzdan")}   # çözülen yeniden bağlanmaz
        k = karar(kanit, baska, tutar)
        if k and self._ortak_cuzdan(k[0], tid):
            # 24 Eki: başka trader'ların alarm pencerelerinde de sık görünen cüzdan bot / ortak yönlendirici olabilir
            # (keskin nişancı botu her yeni tokenı aynı saniyede alır) -> bağlanmaz, kanıttan çıkarılır
            log.info("eşleştirme: %s… %d+ başka trader'ın penceresinde de var (bot şüphesi), bağlanmadı", k[0][:6],
                     ORTAK_TRADER)
            kanit.pop(k[0], None)
            tutar.pop(k[0], None)
            k = None
        if k:
            w, guven = k
            tokenlar = kanit.get(w) or [mint]
            K.param_guncelle(tid, {"cuzdan_kaynak": {"yontem": "zincir-eslesme", "guven": guven, "ts": time.time(),
                                                     "token": tokenlar, "alarm": prm["cuzdan_aday_n"],
                                                     "tutar": int(tutar.get(w) or 0)},
                                   "cuzdan_dogrula": {"kacirma": 0, "gordu": 0}, "cuzdan_aday_n": prm["cuzdan_aday_n"]},
                             sil=("cuzdan_aday", "cuzdan_tutar"))
            if not self._devret(w, tid):
                return
            self.m.kesif._cuzdan_bagla(t, w)
            self.say["bulunan"] += 1
            n = len(set(tokenlar))
            aciklama = f"{n} farklı tokenda" if guven == "cift" else f"tutar eşleşti ({usd:,.0f}$), {n} tokenda"
            log.info("cüzdan eşleşti: %s -> %s… (%s)", t.get("ad"), w[:6], aciklama)
            self.m.db.olay("sistem", f"{t.get('ad')}: cüzdanı zincirden eşleşti ({w[:6]}…, {aciklama}); akışla doğrulanacak",
                           taraf="spot", kim=str(tid), onem=1)
            return
        K.param_guncelle(tid, {"cuzdan_aday": kanit, "cuzdan_aday_n": prm["cuzdan_aday_n"], "cuzdan_tutar": tutar})

    def _devret(self, w: str, tid: int) -> bool:
        """w başka bir kayda bağlıysa: pump akışının otomatik eklediği, kadroda (aday / oda / deneme) olmayan kayıt ise cüzdan o
        kayıttan alınır (kayıt 'cikarildi' olur; geçmiş gölgeleri eski kimlikte kalır) ve True döner. Gerçek bir başka trader'a
        aitse False (bağlanmaz)."""
        x = self.m.kayit.cuzdanla(w)
        if not x or x["id"] == tid:
            return True
        if not devredilebilir(x):
            return False
        try:
            if x["durum"] != "cikarildi":
                self.m.kayit.durum(x["id"], "cikarildi", f"cüzdan FOMO trader'ına (#{tid}) devredildi", olay=False)
            self.m.db.x("UPDATE trader SET cuzdan=NULL WHERE id=?", (x["id"],))
            self.m.kayit.yenile_tek(x["id"])
            self.say["devir"] = self.say.get("devir", 0) + 1
            log.info("cüzdan devri: %s… pump-akış kaydı #%d -> trader #%d", w[:6], x["id"], tid)
            return True
        except Exception:  # noqa: BLE001
            log.exception("cüzdan devri")
            return False

    def _ortak_cuzdan(self, w: str, tid: int) -> bool:
        """w, ORTAK_TRADER ya da daha çok BAŞKA trader'ın eşleştirme kanıtında (cuzdan_aday) görünüyor mu."""
        n = 0
        for x in self.m.kayit.liste("spot"):
            if x["id"] == tid or x.get("cuzdan") or not x.get("param") or w not in x["param"]:
                continue
            try:
                if w in (json.loads(x["param"]).get("cuzdan_aday") or {}):
                    n += 1
            except (TypeError, ValueError):
                continue
            if n >= ORTAK_TRADER:
                return True
        return False

    async def kapat(self):
        await self.c.aclose()
