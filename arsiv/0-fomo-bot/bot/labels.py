"""Motorun ürettiği iç durum/neden kodlarının Türkçe karşılıkları.

GUI (Sonuçlar/Pozisyonlar tabloları) ve Telegram bildirimleri aynı sözlüğü
kullanır ki ikisi arasında tutarsızlık olmasın.
"""
from __future__ import annotations

REASON_LABELS = {
    "trader_sold": "Trader sattı", "stop_loss": "Stop-loss", "take_profit": "Take-profit",
    "max_hold_time": "Azami süre doldu", "unsellable_writeoff": "Satılamadı (0'a yazıldı)",
    "manual": "Elle kapatıldı", "trailing_stop": "Zirveden düştü (kâr koruma)", "trader_sold_partial": "Trader kısmen sattı",
    "partial_too_small": "Kısmi satış çok küçük", "moonbag_hold": "Kalan kısım tutuluyor",
    "no_position": "Pozisyon yok",
    "already_open": "Bu tokende zaten pozisyon var", "already_pending": "Zaten işleniyor",
    "cooldown": "Yeniden giriş bekleme süresi", "recent_stop": "Bu token yakında stop oldu", "max_positions": "Azami pozisyon sayısı doldu",
    "daily_loss_limit": "Günlük zarar limiti doldu", "insufficient_cash": "Yetersiz bakiye",
    "no_quote": "Fiyat alınamadı", "entry_slippage": "Giriş kayması çok yüksek",
    "no_sell_route": "Satış rotası yok (honeypot şüphesi)", "round_trip_loss": "Al-sat maliyeti çok yüksek",
    "trader_exited_before_entry": "Trader girmeden çıktı", "trader_size_small": "Trader'ın işlemi çok küçük",
    "size_too_small": "Pozisyon tutarı çok küçük", "too_late": "Alım geç ulaştı (akıştan)", "stale_alert": "Eski alarm (tekrar/gecikmeli)",
}


def label(code: str | None) -> str:
    return REASON_LABELS.get(code or "", code or "-")
