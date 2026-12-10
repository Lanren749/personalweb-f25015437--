#!/usr/bin/env bash
# 一键启动课程 MVP：首次运行会创建 .venv 并安装依赖。
# 用法：./run.sh         默认端口 8000
#       PORT=8010 ./run.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
if [ ! -d .venv ]; then
  "$PYTHON" -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "启动 http://127.0.0.1:${PORT:-8000} （Ctrl+C 停止）"
exec python -m uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}"
