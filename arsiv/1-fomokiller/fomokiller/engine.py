"""Kopya motoru (v7, 11 Ekim 2026 akşam). Ana karar yolu: KOPYA SİSTEMİ (kopya.py, cfg.copy.enabled).

v7: onaylı trader'ın (kendi parasıyla kârlı) yeni alımına beklemeden girilir; çıkış 2x'te yarısı, kademeler, trader'ın
satış oranı, %50 felaket stop'u - süre sınırı yok (policy 'copy': _copy_buy / _trigger / _exit). Aşağıdaki beyin yolu
copy.enabled kapalıyken çalışır; eski beyin pozisyonları (prv:/exp:/arm:) her durumda kendi kurallarıyla kapanır.

v6 (eski): tek karar yolu BEYİN.

Her takip edilen trader'ın yeni alımı (bölümün ilk alımı; aynı token'ı son 24 saatte almamış):
  - LABORATUVAR (book='lab', kâğıt): gerçek alış teklifiyle açılır, 8 çıkış yöntemi sanal izlenir (brain.Lab).
    Filtre yok: öğrenme her durumu görmeli.
  - CANLI DEFTER (book='live'): beyin karar verir (_brain_buy). Katı şartı geçen yöntem varsa onunla, yoksa keşif
    (Thompson) ile yarım tutarla girer. Giriş filtreleri: kalabalık, fiyat farkı, fiziksel engeller, risk limitleri.
    SİM modunda kâğıt, CANLI modda cüzdandan gerçek alım (executor).
Çıkış: pozisyonun yöntemi (policy 'arm:<yöntem>' / 'exp:<yöntem>') laboratuvarla AYNI fonksiyonla (brain.arm_step)
ilerletilir; süre yöntemlerinde canlı defter koruması (brain.live_stop) vardır.

Gerçek işlemler: göndermeden önce deftere (txs) yazılır; sonucu tek fonksiyon (apply_tx) tek seferlik uygular; zaman
aşımına uğrayıp sonradan gerçekleşenler mutabakat döngüsünde aynı fonksiyonla uygulanır.
"""
from __future__ import annotations

import asyncio
import dataclasses
import html
import json
import logging
import time
from collections import Counter
from datetime import datetime

import httpx

from . import brain as brainmod
from . import kopya as kopyamod
from . import strategy
from .executor import ExecError
from .ledger import EMPTY_NAV_SOL
from .pricing import QuoteError
from .risk import RiskDecision, RiskInputs, evaluate
from . import fikir as fikirmod
from .chart import _fmt_money as fmt_money, _fmt_pct as fmt_pct   # Türkçe biçim (matplotlib yüklemez)
from .solana import QUOTE_MINTS, WSOL, RpcError, ata_balances, short

ZERO_CONFIRM_SEC = 45     # 17 Ekim: 'token cüzdanda yok' için iki sıfır görüşü arası en az süre
log = logging.getLogger("engine")

REASONS = {
    "trader_sold": "Trader sattı", "stop_loss": "Stop-loss", "max_hold_time": "Süre doldu", "take_profit": "Kâr alındı",
    "age_tp": "Süreli kâr hedefi", "age_sl": "Süreli stop",
    "breakeven": "Başa baş (fikir)", "no_lift": "Kalkamadı (fikir)", "other_sold": "Başka trader sattı",
    "sell_pressure": "Satış baskısı", "liq_drop": "Likidite düştü (fikir)", "conf_skip": "Onay yok, girmedi (fikir)",
    "trailing_stop": "Zirveden düştü (kâr koruma)", "unsellable_writeoff": "Satılamadı (0'a yazıldı)",
    "manual": "Elle kapatıldı", "external": "Cüzdanda yok (dışarıdan)", "lab_done": "Laboratuvar bitti",
    "stale": "Ölü token", "gap": "Ölçüm boşluğu", "late": "Geç ölçüm", "fresh_start": "Temiz başlangıç",
    "mode_switch": "Mod değişti (arşiv)",
    "already_open": "Zaten açık", "recent_stop": "Yakında stop oldu", "max_positions": "Azami pozisyon",
    "daily_loss_limit": "Günlük zarar limiti", "weekly_loss_limit": "Haftalık zarar limiti",
    "drawdown_pause": "Düşüş kilidi (zirveden %30)", "below_min_size": "Kasa çok küçük", "max_exposure": "Toplam risk tavanı",
    "trader_limit": "Trader başına tavan", "entries_hour": "Saatlik giriş tavanı", "entries_day": "Günlük giriş tavanı",
    "insufficient_cash": "Yetersiz bakiye", "no_balance": "Cüzdan bakiyesi henüz okunmadı",
    "empty_wallet": "Cüzdan boş (para yatırılınca başlar)", "paused": "Durduruldu", "no_wallet": "Cüzdan yok",
    "no_quote": "Fiyat alınamadı", "chase": "Fiyat kaçmış", "round_trip": "Al-sat maliyeti yüksek",
    "total_cost": "Giriş+çıkış maliyeti tutara göre yüksek",
    "freezable": "Dondurulabilir token", "transfer_fee": "Transfer vergili", "illiquid": "Havuz çok sığ (fiyat etkisi)",
    "untradable": "Jupiter'de işlem görmüyor", "no_info": "Token bilgisi yok", "too_late": "Geç ulaştı",
    "tx_pending": "Bekleyen işlem var", "exec_failed": "Gerçek işlem başarısız", "exec_pending": "İşlem onay bekliyor",
    "crowded": "Kalabalık (başka trader da aldı, geç kalındı)", "not_first": "Ekleme alımı (ilk alım değil)",
    "brain_cold": "Beyin henüz öğreniyor", "brain_no_edge": "Bu durumda kârlı yöntem yok",
    "brain_trader_weak": "Trader bu yöntemde zayıf", "explore_negative": "Keşif: beklenen getiri negatif",
    "explore_real": "Keşif gerçek modda kapalı", "rate_limited": "İstek sınırı (ölçüm)", "full": "Laboratuvar dolu",
    "no_position": "Pozisyon yok", "age_unknown": "Token yaşı bilinmiyor",
    "unproven": "Trader henüz kanıtlı değil (gerçek para yalnız kanıtlı trader'a)",
    "momentum": "Alım hacmi tepede (5 dk alım/satım ≥ eşik, geç kalınmış)",
    "liq_thin": "Havuz likiditesi alt sınırın altında (sığ havuz: ölçümde zararlı)",
    "liq_deep": "Havuz likiditesi üst sınırın üstünde (büyük token: ölçümde kenar yok)",
    "trader_exited": "Trader biz girmeden sattı",
    "not_approved": "Trader kopya kadrosunda değil (kendi işlemlerinde kârlılık şartı yok)",
    "copy_suspended": "Trader askıda (onu kopyalamaktan sonucumuz kötü)",
    "dust": "Deneme alımı ($20'den küçük)",
    "reentry": "Bu token'dan az önce çıktık (tekrar giriş beklemesi)",
    "chase_wait": "Fiyat kaçmış: trader'ın fiyatına inmesi bekleniyor",
    "spiked": "Fiyat trader'ınkinin %10+ üstüne çıkmıştı: geri dönüşte girilmez (yükseliş bitti)",
    "chase_wait_opened": "Fiyat kaçmıştı, trader'ın fiyatına inince girildi",
    "real_loser": "Gerçek parada bu trader'dan zarardayız (son günler)",
}
IMPACT_RETRY_SEC = 1.5   # fiyat etkisi sınırı aşılınca ikinci teklif öncesi bekleme
WRITEOFF_H = 24.0  # satılamayan (rota yok) kâğıt pozisyon bu kadar saat sonra sıfıra yazılır


def _trn(v: float) -> str:
    """Kısa Türkçe sayı: 1.5 -> "1,5", 2.0 -> "2"."""
    return f"{float(v):g}".replace(".", ",")


def label(code: str | None) -> str:
    return REASONS.get(code or "", code or "-")


def E(x) -> str:
    """Telegram HTML'e konan dış metin (token/trader adı, hata mesajı): '<', '&' mesajı bozmasın."""
    return html.escape(str(x if x is not None else ""), quote=False)


def local_midnight() -> float:
    return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


# Keşif (ana sistem) brain.explore_limits False iken kaldırılan engeller: SADECE sayı sınırları. Toplam açık maliyet,
# günlük/haftalık zarar ve düşüş korumaları her iki modda da geçerli.
EXPLORE_FREE_BLOCKS = {"max_positions", "trader_limit", "entries_hour", "entries_day"}


