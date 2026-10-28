"""Günlük inceleme dosyası (data/reports/YYYY-MM-DD.md): kasa, dönemin işlemleri, beynin kararları ve laboratuvar.
Çalıştırma: python -m fomokiller.review [saat]"""
from __future__ import annotations

import statistics as st
import sys
import time

from .config import DATA


def _pct(v):
    return "-" if v is None else f"{v * 100:+.1f}%"


def _table(rows, cols) -> list[str]:
    out = ["| " + " | ".join(h for h, _ in cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(f(r)) for _, f in cols) + " |" for r in rows]
    return out


def _brain_lines(db, since: float) -> list[str]:
    from . import brain as B
    if not db.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lab_arms'"):
        return []
    bsince = float(db.get_meta("brain_since") or 0)
    g = B.gate(db, bsince)
    out = ["\n# 🧠 Beyin", f"- {B.gate_text(g)}",
           f"- Öğrenme saati: {time.strftime('%d.%m %H:%M', time.localtime(bsince))}'den beri",
           f"- {B.explore_text(B.book_stats(db, bsince, B.EXP_PREFIX))}"]
    dec = db.q("SELECT brain_action a, brain_reason r, COUNT(*) n FROM signals WHERE side='buy' AND received_ts>=? "
               "AND brain_action IS NOT NULL GROUP BY 1, 2 ORDER BY 3 DESC", (since,))
    if dec:
        out += ["\n## Beynin kararları (dönem)"] + _table(dec, [("karar", lambda r: r["a"]), ("neden", lambda r: r["r"] or "-"),
                                                            ("sayı", lambda r: r["n"])])
    rows = db.q("SELECT s.brain_cell cell, p.order_usd, s.age_min, a.arm, a.ret FROM lab_arms a JOIN positions p "
                "ON p.id=a.pid LEFT JOIN signals s ON s.id=p.signal_id WHERE p.book='lab' AND p.opened_ts>=? AND a.done=1",
                (bsince,))
    if not rows:
        return out + ["\nLaboratuvarda henüz biten sanal çıkış yok."]
    voids = sum(1 for r in rows if r["ret"] is None)
    agg: dict = {}
    for r in rows:
        if r["ret"] is None:
            continue
        c = r["cell"] or B.cell_of(r["order_usd"], r["age_min"])
        agg.setdefault(c, {}).setdefault(r["arm"], []).append(r["ret"])
    out += [f"\n## Laboratuvar: durum × yöntem (ortalama, n) — {len(rows)} biten sanal çıkış, {voids} geçersiz",
            "| durum | " + " | ".join(B.ARMS) + " |", "|---" * (len(B.ARMS) + 1) + "|"]
    for c in B.CELLS:
        if c not in agg:
            continue
        cells = []
        for a in B.ARMS:
            v = agg[c].get(a)
            cells.append(f"{st.mean(v) * 100:+.1f}% ({len(v)})" if v else "–")
        out.append(f"| {c} | " + " | ".join(cells) + " |")
    return out


def build_review(db, hours: float = 24, cfg=None) -> str:
    from .ledger import Ledger
    now = time.time()
    since = now - hours * 3600
    led = Ledger(db)
    L = [f"# FomoKiller inceleme · {time.strftime('%d.%m.%Y %H:%M')} · son {hours:g} saat"]
    for mode in ("live", "sim"):
        u = led.units(mode)
        if u <= 0:
            continue
        r = db.one("SELECT nav, npu FROM nav_history WHERE mode=? ORDER BY ts DESC LIMIT 1", (mode,))
        if r:
            L.append(f"- Kasa {'CANLI' if mode == 'live' else 'SİM'}: {r['nav']:.4f} SOL · birim {r['npu']:.4f} "
                     f"(başlangıca göre {(r['npu'] - 1) * 100:+.1f}%) · yatırılan {led.net_invested(mode):.4f} SOL")
    for real, name in ((1, "Gerçek"), (0, "SİM")):
        rows = db.q("SELECT p.*, t.handle FROM positions p LEFT JOIN traders t ON t.id=p.trader_id WHERE p.book='live' "
                    "AND p.real=? AND p.status='closed' AND p.closed_ts>=? AND p.cost_sol>0 ORDER BY p.closed_ts", (real, since))
        if not rows:
            continue
        rets = [(p["pnl_sol"] or 0) / p["cost_sol"] for p in rows]
        L += [f"\n# {name} işlemler ({len(rows)}): toplam {sum(p['pnl_sol'] or 0 for p in rows):+.4f} SOL · işlem başı "
              f"{st.mean(rets) * 100:+.1f}% · medyan {st.median(rets) * 100:+.1f}% · kârlı %{sum(x > 0 for x in rets) / len(rets) * 100:.0f}"]
        by_arm: dict = {}
        by_tr: dict = {}
        for p, x in zip(rows, rets):
            by_arm.setdefault((p["policy"] or "?"), []).append(x)
            by_tr.setdefault(p["handle"] or "?", []).append(x)
        L += ["\n## Yönteme göre"] + _table(sorted(by_arm.items(), key=lambda kv: -len(kv[1])),
                                           [("yöntem", lambda kv: kv[0]), ("n", lambda kv: len(kv[1])),
                                            ("ort", lambda kv: _pct(st.mean(kv[1]))), ("medyan", lambda kv: _pct(st.median(kv[1])))])
        L += ["\n## Trader'a göre (n ≥ 2)"] + _table(
            sorted((kv for kv in by_tr.items() if len(kv[1]) >= 2), key=lambda kv: -st.mean(kv[1])),
            [("trader", lambda kv: kv[0]), ("n", lambda kv: len(kv[1])), ("ort", lambda kv: _pct(st.mean(kv[1]))),
             ("en kötü", lambda kv: _pct(min(kv[1])))])
        L += ["\n## En iyi / en kötü 5"] + _table(
            sorted(zip(rows, rets), key=lambda z: -z[1])[:5] + sorted(zip(rows, rets), key=lambda z: z[1])[:5],
            [("token", lambda z: z[0]["symbol"]), ("trader", lambda z: z[0]["handle"]), ("yöntem", lambda z: z[0]["policy"]),
             ("sonuç", lambda z: _pct(z[1])), ("neden", lambda z: z[0]["exit_reason"])])
    L += _brain_lines(db, since)
    rl = db.q("SELECT t.handle, r.new, r.reason FROM roster_log r JOIN traders t ON t.id=r.trader_id WHERE r.ts>=?", (since,))
    if rl:
        L += ["\n# Havuz değişiklikleri"] + [f"- {'➕' if r['new'] == 'gözlem' else '➖'} {r['handle']}: {r['reason']}" for r in rl[:60]]
    return "\n".join(L)


def save_review(text: str):
    folder = DATA / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{time.strftime('%Y-%m-%d')}.md"
    path.write_text(text, encoding="utf-8")
    return path


if __name__ == "__main__":
    from .db import DB
    db = DB(DATA / "fomokiller.db")
    hrs = float(sys.argv[1]) if len(sys.argv) > 1 else 24
    print(save_review(build_review(db, hrs)))
