@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Etre Ofis: canli sistemin sanal ortamini (fomokiller\.venv) kullanir; eksik paket (Pillow) kurulur, masaustu kisayolu olusur
set PYW=%~dp0..\fomokiller\.venv\Scripts\pythonw.exe
set PY=%~dp0..\fomokiller\.venv\Scripts\python.exe
if not exist "%PY%" (echo fomokiller\.venv bulunamadi: once fomokiller\kurulum.bat & pause & exit /b 1)
"%PY%" -m pip install --quiet -r requirements.txt
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Etre Ofis.lnk');$s.TargetPath='%PYW%';$s.Arguments='\"%~dp0Etre.pyw\"';$s.WorkingDirectory='%~dp0';$s.Save()"
echo Kurulum tamam. Masaustundeki "Etre Ofis" simgesine cift tiklayin.
pause
