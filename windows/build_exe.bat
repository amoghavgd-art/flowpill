@echo off
cd /d "%~dp0"
if not exist ".venv" (
    python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name FlowPill flowpill/main.py
echo.
echo Built executable: dist\FlowPill.exe
pause
