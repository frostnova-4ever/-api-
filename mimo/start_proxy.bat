@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting MiMo OpenAI Proxy (port 7079)...
python mimo_proxy_openai.py
pause
