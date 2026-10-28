"""Masaüstü kısayolunun açtığı başlatıcı: bot çalışmıyorsa arka planda başlatır, paneli uygulama penceresinde açar.
Pencereyi kapatmak botu DURDURMAZ (bot arka planda çalışmaya devam eder; Telegram'dan /dur ile durdurulabilir).

Panel Edge'in "uygulama" penceresinde, kendine ait profille açılır (data/panel-profile): pencere boyutu ve konumu
hatırlanır, normal Edge sekmelerinize/oturumlarınıza karışmaz. Bot 45 sn içinde açılmazsa bir uyarı penceresi
çıkar ve kayıt dosyası gösterilir.
"""
import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
BREAKAWAY = 0x01000000  # CREATE_BREAKAWAY_FROM_JOB: başlatan program kapansa da bot yaşasın
PROFILE = ROOT / "data" / "panel-profile"


def port() -> int:
    try:
        return int(json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))["web"]["port"])
    except Exception:  # noqa: BLE001
        return 8765


def alive(url: str) -> bool:
    try:
        urllib.request.urlopen(url + "/api/ping", timeout=2)
        return True
    except Exception:  # noqa: BLE001
        return False


def message(text: str, title: str = "FomoKiller", icon: int = 0x30) -> int:
    try:
        return ctypes.windll.user32.MessageBoxW(None, text, title, icon | 0x40000)  # 0x40000 = en üstte
    except Exception:  # noqa: BLE001
        return 0


def start_bot():
    try:
        subprocess.Popen([sys.executable, str(ROOT / "supervisor.py")], cwd=str(ROOT),
                         creationflags=FLAGS | BREAKAWAY, close_fds=True)
    except OSError:  # iş nesnesi ayrılmaya izin vermiyorsa normal başlat
        subprocess.Popen([sys.executable, str(ROOT / "supervisor.py")], cwd=str(ROOT), creationflags=FLAGS,
                         close_fds=True)


def main():
    url = f"http://127.0.0.1:{port()}"
    if not alive(url):
        start_bot()
        for _ in range(90):
            time.sleep(0.5)
            if alive(url):
                break
        else:
            log = ROOT / "data" / "supervisor.log"
            if message("Bot 45 saniyede açılmadı.\n\nGenelde internet ya da bir ayar sorunudur; gözetmen tekrar "
                       "denemeye devam ediyor.\n\nKayıt dosyası açılsın mı?", icon=0x34) == 6 and log.exists():
                os.startfile(str(log))  # noqa: S606
            return
    for edge in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(edge):
            PROFILE.mkdir(parents=True, exist_ok=True)
            subprocess.Popen([edge, f"--app={url}", f"--user-data-dir={PROFILE}", "--window-size=1360,920",
                              "--no-first-run", "--no-default-browser-check"])
            return
    webbrowser.open(url)


if __name__ == "__main__":
    main()
