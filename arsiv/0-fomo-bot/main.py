"""fomo kopya-trade SİMÜLASYON botu.

  python main.py demo     -> sahte verilerle uçtan uca deneme (internet/API anahtarı gerekmez)
  python main.py run      -> canlı: fomoapi.io alert'lerini dinler, kağıt üzerinde işlem yapar
  python main.py report   -> şimdiye kadarki sonuçları gösterir
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time

from bot.config import load_config
from bot.engine import Engine
from bot.demo import run_demo
from bot.notifier import build_notifier
from bot.pricing import build_pricer
from bot.report import build_report
from bot.sources import FomoAlertSource
from bot.store import Store


async def cmd_run(cfg):
    if not cfg.api_key:
        sys.exit(f"HATA: {cfg.fomo.api_key_env} tanımlı değil (.env dosyasına ekleyin).")
    if not cfg.fomo.traders:
        sys.exit("HATA: config.yaml içinde fomo.traders boş. Takip edilecek en az bir trader handle'ı yazın.")

    store = Store(cfg.sim.db_path)
    pricer = build_pricer(cfg)
    notifier = build_notifier(cfg)
    engine = Engine(cfg, store, pricer, notifier=notifier)
    source = FomoAlertSource(cfg.fomo.ws_url, cfg.api_key, cfg.fomo.traders, cfg.fomo.chains)
    tasks: set[asyncio.Task] = set()

    async def consume():
        async for alert in source.stream():
            t = asyncio.create_task(engine.on_alert(alert))
            tasks.add(t)
            t.add_done_callback(tasks.discard)

    logging.info("SİMÜLASYON modu: gerçek işlem YOK. Takip: %s", ", ".join(cfg.fomo.traders))
    monitor = asyncio.create_task(engine.monitor_loop())
    try:
        await consume()
    finally:
        monitor.cancel()
        await pricer.aclose()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["run", "report", "demo"])
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config)

    if args.command == "report":
        print(build_report(Store(cfg.sim.db_path), cfg))
    elif args.command == "demo":
        logging.getLogger().setLevel(logging.WARNING)
        print(asyncio.run(run_demo(cfg)))
    else:
        try:
            asyncio.run(cmd_run(cfg))
        except KeyboardInterrupt:
            print("\nDurduruldu. Sonuçlar için: python main.py report")


if __name__ == "__main__":
    main()
