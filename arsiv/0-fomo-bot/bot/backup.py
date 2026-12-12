"""Günlük otomatik yedek: simülasyon veritabanı (tüm geçmiş, karne) ve cüzdan listesi data/backups/ altına
tarihli kopyalanır, son 7 gün saklanır. sqlite3'ün yedekleme API'si bot çalışırken bile tutarlı kopya alır."""
from __future__ import annotations

import asyncio
import logging
import shutil
import sqlite3
import time
from pathlib import Path

log = logging.getLogger("backup")


def backup_now(db_path: str, keep: int = 7, now: float | None = None) -> Path | None:
    src = Path(db_path)
    if not src.exists():
        return None
    folder = src.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d", time.localtime(now or time.time()))
    dest = folder / f"sim-{stamp}.db"
    with sqlite3.connect(str(src)) as s, sqlite3.connect(str(dest)) as d:
        s.backup(d)
    wallets = src.parent / "wallets.json"
    if wallets.exists():
        shutil.copy2(wallets, folder / f"wallets-{stamp}.json")
    for pattern in ("sim-*.db", "wallets-*.json"):
        files = sorted(folder.glob(pattern))
        for old in files[:-keep]:
            try:
                old.unlink()
            except OSError:
                pass
    return dest


class DailyBackup:
    META_KEY = "last_backup"

    def __init__(self, cfg, store, now=time.time, sleep=asyncio.sleep):
        self.cfg, self.store, self.now, self.sleep = cfg, store, now, sleep

    async def run(self):
        if self.cfg.sim.db_path == ":memory:":
            return
        while True:
            last = float(self.store.get_meta(self.META_KEY) or 0)
            wait = last + 24 * 3600 - self.now()
            if wait > 0:
                await self.sleep(min(wait, 3600))
                continue
            try:
                dest = await asyncio.to_thread(backup_now, self.cfg.sim.db_path, 7, self.now())
                self.store.set_meta(self.META_KEY, str(self.now()))
                if dest:
                    log.info("Günlük yedek alındı: %s (son 7 gün saklanıyor)", dest.name)
            except Exception as e:  # noqa: BLE001
                log.warning("yedek alınamadı: %s", e)
                await self.sleep(3600)
