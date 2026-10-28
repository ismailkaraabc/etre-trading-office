@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem FomoKiller kurulumu: Python ortami + paketler + masaustu kisayolu (bir kez calistirmak yeterli)
set PY=
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set PY="%LocalAppData%\Programs\Python\Python312\python.exe"
if not defined PY (py -3 --version >nul 2>nul && set PY=py -3)
if not defined PY (echo Python bulunamadi: https://www.python.org/downloads/ & pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt || (echo Paket kurulumu basarisiz & pause & exit /b 1)
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\FomoKiller.lnk');$s.TargetPath='%~dp0.venv\Scripts\pythonw.exe';$s.Arguments='\"%~dp0FomoKiller.pyw\"';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0fomokiller.ico';$s.Save()"
echo Kurulum tamam. Masaustundeki FomoKiller simgesine cift tiklayin.
pause
