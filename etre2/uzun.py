"""UZUN DÖNEM KEŞİF — kalıcı kazanan trader'ı bulmak (21 Ekim 2026).

Neden: 21 Eki ölçümü — mevcut aday havuzunda (FOMO liderlik/akış) geçmiş gölge sonucu bir sonrakini tahmin etmiyor
(yarı-yarıya korelasyon −0,25; ilk yarıda kârlı 7 trader'ın 0'ı ikinci yarıda kârlı). Kopya yöntemimiz sağlam
(trader −%4 iken biz +%1,9) → sorun BULMAK. Burada aday, kısa pencere yerine HAFTADAN HAFTAYA tutarlılıkla seçilir.

Spot (Solana):
  * Kaynaklar: izlediğimiz cüzdanlar + GeckoTerminal öne çıkan havuzlarının alıcıları (FOMO dışı av sahası).
  * Geçmiş: Helius RPC getSignaturesForAddress (ucuz; rpc2 ücretsiz planı arşiv vermiyor) ile hafta sınırları bulunur; her hafta için o haftanın sonundan
    geriye Helius işlem geçmişinden 1 sayfa (≤100 swap) alınır → hafta ÖRNEĞİ (aktif cüzdanda haftanın bir kısmı).
  * Swap çözümleme: accountData net bakiye değişimi (yönlendiriciden bağımsız; events.swap boş gelebiliyor).
    Kotasyon = SOL + WSOL + USDC/USDT (SOL karşılığı). Tek tokenlı swaplar; token→token atlanır.
  * Tur: token başına alımlar/satışlar; elde tutulanın %2'sine inince tur kapanır. Fazla satış (önceden tutulan)
    yalnız eldeki miktar kadar sayılır (v1 hayalet kâr dersi). Pencerenin dışına taşan turlar sayılmaz.
Kaldıraç (Hyperliquid): portfolio allTime pnlHistory (haftalık nokta) → haftalık getiri = ΔPnL / hafta başı hesap.

ÖNCEDEN SABİTLENMİŞ ÖLÇÜTLER (değiştirmek = yeni sürüm adı; eski sonuçlar eski sürümle raporlanır):
  SPOT_KRITER, KAL_KRITER: aday 'tutarlı' sayılır mı.
  DEGER_KRITER: lab'da kohort başarılı sayılır mı (para kararı bu rapora bağlı; tek başına para açmaz).
Kohortlar (trader.param): kohort='uzun' (ölçütü geçti, izlemeye alındı) · 'uzun_kontrol' (aynı kaynaktan, ölçütü
GEÇEMEYEN rastgele cüzdan — kuralın mı kaynağın mı işe yaradığını ayırmak için) · kohort_ts.
Rapor: `python -m etre2.uzun rapor` · geriye dönük deneme: `python -m etre2.uzun geriye`.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import random
import statistics as st
import time
from collections import defaultdict

import httpx

log = logging.getLogger("uzun")

SURUM = "uzun-v1 · 2026-10-21"
SPOT_KRITER = {"hafta": 6, "min_tur_hafta": 4, "min_hafta": 4, "pozitif_oran": 0.75, "min_tutma_dk": 3.0,
               "maks_token_gun": 60.0, "min_tur_sol": 0.05}
# 27 Kas (kullanıcı: "kaliteli trader bulmayı çözmeliyiz"; "Evet, kur") — uzun-v2. v1 sonucu: 1247 cüzdandan 11'i geçti (%0,9); retlerin
# ~1100'ü "ölçülebilir hafta < 4": v1 her haftada ≥4 KAPANMIŞ tur istiyor ve turları hafta İÇİNDE kuruyordu (bir haftada alıp sonraki
# hafta satan tur hiç sayılmıyordu) -> az işlem yapan / günlerce tutan trader yapısal olarak geçemiyordu. v2: turlar 6 haftanın TAMAMI
# üzerinden kurulur (haftayı aşan tur sayılır, kapandığı haftaya yazılır); haftalık tur şartı yerine toplam tur + etkin hafta;
# alım büyüklüğü şartı eklendi (v1 geçenlerin alımları < 500 $: kural büyüklüğünde sinyal üretmiyorlardı).
SURUM_V2 = "uzun-v2 · 2026-11-27"
SPOT_KRITER_V2 = {"v": 2, "hafta": 6, "min_tur": 10, "min_hafta": 3, "pozitif_oran": 0.6, "min_tutma_dk": 30.0,
                  "maks_token_gun": 60.0, "min_tur_sol": 0.05, "min_medyan_sol": 5.0}
KAL_KRITER = {"hafta": 12, "min_hafta": 6, "pozitif_oran": 0.70, "en_kotu_hafta": -0.20}
DEGER_KRITER = {"min_gun": 5, "min_golge": 150, "min_trader": 8, "gun_oran": 0.60}
WSOL = "So11111111111111111111111111111111111111112"
STABIL = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
GT_API = "https://api.geckoterminal.com/api/v2/networks/solana"
GT_GAP = 5.0
GT_YOKSAY = {"AgmLJBMDCqWynYnQiPCuj9ewsNNsBJXyzoUhD9LJzN51"}       # FOMO aktarıcısı
HAFTA = 7 * 86400


# ======================================================================= spot: çözümleme (saf fonksiyonlar)
def tx_hareket(tx: dict, w: str, sol_usd: float) -> tuple[str, float, float, float] | None:
    """Helius işlem -> (mint, token değişimi, kotasyon değişimi SOL, ts). Tek token + kotasyon değilse None."""
    q, tok = 0.0, defaultdict(float)
    for a in tx.get("accountData") or []:
        if a.get("account") == w:
            q += (a.get("nativeBalanceChange") or 0) / 1e9
        for b in a.get("tokenBalanceChanges") or []:
            if b.get("userAccount") != w:
                continue
            ra = b.get("rawTokenAmount") or {}
            try:
                v = int(ra.get("tokenAmount") or 0) / 10 ** int(ra.get("decimals") or 0)
            except (TypeError, ValueError):
                continue
            m = b.get("mint")
            if m == WSOL:
                q += v
            elif m in STABIL:
                q += v / (sol_usd or 1)
            elif m:
                tok[m] += v
    tok = {m: v for m, v in tok.items() if abs(v) > 0}
    if len(tok) != 1:
        return None
    (m, v), = tok.items()
    if (v > 0) == (q > 0) or abs(q) < 1e-6:          # alım: token +, kotasyon −; satış tersi
        return None
    return m, v, q, float(tx.get("timestamp") or 0)


def turlar(hareket: list[tuple[str, float, float, float]], min_sol: float = 0.05) -> list[dict]:
    """Hareketler (zaman sırası önemsiz) -> kapanmış turlar [{mint, maliyet, gelen, sonuc, bas, bit}]."""
    out, acik = [], {}
    for m, v, q, ts in sorted(hareket, key=lambda h: h[3]):
        s = acik.get(m)
        if v > 0:                                          # alım
            if s is None:
                s = acik[m] = {"tok": 0.0, "tepe": 0.0, "maliyet": 0.0, "gelen": 0.0, "bas": ts}
            s["tok"] += v
            s["tepe"] = max(s["tepe"], s["tok"])
            s["maliyet"] += -q
        else:                                              # satış
            if s is None or s["tok"] <= 0:
                continue                                    # önceden tutulan / pencere dışı alım: sayılmaz
            sat = min(-v, s["tok"])
            s["gelen"] += q * sat / (-v)
            s["tok"] -= sat
            if s["tok"] <= s["tepe"] * 0.02:
                if s["maliyet"] >= min_sol:
                    out.append({"mint": m, "maliyet": s["maliyet"], "gelen": s["gelen"],
                                "sonuc": s["gelen"] / s["maliyet"] - 1, "bas": s["bas"], "bit": ts})
                del acik[m]
    return out


def spot_metrik(haftalar: list[dict], K: dict = SPOT_KRITER) -> dict:
    """haftalar: [{hafta, turlar[], token_gun}] -> özet + 'gecti'."""
    tum = [t for h in haftalar for t in h["turlar"]]
    hs = []
    for h in haftalar:
        tl = h["turlar"]
        if len(tl) >= K["min_tur_hafta"]:
            mal = sum(t["maliyet"] for t in tl)
            hs.append((sum(t["gelen"] for t in tl) - mal) / mal)
    out = {"surum": SURUM, "tur": len(tum), "hafta_n": len(hs), "hafta_getiri": [round(x, 4) for x in hs]}
    if tum:
        mal, gel = sum(t["maliyet"] for t in tum), sum(t["gelen"] for t in tum)
        en = max(tum, key=lambda t: t["gelen"] - t["maliyet"])
        mal2, gel2 = mal - en["maliyet"], gel - en["gelen"]
        out.update(roi=(gel - mal) / mal, ex_best=(gel2 - mal2) / mal2 if mal2 > 0 else None,
                   tutma_dk=st.median((t["bit"] - t["bas"]) / 60 for t in tum),
                   kazanma=sum(t["sonuc"] > 0 for t in tum) / len(tum))
    tg = [h["token_gun"] for h in haftalar if h.get("token_gun") is not None]
    out["token_gun"] = max(tg) if tg else None
    out["pozitif_oran"] = (sum(x > 0 for x in hs) / len(hs)) if hs else None
    out["medyan_hafta"] = st.median(hs) if hs else None
    neden = []
    if len(hs) < K["min_hafta"]:
        neden.append(f"ölçülebilir hafta {len(hs)} < {K['min_hafta']}")
    if out["pozitif_oran"] is not None and out["pozitif_oran"] < K["pozitif_oran"]:
        neden.append(f"kârlı hafta oranı %{out['pozitif_oran']*100:.0f}")
    if out.get("ex_best") is None or out["ex_best"] <= 0:
        neden.append("en iyi işlem hariç kâr yok")
    if out.get("tutma_dk") is not None and out["tutma_dk"] < K["min_tutma_dk"]:
        neden.append(f"medyan tutma {out['tutma_dk']:.1f} dk (kopyalanamaz)")
    if out["token_gun"] is not None and out["token_gun"] > K["maks_token_gun"]:
        neden.append(f"günde {out['token_gun']:.0f} token (bot)")
    out["gecti"] = not neden
    out["neden"] = "; ".join(neden) or "tutarlı"
    return out


def spot_metrik_v2(haftalar: list[dict], son_ts: float, K: dict = SPOT_KRITER_V2) -> dict:
    """uzun-v2: haftalar [{hafta, har[], token_gun}] -> özet + 'gecti'. Turlar bütün pencerenin hareketlerinden kurulur."""
    har = [h for w in haftalar for h in (w.get("har") or [])]
    tum = turlar(har, K["min_tur_sol"])
    hf: dict = defaultdict(list)
    for t in tum:
        hf[int((son_ts - t["bit"]) // HAFTA)].append(t)
    hs = []
    for k in sorted(hf):
        mal = sum(t["maliyet"] for t in hf[k])
        hs.append((sum(t["gelen"] for t in hf[k]) - mal) / mal)
    out = {"surum": SURUM_V2, "tur": len(tum), "hafta_n": len(hs), "hafta_getiri": [round(x, 4) for x in hs]}
    if tum:
        mal, gel = sum(t["maliyet"] for t in tum), sum(t["gelen"] for t in tum)
        en = max(tum, key=lambda t: t["gelen"] - t["maliyet"])
        mal2, gel2 = mal - en["maliyet"], gel - en["gelen"]
        out.update(roi=(gel - mal) / mal, ex_best=(gel2 - mal2) / mal2 if mal2 > 0 else None,
                   tutma_dk=st.median((t["bit"] - t["bas"]) / 60 for t in tum),
                   kazanma=sum(t["sonuc"] > 0 for t in tum) / len(tum),
                   medyan_sol=st.median(t["maliyet"] for t in tum))
    tg = [h["token_gun"] for h in haftalar if h.get("token_gun") is not None]
    out["token_gun"] = max(tg) if tg else None
    out["pozitif_oran"] = (sum(x > 0 for x in hs) / len(hs)) if hs else None
    out["medyan_hafta"] = st.median(hs) if hs else None
    neden = []
    doygun = sum(1 for h in haftalar if h.get("doygun"))
    out["doygun_hafta"] = doygun
    if doygun:
        neden.append(f"örnekleme yetersiz ({doygun} haftada okuma sınırından çok işlem)")
    if len(tum) < K["min_tur"]:
        neden.append(f"kapanmış tur {len(tum)} < {K['min_tur']}")
    if len(hs) < K["min_hafta"]:
        neden.append(f"etkin hafta {len(hs)} < {K['min_hafta']}")
    if out["pozitif_oran"] is not None and out["pozitif_oran"] < K["pozitif_oran"]:
        neden.append(f"kârlı hafta oranı %{out['pozitif_oran']*100:.0f}")
    if out.get("ex_best") is None or out["ex_best"] <= 0:
        neden.append("en iyi işlem hariç kâr yok")
    if out.get("tutma_dk") is not None and out["tutma_dk"] < K["min_tutma_dk"]:
        neden.append(f"medyan tutma {out['tutma_dk']:.1f} dk (kopyalanamaz)")
    if out.get("medyan_sol") is not None and out["medyan_sol"] < K["min_medyan_sol"]:
        neden.append(f"medyan alım {out['medyan_sol']:.2f} SOL (küçük)")
    if out["token_gun"] is not None and out["token_gun"] > K["maks_token_gun"]:
        neden.append(f"günde {out['token_gun']:.0f} token (bot)")
    out["gecti"] = not neden
    out["neden"] = "; ".join(neden) or "tutarlı"
    return out


# ======================================================================= kaldıraç
def kal_metrik(pf: dict, son_ts: float | None = None, K: dict = KAL_KRITER) -> dict:
    """HL portfolio -> haftalık getiriler (allTime pnlHistory haftalık nokta, hesap = accountValueHistory)."""
    a = (pf or {}).get("allTime") or {}
    pnl = [(t / 1000, float(v)) for t, v in a.get("pnlHistory") or []]
    hes = {int(t / 1000 // 3600): float(v) for t, v in a.get("accountValueHistory") or []}
    son_ts = son_ts or time.time()
    pnl = [x for x in pnl if x[0] <= son_ts + 3600]
    bas = son_ts - K["hafta"] * HAFTA
    hs = []
    for (t0, p0), (t1, p1) in zip(pnl, pnl[1:]):
        if t0 < bas or t1 - t0 < 5 * 86400:
            continue
        h0 = hes.get(int(t0 // 3600))
        if not h0 or h0 < 1000:
            continue
        hs.append((p1 - p0) / h0)
    out = {"surum": SURUM, "hafta_n": len(hs), "hafta_getiri": [round(x, 4) for x in hs],
           "pozitif_oran": (sum(x > 0 for x in hs) / len(hs)) if hs else None,
           "en_kotu": min(hs) if hs else None, "toplam": sum(hs) if hs else None,
           "medyan_hafta": st.median(hs) if hs else None}
    neden = []
    if len(hs) < K["min_hafta"]:
        neden.append(f"ölçülebilir hafta {len(hs)} < {K['min_hafta']}")
    if hs and out["pozitif_oran"] < K["pozitif_oran"]:
        neden.append(f"kârlı hafta oranı %{out['pozitif_oran']*100:.0f}")
    if hs and out["en_kotu"] < K["en_kotu_hafta"]:
        neden.append(f"en kötü hafta {out['en_kotu']*100:.0f}%")
    if hs and out["toplam"] <= 0:
        neden.append("toplam zarar")
    out["gecti"] = not neden
    out["neden"] = "; ".join(neden) or "tutarlı"
    return out


# ======================================================================= spot: zincirden çekme
def tx_hareket_rpc(tx: dict, w: str, sol_usd: float) -> tuple[str, float, float, float] | None:
    """23 Kas: tx_hareket'in standart RPC getTransaction (jsonParsed) karşılığı — cüzdanın net SOL ve token bakiye değişimi
    (meta.pre/postBalances, pre/postTokenBalances; owner = cüzdan). Aynı dönüş: (mint, token Δ, kotasyon Δ SOL, ts) ya da None."""
    meta = (tx or {}).get("meta") or {}
    if not meta or meta.get("err"):
        return None
    anahtar = (((tx.get("transaction") or {}).get("message") or {}).get("accountKeys")) or []
    q = 0.0
    for i, a in enumerate(anahtar):
        if (a.get("pubkey") if isinstance(a, dict) else a) == w:
            try:
                q += (meta["postBalances"][i] - meta["preBalances"][i]) / 1e9
            except (KeyError, IndexError, TypeError):
                pass
            break
    tok = defaultdict(float)
    for liste, isaret in ((meta.get("postTokenBalances"), 1.0), (meta.get("preTokenBalances"), -1.0)):
        for b in liste or []:
            if b.get("owner") != w:
                continue
            ua = b.get("uiTokenAmount") or {}
            try:
                v = isaret * int(ua.get("amount") or 0) / 10 ** int(ua.get("decimals") or 0)
            except (TypeError, ValueError):
                continue
            m = b.get("mint")
            if m == WSOL:
                q += v
            elif m in STABIL:
                q += v / (sol_usd or 1)
            elif m:
                tok[m] += v
    tok = {m: v for m, v in tok.items() if abs(v) > 0}
    if len(tok) != 1:
        return None
    (m, v), = tok.items()
    if (v > 0) == (q > 0) or abs(q) < 1e-6:
        return None
    return m, v, q, float(tx.get("blockTime") or 0)


RPC_HAFTA_TX = 120       # hafta başına en çok okunan işlem (haftanın sonundan geriye)
RPC_HAFTA_SWAP = 100     # Helius sayfasıyla aynı: hafta başına en çok 100 takas


async def spot_analiz(http: httpx.AsyncClient, imza_cek, helius_key: str, w: str, sol_usd: float,
                      son_ts: float | None = None, K: dict = SPOT_KRITER_V2, tx_cek=None) -> dict:
    """imza_cek(w, before) -> getSignaturesForAddress sonucu (Helius RPC). Döner: spot_metrik + 'istek' sayaçları.
    tx_cek(imza) verilirse (23 Kas) işlem içerikleri Helius gelişmiş API yerine standart RPC getTransaction ile okunur
    (ücretsiz ikinci sağlayıcının boş kotası; eski işlemler arşivsiz planda da dönüyor — 37 günlük denendi)."""
    son_ts = son_ts or time.time()
    bas = son_ts - K["hafta"] * HAFTA
    imzalar, onceki, rpc_n = [], None, 0
    for _ in range(10):                                    # en çok 10.000 imza
        r = await imza_cek(w, onceki)
        rpc_n += 1
        if not r:
            break
        imzalar += [(x["signature"], x.get("blockTime") or 0) for x in r if not x.get("err")]
        onceki = r[-1]["signature"]
        if (r[-1].get("blockTime") or 0) < bas or len(r) < 1000:
            break
    haftalar, hel_n, tx_n = [], 0, 0
    for k in range(K["hafta"]):
        h_son, h_bas = son_ts - k * HAFTA, son_ts - (k + 1) * HAFTA
        icinde = [s for s in imzalar if h_bas <= s[1] < h_son]
        if not icinde:
            haftalar.append({"hafta": k, "turlar": [], "token_gun": None})
            continue
        if tx_cek is not None:
            har, ts_ = [], []
            for imza, bt in icinde[:RPC_HAFTA_TX]:            # imzalar yeniden eskiye sıralı
                try:
                    tx = await tx_cek(imza)
                except Exception:  # noqa: BLE001
                    tx = None
                tx_n += 1
                h = tx_hareket_rpc(tx, w, sol_usd) if tx else None
                if h:
                    har.append(h)
                    ts_.append(h[3] or bt)
                    if len(har) >= RPC_HAFTA_SWAP:
                        break
            har.sort(key=lambda h: h[3])
            tl = turlar(har, K["min_tur_sol"])
            tg = None
            if len(har) >= 5:
                gun = max(1 / 24, (max(ts_) - min(ts_)) / 86400)
                tg = len({h[0] for h in har if h[1] > 0}) / gun
            # 28 Kas (bağımsız denetim): hafta, okuma sınırından çok işlem içeriyorsa yalnız kuyruğu örneklenmiştir -> alımı okunmayan
            # satış / satışı okunmayan alım tur kurmayı bozar (v2 bütün pencereden tur kurduğu için ilgisiz alım-satım eşleşebilir)
            haftalar.append({"hafta": k, "turlar": tl, "token_gun": tg, "har": har,
                             "doygun": len(icinde) > RPC_HAFTA_TX or len(har) >= RPC_HAFTA_SWAP})
            continue
        sonraki = [s for s in imzalar if s[1] >= h_son]
        p = {"api-key": helius_key, "type": "SWAP", "limit": 100}
        if sonraki:
            p["before"] = sonraki[-1][0]                 # haftanın sonundan geriye
        try:
            rr = await http.get(f"https://api.helius.xyz/v0/addresses/{w}/transactions", params=p)
            hel_n += 1
            txs = rr.json() if rr.status_code == 200 else []
        except (httpx.HTTPError, ValueError):
            txs = []
        txs = [t for t in txs if h_bas <= (t.get("timestamp") or 0) < h_son]
        har = [h for h in (tx_hareket(t, w, sol_usd) for t in txs) if h]
        tl = turlar(har, K["min_tur_sol"])
        tg = None
        if len(txs) >= 5:
            ts_ = [t["timestamp"] for t in txs]
            gun = max(1 / 24, (max(ts_) - min(ts_)) / 86400)
            tg = len({h[0] for h in har if h[1] > 0}) / gun
        haftalar.append({"hafta": k, "turlar": tl, "token_gun": tg, "har": har, "doygun": len(txs) >= 100})
        await asyncio.sleep(0.25)
    out = spot_metrik_v2(haftalar, son_ts, K) if K.get("v") == 2 else spot_metrik(haftalar, K)
    out.update(istek={"imza": rpc_n, "helius": hel_n, "rpc_tx": tx_n}, son_ts=son_ts, ts=time.time(),
               kaynak="rpc" if tx_cek is not None else "helius")
    return out


# ======================================================================= motor bileşeni
class Uzun:
    def __init__(self, m):
        self.m = m
        self.c = httpx.AsyncClient(timeout=30)
        self.say = {"spot_analiz": 0, "spot_gecti": 0, "gt_aday": 0, "eklenen": 0, "kontrol": 0, "kal_gecti": 0}
        self._gun: list[float] = []

    def ayar(self, k, v=None):
        return self.m.ayar.get(f"uzun.{k}", v)

    async def _imza(self, w, onceki):
        p = {"limit": 1000}
        if onceki:
            p["before"] = onceki
        return await self.m.helius.call("getSignaturesForAddress", [w, p]) or []   # rpc2 (ücretsiz plan) arşiv vermiyor

    def _kayit_et(self):
        """Ölçütler ilk çalışmada meta'ya dondurulur (sonradan kod değişse de kayıt görünür)."""
        if not self.m.db.meta("uzun_kayit"):
            self.m.db.meta_yaz("uzun_kayit", {"surum": SURUM, "ts": time.time(), "spot": SPOT_KRITER, "kal": KAL_KRITER,
                                              "deger": DEGER_KRITER})
        if not self.m.db.meta("uzun_kayit_v2"):
            self.m.db.meta_yaz("uzun_kayit_v2", {"surum": SURUM_V2, "ts": time.time(), "spot": SPOT_KRITER_V2})

    async def spot_tur(self):
        """Kuyruktaki (GT) yeni cüzdanlar, sonra izlenen ama analiz edilmemiş cüzdanlar; günlük bütçeyle."""
        if not self.ayar("acik", True):
            return
        self._kayit_et()
        from .kesif import _helius_key
        key = _helius_key(self.m.ayar.get("anahtar.helius_rpc") or "")
        # 23 Kas (kullanıcı: "Evet, taşı"): işlem içerikleri ikinci sağlayıcıdan (rpc2) — kotası doluysa / yoksa eski Helius yolu
        r2 = getattr(self.m, "rpc2", None)
        rpc_yol = bool(self.ayar("rpc_gecmis", True)) and r2 is not None and bool(r2.url_fn()) and not r2.kota_dolu()
        if not key and not rpc_yol:
            return

        async def tx_cek(imza):
            await asyncio.sleep(float(self.ayar("rpc_ara_sn", 0.6)))        # canlı yolun rpc2 payını yememek için yavaş
            return await r2.call("getTransaction", [imza, {"encoding": "jsonParsed", "commitment": "confirmed",
                                                           "maxSupportedTransactionVersion": 1}], tries=2)
        now = time.time()
        self._gun = [x for x in self._gun if now - x < 86400]
        gunluk = int(self.ayar("gunluk_cuzdan_rpc", 40)) if rpc_yol else int(self.ayar("gunluk_cuzdan", 40))
        n = min(int(self.ayar("tur_cuzdan", 2)), gunluk - len(self._gun))
        if n <= 0:
            return
        su = self.m.fiyat.sol_usd_hizli() or 100.0
        kuyruk = list(self.m.db.meta("uzun_kuyruk", []) or [])
        K = self.m.kayit
        isler = []
        bekleyen = [t for t in K.liste("spot", ("oda", "aday", "izleniyor")) if t.get("cuzdan")
                    and ((json.loads(t.get("param") or "{}").get("uzun") or {}).get("surum") != SURUM_V2)]
        bekleyen.sort(key=lambda t: {"oda": 0, "aday": 1}.get(t["durum"], 2))
        # 28 Kas (bağımsız denetim): kuyruk hiç boşalmadığı için izlenen cüzdanların v2 ile yeniden ölçümüne sıra gelmiyordu ->
        # turda birden çok iş varsa biri izlenenlere ayrılır
        pay = 1 if (bekleyen and n >= 2) else 0
        while kuyruk and len(isler) < n - pay:
            isler.append(("gt", kuyruk.pop(0)))
        isler += [("izlenen", t["cuzdan"]) for t in bekleyen[:n - len(isler)]]
        self.m.db.meta_yaz("uzun_kuyruk", kuyruk)
        for kaynak, w in isler:
            try:
                mt = await spot_analiz(self.c, self._imza, key or "", w, su, tx_cek=tx_cek if rpc_yol else None)
            except Exception as e:  # noqa: BLE001
                log.info("uzun analiz %s: %s", w[:6], e)
                continue
            self._gun.append(time.time())
            self.say["spot_analiz"] += 1
            from .kesif import helius_say
            helius_say(self.m.db, "uzun", int((mt.get("istek") or {}).get("helius") or 0))
            self._spot_sonuc(w, mt, kaynak)
            await asyncio.sleep(1.0)

    def _spot_sonuc(self, w: str, mt: dict, kaynak: str):
        K = self.m.kayit
        t = next((x for x in K.liste("spot") if x.get("cuzdan") == w), None)
        if mt["gecti"]:
            self.say["spot_gecti"] += 1
        ozet = {k: mt.get(k) for k in ("surum", "gecti", "neden", "hafta_n", "pozitif_oran", "medyan_hafta", "ex_best",
                                       "roi", "tutma_dk", "token_gun", "tur", "hafta_getiri", "ts", "medyan_sol")}
        if t is None:
            if kaynak != "gt":
                return
            # 28 Kas: okuma sınırını dolduran (aşırı etkin / bot) cüzdan kontrol grubuna da alınmaz — izlemeye girince cüzdan başı WS
            # aboneliği bildirim seli üretip RPC kotasını yiyor (01:02'de tek bağlantıda 60 bin sahipsiz bildirim)
            kontrol = (not mt["gecti"] and mt["hafta_n"] >= 2 and not mt.get("doygun_hafta") and
                       self.say["kontrol"] < self.say["eklenen"] + 1 and random.random() < 0.5)
            if not (mt["gecti"] or kontrol):
                self._red_yaz(w, ozet)
                return
            t = K.ekle("spot", w, None, w, "uzun-gt", takip="zincir")
            self.say["eklenen" if mt["gecti"] else "kontrol"] += 1
            log.info("uzun keşif: %s… %s (%s)", w[:6], "TUTARLI -> izlemeye" if mt["gecti"] else "kontrol grubu",
                     mt["neden"])
        prm = json.loads(t.get("param") or "{}")
        once = dict(prm)
        prm["uzun"] = ozet
        if mt["gecti"] and prm.get("kohort") != "uzun":
            prm.update(kohort="uzun", kohort_ts=time.time(), kohort_surum=str(mt.get("surum") or ""))
        elif not mt["gecti"] and kaynak == "gt" and "kohort" not in prm:
            prm.update(kohort="uzun_kontrol", kohort_ts=time.time())
        K.param_fark_yaz(t["id"], once, prm)          # 24 Eki: puan/param ezilmez, yalnız uzun/kohort alanları
        if mt["gecti"]:
            self.m.db.olay("kadro", f"Uzun keşif: {w[:6]}… tutarlı ({mt['hafta_n']} hafta, kârlı %"
                                    f"{(mt['pozitif_oran'] or 0)*100:.0f})", taraf="spot", kim=str(t["id"]), onem=1,
                           veri={"eski": t["durum"], "yeni": t["durum"], "neden": "uzun keşif: tutarlı"})

    def _red_yaz(self, w, ozet):
        red = dict(self.m.db.meta("uzun_red", {}) or {})
        red[w] = {"ts": time.time(), "neden": ozet.get("neden"), "surum": ozet.get("surum")}
        if len(red) > 5000:
            red = dict(sorted(red.items(), key=lambda x: x[1]["ts"])[-4000:])
        self.m.db.meta_yaz("uzun_red", red)

    async def gt_tur(self):
        """GeckoTerminal öne çıkan Solana havuzlarının alıcıları -> uzun analiz kuyruğu (FOMO dışı av sahası)."""
        if not self.ayar("acik", True):
            return
        hdr = {"accept": "application/json"}
        havuzlar, gor = [], set()
        for yol, p in (("trending_pools", {"page": 1}), ("trending_pools", {"page": 1, "duration": "6h"}),
                       ("pools", {"page": 1, "sort": "h24_tx_count_desc"})):
            try:
                j = (await self.c.get(f"{GT_API}/{yol}", params=p, headers=hdr)).json()
            except (httpx.HTTPError, ValueError):
                continue
            for d in (j or {}).get("data") or []:
                a = (d or {}).get("attributes") or {}
                try:
                    if a.get("address") and a["address"] not in gor and float(a.get("reserve_in_usd") or 0) >= 20000:
                        gor.add(a["address"])
                        havuzlar.append(a["address"])
                except (TypeError, ValueError):
                    continue
            await asyncio.sleep(GT_GAP)
        # 27 Kas (uzun-v2): OLGUN HAVUZ kaynağı — masanın işlem yaptığı evren (havuz ≥ 7 gün, likidite 30 bin–2 M $) içinde son 3 günde
        # izlenen trader'ların ≥1000 $ alım yaptığı tokenlerin havuzları; alıcı eşiği uzun.gt_olgun_min_usd (öne çıkan havuzlar
        # çoğunlukla saatlik yeni token + 150 $'lık alıcı veriyordu: 1236 adaydan 11'i geçti).
        olgun = await self._olgun_havuzlar()
        olgun_set = set(olgun)
        sira = olgun + [h for h in havuzlar if h not in olgun_set]
        alici = defaultdict(lambda: [0, 0.0])
        olgun_alici: set = set()
        for adr in sira[: max(len(olgun), int(self.ayar("gt_havuz", 12)))]:
            esik = float(self.ayar("gt_olgun_min_usd", 1000)) if adr in olgun_set else 150
            try:
                j = (await self.c.get(f"{GT_API}/pools/{adr}/trades", params={"trade_volume_in_usd_greater_than": esik},
                                      headers=hdr)).json()
            except (httpx.HTTPError, ValueError):
                j = {}
            kim = set()
            for d in (j or {}).get("data") or []:
                a = (d or {}).get("attributes") or {}
                if a.get("kind") == "buy" and a.get("tx_from_address") and a["tx_from_address"] not in GT_YOKSAY:
                    kim.add(a["tx_from_address"])
                    alici[a["tx_from_address"]][1] += float(a.get("volume_in_usd") or 0)
            for w in kim:
                alici[w][0] += 1
            if adr in olgun_set:
                olgun_alici |= kim
            await asyncio.sleep(GT_GAP)
        bilinen = {t.get("cuzdan") for t in self.m.kayit.liste("spot") if t.get("cuzdan")}
        red = self.m.db.meta("uzun_red", {}) or {}
        kuyruk = list(self.m.db.meta("uzun_kuyruk", []) or [])
        kuyruk = self.kuyruk_birlestir(kuyruk, alici, olgun_alici, bilinen, red, int(self.ayar("gt_kuyruk_ekle", 30)))
        self.m.db.meta_yaz("uzun_kuyruk", kuyruk)
        self.say["gt_aday"] += len(alici)
        log.info("uzun keşif GT: %d olgun + %d öne çıkan havuz, %d alıcı (%d olgun), kuyruk %d", len(olgun),
                 len(havuzlar), len(alici), len(olgun_alici), len(kuyruk))

    async def _olgun_havuzlar(self) -> list[str]:
        """Olgun havuzlar: son 3 günde izlenen trader'ların ≥1000 $ alım yaptığı, ≥7 günlük, likiditesi 30 bin–2 M $ tokenlerin havuzu
        (en çok farklı alıcıdan başlayarak). Sorgu ~0,5 sn: olay döngüsünün dışında."""
        now = time.time()
        try:
            rows = await asyncio.to_thread(
                self.m.db.q, "SELECT t.havuz havuz, COUNT(DISTINCT s.trader_id) tr, COUNT(*) n FROM sinyal s JOIN token t ON t.mint=s.varlik"
                " WHERE s.taraf='spot' AND s.yon='buy' AND s.usd>=1000 AND s.ts>? AND t.likidite BETWEEN 30000 AND 2000000"
                " AND t.olusma>0 AND t.olusma<? AND t.havuz IS NOT NULL GROUP BY s.varlik ORDER BY tr DESC, n DESC LIMIT ?",
                (now - 3 * 86400, now - 7 * 86400, int(self.ayar("gt_havuz_olgun", 8))))
        except Exception as e:  # noqa: BLE001
            log.warning("uzun keşif: olgun havuz sorgusu: %s", e)
            return []
        return [r["havuz"] for r in rows if r["havuz"]]

    @staticmethod
    def kuyruk_birlestir(kuyruk: list, alici: dict, olgun_alici: set, bilinen: set, red: dict, ekle_n: int,
                         now: float | None = None) -> list:
        """Yeni adayları kuyruğa katar: olgun havuz alıcıları BAŞA (önce onlar analiz edilir), öne çıkan havuz alıcıları sona.
        Bilinen / kuyruktaki / kısa cüzdan atlanır; reddedilen 14 gün beklenir — ama ret ESKİ sürümle (v1) verildiyse beklenmez."""
        now = now or time.time()
        kuyrukta = set(kuyruk)
        yeni = [w for w, (h, usd) in sorted(alici.items(), key=lambda x: (x[0] not in olgun_alici, -x[1][0], -x[1][1]))
                if w not in bilinen and w not in kuyrukta and len(w) >= 32
                and (w not in red or now - red[w]["ts"] > 14 * 86400 or red[w].get("surum") != SURUM_V2)]
        ekle = yeni[:ekle_n]
        on = [w for w in ekle if w in olgun_alici]
        return (on + kuyruk + [w for w in ekle if w not in olgun_alici])[:300]

    def kal_isle(self, t: dict, pf: dict, prm: dict):
        """hl_dogrula'nın çektiği portföyden (ek istek yok) haftalık tutarlılık + kohort etiketi."""
        self._kayit_et()
        mt = kal_metrik(pf)
        prm["uzun"] = {k: mt.get(k) for k in ("surum", "gecti", "neden", "hafta_n", "pozitif_oran", "en_kotu",
                                              "toplam", "medyan_hafta", "hafta_getiri")}
        prm["uzun"]["ts"] = time.time()
        if mt["gecti"]:
            self.say["kal_gecti"] += 1
            if prm.get("kohort") != "uzun":
                prm.update(kohort="uzun", kohort_ts=time.time())
        elif prm.get("kohort") == "uzun":
            prm["kohort_dustu_ts"] = time.time()        # sonradan bozulan: kohortta kalır (önceden kayıt), not düşülür

    async def kapat(self):
        await self.c.aclose()


