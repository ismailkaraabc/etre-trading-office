"""Ayarlar: etre/settings.json (iç içe JSON; dosya değişince 2 sn içinde yeniden okunur, bağlantı ayarları değişince
çekirdek kendini yeniden başlatır). Canlı sistemin anahtarları (Telegram sohbeti, RPC) fomokiller/settings.json'dan
MİRAS alınır; Etre'nin kendi Telegram botu (keys.telegram_token) ayrıca girilir - aynı bot token'ı iki program
aynı anda dinleyemez (409), bu yüzden Etre'ye BotFather'dan yeni bir bot açılır ve aynı gruba eklenir.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent            # FomBot/etre
DATA = ROOT / "data"
WEB = Path(__file__).resolve().parent / "web"
AJANLAR_DIR = ROOT / "ajanlar"                           # ajan kural defterleri (markdown)
SETTINGS_PATH = ROOT / "settings.json"
FOMO_ROOT = ROOT.parent / "fomokiller"                   # canlı sistem (salt-okunur)
FOMO_DB = FOMO_ROOT / "data" / "fomokiller.db"
FOMO_SETTINGS = FOMO_ROOT / "settings.json"
FOMO_LOG = FOMO_ROOT / "data" / "app.log"

DEFAULTS: dict = {
    "keys": {
        "telegram_token": "",            # Etre'nin KENDİ botu (BotFather). Boşsa Telegram kapalı, görseller yalnız panelde
        "telegram_chat_id": "",          # boşsa fomokiller/settings.json'daki sohbet
        "inherit_fomo_keys": True,       # RPC (Helius / Chainstack) ve sohbet id'si canlı sistemin dosyasından okunur
        # DEVRALMA (15 Ekim akşam): True ise canlı sistemin bot token'ı Etre'de kullanılır. Şart: canlı sistemde
        # notify.enabled=false (aynı token iki programda dinlenemez: 409). Etre o zaman tüm bildirimleri (alım/satış,
        # uyarılar, durum görselleri, rapor) ve komutları (/dur, /devam, /durum...) üstlenir; alım-satım motoru değişmez.
        "telegram_takeover": False,
        "hl_wallet": "",                 # kaldıraç cüzdanı (Hyperliquid) - ileride gerçek; Finans Departmanı
        "hl_private_key": "",            # hiç loglanmaz; lab2.gercek=true olmadan kullanılmaz
    },
    "web": {"port": 8790},
    "canli": {                           # canlı sistemle bağ
        "panel_url": "http://127.0.0.1:8765",
        "state_sec": 20,                 # canlı panelden özet çekme aralığı (panel kendi içinde 2,5 sn önbellekler)
        "db_path": "",                   # boş = fomokiller/data/fomokiller.db
    },
    "notify": {
        "enabled": True,
        "ofis_minutes": 5,               # her X dk ofis ekran görüntüsü (sessiz; boşta saatte bir); 0 = kapalı
        "oda_events": True,              # trader odasına giriş/çıkışta görüntü
        "aksam_saat": "21:30",           # akşam toplantısı (ajanlar birikimlerini paylaşır, öneriler müdüre gelir)
        "quiet_hours": [],
        "patron_mesai": [8, 17],         # patron geliş / gidiş saatleri
        "patron_sozleri": True,          # saatte bir patron sözü + makam görseli (sessiz)
        "teyze_sozleri": True,           # saatte bir Gözcü Teyze sözü + oda görseli (sessiz)
    },
    "arsiv": {
        "snapshot_min": 10,              # canlı sistemden tam anlık görüntü aralığı (dk)
        "export_hour": 3,                # gece saat: dünün kayıtları data/arsiv/YYYY-MM/ altına sıkıştırılır
        "keep_days_db": 365,             # veritabanında bu kadar gün tutulur (dışa aktarılanlar raf'ta kalır)
    },
    "lab1": {                            # Solana kopya laboratuvarı (cüzdan karnesi + replay)
        "window_days": 7,
        "windows": [7, 14, 30],
        "twin_arm": "cl_split",          # canlı kuralın laboratuvar eşi (fomokiller lab_arms)
        "entry_gap": 0.03,               # replay: dolum trader fiyatının bu kadar üstünde (gerçek ölçüm ortancası)
        "haircut": 0.025,                # replay: satış fiyatı mum kapanışının bu kadar altında (makas + etki)
        "fee_sol": 0.0005,
        "candle_budget_h": 60,           # replay için GeckoTerminal mum isteği / saat (0 = kapalı)
        "min_results": 5,
        "weights": {"twin": 0.35, "real": 0.15, "own": 0.20, "replay": 0.15, "consistency": 0.10, "activity": 0.05},
        "sistem_agirlik": {},            # 20 analist ağırlığı (kod -> ağırlık); boş = analist.LAB1_SISTEMLER varsayılanı
        "hedef_min": 6,                  # aday bandı (uyarlanır eşik)
        "hedef_max": 16,
        "secim": "buz",                  # 17 Ekim: oda = ikiz büzülmüş ort > buz_gir (odadaki kalır > buz_kal); "kurul" = eski puan kuralı
        "buz_gir": 0.0,                  # % (işlem başı, tavanlı +%50, k=buzulme_k)
        "buz_kal": -1.0,                 # (17.10 10:10'dan beri kullanılmıyor: giriş ve kalma şartı aynı)
        "min_puan": 60,                  # oda için en düşük kurul puanı (ikiz büzülmüş > 0 ve en iyi hariç > 0 ile birlikte)
        "min_ikiz_n": 5,                 # odaya girmek/kalmak için en az bu kadar lab ikiz sonucu (gerçek parada kârlı n>=fren_n hariç)
        "buzulme_k": 10,                 # kurul: ikiz ortalaması/kazanma/en iyi hariç bu kadar 'sanal havuz işlemi' ile büzülür (0 = kapalı)
        "histerezis": 8,                 # odadaki trader eşiğin bu kadar altına kadar kalır (yalnız gerçek parada zararsızsa)
        "fren_gun": 14,                  # GERÇEK ZARAR FRENİ penceresi (gün): bizim gerçek kopya sonucumuz
        "fren_n": 3,                     # ≥ bu kadar işlem, toplam zarar ve işlem başı ort ≤ fren_ort % -> odaya girmez / çıkar
        "fren_ort": -10,
        "fren_n0": 2,                    # ≥ bu kadar işlem, hiç kazanan yok, ort ≤ fren_ort0 %
        "fren_ort0": -15,
    },
    "lab2": {                            # Hyperliquid kaldıraç laboratuvarı (SİM)
        "enabled": True,
        "gercek": False,                 # gerçek kaldıraçlı işlem (ileride; hazırlık listesi yeşil olmadan açılmaz)
        "sistem_agirlik": {},
        "hedef_min": 5,
        "hedef_max": 16,
        "info_url": "https://api.hyperliquid.xyz/info",
        "ws_url": "wss://api.hyperliquid.xyz/ws",
        "leaderboard_url": "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard",
        "weight_per_min": 900,           # resmi sınır 1200 / dk / IP; pay bırakılır
        "leaderboard_hours": 6,
        "roster_max": 20,
        "aday_max": 150,                 # liderlik tablosundan doğrulanan aday (lab = gölge kopya ile ölçülür)
        "golge_max": 150,                # gölge kopyayla izlenen en çok trader (clearinghouseState, ağırlık 2 x (1 + dex))
        "golge_sec": 120,                # gölge anlık görüntü aralığı
        "golge_kasa": 10000,             # gölge boyut ölçeği ($; sonuç kaldıraçsız % olduğu için yalnız bilgi)
        "golge_dexler": ["xyz"],         # HIP-3 borsaları (gölge ayrıca okur)
        "kanit_n": 5,                    # sim kadrosuna terfi: en az bu kadar kapanmış gölge işlem + büzülmüş ort > 0
        "isinma_min": 15,                # kanıtlı trader bundan azsa, kanıtı henüz olmayan (olumsuz olmayan) en iyiler tamamlar
        "poll_sec": 45,                  # kadro cüzdanlarının dolumları (userFillsByTime)
        "ctx_sec": 60,                   # piyasa bağlamı (funding, OI, mark) aralığı
        "positions_min": 30,             # kadro pozisyon anlık görüntüsü (clearinghouseState)
        "ws": True,                      # ilk 10 kadro cüzdanı için WebSocket userFills (anında)
        "min_account_usd": 20000,
        "max_account_usd": 5000000,
        "min_week_roi": 0.02,
        "max_week_roi": 3.0,
        "min_fills_7d": 10,
        "max_fills_7d": 1500,
        "max_dd_month": 0.35,
        "sim_equity_usd": 10000,
        "copy_scale": 1.0,               # bizim oran = trader'ın (notional / hesap) x bu
        "max_leverage": 5,
        "max_notional_pct": 25,          # tek pozisyon sim kasasının en çok bu %'si (notional)
        "min_notional_usd": 50,
        "taker_fee": 0.00045,
        "hip3_fee_mult": 2.0,            # HIP-3 (xyz:...) borsalarında ücret = taker_fee x bu (temkinli varsayım)
        "slippage": 0.0002,
        "stop_margin_pct": 0,            # 0 = kapalı; >0: marj kaybı bu %'yi geçince sim pozisyon kapanır
    },
    "ajan": {
        "tick_sec": 60,                  # ajan döngüsü temel aralığı
        "llm_api_key": "",               # isteğe bağlı (ileride): ajanların yorumlarını dil modeli yazsın
    },
    "system": {"keep_awake": False},
}
RESTART_SECTIONS = ("keys", "web", "canli")


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


class Section:
    def __init__(self, d: dict):
        object.__setattr__(self, "_d", d)

    def __getattr__(self, k):
        try:
            return self._d[k]
        except KeyError:
            raise AttributeError(k) from None

    def get(self, k, default=None):
        return self._d.get(k, default)

    def dict(self) -> dict:
        return copy.deepcopy(self._d)


class Ayar:
    def __init__(self, path: Path = SETTINGS_PATH, fomo_path: Path = FOMO_SETTINGS):
        self.path, self.fomo_path = Path(path), Path(fomo_path)
        self.data = deep_merge(DEFAULTS, self._read() or {})
        self.mtime = self._mtime(self.path)
        self.fomo: dict = {}
        self.fomo_mtime = 0.0
        self._load_fomo()

    def __getattr__(self, k):
        d = self.__dict__.get("data", {})
        if k not in d:
            raise AttributeError(k)
        v = d[k]
        return Section(v) if isinstance(v, dict) else v

    @staticmethod
    def _mtime(p: Path) -> float:
        try:
            return p.stat().st_mtime
        except OSError:
            return 0.0

    def _read(self) -> dict | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except Exception:  # noqa: BLE001 - yarım yazılmış dosya
            return None

    def _load_fomo(self):
        """Canlı sistemin ayar dosyası (salt-okunur): anahtarlar, mod, sohbet."""
        m = self._mtime(self.fomo_path)
        if m == self.fomo_mtime and self.fomo:
            return
        try:
            self.fomo = json.loads(self.fomo_path.read_text(encoding="utf-8"))
            self.fomo_mtime = m
        except Exception:  # noqa: BLE001
            self.fomo = self.fomo or {}

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        self.mtime = self._mtime(self.path)

    def update(self, patch: dict):
        self.data = deep_merge(self.data, patch)
        self.save()

    def reload_if_changed(self) -> set[str] | None:
        self._load_fomo()
        m = self._mtime(self.path)
        if not m or m == self.mtime:
            return None
        raw = self._read()
        if raw is None:
            return None
        new = deep_merge(DEFAULTS, raw)
        changed = {k for k in set(new) | set(self.data) if new.get(k) != self.data.get(k)}
        self.data, self.mtime = new, m
        return changed

    # -- türetilmiş
    @property
    def fomo_keys(self) -> dict:
        return (self.fomo or {}).get("keys") or {}

    @property
    def telegram_token(self) -> str:
        own = (self.data["keys"].get("telegram_token") or "").strip()
        if own:
            return own
        if self.data["keys"].get("telegram_takeover") and self.data["keys"].get("inherit_fomo_keys"):
            return str(self.fomo_keys.get("telegram_token") or "").strip()
        return ""

    @property
    def takeover(self) -> bool:
        return bool(self.data["keys"].get("telegram_takeover")) and not (self.data["keys"].get("telegram_token") or "").strip()

    @property
    def telegram_chat_id(self) -> str:
        own = (self.data["keys"].get("telegram_chat_id") or "").strip()
        if own:
            return own
        return str(self.fomo_keys.get("telegram_chat_id") or "").strip() if self.data["keys"].get("inherit_fomo_keys") else ""

    @property
    def rpc_http(self) -> str:
        """Hız gerektirmeyen zincir okumaları için: önce ikinci sağlayıcı (Chainstack), yoksa genel RPC. Helius'a
        (canlı sistemin kredisi) hiç dokunulmaz."""
        k = self.fomo_keys if self.data["keys"].get("inherit_fomo_keys") else {}
        r2 = (k.get("rpc2_http") or "").strip()
        return r2 if r2.startswith("http") else "https://api.mainnet-beta.solana.com"

    @property
    def fomo_db(self) -> Path:
        p = (self.data["canli"].get("db_path") or "").strip()
        return Path(p) if p else FOMO_DB

    @property
    def fomo_mode(self) -> str:
        return str((self.fomo or {}).get("mode") or "?")

    @property
    def fomo_paused(self) -> bool:
        return bool((self.fomo or {}).get("paused"))

    def public(self) -> dict:
        d = json.loads(json.dumps(self.data))
        d["keys"] = {k: (bool(v) if "token" in k else v) for k, v in d["keys"].items()}
        d["keys"]["takeover_active"] = self.takeover and bool(self.telegram_token)
        d["keys"]["chat_id_effective"] = self.telegram_chat_id
        d["fomo"] = {"mode": self.fomo_mode, "paused": self.fomo_paused, "db": str(self.fomo_db),
                     "rpc": "chainstack" if "chainstack" in self.rpc_http else "genel"}
        return d
