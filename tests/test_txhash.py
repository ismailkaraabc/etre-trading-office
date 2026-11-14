"""5 Kas: FOMO alarm txHash'inden cüzdan bağlama — ilk imzacı FOMO aktarıcısı, trader ikincisi (önceden hiç bağlanmıyordu)."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etre2.ayar import Ayar  # noqa: E402
from etre2.db import DB, SEMA  # noqa: E402
from etre2.trader import Kayit  # noqa: E402
from etre2.zincir import FOMO_ROLE  # noqa: E402
from etre2.zincir.eslesme import CuzdanEslesme  # noqa: E402

S = {"ok": 0, "hata": 0}
TRADER, MINT = "T" * 44, "M" * 44


def ok(k, ad):
    S["ok" if k else "hata"] += 1
    if not k:
        print("BAŞARISIZ:", ad)


def takas_tx(cuzdan):
    return {"meta": {"err": None, "preBalances": [0, 0], "postBalances": [0, 0], "preTokenBalances": [
        {"owner": cuzdan, "mint": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "uiTokenAmount": {"uiAmount": 100.0, "amount": "100000000", "decimals": 6}}],
        "postTokenBalances": [{"owner": cuzdan, "mint": MINT, "uiTokenAmount": {"uiAmount": 5.0, "amount": "5000000", "decimals": 6}}]},
        "blockTime": 1, "transaction": {"message": {"accountKeys": [
            {"pubkey": FOMO_ROLE, "signer": True, "writable": True}, {"pubkey": cuzdan, "signer": True, "writable": True},
            {"pubkey": MINT, "signer": False, "writable": False}]}}}


class Rpc:
    def __init__(self):
        self.n = 0

    async def tx(self, imza):
        self.n += 1
        return takas_tx(TRADER)


class Kesif:
    def __init__(self, m):
        self.m = m

    def _cuzdan_bagla(self, t, w, kanit=False):
        self.m.db.x("UPDATE trader SET cuzdan=? WHERE id=?", (w, t["id"]))
        self.m.kayit.yenile()


class M:
    def __init__(self, td):
        self.ayar = Ayar(Path(td) / "settings.json")
        self.db = DB(Path(td) / "t.db", SEMA)
        self.kayit = Kayit(self.db)
        self.rpc = Rpc()
        self.kesif = Kesif(self)
        self.kadro = {}


async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        m = M(td)
        t = m.kayit.ekle("spot", "fomo:ali", "ali", None, "fomo")
        tid = t["id"] if isinstance(t, dict) else t
        e = CuzdanEslesme(m)
        a = {"txHash": "imza", "chain": "solana", "tokenAddress": MINT, "alertType": "buy", "ts": 1}
        for _ in range(3):
            e.akis(a, m.kayit.get(tid), 2000.0)
        await asyncio.sleep(0.05)
        ok(m.kayit.get(tid).get("cuzdan") == TRADER, f"trader cüzdanı bağlandı ({m.kayit.get(tid).get('cuzdan')})")
        ok(m.rpc.n == 1, f"aynı trader için tek RPC ({m.rpc.n})")
        t2 = m.kayit.ekle("spot", "fomo:veli", "veli", None, "fomo")
        tid2 = t2["id"] if isinstance(t2, dict) else t2
        await e._imzadan(tid2, "imza", "B" * 44)
        ok(not m.kayit.get(tid2).get("cuzdan"), "başka mint: bağlanmaz")
        m.rpc.tx = lambda imza: asyncio.sleep(0, takas_tx(FOMO_ROLE))
        await e._imzadan(tid2, "imza", MINT)
        ok(m.kayit.get(tid2).get("cuzdan") != FOMO_ROLE, "aktarıcı asla cüzdan olmaz")
    print(f"{S['ok']} geçti, {S['hata']} başarısız")
    return S["hata"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(asyncio.run(main()))
