#!/usr/bin/env bash
# 启动开发服务器（在 01-源代码 目录下执行）
# 用法：bash scripts/run_server.sh [port]
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${1:-8000}"
exec python3 -m uvicorn backend.main:app --host 0.0.0.0 --port "${PORT}"