# ======================================================================= değerlendirme (önceden sabitlenmiş)
def degerlendir(db, taraf: str = "spot", K: dict = DEGER_KRITER) -> dict:
    """Kohort ('uzun', etiketten SONRA açılan gölgeler) vs aynı dönemde havuzun geri kalanı vs kontrol grubu."""
    tr = {}
    for r in db.q("SELECT id, param FROM trader WHERE taraf=?", (taraf,)):
        p = json.loads(r["param"] or "{}")
        if p.get("kohort") in ("uzun", "uzun_kontrol"):
            tr[r["id"]] = (p["kohort"], float(p.get("kohort_ts") or 0))
    kayit = db.meta("uzun_kayit") or {}
    bas = float(kayit.get("ts") or time.time())
    rows = db.q("SELECT trader_id, sonuc, acilis_ts FROM lab_sonuc WHERE taraf=? AND kol='ana' AND kaynak='v2'"
                " AND sonuc IS NOT NULL AND acilis_ts>=?", (taraf, bas))
    grup = defaultdict(list)
    for r in rows:
        k = tr.get(r["trader_id"])
        g = k[0] if k and r["acilis_ts"] >= k[1] else ("havuz" if not k else None)
        if g:
            grup[g].append((r["acilis_ts"], max(-1.0, min(r["sonuc"], 5.0)), r["trader_id"]))
    def oz(v):
        if len(v) < 2:
            return {"n": len(v)}
        x = [s for _, s, _ in v]
        m, se = st.mean(x), st.stdev(x) / math.sqrt(len(x))
        return {"n": len(x), "ort": m, "alt": m - 2 * se, "ust": m + 2 * se, "medyan": st.median(x),
                "trader": len({t for *_, t in v})}
    out = {g: oz(v) for g, v in grup.items()}
    k, h = grup.get("uzun", []), grup.get("havuz", [])
    gunler = defaultdict(lambda: [[], []])
    for ts, s, _ in k:
        gunler[time.strftime("%Y-%m-%d", time.localtime(ts))][0].append(s)
    for ts, s, _ in h:
        gunler[time.strftime("%Y-%m-%d", time.localtime(ts))][1].append(s)
    gun_fark = {g: st.mean(a) - st.mean(b) for g, (a, b) in gunler.items() if a and b}
    fark = None
    if len(k) >= 2 and len(h) >= 2:
        xk, xh = [s for _, s, _ in k], [s for _, s, _ in h]
        d = st.mean(xk) - st.mean(xh)
        se = math.sqrt(st.variance(xk) / len(xk) + st.variance(xh) / len(xh))
        fark = {"ort": d, "alt": d - 2 * se, "ust": d + 2 * se}
    yeterli = (len(gun_fark) >= K["min_gun"] and len(k) >= K["min_golge"] and out.get("uzun", {}).get("trader", 0)
               >= K["min_trader"])
    gecti = bool(yeterli and fark and fark["alt"] > 0 and out["uzun"]["ort"] > 0 and
                 sum(v > 0 for v in gun_fark.values()) / len(gun_fark) >= K["gun_oran"])
    return {"kayit": kayit, "grup": out, "fark": fark, "gun_fark": gun_fark, "yeterli": yeterli, "gecti": gecti,
            "kohort_trader": sum(1 for v in tr.values() if v[0] == "uzun"),
            "kontrol_trader": sum(1 for v in tr.values() if v[0] == "uzun_kontrol")}


