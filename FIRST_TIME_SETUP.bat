@echo off
setlocal
cd /d "%~dp0"
title Revived Chatbot First-Time Setup

echo.
echo ===============================================
echo  Revived Chatbot - First-Time Windows Setup
echo ===============================================
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found.
  echo Install Python 3.11 or 3.12 and enable Add Python to PATH.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3.12 -m venv .venv 2>nul
  if errorlevel 1 py -m venv .venv
)

if not exist ".venv\Scripts\python.exe" (
  echo Virtual environment creation failed.
  pause
  exit /b 1
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :failed
python -m pip install -r requirements.txt
if errorlevel 1 goto :failed

if not exist ".env" copy /Y ".env.example" ".env" >nul

python upgrade_v7.py
if errorlevel 1 goto :failed
python upgrade_v8.py
if errorlevel 1 goto :failed
python upgrade_v9.py
if errorlevel 1 goto :failed
python seed.py
if errorlevel 1 goto :failed
python seed_faq.py
if errorlevel 1 goto :failed

echo.
echo Setup completed successfully.
echo Run RUN_CHATBOT.bat next.
pause
exit /b 0

:failed
echo.
echo Setup stopped because a command failed.
echo Copy the full red error from this window if assistance is needed.
pause
exit /b 1
