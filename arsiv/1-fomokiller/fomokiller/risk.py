"""Risk yöneticisi: işlem tutarını ve "girilir mi" kararını TEK yerde verir (SİM ve CANLI aynı kurallarla).

Tüm oranlar kasa değerine (NAV) göredir; kasa küçülünce tutar ve limitler küçülür, büyüyünce büyür.
Düşüş (drawdown) "birim değeri" (NAV / pay) üzerinden ölçülür: para yatırmak/çekmek düşüş ya da kâr sayılmaz.

Kurallar (varsayılanlar config.risk):
  - İşlem tutarı = NAV x size_pct (güvenlik tavanı max_size_sol; likidite tavanı motorda fiyat etkisiyle uygulanır)
  - Zirveden düşüş >= dd_half_pct  -> tutar yarıya iner
  - Zirveden düşüş >= dd_pause_pct -> yeni giriş DURUR, elle "devam" gerekir
  - Bugünkü kayıp >= daily_loss_pct / bu haftaki >= weekly_loss_pct -> o gün / hafta yeni giriş yok
  - Açık pozisyonların toplam maliyeti + yeni işlem <= NAV x max_exposure_pct
  - Bir trader'dan aynı anda en fazla per_trader_max açık pozisyon
  - Saatte en fazla max_entries_hour, günde max_entries_day yeni giriş
  - Tutar min_size_sol'un altına düşerse (kasa çok küçüldü) giriş yok: ücretler kârı yer -> kullanıcı uyarılır
Bir trade'in en kötü kaybı TÜM tutarıdır (rug'da stop-loss çalışmaz); gerçek koruma tutar ve toplam risk tavanıdır.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RiskInputs:
    nav: float                   # kasa değeri (SOL): serbest SOL + açık pozisyonların değeri
    npu: float                   # birim değeri (NAV / pay)
    hwm: float                   # birim değerinin gördüğü en yüksek seviye
    day_start_npu: float         # bugün başındaki birim değeri
    week_start_npu: float        # bu hafta başındaki birim değeri
    open_cost: float             # açık canlı pozisyonların maliyeti (SOL)
    open_count: int
    trader_open: int = 0         # bu trader'ın açık canlı pozisyon sayısı
    entries_hour: int = 0
    entries_day: int = 0
    manual_pause: bool = False   # kullanıcı durdurdu (/dur)
    dd_lock: bool = False        # düşüş kilidi (elle açılana kadar)


@dataclass
class RiskDecision:
    size: float                  # 0 = girme
    raw: float = 0.0             # engeller uygulanmadan önceki tutar (gözlem defteri ölçüm için kullanır)
    block: str | None = None     # engel nedeni (kod)
    multiplier: float = 1.0
    drawdown_pct: float = 0.0
    day_pct: float = 0.0
    week_pct: float = 0.0
    state: str = "normal"        # normal | reduced | paused | locked | small
    notes: list = field(default_factory=list)


def evaluate(x: RiskInputs, r, max_open: int) -> RiskDecision:
    """r: config.risk bölümü (Section) ya da aynı alanlara sahip nesne."""
    dd = max(0.0, (1 - x.npu / x.hwm) * 100) if x.hwm > 0 else 0.0
    day = (x.npu / x.day_start_npu - 1) * 100 if x.day_start_npu > 0 else 0.0
    week = (x.npu / x.week_start_npu - 1) * 100 if x.week_start_npu > 0 else 0.0
    mult, state, notes = 1.0, "normal", []
    if dd >= float(r.dd_half_pct):
        mult, state = 0.5, "reduced"
        notes.append(f"zirveden %{dd:.0f} düşüş: tutar yarıya indi")
    full = x.nav * float(r.size_pct) / 100
    size = full * mult
    if mult < 1 and size < float(r.min_size_sol) <= full:
        size = float(r.min_size_sol)  # küçük kasada yarıya indirme asgari tutarda kalır (tamamen durdurmaz)
    size = min(size, float(r.max_size_sol))
    d = RiskDecision(size=round(size, 4), raw=round(size, 4), multiplier=mult, drawdown_pct=dd, day_pct=day, week_pct=week,
                     state=state, notes=notes)

    def block(code: str, st: str | None = None) -> RiskDecision:
        d.size, d.block = 0.0, code
        if st:
            d.state = st
        return d

    if x.manual_pause:
        return block("paused", "paused")
    if x.dd_lock or dd >= float(r.dd_pause_pct):
        return block("drawdown_pause", "locked")
    if day <= -float(r.daily_loss_pct):
        return block("daily_loss_limit", "paused")
    if week <= -float(r.weekly_loss_pct):
        return block("weekly_loss_limit", "paused")
    if size < float(r.min_size_sol):
        return block("below_min_size", "small")
    if x.open_count >= max_open:
        return block("max_positions")
    if x.open_cost + size > x.nav * float(r.max_exposure_pct) / 100:
        return block("max_exposure")
    if x.trader_open >= int(r.per_trader_max):
        return block("trader_limit")
    if x.entries_hour >= int(r.max_entries_hour):
        return block("entries_hour")
    if x.entries_day >= int(r.max_entries_day):
        return block("entries_day")
    return d


def working_capital(r) -> float:
    """Büyümenin işe yaradığı kasa büyüklüğü: işlem tutarı tavanına (max_size_sol) ulaşılan kasa.
    Bunun üstündeki para işlem tutarını büyütmez; botta sadece risk taşır."""
    return float(r.max_size_sol) / (float(r.size_pct) / 100)


def sweep_decision(nav: float, deposits: float, done: list, free_sol: float, reserve: float, s, r) -> tuple[float, str] | None:
    """Kumbara: kârın bir kısmını kendi ana cüzdanına aktarma kararı. Dönüş (SOL, neden) ya da None.
    s: config.vault, r: config.risk.
      1) Kilometre taşları: kasa toplam yatırılanın k katına ulaşınca kasanın pct%'si (her taş bir kez)
      2) Fazla sermaye: kasa çalışma sermayesinin (excess_cap_mult) katını aşarsa aşan kısım
    Sadece serbest SOL'dan (açık pozisyonlar bozulmaz) ve rezerv bırakılarak."""
    avail = max(0.0, free_sol - reserve - 0.002)
    if avail < float(s.min_transfer_sol) or deposits <= 0:
        return None
    for i, (k, pct) in enumerate(s.milestones or []):
        if f"m{i}" in done:
            continue
        if nav >= deposits * float(k):
            amt = min(nav * float(pct) / 100, avail)
            return (round(amt, 6), f"m{i}") if amt >= float(s.min_transfer_sol) else None
        break  # taşlar sırayla
    mult = float(s.excess_cap_mult or 0)
    if mult > 0:
        cap = working_capital(r) * mult
        if nav > cap:
            amt = min(nav - working_capital(r), avail)
            return (round(amt, 6), "excess") if amt >= float(s.min_transfer_sol) else None
    return None
