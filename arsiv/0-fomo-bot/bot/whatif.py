"""'Ne olurdu' analizi: kapanmış pozisyonların izlendiği süre boyunca gördüğü en düşük / en yüksek değerlerden,
farklı stop-loss seviyelerinde sonucun ne olacağını TAHMİN eder. Sadece bilgilendirme amaçlıdır.

Varsayımlar (sade tutmak için):
- Stop-loss yalnızca ana para çıkarılmadan önce geçerlidir; bu yüzden 'min_ratio_pre' (o dönemdeki en düşük
  toplam değer / maliyet) kullanılır. Seviyeye dokunan pozisyon tam o seviyeden kapanmış sayılır (ani düşüşte
  gerçekte biraz daha kötü olabilir).
- Gerçekte stop olan bir pozisyon için DAHA GEVŞEK seviyede ne olacağı bilinmez (stop olduktan sonra izlenmedi);
  kötümser varsayım: o seviyeye de inerdi.
"""
from __future__ import annotations

LEVELS = (20, 30, 40, 50, 60)


def _usd(v: float) -> str:
    return f"{'+' if v >= 0 else '-'}${abs(v):,.2f}"


def simulate(rows, level: float | None, current: float) -> tuple[float, int]:
    """level=None -> stop-loss kapalı. Dönüş: (toplam K/Z $, stop olan sayısı)."""
    total, stopped = 0.0, 0
    for p in rows:
        cost = p["cost_usd"] or 0
        actual = p["pnl_usd"] or 0
        was_stop = p["exit_reason"] == "stop_loss"
        if level is None:
            # kapalıyken: gerçekte stop olanların sonrası bilinmiyor -> kötümser: değeri sıfıra yakın
            total += -cost if was_stop else actual
            continue
        thr = 1 - level / 100
        hit = (p["min_ratio_pre"] is not None and p["min_ratio_pre"] <= thr) or (was_stop and level >= current)
        if hit:
            total += -cost * level / 100
            stopped += 1
        else:
            total += actual if not was_stop else -cost * current / 100
    return total, stopped


def build_whatif_message(store, cfg) -> str:
    rows = store.db.execute("SELECT * FROM positions WHERE status='closed' AND min_ratio_pre IS NOT NULL").fetchall()
    cur = float(cfg.risk.stop_loss_pct)
    if not rows:
        return ("🔬 <b>Ne olurdu analizi</b>\n\nHenüz yeterli veri yok: en düşük/en yüksek değer kaydı yeni eklendi; "
                "bundan sonra kapanan pozisyonlar analize girecek. Birkaç gün sonra tekrar dene.")
    lines = ["🔬 <b>Ne olurdu analizi</b> (tahmini)", f"{len(rows)} kapanmış pozisyon üzerinden", "",
             "<b>Stop-loss seviyesine göre toplam K/Z:</b>"]
    actual_total = sum(p["pnl_usd"] or 0 for p in rows)
    results = []
    for lv in sorted(set(LEVELS) | {int(cur) if cur == int(cur) else cur}):
        tot, n = simulate(rows, lv, cur)
        results.append((lv, tot))
        mark = " ← şu anki" if lv == cur else ""
        lines.append(f"• %{lv:g}: {_usd(tot)} ({n} stop){mark}")
    best = max(results, key=lambda x: x[1])
    lines += ["", f"Gerçekleşen: {_usd(actual_total)}"]
    if best[0] != cur and best[1] > actual_total + 1:
        lines.append(f"💡 Bu veride en iyi sonuç %{best[0]:g} stop ile ({_usd(best[1])}).")
    else:
        lines.append("💡 Şu anki stop-loss bu veride iyi görünüyor.")
    # Zirveden geri verilen kâr: kârlı kapananların gördüğü en yüksek değer ile çıkış arasındaki fark
    win = [p for p in rows if (p["pnl_usd"] or 0) > 0 and p["max_ratio"]]
    if win:
        gave = sum((p["max_ratio"] - (1 + p["pnl_usd"] / p["cost_usd"])) * p["cost_usd"] for p in win)
        peak = sum(p["max_ratio"] for p in win) / len(win)
        lines += ["", f"📈 Kârlı kapanan {len(win)} işlemin ortalama zirvesi: {peak:.1f}x maliyet",
                  f"Zirveden çıkışa kadar geri verilen toplam: {_usd(-gave) if gave > 0 else _usd(0)}"]
    if len(rows) < 30:
        lines.append(f"\n<i>Not: {len(rows)} işlem az; 30+ işlemden sonra daha güvenilir olur.</i>")
    return "\n".join(lines)
