# MiniMax 监控管理菜单

# 设置控制台编码
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$PSDefaultParameterValues['*:Encoding'] = 'utf8'

# 全局错误处理
trap {
    Write-Host "`n[严重错误] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "脚本即将退出，请检查上方错误信息。" -ForegroundColor Yellow
    Write-Host "按任意键关闭..."
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
    exit 1
}

# ============== 配置 ==============
$HERE       = Split-Path -Parent $MyInvocation.MyCommand.Path
$PYTHONW    = 'pythonw.exe'
$PYEXE      = 'python.exe'
$PID_FILE   = Join-Path $HERE 'monitor.pid'
$LOG_FILE   = Join-Path $HERE 'monitor.log'
$ERR_FILE   = Join-Path $HERE 'monitor_err.log'
$SCRIPT     = Join-Path $HERE 'monitor.py'
$CONFIG     = Join-Path $HERE 'config.toml'

# 选一个真的装了 PySide6 的 pythonw：PATH 上的 python 可能来自别的 venv（缺依赖）
# 可用环境变量 MINIMAX_TIME_PYTHON 指定 python.exe / pythonw.exe 的完整路径，跳过自动探测
$PY_CANDIDATES = @()
if ($env:MINIMAX_TIME_PYTHON) { $PY_CANDIDATES += $env:MINIMAX_TIME_PYTHON }
$_cmd = Get-Command $PYEXE -ErrorAction SilentlyContinue
if ($_cmd) { $PY_CANDIDATES += $_cmd.Source }
$_py = Get-Command 'py.exe' -ErrorAction SilentlyContinue
if ($_py) {
    # py -0p 每行最后就是该解释器的 exe 路径（3.15 / 3.13 / uv 的 Astral 条目都适用）
    foreach ($_line in (& $_py.Source -0p 2>$null)) {
        if ($_line -match '(\S+\.exe)\s*$') {
            $PY_CANDIDATES += $Matches[1]
        }
    }
}
$PYTHONW = $PYEXE
$PY_FOUND = $false
foreach ($_exe in ($PY_CANDIDATES | Select-Object -Unique)) {
    if (-not $_exe -or -not (Test-Path -LiteralPath $_exe -PathType Leaf)) { continue }
    # -P：不把当前目录加进 sys.path（避免目录里同名模块污染），但保留 --user site-packages
    & $_exe -P -c "import PySide6" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $_w = Join-Path (Split-Path -Parent $_exe) 'pythonw.exe'
        if (Test-Path -LiteralPath $_w) { $PYTHONW = $_w } else { $PYTHONW = $_exe }
        $PY_FOUND = $true
        break
    }
}
if (-not $PY_FOUND) {
    Write-Host "[警告] 没有找到装了 PySide6 的 Python；可设置环境变量 MINIMAX_TIME_PYTHON 指向 pythonw.exe 的完整路径" -ForegroundColor Yellow
}

# ============== 工具函数 ==============
function Write-Log {
    param([string]$Message, [ConsoleColor]$Color = "White")
    $ts = Get-Date -Format "HH:mm:ss"
    Write-Host "$ts | $Message" -ForegroundColor $Color
}

function Get-MonitorStatus {
    # 方法 1：PID 文件 + Get-Process（最可靠）
    if (Test-Path $PID_FILE) {
        $pid_v = (Get-Content $PID_FILE -ErrorAction SilentlyContinue) -as [int]
        if ($pid_v) {
            $p = Get-Process -Id $pid_v -ErrorAction SilentlyContinue
            if ($p) {
                return @{ Running = $true; PID = $pid_v; Source = "pidfile" }
            }
            # PID 过期，清理
            Remove-Item $PID_FILE -ErrorAction SilentlyContinue
        }
    }
    # 方法 2：进程名检测（兜底，PID 文件丢了也能找到）
    $procs = Get-Process -Name monitor -ErrorAction SilentlyContinue
    if ($procs) {
        $p = $procs | Select-Object -Last 1
        # 反向写回 PID 文件
        try { Set-Content -Path $PID_FILE -Value $p.Id -Encoding UTF8 } catch {}
        return @{ Running = $true; PID = $p.Id; Source = "process" }
    }
    return @{ Running = $false; PID = $null; Source = $null }
}

