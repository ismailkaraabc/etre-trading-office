"""FOMO Kopya-Trade Simülatörü - masaüstü uygulaması (Tkinter, ek kurulum gerektirmez).

Çalıştırma: python gui.py   (veya baslat.bat / FomoSim.exe)
"""
from __future__ import annotations

import dataclasses
import json
import logging
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

try:
    import sv_ttk  # modern (Windows 11 tarzı) görünüm; yoksa varsayılan Tk temasına düşülür
except ImportError:  # noqa: BLE001
    sv_ttk = None

from bot.config import OnchainCfg, config_from_dict, parse_ladder
from bot.fun import DEFAULT_LOSS, DEFAULT_WIN, PLACEHOLDERS, render, split_lines
from bot.labels import label
from bot.status_report import REPORT_CHOICES, describe_hours, parse_report_hours
from bot.notifier import clean_chat_id, clean_token
from bot.report import report_data
from bot.runner import Runner
from bot.store import Store


def app_dir() -> Path:
    # PyInstaller ile .exe yapıldıysa exe'nin yanı, değilse bu dosyanın klasörü
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent


APP = app_dir()
SETTINGS = APP / "settings.json"
DB = APP / "data" / "sim.db"
glog = logging.getLogger("gui")
STATE = APP / "data" / "state.json"  # {"running": bool}: program yeniden açılınca bot kaldığı yerden devam etsin mi


def code_signature() -> tuple:
    """Program dosyalarının (gui.py + bot/*.py) değişiklik zamanları: kod güncellenince otomatik yenilemek için."""
    files = [APP / "gui.py", *sorted((APP / "bot").glob("*.py"))]
    return tuple((f.name, f.stat().st_mtime) for f in files if f.exists())


def mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def read_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def write_state(**kw):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({**read_state(), **kw}), encoding="utf-8")
    except OSError:
        pass


# Çalışırken değişirse botun yeniden kurulması gereken ayarlar (bağlantılar/izleyiciler bunlarla kurulur).
# Geri kalanlar (risk, tutar, trader listesi, rapor aralığı...) çalışan bota anında uygulanır.
RESTART_KEYS = (("fomo", "api_key"), ("fomo", "chains"), ("onchain", None), ("pricing", None),
                ("notify", "telegram_enabled"), ("notify", "telegram_token"), ("notify", "telegram_chat_id"))

DEFAULTS = {
    "api_key": "", "traders": "", "chains": "solana,bsc,robinhood",
    "start_balance_usd": "1000", "size_mode": "fixed", "position_size_usd": "20", "size_divisor": "100",
    "min_position_usd": "5", "max_position_usd": "100", "extra_latency_sec": "3",
    "stop_loss_pct": "30", "take_profit_pct": "100", "daily_loss_limit_usd": "50", "max_open_positions": "5", "min_trader_usd": "20", "max_entry_delay_sec": "15", "tp_ladder": "5:25, 10:25, 20:25", "trail_drop_pct": "50", "stop_blacklist_hours": "24",
    "take_initial_multiple": "2", "moonbag_follow": "1", "partial_follow": "1", "one_per_token": "1", "theme": "dark",
    "telegram_enabled": "0", "telegram_token": "", "telegram_chat_id": "",
    "onchain_enabled": "1", "solana_rpc": "", "robinhood_rpc": "", "report_hours": "2 saat", "fun_enabled": "1", "win_messages": DEFAULT_WIN, "loss_messages": DEFAULT_LOSS,
}
CHAINS = [("solana", "Solana"), ("bsc", "BNB Chain"), ("robinhood", "Robinhood Chain"),
          ("base", "Base"), ("eth", "Ethereum"), ("monad", "Monad")]
MODES = {"Sabit tutar": "fixed", "Trader'ın işleminin oranı": "ratio"}
SIZE_LABELS = {"position_size_usd": "Sabit tutar ($)", "size_divisor": "Oran: trader'ın işleminin 1/X'i, X =",
               "min_position_usd": "En az ($)", "max_position_usd": "En çok ($, oran modunda)"}
FIELDS = [  # (anahtar, etiket)
    ("start_balance_usd", "Sanal bakiye ($)"),
    ("extra_latency_sec", "Simüle gecikme (sn)"),
    ("stop_loss_pct", "Stop-loss (%)"),
    ("take_initial_multiple", "Ana parayı çıkar (x kat, 0 = kapalı)"),
    ("take_profit_pct", "Take-profit (% , yukarısı kapalıyken)"),
    ("daily_loss_limit_usd", "Günlük zarar limiti ($)"),
    ("max_open_positions", "Azami açık pozisyon"),
    ("min_trader_usd", "Trader'ın işlemi en az ($)"),
    ("max_entry_delay_sec", "Azami giriş gecikmesi (sn, 0 = kapalı)"),
    ("tp_ladder", "Kademeli satış (kat:%, boş = kapalı)"),
    ("trail_drop_pct", "Zirveden düşünce sat (%, 0 = kapalı)"),
    ("stop_blacklist_hours", "Stop olan tokene girme (saat, 0 = kapalı)"),
]

# Kod adlarını kullanıcı dostu Türkçe etiketlere çeviriyor (Sonuçlar sekmesi).
PNL_TAGS = {"pos": "#1a7f37", "neg": "#cf222e", "": ""}


def _no_space(text: str) -> str:
    """Yapıştırılan adreslerdeki boşluk/satır sonlarını temizle."""
    return "".join((text or "").split())


def _pnl_tag(v: float) -> str:
    return "pos" if v > 0 else "neg" if v < 0 else ""


