"""25 Eki: oncelik_ver ctypes düzeltmesi (GetCurrentProcess sözde tutamacı 64-bit HANDLE olarak geçmeli; c_int kırpınca
SetPriorityClass sessizce başarısız oldu, süreç 'Normal' kaldı) + kalite: kalıcı koşullar (helius/yedek/disk) günde bir yinelenir."""
from __future__ import annotations

import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent


def degistir(yol: Path, eski: str, yeni: str):
    m = yol.read_text(encoding="utf-8")
    if m.count(eski) != 1:
        sys.exit(f"{yol.name}: beklenen metin 1 kez bulunmalıydı, {m.count(eski)}:\n{eski[:200]}")
    yol.write_text(m.replace(eski, yeni), encoding="utf-8")
    print("tamam:", yol.name)


degistir(KOK / "etre2/motor.py",
         '        k = ctypes.windll.kernel32\n'
         '        if k.SetPriorityClass(k.GetCurrentProcess(), 0x00008000):\n'
         '            log.info("süreç önceliği: normal üstü")\n',
         '        k = ctypes.windll.kernel32\n'
         '        k.GetCurrentProcess.restype = ctypes.c_void_p\n'
         '        k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint]\n'
         '        if k.SetPriorityClass(k.GetCurrentProcess(), 0x00008000):\n'
         '            log.info("süreç önceliği: normal üstü")\n'
         '        else:\n'
         '            log.warning("süreç önceliği verilemedi (hata %d)", ctypes.get_last_error() or k.GetLastError())\n')
degistir(KOK / "etre2/kalite.py",
         '        tekrar = float(self.ayar("tekrar_dk")) * 60\n'
         '        yeni = [(a, t) for a, t in uy if now - self._son.get(a, 0) > tekrar]\n',
         '        tekrar = float(self.ayar("tekrar_dk")) * 60\n'
         '        # kalıcı koşullar (kota, yedek, disk) saatte bir değil günde bir hatırlatılır\n'
         '        yeni = [(a, t) for a, t in uy if now - self._son.get(a, 0) > (tekrar * 24 if a in UZUN else tekrar)]\n')
degistir(KOK / "etre2/kalite.py",
         'ESIK = {   # ayar kalite.* ile değişir\n',
         'UZUN = {"helius", "yedek", "disk"}   # kalıcı koşul: günde bir yinelenir\n'
         'ESIK = {   # ayar kalite.* ile değişir\n')
print("öncelik/kalite düzeltmesi tamam")