function Show-Menu {
    Clear-Host
    Write-Host "==============================================" -ForegroundColor Cyan
    Write-Host "           MiniMax 监控管理" -ForegroundColor Cyan
    Write-Host "==============================================" -ForegroundColor Cyan
    $status = Get-MonitorStatus
    Write-Host "  状态:" -NoNewline -ForegroundColor White
    if ($status.Running) {
        Write-Host "  MiniMax [运行中][PID: $($status.PID)]" -NoNewline -ForegroundColor Green
    } else {
        Write-Host "  MiniMax [已停止]" -NoNewline -ForegroundColor Red
    }
    Write-Host ""
    Write-Host "  路径: $SCRIPT" -ForegroundColor DarkGray
    Write-Host "  配置: $CONFIG" -ForegroundColor DarkGray
    Write-Host "  日志: $LOG_FILE" -ForegroundColor DarkGray
    Write-Host "----------------------------------------------" -ForegroundColor DarkGray
    Write-Host "  1. 启动" -ForegroundColor White
    Write-Host "  2. 停止" -ForegroundColor White
    Write-Host "  3. 重启" -ForegroundColor White
    Write-Host "  4. 查看日志 (最后 30 行)" -ForegroundColor White
    Write-Host "  5. 清理日志" -ForegroundColor White
    Write-Host "  6. 编辑配置" -ForegroundColor White
    Write-Host "  0. 退出" -ForegroundColor White
    Write-Host "==============================================" -ForegroundColor Cyan
}

function Start-Monitor {
    $status = Get-MonitorStatus
    if ($status.Running) {
        Write-Log "[跳过] MiniMax 已在运行 (PID: $($status.PID))" Yellow
        Wait-Key
        return
    }
    if (-not (Test-Path $CONFIG)) {
        Write-Log "[错误] 缺少 $CONFIG" Red
        Write-Host "    请将 config.toml.example 复制为 config.toml 并填入 M Plan 订阅 Key" -ForegroundColor DarkGray
        Wait-Key
        return
    }

    Write-Log "[...] 正在启动 MiniMax 监控..." Yellow
    $proc = Start-Process -FilePath $PYTHONW -ArgumentList "`"$SCRIPT`"" `
        -WorkingDirectory $HERE `
        -WindowStyle Hidden `
        -PassThru `
        -RedirectStandardOutput $LOG_FILE `
        -RedirectStandardError $ERR_FILE
    if (-not $proc) {
        Write-Log "[错误] 进程未创建" Red
        Wait-Key
        return
    }

    # 等 3 秒让 monitor.py 写 PID 文件
    Write-Host "    等待进程初始化 " -ForegroundColor DarkGray -NoNewline
    $ready = $false
    for ($i = 0; $i -lt 10; $i++) {
        Start-Sleep -Milliseconds 500
        Write-Host "." -ForegroundColor DarkGray -NoNewline
        $st = Get-MonitorStatus
        if ($st.Running) { $ready = $true; break }
    }
    Write-Host ""

    if ($ready) {
        Write-Log "[OK] MiniMax 已启动 (PID: $($st.PID))" Green
        Write-Host "    托盘图标位于系统右下角，右键可退出/刷新/恢复锁定" -ForegroundColor DarkGray
    } else {
        $stillAlive = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
        if ($stillAlive) {
            Write-Log "[WARN] 进程已启动但 PID 文件未写入 (PID: $($proc.Id))" DarkYellow
        } else {
            Write-Log "[错误] 进程已退出，请检查日志:" Red
            Write-Host "    $ERR_FILE" -ForegroundColor DarkGray
        }
    }
    Wait-Key
}