def rapor_metni(db) -> str:
    sat = [f"UZUN DÖNEM KEŞİF · {SURUM}"]
    for taraf in ("spot", "kaldirac"):
        d = degerlendir(db, taraf)
        sat.append(f"\n[{taraf.upper()}] kohort {d['kohort_trader']} trader · kontrol {d['kontrol_trader']}")
        for g in ("uzun", "uzun_kontrol", "havuz"):
            o = d["grup"].get(g)
            if not o or o.get("n", 0) < 2:
                sat.append(f"  {g:13s} n{(o or {}).get('n', 0)} (veri birikiyor)")
                continue
            sat.append(f"  {g:13s} n{o['n']:4d} ({o['trader']} trader) ort %{o['ort']*100:+.2f} "
                       f"[{o['alt']*100:+.1f}, {o['ust']*100:+.1f}] medyan %{o['medyan']*100:+.1f}")
        if d["fark"]:
            f = d["fark"]
            sat.append(f"  kohort − havuz: {f['ort']*100:+.2f} puan [{f['alt']*100:+.1f}, {f['ust']*100:+.1f}] · "
                       f"gün {len(d['gun_fark'])} (kohort önde: {sum(v > 0 for v in d['gun_fark'].values())})")
        K = DEGER_KRITER
        sat.append(f"  KARAR: " + ("GEÇTİ — kohort ana oda önceliği için önerilebilir" if d["gecti"] else
                   ("geçmedi" if d["yeterli"] else
                    f"veri yetersiz (gereken: ≥{K['min_gun']} gün, ≥{K['min_golge']} gölge, ≥{K['min_trader']} trader)")))
    return "\n".join(sat)


