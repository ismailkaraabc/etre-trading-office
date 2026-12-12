"""Gözetmen: çekirdeği (fomokiller.app) sürekli ayakta tutar.

- Çekirdek çökerse 10 sn sonra yeniden başlatır; çıkış kodu 3 ise ("bağlantı ayarı değişti") hemen başlatır.
- fomokiller/*.py dosyaları değişince yeni kodu önce ayrı bir süreçte içe aktarıp dener; sağlamsa çekirdeği
  yeniden başlatır, hatalıysa eski kodla devam eder ve log'a yazar. (web/ dosyaları anında geçerlidir.)
- Tek kopya: 127.0.0.1:8766 portunu kilit olarak tutar.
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
PKG = ROOT / "fomokiller"
DATA = ROOT / "data"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PY = Path(sys.executable)
PYW = PY.with_name("pythonw.exe") if PY.with_name("pythonw.exe").exists() else PY
PY_CONSOLE = PY.with_name("python.exe") if PY.with_name("python.exe").exists() else PY

DATA.mkdir(parents=True, exist_ok=True)
log = logging.getLogger("supervisor")
log.setLevel(logging.INFO)
_h = RotatingFileHandler(DATA / "supervisor.log", maxBytes=1_000_000, backupCount=1, encoding="utf-8")
_h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
log.addHandler(_h)


def signature() -> tuple:
    return tuple(sorted((str(p.relative_to(ROOT)), p.stat().st_mtime) for p in PKG.rglob("*.py")))


def port() -> int:
    try:
        return int(json.loads((ROOT / "settings.json").read_text(encoding="utf-8"))["web"]["port"])
    except Exception:  # noqa: BLE001
        return 8765


def graceful_stop(proc: subprocess.Popen):
    try:
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port()}/api/shutdown", method="POST"),
                               timeout=5)
        proc.wait(timeout=120)  # çekirdek yarım kalan gerçek işlemi 90 sn'ye kadar bekler; ondan önce öldürülmesin
    except Exception:  # noqa: BLE001
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            proc.kill()


def code_ok() -> tuple[bool, str]:
    r = subprocess.run([str(PY_CONSOLE), "-c", "import fomokiller.app"], cwd=str(ROOT), capture_output=True,
                       text=True, timeout=90, creationflags=FLAGS)
    return r.returncode == 0, (r.stderr or r.stdout or "").strip()[-600:]


def main():
    lock = socket.socket()
    try:
        lock.bind(("127.0.0.1", 8766))
    except OSError:
        return  # zaten çalışıyor
    log.info("gözetmen başladı (pid %s)", os.getpid())
    sig = signature()
    proc = None
    fails = 0
    while True:
        if proc is None:
            proc = subprocess.Popen([str(PYW), "-m", "fomokiller.app"], cwd=str(ROOT), creationflags=FLAGS)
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
            time.sleep(1.5)  # birden çok dosya kaydediliyorsa bitmesini bekle
            new = signature()
            sig = new
            ok, out = code_ok()
            if not ok:
                log.warning("GÜNCELLEME HATALI, eski kodla devam ediliyor:\n%s", out)
                continue
            log.info("kod güncellendi - çekirdek yeniden başlatılıyor")
            graceful_stop(proc)
            proc = None


if __name__ == "__main__":
    main()