function Stop-Monitor {
    param([switch]$Silent)
    $status = Get-MonitorStatus

    if (-not $status.Running) {
        if (-not $Silent) {
            Write-Log "[跳过] 未运行" DarkYellow
            Wait-Key
        }
        return
    }

    Write-Log "[...] 正在停止 MiniMax (PID: $($status.PID))..." Yellow
    try {
        Stop-Process -Id $status.PID -Force -ErrorAction Stop
    } catch {
        Write-Log "[WARN] Stop-Process 失败: $($_.Exception.Message)" DarkYellow
    }
    Start-Sleep -Seconds 1

    # 兜底 taskkill
    $alive = Get-Process -Id $status.PID -ErrorAction SilentlyContinue
    if ($alive) {
        $null = & taskkill.exe /F /PID $status.PID 2>&1
        Start-Sleep -Milliseconds 500
    }

    # 清 PID 文件
    if (Test-Path $PID_FILE) { Remove-Item $PID_FILE -ErrorAction SilentlyContinue }

    $final = Get-MonitorStatus
    if (-not $final.Running) {
        Write-Log "[OK] MiniMax 已停止" Green
    } else {
        Write-Log "[错误] 仍有进程在运行 (PID: $($final.PID))" Red
    }

    if (-not $Silent) { Wait-Key }
}

function Restart-Monitor {
    Write-Log "[...] 正在重启 MiniMax..." Yellow
    Stop-Monitor -Silent
    Start-Sleep -Seconds 1
    Start-Monitor
}

function Show-Log {
    if (-not (Test-Path $LOG_FILE)) {
        Write-Log "[空] 日志文件不存在" DarkYellow
        Wait-Key
        return
    }
    Write-Host "----- monitor.log 最后 30 行 -----" -ForegroundColor Cyan
    Get-Content $LOG_FILE -Tail 30 -ErrorAction SilentlyContinue
    if (Test-Path $ERR_FILE) {
        $errContent = Get-Content $ERR_FILE -Tail 10 -ErrorAction SilentlyContinue
        if ($errContent) {
            Write-Host "----- monitor_err.log 最后 10 行 -----" -ForegroundColor Red
            $errContent | ForEach-Object { Write-Host $_ -ForegroundColor Red }
        }
    }
    Write-Host "-----------------------------------" -ForegroundColor Cyan
    Wait-Key
}

function Clear-Log {
    if (Test-Path $LOG_FILE) { Remove-Item $LOG_FILE -ErrorAction SilentlyContinue }
    if (Test-Path $ERR_FILE) { Remove-Item $ERR_FILE -ErrorAction SilentlyContinue }
    Write-Log "[OK] 已清理日志" Green
    Wait-Key
}

function Edit-Config {
    if (-not (Test-Path $CONFIG)) {
        $example = Join-Path $HERE 'config.toml.example'
        if (Test-Path $example) {
            Copy-Item $example $CONFIG
            Write-Log "[OK] 已从 example 复制" Green
        } else {
            Write-Log "[错误] config.toml 缺失" Red
            Wait-Key
            return
        }
    }
    notepad.exe $CONFIG
}

function Wait-Key {
    Write-Host ""
    Write-Host "按任意键返回菜单..." -ForegroundColor DarkGray
    $null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
}

# 主循环
do {
    Show-Menu
    $choice = Read-Host "请输入选项 (0-6)"
    switch ($choice) {
        '1' { Start-Monitor }
        '2' { Stop-Monitor }
        '3' { Restart-Monitor }
        '4' { Show-Log }
        '5' { Clear-Log }
        '6' { Edit-Config }
        '0' { Write-Host "退出脚本。" -ForegroundColor Cyan; exit }
        default { Write-Host "无效选项，请重新输入。" -ForegroundColor Red; Start-Sleep -Seconds 1 }
    }
} while ($choice -ne '0')
