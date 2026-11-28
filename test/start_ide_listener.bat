@echo off
cd /d "%~dp0"
echo Starting IDE Request Listener on port 7080...
echo.
python test_ide_listener.py
pause
