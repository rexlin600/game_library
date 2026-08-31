#!/usr/bin/env bash
# Game Library 数据库备份
# 用法: ./backup.sh
# 读取当前 .env / DATABASE_URL 连接的 MySQL，覆盖写入:
#   sql/schema.sql  当前库表结构（DDL，可重复执行）
#   sql/init.sql    当前库表数据（初始化脚本）
# 可选环境变量:
#   MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE
#   覆盖 .env 中的同名配置

set -euo pipefail

export LANG="${LANG:-C.UTF-8}"
export LC_ALL="${LC_ALL:-C.UTF-8}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

SQL_DIR="$ROOT_DIR/sql"
SCHEMA_FILE="$SQL_DIR/schema.sql"
INIT_FILE="$SQL_DIR/init.sql"
SCHEMA_TMP="$SQL_DIR/.schema.sql.tmp"
INIT_TMP="$SQL_DIR/.init.sql.tmp"

echo "=========================================="
echo " Game Library 数据库备份"
echo "=========================================="
echo ""

if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
else
  PYTHON=""
fi

if [[ -n "$PYTHON" && -f "$ROOT_DIR/.venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.venv/bin/activate"
elif [[ -n "$PYTHON" && -f "$ROOT_DIR/venv/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$ROOT_DIR/venv/bin/activate"
fi

read_dotenv() {
  local key="$1"
  local file="$ROOT_DIR/.env"
  [[ -f "$file" ]] || return 0
  local line
  line="$(grep -E "^[[:space:]]*${key}=" "$file" | tail -n 1 || true)"
  [[ -n "$line" ]] || return 0
  line="${line#*=}"
  line="${line%"${line##*[![:space:]]}"}"
  line="${line#"${line%%[![:space:]]*}"}"
  if [[ "$line" == \"*\" && "$line" == *\" ]]; then
    line="${line:1:${#line}-2}"
  elif [[ "$line" == \'*\' && "$line" == *\' ]]; then
    line="${line:1:${#line}-2}"
  fi
  printf '%s' "$line"
}

load_mysql_config() {
  if [[ -n "$PYTHON" ]] && "$PYTHON" -c "from app.core.config import settings" >/dev/null 2>&1; then
    eval "$("$PYTHON" - <<'PY'
import json
from urllib.parse import unquote, urlparse
from app.core.config import settings

url = (settings.sqlalchemy_database_url or "").replace("mysql+asyncmy://", "mysql://", 1)
parsed = urlparse(url)
database = (parsed.path or "/game_library").lstrip("/").split("?")[0] or "game_library"
values = {
    "MYSQL_HOST": parsed.hostname or "127.0.0.1",
    "MYSQL_PORT": str(parsed.port or 3306),
    "MYSQL_USER": unquote(parsed.username or ""),
    "MYSQL_PASSWORD": unquote(parsed.password or ""),
    "MYSQL_DATABASE": database,
}
for key, value in values.items():
    print(f"{key}={json.dumps(value)}")
PY
)"
  else
    MYSQL_HOST="${MYSQL_HOST:-$(read_dotenv MYSQL_HOST)}"
    MYSQL_PORT="${MYSQL_PORT:-$(read_dotenv MYSQL_PORT)}"
    MYSQL_USER="${MYSQL_USER:-$(read_dotenv MYSQL_USER)}"
    MYSQL_PASSWORD="${MYSQL_PASSWORD:-$(read_dotenv MYSQL_PASSWORD)}"
    MYSQL_DATABASE="${MYSQL_DATABASE:-$(read_dotenv MYSQL_DATABASE)}"
  fi

  MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
  MYSQL_PORT="${MYSQL_PORT:-3306}"
  MYSQL_USER="${MYSQL_USER:-game_library}"
  MYSQL_PASSWORD="${MYSQL_PASSWORD:-}"
  MYSQL_DATABASE="${MYSQL_DATABASE:-game_library}"
  MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-$(read_dotenv MYSQL_ROOT_PASSWORD)}"
}

find_mysqldump() {
  if command -v mysqldump >/dev/null 2>&1; then
    printf '%s' "mysqldump"
    return 0
  fi
  if command -v mariadb-dump >/dev/null 2>&1; then
    printf '%s' "mariadb-dump"
    return 0
  fi
  return 1
}

mysqldump_extra_flags() {
  local bin="$1"
  if "$bin" --help 2>/dev/null | grep -q -- "--column-statistics"; then
    printf '%s' "--column-statistics=0"
  fi
}

dump_via_local() {
  local mode="$1"
  local outfile="$2"
  local bin="$3"
  local host="$4"
  local extra
  extra="$(mysqldump_extra_flags "$bin")"
  local -a args=(
    --host="$host"
    --port="$MYSQL_PORT"
    --user="$MYSQL_USER"
    --default-character-set=utf8mb4
    --single-transaction
    --skip-lock-tables
    --skip-dump-date
    --set-charset
  )
  if [[ -n "$extra" ]]; then
    args+=("$extra")
  fi
  if [[ "$mode" == "schema" ]]; then
    args+=(--no-data --routines --triggers --skip-add-drop-table)
  else
    args+=(--no-create-info --complete-insert --hex-blob --skip-triggers --extended-insert)
  fi
  args+=("$MYSQL_DATABASE")
  MYSQL_PWD="$MYSQL_PASSWORD" "$bin" "${args[@]}" > "$outfile" || return 1
}

dump_via_docker() {
  local mode="$1"
  local outfile="$2"
  local container="${MYSQL_DOCKER_CONTAINER:-game_library_mysql}"
  if ! command -v docker >/dev/null 2>&1; then
    return 1
  fi
  if ! docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null | grep -q true; then
    return 1
  fi

  local user="$MYSQL_USER"
  local password="$MYSQL_PASSWORD"
  if [[ -n "${MYSQL_ROOT_PASSWORD:-}" ]]; then
    user="root"
    password="$MYSQL_ROOT_PASSWORD"
  fi

  local -a args=(
    --default-character-set=utf8mb4
    --single-transaction
    --skip-lock-tables
    --skip-dump-date
    --set-charset
    -u"$user"
  )
  if [[ "$mode" == "schema" ]]; then
    args+=(--no-data --routines --triggers --skip-add-drop-table)
  else
    args+=(--no-create-info --complete-insert --hex-blob --skip-triggers --extended-insert)
  fi
  args+=("$MYSQL_DATABASE")
  docker exec -e MYSQL_PWD="$password" "$container" mysqldump "${args[@]}" > "$outfile" || return 1
}

run_dump() {
  local mode="$1"
  local outfile="$2"
  local bin=""
  local hosts=("$MYSQL_HOST")
  if [[ "$MYSQL_HOST" == "mysql" || "$MYSQL_HOST" == "game_library_mysql" ]]; then
    hosts=("127.0.0.1" "localhost")
  fi

  if bin="$(find_mysqldump)"; then
    local host
    for host in "${hosts[@]}"; do
      if dump_via_local "$mode" "$outfile" "$bin" "$host"; then
        echo "  使用本机 ${bin} @ ${host}:${MYSQL_PORT}"
        return 0
      fi
    done
  fi

  if dump_via_docker "$mode" "$outfile"; then
    echo "  使用 Docker 容器 ${MYSQL_DOCKER_CONTAINER:-game_library_mysql}"
    return 0
  fi

  echo "错误: 无法导出 ${mode}。请安装 mysql-client（mysqldump），或先启动 Docker MySQL（./start.sh）。" >&2
  return 1
}

finalize_schema() {
  local raw="$1"
  local dest="$2"
  local generated_at
  generated_at="$(date '+%Y-%m-%d %H:%M:%S')"
  {
    cat <<EOF
-- Game Library MySQL 初始化脚本
-- 由 backup.sh 根据当前数据库自动生成（可重复执行）
-- 生成时间: ${generated_at}
-- 数据库: ${MYSQL_DATABASE}
-- 用法：mysql -u root -p --default-character-set=utf8mb4 < sql/schema.sql

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS \`${MYSQL_DATABASE}\`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE \`${MYSQL_DATABASE}\`;

EOF
    sed -E \
      -e '/^-- MySQL dump/d' \
      -e '/^-- MariaDB dump/d' \
      -e '/^-- Host:/d' \
      -e '/^-- Server version/d' \
      -e '/^-- Dump completed/d' \
      -e 's/^CREATE TABLE `/CREATE TABLE IF NOT EXISTS `/' \
      "$raw"
  } > "$dest"
}

finalize_init() {
  local raw="$1"
  local dest="$2"
  local generated_at
  generated_at="$(date '+%Y-%m-%d %H:%M:%S')"
  {
    cat <<EOF
-- Game Library 数据初始化脚本
-- 由 backup.sh 根据当前数据库表数据自动生成
-- 生成时间: ${generated_at}
-- 数据库: ${MYSQL_DATABASE}
-- 用法：先执行 schema.sql，再执行 mysql ... < sql/init.sql

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS=0;

USE \`${MYSQL_DATABASE}\`;

EOF
    sed -E \
      -e '/^-- MySQL dump/d' \
      -e '/^-- MariaDB dump/d' \
      -e '/^-- Host:/d' \
      -e '/^-- Server version/d' \
      -e '/^-- Dump completed/d' \
      "$raw"
    echo ""
    echo "SET FOREIGN_KEY_CHECKS=1;"
  } > "$dest"
}

cleanup() {
  rm -f "$SCHEMA_TMP" "$INIT_TMP"
}
trap cleanup EXIT

load_mysql_config
mkdir -p "$SQL_DIR"

echo "连接配置: ${MYSQL_USER}@${MYSQL_HOST}:${MYSQL_PORT} / ${MYSQL_DATABASE}"
echo ""

echo "1/2 导出表结构 -> sql/schema.sql"
run_dump schema "$SCHEMA_TMP"
finalize_schema "$SCHEMA_TMP" "$SCHEMA_FILE"

echo "2/2 导出表数据 -> sql/init.sql"
run_dump data "$INIT_TMP"
finalize_init "$INIT_TMP" "$INIT_FILE"

schema_bytes="$(wc -c < "$SCHEMA_FILE" | tr -d ' ')"
init_bytes="$(wc -c < "$INIT_FILE" | tr -d ' ')"
echo ""
echo "备份完成"
echo "  ${SCHEMA_FILE}  (${schema_bytes} bytes)"
echo "  ${INIT_FILE}    (${init_bytes} bytes)"
echo "=========================================="
