@echo off
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --name PocketPad ^
  --add-data "index.html;." --add-data "dashboard.html;." ^
  --collect-all vgamepad --collect-submodules qrcode ^
  server.py
echo.
echo Done. Your app is dist\PocketPad.exe
pause