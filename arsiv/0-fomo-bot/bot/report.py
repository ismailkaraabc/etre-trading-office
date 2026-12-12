"""Simülasyon raporu: trader bazında gerçekçi kopya-trade sonuçları.

`report_data()` yapılandırılmış sayıları döner (GUI tabloları bundan beslenir).
`build_report()` aynı veriyi düz metne çevirir (komut satırı / demo çıktısı için)."""
from __future__ import annotations

from .config import Config
from .store import Store

MIN_TRADES_FOR_VERDICT = 30


def report_data(store: Store, cfg: Config) -> dict:
    db = store.db
    start = cfg.sim.start_balance_usd
    cash = store.cash(start)
    open_pos = store.open_positions()
    # NOT: burada realized_usd EKLENMEZ - cash() zaten moonbag'den önceden çekilen tutarı içeriyor
    # (bkz. Store.cash: open_cost = cost_usd - realized_usd). Aksi halde çift sayım olur.
    open_value = sum((p["last_mark_usd"] if p["last_mark_usd"] is not None else p["cost_usd"]) for p in open_pos)
    equity = cash + open_value
    closed = db.execute("SELECT * FROM positions WHERE status='closed'").fetchall()

    by_trader = []
    for r in db.execute(
        "SELECT trader, COUNT(*) n, SUM(pnl_usd>0) wins, SUM(pnl_usd) pnl, SUM(cost_usd) cost,"
        " AVG(entry_slip_pct) slip, AVG(latency_sec) lat,"
        " SUM(CASE WHEN pnl_usd>0 THEN pnl_usd ELSE 0 END) gp,"
        " SUM(CASE WHEN pnl_usd<0 THEN -pnl_usd ELSE 0 END) gl"
        " FROM positions WHERE status='closed' GROUP BY trader ORDER BY pnl DESC"
    ).fetchall():
        by_trader.append({
            "trader": r["trader"], "n": r["n"], "wins": r["wins"], "win_pct": r["wins"] / r["n"] * 100,
            "pnl": r["pnl"], "pnl_pct": r["pnl"] / r["cost"] * 100 if r["cost"] else 0.0,
            "slip": r["slip"], "lat": r["lat"], "pf": (r["gp"] / r["gl"]) if r["gl"] else None,
        })

    by_chain = []
    for r in db.execute(
        "SELECT chain, COUNT(*) n, SUM(pnl_usd) pnl, AVG(entry_slip_pct) slip"
        " FROM positions WHERE status='closed' GROUP BY chain ORDER BY pnl DESC"
    ).fetchall():
        by_chain.append({"chain": r["chain"], "n": r["n"], "pnl": r["pnl"], "slip": r["slip"],
                         "estimated": r["chain"] != "solana"})

    exits = [{"reason": r["exit_reason"], "n": r["n"], "pnl": r["pnl"]} for r in db.execute(
        "SELECT exit_reason, COUNT(*) n, SUM(pnl_usd) pnl FROM positions WHERE status='closed' GROUP BY exit_reason"
        " ORDER BY n DESC"
    ).fetchall()]

    skips = [{"reason": r["reason"], "n": r["n"]} for r in db.execute(
        "SELECT reason, COUNT(*) n FROM events WHERE action='skipped' GROUP BY reason ORDER BY n DESC"
    ).fetchall()]

    open_rows = []
    for p in open_pos:
        mark = p["last_mark_usd"] if p["last_mark_usd"] is not None else p["cost_usd"]
        value = mark + (p["realized_usd"] or 0)
        open_rows.append({
            "id": p["id"], "trader": p["trader"], "symbol": p["symbol"] or p["mint"][:8], "chain": p["chain"],
            "cost": p["cost_usd"], "value": value, "pnl_pct": (value / p["cost_usd"] - 1) * 100 if p["cost_usd"] else 0.0,
            "opened_ts": p["opened_ts"], "unsellable": bool(p["fail_count"]),
            "initial_taken": bool(p["initial_taken"]), "realized_usd": p["realized_usd"] or 0.0,
            "exit_requested": p["exit_requested"],
        })

    closed_n = len(closed)
    closed_pnl = sum(c["pnl_usd"] for c in closed)
    verdict = {
        "enough": closed_n >= MIN_TRADES_FOR_VERDICT, "closed_n": closed_n,
        "need": MIN_TRADES_FOR_VERDICT, "pnl": closed_pnl,
    }

    return {
        "start": start, "cash": cash, "open_value": open_value, "equity": equity,
        "equity_pct": (equity / start - 1) * 100 if start else 0.0,
        "open_count": len(open_pos), "closed_count": closed_n,
        "by_trader": by_trader, "by_chain": by_chain, "exits": exits, "skips": skips,
        "open_positions": open_rows, "verdict": verdict,
    }


