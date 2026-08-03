@echo off
title MiniMax 监控管理
cd /d "%~dp0"

set "PS_SCRIPT=%~dp0manage.ps1"

if not exist "%PS_SCRIPT%" (
    echo 找不到 PowerShell 脚本 "%PS_SCRIPT%"
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%PS_SCRIPT%"
exit /b 0
