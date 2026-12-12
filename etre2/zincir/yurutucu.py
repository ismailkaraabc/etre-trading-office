"""GERÇEK Solana işlem yürütücüsü (yalnız spot 'gercek' modunda; simülasyonda hiç çağrılmaz).

Her işlem için defter (islem tablosu, gercek=1):
  1) Teklif + takas talimatları alınır, imzalanır, deftere 'gonderiliyor' olarak YAZILIR (göndermeden önce).
  2) İlk 10 sn her 0,5 sn, sonra 2 sn'de bir yeniden yayınlanır (aynı imza zincire bir kez girer, güvenli).
     onay+hata yok -> 'tamam' (gerçek dolum zincirden okunur) · onay+hata -> 'basarisiz'
     blok yüksekliği geçerlilik sınırını aştı ve işlem yok -> 'suresi_doldu' · zaman aşımı -> 'belirsiz' (mutabakat)
  3) Sonucu çağıran (pozisyon yöneticisi) tek sefer uygular.
Helius Sender (SWQOS) yolu: /swap-instructions + bahşiş + kendi v0 işlemimiz; kurulamazsa /swap yoluna düşer.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import random
import time
from urllib.parse import parse_qs, urlparse

import httpx

from . import TOKEN, TOKEN_2022, USDC, WSOL
from .ayristir import kendi_dolum
from .jupiter import TeklifHata

log = logging.getLogger("yurutucu")
SENDER = "https://sender.helius-rpc.com/fast"
SENDER_BAHSIS = (
    "4ACfpUFoaSD9bfPdeu6DBt89gB6ENTeHBXCAi87NhDEE", "D2L6yPZ2FmmmTKPgzaMKdhu6EWZcTpLy1Vhx8uvZe7NZ",
    "9bnz4RShgq1hAnLnZbP8kbgBg1kEmcJBYQq3gQbmnSta", "5VY91ws6B2hMmBFRsXkoAAdsPHBJwRfBht4DXox3xkwn",
    "2nyhqdwKcJZR2vcqCyrYsaPVdAnFoJjiksCXJ7hfEYgD", "2q5pghRs6arqVjRvT5gfgWfWcHWmw1ZuCzphgd5KfWGJ",
    "wyvPkWjVZz1M8fHQnMMCDTQDbkManefNNhweYk5WkcF", "3KCKozbAaF75qEU33jtzozcJ29yJuaLJTy2jFdzUY8bT",
    "4vieeGHPYPG2MmyPRcYjdiDmmhN3ww7hsFNap8pVN3Ey", "4TQLFNWK8AovT1gFvda5jfw2oJeRMKEmw7aH6MGBJ3or")
BAHSIS_LAMPORT = 10_000
TX_MAKS = 1232
CU_PAY = 3000
SON_MARJ = 150
TEST_MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"      # deneme alım-satımı: likit token (JUP)
AKTARIM_UCRET = 5000
KIRA_MIN = 890_880


class YurutmeHata(Exception):
    def __init__(self, msg: str, kod: str | None = None):
        super().__init__(msg)
        self.kod = kod


MIN_BANT_KAYMA_BPS = 30     # bant tavanına bundan az pay kalan alım gönderilmez (zincirde neredeyse kesin kayma hatası)


def _bant_kayma(q: dict, bps: int, min_cikis: int | None) -> int | None:
    """12 Kas (dimensional-analysis denetimi): bant yalnız teklifin outAmount'una karşı denetleniyordu; zincirdeki alt sınır ise
    outAmount×(1−kayma) -> 400 bps'de alım bant tavanının ~%4 üstüne dolabiliyordu. Döner: None = zincirdeki alt sınır
    (otherAmountThreshold) ≥ min_cikis, olduğu gibi gönderilebilir; aksi halde alt sınırı min_cikis'e çeken daha dar kayma
    (bps). Pay MIN_BANT_KAYMA_BPS'ten azsa YurutmeHata('bant')."""
    if not min_cikis:
        return None
    out = int(q.get("outAmount") or 0)
    esik = int(q.get("otherAmountThreshold") or 0) or out * (10_000 - int(bps)) // 10_000
    if esik >= int(min_cikis):
        return None
    yeni = (out - int(min_cikis)) * 10_000 // out - 1 if out > 0 else 0     # −1: Jupiter'in yuvarlamasına pay
    if yeni < MIN_BANT_KAYMA_BPS:
        raise YurutmeHata(f"bant tavanına pay {max(0, yeni)} bps (< {MIN_BANT_KAYMA_BPS}): zincirdeki alt sınır bandı koruyamaz",
                          "bant")
    return min(int(bps) - 1, yeni)


def _jix(d: dict):
    from solders.instruction import AccountMeta, Instruction
    from solders.pubkey import Pubkey
    return Instruction(Pubkey.from_string(d["programId"]), base64.b64decode(d["data"]),
                       [AccountMeta(Pubkey.from_string(a["pubkey"]), bool(a["isSigner"]), bool(a["isWritable"]))
                        for a in d.get("accounts") or []])


def _cu_arttir(ix, ek: int):
    from solders.instruction import Instruction
    d = bytes(ix.data)
    if str(ix.program_id) == "ComputeBudget111111111111111111111111111111" and len(d) == 5 and d[0] == 2:
        u = int.from_bytes(d[1:5], "little") + int(ek)
        return Instruction(ix.program_id, bytes([2]) + min(u, 1_400_000).to_bytes(4, "little"), list(ix.accounts))
    return ix


def _anahtar(url: str) -> str | None:
    try:
        return (parse_qs(urlparse(url).query).get("api-key") or [None])[0]
    except Exception:  # noqa: BLE001
        return None