def build_report(store: Store, cfg: Config) -> str:
    d = report_data(store, cfg)
    L = []
    L.append("=" * 64)
    L.append("FOMO KOPYA-TRADE SİMÜLASYONU (gerçek para YOK)")
    L.append("=" * 64)
    L.append(f"Başlangıç: ${d['start']:,.2f} | Nakit: ${d['cash']:,.2f} | Toplam değer: ${d['equity']:,.2f} "
             f"({d['equity_pct']:+.1f}%)")
    L.append(f"Açık pozisyon: {d['open_count']} | Kapanmış işlem: {d['closed_count']}")

    if d["by_trader"]:
        L.append("\nTrader bazında (kapanmış işlemler):")
        L.append(f"{'trader':<16}{'işlem':>6}{'kazanma':>9}{'PnL $':>10}{'getiri':>9}{'ort.kayma':>11}{'ort.gecikme':>13}{'PF':>6}")
        for r in d["by_trader"]:
            pf = f"{r['pf']:.2f}" if r["pf"] is not None else "-"
            L.append(
                f"{r['trader']:<16}{r['n']:>6}{r['win_pct']:>8.0f}%{r['pnl']:>10.2f}"
                f"{r['pnl_pct']:>8.1f}%{r['slip']:>10.1f}%{r['lat']:>12.1f}s{pf:>6}"
            )
        L.append("(kayma = bizim fill fiyatı vs alert anındaki referans; PF = kâr faktörü)")

    chains = d["by_chain"]
    if len(chains) > 1 or (chains and chains[0]["chain"] != "solana"):
        L.append("\nZincir bazında:")
        for r in chains:
            est = "  (fiyatlar tahmini)" if r["estimated"] else ""
            L.append(f"  {r['chain']:<12}{r['n']:>4} işlem  PnL ${r['pnl']:>9.2f}  ort.kayma {r['slip']:.1f}%{est}")

    if d["exits"]:
        L.append("\nÇıkış nedenleri:")
        for r in d["exits"]:
            L.append(f"  {r['reason']:<20}{r['n']:>4} işlem  ${r['pnl']:>9.2f}")

    if d["skips"]:
        L.append("\nAtlanan alımlar (risk filtreleri):")
        for r in d["skips"]:
            L.append(f"  {r['reason']:<28}{r['n']:>4}")

    if d["open_positions"]:
        L.append("\nAçık pozisyonlar:")
        for p in d["open_positions"]:
            flag = "  [SATILAMIYOR?]" if p["unsellable"] else ""
            if p["initial_taken"]:
                flag += f"  [ana para alındı: ${p['realized_usd']:.2f}]"
            L.append(f"  {p['symbol']:<12} {p['chain']:<9} {p['trader']:<14} maliyet ${p['cost']:.2f} "
                     f"-> ${p['value']:.2f} ({p['pnl_pct']:+.1f}%){flag}")

    L.append("\nDeğerlendirme:")
    v = d["verdict"]
    if not v["enough"]:
        L.append(f"  Henüz erken: {v['closed_n']} işlem var, anlamlı bir sonuç için en az "
                 f"{v['need']} kapanmış işlem gerekir. Sonuca bakıp gerçek paraya geçmeyin.")
    else:
        L.append(f"  Toplam gerçekleşen PnL: ${v['pnl']:,.2f}. Yalnızca çok sayıda işlemde, farklı piyasa "
                 "koşullarında ve pozitif kâr faktöründe tutarlılık gördükten sonra küçük tutarla düşünün.")
    L.append("=" * 64)
    return "\n".join(L)