# ======================================================================= CLI
def _db():
    from .db import DB
    return DB()


async def _geriye(n: int = 60, kesim: str = "2026-10-14"):
    """Geriye dönük deneme: kesim tarihinden ÖNCEKİ zincir geçmişiyle ölçüt; kesimden SONRAKİ lab gölgeleriyle sonuç."""
    import datetime as _dt
    from .ayar import Ayar
    from .kesif import _helius_key
    from .zincir.rpc import Rpc
    A = Ayar()
    db = _db()
    kts = _dt.datetime.fromisoformat(kesim).timestamp()
    key = _helius_key(A.get("anahtar.helius_rpc") or "")
    rpc2 = Rpc(lambda: A.get("anahtar.helius_rpc"), "helius", rps=4)
    c = httpx.AsyncClient(timeout=30)
    async def imza(w, onceki):
        p = {"limit": 1000}
        if onceki:
            p["before"] = onceki
        return await rpc2.call("getSignaturesForAddress", [w, p]) or []
    tr = db.q("""SELECT t.id, t.ad, t.cuzdan, COUNT(l.sonuc) n, AVG(MAX(-1, MIN(l.sonuc, 5))) ort FROM trader t
                 JOIN lab_sonuc l ON l.trader_id=t.id AND l.kol='ana' AND l.taraf='spot' AND l.acilis_ts>=?
                 WHERE t.taraf='spot' AND t.cuzdan IS NOT NULL GROUP BY t.id HAVING n>=8 ORDER BY n DESC LIMIT ?""",
              (kts, n))
    sonuc = []
    for t in tr:
        try:
            mt = await spot_analiz(c, imza, key, t["cuzdan"], 140.0, son_ts=kts)
        except Exception as e:  # noqa: BLE001
            print("hata", t["cuzdan"][:6], e)
            continue
        sonuc.append((t, mt))
        print(f"{(t['ad'] or t['cuzdan'])[:14]:14s} sonra n{t['n']:3d} ort %{t['ort']*100:+6.1f} | önce: hafta {mt['hafta_n']}"
              f" kârlı %{(mt['pozitif_oran'] or 0)*100:3.0f} exbest {mt.get('ex_best') or 0:+.2f} "
              f"tutma {mt.get('tutma_dk') or 0:.0f}dk → {'GEÇTİ' if mt['gecti'] else mt['neden'][:50]}")
    await c.aclose()
    def ozet(g):
        x = [s for t, _ in g for s in [t["ort"]]]
        w = [t["n"] for t, _ in g]
        return (f"{len(g)} trader, işlem ağırlıklı ort %{sum(a*b for a, b in zip(x, w))/max(1, sum(w))*100:+.2f}, "
                f"trader ort %{(st.mean(x) if x else 0)*100:+.2f}")
    g1 = [x for x in sonuc if x[1]["gecti"]]
    g0 = [x for x in sonuc if not x[1]["gecti"]]
    print("\nGEÇEN :", ozet(g1)); print("KALAN :", ozet(g0))
    yeterli = [x for x in sonuc if x[1]["hafta_n"] >= 3]
    if len(yeterli) >= 8:
        a = [x[1]["pozitif_oran"] for x in yeterli]; b = [x[0]["ort"] for x in yeterli]
        ma, mb = st.mean(a), st.mean(b)
        ka = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b)) or 1
        print(f"kârlı-hafta oranı ↔ sonraki lab ort. korelasyon: {sum((p-ma)*(q-mb) for p, q in zip(a, b))/ka:+.2f} "
              f"(≥3 haftası olan {len(yeterli)} trader)")


