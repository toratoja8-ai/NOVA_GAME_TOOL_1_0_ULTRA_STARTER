@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo       NOVA GAME TOOL 1.0 - ULTRA BUILD
echo ============================================
py -m pip install --upgrade pip
py -m pip install -r requirements.txt pyinstaller
py -m PyInstaller --noconfirm --clean --windowed --name "NOVA GAME TOOL" src\main.py
echo.
echo Build complete. Check the dist folder.
pause
