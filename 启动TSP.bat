@echo off
chcp 65001 >nul
REM ============================================================
REM TSP 启动入口（双击即可）
REM 用 -ExecutionPolicy Bypass 绕过本机对 .ps1 的执行策略限制，
REM 该参数仅对本次启动生效，不修改系统策略。
REM 真正的启动逻辑在 启动TSP.ps1（注入工具链 PATH + 固定端口）。
REM ============================================================
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0启动TSP.ps1"
pause
