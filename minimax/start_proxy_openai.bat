@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting MiniMax M3 OpenAI Proxy (port 7081)...
python minimax_proxy_openai.py
pause
