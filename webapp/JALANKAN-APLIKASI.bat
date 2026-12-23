@echo off
setlocal
rem Launcher satu klik: RusaAi + Verity + Zero-Cost Studio (web lokal, Rp0)
set "SCRIPT_DIR=%~dp0"
if exist "%SCRIPT_DIR%webapp\server.py" (
  set "ROOT=%SCRIPT_DIR%"
) else if exist "%SCRIPT_DIR%..\webapp\server.py" (
  set "ROOT=%SCRIPT_DIR%.."
) else (
  echo Folder webapp tidak ditemukan di dekat launcher ini.
  pause
  exit /b 1
)
cd /d "%ROOT%"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3.10+ tidak ditemukan. Pasang Python dari python.org lalu jalankan lagi.
  pause
  exit /b 1
)
echo Menjalankan aplikasi di http://127.0.0.1:8765/ (Ctrl+C untuk berhenti)
%PY% -m webapp %*
pause
