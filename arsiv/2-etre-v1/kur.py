"""Etre Ofis kurulumu (bilgisayar uygulaması olarak).

    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 kur.py            tam kurulum
    ..\\fomokiller\\.venv\\Scripts\\python.exe -X utf8 kur.py --simge    yalnız simge dosyalarını üret

Yapılanlar: simge (piksel müdür karakteri) -> simge/etre_ofis.ico + .png · masaüstü / Başlat menüsü / Başlangıç
kısayolları "Etre-Ofis" · eski FomoKiller kısayolları (masaüstü + Başlangıç) fomokiller/data/eski_kisayollar/ içine taşınır ·
açık FomoKiller panel penceresi (Edge --app) kapatılır · ofis gözetmeni yeni kodla yeniden başlatılır · uygulama açılır.
Alım-satım motoruna (fomokiller gözetmeni / çekirdeği) DOKUNULMAZ; çalışmaya devam eder.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOMO = ROOT.parent / "fomokiller"
VENV = FOMO / ".venv" / "Scripts"
PYW = VENV / "pythonw.exe"
SIMGE = ROOT / "simge"
ICO, PNG = SIMGE / "etre_ofis.ico", SIMGE / "etre_ofis.png"
ESKI = FOMO / "data" / "eski_kisayollar"
AD = "Etre Trading-Bot Office"


def ps(script: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    return (r.stdout or "").strip() + (("\n" + r.stderr.strip()) if r.stderr.strip() else "")


def _logo(size: int):
    """Etre işareti (ASUS tarzı): koyu kare üzerinde pahlı (45° kesik köşeli) geometrik E, gümüş."""
    from PIL import Image, ImageDraw
    S = 4
    im = Image.new("RGBA", (64 * S, 64 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 64 * S - 1, 64 * S - 1), radius=9 * S, fill=(20, 23, 31, 255))
    pts = [(0, 0), (49, 0), (56, 7), (56, 16), (16, 16), (16, 27), (46, 27), (46, 41), (16, 41), (16, 54), (56, 54), (56, 63), (49, 70), (0, 70)]
    sx, sy, ox, oy = 0.57, 0.657, 16, 9
    d.polygon([((ox + x * sx) * S, (oy + y * sy) * S) for x, y in pts], fill=(230, 232, 236, 255))
    return im.resize((size, size), Image.LANCZOS)


def simge_yap():
    """Uygulama simgesi = Etre logosu (altın para üzerinde E), 7 boyut; PNG tepsi için."""
    sys.path.insert(0, str(ROOT))
    SIMGE.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    ims = [_logo(s) for s in sizes]
    ims[-1].save(ICO, format="ICO", sizes=[(s, s) for s in sizes], append_images=ims[:-1])
    ims[-1].save(PNG)
    print(f"simge: {ICO.name} ({len(sizes)} boyut), {PNG.name} · logo")


def profil_yap():
    """Telegram profil görseli (640x640): koyu zemin, altın çerçeve, patron karakteri büyük, piksel ETRE yazısı."""
    sys.path.insert(0, str(ROOT))
    from PIL import Image, ImageDraw
    from etre import piksel3
    sp = piksel3.sprites()
    ch = sp["ch_patron_smoke"].convert("RGBA")
    im = Image.new("RGBA", (80, 80), (20, 26, 38, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 79, 79), radius=10, fill=(20, 26, 38, 255), outline=(217, 178, 74, 255), width=3)
    d.rectangle((6, 6, 73, 73), fill=(44, 42, 51, 255))
    for x in range(8, 72, 6):
        d.point((x, 60), (217, 178, 74, 255))
    im.alpha_composite(ch, (24, 12))
    tv = piksel3.Tuval(80, 80, "#00000000", sp)
    tv.im = im
    tv.text(12, 62, "ETRE", "#f1d27a", "#1b1a1f", 2)
    big = im.resize((640, 640), Image.NEAREST)
    big.convert("RGB").save(SIMGE / "telegram_profil.png")
    print("telegram profil:", SIMGE / "telegram_profil.png")


def kisayol(where: Path, name: str):
    lnk = where / f"{name}.lnk"
    script = f"""
