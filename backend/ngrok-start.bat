@echo off
REM 使用 ngrok 内网穿透，手机可通过公网链接访问
REM 使用前：1. 下载 ngrok 到本目录  2. 配置 authtoken  3. 先启动 start.bat
cd /d "%~dp0"
echo 请确保后端已启动（start.bat）...
echo.
echo 正在启动 ngrok 隧道...
if exist "ngrok.exe" (
    ngrok.exe http 8000
) else (
    ngrok http 8000
)
pause
