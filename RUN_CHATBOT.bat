@echo off
setlocal
cd /d "%~dp0"
title Revived Chatbot Local Server

if not exist ".venv\Scripts\python.exe" (
  echo The virtual environment is missing.
  echo Run FIRST_TIME_SETUP.bat first.
  pause
  exit /b 1
)

call ".venv\Scripts\activate.bat"
start "" /B ".venv\Scripts\python.exe" open_demo.py
python run.py

if errorlevel 1 (
  echo.
  echo The server stopped with an error.
  pause
)
