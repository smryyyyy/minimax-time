@echo off
title Add MiniMax Monitor to Startup
setlocal

set "HERE=%USERPROFILE%\minimax-monitor"
set "TARGET_NAME=minimax-monitor.bat"

REM 获取当前用户的启动文件夹（不依赖 shell:startup 解析）
for /f "tokens=2*" %%a in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders" /v Startup 2^>nul') do set "STARTUP=%%b"

if "%STARTUP%"=="" (
    echo [FAIL] Cannot locate Startup folder via registry.
    pause
    exit /b 1
)

set "LINK=%STARTUP%\%TARGET_NAME%"

echo ==============================================
echo      Add MiniMax Monitor to Startup
echo ==============================================
echo  Source : %HERE%\startup_helper.bat
echo  Target : %LINK%
echo ----------------------------------------------

REM 检查源程序存在
if not exist "%HERE%\monitor.py" (
    echo [FAIL] monitor.py not found at %HERE%
    pause
    exit /b 1
)

REM 检查是否已存在
if exist "%LINK%" (
    echo [SKIP] Startup entry already exists:
    echo        %LINK%
    echo        Delete it manually if you want to reinstall.
    pause
    exit /b 0
)

REM 写入启动脚本（启动脚本独立可移植，目标机器上不需要额外文件）
(
    echo @echo off
    echo cd /d "%HERE%"
    echo start "" "pythonw.exe" "monitor.py"
    echo exit
) > "%LINK%"

if errorlevel 1 (
    echo [FAIL] Cannot write to %LINK%
    pause
    exit /b 1
)

echo [OK] Startup entry created.
echo      Will auto-launch on next login.
echo.
echo Verify with:
echo   explorer "%STARTUP%"
pause
exit /b 0
