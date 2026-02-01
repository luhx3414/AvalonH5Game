@echo off
REM 阿瓦隆 H5 后端启动脚本（Windows）
cd /d "%~dp0"
echo 启动阿瓦隆 H5 后端...
echo.
echo 本机访问: http://localhost:8000/
echo 局域网访问:
python -c "import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.connect(('8.8.8.8',80)); print('  http://'+s.getsockname()[0]+':8000/'); s.close()" 2>nul || echo   （无法获取 IP，请运行 ipconfig 查看）
echo.
echo 若局域网无法访问，请以管理员身份运行 allow-firewall.bat
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
