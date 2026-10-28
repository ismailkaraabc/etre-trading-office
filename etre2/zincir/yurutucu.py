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

from . import TOKEN, TOKEN_2022, WSOL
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

    # ------------------------------------------------------------------ okuma
    async def bakiye(self) -> float | None:
        if not self.cuzdan.var():
            return None
        r = await self.rpc.call("getBalance", [self.cuzdan.adres, {"commitment": "confirmed"}])
        return ((r or {}).get("value") or 0) / 1e9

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
            ixs.append(transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=Pubkey.from_string(
                random.choice(SENDER_BAHSIS)), lamports=BAHSIS_LAMPORT)))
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

    async def _takas(self, tur: str, giris: str, cikis: str, ham: int, mint: str, sol_degeri: float,
                     pozisyon_id: int | None, kat: float = 1.0) -> dict:
        bps = int(self.ayar.get("spot.alim_kayma_bps" if tur == "alim" else "spot.satis_kayma_bps"))
        q = await self.jup.teklif(giris, cikis, ham, bps)
        kurulan = await self._kur_sender(q, sol_degeri, kat) if self.sender_kotu < 3 else None
        sender = kurulan is not None
        if not kurulan:
            kurulan = await self._kur_swap(q, sol_degeri, kat)
        tx, son_gecerli = kurulan
        imza = str(tx.signatures[0])
        tel = base64.b64encode(bytes(tx)).decode()
        iid = self.db.ekle("islem", dict(pozisyon_id=pozisyon_id, ts=time.time(), tur=f"tx_{tur}", gercek=1, imza=imza,
                                         durum="gonderiliyor", ham={"mint": mint, "son_gecerli": son_gecerli,
                                                                    "teklif_cikis": q.get("outAmount"),
                                                                    "sender": sender}))
        self.ucusta.add(iid)
        self.say["gonderilen"] += 1
        try:
            r = await self._gonder_bekle(iid, imza, tel, son_gecerli, mint, sender)
            if sender:
                self.say["sender"] += 1
                self.sender_kotu = self.sender_kotu + 1 if r["durum"] == "suresi_doldu" else 0
            r["teklif_cikis"] = int(q.get("outAmount") or 0)
            return r
        finally:
            self.ucusta.discard(iid)

    async def _gonder_sender(self, tel: str):
        k = _anahtar(self.ayar.get("anahtar.helius_rpc") or "")
        try:
            await self.c.post(f"{SENDER}?swqos_only=true" + (f"&api-key={k}" if k else ""), json={
                "jsonrpc": "2.0", "id": 1, "method": "sendTransaction",
                "params": [tel, {"encoding": "base64", "skipPreflight": True, "maxRetries": 0}]}, timeout=5)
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

    async def _gonder_bekle(self, iid, imza, tel, son_gecerli, mint, sender) -> dict:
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
                d = kendi_dolum(tx, self.cuzdan.adres, mint) if tx else None
                if not d:
                    self._isaretle(iid, "belirsiz", hata="onaylandı ama dolum okunamadı")
                    self.say["belirsiz"] += 1
                    return {"durum": "belirsiz", "islem_id": iid}
                _bahsis_ekle(d, sender)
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
                    self._isaretle(iid, "suresi_doldu")
                    self.say["basarisiz"] += 1
                    return {"durum": "suresi_doldu", "islem_id": iid}
        self._isaretle(iid, "belirsiz")
        self.say["belirsiz"] += 1
        return {"durum": "belirsiz", "islem_id": iid}

    async def alim(self, mint: str, sol: float, pozisyon_id: int | None = None) -> dict:
        bal = await self.bakiye()
        rez = float(self.ayar.get("boyut.rezerv_sol"))
        if bal is None or bal - sol - 0.004 < rez:
            raise YurutmeHata(f"yetersiz bakiye ({bal or 0:.4f} SOL)", "bakiye")
        return await self._takas("alim", WSOL, mint, int(sol * 1e9), mint, sol, pozisyon_id)

    async def satim(self, mint: str, miktar: float | None, sol_tahmin: float, pozisyon_id: int | None = None,
                    kat: float = 1.0) -> dict:
        """miktar=None -> cüzdandaki tamamı."""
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
        return await self._takas("satim", mint, WSOL, ham, mint, sol_tahmin, pozisyon_id, kat)

    # ------------------------------------------------------------------ basit işlemler
    async def _basit(self, tur: str, ixs: list, notlar: dict) -> dict:
        from solders.hash import Hash
        from solders.message import Message
        from solders.transaction import Transaction
        kp = self.cuzdan.kp
        info = (await self.rpc.call("getLatestBlockhash", [{"commitment": "confirmed"}]))["value"]
        h = Hash.from_string(info["blockhash"])
        tx = Transaction([kp], Message.new_with_blockhash(ixs, kp.pubkey(), h), h)
        imza = str(tx.signatures[0])
        tel = base64.b64encode(bytes(tx)).decode()
        iid = self.db.ekle("islem", dict(ts=time.time(), tur=f"tx_{tur}", gercek=1, imza=imza, durum="gonderiliyor",
                                         ham={**notlar, "son_gecerli": int(info.get("lastValidBlockHeight") or 0)}))
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                await self.rpc.call("sendTransaction", [tel, {"encoding": "base64", "skipPreflight": False,
                                                              "maxRetries": 2}], tries=1)
            except Exception as e:  # noqa: BLE001
                if "insufficient" in str(e).lower():
                    self._isaretle(iid, "basarisiz", hata=str(e)[:200])
                    raise YurutmeHata(str(e)[:200], "bakiye") from e
            await asyncio.sleep(2)
            st = await self._durum(imza)
            if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                d = "basarisiz" if st.get("err") else "tamam"
                self._isaretle(iid, d, hata=str(st.get("err")) if st.get("err") else None)
                return {"durum": d, "imza": imza, "islem_id": iid}
        self._isaretle(iid, "belirsiz")
        return {"durum": "belirsiz", "imza": imza, "islem_id": iid}

    async def aktar(self, hedef: str, sol: float | None, tamami: bool = False) -> dict:
        """SOL gönder. sol=None ve tamami=True -> hesapta tam 0 bırakır. Rezerv korunur (tamami değilse)."""
        from solders.pubkey import Pubkey
        from solders.system_program import TransferParams, transfer
        hp = Pubkey.from_string(hedef)
        if not hp.is_on_curve():
            raise YurutmeHata("hedef bir cüzdan adresi değil (program adresi)", "hedef")
        if hedef == self.cuzdan.adres:
            raise YurutmeHata("hedef botun kendi adresi", "hedef")
        r = await self.rpc.call("getBalance", [self.cuzdan.adres, {"commitment": "confirmed"}])
        bal = int(((r or {}).get("value") or 0))
        if tamami:
            lam = bal - AKTARIM_UCRET
        else:
            lam = int(round((sol or 0) * 1e9))
            kalan = bal - lam - AKTARIM_UCRET
            if kalan < int(float(self.ayar.get("boyut.rezerv_sol")) * 1e9) or 0 < kalan < KIRA_MIN:
                raise YurutmeHata("rezerv/kira sınırı: bu kadar gönderilemez", "bakiye")
        if lam < 1_000_000:
            raise YurutmeHata("tutar çok küçük (en az 0,001 SOL)", "tutar")
        return await self._basit("aktarim", [transfer(TransferParams(from_pubkey=self.cuzdan.kp.pubkey(), to_pubkey=hp,
                                                                     lamports=lam))], {"hedef": hedef, "lamport": lam})

    async def bos_hesaplari_kapat(self, haric: set[str]) -> float:
        """Boş token hesaplarını kapatıp kirayı geri alır. Döner: geri alınan SOL (tahmini)."""
        from solders.instruction import AccountMeta, Instruction
        from solders.pubkey import Pubkey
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
        """Gerçeğe geçiş öncesi deneme: JUP al -> hemen sat -> boş hesabı kapat. Sonuç raporu."""
        t0 = time.time()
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
                d = kendi_dolum(tx, self.cuzdan.adres, ham["mint"]) if tx else None
                if not d:
                    # 24 Eki: takas onaylı ama dolum okunamadı -> 'tamam' yazılmaz (yoksa satış 0 gelirle kapanıyordu);
                    # belirsiz kalır, sonraki turda yeniden okunur
                    if r["durum"] != "belirsiz":
                        self._isaretle(r["id"], "belirsiz", hata="onaylandı ama dolum okunamadı")
                    continue
                _bahsis_ekle(d, ham.get("sender"))
                d["imza"] = r["imza"]
                self._isaretle(r["id"], "tamam", sonuc=d)
            elif time.time() - r["ts"] > 300:
                self._isaretle(r["id"], "suresi_doldu")

    async def kapat(self):
        await self.c.aclose()


def _bahsis_ekle(d: dict, sender) -> None:
    """Sender bahşişi ağ ücretine (meta.fee) dahil değil ama cüzdandan çıkar: ücrete eklenir (sim de bahsis_sol'u
    ücrette sayar). Yoksa alımda kiraya karışıyor, sim ile gerçek karşılaştırması tutmuyordu."""
    if sender:
        d["ucret"] = (d.get("ucret") or 0) + BAHSIS_LAMPORT / 1e9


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
