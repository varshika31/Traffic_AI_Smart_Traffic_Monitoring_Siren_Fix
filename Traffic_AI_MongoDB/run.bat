@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Virtual environment missing. Run setup.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate
if not exist .env (
  echo .env file missing. Copy .env.example to .env and configure MongoDB.
  pause
  exit /b 1
)
python app.py
pause
