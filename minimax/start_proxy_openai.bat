@echo off
cd /d "%~dp0"
echo Starting MiniMax -> MiMo OpenAI Proxy (port 7081)...
python minimax_proxy_openai.py
pause
