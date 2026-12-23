#!/usr/bin/env bash
# Automated test & frontend build verification script for PROJECT FORGE.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> 1/2 Building React/TypeScript frontend..."
npm --prefix "${ROOT_DIR}/frontend" run build

echo "==> 2/2 Running PROJECT FORGE pytest suite..."
"${ROOT_DIR}/.venv/bin/pytest" -v "${ROOT_DIR}/tests"

echo "==> All automated checks passed."
