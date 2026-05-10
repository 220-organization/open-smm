#!/usr/bin/env bash
# Local stack entirely in Docker: Postgres, Flyway, FastAPI (ffmpeg + JRE in image), nginx UI.
# Compose loads ./.env for ${VAR} substitution (secrets — only in .env, gitignored).
if [ -z "${BASH_VERSION:-}" ]; then
  echo "ERROR: This script requires bash. Run: bash run-docker.sh  or  ./run-docker.sh" >&2
  exit 1
fi
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "${ROOT}"

COMPOSE=(docker compose)

# Host ports (must match docker-compose.yml publish targets).
HOST_API_PORT=9240
HOST_UI_PORT=9241

# Free host listeners so `docker compose up` can bind API/UI ports (e.g. leftover `npm start` / uvicorn).
_kill_port() {
  local port="$1"
  if ! command -v lsof >/dev/null 2>&1; then
    return 0
  fi
  local pids
  pids="$(lsof -ti "tcp:${port}" 2>/dev/null || true)"
  if [[ -z "${pids}" ]]; then
    return 0
  fi
  local safe_to_kill=()
  local protected=()
  local pid comm
  for pid in ${pids}; do
    comm="$(ps -p "${pid}" -o comm= 2>/dev/null || true)"
    case "${comm}" in
      *docker* | *dockerd* | *com.docker* | *docker-proxy* | *containerd* | *vpnkit*)
        protected+=("${pid}")
        ;;
      *)
        safe_to_kill+=("${pid}")
        ;;
    esac
  done
  if [[ ${#safe_to_kill[@]} -gt 0 ]]; then
    echo "  Freeing port ${port} (PIDs: ${safe_to_kill[*]})…" >&2
    kill -9 "${safe_to_kill[@]}" 2>/dev/null || true
  fi
  if [[ ${#protected[@]} -gt 0 ]]; then
    echo "  Port ${port} still held by docker-proxy (PIDs: ${protected[*]}) — stopping those containers next…" >&2
  fi
}

# Any container mapping host :port (e.g. other compose stacks or a stuck open-smm-web).
_stop_containers_publishing_host_port() {
  local port="$1"
  command -v docker >/dev/null 2>&1 || return 0
  local seen="" id line
  # Pipe (not process substitution) so `sh run-docker.sh` works when /bin/sh is bash in POSIX mode.
  docker ps --format '{{.ID}} {{.Ports}}' 2>/dev/null | while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    [[ "${line}" == *":${port}->"* || "${line}" == *"]:${port}->"* ]] || continue
    id="${line%% *}"
    case " ${seen} " in
      *" ${id} "*) continue ;;
    esac
    seen+=" ${id} "
    echo "  docker stop ${id} (was publishing host :${port})…" >&2
    docker stop "${id}" >/dev/null 2>&1 || true
  done
}

_free_stack_ports() {
  echo "Stopping this Compose project (releases :${HOST_API_PORT} / :${HOST_UI_PORT} if this stack held them)…" >&2
  "${COMPOSE[@]}" down --remove-orphans 2>/dev/null || true
  _kill_port "${HOST_API_PORT}"
  _kill_port "${HOST_UI_PORT}"
  echo "Stopping any other containers still publishing :${HOST_API_PORT} / :${HOST_UI_PORT}…" >&2
  _stop_containers_publishing_host_port "${HOST_API_PORT}"
  _stop_containers_publishing_host_port "${HOST_UI_PORT}"
}

cmd="${1:-up}"
case "${cmd}" in
  down)
    "${COMPOSE[@]}" down
    echo "Stopped."
    exit 0
    ;;
  logs)
    "${COMPOSE[@]}" logs -f api "${@:2}"
    exit 0
    ;;
  up)
    ;;
  -h | --help)
    echo "Usage: ./run-docker.sh [up|down|logs]"
    echo "  up   (default)  compose down + free :9240/:9241, up stack, then tail -f api logs (Ctrl+C stops tail only)"
    echo "                  OPEN_SMM_DOCKER_NO_FOLLOW=1  — start stack and exit without following logs"
    echo "  down            docker compose down"
    echo "  logs            same as default tail: docker compose logs -f api (optional extra args)"
    exit 0
    ;;
  *)
    echo "Unknown command: ${cmd} (use -h)" >&2
    exit 1
    ;;
esac

if [[ ! -f "${ROOT}/.env" ]]; then
  echo "WARN: No ${ROOT}/.env — copy .env.example to .env and set secrets (TELEGRAM_*, ANTHROPIC_API_KEY, …)." >&2
fi

_free_stack_ports

echo "Starting Open SMM in Docker (db + migrate + api with ffmpeg + web)…"
"${COMPOSE[@]}" up -d --build db migrate api web

echo ""
echo "  API (FastAPI + ffmpeg in container): http://127.0.0.1:${HOST_API_PORT}/docs"
echo "  UI  (nginx, proxies /api → api):     http://127.0.0.1:${HOST_UI_PORT}/"
echo ""
echo "  Stop stack:  ./run-docker.sh down"
echo ""

if [[ "${OPEN_SMM_DOCKER_NO_FOLLOW:-}" == "1" ]]; then
  echo "OPEN_SMM_DOCKER_NO_FOLLOW=1 — not tailing. Tail anytime: ./run-docker.sh logs"
  exit 0
fi

echo "Tailing api logs (Ctrl+C stops follow; containers keep running)…"
exec "${COMPOSE[@]}" logs -f api
