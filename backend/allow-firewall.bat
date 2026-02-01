@echo off
REM 添加 Windows 防火墙规则，允许局域网访问 8000 端口
REM 请右键「以管理员身份运行」
netsh advfirewall firewall delete rule name="Avalon H5 8000" 2>nul
netsh advfirewall firewall add rule name="Avalon H5 8000" dir=in action=allow protocol=TCP localport=8000 profile=any
if %errorlevel% equ 0 (
    echo 防火墙规则已添加，局域网设备可访问 http://本机IP:8000/
) else (
    echo 添加失败，请确认以管理员身份运行
)
pause
