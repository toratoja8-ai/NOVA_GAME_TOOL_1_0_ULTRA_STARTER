@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo       NOVA GAME TOOL 1.2 - ULTRA BUILD
echo ============================================

where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python Launcher (py) was not found.
  echo Install Python 3.10+ and try again.
  pause
  exit /b 1
)

py -3 -m pip install --upgrade pip
if errorlevel 1 goto :failed

py -3 -m pip install -r requirements-build.txt
if errorlevel 1 goto :failed

py -3 -m compileall -q src
if errorlevel 1 goto :failed

py -3 -m PyInstaller --noconfirm --clean --windowed --onedir --name "NOVA GAME TOOL" --collect-all PySide6 --collect-all shiboken6 src\main.py
if errorlevel 1 goto :failed

powershell -NoProfile -Command "Compress-Archive -Path 'dist\NOVA GAME TOOL' -DestinationPath 'dist\NOVA-GAME-TOOL-1.2-WINDOWS-x64.zip' -Force"
if errorlevel 1 goto :failed

echo.
echo [SUCCESS] Build completed.
echo EXE: dist\NOVA GAME TOOL\NOVA GAME TOOL.exe
echo ZIP: dist\NOVA-GAME-TOOL-1.2-WINDOWS-x64.zip
pause
exit /b 0

:failed
echo.
echo [ERROR] Build failed. Read the error above.
pause
exit /b 1
