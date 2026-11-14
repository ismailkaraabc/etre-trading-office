"""Kurulum ve geçiş araçları (EtreV2 klasöründen: .venv\\Scripts\\python.exe kur.py <komut>)

  kisayol     Masaüstü, Başlat menüsü ve Başlangıç kısayolları (oturum açılınca kendiliğinden başlar)
  v1_kapat    Etre v1'i tamamen durdurur: süreçler kapatılır, otomatik açılış kısayolları arşive taşınır,
              v1 gözetmenleri bir daha başlatmasın diye bakım dosyaları bırakılır (v1 dosyalarına başka dokunulmaz)
  baslat      Uygulamayı açar
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent
FOMBOT = KOK.parent
AD = "ETRE v2 · Trading Office"
YOK = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _ps(komut: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", komut], capture_output=True,
                       text=True, creationflags=YOK)
    return (r.stdout or "") + (r.stderr or "")


def _klasorler() -> dict[str, Path]:
    app = Path(os.environ["APPDATA"])
    return {"masaustu": Path(os.environ["USERPROFILE"]) / "Desktop", "baslat": app / "Microsoft/Windows/Start Menu/Programs",
            "baslangic": app / "Microsoft/Windows/Start Menu/Programs/Startup"}


def kisayol():
    hedef = KOK / ".venv" / "Scripts" / "pythonw.exe"
    arg = str(KOK / "EtreV2.pyw")
    ikon = KOK / "simge.ico"
    for ad, k in _klasorler().items():
        k.mkdir(parents=True, exist_ok=True)
        lnk = k / f"{AD.replace(' · ', ' - ')}.lnk"
        _ps(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');$s.TargetPath='{hedef}';"
            f"$s.Arguments='\"{arg}\"';$s.WorkingDirectory='{KOK}';$s.IconLocation='{ikon}';"
            f"$s.Description='{AD}';$s.Save()")
        print("kısayol:", lnk)


def v1_kapat():
    """v1'i durdur: bakım dosyaları -> süreçleri kapat -> kısayolları arşive taşı."""
    # 12 Kas: v1 klasörleri (fomokiller, EtreV1_Arsiv) silindi; yalnız hâlâ duran v1 klasörüne bakım dosyası yazılır
    arsiv = FOMBOT / "EtreV1_Arsiv" / "kisayollar"
    for v1 in ("etre", "fomokiller"):
        if (FOMBOT / v1 / "data").is_dir():
            (FOMBOT / v1 / "data" / "motor_durdur.txt").write_text("v2'ye geçildi (19 Ekim 2026)", encoding="utf-8")
    for k in _klasorler().values():
        for lnk in list(k.glob("*.lnk")):
            n = lnk.name.lower()
            if ("etre" in n and "v2" not in n) or "fomokiller" in n:
                arsiv.mkdir(parents=True, exist_ok=True)
                shutil.move(str(lnk), str(arsiv / f"{k.name}_{lnk.name}"))
                print("taşındı:", lnk)
    desen = ["FomBot\\fomokiller\\supervisor.py", "FomBot\\etre\\calistir.py", "FomBot\\etre\\EtreOfis.pyw",
             "-m fomokiller.app", "-m etre.app"]
    for tur in range(3):
        cikti = _ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'python' } | "
                    "ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }")
        bulunan = []
        for satir in cikti.splitlines():
            if "|" not in satir:
                continue
            pid, cmd = satir.split("|", 1)
            if "EtreV2" in cmd:
                continue
            if any(d.lower() in cmd.lower() for d in desen):
                bulunan.append(pid.strip())
        if not bulunan:
            break
        for pid in bulunan:
            subprocess.run(["taskkill", "/PID", pid, "/F", "/T"], capture_output=True, creationflags=YOK)
            print("durduruldu: pid", pid)
        time.sleep(3)
    print("v1 durduruldu")


def baslat():
    subprocess.Popen([str(KOK / ".venv/Scripts/pythonw.exe"), str(KOK / "EtreV2.pyw")], cwd=str(KOK),
                     creationflags=YOK | getattr(subprocess, "DETACHED_PROCESS", 0))


if __name__ == "__main__":
    komut = sys.argv[1] if len(sys.argv) > 1 else "kisayol"
    {"kisayol": kisayol, "v1_kapat": v1_kapat, "baslat": baslat}[komut]()
