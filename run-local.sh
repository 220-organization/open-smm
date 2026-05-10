#!/usr/bin/env bash
# Run as ./run-local.sh (bash). Do not use `sh run-local.sh` on macOS — dash lacks [[ ]].
if [ -z "${BASH_VERSION:-}" ]; then
  echo "ERROR: This script requires bash. Run: bash run-local.sh  or  ./run-local.sh" >&2
  exit 1
fi
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

export DATABASE_URL="${DATABASE_URL:-postgresql+asyncpg://opensmm:opensmm@127.0.0.1:5434/opensmm}"
export OPEN_SMM_SERVE_SPA="${OPEN_SMM_SERVE_SPA:-0}"
UI_PORT="${UI_PORT:-9231}"
API_PORT="${API_PORT:-9230}"
export PORT="${API_PORT}"

# Use `python -m uvicorn` so a moved/copied repo does not break the `uvicorn` launcher shebang
# (console scripts often still point at the old .venv path).
VENV_PY=""
for _cand in "${ROOT}/.venv/bin/python3" "${ROOT}/.venv/bin/python"; do
  if [[ -x "${_cand}" ]]; then
    VENV_PY="${_cand}"
    break
  fi
done
if [[ -n "${VENV_PY}" ]]; then
  UVICORN=( "${VENV_PY}" -m uvicorn )
else
  UVICORN=( python3 -m uvicorn )
fi

LOG_DIR="${ROOT}/var/log"
mkdir -p "${LOG_DIR}"
API_LOG="${LOG_DIR}/run-local-api.log"
UI_LOG="${LOG_DIR}/run-local-ui.log"

start_infra() {
  echo "Starting PostgreSQL + Flyway via docker compose..."
  docker compose up -d db migrate
}

print_urls() {
  echo "API: http://127.0.0.1:${API_PORT}/docs"
  echo "UI:  http://127.0.0.1:${UI_PORT}/  (logs: ${UI_LOG})"
}

MODE="${1:-all}"

if [[ "${MODE}" == "api" ]]; then
  start_infra
  exec "${UVICORN[@]}" app.main:app --reload --host 0.0.0.0 --port "${PORT}"
fi

if [[ "${MODE}" == "infra" || "${MODE}" == "db" ]]; then
  start_infra
  print_urls
  echo "Infra only. Run ./run-local.sh (default) for API + UI, or ./run-local.sh api for API in the foreground."
  exit 0
fi

if [[ "${MODE}" != "all" ]]; then
  echo "Usage: ./run-local.sh [all|infra|db|api]" >&2
  echo "  all   (default) — Docker db + migrate, UI in background, API in foreground (logs here + ${LOG_DIR}/run-local-api.log)" >&2
  echo "  infra — Docker db + migrate only" >&2
  echo "  api   — Docker + uvicorn in the foreground (reload)" >&2
  exit 1
fi

start_infra
print_urls

UI_PID=""
cleanup() {
  if [[ -n "${UI_PID}" ]]; then
    kill "${UI_PID}" 2>/dev/null || true
  fi
}
trap cleanup INT TERM

echo "Starting UI (npm) → ${UI_LOG}"
cd "${ROOT}/ui"
HOST="${HOST:-0.0.0.0}" PORT="${UI_PORT}" \
  REACT_APP_API_BASE_URL="${REACT_APP_API_BASE_URL:-http://127.0.0.1:${API_PORT}}" \
  nohup npm start >>"${UI_LOG}" 2>&1 &
UI_PID=$!
cd "${ROOT}"

echo "UI PID ${UI_PID}  (UI logs: tail -f ${UI_LOG})"
echo "Starting API (uvicorn); backend output follows (also appended to ${API_LOG})"
echo "---"

# Foreground API so this terminal shows backend logs; tee keeps a copy on disk.
"${UVICORN[@]}" app.main:app --reload --host 0.0.0.0 --port "${PORT}" 2>&1 | tee -a "${API_LOG}"

cleanup
trap - INT TERM
