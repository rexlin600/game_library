#!/usr/bin/env bash
# Game Library Docker Compose 启动脚本
# 用法: ./start.sh
# 端口优先读环境变量，其次 .env 的 GAME_LIBRARY_PORT，默认 8080
# 可选环境变量:
#   GAME_LIBRARY_PORT  宿主机映射端口（覆盖 .env）
#   COMPOSE_PROFILES   docker compose profiles（如有）
#   BUILD=0            跳过重新构建镜像（默认会 --build）

set -euo pipefail

export LANG="${LANG:-C.UTF-8}"
export LC_ALL="${LC_ALL:-C.UTF-8}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

BUILD_FLAG="--build"
if [[ "${BUILD:-1}" == "0" ]]; then
  BUILD_FLAG=""
fi

echo "=========================================="
echo " Game Library Docker 启动"
echo "=========================================="
echo ""

# 检查 docker / compose
if ! command -v docker >/dev/null 2>&1; then
  echo "错误: 未找到 docker，请先安装 Docker"
  exit 1
fi

if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  echo "错误: 未找到 docker compose / docker-compose"
  exit 1
fi

# 确保 .env 存在
if [[ ! -f "$ROOT_DIR/.env" ]]; then
  if [[ -f "$ROOT_DIR/.env.example" ]]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo "已从 .env.example 生成 .env，请按需填写 MySQL / IGDB / 代理配置后重新执行"
    echo "配置文件: $ROOT_DIR/.env"
    exit 1
  else
    echo "错误: 缺少 .env 与 .env.example"
    exit 1
  fi
fi

# 确保运行时挂载目录存在
mkdir -p "$ROOT_DIR/storage" "$ROOT_DIR/static/games" "$ROOT_DIR/static/hardware"

if [[ -z "${GAME_LIBRARY_PORT:-}" ]]; then
  GAME_LIBRARY_PORT="$(sed -n 's/^[[:space:]]*GAME_LIBRARY_PORT=//p' "$ROOT_DIR/.env" | tail -n 1 | tr -d '[:space:]' | tr -d '"' | tr -d "'" || true)"
fi
PORT="${GAME_LIBRARY_PORT:-8080}"

echo "工作目录: $ROOT_DIR"
echo "宿主机端口: ${PORT}"
echo "Compose: ${COMPOSE[*]} up -d ${BUILD_FLAG}"
echo ""

# shellcheck disable=SC2086
GAME_LIBRARY_PORT="$PORT" "${COMPOSE[@]}" up -d ${BUILD_FLAG}

echo ""
echo "服务已启动"
echo "Web 界面: http://localhost:${PORT}"
echo "接口文档: http://localhost:${PORT}/docs"
echo ""
echo "常用命令:"
echo "  查看日志: ${COMPOSE[*]} logs -f game-library"
echo "  停止服务: ${COMPOSE[*]} down"
echo "  仅启动不重建: BUILD=0 ./start.sh"
echo "=========================================="