class Yurutucu:
    def __init__(self, ayar, db, rpc, jup, cuzdan, fiyat):
        self.ayar, self.db, self.rpc, self.jup, self.cuzdan, self.fiyat = ayar, db, rpc, jup, cuzdan, fiyat
        self.c = httpx.AsyncClient(timeout=15)
        self.ucusta: set[int] = set()
        self._alt: dict = {}
        self.sender_kotu = 0
        self.say = {"gonderilen": 0, "tamam": 0, "basarisiz": 0, "belirsiz": 0, "sender": 0}
        self._bulundu: dict[str, float] = {}          # 12 Kas: mutabakatta zincirde bulunan imza -> zaman

    # ------------------------------------------------------------------ okuma
    async def bakiye(self) -> float | None:
        if not self.cuzdan.var():
            return None
        r = await self.rpc.call("getBalance", [self.cuzdan.adres, {"commitment": "confirmed"}])
        v = (r or {}).get("value") if isinstance(r, dict) else None
        if v is None:                      # 12 Kas: boş/bozuk yanıt 0 sayılıp kasa sıfıra inmesin (son bilinen korunur)
            raise RuntimeError("bakiye yanıtı okunamadı")
        return v / 1e9

    # ---- hesap birimi (v3): spot.birim = "USDC" ise alım USDC -> token, satış token -> USDC; SOL yalnız gaz (ücret, kira)
    @property
    def birim(self) -> str:
        return "USDC" if str(self.ayar.get("spot.birim") or "SOL").upper() == "USDC" else "SOL"

    async def kote_bakiye(self) -> float | None:
        """Cüzdandaki USDC (bütün USDC hesaplarının toplamı). Hesap hiç yoksa 0; yanıt okunamazsa istisna."""
        if not self.cuzdan.var():
            return None
        r = await self.rpc.call("getTokenAccountsByOwner", [self.cuzdan.adres, {"mint": USDC},
                                                             {"encoding": "jsonParsed", "commitment": "confirmed"}])
        v = (r or {}).get("value") if isinstance(r, dict) else None
        if not isinstance(v, list):        # boş/bozuk yanıt 0 sayılıp kasa sıfıra inmesin (son bilinen korunur)
            raise RuntimeError("USDC bakiye yanıtı okunamadı")
        top = 0.0
        for a in v:
            ta = ((((a.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}).get("tokenAmount") or {}
            top += float(ta.get("uiAmountString") or 0)
        return top

    async def kasa_bakiye(self) -> float | None:
        """Kasanın zincirdeki nakdi, hesap biriminde: USDC kasada USDC bakiyesi, SOL kasada SOL bakiyesi.
        7 Ara: SOL kasada SOL koruması USDC'de bekliyorsa o USDC'nin SOL karşılığı eklenir (spot/koruma.py)."""
        if self.birim == "USDC":
            return await self.kote_bakiye()
        sol = await self.bakiye()
        from ..spot import koruma as KR
        u = KR.park_usdc(self.db)
        ps = 0.0
        if sol is not None and u > 0:
            su = self.fiyat.sol_usd_hizli()
            if su:
                ps = u / su
                sol += ps
        if sol is not None:
            KR.SON["park_sol"] = ps
        return sol

    def _sol_degeri(self, tutar: float, birim: str) -> float:
        """İşlem tutarının SOL karşılığı (öncelik ücreti tavanı SOL değerine göre hesaplanır)."""
        if birim != "USDC":
            return tutar
        su = self.fiyat.sol_usd_hizli()
        return tutar / su if su else 0.0

    async def tokenlar(self) -> list[dict]:
        """Cüzdandaki tüm token hesapları (iki program): mint, miktar, hesap, program."""
        out = []
        for prog in (TOKEN, TOKEN_2022):
            r = await self.rpc.call("getTokenAccountsByOwner", [self.cuzdan.adres, {"programId": prog},
                                                                 {"encoding": "jsonParsed", "commitment": "confirmed"}])
            for a in (r or {}).get("value") or []:
                info = (((a.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
                ta = info.get("tokenAmount") or {}
                out.append({"mint": info.get("mint"), "miktar": float(ta.get("uiAmountString") or 0),
                            "ham": int(ta.get("amount") or 0), "hesap": a.get("pubkey"), "program": prog,
                            "vergi_tutulan": _tutulan(a.get("account"))})
        return out

    # ------------------------------------------------------------------ takas
    def _oncelik(self, sol: float, kat: float = 1.0) -> int:
        iste = int(sol * 0.005 * 1e9 * kat)
        return max(int(100_000 * max(1.0, kat)), min(int(1_000_000 * min(3.0, max(1.0, kat))), iste))

    def _govde(self, q: dict, sol: float, kat: float) -> dict:
        return {"quoteResponse": q, "userPublicKey": self.cuzdan.adres, "wrapAndUnwrapSol": True,
                "dynamicComputeUnitLimit": True,
                "prioritizationFeeLamports": {"priorityLevelWithMaxLamports": {
                    "maxLamports": self._oncelik(sol, kat), "priorityLevel": "veryHigh"}}}

    async def _alts(self, adresler: list[str]) -> list:
        from solders.address_lookup_table_account import AddressLookupTable, AddressLookupTableAccount
        from solders.pubkey import Pubkey
        eksik = [a for a in adresler if a not in self._alt]
        if eksik:
            res = await self.rpc.call("getMultipleAccounts", [eksik, {"encoding": "base64"}])
            for a, v in zip(eksik, (res or {}).get("value") or []):
                if not v:
                    raise YurutmeHata(f"adres tablosu okunamadı {a[:6]}")
                t = AddressLookupTable.deserialize(base64.b64decode(v["data"][0]))
                if len(self._alt) > 400:
                    self._alt.clear()
                self._alt[a] = AddressLookupTableAccount(Pubkey.from_string(a), list(t.addresses))
        return [self._alt[a] for a in adresler]

    async def _kur_sender(self, q: dict, sol: float, kat: float):
        from solders.hash import Hash
        from solders.message import MessageV0
        from solders.pubkey import Pubkey
        from solders.system_program import TransferParams, transfer
        from solders.transaction import VersionedTransaction
        kp = self.cuzdan.kp
        bh = asyncio.ensure_future(self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))
        try:
            r = await self.jup.istek("POST", "/swap/v1/swap-instructions", json=self._govde(q, sol, kat))
            if r.status_code == 429:
                r = await self.jup.istek("POST", "/swap/v1/swap-instructions", json=self._govde(q, sol, kat))
            if r.status_code != 200:
                raise YurutmeHata(f"swap-instructions HTTP {r.status_code}")
            j = r.json()
            if j.get("error") or not j.get("swapInstruction"):
                raise YurutmeHata(f"swap-instructions: {str(j.get('error'))[:80]}")
            ixs = [_cu_arttir(_jix(x), CU_PAY) for x in j.get("computeBudgetInstructions") or []]
            ixs += [_jix(x) for x in j.get("setupInstructions") or []]
            ixs.append(_jix(j["swapInstruction"]))
            if j.get("cleanupInstruction"):
                ixs.append(_jix(j["cleanupInstruction"]))
            ixs += [_jix(x) for x in j.get("otherInstructions") or []]
            bahsis = int(self.ayar.get("spot.sender_bahsis_lamport") or BAHSIS_LAMPORT)
            ixs.append(transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=Pubkey.from_string(
                random.choice(SENDER_BAHSIS)), lamports=bahsis)))
            alts = await self._alts(list(j.get("addressLookupTableAddresses") or []))
            b = ((await bh) or {}).get("value") or {}
            tx = VersionedTransaction(MessageV0.try_compile(kp.pubkey(), ixs, alts, Hash.from_string(b["blockhash"])), [kp])
            if len(bytes(tx)) > TX_MAKS:
                raise YurutmeHata("işlem çok büyük")
            return tx, int(b.get("lastValidBlockHeight") or 0)
        except Exception as e:  # noqa: BLE001
            log.info("Sender kurulamadı (%s) - /swap yolu", str(e)[:100])
            return None
        finally:
            if not bh.done():
                bh.cancel()

    async def _kur_swap(self, q: dict, sol: float, kat: float):
        from solders.transaction import VersionedTransaction
        r = await self.jup.istek("POST", "/swap/v1/swap", json=self._govde(q, sol, kat))
        if r.status_code >= 400:
            raise YurutmeHata(f"swap HTTP {r.status_code}: {r.text[:120]}")
        j = r.json()
        if j.get("simulationError"):
            raise YurutmeHata(f"simülasyon hatası: {str(j['simulationError'])[:120]}", "simulasyon")
        u = VersionedTransaction.from_bytes(base64.b64decode(j["swapTransaction"]))
        return VersionedTransaction(u.message, [self.cuzdan.kp]), int(j.get("lastValidBlockHeight") or 0)

    # ------------------------------------------------------------------ 11 Kas: Jupiter Swap V2 (/swap/v2/build)
    def _v2_fiyat_sinirla(self, ixs: list, cu: int, sol: float, kat: float) -> list:
        """Jupiter'in birim fiyatı (computeUnitPricePercentile) bizim öncelik bütçemizle (_oncelik, lamport) sınırlanır."""
        from solders.compute_budget import set_compute_unit_price
        tavan = int(self._oncelik(sol, kat) * 1_000_000 / max(1, cu))       # mikro-lamport / CU
        out, var = [], False
        for ix in ixs:
            d = bytes(ix.data)
            if str(ix.program_id) == "ComputeBudget111111111111111111111111111111" and len(d) == 9 and d[0] == 3:
                ix = set_compute_unit_price(min(int.from_bytes(d[1:9], "little"), tavan))
                var = True
            elif str(ix.program_id) == "ComputeBudget111111111111111111111111111111" and d[:1] == bytes([2]):
                continue                                                       # CU sınırını biz koyarız
            out.append(ix)
        if not var:                     # Jupiter fiyat talimatı vermezse v1'deki taban (100.000 lamport) kadar öncelik
            out.append(set_compute_unit_price(int(100_000 * 1_000_000 / max(1, cu))))
        return out

    async def _kur_v2(self, giris: str, cikis: str, ham: int, bps: int, sol: float, kat: float, sender: bool,
                      min_cikis: int | None):
        """Tek istekte teklif + talimat (v1'in quote + swap-instructions çiftinin yerine; v1 'bakım almıyor').
        İşlemi biz kurarız: CU sınırı simülasyonla (önce 1,4 M, sonra tüketimin ~1,15 katı), Sender bahşişi, kendi blok
        özeti. Döner: (teklif sözlüğü, (tx, son_gecerli)). Bant aşımı YurutmeHata('bant'); diğer her hata çağıranı v1'e düşürür."""
        from solders.address_lookup_table_account import AddressLookupTableAccount
        from solders.compute_budget import set_compute_unit_limit
        from solders.hash import Hash
        from solders.message import MessageV0
        from solders.pubkey import Pubkey
        from solders.system_program import TransferParams, transfer
        from solders.transaction import VersionedTransaction
        kp = self.cuzdan.kp
        bh = asyncio.ensure_future(self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))
        try:
            p = {"inputMint": giris, "outputMint": cikis, "amount": str(int(ham)), "taker": self.cuzdan.adres,
                 "slippageBps": str(int(bps)), "computeUnitPricePercentile": "veryHigh", "wrapAndUnwrapSol": "true",
                 # bizim eklediğimiz CU sınırı + Sender bahşişi talimatlarına yer kalsın (yoksa işlem 1232 baytı aşabiliyor)
                 "maxBytes": str(TX_MAKS - (130 if sender else 60))}
            j: dict = {}
            for kur_deneme in range(3):
                p["slippageBps"] = str(int(bps))
                r = None
                for _ in range(3):
                    r = await self.jup.istek("GET", "/swap/v2/build", params=p)
                    if r.status_code != 429:
                        break
                if r is None or r.status_code != 200:
                    raise YurutmeHata(f"v2 build HTTP {getattr(r, 'status_code', '?')}: {getattr(r, 'text', '')[:100]}")
                j = r.json()
                if j.get("error") or not j.get("swapInstruction") or not j.get("outAmount"):
                    raise YurutmeHata(f"v2 build: {str(j.get('error'))[:80]}")
                if str(j.get("transactionVersion", 0)) not in ("0", ""):
                    raise YurutmeHata("v2 build: beklenmeyen işlem sürümü")
                if min_cikis and int(j.get("outAmount") or 0) < int(min_cikis):
                    raise YurutmeHata(f"gönderilecek teklif bandı aştı ({int(j.get('outAmount') or 0)} < {int(min_cikis)})", "bant")
                yeni = _bant_kayma(j, bps, min_cikis)
                if yeni is None:
                    break
                bps = yeni                          # zincirdeki alt sınır bandın altındaydı -> daha dar kaymayla yeniden kur
            else:
                raise YurutmeHata("zincirdeki alt sınır bant tavanına oturtulamadı", "bant")
            govde = [_jix(x) for x in j.get("setupInstructions") or []]
            govde.append(_jix(j["swapInstruction"]))
            if j.get("cleanupInstruction"):
                govde.append(_jix(j["cleanupInstruction"]))
            govde += [_jix(x) for x in j.get("otherInstructions") or []]
            if sender:
                bahsis = int(self.ayar.get("spot.sender_bahsis_lamport") or BAHSIS_LAMPORT)
                govde.append(transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=Pubkey.from_string(
                    random.choice(SENDER_BAHSIS)), lamports=bahsis)))
            fiyat_ix = [_jix(x) for x in j.get("computeBudgetInstructions") or []]
            alts = [AddressLookupTableAccount(Pubkey.from_string(a), [Pubkey.from_string(x) for x in v])
                    for a, v in (j.get("addressesByLookupTableAddress") or {}).items()]
            b = ((await bh) or {}).get("value") or {}
            if b.get("blockhash"):
                ozet, son = Hash.from_string(b["blockhash"]), int(b.get("lastValidBlockHeight") or 0)
            else:
                bm = j.get("blockhashWithMetadata") or {}
                ozet, son = Hash(bytes(bm["blockhash"])), int(bm.get("lastValidBlockHeight") or 0)

            def kur(cu: int):
                ixs = [set_compute_unit_limit(cu)] + self._v2_fiyat_sinirla(fiyat_ix, cu, sol, kat) + govde
                return VersionedTransaction(MessageV0.try_compile(kp.pubkey(), ixs, alts, ozet), [kp])

            tx = kur(1_400_000)
            if len(bytes(tx)) > TX_MAKS:
                raise YurutmeHata("işlem çok büyük")
            sim = await self.rpc.call("simulateTransaction", [base64.b64encode(bytes(tx)).decode(), {
                "encoding": "base64", "sigVerify": False, "replaceRecentBlockhash": True, "commitment": "processed"}])
            v = (sim or {}).get("value") or {}
            if not v:
                raise YurutmeHata("v2 simülasyon yanıtı yok")
            if v.get("err"):
                raise YurutmeHata(f"v2 simülasyon hatası: {str(v.get('err'))[:120]}", "simulasyon")
            cu = min(1_400_000, int(int(v.get("unitsConsumed") or 300_000) * 1.15) + CU_PAY)
            tx = kur(cu)
            j["_v2"] = True
            return j, (tx, son)
        finally:
            if not bh.done():
                bh.cancel()

    async def _takas(self, tur: str, giris: str, cikis: str, ham: int, mint: str, sol_degeri: float,
                     pozisyon_id: int | None, kat: float = 1.0, min_cikis: int | None = None,
                     kayma_bps: int | None = None) -> dict:
        bps = int(self.ayar.get("spot.alim_kayma_bps" if tur == "alim" else "spot.satis_kayma_bps"))
        if kayma_bps and tur != "alim":
            bps = max(bps, int(kayma_bps))      # 11 Kas: tekrar eden çıkış denemelerinde genişletilmiş kayma
        if tur == "alim":
            # 10 Kas: alım_kayma_bps (800) yalnız teklif parametresiydi ama gerçek işlemde zincirdeki alt sınır oluyor: fiyat
            # bandını geçen alım, gönderim anında %8 daha pahalıya dolabiliyordu. Gerçek alımın kendi (dar) sınırı.
            bps = min(bps, int(self.ayar.get("spot.gercek_alim_kayma_bps") or bps))
        if tur == "koruma":
            bps = int(self.ayar.get("spot.koruma_kayma_bps") or 50)      # 7 Ara: SOL <-> USDC derin havuz; memecoin kayması değil
        bahsis = int(self.ayar.get("spot.sender_bahsis_lamport") or BAHSIS_LAMPORT)
        kurulan = None
        if self.ayar.get("spot.jup_v2") is not False:
            try:
                q, kurulan = await self._kur_v2(giris, cikis, ham, bps, sol_degeri, kat, self.sender_kotu < 3, min_cikis)
                self.say["v2"] = self.say.get("v2", 0) + 1
            except YurutmeHata as e:
                if e.kod == "bant":
                    raise
                self.say["v2_hata"] = self.say.get("v2_hata", 0) + 1
                log.info("Jupiter v2 kurulamadı (%s) - v1 yolu", str(e)[:120])
            except Exception as e:  # noqa: BLE001
                self.say["v2_hata"] = self.say.get("v2_hata", 0) + 1
                log.info("Jupiter v2 kurulamadı (%s: %s) - v1 yolu", type(e).__name__, str(e)[:100])
        kote = USDC if USDC in (giris, cikis) and mint != USDC else None      # v3: karşı para USDC ise dolum onunla okunur
        if kurulan:
            sender = self.sender_kotu < 3
            return await self._gonder_kayit(tur, q, kurulan, sender, bahsis, mint, pozisyon_id, kote)
        for kur_deneme in range(3):
            q = await self.jup.teklif(giris, cikis, ham, bps)
            # 10 Kas: masa bandı / fiyat etkisini KENDİ aldığı teklifte denetliyor, burada ise yeni bir teklif alınıp o gönderiliyordu
            # (arada 2 Jupiter isteği daha; token yeni %3 koşmuşken saniyeler). Gönderilecek teklif çağıranın alt sınırının
            # (min_cikis: band tavanındaki fiyattan alınacak token) altındaysa işlem HİÇ gönderilmez.
            if min_cikis and int(q.get("outAmount") or 0) < int(min_cikis):
                raise YurutmeHata(f"gönderilecek teklif bandı aştı ({int(q.get('outAmount') or 0)} < {int(min_cikis)})", "bant")
            yeni = _bant_kayma(q, bps, min_cikis)
            if yeni is None:
                break
            bps = yeni
        else:
            raise YurutmeHata("zincirdeki alt sınır bant tavanına oturtulamadı", "bant")
        kurulan = await self._kur_sender(q, sol_degeri, kat) if self.sender_kotu < 3 else None
        sender = kurulan is not None
        if not kurulan:
            kurulan = await self._kur_swap(q, sol_degeri, kat)
        return await self._gonder_kayit(tur, q, kurulan, sender, bahsis, mint, pozisyon_id, kote)

    async def _gonder_kayit(self, tur, q, kurulan, sender, bahsis, mint, pozisyon_id, kote: str | None = None) -> dict:
        tx, son_gecerli = kurulan
        imza = str(tx.signatures[0])
        tel = base64.b64encode(bytes(tx)).decode()
        iid = self.db.ekle("islem", dict(pozisyon_id=pozisyon_id, ts=time.time(), tur=f"tx_{tur}", gercek=1, imza=imza,
                                         durum="gonderiliyor", ham={"mint": mint, "son_gecerli": son_gecerli,
                                                                    "teklif_cikis": q.get("outAmount"),
                                                                    "sender": sender, "v2": bool(q.get("_v2")),
                                                                    "bahsis_lamport": bahsis if sender else 0,
                                                                    **({"kote": kote} if kote else {})}))
        self.ucusta.add(iid)
        self.say["gonderilen"] += 1
        try:
            r = await self._gonder_bekle(iid, imza, tel, son_gecerli, mint, sender, bahsis=bahsis, kote=kote)
            if sender:
                self.say["sender"] += 1
                self.sender_kotu = self.sender_kotu + 1 if r["durum"] == "suresi_doldu" else 0
            r["teklif_cikis"] = int(q.get("outAmount") or 0)
            return r
        finally:
            self.ucusta.discard(iid)

    async def _gonder_sender(self, tel: str):
        """10 Kas: yanıt okunuyor. Sender bahşişi/öncelik ücretini beğenmezse HTTP 400 + JSON-RPC hatası döner (SWQOS-only en az
        5.000 lamport bahşiş; belge: helius.dev/docs/sending-transactions/sender); önceden yanıt atılıyordu, hızlı yol sessizce
        kapalı kalabilirdi. Hata sayılır (say['sender_hata']) ve ilk birkaçı kayda yazılır; işlem yine normal RPC'den de gider."""
        k = _anahtar(self.ayar.get("anahtar.helius_rpc") or "")
        try:
            r = await self.c.post(f"{SENDER}?swqos_only=true" + (f"&api-key={k}" if k else ""), json={
                "jsonrpc": "2.0", "id": 1, "method": "sendTransaction",
                "params": [tel, {"encoding": "base64", "skipPreflight": True, "maxRetries": 0}]}, timeout=5)
            hata = None
            try:
                hata = (r.json() or {}).get("error")
            except ValueError:
                hata = r.text[:120] if r.status_code >= 400 else None
            if hata or r.status_code >= 400:
                self.say["sender_hata"] = self.say.get("sender_hata", 0) + 1
                if self.say["sender_hata"] <= 3 or self.say["sender_hata"] % 50 == 0:
                    log.warning("Helius Sender işlemi kabul etmedi (HTTP %s, %d. kez): %s", r.status_code,
                                self.say["sender_hata"], str(hata)[:160])
        except Exception:  # noqa: BLE001
            pass

    async def _durum(self, imza: str):
        r = await self.rpc.call("getSignatureStatuses", [[imza], {"searchTransactionHistory": True}])
        return ((r or {}).get("value") or [None])[0]

    def _isaretle(self, iid: int, durum: str, sonuc: dict | None = None, hata: str | None = None):
        eski = self.db.one("SELECT ham FROM islem WHERE id=?", (iid,)) or {}
        ham = json.loads(eski.get("ham") or "{}")
        if sonuc:
            ham["sonuc"] = sonuc
        if hata:
            ham["hata"] = hata
        self.db.x("UPDATE islem SET durum=?, ham=?, ucret=COALESCE(?, ucret) WHERE id=?",
                  (durum, json.dumps(ham), (sonuc or {}).get("ucret"), iid))

    async def _gonder_bekle(self, iid, imza, tel, son_gecerli, mint, sender, bahsis: int = BAHSIS_LAMPORT,
                            kote: str | None = None) -> dict:
        t0 = time.time()
        son_gonder = son_yukseklik = 0.0
        while time.time() - t0 < 90:
            hizli = time.time() - t0 < 10
            if time.time() - son_gonder >= (0.5 if hizli else 2.0):
                son_gonder = time.time()
                if sender:
                    asyncio.ensure_future(self._gonder_sender(tel))
                try:
                    await self.rpc.call("sendTransaction", [tel, {"encoding": "base64", "skipPreflight": True,
                                                                  "maxRetries": 0}], tries=1)
                except Exception:  # noqa: BLE001
                    pass
            await asyncio.sleep(0.5 if hizli else 2.0)
            try:
                st = await self._durum(imza)
            except Exception:  # noqa: BLE001
                continue
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                if st.get("err"):
                    self._isaretle(iid, "basarisiz", hata=str(st["err"]))
                    self.say["basarisiz"] += 1
                    return {"durum": "basarisiz", "islem_id": iid, "hata": str(st["err"])}
                tx = await self.rpc.tx(imza, tries=8)
                d = kendi_dolum(tx, self.cuzdan.adres, mint, kote) if tx else None
                if not d:
                    self._isaretle(iid, "belirsiz", hata="onaylandı ama dolum okunamadı")
                    self.say["belirsiz"] += 1
                    return {"durum": "belirsiz", "islem_id": iid}
                _bahsis_ekle(d, sender, bahsis)
                d["sure"] = time.time() - t0
                d["imza"] = imza
                self._isaretle(iid, "tamam", sonuc=d)
                self.say["tamam"] += 1
                return {"durum": "tamam", "islem_id": iid, "sonuc": d}
            if son_gecerli and time.time() - son_yukseklik >= 2:
                son_yukseklik = time.time()
                try:
                    h = await self.rpc.call("getBlockHeight", [{"commitment": "confirmed"}])
                except Exception:  # noqa: BLE001
                    h = None
                if st is None and h and h > son_gecerli + SON_MARJ:
                    # 23 Kas (Neon denetimi): 'süresi doldu' demeden önce işlemin kendisi her sağlayıcıda aranır; bulunursa ya da
                    # okunamazsa belirsiz kalır (mutabakat çözer) — zincire girmiş alım iptal sayılmasın.
                    try:
                        if await self._tx_her_yerde(imza):
                            break
                    except Exception:  # noqa: BLE001
                        break
                    self._isaretle(iid, "suresi_doldu")
                    self.say["basarisiz"] += 1
                    return {"durum": "suresi_doldu", "islem_id": iid}
        self._isaretle(iid, "belirsiz")
        self.say["belirsiz"] += 1
        return {"durum": "belirsiz", "islem_id": iid}

    async def alim(self, mint: str, sol: float, pozisyon_id: int | None = None, min_cikis: int | None = None) -> dict:
        """min_cikis: gönderilecek teklifin vermesi gereken en az token (ham birim); altındaysa YurutmeHata kod='bant'."""
        bal = await self.bakiye()
        if self.birim == "USDC":
            # v3: 'sol' parametresi hesap birimi tutarıdır (USDC). SOL yalnız gaz: ağ ücreti + bahşiş + yeni token hesabı kirası.
            gaz = float(self.ayar.get("spot.gaz_min_sol") or 0.02)
            if bal is None or bal < gaz:
                raise YurutmeHata(f"gaz için yetersiz SOL ({bal or 0:.4f} < {gaz:g} SOL)", "bakiye")
            ub = await self.kote_bakiye()
            if ub is None or ub < sol:
                raise YurutmeHata(f"yetersiz bakiye ({ub or 0:.2f} USDC)", "bakiye")
            return await self._takas("alim", USDC, mint, int(sol * 1e6), mint, self._sol_degeri(sol, "USDC"), pozisyon_id,
                                     min_cikis=min_cikis)
        rez = float(self.ayar.get("boyut.rezerv_sol"))
        if bal is None or bal - sol - 0.004 < rez:
            raise YurutmeHata(f"yetersiz bakiye ({bal or 0:.4f} SOL)", "bakiye")
        return await self._takas("alim", WSOL, mint, int(sol * 1e9), mint, sol, pozisyon_id, min_cikis=min_cikis)

    async def satim(self, mint: str, miktar: float | None, sol_tahmin: float, pozisyon_id: int | None = None,
                    kat: float = 1.0, kayma_bps: int | None = None, birim: str | None = None) -> dict:
        """miktar=None -> cüzdandaki tamamı. kayma_bps: satış kayma sınırı (varsayılandan küçükse varsayılan).
        birim (v3): pozisyonun hesap birimi (yoksa geçerli ayar); USDC ise token USDC'ye satılır ve sol_tahmin USDC tutarıdır."""
        birim = birim or self.birim
        hesaplar = []
        for deneme in range(3):
            hesaplar = [t for t in await self.tokenlar() if t["mint"] == mint]
            if sum(t["ham"] for t in hesaplar) > 0:
                break
            await asyncio.sleep(2)
        var_ham = sum(t["ham"] for t in hesaplar)
        var_ui = sum(t["miktar"] for t in hesaplar)
        if var_ham <= 0:
            raise YurutmeHata("cüzdanda bu token yok", "token_yok")
        ham = var_ham if miktar is None or miktar >= var_ui * 0.999 else int(var_ham * miktar / var_ui)
        return await self._takas("satim", mint, USDC if birim == "USDC" else WSOL, ham, mint,
                                 self._sol_degeri(sol_tahmin, birim), pozisyon_id, kat, kayma_bps=kayma_bps)

    async def koruma_takas(self, hedef: str, ham: int) -> dict:
        """7 Ara (spot/koruma.py): hedef 'usdc' -> ham lamport SOL USDC'ye; 'sol' -> ham (6 ondalık) USDC SOL'e. Dolum mint=USDC
        ile okunur: sonuc['miktar'] USDC değişimi, sonuc['sol'] SOL değişimi (ağ ücreti dahil)."""
        if hedef == "usdc":
            bal = await self.bakiye()
            rez = float(self.ayar.get("boyut.rezerv_sol"))
            if bal is None or bal - ham / 1e9 < rez:
                raise YurutmeHata(f"yetersiz bakiye ({bal or 0:.4f} SOL)", "bakiye")
            return await self._takas("koruma", WSOL, USDC, int(ham), USDC, ham / 1e9, None)
        return await self._takas("koruma", USDC, WSOL, int(ham), USDC, self._sol_degeri(ham / 1e6, "USDC"), None)

    # ------------------------------------------------------------------ basit işlemler
    BASIT_CU_FIYAT = 20_000        # 19 Kas: mikrolamport/CU; ~200k CU'luk basit işlemde ≤ 0,000004 SOL (yoğun ağda takılmasın)

    BASIT_CU_AKTAR = 2_000         # 19 Kas (2. inceleme): CU sınırı yokken ağ ix başına 200k CU varsayıp öncelik ücretini ona göre
    BASIT_CU_IX = 15_000           # kesiyordu (tamamını çekme 'yetersiz bakiye' ile düşüyordu) -> kesin sınır

    @classmethod
    def oncelik_lamport(cls, cu: int) -> int:
        return -(-int(cu) * cls.BASIT_CU_FIYAT // 1_000_000)

    async def _basit(self, tur: str, ixs: list, notlar: dict, cu: int | None = None) -> dict:
        from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
        from solders.hash import Hash
        from solders.message import Message
        from solders.transaction import Transaction
        kp = self.cuzdan.kp
        # 19 Kas (dış inceleme): SOL çekimi / kira iadesi öncelik ücretsiz gidiyordu (yoğunlukta takılıyordu)
        cu = int(cu or (2_000 + self.BASIT_CU_IX * len(ixs)))
        ixs = [set_compute_unit_limit(cu), set_compute_unit_price(self.BASIT_CU_FIYAT)] + list(ixs)
        info = (await self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))["value"]
        h = Hash.from_string(info["blockhash"])
        tx = Transaction([kp], Message.new_with_blockhash(ixs, kp.pubkey(), h), h)
        imza = str(tx.signatures[0])
        tel = base64.b64encode(bytes(tx)).decode()
        iid = self.db.ekle("islem", dict(ts=time.time(), tur=f"tx_{tur}", gercek=1, imza=imza, durum="gonderiliyor",
                                         ham={**notlar, "son_gecerli": int(info.get("lastValidBlockHeight") or 0)}))
        self.ucusta.add(iid)          # 19 Kas: çekim / kira iadesi uçuştayken mutabakat ve diğer işler beklesin
        try:
            return await self._basit_gonder(iid, imza, tel)
        finally:
            self.ucusta.discard(iid)

    async def _basit_gonder(self, iid: int, imza: str, tel: str) -> dict:
        t0, ilk = time.time(), True
        while time.time() - t0 < 60:
            try:
                await self.rpc.call("sendTransaction", [tel, {"encoding": "base64", "skipPreflight": False,
                                                              "maxRetries": 2}], tries=1)
            except Exception as e:  # noqa: BLE001
                # 12 Kas: yeniden gönderimde 'yetersiz bakiye' ilk gönderimin zincire girdiğini gösterebilir -> durum okunur
                if "insufficient" in str(e).lower() and ilk:
                    self._isaretle(iid, "basarisiz", hata=str(e)[:200])
                    raise YurutmeHata(str(e)[:200], "bakiye") from e
            ilk = False
            await asyncio.sleep(2)
            try:
                st = await self._durum(imza)
            except Exception:  # noqa: BLE001 — 11 Kas: RPC hatası çağrıyı patlatıp işlemi 'gonderiliyor'da bırakmasın
                st = None
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                d = "basarisiz" if st.get("err") else "tamam"
                self._isaretle(iid, d, hata=str(st.get("err")) if st.get("err") else None)
                return {"durum": d, "imza": imza, "islem_id": iid}
        self._isaretle(iid, "belirsiz")
        return {"durum": "belirsiz", "imza": imza, "islem_id": iid}

    async def aktar(self, hedef: str, sol: float | None, tamami: bool = False, ek: dict | None = None) -> dict:
        """SOL gönder. sol=None ve tamami=True -> hesapta tam 0 bırakır. Rezerv korunur (tamami değilse).
        ek: işlem notuna eklenir (11 Kas: cekim_id -> belirsiz kalan çekim tekrar gönderilmez, sonradan kayda geçer)."""
        from solders.pubkey import Pubkey
        from solders.system_program import TransferParams, transfer
        hp = Pubkey.from_string(hedef)
        if not hp.is_on_curve():
            raise YurutmeHata("hedef bir cüzdan adresi değil (program adresi)", "hedef")
        if hedef == self.cuzdan.adres:
            raise YurutmeHata("hedef botun kendi adresi", "hedef")
        r = await self.rpc.call("getBalance", [self.cuzdan.adres, {"commitment": "confirmed"}])
        bal = int(((r or {}).get("value") or 0))
        ucret = AKTARIM_UCRET + self.oncelik_lamport(self.BASIT_CU_AKTAR)   # 19 Kas: imza ücreti + öncelik ücreti
        if tamami:
            lam = bal - ucret
        else:
            lam = int(round((sol or 0) * 1e9))
            kalan = bal - lam - ucret
            if kalan < int(float(self.ayar.get("boyut.rezerv_sol")) * 1e9) or 0 < kalan < KIRA_MIN:
                raise YurutmeHata("rezerv/kira sınırı: bu kadar gönderilemez", "bakiye")
        if lam < 1_000_000:
            raise YurutmeHata("tutar çok küçük (en az 0,001 SOL)", "tutar")
        return await self._basit("aktarim", [transfer(TransferParams(from_pubkey=self.cuzdan.kp.pubkey(), to_pubkey=hp,
                                                                     lamports=lam))], {"hedef": hedef, "lamport": lam, **(ek or {})},
                                 cu=self.BASIT_CU_AKTAR)

    async def bos_hesaplari_kapat(self, haric: set[str]) -> float:
        """Boş token hesaplarını kapatıp kirayı geri alır. Döner: geri alınan SOL (tahmini)."""
        from solders.instruction import AccountMeta, Instruction
        from solders.pubkey import Pubkey
        haric = set(haric) | {USDC}          # v3: boş USDC hesabı kapatılmaz (kasa hesabı; yatırma taraması onu izler)
        bos = [t for t in await self.tokenlar() if t["ham"] == 0 and t["mint"] not in haric]
        geri = 0.0
        own = self.cuzdan.kp.pubkey()
        for i in range(0, len(bos), 8):
            parca = bos[i:i + 8]
            ixs = []
            for t in parca:
                if t["program"] == TOKEN_2022 and t["vergi_tutulan"]:
                    ixs.append(Instruction(Pubkey.from_string(TOKEN_2022), bytes([26, 4]), [
                        AccountMeta(Pubkey.from_string(t["mint"]), False, True),
                        AccountMeta(Pubkey.from_string(t["hesap"]), False, True)]))
                ixs.append(Instruction(Pubkey.from_string(t["program"]), bytes([9]), [
                    AccountMeta(Pubkey.from_string(t["hesap"]), False, True), AccountMeta(own, False, True),
                    AccountMeta(own, True, False)]))
            try:
                r = await self._basit("kira_iade", ixs, {"hesap": [t["hesap"] for t in parca]})
                if r["durum"] == "tamam":
                    geri += 0.00203928 * len(parca) - 0.000005
            except Exception as e:  # noqa: BLE001
                log.warning("boş hesap kapatma: %s", e)
        return geri

    async def deneme(self, sol: float = 0.01) -> dict:
        """Gerçeğe geçiş öncesi deneme: JUP al -> hemen sat -> boş hesabı kapat. Sonuç raporu.
        USDC kasada tutar USDC'dir (çağıran 1 USDC verir) ve 'maliyet' USDC bakiyesi farkıdır; SOL gaz harcaması ayrıca raporlanır."""
        t0 = time.time()
        if self.birim == "USDC":
            once, gaz0 = await self.kote_bakiye(), await self.bakiye()
            a = await self.alim(TEST_MINT, sol)
            if a["durum"] != "tamam":
                return {"ok": False, "adim": "alim", "sonuc": a}
            await asyncio.sleep(2)
            s = await self.satim(TEST_MINT, None, sol, birim="USDC")
            if s["durum"] != "tamam":
                return {"ok": False, "adim": "satim", "sonuc": s}
            await asyncio.sleep(2)
            kira = await self.bos_hesaplari_kapat({USDC})
            sonra, gaz1 = await self.kote_bakiye(), await self.bakiye()
            return {"ok": a["sonuc"].get("kote") is not None and s["sonuc"].get("kote") is not None, "birim": "USDC",
                    "harcanan": sol, "maliyet_usdc": round((once or 0) - (sonra or 0), 6),
                    "gaz_sol": round((gaz0 or 0) - (gaz1 or 0), 6), "kira_geri": kira,
                    "alim_sn": round(a["sonuc"].get("sure", 0), 2), "satim_sn": round(s["sonuc"].get("sure", 0), 2),
                    "toplam_sn": round(time.time() - t0, 1)}
        once = await self.bakiye()
        a = await self.alim(TEST_MINT, sol)
        if a["durum"] != "tamam":
            return {"ok": False, "adim": "alim", "sonuc": a}
        await asyncio.sleep(2)
        s = await self.satim(TEST_MINT, None, sol)
        if s["durum"] != "tamam":
            return {"ok": False, "adim": "satim", "sonuc": s}
        await asyncio.sleep(2)
        kira = await self.bos_hesaplari_kapat(set())
        sonra = await self.bakiye()
        return {"ok": True, "harcanan": sol, "maliyet_sol": round((once or 0) - (sonra or 0), 6), "kira_geri": kira,
                "alim_sn": round(a["sonuc"].get("sure", 0), 2), "satim_sn": round(s["sonuc"].get("sure", 0), 2),
                "toplam_sn": round(time.time() - t0, 1)}

    async def _tx_her_yerde(self, imza: str):
        """23 Kas (Neon denetimi, doğrulandı): Bolusum.tx tek sağlayıcıya soruyordu; o sağlayıcı null dönerse (indeks gecikmesi)
        zincire girmiş işlem 'yok' sayılabiliyordu. Bütün sağlayıcılara sırayla sorulur; biri bulursa döner, hepsi 'yok' derse
        None, herhangi biri HATA verirse (okunamadı) hata fırlatır -> çağıran karar vermez."""
        uclar, gorulen = [], set()
        for ad in ("ana", "ikinci", "arsiv"):
            r = getattr(self.rpc, ad, None)
            if r is not None and id(r) not in gorulen and (not hasattr(r, "url_fn") or r.url_fn()):
                gorulen.add(id(r))
                uclar.append(r)
        if not uclar:
            return await self.rpc.tx(imza, hata=True)
        hata = None
        for r in uclar:
            try:
                tx = await r.tx(imza, 2, True)
            except Exception as e:  # noqa: BLE001
                hata = e
                continue
            if tx:
                return tx
        if hata is not None:
            raise hata
        return None

    async def mutabakat(self):
        """'belirsiz' / 'gonderiliyor' kalmış gerçek işlemleri zincirden sonuçlandırır (uçuştakiler hariç)."""
        for r in self.db.q("SELECT id, imza, ham, ts, durum FROM islem WHERE gercek=1"
                           " AND durum IN ('gonderiliyor','belirsiz')"):
            if r["id"] in self.ucusta or not r["imza"]:
                continue
            try:
                st = await self._durum(r["imza"])
            except Exception:  # noqa: BLE001
                continue
            ham = json.loads(r["ham"] or "{}")
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                if st.get("err"):
                    self._isaretle(r["id"], "basarisiz", hata=str(st["err"]))
                    continue
                if not ham.get("mint"):
                    self._isaretle(r["id"], "tamam", sonuc={"not": "basit işlem"})
                    continue
                tx = await self.rpc.tx(r["imza"])
                d = kendi_dolum(tx, self.cuzdan.adres, ham["mint"], ham.get("kote")) if tx else None
                if not d:
                    # 24 Eki: takas onaylı ama dolum okunamadı -> 'tamam' yazılmaz (yoksa satış 0 gelirle kapanıyordu);
                    # belirsiz kalır, sonraki turda yeniden okunur
                    if r["durum"] != "belirsiz":
                        self._isaretle(r["id"], "belirsiz", hata="onaylandı ama dolum okunamadı")
                    continue
                _bahsis_ekle(d, ham.get("sender"), ham.get("bahsis_lamport", BAHSIS_LAMPORT))
                d["imza"] = r["imza"]
                self._isaretle(r["id"], "tamam", sonuc=d)
            elif st is None and time.time() - r["ts"] > 300:
                # 10 Kas: yalnız duvar saatine (300 sn) bakılıyordu; RPC'nin işlemi henüz göstermediği / geçmiş aramasının
                # takıldığı durumda zincire GİRMİŞ alım 'süresi doldu' sayılıp pozisyon iptal edilebilir, token sahipsiz kalırdı.
                # Artık işlemin geçerlilik bloğu da geçmiş olmalı; blok yüksekliği okunamıyorsa ya da geçerlilik bilgisi yoksa
                # 15 dk beklenir (blockhash ~150 blok ≈ 1–1,5 dk geçerlidir).
                son_gecerli = int(ham.get("son_gecerli") or 0)
                try:
                    h = await self.rpc.call("getBlockHeight", [{"commitment": "finalized"}]) if son_gecerli else None
                except Exception:  # noqa: BLE001
                    h = None
                # 12 Kas: geçerlilik bloğu biliniyorsa YALNIZ okunan blok yüksekliği karar verir (duvar saati değil); kota
                # dolunca yedek RPC işlemi null gösterebiliyor, 15 dk sonra zincire girmiş çekim yeniden gönderiliyordu.
                # Ayrıca işaretlemeden önce işlemin kendisi bir kez daha aranır.
                if (h and h > son_gecerli + SON_MARJ) if son_gecerli else time.time() - r["ts"] > 900:
                    if time.time() - self._bulundu.get(r["imza"], 0) < 600:
                        continue                  # 10 dk içinde zincirde bulundu: yeniden aranmaz (kota)
                    try:
                        # 19 Kas (2. inceleme): Rpc.tx RPC hatasında None dönüyordu -> 'okunamadı' ile 'zincirde yok' karışıp
                        # zincire girmiş çekim 'suresi_doldu' sayılabiliyor, yeniden gönderilebiliyordu. hata=True: hata fırlatır.
                        bulundu = await self._tx_her_yerde(r["imza"])
                    except Exception:  # noqa: BLE001
                        continue                  # okunamadı: karar sonraki tura
                    if bulundu and isinstance(bulundu, dict) and bulundu.get("meta") is not None:
                        # 19 Kas (dış inceleme): durum ucu None dönerken işlem zincirde bulunuyorsa önceden yalnız zaman damgası
                        # yazılıyor, kayıt sonsuza dek 'belirsiz' kalıyordu -> işlemin kendisinden sonuçlandırılır.
                        hata_z = ((bulundu.get("meta") or {}).get("err")) if isinstance(bulundu, dict) else None
                        if hata_z:
                            self._isaretle(r["id"], "basarisiz", hata=str(hata_z))
                            continue
                        if not ham.get("mint"):
                            self._isaretle(r["id"], "tamam", sonuc={"not": "basit işlem (zincirden bulundu)"})
                            continue
                        d = kendi_dolum(bulundu, self.cuzdan.adres, ham["mint"], ham.get("kote"))
                        if d:
                            _bahsis_ekle(d, ham.get("sender"), ham.get("bahsis_lamport", BAHSIS_LAMPORT))
                            d["imza"] = r["imza"]
                            self._isaretle(r["id"], "tamam", sonuc=d)
                            continue
                        self._bulundu[r["imza"]] = time.time()
                        if len(self._bulundu) > 500:
                            self._bulundu.clear()
                    elif bulundu:                 # bulundu ama meta okunamadı: eski davranış (10 dk sonra yeniden bakılır)
                        self._bulundu[r["imza"]] = time.time()
                        if len(self._bulundu) > 500:
                            self._bulundu.clear()
                    else:
                        self._isaretle(r["id"], "suresi_doldu")

    async def kapat(self):
        await self.c.aclose()


def _bahsis_ekle(d: dict, sender, lamport: int = BAHSIS_LAMPORT) -> None:
    """Sender bahşişi ağ ücretine (meta.fee) dahil değil ama cüzdandan çıkar: ücrete eklenir (sim de bahsis_sol'u
    ücrette sayar). Yoksa alımda kiraya karışıyor, sim ile gerçek karşılaştırması tutmuyordu."""
    if sender:
        d["ucret"] = (d.get("ucret") or 0) + (lamport or BAHSIS_LAMPORT) / 1e9


def _tutulan(hesap: dict | None) -> int:
    info = (((hesap or {}).get("data") or {}).get("parsed") or {}).get("info") or {}
    for e in info.get("extensions") or []:
        if isinstance(e, dict) and e.get("extension") == "transferFeeAmount":
            try:
                return int((e.get("state") or {}).get("withheldAmount") or 0)
            except (TypeError, ValueError):
                return 0
    return 0


__all__ = ["Yurutucu", "YurutmeHata", "TeklifHata"]
