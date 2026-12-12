@echo off
chcp 65001 >nul
cd /d "%~dp0"
title FOMO Simulator

rem --- Gercek bir Python var mi? (Windows Store "python" kisayolu sayilmaz) ---
set PY=
py -3 --version >nul 2>nul && set PY=py -3
if defined PY goto have
python --version >nul 2>nul && set PY=python
if defined PY goto have

echo.
echo Python bulunamadi.
where winget >nul 2>nul
if errorlevel 1 goto manual
set /p ANS=Python simdi otomatik kurulsun mu? Windows'un resmi paket yoneticisi kullanilir. [E/H]:
if /i not "%ANS%"=="E" goto manual
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set PY="%LocalAppData%\Programs\Python\Python312\python.exe"
if defined PY goto have
if exist "%ProgramFiles%\Python312\python.exe" set PY="%ProgramFiles%\Python312\python.exe"
if defined PY goto have
echo.
echo Kurulum bitti ama Python bu pencerede bulunamadi.
echo Bu pencereyi kapatip baslat.bat dosyasini tekrar calistirin.
pause
exit /b 1

:manual
echo.
echo Python'u su adresten kurun: https://www.python.org/downloads/
echo Kurulumun ilk ekraninda "Add python.exe to PATH" kutusunu isaretleyin.
echo Sonra bu dosyayi tekrar calistirin.
pause
exit /b 1

:have
rem --- Ilk calistirmada ortami kur ---
if exist ".venv\Scripts\python.exe" goto run
echo Ilk kurulum yapiliyor, bir dakika surebilir...
%PY% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet httpx websockets pyyaml sv-ttk
if errorlevel 1 goto fail

:run
rem --- Mevcut kurulumlarda modern arayuz paketini sessizce tamamla (yoksa program yine calisir) ---
".venv\Scripts\python.exe" -m pip install --quiet sv-ttk >nul 2>nul
rem --- Uygulamayi konsolsuz ac ---
start "" ".venv\Scripts\pythonw.exe" gui.py
exit /b 0

:fail
echo.
echo Kurulum basarisiz oldu. Internet baglantinizi kontrol edip tekrar deneyin.
echo Hata devam ederse yukaridaki mesaji kopyalayip yazin.
rmdir /s /q .venv >nul 2>nul
pause
exit /b 1
