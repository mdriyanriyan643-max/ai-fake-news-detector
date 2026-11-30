@echo off
cd /d "%~dp0"
echo Starting VeritasGuard AI Website on http://127.0.0.1:8088 ...
start "" http://127.0.0.1:8088
python run.py
pause
