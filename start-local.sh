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

# 选择 Python 解释器（legendary-gl 依赖要求 Python >= 3.10）
py_ok() { "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; }

# 优先使用本地虚拟环境中的解释器：按绝对路径调用，不依赖 activate，
# 避免项目目录迁移后 activate 内的旧路径失效、回退到系统 Python
PYTHON=""
for VENV_DIR in "$ROOT_DIR/.venv" "$ROOT_DIR/venv"; do
  if [[ -d "$VENV_DIR" ]]; then
    if py_ok "$VENV_DIR/bin/python"; then
      PYTHON="$VENV_DIR/bin/python"
      echo "使用虚拟环境: $VENV_DIR"
      break
    fi
    echo "警告: $VENV_DIR 已损坏（解释器不可用或 Python 版本低于 3.10），正在重建 ..."
    rm -rf "$VENV_DIR"
  fi
done

# 没有可用虚拟环境时，寻找 >= 3.10 的解释器自动创建
if [[ -z "$PYTHON" ]]; then
  FOUND_PY=""
  for candidate in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && py_ok "$candidate"; then
      FOUND_PY="$candidate"
      break
    fi
  done
  if [[ -n "$FOUND_PY" ]]; then
    echo "未检测到虚拟环境，使用 $FOUND_PY 创建 .venv ..."
    "$FOUND_PY" -m venv "$ROOT_DIR/.venv"
  elif command -v uv >/dev/null 2>&1; then
    echo "未检测到虚拟环境与 >= 3.10 的系统 Python，使用 uv 创建 .venv ..."
    uv venv --python 3.12 --seed "$ROOT_DIR/.venv"
  else
    echo "错误: 未找到 Python >= 3.10（legendary-gl 依赖要求），请安装 Python 3.10+ 或 uv 后重试"
    exit 1
  fi
  PYTHON="$ROOT_DIR/.venv/bin/python"
  echo "已创建虚拟环境: .venv"
fi
echo "Python: $("$PYTHON" --version 2>&1)"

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
