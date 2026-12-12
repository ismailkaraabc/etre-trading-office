"""Kağıt üzerinde (paper) kopya-trade motoru. Hiçbir gerçek işlem göndermez.

Akış:
  trader BUY alert  -> filtreler + risk kontrolleri -> simüle gecikme -> quote ile
                       gerçekçi fill -> pozisyon aç
  trader SELL alert -> simüle gecikme -> quote ile satış -> pozisyon kapat
  monitor döngüsü   -> stop-loss / take-profit / azami tutma süresi / satılamayan token tespiti

Çok zincirli: pozisyonlar (zincir, token adresi) ile ayırt edilir.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
import time
from datetime import datetime, timezone

from . import fun
from .config import Config, norm_chain
from .labels import label
from .pricing import QuoteError
from .store import Store

log = logging.getLogger("engine")


def utc_midnight(ts: float) -> float:
    d = datetime.fromtimestamp(ts, tz=timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return d.timestamp()


class Engine:
    def __init__(self, cfg: Config, store: Store, pricer, notifier=None, now=time.time, sleep=asyncio.sleep):
        self.cfg, self.store, self.pricer = cfg, store, pricer
        self.notifier = notifier  # ör. TelegramNotifier; None/devre dışıysa hiçbir şey yapmaz
        self.now, self.sleep = now, sleep
        self.pending: dict[str, dict] = {}  # "zincir:token" -> {"trader", "cancel", "size", "fee"}
        self.closing: set[int] = set()

    # ------------------------------------------------------------------ bildirimler
    async def _notify(self, text: str):
        if not self.notifier:
            return
        try:
            await self.notifier.send(text)
        except Exception:  # noqa: BLE001 - bildirim asla simülasyonu düşürmesin
            log.exception("bildirim gönderilirken hata")

    def _fun(self, pool: str, pos=None, **values) -> str:
        """Eğlence satırı ("\n\n" ile başlar) ya da boş metin. pos verilirse trader/token/zincir/süre ondan alınır."""
        if pos is not None:
            values = {"trader": pos["trader"], "token": pos["symbol"] or "?", "chain": pos["chain"],
                      "minutes": (self.now() - (pos["opened_ts"] or self.now())) / 60, **values}
        try:
            text = fun.line(pool, self.cfg.notify, **values)
        except Exception:  # noqa: BLE001 - eğlence mesajı asla bildirimi engellemesin
            log.exception("eğlence mesajı hazırlanamadı")
            return ""
        return f"\n\n{text}" if text else ""

    def _win_streak(self) -> int:
        """Son kapanan işlemlerden kaç tanesi üst üste kârlı."""
        n = 0
        for r in self.store.db.execute("SELECT pnl_usd FROM positions WHERE status='closed' "
                                       "ORDER BY closed_ts DESC LIMIT 50"):
            if (r["pnl_usd"] or 0) <= 0:
                break
            n += 1
        return n

    async def _notify_entry(self, trader: str, symbol: str, chain: str, size: float, price: float):
        await self._notify(
            f"🟢 <b>GİRİŞ</b>\n{trader} → <b>{symbol}</b> ({chain})\n"
            f"Tutar: ${size:.2f} · Fiyat: ${price:.6g}"
            + self._fun("entry", trader=trader, token=symbol or "?", chain=chain, size=size)
        )

    async def _notify_exit(self, pos, reason: str, pnl_usd: float, pnl_pct: float):
        emoji = "🟢" if pnl_usd > 0 else "🔴" if pnl_usd < 0 else "⚪"
        text = (f"{emoji} <b>ÇIKIŞ</b> ({label(reason)})\n"
                f"{pos['trader']} → <b>{pos['symbol']}</b> ({pos['chain']})\n"
                f"Kâr/Zarar: ${pnl_usd:+.2f} ({pnl_pct:+.1f}%)")
        if pnl_usd != 0 or reason == "unsellable_writeoff":
            text += self._fun(fun.exit_pool(pnl_pct, reason), pos, pnl_usd=pnl_usd, pnl_pct=pnl_pct)
        if pnl_usd > 0:
            streak = self._win_streak()
            if streak >= 3:
                text += self._fun("streak", pos, streak=streak)
        await self._notify(text)

    # ------------------------------------------------------------------ helpers
    def fee_for(self, chain: str) -> float:
        s = self.cfg.sim
        return float(s.fee_by_chain.get(chain, s.network_fee_usd))

    @staticmethod
    def norm_mint(chain: str, mint: str) -> str:
        return mint if chain == "solana" else mint.lower()  # base58 harfe duyarlı, EVM değil

    def position_size(self, trader_usd: float) -> float:
        """Bu alert için işlem tutarı: sabit ya da trader'ın işleminin oranı (min/azami sınırlı)."""
        s = self.cfg.sim
        if s.size_mode == "ratio":
            return min(trader_usd * s.size_ratio, s.max_position_usd)
        return s.position_size_usd

    def _alert_time(self, a: dict) -> float:
        ts = a.get("ts")
        if isinstance(ts, (int, float)) and ts > 0:
            t = ts / 1000.0
            if abs(self.now() - t) < 3600:  # saat kayması/saçma değer koruması
                return t
        return self.now()

    def _chain_of(self, a: dict) -> str | None:
        chains = [norm_chain(c) for c in self.cfg.fomo.chains]
        chain = norm_chain(a.get("chain"))
        if not chain:  # alert'te zincir yoksa yalnızca tek zincir izleniyorsa güvenle varsayılır
            return chains[0] if len(chains) == 1 else None
        return chain if chain in chains else None

    @staticmethod
    def _event_id(a: dict) -> str:
        """eventId yoksa (ör. source="push" alarmları) alarmdan kararlı bir kimlik üret."""
        if a.get("eventId"):
            return str(a["eventId"])
        ident = a.get("tradeId") or a.get("swapId") or a.get("transferId")
        base = {"i": ident, "k": a.get("alertType"), "t": (a.get("trader") or "").lower(),
                "a": a.get("tokenAddress"), "c": a.get("chain"), "u": a.get("usdValue")}
        if not ident:
            base["ts"] = a.get("ts")
        return "syn-" + hashlib.sha1(json.dumps(base, sort_keys=True, default=str).encode()).hexdigest()[:20]

    # ------------------------------------------------------------------ alerts
    async def on_alert(self, a: dict) -> tuple[str, str | None] | None:
        if a.get("type") != "alert":
            return None
        a = {**a, "eventId": self._event_id(a)}
        trader = (a.get("trader") or "").lower()
        if trader not in {t.lower() for t in self.cfg.fomo.traders}:
            # Takipten çıkarılan trader: yeni alımları kopyalanmaz, ama ondan kalan açık pozisyonumuz varsa
            # SATIŞLARI hâlâ izlenir (pozisyon sahipsiz kalmasın).
            if a.get("alertType") != "sell" or not self.store.db.execute(
                    "SELECT 1 FROM positions WHERE status='open' AND trader=? LIMIT 1", (trader,)).fetchone():
                return None
        chain = self._chain_of(a)
        if not chain:
            return None
        kind = a.get("alertType")
        if kind not in ("buy", "sell") or not a.get("tokenAddress"):
            return None
        for attempt in range(3):  # veritabanı kısa süre kilitliyse (ör. önceki oturum kapanırken) alarmı kaybetme
            try:
                claimed = self.store.claim_event(a, self.now())
                break
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) or attempt == 2:
                    log.warning("alarm kaydedilemedi (%s): %s %s %s", e, trader, kind, a.get("token"))
                    return "error", "db_locked"
                await self.sleep(2)
        if not claimed:
            return None  # aynı event ikinci kez gelmiş (reconnect/tekrar)
        ts = a.get("ts")
        if isinstance(ts, (int, float)) and ts > 0 and self.now() - ts / 1000.0 > self.cfg.sim.max_alert_age_sec:
            result = ("skipped", "stale_alert")  # bağlanınca gelen eski alarm tekrarı: gerçek zamanlı değil
            self.store.set_event_result(a["eventId"], *result)
            return result
        try:
            handler = self._on_buy if kind == "buy" else self._on_sell
            result = await handler(a, trader, chain)
        except Exception as e:  # noqa: BLE001 - tek bir alert botu düşürmesin
            log.exception("alert işlenirken hata")
            result = ("error", type(e).__name__)
        self.store.set_event_result(a["eventId"], *result)
        log.info("%s %s %s [%s] -> %s %s", trader, kind, a.get("token"), chain, *result)
        return result

    async def _on_buy(self, a: dict, trader: str, chain: str):
        r, s = self.cfg.risk, self.cfg.sim
        mint = self.norm_mint(chain, a["tokenAddress"])
        key = f"{chain}:{mint}:{self._event_id(a)}"  # her alım kendi pozisyonunu açar
        symbol = a.get("token")
        fee = self.fee_for(chain)
        t_alert = self._alert_time(a)
        trader_usd = float(a.get("usdValue") or 0)
        size = self.position_size(trader_usd)

        if trader_usd < r.min_trader_usd:
            return "skipped", "trader_size_small"
        delay = self.now() - t_alert
        if r.max_entry_delay_sec > 0 and delay > r.max_entry_delay_sec:
            log.info("  alım %.0f sn geç ulaştı (sınır %.0f sn) - fiyat çoktan kaçmış olabilir, girilmedi",
                     delay, r.max_entry_delay_sec)
            return "skipped", "too_late"
        if size < s.min_position_usd:
            return "skipped", "size_too_small"
        if r.one_position_per_token and (
                self.store.open_position_for(mint, chain)
                or any(k.startswith(f"{chain}:{mint}:") for k in self.pending)):
            return "skipped", "already_open"  # bu tokende zaten pozisyonumuz var (kim almış olursa olsun)
        # Trader aynı tokene tekrar alım yaptıysa (ekleme) ikinci bir pozisyon açılır (tek pozisyon kuralı kapalıysa).
        # Bekleme süresi sadece trader çıkıp geri girdiğinde (açık pozisyon yokken) uygulanır.
        holding = self.store.db.execute(
            "SELECT 1 FROM positions WHERE status='open' AND mint=? AND chain=? AND trader=?",
            (mint, chain, trader)).fetchone() or any(
            k.startswith(f"{chain}:{mint}:") and v["trader"] == trader for k, v in self.pending.items())
        if r.stop_blacklist_hours > 0:
            st = self.store.last_stop_ts(mint, chain)
            if st and self.now() - st < r.stop_blacklist_hours * 3600:
                return "skipped", "recent_stop"  # bu token kısa süre önce stop-loss'a takıldı
        last = self.store.last_closed_ts(mint, chain)
        if not holding and last and self.now() - last < r.reentry_cooldown_min * 60:
            return "skipped", "cooldown"
        if len(self.store.open_positions()) + len(self.pending) >= r.max_open_positions:
            return "skipped", "max_positions"
        if self.store.realized_since(utc_midnight(self.now())) <= -r.daily_loss_limit_usd:
            return "skipped", "daily_loss_limit"
        reserved = sum(p["size"] + p["fee"] for p in self.pending.values())
        if self.store.cash(s.start_balance_usd) - reserved < size + fee:
            return "skipped", "insufficient_cash"

        self.pending[key] = {"trader": trader, "cancel": False, "size": size, "fee": fee}
        try:
            # 1) referans fiyat: alert'i gördüğümüz an $1'lık quote (fiyat etkisi ~0)
            try:
                ref = (await self.pricer.buy(chain, mint, 1.0)).price_usd
            except QuoteError as e:
                log.info("  quote yok: %s", e)
                return "skipped", "no_quote"

            # 2) simüle gecikme (tx'imizin zincire girmesi)
            await self.sleep(s.extra_latency_sec)
            if self.pending[key]["cancel"]:
                return "skipped", "trader_exited_before_entry"

            # 3) gerçekçi fill: tam pozisyon tutarı için quote
            try:
                q = await self.pricer.buy(chain, mint, size)
            except QuoteError as e:
                log.info("  quote yok: %s", e)
                return "skipped", "no_quote"
            slip = (q.price_usd / ref - 1) * 100
            if slip > r.max_entry_slippage_pct:
                log.info("  giriş kayması %.1f%% > limit, atlandı", slip)
                return "skipped", "entry_slippage"

            # 4) çıkış yolu var mı? (honeypot / aşırı ince likidite koruması)
            try:
                sq = await self.pricer.sell(chain, mint, q.tokens)
            except QuoteError:
                return "skipped", "no_sell_route"
            rt_loss = (1 - sq.proceeds_usd / size) * 100
            if rt_loss > r.max_round_trip_loss_pct:
                log.info("  al-sat maliyeti %.1f%% > limit, atlandı", rt_loss)
                return "skipped", "round_trip_loss"
            if self.pending[key]["cancel"]:
                return "skipped", "trader_exited_before_entry"

            fill_ts = self.now()
            self.store.insert_position(
                trader=trader, mint=mint, symbol=symbol, chain=chain, opened_ts=fill_ts,
                ref_price=ref, entry_price=q.price_usd, entry_slip_pct=slip,
                latency_sec=max(0.0, fill_ts - t_alert), tokens=q.tokens,
                cost_usd=size + fee, last_mark_usd=sq.proceeds_usd - fee,
            )
            await self._notify_entry(trader, symbol, chain, size, q.price_usd)
            return "opened", None
        finally:
            self.pending.pop(key, None)

    def _partial_fraction(self, a: dict) -> float | None:
        """Trader elindekinin sadece bir kısmını sattıysa o oran (0-1), tam çıkışsa/bilinmiyorsa None."""
        r = self.cfg.risk
        frac = a.get("sellFraction")
        if not r.follow_partial_sells or not isinstance(frac, (int, float)):
            return None
        return float(frac) if 0 < frac * 100 < r.partial_full_exit_pct else None

    async def _on_sell(self, a: dict, trader: str, chain: str):
        mint = self.norm_mint(chain, a["tokenAddress"])
        frac = self._partial_fraction(a)
        cancelled = False
        if frac is None:  # kısmi satışta trader hâlâ tutuyor: bekleyen girişimizi iptal etme
            for k, p in self.pending.items():
                if k.startswith(f"{chain}:{mint}:") and p["trader"] == trader:
                    p["cancel"] = True  # henüz girmeden trader çıktı -> girmeyeceğiz
                    cancelled = True
        allp = self.store.db.execute(
            "SELECT * FROM positions WHERE status='open' AND mint=? AND chain=? AND trader=?",
            (mint, chain, trader)).fetchall()
        poss = [x for x in allp if not (x["initial_taken"] and not self.cfg.risk.moonbag_follow_trader_sell)]
        if not poss:
            if allp:
                return "ignored", "moonbag_hold"  # ana para çıkarıldı; kalan sadece elle kapanır
            if cancelled:
                return "skipped", "trader_exited_before_entry"
            return "ignored", "no_position"
        await self.sleep(self.cfg.sim.extra_latency_sec)
        if frac is not None:
            res = [await self._partial_close(x["id"], frac) for x in poss]
            if "ok" in res:
                return "partial_sold", f"%{frac * 100:.0f}"
            return ("ignored", "partial_too_small") if "small" in res else ("ignored", "no_sell_quote")
        oks = [await self._try_close(x["id"], "trader_sold") for x in poss]  # tüm alımlar kapanır
        return ("closed", None) if all(oks) else ("pending_exit", "no_sell_quote")

    async def _partial_close(self, pid: int, frac: float) -> str:
        """Trader'ın sattığı oranda token sat, kalanı tut. Dönüş: ok | small | fail."""
        pos = self._get(pid)
        if not pos or pos["status"] != "open" or pid in self.closing:
            return "fail"
        self.closing.add(pid)
        try:
            fee = self.fee_for(pos["chain"])
            sell_tokens = pos["tokens"] * frac
            try:
                sq = await self.pricer.sell(pos["chain"], pos["mint"], sell_tokens)
            except QuoteError:
                return "fail"  # kısmi satışta ısrar etmeyiz; trader tamamen çıkınca kapanır
            if sq.proceeds_usd < max(1.0, 2 * fee):
                return "small"  # ücret, satılacak tutarı yer: bu kısmi satışı atla
            got = sq.proceeds_usd - fee
            realized = (pos["realized_usd"] or 0) + got
            mark = pos["last_mark_usd"] if pos["last_mark_usd"] is not None else pos["cost_usd"]
            self.store.update(pid, tokens=pos["tokens"] - sell_tokens, realized_usd=realized,
                              last_mark_usd=max(0.0, mark * (1 - frac)))
            log.info("%s: trader %%%.0f sattı -> biz de %%%.0f sattık ($%.2f), kalan tutuluyor",
                     pos["symbol"], frac * 100, frac * 100, got)
            await self._notify(
                f"🟡 <b>KISMİ SATIŞ</b> (%{frac * 100:.0f})\n{pos['trader']} → <b>{pos['symbol']}</b> ({pos['chain']})\n"
                f"Trader elindekinin %{frac * 100:.0f}'ini sattı, biz de aynı oranda sattık.\n"
                f"Gelen: ${got:.2f} · Kalan %{(1 - frac) * 100:.0f} tutuluyor"
                + self._fun("partial", pos, pnl_usd=got)
            )
            return "ok"
        finally:
            self.closing.discard(pid)

    # ------------------------------------------------------------------ closing
    async def _try_close(self, pid: int, reason: str) -> bool:
        pos = self._get(pid)
        if not pos or pos["status"] != "open" or pid in self.closing:
            return False
        self.closing.add(pid)
        try:
            try:
                sq = await self.pricer.sell(pos["chain"], pos["mint"], pos["tokens"])
            except QuoteError:
                self.store.update(pid, exit_requested=pos["exit_requested"] or reason,
                                  fail_count=pos["fail_count"] + 1)
                await self._maybe_write_off(pid)
                return False
            await self._close_with(pos, sq.price_usd, sq.proceeds_usd, reason)
            return True
        finally:
            self.closing.discard(pid)

    async def _close_with(self, pos, price: float, proceeds_gross: float, reason: str):
        proceeds_net = proceeds_gross - self.fee_for(pos["chain"])
        realized = pos["realized_usd"] or 0
        cost = pos["cost_usd"] or 0
        pnl_usd = proceeds_net + realized - cost
        pnl_pct = (pnl_usd / cost * 100) if cost else 0.0
        self.store.close_position(pos["id"], self.now(), price, proceeds_net, reason)
        await self._notify_exit(pos, reason, pnl_usd, pnl_pct)

    def _get(self, pid: int):
        return self.store.db.execute("SELECT * FROM positions WHERE id=?", (pid,)).fetchone()

    async def _maybe_write_off(self, pid: int):
        """Uzun süredir satılamıyorsa (honeypot/rug) pozisyonu 0'a çekip kapat."""
        pos = self._get(pid)
        m = self.cfg.monitor
        age_h = (self.now() - pos["opened_ts"]) / 3600
        if pos["fail_count"] >= m.unsellable_after_fails and age_h >= self.cfg.risk.max_hold_hours:
            self.store.close_position(pid, self.now(), 0.0, 0.0, "unsellable_writeoff")
            log.warning("pozisyon %s satılamıyor -> 0'a yazıldı", pos["symbol"])
            cost = pos["cost_usd"] or 0
            pnl = (pos["realized_usd"] or 0) - cost
            await self._notify_exit(pos, "unsellable_writeoff", pnl, pnl / cost * 100 if cost else 0.0)

    # ------------------------------------------------------------------ monitor
    async def check_positions(self):
        r = self.cfg.risk
        for pos in self.store.open_positions():
            pid = pos["id"]
            if pid in self.closing:
                continue
            if pos["exit_requested"]:  # trader çıkmıştı ama quote alamamıştık
                await self._try_close(pid, pos["exit_requested"])
                continue
            try:
                sq = await self.pricer.sell(pos["chain"], pos["mint"], pos["tokens"])
            except QuoteError:
                self.store.update(pid, fail_count=pos["fail_count"] + 1)
                await self._maybe_write_off(pid)
                continue
            net = sq.proceeds_usd - self.fee_for(pos["chain"])
            peak = max(pos["peak_price"] or 0.0, sq.price_usd)
            ratio = (net + (pos["realized_usd"] or 0)) / pos["cost_usd"] if pos["cost_usd"] else 1.0
            track = {"max_ratio": max(pos["max_ratio"] or ratio, ratio), "min_ratio": min(pos["min_ratio"] or ratio, ratio)}
            if not pos["initial_taken"]:
                track["min_ratio_pre"] = min(pos["min_ratio_pre"] or ratio, ratio)
            self.store.update(pid, last_mark_usd=net, fail_count=0, peak_price=peak, **track)
            if pos["initial_taken"]:
                # "bedava" kalan kısım: SL/TP/süre yok. Kademeli kâr alma + zirveden düşüş koruması uygulanır;
                # ayrıca trader satınca veya elle kapanır.
                await self._manage_moonbag(pos, sq, peak)
                continue
            # toplam değer = kalan tokenların değeri + kısmi satışlardan daha önce alınan tutar
            total = net + (pos["realized_usd"] or 0)
            pct = (total / pos["cost_usd"] - 1) * 100
            age_h = (self.now() - pos["opened_ts"]) / 3600
            reason = None
            if r.take_initial_multiple > 0 and total >= r.take_initial_multiple * pos["cost_usd"]:
                await self._take_initial(pos, sq.proceeds_usd)
                continue
            if pct <= -r.stop_loss_pct:
                reason = "stop_loss"
            elif r.take_initial_multiple <= 0 and pct >= r.take_profit_pct:
                reason = "take_profit"
            elif age_h >= r.max_hold_hours:
                reason = "max_hold_time"
            if reason:
                await self._close_with(pos, sq.price_usd, sq.proceeds_usd, reason)
                log.info("%s kapandı (%s) %.1f%%", pos["symbol"], reason, pct)

    async def _take_initial(self, pos, gross_all: float):
        """Değer x katına ulaştı: ana parayı (maliyet + satış ücreti) çıkaracak kadar token sat, kalanı tut."""
        fee = self.fee_for(pos["chain"])
        target = pos["cost_usd"] + fee - (pos["realized_usd"] or 0)  # kısmi satışlarla alınan kısım düşülür
        if target <= 0:
            self.store.update(pos["id"], initial_taken=1)  # ana para zaten kısmi satışlarla geri alınmış
            return
        frac = min(0.95, target / gross_all)
        sell_tokens = pos["tokens"] * frac
        try:
            sq = await self.pricer.sell(pos["chain"], pos["mint"], sell_tokens)
        except QuoteError:
            return  # bir sonraki turda tekrar denenir
        got = sq.proceeds_usd - fee
        remaining = pos["tokens"] - sell_tokens
        self.store.update(pos["id"], tokens=remaining, realized_usd=(pos["realized_usd"] or 0) + got,
                          initial_taken=1, last_mark_usd=gross_all * (1 - frac) - fee)
        log.info("%s: ana para çıkarıldı ($%.2f), kalan %.0f%% tutuluyor", pos["symbol"], got, (1 - frac) * 100)
        cost = pos["cost_usd"] or 0
        total = (pos["realized_usd"] or 0) + got + max(0.0, gross_all * (1 - frac) - fee)
        await self._notify(
            f"💰 <b>ANA PARA ÇIKARILDI</b> ({self.cfg.risk.take_initial_multiple:g}x)\n"
            f"{pos['trader']} → <b>{pos['symbol']}</b> ({pos['chain']})\n"
            f"%{frac * 100:.0f} satıldı, gelen: ${got:.2f} (maliyet ${cost:.2f} geri alındı)\n"
            f"Kalan %{(1 - frac) * 100:.0f} bedava tutuluyor · toplam değer ${total:.2f} "
            f"({(total / cost - 1) * 100 if cost else 0:+.0f}%)"
            + self._fun("initial", pos, pnl_usd=got, pnl_pct=(total / cost - 1) * 100 if cost else 0,
                        mult=self.cfg.risk.take_initial_multiple)
        )

    async def _manage_moonbag(self, pos, sq, peak: float):
        r = self.cfg.risk
        price, entry = sq.price_usd, pos["entry_price"] or 0
        done = pos["ladder_done"] or 0
        steps = r.tp_ladder or []
        if entry > 0 and done < len(steps) and price >= steps[done][0] * entry:
            mult, pct = steps[done]
            await self._ladder_sell(pos, pct / 100.0, mult, done + 1)
            return  # bir turda bir kademe; sonraki kademe bir sonraki kontrolde (yeni fiyatla)
        if r.trail_drop_pct > 0 and peak > 0 and price <= peak * (1 - r.trail_drop_pct / 100):
            log.info("%s: fiyat zirveden %%%.0f düştü (%.6g -> %.6g) - kalan satılıyor", pos["symbol"],
                     (1 - price / peak) * 100, peak, price)
            await self._close_with(pos, sq.price_usd, sq.proceeds_usd, "trailing_stop")

    async def _ladder_sell(self, pos, frac: float, mult: float, step: int):
        """Kademeli kâr alma: kalan tokenların frac'ını sat, parayı kasaya koy."""
        fee = self.fee_for(pos["chain"])
        sell_tokens = pos["tokens"] * frac
        try:
            sq = await self.pricer.sell(pos["chain"], pos["mint"], sell_tokens)
        except QuoteError:
            return  # bir sonraki turda tekrar denenir
        got = sq.proceeds_usd - fee
        if got <= 0:
            self.store.update(pos["id"], ladder_done=step)  # tutar ücreti karşılamıyor: kademeyi atla
            return
        remaining = pos["tokens"] - sell_tokens
        realized = (pos["realized_usd"] or 0) + got
        mark = max(0.0, (pos["last_mark_usd"] or 0) * (1 - frac))
        self.store.update(pos["id"], tokens=remaining, realized_usd=realized, ladder_done=step, last_mark_usd=mark)
        cost = pos["cost_usd"] or 0
        total = realized + mark
        log.info("%s: %gx kademesi - kalanın %%%.0f'i satıldı ($%.2f)", pos["symbol"], mult, frac * 100, got)
        await self._notify(
            f"🪜 <b>KADEME SATIŞI</b> ({mult:g}x)\n{pos['trader']} → <b>{pos['symbol']}</b> ({pos['chain']})\n"
            f"Kalanın %{frac * 100:.0f}'i satıldı, gelen: ${got:.2f}\n"
            f"Kasaya alınan toplam: ${realized:.2f} · kalan değer ${mark:.2f} · toplam ${total:.2f} "
            f"({(total / cost - 1) * 100 if cost else 0:+.0f}%)"
            + self._fun("ladder", pos, pnl_usd=got, pnl_pct=(total / cost - 1) * 100 if cost else 0, mult=mult)
        )

    async def monitor_loop(self):
        while True:
            await self.sleep(self.cfg.monitor.check_interval_sec)
            try:
                await self.check_positions()
            except Exception:  # noqa: BLE001
                log.exception("monitor hatası")