async def _geriye_kal(n: int = 80, kesim: str = "2026-10-20"):
    import datetime as _dt
    db = _db()
    kts = _dt.datetime.fromisoformat(kesim).timestamp()
    tr = db.q("""SELECT t.id, t.kimlik, COUNT(l.sonuc) n, AVG(MAX(-1, MIN(l.sonuc, 5))) ort FROM trader t
                 JOIN lab_sonuc l ON l.trader_id=t.id AND l.kol='ana' AND l.taraf='kaldirac' AND l.acilis_ts>=?
                 AND (l.kaynak IS NULL OR l.kaynak!='gecmis') WHERE t.taraf='kaldirac' GROUP BY t.id HAVING n>=4
                 ORDER BY n DESC LIMIT ?""", (kts, n))
    c = httpx.AsyncClient(timeout=30)
    sonuc = []
    for t in tr:
        try:
            pf = (await c.post("https://api.hyperliquid.xyz/info", json={"type": "portfolio", "user": t["kimlik"]})).json()
            mt = kal_metrik(dict(pf) if isinstance(pf, list) else pf, son_ts=kts)
        except Exception as e:  # noqa: BLE001
            print("hata", e)
            continue
        sonuc.append((t, mt))
        await asyncio.sleep(2.0)                    # HL ağırlığı: canlı yoklamaya yer bırak
    await c.aclose()
    for ad, g in (("GEÇEN", [x for x in sonuc if x[1]["gecti"]]), ("KALAN", [x for x in sonuc if not x[1]["gecti"]])):
        w = sum(t["n"] for t, _ in g)
        print(f"{ad}: {len(g)} trader, sonraki lab işlem-ağırlıklı ort %"
              f"{sum(t['n']*t['ort'] for t, _ in g)/max(1, w)*100:+.2f} (n{w})")


def main():
    import sys
    k = sys.argv[1] if len(sys.argv) > 1 else "rapor"
    if k == "rapor":
        print(rapor_metni(_db()))
    elif k == "geriye":
        asyncio.run(_geriye(int(sys.argv[2]) if len(sys.argv) > 2 else 60))
    elif k == "geriye_kal":
        asyncio.run(_geriye_kal(int(sys.argv[2]) if len(sys.argv) > 2 else 80))


if __name__ == "__main__":
    main()
