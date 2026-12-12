r"""2 Ara: pump.fun / PumpSwap alımının bildirim loglarından çözülmesi (zincir/izleyici.pump_hizli). Ağ yok.
Çalıştırma: .venv\Scripts\python.exe -X utf8 tests\test_2ara_pump_hizli.py"""
from __future__ import annotations

import base64
import hashlib
import struct
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from etre2.zincir.izleyici import AMM_PROG, PUMP_PROG, pump_hizli  # noqa: E402
from etre2.zincir.pumpakis import _B58  # noqa: E402

GECEN, KALAN = 0, []


def ok(k, ad):
    global GECEN
    if k:
        GECEN += 1
    else:
        KALAN.append(ad)
        print("BAŞARISIZ:", ad)


def b58d(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    b = n.to_bytes(32, "big")
    return b


W = "6gBq2J7rg3x2ic1de6QBSXq5WLfuaLfswGz7tvmKkz6P"
X = "6k78AbasGMFFrhG95Pj6jQbqkVt7FQMhVgemxJovWKR6"
MINT = "So11111111111111111111111111111111111111112"


def trade(mint, user, sol, tok, alim, ts=1796195890):
    d = hashlib.sha256(b"event:TradeEvent").digest()[:8] + b58d(mint) + struct.pack("<QQ", sol, tok) + bytes([1 if alim else 0]) \
        + b58d(user) + struct.pack("<q", ts) + b"\0" * 64
    return "Program data: " + base64.b64encode(d).decode()


def amm(pool, user, tok, lam, alim, ts=1796195890):
    ad = "BuyEvent" if alim else "SellEvent"
    f = [ts, tok, 0, 0, 0, 0, 0, lam] + [0] * 6
    d = hashlib.sha256(f"event:{ad}".encode()).digest()[:8] + struct.pack("<q13Q", *f) + b"\0" * (120 - 8 - 112) + b58d(pool) + b58d(user) + b"\0" * 64
    return "Program data: " + base64.b64encode(d).decode()


def main():
    L = [f"Program {PUMP_PROG} invoke [1]", trade(MINT, W, 50_000_000, 2_000_000_000, True)]
    r = pump_hizli(L, W)
    ok(r and r["mint"] == MINT and abs(r["miktar"] - 2000) < 1e-9 and abs(r["sol"] - 0.05) < 1e-12, f"eğri alımı ({r})")
    ok(pump_hizli(L, X) is None, "başka kullanıcının olayı -> None")
    ok(pump_hizli(L + ["Log truncated"], W) is None, "log kesik -> None")
    ok(pump_hizli([f"Program {PUMP_PROG} invoke [1]", trade(MINT, W, 5, 5, False)], W) is None, "satış -> None (eski yol)")
    ok(pump_hizli(L + [trade(MINT, W, 5, 5, False)], W) is None, "aynı işlemde satış da var -> None")
    r = pump_hizli([f"Program {AMM_PROG} invoke [1]", amm(X, W, 716_412_933, 54_801_084, True)], W)
    ok(r and r.get("pool") == X and r["token_ham"] == 716_412_933 and abs(r["sol"] - 0.054801084) < 1e-12, f"PumpSwap alımı ({r})")
    ok(pump_hizli(["Program 11111111111111111111111111111111 invoke [1]"], W) is None, "pump programı yok -> None")
    sahte = "SahteProgram1111111111111111111111111111111"
    ok(pump_hizli([f"Program {PUMP_PROG} invoke [1]", f"Program {PUMP_PROG} success",
                   f"Program {sahte} invoke [1]", trade(MINT, W, 50_000_000, 2_000_000_000, True), f"Program {sahte} success"], W) is None,
       "güvenlik: başka programın yazdığı sahte olay reddedilir")
    ok(pump_hizli([f"Program {PUMP_PROG} invoke [1]", f"Program {PUMP_PROG} success",
                   trade(MINT, W, 50_000_000, 2_000_000_000, True)], W) is None, "güvenlik: çağrı bittikten sonraki satır reddedilir")
    r = pump_hizli([f"Program {sahte} invoke [1]", f"Program {AMM_PROG} invoke [2]", "Program Tokenkeg invoke [3]",
                    "Program Tokenkeg success", amm(X, W, 5_000_000, 1_000_000, True), f"Program {AMM_PROG} success",
                    f"Program {sahte} success"], W)
    ok(r and r.get("pool") == X, f"iç çağrıda (CPI) gerçek PumpSwap olayı kabul edilir ({r})")


main()
print(f"{GECEN} test geçti, {len(KALAN)} başarısız")
sys.exit(1 if KALAN else 0)