class Engine:
    def __init__(self, cfg, db, jup, mints, rpc, tg, executor, events=None, ledger=None):
        self.cfg, self.db, self.jup, self.mints, self.rpc, self.tg, self.ex = cfg, db, jup, mints, rpc, tg, executor
        self.events = events or (lambda e: None)
        self.pending_live: set[str] = set()
        self.cancel: dict[tuple[int, str], float] = {}   # (trader, token) -> trader'ın tamamını sattığı an
        self.closing: set[int] = set()
        self.symbols: dict[str, str] = {}
        self.http = httpx.AsyncClient(timeout=10)
        self.feed_cov = {"hit": 0, "miss": 0}
        self.started = time.time()
        self._sell_checked: dict = {}
        self.wallet_balance: float | None = None  # gerçek modda çekirdek günceller
        self.orphans: dict[str, dict] = {}
        self.ledger = ledger
        self._alerted: dict[str, float] = {}
        self._untradable: dict[str, float] = {}
        self._real_exits: dict[int, asyncio.Task] = {}
        self._adds: dict[int, asyncio.Task] = {}   # bölünmüş girişin süren ikinci alımı (pozisyon -> görev)
        self._tasks: set[asyncio.Task] = set()
        self._wcheck_ts = 0.0
        self._fast, self._last_full = False, 0.0   # stop yakını hızlı izleme (monitor.fast_*)
        self.poolwatch = None                      # poolwatch.PoolWatch (app bağlar): havuz hareketi -> poke()
        self._poked: set[int] = set()
        self._wake = asyncio.Event()
        self._chase_waits: set[str] = set()   # fiyatı kaçtığı için düşüşü beklenen token'lar (copy.chase_wait_*)
        self.lab = brainmod.Lab(db, jup, self.fee, self.rent_back)
        self.brain = brainmod.Brain(db, getattr(db, "path", None), cfg)
        self.kopya = kopyamod.Kopya(db, cfg, getattr(db, "path", None))
        if db.get_meta("brain_def") != brainmod.BRAIN_DEF:  # öğrenme tanımı değişti: öğrenme saati yeniden başlar
            db.set_meta("brain_since", time.time())
            db.set_meta("brain_def", brainmod.BRAIN_DEF)
        self.lab_counts: Counter = Counter()
        self.brain_counts: Counter = Counter()
        self._lab_sem = asyncio.Semaphore(4)
        strategy.since(db)

    def _spawn(self, coro, what: str) -> asyncio.Task:
        """Arka plan görevi: referansı tutulur, hatası loglanır."""
        t = asyncio.create_task(coro)
        self._tasks.add(t)

        def done(task):
            self._tasks.discard(task)
            if not task.cancelled() and task.exception() is not None:
                log.error("%s hatası", what, exc_info=task.exception())
        t.add_done_callback(done)
        return t

    def _real_exit(self, pid: int, coro, what: str) -> bool:
        """Gerçek pozisyonun çıkışını beklemeden başlat (aynı pozisyon için ikinci bir çıkış başlatılmaz)."""
        t = self._real_exits.get(pid)
        if t and not t.done():
            coro.close()
            return False
        task = self._spawn(coro, what)
        self._real_exits[pid] = task
        task.add_done_callback(lambda _t, pid=pid: self._real_exits.pop(pid, None) if self._real_exits.get(pid) is _t else None)
        return True

    # ------------------------------------------------------------------ durum
    def live_ready(self) -> bool:
        """Gerçek işlem açık mı: cüzdan var VE 0,01 SOL deneme alım-satımı başarıyla tamamlandı."""
        return self.ex.wallet.exists() and bool(self.db.get_meta("live_test_ok"))

    @property
    def real_mode(self) -> bool:
        return self.cfg.mode == "live" and self.live_ready()

    @property
    def exact(self) -> bool:
        """17 Ekim (patron: "sistemi birebir gerçek olacak şekilde simülasyona geçir"): gerçek moddaki TÜM giriş kuralları
        (kanıt kapısı, gerçek-zarar bloğu, kayma payı, bölünmüş giriş + ikinci yarı) SİM'de de uygulanır.
        live.paper_exact=true + mode='sim'. Gerçek moddayken her zaman True."""
        return self.real_mode or (self.cfg.mode == "sim" and bool(getattr(self.cfg.live, "paper_exact", False)))

    def sim_since(self) -> float:
        return float(getattr(self.cfg.live, "sim_since", 0) or 0)

    def fee(self) -> float:
        return float(self.cfg.trade.fee_sol)

    def explore_on(self) -> bool:
        """Keşif bu modda çalışır mı: SİM'de brain.explore; gerçek modda ayrıca brain.explore_real."""
        b = self.cfg.brain
        return bool(b.explore) and (not self.real_mode or bool(b.explore_real))

    def copy_on(self) -> bool:
        """Kopya sistemi canlı defter kararını veriyor mu (açıkken beyin canlı deftere girmez)."""
        return bool(self.cfg.copy.enabled)

    def rent(self) -> float:
        return float(self.cfg.trade.ata_rent_sol)

    def rent_back(self) -> float:
        """SİM: tam çıkışta geri gelen kira (hesap kapatma ücreti düşülmüş). Gerçekte _close_ata ile eklenir."""
        if not self.cfg.trade.rent_refunded:
            return 0.0
        return max(0.0, self.rent() - float(self.cfg.trade.close_fee_sol))

    def fixed_cost_sol(self) -> float:
        """Bir pozisyonun tutardan bağımsız giriş+çıkış maliyeti (SOL): 1 alım + 2 satım işlemi ücreti (ortalama 1,25
        satış; kademe satışları için temkinli) + gönderim tipi + hesap kapatma + geri gelmeyen kira.
        Gerçekte işlem ücretleri son 3 günün zincirde ödenen ortalamasıdır (10 dk önbellek); yoksa trade.fee_sol."""
        tr, now = self.cfg.trade, time.time()
        if not self.real_mode:
            return 3 * self.fee() + self.rent() - self.rent_back()
        c = getattr(self, "_fee_cache", None)
        if not c or now - c[0] > 600:
            avg = {}
            for kind in ("buy", "sell"):
                r = self.db.one("SELECT AVG(fee_sol) a, COUNT(*) n FROM txs WHERE kind=? AND status='confirmed' "
                                "AND fee_sol IS NOT NULL AND ts>=?", (kind, now - 3 * 86400))
                avg[kind] = float(r["a"]) if r and r["n"] and r["n"] >= 5 else self.fee()
            c = self._fee_cache = (now, avg["buy"], avg["sell"])
        tip = int(getattr(self.cfg.live, "sender_tip_lamports", 0) or 0) / 1e9 if self.cfg.live.sender else 0.0
        unrefunded = self.rent() - self.rent_back() if not tr.rent_refunded else float(tr.close_fee_sol)
        return c[1] + 2 * c[2] + 3 * tip + unrefunded

    @property
    def mode_key(self) -> str:
        return "live" if self.real_mode else "sim"

    def open_marks(self, real: bool) -> float:
        """Açık canlı pozisyonların değeri. Satılamayan (5+ başarısız teklif) gerçek pozisyonlar 0 sayılır."""
        tot = 0.0
        for p in self.db.open_positions("live"):
            if bool(p["real"]) != real:
                continue
            if real and (p["fail_count"] or 0) >= 5:
                continue
            tot += p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]
        return tot

    def nav(self) -> float:
        """Kasa değeri (SOL): serbest SOL + açık canlı pozisyonların değeri."""
        if self.real_mode:
            return (self.wallet_balance or 0) + self.open_marks(True)
        return self.db.live_cash(float(self.cfg.live.start_balance_sol), self.sim_since()) + self.open_marks(False)

    def risk(self, trader_id: int | None = None, explore: bool = False, copy: bool = False):
        """Risk kararı (tutar + engel). CANLI ve SİM için aynı kurallar. Keşif (exp:) girişleri açık/saatlik/günlük/trader
        sayaçlarında ayrı sayılır; kasa, zarar limitleri ve toplam açık maliyet ortaktır."""
        mode, real = self.mode_key, self.real_mode
        if real and self.wallet_balance is None:
            return RiskDecision(size=0.0, block="no_balance", state="paused")
        nav = self.nav()
        if real and nav < EMPTY_NAV_SOL:
            return RiskDecision(size=0.0, block="empty_wallet", state="small")
        # satılamayan (5+ başarısız teklif) pozisyonlar değeri 0 sayılır ve tavanları doldurmaz: süre sınırı olmayan
        # kopya sisteminde ölü token yeni girişleri kilitlemesin
        all_opens = [p for p in self.db.open_positions("live") if bool(p["real"]) == real and (p["fail_count"] or 0) < 5]

        def is_exp(pol) -> bool:
            return str(pol or "").startswith(brainmod.EXP_PREFIX)
        opens = [p for p in all_opens if is_exp(p["policy"]) == explore]
        led = self.ledger
        units = led.units(mode) if led else 0
        npu = nav / units if units > 0 else 1.0
        hwm = led.peak(mode, npu) if led else npu
        now = time.time()
        day0 = led.npu_at(mode, led.day_start(now), npu) if led else npu
        week0 = led.npu_at(mode, led.week_start(now), npu) if led else npu
        since_h, since_d = now - 3600, (led.day_start(now) if led else now - 86400)
        ents = [e for e in self.db.q("SELECT opened_ts, policy FROM positions WHERE book='live' AND real=? AND opened_ts>=?",
                                     (1 if real else 0, since_d)) if is_exp(e["policy"]) == explore]
        x = RiskInputs(nav=nav, npu=npu, hwm=hwm, day_start_npu=day0, week_start_npu=week0,
                       open_cost=sum(p["cost_sol"] - (p["realized_sol"] or 0) for p in all_opens)
                       + len(self.pending_live) * float(self.cfg.risk.min_size_sol),
                       open_count=len(opens) + len(self.pending_live),
                       trader_open=sum(1 for p in opens if p["trader_id"] == trader_id) if trader_id else 0,
                       entries_hour=sum(1 for e in ents if e["opened_ts"] >= since_h), entries_day=len(ents),
                       manual_pause=bool(self.cfg.paused), dd_lock=bool(self.db.get_meta(f"dd_lock_{mode}")))
        if copy or (explore and not self.cfg.brain.explore_limits):   # kopya: sayı sınırı yok, ne bulursa alır
            x = dataclasses.replace(x, open_count=0, trader_open=0, entries_hour=0, entries_day=0)
            d = evaluate(x, self.cfg.risk, 10 ** 9)
        else:
            d = evaluate(x, self.cfg.risk, int(self.cfg.live.max_open))
        alerts = (("daily_loss_limit", "<b>Günlük zarar limiti</b> · −%{:.0f}\nBugün yeni giriş yapılmayacak."),
                  ("weekly_loss_limit", "<b>Haftalık zarar limiti</b> · −%{:.0f}\nBu hafta yeni giriş yapılmayacak."),
                  ("below_min_size", "<b>Kasa çok küçüldü</b>\nİşlem tutarı asgari {:.2f} SOL'un altında, yeni giriş "
                                     "yok. Para ekleyin."))
        for code, txt in alerts:
            if d.block == code and now - self._alerted.get(code, 0) > 12 * 3600:
                self._alerted[code] = now
                val = {"daily_loss_limit": -d.day_pct, "weekly_loss_limit": -d.week_pct}.get(
                    code, float(self.cfg.risk.min_size_sol))
                self._spawn(self.notify(txt.format(val)), "bildirim")
        return d

    def latch_drawdown(self):
        """Kasa döngüsünden (para hareketleri kaydedildikten sonra) çağrılır: düşüş tavanı aşıldıysa kalıcı kilit."""
        mode = self.mode_key
        if self.db.get_meta(f"dd_lock_{mode}") or self.pending_live or self.pending_tx_mints():
            return
        d = self.risk()
        if d.block == "drawdown_pause":
            self.db.set_meta(f"dd_lock_{mode}", time.time())
            self._spawn(self.notify(
                f"<b>Düşüş kilidi</b> · zirveden −%{d.drawdown_pct:.0f}\nYeni giriş durdu, açık pozisyonlar yönetiliyor. "
                f"Açmak için /devam"), "bildirim")

    def trade_size(self) -> float:
        """Laboratuvarın kullandığı tutar: canlıyla aynı (engeller hariç, asgari tutardan az değil)."""
        d = self.risk()
        return max(d.raw, float(self.cfg.risk.min_size_sol))

    def pending_tx_mints(self) -> set[str]:
        return {r["mint"] for r in self.db.q("SELECT mint FROM txs WHERE status IN ('sending','unknown')")}

    # ------------------------------------------------------------------ token bilgisi
    async def symbol(self, mint: str) -> str:
        if mint in self.symbols:
            return self.symbols[mint]
        sym = short(mint)
        try:
            r = await self.jup.get(f"{self.cfg.jup_base}/tokens/v2/search", params={"query": mint}, timeout=4)
            for t in r.json() if r.status_code == 200 else []:
                if t.get("id") == mint and t.get("symbol"):
                    sym = t["symbol"]
                    break
        except Exception:  # noqa: BLE001
            pass
        self.symbols[mint] = sym
        return sym

    async def token_meta(self, mint: str, low: bool = True) -> dict | None:
        """Jupiter token bilgisi: sembol, piyasa değeri, likidite, sahip sayısı, yaş, organik puan, 5 dk istatistik."""
        try:
            r = await self.jup.get(f"{self.cfg.jup_base}/tokens/v2/search", params={"query": mint}, timeout=5, low=low)
            for t in r.json() if r.status_code == 200 else []:
                if t.get("id") == mint:
                    return t
        except Exception:  # noqa: BLE001
            pass
        return None

    async def _enrich(self, sid: int, mint: str) -> dict | None:
        """Alım sinyaline o anki token özelliklerini yaz (beyin hücresi için yaş; raporlar için gerisi)."""
        t = await self.token_meta(mint, low=True)
        if not t:
            return None
        if t.get("symbol"):
            sym = t["symbol"]
            if self.symbols.get(mint) != sym:
                self.symbols[mint] = sym
                self.db.x("UPDATE positions SET symbol=? WHERE mint=? AND symbol=?", (sym, mint, short(mint)))
                self.db.x("UPDATE signals SET symbol=? WHERE mint=? AND symbol=?", (sym, mint, short(mint)))
        age = None
        created = t.get("createdAt") or (t.get("firstPool") or {}).get("createdAt")
        if created:
            try:
                age = (time.time() - datetime.fromisoformat(created.replace("Z", "+00:00")).timestamp()) / 60
            except ValueError:
                age = None
        s5 = t.get("stats5m") or {}
        bv, sv = float(s5.get("buyVolume") or 0), float(s5.get("sellVolume") or 0)
        self.db.signal_result(sid, mcap=t.get("mcap"), liq=t.get("liquidity"), holders=t.get("holderCount"),
                              age_min=age, organic=t.get("organicScore"),
                              top_pct=(t.get("audit") or {}).get("topHoldersPercentage"),
                              pc5m=s5.get("priceChange"), bs5m=(bv / sv) if sv > 0 else None,
                              launchpad=t.get("launchpad"),
                              is_sus=1 if (t.get("audit") or {}).get("isSus") else 0,
                              verified=1 if t.get("isVerified") else 0,
                              mint_auth_off=(None if (t.get("audit") or {}).get("mintAuthorityDisabled") is None
                                             else int(bool(t["audit"]["mintAuthorityDisabled"]))))
        return {"age_min": age, "pc5m": s5.get("priceChange"), "mcap": t.get("mcap"), "organic": t.get("organicScore"),
                "launchpad": t.get("launchpad"), "liq": t.get("liquidity"), "bs5m": (bv / sv) if sv > 0 else None}

    async def _fill_symbol(self, mint: str):
        sym = await self.symbol(mint)
        if sym != short(mint):
            self.db.x("UPDATE positions SET symbol=? WHERE mint=? AND symbol=?", (sym, mint, short(mint)))
            self.db.x("UPDATE signals SET symbol=? WHERE mint=? AND symbol=?", (sym, mint, short(mint)))

    async def _usd(self, sol: float, sign: bool = True) -> str:
        """Telegram tutarı: Türkçe biçimli dolar (+$1.234,56 / −$7,88); fiyat yoksa SOL."""
        p = await self.jup.sol_usd()
        return fmt_money(sol * p, "$", sign) if p else fmt_money(sol, "SOL", sign)

    @staticmethod
    def _money(size: float, sol_usd) -> str:
        return fmt_money(size * sol_usd, "$", False) if sol_usd else fmt_money(size, "SOL", False)

    async def notify(self, text: str, buttons=None, silent: bool = False):
        """silent=True: telefonda ses yok (kâğıt işlemler, rutin); gerçek işlem / kasa / uyarı sesli."""
        try:
            await self.tg.send(text, buttons, silent=silent)
        except Exception:  # noqa: BLE001
            log.exception("bildirim hatası")

    def _event(self, kind: str, book: str, trader: str, symbol: str, **kw):
        try:
            self.events({"t": time.time(), "kind": kind, "book": book, "trader": trader, "symbol": symbol, **kw})
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ sinyal girişi
    async def on_signal(self, s: dict):
        t = self.db.trader_by_wallet(s["wallet"])
        if not t or not t["active"] or s["mint"] in QUOTE_MINTS:
            return
        s["symbol"] = s.get("symbol") or self.symbols.get(s["mint"]) or short(s["mint"])
        sid = self.db.claim_signal(s, t["id"])
        if not sid:
            return
        log.info("SİNYAL %s %s %s $%s (%s, %.1f sn gecikme)", t["handle"], s["side"], s["symbol"],
                 f"{s['usd']:,.0f}" if s.get("usd") else "?", s["source"], s.get("lag") or 0)
        try:
            if s["side"] == "buy":
                feat = self._spawn(self._enrich(sid, s["mint"]), "token bilgisi")
                first = self._first_leg(t["id"], s["mint"], s["ts"], sid)
                if first and self.cfg.brain.enabled:
                    self._spawn(self._lab_buy(t, dict(s), sid), "laboratuvar")
                if first and self.copy_on():
                    await self._copy_buy(t, s, sid)
                elif first and self.cfg.brain.enabled:
                    await self._brain_buy(t, s, sid, feat)
                else:
                    self.db.signal_result(sid, brain_action="skipped",
                                          brain_reason="not_first" if not first else "paused")
            else:
                if s["mint"] not in self.symbols:
                    self._spawn(self._fill_symbol(s["mint"]), "sembol")
                await self._sell(t, s, sid)
        except Exception:  # noqa: BLE001
            log.exception("sinyal işlenemedi")

    def _consensus(self, mint: str, tid: int, window: float = 1800) -> int:
        """Son window sn'de bu token'ı alan (bu trader hariç) farklı takip edilen trader sayısı."""
        return self.db.one("SELECT COUNT(DISTINCT trader_id) c FROM signals WHERE mint=? AND side='buy' AND "
                           "trader_id<>? AND received_ts>=?", (mint, tid, time.time() - window))["c"]

    def _first_leg(self, tid: int, mint: str, ts: float, sid: int) -> bool:
        """Bölümün ilk alımı mı: trader bu token'ı son 24 sa içinde (bu kayıttan önce) almamış. Laboratuvar ve beyin
        AYNI tanımı kullanır."""
        return not self.db.one("SELECT 1 FROM signals WHERE trader_id=? AND mint=? AND side='buy' AND id<? AND ts>=?",
                               (tid, mint, sid, ts - 86400))

    # ------------------------------------------------------------------ laboratuvar
    async def _lab_buy(self, t, s, sid):
        """LABORATUVAR (kâğıt): bölümün ilk alımı gerçek alış teklifiyle açılır, 8 çıkış yöntemi sanal izlenir.
        Fiziksel engeller dışında filtre yok. Teklif düşük öncelikli."""
        bc, tr, mint = self.cfg.brain, self.cfg.trade, s["mint"]
        C = self.lab_counts

        def skip(why):
            C[why] += 1
            return None
        if time.time() - s["ts"] > float(tr.max_entry_delay_sec):
            return skip("too_late")
        if self.db.one("SELECT COUNT(*) c FROM positions WHERE status='open' AND book='lab'")["c"] >= int(bc.lab_max_open):
            return skip("full")
        size = self.trade_size()
        async with self._lab_sem:
            try:
                info = await self.mints.get(mint)
            except Exception:  # noqa: BLE001
                return skip("no_info")
            if tr.skip_freezable and info["freeze"]:
                return skip("freezable")
            tax_bps = int(info["transfer_fee_bps"] or 0)
            if tax_bps > int(tr.max_transfer_fee_bps):
                return skip("transfer_fee")
            await asyncio.sleep(max(0.0, float(tr.extra_latency_sec)))
            try:
                tokens, q = await self.jup.buy(mint, size, low=True)
            except QuoteError as e:
                return skip("rate_limited" if "ölçüm atlandı" in str(e) else "no_quote")
            if not tokens:
                return skip("no_quote")
            if float(q.get("priceImpactPct") or 0) * 100 > float(self.cfg.risk.max_price_impact_pct):
                return skip("illiquid")
        sol_usd = await self.jup.sol_usd()
        fee, rent = self.fee(), self.rent()
        tax = size * 2 * tax_bps / 10000
        now = time.time()
        pid = self.db.insert_position(
            book="lab", policy="lab", trader_id=t["id"], mint=mint, symbol=s.get("symbol"), signal_ts=s["ts"],
            opened_ts=now, latency=now - s["ts"], trader_price_usd=s.get("trader_price_usd"),
            entry_price_sol=size / tokens, tokens=tokens, cost_sol=size + fee + rent + tax, rent_sol=rent,
            fee_paid_sol=fee + tax, peak_price_sol=size / tokens, last_quote_ts=now, sol_usd_open=sol_usd,
            last_mark_sol=size, mark_ts=now, trader_usd=s.get("usd"),
            order_usd=strategy.order_usd(self.db, t["id"], mint, s["ts"], s.get("usd"), sid), signal_id=sid)
        self.lab.open(pid)
        C["opened"] += 1
        if self.rpc is not None and t["wallet"]:   # fikir 1-4: trader'ın bakiyesi (ölçüm; hata = kayıt yok)
            rb = getattr(self, "rpc_bg", None) or self.rpc     # 15 Ekim: ikinci sağlayıcı varsa USDC sorgusu yok (Helius)
            self._spawn(fikirmod.log_balance(rb, self.db, pid, t["wallet"], with_usdc=getattr(rb, "second", None) is None),
                        "trader bakiyesi")
        return pid

    # ------------------------------------------------------------------ canlı defter girişi (beyin)
    def _brain_block(self, mint: str, size: float) -> str | None:
        """Fiziksel engeller: aynı token açık, bekleyen işlem, stop sonrası, nakit."""
        lv = self.cfg.live
        if mint in self.pending_live or self.db.one("SELECT 1 FROM positions WHERE status='open' AND book='live' AND mint=?",
                                                    (mint,)):
            return "already_open"
        if mint in self.pending_tx_mints():
            return "tx_pending"
        st = self.db.last_closed("live", mint, None, "stop_loss")
        if st and time.time() - st < strategy.STOP_BLACKLIST_H * 3600:
            return "recent_stop"
        need = size + self.fee() + self.rent()
        if self.real_mode:
            if self.wallet_balance is None or self.wallet_balance - need < float(lv.reserve_sol):
                return "insufficient_cash"
        elif self.db.live_cash(float(lv.start_balance_sol), self.sim_since()) - len(self.pending_live) * need - need < float(lv.reserve_sol):
            return "insufficient_cash"
        return None

    def _skip(self, t, s, sid, reason, arm=None):
        self.brain_counts[reason] += 1
        self.db.signal_result(sid, brain_action="skipped", brain_reason=reason, brain_arm=arm)
        self._event("skip", "live", t["handle"], s["symbol"], reason=reason)
        return None

    async def _copy_buy(self, t, s, sid):
        """KOPYA SİSTEMİ girişi: onaylı trader'ın yeni token alımı → beklemeden, en yakın fiyatla. Filtre yok (token
        bilgisi beklenmez); fiziksel engeller, fiyat kaçması (copy.max_chase_pct) ve risk limitleri geçerli."""
        tr, mint, k = self.cfg.trade, s["mint"], self.cfg.copy
        arm = kopyamod.POLICY
        if not self.kopya.approved(t["id"]):
            st = self.kopya.state(t["id"])
            return self._skip(t, s, sid, "copy_suspended" if st == kopyamod.ASKIDA else "not_approved")
        if time.time() - s["ts"] > float(tr.max_entry_delay_sec):
            return self._skip(t, s, sid, "too_late", arm)
        if s.get("usd") is not None and float(s["usd"]) < kopyamod.MIN_EP_USD:
            return self._skip(t, s, sid, "dust", arm)   # deneme alımı: trader'ın puanına da girmeyen tozla girilmez
        cd = float(k.reentry_cooldown_min or 0) * 60
        if cd > 0 and self._recent_exit(mint, time.time() - cd):
            return self._skip(t, s, sid, "reentry", arm)
        if time.time() - self._untradable.get(mint, 0) < float(tr.untradable_ttl_min) * 60:
            return self._skip(t, s, sid, "untradable", arm)
        d = self.risk(t["id"], copy=True)
        if d.block:
            return self._skip(t, s, sid, d.block, arm)
        sc = self.db.one("SELECT n, roi, ex_best, usd FROM kopya_score WHERE trader_id=?", (t["id"],))
        info = {"copy": True, "mult": self.kopya.size_mult(self.real_mode), "score": dict(sc) if sc else None}
        if str(k.conviction_mode or "rel") == "usd":      # 14 Ekim: alımın mutlak $ tutarına göre
            rel = float(s["usd"]) if s.get("usd") else None
            conv = kopyamod.conviction(rel, k, "conviction_usd")
        else:
            rel = self._trader_rel(t["id"], s.get("usd"), s["ts"])
            conv = kopyamod.conviction(rel, k)
        if conv != 1.0:
            info.update(mult=round(float(info["mult"]) * conv, 4), conv=conv, rel=round(rel, 2))
        if self._crowd(t, s):
            info["crowd"] = True
        order = strategy.order_usd(self.db, t["id"], mint, s["ts"], s.get("usd"), sid)
        return await self._execute_entry(t, s, sid, d, info, arm, kopyamod.POLICY, order, float(k.max_chase_pct or 0))

    def _trader_rel(self, tid: int, usd, ts: float) -> float | None:
        """Bu alım, trader'ın son 7 gündeki alımlarının (medyan $) kaç katı; az veri -> None."""
        if not usd:
            return None
        rows = [r["usd"] for r in self.db.q("SELECT usd FROM signals WHERE trader_id=? AND side='buy' AND usd>0 AND ts<? "
                                            "AND ts>=?", (tid, ts - 1, ts - 7 * 86400))]
        if len(rows) < int(self.cfg.copy.conviction_min_n or 5):
            return None
        rows.sort()
        med = rows[len(rows) // 2]
        return float(usd) / med if med else None

    def _crowd(self, t, s) -> bool:
        """Kalabalık beklenir mi: çok takip edilen trader ya da büyük alım (bkz. copy.crowd_*)."""
        k = self.cfg.copy
        if int(k.crowd_priority_lamports or 0) <= 0:
            return False
        if s.get("usd") and float(s["usd"]) >= float(k.crowd_usd or 1e18):
            return True
        try:
            r = self.db.one("SELECT followers FROM trader_followers WHERE wallet=?", (t["wallet"],))
        except Exception:  # noqa: BLE001  (tablo yok: kadro yöneticisi henüz çalışmadı)
            r = None
        return bool(r and r["followers"] is not None and r["followers"] >= int(k.crowd_followers or 10**12))

    def _recent_exit(self, mint: str, since: float) -> bool:
        """Bu token'dan since'ten beri çıktık mı: gerçek/SİM canlı defter ya da laboratuvarın runner/kopya kolu."""
        return bool(self.db.one("SELECT 1 FROM positions WHERE mint=? AND book='live' AND status='closed' AND closed_ts>=?",
                                (mint, since))
                    or self.db.one("SELECT 1 FROM lab_arms a JOIN positions p ON p.id=a.pid WHERE p.mint=? AND p.book='lab' "
                                   "AND a.arm IN ('runner','copy') AND a.done=1 AND a.ret IS NOT NULL AND a.exit_ts>=?",
                                   (mint, since)))

    async def _brain_buy(self, t, s, sid, feat: asyncio.Task | None = None):
        """CANLI DEFTER: beyin bu durumda (alım büyüklüğü x token yaşı) şartları geçen bir yöntem öğrendiyse onunla,
        yoksa keşifle (yarım tutar) girer. Giriş filtreleri: kalabalık, fiyat farkı, fiziksel engeller, risk."""
        tr, mint = self.cfg.trade, s["mint"]
        C = self.brain_counts

        def skip(reason, arm=None):
            C[reason] += 1
            self.db.signal_result(sid, brain_action="skipped", brain_reason=reason, brain_arm=arm)
            self._event("skip", "live", t["handle"], s["symbol"], reason=reason)
            return None
        order = strategy.order_usd(self.db, t["id"], mint, s["ts"], s.get("usd"), sid)
        f = None
        if feat is not None:
            try:
                f = await asyncio.wait_for(asyncio.shield(feat), timeout=float(tr.feature_wait_sec))
            except Exception:  # noqa: BLE001
                f = None
        if f is None:
            C["age_unknown"] += 1
        age = (f or {}).get("age_min")
        self.db.signal_result(sid, brain_cell=brainmod.cell_of(order, age))
        if time.time() - s["ts"] > float(tr.max_entry_delay_sec):
            return skip("too_late")
        if time.time() - self._untradable.get(mint, 0) < float(tr.untradable_ttl_min) * 60:
            return skip("untradable")
        bs_cap = float(self.cfg.brain.max_bs5m or 0)
        if bs_cap > 0 and (f or {}).get("bs5m") is not None and float(f["bs5m"]) >= bs_cap:
            return skip("momentum")   # alım hacmi satımın ≥2 katı = tepe; laboratuvar iki yarıda da zararlı
        liq = (f or {}).get("liq")
        if liq is not None:   # LİKİDİTE BANDI (11 Ekim): sığ havuz ve büyük token dışarıda (bkz. config brain.min_liq_usd)
            lo, hi = float(self.cfg.brain.min_liq_usd or 0), float(self.cfg.brain.max_liq_usd or 0)
            if lo > 0 and float(liq) < lo:
                return skip("liq_thin")
            if hi > 0 and float(liq) >= hi:
                return skip("liq_deep")
        crowd_at = int(self.cfg.brain.crowd_skip_at or 0)
        if crowd_at > 0:  # kalabalık = geç kalınmış alım (laboratuvar: iki yarıda da -%11)
            crowd = self._consensus(mint, t["id"], float(tr.crowd_window_min) * 60)
            self.db.signal_result(sid, consensus=crowd)
            if crowd >= crowd_at:
                return skip("crowded")
        if self.exact and bool(self.cfg.brain.proven_only):
            # KANIT KAPISI: gerçek para yalnız laboratuvarda kanıtlı trader'a, onun kanıtlı yöntemiyle, tam tutarla.
            pr = self.brain.proof(t["id"])
            if not pr:
                return skip("unproven")
            arm = pr["arm"]
            info = {"cell": brainmod.cell_of(order, age), "proven": True, "arm": arm, "mean": pr["mean"],
                    "lcb": pr["ex_top"], "n": pr["n"], "mult": brainmod.PROOF_MULT}
        else:
            arm, info = self.brain.decide(order, age, t["id"])
            if not arm and info.get("reason") == "brain_no_edge" and self.explore_on():
                arm, info = self.brain.explore(order, age, t["id"])
        if not arm:
            return skip(info["reason"], info.get("arm"))
        d = self.risk(t["id"], explore=bool(info.get("explore")))
        if d.block:
            return skip(d.block, arm)
        policy = (brainmod.PRV_PREFIX if info.get("proven") else
                  brainmod.EXP_PREFIX if info.get("explore") else "arm:") + arm
        return await self._execute_entry(t, s, sid, d, info, arm, policy, order, float(self.cfg.brain.max_chase_pct or 0))

    def _entry_size(self, d, info: dict) -> float:
        return round(min(float(self.cfg.risk.max_size_sol), max(float(self.cfg.risk.min_size_sol),
                                                                d.size * float(info["mult"]))), 4)

    def _real_loser(self, tid: int) -> bool:
        """Gerçek parada bu trader'dan son risk.real_block_days günde en az real_block_n işlem kapandı ve toplam eksi.
        12 Ekim akşam: yalnız kopya sisteminin (yeniden) başlangıcından (meta copy_since) sonra AÇILAN işlemler sayılır -
        eski sistemlerin (exp:/prv:) ve sıfırlama öncesinin zararları yeni başlangıçta trader'ı engellemez."""
        r = self.cfg.risk
        n = int(r.real_block_n or 0)
        if n <= 0:
            return False
        # birebir SİM: gerçek moddaki gibi gerçek işlemler + SİM başlangıcından sonraki sim işlemleri birlikte sayılır
        sim_ok = 1 if (self.exact and not self.real_mode) else 0
        row = self.db.one("SELECT COUNT(*) c, COALESCE(SUM(pnl_sol),0) s FROM positions WHERE book='live' AND "
                          "(real=1 OR (?=1 AND real=0 AND opened_ts>=?)) AND "
                          "status='closed' AND trader_id=? AND closed_ts>=? AND opened_ts>=?",
                          (sim_ok, self.sim_since(), tid, time.time() - float(r.real_block_days or 7) * 86400, self.kopya.since()))
        return row["c"] >= n and row["s"] < 0

    def _split_first(self, size: float, info: dict) -> float:
        """Bölünmüş girişte ilk alım (en az risk.min_size_sol; kalan split_min_sol'dan küçükse bölünmez)."""
        k = self.cfg.copy
        if not (self.exact and info.get("copy") and k.split_enabled):
            return size
        first = max(round(size * float(k.split_first or 0.5), 4), float(self.cfg.risk.min_size_sol))
        return first if size - first >= float(k.split_min_sol or 0.01) else size

    async def _execute_entry(self, t, s, sid, d, info: dict, arm: str, policy: str, order, chase_cap: float,
                             retry: bool = False):
        """Karar verildi: tutar, fiziksel engeller, teklif, fiyat farkı, gerçek/SİM alım (beyin ve kopya ortak).
        retry=True: düşüş beklemesinden gelen deneme; fiyat hâlâ yüksekse sessizce "chase" döner (izleme sürer)."""
        tr, mint = self.cfg.trade, s["mint"]
        C = self.brain_counts

        def skip(reason, arm=None):
            return self._skip(t, s, sid, reason, arm)
        if self.exact and self._real_loser(t["id"]):
            return skip("real_loser", arm)
        size = self._entry_size(d, info)
        why = self._brain_block(mint, size)
        if why:
            return skip(why, arm)
        self.pending_live.add(mint)
        try:
            try:
                minfo = await self.mints.get(mint)
            except Exception:  # noqa: BLE001
                return skip("no_info", arm)
            if tr.skip_freezable and minfo["freeze"]:
                return skip("freezable", arm)
            tax_bps = int(minfo["transfer_fee_bps"] or 0)
            if tax_bps > int(tr.max_transfer_fee_bps):
                return skip("transfer_fee", arm)
            tax = size * 2 * tax_bps / 10000
            sol_usd = await self.jup.sol_usd()
            tm = {"recv": s.get("received_ts"), "start": time.time()}   # 14 Ekim: adım süreleri (txs.ctx 't')
            bps_buy = int(self.cfg.trade.slippage_bps_buy) if self.exact else 300
            leg = self._split_first(size, info)
            try:
                tokens0, q0 = await self.jup.buy(mint, leg, bps_buy)
                q0_ts = time.time()
                impact = float(q0.get("priceImpactPct") or 0) * 100
                cap = float(self.cfg.risk.max_price_impact_pct)
                if impact > cap:   # tek seferlik kötü rota/teklif olabilir: kısa bekleyip bir kez daha sor
                    first = impact
                    await asyncio.sleep(IMPACT_RETRY_SEC)
                    tokens0, q0 = await self.jup.buy(mint, leg, bps_buy)
                    q0_ts = time.time()
                    impact = float(q0.get("priceImpactPct") or 0) * 100
                    log.info("  %s: fiyat etkisi %%%.2f > sınır %%%.1f (%.4f SOL) - yeniden teklif: %%%.2f",
                             s["symbol"], first, cap, leg, impact)
                if impact > cap:
                    full = size
                    size = round(size * cap / impact, 4)
                    if size < float(self.cfg.risk.min_size_sol):
                        log.info("ATLANDI %s (%s): sığ havuz - %.4f SOL için fiyat etkisi %%%.2f (sınır %%%.1f)",
                                 s["symbol"], t["handle"], full, impact, cap)
                        return skip("illiquid", arm)
                    leg = self._split_first(size, info)
                    tokens0, q0 = await self.jup.buy(mint, leg, bps_buy)
                    q0_ts = time.time()
                tm["quote"] = q0_ts
                back, _ = await self.jup.sell(mint, tokens0)
                tm["rt"] = time.time()
            except QuoteError as e:
                if "not tradable" in str(e).lower() or "NOT_TRADABLE" in str(e):
                    self._untradable[mint] = time.time()
                    if len(self._untradable) > 5000:
                        self._untradable.clear()
                    return skip("untradable", arm)
                return skip("no_quote", arm)
            rt = (1 - back / leg) * 100 + 2 * tax_bps / 100
            if rt > float(tr.max_round_trip_loss_pct):
                return skip("round_trip", arm)
            cost_pct = rt + self.fixed_cost_sol() / size * 100   # giriş+çıkış: makas/etki + vergi + ücretler
            cap_cost = float(getattr(tr, "max_total_cost_pct", 0) or 0)
            if cap_cost > 0 and cost_pct > cap_cost:
                log.info("ATLANDI %s (%s): giriş+çıkış maliyeti %%%.1f > sınır %%%.1f (%.4f SOL)",
                         s["symbol"], t["handle"], cost_pct, cap_cost, size)
                return skip("total_cost", arm)
            chase = None
            if s.get("trader_price_usd") and sol_usd:
                chase = (leg * sol_usd / tokens0 / s["trader_price_usd"] - 1) * 100
            if retry:
                if chase is not None and chase > float(self.cfg.copy.chase_wait_pct or 0):
                    return "chase"   # teklif ile deneme arasında fiyat yine kaçtı: izleme sürer
            elif chase_cap > 0 and chase is not None and chase > chase_cap:  # dik sıçramanın tepesinden alma
                self.db.signal_result(sid, chase_pct=chase)
                if info.get("copy") and self._start_chase_wait(t, s, sid, info, arm, policy, order, chase_cap, chase):
                    return skip("chase_wait", arm)
                return skip("chase", arm)
            if info.get("explore") and not self.explore_on():
                return skip("explore_real", arm)
            common = dict(trader_id=t["id"], symbol=s["symbol"], signal_ts=s["ts"], chase_pct=chase,
                          trader_price_usd=s.get("trader_price_usd"), sol_usd_open=sol_usd, policy=policy)
            if self.real_mode:
                ctx = dict(common, rt=rt, trader_usd=s.get("usd"), order_usd=order, signal_id=sid, brain=info)
                if info.get("crowd"):   # kalabalık: sabit yüksek öncelik ücreti (executor._swap_body)
                    ctx.update(crowd=True, priority_lamports=int(self.cfg.copy.crowd_priority_lamports))
                buy_size = leg                  # 14 Ekim: bölünmüş giriş - ilk alım (_split_first), kalan bölünme olarak
                if leg < size:
                    ctx["split"] = {"sol": round(size - leg, 6)}
                    ctx["brain"] = dict(info, split=True)
                ctx["in_sol"] = buy_size        # piyasa bazlı giriş fiyatı (hesap kirası / ücret hariç)
                tm["gate"] = time.time()
                ctx["t"] = tm
                ctx["_quote"] = (q0, q0_ts)     # yürütücü alır ve deftere yazmadan çıkarır
                try:
                    r = await self.ex.buy(mint, buy_size, ctx)
                except Exception as e:  # noqa: BLE001
                    log.warning("GERÇEK ALIM BAŞARISIZ %s (%s): %s: %s", s["symbol"], t["handle"], type(e).__name__, e)
                    await self.notify(f"<b>Alım başarısız</b> · {E(s['symbol'])} · {E(t['handle'])}\n"
                                      f"{E(str(e)[:200] or type(e).__name__)}")
                    return skip("exec_failed", arm)
                if r["status"] == "confirmed":
                    if not await self.apply_tx(r["tx_id"], r["result"]):
                        log.info("gerçek alım %s: işlem mutabakatla zaten uygulanmış", s["symbol"])
                    self.db.signal_result(sid, brain_action="opened", brain_reason=None, brain_arm=arm, chase_pct=chase)
                    C["opened"] += 1
                    return True
                if r["status"] == "unknown":
                    await self.notify(f"<b>Alım onay bekliyor</b> · {E(s['symbol'])}\n"
                                      f"Zincirde gerçekleşirse pozisyon kendiliğinden açılır.")
                    return skip("exec_pending", arm)
                err = str(r.get("error") or r["status"])
                if "6001" in err:
                    err += " = kayma sınırı aşıldı (fiyat, teklif ile gönderim arasında kaçtı)"
                log.warning("GERÇEK ALIM ZİNCİRDE BAŞARISIZ %s (%s): %s", s["symbol"], t["handle"], err)
                await self.notify(f"<b>Alım zincirde başarısız</b> · {E(s['symbol'])} · {E(t['handle'])}\n"
                                  f"{E(err[:200])}")
                return skip("exec_failed", arm)
            await asyncio.sleep(float(tr.extra_latency_sec))   # SİM dolumu: zincire girme süresi kadar sonra
            if self.cancel.get((t["id"], mint), 0) >= s["ts"]:   # bu alımdan SONRA tamamını sattı
                return skip("trader_exited", arm)
            buy = leg if self.exact else size          # birebir SİM: bölünmüş girişin ilk yarısı
            try:
                tokens, _ = await self.jup.buy(mint, buy, bps_buy)
                back, _ = await self.jup.sell(mint, tokens)
            except QuoteError:
                return skip("no_quote", arm)
            fee, rent = self.fee(), self.rent()
            ast = {}
            if buy < size and s.get("trader_price_usd") and sol_usd:
                tr_sol = float(s["trader_price_usd"]) / float(sol_usd)
                ast["split"] = {"sol": round(size - buy, 6), "tr": tr_sol, "until": time.time() + float(self.cfg.copy.split_sec or 600),
                                "st": "wait" if tr_sol < buy / tokens else "none"}   # gerçekteki apply_tx ile aynı kural
            self.db.insert_position(
                book="live", mint=mint, **common, opened_ts=time.time(), latency=time.time() - s["ts"],
                entry_price_sol=buy / tokens, tokens=tokens, cost_sol=buy + fee + rent + tax, rent_sol=rent,
                fee_paid_sol=fee + tax, last_mark_sol=back - fee + self.rent_back(), peak_price_sol=back / tokens,
                last_quote_ts=time.time(), arm_state=json.dumps(ast), order_usd=order, trader_usd=s.get("usd"), signal_id=sid)
            self.db.signal_result(sid, brain_action="opened", brain_reason=None, brain_arm=arm, chase_pct=chase)
            C["opened"] += 1
            self._event("open", "live", t["handle"], s["symbol"], chase=chase, usd=s.get("usd"))
            if info.get("copy"):
                log.info("KOPYA GİRİŞİ %s %s · tutar %.4f SOL", t["handle"], s["symbol"], size)
            else:
                log.info("BEYİN %s %s %s: %s · %s · tutar %.4f SOL", "KEŞİF" if info.get("explore") else "GİRİŞİ",
                         t["handle"], s["symbol"], info.get("cell"), brainmod.ARM_TR.get(arm, arm), size)
            await self._notify_entry(t["handle"], s["symbol"], size, sol_usd, chase, False, arm, info, order)
            return True
        finally:
            self.pending_live.discard(mint)

    # ------------------------------------------------------------------ düşüş bekleme (kopya, fiyat kaçınca)
    def _start_chase_wait(self, t, s, sid, info, arm, policy, order, chase_cap, chase) -> bool:
        k = self.cfg.copy
        mint = s["mint"]
        if float(k.chase_wait_min or 0) <= 0 or mint in self._chase_waits \
                or len(self._chase_waits) >= int(k.chase_wait_max or 0):
            return False
        peak = float(k.chase_wait_peak_pct or 0)
        if peak > 0 and chase >= peak:   # sinyalde zaten tepe kuralının üstünde: beklemeye değmez
            return False
        self._chase_waits.add(mint)
        log.info("DÜŞÜŞ BEKLENİYOR %s (%s): fiyat trader'ınkinden %+.1f%%; %g dk boyunca trader'ın fiyatı izlenir",
                 s["symbol"], t["handle"], chase, float(k.chase_wait_min))
        self._spawn(self._chase_wait(t, dict(s), sid, dict(info, waited=True), arm, policy, order, chase_cap),
                    "düşüş bekleme")
        return True

    async def _chase_wait(self, t, s, sid, info, arm, policy, order, chase_cap):
        """Trader tamamını satmadıkça ve süre dolmadıkça teklif al; dolum trader'ın fiyatına inince normal girişi dene."""
        k, mint, tid = self.cfg.copy, s["mint"], t["id"]
        end = s["ts"] + float(k.chase_wait_min) * 60
        outcome = "chase"   # süre doldu: kayıt 'Fiyat kaçmış' olarak kalır
        try:
            while time.time() < end:
                await asyncio.sleep(float(k.chase_wait_sec or 15))
                if self.cancel.get((tid, mint), 0) >= s["ts"]:
                    outcome = "trader_exited"
                    break
                if not self.copy_on() or not self.kopya.approved(tid):
                    outcome = "not_approved"
                    break
                if mint in self.pending_live or self.db.one(
                        "SELECT 1 FROM positions WHERE status='open' AND book='live' AND mint=?", (mint,)):
                    outcome = "already_open"
                    break
                d = self.risk(tid)
                if d.block or not s.get("trader_price_usd"):
                    continue   # geçici engel (tavan, duraklatma): süre içinde açılabilir
                try:
                    tokens0, _ = await self.jup.buy(mint, self._entry_size(d, info), low=True)
                    sol_usd = await self.jup.sol_usd()
                except Exception:  # noqa: BLE001
                    continue
                if not tokens0 or not sol_usd:
                    continue
                chase = (self._entry_size(d, info) * sol_usd / tokens0 / s["trader_price_usd"] - 1) * 100
                peak = float(k.chase_wait_peak_pct or 0)
                if peak > 0 and chase >= peak:   # beklerken tepe kuralını aştı: geri gelirse de girilmez
                    outcome = "spiked"
                    break
                if chase > float(k.chase_wait_pct or 0):
                    continue
                log.info("DÜŞÜŞ GELDİ %s (%s): fiyat farkı %+.1f%% - giriliyor", s["symbol"], t["handle"], chase)
                r = await self._execute_entry(t, s, sid, d, info, arm, policy, order, chase_cap, retry=True)
                if r == "chase":
                    continue
                if r is True:   # ölçüm için kalıcı iz: normal girişlerde brain_reason boş kalır
                    self.db.signal_result(sid, brain_reason="chase_wait_opened")
                return   # girdi (True) ya da başka bir engelle atlandı (kaydı _execute_entry yazdı)
            self.db.signal_result(sid, brain_reason=outcome)
            log.info("düşüş beklemesi bitti %s (%s): %s", s["symbol"], t["handle"], label(outcome))
        finally:
            self._chase_waits.discard(mint)

    async def _notify_entry(self, handle, symbol, size, sol_usd, chase, real, arm, info, order):
        """14 Ekim sade biçim: 1) <b>Alım</b> · TOKEN · tutar, 2) trader'ın alımı ve neden bu tutar.
        SİM: başlık "Alım (SİM)", sessiz."""
        money = self._money(size, sol_usd)
        info = info or {}
        bought = f"{E(handle)} {fmt_money(float(order or 0), '$', False)} aldı"
        chase_s = f"fiyat farkı {fmt_pct(chase)}" if chase is not None else ""
        if info.get("copy") or arm == kopyamod.POLICY:
            sc = info.get("score") or {}
            parts = [bought, chase_s,
                     "fiyat kaçmıştı, düşünce girildi" if info.get("waited") else "",
                     f"inanç {_trn(float(info['conv']))}x" if info.get("conv") else "",
                     "ilk yarı" if info.get("split") else "",
                     "kalabalık: yüksek öncelik" if info.get("crowd") and real else "",
                     f"ısınma {_trn(float(info['mult']))}x" if not info.get("conv") and float(info.get("mult") or 1) < 1
                     else ""]
            tail = " · ".join(x for x in parts if x)
            if sc.get("n") and sc.get("roi") is not None:
                tail += (f"\n{E(handle)} son {float(self.cfg.copy.window_days):g} gün: {sc['n']} işlem, işlem başı "
                         f"{fmt_pct(sc['roi'] * 100, 0)}")
            await self.notify(f"<b>Alım{'' if real else ' (SİM)'}</b> · {E(symbol)} · {money}\n{tail}", silent=not real)
            return
        tail = " · ".join(x for x in (bought, E(brainmod.ARM_TR[arm]) if arm else "", chase_s) if x)
        if info.get("proven") and real:
            await self.notify(f"<b>Alım · kanıtlı trader</b> · {E(symbol)} · {money}\n{tail}"
                              f" · kanıt {info.get('n', 0)} sonuç, en iyi hariç {fmt_pct(float(info.get('lcb') or 0) * 100, 0)}")
            return
        if info.get("explore"):
            await self.notify(f"<b>Alım · keşif{'' if real else ' (SİM)'}</b> · {E(symbol)} · {money}\n{tail}",
                              silent=not real)
            return
        await self.notify(f"<b>Alım{'' if real else ' (SİM)'}</b> · {E(symbol)} · {money}\n{tail}"
                          + (f" · güven {_trn(float(info['mult']))}x" if info.get("mult") else ""), silent=not real)

    # ------------------------------------------------------------------ satım (trader sattı)
    async def _sell(self, t, s, sid, reason: str = "trader_sold"):
        """Trader sattı: laboratuvar yöntemlerine bildir; canlı defterde yöntemi trader satışını izleyenler (follow/runner)
        tepki verir. frac None = tamamı (ya da oran bilinmiyor)."""
        mint = s["mint"]
        frac = s.get("fraction")
        if frac is not None and frac >= 0.9:
            frac = None
        if frac is None:
            now = time.time()
            self.cancel[(t["id"], mint)] = now
            if len(self.cancel) > 5000:
                self.cancel = {k: v for k, v in self.cancel.items() if now - v < 3600}
        allpos = self.db.q("SELECT * FROM positions WHERE status='open' AND trader_id=? AND mint=?", (t["id"], mint))
        for lp in [p for p in allpos if p["book"] == "lab"]:
            self._spawn(self.lab.on_trader_sell(lp, frac), "laboratuvar satış")
        # fikir 3-5 (lab 'cl_ot' kolu): aynı token'ı tutan BAŞKA trader'ların laboratuvar pozisyonları
        for lp in self.db.q("SELECT * FROM positions WHERE status='open' AND book='lab' AND mint=? AND trader_id!=?",
                            (mint, t["id"])):
            self._spawn(self.lab.on_other_sell(lp, frac), "laboratuvar başka satış")
        # 14 Ekim gece: canlı - başka bir trader bu token'ın en az yarısını sattı -> gerçek kopya pozisyonundan çık
        k = self.cfg.copy
        if k.other_sold and (frac is None or frac >= float(k.other_sold_frac or 0.5)):
            for op in self.db.q("SELECT * FROM positions WHERE status='open' AND book='live' AND real=1 AND mint=? "
                                "AND trader_id!=? AND policy=?", (mint, t["id"], kopyamod.POLICY)):
                log.info("BAŞKA TRADER SATTI: %s %s'nin %s - pozisyondan çıkılıyor", t["handle"],
                         "tamamını" if frac is None else f"%{frac * 100:.0f}'ini", op["symbol"])
                self._real_exit(op["id"], self._close(op, "other_sold"), f"başka trader sattı {op['symbol']}")
        poss = [p for p in allpos if p["book"] == "live"]
        if not poss:
            self.db.signal_result(sid, brain_action="ignored", brain_reason="no_position")
            return
        trader_px = s.get("trader_price_usd")
        real = [p for p in poss if p["real"]]
        sim = [p for p in poss if not p["real"]]
        jobs = [self._exit(p, reason, frac, trader_px) for p in real]
        if sim:
            async def sim_exit():
                await asyncio.sleep(float(self.cfg.trade.extra_latency_sec))
                for p in sim:
                    await self._exit(p, reason, frac, trader_px)
            jobs.append(sim_exit())
        for r in await asyncio.gather(*jobs, return_exceptions=True):
            if isinstance(r, Exception):
                log.error("satış takibi hatası (%s %s)", t["handle"], s.get("symbol"), exc_info=r)
        self.db.signal_result(sid, brain_action="closed" if frac is None else "partial")

    async def _exit(self, p, reason: str, frac: float | None = None, trader_px: float | None = None) -> bool:
        if strategy.policy_of(p) == kopyamod.POLICY and reason == "trader_sold":
            p = self.db.position(p["id"]) or p
            if p["status"] != "open":
                return False
            val = p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]
            a = kopyamod.mirror(float(p["mirror_pending"] or 0), frac, val or 0, float(self.cfg.copy.mirror_min_sol))
            if a[0] == "all":
                return await self._close(p, reason, trader_px=trader_px)
            if a[0] == "wait":
                self.db.update(p["id"], mirror_pending=a[1])
                log.info("  %s: trader %%%.0f sattı - dilim küçük, birikti (%%%.0f)", p["symbol"], (frac or 0) * 100,
                         a[1] * 100)
                return False
            self.db.update(p["id"], mirror_pending=a[1])   # satış başarısız olursa birikim kaybolmasın (başarıda 0)
            return await self._partial(p, a[1], "partial")
        arm = brainmod.arm_of(strategy.policy_of(p))
        if arm and reason == "trader_sold":
            p = self.db.position(p["id"]) or p
            if p["status"] != "open":
                return False
            st = json.loads(p["arm_state"] or "{}")
            a = brainmod.arm_trader_sell(arm, st, frac)
            self.db.update(p["id"], arm_state=json.dumps(st))
            if not a:
                log.info("  %s: trader sattı - yöntem (%s) trader satışını takip etmiyor, tutuluyor", p["symbol"],
                         brainmod.ARM_TR.get(arm, arm))
                return False
            if a[0] == "all":
                return await self._close(p, reason, trader_px=trader_px)
            return await self._partial(p, a[1], "partial")
        return await self._close(p, reason, trader_px=trader_px)

    # ------------------------------------------------------------------ kapanış
    def _sim_net(self, gross: float) -> float:
        return gross - self.fee() + self.rent_back()

    def _has_pending_sell(self, pid: int) -> bool:
        return bool(self.db.one("SELECT 1 FROM txs WHERE position_id=? AND kind='sell' AND status IN "
                                "('sending','unknown')", (pid,)))

    async def _close(self, p, reason: str, quoted_gross: float | None = None, trader_px: float | None = None) -> bool:
        pid = p["id"]
        if pid in self.closing:
            # başka bir satış sürüyor: kapanış isteği kaybolmasın -> kaydedilir, izleme döngüsü bitince kapatır
            cur = self.db.position(pid)
            if cur and cur["status"] == "open" and not cur["exit_requested"]:
                self.db.update(pid, exit_requested=reason)
            return False
        self.closing.add(pid)
        try:
            await self._await_add(pid)
            p = self.db.position(pid)
            if not p or p["status"] != "open":
                return False
            if p["real"]:
                return await self._real_sell(p, None, {"op": "close", "reason": reason, "trader_px": trader_px})
            try:
                gross = quoted_gross if quoted_gross is not None else (await self.jup.sell(p["mint"], p["tokens"]))[0]
            except QuoteError as e:
                limited = "ölçüm atlandı" in str(e)
                self.db.update(pid, exit_requested=p["exit_requested"] or reason,
                               fail_count=(p["fail_count"] or 0) + (0 if limited else 1))
                log.info("  %s satılamadı (%s), tekrar denenecek", p["symbol"], e)
                await self._maybe_writeoff(pid)
                return False
            sol_usd = await self.jup.sol_usd()
            if trader_px and sol_usd and p["tokens"]:
                self.db.update(pid, exit_vs_trader_pct=((gross / p["tokens"]) * sol_usd / trader_px - 1) * 100)
            self.db.close_position(pid, self._sim_net(gross), reason, sol_usd)
            await self._after_close(self.db.position(pid), reason)
            return True
        finally:
            self.closing.discard(pid)

    async def _partial(self, p, frac: float, op: str, step: int | None = None, mult: float | None = None) -> bool:
        """Kısmi satış: op = partial (trader kısmen sattı) | initial (ana para) | ladder (kademe)."""
        pid = p["id"]
        if pid in self.closing:
            return False
        self.closing.add(pid)
        try:
            await self._await_add(pid)
            p = self.db.position(pid)
            if not p or p["status"] != "open":
                return False
            tokens = p["tokens"] * frac
            if p["real"]:
                return await self._real_sell(p, tokens, {"op": op, "frac": frac, "step": step, "mult": mult})
            try:
                gross, _ = await self.jup.sell(p["mint"], tokens)
            except QuoteError:
                return False
            net = gross - self.fee()
            self._apply_partial(p, tokens, net, op, frac, step)
        finally:
            self.closing.discard(pid)
        await self._notify_partial(self.db.position(pid), net, op, frac, mult)
        return True

    def _apply_partial(self, p, tokens_sold: float, net: float, op: str, frac: float, step: int | None):
        mark = p["last_mark_sol"] if p["last_mark_sol"] is not None else p["cost_sol"]
        upd = dict(tokens=max(0.0, p["tokens"] - tokens_sold), realized_sol=(p["realized_sol"] or 0) + net,
                   last_mark_sol=max(0.0, mark * (1 - frac)))
        if op == "initial":
            upd["initial_taken"] = 1
        if op == "ladder" and step:
            upd["ladder_done"] = step
        if op == "copy_tp" and step:
            upd["ladder_done"] = step
            upd["initial_taken"] = 1
        if op == "partial":
            upd["mirror_pending"] = 0
        self.db.update(p["id"], **upd)

    async def _notify_partial(self, p, net: float, op: str, frac: float, mult: float | None):
        t = self.db.trader(p["trader_id"])
        self._event(op, p["book"], t["handle"], p["symbol"], frac=frac, mult=mult, net=net)
        tag = "" if p["real"] else " (SİM)"
        got = await self._usd(net, False)
        if op == "copy_tp":
            text = (f"<b>Kâr satışı{tag}</b> · {E(p['symbol'])} · {_trn(mult)}x\n%{frac * 100:.0f} satıldı → {got} cüzdana"
                    + (" · ana para çıktı, kalan sürüyor" if (p["ladder_done"] or 0) <= 1 else ""))
        elif op == "initial":
            text = f"<b>Ana para çıkarıldı{tag}</b> · {E(p['symbol'])}\n{got} cüzdana · kalan pozisyon sürüyor"
        elif op == "ladder":
            text = f"<b>Kâr satışı{tag}</b> · {E(p['symbol'])} · {_trn(mult)}x\nkalanın %{frac * 100:.0f}'i satıldı → {got} cüzdana"
        else:
            text = (f"<b>Kısmi satış{tag}</b> · {E(p['symbol'])}\n"
                    + (f"{E(t['handle'])} sattı, biz de: " if strategy.policy_of(p) == kopyamod.POLICY else "")
                    + f"%{frac * 100:.0f} satıldı → {got} cüzdana")
        await self.notify(text, silent=not p["real"])

    async def _after_close(self, p, reason: str):
        pnl, cost = p["pnl_sol"] or 0, p["cost_sol"] or 0
        pct = pnl / cost * 100 if cost else 0
        t = self.db.trader(p["trader_id"])
        mins = ((p["closed_ts"] or time.time()) - (p["opened_ts"] or time.time())) / 60
        log.info("ÇIKIŞ [%s%s] %s %s %s: %+.4f SOL (%+.0f%%)", p["book"], "/gerçek" if p["real"] else "",
                 t["handle"], p["symbol"], reason, pnl, pct)
        self._event("close", p["book"], t["handle"], p["symbol"], pct=pct, pnl=pnl, reason=reason, minutes=mins)
        if p["book"] != "live":
            return
        held = f"{mins:.0f} dk" if mins < 90 else f"{_trn(round(mins / 60, 1))} sa"
        text = (f"<b>Satış{'' if p['real'] else ' (SİM)'}</b> · {E(p['symbol'])} · {await self._usd(pnl)} ({fmt_pct(pct)})\n"
                f"{await self._usd(cost, False)} → {await self._usd(cost + pnl, False)} · {held} tutuldu · "
                f"{E(label(reason))} · {E(t['handle'])}")
        await self.notify(text, silent=not p["real"])

    async def _maybe_writeoff(self, pid: int):
        p = self.db.position(pid)
        age_h = (time.time() - p["opened_ts"]) / 3600
        if (p["fail_count"] or 0) >= 5 and age_h >= WRITEOFF_H and not p["real"]:
            self.db.close_position(pid, 0.0, "unsellable_writeoff", await self.jup.sol_usd())
            await self._after_close(self.db.position(pid), "unsellable_writeoff")

    async def manual_close(self, pid: int) -> str:
        p = self.db.position(pid)
        if not p or p["status"] != "open":
            return "Pozisyon açık değil"
        ok = await self._close(p, "manual")
        return "Kapatıldı" if ok else "Şu an satılamadı; tekrar denenecek"

    # ------------------------------------------------------------------ GERÇEK işlemler
    async def _real_sell(self, p, tokens: float | None, ctx: dict) -> bool:
        """Gerçek satış (closing kilidi çağıran tarafta). Bekleyen satış varsa yenisini göndermez."""
        if self._has_pending_sell(p["id"]):
            return False
        ctx = {**ctx, "position_id": p["id"], "boost": 1 + min(int(p["fail_count"] or 0), 4) * 0.5,
               "est_sol": (p["last_mark_sol"] or p["cost_sol"]) * (tokens / p["tokens"] if tokens and p["tokens"] else 1)}
        try:
            r = await self.ex.sell(p["mint"], tokens, ctx, position_id=p["id"])
        except ExecError as e:
            if getattr(e, "code", None) == "no_tokens":
                if await self._tokens_gone(p):
                    await self._external_close(p, "satış için cüzdanda token yok (iki kez, iki sağlayıcıda doğrulandı)")
                    return True
                self.db.update(p["id"], exit_requested=p["exit_requested"] or ctx.get("reason") or "manual",
                               fail_count=(p["fail_count"] or 0) + 1)
                log.warning("satış: %s cüzdanda görünmedi ama doğrulanmadı - kapatılmadı, tekrar denenecek", p["symbol"])
                return False
            self.db.update(p["id"], exit_requested=p["exit_requested"] or ctx.get("reason") or "manual",
                           fail_count=(p["fail_count"] or 0) + 1)
            log.warning("GERÇEK SATIŞ BAŞARISIZ %s: %s", p["symbol"], e)
            if (p["fail_count"] or 0) in (0, 4, 19):
                await self.notify(f"<b>Satış başarısız</b> · {E(p['symbol'])}\n{E(str(e)[:160])} · tekrar denenecek")
            return False
        if r["status"] == "confirmed":
            await self.apply_tx(r["tx_id"], r["result"])   # False = mutabakat zaten uyguladı; satış yine de gerçekleşti
            return True
        if r["status"] == "unknown":
            await self.notify(f"<b>Satış onay bekliyor</b> · {E(p['symbol'])}\n"
                              f"Zincirde gerçekleşirse kendiliğinden işlenir.")
            return False
        self.db.update(p["id"], exit_requested=p["exit_requested"] or ctx.get("reason") or "manual",
                       fail_count=(p["fail_count"] or 0) + 1)
        return False

    # ------------------------------------------------------------------ bölünmüş giriş / satış baskısı (14 Ekim gece)
    def _split_state(self, pid: int, st: str):
        p = self.db.position(pid)
        if not p:
            return
        a = json.loads(p["arm_state"] or "{}")
        if "split" in a:
            a["split"]["st"] = st
            self.db.update(pid, arm_state=json.dumps(a))

    def _maybe_split(self, p, price: float, now: float):
        """İkinci yarı: süre içinde fiyat trader fiyatının split_dip_pct altına indiyse alınır. Her pozisyonda en çok bir
        deneme; kâr satışı / kısmi satış / çıkış isteği / engel varsa bölünme biter."""
        if not p or p["status"] != "open":
            return
        sp = json.loads(p["arm_state"] or "{}").get("split") or {}
        if sp.get("st") != "wait":
            return
        pid, k = p["id"], self.cfg.copy
        if (not k.split_enabled or now > float(sp.get("until") or 0) or int(p["ladder_done"] or 0)
                or (p["realized_sol"] or 0) > 0 or (p["mirror_pending"] or 0) > 0 or p["exit_requested"]):
            self._split_state(pid, "expired")
            return
        if not price or price > float(sp["tr"]) * (1 - float(k.split_dip_pct or 2) / 100):
            return
        if pid in self.closing or pid in self._real_exits or pid in self._adds or self._has_pending_sell(pid):
            return
        if self.cfg.paused or self.db.get_meta(f"dd_lock_{self.mode_key}") or self.risk().block in (
                "daily_loss_limit", "weekly_loss_limit", "drawdown_pause"):
            self._split_state(pid, "blocked")
            return
        self._split_state(pid, "buying")
        task = self._spawn(self._split_add(pid, float(sp["sol"])), "ikinci yarı")
        self._adds[pid] = task
        task.add_done_callback(lambda _t, pid=pid: self._adds.pop(pid, None) if self._adds.get(pid) is _t else None)

    async def _split_add(self, pid: int, sol: float):
        p = self.db.position(pid)
        if not p["real"]:             # birebir SİM: ikinci yarı gerçek teklifle, zincir gecikmesi kadar sonra
            try:
                await asyncio.sleep(float(self.cfg.trade.extra_latency_sec))
                tok, _ = await self.jup.buy(p["mint"], sol, int(self.cfg.trade.slippage_bps_buy))
            except Exception as e:  # noqa: BLE001
                log.warning("SİM ikinci yarı alınamadı %s: %s", p["symbol"], e)
                self._split_state(pid, "failed")
                return
            p = self.db.position(pid)
            if not p or p["status"] != "open":
                return
            fee = self.fee()
            nt = float(p["tokens"]) + tok
            a = json.loads(p["arm_state"] or "{}")
            a.setdefault("split", {})["st"] = "done"
            self.db.update(pid, tokens=nt, cost_sol=float(p["cost_sol"]) + sol + fee,
                           fee_paid_sol=(p["fee_paid_sol"] or 0) + fee,
                           entry_price_sol=(float(p["entry_price_sol"]) * float(p["tokens"]) + sol) / nt,
                           last_mark_sol=(p["last_mark_sol"] or 0) + sol * 0.98, arm_state=json.dumps(a))
            log.info("SİM İKİNCİ YARI %s: %.4f SOL", p["symbol"], sol)
            return
        ctx = {"op": "add", "position_id": pid, "trader_id": p["trader_id"], "symbol": p["symbol"],
               "policy": p["policy"], "in_sol": sol}
        log.info("İKİNCİ YARI %s: fiyat trader fiyatının altına indi - %.4f SOL alınıyor", p["symbol"], sol)
        self.pending_live.add(p["mint"])
        try:
            r = await self.ex.buy(p["mint"], sol, ctx)
        except Exception as e:  # noqa: BLE001
            log.warning("ikinci yarı alınamadı %s: %s", p["symbol"], e)
            self._split_state(pid, "failed")
            return
        finally:
            self.pending_live.discard(p["mint"])
        if r["status"] == "confirmed":
            await self.apply_tx(r["tx_id"], r["result"])
        elif r["status"] == "unknown":
            log.info("ikinci yarı %s onay bekliyor; mutabakat işleyecek", p["symbol"])
        else:
            log.warning("ikinci yarı zincirde başarısız %s: %s", p["symbol"], r.get("error"))
            self._split_state(pid, "failed")

    async def _await_add(self, pid: int, timeout: float = 20.0):
        """Çıkış, süren ikinci alımı bekler (önce satıp sonra alım gelirse cüzdanda sahipsiz token kalırdı)."""
        t = self._adds.get(pid)
        if t and not t.done():
            try:
                await asyncio.wait_for(asyncio.shield(t), timeout)
            except Exception:  # noqa: BLE001  (zaman aşımı / hata: çıkış yine yapılır)
                pass

    async def _apply_add(self, tx, ctx: dict, result: dict) -> bool:
        pid = ctx.get("position_id")
        self.db.x("UPDATE txs SET position_id=? WHERE id=?", (pid, tx["id"]))
        p = self.db.position(pid) if pid else None
        if not p or p["status"] != "open":
            log.warning("ikinci yarı geldi ama pozisyon kapalı (%s): token satılıyor", ctx.get("symbol"))
            self._spawn(self.ex.sell(tx["mint"], None, {"orphan": True, "reason": "split_late"}), "geç ikinci yarı")
            return True
        spent, tok = float(result["sol_spent"]), float(result["tokens"])
        ins = float(ctx.get("in_sol") or spent)
        nt = float(p["tokens"]) + tok
        entry = (float(p["entry_price_sol"]) * float(p["tokens"]) + ins) / nt
        a = json.loads(p["arm_state"] or "{}")
        a.setdefault("split", {})["st"] = "done"
        self.db.update(pid, tokens=nt, cost_sol=float(p["cost_sol"]) + spent,
                       fee_paid_sol=(p["fee_paid_sol"] or 0) + float(result.get("fee") or 0), entry_price_sol=entry,
                       last_mark_sol=(p["last_mark_sol"] or 0) + spent * 0.98, arm_state=json.dumps(a))
        t = self.db.trader(p["trader_id"])
        self._event("add", "live", t["handle"] if t else "?", p["symbol"], usd=None)
        await self.notify(f"<b>İkinci yarı alındı</b> · {E(p['symbol'])} · {await self._usd(spent, False)}\n"
                          f"Fiyat trader fiyatının altına indi · toplam {await self._usd(float(p['cost_sol']) + spent, False)}")
        return True

    async def on_sell_pressure(self, mint: str, b5: int, s5: int):
        """fikir.FlowWatch (15 sn): 5 dk'da satış ≥ 10 ve ≥ 2 x alım -> bu token'daki gerçek kopya pozisyonlarından çık."""
        if not self.cfg.copy.sell_pressure:
            return
        for p in self.db.q("SELECT * FROM positions WHERE status='open' AND book='live' AND real=1 AND mint=? AND policy=?",
                           (mint, kopyamod.POLICY)):
            if p["id"] in self.closing or p["id"] in self._real_exits:
                continue
            log.info("SATIŞ BASKISI: %s 5 dk'da %d satış / %d alım - pozisyondan çıkılıyor", p["symbol"], s5, b5)
            self._real_exit(p["id"], self._close(p, "sell_pressure"), f"satış baskısı {p['symbol']}")

    async def apply_tx(self, tx_id: int, result: dict) -> bool:
        """Onaylanmış gerçek işlemin etkisini uygular. Tek seferlik talep: iki yol (anlık + mutabakat) yarışamaz."""
        cur = self.db.db.execute("UPDATE txs SET applied=1, updated_ts=? WHERE id=? AND applied=0", (time.time(), tx_id))
        self.db.db.commit()
        if cur.rowcount != 1:
            return False
        tx = self.db.one("SELECT * FROM txs WHERE id=?", (tx_id,))
        ctx = json.loads(tx["ctx"] or "{}")
        if ctx.get("test") or ctx.get("orphan"):
            return False
        try:  # bakiye hemen tazelensin (cüzdan döngüsü 60 sn'de bir okur)
            self.wallet_balance = await self.ex.balance_sol()
        except Exception:  # noqa: BLE001
            pass
        sol_usd = await self.jup.sol_usd()
        if tx["kind"] == "buy" and ctx.get("op") == "add":
            return await self._apply_add(tx, ctx, result)
        if tx["kind"] == "buy":
            cost = result["sol_spent"]
            # 14 Ekim: giriş fiyatı piyasa bazlı (takasa giren SOL / token; hesap kirası ve ücret hariç) - stop / kâr
            # kademesi laboratuvarla aynı tabandan ölçülür. Eski kayıtlarda in_sol yok -> eskisi gibi maliyet / token.
            entry = float(ctx.get("in_sol") or cost) / result["tokens"]
            ast = {}
            if ctx.get("split") and ctx.get("trader_price_usd") and ctx.get("sol_usd_open"):
                tr_sol = float(ctx["trader_price_usd"]) / float(ctx["sol_usd_open"])
                ast["split"] = {"sol": float(ctx["split"]["sol"]), "tr": tr_sol,
                                "until": time.time() + float(self.cfg.copy.split_sec or 600),
                                "st": "wait" if tr_sol < entry else "none"}   # lab: yalnız trader fiyatı girişimizin altındaysa
            pid = self.db.insert_position(
                book="live", real=1, mint=tx["mint"], entry_sig=tx["sig"], opened_ts=time.time(),
                latency=time.time() - (ctx.get("signal_ts") or time.time()), entry_price_sol=entry,
                tokens=result["tokens"], cost_sol=cost, fee_paid_sol=result.get("fee", 0), rent_sol=self.rent(),
                last_mark_sol=cost * (1 - (ctx.get("rt") or 2) / 100), peak_price_sol=entry,
                last_quote_ts=time.time(), arm_state=json.dumps(ast), **{k: ctx.get(k) for k in (
                    "trader_id", "symbol", "signal_ts", "chase_pct", "consensus", "trader_price_usd", "policy",
                    "order_usd", "trader_usd", "signal_id")},
                sol_usd_open=sol_usd)
            self.db.x("UPDATE txs SET position_id=? WHERE id=?", (pid, tx_id))
            t = self.db.trader(ctx["trader_id"])
            self._event("open", "live", t["handle"], ctx.get("symbol"), chase=ctx.get("chase_pct"), usd=ctx.get("trader_usd"))
            await self._notify_entry(t["handle"], ctx.get("symbol"), cost, sol_usd, ctx.get("chase_pct"), True,
                                     brainmod.arm_of(ctx.get("policy")) or ctx.get("policy"), ctx.get("brain"),
                                     ctx.get("order_usd"))
            return True
        p = self.db.position(tx["position_id"])
        if not p:
            log.warning("gerçek satış uygulanamadı: pozisyon %s yok", tx["position_id"])
            return False
        net = result["sol_received"]
        op = ctx.get("op", "close")
        if op == "close" or (p["status"] == "open" and result.get("remaining", 1) <= 0):
            if p["status"] == "closed":  # daha önce 'dışarıdan' diye kapatılmıştı: gerçek geliri yaz
                self.db.x("UPDATE positions SET proceeds_sol=?, pnl_sol=?, exit_reason=? WHERE id=?",
                          (net + (p["realized_sol"] or 0), net + (p["realized_sol"] or 0) - p["cost_sol"],
                           ctx.get("reason") or "trader_sold", p["id"]))
                return True
            if ctx.get("trader_px") and sol_usd and result.get("tokens"):
                self.db.update(p["id"], exit_vs_trader_pct=((net / result["tokens"]) * sol_usd / ctx["trader_px"] - 1) * 100)
            self.db.close_position(p["id"], net, ctx.get("reason") or "trader_sold", sol_usd, tx["sig"])
            await self._after_close(self.db.position(p["id"]), ctx.get("reason") or "trader_sold")
            self._spawn(self._close_ata(p), "token hesabı kapatma")
            return True
        self._apply_partial(p, result["tokens"], net, op, ctx.get("frac") or 0, ctx.get("step"))
        await self._notify_partial(self.db.position(p["id"]), net, op, ctx.get("frac") or 0, ctx.get("mult"))
        return True

    async def _close_ata(self, p):
        try:
            got = 0.0
            for attempt in range(3):  # satış yeni onaylandı: RPC bakiyeyi birkaç sn sonra sıfır görebilir
                await asyncio.sleep(3 if attempt == 0 else 8)
                got = await self.ex.close_empty(p["mint"])
                if got:
                    break
            if got:
                self.db.x("UPDATE positions SET proceeds_sol=proceeds_sol+?, pnl_sol=pnl_sol+? WHERE id=?",
                          (got, got, p["id"]))
        except Exception as e:  # noqa: BLE001
            log.info("token hesabı kapatılamadı (%s): %s", p["symbol"], e)

    async def _tokens_gone(self, p) -> bool:
        """17 Ekim: 'cüzdanda token yok' kararı TEK okumayla verilmez. JIMOTHY (16.10 08:29): Solana bağlantısı kopukken
        bakiye sorgusu boş döndü (Helius 2 kez cevapsız -> son deneme genel RPC'ye düşüyor), pozisyon 'dışarıdan kapandı'
        sayıldı; token'lar cüzdanda kaldı, kasa ~$5 düşük göründü. Şimdi: (1) mint'e özel sorgu ana sağlayıcıda,
        (2) ATA ikinci sağlayıcıda - ikisinden biri token görürse ya da cevap belirsizse YOK DEĞİL; (3) ikisi de sıfırsa
        ilk sıfır görüşü kaydedilir, en az ZERO_CONFIRM_SEC sonra ikinci kez sıfır görülürse kapatılır."""
        if not hasattr(self, "_zero_seen"):
            self._zero_seen = {}
        try:
            accs = await self.ex.token_accounts(p["mint"])
            if sum(a[2] for a in accs) > 0:
                self._zero_seen.pop(p["id"], None)
                return False
        except Exception:  # noqa: BLE001
            return False
        bal = await ata_balances(getattr(self, "rpc_bg", None), self.ex.wallet.pubkey, [p["mint"]])
        if bal is None or bal.get(p["mint"], 0) > 0:
            if bal is not None:
                self._zero_seen.pop(p["id"], None)
            return False
        now = time.time()
        first = self._zero_seen.get(p["id"])
        if first is None or now - first > 1800:
            self._zero_seen[p["id"]] = now
            log.warning("bakiye: %s iki sağlayıcıda sıfır görüldü - %d sn sonra yeniden doğrulanacak", p["symbol"], ZERO_CONFIRM_SEC)
            return False
        if now - first < ZERO_CONFIRM_SEC:
            return False
        self._zero_seen.pop(p["id"], None)
        return True

    async def _external_close(self, p, why: str):
        est = p["last_mark_sol"] or 0
        self.db.close_position(p["id"], est, "external", await self.jup.sol_usd())
        await self.notify(f"<b>Pozisyon cüzdanda yok</b> · {E(p['symbol'])}\n{E(why)}. Son değerinden "
                          f"(~{await self._usd(est, False)}) kapatıldı; elle işlem yaptıysanız bu normaldir.")

    async def reconcile_once(self):
        """Bekleyen gerçek işlemleri zincirden sonuçlandır (açılışta ve periyodik)."""
        live = getattr(self.ex, "live_ids", ())
        for tx in self.db.q("SELECT * FROM txs WHERE status IN ('sending','unknown') OR (status='confirmed' AND applied=0)"):
            if tx["id"] in live:
                continue
            try:
                status, result, err = await self.ex.resolve(tx)
            except Exception as e:  # noqa: BLE001
                log.info("mutabakat: %s okunamadı (%s)", short(tx["sig"]), e)
                continue
            if status == "confirmed" and result:
                if tx["kind"] in ("buy", "sell") and await self.apply_tx(tx["id"], result):
                    log.warning("MUTABAKAT: %s işlemi sonradan onaylandı ve uygulandı (%s)", tx["kind"], short(tx["sig"]))
                    await self.notify(f"<b>Mutabakat</b>\nOnay bekleyen {'alım' if tx['kind'] == 'buy' else 'satış'} "
                                      f"zincirde gerçekleşmiş, kayda işlendi.")
            elif status in ("failed", "expired"):
                log.info("mutabakat: %s işlemi %s", short(tx["sig"]), status)

    async def sweep_loop(self):
        """14 Ekim gece: 6 saatte bir (ilki açılıştan 2 dk sonra) boş token hesaplarını kapat, kirayı geri al."""
        await asyncio.sleep(120)
        while True:
            try:
                if self.ex.wallet.exists() and self.real_mode and not self.ex.inflight:
                    now = time.time()
                    skip = ({p["mint"] for p in self.db.open_positions("live") if p["real"]} | set(self.pending_live)
                            | self.pending_tx_mints() | {r["mint"] for r in self.db.q(
                                "SELECT mint FROM positions WHERE book='live' AND real=1 AND closed_ts>=?", (now - 900,))})
                    got = await self.ex.sweep_empty(skip)
                    if got > 0:
                        log.info("boş token hesapları kapatıldı: %.5f SOL kira geri alındı", got)
                        self.wallet_balance = await self.ex.balance_sol()
            except Exception:  # noqa: BLE001
                log.exception("boş hesap temizliği hatası")
            await asyncio.sleep(6 * 3600)

    async def reconcile_loop(self):
        while True:
            await asyncio.sleep(max(10.0, float(self.cfg.monitor.reconcile_sec)))
            if not self.ex.wallet.exists():
                continue
            try:
                await self.reconcile_once()
                now = time.time()
                if self.real_mode or any(p["real"] for p in self.db.open_positions("live")) or (
                        (self.wallet_balance or 0) > 0 and now - self._wcheck_ts > 300):
                    # işlem hareketi (gönderim / onay bekleyen / az önce kapanan) varsa her tur, yoksa wallet_check_sec
                    busy = bool(self.ex.inflight) or bool(self.pending_tx_mints()) or bool(self.db.one(
                        "SELECT 1 FROM positions WHERE real=1 AND status='closed' AND closed_ts>=? LIMIT 1", (now - 180,)))
                    if (busy and now - self._wcheck_ts >= 60) or now - self._wcheck_ts >= float(
                            self.cfg.monitor.wallet_check_sec or 180):   # 15 Ekim: hareketliyken en çok dakikada bir
                        self._wcheck_ts = now
                        await self.wallet_check()
            except RpcError as e:              # ağ / sağlayıcı kesintisi: bir sonraki turda tekrar (hata değil)
                log.warning("mutabakat: RPC cevap vermedi (%s), sonraki turda tekrar", str(e)[:80])
            except Exception:  # noqa: BLE001
                log.exception("mutabakat hatası")

    async def wallet_check(self, full: bool | None = None):
        """Cüzdandaki gerçek bakiyeler ile kayıtları karşılaştır; sahipsiz token'ları bul.
        15 Ekim: tam tarama (Helius getTokenAccountsByOwner x2) 10 dk'da bir; arada açık pozisyonların ATA'ları
        ikinci sağlayıcıdan. ATA'da sıfır / eksik görünen bir şey olursa hemen tam taramaya geçilir."""
        pending = self.pending_tx_mints()
        real_open = [p for p in self.db.open_positions("live") if p["real"]]
        now = time.time()
        if full is None:
            full = now - getattr(self, "_wfull_ts", 0.0) >= 600
        holdings = None
        if not full:
            if not real_open:
                return
            pre = await ata_balances(getattr(self, "rpc_bg", None), self.ex.wallet.pubkey,
                                     [p["mint"] for p in real_open])
            if pre is not None and all(pre.get(p["mint"], 0) > p["tokens"] * 0.001 and
                                       abs(pre[p["mint"]] - p["tokens"]) <= p["tokens"] * 0.02 for p in real_open):
                return                      # her şey kayıtla uyumlu
        holdings = await self.ex.holdings()
        self._wfull_ts = now
        mine = {p["mint"] for p in real_open} | {r["mint"] for r in self.db.q(
            "SELECT mint FROM positions WHERE book='live' AND real=1 AND status='closed' AND closed_ts>=?", (now - 120,))}
        for p in real_open:
            if p["mint"] in pending or p["id"] in self.closing or now - (p["opened_ts"] or 0) < 90:
                continue
            bal = (holdings.get(p["mint"]) or {}).get("ui", 0.0)
            if bal <= p["tokens"] * 0.001:
                if await self._tokens_gone(p):
                    await self._external_close(p, "bakiye sıfır (iki kez, iki sağlayıcıda doğrulandı)")
            elif abs(bal - p["tokens"]) > p["tokens"] * 0.02:
                self.db.update(p["id"], tokens=bal)
                log.warning("bakiye düzeltildi %s: %.6g -> %.6g", p["symbol"], p["tokens"], bal)
        orphans = {m: h for m, h in holdings.items() if h["ui"] > 0 and m not in mine and m not in pending}
        prices = await self.jup.prices_usd(list(orphans)) if orphans else {}
        sol_usd = await self.jup.sol_usd() or 0
        new = {}
        for m, h in orphans.items():
            usd = h["ui"] * prices.get(m, 0)
            if usd < 0.5:
                continue
            new[m] = {"mint": m, "ui": h["ui"], "usd": usd, "sol": usd / sol_usd if sol_usd else None,
                      "symbol": self.symbols.get(m) or short(m)}
            if m not in self.orphans:
                await self.notify(f"<b>Sahipsiz token</b> · {E(new[m]['symbol'])} · ~{fmt_money(usd, '$', False)}\n"
                                  f"Panel > Ayarlar > Cüzdan bölümünden satılabilir.")
        self.orphans = new

    # ------------------------------------------------------------------ izleme
    async def lab_loop(self):
        """Laboratuvar kendi döngüsünde (5 sn): yavaş fiyat/teklif istekleri canlı defterin kontrolünü geciktirmesin."""
        while True:
            await asyncio.sleep(5)
            if not self.cfg.brain.enabled:
                continue
            try:
                lab = self.db.q("SELECT * FROM positions WHERE status='open' AND book='lab'")
                if lab:
                    await self.lab.mark_pass(lab, self.jup.sol_usd)
            except Exception:  # noqa: BLE001
                log.exception("laboratuvar izleme hatası")

    def poke(self, mint: str, move: float):
        """Havuz fiyatı oynadı (poolwatch): o token'daki açık gerçek pozisyonlar bir sonraki (hemen) turda gerçek teklifle
        değerlendirilir; kurallar (stop / merdiven) aynı."""
        ids = [p["id"] for p in self.db.open_positions("live") if p["real"] and p["mint"] == mint]
        if ids:
            self._poked.update(ids)
            log.info("anlık fiyat: %s havuzda %+.0f%% hareket - gerçek teklif alınıyor", ids, move * 100)
            self._wake.set()

    async def monitor_loop(self):
        while True:
            mc = self.cfg.monitor
            fast = float(mc.fast_sec or 0) if self._fast else 0.0
            wait = max(1.0, fast) if fast > 0 else max(3.0, float(mc.interval_sec))
            try:   # havuz hareketi (poke) beklemeyi keser; iki tur arası en az 1 sn
                await asyncio.wait_for(self._wake.wait(), timeout=wait)
                await asyncio.sleep(1.0)
            except asyncio.TimeoutError:
                pass
            self._wake.clear()
            try:
                await self.check()
            except Exception:  # noqa: BLE001
                log.exception("izleme hatası")

    async def check(self):
        """Canlı defterdeki açık pozisyonlar: değer, yöntem tetikleri, çıkışlar."""
        poss = self.db.open_positions("live")
        self._fast = False
        if self.poolwatch is not None:
            try:
                await self.poolwatch.set_mints({p["mint"] for p in poss if p["real"]})
            except Exception:  # noqa: BLE001
                log.debug("havuz izleme listesi güncellenemedi", exc_info=True)
        if not poss:
            self._poked.clear()
            return
        mc = self.cfg.monitor
        open_ids = {p["id"] for p in poss}
        poked, self._poked = {i for i in self._poked if i in open_ids}, set()
        danger = self._danger(poss) | set(sorted(poked)[:3])
        self._fast = bool(danger)
        if self._fast and time.time() - self._last_full < max(3.0, float(mc.interval_sec)):
            # ara tur: yalnız stop yakınındakiler, yalnız gerçek teklifle (Jupiter hakkı: 10 istek / 10 sn)
            poss = [p for p in poss if p["id"] in danger]
            prices = {}
        else:
            self._last_full = time.time()
            prices = await self.jup.prices_usd(list({p["mint"] for p in poss}) + [WSOL])
        sol_usd = await self.jup.sol_usd()
        now = time.time()
        for p in poss:
            pid = p["id"]
            if pid in self.closing or pid in self._real_exits:
                continue
            if p["exit_requested"]:
                if p["real"]:
                    self._real_exit(pid, self._close(p, p["exit_requested"]), f"gerçek çıkış {p['symbol']}")
                else:
                    await self._close(p, p["exit_requested"])
                continue
            if p["real"] and self._has_pending_sell(pid):
                continue
            usd = prices.get(p["mint"])
            est = usd / sol_usd if (usd and sol_usd) else None
            age = now - (p["last_quote_ts"] or 0)
            due = age > float(mc.quote_live_sec) if est else age > float(mc.noprice_live_sec)
            if due or pid in danger:   # stop yakını: orta fiyat gecikebilir, her turda gerçek satış teklifi
                gross = await self._quote_value(p)
                if gross is None:
                    continue
                fresh = True
            elif est:
                gross, fresh = p["tokens"] * est * 0.99, False
            else:
                continue
            extra = 0.0 if p["real"] else self.rent_back()
            net = gross - self.fee() + extra
            price = gross / p["tokens"] if p["tokens"] else 0
            ratio = (net + (p["realized_sol"] or 0)) / p["cost_sol"] if p["cost_sol"] else 1.0
            trig = self._trigger(p, ratio, price, now)
            if trig and not fresh:  # tahmini fiyatla tetiklendi: gerçek teklifle doğrula
                gross = await self._quote_value(p)
                if gross is None:
                    continue
                net = gross - self.fee() + extra
                price = gross / p["tokens"]
                ratio = (net + (p["realized_sol"] or 0)) / p["cost_sol"]
                trig = self._trigger(p, ratio, price, now)
            peak = max(p["peak_price_sol"] or 0, price)
            self.db.db.execute("INSERT INTO pos_marks(pid, ts, ratio, q) VALUES (?,?,?,?)", (pid, now, ratio, 1 if fresh else 0))
            self.db.update(pid, last_mark_sol=net, peak_price_sol=peak, fail_count=0,
                           max_ratio=max(p["max_ratio"] or ratio, ratio), min_ratio=min(p["min_ratio"] or ratio, ratio))
            if not trig:
                if (p["real"] or self.exact) and '"split"' in str(p["arm_state"] or ""):
                    self._maybe_split(self.db.position(pid), price / 0.99, now)   # ~orta fiyat (lab ile aynı)
                continue
            kind, arg = trig
            if kind == "initial":
                target = p["cost_sol"] + self.fee() - (p["realized_sol"] or 0)
                if target <= 0:
                    self.db.update(pid, initial_taken=1)
                    continue
                job = self._partial(self.db.position(pid), min(0.95, target / gross), "initial")
            elif kind == "ladder":
                mult, frac, step = arg
                job = self._partial(self.db.position(pid), frac, "ladder", step=step, mult=mult)
            elif kind == "copy_tp":
                frac, step, mult = arg
                job = self._partial(self.db.position(pid), frac, "copy_tp", step=step, mult=mult)
            else:
                job = self._close(self.db.position(pid), kind, None if p["real"] else gross)
            if p["real"]:
                self._real_exit(pid, job, f"gerçek {kind} {p['symbol']}")
            else:
                await job

    def _danger(self, poss) -> set[int]:
        """Stop'a yakın gerçek pozisyonlar, en kötü fast_max tanesi. Ölçü stop'un baktığı FİYAT KATI (son satış teklifi /
        giriş fiyatı; değer/maliyet değil: 2x'te yarısı satıldıktan sonra kalan çökse de toplam oran 1'in üstünde kalır)."""
        mc = self.cfg.monitor
        fb, mx = float(mc.fast_below or 0), int(mc.fast_max or 0)
        if fb <= 0 or mx <= 0:
            return set()
        c = []
        for p in poss:
            if not p["real"] or p["last_mark_sol"] is None or p["exit_requested"]                     or (p["fail_count"] or 0) >= 3:   # teklif alınamayan token'a her turda istek harcanmaz
                continue
            base = float(p["tokens"] or 0) * float(p["entry_price_sol"] or 0)
            if base <= 0:
                continue
            r = (float(p["last_mark_sol"]) + self.fee()) / base   # last_mark = teklif - ücret (gerçekte kira yok)
            if r <= fb:
                c.append((r, p["id"]))
        return {pid for _, pid in sorted(c)[:mx]}

    async def _quote_value(self, p) -> float | None:
        try:
            gross, _ = await self.jup.sell(p["mint"], p["tokens"])
            self.db.update(p["id"], last_quote_ts=time.time())
            return gross
        except QuoteError as e:
            if "rota yok" in str(e) or "çıktı sıfır" in str(e) or "HTTP 4" in str(e):
                self.db.update(p["id"], fail_count=(p["fail_count"] or 0) + 1, last_quote_ts=time.time())
                await self._maybe_writeoff(p["id"])
            return None
        except Exception as e:  # noqa: BLE001
            log.debug("teklif alınamadı %s: %s", p["symbol"], e)
            return None

    def _trigger(self, p, ratio: float, price: float, now: float):
        """Pozisyonun yöntemini ilerlet (laboratuvarla AYNI brain.arm_step) + canlı defter koruması."""
        if strategy.policy_of(p) == kopyamod.POLICY:   # süre sınırı yok: 2x yarısı, kademeler, stop
            pm = price / p["entry_price_sol"] if p["entry_price_sol"] else 1.0
            a = kopyamod.copy_step(pm, int(p["ladder_done"] or 0), self.cfg.copy)
            if not a:
                age_h = (now - (p["opened_ts"] or now)) / 3600
                tgt = kopyamod.age_target(age_h, self.cfg.copy)
                if tgt is not None and ratio >= tgt:
                    return "age_tp", None
                fl = kopyamod.age_target(age_h, self.cfg.copy, "age_sl")
                if fl is not None and ratio <= fl:
                    return "age_sl", None
                return None
            if a[0] == "all":
                return a[1], None
            return "copy_tp", (a[1], a[2], a[3])
        arm = brainmod.arm_of(strategy.policy_of(p))
        age = now - (p["opened_ts"] or now)
        if not arm:
            return ("max_hold_time", None) if age >= brainmod.MAX_H * 3600 else None
        st = json.loads(p["arm_state"] or "{}")
        st["principal"] = int(bool(p["initial_taken"]))
        st["ladder"] = int(p["ladder_done"] or 0)
        pm = price / p["entry_price_sol"] if p["entry_price_sol"] else 1.0
        a = brainmod.arm_step(arm, st, pm, age)
        if not a and (arm in brainmod.FIXED_EXIT_SEC or arm == "follow") and p["book"] == "live":
            ls = float(self.cfg.brain.live_stop or 0)   # felaket koruması: laboratuvar ölçümü değişmez (follow'un
            # kendi stop'u yok: trader satmadan -%90 görebilir; gerçek parada bu kabul edilmez)
            if 0 < ls < 1 and pm <= 1 - ls:
                a = ("all", "stop_loss")
        self.db.update(p["id"], arm_state=json.dumps(st))
        if not a:
            return None
        if a[0] == "all":
            return a[1], None
        if a[2] == "initial":
            return "initial", None
        if a[2] == "ladder":
            i = int(st["ladder"]) - 1
            return "ladder", (brainmod.LADDER[i][0], a[1], i + 1)
        return None

    # ------------------------------------------------------------------ kaçan satış kontrolü
    async def missed_sell_loop(self):
        """Trader satışını izleyen yöntemlerde (follow/runner) token trader'ın cüzdanında kalmadıysa çık."""
        while True:
            await asyncio.sleep(max(20.0, float(self.cfg.monitor.missed_sell_check_sec)))
            try:
                pairs = {}
                for p in self.db.open_positions():
                    if time.time() - (p["opened_ts"] or 0) < 90:
                        continue
                    arm = brainmod.arm_of(strategy.policy_of(p))
                    if p["book"] == "live" and arm not in brainmod.TRADER_ARMS and \
                            strategy.policy_of(p) != kopyamod.POLICY:
                        continue
                    if p["book"] == "lab" and not self.db.one(
                            "SELECT 1 FROM lab_arms WHERE pid=? AND done=0 AND arm IN (%s)"
                            % ",".join("?" * len(brainmod.TRADER_ARMS)), (p["id"], *brainmod.TRADER_ARMS)):
                        continue
                    if p["book"] not in ("live", "lab"):
                        continue
                    k = (p["trader_id"], p["mint"])
                    if k not in pairs or p["book"] == "live":
                        pairs[k] = p
                now = time.time()
                for (tid, mint), p in pairs.items():
                    gap = 0 if p["book"] == "live" else 21600   # 15 Ekim: lab 6 sa'te bir (Helius kredisi)
                    if gap and now - self._sell_checked.get((tid, mint), 0) < gap:
                        continue
                    self._sell_checked[(tid, mint)] = now
                    t = self.db.trader(tid)
                    # 15 Ekim: önce trader'ın ATA'sı (ikinci sağlayıcı, Helius kredisi yemez); token duruyorsa tamam,
                    # yoksa / okunamadıysa kesin kontrol (tüm hesaplar) Helius'ta
                    pre = await ata_balances(getattr(self, "rpc_bg", None), t["wallet"], [mint])
                    if pre is not None and pre.get(mint, 0) > 0:
                        continue
                    try:
                        res = await self.rpc.call("getTokenAccountsByOwner", [t["wallet"], {"mint": mint},
                                                                              {"encoding": "jsonParsed",
                                                                               "commitment": "confirmed"}],
                                                  bg=p["book"] != "live")
                    except Exception as e:  # noqa: BLE001
                        log.debug("kaçan satış kontrolü (%s): %s", t["handle"], e)
                        continue
                    accs = (res or {}).get("value")
                    if accs is None:
                        continue
                    if not self.db.one("SELECT 1 FROM positions WHERE status='open' AND trader_id=? AND mint=?", (tid, mint)):
                        continue
                    bal = sum(float(((((a.get("account") or {}).get("data") or {}).get("parsed") or {})
                                     .get("info") or {}).get("tokenAmount", {}).get("uiAmountString") or 0)
                              for a in accs)
                    if bal <= 0:
                        log.warning("KAÇAN SATIŞ: %s artık %s tutmuyor -> pozisyonlar kapatılıyor", t["handle"], p["symbol"])
                        s = {"uid": f"missed:{tid}:{mint}:{int(time.time())}", "wallet": t["wallet"],
                             "side": "sell", "mint": mint, "ts": time.time(), "source": "balance-check",
                             "symbol": p["symbol"]}
                        sid = self.db.claim_signal(s, tid)
                        if p["real"]:
                            self._spawn(self._sell(t, s, sid), f"kaçan satış {p['symbol']}")
                        else:
                            await self._sell(t, s, sid)
                    await asyncio.sleep(0.2)
            except Exception:  # noqa: BLE001
                log.exception("kaçan satış kontrolü hatası")

    # ------------------------------------------------------------------ FOMO akışı (yedek)
    async def on_feed_alert(self, a: dict):
        """Takip edilen trader'ın Solana alarmı: zincir yakaladı mı ölç; satışı kaçırdıysa yedek olarak uygula."""
        if str(a.get("chain")).lower() != "solana" or not a.get("tokenAddress"):
            return
        t = self.db.trader_by_handle(a.get("trader") or "")
        if not t:
            return
        mint, side = a["tokenAddress"], a["alertType"]
        ts = (a.get("ts") or 0) / 1000
        if time.time() - ts > 90 or ts < self.started + 30:
            return
        await asyncio.sleep(20)
        hit = self.db.one("SELECT 1 FROM signals WHERE trader_id=? AND mint=? AND side=? AND received_ts>=?"
                          " AND source LIKE 'chain%'", (t["id"], mint, side, time.time() - 300))
        self.feed_cov["hit" if hit else "miss"] += 1
        if hit:
            return
        log.warning("Zincir, %s'in %s işlemini kaçırdı (%s) - FOMO akışından yakalandı", t["handle"], side, a.get("token"))
        if side == "sell":
            s = {"uid": f"feed:{a.get('eventId')}", "wallet": t["wallet"], "side": "sell", "mint": mint,
                 "ts": ts, "source": "feed", "symbol": a.get("token")}
            sid = self.db.claim_signal(s, t["id"])
            if sid:
                await self._sell(t, s, sid)
