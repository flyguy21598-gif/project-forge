#!/usr/bin/env bash
# One-command launcher for PROJECT FORGE (backend + built React dashboard).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="${FORGE_HOST:-127.0.0.1}"
PORT="${FORGE_PORT:-8765}"
DATA_DIR="${FORGE_DATA_DIR:-${ROOT_DIR}/.forge_data}"

echo "==> PROJECT FORGE One-Command Startup"
echo "    Root: ${ROOT_DIR}"
echo "    Data: ${DATA_DIR}"
echo "    URL:  http://${HOST}:${PORT}"

# 1. Ensure Python virtualenv and dependencies
if [ ! -x "${ROOT_DIR}/.venv/bin/python" ]; then
  echo "==> Creating Python virtual environment (.venv)..."
  python3 -m venv "${ROOT_DIR}/.venv"
  "${ROOT_DIR}/.venv/bin/pip" install --upgrade pip
  "${ROOT_DIR}/.venv/bin/pip" install -r "${ROOT_DIR}/requirements-dev.txt"
  "${ROOT_DIR}/.venv/bin/pip" install --no-deps -e "${ROOT_DIR}"
fi

# 2. Ensure frontend is built
if [ ! -f "${ROOT_DIR}/frontend/dist/index.html" ]; then
  echo "==> Building React/TypeScript frontend..."
  if [ ! -d "${ROOT_DIR}/frontend/node_modules" ]; then
    npm --prefix "${ROOT_DIR}/frontend" install
  fi
  npm --prefix "${ROOT_DIR}/frontend" run build
fi

mkdir -p "${DATA_DIR}"
export FORGE_DATA_DIR="${DATA_DIR}"
export FORGE_HOST="${HOST}"
export FORGE_PORT="${PORT}"

echo "==> Launching PROJECT FORGE server on http://${HOST}:${PORT} ..."
exec "${ROOT_DIR}/.venv/bin/forge" serve --host "${HOST}" --port "${PORT}"
