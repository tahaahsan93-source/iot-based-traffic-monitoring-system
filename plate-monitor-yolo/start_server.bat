@echo off
cd /d "%~dp0"
title Vehicle Watch Server
echo Starting Vehicle Watch on http://127.0.0.1:8000
echo Keep this window open while using the dashboard.
echo.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
