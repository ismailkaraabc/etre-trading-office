"""Etre gözetmeni: çekirdeği (etre.app) ayakta tutar; kod değişince önce dener, sağlamsa yeniden başlatır.

- Tek kopya: 127.0.0.1:8791 portu kilit.  - Çıkış kodu 3 = ayar değişti, hemen yeniden başlat.
- etre/**/*.py değişince `python -c "import etre.app"` ile denenir; hata varsa eski kodla devam (log'a yazar).
- Motor bekçisi: alım-satım motorunun gözetmeni (fomokiller/supervisor.py, 8766 kilidi) çalışmıyorsa her 60 sn'de bir
  başlatır (Etre ana program; motor onun altında sürer). data/motor_durdur.txt varsa başlatmaz (bakım anahtarı).
Canlı sistemin koduna / ayarına / veritabanına dokunmaz; ayrı süreç, ayrı port.
"""
from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
import sys
import time
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = ROOT / "etre"
DATA = ROOT / "data"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PY = Path(sys.executable)
PYW = PY.with_name("pythonw.exe") if PY.with_name("pythonw.exe").exists() else PY
PY_CONSOLE = PY.with_name("python.exe") if PY.with_name("python.exe").exists() else PY
LOCK_PORT = 8791
FOMO = ROOT.parent / "fomokiller"
MOTOR_LOCK = 8766
MOTOR_DURDUR = DATA / "motor_durdur.txt"
BREAKAWAY = 0x01000000

DATA.mkdir(parents=True, exist_ok=True)
log = logging.getLogger("gozetmen")
log.setLevel(logging.INFO)
_h = RotatingFileHandler(DATA / "gozetmen.log", maxBytes=1_000_000, backupCount=1, encoding="utf-8")
_h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
log.addHandler(_h)


def signature() -> tuple:
    return tuple(sorted((str(p.relative_to(ROOT)), p.stat().st_mtime) for p in PKG.rglob("*.py")))


def port() -> int:
    try:
        return int(json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))["web"]["port"])
    except Exception:  # noqa: BLE001
        return 8790


def graceful_stop(proc: subprocess.Popen):
    try:
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port()}/api/shutdown", method="POST"), timeout=5)
        proc.wait(timeout=30)
    except Exception:  # noqa: BLE001
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            proc.kill()


def code_ok() -> tuple[bool, str]:
    r = subprocess.run([str(PY_CONSOLE), "-X", "utf8", "-c", "import etre.app"], cwd=str(ROOT), capture_output=True,
                       text=True, timeout=90, creationflags=FLAGS)
    return r.returncode == 0, (r.stderr or r.stdout or "").strip()[-600:]


def motor_sagla():
    """fomokiller gözetmeni çalışmıyorsa (8766 bağlanabiliyorsa) başlat."""
    if MOTOR_DURDUR.exists() or not (FOMO / "supervisor.py").exists():
        return
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", MOTOR_LOCK))
    except OSError:
        return
    finally:
        s.close()
    try:
        subprocess.Popen([str(PYW), str(FOMO / "supervisor.py")], cwd=str(FOMO), creationflags=FLAGS | BREAKAWAY, close_fds=True)
    except OSError:
        subprocess.Popen([str(PYW), str(FOMO / "supervisor.py")], cwd=str(FOMO), creationflags=FLAGS, close_fds=True)
    log.warning("MOTOR çalışmıyordu - fomokiller gözetmeni başlatıldı")


def main():
    lock = socket.socket()
    try:
        lock.bind(("127.0.0.1", LOCK_PORT))
    except OSError:
        return
    log.info("gözetmen başladı (pid %s)", os.getpid())
    sig = signature()
    proc = None
    fails = 0
    motor_t = 0.0
    while True:
        if time.time() - motor_t >= 60:
            motor_t = time.time()
            try:
                motor_sagla()
            except Exception:  # noqa: BLE001
                log.exception("motor bekçisi")
        if proc is None:
            proc = subprocess.Popen([str(PYW), "-X", "utf8", "-m", "etre.app"], cwd=str(ROOT), creationflags=FLAGS)
            started = time.time()
            log.info("çekirdek başlatıldı (pid %s)", proc.pid)
        time.sleep(2)
        code = proc.poll()
        if code is not None:
            if code == 3:
                log.info("çekirdek yeniden başlatma istedi (ayar değişikliği)")
                proc, fails = None, 0
                continue
            fails = fails + 1 if time.time() - started < 60 else 1
            wait = min(120, 10 * fails)
            log.warning("çekirdek durdu (kod %s), %s sn sonra yeniden başlatılacak", code, wait)
            time.sleep(wait)
            proc = None
            continue
        new = signature()
        if new != sig:
            time.sleep(1.5)
            sig = signature()
            ok, out = code_ok()
            if not ok:
                log.warning("GÜNCELLEME HATALI, eski kodla devam ediliyor:\n%s", out)
                continue
            log.info("kod güncellendi - çekirdek yeniden başlatılıyor")
            graceful_stop(proc)
            proc = None


if __name__ == "__main__":
    main()
