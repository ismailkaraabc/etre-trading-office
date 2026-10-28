"""Sahte fiyatlarla uçtan uca senaryo (internet/API anahtarı gerekmez)."""
from __future__ import annotations

import copy
import time

from .engine import Engine
from .pricing import MockPricer
from .report import build_report
from .store import Store


async def run_demo_store(cfg):
    """Mock fiyatlarla tüm senaryoları (kâr, stop-loss, take-profit, honeypot, tekrar) çalıştırır.
    (store, cfg) döner; GUI bundan hem tabloları hem metin raporunu üretir."""
    cfg = copy.deepcopy(cfg)
    cfg.fomo.traders = ["alice", "bob"]
    cfg.sim.extra_latency_sec = 0
    store = Store(":memory:")
    pricer = MockPricer()
    eng = Engine(cfg, store, pricer)
    n = [0]

    def alert(trader, kind, mint, sym, usd=200):
        n[0] += 1
        return {"type": "alert", "alertType": kind, "eventId": f"e{n[0]}", "trader": trader,
                "token": sym, "tokenAddress": mint, "chain": "solana", "usdValue": usd,
                "ts": int(time.time() * 1000)}

    for m in ("AAA", "BBB", "CCC", "DDD", "EEE"):
        pricer.mid[m] = 1.0
    pricer.fail_sell.add("CCC")  # honeypot

    await eng.on_alert(alert("alice", "buy", "AAA", "AAA"))
    pricer.mid["AAA"] = 1.5
    await eng.on_alert(alert("alice", "sell", "AAA", "AAA"))       # kârla kapanır
    await eng.on_alert(alert("bob", "buy", "BBB", "BBB"))
    pricer.mid["BBB"] = 0.6
    await eng.check_positions()                                     # stop-loss
    await eng.on_alert(alert("bob", "buy", "CCC", "CCC"))           # satılamaz -> atlanır
    await eng.on_alert(alert("alice", "buy", "DDD", "DDD", usd=10))  # çok küçük -> atlanır
    dup = alert("alice", "buy", "EEE", "EEE")
    await eng.on_alert(dup)
    await eng.on_alert(dup)                                         # tekrar -> yok sayılır
    pricer.mid["EEE"] = 2.5
    await eng.check_positions()                                     # take-profit
    return store, cfg


async def run_demo(cfg) -> str:
    store, cfg = await run_demo_store(cfg)
    return build_report(store, cfg)
