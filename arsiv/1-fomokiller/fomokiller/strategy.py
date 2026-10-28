"""Strateji sabitleri ve küçük yardımcılar (v6: karar beyinde — bkz. brain.py; burada sadece ortak tanımlar).

Geçmiş: v1–v4 tek tip kurallar (5 dk, 30 dk, 2x ana para...) 1–3 günlük veriyle seçildi, hiçbiri sonrasında tutmadı.
v5 (8 Ekim 2026): kuralı insan seçmez, laboratuvar verisi seçer. Kanıt: data/reports/*.md
"""
from __future__ import annotations

import time

VERSION = "v5"                # beyin sürümü (meta strategy_since: bu sürümün başladığı an)
ORDER_MERGE_SEC = 90          # aynı token'a bu kadar sn içindeki parçalı alımlar tek emir sayılır
MIN_TRADER_USD = 1000.0       # "kopyalanabilir emir" eşiği (sadece trader profilindeki bilgi sütunu için)
STOP_BLACKLIST_H = 24         # stop olan token'a bu kadar saat yeniden girilmez


def policy_of(p) -> str:
    """Pozisyonun çıkış politikası: 'arm:<yöntem>' (katı) | 'exp:<yöntem>' (keşif) | 'lab'."""
    try:
        return p["policy"] or "quick"
    except (KeyError, IndexError):
        return "quick"


def order_usd(db, trader_id: int, mint: str, ts: float, usd: float | None, sid: int | None = None) -> float | None:
    """Trader'ın bu alım dahil, aynı token'a son ORDER_MERGE_SEC içinde yaptığı alımların $ toplamı (parçalı emir).
    sid verilirse ondan ÖNCE kaydedilen alımlar sayılır (aynı bloktaki parçalar dahil)."""
    if usd is None:
        return None
    if sid is not None:
        r = db.one("SELECT COALESCE(SUM(usd),0) s FROM signals WHERE trader_id=? AND mint=? AND side='buy' AND "
                   "id<? AND ts>=? AND ts<=?", (trader_id, mint, sid, ts - ORDER_MERGE_SEC, ts))
    else:
        r = db.one("SELECT COALESCE(SUM(usd),0) s FROM signals WHERE trader_id=? AND mint=? AND side='buy' AND "
                   "ts>=? AND ts<?", (trader_id, mint, ts - ORDER_MERGE_SEC, ts - 1e-6))
    return float(usd) + float(r["s"] or 0)


def count_copyable(buys) -> int:
    """Kopyalanabilir emir sayısı: buys = [(mint, ts, usd), ...]; aynı token'a ORDER_MERGE_SEC içindeki alımlar tek
    emir sayılır, toplamı MIN_TRADER_USD'yi geçen emirler sayılır (profil bilgisi)."""
    last: dict = {}
    n = 0
    for mint, ts, usd in sorted(buys, key=lambda b: b[1] or 0):
        o = last.get(mint)
        if o is not None and (ts or 0) - o[1] <= ORDER_MERGE_SEC:
            was = o[0] >= MIN_TRADER_USD
            o[0] += usd or 0
            o[1] = ts or 0
            if not was and o[0] >= MIN_TRADER_USD:
                n += 1
        else:
            last[mint] = [usd or 0, ts or 0]
            if (usd or 0) >= MIN_TRADER_USD:
                n += 1
    return n


def since(db) -> float:
    """Bu strateji sürümünün başladığı an (meta strategy_since); yoksa şimdi yazılır."""
    v = db.get_meta("strategy_since")
    if v and db.get_meta("strategy_version") == VERSION:
        return float(v)
    now = time.time()
    old_v = db.get_meta("strategy_version")
    if v and old_v:
        db.set_meta(f"strategy_since_{old_v}", v)
    db.set_meta("strategy_since", now)
    db.set_meta("strategy_version", VERSION)
    return now
