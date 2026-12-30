@echo off
rem Windows: double-click to start the dashboard. To connect an account, use a terminal: py start.py strava
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py start.py %*) else (python start.py %*)
if errorlevel 1 pause