$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}')
$s.TargetPath = '{PYW}'
$s.Arguments = '"{ROOT / "EtreOfis.pyw"}"'
$s.WorkingDirectory = '{ROOT}'
$s.IconLocation = '{ICO},0'
$s.Description = 'Etre Trading-Bot Office (Automated) - ana program'
$s.WindowStyle = 7
$s.Save()
'ok'
"""
    out = ps(script)
    print(f"kısayol: {lnk}  -> {out.splitlines()[-1] if out else '?'}")


def tasi(src: Path):
    if src.exists():
        ESKI.mkdir(parents=True, exist_ok=True)
        dst = ESKI / src.name
        if dst.exists():
            dst = ESKI / f"{src.stem}_{int(time.time())}{src.suffix}"
        shutil.move(str(src), str(dst))
        print(f"taşındı: {src} -> {dst}")


def fomo_pencere_kapat():
    out = ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'msedge.exe' -and $_.CommandLine -match '--app=http://127.0.0.1:8765' } "
             "| ForEach-Object { Stop-Process -Id $_.ProcessId -Force; 'kapatıldı pid ' + $_.ProcessId }")
    print("FomoKiller penceresi:", out or "açık değildi")


def ofis_yeniden_baslat():
    """Ofis gözetmeni (calistir.py) yeni kodla çalışsın: eski gözetmen + çekirdek kapatılır; uygulama yeniden başlatır."""
    out = ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'calistir\\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; $_.ProcessId }")
    print("eski gözetmen pid:", out.replace("\n", " ") or "yok")
    try:
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8790/api/shutdown", method="POST"), timeout=5)
    except Exception:  # noqa: BLE001
        pass
    for _ in range(40):
        try:
            urllib.request.urlopen("http://127.0.0.1:8790/api/ping", timeout=1)
            time.sleep(0.5)
        except Exception:  # noqa: BLE001
            break
    print("ofis çekirdeği kapandı")


def wmi_baslat(cmd: str, cwd: Path) -> str:
    """Bu süreçten bağımsız başlat (WMI), kapanmamıza bağlı kalmasın."""
    return ps(f"(Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{CommandLine='{cmd}'; CurrentDirectory='{cwd}'}}).ProcessId")


def uygulama_kapat():
    out = ps("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'EtreOfis[.]pyw' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; $_.ProcessId }")
    print("eski uygulama penceresi pid:", " ".join(out.split()) or "yok")


def uygulama_ac():
    print("ofis gözetmeni pid:", wmi_baslat(f'"{PYW}" "{ROOT / "calistir.py"}"', ROOT))
    time.sleep(2)
    print("uygulama başlatıldı pid:", wmi_baslat(f'"{PYW}" "{ROOT / "EtreOfis.pyw"}"', ROOT))


def main():
    simge_yap()
    profil_yap()
    if "--simge" in sys.argv:
        return
    desk = Path(os.path.join(os.environ["USERPROFILE"], "Desktop"))
    out = ps("[Environment]::GetFolderPath('Desktop'); [Environment]::GetFolderPath('Programs'); [Environment]::GetFolderPath('Startup')").splitlines()
    if len(out) >= 3:
        desk, programs, startup = (Path(x.strip()) for x in out[:3])
    else:
        programs = Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs"
        startup = programs / "Startup"
    # eski kısayollar
    for p in (desk / "Etre Ofis.lnk", desk / "Etre-Ofis.lnk", programs / "Etre-Ofis.lnk", startup / "Etre-Ofis.lnk"):
        if p.exists():
            p.unlink()
            print("silindi:", p)
    tasi(desk / "FomoKiller.lnk")
    tasi(startup / "FomoKiller.lnk")
    old = ROOT / "Etre.pyw"
    if old.exists():
        old.unlink()
        print("silindi:", old)
    # yeni kısayollar
    for where in (desk, programs, startup):
        kisayol(where, AD)
    fomo_pencere_kapat()
    uygulama_kapat()
    ofis_yeniden_baslat()
    uygulama_ac()
    print("bitti: motor (fomokiller) dokunulmadı, çalışmaya devam ediyor")


if __name__ == "__main__":
    main()
