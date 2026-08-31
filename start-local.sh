#!/usr/bin/env bash
# Game Library 本地开发启动脚本
# 用法: ./start-local.sh
# 端口优先读环境变量，其次 .env 的 GAME_LIBRARY_PORT，默认 8080
# 可选环境变量:
#   GAME_LIBRARY_PORT  监听端口（覆盖 .env）
#   HOST               监听地址（默认 0.0.0.0）
#   SKIP_PIP_INSTALL   设为 1 时跳过依赖安装检查

set -euo pipefail

export LANG="${LANG:-C.UTF-8}"
export LC_ALL="${LC_ALL:-C.UTF-8}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "=========================================="
echo " Game Library 本地启动"
echo "=========================================="
echo ""

# 选择 Python 解释器（优先 python3）
if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
else
  echo "错误: 未找到 python3 / python，请先安装 Python 3.11+"
  exit 1
fi

# 激活本地虚拟环境（若存在）
if [[ -f "$ROOT_DIR/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.venv/bin/activate"
  echo "已激活虚拟环境: .venv"
elif [[ -f "$ROOT_DIR/venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT_DIR/venv/bin/activate"
  echo "已激活虚拟环境: venv"
else
  echo "提示: 未检测到 .venv / venv，将使用系统 Python"
  echo "      建议先执行: $PYTHON -m venv .venv && source .venv/bin/activate"
fi

# 确保 .env 存在
if [[ ! -f "$ROOT_DIR/.env" ]]; then
  if [[ -f "$ROOT_DIR/.env.example" ]]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo "已从 .env.example 生成 .env，请按需填写 MySQL / IGDB / 代理配置"
  else
    echo "错误: 缺少 .env 与 .env.example"
    exit 1
  fi
fi

# 确保运行时目录存在
mkdir -p "$ROOT_DIR/storage" "$ROOT_DIR/static/games" "$ROOT_DIR/static/hardware"

# 依赖检查 / 安装
if [[ "${SKIP_PIP_INSTALL:-0}" != "1" ]]; then
  if ! "$PYTHON" -c "import uvicorn, fastapi" >/dev/null 2>&1; then
    echo "检测到缺少核心依赖，正在安装 requirements.txt ..."
    "$PYTHON" -m pip install -r "$ROOT_DIR/requirements.txt"
  fi
fi

if ! "$PYTHON" -c "import uvicorn" >/dev/null 2>&1; then
  echo "错误: 未安装 uvicorn，请执行: $PYTHON -m pip install -r requirements.txt"
  exit 1
fi

if [[ -z "${GAME_LIBRARY_PORT:-}" ]]; then
  GAME_LIBRARY_PORT="$("$PYTHON" -c "from app.core.config import settings; print(settings.effective_game_library_port)" 2>/dev/null || echo "8080")"
fi
if [[ -z "${HOST:-}" ]]; then
  HOST="$("$PYTHON" -c "from app.core.config import settings; print(settings.effective_game_library_host)" 2>/dev/null || echo "0.0.0.0")"
fi
PORT="${GAME_LIBRARY_PORT:-8080}"
HOST="${HOST:-0.0.0.0}"

echo ""
echo "工作目录: $ROOT_DIR"
echo "监听地址: http://${HOST}:${PORT}"
echo "Web 界面: http://localhost:${PORT}"
echo "接口文档: http://localhost:${PORT}/docs"
echo "按 Ctrl+C 停止服务"
echo "------------------------------------------"
echo ""

exec "$PYTHON" -m uvicorn app.main:app \
  --host "$HOST" \
  --port "$PORT" \
  --reload
