"""Yapılandırma: config.yaml + .env okur, varsayılanlarla birleştirir."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml


@dataclass
class FomoCfg:
    ws_url: str = "wss://api.fomoapi.io/ws/alerts"
    api_key_env: str = "FOMO_API_KEY"
    traders: list[str] = field(default_factory=list)
    chains: list[str] = field(default_factory=lambda: ["solana"])  # solana, bsc, base, eth, robinhood, monad
    api_key: str = ""  # GUI doğrudan buraya yazar; boşsa ortam değişkeni/.env kullanılır


@dataclass
class SimCfg:
    db_path: str = "data/sim.db"
    start_balance_usd: float = 1000.0
    position_size_usd: float = 25.0  # size_mode="fixed" iken her işlemde bu tutar
    size_mode: str = "fixed"  # "fixed" = sabit tutar | "ratio" = trader'ın işleminin oranı
    size_ratio: float = 0.01  # ratio modunda: 0.01 = trader'ın işleminin 1/100'ü
    min_position_usd: float = 5.0  # hesaplanan tutar bundan küçükse işleme girme (ücret yer)
    max_position_usd: float = 100.0  # ratio modunda üst sınır
    # Trader'ın işleminden sonra bizim işlemimizin zincire girmesi için geçen
    # SİMÜLE gecikme (saniye). Gerçek tespit gecikmesine EK olarak beklenir.
    extra_latency_sec: float = 3.0
    network_fee_usd: float = 0.05  # her alım/satımda öncelik ücreti tahmini
    fee_by_chain: dict = field(default_factory=lambda: {"eth": 2.0, "bsc": 0.1})  # zincire göre ücret (yoksa yukarıdaki)
    slippage_bps: int = 300  # Jupiter quote isteğine verilen slippage
    max_alert_age_sec: float = 120.0  # bundan eski alarmlar (bağlanınca gelen tekrar/replay) işlenmez


@dataclass
class RiskCfg:
    min_trader_usd: float = 20.0  # bundan küçük trader işlemlerini yok say
    max_open_positions: int = 5
    max_entry_slippage_pct: float = 8.0  # referans fiyata göre fill bu kadar kötüyse alma
    max_round_trip_loss_pct: float = 20.0  # al-sat maliyeti bunu aşarsa (honeypot/likidite) alma
    daily_loss_limit_usd: float = 50.0
    stop_loss_pct: float = 30.0
    take_profit_pct: float = 100.0  # take_initial_multiple kapalıyken (0) geçerli
    # Pozisyon değeri maliyetin bu katına çıkınca ANA PARA kadarı satılır, kalan ("bedava") kısım tutulur.
    # 0 = kapalı. Açıkken take-profit ve zarar kesme kalan kısma uygulanmaz.
    take_initial_multiple: float = 2.0
    moonbag_follow_trader_sell: bool = True  # kalan kısım, trader satınca da kapansın
    # Kademeli kâr alma (ana para çıkarıldıktan sonra kalan kısma): fiyat girişin X katına ulaşınca kalanın %Y'si satılır
    tp_ladder: list = field(default_factory=lambda: [[5.0, 25.0], [10.0, 25.0], [20.0, 25.0]])
    # Zirveden düşüş koruması: ana para çıkarıldıktan sonra fiyat görülen zirveden bu kadar % düşerse kalan satılır (0 = kapalı)
    trail_drop_pct: float = 50.0
    # Trader pozisyonunun bir kısmını satarsa (oran zincirden okunur) biz de aynı oranda satarız.
    # Oran bilinmiyorsa (ör. FOMO akışından gelen satış) eskisi gibi tamamı satılır.
    follow_partial_sells: bool = True
    partial_full_exit_pct: float = 90.0  # trader en az bu kadarını sattıysa tam çıkış say
    max_hold_hours: float = 24.0
    reentry_cooldown_min: float = 30.0
    # Bir tokende aynı anda tek pozisyon: o tokende açık pozisyon varken başka bir trader (ya da aynı trader
    # ekleme alımıyla) alsa bile yeni pozisyon açılmaz. Pozisyon kapanınca (bekleme süresinden sonra) yeniden girilebilir.
    one_position_per_token: bool = True
    # Alım bize bundan geç ulaştıysa (trader'ın işleminden bu kadar saniye sonra) girme. Zincirden yakalananlar
    # 2-3 sn'de gelir; sadece FOMO akışından gelen (~20-30 sn gecikmeli) alımlar elenir. 0 = kapalı.
    max_entry_delay_sec: float = 15.0
    # Stop-loss'a takılan tokene bu kadar saat yeniden girme (trader tekrar alsa bile). 0 = kapalı.
    stop_blacklist_hours: float = 24.0


@dataclass
class PricingCfg:
    quote_url: str = "https://lite-api.jup.ag/swap/v1/quote"
    rpc_url: str = "https://api.mainnet-beta.solana.com"
    min_request_interval_sec: float = 0.3  # Jupiter rate limit'ine saygı
    # Solana dışı zincirler: DexScreener havuz verisinden TAHMİNİ fiyat/kayma
    dexscreener_url: str = "https://api.dexscreener.com"
    min_liquidity_usd: float = 15000.0  # havuz likiditesi bundan azsa işleme girme
    dex_fee_pct: float = 0.3  # havuz işlem ücreti (her yön)
    chain_slugs: dict = field(default_factory=lambda: {
        "eth": "ethereum", "bsc": "bsc", "base": "base", "robinhood": "robinhood", "monad": "monad"})


@dataclass
class MonitorCfg:
    check_interval_sec: float = 20.0
    unsellable_after_fails: int = 5


@dataclass
class NotifyCfg:
    telegram_enabled: bool = False
    telegram_token: str = ""    # @BotFather'dan alınan bot token'ı
    telegram_chat_id: str = ""  # bildirimlerin gideceği sohbet/grup id'si
    report_hours: float = 2.0   # Telegram'a durum raporu aralığı (saat); 0 = kapalı
    fun_enabled: bool = True  # çıkışlarda eğlence mesajı ekle (bkz. bot/fun.py)
    win_messages: list = field(default_factory=list)   # kârlı çıkışta rastgele biri (boş = yok)
    loss_messages: list = field(default_factory=list)  # zararlı çıkışta rastgele biri (boş = yok)


@dataclass
class OnchainCfg:
    """Cüzdanları doğrudan zincirden izleme (bkz. bot/onchain.py)."""
    enabled: bool = True
    solana_http: str = "https://api.mainnet-beta.solana.com"  # Helius vb. özel RPC buraya yazılabilir
    solana_ws: str = ""  # boşsa solana_http'den türetilir (https -> wss)
    evm_rpc: dict = field(default_factory=lambda: {
        "robinhood": "https://rpc.mainnet.chain.robinhood.com",
        "bsc": "https://bsc-rpc.publicnode.com",
        "base": "https://base-rpc.publicnode.com",
        "eth": "https://ethereum-rpc.publicnode.com",
    })
    # Robinhood genel RPC'si saniyede ~3 istekte 429 veriyor -> 1.5 sn
    # Anlık (WebSocket) adresler; tanımlıysa o zincir sorgulama yerine abonelikle izlenir (ör. Alchemy wss://)
    evm_ws: dict = field(default_factory=dict)
    evm_poll_sec: dict = field(default_factory=lambda: {"robinhood": 1.5, "bsc": 2.0, "base": 1.5, "eth": 6.0})
    # Ödeme token'ları (alım/satımın karşı tarafı). Robinhood'unkiler DexScreener'dan çalışırken öğrenilir.
    evm_quotes: dict = field(default_factory=lambda: {
        "bsc": ["0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c", "0x55d398326f99059ff775485246999027b3197955",
                "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d", "0xe9e7cea3dedca5984780bafc599bd69add087d56",
                "0xc5f0f7b66764f6ec8c8dff7ba683102295e16409"],
        "base": ["0x4200000000000000000000000000000000000006", "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"],
        "eth": ["0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2", "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
                "0xdac17f958d2ee523a2206206994597c13d831ec7"],
        "robinhood": [],
    })
    dedupe_window_sec: float = 120.0


@dataclass
class Config:
    fomo: FomoCfg = field(default_factory=FomoCfg)
    sim: SimCfg = field(default_factory=SimCfg)
    risk: RiskCfg = field(default_factory=RiskCfg)
    pricing: PricingCfg = field(default_factory=PricingCfg)
    monitor: MonitorCfg = field(default_factory=MonitorCfg)
    notify: NotifyCfg = field(default_factory=NotifyCfg)
    onchain: OnchainCfg = field(default_factory=OnchainCfg)

    @property
    def api_key(self) -> str | None:
        return self.fomo.api_key or os.environ.get(self.fomo.api_key_env)


CHAIN_ALIASES = {"ethereum": "eth", "bnb": "bsc", "bnbchain": "bsc", "sol": "solana",
                 "robinhoodchain": "robinhood", "rh": "robinhood", "hyperevm": "hyperliquid"}


def parse_ladder(text) -> list[list[float]]:
    """'5:25, 10:25, 20:25' (kat:yüzde) -> [[5, 25], [10, 25], [20, 25]] (kata göre sıralı). Boş = kapalı."""
    if isinstance(text, (list, tuple)):
        items = [list(map(float, x)) for x in text]
    else:
        items = []
        for part in str(text or "").replace(";", ",").split(","):
            part = part.strip().lower().replace("x", "").replace("%", "")
            if not part:
                continue
            if ":" not in part:
                raise ValueError(f"'{part}' anlaşılamadı; örnek: 5:25, 10:25, 20:25 (kat:yüzde)")
            m, pct = part.split(":", 1)
            items.append([float(m.replace(",", ".")), float(pct.replace(",", "."))])
    out = []
    for m, pct in items:
        if m <= 1 or not 0 < pct <= 100:
            raise ValueError("Kademe katı 1'den büyük, satış yüzdesi 1-100 arası olmalı (örnek: 5:25)")
        out.append([m, pct])
    return sorted(out)


def norm_chain(c: str | None) -> str:
    c = (c or "").strip().lower()
    return CHAIN_ALIASES.get(c, c)


def _merge(dc, data: dict):
    for f in fields(dc):
        if f.name in data and data[f.name] is not None:
            setattr(dc, f.name, data[f.name])


def load_dotenv(path: str = ".env") -> None:
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def config_from_dict(raw: dict) -> Config:
    cfg = Config()
    for section in ("fomo", "sim", "risk", "pricing", "monitor", "notify", "onchain"):
        _merge(getattr(cfg, section), raw.get(section) or {})
    legacy = (raw.get("fomo") or {}).get("chain")
    if legacy and "chains" not in (raw.get("fomo") or {}):
        cfg.fomo.chains = [legacy]
    if isinstance(cfg.fomo.chains, str):
        cfg.fomo.chains = cfg.fomo.chains.replace("\n", ",").split(",")
    cfg.fomo.chains = list(dict.fromkeys(norm_chain(c) for c in cfg.fomo.chains if c.strip())) or ["solana"]
    cfg.risk.tp_ladder = parse_ladder(cfg.risk.tp_ladder)
    if cfg.sim.size_mode not in ("fixed", "ratio"):
        cfg.sim.size_mode = "fixed"
    if isinstance(cfg.fomo.traders, str):
        cfg.fomo.traders = [t for t in cfg.fomo.traders.replace("\n", ",").split(",")]
    cfg.fomo.traders = [t.strip().lstrip("@") for t in cfg.fomo.traders if t.strip()]  # büyük/küçük harf korunur
    return cfg


def load_config(path: str = "config.yaml") -> Config:
    load_dotenv()
    p = Path(path)
    raw = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}
    return config_from_dict(raw)
