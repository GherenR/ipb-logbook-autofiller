@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

echo ==============================================================
echo   IPB Logbook Kampus Merdeka - Auto Filler v4.0 (Windows)
echo ==============================================================
echo.

:: Cari Python 3.10+
set "PY_CMD="
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if !errorlevel!==0 set "PY_CMD=py -3"
)

if "%PY_CMD%"=="" (
    where python >nul 2>&1
    if %errorlevel%==0 (
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if !errorlevel!==0 set "PY_CMD=python"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python 3.10+ tidak ditemukan di laptop ini!
    echo.
    echo Cara install cepat:
    echo   1. Download Python di: https://www.python.org/downloads/
    echo   2. SAAT INSTALL, WAJIB centang "Add Python to PATH"
    echo   3. Setelah selesai, klik 2x file run.bat ini lagi.
    echo.
    pause
    exit /b 1
)

:: Buat virtual environment sekali saja
if not exist ".venv\Scripts\python.exe" (
    echo [*] Menyiapkan environment Python pertama kali...
    %PY_CMD% -m venv .venv
    if !errorlevel! neq 0 (
        echo [ERROR] Gagal membuat virtual environment .venv
        pause
        exit /b 1
    )
)

:: Cek apakah selenium & colorama sudah terinstall
".venv\Scripts\python.exe" -c "import selenium, colorama" >nul 2>&1
if %errorlevel% neq 0 (
    echo [*] Menginstall library ringan (selenium ^& colorama)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if !errorlevel! neq 0 (
        echo [ERROR] Gagal menginstall library. Pastikan koneksi internet aktif.
        pause
        exit /b 1
    )
)

echo [*] Menjalankan IPB Logbook Auto-Filler...
echo.
".venv\Scripts\python.exe" main.py %*
set "EXIT_CODE=%errorlevel%"

echo.
if %EXIT_CODE% neq 0 (
    echo [!] Program berhenti dengan kode error %EXIT_CODE%. Cek pesan di atas.
)
pause
exit /b %EXIT_CODE%
