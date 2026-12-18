# ============================================================================
#  一键初始化数据库 + 演示密码 + 自动化测试（Windows / MySQL 8）
#  用法：在项目根目录右键“使用 PowerShell 运行”，或：
#    powershell -ExecutionPolicy Bypass -File .\一键初始化数据库.ps1
#  说明：密码仅通过环境变量 MYSQL_PWD 传给本次子进程，不写入任何文件。
# ============================================================================
$ErrorActionPreference = "Continue"
$root = $PSScriptRoot

$mysqlCandidates = @(
    "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe",
    "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe"
)
$mysql = $mysqlCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $mysql) { $mysql = "mysql" }

$py = Join-Path $root "02-源代码\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[提示] 未发现 .venv，将使用系统 py -3.12；建议先创建虚拟环境并安装 requirements.txt" -ForegroundColor Yellow
    $py = "py"; $pyPrefix = @("-3.12")
} else { $pyPrefix = @() }

function Invoke-SqlFile($dir, $file) {
    Write-Host "  -> $file" -ForegroundColor Cyan
    Push-Location $dir
    try {
        & $mysql "--host=127.0.0.1" "--user=root" "--default-character-set=utf8mb4" -e "source $file"
        if ($LASTEXITCODE -ne 0) { throw "执行 $file 失败（退出码 $LASTEXITCODE）" }
    }
    finally { Pop-Location }
}

Write-Host "=== 学生学业与选课管理系统 · 数据库初始化 ===" -ForegroundColor Green

# 依赖自检：MySQL8 默认 caching_sha2_password，PyMySQL 必须有 cryptography
& $PythonExe -c "import fastapi, pymysql, cryptography, httpx, pytest" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[初始化] 检测到 Python 依赖不完整，正在按 requirements.txt 安装..." -ForegroundColor Yellow
    & $PythonExe -m pip install -r (Join-Path $Src "requirements.txt") -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com
    if ($LASTEXITCODE -ne 0) { throw "Python 依赖安装失败，请检查网络后重试。" }
}

$secure = Read-Host "请输入 MySQL root 密码（输入时不显示）" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $env:MYSQL_PWD = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)

    Write-Host "`n[1/4] 执行甲的建库脚本 01~07 ..." -ForegroundColor Green
    $dbDir = Join-Path $root "01-数据库脚本"
    $sqlFiles = @(
        "01_create_database.sql",
        "02_tables_constraints.sql",
        "03_indexes.sql",
        "04_views.sql",
        "05_triggers_procedures.sql",
        "06_initial_data.sql",
        "07_security.sql"
    )
    foreach ($f in $sqlFiles) { Invoke-SqlFile $dbDir $f }

    Write-Host "`n[2/4] 创建应用最小权限账号 app_service ..." -ForegroundColor Green
    Invoke-SqlFile (Join-Path $root "02-源代码") (Join-Path "scripts" "init_app_account.sql")

    Write-Host "`n[3/4] 初始化 17 个演示账号密码（统一 Demo@1234）..." -ForegroundColor Green
    Push-Location (Join-Path $root "02-源代码")
    try {
        & $py @pyPrefix "scripts\init_demo_passwords.py"
        if ($LASTEXITCODE -ne 0) { throw "演示密码初始化失败" }
    }
    finally { Pop-Location }

    Write-Host "`n[4/4] 运行自动化测试 pytest ..." -ForegroundColor Green
    Push-Location (Join-Path $root "02-源代码")
    try {
        & $py @pyPrefix -m pytest -q
        $testCode = $LASTEXITCODE
    }
    finally { Pop-Location }

    Write-Host "`n=== 初始化完成 ===" -ForegroundColor Green
    if ($testCode -eq 0) {
        Write-Host "pytest 全部通过。接下来执行 .\启动系统.ps1 并访问 http://127.0.0.1:8000" -ForegroundColor Green
    } else {
        Write-Host "数据库已就绪，但 pytest 有失败用例（退出码 $testCode），请查看上方输出。" -ForegroundColor Yellow
    }
}
catch {
    Write-Host "`n[错误] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "请确认 root 密码正确、MySQL80 服务正在运行，然后重新执行本脚本（脚本会重建数据库，可重复运行）。" -ForegroundColor Yellow
}
finally {
    Remove-Item Env:\MYSQL_PWD -ErrorAction SilentlyContinue
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) | Out-Null
}
