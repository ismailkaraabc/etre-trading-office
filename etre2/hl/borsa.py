"""Hyperliquid GERÇEK emir katmanı (yalnız kaldıraç 'gercek' modunda; simülasyonda çağrılmaz).

İmza: L1 eylemi msgpack + nonce -> keccak -> "phantom agent" EIP-712 (domain Exchange, chainId 1337) — resmi
Python SDK ile aynı şema. Piyasa emri = IOC limit (orta fiyat ± kayma). Fiyat 5 anlamlı basamak ve
(6 − szDecimals) ondalık; boy szDecimals'e yuvarlanır. Gerçek para ilk kez 'Gerçeğe geç' deneme emriyle doğrulanır.
"""
from __future__ import annotations

import json
import logging
import time
from decimal import Decimal

import httpx

from . import BORSA

log = logging.getLogger("hl.borsa")
SIFIR = "0x0000000000000000000000000000000000000000"


def tel(x: float) -> str:
    """SDK float_to_wire: 8 ondalık, sondaki sıfırlar atılır (değer önceden borsa kuralına yuvarlanmış olmalı)."""
    r = f"{x:.8f}"
    if r == "-0.00000000":
        r = "0.00000000"
    n = Decimal(r).normalize()
    return f"{n:f}"


def fiyat_yuvarla(px: float, sz_ondalik: int) -> float:
    return round(float(f"{px:.5g}"), max(0, 6 - sz_ondalik))


def boy_yuvarla(sz: float, sz_ondalik: int) -> float:
    return round(sz, sz_ondalik)


def eylem_hash(eylem: dict, nonce: int) -> bytes:
    import msgpack
    from eth_utils import keccak
    veri = msgpack.packb(eylem) + nonce.to_bytes(8, "big") + b"\x00"
    return keccak(veri)


def l1_imza(hesap, eylem: dict, nonce: int) -> dict:
    from eth_account.messages import encode_typed_data
    from eth_utils import to_hex
    ajan = {"source": "a", "connectionId": eylem_hash(eylem, nonce)}
    veri = {"domain": {"chainId": 1337, "name": "Exchange", "verifyingContract": SIFIR, "version": "1"},
            "types": {"Agent": [{"name": "source", "type": "string"}, {"name": "connectionId", "type": "bytes32"}],
                      "EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                                       {"name": "chainId", "type": "uint256"},
                                       {"name": "verifyingContract", "type": "address"}]},
            "primaryType": "Agent", "message": ajan}
    s = hesap.sign_message(encode_typed_data(full_message=veri))
    return {"r": to_hex(s.r), "s": to_hex(s.s), "v": s.v}


