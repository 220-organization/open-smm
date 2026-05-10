#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export DATABASE_URL="${DATABASE_URL:-postgresql+asyncpg://opensmm:opensmm@127.0.0.1:5434/opensmm}"
export OPEN_SMM_SERVE_SPA="${OPEN_SMM_SERVE_SPA:-0}"
UI_PORT="${UI_PORT:-9231}"
API_PORT="${API_PORT:-9230}"
export PORT="${API_PORT}"

echo "Starting PostgreSQL + Flyway via docker compose..."
docker compose up -d db migrate

echo "API: http://127.0.0.1:${API_PORT}/docs"
echo "UI dev: cd ui && REACT_APP_API_BASE_URL=http://127.0.0.1:${API_PORT} npm start (port ${UI_PORT})"

if [[ "${1:-}" == "api" ]]; then
  exec uvicorn app.main:app --reload --host 0.0.0.0 --port "${PORT}"
fi

echo "Run: ./run-local.sh api   # start FastAPI with reload"
echo "In another terminal: cd ui && REACT_APP_API_BASE_URL=http://127.0.0.1:${API_PORT} npm start"