class QueueLogHandler(logging.Handler):
    def __init__(self, q: queue.Queue):
        super().__init__()
        self.q = q

    def emit(self, record):
        self.q.put(("log", self.format(record)))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        if sv_ttk:
            try:
                sv_ttk.set_theme("dark")
            except Exception:  # noqa: BLE001
                pass
        self.title("FOMO Kopya-Trade Simülatörü (gerçek para YOK)")
        self.geometry("1080x860")
        self.minsize(900, 660)
        self.q: queue.Queue = queue.Queue()
        self.runner: Runner | None = None
        self.vars: dict[str, tk.StringVar] = {}
        self.reader: Store | None = None
        self._sort_state: dict[str, tuple[str, bool]] = {}

        h = QueueLogHandler(self.q)
        h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
        logging.getLogger().addHandler(h)
        logging.getLogger().setLevel(logging.INFO)
        try:  # kalıcı log dosyası (data/bot.log): sorun olursa geriye dönük incelenebilir
            from logging.handlers import RotatingFileHandler
            DB.parent.mkdir(parents=True, exist_ok=True)
            fh = RotatingFileHandler(DB.parent / "bot.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
            logging.getLogger().addHandler(fh)
        except Exception:  # noqa: BLE001
            pass
        logging.getLogger("httpx").setLevel(logging.WARNING)

        self._build()
        self._load_settings()
        self._settings_mtime = mtime(SETTINGS)
        self._code_sig = code_signature()
        self._retry_at: float | None = None
        if self.vars["api_key"].get().strip():  # daha önce kurulmuş: doğrudan sonuçlara götür
            self._show_page("sonuclar")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(500, self._tick)
        if read_state().get("running"):  # kapanmadan önce çalışıyordu (güncelleme/yeniden açılış): kaldığı yerden devam
            self.after(1500, lambda: self.start(auto=True))

    # ------------------------------------------------------------------ UI
    def _build(self):
        self.status = tk.StringVar(value="Hazır")
        self.counts = tk.StringVar(value="")
        info = ttk.Frame(self)
        info.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Label(info, text="Durum:").pack(side="left")
        ttk.Label(info, textvariable=self.status, font=("Segoe UI", 10, "bold")).pack(side="left", padx=6)
        ttk.Label(info, textvariable=self.counts, foreground="gray").pack(side="right")

        self._balance_strip()

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=10, pady=4)
        self.btn_start = ttk.Button(bar, text="▶ Başlat", command=self.start, style="Accent.TButton")
        self.btn_start.pack(side="left", padx=(0, 6))
        self.btn_stop = ttk.Button(bar, text="■ Durdur", command=self.stop, state="disabled")
        self.btn_stop.pack(side="left", padx=6)
        ttk.Button(bar, text="Sıfırla", command=self.reset).pack(side="left", padx=6)

        # -------- sayfa gezinme (üstte sekme yerine, tıklayınca tüm ekranı kaplayan sayfa) --------
        self.page_var = tk.StringVar(value="ayarlar")
        nav = ttk.Frame(self)
        nav.pack(fill="x", padx=10, pady=(8, 0))
        PAGES = [("ayarlar", "⚙ Ayarlar"), ("sonuclar", "📊 Sonuçlar"),
                 ("pozisyonlar", "📈 Pozisyonlar"), ("kayit", "📝 Kayıt (log)")]
        for key, page_title in PAGES:
            ttk.Radiobutton(nav, text=page_title, value=key, variable=self.page_var, style="Toolbutton",
                            command=lambda k=key: self._show_page(k)).pack(side="left", padx=(0, 4), ipady=3)

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True, padx=10, pady=(6, 10))
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)
        self.pages: dict[str, ttk.Frame] = {}
        for key, _ in PAGES:
            f = ttk.Frame(container)
            f.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = f

        self._settings_page(self.pages["ayarlar"])
        self._results_tab(self.pages["sonuclar"])
        self._positions_tab(self.pages["pozisyonlar"])
        self.txt_log = self._log_page(self.pages["kayit"])
        self._show_page("ayarlar")

    def _show_page(self, key: str):
        self.page_var.set(key)
        self.pages[key].tkraise()

    def _settings_page(self, parent):
        outer = self._scrollable(parent)
        pad = {"padx": 8, "pady": 4}
        top = ttk.LabelFrame(outer, text="Giriş")
        top.pack(fill="x", padx=10, pady=(10, 4))
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="fomoapi.io API anahtarı").grid(row=0, column=0, sticky="w", **pad)
        self.vars["api_key"] = tk.StringVar()
        self.key_entry = ttk.Entry(top, textvariable=self.vars["api_key"], show="•")
        self.key_entry.grid(row=0, column=1, sticky="ew", **pad)
        self.show = tk.BooleanVar()
        ttk.Checkbutton(top, text="Göster", variable=self.show,
                        command=lambda: self.key_entry.config(show="" if self.show.get() else "•")
                        ).grid(row=0, column=2, **pad)
        if sv_ttk:
            self.theme_var = tk.StringVar(value="dark")
            ttk.Checkbutton(top, text="Koyu tema", variable=self.theme_var, onvalue="dark", offvalue="light",
                            command=self._toggle_theme).grid(row=0, column=3, **pad)

        ttk.Label(top, text="Takip edilecek trader'lar").grid(row=1, column=0, sticky="w", **pad)
        self.vars["traders"] = tk.StringVar()
        self._traders_job = None
        self.vars["traders"].trace_add("write", lambda *a: self._traders_changed())
        ttk.Entry(top, textvariable=self.vars["traders"]).grid(row=1, column=1, columnspan=2, sticky="ew", **pad)
        ttk.Label(top, text="fomo handle'ları, virgülle ayırın (örn: frankdegods, alice)",
                  foreground="gray").grid(row=2, column=1, sticky="w", padx=8)

        ttk.Label(top, text="İzlenecek zincirler").grid(row=3, column=0, sticky="w", **pad)
        cf = ttk.Frame(top)
        cf.grid(row=3, column=1, columnspan=2, sticky="w", **pad)
        self.chain_vars = {}
        for key, chain_label in CHAINS:
            self.chain_vars[key] = tk.BooleanVar()
            ttk.Checkbutton(cf, text=chain_label, variable=self.chain_vars[key]).pack(side="left", padx=(0, 12))
        ttk.Label(top, text="Solana'da fiyatlar Jupiter'den gerçek; diğer zincirlerde DexScreener havuz verisinden TAHMİN edilir.",
                  foreground="gray").grid(row=4, column=1, columnspan=2, sticky="w", padx=8, pady=(0, 4))

        sz = ttk.LabelFrame(outer, text="İşlem büyüklüğü (her takip edilen alımda ne kadarla girilsin)")
        sz.pack(fill="x", padx=10, pady=4)
        ttk.Label(sz, text="Mod").grid(row=0, column=0, sticky="w", padx=8, pady=(4, 0))
        self.mode_var = tk.StringVar()
        self.mode_box = ttk.Combobox(sz, textvariable=self.mode_var, values=list(MODES), state="readonly", width=26)
        self.mode_box.grid(row=1, column=0, sticky="w", padx=8, pady=(0, 6))
        self.mode_box.bind("<<ComboboxSelected>>", lambda e: self._mode_changed())
        self.size_entries = {}
        for i, (k, size_label) in enumerate(SIZE_LABELS.items(), start=1):
            ttk.Label(sz, text=size_label).grid(row=0, column=i, sticky="w", padx=8, pady=(4, 0))
            self.vars[k] = tk.StringVar()
            e = ttk.Entry(sz, textvariable=self.vars[k], width=14)
            e.grid(row=1, column=i, sticky="w", padx=8, pady=(0, 6))
            self.size_entries[k] = e
        self.size_hint = tk.StringVar()
        ttk.Label(sz, textvariable=self.size_hint, foreground="gray").grid(row=2, column=0, columnspan=5, sticky="w", padx=8, pady=(0, 6))
        for v in self.vars["size_divisor"], self.vars["position_size_usd"]:
            v.trace_add("write", lambda *a: self._mode_changed())

        st = ttk.LabelFrame(outer, text="Simülasyon ayarları")
        st.pack(fill="x", padx=10, pady=4)
        for i, (k, field_label) in enumerate(FIELDS):
            r, c = divmod(i, 4)
            ttk.Label(st, text=field_label).grid(row=r * 2, column=c, sticky="w", padx=8, pady=(4, 0))
            self.vars[k] = tk.StringVar()
            ttk.Entry(st, textvariable=self.vars[k], width=16).grid(row=r * 2 + 1, column=c, sticky="w", padx=8, pady=(0, 6))
        self.follow_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(st, text="Ana para çıkarıldıktan sonra, trader satarsa kalan kısım da kapansın",
                        variable=self.follow_var).grid(row=6, column=0, columnspan=4, sticky="w", padx=8, pady=(0, 2))
        self.partial_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(st, text="Trader elindekinin bir kısmını satarsa ben de aynı oranda satayım (zincirden okunur)",
                        variable=self.partial_var).grid(row=7, column=0, columnspan=4, sticky="w", padx=8, pady=(0, 2))
        self.one_token_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(st, text="Bir tokende tek pozisyon (o token açıkken başka trader alsa da yeniden girme)",
                        variable=self.one_token_var).grid(row=8, column=0, columnspan=4, sticky="w", padx=8, pady=(0, 6))

        oc = ttk.LabelFrame(outer, text="Zincirden izleme (daha hızlı)")
        oc.pack(fill="x", padx=10, pady=4)
        oc.columnconfigure(1, weight=1)
        self.onchain_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(oc, text="Takip ettiğim trader'ların cüzdanlarını doğrudan zincirden izle",
                        variable=self.onchain_var).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(6, 2))
        ttk.Label(oc, text="Solana RPC (isteğe bağlı)").grid(row=1, column=0, sticky="w", **pad)
        self.vars["solana_rpc"] = tk.StringVar()
        self._auto_clean(self.vars["solana_rpc"], _no_space)
        ttk.Entry(oc, textvariable=self.vars["solana_rpc"]).grid(row=1, column=1, sticky="ew", **pad)
        ttk.Label(oc, text="Robinhood RPC (isteğe bağlı)").grid(row=2, column=0, sticky="w", **pad)
        self.vars["robinhood_rpc"] = tk.StringVar()
        self._auto_clean(self.vars["robinhood_rpc"], _no_space)
        ttk.Entry(oc, textvariable=self.vars["robinhood_rpc"]).grid(row=2, column=1, sticky="ew", **pad)
        ttk.Label(oc, foreground="gray", justify="left", wraplength=980, text=
                  "İşlemler FOMO'nun akışını beklemeden, zincirde gerçekleştiği anda (birkaç saniyede) yakalanır; akışa "
                  "hiç düşmeyen işlemler de görülür. fomoapi.io akışı yedek olarak çalışmaya devam eder, aynı işlem iki "
                  "kez sayılmaz. Cüzdan adresleri için ilk açılışta trader başına BİR KEZ 2.500 kredi harcanır. "
                  "Solana RPC boşsa ücretsiz genel sunucu kullanılır; daha kararlı olsun istersen helius.dev'den ücretsiz "
                  "anahtar alıp https://mainnet.helius-rpc.com/?api-key=... adresini yaz. Robinhood RPC'ye Alchemy'nin "
                  "verdiği adres yazılırsa Robinhood işlemleri sorgulama yerine ANLIK bildirimle (sıfır bekleme) izlenir."
                  ).grid(row=3, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 6))

        tg = ttk.LabelFrame(outer, text="Bildirimler (Telegram)")
        tg.pack(fill="x", padx=10, pady=4)
        tg.columnconfigure(1, weight=1)
        self.tg_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(tg, text="Giriş/çıkış işlemlerini Telegram'a bildir", variable=self.tg_enabled_var
                        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=8, pady=(6, 2))

        ttk.Label(tg, text="Bot token").grid(row=1, column=0, sticky="w", **pad)
        self.vars["telegram_token"] = tk.StringVar()
        self._auto_clean(self.vars["telegram_token"], clean_token)
        self.tg_token_entry = ttk.Entry(tg, textvariable=self.vars["telegram_token"], show="•")
        self.tg_token_entry.grid(row=1, column=1, sticky="ew", **pad)
        self.tg_show = tk.BooleanVar()
        ttk.Checkbutton(tg, text="Göster", variable=self.tg_show,
                        command=lambda: self.tg_token_entry.config(show="" if self.tg_show.get() else "•")
                        ).grid(row=1, column=2, **pad)

        ttk.Label(tg, text="Chat id").grid(row=2, column=0, sticky="w", **pad)
        self.vars["telegram_chat_id"] = tk.StringVar()
        self._auto_clean(self.vars["telegram_chat_id"], clean_chat_id)
        ttk.Entry(tg, textvariable=self.vars["telegram_chat_id"]).grid(row=2, column=1, sticky="ew", **pad)
        ttk.Button(tg, text="Test et", command=self.test_telegram).grid(row=2, column=2, **pad)

        btns = ttk.Frame(tg)
        btns.grid(row=3, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 2))
        ttk.Button(btns, text="Chat id bul", command=self.find_telegram_chat_id).pack(side="left")
        ttk.Label(btns, text="→ önce botunuza (veya eklediğiniz gruba) Telegram'dan bir mesaj gönderin, sonra buna basın.",
                  foreground="gray").pack(side="left", padx=8)

        ttk.Label(tg, foreground="gray", justify="left", wraplength=980, text=
                  "Kurulum: Telegram'da @BotFather'a yazıp /newbot ile bir bot ve token alın (verdiği token'ı "
                  "yukarı yapıştırın). Telegram'da o botu açıp herhangi bir mesaj gönderin (\"merhaba\" yeterli), "
                  "sonra \"Chat id bul\"a basın; chat id otomatik doldurulur."
                  ).grid(row=4, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 6))

        rep = ttk.Frame(tg)
        rep.grid(row=5, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 8))
        ttk.Label(rep, text="Durum raporu aralığı:").pack(side="left")
        self.vars["report_hours"] = tk.StringVar()
        ttk.Combobox(rep, textvariable=self.vars["report_hours"], values=REPORT_CHOICES,
                     width=10).pack(side="left", padx=4)
        self.report_hint = tk.StringVar()
        ttk.Label(rep, textvariable=self.report_hint, foreground="gray").pack(side="left")
        self.vars["report_hours"].trace_add("write", lambda *a: self._report_interval_changed())
        self.btn_report = ttk.Button(rep, text="Şimdi rapor gönder", command=self.send_report_now)
        self.btn_report.pack(side="left", padx=12)
        ttk.Label(rep, text="Bakiye + açık pozisyonlar · gruba /durum /pozisyonlar /analiz yazabilirsin",
                  foreground="gray").pack(side="left")

        fun_box = ttk.Frame(tg)
        fun_box.grid(row=6, column=0, columnspan=3, sticky="ew", padx=8, pady=(0, 8))
        fun_box.columnconfigure(0, weight=1)
        fun_box.columnconfigure(1, weight=1)
        top = ttk.Frame(fun_box)
        top.grid(row=0, column=0, columnspan=2, sticky="w")
        self.fun_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Eğlence mesajları: her giriş/çıkış/2x/kademe bildirimine duruma göre gaz veren mesaj ekle "
                                  "(100+ hazır mesaj; aşağıya kendi mesajlarını da ekleyebilirsin)",
                        variable=self.fun_var).pack(side="left")
        ttk.Button(top, text="Deneme gönder", command=self.send_fun_sample).pack(side="left", padx=10)
        ttk.Label(fun_box, text="🟢 Kârlı çıkışta (her satır bir mesaj, rastgele biri seçilir)").grid(
            row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Label(fun_box, text="🔴 Zararlı çıkışta (her satır bir mesaj, rastgele biri seçilir)").grid(
            row=1, column=1, sticky="w", padx=(10, 0), pady=(4, 0))
        self.win_text = tk.Text(fun_box, height=5, wrap="word", undo=True)
        self.win_text.grid(row=2, column=0, sticky="ew")
        self.loss_text = tk.Text(fun_box, height=5, wrap="word", undo=True)
        self.loss_text.grid(row=2, column=1, sticky="ew", padx=(10, 0))
        ttk.Label(fun_box, foreground="gray", wraplength=980, justify="left", text=
                  f"Kullanabileceğin yer tutucular: {PLACEHOLDERS}  ({{kar}} = +$4.20 gibi tutar, {{yuzde}} = +21%, "
                  "{sure} = pozisyonun açık kaldığı süre). Emoji kullanabilirsin. Kutuyu boş bırakırsan o durumda mesaj eklenmez."
                  ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def _auto_clean(self, var: tk.StringVar, cleaner):
        """BotFather'ın mesajını olduğu gibi (fazladan metin/satır sonuyla) yapıştıranlar için:
        kutuya her yazıldığında değeri sessizce temizler (token/chat id kalıbını ayıklar).

        Not: temizlenmiş değeri AYNI 'write' trace'i içinde senkron olarak set etmek
        Entry widget'ının görünümünü güncellemeyebiliyor (Tk'nin iç içe trace tetikleme
        sırası tuhaf davranıyor); bu yüzden after_idle ile bir sonraki döngüye erteliyoruz.
        """
        def _on_write(*_a):
            raw = var.get()
            cleaned = cleaner(raw)
            if cleaned != raw:
                self.after_idle(lambda r=raw, c=cleaned: var.set(c) if var.get() == r else None)
        var.trace_add("write", _on_write)

    def _traders_changed(self):
        """Bot çalışırken takip listesi değişirse 1,5 sn sonra (yazmayı bitirince) çalışan bota uygula."""
        if self._traders_job:
            self.after_cancel(self._traders_job)
        self._traders_job = self.after(1500, self._apply_traders)

    def _apply_traders(self):
        self._traders_job = None
        if not (self.runner and self.runner.running):
            return
        traders = config_from_dict({"fomo": {"traders": self.vars["traders"].get()}}).fomo.traders
        if not traders:
            return  # liste tamamen silindiyse (yazarken) dokunma
        self.runner.update_traders(traders)
        self._save_settings()

    @staticmethod
    def _ladder(text: str):
        try:
            return parse_ladder(text)
        except ValueError as e:
            raise ValueError(f"'Kademeli satış': {e}") from None

    def _report_hours(self) -> float:
        try:
            return parse_report_hours(self.vars["report_hours"].get())
        except ValueError as e:
            raise ValueError(f"'Durum raporu aralığı': {e}") from None

    def _report_interval_changed(self):
        """Listeden seçilince (veya elle yazılınca) çalışan bota HEMEN uygulanır; yeniden başlatma gerekmez."""
        try:
            h = parse_report_hours(self.vars["report_hours"].get())
        except ValueError:
            self.report_hint.set("← örnek: 2 saat, 30 dk, Kapalı")
            return
        running = self.runner and self.runner.running
        if running:
            self.runner.cfg.notify.report_hours = h
        self.report_hint.set(f"({describe_hours(h)}" + (", hemen uygulandı)" if running else ")"))

    def send_report_now(self):
        try:
            cfg = self._cfg()
        except ValueError as e:
            messagebox.showwarning("Hatalı ayar", str(e))
            return
        if not (cfg.notify.telegram_enabled and clean_token(cfg.notify.telegram_token)
                and clean_chat_id(cfg.notify.telegram_chat_id)):
            messagebox.showwarning("Durum raporu", "Önce Telegram bildirimlerini açın, bot token ve chat id girin.")
            return
        self.btn_report.config(state="disabled")

        def work():
            import asyncio

            from bot.notifier import build_notifier
            from bot.status_report import StatusReporter
            try:
                ok = asyncio.run(StatusReporter(cfg, Store(str(DB)), build_notifier(cfg)).send_now())
                text = ("Durum raporu Telegram'a gönderildi." if ok else
                        "Rapor gönderilemedi. 'Test et' ile Telegram ayarlarını kontrol edin.")
            except Exception as e:  # noqa: BLE001
                text = f"Rapor hazırlanamadı: {e}"
            self.q.put(("popup_report", text))

        threading.Thread(target=work, name="status-report", daemon=True).start()

    def find_telegram_chat_id(self):
        token = clean_token(self.vars["telegram_token"].get())
        if not token:
            messagebox.showwarning("Chat id bul", "Önce bot token girin.")
            return
        import asyncio

        from bot.notifier import find_chat_id
        try:
            r = asyncio.run(find_chat_id(token))
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "message": f"Beklenmeyen hata: {e}"}
        if r["ok"]:
            self.vars["telegram_chat_id"].set(r["chat_id"])
            label_part = f" ({r['label']})" if r.get("label") else ""
            restart = ("\n\nBot çalışıyorsa yeni sohbete göndermesi için Durdur'a, sonra Başlat'a basın."
                       if self.runner and self.runner.running else "")
            if r.get("is_group"):
                bot_line = f"\nBot: @{r['bot']}" if r.get("bot") else ""
                messagebox.showinfo("Grup bulundu", f"Grup: {r['label'] or '-'}\nChat id: {r['chat_id']}{bot_line}\n\n"
                                     "Alana yazıldı. 'Test et' ile deneyebilirsiniz." + restart)
            else:
                messagebox.showinfo("Chat id bulundu (özel sohbet)",
                                    f"Özel sohbet: {r['chat_id']}{label_part} - alana yazıldı.\n\n{r['message']}"
                                    + restart)
        else:
            messagebox.showwarning("Chat id bulunamadı", r["message"])

    def test_telegram(self):
        token = clean_token(self.vars["telegram_token"].get())
        chat_id = clean_chat_id(self.vars["telegram_chat_id"].get())
        if not token or not chat_id:
            messagebox.showwarning("Telegram testi", "Önce bot token ve chat id girin.")
            return
        import asyncio

        from bot.notifier import TelegramNotifier
        try:
            ok, msg = asyncio.run(TelegramNotifier(token=token, chat_id=chat_id, enabled=True).test())
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"Beklenmeyen hata: {e}"
        (messagebox.showinfo if ok else messagebox.showwarning)("Telegram testi", msg)

    def send_fun_sample(self):
        """Kutulardaki metinlerden birer örnek (kâr + zarar) Telegram'a gönderir."""
        token = clean_token(self.vars["telegram_token"].get())
        chat_id = clean_chat_id(self.vars["telegram_chat_id"].get())
        if not token or not chat_id:
            messagebox.showwarning("Eğlence mesajları", "Önce bot token ve chat id girin.")
            return
        from types import SimpleNamespace

        from bot.fun import line
        extra = SimpleNamespace(fun_enabled=True, win_messages=split_lines(self.win_text.get("1.0", "end")),
                                loss_messages=split_lines(self.loss_text.get("1.0", "end")))
        base = {"trader": "glabuz", "chain": "solana"}
        samples = [  # (başlık, havuz, değerler)
            ("🟢 Giriş", "entry", {"token": "PEPE2", "size": 50, "minutes": 0}),
            ("🙂 Küçük kâr", "win_small", {"token": "DOGE9", "pnl_usd": 6.2, "pnl_pct": 12, "minutes": 35}),
            ("🔥 Orta kâr", "win_mid", {"token": "WIF3", "pnl_usd": 31, "pnl_pct": 62, "minutes": 95}),
            ("🚀 Büyük kâr", "win_big", {"token": "BONK7", "pnl_usd": 120, "pnl_pct": 240, "minutes": 180}),
            ("🌕 Aya çıkış", "win_moon", {"token": "MOON", "pnl_usd": 700, "pnl_pct": 1400, "minutes": 600}),
            ("💰 Ana para (2x)", "initial", {"token": "CAT", "pnl_usd": 50, "pnl_pct": 100, "mult": 2}),
            ("🪜 Kademe", "ladder", {"token": "CAT", "pnl_usd": 40, "pnl_pct": 420, "mult": 5}),
            ("🔥 Seri", "streak", {"streak": 4}),
            ("😅 Küçük zarar", "loss_small", {"token": "MEH", "pnl_usd": -3.1, "pnl_pct": -6, "minutes": 12}),
            ("🛑 Stop-loss", "loss_big", {"token": "DUMP", "pnl_usd": -20, "pnl_pct": -40, "minutes": 4}),
            ("🕳️ Rug", "rug", {"token": "SCAM", "pnl_usd": -50, "pnl_pct": -100, "minutes": 1500}),
        ]
        parts = ["🎲 <b>Eğlence mesajı denemesi</b> (örnek değerlerle)"]
        for title, pool, vals in samples:
            text = line(pool, extra, **{**base, **vals})
            if text:
                parts.append(f"<b>{title}:</b> {text}")
        import asyncio

        from bot.notifier import TelegramNotifier
        try:
            ok = asyncio.run(TelegramNotifier(token=token, chat_id=chat_id, enabled=True).send("\n\n".join(parts)))
        except Exception:  # noqa: BLE001
            ok = False
        (messagebox.showinfo if ok else messagebox.showwarning)(
            "Eğlence mesajları", "Deneme mesajı gönderildi." if ok else
            "Gönderilemedi. 'Test et' ile Telegram ayarlarını kontrol edin.")

    def _toggle_theme(self):
        if sv_ttk:
            sv_ttk.set_theme(self.theme_var.get())

    # -------------------------------------------------------------- bakiye şeridi
    def _balance_strip(self):
        bal = ttk.Frame(self)
        bal.pack(fill="x", padx=10, pady=(6, 0))
        self.bal_vars: dict[str, tk.StringVar] = {}
        self.bal_labels: dict[str, ttk.Label] = {}
        cards = [("equity", "Toplam bakiye"), ("pnl", "Toplam kâr/zarar"), ("cash", "Nakit"),
                 ("open", "Açık pozisyonlar"), ("today", "Bugün (kapanan)")]
        for key, title in cards:
            card = ttk.Frame(bal, style="Card.TFrame" if sv_ttk else "TFrame", padding=10)
            card.pack(side="left", expand=True, fill="both", padx=6)
            ttk.Label(card, text=title, foreground="gray").pack(anchor="w")
            v = tk.StringVar(value="-")
            lbl = ttk.Label(card, textvariable=v, font=("Segoe UI", 16 if key == "equity" else 13, "bold"))
            lbl.pack(anchor="w", pady=(2, 0))
            self.bal_vars[key], self.bal_labels[key] = v, lbl

    def _refresh_balance(self, store: Store):
        start = self._cfg().sim.start_balance_usd
        cash = store.cash(start)
        opens = store.open_positions()
        open_val = sum((p["last_mark_usd"] if p["last_mark_usd"] is not None else p["cost_usd"]) for p in opens)
        equity = cash + open_val
        pnl = equity - start
        now = time.localtime()
        midnight = time.mktime((now.tm_year, now.tm_mon, now.tm_mday, 0, 0, 0, 0, 0, -1))
        today = store.realized_since(midnight)
        b = self.bal_vars
        b["equity"].set(f"${equity:,.2f}")
        b["pnl"].set(f"{pnl:+,.2f}$ ({pnl / start * 100:+.1f}%)" if start else f"{pnl:+,.2f}$")
        b["cash"].set(f"${cash:,.2f}")
        b["open"].set(f"${open_val:,.2f} ({len(opens)} adet)")
        b["today"].set(f"{today:+,.2f}$")
        for key, val in (("pnl", pnl), ("today", today)):
            self.bal_labels[key].config(foreground=PNL_TAGS[_pnl_tag(val)])

    # -------------------------------------------------------------- ortak: tablo + kaydırma
    def _scrollable(self, parent) -> ttk.Frame:
        canvas = tk.Canvas(parent, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        def _wheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        def _bind(_e):
            canvas.bind_all("<MouseWheel>", _wheel)

        def _unbind(_e):
            canvas.unbind_all("<MouseWheel>")

        canvas.bind("<Enter>", _bind)
        canvas.bind("<Leave>", _unbind)
        return inner

    def _section(self, parent, title: str) -> ttk.Frame:
        box = ttk.LabelFrame(parent, text=title)
        box.pack(fill="x", padx=8, pady=6, anchor="n")
        return box

    def _make_tree(self, parent, columns, height=6):
        """columns: [(id, başlık, genişlik, hizalama, sayısal_mı)]"""
        wrap = ttk.Frame(parent)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        ids = [c[0] for c in columns]
        tree = ttk.Treeview(wrap, columns=ids, show="headings", height=height, selectmode="browse")
        for cid, head, width, anchor, numeric in columns:
            tree.heading(cid, text=head, command=lambda c=cid, n=numeric: self._sort(tree, c, n))
            tree.column(cid, width=width, anchor=anchor, stretch=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        tree.tag_configure("pos", foreground=PNL_TAGS["pos"])
        tree.tag_configure("neg", foreground=PNL_TAGS["neg"])
        tree.tag_configure("odd", background="")
        return tree

    def _sort(self, tree, col, numeric):
        key = str(tree)
        cur_col, cur_rev = self._sort_state.get(key, (None, False))
        reverse = (cur_col == col) and not cur_rev
        items = [(tree.set(i, col), i) for i in tree.get_children("")]

        def conv(v):
            if not numeric:
                return str(v).lower()
            try:
                return float(str(v).replace("$", "").replace("%", "").replace(",", "").replace("+", ""))
            except ValueError:
                return float("-inf")

        items.sort(key=lambda t: conv(t[0]), reverse=reverse)
        for idx, (_, i) in enumerate(items):
            tree.move(i, "", idx)
        self._sort_state[key] = (col, reverse)

    @staticmethod
    def _fill(tree, rows):
        tree.delete(*tree.get_children())
        for row in rows:
            values, tag = row if isinstance(row, tuple) and len(row) == 2 and isinstance(row[1], str) and row[1] in ("pos", "neg", "") else (row, "")
            tree.insert("", "end", values=values, tags=(tag,) if tag else ())

    # -------------------------------------------------------------- Sonuçlar sayfası
    def _results_tab(self, parent):
        inner = self._scrollable(parent)

        banner = ttk.Frame(inner, style="Card.TFrame" if sv_ttk else "TFrame", padding=12)
        banner.pack(fill="x", padx=8, pady=(8, 4))
        self.verdict_var = tk.StringVar(value="Henüz veri yok. Botu başlatın.")
        self.verdict_lbl = ttk.Label(banner, textvariable=self.verdict_var, font=("Segoe UI", 11, "bold"), wraplength=980, justify="left")
        self.verdict_lbl.pack(anchor="w")

        box = self._section(inner, "Trader performansı (kapanmış işlemler)")
        self.tree_trader = self._make_tree(box, [
            ("trader", "Trader", 140, "w", False), ("n", "İşlem", 60, "e", True),
            ("win", "Kazanma %", 90, "e", True), ("pnl", "Toplam K/Z", 100, "e", True),
            ("pnl_pct", "Getiri %", 90, "e", True), ("slip", "Ort. kayma", 90, "e", True),
            ("lat", "Ort. gecikme", 100, "e", True), ("pf", "Kâr faktörü", 90, "e", True),
        ])
        self.trader_hint = ttk.Label(box, text="Henüz kapanmış işlem yok.", foreground="gray")
        self.trader_hint.pack(anchor="w", padx=6, pady=(0, 6))

        box = self._section(inner, "Zincir bazında")
        self.tree_chain = self._make_tree(box, [
            ("chain", "Zincir", 140, "w", False), ("n", "İşlem", 70, "e", True),
            ("pnl", "Toplam K/Z", 110, "e", True), ("slip", "Ort. kayma", 100, "e", True),
            ("note", "Not", 220, "w", False),
        ], height=4)
        self.chain_hint = ttk.Label(box, text="Henüz kapanmış işlem yok.", foreground="gray")
        self.chain_hint.pack(anchor="w", padx=6, pady=(0, 6))

        cols_wrap = ttk.Frame(inner)
        cols_wrap.pack(fill="x")
        left = self._section(cols_wrap, "Çıkış nedenleri")
        left.pack(side="left", fill="both", expand=True, padx=(8, 4))
        self.tree_exit = self._make_tree(left, [
            ("reason", "Neden", 200, "w", False), ("n", "İşlem", 70, "e", True), ("pnl", "K/Z", 100, "e", True),
        ], height=5)

        right = self._section(cols_wrap, "Atlanan işlemler (risk filtreleri)")
        right.pack(side="left", fill="both", expand=True, padx=(4, 8))
        self.tree_skip = self._make_tree(right, [
            ("reason", "Neden", 220, "w", False), ("n", "Sayı", 70, "e", True),
        ], height=5)

    def _refresh_report(self, store: Store, cfg):
        d = report_data(store, cfg)
        v = d["verdict"]
        if not v["enough"]:
            self.verdict_var.set(f"⏳ Henüz erken: {v['closed_n']}/{v['need']} kapanmış işlem. Anlamlı bir sonuç "
                                  "için daha fazla işlem gerekiyor - şimdilik sonuca bakıp gerçek paraya geçmeyin.")
            self.verdict_lbl.config(foreground="")
        else:
            pnl = v["pnl"]
            icon = "✅" if pnl > 0 else "⚠️" if pnl < 0 else "➖"
            self.verdict_var.set(f"{icon} {v['closed_n']} kapanmış işlemde toplam gerçekleşen kâr/zarar: "
                                  f"${pnl:,.2f}. Küçük tutarla gerçek paraya geçmeden önce tutarlılığı gözlemleyin.")
            self.verdict_lbl.config(foreground=PNL_TAGS[_pnl_tag(pnl)])

        rows = [((r["trader"], r["n"], f"{r['win_pct']:.0f}%", f"${r['pnl']:,.2f}", f"{r['pnl_pct']:+.1f}%",
                 f"{r['slip']:.1f}%", f"{r['lat']:.1f}s", f"{r['pf']:.2f}" if r["pf"] is not None else "-"),
                _pnl_tag(r["pnl"])) for r in d["by_trader"]]
        self._fill(self.tree_trader, rows)
        self.trader_hint.pack_forget() if rows else self.trader_hint.pack(anchor="w", padx=6, pady=(0, 6))

        chain_rows = [((r["chain"], r["n"], f"${r['pnl']:,.2f}", f"{r['slip']:.1f}%",
                       "fiyatlar tahmini (DexScreener)" if r["estimated"] else "gerçek quote (Jupiter)"),
                      _pnl_tag(r["pnl"])) for r in d["by_chain"]]
        self._fill(self.tree_chain, chain_rows)
        self.chain_hint.pack_forget() if chain_rows else self.chain_hint.pack(anchor="w", padx=6, pady=(0, 6))

        self._fill(self.tree_exit, [((label(r["reason"]), r["n"], f"${r['pnl']:,.2f}"), _pnl_tag(r["pnl"]))
                                    for r in d["exits"]])
        self._fill(self.tree_skip, [(label(r["reason"]), r["n"]) for r in d["skips"]])

    # -------------------------------------------------------------- Pozisyonlar sayfası
    def _positions_tab(self, parent):
        f = parent
        cols = [
            ("chain", "Zincir", 90, "w", False), ("symbol", "Token", 110, "w", False),
            ("trader", "Trader", 120, "w", False), ("cost", "Maliyet", 80, "e", True),
            ("value", "Güncel değer", 100, "e", True), ("pnl", "Getiri", 90, "e", True),
            ("held", "Süre", 70, "e", True), ("status", "Durum", 220, "w", False),
        ]
        self.tree = ttk.Treeview(f, columns=[c[0] for c in cols], show="headings", selectmode="browse", height=10)
        for cid, head, width, anchor, numeric in cols:
            self.tree.heading(cid, text=head, command=lambda c=cid, n=numeric: self._sort(self.tree, c, n))
            self.tree.column(cid, width=width, anchor=anchor)
        self.tree.tag_configure("pos", foreground=PNL_TAGS["pos"])
        self.tree.tag_configure("neg", foreground=PNL_TAGS["neg"])
        self.tree.tag_configure("warn", foreground="#b08800")
        # Düğme çubuğu EN ÜSTTE: pencere kısa olsa/tam sığmasa bile her zaman görünsün
        # (alta konursa uzun bir tablo veya küçük pencerede ekranın dışında kalabiliyordu).
        bar = ttk.Frame(f)
        bar.pack(side="top", fill="x", pady=(0, 6))
        ttk.Button(bar, text="Seçili pozisyonu kapat (manuel)", command=self.manual_close).pack(side="left", padx=6)
        ttk.Label(bar, text="Bot çalışırken en geç ~20 sn içinde güncel fiyattan kapatılır. Sütun başlığına tıklayarak sıralayabilirsiniz.",
                  foreground="gray").pack(side="left", padx=6)
        sb = ttk.Scrollbar(f, command=self.tree.yview)
        self.tree.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)

    def manual_close(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Manuel kapat", "Önce listeden bir pozisyon seçin.")
            return
        if not (self.runner and self.runner.running):
            messagebox.showinfo("Manuel kapat", "Bot çalışmıyor. Pozisyonu kapatmak için güncel fiyat gerekir; önce Başlat'a basın.")
            return
        pid = int(sel[0])
        try:
            self.reader.update(pid, exit_requested="manual")
            self.q.put(("log", f"Pozisyon #{pid} için manuel kapatma istendi"))
        except Exception as e:  # noqa: BLE001
            messagebox.showwarning("Manuel kapat", f"İstek gönderilemedi: {e}")

    @staticmethod
    def _held_str(opened_ts: float) -> str:
        h = (time.time() - opened_ts) / 3600
        return f"{h * 60:.0f}dk" if h < 1 else f"{h:.1f}sa"

    def _refresh_positions(self, store: Store):
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for p in store.open_positions():
            value = (p["last_mark_usd"] if p["last_mark_usd"] is not None else p["cost_usd"]) + (p["realized_usd"] or 0)
            pct = (value / p["cost_usd"] - 1) * 100 if p["cost_usd"] else 0.0
            status = "🎯 ana para alındı, kalan tutuluyor" if p["initial_taken"] else "açık"
            tag = _pnl_tag(pct)
            if p["fail_count"]:
                status = "⚠ satılamıyor, tekrar deneniyor"
                tag = "warn"
            if p["exit_requested"]:
                status = "kapanıyor..."
            arrow = "▲" if pct > 0 else "▼" if pct < 0 else "•"
            self.tree.insert("", "end", iid=str(p["id"]), tags=(tag,), values=(
                p["chain"], p["symbol"] or p["mint"][:8], p["trader"], f"${p['cost_usd']:.2f}",
                f"${value:.2f}", f"{arrow} {pct:+.1f}%", self._held_str(p["opened_ts"]), status))
        keep = [i for i in sel if self.tree.exists(i)]
        if keep:
            self.tree.selection_set(keep)

    def _log_page(self, parent):
        bar = ttk.Frame(parent)
        bar.pack(side="top", fill="x", pady=(0, 6))
        self.btn_check = ttk.Button(bar, text="Kaçırılan işlemleri şimdi kontrol et", command=self.check_missed_now)
        self.btn_check.pack(side="left", padx=6)
        ttk.Label(bar, text="fomoapi.io'nun bir trader'ın işlemlerini bilip bilmediğini ve canlı akışa düşüp "
                            "düşmediğini sorar (trader başına 250 kredi).", foreground="gray").pack(side="left", padx=6)
        return self._text(parent)

    def check_missed_now(self):
        try:
            cfg = self._cfg()
        except ValueError as e:
            messagebox.showwarning("Hatalı ayar", str(e))
            return
        if not cfg.api_key:
            messagebox.showwarning("Kaçırılan işlem kontrolü", "Önce API anahtarını girin.")
            return
        handles = list(dict.fromkeys(cfg.fomo.traders))
        ans = simpledialog.askstring(
            "Kaçırılan işlem kontrolü",
            "Hangi trader kontrol edilsin? (ör. ornek_trader)\n\n"
            f"Boş bırakırsanız listedeki {len(handles)} trader'ın hepsi kontrol edilir "
            f"({len(handles) * 250} kredi).", parent=self)
        if ans is None:
            return
        targets = [ans.strip().lstrip("@")] if ans.strip() else handles
        if not targets:
            messagebox.showwarning("Kaçırılan işlem kontrolü", "Kontrol edilecek trader yok.")
            return
        self.btn_check.config(state="disabled")
        self.q.put(("log", f"Kapsam kontrolü başlatıldı: {', '.join(targets)} ({len(targets) * 250} kredi)"))

        def work():
            import asyncio

            from bot.coverage import MissedTradeChecker
            try:
                checker = MissedTradeChecker(cfg, Store(str(DB)))

                async def go():
                    return [await checker.check_handle(h) for h in targets]

                text = "\n\n".join(r["message"] for r in asyncio.run(go()))
            except Exception as e:  # noqa: BLE001
                text = f"Kontrol başarısız: {e}"
            self.q.put(("popup", text))
            self.q.put(("enable_check", None))

        threading.Thread(target=work, name="coverage-check", daemon=True).start()

    def _text(self, parent):
        t = tk.Text(parent, font=("Consolas", 10), wrap="none", state="disabled")
        sb = ttk.Scrollbar(parent, command=t.yview)
        t.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        return t

    # ------------------------------------------------------------------ settings
    def _load_settings(self, saved: dict | None = None):
        data = dict(DEFAULTS)
        if saved is None:
            try:
                saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                saved = {}
        data.update(saved)
        if str(data.get("report_hours")) in ("6", "6.0"):  # eski sürümün varsayılanı -> yeni varsayılan
            data["report_hours"] = "2 saat"
        for k, v in data.items():
            if k in self.vars:
                self.vars[k].set(str(v))
        on = {c.strip() for c in str(data.get("chains", "")).split(",")}
        for key, var in self.chain_vars.items():
            var.set(key in on)
        self.follow_var.set(str(data.get("moonbag_follow", "1")) not in ("0", "False", ""))
        self.partial_var.set(str(data.get("partial_follow", "1")) not in ("0", "False", ""))
        self.one_token_var.set(str(data.get("one_per_token", "1")) not in ("0", "False", ""))
        self.tg_enabled_var.set(str(data.get("telegram_enabled", "0")) not in ("0", "False", ""))
        self.fun_var.set(str(data.get("fun_enabled", "1")) not in ("0", "False", ""))
        for box, key in ((self.win_text, "win_messages"), (self.loss_text, "loss_messages")):
            box.delete("1.0", "end")
            box.insert("1.0", str(data.get(key, "")))
        self.onchain_var.set(str(data.get("onchain_enabled", "1")) not in ("0", "False", ""))
        inv = {m: label for label, m in MODES.items()}
        self.mode_var.set(inv.get(data.get("size_mode"), "Sabit tutar"))
        self._mode_changed()
        if sv_ttk:
            theme = str(data.get("theme", "dark"))
            self.theme_var.set(theme)
            sv_ttk.set_theme(theme)

    def _mode_changed(self):
        ratio = MODES.get(self.mode_var.get(), "fixed") == "ratio"
        for k, e in self.size_entries.items():
            on = (k in ("size_divisor", "max_position_usd")) if ratio else (k == "position_size_usd")
            if k == "min_position_usd":
                on = True
            e.config(state="normal" if on else "disabled")
        try:
            if ratio:
                x = float(self.vars["size_divisor"].get().replace(",", "."))
                self.size_hint.set(f"Örnek: trader $2000'lık alım yaparsa siz ${2000 / x:,.2f} ile girersiniz (sınırlar dahilinde).")
            else:
                self.size_hint.set(f"Trader ne kadar alırsa alsın her seferinde ${float(self.vars['position_size_usd'].get().replace(',', '.')):,.2f} ile girersiniz.")
        except (ValueError, ZeroDivisionError):
            self.size_hint.set("")

    def _save_settings(self):
        try:
            data = {k: v.get() for k, v in self.vars.items()}
            data["size_mode"] = MODES.get(self.mode_var.get(), "fixed")
            data["chains"] = ",".join(k for k, v in self.chain_vars.items() if v.get())
            data["moonbag_follow"] = "1" if self.follow_var.get() else "0"
            data["partial_follow"] = "1" if self.partial_var.get() else "0"
            data["one_per_token"] = "1" if self.one_token_var.get() else "0"
            data["telegram_enabled"] = "1" if self.tg_enabled_var.get() else "0"
            data["fun_enabled"] = "1" if self.fun_var.get() else "0"
            data["win_messages"] = self.win_text.get("1.0", "end").strip()
            data["loss_messages"] = self.loss_text.get("1.0", "end").strip()
            data["onchain_enabled"] = "1" if self.onchain_var.get() else "0"
            if sv_ttk:
                data["theme"] = self.theme_var.get()
            # Önce geçici dosyaya yazıp değiştir: yarım yazılmış ayar dosyası hiçbir zaman okunmasın
            tmp = SETTINGS.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, SETTINGS)
            self._settings_mtime = mtime(SETTINGS)  # kendi yazdığımız değişiklik dışarıdan gelmiş sayılmasın
        except OSError as e:
            self.q.put(("log", f"Ayarlar kaydedilemedi: {e}"))

    def _cfg(self):
        v = {k: x.get().strip() for k, x in self.vars.items()}

        def num(k, kind=float):
            try:
                return kind(v[k].replace(",", "."))
            except ValueError:
                field_label = {**dict(FIELDS), **SIZE_LABELS}[k]
                raise ValueError(f"'{field_label}' geçerli bir sayı olmalı.") from None

        chains = [k for k, v in self.chain_vars.items() if v.get()]
        if not chains:
            raise ValueError("En az bir zincir seçin.")
        divisor = num("size_divisor")
        if divisor <= 0:
            raise ValueError("Oran için X sıfırdan büyük olmalı (örn. 100 = 1/100).")
        return config_from_dict({
            "fomo": {"api_key": v["api_key"], "traders": v["traders"], "chains": chains},
            "sim": {"db_path": str(DB), "start_balance_usd": num("start_balance_usd"),
                    "position_size_usd": num("position_size_usd"), "extra_latency_sec": num("extra_latency_sec"),
                    "size_mode": MODES.get(self.mode_var.get(), "fixed"), "size_ratio": 1 / divisor,
                    "min_position_usd": num("min_position_usd"), "max_position_usd": num("max_position_usd")},
            "risk": {"stop_loss_pct": num("stop_loss_pct"), "take_profit_pct": num("take_profit_pct"),
                     "take_initial_multiple": num("take_initial_multiple"),
                     "moonbag_follow_trader_sell": self.follow_var.get(),
                     "follow_partial_sells": self.partial_var.get(),
                     "one_position_per_token": self.one_token_var.get(),
                     "daily_loss_limit_usd": num("daily_loss_limit_usd"),
                     "max_open_positions": num("max_open_positions", int),
                     "min_trader_usd": num("min_trader_usd"),
                     "max_entry_delay_sec": num("max_entry_delay_sec"),
                     "tp_ladder": self._ladder(v["tp_ladder"]),
                     "trail_drop_pct": num("trail_drop_pct"),
                     "stop_blacklist_hours": num("stop_blacklist_hours")},
            "notify": {"telegram_enabled": self.tg_enabled_var.get(), "telegram_token": v["telegram_token"],
                       "telegram_chat_id": v["telegram_chat_id"], "report_hours": self._report_hours(),
                       "fun_enabled": self.fun_var.get(),
                       "win_messages": split_lines(self.win_text.get("1.0", "end")),
                       "loss_messages": split_lines(self.loss_text.get("1.0", "end"))},
            "onchain": self._onchain_cfg(v),
            "pricing": {"rpc_url": v["solana_rpc"]} if v["solana_rpc"].startswith("http") else {},
        })

    def _onchain_cfg(self, v: dict) -> dict:
        oc = {"enabled": self.onchain_var.get()}
        if v["solana_rpc"].startswith("http"):
            oc["solana_http"] = v["solana_rpc"]
        rh = v.get("robinhood_rpc", "")
        if rh.startswith(("http", "ws")):
            # Alchemy aynı adresi hem https:// (sorgu) hem wss:// (anlık abonelik) olarak sunar
            http = rh.replace("wss://", "https://", 1).replace("ws://", "http://", 1)
            ws = rh.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
            rpcs = dict(OnchainCfg().evm_rpc)  # diğer zincirlerin varsayılanları korunsun
            rpcs["robinhood"] = http
            oc.update(evm_rpc=rpcs, evm_ws={"robinhood": ws})
        return oc

    # ------------------------------------------------------------------ actions
    def start(self, auto: bool = False):
        if self.runner and self.runner.running:
            return
        try:
            cfg = self._cfg()
            if not cfg.api_key:
                raise ValueError("API anahtarını girin.")
            if not cfg.fomo.traders:
                raise ValueError("En az bir trader handle'ı girin.")
        except ValueError as e:
            if auto:
                glog.info((f"Otomatik başlatılamadı: {e}"))
            else:
                messagebox.showwarning("Eksik bilgi", str(e))
            return
        self._save_settings()
        self._launch(cfg)
        write_state(running=True)
        glog.info((("Kaldığı yerden devam ediyor. " if auto else "Başladı. ")
                    + f"Takip: {', '.join(cfg.fomo.traders)} (simülasyon, gerçek işlem yok)"))
        self._show_page("sonuclar")

    def _launch(self, cfg):
        self.runner = Runner(cfg, status_cb=lambda m: self.q.put(("status", m)))
        self.runner.start()
        self._retry_at = None
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")

    def stop(self):
        write_state(running=False)  # elle durduruldu: yeniden açılışta otomatik başlamasın
        self._halt()

    def _halt(self):
        if self.runner:
            self.status.set("Durduruluyor...")
            self.update_idletasks()
            self.runner.stop()
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")

    # ------------------------------------------------------------------ canlı güncelleme
    def _check_settings_file(self):
        """settings.json dışarıdan (ör. elle ya da Claude tarafından) değiştiyse formu yenile ve çalışan bota uygula."""
        m = mtime(SETTINGS)
        if not m or m == self._settings_mtime:
            return
        try:
            saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - dosya yazılırken okunduysa bir sonraki turda tekrar dene
            return
        self._settings_mtime = m
        self._load_settings(saved)
        glog.info(("Ayarlar dosyası değişti - yeni ayarlar yüklendi"))
        if not (self.runner and self.runner.running):
            return
        try:
            new = self._cfg()
        except ValueError as e:
            glog.info((f"Yeni ayarlarda hata, uygulanmadı: {e}"))
            return
        old = self.runner.cfg
        changed = [f"{s}.{k}" if k else s for s, k in RESTART_KEYS
                   if (getattr(getattr(old, s), k) if k else getattr(old, s))
                   != (getattr(getattr(new, s), k) if k else getattr(new, s))]
        if changed:  # bağlantı ayarları: botu kendisi yeniden kurar (pozisyonlar veritabanında, kaybolmaz)
            glog.info((f"Bağlantı ayarı değişti ({', '.join(changed)}) - bot kendiliğinden yeniden başlatılıyor"))
            self._halt()
            self._launch(new)
            return
        for section in ("sim", "risk", "monitor", "notify"):  # aynı nesneler motor tarafından her işlemde okunur
            src, dst = getattr(new, section), getattr(old, section)
            for f in dataclasses.fields(src):
                setattr(dst, f.name, getattr(src, f.name))
        self.runner.update_traders(new.fomo.traders)
        glog.info(("Yeni ayarlar çalışan bota uygulandı (yeniden başlatma gerekmedi)"))

    def _check_code(self):
        """Program dosyaları güncellendiyse: önce yeni kodu dene, sağlamsa programı yeniden aç (bot kaldığı yerden
        devam eder). Hatalıysa eski kodla çalışmaya devam edilir."""
        sig = code_signature()
        if sig == self._code_sig or getattr(sys, "frozen", False):
            return
        self._code_sig = sig
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            r = subprocess.run([sys.executable, "-c", "import gui"], cwd=str(APP), capture_output=True, text=True,
                               timeout=60, creationflags=flags)
        except Exception as e:  # noqa: BLE001
            glog.info((f"Güncelleme denenemedi: {e}"))
            return
        if r.returncode != 0:
            err = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
            glog.info(("GÜNCELLEME HATALI, eski kodla devam ediliyor: " + " | ".join(err)))
            return
        glog.info(("Program güncellendi - yeniden açılıyor (bot kaldığı yerden devam edecek)"))
        if self.runner and self.runner.running:
            write_state(running=True)
            self._halt()
        self._save_settings()
        subprocess.Popen([sys.executable, str(APP / "gui.py")], cwd=str(APP), creationflags=flags)
        self.destroy()

    def _auto_recover(self):
        """Bot bir hatayla durduysa ve elle durdurulmadıysa 30 sn sonra kendiliğinden yeniden başlat."""
        if not (self.runner and not self.runner.running and self.runner.error and read_state().get("running")):
            return
        now = time.time()
        if self._retry_at is None:
            self._retry_at = now + 30
            glog.info((f"Bot hatayla durdu ({self.runner.error}); 30 sn sonra kendiliğinden yeniden başlatılacak"))
        elif now >= self._retry_at:
            try:
                self._launch(self._cfg())
                glog.info(("Bot yeniden başlatıldı"))
            except Exception as e:  # noqa: BLE001
                self._retry_at = now + 60
                glog.info((f"Yeniden başlatılamadı: {e}"))

    def reset(self):
        if self.runner and self.runner.running:
            messagebox.showinfo("Sıfırla", "Önce botu durdurun.")
            return
        if not messagebox.askyesno("Sıfırla", "Tüm simülasyon geçmişi (işlemler, sonuçlar) silinecek. Emin misiniz?"):
            return
        self.reader = None
        self.tree.delete(*self.tree.get_children())
        for suffix in ("", "-wal", "-shm"):
            try:
                Path(str(DB) + suffix).unlink()
            except FileNotFoundError:
                pass
        for t in (self.tree_trader, self.tree_chain, self.tree_exit, self.tree_skip):
            t.delete(*t.get_children())
        self.verdict_var.set("Geçmiş silindi. Bot yeniden başlayınca sonuçlar burada birikecek.")
        self.verdict_lbl.config(foreground="")
        self.status.set("Hazır")

    def _on_close(self):
        if self.runner and self.runner.running:
            if not messagebox.askyesno("Çıkış", "Bot çalışıyor. Durdurup çıkılsın mı?"):
                return
            self.runner.stop()
        self._save_settings()
        self.destroy()

    # ------------------------------------------------------------------ periodic
    def _tick(self):
        try:
            self._check_code()
            if not self.winfo_exists():
                return
        except tk.TclError:  # pencere yeni sürüme devredildi
            return
        try:
            self._check_settings_file()
            self._auto_recover()
        except Exception as e:  # noqa: BLE001 - canlı güncelleme hatası programı düşürmesin
            glog.info(f"Canlı güncelleme hatası: {e}")
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "status":
                    self.status.set(payload)
                elif kind == "popup":
                    messagebox.showinfo("Kaçırılan işlem kontrolü", payload)
                elif kind == "enable_check":
                    self.btn_check.config(state="normal")
                elif kind == "popup_report":
                    self.btn_report.config(state="normal")
                    messagebox.showinfo("Durum raporu", payload)
                else:
                    self._append_log(payload)
        except queue.Empty:
            pass

        running = bool(self.runner and self.runner.running)
        if self.runner and not running and self.btn_stop["state"] == "normal":
            self.btn_start.config(state="normal")
            self.btn_stop.config(state="disabled")
            if self.runner.error:
                self.status.set(f"Hata: {self.runner.error}")
        if running:
            r = self.runner
            last = time.strftime("%H:%M:%S", time.localtime(r.last_alert_ts)) if r.last_alert_ts else "-"
            self.counts.set(f"Akıştaki mesaj: {r.alerts_seen} | Takip edilenlerden: {r.followed_seen} | "
                            f"Zincirden: {r.onchain_seen} | Son: {last}")

        if DB.exists():
            try:
                if self.reader is None:
                    self.reader = Store(str(DB))
                cfg = self._cfg()
                self._refresh_report(self.reader, cfg)
                self._refresh_positions(self.reader)
                self._refresh_balance(self.reader)
            except Exception:  # noqa: BLE001 - form yarım/db kilitli olabilir, sonra tekrar denenir
                pass
        self.after(2000, self._tick)

    def _append_log(self, line: str):
        self.txt_log.config(state="normal")
        self.txt_log.insert("end", line + "\n")
        if int(self.txt_log.index("end-1c").split(".")[0]) > 1500:
            self.txt_log.delete("1.0", "300.0")
        self.txt_log.see("end")
        self.txt_log.config(state="disabled")


if __name__ == "__main__":
    App().mainloop()
