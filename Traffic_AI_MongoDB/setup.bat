@echo off
cd /d "%~dp0"
echo Creating Python virtual environment...
python -m venv .venv
if errorlevel 1 goto :setup_failed
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto :setup_failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :setup_failed
if not exist .env copy .env.example .env
if errorlevel 1 goto :setup_failed
echo.
echo Setup complete. Edit the .env file and add your MongoDB connection URI.
echo Then run run.bat
pause
exit /b 0

:setup_failed
echo.
echo Setup failed. Review the error above and rerun setup.bat after fixing it.
pause
exit /b 1
