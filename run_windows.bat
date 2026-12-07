@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.11 -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Configure MySQL credentials and caretaker password in .env before first run.
echo Ensure database/schema.sql has been executed in MySQL.
echo.
python app.py
pause
