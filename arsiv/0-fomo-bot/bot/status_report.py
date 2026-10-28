"""Telegram'a düzenli DURUM RAPORU (varsayılan 6 saatte bir): toplam bakiye, açık pozisyonlar,
son rapordan beri açılan/kapanan işlemler. Sadece bilgilendirme; hiçbir işlem yapmaz."""
from __future__ import annotations

import asyncio
import html
import logging
import re
import time

from .report import report_data

log = logging.getLogger("status")

MAX_POSITIONS = 20  # Telegram mesajı 4096 karakterle sınırlı
MIN_REPORT_HOURS = 0.25  # 15 dakikadan sık rapor gruba spam olur

# Ayarlar sayfasındaki açılır listenin seçenekleri (elle başka değer de yazılabilir: "90 dk", "1,5 saat")
REPORT_CHOICES = ["Kapalı", "30 dk", "1 saat", "2 saat", "3 saat", "4 saat", "6 saat", "12 saat", "24 saat"]


def parse_report_hours(text) -> float:
    """'2 saat', '30 dk', '1,5', '6', 'Kapalı' -> saat cinsinden aralık (0 = kapalı)."""
    t = str(text or "").strip().lower().replace(",", ".")
    if t in ("", "0", "kapalı", "kapali", "kapalı (0)", "off"):
        return 0.0
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(dk|dakika|min|sa|saat|s|h)?\.?", t)
    if not m:
        raise ValueError("Rapor aralığı anlaşılamadı. Örnek: 2 saat, 30 dk ya da Kapalı.")
    v = float(m.group(1))
    if m.group(2) in ("dk", "dakika", "min"):
        v /= 60
    return 0.0 if v <= 0 else max(MIN_REPORT_HOURS, v)


def describe_hours(h: float) -> str:
    if h <= 0:
        return "kapalı"
    return f"{h * 60:.0f} dakikada bir" if h < 1 else f"{h:g} saatte bir"


def _held(ts: float, now: float) -> str:
    h = (now - ts) / 3600
    return f"{h * 60:.0f}dk" if h < 1 else (f"{h:.0f}sa" if h < 48 else f"{h / 24:.0f}g")


def _usd(v: float) -> str:
    return f"{'+' if v >= 0 else '-'}${abs(v):,.2f}"


MIN_TRADES_TRADER = 10  # bir trader hakkında yorum yapmak için gereken asgari kapanmış işlem


def trader_scores(store, cfg) -> list[dict]:
    """Trader karnesi: kapanmış işlemler (gerçekleşen) + açık pozisyonların anlık kâr/zararı."""
    db = store.db
    rows = {t.lower(): {"trader": t.lower(), "n": 0, "wins": 0, "pnl": 0.0, "open_n": 0, "open_pnl": 0.0}
            for t in cfg.fomo.traders}
    # Sadece ŞU AN takip edilen trader'lar (takipten çıkarılanlar karnede görünmez)
    for r in db.execute("SELECT trader, COUNT(*) n, COALESCE(SUM(pnl_usd>0),0) w, COALESCE(SUM(pnl_usd),0) p "
                        "FROM positions WHERE status='closed' GROUP BY trader"):
        d = rows.get(r["trader"])
        if d:
            d.update(n=r["n"], wins=r["w"], pnl=r["p"])
    for p in store.open_positions():
        d = rows.get(p["trader"])
        if not d:
            continue
        mark = p["last_mark_usd"] if p["last_mark_usd"] is not None else p["cost_usd"]
        d["open_n"] += 1
        d["open_pnl"] += mark + (p["realized_usd"] or 0) - p["cost_usd"]
    out = list(rows.values())
    for d in out:
        d["total"] = d["pnl"] + d["open_pnl"]
    return sorted(out, key=lambda d: d["total"], reverse=True)


def _trader_lines(scores: list[dict]) -> list[str]:
    if not scores:
        return []
    lines = ["", "👤 <b>Trader karnesi</b> (kapanan + açık)"]
    for d in scores:
        name = html.escape(d["trader"])
        if not d["n"] and not d["open_n"]:
            lines.append(f"⚪ {name}: henüz işlem yok")
            continue
        icon = "🟢" if d["total"] > 0 else "🔴" if d["total"] < 0 else "⚪"
        parts = []
        if d["n"]:
            parts.append(f"{d['n']} kapandı, %{d['wins'] / d['n'] * 100:.0f} kârlı, {_usd(d['pnl'])}")
        if d["open_n"]:
            parts.append(f"{d['open_n']} açık {_usd(d['open_pnl'])}")
        note = "" if d["n"] >= MIN_TRADES_TRADER else " <i>(az veri)</i>"
        lines.append(f"{icon} <b>{name}</b>: {_usd(d['total'])} · " + " · ".join(parts) + note)
    return lines


