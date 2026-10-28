"""Gerçek yolun KURU testi — hiçbir işlem gönderilmez.
1) Hyperliquid: örnek emir eylemini imzala, imzadan adresi geri çıkar, kaldıraç cüzdanıyla aynı mı?
2) Solana: 0,01 SOL -> JUP takasını Sender yoluyla kur (teklif + swap-instructions + bahşiş + ALT), RPC'de simüle et.
"""
import asyncio
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from eth_account import Account  # noqa: E402
from eth_account.messages import encode_typed_data  # noqa: E402

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB  # noqa: E402
from etre2.fiyat import Fiyat  # noqa: E402
from etre2.hl import borsa  # noqa: E402
from etre2.zincir import WSOL  # noqa: E402
from etre2.zincir.cuzdan import EvmCuzdan, SolanaCuzdan  # noqa: E402
from etre2.zincir.jupiter import Jupiter  # noqa: E402
from etre2.zincir.rpc import GENEL, Bolusum, Rpc  # noqa: E402
from etre2.zincir.yurutucu import TEST_MINT, Yurutucu  # noqa: E402


def hl_test():
    ec = EvmCuzdan()
    eylem = {"type": "order", "orders": [{"a": 0, "b": True, "p": borsa.tel(60000.0), "s": borsa.tel(0.0002),
                                          "r": False, "t": {"limit": {"tif": "Ioc"}}}], "grouping": "na"}
    n = 1792440000000
    imza = borsa.l1_imza(ec.hesap, eylem, n)
    ajan = {"source": "a", "connectionId": borsa.eylem_hash(eylem, n)}
    veri = {"domain": {"chainId": 1337, "name": "Exchange", "verifyingContract": borsa.SIFIR, "version": "1"},
            "types": {"Agent": [{"name": "source", "type": "string"}, {"name": "connectionId", "type": "bytes32"}],
                      "EIP712Domain": [{"name": "name", "type": "string"}, {"name": "version", "type": "string"},
                                       {"name": "chainId", "type": "uint256"}, {"name": "verifyingContract", "type": "address"}]},
            "primaryType": "Agent", "message": ajan}
    geri = Account.recover_message(encode_typed_data(full_message=veri),
                                   vrs=(imza["v"], int(imza["r"], 16), int(imza["s"], 16)))
    print("HL imza: imzalayan", geri, "cüzdan", ec.adres, "EŞLEŞTİ" if geri == ec.adres else "UYUŞMADI")
    return geri == ec.adres


async def sol_test():
    a = Ayar()
    db = DB()
    helius = Rpc(lambda: a.get("anahtar.helius_rpc"), "helius")
    rpc2 = Rpc(lambda: a.get("anahtar.rpc2_http"), "rpc2")
    rpc = Bolusum(helius, rpc2, Rpc(lambda: GENEL, "genel", yedek=None))
    jup = Jupiter(a)
    f = Fiyat(db, jup, rpc)
    y = Yurutucu(a, db, rpc, jup, SolanaCuzdan(), f)
    q = await jup.teklif(WSOL, TEST_MINT, int(0.01 * 1e9), 800)
    print("teklif: 0,01 SOL ->", int(q["outAmount"]) / 1e6, "JUP")
    kur = await y._kur_sender(q, 0.01, 1.0)
    if not kur:
        print("Sender kurulamadı")
        return False
    tx, son = kur
    tel = base64.b64encode(bytes(tx)).decode()
    r = await rpc.call("simulateTransaction", [tel, {"encoding": "base64", "sigVerify": False,
                                                     "replaceRecentBlockhash": True, "commitment": "confirmed"}])
    v = (r or {}).get("value") or {}
    print("simülasyon:", "HATA " + str(v.get("err")) if v.get("err") else "GEÇTİ", "| CU", v.get("unitsConsumed"),
          "| boyut", len(bytes(tx)), "bayt")
    for k in (jup, f, y):
        await k.kapat()
    await rpc.kapat()
    return not v.get("err")


if __name__ == "__main__":
    import logging; logging.basicConfig(level=logging.INFO)
    a = hl_test()
    b = asyncio.run(sol_test())
    sys.exit(0 if a and b else 1)