def kullanici_imza(hesap, eylem: dict, tipler: list[dict], ana_tip: str) -> dict:
    from eth_account.messages import encode_typed_data
    from eth_utils import to_hex
    eylem = {**eylem, "signatureChainId": "0xa4b1", "hyperliquidChain": "Mainnet"}
    veri = {"domain": {"name": "HyperliquidSignTransaction", "version": "1", "chainId": 42161,
                       "verifyingContract": SIFIR},
            "types": {ana_tip: tipler, "EIP712Domain": [
                {"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}]},
            "primaryType": ana_tip, "message": eylem}
    s = hesap.sign_message(encode_typed_data(full_message=veri))
    return eylem, {"r": to_hex(s.r), "s": to_hex(s.s), "v": s.v}


class Borsa:
    def __init__(self, cuzdan, hl):
        self.cuzdan, self.hl = cuzdan, hl
        self.c = httpx.AsyncClient(timeout=20, headers={"Content-Type": "application/json"})
        self.evren: dict[str, tuple[int, int, int]] = {}     # coin -> (index, szDecimals, maxLeverage)

    async def evren_yukle(self):
        uni, _ = await self.hl.meta()
        self.evren = {u["name"]: (i, int(u.get("szDecimals") or 0), int(u.get("maxLeverage") or 1))
                      for i, u in enumerate(uni) if not u.get("isDelisted")}

    async def _gonder(self, eylem: dict, imza: dict, nonce: int) -> dict:
        r = await self.c.post(BORSA, content=json.dumps({"action": eylem, "nonce": nonce, "signature": imza,
                                                         "vaultAddress": None}))
        try:
            j = r.json()
        except ValueError:
            j = {"status": "err", "response": r.text[:200]}
        if j.get("status") != "ok":
            raise RuntimeError(f"HL borsa: {str(j.get('response'))[:200]}")
        return j

    async def kaldirac_ayarla(self, coin: str, kaldirac: int, capraz: bool = False):
        if not self.evren:
            await self.evren_yukle()
        idx, _, mx = self.evren[coin]
        eylem = {"type": "updateLeverage", "asset": idx, "isCross": capraz, "leverage": int(max(1, min(kaldirac, mx)))}
        n = int(time.time() * 1000)
        return await self._gonder(eylem, l1_imza(self.cuzdan.hesap, eylem, n), n)

    async def piyasa(self, coin: str, alis: bool, boy: float, kayma: float = 0.01, azalt: bool = False) -> dict:
        """IOC piyasa emri. Döner: {dolan_boy, ort_fiyat, durum, ham}."""
        if not self.evren:
            await self.evren_yukle()
        idx, szd, _ = self.evren[coin]
        mid = await self.hl.mid(coin)
        if not mid:
            raise RuntimeError(f"{coin} fiyatı yok")
        px = fiyat_yuvarla(mid * (1 + kayma if alis else 1 - kayma), szd)
        sz = boy_yuvarla(boy, szd)
        if sz <= 0:
            raise RuntimeError("boy sıfır")
        emir = {"a": idx, "b": alis, "p": tel(px), "s": tel(sz), "r": azalt, "t": {"limit": {"tif": "Ioc"}}}
        eylem = {"type": "order", "orders": [emir], "grouping": "na"}
        n = int(time.time() * 1000)
        j = await self._gonder(eylem, l1_imza(self.cuzdan.hesap, eylem, n), n)
        st = (((j.get("response") or {}).get("data") or {}).get("statuses") or [{}])[0]
        if "filled" in st:
            f = st["filled"]
            return {"durum": "tamam", "dolan_boy": float(f.get("totalSz") or 0), "ort_fiyat": float(f.get("avgPx") or 0),
                    "ham": st}
        return {"durum": "dolmadi", "ham": st}

    async def cek(self, hedef_evm: str, usd: float) -> dict:
        """USDC'yi Arbitrum'daki EVM adresine çek (withdraw3). Ücret ~1 $."""
        n = int(time.time() * 1000)
        eylem, imza = kullanici_imza(self.cuzdan.hesap, {"type": "withdraw3", "destination": hedef_evm,
                                                         "amount": tel(round(usd, 2)), "time": n},
                                     [{"name": "hyperliquidChain", "type": "string"},
                                      {"name": "destination", "type": "string"},
                                      {"name": "amount", "type": "string"}, {"name": "time", "type": "uint64"}],
                                     "HyperliquidTransaction:Withdraw")
        return await self._gonder(eylem, imza, n)

    async def deneme(self) -> dict:
        """Gerçeğe geçiş denemesi: en küçük boyda BTC long aç (~11 $) ve hemen kapat."""
        await self.evren_yukle()
        mid = await self.hl.mid("BTC")
        _, szd, _ = self.evren["BTC"]
        boy = max(10 ** -szd, round(11.5 / mid, szd))
        t0 = time.time()
        a = await self.piyasa("BTC", True, boy)
        if a["durum"] != "tamam":
            return {"ok": False, "adim": "açılış", "sonuc": a}
        k = await self.piyasa("BTC", False, a["dolan_boy"], azalt=True)
        return {"ok": k["durum"] == "tamam", "acilis": a.get("ort_fiyat"), "kapanis": k.get("ort_fiyat"),
                "boy": a["dolan_boy"], "sn": round(time.time() - t0, 1)}

    async def kapat(self):
        await self.c.aclose()
