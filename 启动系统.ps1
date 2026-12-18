# 启动学生学业与选课管理系统（FastAPI + 原生前端）
$root = $PSScriptRoot
$src = Join-Path $root "02-源代码"
$py = Join-Path $src ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "py"; $prefix = @("-3.12") } else { $prefix = @() }

Set-Location $src
Write-Host "启动中... 浏览器访问 http://127.0.0.1:8000 （Ctrl+C 停止）" -ForegroundColor Green
& $py @prefix -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
