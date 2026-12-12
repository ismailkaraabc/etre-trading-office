@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Tek dosyalik FomoSim.exe uretir (dist\FomoSim.exe). Once baslat.bat'i bir kez calistirin.
if not exist ".venv\Scripts\python.exe" (
  echo Once baslat.bat dosyasini bir kez calistirin.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install --quiet pyinstaller
".venv\Scripts\pyinstaller.exe" --noconsole --onefile --name FomoSim --collect-submodules websockets gui.py
echo.
echo Bitti: dist\FomoSim.exe  (ayarlar ve veri exe'nin yanina kaydedilir)
echo Not: imzasiz exe'yi Windows SmartScreen/antivirus uyarabilir; baslat.bat her zaman calisir.
pause