def build_status_message(store, cfg, since: float | None = None, now: float | None = None) -> str:
    now = now or time.time()
    d = report_data(store, cfg)
    db = store.db
    since = since or now - cfg.notify.report_hours * 3600
    opened = db.execute("SELECT COUNT(*) FROM positions WHERE opened_ts>=?", (since,)).fetchone()[0]
    cl = db.execute("SELECT COUNT(*) n, COALESCE(SUM(pnl_usd),0) p, COALESCE(SUM(pnl_usd>0),0) w "
                    "FROM positions WHERE status='closed' AND closed_ts>=?", (since,)).fetchone()
    lt = time.localtime(now)
    today = store.realized_since(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
    pnl_total = d["equity"] - d["start"]
    hours = max(1, round((now - since) / 3600))

    lines = [
        f"📊 <b>Durum raporu</b> · {time.strftime('%d.%m %H:%M', lt)}",
        "",
        f"💰 Toplam bakiye: <b>${d['equity']:,.2f}</b> ({_usd(pnl_total)}, {d['equity_pct']:+.1f}%)",
        f"Nakit: ${d['cash']:,.2f} · Açık pozisyon değeri: ${d['open_value']:,.2f}",
        f"Bugün kapanan K/Z: {_usd(today)}",
        "",
        f"🕒 Son {hours} saatte: {opened} işlem açıldı, {cl['n']} kapandı"
        + (f" (K/Z {_usd(cl['p'])}, {cl['w']}/{cl['n']} kârlı)" if cl["n"] else ""),
    ]

    followed = {t.lower() for t in cfg.fomo.traders}
    allrows = d["open_positions"]
    rows = sorted([r for r in allrows if r["trader"] in followed], key=lambda r: r["pnl_pct"], reverse=True)
    old = [r for r in allrows if r["trader"] not in followed]
    lines += ["", f"📈 <b>Açık pozisyonlar ({len(rows)})</b>" if (rows or old) else "📈 Açık pozisyon yok"]
    for r in rows[:MAX_POSITIONS]:
        icon = "⚠️" if r["unsellable"] else ("🟢" if r["pnl_pct"] > 0 else "🔴" if r["pnl_pct"] < 0 else "⚪")
        extra = " · 🎯 ana para alındı" if r["initial_taken"] else ""
        lines.append(f"{icon} <b>{html.escape(str(r['symbol']))}</b> ({html.escape(r['trader'])}, {r['chain']}) "
                     f"{r['pnl_pct']:+.1f}% · ${r['value']:,.2f} · {_held(r['opened_ts'], now)}{extra}")
    if len(rows) > MAX_POSITIONS:
        lines.append(f"… ve {len(rows) - MAX_POSITIONS} pozisyon daha")
    if old:  # takipten çıkarılan trader'lardan kalan açık pozisyonlar: tek satır özet (para hâlâ onlarda)
        val = sum(r["value"] for r in old)
        pnl = sum(r["value"] - r["cost"] for r in old)
        lines.append(f"🗂 Takipten çıkardıklarından kalan {len(old)} açık pozisyon: ${val:,.2f} ({_usd(pnl)})")

    lines += _trader_lines(trader_scores(store, cfg))

    v = d["verdict"]
    if v["closed_n"]:
        wins = db.execute("SELECT COALESCE(SUM(pnl_usd>0),0) FROM positions WHERE status='closed'").fetchone()[0]
        lines += ["", f"📋 Toplam {v['closed_n']} kapanmış işlem · kazanma %{wins / v['closed_n'] * 100:.0f} · "
                      f"gerçekleşen K/Z {_usd(v['pnl'])}"]
        if not v["enough"]:
            lines.append(f"<i>(Anlamlı sonuç için en az {v['need']} işlem gerekiyor)</i>")
    text = "\n".join(lines)
    while len(text) > 4000 and len(rows) > 0:  # Telegram 4096 karakter sınırı: önce pozisyon listesini kısalt
        cut = next((i for i, ln in enumerate(lines) if ln.startswith("👤")), None)
        pos_idx = [i for i, ln in enumerate(lines) if ln[:2] in ("🟢 ", "🔴 ", "⚪ ", "⚠️") and (cut is None or i < cut)]
        if not pos_idx:
            break
        lines.pop(pos_idx[-1])
        text = "\n".join(lines)
    return text[:4090]


def build_positions_message(store, cfg, now: float | None = None) -> str:
    """Telegram /pozisyonlar komutu: açık pozisyonların tam listesi (takip edilenler + çıkarılanlardan kalanlar)."""
    now = now or time.time()
    d = report_data(store, cfg)
    followed = {t.lower() for t in cfg.fomo.traders}
    rows = sorted(d["open_positions"], key=lambda r: r["pnl_pct"], reverse=True)
    if not rows:
        return "📈 Açık pozisyon yok."
    lines = [f"📈 <b>Açık pozisyonlar ({len(rows)})</b> · değer ${d['open_value']:,.2f}", ""]
    for r in rows[:40]:
        icon = "⚠️" if r["unsellable"] else ("🟢" if r["pnl_pct"] > 0 else "🔴" if r["pnl_pct"] < 0 else "⚪")
        tags = []
        if r["initial_taken"]:
            tags.append(f"🎯 kasaya ${r['realized_usd']:,.2f} alındı")
        elif r["realized_usd"]:
            tags.append(f"kısmi satış ${r['realized_usd']:,.2f}")
        if r["trader"] not in followed:
            tags.append("takipten çıkarıldı")
        lines.append(f"{icon} <b>{html.escape(str(r['symbol']))}</b> ({html.escape(r['trader'])}, {r['chain']}) "
                     f"{r['pnl_pct']:+.1f}% · ${r['value']:,.2f} · {_held(r['opened_ts'], now)}"
                     + (" · " + " · ".join(tags) if tags else ""))
    if len(rows) > 40:
        lines.append(f"… ve {len(rows) - 40} pozisyon daha")
    return "\n".join(lines)[:4090]


class StatusReporter:
    """Belirli aralıklarla Telegram'a durum raporu gönderir. Son gönderim zamanı veritabanında saklanır;
    program kapatılıp açılsa da raporlar sıklaşmaz ya da atlanmaz (süresi geçmişse 1 dk sonra gönderilir)."""

    META_KEY = "last_status_report"

    def __init__(self, cfg, store, notifier, now=time.time, sleep=asyncio.sleep):
        self.cfg, self.store, self.notifier = cfg, store, notifier
        self.now, self.sleep = now, sleep

    async def send_now(self) -> bool:
        last = float(self.store.get_meta(self.META_KEY) or 0) or None
        ok = await self.notifier.send(build_status_message(self.store, self.cfg, since=last, now=self.now()))
        if ok:
            self.store.set_meta(self.META_KEY, str(self.now()))
            log.info("Telegram'a durum raporu gönderildi")
        return bool(ok)

    async def run(self):
        """Aralık her turda ayarlardan yeniden okunur: program çalışırken değiştirilirse en geç 1 dk içinde
        yeni aralık geçerli olur (yeniden başlatmaya gerek yok)."""
        if not getattr(self.notifier, "enabled", False):
            return
        announced, first = None, True
        while True:
            hours = float(self.cfg.notify.report_hours or 0)
            if hours != announced:
                log.info("Durum raporu: %s Telegram'a gönderilecek", describe_hours(hours))
                announced = hours
            if hours <= 0:
                await self.sleep(60)  # kapalı; arada açılırsa devreye girer
                continue
            last = float(self.store.get_meta(self.META_KEY) or 0)
            wait = last + hours * 3600 - self.now()
            if first:  # açılışta hemen göndermek yerine en az 1 dk bekle (bağlantılar kurulsun)
                wait, first = max(60.0, wait), False
            if wait > 0:
                await self.sleep(min(wait, 60.0))
                continue
            try:
                ok = await self.send_now()
            except Exception:  # noqa: BLE001 - rapor gönderilemese de bot çalışmaya devam eder
                log.exception("durum raporu hazırlanamadı")
                ok = False
            if not ok:
                await self.sleep(300)  # Telegram'a ulaşılamadı: 5 dk sonra tekrar dene
