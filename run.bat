@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ==============================================================
echo   IPB Logbook Kampus Merdeka - Auto Filler v4.0
echo ==============================================================
echo.

:: 1. Cari Python 3.10+ (hindari nested block agar aman untuk path berkarakter khusus)
set "PY_CMD="
where py >nul 2>&1
if errorlevel 1 goto try_python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto python_found
)

:try_python
where python >nul 2>&1
if errorlevel 1 goto python_missing
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto python_found
)

:python_missing
echo [ERROR] Python 3.10+ tidak ditemukan di laptop ini!
echo.
echo Cara install cepat:
echo   1. Download Python di: https://www.python.org/downloads/
echo   2. SAAT INSTALL, WAJIB centang "Add python.exe to PATH"
echo   3. Setelah selesai, klik 2x file run.bat ini lagi.
echo.
pause
exit /b 1

:python_found
:: 2. Cek apakah .venv ada DAN sehat (punya python.exe + pip)
if not exist ".venv\Scripts\python.exe" goto create_venv
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if not errorlevel 1 goto check_deps

echo [!] Folder .venv terdeteksi tidak lengkap atau sempat terputus.
echo [*] Memperbaiki environment Python secara otomatis...
rmdir /s /q ".venv" >nul 2>&1

:create_venv
echo [*] Menyiapkan environment Python pertama kali, mohon tunggu...
%PY_CMD% -m venv ".venv"
if errorlevel 1 goto venv_failed

:check_deps
:: 3. Cek apakah selenium & colorama sudah terinstall
".venv\Scripts\python.exe" -c "import selenium, colorama" >nul 2>&1
if not errorlevel 1 goto run_app

echo [*] Menginstall library ringan: selenium dan colorama...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto install_failed

:run_app
echo [*] Menjalankan IPB Logbook Auto-Filler...
echo.
".venv\Scripts\python.exe" main.py %*
set "EXIT_CODE=%errorlevel%"
echo.
if not "%EXIT_CODE%"=="0" echo [!] Program berhenti dengan kode error %EXIT_CODE%. Cek pesan di atas.
pause
exit /b %EXIT_CODE%

:venv_failed
echo.
echo [ERROR] Gagal membuat virtual environment .venv!
echo         Coba hapus folder .venv secara manual lalu jalankan run.bat lagi.
echo.
pause
exit /b 1

:install_failed
echo.
echo [ERROR] Gagal menginstall library. Pastikan koneksi internet aktif lalu coba lagi.
echo.
pause
exit /b 1
