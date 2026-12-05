#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CLIENT_DIR="${ELO_CLIENT_DIR:-"$(cd -- "$ROOT/.." && pwd)/ClienteELO"}"
VENV_DIR="${ELO_VENV_DIR:-"$ROOT/.venv-deploy"}"
API_HOST="${ELO_API_HOST:-0.0.0.0}"
API_PORT="${ELO_API_PORT:-8000}"
WEB_HOST="${ELO_WEB_HOST:-0.0.0.0}"
WEB_PORT="${ELO_WEB_PORT:-5173}"

if [[ ! -f "$CLIENT_DIR/index.html" ]]; then
  echo "ClienteELO não encontrado em: $CLIENT_DIR" >&2
  echo "Defina ELO_CLIENT_DIR com o caminho da pasta do cliente." >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 não encontrado. Instale Python 3.10 ou superior." >&2
  exit 1
fi

python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/python" -m pip install --upgrade pip
"$VENV_DIR/bin/python" -m pip install -r "$ROOT/requirements.txt"

export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export ELO_DATABASE_URL="${ELO_DATABASE_URL:-sqlite:///$ROOT/app.db}"
export ELO_CORS_ORIGINS="${ELO_CORS_ORIGINS:-http://localhost:5173,http://localhost:3000}"
unset ELO_RESET_DB

api_pid=""
web_pid=""
cleanup() {
  if [[ -n "$api_pid" ]]; then kill "$api_pid" 2>/dev/null || true; fi
  if [[ -n "$web_pid" ]]; then kill "$web_pid" 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

cd "$ROOT"
"$VENV_DIR/bin/python" -m uvicorn main:app --host "$API_HOST" --port "$API_PORT" &
api_pid=$!
"$VENV_DIR/bin/python" -m http.server "$WEB_PORT" --bind "$WEB_HOST" --directory "$CLIENT_DIR" &
web_pid=$!

echo "API escutando em $API_HOST:$API_PORT"
echo "Cliente escutando em $WEB_HOST:$WEB_PORT"
echo "Configure ELO_CORS_ORIGINS com a origem pública do cliente antes de usar em rede."
echo "Pressione Ctrl+C para encerrar os servidores."

wait "$api_pid"
