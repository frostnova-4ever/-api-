@echo off
echo ========================================
echo API 测试工具
echo ========================================
echo.
echo 1. 测试 MiMo API
echo 2. 测试 MiniMax API
echo 3. 退出
echo.
set /p choice=请选择 (1/2/3):

if "%choice%"=="1" goto mimo
if "%choice%"=="2" goto minimax
if "%choice%"=="3" goto end

:mimo
echo.
echo 正在测试 MiMo API...
python test_mimo.py
pause
goto end

:minimax
echo.
echo 正在测试 MiniMax API...
python test_minimax.py
pause
goto end

:end
