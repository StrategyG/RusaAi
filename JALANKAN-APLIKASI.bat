@echo off
setlocal
rem Launcher satu klik RusaAi: cek Python, uji cepat, lalu server LAN untuk HP.
rem Pilihan: JALANKAN-APLIKASI.bat --tanpa-uji | --lokal-saja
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
  echo Python 3.10+ tidak ditemukan. Pasang Python dari python.org, centang Add to PATH, lalu jalankan lagi.
  pause
  exit /b 1
)
%PY% -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
  echo Python terlalu lama. RusaAi butuh Python 3.10 atau lebih baru:
  %PY% --version
  pause
  exit /b 1
)
if /i "%~1"=="--tanpa-uji" goto jalan
echo [1/2] Uji cepat PC ini, laporan disimpan ke laporan-uji.json ...
%PY% scripts\uji_pc_hp.py --cepat --laporan laporan-uji.json
set "UJI=%ERRORLEVEL%"
if "%UJI%"=="1" (
  echo UJI GAGAL terhadap ambang tertulis. Kirim file laporan-uji.json dan tangkapan layar jendela ini, JANGAN kirim kata sandi atau kode akses apa pun.
  pause
  exit /b 1
)
echo Pemeriksaan awal selesai ^(vonis lengkap NOT_VERIFIED sampai uji penuh + checklist HP fisik^). Isi LAPORAN-HASIL-UJI.txt lalu kirim bersama laporan-uji.json.
:jalan
if /i "%~1"=="--lokal-saja" (
  echo [2/2] Server lokal saja: http://127.0.0.1:8765/  ^(Ctrl+C untuk berhenti^)
  %PY% -m webapp
) else (
  echo [2/2] Server LAN. Di PC buka http://127.0.0.1:8765/
  echo Untuk HP: buka URL bertanda "HP (Wi-Fi sama)" yang tercetak di bawah ini, sekali saja, di browser HP.
  echo Jangan bagikan URL HP itu ke siapa pun. Ctrl+C untuk berhenti.
  %PY% -m webapp --lan
)
pause
